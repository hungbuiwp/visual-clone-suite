#!/usr/bin/env node
import { chromium } from "playwright";
import fs from "fs";
import path from "path";

function arg(name, fallback=null){ const i=process.argv.indexOf(`--${name}`); return i>=0?process.argv[i+1]:fallback; }
const url=arg("url"), output=arg("output"), selector=arg("selector");
const width=Number(arg("width","1440")), height=Number(arg("height","900")), dpr=Number(arg("dpr","1"));
const fullPage=arg("full-page","false")==="true";
if(!url||!output){ console.error("Usage: node capture.mjs --url <url> --output <png> [--selector .section --width 1440 --height 900]"); process.exit(2); }
fs.mkdirSync(path.dirname(output),{recursive:true});
const browser=await chromium.launch({headless:true});
const context=await browser.newContext({viewport:{width,height},deviceScaleFactor:dpr,reducedMotion:"reduce"});
const page=await context.newPage();
await page.goto(url,{waitUntil:"networkidle"});
await page.addStyleTag({content:`*,*::before,*::after{animation:none!important;transition:none!important;caret-color:transparent!important;scroll-behavior:auto!important}`});
await page.evaluate(async()=>{
  if(document.fonts?.ready) await document.fonts.ready;
  await Promise.all([...document.images].map(img=>img.complete?Promise.resolve():new Promise(resolve=>{img.addEventListener("load",resolve,{once:true});img.addEventListener("error",resolve,{once:true});setTimeout(resolve,5000)})));
});
await page.waitForTimeout(200);
if(selector){ const loc=page.locator(selector).first(); await loc.waitFor({state:"visible"}); await loc.screenshot({path:output,animations:"disabled"}); }
else await page.screenshot({path:output,fullPage,animations:"disabled"});
console.log(JSON.stringify({status:"ok",url,output,viewport:{width,height,dpr},selector,fullPage},null,2));
await browser.close();
