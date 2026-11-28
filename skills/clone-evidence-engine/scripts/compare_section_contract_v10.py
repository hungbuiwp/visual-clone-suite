#!/usr/bin/env python3
import argparse,json,math
from pathlib import Path

def close(a,b,tol):
    return abs(float(a)-float(b)) <= tol

ap=argparse.ArgumentParser()
ap.add_argument("--reference",required=True)
ap.add_argument("--actual",required=True)
ap.add_argument("--out",required=True)
ap.add_argument("--geometry-tol",type=float,default=1.0)
a=ap.parse_args()
r=json.loads(Path(a.reference).read_text(encoding="utf-8"))
d=json.loads(Path(a.actual).read_text(encoding="utf-8"))
issues=[]

for k in ("width","height"):
    rv=r.get("root",{}).get(k); dv=d.get("root",{}).get(k)
    if rv is not None and dv is not None and not close(rv,dv,a.geometry_tol):
        issues.append({"class":"ROOT_GEOMETRY","field":k,"reference":rv,"actual":dv,"severity":"hard"})

rs=r.get("domains",{}).get("semantics",{})
ds=d.get("domains",{}).get("semantics",{})
for k in ("headings","controls","lists","textInventory"):
    if k in rs and k in ds and rs[k] != ds[k]:
        issues.append({"class":"SEMANTIC_INVENTORY","field":k,"reference":rs[k],"actual":ds[k],"severity":"hard"})

ra=r.get("domains",{}).get("assets",{}).get("items",[])
da=d.get("domains",{}).get("assets",{}).get("items",[])
if ra or da:
    rkeys=[x.get("semanticKey") or x.get("id") or x.get("src") for x in ra]
    dkeys=[x.get("semanticKey") or x.get("id") or x.get("src") for x in da]
    if rkeys!=dkeys:
        issues.append({"class":"ASSET_ORDER_IDENTITY","reference":rkeys,"actual":dkeys,"severity":"hard"})

rr=r.get("domains",{}).get("repeatedItems",{})
dr=d.get("domains",{}).get("repeatedItems",{})
if rr.get("count") is not None and dr.get("count") is not None and rr["count"]!=dr["count"]:
    issues.append({"class":"REPEATED_COUNT","reference":rr["count"],"actual":dr["count"],"severity":"hard"})

status="PASS" if not issues else "FAIL"
result={"status":status,"issues":issues}
Path(a.out).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
print(json.dumps(result,indent=2,ensure_ascii=False))
raise SystemExit(0 if status=="PASS" else 1)
