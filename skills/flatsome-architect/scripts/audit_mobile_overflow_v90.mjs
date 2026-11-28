#!/usr/bin/env node
import { chromium } from "playwright";
import fs from "fs";

const arg = (name, fallback = null) => {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 ? process.argv[i + 1] : fallback;
};

const url = arg("url");
const width = Number(arg("width", "390"));
const height = Number(arg("height", "844"));
const out = arg("out", "mobile-overflow-v90.json");

if (!url) throw new Error("--url is required");

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({
  viewport: { width, height },
  deviceScaleFactor: 1
});

await page.goto(url, { waitUntil: "networkidle" });
await page.evaluate(async () => {
  if (document.fonts?.ready) await document.fonts.ready;
});

const result = await page.evaluate(({ width }) => {
  const doc = document.documentElement;
  const clientWidth = doc.clientWidth;
  const scrollWidth = doc.scrollWidth;
  const offenders = [];

  for (const el of document.querySelectorAll("body *")) {
    const r = el.getBoundingClientRect();
    if (r.width === 0 && r.height === 0) continue;
    const leftOverflow = Math.max(0, -r.left);
    const rightOverflow = Math.max(0, r.right - clientWidth);
    if (leftOverflow > 1 || rightOverflow > 1) {
      const cs = getComputedStyle(el);
      offenders.push({
        tag: el.tagName.toLowerCase(),
        id: el.id || "",
        classes: [...el.classList].slice(0, 6),
        rect: { left: r.left, right: r.right, width: r.width, height: r.height },
        overflowPx: Math.max(leftOverflow, rightOverflow),
        display: cs.display,
        position: cs.position,
        marginLeft: cs.marginLeft,
        marginRight: cs.marginRight,
        minWidth: cs.minWidth,
        maxWidth: cs.maxWidth,
        transform: cs.transform
      });
    }
  }

  offenders.sort((a, b) => b.overflowPx - a.overflowPx);
  return {
    viewportWidth: width,
    clientWidth,
    scrollWidth,
    overflowPx: Math.max(0, scrollWidth - clientWidth),
    status: scrollWidth <= clientWidth + 1 ? "PASS" : "FAIL",
    offenders: offenders.slice(0, 50)
  };
}, { width });

fs.writeFileSync(out, JSON.stringify(result, null, 2));
console.log(JSON.stringify(result, null, 2));
await browser.close();
process.exit(result.status === "PASS" ? 0 : 1);
