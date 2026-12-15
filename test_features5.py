import unittest
from unittest.mock import patch,Mock
from PySide6.QtCore import QUrl
from browser_data import clean_session,tab_record,valid_container
from froggo_tools import backup_data,generate_password,translation_url,pet_values,widgets
from scientist_sounds import allows_event
from power_tools import PowerTools,STATE


class Features(unittest.TestCase):
    def test_container_record(self):
        a=tab_record('https://example.org','Games',True,True,'Gaming')
        self.assertEqual(clean_session([a]),[a])
        self.assertNotIn('container',tab_record('https://example.org'))

    def test_malformed_context_does_not_open_in_default(self):
        for name in ('../Work','Work/Team','default','DEFAULT','x'*25,'bad\n','',None,42):
            self.assertFalse(valid_container(name))
            self.assertEqual(clean_session([dict(url='https://example.org',container=name)]),[])

    def test_translation_minimizes_data(self):
        link=translation_url(QUrl('https://example.com/p?secret=123#fragment'),'de')
        self.assertIn('example.com',link)
        self.assertNotIn('secret',link)
        self.assertNotIn('fragment',link)
        for url in ('http://example.com','https://user@a.com','https://127.0.0.1/',
                    'https://[::1]','https://internal','https://a.local','file:///test'):
            self.assertFalse(translation_url(QUrl(url),'fr'))

    def test_backup_exclusions(self):
        d=backup_data(dict(history=['private'],bookmarks=[1],session=[2],extension_enabled={},
                           passwords=['secret'],custom_search='hidden',theme='Classic IE'))
        self.assertEqual(d['settings'],dict(bookmarks=[1],theme='Classic IE'))

    def test_passwords(self):
        a,b=generate_password(),generate_password()
        self.assertNotEqual(a,b)
        self.assertEqual(len(a),24)
        for pattern in ('[A-Z]','[a-z]','[0-9]','[^a-zA-Z0-9]'):
            self.assertRegex(a,pattern)

    def test_pet(self):
        self.assertEqual(pet_values(dict(fed=0,played=43200),86400),(0,50))
        content=widgets(dict(home_pet=True,home_date=False,home_stats=False,frog_pet=dict(name='<script>')),0)
        self.assertNotIn('<script>',content)
        self.assertIn('&lt;script&gt;',content)

    def test_tracker_preferences(self):
        self.assertTrue(allows_event('tracker',True,False,True))
        self.assertFalse(allows_event('tracker',True,True,False))

    def test_pressure(self):
        w=Mock(download_jobs={})
        w.config={'sleep_minutes':0,'auto_memory':True}
        v=Mock(pinned=False,idle_since=0)
        w.tabs.count.return_value=1
        w.tabs.widget.return_value=v
        p=v.page()
        p.isLoading.return_value=p.recentlyAudible.return_value=False
        p.lifecycleState.return_value=STATE.Active
        p.recommendedState.return_value=STATE.Frozen
        with patch('power_tools.time.monotonic',return_value=70),patch('froggo_tools.memory_pressure',side_effect=[False,True]):
            PowerTools.sleep_idle(w)
            p.setLifecycleState.assert_not_called()
            PowerTools.sleep_idle(w)
            p.setLifecycleState.assert_called_once_with(STATE.Frozen)
