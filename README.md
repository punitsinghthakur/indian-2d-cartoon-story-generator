# Indian 2D Cartoon Story Generator

**Development milestone 0.3.1 — shoulder/elbow alignment fix and mandatory raster joint quality gate. Not production-ready V1.0.0.**

Original painted environments and flat cartoon sprites. CPU/Pillow/FFmpeg, no paid API and no 3D models. Four environments, three human characters and three animals/birds. Farmer has idle, gesture and stride poses. V0.3.0 adds original-art layered 2D pose rigs, independent limbs and two-bone IK, timed character interactions, and an exact-audio reuse mode. The V0.2.0 mesh remains as a fallback for bird and idle animals. This is a partial 2D skeletal/cutout rig; it is not multi-view or phoneme-level lip sync.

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

Run "Render 2D cartoon" with the desired JSON filename. Voice defaults to auto → indictts unless the repository Actions variable VOICE_ENGINE explicitly selects a supported alternative. Select espeak or none only if needed. Old indic alias is accepted by CLI. The artifact includes voice-plan.json, documenting the resolved voices per scene. The workflow runs CPU inference, unit tests, and renders a 1080p/30 fps MP4 plus narration.wav and QA metadata. The internal raster is 960x540 upscaled to target output. No model weights are committed. GitHub Actions runner, cache, and download quotas still apply.

## Script

Each scene has background, duration, actors, camera and speech. Actor x/y are normalized center-of-feet position; height is normalized. Actions: idle, walk, talk, gesture, nod, fly, bend, pet. Optional start, end_x and move_seconds schedule movement; facing is left/right. Speech has start, end, text, optional speaker and optional recorded audio. See automatic voice configuration below. The default duration-driven scheduler uses actual synthesized line duration, removes prolonged silence without speeding up speech, and retimes the scene and its actions. Explicit fixed timing remains available. Use Devanagari Hindi text; write numbers as words for better pronunciation.

## Roadmap

Original artwork generated specifically for this project. Reference video files are not committed. Next: full multi-view rigs, precise foot locking and foot orientation, improved cutout seam artwork, phoneme-based lip sync, transitions, prop interaction and better occlusion. Keep main branch and previous commit snapshots intact.

## Automatic voice selection (ported from Sanatan V4.2.3)

The logic follows `fix/indictts-default-v4.2.3` in the separate Sanatan project (commit `07984fc9d691dbb85d30ffe810bc7093ba31d474`): default Hindi Indic-TTS engine, male narrator, character-derived gender, named/custom voice profiles, and explicit overrides. The 2D renderer stays independent and does not import Sanatan code or assets.

- Change the narrator and asset genders in `channel.config.json` once, or override them under `settings` in a story.
- Narration: omit speaker, or use `"speaker":"narrator"`.
- Dialogue: `"speaker":"woman"` or `"speaker":"auto","character":"woman"` automatically resolves the character's gender. Character must exist in that scene. Optional actor `id` and `gender` allow custom instances.
- Global/story `voiceProfiles` can map actor IDs or named profiles to `{"gender":"female","speaker":"female"}`. The latter speaker is the model's exact speaker name.
- A scene `voiceProfile` overrides narration only; a speech line `voiceProfile` overrides its resolved voice. Legacy male/female line speakers still work. Only Indic-TTS profile fields (gender, speaker) are implemented, not Edge/Piper/Parler settings.
- Voice engine precedence: explicit CLI/workflow selection > Actions variable/environment VOICE_ENGINE > indictts.
- Hindi punctuation is normalized as in Sanatan; official download size and release SHA-256 are checked. A wrong-gender voice is never substituted silently.

Example speech (same timing schema):
```json
[
  {"start":0,"end":5,"text":"एक दिन मोहन खेत गया।"},
  {"start":5,"end":10,"speaker":"woman","text":"मोहन, जल्दी घर आ जाना।"}
]
```

## V0.2.0 audio pacing and animation

`channel.config.json` sets automatic pacing for new and existing stories. Per-story `settings.pacing` can override:
- `timing: "auto"` uses measured speech length rather than authored time slots; `"fixed"` preserves authored slots and validates that speech fits.
- `dialogueGap: 0.24` seconds between consecutive lines.
- `maxSentencePause: 0.23` seconds: trims only prolonged low-energy runs, preserving short natural pauses and voiced audio.
- `sceneLead: 0.19`, `sceneTail: 0.19` seconds. A scene without speech retains its authored duration.
- Auto timing proportionally remaps action times and movement durations; an actor may use `"start_on":{"line":1,"edge":"end","offset":0.04}` for an exact relative speech cue. Frame-aligned scene durations keep audio/video in sync.
- `voice-plan.json` reports actual line start, end, gap, trimmed/removed seconds and final scene durations. The story may be shorter after dead air removal.

