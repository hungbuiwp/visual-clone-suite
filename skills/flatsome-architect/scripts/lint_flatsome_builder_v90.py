#!/usr/bin/env python3
import argparse, json, re
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--file", required=True, help="UX Builder shortcode/content file")
ap.add_argument("--json-out")
a = ap.parse_args()

text = Path(a.file).read_text(encoding="utf-8", errors="ignore")
issues = []

for m in re.finditer(r"<\s*div\b", text, re.I):
    issues.append({
        "severity": "ERROR",
        "code": "RAW_DIV_IN_BUILDER_CONTENT",
        "offset": m.start(),
        "message": "Developer-authored raw <div> found. Prefer native Flatsome elements or document an exception."
    })

if re.search(r"\[\s*accordion_item\b", text, re.I):
    issues.append({
        "severity": "ERROR",
        "code": "INVALID_ACCORDION_ITEM_TAG",
        "message": "Use [accordion-item], not [accordion_item], for verified Flatsome 3.20.9 runtime."
    })

for m in re.finditer(r"\[\s*blog_posts\b([^\]]*)\]", text, re.I):
    attrs = m.group(1)
    pm = re.search(r'\bposts\s*=\s*["\']([^"\']+)["\']', attrs, re.I)
    if pm and not re.fullmatch(r"\d+", pm.group(1).strip()):
        issues.append({
            "severity": "ERROR",
            "code": "BLOG_POSTS_POSTS_IS_COUNT",
            "value": pm.group(1),
            "message": "In verified 3.20.9 runtime, blog_posts posts= is a count, not a CPT slug."
        })

if re.search(r"<\s*(input|select|textarea|button)\b", text, re.I):
    issues.append({
        "severity": "WARN",
        "code": "RAW_FORM_CONTROL_IN_PAGE_CONTENT",
        "message": "Prefer form-plugin shortcode/native component over raw form controls in Builder content."
    })

result = {
    "status": "PASS" if not any(x["severity"] == "ERROR" for x in issues) else "FAIL",
    "issues": issues
}
print(json.dumps(result, indent=2, ensure_ascii=False))
if a.json_out:
    Path(a.json_out).write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
raise SystemExit(0 if result["status"] == "PASS" else 1)
