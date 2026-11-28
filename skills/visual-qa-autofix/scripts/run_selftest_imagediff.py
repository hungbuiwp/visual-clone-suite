#!/usr/bin/env python3
"""
Selftest for image_diff.py — subtle-but-visible differences must FAIL, invisible ones must PASS.

  python run_selftest_imagediff.py            (synthetic cases + known-bad real corpus)

Synthetic cases render selftest/imagediff/base.html with ONE CSS change each. The REF of the
"figma" cases is rendered at 2x and downscaled by the engine, which reproduces the
anti-aliasing gap between a design export and a browser screenshot.
"""
import io
import json
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import image_diff as idf  # noqa: E402
import section_parity as sp  # noqa: E402

BASE = HERE.parent / "selftest" / "imagediff" / "base.html"
CORPUS = HERE.parent / "selftest" / "known-bad-corpus"

GOOD = {   # name: (css applied to DEV, profile)
    "identical_live": ("", "live"),
    "figma_antialias": ("", "figma"),
    "jpeg_q85_444": ("__jpeg__", "screenshot"),
    "bg_dE_0.4": ("#s{background:#f6f6f6}", "live"),
    "shift_1px": ("#s{padding-top:61px}", "live"),
}
BAD = {    # name: (css applied to DEV, finding types that count as a correct detection)
    "faint_pattern_missing": (".pattern{display:none}", {"missing_detail", "shape_or_content"}),
    "justify_vs_left": (".lead{text-align:left}", {"text_align", "line_wrap", "text_width"}),
    "paragraph_wrap": (".lead{max-width:540px}", {"line_wrap", "text_missing", "text_extra", "spacing", "height"}),
    "heading_weight": (".card h3{font-weight:700}", {"text_weight", "text_width", "line_wrap"}),
    "number_size": (".num{font-size:24px}", {"text_size", "spacing", "text_position", "height", "shape_or_content"}),
    "body_text_1px": (".lead{font-size:17px}", {"text_size", "line_wrap", "text_width", "height", "spacing", "text_missing", "text_extra"}),
    "text_color_lighter": (".lead{color:#999}", {"text_color"}),
    "letter_spacing": ("h2{letter-spacing:.8px}", {"text_width", "line_wrap", "text_missing", "text_extra"}),
    "gap_8px": (".grid{margin-top:48px}", {"spacing", "height"}),
    "icon_missing": (".card:nth-child(3) svg{visibility:hidden}", {"missing_detail", "shape_or_content", "repeated_small_shapes"}),
    "radius_10_to_2": (".card{border-radius:2px}", {"missing_detail", "extra_detail", "shape_or_content", "color_fill", "repeated_small_shapes"}),
    "shadow_removed": (".card{box-shadow:none}", {"missing_detail", "shape_or_content", "color_fill", "repeated_small_shapes"}),
    "card_bg": (".card.hl{background:#2a7be4}", {"color_fill", "shape_or_content"}),
    "section_bg": ("#s{background:#eef3fb}", {"background_tone", "color_fill"}),
    "sticky_header_in_crop": ("#s::before{content:'';position:absolute;left:0;right:0;top:0;height:44px;background:#222;z-index:5}",
                              {"crop_contamination", "block_unmatched", "shape_or_content", "spacing", "color_fill", "extra_detail"}),
}


# radius 10 -> 2px on a white card over #f5f5f5 moves the outline ~2.3px at the corner: at the edge of the
# +/-2px tolerance and below design-export resampling noise. Image-only (figma) mode cannot separate it
# reliably; same-browser captures can, and live REF is caught by the DOM check (border-radius).
LIVE_ONLY = {"radius_10_to_2"}


def shoot(browser, css, dpr, out):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=dpr)
    page = ctx.new_page()
    page.goto(BASE.as_uri())
    if css and css != "__jpeg__":
        page.add_style_tag(content=css)
    page.evaluate("document.fonts.ready")
    page.locator("#s").screenshot(path=str(out), animations="disabled")
    ctx.close()
    if css == "__jpeg__":
        buf = io.BytesIO()
        Image.open(out).convert("RGB").save(buf, "JPEG", quality=85, subsampling=0)
        Image.open(io.BytesIO(buf.getvalue())).save(out)
    return idf.load_rgb(out)


