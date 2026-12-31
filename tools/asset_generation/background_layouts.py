"""Hash-pinned background assembly for reviewed locations; never promote drafts."""
import argparse
import json
import math
import re
from pathlib import Path

from PIL import Image, ImageChops
from cartoon.catalog.asset_registry import AssetRegistry
from tools.asset_generation import background_drafts as drafts

ROOT = drafts.ROOT
LAYOUTS = ROOT / "asset_requests" / "background_layouts"
LANDMARKS = LAYOUTS / "landmarks"
OUTPUT = ROOT / "output" / "background-layouts"
WIDTH, HEIGHT = drafts.WIDTH, drafts.CROP_HEIGHT
CONTRACT = "background-layout-v1"
ID = re.compile(r"bg_[a-z][a-z0-9_]{0,44}")
SHA = re.compile(r"[0-9a-f]{64}")


def expect_keys(data, keys, message):
    if not isinstance(data, dict) or set(data) != set(keys):
        raise ValueError(message)


def sha(value):
    return isinstance(value, str) and bool(SHA.fullmatch(value))


def read_layout(path):
    path = Path(path)
    spec = json.loads(path.read_text(encoding="utf-8"))
    expect_keys(spec, ("id", "description", "source", "landmarks", "walk"),
                "Invalid layout fields")
    if not isinstance(spec["id"], str) or not ID.fullmatch(spec["id"]) or path.stem != spec["id"]:
        raise ValueError("Invalid layout ID/filename")
    if not isinstance(spec["description"], str) or not 1 <= len(spec["description"].strip()) <= 200:
        raise ValueError("Invalid layout description")
    source = spec["source"]
    expect_keys(source, ("request_id", "run_id", "artifact_name", "fingerprint", "sha256"),
                "Invalid source fields")
    if (not isinstance(source["request_id"], str) or not ID.fullmatch(source["request_id"])
            or spec["id"] == source["request_id"]
            or type(source["run_id"]) is not int or source["run_id"] <= 0
            or not isinstance(source["artifact_name"], str)
            or not re.fullmatch(
                rf"background-draft-{source['request_id']}-{source['run_id']}-[1-9][0-9]*",
                source["artifact_name"])
            or not sha(source["fingerprint"]) or not sha(source["sha256"])):
        raise ValueError("Invalid or unpinned source artifact")
    layers = spec["landmarks"]
    if not isinstance(layers, list) or not 1 <= len(layers) <= 12:
        raise ValueError("Expected 1–12 landmarks")
    seen, boxes = set(), []
    walk = spec["walk"]
    expect_keys(walk, ("from_x", "to_x", "ground_y", "height"), "Invalid walk fields")
    if any(type(v) not in (int, float) or not math.isfinite(v) or not 0 < v < 1
           for v in walk.values()):
        raise ValueError("Invalid walk geometry")
    if not .08 <= walk["from_x"] < walk["to_x"] <= .92 or not .20 <= walk["height"] <= .60 or not .65 <= walk["ground_y"] <= .95:
        raise ValueError("Walk outside review bounds")
    for layer in layers:
        expect_keys(layer, ("id", "file", "sha256", "box", "purpose"), "Invalid landmark fields")
        name = layer["id"]
        if (not isinstance(name, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", name)
                or name in seen):
            raise ValueError("Invalid or duplicate landmark ID")
        seen.add(name)
        if (not isinstance(layer["file"], str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,47}\.png", layer["file"])
                or not sha(layer["sha256"])):
            raise ValueError("Invalid or unpinned landmark file")
        if not isinstance(layer["purpose"], str) or not 1 <= len(layer["purpose"].strip()) <= 200:
            raise ValueError("Missing landmark purpose")
        box = layer["box"]
        if not isinstance(box, list) or len(box) != 4 or any(type(v) is not int for v in box):
            raise ValueError("Invalid landmark box")
        x, y, w, h = box
        if not (0 <= x < WIDTH and 0 <= y < HEIGHT and 12 <= w <= WIDTH // 2
                and 12 <= h <= HEIGHT // 2 and x + w <= WIDTH and y + h <= HEIGHT):
            raise ValueError("Landmark outside canvas or size bounds")
        if y + h > int(walk["ground_y"] * HEIGHT) - 8:
            raise ValueError("Landmark extends into walking ground line")
        if any(x < bx+bw and x+w > bx and y < by+bh and y+h > by
               for bx,by,bw,bh in boxes):
            raise ValueError("Landmark boxes overlap")
        boxes.append(box)
    return spec


def plan(directory=LAYOUTS, registry=None):
    registry = registry if registry is not None else AssetRegistry()
    paths = sorted(Path(directory).glob("*.json"))
    if len(paths) > 12:
        raise ValueError("At most 12 layout requests per workflow")
    jobs = []
    for path in paths:
        spec = read_layout(path)
        if drafts.registry_state(spec, registry) == "missing":
            jobs.append({"id": spec["id"], "run_id": str(spec["source"]["run_id"]),
                         "artifact_name": spec["source"]["artifact_name"]})
    return jobs


def verified_source(spec, directory, requests=drafts.REQUESTS):
    source = spec["source"]
    directory = Path(directory)
    request = drafts.read_request(Path(requests) / f"{source['request_id']}.json")
    if drafts.fingerprint(request) != source["fingerprint"]:
        raise ValueError("Source request fingerprint drift")
    drafts.verify_draft(directory, request, source["fingerprint"])
    review = json.loads((directory / "review.json").read_text(encoding="utf-8"))
    base = directory / "background.png"
    if (review.get("preview_sha256") != source["sha256"]
            or drafts.digest(base.read_bytes()) != source["sha256"]
            or review.get("registered") is not False):
        raise ValueError("Source plate hash mismatch")
    with Image.open(base) as image, Image.open(directory / "raw.png") as raw:
        image.load()
        if image.format != "PNG" or image.mode != "RGB" or image.size != (WIDTH, HEIGHT):
            raise ValueError("Invalid source plate")
        top = (drafts.HEIGHT - HEIGHT) // 2
        if ImageChops.difference(image, raw.crop((0, top, WIDTH, top + HEIGHT))).getbbox():
            raise ValueError("Source crop not derived from raw")
        return image.copy()


def compose_image(base, spec, landmark_root=LANDMARKS):
    """Exact data-defined layers, no diffusion inference. Verify each visible change."""
    if base.mode != "RGB" or base.size != (WIDTH, HEIGHT):
        raise ValueError("Invalid base canvas")
    plate = base.convert("RGBA")
    evidence = []
    for layer in spec["landmarks"]:
        path = Path(landmark_root) / layer["file"]
        if path.is_symlink() or path.resolve().parent != Path(landmark_root).resolve():
            raise ValueError("Unsafe landmark path")
        if path.stat().st_size > 4_000_000 or drafts.digest(path.read_bytes()) != layer["sha256"]:
            raise ValueError("Landmark hash or size mismatch")
        with Image.open(path) as opened:
            if opened.format != "PNG" or opened.mode != "RGBA" or not 16 <= opened.width <= 2048 or not 16 <= opened.height <= 2048:
                raise ValueError("Landmark must be bounded RGBA PNG")
            opened.load()
            if opened.getchannel("A").getextrema()[0] != 0:
                raise ValueError("Landmark must have transparent margins")
            x, y, w, h = layer["box"]
            # Exact aspect preserved within the authored integer placement.
            if abs(opened.width / opened.height - w / h) > .05:
                raise ValueError("Landmark aspect distortion")
            sprite = opened.resize((w, h), Image.Resampling.LANCZOS)
        alpha = sprite.getchannel("A")
        if alpha.getextrema()[1] < 128:
            raise ValueError("Landmark not visibly opaque")
        before = plate.crop((x, y, x+w, y+h)).convert("RGB")
        plate.alpha_composite(sprite, (x, y))
        after = plate.crop((x, y, x+w, y+h)).convert("RGB")
        red, green, blue = ImageChops.difference(before, after).split()
        changed = w*h - ImageChops.lighter(ImageChops.lighter(red, green), blue).histogram()[0]
        if changed < max(20, int(w*h*.08)):
            raise ValueError("Landmark did not visibly change plate")
        evidence.append({"id": layer["id"], "box": layer["box"], "purpose": layer["purpose"],
                         "sha256": layer["sha256"], "changed_pixels": changed})
    composed = plate.convert("RGB")
    delta = ImageChops.difference(base, composed)
    # The only changed pixels must be exactly within the specified regions.
    for x,y,w,h in (layer["box"] for layer in spec["landmarks"]):
        delta.paste((0,0,0), (x,y,x+w,y+h))
    if delta.getbbox():
        raise ValueError("Unexpected pixel change outside landmarks")
    return composed, evidence


def assemble(spec, source_dir, output_root=OUTPUT, root=ROOT):
    registry = AssetRegistry(root / "assetRegistry.json", root / "assets")
    if drafts.registry_state(spec, registry) != "missing":
        raise ValueError("Do not replace an approved background")
    base = verified_source(spec, source_dir, root / "asset_requests" / "backgrounds")
    composed, evidence = compose_image(base, spec, root / "asset_requests" / "background_layouts" / "landmarks")
    output = Path(output_root) / spec["id"]
    output.mkdir(parents=True, exist_ok=False)
    image = output / "background.png"
    composed.save(image)
    image_sha = drafts.digest(image.read_bytes())
    review = {
        "contract": CONTRACT, "id": spec["id"], "source": spec["source"],
        "layout_sha256": drafts.digest(json.dumps(spec, sort_keys=True, ensure_ascii=False).encode()),
        "image_sha256": image_sha, "landmarks": evidence, "walk": spec["walk"],
        "registered": False, "production_approved": False,
        "geometry_status": "human_review_required", "review_status": "draft",
    }
    manifest = {"id": spec["id"], "type": "background", "group": "ai_reviewed",
                "description": spec["description"], "source": "openvino_composed_draft",
                "status": "planned", "renderer": "background",
                "file": f"backgrounds/ai_reviewed/{spec['id']}.png", "art_sha256": image_sha}
    (output / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    (output / "manifest-candidate.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    drafts.render_sandbox_preview(output, spec, image, root, spec["walk"])
    review["preview_rendered"] = True
    (output / "review.json").write_text(json.dumps(review, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("plan")
    p.add_argument("--github-output", type=Path)
    p = sub.add_parser("assemble")
    p.add_argument("--id", required=True)
    p.add_argument("--source-dir", required=True, type=Path)
    args = parser.parse_args()
    if args.command == "plan":
        jobs = plan()
        matrix = json.dumps({"include": jobs}, separators=(",", ":"))
        print(matrix)
        if args.github_output:
            with args.github_output.open("a", encoding="utf-8") as file:
                file.write(f"matrix={matrix}\nhas_work={str(bool(jobs)).lower()}\n")
        return
    if not ID.fullmatch(args.id):
        raise ValueError("Invalid layout ID")
    spec = read_layout(LAYOUTS / f"{args.id}.json")
    print(assemble(spec, args.source_dir))


if __name__ == "__main__":
    main()
