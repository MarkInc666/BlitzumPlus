"""Play the uploaded game's existing sound assets, unchanged."""
import sys
from pathlib import Path
class Audio:
    def __init__(self,pg,root):
        self.pg=pg;self.mixer=None;self.sounds={};self.bond_channel=None
        self.bond_active=False;self.last_bond_state=None;self.last_clock=None;self.native=None
        try:
            if pg.mixer.get_init():self.mixer=pg.mixer
        except (ImportError,AttributeError,NotImplementedError,OSError,pg.error) as exc:
            print(f"Pygame mixer unavailable: {exc}")
        if self.mixer is None and sys.platform=="win32":
            try:
                from windows_audio import WindowsMixer
                self.native=WindowsMixer();self.mixer=self.native
                print("Using Windows native audio")
            except (ImportError,OSError,RuntimeError) as exc:print(f"No Windows audio: {exc}")
        if self.mixer is not None:
            try:
                self.mixer.set_num_channels(16);self.mixer.set_reserved(1)
                self.bond_channel=self.mixer.Channel(0)
                for path in (Path(root)/"assets/Sound").glob("*.wav"):
                    try:self.sounds[path.stem.lower()]=self.mixer.Sound(str(path))
                    except (pg.error,OSError,RuntimeError) as exc:print(f"Sound unavailable: {path.name}: {exc}")
            except (pg.error,RuntimeError,OSError,AttributeError) as exc:
                self.sounds.clear();print(f"Audio unavailable: {exc}")
    def play(self,name):
        s=self.sounds.get(name)
        if s is not None:
            try:s.play()
            except (self.pg.error,OSError,RuntimeError):pass
    def update_bond(self,game=None):
        enabled=game is not None and game.state in ("playing","levelclear") and game.bonds and game.bond_state!="blue"
        if not enabled:
            if self.bond_active and self.bond_channel:self.bond_channel.stop()
            self.bond_active=False;self.last_bond_state=None;self.last_clock=None;return
        if self.bond_channel and "bond" in self.sounds:
            clk=game.bond_clock;state=game.bond_state
            restart=not self.bond_active or self.last_bond_state!=state or (state=="warning" and clk%10==0 and clk!=self.last_clock)
            if restart:
                try:self.bond_channel.play(self.sounds["bond"],loops=-1);self.bond_active=True
                except (self.pg.error,OSError,RuntimeError):pass
            self.last_bond_state=state;self.last_clock=clk
    def close(self):
        self.update_bond(None)
        if self.native:self.native.close()
