"""Run with the project Python. No network, browser profile or real downloads."""
from unittest.mock import Mock, patch
from PySide6.QtWidgets import QApplication, QWidget, QDialog, QListWidget, QPushButton
from PySide6.QtCore import QTimer
from browser_features import BrowserFeatures

class Host(QWidget, BrowserFeatures):
    pass

def check():
    host = Host()
    a, b, c = [dict(path=name, state='DownloadInProgress') for name in ('a','b','c')]
    stale = dict(path='old', state='DownloadInProgress', paused=True)
    host.config = {'downloads':[a, stale]}
    host.download_jobs = {id(item):Mock() for item in (a,b,c)}
    def exercise(dialog):
        listing = dialog.findChild(QListWidget)
        buttons = {btn.text():btn for btn in dialog.findChildren(QPushButton)}
        assert 'Interrupted' in listing.item(1).text()
        listing.setCurrentRow(0)
        host.config['downloads'].insert(0,b)
        buttons['Cancel'].click()
        host.download_jobs[id(a)].cancel.assert_called_once()
        host.download_jobs[id(b)].cancel.assert_not_called()
        assert listing.currentRow() == 1
        host.config['downloads'].insert(0,c)
        dialog.findChild(QTimer).timeout.emit()
        assert listing.currentRow() == 2
        host.download_jobs[id(a)].isPaused.return_value = False
        buttons['Pause / resume'].click()
        host.download_jobs[id(a)].pause.assert_called_once()
    with patch.object(QDialog,'exec',exercise):
        host.download_manager()
    assert not host.findChild(QTimer).isActive()
    print('Download selection, pause, cancel, stale state and timer checks passed.')

if __name__ == '__main__':
    app = QApplication(['download-check', '-platform', 'offscreen'])
    check()
