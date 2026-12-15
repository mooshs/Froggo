from js_test_helper import evaluate_js
import unittest, json
from pathlib import Path
from advanced_blocking import Engine
from scientist_sounds import allows_event, PAGE_EVENTS, POOLS
from youtube_tools import video_script, is_youtube
from browser_data import DEFAULTS

class UpdateTests(unittest.TestCase):
    def test_page_toggle_preserves_chrome(self):
        for e in PAGE_EVENTS:
            self.assertFalse(allows_event(e,True,True,False))
            self.assertTrue(allows_event(e,True,True,True))
        for e in ('greeting','navigate','close_tab','blocked_on','blocked_off','interaction','new_tab','switch_tab','download'):
            self.assertTrue(allows_event(e,True,True,False))
        self.assertTrue(allows_event('close_tab',True,False,False))
        self.assertFalse(allows_event('close_tab',False,False,False))
    def test_defaults(self):
        self.assertTrue(DEFAULTS['scientist_in_page'])
        self.assertFalse(DEFAULTS['youtube_video_experimental'])
    def test_scream_pool(self):
        self.assertEqual(len(POOLS['close_tab']),25)
    def test_youtube_hosts(self):
        self.assertTrue(is_youtube('https://www.youtube.com/watch?v=1'))
        for u in ('https://youtube.com.example.org/','https://example.org/youtube.com','https://youtube.com@example.net'):
            self.assertFalse(is_youtube(u))
    def test_ad_requests(self):
        e=Engine(Path(__file__).with_name('rules.txt').read_text())
        self.assertTrue(e.decision('https://www.youtube.com/api/stats/ads?a=1','https://www.youtube.com/watch?v=1','ping'))
        self.assertTrue(e.decision('https://www.youtube.com/pagead/test','https://www.youtube.com/','script'))
        self.assertIn('ytd-ad-slot-renderer',e.selectors('www.youtube.com'))
        self.assertNotIn('ytd-ad-slot-renderer',e.selectors('example.org'))
        self.assertIsNone(e.decision('https://www.youtube.com/api/stats/ads','https://www.youtube.com/','ping',sites={'youtube.com'}))
    def test_media_exceptions_are_narrow(self):
        e=Engine(Path(__file__).with_name('rules.txt').read_text()+'\n||googlevideo.com^\n||youtube.com^')
        for kind in ('media','xmlhttprequest'):
            self.assertIsNone(e.decision('https://r1.googlevideo.com/videoplayback?id=1','https://www.youtube.com/',kind))
        self.assertIsNone(e.decision('https://www.youtube.com/youtubei/v1/player?key=test','https://www.youtube.com/','xmlhttprequest'))
        self.assertTrue(e.decision('https://r1.googlevideo.com/videoplayback?id=1','https://example.org/','media'))
        self.assertTrue(e.decision('https://r1.googlevideo.com/track','https://www.youtube.com/','script'))
    def test_script_pruning_and_scope(self):
        for hostname,exempt,expected in [('www.youtube.com',[],False),('www.youtube.com',['youtube.com'],True),('youtube.com.example.org',[],True)]:
            prefix='global.location={hostname:'+json.dumps(hostname)+',protocol:"https:"};global.window=global;window.addEventListener=()=>{};global.setInterval=()=>0;\n'
            suffix='\nconst v=JSON.parse(\'{"videoDetails":{"id":"x"},"playerAds":[1],"streamingData":{"formats":[2]}}\');const a=JSON.parse(\'{"playerAds":[1]}\');console.log(JSON.stringify([!!v.playerAds,v.videoDetails.id,v.streamingData.formats[0],!!a.playerAds]));'
            result=evaluate_js(prefix+video_script(exempt)+suffix)
            self.assertEqual(json.loads(result),[expected,'x',2,True])
