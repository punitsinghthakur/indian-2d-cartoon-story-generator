"""Distinct character voices from the two native Hindi speakers (V0.4.22).

size    below 1 = bigger, deeper person; above 1 = smaller, younger person
speed   speaking rate relative to the native voice
extra   optional fixed FFmpeg filters (age tremor, tone, ghostly echo)
model   use the other native speaker as the starting voice

Applied after synthesis and before pause trimming and lip sync, so timing and
mouths follow the final sound. Recorded audio is never altered.
"""
RATE=22050
STYLES={
 'samanya':dict(size=1.,speed=1.),
 'bhaari':dict(size=.88,speed=.94,extra='bass=g=3:f=160'),
 'yuvak':dict(size=1.06,speed=1.03),
 'buzurg':dict(size=.94,speed=.86,extra='vibrato=f=5.2:d=0.10,treble=g=-3'),
 'tantrik':dict(size=.78,speed=.92,extra='bass=g=5:f=130,aecho=0.8:0.7:70|140:0.28|0.16'),
 'bhoot':dict(size=.86,speed=.88,extra='aecho=0.8:0.75:90|190:0.34|0.20'),
 'bachcha':dict(size=1.20,speed=1.04,extra='treble=g=1',model='female'),
 'bachchi':dict(size=1.26,speed=1.03,extra='treble=g=1',model='female'),
 'boodhi':dict(size=.86,speed=.88,extra='vibrato=f=5.6:d=0.12,treble=g=-2'),
 'bhootiya':dict(size=.95,speed=.88,extra='aecho=0.8:0.75:90|190:0.34|0.20'),
}
def check(name,where='voice style'):
    if name not in STYLES:raise ValueError(f'{where}: unknown voice style {name!r}; use {sorted(STYLES)}')
    return name

def filters(name, variant=0):
    """FFmpeg chain, or None when the native voice is wanted."""
    s=STYLES[check(name)]
    if variant:
        s = {**s, "size": s["size"] * 1.045**variant}
    if s['size']==1. and s['speed']==1. and 'extra' not in s:return None
    # Resampling moves pitch and vocal-tract colour together; atempo then
    # restores the requested speaking rate.
    chain=[f'aresample={RATE}',f"asetrate={round(RATE*s['size'])}",f'aresample={RATE}',f"atempo={s['speed']/s['size']:.4f}"]
    return ','.join(chain+([s['extra']] if 'extra' in s else []))

def match_level(styled,native):
    """Same loudness as the native line; filters must not make anyone shout."""
    import numpy as np
    a=float(np.sqrt(np.mean(native**2)));b=float(np.sqrt(np.mean(styled**2)))
    if b<1e-7:raise RuntimeError('Voice style produced silence')
    out=styled*(a/b);peak=float(np.abs(out).max());return out*(.97/peak) if peak>.97 else out
