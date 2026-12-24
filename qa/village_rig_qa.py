"""Mandatory second quality gate for V0.4.4 village rigs (source pixels)."""
import argparse
import json
from pathlib import Path
from cartoon.catalog.asset_registry import registry,write_json
from cartoon.rigs.village_rig import PROFILES,capabilities,pose_source,gait_offsets,arm_pose,postured_arm_pose,arm_joints,grip_socket,expressions
from cartoon.rigs.posture import POSTURE_ACTIONS,forward_point
from cartoon.rigs.rigging import length,sub,alpha_connected_fraction,PAD

def audit(phase_step=3):
    if not 1<=phase_step<=9:raise ValueError('phase step must be 1..9')
    rows=[];total=0;minimum_overlap=1.;minimum_area=1.;min_connected=1.;max_bone=0.;max_root=0.
    for name,p in PROFILES.items():
        if registry().inspect(name)['status']!='ready':raise ValueError(f'{name}: registered art not ready')
        count=0;overlap_min=1.;area_min=1.;conn_min=1.;bone_max=0.;root_max=0.
        for action in sorted(capabilities(name)):
            # Complete cycle at half/full pose weight, zero pose once per action.
            variants=[(0,a) for a in range(13)] if action in POSTURE_ACTIONS or action=='give' else [(0,0)]+[(q,a) for q in range(0,36,phase_step) for a in (6,12)]
            for phase,amount in variants:
                img,overlap,area,dst=pose_source(name,action,phase,amount,5 if action=='talk' else 0,4 if phase==0 else 0)
                bone=root=0.
                for side in ('left','right'):
                    if action=='walk' and amount:
                        from cartoon.rigs.village_shoulders import bones,pose
                        o=bones(name,side);j=pose(name,phase/36,amount/12,side)
                    else:
                        o=arm_joints(name,side);j=postured_arm_pose(name,action,phase/36,amount/12,side)
                    bone=max(bone,*(abs(length(sub(j[k+1],j[k]))-length(sub(o[k+1],o[k]))) for k in (0,1)))
                    root=max(root,length(sub(j[0],forward_point(name,p['size'][1],action,amount,o[0]))))
                conn=alpha_connected_fraction(img,forward_point(name,p['size'][1],action,amount,p['neck']))
                if bone>1e-6 or root>1e-6 or conn<.999 or overlap<.28 or area<.18:raise ValueError(f'{name}: failed {action} {phase=} {amount=}: {bone=} {root=} {conn=} {overlap=} {area=}')
                if action=='walk' and min(abs(y) for _,y in gait_offsets(p,phase/36,amount/12))>1e-6:raise ValueError(f'{name}: no planted source foot')
                box=img.getchannel('A').getbbox();
                if not box or min(box[0],box[1],img.width-box[2],img.height-box[3])<2:raise ValueError(f'{name}: clipped pose')
                count+=1;overlap_min=min(overlap_min,overlap);area_min=min(area_min,area);conn_min=min(conn_min,conn);bone_max=max(bone_max,bone);root_max=max(root_max,root)
        # Hold the bucket on either/both hands during normal acting, including
        # mirror and actual palm opacity rather than only a mathematical point.
        for held in (('left',),('right',),('left','right')):
            for action in sorted(capabilities(name)):
                for phase in ((0,) if action in POSTURE_ACTIONS or action=='give' else (0,9,18,27)):
                    im,overlap,area,_=pose_source(name,action,phase,12,0,0,held=held)
                    for side in held:
                        xy=grip_socket(name,p['size'][1],'right',action,phase,12,side,held)
                        if im.getpixel(xy)[3]<128:raise ValueError(f'{name}: missing palm at {side} grip')
                    count+=1;overlap_min=min(overlap_min,overlap);area_min=min(area_min,area);conn_min=min(conn_min,alpha_connected_fraction(im,forward_point(name,p['size'][1],action,12,p['neck'])))
        for exp in expressions(name)-{'neutral'}:
            for mouth in (0,3,6):
                im,ov,area,_=pose_source(name,'talk',9,12,mouth,0,exp)
                conn=alpha_connected_fraction(im,p['neck'])
                if conn<.999 or ov<.28 or area<.18:raise ValueError(f'{name}: invalid expression')
                count+=1;conn_min=min(conn_min,conn);area_min=min(area_min,area);overlap_min=min(overlap_min,ov)
        row={'id':name,'actions':sorted(capabilities(name)),'pose_cases':count,'min_cuff_alpha_overlap':round(overlap_min,6),'min_mesh_area':round(area_min,6),'min_connected_alpha':round(conn_min,6),'max_bone_length_error_px':round(bone_max,8),'max_cuff_anchor_error_px':round(root_max,8)};rows.append(row);print(json.dumps(row),flush=True)
        total+=count;minimum_overlap=min(minimum_overlap,overlap_min);minimum_area=min(minimum_area,area_min);min_connected=min(min_connected,conn_min);max_bone=max(max_bone,bone_max);max_root=max(max_root,root_max)
    return {'status':'passed','rigs':len(rows),'arms':2*len(rows),'pose_cases':total,'phase_step':phase_step,'min_cuff_alpha_overlap':round(minimum_overlap,6),'min_mesh_area':round(minimum_area,6),'min_connected_alpha':round(min_connected,6),'max_bone_length_error_px':round(max_bone,8),'max_cuff_anchor_error_px':round(max_root,8),'profiles':rows,'limits':'Single-view full-shoulder walk, legacy cuff for held/nonwalk actions, bounded lower-body mesh; source foot stance is not world-space IK. Aesthetic review remains required.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path);p.add_argument('--phase-step',type=int,default=3);a=p.parse_args();r=audit(a.phase_step)
    if a.report:write_json(a.report,r)
    print(json.dumps(r,indent=2),flush=True)
