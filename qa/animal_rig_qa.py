"""CI gate for source-pixel animal gait, stance, mesh and clipping."""
import argparse,json
from pathlib import Path
from cartoon.catalog.asset_registry import registry,write_json
from cartoon.rigs.animal_rig import PROFILES,pose_source,foot_offsets
from cartoon.rigs.rigging import alpha_connected_fraction

def audit():
 rows=[]
 for name,p in PROFILES.items():
  if registry().inspect(name)['status']!='ready':raise ValueError(f'{name}: art not ready')
  area=conn=1.;cases=0
  for act in ('idle','walk'):
   for q in range(0,36,3):
    for amt in (6,12):
     im,a,c=pose_source(name,act,q,amt);box=im.getchannel('A').getbbox()
     if min(box[0],box[1],im.width-box[2],im.height-box[3])<2:raise ValueError(f'{name}: clipped')
     c=min(c,alpha_connected_fraction(im,p[2]))
     if a<.30 or c<.9975:raise ValueError(f'{name}: failed gate')
     if act=='walk' and sum(abs(y)<1e-7 for _,y in foot_offsets(name,q/36,amt/12))<2:raise ValueError(f'{name}: no planted diagonal pair')
     area=min(area,a);conn=min(conn,c);cases+=1
  row={'id':name,'pose_cases':cases,'min_mesh_area':round(area,6),'min_connected_alpha':round(conn,6)}
  rows.append(row);print(json.dumps(row),flush=True)
 return {'status':'passed','rigs':len(rows),'pose_cases':sum(x['pose_cases'] for x in rows),'profiles':rows,'limits':'Bounded continuous source-view gait; no world-space IK, pose views or running.'}

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path);a=p.parse_args();r=audit()
 if a.report:write_json(a.report,r)
 print(json.dumps(r,indent=2))
