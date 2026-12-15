import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QMessageBox
from browser_data import clean_session, home_html, tab_record, WALLPAPERS
from browser_features import BrowserFeatures
from power_tools import PowerTools, origin, suggestions, backup_data
from scientist_sounds import allows_event
from themes import PALETTES, stylesheet

class PowerTests(unittest.TestCase):
    def test_permission_origin(self):
        self.assertEqual(origin(QUrl('https://EXAMPLE.org:443/x?q=1')),'https://example.org')
        self.assertEqual(origin(QUrl('https://example.org:8000/x')),'https://example.org:8000')
        for url in ('http://example.org','https://user@example.org','froggo://home/'):
            self.assertFalse(origin(QUrl(url)))

    def permission_case(self,keys,kind='Geolocation',url='https://example.org/',answer=True):
        w,page,req=Mock(),Mock(),Mock()
        w.config={'site_prompts':{'https://example.org':keys}}
        w.view.return_value=page.parent.return_value
        page.url.return_value=QUrl('https://example.org/path')
        req.origin.return_value=QUrl(url)
        req.permissionType.return_value.name=kind
        with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes if answer else QMessageBox.StandardButton.No) as prompt:
            PowerTools.request_permission(w,page,req)
        return prompt.called,req.grant.called,req.deny.called

    def test_permissions_default_deny(self):
        self.assertEqual(self.permission_case([]),(False,False,True))
        self.assertEqual(self.permission_case(['Geolocation'],url='https://sub.example.org'),(False,False,True))
        self.assertEqual(self.permission_case(['MouseLock'],'MouseLock'),(False,False,True))

    def test_permissions_require_consent(self):
        self.assertEqual(self.permission_case(['Geolocation']),(True,True,False))
        self.assertEqual(self.permission_case(['Geolocation'],answer=False),(True,False,True))
        self.assertEqual(self.permission_case(['MediaAudioCapture'],'MediaAudioVideoCapture'),(False,False,True))

    def test_suggest_titles_deduplicate_limit(self):
        links=[dict(title='Frogs',url=f'https://example.org/{i}') for i in range(20)]
        config=dict(history=links,bookmarks=links[:2])
        self.assertEqual(suggestions(config,'FROG'),[x['url'] for x in links[:12]])
        self.assertEqual(suggestions(config,'  '),[])
        self.assertEqual(suggestions(config,'org/19'),[links[19]['url']])

    def test_session_flags(self):
        entry=tab_record('https://example.org','Group',True,True)
        self.assertEqual(clean_session([entry]),[entry])
        self.assertNotIn('pinned',clean_session([dict(entry,pinned='yes')])[0])

    def test_backup_and_disable(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as tmp:
            w=Mock(private=False)
            w.marker=Path(tmp)/'open'
            w.previous=Path(tmp)/'previous'
            w.backup=Path(tmp)/'backup'
            w.config=dict(restore_session=True,session=[tab_record('https://example.org')],session_active=0)
            PowerTools.update_backup(w)
            self.assertTrue(w.marker.exists())
            self.assertEqual(backup_data(w.backup),(w.config['session'],0))
            w.previous.write_text('bad data')
            self.assertEqual(backup_data(w.previous),([],0))
            w.config['restore_session']=False
            PowerTools.update_backup(w)
            self.assertFalse(list(Path(tmp).iterdir()))

    def test_private_backup_never_written(self):
        w=Mock(private=True)
        PowerTools.update_backup(w)
        self.assertFalse(w.mock_calls)

    def test_wallpapers_and_links(self):
        for name,style in WALLPAPERS.items():
            html=home_html('Windows 7',[],name,[dict(title='<script>',url='https://example.org/')])
            self.assertIn(style,html)
            self.assertIn('&lt;script&gt;',html)
            self.assertIn("default-src 'none'",html)
        self.assertNotIn('url(evil)',home_html('Vista Aero',[],'url(evil)'))

    def test_retro_styles(self):
        for theme in ('Vista Aero','Windows 7'):
            self.assertIn(theme,PALETTES)
            self.assertIn('qlineargradient',stylesheet(theme))

    def test_sound_gates(self):
        for event in ('crash','download_failed'):
            self.assertTrue(allows_event(event,True,False,False))
            self.assertFalse(allows_event(event,False,False,False))

    def test_download_failure_not_cancel(self):
        for state in ('DownloadInterrupted','DownloadCancelled','DownloadCompleted'):
            w,req=Mock(),Mock()
            w.config={'downloads':[]}
            w.download_jobs={}
            req.state.return_value.name=state
            BrowserFeatures.record_download(w,req,'fixture')
            refresh=req.stateChanged.connect.call_args.args[0]
            refresh()
            refresh()
            self.assertEqual(w.play_scientist.call_count,int(state=='DownloadInterrupted'))

    def test_sleep_protections(self):
        from power_tools import STATE
        w=Mock(download_jobs={})
        w.config={'sleep_minutes':1}
        views=[Mock(pinned=False,idle_since=0) for _ in range(5)]
        w.tabs.widget.side_effect=views.__getitem__
        w.tabs.count.return_value=len(views)
        w.view.return_value=views[0]
        for v in views:
            p=v.page()
            p.lifecycleState.return_value=STATE.Active
            p.recommendedState.return_value=STATE.Frozen
            p.isLoading.return_value=False
            p.recentlyAudible.return_value=False
        views[1].pinned=True
        views[2].page().recentlyAudible.return_value=True
        views[3].page().recommendedState.return_value=STATE.Active
        with patch('power_tools.time.monotonic',return_value=100):
            PowerTools.sleep_idle(w)
        for v in views[:4]:
            v.page().setLifecycleState.assert_not_called()
        views[4].page().setLifecycleState.assert_called_once_with(STATE.Frozen)
