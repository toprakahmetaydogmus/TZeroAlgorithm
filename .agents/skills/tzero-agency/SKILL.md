---
name: tzero-agency
description: >-
  Run T-Zero Agency: 512 domain x style README blueprints, 28 built-in executable skills,
  20 specialized multi-agent subagent templates, and 6 mission presets. Activate when the user
  types "/tzero-agency", asks to generate a tailored README, assemble subagents, or
  export Agency skills.
---

# /tzero-agency — T-Zero Autonomous Multi-Agent & 512-README Studio

100% local, zero-API-key-required workspace profiler, README synthesizer, and multi-agent orchestrator with Workspace Readiness scoring (0-100).

## Quick Commands

```bash
# 1. Inspect project structure + Readiness score + recommended squad
tzero agency

# 2. Generate repo-grounded README from 512 blueprints (preview, write, or --apply-readme)
tzero agency readme --out README.md
tzero agency readme --list --domain mcp-server
tzero agency readme mcp-server/launch-viral --apply-readme

# 3. Run task-aware multi-agent squad or 1-click preset (EN & TR)
tzero agency run --preset full-audit
tzero agency run "Audit security, map API endpoints, and verify tests"

# 4. Run or export all 28 Agency Skills & 20 Subagent Templates
tzero agency presets
tzero agency skills
tzero agency skill zero-leak-security-gate
tzero agency templates
tzero agency export   # writes .tzero/agency/skills/*/SKILL.md and subagents/*/agent.json
```

## MCP Workflow

1. Call `execute_codebase_workflow(action="agency", target=".", query="<goal>")` or `orchestrate_agent_swarm(goal="<goal>", orchestration_mode="agency")`.
2. Call `execute_codebase_workflow(action="agency_readme", target=".", query="auto")` for instant tailored README output.
3. Read `tzero://agency/catalog` for the complete list of 28 skills, 20 subagent templates, and 6 presets.
