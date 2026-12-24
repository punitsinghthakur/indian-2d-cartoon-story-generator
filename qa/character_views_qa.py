"""Actual pixels, source-pinned view selection and projected stance checks."""
from cartoon.paths import PROJECT_ROOT
import argparse,json,math
from pathlib import Path
import numpy as np
from PIL import ImageOps
from cartoon.views.character_views import (source,pose_source,sprite,side_depth_layers,side_kinematics,side_layers,depth_foot_offsets,select_view,phase_from_path,PROFILES,VIEWS,STRIDE,STANCE,DEPTH_FACTOR,SIDE_LEG,SIDE_ARM,SIDE_NECK,validate_assets)
from cartoon.rigs.rigging import alpha_connected_fraction,add,sub,length
from qa.arm_depth_qa import compare_depth
from qa.village_gait_qa import track
from cartoon.story.walk_path import state
NAME='char_kid_boy'
def audit():
    validate_assets(NAME)
    results={}
    for view in VIEWS:
        ar=np.asarray(source(NAME,view));min_conn=1.;min_quality=1.;max_contact=0.;rows=0;mirrors=0
        for phase in range(48):
            for amount in (8,16) if phase%2==0 else (16,):
                im,quality,error=pose_source(NAME,view,phase,amount)
                neck=add(SIDE_NECK,side_kinematics(phase/48,amount/16)[0]) if view=='side' else (source(NAME,view).width/2,154)
                conn=alpha_connected_fraction(im,neck)
                assert conn>=.999,(view,phase,amount,conn)
                min_conn=min(conn,min_conn);min_quality=min(quality,min_quality);max_contact=max(error,max_contact);rows+=1
            if phase%8==0:
                r,x,y=sprite(NAME,view,340 if view=='side' else 320,'right',phase,16)
                l,X,Y=sprite(NAME,view,340 if view=='side' else 320,'left',phase,16)
                if view=='side':assert ImageOps.mirror(r).tobytes()==l.tobytes() and x+X==r.width and y==Y
                else:assert r.tobytes()==l.tobytes() and x==X and y==Y
                mirrors+=1
        row={'rendered_poses':rows,'min_connected_alpha':round(min_conn,6),'min_quality':round(min_quality,6),'mirror_or_symmetric_view_checks':mirrors,'max_ik_stance_target_error_px':round(max_contact,6)}
        assert max_contact<.15,(view,max_contact)
        if view=='side':
            drift=[];errors=[];shoe_mae=[];hidden=visible=foreground=0
            point=(119,468)
            for n in range(-24,24):
                q=n/48+.5
                if not .04<q<.56:continue
                leg,target,stance=side_kinematics(n/48,1.)[1][1]
                assert stance
                expected=add(point,sub(leg[2],SIDE_LEG[2]))
                im=pose_source(NAME,view,n%48,16)[0]
                score,X,Y=track(ar,im,point,expected,search=4)
                errors.append(math.dist((X,Y),expected));shoe_mae.append(score)
                drift.append(X+n/48*STRIDE/STANCE)
            for ph in range(0,48,8):
                im=pose_source(NAME,'side',ph,16)[0];body,far,near,_,_=side_depth_layers(NAME,ph,16)
                delta,legs,arms=side_kinematics(ph/48,1.)
                for points,original in [(x[0],SIDE_LEG) for x in legs]+[(x,SIDE_ARM) for x in arms]:
                    for k in (0,1):assert abs(length(sub(points[k+1],points[k]))-length(sub(original[k+1],original[k])))<1e-5
                from cartoon.rigs.rigging import PAD
                seed=tuple(round(v+PAD) for v in add(SIDE_NECK,delta))
                d=compare_depth(im,body,far,near,waist=255,cleanup_seed=seed)
                hidden+=d['hidden_pixels'];visible+=d['visible_far_pixels'];foreground+=d['foreground_near_pixels']
            assert max(errors)<3 and np.ptp(drift)<2.5 and max(shoe_mae)<28,(view,max(errors),np.ptp(drift),max(shoe_mae))
            assert min(hidden,visible,foreground)>0
            shorts=np.asarray(side_layers(NAME)[2]).astype(int);r,g,b=shorts[:,:,0],shorts[:,:,1],shorts[:,:,2]
            warm=((r>g+15)&(g>b+8)&(shorts[:,:,3]>120))[300:350]
            assert np.sum(warm)==0,'ghost hand visible below waistband'
            row.update(painted_stance_samples=len(drift),max_painted_shoe_tracking_error_px=round(max(errors),3),stance_world_x_range_px=round(float(np.ptp(drift)),3),max_source_patch_mae=round(max(shoe_mae),3),actual_far_hidden_pixels=hidden,actual_far_visible_pixels=visible,actual_near_foreground_pixels=foreground,ghost_hand_skin_pixels=int(np.sum(warm)))
        else:
            direction=1 if view=='front' else -1
            refs=((47,466),(145 if view=='back' else 147,466))
            drift=[];errors=[];mae=[]
            for side,point in enumerate(refs):
                obs=[]
                for n in range(-24,48):
                    q=n/48+side*.5
                    if not .04<q<.56:continue
                    dy,stance=depth_foot_offsets(view,n/48,1.)[side]
                    assert stance
                    expected=(point[0],point[1]+dy)
                    im=pose_source(NAME,view,n%48,16)[0]
                    score,X,Y=track(ar,im,point,expected,search=4)
                    errors.append(math.dist((X,Y),expected));mae.append(score)
                    obs.append(Y+direction*n/48*STRIDE/DEPTH_FACTOR/STANCE)
                drift.append(float(np.ptp(obs)))
            assert max(errors)<3 and max(drift)<2.5 and max(mae)<30,(view,max(errors),drift,max(mae))
            row.update(painted_stance_samples=len(errors),max_painted_shoe_tracking_error_px=round(max(errors),3),projected_stance_world_y_range_px=list(map(lambda x:round(x,3),drift)),max_source_patch_mae=round(max(mae),3))
        results[view]=row;print(view,row,flush=True)
    # Deterministic view changes with path heading and no front/back mirroring.
    showcase=json.loads((PROJECT_ROOT/'scripts/multi-view-walking-showcase.json').read_text())
    a=showcase['scenes'][3]['actors'][0]
    sequence=[]
    for i in range(241):
        v=select_view({**a,'_walk_state':state(a,i/24,10,1280,720)})[0]
        if not sequence or v!=sequence[-1]:sequence.append(v)
    assert sequence==['front','side','back'],sequence
    return {'status':'pass','character':NAME,'views':results,'automatic_route_sequence':sequence,'limits':'Single true-profile IK using reconstructed far limb; front/rear use projected depth mesh, not full 3D IK. Pixel drift checks exclude speed ramps and changing scale. View switching is discrete.'}
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--report',type=Path);a=ap.parse_args();r=audit()
    if a.report:a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(r,indent=2)+'\n')
