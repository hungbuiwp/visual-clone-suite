#!/usr/bin/env python3
import argparse,json
from pathlib import Path

ap=argparse.ArgumentParser()
ap.add_argument("--contract",required=True)
ap.add_argument("--out",required=True)
a=ap.parse_args()
c=json.loads(Path(a.contract).read_text(encoding="utf-8"))
d=c.get("domains",{})
sem=d.get("semantics",{})
assets=d.get("assets",{}).get("items",[])
children=d.get("topology",{}).get("directChildren",[])
controls=sem.get("controls",[])
headings=sem.get("headings",[])

recommend=[]
if len(children)>=2:
    ys=[round(float(x.get("y",0))/8) for x in children]
    same_row=len(set(ys)) < len(ys)
    recommend.append({"layer":"major-layout","suggest":"Row + Columns" if same_row else "Section + Row","confidence":"medium"})
if assets and headings:
    recommend.append({"layer":"media-content","suggest":"UX Image Box or Row/Column + Image/Text; inspect generated DOM before choosing","confidence":"medium"})
if any(x.get("expanded") is not None for x in controls):
    recommend.append({"layer":"stateful-disclosure","suggest":"Accordion/Accordion Item when behavior matches","confidence":"high"})
if any((x.get("role")=="tab") for x in controls):
    recommend.append({"layer":"tabs","suggest":"Tabgroup + Tab","confidence":"high"})
if len(controls)<=5 and len(children)<=6:
    recommend.append({"layer":"small-group","suggest":"Consider Stack for compact linear groups","confidence":"low"})

result={
  "status":"SUGGESTION_ONLY",
  "rule":"Rendered behavior wins; this file cannot authorize architecture automatically.",
  "recommendations":recommend
}
Path(a.out).write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding="utf-8")
print(json.dumps(result,indent=2,ensure_ascii=False))
