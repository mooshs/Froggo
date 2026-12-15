"""Container isolation test using the same synthetic HTTPS origin throughout."""
from tempfile import TemporaryDirectory
from unittest.mock import patch
from PySide6.QtCore import QStandardPaths, QUrl
from PySide6.QtWidgets import QApplication
from PySide6.QtWebEngineCore import QWebEnginePage
from froggo import Browser, HOME, register_home_scheme
from smoke_privacy import js, until, wait


def fixture(w,name):
    v=w.new_tab(container=name)
    v.setPage(QWebEnginePage(w.tab_profile(v),v))
    ready=[]
    v.loadFinished.connect(ready.append)
    v.setHtml('<title>Container</title>',QUrl('https://site.example/test'))
    until(lambda:ready)
    assert ready[0]
    return v


def check():
    with TemporaryDirectory(ignore_cleanup_errors=True) as tmp, patch.object(QStandardPaths,'writableLocation',return_value=tmp), patch.object(Browser,'home',return_value=HOME), patch.object(Browser,'refresh_filters'), patch.object(Browser,'check_security'):
        w=Browser()
        w.show()
        w.config['shortcuts']={'New tab':'Ctrl+Alt+N'}
        w.apply_keys()
        assert w.key_actions['New tab'][0].shortcut().toString()=='Ctrl+Alt+N'
        assert w.key_actions['New container tab'][0].shortcut().isEmpty()
        w.config['shortcuts']={}
        w.apply_keys()
        assert w.key_actions['New container tab'][0].shortcut().toString()=='Ctrl+Alt+N'
        w.config['global_privacy']=True
        w.apply_privacy()
        a=fixture(w,'Work')
        js(a,"localStorage.login='work';document.cookie='login=work; Secure; Max-Age=3600'")
        b=fixture(w,'Gaming')
        js(b,"localStorage.login='game';document.cookie='login=game; Secure'")
        c=fixture(w,'')
        d=fixture(w,'Work')
        assert js(d,'navigator.globalPrivacyControl') is True
        assert js(d,'document.cookie')=='login=work' and js(d,'localStorage.login')=='work'
        assert js(b,'document.cookie')=='login=game' and js(b,'localStorage.login')=='game'
        assert not js(c,'document.cookie') and not js(c,'localStorage.login')
        t=w.new_tab(HOME,container='Work')
        until(lambda:t.url().toString()==HOME)
        popup=t.page().createWindow(QWebEnginePage.WebWindowType.WebBrowserTab)
        assert popup.parent().container=='Work'
        w.close_tab(w.tabs.currentIndex())
        w.close_tab(w.tabs.indexOf(t))
        w.reopen_closed()
        assert w.view().container=='Work' and w.container_badge.isVisible()
        for i in reversed(range(w.tabs.count())):
            if w.tabs.widget(i) in (a,b,c,d):
                w.close_tab(i)
        wait(500)
        from shiboken6 import isValid
        assert all(isValid(p) for p in w.contexts.values())
        assert w.contexts['Work'].cookieStore()
        w.persist_session()
        assert any(x.get('container')=='Work' for x in w.config['session'])
        w.close()
        wait(700)
        w=Browser()
        w.show()
        wait(400)
        assert any(w.tabs.widget(i).container=='Work' for i in range(w.tabs.count()))
        assert js(fixture(w,'Work'),'localStorage.login')=='work'
        w.close()
        wait(500)
        w=Browser(private=True)
        w.show()
        v=fixture(w,'Work')
        assert w.tab_profile(v).isOffTheRecord() and not js(v,'localStorage.login')
        w.close()
        wait(500)
        print('Container storage, cookies, GPC, popup, reopen, restart, private isolation OK')


if __name__=='__main__':
    register_home_scheme()
    app=QApplication(['containers-check'])
    app.setQuitOnLastWindowClosed(False)
    check()
