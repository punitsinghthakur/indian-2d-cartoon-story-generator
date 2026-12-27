import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

import numpy as np

from cartoon.catalog.asset_registry import registry
from cartoon.paths import PROJECT_ROOT
from cartoon.scene import render
from cartoon.skeleton import facial
from cartoon.story.choreography import skeleton_parameters
from cartoon.story.pacing import RATE, pace_scene
from cartoon.voice import delivery, kokoro, soundtrack
from cartoon.voice.voice_settings import resolve_engine, voice_plan


def tone(path, seconds=1., rate=RATE, channels=1):
    data = np.sin(2*np.pi*230*np.arange(round(seconds*rate))/rate)*7000
    with wave.open(str(path), 'wb') as stream:
        stream.setparams((channels, 2, rate, 0, 'NONE', 'not compressed'))
        stream.writeframes(np.repeat(data.astype('<i2'), channels).tobytes())


class DialogueTests(unittest.TestCase):
    def setUp(self):
        self.story = render.read_story(PROJECT_ROOT/'scripts/voice-showcase.json')
        self.scene = self.story['scenes'][0]
        self.plan = voice_plan(self.story)

    def test_identity_across_scenes(self):
        self.assertEqual(set(delivery.DELIVERY), set(facial.POSES))
        for ident in ('dadi', 'mohan'):
            rows = [r for scene in self.plan for r in scene if r['character'] == ident]
            self.assertEqual(len({(r['style'], r.get('model'), r['gender']) for r in rows}), 1)
        self.assertNotEqual(self.plan[0][0]['style'], self.plan[0][1]['style'])

    def test_delivery_schema(self):
        for change in [dict(emotion='oops'), dict(emotion=[]), dict(spoken_text=' '),
                       dict(pause_after=True), dict(pause_after=-1), dict(pause_after=2.1)]:
            story = {'scenes': [dict(self.scene, speech=[dict(self.scene['speech'][0], **change)])]}
            self.assertIn('invalid_voice', {e['code'] for e in registry().preflight(story)['errors']})
            with self.assertRaises(ValueError):
                voice_plan(story)

    def test_expression_follows_measured_speech_and_returns_to_beat(self):
        clips = [(np.full(RATE, .25, np.float32), {})]*3
        runtime, _, report = pace_scene(self.scene, clips, self.plan[0], {}, 24)
        self.assertAlmostEqual(report[1]['gap_from_previous'], .32, places=3)
        def expression(index, t):
            actor = runtime['actors'][index]
            key = skeleton_parameters(actor, t, runtime, 300, 640)[2][9]
            return key[2], key[3]
        self.assertEqual(expression(0, .65), ('surprised', 6))
        self.assertEqual(expression(1, .65), ('neutral', 6))
        self.assertEqual(expression(0, 1.27), ('neutral', 6))
        self.assertEqual(expression(1, 2.), ('happy', 6))

    def test_voice_options(self):
        self.assertEqual(resolve_engine('kokoro'), 'kokoro')
        self.assertEqual(resolve_engine('auto', {}), 'indictts')
        self.assertEqual(kokoro.speaker('male', 'hm_psi'), 'hm_psi')
        with self.assertRaises(ValueError):
            kokoro.speaker('female', 'hm_psi')
        with tempfile.TemporaryDirectory() as td, self.assertRaises(RuntimeError):
            kokoro.KokoroVoice(Path(td))

    def test_pronunciation_is_shared_by_synthesis_and_lips(self):
        line = dict(self.scene['speech'][0], text='OK!', spoken_text='ओके!')
        story = {'scenes': [dict(self.scene, speech=[line])]}
        for engine, target in (('kokoro', 'cartoon.voice.kokoro.KokoroVoice'),
                               ('indictts', 'cartoon.scene.render.IndicVoice')):
            with tempfile.TemporaryDirectory() as td, patch(target) as factory:
                def synthesize(text, path, *args):
                    tone(path)
                factory.return_value.synthesize.side_effect = synthesize
                root = Path(td)
                runtime = render.audio_for(story, root/'out.wav', False, root, voice=engine)
                self.assertEqual(factory.return_value.synthesize.call_args.args[0], 'ओके!')
                self.assertEqual(runtime['scenes'][0]['_speech_activity'][0]['text'], 'ओके!')

    def test_recording_skips_style_and_pitch(self):
        with tempfile.TemporaryDirectory() as td, patch('cartoon.voice.kokoro.KokoroVoice') as model:
            root = Path(td)
            tone(root/'clip.wav')
            samples = []
            for emotion in ('neutral', 'angry'):
                line = dict(self.scene['speech'][0], audio='clip.wav', emotion=emotion)
                story = {'scenes': [dict(self.scene, speech=[line])]}
                render.audio_for(story, root/'out.wav', False, root, voice='kokoro')
                samples.append((root/'out.wav').read_bytes())
            model.assert_not_called()
            self.assertEqual(*samples)

    def test_synthesis_dc_pulse(self):
        samples = np.zeros(RATE, np.float32)
        samples[42:1300] = np.linspace(-.769, -.773, 1258)
        samples[2000:] = .2
        clean = delivery.remove_dc_burst(samples, RATE)
        self.assertFalse(clean[:2000].any())
        np.testing.assert_array_equal(clean[2000:], samples[2000:])
        samples[42:1300] = .36 + .1*np.sin(np.arange(1258)*.1)
        self.assertIs(delivery.remove_dc_burst(samples, RATE), samples)

    def test_contours_and_pauses(self):
        data = np.sin(2*np.pi*180*np.arange(RATE)/RATE).astype(np.float32)
        self.assertIs(delivery.inflect(data, 'neutral', 'hello'), data)
        outputs = [delivery.inflect(data, e, 'अरे?') for e in delivery.DELIVERY]
        self.assertTrue(all(np.isfinite(v).all() for v in outputs))
        self.assertEqual(len(set(v.tobytes() for v in outputs)), 6)
        data[:] = .3
        self.assertIs(delivery.phrase_pauses(data, 'sad', 'आ, आ', RATE), data)
        data[10000:12000] = 0
        extended = delivery.phrase_pauses(data, 'sad', 'आ, आ', RATE)
        self.assertGreater(len(extended), len(data))
        self.assertEqual(np.count_nonzero(extended), np.count_nonzero(data))

    def test_sfx_duck_only_within_speech(self):
        from cartoon.scene.sfx import mix
        scene = dict(duration=2, sfx=[dict(asset='sfx_wind_howl')],
                     _speech_activity=[dict(start=.5, end=1.5)])
        baseline = mix([scene])
        reduced = mix([dict(scene, sfx_duck=.3)])
        np.testing.assert_array_equal(baseline[:RATE//4], reduced[:RATE//4])
        np.testing.assert_allclose(baseline[RATE:RATE+500]*.5, reduced[RATE:RATE+500], atol=1e-6)
        invalid = dict(self.scene, sfx_duck=True)
        self.assertFalse(registry().preflight({'scenes':[invalid]})['ready_to_render'])

    def test_music_path_and_gain(self):
        for value in ({'audio':'../x.wav'}, {'audio':'file.mp3'}, {'audio':'x.wav','duck':-1},
                      {'audio':'x.wav','volume':True}, {'audio':'x.wav','extra':2}):
            with self.assertRaises(ValueError):
                soundtrack.validate(value)
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            tone(root/'bed.wav', 3, 44100, 2)
            scene = dict(duration=3, music=dict(audio='bed.wav', volume=.5, duck=.2),
                         _speech_activity=[dict(start=1., end=1.5), dict(start=1.6, end=2.)])
            samples = soundtrack.bed(scene, root)
            self.assertEqual(len(samples), 3*RATE)
            def level(t):
                return np.max(np.abs(samples[round(t*RATE):round((t+.03)*RATE)]))
            self.assertAlmostEqual(level(1.2)/level(.3), .2, places=2)
            self.assertLess(level(1.54)/level(.3), .4)
            self.assertAlmostEqual(level(2.5), level(.3), places=3)
            tone(root/'voice.wav', 3)
            old = (root/'voice.wav').read_bytes()
            render.add_effects(root/'voice.wav', [scene], root)
            self.assertNotEqual(old, (root/'voice.wav').read_bytes())
