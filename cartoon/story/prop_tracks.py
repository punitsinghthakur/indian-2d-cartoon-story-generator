"""Single-owner prop track, exact hand sockets and contact validation.

Tracks use scene fractions (independent of Indic-TTS duration). Each state is
either grounded or owned by one explicitly named actor and source-art hand.
No crossfade or interpolation of a floating object is used at contact.

V0.5.2b: tracks owned by standardized characters (skeleton_rig) are checked,
held and measured by cartoon.skeleton.prop_handoff; everything here keeps
serving the village rigs unchanged.
"""
from cartoon.catalog.asset_registry import HAND_PROPS, finite_number, registry
from cartoon.story.choreography import village_parameters
from cartoon.rigs.village_rig import grip_socket,PROFILES,village_sprite
from cartoon.rigs.rigging import PAD
from PIL import Image
import math

def _skeleton_indexes(scene,reg):
    from cartoon.skeleton.prop_handoff import tracks as skeleton_tracks
    return {i for i,_ in skeleton_tracks(scene,reg)}

def schema_errors(scene,reg):
    tracks=scene.get('prop_tracks',[])
    if not isinstance(tracks,list):return [('prop_tracks','Must be a list')]
    if not tracks:return []
    from cartoon.skeleton.prop_handoff import schema_issues
    skeleton=_skeleton_indexes(scene,reg)
    errors=schema_issues(scene,reg) if skeleton else []
    if len(skeleton)==len(tracks):return errors
    return errors+_village_errors(scene,reg,skeleton)

def _village_errors(scene,reg,skip=frozenset()):
    tracks=scene['prop_tracks']
    actors={}
    errors=[];occupied=set()
    for a in scene.get('actors',[]):
        if not isinstance(a,dict):continue
        ident=a.get('id',a.get('asset'))
        if not isinstance(ident,str):continue
        if ident in actors:errors.append(('prop_tracks','Actor IDs must be unique for tracks'))
        actors[ident]=a
        held=a.get('held_props',[])
        for item in held if isinstance(held,list) else []:
            if isinstance(item,dict) and item.get('hand') in ('left','right'):occupied.add((ident,item['hand']))
    for i,tr in enumerate(tracks):
        if i in skip:continue
        key=f'prop_tracks[{i}]'
        if not isinstance(tr,dict):errors.append((key,'Track must be an object'));continue
        ent=reg.resolve(tr.get('asset'))
        if not ent or ent['id'] not in HAND_PROPS:errors.append((key,'Track requires an approved hand-socket prop'))
        if not finite_number(tr.get('height'),.03,.25):errors.append((key,'Track height must be .03..25 of frame height'))
        states=tr.get('states')
        if not isinstance(states,list) or len(states)<2:errors.append((key,'At least two states required'));continue
        prev=-1;track_hands=set()
        for j,state in enumerate(states):
            p=f'{key}.states[{j}]'
            if not isinstance(state,dict):errors.append((p,'State must be an object'));continue
            at=state.get('at')
            if not finite_number(at,0,.99) or at<=prev or (j==0 and at!=0):
                errors.append((p,'Times must start at 0 and be strictly increasing fractions below .99'))
            if finite_number(at,0,.99):prev=at
            if 'ground' in state:
                g=state['ground']
                if set(state)!={'at','ground'} or not isinstance(g,dict) or set(g)!={'x','y'} or not all(finite_number(g.get(k),0,1) for k in ('x','y')):
                    errors.append((p,'Ground state requires normalized bottom-center x,y only'))
            else:
                ident=state.get('actor');side=state.get('hand');a=actors.get(ident) if isinstance(ident,str) else None
                e=reg.resolve(a.get('asset')) if a else None
                if set(state)!={'at','actor','hand'} or not e or e['renderer']!='village_rig' or 'hold' not in e.get('actions',[]) or side not in ('left','right'):
                    errors.append((p,'Owner must identify an existing village rig and left/right hand'))
                else:
                    pair=(ident,side)
                    if pair in occupied:errors.append((p,'Hand is occupied by a static attachment or another track'))
                    track_hands.add(pair)
        occupied.update(track_hands)
    return errors

def active_state(track,t,duration):
    current=track['states'][0]
    for s in track['states'][1:]:
        if t+1e-9 < s['at']*duration:break
        current=s
    return current

