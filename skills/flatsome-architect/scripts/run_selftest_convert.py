#!/usr/bin/env python3
"""Selftest for ref_to_flatsome.py + lint_ux_builder.py.   python run_selftest_convert.py"""
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIX = HERE.parent / "selftest" / "convert"
CONV = HERE / "ref_to_flatsome.py"
LINT = HERE / "lint_ux_builder.py"


def run(*args):
    p = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout


def main():
    tmp = Path(tempfile.mkdtemp(prefix="vcs-convert-"))
    checks = {}
    code, _ = run(CONV, "analyze", "--ref-url", (FIX / "ref-page.html").as_uri(), "--ref-selector", "#main",
                  "--split-sections", "--out", tmp / "page")
    bp = json.loads((tmp / "page" / "blueprint.json").read_text(encoding="utf-8"))
    c = bp["expected_counts"]
    ux = (tmp / "page" / "ux-builder.txt").read_text(encoding="utf-8")
    checks["one_section_per_band"] = c.get("section") == 5 and "[section" not in ux.split("[/section]")[0][10:]
    checks["hero_is_banner_with_text_box"] = c.get("banner") == 1 and c.get("text_box") == 1
    checks["cta_links_become_buttons"] = c.get("button") == 3 and "<a href=\"/dat-ve\"" not in ux
    checks["button_group_is_stack"] = c.get("stack") == 1
    checks["photo_cards_are_image_box"] = c.get("image_box") == 3
    checks["icon_cards_are_featured_box"] = c.get("featured_box") == 4 and 'pos="left"' in ux
    checks["2x2_grid_is_one_row"] = len(re.findall(r'\[col span="6" span__sm="6"\]', ux)) == 4
    checks["media_text_split_is_row_not_image_box"] = '[col span="6"]\n      [ux_image' in ux
    checks["faq_is_accordion"] = c.get("accordion_item") == 3 and "[accordion-item" in ux
    checks["social_is_follow"] = c.get("follow") == 1
    checks["no_raw_div"] = "<div" not in ux
    code, out = run(LINT, "--file", tmp / "page" / "ux-builder.txt", "--blueprint", tmp / "page" / "blueprint.json")
    checks["generated_content_lints_clean"] = code == 0 and json.loads(out)["warnings"] == 0
    code, out = run(LINT, "--file", FIX / "agent-bad.txt")
    codes = {i["code"] for i in json.loads(out)["issues"]}
    for k in ("RAW_DIV", "RAW_IMG", "LINK_AS_BUTTON", "NESTED_SECTION", "ROW_NESTING_NAME", "UX_HTML_WITHOUT_EXCEPTION",
              "HAND_BUILT_CARDS"):
        checks[f"lint_catches_{k}"] = k in codes
    ex = HERE.parent / "references" / "blueprint-screenshot-example.json"
    run(CONV, "emit", "--blueprint", ex, "--out", tmp / "shot.txt")
    code, _ = run(LINT, "--file", tmp / "shot.txt", "--blueprint", ex)
    checks["screenshot_blueprint_emits_clean"] = code == 0
    broken = (tmp / "shot.txt").read_text(encoding="utf-8").replace("[featured_box", "[ux_image").replace("[/featured_box]", "")
    (tmp / "shot-broken.txt").write_text(broken, encoding="utf-8")
    code, out = run(LINT, "--file", tmp / "shot-broken.txt", "--blueprint", ex)
    checks["blueprint_mismatch_detected"] = code != 0 and "BLUEPRINT_MISMATCH" in out
    ok = all(checks.values())
    (FIX / "SELFTEST_RESULT.json").write_text(json.dumps({"all_passed": ok, "checks": checks}, indent=2),
                                              encoding="utf-8")
    print(json.dumps({"all_passed": ok, "checks": checks}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
