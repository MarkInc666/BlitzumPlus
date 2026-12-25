import math, random, tempfile, unittest
from pathlib import Path
from game import (Game,Trail,Entity,CENTER,difficulty,segment_intersection,point_in_poly,polygon_area,MAXNUCS,MAXSTARS,DEATH_TICKS,ZOOM_TICKS,LEVEL_CLEAR_TICKS,GAMEOVER_TICKS)
from scores import load,save,qualify,insert

class GeometryTests(unittest.TestCase):
    def test_axis_intersection(self):
        self.assertEqual(segment_intersection((0,10),(20,10),(10,0),(10,20))[0],(10,10))
        self.assertIsNone(segment_intersection((0,0),(5,0),(10,-1),(10,5)))
    def test_lasso_captures_axis_aligned_loop(self):
        tr=Trail(25)
        points=[(10,10),(100,10),(100,100),(10,100),(10,10)]
        result=None
        for a,b in zip(points,points[1:]):result=tr.add(a,b)
        self.assertIsNotNone(result)
        self.assertTrue(point_in_poly((50,50),result))
        self.assertFalse(point_in_poly((150,50),result))
        self.assertGreater(polygon_area(result),8000)
        self.assertTrue(tr.looping)
        for _ in range(6):tr.age()
        self.assertFalse(tr.looping)
    def test_lasso_self_intersection_not_reversal(self):
        tr=Trail()
        self.assertIsNone(tr.add((0,0),(50,0)))
        self.assertIsNone(tr.add((50,0),(100,0)))
        self.assertIsNone(tr.add((100,0),(10,0)))
        self.assertFalse(tr.looping)
    def test_tail_decay_and_cut(self):
        tr=Trail(3)
        tr.add((0,0),(20,0));tr.add((20,0),(40,0));tr.add((40,0),(60,0))
        self.assertTrue(tr.cut_by((30,-5),(30,5)))
        self.assertEqual(len(tr.segments),1)
        self.assertEqual(tr.segments[0].a,(40,0))
        for _ in range(4):tr.age()
        self.assertFalse(tr.segments)

