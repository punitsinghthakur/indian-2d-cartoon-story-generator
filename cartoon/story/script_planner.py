"""Local Hindi text to editable story JSON. No synthesis or downloads during planning."""
import json
from pathlib import Path
import re
import subprocess

from cartoon.catalog.asset_registry import write_json
from cartoon.story.cast import infer


RULES = json.loads(Path(__file__).with_name("hindi_roles.json").read_text(encoding="utf-8"))
ROLES = {key: (asset, style) for names, asset, style in RULES["characters"]
         for key in names.split("|")}
NARRATORS = {"कथावाचक", "वाचक", "वर्णन", "narrator"}
LABEL = re.compile(r"^([^:：।!?“”\[\]]{1,48})[:：]\s*(.*)$")
NAMED = re.compile(r"^([^:：()]+?)\s*\(([^()]+)\)\s*[:：](.*)$")
INTRO = re.compile(r"(?<!\S)([^\s।,!?]+) नाम (?:का|की) (?:एक )?([^\s।,!?]+)")
NAME_IS = re.compile(r"(?<!\S)([^\s।,!?]+) का नाम ([^\s।,!?]+) (?:था|थी|है)(?=[\s।,!?]|$)")
ATTRIBUTION = re.compile(
    r'([^\s।!?“”",:]+)\s+(?:ने\s+)?(?:कहा|पूछा|बोला|बोली|चिल्लाया|चिल्लाई|जवाब दिया)'
    r'\s*[,ः:]?\s*["“]([^"”]+)["”]')


def words(text):
    return re.findall(r"[^\s।,!?“”\".():;]+", text)


def location(text):
    tokens = set(words(text))
    for names, asset in RULES["locations"]:
        if tokens.intersection(names.split("|")):
            return asset


def sentences(text):
    for sentence in re.split(r"(?<=[।!?])(?![।!?])\s*|(?<=\.)\s+", text):
        parts = sentence.split()
        for i in range(0, len(parts), 45):
            yield " ".join(parts[i:i+45])


def lines(text, warnings):
    """Read labels, simple quoted dialogue and otherwise preserve narration."""
    label = LABEL.match(text)
    if label and not ATTRIBUTION.match(text):
        name, speech = (s.strip() for s in label.groups())
        if not name or not speech:
            raise ValueError(f"Missing speaker or dialogue in {text!r}")
        yield ("narrator" if name in NARRATORS else name), speech.strip('“”"')
        return
    pos = 0
    for match in ATTRIBUTION.finditer(text):
        prefix = text[pos:match.start()].rstrip()
        if pos:
            prefix = prefix.lstrip("।, ")
        # Keep the full attribution if its removal would leave a spoken fragment.
        if prefix and prefix[-1] not in '।!?.':
            prefix += " " + text[match.start():match.start(2)-1].rstrip(" ,ः:") + "।"
        for part in sentences(prefix):
            yield "narrator", part
        yield match[1], match[2].strip()
        pos = match.end()
    tail = text[pos:].strip()
    if pos:
        tail = tail.lstrip("।, ")
    if any(q in tail for q in '“”"'):
        warnings.append(f"Unattributed quote kept as narration: {tail[:70]}")
    for part in sentences(tail):
        yield "narrator", part


def _sections(text, warnings):
    """Paragraphs, explicit locations and location changes define scene boundaries."""
    background = None
    group = []
    duration = 0
    for raw in text.splitlines():
        raw = raw.strip()
        if not raw or (raw.startswith("[") and raw.endswith("]")):
            if group:
                yield background, group
                group, duration = [], 0
            if raw:
                hint = raw[1:-1].strip()
                background = hint if hint.startswith("bg_") else location(hint)
                if not background:
                    warnings.append(f"Unknown location {hint!r}, using village day")
            continue
        for who, speech in lines(raw, warnings):
            if not speech:
                raise ValueError("Empty dialogue")
            place = location(speech) if who == "narrator" else None
            seconds = max(2, len(speech.split())*.55+.8)
            if seconds > 110:
                raise ValueError("Split long dialogue into shorter lines")
            if group and ((place and place != background) or duration+seconds > 110):
                yield background, group
                group, duration = [], 0
            background = place or background
            group.append((who, speech, seconds))
            duration += seconds
    if group:
        yield background, group


