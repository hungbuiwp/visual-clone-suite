#!/usr/bin/env python3
import argparse, json, re
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--file", required=True)
ap.add_argument("--scope", required=True, help="Required selector prefix, e.g. .clone-home-v90")
ap.add_argument("--json-out")
a = ap.parse_args()

css = Path(a.file).read_text(encoding="utf-8", errors="ignore")
# Strip comments and at-rule bodies are inspected selector-by-selector.
clean = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
issues = []

if re.search(r"\*\s*\{[^}]*font-family\s*:[^}]*!important", clean, re.I | re.S):
    issues.append({
        "severity": "ERROR",
        "code": "UNIVERSAL_FONT_IMPORTANT",
        "message": "Universal font-family !important can break Flatsome fl-icons."
    })

# Simple selector extraction; ignore @keyframes percentage selectors.
for m in re.finditer(r"([^{}]+)\{", clean):
    raw = m.group(1).strip()
    if raw.startswith("@"):
        continue
    if re.fullmatch(r"(from|to|\d+%)", raw):
        continue
    selectors = [s.strip() for s in raw.split(",")]
    for sel in selectors:
        if not sel:
            continue
        if a.scope not in sel:
            issues.append({
                "severity": "WARN",
                "code": "UNSCOPED_SELECTOR",
                "selector": sel,
                "message": f"Selector does not include required scope {a.scope}"
            })

result = {
    "status": "PASS" if not any(x["severity"] == "ERROR" for x in issues) else "FAIL",
    "issues": issues
}
print(json.dumps(result, indent=2, ensure_ascii=False))
if a.json_out:
    Path(a.json_out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
raise SystemExit(0 if result["status"] == "PASS" else 1)
