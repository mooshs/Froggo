import unittest, tempfile, time, os
from pathlib import Path
from advanced_blocking import Engine, PSL, safe_selector
from subscriptions import SOURCES, update, read_cached, MAX_AGE, HTTPSRedirect

class AdvancedBlocking(unittest.TestCase):
    def blocked(self, rules, url, source='https://news.example.org/', resource='script', **kw):
        return bool(Engine(rules).decision(url,source,resource,**kw))
    def test_domain_and_subdomain(self):
        self.assertTrue(self.blocked('||ads.example.net^','https://sub.ads.example.net/x'))
        for url in ['https://notads.example.net/x','https://ads.example.net.evil.test/x','https://legitimate.net/ads.example.net','https://ads.example.net@legitimate.net/x']:
            self.assertFalse(self.blocked('||ads.example.net^',url))
    def test_first_party_path(self):
        self.assertTrue(self.blocked('/adserver/*/banner.js','https://news.example.org/adserver/123/banner.js'))
        self.assertTrue(self.blocked('||example.org/analytics^','https://news.example.org/analytics?x=1'))
        self.assertFalse(self.blocked('||example.org/analytics^','https://news.example.org/analyticsExtra'))
    def test_url_anchors_and_case(self):
        self.assertTrue(self.blocked('|https://example.net/track.js|','https://example.net/track.js'))
        self.assertFalse(self.blocked('|https://example.net/track.js|','https://example.net/track.js?v=1'))
        self.assertFalse(self.blocked('/TRACK.js$match-case','https://example.net/track.js'))
        self.assertTrue(self.blocked('/TRACK.js','https://example.net/track.js'))
    def test_types(self):
        self.assertTrue(self.blocked('||ads.example.net^$script','https://ads.example.net/x'))
        self.assertFalse(self.blocked('||ads.example.net^$script','https://ads.example.net/x',resource='image'))
        self.assertFalse(self.blocked('||ads.example.net^$~script','https://ads.example.net/x'))
        self.assertTrue(self.blocked('||ads.example.net^$~script','https://ads.example.net/x',resource='image'))
    def test_party(self):
        rules='||example.co.uk^$third-party'
        self.assertFalse(self.blocked(rules,'https://cdn.example.co.uk/a','https://www.example.co.uk'))
        self.assertTrue(self.blocked(rules,'https://cdn.example.co.uk/a','https://different.co.uk'))
        self.assertFalse(self.blocked(rules,'https://cdn.example.co.uk/a',''))
        self.assertEqual(PSL.site('x.user.github.io'),'user.github.io')
    def test_scope(self):
        rules='||ads.example.net^$domain=example.org|~shop.example.org'
        self.assertTrue(self.blocked(rules,'https://ads.example.net/x'))
        self.assertFalse(self.blocked(rules,'https://ads.example.net/x','https://shop.example.org'))
        self.assertFalse(self.blocked(rules,'https://ads.example.net/x','https://other.org'))
    def test_allow_priority(self):
        rules='||ads.example.net^\n@@||ads.example.net/safe.js$script'
        self.assertFalse(self.blocked(rules,'https://ads.example.net/safe.js'))
        self.assertTrue(self.blocked(rules,'https://ads.example.net/unsafe.js'))
        self.assertTrue(self.blocked(rules+'\n||ads.example.net^$important','https://ads.example.net/safe.js'))
    def test_controls(self):
        rules='||ads.example.net^'; url='https://ads.example.net/x'
        self.assertFalse(self.blocked(rules,url,enabled=False))
        self.assertFalse(self.blocked(rules,url,sites={'example.org'}))
        self.assertFalse(self.blocked(rules,url,resource='document'))
        self.assertTrue(self.blocked(rules,url,resource='subdocument'))
    def test_cosmetics(self):
        e=Engine('##.advert\nexample.org##.sponsor\nexample.org#@#.advert\n~example.org##.banner\nexample.org##+js(alert)')
        self.assertEqual(e.selectors('news.example.org'),('.sponsor',))
        self.assertEqual(e.selectors('other.net'),('.advert','.banner'))
        self.assertEqual(e.skipped,1)
        for s in ['.x{color:red}', '.x;body', '.x:has-text(hi)', '.x\\7b', '.x:url(abc)']:
            self.assertFalse(safe_selector(s))
    def test_unsupported_fail_open(self):
        e=Engine('||example.net^$redirect=noop.js\n/abc.*/\n||example.net^$removeparam=foo\nexample.net#?#.ad')
        self.assertEqual(e.network_count,0); self.assertEqual(e.skipped,4)
        self.assertFalse(e.decision('https://example.net/abc','https://other.org'))
    def test_legacy(self):
        self.assertTrue(self.blocked('0.0.0.0 ads.example.net\n# comment','https://ads.example.net/'))
        self.assertTrue(self.blocked('ads.example.net','https://ads.example.net/'))
    def test_large_index(self):
        rules='\n'.join(f'||ads{i}.example.net^' for i in range(15000))
        e=Engine(rules); self.assertEqual(e.network_count,15000)
        self.assertTrue(e.decision('https://ads14999.example.net/','https://example.org'))
        self.assertFalse(e.decision('https://normal.example.net/','https://example.org'))

class SubscriptionTests(unittest.TestCase):
    def test_cached_update_failure(self):
        with tempfile.TemporaryDirectory() as td:
            cache=Path(td); calls=[]
            def fetch(url): calls.append(url); return '||ads.example.net^\n'
            self.assertIn('updated',update(cache,['EasyList'],fetch=fetch)[0]); self.assertEqual(len(calls),1)
            self.assertIn('cached',update(cache,['EasyList'],fetch=fetch)[0]); self.assertEqual(len(calls),1)
            def fail(url): raise OSError('offline')
            self.assertIn('using cache',update(cache,['EasyList'],force=True,fetch=fail)[0]); self.assertIn('ads.example.net',read_cached(cache,['EasyList']))
            self.assertIn('no cached list',update(cache,['EasyPrivacy'],fetch=fail)[0]); self.assertEqual(read_cached(cache,['EasyPrivacy']),'')
    def test_https_redirect(self):
        with self.assertRaises(ValueError): HTTPSRedirect().redirect_request(None,None,302,'',{},'http://example.net/')
    def test_selection(self):
        with tempfile.TemporaryDirectory() as td:
            cache=Path(td); update(cache,['EasyList','EasyPrivacy'],fetch=lambda url:url)
            self.assertEqual(read_cached(cache,['EasyPrivacy']),SOURCES['EasyPrivacy'][1])

if __name__=='__main__': unittest.main()