Continuous animation preserves the original art. Human legs/arms have alternating mesh zones, camera motion is eased, head/body motion and blinks are subtle, calf/cow legs and tail move, the bird has an independently animated wing, and speaking actors get an envelope-based mouth opening. This is an intermediate cutout/mesh technique: mouth cues are **not phoneme-level** and characters do not yet have independent reusable bone layers or fully natural 3D-like foot contact.


## V0.3.0 articulated animation and directed acting

- Original PNG/JPG assets are unmodified. `rigging.py` defines measured body-part masks and joint positions on the existing art: independent farmer arms/legs/head, calf/cow locomotion chains, woman's near-stationary body with a moving forearm and head, elder head gestures. Two-bone inverse kinematics and triangular skinning permit knee/elbow bends. This remains cutout-based; some limb overlaps/foot sliding and small mask seams can occur, and idle animals/bird use the previous raster animation.
- Walk phase depends on world travel distance relative to sprite height; the stance and lifted swing alternate. Fixed registration avoids shifting the whole actor as the arm extends. Speech activity drives mouth shapes; expressions support neutral/happy/concerned. No phoneme aligner is included.
- `beats` on an actor are optional. Each `at` is a fraction of scene duration (0–1) or a speech-relative cue. A beat lasts until the next beat or the scene end. `end_x` controls a walk/fly destination; subsequent beats hold that destination. Numeric offsets on line cues are seconds, not fractions.
- Example: a farmer walks to the calf during narration, then reaches toward it:
```json
{
  "asset": "farmer", "x": 0.20, "y": 0.89, "height": 0.49,
  "beats": [
    {"at": 0, "action": "walk", "end_x": 0.63},
    {"at": {"line": 2, "edge": "start"}, "action": "pet", "expression": "happy"}
  ]
}
```
- Prior speech settings and the Indic-TTS voice pipeline are unmodified. For an animation-only revision of the same narration, use the previous approved MP4 and its `voice-plan.json`:
```sh
python reuse_preview.py scripts/gaon-ki-neki.json old/cartoon.mp4 old/voice-plan.json output/visual-revision.mp4
```
The audio stream is copied with FFmpeg, preserving the voice and pacing exactly. This tool assumes unchanged speech text and scene order; line counts, durations and report intervals are checked, but semantic text equality is the caller's responsibility.
- Test suite: 26 tests, including articulation, pose registration, stance/swing, speech-relative acting, and reused timing. Previous stable snapshot: `1b19e6d38c0e4aee3b975644c0c36e56a85571d2`.


## V0.3.1 shoulder attachment and rig regression prevention

In V0.3.0, the farmer's shoulder offset was estimated separately from torso rotation; the incomplete walking-sprite sleeves could expose a jagged shoulder, especially when leaning or swinging an arm. V0.3.1 uses the actual torso parent transform for both shoulder pivots and a shared elbow pivot for the sleeve and original painted forearm/hand. An antialiased, palette-matched sleeve closes the previously obscured shoulder region. The underlying tunic/scarf, face, original hand artwork, other characters, backgrounds and voice timing remain unchanged.

Three automatic protections are now in place:
1. On every newly generated farmer pose, the renderer checks real alpha overlap between torso and sleeve, sleeve and elbow/forearm, and the original painted forearm and elbow socket. An invalid connection raises a descriptive error instead of silently exporting the broken pose.
2. Before rendering in GitHub Actions, `python rig_qa.py --report output/rig-qa.json` sweeps idle/walk/talk/gesture/nod/bend/pet at 12 animation phases and three intensities: 252 pose cases, 504 arm chains. It checks parent-relative shoulder anchors, bone lengths, joint alpha coverage, and the connected opaque component of each arm. The audit blocks the render on failure; the report is included in successful artifacts.
3. Regression unit tests intentionally displace the shoulder, introduce a transparent joint gap and floating pixels, and check left/right mirroring. These run alongside existing tests before model download/render.

For future character rigs: define joints in source art coordinates, transform child roots using `parent_point` with the exact parent's pivot/pose, ensure painted parts overlap at the joints, and use `require_joint_attachment`, `alpha_connected_fraction` and the pose audit pattern in `rig_qa.py` for each new articulated chain. Do not define an independent screen-space shoulder offset or rely only on a coincident numerical pivot. Extend the quality gate to new rigs before shipping; alpha checks cannot judge every possible visual defect (e.g. incorrect art, occlusion or natural hand posture). The current automated full sweep is for the farmer, not other character models.

V0.3.1 retains the approved V0.3.0 audio track in the visual comparison preview. Prior version snapshot: `5c396c9988f5512a52160a389e37ed5010f0f9f9`, plus runner fix `2bc3c8b0393f11617862f17371ab962472ad2e39`.
