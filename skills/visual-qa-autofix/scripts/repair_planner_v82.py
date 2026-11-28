#!/usr/bin/env python3
import argparse,json
from pathlib import Path

MAP={
 "DIMENSION_MISMATCH":["capture/selector","section/page height","parent layout"],
 "missing_primitive":["markup/asset","Flatsome native icon/image element","visibility/display"],
 "layout_graph":["Section/Row/Column/Stack architecture","parent width/gap/alignment"],
 "text_wrap":["font readiness/family","text container width","font-size/spacing"],
 "asset_identity":["media source/data","correct product/image asset"],
 "image_crop":["Banner/Image/Image Box container","object/background position"],
 "repeated_count":["data/query","repeated template/Products element","markup"],
 "repeated_order":["data/order","visual flex/grid order"],
 "faq_state":["Accordion state","ARIA/JS state","chevron state"],
 "form_inventory":["form markup/plugin fields","control type/order","Row/Column grouping"],
 "commerce_inventory":["WooCommerce/product data","Products element/card template","actions/badges/prices"],
 "micro_geometry":["component dimensions","radius/background","icon/stroke geometry"]
}

def main():
 ap=argparse.ArgumentParser();ap.add_argument("--issues",required=True);ap.add_argument("--out",required=True)
 a=ap.parse_args();issues=json.loads(Path(a.issues).read_text(encoding="utf-8"))
 plans=[]
 for i in issues if isinstance(issues,list) else issues.get("issues",[]):
  cls=i.get("failure_class") or i.get("type") or "unknown"
  plans.append({
    "issue_id":i.get("id",cls),
    "failure_class":cls,
    "repair_targets":MAP.get(cls,["inspect owning component","inspect parent/root cause","apply minimal verified fix"]),
    "rule":"fix structure/data before cosmetic styling"
  })
 out={"plans":plans,"loop":"apply one causal cluster → recapture → full QA → keep/rollback"}
 Path(a.out).write_text(json.dumps(out,indent=2),encoding="utf-8");print(json.dumps(out,indent=2))
if __name__=="__main__":main()
