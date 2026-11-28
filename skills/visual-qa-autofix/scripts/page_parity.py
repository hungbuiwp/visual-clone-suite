#!/usr/bin/env python3
"""
page_parity.py — whole-page QA loop (Visual Clone Suite v11.3)
==============================================================

Runs the section-level engine over a whole page and remembers every run, so the loop
"detect -> fix -> detect again" is driven page-wide and cannot spin forever:

  1. REF page root is split into full-width bands (same rule as ref_to_flatsome.py), DEV
     sections are found by their `clone-*` class (converter output) or by bands of a DEV root.
  2. Bands are paired in order, validated by text similarity -> MISSING / EXTRA sections are reported.
  3. section_parity.py runs for every pair (REF is captured once and LOCKED, later runs reuse it).
  4. loop-state.json keeps the history of every section; a section whose issue count stops
     falling for 3 runs, or whose same issues persist, is flagged STALLED -> rebuild that element.
  5. gatekeeper.py certifies the whole page.

Usage:
  python page_parity.py --ref-url https://ref.com/ --ref-root main --dev-url http://site.local/ --out .visual-clone/qa/home [--fix]
Options: --dev-root (default: auto = section[class*=clone-] or main), --viewports, --sweep, --refresh-ref,
         --only 3 (re-run one section), --profile figma (when a REF band is an image directory)
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import section_parity as sp  # noqa: E402

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

JS_BANDS = r"""
([rootSel, devClone]) => {
  const pathOf = el => {
    const parts = [];
    let c = el;
    while (c && c !== document.documentElement) {
      if (c.id && /^[A-Za-z][\w-]*$/.test(c.id) && !/\d{4,}/.test(c.id)) { parts.unshift('#' + CSS.escape(c.id)); break; }
      const p = c.parentElement; if (!p) break;
      parts.unshift(c.tagName.toLowerCase() + ':nth-child(' + ([...p.children].indexOf(c) + 1) + ')');
      c = p;
    }
    return parts.join(' > ');
  };
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const info = el => { const r = el.getBoundingClientRect();
    return {selector: pathOf(el), text: norm(el.innerText).slice(0, 400), top: Math.round(r.top + scrollY), height: Math.round(r.height),
            cls: typeof el.className === 'string' ? el.className.slice(0, 80) : ''}; };
  if (devClone) {
    const secs = [...document.querySelectorAll('section[class*="clone-"], .section[class*="clone-"]')]
      .filter(s => !s.parentElement.closest('[class*="clone-"]'));
    if (secs.length) return secs.map(s => {
      const c = [...s.classList].find(x => x.startsWith('clone-'));
      return Object.assign(info(s), {selector: '.' + CSS.escape(c)});
    });
  }
  const root = document.querySelector(rootSel); if (!root) return null;
  const W = root.getBoundingClientRect().width; const out = [];
  const visit = (el, depth) => {
    for (const c of el.children) {
      const r = c.getBoundingClientRect(), cs = getComputedStyle(c);
      if (r.height <= 20 || cs.display === 'none' || ['SCRIPT','STYLE','NOSCRIPT'].includes(c.tagName)) continue;
      const fullKids = [...c.children].filter(x => x.getBoundingClientRect().width >= W * 0.97 && x.getBoundingClientRect().height > 20);
      if (r.width >= W * 0.97 && fullKids.length >= 2 && depth < 4 && !c.matches('section')) { visit(c, depth + 1); continue; }
      out.push(info(c));
    }
  };
  visit(root, 0);
  return out;
}
"""


def bands(browser, url, root, dev_clone, vp=(1440, 900)):
    ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, ignore_https_errors=True)
    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except Exception:  # noqa: BLE001
            pass
        page.add_style_tag(content=sp.FREEZE_CSS)
        return page.evaluate(JS_BANDS, [root, dev_clone])
    finally:
        ctx.close()


def pair_bands(ref, dev):
    """Monotonic pairing by order + text similarity (handles a missing or an extra section)."""
    def sim(a, b):
        ta, tb = a["text"].lower(), b["text"].lower()
        if not ta and not tb:
            return 0.6
        return SequenceMatcher(None, ta[:300], tb[:300]).ratio()
    n, m = len(ref), len(dev)
    S = [[sim(ref[i], dev[j]) for j in range(m)] for i in range(n)]
    # DP alignment (like diff): score = similarity of matched pairs, gaps cost nothing but match needs >= 0.35
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            take = S[i][j] + best[i + 1][j + 1] if S[i][j] >= 0.35 else -1
            best[i][j] = max(take, best[i + 1][j], best[i][j + 1])
    pairs, i, j = [], 0, 0
    while i < n and j < m:
        if S[i][j] >= 0.35 and abs(best[i][j] - (S[i][j] + best[i + 1][j + 1])) < 1e-9:
            pairs.append((i, j, round(S[i][j], 2)))
            i, j = i + 1, j + 1
        elif best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1
    pr = {p[0] for p in pairs}
    pd = {p[1] for p in pairs}
    return pairs, [i for i in range(n) if i not in pr], [j for j in range(m) if j not in pd]


def slug(s, k):
    import unicodedata
    s = unicodedata.normalize("NFKD", (s or "").replace("đ", "d").replace("Đ", "D"))
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:28].strip("-")
    return f"{k + 1:02d}-{s or 'section'}"


def signatures(report):
    sig = set()
    for v in report.get("viewports", []):
        for i in v.get("issues", []):
            sig.add(f"{v['label']}|{i['category']}|{i['property']}|{(i.get('element') or '')[:40]}")
    return sig


def update_state(state, key, report):
    hist = state.setdefault(key, [])
    counts = {v["label"]: len(v.get("issues", [])) for v in report.get("viewports", [])}
    hist.append({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "status": report.get("status"), "issues": counts,
                 "total": sum(counts.values()), "signatures": sorted(signatures(report))[:200],
                 "responsive": (report.get("responsive") or {}).get("status")})
    verdict = {"trend": " → ".join(str(h["total"]) for h in hist[-6:]), "stalled": False, "persistent": []}
    if report.get("status") != "PASS" and len(hist) >= 3:
        last = hist[-3:]
        if not (last[2]["total"] < last[0]["total"]):
            verdict["stalled"] = True
        persistent = set(last[0]["signatures"]) & set(last[1]["signatures"]) & set(last[2]["signatures"])
        verdict["persistent"] = sorted(persistent)[:10]
        if persistent and len(persistent) >= max(1, last[2]["total"] // 2):
            verdict["stalled"] = True
    return verdict


def main(argv=None):
    ap = argparse.ArgumentParser(description="Whole-page REF vs DEV QA loop with memory")
    ap.add_argument("--ref-url", required=True)
    ap.add_argument("--ref-root", default="main")
    ap.add_argument("--dev-url", required=True)
    ap.add_argument("--dev-root", default="auto", help="'auto' = DEV sections with a clone-* class, else this root's bands")
    ap.add_argument("--out", required=True)
    ap.add_argument("--viewports", default="1440x900,375x812")
    ap.add_argument("--sweep", default="1280,1024,768,414")
    ap.add_argument("--fix", action="store_true")
    ap.add_argument("--mask", default="", help="volatile content selectors, passed to every section (same on REF and DEV)")
    ap.add_argument("--hide", default="", help="extra overlays to hide (chat widgets...), passed to every section")
    ap.add_argument("--refresh-ref", action="store_true", help="re-capture REF instead of reusing the locked capture")
    ap.add_argument("--only", type=int, help="run only section number N (1-based, REF order)")
    ap.add_argument("--real-chrome", action="store_true", help="prefer Real Google Chrome (channel='chrome') over headless Chromium")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        browser, _ = sp.launch_browser(pw, prefer_real_chrome=a.real_chrome)
        ref = bands(browser, a.ref_url, a.ref_root, False)
        dev = bands(browser, a.dev_url, "main" if a.dev_root == "auto" else a.dev_root, a.dev_root == "auto")
        browser.close()
    if not ref:
        print(json.dumps({"status": "BLOCKED", "reason": f"REF root {a.ref_root} not found or empty"}))
        return 2
    if not dev:
        print(json.dumps({"status": "BLOCKED", "reason": "no DEV sections found (give sections a clone-* class or pass --dev-root)"}))
        return 2
    pairs, miss, extra = pair_bands(ref, dev)
    state_p = out / "loop-state.json"
    state = json.loads(state_p.read_text(encoding="utf-8")) if state_p.exists() else {}
    rows = []
    for i, j, s in pairs:
        if a.only and i + 1 != a.only:
            continue
        key = slug(ref[i]["text"], i)
        sdir = out / key
        lock = out / "_ref-lock" / key
        cmd = [sys.executable, str(HERE / "section_parity.py"), "--dev-url", a.dev_url, "--dev-selector", dev[j]["selector"],
               "--out", str(sdir), "--viewports", a.viewports, "--sweep", a.sweep]
        if lock.exists() and not a.refresh_ref and any(lock.glob("ref-*.json")):
            cmd += ["--ref-from", str(lock)]
        else:
            cmd += ["--ref-url", a.ref_url, "--ref-selector", ref[i]["selector"]]
        if a.fix:
            cmd.append("--fix")
        if a.mask:
            cmd += ["--mask", a.mask]
        if a.hide:
            cmd += ["--hide", a.hide]
        if a.real_chrome:
            cmd.append("--real-chrome")
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        rp = sdir / "parity-report.json"
        if not rp.exists():
            rows.append({"key": key, "status": "BLOCKED", "error": (p.stderr or p.stdout)[-400:]})
            continue
        rep = json.loads(rp.read_text(encoding="utf-8"))
        if not lock.exists() or a.refresh_ref:              # lock REF after the first successful capture
            lock.mkdir(parents=True, exist_ok=True)
            for f in sdir.glob("ref-*.*"):
                (lock / f.name).write_bytes(f.read_bytes())
        verdict = update_state(state, key, rep)
        top = [i2 for v in rep.get("viewports", []) for i2 in v.get("issues", []) if i2["severity"] == "high"][:5]
        rows.append({"key": key, "ref_selector": ref[i]["selector"], "dev_selector": dev[j]["selector"], "similarity": s,
                     "status": rep["status"], "viewports": {v["label"]: {"status": v["status"], "issues": len(v["issues"])}
                                                            for v in rep.get("viewports", [])},
                     "responsive": (rep.get("responsive") or {}).get("status"), "verdict": verdict,
                     "top": [f"{t['category']}/{t['property']}: {t['message'][:90]}" for t in top],
                     "report": f"{key}/parity-report.md", "patch": f"{key}/verified-patch.css" if (sdir / "verified-patch.css").exists() else None})
    state_p.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    structure = [{"type": "MISSING_SECTION", "ref_index": i + 1, "text": ref[i]["text"][:120], "ref_selector": ref[i]["selector"]} for i in miss] + \
                [{"type": "EXTRA_SECTION", "dev_selector": dev[j]["selector"], "text": dev[j]["text"][:120]} for j in extra]
    gk = subprocess.run([sys.executable, str(HERE / "gatekeeper.py"), "--reports", str(out), "--out", str(out)],
                        capture_output=True, text=True, encoding="utf-8")
    cert_ok = gk.returncode == 0 and not structure and all(r["status"] == "PASS" for r in rows) and not a.only
    if not cert_ok and (out / "qa-pass-certificate.json").exists():
        (out / "qa-pass-certificate.json").unlink()        # a page with a missing section is not PASS
    page = {"status": "PASS" if cert_ok else "FAIL", "ref": a.ref_url, "dev": a.dev_url, "sections": rows,
            "structure": structure, "stalled": [r["key"] for r in rows if r.get("verdict", {}).get("stalled")]}
    (out / "page-report.json").write_text(json.dumps(page, indent=2, ensure_ascii=False), encoding="utf-8")
    write_md(page, out / "page-report.md")
    print(json.dumps({"status": page["status"], "sections": len(rows), "missing_or_extra": len(structure),
                      "stalled": page["stalled"], "report": str(out / "page-report.md")}, indent=2, ensure_ascii=False))
    return 0 if cert_ok else 1


def write_md(page, path):
    L = [f"# Page parity — {page['status']}\n", f"REF `{page['ref']}` · DEV `{page['dev']}`\n"]
    if page["structure"]:
        L.append("## Structure (fix first)\n")
        for s in page["structure"]:
            if s["type"] == "MISSING_SECTION":
                L.append(f"- **MISSING SECTION** #{s['ref_index']} `{s['ref_selector']}` — \"{s['text']}\" → build it (ref_to_flatsome.py analyze on this band)")
            else:
                L.append(f"- **EXTRA SECTION** `{s['dev_selector']}` — \"{s['text']}\" → remove it or it belongs elsewhere")
        L.append("")
    L.append("| section | status | desktop | mobile | responsive | trend (issues per run) | next |\n|---|---|---|---|---|---|---|")
    for r in page["sections"]:
        if r["status"] == "BLOCKED":
            L.append(f"| {r['key']} | BLOCKED | | | | | {r.get('error', '')[:80]} |")
            continue
        vps = list(r["viewports"].items())
        d = f"{vps[0][1]['status']} ({vps[0][1]['issues']})" if vps else ""
        m = f"{vps[-1][1]['status']} ({vps[-1][1]['issues']})" if len(vps) > 1 else ""
        v = r["verdict"]
        nxt = "done" if r["status"] == "PASS" else ("**STALLED → rebuild the element(s) below natively**" if v["stalled"]
                                                    else f"fix → rerun ([report]({r['report']}))")
        L.append(f"| [{r['key']}]({r['report']}) | {r['status']} | {d} | {m} | {r.get('responsive') or ''} | {v['trend']} | {nxt} |")
    for r in page["sections"]:
        if r.get("verdict", {}).get("stalled"):
            L.append(f"\n### {r['key']} is not converging\n")
            L.append("Same issues in the last 3 runs. If `verified-patch.css` / UX Builder fixes WERE applied between "
                     "runs, CSS is not the answer: rebuild these with a different native element. If nothing was "
                     "applied, run with `--fix` and apply the patch first.")
            for s in r["verdict"]["persistent"]:
                L.append(f"- `{s}`")
        elif r["status"] != "PASS" and r.get("top"):
            L.append(f"\n### {r['key']} — top issues\n")
            for t in r["top"]:
                L.append(f"- {t}")
    Path(path).write_text("\n".join(L), encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
