from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtWidgets import QInputDialog,QFileDialog
from PySide6.QtCore import QUrl
from PySide6.QtGui import QImage
from froggo import Browser,QApplication,QTimer,QStandardPaths,HOME,register_home_scheme
from smoke_windows import wait
from profile_crypto import read_private


def check():
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp, patch.object(QStandardPaths,'writableLocation',return_value=tmp), patch.object(Browser,'home',return_value=HOME), patch.object(Browser,'refresh_filters'), patch.object(Browser,'check_security'):
        w=Browser()
        w.resize(850,570)
        w.show()
        wait(400)
        v=w.view()
        from PySide6.QtWebEngineCore import QWebEnginePage
        v.setPage(QWebEnginePage(w.profile,v))
        v.setHtml('<title>Testing</title><body style="height:1100px;margin:0;background:linear-gradient(red,blue)">Test</body>',QUrl('https://example.org/test'))
        wait(500)
        for fn in (w.tasks,w.search_tabs):
            QTimer.singleShot(150,lambda:QApplication.activeModalWidget().reject())
            fn()
        with patch.object(QInputDialog,'getItem',return_value=('Add login',True)), patch.object(QInputDialog,'getText',side_effect=[('user',True),('demo-password',True)]):
            w.passwords()
        f=w.data/'passwords.dpapi'
        assert b'demo-password' not in f.read_bytes() and list(read_private(f).values())==['demo-password']
        with patch.object(QInputDialog,'getItem',return_value=('Save open tabs',True)), patch.object(QInputDialog,'getText',return_value=('Sample',True)):
            w.workspaces()
        assert w.config['workspaces']['Sample']==['https://example.org/test']
        path=Path(tmp)/'test.png'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(path),'PNG')):
            w.screenshot()
        wait(1500)
        image=QImage(str(path))
        assert image.height()>=1100,(image.size(),w.last_notice)
        assert image.pixelColor(30,10).red()>200 and image.pixelColor(30,1090).blue()>200
        v.page().runJavaScript("document.body.append(document.createElement('video'))")
        wait(150)
        for fn in (w.split,w.float_tab):
            w.tabs.setCurrentWidget(v)
            fn()
            wait(300)
            assert w.pane and w.pane[1] is v and v.isVisible()
            results=[]
            v.page().runJavaScript("document.querySelector('video').matches(':popover-open')",0,results.append)
            wait(150)
            assert results==[fn==w.float_tab],results
            w.pane[0].close()
            wait(200)
            assert w.pane is None and w.tabs.indexOf(v)>=0
        results=[]
        v.page().runJavaScript("document.querySelector('video').hasAttribute('popover')",0,results.append)
        wait(150)
        assert results==[False]
        w.close()
        wait(400)
        p=Browser(private=True)
        assert not p.extensions_ui and not p.config['workspaces']
        p.close()
        wait(300)
        print('Tab tools, DPAPI, workspace, screenshot, split, float and private isolation OK')


if __name__=='__main__':
    register_home_scheme()
    app=QApplication(['desktop-check'])
    app.setQuitOnLastWindowClosed(False)
    check()
