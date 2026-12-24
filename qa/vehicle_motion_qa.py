"""Source-pixel and travel checks for reviewed vehicles, without model or API."""
import argparse,json
from pathlib import Path
import numpy as np
from cartoon.scene.vehicle_motion import PROFILES, source,pose,position,sprite
from PIL import Image, ImageOps
from cartoon.catalog.asset_registry import registry

def run():
    report={}
    for name,(_,_,wheels,_) in PROFILES.items():
        im=source(name);a=np.asarray(im);yy,xx=np.indices(a.shape[:2])
        mask=np.zeros(a.shape[:2],dtype=bool)
        for cx,cy,r,_ in wheels:
            disk=(xx-cx)**2+(yy-cy)**2<=r*r
            # Hub interior must remain opaque, not include holes or wheel edges.
            if np.min(a[:,:,3][(xx-cx)**2+(yy-cy)**2<=(r-3)**2])<235:raise AssertionError(f'{name}: unsafe hub selection')
            mask|=((abs(xx-cx)<=r)&(abs(yy-cy)<=r))
        frames=0;changed=0
        for phase in range(72):
            out=np.asarray(pose(name,(phase,)*len(wheels)))
            assert np.array_equal(a[:,:,3],out[:,:,3]),name
            assert np.array_equal(a[~mask],out[~mask]),name
            changed+=int(not np.array_equal(a,out))
            frames+=1
        if wheels:assert changed>=60,name
        else:assert changed==0,name
        for x0,x1 in ((.12,.88),(.88,.12)):
            item={'x':x0,'motion':{'end_x':x1,'start':.1,'end':.9}}
            for dur in (3.,8.,45.):
                assert position(item,0,dur)[0]==x0
                assert abs(position(item,dur,dur)[0]-x1)<1e-9
                xs=[position(item,t*dur/100,dur)[0] for t in range(101)]
                assert all((b-a)*(x1-x0)>=-1e-9 for a,b in zip(xs,xs[1:]))
                assert position(item,dur*.5,dur)[2]==('right' if x1>x0 else 'left')
        for h in (60,140,240):
            s=sprite(name,h,'right',240)
            assert s.height==h
            assert np.array_equal(np.asarray(ImageOps.mirror(s)),np.asarray(sprite(name,h,'left',240)))
        report[name]={'phase_checks':frames,'changed_phases':changed,'protected_alpha':True,'protected_body':True,'wheel_hubs':len(wheels),'travel_checks':606,'sizes_checked':3}
    return {'status':'pass','vehicles':report,'source_phase_checks':sum(v['phase_checks'] for v in report.values())}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path);args=p.parse_args()
    report=run();text=json.dumps(report,indent=2)
    if args.report:args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(text+'\n')
    print(text)
