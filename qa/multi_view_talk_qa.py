"""Audit mouths in every turnaround view on real composited poses."""
from cartoon.paths import PROJECT_ROOT
import argparse,json
from pathlib import Path
import numpy as np
from PIL import ImageOps
from cartoon.catalog.asset_registry import registry
from cartoon.views.character_views import PROFILES,VIEWS,head_delta,neck_point,pose_source,sprite,talking_source
from cartoon.voice.lipsync import line_shape,phrases,timeline
from cartoon.rigs.rigging import PAD,add,alpha_connected_fraction
from cartoon.views.view_faces import FACES,NOD_STEPS,OPEN_STEPS,TILT_STEPS,WIDTH_STEPS

SHAPES=[(o,w) for o in range(0,OPEN_STEPS+1,2) for w in (-WIDTH_STEPS,-1,0,WIDTH_STEPS)]
POSES=[(0,0),(0,16),(6,16),(12,16),(19,16),(31,16),(41,8)]

def audit_faces():
    rows={}
    for name in PROFILES:
        rows[name]={}
        for view in VIEWS:
            count=0;conn=1.
            for phase,amount in POSES:
                posed=np.asarray(pose_source(name,view,phase,amount)[0]);dx,dy=head_delta(name,view,phase,amount)
                neck=add(neck_point(name,view),(dx,dy))
                for mouth in SHAPES if view!='back' else [None]:
                    im=talking_source(name,view,phase,amount,mouth);out=np.asarray(im)
                    changed=np.abs(out.astype(int)-posed.astype(int)).max(2)>6;ys,xs=np.nonzero(changed)
                    if view=='back':assert not changed.any(),(name,'rear view must not gain a mouth')
                    else:
                        x0,y0,x1,y1=FACES[view][name]['box']
                        # Nothing outside the box; no seam on its border.
                        assert len(xs) and xs.min()>=x0+PAD+dx and xs.max()<=x1+PAD+dx-1 and ys.min()>=y0+PAD+dy and ys.max()<=y1+PAD+dy-1,(name,view,phase,mouth,xs.min()-PAD,xs.max()-PAD,ys.min()-PAD,ys.max()-PAD)
                    c=alpha_connected_fraction(im,neck);assert c>=.999,(name,view,phase,mouth,c);conn=min(conn,c);count+=1
            for head in ((TILT_STEPS,0),(-TILT_STEPS,NOD_STEPS),(0,NOD_STEPS)):
                im=talking_source(name,view,0,0,None if view=='back' else (6,0),head)
                c=alpha_connected_fraction(im,neck_point(name,view));assert c>=.999,(name,view,head,c)
                # Feet and hands do not move with the head.
                low=PAD+300;assert np.array_equal(np.asarray(im)[low:],np.asarray(pose_source(name,view,0,0)[0])[low:]);count+=1
            r,x,y=sprite(name,view,300,'right',6,16,None if view=='back' else (6,0),(2,1));l,X,Y=sprite(name,view,300,'left',6,16,None if view=='back' else (6,0),(2,1))
            if view=='side':assert ImageOps.mirror(r).tobytes()==l.tobytes() and x+X==r.width and y==Y
            rows[name][view]={'samples':count,'minimum_connected_alpha':round(conn,5)}
        print(name,rows[name],flush=True)
    return rows

def audit_timing():
    """Constant voice with one clear pause at the comma."""
    text='पापा आओ, मामी बोली';env=(.8,)*25+(0.,)*6+(.8,)*25
    marks=timeline(text,env,25);line={'start':0.,'end':len(env)/25,'envelope':env,'hz':25,'text':text}
    assert all(a<b for a,b,_,_ in marks) and all(p[1]<=n[0]+1e-6 for p,n in zip(marks,marks[1:]))
    first=len(phrases(text)[0]);assert abs(marks[first][0]-1.12)<.2,marks[first]
    for a,b,o,_ in marks:
        if o==0:assert line_shape(line,(a+b)/2)[0]<.02,'labial must close'
    assert line_shape(line,1.12)[0]<.05,'pause must close'
    return {'shapes':len(marks),'labial_closures':sum(m[2]==0 for m in marks),'pause_boundary_seconds':round(marks[first][0],3)}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path,required=True);a=p.parse_args()
    story=json.loads((PROJECT_ROOT/'scripts/multi-view-talking-showcase.json').read_text(encoding='utf-8'))
    report=registry().preflight(story);assert report['ready_to_render'],report['errors']
    result={'version':'0.4.19','faces':audit_faces(),'timing':audit_timing(),'scene_count':len(story['scenes']),
            'limitations':['Text-guided viseme timing, not forced phoneme alignment.','No blinking, expressions, gestures or props in turnaround views.']}
    a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
