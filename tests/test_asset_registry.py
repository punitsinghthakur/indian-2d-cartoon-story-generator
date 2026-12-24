import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image,ImageDraw,ImageChops
from cartoon.scene import render
from cartoon.voice import voice_settings
from cartoon.catalog.asset_registry import AssetRegistry,AssetPreflightError,registry,read_json,ROOT
from cartoon.scene.atmosphere import scene_atmosphere

def story(bg="village",**kw):
    return {"scenes":[{"background":bg,"duration":3,"actors":[],**kw}]}

def actor(asset,action="idle",**kw):
    return {"asset":asset,"action":action,"x":.5,"y":.9,"height":.5,**kw}

class RegistryTests(unittest.TestCase):
    def test_master_import_and_source_count(self):
        r=registry();self.assertGreaterEqual(len(r.entries),396)
        self.assertEqual(sum(a["source"]=="gemini" for a in r.entries.values()),360)
        self.assertGreaterEqual(sum(a["source"]=="extension" for a in r.entries.values()),36)
        self.assertGreaterEqual(r.stats()["ready"],15)
        self.assertEqual(r.stats()["not_ready"],len(r.entries)-r.stats()["ready"])
    def test_alias_resolves_to_same_file(self):
        r=registry()
        for alias,canonical in (("village","bg_village_day"),("path","bg_village_path"),("farmer","char_farmer_male"),("woman","char_mother_village"),("pigeon","bird_pigeon")):
            self.assertEqual(r.entry(alias),r.entry(canonical))
            self.assertEqual(r.inspect(alias)["status"],"ready")
    def test_planned_assets_block_not_placeholder(self):
        # Use a fresh fixture so adding the real palace pack later will not
        # break the regression suite merely because its assets become ready.
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);current=registry();s=read_json(ROOT/"examples/asset-planning-demo.json")
            ids=("bg_royal_court","char_king","char_minister","prop_treasure_chest","vfx_magic_sparkles")
            entries=[]
            for i in ids:
                a=copy.deepcopy(current.entry(i));a["status"]="planned"
                if a["type"] in ("character","animal"):
                    a["renderer"]="static";a["actions"]=["idle"];a["expressions"]=["neutral"]
                entries.append(a)
            path=p/"catalog.json";path.write_text(json.dumps({"schema_version":1,"style":"2D","assets":entries}),encoding="utf-8")
            r=AssetRegistry(path,p);report=r.preflight(s)
            self.assertFalse(report["ready_to_render"])
            self.assertIn("bg_royal_court",{e["asset"] for e in report["errors"]})
            self.assertIn("unsupported_action",{e["code"] for e in report["errors"]})
            prompts=r.missing_prompts(report)
            self.assertEqual({x["id"] for x in prompts},set(ids))
            self.assertTrue(all(x["requires_manual_approval"] for x in prompts))
    def test_unknown_and_wrong_type(self):
        r=registry()
        s=story("does_not_exist",actors=[actor("bg_village_day")])
        report=r.preflight(s);self.assertFalse(report["ready_to_render"])
        self.assertEqual({x["code"] for x in report["errors"]},{"unknown_asset","wrong_type","unsupported_action","unsupported_expression"})
    def test_unregistered_story_request_exports_creation_prompt(self):
        r=registry()
        report=r.preflight(story("bg_future_unique_place"))
        prompts=r.missing_prompts(report)
        self.assertEqual(prompts[0]["id"],"bg_future_unique_place")
        self.assertTrue(prompts[0]["registration_required"])
        self.assertEqual(prompts[0]["expected_file"],"backgrounds/custom/bg_future_unique_place.jpg")
    def test_ready_old_and_new_canonical_examples(self):
        r=registry()
        for p in ("scripts/gaon-ki-neki.json","examples/gaon-ki-neki-atmosphere.json"):
            self.assertTrue(r.preflight(read_json(ROOT/p))["ready_to_render"])
    def test_reused_actor_identity_and_gender(self):
        s=story("bg_village_day",actors=[actor("char_mother_village",id="seema",action="talk")],
                speech=[{"speaker":"seema","start":.1,"end":1.5,"text":"नमस्ते"}])
        self.assertTrue(registry().preflight(s)["ready_to_render"])
        v=voice_settings.voice_plan(s)[0][0]
        self.assertEqual((v["character"],v["gender"]),("seema","female"))
    def test_canonical_render_unchanged_for_day(self):
        a=story("village",actors=[actor("farmer",id="mohan")])["scenes"][0]
        b=copy.deepcopy(a);b["background"]="bg_village_day";b["actors"][0]["asset"]="char_farmer_male"
        im1=render.draw_frame(a,.8,320,180);im2=render.draw_frame(b,.8,320,180)
        self.assertIsNone(ImageChops.difference(im1,im2).getbbox())
    def test_atmosphere_deterministic_and_implicit_vfx_preflight(self):
        s=story("village",atmosphere={"timeOfDay":"night","weather":"rain","theme":"horror"})
        report=registry().preflight(s);self.assertTrue(report["ready_to_render"])
        self.assertEqual({x["id"] for x in report["requirements"]},{"bg_village_day","vfx_rain","vfx_vignette_dark"})
        base=Image.new("RGBA",(160,90),(180,160,120,255))
        out=scene_atmosphere(base,s["scenes"][0],.5,registry())
        self.assertIsNotNone(ImageChops.difference(base.convert("RGB"),out.convert("RGB")).getbbox())
        again=scene_atmosphere(base,s["scenes"][0],.5,registry())
        self.assertEqual(out.tobytes(),again.tobytes())
    def test_unknown_weather_and_sfx_are_blocked(self):
        r=registry();s=story(atmosphere={"weather":"winter"},sfx=["sfx_birds_chirping"])
        self.assertFalse(r.preflight(s)["ready_to_render"])
        self.assertIn("invalid_atmosphere",{x["code"] for x in r.preflight(s)["errors"]})
    def test_procedural_fx_ready_no_raster_placeholder(self):
        r=registry()
        for i in ("vfx_rain","vfx_snow","vfx_heavy_fog_scroll","vfx_lightning_flash","vfx_vignette_dark"):
            self.assertEqual(r.inspect(i)["status"],"ready")
            self.assertIsNone(r.entry(i)["file"])
    def test_failed_preflight_never_calls_tts(self):
        with tempfile.TemporaryDirectory() as d,patch("cartoon.scene.render.audio_for") as synth:
            p=Path(d);s=story("bg_intentionally_missing_for_test");(p/"story.json").write_text(json.dumps(s),encoding="utf-8")
            with self.assertRaises(AssetPreflightError):render.render(p/"story.json",p/"video.mp4")
            synth.assert_not_called();self.assertFalse((p/"video.mp4").exists())
            self.assertTrue((p/"asset-preflight.json").exists())
            self.assertEqual(read_json(p/"missing_assets_prompts.json")[0]["id"],"bg_intentionally_missing_for_test")

