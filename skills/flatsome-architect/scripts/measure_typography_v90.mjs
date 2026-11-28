#!/usr/bin/env node
import { chromium } from "playwright";
import fs from "fs";

const arg = (name, fallback = null) => {
  const i = process.argv.indexOf(`--${name}`);
  return i >= 0 ? process.argv[i + 1] : fallback;
};

const url = arg("url");
const selector = arg("selector");
const width = Number(arg("width", "1440"));
const height = Number(arg("height", "900"));
const out = arg("out", "typography-v90.json");

if (!url || !selector) throw new Error("--url and --selector are required");

const browser = await chromium.launch({ headless: true });
const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 1 });
await page.goto(url, { waitUntil: "networkidle" });
await page.evaluate(async () => { if (document.fonts?.ready) await document.fonts.ready; });

const data = await page.locator(selector).first().evaluate(el => {
  const cs = getComputedStyle(el);
  const range = document.createRange();
  range.selectNodeContents(el);
  const rects = [...range.getClientRects()].map(r => ({
    x: r.x, y: r.y, width: r.width, height: r.height
  }));
  const uniqueLines = [];
  for (const r of rects) {
    if (!uniqueLines.some(y => Math.abs(y - r.y) < 1)) uniqueLines.push(r.y);
  }
  return {
    text: el.textContent.replace(/\s+/g, " ").trim(),
    fontFamily: cs.fontFamily,
    fontSize: cs.fontSize,
    fontWeight: cs.fontWeight,
    fontStyle: cs.fontStyle,
    lineHeight: cs.lineHeight,
    letterSpacing: cs.letterSpacing,
    textAlign: cs.textAlign,
    lineCount: uniqueLines.length,
    rangeRects: rects
  };
});

fs.writeFileSync(out, JSON.stringify(data, null, 2));
console.log(JSON.stringify(data, null, 2));
await browser.close();
