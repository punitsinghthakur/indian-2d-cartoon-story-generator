"""Audit actual rendered pixels, including lower-body occlusion and mirroring."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import ImageOps,Image,ImageDraw
from cartoon.rigs.stride_rig import PROFILES,depth_layers,pose_source,sprite
from cartoon.rigs.rigging import PAD,farmer_depth_layers,farmer_pose,rig_sprite

def compare_depth(actual,body,far,near,foreground=(),waist=0,cleanup_seed=None):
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
    # Some older cutout rigs remove negligible disconnected source-art
    # fringes. Independently derive the connected silhouette from union
    # alpha; NEVER excuse an error on that connected opaque silhouette.
    if cleanup_seed is not None:
        # Alpha union is independent of color priority. Use the exact
        # raster library's integer source-over rounding for connectivity.
        alpha=Image.alpha_composite(Image.alpha_composite(far,body),near).getchannel('A')
        mask=alpha.point(lambda a:255 if a>=128 else 0)
        total=mask.histogram()[255]
        assert mask.getpixel(cleanup_seed)==255
        ImageDraw.floodfill(mask,cleanup_seed,128,thresh=0)
        keep=np.asarray(mask)==128
        assert keep.sum()/total>=.9975
        overlap&=keep;lower&=keep;outer&=keep;front&=keep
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
    return {'status':'pass','rigs':results,'limitation':'Measured separated-arm rigs only; continuous meshes require separate depth registration.'}

def run_village():
    from cartoon.rigs.village_rig import PROFILES,ARM_DEPTH_SIDES,cutout_depth_layers,pose_source,village_sprite
    from cartoon.rigs.posture import forward_point
    results={}
    assert set(ARM_DEPTH_SIDES)==set(PROFILES)
    for name,p in PROFILES.items():
        sums=dict(hidden_pixels=0,hidden_lower_body_pixels=0,visible_far_pixels=0,foreground_near_pixels=0)
        worst=cases=mirrors=0
        # Walk full/half cycles plus authored non-walk actions with both hands,
        # including hold, give/pick and seated variants where supported.
        from cartoon.rigs.village_rig import capabilities
        variants=[('walk',q,amt,()) for q in range(0,36,3) for amt in (6,12)]
        variants += [(action,q,12,held) for action in sorted(capabilities(name)-{'walk'}) for q in (0,9,27) for held in ((),('right',),('left',))]
        for action,q,amt,held in variants:
            args=(name,action,q,amt,0,0,'neutral',held)
            body,far,near,*_=cutout_depth_layers(*args)
            actual,*_=pose_source(*args)
            seed=tuple(round(v+PAD) for v in forward_point(name,p['size'][1],action,amt,p['neck']))
            for facing in ('right','left'):
                inputs=(actual,body,far,near)
                if facing=='left':
                    inputs=tuple(ImageOps.mirror(x) for x in inputs)
                    anchor=(body.width-1-seed[0],seed[1])
                else:anchor=seed
                row=compare_depth(*inputs,waist=p['arm'][0][1]+30,cleanup_seed=anchor)
                for key in sums:sums[key]+=row[key]
                worst=max(worst,row['max_channel_error']);cases+=1
            if action=='walk' and q%9==0 and amt==12:
                def sp(facing):return village_sprite(name,350,facing,action,q,amt,0,0,'neutral',held)
                right,rx,ry=sp('right');left,lx,ly=sp('left')
                assert ImageOps.mirror(right).tobytes()==left.tobytes()
                assert rx+lx==right.width and ry==ly
                mirrors+=1
        assert all(v>0 for v in sums.values()),(name,sums)
        results[name]={'checked_direction_poses':cases,'production_mirror_checks':mirrors,**sums,'max_channel_error':worst}
        print(f'{name}: {cases} village depth checks passed',flush=True)
    return {'status':'pass','rigs':results,'limitation':'Six village shoulder layers for free walking; held/nonwalk modes retain cuff cutouts. Continuous mesh characters are not depth-separated; single-view source only.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path);p.add_argument('--village',action='store_true');args=p.parse_args()
    result=json.dumps(run_village() if args.village else run(),indent=2)+'\n';print(result,end='')
    if args.report:args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(result)
