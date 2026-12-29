"""Deterministic 2D camera paths and duration-preserving scene transitions."""
from math import isfinite

from PIL import Image

WIDE = (0., 0., 1.)  # left, top and fraction of both original dimensions


def _number(value, low, high):
    return type(value) in (int, float) and isfinite(value) and low <= value <= high


def validate(scene, first=False):
    if "transition" in scene:
        tr = scene["transition"]
        if first or not isinstance(tr, dict) or tr.get("type") not in ("cut", "dissolve", "wipe"):
            raise ValueError("Use cut, dissolve or wipe on an incoming scene after the first")
        allowed = {"type"} if tr["type"] == "cut" else {"type", "seconds"}
        if set(tr) - allowed or not _number(tr.get("seconds", .45), .08, 2):
            raise ValueError("Only dissolve and wipe take seconds (0.08 to 2)")
    cam = scene.get("camera", {})
    if not isinstance(cam, dict):
        raise ValueError("camera must be an object")
    if set(cam) <= {"zoom", "pan"}:
        if any(type(v) not in (int, float) or not isfinite(v) for v in cam.values()):
            raise ValueError("Camera zoom and pan must be finite numbers")
        return
    if cam.get("mode") == "auto" and set(cam) <= {"mode", "cuts"} and isinstance(cam.get("cuts", False), bool):
        return
    shots = cam.get("shots")
    if set(cam) != {"shots"} or not isinstance(shots, list) or not shots:
        raise ValueError("Choose legacy zoom/pan, mode auto, or a nonempty shots list")
    actors = scene.get("actors", [])
    if not isinstance(actors, list):
        raise ValueError("Camera shots need an actor list")
    ids = [a.get("id", a.get("asset")) for a in actors if isinstance(a, dict)]
    previous = -1.
    for shot in shots:
        if not isinstance(shot, dict) or not _number(shot.get("at"), 0, 1):
            raise ValueError("Shot at must be a fraction of scene duration")
        if shot["at"] <= previous or (previous < 0 and shot["at"] != 0):
            raise ValueError("Start shots at zero and use strictly increasing times")
        previous = shot["at"]
        allowed = {"at", "type"}
        kind = shot.get("type")
        if kind == "close":
            allowed.update(("target", "zoom"))
            if not isinstance(shot.get("target"), str) or ids.count(shot["target"]) != 1:
                raise ValueError("Close shot needs a unique actor ID in this scene")
        elif kind == "pan":
            allowed.update(("x", "y", "zoom"))
            if not all(_number(shot.get(k), 0, 1) for k in ("x", "y")) or "zoom" not in shot:
                raise ValueError("Pan needs normalized x, y and zoom")
        elif kind != "wide":
            raise ValueError("Choose wide, close or pan")
        if set(shot) - allowed or not _number(shot.get("zoom", 2), 1, 3):
            raise ValueError("Unexpected shot fields or zoom outside 1 to 3")


def ease(v):
    v = min(1., max(0., v))
    return v*v*(3-2*v)


def _mix(a, b, amount):
    u = ease(amount)
    return tuple(x+(y-x)*u for x, y in zip(a, b))


def _box(x, y, zoom):
    size = 1./zoom
    return (max(0., min(1-size, x-size/2)), max(0., min(1-size, y-size/2)), size)


def _close(subject, zoom=None, emphasis=0.):
    x, top, height = subject
    zoom = zoom or min(2.65, max(1.65, 1.72/max(height, .1)))
    zoom = min(3., zoom*(1+emphasis))
    # Leave headroom and show the upper torso. A moving actor retains the same margin.
    return _box(x, top+.42/zoom, zoom)


def _cut(x, size, l, r):
    return l < x < r or l < x+size < r


def clear_neighbours(box, who, subjects, extents):
    """V0.5.9: a close-up shows a neighbour whole or not at all, never a
    sliver of a body at the frame edge. extents: {actor: (left, right)} as
    frame shares, from the art (stable while arms move). The frame slides,
    and if that is not enough zooms a little, by the least that keeps the
    speaker in its middle and cuts nobody."""
    if not extents or who not in extents or box == WIDE:
        return box
    x, y, size = box
    others = [(l, r) for k, (l, r) in extents.items() if k != who]
    if not any(_cut(x, size, l, r) for l, r in others):
        return box
    cx, top, _ = subjects[who]
    best = None
    for step in range(-10, 18):
        s = size*(1+.02*step)
        if not 1/3 <= s <= 1:
            continue
        lo, hi = max(0., cx-.78*s), min(1.-s, cx-.22*s)
        for c in [min(hi, max(lo, x+(size-s)/2))]+[c for l, r in others for c in (l-s-.01, r-s+.01, r+.01, l-.01)]:
            if lo <= c <= hi and not any(_cut(c, s, l, r) for l, r in others):
                cost = 2*abs(s/size-1)+abs(c-x)
                if best is None or cost < best[0]:
                    best = (cost, c, s)
    if best is None:
        return box
    _, c, s = best
    return (c, max(0., min(1-s, top+.42*s-s/2)), s)


