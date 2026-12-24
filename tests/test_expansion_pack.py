"""Actual installed asset coverage; static capability boundaries; reviewed hash."""
import copy
import hashlib
import tempfile
import unittest
from pathlib import Path
from PIL import Image,ImageChops
from cartoon.catalog.asset_registry import ROOT, AssetRegistry, registry, read_json, write_json
from cartoon.scene.render import draw_frame
from tools.import_expansion_pack import EXPANSION_PACKS,extract_pack
from tools.import_asset_sheet import PACKS

IDS={i for p in EXPANSION_PACKS.values() for i in p[2]}

class ExpansionPackTests(unittest.TestCase):
    def test_all_22_ready_and_distinct_from_previous_pack(self):
        r=registry()
        self.assertEqual(len(IDS),22)
        self.assertGreaterEqual(r.stats()['ready'],59)
        hashes={hashlib.sha256(r.safe_path(r.entry(i)['file']).read_bytes()).hexdigest()
                for p in PACKS.values() for i in p[2]}
        self.assertEqual(len(hashes),22)
        for i in IDS:
            a=r.entry(i);p=r.safe_path(a['file'])
            self.assertEqual(r.inspect(i)['status'],'ready',i)
            h=hashlib.sha256(p.read_bytes()).hexdigest()
            self.assertEqual(h,a['art_sha256'])
            self.assertNotIn(h,hashes,i);hashes.add(h)
            with Image.open(p) as im:
                if a['type']=='background':
                    self.assertAlmostEqual(im.width/im.height,16/9,places=3)
                else:
                    alpha=im.convert('RGBA').getchannel('A')
                    box=alpha.point(lambda x:255 if x>=24 else 0).getbbox()
                    self.assertIsNotNone(box)
                    self.assertGreaterEqual(min(box[0],box[1],im.width-box[2],im.height-box[3]),2)
        self.assertEqual(len(hashes),44)
    def test_both_showcases_cover_all_assets(self):
        for name in ('school-forest-temple-showcase','school-forest-temple-dialogue'):
            s=read_json(ROOT/f'scripts/{name}.json');result=registry().preflight(s)
            self.assertTrue(result['ready_to_render'],result['errors'])
            self.assertTrue(IDS<={x['id'] for x in result['requirements']})
        for scene in read_json(ROOT/'scripts/school-forest-temple-showcase.json')['scenes']:
            self.assertIsNotNone(ImageChops.difference(draw_frame(scene,1.,640,360),draw_frame(scene,2.,640,360)).getbbox())
    def test_expansion_actor_cannot_claim_unmeasured_action(self):
        r=registry()
        for i in IDS:
            entry=r.entry(i)
            if entry['type'] not in ('character','animal'):continue
            self.assertEqual(entry['renderer'],'village_rig' if entry['type']=='character' else 'wild_rig')
            self.assertIn('idle',entry['actions'])
            self.assertNotIn('run',entry['actions'])
            s={'scenes':[{'background':'bg_forest_clearing','duration':4,'actors':[{'asset':i,'action':'run','x':.5,'y':.9,'height':.3}],'speech':[]}]}
            self.assertIn('unsupported_action',{e['code'] for e in r.preflight(s)['errors']})
    def test_art_changed_requires_new_review(self):
        r=registry();entry=copy.deepcopy(r.entry('bg_school_classroom'))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);target=root/entry['file'];target.parent.mkdir(parents=True)
            target.write_bytes(r.safe_path(entry['file']).read_bytes())
            catalog=root/'registry.json'
            write_json(catalog,{'schema_version':1,'style':'original','assets':[entry]})
            self.assertEqual(AssetRegistry(catalog,root).inspect(entry['id'])['status'],'ready')
            Image.new('RGB',(832,468),'green').save(target)
            t=AssetRegistry(catalog,root);self.assertEqual(t.inspect(entry['id'])['status'],'invalid')
            with self.assertRaises(ValueError):t.approve(entry['id'],False)
            self.assertEqual(t.approve(entry['id'],True)['status'],'ready')
            self.assertEqual(AssetRegistry(catalog,root).inspect(entry['id'])['status'],'ready')
    def test_import_refuses_approved_assets(self):
        # Entire sheet must be staged into planned paths, never replace approval.
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'sheet.png';Image.new('RGB',(160,90),'green').save(p)
            with self.assertRaises(FileExistsError):extract_pack('locations',p)
