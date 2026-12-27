"""Mix author-supplied PCM WAV beds under the measured dialogue."""
from pathlib import Path
import wave

import numpy as np

from cartoon.story.pacing import RATE


def validate(item):
    if not isinstance(item, dict) or set(item)-{'audio', 'volume', 'duck'}:
        raise ValueError('music requires audio and accepts volume and duck')
    audio = item.get('audio')
    if (not isinstance(audio, str) or Path(audio).suffix.lower() != '.wav'
            or Path(audio).is_absolute() or '..' in Path(audio).parts):
        raise ValueError('music.audio must be a relative .wav path inside the story folder')
    for key in ('volume', 'duck'):
        value = item.get(key, 0)
        if type(value) not in (int, float) or not 0 <= value <= 1:
            raise ValueError(f'music.{key} must be 0..1')


def path_for(item, story_dir):
    validate(item)
    root = Path(story_dir).resolve()
    path = (root/item['audio']).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('Music file missing or outside story folder')
    return path


def bed(scene, story_dir):
    """Play once, with short boundary fades and smooth gain around each line."""
    item = scene['music']
    with wave.open(str(path_for(item, story_dir)), 'rb') as src:
        channels, rate = src.getnchannels(), src.getframerate()
        if src.getsampwidth() != 2 or channels not in (1, 2) or not 8000 <= rate <= 96000:
            raise ValueError('Music needs mono/stereo 16-bit PCM WAV at 8–96 kHz')
        raw = src.readframes(round(scene['duration']*rate))
    samples = np.frombuffer(raw, '<i2').astype(np.float32).reshape(-1, channels).mean(axis=1)/32768
    if not samples.size:
        raise ValueError('Empty music file')
    n = min(round(scene['duration']*RATE), round(len(samples)*RATE/rate))
    track = np.interp(np.arange(n)*rate/RATE, np.arange(len(samples)), samples)
    gain = np.ones(n, dtype=np.float32)
    duck = item.get('duck', .24)
    for line in scene.get('_speech_activity', []):
        a, b = line['start'], line['end']
        left, right = max(0, round((a-.12)*RATE)), min(n, round((b+.32)*RATE))
        if left >= right:
            continue
        curve = np.interp(np.arange(left, right)/RATE, [a-.12, a, b, b+.32], [1, duck, duck, 1])
        gain[left:right] = np.minimum(gain[left:right], curve)
    k = min(n//2, round(.08*RATE))
    if k:
        gain[:k] *= np.linspace(0, 1, k)
        gain[-k:] *= np.linspace(1, 0, k)
    return (track*gain*item.get('volume', .18)).astype(np.float32)
