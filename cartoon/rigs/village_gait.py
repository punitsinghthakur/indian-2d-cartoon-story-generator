"""V0.4.16 measured single-view gait: distance-linked stance and lower-body skinning.

Source x knots span the actual two painted feet. The inverse map solves a
forward row-dependent deformation rather than treating output x as source x.
The sole at each registered ankle/foot stays at its original projected level
during stance; knees have an independent swing arc and the pelvis shifts
between the supporting legs. Sari/skirt profiles keep their covered knees
hidden; only their garment hem and visible footwear are animated.
"""
import math
import numpy as np
from PIL import Image
from cartoon.rigs.rigging import PAD

# hip y, knee/hem y, ankle y, inner x knots, stride, clearance, pelvis sway/lift,
# near and far sole reference (source artwork). Measure source, not screen.
PROFILES={
 'char_kid_boy':    (290,382,433,58,127,42,18,3.8,4.2,((44,466),(143,455)),True),
 'char_kid_girl':   (345,401,432,69,130,34,11,2.8,3.0,((63,449),(138,447)),False),
 'char_father_village':(333,390,452,72,139,42,17,3.4,3.5,((61,474),(154,470)),True),
 'char_grandmother':(372,449,479,84,149,29,8,1.8,2.1,((78,484),(157,481)),False),
 'char_vegetable_seller':(355,414,465,164,227,41,16,3.2,3.5,((151,490),(248,482)),True),
 'char_teacher_female':(370,449,483,65,125,29,9,2.4,2.6,((59,491),(136,488)),False),
}
STANCE=.60

def smooth(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)

def feet(name,phase,amount=1.):
    """Source-left/right projected foot offsets; derivative of stance is
    exactly -stride/STANCE. Foot roll is stylized by the knee/ankle arc,
    not an invented outsole or side-view shoe.
    """
    p=PROFILES[name];stride,pickup=p[5:7];out=[]
    for side in (0,1):
        q=(phase-.10+(.5 if side==0 else 0))%1
        if q<STANCE:
            dx=stride*(.5-q/STANCE);dy=0.
        else:
            z=(q-STANCE)/(1-STANCE)
            dx=stride*(-.5+float(smooth(z)))
            dy=-pickup*math.sin(math.pi*z)**2
        out.append((dx*amount,dy*amount,q<STANCE))
    return tuple(out)

def fields(name,phase,amount,y):
    hip,knee,ankle,lo,hi,stride,lift,sway,bob,points,exposed=PROFILES[name]
    # Pelvis shifts laterally and rises around midstance. Upper shoulder axis
    # remains pinned, preserving the independently layered upper-arm seams.
    t=(phase-.10)%1
    px=sway*math.sin(math.tau*t)*amount
    py=-bob*(.5-.5*math.cos(2*math.tau*t))*amount
    upper=smooth((y-(hip-90))/90)
    release=smooth((y-hip)/max(1,ankle-hip))
    pelvis=upper*(1-release)
    # A separate knee flex arc peaks during swing; no flex applied to an
    # invisible knee. The ankle and shoe retain exact stance displacement.
    below=smooth((y-hip)/max(1,knee-hip))
    after=smooth((y-knee)/max(1,ankle-knee))
    knee_env=below*(1-after)
    out=[]
    for dx,dy,stance in feet(name,phase,amount):
        knee_x=(-dy*.40 if exposed else -dy*.12)
        knee_y=dy*(.48 if exposed else .22)
        # At and below the ankle both channels are independent of pelvis.
        ox=px*pelvis+dx*release+knee_x*knee_env
        oy=py*pelvis+dy*release+knee_y*knee_env
        out.append((ox,oy))
    return out

def forward_point(name,phase,amount,point):
    x,y=point;lo,hi=PROFILES[name][3:5]
    a,b=fields(name,phase,amount,np.asarray(y,dtype=float))
    u=float(np.clip((x-lo)/(hi-lo),0,1))
    return float(x+(1-u)*a[0]+u*b[0]),float(y+(1-u)*a[1]+u*b[1])

def warp(im,name,phase,amount):
    """Solve inverse by alternating closed form horizontal solve and small
    vertical fixed-point updates on a 6px grid, with positive-area gate."""
    w,h=im.size;ow,oh=w+2*PAD,h+2*PAD
    src=Image.new('RGBA',(ow,oh));src.alpha_composite(im,(PAD,PAD))
    xs=list(range(0,ow,6))+[ow];ys=list(range(0,oh,6))+[oh]
    X,Y=np.meshgrid(np.asarray(xs,float)-PAD,np.asarray(ys,float)-PAD)
    x=X.copy();y=Y.copy();lo,hi=PROFILES[name][3:5]
    for _ in range(9):
        a,b=fields(name,phase,amount,y)
        dl,dr=a[0],b[0]
        span=hi+dr-lo-dl
        if np.min(span)<2:raise ValueError(f'{name}: compressed leg span')
        x=np.where(X<=lo+dl,X-dl,np.where(X>=hi+dr,X-dr,lo+(X-lo-dl)*(hi-lo)/span))
        u=np.clip((x-lo)/(hi-lo),0,1)
        y=Y-((1-u)*a[1]+u*b[1])
    x+=PAD;y+=PAD
    xx=np.diff(xs)[None,:];yy=np.diff(ys)[:,None]
    a,b,c,d=(x[:-1,:-1],x[1:,:-1],x[1:,1:],x[:-1,1:]);A,B,C,D=(y[:-1,:-1],y[1:,:-1],y[1:,1:],y[:-1,1:])
    det1=((B-A)*(d-a)-(b-a)*(D-A))/(xx*yy)
    det2=((C-D)*(c-b)-(c-d)*(C-B))/(xx*yy)
    area=float(min(det1.min(),det2.min(),1.))
    if area<.18:raise ValueError(f'{name}: gait mesh foldover {area:.3f}')
    mesh=[]
    for j,(top,bottom) in enumerate(zip(ys,ys[1:])):
        for i,(left,right) in enumerate(zip(xs,xs[1:])):
            corners=((j,i),(j+1,i),(j+1,i+1),(j,i+1))
            mesh.append(((left,top,right,bottom),tuple(v for q in corners for v in (float(x[q]),float(y[q])))))
    return src.transform(src.size,Image.Transform.MESH,mesh,resample=Image.Resampling.BILINEAR),area

def cycle_ratio(name,height):
    return PROFILES[name][5]/height/STANCE
