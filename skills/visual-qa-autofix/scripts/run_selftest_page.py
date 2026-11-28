#!/usr/bin/env python3
"""
Selftest for page_parity.py (whole-page loop with memory):  python run_selftest_page.py

  P1 identical page                       -> every section PASS, page PASS, certificate written
  P2 one section removed, one restyled    -> MISSING_SECTION reported, restyled section FAIL
  P3 same broken page 3 runs, no fixes    -> section flagged STALLED
  P4 --fix, apply the verified patches    -> restyled section PASS, page still FAIL (missing section)
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIX = HERE.parent.parent / "flatsome-architect" / "selftest" / "convert"
PAGE = HERE / "page_parity.py"


def run(ref, dev, out, *extra):
    p = subprocess.run([sys.executable, str(PAGE), "--ref-url", ref.as_uri(), "--ref-root", "#main", "--dev-url", dev.as_uri(),
                        "--dev-root", "#main", "--out", str(out), "--sweep", "768", *extra],
                       capture_output=True, text=True, encoding="utf-8")
    return p.returncode, json.loads((out / "page-report.json").read_text(encoding="utf-8"))


def main():
    tmp = Path(tempfile.mkdtemp(prefix="vcs-page-"))
    for f in FIX.glob("*.png"):
        shutil.copy(f, tmp / f.name)
    src = (FIX / "ref-page.html").read_text(encoding="utf-8")
    (tmp / "ref.html").write_text(src, encoding="utf-8")
    (tmp / "same.html").write_text(src, encoding="utf-8")
    bad = re.sub(r'\s*<section class="faq">.*?</section>', "", src, flags=re.S)
    bad = bad.replace(".cards h2,.why h2,.faq h2{", ".why h2,.faq h2{").replace(
        "</style>", ".cards h2{text-align:center;font-size:32px;margin:0 0 36px;color:#c0392b}</style>")
    (tmp / "bad.html").write_text(bad, encoding="utf-8")
    checks = {}

    code, rep = run(tmp / "ref.html", tmp / "same.html", tmp / "P1")
    checks["P1_identical_page_pass"] = code == 0 and rep["status"] == "PASS" and len(rep["sections"]) == 5 \
        and (tmp / "P1" / "qa-pass-certificate.json").exists()

    for _ in range(3):
        code, rep = run(tmp / "ref.html", tmp / "bad.html", tmp / "P2")
    checks["P2_missing_section_reported"] = any(s["type"] == "MISSING_SECTION" for s in rep["structure"])
    restyled = [r for r in rep["sections"] if r["status"] != "PASS"]
    checks["P2_restyled_section_fails"] = len(restyled) == 1
    checks["P3_stalled_after_3_runs"] = bool(rep["stalled"]) and rep["stalled"] == [restyled[0]["key"]] if restyled else False
    checks["P2_page_not_certified"] = rep["status"] == "FAIL" and not (tmp / "P2" / "qa-pass-certificate.json").exists()

    code, rep = run(tmp / "ref.html", tmp / "bad.html", tmp / "P4", "--fix")
    patches = [tmp / "P4" / r["patch"] for r in rep["sections"] if r.get("patch")]
    css = "\n".join(p.read_text(encoding="utf-8") for p in patches)
    fixed = bad.replace("</head>", f"<style>\n{css}\n</style></head>")
    (tmp / "fixed.html").write_text(fixed, encoding="utf-8")
    code, rep = run(tmp / "ref.html", tmp / "fixed.html", tmp / "P4b")
    checks["P4_patch_applied_section_passes"] = bool(patches) and all(r["status"] == "PASS" for r in rep["sections"])
    checks["P4_page_still_fails_on_missing_section"] = rep["status"] == "FAIL" and bool(rep["structure"])

    ok = all(checks.values())
    print(json.dumps({"all_passed": ok, "checks": checks}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
