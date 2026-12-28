"""V0.5.9: gaps closed before V0.6.0 (faces of every human, planned actions,
props and seats, emotion words, fear and surprise delivery, ducking, framing)."""
import json
import shutil
import tempfile
import unicodedata
import unittest
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageChops

from cartoon.catalog.asset_registry import registry
from cartoon.rigs import face_emotions
from cartoon.rigs.rigging import LEGACY_EYES, face, layer
from cartoon.rigs.village_rig import ALL_PROFILES, village_sprite
from cartoon.scene import camera
from cartoon.story.cast import expand, infer
from cartoon.story.choreography import attention_gaze, posture_at
from cartoon.story.pacing import RATE
from cartoon.story.script_planner import plan
from cartoon.voice import delivery


def rgb_box(a, b):
    """Changed area of two images, colour included (getbbox of an RGBA
    difference would look at the alpha channel only)."""
    return ImageChops.difference(a.convert("RGB"), b.convert("RGB")).getbbox()


def semitones(x, ref):
    """Autocorrelation pitch track in semitones above ref (NaN if unvoiced)."""
    n, hop = round(.04*RATE), round(.01*RATE)
    lo, hi = RATE//400, RATE//75
    out = []
    for i in range(0, len(x)-n, hop):
        f = x[i:i+n]*np.hanning(n)
        ac = np.correlate(f, f, "full")[n-1:]
        ac /= ac[0]+1e-9
        k = lo+int(np.argmax(ac[lo:hi]))
        out.append(12*np.log2(RATE/k/ref) if ac[k] > .45 else np.nan)
    return np.array(out)


class PlannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def planned(self, text):
        story, warnings = plan(text, self.reg)
        report = self.reg.preflight(story)
        self.assertTrue(report["ready_to_render"], report["errors"])
        return story, warnings

    def actor(self, scene, role):
        return next(a for a in scene["actors"] if a["role"] == role)

    def test_cooking_serving_and_eating_with_props(self):
        story, _ = self.planned("गोलू नाम का एक लड़का था।\n[रसोई]\nदादी खाना बना रही थी।\n"
                                "दादी ने खाना परोसा और गोलू खाना खाने लगा।\nगोलू: वाह दादी!")
        scene = story["scenes"][-1]
        dadi, golu = self.actor(scene, "दादी"), self.actor(scene, "गोलू")
        self.assertEqual([b["action"] for b in dadi["beats"] if b["action"] != "idle"], ["cook", "serve"])
        self.assertEqual([b["action"] for b in golu["beats"] if b["action"] != "idle"], ["eat"])
        # The ladle until the serving line; the served thali appears then.
        self.assertEqual(dadi["held_props"], [{"asset": "prop_ladle", "hand": "lead", "until": {"line": 2}}])
        self.assertEqual(golu["held_props"], [{"asset": "prop_food_thali", "hand": "other", "from": {"line": 2}}])
        # eat is drawn in the side view only: both standardized actors turn to it.
        self.assertEqual({dadi["character_view"], golu["character_view"]}, {"side"})
        self.assertEqual(scene["speech"][-1]["emotion"], "happy")

    def test_prop_actions_get_their_prop_in_the_lead_hand(self):
        for text, action, prop in (("गाँव में बेटा ने पानी पिया।", "drink", "prop_steel_glass"),
                                   ("गाँव में दादी ने फ़ोन उठाया।", "phone", "prop_mobile_phone"),
                                   ("[रसोई]\nदादी चूल्हे पर सब्ज़ी बना रही थी।", "cook", "prop_ladle")):
            with self.subTest(action=action):
                story, warnings = self.planned(text)
                actor = story["scenes"][0]["actors"][0]
                self.assertEqual(actor["beats"][0]["action"], action, warnings)
                self.assertEqual(actor["held_props"], [{"asset": prop, "hand": "lead"}])

    def test_glass_is_put_down_before_sleeping(self):
        story, warnings = self.planned("[आँगन]\nबेटा ने पानी पिया।\nफिर बेटा चारपाई पर सो गया।")
        beta = story["scenes"][0]["actors"][0]
        self.assertEqual(beta["held_props"], [{"asset": "prop_steel_glass", "hand": "lead", "until": {"line": 2}}])
        self.assertEqual([b.get("action") for b in beta["beats"]][:1], ["drink"])
        self.assertNotIn("free hand", str(warnings))

    def test_seated_from_the_start_and_falls_asleep_later(self):
        story, _ = self.planned("[आँगन]\nदादी चारपाई पर बैठी थी।\nबेटा: दादी, कहानी सुनाओ।\n"
                                "फिर बेटा चारपाई पर सो गया।")
        scene = expand(story, self.reg)["scenes"][0]
        dadi, beta = scene["actors"]
        props = {p["id"]: p for p in scene["props"]}
        self.assertEqual(dadi["posture"], "sit")
        self.assertEqual(props[dadi["seat"]]["asset"], "prop_charpai")
        self.assertEqual(beta["beats"][0]["posture"], "sleep")
        self.assertEqual(props[beta["beats"][0]["seat"]]["layer"], "behind")
        self.assertEqual(posture_at(beta, scene["duration"]-.01, scene)[0], "sleep")
        self.assertEqual(posture_at(beta, .1, scene)[0], "stand")

    def test_chair_in_a_classroom_opens_toward_the_sitter(self):
        story, _ = self.planned("[कक्षा]\nबेटा कुर्सी पर बैठ गया।")
        actor, chair = story["scenes"][0]["actors"][0], story["scenes"][0]["props"][0]
        self.assertEqual(chair["asset"], "prop_chair")
        self.assertEqual(chair["facing"], "left" if actor["facing"] == "right" else "right")

    def test_subject_object_and_overlapping_cues(self):
        story, _ = plan("गाँव में दादी ने बेटा को रोटी दी।\nबेटा ने जवाब दिया।", self.reg)
        dadi, beta = story["scenes"][0]["actors"]
        self.assertEqual(dadi["beats"][0]["action"], "give")
        self.assertNotIn("beats", beta)   # "जवाब दिया" answers, it hands over nothing
        story, _ = plan("गाँव में दादी रसोई के पास गई और खाना बनाने लगी।", self.reg)
        self.assertEqual([b.get("action") for b in story["scenes"][0]["actors"][0]["beats"]][-2:], ["cook", "idle"])

    def test_nukta_spellings_match(self):
        for text in ("गाँव में बेटा दौड़कर आया।", unicodedata.normalize("NFD", "गाँव में बेटा दौड़कर आया।")):
            story, _ = plan(text, self.reg)
            self.assertEqual(story["scenes"][0]["actors"][0]["beats"][0]["action"], "run")

    def test_village_character_cannot_sit_without_a_seat_rig(self):
        # माँ is a standard look since V0.6.1b; the village mother has no seat rig.
        story, warnings = plan("गाँव में माँ बैठ गई।", self.reg, {"माँ": "char_mother_village"})
        self.assertNotIn("beats", story["scenes"][0]["actors"][0])
        self.assertIn("sitting needs a standardized character", str(warnings))

    def test_emotion_words(self):
        for text, mood in (("वह घबरा गया।", "scared"), ("मोहन रोने लगा।", "sad"),
                           ("दादी मुस्कुराई।", "happy"), ("ये क्या हो गया?!", "surprised"),
                           ("नाराज़ मत हो।", "neutral"), ("घबराओ मत, मैं हूँ ना।", "neutral"),
                           ("खुशबू आ रही है।", "neutral"), ("हंस तालाब में तैर रहा है।", "neutral")):
            with self.subTest(text=text):
                self.assertEqual(infer(text, "neutral"), mood)


