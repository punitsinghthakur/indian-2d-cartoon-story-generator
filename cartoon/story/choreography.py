"""Story-aware acting and layered 2D rigs. Voice pacing remains unchanged."""
import math
from cartoon.rigs.animation import actor_motion, frame_actor, smooth, HUMANS
from cartoon.story.pacing import active_voice, is_speaking
from cartoon.rigs.rigging import rig_sprite, animal_sprite
from cartoon.rigs.village_rig import village_sprite,grip_socket
from cartoon.rigs.animal_rig import animal_sprite as domestic_sprite
from cartoon.rigs.rabbit_rig import pose_source as rabbit_pose,hop_height,SIZE as RABBIT_SIZE
from cartoon.rigs.rigging import PAD
from PIL import Image,ImageOps
from cartoon.story.natural_performance import natural_pose
from cartoon.story.walk_path import phase as stride_phase
from cartoon.skeleton import facial

ACTIONS={"idle","float","walk","fly","gesture","talk","nod","bend","pet","hold","pick","give","sit","jump",
         "run","namaste","point","eat","cook","serve","drink","phone"}   # V0.5.1/V0.5.2 library; preflight checks each asset
EXPRESSIONS=set(facial.POSES) | {"concerned"}

def cue_time(cue,scene):
    if isinstance(cue,(int,float)):return cue*scene["duration"]
    index=cue["line"]-1
    acts=scene.get("_speech_activity",scene.get("speech",[]))
    if not 0<=index<len(acts):raise ValueError("Beat line outside scene speech")
    return max(0,min(scene["duration"],acts[index][cue.get("edge","start")]+cue.get("offset",0)))

def beat_pose(actor,t,scene):
    d=scene["duration"];beats=actor.get("beats")
    if "_walk_state" in actor:
        p=actor["_walk_state"];mouth=active_voice(scene,actor.get("id",actor["asset"]),t)
        return p["x"],p["action"],p["elapsed"],p["amount"],mouth,0.,actor.get("expression","neutral")
    if not beats:
        x,act,elapsed,weight,mouth=actor_motion(actor,t,d,scene)
        if scene.get("_front_dialogue") and act == "talk" and not is_speaking(scene,actor.get("id",actor["asset"]),t):
            act,weight="idle",0.
        if act in ("talk","gesture","nod","pet","bend","pick","give","sit"):
            weight=smooth(min(1,elapsed/.35))
        distance=abs(x-actor["x"])
        return x,act,elapsed,weight,mouth,distance,actor.get("expression","neutral")
    times=[cue_time(b["at"],scene) for b in beats]
    if any(b<a for a,b in zip(times,times[1:])):raise ValueError("Beat times must be ordered")
    # Positions advance only on motion beats, never during stationary acting.
    x=actor["x"];ident=actor.get("id",actor["asset"]);mouth=active_voice(scene,ident,t)
    for i,(b,start) in enumerate(zip(beats,times)):
        if t<start:break
        end=times[i+1] if i+1<len(times) else d
        p=max(0,min(1,(t-start)/max(.001,end-start)))
        dest=b.get("end_x",x);action=b.get("action","idle")
        if t<end or i==len(beats)-1:
            elapsed=max(0,t-start)
            # Finite gesture: ease into/out of the pose, hold briefly.
            ramp=min(.32,max(.001,(end-start)*.20)) if action in ('bend','pick','sit','give') else .32
            attack=smooth(min(1,elapsed/ramp)); release=smooth(min(1,max(0,end-t)/ramp))
            amt=attack*release
            if scene.get("_front_dialogue") and action=="talk" and not is_speaking(scene,ident,t):action="idle";amt=0.
            if action=="idle" and is_speaking(scene,ident,t):action="talk";amt=.65
            movement=smooth(p) if action in ("walk","run","fly","float") else 0
            return x+(dest-x)*movement,action,elapsed,amt,mouth,abs(dest-x)*movement,b.get("expression",actor.get("expression","neutral"))
        x=dest
    return x,"idle",0,0,mouth,0,actor.get("expression","neutral")

def attention_gaze(actor,facing,expression):
    """V0.5.9: in a conversation, painted village and legacy eyes follow the
    speaker. The sprite is mirrored when facing left, so the shift is too."""
    if "_attention" not in actor:return expression
    from cartoon.rigs.face_emotions import with_gaze
    gaze=actor["_attention"][0]*(-1 if facing=="left" else 1)
    return with_gaze(expression,round(gaze))

