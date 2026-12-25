"""Optional Windows-native playback for the game's existing PCM sound files.

Uses the Windows multimedia API, not pygame.mixer or an additional audio DLL.
The API mirrors only the Sound/Channel operations the game actually uses.
"""
from array import array
from dataclasses import dataclass
from pathlib import Path
import atexit
import ctypes as ct
import sys
import wave

WAVE_MAPPER = 0xFFFFFFFF
WAVE_FORMAT_QUERY = 0x0001
WHDR_DONE = 0x0001
WHDR_BEGINLOOP = 0x0004
WHDR_ENDLOOP = 0x0008
RATE = 44100
CHANNELS = 2
BITS = 16

class AudioError(RuntimeError):
    pass

class WAVEFORMATEX(ct.Structure):
    _pack_ = 1
    _fields_ = [
        ("wFormatTag", ct.c_uint16), ("nChannels", ct.c_uint16),
        ("nSamplesPerSec", ct.c_uint32), ("nAvgBytesPerSec", ct.c_uint32),
        ("nBlockAlign", ct.c_uint16), ("wBitsPerSample", ct.c_uint16),
        ("cbSize", ct.c_uint16),
    ]

class WAVEHDR(ct.Structure):
    _fields_ = [
        ("lpData", ct.c_void_p), ("dwBufferLength", ct.c_uint32),
        ("dwBytesRecorded", ct.c_uint32), ("dwUser", ct.c_size_t),
        ("dwFlags", ct.c_uint32), ("dwLoops", ct.c_uint32),
        ("lpNext", ct.c_void_p), ("reserved", ct.c_size_t),
    ]

