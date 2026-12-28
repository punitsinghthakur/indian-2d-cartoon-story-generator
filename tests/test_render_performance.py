"""Performance changes must preserve connectivity, frame order and pixels."""
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

from cartoon.rigs.rigging import PAD, alpha_connected_fraction, mark_connected
from cartoon.scene import render
from qa.render_benchmark import compare


class ConnectivityTests(unittest.TestCase):
    def check_mask(self, mask, seed):
        old = mask.copy()
        if old.getpixel(seed):
            ImageDraw.floodfill(old, seed, 128, thresh=0)
        actual = mask.copy()
        self.assertEqual(mark_connected(actual, seed), old.histogram()[128])
        self.assertEqual(actual.tobytes(), old.tobytes())

    def test_all_small_masks_every_seed(self):
        for bits in range(512):
            mask = Image.frombytes("L", (3, 3), bytes(255*((bits >> i) & 1) for i in range(9)))
            for i in range(9):
                self.check_mask(mask, (i % 3, i // 3))

    def test_holes_bridges_and_borders(self):
        rng = np.random.default_rng(58)
        for w, h in [(1, 60), (61, 1), (64, 47), (119, 82)]:
            for density in (.1, .55, .85, 1.):
                mask = Image.fromarray((rng.random((h, w)) < density).astype("uint8")*255)
                for seed in [(0, 0), (w-1, h-1), (w//2, h//2)]:
                    self.check_mask(mask, seed)

    def test_alpha_threshold_and_invalid_seeds(self):
        im = Image.new("RGBA", (4, 1))
        im.putalpha(Image.frombytes("L", (4, 1), bytes([128, 255, 127, 128])))
        def fraction(x, threshold=128):
            return alpha_connected_fraction(im, (x-PAD, -PAD), threshold)
        self.assertEqual(fraction(0), 2/3)
        self.assertEqual(fraction(2), 0.)
        self.assertEqual(fraction(2, 127), 1.)
        self.assertEqual(fraction(-1), 0.)
        self.assertEqual(fraction(4), 0.)
        self.assertEqual(fraction(0, 256), 0.)


class RenderPerformanceTests(unittest.TestCase):
    def test_benchmark_requires_same_pixels_and_workload(self):
        before = dict(width=320, height=180, fps=15, workers=2, frames=30, scene=1,
                      paced=False, rgb_sha256="abc", seconds=4., peak_tree_rss_mib=100)
        after = dict(before, seconds=2., peak_tree_rss_mib=80)
        self.assertEqual(compare(before, after), {"seconds":-50., "peak_tree_rss_mib":-20.})
        for key, value in (("rgb_sha256", "def"), ("frames", 29), ("workers", 1)):
            with self.assertRaisesRegex(ValueError, key):
                compare(before, {**after, key:value})

    def test_background_reuse_does_not_retain_painted_frames(self):
        render._background.cache_clear()
        self.addCleanup(render._background.cache_clear)
        plain = dict(duration=3, background="bg_village_day", actors=[])
        before = render.draw_frame(plain, 1., 320, 180).tobytes()
        actor = dict(asset="char_school_girl", x=.5, y=.95, height=.6)
        painted = render.draw_frame(dict(plain, actors=[actor]), 1., 320, 180)
        self.assertNotEqual(before, painted.tobytes())
        self.assertEqual(before, render.draw_frame(plain, 1., 320, 180).tobytes())
        self.assertEqual(render._background.cache_info().hits, 2)
        for width in (300, 400):
            render.draw_frame(plain, 1., width, 180)
        self.assertEqual(render._background.cache_info().currsize, 2)

    def test_ordered_queue_is_bounded_and_propagates_errors(self):
        outstanding = set()
        peak = 0
        class Result:
            def __init__(self, n):
                self.n = n
            def get(self):
                outstanding.remove(self.n)
                if self.n == 30:
                    raise RuntimeError("worker failed")
                return self.n
        class Pool:
            def apply_async(self, fn, args):
                nonlocal peak
                outstanding.add(args[0])
                peak = max(peak, len(outstanding))
                return Result(args[0])
        frames = render._ordered_frames(Pool(), 40, 3)
        self.assertEqual([next(frames) for _ in range(30)], list(range(30)))
        self.assertEqual(peak, 6)
        with self.assertRaisesRegex(RuntimeError, "worker failed"):
            next(frames)

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_text_to_video_with_transition_and_frame_validation(self):
        with tempfile.TemporaryDirectory() as td:
            src = Path(td)/"example.txt"
            src.write_text("[गाँव]\nदादा: हाँ।\n\n[खेत]\nकिसान: नमस्ते।", encoding="utf-8")
            out = Path(td)/"example.mp4"
            with patch("cartoon.scene.render.IndicVoice", side_effect=AssertionError("Unexpected TTS")):
                render.main([str(src), "--silent", "--width", "320", "--height", "180",
                             "--fps", "4", "--workers", "1", "--output", str(out)])
            story = json.loads(out.with_suffix(".story.json").read_text(encoding="utf-8"))
            report = json.loads(out.with_suffix(".qa.json").read_text(encoding="utf-8"))
            self.assertTrue(out.stat().st_size)
            self.assertEqual(len(story["scenes"]), 2)
            self.assertEqual(report["frames"], sum(round(s["duration"]*4) for s in story["scenes"]))
            self.assertEqual((report["width"], report["height"]), (320, 180))
