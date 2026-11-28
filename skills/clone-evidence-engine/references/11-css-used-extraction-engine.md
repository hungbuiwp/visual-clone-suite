# In-Browser CSS-Used Extraction Engine V10.1

> v11.9: the runnable implementation is `skills/visual-qa-autofix/scripts/css_used.py` (Python + Playwright,
> used by `section_parity.py` on every REF/DEV capture). It fixes the limits of the sketch below:
> - structural pseudo-classes such as `:nth-child` are kept;
> - cross-origin sheets are fetched and parsed;
> - `@layer`, `@container`, nesting, inherited ancestor rules, used vars, fonts and keyframes are handled;
> - the winning declaration is computed per element and property. The sketch below is kept for reference only.

## Overview

The **CSS-Used Extraction Engine** extracts matched CSS rules, resolved computed styles, and geometry directly from live browser sessions for both Reference (REF) and Development (DEV) sections.

External scrapers often fail on local environments (`.local`), skip pseudo-elements, miss `@media` blocks, or mangle scoped variables. The in-browser extraction engine runs directly in the page execution context (via Playwright or Chrome DevTools Protocol) against live rendered DOM nodes.

---

## 1. Extraction Algorithm

The in-browser walker executes the following procedure on the target section element:

```javascript
async function extractSectionCSSEvidence(element) {
  const matchedRules = [];
  const sheets = Array.from(document.styleSheets);

  function cleanSelector(sel) {
    // Strip pseudo-classes and pseudo-elements for element matching
    return sel.replace(/::?(?:before|after|hover|focus|active|visited|focus-visible|focus-within|checked|disabled)/g, '')
              .replace(/:nth-(?:child|of-type)\([^)]+\)/g, '')
              .trim();
  }

  function walkRules(rules, mediaCondition = null) {
    for (const rule of rules) {
      if (rule instanceof CSSStyleRule) {
        const selectors = rule.selectorText.split(',');
        let isMatch = false;
        for (const rawSel of selectors) {
          const sel = cleanSelector(rawSel);
          if (!sel) continue;
          try {
            if (element.matches(sel) || element.querySelector(sel)) {
              isMatch = true;
              break;
            }
          } catch (e) {
            // Ignore unsupported vendor-specific pseudo-selectors
          }
        }
        if (isMatch) {
          matchedRules.push(mediaCondition ? `@media ${mediaCondition} { ${rule.cssText} }` : rule.cssText);
        }
      } else if (rule instanceof CSSMediaRule) {
        try {
          walkRules(Array.from(rule.cssRules), rule.conditionText);
        } catch (e) {}
      } else if (rule instanceof CSSSupportsRule) {
        try {
          walkRules(Array.from(rule.cssRules), mediaCondition);
        } catch (e) {}
      }
    }
  }

  for (const sheet of sheets) {
    try {
      if (sheet.cssRules) {
        walkRules(Array.from(sheet.cssRules));
      }
    } catch (e) {
      // Cross-origin stylesheet access restriction handling
    }
  }

  return {
    html: element.outerHTML,
    usedCSS: matchedRules.join('\n'),
    geometry: element.getBoundingClientRect(),
    computed: window.getComputedStyle(element)
  };
}
```

---

## 2. Dynamic Settling Prerequisite

Dynamic web applications (such as WordPress sites with Flatsome) defer DOM elements and carousel initializations below the initial viewport fold using `IntersectionObserver`.

Before extracting HTML or CSS evidence:
1. **Scroll into view**: `element.scrollIntoView({ behavior: 'instant', block: 'center' });`
2. **Hydration pause**: Wait 500–1000ms for:
   - Slider libraries (e.g. Flickity `.flickity-enabled`) to initialize cells and inject arrows.
   - Lazy images (`data-src` / `loading="lazy"`) to swap into `src`.
   - Dynamic animations or sticky headers to settle.
3. **Verify DOM presence**: Ensure navigation buttons and cell counts exist in DOM before capturing.

---

## 3. Evidence File Structure

All extracted assets must be stored in deterministic section folders:

```text
section_evidence/
└── <section_id>/
    ├── ref.html           # Exact outerHTML of reference section
    ├── ref_used.css       # All matched CSS rules from REF
    ├── dev.html           # Exact outerHTML of development section
    ├── dev_used.css       # Matched CSS rules from DEV
    ├── computed_delta.json # Property-by-property comparison
    └── side_by_side.png   # Composite visual verification capture
```

---

