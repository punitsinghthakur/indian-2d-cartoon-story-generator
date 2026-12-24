"""Quality gate: sampled actual rendered walking silhouettes and contact targets."""
import argparse,json,math
from pathlib import Path
import numpy as np
from cartoon.rigs.stride_rig import PROFILES,source,pose_source,kinematics,foot_motion,STANCE
from cartoon.rigs.rigging import PAD,alpha_connected_fraction,farmer_kinematics,FARMER_ARMS,length,sub
from cartoon.story.walk_path import state,phase,cycle_ratio

def run():
    out={}
    for name,p in PROFILES.items():
        min_overlap=1.;max_contact=0.;min_conn=1.;count=0
        for amount in (2,5,9,13,16):
            for q in range(0,48,2):
                im,over,err=pose_source(name,q,amount);count+=1
                delta,legs,arms=kinematics(name,q/48,amount/16)
                conn=alpha_connected_fraction(im,(p['neck'][0]+delta[0],p['neck'][1]+delta[1]))
                min_conn=min(min_conn,conn);min_overlap=min(min_overlap,over);max_contact=max(max_contact,err)
                if conn<.99 or over<.14 or err>1.5:raise AssertionError(f'{name} phase {q} amount {amount}: conn {conn} overlap {over} error {err}')
                if not any(leg[2] for leg in legs):raise AssertionError('no stance foot')
        # In steady, horizontal full-stride travel, a stance target in world
        # space is constant (relative stride cancels body displacement).
        stride=p['stride'];errors=[]
        for i in range(1,59):
            q=i/100;dx,dy,_=foot_motion(q,stride,p['lift'])
            errors.append(abs((q*stride/STANCE+dx)-stride*.5))
        assert max(errors)<1e-8
        # A wrist-only animation can pass attachment tests. It cannot pass
        # this shoulder-range gate: measure each elbow relative to its actual
        # shoulder over a full cycle, and verify both upper-arm lengths.
        arm_samples=[kinematics(name,q/48,1.)[2] for q in range(48)]
        shoulder_ranges=[]
        for i,spec in enumerate(p['arms']):
            shoulder_y=spec['bones'][0][1]
            assert spec['cuff']-shoulder_y>=35, (name,'root is still at cuff')
            relative=[(pose[i][1][0]-pose[i][0][0],pose[i][2][0]-pose[i][0][0]) for pose in arm_samples]
            elbow_span=max(v[0] for v in relative)-min(v[0] for v in relative)
            wrist_span=max(v[1] for v in relative)-min(v[1] for v in relative)
            upper_length=length(sub(spec['bones'][1],spec['bones'][0]))
            upper_span=elbow_span/upper_length
            assert elbow_span>=.10*p['size'][1] and upper_span>=.65 and wrist_span>=elbow_span
            assert all(abs(length(sub(pose[i][1],pose[i][0]))-upper_length)<1e-6 for pose in arm_samples)
            shoulder_ranges.append({'side':'far' if i==0 else 'near','true_shoulder_to_cuff_px':spec['cuff']-shoulder_y,'elbow_travel_px':round(elbow_span,2),'wrist_travel_px':round(wrist_span,2),'elbow_travel_relative_to_upper_arm_length':round(upper_span,3)})
        assert (arm_samples[0][0][1][0]-arm_samples[0][0][0][0])*(arm_samples[0][1][1][0]-arm_samples[0][1][0][0])<0
        out[name]={'shoulder_swing':shoulder_ranges,'rendered_pose_checks':count,'min_connected_fraction':round(min_conn,6),'min_painted_joint_overlap':round(min_overlap,6),'max_stance_ik_error_source_pixels':round(max_contact,5),'ideal_steady_stance_contact_error_source_pixels':round(max(errors),7)}
    a={'asset':'char_father_modern','x':.73,'y':.48,'height':.105,'action':'walk','facing':'left','walk_path':{'start':.1,'end':.9,'points':[[.73,.48,.105],[.70,.57,.18],[.53,.74,.32],[.32,.95,.55]]}}
    n=0
    for w,h in ((640,360),(960,540),(1280,720),(1920,1080)):
        for dur in (4.,8.,16.):
            samples=[state(a,i*dur/100,dur,w,h) for i in range(101)]
            assert all(b['distance_heights']>=u['distance_heights']-1e-10 and b['height']>=u['height']-1e-10 for u,b in zip(samples,samples[1:]))
            assert samples[0]['action']==samples[-1]['action']=='idle'
            assert samples[0]['x']==.73 and abs(samples[-1]['x']-.32)<1e-9
            assert all(0<=q['x']<=1 and 0<=q['y']<=1 and 0<q['height']<=1 for q in samples)
            n+=len(samples)
    farmer_samples=[farmer_kinematics('walk',q/48,1.)[2] for q in range(48)]
    farmer={}
    for key,bones in FARMER_ARMS.items():
        elbows=[x[key][1][0]-x[key][0][0] for x in farmer_samples]
        span=max(elbows)-min(elbows);ratio=span/length(sub(bones[1],bones[0]))
        assert ratio>=.65
        farmer[key]={'elbow_travel_px':round(span,2),'elbow_travel_relative_to_upper_arm_length':round(ratio,3)}
    return {'status':'pass','rigs':out,'farmer_shoulder_swing':farmer,'trajectory_samples':n,'limitations':'Steady stance targets only; projected curved depth travel and eased transitions use an approximate 2D contact model, no multi-view camera reconstruction.'}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path);args=p.parse_args()
    r=run();s=json.dumps(r,indent=2);print(s)
    if args.report:args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(s+'\n')
