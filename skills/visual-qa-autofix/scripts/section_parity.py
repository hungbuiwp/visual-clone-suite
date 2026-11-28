#!/usr/bin/env python3
"""
Section Parity Engine — Visual Clone Suite v11
==============================================

ONE command that answers two questions for a REF section and a DEV section:

  1. "Are they the same?"   -> deterministic gates, tolerance +/-2px by default
  2. "If not, what code makes them the same?" -> per-node fixes, VERIFIED by injecting
     the candidate CSS into the DEV page, re-measuring and keeping only what helps.

Why it exists (v10 problems it replaces):
  * the Node/Playwright scripts did not run on machines without `npm i playwright`,
    so the agent fell back to eyeballing screenshots;
  * gates were hand-written JSON files, so PASS could be self-declared;
  * pixel threshold 0.1 hid colour / weight / 1-2px errors;
  * missing REF elements were never reported;
  * failures were never mapped to a DOM node, a CSS property or a Flatsome owner;
  * padding / margin / gap / width never received a fix candidate.

REF sources:
  * live page   : --ref-url + --ref-selector        (full structural + raster diff)
  * Figma / PNG : --ref-image file.png               (raster diff mapped onto DEV nodes)

Requires: python -m pip install playwright opencv-python numpy pillow
Browser : bundled Playwright Chromium if installed, else the system Chrome / Edge.

Example:
  python section_parity.py \
     --ref-url https://example.com/ --ref-selector "#hero" \
     --dev-url https://example.local/ --dev-selector ".clone-hero" \
     --out .visual-clone/qa/hero --fix
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import time
from difflib import SequenceMatcher
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
import image_diff as idf  # noqa: E402  perceptual image comparison (visual gate)

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PRODUCER = "visual-clone-suite/section_parity@11.0"
SCHEMA = "vcs-parity-report-11"
GATES = ["capture_integrity", "structure", "geometry", "typography", "paint", "state", "raster"]
RASTER_ONLY_GATES = ["capture_integrity", "geometry_root", "raster"]

DEFAULTS = {
    "tol": 2.0,             # geometry tolerance in CSS px (user requirement: +/-2px)
    "font_tol": 0.5,        # font-size tolerance px
    "lh_tol": 1.0,          # line-height tolerance px
    "ls_tol": 0.2,          # letter-spacing tolerance px
    "color_de": 3.0,        # CIE76 delta-E; <=3 is visually indistinguishable
    "raster": {
        "live": {"thr": 16, "img_thr": 48, "shift": 2, "max_ratio": 0.002, "max_region_px": 80, "min_region_px": 6},
        "image": {"thr": 40, "img_thr": 64, "shift": 2, "max_ratio": 0.02, "max_region_px": 600, "min_region_px": 20},
    },
}

LAYOUT_PROPS = [
    "display", "position", "box-sizing", "width", "height", "min-height", "max-width", "min-width",
    "margin-top", "margin-right", "margin-bottom", "margin-left",
    "padding-top", "padding-right", "padding-bottom", "padding-left",
    "flex-direction", "flex-wrap", "flex-basis", "flex-grow", "flex-shrink", "justify-content", "align-items",
    "row-gap", "column-gap", "grid-template-columns", "order", "overflow-x", "overflow-y",
    "top", "right", "bottom", "left", "z-index", "transform", "float",
]
TYPO_PROPS = [
    "font-family", "font-size", "font-weight", "font-style", "line-height", "letter-spacing",
    "text-transform", "text-align", "text-decoration-line", "white-space", "color", "text-shadow",
]
PAINT_PROPS = [
    "background-color", "background-image", "background-size", "background-position",
    "border-top-width", "border-right-width", "border-bottom-width", "border-left-width",
    "border-top-style", "border-right-style", "border-bottom-style", "border-left-style",
    "border-top-color", "border-right-color", "border-bottom-color", "border-left-color",
    "border-top-left-radius", "border-top-right-radius", "border-bottom-right-radius", "border-bottom-left-radius",
    "box-shadow", "opacity", "object-fit", "object-position", "filter", "fill", "stroke",
]
ALL_PROPS = sorted(set(LAYOUT_PROPS + TYPO_PROPS + PAINT_PROPS))

FREEZE_CSS = """
*,*::before,*::after{animation-duration:0s!important;animation-delay:0s!important;
 transition-duration:0s!important;transition-delay:0s!important;caret-color:transparent!important}
html{scroll-behavior:auto!important}
[data-animate],[data-aos],.wow,.animate__animated,.aos-init,.elementor-invisible{
 opacity:1!important;visibility:visible!important;transform:none!important}
