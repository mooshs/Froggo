import unittest
from blocking import parse_rules, should_block, host

class Filters(unittest.TestCase):
    def setUp(self):
        self.b,self.e,self.skipped=parse_rules('||ad.example^\n@@||safe.ad.example^\n0.0.0.0 tracker.example # comment\ntracker2.example\n||conditional.example^$third-party\nexample.com##.ad\n')
    def check(self,url,first='https://news.example',sites=(),enabled=True,main=False):
        return should_block(url,first,self.b,self.e,sites,enabled,main)
    def test_block(self):self.assertTrue(self.check('https://ad.example/banner'))
    def test_subdomain(self):self.assertTrue(self.check('https://x.ad.example/a'))
    def test_boundary(self):self.assertFalse(self.check('https://notad.example/a'))
    def test_exception(self):self.assertFalse(self.check('https://safe.ad.example/a'))
    def test_host_rule(self):self.assertTrue(self.check('https://tracker.example/a'))
    def test_site_exception(self):self.assertFalse(self.check('https://ad.example/a',sites={'news.example'}))
    def test_disabled(self):self.assertFalse(self.check('https://ad.example/a',enabled=False))
    def test_main_frame(self):self.assertFalse(self.check('https://ad.example/a',main=True))
    def test_unsupported(self):self.assertEqual(self.skipped,2); self.assertFalse(self.check('https://conditional.example/a'))
    def test_host(self):self.assertEqual(host('https://AD.example.:443/a'),'ad.example'); self.assertEqual(host('https://ad.example@other.example'),'other.example')
if __name__=='__main__':unittest.main()
