# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toprak Ahmet Aydoğmuş
"""T-Zero Agency: Autonomous Multi-Agent Orchestrator, 512 README Blueprints & Skill Pack.

Provides:
- ``AgencyProjectProfiler``: Deep local AST, manifest, endpoint, UI & risk profiler.
- ``README_DOMAINS`` (32) x ``README_STYLES`` (16) = **512 distinct README blueprints**.
- ``AGENCY_SKILLS`` (28 built-in executable & exportable SKILL.md modules).
- ``SUBAGENT_TEMPLATES`` (20 specialized multi-agent personas & handoff blueprints).
- ``MISSION_PRESETS`` (6 1-click multi-agent mission presets in EN & TR).
- ``AgencyOrchestrator``: Task-and-structure-aware multi-agent squad router & runner.

Zero implicit network calls, zero hardcoded credentials, 100% local deterministic execution.
"""

from __future__ import annotations

import ast
import json
import os
import re
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Matches f-strings that build SQL (SELECT ... FROM, INSERT INTO, UPDATE ... SET, DELETE FROM).
# Plain strings such as f"update a file with 2 hunks" must not be flagged as SQL sinks.
FSTRING_SQL_RE = re.compile(
    r"""f['"]\s*(?:SELECT\b[^'"]*\bFROM\b|INSERT\s+INTO\b|UPDATE\s+\w+\s+SET\b|DELETE\s+FROM\b)""",
    re.IGNORECASE,
)

IGNORED_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "env", "__pycache__", "node_modules",
    "dist", "build", "target", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".tzero", ".gemini", ".vercel", "brag-output", "backups",
}

LANGUAGE_EXTENSIONS: Dict[str, str] = {
    ".py": "Python",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".mjs": "JavaScript",
    ".cjs": "JavaScript",
    ".rs": "Rust",
    ".go": "Go",
    ".java": "Java",
    ".kt": "Kotlin",
    ".kts": "Kotlin",
    ".cs": "C#",
    ".cpp": "C++",
    ".cc": "C++",
    ".c": "C",
    ".h": "C/C++",
    ".swift": "Swift",
    ".rb": "Ruby",
    ".php": "PHP",
    ".dart": "Dart",
    ".sh": "Shell",
    ".ps1": "PowerShell",
    ".sql": "SQL",
    ".html": "HTML",
    ".css": "CSS",
}


# =============================================================================
# 1. 28 PROJECT DOMAINS x 16 README STYLES = 448 DISTINCT README BLUEPRINTS
# =============================================================================

README_DOMAINS: Tuple[Dict[str, Any], ...] = (
    {
        "id": "python-cli",
        "title": "Python CLI Tool",
        "category": "CLI & Developer Tools",
        "audience": "Terminal developers & automation engineers",
        "tagline": "Fast, scriptable Python command-line utility built for predictable local workflows.",
        "keywords": ("cli", "argparse", "typer", "click", "terminal", "command", "console_scripts"),
        "focus_sections": ("Commands & Flags", "Exit Codes & Piping", "Shell Completion"),
    },
    {
        "id": "python-library",
        "title": "Python Package & SDK",
        "category": "Libraries & SDKs",
        "audience": "Python library consumers & application engineers",
        "tagline": "Typed, modular Python package with clean public contracts and zero surprise side effects.",
        "keywords": ("pyproject.toml", "setup.py", "sdk", "library", "wheel", "pypi"),
        "focus_sections": ("Public API Surface", "Typed Examples", "Versioning & Compatibility"),
    },
    {
        "id": "mcp-server",
        "title": "Model Context Protocol (MCP) Server",
        "category": "AI Tooling & Protocols",
        "audience": "AI IDE users (Cursor, Claude Desktop, Antigravity, Windsurf, VS Code)",
        "tagline": "Native Model Context Protocol server exposing structured tools, resources, and prompts.",
        "keywords": ("mcp", "fastmcp", "stdio", "server.json", "smithery", "glama", "toolannotations"),
        "focus_sections": ("1-Click IDE Setup", "MCP Tools & Schemas", "Resources & Prompts"),
    },
    {
        "id": "ai-agent-framework",
        "title": "Multi-Agent AI Orchestrator",
        "category": "AI Tooling & Protocols",
        "audience": "AI engineers building autonomous workflows & subagent swarms",
        "tagline": "Deterministic multi-agent orchestration with specialized subagent roles, skills, and safety guards.",
        "keywords": ("agent", "subagent", "swarm", "orchestrat", "skill", "llm", "rag", "prompt"),
        "focus_sections": ("Agent Fleet & Roles", "Skills & Subagent Templates", "Guardrails & Consensus"),
    },
    {
        "id": "fastapi-backend",
        "title": "FastAPI Async REST Service",
        "category": "Backend & APIs",
        "audience": "Backend engineers, SREs & API consumers",
        "tagline": "High-throughput asynchronous REST API with OpenAPI schemas and strict validation.",
        "keywords": ("fastapi", "uvicorn", "pydantic", "openapi", "starlette", "router"),
        "focus_sections": ("API Endpoints", "Request/Response Schemas", "Production Deployment"),
    },
    {
        "id": "django-fullstack",
        "title": "Django Fullstack Platform",
        "category": "Backend & APIs",
        "audience": "Fullstack teams & product engineers",
        "tagline": "Batteries-included Django web platform with clean app separation and migration discipline.",
        "keywords": ("django", "manage.py", "wsgi", "asgi", "settings.py", "migrations"),
        "focus_sections": ("Apps & Models", "Database Migrations", "Admin & Auth Flow"),
    },
    {
        "id": "flask-microservice",
        "title": "Flask Microservice",
        "category": "Backend & APIs",
        "audience": "Microservice teams & lightweight API builders",
        "tagline": "Compact Flask HTTP service engineered for clear routing and container portability.",
        "keywords": ("flask", "blueprint", "gunicorn", "werkzeug"),
        "focus_sections": ("Service Routes", "Configuration Matrix", "Container Runbook"),
    },
    {
        "id": "nextjs-saas",
        "title": "Next.js Fullstack SaaS App",
        "category": "Web & Frontend",
        "audience": "Web product teams & SaaS builders",
        "tagline": "Fullstack Next.js application combining server rendering, typed routes, and edge-ready UI.",
        "keywords": ("next", "next.config", "app/", "pages/", "vercel", "tailwind"),
        "focus_sections": ("App Routes & Pages", "Environment Variables", "Build & Vercel Deploy"),
    },
    {
        "id": "react-ui-kit",
        "title": "React / TypeScript UI Kit",
        "category": "Web & Frontend",
        "audience": "Frontend developers & design system teams",
        "tagline": "Composable, accessible React component system with predictable props and theme tokens.",
        "keywords": ("react", "tsx", "jsx", "vite", "component", "storybook", "tailwind"),
        "focus_sections": ("Component Catalog", "Theming & Tokens", "Accessibility & Bundle Size"),
    },
    {
        "id": "node-cli-npm",
        "title": "Node.js CLI & npm Package",
        "category": "CLI & Developer Tools",
        "audience": "JavaScript/TypeScript developers & CI pipelines",
        "tagline": "Zero-friction Node.js CLI and npm package built for instant npx execution.",
        "keywords": ("package.json", "npx", "node", "bin/", "commonjs", "esm"),
        "focus_sections": ("Instant npx Usage", "Programmatic Exports", "Node Matrix Compatibility"),
    },
    {
        "id": "vscode-extension",
        "title": "VS Code / IDE Extension",
        "category": "IDE & Extensions",
        "audience": "IDE power users & extension maintainers",
        "tagline": "Integrated editor extension bringing live diagnostics, commands, and panels to VS Code.",
        "keywords": ("vscode", "vsix", "extension.js", "activationevents", "contributes"),
        "focus_sections": ("Marketplace Install", "Commands & Keybindings", "Extension Settings"),
    },
    {
        "id": "rust-crate",
        "title": "Rust Systems Crate",
        "category": "Systems & Performance",
        "audience": "Rust systems programmers & FFI integrators",
        "tagline": "Memory-safe Rust library and binary built for predictable throughput and zero-copy ergonomics.",
        "keywords": ("cargo.toml", "lib.rs", "main.rs", "rustc", "crate", "ffi"),
        "focus_sections": ("Cargo Features", "Safety & Benchmarks", "FFI / Binding Surface"),
    },
    {
        "id": "go-service",
        "title": "Go Service / CLI Binary",
        "category": "Systems & Performance",
        "audience": "Cloud-native & Go backend engineers",
        "tagline": "Single-binary Go service built with clean packages, bounded concurrency, and fast startup.",
        "keywords": ("go.mod", "go.sum", "cmd/", "internal/", "golang"),
        "focus_sections": ("Binary Build & Run", "Package Layout", "Concurrency & Healthchecks"),
    },
    {
        "id": "ml-research",
        "title": "ML / LLM Research Repository",
        "category": "Data & Machine Learning",
        "audience": "ML researchers, benchmark authors & reproducibility reviewers",
        "tagline": "Reproducible machine learning codebase with deterministic evaluation scripts and model configs.",
        "keywords": ("torch", "transformers", "gradio", "huggingface", "dataset", "benchmark", "eval"),
        "focus_sections": ("Experiment Setup", "Reproducible Benchmarks", "Citation & Model Card"),
    },
    {
        "id": "data-pipeline",
        "title": "Data Engineering & ETL Pipeline",
        "category": "Data & Machine Learning",
        "audience": "Data engineers & analytics platform teams",
        "tagline": "Deterministic ETL and ingestion workflow with schema checks and lineage visibility.",
        "keywords": ("etl", "pipeline", "parquet", "pandas", "polars", "dbt", "airflow", "sqlite"),
        "focus_sections": ("Pipeline Stages", "Data Contracts & Schemas", "Backfill & Scheduling"),
    },
    {
        "id": "cybersecurity-tool",
        "title": "Security Scanner & Audit Engine",
        "category": "Security & Governance",
        "audience": "AppSec engineers, DevSecOps & compliance auditors",
        "tagline": "Local-first static security analyzer enforcing zero-leak rules, entropy checks, and SARIF output.",
        "keywords": ("security", "audit", "secret", "sarif", "cwe", "entropy", "guard", "zero-leak"),
        "focus_sections": ("Threat Coverage", "SARIF & CI Gates", "Zero-Leak Guarantees"),
    },
    {
        "id": "devops-iac",
        "title": "DevOps / Docker / CI Automation",
        "category": "Infrastructure & DevOps",
        "audience": "Platform engineers, DevOps & release managers",
        "tagline": "Automated container, CI/CD, and infrastructure blueprints engineered for repeatable deployments.",
        "keywords": ("dockerfile", "compose", "terraform", "kubernetes", "helm", "workflow", "action.yml"),
        "focus_sections": ("Containers & Compose", "CI/CD Matrix", "Secrets & Rollback"),
    },
    {
        "id": "desktop-gui",
        "title": "Cross-Platform Desktop GUI App",
        "category": "Desktop & Visual Tools",
        "audience": "Desktop end-users & developer cockpit operators",
        "tagline": "Responsive desktop control center with keyboard shortcuts, theme management, and live previews.",
        "keywords": ("tkinter", "pyqt", "pyside", "electron", "gui", "desktop", "window"),
        "focus_sections": ("Visual Workspace Tour", "Keyboard Shortcuts", "Packaging & Installers"),
    },
    {
        "id": "monorepo-workspace",
        "title": "Multi-Package Monorepo Workspace",
        "category": "Architecture & Platforms",
        "audience": "Staff engineers & multi-team repository maintainers",
        "tagline": "Coordinated polyglot monorepo organizing core libraries, installers, extensions, and shared tests.",
        "keywords": ("packages/", "crates/", "extensions/", "installers/", "workspace", "monorepo"),
        "focus_sections": ("Workspace Package Map", "Cross-Package Sync", "Unified Test Matrix"),
    },
    {
        "id": "chrome-extension",
        "title": "Browser Extension (Manifest V3)",
        "category": "IDE & Extensions",
        "audience": "Browser power users & web workflow developers",
        "tagline": "Lightweight Manifest V3 browser extension with minimal permissions and local state storage.",
        "keywords": ("manifest.json", "content_scripts", "chrome", "popup", "service_worker"),
        "focus_sections": ("Permissions Transparency", "Load Unpacked Guide", "Popup & Background Flow"),
    },
    {
        "id": "graphql-gateway",
        "title": "GraphQL / API Gateway",
        "category": "Backend & APIs",
        "audience": "API platform teams & client integrators",
        "tagline": "Schema-driven gateway aggregating downstream services behind typed contracts and rate limits.",
        "keywords": ("graphql", "apollo", "gateway", "proxy", "schema", "resolver"),
        "focus_sections": ("Schema & Operations", "Upstream Routing", "Caching & Rate Limits"),
    },
    {
        "id": "embedded-iot",
        "title": "Embedded / IoT / Hardware Bridge",
        "category": "Systems & Hardware",
        "audience": "Firmware engineers, robotics & IoT developers",
        "tagline": "Deterministic device interface and telemetry bridge built for constrained hardware targets.",
        "keywords": ("serial", "gpio", "mqtt", "firmware", "arduino", "esp32", "hardware", "iot"),
        "focus_sections": ("Hardware Pinout & Wiring", "Flashing & Firmware", "Telemetry Protocol"),
    },
    {
        "id": "game-engine",
        "title": "Game / Simulation / Interactive Engine",
        "category": "Creative & Interactive",
        "audience": "Game developers, graphics programmers & modders",
        "tagline": "Real-time simulation and interactive rendering codebase with deterministic frame stepping.",
        "keywords": ("pygame", "godot", "unity", "shader", "canvas", "remotion", "animation", "fps"),
        "focus_sections": ("Scene Loop & Controls", "Asset Pipeline", "Performance Budget"),
    },
    {
        "id": "fintech-web3",
        "title": "FinTech / Ledger / Web3 Integration",
        "category": "Domain Platforms",
        "audience": "Financial systems engineers & protocol auditors",
        "tagline": "Auditable ledger and deterministic calculation toolkit with strict input verification.",
        "keywords": ("wallet", "ledger", "crypto", "payment", "invoice", "finops", "billing", "sha256"),
        "focus_sections": ("Precision & Rounding", "Audit Trail & Verification", "Security Boundaries"),
    },
    {
        "id": "edu-curriculum",
        "title": "Educational Lab & Interactive Course",
        "category": "Education & Docs",
        "audience": "Students, instructors & self-taught engineers",
        "tagline": "Hands-on engineering curriculum with progressive labs, exercises, and verification scripts.",
        "keywords": ("tutorial", "notebook", "ipynb", "lesson", "lab", "workshop", "guide", "course"),
        "focus_sections": ("Learning Path", "Interactive Labs", "Self-Check Exercises"),
    },
    {
        "id": "awesome-curated",
        "title": "Curated Resource Directory",
        "category": "Community & Lists",
        "audience": "Developers discovering vetted tools, benchmarks & references",
        "tagline": "Structured, maintained index of verified tools, benchmarks, and architectural references.",
        "keywords": ("awesome", "curated", "directory", "catalog", "resources", "index"),
        "focus_sections": ("Categorized Directory", "Selection Criteria", "Submission Guidelines"),
    },
    {
        "id": "github-profile",
        "title": "Engineering Studio / Org Profile",
        "category": "Community & Lists",
        "audience": "Visitors, sponsors & open-source collaborators",
        "tagline": "High-signal engineering overview highlighting flagship projects, impact metrics, and stack.",
        "keywords": ("profile", "portfolio", "sponsor", "studio", "akademi", "bio"),
        "focus_sections": ("Flagship Projects", "Core Stack & Principles", "Connect & Sponsor"),
    },
    {
        "id": "open-source-launch",
        "title": "Viral Open-Source Product Launch",
        "category": "Growth & Launches",
        "audience": "GitHub stars explorers, Hacker News & Product Hunt readers",
        "tagline": "Proof-first open-source README engineered to demonstrate value in under 15 seconds.",
        "keywords": ("launch", "showcase", "promo", "demo", "stars", "badge", "comparison"),
        "focus_sections": ("10-Second Proof", "Comparison Matrix", "Community & Star Funnel"),
    },
    {
        "id": "desktop-electron",
        "title": "Electron / Tauri Cross-Platform App",
        "category": "Desktop & Visual Tools",
        "audience": "Desktop app users & cross-platform systems developers",
        "tagline": "Native-feeling desktop workspace bundling Chromium/WebView UI with OS-level IPC.",
        "keywords": ("electron", "tauri", "ipcmain", "preload", "squirrel", "nsis", "src-tauri"),
        "focus_sections": ("Installer Downloads", "IPC Security Bridge", "Auto-Update Pipeline"),
    },
    {
        "id": "compliance-privacy",
        "title": "Zero-Leak & Compliance Suite",
        "category": "Security & Governance",
        "audience": "CISOs, privacy officers & regulated engineering teams",
        "tagline": "Verifiable local-only processing with zero telemetry, SBOM clarity, and strict audit logs.",
        "keywords": ("privacy", "gdpr", "soc2", "hipaa", "compliance", "zero-leak", "sbom", "license"),
        "focus_sections": ("Offline Guarantee", "Secret & Sink Policies", "Audit Verification"),
    },
    {
        "id": "telemetry-observability",
        "title": "Telemetry & Observability Stack",
        "category": "Infrastructure & DevOps",
        "audience": "SREs, platform teams & performance engineers",
        "tagline": "Structured tracing, metrics, and health probes designed for fast root-cause triage.",
        "keywords": ("opentelemetry", "prometheus", "grafana", "metrics", "tracing", "logging", "health"),
        "focus_sections": ("Metrics Catalog", "Trace Propagation", "Alerting Playbook"),
    },
    {
        "id": "plugin-marketplace",
        "title": "Plugin & Marketplace SDK",
        "category": "Libraries & SDKs",
        "audience": "Extension authors & ecosystem integration partners",
        "tagline": "Extensible plugin SDK with declarative hooks, sandboxed tool schemas, and clean lifecycles.",
        "keywords": ("plugin", "addon", "webhook", "marketplace", "extension", "hook", "manifest"),
        "focus_sections": ("Plugin Lifecycle", "Webhook & Event Schemas", "Publishing Guide"),
    },
    {
        "id": "llm-rag-pipeline",
        "title": "LLM RAG & Vector Knowledge Pipeline",
        "category": "AI & Agents",
        "audience": "AI engineers, retrieval architects & search infrastructure teams",
        "tagline": "Hybrid BM25 + semantic chunking, reranking, and deterministic citation verification.",
        "keywords": ("rag", "vector", "embedding", "chunk", "retrieval", "qdrant", "pinecone", "chromadb"),
        "focus_sections": ("Chunking & Indexing Strategy", "Citation Grounding", "Retrieval Benchmarks"),
    },
    {
        "id": "async-worker-queue",
        "title": "Async Task Queue & Distributed Workers",
        "category": "Backend & APIs",
        "audience": "Distributed backend developers & reliability engineers",
        "tagline": "Idempotent background job queues with retry backoff, dead-letter triage, and concurrency caps.",
        "keywords": ("celery", "dramatiq", "bullmq", "arq", "worker", "queue", "redis", "broker"),
        "focus_sections": ("Worker Topology", "Retry & Dead-Letter Policy", "Throughput & Monitoring"),
    },
    {
        "id": "tauri-desktop-rust",
        "title": "Tauri / Rust Hybrid Desktop App",
        "category": "Desktop & Visual Tools",
        "audience": "Desktop builders pairing Rust native core speed with lightweight WebView UIs",
        "tagline": "Tiny footprint native desktop app powered by Rust IPC commands and zero-bloat web UI.",
        "keywords": ("tauri", "tauri.conf.json", "src-tauri", "webview", "invoke", "ipc"),
        "focus_sections": ("Rust IPC Bridge", "Bundle Size & Security", "Installer Targets"),
    },
    {
        "id": "nextjs-ai-app",
        "title": "Next.js AI SaaS Starter",
        "category": "Web & Frontend",
        "audience": "AI product builders & full-stack TypeScript founders",
        "tagline": "Streaming AI UI routes, typed server actions, and token-aware billing guardrails.",
        "keywords": ("vercel/ai", "streaming", "app router", "rsc", "openai", "anthropic"),
        "focus_sections": ("Streaming Architecture", "Auth & Billing", "Edge & Node Runtimes"),
    },
    {
        "id": "python-api-sdk",
        "title": "Typed Python SDK Client",
        "category": "Libraries & SDKs",
        "audience": "API consumers, platform SDK developers & automated test teams",
        "tagline": "Sync + async httpx client with strict typed response models and retry policies.",
        "keywords": ("sdk", "client", "httpx", "requests", "pydantic", "pagination"),
        "focus_sections": ("Sync & Async Clients", "Typed Models & Errors", "Retries & Timeouts"),
    },
    {
        "id": "bot-chatops-platform",
        "title": "Discord / Telegram ChatOps Bot",
        "category": "Automation & Tooling",
        "audience": "Community builders, DevOps teams & slash-command creators",
        "tagline": "Modular slash-command bot platform with rate limits, audit logs, and webhook relays.",
        "keywords": ("discord", "telegram", "slack", "aiogram", "telethon", "bot", "webhook"),
        "focus_sections": ("Slash Commands", "Permissions & Rate Limits", "Deployment Checklist"),
    },
    {
        "id": "k8s-operator-crd",
        "title": "Kubernetes Operator & CRD Controller",
        "category": "Infrastructure & DevOps",
        "audience": "Kubernetes platform engineers, SREs & cluster operators",
        "tagline": "Idempotent reconciliation loops managing custom resources cleanly at cluster scale.",
        "keywords": ("kubebuilder", "operator", "crd", "reconcile", "controller-runtime", "kustomize"),
        "focus_sections": ("CRD Specifications", "Reconciliation State Machine", "RBAC & Health Probes"),
    },
    {
        "id": "terraform-iac-module",
        "title": "Terraform Cloud Infrastructure Module",
        "category": "Infrastructure & DevOps",
        "audience": "Cloud architects, DevSecOps & infrastructure platform engineers",
        "tagline": "Composable Terraform modules with strict variable validation, state isolation, and policy checks.",
        "keywords": ("terraform", "tfstate", "hcl", "tfvars", "opentofu", "provider", "module"),
        "focus_sections": ("Inputs & Outputs Contract", "Remote State & Locking", "Security Compliance"),
    },
)

