# Project notes for Claude

- This project follows the roadmap in `docs/roadmap/CARTOON_ROADMAP_PROMPT.md` (V0.4.23 → V0.6.0). Current progress, decisions and the next step are in `docs/roadmap/ROADMAP_STATUS.md`: read both before starting roadmap work, and update the status file when a version's state changes.
- Talk to the user in Hindi; code, commits and file names stay in English.
- One branch per version; regression tests on all characters; render a sample video and inspect its frames; give a short report, then stop until the user approves the merge and the next version.
- Work stays local: no push or PR unless the user asks.
- Save notes, decisions and progress only inside this project folder (this file or `docs/roadmap/ROADMAP_STATUS.md`), never in Claude's own memory.
- Run tests with `PYTHONUTF8=1 python -m unittest discover -s tests` (add `-p "test_x.py"` for one file).
