# Project notes for AI coding agents (Codex and others)

For Codex, follow the approval and Git workflow below if `CLAUDE.md` differs.

## Start here

- The roadmap is `docs/roadmap/CARTOON_ROADMAP_PROMPT.md` (V0.4.23 → V0.6.0, in Hindi). Progress, decisions and the next step are in `docs/roadmap/ROADMAP_STATUS.md` (section "अगला कदम"). Read both before roadmap work, and update the status file whenever a version's state changes.
- Talk to the user in Hindi. Code, commits and file names stay in English.

## Way of working (per version)

1. Present a short plan and wait for one approval per version. Once approved, complete steps 2–5 without asking again for routine decisions, edits, fixes, retries or checks within scope. Keep working through recoverable issues. Pause early only for a required system approval or a blocker that needs the user.
2. One branch per version, made from the previous version's branch (versions are not merged into `main`; do not touch `main`).
3. Implement; targeted tests plus regression on all characters (old poses, golden frames and preflight results must stay identical unless the user approved a change).
4. Render a sample video, extract frames and look at them yourself.
5. Update the roadmap status, review the local changes and give a short report in Hindi (what works, what does not, what was not tested and where to find the sample). Stop immediately before `git commit` and leave the commit to the user.

- Never say something is done if it was not tested or rendered; say plainly what does not work.
- Work stays local: no commit, push, merge or PR by the assistant. The user commits and pushes himself.
- Notes, decisions and progress go only into this project folder (`docs/roadmap/ROADMAP_STATUS.md`, `CLAUDE.md`, this file), never into an assistant's own memory.
- No paid API at runtime. No 3D. New stories and characters must need no new code.
- Keep token use modest: targeted tests and summarized logs locally; the full suite and the QA gates also run on GitHub Actions after the user pushes.

## Code layout

- `cartoon/` package: `rigs`, `views`, `skeleton` (standardized characters: `auto_rig`, `skeleton_motion`, `skeleton_rig`, `seating`, `prop_grip`, `prop_handoff`), `story`, `voice`, `scene`, `catalog`, `paths.py`. Details in README "Code layout".
- QA gates: `python -m qa.<gate>` (for example `python -m qa.skeleton_rig_qa`). Render: `python render.py scripts/<story>.json --output output/<name>.mp4`.
- Story format rules: `STORY_JSON_GUIDE.md`. Standardized character format: `docs/STANDARD_CHARACTER_FORMAT.md`.

## Tests and local setup (Windows)

- Tests: `PYTHONUTF8=1 python -m unittest discover -s tests` (add `-p "test_x.py"` for one file; the full suite takes about 18 minutes).
- Known local failure, not a bug: `test_character_onboarding.test_small_resampled_eye_refinement` (0.1378 < 0.14) because local Pillow/numpy differ from the pinned CI versions; it passes on CI.
- FFmpeg (installed with winget) is not on PATH; prepend `C:\Users\win\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin`. Its `drawtext` filter crashes here; extract frames without it.
- Indic-TTS is not installed locally. For a local sample video, copy the story outside the repo, give each speech line `"audio": "audio/sN_M.wav"` made with Windows speech (System.Speech, romanized Hindi text), and render that copy. Real Hindi voices are rendered on GitHub Actions ("Run workflow").
- Action-heavy stories should use `"settings":{"pacing":{"timing":"fixed"}}`, otherwise each scene shrinks to the length of its speech.
