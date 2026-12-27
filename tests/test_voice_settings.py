import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import wave
import numpy as np
from cartoon.voice.voice import pick_speaker, normalize_speech
from cartoon.voice.voice_settings import voice_plan, resolve_engine
from cartoon.scene import render

def story(speech, settings=None, scene_voice=None):
    scene={"duration":10,"actors":[{"asset":"woman"},{"asset":"farmer","id":"mohan"},{"asset":"elder","gender":"male"}],"speech":speech}
    if scene_voice is not None: scene["voiceProfile"]=scene_voice
    return {"settings":settings or {},"scenes":[scene]}

class AutoVoiceTests(unittest.TestCase):
    def test_engine_selection_before_dependency_install(self):
        result = subprocess.run(
            [sys.executable, "-S", "-c",
             "from cartoon.voice.voice_settings import resolve_engine; "
             "print(resolve_engine('auto', {}), resolve_engine('kokoro'))"],
            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), "indictts kokoro")

    def test_default_narrator_and_character_auto(self):
        s=story([{},{"speaker":"woman"},{"speaker":"auto","character":"mohan"},{"speaker":"elder"},{"speaker":"female"}])
        p=voice_plan(s)[0]
        self.assertEqual([v["gender"] for v in p],["male","female","male","male","female"])
        self.assertEqual([v["character"] for v in p],["narrator","woman","mohan","elder","narrator"])
    def test_precedence(self):
        s=story([{},{"speaker":"woman"},{"speaker":"mohan","voiceProfile":"soft"},{"speaker":"male"}],
                {"narrator":"female","characterGenders":{"mohan":"female"},
                 "voiceProfiles":{"woman":{"gender":"male"},"soft":{"gender":"female","speaker":"female"}}},scene_voice="male")
        p=voice_plan(s)[0]
        self.assertEqual([v["gender"] for v in p],["male","male","female","male"])
        self.assertEqual(p[2]["speaker"],"female")
    def test_invalid_character_profile(self):
        for line in [{"speaker":"unknown"},{"voiceProfile":"typo"},{"voiceProfile":{"gender":"invalid"}}]:
            with self.assertRaises(ValueError): voice_plan(story([line]))
    def test_engine_precedence(self):
        self.assertEqual(resolve_engine("auto",{}),"indictts")
        self.assertEqual(resolve_engine("auto",{"VOICE_ENGINE":"espeak"}),"espeak")
        self.assertEqual(resolve_engine("indic",{"VOICE_ENGINE":"espeak"}),"indictts")
        self.assertEqual(resolve_engine("none",{}),"none")
    def test_speaker_match_and_no_cross_gender(self):
        self.assertEqual(pick_speaker(["female","male"],"male",env={}),"male")
        self.assertEqual(pick_speaker(["female_1","male_1"],"male",env={}),"male_1")
        self.assertEqual(pick_speaker(["female_1","male_1"],"female",env={"INDICTTS_FEMALE":"female_1"}),"female_1")
        with self.assertRaises(RuntimeError):pick_speaker(["female_1"],"male",env={})
        with self.assertRaises(ValueError):pick_speaker(["male"],"male","typo")
        self.assertEqual(normalize_speech("जय हो। ॐ॥"),"जय हो. ॐ.")
    def test_character_plan_reaches_synthesizer(self):
        s=story([{"start":0,"end":1,"text":"नमस्ते"},{"start":1,"end":2,"text":"स्वागत","speaker":"woman"}],{"pacing":{"timing":"fixed"}})
        with tempfile.TemporaryDirectory() as td, patch("cartoon.scene.render.IndicVoice") as factory:
            def audio(text,path,gender):
                with wave.open(str(path),"wb") as w:
                    w.setnchannels(1);w.setsampwidth(2);w.setframerate(render.RATE)
                    w.writeframes((np.sin(np.arange(4000)*.1)*6000).astype("<i2").tobytes())
            factory.return_value.synthesize.side_effect=audio
            p=Path(td);render.audio_for(s,p/"test.wav",False,p,voice="indictts",voice_plan_out=p/"plan.json")
            self.assertEqual([v.args[2] for v in factory.return_value.synthesize.call_args_list],["male","female"])
            report=json.loads((p/"plan.json").read_text())
            self.assertEqual(report["engine"],"indictts");self.assertEqual(report["scenes"][0][1]["character"],"woman")
if __name__=="__main__": unittest.main()
