"""Blitzum Plus: simulation port of Mark Incitti's original BlitzMax 2.0."""
from dataclasses import dataclass
from pathlib import Path
import math
import random
from itertools import combinations

ROOT=Path(__file__).resolve().parent
WIDTH,HEIGHT=800,600
HBORDER,VBORDER=120,60
CENTER=(WIDTH/2,HEIGHT/2)
MAXNUCS,MAXSTARS=8,18
FREE_MAN=20000
COLORS=[(255,0,0),(0,255,0),(0,0,255),(255,0,255),(0,255,255),(255,255,0),(255,255,255)]
TICK_SECONDS=.03
# Animation phases use the original waits, with 60 Hz display frames
# mapped onto the fixed simulation clock.
ZOOM_TICKS=30
DEATH_HOLD_TICKS=17
DEATH_EXPLOSION_TICKS=30
DEATH_REST_TICKS=34
DEATH_TICKS=DEATH_HOLD_TICKS+DEATH_EXPLOSION_TICKS+DEATH_REST_TICKS
GAMEOVER_GROW_SECONDS=58*.02
GAMEOVER_HOLD_SECONDS=.5
GAMEOVER_SHRINK_SECONDS=41*.02
GAMEOVER_BLANK_SECONDS=1.5
GAMEOVER_TICKS=math.ceil((GAMEOVER_GROW_SECONDS+GAMEOVER_HOLD_SECONDS+GAMEOVER_SHRINK_SECONDS+GAMEOVER_BLANK_SECONDS)/TICK_SECONDS)
LEVEL_CLEAR_TICKS=61
PLAY_STATES=("playing","levelclear")
EPS=1e-7

def clamp(v,lo,hi):return min(hi,max(lo,v))
def sign(v):return (v>0)-(v<0)
def sub(a,b):return (a[0]-b[0],a[1]-b[1])
def cross(a,b):return a[0]*b[1]-a[1]*b[0]
def dot(a,b):return a[0]*b[0]+a[1]*b[1]

def segment_intersection(a,b,c,d):
    """Finite segment intersection including horizontal and vertical lines."""
    r=sub(b,a);s=sub(d,c);q=sub(c,a);den=cross(r,s)
    if abs(den)<EPS:
        if abs(cross(q,r))>EPS or dot(r,r)<EPS:return None
        ts=sorted((dot(q,r)/dot(r,r),dot(sub(d,a),r)/dot(r,r)))
        t=max(0,ts[0])
        if t>min(1,ts[1])+EPS:return None
        # A reversing/overlaid trail is not a real loop; area test rejects it.
    else:
        t=cross(q,s)/den;u=cross(q,r)/den
        if not (-EPS<=t<=1+EPS and -EPS<=u<=1+EPS):return None
    t=clamp(t,0,1)
    return ((a[0]+t*r[0],a[1]+t*r[1]),t)

def point_in_poly(p,polygon):
    if len(polygon)<3:return False
    x,y=p;inside=False
    for a,b in zip(polygon,polygon[1:]+polygon[:1]):
        if (a[1]>y)!=(b[1]>y):
            if x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:inside=not inside
    return inside

def polygon_area(p):
    return abs(sum(cross(a,b) for a,b in zip(p,p[1:]+p[:1])))*.5

def point_segment_distance(p,a,b):
    r=sub(b,a);ls=dot(r,r)
    if ls<EPS:return math.dist(p,a)
    t=clamp(dot(sub(p,a),r)/ls,0,1)
    return math.hypot(p[0]-a[0]-t*r[0],p[1]-a[1]-t*r[1])

def overlap(a,b):
    x,y,w,h=a;u,v,p,q=b
    return x<u+p and y<v+q and x+w>u and y+h>v

@dataclass
class Segment:
    a:tuple
    b:tuple
    life:int

