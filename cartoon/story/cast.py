"""Expand a story's reusable role definitions into ordinary actors and dialogue."""
from copy import deepcopy
import re
import unicodedata

from cartoon.voice.delivery import DELIVERY
from cartoon.voice.voice_settings import GENDERS


# Deliberately conservative cues. A line override always wins. The first
# emotion with a cue wins; a cue ending in "*" is a word stem ("घबरा*" also
# matches "घबराया"), any other cue a whole word or phrase.
CUES = {
    "scared": ("डर लग*", "डर गया", "डर गई", "डर गयी", "डरा हुआ", "डरी हुई", "डर के मारे", "बचाओ", "भूत",
               "भागो", "खतरा", "काँप*", "कांप*", "सहम*", "घबरा*", "चीख*", "डरावन*", "बाप रे"),
    "angry": ("गुस्सा", "गुस्से", "क्रोध*", "चुप रह", "चुप हो", "बस करो", "खबरदार", "हिम्मत कैसे", "नाराज़",
              "नाराज", "बदतमीज़*", "बदतमीज*", "शर्म नहीं", "निकल जाओ", "दफा हो", "बहुत हुआ", "बेवकूफ़", "बेवकूफ",
              "मूर्ख"),
    "sad": ("दुख", "दुःख", "दुखी", "उदास*", "रो रहा", "रो रही", "रोने लग*", "आँसू", "आंसू", "अफसोस", "अफ़सोस",
            "खो गया", "खो गई", "बेचारा", "बेचारी", "दिल टूट*"),
    "happy": ("खुश", "खुशी", "वाह", "शाबाश", "बधाई", "कमाल", "मज़ा", "मजा", "मिल गया", "मिल गई", "धन्यवाद",
              "शुक्रिया", "हँस*", "हंसने*", "हंसते*", "हंसी", "हंसा", "मुस्कुरा*", "मुस्करा*", "बहुत अच्छा",
              "जीत गए", "जीत गया", "जीत गई", "स्वादिष्ट", "बढ़िया"),
    "surprised": ("हैरान", "सच में", "अचानक", "ये कैसे", "अरे", "क्या हुआ", "सचमुच", "चौंक*", "विश्वास नहीं",
                  "यकीन नहीं", "हे भगवान"),
}
NEGATED = re.compile(unicodedata.normalize("NFC", r"(?:डर नहीं लग|डर मत|खुश नहीं|गुस्सा नहीं|गुस्सा मत|नाराज़? मत|नाराज़? नहीं|"
                     r"डरने की कोई बात नहीं|उदास मत|उदास नहीं|दुखी मत|दुखी नहीं|रोओ मत|रो मत|घबराओ मत|"
                     r"घबराने की कोई बात नहीं)"))


def _norm(text):
    return unicodedata.normalize("NFC", " ".join(text.split()))


def infer(text, mood):
    text = NEGATED.sub("", _norm(text))
    for emotion, cues in CUES.items():
        for cue in cues:
            stem = cue.endswith("*")
            cue = _norm(cue.rstrip("*"))
            if re.search(r"(?:^|[\s।!?.,])" + cue + ("" if stem else r"(?=$|[\s।!?.,])"), text):
                return emotion
    # "?!" or a bare "क्या?" is astonishment even without a word for it.
    if re.search(r"\?!|!\?", text) or re.fullmatch(r"क्या\s*[?!]+", text):
        return "surprised"
    return mood


def speaker(line):
    name = line.get("speaker", "auto")
    if name in ("auto", "male", "female"):
        name = line.get("character", line.get("actor"))
    if name is not None and (not isinstance(name, str) or not name.strip()):
        raise ValueError("Expected a speaker ID")
    return None if name == "narrator" else name


def actor_for(slot, cast, index, count, registry):
    if not isinstance(slot, dict):
        raise ValueError("Each cast placement must be an object")
    role = slot.get("role")
    if "role" not in slot:
        ident = slot.get("id", slot.get("asset"))
        if not isinstance(ident, str):
            raise ValueError("Expected a role or an asset")
        if ident in cast:
            raise ValueError("Use role to place a cast member")
        return slot
    if not isinstance(role, str) or role not in cast:
        raise ValueError(f"Unknown cast role: {role}")
    if set(slot) & {"id", "asset", "gender", "voice_style"}:
        raise ValueError(f"{role}: define identity and voice once in cast")
    actor = {**cast[role], **slot, "id": role}
    del actor["role"]
    x = (index + .5) / count
    actor.setdefault("x", x)
    actor.setdefault("height", min(.81, 2.35 / count))
    actor.setdefault("y", .95)
    for key in ("x", "y", "height"):
        value = actor[key]
        if type(value) not in (float, int) or not 0 <= value <= 1 or (key == "height" and not value):
            raise ValueError(f"{role}: invalid {key}")
    beats = actor.get("beats", [])
    if not isinstance(beats, list) or not all(isinstance(b, dict) for b in beats):
        raise ValueError(f"{role}: expected a list of beats")
    actor.setdefault("facing", "right" if actor["x"] <= .5 else "left")
    entry = registry.resolve(actor["asset"])
    if not entry:
        return actor  # Keep the normal missing-asset preflight report.
    if entry["type"] != "character":
        raise ValueError(f"{role}: expected a character asset")
    if "talk" in entry.get("actions", []):
        actor["_cast_speaker"] = True
    if entry["renderer"] == "skeleton_rig":
        actor.setdefault("character_view", "front")
        if actor["character_view"] != "back":
            actor.setdefault("facial_animation", True)
    elif not actor.get("held_props") and actor.get("character_view", "three_quarter") == "three_quarter":
        from cartoon.rigs.village_rig import CONTINUOUS_HUMANS
        if ((entry["renderer"] == "legacy_actor" and {"talk", "nod"} <= set(entry["actions"]))
                or entry["id"] in CONTINUOUS_HUMANS):
            actor.setdefault("performance", "natural")
    return actor


