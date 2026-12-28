"""Opt-in delivery for generated dialogue, independent of the TTS backend."""

import numpy as np


# Relative duration, pitch in semitones from onset to release, deliberate pause.
# Keep the shifts small so character identity survives a change of emotion.
DELIVERY = {
    'neutral':   (1., (0., 0., 0., 0., 0.), .23),
    'happy':     (.97, (.4, 1.65, .35, 1.2, .65), .21),
    'sad':       (1.17, (-.4, -.8, -1.4, -.9, -2.1), .39),
    'angry':     (.94, (1.4, .25, -.6, .55, -1.65), .17),
    'scared':    (.9, (1.1, 1.9, 1.3, 1.75, 1.2), .33),
    'surprised': (1.04, (2.9, 1.1, -.3, .1, 2.3), .31),
}
# V0.5.9: fear trembles, surprise jumps. A scared voice gets a slow, uneven
# vibrato and a matching loudness tremor: (vibrato Hz, depth in semitones,
# tremor Hz, tremor depth). A surprised line starts high and loud: the share
# of the line its onset accent covers and the extra gain at the very start.
TREMOR = {'scared': (6.3, .6, 8.4, .18)}
ONSET = {'surprised': (.22, .3)}


def controls(line):
    """Validate optional JSON before loading any model."""
    result = {}
    if 'emotion' in line:
        emotion = line['emotion']
        if not isinstance(emotion, str) or emotion not in DELIVERY:
            raise ValueError(f'emotion must be one of {sorted(DELIVERY)}')
        result['emotion'] = emotion
    if 'pause_after' in line:
        pause = line['pause_after']
        if type(pause) not in (int, float) or not 0 <= pause <= 2:
            raise ValueError('pause_after must be 0..2 seconds')
        result['pause_after'] = pause
    if 'spoken_text' in line:
        text = line['spoken_text']
        if not isinstance(text, str) or not text.strip():
            raise ValueError('spoken_text needs a nonempty pronunciation')
        result['spoken_text'] = text.strip()
    return result


def utterance(line):
    return line['spoken_text'].strip() if 'spoken_text' in line else line['text']


def tempo_filter(emotion):
    """Compensate the mean pitch shift so pace and register are independent."""
    duration, contour, _ = DELIVERY[emotion]
    mean = (sum(contour) - (contour[0]+contour[-1])/2)/(len(contour)-1)
    return f'atempo={1/(duration*2**(mean/12)):.6f}'


def inflect(samples, emotion, text, rate=None):
    """Smooth, continuous pitch and stress over the utterance, with no cuts."""
    if emotion == 'neutral' or len(samples) < 2:
        return samples
    if rate is None:
        from cartoon.story.pacing import RATE as rate
    _, contour, _ = DELIVERY[emotion]
    shape = np.array(contour)
    if text.rstrip().endswith('?'):
        shape[-1] += .45
    # Integrate the pitch ratio to get a monotone sampling clock. Interpolate
    # at sparse control points to keep the working memory small on long lines
    # (dense enough to carry a tremor: at least 160 points a second).
    seconds = len(samples)/rate
    u = np.linspace(0., 1., max(513, round(seconds*160)+1))
    pitch = np.interp(u, np.linspace(0., 1., len(shape)), shape)
    accent = pitch-pitch.mean()
    gain = 1+.085*accent
    if emotion in TREMOR:
        hz, depth, tremor_hz, tremor = TREMOR[emotion]
        t = u*seconds
        # An uneven rate (a slow drift of the vibrato speed) sounds shaky,
        # not like a singer's vibrato. Deterministic: same line, same take.
        phase = 2*np.pi*hz*(t+.18*np.sin(2*np.pi*.7*t)/(2*np.pi*.7))
        pitch = pitch+depth*np.sin(phase)
        gain = gain*(1-tremor*(.5+.5*np.sin(2*np.pi*tremor_hz*t+1.3)))
    if emotion in ONSET:
        share, boost = ONSET[emotion]
        gain = gain*(1+boost*np.clip(1-u/share, 0, 1)**2)
    clock = np.cumsum(np.exp2(-pitch/12))
    clock = (clock-clock[0])*(len(samples)-1)/(len(u)-1)
    out_time = np.arange(round(clock[-1])+1)
    source_time = np.interp(out_time, clock, u*(len(samples)-1))
    data = np.interp(source_time, np.arange(len(samples)), samples)
    # Stress on pitch accents (and the tremor or onset), never on quiet gaps.
    data *= np.interp(out_time, clock, gain)
    return data.astype(np.float32)


def pause_limit(line, default):
    if 'emotion' not in line or line.get('audio'):
        return default
    return DELIVERY[line['emotion']][2]


def phrase_pauses(samples, emotion, text, rate):
    """Extend quiet punctuation boundaries. Never split a voiced syllable."""
    from cartoon.story.pacing import envelope
    from cartoon.voice.lipsync import phrases, quiet_runs
    rows = phrases(text)
    if len(rows) < 2 or emotion == 'neutral':
        return samples
    gap = {'happy': .14, 'scared': .26, 'surprised': .25, 'angry': .09, 'sad': .32}[emotion]
    runs = quiet_runs(envelope(samples, rate, 100), threshold=.09, minimum=3)
    weights = np.array([sum(unit[2] for unit in row) for row in rows])
    parts, last, prev = [], 0, 0
    for fraction in np.cumsum(weights)[:-1]/weights.sum():
        expected = fraction*len(samples)/rate
        candidates = [(abs((a+b)/200-expected), a, b) for a, b in runs if a > last]
        if not candidates:
            break
        distance, a, b = min(candidates)
        if distance > min(.28, .14*len(samples)/rate):
            continue
        last = b
        extra = round((gap-(b-a)/100)*rate)
        if extra > 0:
            # Keep the actual cut at the quietest sample.
            lo, hi = a*round(rate/100), b*round(rate/100)
            cut = lo+int(np.argmin(np.abs(samples[lo:hi])))
            parts.extend([samples[prev:cut], np.zeros(extra, dtype=samples.dtype)])
            prev = cut
    return np.concatenate([*parts, samples[prev:]]) if parts else samples


def remove_dc_burst(samples, rate):
    """Silence a flat DC pulse at synthesis onset, never a voiced attack."""
    prefix = samples[:round(.15*rate)]
    active = np.abs(prefix) > .18
    edges = np.flatnonzero(np.diff(np.r_[False, active, False]))
    if len(edges) >= 2:
        start, end = edges[:2]
        if (start < rate*.012 and rate*.015 < end-start < rate*.11
                and np.ptp(prefix[start:end]) < .025
                and np.max(np.abs(prefix[:start]), initial=0) < .03
                and end < len(prefix) and abs(prefix[end]) < .03):
            samples = samples.copy()
            samples[start:end] = 0
    return samples
