"""Painted foreground silhouettes and a hinged veranda door, in scene space."""
from functools import lru_cache
import math

from PIL import Image, ImageDraw

from cartoon.story.walk_path import state, validate as validate_path, _number, _smooth


def _actor(actors, key):
    matches = [a for a in actors if isinstance(a, dict) and a.get('id') == key]
    if not isinstance(key, str) or not key or len(matches) != 1:
        raise ValueError('Use a unique actor id in this scene')
    return matches[0]


@lru_cache(maxsize=64)
def _hand(asset):
    from cartoon.skeleton import skeleton_rig as sk
    v = sk.view_of(asset, 'side')
    pose = sk.solve_pose(asset, 'side', 'give', 0, sk.AMOUNTS)
    (x, y), _ = sk.palm(asset, 'side', pose, 'near')
    return (x-v['anchor_x'])/v['body_height'], (v['ground']-y)/v['body_height']


def approach_point(asset, height, foot_y=.565):
    """Ground point whose fully extended lead palm reaches the painted latch."""
    dx, _ = _hand(asset)
    return [round((295 + dx*height*468)/832, 6), foot_y, height]


def latch(actor):
    """Place the latch at the palm of the fully extended left-facing pose."""
    x, y, h = actor['walk_path']['points'][-1]
    u, v = _hand(actor['asset'])
    return x*832-u*h*468, (y-v*h)*468


def validate(scene, actors):
    masks = scene.get('occluders', [])
    if not isinstance(masks, list):
        raise ValueError('occluders must be a list')
    for mask in masks:
        if not isinstance(mask, dict) or set(mask) != {'actors', 'points'}:
            raise ValueError('Each occluder needs actors and points')
        ids, points = mask['actors'], mask['points']
        if not isinstance(ids, list) or not ids:
            raise ValueError('List the actors behind the painted object')
        for key in ids:
            _actor(actors, key)
        if (not isinstance(points, list) or not 3 <= len(points) <= 64
                or any(not isinstance(p, list) or len(p) != 2
                       or not all(_number(x) for x in p) for p in points)):
            raise ValueError('Trace a polygon of 3 to 64 normalized [x,y] points')
        area = sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(points, points[1:]+points[:1]))
        if abs(area) < 1e-8:
            raise ValueError('Occluder polygon needs a nonzero area')
    if 'doorway' not in scene:
        return
    from cartoon.skeleton import skeleton_rig as sk
    door = scene['doorway']
    if scene.get('background') != 'bg_pakka_house_veranda':
        raise ValueError('The doorway needs bg_pakka_house_veranda')
    if not isinstance(door, dict) or set(door) != {'actor','open','enter'}:
        raise ValueError('doorway needs actor, open and enter')
    actor = _actor(actors, door['actor'])
    if (not isinstance(actor.get('asset'), str) or not sk.supports_grounded_walk(actor['asset'])
            or actor.get('character_view') != 'side' or actor.get('facing') != 'left'
            or actor.get('walk_quality') != 'grounded'):
        raise ValueError('Use a left-facing grounded side walker at the door')
    path = validate_path(actor)
    if 'turn' in path:
        raise ValueError('A doorway walk cannot turn back')
    for field in ('open','enter'):
        times = door[field]
        if not isinstance(times, list) or len(times) != 2 or not all(_number(v) for v in times):
            raise ValueError('Use [start,end] scene fractions for open and enter')
    a,b = door['open']
    c,d = door['enter']
    if not path['end'] < a < b <= c < d:
        raise ValueError('Finish walking, then open the door, then enter')
    x,y,h = path['points'][-1]
    hx,hy = latch(actor)
    if not (.55 <= y <= .59 and y-h >= .248 and 287 <= hx <= 308 and 167 <= hy <= 211):
        dx,dy = _hand(actor['asset'])
        raise ValueError(f'Align the palm with the door. Try ending at [{(295+dx*132)/832:.5f},0.565,0.282]')


def draw_door(canvas, scene, fraction):
    """Project the hinged leaf towards the hinge, revealing the painted room."""
    door = scene['doorway']
    a,b = door['open']
    if fraction >= b:
        return
    hx,hy = latch(_actor(scene['actors'], door['actor']))
    # The painted open leaf ends at x=330, 24 pixels from its hinge.
    angle = _smooth((fraction-a)/(b-a))*math.radians(66)
    w,h = canvas.size
    draw = ImageDraw.Draw(canvas)
    def point(u,v):
        # u runs from the fixed right hinge to the free edge.
        scale = 1/(1+.23*u*math.sin(angle))
        return (round((354-72*u*math.cos(angle)*scale)*w/832),
                round((187+(v-187)*scale)*h/468))
    def panel(l,r,top,bottom,fill,outline):
        draw.polygon([point(l,top),point(r,top),point(r,bottom),point(l,bottom)],
                     fill=fill,outline=outline)
    panel(0,1,118,255,'#753c1b','#371c0d')
    for j in range(4):
        panel(j/4,(j+1)/4,119,254,'#8d4822' if j%2 else '#9a5229','#632f16')
    for top,bottom in ((124,178),(194,249)):
        for l,r in ((.07,.47),(.53,.93)):
            panel(l,r,top,bottom,'#bd733d','#4f260f')
            panel(l+.04,r-.04,top+3,bottom-3,'#763918','#642e13')
    for v in (139,231):
        panel(0,.22,v,v+4,'#432b1d','#301c13')
    x,y = point((354-hx)/72,hy)
    r = max(2,round(4*h/468))
    draw.ellipse((x-r,y-r,x+r,y+r),fill='#edb95c',outline='#422612')


def entry_state(actor, door, t, duration, width, height, ws):
    a,b = door['open']
    c,d = door['enter']
    u = t/duration
    path = actor['walk_path']
    if u < path['end']:
        return ws
    if u < c:
        weight = _smooth((u-path['end'])/(a-path['end'])) * (1-_smooth((u-a)/(b-a)))
        return dict(ws, action='give', amount=weight)
    x,y,h = path['points'][-1]
    inside = dict(start=c, end=d, points=[[x,y,h],[.372,.54,h*.91],[.304,.52,h*.79]])
    return state(dict(actor, walk_path=inside), t, duration, width, height)


@lru_cache(maxsize=32)
def _mask(size, polygons):
    w,h = size
    mask = Image.new('L',size)
    draw = ImageDraw.Draw(mask)
    for points in polygons:
        draw.polygon([(round(x*w),round(y*h)) for x,y in points],fill=255)
    return mask


def mask_for(scene, actor, fraction, size):
    ident = actor.get('id')
    polygons = [tuple(map(tuple, item['points'])) for item in scene.get('occluders', ())
                if ident in item['actors']]
    door = scene.get('doorway')
    if door and door['actor'] == ident and fraction >= door['enter'][0]:
        # The wall and left jamb are in front of the entrant.
        polygons.append(((0,0),(283/832,0),(283/832,1),(0,1)))
    return _mask(size,tuple(polygons)) if polygons else None
