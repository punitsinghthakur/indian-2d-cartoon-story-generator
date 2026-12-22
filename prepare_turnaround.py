"""Extract three neutral sprites from a transparent front/profile/back sheet.

This is deterministic asset preparation, not image generation or automatic
rigging. Inspect/register each resulting view's landmark coordinates and
SHA-256 before activating it in the production renderer.
"""
import argparse, hashlib,json
from pathlib import Path
from PIL import Image
VIEWS=('front','side','back')
def prepare(sheet,output,height=483,overwrite=False):
    sheet=Path(sheet);output=Path(output);output.mkdir(parents=True,exist_ok=True)
    with Image.open(sheet) as im:
        if im.mode!='RGBA' or im.getchannel('A').getextrema()[0]!=0:
            raise ValueError('Use an actual transparent RGBA turnaround sheet')
        tex=im.copy()
    result={}
    for i,view in enumerate(VIEWS):
        part=tex.crop((i*tex.width//3,0,(i+1)*tex.width//3,tex.height))
        bbox=part.getchannel('A').point(lambda a:255 if a>=16 else 0).getbbox()
        if not bbox or bbox[0]<8 or bbox[2]>part.width-8 or bbox[1]<2 or bbox[3]>part.height-2:
            raise ValueError(f'{view}: panel empty, clipped or not safely separated')
        part=part.crop(bbox)
        part=part.resize((round(part.width*height/part.height),height),Image.Resampling.LANCZOS)
        path=output/(view+'.png')
        if path.exists() and not overwrite:raise FileExistsError(f'{path} already exists; preserve registered version')
        part.save(path)
        result[view]={'size':part.size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()}
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('sheet',type=Path);ap.add_argument('output',type=Path);ap.add_argument('--height',type=int,default=483);ap.add_argument('--overwrite',action='store_true');a=ap.parse_args()
    print(json.dumps(prepare(a.sheet,a.output,a.height,a.overwrite),indent=2))
