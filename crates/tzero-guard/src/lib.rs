//! Hardened Pro license guard for TZeroAlgorithm (`tzero-guard`).
//!
//! Security properties:
//!   - Ed25519 **public-key-only** offline signature verification (no private key ever shipped).
//!   - Strict `exp` validation + monotonic last-seen timestamp guard (anti-clock-rollback).
//!   - Non-reversible hardware fingerprinting + HMAC-SHA256 device binding (`maxDevices: 3`).
//!   - Compile-time string obfuscation (`obfstr`) for URLs, keys, and error strings.

use base64::{engine::general_purpose::URL_SAFE_NO_PAD, Engine as _};
use ed25519_dalek::{Signature, Verifier, VerifyingKey};
use hmac::{Hmac, Mac};
use obfstr::obfstr;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::collections::HashSet;
use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

type HmacSha256 = Hmac<Sha256>;

/// Official Ed25519 public key (32 bytes, hex). Public-key-only: cannot sign tokens.
const DEFAULT_PUBLIC_KEY_HEX: &str =
    "64858fd8272de4c8e20134bd329176350255998f06aa6187a95228433e993225";

pub const MAX_DEVICES_LIMIT: usize = 3;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LicensePayload {
    #[serde(default)]
    pub sub: String,
    #[serde(default)]
    pub plan: String,
    #[serde(default)]
    pub iat: u64,
    #[serde(default)]
    pub exp: u64,
    #[serde(default, rename = "maxDevices")]
    pub max_devices: usize,
    #[serde(default, rename = "txHash")]
    pub tx_hash: String,
    #[serde(default)]
    pub features: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
struct GuardState {
    last_seen_ts: u64,
    device_hmacs: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VerificationResult {
    pub valid: bool,
    pub plan: String,
    pub sub: String,
    pub exp: u64,
    pub max_devices: usize,
    pub days_remaining: u64,
    pub device_hash: String,
    pub reason: String,
}

fn current_unix_ts() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|d| d.as_secs())
        .unwrap_or(0)
}

fn guard_state_path() -> PathBuf {
    let home = env::var(obfstr!("USERPROFILE"))
        .or_else(|_| env::var(obfstr!("HOME")))
        .unwrap_or_else(|_| ".".to_string());
    Path::new(&home)
        .join(obfstr!(".tzero"))
        .join(obfstr!("guard_state.json"))
}

/// Computes a non-reversible SHA-256 hardware fingerprint bound to this machine.
pub fn compute_hardware_fingerprint() -> String {
    let mut hasher = Sha256::new();
    let host = env::var(obfstr!("COMPUTERNAME"))
        .or_else(|_| env::var(obfstr!("HOSTNAME")))
        .unwrap_or_default();
    let user = env::var(obfstr!("USERNAME"))
        .or_else(|_| env::var(obfstr!("USER")))
        .unwrap_or_default();
    let os_info = format!("{}-{}", env::consts::OS, env::consts::ARCH);

    hasher.update(obfstr!("tzero-hw-v1:").as_bytes());
    hasher.update(os_info.as_bytes());
    hasher.update(b"|");
    hasher.update(host.as_bytes());
    hasher.update(b"|");
    hasher.update(user.as_bytes());

    if let Ok(mid) = fs::read_to_string(obfstr!("/etc/machine-id")) {
        hasher.update(b"|");
        hasher.update(mid.trim().as_bytes());
    }

    hex::encode(hasher.finalize())
}

/// Computes an HMAC-SHA256 binding a hardware fingerprint to a specific license token/sub.
pub fn bind_device_hmac(token_subject: &str, fingerprint: &str) -> String {
    let mut mac = HmacSha256::new_from_slice(fingerprint.as_bytes())
        .expect("HMAC accepts keys of any length");
    mac.update(obfstr!("tzero-device-bind:").as_bytes());
    mac.update(token_subject.as_bytes());
    hex::encode(mac.finalize().into_bytes())
}

