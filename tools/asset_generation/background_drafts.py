"""Data-driven CPU background drafts; never edit production assets or registry."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image
from cartoon.catalog.asset_registry import AssetRegistry
from tools.asset_generation import benchmark as cpu

ROOT = cpu.ROOT
REQUESTS = ROOT / "asset_requests" / "backgrounds"
CACHE = ROOT / "models" / "background-drafts"
OUTPUT = ROOT / "output" / "background-drafts"
CONTRACT = "background-draft-v1"
WIDTH, HEIGHT = 768, 448
CROP_HEIGHT = 432


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_request(path):
    path = Path(path)
    request = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(request, dict) or set(request) != {"id", "description", "prompt", "seed"}:
        raise ValueError("Expected id, description, prompt, seed only")
    name = request["id"]
    if not isinstance(name, str) or not re.fullmatch(r"bg_[a-z][a-z0-9_]{0,44}", name):
        raise ValueError("Invalid background ID")
    if path.stem != name or path.suffix != ".json":
        raise ValueError("Request filename must match ID")
    for field, limit in (("description", 200), ("prompt", 1000)):
        value = request[field]
        if not isinstance(value, str) or not value.strip() or len(value) > limit:
            raise ValueError(f"Invalid {field}")
    if type(request["seed"]) is not int or not 0 <= request["seed"] < 2**32:
        raise ValueError("Invalid seed")
    return request


def fingerprint(request):
    identity = {
        "contract": CONTRACT, "request": request, "model": cpu.MODEL,
        "revision": cpu.REVISION, "steps": cpu.STEPS, "size": [WIDTH, HEIGHT],
        "runtime": digest(Path(cpu.__file__).with_name("requirements.txt").read_bytes()),
    }
    return digest(json.dumps(identity, ensure_ascii=False, sort_keys=True,
                             separators=(",", ":")).encode("utf-8"))


def registry_state(request, registry):
    entry = registry.resolve(request["id"])
    if entry is None:
        return "missing"
    if (entry["id"] == request["id"] and entry["type"] == "background"
            and registry.inspect(request["id"])["status"] == "ready"):
        return "approved"
    raise ValueError(f"{request['id']}: existing ID or alias is not a ready background; manual review required")


def plan(directory=REQUESTS, registry=None):
    registry = registry if registry is not None else AssetRegistry()
    paths = sorted(Path(directory).glob("*.json"))
    if len(paths) > 12:
        raise ValueError("At most 12 requests per workflow")
    jobs, skipped = [], []
    for path in paths:
        request = read_request(path)
        if registry_state(request, registry) == "approved":
            skipped.append(request["id"])
        else:
            jobs.append({"id": request["id"], "key": fingerprint(request)})
    return jobs, skipped


def verify_draft(directory, request, key):
    directory = Path(directory)
    meta = json.loads((directory / "draft.json").read_text(encoding="utf-8"))
    if (meta.get("fingerprint") != key or meta.get("request") != request
            or meta.get("review_status") != "draft" or meta.get("registered") is not False):
        raise ValueError("Cache manifest does not match this draft")
    raw = directory / "raw.png"
    if digest(raw.read_bytes()) != meta.get("image_sha256"):
        raise ValueError("Cached draft hash mismatch")
    with Image.open(raw) as image:
        image.load()
        if image.format != "PNG" or image.mode != "RGB" or image.size != (WIDTH, HEIGHT):
            raise ValueError("Invalid cached draft image")
        if all(lo == hi for lo, hi in image.getextrema()):
            raise ValueError("Blank draft")
    report_bytes = (directory / "benchmark.json").read_bytes()
    if digest(report_bytes) != meta.get("benchmark_sha256"):
        raise ValueError("Cached benchmark hash mismatch")
    report = json.loads(report_bytes)
    if (report.get("status") != "completed" or report.get("revision") != cpu.REVISION
            or report.get("model") != cpu.MODEL or report.get("registered") is not False
            or report.get("steps") != cpu.STEPS
            or len(report.get("images", [])) != 1):
        raise ValueError("Invalid cached benchmark report")
    expected = {"id": request["id"], "kind": "background", "prompt": request["prompt"],
                "seed": request["seed"], "width": WIDTH, "height": HEIGHT}
    if any(report["images"][0].get(k) != v for k, v in expected.items()):
        raise ValueError("Cached benchmark case mismatch")
    return meta


def generate_draft(request, directory):
    case = {k: request[k] for k in ("id", "prompt", "seed")}
    case.update(kind="background", width=WIDTH, height=HEIGHT)
    cpu.run([case], directory, lambda: cpu.download_model(False),
            cpu.create_pipeline, cpu.generate)
    (directory / f"{request['id']}.png").rename(directory / "raw.png")


def ensure_draft(request, key, cache_root=CACHE, generate=generate_draft, cache_only=False):
    if key != fingerprint(request):
        raise ValueError("Unexpected background fingerprint")
    cache_root = Path(cache_root)
    destination = cache_root / key
    if destination.exists():
        verify_draft(destination, request, key)
        return destination, True
    if cache_only:
        raise FileNotFoundError("Draft cache was not restored")
    cache_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="draft-", dir=cache_root) as temporary:
        staging = Path(temporary)
        generate(request, staging)
        meta = {"fingerprint": key, "request": request,
                "review_status": "draft", "registered": False,
                "image_sha256": digest((staging / "raw.png").read_bytes()),
                "benchmark_sha256": digest((staging / "benchmark.json").read_bytes())}
        (staging / "draft.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
                                          encoding="utf-8")
        verify_draft(staging, request, key)
        # Single job per key. Rename only a fully checked draft directory.
        staging.rename(destination)
    return destination, False


def export_draft(directory, request, key, cached, output_root=OUTPUT):
    meta = verify_draft(directory, request, key)
    output = Path(output_root) / request["id"]
    output.mkdir(parents=True, exist_ok=False)
    for filename in ("raw.png", "draft.json", "benchmark.json"):
        shutil.copyfile(directory / filename, output / filename)
    # Preserve the art's proportions; center crop 8 pixels from top/bottom.
    with Image.open(output / "raw.png") as image:
        top = (HEIGHT - CROP_HEIGHT) // 2
        image.crop((0, top, WIDTH, top + CROP_HEIGHT)).save(output / "background.png")
    meta.update(cache_hit=cached, crop=[0, top, WIDTH, top + CROP_HEIGHT],
                preview_sha256=digest((output / "background.png").read_bytes()),
                geometry_status="unreviewed", production_approved=False)
    (output / "review.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")
    return output


def preview(output, root=ROOT):
    """Strict existing renderer in a temporary standalone copy, no source writes."""
    output = Path(output).resolve()
    review = json.loads((output / "review.json").read_text(encoding="utf-8"))
    request = review["request"]
    key = fingerprint(request)
    verify_draft(output, request, key)
    image = output / "background.png"
    if digest(image.read_bytes()) != review["preview_sha256"]:
        raise ValueError("Preview crop changed")
    with Image.open(image) as plate:
        if plate.size != (WIDTH, CROP_HEIGHT):
            raise ValueError("Incorrect preview crop")
    render_sandbox_preview(output, request, image, root)
    review["preview_rendered"] = True
    review["geometry_status"] = "human_review_required"
    (output / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2) + "\n",
                                       encoding="utf-8")


def render_sandbox_preview(output, request, image, root=ROOT, walk=None):
    """Render a review-only plate using the real engine in a disposable project."""
    output = Path(output).resolve()
    image = Path(image).resolve()
    walk = walk or {"from_x": .16, "to_x": .78, "ground_y": .90, "height": .36}
    source = AssetRegistry(root / "assetRegistry.json", root / "assets")
    if registry_state(request, source) != "missing":
        raise ValueError("Do not overwrite a registered background")
    with tempfile.TemporaryDirectory(prefix="background-review-") as temp:
        sandbox = Path(temp)
        for folder in ("cartoon", "assets"):
            shutil.copytree(root / folder, sandbox / folder,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        for filename in ("assetRegistry.json", "render.py", "channel.config.json"):
            shutil.copyfile(root / filename, sandbox / filename)
        rel = f"backgrounds/generated_preview/{request['id']}.png"
        target = sandbox / "assets" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(image, target)
        manifest = json.loads((sandbox / "assetRegistry.json").read_text(encoding="utf-8"))
        # Approved ONLY in discarded sandbox to exercise strict real preflight.
        manifest["assets"].append({
            "id": request["id"], "type": "background", "group": "generated_preview",
            "description": request["description"], "source": "openvino_draft",
            "status": "approved", "renderer": "background", "file": rel,
            "art_sha256": digest(image.read_bytes()),
        })
        (sandbox / "assetRegistry.json").write_text(json.dumps(manifest, ensure_ascii=False),
                                                    encoding="utf-8")
        story = {
            "title": "Background draft — visual geometry check", "version": "0.6.0",
            "settings": {"pacing": {"timing": "fixed"}},
            "scenes": [{
                "background": request["id"], "duration": 6,
                "actors": [
                    {"asset": "char_kisan", "id": "walker", "x": walk["from_x"], "y": walk["ground_y"],
                     "height": walk["height"], "facing": "right", "action": "walk",
                     "character_view": "side", "walk_quality": "grounded",
                     "walk_path": {"points": [[walk["from_x"],walk["ground_y"],walk["height"]],
                                             [walk["to_x"],walk["ground_y"],walk["height"]]],
                                   "start": .05, "end": .95}},
                ],
            }],
        }
        story_path = sandbox / "preview.json"
        story_path.write_text(json.dumps(story, ensure_ascii=False), encoding="utf-8")
        shutil.copyfile(story_path, output / "preview-story.json")
        subprocess.run([sys.executable, "render.py", str(story_path), "--silent",
                        "--width", "768", "--height", "432", "--fps", "12",
                        "--workers", "1", "--output", str(output / "preview.mp4")],
                       cwd=sandbox, check=True)
    # Sampling is evidence for human review, not automated geometry approval.
    for i, seconds in enumerate((.5, 3, 5.5), 1):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(seconds),
                        "-i", str(output / "preview.mp4"), "-frames:v", "1",
                        str(output / f"frame-{i}.png")], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    planning = sub.add_parser("plan")
    planning.add_argument("--github-output", type=Path)
    for name in ("generate", "verify-cache", "preview"):
        command = sub.add_parser(name)
        command.add_argument("--id", required=True)
        command.add_argument("--key", required=True)
        if name == "generate":
            command.add_argument("--cache-only", action="store_true")
    args = parser.parse_args()
    if args.command == "plan":
        jobs, skipped = plan()
        matrix = json.dumps({"include": jobs}, separators=(",", ":"))
        print(f"Missing: {matrix}; already approved: {skipped}")
        if args.github_output:
            with args.github_output.open("a", encoding="utf-8") as file:
                file.write(f"matrix={matrix}\nhas_work={str(bool(jobs)).lower()}\n")
        return
    if not re.fullmatch(r"bg_[a-z][a-z0-9_]{0,44}", args.id):
        raise ValueError("Invalid background ID")
    request = read_request(REQUESTS / f"{args.id}.json")
    if args.key != fingerprint(request):
        raise ValueError("Request fingerprint changed")
    if registry_state(request, AssetRegistry()) != "missing":
        raise ValueError("Asset is already registered")
    if args.command == "preview":
        preview(OUTPUT / args.id)
    else:
        directory, cached = ensure_draft(request, args.key,
            cache_only=args.command == "verify-cache" or args.cache_only)
        print(f"{args.id}: {'cache hit' if cached else 'generated draft'}", flush=True)
        if args.command == "generate":
            export_draft(directory, request, args.key, cached)


if __name__ == "__main__":
    main()
