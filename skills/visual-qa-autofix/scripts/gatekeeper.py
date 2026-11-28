#!/usr/bin/env python3
"""
Deterministic gatekeeper — Visual Clone Suite v11.

PASS can no longer be self-declared. The gatekeeper accepts ONLY reports written by
section_parity.py and re-derives every gate from the saved raw evidence (REF/DEV
snapshots + screenshots, SHA-256 locked). Any edited, missing or hand-written file,
any preview measurement (injected CSS), or any missing breakpoint => FAIL.

Usage:
  python gatekeeper.py --reports .visual-clone/qa/hero .visual-clone/qa/features --out .visual-clone/qa
  python gatekeeper.py --reports .visual-clone/qa            (every sub-folder holding parity-report.json)

Options:
  --require-buckets desktop,mobile   breakpoints every section must have (default desktop,mobile)
"""
import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import section_parity as sp  # noqa: E402


def find_reports(paths):
    out = []
    for p in paths:
        p = Path(p)
        if (p / "parity-report.json").exists():
            out.append(p)
        elif p.is_dir():
            out.extend(sorted(x.parent for x in p.rglob("parity-report.json")))
    return sorted(set(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--reports", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--require-buckets", default="desktop,mobile")
    a = ap.parse_args()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    need = [b.strip() for b in a.require_buckets.split(",") if b.strip()]
    sections, failures = [], []
    dirs = find_reports(a.reports)
    if not dirs:
        failures.append("no parity-report.json found - run section_parity.py first")
    for d in dirs:
        try:
            rep, results, problems = sp.reevaluate(d)
        except Exception as e:  # noqa: BLE001
            failures.append(f"{d}: cannot re-evaluate evidence ({e})")
            continue
        name = f"{rep['dev']['url']} :: {rep['dev']['selector']}"
        if rep.get("status") == "BLOCKED":
            problems.append(f"BLOCKED: {rep.get('blocked_reason')}")
        if not rep.get("final_measurement", False):
            problems.append("preview measurement (--apply-css) cannot certify; save the CSS and rerun")
        buckets = {r["bucket"] for r in results}
        for b in need:
            if b not in buckets:
                problems.append(f"missing required breakpoint: {b}")
        for r in results:
            if r["injected_css"]:
                problems.append(f"{r['label']}: DEV captured with injected CSS")
            if r["status"] != "PASS":
                problems.append(f"{r['label']}: FAIL gates {r['failed_gates']}")
        note = "raster-only reference (Figma/PNG): structural gates not available" if rep.get("mode") == "image" else ""
        sections.append({"section": name, "dir": str(d), "status": "PASS" if not problems else "FAIL",
                         "viewports": results, "problems": problems, "note": note})
        failures.extend(f"{name}: {p}" for p in problems)

    status = "PASS" if not failures else "FAIL"
    cert = {"status": status, "producer": "visual-clone-suite/gatekeeper@11.0",
            "issued_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "all_required_gates_present": status == "PASS",
            "all_required_gates_pass": status == "PASS",
            "required_buckets": need, "sections": sections, "failures": failures}
    pass_p, fail_p = out / "qa-pass-certificate.json", out / "qa-fail-certificate.json"
    if status == "PASS":
        pass_p.write_text(json.dumps(cert, indent=2, ensure_ascii=False), encoding="utf-8")
        if fail_p.exists():
            fail_p.unlink()
    else:
        fail_p.write_text(json.dumps(cert, indent=2, ensure_ascii=False), encoding="utf-8")
        if pass_p.exists():
            pass_p.unlink()
    print(json.dumps({"status": status, "sections": len(sections), "failures": failures[:30]}, indent=2, ensure_ascii=False))
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