def directed_actor(actor,t,scene,height,width):
    x,act,elapsed,amount,mouth,distance,expression=beat_pose(actor,t,scene)
    act,elapsed,amount=natural_pose(actor,scene,t,act,elapsed,amount,mouth)
    name=actor["asset"];ident=actor.get("id",name);facing=actor.get("facing","right")
    # Distinct breathing/idle cycles avoid everyone nodding in unison.
    offset=(sum(ord(c) for c in ident)%19)/19
    if act=="walk":
        phase=stride_phase(name,distance*width,height,actor.get("_walk_state")) if name=="farmer" else (distance*width/max(8,height*.21))%1
    else:phase=(elapsed*(.85 if act in ("gesture","talk","nod") else .52)+offset)%1
    blink=max(0,1-abs(((t+offset*3)%4.1)-.10)/.10)
    if name in ("farmer","woman","elder"):
        expression=attention_gaze(actor,facing,expression)
        sprite,ax,ay=rig_sprite(name,height,facing,act,round(phase*36)%36,round(amount*12),round(mouth*6),round(blink*4),expression)
        return sprite,ax,ay,x,0,act,max(10,height*.15)
    if name in ("calf","cow") and act=="walk":
        sprite,ax,ay=animal_sprite(name,height,facing,act,round(phase*36)%36,round(amount*12),expression)
        return sprite,ax,ay,x,0,act,max(10,height*.33)
    # Existing pigeon wing animation and idle animal tail/head mesh remain
    # available; beat-aware position and time still drive their motion.
    old={**actor,"x":x,"end_x":x,"action":act,"start":0}
    old.pop("beats",None)
    sprite,pad,_,bob,_,ax=frame_actor(old,elapsed,max(.2,scene["duration"]),scene,height)
    return sprite,ax,sprite.height-pad,x,bob,act,max(10,(sprite.width-2*pad)*.30)


def village_parameters(actor,t,scene,height,width):
    """Reuse story/speech cues with measured village profiles, not legacy IDs."""
    x,act,elapsed,amount,mouth,distance,expression=beat_pose(actor,t,scene)
    name=actor['asset'];ident=actor.get('id',name);facing=actor.get('facing','right')
    # Spirits drift; their body uses the talk/idle pose of the base rig.
    if act=='float':act='idle';amount=0.
    # actor_motion only auto-talks for legacy IDs; route village speakers here.
    if act=='idle' and is_speaking(scene,ident,t):act='talk';amount=.65
    if act=='talk' and amount==0:amount=.65
    act,elapsed,amount=natural_pose(actor,scene,t,act,elapsed,amount,mouth)
    offset=(sum((i+1)*ord(c) for i,c in enumerate(ident))%29)/29
    if act=='walk':
        phase=stride_phase(name,distance*width,height,actor.get("_walk_state"))
        # Held village walks retain the previous cuff/lower-body cadence.
        if actor.get('held_props'):
            from cartoon.rigs.village_rig import PROFILES as VILLAGE
            if name in VILLAGE:
                p=VILLAGE[name]
                phase=(distance*width/max(1,height)/max(.12,p['legs'][3]/p['size'][1]/.60))%1
    elif act in ('bend','pick','sit','give'):phase=0.
    else:phase=(elapsed*(.75 if act in ('talk','gesture','nod') else .48)+offset)%1
    blink=max(0,1-abs(((t+offset*3)%4.1)-.1)/.1)
    if actor.get('_glowing_eyes'):blink=0.
    held=tuple(sorted(p['hand'] for p in actor.get('held_props',[])))
    if actor.get('character_view','three_quarter')=='three_quarter':expression=attention_gaze(actor,facing,expression)
    return x,act,(name,height,facing,act,round(phase*36)%36,round(amount*12),round(mouth*6),round(blink*4),expression,held)

