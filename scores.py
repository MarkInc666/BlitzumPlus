"""Original high score format: score, level and initials, one field per line."""
from pathlib import Path
import json

DEFAULT=[(45000-i*1350,"MAX",20-i) for i in range(10)]
def load(path):
    try:
        lines=Path(path).read_text(encoding="utf-8",errors="replace").splitlines()
        if len(lines)!=30:raise ValueError("invalid score length")
        scores=[(max(0,int(lines[i])),lines[i+2][:3].upper(),max(1,int(lines[i+1]))) for i in range(0,30,3)]
        return sorted(scores,key=lambda s:s[0],reverse=True)
    except (OSError,ValueError):return DEFAULT[:]
def save(path,table):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(".tmp")
    tmp.write_text("".join(f"{score}\n{level}\n{name[:3]}\n" for score,name,level in table[:10]),encoding="utf-8")
    tmp.replace(p)
def qualify(table,score):
    return next((i for i,row in enumerate(table) if score>row[0]),None)
def insert(table,index,score,name,level):
    result=table[:];result.insert(index,(score,name[:3].upper(),level));return result[:10]
GLOW_LEVELS=(0.0,0.25,0.5,0.75,1.0)

def load_settings(path):
    try:
        data=json.loads(Path(path).read_text())
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):return {}

def save_settings(path,**changes):
    p=Path(path);data=load_settings(p);data.update(changes)
    tmp=p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data),encoding="utf-8")
    tmp.replace(p)

def load_highest(path):
    try:return max(51,int(load_settings(path).get("highestlevel",51)))
    except (ValueError,TypeError,OverflowError):return 51

def save_highest(path,level):
    save_settings(path,highestlevel=int(level))

def load_glow(path):
    value=load_settings(path).get("glow",1.0)
    return float(value) if type(value) in (int,float) and value in GLOW_LEVELS else 1.0

def save_glow(path,level):
    if level not in GLOW_LEVELS:raise ValueError("invalid glow level")
    save_settings(path,glow=float(level))
