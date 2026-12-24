import copy,json,sys,tempfile,unittest,wave
from pathlib import Path
import numpy as np
from PIL import Image
from cartoon.catalog.asset_registry import AssetRegistry,DEFAULT_MANIFEST,registry
from cartoon.scene.render import add_effects,draw_frame
from cartoon.rigs.horror_cast import validate_look,visibility
from cartoon.scene import sfx
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'tools'))
LOOKS=[i for i,a in registry().entries.items() if a['renderer']=='variant_rig']
def scene(*actors,bg='bg_haunted_haveli_ext',**k):return {'background':bg,'duration':4,'actors':list(actors),**k}
def person(asset,**k):return {'asset':asset,'id':'patra','x':.5,'y':.95,'height':.7,'action':'idle',**k}
def codes(s):return {e['code'] for e in registry().preflight({'scenes':[s]})['errors']}

class HorrorCastTests(unittest.TestCase):
    def test_every_look_renders_and_talks(self):
        self.assertGreaterEqual(len(LOOKS),8);empty=draw_frame(scene(),1,480,270)
        for name in LOOKS:
            s=scene(person(name,action='talk'));self.assertEqual(codes(s),set(),name)
            quiet=draw_frame(s,1,480,270);self.assertNotEqual(quiet.tobytes(),empty.tobytes(),name)
            s['_speech_activity']=[{'character':'patra','start':.2,'end':3.,'envelope':[.9]*70,'hz':25,'text':'आओ आओ आओ'}]
            self.assertNotEqual(draw_frame(s,1,480,270).tobytes(),quiet.tobytes(),name)
    def test_base_character_is_unchanged_by_its_look(self):
        a=draw_frame(scene(person('char_teacher_female',character_view='front')),1,480,270).tobytes()
        draw_frame(scene(person('char_chudail_classic',character_view='front')),1,480,270)
        self.assertEqual(a,draw_frame(scene(person('char_teacher_female',character_view='front')),1,480,270).tobytes())
    def test_spirits_drift_and_vanish(self):
        ghost=person('char_bhoot_ghost_female',action='float',end_x=.7,visibility={'vanish':[.5,.9]});s=scene(ghost);self.assertEqual(codes(s),set())
        self.assertEqual(visibility(ghost,3.9,4),0.);self.assertEqual(draw_frame(s,3.7,480,270).tobytes(),draw_frame(scene(),3.7,480,270).tobytes())
        self.assertNotEqual(draw_frame(s,.6,480,270).tobytes(),draw_frame(s,1.4,480,270).tobytes())
    def test_unsupported_requests_are_blocked(self):
        self.assertIn('unsupported_action',codes(scene(person('char_bhoot_ghost_male',action='walk'))))
        self.assertIn('unsupported_action',codes(scene(person('char_chudail_classic',action='float'))))
        self.assertIn('unsupported_expression',codes(scene(person('char_kid_boy',expression='scared'))))
        self.assertIn('invalid_visibility',codes(scene(person('char_kid_boy',visibility={'appear':[0,.5]}))))
        self.assertIn('invalid_visibility',codes(scene(person('char_shadow_entity',visibility={'appear':[.5,.2]}))))
        for bad in ({},{'eyes':[1,2]},{'hair':'red'},{'spirit':{'alpha':5}},{'recolor':[{'from':'x','to':[0,0,0]}]}):
            with self.assertRaises(ValueError):validate_look(bad)
    def test_scared_and_blink_change_only_the_face(self):
        from cartoon.views.character_views import PROFILES,talking_source
        from cartoon.rigs.rigging import PAD
        for name in PROFILES:
            for view in ('front','side'):
                plain=np.asarray(talking_source(name,view,0,0)).astype(int)
                for eyes in ((3,False),(1,False),(0,True)):
                    d=np.abs(np.asarray(talking_source(name,view,0,0,None,(0,0),eyes)).astype(int)-plain).max(2)>3;ys=np.nonzero(d)[0]
                    self.assertGreater(len(ys),40,(name,view,eyes));self.assertLess(ys.max()-PAD,130,(name,view,eyes))
    def test_night_plates_match_their_day_paintings(self):
        import hashlib
        for i,a in registry().entries.items():
            if a.get('lighting')=='night':
                src=a['art_origin'].rsplit(' ',1)[1];self.assertEqual(hashlib.sha256((ROOT/'assets'/src).read_bytes()).hexdigest(),a['source_art_sha256'],i)

    def test_scrolling_fog_has_no_vertical_seam(self):
        from cartoon.scene.atmosphere import fog_texture
        x=fog_texture((640,360)).astype(int);self.assertLess(np.abs(x[:,0]-x[:,-1]).max(),8)

