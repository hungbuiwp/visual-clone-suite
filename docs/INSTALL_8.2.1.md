# Install / Upgrade Visual Clone Suite 8.2.1

## Global Antigravity IDE plugin

Replace the existing folder:

```text
C:\Users\<USER>\.gemini\config\plugins\visual-clone-suite
```

with the `visual-clone-suite` folder contained in this ZIP.

Expected root:

```text
visual-clone-suite/
├── plugin.json
├── hooks.json
├── VERSION
├── skills/
├── agents/
├── rules/
└── scripts/
```

Do not create a double nested folder such as:

```text
visual-clone-suite/visual-clone-suite/plugin.json
```

After replacement, restart/reload Antigravity.

## Important UI note

Do not use the "Build With Google Plugins" gallery as the test for a custom/local plugin.
That surface lists curated Google plugins. A local plugin can be loaded without receiving
a gallery card.

## Verification

Confirm that Antigravity discovers:

- `clone-orchestrator`
- `flatsome-ux-builder`
- `qa-case-updater`
- `visual-qa-autofix`
- `visual-qa-auditor`
- `visual-clone-repairer`
- the plugin hooks and rules

If the Antigravity CLI is installed on the same surface, `agy plugin list` is a useful
independent check of loaded plugin components.
