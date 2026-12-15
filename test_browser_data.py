import unittest, tempfile, wave, struct, json
from pathlib import Path
from unittest.mock import patch, Mock
from browser_data import *
from security_tools import *
from ui_sounds import UISounds

class DataTests(unittest.TestCase):
    def test_session_keeps_active_tab_past_limit(self):
        entries = [dict(url=f'https://example.org/{i}', group=str(i)) for i in range(110)]
        saved, index = session_snapshot(entries, 105)
        self.assertEqual(saved, entries[:99]+[entries[105]])
        self.assertEqual(index, 99)
        self.assertEqual(session_snapshot(entries, 9), (entries[:100], 9))
        self.assertEqual(session_snapshot([], 0), ([], 0))

    def test_bookmark_capacity_and_duplicates(self):
        a = dict(url='https://example.org/', folder='')
        b = dict(a, folder='Games')
        c = dict(a, folder='Other')
        with patch('browser_data.BOOKMARK_LIMIT', 2):
            self.assertEqual(merge_bookmarks([a], [a,b,c,c]), ([a,b], 1))
            self.assertEqual(merge_bookmarks([a,b], [c]), ([a,b], 1))

    def test_profiles(self):
        base=Path('profile-root'); self.assertEqual(profile_path(base,'Default'),base); self.assertEqual(profile_path(base,'Work'),base/'profiles'/'work')
        for name in ('../bad','a/b','CON','LPT1','', 'a'*33):
            with self.assertRaises(ValueError): profile_id(name)
    def test_session(self):
        items=[{'url':'https://example.com','group':'Games'}, {'url':'froggo://home/'}, {'url':'file:///C:/secret'}, {'url':'javascript:alert(1)'}, {'url':'https://user:pass@example.com'}, None]
        self.assertEqual(clean_session(items),[{'url':'https://example.com','group':'Games'},{'url':'froggo://home/','group':''}]); self.assertEqual(len(clean_session(items[:1]*101)),100)
    def test_fast_new_tab_only_overrides_google(self):
        self.assertEqual(resolve_new_tab(DEFAULTS), LOCAL_HOME)
        self.assertEqual(resolve_home(DEFAULTS), LOCAL_HOME)
        self.assertEqual(resolve_new_tab(dict(DEFAULTS,new_tab_mode='Google homepage',fast_new_tabs=False)), GOOGLE_HOME)
        for mode in HOME_MODES[1:]:
            config=dict(DEFAULTS,new_tab_mode=mode,new_tab_url='https://example.org/',
                        search_engine='Google',custom_search='')
            self.assertEqual(resolve_new_tab(config),resolve_home(config))

    def test_local_home_default(self):
        c=dict(DEFAULTS,search_engine='DuckDuckGo',custom_search='')
        self.assertEqual(resolve_home(c),LOCAL_HOME)
        c['new_tab_mode']='Search provider'; self.assertEqual(resolve_home(c),'https://duckduckgo.com/')
        c['new_tab_mode']='Custom URL'; c['new_tab_url']='https://example.com/start'; self.assertEqual(resolve_home(c),c['new_tab_url'])
        c['new_tab_url']='http://example.com'; self.assertEqual(resolve_home(c),LOCAL_HOME)
        c['new_tab_mode']='Froggo home'; self.assertEqual(resolve_home(c),LOCAL_HOME)
    def test_migrate_home_once(self):
        c=dict(DEFAULTS,new_tab_mode='Google homepage',homepage_migrated=True,session=[{'url':LOCAL_HOME,'group':'A'},{'url':'https://example.com/','group':'B'}])
        migrate_home(c); self.assertEqual(c['new_tab_mode'],'Froggo home'); self.assertEqual(c['session'],[{'url':LOCAL_HOME,'group':'A'},{'url':'https://example.com/','group':'B'}])
        c['new_tab_mode']='Google homepage'; migrate_home(c); self.assertEqual(c['new_tab_mode'],'Google homepage')
        c=dict(DEFAULTS,new_tab_mode='Google homepage',fast_new_tabs=False)
        migrate_home(c); self.assertEqual(resolve_home(c),GOOGLE_HOME)
    def test_migration_preserves_custom_choice(self):
        c=dict(DEFAULTS,new_tab_mode='Custom URL',new_tab_url='https://example.com/')
        migrate_home(c); self.assertEqual(resolve_home(c),'https://example.com/')
    def test_history(self):
        a=append_history([],'https://example.com','A',1); b=append_history(a,'https://example.com','B',2); self.assertEqual(len(b),1); self.assertEqual(b[0]['title'],'B'); self.assertIs(append_history(b,'froggo://home/','Home'),b); self.assertEqual(len(append_history(b*2001,'https://other.example','C')),2000)
    def test_bookmark_import(self):
        parser=BookmarkParser(); parser.feed('''<!DOCTYPE NETSCAPE-Bookmark-file-1><DL><p><DT><H3>Games</H3><DL><p><DT><A HREF="https://example.com/?x=1&amp;y=2">A &amp; B</A><DT><H3>Old</H3><DL><p><DT><A HREF="https://example.org">Old site</A></DL><p></DL><p><DT><A HREF="javascript:alert(1)">Bad</A><DT><A HREF="https://example.net">Root</A></DL>'''); self.assertEqual([(x['title'],x['folder']) for x in parser.items],[('A & B','Games'),('Old site','Games/Old'),('Root','')]); self.assertEqual(parser.items[0]['url'],'https://example.com/?x=1&y=2')
    def test_local_home_minimal(self):
        html=home_html('Modern Dark',[dict(title='secret',url='https://example.org')],engine='Google',show_links=False)
        self.assertNotIn('example.org',html)
        self.assertIn('Search with Google',html)
        self.assertIn("form-action 'self'",html)
        self.assertIn('froggo://customize/',html)
        self.assertNotIn('<script',html)
    def test_home_escaping(self):
        html=home_html('Portal',[{'title':'<script>alert(1)</script>','url':'https://example.com/?x=" onload="bad'}]); self.assertNotIn('<script>',html); self.assertIn('&lt;script&gt;',html); self.assertIn('&quot;',html); self.assertIn("default-src 'none'",html)
    def test_atomic_write(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'sub'/'settings.json'; atomic_write(p,'old'); atomic_write(p,'new'); self.assertEqual(p.read_text(),'new'); self.assertEqual(list(p.parent.iterdir()),[p])
    def test_invalid_urls(self):
        for url in ('javascript:alert(1)','https://example.com:bad','https://user@site.com','https://','http://x\n.invalid'):
            self.assertFalse(web_url(url))
        self.assertTrue(web_url('https://example.com:8443/a?b=2'))
    def test_pack(self):
        with tempfile.TemporaryDirectory() as d:
            src=Path(d)/'pack'; src.mkdir(); dest=Path(d)/'dest'; path=src/'click.wav'
            with wave.open(str(path),'wb') as w: w.setparams((1,2,8000,0,'NONE','')); w.writeframes(struct.pack('<h',1000)*100)
            (src/'arbitrary.exe').write_bytes(b'not executed'); self.assertEqual(install_sound_pack(src,dest),1); self.assertEqual(list(dest.iterdir()),[dest/'click.wav']); self.assertEqual((dest/'click.wav').read_bytes(),path.read_bytes())
            (src/'tab.wav').write_bytes(b'bad');
            with self.assertRaises((wave.Error,EOFError)): install_sound_pack(src,dest)
    def test_sound_scaling(self):
        with tempfile.TemporaryDirectory() as d:
            player=UISounds(d); player.volume=25; p=Path(d)/'tone.wav'
            with wave.open(str(p),'wb') as w: w.setparams((1,2,8000,0,'NONE','')); w.writeframes(struct.pack('<hh',20000,-20000))
            with wave.open(str(player._scaled(p)),'rb') as w: self.assertEqual(struct.unpack('<hh',w.readframes(2)),(5000,-5000))
            player._cache.cleanup(); player._cache=None
    def test_frequency_and_scream(self):
        from audio_test_helper import sound_directory
        p=UISounds(sound_directory(self)); p.frequency=0; fake=Mock(SND_FILENAME=1,SND_ASYNC=2,SND_NODEFAULT=4)
        with patch('ui_sounds.winsound',fake):
            self.assertFalse(p.play_scientist('navigate')); self.assertTrue(p.play_scientist('close_tab')); p.volume=0; self.assertFalse(p.play_scientist('close_tab'))

class SecurityTests(unittest.TestCase):
    def test_known_urls(self):
        entries=phishing_urls('https://PHISH.example/path?q=one\nhttps://bad.example/\n# ignore\nfile:///x')
        self.assertTrue(is_phishing('http://phish.example/path?q=one#fragment',entries)); self.assertFalse(is_phishing('https://phish.example/other?q=one',entries)); self.assertFalse(is_phishing('https://phish.example/path?q=two',entries)); self.assertFalse(is_phishing('https://phish.example.evil.test/path?q=one',entries))
    def test_version(self):
        self.assertGreater(version_tuple('6.10.0'),version_tuple('6.9.9')); self.assertEqual(version_tuple('6.8'),version_tuple('6.8.0'))
        with self.assertRaises(ValueError): version_tuple('6.10.0rc1')
    def test_release_mock(self):
        with patch('security_tools.fetch',return_value=json.dumps({'info':{'version':'6.10.1'}})) as f: self.assertEqual(check_release('6.9.2'),('6.10.1',True)); f.assert_called_once_with(PYPI_URL,8*1024*1024)
    def test_feed_failure_keeps_cache(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'feed'; p.write_text('https://bad.example/')
            with patch('security_tools.fetch',return_value='<html>oops</html>'):
                with self.assertRaises(ValueError): update_feed(p,True)
            self.assertEqual(read_list(p),frozenset({'https://bad.example/'}))
    def test_feed_refresh(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'feed'; text='\n'.join(f'https://bad{i}.example/' for i in range(12))
            with patch('security_tools.fetch',return_value=text): self.assertEqual(update_feed(p,True),'Phishing list: refreshed')
            self.assertEqual(len(read_list(p)),12)

if __name__=='__main__': unittest.main()
