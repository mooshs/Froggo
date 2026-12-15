"""Optional local UI and scientist feedback via Windows WAV playback."""
from pathlib import Path
import random
import time
import wave
import struct
import tempfile
import hashlib
from scientist_sounds import CLIPS, POOLS
try:
    import winsound
except ImportError:
    winsound = None

EVENTS = frozenset(('click','menu','tab','select'))

class UISounds:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.last = float('-inf')
        self.last_voice = float('-inf')
        self.voice_until = float('-inf')
        self.previous_clip = None
        self.volume=100; self.frequency=100; self.custom_directory=None; self._cache=None
    def _asset(self,relative):
        if self.custom_directory is not None:
            custom=self.custom_directory/relative
            if custom.is_file(): return custom
        return self.directory/relative
    def _scaled(self,path):
        if self.volume==100: return path
        if self._cache is None: self._cache=tempfile.TemporaryDirectory(prefix='froggo-audio-')
        stat=path.stat(); key=hashlib.sha256(f'{path}:{stat.st_mtime_ns}:{self.volume}'.encode()).hexdigest()
        target=Path(self._cache.name)/(key+'.wav')
        if not target.exists():
            with wave.open(str(path),'rb') as src:
                params=src.getparams(); raw=src.readframes(src.getnframes())
            scale=self.volume/100
            if params.sampwidth==1: raw=bytes(round(128+(x-128)*scale) for x in raw)
            elif params.sampwidth==2: raw=b''.join(struct.pack('<h',round(x[0]*scale)) for x in struct.iter_unpack('<h',raw))
            else: raise ValueError('Unsupported WAV sample width')
            with wave.open(str(target),'wb') as dst: dst.setparams(params); dst.writeframes(raw)
        return target
    def _play_file(self, path):
        if winsound is None or not path.is_file():
            return False
        try:
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
            return True
        except (OSError, RuntimeError):
            return False
    def play(self, event):
        now = time.monotonic()
        if event not in EVENTS or now < self.voice_until or now - self.last < 0.10:
            return False
        if not self._play_file(self._asset(Path(event + '.wav'))):
            return False
        self.last = now
        return True
    def play_scientist(self, event=None, *, clip=None, manual=False, extreme=False):
        now = time.monotonic()
        if self.volume==0: return False
        if not manual and event!='close_tab' and (self.frequency==0 or (self.frequency<100 and random.randrange(100)>=self.frequency)): return False
        # A tab-close scream takes priority, even over an active voice line.
        if not manual and event != 'close_tab' and (now < self.voice_until or now - self.last_voice < (0.35 if extreme else 2.0)):
            return False
        if clip is not None:
            if not manual or clip not in CLIPS:
                return False
        else:
            pool = CLIPS if manual and event is None else POOLS.get(event, ())
            if not pool:
                return False
            candidates = [name for name in pool if name != self.previous_clip] or pool
            clip = random.choice(candidates)
        path = self._asset(Path('scientist') / (clip + '.wav'))
        try:
            with wave.open(str(path), 'rb') as audio:
                duration = audio.getnframes() / audio.getframerate()
        except (OSError, EOFError, wave.Error, ZeroDivisionError):
            return False
        try: path=self._scaled(path)
        except (OSError,ValueError,wave.Error,EOFError): return False
        if not self._play_file(path):
            return False
        self.previous_clip = clip
        self.last_voice = now
        self.voice_until = now + duration + 0.15
        return True
    def stop(self):
        self.voice_until = float('-inf')
        if winsound is not None:
            try: winsound.PlaySound(None, 0)
            except (OSError, RuntimeError): pass
