# Architecture

```text
User task
  ↓
clone-orchestrator skill
  ↓
build using current project stack
  ↓
visual-qa-autofix skill
  ├─ deterministic scripts
  ├─ optional Figma MCP
  ├─ optional Chrome DevTools MCP
  ├─ qa-auditor subagent
  └─ repair-agent subagent
  ↓
FAIL → fix → re-QA loop
  ↓
PASS certificate
```

The plugin is intentionally modular:

- **skills** contain small workflows;
- **rules** contain only invariants and activate by model decision;
- **references** contain detailed on-demand knowledge;
- **scripts** contain deterministic measurement/gating;
- **agents** separate auditing from repair;
- **hooks** enforce completion only while an explicit clone session marker is active.
