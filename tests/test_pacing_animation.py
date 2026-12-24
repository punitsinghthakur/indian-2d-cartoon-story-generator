import json, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import patch
import numpy as np
from cartoon.story.pacing import compact_silences, pace_scene, active_voice, is_speaking, RATE
from cartoon.rigs.animation import animated_sprite, actor_motion, frame_actor
from cartoon.scene import render

def tone(seconds,amp=.2):
    return (np.sin(np.arange(round(seconds*RATE))*.14)*amp).astype(np.float32)

class PacingAnimationTests(unittest.TestCase):
    def test_pause_trim_preserves_tones_and_short_pause(self):
        raw=np.concatenate([np.zeros(RATE),tone(.3),np.zeros(round(.1*RATE)),tone(.25),np.zeros(RATE),tone(.3),np.zeros(RATE)]).astype(np.float32)
        result,stats=compact_silences(raw)
        self.assertGreater(stats["removed_seconds"],2.5)
        self.assertGreaterEqual(len(result),round(.85*RATE))
        self.assertLess(len(result),round(1.5*RATE))
        short=np.concatenate([tone(.2),np.zeros(RATE//10),tone(.2)])
        short2,_=compact_silences(short)
        self.assertEqual(len(short2),len(short))
    def test_auto_timing_and_action_anchor(self):
        scene={"duration":15,"actors":[{"asset":"farmer","x":.1,"end_x":.7,"start":5,"move_seconds":8,"action":"walk","start_on":{"line":1,"edge":"end","offset":.04}}],"speech":[{"start":0,"end":7},{"start":8,"end":14}]}
        clips=[(tone(2),{}),(tone(3),{})]
        plan=[{"character":"narrator"},{"character":"farmer"}]
        new,chunks,report=pace_scene(scene,clips,plan,{"timing":"auto","dialogueGap":.24},30)
        self.assertLess(new["duration"],6)
        self.assertAlmostEqual(report[1]["gap_from_previous"],.24,places=3)
        self.assertAlmostEqual(new["actors"][0]["start"],report[0]["end"]+.04,places=3)
        self.assertTrue(is_speaking(new,"farmer",3))
        self.assertFalse(is_speaking(new,"farmer",1))
        self.assertGreater(active_voice(new,"farmer",3),0)
    def test_auto_mixer_duration(self):
        s={"scenes":[{"duration":15,"speech":[{"start":0,"end":6,"text":"नमस्ते"},{"start":7,"end":14,"text":"स्वागत है"}]}]}
        with tempfile.TemporaryDirectory() as td,patch("cartoon.scene.render.IndicVoice") as factory:
            def audio(text,p,gender):
                data=np.concatenate([np.zeros(RATE),tone(.8),np.zeros(RATE)])
                with wave.open(str(p),"wb") as w:
                    w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes((data*32767).astype("<i2").tobytes())
            factory.return_value.synthesize.side_effect=audio
            p=Path(td)
            runtime=render.audio_for(s,p/"audio.wav",False,p,voice="indictts",voice_plan_out=p/"plan.json")
            rep=json.loads((p/"plan.json").read_text())
            self.assertLess(rep["total_duration"],3)
            self.assertAlmostEqual(rep["scenes"][0][1]["gap_from_previous"],.24,places=3)
            with wave.open(str(p/"audio.wav")) as w:self.assertAlmostEqual(w.getnframes()/RATE,runtime["scenes"][0]["duration"],places=3)
    def test_continuous_mesh_phases_and_mouth(self):
        a,_=animated_sprite("farmer",200,"right","walk",4,6,0,0)
        b,_=animated_sprite("farmer",200,"right","walk",16,6,0,0)
        self.assertNotEqual(a.tobytes(),b.tobytes())
        c,_=animated_sprite("woman",200,"right","talk",4,0,0,0)
        d,_=animated_sprite("woman",200,"right","talk",4,0,5,0)
        self.assertNotEqual(c.tobytes(),d.tobytes())
        e,_=animated_sprite("pigeon",90,"right","fly",6,6,0,0)
        f,_=animated_sprite("pigeon",90,"right","fly",18,6,0,0)
        self.assertNotEqual(e.tobytes(),f.tobytes())
    def test_actor_easing_and_no_sliding_after_motion(self):
        a={"asset":"farmer","x":.1,"end_x":.7,"start":2,"move_seconds":4,"action":"walk"}
        self.assertAlmostEqual(actor_motion(a,1,10,{})[0],.1)
        self.assertAlmostEqual(actor_motion(a,4,10,{})[0],.4)
        self.assertAlmostEqual(actor_motion(a,8,10,{})[0],.7)
        self.assertEqual(actor_motion(a,8,10,{})[1],"idle")
if __name__=="__main__":unittest.main()