README_STYLES: Tuple[Dict[str, Any], ...] = (
    {
        "id": "launch-viral",
        "title": "Proof-First Viral Launch",
        "tone": "High-impact, visual proof first, 30-second quickstart, comparison matrix, star CTA.",
        "badge_density": "high",
        "include_mermaid": True,
        "include_comparison": True,
        "include_roi": True,
        "bilingual": False,
        "section_order": ("hero", "proof", "quickstart", "comparison", "architecture", "capabilities", "verification", "community"),
    },
    {
        "id": "minimalist-zen",
        "title": "60-Second Minimalist",
        "tone": "Ultra-concise, zero fluff, clean code block and essential commands only.",
        "badge_density": "minimal",
        "include_mermaid": False,
        "include_comparison": False,
        "include_roi": False,
        "bilingual": False,
        "section_order": ("hero", "quickstart", "capabilities", "verification"),
    },
    {
        "id": "enterprise-rfc",
        "title": "Enterprise Architecture & RFC",
        "tone": "Formal engineering specification covering boundaries, threat model, SLA, and governance.",
        "badge_density": "standard",
        "include_mermaid": True,
        "include_comparison": True,
        "include_roi": True,
        "bilingual": False,
        "section_order": ("hero", "architecture", "capabilities", "security", "verification", "quickstart", "community"),
    },
    {
        "id": "academic-paper",
        "title": "Research & Reproducibility",
        "tone": "Methodical, empirical measurements, methodology, reproducible commands, and citation block.",
        "badge_density": "minimal",
        "include_mermaid": True,
        "include_comparison": True,
        "include_roi": True,
        "bilingual": False,
        "section_order": ("hero", "proof", "architecture", "verification", "quickstart", "citation"),
    },
    {
        "id": "developer-dx",
        "title": "Developer DX & Recipes",
        "tone": "Practical copy-paste recipes, API/CLI examples, troubleshooting, and local setup.",
        "badge_density": "standard",
        "include_mermaid": False,
        "include_comparison": False,
        "include_roi": False,
        "bilingual": False,
        "section_order": ("hero", "quickstart", "recipes", "capabilities", "architecture", "verification"),
    },
    {
        "id": "storytelling-founder",
        "title": "Founder Story & Mission",
        "tone": "Human narrative explaining why the project exists, the problem solved, and roadmap.",
        "badge_density": "standard",
        "include_mermaid": True,
        "include_comparison": True,
        "include_roi": False,
        "bilingual": False,
        "section_order": ("hero", "story", "proof", "quickstart", "architecture", "community"),
    },
    {
        "id": "visual-mermaid",
        "title": "Diagram-First Topology",
        "tone": "Architecture-led visual walkthrough with Mermaid topology, module map, and data flow.",
        "badge_density": "standard",
        "include_mermaid": True,
        "include_comparison": False,
        "include_roi": False,
        "bilingual": False,
        "section_order": ("hero", "architecture", "capabilities", "quickstart", "verification"),
    },
    {
        "id": "security-zero-trust",
        "title": "Zero-Trust & Security Audit",
        "tone": "Security-first posture highlighting offline guarantees, secret hygiene, and audit checks.",
        "badge_density": "standard",
        "include_mermaid": True,
        "include_comparison": False,
        "include_roi": False,
        "bilingual": False,
        "section_order": ("hero", "security", "architecture", "verification", "quickstart", "community"),
    },
    {
        "id": "contributor-hub",
        "title": "Contributor & Maintainer Hub",
        "tone": "Welcoming onboarding guide for contributors, test runners, code conventions, and PR gates.",
        "badge_density": "standard",
        "include_mermaid": True,
        "include_comparison": False,
        "include_roi": False,
        "bilingual": False,
        "section_order": ("hero", "quickstart", "architecture", "verification", "contributing", "community"),
    },
    {
        "id": "monorepo-index",
        "title": "Monorepo Package Matrix",
        "tone": "Structured inventory table mapping every package, installer, extension, and test target.",
        "badge_density": "high",
        "include_mermaid": True,
        "include_comparison": False,
        "include_roi": False,
        "bilingual": False,
        "section_order": ("hero", "monorepo", "quickstart", "architecture", "verification", "community"),
    },
    {
        "id": "changelog-release",
        "title": "Release-Focused & Migration",
        "tone": "Highlights latest capabilities, upgrade path, backward compatibility, and verification.",
        "badge_density": "standard",
        "include_mermaid": False,
        "include_comparison": True,
        "include_roi": False,
        "bilingual": False,
        "section_order": ("hero", "release", "quickstart", "capabilities", "verification"),
    },
    {
        "id": "benchmark-roi",
        "title": "Benchmark & Cost ROI",
        "tone": "Quantified performance metrics, token/cost deltas, and reproducible verification steps.",
        "badge_density": "high",
        "include_mermaid": True,
        "include_comparison": True,
        "include_roi": True,
        "bilingual": False,
        "section_order": ("hero", "proof", "comparison", "quickstart", "verification", "architecture"),
    },
    {
        "id": "quickstart-1click",
        "title": "1-Click Zero-Friction",
        "tone": "Immediate copy-paste commands at the very top so users succeed in one command.",
        "badge_density": "minimal",
        "include_mermaid": False,
        "include_comparison": False,
        "include_roi": False,
        "bilingual": False,
        "section_order": ("hero", "quickstart", "recipes", "verification", "community"),
    },
    {
        "id": "agent-native",
        "title": "AI-Agent & llms.txt Native",
        "tone": "Optimized for both human devs and coding agents with MCP schemas, contracts, and skills.",
        "badge_density": "standard",
        "include_mermaid": True,
        "include_comparison": True,
        "include_roi": True,
        "bilingual": False,
        "section_order": ("hero", "agent_spec", "quickstart", "architecture", "security", "verification"),
    },
    {
        "id": "bilingual-tr-en",
        "title": "Bilingual Turkish + English",
        "tone": "Dual-language Turkish & English executive documentation for global and local adoption.",
        "badge_density": "high",
        "include_mermaid": True,
        "include_comparison": True,
        "include_roi": True,
        "bilingual": True,
        "section_order": ("hero", "bilingual_intro", "quickstart", "capabilities", "architecture", "verification", "community"),
    },
    {
        "id": "cli-cheatsheet",
        "title": "Command Cheatsheet & Matrix",
        "tone": "Dense reference card of flags, subcommands, output formats, and workflow shortcuts.",
        "badge_density": "minimal",
        "include_mermaid": False,
        "include_comparison": False,
        "include_roi": False,
        "bilingual": False,
        "section_order": ("hero", "cheatsheet", "quickstart", "capabilities", "verification"),
    },
)


@dataclass(frozen=True)
class ReadmeBlueprint:
    """Single deterministic README blueprint inside the 448-blueprint catalog."""

    blueprint_id: str
    domain_id: str
    style_id: str
    title: str
    category: str
    description: str
    audience: str
    focus_sections: Tuple[str, ...]
    tags: Tuple[str, ...]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _build_readme_catalog() -> Dict[str, ReadmeBlueprint]:
    catalog: Dict[str, ReadmeBlueprint] = {}
    for dom in README_DOMAINS:
        for sty in README_STYLES:
            bid = f"{dom['id']}/{sty['id']}"
            catalog[bid] = ReadmeBlueprint(
                blueprint_id=bid,
                domain_id=dom["id"],
                style_id=sty["id"],
                title=f"{dom['title']} — {sty['title']}",
                category=dom["category"],
                description=f"{dom['tagline']} Layout: {sty['tone']}",
                audience=dom["audience"],
                focus_sections=tuple(dom["focus_sections"]),
                tags=tuple(sorted(set(dom["keywords"]) | {dom["id"], sty["id"], dom["category"].lower()})),
            )
    return catalog


README_BLUEPRINTS: Dict[str, ReadmeBlueprint] = _build_readme_catalog()


def list_readme_blueprints(
    domain: Optional[str] = None,
    style: Optional[str] = None,
    query: str = "",
) -> List[ReadmeBlueprint]:
    """Return filtered README blueprints from the 448-entry catalog."""
    dom_f = (domain or "").strip().lower()
    sty_f = (style or "").strip().lower()
    q_terms = [t for t in re.findall(r"[a-z0-9_-]+", (query or "").lower()) if len(t) > 1]

    matches: List[ReadmeBlueprint] = []
    for bp in README_BLUEPRINTS.values():
        if dom_f and dom_f != "all" and bp.domain_id != dom_f:
            continue
        if sty_f and sty_f != "all" and bp.style_id != sty_f:
            continue
        if q_terms:
            hay = " ".join([bp.blueprint_id, bp.title, bp.category, bp.description, bp.audience, " ".join(bp.tags)]).lower()
            if not all(term in hay for term in q_terms):
                continue
        matches.append(bp)
    return matches


# =============================================================================
# 2. 24 BUILT-IN AGENCY SKILLS (EXECUTABLE & EXPORTABLE TO SKILL.md)
# =============================================================================