def _choose(name, overrides, registry, warnings):
    if name in overrides:
        spec = overrides[name]
        if isinstance(spec, str):
            return {"asset": spec}
        if not isinstance(spec, dict) or not isinstance(spec.get("asset"), str):
            raise ValueError(f"Expected an asset or cast definition for {name}")
        return dict(spec)
    if name in ROLES:
        asset, style = ROLES[name]
        return {"asset": asset, "voice_style": style}
    if name.startswith("char_") or registry.resolve(name):
        return {"asset": name}
    warnings.append(f"Unknown speaker {name!r}. Assign a character with --cast-file")
    return {"asset": "unassigned_" + name}


def _named_roles(text, overrides):
    """Resolve explicit labels and unambiguous introductions before staging."""
    definitions, raw_lines = {}, []
    def bind(name, role):
        if role not in ROLES or not name or name in NARRATORS:
            raise ValueError(f"Invalid role label {name} ({role}). Use --cast-file for custom roles")
        if name in definitions and definitions[name] != role:
            raise ValueError(f"Conflicting roles for {name}")
        definitions[name] = role

    for raw in text.splitlines():
        match = NAMED.match(raw.strip())
        if match:
            name, role, speech = (part.strip() for part in match.groups())
            bind(name, role)
            raw = f"{name}: {speech}"
        elif not LABEL.match(raw.strip()):
            for name, role in INTRO.findall(raw):
                if role in ROLES:
                    bind(name, role)
            for role, name in NAME_IS.findall(raw):
                if role in ROLES:
                    bind(name, role)
        raw_lines.append(raw)
    bindings = {}
    for name, role in definitions.items():
        asset, style = ROLES[role]
        bindings[name] = {"asset": asset, "voice_style": style}
    # A role noun can stand in for a name only if it identifies one person.
    aliases = {}
    for name, role in definitions.items():
        if role not in overrides and role not in definitions:
            aliases[role] = name if role not in aliases else role
    return "\n".join(raw_lines), {**bindings, **overrides}, aliases


def _mentions(phrase, overrides, aliases):
    # Keep the spoken text intact. Omit the role noun of a named introduction
    # from the cast list so two named pupils do not create a third pupil.
    phrase = INTRO.sub(lambda m: m[1] if m[2] in ROLES else m[0], phrase)
    phrase = NAME_IS.sub(lambda m: m[2] if m[1] in ROLES else m[0], phrase)
    return [aliases.get(w, w) for w in words(phrase) if w in overrides or w in ROLES]


def _narrated_action(name, text):
    # Match the grammatical subject next to the cue, not every bystander.
    cues = {"nod": "सिर हिलाया", "namaste": "नमस्ते", "point": "इशारा किया",
            "walk": "चलकर आ", "run": "दौड़कर आ"}
    for action, cue in cues.items():
        if re.search(r"(?:^|\s)" + re.escape(name) + r"(?: ने)? " + cue, text):
            return action


def _stage(names, speech, cast, registry, warnings):
    actors = []
    for index, name in enumerate(names):
        entry = registry.resolve(cast[name]["asset"])
        actor = {"role": name}
        if cast[name].get("voice_style") in ("bachcha", "bachchi") and "height" not in cast[name]:
            actor["height"] = min(.63, 2.1/len(names))
        actors.append(actor)
        if not entry or entry["renderer"] not in ("skeleton_rig", "legacy_actor", "village_rig"):
            continue
        beats = []
        for i, line in enumerate(speech, 1):
            tokens = words(line["text"])
            if line["speaker"] == name:
                if tokens and tokens[0] in ("हाँ", "हां", "ठीक", "जी"):
                    action = "nod"
                elif "?" in line["text"] or line["emotion"] in ("angry", "surprised"):
                    action = "gesture"
                else:
                    continue
            elif line["speaker"] == "narrator":
                action = _narrated_action(name, line["text"])
                if not action:
                    continue
            else:
                continue
            if action not in entry.get("actions", []):
                warnings.append(f"{name}: {action} unavailable, keeping default acting")
                continue
            beat = {"at":{"line":i}, "action":action}
            if action in ("walk", "run"):
                # Only one entrance per scene. Stay in the actor's own lane.
                if "x" in actor:
                    warnings.append(f"{name}: review repeated entrance")
                    continue
                dest = (index+.5)/len(names)
                step = min(.26, .24/len(names))
                actor["x"] = dest-step if dest <= .5 else dest+step
                beat["end_x"] = dest
            beats.extend([beat, {"at":{"line":i, "edge":"end"}, "action":"idle"}])
        if beats:
            actor["beats"] = beats
    return actors


