"""Hindi viseme timing for multi-view dialogue (V0.4.19).

Devanagari text is converted to an ordered list of mouth shapes and placed
over the *measured voiced time* of the actual narration envelope. Punctuation
is matched to real pauses. This is text-guided timing, NOT a forced phoneme
aligner: individual sounds may be a few frames early or late.

Every shape is (opening 0..1, width -1 rounded .. +1 spread).
"""
from bisect import bisect_right
from functools import lru_cache
import math,re,unicodedata

CLOSED=(0.,0.)
VOWELS={'a':(.46,.10,.8),'aa':(.92,.08,1.6),'i':(.28,.70,.9),'ii':(.32,.95,1.5),
        'u':(.24,-.80,.9),'uu':(.27,-1.,1.5),'e':(.44,.70,1.4),'ai':(.62,.45,1.5),
        'o':(.46,-.75,1.4),'au':(.62,-.50,1.5),'oo':(.74,-.35,1.4),'ri':(.26,.45,1.)}
INDEPENDENT=dict(zip('अआइईउऊएऐओऔऑऋऍ',('a','aa','i','ii','u','uu','e','ai','o','au','oo','ri','ai')))
MATRA=dict(zip('ािीुूेैोौॉृॅ',('aa','i','ii','u','uu','e','ai','o','au','oo','ri','ai')))
CONSONANTS={}
for chars,shape in (('पफबभम',(0.,0.,.8)),            # lips must meet
                    ('व',(.10,-.35,.6)),
                    ('तथदधनटठडढणलरळ',(.20,.15,.6)),
                    ('सज़ज',(.14,.45,.7)),
                    ('चछझञय',(.18,.40,.7)),('शष',(.18,-.35,.8)),
                    ('कखगघङह',(.30,.05,.6))):
    for c in chars:
        if c!='\u093c':CONSONANTS[c]=shape
FA=(.08,.10,.8)                                       # फ़: lip against teeth
LATIN={'a':'a','e':'e','i':'i','o':'o','u':'u'}
VIRAMA='\u094d';NUKTA='\u093c'
PAUSE=re.compile(r'[।॥,;:!?.…—–\n]+')

def _word(word):
    """Consonant/vowel units with basic Hindi schwa deletion."""
    word=unicodedata.normalize('NFD',word);units=[];i=0
    while i<len(word):
        c=word[i];i+=1
        if c in INDEPENDENT:units.append([None,INDEPENDENT[c],False])
        elif c in CONSONANTS:
            shape=CONSONANTS[c]
            if i<len(word) and word[i]==NUKTA:
                shape=FA if c=='फ' else shape;i+=1
            if i<len(word) and word[i]==VIRAMA:units.append([shape,None,False]);i+=1
            elif i<len(word) and word[i] in MATRA:units.append([shape,MATRA[word[i]],False]);i+=1
            else:units.append([shape,'a',True])
        elif c.lower() in LATIN:units.append([None,LATIN[c.lower()],False])
        elif c.isascii() and c.isalpha():
            units.append([(0.,0.,.7) if c.lower() in 'pbm' else (.18,.1,.5),None,False])
        elif c.isdigit():units.append([(.2,.1,.6),'e',False])
    if len(units)>1 and units[-1][2]:units[-1][1]=None
    # Medial inherent vowel drops between two syllables that keep theirs.
    for k in range(len(units)-2,0,-1):
        if units[k][2] and units[k][1] and units[k-1][1] and units[k+1][0] and units[k+1][1]:units[k][1]=None
    out=[]
    for consonant,vowel,_ in units:
        if consonant:out.append(consonant)
        if vowel:out.append(VOWELS[vowel])
    return out

@lru_cache(maxsize=256)
def phrases(text):
    """Tuple of phrases, each a tuple of (opening, width, relative duration)."""
    text=unicodedata.normalize('NFC',text).replace('\u200d','').replace('\u200c','')
    rows=[]
    for part in PAUSE.split(text):
        shapes=[v for w in part.split() for v in _word(w)]
        if shapes:rows.append(tuple(shapes))
    return tuple(rows)

def quiet_runs(envelope,threshold=.07,minimum=2):
    runs=[];start=None
    for i,v in enumerate(tuple(envelope)+(1.,)):
        if v<threshold and start is None:start=i
        elif v>=threshold and start is not None:
            if i-start>=minimum and start>0 and i<len(envelope):runs.append((start,i))
            start=None
    return runs

