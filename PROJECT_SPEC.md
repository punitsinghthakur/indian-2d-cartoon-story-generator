# Indian 2D Cartoon Story Generator

Target release: V1.0.0 (not yet implemented).

Goal: script-driven original Indian 2D cutout cartoon videos with detailed painted backgrounds, reusable articulated characters, animals, birds, native Hindi narration and dialogue, lip sync, camera motion and scene transitions. No paid APIs or 3D rendering. GitHub Actions CPU rendering, FFmpeg MP4 artifacts. Keep Horror Story and Untold Story independent.

## Acceptance criteria
- 60-second prototype, 1920x1080, 30 fps.
- Five characters, three animals, eight to ten backgrounds, 15–20 reusable actions.
- Original or appropriately licensed assets with attribution and consistent style.
- JSON scene schema with timed actions, camera and dialogue.
- Validate script and asset references before rendering.
- Test Hindi pronunciation, lip sync and narration/action timing.
- Run integration tests in GitHub Actions and upload preview MP4 and QA report.
- Compare preview with reference style; do not claim visual parity before review.
- Preserve released versions separately.

## Status
V0.1.0 development milestone: original painted backgrounds (4), 3 human characters and 3 animals/birds, transparent pose sprites, JSON scene renderer and basic Hindi eSpeak/recorded audio interface. Local visual QA: 60s, 1280x720, 24fps silent MP4 verified; 4 unit tests pass. GitHub Actions workflow for 1080p/30fps with eSpeak narration completed successfully (run 50773994537, artifact indian-cartoon-preview, artifact 17426128169). Narration quality has not been listened to or verified. Reference quality, native neural Hindi, articulated limbs, smooth animation and phoneme lip sync remain unverified or unimplemented. Prototype snapshot: fd3740bf47c43b5d0730a429be3d39ea1f8928cb.

## V0.1.1 voice upgrade
AI4Bharat Indic-TTS Hindi FastPitch and HiFi-GAN is now the default voice backend, running on CPU with official v1 checkpoints. eSpeak remains an explicit fallback. Male/female speakers, recorded WAV override and separate narration.wav supported. GitHub Actions run 50777059017 completed successfully; artifact 17428360343 (indian-cartoon-preview) uploaded. Seven local unit tests and GitHub workflow tests passed. Voice quality has not been independently listened to; phoneme lip sync and skeletal motion remain outstanding. Code snapshot: d79cad561332f748772a8584a606cf3be8396665.

## V0.1.2 Sanatan automatic voice configuration
Ported voice-resolution behavior from Sanatan fix/indictts-default-v4.2.3 (07984fc9d691dbb85d30ffe810bc7093ba31d474): default Indic-TTS, male narrator, automatic character gender, per-story and named profiles, line overrides and model speaker lookup, plus Hindi punctuation normalization and release checksum verification. Separate 2D project; only Indic-TTS profile fields were ported, not unrelated engines or animation code. 13 local and CI tests pass; GitHub Actions run 50779319077 completed successfully, artifact 17429145279 includes video, narration and voice-plan JSON. Code snapshot 0965ac3ccb9913aab4c5875da33e8906f7846d15. Perceptual voice quality and true lip sync still require review.
