#!/usr/bin/env python3
import argparse,json,re
from pathlib import Path

def norm(s):return re.sub(r"\s+"," ",(s or "")).strip().lower()
def sig_run(r):
 s=r.get('style',{});return{"text":norm(r.get('normalizedText') or r.get('text')),"color":s.get('color'),"fontStyle":s.get('fontStyle'),"fontWeight":str(s.get('fontWeight')),"fontSize":s.get('fontSize'),"textDecorationLine":s.get('textDecorationLine')}
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--reference',required=True);ap.add_argument('--actual',required=True);ap.add_argument('--out',required=True);args=ap.parse_args();ref=json.loads(Path(args.reference).read_text());act=json.loads(Path(args.actual).read_text());issues=[];hard=[]
 ats=act.get('textBlocks',[])
 for r in ref.get('textBlocks',[]):
  if not r.get('critical',r.get('tag','').startswith('h')):continue
  a=next((x for x in ats if norm(x.get('text'))==norm(r.get('text'))),None);label=r.get('key') or r.get('text') or r.get('selector')
  if not a:hard.append({'type':'missing_text_block','target':label});continue
  rr=[sig_run(x) for x in r.get('runs',[]) if norm(x.get('normalizedText') or x.get('text'))];aa=[sig_run(x) for x in a.get('runs',[]) if norm(x.get('normalizedText') or x.get('text'))]
  if r.get('strictRuns',True) and rr!=aa:issues.append({'type':'rich_text_runs','target':label,'reference':rr,'actual':aa})
 als=act.get('lists',[])
 for i,r in enumerate(ref.get('lists',[])):
  if not r.get('critical',True):continue
  a=als[i] if i<len(als) else None;label=r.get('key') or r.get('selector') or f'list[{i}]'
  if not a:hard.append({'type':'missing_list','target':label});continue
  if r.get('orientation') and r['orientation']!=a.get('orientation'):hard.append({'type':'list_orientation','target':label,'reference':r['orientation'],'actual':a.get('orientation')})
  if r.get('itemCount') is not None and r['itemCount']!=a.get('itemCount'):hard.append({'type':'list_item_count','target':label,'reference':r['itemCount'],'actual':a.get('itemCount')})
  ri=[norm(x.get('text')) for x in r.get('items',[])];ai=[norm(x.get('text')) for x in a.get('items',[])]
  if ri and ri!=ai:hard.append({'type':'list_order_or_text','target':label,'reference':ri,'actual':ai})
 ac=act.get('controls',[])
 for r in ref.get('controls',[]):
  if not r.get('critical',True):continue
  label=norm(r.get('label'));matches=[x for x in ac if norm(x.get('label'))==label];
  if not matches:hard.append({'type':'missing_control','target':r.get('label')});continue
  a=matches[0]
  if r.get('type') and r['type']!=a.get('type'):hard.append({'type':'control_type','target':r.get('label'),'reference':r['type'],'actual':a.get('type')})
  if r.get('ariaExpanded') is not None and str(r['ariaExpanded']).lower()!=str(a.get('ariaExpanded')).lower():hard.append({'type':'state_mismatch','target':r.get('label'),'reference':r['ariaExpanded'],'actual':a.get('ariaExpanded')})
 res={'status':'PASS' if not issues and not hard else 'FAIL','issues':issues,'hardFailures':hard};out=Path(args.out);out.mkdir(parents=True,exist_ok=True);(out/'semantic-diff.json').write_text(json.dumps(res,indent=2,ensure_ascii=False));print(json.dumps(res,indent=2,ensure_ascii=False));raise SystemExit(0 if res['status']=='PASS' else 1)
if __name__=='__main__':main()
