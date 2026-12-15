"""Run on Windows with the project's Qt environment."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from zipfile import ZipFile
from froggo import Browser, QApplication, QStandardPaths, HOME, register_home_scheme, QTimer
from smoke_windows import wait
from PySide6.QtWidgets import QMessageBox
from PySide6.QtWebEngineWidgets import QWebEngineView

def check():
    with patch.object(Browser,'check_security'), patch.object(Browser,'refresh_filters'), TemporaryDirectory(dir=Path.cwd(),ignore_cleanup_errors=True) as data, patch.object(QStandardPaths,'writableLocation',return_value=data), patch.object(Browser,'home',return_value=HOME):
        w=Browser()
        w.show()
        wait(500)
        ui=w.extensions_ui
        assert not ui.items
        src=Path(data)/'demo.zip'
        with ZipFile(src,'w') as z:
            z.writestr('manifest.json','{"manifest_version":3,"name":"Froggo test","version":"1.0","action":{"default_popup":"demo.html"},"permissions":["storage"],"options_ui":{"page":"prefs.html"}}')
            z.writestr('demo.html','<title>Demo</title><script src="demo.js"></script>')
            z.writestr('prefs.html','<title>Options</title><script src="prefs.js"></script>')
            z.writestr('prefs.js','chrome.storage.local.set({demo:"saved"}).then(()=>chrome.storage.local.get("demo")).then(x=>document.title=x.demo)')
            z.writestr('demo.js','document.title=chrome.runtime.getManifest().name')
        with patch.object(ui,'approve',return_value=False):
            ui.install(src)
        assert not ui.pending and not ui.items
        with patch.object(ui,'approve',return_value=True):
            ui.install(src)
        wait(1200)
        print(ui.status.text())
        assert ui.current() and ui.current().name()=='Froggo test'
        if not ui.current().isEnabled():
            ui.switch()
            wait(400)
        assert ui.current().isEnabled() and ui.pin.isEnabled()
        ui.pin_action()
        assert ui.pins
        titles=[]
        def inspect():
            dialog=QApplication.activeModalWidget()
            titles.append(dialog.findChild(QWebEngineView).title())
            dialog.reject()
        QTimer.singleShot(1200,inspect)
        ui.pins[0].trigger()
        assert titles==['Froggo test'],titles
        assert ui.options.isEnabled()
        QTimer.singleShot(1200,inspect)
        ui.open_options()
        assert titles[-1]=='saved',titles
        w.new_tab(HOME,container='Work')
        assert not ui.pins[0].isVisible()
        w.close_tab(w.tabs.currentIndex())
        assert ui.pins[0].isVisible()
        w.close()
        wait(500)
        w=Browser()
        w.show()
        wait(900)
        ui=w.extensions_ui
        assert ui.pins
        assert ui.current() and ui.current().isEnabled() and ui.pins
        ui.switch()
        wait(400)
        assert not ui.current().isEnabled() and not ui.pins
        with patch.object(QMessageBox,'question',return_value=QMessageBox.Yes):
            ui.uninstall()
        wait(500)
        assert not ui.items and not ui.pending
        folder=Path(data)/'demo'
        with ZipFile(src) as z:
            z.extractall(folder)
        with patch.object(ui,'approve',return_value=True):
            ui.install(folder)
        wait(700)
        assert ui.current() and not ui.current().isEnabled()
        ui.switch()
        wait(400)
        assert ui.current().isEnabled()
        script=Path(ui.current().path())/'demo.js'
        w.close()
        wait(500)
        script.write_text('document.title="Changed"')
        w=Browser()
        w.show()
        wait(800)
        ui=w.extensions_ui
        assert ui.current() and not ui.current().isEnabled()
        assert 'changed' in ui.status.text()
        w.close()
        wait(300)
        print('Extension lifecycle OK')

if __name__=='__main__':
    register_home_scheme()
    app=QApplication(['extensions-check'])
    app.setQuitOnLastWindowClosed(False)
    check()
