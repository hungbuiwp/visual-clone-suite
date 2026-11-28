#!/usr/bin/env python3
from pathlib import Path
import subprocess,sys,json,shutil
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parent.parent;work=ROOT/'selftest'/'run';shutil.rmtree(work,ignore_errors=True);work.mkdir(parents=True)
# known-good image
im=Image.new('RGB',(640,360),'white');d=ImageDraw.Draw(im);d.rounded_rectangle((40,50,600,310),18,fill=(238,244,250),outline=(0,124,255),width=2);d.rectangle((80,100,260,220),fill=(0,83,160));d.text((300,110),'Visual QA self-test',fill='black');d.rounded_rectangle((300,180,440,225),18,outline=(0,124,255),width=2);im.save(work/'ref.png');im.save(work/'good.png')
# known-bad
bad=im.copy();db=ImageDraw.Draw(bad);db.rectangle((80,100,260,220),fill='white');db.rounded_rectangle((330,180,500,240),2,fill='black');bad.save(work/'bad.png')
cmd=[sys.executable,str(ROOT/'scripts'/'compare_visual.py'),'--reference',str(work/'ref.png'),'--actual',str(work/'good.png'),'--out',str(work/'good-out'),'--config',str(ROOT/'config'/'qa-v8-config.example.json')];g=subprocess.run(cmd,capture_output=True,text=True)
cmd[cmd.index(str(work/'good.png'))]=str(work/'bad.png');cmd[cmd.index(str(work/'good-out'))]=str(work/'bad-out');b=subprocess.run(cmd,capture_output=True,text=True)
gm=json.loads((work/'good-out'/'visual-metrics.json').read_text());bm=json.loads((work/'bad-out'/'visual-metrics.json').read_text());ok=gm['status']=='PASS' and bm['status']=='FAIL';res={'known_good':gm['status'],'known_bad':bm['status'],'pass':ok};(work/'SELFTEST_RESULT.json').write_text(json.dumps(res,indent=2));print(json.dumps(res,indent=2));raise SystemExit(0 if ok else 1)
