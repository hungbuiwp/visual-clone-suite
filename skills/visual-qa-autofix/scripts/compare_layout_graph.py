#!/usr/bin/env python3
import argparse,json
from pathlib import Path
REL=['left_of','right_of','above','below','same_row','same_column','aligned_left','aligned_right','aligned_top','aligned_bottom','equal_width','equal_height','overlap']
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--reference',required=True);ap.add_argument('--actual',required=True);ap.add_argument('--out',required=True);args=ap.parse_args();r=json.loads(Path(args.reference).read_text());a=json.loads(Path(args.actual).read_text());rm={(x['a'],x['b']):x for x in r.get('relations',[])};am={(x['a'],x['b']):x for x in a.get('relations',[])};issues=[]
 for k,x in rm.items():
  y=am.get(k)
  if not y:issues.append({'type':'missing_relation_pair','pair':k});continue
  for f in REL:
   if x.get(f)!=y.get(f):issues.append({'type':'relation_mismatch','pair':k,'relation':f,'reference':x.get(f),'actual':y.get(f)})
 missing=[k for k in r.get('nodes',{}) if k not in a.get('nodes',{})]
 if missing:issues.append({'type':'missing_nodes','nodes':missing})
 res={'status':'PASS' if not issues else 'FAIL','issues':issues};out=Path(args.out);out.mkdir(parents=True,exist_ok=True);(out/'layout-graph-diff.json').write_text(json.dumps(res,indent=2));print(json.dumps(res,indent=2));raise SystemExit(0 if res['status']=='PASS' else 1)
if __name__=='__main__':main()