## 4. Evidence Translation & Remediation Flow

Never copy the extracted `ref_used.css` wholesale into the target theme. Follow the hierarchy:

1. **Native Architecture (First Priority)**:
   - If difference is grid columns, row width, or alignment, adjust Flatsome `[row]`, `[col]`, or `[section]` attributes.
   - If difference is spacing, check container nesting and adjust Flatsome `[gap]` or `padding="0px"`.
2. **Data & Query Integrity**:
   - Ensure query counts match the visible grid dimensions (e.g., `products="16"`).
3. **Scoped CSS Translation (Residual Only)**:
   - Extract only high-confidence visual deltas (e.g., `#676767` font color, `17px` price size, `#9f1d25` link hover, `border-radius: 0`).
   - Scope every rule tightly to the section class or ID (e.g., `.dt-brand-grid .ux-logo-image { filter: grayscale(1); }`).
4. **Deterministic Gate Verification**:
   - Recapture DEV and execute visual QA against the immutable REF lock.


## 4. Real-Browser + CDP + `CSS-Used-ChromeExt` + `ai-site-cloner` Integration (v11.11)

In addition to the in-browser CSSOM walker, Visual Clone Suite v11.11 integrates four real-browser, AST, and structural parity capabilities under `skills/visual-qa-autofix/scripts/`:

1. **Real Google Chrome Default (`channel="chrome"`) & `real-browser-mcp` Bridge (`real_browser_bridge.py`)**:
   - Standard headless Playwright Chromium uses `SwiftShader` CPU rendering and `0px` overlay scrollbars (`clientWidth == innerWidth`).
   - `section_parity.py`, `page_parity.py`, and `css_used.py` now launch Real Google Chrome (`channel="chrome"`) by default (with hardware DirectWrite GPU font metrics and native `15px` Windows scrollbars), falling back to bundled Chromium only if Chrome is unavailable or `VCS_BROWSER=chromium` is set.
   - `section_parity.py` (`JS_A11Y_SNAPSHOT`) and `real_browser_bridge.py` (`extract_a11y_snapshot`) capture `ofershap/real-browser-mcp`'s compact Accessibility Tree Snapshot (`role`, `name`, `ref="e0..eN"`), and `vendor/real-browser-mcp/` connects to live authenticated Chrome sessions (`ws://localhost:7225`) or launches Chromium with `real-browser-mcp` and `CSS-Used-ChromeExt` unpacked extensions (`--with-extensions`).
2. **CDP `CSS.getMatchedStylesForNode` + Cascade Conflict Detector + `convUrlToAbs` (`css_used.py`)**:
   - `css_used.detect_cascade_conflicts(data)` automatically detects:
     - `important_clobbers_responsive`: fixed-px `!important` rules with higher specificity overriding fluid `clamp()`, `vw`, or `@media` rules at intermediate viewports (e.g., `1024px`).
     - `escaped_pseudo_content_leak`: `::before` / `::after` icon rules with literal double-escaped backslashes (`content: "\\e900"`).
     - `duplicate_important_collision`: competing `!important` rules with different values on the same node and property.
   - `convUrlToAbs` normalizes relative `url(...)` references in `@font-face` and CSS rules to absolute URLs against the stylesheet `href`, and `PSEUDO`/`STATE` strip WebKit/Blink internal pseudo-selectors (`::-webkit-scrollbar*`, `::-webkit-details-marker`, `:fullscreen`, `:in-range`, `:out-of-range`).
   - `css_used.extract_cdp_cascade(page, sel)` queries Blink's C++ CSS engine directly via Chrome DevTools Protocol (`--cdp`).
3. **Compiled `painty/CSS-Used-ChromeExt` Bundle (`vendor/css-used-ext/content.js`)**:
   - Run standalone via `python css_used.py --url <url> --selector <sel> --out used.css --cdp --bundle --real-chrome` or `python real_browser_bridge.py --url <url> --selector <sel>`.
4. **10-Band Horizontal Pixel Breakdown & Dynamic `transitionMs` Wait (`Mahanaicoach/ai-site-cloner` -> `section_parity.py`)**:
   - `ten_band_breakdown` slices each viewport comparison into 10 horizontal bands (`0-10%` .. `90-100%`) and reports `worst_band` in `parity-report.json` and `parity-report.md`.
   - `JS_TRANSITION_MS` measures `transitionDuration + transitionDelay` on interactive elements so hover/click captures wait for CSS transitions to settle.
