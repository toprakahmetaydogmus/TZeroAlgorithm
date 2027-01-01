/**
 * TZeroAlgorithm Pro — Multi-Chain Payment Verifier & Ed25519 License Issuer
 *
 * Supports:
 *   - Base (default, recommended — native USDC, ~$0.01 gas, zero price volatility)
 *   - Arbitrum One (native USDC, ~$0.01 gas, zero price volatility)
 *   - Ethereum Mainnet (ETH, ERC-20 USDC, or ERC-20 USDT fallback)
 *
 * Same recipient wallet across all EVM chains:
 *   0xF36Cd453f9F2bE91647C006C46ff66fB41d9F0c5
 *
 * Compatible with Vercel Edge Runtime and Cloudflare Workers (Web Crypto API only).
 *
 * Environment Variables:
 *   BASE_RPC_URL         - Base Mainnet JSON-RPC URL (fallback: https://mainnet.base.org)
 *   ARBITRUM_RPC_URL     - Arbitrum One JSON-RPC URL (fallback: https://arb1.arbitrum.io/rpc)
 *   ETH_RPC_URL          - Ethereum Mainnet JSON-RPC URL (fallback: https://eth.llamarpc.com)
 *   ETHERSCAN_API_KEY    - Optional Etherscan API key (ETH/USD spot price oracle)
 *   ED25519_PRIVATE_KEY  - 32-byte raw Ed25519 seed (hex) or PKCS#8 base64 private key
 *   KV_REST_API_URL      - Upstash / Vercel KV REST endpoint for atomic replay protection
 *   KV_REST_API_TOKEN    - Upstash / Vercel KV REST Bearer token
 *   MIN_CONFIRMATIONS    - Optional min block confirmations (default: 3, clamped to 3..12)
 */

export const config = {
  runtime: "edge",
};

const RECIPIENT_WALLET = "0xf36cd453f9f2be91647c006c46ff66fb41d9f0c5";
const TOKEN_PREFIX = "TZERO1";
const SECONDS_PER_DAY = 86_400;
const MAX_DEVICES = 3;
const SLIPPAGE_TOLERANCE = 0.03; // ±3% tolerance at confirmation block

type ChainId = "base" | "arbitrum" | "ethereum";

interface StablecoinMeta {
  symbol: "USDC" | "USDT";
  decimals: number;
}

interface ChainConfig {
  id: ChainId;
  label: string;
  defaultRpcUrl: string;
  allowNativeEth: boolean;
  stablecoins: Record<string, StablecoinMeta>;
}

const CHAIN_CONFIGS: Record<ChainId, ChainConfig> = {
  base: {
    id: "base",
    label: "Base",
    defaultRpcUrl: "https://mainnet.base.org",
    allowNativeEth: false,
    stablecoins: {
      "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913": { symbol: "USDC", decimals: 6 },
    },
  },
  arbitrum: {
    id: "arbitrum",
    label: "Arbitrum One",
    defaultRpcUrl: "https://arb1.arbitrum.io/rpc",
    allowNativeEth: false,
    stablecoins: {
      "0xaf88d065e77c8cc2239327c5edb3a432268e5831": { symbol: "USDC", decimals: 6 },
    },
  },
  ethereum: {
    id: "ethereum",
    label: "Ethereum Mainnet",
    defaultRpcUrl: "https://eth.llamarpc.com",
    allowNativeEth: true,
    stablecoins: {
      "0xa0b86991c6218b36c1d19d4a2e9eb0ce3606eb48": { symbol: "USDC", decimals: 6 },
      "0xdac17f958d2ee523a2206206994597c13d831ec7": { symbol: "USDT", decimals: 6 },
    },
  },
};

const VALID_CHAINS: ReadonlySet<string> = new Set(["base", "arbitrum", "ethereum"]);
const ERC20_TRANSFER_TOPIC =
  "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef";

// Tier thresholds (USD equivalent with ±3% slippage tolerance)
const TIERS = [
  { plan: "1y" as const, minUsd: 110 * (1 - SLIPPAGE_TOLERANCE), days: 365 }, // >= 106.70 (Limited: $110, was $120)
  { plan: "3m" as const, minUsd: 28 * (1 - SLIPPAGE_TOLERANCE), days: 90 },   // >= 27.16
  { plan: "1m" as const, minUsd: 10 * (1 - SLIPPAGE_TOLERANCE), days: 30 },   // >= 9.70
];

