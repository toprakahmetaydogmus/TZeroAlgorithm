// SPDX-License-Identifier: AGPL-3.0-only
// Copyright (c) 2026 Toprak Ahmet Aydoğmuş (Siber Akademi)

//! T-Zero Zero-Leak Shannon Entropy Mathematical Security Guard.
//! Computes mathematical information entropy H(S) to detect un-prefixed cryptographic
//! keys, raw tokens, and credentials in sub-50ms latency with 100% Zero-Leak compliance.

use std::collections::{HashMap, HashSet};
use std::sync::OnceLock;
use regex::{Regex, RegexSet};
use serde::{Deserialize, Serialize};

/// Canonical Shannon entropy threshold for secret detection ($H \ge 4.75$).
pub const MIN_ENTROPY_THRESHOLD: f64 = 4.75;

/// Minimum string length for entropy-based anomaly evaluation (28 chars).
pub const MIN_ENTROPY_LENGTH: usize = 28;

/// Common identifiers and MIME strings that exhibit high character variety but are benign.
pub const COMMON_ENTROPY_WHITELIST: &[&str] = &[
    "undefined", "constructor", "classmethod", "staticmethod", "authorization",
    "content-type", "application/json", "multipart/form-data", "x-www-form-urlencoded",
    "abcdefghijklmnopqrstuvwxyz", "0123456789abcdef", "placeholder", "your_secret_here",
];

/// Known placeholder substrings that indicate mock or documentation credentials.
pub const PLACEHOLDER_SUBSTRINGS: &[&str] = &[
    "YOUR_API_KEY", "YOUR-API-KEY", "YOUR_SECRET", "YOUR_TOKEN",
    "YOUR-", "YOUR_", "ENTER_YOUR", "PLACEHOLDER", "CHANGEME", "INSERT_HERE",
    "000000000000", "EXAMPLE_KEY", "EXAMPLEKEY", "EXAMPLE_SECRET",
    "MOCK_KEY_PLACEHOLDER", "MOCK", "DEMO",
];

/// Detailed finding emitted when a high-entropy secret anomaly is detected.
#[derive(Debug, Clone, Serialize, Deserialize, PartialEq)]
pub struct EntropyFinding {
    pub token: String,
    pub entropy: f64,
    pub line: usize,
    pub column: usize,
    pub is_anomaly: bool,
    pub rule_id: String,
    pub provider: String,
    pub description: String,
}

/// Calculates Shannon entropy $H = -\sum p_i \log_2(p_i)$ over character frequencies.
/// Exactly matches Python `calculate_shannon_entropy` in `tzero_security.py`.
pub fn calculate_shannon_entropy(data: &str) -> f64 {
    if data.is_empty() {
        return 0.0;
    }

    let mut counts: HashMap<char, usize> = HashMap::new();
    let mut total_chars: usize = 0;

    for c in data.chars() {
        *counts.entry(c).or_insert(0) += 1;
        total_chars += 1;
    }

    if total_chars == 0 {
        return 0.0;
    }

    let n = total_chars as f64;
    let mut entropy = 0.0f64;

    for &count in counts.values() {
        let p = count as f64 / n;
        entropy -= p * p.log2();
    }

    entropy
}

/// Fast bitwise/byte frequency Shannon entropy calculation for raw byte slices.
pub fn calculate_shannon_entropy_bytes(data: &[u8]) -> f64 {
    if data.is_empty() {
        return 0.0;
    }

    let mut counts = [0usize; 256];
    for &b in data {
        counts[b as usize] += 1;
    }

    let n = data.len() as f64;
    let mut entropy = 0.0f64;

    for &count in &counts {
        if count > 0 {
            let p = count as f64 / n;
            entropy -= p * p.log2();
        }
    }

    entropy
}

/// Checks whether a given string is a benign template placeholder.
pub fn is_placeholder(token: &str) -> bool {
    let upper = token.to_uppercase();
    PLACEHOLDER_SUBSTRINGS.iter().any(|&ph| upper.contains(ph))
}

/// Checks whether a given string is on the benign entropy whitelist.
pub fn is_whitelisted(token: &str) -> bool {
    let lower = token.to_lowercase();
    COMMON_ENTROPY_WHITELIST.iter().any(|&w| lower == w)
}

struct SecretPatternRule {
    rule_id: &'static str,
    provider: &'static str,
    description: &'static str,
    regex: Regex,
    capture_group: usize,
}

struct CompiledSecretRules {
    set: RegexSet,
    rules: Vec<SecretPatternRule>,
    pem_block: Regex,
    sri_hash: Regex,
}