class TimedPropTests(unittest.TestCase):
    """V0.5.9: held_props with from/until line cues."""
    @classmethod
    def setUpClass(cls):
        cls.reg = registry()

    def story(self, held, beats, asset="char_std_kid_boy"):
        actor = {"id": "a", "asset": asset, "x": .5, "y": .95, "height": .6, "character_view": "side",
                 "held_props": held, "beats": beats}
        speech = [{"character": "narrator", "text": "एक"}, {"character": "narrator", "text": "दो"},
                  {"character": "narrator", "text": "तीन"}]
        return {"title": "t", "scenes": [{"background": "bg_village_kitchen", "duration": 6,
                                          "actors": [actor], "speech": speech}]}

    def errors(self, held, beats, asset="char_std_kid_boy"):
        report = self.reg.preflight(self.story(held, beats, asset))
        return [e["message"] for e in report["errors"]]

    def test_windows_are_checked_where_they_hold(self):
        thali = {"asset": "prop_food_thali", "hand": "other", "from": {"line": 2}}
        cook = [{"at": {"line": 1}, "action": "cook"}, {"at": {"line": 2}, "action": "eat"}]
        self.assertEqual(self.errors([thali], cook), [])
        # Held from the start, the thali would block the cooking hand.
        self.assertTrue(self.errors([{k: v for k, v in thali.items() if k != "from"}], cook))
        glass = {"asset": "prop_steel_glass", "hand": "lead", "until": {"line": 2}}
        self.assertTrue(any("drink" in m for m in self.errors([glass], [{"at": {"line": 3}, "action": "drink"}])))

    def test_bad_windows_are_explained(self):
        for item, words in (({"from": {"line": 3}, "until": {"line": 2}}, "after from"),
                            ({"from": {"line": 9}}, "line cue"), ({"until": .5}, "line cue")):
            with self.subTest(item=item):
                held = [{"asset": "prop_steel_glass", "hand": "lead", **item}]
                self.assertTrue(any(words in m for m in self.errors(held, [])), self.errors(held, []))
        held = [{"asset": "prop_steel_glass", "hand": "lead", "from": {"line": 2}}]
        self.assertTrue(any("line cue" in m for m in self.errors(held, [{"at": .5, "action": "idle"}])))

    def test_held_only_inside_the_window(self):
        from cartoon.story.choreography import held_props
        scene = {"duration": 4, "_speech_activity": [{"start": 0, "end": 1}, {"start": 2, "end": 3}]}
        actor = {"held_props": [{"asset": "prop_food_thali", "hand": "other", "from": {"line": 2}},
                                {"asset": "prop_ladle", "hand": "lead", "until": {"line": 1, "edge": "end"}}]}
        thali, ladle = self.reg.entry("prop_food_thali")["id"], self.reg.entry("prop_ladle")["id"]
        self.assertEqual(held_props(actor, scene, .5), ((ladle, "lead"),))
        self.assertEqual(held_props(actor, scene, 1.5), ())
        self.assertEqual(held_props(actor, scene, 2.5), ((thali, "other"),))
        self.assertEqual(held_props(actor), ((thali, "other"), (ladle, "lead")))