def directed_village_actor(actor,t,scene,height,width):
    x,act,params=village_parameters(actor,t,scene,height,width)
    if actor.get('character_view','three_quarter')!='three_quarter':
        from cartoon.views.character_views import select_view,sprite as view_sprite,phase_from_path
        view,facing=select_view(actor)
        st=actor.get('_walk_state');phase=phase_from_path(st,actor["asset"]) if st and act=='walk' else 0.
        amount=st['amount'] if st and act=='walk' else 0.
        from cartoon.voice.lipsync import mouth_state,head_motion
        from cartoon.views.view_faces import quantize,head_quant,rest_shape,SCARED_REST
        from cartoon.views.view_eyes import blink
        ident=actor.get('id',actor['asset']);scared=actor.get('expression')=='scared' and view!='back'
        # V0.5.9: brows for the other emotions; sad/angry lips frown like scared.
        emotion=actor.get('expression') if view!='back' and actor.get('expression') in ('happy','angry','sad','surprised') else None
        frown=scared or emotion in ('angry','sad')
        rest=SCARED_REST if frown else ((.34,-.5) if emotion=='surprised' else rest_shape(actor['asset'],view))
        shape=mouth_state(scene,ident,t,rest) if view!='back' else None
        mouth=quantize(shape if shape is not None else rest) if shape is not None or frown or emotion=='surprised' else None
        if frown:mouth=(*mouth,1)
        lid=0 if view=='back' else actor.get('_lid',blink(ident,t))
        sprite,ax,ay=view_sprite(actor['asset'],view,height,facing,round(phase*48)%48,round(amount*16),
                                mouth,head_quant(head_motion(scene,ident,t)),(lid,scared,emotion) if emotion else (lid,scared))
        if scared and act!='walk':x+=.0011*math.sin(t*math.tau*8.5)
    else:
        sprite,ax,ay=village_sprite(*params)
    return sprite,ax,ay,x,0,act,max(10,height*.15)

def village_sockets(actor,t,scene,height,width):
    _,_,p=village_parameters(actor,t,scene,height,width)
    return {side:grip_socket(*p[:6],side,p[-1]) for side in p[-1]}

def directed_domestic_actor(actor,t,scene,height,width):
    x,act,elapsed,amount,mouth,distance,expression=beat_pose(actor,t,scene)
    name=actor['asset'];facing=actor.get('facing','right')
    if name=='ani_rabbit':
        # Stationary hop; scene fractions ease the first/last cycle.
        offset=sum(map(ord,actor.get('id',name)))%17/17
        if act=='jump':
            if not actor.get('beats'):amount=smooth(min(1,elapsed/.25))*smooth(min(1,max(0,scene['duration']-t)/.25))
            phase=(elapsed/.98)%1
        else:phase=(elapsed*.48+offset)%1
        q=round(phase*36)%36;amt=round(amount*12)
        im,_,_=rabbit_pose(act,q,amt)
        scale=height/RABBIT_SIZE[1];sprite=im.resize((round(im.width*scale),round(im.height*scale)),Image.Resampling.LANCZOS)
        ax=round((PAD+RABBIT_SIZE[0]*.5)*scale);ay=round((PAD+RABBIT_SIZE[1])*scale)
        if facing=='left':sprite=ImageOps.mirror(sprite);ax=sprite.width-ax
        bob=-hop_height(q/36,amt/12)*actor['height'] if act=='jump' else 0.
        return sprite,ax,ay,x,bob,act,max(10,height*.22)
    phase=(distance*width/max(8,height*.16))%1 if act=='walk' else (elapsed*.4+sum(map(ord,actor.get('id',name)))%17/17)%1
    sprite,ax,ay=domestic_sprite(name,height,facing,act,round(phase*36)%36,round(amount*12))
    return sprite,ax,ay,x,0,act,max(10,sprite.width*.24)


SIT_TIME,STAND_TIME,LIE_TIME,RISE_TIME=.9,.8,1.,1.   # seconds for posture changes
SETTLE_RAMP=.32                                      # hand action eases in after a posture change

def posture_track(actor,scene):
    """V0.5.1: posture changes of a standardized character as
    [(time, posture, seat)]. The actor's own posture/seat hold from the
    start; a beat keeps the previous posture unless it names one."""
    cur=actor.get('posture','stand');seat=actor.get('seat') if cur!='stand' else None
    track=[(0.,cur,seat)]
    for b in actor.get('beats') or []:
        p=b.get('posture',cur);st=b.get('seat',seat) if p!='stand' else None
        if (p,st)!=(cur,seat):
            track.append((cue_time(b['at'],scene),p,st));cur,seat=p,st
    return track

def posture_steps(old,new,old_seat,seat):
    """Transition steps (kind, settle from, settle to, seconds, seat)."""
    sit,lie=('sit',0.,1.,SIT_TIME,seat),('sleep',0.,1.,LIE_TIME,seat)
    up,rise=('sit',1.,0.,STAND_TIME,old_seat),('sleep',1.,0.,RISE_TIME,old_seat)
    return {('stand','sit'):[sit],('sit','stand'):[up],('sit','sleep'):[lie],('sleep','sit'):[rise],
            ('stand','sleep'):[sit,lie],('sleep','stand'):[rise,up]}[(old,new)]

