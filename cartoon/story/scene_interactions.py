"""Conservative TXT choreography for the existing, measured 2D interactions.

Isolated narration with one compatible walker, optionally one explicitly
stationary observer in a measured layout, is promoted to a path.
The painter's coordinates live in a data profile, not in character code;
an unsupported background, cast, or competing action gets a review note.
"""
from copy import deepcopy
import json
from pathlib import Path
import re
import unicodedata

from cartoon.scene import interaction
from cartoon.story.walk_path import validate as validate_path


PROFILES = json.loads(Path(__file__).with_name("scene_interaction_profiles.json").read_text(encoding="utf-8"))


def _rx(pattern):
    return re.compile(unicodedata.normalize("NFC", pattern))


_TREE = _rx(r"पेड़ के पीछे")
_TREE_PASS = _rx(r"पेड़ के पीछे से\s+(?:होकर\s+)?(?:गुज़र(?:ा|ी|े|कर)|गुजर(?:ा|ी|े|कर)|निकल(?:ा|ी|े|कर|\s+(?:गया|गई|गए))|चला|चली|चले|गया|गई|गए)")
_DOOR = _rx(r"दरवाज़[ाे]|दरवाज[ाे]|द्वार")
_OPEN = _rx(r"(?:दरवाज़[ाे]|दरवाज[ाे]|द्वार)\s+(?:को\s+)?खोल")
_OPEN_DONE = _rx(r"(?:दरवाज़[ाे]|दरवाज[ाे]|द्वार)\s+(?:को\s+)?(?:खोला|खोली|खोले|खोलकर|खोल\s+(?:दिया|दी|दिए|कर|लिया|ली))(?=$|[\s।,!?])")
_INSIDE = _rx(r"(?:घर\s+(?:के\s+(?:अंदर|भीतर|अन्दर)|में)|अंदर|अन्दर|भीतर)\s+(?:धीरे(?:-धीरे)?\s+)?(?:चला|चली|चले|गया|गई|गए|घुस(?:ा|ी|े|\s+(?:गया|गई|गए))|प्रवेश\s+(?:किया|कर)|आया|आई|आए)")
_HOME = _rx(r"घर\s+(?:का|के|की|में|पर)")
_TURN = _rx(r"मुड़(?:ा|ी|े|कर|\s+(?:गया|गई|गए))|पलट(?:ा|ी|े|कर|\s+(?:गया|गई|गए))")
_RETURN = _rx(r"(?:वापस\s+(?:उसी रास्ते से\s+)?(?:चल|दौड़|भाग|गया|गई|गए|आया|आई|आए|लौट|हो)|लौट(?:ा|ी|े|कर|\s+गया|\s+गई|\s+गए))")
_RUN = _rx(r"दौड़|भाग")
_OBSERVER = _rx(r"^(?P<motion>.+?)\s+जबकि\s+(?P<name>[^\s।,!?]+)\s+(?:वहीं|वहीँ)\s+ख(?:ड़ा|ड़ी|ड़े)\s+(?:रहा|रही|रहे)[।.]?$")
_GROUP = _rx(r"(?<!\S)(?:दोनों|तीनों|चारों|सभी|सब|वे|लोग)(?=$|[\s।,!?])|(?:^|[।!?]\s*)[^\s।,!?]+\s+और\s+[^\s।,!?]+")
_CLAUSE = _rx(r"[।!?;,]|\s(?:और|फिर|तब|लेकिन|मगर|जबकि)\s")
_CONTINUATION = set(_rx(r"\S+").findall(unicodedata.normalize("NFC",
    "वह वो उसने उन्होंने वही फिर तब वहां वहाँ उसके बाद धीरे धीरे-धीरे पिछली तरफ पीछे रुककर रुक कर "
    "घर का के की में बड़ा बड़े बड़ा बड़े एक उसी रास्ते से दौड़कर दौड़ते हुए भागकर भागते होकर आगे")))
# Deliberately refuse non-factual or negated directions. They may refer to
# a different character, a possibility, or an event that never happened.
_UNCERTAIN = _rx(r"(?<!\S)(?:नहीं|नही|मत|अगर|यदि|काश|शायद|चाहता|चाहती|चाहते|चाहिए|सकता|सकती|सकते|करेगा|करेगी|कहकर)(?=$|[\s।,!?])")


