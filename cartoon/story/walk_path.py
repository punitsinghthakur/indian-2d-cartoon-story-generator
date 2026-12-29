"""Perspective-aware 2D walk trajectories and distance-driven stride clocks.

The authored points are normalized feet-center x/y and projected actor height.
This is a 2D screen path, not 3D camera reconstruction or motion capture.
"""
import math
from functools import lru_cache

def _number(v,lo=0.,hi=1.):
    return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and lo<=v<=hi

def validate(actor):
    p=actor.get('walk_path')
    if not isinstance(p,dict) or set(p)-{'turn'}!={'start','end','points'}:raise ValueError('walk_path needs start, end and points')
    if not _number(p['start']) or not _number(p['end']) or p['start']>=p['end']:raise ValueError('walk_path time range must increase in 0..1')
    pts=p['points']
    if not isinstance(pts,list) or not 2<=len(pts)<=12:raise ValueError('walk_path needs 2 to 12 [x,y,height] points')
    for pt in pts:
        if not isinstance(pt,list) or len(pt)!=3 or not all(_number(v) for v in pt) or pt[2]<.04:raise ValueError('walk_path points must be [x,y,height] in 0..1, height >= .04')
    if not all(_number(actor.get(k)) for k in ('x','y','height')) or any(abs(a-b)>1e-8 for a,b in zip(pts[0],(actor['x'],actor['y'],actor['height']))):raise ValueError('walk_path first point must equal actor x/y/height')
    if any(math.hypot(b[0]-a[0],b[1]-a[1])<.005 for a,b in zip(pts,pts[1:])):raise ValueError('walk_path points must have distinct ground positions')
    if actor.get('action')!='walk' or any(k in actor for k in ('end_x','start','start_on','move_seconds','beats','held_props','performance')):raise ValueError('walk_path requires walk and cannot combine with legacy movement, beats, performance or held props')
    if actor.get('facing','right') not in ('left','right'):raise ValueError('walk_path requires a left or right source view')
    if 'turn' in p:
        turn = p['turn']
        if actor.get('walk_quality') != 'grounded' or actor.get('character_view', 'side') != 'side':
            raise ValueError('turn requires a grounded side walk')
        if (not isinstance(turn, dict) or set(turn) != {'start', 'end', 'return'}
                or not _number(turn['start']) or not _number(turn['end'])
                or not p['start'] < turn['start'] < turn['end'] < p['end']
                or turn['return'] not in ('walk', 'run')):
            raise ValueError('turn needs increasing start and end inside walk_path and return walk or run')
        direction = 1 if actor.get('facing', 'right') == 'right' else -1
        if any((b[0]-a[0])*direction <= 0 for a,b in zip(pts, pts[1:])):
            raise ValueError('turn points must advance in facing direction up to the pivot')
    return p

def _smooth(x):
    x=max(0.,min(1.,x));return x*x*(3-2*x)

def _tangent(a,b):
    # Harmonic-mean tangent: no overshoot of monotonic data, zero at extrema.
    if a*b<=0:return 0.
    return 2*a*b/(a+b)

def _curve(pts,u):
    n=len(pts)-1
    if u<=0:return pts[0]
    if u>=1:return pts[-1]
    q=u*n;i=min(n-1,int(q));t=q-i
    out=[]
    for k in range(3):
        a=pts[i][k];b=pts[i+1][k];d=b-a
        m0=_tangent(a-pts[i-1][k],d) if i else d
        m1=_tangent(d,pts[i+2][k]-b) if i+1<n else d
        out.append((2*t**3-3*t*t+1)*a+(t**3-2*t*t+t)*m0+(-2*t**3+3*t*t)*b+(t**3-t*t)*m1)
    return tuple(out)

@lru_cache(maxsize=128)
def _arc(pts,aspect):
    # Physical proxy: integral of projected path length / local actor height.
    # Depth movement is foreshortened; factor 1.65 is an artistic calibration.
    n=256;coords=[_curve(pts,i/n) for i in range(n+1)]
    d=[0.]
    for a,b in zip(coords,coords[1:]):
        d.append(d[-1]+math.hypot((b[0]-a[0])*aspect,(b[1]-a[1])*1.65)/((a[2]+b[2])*.5))
    return tuple(d)

