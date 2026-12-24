import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import wave
import numpy as np
from cartoon.voice.voice import patched_config, MODEL_FILES
from cartoon.voice.prepare_indic import prepare
from cartoon.scene import render
import zipfile

class VoiceTests(unittest.TestCase):
    def test_local_archive_and_paths(self):
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td); archive = tmp/"model.zip"; dest = tmp/"checkpoints"
            with zipfile.ZipFile(archive,"w") as z:
                for f in MODEL_FILES:
                    z.writestr("hi/"+f,json.dumps({"speakers_file":"old","model_args":{"speakers_file":"old"}}) if f.endswith("config.json") else b"placeholder")
            prepare(dest,archive)
            got = patched_config(dest)
            self.assertEqual(got["model_args"]["speakers_file"],str(dest/"fastpitch/speakers.pth"))
            self.assertEqual(got["speakers_file"],got["model_args"]["speakers_file"])
    def test_silent_never_loads_model(self):
        story={"settings":{"pacing":{"timing":"fixed"}},"scenes":[{"duration":1,"speech":[{"start":0,"end":1,"text":"नमस्ते"}]}]}
        with tempfile.TemporaryDirectory() as td, patch("cartoon.scene.render.IndicVoice",side_effect=AssertionError("loaded")):
            p=Path(td)/"silent.wav"; render.audio_for(story,p,True,Path(td))
            with wave.open(str(p)) as w:
                self.assertEqual(w.getnframes(),render.RATE)
                self.assertFalse(any(w.readframes(render.RATE)))
    def test_default_indic_and_speaker_selection(self):
        story={"settings":{"pacing":{"timing":"fixed"}},"scenes":[{"duration":2,"speech":[{"start":0,"end":.9,"text":"नमस्ते"},{"start":1,"end":1.9,"text":"स्वागत है","speaker":"female"}]}]}
        with tempfile.TemporaryDirectory() as td, patch("cartoon.scene.render.IndicVoice") as factory:
            def write_audio(text, out, speaker):
                with wave.open(str(out),"wb") as w:
                    w.setnchannels(1); w.setsampwidth(2); w.setframerate(render.RATE)
                    w.writeframes((np.sin(np.arange(4000)*.1)*5000).astype("<i2").tobytes())
            factory.return_value.synthesize.side_effect=write_audio
            p=Path(td)/"speech.wav"; render.audio_for(story,p,False,Path(td))
            factory.assert_called_once()
            self.assertEqual([x.args[2] for x in factory.return_value.synthesize.call_args_list],["male","female"])
            with wave.open(str(p)) as w:
                self.assertEqual(w.getnframes(),render.RATE*2)
                self.assertTrue(any(w.readframes(w.getnframes())))
if __name__=="__main__": unittest.main()
