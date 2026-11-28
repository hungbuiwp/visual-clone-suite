#!/usr/bin/env python3
"""
Mutation sweep for the image engine: how many VISIBLE differences does image_diff catch?

Every mutation is one CSS change a person notices when the two screenshots are side by side (size,
weight, colour, spacing, radius, shadow, image, alignment, content...). Each is applied to neutral fixture
pages and captured under two conditions:

  live   same browser, PNG, 1x                       (profile live)
  shot   both sides at 125% display scale, REF JPEG q88 / DEV JPEG q72 (profile screenshot) - what users send

A mutation is DETECTED when the comparison FAILs with at least one medium/high finding. Identity runs
(no mutation) must PASS under both conditions. Output: selftest/imagediff/MUTATION_RESULT.json + a table.

    python run_mutation_sweep.py            # all
    python run_mutation_sweep.py --only hero
"""
import argparse
import cv2
import numpy as np
import io
import json
import sys
import tempfile
from pathlib import Path

from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import image_diff as idf  # noqa: E402
import section_parity as sp  # noqa: E402

FIX = HERE.parent / "selftest" / "imagediff"
PAGES = {
    "cards": (FIX / "base.html", "#s", 1280),
    "hero": (FIX / "hero.html", "body", 1280),
    "footer": (FIX / "footer.html", ".panel", 860),
}

# name: (page, css). Every one is plainly visible side by side.
MUTATIONS = {
    # typography
    "h2_size_+3": ("cards", "h2{font-size:37px}"),
    "h2_size_-3": ("cards", "h2{font-size:31px}"),
    "card_title_bold": ("cards", ".card h3{font-weight:700}"),
    "lead_colour_darker": ("cards", ".lead{color:#222}"),
    "h2_colour_blue": ("cards", "h2{color:#1565d8}"),
    "h2_uppercase": ("cards", "h2{text-transform:uppercase}"),
    "h2_italic": ("cards", "h2{font-style:italic}"),
    "h2_serif": ("cards", "h2{font-family:Georgia,serif}"),
    "h2_line_height": ("cards", "h2{line-height:1.6}"),
    "card_text_spacing": ("cards", ".card p{letter-spacing:1px}"),
    "h2_centered": ("cards", "h2,.lead,.eyebrow{text-align:center;margin-left:auto;margin-right:auto}"),
    "link_underline": ("cards", ".card h3{text-decoration:underline}"),
    "eyebrow_hidden": ("cards", ".eyebrow{visibility:hidden}"),
    "word_changed": ("cards", ".card:nth-child(2) h3::after{content:' mới'}"),
    # spacing / size
    "section_padding_+20": ("cards", "#s{padding-top:80px}"),
    "grid_gap_40": ("cards", ".grid{gap:40px}"),
    "card_padding_+10": ("cards", ".card{padding:32px}"),
    "card_min_height": ("cards", ".card{min-height:300px}"),
    "container_narrow": ("cards", ".wrap{max-width:980px}"),
    "icon_bigger": ("cards", ".card svg{width:64px;height:64px}"),
    "heading_margin": ("cards", "h2{margin-bottom:34px}"),
    # paint
    "card_radius_0": ("cards", ".card{border-radius:0}"),
    "card_radius_24": ("cards", ".card{border-radius:24px}"),
    "card_border": ("cards", ".card{border:1px solid #d0d7e2}"),
    "shadow_stronger": ("cards", ".card{box-shadow:0 12px 30px rgba(20,40,80,.3)}"),
    "shadow_none": ("cards", ".card{box-shadow:none}"),
    "hl_card_colour": ("cards", ".card.hl{background:#0f9d76}"),
    "icon_colour": ("cards", ".card svg *{stroke:#e04a2a}"),
    "section_bg_white": ("cards", "#s{background:#fff}"),
    "pattern_missing": ("cards", ".pattern{display:none}"),
    "card_opacity": ("cards", ".card{opacity:.75}"),
    # layout
    "cards_3_cols": ("cards", ".grid{grid-template-columns:repeat(3,1fr)}"),
    "cards_order": ("cards", ".card:nth-child(1){order:2}"),
    "card_missing": ("cards", ".card:nth-child(4){display:none}"),
    # hero page (image + form)
    "hero_img_80pct": ("hero", ".media svg{max-width:416px}"),
    "hero_img_flipped": ("hero", ".media svg{transform:scaleX(-1)}"),
    "hero_img_left": ("hero", ".wrap{flex-direction:row-reverse}"),
    "hero_btn_wide": ("hero", ".btn{display:block;text-align:center}"),
    "hero_btn_colour": ("hero", ".btn{background:#1565d8}"),
    "hero_btn_radius": ("hero", ".btn{border-radius:4px}"),
    "hero_input_square": ("hero", "input{border-radius:4px}"),
    "hero_input_taller": ("hero", "input{padding:16px 14px}"),
    "hero_h1_smaller": ("hero", "h1{font-size:36px}"),
    "hero_bg_flat": ("hero", ".hero{background:#eaf6ff}"),
    "hero_logo_bigger": ("hero", ".top b{font-size:34px}"),
    "hero_nav_gap": ("hero", ".top{gap:14px}"),
    "hero_header_taller": ("hero", ".top{height:84px}"),
    # footer page
    "footer_radius_0": ("footer", ".panel{border-radius:0}"),
    "footer_item_colour": ("footer", ".col li{color:#e04a2a}"),
    # small, local changes (the hard ones on real pages)
    "one_card_title_colour": ("cards", ".card:nth-child(3) h3{color:#1565d8}"),
    "one_icon_smaller": ("cards", ".card:nth-child(2) svg{width:40px;height:40px}"),
    "one_num_not_bold": ("cards", ".card:nth-child(1) .num{font-weight:400}"),
    "card_text_-1px": ("cards", ".card p{font-size:13px}"),
    "eyebrow_colour": ("cards", ".eyebrow{color:#1565d8}"),
    "eyebrow_tracking": ("cards", ".eyebrow{letter-spacing:3px}"),
    "hl_title_yellow": ("cards", ".card.hl h3{color:#ffd166}"),
    "one_title_uppercase": ("cards", ".card:nth-child(4) h3{text-transform:uppercase}"),
    "shadow_softer": ("cards", ".card{box-shadow:0 2px 6px rgba(20,40,80,.12)}"),
    "crumb_colour": ("hero", ".crumb{color:#e04a2a}"),
    "btn_text_bigger": ("hero", ".btn{font-size:14px}"),
    "btn_padding_wider": ("hero", ".btn{padding:10px 34px}"),
    "input_border_blue": ("hero", "input{border-color:#1565d8}"),
    "placeholder_colour": ("hero", "input::placeholder{color:#e04a2a}"),
    "lead_not_bold": ("hero", ".lead{font-weight:400}"),
    "illustration_colour": ("hero", ".media svg circle:first-of-type{fill:#06d6a0}"),
    "nav_one_colour": ("hero", ".top a:nth-child(3){color:#e04a2a}"),
    "nav_bold": ("hero", ".top a{font-weight:700}"),
    "footer_heading_smaller": ("footer", ".col h4{font-size:22px}"),
    "footer_items_tighter": ("footer", ".col li{margin-bottom:14px}"),
    "footer_copy_left": ("footer", ".copy{text-align:left}"),
    "tagline_missing": ("footer", ".logo small{display:none}"),
    "footer_list_bullets": ("footer", "ul{list-style:disc !important;padding-left:20px !important}"),
}


