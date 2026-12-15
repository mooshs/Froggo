"""Generate silent test fixtures only when optional personal sound packs are absent."""
from pathlib import Path
from tempfile import TemporaryDirectory
import wave
from scientist_sounds import CLIPS
from ui_sounds import EVENTS

def sound_directory(test):
    root = Path(__file__).parent/'sounds'
    if (root/'click.wav').exists() or (root/'scientist'/'hello.wav').exists():
        return root
    temp = TemporaryDirectory()
    test.addCleanup(temp.cleanup)
    root = Path(temp.name)
    (root/'scientist').mkdir()
    for name in list(EVENTS) + ['scientist/'+clip for clip in CLIPS]:
        with wave.open(str(root/(name+'.wav')), 'wb') as f:
            f.setparams((1, 1, 8000, 0, 'NONE', 'not compressed'))
            f.writeframes(bytes([128])*(4000 if name.startswith("scientist/") else 800))
    return root
