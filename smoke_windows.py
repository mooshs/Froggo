"""Run directly on a desktop with Qt WebEngine. Uses only the local home page."""
from unittest.mock import patch
from tempfile import TemporaryDirectory
import json
from shiboken6 import isValid
from froggo import (Browser, QApplication, QTimer, QStandardPaths, HOME,
                    register_home_scheme, VIDEO_DIAGNOSTICS, PALETTES)
from PySide6.QtCore import QEventLoop
from PySide6.QtWidgets import QMessageBox

def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()

def check():
    with TemporaryDirectory() as data, patch.object(QStandardPaths, 'writableLocation', return_value=data), patch.object(Browser, 'home', return_value=HOME):
        opener = Browser(private=True)
        opener.show()
        opener.private_window()
        child = opener.children_windows[0]
        profile = child.profile
        view = child.view()
        assert profile.isOffTheRecord()
        result = []
        wait(1000)
        assert view.url().toString() == HOME
        view.page().runJavaScript(VIDEO_DIAGNOSTICS, result.append)
        for _ in range(50):
            if result: break
            wait(100)
        print(json.loads(result[0])['mediaSource'], flush=True)
        for theme in PALETTES:
            child.set_theme(theme)
        child.new_tab(HOME)
        child.close_tab(1)
        assert child.tabs.count() == 1
        child.download_jobs['fixture'] = object()
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.No):
            assert not child.close()
        wait(100)
        assert child.isVisible() and child.youtube_timer.isActive() and isValid(view)
        child.download_jobs.clear()
        assert child.close()
        wait(300)
        print('Retained windows, live view, live profile:', len(opener.children_windows), isValid(view), isValid(profile), flush=True)
        assert not opener.children_windows and not isValid(view) and not isValid(profile)
        assert isValid(opener.view())
        opener.close()
        wait(300)

if __name__ == '__main__':
    register_home_scheme()
    app = QApplication(['froggo-smoke'])
    app.setQuitOnLastWindowClosed(False)
    app.setStyle('Fusion')
    check()
