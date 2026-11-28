#!/usr/bin/env python3
"""
CSS-Used extraction (in the live browser) — which authored CSS rules style a section, which rule WINS
for every property of every element, and which `!important` / specificity rules conflict with responsive
declarations (`clamp()`, `vw`, `@media`).

Combines three layers of CSS evidence:
  1. In-browser CSSOM + cross-origin constructable `CSSStyleSheet` walker (`JS_CSS_USED`):
     - cross-origin stylesheets (CDN, theme, plugin CSS) are fetched by the browser itself and parsed with a
       constructable CSSStyleSheet, so nothing is skipped;
     - @media / @supports / @layer / @container are kept with their conditions (and whether they apply now);
     - dynamic states (:hover :focus :active ...) and pseudo-elements (::before ::after ::placeholder ...) are
       matched on the element and recorded with the state / pseudo they need;
     - inherited context: rules on ANCESTORS that set inherited properties (font, colour, line-height...) and
       custom properties (--x) the section uses;
     - @font-face of the families used, @keyframes of the animations used;
     - per element and longhand property: the winning declaration (!important, specificity, layer order,
       source order, inline style), with its selector, media and stylesheet.
  2. Cascade & Specificity Conflict Detector (`detect_cascade_conflicts`):
     - `important_clobbers_responsive`: detects when a fixed-px `!important` rule with higher specificity or
       later order overrides a responsive `clamp()`, `vw`, or `@media` rule on the same element;
     - `escaped_pseudo_content_leak`: detects `::before` / `::after` icon rules whose `content` has a literal
       double-escaped backslash (`"\\e900"`, `"\\f105"`);
     - `duplicate_important_collision`: detects competing `!important` declarations with different values on
       the same element and property.
  3. Chrome DevTools Protocol (`extract_cdp_cascade`) & `painty/CSS-Used-ChromeExt` AST bundle (`vendor/css-used-ext/content.js`):
     - queries Blink's native C++ `CSS.getMatchedStylesForNode` + `CSS.getComputedStyleForNode`;
     - optionally runs the compiled `CSS-Used-ChromeExt` PostCSS AST bundle (`--bundle`).

Element indices follow [root, ...root.querySelectorAll('*')] — the same order the DOM snapshot uses — so a
computed-style difference on node i can be explained by REF's and DEV's winning rules for that property.

CLI (standalone evidence):
    python css_used.py --url https://a.com/ --selector "#hero" --width 1440 --out hero-css-used.css [--cdp] [--bundle]
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
EXT_BUNDLE_PATH = HERE / "vendor" / "css-used-ext" / "content.js"

JS_CSS_USED = r"""
async ({sel, extra}) => {
  const root = document.querySelector(sel);
  if (!root) return {error: 'ROOT_NOT_FOUND'};
  const els = [root, ...root.querySelectorAll('*')];
  const index = new Map(els.map((e, i) => [e, i]));
  const ancestors = []; for (let a = root.parentElement; a; a = a.parentElement) ancestors.push(a);
  const STATE = /:(hover|focus-visible|focus-within|focus|active|visited|link|target|checked|disabled|enabled|placeholder-shown|invalid|valid|fullscreen|in-range|out-of-range|empty)\b/g;
  const PSEUDO = /::?(before|after|placeholder|marker|selection|first-line|first-letter|backdrop|-(webkit|moz)-scrollbar(-(button|thumb|corner|track(-piece)?))?|-(webkit|moz)-(details-marker|resizer|focus-inner| search-cancel-button)|-webkit-[\w-]+|-moz-[\w-]+)\b/g;
  const INHERITED = /^(font|color$|line-height|letter-spacing|word-spacing|text-(align|indent|transform|shadow|rendering)|white-space|direction|visibility|cursor|list-style|--)/;
  // Normalize relative url(...) in CSS text to absolute URLs against the stylesheet's href (painty/CSS-Used-ChromeExt convUrlToAbs)
  const convUrlToAbs = (cssText, baseHref) => {
    if (!cssText || !baseHref || baseHref.startsWith('inline') || !cssText.includes('url(')) return cssText;
    return cssText.replace(/url\(\s*(['"]?)([^'")]+)\1\s*\)/g, (m, q, u) => {
      const t = (u || '').trim();
      if (!t || /^(data:|blob:|https?:|#|\/\/)/i.test(t)) return m;
      try { return `url("${new URL(t, baseHref).href}")`; } catch (e) { return m; }
    });
  };
  // specificity of one selector (ids, classes/attrs/pseudo-classes, types/pseudo-elements); :where() = 0
  const spec = s => {
    s = s.replace(/:where\([^)]*\)/g, '').replace(/:(is|not|has)\(([^)]*)\)/g, ' $2 ');
    const ids = (s.match(/#[\w-]+/g) || []).length;
    const cls = (s.match(/\.[\w-]+|\[[^\]]+\]|:(?!:)[\w-]+(\([^)]*\))?/g) || []).length;
    const typ = (s.replace(/"[^"]*"|'[^']*'/g, '').match(/(^|[\s>+~(])([a-zA-Z][\w-]*)/g) || []).length + (s.match(/::[\w-]+/g) || []).length;
    return ids * 10000 + cls * 100 + typ;
  };
  const decls = st => { const o = {}; for (let i = 0; i < st.length; i++) { const p = st[i];
    o[p] = [st.getPropertyValue(p), st.getPropertyPriority(p) === 'important']; } return o; };
  const rules = [], fonts = [], frames = {}, sheetsInfo = [], unreadable = [];
  let order = 0, layerSeq = 0;
  const walk = (list, ctx) => {
    for (const r of list) {
      try {
        if (r instanceof CSSStyleRule) {
          const parts = r.selectorText.split(/,(?![^(]*\))/);
          const hit = new Map(); let ancestorHit = false, state = '', pseudo = '';
          for (const raw of parts) {
            const ps = (raw.match(PSEUDO) || []).map(x => x.replace(/^:+/, '::')).join('');
            const stt = (raw.match(STATE) || []).join('');
            const clean = raw.replace(PSEUDO, '').replace(STATE, '').trim() || '*';
            let q; try { q = [...root.querySelectorAll(clean)]; if (root.matches(clean)) q.push(root);
                         for (const an of ancestors) if (an.matches(clean)) q.push(an); } catch (e) { continue; }
            const sp = spec(raw);
            for (const e of q) {
              if (index.has(e)) { const k = index.get(e); if (!hit.has(k) || hit.get(k).sp < sp) hit.set(k, {sp, state: stt, pseudo: ps}); }
              else if (!stt && !ps && ancestors.includes(e)) ancestorHit = true;
            }
          }
          const d = decls(r.style);
          const inheritedDecls = Object.fromEntries(Object.entries(d).filter(([p]) => INHERITED.test(p)));
          if (hit.size || (ancestorHit && Object.keys(inheritedDecls).length)) {
            const absCssText = convUrlToAbs(r.cssText, ctx.href);
            rules.push({id: rules.length, sel: r.selectorText, decl: d, media: ctx.media.join(' and '), active: ctx.active,
                        layer: ctx.layer, order: order++, sheet: ctx.href,
                        els: [...hit.entries()].map(([k, v]) => [k, v.sp, v.state, v.pseudo]),
                        inherited: !hit.size, text: (ctx.media.length ? `@media ${ctx.media.join(' and ')} { ` : '') + absCssText + (ctx.media.length ? ' }' : '')});
          }
          if (r.cssRules && r.cssRules.length) walk(r.cssRules, ctx);          // CSS nesting
        } else if (r instanceof CSSMediaRule) {
          walk(r.cssRules, {...ctx, media: [...ctx.media, r.conditionText || r.media.mediaText],
                            active: ctx.active && matchMedia(r.conditionText || r.media.mediaText).matches});
        } else if (typeof CSSSupportsRule !== 'undefined' && r instanceof CSSSupportsRule) {
          walk(r.cssRules, {...ctx, media: [...ctx.media, `supports(${r.conditionText})`], active: ctx.active && CSS.supports(r.conditionText)});
        } else if (typeof CSSLayerBlockRule !== 'undefined' && r instanceof CSSLayerBlockRule) {
          walk(r.cssRules, {...ctx, layer: ++layerSeq});
        } else if (typeof CSSContainerRule !== 'undefined' && r instanceof CSSContainerRule) {
          walk(r.cssRules, {...ctx, media: [...ctx.media, `container ${r.conditionText}`]});
        } else if (r instanceof CSSFontFaceRule) {
          fonts.push({family: r.style.getPropertyValue('font-family').replace(/["']/g, '').trim(), text: convUrlToAbs(r.cssText, ctx.href), sheet: ctx.href});
        } else if (r instanceof CSSKeyframesRule) {
          frames[r.name] = r.cssText;
        } else if (r instanceof CSSImportRule && r.styleSheet) {
          try { walk(r.styleSheet.cssRules, {...ctx, href: r.styleSheet.href || ctx.href}); } catch (e) { unreadable.push(r.href); }
        }
      } catch (e) {}
    }
  };
  for (const sh of document.styleSheets) {
    let list = null;
    try { list = sh.cssRules; } catch (e) { list = null; }
    if (!list) {
      const t = (extra || []).find(x => x.href === sh.href);
      if (t) { try { const c = new CSSStyleSheet(); c.replaceSync(t.text.replace(/@import[^;]+;/g, '')); list = c.cssRules; } catch (e) {} }
    }
    if (!list) { unreadable.push(sh.href); continue; }
    if (sh.disabled || (sh.ownerNode && sh.ownerNode.hasAttribute && sh.ownerNode.hasAttribute('data-vqa-internal'))) continue;
    const m = sh.media && sh.media.mediaText ? [sh.media.mediaText] : [];
    sheetsInfo.push({href: sh.href || 'inline <style>', rules: list.length});
    walk(list, {media: m, active: !m.length || matchMedia(m[0]).matches, layer: 0, href: sh.href || 'inline <style>'});
  }
  // inline style attributes
  const inline = [];
  els.forEach((e, i) => { if (e.getAttribute && e.getAttribute('style')) inline.push([i, decls(e.style)]); });
  // custom properties the section reads, resolved on the root
  const cs = getComputedStyle(root), used = new Set();
  for (const r of rules) for (const [, [v]] of Object.entries(r.decl)) for (const m of (v || '').matchAll(/var\(\s*(--[\w-]+)/g)) used.add(m[1]);
  const vars = {}; for (const v of used) vars[v] = cs.getPropertyValue(v).trim();
  // fonts / animations actually used
  const fam = new Set(), anim = new Set();
  for (const e of els) { const c = getComputedStyle(e); c.fontFamily.split(',').forEach(f => fam.add(f.replace(/["']/g, '').trim().toLowerCase()));
    if (c.animationName && c.animationName !== 'none') c.animationName.split(',').forEach(a => anim.add(a.trim())); }
  return {count: els.length, rules, inline, vars, sheets: sheetsInfo, unreadable: unreadable.filter(Boolean),
          fonts: fonts.filter(f => fam.has(f.family.toLowerCase())), keyframes: Object.fromEntries(Object.entries(frames).filter(([k]) => anim.has(k)))};
}
"""

JS_UNREADABLE = r"""() => { const out = []; for (const s of document.styleSheets) { try { s.cssRules; } catch (e) { if (s.href) out.push(s.href); } } return out; }"""

_FLUID_RE = re.compile(r"\b(clamp|min|max|calc)\s*\(|[\d.]+v[whminax]+", re.I)
_FIXED_PX_RE = re.compile(r"^-?[\d.]+px$", re.I)


def detect_cascade_conflicts(data: dict) -> list[dict]:
    """
    Inspect extracted CSS-used rules for three high-impact cascade pathologies:
      1. `important_clobbers_responsive`: a fixed-px `!important` rule with higher specificity or
         later source order overrides an active responsive `clamp()` / `vw` / `@media` rule on the same node.
      2. `escaped_pseudo_content_leak`: a `::before` or `::after` rule sets `content` to a literal
         backslash-escaped string (e.g. `"\\\\e900"`) that renders raw characters instead of an icon glyph.
      3. `duplicate_important_collision`: multiple active `!important` rules set different values for
         the same property on the same element.
    """
    if not data or data.get("error") or not data.get("rules"):
        return []
    conflicts = []
    seen = set()

    # 1. Check for escaped pseudo-element content leaks (`content: "\\e900"`)
    for r in data["rules"]:
        if not r.get("active"):
            continue
        c_entry = r.get("decl", {}).get("content")
        if c_entry:
            val = (c_entry[0] or "").strip()
            # In CSSOM, a valid unicode glyph is decoded to a 1-char string (or U+E000..U+F8FF).
            # A double-escaped `\e900` stays literal `"\\e900"` or `"\e900"` with len >= 5.
            unquoted = val.strip("\"'")
            if re.match(r"^\\+[efEF0-9][0-9a-fA-F]{2,3}$", unquoted):
                key = ("escaped_pseudo_content_leak", r["sel"], val)
                if key not in seen:
                    seen.add(key)
                    conflicts.append({
                        "type": "escaped_pseudo_content_leak",
                        "severity": "high",
                        "selector": r["sel"],
                        "property": "content",
                        "value": val,
                        "sheet": r.get("sheet", ""),
                        "message": f"Pseudo-element `{r['sel']}` has literal escaped content `{val}` (renders text instead of icon glyph)",
                    })

    # 2. Group active declarations per (element_idx, property, state, pseudo)
    by_el_prop: dict[tuple, list[dict]] = {}
    for r in data["rules"]:
        if not r.get("active"):
            continue
        L = r.get("layer", 0)
        for p, (val, imp) in r.get("decl", {}).items():
            rank = (10 ** 6 if L == 0 else L) if not imp else (0 if L == 0 else 10 ** 6 - L)
            for idx, sp_, st, ps in r.get("els", []):
                by_el_prop.setdefault((idx, p, st, ps), []).append({
                    "rank_key": (imp, rank, sp_, r["order"]),
                    "selector": r["sel"],
                    "value": val,
                    "important": imp,
                    "specificity": sp_,
                    "order": r["order"],
                    "media": r.get("media", ""),
                    "sheet": r.get("sheet", ""),
                })

    for (idx, prop, st, ps), cand in by_el_prop.items():
        if len(cand) < 2:
            continue
        cand.sort(key=lambda x: x["rank_key"])
        win = cand[-1]
        losers = cand[:-1]

        # Check if a fixed-px !important winner clobbers a fluid (clamp/vw) or @media rule
        if win["important"] and _FIXED_PX_RE.match((win["value"] or "").strip()) and not win["media"]:
            for los in reversed(losers):
                if los["value"] == win["value"]:
                    continue
                is_fluid = bool(_FLUID_RE.search(los["value"] or ""))
                is_media = bool(los["media"])
                if is_fluid or is_media:
                    sig = ("important_clobbers_responsive", prop, win["selector"], los["selector"])
                    if sig not in seen:
                        seen.add(sig)
                        conflicts.append({
                            "type": "important_clobbers_responsive",
                            "severity": "high",
                            "element_index": idx,
                            "property": prop + (ps or ""),
                            "winner": {
                                "selector": win["selector"],
                                "value": win["value"],
                                "important": win["important"],
                                "specificity": win["specificity"],
                                "sheet": (win["sheet"] or "").rsplit("/", 1)[-1],
                            },
                            "overridden_responsive_rule": {
                                "selector": los["selector"],
                                "value": los["value"],
                                "important": los["important"],
                                "specificity": los["specificity"],
                                "media": los["media"],
                                "sheet": (los["sheet"] or "").rsplit("/", 1)[-1],
                            },
                            "message": (
                                f"`{win['selector']} {{ {prop}: {win['value']} !important }}` (spec {win['specificity']}) "
                                f"overrides responsive `{los['selector']} {{ {prop}: {los['value']}"
                                f"{' !important' if los['important'] else ''} }}`"
                                + (f" (@media {los['media']})" if los["media"] else "")
                            ),
                        })

        # Check for competing !important rules with different values on key layout/typography properties
        if prop in ("font-size", "width", "max-width", "height", "min-height", "color", "background-color", "display"):
            imp_rules = [c for c in cand if c["important"]]
            distinct_vals = {c["value"] for c in imp_rules}
            if len(imp_rules) >= 2 and len(distinct_vals) >= 2:
                prev = imp_rules[-2]
                sig = ("duplicate_important_collision", prop, win["selector"], prev["selector"])
                if sig not in seen and ("important_clobbers_responsive", prop, win["selector"], prev["selector"]) not in seen:
                    seen.add(sig)
                    conflicts.append({
                        "type": "duplicate_important_collision",
                        "severity": "medium",
                        "element_index": idx,
                        "property": prop + (ps or ""),
                        "winner": {
                            "selector": win["selector"],
                            "value": win["value"],
                            "specificity": win["specificity"],
                            "media": win["media"],
                        },
                        "overridden": {
                            "selector": prev["selector"],
                            "value": prev["value"],
                            "specificity": prev["specificity"],
                            "media": prev["media"],
                        },
                        "message": (
                            f"Competing `!important` on `{prop}`: `{win['selector']}` ({win['value']}, spec {win['specificity']}) "
                            f"beats `{prev['selector']}` ({prev['value']}, spec {prev['specificity']})"
                        ),
                    })

    return conflicts[:40]


def extract_cdp_cascade(page, sel: str, max_nodes: int = 20) -> list[dict]:
    """
    Use Chrome DevTools Protocol (`DOM.enable`, `CSS.enable`, `CSS.getMatchedStylesForNode`,
    `CSS.getComputedStyleForNode`) to read Blink's native C++ cascade for key elements inside `sel`.
    """
    out = []
    cdp = None
    try:
        cdp = page.context.new_cdp_session(page)
        cdp.send("DOM.enable")
        cdp.send("CSS.enable")
        doc = cdp.send("DOM.getDocument", {"depth": 1})
        root_node_id = doc["root"]["nodeId"]
        sec_res = cdp.send("DOM.querySelector", {"nodeId": root_node_id, "selector": sel})
        sec_id = sec_res.get("nodeId") or root_node_id
        q_res = cdp.send(
            "DOM.querySelectorAll",
            {
                "nodeId": sec_id,
                "selector": "h1, h2, h3, h4, a, button, .button, .btn, [class*='count'], [class*='title'], [class*='price']",
            },
        )
        node_ids = (q_res.get("nodeIds") or [])[:max_nodes]
        for nid in node_ids:
            try:
                matched = cdp.send("CSS.getMatchedStylesForNode", {"nodeId": nid})
                comp_raw = cdp.send("CSS.getComputedStyleForNode", {"nodeId": nid})
                comp = {
                    c["name"]: c["value"]
                    for c in comp_raw.get("computedStyle", [])
                    if c["name"] in ("font-size", "font-weight", "line-height", "color", "background-color", "padding-top", "padding-left")
                }
                rules = []
                for rm in matched.get("matchedCSSRules", []):
                    rule = rm.get("rule", {})
                    if rule.get("origin") == "user-agent":
                        continue
                    sel_text = rule.get("selectorList", {}).get("text", "")
                    props = [
                        {
                            "name": p.get("name"),
                            "value": p.get("value"),
                            "important": bool(p.get("important")),
                        }
                        for p in rule.get("style", {}).get("cssProperties", [])
                        if p.get("name") in ("font-size", "font-weight", "line-height", "color", "background-color", "width", "max-width")
                        and not p.get("disabled")
                    ]
                    if props:
                        rules.append({"selector": sel_text, "origin": rule.get("origin"), "properties": props})
                if rules:
                    out.append({"nodeId": nid, "computed": comp, "matchedRules": rules[-8:]})
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        pass
    finally:
        if cdp:
            try:
                cdp.detach()
            except Exception:  # noqa: BLE001
                pass
    return out


def extract_ext_bundle(page, sel: str) -> dict:
    """Inject the compiled painty/CSS-Used-ChromeExt bundle (`vendor/css-used-ext/content.js`) and extract AST rules."""
    if not EXT_BUNDLE_PATH.exists():
        return {"error": f"Extension bundle missing at {EXT_BUNDLE_PATH}"}
    try:
        page.add_script_tag(content=EXT_BUNDLE_PATH.read_text(encoding="utf-8"))
        return page.evaluate(
            """async (s) => {
            const el = document.querySelector(s);
            if (!el || typeof window.getCssUsed !== 'function') return { error: 'UNAVAILABLE' };
            const r = await window.getCssUsed(el);
            return {
                totalPageRules: r.totalPageRules,
                matchedRuleBlocks: r.matchedRuleBlocks,
                fontFacesTotal: r.fontFacesTotal,
                keyframesTotal: r.keyframesTotal,
                cssLength: (r.css || '').length
            };
        }""",
            sel,
        )
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)[:200]}


def extract(page, sel, include_cdp=False, include_bundle=False):
    """Run in a loaded Playwright page. Cross-origin sheets are fetched through the browser context."""
    extra = []
    for href in page.evaluate(JS_UNREADABLE)[:40]:
        try:
            r = page.request.get(href, timeout=15000)
            if r.ok:
                extra.append({"href": href, "text": r.text()})
        except Exception:  # noqa: BLE001 — a sheet we cannot fetch is listed as unreadable
            pass
    data = page.evaluate(JS_CSS_USED, {"sel": sel, "extra": extra})
    if isinstance(data, dict) and not data.get("error"):
        data["cascade_conflicts"] = detect_cascade_conflicts(data)
        if include_cdp:
            data["cdp_cascade"] = extract_cdp_cascade(page, sel)
        if include_bundle:
            data["ext_bundle"] = extract_ext_bundle(page, sel)
    return data


def winner(data, idx, prop, state="", pseudo=""):
    """Winning declaration for element idx and a longhand property (cascade: importance, layer, specificity,
    order; inline style). Returns dict or None (= inherited / initial value)."""
    if not data or data.get("error"):
        return None
    best = None
    for r in data["rules"]:
        if not r["active"] or prop not in r["decl"]:
            continue
        for k, sp_, st, ps in r["els"]:
            if k != idx or st != state or ps != pseudo:
                continue
            val, imp = r["decl"][prop]
            # cascade: importance; layers (normal: unlayered > later layer > earlier layer; !important: reversed);
            # specificity; source order. layer 0 = unlayered.
            L = r["layer"]
            rank = (10 ** 6 if L == 0 else L) if not imp else (0 if L == 0 else 10 ** 6 - L)
            key = (imp, rank, sp_, r["order"])
            if best is None or key > best[0]:
                best = (key, {"selector": r["sel"], "value": val, "important": imp, "media": r["media"], "sheet": r["sheet"]})
    for k, d in data.get("inline", []):
        if k == idx and prop in d and not state and not pseudo:
            val, imp = d[prop]
            if best is None or not best[1]["important"] or imp:
                best = ((imp, 10 ** 7, 10 ** 6, 0), {"selector": "style=\"…\" (inline)", "value": val, "important": imp,
                                                       "media": "", "sheet": "inline attribute"})
    return best[1] if best else None


def describe(w):
    if not w:
        return "no rule (inherited / browser default)"
    sheet = (w["sheet"] or "").rsplit("/", 1)[-1][:60]
    med = f" @media {w['media']}" if w["media"] else ""
    return f"`{w['selector']} {{ … {w['value']}{' !important' if w['important'] else ''} }}`{med} [{sheet}]"


def to_css(data, title=""):
    """The used CSS of the section as one file: variables, font-faces, rules in source order, keyframes."""
    if not data or data.get("error"):
        return ""
    out = [f"/* CSS used by {title} — {len(data['rules'])} rules from {len(data['sheets'])} stylesheet(s)"
           + (f"; unreadable: {data['unreadable']}" if data.get("unreadable") else "") + " */"]
    if data.get("cascade_conflicts"):
        out.append("/* CASCADE / SPECIFICITY CONFLICTS DETECTED:")
        for c in data["cascade_conflicts"][:15]:
            out.append(f"   - [{c['type']}] {c['message']}")
        out.append("*/")
    if data.get("vars"):
        out.append(":root {\n" + "\n".join(f"  {k}: {v};" for k, v in data["vars"].items()) + "\n}")
    out += [f["text"] for f in data.get("fonts", [])]
    last_sheet = None
    for r in sorted(data["rules"], key=lambda r: r["order"]):
        if r["sheet"] != last_sheet:
            out.append(f"\n/* ---- {r['sheet']} ---- */")
            last_sheet = r["sheet"]
        out.append(("/* inherited context */ " if r["inherited"] else "") + r["text"])
    out += list(data.get("keyframes", {}).values())
    return "\n".join(out) + "\n"


def main(argv=None):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import section_parity as sp
    from playwright.sync_api import sync_playwright
    ap = argparse.ArgumentParser(description="Extract the CSS used by a section (rules + winning declarations + cascade conflicts)")
    ap.add_argument("--url", required=True)
    ap.add_argument("--selector", required=True)
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--out", required=True, help="output .css (a .json with the full data is written next to it)")
    ap.add_argument("--cdp", action="store_true", help="also extract Blink C++ cascade via CDP CSS.getMatchedStylesForNode")
    ap.add_argument("--bundle", action="store_true", help="also run the compiled CSS-Used-ChromeExt PostCSS AST bundle")
    ap.add_argument("--real-chrome", action="store_true", help="prefer Real Google Chrome (channel='chrome') over headless Chromium")
    a = ap.parse_args(argv)
    with sync_playwright() as pw:
        b = sp.launch_browser(pw, prefer_real_chrome=a.real_chrome)[0]
        ctx = b.new_context(viewport={"width": a.width, "height": 900}, ignore_https_errors=True)
        pg = ctx.new_page()
        pg.goto(a.url, wait_until="domcontentloaded", timeout=90000)
        try:
            pg.wait_for_load_state("networkidle", timeout=15000)
        except Exception:  # noqa: BLE001
            pass
        data = extract(pg, a.selector, include_cdp=a.cdp, include_bundle=a.bundle)
        b.close()
    if data.get("error"):
        print(json.dumps(data))
        return 2
    out = Path(a.out)
    out.write_text(to_css(data, f"{a.url} {a.selector} @{a.width}px"), encoding="utf-8")
    out.with_suffix(".json").write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"rules": len(data["rules"]), "sheets": len(data["sheets"]), "unreadable": data["unreadable"],
                      "fonts": [f["family"] for f in data["fonts"]], "vars": len(data["vars"]),
                      "cascade_conflicts": len(data.get("cascade_conflicts", [])), "css": str(out)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
