#!/usr/bin/env node
/**
 * Visual Clone Suite — CSS Evidence Engine V8.3
 * Independent implementation inspired by the workflow idea of CSS Used.
 * Requires Playwright.
 *
 * node extract_css_evidence_v83.mjs \
 *   --url https://a.com/page \
 *   --selector "#section" \
 *   --output ref.json \
 *   --width 1440 --height 900
 */
import fs from "fs";
import { chromium } from "playwright";

function parseArgs() {
  const out = {};
  const a = process.argv.slice(2);
  for (let i = 0; i < a.length; i++) {
    if (a[i].startsWith("--")) out[a[i].slice(2)] = a[i + 1];
  }
  return out;
}

const opt = parseArgs();
if (!opt.url || !opt.selector || !opt.output) {
  throw new Error("--url, --selector and --output are required");
}

const width = Number(opt.width || 1440);
const height = Number(opt.height || 900);
const browser = await chromium.launch({ headless: true });
const context = await browser.newContext({
  viewport: { width, height },
  deviceScaleFactor: 1,
  reducedMotion: "reduce"
});
const page = await context.newPage();
const cdp = await context.newCDPSession(page);

await cdp.send("DOM.enable");
await cdp.send("CSS.enable");
await page.goto(opt.url, { waitUntil: "networkidle" });

await page.addStyleTag({ content: `
*,*::before,*::after{
  animation-duration:0s!important;
  animation-delay:0s!important;
  transition:none!important;
  caret-color:transparent!important;
}
html{scroll-behavior:auto!important}
`});

const root = page.locator(opt.selector).first();
await root.waitFor({ state: "visible" });
await root.scrollIntoViewIfNeeded();

await page.evaluate(async () => {
  if (document.fonts?.ready) await document.fonts.ready;
  await Promise.all([...document.images].map(async img => {
    try {
      if (!img.complete) {
        await new Promise(resolve => {
          img.addEventListener("load", resolve, { once: true });
          img.addEventListener("error", resolve, { once: true });
        });
      }
      if (img.decode) await img.decode().catch(() => {});
    } catch {}
  }));
});

const groups = {
  layout: [
    "display","position","box-sizing","width","height","min-width","min-height",
    "max-width","max-height","margin-top","margin-right","margin-bottom","margin-left",
    "padding-top","padding-right","padding-bottom","padding-left","flex-direction",
    "flex-wrap","flex-grow","flex-shrink","flex-basis","grid-template-columns",
    "grid-template-rows","grid-auto-flow","column-gap","row-gap","gap",
    "align-items","align-content","align-self","justify-content","justify-items",
    "justify-self","order","overflow","overflow-x","overflow-y","aspect-ratio"
  ],
  typography: [
    "font-family","font-size","font-weight","font-style","line-height","letter-spacing",
    "text-align","text-transform","text-decoration-line","white-space","word-break"
  ],
  paint: [
    "color","background-color","background-image","background-size","background-position",
    "border-top-width","border-right-width","border-bottom-width","border-left-width",
    "border-top-style","border-right-style","border-bottom-style","border-left-style",
    "border-top-color","border-right-color","border-bottom-color","border-left-color",
    "border-top-left-radius","border-top-right-radius","border-bottom-right-radius",
    "border-bottom-left-radius","box-shadow","opacity","filter"
  ],
  media: ["object-fit","object-position"],
  micro: ["transform","content","vertical-align","z-index","visibility","pointer-events"]
};
const props = [...new Set(Object.values(groups).flat())];

