"""Bounded source-view posture deformation.

A monotone row map deforms the torso, garment and lower silhouette.
Articulated arms inherit the mapped cuff roots but preserve their lengths;
palm sockets are computed from the same moved arm chains. Feet stay planted.
"""
from functools import lru_cache
from PIL import Image
import numpy as np
from cartoon.rigs.rigging import PAD

POSTURE_ACTIONS={'bend','pick','sit'}
# Per-character waist/upper leg and knee line registered on original art.
LANDMARKS={
 'char_kid_boy':(164,286,383),
 'char_kid_girl':(158,277,391),
 'char_father_village':(109,326,415),
 'char_grandmother':(140,310,425),
 'char_vegetable_seller':(137,356,435),
 'char_teacher_female':(139,310,426),
}
# The long skirt and sari need separate articulated seated artwork.
SEATED={'char_kid_boy','char_father_village'}

@lru_cache(maxsize=256)
def row_map(name,h,action,amount_idx):
    """(source rows, target rows, lateral translation) in source coordinates."""
    a=amount_idx/12
    if action not in POSTURE_ACTIONS or a==0:return (-PAD,h+PAD),(-PAD,h+PAD),(0.,0.)
    neck,hip,knee=LANDMARKS[name]
    src=(-PAD,neck,hip,knee,h,h+PAD)
    if action=='sit':
        # Hips sink, thighs rotate forward in the flat view and calves slope
        # back to the ground. Only the two exposed-leg profiles are approved.
        drop=(h-hip)*.37*a
        dst=(-PAD+drop,neck+drop,hip+drop,knee+(h-knee)*.10*a,h,h+PAD)
        dx=(-h*.025*a,-h*.025*a,-h*.025*a,h*.085*a,0.,0.)
    else:
        drop=h*.125*a;lean=h*.115*a
        dst=(-PAD+drop,neck+drop,hip+drop,knee+drop*(h-knee)/(h-hip),h,h+PAD)
        dx=(lean,lean,0.,-h*.018*a,0.,0.)
    if min((b-a)/(Y-X) for a,b,X,Y in zip(dst,dst[1:],src,src[1:]))<.22:raise ValueError('Posture foldover or excessive compression')
    return src,dst,dx

def forward_point(name,h,action,amount_idx,p):
    src,dst,dx=row_map(name,h,action,amount_idx);x,y=p
    return x+float(np.interp(y,src,dx)),float(np.interp(y,src,dst))

def warp(image,name,h,action,amount_idx):
    """Inverse piecewise-affine mesh; shared row boundaries cannot fold."""
    if action not in POSTURE_ACTIONS or amount_idx==0:return image,1.
    src,dst,dx=row_map(name,h,action,amount_idx)
    width,height=image.size
    ys=sorted({0,height,*[max(0,min(height,round(y+PAD))) for y in dst]})
    # Map target rows exactly to the forward point function.
    def inv(x,y):
        v=y-PAD;s=float(np.interp(v,dst,src));d=float(np.interp(s,src,dx))
        # outside the mapped top, sample transparent padding; no stretching
        if v<dst[0]:s=src[0]+v-dst[0]
        return x-d,s+PAD
    mesh=[]
    for y,Y in zip(ys,ys[1:]):
        if Y==y:continue
        mesh.append(((0,y,width,Y),inv(0,y)+inv(0,Y)+inv(width,Y)+inv(width,y)))
    area=min((b-a)/(Y-X) for a,b,X,Y in zip(dst,dst[1:],src,src[1:]))
    return image.transform(image.size,Image.Transform.MESH,mesh,resample=Image.Resampling.BILINEAR),area
