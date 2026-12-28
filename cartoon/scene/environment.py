"""World-space environment layers. All distances scale with the drawing canvas."""
from functools import lru_cache
import math

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps


# RGB gain, light colour, strength, projected shadow length per unit height.
LIGHT = {
    'morning': ((1.02, .98, .90), (255, 234, 164), .36, .59),
    'noon': ((1.04, 1.03, 1.01), (255, 255, 219), .15, .16),
    'evening': ((1., .79, .67), (255, 172, 87), .44, .78),
    'night': ((.38, .49, .75), (144, 184, 255), .23, .45),
}


def validate(env, atmosphere):
    """Reject ambiguous lighting and malformed local effect coordinates."""
    if not isinstance(env, dict):
        raise ValueError('environment must be an object')
    unknown = set(env) - {'light', 'light_from', 'shadows', 'wind', 'rain', 'fog',
                          'smoke', 'water', 'foliage', 'lamp', 'overcast'}
    if unknown:
        raise ValueError(f'Unknown environment fields: {sorted(unknown)}')
    if 'light' in env and env['light'] not in tuple(LIGHT):
        raise ValueError('light must be morning, noon, evening or night')
    if env.get('light_from', 'left') not in ('left', 'right'):
        raise ValueError('light_from must be left or right')
    if 'foliage' in env and env['foliage'] not in ('left', 'right', 'both'):
        raise ValueError('foliage must be left, right or both')

    def number(v, low=0):
        return type(v) in (int, float) and low <= v <= 1

    for field in ('shadows', 'rain', 'fog', 'wind', 'overcast'):
        low = -1 if field == 'wind' else 0
        if not number(env.get(field, 0), low):
            raise ValueError(f'{field} must be {low}..1')
    if isinstance(atmosphere, dict):
        if 'light' in env and atmosphere.get('timeOfDay', 'day') != 'day':
            raise ValueError('Choose environment.light or atmosphere.timeOfDay')
        if any(env.get(k) and atmosphere.get('weather') == k for k in ('rain', 'fog')):
            raise ValueError('Do not apply the same weather twice')
    for key, dimension in (('smoke', 'rise'), ('lamp', 'radius')):
        if key in env:
            source = env[key]
            if (not isinstance(source, list) or len(source) != 3
                    or not all(number(x) for x in source) or source[2] <= 0):
                raise ValueError(f'{key} needs [source x, source y, positive {dimension}] in 0..1')
    if 'water' in env:
        points = env['water']
        if (not isinstance(points, list) or not 3 <= len(points) <= 64 or
                any(not isinstance(p, list) or len(p) != 2 or not all(number(x) for x in p)
                    for p in points)):
            raise ValueError('water needs a polygon of 3..64 [x,y] points in 0..1')
        area = sum(a*d-b*c for (a, b), (c, d) in zip(points, points[1:]+points[:1]))
        if abs(area) < 1e-8:
            raise ValueError('water polygon has no area')


# V0.6.2: an overcast sky. Sky pixels (blue, or white cloud) in the upper part
# of the painted background turn to rain-cloud grey; trees, roofs and people
# keep their colours.
OVERCAST_TOP = (.30, .62)        # full effect above the first height, none below the second
OVERCAST_CLOUD = (52, 58, 68)    # added to the darkened brightness


def sky_mask(rgb):
    """0..1 weight of the painted sky: blue or white, nearer the top."""
    r, g, b = (rgb[:, :, i] for i in range(3))
    hi, lo = rgb.max(2), rgb.min(2)
    blue = np.clip((b - r - 12) / 40, 0, 1) * np.clip((b - 105) / 60, 0, 1) * np.clip((b - g + 25) / 30, 0, 1)
    white = np.clip((lo - 165) / 50, 0, 1) * np.clip(1 - (hi - lo) / 55, 0, 1)
    h = rgb.shape[0]
    top, bottom = OVERCAST_TOP
    y = np.linspace(0, 1, h)[:, None]
    fall = np.clip((bottom - y) / (bottom - top), 0, 1)
    return np.maximum(blue, white) * fall