def state(actor,t,duration,width,height):
    p=actor['walk_path'];pts=tuple(tuple(pt) for pt in p['points'])
    turn = p.get('turn')
    if turn:
        # The authored points describe only the outward journey. The
        # return reuses their ground contact and perspective in reverse.
        begin, finish = turn['start']*duration, turn['end']*duration
        facing = actor.get('facing', 'right')
        opposite = 'left' if facing == 'right' else 'right'
        if begin <= t < finish:
            x, y, h = pts[-1]
            phase = (t-begin)/(finish-begin)
            return dict(x=x, y=y, height=h, distance_heights=0., heading=(0.,0.),
                        action='idle', amount=0., elapsed=t-begin, pivot=phase,
                        facing=facing if phase < .32 else opposite)
        returning = t >= finish
        leg = dict(start=turn['end'] if returning else p['start'],
                   end=p['end'] if returning else turn['start'],
                   points=pts[::-1] if returning else pts)
        result = state(dict(actor, walk_path=leg), t, duration, width, height)
        result['facing'] = opposite if returning else facing
        if returning and result['action'] == 'walk':
            result['action'] = turn['return']
        return result
    elapsed=t-p['start']*duration;span=(p['end']-p['start'])*duration
    raw=max(0.,min(1.,elapsed/span));progress=_smooth(raw)
    arc=_arc(pts,width/height)
    if actor.get('walk_quality') == 'grounded':
        # Accelerate over a short interval, cruise at constant physical
        # speed, then brake. Invert the same arc used for foot placement.
        from bisect import bisect_right
        ramp=min(.36/span, .22)
        edge=min(raw, 1.-raw)
        travelled=(edge*edge/(2*ramp) if edge<ramp else edge-ramp/2)/(1-ramp)
        target=arc[-1]*(travelled if raw<=.5 else 1.-travelled)
        j=min(len(arc)-2,bisect_right(arc,target)-1)
        progress=(j+(target-arc[j])/(arc[j+1]-arc[j]))/(len(arc)-1)
    x,y,h=_curve(pts,progress)
    v=progress*(len(arc)-1);i=min(len(arc)-2,int(v));dist=arc[i]+(arc[i+1]-arc[i])*(v-i)
    # Screen-space tangent, independent of easing speed. A stable heading at
    # stopped endpoints still selects the start/end view deterministically.
    eps=1/1024
    a=_curve(pts,max(0.,progress-eps));b=_curve(pts,min(1.,progress+eps))
    dx,dy=(b[0]-a[0])*(width/height),b[1]-a[1]
    if abs(dx)+abs(dy)<1e-8:
        c=_curve(pts,min(1.,progress+eps*4));dx,dy=(c[0]-x)*(width/height),c[1]-y
    active=0<=elapsed<span
    ramp=min(.32,span*.22)
    amount=_smooth(elapsed/ramp)*_smooth((span-elapsed)/ramp) if active else 0.
    return {'x':x,'y':y,'height':h,'distance_heights':dist,'heading':(dx,dy),'action':'walk' if active else 'idle','amount':amount,'elapsed':max(0.,elapsed)}

def cycle_ratio(name):
    """One full cycle is the stance travel / stance fraction."""
    from cartoon.rigs.stride_rig import PROFILES as STRIDE
    if name in STRIDE:return STRIDE[name]['stride']/STRIDE[name]['size'][1]/.60
    if name=='farmer':return 92/424/.60
    from cartoon.rigs.village_rig import ALL_PROFILES
    from cartoon.rigs.village_gait import PROFILES as GAIT,cycle_ratio as gait_cycle
    if name in GAIT:return gait_cycle(name,ALL_PROFILES[name]['size'][1])
    p=ALL_PROFILES.get(name)
    if p and 'legs' in p:return max(.12,p['legs'][3]/p['size'][1]/.60)
    return .16

def phase(name,distance_px,height,path_state=None):
    travel=path_state['distance_heights'] if path_state is not None else distance_px/max(1,height)
    return (travel/cycle_ratio(name))%1
