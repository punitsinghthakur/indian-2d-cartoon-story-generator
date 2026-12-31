"""CPU-only 2D pose/sprite compositor. Coordinates are normalized to canvas."""
from cartoon.paths import PROJECT_ROOT
import argparse, json, math, os, shutil, subprocess, tempfile, wave
from collections import deque
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
import numpy as np
from cartoon.voice.voice import DEFAULT_MODEL_DIR, IndicVoice
from cartoon.voice.voice_settings import resolve_engine, voice_plan
from cartoon.voice import voice_styles, delivery
from cartoon.story.pacing import compact_silences, pace_scene
from cartoon.rigs.animation import frame_actor
from cartoon.story.choreography import directed_actor, directed_village_actor, directed_domestic_actor, directed_stride_actor, directed_skeleton_actor, village_sockets, ACTIONS, EXPRESSIONS, cue_time
from cartoon.catalog.asset_registry import registry, write_json, HAND_PROPS
from cartoon.scene.atmosphere import scene_atmosphere,world_effects
from cartoon.scene import camera, environment, interaction
from cartoon.rigs.horror_cast import at_night,dim_variant
from cartoon.story.prop_tracks import active_state,actor_with_tracks,track_dimensions,validate_contacts

ROOT = PROJECT_ROOT
ASSETS = ROOT / "assets"
BACKGROUNDS = {"village", "path", "river", "well"}
ACTORS = {"farmer", "woman", "elder", "cow", "calf", "pigeon"}
RATE = 22050

def read_story(path):
    story = json.loads(Path(path).read_text(encoding="utf-8"))
    registry().assert_ready(story)
    if "cast" in story or (isinstance(story.get("settings"), dict) and story["settings"].get("dialogueStaging") == "front"):
        from cartoon.story.cast import expand
        story = expand(story, registry())
    scenes = story.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("scenes must be a nonempty array")
    for s in scenes:
        if not 0 < s["duration"] <= 120:
            raise ValueError("Invalid duration")
        for a in s.get("actors", []):
            if a.get("action", "idle") not in ACTIONS:
                raise ValueError("Unknown action")
            if not 0 < a["height"] <= 1 or not 0 <= a["x"] <= 1 or not 0 <= a["y"] <= 1:
                raise ValueError("Actor positions/heights must be normalized")
            if not 0 <= a.get("start", 0) <= s["duration"]:
                raise ValueError("Actor start outside scene")
            if not 0 <= a.get("end_x", a["x"]) <= 1:
                raise ValueError("Actor end_x outside canvas")
            beats=a.get("beats",[])
            if not isinstance(beats,list):raise ValueError("beats must be a list")
            for b in beats:
                if b.get("action","idle") not in ACTIONS or b.get("expression","neutral") not in EXPRESSIONS:
                    raise ValueError("Invalid beat action/expression")
                if not 0<=b.get("end_x",a["x"])<=1:raise ValueError("Invalid beat end_x")
                at=b.get("at")
                if isinstance(at,(int,float)):
                    if not 0<=at<=1:raise ValueError("Beat fraction must be 0..1")
                elif not isinstance(at,dict) or not isinstance(at.get("line"),int) or not 1<=at["line"]<=len(s.get("speech",[])) or at.get("edge","start") not in ("start","end"):
                    raise ValueError("Invalid beat speech anchor")
            times=[cue_time(b["at"],s) for b in beats]
            if any(n<p for p,n in zip(times,times[1:])):raise ValueError("Beats must be ordered")
        for line in s.get("speech", []):
            if not 0 <= line["start"] < line["end"] <= s["duration"] or not line.get("text", "").strip():
                raise ValueError("Invalid speech interval or empty text")
    for s in scenes:
        validate_contacts(s,960,540)
        if "music" in s:
            from cartoon.voice.soundtrack import path_for
            path_for(s["music"],Path(path).parent)
    voice_plan(story)
    return story

@lru_cache(maxsize=32)
def picture(name):
    return Image.open(ASSETS / name).convert("RGBA")

