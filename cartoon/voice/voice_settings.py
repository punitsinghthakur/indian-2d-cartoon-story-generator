"""Port of Sanatan's narrator/character/profile voice selection to the 2D schema.

No Sanatan runtime dependency: this module owns the 2D JSON adapter.
"""
from cartoon.paths import PROJECT_ROOT
import json
import os
from pathlib import Path

ROOT = PROJECT_ROOT
GENDERS = {"male", "female"}
ENGINE_ALIASES = {"indic": "indictts", "auto": "indictts", "indictts": "indictts",
                  "espeak": "espeak", "kokoro": "kokoro", "none": "none"}
PROFILE_FIELDS = {"gender", "speaker"}

def resolve_engine(request=None, env=None):
    env = os.environ if env is None else env
    value = (request or "auto").strip().lower()
    if value == "auto":
        value = (env.get("VOICE_ENGINE", "").strip().lower() or "indictts")
    if value not in ENGINE_ALIASES:
        raise ValueError(f"Unsupported voice engine: {value}")
    return ENGINE_ALIASES[value]

def _settings(value, location):
    if not isinstance(value, dict):
        raise ValueError(f"{location} settings must be an object")
    return value

def _profile(value, profiles, location):
    if isinstance(value, str):
        if value in GENDERS:
            return {"gender": value}
        value = profiles.get(value)
    if not isinstance(value, dict):
        raise ValueError(f"{location}: invalid voice profile")
    if set(value)-PROFILE_FIELDS:
        raise ValueError(f"{location}: unsupported Indic-TTS profile field: {set(value)-PROFILE_FIELDS}")
    if "gender" in value and value["gender"] not in GENDERS:
        raise ValueError(f"{location}: invalid voice gender")
    if "speaker" in value and (not isinstance(value["speaker"], str) or not value["speaker"].strip()):
        raise ValueError(f"{location}: speaker name must be nonempty")
    return value

def _merge(p, extra):
    if "gender" in extra and extra["gender"]!=p.get("gender") and "speaker" not in extra:
        p.pop("speaker",None)
    p.update(extra)

def _assign_voices(rows, engine):
    """Share a stable voice across scenes, reserving any authored speakers first."""
    choices = {}
    if engine == "kokoro":
        from cartoon.voice.kokoro import VOICES
        choices = VOICES
    used, assigned = {}, {}
    for row, automatic in rows:
        if not automatic:
            model = row.get("model", row["gender"])
            default = choices.get(model, (None,))[0]
            used.setdefault(model, []).append((row["speaker"] or default, row.get("style", "samanya"), 0))
    for row, automatic in rows:
        if not automatic:
            continue
        model = row.get("model", row["gender"])
        style = row.get("style", "samanya")
        key = (row["character"], model, style)
        if key not in assigned:
            taken = used.setdefault(model, [])
            # Prefer a different native speaker. Only vary pitch when a
            # native speaker and delivery style would otherwise repeat.
            candidates = [(speaker, style, variant) for variant in (0, -1, 1, -2, 2)
                          for speaker in choices.get(model, (None,))]
            selected = min(candidates, key=lambda c: (
                taken.count(c), abs(c[2]), sum(s == c[0] for s, _, _ in taken)))
            assigned[key] = selected
            taken.append(selected)
        row["speaker"], _, variant = assigned[key]
        if variant:
            row["voiceVariant"] = variant