def overcast(canvas, strength):
    """Darken the painted sky to rain clouds (strength 0..1)."""
    if strength <= 0:
        return canvas
    a = np.asarray(canvas, dtype=np.float32)
    rgb = a[:, :, :3]
    mask = Image.fromarray(np.uint8(sky_mask(rgb) * 255))
    mask = np.asarray(mask.filter(ImageFilter.GaussianBlur(max(1, canvas.height / 360))), dtype=np.float32) / 255
    lum = rgb @ np.array([.299, .587, .114], dtype=np.float32)
    cloud = lum[:, :, None] * .36 + np.array(OVERCAST_CLOUD, dtype=np.float32)
    k = (mask * .92 * strength)[:, :, None]
    out = a.copy()
    out[:, :, :3] = rgb * (1 - k) + cloud * k
    return Image.fromarray(np.uint8(np.clip(out + .5, 0, 255)), 'RGBA')


def direction(env):
    return 1 if env.get('light_from', 'left') == 'left' else -1


@lru_cache(maxsize=12)
def _glow(size, light, side):
    """Low sun or overhead fill, strongest at the light-facing horizon."""
    y, x = np.mgrid[0:1:90j, 0:1:160j]
    cx = .22 if side == 1 else .78
    cy = -.24 if light == 'noon' else .12
    power = np.exp(-4*((x-cx)**2 + .72*(y-cy)**2))
    alpha = Image.fromarray(np.uint8(power*255*LIGHT[light][2]))
    return alpha.resize(size, Image.Resampling.BILINEAR)


def illuminate(canvas, env, painted_night):
    light = env.get('light')
    if not light:
        return canvas
    gain, tint, _, _ = LIGHT[light]
    if not (painted_night and light == 'night'):
        lut = [min(255, round(i*g)) for g in (*gain, 1) for i in range(256)]
        canvas = canvas.point(lut)
    mask = _glow(canvas.size, light, direction(env))
    if env.get('rain'):
        mask = mask.point(lambda a: round(a*(1-env['rain'])))
    return Image.composite(Image.new('RGBA', canvas.size, tint+(255,)), canvas, mask)


def lamplight(canvas, source, t):
    """Screen a warm pool of light over nearby surfaces without dimming fire."""
    x, y, radius = source
    r = max(1, round(radius*canvas.height))
    box = (round(x*canvas.width)-r, round(y*canvas.height)-r,
           round(x*canvas.width)+r, round(y*canvas.height)+r)
    patch = canvas.crop(box)
    v, u = np.mgrid[-1:1:96j, -1:1:96j]
    distance = u*u+v*v
    glow = .32*np.exp(-5*distance)+.36*np.exp(-50*distance)
    flicker = 1+.047*math.sin(t*9.2)+.03*math.sin(t*14)
    mask = Image.fromarray(np.uint8(255*glow*flicker)).resize(patch.size, Image.Resampling.BILINEAR)
    lit = ImageChops.screen(patch, Image.new('RGBA', patch.size, (255, 143, 41, 255)))
    canvas.paste(lit, box, mask)


def shadow(canvas, sprite, x, y, anchor, foot, env):
    """Project the current silhouette away from the light, keeping feet fixed."""
    opacity = env.get('shadows', .55 if 'light' in env else 0)
    if not opacity or foot <= 0:
        return
    length = LIGHT[env.get('light', 'noon')][3]*direction(env)
    depth = .12 + .16*abs(length)
    # Source (u,v) maps to (u + length*(foot-v), depth*v).
    left = min(0, math.floor(length*foot))
    pad = max(2, round(canvas.height*.009))
    w = sprite.width + math.ceil(abs(length*foot)) + 2*pad
    h = math.ceil(foot*depth) + 2*pad
    matrix = (1, length/depth, left-pad-length*(foot+pad/depth), 0, 1/depth, -pad/depth)
    mask = sprite.getchannel('A').transform((w, h), Image.Transform.AFFINE, matrix,
                                            Image.Resampling.BILINEAR)
    mask = mask.filter(ImageFilter.GaussianBlur(pad*.46))
    mask = mask.point(lambda a: round(a*opacity*.68))
    canvas.paste((34, 28, 46, 255), (x-anchor+left-pad, y-round(foot*depth)-pad,
                                      x-anchor+left-pad+w, y-round(foot*depth)-pad+h), mask)


@lru_cache(maxsize=12)
def _shore(size, points):
    mask = Image.new('L', size)
    ImageDraw.Draw(mask).polygon([(round(x*(size[0]-1)), round(y*(size[1]-1)))
                                  for x, y in points], fill=255)
    bounds = mask.getbbox()
    return bounds, mask.crop(bounds)


