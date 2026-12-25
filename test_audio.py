from pathlib import Path
import unittest,wave
from windows_audio import load_pcm,RATE
from game import ROOT

class NativeAudioTests(unittest.TestCase):
    def test_original_assets_decode(self):
        files=list((ROOT/'assets/Sound').glob('*.wav'))
        self.assertEqual(len(files),18)
        for f in files:
            with wave.open(str(f),'rb') as wav:
                target=round(wav.getnframes()*RATE/wav.getframerate())
            self.assertEqual(len(load_pcm(f)),target*4,f.name)
if __name__=="__main__":unittest.main()