class Trail:
    """Decaying trail, with a separate five-step collapsing lasso."""
    def __init__(self,duration=25):
        self.duration=duration;self.segments=[];self.loop=None;self.loop_left=0
    @property
    def looping(self):return self.loop_left>0
    def clear(self):
        self.segments.clear();self.loop=None;self.loop_left=0
    def age(self):
        for s in self.segments:s.life-=1
        self.segments=[s for s in self.segments if s.life>=0]
        ended=False
        if self.loop_left>0:
            self.loop_left-=1
            if self.loop_left==0:self.loop=None;ended=True
        return ended
    def add(self,a,b):
        if self.segments:
            a=self.segments[-1].b
        if abs(a[0]-b[0])<=1 and abs(a[1]-b[1])<=1:return None
        new=Segment(a,b,self.duration);self.segments.append(new)
        if self.looping or len(self.segments)<3:return None
        candidates=[]
        # Skip the directly connected segment and any broken trail.
        for j in range(len(self.segments)-2):
            old=self.segments[j]
            if any(math.dist(self.segments[k].b,self.segments[k+1].a)>1e-4
                   for k in range(j,len(self.segments)-1)):continue
            hit=segment_intersection(a,b,old.a,old.b)
            if not hit or hit[1]<=EPS:continue
            q,t=hit
            poly=[q]+[s.b for s in self.segments[j:-1]]
            if polygon_area(poly)>3:candidates.append((t,poly))
        if not candidates:return None
        _,poly=min(candidates,key=lambda h:h[0])
        self.loop=poly;self.loop_left=6;self.segments.clear()
        return poly
    def cut_by(self,prev,pos):
        for j in range(len(self.segments)-1,-1,-1):
            s=self.segments[j]
            if point_segment_distance(pos,s.a,s.b)<=2 or segment_intersection(prev,pos,s.a,s.b):
                self.segments=self.segments[j+1:];return True
        return False
    def loop_points(self):
        if not self.loop:return []
        center=(sum(p[0] for p in self.loop)/len(self.loop),sum(p[1] for p in self.loop)/len(self.loop))
        f=self.loop_left/6
        return [(center[0]+(p[0]-center[0])*f,center[1]+(p[1]-center[1])*f) for p in self.loop]

@dataclass(eq=False)
class Entity:
    kind:str
    x:float
    y:float
    vx:float=0
    vy:float=0
    color:int=0
    phase:int=0
    phase_dir:int=1
    timer:int=0
    dying:bool=False
    id:int=-1
    parent:object=None
    range:int=0
    hv:int=0
    free:bool=False
    prev_parent:tuple=(0,0)
    with_nucleus:bool=False
    electrons_killed:int=0
    prev:tuple=(0,0)
    @property
    def pos(self):
        if self.kind=="electron" and not self.free and self.parent is not None:
            return (self.parent.x+self.x,self.parent.y+self.y)
        return (self.x,self.y)

@dataclass
class Point:
    x:float;y:float;value:int;life:int
@dataclass
class Fragment:
    x:float;y:float;vx:float;vy:float;color:tuple;life:int=50

@dataclass(frozen=True)
class Difficulty:
    trail:int;photon_speed:float;photon_wait:int;nuclei:int;nuc_speed:float
    bond_cycle:int;bond_warn:int;bond_dead:int;tanks:int;tank_speed:float
    mine_wait:int;mine_duration:int;stars:int;star_wait:int;star_speed:float
    pulsars:int;pulsar_speed:float

