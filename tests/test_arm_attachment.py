"""Regression tests for the V0.3.0 detached/incorrect farmer shoulder."""
import unittest
from PIL import Image,ImageDraw,ImageChops,ImageOps
from cartoon.rigs.rigging import (
    PAD,FARMER_ARMS,FARMER_HIP,farmer_kinematics,farmer_torso,farmer_arm_layers,
    rigid,parent_point,require_joint_attachment,alpha_connected_fraction,
    joint_overlap,rig_sprite,length,sub,
)
from qa.rig_qa import audit_farmer

class ArmAttachmentTests(unittest.TestCase):
    def test_leaning_shoulders_use_exact_torso_transform(self):
        for act in ("walk","gesture","bend","pet"):
            for amount in (0,.5,1):
                hip,tilt,arms=farmer_kinematics(act,.31,amount)
                for key,(shoulder,elbow,wrist) in arms.items():
                    self.assertEqual(shoulder,parent_point(FARMER_ARMS[key][0],FARMER_HIP,hip,tilt))
                    self.assertAlmostEqual(length(sub(elbow,shoulder)),length(sub(FARMER_ARMS[key][1],FARMER_ARMS[key][0])),places=6)
                    self.assertAlmostEqual(length(sub(wrist,elbow)),length(sub(FARMER_ARMS[key][2],FARMER_ARMS[key][1])),places=6)
    def test_wrong_shoulder_alignment_is_rejected(self):
        hip,tilt,arms=farmer_kinematics("pet",.4,1)
        size=(458,624)
        torso=rigid(farmer_torso(),size,FARMER_HIP,hip,tilt)
        root,elbow,wrist=arms["rear_arm"]
        upper,lower=farmer_arm_layers("rear_arm",size,arms["rear_arm"])
        self.assertGreater(require_joint_attachment(torso,upper,root,"good shoulder",11,.36),.8)
        wrong=Image.new("RGBA",size)
        wrong.alpha_composite(upper,(42,-38))
        with self.assertRaisesRegex(ValueError,"Rig attachment failed"):
            require_joint_attachment(torso,wrong,root,"detached shoulder",11,.36)
    def test_gap_and_floating_forearm_pixels_are_rejected(self):
        size=(260,260);root=(30,30)
        parent=Image.new("RGBA",size);draw=ImageDraw.Draw(parent)
        draw.ellipse((115,115,145,145),fill="orange")
        detached=Image.new("RGBA",size);ImageDraw.Draw(detached).rectangle((160,160,180,180),fill="orange")
        self.assertEqual(joint_overlap(parent,detached,root),0)
        with self.assertRaises(ValueError):
            require_joint_attachment(parent,detached,root,"bad elbow")
        merged=parent.copy();merged.alpha_composite(detached)
        self.assertLess(alpha_connected_fraction(merged,root),.995)
    def test_rig_quality_gate_samples_actions(self):
        result=audit_farmer(phase_step=12)
        self.assertEqual(result["pose_cases"],63)
        self.assertEqual(result["arm_chains"],126)
        self.assertGreaterEqual(result["min_alpha_contact"]["connected_alpha"],.995)
        self.assertEqual(result["max_shoulder_anchor_error_px"],0.)
    def test_mirroring_preserves_hand_alignment(self):
        for action in ("walk","gesture","pet"):
            right,rx,ry=rig_sprite("farmer",220,"right",action,9,12,0,0)
            left,lx,ly=rig_sprite("farmer",220,"left",action,9,12,0,0)
            self.assertEqual(right.size,left.size)
            self.assertEqual(rx+lx,right.width)
            self.assertEqual(ry,ly)
            self.assertIsNone(ImageChops.difference(ImageOps.mirror(right).convert("RGB"),left.convert("RGB")).getbbox())

if __name__=="__main__":unittest.main()
