"""V0.5.4 world-space rendering, edge cases and opt-in compatibility."""
import unittest

import numpy as np
from PIL import Image, ImageDraw

from cartoon.catalog.asset_registry import registry
from cartoon.paths import PROJECT_ROOT
from cartoon.scene import environment as env
from cartoon.scene.render import draw_frame, read_story


class EnvironmentTests(unittest.TestCase):
    def setUp(self):
        self.scene = dict(background='bg_village_day', duration=4, actors=[])

    def test_showcase_and_deterministic_seek(self):
        story = read_story(PROJECT_ROOT / 'scripts/environment-showcase.json')
        for scene in story['scenes']:
            with self.subTest(background=scene['background']):
                a = draw_frame(scene, .8, 320, 180)
                b = draw_frame(scene, 2.1, 320, 180)
                self.assertNotEqual(a.tobytes(), b.tobytes())
                self.assertEqual(a.tobytes(), draw_frame(scene, .8, 320, 180).tobytes())

    def test_reject_invalid_controls(self):
        for controls in (None, 'day', {'unknown': True}, {'rain': True}, {'light': []},
                         {'light_from': 'top'}, {'foliage': 'sky'}, {'fog': -1}, {'wind': 1.1},
                         {'lamp': [0, 0, 0]}, {'smoke': [.4, .5]}, {'shadows': float('nan')},
                         {'water': [[0, 0], [1, 1]]}, {'water': [[0, 0], [1, 0], [1, 2]]},
                         {'water': [[0, 0], [.4, .4], [1, 1]]}):
            report = registry().preflight({'scenes': [dict(self.scene, environment=controls)]})
            self.assertIn('invalid_environment', {e['code'] for e in report['errors']}, controls)
        for controls, old in (({'light': 'morning'}, {'timeOfDay': 'night'}),
                              ({'rain': .5}, {'weather': 'rain'})):
            with self.assertRaises(ValueError):
                env.validate(controls, old)

    def test_zero_strength_is_identity(self):
        self.scene['actors'] = [dict(asset='char_std_kid_boy', x=.43, y=.91, height=.51)]
        self.scene['props'] = [dict(asset='prop_matka', x=.7, y=.91, height=.2)]
        old = draw_frame(self.scene, 1, 480, 270)
        self.scene['environment'] = dict(shadows=0, rain=0, fog=0, wind=0)
        self.assertEqual(old.tobytes(), draw_frame(self.scene, 1, 480, 270).tobytes())

    def test_shadow_stays_grounded_and_falls_away_from_light(self):
        figure = Image.new('RGBA', (60, 120))
        ImageDraw.Draw(figure).rectangle((24, 10, 36, 109), fill='black')
        for side, sign in [('left', 1), ('right', -1)]:
            widths = []
            for light in ('noon', 'evening'):
                canvas = Image.new('RGBA', (320, 180), 'white')
                env.shadow(canvas, figure, 160, 155, 30, 110, dict(light=light, light_from=side))
                mask = np.asarray(canvas)[:, :, 0] < 244
                y, x = np.where(mask)
                self.assertGreater(sign*(x.mean()-160), 0)
                self.assertTrue(mask[154, 160])
                self.assertLessEqual(y.max(), 157)
                widths.append(x.max()-x.min())
            self.assertGreater(widths[1], widths[0]*2)

    def test_light_and_night_plate(self):
        canvas = Image.new('RGBA', (240, 120), (118, 130, 110, 255))
        renders = [env.illuminate(canvas, dict(light=light), False) for light in env.LIGHT]
        self.assertEqual(len({im.tobytes() for im in renders}), 4)
        self.assertGreater(renders[0].getpixel((40, 20))[0], renders[0].getpixel((220, 20))[0])
        night = env.illuminate(canvas, dict(light='night'), True)
        self.assertGreater(night.getpixel((180, 86))[0], renders[-1].getpixel((180, 86))[0])
        before = canvas.getpixel((0, 0))
        env.lamplight(canvas, (.5, .5, .4), 1)
        self.assertEqual(canvas.getpixel((0, 0)), before)
        self.assertGreater(canvas.getpixel((120, 60))[0], before[0])

    def test_flow_cannot_cross_sloping_bank(self):
        original = Image.new('RGBA', (360, 200), 'red')
        ImageDraw.Draw(original).polygon([(30, 50), (300, 60), (170, 170)], fill=(0, 90, 150, 255))
        points = [[30/359, 50/199], [300/359, 60/199], [170/359, 170/199]]
        dry = np.asarray(original)[:, :, 0] == 255
        frames = []
        for t in (.3, .95):
            current = original.copy()
            env.river(current, points, t, -.5)
            arr = np.asarray(current)
            np.testing.assert_array_equal(arr[dry], np.asarray(original)[dry])
            self.assertLess(arr[~dry, 0].max(), 180)
            frames.append(arr)
        self.assertTrue(np.any(frames[0] != frames[1]))

    def test_smoke_origin_and_wind(self):
        centres = []
        for wind in (-1, 1):
            canvas = Image.new('RGBA', (320, 180))
            env.smoke(canvas, (.5, .8, .63), 1.4, wind)
            y, x = np.where(np.asarray(canvas)[:, :, 3] > 4)
            self.assertLessEqual(y.max(), 150)
            self.assertLess(y.min(), 72)
            centres.append(x[y < 95].mean())
        self.assertLess(centres[0], centres[1]-20)

    def test_precipitation_depth_and_direction(self):
        samples = set()
        for near in (True, False):
            for wind in (-1, 1):
                canvas = Image.new('RGBA', (320, 180), 'black')
                env.weather(canvas, dict(rain=.6, fog=.4, wind=wind), .5, near)
                samples.add(canvas.tobytes())
        self.assertEqual(len(samples), 4)

    def test_foliage_parallax(self):
        samples = set()
        for zoom, t in ((1., .2), (1.12, .2), (1., 1.)):
            canvas = Image.new('RGBA', (320, 180))
            env.foliage(canvas, 'right', t, .7, zoom, .03, False)
            self.assertGreater(canvas.getbbox()[0], 160)
            samples.add(canvas.tobytes())
        self.assertEqual(len(samples), 3)
