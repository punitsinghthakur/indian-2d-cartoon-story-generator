"""Validate ground pickup, handoff and release over resolutions and timings."""
from cartoon.paths import PROJECT_ROOT
import argparse,json,copy
from pathlib import Path
from cartoon.catalog.asset_registry import write_json
from cartoon.scene.render import read_story
from cartoon.story.prop_tracks import validate_contacts

def audit():
    s=read_story(PROJECT_ROOT/'scripts/village-prop-story.json')['scenes'][0]
    checks=[]
    for duration in (2.5,4,6,12,20):
        for w,h in ((640,360),(960,540),(1280,720),(1920,1080)):
            scene=copy.deepcopy(s);scene['duration']=duration
            for row in validate_contacts(scene,w,h):
                checks.append({'resolution':f'{w}x{h}','duration':duration,**row})
    return {'status':'passed','contact_cases':len(checks),'max_gap_px':max(r['gap_px'] for r in checks),'max_tolerance_fraction':round(max(r['gap_px']/r['tolerance_px'] for r in checks),6),'contacts':checks}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path);a=p.parse_args()
    r=audit()
    if a.report:write_json(a.report,r)
    print(json.dumps({k:v for k,v in r.items() if k!='contacts'},indent=2))
