"""Automated, CPU-only raster rig quality gate.

Validate both the mathematical bone attachment and actual alpha-pixel contact.
New cutout rigs should register their parent-local joint transforms and add
their own pose audit using these shared primitives before they can be used.
"""
import argparse
import json
import math
from pathlib import Path
from cartoon.rigs.animation import source
from cartoon.rigs.rigging import (
    PAD, FARMER_ARMS, FARMER_HIP, farmer_kinematics, farmer_torso,
    farmer_arm_layers, rigid, parent_point, require_joint_attachment,
    alpha_connected_fraction, length, sub,
)

def audit_farmer(phase_step=3):
    if not isinstance(phase_step,int) or not 1<=phase_step<=36:
        raise ValueError("phase_step must be 1..36")
    w,h=source("farmer_walk").size
    size=(w+2*PAD,h+2*PAD)
    actions=("idle","walk","talk","gesture","nod","bend","pet")
    amounts=(0.,.5,1.)
    minima={"shoulder_contact":1.,"elbow_contact":1.,"connected_alpha":1.}
    cases=chains=0;max_root_error=0.;max_length_error=0.
    for action in actions:
        for phase in range(0,36,phase_step):
            for amount in amounts:
                hip,rotation,arms=farmer_kinematics(action,phase/36,amount)
                torso=rigid(farmer_torso(),size,FARMER_HIP,hip,rotation)
                cases+=1
                for key,pose in arms.items():
                    root,elbow,wrist=pose
                    reference=FARMER_ARMS[key]
                    expected=parent_point(reference[0],FARMER_HIP,hip,rotation)
                    pos_error=length(sub(root,expected))
                    bone_error=max(abs(length(sub(elbow,root))-length(sub(reference[1],reference[0]))),
                                   abs(length(sub(wrist,elbow))-length(sub(reference[2],reference[1]))))
                    max_root_error=max(max_root_error,pos_error)
                    max_length_error=max(max_length_error,bone_error)
                    if not all(math.isfinite(v) for pt in pose for v in pt) or pos_error>1e-5 or bone_error>1e-5:
                        raise ValueError(f"Invalid bone transform: {action}/{phase}/{amount}/{key}")
                    # The layer builder itself checks real painted hand-to-elbow contact.
                    upper,lower=farmer_arm_layers(key,size,pose)
                    label=f"{action}/{phase}/{amount}/{key}"
                    shoulder=require_joint_attachment(torso,upper,root,label+" shoulder",11,.36)
                    hinge=require_joint_attachment(upper,lower,elbow,label+" elbow",9,.32)
                    merged=lower.copy();merged.alpha_composite(upper)
                    connected=alpha_connected_fraction(merged,root)
                    if connected<.995:
                        raise ValueError(f"Detached arm pixels: {label} ({connected:.4f})")
                    for k,v in (("shoulder_contact",shoulder),("elbow_contact",hinge),("connected_alpha",connected)):
                        minima[k]=min(minima[k],float(v))
                    chains+=1
    return {"rig":"farmer","status":"passed","actions":list(actions),
            "phase_step":phase_step,"amounts":amounts,"pose_cases":cases,
            "arm_chains":chains,"min_alpha_contact":{k:round(v,6) for k,v in minima.items()},
            "max_shoulder_anchor_error_px":round(max_root_error,9),
            "max_bone_length_error_px":round(max_length_error,9),
            "notes":"Opaque pixels are checked at source resolution; aesthetic and other character rigs require their own reviews."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--phase-step",type=int,default=3)
    p.add_argument("--report",type=Path)
    args=p.parse_args()
    report=audit_farmer(args.phase_step)
    txt=json.dumps(report,indent=2)+"\n"
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True)
        args.report.write_text(txt,encoding="utf-8")
    print(txt,end="")

if __name__=="__main__":main()
