import unittest
from copy import deepcopy

from cartoon.catalog.asset_registry import registry
from cartoon.paths import PROJECT_ROOT
from cartoon.scene.render import draw_frame, read_story
from cartoon.story.choreography import skeleton_parameters, village_parameters
from cartoon.story.conversation import direct


def turn(who, start=0., end=2.):
    return dict(character=who, start=start, end=end, envelope=[.65]*50, hz=25)


class ConversationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.story = read_story(PROJECT_ROOT / "scripts/interaction-showcase.json")

    def setUp(self):
        self.pair, self.scene = deepcopy(self.story["scenes"])
        self.scene["_speech_activity"] = [turn("mohan"), turn("meera", 2., 4.),
                                          turn("dadi", 4., 6.), turn("dadi", 6., 8.)]

    def cues(self, t):
        return direct(self.scene, self.scene["actors"], t)

    def test_group_redirects_mid_conversation(self):
        self.assertEqual(self.cues(1)["dadi"][0], 2)
        self.assertEqual(self.cues(3)["dadi"][0], -2)
        self.assertEqual(self.cues(5)["dadi"][0], -2)
        self.assertEqual(self.cues(7)["dadi"][0], 2)
        self.assertLess(self.cues(7)["mohan"][0], 0)

    def test_only_addressee_nods_on_measured_audio(self):
        cues = self.cues(1.56)
        self.assertGreater(cues["meera"][1], .8)
        self.assertEqual(cues["dadi"][1], 0)
        girl = dict(self.scene["actors"][0], _attention=cues["meera"])
        self.assertEqual(village_parameters(girl, 1.56, self.scene, 300, 800)[1], "nod")
        self.assertEqual(village_parameters(dict(girl, action="gesture"), 1.56,
                                             self.scene, 300, 800)[1], "gesture")
        boy = dict(self.scene["actors"][2], _attention=self.cues(7.56)["mohan"])
        params = skeleton_parameters(boy, 7.56, self.scene, 300, 800)[2]
        self.assertGreater(params[7][1], 0)
        self.assertEqual(params[8], "mouth_rest")

    def test_pair_mirrors_screen_gaze_once(self):
        self.pair["_speech_activity"] = [turn("mohan")]
        cues = direct(self.pair, self.pair["actors"], 1.)
        self.assertEqual((cues["mohan"][0], cues["dadi"][0]), (2, -2))
        for actor in self.pair["actors"]:
            a = dict(actor, _attention=cues[actor["id"]])
            params = skeleton_parameters(a, 1., self.pair, 300, 800)[2]
            self.assertEqual(params[9][-1], 2)

    def test_moving_target_and_soft_start(self):
        self.assertLess(abs(self.cues(.1)["mohan"][0]), 2)
        self.scene["actors"][2].update(action="walk", end_x=.3, move_seconds=1.)
        self.assertEqual(self.cues(1.2)["dadi"][0], -2)

    def test_narration_silence_and_short_lines(self):
        self.scene["_speech_activity"] = [turn("narrator")]
        self.assertEqual(self.cues(1.), {})
        self.scene["_speech_activity"] = [turn("mohan", 0., .6)]
        self.assertEqual(self.cues(.35)["meera"][1], 0.)
        self.assertEqual(self.cues(1.), {})
        del self.scene["_speech_activity"]
        self.assertEqual(self.cues(1.), {})

    def test_implicit_reply_and_overlap(self):
        self.scene["speech"] = []
        self.scene["_speech_activity"] = [turn("dadi"), turn("meera", 1., 3.)]
        self.assertEqual(self.cues(.75)["dadi"][0], -2)
        self.assertEqual(self.cues(1.56)["meera"][1], 0)
        self.assertEqual(self.cues(2.5)["meera"][0], 2)

    def test_group_does_not_nod_in_unison(self):
        # A long line normally triggers natural_performance for every listener.
        # Here the schoolgirl is listening but the question is for grandma.
        self.scene["speech"][0]["addressed_to"] = "dadi"
        cues = self.cues(1.56)
        self.assertGreater(cues["dadi"][1], .8)
        girl = dict(self.scene["actors"][0], _attention=cues["meera"])
        self.assertEqual(village_parameters(girl, 1.56, self.scene, 300, 800)[1], "idle")

    def test_voice_selector_and_missing_face(self):
        scene = deepcopy(self.scene)
        scene["speech"][0].update(speaker="auto", character="mohan")
        report = registry().preflight(dict(scenes=[scene]))
        self.assertTrue(report["ready_to_render"], report["errors"])
        scene["actors"][1]["facial_animation"] = False
        report = registry().preflight(dict(scenes=[scene]))
        self.assertIn("invalid_conversation", str(report["errors"]))

    def test_frames_are_seekable_and_target_changes_pixels(self):
        before = deepcopy(self.scene)
        def frame(t):
            return draw_frame(self.scene, t, 640, 360).tobytes()
        first = frame(5.)
        frame(7.)
        self.assertEqual(frame(5.), first)
        self.assertEqual(self.scene, before)
        self.scene["speech"][2]["addressed_to"] = "mohan"
        self.assertNotEqual(frame(5.), first)

    def test_invalid_targets_fail_preflight(self):
        for group, target in [(["mohan"], "meera"), (["mohan", "mohan"], "meera"),
                              (["mohan", "ghost"], "ghost"), (["mohan", "meera"], "mohan"),
                              (["mohan", "meera"], "dadi"), (None, "meera")]:
            with self.subTest(group=group, target=target):
                scene = deepcopy(self.scene)
                scene["conversation"] = group
                scene["speech"][0]["addressed_to"] = target
                report = registry().preflight(dict(scenes=[scene]))
                self.assertIn("invalid_conversation", str(report["errors"]))
