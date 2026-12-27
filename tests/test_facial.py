import tempfile
import unittest
from pathlib import Path

from cartoon.catalog.asset_registry import registry
from cartoon.paths import PROJECT_ROOT
from cartoon.scene.render import read_story
from cartoon.skeleton import auto_rig, facial, skeleton_rig as sk, standard_character as sc
from cartoon.story.choreography import skeleton_parameters
from cartoon.voice import lipsync


CAST = ('char_std_grandmother', 'char_std_kid_boy')


class FacialAnimation(unittest.TestCase):
    def setUp(self):
        self.actor = dict(asset='char_std_kid_boy', id='kid', x=.5, y=.96, height=.8,
                          character_view='front', facial_animation=True)
        self.scene = dict(background='bg_village_day', duration=4., actors=[self.actor])

    def params(self, t):
        return skeleton_parameters(self.actor, t, self.scene, 360, 800)[2]

    def test_showcase(self):
        story = read_story(PROJECT_ROOT / 'scripts/facial-showcase.json')
        for scene in story['scenes']:
            self.scene = scene
            for actor in scene['actors']:
                self.actor = actor
                for beat in actor.get('beats', [{'at': 0}]):
                    params = self.params(beat['at']*scene['duration']+.4)
                    self.assertEqual(params[9][2], beat.get('expression', actor.get('expression')))
                    self.assertIsNotNone(sk.sprite(*params)[0].getbbox())

    def test_preflight(self):
        for change in (dict(expression='angry'), dict(expression='surprised')):
            self.actor.update(change)
            registry().assert_ready({'scenes': [self.scene]})
        for change in (dict(facial_animation='yes'), dict(expression='typo'),
                       dict(asset='char_teacher_female'), dict(character_view='back'),
                       dict(beats=[dict(at=0, expression='evil_smile')])):
            scene = dict(self.scene, actors=[dict(self.actor, **change)])
            self.assertFalse(registry().preflight({'scenes': [scene]})['ready_to_render'])

    def test_all_faces_views_and_lids(self):
        for name in CAST:
            for view in ('front', 'side'):
                parts = sk.parts(name, view)
                self.assertTrue(facial.compatible(parts, view))
                self.assertFalse(facial.compatible({**parts, 'eyes_closed': parts['head']}, 'front'))
                def face(e, lid=None, shift=0):
                    return sk.head_image(name, view, 'mouth_rest', (lid, e, e, 6, shift)).tobytes()
                self.assertEqual(len({face(e) for e in facial.POSES}), len(facial.POSES))
                for e in facial.POSES:
                    self.assertNotEqual(face(e, shift=-2), face(e, shift=2))
                    self.assertEqual(face(e, 'eyes_closed', -2), face(e, 'eyes_closed', 2))
                    self.assertNotEqual(face(e), face(e, 'eyes_half'))

    def test_transition_and_repeatable_gaze(self):
        self.actor.update(beats=[dict(at=0, expression='happy'), dict(at=.5, expression='sad')])
        self.assertEqual(self.params(2.)[9][1:4], ('happy', 'sad', 0))
        self.assertEqual(self.params(2.12)[9][1:4], ('happy', 'sad', 3))
        self.assertEqual(self.params(2.3)[9][1:4], ('sad', 'sad', 6))
        frames = [self.params(i/30)[9] for i in range(120)]
        self.assertGreater(len({f[-1] for f in frames}), 1)
        self.assertIn('eyes_closed', [f[0] for f in frames])
        self.assertEqual(frames[::-1], [self.params(i/30)[9] for i in reversed(range(120))])

    def test_sleep_overrides_gaze_and_expression(self):
        self.scene['props'] = [dict(asset='prop_charpai', id='bed', x=.5, y=.95,
                                    height=.30, layer='behind')]
        self.actor.update(character_view='side', posture='sleep', seat='bed', expression='sad')
        self.assertEqual(self.params(2.)[9], 'eyes_closed')

    def test_closed_lids_cover_wide_eyes(self):
        from PIL import ImageChops
        for name in CAST:
            for view in ('front', 'side'):
                parts = sk.parts(name, view)
                closed = sk.head_image(name, view, 'mouth_scared', 'eyes_closed')
                blink = sk.head_image(name, view, 'mouth_rest', ('eyes_closed', 'scared', 'scared', 6, 1))
                diff = ImageChops.difference(closed, blink).convert('RGB')
                for box in facial.eye_boxes(parts['eyes_closed']):
                    self.assertIsNone(diff.crop(box).getbbox())

    def test_speech_overrides_rest_and_only_for_speaker(self):
        self.actor.update(expression='surprised')
        line = dict(character='kid', start=0., end=1., text='आ', hz=25, envelope=[1.]*25)
        self.scene['_speech_activity'] = [line]
        self.assertEqual(self.params(.5)[8], 'mouth_wide')
        line['character'] = 'other'
        self.assertEqual(self.params(.5)[8], 'mouth_rest')

    def test_dialogue_preserves_frown_and_distinct_shapes(self):
        for name in CAST:
            for view in ('front', 'side'):
                # The chin replacement rectangle can overlap the lower eyelid.
                left, top, right, bottom = sk.view_of(name, view)['face']['mouth_region']
                lids = facial.eye_boxes(sk.parts(name, view)['eyes_closed'])
                box = (left, max(top, max(b[3] for b in lids)+2), right, bottom)
                for emotion in ('sad', 'scared', 'angry'):
                    shapes = set()
                    for mouth in sc.SPEECH_SHAPES:
                        def crop(expression):
                            key = (None, expression, expression, 6, 0)
                            return sk.head_image(name, view, mouth, key).crop(box).tobytes()
                        with self.subTest(name=name, view=view, emotion=emotion, mouth=mouth):
                            self.assertNotEqual(crop(emotion), crop('happy'))
                            self.assertEqual(crop('happy'), crop('neutral'))
                            shapes.add(crop(emotion))
                    self.assertEqual(len(shapes), len(sc.SPEECH_SHAPES))

    def test_custom_frown_layer_and_missing_variant(self):
        from tools.synthetic_character import make_character
        name = 'char_test_frown'
        with tempfile.TemporaryDirectory() as tmp:
            folder, _ = make_character(Path(tmp), name)
            front = folder / 'front'
            (front / 'mouth_wide_frown.png').write_bytes((front / 'mouth_scared.png').read_bytes())
            sk.install(auto_rig.build(folder), folder)
            try:
                parts = sk.parts(name, 'front')
                self.assertIs(sk.frown_layer(name, 'front', 'mouth_wide'), parts['mouth_wide_frown'])
                self.assertIs(sk.frown_layer(name, 'front', 'mouth_open'), parts['mouth_open'])
            finally:
                sk.uninstall(name)

    def test_bilabial_contact_between_frames(self):
        for text in ('आपा', 'आबा', 'आमा'):
            line = dict(start=0., text=text, hz=25, envelope=[1.]*5)
            # The 40 ms contact sits between frames at 15 fps.
            shapes = [lipsync.line_shape(line, i/15, articulate=True) for i in (1, 2)]
            self.assertIn(lipsync.CLOSED, shapes)
            self.assertNotEqual(lipsync.line_shape(line, .04, articulate=True), lipsync.CLOSED)
            line['envelope'] = [.06]*5
            self.assertEqual(lipsync.line_shape(line, .04, articulate=True), lipsync.CLOSED)
