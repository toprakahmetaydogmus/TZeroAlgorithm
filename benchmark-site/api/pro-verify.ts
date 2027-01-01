/**
 * TZeroAlgorithm Pro — Server-Side Ed25519 Token & Device-Limit Verifier
 *
 * Prevents local Python/CLI tampering or AI-assisted license bypasses by verifying
 * TZERO1.<payload>.<sig> tokens on Vercel Edge with Ed25519 + KV device binding.
 */

export const config = {
  runtime: "edge",
};

const TOKEN_PREFIX = "TZERO1";

const ED25519_PKCS8_PREFIX = new Uint8Array([
  0x30, 0x2e, 0x02, 0x01, 0x00, 0x30, 0x05, 0x06,
  0x03, 0x2b, 0x65, 0x70, 0x04, 0x22, 0x04, 0x20,
]);

const ED25519_SPKI_PREFIX = new Uint8Array([
  0x30, 0x2a, 0x30, 0x05, 0x06, 0x03, 0x2b, 0x65,
  0x70, 0x03, 0x21, 0x00,
]);

interface Env {
  ED25519_PRIVATE_KEY?: string;
  ED25519_PUBLIC_KEY?: string;
  KV_REST_API_URL?: string;
  KV_REST_API_TOKEN?: string;
}

function jsonResponse(body: Record<string, unknown>, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      "x-content-type-options": "nosniff",
    },
  });
}

function getEnv(runtimeEnv?: Env): Env {
  const procEnv =
    typeof process !== "undefined" && process.env ? (process.env as Env) : {};
  return {
    ED25519_PRIVATE_KEY: runtimeEnv?.ED25519_PRIVATE_KEY ?? procEnv.ED25519_PRIVATE_KEY,
    ED25519_PUBLIC_KEY: runtimeEnv?.ED25519_PUBLIC_KEY ?? procEnv.ED25519_PUBLIC_KEY,
    KV_REST_API_URL: runtimeEnv?.KV_REST_API_URL ?? procEnv.KV_REST_API_URL,
    KV_REST_API_TOKEN: runtimeEnv?.KV_REST_API_TOKEN ?? procEnv.KV_REST_API_TOKEN,
  };
}

function hexToBytes(hex: string): Uint8Array {
  const clean = hex.startsWith("0x") ? hex.slice(2) : hex;
  if (clean.length % 2 !== 0 || !/^[0-9a-fA-F]*$/.test(clean)) {
    throw new Error("Invalid hex encoding");
  }
  const out = new Uint8Array(clean.length / 2);
  for (let i = 0; i < out.length; i++) {
    out[i] = parseInt(clean.slice(i * 2, i * 2 + 2), 16);
  }
  return out;
}

function b64UrlDecode(input: string): Uint8Array {
  const padded =
    input.replace(/-/g, "+").replace(/_/g, "/") +
    "=".repeat((4 - (input.length % 4)) % 4);
  const binary = atob(padded);
  const out = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) {
    out[i] = binary.charCodeAt(i);
  }
  return out;
}

function canonicalJson(obj: Record<string, unknown>): string {
  const sorted: Record<string, unknown> = {};
  for (const key of Object.keys(obj).sort()) {
    sorted[key] = obj[key];
  }
  return JSON.stringify(sorted);
}

async function resolvePublicKey(env: Env): Promise<CryptoKey> {
  if (env.ED25519_PUBLIC_KEY?.trim()) {
    const raw = hexToBytes(env.ED25519_PUBLIC_KEY.trim()).slice(0, 32);
    const spki = new Uint8Array(ED25519_SPKI_PREFIX.length + 32);
    spki.set(ED25519_SPKI_PREFIX, 0);
    spki.set(raw, ED25519_SPKI_PREFIX.length);
    return crypto.subtle.importKey("spki", spki, { name: "Ed25519" }, true, ["verify"]);
  }

  if (env.ED25519_PRIVATE_KEY?.trim()) {
    const raw = hexToBytes(env.ED25519_PRIVATE_KEY.trim()).slice(0, 32);
    const pkcs8 = new Uint8Array(ED25519_PKCS8_PREFIX.length + 32);
    pkcs8.set(ED25519_PKCS8_PREFIX, 0);
    pkcs8.set(raw, ED25519_PKCS8_PREFIX.length);
    const priv = await crypto.subtle.importKey(
      "pkcs8",
      pkcs8,
      { name: "Ed25519" },
      true,
      ["sign"]
    );
    const jwk = (await crypto.subtle.exportKey("jwk", priv)) as JsonWebKey;
    delete jwk.d;
    jwk.key_ops = ["verify"];
    return crypto.subtle.importKey("jwk", jwk, { name: "Ed25519" }, true, ["verify"]);
  }

  throw new Error("Server missing ED25519_PUBLIC_KEY / ED25519_PRIVATE_KEY.");
}

