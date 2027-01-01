"""Offline checkout validation and guidance helpers matching api/verify-eth.ts."""

from __future__ import annotations

from typing import Any, Dict

RECIPIENT_WALLET = "0xf36cd453f9f2be91647c006c46ff66fb41d9f0c5"
SLIPPAGE_TOLERANCE = 0.03

SUPPORTED_CHAINS: Dict[str, Dict[str, Any]] = {
    "base": {
        "label": "Base",
        "assets": ["USDC"],
        "allow_native_eth": False,
        "note": "Recommended: native USDC on Base (~$0.01 gas). Do not send bridged USDC.e.",
    },
    "arbitrum": {
        "label": "Arbitrum One",
        "assets": ["USDC"],
        "allow_native_eth": False,
        "note": "Native USDC on Arbitrum One (~$0.01 gas). Do not send bridged USDC.e.",
    },
    "ethereum": {
        "label": "Ethereum Mainnet",
        "assets": ["ETH", "USDC", "USDT"],
        "allow_native_eth": True,
        "note": "Accepts native ETH, ERC-20 USDC, or ERC-20 USDT.",
    },
}

PLAN_TIERS: Dict[str, Dict[str, Any]] = {
    "1m": {"usd": 10.0, "min_usd": round(10.0 * (1 - SLIPPAGE_TOLERANCE), 2), "days": 30},
    "3m": {"usd": 28.0, "min_usd": round(28.0 * (1 - SLIPPAGE_TOLERANCE), 2), "days": 90},
    "1y": {
        "usd": 110.0,
        "original_usd": 120.0,
        "badge": "LIMITED",
        "min_usd": round(110.0 * (1 - SLIPPAGE_TOLERANCE), 2),
        "days": 365,
    },
}


def get_chain_guidance(chain: str) -> Dict[str, Any]:
    """Return supported asset guidance for a checkout chain."""
    key = str(chain or "base").strip().lower()
    if key not in SUPPORTED_CHAINS:
        raise ValueError(f"Unsupported chain: {chain}")
    return {"chain": key, "recipient": RECIPIENT_WALLET, **SUPPORTED_CHAINS[key]}


def check_payment_amount(usd_amount: float) -> Dict[str, Any]:
    """Check which Pro plan tier a USD payment qualifies for (with slippage tolerance)."""
    value = float(usd_amount)
    for plan in ("1y", "3m", "1m"):
        tier = PLAN_TIERS[plan]
        if value >= tier["min_usd"]:
            return {"ok": True, "plan": plan, "days": tier["days"], "usd": round(value, 2)}
    min_req = PLAN_TIERS["1m"]["min_usd"]
    return {
        "ok": False,
        "plan": None,
        "days": 0,
        "usd": round(value, 2),
        "minimum_usd": min_req,
        "shortfall_usd": round(max(0.0, min_req - value), 2),
    }
