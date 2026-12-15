"""Local fixtures only, with fake credentials and no external translation request."""
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
import wave
from PySide6.QtWidgets import QInputDialog,QFileDialog,QLineEdit,QListWidget,QDialog
from PySide6.QtCore import QUrl,QPoint,Qt,QEvent
from PySide6.QtGui import QImage,QColor,QHelpEvent
from PySide6.QtWebEngineCore import QWebEnginePage
from froggo import Browser,QApplication,QTimer,QStandardPaths,HOME,register_home_scheme
from smoke_privacy import js,until,wait
from profile_crypto import read_private,write_private
from annotations import annotate,Canvas


def check():
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp, patch.object(QStandardPaths,'writableLocation',return_value=tmp), patch.object(Browser,'home',return_value=HOME), patch.object(Browser,'refresh_filters'), patch.object(Browser,'check_security'):
        root=Path(tmp)
        w=Browser()
        w.show()
        wait(400)
        w.config.update(home_date=True,home_stats=True,home_pet=True,reject_cookies=True,tab_previews=True)
        w.config['frog_pet']['fed']=1
        w.apply_privacy()
        v=w.view()
        v.reload()
        wait(600)
        assert 'Food 0%' in js(v,'document.body.innerText')
        js(v,"document.querySelector('a[href*=feed]').click()")
        wait(500)
        assert 'Food 100%' in js(v,'document.body.innerText')
        def palette():
            dialog=QApplication.activeModalWidget()
            dialog.findChild(QLineEdit).setText('container')
            assert dialog.findChild(QListWidget).count()==1
            dialog.reject()
        QTimer.singleShot(100,palette)
        w.palette_search()
        print('Pet and palette OK')
        v.setPage(QWebEnginePage(w.profile,v))
        ready=[]
        v.loadFinished.connect(ready.append)
        v.setHtml("""<title>Form</title><body>
          <div id="onetrust-banner-sdk"><button id="onetrust-reject-all-handler"
          onclick="this.textContent='Rejected'">Reject all</button></div>
          <button onclick="this.textContent='Wrong'">Accept all</button>
          <form method="post"><input type="text"><input type="password"></form></body>""",
          QUrl('https://site.example/login'))
        until(lambda:ready)
        wait(900)
        assert js(v,"document.querySelector('button').innerText")=='Rejected'
        assert js(v,"document.querySelectorAll('button')[1].innerText")=='Accept all'
        write_private(w.data/'passwords.dpapi',{'https://site.example  /  demo':'fixture-only'})
        def fill():
            with patch.object(QInputDialog,'getItem',side_effect=[('Fill login',True),('demo',True)]):
                w.passwords()
            wait(250)
        js(v,"document.forms[0].action='https://other.example/'")
        fill()
        assert not js(v,"document.querySelector('input[type=password]').value")
        js(v,"document.forms[0].action='/login'")
        fill()
        assert js(v,"document.querySelector('input[type=password]').value")=='fixture-only'
        print('Banner and login checks OK')
        with patch.object(w,'isActiveWindow',return_value=True):
            w.snapshot_tab()
        assert v.preview.width()<=264
        pos=w.strip.tabRect(0).center()
        event=QHelpEvent(QEvent.ToolTip,pos,w.strip.mapToGlobal(pos))
        assert w.preview_event(w.strip,event)
        img=QImage(100,100,QImage.Format_RGB32)
        img.fill(Qt.white)
        def markup():
            d=QApplication.activeModalWidget()
            canvas=d.findChild(Canvas)
            canvas.shapes.append(('Cover',QPoint(0,0),QPoint(20,20),QColor('red')))
            d.accept()
        QTimer.singleShot(100,markup)
        assert annotate(w,img)
        assert img.pixelColor(10,10)==QColor(Qt.black) and img.pixelColor(50,50)==QColor(Qt.white)
        out=root/'export.dpapi'
        with patch.object(QFileDialog,'getSaveFileName',return_value=(str(out),'DPAPI')),patch.object(w,'base_data',root/'isolated'):
            w.export_preferences()
        assert read_private(out)['format']=='froggo-preferences-1'
        f=root/'tone.wav'
        with wave.open(str(f),'wb') as audio:
            audio.setparams((1,1,8000,0,'NONE','NONE'))
            audio.writeframes(bytes([128])*800)
        with patch.object(QInputDialog,'getItem',return_value=('Choose WAV',True)),patch.object(QFileDialog,'getOpenFileName',return_value=(str(f),'WAV')):
            w.startup_options()
        with patch.object(w.sounds,'_play_file') as play:
            w.play_startup()
            play.assert_called_once()
        w.config['tracker_sounds']=True
        with patch.object(w,'play_scientist') as react:
            w.interceptor.tracker_count+=1
            w.tracker_feedback()
            w.tracker_feedback()
            react.assert_called_once_with('tracker')
        w.close()
        wait(400)
        print('Preview, annotation, export and sound checks OK')


if __name__=='__main__':
    register_home_scheme()
    app=QApplication(['features-check'])
    app.setQuitOnLastWindowClosed(False)
    errors=[]
    def report(*args):
        errors.append(args)
        sys.__excepthook__(*args)
        if QApplication.activeModalWidget():
            QApplication.activeModalWidget().reject()
    sys.excepthook=report
    check()
    assert not errors
