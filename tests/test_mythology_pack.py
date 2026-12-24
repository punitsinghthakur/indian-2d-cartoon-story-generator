"""V0.4.7 production-art integrity, devotional orientation and capability boundaries."""
import copy,hashlib,tempfile,unittest
from pathlib import Path
from PIL import Image,ImageChops
from cartoon.catalog.asset_registry import AssetRegistry,registry,ROOT,read_json,write_json,DEVOTIONAL_ORIENTATION_LOCKED,FIXED_DEVOTIONAL_ICONS
from tools.import_mythology_pack import MYTH_PACKS,extract_pack,validated_edges,FIXED_ICONS
from cartoon.scene.render import read_story,draw_frame

IDS={i for _,_,ids in MYTH_PACKS.values() for i in ids}

class MythologyPackTests(unittest.TestCase):
    def test_all_32_installed_unique_reviewed_art(self):
        r=registry();self.assertEqual(len(IDS),32)
        self.assertGreaterEqual(r.stats()['ready'],91);self.assertGreaterEqual(len(r.entries),402)
        # Horror looks deliberately reuse their base character's artwork.
        previous={hashlib.sha256(r.safe_path(a['file']).read_bytes()).hexdigest()
                  for i,a in r.entries.items() if i not in IDS and a['renderer']!='variant_rig' and a.get('file') and r.inspect(i)['status']=='ready'}
        hashes=set()
        for i in IDS:
            a=r.entry(i);p=r.safe_path(a['file'])
            self.assertEqual(r.inspect(i)['status'],'ready',i)
            h=hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertEqual(h,a['art_sha256']);self.assertNotIn(h,previous|hashes);hashes.add(h)
            self.assertRegex(a['source_sheet_sha256'],r'^[0-9a-f]{64}$')
            with Image.open(p) as im:
                if a['type']=='background':self.assertEqual(im.size,(832,468))
                else:
                    alpha=im.convert('RGBA').getchannel('A')
                    box=alpha.point(lambda x:255 if x>=24 else 0).getbbox()
                    self.assertIsNotNone(box);self.assertGreaterEqual(min(box[0],box[1],im.width-box[2],im.height-box[3]),2)
        self.assertEqual(len(hashes),32)
    def test_both_scripts_use_every_asset(self):
        r=registry()
        for n in ('mythology-devotional-showcase','mythology-devotional-dialogue'):
            s=read_story(ROOT/f'scripts/{n}.json');report=r.preflight(s)
            self.assertTrue(IDS<={x['id'] for x in report['requirements']})
            self.assertEqual(report['errors'],[])
            for sc in s['scenes']:
                self.assertIsNotNone(ImageChops.difference(draw_frame(sc,1.,640,360),draw_frame(sc,2.,640,360)).getbbox())
    def test_unrigged_deities_cannot_claim_talk_or_walk(self):
        r=registry()
        for i in IDS:
            a=r.entry(i)
            if a['type']!='character' or i not in DEVOTIONAL_ORIENTATION_LOCKED:continue
            self.assertEqual(a['renderer'],'static');self.assertEqual(a['actions'],['idle']);self.assertEqual(a['expressions'],['neutral'])
            scene={'background':'bg_royal_court','duration':3,'actors':[{'asset':i,'x':.5,'y':.9,'height':.5,'action':'walk'}],'speech':[]}
            self.assertIn('unsupported_action',{e['code'] for e in r.preflight({'scenes':[scene]})['errors']})
            scene['actors'][0]['action']='idle';scene['speech']=[dict(speaker=i,start=0,end=2,text='नमस्ते')]
            self.assertFalse(r.preflight({'scenes':[scene]})['ready_to_render'])
    def test_deities_keep_original_orientation_and_fixed_icons_do_not_breathe(self):
        r=registry();self.assertEqual(FIXED_ICONS,FIXED_DEVOTIONAL_ICONS)
        for i in IDS&DEVOTIONAL_ORIENTATION_LOCKED:
            scene={'background':'bg_jagannath_sanctum','duration':3,'actors':[{'asset':i,'x':.5,'y':.535,'height':.38,'action':'idle','facing':'left'}],'speech':[]}
            self.assertFalse(r.preflight({'scenes':[scene]})['ready_to_render'])
            scene['actors'][0]['facing']='right';self.assertTrue(r.preflight({'scenes':[scene]})['ready_to_render'])
            if i in FIXED_ICONS:
                a=r.entry(i);self.assertNotIn('idle_motion',a)
                self.assertEqual(a['rig_profile'],'fixed_devotional_icon')
                self.assertEqual(draw_frame(scene,1.,640,360).tobytes(),draw_frame(scene,2.,640,360).tobytes())
        # Invalid manifest must not re-enable breathing on fixed wooden icons.
        with tempfile.TemporaryDirectory() as tmp:
            a=copy.deepcopy(r.entry('char_lord_jagannath'));a['idle_motion']='breathing'
            p=Path(tmp)/'catalog.json';write_json(p,{'schema_version':1,'assets':[a]})
            with self.assertRaisesRegex(ValueError,'must stay fixed'):AssetRegistry(p,Path(tmp))
    def test_grid_validation_and_refuse_overwrite(self):
        self.assertEqual(validated_edges(1536,3,None),[0,512,1024,1536])
        self.assertEqual(validated_edges(1024,2,[0,490,1024]),[0,490,1024])
        with self.assertRaises(ValueError):validated_edges(1024,2,[0,20,1024])
        with tempfile.TemporaryDirectory() as tmp:
            sheet=Path(tmp)/'sheet.png';Image.new('RGB',(160,90),'orange').save(sheet)
            with self.assertRaises(FileExistsError):extract_pack('locations',sheet)
    def test_no_unapproved_grip_on_ritual_props(self):
        r=registry();s={'scenes':[{'background':'bg_temple_garbhagriha','duration':3,'actors':[{'asset':'char_pandit_pujari','x':.5,'y':.9,'height':.5,'held_props':[{'asset':'prop_puja_thali','height':.2,'hand':'right'}]}],'speech':[]}]}
        self.assertFalse(r.preflight(s)['ready_to_render'])

if __name__=='__main__':unittest.main()
