#!/usr/bin/env node
import { chromium } from "playwright";
import fs from "fs";
import crypto from "crypto";

const arg=(n,d=null)=>{const i=process.argv.indexOf(`--${n}`);return i>=0?process.argv[i+1]:d;};
const url=arg("url"), selector=arg("selector"), out=arg("out");
const width=Number(arg("width","1440")), height=Number(arg("height","900"));
const stateFile=arg("state");
if(!url||!selector||!out) throw new Error("--url --selector --out required");

const browser=await chromium.launch({headless:true});
const context=await browser.newContext({viewport:{width,height},deviceScaleFactor:1,reducedMotion:"reduce"});
const page=await context.newPage();
const cdp=await context.newCDPSession(page);
await cdp.send("DOM.enable"); await cdp.send("CSS.enable");

await page.goto(url,{waitUntil:"networkidle"});
await page.addStyleTag({content:`
*,*::before,*::after{animation-duration:0s!important;animation-delay:0s!important;transition:none!important;caret-color:transparent!important}
html{scroll-behavior:auto!important}`});

if(stateFile){
  const state=JSON.parse(fs.readFileSync(stateFile,"utf8"));
  for(const act of state.actions||[]){
    const loc=act.selector ? page.locator(act.selector).first() : null;
    if(act.type==="click") await loc.click();
    else if(act.type==="hover") await loc.hover();
    else if(act.type==="focus") await loc.focus();
    else if(act.type==="scrollIntoView") await loc.scrollIntoViewIfNeeded();
    else if(act.type==="wait") await page.waitForTimeout(Number(act.ms||0));
  }
}

await page.evaluate(async()=>{
  if(document.fonts?.ready) await document.fonts.ready;
  await Promise.all([...document.images].map(async img=>{
    try{ if(!img.complete) await new Promise(r=>{img.addEventListener("load",r,{once:true});img.addEventListener("error",r,{once:true});}); if(img.decode) await img.decode().catch(()=>{});}catch{}
  }));
});

const root=page.locator(selector).first();
await root.waitFor({state:"visible"});
await root.scrollIntoViewIfNeeded();

const screenshot=out.replace(/\.json$/i,".png");
await root.screenshot({path:screenshot,animations:"disabled",caret:"hide",scale:"css"});

const core=await root.evaluate(root=>{
  const rb=root.getBoundingClientRect();
  const clean=s=>(s||"").replace(/\s+/g," ").trim();
  const nodes=[root,...root.querySelectorAll("*")];

  const semantics={
    headings:[...root.querySelectorAll("h1,h2,h3,h4,h5,h6")].map(x=>({level:Number(x.tagName.slice(1)),text:clean(x.textContent)})),
    controls:[...root.querySelectorAll("a,button,input,select,textarea,[role=button],[role=tab],[role=checkbox],[role=switch]")].map(x=>({
      tag:x.tagName.toLowerCase(),role:x.getAttribute("role")||"",name:clean(x.getAttribute("aria-label")||x.textContent||x.getAttribute("placeholder")||""),
      href:x instanceof HTMLAnchorElement?x.href:"",type:x.getAttribute("type")||"",
      expanded:x.getAttribute("aria-expanded"),selected:x.getAttribute("aria-selected"),checked:x.getAttribute("aria-checked")
    })),
    lists:[...root.querySelectorAll("ul,ol")].map(x=>({tag:x.tagName.toLowerCase(),count:x.children.length,items:[...x.children].map(li=>clean(li.textContent)).slice(0,50)})),
    textInventory:[...root.querySelectorAll("h1,h2,h3,h4,h5,h6,p,li,a,button")].map(x=>clean(x.textContent)).filter(Boolean).slice(0,300)
  };

  const typography=[...root.querySelectorAll("h1,h2,h3,h4,h5,h6,p,li,a,button")].map((el,index)=>{
    const cs=getComputedStyle(el),r=el.getBoundingClientRect(),range=document.createRange();
    range.selectNodeContents(el);
    const rects=[...range.getClientRects()];
    const ys=[];
    for(const q of rects) if(!ys.some(y=>Math.abs(y-q.y)<1)) ys.push(q.y);
    return {index,tag:el.tagName.toLowerCase(),text:clean(el.textContent).slice(0,180),
      fontFamily:cs.fontFamily,fontSize:cs.fontSize,fontWeight:cs.fontWeight,fontStyle:cs.fontStyle,
      lineHeight:cs.lineHeight,letterSpacing:cs.letterSpacing,color:cs.color,lineCount:ys.length,
      box:{x:r.x,y:r.y,width:r.width,height:r.height}};
  }).slice(0,300);

  const assets=[...root.querySelectorAll("img")].map((img,index)=>{
    const r=img.getBoundingClientRect(),cs=getComputedStyle(img);
    return {index,semanticKey:img.getAttribute("alt")||`img-${index+1}`,src:img.currentSrc||img.src||"",
      alt:img.alt||"",naturalWidth:img.naturalWidth,naturalHeight:img.naturalHeight,
      box:{x:r.x,y:r.y,width:r.width,height:r.height},objectFit:cs.objectFit,objectPosition:cs.objectPosition};
  });

  const topology={
    directChildren:[...root.children].map((el,index)=>{
      const r=el.getBoundingClientRect(),cs=getComputedStyle(el);
      return {index,tag:el.tagName.toLowerCase(),display:cs.display,x:r.x-rb.x,y:r.y-rb.y,width:r.width,height:r.height};
    })
  };

  return {
    root:{x:rb.x,y:rb.y,width:rb.width,height:rb.height},
    domains:{semantics,typography:{items:typography},assets:{items:assets},topology}
  };
});

