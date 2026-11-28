#!/usr/bin/env python3
import argparse, hashlib, json, math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

EXT={".png",".jpg",".jpeg",".webp",".gif"}

def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for c in iter(lambda:f.read(1024*1024),b""): h.update(c)
    return h.hexdigest()

ap=argparse.ArgumentParser()
ap.add_argument("--input",required=True)
ap.add_argument("--out-dir",required=True)
ap.add_argument("--cols",type=int,default=5)
ap.add_argument("--cell-width",type=int,default=260)
ap.add_argument("--cell-height",type=int,default=210)
a=ap.parse_args()

src=Path(a.input); out=Path(a.out_dir); out.mkdir(parents=True,exist_ok=True)
files=[p for p in sorted(src.rglob("*")) if p.is_file() and p.suffix.lower() in EXT]
font=ImageFont.load_default()
rows=max(1,math.ceil(len(files)/a.cols))
sheet=Image.new("RGB",(a.cols*a.cell_width,rows*a.cell_height),"white")
draw=ImageDraw.Draw(sheet)
manifest=[]

for i,p in enumerate(files,1):
    try:
        im=Image.open(p).convert("RGB")
    except Exception:
        continue
    ow,oh=im.size
    thumb=im.copy()
    thumb.thumbnail((a.cell_width-20,a.cell_height-48))
    x=((i-1)%a.cols)*a.cell_width
    y=((i-1)//a.cols)*a.cell_height
    px=x+(a.cell_width-thumb.width)//2
    py=y+8
    sheet.paste(thumb,(px,py))
    label=f"{i:03d}  {p.name[:30]}"
    draw.rectangle((x,y+a.cell_height-35,x+a.cell_width,y+a.cell_height),fill="white")
    draw.text((x+6,y+a.cell_height-29),label,fill="black",font=font)
    manifest.append({
      "id":f"asset-{i:03d}","file":p.relative_to(src).as_posix(),
      "width":ow,"height":oh,"sha256":sha(p),"bytes":p.stat().st_size
    })

sheet_path=out/"asset-contact-sheet.png"
manifest_path=out/"asset-manifest.json"
sheet.save(sheet_path)
manifest_path.write_text(json.dumps({"count":len(manifest),"assets":manifest},indent=2),encoding="utf-8")
print(json.dumps({"count":len(manifest),"contactSheet":str(sheet_path),"manifest":str(manifest_path)},indent=2))