def _norm(text):
    return unicodedata.normalize("NFC", " ".join(text.split()))


def requested(text):
    """Return the potential interaction(s), including incomplete directions."""
    text = _norm(text)
    kinds = []
    if _TREE.search(text):
        kinds.append("tree")
    if _DOOR.search(text) and (_OPEN.search(text) or _INSIDE.search(text)):
        kinds.append("door")
    if _TURN.search(text) and (_RETURN.search(text) or "रुक" in text):
        kinds.append("turn")
    return kinds


def complete(text, kind):
    """Explicit positive action, in narrative order; None if not understood."""
    text = _norm(text)
    if _UNCERTAIN.search(text) or "?" in text:
        return None
    if kind == "tree":
        return "walk" if _TREE_PASS.search(text) else None
    if kind == "door":
        opening = _OPEN_DONE.search(text)
        if opening:
            if _INSIDE.search(text, opening.end()):
                return "walk"
        return None
    pivot = _TURN.search(text)
    if pivot:
        returning = _RETURN.search(text, pivot.end())
        if returning:
            return "run" if _RUN.search(text[pivot.end():returning.end()]) else "walk"
    return None


def location_hint(text, explicit):
    """An explicit house-door opening names the exterior even without [आँगन]."""
    text = _norm(text)
    if explicit in (None, "bg_village_day") and _HOME.search(text):
        if requested(text) == ["door"] and _OPEN_DONE.search(text) and not _UNCERTAIN.search(text) and "?" not in text:
            return "bg_pakka_house_veranda"
    return explicit


def _clear_subject(text, kind, role, subject_for, carried):
    """Reject an unidentified second mover, even if casting found only one role."""
    normalized = _norm(text)
    if _GROUP.search(normalized):
        return False
    cues = {"tree": (_TREE,), "door": (_DOOR, _INSIDE), "turn": (_TURN, _RETURN)}[kind]
    anchored = carried == role
    for clause in _CLAUSE.split(normalized):
        clause = clause.strip()
        if not clause:
            continue
        subject = subject_for(clause)
        matches = [m for rx in cues if (m := rx.search(clause))]
        if subject == role:
            anchored = True
        elif matches:
            prefix = clause[:min(m.start() for m in matches)].strip()
            if not anchored or any(word not in _CONTINUATION for word in prefix.split()):
                return False
    return anchored


def _compatible(slot):
    if set(slot) - {"role", "x", "y", "height", "character_view", "facing",
                    "action", "walk_path", "walk_quality", "beats"}:
        return False
    return all(beat.get("action", "idle") in {"walk", "run", "idle"}
               and not (set(beat) - {"at", "action", "end_x"})
               for beat in slot.get("beats", []))


