# Changelog
## V0.2.0 — Pacing and animation improvements
- Trim prolonged internal and leading/trailing silence while preserving short natural pauses; actual audio determines scene duration and actions.
- Default 0.24s inter-line gap, 0.23s cap on detected prolonged pauses, optional fixed timing.
- Continuous mesh walk/arm/head motion, corrected gesture anchor, wing articulation, audio-envelope mouth cues and eased camera.
- 18 local tests including timing, speech cue, and animation-phase tests; 16s silent smoke preview passed.
- V0.1.2 prior snapshot: 0965ac3ccb9913aab4c5875da33e8906f7846d15.
## V0.1.2 — Sanatan automatic voice settings
- Port latest fix branch Indic-TTS defaults, central narrator/character gender configuration, story/scene/line overrides and automatic character speakers.
- Native speaker lookup, Hindi punctuation handling, release checksum validation; resolved voice-plan.json in artifact.
- Old V0.1.1 snapshot: d79cad561332f748772a8584a606cf3be8396665.
## V0.1.1 — Indic-TTS voice
- Default Hindi voice backend: official AI4Bharat Indic-TTS v1 Hindi FastPitch/HiFi-GAN.
- CPU checkpoint preparation, cached GitHub Actions setup, male/female speech, recorded audio override, deliberate eSpeak fallback and silent mode.
- Separate narration WAV, bounded speed correction and seven local unit tests.
- Actual checkpoint inference and voice quality require GitHub Actions verification.
## V0.1.0
- Original 2D art, JSON scene renderer, preliminary eSpeak voice, 60-second MP4.
- Immutable prior code snapshot: fd3740bf47c43b5d0730a429be3d39ea1f8928cb.
