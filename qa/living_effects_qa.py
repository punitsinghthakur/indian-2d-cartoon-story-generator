"""Deterministic image and timing checks for V0.4.9 localized visual FX."""
import argparse,json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from cartoon.catalog.asset_registry import registry,write_json,PROCEDURAL_EFFECTS
from cartoon.scene.living_effects import LIVING_EFFECTS,DISTORTIONS
from cartoon.scene.atmosphere import apply_effect,apply_item,effect_strength,world_effects,scene_atmosphere
from cartoon.story.natural_performance import natural_pose

def fixture(size):
    w,h=size
    a=np.zeros((h,w,4),dtype=np.uint8)
    a[:,:,0]=np.linspace(22,178,w,dtype=np.uint8)
    a[:,:,1]=np.linspace(45,190,h,dtype=np.uint8)[:,None]
    a[:,:,2]=110;a[:,:,3]=255
    im=Image.fromarray(a,'RGBA');d=ImageDraw.Draw(im);d.rectangle((w*.37,h*.22,w*.61,h*.78),fill=(188,130,55,255))
    return im

def audit():
    r=registry();rows=[]
    for n in sorted(PROCEDURAL_EFFECTS):
        assert r.inspect(n)['status']=='ready'
        cases=changed=temporal=0;differences=[]
        for size in ((320,180),(640,360),(1280,720)):
            im=fixture(size);baseline=im.tobytes();old=None
            for t in (.15,.7,1.4,2.3,3.8):
                for strength in (0.,.35,.85):
                    a=apply_effect(im,n,t,strength)
                    assert im.tobytes()==baseline and a.size==size and a.mode=='RGBA'
                    assert a.getchannel('A').getextrema()==(255,255),f'{n} alpha hole'
                    assert a.tobytes()==apply_effect(im,n,t,strength).tobytes(),f'{n} nondeterministic'
                    if strength==0:assert a.tobytes()==baseline
                    if strength>0 and a.tobytes()!=baseline:changed+=1
                    if strength==.85:
                        if old is not None and old!=a.tobytes():temporal+=1
                        old=a.tobytes()
                    cases+=1
                    d=np.abs(np.asarray(a,dtype=np.int16)[:,:,:3]-np.asarray(im,dtype=np.int16)[:,:,:3])
                    differences.append(float(d.mean()))
            if n not in DISTORTIONS:
                item={'asset':n,'intensity':.85,'region':[.25,.25,.5,.5],'window':[.2,.8]}
                scene={'duration':5,'effects':[item]}
                a=apply_item(im,item,scene,2,r)
                aa=np.array(a);bb=np.array(im)
                mask=np.ones((size[1],size[0]),bool);mask[round(size[1]*.25):round(size[1]*.75),round(size[0]*.25):round(size[0]*.75)]=False
                assert np.array_equal(aa[mask],bb[mask]),f'{n} escaped region'
                assert apply_item(im,item,scene,.4,r).tobytes()==baseline
                assert apply_item(im,item,scene,4.6,r).tobytes()==baseline
                cases+=3
        assert changed>0,f'{n}: no actual pixel changes'
        if n not in ('vfx_spider_webs_corner','vfx_vignette_dark'):
            assert temporal>0,f'{n}: no temporal change'
        rows.append({'id':n,'checks':cases,'nonzero_changed_cases':changed,'temporal_changes':temporal,'max_mean_rgb_delta':round(max(differences),3),'deterministic':True,'no_alpha_holes':True,'region_tested':n not in DISTORTIONS})
    # Audio-driven action remains bounded, doesn't touch explicit walk, and ignores narrator.
    a={'asset':'char_king','performance':'natural'}
    b={'asset':'char_queen','performance':'natural'}
    activity=[{'character':'char_king','start':.1,'end':3.,'envelope':[.1]*30+[.95]*43,'hz':25},
              {'character':'char_queen','start':3.3,'end':6.4,'envelope':[.45]*78,'hz':25}]
    sc={'actors':[a,b],'_speech_activity':activity}
    samples=[]
    for t in np.linspace(0,6.7,270):
        for actor in (a,b):
            act,_,amt=natural_pose(actor,sc,float(t),'idle',float(t),.1,.4)
            assert act in ('idle','talk','nod') and 0<=amt<=.82
            assert natural_pose(actor,sc,float(t),'walk',1,.9,0)==('walk',1,.9)
            samples.append((act,amt))
    assert any(act=='nod' for act,_ in samples) and any(act=='talk' for act,_ in samples)
    return dict(status='passed',effects=len(rows),new_effects=len(LIVING_EFFECTS),image_checks=sum(x['checks'] for x in rows),performance_checks=len(samples)*2,effect_profiles=rows,limits='Screen shake and glitch are full-frame camera transforms; corner web and vignette intentionally static. Region is rectangular clipping; no fluid/particle physics or phoneme visemes. Natural performance uses real audio activity, registered rig bounds and preserves positions.')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path);a=p.parse_args()
    result=audit()
    if a.report:write_json(a.report,result)
    print(json.dumps(result,indent=2))