def apply(scene, cast, warnings, number, subject_for, carried=None):
    """Promote a draft scene; return whether a path was installed.

    The original actor and other scene properties remain unchanged if the
    request cannot be represented safely. No authored JSON passes here.
    """
    speech = scene["speech"]
    text = " ".join(line["text"] for line in speech if line["speaker"] == "narrator")
    kinds = requested(text)
    if not kinds:
        return False

    def review(reason):
        warnings.append(f"Scene {number}: automatic {' / '.join(kinds)} interaction needs review ({reason}); keeping default acting")
        return False

    if len(kinds) != 1:
        return review("one interaction per scene; split the paragraph")
    kind = kinds[0]
    primary = {"tree": _TREE, "door": _OPEN_DONE, "turn": _TURN}[kind]
    if len(primary.findall(_norm(text))) > 1:
        return review("only one occurrence of an interaction per scene; split the paragraph")
    mode = complete(text, kind)
    if mode is None:
        return review("explicit completed motion was not recognized, or the instruction is negated/uncertain")
    profiles = PROFILES[kind]
    profile = profiles.get(scene["background"])
    if profile is None:
        return review(f"only {', '.join(profiles)} has a verified {kind} profile")
    actors = scene["actors"]
    if any(line["speaker"] != "narrator" for line in speech):
        return review("use one actor and narration-only for the interaction")
    observer = None
    motion = text
    if len(actors) == 2:
        # An intentionally narrow grammar: only a named stationary bystander,
        # never a guess about another mover or a second action.
        match = _OBSERVER.fullmatch(_norm(text))
        if not match or "observer" not in profile:
            return review("use a verified layout and an explicit stationary observer, or one actor")
        motion = match["motion"]
        other = subject_for(match["name"])
        stationary = next((a for a in actors if a["role"] == other), None)
        if stationary is None:
            return review("the stationary observer is not an unambiguous subject")
        slot = next(a for a in actors if a["role"] != other)
        other_spec = cast[other]
        from cartoon.skeleton.skeleton_rig import rig_of
        try:
            front_idle = "front" in rig_of(other_spec["asset"])["capabilities"]["action_views"].get("idle", [])
        except (ValueError, KeyError, TypeError, FileNotFoundError):
            front_idle = False
        if (not front_idle or "height" in other_spec
                or other_spec["asset"] == cast[slot["role"]]["asset"]
                or set(stationary) - {"role", "height", "action"}
                or stationary.get("action", "idle") != "idle"):
            return review("observer needs distinct standardized front-idle artwork and no competing action")
        ox, oy, oh = profile["observer"]
        if other_spec.get("voice_style") in ("bachcha", "bachchi"):
            oh = round(oh * .76, 4)
        observer = dict(role=other, x=ox, y=oy, height=oh, action="idle",
                        character_view="front", facing="left")
    elif len(actors) == 1:
        if _rx(r"(?<!\S)जबकि(?=\s)").search(_norm(text)):
            return review("the stationary observer was not resolved")
        slot = actors[0]
    else:
        return review("use one actor or one mover with an explicit stationary observer")
    role = slot["role"]
    spec = cast[role]
    if not _clear_subject(motion, kind, role, subject_for, carried):
        return review("the moving character is not an unambiguous subject")
    if "height" in spec or not _compatible(slot) or scene.get("props"):
        return review("custom placement, props, facial or posture acting conflicts with this path")
    from cartoon.skeleton.skeleton_rig import supports_grounded_walk
    asset = spec["asset"]
    if not supports_grounded_walk(asset):
        return review(f"{asset} has no grounded side-walk rig")
    child = spec.get("voice_style") in ("bachcha", "bachchi")

    candidate = deepcopy(scene)
    if kind == "door":
        height = profile["child_height"] if child else profile["height"]
        try:
            end = interaction.approach_point(asset, height, profile["end_y"])
        except (ValueError, KeyError, TypeError) as exc:
            return review(f"cannot align the door latch for {asset}: {exc}")
        points = [[profile["start_x"], profile["start_y"], height], end]
    else:
        scale = .76 if child else 1.
        points = [[x, y, round(h*scale, 4)] for x,y,h in profile["points"]]
    x,y,height = points[0]
    slot = dict(role=role, x=x, y=y, height=height, action="walk",
                character_view="side", walk_quality="grounded",
                facing="right" if points[-1][0] > x else "left",
                walk_path=dict(points=points, start=profile["start"], end=profile["end"]))
    candidate.update(actors=[slot] + ([observer] if observer else []), camera={"shots":[{"at":0,"type":"wide"}]},
                     minimum_duration=profile["minimum_duration"],
                     duration=max(scene["duration"], profile["minimum_duration"]))
    if kind == "tree":
        candidate["occluders"] = [{"actors":[role], "points":deepcopy(profile["polygon"])}]
    elif kind == "door":
        candidate["doorway"] = {"actor":role, "open":list(profile["open"]), "enter":list(profile["enter"])}
        candidate["camera"] = deepcopy(profile["camera"])
        candidate["sfx"] = [deepcopy(profile["sfx"])]
    else:
        slot["walk_path"]["turn"] = {"start":profile["turn_start"], "end":profile["turn_end"], "return":mode}
    # Verify the exact expanded identity and geometry before replacing the
    # working default. The normal full preflight still runs afterwards.
    resolved = dict(slot, id=role, asset=asset)
    try:
        validate_path(resolved)
        others = [dict(observer, id=observer["role"], asset=cast[observer["role"]]["asset"])] if observer else []
        interaction.validate(candidate, [resolved] + others)
    except (ValueError, TypeError, KeyError) as exc:
        return review(str(exc))
    scene.update(candidate)
    return True
