# Indian 2D Cartoon Story Generator

**Development milestone 0.1.1 — Indic-TTS Hindi voice integration with the existing pose-based prototype. Not production-ready V1.0.0.**

Original painted environments and flat cartoon sprites. CPU/Pillow/FFmpeg, no paid API and no 3D models. Four environments, three human characters and three animals/birds. Farmer has idle, gesture and stride poses. This prototype uses pose swapping and translation, not a full skeletal rig or true lip sync.

## Voice: AI4Bharat Indic-TTS (default)

The official Hindi FastPitch + HiFi-GAN checkpoint is downloaded once from https://github.com/AI4Bharat/Indic-TTS/releases/tag/v1-checkpoints-release (hi.zip, 1.52 GB decimal/1.42 GiB). It stays outside Git in models/v1/hi and is cached in Actions. No cloud TTS API/token. CPU inference may be slow. Both `male` and `female` speakers are supported by the upstream Hindi model. Only use trusted official checkpoints.

### Local install (Python 3.11)

Install FFmpeg, curl and Python 3.11. Then in this repository:

```sh
python -m venv .venv
# Activate .venv using your shell (Windows: .venv\Scripts\activate)
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.5.1 torchaudio==2.5.1
python -m pip install -r requirements-indic.txt
python prepare_indic.py
python -m unittest discover -s tests -v
python render.py scripts/gaon-ki-neki.json --output output/cartoon.mp4 --narration-out output/narration.wav
```

If the Hindi archive was downloaded manually, use `python prepare_indic.py --archive PATH_TO_HI_ZIP`. Use `--model-dir` on both commands to change the checkpoint folder. eSpeak-NG is available only by explicitly selecting `--voice espeak`; `--silent` is visual-only and does not require any voice model. Recorded WAV can be supplied as speech.audio (relative to the script directory), which takes precedence over synthesis. The renderer does not silently substitute another engine if Indic-TTS fails.

## GitHub Actions

Run "Render 2D cartoon" with the desired JSON filename. Voice defaults to indic; select espeak or silent only if needed. The workflow runs CPU inference, unit tests, and renders a 1080p/30 fps MP4 plus narration.wav and QA metadata. The internal raster is 960x540 upscaled to target output. No model weights are committed. GitHub Actions runner, cache, and download quotas still apply.

## Script

Each scene has background, duration, actors, camera and speech. Actor x/y are normalized center-of-feet position; height is normalized. Actions: idle, walk, talk, gesture, nod, fly. Optional start, end_x and move_seconds schedule movement; facing is left/right. Speech has start, end, text, optional speaker (male/female; default male) and optional recorded audio. Short overlong Indic lines may use bounded pitch-preserving tempo adjustment; long lines fail with instructions to lengthen their interval, never cut narration. Use Devanagari Hindi text; write numbers as words for better pronunciation.

## Roadmap

Original artwork generated specifically for this project. Reference video files are not committed. Next: fuller articulated multi-view rigs, proper walk cycles, verification of native Hindi narration quality, phoneme-based lip sync, transitions, prop interaction and better occlusion. Keep main branch and previous commit snapshots intact.
