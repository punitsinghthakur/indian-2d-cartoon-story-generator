"""Measure the CPU compositor, including worker startup, without TTS or encoding."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import threading
import time

from cartoon.scene.render import read_story, scene_frames
from cartoon.scene import camera


def runtime_scenes(story, video, timing, fps):
    if video is None:
        return story["scenes"]
    import numpy as np
    from cartoon.scene.reuse_preview import runtime
    from cartoon.story.pacing import RATE

    audio = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(video),
                                     "-map", "0:a:0", "-ar", str(RATE), "-ac", "1",
                                     "-f", "s16le", "-"])
    samples = np.frombuffer(audio, dtype="<i2").astype(np.float32)/32768
    return runtime(story, json.loads(timing.read_text(encoding="utf-8")), samples, fps)


def measure(scenes, width, height, fps, workers):
    try:
        import psutil
    except ModuleNotFoundError as exc:
        raise SystemExit("Benchmark only: install psutil with python -m pip install psutil") from exc

    parent = psutil.Process()
    done = threading.Event()
    peak = 0

    def sample():
        nonlocal peak
        while True:
            rss = parent.memory_info().rss
            for child in parent.children(recursive=True):
                try:
                    rss += child.memory_info().rss
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            peak = max(peak, rss)
            if done.wait(.05):
                return

    def frames(index, scene):
        return scene_frames(scene, fps, width, height, workers)

    digest = hashlib.sha256()
    count = 0
    monitor = threading.Thread(target=sample, daemon=True)
    monitor.start()
    start = time.perf_counter()
    try:
        for frame in camera.sequence(scenes, fps, width, height, frames):
            digest.update(frame)
            count += 1
    finally:
        elapsed = time.perf_counter()-start
        done.set()
        monitor.join()
    expected = sum(round(scene["duration"]*fps) for scene in scenes)
    if count != expected or not count:
        raise ValueError(f"Expected {expected} frames, received {count}")
    return dict(width=width, height=height, fps=fps, workers=workers, frames=count,
                seconds=round(elapsed, 3), frames_per_second=round(count/elapsed, 3),
                peak_tree_rss_mib=round(peak/2**20, 2), rgb_sha256=digest.hexdigest())


def compare(before, after):
    """Reject different workloads and changed pixels before comparing timings."""
    keys = ("width", "height", "fps", "workers", "frames", "scene", "paced", "rgb_sha256")
    changed = [key for key in keys if before[key] != after[key]]
    if changed:
        raise ValueError("Benchmark mismatch: " + ", ".join(changed))
    return {key: round(100*(after[key]/before[key]-1), 2)
            for key in ("seconds", "peak_tree_rss_mib")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("story", type=Path)
    parser.add_argument("--video", type=Path)
    parser.add_argument("--timing", type=Path)
    parser.add_argument("--scene", type=int, help="Select one scene, starting at 1")
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--height", type=int, default=540)
    parser.add_argument("--fps", type=int, default=24)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--baseline", type=Path, help="Verify an earlier report and compare results")
    args = parser.parse_args()
    if bool(args.video) != bool(args.timing):
        parser.error("Pass --video and --timing together")
    if min(args.width, args.height, args.fps, args.workers) < 1 or args.workers > 8:
        parser.error("Use positive dimensions and fps and 1 to 8 workers")
    if args.report and args.report.resolve() in {p.resolve() for p in
            (args.story, args.timing, args.video, args.baseline) if p}:
        parser.error("Use a distinct output report path")
    scenes = runtime_scenes(read_story(args.story), args.video, args.timing, args.fps)
    if args.scene is not None:
        if not 1 <= args.scene <= len(scenes):
            parser.error("Scene outside story")
        scenes = [scenes[args.scene-1]]
    report = measure(scenes, args.width, args.height, args.fps, args.workers)
    report.update(story=str(args.story), scene=args.scene, paced=bool(args.video))
    if args.baseline:
        report["change_percent"] = compare(json.loads(args.baseline.read_text(encoding="utf-8")), report)
    result = json.dumps(report, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(result+"\n", encoding="utf-8")
    print(result)


if __name__ == "__main__":
    main()
