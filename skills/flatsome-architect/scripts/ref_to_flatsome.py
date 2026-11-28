#!/usr/bin/env python3
"""
REF -> Flatsome UX Builder converter (Visual Clone Suite v11)
=============================================================

Turns a reference section (live page) into NATIVE Flatsome UX Builder shortcode, so the
agent does not hand-author raw <div> trees, nested/misused [section]s, or hand-built
cards where [featured_box] (Icon Box) / [ux_image_box] (Image Box) belong.

Pipeline
  analyze : REF url + selector  -> blueprint.json  (classified component tree, editable)
  emit    : blueprint.json      -> ux-builder.txt   (valid native shortcode, auto-named
                                                     row/row_inner/col_inner nesting)
  assets  : ux-builder.txt + ids.json -> shortcode with media IDs (or URLs)

For Figma / screenshots there is no DOM: write blueprint.json by hand following
references/37-ref-to-ux-conversion.md (schema + recognition table), then run `emit`.

Usage
  python ref_to_flatsome.py analyze --ref-url URL --ref-selector "#features" --out DIR [--split-sections]
                                    [--viewports 1440x900,375x812] [--class-prefix clone-]
  python ref_to_flatsome.py emit    --blueprint DIR/blueprint.json --out DIR/ux-builder.txt
  python ref_to_flatsome.py assets  --shortcode DIR/ux-builder.txt --ids ids.json [--fallback-url]
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "visual-qa-autofix" / "scripts"))
import section_parity as sp  # noqa: E402  (browser launch, settle, overlay hiding, colour utils)

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# ----------------------------------------------------------------------------- DOM extraction

JS_TREE = r"""
({sel}) => {
  const root = document.querySelector(sel);
  if (!root) return {error: 'ROOT_NOT_FOUND'};
  const rb = root.getBoundingClientRect();
  const CAROUSEL = /(flickity-enabled|swiper-initialized|swiper-container|slick-slider|owl-carousel|splide|glide|carousel)/i;
  const SKIP = new Set(['SCRIPT','STYLE','NOSCRIPT','TEMPLATE','BR','LINK','META','SOURCE','TRACK','WBR']);
  const INLINE = new Set(['A','STRONG','B','EM','I','U','SPAN','BR','SMALL','SUP','SUB','MARK','S','CODE','ABBR','TIME','LABEL']);
  const TEXTTAG = /^(H[1-6]|P|LI|BLOCKQUOTE|FIGCAPTION|LABEL|A|BUTTON|SPAN|DIV|DT|DD|TD|TH|STRONG|EM|SMALL)$/;
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const r1 = v => Math.round(v * 10) / 10;
  const abs = u => { try { return new URL(u, location.href).href; } catch (e) { return ''; } };
  const bgUrl = v => { const m = /url\(["']?([^"')]+)["']?\)/.exec(v || ''); return m ? abs(m[1]) : ''; };
  const esc = s => s.replace(/[&<>]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]));
  const consumed = new Set();
  const inlineHtml = el => {
    const walk = n => {
      if (n.nodeType === 3) return esc(n.nodeValue);
      if (n.nodeType !== 1) return '';
      const t = n.tagName, inner = [...n.childNodes].map(walk).join('');
      if (t === 'BR') return '<br>';
      if (t === 'A') return `<a href="${(n.getAttribute('href') || '#').replace(/"/g, '&quot;')}">${inner}</a>`;
      if (t === 'STRONG' || t === 'B') return inner.trim() ? `<strong>${inner}</strong>` : '';
      if (t === 'EM' || t === 'I') return inner.trim() ? `<em>${inner}</em>` : '';
      if (['U','SMALL','SUP','SUB','MARK','S','CODE'].includes(t)) return `<${t.toLowerCase()}>${inner}</${t.toLowerCase()}>`;
      if (t === 'SPAN' || t === 'ABBR' || t === 'TIME' || t === 'LABEL') {
        const cs = getComputedStyle(n), ps = getComputedStyle(n.parentElement);
        if (cs.color !== ps.color) return `<span style="color: ${cs.color};">${inner}</span>`;
        if (parseInt(cs.fontWeight) >= 600 && parseInt(ps.fontWeight) < 600) return `<strong>${inner}</strong>`;
        return inner;
      }
      return INLINE.has(t) ? inner : '';
    };
    return [...el.childNodes].map(walk).join('').replace(/\s+/g, ' ').trim();
  };
  const paintedEl = c => { const s = getComputedStyle(c); return (s.backgroundColor !== 'rgba(0, 0, 0, 0)' && s.backgroundColor !== 'transparent')
      || s.backgroundImage !== 'none' || (parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none') || s.boxShadow !== 'none'; };
  // a child is "inline text" only if it really flows as text: an inline-block / painted <a> is a button, not text
  const inlineChild = c => INLINE.has(c.tagName) && !c.querySelector('img,svg,video,iframe') &&
      (getComputedStyle(c).display === 'inline' || c.tagName === 'BR') && !(c.tagName === 'A' && paintedEl(c));
  const isTextBlock = el => [...el.children].every(inlineChild) && norm(el.textContent);
  const blockHtml = el => {          // hidden panels (accordion / tabs): sanitized block HTML
    const out = [];
    const walk = n => {
      for (const c of n.children) {
        if (SKIP.has(c.tagName)) continue;
        const t = c.tagName;
        if (/^H[1-6]$/.test(t)) out.push(`<${t.toLowerCase()}>${inlineHtml(c)}</${t.toLowerCase()}>`);
        else if (t === 'UL' || t === 'OL') out.push(`<${t.toLowerCase()}>` + [...c.children].map(li => `<li>${inlineHtml(li)}</li>`).join('') + `</${t.toLowerCase()}>`);
        else if (t === 'IMG') out.push(`[ux_image id="${abs(c.currentSrc || c.src)}"]`);
        else if (isTextBlock(c)) out.push(`<p>${inlineHtml(c)}</p>`);
        else walk(c);
      }
    };
    if (isTextBlock(el)) return `<p>${inlineHtml(el)}</p>`;
    walk(el);
    return out.join('\n');
  };
  const pseudoIcon = el => {
    for (const w of ['::before', '::after']) {
      const s = getComputedStyle(el, w);
      const c = s.content;
      if (!c || c === 'none' || c === 'normal' || c === '""' || s.display === 'none') continue;
      const ff = s.fontFamily.toLowerCase();
      if (/awesome|icon|fa-|material|flatsome|dashicons|ionicons|themify|feather|bootstrap-icons/.test(ff) || /\\?[-]/.test(c))
        return {content: c, family: s.fontFamily, size: s.fontSize, color: s.color};
    }
    return null;
  };
  const build = (el, inCar) => {
    if (consumed.has(el)) return null;
    const tag = el.tagName.toLowerCase();
    const cs = getComputedStyle(el);
    const cls = typeof el.className === 'string' ? el.className : (el.className && el.className.baseVal) || '';
    if (el !== root) {
      if (cs.display === 'none' || cs.visibility === 'hidden') return null;
      if (!inCar && parseFloat(cs.opacity) === 0) return null;
      const q = el.getBoundingClientRect();
      if (q.width < 1 || q.height < 1) return null;
    }
    const r = el.getBoundingClientRect();
    const car = !inCar && CAROUSEL.test(cls);
    const n = {
      tag, cls: cls.slice(0, 200), id: el.id || '',
      box: [r1(r.left - rb.left), r1(r.top - rb.top), r1(r.width), r1(r.height)],
      st: {display: cs.display, position: cs.position, fd: cs.flexDirection, fs: cs.fontSize, fw: cs.fontWeight,
           ff: cs.fontFamily, lh: cs.lineHeight, color: cs.color, bg: cs.backgroundColor, bgimg: bgUrl(cs.backgroundImage),
           grad: cs.backgroundImage.includes('gradient') ? cs.backgroundImage : '', bgsize: cs.backgroundSize,
           bgpos: cs.backgroundPosition, radius: cs.borderTopLeftRadius, bw: cs.borderTopWidth, bs: cs.borderTopStyle,
           bc: cs.borderTopColor, shadow: cs.boxShadow, ta: cs.textAlign, tt: cs.textTransform,
           pt: cs.paddingTop, pr: cs.paddingRight, pb: cs.paddingBottom, pl: cs.paddingLeft,
           ls: cs.letterSpacing, of: cs.objectFit, op: cs.objectPosition, opacity: cs.opacity},
      kids: [], carousel: car,
    };
    if (el.matches('a[href]')) n.href = el.getAttribute('href');
    if (tag === 'svg') { n.svg = el.outerHTML.slice(0, 40000); return n; }
    if (tag === 'img') { n.img = {src: abs(el.currentSrc || el.src || el.getAttribute('data-src')), alt: el.alt || '', nw: el.naturalWidth, nh: el.naturalHeight}; return n; }
    if (tag === 'iframe') { n.iframe = abs(el.src || el.getAttribute('data-src')); return n; }
    if (tag === 'video') { n.video = abs(el.currentSrc || el.src || (el.querySelector('source') || {}).src || ''); n.poster = el.poster ? abs(el.poster) : ''; return n; }
    if (tag === 'form') {
      n.form = [...el.querySelectorAll('input,select,textarea')].filter(x => x.type !== 'hidden' && x.type !== 'submit')
        .map(x => ({type: x.type || x.tagName.toLowerCase(), name: x.name || '', placeholder: x.placeholder || '',
                    required: !!x.required, label: x.labels && x.labels[0] ? norm(x.labels[0].textContent) : ''}));
      const sb = el.querySelector('[type=submit],button');
      n.submit = sb ? norm(sb.value || sb.textContent) : '';
      return n;
    }
    if (tag === 'details') {
      const s = el.querySelector('summary');
      const body = el.cloneNode(true); const bs = body.querySelector('summary'); if (bs) bs.remove();
      document.body.appendChild(body); body.style.display = 'block'; body.open = true;
      n.acc = {title: s ? norm(s.textContent) : '', html: blockHtml(body)}; body.remove();
      return n;
    }
    if (el.hasAttribute('aria-expanded') && el.getAttribute('aria-controls') && !el.closest('[role=tablist]')) {
      const p = document.getElementById(el.getAttribute('aria-controls'));
      if (p) { consumed.add(p); n.acc = {title: norm(el.textContent), html: blockHtml(p), open: el.getAttribute('aria-expanded') === 'true'}; return n; }
    }
    if (el.getAttribute('role') === 'tablist') {
      n.tabs = [...el.querySelectorAll('[role=tab]')].map(t => {
        const p = document.getElementById(t.getAttribute('aria-controls') || '');
        if (p) consumed.add(p);
        return {title: norm(t.textContent), html: p ? blockHtml(p) : ''};
      });
      return n;
    }
    const icon = pseudoIcon(el);
    if (icon && !norm(el.textContent)) n.icon = icon;
    if ((tag === 'ul' || tag === 'ol') && [...el.children].every(li => li.tagName === 'LI' && isTextBlock(li))) {
      n.list = {ordered: tag === 'ol', items: [...el.children].map(li => inlineHtml(li))};
      n.links = [...el.querySelectorAll('a')].length;
      return n;
    }
    if (TEXTTAG.test(el.tagName) && isTextBlock(el)) {
      n.text = norm(el.textContent);
      n.html = inlineHtml(el);
      const rg = document.createRange(); rg.selectNodeContents(el);
      const ys = []; for (const q of rg.getClientRects()) { if (q.width >= 1 && !ys.some(y => Math.abs(y - q.top) < 4)) ys.push(q.top); }
      n.lines = ys.length;
      const tb = rg.getBoundingClientRect();     // real ink extent of the text (a block <h2> is 100% wide)
      if (tb.width >= 1) n.tbox = [r1(tb.left - rb.left), r1(tb.top - rb.top), r1(tb.width), r1(tb.height)];
      if (icon) n.icon = icon;
      return n;
    }
    for (const c of el.children) {
      if (SKIP.has(c.tagName)) continue;
      const k = build(c, inCar || car);
      if (k) n.kids.push(k);
    }
    // loose text directly inside a container with block children
    let loose = ''; for (const c of el.childNodes) if (c.nodeType === 3) loose += c.nodeValue;
    if (norm(loose) && n.kids.length) n.loose = norm(loose);
    return n;
  };
  const tree = build(root, false);
  let eff = 'rgba(0, 0, 0, 0)'; let a = root;
  while (a) { const c = getComputedStyle(a).backgroundColor; if (c && c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') { eff = c; break; } a = a.parentElement; }
  return {tree, root: {w: r1(rb.width), h: r1(rb.height), effectiveBackground: eff}, viewport: {w: innerWidth, h: innerHeight},
          title: document.title};
}
"""


def capture_tree(browser, url, sel, vp, hide=None):
    from playwright.sync_api import TimeoutError as PWTimeout
    ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, device_scale_factor=1,
                              reduced_motion="reduce", ignore_https_errors=True)
    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except PWTimeout:
            pass
        page.add_style_tag(content=sp.FREEZE_CSS)
        y = 0
        for _ in range(60):
            if y > page.evaluate("document.documentElement.scrollHeight"):
                break
            page.evaluate(f"window.scrollTo(0,{y})")
            page.wait_for_timeout(100)
            y += int(vp[1] * 0.8)
        page.evaluate("window.scrollTo(0,0)")
        settle = page.evaluate(sp.JS_SETTLE, {"sel": sel})
        if settle.get("error"):
            return {"error": f"{settle['error']} ({sel}) at {vp[0]}px"}
        page.evaluate(sp.JS_HIDE_OVERLAYS, {"sel": sel, "extra": hide or []})
        return page.evaluate(JS_TREE, {"sel": sel})
    finally:
        ctx.close()


# ----------------------------------------------------------------------------- tree helpers

def pxv(v):
    return sp.px(v) or 0.0


def is_painted(n):
    st = n["st"]
    c = sp.parse_color(st.get("bg"))
    if c and c[3] > 0.02:
        return True
    if st.get("bgimg") or st.get("grad"):
        return True
    if pxv(st.get("bw")) > 0 and st.get("bs") not in ("none", "hidden"):
        return True
    return st.get("shadow") not in (None, "", "none")


def is_media(n):
    return any(k in n for k in ("img", "svg", "video", "iframe", "icon")) and not n.get("text")


def is_leaf(n):
    return not n["kids"] or any(k in n for k in ("text", "img", "svg", "video", "iframe", "form", "acc", "tabs", "list"))


def leaves(n):
    if is_leaf(n):
        return [n]
    out = []
    for k in n["kids"]:
        out.extend(leaves(k))
    return out


def unwrap(n):
    while (not is_leaf(n) and not is_painted(n) and len(n["kids"]) == 1 and not n.get("carousel")
           and not n.get("loose") and n["st"]["position"] not in ("absolute", "fixed")):
        n = n["kids"][0]
    return n


def blocks(n):
    out = []
    for k in n["kids"]:
        if k["st"]["position"] in ("absolute", "fixed") and not leaves_with_content(k):
            continue    # pure decoration layer (overlay, shape) — handled as notes
        out.append(unwrap(k))
    return out


def leaves_with_content(n):
    return [l for l in leaves(n) if l.get("text") or is_media(l) or l.get("form") or l.get("list")]


def ebox(n):
    """Effective box: for a text block the ink extent, otherwise the element box."""
    return n.get("tbox") or n["box"]


def bands(items):
    items = sorted(items, key=lambda n: (n["box"][1], ebox(n)[0]))
    out = []
    for it in items:
        y0, y1 = it["box"][1], it["box"][1] + it["box"][3]
        placed = False
        for b in out:
            by0, by1 = b["y0"], b["y1"]
            ov = min(y1, by1) - max(y0, by0)
            if ov > 0.3 * min(y1 - y0, by1 - by0, 1e9) and ov > 2:
                b["items"].append(it)
                b["y0"], b["y1"] = min(by0, y0), max(by1, y1)
                placed = True
                break
        if not placed:
            out.append({"y0": y0, "y1": y1, "items": [it]})
    result = []
    for b in out:
        items = sorted(b["items"], key=lambda n: ebox(n)[0])
        # items of one band that overlap horizontally are stacked in the same column (e.g. title + "see all"
        # on the left of a tall list): wrap them in a synthetic column instead of making each one a column
        cols = []
        for it in items:
            x0, x1 = it["box"][0], it["box"][0] + it["box"][2]
            hit = next((c for c in cols if min(x1, c["x1"]) - max(x0, c["x0"]) > 2), None)
            if hit:
                hit["items"].append(it)
                hit["x0"], hit["x1"] = min(hit["x0"], x0), max(hit["x1"], x1)
            else:
                cols.append({"x0": x0, "x1": x1, "items": [it]})
        if len(cols) == 1:
            # everything is stacked in one column: these are consecutive vertical lines, not a row
            for it in sorted(items, key=lambda n: n["box"][1]):
                result.append([it])
            continue
        row = []
        for c in cols:
            if len(c["items"]) == 1:
                row.append(c["items"][0])
            else:
                row.append(synthetic_column(c["items"]))
        result.append(row)
    return result


def synthetic_column(items):
    items = sorted(items, key=lambda n: n["box"][1])
    x0 = min(i["box"][0] for i in items)
    y0 = min(i["box"][1] for i in items)
    x1 = max(i["box"][0] + i["box"][2] for i in items)
    y1 = max(i["box"][1] + i["box"][3] for i in items)
    st = {"display": "block", "position": "static", "fd": "column", "bg": "rgba(0, 0, 0, 0)", "bgimg": "", "grad": "",
          "bw": "0px", "bs": "none", "bc": "", "shadow": "none", "radius": "0px", "pt": "0px", "pr": "0px", "pb": "0px",
          "pl": "0px", "ta": items[0]["st"].get("ta", "left"), "color": items[0]["st"].get("color"), "fs": "", "fw": "",
          "ff": "", "lh": "", "tt": "", "ls": "", "of": "", "op": "", "opacity": "1", "bgsize": "", "bgpos": ""}
    return {"tag": "div", "cls": "", "id": "", "box": [x0, y0, x1 - x0, y1 - y0], "st": st, "kids": items,
            "carousel": False, "synthetic": True}


def fingerprint(n):
    parts = []
    for l in leaves(n):
        if l.get("text"):
            parts.append(l["text"][:30].lower())
        elif l.get("img"):
            parts.append(sp.Path(l["img"]["src"].split("?")[0]).name.lower() if l["img"]["src"] else "img")
        elif l.get("svg"):
            parts.append("svg")
    return "|".join(parts)[:200]


def shadow_depth(shadow):
    """Map a CSS box-shadow to Flatsome's depth 1..5 (box-shadow-1 .. box-shadow-5)."""
    nums = [float(v) for v in re.findall(r"(-?[\d.]+)px", shadow or "")]
    blur = nums[2] if len(nums) > 2 else 0
    return max(1, min(5, int(blur // 6) + 1))


def hexc(v):
    c = sp.parse_color(v)
    if not c:
        return ""
    if c[3] < 0.999:
        return f"rgba({int(c[0])}, {int(c[1])}, {int(c[2])}, {round(c[3], 2)})"
    return "#{:02x}{:02x}{:02x}".format(*(int(round(x)) for x in c[:3]))


def luminance(v):
    c = sp.parse_color(v)
    if not c:
        return 0.0
    return (0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]) / 255.0


SOCIAL = {"facebook.com": "facebook", "fb.com": "facebook", "instagram.com": "instagram", "tiktok.com": "tiktok",
          "youtube.com": "youtube", "youtu.be": "youtube", "linkedin.com": "linkedin", "twitter.com": "twitter",
          "x.com": "x", "pinterest.": "pinterest", "t.me": "telegram", "zalo.me": None}


def social_of(href):
    for k, v in SOCIAL.items():
        if k in (href or ""):
            return v or "other"
    return None


# ----------------------------------------------------------------------------- classification -> blueprint

class Converter:
    def __init__(self, desk, mob=None, tab=None, name="section"):
        self.desk, self.mob, self.tab = desk, mob, tab
        self.assets = []
        self.notes = []
        self.name = name
        self._mob_index = self._index(mob["tree"]) if mob else {}
        self._tab_index = self._index(tab["tree"]) if tab else {}

    # -- responsive mapping
    def _index(self, tree):
        idx = {}

        def walk(n, parent_w):
            fp = fingerprint(n)
            if fp and fp not in idx:
                idx[fp] = (n, parent_w)
            inner = n["box"][2] - pxv(n["st"].get("pl")) - pxv(n["st"].get("pr"))
            for k in n["kids"]:
                walk(k, inner)
        walk(tree, tree["box"][2])
        return idx

    def span_other(self, item, idx, container_w):
        """Span at another breakpoint, measured against the item's own container there."""
        hit = idx.get(fingerprint(item))
        if not hit:
            return None
        n, parent_w = hit
        ratio = n["box"][2] / max(1.0, parent_w or container_w)
        if ratio >= 0.9:
            return 12
        return max(1, min(12, round(ratio * 12 + 0.25)))

    # -- assets
    def asset(self, kind, src="", svg="", alt=""):
        key = f"{kind}-{len(self.assets) + 1}"
        if src:
            base = re.sub(r"[^a-z0-9._-]+", "-", Path(src.split("?")[0]).name.lower())[:60]
            key += "-" + base.rsplit(".", 1)[0] if base else ""
        self.assets.append({"key": key, "kind": kind, "url": src, "svg": svg, "alt": alt})
        return "{{asset:%s}}" % key

    def media_ref(self, m):
        if m.get("img"):
            return self.asset("img", src=m["img"]["src"], alt=m["img"].get("alt", ""))
        if m.get("svg"):
            return self.asset("svg", svg=m["svg"])
        if m.get("icon"):
            self.notes.append(f"Icon-font glyph {m['icon']['content']} ({m['icon']['family']}): export it as SVG "
                              "and upload it; placeholder used.")
            return self.asset("iconfont", alt=m["icon"]["content"])
        if m["st"].get("bgimg"):
            return self.asset("bg", src=m["st"]["bgimg"])
        return ""

    # -- classification
    def classify(self, b):
        if b.get("acc"):
            return "acc_item"
        if b.get("tabs"):
            return "tabs"
        if b.get("form") is not None and "form" in b:
            return "form"
        if b.get("iframe"):
            return "video" if re.search(r"youtube|vimeo", b["iframe"]) else "embed"
        if b.get("video"):
            return "video"
        if b.get("list") is not None and "list" in b:
            socials = [social_of(x) for x in re.findall(r'href="([^"]+)"', " ".join(b["list"]["items"]))]
            if socials and all(socials):
                return "follow"
            return "list"
        if b.get("text"):
            return "button" if self.is_button(b) else "text"
        if b.get("img") or b.get("svg") or b.get("icon"):
            return "image"
        if not b["kids"]:
            w, h = b["box"][2], b["box"][3]
            if is_painted(b) and (h <= 6 or w <= 6):
                return "divider"
            if b["st"].get("bgimg"):
                return "image"
            return "decor"
        if b.get("carousel"):
            return "slider"
        L = leaves_with_content(b)
        if len(L) >= 2 and all(l.get("acc") for l in L):
            return "accordion"
        links = [l for l in L if l.get("href") is not None or l["tag"] == "a"]
        if L and len(links) == len(L) and all(social_of(l.get("href")) for l in links) and len(L) >= 2:
            return "follow"
        if self.is_banner(b, L):
            return "banner"
        if self.is_button_container(b, L):
            return "button"
        if self.has_grid(b):
            return "layout"
        media = [l for l in L if is_media(l) or (not l["kids"] and l["st"].get("bgimg"))]
        texts = [l for l in L if l.get("text")]
        if media and texts and len(L) <= 10:
            m = min(media, key=lambda x: (x["box"][1], x["box"][0]))
            mw, mh = m["box"][2], m["box"][3]
            card_like = is_painted(b) or b.get("href") is not None or b["box"][2] <= 520
            if card_like and (mw >= 0.6 * b["box"][2] or (mw >= 0.35 * b["box"][2] and mh >= 120)):
                return "image_box"      # a big unpainted media|text split is a Row with 2 Cols, not an Image Box
            if mw <= 160 and mh <= 160:
                return "featured_box"
        if L and all(self.is_small_inline(l, b) for l in L) and len(bands(blocks(b))) == 1 and len(L) >= 2:
            return "stack"
        return "layout"

    def is_button(self, n):
        if len(n.get("text", "")) > 45 or n.get("lines", 1) > 2:
            return False
        if n["tag"] in ("button",) or re.search(r"\b(btn|button)\b", n["cls"]):
            return True
        return n["tag"] == "a" and is_painted(n)

    def is_button_container(self, b, L):
        if len(L) != 1 or not L[0].get("text"):
            return False
        t = L[0]
        return (b["tag"] in ("a", "button") or re.search(r"\b(btn|button)\b", b["cls"])) and is_painted(b) \
            and len(t["text"]) <= 45 and b["box"][3] <= 90

    def is_small_inline(self, l, b):
        e = ebox(l)
        return e[3] <= 90 and e[2] <= 0.45 * b["box"][2]

    def has_grid(self, b):
        for band in bands(blocks(b)):
            if len([x for x in band if len(leaves_with_content(x)) >= 2]) >= 2:
                return True
            if len(band) >= 3:
                return True
        return False

    def is_banner(self, b, L):
        bg = b["st"].get("bgimg")
        cover = None
        if not bg:
            for k in b["kids"]:
                kk = unwrap(k)
                if kk.get("img") and kk["box"][2] >= 0.85 * b["box"][2] and kk["box"][3] >= 0.85 * b["box"][3]:
                    cover = kk
                    break
        if not (bg or cover):
            return False
        texts = [l for l in L if l.get("text")]
        return bool(texts) and b["box"][3] >= 150

    # -- builders (blueprint nodes)
    def node_for(self, b, cw):
        kind = self.classify(b)
        return getattr(self, "bp_" + kind)(b, cw)

    def content_of(self, b, cw, skip_media=None):
        """Emit children of a container as a flat content list (+ nested rows for grids).
        skip_media: the icon/image already carried by a featured_box / image_box attribute."""
        def only_media(x):
            lw = leaves_with_content(x)
            return skip_media is not None and lw and all(l is skip_media for l in lw)
        out = []
        bl = [x for x in blocks(b) if not only_media(x)]
        dyn = self.dynamic_list([x for x in bl if not x.get("text")])
        if dyn:
            items = [x for x in bl if not x.get("text")]
            head = [x for x in bl if x.get("text")]
            out.extend(self.node_for(x, cw) for x in sorted(head, key=lambda n: n["box"][1]) if x["box"][1] < items[0]["box"][1])
            out.append(self.bp_dynamic(dyn, items, cw))
            out.extend(self.node_for(x, cw) for x in head if x["box"][1] > items[-1]["box"][1])
            return self.merge_text(out)
        for band in self.merge_grid_bands(bands(bl)):
            band = [x for x in band if not only_media(x)]
            if not band:
                continue
            if len(band) == 1:
                x = band[0]
                if self.classify(x) == "layout" and not is_painted(x):
                    out.extend(self.content_of(x, cw, skip_media))
                else:
                    out.append(self.node_for(x, cw))
            elif all(self.is_small_inline(x, b) for x in band) and all(self.classify(x) in ("button", "image", "text") for x in band) \
                    and (max(ebox(x)[0] + ebox(x)[2] for x in band) - min(ebox(x)[0] for x in band) <= 0.6 * b["box"][2]
                         or all(self.classify(x) == "button" for x in band)):
                out.append(self.bp_stack_items(band, b))
            else:
                out.append(self.bp_row(band, cw))
        return self.merge_text(out)

    def merge_grid_bands(self, bl):
        """A 2x2 / 4x2 grid is ONE [row] whose columns wrap, not one row per visual line."""
        out = []
        for band in bl:
            prev = out[-1] if out else None
            if (prev and len(band) >= 2 and len(prev) % len(band) == 0
                    and all(abs(band[i]["box"][0] - prev[i]["box"][0]) <= 4 and abs(band[i]["box"][2] - prev[i]["box"][2]) <= 4
                            for i in range(len(band)))
                    and self.classify(band[0]) == self.classify(prev[0])):
                prev.extend(band)
            else:
                out.append(list(band))
        return out

    def merge_text(self, nodes):
        out = []
        for n in nodes:
            if n["type"] == "text" and out and out[-1]["type"] == "text":
                out[-1]["html"] += "\n" + n["html"]
            else:
                out.append(n)
        return out

    def bp_text(self, b, cw):
        tag = b["tag"] if re.fullmatch(r"h[1-6]", b["tag"]) else "p"
        if b["tag"] in ("li",):
            tag = "p"
        style = []
        ta = b["st"].get("ta")
        if ta in ("center", "right", "-webkit-center"):
            style.append(f"text-align: {'center' if 'center' in ta else 'right'};")
        s = f' style="{" ".join(style)}"' if style else ""
        return {"type": "text", "html": f"<{tag}{s}>{b['html']}</{tag}>",
                "measured": {"font_size": b["st"]["fs"], "weight": b["st"]["fw"], "color": hexc(b["st"]["color"])}}

    def bp_list(self, b, cw):
        t = "ol" if b["list"]["ordered"] else "ul"
        return {"type": "text", "html": f"<{t}>" + "".join(f"<li>{i}</li>" for i in b["list"]["items"]) + f"</{t}>"}

    def bp_button(self, b, cw):
        t = b if b.get("text") else leaves_with_content(b)[0]
        st = b["st"]
        bgc = sp.parse_color(st.get("bg"))
        has_bg = bool(bgc and bgc[3] > 0.05) or bool(st.get("grad"))
        has_border = pxv(st.get("bw")) > 0 and st.get("bs") not in ("none", "hidden")
        attrs = {"text": t["text"], "link": b.get("href") or t.get("href") or "#"}
        if not has_bg and has_border:
            attrs["style"] = "outline"
        elif not has_bg and not has_border:
            attrs["style"] = "link"
        if pxv(st.get("radius")) > 0:
            attrs["radius"] = str(int(round(pxv(st.get("radius")))))
        tt = t["st"].get("tt")
        if tt != "uppercase":
            attrs["letter_case"] = "lowercase"       # Flatsome: 'lowercase' class = text-transform:none
        if has_bg and luminance(st.get("bg")) > 0.9:
            attrs["color"] = "white"
        pad = [pxv(st.get(k)) for k in ("pt", "pr", "pb", "pl")]
        if any(pad):
            attrs["padding"] = " ".join(sp.fmt_px(p) for p in pad)
        return {"type": "button", "attrs": attrs,
                "measured": {"bg": hexc(st.get("bg")), "color": hexc(t["st"]["color"]), "font_size": t["st"]["fs"],
                             "border": f"{st.get('bw')} {st.get('bs')} {hexc(st.get('bc'))}"}}

    def bp_image(self, b, cw):
        ref = self.media_ref(b)
        w, h = b["box"][2], b["box"][3]
        attrs = {"id": ref}
        pct = round(w / max(1.0, cw) * 100)
        if pct < 98:
            attrs["width"] = str(pct)
        if b.get("img") and b["img"].get("nw"):
            natural = b["img"]["nh"] / max(1, b["img"]["nw"])
            if abs(natural - h / max(1.0, w)) > 0.02:
                attrs["height"] = f"{round(h / max(1.0, w) * 100, 2)}%"
        if b.get("href"):
            attrs["link"] = b["href"]
        return {"type": "image", "attrs": attrs, "measured": {"w": w, "h": h}}

    def bp_divider(self, b, cw):
        w, h = b["box"][2], b["box"][3]
        c = hexc(b["st"]["bg"]) or hexc(b["st"]["bc"])
        attrs = {"width": sp.fmt_px(w) if w < cw * 0.98 else "100%", "height": sp.fmt_px(min(w, h) if h > 6 else h), "color": c}
        return {"type": "divider", "attrs": attrs}

    def bp_decor(self, b, cw):
        self.notes.append(f"Decorative empty element {b['tag']}.{b['cls'][:40]} {b['box']} skipped — reproduce with "
                          "section/col background or scoped CSS if QA reports it missing.")
        return {"type": "noop"}

    def bp_video(self, b, cw):
        url = b.get("iframe") or b.get("video")
        return {"type": "video", "attrs": {"url": url, "height": f"{round(b['box'][3] / max(1, b['box'][2]) * 100, 2)}%"}}

    def bp_embed(self, b, cw):
        return {"type": "html", "reason": "third-party embed iframe (map / widget) has no native element",
                "html": f'<iframe src="{b["iframe"]}" width="100%" height="{int(b["box"][3])}" style="border:0" loading="lazy"></iframe>'}

    def bp_form(self, b, cw):
        self.notes.append("FORM: create a Contact Form 7 form with fields " +
                          ", ".join(f"{f['type']}:{f['name'] or f['placeholder'] or f['label']}{'*' if f['required'] else ''}"
                                    for f in b["form"]) + f" (submit: '{b.get('submit', '')}') and put its id below.")
        return {"type": "form", "fields": b["form"], "submit": b.get("submit", "")}

    def bp_follow(self, b, cw):
        hrefs = re.findall(r'href="([^"]+)"', " ".join(b["list"]["items"])) if b.get("list") else \
            [l.get("href") for l in leaves_with_content(b)]
        attrs = {"style": "outline"}
        for h in hrefs:
            k = social_of(h)
            if k and k != "other":
                attrs[k] = h
        return {"type": "follow", "attrs": attrs}

    def bp_acc_item(self, b, cw):
        return {"type": "accordion", "items": [b["acc"]]}

    def bp_accordion(self, b, cw):
        items = [l["acc"] for l in leaves_with_content(b)]
        attrs = {}
        opened = [i for i, it in enumerate(items, 1) if it.get("open")]
        if opened:
            attrs["auto_open"] = "true" if opened == [1] else ""
        return {"type": "accordion", "attrs": attrs, "items": items}

    def bp_tabs(self, b, cw):
        return {"type": "tabs", "attrs": {}, "items": b["tabs"]}

    def bp_stack_items(self, band, parent):
        eb = [ebox(x) for x in band]
        gaps = [eb[i + 1][0] - (eb[i][0] + eb[i][2]) for i in range(len(band) - 1)]
        g = max(0.0, sorted(gaps)[len(gaps) // 2]) if gaps else 0
        x0 = eb[0][0]
        x1 = eb[-1][0] + eb[-1][2]
        pc = parent["box"][0] + parent["box"][2] / 2
        dist = "center" if abs((x0 + x1) / 2 - pc) < 6 and x0 - parent["box"][0] > 10 else (
            "end" if parent["box"][0] + parent["box"][2] - x1 < 4 and x0 - parent["box"][0] > 10 else "start")
        attrs = {"direction": "row", "distribute": dist, "align": "center", "gap": f"{round(g / 16, 2):g}"}
        return {"type": "stack", "attrs": attrs, "children": [self.node_for(x, parent["box"][2]) for x in band]}

    def bp_stack(self, b, cw):
        return self.bp_stack_items(bands(blocks(b))[0], b)

    def bp_layout(self, b, cw):
        kids = self.content_of(b, b["box"][2])
        g = {"type": "group", "children": kids}
        if is_painted(b) and b["box"][2] < 0.97 * self.desk["root"]["w"]:
            g["painted"] = f"{b['tag']}.{b['cls'][:30]} bg {hexc(b['st']['bg'])}"
        return g

    # -- dynamic lists: a static copy of posts/products is an anti-pattern in Flatsome
    PRICE = re.compile(r"(\d[\d.,\s]*\s?(₫|đ|vnđ|vnd|\$|€|£)|(\$|€|£)\s?\d)", re.I)
    POSTURL = re.compile(r"/(19|20)\d{2}/\d{1,2}/|/blog/|/tin-tuc/|/news/|/bai-viet/|\?p=\d+", re.I)

    def signature(self, n):
        return tuple((l["tag"] if l.get("text") else ("img" if is_media(l) else "x")) for l in leaves_with_content(n))[:8]

    def dynamic_list(self, items):
        """>=3 sibling items with the same structure that are posts or products -> native dynamic element."""
        if len(items) < 3:
            return None
        sigs = [self.signature(x) for x in items]
        if len(set(sigs)) > 1 or not sigs[0]:
            return None
        texts = [" ".join(l.get("text", "") for l in leaves_with_content(x)) for x in items]
        hrefs = [" ".join(re.findall(r'href="([^"]+)"', " ".join(l.get("html", "") for l in leaves(x))) +
                          [l.get("href") or "" for l in leaves(x)]) for x in items]
        heads = all(any(re.fullmatch(r"h[1-6]", l["tag"]) for l in leaves_with_content(x)) for x in items)
        if sum(bool(self.PRICE.search(t)) for t in texts) >= len(items) - 1:
            return "products"
        if heads and sum(bool(self.POSTURL.search(h)) for h in hrefs) >= len(items) - 1:
            return "posts"
        return None

    def bp_dynamic(self, kind, items, cw):
        by_line = bands(items)
        cols = max(len(b) for b in by_line)
        has_img = any(is_media(l) for l in leaves_with_content(items[0]))
        if kind == "posts":
            attrs = {"style": "normal" if cols > 1 else "vertical", "columns": str(cols), "posts": str(len(items)),
                     "show_date": "text", "image_height": "56.25%" if has_img else "", "image_size": "medium" if has_img else "",
                     "show_category": "label", "excerpt": "visible", "comments": "false"}
            if not has_img:
                attrs["image_height"] = "0"
            self.notes.append(f"POST LIST detected ({len(items)} items, {cols} per row): emitted dynamic [blog_posts] — "
                              "set cat=/ids= to the right category; posts must exist in WordPress (import them, do not copy HTML).")
            return {"type": "blog_posts", "attrs": {k: v for k, v in attrs.items() if v != ""}}
        self.notes.append(f"PRODUCT LIST detected ({len(items)} items, {cols} per row): emitted dynamic [ux_products] — "
                          "products must exist in WooCommerce; set cat=/ids= and card style; never copy product cards as HTML.")
        return {"type": "products", "attrs": {"columns": str(cols), "products": str(len(items)), "type": "row"}}

    def bp_featured_box(self, b, cw):
        L = leaves_with_content(b)
        m = min([l for l in L if is_media(l) or l["st"].get("bgimg")], key=lambda x: (x["box"][1], x["box"][0]))
        texts = [l for l in L if l.get("text")]
        t0 = min(texts, key=lambda x: (x["box"][1], x["box"][0]))
        mb, tb = m["box"], t0["box"]
        if tb[0] >= mb[0] + mb[2] - 2 and min(mb[1] + mb[3], tb[1] + tb[3]) - max(mb[1], tb[1]) > 0:
            pos = "left"
        elif abs((mb[0] + mb[2] / 2) - (b["box"][0] + b["box"][2] / 2)) < 8:
            pos = "center"
        else:
            pos = "top"
        attrs = {"img": self.media_ref(m), "img_width": str(int(round(mb[2]))), "pos": pos}
        if m.get("svg"):
            attrs["inline_svg"] = "true"
        # icon background circle/square = painted wrapper around the icon
        holder = self._painted_holder(b, m)
        if holder is not None:
            attrs["icon_border"] = str(int(pxv(holder["st"]["bw"]))) if pxv(holder["st"]["bw"]) else "0"
            attrs["icon_color"] = hexc(holder["st"]["bg"]) or hexc(holder["st"]["bc"])
            attrs["img_width"] = str(int(round(holder["box"][2])))
        if b.get("href"):
            attrs["link"] = b["href"]
        text_w = cw - (mb[2] + 20 if pos == "left" else 0)
        content = self.content_of(b, text_w, skip_media=m)
        return {"type": "featured_box", "attrs": attrs, "children": content}

    def _painted_holder(self, b, m):
        def path(n, target, acc):
            if n is target:
                return acc
            for k in n["kids"]:
                r = path(k, target, acc + [n])
                if r:
                    return r
            return None
        p = path(b, m, []) or []
        for anc in reversed(p[1:]):
            if is_painted(anc) and anc["box"][2] <= m["box"][2] * 3 and anc["box"][2] < b["box"][2] * 0.6:
                return anc
        return None

    def bp_image_box(self, b, cw):
        L = leaves_with_content(b)
        m = min([l for l in L if is_media(l) or l["st"].get("bgimg")], key=lambda x: (x["box"][1], x["box"][0]))
        texts = [l for l in L if l.get("text")]
        mb = m["box"]
        tx0 = min(t["box"][0] for t in texts)
        ty0 = min(t["box"][1] for t in texts)
        ty1 = max(t["box"][1] + t["box"][3] for t in texts)
        attrs = {"img": self.media_ref(m)}
        if ty0 >= mb[1] + mb[3] - 2:
            attrs["text_pos"] = "bottom"
        elif tx0 >= mb[0] + mb[2] - 2:
            attrs["style"] = "vertical"
        else:
            attrs["style"] = "overlay"
            attrs["text_pos"] = "middle" if abs((ty0 + ty1) / 2 - (mb[1] + mb[3] / 2)) < mb[3] * 0.15 else "bottom"
        attrs["image_height"] = f"{round(mb[3] / max(1.0, mb[2]) * 100, 2)}%"
        if pxv(m["st"].get("radius")):
            attrs["image_radius"] = str(int(round(pxv(m["st"]["radius"]) / max(1.0, mb[2]) * 100)))
        tas = {t["st"]["ta"] for t in texts}
        attrs["text_align"] = "center" if tas <= {"center", "-webkit-center"} else ("right" if tas == {"right"} else "left")
        if attrs.get("text_pos") == "bottom" and not attrs.get("style"):
            pad_l = tx0 - b["box"][0]
            pad_t = ty0 - (mb[1] + mb[3])
            pad_b = b["box"][1] + b["box"][3] - ty1
            attrs["text_padding"] = f"{sp.fmt_px(max(0, pad_t))} {sp.fmt_px(max(0, pad_l))} {sp.fmt_px(max(0, pad_b))} {sp.fmt_px(max(0, pad_l))}"
        if is_painted(b):
            if sp.parse_color(b["st"]["bg"]) and sp.parse_color(b["st"]["bg"])[3] > 0.02:
                attrs["text_bg"] = hexc(b["st"]["bg"])
            if b["st"].get("shadow") not in (None, "", "none"):
                attrs["depth"] = str(shadow_depth(b["st"]["shadow"]))
        if b.get("href"):
            attrs["link"] = b["href"]
        content = self.content_of(b, cw, skip_media=m)
        return {"type": "image_box", "attrs": attrs, "children": content}

    def bp_banner(self, b, cw):
        L = leaves_with_content(b)
        cover = None
        bg = b["st"].get("bgimg")
        if not bg:
            for k in b["kids"]:
                kk = unwrap(k)
                if kk.get("img") and kk["box"][2] >= 0.85 * b["box"][2]:
                    cover = kk
                    break
        texts = [l for l in L if l is not cover]
        x0 = min(t["box"][0] for t in texts)
        x1 = max(t["box"][0] + t["box"][2] for t in texts)
        y0 = min(t["box"][1] for t in texts)
        y1 = max(t["box"][1] + t["box"][3] for t in texts)
        bw, bh = b["box"][2], b["box"][3]
        bx, by = b["box"][0], b["box"][1]
        width_pct = round((x1 - x0) / max(1.0, bw) * 100)
        cx = ((x0 + x1) / 2 - bx) / bw * 100
        cy = ((y0 + y1) / 2 - by) / bh * 100
        light = luminance(texts[0]["st"]["color"]) > 0.6
        attrs = {"height": sp.fmt_px(bh), "bg": self.asset("bg", src=bg) if bg else self.media_ref(cover),
                 "bg_pos": b["st"].get("bgpos", "50% 50%").replace("%", "%")}
        if b["st"].get("bg") and sp.parse_color(b["st"]["bg"]) and sp.parse_color(b["st"]["bg"])[3] > 0.02:
            attrs["bg_color"] = hexc(b["st"]["bg"])
        tas = {t["st"]["ta"] for t in texts if t.get("text")}
        tb_attrs = {"width": str(max(10, min(100, width_pct))), "position_x": str(int(round(cx))),
                    "position_y": str(int(round(cy))), "text_align": "center" if tas <= {"center"} else "left",
                    "text_color": "light" if light else "dark"}
        inner_root = {"kids": [k for k in b["kids"] if unwrap(k) is not cover], "box": b["box"], "st": b["st"], "cls": "", "tag": "div"}
        content = self.content_of(inner_root, x1 - x0)
        return {"type": "banner", "attrs": attrs, "children": [{"type": "text_box", "attrs": tb_attrs, "children": content}]}

    def bp_slider(self, b, cw):
        cells = [unwrap(k) for k in b["kids"]]
        while len(cells) == 1 and cells[0]["kids"]:
            cells = [unwrap(k) for k in cells[0]["kids"]]
        sw = round(cells[0]["box"][2] / max(1.0, b["box"][2]) * 100) if cells else 100
        attrs = {"slide_width": f"{sw}%" if sw < 99 else "", "bullets": "false", "arrows": "true", "nav_style": "circle",
                 "auto_slide": "false", "infinitive": "false"}
        self.notes.append("SLIDER: check REF autoplay/bullets/arrow style and set [ux_slider] options accordingly; "
                          "for product carousels use [ux_products type=\"slider\"] instead.")
        return {"type": "slider", "attrs": {k: v for k, v in attrs.items() if v != ""},
                "children": [self.node_for(c, c["box"][2]) for c in cells]}

    def bp_row(self, band, cw):
        eb = [ebox(x) for x in band]
        if len(band) >= 2:
            gaps = [eb[i + 1][0] - (eb[i][0] + eb[i][2]) for i in range(len(band) - 1)]
            gap = max(0.0, sorted(gaps)[len(gaps) // 2])
        else:
            gaps, gap = [], 30.0
        x0 = min(e[0] for e in eb)
        x1 = max(e[0] + e[2] for e in eb)
        W = x1 - x0
        widths = [e[2] for e in eb]
        # uniform grid (cards) -> width-based spans; irregular (title left / link right) -> start-based cells
        uniform = len(band) < 2 or (max(widths) - min(widths) <= 0.1 * max(widths) and
                                    (not gaps or max(gaps) - min(gaps) <= 10 or len(set(round(e[0]) for e in eb)) < len(eb)))
        cell_spans = None
        if not uniform:
            starts = [e[0] for e in eb]
            base = max(W, cw * 0.9)
            cell_spans = [max(1, round((starts[i + 1] - starts[i]) / base * 12)) for i in range(len(band) - 1)]
            last = 12 - sum(cell_spans) if W >= 0.85 * cw else max(1, round(widths[-1] / base * 12))
            cell_spans.append(max(1, last))
            gap = 30.0      # the empty space between irregular items is not a gutter
        attrs = {}
        if gap < 4:
            attrs["style"] = "collapse"
        elif gap < 10:
            attrs["style"] = "xsmall"
        elif gap < 25:
            attrs["style"] = "small"
        elif gap >= 45:
            attrs["style"] = "large"
        heights = [x["box"][3] for x in band]
        painted_cards = all(is_painted(x) for x in band)
        if painted_cards and max(heights) - min(heights) <= 2:
            attrs["v_align"] = "equal"
        elif max(heights) - min(heights) > 8:
            mids = [x["box"][1] + x["box"][3] / 2 for x in band]
            tops = [x["box"][1] for x in band]
            if max(mids) - min(mids) <= 4:
                attrs["v_align"] = "middle"
            elif max(tops) - min(tops) > 4:
                attrs["v_align"] = "bottom"
        cols = []
        total = 0
        for i, x in enumerate(band):
            if cell_spans:
                span = cell_spans[i]
            else:
                span = max(1, min(12, round((eb[i][2] + gap) / max(1.0, W + gap) * 12)))
            total += span
            col_attrs = {"span": str(span)}
            if cell_spans and i == len(band) - 1 and len(band) > 1 and abs((eb[i][0] + eb[i][2]) - x1) < 2 \
                    and eb[i][2] < 0.8 * (span / 12 * cw):
                col_attrs["align"] = "right"
            sm = self.span_other(x, self._mob_index, self.mob["root"]["w"]) if self.mob else None
            if sm and sm != 12:
                col_attrs["span__sm"] = str(sm)
            md = self.span_other(x, self._tab_index, self.tab["root"]["w"]) if self.tab else None
            if md and md != span:
                col_attrs["span__md"] = str(md)
            kind = self.classify(x)
            if is_painted(x) and kind in ("layout", "featured_box", "group"):
                st = x["st"]
                if sp.parse_color(st["bg"]) and sp.parse_color(st["bg"])[3] > 0.02:
                    col_attrs["bg_color"] = hexc(st["bg"])
                if pxv(st["radius"]):
                    col_attrs["bg_radius"] = str(int(round(pxv(st["radius"]))))
                if st.get("shadow") not in (None, "", "none"):
                    col_attrs["depth"] = str(shadow_depth(st["shadow"]))
                pad = [pxv(st.get(k)) for k in ("pt", "pr", "pb", "pl")]
                if any(pad):
                    col_attrs["padding"] = " ".join(sp.fmt_px(p) for p in pad)
                if pxv(st.get("bw")) and st.get("bs") not in ("none", "hidden"):
                    col_attrs["border"] = f"{sp.fmt_px(pxv(st['bw']))}"
                    col_attrs["border_color"] = hexc(st["bc"])
                    col_attrs["border_style"] = st["bs"]
                    col_attrs["border_radius"] = str(int(round(pxv(st['radius']))))
            texts = [l for l in leaves(x) if l.get("text")]
            if texts and all(t["st"]["ta"] in ("center", "-webkit-center") for t in texts):
                col_attrs["align"] = "center"
            elif texts and all(t["st"]["ta"] in ("right", "end", "-webkit-right") for t in texts):
                col_attrs["align"] = "right"
            inner_w = x["box"][2] - pxv(x["st"].get("pl")) - pxv(x["st"].get("pr"))
            if kind == "layout" or (kind == "featured_box" and False):
                children = self.content_of(x, inner_w)
            else:
                node = self.node_for(x, inner_w)
                children = node["children"] if node["type"] == "group" else [node]
            cols.append({"attrs": col_attrs, "children": children})
        if total < 12 and len(band) > 1:
            left = x0
            attrs["h_align"] = "center" if abs(left - (cw - W) / 2) < 10 else "left"
        return {"type": "row", "attrs": attrs, "cols": cols, "measured": {"content_width": W, "gap": gap}}


def build_section_blueprint(conv: Converter, data, cls):
    root = data["tree"]
    st = root["st"]
    attrs = {"class": cls, "label": cls}
    L = leaves_with_content(root)
    # Hero / promo with copy placed OVER a background image -> [ux_banner] + [text_box], not rows with huge padding
    if L and conv.is_banner(root, L):
        bl = blocks(root)
        positioned = any(x["st"]["position"] == "absolute" for x in bl) or any(
            x["st"]["position"] == "absolute" for x in root["kids"])
        centered = len(bl) == 1 and abs((bl[0]["box"][1] + bl[0]["box"][3] / 2) - root["box"][3] / 2) < root["box"][3] * 0.12
        if positioned or centered:
            banner = conv.bp_banner(root, root["box"][2])
            if conv.mob:
                banner["attrs"]["height__sm"] = sp.fmt_px(conv.mob["tree"]["box"][3])
            attrs["padding"] = "0px"
            return {"type": "section", "attrs": attrs, "children": [banner]}
    bgc = sp.parse_color(data["root"]["effectiveBackground"])
    if bgc and bgc[3] > 0.02 and luminance(data["root"]["effectiveBackground"]) < 0.995:
        attrs["bg_color"] = hexc(data["root"]["effectiveBackground"])
    if st.get("bgimg"):
        attrs["bg"] = conv.asset("bg", src=st["bgimg"])
        attrs["bg_pos"] = st.get("bgpos", "")
        attrs["bg_size"] = "original" if st.get("bgsize") == "auto" else ""
    top = min((c["box"][1] for c in L), default=0)
    bottom = max((c["box"][1] + c["box"][3] for c in L), default=root["box"][3])
    attrs["padding"] = sp.fmt_px(max(0.0, top))
    pad_b = root["box"][3] - bottom
    if abs(pad_b - top) > 2:
        conv.notes.append(f"Section padding-bottom in REF is {pad_b:.0f}px vs top {top:.0f}px. Flatsome [section padding] "
                          "is symmetric and columns add 30px bottom padding — let section_parity --fix measure the residual.")
    first_text = next((l for l in leaves(root) if l.get("text")), None)
    if first_text and luminance(first_text["st"]["color"]) > 0.7:
        attrs["dark"] = "true"
    if conv.mob:
        mtop = min((c["box"][1] for c in leaves_with_content(conv.mob["tree"])), default=0)
        if abs(mtop - top) > 2:
            attrs["padding__sm"] = sp.fmt_px(max(0.0, mtop))
    cw = root["box"][2]
    body = conv.content_of(root, cw)
    # group consecutive non-row content into [row][col span=12]
    rows, buf = [], []

    def flush():
        if buf:
            col_attrs = {"span": "12"}
            rows.append({"type": "row", "attrs": {}, "cols": [{"attrs": col_attrs, "children": list(buf)}]})
            buf.clear()
    def place(n):
        # grids/banners/sliders/dynamic lists are section-level [row]s; never wrap them in [row][col 12][row_inner]
        if n["type"] in ("row", "banner", "slider"):
            flush()
            rows.append(n)
        elif n["type"] == "group":
            if n.get("painted"):
                conv.notes.append(f"Painted wrapper {n['painted']} flattened at section level — if REF shows a box "
                                  "there, set it on the column (bg_color/bg_radius/depth/padding).")
            for k in n["children"]:
                place(k)
        elif n["type"] != "noop":
            buf.append(n)
    for n in body:
        place(n)
    flush()
    # row width: container vs full width
    for r in rows:
        if r["type"] != "row":
            continue
        W = r.get("measured", {}).get("content_width")
        g = r.get("measured", {}).get("gap", 30)
        if W is None:
            continue
        if W >= 0.97 * cw:
            r["attrs"]["width"] = "full-width"
        else:
            r["attrs"]["width"] = "custom"
            r["attrs"]["custom_width"] = sp.fmt_px(W + g)
    return {"type": "section", "attrs": attrs, "children": rows}


# ----------------------------------------------------------------------------- emitter

ROW_TAGS = ["row", "row_inner", "row_inner_1", "row_inner_2"]
COL_TAGS = ["col", "col_inner", "col_inner_1", "col_inner_2"]
STACK_TAGS = ["ux_stack", "ux_stack_inner", "ux_stack_inner_1", "ux_stack_inner_2", "ux_stack_inner_4"]


def attr_str(attrs):
    out = []
    for k, v in (attrs or {}).items():
        if v is None or v == "" or k.startswith("_"):
            continue
        v = str(v).replace('"', "&quot;").replace("[", "&#91;").replace("]", "&#93;")
        out.append(f'{k}="{v}"')
    return (" " + " ".join(out)) if out else ""


class Emitter:
    def __init__(self):
        self.errors = []

    def emit(self, node, row_depth=0, stack_depth=0, ind=0):
        t = node["type"]
        p = "  " * ind
        a = node.get("attrs", {})
        if t == "page":
            return "\n\n".join(self.emit(s, 0, 0, 0) for s in node["sections"])
        if t == "section":
            inner = "\n".join(self.emit(c, 0, 0, ind + 1) for c in node["children"])
            return f"{p}[section{attr_str(a)}]\n{inner}\n{p}[/section]"
        if t == "row":
            if row_depth >= len(ROW_TAGS):
                self.errors.append("row nesting deeper than Flatsome supports (row_inner_2) — simplify the layout")
                row_depth = len(ROW_TAGS) - 1
            rt, ct = ROW_TAGS[row_depth], COL_TAGS[row_depth]
            cols = []
            for c in node["cols"]:
                kids = "\n".join(self.emit(k, row_depth + 1, stack_depth, ind + 2) for k in c["children"])
                cols.append(f"{p}  [{ct}{attr_str(c.get('attrs'))}]\n{kids}\n{p}  [/{ct}]")
            return f"{p}[{rt}{attr_str(a)}]\n" + "\n".join(cols) + f"\n{p}[/{rt}]"
        if t == "group":
            return "\n".join(self.emit(k, row_depth, stack_depth, ind) for k in node["children"])
        if t == "text":
            return "\n".join(p + line for line in node["html"].splitlines())
        if t == "button":
            return f"{p}[button{attr_str(a)}]"
        if t == "image":
            return f"{p}[ux_image{attr_str(a)}]"
        if t == "divider":
            return f"{p}[divider{attr_str(a)}]"
        if t == "gap":
            return f"{p}[gap{attr_str(a)}]"
        if t == "video":
            return f"{p}[ux_video{attr_str(a)}]"
        if t == "follow":
            return f"{p}[follow{attr_str(a)}]"
        if t == "blog_posts":
            return f"{p}[blog_posts{attr_str(a)}]"
        if t == "products":
            return f"{p}[ux_products{attr_str(a)}]"
        if t == "form":
            return f'{p}[contact-form-7 id="{node.get("cf7_id", "CF7_FORM_ID")}" title="{node.get("title", "Contact form")}"]'
        if t in ("featured_box", "image_box", "text_box", "banner", "slider"):
            tag = {"featured_box": "featured_box", "image_box": "ux_image_box", "text_box": "text_box",
                   "banner": "ux_banner", "slider": "ux_slider"}[t]
            inner = "\n".join(self.emit(k, row_depth, stack_depth, ind + 1) for k in node.get("children", []))
            return f"{p}[{tag}{attr_str(a)}]\n{inner}\n{p}[/{tag}]"
        if t == "stack":
            st = STACK_TAGS[min(stack_depth, len(STACK_TAGS) - 1)]
            inner = "\n".join(self.emit(k, row_depth, stack_depth + 1, ind + 1) for k in node.get("children", []))
            return f"{p}[{st}{attr_str(a)}]\n{inner}\n{p}[/{st}]"
        if t == "accordion":
            items = "\n".join(f'{p}  [accordion-item{attr_str({"title": it["title"]})}]\n{p}    ' +
                              it.get("html", "").replace("\n", "\n" + p + "    ") + f"\n{p}  [/accordion-item]"
                              for it in node["items"])
            return f"{p}[accordion{attr_str(a)}]\n{items}\n{p}[/accordion]"
        if t == "tabs":
            items = "\n".join(f'{p}  [tab{attr_str({"title": it["title"]})}]\n{p}    ' +
                              it.get("html", "").replace("\n", "\n" + p + "    ") + f"\n{p}  [/tab]" for it in node["items"])
            return f"{p}[tabgroup{attr_str(a)}]\n{items}\n{p}[/tabgroup]"
        if t == "html":
            return (f"{p}[ux_html]\n{p}<!-- vcs-exception: {node.get('reason', 'no native element')} -->\n"
                    f"{p}{node['html']}\n{p}[/ux_html]")
        if t == "noop":
            return ""
        self.errors.append(f"unknown blueprint node type: {t}")
        return ""


def merge_accordions(node):
    """Consecutive single-item accordions (one per <details>) -> one [accordion]."""
    for key in ("children",):
        if key in node:
            out = []
            for k in node[key]:
                merge_accordions(k)
                if k["type"] == "accordion" and out and out[-1]["type"] == "accordion":
                    out[-1]["items"].extend(k["items"])
                else:
                    out.append(k)
            node[key] = out
    for c in node.get("cols", []):
        merge_accordions(c)
    for s in node.get("sections", []):
        merge_accordions(s)
    return node


def count_types(node, acc=None):
    acc = acc if acc is not None else {}
    t = node.get("type")
    if t:
        acc[t] = acc.get(t, 0) + 1
        if t == "accordion":
            acc["accordion_item"] = acc.get("accordion_item", 0) + len(node.get("items", []))
    for c in node.get("cols", []):
        acc["col"] = acc.get("col", 0) + 1
        for k in c["children"]:
            count_types(k, acc)
    for k in node.get("children", []) + node.get("sections", []):
        count_types(k, acc)
    return acc


# ----------------------------------------------------------------------------- commands

def parse_vp(s):
    return [(int(p.split("x")[0]), int(p.split("x")[1]) if "x" in p else 900) for p in s.split(",") if p.strip()]


def section_selectors(browser, url, sel, vp):
    """--split-sections: full-width visual bands inside the page root become one [section] each."""
    ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, ignore_https_errors=True)
    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        return page.evaluate(r"""(sel) => {
          const root = document.querySelector(sel); if (!root) return [];
          const W = root.getBoundingClientRect().width;
          const out = [];
          const visit = (el, depth) => {
            const kids = [...el.children].filter(c => { const r = c.getBoundingClientRect(); const cs = getComputedStyle(c);
              return r.height > 20 && cs.display !== 'none' && !['SCRIPT','STYLE','NOSCRIPT'].includes(c.tagName); });
            for (const c of kids) {
              const r = c.getBoundingClientRect();
              const full = r.width >= W * 0.97;
              const fullKids = [...c.children].filter(x => x.getBoundingClientRect().width >= W * 0.97 && x.getBoundingClientRect().height > 20);
              if (full && fullKids.length >= 2 && depth < 4 && !c.matches('section') ) { visit(c, depth + 1); continue; }
              if (!c.id) c.id = 'vcs-band-' + out.length;
              out.push('#' + CSS.escape(c.id));
            }
          };
          visit(root, 0);
          return out;
        }""", sel)
    finally:
        ctx.close()


def cmd_analyze(a):
    from playwright.sync_api import sync_playwright
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    vps = parse_vp(a.viewports)
    with sync_playwright() as pw:
        browser, channel = sp.launch_browser(pw)
        count = 1
        if a.split_sections:
            count = len(section_selectors(browser, a.ref_url, a.ref_selector, vps[0]))
            if not count:
                print(json.dumps({"status": "BLOCKED", "reason": f"no bands found under {a.ref_selector}"}))
                return 2
        sections, all_assets, notes = [], [], []
        for i in range(count):
            captures = {}
            for vp in vps:
                if a.split_sections:
                    data = capture_band(browser, a.ref_url, a.ref_selector, i, vp, a.hide)
                else:
                    data = capture_tree(browser, a.ref_url, a.ref_selector, vp, a.hide)
                if data.get("error"):
                    print(json.dumps({"status": "BLOCKED", "reason": data["error"]}, ensure_ascii=False))
                    return 2
                captures[vp[0]] = data
            desk = captures[vps[0][0]]
            mob = next((captures[w] for w, _ in vps if w < 550), None)
            tab = next((captures[w] for w, _ in vps if 550 <= w < 850), None)
            name = f"{a.class_prefix}{i + 1}" if a.split_sections else (a.section_class or f"{a.class_prefix}section")
            conv = Converter(desk, mob, tab, name)
            sec = build_section_blueprint(conv, desk, name)
            sections.append(sec)
            all_assets.extend(conv.assets)
            notes.extend(f"[{name}] {n}" for n in conv.notes)
        browser.close()
    page = merge_accordions({"type": "page", "sections": sections})
    blueprint = {"schema": "vcs-ux-blueprint-1", "source": {"url": a.ref_url, "selector": a.ref_selector,
                                                             "viewports": [list(v) for v in vps]},
                 "page": page, "assets": all_assets, "notes": notes,
                 "expected_counts": count_types(page)}
    assets_dir = out / "assets"
    assets_dir.mkdir(exist_ok=True)
    for asset in all_assets:
        if asset["svg"]:
            (assets_dir / f"{asset['key']}.svg").write_text(asset["svg"], encoding="utf-8")
            asset["file"] = f"assets/{asset['key']}.svg"
            asset["svg"] = ""
    (out / "blueprint.json").write_text(json.dumps(blueprint, indent=2, ensure_ascii=False), encoding="utf-8")
    code = emit_file(out / "blueprint.json", out / "ux-builder.txt")
    (out / "assets.json").write_text(json.dumps(all_assets, indent=2, ensure_ascii=False), encoding="utf-8")
    write_notes(out, blueprint)
    print(json.dumps({"status": "OK" if code == 0 else "EMIT_ERRORS", "sections": len(sections),
                      "expected_counts": blueprint["expected_counts"], "assets": len(all_assets),
                      "files": [str(out / "ux-builder.txt"), str(out / "blueprint.json"), str(out / "conversion-notes.md")]},
                     indent=2, ensure_ascii=False))
    return code


def capture_band(browser, url, page_sel, index, vp, hide):
    """Capture band #index of a page root at a given viewport (bands recomputed per viewport by order)."""
    from playwright.sync_api import TimeoutError as PWTimeout
    ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, device_scale_factor=1,
                              reduced_motion="reduce", ignore_https_errors=True)
    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        try:
            page.wait_for_load_state("networkidle", timeout=15000)
        except PWTimeout:
            pass
        page.add_style_tag(content=sp.FREEZE_CSS)
        ids = page.evaluate(r"""([sel, W0]) => {
          const root = document.querySelector(sel); if (!root) return [];
          const W = root.getBoundingClientRect().width; const out = [];
          const visit = (el, depth) => {
            for (const c of el.children) {
              const r = c.getBoundingClientRect(); const cs = getComputedStyle(c);
              if (r.height <= 20 || cs.display === 'none' || ['SCRIPT','STYLE','NOSCRIPT'].includes(c.tagName)) continue;
              const fullKids = [...c.children].filter(x => x.getBoundingClientRect().width >= W * 0.97 && x.getBoundingClientRect().height > 20);
              if (r.width >= W * 0.97 && fullKids.length >= 2 && depth < 4 && !c.matches('section')) { visit(c, depth + 1); continue; }
              c.setAttribute('data-vcs-band', out.length); out.push(out.length);
            }
          };
          visit(root, 0); return out;
        }""", [page_sel, vp[0]])
        if index >= len(ids):
            return {"error": f"band {index} not present at {vp[0]}px"}
        sel = f'[data-vcs-band="{index}"]'
        y = 0
        for _ in range(60):
            if y > page.evaluate("document.documentElement.scrollHeight"):
                break
            page.evaluate(f"window.scrollTo(0,{y})")
            page.wait_for_timeout(100)
            y += int(vp[1] * 0.8)
        page.evaluate("window.scrollTo(0,0)")
        page.evaluate(sp.JS_SETTLE, {"sel": sel})
        page.evaluate(sp.JS_HIDE_OVERLAYS, {"sel": sel, "extra": hide or []})
        return page.evaluate(JS_TREE, {"sel": sel})
    finally:
        ctx.close()


def emit_file(bp_path, out_path):
    bp = json.loads(Path(bp_path).read_text(encoding="utf-8"))
    page = bp["page"] if "page" in bp else bp
    if page.get("type") == "section":
        page = {"type": "page", "sections": [page]}
    merge_accordions(page)
    em = Emitter()
    text = em.emit(page)
    text = re.sub(r"\n\s*\n(?=\s*\[/)", "\n", text)
    Path(out_path).write_text(text.strip() + "\n", encoding="utf-8")
    if em.errors:
        print("\n".join("EMIT ERROR: " + e for e in em.errors), file=sys.stderr)
        return 1
    return 0


def write_notes(out, bp):
    L = ["# Conversion notes\n", f"Source: `{bp['source']['url']}` `{bp['source']['selector']}`\n",
         "## Expected native elements (lint_ux_builder.py --blueprint enforces these)\n"]
    for k, v in sorted(bp["expected_counts"].items()):
        if k not in ("page", "group", "text", "noop"):
            L.append(f"- {k}: {v}")
    L.append("\n## Assets to upload (Media Library), then run `ref_to_flatsome.py assets`\n")
    for a in bp["assets"]:
        L.append(f"- `{a['key']}` ({a['kind']}): {a.get('url') or a.get('file') or a.get('alt')}")
    L.append("\n## Decisions to confirm / manual steps\n")
    for n in bp["notes"] or ["(none)"]:
        L.append(f"- {n}")
    L.append("\n## Next\n\n1. Upload assets, map keys to attachment IDs in ids.json, run `assets`.\n"
             "2. Paste ux-builder.txt into the page (UX Builder > Edit page source, or post_content).\n"
             "3. `lint_ux_builder.py --file ux-builder-final.txt --blueprint blueprint.json` must PASS.\n"
             "4. Measure with `section_parity.py` and repair with `--fix` (spacing/typography residuals).\n")
    (out / "conversion-notes.md").write_text("\n".join(L), encoding="utf-8")


def cmd_emit(a):
    code = emit_file(a.blueprint, a.out)
    print(json.dumps({"status": "OK" if code == 0 else "EMIT_ERRORS", "out": a.out}))
    return code


def cmd_assets(a):
    text = Path(a.shortcode).read_text(encoding="utf-8")
    ids = json.loads(Path(a.ids).read_text(encoding="utf-8")) if a.ids else {}
    assets = {}
    if a.assets:
        assets = {x["key"]: x for x in json.loads(Path(a.assets).read_text(encoding="utf-8"))}
    missing = []

    def rep(m):
        key = m.group(1)
        if key in ids:
            return str(ids[key])
        if a.fallback_url and assets.get(key, {}).get("url"):
            return assets[key]["url"]
        missing.append(key)
        return m.group(0)
    out = re.sub(r"\{\{asset:([^}]+)\}\}", rep, text)
    dest = Path(a.out or a.shortcode.replace(".txt", "-final.txt"))
    dest.write_text(out, encoding="utf-8")
    print(json.dumps({"status": "OK" if not missing else "MISSING_ASSETS", "out": str(dest), "missing": missing}))
    return 0 if not missing else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    an = sub.add_parser("analyze")
    an.add_argument("--ref-url", required=True)
    an.add_argument("--ref-selector", required=True)
    an.add_argument("--out", required=True)
    an.add_argument("--viewports", default="1440x900,375x812")
    an.add_argument("--split-sections", action="store_true", help="treat --ref-selector as a page root; one [section] per full-width band")
    an.add_argument("--class-prefix", default="clone-")
    an.add_argument("--section-class", help="class for the single section (default clone-section)")
    an.add_argument("--hide", default="")
    em = sub.add_parser("emit")
    em.add_argument("--blueprint", required=True)
    em.add_argument("--out", required=True)
    asg = sub.add_parser("assets")
    asg.add_argument("--shortcode", required=True)
    asg.add_argument("--ids", help='{"img-1-hero": 123, ...} from `wp media import FILE --porcelain`')
    asg.add_argument("--assets", help="assets.json (needed for --fallback-url)")
    asg.add_argument("--fallback-url", action="store_true", help="use the REF URL when no ID is given (not for inline SVG icons)")
    asg.add_argument("--out")
    a = ap.parse_args(argv)
    if a.cmd == "analyze":
        a.hide = [s.strip() for s in a.hide.split(",") if s.strip()]
        return cmd_analyze(a)
    if a.cmd == "emit":
        return cmd_emit(a)
    return cmd_assets(a)


if __name__ == "__main__":
    sys.exit(main())
