import json,subprocess,tempfile,unittest,wave
from pathlib import Path
import numpy as np
from cartoon.voice import voice_styles as vs
from cartoon.catalog.asset_registry import registry
from cartoon.voice.voice_settings import voice_plan
ROOT=Path(__file__).resolve().parents[1]
def plan(actors,lines,settings=None):return voice_plan({'settings':settings or {},'scenes':[{'actors':actors,'speech':lines}]})[0]
class VoiceStyleTests(unittest.TestCase):
    def test_every_speaker_has_a_style_and_cast_differs(self):
        voices=json.loads((ROOT/'channel.config.json').read_text(encoding='utf-8'))['settings']['characterVoices']
        for i,a in registry().entries.items():
            if a['type']=='character' and a['status']=='approved' and 'talk' in a.get('actions',[]):self.assertIn(voices.get(i),vs.STYLES,i)
        for s in json.loads((ROOT/'scripts/kuen-wali-dulhan.json').read_text(encoding='utf-8'))['scenes']:
            rows=voice_plan({'scenes':[s]})[0];cast={r['character']:(r['gender'],r.get('style')) for r in rows if r['character']!='narrator'};self.assertEqual(len(set(cast.values())),len(cast))
    def test_priority_and_child_model(self):
        boy={'asset':'char_kid_boy','id':'chintu'};line=[{'speaker':'chintu'}]
        self.assertEqual(tuple(plan([boy],line)[0][k] for k in ('gender','model','style')),('male','female','bachcha'))
        self.assertEqual(plan([{**boy,'gender':'male'}],line)[0].get('model'),None)
        self.assertEqual(plan([boy],line,{'characterVoices':{'chintu':'yuvak'}})[0]['style'],'yuvak')
        self.assertEqual(plan([{**boy,'voice_style':'bhoot'}],line,{'characterVoices':{'chintu':'yuvak'}})[0]['style'],'bhoot')
        self.assertNotIn('style',plan([],[{}])[0]);self.assertEqual(plan([],[{}],{'characterVoices':{'narrator':'bhaari'}})[0]['style'],'bhaari')
        with self.assertRaises(ValueError):plan([{**boy,'voice_style':'robot'}],line)
    def test_filters_move_pitch_keep_level_and_length(self):
        t=np.arange(vs.RATE*2)/vs.RATE;x=(.2*np.sin(2*np.pi*200*t)).astype(np.float32);self.assertIsNone(vs.filters('samanya'))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.wav'
            with wave.open(str(p),'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(vs.RATE);w.writeframes((x*32767).astype('<i2').tobytes())
            for name,s in vs.STYLES.items():
                if vs.filters(name) is None:continue
                raw=subprocess.check_output(['ffmpeg','-v','error','-i',str(p),'-af',vs.filters(name),'-ar',str(vs.RATE),'-ac','1','-f','s16le','-']);y=vs.match_level(np.frombuffer(raw,'<i2').astype(np.float32)/32768,x)
                m=y[8000:24000];f=np.argmax(np.abs(np.fft.rfft(m*np.hanning(len(m)))))*vs.RATE/len(m);self.assertAlmostEqual(f/200,s['size'],delta=.03,msg=name)
                self.assertAlmostEqual(np.sqrt(np.mean(y**2)),np.sqrt(np.mean(x**2)),delta=.01);self.assertAlmostEqual(len(y)/vs.RATE,2/s['speed'],delta=.45)
if __name__=='__main__':unittest.main()
