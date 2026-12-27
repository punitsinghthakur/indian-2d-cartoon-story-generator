"""Optional Hindi CPU synthesis. Only the explicit setup command downloads files."""
import hashlib
from pathlib import Path
import subprocess
import tempfile
import wave

import numpy as np

from cartoon.paths import PROJECT_ROOT
from cartoon.voice.voice import normalize_speech

ROOT = PROJECT_ROOT / 'models' / 'kokoro'
RELEASE = 'https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/'
FILES = {
    'kokoro-v1.0.onnx': '7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5',
    'voices-v1.0.bin': 'bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d',
}
VOICES = {'male': ('hm_omega', 'hm_psi'), 'female': ('hf_alpha', 'hf_beta')}


def verified(path):
    if not path.is_file():
        return False
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest() == FILES[path.name]


def prepare(root=ROOT):
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=root) as td:
        for filename in FILES:
            target = root / filename
            if not verified(target):
                temp = Path(td) / filename
                subprocess.run(['curl', '-fL', '--retry', '3', '--connect-timeout', '30',
                                RELEASE+filename, '-o', str(temp)], check=True)
                if not verified(temp):
                    raise ValueError(f'Unexpected Kokoro checkpoint: {filename}')
                temp.replace(target)


def speaker(gender, requested):
    name = requested or VOICES[gender][0]
    if name not in VOICES[gender]:
        raise ValueError(f'Choose a Hindi Kokoro {gender} voice from {VOICES[gender]}')
    return name


class KokoroVoice:
    def __init__(self, root=ROOT):
        if not all(verified(root / f) for f in FILES):
            raise RuntimeError('Missing or changed Kokoro files. Run python -m cartoon.voice.kokoro')
        try:
            import onnxruntime as ort
            from kokoro_onnx import Kokoro
        except ImportError as exc:
            raise RuntimeError('Install requirements-kokoro.txt in a separate environment') from exc
        config = ort.SessionOptions()
        config.intra_op_num_threads = 2
        config.inter_op_num_threads = 1
        session = ort.InferenceSession(str(root / 'kokoro-v1.0.onnx'), config,
                                       providers=['CPUExecutionProvider'])
        self.model = Kokoro.from_session(session, str(root / 'voices-v1.0.bin'))

    def synthesize(self, text, path, gender, requested=None):
        samples, rate = self.model.create(normalize_speech(text), voice=speaker(gender, requested),
                                          lang='hi', clause_pause=.14, sentence_pause=.29)
        if not samples.size or not np.isfinite(samples).all() or np.max(np.abs(samples)) < 1e-5:
            raise RuntimeError('Invalid Kokoro audio')
        with wave.open(str(path), 'wb') as out:
            out.setparams((1, 2, rate, 0, 'NONE', 'not compressed'))
            out.writeframes((np.clip(samples, -1, 1)*32767).astype('<i2').tobytes())


if __name__ == '__main__':
    prepare()
