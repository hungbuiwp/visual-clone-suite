#!/usr/bin/env python3
from pathlib import Path
import subprocess,sys,json
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parent.parent
CORPUS=ROOT/"selftest"/"known-bad-corpus"
RUN=ROOT/"selftest"/"v82-real-corpus"
RUN.mkdir(parents=True,exist_ok=True)
CMP=ROOT/"scripts"/"compare_visual_v82.py"
CFG=ROOT/"config"/"qa-v8.2-config.example.json"

def content_start(arr):
    # supplied review composites have a dark label/header band; find first mostly-bright content row
    for y in range(min(100,arr.shape[0])):
        if (arr[y].mean(axis=1)>100).mean()>0.55:
            return y
    return 0

summary={}
all_fail=True
for src in sorted(CORPUS.glob("*_sbs.png")):
    arr=np.asarray(Image.open(src).convert("RGB"))
    y0=content_start(arr); w=arr.shape[1]; mid=w//2
    left=arr[y0:,:max(1,mid-7)]
    right=arr[y0:,min(w,mid+7):]
    h=min(left.shape[0],right.shape[0]); cw=min(left.shape[1],right.shape[1])
    dev=RUN/(src.stem+"-dev.png"); ref=RUN/(src.stem+"-ref.png")
    Image.fromarray(left[:h,:cw]).save(dev); Image.fromarray(right[:h,:cw]).save(ref)
    out=RUN/(src.stem+"-qa"); out.mkdir(exist_ok=True)
    subprocess.run([sys.executable,str(CMP),"--reference",str(ref),"--actual",str(dev),
                    "--out",str(out),"--config",str(CFG)],capture_output=True,text=True)
    metrics=json.loads((out/"visual-metrics-v82.json").read_text())
    summary[src.name]={"status":metrics["status"],"failed_gates":metrics.get("failed_gates",[]),
                       "global":metrics.get("global",{}),"dense_windows":metrics.get("dense_windows",{})}
    all_fail &= metrics["status"]=="FAIL"

result={"cases":len(summary),"all_known_bad_failed":all_fail,"details":summary}
(RUN/"REAL_CORPUS_RESULT.json").write_text(json.dumps(result,indent=2))
print(json.dumps({"cases":len(summary),"all_known_bad_failed":all_fail},indent=2))
raise SystemExit(0 if all_fail and summary else 1)