def pcm_format():
    return WAVEFORMATEX(1, CHANNELS, RATE, RATE*CHANNELS*(BITS//8), CHANNELS*(BITS//8), BITS, 0)

def load_pcm(path):
    """Convert the original 8-bit or 16-bit mono PCM to standard stereo PCM.

    The original files have unusual sample rates. Linear interpolation keeps
    their duration and pitch approximately the same at the device's common
    44.1 kHz format. The original WAV files on disk are never changed.
    """
    try:
        with wave.open(str(path), "rb") as f:
            if f.getcomptype() != "NONE" or f.getnchannels()!=1 or f.getsampwidth() not in (1,2):
                raise AudioError(f"Unsupported native WAV format: {Path(path).name}")
            rate=f.getframerate();width=f.getsampwidth()
            raw=f.readframes(f.getnframes())
    except (wave.Error, EOFError) as exc:
        raise AudioError(f"Cannot read {Path(path).name}: {exc}") from exc
    if not raw or rate <= 0:
        raise AudioError("Empty/invalid audio")
    if width==1:
        samples=[(v-128)*256 for v in raw]
    else:
        samples=array("h");samples.frombytes(raw)
        if sys.byteorder!="little":samples.byteswap()
    frames=max(1,round(len(samples)*RATE/rate))
    out=array("h")
    for i in range(frames):
        src=i*rate
        pos,frac=divmod(src,RATE)
        pos=min(pos,len(samples)-1)
        a=samples[pos]
        b=samples[min(pos+1,len(samples)-1)]
        sample=a+((b-a)*frac)//RATE
        out.extend((sample,sample))
    if sys.byteorder != "little":
        out.byteswap()
    return out.tobytes()

class WinMM:
    """Small ctypes wrapper for the documented system-only WinMM device calls."""
    def __init__(self):
        if sys.platform != "win32":
            raise AudioError("Windows native audio is available only on Windows")
        # Search System32 only; never load a DLL from the game directory.
        self.dll=ct.WinDLL("winmm.dll", winmode=0x00000800)
        self.dll.waveOutOpen.argtypes=[ct.POINTER(ct.c_void_p),ct.c_uint32,
            ct.POINTER(WAVEFORMATEX),ct.c_size_t,ct.c_size_t,ct.c_uint32]
        self.dll.waveOutOpen.restype=ct.c_uint32
        for name in ("waveOutPrepareHeader","waveOutWrite","waveOutUnprepareHeader"):
            fn=getattr(self.dll,name)
            fn.argtypes=[ct.c_void_p,ct.POINTER(WAVEHDR),ct.c_uint32]
            fn.restype=ct.c_uint32
        for name in ("waveOutReset","waveOutClose"):
            fn=getattr(self.dll,name)
            fn.argtypes=[ct.c_void_p]
            fn.restype=ct.c_uint32
        self.format=pcm_format()
        self.check("format query",self.dll.waveOutOpen(None,WAVE_MAPPER,ct.byref(self.format),0,0,WAVE_FORMAT_QUERY))

    @staticmethod
    def check(operation,result):
        if result:
            raise AudioError(f"Windows audio {operation} failed (code {result})")

    def open(self):
        handle=ct.c_void_p()
        self.check("open",self.dll.waveOutOpen(ct.byref(handle),WAVE_MAPPER,ct.byref(self.format),0,0,0))
        return handle

    def header_call(self,name,handle,header):
        self.check(name,getattr(self.dll,name)(handle,ct.byref(header),ct.sizeof(header)))

    def prepare(self,handle,header): self.header_call("waveOutPrepareHeader",handle,header)
    def write(self,handle,header): self.header_call("waveOutWrite",handle,header)
    def unprepare(self,handle,header): self.header_call("waveOutUnprepareHeader",handle,header)
    def reset(self,handle): self.check("reset",self.dll.waveOutReset(handle))
    def close(self,handle): self.check("close",self.dll.waveOutClose(handle))

class Voice:
    """One asynchronous Windows stream. Keep native header and data alive until returned."""
    def __init__(self,driver):
        self.driver=driver
        self.handle=None
        self.header=None
        self.buffer=None
        self.prepared=False

    def _release_header(self):
        if self.header is not None and self.prepared:
            self.driver.unprepare(self.handle,self.header)
        self.prepared=False
        self.header=None
        self.buffer=None

    def busy(self):
        if self.header is not None and self.header.dwFlags & WHDR_DONE:
            self._release_header()
        return self.header is not None

    def stop(self):
        if self.header is not None:
            if self.prepared and not self.header.dwFlags & WHDR_DONE:
                self.driver.reset(self.handle)
            self._release_header()

    def play(self,sound,loops=0):
        self.stop()
        if self.handle is None:
            self.handle=self.driver.open()
        self.buffer=ct.create_string_buffer(sound.pcm,len(sound.pcm))
        self.header=WAVEHDR()
        self.header.lpData=ct.addressof(self.buffer)
        self.header.dwBufferLength=len(sound.pcm)
        try:
            self.driver.prepare(self.handle,self.header)
            self.prepared=True
            if loops:
                self.header.dwFlags |= WHDR_BEGINLOOP | WHDR_ENDLOOP
                self.header.dwLoops=0xFFFFFFFF if loops<0 else loops+1
            self.driver.write(self.handle,self.header)
        except AudioError:
            # A failed submission still requires releasing a prepared header.
            # Never lose its reference if the driver cannot release it.
            self.stop()
            raise

    def close(self):
        self.stop()
        if self.handle is not None:
            self.driver.close(self.handle)
            self.handle=None

@dataclass(frozen=True)
class NativeSound:
    mixer: object
    pcm: bytes
    def play(self):
        return self.mixer.play_effect(self)

class NativeChannel:
    def __init__(self,mixer,voice):
        self.mixer=mixer
        self.voice=voice
    def play(self,sound,loops=0):
        self.mixer._safe(self.voice.play,sound,loops)
    def stop(self):
        self.mixer._safe(self.voice.stop)

class WindowsMixer:
    def __init__(self,driver=None):
        self.driver=driver if driver is not None else WinMM()
        self.voices=[]
        self.reserved=0
        self.failed=False
        self.closed=False
        self.set_num_channels(16)
        if driver is None:
            atexit.register(self.close)

    def _notice(self,exc):
        if not self.failed:
            print(f"Windows native audio unavailable or interrupted: {exc}")
        self.failed=True

    def _safe(self,fn,*args):
        if self.failed or self.closed:
            return None
        try:
            return fn(*args)
        except (AudioError,OSError) as exc:
            self._notice(exc)
            # Do not leave any infinite background loop running if a voice fails.
            for voice in self.voices:
                try:
                    voice.stop()
                except (AudioError,OSError):
                    pass
            return None

    def Sound(self,path):
        return NativeSound(self,load_pcm(path))

    def set_num_channels(self,count):
        # The game sets this to 16 once during initialization.
        if len(self.voices)>count:
            for voice in self.voices[count:]:
                voice.close()
            self.voices=self.voices[:count]
        self.voices.extend(Voice(self.driver) for _ in range(count-len(self.voices)))
        self.reserved=min(self.reserved,count)

    def set_reserved(self,count):
        self.reserved=min(max(0,count),len(self.voices))

    def Channel(self,index):
        return NativeChannel(self,self.voices[index])

    def play_effect(self,sound):
        if self.failed or self.closed:
            return None
        def play():
            for index in range(self.reserved,len(self.voices)):
                voice=self.voices[index]
                if not voice.busy():
                    voice.play(sound)
                    return NativeChannel(self,voice)
            return None
        return self._safe(play)

    def close(self):
        if self.closed:
            return
        for voice in self.voices:
            try:
                voice.close()
            except (AudioError,OSError) as exc:
                self._notice(exc)
        self.closed=True