def posture_at(actor,t,scene):
    """(posture, settle 0..1, seat, changing, when the last change ended)."""
    track=posture_track(actor,scene)
    i=max(k for k,(t0,_,_) in enumerate(track) if t0<=t or k==0)
    t0,p,seat=track[i]
    final=(p,0. if p=='stand' else 1.,seat)
    if i==0:return final+(False,-1e9)
    _,old,old_seat=track[i-1]
    e=t-t0
    for kind,a,b,dur,st in posture_steps(old,p,old_seat,seat):
        if e<dur:return kind,a+(b-a)*e/dur,st,True,t0
        e-=dur;t0+=dur
    return final+(False,t0)

def skeleton_parameters(actor,t,scene,height,width,frame_h=None,with_reach=True):
    """V0.5.0: story beats, speech and walk paths for any auto-rigged
    standardized character. Nothing here depends on the character's name.
    V0.5.1: action library, and posture (sit on a seat prop, sleep on a bed)
    with eased transitions. Returns x, movement, sprite parameters and the
    y offset (frame share) that puts a seated character on its seat.
    V0.5.2b: props of prop_tracks join the held props while this character
    owns them; a pick or give beat that passes one reaches for it."""
    from cartoon.skeleton import skeleton_rig as sk
    from cartoon.skeleton import seating
    from cartoon.skeleton.skeleton_motion import walk_phase,run_phase,posture_allows
    from cartoon.voice.lipsync import mouth_state,head_motion
    from cartoon.views.view_eyes import blink
    x,act,elapsed,amount,mouth,distance,expression=beat_pose(actor,t,scene)
    name=actor['asset'];ident=actor.get('id',name);rig=sk.rig_of(name)
    if act=='float':act,amount='idle',0.
    if act=='idle' and is_speaking(scene,ident,t):act,amount='talk',.65
    if act=='talk' and amount==0:amount=.65
    if act not in rig['capabilities']['actions']:raise ValueError(f'{name}: movement {act!r} is not in its rig')
    view,facing=sk.select_view(actor,rig)
    path_state = actor.get('_walk_state') or {}
    facing = path_state.get('facing', facing)
    pivot = path_state.get('pivot')
    if pivot is not None:
        view = 'front' if .32 <= pivot < .81 else 'side'
    v=rig['views'][view]
    kind,settle,seat_ref,changing,settled=posture_at(actor,t,scene)
    if changing:act,amount='idle',0.
    elif t-settled<SETTLE_RAMP:amount*=smooth((t-settled)/SETTLE_RAMP)
    if not posture_allows(kind,act):
        if act=='talk':act,amount='idle',0.
        else:raise ValueError(f'{name}: {act} cannot be played while in posture {kind}')
    if view not in rig['capabilities']['action_views'].get(act,[]):raise ValueError(f'{name}: {act} is not drawn in the {view} view')
    seat=None;bob=0.
    if kind!='stand':
        if kind not in rig['capabilities']['postures'] or view not in rig['capabilities']['postures'][kind]:
            raise ValueError(f'{name}: posture {kind} is not drawn in the {view} view')
        fh=frame_h or round(height/actor['height'])
        geo=seating.geometry(seating.find_seat(scene,seat_ref),width,fh)
        seat=seating.seat_params(geo,height,v['body_height'],facing)
        es=1. if kind=='sleep' else smooth(settle)
        x+=(geo['sit'][0]/width-x)*es;bob=(geo['ground']/fh-actor['y'])*es
    st=path_state
    grounded=act=='walk' and actor.get('walk_quality')=='grounded'
    if act=='walk':
        travel=st['distance_heights'] if st else distance*width/max(1,height)
        if grounded:
            from cartoon.skeleton.skeleton_motion import GROUND_STRIDE
            phase=walk_phase(travel,GROUND_STRIDE,1.)
        else:
            phase=walk_phase(travel,v['stride'],v['body_height'])
    elif act=='run':
        travel=st['distance_heights'] if st else distance*width/max(1,height)
        phase=run_phase(travel,v['stride'],v['body_height'])
    else:
        offset=(sum((i+1)*ord(c) for i,c in enumerate(ident))%29)/29
        phase=(elapsed*(.75 if act in ('talk','gesture','nod') else .48)+offset)%1
    head_view = sk.pivot_head(pivot) if pivot is not None else view
    face=rig['views'][head_view]['face'];scared=expression=='scared' and 'scared' in rig['capabilities']['expressions'] and bool(face)
    asleep=kind=='sleep' and settle>.4
    mouth_sprite=eyes=None;head=(0,0)
    if face:
        enhanced=actor.get('facial_animation',False) and not asleep
        shape=mouth_state(scene,ident,t,articulate=enhanced)
        mouth_sprite=sk.viseme(shape,face['mouths']) if shape is not None else ('mouth_scared' if scared and not enhanced else 'mouth_rest')
        if act=='eat' and shape is None:
            # A bite when the hand reaches the mouth, then chewing.
            w=smooth(.5-.5*math.cos(math.tau*phase))
            if w>.85:mouth_sprite=sk.viseme((.5,0.),face['mouths'])
            elif w<.55:mouth_sprite=sk.viseme((.2 if int(t*7)%2 else .05,0.),face['mouths'])
        eyes=sk.eyes_for(rig,head_view,3 if asleep else actor.get('_lid',blink(ident,t)),scared and not asleep and not enhanced)
        if enhanced:
            eyes=facial.state(actor,scene,t,ident,expression,eyes,cue_time)
        head=sk.quant_head(head_motion(scene,ident,t))
        if enhanced and "_attention" in actor:
            gaze, nod, _ = actor["_attention"]
            if view == "side" and facing == "left":
                gaze = -gaze
            eyes = (*eyes[:-1], round(gaze))
            if act == "idle" and not changing and not actor.get("held_props") and not scene.get("prop_tracks"):
                head = sk.quant_head((.22 * gaze, nod))
    if scared and act not in ('walk','run') and kind=='stand':x+=.0011*math.sin(t*math.tau*8.5)
    posture=('stand',0) if kind=='stand' else (kind,round(max(0.,min(1.,settle))*sk.SETTLE_STEPS))
    hold=held_props(actor,scene,t)
    tracked=bool(scene.get('prop_tracks'))
    if tracked:
        from cartoon.skeleton import prop_handoff
        extra=prop_handoff.held_now(actor,scene,t)
        if extra:hold=tuple(sorted(hold+tuple(extra)))
    if hold and view not in rig['capabilities'].get('hold',[]):raise ValueError(f'{name}: props are not held in the {view} view')
    pose_action='grounded_walk' if grounded else act
    phase_i=round(phase*sk.PHASES)%sk.PHASES
    if pivot is not None:
        pose_action='pivot'
        phase_i=round(pivot*sk.PHASES)
        amount=1.
    params=(name,view,height,facing,pose_action,phase_i,round(max(0.,min(1.,amount))*sk.AMOUNTS),head,mouth_sprite,eyes,posture,seat,hold)
    if tracked and with_reach and act in ('pick','give'):
        reach=prop_handoff.reach_for(actor,scene,t,params,x,bob,width,frame_h or round(height/actor['height']))
        if reach:params+=(reach,)
    return x,act,params,bob

