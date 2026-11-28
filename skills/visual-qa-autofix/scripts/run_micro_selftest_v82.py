#!/usr/bin/env python3
from pathlib import Path
import subprocess,sys,json
from PIL import Image,ImageDraw

ROOT=Path(__file__).resolve().parent.parent
RUN=ROOT/"selftest"/"v82"
RUN.mkdir(parents=True,exist_ok=True)
CFG=ROOT/"config"/"qa-v8.2-config.example.json"
CMP=ROOT/"scripts"/"compare_visual_v82.py"

def hamburger(path, box=82, line=42, radius=8, shift=0):
    im=Image.new("RGB",(220,180),(184,170,158))
    d=ImageDraw.Draw(im)
    x,y=70+shift,45
    d.rounded_rectangle((x,y,x+box,y+box),radius=radius,fill=(242,240,238))
    cx=x+box//2
    for yy in (y+28,y+41,y+54):
        d.line((cx-line//2,yy,cx+line//2,yy),fill=(35,35,35),width=3)
    im.save(path)

ref=RUN/"ref-hamburger.png"
good=RUN/"good-hamburger.png"
bad=RUN/"bad-hamburger.png"
hamburger(ref); hamburger(good); hamburger(bad,box=60,line=29,radius=0,shift=-12)

def run(actual,name):
    out=RUN/name; out.mkdir(exist_ok=True)
    p=subprocess.run([sys.executable,str(CMP),"--reference",str(ref),"--actual",str(actual),
                      "--out",str(out),"--config",str(CFG)],capture_output=True,text=True)
    return json.loads((out/"visual-metrics-v82.json").read_text())

g=run(good,"good")
b=run(bad,"bad")
result={"known_good":g["status"],"known_bad":b["status"],
        "pass":g["status"]=="PASS" and b["status"]=="FAIL"}
(RUN/"MICRO_SELFTEST_RESULT.json").write_text(json.dumps(result,indent=2))
print(json.dumps(result,indent=2))
raise SystemExit(0 if result["pass"] else 1)
