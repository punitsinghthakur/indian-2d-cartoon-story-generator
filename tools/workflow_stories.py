"""Select pushed stories once and share the manifest across workflow stages."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

DEFAULT = "purani-haveli-ka-raaz.json"
MANIFEST = Path("output/stories.json")


def changed_paths(before):
    """Compare the entire push. A new branch has no previous remote tip."""
    if not re.fullmatch("[0-9a-f]{40}", before):
        raise ValueError("Missing or invalid push base")
    if before == "0" * 40:
        # checkout fetches two levels. Compare the tip with its first parent
        # so a new branch does not render every story in the repository.
        parents = subprocess.check_output(["git", "rev-list", "--parents", "-1", "HEAD"]).split()
        before = parents[1].decode() if len(parents) > 1 else None
    elif subprocess.run(["git", "cat-file", "-e", before], stderr=subprocess.DEVNULL).returncode:
        subprocess.run(["git", "fetch", "--no-tags", "--depth=1", "origin", before], check=True)
    revisions = [before, "HEAD"] if before else ["--root", "HEAD"]
    raw = subprocess.check_output([
        "git", "diff-tree", "-r", "--no-commit-id", "--no-renames", "--name-only",
        "--diff-filter=AMT", "-z", *revisions, "--", "scripts/",
    ])
    return [p.decode("utf-8") for p in raw.split(b"\0") if p]


def select(event, requested="", before=""):
    if event == "workflow_dispatch":
        names = [requested]
    elif event == "push":
        changed = {p.split("/")[1] for p in changed_paths(before)
                   if p.startswith("scripts/") and p.count("/") == 1 and p.endswith((".txt", ".json"))}
        # When an author publishes both versions together the JSON contains
        # the directed shots. A later TXT-only edit must still use fresh text.
        names = sorted(name for name in changed
                       if not name.endswith(".txt") or name[:-4]+".json" not in changed)
        if not names:
            names = [DEFAULT]
    else:
        raise ValueError(f"Unexpected workflow event {event!r}")
    for name in names:
        path = Path("scripts") / name
        if (not name.endswith((".txt", ".json")) or ".." in name or "/" in name or "\\" in name
                or not name.isprintable() or path.is_symlink() or not path.is_file()):
            raise ValueError(f"Expected a story filename inside scripts/: {name!r}")
    return names


def jobs(names):
    for index, name in enumerate(names, 1):
        folder = MANIFEST.parent
        if len(names) > 1:
            folder /= f"story-{index:02d}"
        yield Path("scripts") / name, folder


def main(stage):
    if stage == "preflight":
        names = select(os.environ["GITHUB_EVENT_NAME"], os.getenv("STORY", ""), os.getenv("BEFORE", ""))
        MANIFEST.parent.mkdir(exist_ok=True)
        MANIFEST.write_text(json.dumps(names, ensure_ascii=False, indent=2), encoding="utf-8")
    elif stage == "render":
        names = json.loads(MANIFEST.read_text(encoding="utf-8"))
    else:
        raise ValueError("Expected preflight or render")

    for source, folder in jobs(names):
        folder.mkdir(exist_ok=True)
        video = folder / "cartoon.mp4"
        print(f"{stage}: {source} -> {video}", flush=True)
        command = [sys.executable, "render.py", str(source), "--output", str(video)]
        if stage == "preflight":
            if source.suffix == ".txt":
                subprocess.run([*command, "--plan-only"], check=True)
                source = video.with_suffix(".story.json")
            subprocess.run([sys.executable, "-m", "cartoon.catalog.asset_registry", "preflight",
                            str(source), "--report", str(folder / "asset-preflight.json"),
                            "--prompts", str(folder / "missing_assets_prompts.json")], check=True)
        else:
            command.extend(["--voice", os.environ["VOICE"], "--narration-out", str(folder / "narration.wav"),
                            "--voice-plan-out", str(folder / "voice-plan.json")])
            if os.getenv("SILENT") == "true":
                command.append("--silent")
            subprocess.run(command, check=True)
            with (folder / "qa.json").open("wb") as report:
                subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams",
                                "-of", "json", str(video)], stdout=report, check=True)


if __name__ == "__main__":
    main(sys.argv[1])
