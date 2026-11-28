#!/usr/bin/env python3
"""
Selftest for the v11 parity engine + gatekeeper. Run after any change to section_parity.py:

    python run_selftest_v11.py

Scenarios (fixtures in ../selftest/v11):
  A  REF (custom markup) vs DEV-good (Flatsome markup, same pixels)  -> PASS, zero false positives
  B  REF vs DEV-bad (9 seeded defects + one 1px drift)              -> every defect detected
  C  structure repaired -> --fix -> verified patch saved -> final run -> gatekeeper PASS
  D  tampered evidence / hand-written report                        -> gatekeeper FAIL
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIX = HERE.parent / "selftest" / "v11"
ENGINE = HERE / "section_parity.py"
GATE = HERE / "gatekeeper.py"


def run(args):
    p = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout + p.stderr


def parity(ref, dev, out, *extra):
    return run([ENGINE, "--ref-url", ref.as_uri(), "--ref-selector", "#features", "--dev-url", dev.as_uri(),
                "--dev-selector", ".clone-features", "--out", out, *extra])


def load(out):
    return json.loads((Path(out) / "parity-report.json").read_text(encoding="utf-8"))


def main():
    tmp = Path(tempfile.mkdtemp(prefix="vcs11-"))
    for f in FIX.iterdir():
        shutil.copy(f, tmp / f.name)
    ref = tmp / "ref.html"
    checks = {}

    # A
    code, _ = parity(ref, tmp / "dev-good.html", tmp / "A")
    rep = load(tmp / "A")
    checks["A_identical_visual_passes"] = code == 0 and all(not v["issues"] for v in rep["viewports"])

    # B
    parity(ref, tmp / "dev-bad.html", tmp / "B")
    rep = load(tmp / "B")
    v = rep["viewports"][0]
    msgs = [(i["category"], i["property"], i["message"]) for i in v["issues"]]
    fixes = [(f["selector"], f["property"], f["value"]) for f in v["candidate_fixes"]]
    has = lambda cat, prop: any(c == cat and p == prop for c, p, _ in msgs)  # noqa: E731
    checks["B_D1_section_padding_top"] = any(p == "padding-top" and s == ".clone-features" and val == "80px" for s, p, val in fixes)
    checks["B_D2_heading_colour"] = has("typography", "color")
    checks["B_D3_font_weight"] = has("typography", "font-weight")
    checks["B_D4_missing_icon"] = any(c == "structure" and "MISSING" in m and "svg" in m for c, _, m in msgs)
    checks["B_D5_button_radius"] = has("paint", "border-radius")
    checks["B_D6_font_size"] = has("typography", "font-size")
    checks["B_D7_section_background"] = any(c == "paint" and "section background" in m for c, _, m in msgs)
    checks["B_D8_object_fit"] = has("paint", "object-fit")
    checks["B_D9_text_content"] = any(c == "structure" and "TEXT CONTENT" in m for c, _, m in msgs)
    checks["B_structure_first_manual_actions"] = any("ADD missing element" in m["action"] for m in v["manual_actions"])
    checks["B_status_fail"] = rep["status"] == "FAIL"
    checks["B_hover_state_detected"] = any(i["property"].startswith(":hover") for i in v["issues"])
    checks["B_hover_fix_proposed"] = any(f["selector"].endswith(":hover") for f in v["candidate_fixes"])

    # C — structure repaired by the "agent", CSS left to the engine
    html = (tmp / "dev-bad.html").read_text(encoding="utf-8").replace("3 giờ", "2 giờ").replace(
        '<div class="col feat"><div class="col-inner box">\n      <div class="icon-box-text"><h3>Uy tín</h3>',
        '<div class="col feat"><div class="col-inner box">\n      <div class="icon-box-img"><div class="icon"><svg viewBox="0 0 24 24">'
        '<path d="M12 2 L22 22 L2 22 Z" fill="#e63"/></svg></div></div>\n      <div class="icon-box-text"><h3>Uy tín</h3>')
    (tmp / "dev-stage2.html").write_text(html, encoding="utf-8")
    parity(ref, tmp / "dev-stage2.html", tmp / "C-fix", "--fix")
    rep = load(tmp / "C-fix")
    checks["C_patch_verified_zero_issues"] = all(v["verification"]["final_issues"] == 0 for v in rep["viewports"])
    css = (tmp / "C-fix" / "verified-patch.css").read_text(encoding="utf-8")
    (tmp / "dev-final.html").write_text(html.replace("</head>", f"<style>\n{css}\n</style></head>"), encoding="utf-8")
    code, _ = parity(ref, tmp / "dev-final.html", tmp / "final" / "features")
    checks["C_final_measurement_pass"] = code == 0
    code, out = run([GATE, "--reports", tmp / "final", "--out", tmp / "final"])
    checks["C_gatekeeper_pass"] = code == 0 and (tmp / "final" / "qa-pass-certificate.json").exists()
    checks["C_patch_contains_hover_rule"] = ":hover" in css

    # E — responsive sweep: a rule that only breaks at medium widths must be caught
    (tmp / "break.css").write_text("@media (max-width:1100px){.clone-features .text p{white-space:nowrap}}", encoding="utf-8")
    parity(ref, tmp / "dev-good.html", tmp / "E", "--apply-css", tmp / "break.css", "--sweep", "1024,768")
    rep = load(tmp / "E")
    rs = rep.get("responsive", {})
    checks["E_responsive_break_detected"] = rs.get("status") == "FAIL" and any(
        i["type"] in ("text_overlap", "outside_viewport", "page_overflow") for i in rs.get("high", []))
    code, _ = parity(ref, tmp / "dev-good.html", tmp / "E-good", "--sweep", "1024,768")
    checks["E_responsive_clean_page_passes"] = load(tmp / "E-good").get("responsive", {}).get("status") == "PASS"

    # F — rendering quality: fallback font, upscaled image, stretched image, contrast drop (parity, not a11y audit)
    def qrun(dev, out):
        run([ENGINE, "--ref-url", (tmp / "quality-ref.html").as_uri(), "--ref-selector", "#q", "--dev-url", dev.as_uri(),
             "--dev-selector", ".q", "--out", out, "--viewports", "1280x800", "--sweep", "", "--no-hover"])
        return load(out)["viewports"][0]
    v = qrun(tmp / "quality-dev.html", tmp / "F")
    qtypes = {i["property"] for i in v["issues"] if i["category"] == "quality"}
    checks["F_quality_regressions_detected"] = v["gates"]["quality"]["status"] == "FAIL" and         {"font_fallback", "image_low_res", "image_distorted", "contrast"} <= qtypes
    checks["F_quality_manual_actions"] = sum(1 for m in v["manual_actions"] if m["issue"].split("-")[-1].startswith("Q")) >= 4
    v = qrun(tmp / "quality-ref.html", tmp / "F-same")
    checks["F_quality_same_page_passes"] = v["gates"]["quality"]["status"] == "PASS"

    # G — volatile content (a date / counter / random item): FAIL without a mask, PASS with --mask on both sides
    vol = lambda h, txt: h.replace("Giao hàng trong 2 giờ tại nội thành.", f'<span class="live-value">{txt}</span>')  # noqa: E731
    (tmp / "ref-vol.html").write_text(vol(ref.read_text(encoding="utf-8"), "Cập nhật 08:15"), encoding="utf-8")
    (tmp / "dev-vol.html").write_text(vol((tmp / "dev-good.html").read_text(encoding="utf-8"), "Cập nhật 11:42"), encoding="utf-8")
    parity(tmp / "ref-vol.html", tmp / "dev-vol.html", tmp / "G", "--sweep", "", "--no-hover")
    checks["G_volatile_text_detected_without_mask"] = load(tmp / "G")["status"] == "FAIL"
    code, _ = parity(tmp / "ref-vol.html", tmp / "dev-vol.html", tmp / "G-mask", "--sweep", "", "--no-hover", "--mask", ".live-value")
    checks["G_masked_volatile_passes"] = load(tmp / "G-mask")["status"] == "PASS"

    # H — basic UI hygiene (no gutter, text jammed in its box, cut box, narrow justify, orphan): detected and
    #     fixed automatically; the same defect on REF is treated as intended
    def hrun(ref_name, out, *extra):
        run([ENGINE, "--ref-url", (tmp / ref_name).as_uri(), "--ref-selector", ".hy", "--dev-url",
             (tmp / "hygiene-dev.html").as_uri(), "--dev-selector", ".hy", "--out", out, "--viewports", "375x812",
             "--sweep", "", "--no-hover", *extra])
        return load(out)["viewports"][0]
    v = hrun("hygiene-ref.html", tmp / "H")
    checks["H_hygiene_defects_detected"] = {"edge", "tight", "box_edge", "justify", "orphan"} <= set(v["gates"]["ux_hygiene"]["types"])
    hrun("hygiene-ref.html", tmp / "H-fix", "--fix")
    patch = tmp / "H-fix" / "verified-patch.css"
    v = hrun("hygiene-ref.html", tmp / "H-after", "--apply-css", patch) if patch.exists() else {"gates": {"ux_hygiene": {"status": "FAIL"}}}
    checks["H_hygiene_fixed_by_verified_patch"] = v["gates"]["ux_hygiene"]["status"] == "PASS"
    hrun("hygiene-ref.html", tmp / "H-sweep", "--sweep", "600")
    rs = load(tmp / "H-sweep").get("responsive", {})
    checks["H_hygiene_in_responsive_sweep"] = rs.get("status") == "FAIL" and any(
        i["type"].startswith("hygiene_") and i["width"] == 600 for i in rs.get("high", []))
    v = hrun("hygiene-ref-same.html", tmp / "H-same")
    checks["H_same_defect_on_ref_is_intended"] = v["gates"]["ux_hygiene"]["status"] == "PASS"

    # I — content spilling out of a fixed-height banner into the next section (button drawn over its heading)
    def orun(out, *extra):
        run([ENGINE, "--ref-url", (tmp / "overlap-ref.html").as_uri(), "--ref-selector", ".hero-s", "--dev-url",
             (tmp / "overlap-dev.html").as_uri(), "--dev-selector", ".hero-s", "--out", out, "--viewports", "375x812",
             "--sweep", "", "--no-hover", *extra])
        return load(out)
    v = orun(tmp / "I")["viewports"][0]
    checks["I_spill_and_overlap_detected"] = {"spill", "overlap"} <= set(v["gates"]["ux_hygiene"]["types"])
    orun(tmp / "I-fix", "--fix")
    patch = tmp / "I-fix" / "verified-patch.css"
    rep = orun(tmp / "I-after", "--apply-css", patch) if patch.exists() else None
    checks["I_spill_fixed_by_verified_patch"] = bool(rep) and not rep["viewports"][0]["issues"] and all(
        g["status"] == "PASS" for k, g in rep["viewports"][0]["gates"].items() if k != "capture_integrity")

    # J — CSS cascade & specificity conflict detector (fixed-px !important overriding clamp(), escaped ::before content)
    (tmp / "cascade-bad.css").write_text(
        ".clone-features .feat h3 { font-size: clamp(16px, 2vw, 20px) !important; }\n"
        ".clone-features .row .feat .icon-box-text h3 { font-size: 28px !important; }\n"
        ".clone-features .feat h3::before { content: '\\\\e900'; }\n",
        encoding="utf-8",
    )
    parity(ref, tmp / "dev-good.html", tmp / "J", "--apply-css", tmp / "cascade-bad.css", "--viewports", "1024x768", "--sweep", "", "--no-hover")
    j_vp = load(tmp / "J")["viewports"][0]
    j_conflicts = {c["type"] for c in j_vp.get("cascade_conflicts", [])}
    checks["J_cascade_conflicts_detected"] = {"important_clobbers_responsive", "escaped_pseudo_content_leak"} <= j_conflicts
    tb = j_vp.get("ten_band_breakdown") or {}
    a11y = j_vp.get("a11y_summary") or {}
    checks["K_ten_band_and_a11y_snapshot"] = (
        len(tb.get("bands", [])) == 10
        and bool(tb.get("worst_band"))
        and (a11y.get("dev_count") or 0) > 0
        and (a11y.get("ref_count") or 0) > 0
    )

    # D — tamper
    shutil.copytree(tmp / "final" / "features", tmp / "tamper" / "features")
    j = tmp / "tamper" / "features" / "dev-1440.json"
    j.write_text(j.read_text(encoding="utf-8").replace('"h":', '"h": '), encoding="utf-8")
    code, _ = run([GATE, "--reports", tmp / "tamper", "--out", tmp / "tamper"])
    checks["D_tampered_evidence_rejected"] = code != 0
    (tmp / "forged" / "x").mkdir(parents=True)
    (tmp / "forged" / "x" / "parity-report.json").write_text('{"status":"PASS","viewports":[],"dev":{"url":"x","selector":"y"}}')
    code, _ = run([GATE, "--reports", tmp / "forged", "--out", tmp / "forged"])
    checks["D_handwritten_pass_rejected"] = code != 0

    ok = all(checks.values())
    result = {"all_passed": ok, "checks": checks, "verified_patch": css}
    (FIX / "SELFTEST_RESULT.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"all_passed": ok, "checks": checks}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
