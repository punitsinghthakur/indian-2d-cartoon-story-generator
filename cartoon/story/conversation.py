"""Scene-local conversation direction, evaluated from paced dialogue on each frame."""
from math import sin, pi

from cartoon.voice.voice_settings import GENDERS


def validate(scene, actors):
    lines = scene.get("speech", [])
    if not isinstance(lines, list):
        return
    if "conversation" not in scene and not any(
            isinstance(line, dict) and "addressed_to" in line for line in lines):
        return
    group = scene.get("conversation")
    if (not isinstance(group, list) or len(group) < 2 or
            not all(isinstance(i, str) and i.strip() for i in group) or len(set(group)) != len(group)):
        raise ValueError("conversation needs at least two distinct actor IDs")
    for ident in group:
        matches = [a for a in actors if isinstance(a, dict) and a.get("id", a.get("asset")) == ident]
        if len(matches) != 1 or ident == "narrator":
            raise ValueError(f"Unknown or ambiguous conversation actor: {ident}")
        a = matches[0]
        if not (a.get("_cast_speaker") or a.get("facial_animation") or
                (a.get("performance") == "natural" and a.get("character_view", "three_quarter") == "three_quarter")):
            raise ValueError(f"{ident}: enable facial_animation or three_quarter natural performance")
    for i, line in enumerate(lines):
        if not isinstance(line, dict) or "addressed_to" not in line:
            continue
        speaker = line.get("speaker", "auto")
        if isinstance(speaker, str) and speaker in GENDERS | {"auto"}:
            speaker = line.get("character", line.get("actor"))
        target = line["addressed_to"]
        if speaker not in group or target not in group or speaker == target:
            raise ValueError(f"speech[{i}]: addressed_to needs two different conversation participants")


def _partner(scene, turns, index):
    speaker = turns[index]["character"]
    group = scene["conversation"]
    lines = scene.get("speech", [])
    if index < len(lines) and "addressed_to" in lines[index]:
        return lines[index]["addressed_to"]
    # Reply to the last speaker, or look to the next one on the opening line.
    for indices in (range(index-1, -1, -1), range(index+1, len(turns))):
        for j in indices:
            other = turns[j]["character"]
            if other in group and other != speaker:
                return other
    return next(i for i in group if i != speaker)


def direct(scene, actors, t):
    """Return per-actor (screen gaze, nod, nod elapsed). Never mutate story data."""
    from cartoon.story.choreography import beat_pose
    from cartoon.rigs.animation import smooth

    group = scene["conversation"]
    turns = scene.get("_speech_activity", ())
    active = [i for i, row in enumerate(turns)
              if row["character"] in group and row["start"] <= t < row["end"] + .32]
    if not active:
        return {}
    positions = {a.get("id", a["asset"]): beat_pose(a, t, scene)[0] for a in actors
                 if a.get("id", a["asset"]) in group}
    live = [i for i in active if t < turns[i]["end"]]
    latest = max(live or active, key=lambda j: turns[j]["start"])
    speaking = {turns[i]["character"]: i for i in sorted(live, key=lambda j: turns[j]["start"])}
    partners = {i: _partner(scene, turns, i) for i in {latest, *speaking.values()}}
    result = {}
    for order, ident in enumerate(group):
        # Overlapping speakers keep their own targets. Listeners follow the latest voice.
        i = speaking.get(ident, latest)
        row = turns[i]
        start, end = row["start"], row["end"]
        speaker = row["character"]
        partner = partners[i]
        target = partner if ident == speaker else speaker
        delay = 0 if ident == speaker else .04 + .035 * (order % 4)
        weight = smooth((t-start-delay)/.16) * smooth((end+.32-t)/.24)
        dx = positions[target] - positions[ident]
        gaze = 2 * max(-1., min(1., dx/.09)) * weight
        # Only the addressee acknowledges the line. Keep short interjections still.
        elapsed = t - (end-.75)
        nod = 0.
        if ident == partner and end-start >= 1.15 and 0 < elapsed < .62:
            nod = .85 * sin(pi*elapsed/.62)**2
        result[ident] = (gaze, nod, elapsed)
    return result