def river(canvas, points, t, wind):
    """Advect reflected colours in short ripples, clipped to the painted bank."""
    bounds, mask = _shore(canvas.size, tuple(map(tuple, points)))
    patch = canvas.crop(bounds)
    w, h = patch.size
    y, x = np.ogrid[:h, :w]
    scale = canvas.height/540
    phase = y/scale*.69 + t*3.7 + np.sin(x/scale*.045-t*wind*3)
    dy = scale*(1.2*np.sin(phase) + .7*np.sin(phase*.53-t*2.4))
    dx = scale*3*np.sin(phase*.7 + t*(1+wind))
    iy = np.rint(y+dy).astype(int).clip(0, h-1)
    ix = np.rint(x+dx).astype(int).clip(0, w-1)
    src = np.asarray(patch)
    # Don't pull land pixels into the water at sloping banks.
    wet = np.asarray(mask)[iy, ix] > 0
    displaced = np.where(wet[..., None], src[iy, ix], src)
    sparkle = np.maximum(0., (np.sin(phase)+np.sin(x/scale*.112-y*.36+t*2.5))*.5)**12
    out = Image.blend(patch, Image.fromarray(displaced), .68)
    out = Image.composite(Image.new('RGBA', patch.size, (246, 255, 229, 255)), out,
                          Image.fromarray(np.uint8(156*sparkle)))
    canvas.paste(out, bounds, mask)


@lru_cache(maxsize=8)
def _seeds(count, seed):
    return np.random.default_rng(seed).random((count, 4))


def smoke(canvas, source, t, wind):
    """Overlapping translucent curls dissipate and widen as the air rises."""
    x, y, rise = source
    rise *= canvas.height
    x *= canvas.width
    y *= canvas.height
    for i, (speed, drift, size, phase) in enumerate(_seeds(38, 67)):
        age = (t*(.26+.07*speed) + i/38) % 1
        r = max(2, round(rise*(.04+age*(.09+.08*size))))
        px = x + rise*age*(wind*.5*age + .115*math.sin(age*8-t*1.4) + .12*(drift-.5))
        py = y - age*rise + phase*age*r*.38
        alpha = round(83*(1-age)**1.12*min(1., age*20))
        if alpha:
            canvas.alpha_composite(_puff(r, alpha), (round(px)-r, round(py)-r))


@lru_cache(maxsize=128)
def _puff(radius, alpha):
    y, x = np.mgrid[-1:1:32j, -1:1:32j]
    mask = np.uint8(np.maximum(0., 1-x*x-y*y)**2*alpha)
    puff = Image.new('RGBA', (32, 32), (235, 229, 216, 0))
    puff.putalpha(Image.fromarray(mask))
    return puff.resize((2*radius, 2*radius), Image.Resampling.BILINEAR)


def weather(canvas, env, t, near):
    """Two depth planes with different velocities and independent seeds."""
    w, h = canvas.size
    wind = env.get('wind', .25)
    fog = env.get('fog', 0)
    if fog:
        from cartoon.scene.atmosphere import fog_texture
        tex = fog_texture((w, h))
        shift = round(t*w*(.009+wind*.035)*(2 if near else 1))
        field = np.roll(tex, shift, axis=1)
        y = np.linspace(0, 1, h)[:, None]
        density = .48*y**2 if near else 1.2*np.exp(-6*(y-.46)**2)
        mask = Image.fromarray(np.uint8(np.clip((48+field*.82)*fog*density, 0, 255)))
        canvas.paste((206, 222, 228, 255), (0, 0, w, h), mask)
    rain = env.get('rain', 0)
    if not rain:
        return
    layer = Image.new('RGBA', (w, h))
    draw = ImageDraw.Draw(layer)
    for x, y, speed, phase in _seeds(160 if near else 420, 15 if near else 23):
        if phase > rain:
            continue
        velocity = (.87+speed*.51)*(1.65 if near else 1)
        length = h*velocity*.031
        px = (x*w + t*velocity*h*wind*.35) % (w+length) - length*.5
        py = (y*h + t*velocity*h) % (h+length)
        draw.line((px, py, px-length*wind*.35, py-length),
                  (210, 234, 255, 156 if near else 84),
                  max(1, round(h/(410 if near else 750))))
    if near:
        for x, y, speed, phase in _seeds(82, 12):
            age = (t*(1.3+speed)+phase) % 1
            if age >= .36 or speed > rain:
                continue
            px, py = x*w, (.74+.26*y)*h
            r = age*h*.046
            draw.arc((px-r, py-r*.3, px+r, py+r*.3), 12, 170,
                     fill=(217, 239, 253, round(125*(1-age/.36))))
    canvas.alpha_composite(layer)