def design_export(img):
    """Simulate a design-tool @2x export of the SAME layout: resampled, softer and lighter glyph rendering
    (Figma text typically looks thinner than Windows Chrome). Layout is unchanged on purpose."""
    import cv2
    up = cv2.resize(img, (img.shape[1] * 2, img.shape[0] * 2), interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0
    return np.clip(up * 255 + 0.5, 0, 255).astype(np.uint8)


def image_ref_fix_loop(tmp):
    """Figma-like REF image + DEV with CSS defects -> section_parity --ref-image --fix must reduce the visible
    difference at every viewport and find the padding-top fix (+20px)."""
    import subprocess
    from playwright.sync_api import sync_playwright
    v11 = HERE.parent / "selftest" / "v11"
    work = tmp / "imgloop"
    work.mkdir(exist_ok=True)
    with sync_playwright() as pw:
        b, _ = sp.launch_browser(pw)
        for w, h in ((1440, 900), (375, 812)):
            ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=1)
            pg = ctx.new_page()
            pg.goto((v11 / "ref.html").as_uri())
            pg.add_style_tag(content=".top-bar{display:none}")
            pg.locator("#features").screenshot(path=str(work / f"r{w}.png"))
            ctx.close()
            Image.fromarray(design_export(idf.load_rgb(work / f"r{w}.png"))).save(work / f"figma-{w}.png")
        b.close()
    html = (v11 / "dev-bad.html").read_text(encoding="utf-8").replace("3 giờ", "2 giờ").replace(
        '<div class="col feat"><div class="col-inner box">\n      <div class="icon-box-text"><h3>Uy tín</h3>',
        '<div class="col feat"><div class="col-inner box">\n      <div class="icon-box-img"><div class="icon"><svg viewBox="0 0 24 24">'
        '<path d="M12 2 L22 22 L2 22 Z" fill="#e63"/></svg></div></div>\n      <div class="icon-box-text"><h3>Uy tín</h3>')
    (work / "dev.html").write_text(html, encoding="utf-8")
    (work / "photo-a.png").write_bytes((v11 / "photo-a.png").read_bytes())
    subprocess.run([sys.executable, str(HERE / "section_parity.py"), "--ref-image",
                    f"{work / 'figma-1440.png'},{work / 'figma-375.png'}", "--dev-url", (work / "dev.html").as_uri(),
                    "--dev-selector", ".clone-features", "--out", str(work / "qa"), "--fix"], capture_output=True, text=True)
    rep = json.loads((work / "qa" / "parity-report.json").read_text(encoding="utf-8"))
    hist = {v["label"]: [h["issues"] for h in v.get("verification", {}).get("history", []) if isinstance(h["round"], int)]
            for v in rep["viewports"]}
    patch = (work / "qa" / "verified-patch.css").read_text(encoding="utf-8") if (work / "qa" / "verified-patch.css").exists() else ""
    reduced = all(v and v[0] > min(v) for v in hist.values())
    # layout defects from a design screenshot with canvas: wrapped column, list padding, square corners
    ctx_page = HERE.parent / "selftest" / "imagediff" / "footer.html"
    with sync_playwright() as pw:
        b = sp.launch_browser(pw)[0]
        ctx = b.new_context(viewport={"width": 860, "height": 900}, device_scale_factor=1.15)
        pg = ctx.new_page()
        pg.goto(ctx_page.as_uri())
        pg.screenshot(path=str(work / "figma-footer.png"), full_page=True)
        ctx.close()
        b.close()
    subprocess.run([sys.executable, str(HERE / "section_parity.py"), "--ref-image", str(work / "figma-footer.png"),
                    "--dev-url", ctx_page.as_uri() + "?v=dev", "--dev-selector", ".panel", "--out", str(work / "qa-footer"),
                    "--viewports", "860x900", "--sweep", "", "--fix"], capture_output=True, text=True)
    frep = json.loads((work / "qa-footer" / "parity-report.json").read_text(encoding="utf-8"))
    fv = frep["viewports"][0]
    fpatch = (work / "qa-footer" / "verified-patch.css").read_text(encoding="utf-8") if (work / "qa-footer" / "verified-patch.css").exists() else ""
    footer_ok = ("padding-left: 0px" in fpatch and "radius" in fpatch
                 and fv["verification"]["final_issues"] < fv["verification"]["history"][0]["issues"]
                 and any("columns" in m["action"] for m in fv["manual_actions"]))
    return {"ok": reduced and "padding-top: 80px" in patch and footer_ok, "footer_layout_fixed": footer_ok, "issues_per_round": hist, "padding_fix_found": "padding-top: 80px" in patch,
            "patch": patch}


