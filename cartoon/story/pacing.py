"""Duration-driven speech timing, pause compaction, and mouth activity."""
import math
import numpy as np

RATE = 22050

def _quiet_runs(mask):
    changes=np.flatnonzero(np.diff(np.r_[False,mask,False]))
    return [(int(a),int(b)) for a,b in zip(changes[::2],changes[1::2])]

def compact_silences(samples, rate=RATE, max_pause=.23, edge_pad=.045):
    """Trim leading/trailing dead air; retain short natural speech pauses.

    RMS detection is on 10 ms blocks with a conservative threshold.
    Only low-energy runs longer than max_pause are shortened.
    """
    if not .08 <= max_pause <= 1.0:raise ValueError("maxSentencePause must be 0.08–1.0 seconds")
    data=np.asarray(samples,dtype=np.float32)
    block=max(1,round(rate*.01))
    if not len(data):
        raise ValueError("Empty speech")
    padded=np.pad(data,(0,(-len(data))%block))
    rms=np.sqrt(np.mean(padded.reshape(-1,block)**2,axis=1))
    threshold=max(.00065,float(np.max(rms))*.016)
    voiced=np.flatnonzero(rms>threshold)
    if not len(voiced):
        raise ValueError("Silent speech")
    pad=round(edge_pad*rate)
    left=max(0,int(voiced[0])*block-pad)
    right=min(len(data),(int(voiced[-1])+1)*block+pad)
    cap=max(1,round(max_pause*rate))
    parts=[]; prev=left; removed=0
    for a,b in _quiet_runs(rms<=threshold):
        a=max(left,a*block); b=min(right,b*block)
        if b-a>cap and a>left and b<right:
            # Keep the quiet material adjacent to both speech boundaries.
            half=cap//2
            parts.append(data[prev:a+half]);prev=b-(cap-half);removed+=b-a-cap
    parts.append(data[prev:right])
    trimmed=np.concatenate(parts)
    return trimmed, {"raw_seconds":round(len(data)/rate,4),"trimmed_seconds":round(len(trimmed)/rate,4),
                     "removed_seconds":round((len(data)-len(trimmed))/rate,4),
                     "internal_pause_removed_seconds":round(removed/rate,4)}

def envelope(samples, rate=RATE, hz=25):
    block=max(1,round(rate/hz)); data=np.asarray(samples,dtype=np.float32)
    if not len(data):return []
    padded=np.pad(data,(0,(-len(data))%block))
    rms=np.sqrt(np.mean(padded.reshape(-1,block)**2,axis=1))
    high=max(.01,float(np.quantile(rms,.90)))
    values=np.clip((rms-.002)/(high*.85),0,1)
    return [round(float(v),3) for v in values]

def pace_scene(scene, clips, plan, cfg, fps):
    """Return runtime scene, local audio chunks, and measured line report."""
    timing=cfg.get("timing","auto")
    if timing not in ("auto","fixed"):raise ValueError("timing must be auto/fixed")
    gap=float(cfg.get("dialogueGap",.24)); lead=float(cfg.get("sceneLead",.19)); tail=float(cfg.get("sceneTail",.19))
    if not all(0<=v<=2 for v in (gap,lead,tail)):raise ValueError("Pacing gaps must be between 0 and 2 seconds")
    old=scene["duration"]
    chunks=[]; reports=[]; activity=[]; cursor=round(lead*RATE)
    for j,(line,clip,opts) in enumerate(zip(scene.get("speech",[]),clips,plan)):
        data,stats=clip
        start=cursor if timing=="auto" else round(line["start"]*RATE)
        if timing=="fixed" and start+len(data)>round(line["end"]*RATE):
            raise ValueError(f"Speech exceeds fixed slot: {line['text']}; use timing=auto or extend end")
        end=start+len(data)
        chunks.append((start,data))
        reports.append({**opts,**stats,"start":round(start/RATE,4),"end":round(end/RATE,4),
                        "gap_from_previous":None if j==0 else round((start-chunks[-2][0]-len(chunks[-2][1]))/RATE,4)})
        activity.append({"character":opts["character"],"start":start/RATE,"end":end/RATE,
                         "envelope":envelope(data),"hz":25,"text":opts.get("spoken_text",line.get("text",""))})
        if "emotion" in opts:activity[-1]["emotion"]=opts["emotion"]
        cursor=end+round(opts.get("pause_after",gap)*RATE)
    actual=old
    if timing=="auto" and chunks:
        actual=math.ceil(max(1.2,scene.get("minimum_duration",0),(chunks[-1][0]+len(chunks[-1][1]))/RATE+tail)*fps)/fps
    new={**scene,"duration":actual,"_speech_activity":activity}
    factor=actual/old if old else 1
    actors=[]
    for actor in scene.get("actors",[]):
        a=dict(actor)
        if timing=="auto" and chunks:
            a["start"]=a.get("start",0)*factor
            if "move_seconds" in a:a["move_seconds"]=max(.2,a["move_seconds"]*factor)
            if "start_on" in a:
                anchor=a["start_on"]; index=anchor["line"]-1
                if not 0<=index<len(reports) or anchor.get("edge","start") not in ("start","end"):
                    raise ValueError("Invalid actor start_on anchor")
                a["start"]=min(actual,max(0,reports[index][anchor.get("edge","start")]+anchor.get("offset",0)))
            if a.get("action") in ("walk","fly","float"):
                a["move_seconds"]=max(.2,min(a.get("move_seconds",actual),actual-a["start"]))
        actors.append(a)
    new["actors"]=actors
    return new,chunks,reports

def active_voice(scene, actor_id, t):
    for a in scene.get("_speech_activity",[]):
        if a["character"]==actor_id and a["start"]<=t<a["end"]:
            v=a["envelope"]; i=min(len(v)-1,max(0,int((t-a["start"])*a["hz"])))
            return v[i] if v else 0
    return 0.0

def is_speaking(scene, actor_id, t):
    return any(a["character"]==actor_id and a["start"]<=t<a["end"] for a in scene.get("_speech_activity",[]))
