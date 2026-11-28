#!/usr/bin/env python3
"""
image_diff.py — perceptual screenshot comparison (Visual Clone Suite v11.2)
==========================================================================

Answers "would a person see a difference between REF and DEV?" for ANY pair of images
(live screenshots, Figma exports, phone screenshots). Pixel-percentage metrics miss what
people notice — a faint decoration that is gone, a paragraph that is justified instead of
left-aligned, a number 2px larger, a heading one weight lighter, a block shifted 10px.
This engine combines techniques that each catch one class of difference:

  1. scale normalisation   Figma @2x/@3x exports, width mismatch
  2. band registration     every horizontal content band is aligned separately, so ONE
                           spacing change is reported once (with its delta) instead of
                           turning every pixel below it red
  3. perceptual colour     CIE Lab ΔE per pixel, tolerant to ±2px shifts
  4. structure / edges     Canny with low thresholds + distance transform: missing or
                           extra lines, icons, borders, faint patterns (low contrast)
  5. local SSIM            structural change inside a tile
  6. text metrics          (no OCR) text lines are segmented and compared by glyph
                           height (font-size), stroke width (font-weight), ink colour,
                           line width (letter-spacing/family), line count (wrap) and
                           paragraph alignment (justify / left / center / right)
  7. global checks         background tone, height, crop contamination (sticky header,
                           next section leaking into the capture)

Text is judged by metrics, not pixels, so anti-aliasing differences between Figma and
Chrome do not create false failures (profile "figma"/"screenshot"). Same-browser captures
use the strict "live" profile.

CLI:
  python image_diff.py --ref ref.png --dev dev.png --out DIR [--profile live|figma|screenshot] [--tol 2]
Output: DIR/image-diff.json, DIR/image-diff.md, DIR/image-diff.png (REF | DEV | heat, boxes numbered)
"""
from __future__ import annotations

import argparse
import os
import json
import math
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROFILES = {
    # same browser / same machine: anti-aliasing identical, be strict
    "live": dict(px_de=6.0, flat_de=2.0, edge_tol=2.0, tile=24, tile_px_frac=0.05, tile_edge=0.025, ssim_min=0.82,
                 text_h=1.5, text_h_ratio=0.05, text_w_ratio=0.03, stroke_ratio=0.15, text_de=8.0, min_region=120,
                 suppress_text_pixels=False, band_score=0.60, micro_de=2.2),
    # Figma / design export vs browser: glyph rasterisation differs, judge text by metrics
    "figma": dict(px_de=10.0, flat_de=2.5, edge_tol=2.5, tile=24, tile_px_frac=0.08, tile_edge=0.035, ssim_min=0.72,
                  text_h=1.6, text_h_ratio=0.06, text_w_ratio=0.04, stroke_ratio=0.20, text_de=12.0, min_region=200,
                  suppress_text_pixels=True, band_score=0.50, micro_de=3.0),
}
PROFILES["screenshot"] = dict(PROFILES["figma"], px_de=12.0, tile_px_frac=0.10, text_de=12.0, micro_de=999.0)


# ----------------------------------------------------------------------------- basics

def load_rgb(p):
    return np.asarray(Image.open(p).convert("RGB"))


def to_lab(img):
    return cv2.cvtColor(img.astype(np.float32) / 255.0, cv2.COLOR_RGB2LAB)


def de(a, b):
    d = a - b
    return np.sqrt((d * d).sum(axis=-1))


def gray_blur(img, sigma=1.0):
    g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    return cv2.GaussianBlur(g, (0, 0), sigma)


def local_background(img, k=31):
    k = k if k % 2 else k + 1
    return to_lab(cv2.medianBlur(img, k))


def lab_to_hex(lab):
    px = np.array(lab, np.float32).reshape(1, 1, 3)
    rgb = cv2.cvtColor(px, cv2.COLOR_LAB2RGB)[0, 0]
    return "#{:02x}{:02x}{:02x}".format(*(int(round(max(0, min(1, c)) * 255)) for c in rgb))


# ----------------------------------------------------------------------------- 1. scale