async function bindDeviceInKv(
  txHash: string,
  deviceId: string,
  maxDevices: number,
  env: Env
): Promise<{ ok: boolean; count: number; error?: string }> {
  if (!env.KV_REST_API_URL || !env.KV_REST_API_TOKEN || !deviceId) {
    return { ok: true, count: 1 };
  }
  const key = `tzero:devices:${txHash.toLowerCase()}`;
  const headers = {
    Authorization: `Bearer ${env.KV_REST_API_TOKEN}`,
    "Content-Type": "application/json",
  };
  const getRes = await fetch(`${env.KV_REST_API_URL.replace(/\/+$/, "")}/get/${encodeURIComponent(key)}`, {
    headers,
  });
  const getJson = (await getRes.json()) as { result?: string | null };
  let devices: string[] = [];
  if (getJson.result) {
    try {
      const parsed = JSON.parse(getJson.result);
      if (Array.isArray(parsed)) devices = parsed.map(String);
    } catch {
      devices = [];
    }
  }
  if (!devices.includes(deviceId)) {
    if (devices.length >= maxDevices) {
      return {
        ok: false,
        count: devices.length,
        error: `Device limit reached (${devices.length}/${maxDevices}).`,
      };
    }
    devices.push(deviceId);
    await fetch(
      `${env.KV_REST_API_URL.replace(/\/+$/, "")}/set/${encodeURIComponent(key)}/${encodeURIComponent(JSON.stringify(devices))}`,
      { method: "POST", headers }
    );
  }
  return { ok: true, count: devices.length };
}

export async function handleProVerify(request: Request, runtimeEnv?: Env): Promise<Response> {
  if (request.method !== "POST") {
    return jsonResponse({ error: "Method not allowed. Use POST." }, 405);
  }

  let body: { token?: string; feature?: string; deviceId?: string };
  try {
    body = (await request.json()) as { token?: string; feature?: string; deviceId?: string };
  } catch {
    return jsonResponse({ error: "Invalid JSON body." }, 400);
  }

  const token = (body.token || "").trim();
  const feature = (body.feature || "").trim();
  const deviceId = (body.deviceId || "").trim().slice(0, 64);

  const parts = token.split(".");
  if (parts.length !== 3 || parts[0] !== TOKEN_PREFIX) {
    return jsonResponse({ error: "Invalid TZERO1 token format." }, 401);
  }

  try {
    const env = getEnv(runtimeEnv);
    const pubKey = await resolvePublicKey(env);
    const payload = JSON.parse(new TextDecoder().decode(b64UrlDecode(parts[1]))) as Record<
      string,
      unknown
    >;
    const sigBytes = b64UrlDecode(parts[2]);
    const message = new TextEncoder().encode(canonicalJson(payload));
    const valid = await crypto.subtle.verify("Ed25519", pubKey, sigBytes, message);
    if (!valid) {
      return jsonResponse({ error: "Invalid Ed25519 signature." }, 403);
    }

    const nowSec = Math.floor(Date.now() / 1000);
    const exp = Number(payload.exp || 0);
    if (!exp || exp <= nowSec) {
      return jsonResponse({ error: "License expired. Renew at https://tzero-indol.vercel.app" }, 403);
    }

    const features = Array.isArray(payload.features) ? payload.features.map(String) : [];
    if (feature && !features.includes(feature)) {
      return jsonResponse({ error: `Feature '${feature}' not entitled on this license.` }, 403);
    }

    const txHash = String(payload.txHash || payload.sub || "unknown");
    const maxDevices = Math.max(1, Number(payload.maxDevices || 3));
    const deviceCheck = await bindDeviceInKv(txHash, deviceId, maxDevices, env);
    if (!deviceCheck.ok) {
      return jsonResponse({ error: deviceCheck.error }, 403);
    }

    return jsonResponse({
      ok: true,
      plan: payload.plan,
      exp,
      devicesUsed: deviceCheck.count,
      maxDevices,
      serverTs: nowSec,
    });
  } catch (err) {
    const msg = err instanceof Error ? err.message : "Verification failed.";
    return jsonResponse({ error: msg }, 403);
  }
}

export default async function handler(request: Request, env?: Env): Promise<Response> {
  return handleProVerify(request, env);
}