def held_props(actor,scene=None,t=0.):
    """V0.5.2: a standardized character's held props as (registry id, hand)
    pairs, in a fixed order (sprite cache key). V0.5.9: a prop with from/until
    line cues is held only between them."""
    from cartoon.catalog.asset_registry import registry
    from cartoon.skeleton.prop_grip import held_at
    reg=registry();held=actor.get('held_props',[])
    if scene is not None:held=held_at(held,scene,t,cue_time)
    return tuple(sorted((reg.entry(i['asset'])['id'],i['hand']) for i in held))

def directed_skeleton_actor(actor,t,scene,height,width,frame_h=None):
    from cartoon.skeleton import skeleton_rig as sk
    x,act,params,bob=skeleton_parameters(actor,t,scene,height,width,frame_h)
    sprite,ax,ay=sk.sprite(*params)
    return sprite,ax,ay,x,bob,act,max(10,height*.15)

def directed_stride_actor(actor,t,scene,height,width):
    from cartoon.rigs.stride_rig import sprite
    x,act,elapsed,amount,_,distance,_=beat_pose(actor,t,scene)
    name=actor['asset'];facing=actor.get('facing','right')
    phase=stride_phase(name,distance*width,height,actor.get('_walk_state')) if act=='walk' else 0.
    im,ax,ay=sprite(name,height,facing,round(phase*48)%48,round(amount*16) if act=='walk' else 0)
    return im,ax,ay,x,0.,act,max(10,height*.15)
