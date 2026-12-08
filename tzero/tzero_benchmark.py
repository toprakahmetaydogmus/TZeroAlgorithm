# -*- coding: utf-8 -*-
"""
Siber Akademi — T-Zero Autonomous Benchmark & Performance Optimization Engine.
Developer: Toprak Ahmet Aydoğmuş (Siber Akademi)
Version: 12.4.4
License: MIT

Measures rendered source context and local preparation time. Cost profiles are
offline simulations based on illustrative input rates.
"""

import os
import sys
import json
import time
from dataclasses import asdict, dataclass, field
from html import escape
from typing import Dict, List, Any, Optional

from tzero.tzero_packer import TokenBudgetPacker
from tzero.tzero_polyglot import _ALLOW_BPE_DOWNLOAD


@dataclass
class TierMetric:
    tier_name: str
    description: str
    token_count: int
    reduction_pct: float
    latency_ms: float
    accuracy_score: Optional[float] = None
    packer_tier: str = ""


@dataclass
class ModelBenchmarkItem:
    name: str
    provider: str
    input_rate_per_m: float
    raw_cost_per_query: float
    tzero_cost_per_query: float
    saved_per_query: float
    monthly_team_savings: float
    speedup_factor: Optional[float] = None


@dataclass
class BenchmarkReport:
    workspace_dir: str
    version: str
    total_files: int
    total_loc: int
    raw_tokens: int
    tzero_tokens: int
    tokens_saved: int
    reduction_pct: float
    raw_latency_ms: float
    tzero_latency_ms: float
    speedup_ratio: Optional[float] = None
    hallucination_rate_baseline: Optional[float] = None
    hallucination_rate_tzero: Optional[float] = None
    zero_leak_score: Optional[float] = None
    tiers: List[TierMetric] = field(default_factory=list)
    models: List[ModelBenchmarkItem] = field(default_factory=list)
    scan_latency_ms: float = 0.0
    token_count_method: str = "estimated_chars_div_4"
    cost_basis: str = "simulation_using_illustrative_input_rates"
    file_limit: int = 400


def _reduction_pct(raw_tokens: int, context_tokens: int) -> float:
    return round((raw_tokens - context_tokens) * 100 / raw_tokens, 1) if raw_tokens else 0.0