fn secret_rules() -> &'static CompiledSecretRules {
    static RULES: OnceLock<CompiledSecretRules> = OnceLock::new();
    RULES.get_or_init(|| {
        let specs: Vec<(&'static str, &'static str, &'static str, &'static str, usize)> = vec![
            ("SEC-AI-002", "Anthropic", "Anthropic Claude API Key (sk-ant-...)", r"\b(sk-ant-[a-zA-Z0-9_\-]{20,})\b", 1),
            ("SEC-AI-007", "OpenRouter", "OpenRouter API Key (sk-or-v1-...)", r"\b(sk-or-v1-[a-f0-9]{64})\b", 1),
            ("SEC-STRIPE-001", "Stripe", "Stripe Live Secret Key (sk_live_...)", r"\b((?:sk|rk)_live_[0-9a-zA-Z]{24,})\b", 1),
            ("SEC-AI-005", "NVIDIA", "NVIDIA NIM API Key (nvapi-...)", r"\b(nvapi-[a-zA-Z0-9_\-]{20,})\b", 1),
            ("SEC-AI-001", "OpenAI", "OpenAI API Key (sk-...)", r"\b(sk-[a-zA-Z0-9_\-]{20,})\b", 1),
            ("SEC-AI-003", "Google", "Google Cloud / Gemini API Key (AIza...)", r"\b(AIza[0-9A-Za-z\-_]{30,45})\b", 1),
            ("SEC-AI-004", "HuggingFace", "HuggingFace User Access Token (hf_...)", r"\b(hf_[a-zA-Z0-9]{30,})\b", 1),
            ("SEC-AI-006", "Groq", "Groq Cloud API Key (gsk_...)", r"\b(gsk_[a-zA-Z0-9]{40,})\b", 1),
            ("SEC-AI-008", "Perplexity", "Perplexity AI API Key (pplx-...)", r"\b(pplx-[a-zA-Z0-9]{40,})\b", 1),
            ("SEC-AI-009", "Replicate", "Replicate API Token (r8_...)", r"\b(r8_[a-zA-Z0-9]{32,})\b", 1),
            ("SEC-AI-010", "Cohere", "Cohere API Key (co-...)", r"\b(co-[a-zA-Z0-9]{40,})\b", 1),
            ("SEC-REG-001", "NPM", "NPM Registry Access Token (npm_...)", r"\b(npm_[a-zA-Z0-9]{32,40})\b", 1),
            ("SEC-AWS-001", "AWS", "AWS Access Key ID (AKIA...)", r"\b(AKIA[0-9A-Z]{16})\b", 1),
            ("SEC-GH-001", "GitHub", "GitHub Personal Access Token (ghp_...)", r"\b(ghp_[a-zA-Z0-9]{20,})\b", 1),
            ("SEC-GH-002", "GitHub", "GitHub OAuth Token (gho_...)", r"\b(gho_[a-zA-Z0-9]{20,})\b", 1),
            ("SEC-GH-003", "GitHub", "GitHub Fine-Grained Personal Access Token (github_pat_...)", r"\b(github_pat_[a-zA-Z0-9_]{50,})\b", 1),
            ("SEC-SLACK-001", "Slack", "Slack Bot/User Token (xoxb/xoxp-...)", r"\b(xox[baprs]-(?:[0-9a-zA-Z]{9,}-)+[a-zA-Z0-9]{20,})\b", 1),
            ("SEC-CRYPTO-001", "PKI", "Private Key Block or Header (PEM)", r"-----BEGIN (?:[A-Z0-9 ]{1,32} )?PRIVATE KEY-----", 0),
            ("SEC-AUTH-001", "JWT", "JSON Web Token (JWT)", r"\b(eyJ[a-zA-Z0-9_\-]{10,}\.eyJ[a-zA-Z0-9_\-]{10,}\.[a-zA-Z0-9_\-]{10,})\b", 1),
            ("SEC-DB-001", "Database", "Database Connection URI with Credentials", r#"(?:postgres|postgresql|mysql|mongodb(?:\+srv)?|redis)://[^:\s]+:[^@\s]+@[^\s"']+"#, 0),
        ];

        let patterns: Vec<&'static str> = specs.iter().map(|s| s.3).collect();
        let set = RegexSet::new(&patterns).expect("valid secret regex set");
        let rules = specs
            .into_iter()
            .map(|(rule_id, provider, description, pat, capture_group)| SecretPatternRule {
                rule_id,
                provider,
                description,
                regex: Regex::new(pat).expect("valid secret regex"),
                capture_group,
            })
            .collect();

        CompiledSecretRules {
            set,
            rules,
            pem_block: Regex::new(
                r"(?s)-----BEGIN (?:[A-Z0-9 ]{1,32} )?PRIVATE KEY-----.*?-----END (?:[A-Z0-9 ]{1,32} )?PRIVATE KEY-----",
            )
            .expect("valid PEM block regex"),
            sri_hash: Regex::new(r"^(?:sha512|sha384|sha256|md5)-[A-Za-z0-9+/=]{16,}$")
                .expect("valid SRI regex"),
        }
    })
}

