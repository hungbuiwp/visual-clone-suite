#!/usr/bin/env python3
import argparse,json
from pathlib import Path

ap=argparse.ArgumentParser()
ap.add_argument("--contract",required=True)
ap.add_argument("--require",default="semantics,typography,assets,topology")
a=ap.parse_args()
c=json.loads(Path(a.contract).read_text(encoding="utf-8"))
required=[x.strip() for x in a.require.split(",") if x.strip()]
domains=c.get("domains",{})
missing=[x for x in required if x not in domains or domains.get(x) in (None,{})]
critical_unknowns=[x for x in c.get("unknowns",[]) if str(x).startswith("critical:")]
ok=not missing and not critical_unknowns
out={
  "status":"PASS" if ok else "FAIL",
  "required":required,
  "missingDomains":missing,
  "criticalUnknowns":critical_unknowns,
  "coverage":(len(required)-len(missing))/max(1,len(required))
}
print(json.dumps(out,indent=2))
raise SystemExit(0 if ok else 1)