type PlanId = "1m" | "3m" | "1y";

interface Env {
  BASE_RPC_URL?: string;
  ARBITRUM_RPC_URL?: string;
  ETH_RPC_URL?: string;
  ETHERSCAN_API_KEY?: string;
  ED25519_PRIVATE_KEY?: string;
  KV_REST_API_URL?: string;
  KV_REST_API_TOKEN?: string;
  MIN_CONFIRMATIONS?: string;
  ETH_USD_ORACLE_URL?: string;
}

interface LicensePayload {
  sub: string;
  plan: PlanId;
  tier: "team";
  org: string;
  seats: number;
  maxDevices: number;
  iat: number;
  exp: number;
  expires_at: string;
  chain: ChainId;
  txHash: string;
  features: string[];
}

interface VerifyRequestBody {
  txHash?: string;
  chain?: string;
  existingToken?: string;
  subject?: string;
  deviceId?: string;
}

const PRO_FEATURES = [
  "ast_pruning",
  "zero_leak_security",
  "mcp_server",
  "local_ci",
  "env_cloak",
  "semantic_search",
  "pro_proxy",
  "pro_hypervisor",
  "pro_federation",
  "pro_turbo",
  "pro_neural_cortex",
  "pro_swarm",
  "pro_agency",
  "pro_mutation",
  "pro_contracts",
  "pro_golden",
  "pro_merge_heal",
  "pro_bridge",
  "pro_budget",
  "pro_pack",
  "pro_anti_rea",
  "pro_boundary_gate",
  "pro_local_ai_security",
  "agpl_commercial_exemption",
];

// PKCS#8 DER prefix for a raw 32-byte Ed25519 private seed (RFC 8410)
const ED25519_PKCS8_PREFIX = new Uint8Array([
  0x30, 0x2e, 0x02, 0x01, 0x00, 0x30, 0x05, 0x06,
  0x03, 0x2b, 0x65, 0x70, 0x04, 0x22, 0x04, 0x20,
]);

// SPKI DER prefix for a raw 32-byte Ed25519 public key (RFC 8410)
const ED25519_SPKI_PREFIX = new Uint8Array([
  0x30, 0x2a, 0x30, 0x05, 0x06, 0x03, 0x2b, 0x65,
  0x70, 0x03, 0x21, 0x00,
]);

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
    BASE_RPC_URL: runtimeEnv?.BASE_RPC_URL ?? procEnv.BASE_RPC_URL,
    ARBITRUM_RPC_URL: runtimeEnv?.ARBITRUM_RPC_URL ?? procEnv.ARBITRUM_RPC_URL,
    ETH_RPC_URL: runtimeEnv?.ETH_RPC_URL ?? procEnv.ETH_RPC_URL,
    ETHERSCAN_API_KEY: runtimeEnv?.ETHERSCAN_API_KEY ?? procEnv.ETHERSCAN_API_KEY,
    ED25519_PRIVATE_KEY: runtimeEnv?.ED25519_PRIVATE_KEY ?? procEnv.ED25519_PRIVATE_KEY,
    KV_REST_API_URL: runtimeEnv?.KV_REST_API_URL ?? procEnv.KV_REST_API_URL,
    KV_REST_API_TOKEN: runtimeEnv?.KV_REST_API_TOKEN ?? procEnv.KV_REST_API_TOKEN,
    MIN_CONFIRMATIONS: runtimeEnv?.MIN_CONFIRMATIONS ?? procEnv.MIN_CONFIRMATIONS,
    ETH_USD_ORACLE_URL: runtimeEnv?.ETH_USD_ORACLE_URL ?? procEnv.ETH_USD_ORACLE_URL,
  };
}

