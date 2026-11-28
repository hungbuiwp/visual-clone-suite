# Antigravity Compliance Audit — Visual Clone Suite 8.2.1

Validated against the current official Antigravity plugin, skills, rules, subagents and hooks documentation.

## Manifest

`plugin.json` intentionally contains only:

- `$schema`
- `name`
- `description`

The official schema has `additionalProperties: false`, so `version`, `displayName`, `author`,
`keywords`, and similar metadata are deliberately **not** placed in the manifest.

Version tracking remains in the plugin's standalone `VERSION` file.

## Skills

Each `skills/<name>/SKILL.md` has YAML frontmatter with:

- optional `name`
- required `description`

Detailed references stay under each skill and are loaded progressively.

## Rules

Every immediate Markdown child of `rules/` has valid YAML frontmatter:

```yaml
---
trigger: model_decision
description: "..."
---
```

This prevents silent rule discard.

## Agents

Agent files use currently documented fields:

- `name`
- `description`
- `tools`
- `mainAgent`
- `subagent`
- `model`
- `commandExecutionPolicy`
- `skills`

## Hooks

`hooks.json` uses plugin-level hook definitions with documented `PreInvocation` and `Stop`
handler shapes.

- PreInvocation returns `injectSteps`.
- Stop returns `decision: "continue"` only when it must re-enter the execution loop.
- Any other Stop decision allows termination.

## Custom plugin visibility

A manually installed local plugin may be loaded without appearing as a card in
"Build With Google Plugins". That gallery is for curated Google plugins.

Verify loading with Antigravity's plugin/customization inspection surfaces (for example
the CLI plugin list when available) and by confirming its skills/agents/hooks are discovered.

## Global install path

For the IDE customization location used by this package:

```text
C:\Users\<USER>\.gemini\config\plugins\visual-clone-suite\
```

The `plugin.json` file must be directly inside that folder.