def plan(text, registry, overrides=None):
    text = text.lstrip("\ufeff").strip()
    title = "हिंदी कहानी"
    if text.startswith("#"):
        heading, _, text = text.partition("\n")
        title = heading.lstrip("# ").strip() or title
    if overrides is None:
        overrides = {}
    if not isinstance(overrides, dict):
        raise ValueError("Cast file must map names to character assets")
    text, overrides, aliases = _named_roles(text, overrides)
    warnings, scenes, cast = [], [], {}
    for background, group in _sections(text, warnings):
        if not background:
            warnings.append(f"Scene {len(scenes)+1}: no location cue, using village day")
        names, speech = [], []
        cursor = .4
        for who, phrase, seconds in group:
            who = aliases.get(who, who)
            mentions = [who] if who != "narrator" else _mentions(phrase, overrides, aliases)
            for name in mentions:
                if name not in names:
                    names.append(name)
                if name not in cast:
                    cast[name] = _choose(name, overrides, registry, warnings)
            speech.append({"speaker":who, "text":phrase, "start":round(cursor, 3),
                           "end":round(cursor+seconds-.2, 3), "emotion":infer(phrase, "neutral")})
            cursor += seconds
        if len(names) > 4:
            warnings.append(f"Scene {len(scenes)+1}: check spacing of {len(names)} actors")
        assets = [cast[name]["asset"] for name in names]
        if len(set(assets)) < len(assets):
            warnings.append(f"Scene {len(scenes)+1}: multiple roles share artwork, review cast")
        actors = _stage(names, speech, cast, registry, warnings)
        if not actors:
            warnings.append(f"Scene {len(scenes)+1}: narration only, no recognized characters")
        dialogue = any(line["speaker"] != "narrator" for line in speech)
        scene = {"background":background or "bg_village_day", "duration":round(cursor+.3, 3),
                 "actors":actors, "speech":speech,
                 "camera":{"mode":"auto"} if dialogue else {"zoom":1.08, "pan":.02}}
        narration = " ".join(phrase for who, phrase, _ in group if who == "narrator")
        if scene["background"] in ("bg_village_day", "bg_village_market", "bg_farm_field",
                                    "bg_village_path", "bg_river_bank", "bg_forest_clearing"):
            for cue, weather in (("बारिश होने लगी", "rain"), ("बारिश हो रही", "rain"),
                                 ("कोहरा छा", "fog"), ("बर्फ गिर", "snow")):
                if cue in narration:
                    scene["atmosphere"] = {"weather": weather}
                    break
        if scenes:
            scene["transition"] = {"type":"dissolve", "seconds":.35}
        scenes.append(scene)
    if not scenes:
        raise ValueError("Script contains no narration or dialogue")
    story = {"title":title, "version":"0.5.7", "scenes":scenes,
             "settings":{"pacing":{"timing":"auto", "sceneLead":.4, "sceneTail":.4}}}
    if cast:
        story["cast"] = cast
    return story, list(dict.fromkeys(warnings))


def prepare(source, output, registry, cast_file=None):
    overrides = json.loads(cast_file.read_text(encoding="utf-8-sig")) if cast_file else None
    story, warnings = plan(source.read_text(encoding="utf-8-sig"), registry, overrides)
    path = output.with_suffix(".story.json")
    report_path = output.with_suffix(".plan.json")
    if cast_file and cast_file.resolve() in (path.resolve(), report_path.resolve(), output.resolve()):
        raise ValueError("Choose an output name that will not overwrite the cast file")
    report = registry.preflight(story)
    write_json(path, story)
    write_json(report_path, {"warnings":warnings, "preflight":report})
    print(f"Planned {len(story['scenes'])} scenes in {path}. Report: {report_path}")
    for warning in warnings:
        print("Review:", warning)
    if not report["ready_to_render"]:
        raise ValueError(f"Resolve script issues in {report_path} before rendering")
    return path


def check_video(path, width, height, fps, sound):
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams",
                                   "-of", "json", str(path)])
    streams = {row["codec_type"]:row for row in json.loads(raw)["streams"]}
    video = streams.get("video", {})
    if (video.get("width"), video.get("height")) != (width, height) or int(video.get("nb_frames", 0)) < 1:
        raise ValueError("Missing video frames or wrong output dimensions")
    duration = float(video["duration"])
    if sound and ("audio" not in streams or
                  abs(float(streams["audio"]["duration"])-duration) > max(.1, 2/fps)):
        raise ValueError("Missing audio or audio and video durations differ")
    write_json(path.with_suffix(".qa.json"), dict(width=width, height=height,
               frames=int(video["nb_frames"]), duration=duration, audio="audio" in streams))
