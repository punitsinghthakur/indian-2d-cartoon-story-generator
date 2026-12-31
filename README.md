# Indian 2D Cartoon Story Generator

**Start with a directed story.** [हिंदी में AI प्रॉम्प्ट](docs/STORY_PROMPT_HI.md) and
[गाँव में पिशाच का साया](scripts/गाँव%20में%20पिशाच%20का%20साया.json)
show how to direct walking paths, night locations, props and a shadow apparition.

On push, the workflow picks added or modified `.txt` and `.json` stories directly
inside `scripts/`. If both versions of a story change in that push, JSON wins.
A new branch uses the tip commit compared with its first parent. Other pushes
use the full range and fall back to the original haveli demo if no story changed.
**Run workflow** still accepts a single filename with the extension.
The `indian-cartoon-preview` artifact includes `stories.json` in render order.
One story produces `cartoon.mp4`. Multiple stories use `story-01/cartoon.mp4`,
`story-02/cartoon.mp4` and so on. They share one QA run and all must pass preflight.

## Quick start (V0.6.0): Hindi story text to MP4

A new story needs no new code. Example:
[`scripts/mele-ka-din.txt`](scripts/mele-ka-din.txt) has 6 scenes and runs about a minute.

1. **Write the story** as plain Hindi text in `scripts/`:
   - one sentence per line;
   - `नाम: संवाद` for dialogue;
   - `[जगह]` (for example `[रसोई]`, `[मेला]`, `[रात]`) to start a new place;
   - `बिट्टू नाम का एक लड़का` to name a character.

   Narration such as `दादी चारपाई पर बैठी थी`, `बिट्टू ने पानी पिया`,
   `मुनिया रो रही थी` or `बारिश होने लगी` becomes sitting, drinking with a
   glass, a sad face or rain.
2. **Check the plan**, without a voice model:

   ```sh
   python render.py scripts/mele-ka-din.txt --output output/mele.mp4 --plan-only
   ```

   This writes `output/mele.story.json` (editable) and `output/mele.plan.json`
   (review notes and the asset check). A note such as "namaste unavailable"
   means that character's art cannot do that action; the scene still renders.
3. **Render** with the Hindi voice:
   - locally with Indic-TTS installed: run the same command without `--plan-only`;
   - or on GitHub: **Actions → Render 2D cartoon → Run workflow**, with story
     `mele-ka-din.txt`. The MP4 comes in the `indian-cartoon-preview` artifact.
4. **To change a choice**, reword the sentence, or edit the story JSON and
   render the JSON instead.