@lru_cache(maxsize=256)
def timeline(text,envelope,hz):
    """Ordered (start,end,opening,width) relative to the line's first sample."""
    rows=phrases(text);n=len(envelope)
    if not rows or not n:return ()
    voiced=[0.]
    for v in envelope:voiced.append(voiced[-1]+(1. if v>=.07 else .02))
    def when(amount):                                 # voiced amount -> seconds
        i=min(n-1,max(0,bisect_right(voiced,amount)-1))
        return (i+min(1.,(amount-voiced[i])/(voiced[i+1]-voiced[i])))/hz
    weights=[sum(s[2] for s in r) for r in rows];total=sum(weights)
    # Choose the nearest real pause for each punctuation mark, in order.
    bounds=[0.];runs=quiet_runs(envelope);used=-1;acc=0.
    for w in weights[:-1]:
        acc+=w;expected=voiced[-1]*acc/total;target=when(expected)
        near=[(abs((a+b)/2/hz-target),k) for k,(a,b) in enumerate(runs) if k>used]
        best=min(near) if near else (9.,0)
        if best[0]<=.55:
            used=best[1];a,b=runs[used];bounds.append(max(bounds[-1]+.01,(voiced[a]+voiced[b])/2))
        else:bounds.append(max(bounds[-1]+.01,expected))
    bounds.append(max(voiced[-1],bounds[-1]+.01));out=[]
    for row,w,a,b in zip(rows,weights,bounds,bounds[1:]):
        cursor=a
        for o,width,d in row:
            nxt=cursor+(b-a)*d/w;out.append((when(cursor),max(when(cursor)+1e-4,when(nxt)),o,width));cursor=nxt
    return tuple(out)

def _smooth(v):
    v=max(0.,min(1.,v));return v*v*(3-2*v)

def energy(envelope,hz,t):
    q=t*hz-.5;i=math.floor(q);f=q-i;n=len(envelope)
    return envelope[min(n-1,max(0,i))]*(1-f)+envelope[min(n-1,max(0,i+1))]*f

def line_shape(line,t,*,articulate=False):
    """Mouth (opening,width) for scene time t inside one spoken line."""
    env=tuple(line.get('envelope') or ());hz=line.get('hz',25);local=t-line['start']
    if not env:return CLOSED
    loud=energy(env,hz,local);marks=timeline(line.get('text') or '',env,hz)
    if not marks:return (min(1.,loud*.8),0.)          # old activity without text
    k=max(0,min(len(marks)-1,bisect_right([m[0] for m in marks],local)-1))
    a,b,o,w=marks[k];q=(local-a)/(b-a)
    if articulate:
        # A short प/ब/म can fall between two video frames. Keep a closed
        # contact for 70 ms where possible, without moving the rest of the line.
        for start,end,opening,_ in marks[max(0,k-1):k+2]:
            pad=max(0.,(.070-(end-start))/2)
            if opening == 0 and start-pad <= local <= end+pad:
                return CLOSED
        if loud < .07:
            return CLOSED
    # Hold the centre of each sound and blend across its edges.
    edge=.22 if o==0 else .36
    if q<edge and k:p=marks[k-1];f=.5+.5*_smooth(q/edge)
    elif q>1-edge and k+1<len(marks):p=marks[k+1];f=.5+.5*_smooth((1-q)/edge)
    else:p=marks[k];f=1.
    o=o*f+p[2]*(1-f);w=w*f+p[3]*(1-f)
    gate=_smooth(loud/.16)                            # silence closes the lips
    return o*gate*(.62+.38*min(1.,loud*1.25)),w*gate

def mouth_state(scene,actor_id,t,rest=None,roll=.12,*,articulate=False):
    """None means show the untouched painted mouth. Otherwise (opening,width).
    A short pre/post-roll morphs from the painted resting shape."""
    rest=rest or CLOSED
    for line in scene.get('_speech_activity',[]):
        if line['character']!=actor_id:continue
        s,e=line['start'],line['end']
        if s<=t<e:
            shape=line_shape(line,t,articulate=articulate);f=min(_smooth((t-s)/.06+.5),_smooth((e-t)/.06+.5))
        elif s-roll<t<s:shape=CLOSED;f=.5*_smooth((t-s+roll)/roll)
        elif e<=t<e+roll:shape=CLOSED;f=.5*_smooth((e+roll-t)/roll)
        else:continue
        return tuple(r*(1-f)+v*f for r,v in zip(rest,shape))
    return None

def head_motion(scene,actor_id,t):
    """Restrained (tilt,nod) in -1..1 / 0..1 while this actor speaks."""
    phase=(sum((i+1)*ord(c) for i,c in enumerate(actor_id))%23)/23
    for line in scene.get('_speech_activity',[]):
        s,e=line['start'],line['end']
        if line['character']!=actor_id or not s<=t<e or not line.get('envelope'):continue
        env=tuple(line['envelope']);hz=line.get('hz',25);ease=_smooth((t-s)/.35)*_smooth((e-t)/.35)
        near=[energy(env,hz,t-s+k*.06) for k in range(-4,5)]
        slow=sum(near)/len(near)
        return math.sin(math.tau*(.42*(t-s)+phase))*ease,slow*ease*(.5+.5*math.sin(math.tau*(.9*(t-s)+phase)))
    return 0.,0.
