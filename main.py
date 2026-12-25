"""Blitzum Plus, original Quantum-inspired mouse/trackball lasso game."""
import argparse
import os
import sys
from pathlib import Path
import pygame as pg
from game import Game, Trail, ROOT, WIDTH, HEIGHT, CENTER, HBORDER, VBORDER, TICK_SECONDS, PLAY_STATES, GAMEOVER_TICKS, clamp, point_in_poly
from render import VectorGlow, draw_game, draw_title, draw_scores, draw_instructions, text, draw_player, draw_trail, glyph, BLUE, RED, WHITE, GREEN, MAGENTA, YELLOW
from scores import load as load_scores, save as save_scores, qualify, insert, load_highest, save_highest, load_glow, save_glow, GLOW_LEVELS
from audio import Audio

class App:
    def __init__(self,root=ROOT,smoke=False,arcade=False,debug=False,lives=3):
        self.root=Path(root)
        self.arcade=arcade;self.debug=debug;self.starting_lives=lives;self.debug_hold=False
        pg.init()
        self.screen=pg.display.set_mode((WIDTH,HEIGHT),pg.RESIZABLE)
        pg.display.set_caption("Quantum" if self.arcade else "Blitzum Plus")
        self.canvas=pg.Surface((WIDTH,HEIGHT)).convert()
        self.glow=VectorGlow((WIDTH,HEIGHT));self.glow_message_until=0
        image=pg.image.load(str(self.root/"assets/Gfx/SPHERES.BMP")).convert()
        image.set_colorkey((0,0,0))
        self.spheres=[image.subsurface((i*13,0,13,13)).copy() for i in range(7)]
        self.audio=Audio(pg,self.root)
        self.scorefile=self.root/"scores/hiscores.dat"
        self.settings=self.root/"settings.json"
        self.glow_level=load_glow(self.settings)
        self.scores=load_scores(self.scorefile);self.highest=load_highest(self.settings)
        self.state="title";self.state_time=0;self.acc=0;self.counter=0;self.running=True
        self.game=None;self.menu_pos=CENTER;self.menu_trail=Trail(24);self.level_offset=0;self.level_index=0
        self.selection=None;self.select_timer=360;self.entry_index=None;self.initials="";self.entry_timer=750
        self.fullscreen=False;self.focus=True;self.trackball=True;self.paused=False;self.smoke=smoke
        self.clock=pg.time.Clock()
        pg.mouse.set_visible(False)

    def viewport(self):
        w,h=self.screen.get_size();scale=min(w/WIDTH,h/HEIGHT)
        size=(max(1,round(WIDTH*scale)),max(1,round(HEIGHT*scale)))
        return ((w-size[0])//2,(h-size[1])//2,size[0],size[1])

    def logical_mouse(self):
        x,y=pg.mouse.get_pos();l,t,w,h=self.viewport()
        return (clamp((x-l)*WIDTH/w,0,WIDTH),clamp((y-t)*HEIGHT/h,0,HEIGHT))

    def warp(self,p):
        if not self.focus or self.smoke:return
        l,t,w,h=self.viewport()
        pg.mouse.set_pos((round(l+p[0]*w/WIDTH),round(t+p[1]*h/HEIGHT)))

    def set_state(self,state):
        self.state=state;self.state_time=0;self.acc=0
        if state in ("select","initials"):
            self.menu_pos=CENTER;self.menu_trail.clear();self.warp(CENTER)
        if state!="game":self.audio.update_bond(None)
        pg.mouse.set_visible(False)

    def begin_select(self):
        self.level_offset=0;self.level_index=0;self.selection=None;self.select_timer=360
        self.menu_trail=Trail(24);self.set_state("select")

    def begin_game(self,level):
        self.game=Game(level,lives=self.starting_lives);self.paused=False;self.debug_hold=False;self.set_state("game");self.warp(CENTER)

    def finish_game(self):
        if self.game is None:return
        if self.debug:
            self.set_state("scores");return
        self.highest=max(self.highest,self.game.level-1)
        try:save_highest(self.settings,self.highest)
        except OSError:pass
        ix=qualify(self.scores,self.game.score)
        if ix is not None:
            self.entry_index=ix;self.initials="";self.entry_timer=750;self.selection=None
            self.menu_trail=Trail(30);self.set_state("initials")
        else:self.set_state("scores")

    def save_score(self):
        if self.entry_index is not None and self.game is not None:
            self.scores=insert(self.scores,self.entry_index,self.game.score,self.initials,self.game.level)
            try:save_scores(self.scorefile,self.scores)
            except OSError as exc:print(f"Could not save scores: {exc}")
        self.entry_index=None;self.set_state("scores")

    def select_level(self,index):
        self.level_index=index;self.selection=index;self.audio.play("bonus")
        if not self.menu_trail.looping:self.begin_game(index*2+1+self.level_offset)

    def change_selection(self,direction):
        if direction>0:
            if self.level_index<4:self.level_index+=1
            elif self.level_offset+9<self.highest:self.level_offset+=2
        elif self.level_index>0:self.level_index-=1
        elif self.level_offset>0:self.level_offset-=2

    def choose_letter(self,index):
        self.audio.play("splitter1")
        if index==29:self.save_score();return
        if index==28:self.initials=self.initials[:-1]
        elif len(self.initials)<3:self.initials+=("." if index==26 else " " if index==27 else chr(65+index))

    def debug_next_level(self):
        if not self.debug or self.state!="game" or self.game.state not in PLAY_STATES:return
        self.game.bonus=0;self.game.start_level(self.game.level+1)
        self.paused=False;self.debug_hold=False;self.warp(CENTER)

    def handle(self,e):
        if e.type==pg.QUIT:self.running=False;return
        if e.type==getattr(pg,"WINDOWFOCUSLOST",-100):
            self.focus=False;self.debug_hold=False
        if e.type==getattr(pg,"WINDOWFOCUSGAINED",-101):
            self.focus=True
            if self.state=="game" and self.game:self.warp(self.game.player)
        if e.type==pg.KEYDOWN and e.key==pg.K_F2:
            self.glow_level=GLOW_LEVELS[(GLOW_LEVELS.index(self.glow_level)+1)%len(GLOW_LEVELS)]
            self.glow_message_until=pg.time.get_ticks()+1800
            if not self.smoke:
                try:save_glow(self.settings,self.glow_level)
                except OSError:pass
            return
        if e.type==pg.KEYDOWN and e.key==pg.K_F11:
            self.fullscreen=not self.fullscreen
            self.screen=pg.display.set_mode((0,0),pg.FULLSCREEN) if self.fullscreen else pg.display.set_mode((WIDTH,HEIGHT),pg.RESIZABLE)
            return
        if e.type==pg.VIDEORESIZE and not self.fullscreen:
            self.screen=pg.display.set_mode(e.size,pg.RESIZABLE)
            return
        if e.type==pg.MOUSEBUTTONDOWN and e.button==1 and self.state in ("title","scores","instructions"):
            self.begin_select();return
        if self.debug and self.state=="game":
            if e.type==pg.MOUSEBUTTONDOWN:
                if e.button==1:self.debug_next_level();return
                if e.button==2:self.debug_hold=True;return
                if e.button==3:self.debug_hold=False;return
            if e.type==pg.MOUSEBUTTONUP and e.button==2:self.debug_hold=False;return
        if e.type!=pg.KEYDOWN:return
        key=e.key
        if key==pg.K_ESCAPE:
            if self.state=="initials":self.save_score()
            elif self.state=="title":self.running=False
            else:self.set_state("title")
            return
        if self.state in ("title","scores","instructions"):
            if key in (pg.K_RETURN,pg.K_SPACE):self.begin_select()
            elif key==pg.K_F1:self.set_state("instructions")
            elif key==pg.K_F7:self.set_state("scores")
        elif self.state=="select":
            if key==pg.K_LEFT:self.change_selection(-1)
            elif key==pg.K_RIGHT:self.change_selection(1)
            elif key in (pg.K_RETURN,pg.K_SPACE):self.begin_game(self.level_index*2+1+self.level_offset)
        elif self.state=="initials":
            if key==pg.K_RETURN:self.save_score()
            elif key==pg.K_BACKSPACE:self.initials=self.initials[:-1]
            elif len(self.initials)<3 and getattr(e,"unicode","").upper() in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789. " and getattr(e,"unicode",""):
                self.initials+=e.unicode.upper()
        elif self.state=="game":
            if self.debug and key==pg.K_F3:self.debug_next_level()
            elif key==pg.K_p:
                self.paused=not self.paused
                if not self.paused:self.warp(self.game.player)
            elif key==pg.K_m:
                self.trackball=not self.trackball
                if self.trackball:self.warp(self.game.player)
            elif key==pg.K_RETURN and self.game.state=="gameover" and self.game.state_ticks<GAMEOVER_TICKS-30:self.finish_game()

    def update_menu_trail(self,mouse,select=True):
        previous=self.menu_pos
        self.menu_pos=(clamp(mouse[0],HBORDER/2,WIDTH-HBORDER/2),clamp(mouse[1],VBORDER/2,HEIGHT-VBORDER/2))
        finished=self.menu_trail.age()
        if finished and self.selection is not None:
            index=self.selection;self.selection=None
            if select:self.begin_game(index*2+1+self.level_offset)
            else:self.choose_letter(index)
            return
        poly=self.menu_trail.add(previous,self.menu_pos)
        if poly and self.selection is None:
            if select:
                for i in range(5):
                    if point_in_poly((205+i*100,405),poly):
                        self.selection=i;self.level_index=i;self.audio.play("bonus");break
            else:
                for row in reversed(range(3)):
                    for col in reversed(range(10)):
                        if point_in_poly((215+col*40,295+90*row),poly):
                            self.selection=row*10+col;break
                    if self.selection is not None:break
        self.warp(self.menu_pos)

    def tick(self):
        self.counter+=1
        if self.state in ("title","scores","instructions"):
            if self.state_time >= {"title":4.0 if self.arcade else 4.5,"scores":5.25,"instructions":5.5}[self.state]:
                self.set_state({"title":"scores","scores":"instructions","instructions":"title"}[self.state])
            return
        if self.state=="select":
            self.select_timer-=1
            if self.select_timer<=0:self.begin_game(1);return
            mouse=self.logical_mouse()
            if self.focus:
                self.update_menu_trail(mouse,True)
                if self.state!="select":return
                if self.counter%3==0 and mouse[1]>200 and self.selection is None:
                    if mouse[0]>640 and self.level_offset+9<self.highest:self.level_offset+=2
                    elif mouse[0]<160 and self.level_offset>0:self.level_offset-=2
            return
        if self.state=="initials":
            self.entry_timer-=1
            if self.entry_timer<=0:self.save_score();return
            if self.focus:self.update_menu_trail(self.logical_mouse(),False)
            return
        if self.state=="game" and self.game is not None:
            if self.paused or self.debug_hold or not self.focus:self.audio.update_bond(None);return
            previous=self.game.state
            keys=pg.key.get_pressed()
            key=(int(keys[pg.K_RIGHT])-int(keys[pg.K_LEFT]),int(keys[pg.K_DOWN])-int(keys[pg.K_UP]))
            self.game.step(self.logical_mouse() if self.focus else self.game.player,key)
            if self.game.state in PLAY_STATES and self.trackball:self.warp(self.game.player)
            elif previous not in PLAY_STATES and self.game.state in PLAY_STATES:self.warp(self.game.player)
            for name in self.game.events:self.audio.play(name)
            self.game.events.clear();self.audio.update_bond(self.game)
            if self.game.state=="gameover" and self.game.state_ticks<=0:self.finish_game()
    def draw(self):
        c=self.canvas;c.fill((0,0,0))
        if self.state=="title":draw_title(c,self.state_time,self.arcade)
        elif self.state=="scores":
            draw_scores(c,self.scores)
            color=(RED,GREEN,BLUE,WHITE)[int(min(3.735,self.state_time)/.15)%4]
            text(c,"PRESS LEFT MOUSE BUTTON OR ENTER TO START",400,450,2,color,True)
        elif self.state=="instructions":draw_instructions(c,self.state_time,self.spheres)
        elif self.state=="select":
            text(c,"QUANTUM" if self.arcade else "BLITZUM",400,45,14,BLUE,True)
            if not self.arcade:text(c,"PLUS",400,145,4,MAGENTA,True)
            text(c,"CIRCLE STARTING LEVEL",400,220,2,BLUE,True)
            text(c,"LEFT OR RIGHT TO CHANGE SELECTION",400,240,2,BLUE,True)
            text(c,"TIME",400,270,2,WHITE,True);text(c,self.select_timer//30+1,400,290,2,WHITE,True)
            for i in range(5):
                level=self.level_offset+i*2+1
                text(c,level,200+i*100-10,400,2.5,YELLOW if i==self.level_index else WHITE)
                text(c,max(0,level*3040-3080),200+i*100-25,420,2,RED)
                text(c,"BONUS",200+i*100-25,440,2,RED)
            text(c,"ENTER TO SELECT HIGHLIGHTED LEVEL",400,530,2,WHITE,True)
            draw_trail(c,self.menu_trail,self.counter);draw_player(c,self.menu_pos,4,self.counter)
        elif self.state=="initials":
            if self.entry_index is not None:
                table=insert(self.scores,self.entry_index,self.game.score,self.initials,self.game.level)
                draw_scores(c,table,0,self.entry_index,self.counter)
            text(c,"PLEASE CIRCLE YOUR INITIALS",400,330,2,BLUE,True)
            text(c,"TIME",380,410,2,BLUE);text(c,self.entry_timer//30+1,390,430,2,BLUE)
            for row in range(3):
                for col in range(10):glyph(c,chr(65+row*10+col),210+col*40,290+row*90,2,RED)
            text(c,"OR TYPE INITIALS AND PRESS ENTER",400,565,2,WHITE,True)
            draw_trail(c,self.menu_trail,self.counter);draw_player(c,self.menu_pos,4,self.counter)
        elif self.state=="game":
            draw_game(c,self.game,self.spheres,self.scores[0][0])
            if self.paused or self.debug_hold:text(c,"PAUSED",400,300,5,WHITE,True)
            if self.debug:
                pg.draw.rect(c,(65,65,65),(HBORDER,VBORDER,WIDTH-2*HBORDER,HEIGHT-2*VBORDER),1)
                text(c,"DEBUG F3 NEXT LEVEL",10,HEIGHT-17,1.5,YELLOW)
                text(c,"FPS "+str(round(self.clock.get_fps())),WIDTH-90,HEIGHT-17,1.5,YELLOW)
        l,t,w,h=self.viewport();self.screen.fill((0,0,0))
        frame=self.glow.apply(c,self.glow_level)
        if pg.time.get_ticks()<self.glow_message_until:
            text(frame,"GLOW "+str(self.glow_level),400,582,2,WHITE,True)
        self.screen.blit(pg.transform.scale(frame,(w,h)),(l,t));pg.display.flip()

    def go(self,frames=None):
        count=0
        try:
            while self.running:
                dt=min(self.clock.tick(100)/1000,.1)
                self.state_time+=dt
                for e in pg.event.get():self.handle(e)
                self.acc+=dt
                while self.acc>=TICK_SECONDS and self.running:
                    self.acc-=TICK_SECONDS;self.tick()
                self.draw();count+=1
                if frames is not None and count>=frames:break
        finally:
            self.audio.close();pg.mouse.set_visible(True);pg.quit()

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--smoke-test",action="store_true",help=argparse.SUPPRESS)
    parser.add_argument("--level",type=int,help="Start on a particular level (development testing).")
    parser.add_argument("--arcade",action="store_true",help="Use the original alternate Quantum title.")
    parser.add_argument("--debug",action="store_true",help="Developer controls; test scores are not recorded.")
    parser.add_argument("--lives",type=int,choices=(3,4,5),default=3,help="Starting number of comets.")
    parser.add_argument("--data-dir",type=Path,help=argparse.SUPPRESS)
    args=parser.parse_args()
    app=App(root=args.data_dir or ROOT,smoke=args.smoke_test,arcade=args.arcade,debug=args.debug,lives=args.lives)
    if args.level:app.begin_game(max(1,args.level))
    if args.smoke_test:
        # Exercise each real screen, including the higher-level particle renderers.
        app.draw()
        app.glow_level=1.0
        for level in GLOW_LEVELS:
            app.handle(pg.event.Event(pg.KEYDOWN,key=pg.K_F2))
            assert app.glow_level==level
            app.draw()
        app.glow_message_until=0
        app.set_state("instructions");app.state_time=4;app.draw()
        app.begin_select();app.draw();app.begin_game(40);app.draw()
        assert app.game.lives==args.lives
        app.game.state="playing"
        for _ in range(4):app.game.step(CENTER);app.draw()
        if app.debug:
            app.game.state="playing"
            app.handle(pg.event.Event(pg.KEYDOWN,key=pg.K_F3))
            assert app.game.level==41 and app.game.state=="zoom"
            app.game.state="playing"
            app.handle(pg.event.Event(pg.MOUSEBUTTONDOWN,button=2))
            before=app.game.counter;app.tick()
            assert app.game.counter==before
            app.handle(pg.event.Event(pg.MOUSEBUTTONUP,button=2))
            assert not app.debug_hold
        app.go(frames=5)
    else:app.go()
if __name__=="__main__":main()
