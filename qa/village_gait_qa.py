"""Verify actual painted stance footwear against source patches and distance clock."""
import argparse,json,math
from pathlib import Path
import numpy as np
from cartoon.rigs.village_gait import PROFILES,feet,forward_point,cycle_ratio,STANCE
from cartoon.rigs.village_rig import PROFILES as OLD,source,body_mesh,pose_source,gait_offsets
from cartoon.rigs.village_shoulders import pose
from cartoon.rigs.rigging import PAD,alpha_connected_fraction

def track(source_array,frame,point,prediction,search=6):
    """Find original 7x7 shoe texture within a small measured search region."""
    x,y=point;r=3
    sample=source_array[y-r:y+r+1,x-r:x+r+1].astype(float)
    img=np.asarray(frame).astype(float);px,py=map(round,prediction)
    best=(float('inf'),None,None)
    for Y in range(py-search,py+search+1):
        for X in range(px-search,px+search+1):
            patch=img[Y+PAD-r:Y+PAD+r+1,X+PAD-r:X+PAD+r+1]
            if patch.shape!=sample.shape:continue
            score=float(np.mean(np.abs(sample-patch)))
            if score<best[0]:best=(score,X,Y)
    return best

def audit():
    results={}
    for name,p in PROFILES.items():
        original=source(name);ar=np.asarray(original);H=original.height
        new_range=[];old_range=[];quality=[];errors=[];vertical=[];swing=[];pose_count=0;min_area=1.;corr=[]
        for side,point in enumerate(p[9]):
            # Real production sprite (before output resizing), not merely
            # a target curve. Quantized production clock: 36 phase bins.
            observed=[];prior=[];ys=[]
            for n in range(-36,37):
                phase=n/36
                q=phase-.10+(.5 if side==0 else 0)
                if .05<=q<=.55:
                    expected=forward_point(name,phase,1.,point)
                    im,_,area,_=pose_source(name,'walk',n%36,12,0,0)
                    min_area=min(min_area,area);pose_count+=1
                    score,X,Y=track(ar,im,point,expected)
                    quality.append(score);errors.append(math.hypot(X-expected[0],Y-expected[1]))
                    observed.append(X+phase*cycle_ratio(name,H)*H);ys.append(Y)
                old_q=phase+(0 if side==0 else .5)
                if .05<=old_q<=.55:
                    dx,dy=gait_offsets(OLD[name],phase,1)[side]
                    im,_=body_mesh(original,name,'walk',phase,1)
                    score,X,Y=track(ar,im,point,(point[0]+dx,point[1]+dy),search=8)
                    prior.append(X+phase*max(.12,OLD[name]['legs'][3]/H/.60)*H)
            new_range.append(float(np.ptp(observed)));old_range.append(float(np.ptp(prior)))
            vertical.append(float(np.ptp(ys)))
            # Verify the lower silhouette actually lifts its tracked shoe.
            q=.8;phase=(q+.10-(.5 if side==0 else 0))%1
            qidx=round(36*phase)%36
            im,*_=pose_source(name,'walk',qidx,12,0,0)
            exp=forward_point(name,qidx/36,1.,point);score,X,Y=track(ar,im,point,exp)
            swing.append(point[1]-Y)
            arm_side='left' if side==0 else 'right'
            xs=[feet(name,j/36)[side][0] for j in range(36)]
            wrists=[pose(name,j/36,1.,arm_side)[2][0] for j in range(36)]
            corr.append(float(np.corrcoef(xs,wrists)[0,1]))
        assert max(new_range)<=3.2,(name,'stance drift',new_range)
        assert sum(new_range)<sum(old_range),(name,'no improvement',new_range,old_range)
        assert max(quality)<38 and max(errors)<=4.5,(name,'actual source shoe match',max(quality),max(errors))
        assert max(vertical)<=2 and min(swing)>=p[6]*.55,(name,'stance/swing height',vertical,swing)
        assert max(corr)<-.2,(name,'arm leg coordination',corr)
        assert min_area>=.18
        row={'painted_stance_samples':pose_count,'new_stance_drift_source_px':new_range,'previous_stance_drift_source_px':old_range,'max_stance_vertical_range_px':max(vertical),'swing_clearance_px':swing,'max_shoe_patch_mae_0_255':round(max(quality),3),'max_shoe_tracking_error_px':round(max(errors),3),'arm_foot_x_correlation':list(map(lambda v:round(v,3),corr)),'min_mesh_area':round(min_area,5),'visible_knee_arc':p[-1]}
        results[name]=row;print(name,row,flush=True)
    return {'status':'passed','characters':results,'scope':'Steady horizontal walk at original scale and full motion amount. Projected sole reference points measured from rendered shoe pixels. Direction mirror and attachment covered by existing regression suite; curved depth paths, start/stop ramps and hidden knees are approximate.'}

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--report',type=Path);a=ap.parse_args()
    res=audit()
    if a.report:a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(res,indent=2)+'\n')
