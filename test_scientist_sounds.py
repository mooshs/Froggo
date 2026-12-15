import unittest, wave
from pathlib import Path
from unittest.mock import patch, Mock
from scientist_sounds import CLIPS, POOLS, automatic_enabled, allows_event, NORMAL_EVENTS
from ui_sounds import UISounds

from audio_test_helper import sound_directory

class ScientistSounds(unittest.TestCase):
    def setUp(self):
        self.audio = sound_directory(self)
        self.player = UISounds(self.audio)
        self.backend = Mock(SND_FILENAME=1,SND_ASYNC=2,SND_NODEFAULT=4)
    def test_all_assets(self):
        self.assertEqual(len(CLIPS),82)
        for clip in CLIPS:
            with wave.open(str(self.audio/'scientist'/f'{clip}.wav')) as audio:
                self.assertGreater(audio.getnframes(),0)
                self.assertLess(audio.getnframes()/audio.getframerate(),5)
    def test_automatic_pools(self):
        for event, pool in POOLS.items():
            self.assertTrue(set(pool)<=set(CLIPS))
            if event in NORMAL_EVENTS and event != 'close_tab': self.assertFalse(any(clip.startswith('scream') for clip in pool))
        self.assertTrue({'scream01','scream06','scream14'} <= set(POOLS['close_tab']))
        self.assertTrue(all(name.startswith('scream') for name in POOLS['close_tab']))
    def test_theme_gate(self):
        self.assertTrue(automatic_enabled('Half-Life',True))
        self.assertTrue(automatic_enabled('Black Mesa',True))
        self.assertFalse(automatic_enabled('Half-Life',False))
        self.assertTrue(automatic_enabled('Classic IE',True))
    def test_cooldown_and_ui_priority(self):
        with patch('ui_sounds.winsound',self.backend), patch('ui_sounds.time.monotonic',return_value=100) as clock:
            self.assertTrue(self.player.play_scientist('greeting'))
            self.assertFalse(self.player.play('click'))
            self.assertFalse(self.player.play_scientist('navigate'))
            clock.return_value=106
            self.assertTrue(self.player.play('click'))
            clock.return_value=108
            self.assertTrue(self.player.play_scientist('navigate'))
    def test_manual_preview(self):
        with patch('ui_sounds.winsound',self.backend):
            self.assertFalse(self.player.play_scientist(clip='../bad',manual=True))
            self.assertFalse(self.player.play_scientist(clip='scream01'))
            self.assertTrue(self.player.play_scientist(clip='scream01',manual=True))
            self.assertTrue(self.player.play_scientist(clip='hello',manual=True))
            self.player.stop()
            self.assertTrue(self.player.play('click'))
    def test_missing_backend(self):
        with patch('ui_sounds.winsound',None):
            self.assertFalse(self.player.play_scientist('greeting'))
    def test_no_immediate_repeat(self):
        with patch('ui_sounds.winsound',self.backend):
            self.assertTrue(self.player.play_scientist('greeting',manual=True))
            last=self.player.previous_clip
            self.assertTrue(self.player.play_scientist('greeting',manual=True))
            self.assertNotEqual(last,self.player.previous_clip)

    def test_modes(self):
        for event in POOLS:
            self.assertFalse(allows_event(event, False, False))
            self.assertTrue(allows_event(event, False, True))
            self.assertEqual(allows_event(event, True, False), event in NORMAL_EVENTS)
        self.assertFalse(allows_event('unknown', True, True))
    def test_extreme_cooldown(self):
        with patch('ui_sounds.winsound',self.backend), patch('ui_sounds.time.monotonic',return_value=100) as clock:
            self.assertTrue(self.player.play_scientist('interaction',extreme=True))
            self.assertFalse(self.player.play_scientist('interaction',extreme=True))
            clock.return_value=self.player.voice_until+0.01
            self.assertTrue(self.player.play_scientist('interaction',extreme=True))
    def test_shorter_cooldown(self):
        with patch('ui_sounds.winsound',self.backend), patch('ui_sounds.time.monotonic',return_value=100) as clock:
            self.assertTrue(self.player.play_scientist('navigate'))
            clock.return_value=max(102,self.player.voice_until)+0.01
            self.assertTrue(self.player.play_scientist('navigate'))

    def test_tab_close_scream_priority(self):
        for extreme in (False, True):
            with self.subTest(extreme=extreme):
                player = UISounds(self.audio)
                with patch('ui_sounds.winsound', self.backend), patch('ui_sounds.time.monotonic', return_value=100):
                    self.assertTrue(player.play_scientist('greeting', extreme=extreme))
                    self.assertTrue(player.play_scientist('close_tab', extreme=extreme))
                    first = player.previous_clip
                    self.assertIn(first, POOLS['close_tab'])
                    self.assertTrue(player.play_scientist('close_tab', extreme=extreme))
                    self.assertIn(player.previous_clip, POOLS['close_tab'])
                    self.assertNotEqual(first, player.previous_clip)
                    self.assertFalse(player.play_scientist('switch_tab', extreme=extreme))
                    self.assertFalse(player.play('click'))

    def test_tab_close_respects_modes(self):
        self.assertFalse(allows_event('close_tab', False, False))
        self.assertTrue(allows_event('close_tab', True, False))
        self.assertTrue(allows_event('close_tab', False, True))
