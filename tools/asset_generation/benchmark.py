"""Isolated CPU-only asset experiment. Outputs are drafts, never registered."""
import argparse
import json
import os
import platform
import re
import time
from pathlib import Path

MODEL = "OpenVINO/LCM_Dreamshaper_v7-int8-ov"
REVISION = "340a03e5488f36f7f222e6efa29819850ad7e4be"
STEPS = 4
ROOT = Path(__file__).resolve().parents[2]
CASES = Path(__file__).with_name("cases.json")


def read_cases(path):
    cases = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(cases, list) or not 1 <= len(cases) <= 6:
        raise ValueError("Expected 1–6 benchmark cases")
    ids = set()
    for case in cases:
        if not isinstance(case, dict) or set(case) != {
            "id", "kind", "width", "height", "seed", "prompt"
        }:
            raise ValueError("Invalid case fields")
        name = case["id"]
        if not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,47}", name) or name in ids:
            raise ValueError("Invalid or repeated asset ID")
        ids.add(name)
        if case["kind"] not in ("character", "background"):
            raise ValueError("Invalid kind")
        if any(type(case[k]) is not int or not 256 <= case[k] <= 768 or case[k] % 64
               for k in ("width", "height")):
            raise ValueError("Dimensions must be 256–768, multiples of 64")
        if type(case["seed"]) is not int or not 0 <= case["seed"] < 2**32:
            raise ValueError("Invalid seed")
        if not isinstance(case["prompt"], str) or not 1 <= len(case["prompt"].strip()) <= 1000:
            raise ValueError("Invalid prompt")
    return cases


def new_output(name):
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", name):
        raise ValueError("Invalid run name")
    parent = ROOT / "output" / "asset-prototype"
    if parent.resolve() != parent:
        raise ValueError("Output directory must not be a symlink")
    directory = parent / name
    directory.mkdir(parents=True, exist_ok=False)
    return directory


def peak_rss_mib():
    # ru_maxrss uses KiB on Linux (the CI target), bytes on macOS.
    try:
        import resource
    except ImportError:
        return None
    value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return round(value / (1024**2 if platform.system() == "Darwin" else 1024), 1)


def write_report(directory, report):
    tmp = directory / "benchmark.json.tmp"
    tmp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(directory / "benchmark.json")


def run(cases, directory, load_model, create_pipeline, generate):
    """Injectable I/O boundary for offline tests; production uses OpenVINO below."""
    report = {
        "model": MODEL, "revision": REVISION, "device": "CPU", "steps": STEPS,
        "status": "running", "review_status": "draft", "registered": False,
        "platform": platform.platform(), "logical_cpus": os.cpu_count(),
        "images": [],
    }
    started = time.perf_counter()
    try:
        tick = time.perf_counter()
        model_path = load_model()
        report["model_resolution_seconds"] = round(time.perf_counter() - tick, 3)
        tick = time.perf_counter()
        pipeline = create_pipeline(model_path)
        report["pipeline_load_seconds"] = round(time.perf_counter() - tick, 3)
        for case in cases:
            tick = time.perf_counter()
            image = generate(pipeline, case)
            elapsed = time.perf_counter() - tick
            if image.size != (case["width"], case["height"]):
                raise ValueError(f"{case['id']}: wrong dimensions")
            image = image.convert("RGB")
            if all(low == high for low, high in image.getextrema()):
                raise ValueError(f"{case['id']}: blank image")
            filename = case["id"] + ".png"
            image.save(directory / filename)
            report["images"].append({
                **case, "file": filename, "inference_seconds": round(elapsed, 3),
                "peak_process_rss_mib": peak_rss_mib(), "review_status": "draft",
            })
            write_report(directory, report)
            print(f"{filename}: {elapsed:.2f}s; draft", flush=True)
        report["status"] = "completed"
    except Exception as error:
        report["status"] = "failed"
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        report["total_seconds"] = round(time.perf_counter() - started, 3)
        report["peak_process_rss_mib"] = peak_rss_mib()
        write_report(directory, report)
    return report


def download_model(offline):
    from huggingface_hub import snapshot_download
    return snapshot_download(
        MODEL, revision=REVISION, local_files_only=offline,
        cache_dir=str(ROOT / "models" / "hf" / "hub"),
        max_workers=2,
    )


def create_pipeline(model_path):
    import openvino_genai
    return openvino_genai.Text2ImagePipeline(str(model_path), "CPU")


def generate(pipeline, case):
    import openvino_genai
    from PIL import Image
    result = pipeline.generate(
        case["prompt"], width=case["width"], height=case["height"],
        num_inference_steps=STEPS, num_images_per_prompt=1,
        generator=openvino_genai.CppStdGenerator(case["seed"]),
    )
    return Image.fromarray(result.data[0])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-name", default="manual")
    parser.add_argument("--cases", type=Path, default=CASES)
    parser.add_argument("--offline", action="store_true", help="Require cached model revision")
    args = parser.parse_args()
    cases = read_cases(args.cases)
    directory = new_output(args.run_name)
    print(f"Draft output: {directory}", flush=True)
    run(cases, directory, lambda: download_model(args.offline), create_pipeline, generate)


if __name__ == "__main__":
    main()