def _key(shot, subjects, extents=None):
    if shot["type"] == "wide":
        return WIDE
    if shot["type"] == "pan":
        return _box(shot["x"], shot["y"], shot["zoom"])
    return clear_neighbours(_close(subjects[shot["target"]], shot.get("zoom")), shot["target"], subjects, extents)


def _turns(lines):
    """Keep one framing through short pauses within the same delivery."""
    current = None
    for line in lines:
        if (current and line["character"] == current["character"]
                and line.get("emotion", "neutral") == current.get("emotion", "neutral")
                and 0 <= line["start"]-current["end"] <= .45):
            current = {**current, "end": line["end"]}
        else:
            if current:
                yield current
            current = line
    if current:
        yield current


def frame(scene, t, subjects, extents=None):
    """Evaluate from scene time alone so parallel workers and seeks agree."""
    cam = scene["camera"]
    if "shots" in cam:
        fraction = t/scene["duration"]
        shots = cam["shots"]
        prev = shots[0]
        for shot in shots[1:]:
            if fraction < shot["at"]:
                u = (fraction-prev["at"])/(shot["at"]-prev["at"])
                return _mix(_key(prev, subjects, extents), _key(shot, subjects, extents), u)
            prev = shot
        return _key(prev, subjects, extents)

    turns = tuple(_turns(scene.get("_speech_activity", ())))
    cuts = cam.get("cuts") and extents and len(extents) > 1
    for index, line in enumerate(turns):
        start, end = line["start"], line["end"]
        duration = end-start
        who = line["character"]
        if duration < 1.35 or who not in subjects:
            continue
        # Hold across the dialogue gap instead of flashing a wide shot
        # for just a few frames between consecutive speakers.
        until = end
        if cuts and index+1 < len(turns):
            following = turns[index+1]
            if following["character"] in subjects and 0 <= following["start"]-end <= .45:
                until = following["start"]
        if not start <= t < until:
            continue
        if any(other is not line and other["start"] < end and other["end"] > start
               and other["character"] != who for other in turns):
            return WIDE
        elapsed = t-start
        progress = elapsed/duration
        emotion = line.get("emotion")
        push = 0.
        if emotion in ("sad", "scared"):
            push = .13*ease(progress)
        elif emotion in ("surprised", "angry"):
            push = .10*(1-ease(progress))
        close = clear_neighbours(_close(subjects[who], emphasis=push), who, subjects, extents)
        if cuts:
            # A continuous zoom from wide to a single speaker must cross
            # the other actors. Cut directly, keeping the emotional push.
            x, _, size = close
            if any(_cut(x, size, *span) for name, span in extents.items() if name != who):
                return WIDE
            return close
        ramp = min(.7, .32*duration)
        return _mix(WIDE, close, min(elapsed, end-t)/ramp)
    return WIDE


def crop(canvas, box):
    if box == WIDE:
        return canvas
    x, y, size = box
    w, h = canvas.size
    # Floating source bounds avoid whole-pixel judder on slow pans.
    bounds = (x*w, y*h, min(w, (x+size)*w), min(h, (y+size)*h))
    return canvas.resize(canvas.size, Image.Resampling.BICUBIC, box=bounds)


def sequence(scenes, fps, width, height, frames):
    """Blend from the last outgoing frame without shortening dialogue or adding frames."""
    last = None
    for i, scene in enumerate(scenes):
        incoming = scene.get("transition")
        outgoing = i+1 < len(scenes) and "transition" in scenes[i+1]
        if outgoing:
            scene = {**scene, "_no_fade_out": True}
        prior = last
        if incoming:
            seconds = min(incoming.get("seconds", .45), scene["duration"]*.5)
        for n, raw in enumerate(frames(i, scene)):
            last = raw
            if incoming and prior and incoming["type"] != "cut" and n < seconds*fps:
                u = ease(n/(seconds*fps))
                old = Image.frombytes("RGB", (width, height), prior)
                new = Image.frombytes("RGB", (width, height), raw)
                if incoming["type"] == "wipe":
                    edge = round(width*u)
                    old.paste(new.crop((0, 0, edge, height)), (0, 0))
                    raw = old.tobytes()
                else:
                    raw = Image.blend(old, new, u).tobytes()
            yield raw
