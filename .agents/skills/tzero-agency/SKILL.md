---
name: tzero-agency
description: >-
  Run T-Zero Agency: 448 domain x style README blueprints, 24 built-in skills, and
  16 task-and-structure-aware multi-agent subagent templates. Activate when the user
  types "/tzero-agency", asks to generate a tailored README, assemble subagents, or
  export Agency skills.
---

# /tzero-agency — T-Zero Autonomous Multi-Agent & 448-README Studio

100% local, zero-API-key-required workspace profiler, README synthesizer, and multi-agent orchestrator.

## Quick Commands

```bash
# 1. Inspect project structure + recommended squad + top README blueprints
tzero agency

# 2. Generate repo-grounded README from 448 blueprints (auto or explicit ID)
tzero agency readme --out README.md
tzero agency readme --list --domain mcp-server
tzero agency readme mcp-server/launch-viral --out README.md --force

# 3. Run task-aware multi-agent squad (supports English & Turkish prompts)
tzero agency run "Audit security, map API endpoints, and verify tests"

# 4. Browse or export all 24 Agency Skills & 16 Subagent Templates
tzero agency skills
tzero agency templates
tzero agency export   # writes .tzero/agency/skills/*/SKILL.md and subagents/*/agent.json
```

## MCP Workflow

1. Call `execute_codebase_workflow(action="agency", target=".", query="<goal>")` or `orchestrate_agent_swarm(goal="<goal>", orchestration_mode="agency")`.
2. Call `execute_codebase_workflow(action="agency_readme", target=".", query="auto")` for instant tailored README output.
3. Read `tzero://agency/catalog` for the complete list of 24 skills and 16 subagent templates.
