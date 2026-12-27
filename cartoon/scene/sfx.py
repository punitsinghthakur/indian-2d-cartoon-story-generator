"""Original procedurally generated horror ambience and stingers (V0.4.20).

No recordings, samples or network. Deterministic mono float audio. SFX are
mixed under the narration after lip-sync timing has been measured, so they
never move a mouth and never change the saved narration track.
"""
from functools import lru_cache
import math
import numpy as np

RATE=22050
LOOPS={'sfx_wind_howl','sfx_cricket_night','sfx_heartbeat_fast','sfx_ghost_whisper'}

def _noise(n,seed):return np.random.default_rng(seed).standard_normal(n)

def _band(x,lo,hi,soft=.25):
    """Zero-phase band filter with soft edges."""
    f=np.fft.rfftfreq(len(x),1/RATE)+1e-6;a=np.clip((np.log2(f/lo)/soft)+1,0,1)*np.clip((np.log2(hi/f)/soft)+1,0,1)
    return np.fft.irfft(np.fft.rfft(x)*a,len(x))

def _t(seconds):return np.arange(round(seconds*RATE))/RATE

def _sweep(freq):return np.sin(2*np.pi*np.cumsum(freq)/RATE)

def _loop(x,fade=.6):
    """Crossfade the tail into the head: no click when repeated."""
    n=round(fade*RATE);r=np.linspace(0,1,n);out=x[:-n].copy();out[:n]=x[:n]*np.sqrt(r)+x[-n:]*np.sqrt(1-r);return out

def _wind():
    t=_t(8.6);x=np.zeros(len(t))
    for k,(f,seed) in enumerate(((330,1),(520,2),(760,3))):
        gust=.5+.5*np.sin(2*np.pi*t/(3.1+k*.9)+k*1.7);x+=_band(_noise(len(t),seed),f*.92,f*1.09,.12)*gust**2*(1-.2*k)*3
    return _loop(x+_band(_noise(len(t),4),70,420)*.55)

def _cricket():
    t=_t(6.4);out=np.zeros(len(t))
    for f,rate,off,g in ((4300,2.1,0,.7),(4720,1.6,.23,.45),(3900,1.25,.5,.35)):
        q=(t*rate+off)%1;out+=np.sin(2*np.pi*f*t)*np.clip(np.sin(2*np.pi*q*4/.5),0,1)*(q<.5)*g
    return _loop(out*.5+_band(_noise(len(t),8),180,900)*.10,.4)

def _heart():
    out=np.zeros(round(.62*4*RATE))
    for b in range(4):
        for off,g in ((0,1.),(.19,.72)):
            t=_t(.20);x=_sweep(64-24*t/.2)*np.exp(-t*21)*np.minimum(1,t/.006)*g+_band(_noise(len(t),9+b),60,190)*np.exp(-t*40)*.3*g
            i=round((b*.62+off)*RATE);out[i:i+len(x)]+=x
    return out

def _whisper():
    t=_t(6.5);x=np.zeros(len(t));rng=np.random.default_rng(31);env=np.zeros(len(t));i=0.2
    while i<5.8:
        d=rng.uniform(.10,.30);env+=np.exp(-((t-i-d/2)/(d*.42))**2)*rng.uniform(.4,1);i+=d+rng.uniform(.03,.32)
    for f,g,s in ((900,.7,11),(1900,1.,12),(3300,.8,13)):x+=_band(_noise(len(t),s),f*.75,f*1.3)*g
    x*=env;d=round(.17*RATE);e=x.copy();e[d:]+=x[:-d]*.45;e[2*d:]+=x[:-2*d]*.25;return _loop(e,.4)

def _owl():
    out=np.zeros(round(2.5*RATE))
    for start,d,g in ((.05,.28,.7),(.55,.20,.6),(.86,.95,1.)):
        t=_t(d);f=392+22*np.sin(np.pi*t/d)-26*(t/d)**3;x=(_sweep(f)+.22*_sweep(2*f)+.05*_band(_noise(len(t),3),300,900))*np.sin(np.pi*np.clip(t/d,0,1))**.6*g
        i=round(start*RATE);out[i:i+len(x)]+=x
    d=round(.23*RATE);e=out.copy();e[d:]+=out[:-d]*.28;return e

def _door():
    t=_t(2.7);rate=17+30*np.sin(np.pi*t/2.7)**2+9*np.sin(2*np.pi*1.7*t);p=np.cumsum(rate)/RATE;hit=np.diff(np.floor(p),prepend=0)
    out=np.zeros(len(t))
    for f,q,g in ((420,.035,.8),(870,.022,1.),(1490,.014,.7),(2350,.009,.4)):
        k=_t(.12);ring=np.sin(2*np.pi*f*k)*np.exp(-k/q);out+=np.convolve(hit,ring)[:len(t)]*g
    return out*np.sin(np.pi*np.clip(t/2.7,0,1))**.5

def _thunder():
    t=_t(4.6);crack=_band(_noise(len(t),21),300,5200)*np.exp(-t*9)*(1+.8*np.sign(np.sin(2*np.pi*23*t)));roll=np.zeros(len(t))
    for d,g,s in ((.05,1.,22),(.7,.8,23),(1.5,.6,24),(2.3,.35,25)):roll+=_band(_noise(len(t),s),28,170)*np.clip((t-d)/.09,0,1)*np.exp(-np.clip(t-d,0,None)*1.5)*g*3.4
    return crack*.9+roll

