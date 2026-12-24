"""Synthesize long stories in short-lived processes with a reusable cache.

The speech model keeps growing in memory over many lines. Each batch runs in
its own process, so memory returns to the system, and an interrupted render
continues with the lines already finished.
"""
from cartoon.paths import PROJECT_ROOT
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
ROOT=PROJECT_ROOT
BATCH=10

def cache_path(folder,text,gender,speaker,model_dir):
    key=json.dumps(['indic-v1',text,gender,speaker,str(Path(model_dir).resolve())],ensure_ascii=False)
    return Path(folder)/(hashlib.sha256(key.encode()).hexdigest()[:32]+'.wav')

def prepare(jobs,folder,model_dir,batch=BATCH,run=subprocess.run):
    """jobs: (text, gender, speaker). Returns the number synthesized now."""
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
    todo=[j for j in dict.fromkeys(tuple(j) for j in jobs) if not cache_path(folder,*j,model_dir).is_file()]
    for i in range(0,len(todo),batch):
        print(f'Voice lines {i+1}-{min(len(todo),i+batch)} of {len(todo)}',flush=True)
        env={**os.environ,'ONEDNN_PRIMITIVE_CACHE_CAPACITY':'4','LRU_CACHE_CAPACITY':'4','MALLOC_ARENA_MAX':'2',
             'PYTHONPATH':os.pathsep.join(filter(None,[str(ROOT),os.environ.get('PYTHONPATH')]))}
        run([sys.executable,'-m','cartoon.voice.voice_batch','--cache',str(folder),'--model-dir',str(model_dir)],input=json.dumps(todo[i:i+batch],ensure_ascii=False).encode('utf-8'),check=True,env=env)
    missing=[j for j in todo if not cache_path(folder,*j,model_dir).is_file()]
    if missing:raise RuntimeError(f'{len(missing)} voice lines were not produced')
    return len(todo)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--cache',type=Path,required=True);p.add_argument('--model-dir',type=Path,required=True);a=p.parse_args()
    from cartoon.voice.voice import IndicVoice
    jobs=json.loads(sys.stdin.buffer.read().decode('utf-8'));model=IndicVoice(a.model_dir)
    for text,gender,speaker in jobs:
        dest=cache_path(a.cache,text,gender,speaker,a.model_dir);temp=dest.with_suffix('.part.wav')
        if speaker is not None:model.synthesize(text,temp,gender,speaker)
        else:model.synthesize(text,temp,gender)
        temp.replace(dest)                         # never leave a half-written line
if __name__=='__main__':main()
