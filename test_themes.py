import unittest, wave
from pathlib import Path
from unittest.mock import patch, Mock
from themes import PALETTES, stylesheet, normalize_theme, DEFAULT_THEME
from audio_test_helper import sound_directory
from ui_sounds import UISounds, EVENTS

class Themes(unittest.TestCase):
    def test_fallback(self):
        self.assertEqual(normalize_theme('not valid'),DEFAULT_THEME)
        self.assertEqual(stylesheet('not valid'),stylesheet(DEFAULT_THEME))
    def test_styles(self):
        self.assertEqual(len(set(map(stylesheet,PALETTES))),len(PALETTES))
        for name in PALETTES:
            s=stylesheet(name)
            self.assertEqual(s.count('{'),s.count('}'))
            self.assertIn(PALETTES[name][3],s)
    def test_wavs(self):
        assets=sound_directory(self)
        for event in EVENTS:
            with wave.open(str(assets/f'{event}.wav')) as w:
                self.assertGreater(w.getnframes(),0)
                self.assertLess(w.getnframes()/w.getframerate(),1)
    def test_sound_mock(self):
        player=UISounds(sound_directory(self))
        fake=Mock(SND_FILENAME=1,SND_ASYNC=2,SND_NODEFAULT=4)
        with patch('ui_sounds.winsound',fake):
            self.assertFalse(player.play('../bad'))
            self.assertTrue(player.play('click'))
            self.assertFalse(player.play('click'))
            player.stop()
            self.assertEqual(fake.PlaySound.call_count,2)
    def test_no_sound_backend(self):
        with patch('ui_sounds.winsound',None):
            self.assertFalse(UISounds('.').play('click'))
