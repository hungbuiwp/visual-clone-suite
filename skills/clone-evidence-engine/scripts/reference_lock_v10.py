#!/usr/bin/env python3
import argparse, hashlib, json
from pathlib import Path

IGNORE = {"reference-lock.json"}

def digest_file(p):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def collect(root):
    rows=[]
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.name in IGNORE:
            continue
        rel=p.relative_to(root).as_posix()
        rows.append({"path":rel,"sha256":digest_file(p),"bytes":p.stat().st_size})
    agg=hashlib.sha256()
    for r in rows:
        agg.update((r["path"]+"\0"+r["sha256"]+"\0"+str(r["bytes"])+"\n").encode())
    return rows,agg.hexdigest()

ap=argparse.ArgumentParser()
sub=ap.add_subparsers(dest="cmd",required=True)
p=sub.add_parser("lock"); p.add_argument("--root",required=True); p.add_argument("--out")
p=sub.add_parser("verify"); p.add_argument("--root",required=True); p.add_argument("--lock")
a=ap.parse_args()

root=Path(a.root).resolve()
if a.cmd=="lock":
    rows,agg=collect(root)
    out=Path(a.out) if a.out else root/"reference-lock.json"
    data={"version":"10.0","root":str(root),"files":rows,"aggregateSha256":agg}
    out.write_text(json.dumps(data,indent=2),encoding="utf-8")
    print(json.dumps({"status":"PASS","files":len(rows),"aggregateSha256":agg,"lock":str(out)},indent=2))
else:
    lock=Path(a.lock) if a.lock else root/"reference-lock.json"
    old=json.loads(lock.read_text(encoding="utf-8"))
    rows,agg=collect(root)
    now={x["path"]:x for x in rows}; prev={x["path"]:x for x in old["files"]}
    added=sorted(set(now)-set(prev)); removed=sorted(set(prev)-set(now))
    changed=sorted(k for k in set(now)&set(prev) if now[k]["sha256"]!=prev[k]["sha256"] or now[k]["bytes"]!=prev[k]["bytes"])
    ok=(not added and not removed and not changed and agg==old["aggregateSha256"])
    result={"status":"PASS" if ok else "FAIL","aggregateSha256":agg,
            "expectedAggregateSha256":old["aggregateSha256"],
            "added":added,"removed":removed,"changed":changed}
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if ok else 1)
