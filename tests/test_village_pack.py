"""V0.4.1 installed-art regression: all 22 files must be actually usable."""
import copy
import hashlib
import unittest
from PIL import Image,ImageChops
from cartoon.catalog.asset_registry import ROOT,registry,read_json
from cartoon.scene.render import draw_frame,idle_cutout_height
from tools.import_asset_sheet import PACKS,extract_cutout

class VillagePackTests(unittest.TestCase):
    def test_pack_ready_unique_and_complete(self):
        r=registry();ids=[i for p in PACKS.values() for i in p[2]]
        self.assertEqual(len(ids),22);self.assertEqual(len(set(ids)),22)
        hashes=set()
        for i in ids:
            self.assertEqual(r.inspect(i)['status'],'ready',i)
            a=r.entry(i);p=r.safe_path(a['file']);hashes.add(hashlib.sha256(p.read_bytes()).hexdigest())
            with Image.open(p) as im:
                if a['type']=='background':self.assertAlmostEqual(im.width/im.height,16/9,places=2)
                else:
                    alpha=im.convert('RGBA').getchannel('A');box=alpha.point(lambda x:255 if x>=24 else 0).getbbox()
                    self.assertIsNotNone(box,i);self.assertGreaterEqual(min(box[0],box[1],im.width-box[2],im.height-box[3]),2,i)
        self.assertEqual(len(hashes),22);self.assertGreaterEqual(r.stats()['ready'],37)
    def test_all_new_art_in_showcase_and_render(self):
        r=registry();s=read_json(ROOT/'scripts/village-asset-showcase.json');report=r.preflight(s)
        self.assertTrue(report['ready_to_render']);ids={x['id'] for x in report['requirements']}
        self.assertTrue({i for p in PACKS.values() for i in p[2]}<=ids)
        for a in s['scenes']:
            f=draw_frame(a,1.0,640,360);g=draw_frame(a,2.0,640,360)
            self.assertIsNotNone(ImageChops.difference(f,g).getbbox())
    def test_village_preview_and_legacy_voices_remain_ready(self):
        r=registry();s=read_json(ROOT/'examples/gaon-ki-neki-village-pack.json');old=read_json(ROOT/'scripts/gaon-ki-neki.json')
        self.assertTrue(r.preflight(s)['ready_to_render'])
        self.assertEqual([a['speech'] for a in s['scenes']],[a['speech'] for a in old['scenes']])
    def test_idle_motion_keeps_small_bounded_deterministic_scale(self):
        for kind in ['character','animal']:
            values=[idle_cutout_height(480,n/24,'example',kind) for n in range(100)]
            self.assertGreater(max(values),min(values));self.assertLessEqual(max(abs(h-480) for h in values),6)
            self.assertEqual(values,[idle_cutout_height(480,n/24,'example',kind) for n in range(100)])
    def test_new_cutouts_do_not_claim_unimplemented_actions(self):
        s=read_json(ROOT/'scripts/village-asset-showcase.json');s=copy.deepcopy(s)
        s['scenes'][0]['actors'][-1]['action']='run'
        errors=registry().preflight(s)['errors'];self.assertIn('unsupported_action',{e['code'] for e in errors})
    def test_extract_rejects_clipped_or_opaque_source(self):
        with self.assertRaises(ValueError):extract_cutout(Image.new('RGB',(100,100),'red'))
        im=Image.new('RGBA',(100,100));im.paste((255,0,0,255),(0,10,60,80))
        with self.assertRaises(ValueError):extract_cutout(im)

if __name__=='__main__':unittest.main()