fn load_state(path: &Path) -> GuardState {
    if let Ok(raw) = fs::read_to_string(path) {
        if let Ok(parsed) = serde_json::from_str::<GuardState>(&raw) {
            return parsed;
        }
    }
    GuardState {
        last_seen_ts: 0,
        device_hmacs: Vec::new(),
    }
}

fn save_state(path: &Path, state: &GuardState) {
    if let Some(parent) = path.parent() {
        let _ = fs::create_dir_all(parent);
    }
    if let Ok(json) = serde_json::to_string_pretty(state) {
        let _ = fs::write(path, json);
    }
}

fn parse_verifying_key(pub_hex: &str) -> Result<VerifyingKey, String> {
    let raw = hex::decode(pub_hex.trim())
        .map_err(|_| obfstr!("Invalid Ed25519 public key hex").to_string())?;
    let bytes: [u8; 32] = raw
        .try_into()
        .map_err(|_| obfstr!("Ed25519 public key must be 32 bytes").to_string())?;
    VerifyingKey::from_bytes(&bytes)
        .map_err(|_| obfstr!("Malformed Ed25519 verifying key").to_string())
}

/// Verifies a `TZERO1.<payload>.<signature>` token offline with:
/// 1. Public-key-only Ed25519 signature verification
/// 2. Strict `exp` validation
/// 3. Monotonic clock anti-rollback check
/// 4. HMAC hardware device limit enforcement (`maxDevices: 3`)
pub fn verify_token(token: &str, pub_key_hex: Option<&str>) -> VerificationResult {
    verify_token_at(token, pub_key_hex, current_unix_ts(), None)
}

pub fn verify_token_at(
    token: &str,
    pub_key_hex: Option<&str>,
    now_ts: u64,
    state_override_path: Option<&Path>,
) -> VerificationResult {
    let fail = |reason: String| VerificationResult {
        valid: false,
        plan: String::new(),
        sub: String::new(),
        exp: 0,
        max_devices: 0,
        days_remaining: 0,
        device_hash: String::new(),
        reason,
    };

    let parts: Vec<&str> = token.trim().split('.').collect();
    if parts.len() != 3 || parts[0] != obfstr!("TZERO1") {
        return fail(obfstr!("Malformed license token format").to_string());
    }

    let key_hex = pub_key_hex.unwrap_or(DEFAULT_PUBLIC_KEY_HEX);
    let verifying_key = match parse_verifying_key(key_hex) {
        Ok(k) => k,
        Err(e) => return fail(e),
    };

    let payload_bytes = match URL_SAFE_NO_PAD.decode(parts[1]) {
        Ok(b) => b,
        Err(_) => return fail(obfstr!("Invalid payload base64url encoding").to_string()),
    };

    let sig_bytes = match URL_SAFE_NO_PAD.decode(parts[2]) {
        Ok(b) => b,
        Err(_) => return fail(obfstr!("Invalid signature base64url encoding").to_string()),
    };

    let sig_arr: [u8; 64] = match sig_bytes.try_into() {
        Ok(a) => a,
        Err(_) => return fail(obfstr!("Invalid Ed25519 signature length").to_string()),
    };
    let signature = Signature::from_bytes(&sig_arr);
    let signing_input = format!("{}.{}", parts[0], parts[1]);

    if verifying_key
        .verify(signing_input.as_bytes(), &signature)
        .is_err()
    {
        return fail(obfstr!("Ed25519 signature verification failed").to_string());
    }

    let payload: LicensePayload = match serde_json::from_slice(&payload_bytes) {
        Ok(p) => p,
        Err(_) => return fail(obfstr!("Invalid license JSON payload").to_string()),
    };

    // Anti-clock-rollback: reject if system clock moved backwards past last-seen timestamp
    let state_path = state_override_path
        .map(PathBuf::from)
        .unwrap_or_else(guard_state_path);
    let mut state = load_state(&state_path);
    if state.last_seen_ts > 0 && now_ts + 300 < state.last_seen_ts {
        return fail(obfstr!("Clock rollback detected; Pro license suspended").to_string());
    }

    // Strict expiration validation
    if payload.exp == 0 || now_ts > payload.exp {
        return fail(obfstr!("Pro license has expired").to_string());
    }

    // Hardware fingerprint + HMAC device binding (maxDevices capped at 3)
    let allowed_devices = if payload.max_devices == 0 {
        MAX_DEVICES_LIMIT
    } else {
        payload.max_devices.min(MAX_DEVICES_LIMIT)
    };
    let fp = compute_hardware_fingerprint();
    let device_hmac = bind_device_hmac(&payload.sub, &fp);

    let mut seen: HashSet<String> = state.device_hmacs.iter().cloned().collect();
    if !seen.contains(&device_hmac) {
        if seen.len() >= allowed_devices {
            return fail(obfstr!("Device limit exceeded (maxDevices: 3)").to_string());
        }
        seen.insert(device_hmac.clone());
        state.device_hmacs.push(device_hmac.clone());
    }

    if now_ts > state.last_seen_ts {
        state.last_seen_ts = now_ts;
    }
    save_state(&state_path, &state);

    let remaining_secs = payload.exp.saturating_sub(now_ts);
    let days_remaining = (remaining_secs + 86_399) / 86_400;

    VerificationResult {
        valid: true,
        plan: payload.plan,
        sub: payload.sub,
        exp: payload.exp,
        max_devices: allowed_devices,
        days_remaining,
        device_hash: device_hmac,
        reason: obfstr!("Valid TZeroAlgorithm Pro license").to_string(),
    }
}