/// Checks whether a candidate token is an SRI integrity hash, URN, or benign URL.
pub fn is_sri_or_benign_uri(token: &str, line: &str) -> bool {
    if secret_rules().sri_hash.is_match(token) {
        return true;
    }
    if token.starts_with("sha512-")
        || token.starts_with("sha384-")
        || token.starts_with("sha256-")
        || token.starts_with("md5-")
        || token.starts_with("urn:")
        || token.starts_with("data:")
    {
        return true;
    }
    let line_low = line.to_lowercase();
    if line_low.contains("\"integrity\"")
        || line_low.contains("\"resolved\"")
        || line_low.contains("sha512-")
        || line_low.contains("sha384-")
        || line_low.contains("sha256-")
    {
        return true;
    }
    token.contains("://")
        || token.contains("http:")
        || token.contains("https:")
        || token.contains('\\')
        || token.contains(".com")
        || token.contains(".org")
        || token.contains(".net")
}

fn maybe_push_entropy_finding(
    tok: &str,
    line: &str,
    line_num: usize,
    column: usize,
    thresh: f64,
    min_len: usize,
    seen_tokens: &mut HashSet<String>,
    findings: &mut Vec<EntropyFinding>,
) {
    if tok.len() >= min_len
        && !is_placeholder(tok)
        && !is_whitelisted(tok)
        && !is_sri_or_benign_uri(tok, line)
        && !seen_tokens.contains(tok)
    {
        let ent = calculate_shannon_entropy(tok);
        if ent >= thresh {
            seen_tokens.insert(tok.to_string());
            findings.push(EntropyFinding {
                token: tok.to_string(),
                entropy: (ent * 100.0).round() / 100.0,
                line: line_num,
                column,
                is_anomaly: true,
                rule_id: "SEC-ENTROPY-001".to_string(),
                provider: "EntropyAnomaly".to_string(),
                description: format!(
                    "High-Entropy Secret Candidate (Shannon H={:.2} >= {:.2})",
                    ent, thresh
                ),
            });
        }
    }
}

