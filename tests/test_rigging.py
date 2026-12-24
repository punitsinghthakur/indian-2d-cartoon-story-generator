import math, unittest,json
from pathlib import Path
from PIL import Image
import numpy as np
from cartoon.rigs.rigging import ik,length,sub,rig_sprite,animal_sprite,foot_target
from cartoon.story.choreography import beat_pose,cue_time
from cartoon.scene.render import read_story,ROOT
from cartoon.scene.reuse_preview import runtime
from cartoon.story.pacing import RATE

class RiggingTests(unittest.TestCase):
    def test_two_bone_ik_preserves_lengths_and_clamps(self):
        root=(0,0)
        for target in ((35,65),(500,500),(0,0),(-45,30)):
            knee,ankle=ik(root,target,40,50,-1)
            self.assertAlmostEqual(length(sub(knee,root)),40,places=4)
            self.assertAlmostEqual(length(sub(ankle,knee)),50,places=4)
        self.assertLessEqual(length(ankle),90)
    def test_foot_cycle_stance_and_swing(self):
        self.assertEqual(foot_target(.2)[1],390)
        self.assertLess(foot_target(.8)[1],390)
        self.assertEqual(foot_target(0),foot_target(1))
    def test_rig_separate_poses_fixed_registration(self):
        base,x,y=rig_sprite("farmer",200,"right","walk",0,12,0,0)
        for phase in (8,16,24,32):
            pose,X,Y=rig_sprite("farmer",200,"right","walk",phase,12,0,0)
            self.assertEqual((x,y,base.size),(X,Y,pose.size))
            self.assertNotEqual(base.tobytes(),pose.tobytes())
            self.assertIsNotNone(pose.getbbox())
        move,_,_=rig_sprite("farmer",200,"right","gesture",4,12,0,0)
        self.assertNotEqual(move.tobytes(),base.tobytes())
    def test_portrait_talk_changes_head_and_arm(self):
        p,x,y=rig_sprite("woman",200,"right","talk",9,0,0,0)
        q,X,Y=rig_sprite("woman",200,"right","talk",9,12,5,0)
        self.assertEqual((x,y),(X,Y))
        self.assertNotEqual(p.tobytes(),q.tobytes())
    def test_animal_diagonal_gait(self):
        a,x,y=animal_sprite("calf",100,"left","walk",4,12,"neutral")
        b,X,Y=animal_sprite("calf",100,"left","walk",22,12,"neutral")
        self.assertEqual((x,y),(X,Y));self.assertNotEqual(a.tobytes(),b.tobytes())
    def test_choreography_walk_then_pet_at_actual_cue(self):
        scene={"duration":8,"_speech_activity":[{"character":"narrator","start":.2,"end":3.1,"envelope":[0],"hz":25},{"character":"narrator","start":3.34,"end":7.7,"envelope":[0],"hz":25}]}
        actor={"asset":"farmer","x":.2,"beats":[{"at":0,"action":"walk","end_x":.6},{"at":{"line":2,"edge":"start"},"action":"pet"}]}
        self.assertEqual(beat_pose(actor,2,scene)[1],"walk")
        self.assertEqual(beat_pose(actor,4,scene)[1],"pet")
        self.assertAlmostEqual(beat_pose(actor,5,scene)[0],.6)
        self.assertAlmostEqual(cue_time(actor["beats"][1]["at"],scene),3.34)
    def test_old_voice_runtime_reused_not_retimed(self):
        story={"scenes":[{"duration":15,"speech":[{"text":"नमस्ते"}]}]}
        report={"scene_durations":[2.0],"total_duration":2.0,"scenes":[[{"start":.2,"end":1.8,"character":"woman"}]]}
        s=runtime(story,report,np.zeros(RATE*2,dtype=np.float32))[0]
        self.assertEqual(s["duration"],2.0)
        self.assertEqual(s["_speech_activity"][0]["start"],.2)
        self.assertEqual(s["_speech_activity"][0]["end"],1.8)
    def test_story_has_directed_beats(self):
        story=read_story(ROOT/"scripts/gaon-ki-neki.json")
        self.assertTrue(any(b["action"]=="pet" for s in story["scenes"] for a in s["actors"] for b in a.get("beats",[])))
        self.assertEqual(story["version"],"0.3.1")
if __name__=="__main__":unittest.main()
