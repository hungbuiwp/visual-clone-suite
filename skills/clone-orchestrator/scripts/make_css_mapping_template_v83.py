#!/usr/bin/env python3
import argparse,json
from pathlib import Path

ap=argparse.ArgumentParser()
ap.add_argument("--reference",required=True)
ap.add_argument("--actual",required=True)
ap.add_argument("--out",required=True)
a=ap.parse_args()
r=json.loads(Path(a.reference).read_text(encoding="utf-8"))
d=json.loads(Path(a.actual).read_text(encoding="utf-8"))

def brief(nodes):
    return [{
      "index":n["index"],"tag":n.get("tag"),"path":n.get("path"),
      "text":n.get("text"),"role":n.get("role"),"alt":n.get("alt"),
      "bbox":n.get("bbox")
    } for n in nodes]

payload={
  "instructions":"Add semantic REF→DEV pairs when auto-mapping is uncertain.",
  "referenceNodes":brief(r["nodes"]),
  "actualNodes":brief(d["nodes"]),
  "pairs":[{"refIndex":0,"devIndex":0}]
}
Path(a.out).write_text(json.dumps(payload,indent=2,ensure_ascii=False),encoding="utf-8")
print(a.out)