def isolate_artboard(img):
    """Screenshots of a design often include the tool / desktop canvas around the frame (Figma grey,
    a dark page background...). Find a solid panel on a uniform canvas, crop to it and measure the radius of
    its corners. Returns (cropped, info) or (img, None) when there is no such panel."""
    H, W = img.shape[:2]
    if H < 40 or W < 40:
        return img, None
    border = np.concatenate([img[0], img[-1], img[:, 0], img[:, -1]]).astype(np.float32)
    canvas = np.median(border, axis=0)
    lab = to_lab(img)
    cl = to_lab(canvas.reshape(1, 1, 3).astype(np.uint8))[0, 0]
    dist = de(lab, cl)
    edge_d = np.concatenate([dist[0], dist[-1], dist[:, 0], dist[:, -1]])
    if (edge_d < 4).mean() < 0.55:
        return img, None                              # no uniform canvas around
    mask = cv2.morphologyEx((dist > 6).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lab_cc, st, _ = cv2.connectedComponentsWithStats(mask, 8)
    if n <= 1:
        return img, None
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    x, y, w, h = (int(v) for v in st[k, :4])
    # the design frame is the main subject of the screenshot, not an illustration inside a section
    if w < 0.5 * W or w * h < 0.35 * W * H or (w >= W - 2 and h >= H - 2):
        return img, None
    # a real panel is FILLED: the ring just inside its box is not canvas (unlike text on a plain background)
    ring = np.concatenate([dist[y + 3, x + 12:x + w - 12], dist[y + h - 4, x + 12:x + w - 12],
                           dist[y + 12:y + h - 12, x + 3], dist[y + 12:y + h - 12, x + w - 4]])
    if ring.size == 0 or (ring > 6).mean() < 0.85:
        return img, None
    crop = img[y:y + h, x:x + w]
    cd = dist[y:y + h, x:x + w]

    def radius(cy, cx, sy, sx, touches):
        if touches:
            return None                               # the panel is cut by the screenshot here: unknown
        run = 0
        for t in range(min(h, w) // 2):
            if cd[cy + sy * t, cx + sx * t] <= 6:
                run += 1
            else:
                break
        return round(run / 0.2929, 1)                 # diagonal gap of a rounded corner = r * (1 - 1/sqrt2)
    info = {"box": [x, y, w, h], "canvas": "#%02x%02x%02x" % tuple(int(c) for c in canvas),
            "radius": {"tl": radius(0, 0, 1, 1, y == 0 or x == 0), "tr": radius(0, w - 1, 1, -1, y == 0 or x + w >= W),
                       "bl": radius(h - 1, 0, -1, 1, y + h >= H or x == 0),
                       "br": radius(h - 1, w - 1, -1, -1, y + h >= H or x + w >= W)}}
    return crop, info


def strip_browser_chrome(ref, dev):
    """Screenshots taken from a browser window often include the tab strip, address bar, bookmarks bar and the
    scrollbar. They are not part of the page, and a different URL / tab title must not count as a difference.
    Browser UI is a stack of grey stripes, almost identical in both images, ending on a full-width edge at the
    same y (and the scrollbar on a full-height edge at the same x). Returns (ref, dev, note or None)."""
    if ref.shape != dev.shape or ref.shape[0] < 200 or ref.shape[1] < 400:
        return ref, dev, None
    H, W = ref.shape[:2]
    la, lb = to_lab(ref), to_lab(dev)

    def edges(lab, axis):     # fraction of columns (rows) that change sharply between consecutive rows (columns)
        d = de(lab[1:], lab[:-1]) if axis == 0 else de(lab[:, 1:], lab[:, :-1])
        return ((d > 6).mean(axis=1) if axis == 0 else (d > 6).mean(axis=0))
    top = 0
    lim = min(180, int(0.2 * H))
    ea, eb = edges(la[:lim + 1], 0), edges(lb[:lim + 1], 0)
    common = [y + 1 for y in range(lim) if ea[y] > 0.85 and eb[y] > 0.85]
    cuts = []
    for c in common:                      # a 1px separator line gives two transitions: keep one
        if not cuts or c - cuts[-1] > 3:
            cuts.append(c)
        else:
            cuts[-1] = c
    # walk the stripes from the top; browser stripes are short (tab strip, toolbar + bookmarks <= 72px), grey
    # and identical apart from the URL / titles. The first coloured stripe, or a white band taller than a
    # toolbar, is the page (its header). When unsure, strip less: a page header must never be cut away.
    prev, accepted = 0, 0
    for c in cuts:
        a, b = la[prev:c], lb[prev:c]
        grey = min(np.mean(np.hypot(a[..., 1], a[..., 2]) < 10), np.mean(np.hypot(b[..., 1], b[..., 2]) < 10))
        white = min(a[..., 0].mean(), b[..., 0].mean()) > 97
        if c - prev > 72 or (white and c - prev > 48) or grey < 0.9 or (de(a, b) < 5).mean() < 0.75:
            break
        prev, accepted = c, accepted + 1
    if accepted >= 2 and prev >= 28:
        top = prev
    right = W
    ea, eb = edges(la[top:, W - 26:], 1), edges(lb[top:, W - 26:], 1)
    cols = [W - 26 + x + 1 for x in range(len(ea)) if ea[x] > 0.85 and eb[x] > 0.85]
    if cols:
        x = min(cols)
        strip_a, strip_b = la[top:, x:], lb[top:, x:]
        if W - x >= 6 and (de(strip_a, strip_b) < 6).mean() > 0.6 and np.mean(np.hypot(strip_a[..., 1], strip_a[..., 2]) < 10) > 0.9:
            right = x
    if top == 0 and right == W:
        return ref, dev, None
    return ref[top:, :right], dev[top:, :right], f"browser UI removed from both screenshots: top {top}px, right {W - right}px"


def region_correspondence(ref, dev, tol, max_clusters=10):
    """Where did each part of REF go in DEV? SIFT keypoints are matched between the two images and grouped into
    regions that share one similarity transform (scale + translation, RANSAC), then split into spatially
    connected groups. A group with scale != 1 is content shown at another size (image / column / text too
    small or large); a group with another offset than the page is content that moved (left vs centred
    column, wrong order). Works on photos, illustrations and text alike, independent of segmentation."""
    H, W = dev.shape[:2]
    f = min(1.0, 1600.0 / max(W, ref.shape[1]))
    g1 = cv2.cvtColor(ref, cv2.COLOR_RGB2GRAY)
    g2 = cv2.cvtColor(dev, cv2.COLOR_RGB2GRAY)
    if f < 1:
        g1 = cv2.resize(g1, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
        g2 = cv2.resize(g2, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    try:
        sift = cv2.SIFT_create(nfeatures=6000)
    except AttributeError:
        return []
    k1, d1 = sift.detectAndCompute(g1, None)
    k2, d2 = sift.detectAndCompute(g2, None)
    if d1 is None or d2 is None or len(k1) < 12 or len(k2) < 12:
        return []
    good = [a for a, b in (p for p in cv2.BFMatcher().knnMatch(d1, d2, k=2) if len(p) == 2) if a.distance < 0.75 * b.distance]
    if len(good) < 12:
        return []
    P = np.float32([k1[g.queryIdx].pt for g in good]) / f
    Q = np.float32([k2[g.trainIdx].pt for g in good]) / f
    idx = np.arange(len(P))
    groups = []
    radius = max(40.0, 0.04 * W)
    for _ in range(max_clusters):
        if len(idx) < 10:
            break
        M, inl = cv2.estimateAffinePartial2D(P[idx], Q[idx], method=cv2.RANSAC, ransacReprojThreshold=3.0, maxIters=4000)
        if M is None or inl is None or inl.sum() < 10:
            break
        sel = idx[inl.ravel().astype(bool)]
        idx = idx[~inl.ravel().astype(bool)]
        # split one transform into spatially connected parts (two columns that moved the same way stay separate)
        pts = P[sel]
        lab = -np.ones(len(sel), int)
        for s0 in range(len(sel)):
            if lab[s0] >= 0:
                continue
            lab[s0] = s0
            stack = [s0]
            while stack:
                c = stack.pop()
                near = np.where((lab < 0) & (np.abs(pts[:, 0] - pts[c, 0]) < radius) & (np.abs(pts[:, 1] - pts[c, 1]) < radius))[0]
                lab[near] = s0
                stack.extend(near.tolist())
        for g in set(lab.tolist()):
            gi = sel[lab == g]
            if len(gi) < 8:
                continue
            a, b = P[gi], Q[gi]
            rw, rh = float(np.ptp(a[:, 0])), float(np.ptp(a[:, 1]))
            dw, dh = float(np.ptp(b[:, 0])), float(np.ptp(b[:, 1]))
            if max(rw, rh) < 40:
                continue
            ext_r, ext_d = max(rw, rh), max(dw, dh)
            s = ext_d / max(ext_r, 1e-6)
            groups.append({"n": int(len(gi)), "scale": round(s, 3),
                           "dx": round(float(np.median(b[:, 0] - a[:, 0]))), "dy": round(float(np.median(b[:, 1] - a[:, 1]))),
                           "ref": [int(a[:, 0].min()), int(a[:, 1].min()), int(rw), int(rh)],
                           "dev": [int(b[:, 0].min()), int(b[:, 1].min()), int(dw), int(dh)],
                           "size_px": abs(ext_d - ext_r)})
    return groups


def region_findings(groups, W, H, tol):
    """Turn correspondences into findings: resized regions, horizontally moved regions (grouped when they move
    together). Both images show the same viewport width, so any horizontal offset is a real move; vertical
    offsets of whole bands are measured by band registration (spacing) and only quoted here."""
    if not groups:
        return []
    base = (0, 0)
    out = []
    for g in groups:
        if g["size_px"] > max(tol + 2, 0.03 * max(g["ref"][2], g["ref"][3])) and g["n"] >= 10:
            r, d = g["ref"], g["dev"]
            out.append(_f("region_scaled", "high", d, {"scale": g["scale"], "ref_box": r, "dev_box": d, "keypoints": g["n"]},
                          f"this content is shown at ×{g['scale']:.2f} of the REF size (REF ≈{r[2]}×{r[3]}px at "
                          f"({r[0]},{r[1]}) → DEV ≈{d[2]}×{d[3]}px)",
                          "match the size of the element: image width / max-width, column span, banner height; for "
                          "text match font-size / letter-spacing"))
    moved = []
    for g in groups:
        if g["size_px"] > max(tol + 2, 0.03 * max(g["ref"][2], g["ref"][3])):
            continue
        dx, dy = g["dx"] - base[0], g["dy"] - base[1]
        if abs(dx) > max(12, tol + 2, 0.02 * W):
            moved.append((g, dx, dy))
    clusters = []
    for g, dx, dy in sorted(moved, key=lambda t: -t[0]["n"]):
        for c in clusters:
            if abs(c[0][1] - dx) <= 12:
                c.append((g, dx, dy))
                break
        else:
            clusters.append([(g, dx, dy)])
    for c in clusters:
        boxes = [g["dev"] for g, _, _ in c]
        rboxes = [g["ref"] for g, _, _ in c]
        x0, y0 = min(b[0] for b in boxes), min(b[1] for b in boxes)
        x1, y1 = max(b[0] + b[2] for b in boxes), max(b[1] + b[3] for b in boxes)
        rx0, rx1 = min(b[0] for b in rboxes), max(b[0] + b[2] for b in rboxes)
        ry0, ry1 = min(b[1] for b in rboxes), max(b[1] + b[3] for b in rboxes)
        dx = int(np.median([t[1] for t in c]))
        dy = int(np.median([t[2] for t in c]))
        rc, dc = (rx0 + rx1) / 2, (x0 + x1) / 2
        how = ""
        if abs(dc - W / 2) < 0.04 * W and abs(rc - W / 2) > 0.1 * W:
            how = f" — DEV centres it, REF has it on the {'left' if rc < W / 2 else 'right'}"
        elif abs(rc - W / 2) < 0.04 * W and abs(dc - W / 2) > 0.1 * W:
            how = " — REF centres it, DEV does not"
        out.append(_f("region_moved", "high", [x0, y0, x1 - x0, y1 - y0],
                      {"dx": dx, "dy": dy, "parts": len(c), "ref_x": [rx0, rx1], "dev_x": [x0, x1],
                       "ref_box": [rx0, ry0, rx1 - rx0, ry1 - ry0]},
                      f"content moved {dx:+d}px horizontally{f' and {dy:+d}px vertically' if abs(dy) > tol + 1 else ''} vs REF"
                      f"{f' ({len(c)} parts move together)' if len(c) > 1 else ''}{how}",
                      "match the container / column: width, max-width, column span and offset, text-align / "
                      "justify-content, margin auto; then re-check"))
    return out


def sharpness_findings(ref, dev, groups):
    """A matched region that is clearly softer in DEV: an upscaled thumbnail, a wrong image size, a CSS filter or a
    JPEG re-compressed too hard. Variance of the Laplacian (focus measure) of the same content, REF resized to
    the DEV size first, so only relative sharpness counts (content-independent)."""
    out = []
    for g in groups:
        d, r = g["dev"], g["ref"]
        if d[2] < 80 or d[3] < 80 or r[2] < 40 or r[3] < 40:
            continue
        rc = ref[r[1]:r[1] + r[3], r[0]:r[0] + r[2]]
        dc = dev[d[1]:d[1] + d[3], d[0]:d[0] + d[2]]
        if rc.size == 0 or dc.size == 0:
            continue
        rc = cv2.resize(rc, (dc.shape[1], dc.shape[0]), interpolation=cv2.INTER_AREA if g["scale"] < 1 else cv2.INTER_CUBIC)
        vr = cv2.Laplacian(cv2.cvtColor(rc, cv2.COLOR_RGB2GRAY), cv2.CV_64F).var()
        vd = cv2.Laplacian(cv2.cvtColor(dc, cv2.COLOR_RGB2GRAY), cv2.CV_64F).var()
        if vr > 60 and vd < 0.4 * vr:
            out.append(_f("image_blurry", "medium", d, {"ref_sharpness": round(vr), "dev_sharpness": round(vd)},
                          f"this area is much softer in DEV than in REF (sharpness {vd:.0f} vs {vr:.0f}): "
                          "upscaled / low-resolution image, blur filter or heavy compression",
                          "use the full-size image (Image element size 'large'/'full', srcset), remove filters, "
                          "re-export the asset at 2× the shown width"))
    return out


def text_blocks(lines):
    """Group text lines into blocks (a heading and the smaller lines under it, one column). A taller line
    starts a new block, so 'HEADING / item / item' stays together and the next heading begins a new block."""
    blocks = []
    for ln in sorted(lines, key=lambda l: (l["box"][1], l["box"][0])):
        x, y, w, h = ln["box"]
        th = max(ln["tall"], 6.0)
        best = None
        for b in blocks:
            last = b["lines"][-1]
            lx, ly, lw, lh = last["box"]
            gap = y - (ly + lh)
            if gap < -2 or gap > 2.6 * max(th, last["tall"]):
                continue
            if abs(x - b["x0"]) > 3.2 * th and not (x < b["x1"] and x + w > b["x0"]):
                continue
            if ln["tall"] > 1.2 * last["tall"]:
                continue                               # a heading starts a new block
            if best is None or gap < best[0]:
                best = (gap, b)
        if best:
            b = best[1]
            b["lines"].append(ln)
            b["x0"], b["x1"] = min(b["x0"], x), max(b["x1"], x + w)
        else:
            blocks.append({"lines": [ln], "x0": x, "x1": x + w})
    for b in blocks:
        ls = b["lines"]
        h0 = max(ls[0]["tall"], 6.0)
        b["box"] = [b["x0"], ls[0]["box"][1], b["x1"] - b["x0"], ls[-1]["box"][1] + ls[-1]["box"][3] - ls[0]["box"][1]]
        b["h0"] = h0
        b["widths"] = [l["box"][2] / h0 for l in ls]
        b["heights"] = [l["tall"] / h0 for l in ls]
        b["offsets"] = [l["box"][0] - ls[0]["box"][0] for l in ls]
        b["glyphs"] = sum(l["glyphs"] for l in ls)
    return [b for b in blocks if sum(l["glyphs"] for l in b["lines"]) >= 3]


def _block_sim(a, b):
    ka, kb = a.get("kind", "text"), b.get("kind", "text")
    if ka != kb:
        return 0.0
    if ka == "object":     # same aspect ratio and size (after scale normalisation)
        s1 = max(0.0, 1 - abs(np.log(a["widths"][0] / max(b["widths"][0], 1e-6))) / np.log(2))
        s2 = max(0.0, 1 - abs(np.log(a["area"] / max(b["area"], 1))) / np.log(2))
        return float(0.6 * s1 + 0.4 * s2)
    if len(a["lines"]) != len(b["lines"]):
        # the same text re-wrapped in a narrower / wider column: total glyph count and text size do not change
        ga, gb = a.get("glyphs", 0), b.get("glyphs", 0)
        gs = 1 - abs(ga - gb) / max(ga, gb, 1)
        hs = 1 - abs(a["h0"] - b["h0"]) / max(a["h0"], b["h0"], 1e-6)
        return 0.82 * min(gs, hs) / 0.9 if (gs >= 0.9 and hs >= 0.85 and min(ga, gb) >= 6) else 0.0
    ws = np.mean([1 - abs(p - q) / max(p, q, 1e-6) for p, q in zip(a["widths"], b["widths"])])
    hs = np.mean([1 - abs(p - q) / max(p, q, 1e-6) for p, q in zip(a["heights"], b["heights"])])
    return float(0.75 * ws + 0.25 * hs)


def _rows(blocks):
    """Row index per block: blocks whose first lines start at about the same height share a row."""
    order = sorted(range(len(blocks)), key=lambda i: blocks[i]["box"][1])
    row, rows, cur = {}, [], None
    for i in order:
        y, h0 = blocks[i]["box"][1], blocks[i]["h0"]
        if cur is None or abs(y - cur) > max(8, 0.6 * h0):
            rows.append([])
            cur = y
        rows[-1].append(i)
        row[i] = len(rows) - 1
    return row, rows


def object_blocks(img):
    """Non-text visual blocks (images, icons, buttons, cards, badges): solid shapes that stand out from the
    local background once thin text strokes are removed. They take part in the arrangement comparison
    exactly like text blocks, so a wrapped card / image column / logo strip is caught too."""
    H, W = img.shape[:2]
    lab = to_lab(img)
    fg = de(lab, local_background(img, 61)) > 10
    L = np.ascontiguousarray(lab[..., 0])
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    thin = (cv2.morphologyEx(L, cv2.MORPH_BLACKHAT, k) > 6) | (cv2.morphologyEx(L, cv2.MORPH_TOPHAT, k) > 6)
    solid = cv2.morphologyEx((fg & ~thin).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(solid, 8)
    out = []
    for i in range(1, n):
        x, y, w, h, a = (int(v) for v in st[i])
        if w < 24 or h < 24 or a < 0.002 * W * H or w > 0.9 * W or h > 0.9 * H or a < 0.35 * w * h:
            continue
        out.append({"kind": "object", "box": [x, y, w, h], "h0": float(h), "x0": x, "x1": x + w,
                    "lines": [{"glyphs": 3, "box": [x, y, w, h], "tall": float(h)}],
                    "widths": [w / max(h, 1)], "heights": [1.0], "offsets": [0], "area": a})
    out.sort(key=lambda b: -b["area"])
    return out[:40]


def layout_findings(ref_lines, dev_lines, W, tol, ref_objs=None, dev_objs=None):
    """Position-independent structure comparison: blocks are matched by SHAPE (line count, relative line
    widths and heights), then their arrangement is compared: blocks side by side in REF but stacked in DEV
    (a column wrapped), a column moved, list items indented differently."""
    rb = text_blocks(ref_lines) + list(ref_objs or [])
    db = text_blocks(dev_lines) + list(dev_objs or [])
    found = []
    if len(rb) < 2 or len(db) < 2:
        return found
    Hr_ = max([b["box"][1] + b["box"][3] for b in rb] + [1])
    Hd_ = max([b["box"][1] + b["box"][3] for b in db] + [1])

    def rel_dist(a, b):     # identical-looking blocks (repeated buttons, card titles) pair with the one in the same place
        return abs((a["box"][0] + a["box"][2] / 2) - (b["box"][0] + b["box"][2] / 2)) / max(W, 1) +             abs(a["box"][1] / Hr_ - b["box"][1] / Hd_)
    cand = []
    for i, a in enumerate(rb):
        for j, b in enumerate(db):
            s = _block_sim(a, b)
            if s >= 0.8:
                cand.append((s - 0.6 * rel_dist(a, b), s, i, j))   # shape first, but the same place wins among look-alikes
    cand.sort(reverse=True)
    cand = [(s, i, j) for _, s, i, j in cand]
    pairs, ui, uj = [], set(), set()
    for s, i, j in cand:
        if s < 0.8 or i in ui or j in uj:
            continue
        ui.add(i)
        uj.add(j)
        pairs.append((i, j))
    if len(pairs) < 2:
        return found
    rrow, rrows = _rows(rb)
    drow, drows = _rows(db)
    # 1. side-by-side relations: in the same row in REF but not in DEV (or the reverse)
    def first_line(b):
        return b["lines"][0]["box"]

    def same_row(a, b):        # side by side: first lines overlap vertically, the blocks do not overlap horizontally
        A, B = first_line(a), first_line(b)
        ov = min(A[1] + A[3], B[1] + B[3]) - max(A[1], B[1])
        hx = min(a["box"][0] + a["box"][2], b["box"][0] + b["box"][2]) - max(a["box"][0], b["box"][0])
        return ov > 0.5 * min(A[3], B[3]) and hx <= 0.1 * min(a["box"][2], b["box"][2])

    def stacked(a, b):         # one block starts below the other one ends
        return a["box"][1] >= b["box"][1] + b["box"][3] - 2 or b["box"][1] >= a["box"][1] + a["box"][3] - 2
    wrapped, joined = set(), set()
    for (i1, j1) in pairs:
        for (i2, j2) in pairs:
            if i1 >= i2:
                continue
            r_same, d_same = same_row(rb[i1], rb[i2]), same_row(db[j1], db[j2])
            r_stack, d_stack = stacked(rb[i1], rb[i2]), stacked(db[j1], db[j2])
            if r_same and not d_same and d_stack:
                wrapped.add(j1 if db[j1]["box"][1] > db[j2]["box"][1] else j2)
            if not r_same and r_stack and d_same:
                joined.update((j1, j2))
    if wrapped:
        # per REF row: how many of its blocks stay side by side in DEV, how many fall to another row
        rows_out = []
        for r in range(len(rrows)):
            m = [(i, j) for i, j in pairs if rrow[i] == r]
            if len(m) < 2:
                continue
            dev_rows = [drow[j] for _, j in m]
            main = max(set(dev_rows), key=dev_rows.count)
            main_blocks = [db[j] for _, j in m if drow[j] == main]
            row_top = min(x["box"][1] for x in main_blocks)
            row_bottom = max(x["box"][1] + x["box"][3] for x in main_blocks)
            # really on another row: starts below the row (not a few px of jitter)
            dropped = [j for _, j in m if drow[j] != main and
                       (db[j]["box"][1] >= row_bottom - 2 or db[j]["box"][1] + db[j]["box"][3] <= row_top + 2)]
            if dropped:
                rows_out.append((len(m), len(m) - len(dropped), dropped, m))
        if rows_out:
            n_ref, n_dev, _, _ = max(rows_out, key=lambda t: (t[0], -t[1]))
            boxes = [db[j]["box"] for j in sorted({j for t in rows_out for j in t[2]})]
            refbox = [rb[i]["box"] for t in rows_out for i, j in t[3] if j in t[2]]
            found.append(_f("grid_columns", "high", boxes[0], {"ref_side_by_side": n_ref, "dev_side_by_side": n_dev,
                                                               "rows_affected": len(rows_out), "dropped_blocks": boxes,
                                                               "ref_position": refbox},
                            f"REF has {n_ref} columns side by side; DEV has only {n_dev} — "
                            f"{n_ref - n_dev} column(s) dropped to a new row below"
                            + (f" (seen in {len(rows_out)} rows, e.g. headings and their lists)" if len(rows_out) > 1 else ""),
                            "give the row room for every column: spans must fit in 12 (e.g. 3 × span 4), then check "
                            "column width / max-width, gutter, container width and min-width"))
    if joined:
        boxes = [db[j]["box"] for j in sorted(joined)]
        found.append(_f("grid_columns", "high", boxes[0], {"joined_blocks": boxes},
                        "blocks stacked in REF are side by side in DEV", "make these blocks separate rows / full-width columns"))
    # 2. indentation: (a) lines inside a block, (b) a block relative to the block right above it in the same
    #    column (a list under its heading) — e.g. the default ul padding-left of a footer menu
    pmap = dict(pairs)
    indent_of = {}

    def above(blocks, k):
        b = blocks[k]
        best = None
        for o, a in enumerate(blocks):
            if o == k:
                continue
            gap = b["box"][1] - (a["box"][1] + a["box"][3])
            same_col = abs(a["box"][0] - b["box"][0]) <= 4 * max(a["h0"], b["h0"]) or \
                (a["box"][0] < b["box"][0] + b["box"][2] and a["box"][0] + a["box"][2] > b["box"][0])
            if -2 <= gap <= 3.5 * max(a["h0"], b["h0"]) and same_col and (best is None or gap < best[0]):
                best = (gap, o)
        return best[1] if best else None
    for i, j in pairs:
        a, b = rb[i], db[j]
        thr = max(8.0, tol + 2, 0.6 * b["h0"])
        if len(a["lines"]) >= 2 and len(a["lines"]) == len(b["lines"]):
            med = float(np.median([q - p for p, q in zip(a["offsets"][1:], b["offsets"][1:])]))
            if abs(med) > thr:
                indent_of[j] = med
                found.append(_f("indent", "high", b["box"], {"indent_delta_px": round(med)},
                                f"lines under the first line are indented {med:+.0f}px in DEV vs REF "
                                f"(list padding-left / margin / text-indent)",
                                "match padding-left / margin-left / text-indent of the indented lines (lists often carry a default padding-left)"))
        ia, ja = above(rb, i), above(db, j)
        if ia is not None and ja is not None and pmap.get(ia) == ja:
            ro = a["box"][0] - rb[ia]["box"][0]
            do = b["box"][0] - db[ja]["box"][0]
            if abs(do - ro) > thr:
                indent_of[j] = do - ro
                found.append(_f("indent", "high", b["box"], {"indent_delta_px": round(do - ro), "ref_offset": round(ro),
                                                             "dev_offset": round(do)},
                                f"block is indented {do - ro:+.0f}px relative to the line above it (REF {ro:.0f}px, "
                                f"DEV {do:.0f}px)",
                                "match padding-left / margin-left of the lower block (lists often carry a default padding-left)"))
    # 3. column position (same row structure, moved horizontally) — skipped when an indent explains it
    for i, j in pairs:
        if j in wrapped or j in joined:
            continue
        dx = db[j]["box"][0] - rb[i]["box"][0]
        if j in indent_of and abs(dx - indent_of[j]) <= 6:
            continue
        if abs(dx) > max(12, 0.03 * W):
            found.append(_f("block_moved", "medium", db[j]["box"], {"dx": round(dx)},
                            f"block starts {dx:+.0f}px horizontally vs REF (column width / gutter / alignment)",
                            "match column spans, gutter and container width"))
    return found


def normalise_scale(ref, dev, findings, quiet=False):
    rw, dw = ref.shape[1], dev.shape[1]
    notes = []
    if rw == dw:
        return ref, notes
    if quiet:      # two artboards at different zoom: scale is expected, not a defect
        k = rw / dw
        ref = cv2.resize(ref, (dw, max(1, round(ref.shape[0] / k))), interpolation=cv2.INTER_AREA if k > 1 else cv2.INTER_CUBIC)
        notes.append(f"REF artboard scaled ×{1 / k:.3f} to the DEV width")
        return ref, notes
    k = rw / dw
    for s in (2.0, 3.0, 1.5, 4.0):
        if abs(k - s) < 0.01:
            ref = cv2.resize(ref, (dw, max(1, round(ref.shape[0] / k))), interpolation=cv2.INTER_AREA)
            notes.append(f"REF downscaled 1/{s:g} (design export @{s:g}x)")
            return ref, notes
    findings.append({"type": "width_mismatch", "severity": "high", "box": [0, 0, dw, 4],
                     "metrics": {"ref_width": rw, "dev_width": dw},
                     "message": f"REF is {rw}px wide, DEV {dw}px — capture both at the same viewport/section width",
                     "hint": "capture the same section at the same viewport; REF scaled for comparison"})
    ref = cv2.resize(ref, (dw, max(1, round(ref.shape[0] / k))), interpolation=cv2.INTER_AREA)
    notes.append(f"REF rescaled by {1 / k:.3f} to compare")
    return ref, notes


# ----------------------------------------------------------------------------- 2. bands + registration

def content_bands(fg, min_gap=8, min_h=6, max_band=360):
    H = fg.shape[0]
    rows = fg.mean(axis=1) > 0.002
    bands, y, start, gap = [], 0, None, 0
    for y in range(H):
        if rows[y]:
            if start is None:
                start = y
            gap = 0
        elif start is not None:
            gap += 1
            if gap >= min_gap:
                end = y - gap + 1
                if end - start >= min_h:
                    bands.append([start, end])
                start, gap = None, 0
    if start is not None and H - start >= min_h:
        bands.append([start, H])
    out = []
    for a, b in bands or [[0, H]]:
        while b - a > max_band:                      # busy backgrounds: split long bands into strips
            out.append([a, a + max_band // 2])
            a += max_band // 2
        out.append([a, b])
    return out


def register_bands(ref_g, dev_g, bands, profile):
    """Find (dy, dx) for each DEV band inside REF, preferring continuity with the previous band."""
    Hr, W = ref_g.shape
    res_bands = []
    prev = 0
    X = min(24, W // 10)
    for i, (y0, y1) in enumerate(bands):
        tpl = dev_g[y0:y1, X:W - X]
        S = 220 if i == 0 else 90
        ys0 = max(0, y0 + prev - S)
        ys1 = min(Hr, y1 + prev + S)
        if tpl.size == 0 or ys1 - ys0 < tpl.shape[0]:
            res_bands.append({"y0": y0, "y1": y1, "dy": prev, "dx": 0, "score": 0.0, "matched": False, "flat": False})
            continue
        if float(tpl.std()) < 1.5:
            region = ref_g[max(0, min(Hr - 1, y0 + prev)):max(0, min(Hr, y1 + prev)), :]
            flat_ok = region.size > 0 and abs(float(region.mean()) - float(tpl.mean())) < 6
            res_bands.append({"y0": y0, "y1": y1, "dy": prev, "dx": 0, "score": 1.0 if flat_ok else 0.0,
                              "matched": flat_ok, "flat": True})
            continue
        search = ref_g[ys0:ys1, :]
        r = cv2.matchTemplate(search, tpl, cv2.TM_CCOEFF_NORMED)
        dys = (np.arange(r.shape[0]) + ys0 - y0)[:, None]
        dxs = (np.arange(r.shape[1]) - X)[None, :]
        pen = r - 0.0015 * np.abs(dys - prev) - 0.003 * np.abs(dxs)
        iy, ix = np.unravel_index(int(np.argmax(pen)), pen.shape)
        score = float(r[iy, ix])
        dy, dx = int(dys[iy, 0]), int(dxs[0, ix])
        ok = score >= profile["band_score"]
        res_bands.append({"y0": y0, "y1": y1, "dy": dy if ok else prev, "dx": dx if ok else 0, "score": round(score, 3),
                          "matched": ok, "flat": False})
        if ok:
            prev = dy
    return res_bands


def aligned_ref(ref, dev_shape, reg):
    """REF resampled into DEV coordinates band by band (rows between bands use the previous offset)."""
    H, W = dev_shape[:2]
    out = np.zeros((H, W, 3), np.uint8)
    valid = np.zeros((H, W), bool)
    Hr = ref.shape[0]
    offsets = np.zeros(H, int)
    dxo = np.zeros(H, int)
    cur, curx = 0, 0
    bi = 0
    for y in range(H):
        while bi < len(reg) and y >= reg[bi]["y1"]:
            bi += 1
        if bi < len(reg) and reg[bi]["y0"] <= y < reg[bi]["y1"]:
            cur, curx = reg[bi]["dy"], reg[bi]["dx"]
        offsets[y], dxo[y] = cur, curx
    for y in range(H):
        ry = y + offsets[y]
        if 0 <= ry < Hr:
            dx = dxo[y]
            xs0, xs1 = max(0, dx), min(W, W + dx)
            xd0 = xs0 - dx
            out[y, xd0:xd0 + (xs1 - xs0)] = ref[ry, xs0:xs1]
            valid[y, xd0:xd0 + (xs1 - xs0)] = True
    return out, valid, offsets


# ----------------------------------------------------------------------------- 3. perceptual colour

def shift_min_de(a_lab, b_lab, s):
    H, W = a_lab.shape[:2]
    bp = np.pad(b_lab, ((s, s), (s, s), (0, 0)), mode="edge")
    best = np.full((H, W), np.inf, np.float32)
    for dy in range(-s, s + 1):
        for dx in range(-s, s + 1):
            sh = bp[s + dy:s + dy + H, s + dx:s + dx + W]
            np.minimum(best, de(a_lab, sh), out=best)
    return best


# ----------------------------------------------------------------------------- 4. edges

def edge_map(img):
    g = gray_blur(img, 0.8)
    return cv2.Canny(g, 18, 45) > 0


def edge_mismatch(e_a, e_b, tol):
    dt_b = cv2.distanceTransform((~e_b).astype(np.uint8), cv2.DIST_L2, 3)
    return e_a & (dt_b > tol)


# ----------------------------------------------------------------------------- 6. text metrics

def text_lines(img, bg_lab):
    lab = to_lab(img)
    # text ink = THIN strokes that are darker (black-hat) or lighter (top-hat) than their surroundings.
    # Morphology with a 17px element keeps strokes thinner than that and ignores every solid shape larger
    # than it (buttons, badges, cards, filled icons), whatever their colour.
    L = np.ascontiguousarray(lab[..., 0])
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    bh = cv2.morphologyEx(L, cv2.MORPH_BLACKHAT, k)
    th = cv2.morphologyEx(L, cv2.MORPH_TOPHAT, k)
    ink = ((de(lab, bg_lab) > 18) & ((bh > 6) | (th > 6))).astype(np.uint8)
    n, lab_cc, st, _ = cv2.connectedComponentsWithStats(ink, 8)
    if n <= 1:
        return [], np.zeros(ink.shape, bool)
    hs = st[1:, cv2.CC_STAT_HEIGHT]
    ws = st[1:, cv2.CC_STAT_WIDTH]
    areas = st[1:, cv2.CC_STAT_AREA]
    dt_all = cv2.distanceTransform(ink, cv2.DIST_L2, 3)
    # glyphs are thin strokes: a solid painted box (button, badge, filled icon, card edge) fills its bounding box
    # and its distance-to-edge grows with its size; a glyph stroke stays thin relative to the glyph height
    glyph_ids = []
    for i in range(n - 1):
        hh, ww, aa = int(hs[i]), int(ws[i]), int(areas[i])
        if not (3 <= hh <= 72 and ww <= max(8, hh * 6) and aa >= 4):
            continue
        if aa / max(1, hh * ww) > 0.75 and hh > 10:
            continue
        x0, y0 = int(st[i + 1, 0]), int(st[i + 1, 1])
        sub = lab_cc[y0:y0 + hh, x0:x0 + ww] == i + 1
        half_stroke = float(dt_all[y0:y0 + hh, x0:x0 + ww][sub].max())
        if hh > 10 and half_stroke > 0.22 * hh + 1.5:
            continue
        glyph_ids.append(i + 1)
    # a frame (outline of a button/badge drawn by the local-background estimate) encloses other components:
    # real glyphs almost never contain two other glyphs
    if glyph_ids:
        gi = np.array(glyph_ids)
        cx = st[gi, cv2.CC_STAT_LEFT] + st[gi, cv2.CC_STAT_WIDTH] / 2
        cy = st[gi, cv2.CC_STAT_TOP] + st[gi, cv2.CC_STAT_HEIGHT] / 2
        keep = []
        for k, i in enumerate(glyph_ids):
            x0, y0, w0, h0 = st[i, 0], st[i, 1], st[i, 2], st[i, 3]
            if h0 >= 16:
                inside = (cx > x0 + 1) & (cx < x0 + w0 - 1) & (cy > y0 + 1) & (cy < y0 + h0 - 1)
                inside[k] = False
                if inside.sum() >= 2:
                    continue
            keep.append(i)
        glyph_ids = keep
    if not glyph_ids:
        return [], np.zeros(ink.shape, bool)
    glyph = np.isin(lab_cc, glyph_ids)
    med_h = float(np.median([hs[i - 1] for i in glyph_ids]))
    kw = max(3, int(round(med_h * 0.75)))
    joined = cv2.morphologyEx(glyph.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((1, kw), np.uint8))
    joined = cv2.dilate(joined, np.ones((max(1, min(4, int(med_h * 0.35))), 1), np.uint8))   # accents / i-dots
    m, lab2, st2, _ = cv2.connectedComponentsWithStats(joined, 8)
    dt = cv2.distanceTransform(ink, cv2.DIST_L2, 3)
    dist_bg = de(lab, bg_lab)
    glyph_h = np.zeros(n, np.int32)
    glyph_h[1:] = hs
    lines = []
    for j in range(1, m):
        x, y, w, h, area = (int(v) for v in st2[j])
        if w < 3 or h < 4 or h > 120:
            continue
        sel = (lab2[y:y + h, x:x + w] == j) & glyph[y:y + h, x:x + w]
        if sel.sum() < 12:
            continue
        ys, xs = np.nonzero(sel)
        gx0, gx1, gy0, gy1 = x + xs.min(), x + xs.max() + 1, y + ys.min(), y + ys.max() + 1
        ids = np.unique(lab_cc[y:y + h, x:x + w][sel])
        d = dt[y:y + h, x:x + w][sel]
        stroke = float(np.percentile(d, 90)) * 2.0
        # background of THIS line = median of the ring around it (text on a small button / badge / card has its
        # own background; a page-wide estimate would mix the button and the page colours)
        P4 = 4
        wy0, wy1 = max(0, y - P4), min(ink.shape[0], y + h + P4)
        wx0, wx1 = max(0, x - P4), min(ink.shape[1], x + w + P4)
        win = lab[wy0:wy1, wx0:wx1]
        own = np.zeros(win.shape[:2], np.uint8)
        own[y - wy0:y - wy0 + h, x - wx0:x - wx0 + w] = sel
        ring = ~cv2.dilate(own, np.ones((5, 5), np.uint8)).astype(bool)
        bgl = np.median(win[ring], axis=0) if ring.sum() >= 20 else bg_lab[min(bg_lab.shape[0] - 1, y + h // 2), min(bg_lab.shape[1] - 1, x + w // 2)]
        dwin = de(win, np.asarray(bgl, np.float32)[None, None, :])
        oy, ox = y - wy0, x - wx0
        dbox = dwin[oy:oy + h, ox:ox + w]
        # ink colour from the glyph core peak = pixels farthest from the background (anti-aliasing excluded)
        far = dbox[sel]
        cut = np.percentile(far, 97)
        core = sel & (dbox >= cut)
        ink_lab = lab[y:y + h, x:x + w][core if core.sum() >= 4 else sel]
        contrast = max(8.0, float(np.median(far[far >= cut])) if (far >= cut).any() else 8.0)
        # glyph size measured at HALF the line contrast (half-max): the same whether edges are crisp or soft
        half = (dwin >= 0.5 * contrast).astype(np.uint8)
        nh, _, sth, _ = cv2.connectedComponentsWithStats(half, 8)
        gh = [int(sth[k, cv2.CC_STAT_HEIGHT]) for k in range(1, nh)
              if 2 <= sth[k, cv2.CC_STAT_HEIGHT] <= 90 and sth[k, cv2.CC_STAT_AREA] >= 3]
        if not gh:
            gh = [glyph_h[i] for i in ids if i > 0]
        # robust size: median glyph height (dominated by x-height letters), immune to accents and line boxes
        x_h = float(np.median(gh)) if gh else float(h)
        tall = float(np.percentile(gh, 90)) if gh else float(h)
        # ink coverage: anti-aliasing redistributes ink but conserves it, so coverage is rendering-invariant;
        # a bold line covers ~1.4-1.7x the area of the regular one
        # ink MASS (sum of colour distance from background, box padded so blurred edges are included) is
        # conserved by blur / resampling, so mass per pixel of line width is a rendering-invariant weight proxy
        dd = dwin[max(0, int(gy0) - 2 - wy0):int(gy1) + 2 - wy0, max(0, int(gx0) - 2 - wx0):int(gx1) + 2 - wx0].copy()
        dd[dd < 4] = 0
        # vertical ink distribution: body = rows between 10% and 90% of the line's ink mass.
        # Independent of glyphs touching or not and of edge softness -> the font-size proxy
        prof = dd.sum(axis=1)
        cum = np.cumsum(prof) / max(1e-6, prof.sum())
        body = float(np.searchsorted(cum, 0.9) - np.searchsorted(cum, 0.1) + 1)
        coverage = float(dd.sum()) / max(1.0, (gx1 - gx0) * max(contrast, 8.0))
        lines.append({"box": [int(gx0), int(gy0), int(gx1 - gx0), int(gy1 - gy0)], "ink_px": int(sel.sum()),
                      "glyphs": len(gh), "x_h": round(x_h, 2), "tall": round(tall, 2), "body": round(body, 2),
                      "coverage": round(coverage, 4),
                      "stroke": round(stroke, 2), "ink": np.median(ink_lab, axis=0).tolist()})
    lines.sort(key=lambda l: (l["box"][1], l["box"][0]))
    # narrow fragments (a single letter split off a word) are only judged AFTER merging with their line
    merged = [l for l in merge_line_fragments(lines) if not (l["box"][2] < 0.8 * l["box"][3] and l["glyphs"] <= 1) and l["box"][2] >= 6]
    return merged, glyph


def merge_line_fragments(lines):
    """Words of one line can be segmented separately depending on rasterisation: merge fragments that share a
    baseline and are separated by less than ~1.6 glyph heights, so both images are compared line-by-line."""
    out = []
    for ln in sorted(lines, key=lambda l: (l["box"][0])):
        x, y, w, h = ln["box"]
        tgt = None
        for o in out:
            ox, oy, ow, oh = o["box"]
            ref_h = max(o["tall"], ln["tall"], 4)
            if abs((oy + oh) - (y + h)) <= 0.35 * ref_h + 1 and abs((oy + oh / 2) - (y + h / 2)) <= 0.5 * ref_h + 1 \
                    and 0 <= x - (ox + ow) <= min(2.6 * ref_h, 32):
                tgt = o
                break
        if tgt is None:
            out.append(dict(ln))
            continue
        ox, oy, ow, oh = tgt["box"]
        nx0, ny0 = min(ox, x), min(oy, y)
        nx1, ny1 = max(ox + ow, x + w), max(oy + oh, y + h)
        tot = tgt["ink_px"] + ln["ink_px"]
        wa, wb = tgt["ink_px"] / tot, ln["ink_px"] / tot
        area_a, area_b = ow * max(tgt["tall"], 1), w * max(ln["tall"], 1)
        tgt.update({"box": [nx0, ny0, nx1 - nx0, ny1 - ny0], "ink_px": tot, "glyphs": tgt["glyphs"] + ln["glyphs"],
                    "x_h": round(wa * tgt["x_h"] + wb * ln["x_h"], 2), "tall": max(tgt["tall"], ln["tall"]),
                    "stroke": round(wa * tgt["stroke"] + wb * ln["stroke"], 2),
                    "coverage": round((tgt["coverage"] * area_a + ln["coverage"] * area_b) / max(1, area_a + area_b), 4),
                    "ink": [wa * a + wb * b for a, b in zip(tgt["ink"], ln["ink"])]})
    out.sort(key=lambda l: (l["box"][1], l["box"][0]))
    return out


def baseline_extent(lines, box, h):
    """Ink width of everything on the same baseline inside the pair's window, measured identically on both
    images, so it does not depend on how words were split into fragments."""
    x0, x1 = box[0] - 1.6 * h, box[0] + box[2] + 1.6 * h
    cy0, cy1 = box[1] - 0.25 * h, box[1] + box[3] + 0.25 * h
    sel = [l for l in lines if cy0 <= l["box"][1] + l["box"][3] / 2 <= cy1 and l["box"][0] < x1 and l["box"][0] + l["box"][2] > x0]
    if not sel:
        return 0
    return max(l["box"][0] + l["box"][2] for l in sel) - min(l["box"][0] for l in sel)


def paragraphs(lines):
    blocks = []
    for ln in lines:
        x, y, w, h = ln["box"]
        hit = None
        for b in blocks:
            lx, ly, lw, lh = b["lines"][-1]["box"]
            if 0 <= y - (ly + lh) <= max(lh, h) * 1.1 and min(x + w, b["x1"]) - max(x, b["x0"]) > 0 and abs(h - lh) <= max(4, 0.35 * lh):
                hit = b
                break
        if hit:
            hit["lines"].append(ln)
            hit["x0"], hit["x1"] = min(hit["x0"], x), max(hit["x1"], x + w)
        else:
            blocks.append({"lines": [ln], "x0": x, "x1": x + w})
    for b in blocks:
        ls = b["lines"]
        b["box"] = [b["x0"], ls[0]["box"][1], b["x1"] - b["x0"], ls[-1]["box"][1] + ls[-1]["box"][3] - ls[0]["box"][1]]
        b["align"] = alignment_of(b)
    return blocks


def alignment_of(b):
    ls = b["lines"]
    if len(ls) < 2:
        return "single"
    lefts = np.array([l["box"][0] for l in ls], float)
    rights = np.array([l["box"][0] + l["box"][2] for l in ls], float)
    centers = (lefts + rights) / 2
    body = slice(0, len(ls) - 1)          # last line of a justified paragraph is ragged
    if len(ls) >= 3 and np.ptp(lefts) <= 2.5 and np.ptp(rights[body]) <= 2.5 and \
            (rights[:-1] >= b["x1"] - 3).all():
        return "justify"
    if np.ptp(lefts) <= 2.5:
        return "left"
    if np.ptp(rights) <= 2.5:
        return "right"
    if np.ptp(centers) <= 3.5:
        return "center"
    return "mixed"


def compare_text(ref_lines, dev_lines, profile, tol):
    found = []
    used = set()
    pairs = []
    for dl in dev_lines:
        dx, dy, dw, dh = dl["box"]
        best = None
        for i, rl in enumerate(ref_lines):
            if i in used:
                continue
            rx, ry, rw, rh = rl["box"]
            if abs((ry + rh / 2) - (dy + dh / 2)) > max(6, 0.6 * max(rh, dh)):
                continue
            ov = min(rx + rw, dx + dw) - max(rx, dx)
            if ov <= 0.4 * min(rw, dw):
                continue
            iou = ov / (max(rx + rw, dx + dw) - min(rx, dx))
            if best is None or iou > best[0]:
                best = (iou, i)
        if best:
            used.add(best[1])
            pairs.append((ref_lines[best[1]], dl))
    # renderer bias: Figma vs Chrome (or 1x vs 2x) draw ALL text lighter/heavier by a similar factor;
    # only lines that deviate from that page-wide factor have a different font-weight
    ratios = sorted(d["coverage"] / max(1e-6, r["coverage"]) for r, d in pairs if r["coverage"] > 0 and d["coverage"] > 0
                    and min(r["glyphs"], d["glyphs"]) >= 3)
    bias = ratios[len(ratios) // 2] if len(ratios) >= 3 else 1.0
    weight_thr = profile["stroke_ratio"] if len(ratios) >= 3 else max(profile["stroke_ratio"], 0.5)
    for rl, dl in pairs:
        rx, ry, rw, rh = rl["box"]
        dx, dy, dw, dh = dl["box"]
        box = [min(rx, dx), min(ry, dy), max(rx + rw, dx + dw) - min(rx, dx), max(ry + rh, dy + dh) - min(ry, dy)]
        r_t, d_t = rl["tall"], dl["tall"]
        r_b, d_b = rl.get("body", r_t), dl.get("body", d_t)
        # both the glyph-height and the ink-body measures must agree before calling it a size change
        size_bad = (abs(r_t - d_t) > profile["text_h"] and abs(r_t - d_t) / max(r_t, 1) > profile["text_h_ratio"]
                    and abs(r_b - d_b) >= max(1.0, profile["text_h_ratio"] * max(r_b, 1)) and min(r_t, d_t) >= 7
                    and min(rl["glyphs"], dl["glyphs"]) >= 2
                    and rh <= 3.2 * max(r_b, 1) and dh <= 3.2 * max(d_b, 1))     # skip lines merged with their neighbour
        if size_bad:
            sc = r_t / max(d_t, 1)
            found.append(_f("text_size", "high", box, {"ref_glyph_h": r_t, "dev_glyph_h": d_t, "scale": round(sc, 3)},
                            f"text size differs: glyph height REF {r_t:g}px vs DEV {d_t:g}px (≈ font-size ×{sc:.2f})",
                            "set font-size ≈ DEV size × scale; check font-family first"))
        elif (lambda er, ed: abs(er - ed) / max(er, 1) > profile["text_w_ratio"] and abs(er - ed) > 3)(
                baseline_extent(ref_lines, box, max(rh, dh)), baseline_extent(dev_lines, box, max(rh, dh))):
            rw, dw = baseline_extent(ref_lines, box, max(rh, dh)), baseline_extent(dev_lines, box, max(rh, dh))
            found.append(_f("text_width", "medium", box, {"ref_w": rw, "dev_w": dw},
                            f"same line is {dw}px wide in DEV vs {rw}px in REF (letter-spacing / font-family / weight)",
                            "check font-family, letter-spacing, font-weight"))
        r_s, d_s = rl["stroke"], dl["stroke"]
        r_c, d_c = rl["coverage"], dl["coverage"]
        rel = (d_c / max(1e-6, r_c)) / bias
        same_size = not size_bad and abs(rw - dw) / max(rw, 1) < 0.12
        if same_size and (rel > 1 + weight_thr or rel < 1 / (1 + weight_thr)) and min(rl["glyphs"], dl["glyphs"]) >= 3:
            heavier = "REF" if rel < 1 else "DEV"
            found.append(_f("text_weight", "high", box, {"ref_coverage": r_c, "dev_coverage": d_c, "ref_stroke": r_s, "dev_stroke": d_s},
                            f"font weight differs: ink coverage {r_c:.3f} REF vs {d_c:.3f} DEV ({heavier} is bolder)",
                            "adjust font-weight (or load the right font weight file)"))
        thin = min(r_s, d_s) < 2.6           # thin glyphs never reach their true colour when anti-aliased
        dv = np.array(rl["ink"]) - np.array(dl["ink"])
        # for small text people judge lightness much more than hue; subpixel (ClearType) fringes and JPEG
        # ringing also tint glyph cores. Weigh chroma down, more for thin strokes.
        dv = dv * (np.array([1.0, 0.5, 0.5]) if thin else np.array([1.0, 0.7, 0.7]))
        cde = float(np.linalg.norm(dv))
        if cde > profile["text_de"] * (1.5 if thin else 1.0) and min(rl["glyphs"], dl["glyphs"]) >= 2:
            found.append(_f("text_color", "medium", box, {"ref": lab_to_hex(rl["ink"]), "dev": lab_to_hex(dl["ink"]), "dE": round(cde, 1)},
                            f"text colour differs: REF {lab_to_hex(rl['ink'])} vs DEV {lab_to_hex(dl['ink'])} (ΔE {cde:.1f})",
                            "set color to the REF value"))
        if abs(rx - dx) > tol + 1 and abs((rx + rw) - (dx + dw)) > tol + 1 and abs(rw - dw) <= max(3, 0.03 * rw):
            found.append(_f("text_position", "medium", box, {"dx": dx - rx},
                            f"text line shifted {dx - rx:+d}px horizontally", "check padding / margin / text-align"))
        if abs(ry - dy) > tol + 1:
            found.append(_f("text_position", "medium", box, {"dy": dy - ry},
                            f"text line shifted {dy - ry:+d}px vertically inside its block", "check line-height / margin / padding"))
    for i, rl in enumerate(ref_lines):
        if i not in used and rl["ink_px"] > 40:
            found.append(_f("text_missing", "high", rl["box"], {}, "text line present in REF has no counterpart in DEV "
                            "(missing text or different wrapping)", "check content, width and font-size"))
    paired_dev = {id(d) for _, d in pairs}
    for dl in dev_lines:
        if id(dl) not in paired_dev and dl["ink_px"] > 40:
            found.append(_f("text_extra", "high", dl["box"], {}, "text line in DEV has no counterpart in REF "
                            "(extra text or different wrapping)", "check content, width and font-size"))
    # paragraph level: wrap + alignment (blocks paired one-to-one by best overlap)
    rb, db = paragraphs(ref_lines), paragraphs(dev_lines)
    cand = sorted(((_iou(r["box"], d["box"]), i, j) for i, r in enumerate(rb) for j, d in enumerate(db)), reverse=True)
    ur, ud, bpairs = set(), set(), []
    for iou, i, j in cand:
        if iou < 0.3 or i in ur or j in ud:
            continue
        ur.add(i)
        ud.add(j)
        bpairs.append((rb[i], db[j]))
    for r, d in bpairs:
        if True:
            box = [min(r["box"][0], d["box"][0]), min(r["box"][1], d["box"][1]),
                   max(r["box"][0] + r["box"][2], d["box"][0] + d["box"][2]) - min(r["box"][0], d["box"][0]),
                   max(r["box"][1] + r["box"][3], d["box"][1] + d["box"][3]) - min(r["box"][1], d["box"][1])]
            def inside(L):
                return sum(1 for l in L if box[0] <= l["box"][0] + l["box"][2] / 2 <= box[0] + box[2]
                           and box[1] <= l["box"][1] + l["box"][3] / 2 <= box[1] + box[3])
            nr_, nd_ = inside(ref_lines), inside(dev_lines)        # same window on both images
            if nr_ != nd_ and max(nr_, nd_) >= 2:
                found.append(_f("line_wrap", "high", box, {"ref_lines": nr_, "dev_lines": nd_},
                                f"paragraph wraps into {nd_} lines in DEV vs {nr_} in REF",
                                "match container width, font-size, letter-spacing; then check text"))
            if r["align"] != d["align"] and "single" not in (r["align"], d["align"]) and "mixed" not in (r["align"], d["align"]):
                found.append(_f("text_align", "high", box, {"ref": r["align"], "dev": d["align"]},
                                f"paragraph alignment: REF {r['align']} vs DEV {d['align']}",
                                f"set text-align: {r['align']}"))
    return found, pairs


def _f(t, sev, box, metrics, msg, hint):
    return {"type": t, "severity": sev, "box": [int(v) for v in box], "metrics": metrics, "message": msg, "hint": hint}


# ----------------------------------------------------------------------------- 5 + fusion

def tiles_reduce(mask_or_val, T):
    H, W = mask_or_val.shape
    Hp, Wp = (H + T - 1) // T * T, (W + T - 1) // T * T
    a = np.zeros((Hp, Wp), np.float32)
    a[:H, :W] = mask_or_val
    return a.reshape(Hp // T, T, Wp // T, T).mean(axis=(1, 3))


def compare(ref, dev, profile_name="figma", tol=2.0, dev_nodes=None, isolate=True):
    P = dict(PROFILES[profile_name])
    findings = []
    # 0. strip the canvas around a design frame (both sides when they are plain screenshots; DEV captured
    #    by section_parity is the exact element, so it is never cropped when DOM nodes are given)
    # only screenshots / design exports can carry a canvas; exact element captures never do
    chrome_note = None
    if isolate and not dev_nodes:
        ref, dev, chrome_note = strip_browser_chrome(ref, dev)
    ref_c, ref_ab = isolate_artboard(ref) if isolate else (ref, None)
    dev_c, dev_ab = (dev, None) if (dev_nodes or not isolate) else isolate_artboard(dev)
    pre_notes = [chrome_note] if chrome_note else []
    if ref_ab:
        ref = ref_c
        pre_notes.append(f"REF: design frame isolated from a {ref_ab['canvas']} canvas at {ref_ab['box']}")
    if dev_ab:
        dev = dev_c
        pre_notes.append(f"DEV: frame isolated from a {dev_ab['canvas']} canvas at {dev_ab['box']}")
    scale = dev.shape[1] / ref.shape[1]
    # a non-integer zoom (e.g. a design frame viewed at 87%) resamples every edge and glyph: tolerate it
    resampled = abs(scale - 1) > 0.02 and not any(abs(1 / scale - s) < 0.01 for s in (2.0, 3.0, 1.5, 4.0))
    if resampled:
        P.update(edge_tol=P["edge_tol"] + 1.5, tile_edge=P["tile_edge"] * 2, stroke_ratio=P["stroke_ratio"] + 0.15,
                 tile_px_frac=P["tile_px_frac"] * 1.5, micro_de=999.0, min_region=P["min_region"] * 2)
    ref, notes = normalise_scale(ref, dev, findings, quiet=bool(ref_ab or dev_ab))
    notes = pre_notes + notes
    H, W = dev.shape[:2]
    Hr = ref.shape[0]
    if ref_ab:
        for c, rr in ref_ab["radius"].items():
            if dev_ab:
                dr = dev_ab["radius"].get(c)
            elif dev_nodes:         # DEV captured as an element: read its real border-radius from the DOM
                root = next((nd for nd in dev_nodes if nd.get("i") == 0), None)
                prop = {"tl": "border-top-left-radius", "tr": "border-top-right-radius",
                        "bl": "border-bottom-left-radius", "br": "border-bottom-right-radius"}[c]
                try:
                    dr = float(str((root or {}).get("st", {}).get(prop, "0")).split("px")[0] or 0)
                except ValueError:
                    dr = 0.0
            else:
                dr = None
            if rr is None or dr is None:
                continue
            rr_s = rr * scale
            if abs(rr_s - dr) > max(3.0, tol + 1):
                findings.append(_f("container_radius", "medium", [0 if "l" in c else W - 40, 0 if "t" in c else H - 40, 40, 40],
                                   {"corner": c, "ref_radius": round(rr_s, 1), "dev_radius": dr},
                                   f"frame corner {c}: radius ≈{rr_s:.0f}px in REF vs ≈{dr:.0f}px in DEV",
                                   "set border-radius (and overflow:hidden) on the section / footer container"))

    # global background tone
    def border_bg(img):
        k = max(2, min(img.shape[:2]) // 100)
        v = np.concatenate([img[:k].reshape(-1, 3), img[-k:].reshape(-1, 3), img[:, :k].reshape(-1, 3), img[:, -k:].reshape(-1, 3)])
        return np.median(v, axis=0)
    bgr_, bgd_ = border_bg(ref), border_bg(dev)
    tone = float(de(to_lab(bgr_.reshape(1, 1, 3).astype(np.uint8)), to_lab(bgd_.reshape(1, 1, 3).astype(np.uint8)))[0, 0])
    if tone > P["flat_de"]:
        findings.append(_f("background_tone", "high" if tone > 5 else "medium", [0, 0, W, H],
                           {"ref": "#%02x%02x%02x" % tuple(int(c) for c in bgr_), "dev": "#%02x%02x%02x" % tuple(int(c) for c in bgd_),
                            "dE": round(tone, 2)},
                           f"section background differs (ΔE {tone:.1f})", "set the section background colour/gradient/image"))

    # registration
    bg_dev = local_background(dev)
    fg_dev = de(to_lab(dev), bg_dev) > 8
    bands = content_bands(fg_dev)
    reg = register_bands(gray_blur(ref, 1.2), gray_blur(dev, 1.2), bands, P)
    ref_al, valid, offsets = aligned_ref(ref, dev.shape, reg)
    if ref_ab or dev_ab:
        # the frame outline itself was cut out of a canvas and resampled: its last pixels are a blend of frame and
        # canvas, not content. Radius / size of the frame are judged separately (container_radius, height).
        m = 3
        valid[:m, :] = valid[-m:, :] = False
        valid[:, :m] = valid[:, -m:] = False

    # band-level layout findings
    prev = None
    for b in reg:
        box = [0, b["y0"], W, b["y1"] - b["y0"]]
        if not b["matched"] and not b["flat"]:
            findings.append(_f("block_unmatched", "high", box, {"score": b["score"]},
                               f"content band y={b['y0']}-{b['y1']} has no matching block in REF (changed, missing or extra content)",
                               "compare this block manually; structure/content differs"))
        elif b["matched"] and prev is not None and abs(b["dy"] - prev["dy"]) > tol:
            delta = b["dy"] - prev["dy"]
            findings.append(_f("spacing", "high" if abs(delta) > 6 else "medium", [0, b["y0"] - 4, W, 8],
                               {"gap_delta_px": delta, "at_dev_y": b["y0"]},
                               f"vertical gap above the block at DEV y={b['y0']} must change by {delta:+d}px to match REF",
                               "fix the margin/padding between these two blocks (this is the ROOT cause of everything shifting below)"))
        if b["matched"] and abs(b["dx"]) > tol:
            findings.append(_f("horizontal_shift", "medium", box, {"dx": b["dx"]},
                               f"block y={b['y0']}-{b['y1']} is shifted {(-b['dx']):+d}px horizontally vs REF",
                               "check container width / padding-left / alignment"))
        if b["matched"]:
            prev = b
    first = next((b for b in reg if b["matched"] and not b["flat"]), None)
    if first and abs(first["dy"]) > tol:
        findings.append(_f("spacing", "high" if abs(first["dy"]) > 6 else "medium", [0, 0, W, max(4, first["y0"])],
                           {"top_delta_px": first["dy"]},
                           f"content starts {first['dy']:+d}px off: DEV needs {first['dy']:+d}px space above the first block (section padding-top / crop)",
                           "fix section padding-top, or capture the exact same crop"))
    if reg and reg[0]["y0"] < 140 and not reg[0]["matched"] and not reg[0]["flat"]:
        findings.append(_f("crop_contamination", "high", [0, reg[0]["y0"], W, reg[0]["y1"] - reg[0]["y0"]], {},
                           "top of DEV capture contains a block REF does not have (sticky header / previous section?)",
                           "hide fixed/sticky overlays and capture exactly the section element"))
    if abs(Hr - H) > tol:
        findings.append(_f("height", "high" if abs(Hr - H) > 8 else "medium", [0, min(H, Hr) - 4, W, 8],
                           {"ref_h": Hr, "dev_h": H},
                           f"section height REF {Hr}px vs DEV {H}px ({H - Hr:+d}px)",
                           "follow the 'spacing' findings top-down; height is their sum"))
    # REF content not covered by aligned DEV bands (missing in DEV)
    covered = np.zeros(Hr, bool)
    for y in range(H):
        ry = y + offsets[y]
        if 0 <= ry < Hr:
            covered[ry] = True
    fg_ref_rows = (de(to_lab(ref), local_background(ref)) > 8).mean(axis=1) > 0.002
    miss_rows = fg_ref_rows & ~covered
    if miss_rows.sum() > 6:
        ys = np.nonzero(miss_rows)[0]
        findings.append(_f("block_missing", "high", [0, int(ys.min()), W, int(ys.max() - ys.min() + 1)], {"rows": int(miss_rows.sum())},
                           "REF has content rows that do not exist in DEV (box in REF coordinates)",
                           "content missing in DEV or DEV is cropped short", ))
        findings[-1]["coords"] = "ref"

    # pixel / edge / ssim maps in DEV coordinates
    dev_m = cv2.GaussianBlur(dev, (0, 0), 0.8) if resampled else dev
    ref_m = cv2.GaussianBlur(ref_al, (0, 0), 0.8) if resampled else ref_al
    lab_d, lab_r = to_lab(dev_m), to_lab(ref_m)
    s = int(round(tol))
    dmap = np.maximum(shift_min_de(lab_d, lab_r, s), shift_min_de(lab_r, lab_d, s))
    dmap[~valid] = 0
    e_d, e_r = edge_map(dev_m), edge_map(ref_m)
    e_r &= valid
    miss_e = edge_mismatch(e_r, e_d, P["edge_tol"])
    extra_e = edge_mismatch(e_d, e_r, P["edge_tol"]) & valid
    _, smap = structural_similarity(gray_blur(dev, 1.0), gray_blur(ref_al, 1.0), full=True, data_range=255, win_size=7)
    smap[~valid] = 1.0

    # text
    # text lines are segmented on the ORIGINAL images, then REF boxes are moved into DEV coordinates
    t_ref, _ = text_lines(ref, local_background(ref))
    t_dev, glyph_d = text_lines(dev, bg_dev)
    if dev_nodes:
        # icons / images are compared as shapes, not as text (their pieces would look like odd "lines")
        media = [n["box"] for n in dev_nodes if n.get("kind") in ("svg", "img") or n.get("tag") in ("svg", "img")]

        def in_media(l):
            x, y, w, h = l["box"]
            cx, cy = x + w / 2, y + h / 2
            return any(mx - 2 <= cx <= mx + mw + 2 and my - 2 <= cy <= my + mh + 2 for mx, my, mw, mh in media)
        t_dev = [l for l in t_dev if not in_media(l)]
        t_ref = [l for l in t_ref if not in_media(l)]
    layout = layout_findings(t_ref, t_dev, W, tol,
                             object_blocks(ref), object_blocks(dev))
    findings.extend(layout)
    # where each part of REF went in DEV (resized image / moved column), independent of segmentation
    groups = region_correspondence(ref, dev, tol)
    regions = region_findings(groups, W, H, tol) + sharpness_findings(ref, dev, groups)
    moved_r = [r for r in regions if r["type"] == "region_moved"]
    findings[:] = [f for f in findings if not (f["type"] == "block_moved" and any(
        _inside(f["box"], r["box"], 8) and abs(f["metrics"].get("dx", 0) - r["metrics"]["dx"]) <= 16 for r in moved_r))]
    findings.extend(regions)
    t_ref = [map_ref_line(l, reg) for l in t_ref]
    t_ref = [l for l in t_ref if l["box"][1] + l["box"][3] > 0 and l["box"][1] < H]
    tfind, tpairs = compare_text(t_ref, t_dev, P, tol)
    findings.extend(tfind)
    text_mask = np.zeros((H, W), bool)
    if P["suppress_text_pixels"]:
        flagged_boxes = [f["box"] for f in tfind]
        for rl, dl in tpairs:
            for bx in (rl["box"], dl["box"]):
                if any(_iou(bx, fb) > 0 for fb in flagged_boxes):
                    continue
                x, y, w, h = bx
                text_mask[max(0, y - 3):y + h + 3, max(0, x - 3):x + w + 3] = True
    # photos (known from the DEV DOM): resampling / 1px crop changes alter many pixels without any visible
    # difference, so inside photos only a substantial change (wrong image / wrong crop) counts
    photo = np.zeros((H, W), bool)
    for nd in (dev_nodes or []):
        if nd.get("kind") == "img" or nd.get("bgimg"):
            bx, by, bw, bh = (int(round(v)) for v in nd["box"])
            if bw * bh >= 1600:
                photo[max(0, by):max(0, by + bh), max(0, bx):max(0, bx + bw)] = True
    miss_e &= ~photo
    extra_e &= ~photo
    # tiles
    T = P["tile"]
    px_frac = tiles_reduce((dmap > P["px_de"]) & ~text_mask, T)
    flat = tiles_reduce(np.where(text_mask, 0, dmap), T)
    me = tiles_reduce(miss_e & ~text_mask, T)
    ee = tiles_reduce(extra_e & ~text_mask, T)
    ss = tiles_reduce(np.where(text_mask, 1.0, smap), T)
    struct = tiles_reduce((e_d | e_r).astype(np.float32), T) > 0.01
    flag = (px_frac > P["tile_px_frac"]) | (me > P["tile_edge"]) | (ee > P["tile_edge"]) | \
           ((flat > P["flat_de"] * 1.6) & (px_frac > 0.25)) | ((ss < P["ssim_min"]) & struct)
    n, lab_t, st, _ = cv2.connectedComponentsWithStats(flag.astype(np.uint8), 8)
    micro = []
    for i in range(1, n):
        tx, ty, tw, th, _ = (int(v) for v in st[i])
        x, y, w, h = tx * T, ty * T, min(W, (tx + tw) * T) - tx * T, min(H, (ty + th) * T) - ty * T
        sl = (slice(y, y + h), slice(x, x + w))
        m_e, x_e = int(miss_e[sl][~text_mask[sl]].sum()), int(extra_e[sl][~text_mask[sl]].sum())
        hot = (dmap[sl] > P["px_de"]) & ~text_mask[sl]
        # edge evidence is robust to anti-aliasing, so it weighs more than raw pixel difference
        evidence = int(hot.sum()) + 3 * (m_e + x_e)
        if evidence < P["min_region"]:
            if m_e + x_e >= 8:
                micro.append([x, y, w, h, m_e, x_e])
            continue
        if P["suppress_text_pixels"] and (m_e + x_e) < 10 and hot.mean() < 0.5:
            continue    # design export vs browser: scattered pixel noise without structural change = anti-aliasing
        mean_de = float(dmap[sl][hot].mean()) if hot.any() else 0.0
        ph = photo[sl]
        if ph.mean() > 0.5:
            if (hot & ph).sum() < 0.35 * ph.sum():
                continue    # photo resampled / cropped by a pixel: not visible
            f = _f("image_differs", "high", [x, y, w, h], {"mean_dE": round(mean_de, 1), "changed": round(float((hot & ph).sum() / ph.sum()), 2)},
                   f"image content differs here ({100 * (hot & ph).sum() / ph.sum():.0f}% of the photo area, ΔE {mean_de:.1f})",
                   "check the image asset, aspect ratio and object-fit / object-position (crop)")
            findings.append(f)
            continue
        if m_e > 2 * max(1, x_e) and m_e >= 30:
            t, msg, hint = "missing_detail", "REF has lines/shapes here that DEV lacks (icon, border, decoration, background pattern)", \
                "add the missing graphic: background image, pseudo-element, SVG/icon or border"
        elif x_e > 2 * max(1, m_e) and x_e >= 30:
            t, msg, hint = "extra_detail", "DEV draws lines/shapes here that REF does not have", "remove the extra border/icon/decoration"
        elif hot.sum() > 0.6 * hot.size and m_e + x_e < 0.05 * hot.size:
            t, msg, hint = "color_fill", f"same shapes, different colour/tone (ΔE {mean_de:.1f})", "set background/fill colour to the REF value"
        else:
            t, msg, hint = "shape_or_content", f"shapes/content differ in this area (ΔE {mean_de:.1f}, missing edges {m_e}, extra {x_e})", \
                "compare element-by-element: size, radius, shadow, image asset, icon"
        sev = "high" if evidence > 1500 or mean_de > 15 else "medium"
        f = _f(t, sev, [x, y, w, h], {"evidence_px": evidence, "mean_dE": round(mean_de, 1), "missing_edges": m_e, "extra_edges": x_e},
               msg, hint)
        if hot.any():
            f["metrics"]["ref_color"] = lab_to_hex(np.median(lab_r[sl][hot], axis=0))
            f["metrics"]["dev_color"] = lab_to_hex(np.median(lab_d[sl][hot], axis=0))
        findings.append(f)

    # soft tone: shadows, overlays, opacity, gradients, faint tints. Broad and low-contrast, so pixel thresholds
    # sized for JPEG noise miss them; after a Gaussian blur (sigma 4) the 8px JPEG block noise averages out
    # while a real tone change stays. Edges are excluded (ringing), and a region must be large.
    soft_map = de(to_lab(cv2.GaussianBlur(ref_al, (0, 0), 4)), to_lab(cv2.GaussianBlur(dev, (0, 0), 4)))
    edges_any = cv2.dilate((e_r | e_d).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    soft = (soft_map > 3.0) & valid & ~edges_any & ~photo
    soft_d = cv2.dilate(soft.astype(np.uint8), np.ones((15, 15), np.uint8))
    ns, _, sts, _ = cv2.connectedComponentsWithStats(soft_d, 8)
    flagged = [f["box"] for f in findings]
    small_soft = []
    for k in range(1, ns):
        x, y, w, h, a = (int(v) for v in sts[k])
        raw = int(soft[y:y + h, x:x + w].sum())
        if 30 <= raw < 100:
            small_soft.append([x, y, w, h, raw])
        if a < max(600, 0.00035 * W * H) or raw < 100:
            continue
        sl0 = (slice(y, y + h), slice(x, x + w))
        if raw < 1000 and float(de(lab_r[sl0][soft[sl0]].mean(axis=0), lab_d[sl0][soft[sl0]].mean(axis=0))) < 1.0:
            continue                                     # small and same tone on both sides: blur bleeding from an edge
        if any(_iou([x, y, w, h], b) > 0.5 for b in flagged):
            continue                                     # already reported by the tile analysis
        sl = (slice(y, y + h), slice(x, x + w))
        sm = soft[sl]
        findings.append(_f("soft_tone", "medium", [x, y, w, h],
                           {"mean_dE_blurred": round(float(soft_map[sl][sm].mean()), 1), "area_px": raw,
                            "ref_color": lab_to_hex(np.median(lab_r[sl][sm], axis=0)),
                            "dev_color": lab_to_hex(np.median(lab_d[sl][sm], axis=0))},
                           f"soft tone differs here (blurred ΔE {float(soft_map[sl][sm].mean()):.1f}): shadow, overlay, "
                           "opacity, gradient or a faint background/border colour",
                           "compare box-shadow, opacity, background gradient/tint and border colour of the element here"))
    # the same small soft change repeated on several items (corners of every card, every input border):
    # each one alone is at noise level, the repetition is not
    reps = []
    for b in small_soft:
        g = next((g for g in reps if 0.5 <= b[4] / g[0][4] <= 2.0 and 0.5 <= (b[2] * b[3]) / (g[0][2] * g[0][3]) <= 2.0), None)
        (g.append(b) if g else reps.append([b]))
    for g in reps:
        if len(g) < 4:
            continue
        x0, y0 = min(b[0] for b in g), min(b[1] for b in g)
        x1, y1 = max(b[0] + b[2] for b in g), max(b[1] + b[3] for b in g)
        findings.append(_f("soft_tone", "medium", [x0, y0, x1 - x0, y1 - y0], {"places": len(g), "boxes": [b[:4] for b in g][:20]},
                           f"the same small soft difference repeats at {len(g)} places (corners / radius, thin borders, "
                           "small shadows of repeated items)",
                           "compare border-radius, border colour and shadow of the repeated items"))
    # low-contrast micro differences (white card corner on a light background, thin borders): small blobs that
    # repeat with the same size at several places are a real, visible difference (e.g. border-radius changed)
    low = ((dmap > P["micro_de"]) & valid & ~text_mask & ~photo).astype(np.uint8)
    nl, labl, stl, _ = cv2.connectedComponentsWithStats(low, 8)
    blobs = [tuple(int(v) for v in stl[k]) for k in range(1, nl) if 6 <= stl[k, cv2.CC_STAT_AREA] <= 600]
    groups = []
    for bx, by, bw, bh, ba in blobs:
        g = next((g for g in groups if 0.5 <= ba / g["a"] <= 2.0 and 0.5 <= (bw / max(bh, 1)) / g["r"] <= 2.0), None)
        if g:
            g["items"].append([bx, by, bw, bh])
        else:
            groups.append({"a": ba, "r": bw / max(bh, 1), "items": [[bx, by, bw, bh]]})
    for g in groups:
        strict = P["suppress_text_pixels"]          # design export: demand a clearly repeated pattern
        need = 8 if strict else 6
        if len(g["items"]) >= need:
            ys = sorted({it[1] // 8 for it in g["items"]})
            xs = sorted({it[0] // 16 for it in g["items"]})
            if len(ys) < 2 or (strict and len(xs) < 3):
                continue        # all on one scanline / one column = an edge artefact, not repeated shapes
            micro.extend([it + [0, 0] for it in g["items"]])
    # many tiny shape differences of the same kind (card corners, small icons, bullets) = one visible difference
    if len(micro) >= 3:
        xs0 = min(m[0] for m in micro)
        ys0 = min(m[1] for m in micro)
        xs1 = max(m[0] + m[2] for m in micro)
        ys1 = max(m[1] + m[3] for m in micro)
        me_t, xe_t = sum(m[4] for m in micro), sum(m[5] for m in micro)
        findings.append(_f("repeated_small_shapes", "medium", [xs0, ys0, xs1 - xs0, ys1 - ys0],
                           {"places": len(micro), "missing_edges": me_t, "extra_edges": xe_t,
                            "boxes": [m[:4] for m in micro[:20]]},
                           f"small shape differences repeated at {len(micro)} places (corners / border-radius / small icons / bullets)",
                           "compare border-radius, small icons, bullets and borders of the repeated items"))
    # look-in-place veto: text and position findings come from PAIRING (lines, blocks, keypoints). Repeated
    # look-alike content (column headings, card titles) or JPEG noise can pair the wrong partners and report a
    # difference where the two images are the same. If, at that very place, REF (registered) and DEV show no
    # visible pixel difference (shift-tolerant ΔE) and no edge mismatch, the finding is a mispairing.
    paired = {"text_size", "text_width", "text_position", "text_missing", "text_extra", "text_color", "text_weight",
              "line_wrap", "block_moved", "region_moved", "indent", "grid_columns"}

    def same_here(b):
        x, y, w, h = (int(round(v)) for v in b)
        sl = (slice(max(0, y - 2), min(H, y + h + 2)), slice(max(0, x - 2), min(W, x + w + 2)))
        if sl[0].stop <= sl[0].start or sl[1].stop <= sl[1].start or not valid[sl].any():
            return False
        hot = ((dmap[sl] > P["px_de"]) & valid[sl]).sum()
        edges = int(miss_e[sl].sum() + extra_e[sl].sum())
        n = max(1, int(valid[sl].sum()))
        # measured: mispairings show <= 2.3% changed pixels and no edge mismatch; real text changes >= 5%
        return hot <= max(3, 0.03 * n) and edges <= 2
    vetoed = []
    for f in findings:
        if f["type"] in paired and f.get("coords") != "ref":
            boxes = f["metrics"].get("boxes") or [f["box"]]
            if all(same_here(b) for b in boxes):
                vetoed.append(f)
    findings = [f for f in findings if f not in vetoed]
    if vetoed:
        notes.append(f"{len(vetoed)} pairing finding(s) dropped: REF and DEV look the same at that place")
    # de-duplicate: a region fully explained by a text/spacing finding stays only once
    findings = consolidate(dedupe(findings), W, H)
    grids = [f for f in findings if f["type"] == "grid_columns" and f["severity"] != "low"]
    if grids:
        # A changed arrangement explains differences IN its rows (shapes, widths, wraps there) and POSITION
        # differences below it (everything under it moved). It explains nothing elsewhere: a clone usually has
        # many independent defects at once, and demoting them all would hide real ones (font of a heading
        # above the grid, a bold menu, a colour change...). So the demotion is spatial.
        bands = []
        for g in grids:
            m = g["metrics"]
            bs = [g["box"]] + list(m.get("dropped_blocks") or []) + list(m.get("joined_blocks") or []) + \
                 list(m.get("ref_position") or [])
            bands.append((min(b[1] for b in bs) - 8, max(b[1] + b[3] for b in bs) + 8))
        positional = {"block_unmatched", "block_missing", "text_missing", "text_extra", "text_position", "spacing",
                      "height", "horizontal_shift"}
        in_row = {"text_width", "repeated_small_shapes", "shape_or_content", "missing_detail", "extra_detail", "line_wrap"}

        def places(f):
            return f["metrics"].get("boxes") or [f["box"]]
        for f in findings:
            if f["severity"] == "low":
                continue
            if f["type"] == "background_pattern":
                hit = True
            elif f["type"] in positional:
                hit = all(any(b[1] + b[3] / 2 >= top for top, _ in bands) for b in places(f))
            elif f["type"] in in_row:
                hit = all(any(top <= b[1] + b[3] / 2 <= bot for top, bot in bands) for b in places(f))
            else:
                hit = False
            if hit:
                f["severity"] = "low"
                f["message"] += "  (probably a consequence of the layout change; re-check after fixing it)"
    # a slight scale (<=15%) of text is what letter-spacing / font-size / justify changes look like: when a
    # specific text finding already names it, that finding stays and the generic region is dropped
    textual = [f for f in findings if f["type"].startswith("text_") or f["type"] == "line_wrap"]
    weak = lambda f: f["type"] == "region_scaled" and abs(f["metrics"]["scale"] - 1) <= 0.15
    findings[:] = [f for f in findings if not (weak(f) and any(
        t["severity"] != "low" and (_inside(t["box"], f["box"], 8) or _inside(f["box"], t["box"], 8)) for t in textual))]
    # an indent finding names the cause of a horizontal move more precisely (list padding / margin)
    indents = [f for f in findings if f["type"] == "indent" and f["severity"] != "low"]
    findings[:] = [f for f in findings if not (f["type"] == "region_moved" and any(
        abs(f["metrics"]["dx"] - i["metrics"].get("indent_delta_px", 0)) <= 8 and
        (_inside(i["box"], f["box"], 8) or _inside(f["box"], i["box"], 8)) for i in indents))]
    # DEV box and REF box: lines paired by position inside moved content are paired with the wrong partner
    region_boxes = [b for f in findings if (f["type"] in ("region_moved", "image_blurry") or (f["type"] == "region_scaled" and not weak(f)))
                    for b in (f["box"], f["metrics"].get("ref_box"))]
    region_boxes = [b for b in region_boxes if b]
    if region_boxes:
        # text / shape differences inside content that was resized or moved are mostly its consequences
        inner = {"text_size", "text_width", "text_position", "text_missing", "text_extra", "line_wrap", "shape_or_content",
                 "missing_detail", "extra_detail", "image_differs", "text_weight", "text_color", "block_unmatched"}
        scaled_boxes = [f["box"] for f in findings if f["type"] == "region_scaled" and not weak(f)]
        for f in findings:
            if f["type"] in ("grid_columns", "block_moved") and f["severity"] != "low" and \
                    any(_inside(f["box"], b, 8) for b in scaled_boxes):
                f["severity"] = "low"
                f["message"] += "  (inside content shown at another size; re-check after fixing that)"
            if f["type"] in inner and f["severity"] != "low" and any(_inside(f["box"], b, 8) for b in region_boxes):
                f["severity"] = "low"
                f["message"] += "  (inside content that was resized, moved or blurred; re-check after fixing that)"
    summary = [f for f in findings if f["severity"] == "high"]
    summary.sort(key=lambda f: (-(f["box"][2] * f["box"][3]) if f["type"] in ("region_scaled", "region_moved", "grid_columns")
                                else 0, {t: i for i, t in enumerate(FIX_ORDER)}.get(f["type"], 99)))
    for i, f in enumerate(findings, 1):
        f["id"] = f"V{i:02d}"
        f.setdefault("coords", "dev")
        if dev_nodes and f["coords"] == "dev":
            f["dev_node"] = owner_node(dev_nodes, f["box"])
    sev_fail = [f for f in findings if f["severity"] in ("high", "medium")]
    metrics = {
        "aligned_ssim": round(float(smap[valid].mean()) if valid.any() else 0.0, 4),
        "visible_diff_ratio": round(float(((dmap > P["px_de"]) & valid).mean()), 5),
        "mean_dE": round(float(dmap[valid].mean()) if valid.any() else 0.0, 3),
        "bands": len(reg), "bands_unmatched": sum(1 for b in reg if not b["matched"] and not b["flat"]),
        "text_lines_ref": len(t_ref), "text_lines_dev": len(t_dev),
    }
    return {"status": "FAIL" if sev_fail else "PASS", "profile": profile_name, "tolerance_px": tol, "notes": notes,
            "summary": [f"{f['id']} {f['type']}: {f['message']}" for f in summary[:6]],
            "metrics": metrics, "bands": reg, "findings": findings,
            "_maps": {"dmap": dmap, "miss_e": miss_e, "extra_e": extra_e, "ref_al": ref_al, "ref": ref, "dev": dev}}


def map_ref_line(line, reg):
    x, y, w, h = line["box"]
    cy = y + h / 2
    best, bd = None, None
    for b in reg:
        lo, hi = b["y0"] + b["dy"], b["y1"] + b["dy"]
        dist = 0 if lo <= cy < hi else min(abs(cy - lo), abs(cy - hi))
        if bd is None or dist < bd or (dist == bd and b["matched"]):
            best, bd = b, dist
    dy, dx = (best["dy"], best["dx"]) if best else (0, 0)
    out = dict(line)
    out["box"] = [x - dx, y - dy, w, h]
    return out


def _iou(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    inter = ix * iy
    return inter / max(1, aw * ah + bw * bh - inter)


def dedupe(findings):
    out = []
    for f in sorted(findings, key=lambda f: ({"high": 0, "medium": 1, "low": 2}[f["severity"]], -f["box"][2] * f["box"][3])):
        dup = False
        for g in out:
            if g["type"] == f["type"] and _iou(g["box"], f["box"]) > 0.6:
                dup = True
                break
        if not dup:
            out.append(f)
    out.sort(key=lambda f: (f["box"][1], f["box"][0]))
    return out


FIX_ORDER = ["width_mismatch", "crop_contamination", "grid_columns", "region_moved", "region_scaled", "block_moved", "indent", "container_radius", "spacing", "height", "horizontal_shift", "block_missing",
             "block_unmatched", "background_tone", "background_pattern", "missing_detail", "extra_detail", "image_differs", "image_blurry",
             "line_wrap", "text_missing", "text_extra", "text_size", "text_weight", "text_align", "text_width",
             "text_color", "text_position", "color_fill", "soft_tone", "shape_or_content", "repeated_small_shapes"]


def _inside(box, outer, pad=4):
    cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
    return outer[0] - pad <= cx <= outer[0] + outer[2] + pad and outer[1] - pad <= cy <= outer[1] + outer[3] + pad


def consolidate(findings, W, H):
    """Make the report actionable: drop consequences, merge repeats, order by repair priority."""
    area = W * H
    out = []
    # 1. a full-image graphic difference is a background pattern / decoration difference, reported once
    big = [f for f in findings if f["type"] in ("missing_detail", "extra_detail", "repeated_small_shapes", "shape_or_content")
           and f["box"][2] * f["box"][3] > 0.4 * area]
    if big:
        m = sum(f["metrics"].get("missing_edges", 0) for f in big)
        x = sum(f["metrics"].get("extra_edges", 0) for f in big)
        who = "REF has" if m >= x else "DEV has"
        out.append(_f("background_pattern", "high", [0, 0, W, H], {"missing_edges": m, "extra_edges": x},
                      f"lines/shapes differ across most of the section ({who} more): background pattern or decoration, "
                      "or many card borders / shadows / radii at once",
                      "check the section background image/pattern first, then borders, shadows and radius of repeated items"))
    rest = [f for f in findings if f not in big]
    # 2. wrap / missing lines explain width, extra and position differences of the lines inside them
    wraps = [f for f in rest if f["type"] == "line_wrap"]
    consequence = {"text_width", "text_extra", "text_missing", "text_position"}
    rest = [f for f in rest if not (f["type"] in consequence and any(_inside(f["box"], w["box"]) for w in wraps))]
    # a vertical shift of a line below a spacing change is a consequence too
    spacings = [f for f in rest if f["type"] == "spacing"]
    rest = [f for f in rest if not (f["type"] == "text_position" and "dy" in f["metrics"]
                                    and any(abs(f["metrics"]["dy"]) == abs(s["metrics"].get("gap_delta_px", 0)) for s in spacings))]
    # 3. merge repeats: same type + same measured change at several places -> one finding with N places
    groups = {}
    for f in rest:
        key = [f["type"]]
        mt = f["metrics"]
        if f["type"] == "text_size":
            key.append(round(mt.get("scale", 1) * 10))
        elif f["type"] in ("text_color", "color_fill"):
            def q(h):     # quantised colour: near-identical measured colours belong to one style
                h = (h or "#000000").lstrip("#")
                return "".join(f"{int(h[i:i + 2], 16) // 24:x}" for i in (0, 2, 4))
            key.append(q(mt.get("ref") or mt.get("ref_color")))
            key.append(q(mt.get("dev") or mt.get("dev_color")))
        elif f["type"] in ("text_width", "text_missing", "text_extra", "missing_detail", "extra_detail"):
            pass                              # secondary symptoms: one finding per type listing all places
        elif f["type"] == "text_weight":
            key.append("REF" if mt.get("ref_coverage", 0) > mt.get("dev_coverage", 0) else "DEV")
        elif f["type"] == "text_align":
            key.append((mt.get("ref"), mt.get("dev")))
        else:
            key.append(len(groups))          # not merged
        groups.setdefault(tuple(map(str, key)), []).append(f)
    merged = []
    for g in groups.values():
        if len(g) == 1:
            merged.append(g[0])
            continue
        x0 = min(f["box"][0] for f in g)
        y0 = min(f["box"][1] for f in g)
        x1 = max(f["box"][0] + f["box"][2] for f in g)
        y1 = max(f["box"][1] + f["box"][3] for f in g)
        f0 = dict(g[0])
        f0["box"] = [x0, y0, x1 - x0, y1 - y0]
        f0["metrics"] = dict(f0["metrics"], places=len(g), boxes=[f["box"] for f in g][:20])
        f0["message"] = f"{g[0]['message']}  — at {len(g)} places"
        f0["severity"] = "high" if any(f["severity"] == "high" for f in g) else f0["severity"]
        merged.append(f0)
    out.extend(merged)
    rank = {t: i for i, t in enumerate(FIX_ORDER)}
    out.sort(key=lambda f: (rank.get(f["type"], 99), {"high": 0, "medium": 1, "low": 2}[f["severity"]], f["box"][1]))
    return out


def owner_node(nodes, box):
    cx, cy = box[0] + box[2] / 2, box[1] + box[3] / 2
    best = None
    for n in nodes:
        x, y, w, h = n["box"]
        if x <= cx <= x + w and y <= cy <= y + h:
            a = w * h
            if best is None or a < best[0]:
                best = (a, n)
    if not best:
        return None
    n = best[1]
    return {"i": n["i"], "selector": n.get("sel"), "tag": n.get("tag"), "text": (n.get("own") or "")[:50]}


# ----------------------------------------------------------------------------- output

COLORS = {"spacing": (255, 140, 0), "height": (255, 140, 0), "horizontal_shift": (255, 140, 0), "text_size": (0, 110, 255),
          "text_weight": (0, 110, 255), "text_color": (0, 110, 255), "text_width": (0, 110, 255), "text_position": (0, 110, 255),
          "line_wrap": (130, 0, 255), "text_align": (130, 0, 255), "text_missing": (220, 0, 220), "text_extra": (220, 0, 220),
          "missing_detail": (220, 0, 0), "extra_detail": (220, 0, 0), "color_fill": (0, 160, 0), "background_tone": (0, 160, 0),
          "shape_or_content": (220, 0, 0), "block_unmatched": (220, 0, 220), "block_missing": (220, 0, 220),
          "crop_contamination": (120, 120, 120), "width_mismatch": (120, 120, 120),
          "region_moved": (255, 0, 120), "region_scaled": (255, 0, 120)}


def render(result, dev, out_png):
    m = result["_maps"]
    ref_al = m["ref_al"].copy()
    dev = m.get("dev", dev)
    D = dev.copy()
    heat = (0.35 * dev).astype(np.uint8)
    heat[m["dmap"] > PROFILES[result["profile"]]["px_de"]] = [255, 60, 60]
    heat[m["miss_e"]] = [255, 0, 255]
    heat[m["extra_e"]] = [0, 200, 255]
    for f in result["findings"]:
        if f.get("coords") == "ref":
            continue
        c = COLORS.get(f["type"], (255, 0, 0))
        x, y, w, h = f["box"]
        for img in (ref_al, D, heat):
            cv2.rectangle(img, (x, y), (x + max(w, 2), y + max(h, 2)), c, 2)
            cv2.putText(img, f["id"], (x + 3, max(12, y + 13)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1, cv2.LINE_AA)
    gap = np.full((dev.shape[0], 10, 3), 255, np.uint8)
    Image.fromarray(np.hstack([ref_al, gap, D, gap, heat])).save(out_png)


def write_md(result, path, ref_name, dev_name):
    L = [f"# Image diff — {result['status']}  (profile {result['profile']}, tolerance ±{result['tolerance_px']}px)\n",
         f"REF `{ref_name}` · DEV `{dev_name}` · [annotated](image-diff.png): REF (aligned) | DEV | heat "
         "(red = colour, magenta = missing in DEV, cyan = extra in DEV)\n",
         "Metrics: " + ", ".join(f"{k} {v}" for k, v in result["metrics"].items()) + "\n"]
    for n in result["notes"]:
        L.append(f"- note: {n}")
    if result.get("summary"):
        L.append("\n## Main differences — fix these first (biggest visible change first)\n")
        L.extend(f"{k}. {s}" for k, s in enumerate(result["summary"], 1))
        L.append("\nLow-severity rows below that say 'consequence' usually disappear once these are fixed.")
    if result["findings"]:
        L.append("\n| id | type | sev | box (x,y,w,h) | what | fix hint | DEV element |\n|---|---|---|---|---|---|---|")
        for f in result["findings"]:
            node = f.get("dev_node") or {}
            L.append(f"| {f['id']} | {f['type']} | {f['severity']} | {f['box']}{' (REF)' if f.get('coords') == 'ref' else ''} | "
                     f"{f['message']} | {f['hint']} | {node.get('selector') or ''} |")
    Path(path).write_text("\n".join(L), encoding="utf-8")


def public(result):
    return {k: v for k, v in result.items() if k != "_maps"}


def main(argv=None):
    ap = argparse.ArgumentParser(description="Perceptual REF vs DEV screenshot comparison")
    ap.add_argument("--ref", required=True)
    ap.add_argument("--dev", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--profile", default="figma", choices=sorted(PROFILES))
    ap.add_argument("--tol", type=float, default=2.0)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    dev = load_rgb(a.dev)
    res = compare(load_rgb(a.ref), dev, a.profile, a.tol)
    render(res, dev, out / "image-diff.png")
    write_md(res, out / "image-diff.md", a.ref, a.dev)
    (out / "image-diff.json").write_text(json.dumps(public(res), indent=2, ensure_ascii=False), encoding="utf-8")
    summary = {"status": res["status"], "findings": len(res["findings"]), "main_differences": res.get("summary", []),
               "by_type": {}, "report": str(out / "image-diff.md")}
    for f in res["findings"]:
        summary["by_type"][f["type"]] = summary["by_type"].get(f["type"], 0) + 1
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
