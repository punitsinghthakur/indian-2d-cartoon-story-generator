# Indian 2D Cartoon Story Generator
**Development milestone 0.1.0 — early pose-based prototype; not production-ready V1.0.0.**

Original painted background art and distinct flat Indian cartoon sprites. CPU/Pillow/FFmpeg only; no paid API, no 3D models. Four environments, three human characters and three animals/birds. Farmer has idle, gesture and stride poses. Sprites have transparent backgrounds. This prototype uses pose swapping and translation, not a full skeletal rig or true lip sync.

## Run
Install Python 3.12, FFmpeg, espeak-ng (Hindi voice, preliminary robotic fallback). Run:
```sh
pip install -r requirements.txt
python -m unittest discover -s tests -v
python render.py scripts/gaon-ki-neki.json --output output/cartoon.mp4
```
Use `--silent` for visual-only rendering; native recorded Hindi WAV can be supplied as speech.audio (relative to the script directory). GitHub Actions renders 1080p/30 fps MP4 and QA metadata. The internal raster is 960x540 upscaled to target output. Start by running a workflow or adding a JSON file in scripts on main.

## Script
Each scene specifies background, duration in seconds, actors, camera and speech. Actor x/y refer to center of feet, measured as fractions of screen width/height. Height is normalized. Actions: idle, walk, talk, gesture, nod, fly. Optional start, end_x and move_seconds schedule motion; facing is left/right. Speech has start, end and text and optional recorded audio. Lines that do not fit their allotted interval are rejected rather than cut. See sample script.

## Art and roadmap
Artwork generated specifically for this project, not copied from the source reference videos. No external assets. Original reference videos are not committed. Next: richer high-resolution backgrounds and genuinely articulated multi-view rigs, proper walk cycles, Hindi neural voice, phoneme-based lip sync, transitions, prop interaction, scenes with dialogue and improved camera/occlusion. Preserve the main branch and future versioned releases; initial prototype is still below production target.
