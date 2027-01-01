/**
 * TZeroAlgorithm — Public Aggregate Savings Proof Endpoint
 *
 * 100% Free & Transparent Proof of Savings (Vercel Edge + Upstash Redis).
 *
 * PRIVACY GUARANTEE (Open & Verifiable):
 *   - Accepts ONLY numeric counters: raw_tokens, pruned_tokens, saved_usd.
 *   - NEVER stores source code, file paths, repo names, emails, IP addresses,
 *     or machine identifiers.
 *   - Anyone can inspect the live aggregate totals via GET /api/savings.
 */

export const config = {
  runtime: "edge",
};

const MAX_TOKENS_PER_RUN = 50_000_000;
const MAX_USD_PER_RUN = 5_000;

interface Env {
  KV_REST_API_URL?: string;
  KV_REST_API_TOKEN?: string;
}

const CORS_HEADERS = {
  "access-control-allow-origin": "*",
  "access-control-allow-methods": "GET, POST, OPTIONS",
  "access-control-allow-headers": "content-type",
  "cache-control": "no-store",
  "x-content-type-options": "nosniff",
  "content-type": "application/json; charset=utf-8",
};

function jsonResponse(
  body: Record<string, unknown>,
  status = 200,
  cacheControl = "no-store"
): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...CORS_HEADERS, "cache-control": cacheControl },
  });
}

function getEnv(runtimeEnv?: Env): Env {
  const procEnv =
    typeof process !== "undefined" && process.env ? (process.env as Env) : {};
  return {
    KV_REST_API_URL: runtimeEnv?.KV_REST_API_URL ?? procEnv.KV_REST_API_URL,
    KV_REST_API_TOKEN: runtimeEnv?.KV_REST_API_TOKEN ?? procEnv.KV_REST_API_TOKEN,
  };
}

async function redisPipeline(env: Env, commands: (string | number)[][]): Promise<unknown[]> {
  if (!env.KV_REST_API_URL || !env.KV_REST_API_TOKEN) {
    throw new Error("KV_REST_API_URL / KV_REST_API_TOKEN not configured.");
  }
  const base = env.KV_REST_API_URL.replace(/\/+$/, "");
  const res = await fetch(`${base}/pipeline`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.KV_REST_API_TOKEN}`,
      "Content-Type": "application/json",
    },
    body: JSON.stringify(commands),
  });
  if (!res.ok) {
    throw new Error(`KV pipeline failed: HTTP ${res.status}`);
  }
  const data = (await res.json()) as { result?: unknown }[];
  return Array.isArray(data) ? data.map((row) => row?.result ?? 0) : [];
}

export async function handleSavings(request: Request, runtimeEnv?: Env): Promise<Response> {
  if (request.method === "OPTIONS") {
    return new Response(null, { status: 204, headers: CORS_HEADERS });
  }

  const env = getEnv(runtimeEnv);

  if (request.method === "GET") {
    try {
      const [runsRaw, rawTokensRaw, savedTokensRaw, savedCentsRaw] = await redisPipeline(env, [
        ["GET", "tzero:proof:runs"],
        ["GET", "tzero:proof:raw_tokens"],
        ["GET", "tzero:proof:saved_tokens"],
        ["GET", "tzero:proof:saved_cents"],
      ]);
      const runs = Math.max(0, Number(runsRaw || 0));
      const rawTokens = Math.max(0, Number(rawTokensRaw || 0));
      const savedTokens = Math.max(0, Number(savedTokensRaw || 0));
      const savedUsd = Math.max(0, Number(savedCentsRaw || 0)) / 100;
      const avgReductionPct =
        rawTokens > 0 ? Math.round((savedTokens / rawTokens) * 10000) / 100 : 0;

      return jsonResponse(
        {
          ok: true,
          runs,
          raw_tokens: rawTokens,
          saved_tokens: savedTokens,
          avg_reduction_pct: avgReductionPct,
          saved_usd: Math.round(savedUsd * 100) / 100,
          privacy: "Zero code, paths, emails, IPs, or IDs stored — aggregate numbers only.",
        },
        200,
        "public, s-maxage=60, stale-while-revalidate=300"
      );
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to read proof stats.";
      return jsonResponse({ ok: false, error: msg }, 503);
    }
  }

  if (request.method === "POST") {
    let body: { raw_tokens?: unknown; pruned_tokens?: unknown; saved_usd?: unknown };
    try {
      body = (await request.json()) as {
        raw_tokens?: unknown;
        pruned_tokens?: unknown;
        saved_usd?: unknown;
      };
    } catch {
      return jsonResponse({ ok: false, error: "Invalid JSON body." }, 400);
    }

    const rawTokens = Math.floor(Number(body.raw_tokens));
    const prunedTokens = Math.floor(Number(body.pruned_tokens));
    const savedUsd = Number(body.saved_usd ?? 0);

    if (
      !Number.isFinite(rawTokens) ||
      !Number.isFinite(prunedTokens) ||
      !Number.isFinite(savedUsd) ||
      rawTokens <= 0 ||
      rawTokens > MAX_TOKENS_PER_RUN ||
      prunedTokens < 0 ||
      prunedTokens > rawTokens ||
      savedUsd < 0 ||
      savedUsd > MAX_USD_PER_RUN
    ) {
      return jsonResponse(
        { ok: false, error: "Invalid metric bounds (must be non-negative and within sane limits)." },
        400
      );
    }

    const savedTokens = rawTokens - prunedTokens;
    const savedCents = Math.round(savedUsd * 100);

    try {
      await redisPipeline(env, [
        ["INCR", "tzero:proof:runs"],
        ["INCRBY", "tzero:proof:raw_tokens", rawTokens],
        ["INCRBY", "tzero:proof:saved_tokens", savedTokens],
        ["INCRBY", "tzero:proof:saved_cents", savedCents],
      ]);
      const reductionPct = Math.round((savedTokens / rawTokens) * 10000) / 100;
      return jsonResponse({
        ok: true,
        recorded: {
          raw_tokens: rawTokens,
          saved_tokens: savedTokens,
          reduction_pct: reductionPct,
          saved_usd: savedCents / 100,
        },
      });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Failed to record proof stats.";
      return jsonResponse({ ok: false, error: msg }, 503);
    }
  }

  return jsonResponse({ ok: false, error: "Method not allowed. Use GET or POST." }, 405);
}

export default async function handler(request: Request, env?: Env): Promise<Response> {
  return handleSavings(request, env);
}
