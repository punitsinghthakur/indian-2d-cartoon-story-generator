"""CI gate for the V0.4.8 royal people mesh and ritual flame motion."""
import argparse,json
from pathlib import Path
from cartoon.catalog.asset_registry import registry,write_json
from cartoon.rigs.royal_rig_profiles import ROYAL_HUMANS
from cartoon.rigs.village_rig import capabilities,pose_source,arm_joints,arm_pose,gait_offsets,expressions
from cartoon.scene.ritual_prop_motion import PROFILES,source as flame_source,pose as flame_pose
from PIL import ImageChops
from cartoon.rigs.rigging import alpha_connected_fraction,length,sub

def check_canvas(im,name):
    box=im.getchannel('A').point(lambda v:255 if v>=24 else 0).getbbox()
    if not box or min(box[0],box[1],im.width-box[2],im.height-box[3])<2:raise ValueError(f'{name}: clipped or empty pose')

def audit(step=3):
    if not 1<=step<=9:raise ValueError('step outside 1..9')
    reg=registry();rows=[]
    for name,p in ROYAL_HUMANS.items():
        if reg.inspect(name)['status']!='ready':raise ValueError(f'{name}: art not ready')
        cases=0;area_min=coverage_min=conn_min=1.;bone_max=root_max=0.
        for act in sorted(capabilities(name)):
            for phase,amt in [(0,0)]+[(q,a) for q in range(0,36,step) for a in (6,12)]:
                im,cov,area,_=pose_source(name,act,phase,amt,5 if act=='talk' else 0,4 if phase==0 else 0)
                conn=alpha_connected_fraction(im,p['neck']);check_canvas(im,name)
                if cov<.60 or conn<.9975 or area<.28:raise ValueError(f'{name}: {act} bad pose {phase=} {amt=} {cov=} {conn=} {area=}')
                for side in ('left','right'):
                    src=arm_joints(name,side);dst=arm_pose(name,act,phase/36,amt/12,side)
                    root_max=max(root_max,length(sub(src[0],dst[0])))
                    bone_max=max(bone_max,*(abs(length(sub(src[i+1],src[i]))-length(sub(dst[i+1],dst[i]))) for i in (0,1)))
                if act=='walk' and min(abs(y) for _,y in gait_offsets(p,phase/36,amt/12))>1e-7:raise ValueError(f'{name}: no planted foot')
                cases+=1;area_min=min(area_min,area);coverage_min=min(coverage_min,cov);conn_min=min(conn_min,conn)
        for expression in expressions(name):
            for mouth in (0,3,6):
                im,cov,area,_=pose_source(name,'talk',9,12,mouth,0,expression);check_canvas(im,name)
                conn=alpha_connected_fraction(im,p['neck'])
                if cov<.60 or conn<.9975 or area<.28:raise ValueError(f'{name}: expression failed')
                cases+=1;area_min=min(area_min,area);coverage_min=min(coverage_min,cov);conn_min=min(conn_min,conn)
        if bone_max>1e-6 or root_max>1e-6:raise ValueError(f'{name}: target chain drift')
        row={'id':name,'kind':'human_continuous_mesh','pose_cases':cases,'min_mesh_area':round(area_min,6),'min_painted_joint_coverage':round(coverage_min,6),'min_connected_alpha':round(conn_min,6),'max_target_bone_error_px':round(bone_max,8),'max_target_root_error_px':round(root_max,8)}
        rows.append(row);print(json.dumps(row),flush=True)
    for name,(_,size,cx,base,radius,_) in PROFILES.items():
        if reg.inspect(name)['status']!='ready':raise ValueError(f'{name}: art not ready')
        original=flame_source(name);area_min=1.;changed=0
        for q in range(36):
            im,area=flame_pose(name,q)
            if im.size!=size or im.crop((0,base,size[0],size[1])).tobytes()!=original.crop((0,base,size[0],size[1])).tobytes():raise ValueError(f'{name}: lamp base moved')
            for l,r in ((0,cx-radius),(cx+radius,size[0])):
                if im.crop((l,0,r,base)).tobytes()!=original.crop((l,0,r,base)).tobytes():raise ValueError(f'{name}: unexpected prop motion')
            if im.tobytes()!=original.tobytes():changed+=1
            area_min=min(area_min,area)
        if changed<30 or area_min<.75:raise ValueError(f'{name}: invalid flicker')
        row={'id':name,'kind':'local_flame_flicker','pose_cases':36,'unchanged_base':True,'min_mesh_area':round(area_min,6),'changed_frames':changed}
        rows.append(row);print(json.dumps(row),flush=True)
    return {'status':'passed','profile_count':len(rows),'pose_cases':sum(r['pose_cases'] for r in rows),'profiles':rows,'limits':'Single-view continuous deformation; robes use hem sway; target chain metrics not exact painted bones; no grip, run or seated poses. Light flicker moves only the registered upper flame region; deity figures remain static; speech motion is amplitude-linked, not phoneme visemes.'}

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--report',type=Path);a.add_argument('--phase-step',type=int,default=3);args=a.parse_args()
    result=audit(args.phase_step)
    if args.report:write_json(args.report,result)
    print(json.dumps(result,indent=2),flush=True)