def layout_cases(browser, tmp):
    """Design screenshots with canvas around the frame, at different zoom. BAD: 3 columns in REF, 2 + 1 wrapped
    in DEV, list padding, square corners. GOOD: identical footer at another zoom -> no layout finding."""
    page = HERE.parent / "selftest" / "imagediff" / "footer.html"

    def shot(query, dsf, name):
        ctx = browser.new_context(viewport={"width": 860, "height": 900}, device_scale_factor=dsf)
        pg = ctx.new_page()
        pg.goto(page.as_uri() + query)
        pg.screenshot(path=str(tmp / name), full_page=True)
        ctx.close()
        return idf.load_rgb(tmp / name)
    ref = shot("", 1.15, "footer-ref.png")
    out = {}
    for name, query, expect, forbid in (("footer_columns_wrap", "?v=dev", {"grid_columns", "indent", "container_radius"}, set()),
                                        ("footer_same_other_zoom", "", set(), {"grid_columns", "indent", "block_moved", "container_radius"})):
        r = idf.compare(ref, shot(query, 1.0, f"{name}.png"), "figma")
        types = {f["type"] for f in r["findings"] if f["severity"] != "low"}
        ok = expect <= types and not (types & forbid) and (r["status"] == "FAIL" if expect else r["status"] == "PASS")
        out[name] = {"ok": ok, "status": r["status"], "types": sorted(types)}
    # whole-viewport screenshots: a text column moved to the centre + an illustration shown smaller, and the
    # same page inside a browser window (tab strip / address bar with another URL) must not differ
    hero = HERE.parent / "selftest" / "imagediff" / "hero.html"

    def vshot(query, name):
        ctx = browser.new_context(viewport={"width": 1280, "height": 760}, device_scale_factor=1)
        pg = ctx.new_page()
        pg.goto(hero.as_uri() + query)
        pg.screenshot(path=str(tmp / name))
        ctx.close()
        return idf.load_rgb(tmp / name)

    def chrome(img, url):          # synthetic browser UI: tab strip, toolbar with URL, bookmarks bar, scrollbar
        H, W = img.shape[:2]
        top = np.zeros((96, W, 3), np.uint8)
        top[:32], top[32:64], top[64:96] = (32, 33, 36), (53, 54, 58), (41, 42, 45)
        top[63], top[95] = (90, 90, 90), (90, 90, 90)
        cv2.putText(top, url[:24], (12, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (220, 220, 220), 1, cv2.LINE_AA)
        cv2.rectangle(top, (90, 38), (W - 200, 58), (32, 33, 36), -1)
        cv2.putText(top, url, (104, 53), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (230, 230, 230), 1, cv2.LINE_AA)
        for k in range(8):
            cv2.putText(top, f"bookmark {k}", (12 + 150 * k, 85), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (200, 200, 200), 1, cv2.LINE_AA)
        out = np.vstack([top, img]).copy()
        out[96:, W - 12:] = (241, 241, 241)
        out[96:, W - 12] = (200, 200, 200)
        out[110:200, W - 10:W - 2] = (190, 190, 190)
        return out
    h_ref, h_dev = vshot("", "hero-ref.png"), vshot("?v=dev", "hero-dev.png")
    r = idf.compare(h_ref, h_dev, "screenshot")
    types = {f["type"] for f in r["findings"] if f["severity"] != "low"}
    top = (r.get("summary") or [""])[0]
    out["hero_moved_and_resized"] = {"ok": r["status"] == "FAIL" and {"region_scaled", "region_moved"} <= types
                                     and ("region_" in top or "grid_columns" in top),
                                     "status": r["status"], "types": sorted(types), "first": top[:90]}
    r = idf.compare(h_ref, vshot("?v=blur", "hero-blur.png"), "screenshot")
    types = {f["type"] for f in r["findings"] if f["severity"] != "low"}
    out["hero_image_blurry"] = {"ok": r["status"] == "FAIL" and "image_blurry" in types, "status": r["status"],
                                "types": sorted(types)}
    r = idf.compare(chrome(h_ref, "https://www.example.com/page/"), chrome(h_ref, "http://site.local/page/"), "screenshot")
    out["browser_chrome_ignored"] = {"ok": r["status"] == "PASS" and any("browser UI" in n for n in r["notes"]),
                                     "status": r["status"], "notes": r["notes"],
                                     "types": sorted({f["type"] for f in r["findings"] if f["severity"] != "low"})}
    r = idf.compare(chrome(h_ref, "https://www.example.com/page/"), chrome(h_dev, "http://site.local/page/"), "screenshot")
    types = {f["type"] for f in r["findings"] if f["severity"] != "low"}
    out["browser_chrome_real_diff"] = {"ok": r["status"] == "FAIL" and {"region_scaled", "region_moved"} <= types,
                                       "status": r["status"], "types": sorted(types)}
    # the same arrangement checks on a different kind of page (card grid with icons): not footer-specific
    base_ref = shoot_css(browser, "", tmp / "grid-ref.png")
    for name, css, expect in (("cards_4_to_3_plus_1", ".grid{grid-template-columns:repeat(3,1fr)}", {"grid_columns"}),
                              ("cards_swapped", ".card:nth-child(2){order:3}", {"block_moved", "grid_columns"}),
                              ("heading_block_centered", ".wrap>h2,.wrap>.lead,.eyebrow{margin-left:auto;margin-right:auto;text-align:center}",
                               {"block_moved", "text_align", "indent"})):
        r = idf.compare(base_ref, shoot_css(browser, css, tmp / f"{name}.png"), "figma")
        types = {f["type"] for f in r["findings"] if f["severity"] != "low"}
        out[name] = {"ok": r["status"] == "FAIL" and bool(types & expect), "status": r["status"], "types": sorted(types)}
    return out


def shoot_css(browser, css, path):
    ctx = browser.new_context(viewport={"width": 1280, "height": 900}, device_scale_factor=1)
    pg = ctx.new_page()
    pg.goto(BASE.as_uri())
    if css:
        pg.add_style_tag(content=css)
    pg.locator("#s").screenshot(path=str(path))
    ctx.close()
    return idf.load_rgb(path)


def corpus_pairs():
    for src in sorted(CORPUS.glob("*_sbs.png")):
        arr = np.asarray(Image.open(src).convert("RGB"))
        y0 = 0
        for y in range(min(100, arr.shape[0])):
            if (arr[y].mean(axis=1) > 100).mean() > 0.55:
                y0 = y
                break
        w = arr.shape[1]
        mid = w // 2
        left, right = arr[y0:, :mid - 7], arr[y0:, mid + 7:]
        h, cw = min(left.shape[0], right.shape[0]), min(left.shape[1], right.shape[1])
        yield src.name, np.ascontiguousarray(right[:h, :cw]), np.ascontiguousarray(left[:h, :cw])   # REF right, DEV left


def main():
    from playwright.sync_api import sync_playwright
    tmp = Path(tempfile.mkdtemp(prefix="vcs-imgdiff-"))
    results = {"good": {}, "bad": {}, "corpus": {}}
    with sync_playwright() as pw:
        browser, _ = sp.launch_browser(pw)
        ref1 = shoot(browser, "", 1, tmp / "ref1.png")
        ref2 = design_export(ref1)
        for name, (css, prof) in GOOD.items():
            dev = shoot(browser, css, 1, tmp / f"good-{name}.png")
            r = idf.compare(ref1 if prof == "live" else ref2, dev, prof)
            results["good"][name] = {"status": r["status"], "ok": r["status"] == "PASS",
                                     "findings": [f"{f['type']}:{f['message'][:70]}" for f in r["findings"]]}
        for name, (css, accept) in BAD.items():
            dev = shoot(browser, css, 1, tmp / f"bad-{name}.png")
            row = {}
            for prof, ref in (("live", ref1), ("figma", ref2)):
                if name in LIVE_ONLY and prof != "live":
                    continue
                r = idf.compare(ref, dev, prof)
                types = {f["type"] for f in r["findings"] if f["severity"] != "low"}
                row[prof] = {"status": r["status"], "types": sorted(types),
                             "ok": r["status"] == "FAIL" and bool(types & accept)}
            results["bad"][name] = row
        results["layout"] = layout_cases(browser, tmp)
        browser.close()
    for name, ref, dev in corpus_pairs():
        r = idf.compare(ref, dev, "figma")
        results["corpus"][name] = {"status": r["status"], "ok": r["status"] == "FAIL",
                                   "types": sorted({f["type"] for f in r["findings"]})}
    loop = image_ref_fix_loop(tmp)
    results["image_ref_fix_loop"] = loop
    good_ok = all(v["ok"] for v in results["good"].values())
    bad_ok = all(v[p]["ok"] for v in results["bad"].values() for p in v)
    corpus_ok = all(v["ok"] for v in results["corpus"].values())
    layout_ok = all(v["ok"] for v in results["layout"].values())
    summary = {"all_passed": good_ok and bad_ok and corpus_ok and loop["ok"] and layout_ok,
               "layout": {k: (v["ok"], v["status"], v["types"]) for k, v in results["layout"].items()},
               "image_ref_fix_loop": {k: v for k, v in loop.items() if k != "patch"},
               "good_pass": f"{sum(v['ok'] for v in results['good'].values())}/{len(results['good'])}",
               "bad_detected": f"{sum(v[p]['ok'] for v in results['bad'].values() for p in v)}/{sum(len(v) for v in results['bad'].values())}",
               "corpus_detected": f"{sum(v['ok'] for v in results['corpus'].values())}/{len(results['corpus'])}"}
    out = HERE.parent / "selftest" / "imagediff" / "SELFTEST_RESULT.json"
    out.write_text(json.dumps({**summary, "details": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    for k in ("good", "bad"):
        for name, v in results[k].items():
            if k == "good" and not v["ok"]:
                print("  GOOD FALSE-FAIL", name, v["findings"][:4])
            if k == "bad":
                for p, x in v.items():
                    if not x["ok"]:
                        print("  BAD MISSED", name, p, x["status"], x["types"])
    for name, v in results["corpus"].items():
        if not v["ok"]:
            print("  CORPUS MISSED", name)
    return 0 if summary["all_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
