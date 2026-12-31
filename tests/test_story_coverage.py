"""V0.6.2: every painted place has Hindi words, places without art are
named in a warning, and rain or clouds darken the painted sky."""
import unicodedata
import unittest

import numpy as np
from PIL import Image

from cartoon.catalog.asset_registry import registry
from cartoon.scene import environment
from cartoon.story.script_planner import RAIN, RULES, location, missing_place, plan


class PlaceWordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def status(self, bg):
        return (self.reg.resolve(bg) or {}).get("status")

    def test_every_painted_background_has_hindi_words(self):
        named = {bg for _, bg in RULES["locations"]}
        painted = {bid for bid, e in self.reg.entries.items()
                   if e.get("type") == "background" and e.get("status") == "approved"}
        self.assertEqual(painted - named, set())
        for bg in named | set(RULES["outdoor"]):
            self.assertEqual(self.status(bg), "approved", bg)
        for _, bg in RULES["missing_locations"]:
            self.assertEqual(self.status(bg), "planned", bg)   # painted ones move to "locations"

    def test_new_place_words_and_phrases(self):
        for text, bg in (("वे मंदिर के अंदर गए।", "bg_temple_garbhagriha"),
                         ("वे मंदिर पहुँचे।", "bg_temple_exterior"),
                         ("गाँव के डाकघर में चिट्ठी आई।", "bg_village_post_office_pilot"),
                         ("वह डाक घर पहुँचा।", "bg_village_post_office_pilot"),
                         ("वे पोस्ट ऑफ़िस पहुँचे।", "bg_village_post_office_pilot"),
                         ("सब जगन्नाथ पुरी पहुँचे।", "bg_jagannath_sanctum"),
                         ("हवेली के अंदर अँधेरा था।", "bg_haunted_haveli_hall"),
                         ("भूतिया कुएँ के पास कोई नहीं जाता था।", "bg_abandoned_well_night"),
                         ("गाँव के बाहर एक शापित बरगद था।", "bg_cursed_banyan_tree"),
                         ("वह डरावने जंगल में खो गया।", "bg_dark_forest_fog"),
                         ("शाम को गंगा के किनारे आरती हुई।", "bg_river_ghat_aarti"),
                         ("नारद मुनि स्वर्गलोक पहुँचे।", "bg_heaven_swarg"),
                         ("राजकुमारी महल के बगीचे में टहल रही थी।", "bg_royal_garden"),
                         ("बच्चे मैदान में खेल रहे थे।", "bg_school_playground"),
                         ("मोहन बच्चों के कमरे में पढ़ रहा था।", "bg_bedroom_kids"),
                         ("पापा सोफ़े पर बैठे थे।", "bg_modern_house_living"),
                         ("मम्मी किचन में थीं।", "bg_modern_kitchen"),
                         ("सेठ जी का बंगला बड़ा था।", "bg_modern_house_exterior"),
                         ("बूढ़ी अम्मा अपनी झोपड़ी में रहती थी।", "bg_hut_interior"),
                         ("किसान खलिहान में अनाज भर रहा था।", "bg_farm_harvest_barn"),
                         ("रास्ते में उसे एक साँप दिखा।", "bg_village_path"),
                         ("वे गाँव के रास्ते पर चल पड़े।", "bg_village_path"),
                         ("रास्ता लंबा था।", None)):                 # the way, not a place
            with self.subTest(text=text):
                self.assertEqual(location(text), bg)
                self.assertEqual(location(unicodedata.normalize("NFD", text)), bg)

    def test_heading_with_a_phrase(self):
        story, warnings = plan("[मंदिर के अंदर]\nपुजारी: आइए।", self.reg)
        self.assertEqual(story["scenes"][0]["background"], "bg_temple_garbhagriha")
        self.assertEqual(warnings, [])

    def test_post_office_and_postman_from_hindi_txt(self):
        story, warnings = plan("[डाकघर]\nडाकिया: चिट्ठी आ गई।", self.reg)
        self.assertEqual(story["scenes"][0]["background"], "bg_village_post_office_pilot")
        self.assertEqual(story["cast"]["डाकिया"]["asset"], "char_postman_hari")
        self.assertEqual(warnings, [])

    def test_place_without_art_is_named(self):
        story, warnings = plan("[रेलवे स्टेशन]\nपापा: गाड़ी आ गई।", self.reg)
        self.assertEqual(story["scenes"][0]["background"], "bg_village_day")
        self.assertIn("No background yet for 'रेलवे स्टेशन' (bg_railway_station is planned), using village day", warnings)
        story, warnings = plan("[गाँव]\nफिर वे पुलिस स्टेशन पहुँचे।\nपापा: शिकायत लिखिए।", self.reg)
        self.assertEqual(story["scenes"][0]["background"], "bg_village_day")
        self.assertIn("No background yet for 'पुलिस स्टेशन' (bg_police_station is planned), keeping the scene's place",
                      warnings)
        self.assertEqual(missing_place("वे पहाड़ पर चढ़े।"), ("पहाड़", "bg_mountain_peak"))
        self.assertIsNone(missing_place("वे मंदिर पहुँचे।"))
        # A painted place in the same sentence wins and needs no warning.
        self.assertEqual(location("वे स्टेशन से गाँव लौटे।"), "bg_village_day")
        _, warnings = plan("[गाँव]\nवे स्टेशन से गाँव लौटे।\nपापा: चलो।", self.reg)
        self.assertEqual(warnings, [])


class SkyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def planned(self, text):
        story, _ = plan(text, self.reg)
        self.assertTrue(self.reg.preflight(story)["ready_to_render"])
        return story["scenes"][0]

    def test_rain_and_clouds_from_the_story(self):
        scene = self.planned("[खेत]\nअचानक बारिश शुरू हो गई।\nकिसान: घर चलो!")
        self.assertEqual(scene["environment"], RAIN)
        self.assertNotIn("atmosphere", scene)
        scene = self.planned("[खेत]\nआसमान में काले बादल छा गए।\nकिसान: बारिश आएगी।")
        self.assertEqual(scene["environment"], {"overcast": .7})
        scene = self.planned("[खेत]\nखेत पर कोहरा छा गया।\nकिसान: कुछ नहीं दिखता।")
        self.assertEqual(scene["atmosphere"], {"weather": "fog"})
        self.assertNotIn("environment", scene)
        scene = self.planned("[रसोई]\nबाहर बादल छा गए।\nमाँ: कपड़े उठा लो।")
        self.assertNotIn("environment", scene)                       # indoors

    def test_sky_mask_takes_sky_not_trees(self):
        img = np.zeros((100, 4, 3), np.float32)
        img[:, 0] = (120, 170, 230)      # blue sky
        img[:, 1] = (236, 238, 240)      # white cloud
        img[:, 2] = (60, 140, 50)        # leaves
        img[:, 3] = (190, 110, 70)       # roof tiles
        m = environment.sky_mask(img)
        self.assertGreater(m[10, 0], .95)
        self.assertGreater(m[10, 1], .9)
        self.assertEqual(m[10, 2], 0)
        self.assertEqual(m[10, 3], 0)
        self.assertEqual(m[80, 0], 0)                                 # lower part: water, not sky

    def test_overcast_darkens_the_painted_sky_only(self):
        bg = Image.open(self.reg.safe_path(self.reg.entry("bg_temple_exterior")["file"])).convert("RGBA")
        bg = bg.resize((320, 180))
        dark = environment.overcast(bg, .8)
        a, b = np.asarray(bg, np.float32), np.asarray(dark, np.float32)
        m = environment.sky_mask(a[..., :3])
        sky = m > .95
        self.assertGreater(sky.sum(), 500)
        self.assertLess(b[sky][:, :3].mean(), .8 * a[sky][:, :3].mean())
        spread = lambda x: (x[..., :3].max(-1) - x[..., :3].min(-1))[sky].mean()
        self.assertLess(spread(b), .6 * spread(a))                   # greyer
        rest = (m == 0)
        rest[60:] = False                                             # leaves, roofs and stone in the upper part
        self.assertLess(np.abs(b - a)[rest].mean(), 4)
        self.assertTrue(np.array_equal(a[130:], b[130:]))            # ground untouched
        self.assertIs(environment.overcast(bg, 0), bg)

    def test_overcast_is_checked(self):
        environment.validate({"overcast": .8, "rain": .6}, {})
        with self.assertRaises(ValueError):
            environment.validate({"overcast": 1.5}, {})


if __name__ == "__main__":
    unittest.main()