def foliage(canvas, side, t, wind, zoom, pan, night):
    """Near branches enter from the top corners. The camera passes them
    faster than the background. Each blade pivots about a moving stem."""
    w, h = canvas.width*2, canvas.height*2
    unit = h/540
    for edge in ('left', 'right'):
        if side not in (edge, 'both'):
            continue
        layer = Image.new('RGBA', (round(.36*w)+1, round(.45*h)+1))
        draw = ImageDraw.Draw(layer)
        sign = 1 if edge == 'left' else -1
        breeze = .025 + abs(wind)*.09
        for j in range(3):
            start = (-.02*w, (.18-.11*j)*h)
            end = ((.12+j*.062)*w, (.15-j*.058)*h)
            bend = math.sin(t*1.6+j*.8)*breeze
            last = start
            for i, (a, b, c, d) in enumerate(_seeds(14, 91+j)):
                p = (i+1)/14
                x = start[0]+(end[0]-start[0])*p
                y = start[1]+(end[1]-start[1])*p + (.055*math.sin(p*3.1)+bend*p*p*.19)*h
                draw.line((last, (x, y)), (58, 47, 24), max(1, round(unit*(7-6*p))))
                last = (x, y)
                angle = (.45+a*.9)*(1 if i % 2 else -1) + .31
                angle += breeze*(math.sin(t*2.7+i*.6)+sign*wind)
                length = h*(.057+.075*b)*(1-.25*p)
                dx, dy = math.cos(angle)*length, math.sin(angle)*length
                width = .18+.1*c
                def point(u, v):
                    return x+dx*u-dy*v*width, y+dy*u+dx*v*width
                tip = point(1, 0)
                light = int(38*d)+j*9
                blade = [(x, y), point(.19, .72), point(.46, 1), point(.7, .73), tip,
                         point(.72, -.6), point(.48, -.95), point(.22, -.72)]
                draw.polygon(blade, (20+light, 75+light, 32), outline=(29, 68, 24))
                draw.polygon(blade[4:]+[(x, y)], (46+light, 97+light, 37))
                draw.line(((x, y), point(.83, 0)), (119+light, 150+light, 61), max(1, round(unit)))
                for pos in (.22, .38, .54):
                    for flank in (-1, 1):
                        draw.line((point(pos, 0), point(pos+.16, flank*.6)), (81+light, 123+light, 43))
        layer = layer.resize((max(1, layer.width//2), max(1, layer.height//2)), Image.Resampling.LANCZOS)
        if night:
            layer = layer.point([round(i*g) for g in (.36, .44, .67, 1) for i in range(256)])
        if sign == -1:
            layer = ImageOps.mirror(layer)
        # Extra travel beyond the global camera crop produces parallax.
        travel = (zoom-1)*(.15+sign*pan)*canvas.width
        x0 = 0 if sign == 1 else canvas.width-layer.width
        canvas.alpha_composite(layer, (round(x0-sign*travel), -round((zoom-1)*canvas.height*.10)))


def behind(canvas, env, t):
    wind = env.get('wind', .25)
    if 'water' in env:
        river(canvas, env['water'], t, wind)
    if 'smoke' in env:
        smoke(canvas, env['smoke'], t, wind)
    weather(canvas, env, t, near=False)


def foreground(canvas, env, t, zoom, pan, painted_night):
    if 'foliage' in env:
        foliage(canvas, env['foliage'], t, env.get('wind', .25), zoom, pan, painted_night)
    canvas = illuminate(canvas, env, painted_night)
    if env.get('rain'):
        # Rain clouds reduce the direct light before foreground drops catch it.
        storm = ImageOps.grayscale(canvas).convert('RGBA')
        storm = Image.blend(canvas, storm, .51)
        lut = [min(255, round(i*g+b)) for g, b in ((.49, 7), (.6, 13), (.73, 23), (1, 0))
               for i in range(256)]
        canvas = Image.blend(canvas, storm.point(lut), env['rain'])
    if 'lamp' in env:
        lamplight(canvas, env['lamp'], t)
    weather(canvas, env, t, near=True)
    return canvas