function resolveRpcUrl(chain: ChainId, env: Env): string {
  if (chain === "base") {
    return env.BASE_RPC_URL?.trim() || CHAIN_CONFIGS.base.defaultRpcUrl;
  }
  if (chain === "arbitrum") {
    return env.ARBITRUM_RPC_URL?.trim() || CHAIN_CONFIGS.arbitrum.defaultRpcUrl;
  }
  return env.ETH_RPC_URL?.trim() || CHAIN_CONFIGS.ethereum.defaultRpcUrl;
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

function b64UrlEncode(bytes: Uint8Array): string {
  let binary = "";
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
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

async function importEd25519PrivateKey(rawEnvKey: string): Promise<CryptoKey> {
  const trimmed = rawEnvKey.trim();
  let pkcs8: Uint8Array;
  if (/^(0x)?[0-9a-fA-F]{64}$/.test(trimmed) || /^(0x)?[0-9a-fA-F]{128}$/.test(trimmed)) {
    const raw = hexToBytes(trimmed).slice(0, 32);
    pkcs8 = new Uint8Array(ED25519_PKCS8_PREFIX.length + 32);
    pkcs8.set(ED25519_PKCS8_PREFIX, 0);
    pkcs8.set(raw, ED25519_PKCS8_PREFIX.length);
  } else {
    pkcs8 = b64UrlDecode(trimmed);
  }
  return crypto.subtle.importKey("pkcs8", pkcs8, { name: "Ed25519" }, true, ["sign"]);
}

async function derivePublicKeyFromPrivate(privateKey: CryptoKey): Promise<CryptoKey> {
  const jwk = await crypto.subtle.exportKey("jwk", privateKey);
  if (!jwk.x) {
    throw new Error("Could not derive Ed25519 public key from signing key");
  }
  const rawPub = b64UrlDecode(jwk.x);
  const spki = new Uint8Array(ED25519_SPKI_PREFIX.length + rawPub.length);
  spki.set(ED25519_SPKI_PREFIX, 0);
  spki.set(rawPub, ED25519_SPKI_PREFIX.length);
  return crypto.subtle.importKey("spki", spki, { name: "Ed25519" }, false, ["verify"]);
}

async function signLicenseToken(payload: LicensePayload, privateKey: CryptoKey): Promise<string> {
  const enc = new TextEncoder();
  const payloadBytes = enc.encode(canonicalJson(payload as unknown as Record<string, unknown>));
  const b64Payload = b64UrlEncode(payloadBytes);
  const signingInput = enc.encode(`${TOKEN_PREFIX}.${b64Payload}`);
  const sig = await crypto.subtle.sign({ name: "Ed25519" }, privateKey, signingInput);
  return `${TOKEN_PREFIX}.${b64Payload}.${b64UrlEncode(new Uint8Array(sig))}`;
}

async function verifyExistingTokenForRenewal(
  token: string,
  publicKey: CryptoKey
): Promise<{ sub: string; exp: number } | null> {
  const parts = token.trim().split(".");
  if (parts.length !== 3 || parts[0] !== TOKEN_PREFIX) {
    return null;
  }
  const enc = new TextEncoder();
  const dec = new TextDecoder();
  const signingInput = enc.encode(`${TOKEN_PREFIX}.${parts[1]}`);
  let sigBytes: Uint8Array;
  let payloadBytes: Uint8Array;
  try {
    sigBytes = b64UrlDecode(parts[2]);
    payloadBytes = b64UrlDecode(parts[1]);
  } catch {
    return null;
  }
  const ok = await crypto.subtle.verify({ name: "Ed25519" }, publicKey, sigBytes, signingInput);
  if (!ok) {
    return null;
  }
  try {
    const parsed = JSON.parse(dec.decode(payloadBytes)) as Partial<LicensePayload>;
    const nowSec = Math.floor(Date.now() / 1000);
    const expSec =
      typeof parsed.exp === "number"
        ? parsed.exp
        : typeof parsed.expires_at === "string"
        ? Math.floor(Date.parse(parsed.expires_at) / 1000)
        : 0;
    if (!Number.isFinite(expSec) || expSec <= nowSec) {
      return null;
    }
    return {
      sub: typeof parsed.sub === "string" && parsed.sub ? parsed.sub : "pro-user",
      exp: expSec,
    };
  } catch {
    return null;
  }
}

async function rpcCall<T>(rpcUrl: string, method: string, params: unknown[]): Promise<T> {
  const res = await fetch(rpcUrl, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
  });
  if (!res.ok) {
    throw new Error(`RPC HTTP ${res.status} on ${method}`);
  }
  const data = (await res.json()) as { result?: T; error?: { message?: string } };
  if (data.error) {
    throw new Error(data.error.message || `RPC error on ${method}`);
  }
  return data.result as T;
}

async function fetchEthUsdPrice(env: Env): Promise<number> {
  if (env.ETHERSCAN_API_KEY) {
    const url =
      `https://api.etherscan.io/api?module=stats&action=ethprice` +
      `&apikey=${encodeURIComponent(env.ETHERSCAN_API_KEY)}`;
    const res = await fetch(url);
    if (res.ok) {
      const data = (await res.json()) as { result?: { ethusd?: string } };
      const parsed = Number(data?.result?.ethusd);
      if (Number.isFinite(parsed) && parsed > 0) {
        return parsed;
      }
    }
  }

  const oracleUrl =
    env.ETH_USD_ORACLE_URL ||
    "https://api.coingecko.com/api/v3/simple/price?ids=ethereum&vs_currencies=usd";
  const res = await fetch(oracleUrl);
  if (!res.ok) {
    throw new Error(`ETH/USD price oracle HTTP ${res.status}`);
  }
  const data = (await res.json()) as { ethereum?: { usd?: number } };
  const usd = Number(data?.ethereum?.usd);
  if (!Number.isFinite(usd) || usd <= 0) {
    throw new Error("Invalid ETH/USD price from oracle");
  }
  return usd;
}

interface TxReceiptLog {
  address?: string;
  topics?: string[];
  data?: string;
}

interface TxReceipt {
  status?: string;
  blockNumber?: string;
  logs?: TxReceiptLog[];
}

interface EthTransaction {
  hash?: string;
  from?: string;
  to?: string | null;
  value?: string;
  blockNumber?: string;
}

function parseHexBigInt(hexValue?: string): bigint {
  if (!hexValue || hexValue === "0x") {
    return 0n;
  }
  return BigInt(hexValue);
}

/**
 * Extracts exact USD value from official native ERC-20 stablecoin Transfer logs
 * for the selected chain (6 decimals -> value / 1e6, zero price oracle slippage).
 */
function extractStablecoinTransferUsd(
  receipt: TxReceipt,
  chainConfig: ChainConfig
): { usd: number; asset: string } | null {
  if (!Array.isArray(receipt.logs)) {
    return null;
  }
  let totalUsd = 0;
  let matchedAsset = "";
  const expectedTo = "0x" + RECIPIENT_WALLET.slice(2).padStart(64, "0");

  for (const log of receipt.logs) {
    const contract = (log.address || "").toLowerCase();
    const meta = chainConfig.stablecoins[contract];
    if (!meta || !Array.isArray(log.topics) || log.topics.length < 3) {
      continue;
    }
    if ((log.topics[0] || "").toLowerCase() !== ERC20_TRANSFER_TOPIC) {
      continue;
    }
    if ((log.topics[2] || "").toLowerCase() !== expectedTo) {
      continue;
    }
    const amountRaw = parseHexBigInt(log.data);
    const amountUsd = Number(amountRaw) / 10 ** meta.decimals;
    if (amountUsd > 0) {
      totalUsd += amountUsd;
      matchedAsset = meta.symbol;
    }
  }
  return totalUsd > 0 ? { usd: totalUsd, asset: matchedAsset } : null;
}

function replayKeyFor(chain: ChainId, txHash: string): string {
  return `claimed:${chain}:${txHash.toLowerCase()}`;
}

/**
 * Atomic Replay Protection via Redis/KV SETNX semantics, scoped per chain.
 */
async function claimTxHashAtomically(
  chain: ChainId,
  txHash: string,
  env: Env,
  value: string
): Promise<{ claimed: boolean; error?: string }> {
  if (!env.KV_REST_API_URL || !env.KV_REST_API_TOKEN) {
    return {
      claimed: false,
      error: "Server misconfiguration: KV_REST_API_URL / KV_REST_API_TOKEN required for atomic replay protection.",
    };
  }
  const key = replayKeyFor(chain, txHash);
  const baseUrl = env.KV_REST_API_URL.replace(/\/+$/, "");
  const res = await fetch(
    `${baseUrl}/set/${encodeURIComponent(key)}/${encodeURIComponent(value)}?NX=true`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.KV_REST_API_TOKEN}`,
      },
    }
  );
  if (!res.ok) {
    throw new Error(`KV SETNX failed with HTTP ${res.status}`);
  }
  const data = (await res.json()) as { result?: string | null };
  return { claimed: data.result === "OK" };
}

async function releaseTxHashClaim(chain: ChainId, txHash: string, env: Env): Promise<void> {
  if (!env.KV_REST_API_URL || !env.KV_REST_API_TOKEN) {
    return;
  }
  const key = replayKeyFor(chain, txHash);
  const baseUrl = env.KV_REST_API_URL.replace(/\/+$/, "");
  await fetch(`${baseUrl}/del/${encodeURIComponent(key)}`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.KV_REST_API_TOKEN}`,
    },
  }).catch(() => undefined);
}

