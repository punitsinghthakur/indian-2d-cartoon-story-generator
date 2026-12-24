"""Verify each additional turnaround and actual composited walking poses."""
from cartoon.paths import PROJECT_ROOT
import argparse,json,tempfile,math
from pathlib import Path
from PIL import Image,ImageOps
import numpy as np
from cartoon.views.character_views import source,sprite,pose_source,validate_assets,select_view,phase_from_path,ASSETS
from cartoon.views.turnaround_art import ART,SPLITS
from cartoon.rigs.village_turnaround_rigs import RIGS,side_pose_layers,kinematics
from cartoon.views.prepare_turnaround import prepare
from cartoon.rigs.rigging import PAD,alpha_connected_fraction,compose_arm_depth
from qa.arm_depth_qa import compare_depth
from cartoon.story.walk_path import state
from cartoon.catalog.asset_registry import registry
from qa.village_gait_qa import track
from cartoon.rigs.stride_rig import foot_motion

def audit():
    results={}
    for name,views in ART.items():
        cfg=RIGS[name];validate_assets(name)
        with tempfile.TemporaryDirectory() as folder:
            sheet=(ASSETS/views['side'][0]).parent/'turnaround-source.png'
            extracted=prepare(sheet,folder,views['side'][1][1],splits=SPLITS[name])
            # Compare decoded pixels: PNG bytes vary with Pillow's zlib build.
            # validate_assets() above still pins the shipped files' SHA-256.
            for v in views:
                with Image.open(Path(folder)/(v+'.png')) as made:
                    assert made.size==extracted[v]['size'] and made.mode=='RGBA' and made.tobytes()==source(name,v).tobytes(),(name,v)
        result={'asset_extraction_exact':True,'views':{}}
        for view in views:
            count=mirrors=0;conn=quality=1.;max_contact=0;hidden=visible=front=0
            for q in range(48):
                for amt in ((8,16) if q%4==0 else (16,)):
                    im,k,e=pose_source(name,view,q,amt)
                    neck=(source(name,view).width/2,154)
                    if view=='side':
                        body,far,near,_,_,neck=side_pose_layers(name,q/48,amt/16)
                        raw=compose_arm_depth(body,far,near)
                        # Verify independent pixel colors, including far-arm
                        # occlusion. Connected-pose cleanup is verified below.
                        depth=compare_depth(raw,body,far,near,waist=cfg['hem']-100)
                        hidden+=depth['hidden_pixels'];visible+=depth['visible_far_pixels'];front+=depth['foreground_near_pixels']
                    c=alpha_connected_fraction(im,neck)
                    assert c>=.999,(name,view,q,amt,c)
                    assert k>=.18,(name,view,q,amt,k)
                    assert e<.15,(name,view,q,amt,e)
                    conn=min(conn,c);quality=min(quality,k);max_contact=max(max_contact,e);count+=1
                if q%8==0:
                    r,x,y=sprite(name,view,300,'right',q,16);l,X,Y=sprite(name,view,300,'left',q,16)
                    if view=='side':assert ImageOps.mirror(r).tobytes()==l.tobytes() and x+X==r.width and y==Y
                    else:assert r.tobytes()==l.tobytes() and (x,y)==(X,Y)
                    mirrors+=1
            row=dict(pose_samples=count,minimum_connected_alpha=conn,min_joint_overlap_or_mesh_area=round(quality,4),max_kinematic_stance_error_px=round(max_contact,3),direction_checks=mirrors)
            if view=='side':
                assert hidden>0 and front>0
                row.update(far_hidden_pixels=hidden,far_visible_pixels=visible,near_foreground_pixels=front)
            result['views'][view]=row
        results[name]=result;print(name,json.dumps(result),flush=True)
    story=json.load(open(PROJECT_ROOT/'scripts/village-multi-view-walking-showcase.json'))
    report=registry().preflight(story)
    assert report['ready_to_render'],report
    return {'version':'0.4.18','characters':results,'total_pose_samples':sum(v['pose_samples'] for r in results.values() for v in r['views'].values()),'preflight_ready':True,'scene_count':len(story['scenes']),'limitations':['Neutral idle and free walking only.','Front/back use projected mesh; sari knees remain concealed.','Stance error is kinematic, not physical pixel tracking for the newly added five characters.','Same-art hidden limbs and covered fabrics are reconstructed; small cloth texture seams may remain.']}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    result=audit();a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(result,indent=2)+'\n')
