import unittest
from PIL import Image
from rigging import compose_arm_depth
from arm_depth_qa import compare_depth
from stride_rig import PROFILES,depth_layers,pose_source
from rigging import farmer_depth_layers,farmer_pose

class ArmDepthTests(unittest.TestCase):
    def test_pixel_layer_order(self):
        body=Image.new('RGBA',(3,1));body.putpixel((1,0),(10,40,70,255));body.putpixel((2,0),(10,40,70,255))
        far=Image.new('RGBA',(3,1),(230,130,20,255))
        near=Image.new('RGBA',(3,1));near.putpixel((2,0),(20,180,40,255))
        self.assertEqual(list(compose_arm_depth(body,far,near).getdata()),[(230,130,20,255),(10,40,70,255),(20,180,40,255)])
        # Negative control: the checker must reject the old body -> far order.
        wrong=Image.alpha_composite(body,far);wrong.alpha_composite(near)
        with self.assertRaisesRegex(AssertionError,'bleeding'):compare_depth(wrong,body,far,near)
    def test_modern_actual_lower_body_occlusion(self):
        for name in PROFILES:
            body,far,near,*_=depth_layers(name,0,16)
            row=compare_depth(pose_source(name,0,16)[0],body,far,near,waist=243 if name=='char_teen_boy' else 207)
            self.assertGreater(row['hidden_lower_body_pixels'],100)
    def test_farmer_actual_lower_body_occlusion(self):
        body,far,near,fg=farmer_depth_layers('walk',.5,1,0,False,'neutral')
        result=farmer_pose('walk',.5,1,0,False,'neutral')[0]
        row=compare_depth(result,body,far,near,fg,waist=250)
        self.assertGreater(row['hidden_lower_body_pixels'],20)
if __name__=='__main__':unittest.main()
