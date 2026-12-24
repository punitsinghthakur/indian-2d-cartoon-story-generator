import copy
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageOps

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import add_character as tool
from cartoon.catalog import character_packs as packs
from cartoon.views import character_views as cv
from character_onboarding import rank_templates, _offset, _eye_white_offset, eye_white_mask
from cartoon.catalog.asset_registry import DEFAULT_MANIFEST, AssetRegistry
from cartoon.voice.voice_settings import voice_plan


class OnboardingTests(unittest.TestCase):
    def test_rank_all_five_measured_families(self):
        pool={n:t['profile'] for n,t in tool.templates().items()}
        for n in tool.CUFFS:
            images={v:Image.open(packs.ROOT/pool[n][v][0]).copy() for v in packs.VIEWS}
            self.assertEqual(rank_templates(images,pool)[0]['template'],n)

    def test_local_face_match_tracks_real_displacement_and_rejects_blank(self):
        rng=np.random.default_rng(42)
        a=np.zeros((100,100),dtype=np.float32);a[40:60,40:60]=rng.random((20,20))
        b=np.roll(a,(4,-3),axis=(0,1))
        self.assertEqual(_offset(a,b,(50,50),(8,8),7)[:2],(-3,4))
        self.assertEqual(_offset(a,np.zeros_like(a),(50,50),(8,8),7)[:2],(0,0))

    def test_small_resampled_eye_refinement(self):
        image=cv.source('char_father_village','front')
        image=image.resize((round(image.width*1.35),round(image.height*1.35))).resize(image.size,Image.Resampling.LANCZOS)
        from cartoon.views.view_eyes import EYES
        e=EYES['char_father_village']['front'][1][0]
        dx,dy=_eye_white_offset(image,e,0,0)
        a=np.asarray(image);Y,X=np.mgrid[:a.shape[0],:a.shape[1]]+.5
        m=((X-e[0]-dx)/e[2])**2+((Y-e[1]-dy)/e[3])**2<=1
        self.assertGreaterEqual((eye_white_mask(a)&m).sum()/m.sum(),.14)
        self.assertLessEqual(max(abs(dx),abs(dy)),2)

    def test_onboard_folder_check_approve_reuse_and_voice(self):
        name='char_test_autopack'
        original=cv.ASSETS
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp);art=d/'art';art.mkdir();manifest=d/'registry.json'
            shutil.copyfile(DEFAULT_MANIFEST,manifest)
            for v in packs.VIEWS:
                im=Image.open(packs.ROOT/cv.PROFILES['char_teacher_female'][v][0])
                # Use project artwork only as an input fixture with altered scale and facing.
                im=im.resize((round(im.width*1.4),round(im.height*1.4)),Image.Resampling.LANCZOS)
                if v=='side':im=ImageOps.mirror(im)
                im.save(art/f'{v}.png')
            before={v:(art/f'{v}.png').read_bytes() for v in packs.VIEWS}
            try:
                cv.ASSETS=d
                self.assertEqual(tool.onboard(name,art,gender='female',facing='left',voice_style='boodhi'),[])
                dest=tool.folder(name);pack=packs.read(dest/'pack.json')
                self.assertEqual(pack['template'],'char_teacher_female')
                self.assertEqual(pack['status'],'draft')
                self.assertNotIn(name,cv.PROFILES)
                self.assertTrue((dest/'review-poses.png').is_file())
                self.assertEqual(json.loads((dest/'onboarding-report.json').read_text())['technical_checks'],'passed')
                self.assertEqual(before,{v:(art/f'{v}.png').read_bytes() for v in packs.VIEWS})
                with self.assertRaises(ValueError):tool.approve(name,False,manifest)
                with self.assertRaises(ValueError):tool.adjust(name,{'id':'char_other'})
                with self.assertRaises(ValueError):tool.adjust(name,{'rig':{'arm':[[0,0],[0,0],[0,0]]}})
                # Changing draft metadata invalidates the previous review hash.
                changed=copy.deepcopy(pack);changed['description']='Changed after QA'
                (dest/'pack.json').write_text(json.dumps(changed))
                with self.assertRaisesRegex(ValueError,'Run check'):tool.approve(name,True,manifest)
                # Restore original serialization and run approval against current reviewed pack.
                from cartoon.catalog.asset_registry import write_json
                write_json(dest/'pack.json',pack)
                entry=tool.approve(name,True,manifest)
                self.assertEqual(entry['voice_style'],'boodhi')
                self.assertTrue((dest/'actor-example.json').is_file())
                self.assertIn(name,tool.templates())
                reg=AssetRegistry(manifest,d)
                story={'scenes':[{'actors':[{'asset':name,'id':'patra'}],'speech':[{'speaker':'patra','text':'नमस्ते'}]}]}
                with patch('cartoon.catalog.asset_registry.registry',return_value=reg):
                    self.assertEqual(voice_plan(story)[0][0]['style'],'boodhi')
                    story['scenes'][0]['actors'][0]['voice_style']='samanya'
                    self.assertEqual(voice_plan(story)[0][0]['style'],'samanya')
                with self.assertRaises(ValueError):tool.draft(name,art,overwrite=True)
                with self.assertRaises(ValueError):tool.adjust(name,{'description':'overwrite'})
                self.assertGreater(cv.sprite(name,'side',300,'left',6,16,(5,2),(0,0),(0,False))[0].width,50)
            finally:
                cv.ASSETS=original
                from cartoon.rigs import village_turnaround_rigs as vt; from cartoon.views import view_faces as vf; from cartoon.views import view_eyes as ve
                for table in (cv.PROFILES,vt.RIGS,vf.FRONT,vf.SIDE,vf.CHIN_BACK,ve.EYES,packs.INSTALLED):table.pop(name,None)
                for f in (cv.source,cv.pose_source,cv.sprite,cv.side_layers,vt.layers,vf.clean_face,vf.face_patch,vf.chin_join,ve._parts,ve.eye_patch):f.cache_clear()

    def test_invalid_art_does_not_leave_partial_pack(self):
        with tempfile.TemporaryDirectory() as temp:
            d=Path(temp);old=cv.ASSETS;art=d/'art';art.mkdir()
            for v in packs.VIEWS:Image.new('RGB',(100,500)).save(art/f'{v}.png')
            try:
                cv.ASSETS=d
                with self.assertRaises(ValueError):tool.draft('char_invalid_pack',art)
                self.assertFalse(tool.folder('char_invalid_pack').exists())
            finally:cv.ASSETS=old

if __name__=='__main__':unittest.main()