class FaceTests(unittest.TestCase):
    def test_every_village_and_legacy_human_lists_the_emotions(self):
        reg = registry()
        humans = [e for e in reg.entries.values()
                  if e.get("type") == "character" and e.get("renderer") in ("village_rig", "legacy_actor")]
        self.assertGreaterEqual(len(humans), 21)
        for entry in humans:
            self.assertTrue(face_emotions.FULL <= set(entry["expressions"]), entry["id"])
        self.assertEqual(reg.entry("char_bhoot_ghost_male")["expressions"], ["neutral"])

    def test_neutral_is_the_untouched_painting(self):
        img = Image.new("RGBA", (40, 40), (200, 150, 120, 255))
        self.assertIs(face_emotions.emote(img, ((10, 20), (30, 20)), "neutral"), img)

    def test_village_emotions_change_only_the_face(self):
        name = "char_shopkeeper"
        base = village_sprite(name, 400, "right", "idle", 0, 0, 0, 0, "neutral")[0]
        top = base.getchannel("A").getbbox()[1]
        for emotion in ("angry", "sad", "scared", "surprised", ("neutral", 3)):
            posed = village_sprite(name, 400, "right", "idle", 0, 0, 0, 0, emotion)[0]
            box = rgb_box(base, posed)
            self.assertIsNotNone(box, emotion)
            self.assertLess(box[3]-top, .3*(base.height-top), emotion)   # the head, not the body

    def test_legacy_brows_and_gaze_stay_around_the_eyes(self):
        for name, eyes in LEGACY_EYES.items():
            head = layer(name, "head")
            neutral = face(head, name, 0, 0, "neutral")
            for emotion in ("angry", "sad", ("neutral", 4)):
                box = rgb_box(neutral, face(head, name, 0, 0, emotion))
                self.assertIsNotNone(box, (name, emotion))
                xs, ys = [e[0] for e in eyes], [e[1] for e in eyes]
                self.assertTrue(min(xs)-30 <= box[0] and box[2] <= max(xs)+30, (name, emotion, box))
                self.assertTrue(min(ys)-35 <= box[1] and box[3] <= max(ys)+20, (name, emotion, box))

    def test_turnaround_brows_follow_the_emotion(self):
        from cartoon.views.view_eyes import eye_patch
        plain = eye_patch("char_kid_boy", "front", 0, 0, False)[1]
        for emotion in ("angry", "sad", "surprised"):
            patch = eye_patch("char_kid_boy", "front", 0, 0, False, emotion)[1]
            self.assertIsNotNone(rgb_box(plain, patch), emotion)

    def test_gaze_follows_the_speaker_and_the_mirror(self):
        actor = {"_attention": (2.6, 0., 0.)}
        self.assertEqual(attention_gaze(actor, "right", "sad"), ("sad", 3))
        self.assertEqual(attention_gaze(actor, "left", "sad"), ("sad", -3))
        self.assertEqual(attention_gaze({}, "left", "sad"), "sad")
        self.assertIn("char_shopkeeper", ALL_PROFILES)


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        t = np.arange(2*RATE)/RATE
        self.tone = (sum(np.sin(2*np.pi*150*k*t)/k for k in range(1, 6))*.2).astype(np.float32)

    def test_fear_trembles(self):
        def wobble(x):
            st = semitones(x, 150)
            trend = np.convolve(np.nan_to_num(st), np.ones(25)/25, "same")
            return np.nanstd((st-trend)[15:-15])
        self.assertGreater(wobble(delivery.inflect(self.tone, "scared", "x")), .3)
        self.assertLess(wobble(delivery.inflect(self.tone, "happy", "x")), .2)

    def test_surprise_starts_high(self):
        st = semitones(delivery.inflect(self.tone, "surprised", "x"), 150)
        n = len(st)
        self.assertGreater(np.nanmedian(st[:n//10])-np.nanmedian(st[2*n//5:3*n//5]), 1.8)
        scared = semitones(delivery.inflect(self.tone, "scared", "x"), 150)
        self.assertLess(np.nanmedian(scared[:n//10])-np.nanmedian(scared[2*n//5:3*n//5]), .8)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs FFmpeg")
class DuckingTests(unittest.TestCase):
    def test_music_and_effects_duck_under_recorded_speech(self):
        from cartoon.scene.render import add_effects, audio_for, read_story
        from cartoon.scene.sfx import mix
        from cartoon.voice.soundtrack import bed
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"audio").mkdir()
            t = np.arange(round(2.6*RATE))/RATE
            # Voice-like: a gliding harmonic voice in syllables with short gaps.
            f = 190+30*np.sin(2*np.pi*.8*t)
            voice = sum(np.sin(2*np.pi*k*np.cumsum(f)/RATE)/k for k in range(1, 8))
            voice *= np.clip(np.sin(2*np.pi*3.2*t)*2.2, 0, 1)*.22
            t = np.arange(20*RATE)/RATE
            music = (np.sin(2*np.pi*220*t)+np.sin(2*np.pi*277.2*t)+np.sin(2*np.pi*329.6*t))/3*.7
            for name, data in (("line1.wav", voice), ("line2.wav", voice), ("bed.wav", music)):
                with wave.open(str(root/"audio"/name), "wb") as w:
                    w.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
                    w.writeframes((data*30000).astype("<i2").tobytes())
            story = {"settings": {"pacing": {"timing": "auto", "sceneLead": 1.6, "sceneTail": 2.0, "dialogueGap": 1.6}},
                     "scenes": [{"background": "bg_village_day", "duration": 12,
                                 "actors": [{"asset": "char_std_kid_boy", "id": "mohan", "x": .3, "y": .95, "height": .5},
                                            {"asset": "char_std_grandmother", "id": "dadi", "x": .7, "y": .95, "height": .6}],
                                 "speech": [{"speaker": "mohan", "text": "दादी।", "start": .5, "end": 4, "audio": "audio/line1.wav"},
                                            {"speaker": "dadi", "text": "हाँ।", "start": 5, "end": 9, "audio": "audio/line2.wav"}],
                                 "sfx": [{"asset": "sfx_wind_howl", "volume": .8}],
                                 "music": {"audio": "audio/bed.wav", "volume": .18, "duck": .24}}]}
            (root/"story.json").write_text(json.dumps(story, ensure_ascii=False), encoding="utf-8")
            scenes = audio_for(read_story(root/"story.json"), root/"mix.wav", False, root, fps=30)["scenes"]
            add_effects(root/"mix.wav", scenes, root)
            (a1, b1), (a2, b2) = [(line["start"], line["end"]) for line in scenes[0]["_speech_activity"]]
            music_track = bed(scenes[0], root)
            effects = mix(scenes, lambda n: registry().entry(n)["id"])
            free = mix([{k: v for k, v in s.items() if k != "_speech_activity"} for s in scenes],
                       lambda n: registry().entry(n)["id"])

        def db(x, lo, hi):
            part = x[round(lo*RATE):round(hi*RATE)]
            return 20*np.log10(np.sqrt(np.mean(part**2))+1e-9)
        before = db(music_track, .3, a1-.2)
        for lo, hi in ((a1+.3, b1-.3), (a2+.3, b2-.3)):
            self.assertAlmostEqual(db(music_track, lo, hi)-before, 20*np.log10(.24), delta=1.)
            self.assertAlmostEqual(db(effects, lo, hi)-db(free, lo, hi), 20*np.log10(.6), delta=.1)
        self.assertAlmostEqual(db(music_track, b1+.45, a2-.2), before, delta=1.)
        self.assertAlmostEqual(db(effects, b1+.45, a2-.2), db(free, b1+.45, a2-.2), delta=.05)


class FramingTests(unittest.TestCase):
    def setUp(self):
        self.extents = {"mother": (.083, .251), "girl": (.423, .577), "farmer": (.739, .927)}
        self.subjects = {"mother": (.167, .3, .6), "girl": (.5, .4, .5), "farmer": (.833, .15, .81)}

    def test_close_up_cuts_no_neighbour(self):
        close = camera._close(self.subjects["farmer"])
        self.assertTrue(camera._cut(close[0], close[2], *self.extents["girl"]))
        x, y, size = camera.clear_neighbours(close, "farmer", self.subjects, self.extents)
        for who, (l, r) in self.extents.items():
            if who != "farmer":
                self.assertFalse(camera._cut(x, size, l, r), who)
        self.assertTrue(x+.22*size <= .833 <= x+.78*size)
        self.assertLessEqual(x+size, 1.)

    def test_clean_close_up_and_old_calls_unchanged(self):
        close = camera._close(self.subjects["mother"])
        self.assertEqual(camera.clear_neighbours(close, "mother", self.subjects, self.extents), close)
        self.assertEqual(camera.clear_neighbours(close, "mother", self.subjects, None), close)


if __name__ == "__main__":
    unittest.main()