# page-wide changes hide nothing and are not "one more defect" in a combo
GLOBAL = {"section_bg_white", "pattern_missing", "container_narrow", "hero_bg_flat", "section_padding_+20"}


def shoot(browser, page, css, cond, out, q=72):
    path, sel, width = PAGES[page]
    dpr = 1.25 if cond == "shot" else 1
    ctx = browser.new_context(viewport={"width": width, "height": 900}, device_scale_factor=dpr)
    pg = ctx.new_page()
    pg.goto(path.as_uri())
    if css:
        pg.add_style_tag(content=css)
    pg.evaluate("document.fonts.ready")
    pg.locator(sel).first.screenshot(path=str(out), animations="disabled")
    ctx.close()
    if cond == "shot":
        buf = io.BytesIO()
        Image.open(out).convert("RGB").save(buf, "JPEG", quality=q)   # REF and DEV are encoded differently
        Image.open(io.BytesIO(buf.getvalue())).save(out)
    return idf.load_rgb(out)


def truth(ref, dev):
    """Ground truth from the identical-browser pair: where pixels really changed (dilated)."""
    if ref.shape != dev.shape:
        h, w = max(ref.shape[0], dev.shape[0]), max(ref.shape[1], dev.shape[1])
        pad = lambda a: np.pad(a, ((0, h - a.shape[0]), (0, w - a.shape[1]), (0, 0)), constant_values=255)  # noqa: E731
        ref, dev = pad(ref), pad(dev)
    m = (np.abs(ref.astype(int) - dev.astype(int)).sum(axis=2) > 12).astype(np.uint8)
    return cv2.dilate(m, np.ones((13, 13), np.uint8)) > 0


def hits(findings, gt, k=1.0):
    H, W = gt.shape
    for f in findings:
        if f["severity"] == "low":
            continue
        x, y, w, h = [int(round(v / k)) for v in f["box"]]
        x0, y0, x1, y1 = max(0, x), max(0, y), min(W, x + max(w, 2)), min(H, y + max(h, 2))
        if x1 > x0 and y1 > y0 and gt[y0:y1, x0:x1].any():
            return True
    return False


