"""Add a new character without editing Python.

  look      same drawing, new identity (colours, hair, eyes, ghost). Instant.
  onboard   auto select a rig, fit face points, generate previews and run QA.
  adjust    apply JSON-only landmark corrections and repeat QA.
  draft     cut a front/side/back sheet, estimate every point from the most
            similar existing character, write pack.json and a review picture.
  check     verify art, points, walking, mouths, eyes; write a contact sheet.
  approve   after you have looked at both pictures, make it usable in stories.

Estimated points are a starting place. Correct numbers in pack.json (native
pixels of each view) until the review picture and `check` are right.
"""
import argparse,copy,hashlib,json,sys,tempfile,shutil
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from cartoon.catalog import character_packs as packs
from cartoon.views import character_views as cv
from cartoon.catalog.asset_registry import DEFAULT_MANIFEST,read_json,write_json
from cartoon.views.prepare_turnaround import prepare
from character_onboarding import prepare_input, rank_templates, refine_face, eye_white_mask
from cartoon.voice.voice_styles import STYLES,check as check_voice
CUFFS={'char_kid_girl':213,'char_father_village':239,'char_grandmother':222,'char_vegetable_seller':239,'char_teacher_female':194}
POINTS={'c','corner','upper','closed','open','neck'};LISTS={'erase','stache','poly','near','leg','arm'}
XS={'w','hinge','anchor','stride'};YS={'h','smile','chin','hem','shoe','lift','cuff'}

def scaled(cfg,sx,sy):
    out={}
    for k,v in cfg.items():
        if v is None or k in ('rest','lip'):out[k]=copy.deepcopy(v)
        elif k in POINTS:out[k]=[v[0]*sx,v[1]*sy]
        elif k in ('poly','near'):out[k]=[[round(p[0]*sx),round(p[1]*sy)] for p in v]
        elif k in LISTS:out[k]=[[p[0]*sx,p[1]*sy] for p in v]
        elif k in XS:out[k]=v*sx
        elif k in YS:out[k]=v*sy
        elif k=='box':out[k]=[round(v[0]*sx),round(v[1]*sy),round(v[2]*sx),round(v[3]*sy)]
        elif k=='depth':out[k]=[q*sy for q in v]
        else:raise ValueError(f'no scaling rule for {k}')
    def tidy(x):return [tidy(i) for i in x] if isinstance(x,(list,tuple)) else round(x,2) if isinstance(x,float) else x
    out={k:tidy(v) for k,v in out.items()}
    for k in ('hem','shoe','cuff'):
        if k in out:out[k]=round(out[k])
    return out

