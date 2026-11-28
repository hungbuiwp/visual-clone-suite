#!/usr/bin/env node
import { chromium } from "playwright";
import fs from "fs";

const arg=(n,d=null)=>{const i=process.argv.indexOf(`--${n}`);return i>=0?process.argv[i+1]:d;};
const url=arg("url"), selector=arg("selector","body"), out=arg("out","breakpoints-v10.json");
const widths=(arg("widths","1440,1280,1024,900,850,768,600,550,430,390,375"))
  .split(",").map(Number).filter(Boolean);
const height=Number(arg("height","900"));
if(!url) throw new Error("--url required");

const browser=await chromium.launch({headless:true});
const rows=[];

for(const width of widths){
  const page=await browser.newPage({viewport:{width,height},deviceScaleFactor:1});
  await page.goto(url,{waitUntil:"networkidle"});
  await page.addStyleTag({content:"*,*::before,*::after{animation:none!important;transition:none!important}html{scroll-behavior:auto!important}"});
  const loc=page.locator(selector).first();
  await loc.waitFor({state:"visible"});
  await page.evaluate(async()=>{if(document.fonts?.ready) await document.fonts.ready;});
  const sig=await loc.evaluate(root=>{
    const rb=root.getBoundingClientRect();
    const children=[...root.children].map((el,index)=>{
      const r=el.getBoundingClientRect(),cs=getComputedStyle(el);
      return {
        index,tag:el.tagName.toLowerCase(),id:el.id||"",
        classes:[...el.classList].slice(0,4),
        display:cs.display,visibility:cs.visibility,
        x:Math.round((r.x-rb.x)*10)/10,y:Math.round((r.y-rb.y)*10)/10,
        width:Math.round(r.width*10)/10,height:Math.round(r.height*10)/10
      };
    }).filter(x=>x.display!=="none" && x.visibility!=="hidden");
    return {
      root:{width:rb.width,height:rb.height},
      children,
      scrollWidth:document.documentElement.scrollWidth,
      clientWidth:document.documentElement.clientWidth
    };
  });
  rows.push({width,...sig});
  await page.close();
}

const transitions=[];
for(let i=1;i<rows.length;i++){
  const a=rows[i-1],b=rows[i];
  const shape=x=>x.children.map(c=>[c.tag,c.display,Math.round(c.x/4),Math.round(c.y/4),Math.round(c.width/4)]).join("|");
  if(shape(a)!==shape(b)) transitions.push({from:a.width,to:b.width});
}

const result={url,selector,widths,rows,transitions};
fs.writeFileSync(out,JSON.stringify(result,null,2));
console.log(JSON.stringify({widths,transitionCount:transitions.length,transitions},null,2));
await browser.close();