def face_for(actor, entry, emotion):
    if "expression" in actor or any("expression" in b for b in actor.get("beats", [])):
        actor["_authored_face"] = True
        return "authored"
    if actor.get("facial_animation"):
        return emotion
    options = entry.get("expressions", [])
    face = "neutral"
    if entry["renderer"] in ("legacy_actor", "village_rig"):
        if emotion in options:
            face = emotion
        elif emotion in ("sad", "angry", "scared") and "concerned" in options:
            face = "concerned"
    actor.setdefault("_cast_faces", {})[emotion] = face
    return face


def expand(story, registry):
    """Resolve once before preflight, voice planning and rendering. Leave old JSON alone."""
    from cartoon.story.dialogue_staging import apply
    if "cast" not in story:
        return apply(story, registry)
    story = deepcopy(story)
    cast = story.pop("cast")
    if not isinstance(cast, dict) or not cast:
        raise ValueError("cast must map role IDs to character definitions")
    for role, spec in cast.items():
        if not isinstance(role, str) or not role.strip() or role in GENDERS | {"auto", "narrator"}:
            raise ValueError(f"Invalid cast role: {role}")
        if isinstance(spec, str):
            spec = cast[role] = {"asset": spec}
        if (not isinstance(spec, dict) or not isinstance(spec.get("asset"), str)
                or set(spec) - {"asset", "height", "voice_style", "gender"}):
            raise ValueError(f"{role}: use asset and optional height, voice_style, gender")
        if "gender" in spec and spec["gender"] not in ("male", "female"):
            raise ValueError(f"{role}: invalid gender")
        if "voice_style" in spec:
            from cartoon.voice.voice_styles import STYLES
            if not isinstance(spec["voice_style"], str) or spec["voice_style"] not in STYLES:
                raise ValueError(f"{role}: invalid voice_style")

    report = []
    for n, scene in enumerate(story["scenes"], 1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {n} must be an object")
        mood = scene.get("mood", "neutral")
        if not isinstance(mood, str) or mood not in DELIVERY:
            raise ValueError(f"Scene {n}: invalid mood")
        lines = scene.get("speech", [])
        if not isinstance(lines, list) or not all(isinstance(line, dict) for line in lines):
            raise ValueError(f"Scene {n}: speech must be a list of objects")
        if "actors" not in scene:
            names = dict.fromkeys(filter(None, map(speaker, lines)))
            for line in lines:
                target = line.get("addressed_to")
                if isinstance(target, str):
                    names.setdefault(target)
            scene["actors"] = [{"role": name} for name in names]
        slots = scene["actors"]
        if not isinstance(slots, list):
            raise ValueError(f"Scene {n}: actors must be a list")
        actors = scene["actors"] = [actor_for(slot, cast, i, len(slots), registry)
                                    for i, slot in enumerate(slots)]
        by_id = {a.get("id", a.get("asset")): a for a in actors}
        if len(by_id) != len(actors):
            raise ValueError(f"Scene {n}: duplicate actor ID")
        group = [key for key, a in by_id.items() if key in cast and a.get("_cast_speaker")]
        if len(group) >= 2:
            scene.setdefault("conversation", group)
        for j, line in enumerate(lines, 1):
            who = speaker(line)
            if who is None:
                continue
            if who not in by_id:
                raise ValueError(f"Scene {n}: speaker {who} is absent")
            if who not in cast:
                continue
            actor = by_id[who]
            entry = registry.resolve(actor["asset"])
            if not entry:
                continue
            if not isinstance(line.get("text"), str):
                raise ValueError(f"Scene {n}, line {j}: expected text")
            if "emotion" not in line:
                line["emotion"] = infer(line["text"], mood)
            emotion = line["emotion"]
            if not isinstance(emotion, str) or emotion not in DELIVERY:
                raise ValueError(f"Scene {n}, line {j}: invalid emotion")
            face = face_for(actor, entry, emotion)
            report.append(dict(scene=n, line=j, role=who, asset=entry["id"],
                               emotion=emotion, face=face, limited=face not in ("authored", emotion),
                               recorded=bool(line.get("audio"))))
    story["_cast_report"] = report
    return apply(story, registry)
