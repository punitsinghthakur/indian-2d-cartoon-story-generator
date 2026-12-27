"""Opt-in restrained dialogue emphasis and listener reaction timing.

Uses the exact existing continuous-mesh talk/nod poses. No new joint motion,
voice synthesis, re-timing, or fake lip sync in silent renders.
"""
def smooth(v):
    v=max(0.,min(1.,v));return v*v*(3-2*v)

def natural_pose(actor,scene,t,action,elapsed,amount,mouth):
    """Do not override authored locomotion, explicit gestures or held props."""
    if actor.get("performance")!="natural" or actor.get("held_props") or action not in ("idle","talk"):
        return action,elapsed,amount
    ident=actor.get("id",actor["asset"])
    acts=scene.get("_speech_activity",[])
    for line in acts:
        start,end=line["start"],line["end"]
        if line["character"]==ident and start<=t<end:
            v=line.get("envelope",[]);hz=line.get("hz",25)
            idx=max(0,min(len(v)-1,round((t-start)*hz))) if v else 0
            around=v[max(0,idx-3):idx+4] if v else []
            energy=sum(around)/len(around) if around else mouth
            # Bounded and smoothed amplitude so the arm and shoulders respond
            # gently to emphasis, without moving the actor or modifying audio.
            ease=smooth((t-start)/.22)*smooth((end-t)/.24)
            return "talk",t-start,min(.82,max(0.,(.30+.49*energy)*ease))
    if action!="idle":return action,elapsed,amount
    if "_attention" in actor:
        _, nod, since = actor["_attention"]
        return ("nod", since, nod) if nod else (action, elapsed, amount)
    # A brief, independently staggered listening nod near another actor's
    # sentence end. Narration does not cause everyone in the room to nod.
    offset=(sum((i+1)*ord(c) for i,c in enumerate(ident))%7)*.035
    others={a.get("id",a["asset"]) for a in scene.get("actors",[]) if a.get("id",a["asset"])!=ident}
    for line in acts:
        if line["character"] not in others or line["end"]-line["start"]<1.8:continue
        start=line["end"]-.94+offset;end=start+.76
        if start<t<end:
            q=(t-start)/(end-start)
            return "nod",t-start,.56*smooth(q*2)*smooth((1-q)*2)
    return action,elapsed,amount