def _ghungroo():
    out=np.zeros(round(2.6*RATE));rng=np.random.default_rng(44)
    for step in range(5):
        for _ in range(9):
            t=_t(.26);f=rng.uniform(3300,6900);x=(np.sin(2*np.pi*f*t)+.5*np.sin(2*np.pi*f*1.52*t))*np.exp(-t*rng.uniform(17,30))*rng.uniform(.3,1)
            i=round((step*.47+rng.uniform(0,.075))*RATE);out[i:i+len(x)]+=x[:len(out)-i]
    return out

def _glass():
    out=np.zeros(round(1.7*RATE));rng=np.random.default_rng(55);t=_t(.12);out[:len(t)]+=_noise(len(t),5)*np.exp(-t*50)*1.6
    for _ in range(46):
        t=_t(.3);f=rng.uniform(2100,8800);i=round(min(1.35,rng.exponential(.22))*RATE);x=np.sin(2*np.pi*f*t)*np.exp(-t*rng.uniform(14,50))*rng.uniform(.15,.8);out[i:i+len(x)]+=x[:len(out)-i]
    return out

def _violin():
    t=_t(1.7);out=np.zeros(len(t))
    for f in (1244,1319,1397,1480,1568):
        g=f*(1+.012*np.sin(2*np.pi*6.8*t+f)+.05*np.clip(1-t/.12,0,1))
        for h in range(1,6):out+=_sweep(g*h)/h**1.1
    return out*np.minimum(1,t/.012)*np.exp(-np.clip(t-.9,0,None)*4.5)*(.8+.2*np.sin(2*np.pi*13*t))

MAKERS={'sfx_wind_howl':(_wind,.34),'sfx_cricket_night':(_cricket,.16),'sfx_heartbeat_fast':(_heart,.80),'sfx_ghost_whisper':(_whisper,.34),
        'sfx_owl_hoot':(_owl,.50),'sfx_creaking_door':(_door,.45),'sfx_thunder_crack':(_thunder,.85),'sfx_ghungroo_anklet':(_ghungroo,.36),
        'sfx_glass_break':(_glass,.55),'sfx_sudden_violin_screech':(_violin,.50)}

@lru_cache(maxsize=16)
def sound(name):
    make,peak=MAKERS[name];x=np.asarray(make(),dtype=np.float32);x-=x.mean()
    return x/max(1e-6,float(np.abs(x).max()))*peak

def validate(item,scene):
    """Schema for one scene sfx entry."""
    if not isinstance(item,dict) or set(item)-{'asset','at','until','volume'}:raise ValueError('sfx entries support asset, at, until and volume')
    v=item.get('volume',1.)
    if isinstance(v,bool) or not isinstance(v,(int,float)) or not 0<v<=1.5:raise ValueError('sfx volume must be 0..1.5')
    at=item.get('at',0);lines=len(scene.get('speech',[]))
    if isinstance(at,dict):
        if not isinstance(at.get('line'),int) or not 1<=at['line']<=lines or at.get('edge','start') not in ('start','end') or set(at)-{'line','edge','offset'} or not isinstance(at.get('offset',0),(int,float)):raise ValueError('sfx speech cue needs a valid line and edge')
    elif isinstance(at,bool) or not isinstance(at,(int,float)) or not 0<=at<1:raise ValueError('sfx at must be a scene fraction below 1 or a speech cue')
    if 'until' in item and (isinstance(at,dict) or not isinstance(item['until'],(int,float)) or not at<item['until']<=1):raise ValueError('sfx until must follow at')

def mix(scenes,resolve=lambda name:name):
    """Whole-story SFX track. Quieter while anyone speaks."""
    from cartoon.story.choreography import cue_time
    total=round(sum(s['duration'] for s in scenes)*RATE);out=np.zeros(total,dtype=np.float32);base=0.
    for s in scenes:
        n=round(s['duration']*RATE);track=np.zeros(n,dtype=np.float32)
        for item in s.get('sfx',[]):
            name=resolve(item['asset']);x=sound(name);start=min(n-1,round(cue_time(item.get('at',0),s)*RATE));end=min(n,round(item['until']*n)) if 'until' in item else n
            room=end-start
            if name in LOOPS:x=np.tile(x,math.ceil(room/len(x)))
            x=x[:room].copy();k=min(len(x)//2,round((.25 if name in LOOPS else .02)*RATE))
            if k:
                if name in LOOPS:x[:k]*=np.linspace(0,1,k)
                x[-k:]*=np.linspace(1,0,k)
            track[start:start+len(x)]+=x*item.get('volume',1.)
        duck=np.ones(n,dtype=np.float32)
        for line in s.get('_speech_activity',[]):
            duck[max(0,round(line['start']*RATE)):round(line['end']*RATE)]=s.get('sfx_duck', .60)
        k=round(.16*RATE);smooth=np.convolve(np.pad(duck,(k,k),'edge'),np.ones(k)/k,'same')[k:-k][:n]
        i=round(base*RATE);m=min(n,total-i);out[i:i+m]+=(track*smooth)[:m];base+=s['duration']
    return out
