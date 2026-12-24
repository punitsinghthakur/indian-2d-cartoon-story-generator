import unittest
from PIL import Image
from cartoon.rigs.rigging import compose_arm_depth
from qa.arm_depth_qa import compare_depth
from cartoon.rigs.stride_rig import PROFILES,depth_layers,pose_source
from cartoon.rigs.rigging import farmer_depth_layers,farmer_pose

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
    def test_village_actual_camera_depth(self):
        from cartoon.rigs.village_rig import PROFILES,ARM_DEPTH_SIDES,cutout_depth_layers,pose_source,village_sprite
        from cartoon.rigs.posture import forward_point
        from cartoon.rigs.rigging import PAD
        from PIL import ImageOps
        self.assertEqual(set(PROFILES),set(ARM_DEPTH_SIDES))
        for name,p in PROFILES.items():
            args=(name,'walk',9,12,0,0)
            body,far,near,*_=cutout_depth_layers(*args)
            actual=pose_source(*args)[0]
            seed=tuple(round(v+PAD) for v in forward_point(name,p['size'][1],'walk',12,p['neck']))
            row=compare_depth(actual,body,far,near,waist=p['arm'][0][1]+30,cleanup_seed=seed)
            self.assertGreater(row['hidden_lower_body_pixels'],20,name)
            right,rx,ry=village_sprite(name,350,'right','walk',9,12,0,0)
            left,lx,ly=village_sprite(name,350,'left','walk',9,12,0,0)
            self.assertEqual(ImageOps.mirror(right).tobytes(),left.tobytes())
            self.assertEqual(rx+lx,right.width);self.assertEqual(ry,ly)
    def test_depth_quality_preflight(self):
        from cartoon.catalog.asset_registry import registry
        r=registry()
        for name,quality,ready in [('char_kid_boy','depth_layered',True),('char_kid_boy','full_shoulder',True),('char_father_modern','depth_layered',True),('char_school_boy','depth_layered',False),('char_king','depth_layered',False),('char_teen_boy','invalid',False)]:
            actor={'asset':name,'action':'walk','x':.5,'y':.9,'height':.5,'walk_quality':quality}
            scene={'background':'bg_village_path','duration':4,'actors':[actor]}
            errors=r.preflight({'scenes':[scene]})['errors']
            self.assertEqual('unsupported_walk_quality' not in {e['code'] for e in errors},ready,name)
if __name__=='__main__':unittest.main()
