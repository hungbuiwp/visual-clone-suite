#!/usr/bin/env python3
"""
real_browser_bridge.py — Real Google Chrome + real-browser-mcp + CSS-Used-ChromeExt Bridge
==========================================================================================

Integrates three real-browser capabilities into Visual Clone Suite:
  1. Real Google Chrome (`channel="chrome"`, GPU DirectWrite rasterizer, native Windows 15px
     scrollbars) vs. headless Playwright Chromium (`SwiftShader` CPU, 0px overlay scrollbars).
  2. `ofershap/real-browser-mcp` WebSocket bridge (`ws://localhost:7225`) + MV3 extension
     (`vendor/real-browser-mcp/`) for inspecting and capturing live authenticated Chrome tabs
     (Cloudflare challenge bypass, WP-Admin / SSO sessions, live interactive state).
  3. `painty/CSS-Used-ChromeExt` bundle (`vendor/css-used-ext/content.js`) + Chrome DevTools
     Protocol (`CSS.getMatchedStylesForNode`, `CSS.getComputedStyleForNode`) for PostCSS AST
     rule extraction and `!important` / specificity conflict detection.

CLI Usage:
    python real_browser_bridge.py --url https://example.com/ --selector "main" --out report.json
    python real_browser_bridge.py --url https://example.com/ --selector "main" --with-extensions --out report.json
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
VENDOR = HERE / "vendor"
CSS_USED_BUNDLE = VENDOR / "css-used-ext" / "content.js"
CSS_USED_EXT_DIR = VENDOR / "css-used-ext"
RBMCP_EXT_DIR = VENDOR / "real-browser-mcp" / "extension"
RBMCP_BRIDGE_JS = VENDOR / "real-browser-mcp" / "dist" / "bridge.js"


def measure_rendering_environment(page) -> dict:
    """Measure real browser hardware rendering, scrollbar geometry, and font status."""
    return page.evaluate(
        """() => {
        const canvas = document.createElement('canvas');
        const gl = canvas.getContext('webgl') || canvas.getContext('experimental-webgl');
        let renderer = 'unknown', vendor = 'unknown';
        if (gl) {
            const dbg = gl.getExtension('WEBGL_debug_renderer_info');
            if (dbg) {
                renderer = gl.getParameter(dbg.UNMASKED_RENDERER_WEBGL);
                vendor = gl.getParameter(dbg.UNMASKED_VENDOR_WEBGL);
            }
        }
        return {
            userAgent: navigator.userAgent,
            webdriver: navigator.webdriver,
            innerWidth: window.innerWidth,
            clientWidth: document.documentElement.clientWidth,
            scrollbarWidthPx: window.innerWidth - document.documentElement.clientWidth,
            devicePixelRatio: window.devicePixelRatio,
            webglVendor: vendor,
            webglRenderer: renderer,
            fontsLoaded: document.fonts ? document.fonts.size : 0
        };
    }"""
    )


def run_css_used_bundle(page, selector: str = "body") -> dict:
    """Inject the compiled painty/CSS-Used-ChromeExt bundle (`window.getCssUsed`) and return AST rules."""
    if not CSS_USED_BUNDLE.exists():
        return {"error": f"CSS-Used bundle not found at {CSS_USED_BUNDLE}"}
    bundle_code = CSS_USED_BUNDLE.read_text(encoding="utf-8")
    page.add_script_tag(content=bundle_code)
    return page.evaluate(
        """async (sel) => {
        const target = document.querySelector(sel) || document.body;
        if (typeof window.getCssUsed !== 'function') {
            return { error: 'window.getCssUsed not available after bundle injection' };
        }
        const res = await window.getCssUsed(target);
        return {
            selector: sel,
            nodeCount: target.querySelectorAll('*').length + 1,
            totalPageRules: res.totalPageRules,
            matchedRuleBlocks: res.matchedRuleBlocks,
            fontFacesTotal: res.fontFacesTotal,
            keyframesTotal: res.keyframesTotal,
            cssLengthBytes: (res.css || '').length,
            cssPreview: (res.css || '').slice(0, 2000),
            css: res.css || ''
        };
    }""",
        selector,
    )


def launch_with_extensions(pw, headless: bool = False, viewport=(1440, 900)):
    """
    Launch a persistent browser context with both `real-browser-mcp` and `CSS-Used-ChromeExt`
    unpacked extensions loaded (`--load-extension`).
    Note: Chrome 137+ disables `--load-extension` on branded `channel='chrome'`, so bundled
    Playwright Chromium (`headless=False`) is used when unpacked extensions are requested.
    """
    ext_paths = [str(p) for p in (RBMCP_EXT_DIR, CSS_USED_EXT_DIR) if p.exists()]
    user_data = tempfile.mkdtemp(prefix="vcs-ext-profile-")
    args = ["--font-render-hinting=none"]
    if ext_paths:
        joined = ",".join(ext_paths)
        args.extend([f"--disable-extensions-except={joined}", f"--load-extension={joined}"])
    ctx = pw.chromium.launch_persistent_context(
        user_data,
        headless=headless,
        viewport={"width": viewport[0], "height": viewport[1]},
        args=args,
        ignore_https_errors=True,
    )
    return ctx, user_data


def extract_a11y_snapshot(page, selector: str = "body") -> dict:
    """Run real-browser-mcp's compact Accessibility Tree Snapshot (handleSnapshot) on `selector`."""
    sys.path.insert(0, str(HERE))
    import section_parity as sp
    return page.evaluate(sp.JS_A11Y_SNAPSHOT, {"sel": selector})


