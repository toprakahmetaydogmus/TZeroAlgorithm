/**
 * TZeroAlgorithm — Privacy-by-Design Consent & Email Registration Endpoint
 *
 * Principles:
 *   - Explicit opt-in only (consent === true required).
 *   - Marketing consent is separate and strictly optional (defaults to false).
 *   - Zero raw IP storage: IP is SHA-256 hashed solely for ephemeral rate limiting (TTL 1h).
 *   - Zero fingerprinting, zero cookies, zero third-party forwarding.
 *   - Supports data deletion (DELETE /api/register with { email }).
 *
 * Compatible with Vercel Edge Runtime (Web Crypto API only).
 */

export const config = {
  runtime: "edge",
};

const POLICY_VERSION = "2026-12-29";
const RATE_LIMIT_TTL_SEC = 3600; // 1 hour
const RATE_LIMIT_MAX = 10;       // max 10 requests/hour per hashed IP
const RECORD_TTL_SEC = 31536000; // 1 year retention

interface Env {
  KV_REST_API_URL?: string;
  KV_REST_API_TOKEN?: string;
}

const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "https://tzero-indol.vercel.app",
  "Access-Control-Allow-Methods": "POST, DELETE, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type",
  "Cache-Control": "no-store",
};

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...CORS_HEADERS },
  });
}

async function sha256Hex(input: string): Promise<string> {
  const bytes = new TextEncoder().encode(input);
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function isValidEmail(email: string): boolean {
  if (!email || email.length > 254) return false;
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(email);
}

async function kvCommand(env: Env, args: (string | number)[]): Promise<unknown> {
  if (!env.KV_REST_API_URL || !env.KV_REST_API_TOKEN) {
    throw new Error("KV storage is not configured.");
  }
  const res = await fetch(env.KV_REST_API_URL, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.KV_REST_API_TOKEN}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(args),
  });
  if (!res.ok) {
    throw new Error(`KV HTTP ${res.status}`);
  }
  const data = (await res.json()) as { result?: unknown };
  return data.result;
}

async function checkRateLimit(env: Env, req: Request): Promise<boolean> {
  const rawIp =
    req.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ||
    req.headers.get("x-real-ip") ||
    "unknown";
  const ipHash = await sha256Hex(`tzero-rl:${rawIp}`);
  const rlKey = `rl:reg:${ipHash}`;
  const count = Number(await kvCommand(env, ["INCR", rlKey]));
  if (count === 1) {
    await kvCommand(env, ["EXPIRE", rlKey, RATE_LIMIT_TTL_SEC]);
  }
  return count <= RATE_LIMIT_MAX;
}

export default async function handler(req: Request): Promise<Response> {
  if (req.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: CORS_HEADERS });
  }

  const env: Env = {
    KV_REST_API_URL: process.env.KV_REST_API_URL,
    KV_REST_API_TOKEN: process.env.KV_REST_API_TOKEN,
  };

  if (!env.KV_REST_API_URL || !env.KV_REST_API_TOKEN) {
    return json({ error: "Server storage is not configured." }, 500);
  }

  try {
    const allowed = await checkRateLimit(env, req);
    if (!allowed) {
      return json({ error: "Too many requests. Please try again later." }, 429);
    }

    let body: Record<string, unknown>;
    try {
      body = (await req.json()) as Record<string, unknown>;
    } catch {
      return json({ error: "Invalid JSON body." }, 400);
    }

    const email = typeof body.email === "string" ? body.email.trim().toLowerCase() : "";
    if (!isValidEmail(email)) {
      return json({ error: "Please provide a valid email address." }, 400);
    }

    const emailHash = await sha256Hex(`tzero-email:${email}`);
    const key = `consent:${emailHash}`;

    // Right to erasure (KVKK / GDPR Art. 17)
    if (req.method === "DELETE") {
      await kvCommand(env, ["DEL", key]);
      return json({ ok: true, deleted: true });
    }

    if (req.method !== "POST") {
      return json({ error: "Method not allowed." }, 405);
    }

    if (body.consent !== true) {
      return json({ error: "Explicit consent is required." }, 400);
    }

    const lang = body.lang === "en" ? "en" : "tr";
    const marketing = body.marketing === true; // strictly opt-in, defaults to false
    const record = {
      email,
      consent: true,
      marketing,
      lang,
      policyVersion: POLICY_VERSION,
      timestamp: new Date().toISOString(),
    };

    await kvCommand(env, ["SET", key, JSON.stringify(record), "EX", RECORD_TTL_SEC]);

    return json({
      ok: true,
      stored: true,
      policyVersion: POLICY_VERSION,
      lang,
      marketing,
    });
  } catch {
    return json({ error: "Internal server error." }, 500);
  }
}
