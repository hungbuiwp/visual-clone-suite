#!/usr/bin/env python3
import argparse, json, re
from pathlib import Path
from difflib import SequenceMatcher

LAYOUT = {
 "display","position","box-sizing","width","height","min-width","min-height",
 "max-width","max-height","margin-top","margin-right","margin-bottom","margin-left",
 "padding-top","padding-right","padding-bottom","padding-left","flex-direction",
 "flex-wrap","flex-grow","flex-shrink","flex-basis","grid-template-columns",
 "grid-template-rows","grid-auto-flow","column-gap","row-gap","gap","align-items",
 "align-content","align-self","justify-content","justify-items","justify-self","order",
 "overflow","overflow-x","overflow-y","aspect-ratio"
}
CSS_OK = {
 "color","background-color","background-size","background-position",
 "border-top-width","border-right-width","border-bottom-width","border-left-width",
 "border-top-style","border-right-style","border-bottom-style","border-left-style",
 "border-top-color","border-right-color","border-bottom-color","border-left-color",
 "border-top-left-radius","border-top-right-radius","border-bottom-right-radius",
 "border-bottom-left-radius","box-shadow","opacity","filter","font-family","font-size",
 "font-weight","font-style","line-height","letter-spacing","text-align","text-transform",
 "text-decoration-line","white-space","word-break","object-fit","object-position",
 "transform","vertical-align","z-index","visibility"
}

def norm(s):
    return re.sub(r"\s+"," ",(s or "").strip().lower())

def close(a,b):
    return max(0.0,1.0-abs(float(a)-float(b)))

def node_score(a,b):
    s=0.0
    if a.get("tag")==b.get("tag"): s+=1.2
    if a.get("role") and a.get("role")==b.get("role"): s+=2.5
    at,bt=norm(a.get("text")),norm(b.get("text"))
    if at and bt:
        ratio=SequenceMatcher(None,at,bt).ratio()
        s+=4.5*ratio
        if at==bt: s+=2.5
    if norm(a.get("ariaLabel")) and norm(a.get("ariaLabel"))==norm(b.get("ariaLabel")): s+=3
    if norm(a.get("alt")) and norm(a.get("alt"))==norm(b.get("alt")): s+=3
    ar,br=a.get("bbox",{}),b.get("bbox",{})
    for k,w in [("relX",1.2),("relY",1.2),("relW",0.8),("relH",0.8)]:
        s+=w*close(ar.get(k,0),br.get(k,0))
    return s

def auto_map(ref,dev):
    pairs=[]; used=set()
    if ref and dev:
        pairs.append((0,0,99.0)); used.add(0)
    for ri,a in enumerate(ref[1:],1):
        cand=[(node_score(a,b),di) for di,b in enumerate(dev) if di not in used]
        if not cand: continue
        sc,di=max(cand)
        if sc>=5.2:
            pairs.append((ri,di,sc)); used.add(di)
    return pairs

def selector_for(node,scope):
    if node.get("id"): return f"{scope} #{node['id']}"
    cls=[c for c in node.get("classes",[]) if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_-]*",c)]
    if cls: return f"{scope} {node.get('tag','*')}."+ ".".join(cls[:2])
    path=(node.get("path") or ":scope").replace(":scope","").strip()
    return f"{scope} {path}".strip()

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--reference",required=True)
    ap.add_argument("--actual",required=True)
    ap.add_argument("--out-dir",required=True)
    ap.add_argument("--scope",default=".visual-clone-target")
    ap.add_argument("--mapping")
    a=ap.parse_args()

    ref=json.loads(Path(a.reference).read_text(encoding="utf-8"))
    dev=json.loads(Path(a.actual).read_text(encoding="utf-8"))
    rn,dn=ref["nodes"],dev["nodes"]

    if a.mapping:
        m=json.loads(Path(a.mapping).read_text(encoding="utf-8"))
        pairs=[(x["refIndex"],x["devIndex"],100.0) for x in m["pairs"]]
    else:
        pairs=auto_map(rn,dn)

    out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=True)
    matches=[]; structure=[]; css=[]

    for ri,di,sc in pairs:
        r,d=rn[ri],dn[di]
        deltas=[]; decl=[]
        for p in sorted(set(r.get("style",{})) | set(d.get("style",{}))):
            rv=r.get("style",{}).get(p,""); dv=d.get("style",{}).get(p,"")
            if rv==dv: continue
            kind="STRUCTURE_FIRST" if p in LAYOUT else ("CSS_OK" if p in CSS_OK else "REVIEW")
            row={"property":p,"reference":rv,"actual":dv,"class":kind}
            deltas.append(row)
            if kind=="STRUCTURE_FIRST":
                structure.append({"refIndex":ri,"devIndex":di,**row})
            elif kind=="CSS_OK" and sc>=8.0 and rv and rv not in {"auto","normal","none"}:
                decl.append((p,rv))
        if decl:
            sel=selector_for(d,a.scope)
            css.append("\n".join([sel+" {"]+[f"  {p}: {v};" for p,v in decl]+["}"]))
        matches.append({
            "refIndex":ri,"devIndex":di,"score":round(sc,3),
            "refPath":r.get("path"),"devPath":d.get("path"),
            "refText":r.get("text"),"devText":d.get("text"),
            "deltas":deltas
        })

    report={
      "schema":"visual-clone-css-evidence-diff-v83",
      "mapped":len(matches),
      "referenceNodes":len(rn),
      "actualNodes":len(dn),
      "structuralDeltaCount":len(structure),
      "rule":"Resolve STRUCTURE_FIRST before applying cosmetic candidate CSS.",
      "matches":matches,
      "structuralDeltas":structure,
      "candidateCssRules":len(css)
    }
    (out/"css-evidence-diff.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    (out/"candidate-patch.css").write_text(
      "/* V8.3 candidate only — recapture + full QA required. */\n\n"+"\n\n".join(css)+"\n",
      encoding="utf-8"
    )
    print(json.dumps({
      "mapped":len(matches),
      "structuralDeltas":len(structure),
      "candidateCssRules":len(css)
    },indent=2))

if __name__=="__main__":
    main()