/// Returns the default Pro verifier endpoint URL (obfuscated at compile time).
pub fn verifier_endpoint_url() -> String {
    obfstr!("https://tzero-indol.vercel.app/api/verify-eth").to_string()
}

/// Enforces that a valid Pro license is active for `feature_name`.
pub fn require_pro_mode(token: &str, feature_name: &str) -> Result<VerificationResult, String> {
    let res = verify_token(token, None);
    if res.valid {
        return Ok(res);
    }
    Err(format!(
        "🔒 {} requires TZeroAlgorithm Pro. Plans (ETH): $20/1mo · $40/2mo · $80/5mo (1mo bonus). Send to {} and run: tzero activate <TX_HASH> — Core AST & standard MCP stay free forever.",
        feature_name,
        obfstr!("0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5")
    ))
}

#[cfg(feature = "python")]
mod py {
    use super::*;
    use pyo3::prelude::*;

    #[pyfunction]
    fn py_verify_token(token: &str) -> PyResult<String> {
        let res = verify_token(token, None);
        serde_json::to_string(&res)
            .map_err(|e| pyo3::exceptions::PyRuntimeError::new_err(e.to_string()))
    }

    #[pyfunction]
    fn py_hardware_fingerprint() -> String {
        compute_hardware_fingerprint()
    }

    #[pymodule]
    fn tzero_guard(m: &Bound<'_, PyModule>) -> PyResult<()> {
        m.add_function(wrap_pyfunction!(py_verify_token, m)?)?;
        m.add_function(wrap_pyfunction!(py_hardware_fingerprint, m)?)?;
        Ok(())
    }
}

/// C/WASM ABI exports so `tzero_guard.wasm` retains the full Ed25519 verifier
/// under `wasm32-unknown-unknown` release LTO / dead-code elimination.
#[cfg(not(feature = "python"))]
mod wasm_abi {
    use super::*;
    use std::slice;

    #[no_mangle]
    pub extern "C" fn tzero_guard_abi_version() -> u32 {
        1
    }

    #[no_mangle]
    pub extern "C" fn tzero_guard_max_devices() -> u32 {
        MAX_DEVICES_LIMIT as u32
    }