class GameTests(unittest.TestCase):
    def test_original_difficulty(self):
        d=difficulty(1)
        self.assertEqual((d.nuclei,d.trail,d.tanks,d.stars,d.pulsars),(3,25,0,0,0))
        self.assertEqual(difficulty(6).stars,1)
        self.assertEqual(difficulty(8).pulsars,1)
        self.assertEqual(difficulty(14).tanks,1)
        self.assertEqual(difficulty(100).nuclei,MAXNUCS)
        self.assertEqual(difficulty(100).trail,12)
    def test_single_nucleus_electron_score(self):
        g=Game(seed=123);n=Entity("nucleus",300,200)
        e=Entity("electron",10,20,parent=n)
        g.entities=[n,e];g.bonds=[]
        g.capture([(250,150),(350,150),(350,250),(250,250)])
        self.assertTrue(n.dying);self.assertTrue(e.with_nucleus)
        g.finalize_capture()
        self.assertEqual(g.score,320);self.assertEqual(g.entities,[])
    def test_double_capture_and_electrons(self):
        g=Game(seed=123);n=Entity("nucleus",300,200)
        ph=Entity("photon",330,220);e=Entity("electron",10,20,parent=n)
        g.entities=[n,ph,e];g.bonds=[]
        g.capture([(250,150),(350,150),(350,250),(250,250)])
        self.assertEqual(g.pending_kills,2)
        g.finalize_capture()
        self.assertEqual(g.score,1040)
    def test_electron_survives_parent(self):
        g=Game(seed=0);n=Entity("nucleus",300,200)
        e=Entity("electron",100,0,parent=n,prev_parent=n.pos)
        g.entities=[n,e];g.bonds=[]
        g.capture([(290,190),(310,190),(310,210),(290,210)])
        g.finalize_capture();g.update_enemies()
        self.assertTrue(e.free);self.assertEqual(e.pos,(400,200));self.assertEqual(g.score,300)
        g.capture([(390,190),(410,190),(410,210),(390,210)])
        g.finalize_capture();self.assertEqual(g.score,500)
    def test_player_drawing_a_real_loop(self):
        g=Game(1,seed=7);g.state="playing";g.player=g.old_player=(300,200)
        n=Entity("nucleus",323,223);g.entities=[n];g.bonds=[]
        for dx,dy in ((1,0),(0,1),(-1,0),(0,-1)):
            for _ in range(5):g.step(g.player,(dx,dy))
        self.assertTrue(g.trail.looping);self.assertTrue(n.dying)
        for _ in range(7):g.step(g.player)
        self.assertEqual(g.score,300);self.assertEqual(g.state,"levelclear")
    def test_level_clear_requires_electrons(self):
        g=Game(seed=0);p=Entity("nucleus",100,100)
        e=Entity("electron",200,200,parent=p,free=True,vx=1,vy=1)
        g.entities=[e];g.bonds=[];g.state="playing";g.player=CENTER
        g.step(CENTER);self.assertEqual(g.state,"playing")
        g.entities=[];g.step(CENTER);self.assertEqual(g.state,"levelclear")
        for _ in range(61):g.step()
        self.assertEqual(g.level,2);self.assertEqual(g.state,"zoom")
        self.assertEqual(len(g.nuclei),difficulty(2).nuclei)
    def test_levelclear_keeps_hazards_moving_and_player_can_capture(self):
        g=Game(3,seed=7);g.state="playing";g.player=g.old_player=(300,200)
        ph=Entity("photon",323,223)
        g.entities=[ph];g.bonds=[];g.step(g.player)
        self.assertEqual(g.state,"levelclear")
        self.assertEqual(g.score,g.bonus)
        before=g.clear_ticks;ph.vx=.1;before_pos=ph.pos
        for dx,dy in ((1,0),(0,1),(-1,0),(0,-1)):
            for _ in range(5):g.step(g.player,(dx,dy))
        self.assertNotEqual(ph.pos,before_pos)
        self.assertTrue(ph.dying)
        self.assertTrue(g.trail.looping)
        for _ in range(7):g.step(g.player)
        self.assertEqual(g.state,"levelclear")
        self.assertLess(g.clear_ticks,before)
        self.assertEqual(g.score,g.bonus+200)
        self.assertNotIn(ph,g.entities)
        for _ in range(g.clear_ticks):g.step(g.player)
        self.assertEqual(g.level,4)
        self.assertEqual(g.state,"zoom")
        self.assertEqual(g.bonus,0)
    def test_death_in_levelclear_resumes_without_double_bonus(self):
        g=Game(3,seed=7);g.state="playing";g.entities=[];g.bonds=[]
        g.step(CENTER);bonus=g.score;remaining=g.clear_ticks
        g.entities=[Entity("photon",*CENTER)]
        g.step(CENTER)
        self.assertEqual(g.state,"death")
        for _ in range(DEATH_TICKS):g.step()
        self.assertEqual(g.lives,2)
        self.assertEqual(g.state,"zoom")
        for _ in range(ZOOM_TICKS):g.step()
        self.assertEqual(g.state,"levelclear")
        self.assertEqual(g.clear_ticks,remaining)
        self.assertEqual(g.score,bonus)
        for _ in range(remaining):g.step(CENTER)
        self.assertEqual(g.level,4)
        self.assertEqual(g.score,bonus)
    def test_last_second_capture_is_awarded(self):
        g=Game(3,seed=7);g.state="playing";g.entities=[];g.bonds=[]
        g.step(CENTER);bonus=g.score
        g.clear_ticks=g.state_ticks=1
        ph=Entity("photon",300,200)
        g.entities=[ph]
        g.capture([(280,180),(320,180),(320,220),(280,220)])
        g.step(CENTER)
        self.assertEqual(g.score,bonus+200)
        self.assertEqual(g.level,4)
    def test_death_on_last_life_during_levelclear(self):
        g=Game(3,seed=7,lives=1);g.state="playing";g.entities=[];g.bonds=[]
        g.step(CENTER);self.assertEqual(g.state,"levelclear")
        g.entities=[Entity("photon",*CENTER)]
        g.step(CENTER)
        for _ in range(DEATH_TICKS):g.step()
        self.assertEqual(g.state,"gameover")
        self.assertEqual(g.state_ticks,GAMEOVER_TICKS)
        self.assertEqual(g.lives,0)
    def test_red_bond_collision_but_blue_safe(self):
        g=Game(20,seed=1)
        a=Entity("nucleus",400,100);b=Entity("nucleus",400,500)
        g.entities=[a,b];g.bonds=[(a,b)];g.player=(400,300);g.old_player=(395,300)
        g.bond_clock=0;self.assertFalse(g.collides())
        g.bond_clock=g.diff.bond_dead;self.assertTrue(g.collides())
    def test_player_death_preserves_surviving_nuclei(self):
        g=Game(1,seed=1);g.state="playing";n=g.nuclei[0]
        g.entities=[n];g.bonds=[];g.player=n.pos
        self.assertTrue(g.collides());g.death()
        for _ in range(DEATH_TICKS):g.step()
        self.assertEqual(g.lives,2);self.assertEqual(len(g.nuclei),1);self.assertEqual(g.state,"zoom")
        self.assertEqual(g.player,CENTER);self.assertEqual(g.pw,4)
    def test_award_free_life(self):
        g=Game(seed=2);g.award(42000)
        self.assertEqual(g.lives,5);self.assertEqual(g.next_free,60000)
    def test_seeded_game_stress(self):
        rng=random.Random(1234)
        for level in (1,2,6,8,10,14,25,50,80,100):
            g=Game(level,seed=level,lives=20)
            for i in range(1200):
                g.step((rng.randrange(60,740),rng.randrange(30,570)))
                g.events.clear()
                self.assertTrue(math.isfinite(g.player[0]) and math.isfinite(g.player[1]))
                self.assertLessEqual(sum(p.kind=="star" for p in g.entities),MAXSTARS)
                self.assertTrue(all(math.isfinite(e.x) and math.isfinite(e.y) for e in g.entities))

class ScoreTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"scores"/"hiscores.dat"
            table=load(p);self.assertEqual(len(table),10)
            i=qualify(table,50000);self.assertEqual(i,0)
            table=insert(table,i,50000,"ABC",7);save(p,table)
            self.assertEqual(load(p),table)
            self.assertEqual(table[1][2],20)
if __name__=="__main__":unittest.main()