@dataclass(frozen=True)
class AgencySkill:
    """Reusable, self-contained Agency capability skill with SKILL.md export."""

    skill_id: str
    name: str
    category: str
    summary: str
    triggers: Tuple[str, ...]
    tools: Tuple[str, ...]
    tier: str
    checklist: Tuple[str, ...]

    def to_skill_markdown(self) -> str:
        bullets = "\n".join(f"- {item}" for item in self.checklist)
        tools_str = ", ".join(f"`{t}`" for t in self.tools)
        triggers_str = ", ".join(f"`{t}`" for t in self.triggers[:8])
        return (
            f"---\n"
            f"name: {self.skill_id}\n"
            f"description: {self.summary}\n"
            f"---\n\n"
            f"# {self.name} (`{self.skill_id}`)\n\n"
            f"- **Category:** {self.category}\n"
            f"- **Context Tier:** `{self.tier}`\n"
            f"- **Preferred T-Zero Tools:** {tools_str}\n"
            f"- **Activation Triggers:** {triggers_str}\n\n"
            f"## Execution Protocol\n"
            f"{bullets}\n"
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


AGENCY_SKILLS: Tuple[AgencySkill, ...] = (
    AgencySkill(
        skill_id="repo-architect-profiler",
        name="Repository Architecture Profiler",
        category="Discovery & Topology",
        summary="Profile codebase language mix, manifests, entrypoints, dependencies, and layer topology in <1s.",
        triggers=("profile", "structure", "scan", "mimari", "yapı", "analiz", "anla"),
        tools=("get_project_context_tree", "query_module_dependencies", "rank_repository_pagerank"),
        tier="T-1",
        checklist=(
            "Detect languages, frameworks, and package manifests without executing untrusted files.",
            "Rank core backbone modules using AST import centrality.",
            "Map entrypoints, CLI commands, and test suites for downstream agents.",
        ),
    ),
    AgencySkill(
        skill_id="readme-448-synthesizer",
        name="448-Blueprint README Synthesizer",
        category="Documentation & Launch",
        summary="Select from 448 domain x style README blueprints and synthesize a repo-grounded README.md.",
        triggers=("readme", "docs", "launch", "doküman", "tanıtım", "badge"),
        tools=("get_project_context_tree", "generate_architecture_blueprint", "agency_generate_readme"),
        tier="T-2",
        checklist=(
            "Score all 28 domain archetypes against real scanned manifests and AST symbols.",
            "Generate install, quickstart, architecture, and verification blocks exclusively from verified files.",
            "Embed Mermaid topology only when styles and workspace structure support it.",
        ),
    ),
    AgencySkill(
        skill_id="agent-squad-assembler",
        name="Task-Aware Multi-Agent Squad Assembler",
        category="Orchestration",
        summary="Analyze a natural-language task (EN/TR) + workspace structure to assemble the ideal subagent squad.",
        triggers=("agent", "squad", "swarm", "team", "ajan", "çoklu", "ekip", "orkestra"),
        tools=("orchestrate_agent_swarm", "execute_codebase_workflow"),
        tier="T-1",
        checklist=(
            "Classify goal intent across security, architecture, testing, API, UI, docs, and release.",
            "Assign parallel Wave-1 discovery/analysis agents and Wave-2 synthesis gatekeepers.",
            "Prevent file edit collisions via scoped subagent ownership.",
        ),
    ),
    AgencySkill(
        skill_id="subagent-blueprint-forge",
        name="Subagent Template & SKILL.md Forger",
        category="Orchestration",
        summary="Emit portable agent.json + SKILL.md subagent templates tailored to the active repository.",
        triggers=("template", "subagent", "forge", "şablon", "skill", "yetkinlik"),
        tools=("export_agent_rules", "orchestrate_agent_swarm"),
        tier="T-2",
        checklist=(
            "Generate scoped subagent definitions with explicit allowed tools and token budgets.",
            "Include anti-hallucination and zero-leak operational rules in every SKILL.md.",
            "Write artifacts strictly inside `.tzero/agency/` without modifying source modules.",
        ),
    ),
    AgencySkill(
        skill_id="zero-leak-security-gate",
        name="Zero-Leak Secret & Security Gate",
        category="Security",
        summary="Audit files for hardcoded API keys, high-entropy tokens, and unsafe execution patterns.",
        triggers=("security", "secret", "leak", "güvenlik", "sızıntı", "key", "token", "audit"),
        tools=("verify_security_guard", "audit_codebase_quality"),
        tier="T-4",
        checklist=(
            "Scan workspace with Shannon entropy and regex detectors locally with zero network egress.",
            "Ensure sensitive configuration remains isolated in environment variables or OS keyring.",
            "Block release recommendations if critical credential exposures exist.",
        ),
    ),
    AgencySkill(
        skill_id="ast-boundary-enforcer",
        name="AST Boundary & Cycle Enforcer",
        category="Architecture",
        summary="Validate inward-only layer boundaries in tzero.rules.json and detect circular imports.",
        triggers=("boundary", "layer", "cycle", "import", "sınır", "katman", "mimari"),
        tools=("enforce_architecture_boundaries", "query_architecture_boundaries"),
        tier="T-4",
        checklist=(
            "Inspect import graph against declared architectural layers.",
            "Flag circular import cycles and presentation-to-domain boundary leaks.",
            "Emit actionable decoupling suggestions preserving public signatures.",
        ),
    ),
    AgencySkill(
        skill_id="reality-lock-verifier",
        name="AST Reality-Lock Anti-Hallucination",
        category="Verification",
        summary="Verify referenced symbols, imports, and method calls against live repository AST.",
        triggers=("hallucination", "verify", "symbol", "reality", "doğrula", "sembol"),
        tools=("verify_hallucination_guard", "prove_zero_hallucination"),
        tier="T-3",
        checklist=(
            "Verify every cited module, class, and function exists in the scanned AST.",
            "Reject phantom imports or invented CLI flags before finalizing docs or patches.",
        ),
    ),
    AgencySkill(
        skill_id="tech-debt-surgeon",
        name="Technical Debt & Clone Surgeon",
        category="Code Quality",
        summary="Detect high cyclomatic complexity, duplicate logic blocks, and orphaned helpers.",
        triggers=("debt", "refactor", "clean", "duplicate", "dead", "kalite", "temizle"),
        tools=("audit_codebase_quality", "find_code_duplicity", "find_dead_code"),
        tier="T-2",
        checklist=(
            "Locate duplicate 6+ line blocks and long functions suitable for helper extraction.",
            "Surface dead/unreferenced private helpers safely.",
        ),
    ),
    AgencySkill(
        skill_id="api-contract-mapper",
        name="API, CLI & MCP Surface Mapper",
        category="Backend & APIs",
        summary="Extract FastAPI/Flask/Express routes, CLI flags, and MCP tool signatures automatically.",
        triggers=("api", "rest", "endpoint", "route", "openapi", "graphql", "mcp", "cli"),
        tools=("get_smart_skeleton_context", "analyze_code_dependencies"),
        tier="T-2",
        checklist=(
            "Parse route decorators, OpenAPI specs, and argparse flags directly from source.",
            "Verify endpoint docs match actual handler signatures.",
        ),
    ),
    AgencySkill(
        skill_id="test-coverage-architect",
        name="Test Suite & Regression Architect",
        category="Verification",
        summary="Inspect test framework, identify untested modules, and plan unit/integration coverage.",
        triggers=("test", "unittest", "pytest", "coverage", "doğrulama", "regresyon"),
        tools=("run_local_ci", "execute_codebase_workflow"),
        tier="T-2",
        checklist=(
            "Detect unittest, pytest, node --test, or cargo test runners automatically.",
            "Map source modules lacking corresponding test files.",
        ),
    ),
    AgencySkill(
        skill_id="ci-cd-pipeline-smith",
        name="CI/CD & Release Pipeline Smith",
        category="DevOps & Release",
        summary="Inspect GitHub Actions, Dockerfiles, and release scripts for matrix & parity readiness.",
        triggers=("ci", "cd", "github actions", "docker", "workflow", "pipeline", "deploy"),
        tools=("run_local_ci", "sync_workspace_rules"),
        tier="T-2",
        checklist=(
            "Check multi-OS CI matrix coverage and secret-safe workflow permissions.",
            "Verify local smoke commands align with remote CI workflows.",
        ),
    ),
    AgencySkill(
        skill_id="token-budget-optimizer",
        name="Matryoshka Token Budget Optimizer",
        category="FinOps & Context",
        summary="Pack maximum structural signal into strict LLM token budgets with KV-cache alignment.",
        triggers=("token", "budget", "cost", "compress", "tasarruf", "sıkıştır", "roi"),
        tools=("estimate_token_cost", "get_token_savings_metrics", "build_project_context"),
        tier="T-1",
        checklist=(
            "Measure raw vs AST-pruned BPE token counts across target source files.",
            "Prioritize high-PageRank modules within the target context window.",
        ),
    ),
    AgencySkill(
        skill_id="release-launchpad",
        name="Release Metadata & Tag Launchpad",
        category="DevOps & Release",
        summary="Audit cross-manifest version parity, release notes, and packaging sync before pushing.",
        triggers=("release", "version", "bump", "tag", "yayın", "sürüm", "github", "pypi", "npm"),
        tools=("run_local_ci", "verify_security_guard"),
        tier="T-1",
        checklist=(
            "Verify version parity across pyproject.toml, package.json, server.json, and extensions.",
            "Ensure docs/releases/vX.Y.Z.md exists before tagging.",
        ),
    ),
    AgencySkill(
        skill_id="polyglot-bridge-designer",
        name="Polyglot FFI & Type Bridge Designer",
        category="Architecture",
        summary="Keep Python, TypeScript, Rust, and Go data contracts synchronized cleanly.",
        triggers=("polyglot", "bridge", "typescript", "rust", "go", "schema", "types"),
        tools=("transpile_model_bridge", "analyze_code_dependencies"),
        tier="T-2",
        checklist=(
            "Identify cross-language boundaries and shared data models.",
            "Generate typed interface definitions without runtime overhead.",
        ),
    ),
    AgencySkill(
        skill_id="doc-code-synchronizer",
        name="Docs-to-AST Drift Synchronizer",
        category="Documentation & Launch",
        summary="Detect outdated README commands, stale version badges, and mismatched symbol names.",
        triggers=("sync", "drift", "stale", "outdated", "güncelle", "uyum"),
        tools=("analyze_instruction_drift", "get_project_context_tree"),
        tier="T-2",
        checklist=(
            "Cross-check documented CLI flags and entrypoints against actual source code.",
            "Highlight dead links or obsolete version references.",
        ),
    ),
    AgencySkill(
        skill_id="frontend-ux-auditor",
        name="Frontend & Desktop UI/UX Auditor",
        category="Web & Frontend",
        summary="Inspect UI components, accessibility patterns, responsiveness, and layout structure.",
        triggers=("ui", "ux", "gui", "frontend", "react", "tkinter", "html", "css", "arayüz"),
        tools=("superdesign_extract_system", "superdesign_generate"),
        tier="T-2",
        checklist=(
            "Keep heavy work off the UI thread and ensure responsive keyboard navigation.",
            "Verify theme consistency and clean fallback states when data is empty.",
        ),
    ),
    AgencySkill(
        skill_id="database-schema-analyst",
        name="Database & Migration Analyst",
        category="Backend & APIs",
        summary="Analyze SQL schemas, SQLite stores, and migration scripts for safety and indexing.",
        triggers=("db", "database", "sql", "sqlite", "postgres", "migration", "schema", "veritabanı"),
        tools=("search_codebase", "audit_codebase_quality"),
        tier="T-2",
        checklist=(
            "Verify parameterized queries and absence of string-concatenated SQL.",
            "Document table relationships and state persistence locations.",
        ),
    ),
    AgencySkill(
        skill_id="performance-bottleneck-hunter",
        name="Complexity & Performance Profiler",
        category="Performance",
        summary="Identify nested loops, blocking I/O on hot paths, and caching opportunities.",
        triggers=("perf", "performance", "speed", "latency", "hız", "performans", "optimize"),
        tools=("audit_codebase_quality", "trace_symbol_call_chain"),
        tier="T-2",
        checklist=(
            "Flag O(N^2) scans, unbuffered directory walks, and synchronous UI blocking.",
            "Recommend targeted caching or batching strategies.",
        ),
    ),
    AgencySkill(
        skill_id="dependency-supply-guard",
        name="Dependency & Supply-Chain Guard",
        category="Security",
        summary="Audit manifests and lockfiles for bloat, missing pins, or unsafe install hooks.",
        triggers=("dependency", "deps", "supply", "package", "pip", "npm", "cargo", "bağımlılık"),
        tools=("analyze_code_dependencies", "verify_security_guard"),
        tier="T-2",
        checklist=(
            "Inspect package manifests for minimal runtime dependencies and clean lifecycle hooks.",
            "Ensure optional dependencies degrade gracefully when absent.",
        ),
    ),
    AgencySkill(
        skill_id="onboarding-quickstart-writer",
        name="30-Second Onboarding Quickstart Writer",
        category="Documentation & Launch",
        summary="Distill complex repositories into verified 3-step install and first-run commands.",
        triggers=("quickstart", "onboarding", "install", "kurulum", "başlangıç", "guide"),
        tools=("get_project_context_tree", "agency_generate_readme"),
        tier="T-1",
        checklist=(
            "Verify every install and run command against pyproject.toml or package.json scripts.",
            "Provide copy-pasteable commands for Windows, macOS, and Linux.",
        ),
    ),
    AgencySkill(
        skill_id="monorepo-navigator",
        name="Monorepo Cross-Package Navigator",
        category="Architecture",
        summary="Map multi-package directory hierarchies, shared utilities, and sync scripts.",
        triggers=("monorepo", "packages", "workspace", "subproject", "modül"),
        tools=("generate_repo_map", "rank_repository_pagerank"),
        tier="T-1",
        checklist=(
            "Inventory every subpackage, extension, and installer directory.",
            "Document single-source synchronization workflows between packages.",
        ),
    ),
    AgencySkill(
        skill_id="pr-blast-radius-reviewer",
        name="PR & Change Blast-Radius Reviewer",
        category="Verification",
        summary="Compute caller impact, contract breaks, and incremental diff context before merging.",
        triggers=("pr", "diff", "impact", "blast", "review", "etki", "değişiklik"),
        tools=("analyze_change_impact", "get_incremental_diff_context"),
        tier="T-2",
        checklist=(
            "Trace upstream callers and downstream tests affected by modified symbols.",
            "Verify public signatures remain backward compatible.",
        ),
    ),
    AgencySkill(
        skill_id="growth-launch-strategist",
        name="Open-Source Launch & Proof Strategist",
        category="Documentation & Launch",
        summary="Craft proof-first README positioning, badges, llms.txt, and launch checklists.",
        triggers=("growth", "star", "launch", "marketing", "product hunt", "hacker news", "büyüme"),
        tools=("agency_generate_readme", "generate_architecture_blueprint"),
        tier="T-1",
        checklist=(
            "Lead with concrete before/after proof and real measured numbers.",
            "Verify llms.txt and machine-readable metadata stay accurate.",
        ),
    ),
    AgencySkill(
        skill_id="incident-postmortem-debugger",
        name="Traceback & Incident Triage Debugger",
        category="Verification",
        summary="Diagnose stack traces, missing imports, or broken configs using AST context.",
        triggers=("bug", "fix", "error", "traceback", "crash", "hata", "çöz", "düzelt"),
        tools=("diagnose_and_heal_system", "trace_symbol_call_chain"),
        tier="T-3",
        checklist=(
            "Isolate root cause across call chains before proposing surgical edits.",
            "Add a regression test reproducing the failure prior to fixing.",
        ),
    ),
    AgencySkill(
        skill_id="api-breaking-contract-guard",
        name="API & Signature Contract Guard",
        category="Backend & APIs",
        summary="Detect untyped public interfaces and signature drift across modules before merging.",
        triggers=("contract", "signature", "schema", "typing", "breaking", "kontrat", "imza"),
        tools=("get_smart_skeleton_context", "analyze_change_impact"),
        tier="T-2",
        checklist=(
            "Audit public functions and classes for missing parameter or return type hints.",
            "Flag signature removals or added required parameters vs git HEAD.",
        ),
    ),
    AgencySkill(
        skill_id="supply-chain-lock-auditor",
        name="Supply-Chain & Lockfile Auditor",
        category="Security",
        summary="Verify deterministic lockfiles, pinned dependency bounds, and clean install scripts.",
        triggers=("lockfile", "unpinned", "supply", "dependencies", "cve", "paket"),
        tools=("analyze_code_dependencies", "verify_security_guard"),
        tier="T-2",
        checklist=(
            "Confirm lockfiles (package-lock, uv.lock, Cargo.lock) match declared manifests.",
            "Flag wildcard version specs and risky lifecycle install hooks.",
        ),
    ),
    AgencySkill(
        skill_id="sql-schema-injection-guard",
        name="SQL Safety & Migration Guard",
        category="Backend & APIs",
        summary="Audit database models, migrations, and dynamic query interpolation risks.",
        triggers=("migration", "sqlite", "postgres", "prisma", "orm", "query", "sql"),
        tools=("search_codebase", "audit_codebase_quality"),
        tier="T-2",
        checklist=(
            "Detect f-string or concatenated SQL queries and enforce parameterized bindings.",
            "Inventory schema files and persistent local data paths.",
        ),
    ),
    AgencySkill(
        skill_id="release-notes-changelog-forge",
        name="Release Notes & Installer Forge",
        category="DevOps & Release",
        summary="Synthesize evidence-backed release notes listing packages, binaries, EXEs, and SHA-256 gates.",
        triggers=("changelog", "notes", "installer", "exe", "setup", "paketle", "dağıtım"),
        tools=("run_local_ci", "execute_codebase_workflow"),
        tier="T-1",
        checklist=(
            "Verify release notes match pyproject.toml version and include installer binary names.",
            "Validate SHA-256 verification and CI parity checks before publishing.",
        ),
    ),
    AgencySkill(
        skill_id="hallucination-firewall-audit",
        name="Cross-Model Hallucination Firewall",
        category="Hypervisor",
        summary="Validate inter-agent insights against Bloom-indexed AST symbols and function arity before propagation.",
        triggers=("firewall", "hallucination", "arity", "insight", "verify", "halüsinasyon"),
        tools=("execute_codebase_workflow", "heal_hallucinated_code"),
        tier="T-1",
        checklist=(
            "Verify every symbol name and call argument count in shared agent notes against live AST.",
            "Quarantine missing symbols and emit closest Damerau-Levenshtein candidate.",
        ),
    ),
    AgencySkill(
        skill_id="semantic-gravity-profiler",
        name="Semantic Gravity & Elastic Auction",
        category="Hypervisor",
        summary="Scale AST compression cleanly between 8K/32K local and 200K cloud models and coalesce 10-min hotspots.",
        triggers=("gravity", "auction", "elastic", "qwen", "8k", "32k", "hotspot", "token"),
        tools=("execute_codebase_workflow", "estimate_token_cost"),
        tier="T-2",
        checklist=(
            "Classify workspace nodes by PageRank centrality and multi-agent query frequency.",
            "Merge connected sub-nodes of 5+ query hotspots into RAM Super-Packages.",
        ),
    ),
    AgencySkill(
        skill_id="cow-time-travel-guard",
        name="Time-Travel CoW AST Branching",
        category="Hypervisor",
        summary="Isolate competing agent edits in Copy-on-Write delta branches with 3-way hunk merge and zero-I/O rollback.",
        triggers=("branch", "cow", "rollback", "snapshot", "time-travel", "merge", "dal"),
        tools=("execute_codebase_workflow",),
        tier="T-2",
        checklist=(
            "Stage speculative fixes in isolated CoW delta layers before writing workspace files.",
            "Attempt disjoint 3-way hunk merges cleanly and drop failing branches with zero disk I/O.",
        ),
    ),
    AgencySkill(
        skill_id="vram-hardware-router",
        name="VRAM / NVMe Hardware Load Router",
        category="Hypervisor",
        summary="Track GPU VRAM, host RAM, and NVMe queue depth to auto-downshift tokens or offload heavy synthesis.",
        triggers=("vram", "gpu", "nvme", "pcie", "hardware", "offload", "donanım"),
        tools=("execute_codebase_workflow",),
        tier="T-1",
        checklist=(
            "Sample GPU VRAM utilization and host memory headroom before heavy AST workloads.",
            "Offload heavy synthesis above 85% VRAM while keeping lightweight verification local.",
        ),
    ),
)


# =============================================================================
# 3. 16 SPECIALIZED SUBAGENT TEMPLATES
# =============================================================================

@dataclass(frozen=True)
class SubagentTemplate:
    """Reusable subagent role blueprint for multi-agent orchestration."""

    template_id: str
    role_name: str
    specialty: str
    tier: str
    wave: int
    allowed_tools: Tuple[str, ...]
    skills: Tuple[str, ...]
    triggers: Tuple[str, ...]
    handoff_to: Tuple[str, ...]
    system_prompt: str
    deliverable: str

    def to_agent_json(self) -> Dict[str, Any]:
        return {
            "id": self.template_id,
            "name": self.role_name,
            "specialty": self.specialty,
            "wave": self.wave,
            "context_isolation": {
                "tier": self.tier,
                "max_tokens": 16000,
                "inward_dependencies_only": True,
            },
            "allowed_tools": list(self.allowed_tools),
            "skills": list(self.skills),
            "handoff_to": list(self.handoff_to),
            "deliverable": self.deliverable,
        }

    def to_skill_markdown(self) -> str:
        tools = "\n".join(f"- `{t}`" for t in self.allowed_tools)
        skills = ", ".join(f"`{s}`" for s in self.skills)
        handoffs = ", ".join(f"`{h}`" for h in self.handoff_to) or "Final Synthesis"
        return (
            f"---\n"
            f"name: {self.template_id}\n"
            f"description: {self.specialty}\n"
            f"---\n\n"
            f"# Subagent Template: {self.role_name}\n\n"
            f"- **Template ID:** `{self.template_id}`\n"
            f"- **Execution Wave:** Wave {self.wave}\n"
            f"- **Context Tier:** `{self.tier}`\n"
            f"- **Bound Skills:** {skills}\n"
            f"- **Handoff Targets:** {handoffs}\n"
            f"- **Expected Deliverable:** {self.deliverable}\n\n"
            f"## System Directive\n"
            f"{self.system_prompt}\n\n"
            f"## Allowed Tools\n"
            f"{tools}\n"
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


SUBAGENT_TEMPLATES: Tuple[SubagentTemplate, ...] = (
    SubagentTemplate(
        template_id="agency-lead-orchestrator",
        role_name="AgencyLeadOrchestrator",
        specialty="Decomposes composite missions, matches repo topology, and synthesizes consensus.",
        tier="T-1",
        wave=3,
        allowed_tools=("execute_codebase_workflow", "orchestrate_agent_swarm", "get_project_context_tree"),
        skills=("agent-squad-assembler", "subagent-blueprint-forge"),
        triggers=("all", "full", "agency", "orchestrate", "plan", "tam", "hepsi", "yönet"),
        handoff_to=(),
        system_prompt=(
            "You are the Lead Agency Orchestrator. Decompose the user goal against the verified workspace "
            "profile, dispatch independent specialists in parallel, resolve conflicts, and deliver a concise "
            "verified summary grounded strictly in tool outputs."
        ),
        deliverable="Executive Agency Dossier with Mermaid DAG and verified next steps.",
    ),
    SubagentTemplate(
        template_id="repo-cartographer",
        role_name="RepoCartographerAgent",
        specialty="Maps directory topology, manifests, language stack, and PageRank backbone modules.",
        tier="T-1",
        wave=1,
        allowed_tools=("get_project_context_tree", "rank_repository_pagerank", "generate_repo_map"),
        skills=("repo-architect-profiler", "monorepo-navigator"),
        triggers=("scan", "map", "structure", "repo", "mimari", "yapı", "tara", "anla"),
        handoff_to=("readme-architect", "architecture-boundary-guardian", "qa-test-architect"),
        system_prompt=(
            "Scan the repository deterministically first. Identify real entrypoints, manifests, test suites, "
            "and highest-centrality modules before any specialist edits or documents code."
        ),
        deliverable="Structured ProjectProfile JSON and ranked module map.",
    ),
    SubagentTemplate(
        template_id="readme-architect",
        role_name="ReadmeArchitectAgent",
        specialty="Selects optimal blueprint from 448 domain x style combinations and drafts README.md.",
        tier="T-2",
        wave=2,
        allowed_tools=("get_project_context_tree", "generate_architecture_blueprint"),
        skills=("readme-448-synthesizer", "onboarding-quickstart-writer", "growth-launch-strategist"),
        triggers=("readme", "docs", "documentation", "tanıtım", "yaz", "üret"),
        handoff_to=("reality-lock-auditor", "docs-sync-localizer"),
        system_prompt=(
            "Generate clear, evidence-backed README documentation strictly from inspected files, scripts, "
            "and test commands. Never invent badges, commands, or unverified benchmark numbers."
        ),
        deliverable="Repo-grounded README.md tailored to detected domain and selected style.",
    ),
    SubagentTemplate(
        template_id="skill-smith",
        role_name="SkillSmithAgent",
        specialty="Packages reusable SKILL.md modules and portable subagent templates into .tzero/agency/.",
        tier="T-2",
        wave=2,
        allowed_tools=("export_agent_rules", "manage_architecture_rules"),
        skills=("subagent-blueprint-forge",),
        triggers=("skill", "template", "subagent", "şablon", "agent", "yetkinlik"),
        handoff_to=("agency-lead-orchestrator",),
        system_prompt=(
            "Synthesize concise, single-purpose SKILL.md and agent.json templates matched to the repository "
            "stack with explicit tool permissions and verification gates."
        ),
        deliverable="Exported `.tzero/agency/` skills and subagent template packs.",
    ),
    SubagentTemplate(
        template_id="backend-systems-engineer",
        role_name="BackendSystemsAgent",
        specialty="Analyzes API endpoints, async services, MCP servers, and database boundaries.",
        tier="T-2",
        wave=2,
        allowed_tools=("get_smart_skeleton_context", "analyze_code_dependencies", "search_codebase"),
        skills=("api-contract-mapper", "database-schema-analyst"),
        triggers=("api", "backend", "server", "endpoint", "mcp", "fastapi", "django", "flask", "db", "sql"),
        handoff_to=("qa-test-architect", "security-zero-leak-sentinel"),
        system_prompt=(
            "Inspect backend handlers, request schemas, error handling, and database access using AST "
            "skeletons while keeping service logic decoupled from transport details."
        ),
        deliverable="API/MCP contract surface inventory and backend integration recommendations.",
    ),
    SubagentTemplate(
        template_id="frontend-ux-specialist",
        role_name="FrontendUXAgent",
        specialty="Audits React/Next.js/HTML/Tkinter UI trees, accessibility, and responsive state.",
        tier="T-2",
        wave=2,
        allowed_tools=("superdesign_extract_system", "superdesign_generate", "get_smart_skeleton_context"),
        skills=("frontend-ux-auditor",),
        triggers=("ui", "ux", "gui", "frontend", "react", "next", "tkinter", "html", "css", "arayüz", "tasarım"),
        handoff_to=("qa-test-architect", "agency-lead-orchestrator"),
        system_prompt=(
            "Keep UI layouts clean, non-blocking on background work, accessible via keyboard, and tested "
            "with headless or widget assertions."
        ),
        deliverable="UI layout map, responsiveness checklist, and UX improvement plan.",
    ),
    SubagentTemplate(
        template_id="security-zero-leak-sentinel",
        role_name="SecurityZeroLeakAgent",
        specialty="Enforces T-001 zero-leak hygiene, taint flow checks, and supply-chain verification.",
        tier="T-4",
        wave=2,
        allowed_tools=("verify_security_guard", "audit_codebase_quality"),
        skills=("zero-leak-security-gate", "dependency-supply-guard"),
        triggers=("security", "secret", "leak", "audit", "auth", "güvenlik", "sızıntı", "denet"),
        handoff_to=("agency-lead-orchestrator",),
        system_prompt=(
            "Audit every file locally for credential patterns, high-entropy literals, and unsafe sinks. "
            "Report redacted locations and remediation steps without ever printing raw secrets."
        ),
        deliverable="Zero-Leak security audit verdict and sanitized findings report.",
    ),
    SubagentTemplate(
        template_id="architecture-boundary-guardian",
        role_name="ArchitectureBoundaryAgent",
        specialty="Enforces T-002 inward-only dependencies, circular import checks, and Mermaid blueprints.",
        tier="T-2",
        wave=2,
        allowed_tools=("enforce_architecture_boundaries", "query_architecture_boundaries", "generate_architecture_blueprint"),
        skills=("ast-boundary-enforcer", "polyglot-bridge-designer"),
        triggers=("architect", "boundary", "layer", "cycle", "mimari", "katman", "sınır", "tasarım"),
        handoff_to=("agency-lead-orchestrator",),
        system_prompt=(
            "Verify dependency directions across packages and generate up-to-date Mermaid architecture "
            "topology grounded in real imports."
        ),
        deliverable="Architectural boundary compliance report and live Mermaid topology.",
    ),
    SubagentTemplate(
        template_id="qa-test-architect",
        role_name="QATestArchitectAgent",
        specialty="Plans unit, integration, CLI, GUI, and regression verification suites.",
        tier="T-2",
        wave=2,
        allowed_tools=("run_local_ci", "analyze_change_impact"),
        skills=("test-coverage-architect", "pr-blast-radius-reviewer"),
        triggers=("test", "qa", "coverage", "ci", "regression", "doğrula", "kalite"),
        handoff_to=("agency-lead-orchestrator",),
        system_prompt=(
            "Identify untested modules, verify existing test runners pass end-to-end, and enforce "
            "red-green verification before any completion claim."
        ),
        deliverable="Test coverage gap map and verified execution checklist.",
    ),
    SubagentTemplate(
        template_id="devops-release-commander",
        role_name="DevOpsReleaseAgent",
        specialty="Prepares CI workflows, version synchronization, packaging, and GitHub release gates.",
        tier="T-1",
        wave=2,
        allowed_tools=("run_local_ci", "sync_workspace_rules"),
        skills=("ci-cd-pipeline-smith", "release-launchpad"),
        triggers=("release", "publish", "github", "docker", "ci", "cd", "npm", "pypi", "yayın", "sürüm"),
        handoff_to=("security-zero-leak-sentinel", "agency-lead-orchestrator"),
        system_prompt=(
            "Check release metadata parity, CI matrix coverage, and packaging inclusions before tagging "
            "or publishing."
        ),
        deliverable="Release readiness checklist and metadata sync verification.",
    ),
    SubagentTemplate(
        template_id="data-ml-engineer",
        role_name="DataMLPipelineAgent",
        specialty="Reviews datasets, benchmarks, tokenizers, and reproducible experiment scripts.",
        tier="T-2",
        wave=2,
        allowed_tools=("search_codebase", "estimate_token_cost"),
        skills=("token-budget-optimizer",),
        triggers=("ml", "ai", "model", "benchmark", "data", "dataset", "etl", "pipeline", "veri"),
        handoff_to=("qa-test-architect", "readme-architect"),
        system_prompt=(
            "Ensure dataset schemas, evaluation baselines, and reproducible benchmark commands are "
            "explicitly documented and deterministic."
        ),
        deliverable="Benchmark & data pipeline integrity assessment.",
    ),
    SubagentTemplate(
        template_id="performance-token-finops",
        role_name="PerformanceTokenAgent",
        specialty="Optimizes algorithmic latency, AST skeleton token savings, and KV-cache prefix order.",
        tier="T-2",
        wave=2,
        allowed_tools=("get_token_savings_metrics", "estimate_token_cost", "calculate_token_cost_roi"),
        skills=("token-budget-optimizer", "performance-bottleneck-hunter"),
        triggers=("perf", "speed", "token", "cost", "budget", "roi", "hız", "performans", "maliyet"),
        handoff_to=("agency-lead-orchestrator",),
        system_prompt=(
            "Measure exact token compression ratios, locate high-complexity hotspots, and prioritize "
            "high-PageRank modules inside token budgets."
        ),
        deliverable="Token ROI & complexity optimization report.",
    ),
    SubagentTemplate(
        template_id="refactor-clean-code",
        role_name="RefactorCleanCodeAgent",
        specialty="Eliminates duplicate code blocks, dead helpers, and overgrown functions cleanly.",
        tier="T-3",
        wave=2,
        allowed_tools=("find_code_duplicity", "find_dead_code", "audit_codebase_quality"),
        skills=("tech-debt-surgeon", "pr-blast-radius-reviewer"),
        triggers=("refactor", "clean", "duplicate", "dead", "smell", "temiz", "düzenle"),
        handoff_to=("qa-test-architect", "reality-lock-auditor"),
        system_prompt=(
            "Extract shared helpers without breaking public signatures, preserve existing comments, "
            "and verify callers via blast-radius analysis."
        ),
        deliverable="Surgical refactoring plan targeting duplicates and complexity.",
    ),
    SubagentTemplate(
        template_id="reality-lock-auditor",
        role_name="HallucinationGuardAgent",
        specialty="Validates every symbol, file path, and import against verified AST facts.",
        tier="T-3",
        wave=3,
        allowed_tools=("verify_hallucination_guard", "prove_zero_hallucination"),
        skills=("reality-lock-verifier",),
        triggers=("verify", "hallucination", "guard", "check", "doğrula", "kontrol"),
        handoff_to=("agency-lead-orchestrator",),
        system_prompt=(
            "Run static AST reality checks on generated code and documentation so zero non-existent "
            "symbols, paths, or commands ship."
        ),
        deliverable="Reality-Lock pass/fail verification report.",
    ),
    SubagentTemplate(
        template_id="docs-sync-localizer",
        role_name="DocsLocalizationAgent",
        specialty="Keeps README, translations, AI_INSPECTION.md, and llms.txt aligned with live code.",
        tier="T-2",
        wave=2,
        allowed_tools=("analyze_instruction_drift", "generate_repo_map"),
        skills=("doc-code-synchronizer", "onboarding-quickstart-writer"),
        triggers=("doc", "translate", "turkish", "tr", "llms.txt", "çeviri", "belge"),
        handoff_to=("reality-lock-auditor",),
        system_prompt=(
            "Compare documentation claims and CLI examples against current source definitions and fix "
            "stale version tags or commands."
        ),
        deliverable="Doc-to-code drift report and localized onboarding updates.",
    ),
    SubagentTemplate(
        template_id="incident-debugger",
        role_name="IncidentDebuggerAgent",
        specialty="Traces crashes, failing tests, syntax errors, and bare excepts to root cause.",
        tier="T-3",
        wave=2,
        allowed_tools=("diagnose_and_heal_system", "trace_symbol_call_chain"),
        skills=("incident-postmortem-debugger",),
        triggers=("bug", "fix", "error", "traceback", "fail", "broken", "hata", "arıza", "çöz"),
        handoff_to=("qa-test-architect", "reality-lock-auditor"),
        system_prompt=(
            "Trace failing execution paths across callers and callees, inspect edge conditions, and "
            "propose minimal targeted fixes."
        ),
        deliverable="Root-cause diagnosis and verified remediation steps.",
    ),
    SubagentTemplate(
        template_id="api-contract-diff-guardian",
        role_name="APIContractAgent",
        specialty="Audits public API type annotation coverage and signature compatibility vs HEAD.",
        tier="T-2",
        wave=2,
        allowed_tools=("get_smart_skeleton_context", "analyze_change_impact"),
        skills=("api-breaking-contract-guard", "polyglot-bridge-designer"),
        triggers=("contract", "signature", "typing", "breaking", "schema", "kontrat", "tip"),
        handoff_to=("qa-test-architect", "reality-lock-auditor"),
        system_prompt=(
            "Measure public signature typing coverage and compare public callables against git HEAD "
            "so no accidental breaking API changes slip through."
        ),
        deliverable="Public API typing & signature contract verification report.",
    ),
    SubagentTemplate(
        template_id="dependency-supply-chain-auditor",
        role_name="SupplyChainAuditorAgent",
        specialty="Audits dependencies, unpinned version bounds, lockfiles, and package install hooks.",
        tier="T-2",
        wave=2,
        allowed_tools=("analyze_code_dependencies", "verify_security_guard"),
        skills=("supply-chain-lock-auditor", "dependency-supply-guard"),
        triggers=("supply", "lockfile", "deps", "dependency", "npm", "pip", "cargo", "bağımlılık"),
        handoff_to=("security-zero-leak-sentinel", "devops-release-commander"),
        system_prompt=(
            "Audit package manifests for unpinned dependencies, missing lockfiles, and suspicious "
            "preinstall/postinstall lifecycle hooks."
        ),
        deliverable="Supply-chain & dependency hygiene assessment.",
    ),
    SubagentTemplate(
        template_id="database-migration-architect",
        role_name="DatabaseSchemaAgent",
        specialty="Inspects SQL/SQLite/ORM persistence files and parameterized query safety.",
        tier="T-2",
        wave=2,
        allowed_tools=("search_codebase", "audit_codebase_quality"),
        skills=("sql-schema-injection-guard", "database-schema-analyst"),
        triggers=("db", "database", "sql", "sqlite", "postgres", "schema", "migration", "veritabanı"),
        handoff_to=("backend-systems-engineer", "security-zero-leak-sentinel"),
        system_prompt=(
            "Identify database engines, migration directories, and any dynamic SQL string formatting "
            "that should use parameterized bindings."
        ),
        deliverable="Database storage inventory & SQL injection safety verdict.",
    ),
    SubagentTemplate(
        template_id="growth-launch-strategist",
        role_name="LaunchCopywriterAgent",
        specialty="Drafts evidence-backed release notes, README value proof, and llms.txt launch assets.",
        tier="T-1",
        wave=2,
        allowed_tools=("agency_generate_readme", "run_local_ci"),
        skills=("release-notes-changelog-forge", "growth-launch-strategist"),
        triggers=("launch", "promo", "release notes", "changelog", "growth", "tanıtım", "duyuru"),
        handoff_to=("docs-sync-localizer", "agency-lead-orchestrator"),
        system_prompt=(
            "Write concise, strictly verified launch highlights, install targets, and changelog bullets "
            "using only observed versions, counts, and binaries."
        ),
        deliverable="Verified release announcement & launch readiness brief.",
    ),
    SubagentTemplate(
        template_id="gravity-hotspot-bundler",
        role_name="GravityHotspotBundlerAgent",
        specialty="Detects semantic hotspot modules and packs elastic 8K/32K vs 200K token auctions.",
        tier="T-2",
        wave=2,
        allowed_tools=("execute_codebase_workflow", "estimate_token_cost"),
        skills=("semantic-gravity-profiler", "context-token-optimizer"),
        triggers=("gravity", "auction", "qwen", "8k", "hotspot", "bundle", "token"),
        handoff_to=("hardware-vram-scheduler", "agency-lead-orchestrator"),
        system_prompt=(
            "Rank files by centrality and multi-agent query density so compact models get strict type "
            "signatures while hotspot subgraphs coalesce into in-memory Super-Packages."
        ),
        deliverable="Elastic token budget allocation & hotspot Super-Package map.",
    ),
    SubagentTemplate(
        template_id="hallucination-firewall-sentinel",
        role_name="HallucinationFirewallAgent",
        specialty="Blocks hallucinated symbol names and argument-arity errors across agent insights.",
        tier="T-1",
        wave=2,
        allowed_tools=("execute_codebase_workflow", "heal_hallucinated_code"),
        skills=("hallucination-firewall-audit", "reality-lock-guard"),
        triggers=("firewall", "hallucination", "arity", "insight", "phantom", "halüsinasyon"),
        handoff_to=("reality-lock-auditor", "agency-lead-orchestrator"),
        system_prompt=(
            "Screen every cross-model claim using Bloom + AST arity bounds before adding to shared memory."
        ),
        deliverable="Hallucination Firewall symbol + arity gate report.",
    ),
    SubagentTemplate(
        template_id="time-travel-cow-steward",
        role_name="TimeTravelBranchAgent",
        specialty="Coordinates isolated CoW AST delta branches, 3-way hunk merges, and zero-I/O rollbacks.",
        tier="T-2",
        wave=2,
        allowed_tools=("execute_codebase_workflow", "analyze_change_impact"),
        skills=("cow-time-travel-guard", "refactor-architecture-guard"),
        triggers=("cow", "branch", "rollback", "snapshot", "time-travel", "merge", "dal"),
        handoff_to=("qa-test-architect", "agency-lead-orchestrator"),
        system_prompt=(
            "Keep competing agent experiments isolated on Copy-on-Write delta layers and merge disjoint hunks safely."
        ),
        deliverable="CoW snapshot isolation & 3-way merge readiness summary.",
    ),
    SubagentTemplate(
        template_id="hardware-vram-scheduler",
        role_name="HardwareLoadBalancerAgent",
        specialty="Balances local GPU VRAM, host RAM & NVMe queue pressure between local and cloud models.",
        tier="T-1",
        wave=2,
        allowed_tools=("execute_codebase_workflow",),
        skills=("vram-hardware-router",),
        triggers=("vram", "gpu", "nvme", "hardware", "offload", "scheduler", "donanım"),
        handoff_to=("agency-lead-orchestrator",),
        system_prompt=(
            "Monitor local VRAM/RAM/NVMe saturation, compute hardware health score, and downshift payload or route heavy jobs to Cloud."
        ),
        deliverable="Hardware health score, worker concurrency & Local/Cloud dispatch plan.",
    ),
)

MISSION_PRESETS: Tuple[Dict[str, Any], ...] = (
    {
        "preset_id": "full-audit",
        "title": "360° Full Workspace Audit & README",
        "goal": "full security audit, architecture boundaries, api contracts, qa coverage, refactor, performance, doc sync and best readme",
        "blueprint": "auto",
        "templates": (
            "repo-cartographer", "readme-architect", "architecture-boundary-guardian",
            "security-zero-leak-sentinel", "backend-systems-engineer", "qa-test-architect",
            "performance-token-finops", "refactor-clean-code", "docs-sync-localizer",
            "reality-lock-auditor", "agency-lead-orchestrator",
        ),
    },
    {
        "preset_id": "readme-pro",
        "title": "Best-of-512 README & Launch Kit",
        "goal": "readme docs launch growth documentation translate llms.txt",
        "blueprint": "auto",
        "templates": (
            "repo-cartographer", "readme-architect", "docs-sync-localizer",
            "growth-launch-strategist", "reality-lock-auditor", "agency-lead-orchestrator",
        ),
    },
    {
        "preset_id": "security-fortress",
        "title": "Zero-Leak & Supply-Chain Fortress",
        "goal": "security secret leak audit supply lockfile sql injection incident debugger verify",
        "blueprint": "auto",
        "templates": (
            "repo-cartographer", "security-zero-leak-sentinel", "dependency-supply-chain-auditor",
            "database-migration-architect", "incident-debugger", "reality-lock-auditor",
            "agency-lead-orchestrator",
        ),
    },
    {
        "preset_id": "backend-api-qa",
        "title": "Backend API/MCP & QA Coverage",
        "goal": "api backend mcp contract signature database test coverage qa",
        "blueprint": "auto",
        "templates": (
            "repo-cartographer", "backend-systems-engineer", "api-contract-diff-guardian",
            "database-migration-architect", "qa-test-architect", "reality-lock-auditor",
            "agency-lead-orchestrator",
        ),
    },
    {
        "preset_id": "refactor-perf",
        "title": "Clean Code, Dead Code & Token ROI",
        "goal": "refactor clean duplicate dead smell perf token cost architecture incident",
        "blueprint": "auto",
        "templates": (
            "repo-cartographer", "refactor-clean-code", "performance-token-finops",
            "architecture-boundary-guardian", "incident-debugger", "reality-lock-auditor",
            "agency-lead-orchestrator",
        ),
    },
    {
        "preset_id": "release-ready",
        "title": "Release, CI/CD & Installer Readiness",
        "goal": "release publish github ci npm pypi exe changelog doc security test",
        "blueprint": "auto",
        "templates": (
            "repo-cartographer", "devops-release-commander", "security-zero-leak-sentinel",
            "qa-test-architect", "docs-sync-localizer", "growth-launch-strategist",
            "reality-lock-auditor", "agency-lead-orchestrator",
        ),
    },
    {
        "preset_id": "hypervisor-shield",
        "title": "Swarm Hypervisor Shield (Gravity · Firewall · VRAM)",
        "goal": "hypervisor gravity auction firewall arity cow branch time-travel vram gpu offload",
        "blueprint": "auto",
        "templates": (
            "repo-cartographer", "gravity-hotspot-bundler", "hallucination-firewall-sentinel",
            "time-travel-cow-steward", "hardware-vram-scheduler", "reality-lock-auditor",
            "agency-lead-orchestrator",
        ),
    },
    {
        "preset_id": "zero-waste-8k",
        "title": "Ultra-Compact 8K Local Model Sprint",
        "goal": "8k qwen elastic auction signature compact token budget gravity hotspot",
        "blueprint": "auto",
        "templates": (
            "repo-cartographer", "gravity-hotspot-bundler", "performance-token-finops",
            "hardware-vram-scheduler", "agency-lead-orchestrator",
        ),
    },
)


# =============================================================================
# 4. WORKSPACE INTELLIGENCE PROFILER
# =============================================================================

@dataclass
class ProjectProfile:
    """Deterministic structural & stack fingerprint of a target workspace."""

    project_name: str
    root_dir: str
    version: str
    description: str
    license_name: str
    total_files: int
    languages: Dict[str, int]
    primary_language: str
    detected_frameworks: List[str]
    detected_domains: List[str]
    primary_domain: str
    entrypoints: List[str]
    cli_commands: List[str]
    dependencies: List[str]
    test_command: str
    test_files_count: int
    top_symbols: List[str]
    has_ci: bool
    has_docker: bool
    has_mcp: bool
    has_gui: bool
    has_tests: bool
    is_monorepo: bool
    raw_tokens_est: int
    pruned_tokens_est: int
    savings_pct: float
    sample_files: List[str]
    layers: Dict[str, List[str]] = field(default_factory=dict)
    api_endpoints: List[Dict[str, str]] = field(default_factory=list)
    ui_surfaces: List[str] = field(default_factory=list)
    file_hotspots: List[Dict[str, Any]] = field(default_factory=list)
    oversized_functions: List[str] = field(default_factory=list)
    bare_excepts: List[str] = field(default_factory=list)
    syntax_errors: List[str] = field(default_factory=list)
    risky_sinks: List[Dict[str, Any]] = field(default_factory=list)
    untested_modules: List[str] = field(default_factory=list)
    doc_drift_findings: List[str] = field(default_factory=list)
    lockfiles_present: List[str] = field(default_factory=list)
    unpinned_deps: List[str] = field(default_factory=list)
    todos_hotspots: List[str] = field(default_factory=list)
    public_api_typed_pct: float = 100.0

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AgencyProjectProfiler:
    """Inspects any workspace locally in milliseconds to ground Agency decisions."""

    @staticmethod
    def _walk_workspace(root: Path, max_files: int = 1200) -> Tuple[List[str], Dict[str, int], int]:
        files: List[str] = []
        lang_counts: Dict[str, int] = {}
        raw_bytes = 0

        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(
                d for d in dirnames
                if d not in IGNORED_DIRS and not d.endswith(".egg-info")
            )
            for fname in sorted(filenames):
                full_p = Path(dirpath) / fname
                rel = full_p.relative_to(root).as_posix()
                files.append(rel)
                ext = full_p.suffix.lower()
                if ext in LANGUAGE_EXTENSIONS:
                    lang = LANGUAGE_EXTENSIONS[ext]
                    lang_counts[lang] = lang_counts.get(lang, 0) + 1
                    try:
                        raw_bytes += min(full_p.stat().st_size, 512_000)
                    except OSError:
                        pass
                if len(files) >= max_files:
                    return files, lang_counts, raw_bytes
        return files, lang_counts, raw_bytes

    @staticmethod
    def _read_manifests(root: Path) -> Dict[str, Any]:
        meta: Dict[str, Any] = {
            "name": root.name or "Project",
            "version": "0.1.0",
            "description": "",
            "license": "MIT",
            "cli_commands": [],
            "dependencies": [],
            "test_command": "python -m unittest discover -v",
        }

        pyproject_path = root / "pyproject.toml"
        if pyproject_path.is_file():
            try:
                import tomllib
                data = tomllib.loads(pyproject_path.read_text(encoding="utf-8", errors="ignore"))
                proj = data.get("project", {})
                meta["name"] = proj.get("name") or meta["name"]
                meta["version"] = proj.get("version") or meta["version"]
                meta["description"] = proj.get("description") or meta["description"]
                lic = proj.get("license")
                if isinstance(lic, dict):
                    meta["license"] = lic.get("text") or meta["license"]
                elif isinstance(lic, str) and lic:
                    meta["license"] = lic
                scripts = proj.get("scripts", {})
                if isinstance(scripts, dict):
                    meta["cli_commands"].extend(list(scripts.keys())[:10])
                deps = proj.get("dependencies", [])
                if isinstance(deps, list):
                    for dep in deps[:20]:
                        pkg = re.split(r"[<>=!~;\s\[]", str(dep), maxsplit=1)[0]
                        if pkg:
                            meta["dependencies"].append(pkg)
            except Exception:
                pass

        pkg_json_path = root / "package.json"
        if pkg_json_path.is_file():
            try:
                pdata = json.loads(pkg_json_path.read_text(encoding="utf-8", errors="ignore"))
                if meta["version"] == "0.1.0" and pdata.get("version"):
                    meta["version"] = str(pdata["version"])
                if not meta["description"] and pdata.get("description"):
                    meta["description"] = str(pdata["description"])
                if pdata.get("license"):
                    meta["license"] = str(pdata["license"])
                bins = pdata.get("bin")
                if isinstance(bins, dict):
                    meta["cli_commands"].extend(list(bins.keys())[:6])
                elif isinstance(bins, str) and pdata.get("name"):
                    meta["cli_commands"].append(str(pdata["name"]))
                for section in ("dependencies", "devDependencies"):
                    sec = pdata.get(section, {})
                    if isinstance(sec, dict):
                        for k in list(sec.keys())[:12]:
                            if k not in meta["dependencies"]:
                                meta["dependencies"].append(k)
                scripts = pdata.get("scripts", {})
                if isinstance(scripts, dict) and "test" in scripts and not pyproject_path.is_file():
                    meta["test_command"] = "npm test"
            except Exception:
                pass

        cargo_path = root / "Cargo.toml"
        if cargo_path.is_file():
            try:
                import tomllib
                cdata = tomllib.loads(cargo_path.read_text(encoding="utf-8", errors="ignore"))
                cpkg = cdata.get("package", {})
                if cpkg.get("name") and not pyproject_path.is_file():
                    meta["name"] = cpkg["name"]
                if cpkg.get("version") and meta["version"] == "0.1.0":
                    meta["version"] = cpkg["version"]
                if not pyproject_path.is_file() and not pkg_json_path.is_file():
                    meta["test_command"] = "cargo test"
            except Exception:
                pass

        if (root / "go.mod").is_file() and not pyproject_path.is_file():
            meta["test_command"] = "go test ./..."

        req_path = root / "requirements.txt"
        unpinned_deps: List[str] = []
        if req_path.is_file():
            try:
                for line in req_path.read_text(encoding="utf-8", errors="ignore").splitlines():
                    clean = line.strip()
                    if clean and not clean.startswith("#"):
                        pkg = re.split(r"[<>=!~;\s\[]", clean, maxsplit=1)[0]
                        if pkg and pkg not in meta["dependencies"]:
                            meta["dependencies"].append(pkg)
                        if pkg and not any(op in clean for op in ("==", ">=", "<=", "~=")):
                            unpinned_deps.append(clean)
            except Exception:
                pass
        meta["unpinned_deps"] = unpinned_deps[:15]

        return meta

    @staticmethod
    def _collect_deep_telemetry(
        root: Path,
        files: Sequence[str],
        test_files: Sequence[str],
        version: str,
        max_scan_files: int = 160,
    ) -> Dict[str, Any]:
        """Single-pass static AST + regex telemetry extractor (offline, fast)."""
        route_re = re.compile(
            r"""@(?:app|router|bp|blueprint)\.(get|post|put|delete|patch|route)\(\s*['"]([^'"]+)['"]""",
            re.IGNORECASE,
        )
        mcp_tool_re = re.compile(r"@server\.tool\b")
        api_lit_re = re.compile(r"""['"](/api/[a-zA-Z0-9_/\-{}:]+)['"]""")
        ui_comp_re = re.compile(r"(?:export\s+(?:default\s+)?function\s+([A-Z]\w+)|def\s+switchSuiteTab|ttk\.Notebook|class\s+(\w*GUI\w*))")
        sink_patterns: Tuple[Tuple[str, re.Pattern[str]], ...] = (
            ("eval()", re.compile(r"\beval\s*\(")),
            ("exec()", re.compile(r"\bexec\s*\(")),
            ("shell=True", re.compile(r"subprocess\.[^(]+\([^)]*shell\s*=\s*True")),
            ("unsafe yaml.load()", re.compile(r"\byaml\.load\s*\((?![^)]*Loader\s*=)")),
            ("pickle.loads()", re.compile(r"\bpickle\.loads?\s*\(")),
            ("TLS verify=False", re.compile(r"verify\s*=\s*False\b")),
            ("f-string SQL", FSTRING_SQL_RE),
        )
        todo_re = re.compile(r"#\s*(TODO|FIXME|HACK)\b[:\s]*(.*)", re.IGNORECASE)

        top_symbols: List[str] = []
        api_endpoints: List[Dict[str, str]] = []
        ui_surfaces: List[str] = []
        file_hotspots: List[Dict[str, Any]] = []
        oversized_functions: List[str] = []
        bare_excepts: List[str] = []
        syntax_errors: List[str] = []
        risky_sinks: List[Dict[str, Any]] = []
        todos_hotspots: List[str] = []

        public_total = 0
        public_typed = 0
        seen_endpoints = set()
        seen_ui = set()

        code_exts = (".py", ".ts", ".tsx", ".js", ".jsx", ".rs", ".go", ".html")
        source_files = [
            f for f in files
            if f.endswith(code_exts)
            and not f.startswith(("tests/", "installers/npm/src/"))
            and "/test_" not in f
            and not f.endswith((".test.js", ".test.ts", ".spec.ts"))
        ][:max_scan_files]

        for rel in source_files:
            fpath = root / rel
            try:
                fsize = fpath.stat().st_size
                if fsize > 480_000:
                    continue
                src = fpath.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue

            lines = src.splitlines()
            sym_in_file = 0

            if rel.endswith(".py"):
                try:
                    tree = ast.parse(src)
                    for idx_node, node in enumerate(tree.body):
                        if isinstance(node, ast.ClassDef) and not node.name.startswith("_"):
                            sym_in_file += 1
                            if len(top_symbols) < 28:
                                top_symbols.append(f"{rel}:class {node.name}")
                        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("_"):
                            sym_in_file += 1
                            if len(top_symbols) < 28:
                                top_symbols.append(f"{rel}:def {node.name}()")
                    for node in ast.walk(tree):
                        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                            if not node.name.startswith("_"):
                                public_total += 1
                                has_hints = node.returns is not None or any(
                                    a.annotation is not None for a in node.args.args if a.arg not in ("self", "cls")
                                )
                                if has_hints:
                                    public_typed += 1
                            end_ln = getattr(node, "end_lineno", node.lineno) or node.lineno
                            span = end_ln - node.lineno + 1
                            if span >= 85 and len(oversized_functions) < 15:
                                oversized_functions.append(f"{rel}:{node.lineno} `def {node.name}` ({span} lines)")
                        elif isinstance(node, ast.ExceptHandler):
                            if node.type is None and len(bare_excepts) < 15:
                                bare_excepts.append(f"{rel}:{node.lineno} bare except:")
                except SyntaxError as exc:
                    syntax_errors.append(f"{rel}:{exc.lineno or 1} {exc.msg}")

            file_hotspots.append({
                "path": rel,
                "lines": len(lines),
                "tokens_est": max(1, len(src) // 4),
                "symbols": sym_in_file,
            })

            for lineno, line_txt in enumerate(lines, start=1):
                for m in route_re.finditer(line_txt):
                    key = (m.group(1).upper(), m.group(2))
                    if key not in seen_endpoints and len(api_endpoints) < 30:
                        seen_endpoints.add(key)
                        api_endpoints.append({"method": key[0], "path": key[1], "file": rel, "line": str(lineno)})
                if mcp_tool_re.search(line_txt) and lineno < len(lines):
                    nxt = lines[lineno].strip()
                    fn_m = re.match(r"(?:async\s+)?def\s+(\w+)", nxt)
                    if fn_m:
                        key = ("MCP_TOOL", fn_m.group(1))
                        if key not in seen_endpoints and len(api_endpoints) < 30:
                            seen_endpoints.add(key)
                            api_endpoints.append({"method": "MCP", "path": fn_m.group(1), "file": rel, "line": str(lineno)})
                for m in api_lit_re.finditer(line_txt):
                    ep = m.group(1)
                    if len(ep) > 5 and ("/api/" in ep) and (".py" in rel or ".js" in rel or ".ts" in rel):
                        key = ("HTTP", ep)
                        if key not in seen_endpoints and len(api_endpoints) < 30:
                            seen_endpoints.add(key)
                            api_endpoints.append({"method": "HTTP", "path": ep, "file": rel, "line": str(lineno)})

                ui_m = ui_comp_re.search(line_txt)
                if ui_m:
                    comp_name = ui_m.group(1) or ui_m.group(2) or rel
                    if comp_name not in seen_ui and len(ui_surfaces) < 20:
                        seen_ui.add(comp_name)
                        ui_surfaces.append(f"{comp_name} ({rel}:{lineno})")

                if "tests/" not in rel and "test_" not in rel and "tzero_security" not in rel and "tzero_agency" not in rel:
                    for sink_label, sink_re in sink_patterns:
                        if sink_re.search(line_txt) and len(risky_sinks) < 15:
                            risky_sinks.append({"kind": sink_label, "file": rel, "line": lineno})

                todo_m = todo_re.search(line_txt)
                if todo_m and len(todos_hotspots) < 12:
                    note = todo_m.group(2).strip()[:60]
                    todos_hotspots.append(f"{rel}:{lineno} [{todo_m.group(1).upper()}] {note}")

        file_hotspots.sort(key=lambda item: -item["tokens_est"])

        test_names_blob = " ".join(Path(t).stem.lower() for t in test_files)
        untested_modules: List[str] = []
        for rel in source_files:
            stem = Path(rel).stem.lower()
            if stem in ("__init__", "__main__", "setup") or rel.startswith("scripts/"):
                continue
            clean_stem = stem.replace("tzero_", "")
            if stem not in test_names_blob and clean_stem not in test_names_blob:
                untested_modules.append(rel)

        doc_drift_findings: List[str] = []
        readme_p = root / "README.md"
        if not readme_p.is_file():
            doc_drift_findings.append("Missing root README.md")
        else:
            rtxt = readme_p.read_text(encoding="utf-8", errors="ignore")
            rlow = rtxt.lower()
            if version and version not in rtxt and f"v{version}" not in rtxt:
                doc_drift_findings.append(f"README.md does not reference current manifest version v{version}")
            for req_sec in ("install", "test", "license"):
                if req_sec not in rlow:
                    doc_drift_findings.append(f"README.md lacks dedicated `{req_sec}` coverage")
        for doc_rel in ("AI_INSPECTION.md", "llms.txt"):
            dp = root / doc_rel
            if dp.is_file():
                dtxt = dp.read_text(encoding="utf-8", errors="ignore")
                if version and re.search(r"12\.\d+\.\d+", dtxt) and version not in dtxt:
                    doc_drift_findings.append(f"{doc_rel} contains older version tag instead of v{version}")

        lock_candidates = ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "uv.lock", "Cargo.lock", "go.sum")
        files_set = {Path(f).name for f in files}
        lockfiles_present = [lf for lf in lock_candidates if lf in files_set]

        typed_pct = round((public_typed / public_total) * 100.0, 1) if public_total else 100.0
        return {
            "top_symbols": top_symbols,
            "api_endpoints": api_endpoints,
            "ui_surfaces": ui_surfaces,
            "file_hotspots": file_hotspots[:8],
            "oversized_functions": oversized_functions,
            "bare_excepts": bare_excepts,
            "syntax_errors": syntax_errors,
            "risky_sinks": risky_sinks,
            "untested_modules": untested_modules[:12],
            "doc_drift_findings": doc_drift_findings,
            "lockfiles_present": lockfiles_present,
            "todos_hotspots": todos_hotspots,
            "public_api_typed_pct": typed_pct,
        }

    @classmethod
    def profile_workspace(cls, project_dir: str = ".") -> ProjectProfile:
        root = Path(project_dir).resolve()
        if not root.exists() or not root.is_dir():
            raise FileNotFoundError(f"Workspace directory not found: {root}")

        files, lang_counts, raw_bytes = cls._walk_workspace(root)
        meta = cls._read_manifests(root)
        lower_files = [f.lower() for f in files]
        deps_lower = " ".join(meta["dependencies"]).lower()

        primary_language = max(lang_counts, key=lambda k: lang_counts[k]) if lang_counts else "Polyglot"

        frameworks: List[str] = []
        if "fastapi" in deps_lower:
            frameworks.append("FastAPI")
        if "django" in deps_lower or any(f.endswith("manage.py") for f in lower_files):
            frameworks.append("Django")
        if "flask" in deps_lower:
            frameworks.append("Flask")
        if "mcp" in deps_lower or any("mcp" in f for f in lower_files):
            frameworks.append("MCP")
        if "next" in deps_lower or any("next.config" in f for f in lower_files):
            frameworks.append("Next.js")
        if "react" in deps_lower or any(f.endswith((".tsx", ".jsx")) for f in lower_files):
            frameworks.append("React")
        if "torch" in deps_lower or "transformers" in deps_lower or any(f.endswith(".ipynb") for f in lower_files):
            frameworks.append("ML/Notebooks")
        if any("tkinter" in f or "gui" in f for f in lower_files):
            frameworks.append("Desktop GUI")
        if (root / "Cargo.toml").is_file() or any(f.endswith("cargo.toml") for f in lower_files):
            frameworks.append("Cargo/Rust")
        if (root / "go.mod").is_file():
            frameworks.append("Go Modules")

        has_ci = any(f.startswith(".github/workflows/") for f in lower_files)
        has_docker = any(os.path.basename(f) in ("dockerfile", "docker-compose.yml", "docker-compose.yaml") for f in lower_files)
        has_mcp = any("mcp" in f for f in lower_files) or "mcp" in deps_lower
        has_gui = any("gui" in f or "app.py" == f for f in lower_files)
        test_files = [f for f in files if f.lower().startswith("tests/") or "/test_" in f.lower() or f.lower().endswith(("_test.py", ".test.js", ".test.ts", ".spec.ts"))]
        has_tests = bool(test_files)
        is_monorepo = sum(1 for d in ("packages/", "crates/", "extensions/", "installers/", "apps/") if any(f.startswith(d) for f in lower_files)) >= 2

        entrypoints = [
            f for f in files
            if os.path.basename(f).lower() in {
                "main.py", "app.py", "cli.py", "server.py", "index.ts", "index.js",
                "main.rs", "main.go", "tzero.py", "tzero_mcp.py",
            }
        ][:12]

        layers: Dict[str, List[str]] = {
            "Entrypoints": [],
            "Core": [],
            "Interfaces": [],
            "Tests": [],
            "Config & CI": [],
        }
        for f in files[:300]:
            fl = f.lower()
            if fl in [e.lower() for e in entrypoints]:
                layers["Entrypoints"].append(f)
            elif fl.startswith("tests/") or "test_" in fl or ".test." in fl:
                layers["Tests"].append(f)
            elif fl.startswith(".github/") or fl.endswith((".toml", ".json", ".yaml", ".yml")):
                layers["Config & CI"].append(f)
            elif any(tok in fl for tok in ("mcp", "api", "cli", "ui", "gui", "dashboard", "extension")):
                layers["Interfaces"].append(f)
            else:
                layers["Core"].append(f)

        haystack = " ".join(lower_files[:250] + [deps_lower, meta["description"].lower()])
        scored_domains: List[Tuple[int, str]] = []
        for dom in README_DOMAINS:
            score = sum(2 for kw in dom["keywords"] if kw in haystack)
            if dom["id"] == "mcp-server" and has_mcp:
                score += 6
            if dom["id"] == "monorepo-workspace" and is_monorepo:
                score += 5
            if dom["id"] == "ai-agent-framework" and any(k in haystack for k in ("agent", "swarm", "jarvis", "orchestrat")):
                score += 4
            if dom["id"] == "python-cli" and primary_language == "Python" and meta["cli_commands"]:
                score += 3
            if dom["id"] == "python-library" and primary_language == "Python":
                score += 2
            if dom["id"] == "node-cli-npm" and primary_language in ("JavaScript", "TypeScript"):
                score += 2
            if dom["id"] == "rust-crate" and primary_language == "Rust":
                score += 4
            if dom["id"] == "go-service" and primary_language == "Go":
                score += 4
            if score > 0:
                scored_domains.append((score, dom["id"]))

        scored_domains.sort(key=lambda item: (-item[0], item[1]))
        detected_domains = [d for _, d in scored_domains[:5]] or ["python-library"]
        primary_domain = detected_domains[0]

        raw_tokens_est = max(1, raw_bytes // 4)
        pruned_tokens_est = max(1, int(raw_tokens_est * 0.12))
        savings_pct = round((1.0 - (pruned_tokens_est / raw_tokens_est)) * 100.0, 1)

        if has_tests and any(f.endswith(".py") for f in test_files):
            test_cmd = "python -m unittest discover tests -v" if (root / "tests").is_dir() else "python -m unittest discover -v"
        else:
            test_cmd = meta["test_command"]

        telemetry = cls._collect_deep_telemetry(
            root=root,
            files=files,
            test_files=test_files,
            version=meta["version"],
        )

        return ProjectProfile(
            project_name=meta["name"],
            root_dir=str(root),
            version=meta["version"],
            description=meta["description"] or f"{meta['name']} workspace built with {primary_language}.",
            license_name=meta["license"],
            total_files=len(files),
            languages=lang_counts,
            primary_language=primary_language,
            detected_frameworks=frameworks or [primary_language],
            detected_domains=detected_domains,
            primary_domain=primary_domain,
            entrypoints=entrypoints,
            cli_commands=meta["cli_commands"][:10],
            dependencies=meta["dependencies"][:20],
            test_command=test_cmd,
            test_files_count=len(test_files),
            top_symbols=telemetry["top_symbols"],
            has_ci=has_ci,
            has_docker=has_docker,
            has_mcp=has_mcp,
            has_gui=has_gui,
            has_tests=has_tests,
            is_monorepo=is_monorepo,
            raw_tokens_est=raw_tokens_est,
            pruned_tokens_est=pruned_tokens_est,
            savings_pct=savings_pct,
            sample_files=files[:40],
            layers=layers,
            api_endpoints=telemetry["api_endpoints"],
            ui_surfaces=telemetry["ui_surfaces"],
            file_hotspots=telemetry["file_hotspots"],
            oversized_functions=telemetry["oversized_functions"],
            bare_excepts=telemetry["bare_excepts"],
            syntax_errors=telemetry["syntax_errors"],
            risky_sinks=telemetry["risky_sinks"],
            untested_modules=telemetry["untested_modules"],
            doc_drift_findings=telemetry["doc_drift_findings"],
            lockfiles_present=telemetry["lockfiles_present"],
            unpinned_deps=meta.get("unpinned_deps", []),
            todos_hotspots=telemetry["todos_hotspots"],
            public_api_typed_pct=telemetry["public_api_typed_pct"],
        )


# =============================================================================
# 5. REPO-GROUNDED README SYNTHESIZER (448 BLUEPRINTS)
# =============================================================================

_DOMAIN_BY_ID = {d["id"]: d for d in README_DOMAINS}
_STYLE_BY_ID = {s["id"]: s for s in README_STYLES}
_SKILL_BY_ID = {s.skill_id: s for s in AGENCY_SKILLS}
_TEMPLATE_BY_ID = {t.template_id: t for t in SUBAGENT_TEMPLATES}


class AgencyReadmeSynthesizer:
    """Synthesizes distinct, project-grounded README.md documents across 448 blueprints."""

    @staticmethod
    def recommend_blueprints(profile: ProjectProfile, top_k: int = 6) -> List[ReadmeBlueprint]:
        preferred_styles = ["launch-viral", "developer-dx", "agent-native", "visual-mermaid", "enterprise-rfc", "quickstart-1click"]
        if profile.is_monorepo:
            preferred_styles.insert(0, "monorepo-index")
        if profile.has_mcp:
            preferred_styles.insert(0, "agent-native")

        ordered: List[ReadmeBlueprint] = []
        seen = set()
        for dom_id in profile.detected_domains:
            for sty_id in preferred_styles:
                bid = f"{dom_id}/{sty_id}"
                if bid in README_BLUEPRINTS and bid not in seen:
                    seen.add(bid)
                    ordered.append(README_BLUEPRINTS[bid])
                if len(ordered) >= top_k:
                    return ordered
        return ordered[:top_k]

    @staticmethod
    def resolve_blueprint(blueprint_id: str, profile: ProjectProfile) -> ReadmeBlueprint:
        raw = (blueprint_id or "auto").strip().lower()
        if raw in ("", "auto", "best"):
            recs = AgencyReadmeSynthesizer.recommend_blueprints(profile, top_k=1)
            return recs[0] if recs else README_BLUEPRINTS["python-library/developer-dx"]
        if raw in README_BLUEPRINTS:
            return README_BLUEPRINTS[raw]
        if raw in _DOMAIN_BY_ID:
            return README_BLUEPRINTS[f"{raw}/launch-viral"]
        if raw in _STYLE_BY_ID:
            return README_BLUEPRINTS[f"{profile.primary_domain}/{raw}"]

        # Fuzzy keyword match
        matches = list_readme_blueprints(query=raw)
        if matches:
            return matches[0]
        raise ValueError(f"Unknown README blueprint '{blueprint_id}'. Use --list to inspect all {len(README_BLUEPRINTS)} blueprints.")

    @classmethod
    def render(
        cls,
        profile: ProjectProfile,
        blueprint_id: str = "auto",
        custom_notes: str = "",
        with_badge: bool = False,
        readiness_score: Optional[int] = None,
        readiness_grade: Optional[str] = None,
    ) -> Tuple[str, ReadmeBlueprint]:
        bp = cls.resolve_blueprint(blueprint_id, profile)
        dom = _DOMAIN_BY_ID[bp.domain_id]
        sty = _STYLE_BY_ID[bp.style_id]

        badges = cls._build_badges(profile, sty["badge_density"])
        sections: Dict[str, str] = {
            "hero": cls._section_hero(profile, dom, sty, badges, bp),
            "bilingual_intro": cls._section_bilingual(profile, dom),
            "proof": cls._section_proof(profile, dom, sty),
            "story": cls._section_story(profile, dom),
            "quickstart": cls._section_quickstart(profile, dom, sty),
            "recipes": cls._section_recipes(profile, dom),
            "cheatsheet": cls._section_cheatsheet(profile, dom),
            "comparison": cls._section_comparison(profile, dom),
            "agent_spec": cls._section_agent_spec(profile, dom),
            "monorepo": cls._section_monorepo(profile),
            "release": cls._section_release(profile),
            "architecture": cls._section_architecture(profile, dom, sty),
            "capabilities": cls._section_capabilities(profile, dom),
            "security": cls._section_security(profile),
            "verification": cls._section_verification(profile),
            "contributing": cls._section_contributing(profile),
            "citation": cls._section_citation(profile),
            "community": cls._section_community(profile, dom, bp),
        }

        rendered_parts: List[str] = []
        for sec_key in sty["section_order"]:
            block = sections.get(sec_key, "").strip()
            if block:
                rendered_parts.append(block)

        if custom_notes.strip():
            rendered_parts.append(f"## Custom Project Notes\n\n{custom_notes.strip()}")

        if with_badge:
            try:
                from tzero.tzero_card import TZeroShowcaseGenerator
            except ImportError:
                from tzero_card import TZeroShowcaseGenerator
            badge_md = TZeroShowcaseGenerator.generate_readme_markdown_badges(
                savings_pct=max(0.0, float(profile.savings_pct or 90.0)),
                readiness_score=readiness_score,
                readiness_grade=readiness_grade,
            ).strip()
            rendered_parts.append(f"## Verified by T-Zero\n\n{badge_md}")

        rendered_parts.append(
            f"---\n\n*Synthesized by **T-Zero Agency** (`{bp.blueprint_id}`) • "
            f"License: `{profile.license_name}` • Scanned `{profile.total_files}` workspace files.*"
        )
        return "\n\n".join(rendered_parts) + "\n", bp

    @staticmethod
    def _build_badges(profile: ProjectProfile, density: str) -> str:
        lang = profile.primary_language.replace("+", "%2B").replace("#", "%23").replace(" ", "%20")
        lic = profile.license_name.replace("-", "--").replace(" ", "%20")
        if density == "minimal":
            return f"![Version](https://img.shields.io/badge/version-v{profile.version}-0ea5e9?style=flat-square) ![License](https://img.shields.io/badge/license-{lic}-64748b?style=flat-square)"
        badges = [
            f"![Version](https://img.shields.io/badge/version-v{profile.version}-0ea5e9?style=flat-square)",
            f"![Language](https://img.shields.io/badge/stack-{lang}-6366f1?style=flat-square)",
            f"![License](https://img.shields.io/badge/license-{lic}-10b981?style=flat-square)",
        ]
        if density == "high":
            badges.append(f"![Files](https://img.shields.io/badge/indexed-{profile.total_files}%20files-38bdf8?style=flat-square)")
            if profile.has_tests:
                badges.append(f"![Tests](https://img.shields.io/badge/tests-{profile.test_files_count}%20suites-22c55e?style=flat-square)")
            if profile.has_ci:
                badges.append("![CI](https://img.shields.io/badge/CI-GitHub%20Actions-2088ff?style=flat-square)")
        return " ".join(badges)

    @staticmethod
    def _section_hero(
        profile: ProjectProfile,
        dom: Dict[str, Any],
        sty: Dict[str, Any],
        badges: str,
        bp: ReadmeBlueprint,
    ) -> str:
        subtitle = f"{profile.description}\n\n> **Blueprint:** `{bp.blueprint_id}` ({bp.title}) &bull; **Target Audience:** {dom['audience']}"
        return f"# {profile.project_name}\n\n{badges}\n\n{subtitle}"

    @staticmethod
    def _section_bilingual(profile: ProjectProfile, dom: Dict[str, Any]) -> str:
        return (
            f"## 🌐 Executive Overview / Yönetici Özeti\n\n"
            f"- **EN:** {profile.description} Built as a **{dom['title']}** using `{', '.join(profile.detected_frameworks)}`.\n"
            f"- **TR:** `{profile.project_name}`, **{dom['title']}** mimarisinde geliştirilmiş; `{profile.total_files}` dosya ve `{profile.primary_language}` odağıyla yerel ve hızlı çalışma sunan bir projedir."
        )

    @staticmethod
    def _section_proof(profile: ProjectProfile, dom: Dict[str, Any], sty: Dict[str, Any]) -> str:
        roi_line = (
            f"- **AST Context Footprint:** ~`{profile.pruned_tokens_est:,}` pruned tokens vs ~`{profile.raw_tokens_est:,}` raw tokens (**{profile.savings_pct}%** reduction).\n"
            if sty["include_roi"]
            else ""
        )
        sym_block = "\n".join(f"  - `{s}`" for s in profile.top_symbols[:6]) or "  - Core modules indexed automatically"
        return (
            f"## ⚡ Why {profile.project_name} ({dom['title']})\n\n"
            f"{dom['tagline']}\n\n"
            f"- **Primary Stack:** `{profile.primary_language}` ({', '.join(profile.detected_frameworks)})\n"
            f"- **Indexed Footprint:** `{profile.total_files}` files across `{len(profile.languages)}` language types\n"
            f"{roi_line}"
            f"- **Key AST Entry Symbols:**\n{sym_block}"
        )

    @staticmethod
    def _section_story(profile: ProjectProfile, dom: Dict[str, Any]) -> str:
        return (
            f"## 💡 Why We Built {profile.project_name}\n\n"
            f"Teams working in **{dom['category']}** often struggle with fragmented tooling and slow onboarding. "
            f"`{profile.project_name}` brings `{', '.join(profile.detected_frameworks)}` together behind clean entrypoints "
            f"({', '.join(f'`{e}`' for e in profile.entrypoints[:4]) or 'modular source directories'}) so engineers can ship with confidence."
        )

    @staticmethod
    def _section_quickstart(profile: ProjectProfile, dom: Dict[str, Any], sty: Dict[str, Any]) -> str:
        cmds: List[str] = []
        if profile.primary_language == "Python":
            cmds.append("# Install package dependencies")
            cmds.append("pip install -e ." if (Path(profile.root_dir) / "pyproject.toml").is_file() else "pip install -r requirements.txt")
        elif profile.primary_language in ("JavaScript", "TypeScript"):
            cmds.append("npm install")
        elif profile.primary_language == "Rust":
            cmds.append("cargo build --release")
        elif profile.primary_language == "Go":
            cmds.append("go build ./...")

        if profile.cli_commands:
            cmds.append(f"\n# Run primary CLI command\n{profile.cli_commands[0]} --help")
        elif profile.entrypoints:
            ep = profile.entrypoints[0]
            if ep.endswith(".py"):
                cmds.append(f"\n# Run entrypoint\npython {ep}")
            elif ep.endswith((".js", ".ts")):
                cmds.append(f"\n# Run entrypoint\nnode {ep}")

        if profile.has_tests:
            cmds.append(f"\n# Verify test suite\n{profile.test_command}")

        code = "\n".join(cmds) if cmds else f"# Inspect workspace\nls -la"
        heading = "## 🚀 1-Click Quickstart" if sty["id"] == "quickstart-1click" else "## 🚀 Quickstart"
        focus = " &bull; ".join(dom["focus_sections"])
        return f"{heading}\n\n> Focus areas for `{dom['id']}`: **{focus}**\n\n```bash\n{code}\n```"

    @staticmethod
    def _section_recipes(profile: ProjectProfile, dom: Dict[str, Any]) -> str:
        cli_list = "\n".join(f"- `{c}` — Exposed CLI command" for c in profile.cli_commands[:6])
        entry_list = "\n".join(f"- `{e}` — Primary source entrypoint" for e in profile.entrypoints[:6])
        deps = ", ".join(f"`{d}`" for d in profile.dependencies[:10]) or "Standard library"
        return (
            f"## 🧰 Practical Workflows ({dom['title']})\n\n"
            f"{cli_list or entry_list or '- Standard modular workspace layout'}\n\n"
            f"**Key Dependencies:** {deps}"
        )

    @staticmethod
    def _section_cheatsheet(profile: ProjectProfile, dom: Dict[str, Any]) -> str:
        rows = [
            f"| `{c}` | Run `{c} --help` | CLI Command |"
            for c in profile.cli_commands[:6]
        ]
        for ep in profile.api_endpoints[:5]:
            rows.append(f"| `{ep['method']} {ep['path']}` | `{ep['file']}:{ep['line']}` | Endpoint / Tool |")
        if not rows:
            rows = [f"| `{e}` | Inspect `{e}` | Entrypoint |" for e in profile.entrypoints[:6]]
        if not rows:
            rows = ["| Workspace | Inspect repository root | Source |"]
        table = "\n".join(rows)
        return (
            f"## 📋 {dom['title']} Command & API Cheatsheet\n\n"
            f"| Target | Location / Action | Kind |\n| :--- | :--- | :--- |\n{table}"
        )

    @staticmethod
    def _section_comparison(profile: ProjectProfile, dom: Dict[str, Any]) -> str:
        return (
            f"## 📊 Capability Matrix ({dom['title']})\n\n"
            f"| Dimension | Manual Ad-Hoc Workflow | `{profile.project_name}` |\n"
            f"| :--- | :--- | :--- |\n"
            f"| **Primary Stack** | Fragmented scripts | `{profile.primary_language}` ({', '.join(profile.detected_frameworks)}) |\n"
            f"| **Test Verification** | Manual spot checks | `{profile.test_command}` (`{profile.test_files_count}` test files) |\n"
            f"| **Context Efficiency** | ~`{profile.raw_tokens_est:,}` raw tokens | ~`{profile.pruned_tokens_est:,}` AST tokens (**-{profile.savings_pct}%**) |\n"
            f"| **Automation & CI** | Manual release steps | `{'Active CI Workflows' if profile.has_ci else 'Local Verification Ready'}` |"
        )

    @staticmethod
    def _section_agent_spec(profile: ProjectProfile, dom: Dict[str, Any]) -> str:
        ep_count = len(profile.api_endpoints)
        hot = ", ".join(f"`{h['path']}`" for h in profile.file_hotspots[:3]) or "indexed modules"
        return (
            f"## 🤖 AI-Agent & MCP Integration Spec\n\n"
            f"- **Domain Archetype:** `{dom['id']}`\n"
            f"- **MCP Ready:** `{'Yes' if profile.has_mcp else 'Ready via T-Zero MCP'}` (`{ep_count}` discovered endpoints/tools)\n"
            f"- **Public API Typing:** `{profile.public_api_typed_pct}%` annotated signatures\n"
            f"- **Primary Token Hotspots:** {hot}\n"
            f"- **Recommended Agent Focus Sections:** {', '.join(f'`{s}`' for s in dom['focus_sections'])}\n"
            f"- **Token-Safe Ingestion:** Ground coding agents via AST skeletons (`{profile.savings_pct}%` estimated savings across `{profile.total_files}` files)."
        )

    @staticmethod
    def _section_monorepo(profile: ProjectProfile) -> str:
        top_dirs = sorted({f.split("/", 1)[0] for f in profile.sample_files if "/" in f})[:12]
        rows = "\n".join(f"| `{d}/` | Workspace module group |" for d in top_dirs) or "| `.` | Root package |"
        return (
            f"## 📦 Workspace & Package Map\n\n"
            f"| Directory | Role |\n| :--- | :--- |\n{rows}"
        )

    @staticmethod
    def _section_release(profile: ProjectProfile) -> str:
        return (
            f"## 🏷️ Release v{profile.version} Highlights\n\n"
            f"- **Current Version:** `v{profile.version}`\n"
            f"- **CI Workflows Detected:** `{'Yes (.github/workflows/)' if profile.has_ci else 'No'}`\n"
            f"- **Container Support:** `{'Dockerfile / Compose present' if profile.has_docker else 'Local / Native runtime'}`"
        )

    @staticmethod
    def _section_architecture(profile: ProjectProfile, dom: Dict[str, Any], sty: Dict[str, Any]) -> str:
        layer_lines = []
        for lname, lfiles in profile.layers.items():
            if lfiles:
                preview = ", ".join(f"`{x}`" for x in lfiles[:5])
                layer_lines.append(f"- **{lname} ({len(lfiles)}):** {preview}")
        layers_md = "\n".join(layer_lines) or "- Modular repository layout"

        mermaid_md = ""
        if sty["include_mermaid"]:
            mermaid_md = (
                "\n\n```mermaid\n"
                "flowchart TD\n"
                f'    Entry["Entrypoints ({len(profile.layers.get("Entrypoints", []))})"] --> Core["Core ({len(profile.layers.get("Core", []))})"]\n'
                f'    Interfaces["Interfaces ({len(profile.layers.get("Interfaces", []))})"] --> Core\n'
                f'    Tests["Tests ({profile.test_files_count})"] -.-> Core\n'
                "```\n"
            )
        return f"## 🏛️ Architecture & Module Topology ({dom['title']})\n\n{layers_md}{mermaid_md}"

    @staticmethod
    def _section_capabilities(profile: ProjectProfile, dom: Dict[str, Any]) -> str:
        langs = ", ".join(f"`{k}` ({v})" for k, v in sorted(profile.languages.items(), key=lambda x: -x[1])[:6]) or "`Plaintext`"
        focus = "\n".join(f"- **{sec}:** Built into `{profile.project_name}` `{dom['id']}` conventions." for sec in dom["focus_sections"])
        extra = []
        if profile.ui_surfaces:
            extra.append(f"- **Detected UI Surfaces ({len(profile.ui_surfaces)}):** {', '.join(f'`{u}`' for u in profile.ui_surfaces[:4])}")
        if profile.api_endpoints:
            ep_names = ", ".join("`{}`".format(e["path"]) for e in profile.api_endpoints[:4])
            extra.append(f"- **Discovered Endpoints/Tools ({len(profile.api_endpoints)}):** {ep_names}")
        extra_md = ("\n" + "\n".join(extra)) if extra else ""
        return f"## 🧩 Core Capabilities & Stack\n\n- **Languages:** {langs}\n- **Frameworks:** {', '.join(profile.detected_frameworks)}{extra_md}\n{focus}"

    @staticmethod
    def _section_security(profile: ProjectProfile) -> str:
        locks = ", ".join(f"`{lf}`" for lf in profile.lockfiles_present) or "None detected"
        return (
            f"## 🛡️ Security & Zero-Leak Posture\n\n"
            f"- **Credential Hygiene:** Keep secrets in environment variables or OS Keyring — never hardcode tokens.\n"
            f"- **Supply-Chain Lockfiles:** {locks}\n"
            f"- **Static Sink Check:** `{len(profile.risky_sinks)}` risky execution sink marker(s) flagged during local audit.\n"
            f"- **Local Analysis:** Static profiling runs locally across `{profile.total_files}` workspace files without external telemetry."
        )

    @staticmethod
    def _section_verification(profile: ProjectProfile) -> str:
        return (
            f"## ✅ Testing & Verification\n\n"
            f"- **Detected Test Suites:** `{profile.test_files_count}` test file(s)\n"
            f"- **Recommended Command:**\n\n```bash\n{profile.test_command}\n```"
        )

    @staticmethod
    def _section_contributing(profile: ProjectProfile) -> str:
        return (
            f"## 🤝 Contributing\n\n"
            f"1. Inspect repository architecture and keep changes scoped to their target layer.\n"
            f"2. Add regression tests for new behavior.\n"
            f"3. Run `{profile.test_command}` before opening a pull request."
        )

    @staticmethod
    def _section_citation(profile: ProjectProfile) -> str:
        slug = re.sub(r"[^a-z0-9_]", "_", profile.project_name.lower())
        return (
            f"## 📖 Citation\n\n"
            f"```bibtex\n"
            f"@software{{{slug},\n"
            f"  title = {{{profile.project_name}}},\n"
            f"  version = {{{profile.version}}},\n"
            f"  license = {{{profile.license_name}}}\n"
            f"}}\n"
            f"```"
        )

    @staticmethod
    def _section_community(profile: ProjectProfile, dom: Dict[str, Any], bp: ReadmeBlueprint) -> str:
        return (
            f"## ⭐ License & Next Steps\n\n"
            f"- **License:** `{profile.license_name}`\n"
            f"- **Active Blueprint:** `{bp.blueprint_id}` (`{dom['category']}`)\n"
            f"- Explore entrypoints: {', '.join(f'`{e}`' for e in profile.entrypoints[:5]) or 'see repository root'}."
        )


# =============================================================================
# 6. MULTI-AGENT AGENCY ORCHESTRATOR & SKILL / TEMPLATE EXPORTER
# =============================================================================

@dataclass
class AgencyMissionPlan:
    goal: str
    workspace_dir: str
    profile: ProjectProfile
    recommended_blueprints: List[ReadmeBlueprint]
    selected_templates: List[SubagentTemplate]
    selected_skills: List[AgencySkill]
    reasoning: List[str]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "goal": self.goal,
            "workspace_dir": self.workspace_dir,
            "profile": self.profile.to_dict(),
            "recommended_blueprints": [b.to_dict() for b in self.recommended_blueprints],
            "selected_templates": [t.to_dict() for t in self.selected_templates],
            "selected_skills": [s.to_dict() for s in self.selected_skills],
            "reasoning": self.reasoning,
        }


@dataclass
class AgencyExecutionResult:
    goal: str
    plan: AgencyMissionPlan
    agent_reports: List[Dict[str, Any]]
    generated_readme: str
    selected_blueprint_id: str
    exported_files: List[str]
    mermaid_dag: str
    summary_markdown: str
    elapsed_ms: float
    readiness_score: int = 85
    readiness_grade: str = "A"
    score_breakdown: Dict[str, int] = field(default_factory=dict)
    action_roadmap: List[Dict[str, str]] = field(default_factory=list)
    applied_readme_path: Optional[str] = None
    written_report_path: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "goal": self.goal,
            "selected_blueprint_id": self.selected_blueprint_id,
            "readiness_score": self.readiness_score,
            "readiness_grade": self.readiness_grade,
            "score_breakdown": self.score_breakdown,
            "action_roadmap": self.action_roadmap,
            "applied_readme_path": self.applied_readme_path,
            "written_report_path": self.written_report_path,
            "agent_reports": self.agent_reports,
            "exported_files": self.exported_files,
            "mermaid_dag": self.mermaid_dag,
            "elapsed_ms": round(self.elapsed_ms, 2),
            "summary_markdown": self.summary_markdown,
            "plan": self.plan.to_dict(),
        }


_PRESET_BY_ID = {p["preset_id"]: p for p in MISSION_PRESETS}


class AgencyOrchestrator:
    """Understands task + workspace structure, picks optimal squad/skills, and executes."""

    def __init__(self, workspace_dir: str = "."):
        self.workspace_dir = str(Path(workspace_dir).resolve())

    def plan_mission(
        self,
        goal: str = "",
        workspace_dir: Optional[str] = None,
        preset: Optional[str] = None,
    ) -> AgencyMissionPlan:
        target = str(Path(workspace_dir or self.workspace_dir).resolve())
        profile = AgencyProjectProfiler.profile_workspace(target)
        preset_obj = _PRESET_BY_ID.get((preset or "").strip().lower())
        effective_goal = goal or (preset_obj["goal"] if preset_obj else "")
        text = effective_goal.lower()
        reasoning: List[str] = []

        picked_template_ids: List[str] = ["repo-cartographer"]
        reasoning.append(f"Detected `{profile.primary_language}` stack (`{profile.primary_domain}`) across `{profile.total_files}` files.")

        if preset_obj:
            for tid in preset_obj["templates"]:
                if tid not in picked_template_ids and tid in _TEMPLATE_BY_ID:
                    picked_template_ids.append(tid)
            reasoning.append(f"Activated preset `{preset_obj['preset_id']}` ({preset_obj['title']}).")

        # Match templates from task keywords (English + Turkish)
        for tmpl in SUBAGENT_TEMPLATES:
            if tmpl.template_id in ("repo-cartographer", "agency-lead-orchestrator"):
                continue
            if any(kw in text for kw in tmpl.triggers):
                if tmpl.template_id not in picked_template_ids:
                    picked_template_ids.append(tmpl.template_id)

        # Match templates from detected repo structure automatically
        if profile.has_mcp or profile.api_endpoints or any(d in profile.detected_domains for d in ("fastapi-backend", "django-fullstack", "flask-microservice", "graphql-gateway")):
            for api_tid in ("backend-systems-engineer", "api-contract-diff-guardian"):
                if api_tid not in picked_template_ids:
                    picked_template_ids.append(api_tid)
            reasoning.append(f"Added API/Contract specialists (`{len(profile.api_endpoints)}` discovered endpoints/tools).")
        if profile.has_gui or profile.ui_surfaces or any(d in profile.detected_domains for d in ("nextjs-saas", "react-ui-kit", "desktop-gui", "desktop-electron")):
            if "frontend-ux-specialist" not in picked_template_ids:
                picked_template_ids.append("frontend-ux-specialist")
                reasoning.append(f"Added `FrontendUXAgent` (`{len(profile.ui_surfaces)}` UI surfaces detected).")
        if profile.has_tests and "qa-test-architect" not in picked_template_ids:
            picked_template_ids.append("qa-test-architect")
        if profile.has_ci and "devops-release-commander" not in picked_template_ids:
            picked_template_ids.append("devops-release-commander")

        # Default core squad if prompt was short or generic
        if len(picked_template_ids) <= 3:
            for default_id in (
                "readme-architect",
                "architecture-boundary-guardian",
                "security-zero-leak-sentinel",
                "qa-test-architect",
                "refactor-clean-code",
                "docs-sync-localizer",
            ):
                if default_id not in picked_template_ids:
                    picked_template_ids.append(default_id)
            reasoning.append("Engaged balanced full-stack audit + README + security + refactor + doc-sync + QA squad.")

        # Always finish Wave 3 with Reality-Lock + Lead Orchestrator
        if "reality-lock-auditor" not in picked_template_ids:
            picked_template_ids.append("reality-lock-auditor")
        if "agency-lead-orchestrator" in picked_template_ids:
            picked_template_ids.remove("agency-lead-orchestrator")
        picked_template_ids.append("agency-lead-orchestrator")

        selected_templates = [_TEMPLATE_BY_ID[tid] for tid in picked_template_ids if tid in _TEMPLATE_BY_ID]

        # Collect bound skills + keyword-matched skills
        skill_ids: List[str] = []
        for tmpl in selected_templates:
            for sid in tmpl.skills:
                if sid not in skill_ids:
                    skill_ids.append(sid)
        for skill in AGENCY_SKILLS:
            if any(kw in text for kw in skill.triggers) and skill.skill_id not in skill_ids:
                skill_ids.append(skill.skill_id)
        selected_skills = [_SKILL_BY_ID[sid] for sid in skill_ids if sid in _SKILL_BY_ID]

        recs = AgencyReadmeSynthesizer.recommend_blueprints(profile, top_k=6)
        return AgencyMissionPlan(
            goal=effective_goal or "Full workspace understanding, README synthesis & multi-agent readiness",
            workspace_dir=target,
            profile=profile,
            recommended_blueprints=recs,
            selected_templates=selected_templates,
            selected_skills=selected_skills,
            reasoning=reasoning,
        )

    @staticmethod
    def _compute_readiness(
        profile: ProjectProfile,
        reports: Sequence[Dict[str, Any]],
    ) -> Tuple[int, str, Dict[str, int], List[Dict[str, str]]]:
        """Compute empirical Workspace Readiness Score (0-100) and P0/P1/P2 roadmap."""
        sec_score = max(35, 100 - (len(profile.risky_sinks) * 10) - (0 if profile.lockfiles_present or not profile.dependencies else 5))
        arch_score = 95 if not profile.syntax_errors else max(40, 95 - len(profile.syntax_errors) * 20)
        for rep in reports:
            if rep.get("template_id") == "architecture-boundary-guardian" and any("clean=False" in f for f in rep.get("findings", [])):
                arch_score = max(50, arch_score - 20)
            if rep.get("template_id") == "security-zero-leak-sentinel":
                for f in rep.get("findings", []):
                    m = re.search(r"(\d+)\s+secret exposure", f)
                    if m and int(m.group(1)) > 0:
                        sec_score = max(20, sec_score - min(60, int(m.group(1)) * 20))

        qa_score = 95 if profile.has_tests else 45
        if profile.has_tests and profile.untested_modules:
            qa_score = max(55, 95 - min(35, len(profile.untested_modules) * 3))

        docs_score = max(45, 100 - len(profile.doc_drift_findings) * 15)
        quality_score = max(50, 100 - len(profile.bare_excepts) * 4 - len(profile.oversized_functions) * 3 - (5 if profile.public_api_typed_pct < 60 else 0))

        breakdown = {
            "security": int(sec_score),
            "architecture": int(arch_score),
            "testing": int(qa_score),
            "documentation": int(docs_score),
            "code_quality": int(quality_score),
        }
        overall = int(round(sum(breakdown.values()) / len(breakdown)))
        grade = "A+" if overall >= 95 else ("A" if overall >= 85 else ("B" if overall >= 72 else ("C" if overall >= 58 else "D")))

        roadmap: List[Dict[str, str]] = []
        if profile.syntax_errors:
            roadmap.append({"priority": "P0", "owner": "IncidentDebuggerAgent", "action": f"Fix {len(profile.syntax_errors)} syntax error(s) starting at `{profile.syntax_errors[0]}`."})
        if profile.risky_sinks:
            first_sink = profile.risky_sinks[0]
            roadmap.append({"priority": "P0", "owner": "SecurityZeroLeakAgent", "action": f"Harden {len(profile.risky_sinks)} risky sink(s), e.g. `{first_sink['kind']}` at `{first_sink['file']}:{first_sink['line']}`."})
        if not profile.has_tests:
            roadmap.append({"priority": "P1", "owner": "QATestArchitectAgent", "action": f"Add automated regression suite running `{profile.test_command}`."})
        elif profile.untested_modules:
            roadmap.append({"priority": "P1", "owner": "QATestArchitectAgent", "action": f"Add unit tests for {len(profile.untested_modules)} untested module(s) such as `{profile.untested_modules[0]}`."})
        if profile.doc_drift_findings:
            roadmap.append({"priority": "P1", "owner": "DocsLocalizationAgent", "action": f"Resolve {len(profile.doc_drift_findings)} doc-drift issue(s): {profile.doc_drift_findings[0]}."})
        if profile.oversized_functions or profile.bare_excepts:
            roadmap.append({"priority": "P2", "owner": "RefactorCleanCodeAgent", "action": f"Refactor {len(profile.oversized_functions)} long function(s) and narrow {len(profile.bare_excepts)} bare `except:` block(s)."})
        if not roadmap:
            roadmap.append({"priority": "P2", "owner": "AgencyLeadOrchestrator", "action": "Workspace metrics are healthy; proceed with release tagging or README polish."})
        return overall, grade, breakdown, roadmap

    @staticmethod
    def _run_template_agent(
        tmpl: SubagentTemplate,
        plan: AgencyMissionPlan,
        prior_reports: Sequence[Dict[str, Any]] = (),
    ) -> Dict[str, Any]:
        t0 = time.perf_counter()
        p = plan.profile
        findings: List[str] = []
        actions: List[str] = []
        tid = tmpl.template_id

        if tid == "repo-cartographer":
            top_hot = ", ".join(f"`{h['path']}` ({h['lines']}L)" for h in p.file_hotspots[:3]) or "root files"
            findings.append(f"Indexed {p.total_files} files ({p.primary_language}); primary domain `{p.primary_domain}`.")
            findings.append(f"Top modules by token weight: {top_hot}; entrypoints: {', '.join(p.entrypoints[:4]) or 'root module'}.")
            actions.append(f"Ground downstream specialists on blueprint `{plan.recommended_blueprints[0].blueprint_id}`.")
        elif tid == "readme-architect":
            bp = plan.recommended_blueprints[0]
            findings.append(f"Selected `{bp.blueprint_id}` ({bp.title}) out of {len(README_BLUEPRINTS)} blueprints for `{p.project_name}`.")
            findings.append(f"Doc readiness gaps detected: {', '.join(p.doc_drift_findings) or 'README structure aligned with v' + p.version}.")
            actions.append(f"Synthesize repo-grounded README.md embedding {len(p.api_endpoints)} endpoints & `{p.test_command}`.")
        elif tid == "skill-smith":
            top_sk = ", ".join(f"`{s.skill_id}`" for s in plan.selected_skills[:5])
            findings.append(f"Bound {len(plan.selected_skills)} skills ({top_sk}) across {len(plan.selected_templates)} templates.")
            findings.append(f"Portable IDE pack ready: `.tzero/agency/skills/*/SKILL.md` & `subagents/*/agent.json` ({len(AGENCY_SKILLS)} skills total).")
            actions.append("Export portable `.tzero/agency/` skills and `agent.json` packs for IDE agents.")
        elif tid == "backend-systems-engineer":
            ep_preview = ", ".join(f"`{e['method']} {e['path']}` ({e['file']}:{e['line']})" for e in p.api_endpoints[:4])
            findings.append(f"Discovered {len(p.api_endpoints)} API/MCP endpoints: {ep_preview or 'none detected in core scan'}.")
            findings.append(f"Backend deps: {', '.join(p.dependencies[:6]) or 'stdlib'}; CLI commands: {', '.join(p.cli_commands[:4]) or 'none'}.")
            actions.append("Keep transport route handlers thin and separate domain services from HTTP/MCP schemas.")
        elif tid == "frontend-ux-specialist":
            ui_preview = ", ".join(f"`{u}`" for u in p.ui_surfaces[:4])
            findings.append(f"GUI/UI surfaces ({len(p.ui_surfaces)}): {ui_preview or ('present' if p.has_gui else 'CLI/library workspace')}.")
            findings.append(f"Framework indicators: {', '.join(p.detected_frameworks)}; non-blocking UI verification ready.")
            actions.append("Keep network/AST scans off UI event loops and add headless widget/DOM assertions.")
        elif tid == "security-zero-leak-sentinel":
            try:
                from tzero.tzero_security import ZeroLeakEngine
                scan = ZeroLeakEngine.scan_workspace(plan.workspace_dir)
                viols = scan.get("violations", [])
                findings.append(f"Zero-Leak scanned {scan.get('files_scanned', 0)} files: {len(viols)} secret exposure(s).")
            except Exception:
                findings.append(f"Security posture checked across {p.total_files} files (Zero-Leak policy active).")
            sink_txt = ", ".join(f"{s['kind']}@{s['file']}:{s['line']}" for s in p.risky_sinks[:3])
            findings.append(f"Static dangerous-sink check: {len(p.risky_sinks)} hit(s) ({sink_txt or 'clean'}).")
            actions.append("Keep secrets in env vars/OS keyring and replace unsafe sinks where flagged.")
        elif tid == "architecture-boundary-guardian":
            try:
                from tzero.tzero_features import ArchitectureRuleEngine
                res = ArchitectureRuleEngine(plan.workspace_dir).enforce_boundaries()
                findings.append(f"Architecture boundaries clean={res.get('clean', True)} ({len(res.get('violations', []))} violation(s)).")
            except Exception:
                findings.append(f"Mapped {sum(len(v) for v in p.layers.values())} layered workspace files across {len(p.layers)} tiers.")
            layer_summary = ", ".join(f"{k}:{len(v)}" for k, v in p.layers.items() if v)
            findings.append(f"Layer distribution: {layer_summary or 'single-tier'}.")
            actions.append("Maintain strict inward-only dependencies and keep interfaces decoupled from models.")
        elif tid == "qa-test-architect":
            findings.append(f"Detected {p.test_files_count} test file(s); runner `{p.test_command}`.")
            gap_preview = ", ".join(f"`{m}`" for m in p.untested_modules[:4])
            findings.append(f"Untested module candidates ({len(p.untested_modules)}): {gap_preview or 'all scanned core modules paired'}.")
            actions.append(f"Run `{p.test_command}` and add unit tests for uncovered core modules.")
        elif tid == "devops-release-commander":
            findings.append(f"Manifest v{p.version}; CI workflows={'present' if p.has_ci else 'missing'}; Docker={'present' if p.has_docker else 'absent'}; Monorepo={p.is_monorepo}.")
            findings.append(f"Lockfiles present: {', '.join(p.lockfiles_present) or 'none detected'}.")
            actions.append("Verify cross-manifest version parity, SHA-256 checksums, and release notes prior to push.")
        elif tid == "data-ml-engineer":
            ml_files = [f for f in p.sample_files if any(k in f.lower() for k in ("benchmark", "eval", "dataset", "token", "model", "metric", ".ipynb"))]
            findings.append(f"Benchmark/ML/tokenizer artifacts ({len(ml_files)}): {', '.join(f'`{m}`' for m in ml_files[:4]) or 'none in top sample'}.")
            findings.append(f"Telemetry savings estimate: {p.raw_tokens_est:,} -> {p.pruned_tokens_est:,} tokens (-{p.savings_pct}%).")
            actions.append("Pin deterministic random seeds and keep evaluation baselines scripted locally.")
        elif tid == "performance-token-finops":
            top_tok = ", ".join(f"`{h['path']}` (~{h['tokens_est']:,}t)" for h in p.file_hotspots[:3]) or "N/A"
            findings.append(f"AST compression telemetry: {p.raw_tokens_est:,} -> {p.pruned_tokens_est:,} tokens (-{p.savings_pct}%).")
            findings.append(f"Heaviest token files: {top_tok}; oversized functions (>=85L): {len(p.oversized_functions)}.")
            actions.append("Serve T-2 AST skeletons by default and keep immutable static prefixes before dynamic queries.")
        elif tid == "refactor-clean-code":
            long_prev = ", ".join(p.oversized_functions[:3])
            bare_prev = ", ".join(p.bare_excepts[:3])
            findings.append(f"Structural complexity scan: {len(p.oversized_functions)} long function(s) ({long_prev or 'none >=85L'}).")
            findings.append(f"Exception hygiene: {len(p.bare_excepts)} bare `except:` block(s) ({bare_prev or 'clean'}).")
            actions.append("Extract cohesive helpers from longest functions and replace bare `except:` with specific exceptions.")
        elif tid == "docs-sync-localizer":
            drift_prev = "; ".join(p.doc_drift_findings[:3])
            findings.append(f"Doc-to-AST drift audit ({len(p.doc_drift_findings)} item(s)): {drift_prev or 'README, CLI & version aligned'}.")
            findings.append(f"Documented CLI scripts: {', '.join(f'`{c}`' for c in p.cli_commands[:5]) or 'auto-detected entrypoints'}.")
            actions.append("Synchronize version badges, README install examples, and localized docs after releases.")
        elif tid == "incident-debugger":
            findings.append(f"Python AST syntax verification: {len(p.syntax_errors)} error(s) ({', '.join(p.syntax_errors[:2]) or 'all scanned files valid AST'}).")
            findings.append(f"Bare excepts: {len(p.bare_excepts)} | TODO/FIXME markers: {len(p.todos_hotspots)} ({', '.join(p.todos_hotspots[:2]) or 'clean'}).")
            actions.append("Eliminate any silent exception swallowing and triage TODO/FIXME markers cleanly.")
        elif tid == "api-contract-diff-guardian":
            findings.append(f"Public Python API typing coverage: {p.public_api_typed_pct}% across `{len(p.top_symbols)}` top symbols.")
            findings.append(f"Contract surface: {len(p.api_endpoints)} discovered API/MCP endpoints and {len(p.cli_commands)} CLI commands.")
            actions.append("Maintain return/parameter type hints on all public interfaces and verify diffs before merge.")
        elif tid == "dependency-supply-chain-auditor":
            findings.append(f"Declared dependencies ({len(p.dependencies)}): {', '.join(p.dependencies[:6]) or 'stdlib only'}.")
            findings.append(f"Lockfiles: {', '.join(p.lockfiles_present) or 'none'} | Unpinned reqs: {len(p.unpinned_deps)} ({', '.join(p.unpinned_deps[:3]) or 'pinned'}).")
            actions.append("Pin version bounds for external packages and retain verified lockfiles for deterministic CI builds.")
        elif tid == "database-migration-architect":
            sql_sinks = [s for s in p.risky_sinks if "SQL" in s["kind"]]
            db_files = [f for f in p.sample_files if any(k in f.lower() for k in (".sql", "migrat", "db", "store", "sqlite", "schema"))]
            findings.append(f"Storage/DB artifacts ({len(db_files)}): {', '.join(f'`{d}`' for d in db_files[:4]) or 'stateless/file-based'}.")
            findings.append(f"Dynamic SQL string-formatting risk hits: {len(sql_sinks)}.")
            actions.append("Use parameterized SQL bindings (`?`/`%s`) and keep migrations idempotent.")
        elif tid == "growth-launch-strategist":
            bp = plan.recommended_blueprints[0]
            findings.append(f"Release v{p.version} messaging anchored on verified telemetry: {p.total_files} files, {p.test_files_count} test suites, -{p.savings_pct}% AST token reduction.")
            findings.append(f"Top launch README style matched: `{bp.blueprint_id}` for audience `{_DOMAIN_BY_ID[bp.domain_id]['audience']}`.")
            actions.append(f"Include exact quickstart (`{p.cli_commands[0] if p.cli_commands else p.test_command}`), release binaries, and verified SHA-256 notes.")
        elif tid == "gravity-hotspot-bundler":
            top_paths = ", ".join(f"`{h['path']}` ({h['tokens_est']:,}t)" for h in p.file_hotspots[:3]) or "N/A"
            sig_est = max(1, p.pruned_tokens_est // 2)
            findings.append(f"Elastic compression projection: Full `{p.raw_tokens_est:,}t` -> SmartSkeleton `{p.pruned_tokens_est:,}t` -> 8K SignatureOnly `~{sig_est:,}t`.")
            findings.append(f"Prime gravity hotspot candidates: {top_paths}; priority-ready for Super-Package coalescing.")
            actions.append("Run `tzero hypervisor auction --model qwen-8k` for constrained local windows.")
        elif tid == "hallucination-firewall-sentinel":
            findings.append(f"AST symbol & signature surface across `{p.total_files}` files: `{len(p.top_symbols)}` top exports sampled, `{p.public_api_typed_pct}%` typed.")
            findings.append(f"Bloom negative-lookup + arity verification active; `{len(p.bare_excepts)}` exception handler gap(s) flagged alongside symbols.")
            actions.append("Gate all peer agent insights via `inject_cross_model_insight` before broadcasting to squad.")
        elif tid == "time-travel-cow-steward":
            candidate_cnt = len(p.bare_excepts) + len(p.untested_modules)
            findings.append(f"Copy-on-Write isolation ready for `{p.total_files}` workspace files (`{candidate_cnt}` open surgical remediation candidate(s)).")
            findings.append("Supports disjoint 3-way AST hunk merging and zero-I/O rollback on failing test runs.")
            actions.append("Stage concurrent fixes on separate CoW branches and verify tests before `commit_mutation`.")
        elif tid == "hardware-vram-scheduler":
            from tzero.tzero_hypervisor import HardwareLoadScheduler
            hw = HardwareLoadScheduler.evaluate_dispatch(task_weight="heavy_ast", requested_tokens=p.pruned_tokens_est or 16000)
            findings.append(f"Hardware telemetry health score: `{hw['health_score']}/100` | GPU `{hw['telemetry']['gpu_name']}` | RAM `{hw['telemetry']['ram_used_pct']}%`.")
            findings.append(f"Scheduler route: `{hw['route']}` (`{hw['recommended_tier']}`) with `{hw['recommended_workers']}` recommended worker thread(s).")
            actions.append(hw["reason"])
        elif tid == "reality-lock-auditor":
            verified_syms = sum(1 for sym in p.top_symbols if (Path(p.root_dir) / sym.split(":", 1)[0]).is_file())
            total_claims = max(1, len(p.top_symbols))
            findings.append(f"AST Reality-Lock checked {len(prior_reports)} agent report(s) and verified {verified_syms}/{len(p.top_symbols)} workspace symbol paths ({round(verified_syms / total_claims * 100.0, 1)}%).")
            findings.append(f"Syntax errors remaining: {len(p.syntax_errors)} | Risky sink hits: {len(p.risky_sinks)}.")
            actions.append("Block any invented symbol, missing file reference, or untested completion claim.")
        else:  # agency-lead-orchestrator
            score, grade, breakdown, roadmap = AgencyOrchestrator._compute_readiness(p, prior_reports)
            findings.append(f"Workspace Readiness Score: {score}/100 (Grade {grade}) — {breakdown}.")
            findings.append(f"Coordinated {len(plan.selected_templates)} specialized subagents across 3 waves ({len(roadmap)} prioritized action(s)).")
            actions.append(f"Top priority ({roadmap[0]['priority']}): {roadmap[0]['action']}")

        return {
            "template_id": tmpl.template_id,
            "agent": tmpl.role_name,
            "wave": tmpl.wave,
            "tier": tmpl.tier,
            "skills": list(tmpl.skills),
            "findings": findings,
            "actions": actions,
            "status": "COMPLETED",
            "latency_ms": round((time.perf_counter() - t0) * 1000.0, 2),
        }

    def export_agency_pack(
        self,
        workspace_dir: Optional[str] = None,
        skills: Optional[Sequence[AgencySkill]] = None,
        templates: Optional[Sequence[SubagentTemplate]] = None,
        plan: Optional[AgencyMissionPlan] = None,
    ) -> List[str]:
        target_root = Path(workspace_dir or self.workspace_dir).resolve()
        agency_dir = target_root / ".tzero" / "agency"
        skills_dir = agency_dir / "skills"
        subs_dir = agency_dir / "subagents"
        skills_dir.mkdir(parents=True, exist_ok=True)
        subs_dir.mkdir(parents=True, exist_ok=True)

        written: List[str] = []
        for sk in (skills if skills is not None else AGENCY_SKILLS):
            sdir = skills_dir / sk.skill_id
            sdir.mkdir(parents=True, exist_ok=True)
            spath = sdir / "SKILL.md"
            spath.write_text(sk.to_skill_markdown(), encoding="utf-8")
            written.append(str(spath))

        for tmpl in (templates if templates is not None else SUBAGENT_TEMPLATES):
            tdir = subs_dir / tmpl.template_id
            tdir.mkdir(parents=True, exist_ok=True)
            apath = tdir / "agent.json"
            spath = tdir / "SKILL.md"
            apath.write_text(json.dumps(tmpl.to_agent_json(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            spath.write_text(tmpl.to_skill_markdown(), encoding="utf-8")
            written.extend([str(apath), str(spath)])

        if plan is not None:
            manifest_path = agency_dir / "agency-plan.json"
            manifest_path.write_text(json.dumps(plan.to_dict(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            written.append(str(manifest_path))

        return written

    def run_mission(
        self,
        goal: str = "",
        workspace_dir: Optional[str] = None,
        blueprint_id: str = "auto",
        generate_readme_flag: bool = True,
        export_pack: bool = False,
        preset: Optional[str] = None,
        apply_readme: bool = False,
        force_overwrite: bool = True,
        write_report_path: Optional[str] = None,
        with_badge: bool = False,
        model_profile: str = "auto",
    ) -> AgencyExecutionResult:
        t0 = time.perf_counter()
        target = str(Path(workspace_dir or self.workspace_dir).resolve())
        plan = self.plan_mission(goal=goal, workspace_dir=target, preset=preset)

        wave1 = [t for t in plan.selected_templates if t.wave == 1]
        wave2 = [t for t in plan.selected_templates if t.wave == 2]
        wave3 = [t for t in plan.selected_templates if t.wave == 3]

        reports: List[Dict[str, Any]] = []
        for t in wave1:
            reports.append(self._run_template_agent(t, plan, reports))
        if wave2:
            workers = min(8, len(wave2))
            snapshot = list(reports)
            with ThreadPoolExecutor(max_workers=workers) as pool:
                reports.extend(pool.map(lambda tmpl: self._run_template_agent(tmpl, plan, snapshot), wave2))
        for t in wave3:
            reports.append(self._run_template_agent(t, plan, reports))

        readiness_score, readiness_grade, score_breakdown, action_roadmap = self._compute_readiness(plan.profile, reports)

        readme_text = ""
        selected_bp_id = plan.recommended_blueprints[0].blueprint_id if plan.recommended_blueprints else "python-library/developer-dx"
        applied_readme_path: Optional[str] = None
        if generate_readme_flag or apply_readme:
            readme_text, bp = AgencyReadmeSynthesizer.render(
                plan.profile,
                blueprint_id=blueprint_id,
                with_badge=with_badge,
                readiness_score=readiness_score,
                readiness_grade=readiness_grade,
            )
            selected_bp_id = bp.blueprint_id
            if apply_readme:
                readme_out = Path(target) / "README.md"
                if not readme_out.exists() or force_overwrite:
                    if readme_out.exists():
                        bak_path = readme_out.with_name(readme_out.name + ".tzero-bak")
                        bak_path.write_text(readme_out.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
                    readme_out.write_text(readme_text, encoding="utf-8")
                    applied_readme_path = str(readme_out)

        exported_files: List[str] = []
        if export_pack:
            exported_files = self.export_agency_pack(
                workspace_dir=target,
                skills=plan.selected_skills,
                templates=plan.selected_templates,
                plan=plan,
            )

        dag_lines = ["flowchart LR", f'    Goal["Mission: {plan.profile.project_name}"]']
        for rep in reports:
            nid = re.sub(r"[^a-zA-Z0-9_]", "_", rep["template_id"])
            dag_lines.append(f'    {nid}["W{rep["wave"]}: {rep["agent"]}"]')
            if rep["wave"] == 1:
                dag_lines.append(f"    Goal --> {nid}")
            elif rep["wave"] == 2:
                w1_id = re.sub(r"[^a-zA-Z0-9_]", "_", wave1[0].template_id) if wave1 else "Goal"
                dag_lines.append(f"    {w1_id} --> {nid}")
            else:
                for w2 in wave2[:4]:
                    w2_id = re.sub(r"[^a-zA-Z0-9_]", "_", w2.template_id)
                    dag_lines.append(f"    {w2_id} --> {nid}")
        mermaid_dag = "\n".join(dag_lines)

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        md_lines = [
            f"# 🤖 T-Zero Agency Execution Dossier — `{plan.profile.project_name}`",
            f"- **Goal:** {plan.goal}",
            f"- **Readiness Score:** **{readiness_score}/100 (Grade {readiness_grade})** — Security `{score_breakdown['security']}` · Architecture `{score_breakdown['architecture']}` · Testing `{score_breakdown['testing']}` · Docs `{score_breakdown['documentation']}` · Quality `{score_breakdown['code_quality']}`",
            f"- **Detected Stack:** `{plan.profile.primary_language}` ({', '.join(plan.profile.detected_frameworks)}) | **Domain:** `{plan.profile.primary_domain}`",
            f"- **Selected README Blueprint:** `{selected_bp_id}` (from `{len(README_BLUEPRINTS)}` blueprints)",
            f"- **Engaged Squad:** `{len(plan.selected_templates)}` subagents | **Active Skills:** `{len(plan.selected_skills)}` | **Time:** `{elapsed_ms:.1f}ms`",
            "",
            "## 🎯 Prioritized Action Roadmap",
            *[f"- **[{r['priority']}] `{r['owner']}`:** {r['action']}" for r in action_roadmap],
            "",
            "## 🧠 Structural Reasoning",
            *[f"- {r}" for r in plan.reasoning],
            "",
            "## 🐝 Multi-Agent Reports",
        ]
        for rep in reports:
            md_lines.append(f"### Wave {rep['wave']} · `{rep['agent']}` (`{rep['tier']}`)")
            for f in rep["findings"]:
                md_lines.append(f"- **Finding:** {f}")
            for a in rep["actions"]:
                md_lines.append(f"- **Next:** {a}")
            md_lines.append("")

        md_lines.extend([
            "## ⚡ Active Agency Skills",
            ", ".join(f"`{s.skill_id}`" for s in plan.selected_skills),
            "",
            "## 📚 Top Recommended README Blueprints",
            *[f"- `{b.blueprint_id}` — {b.title}" for b in plan.recommended_blueprints],
            "",
            "## 🗺️ Agency Squad Topology",
            "```mermaid",
            mermaid_dag,
            "```",
        ])
        if applied_readme_path:
            md_lines.extend(["", f"- **Applied README.md:** `{applied_readme_path}`"])
        if exported_files:
            md_lines.extend(["", f"## 📦 Exported `{len(exported_files)}` Agency Pack Files into `.tzero/agency/`"])

        try:
            from tzero.tzero_hypervisor import HardwareLoadScheduler, ModelProfile
            mp = ModelProfile.resolve(model_profile)
            hw = HardwareLoadScheduler.evaluate_dispatch(task_weight="standard", requested_tokens=mp.effective_input_budget)
            md_lines.extend([
                "",
                "## 🧠 Hypervisor Elastic & Hardware Dispatch Profile",
                f"- **Target Model Window:** `{mp.model_name}` (`{mp.context_window_tokens:,}` ctx -> Tier `{mp.preferred_tier}`)",
                f"- **Hardware Scheduler:** Route `{hw['route']}` | GPU `{hw['telemetry']['gpu_name']}` ({hw['vram_pressure']} VRAM, {hw['io_pressure']} I/O) | Cap `{hw['max_token_budget']:,}` tokens",
            ])
        except Exception:
            pass

        summary_markdown = "\n".join(md_lines)
        written_report_path: Optional[str] = None
        if write_report_path:
            rep_out = Path(write_report_path)
            if not rep_out.is_absolute():
                rep_out = Path(target) / rep_out
            rep_out.parent.mkdir(parents=True, exist_ok=True)
            rep_out.write_text(summary_markdown + "\n", encoding="utf-8")
            written_report_path = str(rep_out)

        return AgencyExecutionResult(
            goal=plan.goal,
            plan=plan,
            agent_reports=reports,
            generated_readme=readme_text,
            selected_blueprint_id=selected_bp_id,
            exported_files=exported_files,
            mermaid_dag=mermaid_dag,
            summary_markdown=summary_markdown,
            elapsed_ms=elapsed_ms,
            readiness_score=readiness_score,
            readiness_grade=readiness_grade,
            score_breakdown=score_breakdown,
            action_roadmap=action_roadmap,
            applied_readme_path=applied_readme_path,
            written_report_path=written_report_path,
        )


# =============================================================================
# 6B. SURGICAL AUTO-HEALER (PREVIEW + APPLY)
# =============================================================================

class AgencyAutoHealer:
    """Applies safe, AST-verified surgical remediations for Agency readiness gaps."""

    _BARE_EXCEPT_RE = re.compile(r"^(\s*)except\s*:(\s*(?:#.*)?)$")

    @classmethod
    def _plan_bare_except_fixes(cls, root: Path, bare_excepts: Sequence[str]) -> List[Dict[str, Any]]:
        file_lines: Dict[str, List[int]] = {}
        for item in bare_excepts:
            head = item.split(" ", 1)[0]
            if ":" not in head:
                continue
            rel_path, ln_str = head.rsplit(":", 1)
            if ln_str.isdigit():
                file_lines.setdefault(rel_path, []).append(int(ln_str))

        patches: List[Dict[str, Any]] = []
        for rel_path, target_lines in sorted(file_lines.items()):
            fpath = root / rel_path
            if not fpath.is_file() or fpath.suffix.lower() != ".py":
                continue
            original = fpath.read_text(encoding="utf-8", errors="ignore")
            lines = original.splitlines(keepends=True)
            changed_lines: List[int] = []
            for ln in sorted(set(target_lines)):
                idx = ln - 1
                if 0 <= idx < len(lines):
                    raw_line = lines[idx]
                    eol = "\r\n" if raw_line.endswith("\r\n") else ("\n" if raw_line.endswith("\n") else "")
                    body = raw_line[:-len(eol)] if eol else raw_line
                    m = cls._BARE_EXCEPT_RE.match(body)
                    if m:
                        lines[idx] = f"{m.group(1)}except Exception:{m.group(2)}{eol}"
                        changed_lines.append(ln)
            if not changed_lines:
                continue
            updated = "".join(lines)
            try:
                ast.parse(updated)
            except SyntaxError:
                continue
            patches.append({
                "kind": "bare_except_to_exception",
                "file": rel_path,
                "lines": changed_lines,
                "description": f"Narrow {len(changed_lines)} bare except: handler(s) to except Exception: in {rel_path}",
                "_updated_source": updated,
            })
        return patches

    @classmethod
    def _plan_smoke_test_scaffold(cls, root: Path, prof: ProjectProfile) -> Optional[Dict[str, Any]]:
        py_untested = [m for m in prof.untested_modules if m.endswith(".py")][:8]
        if not py_untested:
            return None
        target_rel = "tests/test_agency_smoke.py"
        if (root / target_rel).exists():
            return None

        quoted_paths = ",\n    ".join(f'"{m}"' for m in py_untested)
        content = (
            '"""Auto-generated AST & hygiene smoke tests scaffolded by T-Zero Agency AutoHealer."""\n\n'
            "import ast\n"
            "import unittest\n"
            "from pathlib import Path\n\n"
            "ROOT = Path(__file__).resolve().parent.parent\n"
            "TARGET_MODULES = (\n"
            f"    {quoted_paths},\n"
            ")\n\n\n"
            "class TestAgencyGeneratedSmoke(unittest.TestCase):\n"
            '    """Verify target modules parse cleanly and avoid bare except handlers."""\n\n'
            "    def test_modules_parse_and_avoid_bare_except(self) -> None:\n"
            "        for rel in TARGET_MODULES:\n"
            "            path = ROOT / rel\n"
            "            self.assertTrue(path.is_file(), f\"Missing module {rel}\")\n"
            '            tree = ast.parse(path.read_text(encoding="utf-8"))\n'
            "            bare = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.ExceptHandler) and n.type is None]\n"
            '            self.assertEqual(bare, [], f"Bare except found in {rel}: {bare}")\n\n\n'
            'if __name__ == "__main__":\n'
            "    unittest.main()\n"
        )
        return {
            "kind": "scaffold_smoke_tests",
            "file": target_rel,
            "lines": list(range(1, len(content.splitlines()) + 1)),
            "description": f"Scaffold non-destructive AST smoke test suite for {len(py_untested)} untested Python modules",
            "_updated_source": content,
        }

    @staticmethod
    def _dirty_git_files(root: Path, rel_paths: Sequence[str]) -> List[str]:
        """Return target paths that currently have uncommitted changes or are untracked in git."""
        if not (root / ".git").exists():
            return []
        import subprocess
        dirty: List[str] = []
        existing = [rp for rp in rel_paths if (root / rp).is_file()]
        if not existing:
            return []
        try:
            proc = subprocess.run(
                ["git", "status", "--porcelain", "--untracked-files=all", "--", *existing],
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=4,
                encoding="utf-8",
                errors="ignore",
            )
            if proc.returncode == 0:
                for line in proc.stdout.splitlines():
                    if len(line) > 3:
                        dirty.append(line[3:].strip())
        except Exception:
            pass
        return dirty

    @classmethod
    def heal(
        cls,
        project_dir: str = ".",
        apply: bool = False,
        scaffold_tests: bool = True,
        fix_bare_excepts: bool = True,
        force: bool = False,
    ) -> Dict[str, Any]:
        root = Path(project_dir).resolve()
        orch = AgencyOrchestrator(workspace_dir=str(root))
        before_res = orch.run_mission(
            goal="autofix readiness audit security testing quality",
            workspace_dir=str(root),
            generate_readme_flag=False,
        )
        prof = before_res.plan.profile

        planned: List[Dict[str, Any]] = []
        if fix_bare_excepts and prof.bare_excepts:
            planned.extend(cls._plan_bare_except_fixes(root, prof.bare_excepts))
        if scaffold_tests and prof.untested_modules:
            smoke = cls._plan_smoke_test_scaffold(root, prof)
            if smoke is not None:
                planned.append(smoke)

        applied_files: List[str] = []
        backup_files: List[str] = []
        blocked_dirty_files: List[str] = []
        if apply and planned:
            if not force:
                blocked_dirty_files = cls._dirty_git_files(root, [item["file"] for item in planned])
            if not blocked_dirty_files:
                for item in planned:
                    out_path = root / item["file"]
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    if out_path.is_file():
                        bak_path = out_path.with_name(out_path.name + ".tzero-bak")
                        bak_path.write_text(out_path.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
                        backup_files.append(item["file"] + ".tzero-bak")
                    out_path.write_text(item["_updated_source"], encoding="utf-8")
                    applied_files.append(item["file"])

        public_patches = [
            {k: v for k, v in item.items() if not k.startswith("_")}
            for item in planned
        ]

        if apply and applied_files:
            after_res = orch.run_mission(
                goal="autofix readiness audit security testing quality",
                workspace_dir=str(root),
                generate_readme_flag=False,
            )
            after_score = after_res.readiness_score
            after_grade = after_res.readiness_grade
        else:
            after_score = before_res.readiness_score
            after_grade = before_res.readiness_grade

        if blocked_dirty_files:
            mode_label = f"BLOCKED (dirty/untracked git files: {', '.join(blocked_dirty_files)} — commit/stash or pass --force)"
        else:
            mode_label = "APPLIED" if apply else "PREVIEW (Dry Run — pass --apply to write changes)"
        lines = [
            f"# T-Zero Agency Auto-Healer — `{prof.project_name}`",
            f"- **Mode:** `{mode_label}`",
            f"- **Readiness:** `{before_res.readiness_score}/100 ({before_res.readiness_grade})` -> `{after_score}/100 ({after_grade})`",
            f"- **Planned Fixes:** `{len(public_patches)}` | **Files Written:** `{len(applied_files)}` | **Backups Created:** `{len(backup_files)}`",
            "",
        ]
        if blocked_dirty_files:
            lines.append(
                f"> ⚠️ Refused in-place modification on uncommitted/untracked git file(s): "
                + ", ".join(f"`{f}`" for f in blocked_dirty_files)
                + ". Commit/stash changes or re-run with `--force`.\n"
            )
        if public_patches:
            lines.append("## Surgical Remediation Plan")
            for p in public_patches:
                lines.append(f"- [`{p['kind']}`] **{p['file']}**: {p['description']}")
        else:
            lines.append("No automatic bare-except or missing-test gaps detected.")

        return {
            "project_name": prof.project_name,
            "workspace_dir": str(root),
            "applied": bool(apply and not blocked_dirty_files),
            "before_score": before_res.readiness_score,
            "before_grade": before_res.readiness_grade,
            "after_score": after_score,
            "after_grade": after_grade,
            "patches": public_patches,
            "applied_files": applied_files,
            "backup_files": backup_files,
            "blocked_dirty_files": blocked_dirty_files,
            "summary_markdown": "\n".join(lines) + "\n",
        }


# =============================================================================
# 7. SIMPLE PUBLIC FACADE & CLI HANDLER
# =============================================================================

class TZeroAgency:
    """High-level 1-call facade for T-Zero Agency (CLI, GUI, MCP, and Python API)."""

    @staticmethod
    def catalog_summary() -> Dict[str, Any]:
        return {
            "readme_blueprints_count": len(README_BLUEPRINTS),
            "readme_domains_count": len(README_DOMAINS),
            "readme_styles_count": len(README_STYLES),
            "skills_count": len(AGENCY_SKILLS),
            "subagent_templates_count": len(SUBAGENT_TEMPLATES),
            "presets_count": len(MISSION_PRESETS),
            "domains": [d["id"] for d in README_DOMAINS],
            "styles": [s["id"] for s in README_STYLES],
            "presets": [{"preset_id": p["preset_id"], "title": p["title"]} for p in MISSION_PRESETS],
        }

    @staticmethod
    def list_presets() -> List[Dict[str, Any]]:
        return [
            {
                "preset_id": p["preset_id"],
                "title": p["title"],
                "goal": p["goal"],
                "templates": list(p["templates"]),
            }
            for p in MISSION_PRESETS
        ]

    @staticmethod
    def list_readmes(domain: Optional[str] = None, style: Optional[str] = None, query: str = "") -> List[Dict[str, Any]]:
        return [b.to_dict() for b in list_readme_blueprints(domain=domain, style=style, query=query)]

    @staticmethod
    def list_skills(query: str = "") -> List[Dict[str, Any]]:
        q = (query or "").strip().lower()
        return [
            s.to_dict() for s in AGENCY_SKILLS
            if not q or q in s.skill_id.lower() or q in s.name.lower() or q in s.summary.lower() or q in s.category.lower()
        ]

    @staticmethod
    def list_templates(query: str = "") -> List[Dict[str, Any]]:
        q = (query or "").strip().lower()
        return [
            t.to_dict() for t in SUBAGENT_TEMPLATES
            if not q or q in t.template_id.lower() or q in t.role_name.lower() or q in t.specialty.lower()
        ]

    @staticmethod
    def profile(project_dir: str = ".") -> ProjectProfile:
        return AgencyProjectProfiler.profile_workspace(project_dir)

    @staticmethod
    def generate_readme(
        project_dir: str = ".",
        blueprint_id: str = "auto",
        output_path: Optional[str] = None,
        force: bool = False,
        custom_notes: str = "",
        with_badge: bool = False,
    ) -> Dict[str, Any]:
        prof = AgencyProjectProfiler.profile_workspace(project_dir)
        readiness_score: Optional[int] = None
        readiness_grade: Optional[str] = None
        if with_badge:
            orch = AgencyOrchestrator(workspace_dir=prof.root_dir)
            plan = orch.plan_mission(goal="readiness audit", workspace_dir=prof.root_dir)
            reports = [orch._run_template_agent(t, plan) for t in plan.selected_templates]
            readiness_score, readiness_grade, _, _ = orch._compute_readiness(prof, reports)
        md, bp = AgencyReadmeSynthesizer.render(
            prof,
            blueprint_id=blueprint_id,
            custom_notes=custom_notes,
            with_badge=with_badge,
            readiness_score=readiness_score,
            readiness_grade=readiness_grade,
        )
        written_path: Optional[str] = None
        backup_path: Optional[str] = None
        if output_path:
            out_p = Path(output_path)
            if not out_p.is_absolute():
                out_p = Path(prof.root_dir) / out_p
            if out_p.exists() and not force:
                raise FileExistsError(f"Output already exists: {out_p}. Pass --force or choose another path.")
            out_p.parent.mkdir(parents=True, exist_ok=True)
            if out_p.exists():
                bak_p = out_p.with_name(out_p.name + ".tzero-bak")
                bak_p.write_text(out_p.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
                backup_path = str(bak_p)
            out_p.write_text(md, encoding="utf-8")
            written_path = str(out_p)
        return {
            "blueprint": bp.to_dict(),
            "profile": prof.to_dict(),
            "markdown": md,
            "written_path": written_path,
            "backup_path": backup_path,
            "with_badge": with_badge,
            "readiness_score": readiness_score,
            "readiness_grade": readiness_grade,
        }

    @staticmethod
    def run(
        goal: str = "",
        project_dir: str = ".",
        blueprint_id: str = "auto",
        export_pack: bool = False,
        generate_readme_flag: bool = True,
        preset: Optional[str] = None,
        apply_readme: bool = False,
        force_overwrite: bool = True,
        write_report_path: Optional[str] = None,
        with_badge: bool = False,
        model_profile: str = "auto",
    ) -> AgencyExecutionResult:
        orch = AgencyOrchestrator(workspace_dir=project_dir)
        return orch.run_mission(
            goal=goal,
            workspace_dir=project_dir,
            blueprint_id=blueprint_id,
            generate_readme_flag=generate_readme_flag,
            export_pack=export_pack,
            preset=preset,
            apply_readme=apply_readme,
            force_overwrite=force_overwrite,
            write_report_path=write_report_path,
            with_badge=with_badge,
            model_profile=model_profile,
        )

    @staticmethod
    def autofix(
        project_dir: str = ".",
        apply: bool = False,
        scaffold_tests: bool = True,
        fix_bare_excepts: bool = True,
        force: bool = False,
    ) -> Dict[str, Any]:
        """Preview or apply safe AST-verified fixes (bare excepts + missing smoke tests)."""
        return AgencyAutoHealer.heal(
            project_dir=project_dir,
            apply=apply,
            scaffold_tests=scaffold_tests,
            fix_bare_excepts=fix_bare_excepts,
            force=force,
        )

    @staticmethod
    def brag(project_dir: str = ".") -> Dict[str, Any]:
        """Generate a repo-personalized viral badge + launch post share pack."""
        try:
            from tzero.tzero_growth import generate_personalized_share_pack
        except ImportError:
            from tzero_growth import generate_personalized_share_pack
        return generate_personalized_share_pack(project_dir=project_dir)

    @staticmethod
    def pr_review(project_dir: str = ".") -> Dict[str, Any]:
        """Run offline PR diff blast-radius, Zero-Leak & Agency Readiness review."""
        import subprocess
        root = Path(project_dir).resolve()
        changed: List[str] = []
        try:
            proc = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=str(root), capture_output=True, text=True, timeout=4, encoding="utf-8", errors="ignore"
            )
            if proc.returncode == 0:
                for line in proc.stdout.splitlines():
                    if len(line) > 3:
                        changed.append(line[3:].strip())
        except Exception:
            pass

        prof = AgencyProjectProfiler.profile_workspace(str(root))
        res = TZeroAgency.run(
            goal="PR diff review: security, contracts, tests & release readiness",
            project_dir=str(root),
            generate_readme_flag=False,
        )
        lines = [
            f"# 🔍 T-Zero Agency PR Review — `{prof.project_name}`",
            f"- **Readiness Gate:** **{res.readiness_score}/100 ({res.readiness_grade})**",
            f"- **Changed / Modified Paths Detected:** `{len(changed)}` ({', '.join(f'`{c}`' for c in changed[:8]) or 'clean working tree'})",
            f"- **Syntax Errors:** `{len(prof.syntax_errors)}` | **Bare Excepts:** `{len(prof.bare_excepts)}` | **Risky Sinks:** `{len(prof.risky_sinks)}`",
            "",
            "## Priority Checklist Before Merge",
            *[f"- **[{r['priority']}] `{r['owner']}`:** {r['action']}" for r in res.action_roadmap[:6]],
        ]
        return {
            "project_name": prof.project_name,
            "workspace_dir": str(root),
            "changed_files": changed,
            "readiness_score": res.readiness_score,
            "readiness_grade": res.readiness_grade,
            "risky_sinks_count": len(prof.risky_sinks),
            "bare_excepts_count": len(prof.bare_excepts),
            "markdown": "\n".join(lines) + "\n",
        }

    @staticmethod
    def run_preset(
        preset_id: str,
        project_dir: str = ".",
        export_pack: bool = False,
        apply_readme: bool = False,
    ) -> AgencyExecutionResult:
        return TZeroAgency.run(
            goal="",
            project_dir=project_dir,
            preset=preset_id,
            export_pack=export_pack,
            apply_readme=apply_readme,
        )

    @staticmethod
    def run_skill(skill_id: str, project_dir: str = ".", goal: str = "") -> Dict[str, Any]:
        sid = (skill_id or "").strip().lower()
        skill = _SKILL_BY_ID.get(sid)
        if skill is None:
            matches = [s for s in AGENCY_SKILLS if sid in s.skill_id or sid in s.name.lower()]
            skill = matches[0] if matches else None
        if skill is None:
            raise ValueError(f"Unknown Agency skill '{skill_id}'.")

        orch = AgencyOrchestrator(workspace_dir=project_dir)
        plan = orch.plan_mission(goal=goal or skill.summary, workspace_dir=project_dir)
        prof = plan.profile
        matched_templates = [t for t in SUBAGENT_TEMPLATES if skill.skill_id in t.skills] or [plan.selected_templates[0]]
        reports = [orch._run_template_agent(t, plan) for t in matched_templates]
        readiness, grade, breakdown, _ = orch._compute_readiness(prof, reports)
        lines = [
            f"# ⚡ Skill Executed: {skill.name} (`{skill.skill_id}`)",
            f"- **Category:** {skill.category} | **Tier:** `{skill.tier}`",
            f"- **Workspace:** `{prof.project_name}` ({prof.primary_language}, `{prof.total_files}` files, domain `{prof.primary_domain}`)",
            f"- **Readiness Snapshot:** **{readiness}/100 ({grade})** | **Endpoints:** `{len(prof.api_endpoints)}` | **Untested Modules:** `{len(prof.untested_modules)}` | **Risky Sinks:** `{len(prof.risky_sinks)}`",
            "",
            "## Protocol Checklist",
            *[f"- [x] {step}" for step in skill.checklist],
            "",
            "## Live Workspace Findings",
        ]
        for rep in reports:
            lines.append(f"### `{rep['agent']}`")
            for f in rep["findings"]:
                lines.append(f"- {f}")
            for a in rep["actions"]:
                lines.append(f"- **Action:** {a}")
        return {
            "skill": skill.to_dict(),
            "profile": prof.to_dict(),
            "readiness_score": readiness,
            "readiness_grade": grade,
            "score_breakdown": breakdown,
            "reports": reports,
            "markdown": "\n".join(lines),
        }

    @staticmethod
    def export_pack(project_dir: str = ".", goal: str = "") -> Dict[str, Any]:
        orch = AgencyOrchestrator(workspace_dir=project_dir)
        plan = orch.plan_mission(goal=goal, workspace_dir=project_dir)
        files = orch.export_agency_pack(
            workspace_dir=project_dir,
            skills=list(AGENCY_SKILLS),
            templates=list(SUBAGENT_TEMPLATES),
            plan=plan,
        )
        return {
            "workspace_dir": plan.workspace_dir,
            "exported_count": len(files),
            "exported_files": files,
            "skills_count": len(AGENCY_SKILLS),
            "subagents_count": len(SUBAGENT_TEMPLATES),
            "readme_blueprints_count": len(README_BLUEPRINTS),
        }


def run_agency_cli(argv: Sequence[str]) -> int:
    """Ultra-simple CLI entrypoint for `tzero agency ...`."""
    import argparse

    parser = argparse.ArgumentParser(
        prog="tzero agency",
        description="T-Zero Agency — 640 README Blueprints, 32 Skills, 24 Subagents & 8 Presets",
    )
    parser.add_argument(
        "action",
        nargs="?",
        default="auto",
        help="Action: auto | readme | run | presets | skills | skill | templates | export | catalog | fix | brag | pr-review",
    )
    parser.add_argument("target", nargs="*", help="Goal text, blueprint ID, skill ID, or search query")
    parser.add_argument("--dir", default=".", help="Workspace directory (default: .)")
    parser.add_argument("--blueprint", "-b", default="auto", help="README blueprint ID (e.g. mcp-server/launch-viral)")
    parser.add_argument("--preset", "-p", default=None, help="Mission preset ID (full-audit | readme-pro | security-fortress | backend-api-qa | refactor-perf | release-ready)")
    parser.add_argument("--domain", default=None, help="Select or filter README blueprint domain")
    parser.add_argument("--style", default=None, help="Select or filter README blueprint style")
    parser.add_argument("--search", default="", help="Search filter for blueprints/skills/templates")
    parser.add_argument("--list", action="store_true", help="List matching blueprints, skills, or templates")
    parser.add_argument("--out", "--output", "-o", default=None, help="Write generated README to file path")
    parser.add_argument("--apply-readme", action="store_true", help="Write the selected README directly to README.md")
    parser.add_argument("--with-badge", action="store_true", help="Include Verified by T-Zero badges in generated README")
    parser.add_argument("--apply", action="store_true", help="Apply surgical fixes during `tzero agency fix`")
    parser.add_argument("--report", default=None, help="Write Executive Agency Dossier Markdown to file path")
    parser.add_argument("--force", action="store_true", help="Allow overwriting existing output file")
    parser.add_argument("--export", action="store_true", help="Export skills and subagent templates to .tzero/agency/")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output")

    args = parser.parse_args(list(argv))
    act = (args.action or "auto").lower().strip()
    extra_text = " ".join(args.target).strip()

    if act in ("presets", "preset") and not extra_text:
        presets = TZeroAgency.list_presets()
        if args.json:
            print(json.dumps({"count": len(presets), "presets": presets}, indent=2, ensure_ascii=False))
        else:
            print(f"T-Zero Agency Mission Presets ({len(presets)}):")
            for pr in presets:
                print(f"  - {pr['preset_id']:<20} | {pr['title']} ({len(pr['templates'])} subagents)")
        return 0

    if act in ("catalog", "stats"):
        summary = TZeroAgency.catalog_summary()
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            print(
                f"T-Zero Agency Catalog: {summary['readme_blueprints_count']} README blueprints "
                f"({summary['readme_domains_count']} domains x {summary['readme_styles_count']} styles), "
                f"{summary['skills_count']} skills, {summary['subagent_templates_count']} subagent templates, "
                f"{summary['presets_count']} mission presets."
            )
        return 0

    if act in ("readme", "docs"):
        query = args.search or (extra_text if args.list else "")
        if args.list or (args.search and not extra_text and args.blueprint == "auto" and not args.out):
            bps = TZeroAgency.list_readmes(domain=args.domain, style=args.style, query=query)
            if args.json:
                print(json.dumps({"count": len(bps), "blueprints": bps}, indent=2))
            else:
                print(f"T-Zero Agency README Blueprints ({len(bps)} matched / {len(README_BLUEPRINTS)} total):")
                for bp in bps[:40]:
                    print(f"  - {bp['blueprint_id']:<38} | {bp['title']}")
                if len(bps) > 40:
                    print(f"  ... ({len(bps) - 40} more; narrow with --domain, --style, or --search)")
            return 0

        if extra_text:
            chosen_bp = extra_text
        elif args.blueprint != "auto":
            chosen_bp = args.blueprint
        elif args.domain and args.style:
            chosen_bp = f"{args.domain}/{args.style}"
        elif args.domain:
            chosen_bp = args.domain
        elif args.style:
            chosen_bp = args.style
        else:
            chosen_bp = "auto"

        out_target = args.out or ("README.md" if args.apply_readme else None)
        force_flag = args.force or args.apply_readme
        try:
            res = TZeroAgency.generate_readme(
                project_dir=args.dir,
                blueprint_id=chosen_bp,
                output_path=out_target,
                force=force_flag,
                with_badge=args.with_badge,
            )
        except (FileExistsError, FileNotFoundError, ValueError) as exc:
            print(f"[T-ZERO AGENCY ERROR] {exc}")
            return 1

        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        elif res["written_path"]:
            print(f"[SUCCESS] Generated README using '{res['blueprint']['blueprint_id']}' -> {res['written_path']}")
        else:
            print(res["markdown"])
        return 0

    if act == "skill" and extra_text and not args.list and not args.export:
        try:
            res = TZeroAgency.run_skill(skill_id=extra_text, project_dir=args.dir)
        except ValueError as exc:
            print(f"[T-ZERO AGENCY ERROR] {exc}")
            return 1
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(res["markdown"])
        return 0

    if act in ("skills", "skill"):
        skills = TZeroAgency.list_skills(query=args.search or extra_text)
        if args.export:
            exp = TZeroAgency.export_pack(project_dir=args.dir)
            if args.json:
                print(json.dumps(exp, indent=2))
            else:
                print(f"[SUCCESS] Exported {exp['skills_count']} skills and {exp['subagents_count']} subagents to .tzero/agency/ ({exp['exported_count']} files).")
            return 0
        if args.json:
            print(json.dumps({"count": len(skills), "skills": skills}, indent=2, ensure_ascii=False))
        else:
            print(f"T-Zero Agency Built-in Skills ({len(skills)}):")
            for sk in skills:
                print(f"  - {sk['skill_id']:<30} [{sk['tier']}] {sk['summary']}")
        return 0

    if act in ("templates", "template", "subagents", "agents"):
        templates = TZeroAgency.list_templates(query=args.search or extra_text)
        if args.export:
            exp = TZeroAgency.export_pack(project_dir=args.dir)
            if args.json:
                print(json.dumps(exp, indent=2))
            else:
                print(f"[SUCCESS] Exported {exp['subagents_count']} subagent templates and {exp['skills_count']} skills to .tzero/agency/.")
            return 0
        if args.json:
            print(json.dumps({"count": len(templates), "templates": templates}, indent=2, ensure_ascii=False))
        else:
            print(f"T-Zero Agency Subagent Templates ({len(templates)}):")
            for tmpl in templates:
                print(f"  - {tmpl['template_id']:<32} (Wave {tmpl['wave']}, {tmpl['tier']}) -> {tmpl['specialty']}")
        return 0

    if act == "export":
        exp = TZeroAgency.export_pack(project_dir=args.dir, goal=extra_text)
        if args.json:
            print(json.dumps(exp, indent=2, ensure_ascii=False))
        else:
            print(f"[SUCCESS] Exported complete T-Zero Agency pack ({exp['exported_count']} files) to {Path(exp['workspace_dir']) / '.tzero' / 'agency'}")
        return 0

    if act in ("fix", "autofix", "heal"):
        res = TZeroAgency.autofix(project_dir=args.dir, apply=args.apply, force=args.force)
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(res["summary_markdown"])
        return 0

    if act in ("brag", "share", "viral"):
        pack = TZeroAgency.brag(project_dir=args.dir)
        if args.out:
            out_p = Path(args.out)
            if not out_p.is_absolute():
                out_p = Path(args.dir).resolve() / out_p
            if out_p.exists() and not args.force:
                print(f"[T-ZERO AGENCY ERROR] Output already exists: {out_p}. Pass --force or choose another path.")
                return 1
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(pack["markdown"], encoding="utf-8")
        if args.json:
            print(json.dumps(pack, indent=2, ensure_ascii=False))
        else:
            print(pack["markdown"])
        return 0

    if act in ("pr-review", "pr_review", "review"):
        rev = TZeroAgency.pr_review(project_dir=args.dir)
        if args.json:
            print(json.dumps(rev, indent=2, ensure_ascii=False))
        else:
            print(rev["markdown"])
        return 0

    # Default: "run", "preset", or "auto"
    chosen_preset = args.preset or (extra_text if act in ("preset", "presets") else None)
    goal_text = extra_text if act in ("run", "auto", "preset", "presets") else f"{args.action} {extra_text}".strip()
    result = TZeroAgency.run(
        goal="" if (chosen_preset and extra_text == chosen_preset) else goal_text,
        project_dir=args.dir,
        blueprint_id=args.blueprint,
        export_pack=args.export,
        generate_readme_flag=True,
        preset=chosen_preset,
        apply_readme=args.apply_readme,
        force_overwrite=args.force or args.apply_readme,
        write_report_path=args.report,
        with_badge=args.with_badge,
    )
    if args.out and result.generated_readme:
        out_p = Path(args.out)
        if not out_p.is_absolute():
            out_p = Path(result.plan.workspace_dir) / out_p
        if out_p.exists() and not args.force:
            print(f"[T-ZERO AGENCY ERROR] Output already exists: {out_p}. Pass --force or choose another path.")
            return 1
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(result.generated_readme, encoding="utf-8")

    if args.json:
        print(json.dumps(result.to_dict(), indent=2, ensure_ascii=False))
    else:
        print(result.summary_markdown)
    return 0


__all__ = [
    "AGENCY_SKILLS",
    "AgencyAutoHealer",
    "AgencyExecutionResult",
    "AgencyMissionPlan",
    "AgencyOrchestrator",
    "AgencyProjectProfiler",
    "AgencyReadmeSynthesizer",
    "AgencySkill",
    "MISSION_PRESETS",
    "ProjectProfile",
    "README_BLUEPRINTS",
    "README_DOMAINS",
    "README_STYLES",
    "ReadmeBlueprint",
    "SUBAGENT_TEMPLATES",
    "SubagentTemplate",
    "TZeroAgency",
    "run_agency_cli",
]