def audit_url(url: str, selector: str = "body", width: int = 1440, height: int = 900, with_extensions: bool = False) -> dict:
    """Run a combined Real-Chrome + real-browser-mcp A11y Snapshot + CDP Cascade + CSS-Used-ChromeExt audit."""
    sys.path.insert(0, str(HERE))
    import css_used
    import section_parity as sp
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        if with_extensions:
            ctx, user_data = launch_with_extensions(pw, headless=False, viewport=(width, height))
            browser = None
            channel = "chromium-extensions"
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
        else:
            browser, channel = sp.launch_browser(pw, prefer_real_chrome=True)
            ctx = browser.new_context(viewport={"width": width, "height": height}, ignore_https_errors=True)
            page = ctx.new_page()
            user_data = None

        try:
            page.goto(url, wait_until="domcontentloaded", timeout=90000)
            try:
                page.evaluate("() => document.fonts && document.fonts.ready")
            except Exception:
                pass
            page.wait_for_timeout(500)
            env = measure_rendering_environment(page)
            a11y = extract_a11y_snapshot(page, selector)
            cu = css_used.extract(page, selector, include_cdp=True)
            ext_bundle = run_css_used_bundle(page, selector)
            return {
                "status": "OK",
                "channel": channel,
                "url": url,
                "selector": selector,
                "viewport": [width, height],
                "environment": env,
                "a11y_snapshot": {
                    "count": a11y.get("count", 0),
                    "sample_nodes": (a11y.get("nodes") or [])[:25],
                },
                "css_used_summary": {
                    "rules": len(cu.get("rules", [])),
                    "sheets": len(cu.get("sheets", [])),
                    "vars": len(cu.get("vars", {})),
                    "cascade_conflicts": cu.get("cascade_conflicts", []),
                    "cdp_cascade_sampled": len(cu.get("cdp_cascade", [])),
                },
                "css_used_ext_bundle": {
                    k: v for k, v in ext_bundle.items() if k != "css"
                },
            }
        finally:
            ctx.close()
            if browser:
                browser.close()
            if user_data:
                import shutil
                shutil.rmtree(user_data, ignore_errors=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Real Browser + real-browser-mcp + CSS-Used-ChromeExt Audit Bridge")
    ap.add_argument("--url", required=True)
    ap.add_argument("--selector", default="body")
    ap.add_argument("--width", type=int, default=1440)
    ap.add_argument("--height", type=int, default=900)
    ap.add_argument("--with-extensions", action="store_true", help="Launch headed Chromium with real-browser-mcp + CSS-Used extensions")
    ap.add_argument("--out", help="Output JSON report path")
    a = ap.parse_args(argv)

    res = audit_url(a.url, a.selector, a.width, a.height, a.with_extensions)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
