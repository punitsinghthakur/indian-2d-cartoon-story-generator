import unittest
from copy import deepcopy

import numpy as np
from PIL import Image

from cartoon.catalog.asset_registry import registry
from cartoon.paths import PROJECT_ROOT
from cartoon.scene import camera
from cartoon.scene.render import draw_frame, read_story
from cartoon.scene.reuse_preview import runtime
from cartoon.story.pacing import RATE


class CameraTests(unittest.TestCase):
    def setUp(self):
        self.subjects = {"left": (.2, .12, .8), "right": (.8, .2, .7)}
        self.turn = dict(character="left", start=1., end=5.)
        self.scene = dict(duration=6., camera={"mode": "auto"}, _speech_activity=[self.turn])

    def box(self, t):
        return camera.frame(self.scene, t, self.subjects)

    def test_dialogue_cuts_keep_neighbours_clear_through_both_ramps(self):
        extents = {"left": (.10, .30), "right": (.69, .91)}
        times = [n/24 for n in range(145)]
        old = [camera.frame(self.scene, t, self.subjects, extents) for t in times]
        self.assertTrue(any(camera._cut(x, size, *extents["right"]) for x, _, size in old))
        self.scene["camera"]["cuts"] = True
        camera.validate(self.scene)
        for t, original in zip(times, old):
            box = camera.frame(self.scene, t, self.subjects, extents)
            self.assertFalse(camera._cut(box[0], box[2], *extents["right"]))
            self.assertEqual(box == camera.WIDE, not 1 <= t < 5)
            self.assertEqual(camera.frame(self.scene, t, self.subjects, {"left": extents["left"]}), original)

    def test_dialogue_cut_holds_through_short_gap(self):
        self.scene["camera"]["cuts"] = True
        self.scene["_speech_activity"].append(dict(character="right", start=5.24, end=7.))
        extents = {"left": (.10, .30), "right": (.69, .91)}
        before = camera.frame(self.scene, 4.9, self.subjects, extents)
        self.assertEqual(camera.frame(self.scene, 5.2, self.subjects, extents), before)
        self.assertGreater(camera.frame(self.scene, 5.24, self.subjects, extents)[0], .5)

    def test_impossible_close_stays_wide(self):
        self.scene["camera"]["cuts"] = True
        extents = {"left": (.1, .3), "right": (0., 1.)}
        self.assertEqual(camera.frame(self.scene, 2, self.subjects, extents), camera.WIDE)
        with self.assertRaises(ValueError):
            camera.validate({"camera": {"mode": "auto", "cuts": "yes"}})

    def test_speaker_and_wide_returns(self):
        self.assertEqual(self.box(.9), camera.WIDE)
        self.assertEqual(self.box(5), camera.WIDE)
        self.assertGreater(self.box(1.2)[2], self.box(2)[2])
        self.assertEqual(self.box(2)[0], 0.)
        self.turn["character"] = "right"
        x, y, size = self.box(2)
        self.assertAlmostEqual(x+size, 1.)
        self.assertTrue(y <= .2 <= y+size)

    def test_overlap_narration_silence_and_short_replies(self):
        for turns in ([], [dict(self.turn, character="narrator")],
                      [dict(self.turn, end=2.2)], [self.turn, dict(self.turn, character="right")]):
            self.scene["_speech_activity"] = turns
            self.assertEqual(self.box(1.7), camera.WIDE)

    def test_emotional_push_and_release(self):
        self.turn["emotion"] = "sad"
        self.assertLess(self.box(4)[2], self.box(2)[2])
        self.turn["emotion"] = "surprised"
        self.assertGreater(self.box(4)[2], self.box(2)[2])

    def test_same_speaker_holds_through_brief_pause_without_mutating_audio(self):
        self.scene["_speech_activity"].append(dict(self.turn, start=5.3, end=7.))
        before = deepcopy(self.scene)
        self.assertEqual(self.box(5.15), self.box(3.))
        self.assertEqual(self.scene, before)
        self.scene["_speech_activity"][1]["start"] = 5.8
        self.assertEqual(self.box(5.15), camera.WIDE)

    def test_keyframes_follow_current_actor_and_paced_duration(self):
        self.scene["camera"] = {"shots":[dict(at=0, type="wide"),
                                         dict(at=.5, type="close", target="left", zoom=2)]}
        self.assertAlmostEqual(self.box(1.5)[2], .75)
        self.assertEqual(self.box(4)[0], 0.)
        self.subjects["left"] = (.8, .2, .8)
        self.assertEqual(self.box(4)[0], .5)
        self.scene["duration"] = 3
        self.assertEqual(self.box(1.5), self.box(3))

    def test_pan_stays_inside_and_preserves_aspect(self):
        self.scene["camera"] = {"shots":[dict(at=0, type="pan", x=0, y=0, zoom=3),
                                         dict(at=1, type="pan", x=1, y=1, zoom=2)]}
        im = Image.new("RGBA", (151, 83), "red")
        positions = []
        for i in range(61):
            box = self.box(i/10)
            positions.append(box[0])
            out = camera.crop(im, box)
            self.assertEqual(out.size, im.size)
            self.assertEqual(out.getextrema()[3], (255, 255))
        self.assertEqual(positions, sorted(positions))

    def test_invalid_camera_preflight(self):
        for cam in [None, {"mode":"unknown"}, {"zoom":"2"}, {"shots":[]},
                    {"shots":[dict(at=0, type="close", target="absent")]},
                    {"shots":[dict(at=0, type="wide")]*2},
                    {"shots":[dict(at=0, type="pan", x=-1, y=.2, zoom=2)]},
                    {"shots":[dict(at=0, type="pan", x=.5, y=.2, zoom=4)]}]:
            report = registry().preflight({"scenes":[dict(background="bg_village_day", camera=cam)]})
            self.assertIn("invalid_camera", {row["code"] for row in report["errors"]})

    def test_showcase_is_seekable_and_manual_wide_matches_original(self):
        pan, auto, close = read_story(PROJECT_ROOT / "scripts/camera-showcase.json")["scenes"]
        first = draw_frame(pan, 1., 320, 180)
        self.assertNotEqual(first.tobytes(), draw_frame(pan, 3., 320, 180).tobytes())
        self.assertEqual(first.tobytes(), draw_frame(pan, 1., 320, 180).tobytes())
        for scene, t in [(close, 5.), (auto, 1.)]:
            plain = dict(scene, camera={})
            self.assertEqual(draw_frame(scene, t, 320, 180).tobytes(),
                             draw_frame(plain, t, 320, 180).tobytes())

    def test_preview_preserves_measured_emotion(self):
        scene = dict(self.scene, speech=[dict(text="अरे!")])
        plan = dict(scenes=[[dict(self.turn, emotion="surprised")]], scene_durations=[6], total_duration=6)
        result = runtime(dict(scenes=[scene]), plan, np.zeros(6*RATE))
        self.assertEqual(result[0]["_speech_activity"][0]["emotion"], "surprised")

    def test_transition_validation(self):
        for tr in ({"type":"cut", "seconds":1}, {"type":"wipe","seconds":0},
                   {"type":"fade"}, {"type":"dissolve","seconds":True}):
            with self.assertRaises(ValueError):
                camera.validate({"transition":tr})
        with self.assertRaises(ValueError):
            camera.validate({"transition":{"type":"cut"}}, first=True)

    def test_boundaries_keep_frame_counts_and_cut_suppresses_black(self):
        red, blue = bytes([255,0,0])*4, bytes([0,0,255])*4
        def frames(i, scene):
            if i == 0:
                self.assertTrue(scene["_no_fade_out"])
            return [blue if i else red]*10
        for kind, middle in (("cut", blue), ("dissolve", bytes([127,0,127])*4),
                             ("wipe", blue[:6]+red[6:])):
            tr = {"type":kind}
            if kind != "cut":
                tr["seconds"] = .4
            scenes = [dict(duration=1),dict(duration=1,transition=tr)]
            before = deepcopy(scenes)
            result = list(camera.sequence(scenes, 10, 4, 1, frames))
            self.assertEqual(len(result), 20)
            self.assertEqual(result[9], red)
            self.assertEqual(result[12], middle)
            self.assertEqual(result[14], blue)
            self.assertEqual(scenes, before)
