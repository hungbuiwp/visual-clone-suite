#!/usr/bin/env python3
import argparse,json
from pathlib import Path
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);ap.add_argument('--gate',action='append',default=[],help='name:path-to-json');ap.add_argument('--hard-failure',action='append',default=[]);args=ap.parse_args();gates={}
 for spec in args.gate:
  name,path=spec.split(':',1);data=json.loads(Path(path).read_text());gates[name]={'status':data.get('status','FAIL'),'source':path,'details':data}
 out={'gates':gates,'hard_failures':args.hard_failure};Path(args.out).write_text(json.dumps(out,indent=2));print(json.dumps({'gates':{k:v['status'] for k,v in gates.items()},'hard_failures':args.hard_failure},indent=2))
if __name__=='__main__':main()