[STORY_JSON_GUIDE.md](STORY_JSON_GUIDE.md#hindi-text-input-v057) lists what the
planner understands and what it leaves out.

**Hindi paragraphs (V0.6.5)** can mix narration and dialogue in a single
paragraph. See [पहली बूँद](scripts/pehli-boond.txt). The planner recognizes
speaker tags before and after a quote, for example `पायल ने दादी से पूछा, “कब?”`
and `“अभी।” दादी ने कहा।`. Review uncertain speakers in the plan before rendering.

**Automatic casting (V0.6.4)** supports Hindi dialogue labels with just a name.
Try [चाबी का राज़](scripts/chabi-ka-raaz.txt). Run the following to preview the cast
and read the warnings before rendering.

```sh
python render.py scripts/chabi-ka-raaz.txt --output output/chabi.mp4 --plan-only
```

The planner reuses available artwork across scenes. Check estimated roles in
`output/chabi.plan.json`. For example, write `नैना (लड़की): ...` once to set a
child role. New TXT plans also select different voices where available.
See [the story guide](STORY_JSON_GUIDE.md#automatic-casting-v064) for limits. V0.6.16 new TXT plans use front-facing wide stationary dialogue; new JSON can opt in with `settings.dialogueStaging: "front"`. The planner discovers approved wardrobe looks automatically. The library has 82 ready character IDs, including 35 standardized rigs/looks; wardrobe variants are not independent base rigs.

**New characters by changing clothes (V0.6.1a, V0.6.1b):** a fully animated standard character can be
re-dressed into a new one (new sari or shirt colours, a print, glasses, a beard, a topi or a pagdi)
with one command and no rigging. Five bases are ready (grandmother, boy, man, young woman,
girl), with thirteen looks such as `char_kisan`, `char_pujari`, `char_dada`, `char_maa` and
`char_chachi`, which Hindi words like `किसान` or `चाची` choose. See
[STORY_JSON_GUIDE.md](STORY_JSON_GUIDE.md#new-characters-by-changing-clothes-v061a-v061b).

**Story places and rain (V0.6.2):** every painted background has Hindi place words, including
phrases such as `मंदिर के अंदर` or `रास्ते में`. A place that has no painting yet, such as a station
or a mountain, is named in a planner warning. Rain in a story darkens the sky to rain clouds
(`environment.overcast`).

**Automatic scene interaction (V0.6.10–11):** write one clear narrated action in a
paragraph with one grounded walker. The planner can now compose the verified
forest/riverbank tree passage, village/path/market/school-ground stop/turn/return
(including the measured night variants) and veranda door opening
followed by entry (with the existing creak effect). See
[original example](scripts/auto-scene-interaction.txt),
[expanded coverage example](scripts/auto-scene-coverage.txt) and
[the interaction guide](STORY_JSON_GUIDE.md#automatic-scene-interaction-v0610).
Use `--plan-only` to inspect any warnings before rendering. Unverified locations,
ambiguous characters, or conflicting actions retain default acting with a warning.

**Stationary observer (V0.6.12):** in the measured daytime forest, village
and school-ground layouts, append `जबकि माँ वहीं खड़ी रही` (use the actual
second character's name and the appropriate gender). A compatible moving
character follows its path; a distinct standardized front-idle character
stays in a separately measured position. Both share a wide shot. See
[scripts/auto-scene-observer.txt](scripts/auto-scene-observer.txt).
Other two-person choreography, unrecognized roles and mixed dialogue still
require review; the single-walker profiles remain unchanged.

## Measuring render performance (V0.5.8)

The optional benchmark uses `psutil` to sample memory every 50 ms. Install
it in the environment used for measurement. Normal rendering and tests
still use the existing dependencies.

```sh
python -m pip install psutil
python -m qa.render_benchmark scripts/camera-showcase.json --scene 1 --report output/before.json
python -m qa.render_benchmark scripts/camera-showcase.json --scene 1 --baseline output/before.json --report output/after.json
```

Use the same machine and settings for both runs. Defaults are 960×540,
24 fps and two workers. The tool measures frame generation, worker startup
and RGB hashing. It excludes story validation, voice synthesis, audio
decoding and video encoding. Peak RSS sums the parent and its child
processes and may count shared pages more than once. A comparison fails
if the frame hash, frame count or rendering settings change. Negative
percentages mean less elapsed time or memory. Repeat runs on an idle
machine before drawing conclusions about small changes.

Without a video the benchmark renders at authored timings in silent mode.
For a dialogue workload, supply an existing video and its matching
`--voice-plan-out` report. The preview path requires a story without
mixed sound effects. For TXT input, use the generated story JSON.

```sh
python render.py scripts/classroom.txt --output output/class.mp4 --voice-plan-out output/class-voice.json --fps 24
python -m qa.render_benchmark output/class.story.json --video output/class.mp4 --timing output/class-voice.json --report output/class-benchmark.json
```

## Hindi text to animation (V0.5.7)

Run `python render.py scripts/first-rain.txt --output output/rain.mp4` with
the usual voice setup, or add `--plan-only` to inspect the editable story JSON
before synthesis. [Writing a Hindi script](STORY_JSON_GUIDE.md#hindi-text-input-v057)
covers role names, location cues, limitations and casting overrides.

**Release 0.6.0 — a new Hindi story goes from text to MP4 with no new code (see Quick start). Milestone 0.5.0 — universal auto rig for standardized layered characters (see docs/STANDARD_CHARACTER_FORMAT.md); automated data-only character onboarding; distinct character voices; long stories; horror cast, night locations, sound effects and data-only new characters; multi-view talking with Hindi text-guided lip sync; six village character turnarounds; measured stance/pelvis gait on six village characters. 152 ready asset IDs. Not production-ready V1.0.0.**

Original painted environments and flat cartoon sprites. CPU/Pillow/FFmpeg, no paid API and no 3D models. Eight environments, nine human characters, nine animals/birds and six prop assets. Farmer has idle, gesture and stride poses. V0.3.0 adds original-art layered 2D pose rigs, independent limbs and two-bone IK, timed character interactions, and an exact-audio reuse mode. The V0.2.0 mesh remains as a fallback for bird and idle animals. This is a partial 2D skeletal/cutout rig; it is not multi-view or phoneme-level lip sync.

## Voice: AI4Bharat Indic-TTS (default)

The official Hindi FastPitch + HiFi-GAN checkpoint is downloaded once from https://github.com/AI4Bharat/Indic-TTS/releases/tag/v1-checkpoints-release (hi.zip, 1.52 GB decimal/1.42 GiB). It stays outside Git in models/v1/hi and is cached in Actions. No cloud TTS API/token. CPU inference may be slow. Both `male` and `female` speakers are supported by the upstream Hindi model. Only use trusted official checkpoints.

### Local install (Python 3.11)

Install FFmpeg, curl and Python 3.11. Then in this repository:

```sh
python -m venv .venv
# Activate .venv using your shell (Windows: .venv\Scripts\activate)
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.5.1 torchaudio==2.5.1
python -m pip install -r requirements-indic.txt
python -m cartoon.voice.prepare_indic
python -m unittest discover -s tests -v
python render.py scripts/gaon-ki-neki.json --output output/cartoon.mp4 --narration-out output/narration.wav
```

If the Hindi archive was downloaded manually, use `python -m cartoon.voice.prepare_indic --archive PATH_TO_HI_ZIP`. Use `--model-dir` on both commands to change the checkpoint folder. eSpeak-NG is available only by explicitly selecting `--voice espeak`; `--silent` is visual-only and does not require any voice model. Recorded WAV can be supplied as speech.audio (relative to the script directory), which takes precedence over synthesis. The renderer does not silently substitute another engine if Indic-TTS fails.

## GitHub Actions

Run "Render 2D cartoon" with the desired JSON filename. Voice defaults to auto → indictts unless the repository Actions variable VOICE_ENGINE explicitly selects a supported alternative. Select espeak or none only if needed. Old indic alias is accepted by CLI. The artifact includes voice-plan.json, documenting the resolved voices per scene. The workflow runs CPU inference, unit tests, and renders a 1080p/30 fps MP4 plus narration.wav and QA metadata. The internal raster is 960x540 upscaled to target output. No model weights are committed. GitHub Actions runner, cache, and download quotas still apply.

## Script

Each scene has background, duration, actors, camera and speech. Actor x/y are normalized center-of-feet position; height is normalized. Actions: idle, walk, talk, gesture, nod, fly, bend, pet. Optional start, end_x and move_seconds schedule movement; facing is left/right. Speech has start, end, text, optional speaker and optional recorded audio. See automatic voice configuration below. The default duration-driven scheduler uses actual synthesized line duration, removes prolonged silence without speeding up speech, and retimes the scene and its actions. Explicit fixed timing remains available. Use Devanagari Hindi text; write numbers as words for better pronunciation.

## Code layout

Code lives in the `cartoon` package; data (`assets/`, `scripts/`, `config/`, `channel.config.json`) stays at the project root. Run commands from the project root.

| Folder | What is there |
|---|---|
| `cartoon/rigs/` | layered pose rigs of the original characters (village, stride, animal, rabbit, royal, horror cast), animation, posture |
| `cartoon/views/` | multi-view turnarounds, view faces and eyes |
| `cartoon/skeleton/` | standardized characters: format, auto rig, movement library, renderer, seating, prop grips |
| `cartoon/story/` | choreography, pacing, natural performance, walk paths, prop tracks |
| `cartoon/voice/` | Indic-TTS and other engines, voice settings and styles, lip sync |
| `cartoon/scene/` | the renderer (`cartoon/scene/render.py`), atmosphere, living effects, sound effects, vehicles |
| `cartoon/catalog/` | asset registry and character packs |
| `cartoon/paths.py` | `PROJECT_ROOT`, from which every data path is found |
| `qa/` | QA gates: `python -m qa.<gate>` (for example `python -m qa.skeleton_rig_qa`) |
| `tools/` | asset and rig tools (`python tools/rig_character.py ...`) |
| `render.py` | entry point: `python render.py scripts/<story>.json` |

Other modules with a command line run as modules, for example `python -m cartoon.catalog.asset_registry preflight scripts/<story>.json`.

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

- Original PNG/JPG assets are unmodified. `cartoon/rigs/rigging.py` defines measured body-part masks and joint positions on the existing art: independent farmer arms/legs/head, calf/cow locomotion chains, woman's near-stationary body with a moving forearm and head, elder head gestures. Two-bone inverse kinematics and triangular skinning permit knee/elbow bends. This remains cutout-based; some limb overlaps/foot sliding and small mask seams can occur, and idle animals/bird use the previous raster animation.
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
python -m cartoon.scene.reuse_preview scripts/gaon-ki-neki.json old/cartoon.mp4 old/voice-plan.json output/visual-revision.mp4
```
The audio stream is copied with FFmpeg, preserving the voice and pacing exactly. This tool assumes unchanged speech text and scene order; line counts, durations and report intervals are checked, but semantic text equality is the caller's responsibility.
- Test suite: 26 tests, including articulation, pose registration, stance/swing, speech-relative acting, and reused timing. Previous stable snapshot: `1b19e6d38c0e4aee3b975644c0c36e56a85571d2`.


## V0.3.1 shoulder attachment and rig regression prevention

In V0.3.0, the farmer's shoulder offset was estimated separately from torso rotation; the incomplete walking-sprite sleeves could expose a jagged shoulder, especially when leaning or swinging an arm. V0.3.1 uses the actual torso parent transform for both shoulder pivots and a shared elbow pivot for the sleeve and original painted forearm/hand. An antialiased, palette-matched sleeve closes the previously obscured shoulder region. The underlying tunic/scarf, face, original hand artwork, other characters, backgrounds and voice timing remain unchanged.

Three automatic protections are now in place:
1. On every newly generated farmer pose, the renderer checks real alpha overlap between torso and sleeve, sleeve and elbow/forearm, and the original painted forearm and elbow socket. An invalid connection raises a descriptive error instead of silently exporting the broken pose.
2. Before rendering in GitHub Actions, `python -m qa.rig_qa --report output/rig-qa.json` sweeps idle/walk/talk/gesture/nod/bend/pet at 12 animation phases and three intensities: 252 pose cases, 504 arm chains. It checks parent-relative shoulder anchors, bone lengths, joint alpha coverage, and the connected opaque component of each arm. The audit blocks the render on failure; the report is included in successful artifacts.
3. Regression unit tests intentionally displace the shoulder, introduce a transparent joint gap and floating pixels, and check left/right mirroring. These run alongside existing tests before model download/render.

For future character rigs: define joints in source art coordinates, transform child roots using `parent_point` with the exact parent's pivot/pose, ensure painted parts overlap at the joints, and use `require_joint_attachment`, `alpha_connected_fraction` and the pose audit pattern in `qa/rig_qa.py` for each new articulated chain. Do not define an independent screen-space shoulder offset or rely only on a coincident numerical pivot. Extend the quality gate to new rigs before shipping; alpha checks cannot judge every possible visual defect (e.g. incorrect art, occlusion or natural hand posture). The current automated full sweep is for the farmer, not other character models.

V0.3.1 retains the approved V0.3.0 audio track in the visual comparison preview. Prior version snapshot: `5c396c9988f5512a52160a389e37ed5010f0f9f9`, plus runner fix `2bc3c8b0393f11617862f17371ab962472ad2e39`.


## V0.4.0 Master Asset Library

The root `assetRegistry.json` imports all 360 unique IDs from the supplied Gemini master registry and adds 36 explicit project extensions (missing rural locations, mythological characters, separated combined roles/vehicles and interactive prop types). At this milestone only the original 10 visual asset IDs (four backgrounds, three people and three animals/bird) and five code-rendered effects are ready. The other 381 entries are planned, **not generated artwork**. Original sprite files and V0.3.1 farmer rig QA are preserved, including legacy ID aliases.

The renderer resolves canonical IDs through the registry instead of using a fixed list of background/actor names. New approved backgrounds can load from registered paths without a renderer edit. New transparent character/animal PNGs can be approved as **static idle/neutral only**; new skeletal rig/action implementation and validation are required for walk/talk/etc. Existing legacy rigs retain supported actions and the old script IDs; the canonical IDs also work. Static approved props/vehicles and UI overlays are rendered as separate layers. SFX IDs are cataloged but the SFX mixer and many effects/behaviors are future work, hence not renderable. Some combined original IDs are intentionally preserved for backward catalog compatibility.

### Asset workflow (run at repo root)

```sh
python -m cartoon.catalog.asset_registry stats --report output/asset-catalog-status.json
python -m cartoon.catalog.asset_registry init-folders
python -m cartoon.catalog.asset_registry export-missing --output output/missing_assets_prompts.json
python -m cartoon.catalog.asset_registry preflight scripts/gaon-ki-neki.json --report output/asset-preflight.json --prompts output/missing_assets_prompts.json
```

Place new artwork at the registered expected path, review image quality, consistent character identity, rights/license and dimensions. Explicitly approve compatible raster media:

```sh
python -m cartoon.catalog.asset_registry approve bg_royal_court --reviewed
```

Approval verifies media decoding, image size, transparency for cutouts and supported renderer. File presence alone does not authorize an asset. For a new ID not yet in the catalog, a valid prefixed ID in a story exports a registration-required prompt; add its reviewed registry entry before approval. A planned static character must not claim unsupported animations. For new rig designs, add the matching renderer and robust part/joint audit after creating the required source cutouts. Keep the assets folder paths relative; traversal and alias collisions are rejected.

For a deliberately incomplete example, run `python -m cartoon.catalog.asset_registry preflight examples/asset-planning-demo.json --report output/asset-preflight.json --prompts output/missing_assets_prompts.json`. The CLI writes missing prompts and returns exit code 2; unknown IDs and unsupported actions are recorded separately. The production renderer stops before invoking TTS if preflight fails. GitHub Actions exports reports before downloading the TTS model, supports `preflight_only` for stories in scripts/, and uploads diagnostics even when a render is blocked.

### Scene fields

```json
{
  "background": "bg_village_day",
  "duration": 5,
  "atmosphere": {"timeOfDay":"evening","weather":"rain","theme":"normal"},
  "actors": [{"asset":"char_farmer_male","id":"mohan","action":"idle","x":0.4,"y":0.88,"height":0.5}],
  "effects": [{"asset":"vfx_rain","intensity":0.6}],
  "speech": [{"start":0.2,"end":3.5,"text":"एक गाँव में मोहन रहता था।"}]
}
```

Time of day supports day/evening/night; weather supports clear/rain/fog/snow; theme normal/magical/horror. These are **procedural grades/overlays**, not newly painted time-of-day background plates. Effects supported at this stage: rain, snow, fog, lightning flash, and vignette. Explicit effects override an implicit weather effect by ID (no duplication). Approved static image props/vehicles use `props` with asset,x,y,height,layer (behind/front); approved branding assets use `overlays` with asset,x,y,height. Coordinates are normalized and use bottom-center anchor. The optional required_assets list declares additional required assets for preflight only; it does not place them in the scene. Planned audio entries in `sfx` block production until an audio renderer is implemented. The atmosphere example is at `examples/gaon-ki-neki-atmosphere.json` and exercises canonical IDs with four environment grades. Existing story JSON is unchanged.

No paid API or new model required for this milestone; media are lazily loaded with bounded image caches. All prompt generation is text/data, not AI image inference. Existing approved Indic-TTS narration profiles/pacing and previous project snapshots remain intact. V0.4.1 will begin the actual village/family asset expansion.


## V0.4.1 — village/family pack, phase 1

22 distinct original 2D assets were extracted from newly created production art, visually inspected, installed in their registry paths and approved. Coverage is 37 of 396 IDs (32 raster assets and 5 procedural effects); 359 remain planned.

- Backgrounds: house veranda, farm fields, hut interior, market.
- Humans: boy, girl, father, grandmother, vegetable seller, female teacher.
- Animals: dog, cat, buffalo, goat, sheep, donkey.
- Props: matka, well bucket, fruit basket, charpai, thali, farming hoe.

The new character and animal artwork has subtle deterministic breathing animation with the feet anchored. It is still a whole-cutout silhouette, **not a new skeletal rig or mouth rig**. Only idle/neutral is approved. Use the existing articulated farmer, woman, elder and animal rigs for their supported actions. The preflight blocks an unsupported walk or dialogue on new sprites until an appropriate rig has passed QA. Props are separate behind/front layers; carrying/holding a prop is still pending. Existing Indic-TTS configuration and V0.3.1 shoulder checks are unchanged.

Visual-only showcase across all 22 new assets (no model download):

```sh
python render.py scripts/village-asset-showcase.json --silent --output output/village-asset-showcase.mp4 --width 1280 --height 720 --fps 24
```

`examples/gaon-ki-neki-village-pack.json` uses the same narration as the existing story, with new locations, supporting actors and props. `cartoon/scene/reuse_preview.py` can reuse the original approved Indic-TTS audio and timing. For a fresh synthesized render, use the normal CLI.

Artwork authoring tool: `tools/import_asset_sheet.py` technically extracts raster tiles and rejects clipped/opaque cutouts. Its historical props extraction also uses scipy for foreground connected-component cleanup (`pip install scipy`, optional only for artwork importing). It never approves artwork; every installed tile must be individually reviewed. Runtime does not need scipy or image generation services. Original source sheets are not needed by the renderer.

Prior milestone V0.4.0 preserved on main: `7e863d371263404ed5ca2110bed253b523e64f21`.


## V0.4.2 — village/family animated characters

The 22 original V0.4.1 asset files are unchanged; this milestone upgrades six already-approved people from static sprites to measured single-view 2D articulated cutout/mesh profiles. The catalog remains 37/396 ready.

| Character | Implemented actions |
|---|---|
| Boy, girl, father, vegetable seller | idle, walk, talk, gesture, nod |
| Grandmother, female teacher | idle, talk, gesture, nod |

- Each profile pins an original PNG SHA-256 and dimensions to measured cuff, elbow, wrist, neck, eyes, mouth and (where appropriate) lower-body coordinates. If the artwork changes, preflight blocks the use of the old profile.
- The visible arm uses independent two-bone rotations about the garment cuff, retaining the source-painted hand and a fixed garment overlap. The head nod and gait use a continuous inverse mesh; one source foot is in stance during the alternating gait. No 3D model, paid API, external runtime assets, or additional dependencies.
- New validation: runtime tests actual alpha overlap at each cuff, rejects a folded mesh or disconnected silhouette, and discards only tiny isolated antialias fragments. CI executes `qa/village_rig_qa.py` in addition to the unchanged farmer rig QA. Source-pixel checks do not replace visual review or guarantee world-space foot locking.
- Narration and voice profiles are unchanged; audio-envelope mouth cues attach to the actual speaking actor ID. Boy and girl use the existing adult male/female model voices, not a special child TTS model. Expressions are kept neutral pending separately validated expression poses.
- Limitations: only one visible arm is articulated per new profile; head/mouth cues and gait are limited single-view techniques, not phoneme-level lips, full-body two-arm or full IK animation. Long-sari walking remains blocked until a suitable leg/garment rig has been authored. Domestic animals added in V0.4.1 remain idle-only. Prop holding/carrying is not yet implemented.

New examples:

```sh
# Silent visual motion showcase (all six new profiles)
python render.py scripts/village-acting-showcase.json --silent --width 1280 --height 720 --fps 24 --output output/acting.mp4
# Actual native Hindi dialogue using the same automatic Indic-TTS pipeline
python render.py scripts/village-family-dialogue.json --output output/dialogue.mp4
# Reused approved voice can be applied to the new version of the original story
python -m cartoon.scene.reuse_preview examples/gaon-ki-neki-village-rig.json old/cartoon.mp4 old/voice-plan.json output/village-rig.mp4
# Independent source-space rig verification
python -m qa.village_rig_qa --report output/village-rig-qa.json
```

V0.4.1 preserved at `3a27e631fba01716ef2e0ff4cf27171f99acd02a`.

For V0.4.2, push-triggered CI renders `village-family-dialogue.json` to exercise the new named voices and village rigs end-to-end. The manual workflow input continues to default to `gaon-ki-neki.json` and may select any script.

## V0.4.3 — both arms, held bucket and domestic animal gait

All six V0.4.2 people now have independent **two-arm** bounded cuff rigs. Cuff roots, both bone lengths, real painted alpha overlap, silhouette connectivity and mesh area are tested. Four humans can walk; the grandmother and teacher still cannot walk in their long saris. All six have idle/talk/gesture/nod/hold. No new expression capability is advertised.

All six domestic animals from V0.4.1 (dog, cat, goat, sheep, buffalo, donkey) now have measured single-view idle/walk meshes with alternating diagonal stance/swing, not world-space foot IK. They cannot speak, run or perform unapproved actions. Art, leg profiles and bucket grip are hash-pinned. Catalog coverage remains 37/396.

Attach a well bucket directly to a village character's hand using:

```json
{
  "asset": "char_father_village",
  "x": 0.25, "end_x": 0.45, "y": 0.90,
  "height": 0.55, "action": "walk", "facing": "right",
  "held_props": [{"asset": "prop_bucket_well", "hand": "right", "height": 0.28}]
}
```

Hand labels refer to the unmirrored source art (left/right of the source picture). Mirroring moves the socket along with the hand. Attachment height is 10–40% of the actor's on-screen height; a bucket hangs vertically with the handle beneath the palm. Only this prop has an approved socket; duplicate hand entries, unregistered/changed art, unsupported props and non-village actors are blocked by preflight. Held items remain attached for the entire scene; pickup, release, exchanges, sit, bend, sari walk, expression packs and more assets are future work.

```sh
python render.py scripts/village-interaction-showcase.json --silent --width 1280 --height 720 --fps 24 --output output/interaction.mp4
python render.py scripts/village-water-dialogue.json --output output/water-dialogue.mp4
python -m qa.village_rig_qa --report output/village-rig-qa.json
python -m qa.animal_rig_qa --report output/animal-rig-qa.json
```

The default push-triggered workflow now exercises `village-water-dialogue.json`; manual story selection is unchanged. `examples/gaon-ki-neki-village-interaction.json` retains the original story's exact dialogue for visual-only comparison with approved audio via `cartoon/scene/reuse_preview.py`. No change to Indic-TTS models, configuration or pause handling. Prior version V0.4.2 remains on main at `8f253473a75218c0f28215b69fdef3e4d6d1a08b`.

## V0.4.4 — grounded prop lifecycle, poses and sari walking

- All six village people now support **bend, pick and give** motion. Body postures use a monotone source-row map to shift the torso, lower the hips and keep feet planted; the independently articulated cuff roots inherit the same parent mapping. The skin/arm chain lengths do not change.
- Village father and boy support a bounded **sit** pose on authored furniture; this is a single-view cutout seated/crouched approximation, not a new side-view skeletal model or automatic chair placement. Other seated characters remain blocked. Grandmother and teacher now walk with restrained measured hem/foot gait (not full leg IK under the sari).
- Boy, girl and female teacher support neutral, happy and concerned expression overlays; other profiles intentionally retain neutral.
- **Dynamic bucket track**: ground → hand → receiving hand → ground. The prop remains a single object; every stage must identify a valid owner or a normalized ground bottom-center point. Height is a fraction of scene height, unlike the older `held_props` relative-to-actor size. Track hands cannot also have static attachments or be assigned to another track. Only the approved bucket has a registered grip.
- Contact validation uses actual painted grip pixels, the same quantized pose and mirror transform as the renderer, and the same world coordinates. Ground contact requires a bend/pick pose; a handoff requires give poses on both actors. Contact distance must fit the resolution-dependent tolerance. Invalid tracks are blocked in preflight; the check repeats after narration retiming before video encoding. The same contact gate covers the approved-audio reuse renderer.

Example (the complete calibrated positions and beats are in `scripts/village-prop-story.json`):

```json
"prop_tracks": [{
  "asset": "prop_bucket_well",
  "height": 0.14200729226635964,
  "states": [
    {"at": 0, "ground": {"x": 0.259375, "y": 0.890741}},
    {"at": 0.19, "actor": "mohan", "hand": "right"},
    {"at": 0.60, "actor": "meera", "hand": "right"},
    {"at": 0.94, "ground": {"x": 0.759375, "y": 0.905556}}
  ]
}]
```

State times are strictly increasing fractions of the scene beginning at zero. The original scene uses 16:9 coordinates; custom aspect ratios require re-authoring/calibration. Contact points are explicitly authored, not automatically solved for arbitrary actor placement. New actions use a bounded proportional attack/release so a matched contact remains matched when Indic-TTS shortens or lengthens a scene. The prop-contact gate samples four 16:9 resolutions and five scene durations.

```sh
python render.py scripts/village-prop-story.json --silent --width 1280 --height 720 --fps 24 --output output/prop-story.mp4
python render.py scripts/village-prop-dialogue.json --output output/prop-dialogue.mp4
python -m qa.prop_track_qa --report output/prop-contact-qa.json
python -m qa.village_rig_qa --report output/village-rig-qa.json
```

Push-triggered CI now exercises `village-prop-dialogue.json` via the unchanged auto Indic-TTS configuration. `examples/gaon-ki-neki-village-postures.json` retains the old approved story lines for exact audio reuse. V0.4.3 remains on main at `ae37cffe1c555062a993012934313fd241e4a65d`. The catalog remains 37/396 approved assets; this milestone extends capabilities rather than adding new art.


## V0.4.5 — School, forest and temple expansion

22 new original raster assets: four locations (pond ghat, school classroom, forest clearing, temple exterior), six humans (school boy/girl, shopkeeper, milkman, male teacher, priest), six wildlife sprites (lion, elephant, monkey, rabbit, deer, fox), six props (books bag, water bottle, chair, table, envelope, lantern). All are distinct artwork; 59 of 396 IDs are now ready, including five procedural effects. The remaining 337 are tracked, not placeholders.

The twelve new people/animals are approved for **idle/neutral and gentle whole-cutout breathing only**. Articulated acting, speech, walking and grip profiles must be measured and tested in a later milestone. Existing V0.4.4 rigs and dialogue can be mixed with these assets. New raster approval stores a SHA-256 review fingerprint; replacement art fails fresh preflight until explicitly reviewed. The held bucket still requires its dedicated grip QA. All rendering remains offline after setup.

```bash
python -m cartoon.catalog.asset_registry stats
python -m cartoon.catalog.asset_registry preflight scripts/school-forest-temple-showcase.json
python render.py scripts/school-forest-temple-showcase.json --silent --output output/new-assets.mp4
python render.py scripts/school-forest-temple-dialogue.json --voice auto --output output/cartoon.mp4
```

To stage a new sheet for review use `python tools/import_expansion_pack.py PACK SOURCE.png` for `locations`, `people`, `wildlife` or `schoolprops`. It verifies all tiles before staging and refuses to overwrite installed/approved assets. The extracted artwork is checked into the repository, so original source sheets and generator services are not needed at runtime. GitHub CI renders the Hindi dialogue test using the existing native Indic-TTS configuration. Prior V0.4.4 is preserved at `6a572ec48c585f1bf2bb971ea4b4ec08e7a3b6ad`.


## V0.4.6 — School/temple actors and wild animals

The V0.4.5 artwork is unchanged. Six new people (school boy, school girl, shopkeeper, milkman, male teacher and priest) now support idle, bounded walk, gesture, nod and speech-linked talk. All six use individually measured cuff/elbow/wrist targets, source neck/foot landmarks and an inverse continuous silhouette mesh (rather than cutting away occluded garment pixels). A per-pose gate checks positive mesh cell area, actual alpha at the cuff/elbow/wrist and whole-silhouette connectivity. Target rotations preserve the registered bone lengths; the painted garment is intentionally elastic, not an exact skeletal deformation. School children and priest also support happy and concerned expression patches; moustache/glasses profiles retain neutral expressions. Speech-linked mouth opening is amplitude-based, not phoneme-level lip sync.

Lion, elephant, monkey, deer and fox now have bounded source-view four-limb gait with measured lower-leg landmarks and alternating stance/swing. The seated rabbit has an independent stationary squash/hop and ear twitch, not a fake walking pose. Run, new hand-grip actions, pickup/handoff, other poses, different views and full world-space foot IK are not implemented. Preflight rejects these instead of substituting a poor pose. New actor art is hash-pinned and existing artwork/legacy rigs/voice settings are preserved.

```bash
python -m qa.expansion_rig_qa --report output/expansion-rig-qa.json
python render.py scripts/school-forest-temple-acting.json --silent --output output/acting-showcase.mp4
python render.py scripts/school-forest-temple-acting-dialogue.json --voice auto --output output/dialogue.mp4
```

CI exercises the new dialogue script with the unchanged native Indic-TTS CPU settings and runs the original human, domestic animal and prop quality gates in addition to the new expansion rig gate. Previous V0.4.5 is preserved at `ea8d34592c5e74acc8df2dd147b03d4ad59eb32b`. Total assets remain 59/396; this release makes 12 existing actors animated rather than adding art.


## V0.4.9 — Living rural environments and localized effects

- Four reviewed original environment plates: panchayat, harvest yard, rural school exterior and village kitchen. Each is hashed and individually registered.
- All 18 atmosphere effect IDs now have deterministic CPU implementations. Added fire, smoke/dust, sparkles, sunrays, confetti, water ripples and drops, falling leaves, warm flickering light, mild glitch, rising embers, mist, corner spider webs and edge-safe camera shake. Corner spider webs and vignette are intentionally stationary overlays; this is 2D compositing, not simulated fluid physics.
- Optional `region` is normalized `[x, y, width, height]`; `layer: "behind"` composites particles in world-space before actors and camera; default `"front"` is screen-space after camera. Optional `window: [start, end]` is a fraction of scene duration including synthesized pacing, with eased fade in/out. Camera distortions are full-frame front only. Existing scripts remain compatible.
- Opt-in `"performance": "natural"` on the 12 continuous-mesh people uses measured audio amplitude for restrained speech emphasis and short independently staggered listening nods on named dialogue turns. Explicit authored walking/gesture/prop actions retain priority; no motion during narrator-only lines. Existing audio defaults, source profiles and rig limits unchanged.

```json
{"effects":[{"asset":"vfx_water_splash","intensity":0.8,"region":[0.41,0.41,0.23,0.17],"layer":"behind","window":[0.15,0.85]}]}
```

```bash
python -m qa.living_effects_qa --report output/living-effects-qa.json
python render.py scripts/rural-living-effects-showcase.json --silent --output output/living-preview.mp4
python render.py scripts/rural-living-dialogue.json --voice auto --output output/rural-living-story.mp4
```

## V0.4.8 — Royal acting and ritual flame animation

- King, queen, prince, princess, minister and sage have independently measured arm roots, elbow/wrist joints, head and garment profiles for the existing 2D continuous mesh. Each supports idle/talk/gesture/nod/walk; only queen, prince and princess support happy/concerned. Unsupported grips, running and seated poses still fail preflight.
- The upper flames of clay diya and puja thali animate without moving their bases or wicks. All 12 deity figures retain their source orientation and idle-only status; the Jagannath trio remains fixed.
- No new asset or voice model required. The fictional sample story uses the existing automatic Hindi Indic-TTS gender routing and pacing.

```bash
python -m qa.royal_rig_qa --report output/royal-rig-qa.json
python render.py scripts/royal-devotional-acting.json --silent --output output/royal-preview.mp4
python render.py scripts/royal-devotional-dialogue.json --voice auto --output output/royal-story.mp4
```

## V0.4.7 — Mythology, royalty and devotional artwork

32 reviewed original 2D files are now installed: 8 painted backgrounds (royal palace, court, temple garbhagriha, gurukul ashram, heavenly realm, dusk river ghat, empty Jagannath shrine altar and royal garden); 6 historic/royal people (king, queen, prince, princess, minister and sage); 12 devotional figures (Rama, Sita, Krishna, Hanuman, Shiva, Ganesha, Jagannath, Balabhadra, Subhadra, Vishnu, Lakshmi and Parvati); and 6 props (diya, puja thali, kalash, conch, flute and scripture book).

The catalog has 402 registered IDs (the original 396 plus six new story-specific extensions: the dedicated empty Jagannath shrine and five previously absent sacred items). **91 are render-ready, 311 remain planned**. There are no placeholders. All 32 assets have a reviewed raster SHA-256 fingerprint and source-sheet fingerprint; artwork is checked in and no image generation/API service is required during rendering. This is stylized original devotional art, not a claim of historical or temple-exact reproduction.

The 18 new characters are approved for idle/neutral only. The human-form figures use gentle whole-sprite breathing; the Jagannath, Balabhadra and Subhadra images are fixed wooden icons, without breathing, and the original orientation of the 12 devotional figures is locked (no mirrored attributes). No hand grips, articulated movement, or character dialogue have been registered for these new sprites. Existing animated priest and other original rigs can still speak and move. The new props are static; a diya flame is painted into its artwork, not animated. Existing V0.4.6 art, rig behavior, voice settings and prior story files are preserved.

```bash
python -m cartoon.catalog.asset_registry stats
python -m cartoon.catalog.asset_registry preflight scripts/mythology-devotional-showcase.json
python render.py scripts/mythology-devotional-showcase.json --silent --output output/mythology-preview.mp4
python render.py scripts/mythology-devotional-dialogue.json --voice auto --output output/mythology-story.mp4
```

The ten-scene dialogue demo is an explicitly fictional devotional story interspersed with illustrative tableaux. It uses narration and an existing approved priest character for spoken dialogue, not unsupported deity mouth motion. To stage an original production sheet use `python tools/import_mythology_pack.py PACK SOURCE.png`. It validates the grid/alpha and refuses overwriting installed or approved files; manual review is mandatory. Previous V0.4.6 remains at `476638019c21c5df3e1f1e436b91f953c611246b`.

## V0.4.10 — Urban family and vehicle travel

Eight reviewed city environments (street, school playground, house exterior,
living room, kitchen, children's bedroom, hospital room and grocery shop),
six modern family cutouts, and six isolated side-view vehicles are available.
The six family members breathe gently and support idle only; no dialogue,
walk, limb rig or prop grip is asserted. Use narrator speech until measured
rigs are installed. All old rural, mythological and voice assets stay intact.

Vehicle props may use normalized scene-duration fractions:

```json
{"asset":"veh_car_sedan","x":0.12,"y":0.95,"height":0.23,
 "motion":{"end_x":0.90,"start":0.04,"end":0.96}}
```

Without motion a prop remains parked. Travel uses smooth acceleration and
deceleration with a constant ground baseline; facing follows travel direction.
Four closed-body vehicles (sedan, SUV, bus, truck) have two independently
distance-driven wheel-hub disks; auto-rickshaw has a rear-hub disk only.
Front fork/occluded motorcycle wheels remain fixed, so motorcycle is
translation-only, parked in the showcase. No rider/driver animation,
collision detection, turning, steering, or suspension; authors select lane,
scale and timing. The hub mask preserves chassis and the entire source alpha.
Run `python -m qa.vehicle_motion_qa --report output/vehicle-motion-qa.json`.
Run `python render.py scripts/city-family-vehicles-showcase.json --silent --voice none`
for a visual-only sample; `scripts/city-family-story.json` is a narrated Hindi demo.
Automatic Indic-TTS and previous audio pacing are unchanged.

## V0.4.11 — Articulated walking and 2D perspective paths

The original teen boy and modern father have individually measured hip/knee/
ankle, shoulder/elbow/wrist, and separated shoe layers. Analytic IK drives
alternating support and swing, with a modest hip rhythm, opposing arm swing,
flat stance soles and preserved joint overlaps. The source art is hash-pinned;
no walking reference-video frames, logos or character art are used. These
two rigs support **idle and walk only** (narrator speech, no character
dialogue yet). Other four original modern family cutouts retain idle-only status.

All existing walk-capable humans can use a curved 2D path. Example:

```json
{"asset":"char_father_modern","action":"walk","x":0.73,"y":0.48,"height":0.105,
 "facing":"left","walk_path":{"start":0.04,"end":0.94,
 "points":[[0.73,0.48,0.105],[0.70,0.57,0.18],[0.53,0.74,0.32],[0.32,0.95,0.55]]}}
```

Points are [normalized feet center x, feet center y, projected height].
The first matches the actor placement. Start/end are scene-duration fractions,
so automatic Hindi audio pacing preserves the path timing. Interpolation
uses no-overshoot Hermite tangents; scale and depth sort follow the path.
The actor stops at the final point. A distance/scale clock drives gait
rather than tying movement to arbitrary elapsed time. Side-profile/three-quarter
source view is retained, not auto-generated front/back views. Contact math
is exact for steady flat stance targets on the two newly measured rigs;
screen-depth and easing use a projected approximation, not full 3D or
perfect raster-pixel foot locking. Legacy village actors keep their existing
bounded mesh gait, with counter-swing corrected and a conservative cycle
length floor; their full limb segmentation is a future improvement. Path
cannot be combined with old movement fields, beats, held props, automatic
performance or scenes with dynamic prop tracks until the path-aware sockets
are verified. No collisions or automatic route finding.

Visual: `python render.py scripts/walking-perspective-showcase.json --silent --voice none`.
Native narration: `scripts/perspective-walking-story.json`.
QA: `python -m qa.stride_qa --report output/stride-qa.json`. Voice model and
silence gaps are unchanged.

## V0.4.12 — True shoulder-driven walking

The V0.4.11 modern walking rigs had a first pivot near the cuff, rather than
at the anatomical shoulder, so only the lower arm appeared to swing. This
version individually registers the true shoulder, elbow and wrist for the
original teen boy and modern father. Both entire sleeves and upper arms
rotate, with opposing leg phase, a modest phase lag and soft elbow flex.
The far sleeve uses a tapered copy of the same character's own near sleeve
where the original still drawing hid the far shoulder. Local same-art
shirt/trouser margins and a small pelvis bridge prevent duplicate sleeves,
hand remnants and protruding upper-thigh corners. No reference-video art
or frames are used; the original single-view assets remain unchanged.

The original farmer's walking is now also shoulder-first FK; other farmer
acting retains the previous attachment-tested rig. Stroke QA checks actual
raster alpha at shoulder, upper-arm midpoint, elbow, forearm midpoint and
wrist along with joint connection and elbow travel relative to the shoulder.
A wrist-only wave fails the shoulder-range gate.

Request this rig in story JSON with `"walk_quality":"full_shoulder"` on
walking actors. Preflight permits only the verified teen boy, modern father,
and farmer. Existing scripts remain compatible. Other humans retain their
previous mesh/cuff gait until independently re-rigged; a source view is not
automatically converted into front/rear views.

`scripts/full-shoulder-walking-showcase.json` is a close visual sample;
`scripts/full-shoulder-walking-story.json` uses unchanged automatic Indic-TTS.
No new asset IDs; 128/402 ready.


## V0.4.13 — Whole-body arm occlusion

Far and near are camera-relative, not anatomical left/right labels. The
far arm must be under the entire opaque body (including the trousers/legs
and pelvis), rather than only under the shirt. The near arm overlays the
body, with the farmer's scarf/head still in their authored foreground.
The renderer mirrors the completed composite when facing left, so z-order
never changes just because travel direction changes. All three measured
full-shoulder rigs use the same compositor. Legacy cuff/continuous mesh
rigs still require separate, source-specific depth registration.

Run `python -m qa.arm_depth_qa --report output/arm-depth-qa.json` to measure
actual rendered RGB interiors, lower-body occlusion, visible far-arm
pixels, near-arm precedence and mirrored production sprites. No asset or
voice changes. The prior full-shoulder scripts remain valid.


## V0.4.14 — Village arm depth

The six registered village cutout people (kid boy, kid girl, village
father, grandmother, vegetable seller and female teacher) now use the
same complete-body depth compositor as the three full-shoulder rigs.
For these exact original three-quarter source portraits the source-right
forearm is camera-far, and source-left is camera-near. This is explicit
per-art registration; anatomy and screen direction are not inferred from
a coordinate label. Mirroring happens only after compositing. The old
cuff-root, bounded gait and closed source sleeves are retained, not
upgraded to the full-shoulder quality tier. Other continuous-mesh
characters cannot be separated without authoring and reviewing actual
occluded garment pixels. No art, voice or prop socket geometry changes.

`python -m qa.arm_depth_qa --village --report output/village-arm-depth-qa.json`
covers actual color precedence and registered mirrored poses with
walking, acting and held-hand variants. The existing village rig and
prop-contact quality gates continue to run. Use `"walk_quality":"depth_layered"`
to require one of the nine measured depth rigs; `full_shoulder` still admits
only the three fully shoulder-driven rigs. Unsupported meshes fail preflight.

For visual verification, `scripts/arm-depth-bidirectional-showcase.json`
renders the same nine measured characters in paired, opposite-facing walk
cycles. Each pair has distinct actor IDs and an independent projected walk
path. This is a silent inspection fixture, not a narrated story.

```bash
python render.py scripts/arm-depth-bidirectional-showcase.json --silent --width 1280 --height 720 --fps 24 --output output/arm-depth-bidirectional.mp4
```

## V0.4.15 — village shoulder-driven walking

Six original village characters now rotate the true shoulder-to-elbow-to-wrist chain during free walking. Each source-specific sleeve cutout is measured; side garment margins are locally restored from the same character. Far arm is under the full body; near arm is in front. Mirroring preserves the source depth. Sari drape remains in the torso; the far sleeve is reconstructed using matching original near-sleeve fabric. Existing cuff articulation for non-walk actions or held props is unchanged. No source images or voice settings are changed.

The quality flag `"walk_quality":"full_shoulder"` now permits free walking for all nine measured characters. Village held-prop or non-walking scripts must not claim this quality. It does not imply real world-space foot IK: the original six village lower-body mesh and limited source view are retained.

Run `python -m qa.village_shoulder_qa --report output/village-shoulder-qa.json` to test animated painted shoulder, upper arm, elbow, forearm, wrist, fixed roots/bone lengths, depth and mirrors. Review the repeatable silent visual sample with `python render.py scripts/village-full-shoulder-showcase.json --silent --width 1280 --height 720 --fps 24 --output output/village-full-shoulder.mp4`.

## V0.4.16 — natural village walking

The six original village actors now use a source-specific, forward-defined and inverse-sampled lower-body deformation for unencumbered walking. The feet have an alternating 60% stance and 40% swing, a measured horizontal travel span matching the distance-driven stride clock, and clearance relative to each shoe's own original projected ground level. The pelvis moves during weight transfer while the shoulders retain their registered roots. Exposed leg or dhoti profiles include knee-region motion; skirts and sari retain the original garment and only animate the visible feet/hem. This remains a single painted three-quarter view, not a complete side-view skeleton or joint-length constrained leg IK. Speed ramps and curved/perspective paths are approximate. Held-prop and other actions retain previous rigs.

Use `"walk_quality":"natural_gait"` with `walk_path` on these six characters to require this preflight capability. The improved free walk is also the default for those actors without the flag. Run:

```bash
python -m qa.village_gait_qa --report output/village-gait-qa.json
python render.py scripts/village-natural-walking-showcase.json --silent --width 1280 --height 720 --fps 24 --output output/village-natural-walking.mp4
```

The QA tracks actual original shoe texture in rendered production poses and compares stance drift against the prior bounded mesh. It also checks swing height, arm/foot phase opposition, positive mesh area and source-scale stance drift. No new images or paid service.

## V0.4.17 — Real multi-view walking pilot

The original child `char_kid_boy` now has **three independently painted, transparent** turnaround sprites alongside the preserved old three-quarter art. A true side profile is mirrored only for leftward walking; front and back are separate, non-mirrored sources. The profile uses independent two-bone knee/ankle IK, separate level stance shoes and shoulder-driven arm swing with camera-far arm behind the body. The hidden far arm/leg is reconstructed from the same profile artwork. Front/back use a projected depth mesh, preserving the actual face/back silhouette, alternating shoe stance and swing, pelvis transfer and subtle arm foreshortening. They are not full 3D rigs.

Opt in using the actor field `"character_view": "front" | "side" | "back" | "auto"`. With a free `walk_path`, automatic mode uses the local screen-space path heading to choose the real view and the correct side direction. For front/back, path depth and authored projected height should agree. Direction switches are deliberate discrete sprite cuts, not interpolated 3D rotations; use a turn shot or scene cut when refinement is needed. Explicit side uses the authored `facing`. Existing stories without the flag continue to use exactly the previous three-quarter renderer. New views support neutral idle and free walk only: speech, props, gestures, other characters and full front/back IK remain separate work. `"walk_quality":"multi_view"` requires a registered new view and path.

The full generated turnaround sheet is retained in `assets/characters/views/kid_boy/turnaround-source.png`; the three shipped sprite files are individually hash-pinned, and the original family portrait is unchanged. `cartoon/views/prepare_turnaround.py` extracts correctly separated RGBA panels but does not automatically register a new character's bones. No runtime paid API or GPU requirement.

```bash
python -m qa.character_views_qa --report output/character-views-qa.json
python render.py scripts/multi-view-walking-showcase.json --silent --width 1280 --height 720 --fps 24 --output output/multi-view-walking.mp4
```

## V0.4.18 — Village cast multi-view walking

The five remaining measured village family characters (girl, father, grandmother, vegetable seller and female teacher) now have independently painted front, side and rear artwork. With the V0.4.17 boy, six characters support neutral idle and free walking in all directions via `character_view` and `walk_quality: multi_view`. For the new five, profile art uses independently moving shoulder layers and separate footwear. The girl, father and seller use articulated visible leg sections; the two sari wearers retain the full garment silhouette and animate visible ankles/shoes without inventing exposed knees. Foreground/background arm ordering is unchanged on mirrored profiles. Ballistic/turning/face morphs are not implemented. Front/back gait is a projected mesh, not a full IK rig; covered-fabric reconstruction may show small texture seams. The original three-quarter art and actions, voices and props are unchanged.

The five full turnaround source sheets are retained beside their three hash-pinned transparent sprite files. Extraction panel boundaries and dimensions are in `cartoon/views/turnaround_art.py`; use `cartoon/views/prepare_turnaround.py --splits A B --height H` to reproduce. No runtime paid API, GPU or new dependencies.

```bash
python render.py scripts/village-multi-view-walking-showcase.json --output output/village-multi-view.mp4 --width 1280 --height 720 --fps 24 --silent
python -m qa.village_turnaround_qa --report output/village-turnaround-qa.json
```

Previous release: V0.4.17, commit `cee48ba1319883a31720205baf6f573f606a7342`.

## V0.4.19 — Multi-view talking and Hindi lip sync

The six turnaround characters (boy, girl, father, grandmother, vegetable seller, female teacher) can now speak in the new views. Give the actor an `id`, use that ID as the line's `speaker`, and choose a view:

```json
{"asset":"char_grandmother","id":"dadi","x":0.66,"y":0.98,"height":0.9,"action":"talk","character_view":"side","facing":"left"}
```

- `character_view`: `front`, `side` (with `facing`) or `back` while standing; `auto` with `action: walk` and a `walk_path` to talk while walking. A rear view has no visible mouth, so only the head moves.
- Mouth shapes come from the Devanagari text: lips close for प/फ/ब/भ/म, open for आ, spread for ई/ए, round for ऊ/ओ. They are spread over the voiced part of the real audio, and commas/dandas are matched to real pauses. This is **not** a phoneme aligner; single sounds may be a few frames early or late.
- Lip sync needs audio. With `--silent` the painted face stays unchanged.
- Not implemented in these views yet: blinking, expressions, hand gestures, props, beats and smooth turning.
- Existing three-quarter characters keep their earlier amplitude-driven mouths.

```bash
python render.py scripts/multi-view-talking-showcase.json --output output/multi-view-talking.mp4 --width 1280 --height 720
python -m qa.multi_view_talk_qa --report output/multi-view-talk-qa.json
```

Previous release: V0.4.18, commit `d3db2a3c7e0ccf79ffa2f7f560a1ad1acac3d052`.

## V0.4.20 — Horror stories and new characters

See [docs/NEW_CHARACTER_HINDI.md](docs/NEW_CHARACTER_HINDI.md) for the step-by-step Hindi guide.

```bash
python render.py scripts/purani-haveli-ka-raaz.json --output output/haveli.mp4
```

| ID | Based on | Views | Movement |
|---|---|---|---|
| `char_chudail_classic` | teacher | all | walk, talk |
| `char_chudail_bridal` | queen | three-quarter | walk, talk |
| `char_bhoot_ghost_female` | princess | three-quarter | float, talk |
| `char_bhoot_ghost_male` | father | all | float, talk |
| `char_shadow_entity` | shopkeeper | three-quarter | float, talk |
| `char_mysterious_old_woman` | grandmother | all | walk, talk |
| `char_tantrik_dark` | sage | three-quarter | walk, talk |
| `char_good_ojha_baba` | pandit | three-quarter | walk, talk |

```json
{"asset":"char_bhoot_ghost_female","id":"aatma","x":0.74,"y":0.9,"height":0.7,"action":"float","end_x":0.66,
 "visibility":{"appear":[0.02,0.14],"vanish":[0.8,0.97]}}
```

- `expression: scared` works with `character_view` front, side or auto. It applies to the whole scene.
- Scene `sfx`: `{"asset":"sfx_owl_hoot","at":0.3,"volume":0.8}`. `at` is a scene fraction or `{"line":1,"edge":"end"}`; `until` stops a sound early. Not played with `--silent`. Stories with `sfx` cannot use `cartoon/scene/reuse_preview.py`.
- Do not add `atmosphere.timeOfDay: night` to a night plate: it is already dark.
- A look keeps the body shape of its base character. The chudail does not have reversed feet. Looks cannot hold props.

## V0.4.21 — Long stories

`scripts/kuen-wali-dulhan.json` is a complete 39-scene horror story. Stories with more than ten voice lines are synthesized in short batches and cached in `output/voice-cache`, so memory stays bounded and an interrupted render resumes. Frames are drawn on all CPU cores; use `--workers 1` on a low-memory machine. The GitHub job limit is 150 minutes.

## V0.4.22 — Distinct character voices

Each speaking character has a voice style in `channel.config.json` under `characterVoices`. Styles: `samanya` (native), `bhaari` (deep), `yuvak` (young man), `buzurg` (old man), `tantrik`, `bhoot` (male ghost), `bachcha` (boy), `bachchi` (girl), `boodhi` (old woman), `bhootiya` (female ghost).

Change one story: `"settings":{"characterVoices":{"ramu":"yuvak","narrator":"bhaari"}}`. Change one actor: `"voice_style":"bhaari"`. All styles come from two Indic-TTS speakers, so accent and delivery stay the same. A line with recorded `audio` is never altered.

## V0.4.23 — Automated character-pack onboarding

`python tools/add_character.py onboard char_new_character artwork.png --gender female --voice-style samanya`

One command accepts a transparent front/right-profile/back sheet or three PNGs in a folder. It ranks compatible measured rigs (including approved custom packs), transfers body landmarks, attempts bounded eye/mouth refinement and runs existing motion/face QA. Inspect `fit-report.json`, `onboarding-report.json`, `review-points.png` and `review-poses.png`. Then run `python tools/add_character.py approve char_new_character --reviewed`. JSON-only corrections use `adjust`; no renderer code edits for compatible upright human designs. See [Hindi guide](docs/NEW_CHARACTER_HINDI.md). Similarity ranking and technical QA are not proof of anatomically correct new art. Different anatomy/actions still require a new rig/profile. Main V0.4.22 remains unchanged.