class TZeroBenchmarkEngine:
    """Measure the raw and pruned representations of the same source files."""

    MODEL_SPECS = [
        {"name": "Anthropic Claude 3.5 Sonnet", "provider": "Anthropic", "rate": 3.00},
        {"name": "OpenAI GPT-4o", "provider": "OpenAI", "rate": 2.50},
        {"name": "Google Gemini 1.5 Pro", "provider": "Google", "rate": 1.25},
        {"name": "DeepSeek V3", "provider": "DeepSeek", "rate": 0.27},
    ]

    NVIDIA_MODEL_SPECS = [
        {
            "name": "nvidia/llama-3.1-nemotron-70b-instruct",
            "provider": "NVIDIA NIM",
            "rate": 0.70,
        },
        {
            "name": "nvidia/llama-3.3-nemotron-super-49b-v1",
            "provider": "NVIDIA NIM",
            "rate": 0.45,
        },
        {
            "name": "nvidia/llama-3.1-nemotron-ultra-253b-v1",
            "provider": "NVIDIA NIM",
            "rate": 1.20,
        },
    ]

    ALL_MODEL_SPECS = MODEL_SPECS + NVIDIA_MODEL_SPECS

    QUERIES_PER_MONTH = 5500  # 10 engineers x 25 prompts/day x 22 days
    FILE_LIMIT = 400

    # The benchmark's historical tier numbering differs from the packer's.
    CONTEXT_TIERS = (
        ("Tier-1 (Overview)", "Compact source declaration map", "T-4"),
        ("Tier-2 (Smart Skeletons)", "Light skeleton with signatures and short docstrings", "T-2"),
        ("Tier-3 (Compact Skeletons)", "Ultra-pruned skeleton with signatures", "T-3"),
    )

    @classmethod
    def get_model_specs(cls, include_nvidia: bool = False) -> List[Dict[str, Any]]:
        """Returns baseline model specs, optionally extending with NVIDIA NIM / Nemotron profiles."""
        return list(cls.ALL_MODEL_SPECS if include_nvidia else cls.MODEL_SPECS)

    @classmethod
    def run_benchmark(cls, workspace_dir: str = ".", include_nvidia: bool = False) -> BenchmarkReport:
        """Measure locally rendered context without downloading a tokenizer."""
        abs_root = os.path.abspath(workspace_dir)
        start = time.perf_counter()
        offline = _ALLOW_BPE_DOWNLOAD.set(False)
        try:
            entries = TokenBudgetPacker.scan_workspace(abs_root, max_files=cls.FILE_LIMIT)
        finally:
            _ALLOW_BPE_DOWNLOAD.reset(offline)
        scan_latency_ms = (time.perf_counter() - start) * 1000

        def measure(tier: str) -> tuple[int, float]:
            start = time.perf_counter()
            # Every representation carries the same file labels and delimiters.
            rendered = "\n\n".join(
                f"## {entry.rel_path}\n```{entry.lang}\n{entry.tier_versions[tier]}\n```"
                for entry in entries
            )
            return (len(rendered) + 3) // 4, (time.perf_counter() - start) * 1000

        raw_tokens, raw_latency_ms = measure("T-1")
        tiers = []
        for name, description, packer_tier in cls.CONTEXT_TIERS:
            tokens, latency_ms = measure(packer_tier)
            tiers.append(TierMetric(
                tier_name=name,
                description=description,
                token_count=tokens,
                reduction_pct=_reduction_pct(raw_tokens, tokens),
                latency_ms=latency_ms,
                packer_tier=packer_tier,
            ))
        smart_skeleton = tiers[1]
        tzero_tokens = smart_skeleton.token_count

        models = []
        for spec in cls.get_model_specs(include_nvidia=include_nvidia):
            rate = spec["rate"]
            raw_cost = (raw_tokens / 1_000_000) * rate
            tz_cost = (tzero_tokens / 1_000_000) * rate
            saved = raw_cost - tz_cost

            models.append(ModelBenchmarkItem(
                name=spec["name"],
                provider=spec["provider"],
                input_rate_per_m=rate,
                raw_cost_per_query=raw_cost,
                tzero_cost_per_query=tz_cost,
                saved_per_query=saved,
                monthly_team_savings=saved * cls.QUERIES_PER_MONTH,
            ))

        from tzero import __version__ as tz_ver

        return BenchmarkReport(
            workspace_dir=abs_root,
            version=tz_ver,
            total_files=len(entries),
            total_loc=sum(len(entry.raw_code.splitlines()) for entry in entries),
            raw_tokens=raw_tokens,
            tzero_tokens=tzero_tokens,
            tokens_saved=raw_tokens - tzero_tokens,
            reduction_pct=smart_skeleton.reduction_pct,
            raw_latency_ms=raw_latency_ms,
            tzero_latency_ms=smart_skeleton.latency_ms,
            tiers=tiers,
            models=models,
            scan_latency_ms=scan_latency_ms,
            file_limit=cls.FILE_LIMIT,
        )

    @classmethod
    def render_cli(cls, rep: BenchmarkReport) -> None:
        """Report local measurements and clearly labeled cost simulations."""
        print(f"T-Zero local context benchmark (v{rep.version})")
        print(f"Workspace: {rep.workspace_dir}")
        print(f"Scope: {rep.total_files} source files, {rep.total_loc:,} lines (up to {rep.file_limit} files)")
        print("Method: estimated tokens from rendered text (one per four characters, rounded up)")
        print(f"Scan and preparation of all tiers: {rep.scan_latency_ms:.2f} ms")
        print(f"{'Representation':<32} {'Est. tokens':>12} {'Reduction':>11} {'Render/count ms':>17}")
        print(f"{'Raw context':<32} {rep.raw_tokens:>12,} {'baseline':>11} {rep.raw_latency_ms:>17.2f}")
        for tier in rep.tiers:
            print(
                f"{tier.tier_name:<32} {tier.token_count:>12,} "
                f"{tier.reduction_pct:>10.1f}% {tier.latency_ms:>17.2f}"
            )

        print(f"\nCost simulation using illustrative rates and {cls.QUERIES_PER_MONTH:,} requests per month (USD)")
        print(f"{'Model profile':<44} {'Raw/request':>13} {'Tier 2/request':>15} {'Monthly delta':>15}")
        for model in rep.models:
            print(
                f"{model.name:<44} {model.raw_cost_per_query:>13.4f} "
                f"{model.tzero_cost_per_query:>15.4f} {model.monthly_team_savings:>+15,.2f}"
            )

    @classmethod
    def generate_animated_svg(cls, rep: BenchmarkReport, output_file: str = "assets/tzero_terminal_benchmark.svg") -> str:
        """Render local context measurements in an animated terminal-style SVG."""
        target = os.path.abspath(output_file)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        rows = [("Raw context", rep.raw_tokens, "baseline", rep.raw_latency_ms)]
        rows.extend(
            (tier.tier_name, tier.token_count, f"{tier.reduction_pct:.1f}%", tier.latency_ms)
            for tier in rep.tiers
        )
        measurements = []
        for index, (name, tokens, reduction, latency) in enumerate(rows):
            y = 192 + index * 42
            measurements.append(f"""
    <g class="row" style="animation-delay: {index * 150}ms">
      <text x="54" y="{y}">{escape(name)}</text>
      <text x="461" y="{y}" text-anchor="end">{tokens:,}</text>
      <text x="616" y="{y}" text-anchor="end">{reduction}</text>
      <text x="856" y="{y}" text-anchor="end">{latency:.2f}</text>
    </g>""")
        height = 260 + len(rows) * 42
        svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 {height}" width="100%" height="100%">
  <title>T-Zero local context benchmark</title>
  <style>
    .mono {{ font: 15px Consolas, monospace; }}
    .row {{ animation: appear .4s ease-out both; }}
    @keyframes appear {{ from {{ opacity: 0; transform: translateY(4px); }} to {{ opacity: 1; transform: translateY(0); }} }}
    @media (prefers-reduced-motion: reduce) {{ .row {{ animation: none; }} }}
  </style>
  <rect x="20" y="20" width="880" height="{height - 40}" rx="14" fill="#0b1220" stroke="#1e293b"/>
  <rect x="20" y="20" width="880" height="38" rx="14" fill="#1e293b"/>
  <circle cx="44" cy="39" r="6" fill="#ef4444"/>
  <circle cx="63" cy="39" r="6" fill="#f59e0b"/>
  <circle cx="82" cy="39" r="6" fill="#10b981"/>
  <g class="mono" fill="#e2e8f0">
    <text x="460" y="44" text-anchor="middle">tzero benchmark (v{escape(rep.version)})</text>
    <text x="54" y="86" fill="#67e8f9">{rep.total_files} source files | {rep.total_loc:,} lines | up to {rep.file_limit} files</text>
    <text x="54" y="110" fill="#94a3b8">Estimated tokens: one per four rendered characters, rounded up.</text>
    <path d="M54 129H856" stroke="#334155"/>
    <text x="54" y="156" fill="#94a3b8">Representation</text>
    <text x="461" y="156" text-anchor="end" fill="#94a3b8">Est. tokens</text>
    <text x="616" y="156" text-anchor="end" fill="#94a3b8">Reduction</text>
    <text x="856" y="156" text-anchor="end" fill="#94a3b8">Render/count ms</text>
{"".join(measurements)}
    <path d="M54 {height - 91}H856" stroke="#334155"/>
    <text x="54" y="{height - 57}" fill="#67e8f9">Scan and preparation of all tiers: {rep.scan_latency_ms:.2f} ms</text>
  </g>
