"""V0.4.15 independent measured shoulder walk QA (actual painted arm pixels)."""
from pathlib import Path
import argparse,json,math
import numpy as np
from PIL import ImageOps
from cartoon.rigs.village_shoulders import PROFILES,bones,pose
from cartoon.rigs.village_rig import cutout_depth_layers,pose_source,village_sprite,arm_joints,ART_SHA256,source
from cartoon.rigs.rigging import PAD,length,sub,alpha_connected_fraction
from qa.arm_depth_qa import compare_depth
from cartoon.rigs.posture import forward_point
from cartoon.rigs.village_rig import PROFILES as OLD_PROFILES

def audit(step=3):
    rows={}
    for name in PROFILES:
        ps=OLD_PROFILES[name];min_joint=1.;min_connection=1.;min_overlap=1.;max_error=0.;max_root_error=0.;hidden=0;front=0;outer=0;checks=0;mirrors=0
        elbow={}
        for side in ('left','right'):
            orig=bones(name,side)
            assert length(sub(orig[0],arm_joints(name,side)[0]))>=24, (name,side,'cuff pivot')
            path=[pose(name,q/36,1,side)[1] for q in range(0,36)]
            travel=max(length(sub(a,b)) for a in path for b in path); ratio=travel/length(sub(orig[1],orig[0]))
            assert ratio>=.45,(name,side,'insufficient elbow swing',ratio)
            elbow[side]={'elbow_travel_px':round(travel,2),'upper_arm_length_px':round(length(sub(orig[1],orig[0])),2),'travel_ratio':round(ratio,3)}
        for q in range(0,36,step):
            for amount in (6,12):
                args=(name,'walk',q,amount,0,0)
                body,far,near,overlap,area,_=cutout_depth_layers(*args)
                actual=pose_source(*args)[0]
                assert area>=.18
                conn=alpha_connected_fraction(actual,ps['neck'])
                assert conn>=.999,(name,q,amount,conn)
                min_connection=min(min_connection,conn);min_overlap=min(min_overlap,overlap)
                for side,layer in [('right',far),('left',near)]:
                    orig=bones(name,side);j=pose(name,q/36,amount/12,side)
                    max_root_error=max(max_root_error,length(sub(orig[0],j[0])))
                    max_error=max(max_error,*(abs(length(sub(orig[k+1],orig[k]))-length(sub(j[k+1],j[k]))) for k in (0,1)))
                    alpha=np.asarray(layer.getchannel('A'))
                    points=(j[0],((j[0][0]+j[1][0])/2,(j[0][1]+j[1][1])/2),j[1],((j[1][0]+j[2][0])/2,(j[1][1]+j[2][1])/2),j[2])
                    for x,y in points:
                        x,y=round(x+PAD),round(y+PAD);v=float(np.mean(alpha[y-3:y+4,x-3:x+4]>=128))
                        assert v>=.55,(name,side,q,amount,'missing painted upper/lower joint',v)
                        min_joint=min(min_joint,v)
                seed=tuple(round(v+PAD) for v in forward_point(name,ps['size'][1],'walk',amount,ps['neck']))
                for flip in (False,True):
                    layers=(actual,body,far,near)
                    a=(body.width-1-seed[0],seed[1]) if flip else seed
                    if flip:layers=tuple(ImageOps.mirror(z) for z in layers)
                    row=compare_depth(*layers,waist=ps['arm'][0][1]+30,cleanup_seed=a)
                    hidden+=row['hidden_pixels'];front+=row['foreground_near_pixels'];outer+=row['visible_far_pixels'];checks+=1
                if q%9==0 and amount==12:
                    r,x,y=village_sprite(name,350,'right','walk',q,amount,0,0)
                    l,X,Y=village_sprite(name,350,'left','walk',q,amount,0,0)
                    assert ImageOps.mirror(r).tobytes()==l.tobytes() and x+X==r.width and y==Y
                    mirrors+=1
        assert min_overlap>=.28 and max_error<1e-6 and max_root_error<1e-6
        assert min(hidden,front,outer)>0,(name,hidden,front,outer)
        row=dict(direction_poses=checks,production_mirrors=mirrors,elbow_swing=elbow,min_painted_joint_coverage=round(min_joint,5),min_shoulder_attachment=round(min_overlap,5),min_connected_alpha=round(min_connection,6),max_bone_error_px=round(max_error,8),max_root_error_px=round(max_root_error,8),hidden_far_pixels=hidden,visible_far_pixels=outer,foreground_near_pixels=front)
        rows[name]=row;print(name,json.dumps(row),flush=True)
    return {'status':'pass','characters':len(rows),'rigs':rows,'limits':'Free walking, single source view; measured lower-body gait is checked separately by village_gait_qa. Held props and non-walk actions retain existing cuff rig. Source artwork unchanged.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path);p.add_argument('--step',type=int,choices=(1,2,3,6,9),default=3);a=p.parse_args()
    r=audit(a.step);s=json.dumps(r,indent=2)+'\n';print(s,end='')
    if a.report:a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(s)
