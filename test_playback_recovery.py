from js_test_helper import evaluate_js
import json
import unittest
from youtube_tools import PlaybackRecovery, is_watch_page, PLAYER_PROBE, VIDEO_DIAGNOSTICS

class PlaybackRecoveryTests(unittest.TestCase):
    def test_two_failures_then_one_recovery(self):
        state=PlaybackRecovery()
        self.assertFalse(state.observe(True))
        self.assertTrue(state.observe(True))
        self.assertTrue(state.compatibility)
        for _ in range(10): self.assertFalse(state.observe(True))
    def test_normal_buffering_resets(self):
        state=PlaybackRecovery()
        for _ in range(10):
            self.assertFalse(state.observe(True))
            self.assertFalse(state.observe(False))
        self.assertFalse(state.compatibility)
    def test_navigation_invalidates_pending(self):
        state=PlaybackRecovery(); state.observe(True); state.pending=True
        state.navigation()
        self.assertEqual(state.generation,1); self.assertFalse(state.pending)
        self.assertFalse(state.observe(True))
    def test_compatibility_stays_on_across_navigation(self):
        state=PlaybackRecovery(); state.set_compatibility(True); state.navigation()
        self.assertTrue(state.compatibility); self.assertFalse(state.observe(True))
        state.set_compatibility(False); self.assertFalse(state.observe(True)); self.assertTrue(state.observe(True))
    def test_tab_isolation(self):
        a,b=PlaybackRecovery(),PlaybackRecovery(); a.set_compatibility(True)
        self.assertFalse(b.compatibility)
    def test_watch_page_scope(self):
        for path in ['/watch?v=1','/shorts/abc','/live/abc']:
            self.assertTrue(is_watch_page('https://www.youtube.com'+path))
        for url in ['https://www.youtube.com/','https://www.youtube.com/results?search_query=x','http://youtube.com/watch?v=x','https://youtube.com.example.org/watch','https://example.org/youtube.com/watch','https://youtube.com@example.org/watch']:
            self.assertFalse(is_watch_page(url))
    def test_probe_ignores_buffering_and_hidden_error(self):
        for visible,media_error,expected in [(False,False,False),(True,False,True),(False,True,True)]:
            prefix=f'''const err={{textContent:'Something went wrong',getClientRects:()=>{json.dumps([1] if visible else [])}}};const vid={{readyState:0,paused:true,error:{'{}' if media_error else 'null'}}};global.document={{querySelector:()=>({{querySelector:s=>s==='video'?vid:err}})}};global.getComputedStyle=()=>({{visibility:'visible',display:'block'}});'''
            result=evaluate_js(prefix+'console.log(JSON.stringify('+PLAYER_PROBE+'));')
            sample=json.loads(result)
            state=PlaybackRecovery()
            self.assertFalse(state.observe_probe(sample))
            self.assertEqual(state.observe_probe(sample),expected)
            if expected:
                self.assertEqual(state.last_failure,(visible,0 if media_error else None,0,None))

    def test_failure_snapshot_survives_reload_only_in_affected_tab(self):
        state=PlaybackRecovery()
        sample='[false,3,2,1]'
        self.assertFalse(state.observe_probe(sample))
        self.assertEqual(state.failure_summary(),'')
        self.assertTrue(state.observe_probe(sample))
        state.navigation()
        self.assertIn('decode',state.failure_summary())
        self.assertEqual(state.last_failure,(False,3,2,1))
        self.assertFalse(state.observe_probe(sample))
        self.assertEqual(PlaybackRecovery().failure_summary(),'')

    def test_invalid_sample_breaks_streak_and_is_not_retained(self):
        state=PlaybackRecovery()
        for bad in (False, 'garbage', '[true,2,0,"private text"]', '[true,5,1,1]'):
            self.assertFalse(state.observe_probe('[true,null,null,null]'))
            self.assertFalse(state.observe_probe(bad))
            self.assertIsNone(state.last_failure)

    def test_gpu_and_frame_diagnostics_without_requesting_adapter(self):
        prefix="""global.navigator={gpu:{requestAdapter:()=>{throw Error('unexpected request')}}};
        global.document={querySelector:s=>s==='#movie_player video'?{
            isConnected:true,canPlayType:()=>'',getVideoPlaybackQuality:()=>({
                totalVideoFrames:200,droppedVideoFrames:3})}:null};"""
        data=json.loads(evaluate_js(prefix+'console.log('+VIDEO_DIAGNOSTICS+');'))
        self.assertTrue(data['webGPUApiExposed'])
        self.assertEqual(data['frames'],{'total':200,'dropped':3})

    def test_codec_diagnostics_without_video(self):
        prefix='global.document={querySelector:()=>null,createElement:()=>({isConnected:false,canPlayType:()=>"",error:null})};global.MediaSource={isTypeSupported:()=>false};'
        result=evaluate_js(prefix+'console.log('+VIDEO_DIAGNOSTICS+');')
        d=json.loads(result); self.assertFalse(d['videoElement']); self.assertEqual(len(d['mediaSource']),5)
    def test_mid_video_retry_without_experimental_filter(self):
        url='https://www.youtube.com/watch?v=abc&list=xyz&t=2s'
        s=PlaybackRecovery()
        self.assertIsNone(s.watch_sample(39,False,url))
        error='[true,null,0,0]'
        self.assertIsNone(s.watch_sample(error,False,url))
        self.assertEqual(s.watch_sample(error,False,url),'https://www.youtube.com/watch?v=abc&list=xyz&t=37s')
        self.assertFalse(s.compatibility)
        self.assertIn('39s',s.failure_summary())
        s.navigation()
        for sample in (42,error,error):
            self.assertIsNone(s.watch_sample(sample,False,url))

    def test_no_position_or_live_stream_no_new_retry(self):
        for path,position in [('live/abc',42),('watch?v=abc',0),('shorts/abc',40)]:
            s=PlaybackRecovery()
            for sample in (position,'[true,null,0,0]','[true,null,0,0]'):
                self.assertIsNone(s.watch_sample(sample,False,'https://youtube.com/'+path))
            self.assertFalse(s.compatibility)

    def test_healthy_samples_break_error_streak(self):
        url='https://www.youtube.com/watch?v=abc'
        s=PlaybackRecovery()
        for sample in (31,'[true,null,0,0]',34,'[true,null,0,0]',False,False):
            self.assertIsNone(s.watch_sample(sample,False,url))
        self.assertFalse(s.retried)

    def test_probe_position_ignores_ads(self):
        for ad in (True, False):
            prefix="""const player={classList:{contains:()=>AD},querySelector:s=>s==='video'?
            {readyState:4,currentTime:43.8,duration:120}:null};
            global.document={querySelector:()=>player};""".replace('AD',json.dumps(ad))
            result=evaluate_js(prefix+'console.log(JSON.stringify('+PLAYER_PROBE+'));')
            self.assertEqual(json.loads(result),False if ad else 43)
