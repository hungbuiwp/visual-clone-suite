#!/usr/bin/env node
import { chromium } from "playwright";
import fs from "fs";
import path from "path";

const arg=(n,d=null)=>{
  const i=process.argv.indexOf(`--${n}`);
  return i>=0 ? process.argv[i+1] : d;
};
const url=arg("url"), selector=arg("selector","body"), output=arg("output","aria.json");
if(!url) throw new Error("--url required");

const browser=await chromium.launch({headless:true});
const page=await browser.newPage({viewport:{width:Number(arg("width","1440")),height:Number(arg("height","900"))}});
await page.goto(url,{waitUntil:"networkidle"});
const loc=page.locator(selector).first();
await loc.waitFor({state:"visible"});

let data;
if(typeof loc.ariaSnapshotJSON === "function"){
  data=await loc.ariaSnapshotJSON({boxes:true,mode:"ai"});
}else{
  data={fallback:true, snapshot: await loc.ariaSnapshot()};
}
fs.mkdirSync(path.dirname(output),{recursive:true});
fs.writeFileSync(output,JSON.stringify(data,null,2));
await browser.close();
console.log(output);
