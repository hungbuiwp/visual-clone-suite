#!/usr/bin/env node
import { chromium } from "playwright";
import fs from "fs";
import path from "path";

const argv = Object.fromEntries(process.argv.slice(2).reduce((a,v,i,arr)=>{
  if(v.startsWith("--")) a.push([v.slice(2),arr[i+1]]);
  return a;
},[]));

const url=argv.url, selector=argv.selector || "body", output=argv.output || "actual.png";
const width=Number(argv.width || 1440), height=Number(argv.height || 900);

if(!url) throw new Error("--url is required");

const browser=await chromium.launch({headless:true});
const context=await browser.newContext({
  viewport:{width,height},
  deviceScaleFactor:1,
  reducedMotion:"reduce"
});
const page=await context.newPage();

await page.goto(url,{waitUntil:"networkidle"});
await page.addStyleTag({content:`
*,*::before,*::after {
  animation-duration: 0s !important;
  animation-delay: 0s !important;
  transition: none !important;
  caret-color: transparent !important;
}
html { scroll-behavior: auto !important; }
`});

await page.evaluate(async()=>{
  if(document.fonts?.ready) await document.fonts.ready;
  const imgs=[...document.images];
  await Promise.all(imgs.map(img=>{
    if(img.complete) return img.decode?.().catch(()=>{}) ?? Promise.resolve();
    return new Promise(resolve=>{
      img.addEventListener("load",resolve,{once:true});
      img.addEventListener("error",resolve,{once:true});
    });
  }));
});
await page.mouse.move(0,0);

const locator=page.locator(selector).first();
await locator.waitFor({state:"visible"});
fs.mkdirSync(path.dirname(output),{recursive:true});
await locator.screenshot({
  path:output,
  animations:"disabled",
  caret:"hide",
  scale:"css",
  type:"png"
});

const box=await locator.boundingBox();
fs.writeFileSync(output.replace(/\.png$/i,".capture.json"),JSON.stringify({
  url,selector,viewport:{width,height},deviceScaleFactor:1,box
},null,2));

await browser.close();
console.log(output);
