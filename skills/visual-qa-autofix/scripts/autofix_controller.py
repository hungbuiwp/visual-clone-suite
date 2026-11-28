#!/usr/bin/env python3
import argparse,json
from pathlib import Path
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--state',required=True);ap.add_argument('--out',required=True);args=ap.parse_args();s=json.loads(Path(args.state).read_text());status=s.get('gatekeeper_status');plateau=int(s.get('plateau_count',0));critical=bool(s.get('critical_regression',False));improved=bool(s.get('target_improved',False));blocked=s.get('blocked_reason');cssfails=int(s.get('same_structural_css_failures',0));confidence=s.get('repair_confidence','medium')
 if blocked:a={'state':'BLOCKED','reason':blocked}
 elif status=='PASS':a={'state':'DONE','action':'VERIFY_PASS_CERTIFICATE'}
 elif critical:a={'state':'REPAIR','action':'ROLLBACK_AND_REDIAGNOSE'}
 elif cssfails>=2 and confidence=='high':a={'state':'REBUILD','action':'STOP_CSS_PATCHING_REBUILD_COMPONENT'}
 elif plateau>=3:a={'state':'RECOVERY','action':'RECHECK_REFERENCE_SELECTOR_STATE_FONTS_ASSETS_ARCHETYPE_PARENT'}
 elif improved:a={'state':'REPAIR','action':'KEEP_FIX_AND_RUN_FULL_QA'}
 else:a={'state':'REPAIR','action':'ABANDON_HYPOTHESIS_TRY_NEXT_ROOT_CAUSE'}
 Path(args.out).write_text(json.dumps(a,indent=2));print(json.dumps(a,indent=2))
if __name__=='__main__':main()