@lru_cache(maxsize=256)
def pose(name, height, facing):
    original = picture(name + ".png")
    sprite = original.resize((round(original.width * height / original.height), height), Image.Resampling.LANCZOS)
    return ImageOps.mirror(sprite) if facing == "left" else sprite

def sample_actor(a, t, duration):
    start = a.get("start", 0)
    elapsed = max(0, t-start)
    action = a.get("action", "idle") if t >= start else "idle"
    progress = min(1, elapsed / max(.01, a.get("move_seconds", duration-start)))
    moving = action in ("walk", "fly") and progress < 1
    name = a["asset"]
    if name == "farmer":
        if action in ("gesture", "talk"): name = "farmer_gesture"
        elif moving and int(elapsed*3) % 2: name = "farmer_walk"
    x = a["x"] + (a.get("end_x", a["x"]) - a["x"]) * progress
    bob = math.sin(elapsed*math.tau*2.2)*.006 if moving else math.sin(elapsed*2)*.0015
    if action == "fly": bob += math.sin(elapsed*3)*.025
    return name, x, bob, action

@lru_cache(maxsize=48)
def registered_picture(path):
    with Image.open(path) as im:return im.convert("RGBA")

@lru_cache(maxsize=2)
def _background(path, width, height, crop=None):
    """Keep only working-size plates. Each frame paints on a private copy."""
    with Image.open(path) as im:
        box = None
        if crop:
            left, top, size = crop
            box = (left*im.width, top*im.height, (left+size)*im.width, (top+size)*im.height)
        return im.convert("RGBA").resize((width, height), Image.Resampling.LANCZOS, box=box)

@lru_cache(maxsize=4)
def _overcast_background(path, width, height, strength, crop=None):
    """V0.6.2: the plate under rain clouds (environment.overcast), made once."""
    return environment.overcast(_background(path, width, height, crop), strength)


def _room_crop(scene):
    # The painted cot starts at 66% of the hut. Keep the open floor and
    # window when the scene supplies its own functional seat or bed.
    if scene["background"] == "bg_hut_interior" and any(
            p["asset"] == "prop_charpai" for p in scene.get("props", ())):
        return (0., .17, .65)

@lru_cache(maxsize=128)
def resized_cutout(path,height,facing="right"):
    im=registered_picture(path)
    im=im.resize((max(1,round(im.width*height/im.height)),height),Image.Resampling.LANCZOS)
    return ImageOps.mirror(im) if facing=="left" else im

def idle_cutout_height(height,t,identity,kind):
    """Gentle whole-cutout breathing with the feet planted; NOT a limb rig.
    Deterministic phase offsets avoid identical motion across a crowd.
    """
    phase=sum((i+1)*ord(c) for i,c in enumerate(identity)) % 360 * math.pi/180
    amplitude=.009 if kind=="character" else .012
    return max(1,round(height*(1+amplitude*math.sin(t*math.tau/3.4+phase))))

