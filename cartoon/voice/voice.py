"""AI4Bharat Indic-TTS Hindi (FastPitch + HiFi-GAN), loaded once per render."""
from cartoon.paths import PROJECT_ROOT
import json
import os
import tempfile
import unicodedata
from pathlib import Path

DEFAULT_MODEL_DIR = PROJECT_ROOT / "models/v1/hi"
SPEAKERS = {"male", "female"}
MODEL_FILES = (
    "fastpitch/config.json", "fastpitch/best_model.pth", "fastpitch/speakers.pth",
    "hifigan/config.json", "hifigan/best_model.pth",
)

def pick_speaker(names, gender, explicit=None, env=None):
    """Prefer the configured/native gender speaker; never silently cross genders."""
    if gender not in SPEAKERS:
        raise ValueError("Indic-TTS gender must be male or female")
    env = os.environ if env is None else env
    if explicit is not None:
        if names and explicit not in names:
            raise ValueError(f"Unknown Indic-TTS speaker: {explicit}; available: {names}")
        return explicit
    want=env.get("INDICTTS_MALE" if gender=="male" else "INDICTTS_FEMALE",gender)
    if not names or want in names:
        return want
    candidates=[name for name in names if gender in name.lower() and not (gender=="male" and "female" in name.lower())]
    if not candidates:
        raise RuntimeError(f"No {gender} Indic-TTS speaker available: {names}")
    return candidates[0]

def normalize_speech(text):
    return unicodedata.normalize("NFC", text).replace("॥", ".").replace("।", ".").strip()

def missing_files(model_dir):
    return [name for name in MODEL_FILES if not (Path(model_dir)/name).is_file()]

def patched_config(model_dir):
    """Relocate the upstream config's training-time speaker paths."""
    root = Path(model_dir).resolve()
    config = json.loads((root / "fastpitch/config.json").read_text(encoding="utf-8"))
    speaker_file = str(root / "fastpitch/speakers.pth")
    config["speakers_file"] = speaker_file
    config.setdefault("model_args", {})["speakers_file"] = speaker_file
    return config

class IndicVoice:
    def __init__(self, model_dir=DEFAULT_MODEL_DIR):
        root = Path(model_dir).resolve()
        missing = missing_files(root)
        if missing:
            raise RuntimeError(f"Indic-TTS checkpoint missing: {missing}. Run python prepare_indic.py first.")
        try:
            import torch
            from TTS.utils.synthesizer import Synthesizer
        except ImportError as exc:
            raise RuntimeError("Indic-TTS dependencies missing. Install requirements-indic.txt with Python 3.11.") from exc
        # Pin CPU inference and avoid allocating an oversized thread pool.
        torch.set_num_threads(max(1, min(4, int(os.environ.get("INDIC_THREADS", "2")))))
        self.torch = torch
        with tempfile.TemporaryDirectory() as temp:
            config_path = Path(temp) / "fastpitch.json"
            config_path.write_text(json.dumps(patched_config(root), ensure_ascii=False), encoding="utf-8")
            self.model = Synthesizer(
                tts_checkpoint=str(root / "fastpitch/best_model.pth"),
                tts_config_path=str(config_path),
                tts_speakers_file=str(root / "fastpitch/speakers.pth"),
                vocoder_checkpoint=str(root / "hifigan/best_model.pth"),
                vocoder_config=str(root / "hifigan/config.json"),
                use_cuda=False,
            )
        manager=getattr(self.model.tts_model,"speaker_manager",None)
        self.names=list(getattr(manager,"name_to_id",{}))
        print(f"AI4Bharat Indic-TTS Hindi model loaded (CPU); speakers={self.names}", flush=True)

    def synthesize(self, text, output, speaker="male", voice_name=None):
        if speaker not in SPEAKERS:
            raise ValueError("Indic-TTS Hindi speaker must be male or female")
        text = normalize_speech(text)
        selected = pick_speaker(self.names, speaker, voice_name)
        print(f"Indic-TTS speaker: {selected}",flush=True)
        if not text:
            raise ValueError("Empty speech text")
        with self.torch.inference_mode():
            samples = self.model.tts(text=text, speaker_name=selected)
        import numpy as np
        wave = np.asarray(samples, dtype=np.float32)
        if not wave.size or not np.isfinite(wave).all() or np.max(np.abs(wave)) < 1e-5:
            raise RuntimeError("Indic-TTS produced invalid/silent samples")
        self.model.save_wav(samples, str(output))