def find_splits(sheet):
    """Two widest empty columns between three separate figures."""
    with Image.open(sheet) as im:
        if im.mode!='RGBA':raise ValueError('Sheet needs a real transparent background (RGBA PNG)')
        used=(np.asarray(im.getchannel('A'))>=16).any(0)
    x=np.flatnonzero(used);gaps=[(b-a,(a+b)//2) for a,b in zip(x,x[1:]) if b-a>16]
    if len(gaps)<2:raise ValueError('Leave clear empty space between front, side and back, or pass --splits')
    return sorted(int(c) for _,c in sorted(gaps)[-2:])

def folder(name):return cv.ASSETS/packs.FOLDER/name

def templates():
    """Built-ins plus already approved data packs; no draft can seed another."""
    from cartoon.rigs.village_turnaround_rigs import RIGS
    from cartoon.views.view_faces import FRONT,SIDE,CHIN_BACK
    from cartoon.views.view_eyes import EYES
    pool={n:{'profile':cv.PROFILES[n],'rig':{**RIGS[n],'cuff':CUFFS[n]},
             'front':FRONT[n],'side':SIDE[n],'eyes':EYES[n],'chin_back':CHIN_BACK[n]}
          for n in CUFFS}
    for p in sorted((cv.ASSETS/packs.FOLDER).glob('*/pack.json')):
        pack=packs.read(p)
        if pack['status']=='approved':pool[pack['id']]=packs.rows(pack)
    return pool


def _destination(name,overwrite=False):
    if not packs.ID.fullmatch(name):raise ValueError('ID must look like char_new_name')
    dest=folder(name)
    if name in cv.PROFILES and name not in packs.INSTALLED:raise ValueError(f'{name} is a built-in character')
    if any(a['id']==name and a['status']=='approved' for a in read_json(DEFAULT_MANIFEST)['assets']):
        raise ValueError(f'{name} is an approved asset; use a new ID')
    if dest.exists():
        if (dest/'pack.json').exists() and packs.read(dest/'pack.json')['status']=='approved':
            raise ValueError(f'{name} is approved; use a new ID to preserve the previous version')
        if not overwrite:raise FileExistsError(f'{dest} exists; pass --overwrite for drafts only')
    return dest


def draft(name,sheet,template='auto',height=None,splits=None,gender='female',overwrite=False,
          facing='right',description='',voice_style=None,refine=False):
    if gender not in ('female','male'):raise ValueError('Choose gender male or female')
    if voice_style is not None:check_voice(voice_style)
    if height is not None and not 240<=height<=1000:raise ValueError('Height must be 240–1000 pixels')
    if facing not in ('left','right'):raise ValueError('Expected side facing left or right')
    dest=_destination(name,overwrite);dest.parent.mkdir(parents=True,exist_ok=True)
    pool=templates();pool.pop(name,None)
    if template!='auto' and template not in pool:raise ValueError(f'Unknown compatible template: {template}')
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage=Path(tmp);h=height or (pool[template]['profile']['front'][1][1] if template!='auto' else 500)
        made=prepare_input(sheet,stage,h,splits,facing,find_splits)
        images={v:Image.open(stage/f'{v}.png').copy() for v in packs.VIEWS}
        ranked=rank_templates(images,{n:p['profile'] for n,p in pool.items()})
        if template=='auto':
            if not ranked:raise ValueError('No usable rig template')
            template=ranked[0]['template']
            h=height or pool[template]['profile']['front'][1][1]
            if images['front'].height!=h:
                for v in packs.VIEWS:(stage/f'{v}.png').unlink()
                made=prepare_input(sheet,stage,h,splits,facing,find_splits)
                images={v:Image.open(stage/f'{v}.png').copy() for v in packs.VIEWS}
        t=pool[template];tsize={v:t['profile'][v][1] for v in packs.VIEWS};k={v:(made[v]['size'][0]/tsize[v][0],h/tsize[v][1]) for v in packs.VIEWS}
        rig=scaled(t['rig'],*k['side'])
        eyes={v:[[[round(e[0]*sx,1),round(e[1]*sy,1),round(e[2]*sx,1),round(e[3]*sy,1)],[round(b[0]*sx),round(b[1]*sy),round(b[2]*sx),round(b[3]*sy)]] for e,b in t['eyes'][v]] for v in ('front','side') for sx,sy in [k[v]]}
        pack={'schema':1,'id':name,'status':'draft','template':template,'gender':gender,'description':description,
              'views':{v:{'file':f'{packs.FOLDER}/{name}/{v}.png','size':list(made[v]['size']),'art_sha256':made[v]['sha256']} for v in packs.VIEWS},
              'rig':rig,'face':{'front':scaled(t['front'],*k['front']),'side':scaled(t['side'],*k['side'])},'eyes':eyes,'chin_back':round(t['chin_back']*k['back'][1])}
        if voice_style is not None:pack['voice_style']=voice_style
        fits=refine_face(pack,images,t['profile']) if refine else []
        write_json(stage/'pack.json',pack)
        write_json(stage/'fit-report.json',{'selected_template':template,'ranked_templates':ranked,'landmark_matches':fits,
            'review_required':True,'method':'silhouette distance and bounded edge-patch registration; not a rig certification'})
        # Do not destroy an existing draft unless preparation succeeded.
        if dest.exists():
            backup=stage/'previous';dest.rename(backup)
        else:backup=None
        try:
            dest.mkdir()
            for f in stage.iterdir():
                if f!=backup:f.rename(dest/f.name)
            review(name)
        except Exception:
            shutil.rmtree(dest,ignore_errors=True)
            if backup:backup.rename(dest)
            raise
    return pack


def onboard(name,sheet,template='auto',height=None,splits=None,gender='female',overwrite=False,
            facing='right',description='',voice_style=None):
    draft(name,sheet,template,height,splits,gender,overwrite,facing,description,voice_style,refine=True)
    return check(name)


def adjust(name,changes):
    """JSON-only corrections to an existing draft, then regenerate QA."""
    path=folder(name)/'pack.json';pack=packs.read(path)
    if pack['status']!='draft':raise ValueError('Approved packs are immutable; onboard a new ID')
    if not isinstance(changes,dict) or set(changes)-{'rig','face','eyes','chin_back','description','voice_style'}:
        raise ValueError('Only rig, face, eyes, chin_back, description and voice_style can be adjusted')
    def merge(old,new):
        if isinstance(old,dict):
            if not isinstance(new,dict) or set(new)-set(old):raise ValueError('Unknown landmark key')
            return {**old,**{k:merge(old[k],v) for k,v in new.items()}}
        return copy.deepcopy(new)
    corrected=copy.deepcopy(pack)
    for k,v in changes.items():
        if k=='voice_style':check_voice(v)
        corrected[k]=merge(pack[k],v) if k in pack else v
    packs.validate_geometry(corrected)
    write_json(path,corrected);review(name)
    return check(name)

def review(name):
    """Draw every measured point on the art, three times enlarged."""
    d=folder(name);pack=packs.read(d/'pack.json');S=3;ims={v:Image.open(d/f'{v}.png').convert('RGBA') for v in ('front','side')};w=sum(i.width for i in ims.values())*S+60;h=max(i.height for i in ims.values())*S+20
    out=Image.new('RGB',(w,h),(96,124,140));g=ImageDraw.Draw(out);x0=20
    for v,im in ims.items():
        big=im.resize((im.width*S,im.height*S),Image.Resampling.LANCZOS);out.paste(big,(x0,10),big);P=lambda p,o=x0:(o+p[0]*S,10+p[1]*S);f=pack['face'][v]
        for e,b in pack['eyes'][v]:
            g.ellipse((*P((e[0]-e[2],e[1]-e[3])),*P((e[0]+e[2],e[1]+e[3]))),outline=(0,255,255),width=2);g.rectangle((*P(b[:2]),*P(b[2:])),outline=(0,160,255),width=2)
        g.polygon([P(p) for p in f['erase']],outline=(255,0,255),width=2);g.line((*P((0,f['chin'])),*P((im.width,f['chin']))),fill=(255,220,0),width=2)
        for q in (['c'] if v=='front' else ['corner','upper','closed','open']):px,py=P(f[q]);g.ellipse((px-5,py-5,px+5,py+5),fill=(255,0,0))
        if v=='side':
            r=pack['rig'];g.polygon([P(p) for p in r['poly']],outline=(0,255,0),width=2);g.line([P(p) for p in r['arm']],fill=(255,255,255),width=3)
            if r.get('leg'):g.line([P(p) for p in r['leg']],fill=(255,255,255),width=3)
            for q in ('hem','shoe'):g.line((*P((0,r[q])),*P((im.width,r[q]))),fill=(255,140,0),width=2)
        x0+=im.width*S+20
    out.save(d/'review-points.png');return d/'review-points.png'

def _check(name):
    """Hard failures raise; the returned contact sheet still needs human eyes."""
    from cartoon.views.character_views import pose_source,talking_source,neck_point,source,sprite
    from cartoon.rigs.rigging import alpha_connected_fraction,PAD
    d=folder(name);pack=packs.read(d/'pack.json')
    if name in packs.INSTALLED:
        for f in (cv.source,cv.pose_source,cv.sprite,cv.side_layers):f.cache_clear()
    from cartoon.rigs import village_turnaround_rigs as vt; from cartoon.views import view_faces as vf; from cartoon.views import view_eyes as ve
    for f in (vt.layers,vf.clean_face,vf.face_patch,vf.chin_join,ve._parts,ve.eye_patch):f.cache_clear()
    packs.install(pack);cv.validate_assets(name,cv.ASSETS);problems=[]
    for v in ('front','side'):
        a=np.asarray(source(name,v)).astype(int)
        for i,(e,_) in enumerate(pack['eyes'][v]):
            Y,X=np.mgrid[0:a.shape[0],0:a.shape[1]]+.5;m=((X-e[0])/e[2])**2+((Y-e[1])/e[3])**2<=1;white=eye_white_mask(a)&m
            if white.sum()<.14*m.sum():problems.append(f'{v} eye {i+1}: ellipse is not on the painted eye white')
    for v in packs.VIEWS:
        for q in range(0,48,4):
            try:
                im,quality,error=pose_source(name,v,q,16)
                if quality<.12:problems.append(f'{v} step {q}: joint overlap {quality:.2f}');break
                if error>.15:problems.append(f'{v} step {q}: foot slips {error:.2f}px');break
                if v!='back':
                    for mouth in ((0,0),(5,2),(9,0),(3,-4),(3,-1,1)):
                        t=talking_source(name,v,q,16,mouth,(2,1),(0,len(mouth)==3))
                        if alpha_connected_fraction(t,neck_point(name,v))<.99:raise ValueError(f'mouth {mouth} breaks the silhouette')
            except (ValueError,IndexError) as exc:problems.append(f'{v} step {q}: {exc}');break
    if not problems:
        H=330;tiles=[]
        for v,q,am,m,eyes in (('front',0,0,None,(0,False)),('front',0,0,(9,0),(0,False)),('front',0,0,(4,-3),(3,False)),('front',0,0,(3,-1,1),(0,True)),('front',10,16,None,(0,False)),('side',0,0,None,(0,False)),('side',6,16,(9,0),(0,False)),('side',18,16,(0,0),(3,False)),('side',30,16,(3,-1,1),(0,True)),('back',10,16,None,(0,False))):tiles.append(sprite(name,v,H,'right',q,am,m,(0,0),eyes)[0])
        # Include the opposite travel direction using the real renderer.
        tiles.extend(sprite(name,'side',H,'left',q,16,(9,0),(0,0),(0,False))[0] for q in (6,18,30))
        out=Image.new('RGB',(sum(t.width for t in tiles),max(t.height for t in tiles)),(96,124,140));x=0
        for t in tiles:out.paste(t,(x,0),t);x+=t.width
        out.save(d/'review-poses.png')
    return problems

def check(name):
    """Check without leaking draft registrations; persist actionable QA."""
    from cartoon.rigs import village_turnaround_rigs as vt; from cartoon.views import view_faces as vf; from cartoon.views import view_eyes as ve
    tables=(cv.PROFILES,vt.RIGS,vf.FRONT,vf.SIDE,ve.EYES,vf.CHIN_BACK,packs.INSTALLED)
    previous=[(name in t,t.get(name)) for t in tables]
    d=folder(name);(d/'review-poses.png').unlink(missing_ok=True)
    try:
        pack=packs.read(d/'pack.json');packs.validate_geometry(pack);review(name)
        problems=_check(name)
    except (ValueError,IndexError,KeyError,TypeError,OSError) as exc:
        problems=[str(exc)]
    finally:
        for t,(had,value) in zip(tables,previous):
            if had:t[name]=value
            else:t.pop(name,None)
        for f in (cv.source,cv.pose_source,cv.sprite,cv.side_layers,vt.layers,vf.clean_face,vf.face_patch,vf.chin_join,ve._parts,ve.eye_patch):f.cache_clear()
    write_json(d/'onboarding-report.json',{'id':name,'pack_sha256':hashlib.sha256((d/'pack.json').read_bytes()).hexdigest() if (d/'pack.json').is_file() else None,'technical_checks':'failed' if problems else 'passed',
               'problems':problems,'visual_review_required':True,'approval':'manual',
               'review_points':'review-points.png','review_poses':None if problems else 'review-poses.png'})
    return problems

def approve(name,reviewed=False,manifest=DEFAULT_MANIFEST,description=''):
    if not reviewed:raise ValueError('Look at review-points.png and review-poses.png first, then pass --reviewed')
    d=folder(name);fit=read_json(d/'fit-report.json') if (d/'fit-report.json').is_file() else {}
    if fit.get('landmark_matches'):
        report=read_json(d/'onboarding-report.json') if (d/'onboarding-report.json').is_file() else {}
        if report.get('technical_checks')!='passed' or report.get('pack_sha256')!=hashlib.sha256((d/'pack.json').read_bytes()).hexdigest() or not all((d/f).is_file() for f in ('review-points.png','review-poses.png')):
            raise ValueError('Run check and review the current images before approval')
    problems=check(name)
    if problems:raise ValueError('; '.join(problems))
    path=folder(name)/'pack.json';pack=packs.read(path)
    if pack['status']!='draft':raise ValueError('Pack is already approved; preserve it and use a new ID')
    data=read_json(manifest);old=[a for a in data['assets'] if a['id']==name]
    pack['status']='approved'
    if old and old[0]['status']=='approved':raise ValueError(f'{name} is already an approved asset')
    entry=old[0] if old else {'id':name,'type':'character','group':'custom','description':description or pack.get('description') or name,'source':'project'}
    entry.update(status='approved',renderer='view_rig',file=pack['views']['front']['file'],art_sha256=pack['views']['front']['art_sha256'],gender=pack['gender'],actions=['idle','talk','walk'],expressions=['neutral','scared'],rig_profile='data_pack')
    if 'voice_style' in pack:entry['voice_style']=pack['voice_style']
    if not old:data['assets'].append(entry)
    from cartoon.catalog.asset_registry import AssetRegistry
    original=path.read_bytes();staged=Path(str(manifest)+'.character-pack.tmp')
    from cartoon.rigs import village_turnaround_rigs as vt; from cartoon.views import view_faces as vf; from cartoon.views import view_eyes as ve
    tables=(cv.PROFILES,vt.RIGS,vf.FRONT,vf.SIDE,ve.EYES,vf.CHIN_BACK,packs.INSTALLED)
    previous=[(name in t,t.get(name)) for t in tables]
    try:
        write_json(path,pack);packs.install(pack);write_json(staged,data)
        AssetRegistry(staged,cv.ASSETS)
        staged.replace(manifest)
    except Exception:
        path.write_bytes(original);staged.unlink(missing_ok=True)
        for t,(had,value) in zip(tables,previous):
            if had:t[name]=value
            else:t.pop(name,None)
        raise
    write_json(folder(name)/'actor-example.json',{'asset':name,'id':'patra','action':'talk','character_view':'front','x':.5,'y':.95,'height':.7})
    return entry

def add_look(name,base,look,gender,manifest=DEFAULT_MANIFEST,description=''):
    """Register a look; AssetRegistry then validates the whole file."""
    from cartoon.catalog.asset_registry import AssetRegistry
    from cartoon.rigs.horror_cast import validate_look
    from cartoon.rigs.village_rig import ALL_PROFILES,capabilities
    validate_look(look);data=read_json(manifest);old=[a for a in data['assets'] if a['id']==name]
    if not packs.ID.fullmatch(name) or base not in ALL_PROFILES:raise ValueError('Use a char_ id and a talking village-rig base')
    if old and old[0]['status']=='approved' and old[0]['renderer']!='variant_rig':raise ValueError(f'{name} is already an approved asset')
    entry=old[0] if old else {'id':name,'type':'character','group':'custom','description':description or name,'source':'project'}
    acts=capabilities(base)&{'idle','talk','walk','gesture','nod'};acts=(acts-{'walk'})|{'float'} if 'spirit' in look else acts
    entry.update(status='approved',renderer='variant_rig',base=base,file=ALL_PROFILES[base]['file'],look=look,gender=gender,actions=sorted(acts),expressions=['neutral'],rig_profile='look_on_measured_rig',art_origin='recoloured project artwork; no new painting')
    entry.pop('art_sha256',None)
    if not old:data['assets'].append(entry)
    test=Path(str(manifest)+'.tmp');write_json(test,data)
    try:AssetRegistry(test)
    except Exception:test.unlink();raise
    test.replace(manifest);return entry

def main():
    ap=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter);sub=ap.add_subparsers(dest='cmd',required=True)
    p=sub.add_parser('look');p.add_argument('id');p.add_argument('--base',required=True);p.add_argument('--look',type=Path,required=True,help='JSON file, see horror_cast.py');p.add_argument('--gender',choices=['male','female'],required=True);p.add_argument('--description',default='')
    for cmd in ('draft','onboard'):
        p=sub.add_parser(cmd);p.add_argument('id');p.add_argument('sheet',type=Path,help='RGBA sheet or folder with front.png, side.png, back.png')
        p.add_argument('--template',default='auto');p.add_argument('--gender',choices=['male','female'],required=True)
        p.add_argument('--height',type=int);p.add_argument('--splits',nargs=2,type=int);p.add_argument('--overwrite',action='store_true')
        p.add_argument('--side-facing',choices=['right','left'],default='right');p.add_argument('--description',default='');p.add_argument('--voice-style',choices=sorted(STYLES))
    p=sub.add_parser('adjust');p.add_argument('id');p.add_argument('changes',type=Path)
    p=sub.add_parser('check');p.add_argument('id')
    p=sub.add_parser('approve');p.add_argument('id');p.add_argument('--reviewed',action='store_true');p.add_argument('--description',default='')
    a=ap.parse_args()
    if a.cmd=='look':print(json.dumps(add_look(a.id,a.base,read_json(a.look),a.gender,description=a.description),ensure_ascii=False,indent=2))
    elif a.cmd in ('draft','onboard'):
        result=(draft if a.cmd=='draft' else onboard)(a.id,a.sheet,a.template,a.height,a.splits,a.gender,a.overwrite,a.side_facing,a.description,a.voice_style)
        print('Review:',folder(a.id))
        if a.cmd=='onboard':
            print('\n'.join(result) if result else 'Technical QA passed; visually review before approval.')
            return 2 if result else 0
    elif a.cmd=='adjust':
        problems=adjust(a.id,read_json(a.changes));print('\n'.join(problems) if problems else 'Technical QA passed; visually review before approval.');return 2 if problems else 0
    elif a.cmd=='check':
        problems=check(a.id);print('\n'.join(problems) if problems else f"OK. Now look at {folder(a.id)/'review-poses.png'}");return 2 if problems else 0
    else:print(json.dumps(approve(a.id,a.reviewed,description=a.description),ensure_ascii=False,indent=2))
    return 0
if __name__=='__main__':sys.exit(main())