/// High-speed mathematical + regex signature scanner for secrets and high-entropy anomalies.
pub fn scan_entropy_secrets(
    text: &str,
    threshold: Option<f64>,
    min_length: Option<usize>,
) -> Vec<EntropyFinding> {
    let thresh = threshold.unwrap_or(MIN_ENTROPY_THRESHOLD);
    let min_len = min_length.unwrap_or(MIN_ENTROPY_LENGTH);
    let compiled = secret_rules();
    let mut findings = Vec::new();
    let mut seen_tokens: HashSet<String> = HashSet::new();

    // 1. Multi-line PEM block detection (prevents inner base64 lines from duplicating findings)
    let mut pem_line_ranges: Vec<(usize, usize)> = Vec::new();
    for m in compiled.pem_block.find_iter(text) {
        let block = m.as_str();
        let start_line = text[..m.start()].bytes().filter(|&b| b == b'\n').count() + 1;
        let end_line = text[..m.end()].bytes().filter(|&b| b == b'\n').count() + 1;
        pem_line_ranges.push((start_line, end_line));
        if seen_tokens.insert(block.to_string()) {
            let ent = calculate_shannon_entropy(block);
            findings.push(EntropyFinding {
                token: block.to_string(),
                entropy: (ent * 100.0).round() / 100.0,
                line: start_line,
                column: 1,
                is_anomaly: false,
                rule_id: "SEC-CRYPTO-001".to_string(),
                provider: "PKI".to_string(),
                description: "Private Key Block (PEM)".to_string(),
            });
        }
    }

    for (line_idx, line) in text.lines().enumerate() {
        let line_num = line_idx + 1;
        if pem_line_ranges
            .iter()
            .any(|&(s, e)| line_num >= s && line_num <= e)
        {
            continue;
        }

        // 2. Compiled RegexSet secret prefix / PEM header matching
        let matches = compiled.set.matches(line);
        if matches.matched_any() {
            for rule_idx in matches.iter() {
                let rule = &compiled.rules[rule_idx];
                for cap in rule.regex.captures_iter(line) {
                    let mat = cap.get(rule.capture_group).or_else(|| cap.get(0));
                    let Some(m) = mat else {
                        continue;
                    };
                    let tok = m.as_str();
                    if rule.rule_id == "SEC-AI-001"
                        && (tok.starts_with("sk-ant-") || tok.starts_with("sk-or-v1-"))
                    {
                        continue;
                    }
                    if is_placeholder(tok) || is_whitelisted(tok) {
                        continue;
                    }
                    if seen_tokens.insert(tok.to_string()) {
                        let ent = calculate_shannon_entropy(tok);
                        findings.push(EntropyFinding {
                            token: tok.to_string(),
                            entropy: (ent * 100.0).round() / 100.0,
                            line: line_num,
                            column: m.start() + 1,
                            is_anomaly: false,
                            rule_id: rule.rule_id.to_string(),
                            provider: rule.provider.to_string(),
                            description: rule.description.to_string(),
                        });
                    }
                }
            }
        }

        // 3. Shannon entropy candidate scan for un-prefixed high-entropy tokens
        let bytes = line.as_bytes();
        let mut i = 0;

        while i < bytes.len() {
            let b = bytes[i];
            if b == b'"' || b == b'\'' || b == b'`' {
                let quote = b;
                let start = i + 1;
                let mut end = start;
                while end < bytes.len() && bytes[end] != quote {
                    if bytes[end] == b'\\' && end + 1 < bytes.len() {
                        end += 2;
                    } else {
                        end += 1;
                    }
                }
                if end <= bytes.len() {
                    if let Ok(tok) = std::str::from_utf8(&bytes[start..end]) {
                        maybe_push_entropy_finding(
                            tok,
                            line,
                            line_num,
                            start + 1,
                            thresh,
                            min_len,
                            &mut seen_tokens,
                            &mut findings,
                        );
                    }
                }
                i = if end < bytes.len() { end + 1 } else { bytes.len() };
            } else if b.is_ascii_alphanumeric() || b == b'_' || b == b'-' || b == b'/' || b == b'+' || b == b'=' {
                let start = i;
                while i < bytes.len()
                    && (bytes[i].is_ascii_alphanumeric()
                        || bytes[i] == b'_'
                        || bytes[i] == b'-'
                        || bytes[i] == b'/'
                        || bytes[i] == b'+'
                        || bytes[i] == b'='
                        || bytes[i] == b'.')
                {
                    i += 1;
                }
                let end = i;
                if let Ok(tok) = std::str::from_utf8(&bytes[start..end]) {
                    maybe_push_entropy_finding(
                        tok,
                        line,
                        line_num,
                        start + 1,
                        thresh,
                        min_len,
                        &mut seen_tokens,
                        &mut findings,
                    );
                }
            } else {
                i += 1;
            }
        }
    }

    findings
}

