# Install

Official Antigravity plugin locations:

## Global

```text
~/.gemini/config/plugins/visual-clone-suite/
```

## Workspace only

```text
<workspace>/.agents/plugins/visual-clone-suite/
```

## CLI

```bash
agy plugin install /path/to/visual-clone-suite
```

## QA engine dependencies (v11)

```powershell
python -m pip install playwright opencv-python numpy pillow
python -m playwright install chromium   # optional: system Chrome / Edge is used automatically
python "$env:USERPROFILE\.gemini\config\plugins\visual-clone-suite\skills\visual-qa-autofix\scripts\run_selftest_v11.py"
```

The selftest must print `"all_passed": true` before the plugin is trusted on a machine.

After installation, open **Customizations** and confirm the bundled skills/rules/hooks
are visible. Existing global Figma/Chrome DevTools MCP servers can remain enabled.

If you previously installed overlapping clone/QA skills globally, disable or remove them
to avoid conflicting instructions. Keep a single active master QA workflow.