// ARIA snapshot, using JSON API when available, fallback to YAML string.
let aria;
if(typeof root.ariaSnapshotJSON === "function") aria=await root.ariaSnapshotJSON({boxes:true,mode:"ai"});
else aria={yaml:await root.ariaSnapshot()};

// Platform fonts for root + critical text elements via temporary IDs, after screenshot.
const fontEvidence=[];
const targets=await root.locator("h1,h2,h3,h4,h5,h6,p,li,a,button").all();
for(let i=0;i<Math.min(targets.length,120);i++){
  const token=`vcs-font-${i}-${Date.now()}`;
  await targets[i].setAttribute("data-vcs-font-id",token);
  try{
    const doc=await cdp.send("DOM.getDocument",{depth:-1,pierce:true});
    const q=await cdp.send("DOM.querySelector",{nodeId:doc.root.nodeId,selector:`[data-vcs-font-id="${token}"]`});
    if(q.nodeId){
      const f=await cdp.send("CSS.getPlatformFontsForNode",{nodeId:q.nodeId});
      const text=(await targets[i].textContent()||"").replace(/\s+/g," ").trim().slice(0,180);
      fontEvidence.push({index:i,text,fonts:f.fonts||[]});
    }
  }catch{}
  await targets[i].evaluate(el=>el.removeAttribute("data-vcs-font-id"));
}

const env=await page.evaluate(()=>({
  userAgent:navigator.userAgent,
  devicePixelRatio:window.devicePixelRatio,
  language:navigator.language,
  colorScheme:matchMedia("(prefers-color-scheme: dark)").matches?"dark":"light"
}));

const id=crypto.createHash("sha256").update(`${url}|${selector}|${width}|${height}`).digest("hex").slice(0,16);

const contract={
  schemaVersion:"10.0",id,
  source:{type:"live",locator:`${url} :: ${selector}`,capturedAt:new Date().toISOString(),provenance:["browser-render","dom","computed-style","aria","cdp-platform-fonts"]},
  viewport:{width,height,deviceScaleFactor:1},
  environment:env,
  state:stateFile?JSON.parse(fs.readFileSync(stateFile,"utf8")):{name:"default",actions:[]},
  root:core.root,
  domains:{...core.domains,interaction:{aria},responsive:{},cssEvidence:{}},
  evidence:[{type:"screenshot",path:screenshot},{type:"platformFonts",items:fontEvidence}],
  confidence:{source:"high",geometry:"high",semantics:"high",fonts:fontEvidence.length?"high":"medium"},
  unknowns:[]
};

fs.writeFileSync(out,JSON.stringify(contract,null,2));
console.log(JSON.stringify({status:"PASS",contract:out,id,fontNodes:fontEvidence.length,screenshot},null,2));
await browser.close();