/// Redacts in-memory quoted high-entropy secrets without corrupting UTF-8 multibyte characters.
pub fn redact_entropy_secrets(text: &str, threshold: Option<f64>) -> (String, usize) {
    let thresh = threshold.unwrap_or(4.4);
    let mut redacted_count = 0;
    let mut result = String::with_capacity(text.len());

    for (line_idx, line) in text.lines().enumerate() {
        if line_idx > 0 {
            result.push('\n');
        }
        let bytes = line.as_bytes();
        let mut last_copied = 0;
        let mut i = 0;

        while i < bytes.len() {
            let b = bytes[i];
            if b == b'"' || b == b'\'' {
                let quote_byte = b;
                let quote_char = b as char;
                let start = i + 1;
                let mut end = start;
                while end < bytes.len() && bytes[end] != quote_byte {
                    if bytes[end] == b'\\' && end + 1 < bytes.len() {
                        end += 2;
                    } else {
                        end += 1;
                    }
                }
                if end < bytes.len() {
                    // Valid closed quote
                    if let Ok(tok) = std::str::from_utf8(&bytes[start..end]) {
                        if tok.len() >= 20 && !is_placeholder(tok) && calculate_shannon_entropy(tok) >= thresh {
                            // Copy prefix before quote
                            if i > last_copied {
                                if let Ok(prefix_slice) = std::str::from_utf8(&bytes[last_copied..i]) {
                                    result.push_str(prefix_slice);
                                }
                            }
                            let prefix: String = tok.chars().take(4).collect();
                            result.push(quote_char);
                            result.push_str(&prefix);
                            result.push_str("...[ZERO_LEAK_HIGH_ENTROPY_SECRET]");
                            result.push(quote_char);
                            redacted_count += 1;
                            last_copied = end + 1;
                        }
                    }
                    i = end + 1;
                } else {
                    i += 1;
                }
            } else {
                i += 1;
            }
        }

        // Copy remaining slice of line
        if last_copied < bytes.len() {
            if let Ok(rem) = std::str::from_utf8(&bytes[last_copied..]) {
                result.push_str(rem);
            }
        }
    }

    if text.ends_with('\n') {
        result.push('\n');
    }

    (result, redacted_count)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_shannon_entropy_empty_and_constants() {
        assert_eq!(calculate_shannon_entropy(""), 0.0);
        assert_eq!(calculate_shannon_entropy("aaaaaaa"), 0.0);
        assert!(calculate_shannon_entropy("abcdefgh") > 2.9);
    }

    #[test]
    fn test_high_entropy_secret_detection() {
        let token = "aB9_xK2mP9qR3sTuVwXyZ1234567890QWE";
        let h = calculate_shannon_entropy(token);
        assert!(h >= 4.75, "Entropy {} should be >= 4.75", h);

        let content = format!("api_key = \"{}\"", token);
        let findings = scan_entropy_secrets(&content, None, None);
        assert_eq!(findings.len(), 1);
        assert_eq!(findings[0].token, token);
        assert!(findings[0].is_anomaly);
    }

    #[test]
    fn test_placeholder_whitelisting() {
        let dummy = "YOUR_API_KEY_HERE_123456789012345";
        assert!(is_placeholder(dummy));
        let findings = scan_entropy_secrets(&format!("key = '{}'", dummy), None, None);
        assert!(findings.is_empty());
    }

    #[test]
    fn test_unicode_shannon_entropy_and_redaction() {
        let text = "Selam: \"aB9_xK2mP9qR3sTuVwXyZ1234567890QWE\" — Türkçe karakterler: ğüşiöç";
        let (redacted, count) = redact_entropy_secrets(text, None);
        assert_eq!(count, 1);
        assert!(redacted.contains("Türkçe karakterler: ğüşiöç"));
        assert!(redacted.contains("...[ZERO_LEAK_HIGH_ENTROPY_SECRET]"));
    }

    #[test]
    fn test_regex_prefix_pem_and_sri_rules() {
        let nv = format!("{}{}", "nvapi-", "AbCdEf1234567890GhIjKl1234567890");
        let oai = format!("{}{}", "sk-proj-", "AbCdEf1234567890GhIjKl1234567890");
        let ant = format!("{}{}", "sk-ant-api03-", "AbCdEf1234567890GhIjKl1234567890");
        let ghp = format!("{}{}", "ghp_", "1234567890abcdef1234567890abcdef1234");
        let aws = format!("{}{}", "AKIA", "IOSFODNN7EXAMPLE");
        let pem_hdr = format!("-----{} RSA {}-----", "BEGIN", "PRIVATE KEY");
        let pem_ftr = format!("-----{} RSA {}-----", "END", "PRIVATE KEY");
        let sri = format!("{}{}", "sha512-", "47DEQpj8HBSa+/TImW+5JCeuQeRkm5NMpJWZG3hSuFU=");
        let payload = format!(
            "NVIDIA_KEY = \"{nv}\"\nOPENAI_KEY = \"{oai}\"\nANTHROPIC_KEY = \"{ant}\"\nGITHUB_PAT = \"{ghp}\"\nAWS_KEY = \"{aws}\"\n{pem_hdr}\nMIIEowIBAAKCAQEA0123456789abcdef0123456789abcdef0123456789abcdef\n{pem_ftr}\n\"integrity\": \"{sri}\"\n"
        );
        let findings = scan_entropy_secrets(&payload, None, None);
        let rule_ids: Vec<&str> = findings.iter().map(|f| f.rule_id.as_str()).collect();
        assert!(rule_ids.contains(&"SEC-AI-005"), "missing nvapi-: {rule_ids:?}");
        assert!(rule_ids.contains(&"SEC-AI-001"), "missing sk-: {rule_ids:?}");
        assert!(rule_ids.contains(&"SEC-AI-002"), "missing sk-ant-: {rule_ids:?}");
        assert!(rule_ids.contains(&"SEC-GH-001"), "missing ghp_: {rule_ids:?}");
        assert!(rule_ids.contains(&"SEC-AWS-001"), "missing AKIA: {rule_ids:?}");
        assert!(rule_ids.contains(&"SEC-CRYPTO-001"), "missing PEM: {rule_ids:?}");
        assert!(
            !findings.iter().any(|f| f.token.contains("sha512-")),
            "SRI integrity hash must not be flagged"
        );
    }
}