def voice_plan(story, channel=None, engine=None):
    # CI resolves the engine before installing NumPy and the audio dependencies.
    from cartoon.voice.delivery import controls
    from cartoon.catalog.asset_registry import registry
    if "cast" in story:
        from cartoon.story.cast import expand
        story = expand(story, registry())
    if channel is None:
        channel=json.loads((ROOT/"channel.config.json").read_text(encoding="utf-8"))
    defaults=_settings(channel.get("settings", {}), "Channel")
    override=_settings(story.get("settings", {}), "Story")
    auto = override.get("autoVoices", False)
    if not isinstance(auto, bool):
        raise ValueError("autoVoices must be true or false")
    rows = []
    profiles={**_settings(defaults.get("voiceProfiles",{}),"Global profiles"), **_settings(override.get("voiceProfiles",{}),"Story profiles")}
    genders={**_settings(defaults.get("characterGenders",{}),"Global characters"), **_settings(override.get("characterGenders",{}),"Story characters")}
    for key,value in genders.items():
        if value not in GENDERS:
            raise ValueError(f"Character {key}: invalid gender")
    for key,value in profiles.items():
        _profile(value, {}, f"Profile {key}")
    from cartoon.voice.voice_styles import STYLES,check
    voices={**_settings(defaults.get("characterVoices",{}),"Global voices"), **_settings(override.get("characterVoices",{}),"Story voices")}
    for key,value in voices.items():check(value,f"Character {key}")
    narrator=override.get("narrator", defaults.get("narrator", "male"))
    narrator_profile={"gender":"male", **_profile(narrator,profiles,"Narrator")}
    result=[]
    for i,scene in enumerate(story["scenes"]):
        actors={};styles={}
        explicit={a.get("id",a["asset"]):"gender" in a or a.get("id",a["asset"]) in override.get("characterGenders",{}) for a in scene.get("actors",[])}
        for a in scene.get("actors",[]):
            name=a.get("id",a["asset"])
            gender=a.get("gender",genders.get(name,genders.get(a["asset"],registry().gender(a["asset"]))))
            if gender not in GENDERS:
                raise ValueError(f"Actor {name}: invalid gender")
            if name in actors:
                raise ValueError(f"Scene {i+1}: duplicate actor ID {name}; give distinct id fields")
            actors[name]=gender
            # Actor field, then actor ID, then the asset (canonical or legacy ID).
            canonical=(registry().resolve(a["asset"]) or {}).get("id",a["asset"])
            style=a.get("voice_style",voices.get(name,voices.get(a["asset"],voices.get(canonical,(registry().resolve(canonical) or {}).get("voice_style")))))
            if style is not None:styles[name]=check(style,f"Actor {name}")
        scene_plan=[]
        for j,line in enumerate(scene.get("speech",[])):
            where=f"scene-{i+1:02d}-line-{j+1:02d}"
            # Existing speaker=male/female remains valid. The public 2D schema also
            # accepts actor IDs, or speaker=auto plus a character/actor ID.
            selector=line.get("speaker","auto")
            character=line.get("character",line.get("actor"))
            if not isinstance(selector,str) or not selector.strip():
                raise ValueError(f"{where}: invalid speaker selector")
            if selector not in GENDERS|{"auto","narrator"}:
                if character is not None and character != selector:
                    raise ValueError(f"{where}: conflicting character and speaker")
                character=selector
            if selector=="narrator" and character is not None:
                raise ValueError(f"{where}: narrator cannot have a character")
            if character is not None:
                if character not in actors:
                    raise ValueError(f"{where}: character {character!r} is not in this scene")
                p={"gender":actors[character]}
                if character in profiles:
                    _merge(p,_profile(profiles[character],profiles,where))
            else:
                p=dict(narrator_profile)
                # Same as Sanatan: scene voiceProfile is a narration override.
                if scene.get("voiceProfile") is not None:
                    _merge(p,_profile(scene["voiceProfile"],profiles,where))
            style=styles.get(character) if character is not None else voices.get("narrator")
            # A child style starts from another native voice unless the story
            # chose this character's voice explicitly.
            model=STYLES[style].get("model") if style and character not in profiles and not explicit.get(character) and selector not in GENDERS and line.get("voiceProfile") is None else None
            if selector in GENDERS:
                _merge(p,{"gender":selector})
            if line.get("voiceProfile") is not None:
                _merge(p,_profile(line["voiceProfile"],profiles,where))
            row={"id":where,"character":character or "narrator","gender":p["gender"],"speaker":p.get("speaker")}
            row.update(controls(line))
            if style:row["style"]=style
            # "gender" describes the character; "model" is the native voice used.
            if model and model!=p["gender"]:row["model"]=model;row["speaker"]=None
            if auto and not line.get("audio"):
                rows.append((row, character is not None and character not in profiles and line.get("voiceProfile") is None
                             and selector not in GENDERS and row["speaker"] is None))
            scene_plan.append(row)
        result.append(scene_plan)
    if rows and engine in ("kokoro", "indictts"):
        _assign_voices(rows, engine)
    return result
