"""Audit actual rendered pixels, including lower-body occlusion and mirroring."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import ImageOps
from stride_rig import PROFILES,depth_layers,pose_source,sprite
from rigging import PAD,farmer_depth_layers,farmer_pose,rig_sprite

def compare_depth(actual,body,far,near,foreground=(),waist=0):
    """Independent RGB assertions, not just a check of layer naming/order.

    Only compare strongly opaque interiors and disjoint layers. At the
    antialiased contour, normal source-over correctly preserves edge coverage.
    """
    b,f,n,o=map(np.asarray,(body,far,near,actual))
    fg=np.zeros(b.shape[:2],dtype=bool)
    for layer in foreground:fg|=np.asarray(layer)[:,:,3]>0
    overlap=(b[:,:,3]>=250)&(f[:,:,3]>=200)&(n[:,:,3]==0)&~fg
    lower=overlap.copy();lower[:PAD+waist]=False
    outer=(b[:,:,3]==0)&(f[:,:,3]>=200)&(n[:,:,3]==0)&~fg
    front=(b[:,:,3]>=250)&(n[:,:,3]>=250)&~fg
    def check(mask,expected,label,tolerance):
        if not mask.any():return 0
        error=int(np.max(np.abs(o[mask].astype('int16')-expected[mask].astype('int16'))))
        if error>tolerance:raise AssertionError(f'{label}: pixel error {error}, allowed {tolerance}')
        return error
    errors=[check(overlap,b,'far arm bleeding through body',5),
            check(outer,f,'visible far arm damaged',0),
            check(front,n,'near arm hidden behind body',5)]
    # Count meaningful color differences: a test must actually exercise an
    # occlusion, rather than compare two identically colored layers.
    different=np.max(np.abs(b[:,:,:3].astype('int16')-f[:,:,:3].astype('int16')),axis=2)>25
    return dict(hidden_pixels=int((overlap&different).sum()),
                hidden_lower_body_pixels=int((lower&different).sum()),
                visible_far_pixels=int(outer.sum()),foreground_near_pixels=int(front.sum()),
                max_channel_error=max(errors))

def run():
    results={}
    for name in (*PROFILES,'farmer'):
        sums=dict(hidden_pixels=0,hidden_lower_body_pixels=0,visible_far_pixels=0,foreground_near_pixels=0)
        worst=cases=mirrors=0
        for q in range(0,48,2):
            for amt in (8,16):
                if name=='farmer':
                    body,far,near,fg=farmer_depth_layers('walk',q/48,amt/16,0,False,'neutral')
                    actual,_=farmer_pose('walk',q/48,amt/16,0,False,'neutral')
                    waist=250
                else:
                    body,far,near,*_=depth_layers(name,q,amt)
                    actual,*_=pose_source(name,q,amt)
                    fg=();waist=243 if name=='char_teen_boy' else 207
                for facing in ('right','left'):
                    inputs=(actual,body,far,near)
                    if facing=='left':
                        inputs=tuple(ImageOps.mirror(x) for x in inputs)
                        overlays=tuple(ImageOps.mirror(x) for x in fg)
                    else:overlays=fg
                    row=compare_depth(*inputs,overlays,waist)
                    for key in sums:sums[key]+=row[key]
                    worst=max(worst,row['max_channel_error']);cases+=1
                # Actual production sprite mirrors the already composited
                # image, so flipping direction cannot swap near/far depth.
                if q%12==0 and amt==16:
                    if name=='farmer':
                        # rig_sprite quantizes its phase/amount to 36/12.
                        s=lambda facing:rig_sprite('farmer',350,facing,'walk',round(q*36/48),12,0,0,'neutral')
                    else:s=lambda facing:sprite(name,350,facing,q,amt)
                    right,rx,ry=s('right');left,lx,ly=s('left')
                    assert ImageOps.mirror(right).tobytes()==left.tobytes()
                    assert rx+lx==right.width and ry==ly
                    mirrors+=1
        assert all(v>0 for v in sums.values()),(name,sums)
        results[name]={'checked_direction_poses':cases,'production_mirror_checks':mirrors,**sums,'max_channel_error':worst}
    return {'status':'pass','rigs':results,'limitation':'Measured separated-arm rigs only; legacy continuous mesh and cuff rigs need separate depth registration.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path);args=p.parse_args()
    result=json.dumps(run(),indent=2)+'\n';print(result,end='')
    if args.report:args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(result)
