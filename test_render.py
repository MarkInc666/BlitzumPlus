"""Regression tests for optional additive vector glow."""
import unittest
import tempfile
from pathlib import Path
import json
import pygame as pg
from render import VectorGlow,gameover_animation
from game import GAMEOVER_TICKS,TICK_SECONDS
from scores import GLOW_LEVELS,load_glow,save_glow,load_highest,save_highest

class GlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init()
        pg.display.set_mode((1,1))
    @classmethod
    def tearDownClass(cls):
        pg.display.quit()
    def test_coloured_halo_keeps_original_core(self):
        source=pg.Surface((120,100)).convert()
        source.fill((0,0,0))
        pg.draw.line(source,(255,0,255),(30,50),(90,50))
        output=VectorGlow(source.get_size()).apply(source)
        self.assertEqual(output.get_at((60,50))[:3],(255,0,255))
        self.assertEqual(source.get_at((60,52))[:3],(0,0,0))
        r,g,b=output.get_at((60,52))[:3]
        self.assertGreater(r,0)
        self.assertEqual(r,b)
        self.assertEqual(g,0)
        self.assertEqual(output.get_at((0,0))[:3],(0,0,0))
    def test_five_glow_levels_preserve_core(self):
        source=pg.Surface((120,100)).convert()
        source.fill((0,0,0))
        pg.draw.line(source,(255,0,255),(30,50),(90,50))
        glow=VectorGlow(source.get_size())
        strengths=[]
        for level in GLOW_LEVELS:
            output=glow.apply(source,level)
            self.assertEqual(output.get_at((60,50))[:3],(255,0,255))
            strengths.append(output.get_at((60,52))[0])
        self.assertEqual(strengths[0],0)
        self.assertTrue(all(a<b for a,b in zip(strengths,strengths[1:])),strengths)
        self.assertIs(glow.apply(source,0),source)
    def test_previous_frame_does_not_leave_ghosts(self):
        source=pg.Surface((120,100)).convert()
        glow=VectorGlow(source.get_size())
        source.fill((255,255,255))
        glow.apply(source)
        source.fill((0,0,0))
        self.assertEqual(pg.transform.average_color(glow.apply(source))[:3],(0,0,0))
class AnimationTests(unittest.TestCase):
    def test_gameover_grow_hold_shrink_blank(self):
        def at(seconds):return gameover_animation(GAMEOVER_TICKS-round(seconds/TICK_SECONDS))
        self.assertEqual(at(0)[0],0)
        self.assertGreater(at(0.75)[0],at(0.25)[0])
        self.assertTrue(at(1.4)[2])
        self.assertEqual(at(1.4)[0],400/30)
        self.assertFalse(at(2.0)[2])
        self.assertLess(at(2.2)[0],at(1.8)[0])
        self.assertEqual(at(3.0)[0],0)
        self.assertFalse(at(3.0)[2])

class GlowSettingsTests(unittest.TestCase):
    def test_preserves_unlocks_and_other_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"settings.json"
            p.write_text(json.dumps({"highestlevel":67,"other_setting":True}))
            self.assertEqual(load_glow(p),1.0)
            for level in GLOW_LEVELS:
                save_glow(p,level)
                self.assertEqual(load_glow(p),level)
                self.assertEqual(load_highest(p),67)
            save_highest(p,70)
            self.assertEqual(load_glow(p),1.0)
            self.assertEqual(load_highest(p),70)
            self.assertTrue(json.loads(p.read_text())["other_setting"])
            save_glow(p,0.0)
            save_highest(p,80)
            self.assertEqual(load_glow(p),0.0)
    def test_invalid_glow_falls_back(self):
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"settings.json"
            for invalid in (None,"0.5",True,0.42,[],{}):
                p.write_text(json.dumps({"glow":invalid}))
                self.assertEqual(load_glow(p),1.0)
            p.write_text("[]")
            self.assertEqual(load_glow(p),1.0)
            self.assertEqual(load_highest(p),51)
if __name__=='__main__':unittest.main()