const domEvidence = await root.evaluate((rootEl, props) => {
  const nodes = [rootEl, ...rootEl.querySelectorAll("*")];
  const clean = s => (s || "").replace(/\s+/g, " ").trim().slice(0, 180);

  const relativePath = el => {
    if (el === rootEl) return ":scope";
    const parts = [];
    let cur = el;
    while (cur && cur !== rootEl) {
      const parent = cur.parentElement;
      if (!parent) break;
      const same = [...parent.children].filter(x => x.tagName === cur.tagName);
      let part = cur.tagName.toLowerCase();
      if (cur.id) {
        part += "#" + CSS.escape(cur.id);
      } else {
        const cls = [...cur.classList].filter(Boolean).slice(0, 2);
        if (cls.length) part += "." + cls.map(CSS.escape).join(".");
        if (same.length > 1) part += `:nth-of-type(${same.indexOf(cur) + 1})`;
      }
      parts.unshift(part);
      cur = parent;
    }
    return ":scope > " + parts.join(" > ");
  };

  const style = (el, pseudo = null) => {
    const cs = getComputedStyle(el, pseudo);
    const o = {};
    for (const p of props) o[p] = cs.getPropertyValue(p);
    return o;
  };

  const pseudo = (el, name) => {
    const cs = getComputedStyle(el, name);
    const content = cs.getPropertyValue("content");
    const display = cs.getPropertyValue("display");
    const isMarker = name === "::marker" && getComputedStyle(el).display === "list-item";
    const meaningful = isMarker || !["none", "normal", '""', ""].includes(content);
    return meaningful ? { content, display, style: style(el, name) } : null;
  };

  const rb = rootEl.getBoundingClientRect();

  const result = nodes.map((el, index) => {
    const r = el.getBoundingClientRect();
    return {
      index,
      path: relativePath(el),
      tag: el.tagName.toLowerCase(),
      id: el.id || "",
      classes: [...el.classList].slice(0, 8),
      role: el.getAttribute("role") || "",
      ariaLabel: el.getAttribute("aria-label") || "",
      text: clean(el.childElementCount === 0 ? el.textContent : ""),
      alt: clean(el.getAttribute("alt") || ""),
      src: el instanceof HTMLImageElement ? (el.currentSrc || el.src || "") : "",
      bbox: {
        x:r.x, y:r.y, width:r.width, height:r.height,
        relX:rb.width ? (r.x-rb.x)/rb.width : 0,
        relY:rb.height ? (r.y-rb.y)/rb.height : 0,
        relW:rb.width ? r.width/rb.width : 0,
        relH:rb.height ? r.height/rb.height : 0
      },
      style: style(el),
      pseudo: {
        before: pseudo(el, "::before"),
        after: pseudo(el, "::after"),
        marker: pseudo(el, "::marker")
      }
    };
  });

  const inheritedVariables = [];
  const seen = new Set();
  let cur = rootEl;
  while (cur) {
    const cs = getComputedStyle(cur);
    const vars = {};
    for (const name of Array.from(cs)) {
      if (!name.startsWith("--") || seen.has(name)) continue;
      const value = cs.getPropertyValue(name).trim();
      if (!value) continue;
      vars[name] = value;
      seen.add(name);
    }
    if (Object.keys(vars).length) {
      inheritedVariables.push({
        tag: cur.tagName?.toLowerCase() || "",
        id: cur.id || "",
        classes: cur.classList ? [...cur.classList].slice(0, 8) : [],
        variables: vars
      });
    }
    cur = cur.parentElement;
  }

  return {
    rootBox: { x:rb.x, y:rb.y, width:rb.width, height:rb.height },
    nodes: result,
    inheritedVariables
  };
}, props);

// Author-rule provenance for the selected DOM subtree using Chrome DevTools Protocol.
const doc = await cdp.send("DOM.getDocument", { depth: -1, pierce: true });
const q = await cdp.send("DOM.querySelector", { nodeId: doc.root.nodeId, selector: opt.selector });
const ruleMap = new Map();

if (q.nodeId) {
  const described = await cdp.send("DOM.describeNode", {
    nodeId: q.nodeId, depth: -1, pierce: true
  });
  const ids = [];
  const walk = n => {
    if (n.nodeType === 1 && n.nodeId) ids.push(n.nodeId);
    for (const c of n.children || []) walk(c);
    for (const c of n.shadowRoots || []) walk(c);
  };
  walk(described.node);

  for (const nodeId of ids.slice(0, 1200)) {
    try {
      const m = await cdp.send("CSS.getMatchedStylesForNode", { nodeId });
      const rules = [
        ...(m.matchedCSSRules || []),
        ...((m.inherited || []).flatMap(x => x.matchedCSSRules || []))
      ];
      for (const item of rules) {
        const rule = item.rule;
        if (!rule?.selectorList?.text) continue;
        const declarations = (rule.style?.cssProperties || [])
          .filter(x => x.name && x.value && x.disabled !== true)
          .map(x => ({ name:x.name, value:x.value, important:!!x.important }));
        const media = (rule.media || []).map(x => x.text).filter(Boolean);
        const record = {
          selector: rule.selectorList.text,
          declarations,
          media,
          origin: rule.origin || "",
          styleSheetId: rule.styleSheetId || ""
        };
        const key = JSON.stringify(record);
        if (!ruleMap.has(key)) ruleMap.set(key, record);
      }
    } catch {}
  }
}

const screenshot = opt.output.replace(/\.json$/i, ".png");
await root.screenshot({
  path: screenshot,
  animations: "disabled",
  caret: "hide",
  scale: "css"
});

const output = {
  schema:"visual-clone-css-evidence-v83",
  capturedAt:new Date().toISOString(),
  url:opt.url,
  selector:opt.selector,
  viewport:{width,height,deviceScaleFactor:1},
  propertyGroups:groups,
  ...domEvidence,
  matchedAuthorRules:[...ruleMap.values()],
  screenshot
};

fs.writeFileSync(opt.output, JSON.stringify(output, null, 2));
console.log(JSON.stringify({
  output:opt.output,
  nodes:output.nodes.length,
  matchedAuthorRules:output.matchedAuthorRules.length,
  screenshot
}, null, 2));

await browser.close();
