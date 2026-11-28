#!/usr/bin/env python3
from pathlib import Path
import json, re, sys

ROOT = Path(__file__).resolve().parent.parent
errors = []
warnings = []

# plugin.json
manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
allowed_manifest = {"$schema", "name", "description"}
extra = set(manifest) - allowed_manifest
if extra:
    errors.append(f"plugin.json unsupported fields: {sorted(extra)}")
if manifest.get("$schema") != "https://antigravity.google/schemas/v1/plugin.json":
    errors.append("plugin.json has wrong $schema")
if not re.fullmatch(r"[a-zA-Z0-9-_]+", manifest.get("name", "")):
    errors.append("plugin.json name is invalid")

# rules frontmatter
valid_triggers = {"always_on", "model_decision", "glob", "manual"}
for p in sorted((ROOT / "rules").glob("*.md")):
    text = p.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        errors.append(f"{p.name}: missing YAML frontmatter")
        continue
    fm = m.group(1)
    tm = re.search(r"^trigger:\s*(\S+)\s*$", fm, re.M)
    if not tm or tm.group(1) not in valid_triggers:
        errors.append(f"{p.name}: missing/invalid trigger")
    if tm and tm.group(1) == "model_decision":
        dm = re.search(r'^description:\s*["\']?(.+?)["\']?\s*$', fm, re.M)
        if not dm:
            errors.append(f"{p.name}: model_decision requires description")

# skills
for p in sorted((ROOT / "skills").glob("*/SKILL.md")):
    text = p.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        errors.append(f"{p.relative_to(ROOT)}: missing frontmatter")
        continue
    fm = m.group(1)
    if not re.search(r"^description:\s*.+$", fm, re.M):
        errors.append(f"{p.relative_to(ROOT)}: missing description")

# agents
supported_agent_keys = {
    "name","description","tools","mainAgent","subagent","model",
    "commandExecutionPolicy","mcpServers","skills","plugins","agents",
    "hidden","inheritMcp"
}
for p in sorted((ROOT / "agents").glob("*.md")):
    text = p.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        errors.append(f"{p.name}: missing agent frontmatter")
        continue
    fm = m.group(1)
    keys = []
    for line in fm.splitlines():
        if line and not line.startswith(" ") and ":" in line:
            keys.append(line.split(":",1)[0].strip())
    unsupported = set(keys) - supported_agent_keys
    if unsupported:
        errors.append(f"{p.name}: unsupported agent keys {sorted(unsupported)}")
    for req in ("name","description"):
        if req not in keys:
            errors.append(f"{p.name}: missing {req}")

# hooks JSON
hooks_path = ROOT / "hooks.json"
hooks = json.loads(hooks_path.read_text(encoding="utf-8"))
for name, definition in hooks.items():
    if not isinstance(definition, dict):
        errors.append(f"hook {name}: definition is not object")
        continue
    for event in definition:
        if event not in {"enabled","PreToolUse","PostToolUse","PreInvocation","PostInvocation","Stop"}:
            errors.append(f"hook {name}: unsupported event/key {event}")

result = {
    "status": "PASS" if not errors else "FAIL",
    "errors": errors,
    "warnings": warnings,
    "rules": len(list((ROOT/"rules").glob("*.md"))),
    "skills": len(list((ROOT/"skills").glob("*/SKILL.md"))),
    "agents": len(list((ROOT/"agents").glob("*.md"))),
    "hooks": len(hooks),
}
print(json.dumps(result, indent=2, ensure_ascii=False))
sys.exit(0 if not errors else 1)