#wpadminbar{display:none!important} html{margin-top:0!important}
"""

JS_SETTLE = r"""
async ({sel}) => {
  const root = document.querySelector(sel);
  if (!root) return {error: 'ROOT_NOT_FOUND'};
  const imgs = [...root.querySelectorAll('img')];
  for (const img of imgs) {
    if (img.loading === 'lazy') img.loading = 'eager';
    const ds = img.getAttribute('data-src') || img.getAttribute('data-lazy-src');
    if (ds && (!img.getAttribute('src') || img.src.startsWith('data:'))) img.src = ds;
    const dss = img.getAttribute('data-srcset') || img.getAttribute('data-lazy-srcset');
    if (dss && !img.getAttribute('srcset')) img.srcset = dss;
  }
  for (const el of root.querySelectorAll('[data-bg],[data-bg-src]')) {
    const u = el.getAttribute('data-bg') || el.getAttribute('data-bg-src');
    if (u && getComputedStyle(el).backgroundImage === 'none') el.style.backgroundImage = `url("${u}")`;
  }
  const wait = ms => new Promise(r => setTimeout(r, ms));
  await Promise.race([
    Promise.all(imgs.map(i => i.complete ? 0 : new Promise(r => {
      i.addEventListener('load', r, {once: true}); i.addEventListener('error', r, {once: true});
    }))), wait(10000)]);
  await Promise.all(imgs.map(i => i.decode ? i.decode().catch(() => {}) : 0));
  const t0 = Date.now();
  while (Date.now() - t0 < 4000) {
    const pending = document.querySelectorAll(
      '[data-flickity-options]:not(.flickity-enabled),.slick-slider:not(.slick-initialized),.swiper:not(.swiper-initialized)').length;
    if (!pending) break;
    await wait(150);
  }
  if (document.fonts) await Promise.race([document.fonts.ready, wait(6000)]);
  // moving media is not a difference: videos stop on their first frame (or poster) on both sides
  for (const v of document.querySelectorAll('video')) {
    try { v.pause(); v.currentTime = 0; v.removeAttribute('autoplay'); } catch (e) {}
  }
  await wait(200);
  const broken = imgs.filter(i => i.complete && i.naturalWidth === 0 && i.getBoundingClientRect().width > 0)
                     .map(i => i.currentSrc || i.src).slice(0, 20);
  return {broken, fontsStatus: document.fonts ? document.fonts.status : 'n/a'};
}
"""

JS_QUALITY = r"""
({sel}) => {
  // Rendering quality that a screenshot diff sees only indirectly:
  //  - fonts: is the first family of font-family really used, or did the browser fall back? (canvas width test
  //    against two generic baselines, sample with Vietnamese diacritics; FontFace load errors)
  //  - images: shown larger than their pixels (blurry), or stretched (aspect ratio broken by object-fit: fill)
  //  - text contrast (WCAG 2.x relative luminance) against the nearest solid background; unknown over images
  const root = document.querySelector(sel);
  if (!root) return {error: 'ROOT_NOT_FOUND'};
  const rr = root.getBoundingClientRect();
  const box = el => { const b = el.getBoundingClientRect(); return [Math.round(b.left - rr.left), Math.round(b.top - rr.top), Math.round(b.width), Math.round(b.height)]; };
  const vis = el => { const b = el.getBoundingClientRect(), cs = getComputedStyle(el);
    return b.width > 0 && b.height > 0 && cs.visibility !== 'hidden' && cs.display !== 'none' && +cs.opacity > 0.05; };
  const ctx = document.createElement('canvas').getContext('2d');
  const SAMPLE = 'Hamburgefonstiv 0123 ẢÂĐƠƯ ộ ữ ầ ế — WMil';
  const width = f => { ctx.font = f; return ctx.measureText(SAMPLE).width; };
  const famCache = {};
  const usable = (fam, weight, style) => {
    const k = fam + '|' + weight + '|' + style;
    if (k in famCache) return famCache[k];
    const generic = /^(serif|sans-serif|monospace|cursive|fantasy|system-ui|ui-\w+|-apple-system|inherit|initial)$/i.test(fam);
    let ok = true;
    if (!generic) {
      ok = false;
      for (const base of ['monospace', 'serif', 'sans-serif']) {
        const pre = `${style} ${weight} 40px `;
        if (Math.abs(width(pre + `"${fam}", ${base}`) - width(pre + base)) > 0.5) { ok = true; break; }
      }
    }
    return famCache[k] = ok;
  };
  const failed = [];
  if (document.fonts) for (const f of document.fonts) if (f.status === 'error') failed.push(f.family.replace(/["']/g, ''));
  const fonts = {}, contrast = [];
  const lum = c => { const v = c / 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
  const parse = c => { const m = (c || '').match(/rgba?\(([^)]+)\)/); if (!m) return null;
    const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1]; };
  const L = c => 0.2126 * lum(c[0]) + 0.7152 * lum(c[1]) + 0.0722 * lum(c[2]);
  const bgOf = el => {     // first solid background up the tree; null when an image / gradient is under the text
    let layers = [];
    for (let e = el; e; e = e.parentElement) {
      const cs = getComputedStyle(e);
      if (cs.backgroundImage && cs.backgroundImage !== 'none') return null;
      const c = parse(cs.backgroundColor);
      if (c && c[3] > 0) { layers.push(c); if (c[3] >= 0.99) break; }
    }
    let out = [255, 255, 255];
    for (const c of layers.reverse()) out = out.map((v, i) => v * (1 - c[3]) + c[i] * c[3]);
    return out;
  };
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const seen = new Set();
  let n;
  while ((n = walker.nextNode()) && contrast.length < 400) {
    const t = n.textContent.replace(/\s+/g, ' ').trim();
    const el = n.parentElement;
    if (!t || !el || seen.has(el) || !vis(el)) continue;
    seen.add(el);
    const cs = getComputedStyle(el);
    const fam = (cs.fontFamily.split(',')[0] || '').trim().replace(/["']/g, '');
    const key = fam + '|' + cs.fontWeight + '|' + cs.fontStyle;
    if (!fonts[key]) fonts[key] = {family: fam, weight: cs.fontWeight, style: cs.fontStyle,
                                   available: usable(fam, cs.fontWeight, cs.fontStyle), failed: failed.includes(fam),
                                   sample: t.slice(0, 40), box: box(el), count: 0};
    fonts[key].count++;
    const fg = parse(cs.color), bg = bgOf(el);
    const size = parseFloat(cs.fontSize), bold = +cs.fontWeight >= 700;
    const large = size >= 24 || (bold && size >= 18.66);
    let ratio = null;
    if (fg && bg) {
      const f = fg.map((v, i) => i < 3 ? v * fg[3] + bg[i] * (1 - fg[3]) : 1);
      const a = L(f), b = L(bg);
      ratio = Math.round((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) * 100) / 100;
    }
    contrast.push({text: t.slice(0, 60), box: box(el), ratio, large, need: large ? 3 : 4.5});
  }
  const images = [];
  for (const img of root.querySelectorAll('img')) {
    if (!vis(img) || !img.naturalWidth) continue;
    const b = img.getBoundingClientRect(), cs = getComputedStyle(img);
    images.push({src: (img.currentSrc || img.src || '').split('?')[0].slice(-120), box: box(img),
                 nw: img.naturalWidth, nh: img.naturalHeight, rw: Math.round(b.width), rh: Math.round(b.height),
                 fit: cs.objectFit, svg: /\.svg($|#)/i.test(img.currentSrc || img.src || '')});
  }
  return {fonts: Object.values(fonts), contrast, images, dpr: window.devicePixelRatio};
}
"""

JS_HYGIENE = r"""
({sel}) => {
  // Basic UI defects that are wrong on ANY site (REF is checked the same way; the same defect on REF = intended):
  //  edge      text closer than 10px to the screen edge (no gutter)
  //  tight     text jammed against the edge of its own painted box (button, pill, card, banner)
  //  box_edge  a rounded / bordered / shadowed box touching the screen edge (its border or corner is cut)
  //  orphan    the last line of a heading / paragraph holds a single word
  //  justify   justified text in a narrow column (rivers of white space)
  //  small_text body text under 12px, line-height under 1.2 for multi-line body text
  // Elements are tagged data-vqa-hy="k" so the DOM snapshot can map them to fixable nodes.
  const root = document.querySelector(sel);
  if (!root) return {error: 'ROOT_NOT_FOUND'};
  const VW = document.documentElement.clientWidth, out = [];
  let tag = document.querySelectorAll('[data-vqa-hy]').length;
  const tagOf = el => { if (!el.hasAttribute('data-vqa-hy')) el.setAttribute('data-vqa-hy', String(++tag)); return el.getAttribute('data-vqa-hy'); };
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const px = v => parseFloat(v) || 0;
  const vis = (el, cs) => cs.display !== 'none' && cs.visibility !== 'hidden' && +cs.opacity > 0.05 && el.getBoundingClientRect().width > 1;
  const textRects = el => {
    const rs = [];
    for (const c of el.childNodes) if (c.nodeType === 3 && c.nodeValue.trim()) {
      const rg = document.createRange(); rg.selectNodeContents(c);
      for (const q of rg.getClientRects()) if (q.width > 1 && q.height > 1) rs.push(q);
    }
    return rs;
  };
  const union = rs => rs.reduce((a, q) => ({l: Math.min(a.l, q.left), t: Math.min(a.t, q.top), r: Math.max(a.r, q.right), b: Math.max(a.b, q.bottom)}),
                                {l: 1e9, t: 1e9, r: -1e9, b: -1e9});
  const transparent = c => !c || c === 'transparent' || /rgba\([^)]*,\s*0\)$/.test(c);
  const painted = (el, cs) => {
    if (el === document.body || el === document.documentElement) return false;
    if (cs.display === 'inline' || cs.display === 'contents') return false;
    const par = el.parentElement ? getComputedStyle(el.parentElement).backgroundColor : '';
    const hasBg = (!transparent(cs.backgroundColor) && cs.backgroundColor !== par) || cs.backgroundImage !== 'none';
    const hasBorder = ['Top', 'Right', 'Bottom', 'Left'].some(k => px(cs['border' + k + 'Width']) > 0 && !transparent(cs['border' + k + 'Color']));
    return hasBg || hasBorder || cs.boxShadow !== 'none';
  };
  const blockOf = el => {
    let b = el;
    while (b !== root && getComputedStyle(b).display.startsWith('inline') && getComputedStyle(b).display !== 'inline-block' && b.parentElement) b = b.parentElement;
    return b;
  };
  const seenEdge = new Set(), seenTight = new Set();
  for (const el of [root, ...root.querySelectorAll('*')]) {
    const cs = getComputedStyle(el);
    if (!vis(el, cs) || el.closest('[data-vqa-mask]')) continue;
    const rs = textRects(el);
    if (rs.length) {
      const u = union(rs), fs = px(cs.fontSize) || 16, text = norm(el.textContent).slice(0, 60);
      const blk = blockOf(el);
      // 1. gutter to the screen edge
      const gl = u.l, gr = VW - u.r;
      if ((gl < 10 || gr < 10) && u.r - u.l <= VW + 1 && !seenEdge.has(blk)) {
        seenEdge.add(blk);
        // pad the Flatsome column if it shares the text edge, else the text block itself
        let tgt = blk, a = blk;
        const bl = blk.getBoundingClientRect();
        while (a && a !== root.parentElement) {
          const b = a.getBoundingClientRect();
          if (Math.abs(b.left - bl.left) > 1.5 || Math.abs(b.right - bl.right) > 1.5) break;
          if (/\bcol-inner\b|\bsection-content\b|\bbanner-inner\b|\btext-box\b/.test(a.className || '')) { tgt = a; break; }
          a = a.parentElement;
        }
        const tc = getComputedStyle(tgt);
        out.push({type: 'edge', text, hy: tagOf(tgt), left: Math.round(gl), right: Math.round(gr),
                  pl: px(tc.paddingLeft), pr: px(tc.paddingRight), box: [u.l, u.t, u.r - u.l, u.b - u.t]});
      }
      // 2. text against the edge of its own painted box
      let p = blk;
      while (p && p !== root.parentElement && !painted(p, getComputedStyle(p))) p = p.parentElement;
      if (p && p !== root.parentElement && !seenTight.has(p)) {
        const pb = p.getBoundingClientRect(), pc = getComputedStyle(p);
        const fullBleed = pb.width >= VW - 2 && px(pc.borderTopLeftRadius) === 0 && px(pc.borderTopWidth) === 0;
        const big = pb.height > 4 * (u.b - u.t) + 80;          // a section / card: other content defines its padding
        if (!fullBleed && !big) {
          const il = u.l - pb.left - px(pc.borderLeftWidth), ir = pb.right - px(pc.borderRightWidth) - u.r;
          const it = u.t - pb.top - px(pc.borderTopWidth), ib = pb.bottom - px(pc.borderBottomWidth) - u.b;
          const needH = Math.max(8, 0.5 * fs), needV = Math.max(4, 0.25 * fs);
          if (Math.min(il, ir) < needH - 0.5 || Math.min(it, ib) < needV - 0.5) {
            seenTight.add(p);
            out.push({type: 'tight', text, hy: tagOf(p), insets: [Math.round(it), Math.round(ir), Math.round(ib), Math.round(il)],
                      need: [Math.ceil(needV), Math.ceil(needH)],
                      pad: [px(pc.paddingTop), px(pc.paddingRight), px(pc.paddingBottom), px(pc.paddingLeft)],
                      box: [pb.left, pb.top, pb.width, pb.height]});
          }
        }
      }
      const words = norm(el.textContent).split(' ');
      // 4. a single word alone on the last line (headings / paragraphs / list items)
      if (el === blk && words.length >= 4) {
        const tn = [...el.childNodes].reverse().find(c => c.nodeType === 3 && c.nodeValue.trim());
        if (tn) {
          const v = tn.nodeValue, end = v.replace(/\s+$/, '').length, st = v.slice(0, end).search(/\S+$/);
          const prevEnd = v.slice(0, Math.max(st, 0)).replace(/\s+$/, '').length, prevSt = v.slice(0, prevEnd).search(/\S+$/);
          if (st > 0 && prevSt >= 0) {
            const r1 = document.createRange(); r1.setStart(tn, st); r1.setEnd(tn, end);
            const r0 = document.createRange(); r0.setStart(tn, prevSt); r0.setEnd(tn, prevEnd);
            const a1 = r1.getClientRects()[0], a0 = r0.getClientRects()[0];
            if (a1 && a0 && a1.top > a0.top + a0.height * 0.5)
              out.push({type: 'orphan', text, hy: tagOf(el), word: v.slice(st, end), heading: /^H[1-6]$/.test(el.tagName) || fs >= 20,
                        lines: new Set(rs.map(q => Math.round(q.top / (0.6 * fs)))).size,
                        box: [a1.left, a1.top, a1.width, a1.height]});
          }
        }
      }
      // 5. justified text in a narrow column
      if (cs.textAlign === 'justify' && el === blk && el.getBoundingClientRect().width < 560 && words.length >= 12)
        out.push({type: 'justify', text, hy: tagOf(el), width: Math.round(el.getBoundingClientRect().width), box: [u.l, u.t, u.r - u.l, u.b - u.t]});
      // 6. readability: tiny body text, cramped line-height
      const lh = cs.lineHeight === 'normal' ? 1.2 * fs : px(cs.lineHeight);
      if (el === blk && words.length >= 6 && fs < 12)
        out.push({type: 'small_text', text, hy: tagOf(el), font: fs, box: [u.l, u.t, u.r - u.l, u.b - u.t]});
      else if (el === blk && words.length >= 12 && fs < 24 && lh / fs < 1.2 && u.b - u.t > 2.5 * fs)
        out.push({type: 'line_height', text, hy: tagOf(el), font: fs, lh: Math.round(lh * 10) / 10, box: [u.l, u.t, u.r - u.l, u.b - u.t]});
    }
    // 3. decorated box touching the screen edge (border / corner cut off)
    if (el !== root && painted(el, cs)) {
      const b = el.getBoundingClientRect();
      const deco = px(cs.borderTopLeftRadius) > 2 || px(cs.borderTopRightRadius) > 2 || px(cs.borderLeftWidth) > 0 ||
                   px(cs.borderRightWidth) > 0 || cs.boxShadow !== 'none';
      if (deco && b.width > 40 && b.height > 20 && b.width < VW * 1.02 && (b.left < 4 || VW - b.right < 4) && !el.querySelector('img,video,picture'))
        out.push({type: 'box_edge', text: norm(el.textContent).slice(0, 60), hy: tagOf(el), left: Math.round(b.left), right: Math.round(VW - b.right),
                  ml: px(cs.marginLeft), mr: px(cs.marginRight), box: [b.left, b.top, b.width, b.height]});
    }
  }

  // 7. content that spills out of its box (fixed-height section / banner): it runs into the next section
  // 8. overlap: text or a control drawn over other text / controls (also across sections)
  const live = el => !el.checkVisibility || el.checkVisibility({opacityProperty: true, visibilityProperty: true});
  const isControl = (el, cs) => /^(INPUT|SELECT|TEXTAREA|BUTTON)$/.test(el.tagName) || el.getAttribute('role') === 'button' ||
                                (painted(el, cs) && cs.display !== 'inline' && el.textContent.trim() &&
                                 el.getBoundingClientRect().height < 120 && el.getBoundingClientRect().width < VW * 0.9);
  const items = scope => {
    const res = [];
    for (const el of scope) {
      if (el.closest('[data-vqa-mask]')) continue;
      const cs = getComputedStyle(el);
      if (!vis(el, cs) || !live(el)) continue;
      if (isControl(el, cs)) { const b = el.getBoundingClientRect(); res.push({el, r: {l: b.left + 2, t: b.top + 2, r: b.right - 2, b: b.bottom - 2}, ctl: true}); }
      for (const q of textRects(el)) res.push({el, r: {l: q.left, t: q.top, r: q.right, b: q.bottom}, ctl: false});
    }
    return res;
  };
  const mine = items([root, ...root.querySelectorAll('*')]);
  const rb0 = root.getBoundingClientRect();
  // spill
  if (getComputedStyle(root).overflowY === 'visible' || getComputedStyle(root).overflowY === '') {
    let worst = null;
    for (const it of mine) if (it.r.b > rb0.bottom + 2 && (!worst || it.r.b > worst.r.b)) worst = it;
    for (const it of mine) if (it.r.t < rb0.top - 2 && (!worst || rb0.top - it.r.t > worst.r.b - rb0.bottom)) worst = {...it, up: true};
    if (worst) {
      // the box that is too short: first ancestor whose edge the content crosses
      let a = worst.el, box = root, layer = null;
      for (let c = worst.el; c && c !== root.parentElement; c = c.parentElement) {
        const b = c.getBoundingClientRect(), ccs = getComputedStyle(c);
        if (c !== worst.el && (worst.up ? worst.r.t < b.top - 2 : worst.r.b > b.bottom + 2) && /visible/.test(ccs.overflowY)) { box = c; break; }
        if (ccs.position === 'absolute') layer = c;
      }
      const bb = box.getBoundingClientRect(), bcs = getComputedStyle(box);
      out.push({type: 'spill', text: norm(worst.el.textContent).slice(0, 60) || worst.el.tagName.toLowerCase(), hy: tagOf(box),
                layer: layer && box.contains(layer) ? tagOf(layer) : null, by: Math.round(worst.up ? bb.top - worst.r.t : worst.r.b - bb.bottom),
                height: Math.round(bb.height), pt: px(bcs.paddingTop), box: [worst.r.l, worst.r.t, worst.r.r - worst.r.l, worst.r.b - worst.r.t]});
    }
  }
  // overlap (inside the section, and with neighbours the content runs into)
  let y0 = 1e9, y1 = -1e9;
  for (const it of mine) { y0 = Math.min(y0, it.r.t); y1 = Math.max(y1, it.r.b); }
  const near = [...document.body.querySelectorAll('*')].filter(e => !root.contains(e) && !e.contains(root) && (() => {
    const b = e.getBoundingClientRect(); return b.bottom > y0 && b.top < y1 && b.width > 0; })());
  const others = items(near);
  const area = r => Math.max(0, r.r - r.l) * Math.max(0, r.b - r.t);
  const inter = (a, b) => area({l: Math.max(a.l, b.l), t: Math.max(a.t, b.t), r: Math.min(a.r, b.r), b: Math.min(a.b, b.b)});
  const seenPair = new Set();
  const pool = mine.concat(others.map(o => ({...o, foreign: true})));
  for (const A of mine) {
    for (const B of pool) {
      if (A === B || A.el === B.el || A.el.contains(B.el) || B.el.contains(A.el)) continue;
      if (!A.ctl && !B.ctl && A.el.closest('a,button,label') && A.el.closest('a,button,label') === B.el.closest('a,button,label')) continue;
      const ov = inter(A.r, B.r);
      if (ov < 30 || ov < 0.2 * Math.min(area(A.r), area(B.r))) continue;
      const key = [A.el, B.el].map(tagOf).sort().join('|');
      if (seenPair.has(key)) continue;
      seenPair.add(key);
      out.push({type: 'overlap', text: norm(A.el.textContent).slice(0, 60) || A.el.tagName.toLowerCase(), hy: tagOf(A.el),
                other: norm(B.el.textContent).slice(0, 40) || B.el.tagName.toLowerCase(), foreign: !!B.foreign,
                box: [Math.max(A.r.l, B.r.l), Math.max(A.r.t, B.r.t), Math.min(A.r.r, B.r.r) - Math.max(A.r.l, B.r.l), Math.min(A.r.b, B.r.b) - Math.max(A.r.t, B.r.t)]});
      if (seenPair.size > 40) break;
    }
  }
  const rr = root.getBoundingClientRect();
  const pathOf = el => { const st = []; for (let c = el; c && c !== root; c = c.parentElement)
    st.unshift(c.tagName.toLowerCase() + ':nth-child(' + ([...c.parentElement.children].indexOf(c) + 1) + ')'); return st.join(' > '); };
  for (const o of out) {
    o.box = [Math.round(o.box[0] - rr.left), Math.round(o.box[1] - rr.top), Math.round(o.box[2]), Math.round(o.box[3])];
    const el = document.querySelector(`[data-vqa-hy="${o.hy}"]`);
    o.path = el ? pathOf(el) : null;
    if (o.layer) { const le = document.querySelector(`[data-vqa-hy="${o.layer}"]`); o.layer_path = le ? pathOf(le) : null; }
  }
  return {vw: VW, issues: out.slice(0, 120)};
}
"""

JS_HIDE_OVERLAYS = r"""
({sel, extra}) => {
  const root = document.querySelector(sel);
  let n = 0;
  for (const el of document.body.querySelectorAll('*')) {
    if (root && (root.contains(el) || el.contains(root))) continue;
    const p = getComputedStyle(el).position;
    if (p === 'fixed' || p === 'sticky') { el.style.setProperty('visibility', 'hidden', 'important'); n++; }
  }
  for (const s of (extra || [])) {
    for (const el of document.querySelectorAll(s)) {
      if (root && (root.contains(el) || el.contains(root))) continue;
      el.style.setProperty('visibility', 'hidden', 'important'); n++;
    }
  }
  return n;
}
"""

JS_EXTRACT = r"""
({sel, props}) => {
  const root = document.querySelector(sel);
  if (!root) return {error: 'ROOT_NOT_FOUND', selector: sel};
  const rb = root.getBoundingClientRect();
  const STATE = /^(is-|has-|flickity|slick|swiper-slide-|lazy|loaded|active$|current|selected|hover|focus|animated|visible$|show$|open$|stuck|sticky|aos|wow|animate|elementor-invisible)/i;
  const RAND = /\d{4,}/;
  const SKIP = new Set(['SCRIPT','STYLE','NOSCRIPT','TEMPLATE','BR','LINK','META','SOURCE','TRACK','WBR']);
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const r1 = v => Math.round(v * 10) / 10;
  const base = u => {
    if (!u) return '';
    try {
      const p = new URL(u, location.href).pathname;
      let b = decodeURIComponent(p.split('/').pop() || '').toLowerCase();
      return b.replace(/\.(jpe?g|png|webp|gif|svg|avif)$/, '').replace(/-\d+x\d+$/, '')
              .replace(/-scaled$/, '').replace(/@\dx$/, '');
    } catch (e) { return ''; }
  };
  const bgUrl = v => { const m = /url\(["']?([^"')]+)["']?\)/.exec(v || ''); return m ? base(m[1]) : ''; };
  const OVF = /(hidden|clip|auto|scroll)/;
  const clipped = el => {
    const r = el.getBoundingClientRect();
    let x1 = r.left, y1 = r.top, x2 = r.right, y2 = r.bottom;
    let a = el.parentElement;
    while (a && a !== document.body) {
      const cs = getComputedStyle(a);
      if (OVF.test(cs.overflowX) || OVF.test(cs.overflowY)) {
        const q = a.getBoundingClientRect();
        if (OVF.test(cs.overflowX)) { x1 = Math.max(x1, q.left); x2 = Math.min(x2, q.right); }
        if (OVF.test(cs.overflowY)) { y1 = Math.max(y1, q.top); y2 = Math.min(y2, q.bottom); }
      }
      if (a === root) break;
      a = a.parentElement;
    }
    x1 = Math.max(x1, rb.left); x2 = Math.min(x2, rb.right);
    y1 = Math.max(y1, rb.top); y2 = Math.min(y2, rb.bottom);
    return !((x2 - x1) > 0.5 && (y2 - y1) > 0.5);
  };
  const visible = (el, cs) => {
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return false;
    if (el.checkVisibility && !el.checkVisibility({opacityProperty: true, visibilityProperty: true})) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0.5 && r.height > 0.5;
  };
  const stepOf = el => {
    const tag = el.tagName.toLowerCase();
    if (el.id && !RAND.test(el.id) && /^[A-Za-z][\w-]*$/.test(el.id)) return '#' + CSS.escape(el.id);
    const cls = [...el.classList].filter(c => !STATE.test(c) && !RAND.test(c) && /^[A-Za-z_-][\w-]*$/.test(c)).slice(0, 2);
    let s = tag + cls.map(c => '.' + CSS.escape(c)).join('');
    const par = el.parentElement;
    if (par) {
      const same = [...par.children].filter(x => x.matches(s));
      if (same.length > 1) s += `:nth-child(${[...par.children].indexOf(el) + 1})`;
    }
    return s;
  };
  const relSel = el => {
    if (el === root) return '';
    const parts = []; let c = el;
    while (c && c !== root) { parts.unshift(stepOf(c)); if (parts[0].startsWith('#')) break; c = c.parentElement; }
    return parts.join(' > ');
  };
  const pseudo = (el, w) => {
    const s = getComputedStyle(el, w);
    const c = s.content;
    if (!c || c === 'none' || c === 'normal' || s.display === 'none') return null;
    const blank = c === '""' && s.backgroundColor === 'rgba(0, 0, 0, 0)' && s.backgroundImage === 'none' &&
      ['Top','Right','Bottom','Left'].every(k => s['border' + k + 'Width'] === '0px') && s.boxShadow === 'none';
    if (blank) return null;
    return {content: c, width: s.width, height: s.height, color: s.color, 'background-color': s.backgroundColor,
            bgimg: bgUrl(s.backgroundImage) || (s.backgroundImage !== 'none' ? 'gradient' : ''),
            'font-size': s.fontSize, 'font-family': s.fontFamily, 'border-top-width': s.borderTopWidth,
            'border-top-color': s.borderTopColor, 'border-top-left-radius': s.borderTopLeftRadius,
            transform: s.transform, top: s.top, left: s.left, position: s.position, opacity: s.opacity};
  };
  const textOf = el => { if (!el.querySelector('[data-vqa-mask]')) return el.textContent;
    let t = ''; const w = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
    for (let n; (n = w.nextNode());) if (!n.parentElement.closest('[data-vqa-mask]')) t += n.nodeValue;
    return t; };
  const all = [root, ...root.querySelectorAll('*')];
  const idx = new Map(); const nodes = [];
  for (let di = 0; di < all.length; di++) {
    const el = all[di];
    if (SKIP.has(el.tagName)) continue;
    const tag = el.tagName.toLowerCase();
    if (el instanceof SVGElement && tag !== 'svg') continue;
    if (tag === 'svg' && el.parentElement && el.parentElement.closest('svg')) continue;
    const cs = getComputedStyle(el);
    if (el !== root && (!visible(el, cs) || clipped(el))) continue;
    let p = el.parentElement, pi = -1;
    while (p) { if (idx.has(p)) { pi = idx.get(p); break; } if (p === root) break; p = p.parentElement; }
    const masked = !!el.closest('[data-vqa-mask]');     // --mask: volatile content keeps its box, not its text
    let own = '';
    if (!masked) for (const c of el.childNodes) if (c.nodeType === 3 && c.nodeValue.trim()) own += ' ' + c.nodeValue;
    own = norm(own);
    let lines = 0;
    if (own) {
      const rg = document.createRange(); rg.selectNodeContents(el);
      const fs = parseFloat(cs.fontSize) || 16; const cys = [];
      for (const q of rg.getClientRects()) {
        if (q.width < 1 || q.height < 1) continue;
        const cy = q.top + q.height / 2;
        if (!cys.some(y => Math.abs(y - cy) < fs * 0.6)) cys.push(cy);
      }
      lines = cys.length;
    }
    const st = {}; for (const pr of props) st[pr] = cs.getPropertyValue(pr);
    const r = el.getBoundingClientRect();
    let svg = null;
    if (tag === 'svg') {
      const shapes = el.querySelectorAll('path,circle,rect,line,polyline,polygon,ellipse,use');
      let d = el.getAttribute('viewBox') || '';
      shapes.forEach(s => d += '|' + (s.getAttribute('d') || s.getAttribute('href') || s.getAttribute('xlink:href') || s.tagName));
      let h = 0; for (let i = 0; i < d.length; i++) h = (h * 31 + d.charCodeAt(i)) | 0;
      const f = shapes[0] ? getComputedStyle(shapes[0]) : null;
      svg = {h, n: shapes.length, fill: f ? f.fill : '', stroke: f ? f.stroke : ''};
    }
    const i = nodes.length;
    idx.set(el, i);
    nodes.push({
      i, p: pi, tag,
      id: (el.id && !RAND.test(el.id)) ? el.id : '',
      cls: [...el.classList].filter(c => !STATE.test(c)).slice(0, 8),
      role: el.getAttribute('role') || '',
      aria: {label: norm(el.getAttribute('aria-label')), expanded: el.getAttribute('aria-expanded'),
             selected: el.getAttribute('aria-selected'),
             checked: el.getAttribute('aria-checked') ?? (typeof el.checked === 'boolean' ? String(el.checked) : null)},
      href: el instanceof HTMLAnchorElement ? (() => { try { const u = new URL(el.href); return u.pathname + u.hash; } catch (e) { return ''; } })() : '',
      type: el.getAttribute('type') || '', placeholder: norm(el.getAttribute('placeholder')), alt: norm(el.getAttribute('alt')),
      own, full: masked ? '' : norm(textOf(el)).slice(0, 400), lines,
      box: [r1(r.left - rb.left), r1(r.top - rb.top), r1(r.width), r1(r.height)],
      st, before: pseudo(el, '::before'), after: pseudo(el, '::after'),
      img: tag === 'img' ? base(el.currentSrc || el.src) : (tag === 'video' ? base(el.poster || el.currentSrc) : ''),
      natural: tag === 'img' ? [el.naturalWidth, el.naturalHeight] : null,
      svg, bgimg: bgUrl(cs.backgroundImage), sel: relSel(el), hv: el.getAttribute("data-vcs-h"), hy: el.getAttribute("data-vqa-hy"), di,
    });
  }
  let eff = 'rgba(0, 0, 0, 0)'; let a = root;
  while (a) { const c = getComputedStyle(a).backgroundColor; if (c && c !== 'rgba(0, 0, 0, 0)' && c !== 'transparent') { eff = c; break; } a = a.parentElement; }
  return {
    selector: sel, url: location.href,
    root: {x: r1(rb.left + scrollX), y: r1(rb.top + scrollY), w: r1(rb.width), h: r1(rb.height), effectiveBackground: eff},
    viewport: {w: innerWidth, h: innerHeight},
    doc: {scrollWidth: document.documentElement.scrollWidth, clientWidth: document.documentElement.clientWidth},
    fonts: [...new Set([...(document.fonts || [])].filter(f => f.status === 'loaded').map(f => f.family.replace(/["']/g, '')))],
    nodes,
  };
}
"""

JS_COUNT = "(s) => document.querySelectorAll(s).length"

# ---- interaction states: hover
HOVER_PROPS = ["color", "background-color", "border-top-color", "box-shadow", "transform", "text-decoration-line",
               "opacity", "filter", "background-image"]
JS_TAG_INTERACTIVE = r"""
({sel}) => {
  const root = document.querySelector(sel); if (!root) return [];
  const out = [];
  for (const el of root.querySelectorAll('a[href],button,[role=button],input[type=submit],.button,.btn')) {
    const r = el.getBoundingClientRect(), cs = getComputedStyle(el);
    if (r.width < 4 || r.height < 4 || cs.visibility === 'hidden' || cs.display === 'none') continue;
    if (el.parentElement && el.parentElement.closest('[data-vcs-h]')) continue;   // outermost interactive only
    if (out.length >= 40) break;
    el.setAttribute('data-vcs-h', String(out.length)); out.push(out.length);
  }
  return out;
}
"""
JS_READ_STYLE = r"""
({k, props}) => { const el = document.querySelector(`[data-vcs-h="${k}"]`); if (!el) return null;
  const cs = getComputedStyle(el); const o = {}; for (const p of props) o[p] = cs.getPropertyValue(p); return o; }
"""

# ---- responsive integrity at intermediate widths (DEV only; REF has its own breakpoints)
JS_RESPONSIVE = r"""
({sel}) => {
  const root = document.querySelector(sel); if (!root) return {error: 'ROOT_NOT_FOUND'};
  const vw = document.documentElement.clientWidth;
  const norm = s => (s || '').replace(/\s+/g, ' ').trim();
  const desc = el => el.tagName.toLowerCase() + (el.classList.length ? '.' + [...el.classList].slice(0, 2).join('.') : '') +
    (norm(el.textContent).slice(0, 30) ? ' "' + norm(el.textContent).slice(0, 30) + '"' : '');
  const vis = el => { const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) return false;
    const r = el.getBoundingClientRect(); return r.width > 0.5 && r.height > 0.5; };
  const clippedByAncestor = el => { let a = el.parentElement;
    while (a && a !== document.body) { if (/(hidden|clip|auto|scroll)/.test(getComputedStyle(a).overflowX)) return true; a = a.parentElement; }
    return false; };
  const issues = [];
  const sw = document.documentElement.scrollWidth;
  if (sw > vw + 1) issues.push({type: 'page_overflow', severity: 'high', el: 'document', detail: `page scrolls horizontally by ${sw - vw}px`});
  const all = [...root.querySelectorAll('*')].filter(vis);
  for (const el of all) {
    const r = el.getBoundingClientRect();
    if ((r.right > vw + 1 || r.left < -1) && !clippedByAncestor(el))
      issues.push({type: 'outside_viewport', severity: 'high', el: desc(el), detail: `${Math.round(Math.max(r.right - vw, -r.left))}px outside the screen`});
  }
  const texts = all.filter(el => [...el.childNodes].some(n => n.nodeType === 3 && n.nodeValue.trim()));
  for (const el of texts) {
    const cs = getComputedStyle(el), fs = parseFloat(cs.fontSize);
    if (fs < 11) issues.push({type: 'tiny_text', severity: 'low', el: desc(el), detail: `${fs}px`});
    if (cs.overflowX !== 'visible' && el.scrollWidth > el.clientWidth + 1)
      issues.push({type: 'text_clipped', severity: 'high', el: desc(el), detail: `text ${el.scrollWidth}px wide in a ${el.clientWidth}px box`});
    else if (cs.overflowY !== 'visible' && el.scrollHeight > el.clientHeight + 2)
      issues.push({type: 'text_clipped', severity: 'high', el: desc(el), detail: `text ${el.scrollHeight}px tall in a ${el.clientHeight}px box`});
  }
  const boxes = texts.map(el => { const rg = document.createRange(); rg.selectNodeContents(el); return {el, b: rg.getBoundingClientRect()}; })
                     .filter(x => x.b.width > 0 && x.b.height > 0).slice(0, 400);
  for (let i = 0; i < boxes.length; i++) for (let j = i + 1; j < boxes.length; j++) {
    const A = boxes[i], B = boxes[j];
    if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
    const ix = Math.min(A.b.right, B.b.right) - Math.max(A.b.left, B.b.left);
    const iy = Math.min(A.b.bottom, B.b.bottom) - Math.max(A.b.top, B.b.top);
    if (ix > 0 && iy > 0 && ix * iy > 0.25 * Math.min(A.b.width * A.b.height, B.b.width * B.b.height))
      issues.push({type: 'text_overlap', severity: 'high', el: desc(A.el) + ' × ' + desc(B.el), detail: `${Math.round(ix)}×${Math.round(iy)}px overlap`});
  }
  for (const img of root.querySelectorAll('img')) {
    if (!vis(img) || !img.naturalWidth) continue;
    const r = img.getBoundingClientRect(), of = getComputedStyle(img).objectFit;
    const rr = r.width / r.height, nr = img.naturalWidth / img.naturalHeight;
    if ((of === 'fill' || of === '') && Math.abs(rr / nr - 1) > 0.05)
      issues.push({type: 'image_distorted', severity: 'high', el: desc(img), detail: `shown ${rr.toFixed(2)}:1, file ${nr.toFixed(2)}:1 (object-fit: fill)`});
  }
  if (vw < 550) for (const el of root.querySelectorAll('a[href],button,[role=button]')) {
    if (!vis(el)) continue; const r = el.getBoundingClientRect();
    if (r.height < 24 && r.width < 24) issues.push({type: 'small_tap_target', severity: 'low', el: desc(el), detail: `${Math.round(r.width)}×${Math.round(r.height)}px`});
  }
  return {vw, issues: issues.slice(0, 80)};
}
"""


# ----------------------------------------------------------------------------- utils

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def px(v):
    if v is None:
        return None
    v = str(v).strip()
    if v == "normal":
        return None
    m = re.fullmatch(r"(-?[\d.]+(?:e-?\d+)?)px", v)
    return float(m.group(1)) if m else None


def fmt_px(v):
    v = round(float(v), 1)
    return f"{int(v)}px" if v == int(v) else f"{v}px"


_COLOR = re.compile(r"rgba?\(([^)]+)\)")


def parse_color(v):
    m = _COLOR.search(v or "")
    if not m:
        return None
    parts = [p for p in re.split(r"[,\s/]+", m.group(1).strip()) if p]
    try:
        r, g, b = (float(x) for x in parts[:3])
        a = float(parts[3]) if len(parts) > 3 else 1.0
    except ValueError:
        return None
    return r, g, b, a


def _lab(r, g, b):
    def lin(c):
        c /= 255.0
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
    R, G, B = lin(r), lin(g), lin(b)
    X = (R * 0.4124 + G * 0.3576 + B * 0.1805) / 0.95047
    Y = R * 0.2126 + G * 0.7152 + B * 0.0722
    Z = (R * 0.0193 + G * 0.1192 + B * 0.9505) / 1.08883

    def f(t):
        return t ** (1 / 3) if t > 0.008856 else 7.787 * t + 16 / 116
    fx, fy, fz = f(X), f(Y), f(Z)
    return 116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)


def color_de(a, b):
    """Delta-E (CIE76) after compositing on white, plus an alpha penalty."""
    ca, cb = parse_color(a), parse_color(b)
    if ca is None or cb is None:
        return 0.0 if (a or "").strip() == (b or "").strip() else 99.0
    if ca[3] < 0.02 and cb[3] < 0.02:
        return 0.0

    def comp(c):
        return tuple(c[3] * c[i] + (1 - c[3]) * 255 for i in range(3))
    la, lb = _lab(*comp(ca)), _lab(*comp(cb))
    return math.dist(la, lb) + abs(ca[3] - cb[3]) * 50


def hex_of(v):
    c = parse_color(v)
    if not c:
        return v
    h = "#{:02X}{:02X}{:02X}".format(*(int(round(x)) for x in c[:3]))
    return h if c[3] >= 0.999 else f"{h} / {c[3]:.2f}"


def primary_family(v):
    return (v or "").split(",")[0].strip().strip("\"'").lower()


def norm_ws(s):
    return re.sub(r"\s+", " ", s or "").strip()


def bucket_of(width):
    """Flatsome breakpoints: mobile <550, tablet 550-849, desktop >=850."""
    if width < 550:
        return "mobile"
    if width < 850:
        return "tablet"
    return "desktop"


MEDIA = {
    "mobile": "@media (max-width: 549px)",
    "tablet": "@media (min-width: 550px) and (max-width: 849px)",
    "desktop": "@media (min-width: 850px)",
}

# ----------------------------------------------------------------------------- browser


def launch_browser(pw, prefer_real_chrome=None):
    import os
    errors = []
    # grayscale anti-aliasing + no hinting: stable across machines and close to design-tool rendering
    # (Windows ClearType adds colour fringes that look like a text-colour difference)
    args = ["--disable-lcd-text", "--font-render-hinting=none"]
    if prefer_real_chrome is None:
        env_browser = os.environ.get("VCS_BROWSER", "").lower()
        prefer_real_chrome = env_browser not in ("chromium", "bundled", "playwright-chromium", "0", "false")
    order = (
        ({"channel": "chrome"}, {}, {"channel": "msedge"})
        if prefer_real_chrome
        else ({}, {"channel": "chrome"}, {"channel": "msedge"})
    )
    for kw in order:
        try:
            b = pw.chromium.launch(headless=True, args=args, **kw)
            return b, kw.get("channel", "playwright-chromium")
        except Exception as e:  # noqa: BLE001
            errors.append(f"{kw or 'bundled'}: {str(e).splitlines()[0]}")
    raise RuntimeError("BLOCKED: no Chromium available. Run `python -m playwright install chromium` "
                       "or install Google Chrome. " + " | ".join(errors))


# Compute an element's maximum CSS transition duration + delay in ms (Mahanaicoach/ai-site-cloner transitionMs)
JS_TRANSITION_MS = r"""
(sel) => {
  const el = document.querySelector(sel);
  if (!el) return 0;
  const toMs = (s) => (s || '').split(',').map(v => {
    v = v.trim();
    if (v.endsWith('ms')) return parseFloat(v) || 0;
    if (v.endsWith('s')) return (parseFloat(v) || 0) * 1000;
    return 0;
  });
  const cs = getComputedStyle(el);
  const durs = toMs(cs.transitionDuration);
  const dels = toMs(cs.transitionDelay);
  let mx = 0;
  for (let i = 0; i < Math.max(durs.length, dels.length); i++) {
    mx = Math.max(mx, (durs[i % durs.length] || 0) + (dels[i % dels.length] || 0));
  }
  return Math.round(mx);
}
"""

# Compact Accessibility Tree Snapshot (ofershap/real-browser-mcp handleSnapshot)
JS_A11Y_SNAPSHOT = r"""
({sel}) => {
  const root = document.querySelector(sel);
  if (!root) return {count: 0, nodes: []};
  const ROLE_MAP = {
    A: 'link', BUTTON: 'button', INPUT: 'textbox', SELECT: 'combobox', TEXTAREA: 'textbox',
    IMG: 'img', H1: 'heading', H2: 'heading', H3: 'heading', H4: 'heading', H5: 'heading', H6: 'heading',
    NAV: 'navigation', MAIN: 'main', HEADER: 'banner', FOOTER: 'contentinfo', SECTION: 'region',
    UL: 'list', OL: 'list', LI: 'listitem', FORM: 'form', TABLE: 'table'
  };
  const nodes = [];
  let refCounter = 0;
  const candidates = [root, ...root.querySelectorAll('a[href], button, input, select, textarea, [role], [tabindex], h1, h2, h3, h4, h5, h6, img[alt]')];
  for (const el of candidates) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity) === 0) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const role = el.getAttribute('role') || ROLE_MAP[el.tagName] || el.tagName.toLowerCase();
    const name = (
      el.getAttribute('aria-label') ||
      el.getAttribute('title') ||
      el.getAttribute('placeholder') ||
      el.getAttribute('alt') ||
      (el.innerText || '').replace(/\s+/g, ' ').trim()
    ).slice(0, 80);
    const ref = `e${refCounter++}`;
    nodes.push({
      ref,
      role,
      tag: el.tagName.toLowerCase(),
      name,
      href: el.getAttribute('href') || null,
      disabled: !!el.disabled || el.getAttribute('aria-disabled') === 'true'
    });
    if (nodes.length >= 120) break;
  }
  return {count: nodes.length, nodes};
}
"""


def run_actions(page, actions):
    for act in actions or []:
        t = act.get("type")
        sel = act.get("selector")
        loc = page.locator(sel).first if sel else None
        if t == "click":
            loc.click(timeout=10000)
        elif t == "hover":
            loc.hover(timeout=10000)
        elif t == "focus":
            loc.focus(timeout=10000)
        elif t == "scrollIntoView":
            loc.scroll_into_view_if_needed(timeout=10000)
        elif t == "wait":
            page.wait_for_timeout(int(act.get("ms", 300)))
        elif t == "eval":
            page.evaluate(act["script"])
        if sel and t in ("click", "hover", "focus"):
            try:
                tms = page.evaluate(JS_TRANSITION_MS, sel)
                if tms > 0:
                    page.wait_for_timeout(min(max(60, tms + 30), 1000))
            except Exception:  # noqa: BLE001
                pass
    if actions:
        page.wait_for_timeout(300)


def capture_hover(page, sel, keys):
    """Hover every tagged interactive element and record its style before / during hover (with dynamic transitionMs wait)."""
    out = {}
    for k in keys:
        try:
            hsel = f'[data-vcs-h="{k}"]'
            base = page.evaluate(JS_READ_STYLE, {"k": k, "props": HOVER_PROPS})
            tms = page.evaluate(JS_TRANSITION_MS, hsel)
            page.locator(hsel).first.hover(timeout=3000, force=True)
            wait_ms = min(max(60, (tms or 0) + 30), 600)
            page.wait_for_timeout(wait_ms)
            hov = page.evaluate(JS_READ_STYLE, {"k": k, "props": HOVER_PROPS})
            if base and hov:
                out[str(k)] = {"base": base, "hover": hov, "transition_ms": tms}
        except Exception:  # noqa: BLE001
            continue
    page.mouse.move(0, 0)
    return out


def responsive_summary(rows):
    high = [dict(i, width=r["width"]) for r in rows for i in r.get("issues", []) if i["severity"] == "high"]
    low = [dict(i, width=r["width"]) for r in rows for i in r.get("issues", []) if i["severity"] != "high"]
    err = [r for r in rows if r.get("error")]
    return {"status": "FAIL" if high or err else "PASS", "widths": [r["width"] for r in rows],
            "high": high[:60], "warnings": low[:40], "errors": [f"{r['width']}: {r['error']}" for r in err]}


def responsive_audit(browser, url, sel, widths, css=None, actions=None, hide=None, hygiene_only=False):
    """DEV integrity at intermediate widths: overflow, text overlap/clipping, distorted images, tap targets."""
    from playwright.sync_api import TimeoutError as PWTimeout
    rows = []
    for w in widths:
        ctx = browser.new_context(viewport={"width": w, "height": 900}, device_scale_factor=1,
                                  reduced_motion="reduce", ignore_https_errors=True)
        page = ctx.new_page()
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=90000)
            try:
                page.wait_for_load_state("networkidle", timeout=15000)
            except PWTimeout:
                pass
            page.add_style_tag(content=FREEZE_CSS)
            if css:
                page.add_style_tag(content=css)
            run_actions(page, actions)
            page.evaluate(JS_SETTLE, {"sel": sel})
            page.evaluate(JS_HIDE_OVERLAYS, {"sel": sel, "extra": hide or []})
            res = {"issues": []} if hygiene_only else page.evaluate(JS_RESPONSIVE, {"sel": sel})
            res["width"] = w
            # basic UI defects at intermediate widths too (tablet range is where gutters usually vanish);
            # the automatic fix runs at measured viewports: add this width to --viewports to get it fixed
            try:
                hy = page.evaluate(JS_HYGIENE, {"sel": sel})
            except Exception:  # noqa: BLE001
                hy = {}
            for h in (hy or {}).get("issues", []):
                res.setdefault("issues", []).append({
                    "type": f"hygiene_{h['type']}", "severity": "high", "el": (h.get("text") or "")[:50],
                    "detail": HYGIENE_TEXT[h["type"]].format(**{k: v for k, v in h.items() if k != "type"})
                              + f" — add {w}x900 to --viewports and rerun with --fix to fix it automatically",
                    "box": h.get("box"), "hygiene": h})
            if not hygiene_only:
                try:
                    import css_used
                    cu = css_used.extract(page, sel)
                    for c in (cu or {}).get("cascade_conflicts", []):
                        if c.get("type") in ("important_clobbers_responsive", "escaped_pseudo_content_leak"):
                            res.setdefault("issues", []).append({
                                "type": f"cascade_{c['type']}", "severity": "low",
                                "el": c.get("selector") or (c.get("winner") or {}).get("selector", ""),
                                "detail": c.get("message", "")})
                except Exception:  # noqa: BLE001
                    pass
            rows.append(res)
        finally:
            ctx.close()
    return rows


def bucket_media(w):
    return ("@media (max-width: 549px)" if w <= 549 else
            "@media (min-width: 550px) and (max-width: 849px)" if w <= 849 else "@media (min-width: 850px)")


def sweep_hygiene_css(rows, root_sel):
    """CSS for hygiene defects found at sweep widths (where no REF capture exists to drive a parity fix), scoped to
    the Flatsome breakpoint of that width. Same values as hygiene_fixes()."""
    per = {}
    for r in rows:
        for i in r.get("issues", []):
            h = i.get("hygiene")
            if not h or h.get("path") is None:
                continue
            sel = root_sel if not h["path"] else f"{root_sel} > {h['path']}"
            d = per.setdefault(bucket_media(r["width"]), {}).setdefault(sel, {})
            t = h["type"]
            if t == "edge":
                side = max(h["pl"] + max(0, 15 - h["left"]), h["pr"] + max(0, 15 - h["right"]))
                d.update({"padding-inline": f"{fmt_px(side)} {fmt_px(side)}", "box-sizing": "border-box"})
            elif t == "tight":
                (it, ir, ib, il), (nv, nh), (pt, pr, pb, pl) = h["insets"], h["need"], h["pad"]
                if min(il, ir) < nh:
                    v = round(max(pl + nh - il, pr + nh - ir, pl, pr))
                    d["padding-inline"] = f"{fmt_px(v)} {fmt_px(v)}"
                if min(it, ib) < nv:
                    v = round(max(pt + nv - it, pb + nv - ib, pt, pb))
                    d["padding-block"] = f"{fmt_px(v)} {fmt_px(v)}"
                d["box-sizing"] = "border-box"
            elif t == "box_edge":
                m = max(h["ml"], h["mr"], 15)
                d.update({"margin-inline": f"{fmt_px(m)} {fmt_px(m)}", "max-width": f"calc(100% - {fmt_px(2 * m)})"})
            elif t == "orphan":
                d["text-wrap"] = "balance" if (h.get("heading") or h.get("lines", 9) <= 4) else "pretty"
            elif t == "justify":
                d["text-align"] = "left"
            elif t == "spill":
                d.update({"height": "auto", "min-height": fmt_px(h["height"]), "max-height": "none"})
                if h.get("layer_path"):
                    per[bucket_media(r["width"])].setdefault(f"{root_sel} > {h['layer_path']}", {})["position"] = "relative"
                    d["padding-top"] = "0px"
            elif t == "small_text":
                d["font-size"] = "13px"
            elif t == "line_height":
                d["line-height"] = "1.5"
    out = []
    for mq, rules in per.items():
        body = "\n".join(f"  {sel} {{\n" + "\n".join(f"    {k}: {v};" for k, v in decl.items()) + "\n  }"
                         for sel, decl in rules.items())
        out.append(f"{mq} {{\n{body}\n}}")
    return "\n".join(out)


def _hy_counts(rows):
    hy = sum(1 for r in rows for i in r.get("issues", []) if i["type"].startswith("hygiene_"))
    other = sum(1 for r in rows for i in r.get("issues", []) if not i["type"].startswith("hygiene_") and i["severity"] == "high")
    return hy, other


MASK_SELECTORS = []      # --mask: volatile content (date, counter, random testimonial, live slider) painted solid on both sides


def mask_css(selectors):
    return "".join(f"{s}{{background:#ff00ff!important;background-image:none!important;color:transparent!important;"
                   f"border-color:transparent!important;box-shadow:none!important}}{s} *{{visibility:hidden!important}}"
                   for s in selectors)


def capture(browser, url, sel, vp, out_png, css=None, actions=None, hide=None, hover=True, rules=False):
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
        page.add_style_tag(content=FREEZE_CSS).evaluate("e => e.setAttribute('data-vqa-internal', '')")
        # progressive scroll: triggers lazy-load / IntersectionObserver reveals on both sides equally
        y, steps = 0, 0
        while steps < 60:
            total = page.evaluate("document.documentElement.scrollHeight")
            if y > total:
                break
            page.evaluate(f"window.scrollTo(0,{y})")
            page.wait_for_timeout(110)
            y += int(vp[1] * 0.8)
            steps += 1
        page.evaluate("window.scrollTo(0,0)")
        if css:
            page.add_style_tag(content=css)
        if MASK_SELECTORS:
            page.add_style_tag(content=mask_css(MASK_SELECTORS)).evaluate("e => e.setAttribute('data-vqa-internal', '')")
            page.evaluate("(ss) => { for (const s of ss) for (const e of document.querySelectorAll(s)) "
                          "e.setAttribute('data-vqa-mask', ''); }", MASK_SELECTORS)
        run_actions(page, actions)
        challenge = page.evaluate("""() => /just a moment|attention required|verify you are human|checking your browser/i
            .test(document.title) || !!document.querySelector('#challenge-form,#cf-challenge-running,.cf-browser-verification,iframe[src*="challenges.cloudflare"]')""")
        if challenge:
            return {"error": "BOT_CHALLENGE (site shows a Cloudflare/anti-bot page to headless browsers; "
                             "export the section as PNG and use --ref-image, or capture REF from a logged-in/allowed network)",
                    "url": url, "selector": sel}
        settle = page.evaluate(JS_SETTLE, {"sel": sel})
        if settle.get("error"):
            status = page.evaluate("() => document.title")
            return {"error": f"{settle['error']} (page title: {status!r}; check the selector exists at this viewport)",
                    "url": url, "selector": sel}
        loc = page.locator(sel).first
        bb = loc.bounding_box()
        if not bb or bb["width"] < 1 or bb["height"] < 1:
            # e.g. a trial patch collapsed the section to 0px: report it, never crash the run
            return {"error": "ROOT_COLLAPSED (the section has no size with this CSS)", "url": url, "selector": sel}
        loc.scroll_into_view_if_needed(timeout=15000)
        page.wait_for_timeout(250)
        hidden = page.evaluate(JS_HIDE_OVERLAYS, {"sel": sel, "extra": hide or []})
        page.mouse.move(0, 0)
        page.wait_for_timeout(100)
        Path(out_png).parent.mkdir(parents=True, exist_ok=True)
        loc.screenshot(path=str(out_png), animations="disabled", caret="hide", scale="css", timeout=60000)
        hkeys = page.evaluate(JS_TAG_INTERACTIVE, {"sel": sel}) if hover else []
        try:
            hyg = page.evaluate(JS_HYGIENE, {"sel": sel})     # tags elements before the DOM snapshot
        except Exception as e:  # noqa: BLE001 — an extra; never block a capture on it
            hyg = {"error": str(e)[:200]}
        snap = page.evaluate(JS_EXTRACT, {"sel": sel, "props": ALL_PROPS})
        if snap.get("error"):
            return snap
        snap["hygiene"] = hyg
        if rules:                                   # authored CSS evidence (CSS-used): main captures only
            try:
                import css_used
                snap["css_used"] = css_used.extract(page, sel)
            except Exception as e:  # noqa: BLE001
                snap["css_used"] = {"error": str(e)[:200]}
        try:
            snap["quality"] = page.evaluate(JS_QUALITY, {"sel": sel})
        except Exception as e:  # noqa: BLE001 — quality data is an extra; never block a capture on it
            snap["quality"] = {"error": str(e)[:200]}
        try:
            snap["a11y_snapshot"] = page.evaluate(JS_A11Y_SNAPSHOT, {"sel": sel})
        except Exception as e:  # noqa: BLE001
            snap["a11y_snapshot"] = {"error": str(e)[:200]}
        if hover:
            snap["hover"] = capture_hover(page, sel, hkeys)
        snap["capture"] = {"url": url, "selector": sel, "viewport": list(vp), "broken_images": settle["broken"],
                           "fonts_status": settle["fontsStatus"], "hidden_overlays": hidden,
                           "injected_css": bool(css), "actions": actions or [], "mask": list(MASK_SELECTORS),
                           "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S")}
        return snap
    finally:
        ctx.close()


def count_matches(browser, url, selectors, vp, css=None, actions=None):
    """How many DOM nodes each selector matches in DEV (patch selectors must match exactly 1)."""
    ctx = browser.new_context(viewport={"width": vp[0], "height": vp[1]}, device_scale_factor=1, ignore_https_errors=True)
    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        if css:
            page.add_style_tag(content=css)
        run_actions(page, actions)
        out = {}
        for s in selectors:
            try:
                out[s] = page.evaluate(JS_COUNT, s)
            except Exception:  # noqa: BLE001
                out[s] = -1
        return out
    finally:
        ctx.close()


# ----------------------------------------------------------------------------- snapshot model

ATOMIC = {"img": "img", "video": "img", "canvas": "img", "iframe": "img", "svg": "svg",
          "input": "control", "select": "control", "textarea": "control", "hr": "deco"}


def painted(n):
    st = n["st"]
    c = parse_color(st.get("background-color"))
    if c and c[3] > 0.02:
        return True
    if n.get("bgimg") or "gradient" in (st.get("background-image") or ""):
        return True
    for side in ("top", "right", "bottom", "left"):
        if (px(st.get(f"border-{side}-width")) or 0) > 0 and st.get(f"border-{side}-style") not in ("none", "hidden"):
            return True
    return st.get("box-shadow") not in (None, "", "none")


def kind_of(n):
    if n["tag"] in ATOMIC:
        return ATOMIC[n["tag"]]
    if n["own"]:
        return "text"
    if n["kids"]:
        return None
    if n.get("bgimg"):
        return "img"
    if n.get("before") or n.get("after") or painted(n):
        return "deco"
    return None


def dhash(img, box, size=8):
    if img is None:
        return None
    x, y, w, h = box
    H, W = img.shape[:2]
    x0, y0 = max(0, int(round(x))), max(0, int(round(y)))
    x1, y1 = min(W, int(round(x + w))), min(H, int(round(y + h)))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return None
    g = cv2.cvtColor(img[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY)
    s = cv2.resize(g, (size + 1, size), interpolation=cv2.INTER_AREA)
    bits = (s[:, 1:] > s[:, :-1]).flatten()
    return int("".join("1" if b else "0" for b in bits), 2)


def ham(a, b):
    if a is None or b is None:
        return 64
    return bin(a ^ b).count("1")


class Snap:
    def __init__(self, data, img):
        self.data = data
        self.img = img
        self.nodes = data["nodes"]
        self.by = {n["i"]: n for n in self.nodes}
        for n in self.nodes:
            n["kids"] = []
        for n in self.nodes:
            par = self.by.get(n["p"])
            if par is not None:
                par["kids"].append(n["i"])
        for n in self.nodes:
            par = self.by.get(n["p"])
            n["depth"] = par["depth"] + 1 if par is not None else 0
            n["anc"] = (par["anc"] | {par["i"]}) if par is not None else set()
        for n in self.nodes:
            n["kind"] = kind_of(n) if n["i"] != 0 else None
            n["painted"] = painted(n)
            n["dh"] = dhash(img, n["box"]) if (n["kind"] in ("img", "svg", "deco") or n.get("bgimg")) else None
        self.root = self.nodes[0]
        self.size = (max(1.0, data["root"]["w"]), max(1.0, data["root"]["h"]))

    def leaves(self):
        return [n for n in self.nodes if n["kind"]]

    def containers(self):
        return [n for n in self.nodes if not n["kind"] and n["kids"] and n["i"] != 0]


# ----------------------------------------------------------------------------- matching

def tkey(n):
    return norm_ws(n["own"]).casefold()


def rendered_text(n):
    t = norm_ws(n["own"])
    tt = n["st"].get("text-transform", "none")
    if tt == "uppercase":
        return t.upper()
    if tt == "lowercase":
        return t.lower()
    if tt == "capitalize":
        return " ".join(w[:1].upper() + w[1:] for w in t.split(" "))
    return t


def _rel_center(n, size):
    x, y, w, h = n["box"]
    return (x + w / 2) / size[0], (y + h / 2) / size[1]


def pair_score(r, d, rs, ds):
    kr, kd = r["kind"], d["kind"]
    visual = {"img", "svg", "deco"}
    if kr != kd and not (kr in visual and kd in visual):
        return None
    ax, ay = _rel_center(r, rs)
    bx, by = _rel_center(d, ds)
    s = 4.0 * max(0.0, 1.0 - (abs(ax - bx) + abs(ay - by)) / 0.4)
    ar = max(1.0, r["box"][2] * r["box"][3])
    ad = max(1.0, d["box"][2] * d["box"][3])
    s += 2.0 * max(0.0, 1.0 - abs(math.log(ar / ad)) / 2.0)
    s += 1.0 if r["tag"] == d["tag"] else 0.0
    if kr == "text":
        a, b = tkey(r), tkey(d)
        if a == b:
            return s + 10
        la, lb = len(a), len(b)
        if not la or not lb or min(la, lb) / max(la, lb) < 0.5:
            return None
        sm = SequenceMatcher(None, a, b)
        if sm.real_quick_ratio() < 0.6 or sm.quick_ratio() < 0.6:
            return None
        ratio = sm.ratio()
        return s + 8 * ratio if ratio >= 0.6 else None
    if kr == "control":
        if r.get("type") == d.get("type"):
            s += 2
        for k in ("placeholder",):
            if r.get(k) and r.get(k) == d.get(k):
                s += 4
        if r["aria"].get("label") and r["aria"].get("label") == d["aria"].get("label"):
            s += 3
        return s if s >= 5 else None
    if kr != kd:
        s -= 1
    if r.get("img") and r.get("img") == d.get("img"):
        s += 8
    if r.get("bgimg") and r.get("bgimg") == d.get("bgimg"):
        s += 8
    hd = ham(r.get("dh"), d.get("dh"))
    if hd <= 10:
        s += 8
    elif hd <= 18:
        s += 3
    if kr == "svg" and r.get("svg") and d.get("svg") and r["svg"]["h"] == d["svg"]["h"]:
        s += 6
    for w in ("before", "after"):
        if r.get(w) and d.get(w) and r[w]["content"] == d[w]["content"]:
            s += 2
    return s if s >= 5 else None


def match(R: Snap, D: Snap):
    pairs = {0: 0}
    cands = []
    for r in R.leaves():
        for d in D.leaves():
            sc = pair_score(r, d, R.size, D.size)
            if sc is not None:
                cands.append((sc, -abs(r["i"] - d["i"]), r["i"], d["i"]))
    cands.sort(reverse=True)
    used_d = {0}
    for sc, _, ri, di in cands:
        if ri in pairs or di in used_d:
            continue
        pairs[ri] = di
        used_d.add(di)

    # containers: matched through the set of matched leaves they contain (framework-agnostic)
    def leafsets(S):
        ls = {n["i"]: set() for n in S.nodes}
        for n in reversed(S.nodes):
            if n["kind"]:
                ls[n["i"]].add(n["i"])
            if n["p"] in ls:
                ls[n["p"]] |= ls[n["i"]]
        return ls
    lr, ld = leafsets(R), leafsets(D)
    rconts = sorted(R.containers(), key=lambda n: (not n["painted"], n["depth"]))
    for c in rconts:
        mapped = {pairs[x] for x in lr[c["i"]] if x in pairs}
        if not mapped:
            continue
        cnt = {}
        for leaf in mapped:
            for a in D.by[leaf]["anc"]:
                cnt[a] = cnt.get(a, 0) + 1
        best = None
        for a, inter in cnt.items():
            if a == 0 or a in used_d or D.by[a]["kind"]:
                continue
            j = inter / (len(mapped) + len(ld[a]) - inter)
            if j < 0.5:
                continue
            db = D.by[a]["box"]
            dist = sum(abs(p - q) for p, q in zip(c["box"], db))
            key = (round(j, 2), c["painted"] == D.by[a]["painted"], -dist)
            if best is None or key > best[0]:
                best = (key, a)
        if best:
            pairs[c["i"]] = best[1]
            used_d.add(best[1])
    # painted leaf-less containers (decorative shapes with only unmatched content): geometric fallback
    for c in rconts:
        if c["i"] in pairs or not c["painted"]:
            continue
        best = None
        for d in D.containers():
            if d["i"] in used_d or not d["painted"]:
                continue
            sc = pair_score({**c, "kind": "deco"}, {**d, "kind": "deco"}, R.size, D.size)
            if sc is not None and (best is None or sc > best[0]):
                best = (sc, d["i"])
        if best and best[0] >= 6:
            pairs[c["i"]] = best[1]
            used_d.add(best[1])
    # aliases: painted text leaf on one side == painted wrapper around a single text leaf on the other side
    # e.g. REF <a class="btn">Go</a>  vs  Flatsome <a class="button"><span>Go</span></a>
    inv = {d: r for r, d in pairs.items()}
    alias_ref, alias_dev = {}, {}
    for d in D.containers():
        if d["i"] in used_d or not d["painted"] or len(ld[d["i"]]) != 1:
            continue
        leaf = next(iter(ld[d["i"]]))
        r = R.by.get(inv.get(leaf))
        if r is not None and r["painted"] and not r["kids"] and r["i"] not in alias_ref:
            alias_ref[r["i"]] = d["i"]
            used_d.add(d["i"])
    for c in R.containers():
        if c["i"] in pairs or not c["painted"] or len(lr[c["i"]]) != 1:
            continue
        leaf = next(iter(lr[c["i"]]))
        d = D.by.get(pairs.get(leaf))
        if d is not None and d["painted"] and d["i"] not in alias_dev:
            alias_dev[d["i"]] = c["i"]
    return pairs, alias_ref, alias_dev


# ----------------------------------------------------------------------------- diff

def describe(n):
    t = n["own"][:60] if n["own"] else (n.get("img") or n.get("bgimg") or n.get("alt") or "")
    c = ("." + ".".join(n["cls"][:2])) if n["cls"] else ""
    return f"<{n['tag']}{c}> {t}".strip()


class Diff:
    def __init__(self, R: Snap, D: Snap, cfg, vp_label):
        self.R, self.D, self.cfg, self.vp = R, D, cfg, vp_label
        self.tol = cfg["tol"]
        self.pairs, self.alias_ref, self.alias_dev = match(R, D)
        self.inv = {d: r for r, d in self.pairs.items()}
        self.issues = []
        self.residual = 0.0
        self._run()
        self.residual = round(self.residual + abs(R.data["root"]["w"] - D.data["root"]["w"])
                              + abs(R.data["root"]["h"] - D.data["root"]["h"]), 1)

    def add(self, cat, sev, r, d, prop, ref, dev, msg, fixable=None, delta=None, extra=None):
        iss = {"id": f"{self.vp}-{len(self.issues) + 1:03d}", "category": cat, "severity": sev,
               "property": prop, "ref": ref, "dev": dev, "delta": delta, "message": msg,
               "ref_node": r["i"] if r else None, "dev_node": d["i"] if d else None,
               "ref_box": r["box"] if r else None, "dev_box": d["box"] if d else None,
               "dev_selector": d["sel"] if d else None, "element": describe(d or r),
               "css_fix": fixable}
        if extra:
            iss.update(extra)
        self.issues.append(iss)

    def _len(self, r, d, prop, tol, cat, sev="medium", node_r=None, node_d=None, pseudo=None):
        rs = (node_r or r)["st"] if not pseudo else node_r
        ds = (node_d or d)["st"] if not pseudo else node_d
        a, b = rs.get(prop), ds.get(prop)
        pa, pb = px(a), px(b)
        if pa is None or pb is None:
            if norm_ws(a) != norm_ws(b):
                self.add(cat, sev, r, d, prop + (pseudo or ""), a, b, f"{prop} differs", fixable=(prop, a, pseudo))
            return
        if abs(pa - pb) > tol:
            self.add(cat, sev, r, d, prop + (pseudo or ""), a, b, f"{prop}: REF {a} vs DEV {b}",
                     fixable=(prop, a, pseudo), delta=round(pb - pa, 1))

    def _color(self, r, d, prop, cat, rs=None, ds=None, pseudo=None):
        a, b = (rs or r["st"]).get(prop), (ds or d["st"]).get(prop)
        de = color_de(a, b)
        if de > self.cfg["color_de"]:
            self.add(cat, "medium", r, d, prop + (pseudo or ""), hex_of(a), hex_of(b),
                     f"{prop}: REF {hex_of(a)} vs DEV {hex_of(b)} (dE {de:.1f})", fixable=(prop, a, pseudo),
                     delta=round(de, 1))

    def _run(self):
        R, D, tol = self.R, self.D, self.tol
        # root geometry + effective background
        rr, dr = R.data["root"], D.data["root"]
        for k, prop in (("w", "width"), ("h", "height")):
            if abs(rr[k] - dr[k]) > tol:
                self.add("geometry", "high", R.root, D.root, prop, rr[k], dr[k],
                         f"section {prop}: REF {rr[k]}px vs DEV {dr[k]}px", delta=round(dr[k] - rr[k], 1))
        de = color_de(rr["effectiveBackground"], dr["effectiveBackground"])
        if de > self.cfg["color_de"]:
            self.add("paint", "high", R.root, D.root, "background-color", hex_of(rr["effectiveBackground"]),
                     hex_of(dr["effectiveBackground"]), f"section background: dE {de:.1f}",
                     fixable=("background-color", rr["effectiveBackground"], None))
        # presence
        ref_aliased = set(self.alias_dev.values())
        dev_aliased = set(self.alias_ref.values())
        for r in R.nodes:
            if r["i"] in self.pairs or r["i"] in ref_aliased:
                continue
            if r["kind"] or (r["painted"] and r["kids"]):
                self.add("structure", "high", r, None, "presence", describe(r), None,
                         f"MISSING in DEV: {describe(r)}")
        for d in D.nodes:
            if d["i"] in self.inv or d["i"] in dev_aliased:
                continue
            if d["kind"] or (d["painted"] and d["kids"]):
                self.add("structure", "high", None, d, "presence", None, describe(d),
                         f"EXTRA in DEV (not in REF): {describe(d)}")
        # matched pairs. `vis` = pairs that are actually visible (leaves + painted boxes), after alias
        # substitution; geometry is only meaningful for these, never for invisible framework wrappers.
        self.vis = {0: 0}
        for ri, di in self.pairs.items():
            if ri == 0:
                continue
            r, d = R.by[ri], D.by[di]
            if ri in self.alias_ref:            # REF painted leaf <-> DEV painted wrapper
                pr, pd = r, D.by[self.alias_ref[ri]]
            elif di in self.alias_dev:          # REF painted wrapper <-> DEV painted leaf
                pr, pd = R.by[self.alias_dev[di]], d
            else:
                pr, pd = r, d
            visible_pair = bool(r["kind"]) or pr["painted"] or pd["painted"]
            if visible_pair:
                self.vis[pd["i"]] = pr["i"]
                self._geometry(pr, pd)
                self._paint(pr, pd)
                self._state(r, d)
            if r["kind"] == "text" and d["kind"] == "text":
                self._typography(r, d)
        self._hover_all()

    def _geometry(self, r, d):
        rb, db = r["box"], d["box"]
        names = ("x", "y", "width", "height")
        deltas = [round(db[k] - rb[k], 1) for k in range(4)]
        self.residual += sum(abs(x) for x in deltas)   # sub-tolerance drift, used to keep patches exact
        bad = [names[k] for k in range(4) if abs(deltas[k]) > self.tol]
        if bad:
            sev = "high" if max(abs(x) for x in deltas) > 8 else "medium"
            self.add("geometry", sev, r, d, "box", rb, db,
                     "box " + ", ".join(f"{names[k]} {deltas[k]:+}px" for k in range(4) if names[k] in bad),
                     delta=dict(zip(names, deltas)))

    def _typography(self, r, d):
        rs, ds = r["st"], d["st"]
        rt, dt = rendered_text(r), rendered_text(d)
        if rt != dt:
            if rt.casefold() == dt.casefold():
                self.add("typography", "medium", r, d, "text-transform", rs.get("text-transform"), ds.get("text-transform"),
                         f"letter case differs: REF '{rt[:40]}' vs DEV '{dt[:40]}'",
                         fixable=("text-transform", rs.get("text-transform"), None))
            else:
                self.add("structure", "high", r, d, "text", rt[:200], dt[:200], "TEXT CONTENT differs")
        if primary_family(rs.get("font-family")) != primary_family(ds.get("font-family")):
            self.add("typography", "high", r, d, "font-family", rs.get("font-family"), ds.get("font-family"),
                     f"font-family: REF {primary_family(rs.get('font-family'))} vs DEV {primary_family(ds.get('font-family'))}",
                     fixable=("font-family", rs.get("font-family"), None))
        self._len(r, d, "font-size", self.cfg["font_tol"], "typography", "high")
        rfs, dfs, rlh, dlh = px(rs.get("font-size")), px(ds.get("font-size")), px(rs.get("line-height")), px(ds.get("line-height"))
        lh_follows_fs = (rfs and dfs and rlh and dlh and abs(rfs - dfs) > self.cfg["font_tol"]
                         and abs(rlh / rfs - dlh / dfs) < 0.01)
        if str(rs.get("font-weight")) != str(ds.get("font-weight")):
            self.add("typography", "medium", r, d, "font-weight", rs.get("font-weight"), ds.get("font-weight"),
                     f"font-weight: REF {rs.get('font-weight')} vs DEV {ds.get('font-weight')}",
                     fixable=("font-weight", rs.get("font-weight"), None))
        for prop in ("font-style", "text-decoration-line", "white-space"):
            if norm_ws(rs.get(prop)) != norm_ws(ds.get(prop)):
                self.add("typography", "medium", r, d, prop, rs.get(prop), ds.get(prop), f"{prop} differs",
                         fixable=(prop, rs.get(prop), None))
        if not lh_follows_fs:   # unitless line-height scales with font-size: fixing font-size fixes it
            self._len(r, d, "line-height", self.cfg["lh_tol"], "typography")
        ra, da = (rs.get("letter-spacing") or "normal"), (ds.get("letter-spacing") or "normal")
        pa = 0.0 if ra == "normal" else px(ra)
        pb = 0.0 if da == "normal" else px(da)
        if pa is not None and pb is not None and abs(pa - pb) > self.cfg["ls_tol"]:
            self.add("typography", "medium", r, d, "letter-spacing", ra, da, f"letter-spacing: REF {ra} vs DEV {da}",
                     fixable=("letter-spacing", ra, None), delta=round(pb - pa, 2))
        if r["lines"] > 1 or d["lines"] > 1:
            ta = {"start": "left", "end": "right", "-webkit-left": "left", "-webkit-center": "center",
                  "-webkit-right": "right"}
            a, b = ta.get(rs.get("text-align"), rs.get("text-align")), ta.get(ds.get("text-align"), ds.get("text-align"))
            if a != b:
                self.add("typography", "medium", r, d, "text-align", a, b, f"text-align: REF {a} vs DEV {b}",
                         fixable=("text-align", a, None))
        self._color(r, d, "color", "typography")
        if norm_ws(rs.get("text-shadow")) != norm_ws(ds.get("text-shadow")):
            self.add("typography", "low", r, d, "text-shadow", rs.get("text-shadow"), ds.get("text-shadow"),
                     "text-shadow differs", fixable=("text-shadow", rs.get("text-shadow"), None))
        if r["lines"] != d["lines"]:
            self.add("typography", "high", r, d, "line-count", r["lines"], d["lines"],
                     f"line wrap: REF {r['lines']} line(s) vs DEV {d['lines']}")

    def _paint(self, r, d):
        rs, ds = r["st"], d["st"]
        self._color(r, d, "background-color", "paint")
        rg = "gradient" in (rs.get("background-image") or "")
        dg = "gradient" in (ds.get("background-image") or "")
        if rg or dg:
            if norm_ws(rs.get("background-image")) != norm_ws(ds.get("background-image")):
                self.add("paint", "medium", r, d, "background-image", rs.get("background-image"), ds.get("background-image"),
                         "gradient differs", fixable=("background-image", rs.get("background-image"), None))
        elif bool(r.get("bgimg")) != bool(d.get("bgimg")):
            self.add("paint", "high", r, d, "background-image", r.get("bgimg") or "none", d.get("bgimg") or "none",
                     "background image present on one side only")
        elif r.get("bgimg") and r["bgimg"] != d["bgimg"] and ham(r.get("dh"), d.get("dh")) > 18:
            self.add("paint", "high", r, d, "background-image", r["bgimg"], d["bgimg"], "background image asset differs")
        if r.get("bgimg") and d.get("bgimg"):
            for prop in ("background-size", "background-position"):
                if norm_ws(rs.get(prop)) != norm_ws(ds.get(prop)):
                    self.add("paint", "medium", r, d, prop, rs.get(prop), ds.get(prop), f"{prop} differs",
                             fixable=(prop, rs.get(prop), None))
        for side in ("top", "right", "bottom", "left"):
            rw, dw = px(rs.get(f"border-{side}-width")) or 0, px(ds.get(f"border-{side}-width")) or 0
            rv = rw if rs.get(f"border-{side}-style") not in ("none", "hidden") else 0
            dv = dw if ds.get(f"border-{side}-style") not in ("none", "hidden") else 0
            if abs(rv - dv) > 0.5:
                self.add("paint", "medium", r, d, f"border-{side}", f"{rv}px {rs.get(f'border-{side}-style')}",
                         f"{dv}px {ds.get(f'border-{side}-style')}", f"border-{side} differs",
                         fixable=(f"border-{side}", f"{fmt_px(rv)} {rs.get(f'border-{side}-style')} {rs.get(f'border-{side}-color')}" if rv else "0", None))
            elif rv:
                self._color(r, d, f"border-{side}-color", "paint")
        corners = ("top-left", "top-right", "bottom-right", "bottom-left")
        rr_ = [rs.get(f"border-{c}-radius") for c in corners]
        dr_ = [ds.get(f"border-{c}-radius") for c in corners]
        if len(set(rr_)) == 1 and len(set(dr_)) == 1:
            a, b = px(rr_[0]), px(dr_[0])
            if (a is None or b is None) and rr_[0] != dr_[0] or (a is not None and b is not None and abs(a - b) > 1.0):
                self.add("paint", "medium", r, d, "border-radius", rr_[0], dr_[0],
                         f"border-radius: REF {rr_[0]} vs DEV {dr_[0]}", fixable=("border-radius", rr_[0], None))
        else:
            for c in corners:
                self._len(r, d, f"border-{c}-radius", 1.0, "paint")
        if norm_ws(rs.get("box-shadow")) != norm_ws(ds.get("box-shadow")):
            a, b = rs.get("box-shadow") or "none", ds.get("box-shadow") or "none"
            na = [float(x) for x in re.findall(r"(-?[\d.]+)px", a)]
            nb = [float(x) for x in re.findall(r"(-?[\d.]+)px", b)]
            if (a == "none") != (b == "none") or len(na) != len(nb) or any(abs(x - y) > 1 for x, y in zip(na, nb)) \
                    or color_de(a, b) > self.cfg["color_de"]:
                self.add("paint", "medium", r, d, "box-shadow", a, b, "box-shadow differs", fixable=("box-shadow", a, None))
        try:
            ro, do = float(rs.get("opacity") or 1), float(ds.get("opacity") or 1)
            if abs(ro - do) > 0.05:
                self.add("paint", "medium", r, d, "opacity", ro, do, "opacity differs", fixable=("opacity", str(ro), None))
        except ValueError:
            pass
        if norm_ws(rs.get("filter")) != norm_ws(ds.get("filter")):
            self.add("paint", "low", r, d, "filter", rs.get("filter"), ds.get("filter"), "filter differs",
                     fixable=("filter", rs.get("filter"), None))
        if r["kind"] == "img" and d["kind"] == "img":
            if r.get("img") != d.get("img") and ham(r.get("dh"), d.get("dh")) > 18:
                self.add("paint", "high", r, d, "asset", r.get("img"), d.get("img"),
                         f"WRONG IMAGE: REF {r.get('img')} vs DEV {d.get('img')} (visual hash distance {ham(r.get('dh'), d.get('dh'))})")
            for prop in ("object-fit", "object-position"):
                if norm_ws(rs.get(prop)) != norm_ws(ds.get(prop)):
                    self.add("paint", "medium", r, d, prop, rs.get(prop), ds.get(prop), f"{prop} differs",
                             fixable=(prop, rs.get(prop), None))
        if r["kind"] == "svg" or d["kind"] == "svg":
            same_shape = r.get("svg") and d.get("svg") and r["svg"]["h"] == d["svg"]["h"]
            if not same_shape and ham(r.get("dh"), d.get("dh")) > 12:
                self.add("paint", "high", r, d, "icon", (r.get("svg") or {}).get("n"), (d.get("svg") or {}).get("n"),
                         "ICON SHAPE differs (svg path / glyph)")
            if r.get("svg") and d.get("svg"):
                for prop in ("fill", "stroke"):
                    if color_de(r["svg"][prop], d["svg"][prop]) > self.cfg["color_de"]:
                        self.add("paint", "medium", r, d, prop, hex_of(r["svg"][prop]), hex_of(d["svg"][prop]),
                                 f"icon {prop} differs", fixable=(prop, r["svg"][prop], " svg *"))
            self._color(r, d, "color", "paint")
        for w in ("before", "after"):
            pr, pd = r.get(w), d.get(w)
            if bool(pr) != bool(pd):
                self.add("paint", "high", r, d, f"::{w}", pr and pr["content"], pd and pd["content"],
                         f"pseudo ::{w} present on one side only (icon / decoration)")
            elif pr and pd:
                if pr["content"] != pd["content"]:
                    self.add("paint", "high", r, d, f"::{w} content", pr["content"], pd["content"], f"::{w} glyph/content differs",
                             fixable=("content", pr["content"], f"::{w}"))
                for prop in ("width", "height", "font-size", "border-top-width", "border-top-left-radius"):
                    self._len(r, d, prop, self.tol, "paint", node_r=pr, node_d=pd, pseudo=f"::{w}")
                for prop in ("color", "background-color", "border-top-color"):
                    self._color(r, d, prop, "paint", rs=pr, ds=pd, pseudo=f"::{w}")
                if norm_ws(pr["transform"]) != norm_ws(pd["transform"]):
                    self.add("paint", "medium", r, d, f"::{w} transform", pr["transform"], pd["transform"],
                             f"::{w} transform differs", fixable=("transform", pr["transform"], f"::{w}"))

    def _state(self, r, d):
        for k in ("expanded", "selected", "checked"):
            a, b = r["aria"].get(k), d["aria"].get(k)
            if a is not None and str(a).lower() != str(b).lower():
                self.add("state", "high", r, d, f"aria-{k}", a, b, f"STATE aria-{k}: REF {a} vs DEV {b}")

    def _hover_all(self):
        """Compare what links / buttons look like while hovered (colour, background, border, shadow, transform,
        underline, opacity). Only properties that change on hover on either side are compared."""
        R, D = self.R, self.D
        rh, dh = R.data.get("hover") or {}, D.data.get("hover") or {}
        if not rh or not dh:
            return
        cand = list(self.pairs.items()) + list(self.alias_ref.items()) + [(ri, di) for di, ri in self.alias_dev.items()]
        seen = set()
        for ri, di in cand:
            r, d = R.by.get(ri), D.by.get(di)
            if r is None or d is None or r.get("hv") is None or d.get("hv") is None or (r["hv"], d["hv"]) in seen:
                continue
            seen.add((r["hv"], d["hv"]))
            a, b = rh.get(str(r["hv"])), dh.get(str(d["hv"]))
            if not a or not b:
                continue
            for p in HOVER_PROPS:
                if norm_ws(a["base"][p]) == norm_ws(a["hover"][p]) and norm_ws(b["base"][p]) == norm_ws(b["hover"][p]):
                    continue
                rv, dv = a["hover"][p], b["hover"][p]
                if p in ("color", "background-color", "border-top-color"):
                    if color_de(rv, dv) <= self.cfg["color_de"]:
                        continue
                    rs_, ds_ = hex_of(rv), hex_of(dv)
                elif p == "opacity":
                    try:
                        if abs(float(rv) - float(dv)) <= 0.05:
                            continue
                    except ValueError:
                        pass
                    rs_, ds_ = rv, dv
                else:
                    if norm_ws(rv) == norm_ws(dv):
                        continue
                    rs_, ds_ = rv, dv
                prop = "border-color" if p == "border-top-color" else p
                self.add("state", "medium", r, d, f":hover {prop}", rs_, ds_,
                         f"on hover {prop}: REF {rs_} vs DEV {ds_}", fixable=(prop, rv, ":hover"))


# ----------------------------------------------------------------------------- raster

def load_rgb(p):
    return np.asarray(Image.open(p).convert("RGB"))


def raster_compare(ref, dev, Rsnap, Dsnap, rcfg):
    h, w = min(ref.shape[0], dev.shape[0]), min(ref.shape[1], dev.shape[1])
    a = ref[:h, :w].astype(np.int16)
    b = dev[:h, :w].astype(np.int16)
    s = int(rcfg["shift"])
    thr = np.full((h, w), rcfg["thr"], np.int16)
    for S in (Rsnap, Dsnap):
        if S is None:
            continue
        for n in S.nodes:
            if n["kind"] == "img" or n.get("bgimg"):
                x, y, bw, bh = (int(round(v)) for v in n["box"])
                thr[max(0, y):max(0, y + bh), max(0, x):max(0, x + bw)] = rcfg["img_thr"]

    def min_shift_diff(p, q):
        qp = np.pad(q, ((s, s), (s, s), (0, 0)), mode="edge")
        best = np.full((h, w), 32767, np.int16)
        for dy in range(-s, s + 1):
            for dx in range(-s, s + 1):
                sh = qp[s + dy:s + dy + h, s + dx:s + dx + w]
                np.minimum(best, np.abs(p - sh).max(axis=2), out=best)
        return best
    mism = (min_shift_diff(a, b) > thr) | (min_shift_diff(b, a) > thr)
    ratio = float(mism.mean()) if mism.size else 0.0
    dil = cv2.dilate(mism.astype(np.uint8), np.ones((5, 5), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(dil, 8)
    regions = []
    for i in range(1, n):
        x, y, ww, hh, _ = (int(v) for v in stats[i])
        px_count = int(mism[y:y + hh, x:x + ww][lab[y:y + hh, x:x + ww] == i].sum())
        if px_count < rcfg["min_region_px"]:
            continue
        cx, cy = x + ww / 2, y + hh / 2

        def owner(S):
            if S is None:
                return None
            best = None
            for nd in S.nodes:
                bx, by, bw, bh = nd["box"]
                if bx <= cx <= bx + bw and by <= cy <= by + bh:
                    area = bw * bh
                    if best is None or area < best[0]:
                        best = (area, nd)
            return best[1] if best else None
        dn, rn = owner(Dsnap), owner(Rsnap)
        regions.append({"box": [x, y, ww, hh], "mismatch_px": px_count,
                        "dev_node": dn["i"] if dn else None, "dev_selector": dn["sel"] if dn else None,
                        "dev_element": describe(dn) if dn else None,
                        "ref_element": describe(rn) if rn else None})
    regions.sort(key=lambda z: -z["mismatch_px"])

    def border_bg(img):
        k = max(2, min(img.shape[:2]) // 100)
        v = np.concatenate([img[:k].reshape(-1, 3), img[-k:].reshape(-1, 3), img[:, :k].reshape(-1, 3), img[:, -k:].reshape(-1, 3)])
        return np.median(v, axis=0)
    bga, bgb = border_bg(ref), border_bg(dev)
    tone_de = math.dist(_lab(*bga), _lab(*bgb))
    failed = []
    tol = rcfg.get("size_tol", 2)
    if abs(ref.shape[0] - dev.shape[0]) > tol or abs(ref.shape[1] - dev.shape[1]) > tol:
        failed.append("size_mismatch")
    if ratio > rcfg["max_ratio"]:
        failed.append("pixel_ratio")
    if regions and regions[0]["mismatch_px"] > rcfg["max_region_px"]:
        failed.append("local_region")
    if tone_de > 3:
        failed.append("background_tone")
    return {"status": "FAIL" if failed else "PASS", "failed": failed, "compared_area": [w, h],
            "ref_size": [int(ref.shape[1]), int(ref.shape[0])], "dev_size": [int(dev.shape[1]), int(dev.shape[0])],
            "mismatch_ratio": round(ratio, 5), "background_tone_dE": round(tone_de, 2),
            "regions": regions[:25], "config": rcfg}, mism


def save_visuals(ref, dev, mism, issues, out_dir, tag):
    out_dir = Path(out_dir)
    h = max(ref.shape[0], dev.shape[0])

    def pad(img):
        if img.shape[0] == h:
            return img.copy()
        return np.vstack([img, np.full((h - img.shape[0], img.shape[1], 3), 200, np.uint8)])
    A, B = pad(ref), pad(dev)
    over = (0.35 * pad(dev)).astype(np.uint8)
    if mism is not None:
        mh, mw = mism.shape
        over[:mh, :mw][mism] = [255, 0, 0]
    for iss in issues:
        col = {"structure": (220, 0, 220), "geometry": (255, 140, 0), "typography": (0, 120, 255),
               "paint": (0, 170, 0), "state": (200, 0, 0)}.get(iss["category"], (255, 0, 0))
        for img, box in ((A, iss.get("ref_box")), (B, iss.get("dev_box"))):
            if box:
                x, y, w, hh = (int(round(v)) for v in box)
                cv2.rectangle(img, (x, y), (x + max(w, 2), y + max(hh, 2)), col, 2)
    gap = np.full((h, 12, 3), 255, np.uint8)
    sbs = np.hstack([A, gap, B, gap, over])
    Image.fromarray(sbs).save(out_dir / f"compare-{tag}.png")
    Image.fromarray(over).save(out_dir / f"diff-{tag}.png")


# ----------------------------------------------------------------------------- fix synthesis

FS_OWNERS = [
    ("section", "[section]", "padding, bg, bg_color, height"),
    ("row", "[row]", "width / custom_width, col_style, col_bg, h_align, v_align, padding"),
    ("col-inner", "[col]", "padding (inner), bg_color, text_align"),
    ("col", "[col]", "span / span__sm / span__md, margin, padding"),
    ("banner", "[ux_banner]", "height, height__sm, bg_pos"),
    ("text-box", "[text_box]", "width, width__sm, position_x, position_y, padding, text_align"),
    ("stack", "[ux_stack]", "direction, distribute, gap, align"),
    ("is-divider", "[divider]", "width, height, margin, color, align"),
    ("gap-element", "[gap]", "height, height__sm"),
    ("icon-box", "[featured_box]", "img_width, pos, icon_border, margin"),
    ("button", "[button]", "style, size, radius, padding, letter_case"),
    ("img", "[ux_image]", "width, height (ratio), image_size, margin"),
    ("slider", "[ux_slider] / [ux_products] / [blog_posts]", "slide_width, nav_style, bullets, columns"),
    ("accordion", "[accordion]", "auto_open"),
    ("tabbed-content", "[tabgroup]", "style, align"),
    ("ux-menu", "[ux_menu]", "divider, style"),
    ("product-small", "[ux_products]", "columns, image_height, text_align"),
]


def owner_hint(S: Snap, n):
    cur = n
    hops = 0
    while cur is not None and hops < 8:
        for cls, sc, attrs in FS_OWNERS:
            if cls in cur["cls"]:
                return {"shortcode": sc, "attributes": attrs, "element": describe(cur), "hops": hops}
        cur = S.by.get(cur["p"])
        hops += 1
    return None


SHORTCODE_PREFERRED = {
    ("[section]", "padding-top"), ("[section]", "padding-bottom"), ("[gap]", "height"),
    ("[col]", "padding-top"), ("[col]", "padding-bottom"), ("[col]", "padding-left"), ("[col]", "padding-right"),
    ("[ux_banner]", "height"), ("[divider]", "width"), ("[divider]", "height"),
}


class FixPlan:
    """Turns issues into concrete DEV-side CSS declarations (selector + property + value)."""

    def __init__(self, diff: Diff, root_sel, tried=None):
        self.d = diff
        self.root_sel = root_sel
        self.tried = tried or {}
        self.fixes = {}
        self.manual = []
        self._build()

    def full_sel(self, n, pseudo=None):
        s = self.root_sel if not n["sel"] else (n["sel"] if n["sel"].startswith("#") else f"{self.root_sel} > {n['sel']}")
        return s + (pseudo or "")

    def add(self, n, prop, value, why, issue=None, kind="style", pseudo=None):
        key = (self.full_sel(n, pseudo), prop)
        if key in self.fixes:
            return
        own = owner_hint(self.d.D, n)
        pref = bool(own and (own["shortcode"], prop) in SHORTCODE_PREFERRED and own["hops"] == 0)
        self.fixes[key] = {"selector": key[0], "property": prop, "value": value, "why": why, "issue": issue,
                           "kind": kind, "dev_node": n["i"], "rel": n["sel"], "pseudo": pseudo or "",
                           "flatsome_owner": own, "prefer_shortcode": pref}

    def _build(self):
        D, R, inv = self.d.D, self.d.R, self.d.inv
        tol = self.d.tol
        # 1) typography / paint: copy the REF computed value
        for iss in self.d.issues:
            if iss["category"] in ("typography", "paint", "state") and iss.get("css_fix") and iss["dev_node"] is not None:
                prop, value, pseudo = iss["css_fix"]
                if value in (None, ""):
                    continue
                if prop == "font-family":
                    self.manual.append({"issue": iss["id"], "action": f"load / enqueue font '{primary_family(value)}' "
                                        "(Flatsome > Advanced > Custom fonts or child theme @font-face) if not loaded"})
                self.add(D.by[iss["dev_node"]], prop, value, iss["message"], iss["id"], iss["category"], pseudo)
            elif iss["category"] != "geometry" and not iss.get("css_fix"):
                self.manual.append({"issue": iss["id"], "action": manual_action(iss, D, R)})
        # 2) geometry: local gaps / insets / sizes, anchored ONLY on visible nodes (leaves, painted boxes, root).
        #    Structure first: nothing below a missing / extra / re-worded element gets a spacing fix,
        #    because that element will move everything under it once it is repaired.
        vis = self.d.vis
        ref_cut, dev_cut = float("inf"), float("inf")
        self.structure_pending = False
        for iss in self.d.issues:
            if iss["category"] == "structure":
                self.structure_pending = True
                if iss.get("ref_box"):
                    ref_cut = min(ref_cut, iss["ref_box"][1])
                if iss.get("dev_box"):
                    dev_cut = min(dev_cut, iss["dev_box"][1])
        self.deferred = 0
        matched = sorted((D.by[i] for i in vis if i != 0), key=lambda n: n["i"])
        for d in matched:
            r = R.by[vis[d["i"]]]
            if r["box"][1] + r["box"][3] > ref_cut + tol or d["box"][1] + d["box"][3] > dev_cut + tol:
                self.deferred += 1
                continue
            A = self._nearest_matched_anc(d)
            Ar = R.by[vis[A["i"]]]
            self._vertical(d, r, A, Ar, matched, tol)
            self._horizontal(d, r, A, Ar, tol)
        if not self.structure_pending:
            for c in [D.root] + [n for n in matched if n["painted"] and n["kids"]]:
                self._bottom(c, R.by[vis[c["i"]]], tol)
        if self.deferred:
            self.manual.append({"issue": "-", "action": f"{self.deferred} geometry fix(es) deferred until the structure "
                                "issues above are repaired (they move everything below them). Rerun after fixing."})

    def _nearest_matched_anc(self, n):
        D, vis = self.d.D, self.d.vis
        cur = D.by.get(n["p"])
        while cur is not None and cur["i"] not in vis:
            cur = D.by.get(cur["p"])
        return cur or D.root

    def _branch(self, anc_i, n):
        D = self.d.D
        cur = n
        while cur["p"] != anc_i and cur["p"] in D.by:
            cur = D.by[cur["p"]]
        return cur

    def _cur(self, n, prop):
        return px(n["st"].get(prop)) or 0.0

    def _vertical(self, d, r, A, Ar, matched, tol):
        D, R, inv = self.d.D, self.d.R, self.d.vis
        best = None
        dx, dy, dw, dh = d["box"]
        for m in matched:
            if m["i"] == d["i"] or m["i"] in d["anc"] or d["i"] in m["anc"] or A["i"] not in m["anc"] | {0}:
                continue
            mx, my, mw, mh = m["box"]
            if my + mh > dy + 1 or min(mx + mw, dx + dw) - max(mx, dx) <= 0:
                continue
            key = (my + mh, m["depth"])
            if best is None or key > best[0]:
                best = (key, m)
        if best:
            m = best[1]
            rm = R.by[inv[m["i"]]]
            gap_dev = dy - (m["box"][1] + m["box"][3])
            gap_ref = r["box"][1] - (rm["box"][1] + rm["box"][3])
            delta = gap_ref - gap_dev
            if abs(delta) > tol:
                lca = max((a for a in d["anc"] & (m["anc"] | {m["i"]})), key=lambda a: D.by[a]["depth"])
                br = self._branch(lca, d)
                key = (self.full_sel(br), "margin-top")
                if self.tried.get(key, {}).get("ineffective"):
                    prev = self._branch(lca, m)
                    self.add(prev, "margin-bottom", "0px", "collapse guard for gap fix", kind="spacing")
                    val = self._cur(br, "margin-top") + delta + self._cur(prev, "margin-bottom")
                else:
                    val = self._cur(br, "margin-top") + delta
                self.add(br, "margin-top", fmt_px(val),
                         f"gap above '{describe(d)}' is {gap_dev:.1f}px, REF {gap_ref:.1f}px", kind="spacing")
            return
        off_dev = dy - A["box"][1]
        off_ref = r["box"][1] - Ar["box"][1]
        delta = off_ref - off_dev
        # padding of a painted box (card, button, banner) is directly visible and accumulates when
        # boxes stack, so it is repaired exactly instead of within the +/-tol band
        if abs(delta) <= (0.5 if A["painted"] and A["i"] != 0 else tol):
            return
        br = self._branch(A["i"], d)
        first = A["kids"] and A["kids"][0] == br["i"]
        nv = self._cur(A, "padding-top") + delta
        why = f"offset of '{describe(d)}' from top of its container is {off_dev:.1f}px, REF {off_ref:.1f}px"
        if first and nv >= 0 and not self.tried.get((self.full_sel(A), "padding-top"), {}).get("ineffective"):
            self.add(A, "padding-top", fmt_px(nv), why, kind="spacing")
        else:
            self.add(br, "margin-top", fmt_px(self._cur(br, "margin-top") + delta), why, kind="spacing")

    def _horizontal(self, d, r, A, Ar, tol):
        dx, dy, dw, dh = d["box"]
        rx, ry, rw, rh = r["box"]
        Adw = A["box"][2] - Ar["box"][2]
        width_bad = abs(dw - rw) > tol and not (abs(Adw - (dw - rw)) <= tol and A["i"] != 0)
        rigid = d["kind"] in ("img", "svg", "deco", "control") or (d["painted"] and d["kids"])
        if width_bad and rigid:
            st = d["st"]
            w = rw
            if st.get("box-sizing") == "content-box":
                w -= sum(self._cur(d, p) for p in ("padding-left", "padding-right", "border-left-width", "border-right-width"))
            self.add(d, "width", fmt_px(w), f"width {dw:.1f}px, REF {rw:.1f}px", kind="size")
            par = self.d.D.by.get(d["p"])
            if par and "flex" in (par["st"].get("display") or "") and "row" in (par["st"].get("flex-direction") or "row"):
                pct = 100.0 * rw / max(1.0, par["box"][2])
                self.add(d, "flex-basis", f"{pct:.4f}%", "flex item width", kind="size")
                self.add(d, "max-width", f"{pct:.4f}%", "flex item width", kind="size")
            elif (px(st.get("max-width")) or 1e9) < rw:
                self.add(d, "max-width", "none", "max-width blocks REF width", kind="size")
        elif width_bad and d["kind"] == "text":
            if dw > rw:
                self.add(d, "max-width", fmt_px(rw), f"text block {dw:.1f}px wide, REF {rw:.1f}px", kind="size")
            else:
                self.add(d, "max-width", "none", "text block narrower than REF", kind="size")
                self.add(d, "width", fmt_px(rw), f"text block {dw:.1f}px wide, REF {rw:.1f}px", kind="size")
        if abs(dh - rh) > tol and d["kind"] in ("img", "svg", "deco", "control"):
            self.add(d, "height", fmt_px(rh), f"height {dh:.1f}px, REF {rh:.1f}px", kind="size")
        adx = (dx - A["box"][0]) - (rx - Ar["box"][0])
        if A["painted"] and A["i"] != 0 and abs(Adw) <= tol and A["kids"] and self._branch(A["i"], d)["i"] == A["kids"][0]:
            if abs(adx) > 0.5:
                self.add(A, "padding-left", fmt_px(max(0.0, self._cur(A, "padding-left") - adx)),
                         f"inner left padding of '{describe(A)}' differs by {adx:+.1f}px", kind="spacing")
            rin = (A["box"][0] + A["box"][2] - dx - dw) - (Ar["box"][0] + Ar["box"][2] - rx - rw)
            if abs(rin) > 0.5 and d["kind"] == "text":
                self.add(A, "padding-right", fmt_px(max(0.0, self._cur(A, "padding-right") - rin)),
                         f"inner right padding of '{describe(A)}' differs by {rin:+.1f}px", kind="spacing")
        elif abs(adx) > tol and abs(Adw) <= tol:
            br = self._branch(A["i"], d)
            self.add(br, "margin-left", fmt_px(self._cur(br, "margin-left") - adx),
                     f"'{describe(d)}' is {adx:+.1f}px horizontally vs REF", kind="spacing")

    def _bottom(self, c, cr, tol):
        D, inv = self.d.D, self.d.vis
        desc = [D.by[i] for i in inv if c["i"] in D.by[i]["anc"]]
        if not desc:
            return
        last = max(desc, key=lambda n: n["box"][1] + n["box"][3])
        rl = self.d.R.by[inv[last["i"]]]
        gap_dev = c["box"][1] + c["box"][3] - (last["box"][1] + last["box"][3])
        gap_ref = cr["box"][1] + cr["box"][3] - (rl["box"][1] + rl["box"][3])
        delta = gap_ref - gap_dev
        if abs(delta) <= (0.5 if c["painted"] and c["i"] != 0 else tol):
            return
        key = (self.full_sel(c), "padding-bottom")
        if self.tried.get(key, {}).get("ineffective") or self._cur(c, "padding-bottom") + delta < 0:
            self.add(c, "height", fmt_px(cr["box"][3]) if c["st"].get("box-sizing") == "border-box" else
                     fmt_px(cr["box"][3] - self._cur(c, "padding-top") - self._cur(c, "padding-bottom")),
                     f"container height {c['box'][3]:.1f}px, REF {cr['box'][3]:.1f}px", kind="size")
            self.add(c, "min-height", "0px", "allow height fix", kind="size")
        else:
            self.add(c, "padding-bottom", fmt_px(self._cur(c, "padding-bottom") + delta),
                     f"space under last element is {gap_dev:.1f}px, REF {gap_ref:.1f}px", kind="spacing")


class ImageFixPlan(FixPlan):
    """Figma / screenshot REF: turn measured image findings into DEV declarations on the element underneath.
    The verification loop then keeps only what reduces the visible difference."""

    def __init__(self, res, root_sel, tried=None):
        from types import SimpleNamespace
        self.d = SimpleNamespace(D=res["D"])
        self.root_sel, self.tried = root_sel, tried or {}
        self.fixes, self.manual = {}, []
        self.deferred, self.structure_pending = 0, False
        for iss in res["issues"]:
            if iss["category"] == "visual":
                self._one(iss)

    def _boxes(self, iss):
        m = iss.get("metrics") or {}
        return m.get("boxes") or ([iss["dev_box"]] if iss.get("dev_box") else [])

    def _nodes(self, box, pred):
        D = self.d.D
        out = []
        for n in D.nodes:
            if n["i"] == 0 or not pred(n):
                continue
            x, y, w, h = n["box"]
            cy = y + h / 2
            # block elements (li, p, h*) are often much wider than their ink: require overlap + vertical centre
            overlaps = x < box[0] + box[2] + 2 and x + w > box[0] - 2
            if overlaps and box[1] - 2 <= cy <= box[1] + box[3] + 2:
                out.append(n)
        return out

    def _one(self, iss):
        D = self.d.D
        t, m = iss["property"], iss.get("metrics") or {}
        texts = lambda n: n["kind"] == "text"                        # noqa: E731
        if t == "text_size" and m.get("scale"):
            for b in self._boxes(iss):
                for n in self._nodes(b, texts):
                    fs = px(n["st"].get("font-size"))
                    if fs:
                        self.add(n, "font-size", fmt_px(round(fs * m["scale"] * 2) / 2), iss["message"], iss["id"], "typography")
        elif t == "text_color" and m.get("ref"):
            for b in self._boxes(iss):
                for n in self._nodes(b, texts):
                    self.add(n, "color", m["ref"], iss["message"], iss["id"], "typography")
        elif t == "text_weight":
            heavier_ref = m.get("ref_coverage", 0) > m.get("dev_coverage", 0)
            for b in self._boxes(iss):
                for n in self._nodes(b, texts):
                    try:
                        w = int(float(n["st"].get("font-weight") or 400))
                    except ValueError:
                        w = 400
                    nw = min(900, w + 300) if heavier_ref else max(100, w - 300)
                    self.add(n, "font-weight", str(nw), iss["message"], iss["id"], "typography")
        elif t == "text_align" and m.get("ref") in ("left", "right", "center", "justify"):
            for b in self._boxes(iss):
                for n in self._nodes(b, texts):
                    self.add(n, "text-align", m["ref"], iss["message"], iss["id"], "typography")
        elif t == "text_width" and m.get("ref_w") and m.get("dev_w"):
            # same glyph height, different line width: usually a 0.5-1px font-size or letter-spacing gap.
            # Candidate only — the verification loop keeps it only if the visible difference shrinks.
            k = m["ref_w"] / max(1.0, m["dev_w"])
            if 0.85 <= k <= 1.2:
                for b in self._boxes(iss):
                    for n in self._nodes(b, texts):
                        fs = px(n["st"].get("font-size"))
                        if fs:
                            self.add(n, "font-size", fmt_px(round(fs * k * 2) / 2), iss["message"], iss["id"], "typography")
        elif t == "spacing" and "gap_delta_px" in m:
            y = m.get("at_dev_y", iss["dev_box"][1] + 4 if iss.get("dev_box") else 0)
            cands = [n for n in D.nodes if n["i"] != 0 and abs(n["box"][1] - y) <= 4 and (n["kind"] or n["painted"] or n["kids"])]
            if cands:
                # outermost element that starts at this y: its margin-top controls the gap above the block
                n = min(cands, key=lambda n: (n["depth"], -n["box"][2]))
                self.add(n, "margin-top", fmt_px(self._cur(n, "margin-top") + m["gap_delta_px"]), iss["message"], iss["id"], "spacing")
        elif t == "spacing" and "top_delta_px" in m:
            self.add(D.root, "padding-top", fmt_px(max(0.0, self._cur(D.root, "padding-top") + m["top_delta_px"])),
                     iss["message"], iss["id"], "spacing")
        elif t == "indent" and m.get("indent_delta_px"):
            d = float(m["indent_delta_px"])
            for b in self._boxes(iss):
                lists = []
                for tn in self._nodes(b, texts):           # the list that holds the indented lines
                    cur = D.by.get(tn["p"])
                    while cur is not None and cur["tag"] not in ("ul", "ol"):
                        cur = D.by.get(cur["p"])
                    if cur is not None and cur not in lists:
                        lists.append(cur)
                if lists:
                    for n in lists:
                        np_ = self._cur(n, "padding-left") - d
                        self.add(n, "padding-left", fmt_px(0.0 if np_ < 4 else np_), iss["message"], iss["id"], "spacing")
                        if self._cur(n, "padding-left") < d:
                            self.add(n, "margin-left", fmt_px(self._cur(n, "margin-left") - (d - self._cur(n, "padding-left"))),
                                     iss["message"], iss["id"], "spacing")
                else:
                    for n in self._nodes(b, texts):
                        self.add(n, "margin-left", fmt_px(self._cur(n, "margin-left") - d), iss["message"], iss["id"], "spacing")
        elif t == "container_radius" and m.get("corner"):
            prop = {"tl": "border-top-left-radius", "tr": "border-top-right-radius",
                    "bl": "border-bottom-left-radius", "br": "border-bottom-right-radius"}[m["corner"]]
            self.add(D.root, prop, fmt_px(m["ref_radius"]), iss["message"], iss["id"], "paint")
            self.add(D.root, "overflow", "hidden", "clip content to the rounded frame", iss["id"], "paint")
        elif t == "grid_columns" and m.get("ref_side_by_side"):
            n = int(m["ref_side_by_side"])
            span = 12 // n if 12 % n == 0 else None
            rows = [x for x in D.nodes if "row" in x["cls"]] if D.nodes else []
            where = f" (DEV row: {rows[-1]['sel']})" if rows else ""
            self.manual.append({"issue": iss["id"], "action": f"{iss['message']}. Put the {n} columns in one [row]"
                                f"{' with span=' + str(span) + ' each' if span else ''}{where}; if the spans already fit, check "
                                "column max-width / padding / container width that pushes the last one down."})
        elif t == "region_scaled" and m.get("scale"):
            # the same content at another size: an image / media element -> its width; otherwise text -> font-size
            k = float(m["scale"])
            box = m.get("dev_box") or iss.get("dev_box")
            imgs = self._nodes(box, lambda n: n["kind"] in ("img", "svg")) if box else []
            if imgs:
                n = max(imgs, key=lambda n: n["box"][2] * n["box"][3])
                self.add(n, "width", fmt_px(round(n["box"][2] / k)), iss["message"], iss["id"], "size")
                self.add(n, "max-width", "none" if k < 1 else "100%", "allow the REF size", iss["id"], "size")
                self.add(n, "height", "auto", "keep the aspect ratio", iss["id"], "size")
            elif box and 0.6 <= k <= 1.6:
                for n in self._nodes(box, texts):
                    fs = px(n["st"].get("font-size"))
                    if fs:
                        self.add(n, "font-size", fmt_px(round(fs / k * 2) / 2), iss["message"], iss["id"], "typography")
            else:
                self.manual.append({"issue": iss["id"], "action": f"{iss['message']}. {iss.get('hint', '')}"})
        elif t == "region_moved":
            # a column / block in another place is an arrangement fix (span, offset, alignment), not a nudge
            self.manual.append({"issue": iss["id"], "action": f"{iss['message']}. Fix the arrangement in UX Builder: "
                                "column span / offset, Row h_align / Col align, Section container (full width vs "
                                "boxed), text-align of the column; do not move it with margins or position."})
        elif t == "background_tone" and m.get("ref"):
            self.add(D.root, "background-color", m["ref"], iss["message"], iss["id"], "paint")
        elif t == "color_fill" and m.get("ref_color"):
            for b in self._boxes(iss):
                ns = self._nodes(b, lambda n: n["painted"])
                if ns:
                    n = min(ns, key=lambda n: n["box"][2] * n["box"][3])
                    self.add(n, "background-color", m["ref_color"], iss["message"], iss["id"], "paint")
        else:
            where = f" -> DEV {iss['element']} ({iss['dev_selector']})" if iss.get("dev_selector") else ""
            self.manual.append({"issue": iss["id"], "action": f"{iss['message']}. {iss.get('hint', '')}{where}"})


def make_plan(res, root_sel, tried, mode):
    plan = FixPlan(res["diff"], root_sel, tried) if mode == "live" else ImageFixPlan(res, root_sel, tried)
    plan.manual.extend({"issue": i["id"], "action": f"{i['message']}. {i['action']}"}
                       for i in res["issues"] if i["category"] == "quality")
    hygiene_fixes(plan, res["issues"], res["D"])
    ev = {i["id"]: i["css_evidence"] for i in res["issues"] if i.get("css_evidence")}
    for f in plan.fixes.values():               # where REF's value comes from, written next to the declaration
        e = ev.get(f.get("issue"))
        if e and e.get("ref") and "browser default" not in e["ref"]:
            f["ref_rule"] = e["ref"].replace("*/", "* /")
    return plan


def manual_action(iss, D, R):
    p = iss["property"]
    if p == "presence" and iss["ref"] and not iss["dev"]:
        return (f"ADD missing element {iss['ref']} at REF box {iss['ref_box']} — use a native Flatsome element "
                "(Text / Image / Icon / Button / Divider) inside the matching Row/Col, then rerun")
    if p == "presence":
        return f"REMOVE or hide extra DEV element {iss['dev']} (selector: {iss['dev_selector']})"
    if p == "text":
        return f"CHANGE text in UX Builder: '{iss['dev']}' -> '{iss['ref']}'"
    if p == "asset":
        return f"REPLACE image: DEV uses '{iss['dev']}', REF uses '{iss['ref']}' (upload REF asset, set in [ux_image]/[ux_banner])"
    if p == "background-image":
        return f"SET background image to REF asset '{iss['ref']}' on {iss['dev_selector'] or 'section'}"
    if p == "icon":
        return "REPLACE icon: DEV svg/glyph shape differs from REF (download REF svg, use [ux_image] / icon element)"
    if p.startswith("aria-"):
        return f"FIX initial state ({p} should be {iss['ref']}) — e.g. Accordion auto_open / tab active"
    if p == "line-count":
        return "line wrap differs — fix font/size first, then container width (rerun)"
    return iss["message"]


def fixes_to_css(fixes, important=frozenset()):
    by_sel = {}
    for f in fixes:
        imp = " !important" if (f["selector"], f["property"]) in important else ""
        note = f"  /* REF: {f['ref_rule'][:110]} */" if f.get("ref_rule") else ""
        by_sel.setdefault(f["selector"], []).append(f"  {f['property']}: {f['value']}{imp};{note}")
    return "\n".join(f"{sel} {{\n" + "\n".join(decls) + "\n}" for sel, decls in by_sel.items())


def score(issues):
    w = {"high": 5.0, "medium": 2.0, "low": 1.0}
    s = 0.0
    for i in issues:
        s += w.get(i["severity"], 1.0)
        d = i.get("delta")
        if isinstance(d, dict):
            s += min(10.0, sum(abs(v) for v in d.values()) / 20.0)
        elif isinstance(d, (int, float)):
            s += min(5.0, abs(d) / 20.0)
    return round(s, 2)


# ----------------------------------------------------------------------------- analysis

def gates_from(diff: Diff | None, raster, Rsnap_data, Dsnap_data, mode):
    g = {}
    cap_fail = []
    if Dsnap_data["capture"]["broken_images"]:
        cap_fail.append(f"DEV broken images: {Dsnap_data['capture']['broken_images'][:3]}")
    if Dsnap_data["doc"]["scrollWidth"] > Dsnap_data["doc"]["clientWidth"] + 1:
        cap_fail.append(f"DEV horizontal overflow: scrollWidth {Dsnap_data['doc']['scrollWidth']} > {Dsnap_data['doc']['clientWidth']}")
    if Dsnap_data["capture"]["fonts_status"] not in ("loaded", "n/a"):
        cap_fail.append("DEV fonts not loaded")
    warnings = []
    if Rsnap_data and Rsnap_data["capture"]["broken_images"]:
        warnings.append(f"REF broken images (check REF capture): {Rsnap_data['capture']['broken_images'][:3]}")
    if Rsnap_data and sorted(Rsnap_data["capture"].get("mask", [])) != sorted(Dsnap_data["capture"].get("mask", [])):
        cap_fail.append("REF and DEV were captured with different --mask lists (re-capture REF with the same masks)")
    if Dsnap_data["capture"].get("injected_css"):
        cap_fail.append("DEV measured with injected preview CSS (not a final measurement)")
    g["capture_integrity"] = {"status": "FAIL" if cap_fail else "PASS", "failures": cap_fail, "warnings": warnings}
    if mode == "live":
        for cat in ("structure", "geometry", "typography", "paint", "state"):
            items = [i["id"] for i in diff.issues if i["category"] == cat]
            g[cat] = {"status": "FAIL" if items else "PASS", "issue_count": len(items), "issues": items}
    else:
        rs, ds = raster["ref_size"], raster["dev_size"]
        bad = abs(rs[0] - ds[0]) > 2 or abs(rs[1] - ds[1]) > 2
        g["geometry_root"] = {"status": "FAIL" if bad else "PASS", "ref": rs, "dev": ds}
    g["visual"] = {"status": raster["status"], "failed": raster["failed"], "mismatch_ratio": raster["mismatch_ratio"],
                   "profile": raster["profile"]}
    return g


def quality_issues(ref_data, dev_data, vp_label):
    """Rendering-quality regressions of DEV (fallback font, blurry / stretched image, contrast). With a live REF
    only what is WORSE than REF is reported (parity, not an accessibility audit)."""
    dq = (dev_data or {}).get("quality") or {}
    rq = (ref_data or {}).get("quality") or {}
    if dq.get("error") or not dq:
        return []
    out = []

    def add(sev, prop, b, msg, action, ref=None, dev=None):
        out.append({"id": f"{vp_label}-Q{len(out) + 1:02d}", "category": "quality", "severity": sev, "property": prop,
                    "ref": ref, "dev": dev, "delta": None, "message": msg, "action": action, "ref_node": None,
                    "dev_node": None, "ref_box": None, "dev_box": b, "dev_selector": None, "element": prop, "css_fix": None})
    ref_ok = {f["family"].lower() for f in rq.get("fonts", []) if f.get("available")}
    for f in dq.get("fonts", []):
        if f.get("available") and not f.get("failed"):
            continue
        if rq and f["family"].lower() not in ref_ok and any(r["family"].lower() == f["family"].lower() for r in rq.get("fonts", [])):
            continue                                  # REF falls back the same way
        add("high", "font_fallback", f["box"],
            f"font '{f['family']}' ({f['weight']}) is not available on DEV — the browser draws a fallback font "
            f"({f['count']} text element(s), e.g. '{f['sample']}')" + (" — the font file failed to load" if f.get("failed") else ""),
            f"load '{f['family']}' weight {f['weight']} (Flatsome > Theme Options > Typography / custom @font-face in the "
            "child theme, check the font URL, CORS and the Vietnamese subset) before tuning sizes", dev=f["family"])
    ref_imgs = rq.get("images", [])
    for im in dq.get("images", []):
        if im.get("svg"):
            continue
        upscale = lambda x: max(x["rw"] / max(x["nw"], 1), x["rh"] / max(x["nh"], 1))   # noqa: E731 (cover crops too)
        up = upscale(im)
        twin = next((r for r in ref_imgs if r["src"].rsplit("/", 1)[-1] == im["src"].rsplit("/", 1)[-1]), None)
        if up > 1.25 and im["rw"] >= 48 and not (twin and upscale(twin) >= up * 0.95):
            add("medium", "image_low_res", im["box"],
                f"image is shown at {im['rw']}×{im['rh']}px but has only {im['nw']}×{im['nh']}px (×{up:.2f} upscaled → blurry)",
                "use a larger image size (WordPress: choose 'large'/'full' in the Image element, or regenerate thumbnails); "
                "for sharp retina rendering the file should be about 2× the shown width", ref=twin and [twin["nw"], twin["nh"]],
                dev=[im["nw"], im["nh"]])
        ar_n, ar_r = im["nw"] / max(im["nh"], 1), im["rw"] / max(im["rh"], 1)
        if im.get("fit") in ("fill", "") and abs(ar_n / max(ar_r, 1e-6) - 1) > 0.04 and im["rw"] >= 24:
            add("medium", "image_distorted", im["box"],
                f"image is stretched: file aspect {ar_n:.2f}, shown aspect {ar_r:.2f}",
                "set object-fit: cover (or contain) on the image, or give it height:auto / the REF aspect ratio")
    ref_c = {c["text"]: c for c in rq.get("contrast", []) if c.get("ratio")}
    low = []
    for c in dq.get("contrast", []):
        if not c.get("ratio") or c["ratio"] >= c["need"]:
            continue
        r = ref_c.get(c["text"])
        if rq and (r is None or r["ratio"] < r["need"] or c["ratio"] >= r["ratio"] * 0.9):
            continue                                  # REF is the same or also low: not a clone defect
        if not rq:
            continue                                  # design REF: contrast is the designer's choice
        low.append((c, r))
    if low:
        c, r = low[0]
        add("medium", "contrast", c["box"],
            f"text contrast dropped: '{c['text'][:30]}' {c['ratio']}:1 on DEV vs {r['ratio']}:1 on REF (needs {c['need']}:1)"
            + (f" — at {len(low)} places" if len(low) > 1 else ""),
            "match the text colour and the background behind it (a missing background / overlay usually causes this)",
            ref=r["ratio"], dev=c["ratio"])
    return out


HYGIENE_TEXT = {
    "edge": "text touches the screen edge (left {left}px / right {right}px; needs ≥ 10px gutter)",
    "tight": "text is jammed against the edge of its box (insets top/right/bottom/left {insets}px; needs ≥ {need}px)",
    "box_edge": "a rounded / bordered box touches the screen edge (left {left}px / right {right}px): its border or corner is cut",
    "orphan": "a single word '{word}' sits alone on the last line",
    "justify": "justified text in a {width}px column: uneven gaps between words",
    "small_text": "body text is {font}px (under 12px): hard to read",
    "line_height": "line-height {lh}px for {font}px text (under 1.2): lines are cramped",
    "spill": "content spills {by}px out of a box that is too short ({height}px — fixed height?): it runs into the next section",
    "overlap": "elements overlap: this is drawn over / under '{other}'",
}


def hygiene_issues(ref_data, dev_data, vp_label):
    """Basic UI defects on DEV that are wrong on any site (no gutter, text against its box edge, cut box, orphan,
    narrow justified text, tiny / cramped text). Fixed automatically. REF is checked the same way: the same
    defect on the same text in REF is treated as intended and skipped (rare)."""
    dh = (dev_data or {}).get("hygiene") or {}
    if not dh or dh.get("error"):
        return []
    rh = (ref_data or {}).get("hygiene") or {}
    ref_keys = {(i["type"], (i.get("text") or "")[:40]) for i in rh.get("issues", [])}
    out = []
    for h in dh.get("issues", []):
        if (h["type"], (h.get("text") or "")[:40]) in ref_keys:
            continue                                   # REF does the same: intended
        msg = HYGIENE_TEXT[h["type"]].format(**{k: v for k, v in h.items() if k != "type"})
        out.append({"id": f"{vp_label}-H{len(out) + 1:02d}", "category": "hygiene",
                    "severity": "high" if h["type"] in ("spill", "overlap") else "medium",
                    "property": h["type"], "ref": None, "dev": None, "delta": None,
                    "message": f"{msg} — '{(h.get('text') or '')[:40]}'", "hygiene": h, "ref_node": None, "dev_node": None,
                    "ref_box": None, "dev_box": h["box"], "dev_selector": None, "element": h["type"], "css_fix": None})
    return out


def hygiene_fixes(plan, issues, D):
    """CSS for hygiene issues, added to the plan so the verification loop keeps only what really helps."""
    by_hy = {n.get("hy"): n for n in D.nodes if n.get("hy")}
    # a column that gets a gutter moves every box inside it away from the screen edge too
    gutters = {by_hy[i["hygiene"]["hy"]]["i"] for i in issues
               if i["category"] == "hygiene" and i["hygiene"]["type"] == "edge" and i["hygiene"].get("hy") in by_hy}

    family = {"padding-inline": ("padding-left", "padding-right"), "padding-block": ("padding-top", "padding-bottom"),
              "margin-inline": ("margin-left", "margin-right"), "text-wrap": (), "text-align": (), "font-size": (),
              "line-height": (), "height": (), "min-height": (), "max-height": (), "position": (), "padding-top": ()}

    def add(n, prop, value, why, iid, kind):
        # a value measured on REF for the same element wins when it is larger than the hygiene minimum; the
        # hygiene rule is always added (a REF rule may later be quarantined by the verification loop, and the
        # defect must not come back). Paired shorthands are written after the REF longhands, so they win.
        sel = plan.full_sel(n)
        sides = family.get(prop, ())
        if sides:
            got = [px(plan.fixes[(sel, p)]["value"]) for p in sides if (sel, p) in plan.fixes]
            got = [g for g in got if g is not None]
            mine = [px(v) for v in str(value).split()]
            if got and all(m is not None for m in mine):
                v = fmt_px(max(got + mine))
                value = f"{v} {v}"
        elif (sel, prop) in plan.fixes:
            return                                   # same property measured on REF: keep the REF value
        plan.add(n, prop, value, why, iid, kind)

    def under_gutter(n):
        while n is not None:
            if n["i"] in gutters:
                return True
            n = D.by.get(n["p"])
        return False
    for iss in issues:
        if iss["category"] != "hygiene":
            continue
        h = iss["hygiene"]
        n = by_hy.get(h.get("hy"))
        if n is None:
            plan.manual.append({"issue": iss["id"], "action": iss["message"]})
            continue
        t, why, iid = h["type"], iss["message"], iss["id"]
        # paired sides are ONE rule (padding-inline / padding-block / margin-inline): a gutter is symmetric and the
        # prune step must keep or drop both sides together
        if t == "edge":
            side = max(h["pl"] + max(0, 15 - h["left"]), h["pr"] + max(0, 15 - h["right"]))
            add(n, "padding-inline", f"{fmt_px(side)} {fmt_px(side)}", why, iid, "spacing")
            add(n, "box-sizing", "border-box", "keep the width when padding is added", iid, "spacing")
        elif t == "tight":
            (it, ir, ib, il), (nv, nh), (pt, pr, pb, pl) = h["insets"], h["need"], h["pad"]
            if min(il, ir) < nh:
                v = max(pl + nh - il, pr + nh - ir, pl, pr)
                add(n, "padding-inline", f"{fmt_px(round(v))} {fmt_px(round(v))}", why, iid, "spacing")
            if min(it, ib) < nv:
                v = max(pt + nv - it, pb + nv - ib, pt, pb)
                add(n, "padding-block", f"{fmt_px(round(v))} {fmt_px(round(v))}", why, iid, "spacing")
            add(n, "box-sizing", "border-box", "padding inside the box", iid, "spacing")
        elif t == "box_edge":
            if under_gutter(n):
                continue                               # the column gutter already moves it off the edge
            m = max(h["ml"], h["mr"], 15)
            add(n, "margin-inline", f"{fmt_px(m)} {fmt_px(m)}", why, iid, "spacing")
            add(n, "max-width", f"calc(100% - {fmt_px(2 * m)})", "keep the box inside the screen", iid, "spacing")
        elif t == "orphan":
            add(n, "text-wrap", "balance" if (h.get("heading") or h.get("lines", 9) <= 4) else "pretty", why, iid, "typography")
        elif t == "justify":
            add(n, "text-align", "left", why, iid, "typography")
        elif t == "spill":
            # the box keeps its designed height as a minimum but grows with its content; an absolutely placed
            # layer inside it (banner content) goes back into the flow so it can push the box
            add(n, "height", "auto", why, iid, "size")
            add(n, "min-height", fmt_px(h["height"]), "keep the designed height as a minimum", iid, "size")
            add(n, "max-height", "none", why, iid, "size")
            if h.get("layer") and by_hy.get(h["layer"]):
                ln = by_hy[h["layer"]]
                add(ln, "position", "relative", "let the content push its box", iid, "size")
                add(n, "padding-top", "0px", "the height comes from the content now", iid, "size")
        elif t == "overlap":
            plan.manual.append({"issue": iid, "action": f"{why}. Usually a consequence of a box that is too short "
                                "(see spill), a negative margin, or absolute positioning: remove the fixed height / "
                                "negative margin, put the element back in the flow, or give the row room."})
        elif t == "small_text":
            add(n, "font-size", "13px", why, iid, "typography")
        elif t == "line_height":
            add(n, "line-height", "1.5", why, iid, "typography")


SHORTHAND_FIRST = {"padding": "padding-top", "margin": "margin-top", "border-radius": "border-top-left-radius",
                   "border-width": "border-top-width", "border-color": "border-top-color", "border-style": "border-top-style",
                   "border": "border-top-width", "background": "background-color", "gap": "row-gap", "inset": "top",
                   "font": "font-size", "outline": "outline-width", "flex": "flex-grow", "overflow": "overflow-x"}


def css_evidence(issues, R, D, ref_data, dev_data):
    """Attach the authored CSS behind every property difference: the winning rule on REF and on DEV
    (CSS-used extraction). Tells the fixer WHERE the value comes from: REF intent (e.g. `padding: 4%` in a media
    query) and the DEV rule that produces the wrong value (theme / plugin / UX Builder setting)."""
    ru = (ref_data or {}).get("css_used")
    du = (dev_data or {}).get("css_used")
    if not (ru and not ru.get("error")) and not (du and not du.get("error")):
        return
    import css_used

    def find(data, snap, i, prop, state, pseudo):
        if not data or data.get("error") or snap is None or i is None:
            return None
        n, via = snap.by.get(i), ""
        while n is not None and n.get("di") is not None:
            w = css_used.winner(data, n["di"], prop, state, pseudo)
            if w or state or pseudo:
                return css_used.describe(w) + via if w else None
            n, via = snap.by.get(n["p"]), " (inherited)"
        if not state and not pseudo:                 # set on an ancestor outside the section (body, :root...)
            cand = [r for r in data["rules"] if r.get("inherited") and r["active"] and prop in r["decl"]]
            if cand:
                r = max(cand, key=lambda r: r["order"])
                return css_used.describe({"selector": r["sel"], "value": r["decl"][prop][0], "important": r["decl"][prop][1],
                                          "media": r["media"], "sheet": r["sheet"]}) + " (inherited from the page)"
        return "no rule (browser default)"
    for iss in issues:
        prop, state, pseudo = iss.get("property") or "", "", ""
        if prop.startswith(":hover "):
            state, prop = ":hover", prop.split(" ", 1)[1]
        if "::" in prop:
            prop, rest = prop.split("::", 1)
            pseudo = "::" + rest
        if not re.fullmatch(r"[a-z][a-z-]*", prop) or prop in ("box", "presence", "text", "asset", "icon", "line-count"):
            continue
        lp = SHORTHAND_FIRST.get(prop, prop)
        ev = {}
        r_ = find(ru, R, iss.get("ref_node"), lp, state, pseudo)
        d_ = find(du, D, iss.get("dev_node"), lp, state, pseudo)
        if r_:
            ev["ref"] = r_
        if d_:
            ev["dev"] = d_
        if ev:
            iss["css_evidence"] = ev


def ten_band_breakdown(dmap, px_de):
    """Split vertical height into 10 horizontal bands (0-10% .. 90-100%) to localize pixel/layout drift (Mahanaicoach/ai-site-cloner)."""
    import numpy as np
    h, w = dmap.shape[:2]
    if h == 0 or w == 0:
        return {"bands": [], "worst_band": None}
    bands = []
    for b in range(10):
        y0 = int(round(b * h / 10))
        y1 = int(round((b + 1) * h / 10))
        if y1 <= y0:
            y1 = min(h, y0 + 1)
        slice_de = dmap[y0:y1, :]
        total_px = int(slice_de.size)
        diff_px = int(np.sum(slice_de > px_de)) if total_px else 0
        match_pct = round(100.0 * (1.0 - diff_px / max(1, total_px)), 2)
        mean_de = round(float(np.mean(slice_de)), 2) if total_px else 0.0
        bands.append({
            "band": f"{b * 10}-{(b + 1) * 10}%",
            "y_range": [y0, y1],
            "match_pct": match_pct,
            "diff_pixels": diff_px,
            "mean_de": mean_de,
        })
    worst = min(bands, key=lambda x: x["match_pct"]) if bands else None
    return {"bands": bands, "worst_band": worst}


def analyze(ref_data, dev_data, ref_png, dev_png, cfg, vp_label, mode):
    ref_img, dev_img = load_rgb(ref_png), load_rgb(dev_png)
    D = Snap(dev_data, dev_img)
    R = Snap(ref_data, ref_img) if mode == "live" else None
    diff = Diff(R, D, cfg, vp_label) if mode == "live" else None
    prof = "live" if mode == "live" else cfg.get("image_profile", "figma")
    vis = idf.compare(ref_img, dev_img, prof, cfg["tol"], dev_nodes=D.nodes, isolate=(mode != "live"))
    vissues = visual_issues(vis, vp_label, D, diff)
    px_de_thresh = idf.PROFILES[prof]["px_de"]
    mism = vis["_maps"]["dmap"] > px_de_thresh
    band_info = ten_band_breakdown(vis["_maps"]["dmap"], px_de_thresh)
    raster = {"status": vis["status"], "profile": prof,
              "failed": sorted({f["type"] for f in vis["findings"] if f["severity"] != "low"}),
              "mismatch_ratio": vis["metrics"]["visible_diff_ratio"], "metrics": vis["metrics"],
              "ref_size": [int(ref_img.shape[1]), int(ref_img.shape[0])],
              "dev_size": [int(dev_img.shape[1]), int(dev_img.shape[0])],
              "ten_band_breakdown": band_info,
              "findings": idf.public(vis)["findings"]}
    gates = gates_from(diff, raster, ref_data if mode == "live" else None, dev_data, mode)
    qissues = quality_issues(ref_data if mode == "live" else None, dev_data, vp_label)
    bad_q = [i["id"] for i in qissues if i["severity"] in ("high", "medium")]
    gates["quality"] = {"status": "FAIL" if bad_q else "PASS", "issues": bad_q,
                        "types": sorted({i["property"] for i in qissues})}
    hissues = hygiene_issues(ref_data if mode == "live" else None, dev_data, vp_label)
    gates["ux_hygiene"] = {"status": "FAIL" if hissues else "PASS", "issues": [i["id"] for i in hissues],
                           "types": sorted({i["property"] for i in hissues})}
    status = "PASS" if all(v["status"] == "PASS" for v in gates.values()) else "FAIL"
    issues = (diff.issues if diff else []) + vissues + qissues + hissues
    try:
        css_evidence(issues, R, D, ref_data if mode == "live" else None, dev_data)
    except Exception:  # noqa: BLE001 — evidence is advisory; never break a measurement
        pass
    return {"status": status, "gates": gates, "diff": diff, "raster": raster, "mism": mism, "issues": issues,
            "vis": vis, "ref_img": ref_img, "dev_img": dev_img, "R": R, "D": D}


def _inside_ratio(a, b):
    """Share of box a that lies inside box b."""
    ix = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
    return ix * iy / max(1, a[2] * a[3])


def visual_issues(vis, vp_label, D, diff):
    """Perceptual image findings -> issues anchored to DEV elements. With a live REF, findings already explained
    by a DOM issue at the same place are not repeated."""
    dom_boxes = [i["dev_box"] or i["ref_box"] for i in (diff.issues if diff else []) if (i["dev_box"] or i["ref_box"])]
    out = []
    for f in vis["findings"]:
        if f["severity"] == "low":
            continue
        if diff is not None and any(idf._iou(f["box"], b) >= 0.3 or _inside_ratio(f["box"], b) >= 0.6 for b in dom_boxes):
            continue        # already explained by a DOM issue at the same place
        node = f.get("dev_node") or {}
        dn = D.by.get(node.get("i")) if node else None
        m = f["metrics"]
        out.append({"id": f"{vp_label}-{f['id']}", "category": "visual", "severity": f["severity"], "property": f["type"],
                    "ref": m.get("ref") or m.get("ref_color") or m.get("ref_glyph_h") or m.get("ref_lines"),
                    "dev": m.get("dev") or m.get("dev_color") or m.get("dev_glyph_h") or m.get("dev_lines"),
                    "delta": m.get("gap_delta_px") or m.get("top_delta_px") or m.get("dx") or m.get("dy"),
                    "message": f["message"], "hint": f["hint"], "metrics": m,
                    "ref_node": None, "dev_node": dn["i"] if dn else None,
                    "ref_box": f["box"] if f.get("coords") == "ref" else None,
                    "dev_box": f["box"] if f.get("coords") != "ref" else None,
                    "dev_selector": dn["sel"] if dn else None, "element": describe(dn) if dn else f["type"], "css_fix": None})
    return out


# ----------------------------------------------------------------------------- verification loop

def verify_loop(browser, args, vp, ref_data, ref_png, out_dir, cfg, label, base_res, mode="live"):
    """Inject candidate CSS into DEV, re-measure, keep only what improves. Returns (rules, important, history)."""
    root_sel = args.dev_selector
    rules = {}          # (selector, prop) -> fix dict
    important = set()
    tried = {}
    history = [{"round": 0, "score": score(base_res["issues"]), "issues": len(base_res["issues"])}]
    cur_res = base_res
    best_score = history[0]["score"]
    for rnd in range(1, args.fix_rounds + 1):
        plan = make_plan(cur_res, root_sel, tried, mode)
        gen = generalize(browser, args, vp, plan.fixes)
        new = {k: v for k, v in gen.items()
               if not v.get("rejected") and not tried.get(k, {}).get("excluded")
               and (k not in rules or rules[k]["value"] != v["value"])}
        for k, v in gen.items():
            if v.get("rejected"):
                tried[k] = {"ineffective": True, "rejected": True}
        pending_imp = {k for k, t in tried.items() if t.get("ineffective") and not t.get("rejected")
                       and not t.get("blocked") and k not in important}
        if not new and not pending_imp:
            break
        trial = {**rules, **new}
        trial_imp = set(important) | {k for k in pending_imp if k in trial}
        css = fixes_to_css(trial.values(), trial_imp)
        (Path(out_dir) / f"_trial-{label}-r{rnd}.css").write_text(css, encoding="utf-8")
        png = Path(out_dir) / f"_trial-{label}-r{rnd}.png"
        snap = capture(browser, args.dev_url, root_sel, vp, png, css=css, actions=args.dev_actions, hide=args.hide)
        if snap.get("error"):
            for k in new:               # this batch breaks the section (e.g. collapses it): exclude it and go on
                tried[k] = {"excluded": True}
            continue
        res = analyze(ref_data, snap, ref_png, png, cfg, label, mode)
        sc = score(res["issues"])
        # effect check per declaration (did the browser actually apply the value?)
        D = res["D"]
        by_rel = {n["sel"]: n for n in D.nodes}
        for k, f in trial.items():
            if f["pseudo"]:
                continue
            ok = True
            for rel in f.get("members_rel", [f["rel"]]):
                n = by_rel.get(rel) if rel else D.root
                if n is None or f["property"] not in n["st"]:
                    continue
                got, want = n["st"].get(f["property"]), f["value"]
                pw_, pg = px(want), px(got)
                if pw_ is not None and pg is not None:
                    ok &= abs(pw_ - pg) <= 0.6
                elif not want.endswith("%"):
                    ok &= (norm_ws(got) == norm_ws(want) or color_de(got, want) <= 1.0)
            if not ok:
                tried[k] = {"ineffective": True, "blocked": k in trial_imp}
                for rel in f.get("members_rel", []):   # FixPlan looks up specific selectors
                    spec = root_sel if not rel else (rel if rel.startswith("#") else f"{root_sel} > {rel}")
                    tried[(spec, f["property"])] = {"ineffective": True}
        history.append({"round": rnd, "score": sc, "issues": len(res["issues"]), "rules": len(trial),
                        "important": len(trial_imp)})
        if sc < best_score - 1e-6:
            best_score = sc
            rules, important, cur_res = trial, trial_imp, res
            for k in list(rules):
                if tried.get(k, {}).get("blocked"):
                    rules.pop(k)
        else:
            history[-1]["reverted"] = True
            # the batch made things worse: quarantine its geometry part (typography/paint are local + safe)
            # rules the browser did not apply (lost on specificity) get an !important retry instead of quarantine
            geo = [k for k, v in new.items() if v["kind"] in ("spacing", "size") and not tried.get(k, {}).get("ineffective")]
            if geo:
                for k in geo:
                    tried[k] = {"excluded": True}
                continue
            # rules found ineffective in THIS round (overridden by a stronger selector) deserve an !important retry
            retry = [k for k, v in tried.items() if v.get("ineffective") and not v.get("rejected")
                     and not v.get("blocked") and k not in important]
            if not retry:
                break
    # ablation: drop geometry rules that do not contribute (minimal patch, fewer side effects)
    # hygiene rules (issue ids "-Hnn") are required by policy: the defect would come back, so never prune them
    geo_keys = [k for k, v in rules.items() if v["kind"] in ("spacing", "size") and "-H" not in str(v.get("issue") or "")][:14]
    best_resid = cur_res["diff"].residual if cur_res["diff"] else 0.0
    for k in geo_keys:
        trial = {kk: vv for kk, vv in rules.items() if kk != k}
        png = Path(out_dir) / f"_trial-{label}-prune.png"
        snap = capture(browser, args.dev_url, root_sel, vp, png, css=fixes_to_css(trial.values(), important),
                       actions=args.dev_actions, hide=args.hide)
        if snap.get("error"):
            continue                    # dropping this rule breaks the section: the rule is needed
        res = analyze(ref_data, snap, ref_png, png, cfg, label, mode)
        sc = score(res["issues"])
        resid = res["diff"].residual if res["diff"] else 0.0
        if sc <= best_score + 1e-6 and resid <= best_resid + 0.5:
            rules, cur_res, best_score = trial, res, min(best_score, sc)
            best_resid = min(best_resid, resid)
            history.append({"round": "prune", "dropped": f"{k[0]} {{{k[1]}}}", "score": sc, "issues": len(res["issues"])})
    return rules, important, history, cur_res


def generalize(browser, args, vp, fixes):
    """Collapse identical fixes on repeated items into one short selector, verified against the live DEV DOM:
    a shortened selector is accepted only if it matches exactly the same number of nodes as the group."""
    root = args.dev_selector
    groups = {}
    for f in fixes.values():
        if not f["rel"] or f["rel"].startswith("#"):
            groups[(f["selector"], f["property"], f["value"], f["pseudo"], "fixed")] = [f]
            continue
        g = re.sub(r":nth-child\(\d+\)", "", f["rel"])
        groups.setdefault((g, f["property"], f["value"], f["pseudo"], "gen"), []).append(f)
    cand_map, specific = {}, set()
    for key, members in groups.items():
        if key[4] == "fixed":
            if members[0]["rel"]:
                specific.add(members[0]["selector"].replace(key[3], "") if key[3] else members[0]["selector"])
            continue
        steps = key[0].split(" > ")
        cand_map[key] = [f"{root} " + " > ".join(steps[-k:]) for k in range(1, len(steps) + 1)]
        for m in members:
            specific.add(f"{root} > {m['rel']}")
    allc = sorted({c for cs in cand_map.values() for c in cs} | specific)
    counts = count_matches(browser, args.dev_url, allc, vp, actions=args.dev_actions) if allc else {}
    out = {}
    for key, members in groups.items():
        rels = sorted({m["rel"] for m in members})
        chosen = next((c for c in cand_map.get(key, []) if counts.get(c) == len(rels)), None)
        if chosen:
            f = {**members[0], "selector": chosen + key[3], "members_rel": rels}
            out[(f["selector"], f["property"])] = f
            continue
        for m in members:
            base = m["selector"].replace(m["pseudo"], "") if m["pseudo"] else m["selector"]
            f = {**m, "members_rel": [m["rel"]]}
            if m["rel"] and counts.get(base, 1) != 1:
                f["rejected"] = f"selector matches {counts.get(base)} nodes"
            out[(m["selector"], m["property"])] = f
    return out


def merge_viewport_rules(per_vp):
    """per_vp: {label: (bucket, rules, important)} -> css string with Flatsome media queries."""
    buckets = {}
    for label, (bucket, rules, imp) in per_vp.items():
        b = buckets.setdefault(bucket, {"rules": {}, "imp": set()})
        for k, v in rules.items():
            b["rules"].setdefault(k, v)
        b["imp"] |= imp
    all_b = list(buckets)
    common = None
    if len(all_b) > 1:
        sets = [{(k, v["value"]) for k, v in buckets[b]["rules"].items()} for b in all_b]
        common = set.intersection(*sets)
    parts = []
    if common:
        rules = [buckets[all_b[0]]["rules"][k] for k, _ in sorted(common)]
        imp = set.union(*[buckets[b]["imp"] for b in all_b])
        parts.append("/* all tested breakpoints */\n" + fixes_to_css(rules, imp))
    for b in ("desktop", "tablet", "mobile"):
        if b not in buckets:
            continue
        rules = [v for k, v in buckets[b]["rules"].items() if not common or (k, v["value"]) not in common]
        if not rules:
            continue
        body = fixes_to_css(rules, buckets[b]["imp"])
        parts.append(f"/* {b} */\n{MEDIA[b]} {{\n" + "\n".join("  " + ln for ln in body.splitlines()) + "\n}")
    return "\n\n".join(parts)


# ----------------------------------------------------------------------------- reporting

def issue_public(i):
    return {k: v for k, v in i.items() if k != "css_fix"}


def write_md(report, path):
    L = []
    L.append(f"# Section parity — {report['status']}\n")
    L.append(f"- REF: `{report['ref']['source']}` `{report['ref'].get('selector', '')}`")
    L.append(f"- DEV: `{report['dev']['url']}` `{report['dev']['selector']}`")
    L.append(f"- Tolerance: geometry ±{report['config']['tol']}px, font-size ±{report['config']['font_tol']}px, colour ΔE ≤ {report['config']['color_de']}")
    L.append(f"- Producer: `{PRODUCER}`  ·  final measurement: {report['final_measurement']}\n")
    for vp in report["viewports"]:
        L.append(f"## {vp['label']} ({vp['bucket']}) — {vp['status']}\n")
        L.append(f"[REF]({vp['files']['ref_png']}) · [DEV]({vp['files']['dev_png']}) · [Side-by-side + diff]({vp['files']['compare_png']})\n")
        L.append("| Gate | Status | Detail |\n|---|---|---|")
        for g, v in vp["gates"].items():
            det = v.get("issue_count", "") if "issue_count" in v else ", ".join(map(str, v.get("failures", v.get("failed", []))))
            L.append(f"| {g} | {v['status']} | {det} |")
        L.append("")
        if vp["issues"]:
            L.append("| id | cat | sev | element | property | REF | DEV | message |\n|---|---|---|---|---|---|---|---|")
            for i in vp["issues"][:120]:
                L.append(f"| {i['id']} | {i['category']} | {i['severity']} | `{(i['element'] or '')[:50]}` | {i['property']} | "
                         f"{str(i['ref'])[:40]} | {str(i['dev'])[:40]} | {i['message'][:90]} |")
            if len(vp["issues"]) > 120:
                L.append(f"\n… {len(vp['issues']) - 120} more in parity-report.json")
            L.append("")
        ev = [i for i in vp["issues"] if i.get("css_evidence")]
        if ev:
            L.append("### CSS evidence — which rule sets the value (read before fixing)\n")
            L.append(f"Full used CSS: [ref-css-used-{vp['label']}.css](ref-css-used-{vp['label']}.css) · "
                     f"[dev-css-used-{vp['label']}.css](dev-css-used-{vp['label']}.css)\n")
            groups = {}
            for i in ev:
                e = i["css_evidence"]
                if all("browser default" in (e.get(k) or "browser default") for k in ("ref", "dev")):
                    continue                          # geometry that no rule sets directly (derived)
                groups.setdefault((i["property"], e.get("ref"), e.get("dev")), []).append(i)
            for (prop, er, ed), its in list(groups.items())[:50]:
                ids = ", ".join(x["id"] for x in its[:6]) + (f" (+{len(its) - 6})" if len(its) > 6 else "")
                L.append(f"- **{ids}** `{prop}` on `{(its[0].get('dev_selector') or its[0]['element'] or '')[:60]}`"
                         + (f" and {len(its) - 1} similar" if len(its) > 1 else "") + "  ")
                if er:
                    L.append(f"  REF: {er}  ")
                if ed:
                    L.append(f"  DEV: {ed}")
            L.append("\nIf the DEV rule comes from the theme / a plugin / a UX Builder option, change that setting or rule "
                     "instead of stacking an override; reuse REF's authored value (%, em, clamp, media query) when it "
                     "is not tied to REF's markup.\n")
        if vp.get("cascade_conflicts"):
            L.append("### CSS cascade & specificity conflicts (`css_used` + CDP)\n")
            for c in vp["cascade_conflicts"][:20]:
                L.append(f"- **[{c['type']}]** {c['message']}")
            L.append("")
        tb = (vp.get("ten_band_breakdown") or (vp.get("raster") or {}).get("ten_band_breakdown") or {})
        if tb.get("bands") and any(b["match_pct"] < 99.9 for b in tb["bands"]):
            wb = tb.get("worst_band") or {}
            L.append(f"### 10-Band horizontal pixel breakdown (worst band: `{wb.get('band')}` at `{wb.get('match_pct')}%`)\n")
            L.append("| Band | Y range (px) | Pixel match % | Diff pixels | Mean ΔE |\n|---|---|---|---|---|")
            for b in tb["bands"]:
                L.append(f"| `{b['band']}` | {b['y_range'][0]}–{b['y_range'][1]} | {b['match_pct']}% | {b['diff_pixels']} | {b['mean_de']} |")
            L.append("")
        if vp.get("manual_actions"):
            L.append("### Manual / structural actions (do these BEFORE CSS)\n")
            for m in vp["manual_actions"]:
                L.append(f"- [{m['issue']}] {m['action']}")
            L.append("")
        if vp.get("verification"):
            v = vp["verification"]
            L.append(f"### Patch verification: score {v['history'][0]['score']} → {v['final_score']} "
                     f"(issues {v['history'][0]['issues']} → {v['final_issues']})\n")
    rsp = report.get("responsive")
    if rsp:
        L.append(f"## Responsive sweep {rsp['widths']} — {rsp['status']}\n")
        for i in rsp["high"]:
            L.append(f"- **{i['width']}px** {i['type']}: `{i.get('el', '')}` — {i['detail']}")
        for i in rsp["warnings"][:15]:
            L.append(f"- {i['width']}px (warning) {i['type']}: `{i.get('el', '')}` — {i['detail']}")
        for e in rsp["errors"]:
            L.append(f"- error at {e}")
        L.append("")
    if report.get("patch"):
        p = report["patch"]
        L.append("## Verified patch\n")
        L.append(f"File: [{p['file']}]({p['file']}) — {p['rule_count']} declarations.\n")
        L.append("Apply order: (1) shortcode attributes marked `prefer_shortcode` in UX Builder, (2) remaining CSS in "
                 "child theme / Flatsome Custom CSS, (3) rerun this command WITHOUT `--fix` to get the final measurement.\n")
        L.append("```css\n" + p["css"] + "\n```")
        if p.get("shortcode_suggestions"):
            L.append("\n### Prefer UX Builder settings for these\n")
            for s in p["shortcode_suggestions"]:
                L.append(f"- {s}")
    Path(path).write_text("\n".join(L), encoding="utf-8")


# ----------------------------------------------------------------------------- main

def parse_vp(s):
    out = []
    for part in s.split(","):
        part = part.strip().lower()
        if not part:
            continue
        w, _, h = part.partition("x")
        out.append((int(w), int(h or 900)))
    return out


def load_actions(path):
    if not path:
        return None, None
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data.get("ref"), data.get("dev")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Visual Clone Suite v11 — section parity + verified fix engine")
    ap.add_argument("--ref-url")
    ap.add_argument("--ref-selector")
    ap.add_argument("--ref-image", help="Figma/PNG reference (raster mode). Use one image per viewport via --viewports.")
    ap.add_argument("--ref-profile", default="figma", choices=["figma", "screenshot"],
                    help="image REF only: figma = design export (crisp), screenshot = phone/JPEG capture (noisier)")
    ap.add_argument("--ref-from", help="Reuse a locked REF capture directory (ref-<w>.json/png) instead of re-capturing")
    ap.add_argument("--dev-url", required=True)
    ap.add_argument("--dev-selector", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--viewports", default="1440x900,375x812")
    ap.add_argument("--tol", type=float, default=DEFAULTS["tol"])
    ap.add_argument("--font-tol", type=float, default=DEFAULTS["font_tol"])
    ap.add_argument("--hide", default="", help="extra comma-separated selectors to hide (chat widgets etc.)")
    ap.add_argument("--actions", help='JSON {"ref":[...],"dev":[...]} interaction steps (click/hover/focus/wait)')
    ap.add_argument("--fix", action="store_true", help="synthesise + verify a CSS patch by injection")
    ap.add_argument("--sweep", default="1280,1024,768,414",
                    help="extra DEV widths checked for overflow / text overlap / clipping / distorted images ('' = off)")
    ap.add_argument("--no-hover", action="store_true", help="do not compare hover states of links and buttons")
    ap.add_argument("--mask", default="", help="comma-separated selectors of volatile content (dates, counters, random "
                    "items, autoplay sliders) painted as one solid block on BOTH sides; layout around them is still compared")
    ap.add_argument("--fix-rounds", type=int, default=4)
    ap.add_argument("--apply-css", help="inject this CSS file into DEV before measuring (preview; never a final PASS)")
    ap.add_argument("--real-chrome", action="store_true",
                    help="prefer Real Google Chrome (channel='chrome', GPU DirectWrite) over headless Playwright Chromium")
    args = ap.parse_args(argv)

    mode = "image" if args.ref_image else "live"
    if mode == "live" and not args.ref_from and not (args.ref_url and args.ref_selector):
        ap.error("live mode needs --ref-url and --ref-selector (or --ref-from)")
    args.hide = [s.strip() for s in args.hide.split(",") if s.strip()]
    MASK_SELECTORS[:] = [s.strip() for s in args.mask.split(",") if s.strip()]
    args.ref_actions, args.dev_actions = load_actions(args.actions)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for stale in ("verified-patch.css",):          # never leave a previous run's patch behind
        if (out / stale).exists():
            (out / stale).unlink()
    cfg = {"tol": args.tol, "font_tol": args.font_tol, "lh_tol": DEFAULTS["lh_tol"], "ls_tol": DEFAULTS["ls_tol"],
           "color_de": DEFAULTS["color_de"], "raster": DEFAULTS["raster"], "image_profile": args.ref_profile,
           "mask": list(MASK_SELECTORS)}
    vps = parse_vp(args.viewports)
    preview_css = Path(args.apply_css).read_text(encoding="utf-8") if args.apply_css else None
    if re.search(r"_\d{5,}", args.dev_selector):
        print("WARNING: --dev-selector looks like a random Flatsome id (e.g. #section_123456). It changes on every "
              "render. Give the section a class in UX Builder (Section > Advanced > Class) and use that.", file=sys.stderr)

    from playwright.sync_api import sync_playwright
    report = {"schema": SCHEMA, "producer": PRODUCER, "mode": mode, "config": cfg,
              "ref": {"source": args.ref_image or args.ref_from or args.ref_url, "selector": args.ref_selector},
              "dev": {"url": args.dev_url, "selector": args.dev_selector},
              "final_measurement": not bool(preview_css), "viewports": [], "artifacts": {}}
    per_vp_rules = {}
    sweep_patch = ""
    with sync_playwright() as pw:
        try:
            browser, channel = launch_browser(pw, prefer_real_chrome=args.real_chrome)
        except RuntimeError as e:
            report["status"] = "BLOCKED"
            report["blocked_reason"] = str(e)
            (out / "parity-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
            print(json.dumps({"status": "BLOCKED", "reason": str(e)}, ensure_ascii=False))
            return 2
        report["browser"] = {"channel": channel, "version": browser.version}
        for idx, vp in enumerate(vps):
            label = f"{vp[0]}"
            bucket = bucket_of(vp[0])
            ref_png, ref_json = out / f"ref-{label}.png", out / f"ref-{label}.json"
            dev_png, dev_json = out / f"dev-{label}.png", out / f"dev-{label}.json"
            # REF
            if mode == "image":
                imgs = [p.strip() for p in args.ref_image.split(",")]
                src = Path(imgs[min(idx, len(imgs) - 1)])
                im = Image.open(src).convert("RGB")
                ref_data = None
            elif args.ref_from:
                src = Path(args.ref_from)
                if not (src / f"ref-{label}.json").exists():
                    report["status"] = "BLOCKED"
                    report["blocked_reason"] = f"--ref-from has no ref-{label}.json (capture REF at this viewport first)"
                    break
                ref_data = json.loads((src / f"ref-{label}.json").read_text(encoding="utf-8"))
                if (src / f"ref-{label}.png").resolve() != ref_png.resolve():
                    im_ref = Image.open(src / f"ref-{label}.png")
                    im_ref.load()
                    im_ref.save(ref_png)
                    ref_json.write_text(json.dumps(ref_data, ensure_ascii=False), encoding="utf-8")
            else:
                ref_data = capture(browser, args.ref_url, args.ref_selector, vp, ref_png, actions=args.ref_actions, hide=args.hide,
                                   hover=not args.no_hover, rules=True)
                if ref_data.get("error"):
                    report["status"] = "BLOCKED"
                    report["blocked_reason"] = f"REF {ref_data['error']} ({args.ref_selector}) at {label}"
                    break
                ref_json.write_text(json.dumps(ref_data, ensure_ascii=False), encoding="utf-8")
            # DEV
            dev_data = capture(browser, args.dev_url, args.dev_selector, vp, dev_png, css=preview_css,
                               actions=args.dev_actions, hide=args.hide, hover=(mode == "live" and not args.no_hover),
                               rules=True)
            if dev_data.get("error"):
                report["status"] = "BLOCKED"
                report["blocked_reason"] = f"DEV {dev_data['error']} ({args.dev_selector}) at {label}"
                break
            dev_json.write_text(json.dumps(dev_data, ensure_ascii=False), encoding="utf-8")
            try:                                     # the used CSS of both sections, side by side, for the fixer
                import css_used
                for side, dat in (("ref", ref_data if mode == "live" else None), ("dev", dev_data)):
                    if dat and dat.get("css_used") and not dat["css_used"].get("error"):
                        (out / f"{side}-css-used-{label}.css").write_text(
                            css_used.to_css(dat["css_used"], f"{side.upper()} {dat.get('selector', '')} @{label}"), encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass
            if mode == "image":
                dw = dev_data["root"]["w"]
                if im.width != round(dw) and im.width % round(dw) == 0:   # Figma @2x/@3x export
                    k = im.width // round(dw)
                    im = im.resize((im.width // k, im.height // k), Image.LANCZOS)
                im.save(ref_png)
            res = analyze(ref_data, dev_data, ref_png, dev_png, cfg, label, mode)
            issues = res["issues"]
            save_visuals(res["ref_img"], res["dev_img"], res["mism"], issues, out, label)
            vrep = {"label": label, "viewport": list(vp), "bucket": bucket, "status": res["status"], "gates": res["gates"],
                    "issues": [issue_public(i) for i in issues], "raster": res["raster"],
                    "ten_band_breakdown": res["raster"].get("ten_band_breakdown"),
                    "matched_pairs": len(res["diff"].pairs) if mode == "live" else None,
                    "cascade_conflicts": (dev_data.get("css_used") or {}).get("cascade_conflicts", []),
                    "a11y_summary": {
                        "ref_count": ((ref_data or {}).get("a11y_snapshot") or {}).get("count") if mode == "live" else None,
                        "dev_count": (dev_data.get("a11y_snapshot") or {}).get("count"),
                    },
                    "files": {"ref_png": ref_png.name, "dev_png": dev_png.name, "ref_json": ref_json.name if mode == "live" else None,
                              "dev_json": dev_json.name, "compare_png": f"compare-{label}.png", "diff_png": f"diff-{label}.png"}}
            plan = make_plan(res, args.dev_selector, None, mode)
            vrep["manual_actions"] = plan.manual
            vrep["candidate_fixes"] = list(plan.fixes.values())
            if args.fix and res["status"] != "PASS" and not preview_css:
                rules, imp, hist, final = verify_loop(browser, args, vp, ref_data, ref_png, out, cfg, label, res, mode)
                per_vp_rules[label] = (bucket, rules, imp)
                vrep["verification"] = {"history": hist, "final_score": score(final["issues"]),
                                        "final_issues": len(final["issues"]),
                                        "remaining": [issue_public(i) for i in final["issues"]][:80]}
            report["viewports"].append(vrep)
        widths = [int(w) for w in args.sweep.split(",") if w.strip()] if args.sweep else []
        if widths and report.get("status") != "BLOCKED":
            final_css = preview_css
            rows = responsive_audit(browser, args.dev_url, args.dev_selector, widths, css=final_css,
                                    actions=args.dev_actions, hide=args.hide)
            # UX hygiene at sweep widths: the same defect on REF at the same width is intended (REF measured once,
            # stored with the locked REF files as ref-sweep.json)
            ref_rows = None
            lock = Path(args.ref_from) / "ref-sweep.json" if args.ref_from else None
            if lock and lock.exists():
                ref_rows = json.loads(lock.read_text(encoding="utf-8"))
            elif mode == "live" and args.ref_url:
                ref_rows = responsive_audit(browser, args.ref_url, args.ref_selector, widths, actions=args.ref_actions,
                                            hide=args.hide, hygiene_only=True)
            keys = set()
            if ref_rows is not None:
                (out / "ref-sweep.json").write_text(json.dumps(ref_rows, indent=2, ensure_ascii=False), encoding="utf-8")
                keys = {(r["width"], i["type"], (i.get("el") or "")[:40]) for r in ref_rows for i in r.get("issues", [])}

            def drop_intended(rs):
                for r in rs:
                    r["issues"] = [i for i in r.get("issues", []) if not (i["type"].startswith("hygiene_") and
                                   (r["width"], i["type"], (i.get("el") or "")[:40]) in keys)]
                return rs
            rows = drop_intended(rows)
            (out / "responsive.json").write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
            report["responsive"] = responsive_summary(rows)
            # --fix: hygiene defects at sweep widths get a breakpoint-scoped fix, verified by re-running the sweep
            # on DEV with the viewport patch + the candidate (kept only if defects drop and nothing new breaks)
            if args.fix and _hy_counts(rows)[0]:
                base = (preview_css or "") + "\n" + (merge_viewport_rules(per_vp_rules) if per_vp_rules else "")
                before = drop_intended(responsive_audit(browser, args.dev_url, args.dev_selector, widths, css=base,
                                                        actions=args.dev_actions, hide=args.hide))
                cand = sweep_hygiene_css(before, args.dev_selector)
                if cand:
                    after = drop_intended(responsive_audit(browser, args.dev_url, args.dev_selector, widths,
                                                           css=base + "\n" + cand, actions=args.dev_actions, hide=args.hide))
                    b, a = _hy_counts(before), _hy_counts(after)
                    ok = a[0] < b[0] and a[1] <= b[1]
                    report["responsive"]["hygiene_fix"] = {"verified": ok, "before": b[0], "after": a[0], "css": cand}
                    if ok:
                        sweep_patch = cand
        browser.close()

    if "status" not in report:
        report["status"] = "PASS" if report["viewports"] and all(v["status"] == "PASS" for v in report["viewports"]) else "FAIL"
        if report.get("responsive", {}).get("status") == "FAIL":
            report["status"] = "FAIL"
    if (per_vp_rules and any(r[1] for r in per_vp_rules.values())) or sweep_patch:
        css = merge_viewport_rules(per_vp_rules) if per_vp_rules else ""
        if sweep_patch:
            css += "\n/* UX hygiene at intermediate widths (verified by re-running the responsive sweep) */\n" + sweep_patch
        header = ("/* Visual Clone Suite v11 - VERIFIED candidate patch (injection-tested on DEV).\n"
                  f"   section: {args.dev_selector}\n"
                  "   Prefer UX Builder attributes where listed in parity-report.md; rerun without --fix for the final measurement. */\n")
        (out / "verified-patch.css").write_text(header + css + "\n", encoding="utf-8")
        sugg = []
        for _, rules, _ in per_vp_rules.values():
            for f in rules.values():
                if f.get("prefer_shortcode"):
                    o = f["flatsome_owner"]
                    sugg.append(f"{o['shortcode']} ({o['element']}): {f['property']} = {f['value']}  [attrs: {o['attributes']}]")
        report["patch"] = {"file": "verified-patch.css", "css": css,
                           "rule_count": sum(len(r[1]) for r in (per_vp_rules or {}).values()),
                           "shortcode_suggestions": sorted(set(sugg))}
    for p in sorted(out.glob("*")):
        if p.suffix in (".png", ".json") and not p.name.startswith("_trial") and p.name != "parity-report.json":
            report["artifacts"][p.name] = sha256_file(p)
    (out / "parity-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    write_md(report, out / "parity-report.md")
    for t in out.glob("_trial-*"):
        try:
            t.unlink()
        except OSError:
            pass
    summary = {"status": report["status"], "report": str(out / "parity-report.md"),
               "viewports": {v["label"]: {"status": v["status"],
                                          "failed_gates": [g for g, x in v["gates"].items() if x["status"] != "PASS"],
                                          "issues": len(v["issues"]),
                                          **({"after_patch_issues": v["verification"]["final_issues"]} if v.get("verification") else {})}
                             for v in report["viewports"]}}
    if report.get("blocked_reason"):
        summary["blocked_reason"] = report["blocked_reason"]
    if report.get("patch"):
        summary["verified_patch"] = str(out / "verified-patch.css")
    if report.get("responsive"):
        summary["responsive"] = {"status": report["responsive"]["status"], "high_issues": len(report["responsive"]["high"])}
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if report["status"] == "PASS" else (2 if report["status"] == "BLOCKED" else 1)


# ----------------------------------------------------------------------------- offline re-evaluation (gatekeeper)

def reevaluate(report_dir):
    """Recompute every gate from the saved raw evidence. Used by gatekeeper.py so PASS cannot be hand-written."""
    report_dir = Path(report_dir)
    rep = json.loads((report_dir / "parity-report.json").read_text(encoding="utf-8"))
    problems = []
    if rep.get("producer") != PRODUCER or rep.get("schema") != SCHEMA:
        problems.append("report not produced by section_parity v11")
    for name, h in rep.get("artifacts", {}).items():
        p = report_dir / name
        if not p.exists() or sha256_file(p) != h:
            problems.append(f"artifact changed or missing: {name}")
    results = []
    rf = report_dir / "responsive.json"
    if rf.exists():
        rs = responsive_summary(json.loads(rf.read_text(encoding="utf-8")))
        if rs["status"] != "PASS":
            problems.append(f"responsive sweep FAIL at {sorted({i['width'] for i in rs['high']})}: "
                            + "; ".join(f"{i['type']} {i.get('el', '')}" for i in rs["high"][:3]))
    for vp in rep.get("viewports", []):
        f = vp["files"]
        dev_data = json.loads((report_dir / f["dev_json"]).read_text(encoding="utf-8"))
        ref_data = json.loads((report_dir / f["ref_json"]).read_text(encoding="utf-8")) if f.get("ref_json") else None
        res = analyze(ref_data, dev_data, report_dir / f["ref_png"], report_dir / f["dev_png"], rep["config"], vp["label"], rep["mode"])
        if res["status"] != vp["status"]:
            problems.append(f"{vp['label']}: recomputed status {res['status']} != reported {vp['status']}")
        results.append({"label": vp["label"], "bucket": vp["bucket"], "status": res["status"],
                        "failed_gates": [g for g, x in res["gates"].items() if x["status"] != "PASS"],
                        "injected_css": dev_data["capture"].get("injected_css", False)})
    return rep, results, problems


if __name__ == "__main__":
    sys.exit(main())