function selectTier(usdValue: number): { plan: PlanId; days: number } | null {
  for (const tier of TIERS) {
    if (usdValue >= tier.minUsd) {
      return { plan: tier.plan, days: tier.days };
    }
  }
  return null;
}

export async function handleVerifyEth(request: Request, runtimeEnv?: Env): Promise<Response> {
  if (request.method === "OPTIONS") {
    return new Response(null, {
      status: 204,
      headers: {
        "access-control-allow-origin": "*",
        "access-control-allow-methods": "POST, OPTIONS",
        "access-control-allow-headers": "content-type, authorization",
      },
    });
  }
  if (request.method !== "POST") {
    return jsonResponse({ error: "Method not allowed. Use POST." }, 405);
  }

  const env = getEnv(runtimeEnv);
  if (!env.ED25519_PRIVATE_KEY) {
    return jsonResponse(
      { error: "Server misconfiguration: ED25519_PRIVATE_KEY is required." },
      500
    );
  }

  let body: VerifyRequestBody;
  try {
    body = (await request.json()) as VerifyRequestBody;
  } catch {
    return jsonResponse({ error: "Invalid JSON body." }, 400);
  }

  const chainInput = (body.chain || "base").trim().toLowerCase();
  if (!VALID_CHAINS.has(chainInput)) {
    return jsonResponse(
      { error: "Invalid chain. Supported values: base, arbitrum, ethereum." },
      400
    );
  }
  const chain = chainInput as ChainId;
  const chainConfig = CHAIN_CONFIGS[chain];
  const rpcUrl = resolveRpcUrl(chain, env);

  const txHash = (body.txHash || "").trim().toLowerCase();
  if (!/^0x[0-9a-f]{64}$/.test(txHash)) {
    return jsonResponse({ error: "Invalid transaction hash format." }, 400);
  }

  const minConfirmations = Math.min(
    12,
    Math.max(3, Number.parseInt(env.MIN_CONFIRMATIONS || "3", 10) || 3)
  );

  try {
    const [tx, receipt, latestBlockHex] = await Promise.all([
      rpcCall<EthTransaction | null>(rpcUrl, "eth_getTransactionByHash", [txHash]),
      rpcCall<TxReceipt | null>(rpcUrl, "eth_getTransactionReceipt", [txHash]),
      rpcCall<string>(rpcUrl, "eth_blockNumber", []),
    ]);

    if (!tx || !receipt) {
      return jsonResponse(
        { error: `Transaction not found or still pending on ${chainConfig.label}.` },
        404
      );
    }
    if (receipt.status !== "0x1") {
      return jsonResponse(
        { error: `Transaction failed on ${chainConfig.label} (receipt.status !== 1).` },
        400
      );
    }

    const txBlock = parseHexBigInt(receipt.blockNumber);
    const latestBlock = parseHexBigInt(latestBlockHex);
    const confirmations = Number(latestBlock >= txBlock ? latestBlock - txBlock + 1n : 0n);
    if (confirmations < minConfirmations) {
      return jsonResponse(
        {
          error: `Insufficient confirmations on ${chainConfig.label}: ${confirmations}/${minConfirmations}. Please retry shortly.`,
          chain,
          confirmations,
          required: minConfirmations,
        },
        409
      );
    }

    let usdValue = 0;
    let asset = "USDC";

    const stable = extractStablecoinTransferUsd(receipt, chainConfig);
    if (stable && stable.usd > 0) {
      usdValue = stable.usd;
      asset = stable.asset;
    } else if (
      chainConfig.allowNativeEth &&
      (tx.to || "").toLowerCase() === RECIPIENT_WALLET
    ) {
      const valueWei = parseHexBigInt(tx.value);
      const ethAmount = Number(valueWei) / 1e18;
      if (ethAmount <= 0) {
        return jsonResponse({ error: "Transaction value is zero." }, 400);
      }
      const ethUsd = await fetchEthUsdPrice(env);
      usdValue = ethAmount * ethUsd;
      asset = "ETH";
    } else {
      const accepted = chainConfig.allowNativeEth
        ? "ETH, USDC, or USDT"
        : "native USDC";
      return jsonResponse(
        {
          error:
            `No valid ${accepted} transfer to ${RECIPIENT_WALLET} found in transaction on ${chainConfig.label}.`,
          chain,
        },
        400
      );
    }

    const tier = selectTier(usdValue);
    if (!tier) {
      const minRequired = 9.7;
      const shortfall = Math.max(0, minRequired - usdValue);
      return jsonResponse(
        {
          error:
            `Payment below minimum tier on ${chainConfig.label}: received ~$${usdValue.toFixed(2)} (${asset}), ` +
            `minimum is $${minRequired.toFixed(2)} (shortfall: $${shortfall.toFixed(2)}).`,
          chain,
          usdValue: Number(usdValue.toFixed(2)),
          minimumUsd: minRequired,
          shortfallUsd: Number(shortfall.toFixed(2)),
        },
        402
      );
    }

    // Atomic per-chain replay protection BEFORE issuing license
    const claimResult = await claimTxHashAtomically(
      chain,
      txHash,
      env,
      JSON.stringify({ plan: tier.plan, chain, ts: Date.now() })
    );
    if (claimResult.error) {
      return jsonResponse({ error: claimResult.error }, 500);
    }
    if (!claimResult.claimed) {
      return jsonResponse(
        {
          error: `Transaction hash on ${chainConfig.label} has already been claimed for a license (replay rejected).`,
          chain,
        },
        409
      );
    }

    try {
      const privateKey = await importEd25519PrivateKey(env.ED25519_PRIVATE_KEY);
      const nowSec = Math.floor(Date.now() / 1000);
      let baseExp = nowSec;
      let subject = (body.subject || tx.from || "pro-user").toLowerCase();

      if (body.existingToken && body.existingToken.trim()) {
        const publicKey = await derivePublicKeyFromPrivate(privateKey);
        const existing = await verifyExistingTokenForRenewal(body.existingToken, publicKey);
        if (existing) {
          baseExp = existing.exp;
          subject = existing.sub;
        }
      }

      const expSec = baseExp + tier.days * SECONDS_PER_DAY;
      const expiresAtIso = new Date(expSec * 1000).toISOString().replace(/\.\d{3}Z$/, "Z");
      const payload: LicensePayload = {
        sub: subject,
        plan: tier.plan,
        tier: "team",
        org: `T-Zero Pro (${tier.plan})`,
        seats: MAX_DEVICES,
        maxDevices: MAX_DEVICES,
        iat: nowSec,
        exp: expSec,
        expires_at: expiresAtIso,
        chain,
        txHash,
        features: PRO_FEATURES,
      };

      const token = await signLicenseToken(payload, privateKey);
      return jsonResponse({
        ok: true,
        token,
        chain,
        plan: tier.plan,
        daysAdded: tier.days,
        iat: nowSec,
        exp: expSec,
        expires_at: expiresAtIso,
        maxDevices: MAX_DEVICES,
        usdValue: Number(usdValue.toFixed(2)),
        asset,
        confirmations,
        renewed: baseExp > nowSec,
      });
    } catch (signErr) {
      await releaseTxHashClaim(chain, txHash, env);
      throw signErr;
    }
  } catch (err) {
    const message = err instanceof Error ? err.message : "Internal verification error.";
    return jsonResponse({ error: message, chain }, 502);
  }
}

export default async function handler(request: Request, env?: Env): Promise<Response> {
  return handleVerifyEth(request, env);
}