class DynamicPackTests(unittest.TestCase):
    def build(self,root,entries):
        path=root/"catalog.json";path.write_text(json.dumps({"schema_version":1,"project_version":"test","style":"2D","assets":entries}))
        return AssetRegistry(path,root)
    def test_dynamic_background_and_static_asset_without_whitelist(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);Image.new("RGB",(96,64),(90,150,220)).save(p/"new.jpg")
            im=Image.new("RGBA",(50,80));ImageDraw.Draw(im).rectangle((10,10,39,75),fill="red");im.save(p/"new.png")
            entries=[
                {"id":"bg_new","type":"background","group":"test","status":"approved","renderer":"background","file":"new.jpg"},
                {"id":"char_new","type":"character","group":"test","status":"approved","renderer":"static","file":"new.png","actions":["idle"],"expressions":["neutral"]},
                {"id":"prop_new","type":"prop","group":"test","status":"approved","renderer":"static","file":"new.png"}]
            r=self.build(p,entries);s=story("bg_new",actors=[actor("char_new")],
                                           props=[{"asset":"prop_new","x":.2,"y":.9,"height":.3,"layer":"front"}])
            self.assertTrue(r.preflight(s)["ready_to_render"])
            with patch("cartoon.scene.render.registry",return_value=r):
                frame=render.draw_frame(s["scenes"][0],1,160,90)
            self.assertIn((255,0,0),frame.getdata())
            s["scenes"][0]["actors"][0]["action"]="walk"
            self.assertFalse(r.preflight(s)["ready_to_render"])
    def test_present_unapproved_corrupt_and_nontransparent(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);(p/"bad.jpg").write_text("not an image")
            Image.new("RGB",(64,64)).save(p/"opaque.png")
            base={"id":"bg_bad","type":"background","group":"test","status":"planned","renderer":"background","file":"bad.jpg"}
            self.assertEqual(self.build(p,[base]).inspect("bg_bad")["status"],"present_unapproved")
            base["status"]="approved"
            self.assertEqual(self.build(p,[base]).inspect("bg_bad")["status"],"invalid")
            a={"id":"char_opaque","type":"character","group":"test","status":"approved","renderer":"static","file":"opaque.png","actions":["idle"],"expressions":["neutral"]}
            self.assertEqual(self.build(p,[a]).inspect("char_opaque")["status"],"invalid")
    def test_manual_approval_requires_review_and_valid_file(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a={"id":"bg_new","type":"background","group":"test","status":"planned","renderer":"background","file":"new.jpg"}
            r=self.build(p,[a])
            with self.assertRaises(ValueError):r.approve("bg_new",False)
            with self.assertRaises(ValueError):r.approve("bg_new",True)
            Image.new("RGB",(64,64)).save(p/"new.jpg")
            self.assertEqual(r.approve("bg_new",True)["status"],"ready")
            self.assertEqual(AssetRegistry(p/"catalog.json",p).inspect("bg_new")["status"],"ready")
    def test_reject_path_traversal_and_duplicate_alias(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a={"id":"bg_bad","type":"background","group":"test","status":"planned","renderer":"background","file":"../bad.jpg"}
            with self.assertRaises(ValueError):self.build(p,[a])
            a["file"]="bad.jpg";a["aliases"]=["same"];b={**a,"id":"bg_other"}
            with self.assertRaises(ValueError):self.build(p,[a,b])
    def test_reject_unimplemented_static_animation_claim(self):
        with tempfile.TemporaryDirectory() as d:
            a={"id":"char_fake","type":"character","group":"test","status":"approved","renderer":"static","file":"asset.png","actions":["idle","walk"],"expressions":["neutral"]}
            with self.assertRaises(ValueError):self.build(Path(d),[a])
if __name__=="__main__":unittest.main()