    #[no_mangle]
    pub extern "C" fn tzero_guard_alloc(len: usize) -> *mut u8 {
        if len == 0 {
            return std::ptr::null_mut();
        }
        let mut buf = Vec::<u8>::with_capacity(len);
        let ptr = buf.as_mut_ptr();
        std::mem::forget(buf);
        ptr
    }

    /// # Safety
    /// `ptr` must have been allocated by `tzero_guard_alloc(len)`.
    #[no_mangle]
    pub unsafe extern "C" fn tzero_guard_dealloc(ptr: *mut u8, len: usize) {
        if !ptr.is_null() && len > 0 {
            drop(Vec::from_raw_parts(ptr, 0, len));
        }
    }

    /// Verifies a UTF-8 `TZERO1.<payload>.<sig>` token at Unix timestamp `now_ts`.
    /// Returns `1` if valid, `0` otherwise.
    ///
    /// # Safety
    /// `ptr` must point to `len` valid readable bytes.
    #[no_mangle]
    pub unsafe extern "C" fn tzero_guard_verify_token(
        ptr: *const u8,
        len: usize,
        now_ts: u64,
    ) -> i32 {
        if ptr.is_null() || len == 0 {
            return 0;
        }
        let bytes = slice::from_raw_parts(ptr, len);
        let Ok(token) = std::str::from_utf8(bytes) else {
            return 0;
        };
        if verify_token_at(token, None, now_ts, None).valid {
            1
        } else {
            0
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use ed25519_dalek::{Signer, SigningKey};

    fn sign_test_token(signing: &SigningKey, exp: u64, sub: &str) -> String {
        let payload = LicensePayload {
            sub: sub.to_string(),
            plan: "5m".to_string(),
            iat: exp.saturating_sub(150 * 86_400),
            exp,
            max_devices: 3,
            tx_hash: "0x".to_string() + &"a".repeat(64),
            features: vec!["pro_proxy".to_string()],
        };
        let b64 = URL_SAFE_NO_PAD.encode(serde_json::to_vec(&payload).unwrap());
        let input = format!("TZERO1.{}", b64);
        let sig = signing.sign(input.as_bytes());
        format!("{}.{}", input, URL_SAFE_NO_PAD.encode(sig.to_bytes()))
    }

    #[test]
    fn verifies_valid_token_and_blocks_rollback() {
        let signing = SigningKey::from_bytes(&[7u8; 32]);
        let pub_hex = hex::encode(signing.verifying_key().to_bytes());
        let token = sign_test_token(&signing, 2_000_000_000, "alice");
        let tmp = env::temp_dir().join("tzero_guard_test_state.json");
        let _ = fs::remove_file(&tmp);

        let ok = verify_token_at(&token, Some(&pub_hex), 1_900_000_000, Some(&tmp));
        assert!(ok.valid);
        assert_eq!(ok.plan, "5m");

        let rollback = verify_token_at(&token, Some(&pub_hex), 1_899_990_000, Some(&tmp));
        assert!(!rollback.valid);
        assert!(rollback.reason.contains("rollback"));

        let _ = fs::remove_file(&tmp);
    }

    #[test]
    fn rejects_expired_and_tampered_tokens() {
        let signing = SigningKey::from_bytes(&[9u8; 32]);
        let pub_hex = hex::encode(signing.verifying_key().to_bytes());
        let token = sign_test_token(&signing, 1_700_000_000, "bob");
        let tmp = env::temp_dir().join("tzero_guard_test_exp.json");
        let _ = fs::remove_file(&tmp);

        let exp = verify_token_at(&token, Some(&pub_hex), 1_800_000_000, Some(&tmp));
        assert!(!exp.valid);

        let mut chars: Vec<char> = token.chars().collect();
        let last = chars.len() - 1;
        chars[last] = if chars[last] == 'A' { 'B' } else { 'A' };
        let tampered: String = chars.into_iter().collect();
        let bad = verify_token_at(&tampered, Some(&pub_hex), 1_600_000_000, Some(&tmp));
        assert!(!bad.valid);

        let _ = fs::remove_file(&tmp);
    }
}
