#!/usr/bin/env python3
import argparse,json
from pathlib import Path
import cv2,numpy as np
from PIL import Image
from skimage.metrics import structural_similarity as ssim

def load(p): return np.array(Image.open(p).convert("RGB"))
def gray(x): return cv2.cvtColor(x,cv2.COLOR_RGB2GRAY)
def save_rgb(x,p): Image.fromarray(np.clip(x,0,255).astype(np.uint8)).save(p)
def bg(img):
 h,w,_=img.shape;s=max(2,min(h,w)//100);v=np.concatenate([img[:s].reshape(-1,3),img[-s:].reshape(-1,3),img[:,:s].reshape(-1,3),img[:,-s:].reshape(-1,3)]);return np.median(v,axis=0)
def fg(img,dist=20):
 b=bg(img);d=np.linalg.norm(img.astype(np.float32)-b[None,None,:],axis=2);e=cv2.Canny(gray(img),100,200);e=cv2.dilate((e>0).astype(np.uint8),np.ones((5,5),np.uint8))>0;return(d>dist)|e
def edge(img): return cv2.Canny(cv2.GaussianBlur(gray(img),(3,3),0),100,200)>0
def edge_mismatch(a,b,tol=2):
 k=np.ones((2*tol+1,2*tol+1),np.uint8);ad=cv2.dilate(a.astype(np.uint8),k);bd=cv2.dilate(b.astype(np.uint8),k);return float(((a&(bd==0)).sum()+(b&(ad==0)).sum())/max(1,a.sum()+b.sum()))
def chamfer(a,b):
 if not a.any() and not b.any():return 0.0
 da=cv2.distanceTransform((~a).astype(np.uint8),cv2.DIST_L2,3);db=cv2.distanceTransform((~b).astype(np.uint8),cv2.DIST_L2,3);x=float(db[a].mean()) if a.any() else 0.;y=float(da[b].mean()) if b.any() else 0.;return(x+y)/2
def pyramid(a,b):
 ga,gb=gray(a),gray(b);o={}
 for s in(1.0,.5,.25):
  if s==1:x,y=ga,gb
  else:
   size=(max(8,round(ga.shape[1]*s)),max(8,round(ga.shape[0]*s)));x=cv2.resize(ga,size,interpolation=cv2.INTER_AREA);y=cv2.resize(gb,size,interpolation=cv2.INTER_AREA)
  o[str(s)]=float(ssim(x,y,data_range=255))
 return o
def locals_(a,b,fa,fb,n):
 h,w=a.shape[:2];out=[]
 for r in range(n):
  y1=round(r*h/n);y2=round((r+1)*h/n)
  for c in range(n):
   x1=round(c*w/n);x2=round((c+1)*w/n);u=fa[y1:y2,x1:x2]|fb[y1:y2,x1:x2];occ=float(u.mean()) if u.size else 0
   if occ<.03:continue
   aa=a[y1:y2,x1:x2];bb=b[y1:y2,x1:x2];out.append({"row":r,"col":c,"x":x1,"y":y1,"width":x2-x1,"height":y2-y1,"foreground_occupancy":occ,"ssim":float(ssim(gray(aa),gray(bb),data_range=255))})
 out.sort(key=lambda z:z["ssim"]);return out
def regions(mask,union,minarea=120):
 n,lab,stats,_=cv2.connectedComponentsWithStats(mask.astype(np.uint8),8);h,w=mask.shape;o=[]
 for i in range(1,n):
  x,y,ww,hh,area=map(int,stats[i]);
  if area<minarea:continue
  o.append({"x":x,"y":y,"width":ww,"height":hh,"area":area,"area_ratio":area/(h*w),"foreground_density":float(union[y:y+hh,x:x+ww].mean())})
 return sorted(o,key=lambda z:z["area"]*max(.1,z["foreground_density"]),reverse=True)[:50]
def main():
 ap=argparse.ArgumentParser();ap.add_argument("--reference",required=True);ap.add_argument("--actual",required=True);ap.add_argument("--out",required=True);ap.add_argument("--config",required=True);args=ap.parse_args();cfg=json.loads(Path(args.config).read_text());out=Path(args.out);out.mkdir(parents=True,exist_ok=True);a=load(args.reference);b=load(args.actual)
 if a.shape!=b.shape:
  res={"status":"FAIL","hard_failures":["DIMENSION_MISMATCH"],"reference_shape":list(a.shape),"actual_shape":list(b.shape)};(out/'visual-metrics.json').write_text(json.dumps(res,indent=2));print(json.dumps(res,indent=2));raise SystemExit(1)
 d=np.abs(a.astype(np.int16)-b.astype(np.int16))/255.;strength=d.max(2);dm=strength>cfg['pixel_threshold'];pix=float(dm.mean());fa,fb=fg(a,cfg.get('foreground_color_distance',20)),fg(b,cfg.get('foreground_color_distance',20));u=fa|fb;fgm=float((dm&u).sum()/max(1,u.sum()));ea,eb=edge(a),edge(b);em=edge_mismatch(ea,eb);ch=chamfer(ea,eb);row=float(np.abs(fa.mean(1)-fb.mean(1)).mean());col=float(np.abs(fa.mean(0)-fb.mean(0)).mean());pyr=pyramid(a,b);loc={str(n):locals_(a,b,fa,fb,n) for n in(2,4,8)};regs=regions(dm,u);t=cfg['thresholds'];failed=[]
 if pyr['1.0']<t['global_ssim_min']:failed.append('global_ssim')
 if pix>t['pixel_mismatch_max']:failed.append('pixel_mismatch')
 if fgm>t['foreground_mismatch_max']:failed.append('foreground_mismatch')
 if em>t['edge_mismatch_max']:failed.append('edge_mismatch')
 if ch>t['edge_chamfer_hard_fail_px']:failed.append('edge_chamfer')
 if row>t['projection_row_mae_max']:failed.append('row_projection')
 if col>t['projection_col_mae_max']:failed.append('col_projection')
 for s,mn in t['pyramid_ssim_min'].items():
  if pyr[s]<mn:failed.append('pyramid_'+s)
 for n,mn in t['local_ssim_min'].items():
  if loc.get(n) and loc[n][0]['ssim']<mn:failed.append('local_'+n+'x'+n)
 diff=np.zeros_like(a);diff[dm]=[255,0,0];save_rgb(diff,out/'diff.png');heat=(np.clip(strength,0,1)*255).astype(np.uint8);cv2.imwrite(str(out/'heatmap.png'),cv2.applyColorMap(heat,cv2.COLORMAP_JET));save_rgb(((a.astype(float)+b.astype(float))/2).astype(np.uint8),out/'overlay.png');Image.fromarray((fa*255).astype(np.uint8)).save(out/'foreground-reference.png');Image.fromarray((fb*255).astype(np.uint8)).save(out/'foreground-actual.png');cv2.imwrite(str(out/'edges-reference.png'),(ea*255).astype(np.uint8));cv2.imwrite(str(out/'edges-actual.png'),(eb*255).astype(np.uint8))
 res={"status":"PASS" if not failed else "FAIL","global":{"ssim":pyr['1.0'],"pixel_mismatch":pix,"foreground_mismatch":fgm,"edge_mismatch":em,"edge_chamfer_px":ch},"projection":{"row_mae":row,"col_mae":col},"pyramid_ssim":pyr,"local":loc,"largest_diff_regions":regs,"failed_gates":failed};(out/'visual-metrics.json').write_text(json.dumps(res,indent=2));print(json.dumps({k:v for k,v in res.items() if k not in('local','largest_diff_regions')},indent=2));raise SystemExit(0 if res['status']=='PASS' else 1)
if __name__=='__main__':main()
