#!/usr/bin/env python3
import argparse, json
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity as ssim

def load(p):
    return np.asarray(Image.open(p).convert("RGB"))

def gray(x):
    return cv2.cvtColor(x, cv2.COLOR_RGB2GRAY)

def background(img):
    h,w,_=img.shape
    s=max(2,min(h,w)//100)
    border=np.concatenate([img[:s].reshape(-1,3),img[-s:].reshape(-1,3),
                           img[:,:s].reshape(-1,3),img[:,-s:].reshape(-1,3)])
    return np.median(border,axis=0)

def foreground(img, dist=20):
    bg=background(img)
    color=np.linalg.norm(img.astype(np.float32)-bg[None,None,:],axis=2)>dist
    e=cv2.Canny(gray(img),100,200)
    e=cv2.dilate((e>0).astype(np.uint8),np.ones((5,5),np.uint8))>0
    return color|e

def window_density(mask, window):
    h,w=mask.shape
    n=max(1,min(window,h,w))
    # Fast dense local-diff map using a box filter instead of Python sliding loops.
    sums=cv2.boxFilter(mask.astype(np.float32), ddepth=-1, ksize=(n,n),
                       normalize=False, borderType=cv2.BORDER_CONSTANT)
    _,best,_,loc=cv2.minMaxLoc(sums)
    cx,cy=loc
    x=max(0,min(w-n,cx-n//2)); y=max(0,min(h-n,cy-n//2))
    best=float(best)
    return {"window":n,"max_diff_pixels":int(round(best)),
            "density":best/float(n*n),"box":[int(x),int(y),int(n),int(n)]}

def edge_metrics(a,b):
    ea=cv2.Canny(cv2.GaussianBlur(gray(a),(3,3),0),100,200)>0
    eb=cv2.Canny(cv2.GaussianBlur(gray(b),(3,3),0),100,200)>0
    k=np.ones((5,5),np.uint8)
    da=cv2.dilate(ea.astype(np.uint8),k)
    db=cv2.dilate(eb.astype(np.uint8),k)
    mismatch=float(((ea&(db==0)).sum()+(eb&(da==0)).sum())/max(1,ea.sum()+eb.sum()))
    if ea.any() and eb.any():
        dta=cv2.distanceTransform((~ea).astype(np.uint8),cv2.DIST_L2,3)
        dtb=cv2.distanceTransform((~eb).astype(np.uint8),cv2.DIST_L2,3)
        chamfer=(float(dtb[ea].mean())+float(dta[eb].mean()))/2
    else:
        chamfer=0.0 if not ea.any() and not eb.any() else 999.0
    return mismatch,chamfer

def pyramid(a,b):
    ga,gb=gray(a),gray(b)
    out={}
    for scale in (1.0,0.5,0.25):
        if scale==1.0:
            x,y=ga,gb
        else:
            size=(max(8,round(ga.shape[1]*scale)),max(8,round(ga.shape[0]*scale)))
            x=cv2.resize(ga,size,interpolation=cv2.INTER_AREA)
            y=cv2.resize(gb,size,interpolation=cv2.INTER_AREA)
        out[str(scale)]=float(ssim(x,y,data_range=255))
    return out

def local_ssim(a,b,fa,fb,n):
    h,w=a.shape[:2]; out=[]
    for r in range(n):
        y1=round(r*h/n); y2=round((r+1)*h/n)
        for c in range(n):
            x1=round(c*w/n); x2=round((c+1)*w/n)
            union=fa[y1:y2,x1:x2]|fb[y1:y2,x1:x2]
            occ=float(union.mean()) if union.size else 0
            if occ<0.03: continue
            sc=float(ssim(gray(a[y1:y2,x1:x2]),gray(b[y1:y2,x1:x2]),data_range=255))
            out.append({"row":r,"col":c,"ssim":sc,"foreground_occupancy":occ,
                        "x":x1,"y":y1,"width":x2-x1,"height":y2-y1})
    out.sort(key=lambda x:x["ssim"])
    return out

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--reference",required=True)
    ap.add_argument("--actual",required=True)
    ap.add_argument("--out",required=True)
    ap.add_argument("--config",required=True)
    args=ap.parse_args()

    out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    cfg=json.loads(Path(args.config).read_text(encoding="utf-8"))
    a,b=load(args.reference),load(args.actual)

    if a.shape!=b.shape:
        result={"status":"FAIL","hard_failures":["DIMENSION_MISMATCH"],
                "reference_shape":list(a.shape),"actual_shape":list(b.shape)}
        (out/"visual-metrics-v82.json").write_text(json.dumps(result,indent=2))
        print(json.dumps(result,indent=2)); raise SystemExit(1)

    threshold=cfg.get("pixel_threshold",0.10)
    strength=np.abs(a.astype(np.int16)-b.astype(np.int16)).max(axis=2)/255.0
    diff=strength>threshold
    pixel=float(diff.mean())

    fa,fb=foreground(a,cfg.get("foreground_color_distance",20)),foreground(b,cfg.get("foreground_color_distance",20))
    union=fa|fb
    fg_mismatch=float((diff&union).sum()/max(1,union.sum()))
    row=float(np.abs(fa.mean(axis=1)-fb.mean(axis=1)).mean())
    col=float(np.abs(fa.mean(axis=0)-fb.mean(axis=0)).mean())
    edge_mismatch,chamfer=edge_metrics(a,b)
    pyr=pyramid(a,b)
    local={str(n):local_ssim(a,b,fa,fb,n) for n in (2,4,8)}
    windows={str(n):window_density(diff,n) for n in cfg.get("dense_windows",[16,32,64])}

    t=cfg["thresholds"]; failed=[]
    if pyr["1.0"]<t["global_ssim_min"]: failed.append("global_ssim")
    if pixel>t["pixel_mismatch_max"]: failed.append("pixel_mismatch")
    if fg_mismatch>t["foreground_mismatch_max"]: failed.append("foreground_mismatch")
    if edge_mismatch>t["edge_mismatch_max"]: failed.append("edge_mismatch")
    if chamfer>t["edge_chamfer_hard_fail_px"]: failed.append("edge_chamfer")
    if row>t["projection_row_mae_max"]: failed.append("row_projection")
    if col>t["projection_col_mae_max"]: failed.append("col_projection")
    for s,minimum in t["pyramid_ssim_min"].items():
        if pyr[s]<minimum: failed.append("pyramid_"+s)
    for n,minimum in t["local_ssim_min"].items():
        if local.get(n) and local[n][0]["ssim"]<minimum: failed.append("local_"+n+"x"+n)
    dense_limit=t.get("dense_window_density_max",0.18)
    for n,data in windows.items():
        if data["density"]>dense_limit: failed.append("dense_window_"+n)

    diff_img=np.zeros_like(a); diff_img[diff]=[255,0,0]
    Image.fromarray(diff_img).save(out/"diff-v82.png")

    result={
      "status":"PASS" if not failed else "FAIL",
      "global":{"ssim":pyr["1.0"],"pixel_mismatch":pixel,
                "foreground_mismatch":fg_mismatch,"edge_mismatch":edge_mismatch,
                "edge_chamfer_px":chamfer},
      "projection":{"row_mae":row,"col_mae":col},
      "pyramid_ssim":pyr,
      "dense_windows":windows,
      "local":local,
      "failed_gates":sorted(set(failed))
    }
    (out/"visual-metrics-v82.json").write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!="local"},indent=2))
    raise SystemExit(0 if result["status"]=="PASS" else 1)

if __name__=="__main__":
    main()
