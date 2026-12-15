"""Windows WebEngine checks with temporary settings and in-memory document content."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
import sys
import json
from PySide6.QtCore import QUrl, QStandardPaths
from PySide6.QtWidgets import QApplication, QMessageBox, QFileDialog
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage
from shiboken6 import isValid
from froggo import Browser, HOME, register_home_scheme
from profile_crypto import read_private
from smoke_windows import wait


def until(predicate):
    for _ in range(100):
        if predicate(): return
        wait(50)
    raise AssertionError('Timed out waiting for WebEngine')


def js(view, source):
    results=[]
    view.page().runJavaScript(source,results.append)
    until(lambda:results)
    return results[0]


def check():
    with TemporaryDirectory(dir=Path.cwd()) as tmp, patch.object(QStandardPaths,'writableLocation',return_value=tmp):
        root=Path(tmp)
        (root/'settings.json').write_text(json.dumps(dict(homepage_migrated=True,new_tab_mode='Froggo home',
            global_privacy=True,filter_auto=False,update_check=False,clear_history_exit=True,
            clear_sessions_exit=True,clear_downloads_exit=True)))
        with patch('froggo.QWebEngineProfile',side_effect=lambda name,parent:QWebEngineProfile(parent)) as factory:
            factory.PersistentPermissionsPolicy=QWebEngineProfile.PersistentPermissionsPolicy
            w=Browser()
        w.show()
        until(lambda:w.view().url().toString()==HOME)
        # Use an in-memory HTML page with a synthetic HTTPS origin and no network resources.
        fixture=QWebEngineView()
        fixture.setPage(QWebEnginePage(w.profile,fixture))
        loaded=[]
        fixture.loadFinished.connect(loaded.append)
        fixture.setHtml('<html><body>Froggo local test</body></html>',QUrl('https://site.example:8443/test?x=1'))
        until(lambda:loaded)
        assert loaded[0]
        assert js(fixture,'navigator.globalPrivacyControl') is True
        assert js(fixture,"localStorage.a='one';sessionStorage.b='two';document.cookie='fixture=yes;path=/';document.cookie")=='fixture=yes'
        until(lambda:len(w.cookie_index)==1)
        with patch.object(w,'view',return_value=fixture):
            with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.No):
                w.clear_current_site()
            assert js(fixture,'localStorage.a')=='one'
            with patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):
                w.clear_current_site()
            until(lambda:not w.cookie_index)
            assert js(fixture,'localStorage.length+sessionStorage.length')==0
            assert js(fixture,'document.cookie')==''
        assert js(fixture,"localStorage.keep='second';localStorage.keep")=='second'
        other=QWebEngineView()
        other.setPage(QWebEnginePage(w.profile,other))
        done=[]
        other.loadFinished.connect(done.append)
        other.setHtml('<body>Other origin</body>',QUrl('https://other.example/'))
        until(lambda:done)
        assert js(other,"localStorage.data='test';document.cookie='other=yes;path=/';document.cookie")=='other=yes'
        with patch.object(w,'view',return_value=fixture), patch.object(QMessageBox,'question',return_value=QMessageBox.StandardButton.Yes):
            w.clear_current_site()
        assert js(fixture,'localStorage.length')==0
        assert js(other,'localStorage.data')=='test'
        assert js(other,'document.cookie')=='other=yes'
        other.deleteLater()
        print('GPC, cancellation, site deletion and second origin isolation OK')
        page=w.view().page()
        w.active_domains={'malware_domains':frozenset({'blocked.example'})}
        with patch.object(w,'warn_site') as warning:
            for target,hard in [('https://blocked.example/',True),('https://g00gle.example/',False)]:
                allowed=page.acceptNavigationRequest(QUrl(target),QWebEnginePage.NavigationType.NavigationTypeLinkClicked,True)
                assert not allowed
                until(lambda:warning.called)
                assert warning.call_args.args[-1] is hard
                warning.reset_mock()
        request=Mock()
        request.downloadFileName.return_value='photo.jpg.exe'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(root/'photo.jpg.exe'),'')), patch.object(QMessageBox,'warning',return_value=QMessageBox.StandardButton.No):
            w.download(request)
        request.cancel.assert_called_once()
        request.accept.assert_not_called()
        assert not (root/'photo.jpg.exe').exists()
        print('Threat and lookalike warnings and download cancellation OK')
        fixture.deleteLater()
        wait(100)
        w.private_window()
        child=w.children_windows[0]
        w.config['history']=[dict(url='https://site.example/',time=1)]
        w.config['downloads']=[dict(path='test.txt')]
        w.persist_session()
        assert w.backup.exists()
        original=w.view()
        assert w.close()
        w.schedule_session()
        w.persist_session()
        wait(1200)
        assert not isValid(original) and not isValid(w)
        assert child.isVisible() and child.view().url().toString()==HOME
        config=read_private(root/'settings.json.dpapi')
        for key in ('history','downloads','session'): assert config[key]==[],key
        assert not list(root.glob('*session*.dpapi'))
        child.close()
        wait(200)
        print('Normal window disposal, private child and exit cleanup OK')


if __name__=='__main__':
    register_home_scheme()
    app=QApplication(['privacy-check'])
    app.setQuitOnLastWindowClosed(False)
    errors=[]
    def report(*args):
        errors.append(args)
        sys.__excepthook__(*args)
    sys.excepthook=report
    check()
    assert not errors