def difficulty(level):
    # Integer division here matches BlitzMax integer operands.
    trail=max(12,25-level//6)
    phspeed=min(12,2+level//5);phwait=max(50,200-level*6)
    nuc=min(MAXNUCS,3+level//8+(level//5)%2);ns=min(8,3+level//20)
    cycle=max(200,1000-level*20)
    warn,dead=(cycle//2,cycle-cycle//4) if cycle>200 else (40,100)
    tanks=0;ts=3;mw=70
    if level>12:
        tanks=1-level%2
        if level>39 and level%3==0:
            tanks+=1
            if level>79:ts=4.5;mw=50
    md=min(200,100+level//2)
    stars=0
    if level>5:
        stars=((level-6)//3)%2+int(level%5<2)+int(level>30 and level%3==1)
        stars=min(3,stars)
    sw=max(100,380-level*2);ss=min(10,6+level//22)
    pulsars=0
    if level>7:
        pulsars=int(level%3==0)+int(level%4==0)
        if level>24:pulsars+=int(level%5==0)+int(level>49 and level%2==0)
        pulsars=min(4,pulsars)
    return Difficulty(trail,phspeed,phwait,nuc,ns,cycle,warn,dead,tanks,ts,mw,md,stars,sw,ss,pulsars,min(5,2.5+level//22))

class Game:
    def __init__(self,level=1,seed=None,lives=3):
        self.rng=random.Random(seed)
        self.events=[];self.score=0;self.lives=lives;self.next_free=FREE_MAN
        self.level=max(1,int(level));self.bonus=max(0,self.level*3040-3080) if self.level>1 else 0
        self.counter=0;self.state="zoom";self.state_ticks=0
        self.start_level(self.level)
    def sound(self,name):self.events.append(name)
    def signed(self,lo,hi):return self.rng.uniform(lo,hi)*self.rng.choice((-1,1))
    def spawn_pos(self):
        return (CENTER[0]+self.signed(50,(WIDTH-2*HBORDER)/2-5),
                CENTER[1]+self.signed(50,(HEIGHT-2*VBORDER)/2-5))
    def make_entity(self,kind,pos=None):
        d=self.diff
        speed={"nucleus":d.nuc_speed,"tank":d.tank_speed,"star":d.star_speed,"pulsar":d.pulsar_speed}[kind]
        x,y=pos if pos is not None else self.spawn_pos()
        e=Entity(kind,x,y,self.signed(.3 if kind in ("nucleus","tank") else .5,speed),
                 self.signed(.3 if kind in ("nucleus","tank") else .5,speed),
                 color=self.rng.randrange(6),phase=self.rng.randrange(32),prev=(x,y))
        if kind=="tank":e.timer=self.rng.randint(5,max(5,d.mine_wait-1))
        if kind=="star":e.phase%=8
        if kind=="pulsar":e.phase_dir=1
        return e
    @property
    def nuclei(self):return [e for e in self.entities if e.kind=="nucleus"]
    @property
    def alive_nuclei(self):return [e for e in self.nuclei if not e.dying]
    @property
    def electrons(self):return [e for e in self.entities if e.kind=="electron"]
    @property
    def bond_state(self):
        if self.bond_clock>=self.diff.bond_dead:return "red"
        if self.bond_clock>self.diff.bond_warn:return "warning"
        return "blue"
    def start_level(self,level):
        self.level=level;self.diff=difficulty(level);self.entities=[];self.bonds=[];self.points=[];self.fragments=[]
        self.counter=0;self.star_chain=0;self.bond_clock=0;self.star_timer=self.diff.star_wait
        self.photon_wait=self.diff.photon_wait;self.photon_timer=self.photon_wait+10
        self.pending=[];self.pending_kills=0;self.clear_ticks=0
        self.trail=Trail(self.diff.trail);self.player=CENTER;self.old_player=CENTER
        self.pw=4;self.grow_timer=0;self.nucleus_captured=False
        for i in range(self.diff.nuclei):
            e=self.make_entity("nucleus");e.id=MAXNUCS-1-i;self.entities.append(e);self.make_electrons(e)
        self.spawn_hazards()
        if level>9 and self.diff.nuclei>1:
            # Original pre-bond calculation uses the original slot IDs.
            lookup={e.id:e for e in self.nuclei}
            for _ in range(level//8+1+level%4):
                i=self.rng.randrange(self.diff.nuclei-1)
                if i in lookup and i+1 in lookup:self.add_bond(lookup[i],lookup[i+1])
        self.state="zoom";self.state_ticks=ZOOM_TICKS;self.sound("zoom")
    def spawn_hazards(self):
        for kind,count in (("tank",self.diff.tanks),("star",self.diff.stars),("pulsar",self.diff.pulsars)):
            self.entities.extend(self.make_entity(kind) for _ in range(count))
    def make_electrons(self,parent):
        for k in range(1,self.rng.randint(1,5)+1):
            hv=self.rng.randrange(2)
            e=Entity("electron",0,0,self.signed(.2,.2) if not hv else self.signed(1,1),
                     self.signed(1,1) if not hv else self.signed(.2,.2),color=parent.color,
                     parent=parent,range=15+k*20,hv=hv,prev_parent=parent.pos)
            self.entities.append(e)
            for _ in range(8):
                for electron in self.electrons:self.advance_orbit(electron)
    @staticmethod
    def advance_orbit(e):
        if e.free or e.dying:return
        if e.hv==0:
            e.x+=e.vx;e.y=-e.vy*(.5*e.x*e.x-e.range)
            if abs(e.y)>e.range:e.vx=-e.vx
            if abs(e.y)<2:e.vx=-e.vx;e.vy=-e.vy
        else:
            e.y+=e.vy;e.x=-e.vx*(.5*e.y*e.y-e.range)
            if abs(e.x)>e.range:e.vy=-e.vy
            if abs(e.x)<2:e.vy=-e.vy;e.vx=-e.vx
        e.prev_parent=e.parent.pos
    def add_bond(self,a,b):
        if a is b or any({a,b}==set(pair) for pair in self.bonds):return
        self.bonds.append((a,b))
    def move_bouncing(self,e,sound=False):
        e.prev=e.pos;e.x+=e.vx;e.y+=e.vy
        if e.x<HBORDER or e.x>=WIDTH-HBORDER:
            e.vx=-e.vx;e.x+=e.vx
            if sound:self.sound("bounce")
        if e.y<VBORDER or e.y>=HEIGHT-VBORDER:
            e.vy=-e.vy;e.y+=e.vy
            if sound:self.sound("bounce")
    def spawn_photon(self):
        dx,dy=sub(self.player,CENTER)
        if abs(dx)+abs(dy)<EPS:dx,dy=self.rng.choice(((1,0),(-1,0),(0,1),(0,-1)))
        scale=min(WIDTH/2/abs(dx) if dx else float("inf"),HEIGHT/2/abs(dy) if dy else float("inf"))
        x,y=CENTER[0]-dx*scale,CENTER[1]-dy*scale
        mag=math.hypot(dx,dy)
        self.entities.append(Entity("photon",x,y,dx/mag*self.diff.photon_speed,dy/mag*self.diff.photon_speed,prev=(x,y)))
        self.sound("photon")
    def update_enemies(self):
        self.photon_timer-=1
        if self.photon_timer<0:
            self.photon_timer=self.photon_wait+10;self.photon_wait=max(0,self.photon_wait-1)
            if self.alive_nuclei and self.level>1:self.spawn_photon()
        for e in self.nuclei:
            if not e.dying:self.move_bouncing(e,True)
        if self.level>9:
            for a,b in combinations(self.alive_nuclei,2):
                if abs(a.x-b.x)<10 and abs(a.y-b.y)<10:self.add_bond(a,b)
        self.bonds=[(a,b) for a,b in self.bonds if a in self.entities and b in self.entities]
        self.bond_clock+=1
        if self.bond_clock>self.diff.bond_cycle:self.bond_clock=0
        self.star_timer-=1
        if self.star_timer<0:self.star_timer=self.diff.star_wait
        if any(e.kind=="star" for e in self.entities) and self.star_timer in (54,38,22):
            self.sound({54:"splitter1",38:"splitter2",22:"splitter3"}[self.star_timer])
        for e in list(self.entities):
            if e.kind=="nucleus" or e.dying:continue
            if e.kind=="electron":
                if e.parent in self.entities and not e.free:self.advance_orbit(e)
                elif not e.free:
                    e.x+=e.prev_parent[0];e.y+=e.prev_parent[1];e.free=True
                    e.vx=self.signed(3,6);e.vy=self.signed(3,6)
                else:
                    e.x+=e.vx;e.y+=e.vy
                    if not (0<=e.x<=WIDTH and 0<=e.y<=HEIGHT):self.entities.remove(e)
            elif e.kind=="photon":
                e.phase=(e.phase+1)%4;e.x+=e.vx;e.y+=e.vy
                if not (0<=e.x<=WIDTH and 0<=e.y<=HEIGHT):self.entities.remove(e)
            elif e.kind=="tank":
                e.phase=(e.phase+1)%32
                if self.rng.random()<.02:
                    e.vx,e.vy=e.vy,e.vx
                    if self.rng.random()<.5:e.vx=-e.vx
                    else:e.vy=-e.vy
                self.move_bouncing(e);e.timer-=1
                if e.timer<0:
                    e.timer=self.diff.mine_wait
                    if self.alive_nuclei:
                        self.entities.append(Entity("mine",e.x,e.y,timer=self.diff.mine_duration))
                        self.sound("mine")
            elif e.kind=="mine":
                e.timer-=1
                if e.timer<10:self.entities.remove(e)
            elif e.kind=="star":
                e.phase=(e.phase+1)%8;self.move_bouncing(e)
                if self.star_timer==0 and self.alive_nuclei:
                    count=sum(p.kind=="star" for p in self.entities)
                    for _ in range(min(2,MAXSTARS-count)):
                        self.entities.append(self.make_entity("star",e.pos))
                    if count<MAXSTARS:self.sound("splitter4")
            elif e.kind=="pulsar":
                e.phase+=e.phase_dir
                if e.phase>=48:e.phase=48;e.phase_dir=-1
                if e.phase<=0:e.phase=0;e.phase_dir=1
                if e.phase==20 and e.phase_dir==1:self.sound("pulsar")
                self.move_bouncing(e)
                if self.rng.random()<.5:
                    if abs(e.x-self.player[0])>10:e.vx=-sign(e.x-self.player[0])*self.rng.uniform(.5,self.diff.pulsar_speed)
                    if abs(e.y-self.player[1])>10:e.vy=-sign(e.y-self.player[1])*self.rng.uniform(.5,self.diff.pulsar_speed)
    def award(self,value,pos=None,electron=False):
        self.score+=value
        if pos is not None:self.points.append(Point(*pos,value,12 if electron else 25))
        while self.score>=self.next_free:
            self.next_free+=FREE_MAN;self.lives+=1;self.sound("bonus")
    def capture(self,poly):
        eligible=[e for e in self.entities if not e.dying and not(e.kind=="mine" and e.timer<=15) and point_in_poly(e.pos,poly)]
        if not eligible:self.sound("loop");return
        for e in eligible:e.dying=True
        for e in eligible:
            if e.kind=="nucleus":self.nucleus_captured=True
            elif e.kind=="electron" and not e.free and e.parent in eligible:
                e.parent.electrons_killed+=1;e.with_nucleus=True
        self.pending=eligible
        self.pending_kills=sum(e.kind!="electron" for e in eligible)
        self.star_chain=min(4,self.star_chain+sum(e.kind=="star" for e in eligible))
    def finalize_capture(self):
        mult=2 if self.pending_kills>1 else 1
        # All capture targets are scored at the original lasso collapse boundary.
        for e in self.pending:
            if e not in self.entities:continue
            pos=e.pos
            if e.kind=="nucleus":
                self.award((300+20*e.electrons_killed)*mult,pos);self.sound("killnuc2" if mult>1 else "killnuc")
            elif e.kind=="electron":
                if not e.with_nucleus:self.award(200 if e.free else 20,pos,True)
            else:
                base={"photon":200,"tank":100,"mine":300,"star":max(1,self.star_chain)*100,"pulsar":300}[e.kind]
                self.award(base*mult,pos);self.sound("killph" if e.kind=="photon" else "killstar")
        # Detach uncaptured electrons at the parent's final position.
        captured=set(self.pending)
        for e in self.electrons:
            if e not in captured and e.parent in captured and not e.free:
                e.prev_parent=e.parent.pos
        self.entities=[e for e in self.entities if e not in captured]
        self.bonds=[(a,b) for a,b in self.bonds if a not in captured and b not in captured]
        self.pending=[];self.pending_kills=0
    def player_rect(self):
        p=int(self.pw*.7);x,y=self.player
        return x-p,y-p,p*2+1,p*2+1
    def collides(self):
        rect=self.player_rect()
        if self.bond_state=="red":
            for a,b in self.bonds:
                if a.dying or b.dying:continue
                if point_segment_distance(self.player,a.pos,b.pos)<=max(2,self.pw*.7) or segment_intersection(self.old_player,self.player,a.pos,b.pos):
                    return True
        for e in self.entities:
            if e.dying or e.kind=="electron":continue
            x,y=e.pos
            size={"nucleus":11,"photon":15,"tank":18,"star":18}.get(e.kind)
            if size and overlap(rect,(x-size/2,y-size/2,size,size)):return True
            if e.kind=="mine" and e.timer>15:
                d=max(1,e.timer//10)
                if overlap(rect,(x-d/2,y-d/2,d,d)):return True
            if e.kind=="pulsar":
                boxes=[(0,0,2,2)]
                frame=e.phase//4
                if frame>4:boxes.append((0,-8,1,8))
                if frame>5:boxes.extend(((0,-20,10,10),(-10,-20,10,10)))
                if frame>6:boxes.extend(((-25,-20,15,1),(10,-20,15,1)))
                if frame>7:boxes.extend(((-35,-20,10,10),(25,-20,10,10)))
                if frame>8:boxes.extend(((-35,-10,1,22),(35,-10,1,22)))
                if frame>9:boxes.extend(((-32,12,14,10),(18,12,14,10)))
                if frame>10:boxes.append((-15,25,31,1))
                if any(overlap(rect,(x+bx,y+by,w,h)) for bx,by,w,h in boxes):return True
        return False
    def death(self):
        if self.state not in PLAY_STATES:return
        self.sound("death");self.state="death";self.state_ticks=DEATH_TICKS
        self.fragments=[]
        for _ in range(4):
            color=self.rng.choice(COLORS[:6]);offset=self.rng.uniform(0,2*math.pi)
            for i in range(16):
                ang=offset+2*math.pi*i/16;speed=self.rng.uniform(.6,4)
                self.fragments.append(Fragment(*self.player,math.cos(ang)*speed,math.sin(ang)*speed,color))
    def respawn(self):
        if self.pending:self.finalize_capture()
        self.lives-=1;self.trail.clear();self.points.clear();self.fragments.clear()
        if self.lives<=0:self.state="gameover";self.state_ticks=GAMEOVER_TICKS;return
        self.entities=[e for e in self.entities if e.kind in ("nucleus","electron")]
        self.bonds=[(a,b) for a,b in self.bonds if a in self.entities and b in self.entities]
        for n in self.nuclei:
            n.x,n.y=self.spawn_pos();n.prev=n.pos;n.vx=self.signed(.3,self.diff.nuc_speed);n.vy=self.signed(.3,self.diff.nuc_speed)
        self.spawn_hazards();self.bond_clock=0;self.star_chain=0;self.star_timer=self.diff.star_wait
        self.photon_wait=self.diff.photon_wait;self.photon_timer=self.photon_wait+10
        self.player=self.old_player=CENTER;self.pw=4;self.grow_timer=0;self.nucleus_captured=False
        self.state="zoom";self.state_ticks=ZOOM_TICKS;self.sound("zoom")
    def step(self,target=None,keyboard=(0,0)):
        self.counter=(self.counter+1)%12000
        if self.state=="zoom":
            self.state_ticks-=1
            if self.state_ticks<=0:
                self.state="levelclear" if self.clear_ticks else "playing"
                self.state_ticks=self.clear_ticks
            return
        if self.state=="death":
            self.state_ticks-=1
            age=DEATH_TICKS-self.state_ticks
            if DEATH_HOLD_TICKS<=age<DEATH_HOLD_TICKS+DEATH_EXPLOSION_TICKS:
                # Original bursts update once per display frame.
                steps=2 if age%5!=0 else 1
                for f in self.fragments:
                    f.x+=steps*f.vx;f.y+=steps*f.vy;f.life-=steps
                self.fragments=[f for f in self.fragments if f.life>0 and 0<=f.x<=WIDTH and 0<=f.y<=HEIGHT]
            if age>=DEATH_HOLD_TICKS+DEATH_EXPLOSION_TICKS:self.fragments.clear()
            if self.state_ticks<=0:self.respawn()
            return
        if self.state=="gameover":
            self.state_ticks=max(0,self.state_ticks-1);return
        self.update_enemies()
        if self.trail.age() and self.pending:self.finalize_capture()
        cut=False
        for n in self.alive_nuclei:
            if self.trail.cut_by(n.prev,n.pos):cut=True
        if cut:self.sound("killtail")
        self.old_player=self.player
        if target is not None:
            dx=int((target[0]-self.player[0])*.35);dy=int((target[1]-self.player[1])*.35)
        else:dx,dy=0,0
        if keyboard!=(0,0):
            dx+=keyboard[0]*9;dy+=keyboard[1]*9
        self.player=(clamp(self.player[0]+dx,HBORDER/2,WIDTH-HBORDER/2),
                     clamp(self.player[1]+dy,VBORDER/2,HEIGHT-VBORDER/2))
        # A red bond crossing is fatal even if the new segment would close a loop.
        if self.bond_state=="red" and any(segment_intersection(self.old_player,self.player,a.pos,b.pos) for a,b in self.bonds if not a.dying and not b.dying):
            self.death();return
        poly=self.trail.add(self.old_player,self.player)
        if poly:self.capture(poly)
        if self.collides():self.death();return
        self.grow_timer+=1
        if self.grow_timer>60:
            self.grow_timer=0
            self.pw=4 if self.nucleus_captured else min(80,self.pw+1)
            self.nucleus_captured=False
        for p in self.points:p.life-=1
        self.points=[p for p in self.points if p.life>=0]
        if self.state=="levelclear":
            # The original keeps the player, hazards, trail and score live
            # during the level-end countdown. A death pauses that countdown
            # until the respawn zoom completes, without re-awarding the bonus.
            self.clear_ticks-=1;self.state_ticks=self.clear_ticks
            if self.clear_ticks<=0:
                # A completed last-second lasso still earns its points.
                if self.pending:self.finalize_capture()
                self.bonus=0;self.start_level(self.level+1)
        elif not self.nuclei and not self.electrons and not self.trail.looping:
            if self.bonus>0:self.award(self.bonus);self.sound("bonus")
            self.clear_ticks=LEVEL_CLEAR_TICKS
            self.state="levelclear";self.state_ticks=self.clear_ticks