def static_place(canvas,item,width,height,reg,t=0.,duration=None,night=False,env=None):
    entry=reg.entry(item["asset"]);hh=max(1,round(height*item["height"]))
    x=item["x"]
    if "motion" in item:
        from cartoon.scene.vehicle_motion import position, sprite as vehicle_sprite
        x,distance,facing=position(item,t,duration)
        sprite=vehicle_sprite(entry["id"],hh,facing,distance*width)
    elif entry.get("prop_motion")=="flame_flicker":
        from cartoon.scene.ritual_prop_motion import sprite as flicker_sprite
        sprite=flicker_sprite(entry["id"],hh,item.get("facing","right"),t)
    else:sprite=resized_cutout(str(reg.safe_path(entry["file"])),hh,item.get("facing","right"))
    if night and entry["id"]!="prop_old_lantern" and entry.get("prop_motion")!="flame_flicker":sprite=at_night(sprite)
    px=round(width*x);py=round(height*item["y"])
    if env:
        environment.shadow(canvas,sprite,px,py,sprite.width//2,sprite.height,env)
    canvas.alpha_composite(sprite,(px-sprite.width//2,py-sprite.height))

def variant_sprite(actor,entry,t,scene,hh,width):
    """Base rig pose + registered horror look. Keeps the story's actor ID."""
    from cartoon.rigs.horror_cast import apply_look,hover,visibility
    from cartoon.views.character_views import select_view
    from cartoon.views.view_eyes import blink
    ident=actor.get("id",actor["asset"]);look=entry["look"];glow="eyes" in look;view,facing=select_view(actor)
    lid=blink(ident,t) if glow and view!="three_quarter" else 0
    # Glowing eyes are drawn here, so the base must not blink underneath.
    a={**actor,"asset":entry["base"],"id":ident,**({"_glowing_eyes":True} if glow else {}),"_lid":lid if glow else blink(ident,t)}
    sprite,anchor,foot,x,bob,action,sw=directed_village_actor(a,t,scene,hh,width)
    sprite,anchor,foot=apply_look(sprite,anchor,foot,entry,view,facing,hh,t,lid,ident,visibility(actor,t,scene["duration"]))
    if "spirit" in look:bob+=hover(ident,t,hh)/(width*9/16);action="float"
    return sprite,anchor,foot,x,bob,action,sw

@lru_cache(maxsize=128)
def art_width_ratio(path):
    """Width/height of the painted body of an actor's registered art."""
    try:
        with Image.open(path) as im:
            bounds=im.getchannel("A").getbbox() if "A" in im.getbands() else None
    except OSError:
        bounds=None
    return (bounds[2]-bounds[0])/max(1,bounds[3]-bounds[1]) if bounds else .42

def draw_frame(scene, t, width, height):
    d=scene["duration"]
    cam=scene.get("camera",{})
    directed="mode" in cam or "shots" in cam
    subjects={};extents={}
    reg=registry();bg=reg.entry(scene["background"])
    env=scene.get("environment")
    crop = _room_crop(scene)
    if env and env.get("overcast"):canvas=_overcast_background(str(reg.safe_path(bg["file"])),width,height,env["overcast"],crop).copy()
    else:canvas=_background(str(reg.safe_path(bg["file"])),width,height,crop).copy()
    night=bg.get("lighting")=="night"
    if env:environment.behind(canvas,env,t)
    for item in scene.get("props",[]):
        if item.get("layer","behind")=="behind":static_place(canvas,item,width,height,reg,t,d,night,env)
    tracks=scene.get("prop_tracks",[])
    if tracks:
        from cartoon.skeleton.prop_handoff import tracks as skeleton_tracks,ground_prop
        skeleton={i for i,_ in skeleton_tracks(scene,reg)}
    for i,track in enumerate(tracks):
        st=active_state(track,t,d)
        if "ground" in st and i in skeleton:
            # V0.5.2b: a standardized character's prop rests at the size it has in the hand.
            im,(left,top),_=ground_prop(track,st,scene,width,height,reg)
            if night and reg.entry(track["asset"])["id"]!="prop_old_lantern":im=at_night(im)
            if env:environment.shadow(canvas,im,left+im.width//2,top+im.height,im.width//2,im.height,env)
            canvas.alpha_composite(im,(left,top))
        elif "ground" in st:
            static_place(canvas,{"asset":track["asset"],"height":track["height"],**st["ground"]},width,height,reg,t,env=env)
    door = scene.get("doorway")
    if door:
        interaction.draw_door(canvas, scene, t/d)
    canvas=world_effects(canvas,scene,t,reg)
    from cartoon.story.walk_path import state as perspective_walk_state
    actors=[]
    for item in scene.get("actors",[]):
        if "walk_path" in item:
            ws=perspective_walk_state(item,t,d,width,height)
            if door and item.get("id") == door["actor"]:
                ws=interaction.entry_state(item,door,t,d,width,height,ws)
            item={**item,"x":ws["x"],"y":ws["y"],"height":ws["height"],"_walk_state":ws}
        actors.append(item)
    if scene.get("conversation"):
        from cartoon.story.conversation import direct
        cues = direct(scene, actors, t)
        actors = [{**a, "_attention": cues.get(a.get("id", a["asset"]), (0., 0., 0.))}
                  if a.get("id", a["asset"]) in scene["conversation"] else a for a in actors]
    actors.sort(key=lambda a:a["y"])
    for a in actors:
        a=actor_with_tracks(a,scene,t)
        if "_cast_faces" in a:
            for line in scene.get("_speech_activity", ()):
                if line["character"] == a["id"] and line["start"] <= t < line["end"]:
                    a["expression"] = a["_cast_faces"].get(line.get("emotion"), "neutral")
                    break
        hh=round(height*a["height"])
        entry=reg.entry(a["asset"])
        if entry["renderer"]=="legacy_actor":
            # Preserve the script actor ID for mouth sync, including canonical IDs.
            actor={**a,"asset":entry["legacy_actor"],"id":a.get("id",a["asset"])}
            sprite,anchor,foot,x,bob,action,sw=directed_actor(actor,t,scene,hh,width)
        elif entry["renderer"] in ("village_rig","view_rig"):
            actor={**a,"asset":entry["id"],"id":a.get("id",a["asset"])}
            sprite,anchor,foot,x,bob,action,sw=directed_village_actor(actor,t,scene,hh,width)
        elif entry["renderer"]=="skeleton_rig":
            # V0.5.0 auto-rigged standardized character: shared movement library.
            actor={**a,"asset":entry["id"],"id":a.get("id",a["asset"])}
            sprite,anchor,foot,x,bob,action,sw=directed_skeleton_actor(actor,t,scene,hh,width,height)
        elif entry["renderer"]=="variant_rig":
            sprite,anchor,foot,x,bob,action,sw=variant_sprite(a,entry,t,scene,hh,width)
        elif entry["renderer"]=="stride_rig":
            actor={**a,"asset":entry["id"],"id":a.get("id",a["asset"])}
            sprite,anchor,foot,x,bob,action,sw=directed_stride_actor(actor,t,scene,hh,width)
        elif entry["renderer"] in ("domestic_rig","wild_rig"):
            actor={**a,"asset":entry["id"],"id":a.get("id",a["asset"])}
            sprite,anchor,foot,x,bob,action,sw=directed_domestic_actor(actor,t,scene,hh,width)
        elif entry["renderer"]=="static":
            # Whole-sprite motion keeps every existing joint intact. Do not
            # imply talking or walking capability without a tested rig.
            idle_h=idle_cutout_height(hh,t,a.get("id",a["asset"]),entry["type"]) if entry.get("idle_motion")=="breathing" else hh
            sprite=resized_cutout(str(reg.safe_path(entry["file"])),idle_h,a.get("facing","right"))
            anchor=sprite.width//2;foot=sprite.height;x=a["x"];bob=0;action="idle";sw=max(10,hh*.15)
        else:raise ValueError(f"Unsupported actor renderer: {entry['id']}")
        px=round(width*x); py=round(height*(a["y"]+bob))
        if directed:
            top = a["y"] + bob - a["height"]
            if a.get("posture") or any("posture" in b for b in a.get("beats", ())):
                bounds = sprite.getbbox()
                if bounds:
                    top = (py-foot+bounds[1])/height
            subjects[a.get("id", a["asset"])] = (x, top, a["height"])
            half=.5*art_width_ratio(str(reg.safe_path(entry["file"])))*a["height"]*height/width+.012
            extents[a.get("id", a["asset"])] = (x-half, x+half)
            if cam.get("cuts") and (bounds := sprite.getbbox()):
                extents[a.get("id", a["asset"])] = (
                    min(x-half, (px-anchor+bounds[0])/width-.01),
                    max(x+half, (px-anchor+bounds[2])/width+.01))
        # Night plates are painted dark: light ordinary people to match them.
        if night and entry["renderer"]!="variant_rig":sprite=at_night(sprite)
        elif night and "spirit" not in entry["look"]:sprite=dim_variant(sprite)
        mask=interaction.mask_for(scene,a,t/d,canvas.size) if door or scene.get("occluders") else None
        if mask:
            before=canvas.copy()
        if action not in ("fly","float"):
            shadow=Image.new("RGBA",canvas.size)
            draw=ImageDraw.Draw(shadow)
            sh=max(3,hh*.024)
            # Hopping actor keeps its shadow on the ground, rather than in the air.
            shadow_y=round(height*a["y"]) if action=="jump" else py
            if env:environment.shadow(canvas,sprite,px,shadow_y,anchor,foot,env)
            draw.ellipse((px-sw,shadow_y-sh,px+sw,shadow_y+sh),fill=(42,33,18,65))
            canvas=Image.alpha_composite(canvas,shadow)
        if a.get("held_props") and entry["renderer"]!="skeleton_rig":
            # V0.5.2: a standardized character draws its props itself (depth, fingers).
            sockets=village_sockets(actor,t,scene,hh,width)
            for item in a["held_props"]:
                prop=reg.entry(item["asset"]);grip=HAND_PROPS[prop["id"]]
                cutout=resized_cutout(str(reg.safe_path(prop["file"])),max(1,round((height if item.get("_track") else hh)*item["height"])))
                gx,gy=sockets[item["hand"]]
                # Prop behind hand, palm drawn above handle; gravity keeps bucket vertical.
                canvas.alpha_composite(cutout,(px-anchor+gx-round(cutout.width*grip[0]),py-foot+gy-round(cutout.height*grip[1])))
        canvas.alpha_composite(sprite,(px-anchor,py-foot))
        if mask:
            canvas.paste(before,(0,0),mask)
    for item in scene.get("props",[]):
        if item.get("layer","behind")=="front":static_place(canvas,item,width,height,reg,t,d,night,env)
    if directed:
        box = camera.frame(scene, t, subjects, extents)
        if env:
            canvas = environment.foreground(canvas, env, t, 1/box[2], box[0]+box[2]/2-.5, night)
        canvas = camera.crop(canvas, box)
    else:
        progress=max(0,min(1,t/d)); smooth_progress=progress*progress*(3-2*progress)
        zoom=1+(cam.get("zoom",1)-1)*smooth_progress
        zoom=max(1, min(1.35, zoom))
        if env:canvas=environment.foreground(canvas,env,t,zoom,cam.get("pan",0),night)
        cw,ch=width/zoom,height/zoom
        cx=width*(.5+cam.get("pan",0)*smooth_progress)
        left=max(0,min(width-cw,cx-cw/2)); top=(height-ch)*.55
        if zoom>1.0001:
            canvas=canvas.crop((round(left),round(top),round(left+cw),round(top+ch))).resize((width,height),Image.Resampling.BICUBIC)
    canvas=scene_atmosphere(canvas,scene,t,reg)
    for item in scene.get("overlays",[]):static_place(canvas,item,width,height,reg,t)
    # Short dip-to-black at each cut.
    fade=min(1,1 if "transition" in scene else t/.22,1 if scene.get("_no_fade_out") else (d-t)/.22)
    if fade<1: canvas=Image.blend(Image.new("RGBA",canvas.size,"black"),canvas,max(0,fade))
    return canvas.convert("RGB")

def audio_for(story, out, silent, story_dir, voice="auto", model_dir=DEFAULT_MODEL_DIR, voice_plan_out=None, fps=30):
    voice=resolve_engine(voice)
    silent=silent or voice=="none"
    plan=voice_plan(story, engine=voice)
    defaults=json.loads((ROOT/"channel.config.json").read_text(encoding="utf-8")).get("settings",{}).get("pacing",{})
    cfg={**defaults,**story.get("settings",{}).get("pacing",{})}
    generator=None;runtime=[];scene_clips=[];report=[];cache=None
    if voice=="indictts" and not silent:
        from cartoon.voice import voice_batch
        jobs=[(delivery.utterance(line),plan[i][j].get("model",plan[i][j]["gender"]),plan[i][j]["speaker"]) for i,s in enumerate(story["scenes"]) for j,line in enumerate(s.get("speech",[])) if not line.get("audio")]
        if len(jobs)>voice_batch.BATCH:
            cache=ROOT/"output"/"voice-cache";voice_batch.prepare(jobs,cache,model_dir)
    for i,scene in enumerate(story["scenes"]):
        clips=[]
        if not silent:
            for j,line in enumerate(scene.get("speech",[])):
                opts=plan[i][j]
                text=delivery.utterance(line)
                with tempfile.TemporaryDirectory() as td:
                    src=Path(td)/"voice.wav"
                    if line.get("audio"):
                        src=(story_dir/line["audio"]).resolve()
                        if not src.is_relative_to(story_dir.resolve()) or not src.is_file():
                            raise ValueError("Invalid speech audio path")
                    elif cache is not None:
                        src=voice_batch.cache_path(cache,text,opts.get("model",opts["gender"]),opts["speaker"],model_dir)
                    elif voice=="kokoro":
                        from cartoon.voice.kokoro import KokoroVoice, speaker
                        gender=opts.get("model",opts["gender"])
                        opts["speaker"]=speaker(gender,opts["speaker"])
                        if generator is None:
                            generator=KokoroVoice() if model_dir==DEFAULT_MODEL_DIR else KokoroVoice(Path(model_dir))
                        generator.synthesize(text,src,gender,opts["speaker"])
                    elif voice=="indictts":
                        if generator is None:generator=IndicVoice(model_dir)
                        print(f'{opts["id"]}: {opts["character"]} → {opts["gender"]}',flush=True)
                        if opts["speaker"] is not None:generator.synthesize(text,src,opts.get("model",opts["gender"]),opts["speaker"])
                        else:generator.synthesize(text,src,opts.get("model",opts["gender"]))
                    else:
                        if not shutil.which("espeak-ng"):raise RuntimeError("Install espeak-ng or choose Indic-TTS")
                        subprocess.run(["espeak-ng","-v","hi+f3" if opts.get("model",opts["gender"])=="female" else "hi","-s",str(line.get("speed",145)),"-w",str(src),"--",text],check=True)
                    raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(src),"-ar",str(RATE),"-ac","1","-f","s16le","-"])
                    data=np.frombuffer(raw,dtype="<i2").astype(np.float32)/32768
                    chain=None
                    if not line.get("audio") and (opts.get("style") or opts.get("voiceVariant")):
                        chain=voice_styles.filters(opts.get("style", "samanya"), opts.get("voiceVariant", 0))
                    emotion=opts.get("emotion","neutral") if not line.get("audio") else "neutral"
                    if emotion!="neutral":
                        chain=",".join(filter(None,(chain,delivery.tempo_filter(emotion))))
                    if chain and len(data):
                        styled=subprocess.check_output(["ffmpeg","-v","error","-i",str(src),"-af",chain,"-ar",str(RATE),"-ac","1","-f","s16le","-"])
                        data=voice_styles.match_level(delivery.inflect(np.frombuffer(styled,dtype="<i2").astype(np.float32)/32768,emotion,text),data)
                    if not len(data) or np.max(np.abs(data))<1e-5:raise RuntimeError("Generated/recorded speech is silent or empty")
                    if emotion!="neutral":
                        data=delivery.remove_dc_burst(data,RATE)
                    data,stats=compact_silences(data,RATE,max_pause=delivery.pause_limit(line,float(cfg.get("maxSentencePause",.23))))
                    if emotion!="neutral":
                        data=delivery.phrase_pauses(data,emotion,text,RATE)
                        stats["delivery_seconds"]=round(len(data)/RATE,4)
                    clips.append((data,stats))
        if silent:
            runtime.append(dict(scene));scene_clips.append([]);report.append(plan[i])
        else:
            paced,chunks,lines=pace_scene(scene,clips,plan[i],cfg,fps)
            runtime.append(paced);scene_clips.append(chunks);report.append(lines)
            print(f"Scene {i+1}: {scene['duration']:.2f}s authored → {paced['duration']:.2f}s actual",flush=True)
    total=sum(s["duration"] for s in runtime)
    mix=np.zeros(round(total*RATE),dtype=np.float32);offset=0
    for scene,chunks in zip(runtime,scene_clips):
        base=round(offset*RATE)
        for start,data in chunks:
            mix[base+start:base+start+len(data)]+=data
        offset+=scene["duration"]
    with wave.open(str(out),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE)
        w.writeframes((np.clip(mix,-1,1)*32767).astype("<i2").tobytes())
    if voice_plan_out is not None:
        p=Path(voice_plan_out);p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(json.dumps({"engine":"none" if silent else voice,"pacing":cfg,"total_duration":round(total,4),
                                 "scene_durations":[s["duration"] for s in runtime],"scenes":report},ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    return {**story,"scenes":runtime}

def add_effects(path,scenes,story_dir=None):
    """Mix registered procedural effects under the finished narration."""
    from cartoon.scene.sfx import mix
    with wave.open(str(path),"rb") as w:voice=np.frombuffer(w.readframes(w.getnframes()),dtype="<i2").astype(np.float32)/32768
    fx=mix(scenes,lambda n:registry().entry(n)["id"]);n=max(len(voice),len(fx));out=np.zeros(n,dtype=np.float32);out[:len(voice)]+=voice;out[:len(fx)]+=fx
    offset=0
    for scene in scenes:
        if "music" in scene:
            from cartoon.voice.soundtrack import bed
            data=bed(scene,story_dir)
            start=round(offset*RATE)
            length=min(len(data),n-start)
            out[start:start+length]+=data[:length]
        offset+=scene["duration"]
    # Soft ceiling only where the sum would clip.
    loud=np.abs(out)>.9;out[loud]=np.sign(out[loud])*(.9+.1*np.tanh((np.abs(out[loud])-.9)/.1))
    with wave.open(str(path),"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes((np.clip(out,-1,1)*32767).astype("<i2").tobytes())

_JOB={}
def _start_worker(scene,width,height,fps):_JOB.update(scene=scene,width=width,height=height,fps=fps)
def _worker_frame(n):return draw_frame(_JOB["scene"],n/_JOB["fps"],_JOB["width"],_JOB["height"]).tobytes()

def _ordered_frames(pool, count, workers):
    """Limit pending results even when an early frame or the encoder is slow."""
    pending = deque()
    for n in range(count):
        if len(pending) == 2 * workers:
            yield pending.popleft().get()
        pending.append(pool.apply_async(_worker_frame, (n,)))
    while pending:
        yield pending.popleft().get()

def scene_frames(scene,fps,width,height,workers=None):
    """Frames in order. Frames are independent, so CPU cores share them."""
    count=round(scene["duration"]*fps);workers=min(workers or os.cpu_count() or 1,8)
    if workers<2 or count<60:
        for n in range(count):yield draw_frame(scene,n/fps,width,height).tobytes()
        return
    import multiprocessing
    with multiprocessing.Pool(workers,_start_worker,(scene,width,height,fps)) as pool:
        yield from _ordered_frames(pool, count, workers)

def render(story_path,output,width=1920,height=1080,fps=30,silent=False,work_width=960,voice="auto",model_dir=DEFAULT_MODEL_DIR,narration_out=None,voice_plan_out=None,workers=None):
    authored=json.loads(Path(story_path).read_text(encoding="utf-8"))
    report=registry().preflight(authored)
    write_json(Path(output).parent/"asset-preflight.json",report)
    write_json(Path(output).parent/"missing_assets_prompts.json",registry().missing_prompts(report))
    story=read_story(story_path)
    output=Path(output); output.parent.mkdir(parents=True,exist_ok=True)
    ww=min(work_width,width); wh=round(ww*height/width)
    if width%2 or height%2 or fps<=0: raise ValueError("Dimensions must be even and fps positive")
    with tempfile.TemporaryDirectory() as td:
        wav=Path(td)/"sound.wav"; story=audio_for(story,wav,silent,Path(story_path).resolve().parent,voice,model_dir,voice_plan_out,fps)
        # Post-pacing geometry check: do not create a video with a teleporting prop.
        contact_rows=[]
        for i,s in enumerate(story["scenes"]):
            contact_rows.extend({"scene":i+1,**row} for row in validate_contacts(s,ww,wh))
        if contact_rows:write_json(output.parent/"prop-render-contact-qa.json",{"status":"passed","contacts":contact_rows})
        if narration_out is not None:
            # Narration stays voice-only; effects are added to the video track below.
            narration_out=Path(narration_out); narration_out.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(wav,narration_out)
        if not (silent or resolve_engine(voice)=="none") and any(s.get("sfx") or s.get("music") for s in story["scenes"]):
            add_effects(wav,story["scenes"],Path(story_path).resolve().parent)
        cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{ww}x{wh}","-r",str(fps),"-i","-","-i",str(wav),"-vf",f"scale={width}:{height}:flags=lanczos","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p","-c:a","aac","-b:a","128k","-movflags","+faststart",str(output)]
        proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
        try:
            def frames(i,s):
                print(f"Rendering scene {i+1}: {s['background']}",flush=True)
                return scene_frames(s,fps,ww,wh,workers)
            for frame in camera.sequence(story["scenes"],fps,ww,wh,frames):
                proc.stdin.write(frame)
            proc.stdin.close()
            if proc.wait()!=0: raise RuntimeError("FFmpeg failed")
        except BaseException:
            if proc.poll() is None: proc.kill()
            proc.wait()
            output.unlink(missing_ok=True)
            raise
    print(f"Created {output}",flush=True)

def main(argv=None):
    """Command line (python render.py at the project root)."""
    p=argparse.ArgumentParser(); p.add_argument("story",type=Path); p.add_argument("--output",type=Path,default=Path("output/preview.mp4")); p.add_argument("--width",type=int,default=1920); p.add_argument("--height",type=int,default=1080); p.add_argument("--fps",type=int,default=30); p.add_argument("--silent",action="store_true")
    p.add_argument("--voice",choices=["auto","indic","indictts","kokoro","espeak","none"],default="auto"); p.add_argument("--model-dir",type=Path,default=DEFAULT_MODEL_DIR); p.add_argument("--narration-out",type=Path); p.add_argument("--voice-plan-out",type=Path);p.add_argument("--workers",type=int,help="CPU processes for drawing (default: all cores)")
    p.add_argument("--plan-only", action="store_true", help="Convert Hindi TXT to editable story JSON without rendering")
    p.add_argument("--cast-file", type=Path, help="Optional role to character JSON for Hindi TXT")
    a=p.parse_args(argv)
    text_input = a.story.suffix.lower() == ".txt"
    if text_input:
        from cartoon.story import script_planner
        if a.output.suffix.lower() != ".mp4":
            p.error("Use an MP4 output path for Hindi scripts")
        a.story = script_planner.prepare(a.story, a.output, registry(), a.cast_file)
        if a.plan_only:
            read_story(a.story)
            return
    elif a.plan_only or a.cast_file:
        p.error("--plan-only and --cast-file require a TXT script")
    render(a.story,a.output,a.width,a.height,a.fps,a.silent,voice=a.voice,model_dir=a.model_dir,narration_out=a.narration_out,voice_plan_out=a.voice_plan_out,workers=a.workers)
    if text_input:
        script_planner.check_video(a.output, a.width, a.height, a.fps,
                                   not a.silent and resolve_engine(a.voice) != "none")

if __name__=="__main__":
    main()
