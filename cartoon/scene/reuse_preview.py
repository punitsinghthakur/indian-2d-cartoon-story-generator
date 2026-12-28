"""Render a new visual pass over a previously approved MP4 + timing report.
Copies the audio bitstream, without TTS inference or audio processing.
"""
import argparse,json,subprocess
from pathlib import Path
import numpy as np
from cartoon.story.pacing import RATE,envelope
from cartoon.scene.render import read_story,draw_frame
from cartoon.scene.camera import sequence
from cartoon.story.prop_tracks import validate_contacts

def runtime(story,report,samples,fps=30):
    if len(story["scenes"])!=len(report["scenes"]) or len(report["scenes"])!=len(report["scene_durations"]):
        raise ValueError("Report scene count differs")
    if any(s.get("sfx") for s in story["scenes"]):raise ValueError("Stories with sfx cannot reuse a mixed soundtrack; render normally")
    offset=0;out=[]
    for s,lines,d in zip(story["scenes"],report["scenes"],report["scene_durations"]):
        if len(lines)!=len(s.get("speech",[])):raise ValueError("Report line count differs")
        activity=[]
        for row,spoken in zip(lines,s.get("speech",[])):
            start,end=row["start"],row["end"]
            if not 0<=start<end<=d:raise ValueError("Invalid report line interval")
            data=samples[round((offset+start)*RATE):round((offset+end)*RATE)]
            activity.append({"character":row["character"],"start":start,"end":end,"envelope":envelope(data),"hz":25,"text":spoken.get("text","")})
            if ("mode" in s.get("camera", {}) or "shots" in s.get("camera", {})) and "emotion" in row:
                activity[-1]["emotion"] = row["emotion"]
        out.append({**s,"duration":d,"_speech_activity":activity})
        offset+=d
    if abs(offset-report["total_duration"])>.05:raise ValueError("Report total mismatch")
    if abs(len(samples)/RATE-offset)>.15:raise ValueError("Audio duration mismatch")
    return out

def reuse(story_path,old_video,report_path,output,width=1920,height=1080,fps=30,work_width=960):
    story=read_story(story_path);report=json.loads(Path(report_path).read_text())
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(old_video),"-map","0:a:0","-ar",str(RATE),"-ac","1","-f","s16le","-"])
    samples=np.frombuffer(raw,dtype="<i2").astype(np.float32)/32768
    scenes=runtime(story,report,samples,fps)
    ww=min(work_width,width);hh=round(ww*height/width)
    for scene in scenes:validate_contacts(scene,ww,hh)
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    cmd=["ffmpeg","-v","error","-y","-f","rawvideo","-pix_fmt","rgb24","-s",f"{ww}x{hh}","-r",str(fps),"-i","-","-i",str(old_video),"-map","0:v:0","-map","1:a:0","-vf",f"scale={width}:{height}:flags=lanczos","-c:v","libx264","-preset","veryfast","-crf","21","-pix_fmt","yuv420p","-c:a","copy","-movflags","+faststart",str(output)]
    proc=subprocess.Popen(cmd,stdin=subprocess.PIPE)
    try:
        def frames(i,s):
            print(f"Rendering new acting scene {i+1}: {s['duration']:.3f}s",flush=True)
            for n in range(round(s["duration"]*fps)):
                yield draw_frame(s,n/fps,ww,hh).tobytes()
        for frame in sequence(scenes,fps,ww,hh,frames):
            proc.stdin.write(frame)
        proc.stdin.close()
        if proc.wait()!=0:raise RuntimeError("FFmpeg failed")
    except BaseException:
        if proc.poll() is None:proc.kill()
        proc.wait();output.unlink(missing_ok=True);raise
    print("Created",output,flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("story",type=Path);p.add_argument("old_video",type=Path);p.add_argument("report",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();reuse(a.story,a.old_video,a.report,a.output)
