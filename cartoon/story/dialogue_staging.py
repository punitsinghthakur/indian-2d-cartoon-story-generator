"""Front-facing shared dialogue shots; opt in for authored JSON, default for new TXT.

Only stationary conversation is restaged. Movement, seating, timed entrances,
hand props, exits, and authored action choreography are left untouched.
"""
from copy import deepcopy

from cartoon.story.cast import speaker

STATIONARY = {"idle", "talk", "nod", "gesture", "namaste", "point"}


def requested(story):
    settings = story.get("settings")
    return isinstance(settings, dict) and settings.get("dialogueStaging") == "front"


def _stationary(actor):
    return (not any(k in actor for k in ("walk_path", "held_props", "seat", "posture", "end_x", "start", "end"))
            and actor.get("action", "idle") in STATIONARY
            and all(b.get("action", "idle") in STATIONARY
                    and not {"posture", "end_x", "seat"} & b.keys()
                    for b in actor.get("beats", ())))


def stage_scene(scene, registry):
    """Restage a supported group in place. Return whether a change was made."""
    from cartoon.rigs.village_rig import CONTINUOUS_HUMANS
    from cartoon.skeleton import skeleton_rig as sk

    if not isinstance(scene, dict):
        return False
    actors = scene.get("actors", [])
    lines = scene.get("speech", [])
    # Leave invalid input for normal schema/preflight diagnostics.
    if not isinstance(actors, list) or not isinstance(lines, list):
        return False
    if not all(isinstance(a, dict) and isinstance(a.get("asset"), str)
               and all(type(a.get(k)) in (int, float) for k in ("x", "y", "height"))
               and isinstance(a.get("beats", []), list)
               and all(isinstance(b, dict) for b in a.get("beats", []))
               for a in actors) or not all(isinstance(l, dict) for l in lines):
        return False
    if (not 2 <= len(actors) <= 6 or scene.get("prop_tracks") or scene.get("doorway")
            or not all(_stationary(a) for a in actors)):
        return False
    ids = [a.get("id", a.get("asset")) for a in actors]
    if not all(isinstance(i, str) for i in ids) or len(set(ids)) != len(ids):
        return False
    try:
        speakers = {speaker(line) for line in lines} - {None}
    except (TypeError, ValueError):
        return False
    if not speakers or not speakers <= set(ids):
        return False
    views = []
    for actor in actors:
        entry = registry.resolve(actor["asset"])
        if not entry or entry.get("status") != "approved":
            return False
        if entry["renderer"] == "skeleton_rig":
            caps = sk.rig_of(entry["id"])["capabilities"]
            actions = {actor.get("action", "idle"), "idle", "talk",
                       *(b.get("action", "idle") for b in actor.get("beats", []))}
            if not all("front" in caps["action_views"].get(a, ()) for a in actions):
                return False
            views.append({"character_view": "front", "facial_animation": True})
        elif entry["id"] in CONTINUOUS_HUMANS or (
                entry["renderer"] == "legacy_actor" and {"talk", "nod"} <= set(entry["actions"])):
            views.append({"character_view": "three_quarter", "performance": "natural"})
        else:
            # Unsupported sprites should not be advertised as fully expressive.
            return False
    for actor, view in zip(actors, views):
        actor.update(view)
    scene["conversation"] = ids
    scene["camera"] = {"shots": [{"at": 0, "type": "wide"}]}
    # Slight open arc for groups on the same ground plane. Keep prop positions
    # and authored depth layouts unchanged. Repeated expansion is idempotent.
    if (not scene.get("_front_dialogue") and len(actors) >= 3 and not scene.get("props")
            and max(a["y"] for a in actors)-min(a["y"] for a in actors) < .01):
        ordered = sorted(actors, key=lambda a: a["x"])
        compact = len(ordered) >= 4 and ordered[0]["x"] < .18 and ordered[-1]["x"] > .82
        for i, actor in enumerate(ordered):
            depth = .045 * (1 - abs(2*i/(len(ordered)-1)-1))
            # Keep a large group clear of foreground edges; maintain order and
            # generous separation while shifting the outer two inward.
            if compact:
                actor["x"] = round(.18 + .64*i/(len(ordered)-1), 4)
            if actor["y"] - actor["height"] > depth:
                actor["y"] = round(actor["y"] - depth, 4)
                actor["height"] = round(actor["height"] * (1-depth), 4)
    scene["_front_dialogue"] = True
    return True


def apply(story, registry):
    if not requested(story):
        return story
    staged = deepcopy(story)
    for scene in staged.get("scenes", []):
        stage_scene(scene, registry)
    return staged