</svg>"""
        with open(target, "w", encoding="utf-8") as file:
            file.write(svg)
        return target

    @classmethod
    def export_markdown_table(cls, rep: BenchmarkReport) -> str:
        """Report context measurements and the separate cost simulation."""
        lines = [
            f"### T-Zero local context benchmark (v{rep.version})",
            "",
            f"{rep.total_files} source files and {rep.total_loc:,} lines (up to {rep.file_limit} files).",
            "Token estimates count rendered text with file labels, at one token per four characters rounded up.",
            f"Local scan and preparation of all tiers took {rep.scan_latency_ms:.2f} ms.",
            "",
            "| Representation | Estimated tokens | Reduction | Local render/count (ms) |",
            "| :--- | ---: | ---: | ---: |",
            f"| Raw context | {rep.raw_tokens:,} | baseline | {rep.raw_latency_ms:.2f} |",
        ]
        for tier in rep.tiers:
            lines.append(
                f"| {tier.tier_name} | {tier.token_count:,} | {tier.reduction_pct:.1f}% | {tier.latency_ms:.2f} |"
            )
        lines.extend([
            "",
            f"#### Cost simulation using illustrative rates and {cls.QUERIES_PER_MONTH:,} requests per month",
            "",
            "| Profile | Input rate per million (USD) | Raw per request | Tier 2 per request | Monthly delta (USD) |",
            "| :--- | ---: | ---: | ---: | ---: |",
        ])
        for model in rep.models:
            lines.append(
                f"| {model.name} | {model.input_rate_per_m:.2f} | {model.raw_cost_per_query:.4f} "
                f"| {model.tzero_cost_per_query:.4f} | {model.monthly_team_savings:+,.2f} |"
            )
        return "\n".join(lines)


class JarvisBenchmarkOptimizer:
    """Choose a measured representation within the estimated token budget."""

    @classmethod
    def auto_tune_context(
        cls,
        workspace_dir: str = ".",
        target_token_budget: int = 64000,
        *,
        report: Optional[BenchmarkReport] = None,
    ) -> Dict[str, Any]:
        """Prefer more source detail among the representations that fit."""
        if target_token_budget < 0:
            raise ValueError("target_token_budget must be non-negative")
        rep = report if report is not None else TZeroBenchmarkEngine.run_benchmark(workspace_dir)
        tier_tokens = {tier.packer_tier: tier.token_count for tier in rep.tiers}
        candidates = (
            ("Raw", "FULL_RAW_ALLOWED", rep.raw_tokens),
            ("Tier-2", "TIER_2_SMART_SKELETON", tier_tokens["T-2"]),
            ("Tier-3", "TIER_3_COMPACT_SKELETON", tier_tokens["T-3"]),
            ("Tier-1", "TIER_1_OVERVIEW", tier_tokens["T-4"]),
        )

        result = {
            "workspace": rep.workspace_dir,
            "version": rep.version,
            "raw_tokens": rep.raw_tokens,
            "target_budget": target_token_budget,
            "token_count_method": rep.token_count_method,
            "cost_basis": rep.cost_basis,
            "selected_tier": None,
            "effective_tokens": None,
            "estimated_savings_pct": None,
            "monthly_team_roi_usd": None,
        }
        if not rep.total_files:
            return {
                **result,
                "status": "NO_SOURCE",
                "strategy": None,
                "recommendation": "No supported nonempty source files were found.",
            }

        for tier, strategy, tokens in candidates:
            if tokens <= target_token_budget:
                avg_rate = (
                    sum(model.input_rate_per_m for model in rep.models) / len(rep.models)
                    if rep.models else 0.0
                )
                monthly_delta = (
                    (rep.raw_tokens - tokens) / 1_000_000
                    * avg_rate * TZeroBenchmarkEngine.QUERIES_PER_MONTH
                )
                return {
                    **result,
                    "status": "OPTIMAL",
                    "selected_tier": tier,
                    "effective_tokens": tokens,
                    "strategy": strategy,
                    "recommendation": f"Use {tier} for the scanned files ({tokens:,} estimated tokens).",
                    "estimated_savings_pct": _reduction_pct(rep.raw_tokens, tokens),
                    "monthly_team_roi_usd": monthly_delta,
                }

        minimum = min(tokens for _, _, tokens in candidates)
        return {
            **result,
            "status": "NO_FIT",
            "strategy": None,
            "recommendation": (
                f"The smallest rendered context is {minimum:,} estimated tokens. "
                f"The budget is {target_token_budget:,}."
            ),
        }


def main():
    target = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else "."
    include_nvidia = "--nvidia" in sys.argv
    rep = TZeroBenchmarkEngine.run_benchmark(target, include_nvidia=include_nvidia)

    if "--svg" in sys.argv:
        out_svg = TZeroBenchmarkEngine.generate_animated_svg(rep)
        print(f"Generated benchmark SVG at {out_svg}")
    elif "--json" in sys.argv:
        payload = asdict(rep)
        del payload["workspace_dir"]
        payload["models"] = [
            {
                "name": model.name,
                "raw_cost": model.raw_cost_per_query,
                "tzero_cost": model.tzero_cost_per_query,
                "monthly_savings": model.monthly_team_savings,
            }
            for model in rep.models
        ]
        print(json.dumps(payload, indent=2))
    elif "--markdown" in sys.argv:
        print(TZeroBenchmarkEngine.export_markdown_table(rep))
    else:
        TZeroBenchmarkEngine.render_cli(rep)


if __name__ == "__main__":
    main()