class SoundTests(unittest.TestCase):
    def test_all_sounds_are_finite_audible_and_repeatable(self):
        for n in sfx.MAKERS:
            x=sfx.sound(n);self.assertTrue(np.isfinite(x).all());self.assertGreater(np.abs(x).max(),.1);self.assertLess(np.abs(x).max(),1)
            sfx.sound.cache_clear();self.assertTrue(np.array_equal(x,sfx.sound(n)))
    def test_mix_ducks_under_speech_and_keeps_length(self):
        s={'duration':4.,'sfx':[{'asset':'sfx_wind_howl','at':0}]};loud=sfx.mix([s]);soft=sfx.mix([{**s,'_speech_activity':[{'character':'narrator','start':1.,'end':3.}]}])
        self.assertEqual(len(loud),4*sfx.RATE);m=slice(int(1.4*sfx.RATE),int(2.6*sfx.RATE));self.assertLess(np.std(soft[m]),.72*np.std(loud[m]))
    def test_final_track_never_clips_and_bad_cues_block(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.wav'
            with wave.open(str(p),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(22050);w.writeframes((np.full(44100,.95)*32767).astype('<i2').tobytes())
            add_effects(p,[{'duration':2.,'sfx':[{'asset':'sfx_thunder_crack','at':0,'volume':1.5}]}])
            with wave.open(str(p)) as w:x=np.frombuffer(w.readframes(w.getnframes()),'<i2');self.assertEqual(len(x),44100);self.assertLessEqual(np.abs(x.astype(int)).max(),32767)
        for bad in ({'asset':'sfx_owl_hoot','at':2},{'asset':'sfx_owl_hoot','volume':9},{'asset':'sfx_owl_hoot','at':{'line':1}},'sfx_owl_hoot'):self.assertIn('invalid_sfx',codes(scene(sfx=[bad])))

class NewCharacterTests(unittest.TestCase):
    """A never-seen ID goes from sheet to rendered dialogue without code edits."""
    def test_sheet_to_story(self):
        import add_character as tool; from cartoon.catalog import character_packs as packs; from cartoon.views import character_views as cv; from cartoon.catalog import asset_registry as ar; from cartoon.scene import render
        name='char_test_newcomer';sheet=Image.new('RGBA',(1500,1060));x=60
        for v in packs.VIEWS:
            im=Image.open(ROOT/f'assets/characters/views/teacher_female/{v}.png');im=im.resize((round(im.width*2.16),round(im.height*1.96)),Image.Resampling.LANCZOS);sheet.alpha_composite(im,(x,30));x+=im.width+70
        with tempfile.TemporaryDirectory() as d:
            d=Path(d);old=cv.ASSETS;sheet.save(d/'sheet.png');manifest=d/'registry.json';manifest.write_text(DEFAULT_MANIFEST.read_text(encoding='utf-8'),encoding='utf-8')
            try:
                cv.ASSETS=d;tool.draft(name,d/'sheet.png','char_teacher_female');self.assertTrue((d/packs.FOLDER/name/'review-points.png').is_file())
                with self.assertRaises(ValueError):tool.approve(name,False,manifest)
                pack=json.loads((d/packs.FOLDER/name/'pack.json').read_text());bad=copy.deepcopy(pack);bad['eyes']['front'][0][0][1]+=40
                (d/packs.FOLDER/name/'pack.json').write_text(json.dumps(bad));self.assertTrue(any('eye 1' in p for p in tool.check(name)))
                (d/packs.FOLDER/name/'pack.json').write_text(json.dumps(pack));entry=tool.approve(name,True,manifest);self.assertEqual(entry['renderer'],'view_rig')
                reg=AssetRegistry(manifest,ROOT/'assets');reg.root=d
                actor=person(name,action='walk',character_view='auto',expression='scared',x=.2,y=.9,height=.6,walk_path={'start':0,'end':1,'points':[[.2,.9,.6],[.7,.9,.6]]})
                errors=[e for e in reg.preflight({'scenes':[scene(actor)]})['errors'] if e.get('asset') not in ('bg_haunted_haveli_ext',)];self.assertEqual([e for e in errors if 'actors' in e['location']],[])
                im=cv.sprite(name,'side',300,'right',6,16,(6,0),(1,1),(0,True))[0];self.assertGreater(im.width,50)
            finally:
                cv.ASSETS=old;packs.INSTALLED.pop(name,None)
                from cartoon.rigs import village_turnaround_rigs as vt; from cartoon.views import view_faces as vf; from cartoon.views import view_eyes as ve
                for t in (cv.PROFILES,vt.RIGS,vf.FRONT,vf.SIDE,ve.EYES,vf.CHIN_BACK):t.pop(name,None)
    def test_new_look_needs_only_data(self):
        import add_character as tool
        with tempfile.TemporaryDirectory() as d:
            m=Path(d)/'registry.json';m.write_text(DEFAULT_MANIFEST.read_text(encoding='utf-8'),encoding='utf-8')
            tool.add_look('char_test_bhootni','char_grandmother',{'mono':[200,255,220],'eyes':[255,0,0],'spirit':{'alpha':.7}},'female',m)
            r=AssetRegistry(m);self.assertEqual(r.inspect('char_test_bhootni')['status'],'ready');self.assertIn('float',r.entry('char_test_bhootni')['actions'])
            with self.assertRaises(ValueError):tool.add_look('char_king','char_grandmother',{'mono':[1,1,1]},'male',m)
if __name__=='__main__':unittest.main()