def main(argv=None):
    from playwright.sync_api import sync_playwright
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="page name or mutation substring")
    ap.add_argument("--combos", type=int, default=4, help="multi-defect DEV pages per fixture (6 defects each, like a real clone)")
    ap.add_argument("--singles", action="store_true", help="only the single-mutation sweep")
    a = ap.parse_args(argv)
    tmp = Path(tempfile.mkdtemp(prefix="vcs-mut-"))
    rows, ident = {}, {}
    with sync_playwright() as pw:
        browser, _ = sp.launch_browser(pw)
        refs = {}
        for page in PAGES:
            for cond in ("live", "shot"):
                refs[(page, cond)] = shoot(browser, page, "", cond, tmp / f"ref-{page}-{cond}.png", q=88)
                dev = shoot(browser, page, "", cond, tmp / f"id-{page}-{cond}.png")
                r = idf.compare(refs[(page, cond)], dev, "live" if cond == "live" else "screenshot")
                ident[f"{page}/{cond}"] = {"status": r["status"], "ok": r["status"] == "PASS",
                                           "findings": [f"{f['type']}:{f['severity']}" for f in r["findings"]][:6]}
        for name, (page, css) in MUTATIONS.items():
            if a.only and a.only not in name and a.only != page:
                continue
            row, gt = {}, None
            for cond in ("live", "shot"):
                dev = shoot(browser, page, css, cond, tmp / f"m-{name}-{cond}.png")
                if cond == "live":
                    gt = truth(refs[(page, cond)], dev)
                    if not gt.any():
                        row = {"noop": True}
                        break
                r = idf.compare(refs[(page, cond)], dev, "live" if cond == "live" else "screenshot")
                types = sorted({f["type"] for f in r["findings"] if f["severity"] != "low"})
                where = hits(r["findings"], gt, 1.0 if cond == "live" else 1.25)
                row[cond] = {"detected": r["status"] == "FAIL" and bool(types) and where, "fail": r["status"] == "FAIL",
                             "located": where, "types": types}
            rows[name] = row
        # a real clone has MANY differences at once: each one must still be reported (medium/high, right place)
        import random
        rnd = random.Random(7)
        combo_rows = []
        for page in ([] if a.singles else PAGES):
            names = [n for n, (pg_, _) in MUTATIONS.items() if pg_ == page and not rows.get(n, {}).get("noop")
                     and n not in GLOBAL]
            for c in range(a.combos if len(names) >= 6 else 0):
                pick = rnd.sample(names, 6)
                css_all = " ".join(MUTATIONS[n][1] for n in pick)
                live_all = shoot(browser, page, css_all, "live", tmp / f"c{c}-{page}-live.png")
                shot_all = shoot(browser, page, css_all, "shot", tmp / f"c{c}-{page}-shot.png")
                r_live = idf.compare(refs[(page, "live")], live_all, "live")
                r_shot = idf.compare(refs[(page, "shot")], shot_all, "screenshot")
                for n in pick:
                    rest = " ".join(MUTATIONS[m][1] for m in pick if m != n)
                    gt = truth(shoot(browser, page, rest, "live", tmp / f"c{c}-{page}-wo-{n}.png"), live_all)
                    if not gt.any():
                        continue
                    combo_rows.append({"page": page, "combo": c, "mutation": n,
                                       "live": hits(r_live["findings"], gt, 1.0), "shot": hits(r_shot["findings"], gt, 1.25)})
        browser.close()
    noop = sorted(k for k, v in rows.items() if v.get("noop"))
    rows = {k: v for k, v in rows.items() if not v.get("noop")}
    det = {c: sum(v[c]["detected"] for v in rows.values()) for c in ("live", "shot")}
    summary = {"identity_pass": f"{sum(v['ok'] for v in ident.values())}/{len(ident)}",
               "detected_live": f"{det['live']}/{len(rows)}", "detected_shot": f"{det['shot']}/{len(rows)}",
               "noop_mutations": noop,
               "missed": {k: {c: ("wrong place" if v[c]["fail"] else "PASS") for c in ("live", "shot") if not v[c]["detected"]}
                          for k, v in rows.items()
                          if not (v["live"]["detected"] and v["shot"]["detected"])},
               "identity_failures": {k: v["findings"] for k, v in ident.items() if not v["ok"]}}
    if combo_rows:
        summary["multi_defect_recall_live"] = f"{sum(r['live'] for r in combo_rows)}/{len(combo_rows)}"
        summary["multi_defect_recall_shot"] = f"{sum(r['shot'] for r in combo_rows)}/{len(combo_rows)}"
        summary["multi_defect_missed"] = sorted({f"{r['mutation']} ({'live' if not r['live'] else ''}{' shot' if not r['shot'] else ''})"
                                                 for r in combo_rows if not (r["live"] and r["shot"])})
    (FIX / "MUTATION_RESULT.json").write_text(json.dumps({**summary, "rows": rows, "identity": ident, "combos": combo_rows}, indent=2,
                                                          ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    ok = not summary["missed"] and not summary["identity_failures"] and all(r["live"] and r["shot"] for r in combo_rows)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