def actor_with_tracks(actor,scene,t):
    ident=actor.get('id',actor['asset']);held=list(actor.get('held_props',[]))
    tracks=scene.get('prop_tracks',[])
    skip=_skeleton_indexes(scene,registry()) if tracks else ()
    for i,tr in enumerate(tracks):
        if i in skip:continue   # standardized characters hold track props themselves
        st=active_state(tr,t,scene['duration'])
        if st.get('actor')==ident:held.append({'asset':tr['asset'],'hand':st['hand'],'height':tr['height'],'_track':True})
    return {**actor,'held_props':held}

def track_dimensions(track,height,reg=None):
    reg=reg or registry();ent=reg.entry(track['asset']);gx,gy=HAND_PROPS[ent['id']]
    hh=max(1,round(height*track['height']))
    with Image.open(reg.safe_path(ent['file'])) as im:ww=max(1,round(im.width*hh/im.height))
    return ww,hh,round(ww*gx),round(hh*gy)

def hand_contact(actor,side,t,scene,width,height,reg=None):
    """World-space grip uses precisely the same quantized pose as draw_frame."""
    reg=reg or registry();ident=actor.get('id',actor['asset'])
    a={**actor,'asset':reg.entry(actor['asset'])['id'],'id':ident}
    # Evaluate owner pose at transition, even when the state is not yet active.
    a=actor_with_tracks(a,scene,t)
    if side not in [q['hand'] for q in a['held_props']]:
        a['held_props'].append({'hand':side,'asset':'prop_bucket_well','height':.12})
    hh=round(a['height']*height);x,act,p=village_parameters(a,t,scene,hh,width)
    w,h=PROFILES[a['asset']]['size'];scale=hh/h;ww=round((w+2*PAD)*scale)
    ax=round((PAD+w*.5)*scale);ay=round((PAD+h)*scale)
    if a.get('facing','right')=='left':ax=ww-ax
    gx,gy=grip_socket(*p[:6],side,p[-1])
    sprite,_,_=village_sprite(*p)
    if not (0<=gx<sprite.width and 0<=gy<sprite.height) or sprite.getpixel((gx,gy))[3]<128:
        raise ValueError(f'{ident}: contact socket is not on painted palm')
    return round(width*x)-ax+gx,round(height*a['y'])-ay+gy,act

def state_contact(track,state,t,scene,width,height,reg=None):
    if 'ground' in state:
        ww,hh,gx,gy=track_dimensions(track,height,reg)
        return round(width*state['ground']['x'])-ww//2+gx,round(height*state['ground']['y'])-hh+gy,'ground'
    actor=next(a for a in scene['actors'] if a.get('id',a['asset'])==state['actor'])
    return hand_contact(actor,state['hand'],t,scene,width,height,reg)

def validate_contacts(scene,width,height,reg=None):
    """Fail before encoding if a handoff/pickup would teleport the prop."""
    rows=[]
    tracks=scene.get('prop_tracks',[])
    skip=_skeleton_indexes(scene,reg or registry()) if tracks else ()
    if skip:
        from cartoon.skeleton.prop_handoff import contact_rows
        rows+=contact_rows(scene,width,height,reg)
    for i,tr in enumerate(tracks):
        if i in skip:continue
        for old,new in zip(tr['states'],tr['states'][1:]):
            t=new['at']*scene['duration']
            a=state_contact(tr,old,t,scene,width,height,reg);b=state_contact(tr,new,t,scene,width,height,reg)
            error=math.dist(a[:2],b[:2]);tol=max(3,height*.009)
            if 'ground' in old or 'ground' in new:
                active=b[2] if 'ground' in old else a[2]
                if active not in ('pick','bend'):raise ValueError(f'Track {i} ground contact requires bend/pick')
            elif a[2]!='give' or b[2]!='give':raise ValueError(f'Track {i} handoff requires give pose on both actors')
            if error>tol:raise ValueError(f'Track {i} contact mismatch at {new["at"]}: {error:.1f}px > {tol:.1f}px')
            rows.append({'track':i,'at':new['at'],'source':old.get('actor','ground'),'destination':new.get('actor','ground'),'gap_px':round(error,3),'tolerance_px':round(tol,3)})
    return rows
