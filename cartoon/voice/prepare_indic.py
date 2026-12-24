"""Download only the official Hindi model release, keep checkpoints out of Git."""
import argparse
import hashlib
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from cartoon.voice.voice import DEFAULT_MODEL_DIR, MODEL_FILES, missing_files

URL = "https://github.com/AI4Bharat/Indic-TTS/releases/download/v1-checkpoints-release/hi.zip"
RELEASE_SIZE = 1519601621
RELEASE_SHA256 = "97837585b45ebe9454845fe98004a01f8311692016ec5b14bfbc046bda6b1203"

def prepare(root, archive=None):
    root = Path(root).resolve()
    if not missing_files(root):
        print(f"Indic-TTS checkpoints already present: {root}")
        return
    root.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root.parent) as temp:
        temp = Path(temp)
        if archive is None:
            archive = temp / "hi.zip"
            subprocess.run(["curl", "--fail", "--location", "--retry", "3", "--connect-timeout", "30", "--output", str(archive), URL], check=True)
            if archive.stat().st_size != RELEASE_SIZE:
                raise RuntimeError("Official Hindi ZIP size mismatch; refusing incomplete download")
            with archive.open("rb") as stream:
                digest=hashlib.file_digest(stream,"sha256").hexdigest()
            if digest != RELEASE_SHA256:
                raise RuntimeError("Official Hindi ZIP checksum mismatch; refusing checkpoint")
        with zipfile.ZipFile(archive) as z:
            # Extract a fixed allowlist, not arbitrary paths from the archive.
            for relative in MODEL_FILES:
                matches = [x for x in z.infolist() if not x.is_dir() and (x.filename == relative or x.filename.endswith("/"+relative))]
                if len(matches) != 1 or matches[0].file_size <= 0:
                    raise RuntimeError(f"Invalid/missing Hindī checkpoint entry: {relative}")
                dest = temp / "checkpoint" / relative
                dest.parent.mkdir(parents=True, exist_ok=True)
                with z.open(matches[0]) as src, dest.open("wb") as out:
                    shutil.copyfileobj(src, out, 1024*1024)
        for relative in MODEL_FILES:
            dest = root / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            (temp / "checkpoint" / relative).replace(dest)
    print(f"Prepared AI4Bharat Hindi model: {root}")

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model-dir", type=Path, default=DEFAULT_MODEL_DIR)
    p.add_argument("--archive", type=Path, help="Use a previously downloaded official hi.zip")
    a = p.parse_args()
    prepare(a.model_dir, a.archive)
