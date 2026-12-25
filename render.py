"""Draw the original 800x600 vector playfield and glyphs using Pygame."""
import pygame as pg
from game import (WIDTH,HEIGHT,CENTER,HBORDER,VBORDER,COLORS,TICK_SECONDS,ZOOM_TICKS,
                  DEATH_TICKS,DEATH_HOLD_TICKS,LEVEL_CLEAR_TICKS,
                  GAMEOVER_TICKS,GAMEOVER_GROW_SECONDS,GAMEOVER_HOLD_SECONDS,
                  GAMEOVER_SHRINK_SECONDS)
from vector_data import GLYPHS,DEMO_POINTS

BLACK=(0,0,0); RED,GREEN,BLUE,MAGENTA,CYAN,YELLOW,WHITE=COLORS


class VectorGlow:
    """Soft CRT-style phosphor bloom behind the original crisp geometry.

    Blur at half and quarter resolution and reuse buffers. The unblurred frame remains
    intact; additive coloured light only brightens the surrounding pixels.
    """
    def __init__(self, size):
        half_size=tuple(max(1,n//2) for n in size)
        self.half=pg.Surface(half_size).convert()
        self.near=pg.Surface(half_size).convert()
        quarter_size=tuple(max(1,n//4) for n in size)
        self.quarter=pg.Surface(quarter_size).convert()
        self.wide=pg.Surface(quarter_size).convert()
        self.halo=pg.Surface(size).convert()
        self.output=pg.Surface(size).convert()

    def apply(self, source, intensity=1.0):
        if intensity<=0:return source
        intensity=min(1.0,intensity)
        pg.transform.smoothscale(source,self.half.get_size(),self.half)
        pg.transform.gaussian_blur(self.half,2,False,self.near)
        pg.transform.smoothscale(self.half,self.quarter.get_size(),self.quarter)
        pg.transform.gaussian_blur(self.quarter,3,False,self.wide)
        self.output.blit(source,(0,0))
        # Two scales approximate the tight core and softer outer halo.
        for blurred,strength in ((self.wide,3),(self.near,2)):
            pg.transform.smoothscale(blurred,source.get_size(),self.halo)
            if intensity<1.0:
                factor=round(intensity*255)
                self.halo.fill((factor,factor,factor),special_flags=pg.BLEND_RGB_MULT)
            for _ in range(strength):
                self.output.blit(self.halo,(0,0),special_flags=pg.BLEND_RGB_ADD)
        return self.output

def line(s,color,a,b):
    pg.draw.line(s,color,(round(a[0]),round(a[1])),(round(b[0]),round(b[1])))
def rect(s,color,x,y,w,h):
    pg.draw.rect(s,color,(round(x),round(y),max(1,round(w)),max(1,round(h))))
def glyph(s,char,x,y,scale,color):
    if char==" ":return
    for a,b,c,d in GLYPHS.get(char.upper(),()):
        line(s,color,(x+a*scale,y+b*scale),(x+c*scale,y+d*scale))
def text(s,value,x,y,scale=2,color=WHITE,center=False):
    st=str(value).upper()
    if center:x-=len(st)*scale*5/2
    for i,ch in enumerate(st):glyph(s,ch,x+i*scale*5,y,scale,color)
def cross_shape(s,x,y,color,size=7):
    line(s,color,(x-size,y),(x+size,y));line(s,color,(x,y-size),(x,y+size))
def draw_player(s,pos,pw,counter):
    x,y=pos;corner=pw*.7;half=pw/2
    c1,c2=(MAGENTA,GREEN) if counter%30>15 else (GREEN,MAGENTA)
    for dx,dy in ((0,-1),(-1,0),(0,1),(1,0)):
        line(s,c1,(x+dx*pw,y+dy*pw),(x+dx*half,y+dy*half))
    for dx,dy in ((1,1),(-1,1),(1,-1),(-1,-1)):
        line(s,c2,(x+dx*corner,y+dy*corner),(x+dx*corner/2,y+dy*corner/2))
def draw_trail(s,trail,counter):
    col=MAGENTA if counter%30>15 else GREEN
    for seg in trail.segments:line(s,col,seg.a,seg.b)
    p=trail.loop_points()
    if len(p)>2:
        for i,(a,b) in enumerate(zip(p,p[1:]+p[:1])):
            line(s,MAGENTA if i%2 else GREEN,a,b)

def draw_scores(s,scores,yoffset=100,flasher=-1,counter=0):
    text(s,"TOP SCORES",340,25+yoffset,2,BLUE)
    for value,x in (("SCORE",270),("NAME",370),("LEVEL",460)):
        text(s,value,x,50+yoffset,2,RED)
    for i,(score,name,level) in enumerate(scores):
        c=(RED if counter%20<10 else BLUE) if i==flasher else GREEN
        text(s,score,310-len(str(score))*9,80+i*20+yoffset,2,c)
        text(s,name,370,80+i*20+yoffset,2,c)
        text(s,level,470,80+i*20+yoffset,2,c)

def draw_hud(s,game,topscore):
    text(s,"1 UP",60,0,2,BLUE)
    text(s,game.score,60,20,2,WHITE)
    text(s,max(topscore,game.score),370,0,2,WHITE)
    text(s,"LEVEL "+str(game.level),WIDTH-HBORDER-100,HEIGHT-VBORDER+10,2,BLUE)
    for m in range(1,game.lives):
        x,y=HBORDER+m*20,HEIGHT-VBORDER+10
        cross_shape(s,x,y,MAGENTA,4)
        line(s,GREEN,(x+2,y+2),(x-3,y-3));line(s,GREEN,(x-2,y+2),(x+3,y-3))

PHOTON=[((0,-10),(9,5),(-9,5)),((5,-9),(5,9),(-10,0)),
        ((9,-5),(0,10),(-9,-5)),((10,0),(-5,9),(-5,-9))]
STAR=[((0,-10,-3,0),(9,-2,-2,-2),(2,-2,7,9),(3,0,-7,9),(0,3,-9,-2)),
      ((0,10,3,0),(-9,2,2,2),(-2,2,-7,-9),(-3,0,7,-9),(0,-3,9,2))]
def shape(s,color,pos,points,scale=1):
    x,y=pos
    pp=[(x+scale*u,y+scale*v) for u,v in points]
    for a,b in zip(pp,pp[1:]+pp[:1]):line(s,color,a,b)
def draw_particles(s,game,spheres):
    if game.bond_state=="red":bc=RED
    elif game.bond_state=="blue":bc=BLUE
    else:bc=(GREEN,YELLOW,WHITE)[(game.bond_clock//10)%3]
    for a,b in game.bonds:
        line(s,bc,a.pos,b.pos)
    for e in game.entities:
        x,y=e.pos;c=COLORS[e.color%7]
        if e.kind=="nucleus":
            if e.dying:cross_shape(s,x,y,c)
            else:s.blit(spheres[e.color%7],(round(x)-6,round(y)-6))
        elif e.kind=="electron":
            if e.free or e.dying:cross_shape(s,x,y,c,2)
            else:rect(s,c,x,y,2,2)
        elif e.kind=="photon":
            c=(RED,GREEN,BLUE)[game.counter%3]
            shape(s,c,(x,y),PHOTON[e.phase%4],2 if e.dying else 1)
        elif e.kind=="tank":
            c=BLUE if e.timer>10 else WHITE
            if e.dying:cross_shape(s,x,y,c)
            else:
                frame=(e.phase//4)%8;horizontal=frame in (4,5,6,7)
                r=15 if frame%4==2 else 12 if frame%4 in (1,3) else 10
                p=((0,-r),(9,5),(-9,5));q=((0,r),(-9,-5),(9,-5))
                if horizontal:p=tuple((v,u) for u,v in p);q=tuple((v,u) for u,v in q)
                shape(s,c,(x,y),p);shape(s,c,(x,y),q)
        elif e.kind=="mine":
            if e.dying:cross_shape(s,x,y,GREEN,5)
            else:
                d=e.timer//15;shape(s,GREEN,(x,y),((0,-d),(d,0),(0,d),(-d,0)))
        elif e.kind=="star":
            c=WHITE if game.star_timer<60 and (game.star_timer//8)%2==0 else YELLOW
            if e.dying:cross_shape(s,x,y,c)
            else:
                for a,b,d,f in STAR[(e.phase//4)%2]:
                    line(s,c,(x+a,y+b),(x+d,y+f))
        elif e.kind=="pulsar":
            if e.dying:cross_shape(s,x,y,WHITE)
            else:
                rect(s,WHITE,x-2,y,5,5);frame=e.phase//4;c=(RED,GREEN,BLUE)[frame%3]
                arms=[[(0,0),(0,-10)],[(0,-10),(-10,-20)],[(0,-10),(10,-20)],
                      [(-10,-20),(-25,-20)],[(10,-20),(25,-20)],
                      [(-25,-20),(-35,-10)],[(25,-20),(35,-10)],
                      [(-35,-10),(-35,12)],[(35,-10),(35,12)],
                      [(-35,12),(-15,25)],[(35,12),(15,25)],
                      [(-15,25),(0,25)],[(15,25),(0,25)]]
                count=sum((frame>4,2*(frame>5),2*(frame>6),2*(frame>7),2*(frame>8),2*(frame>9),2*(frame>10)))
                for a,b in arms[:count]:
                    line(s,c,(x+a[0],y+a[1]),(x+b[0],y+b[1]))
    for p in game.points:
        c=(RED,GREEN,BLUE,WHITE)[(p.life//2)&3]
        if p.life<10:text(s,p.value,p.x-10,p.y-5,2,c)
        else:
            d=(p.life-6)/2;r=d*.7
            cross_shape(s,p.x,p.y,c,d)
            line(s,c,(p.x-r,p.y-r),(p.x+r,p.y+r));line(s,c,(p.x-r,p.y+r),(p.x+r,p.y-r))

def gameover_animation(state_ticks):
    """Grow, hold, shrink, then leave only the score on screen."""
    age=(GAMEOVER_TICKS-state_ticks)*TICK_SECONDS
    if age<GAMEOVER_GROW_SECONDS:
        progress=max(0,age/GAMEOVER_GROW_SECONDS)
        enemies=True
    elif age<GAMEOVER_GROW_SECONDS+GAMEOVER_HOLD_SECONDS:
        progress=1;enemies=True
    elif age<GAMEOVER_GROW_SECONDS+GAMEOVER_HOLD_SECONDS+GAMEOVER_SHRINK_SECONDS:
        progress=max(0,1-(age-GAMEOVER_GROW_SECONDS-GAMEOVER_HOLD_SECONDS)/GAMEOVER_SHRINK_SECONDS)
        enemies=False
    else:
        progress=0;enemies=False
    return 400/30*progress,(0,55+round(200*progress),0),enemies

def draw_game(s,game,spheres,high):
    if game.state=="gameover":
        sc,color,enemies=gameover_animation(game.state_ticks)
        draw_hud(s,game,high)
        if enemies:draw_particles(s,game,spheres)
        if sc>0:text(s,"GAME OVER",400,300-sc*3,sc,color,True)
        return
    draw_particles(s,game,spheres);draw_hud(s,game,high)
    if game.state=="zoom":
        t=400*game.state_ticks/ZOOM_TICKS
        x,y=CENTER
        for dx,dy in ((1,1),(-1,1),(-1,-1),(1,-1)):
            line(s,MAGENTA,(x+dx*t/2,y+dy*t/2),(x+dx*t,y+dy*t))
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            line(s,GREEN,(x+dx*t/2,y+dy*t/2),(x+dx*t,y+dy*t))
    elif game.state=="death":
        if DEATH_TICKS-game.state_ticks<DEATH_HOLD_TICKS:
            draw_player(s,game.player,game.pw,game.counter);draw_trail(s,game.trail,game.counter)
        for f in game.fragments:
            c=tuple(max(0,n-(50-f.life)*2) for n in f.color)
            rect(s,c,f.x-1,f.y-1,2,2)
    else:
        draw_player(s,game.player,game.pw,game.counter);draw_trail(s,game.trail,game.counter)
        if game.state=="levelclear":
            if game.bonus>0:
                sc=min(10,(LEVEL_CLEAR_TICKS+1-game.clear_ticks)/4)
                text(s,"LEVEL BONUS!",400,270-sc*8,sc,RED,True)
                text(s,game.bonus,400,300+sc*8,sc,RED,True)
            else:text(s,"LEVEL COMPLETE",400,280,5,GREEN,True)

def draw_arcade_title(s,elapsed):
    # The original optional title draws an O and extends its tail into a Q.
    elapsed=min(2.5,elapsed);counter=elapsed*100
    sc=min(18,counter/10)
    if sc<=0:return
    color=(0,0,min(255,128+int(counter/2)))
    xd=(WIDTH-7*sc*6)/2;yd=(HEIGHT-18*sc)/2-50
    for i,ch in enumerate("OUANTUM"):
        glyph(s,ch,xd+i*6*sc,yd,sc,color)
    line(s,color,(xd+3*sc,yd+5*sc),(xd+8*sc,yd+8*sc))
    x=xd+8*sc+max(0,counter/10-7)*31
    y=yd+8*sc
    line(s,color,(xd+8*sc,y),(x,y))
    draw_player(s,(x,y),1+sc/2,int(counter))
    if sc>10:
        credit_scale=(sc-10)/2
        text(s,"BY MARK INCITTI - 2001",400,400,credit_scale,BLUE,True)
        text(s,"PORTED TO BLITZMAX IN 2006",400,450,credit_scale,BLUE,True)
    text(s,"PRESS LEFT MOUSE BUTTON OR ENTER TO START",400,550,2,WHITE,True)

def draw_title(s,elapsed,arcade=False):
    if arcade:return draw_arcade_title(s,elapsed)
    elapsed=min(3.0,elapsed);sc=min(18,elapsed*10)
    c=(0,0,min(255,128+int(elapsed*100/3)))
    text(s,"BLITZUM",400,180-sc*3,sc,c,True)
    if sc>10:
        credit_scale=(sc-10)/2
        text(s,"PLUS",400,260,min(6,credit_scale*1.5),MAGENTA,True)
        text(s,"BY MARK INCITTI - 2001",400,400,min(3,credit_scale),BLUE,True)
        text(s,"PORTED TO BLITZMAX IN 2006",400,445,min(2.5,credit_scale),BLUE,True)
        text(s,"PYTHON PORT - 2026",400,474,min(2,credit_scale),BLUE,True)
    if elapsed>=1.8:
        p=(655-(elapsed-1.8)*500,350)
        line(s,BLUE,(655,350),p)
        draw_player(s,p,10,int(elapsed*100))
    if elapsed>1.2:text(s,"PRESS LEFT MOUSE BUTTON OR ENTER TO START",400,550,2,WHITE,True)

def draw_instructions(s,elapsed,spheres):
    counter=min(399,int(elapsed*100))
    text(s,"CAPTURE ATOMIC PARTICLES",400,40,2,GREEN,True)
    s.blit(spheres[0],(290,110))
    if counter>200:
        text(s,"NUCLEUS -",460,110,2,WHITE);text(s,"300 POINTS",480,130,2,WHITE)
    if counter>240:
        text(s,"ELECTRONS -",460,160,2,WHITE);text(s,"20 POINTS",480,180,2,WHITE)
    if counter>290:text(s,"AVOID DEADLY PARTICLES",400,450,2,GREEN,True)
    if counter>360:text(s,"OR CAPTURE THEM FOR EXTRA POINTS",400,480,2,GREEN,True)
    rect(s,RED,280,120-counter/5,2,2);rect(s,RED,230+counter/6,95,2,2)
    positions=[(x+40,y+40) for x,y in DEMO_POINTS[:min(30,counter//10+1)]]
    for a,b in zip(positions,positions[1:]):line(s,MAGENTA if counter//10%2 else GREEN,a,b)
    draw_player(s,positions[-1],6,counter)
    text(s,"CIRCLE PARTICLES WITH YOUR TRAIL",400,530,2,WHITE,True)
