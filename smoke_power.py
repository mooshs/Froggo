"""Desktop integration checks using local pages and a disposable project profile."""
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory
from PySide6.QtWidgets import (QDialog,QDialogButtonBox,QPlainTextEdit,QCheckBox,
    QComboBox,QListWidget,QKeySequenceEdit,QSpinBox)
from PySide6.QtGui import QKeySequence
from froggo import Browser, HOME, QApplication, QStandardPaths, register_home_scheme
from smoke_windows import wait
from power_tools import STATE, backup_data
import json,sys

def submit(d):
    title = d.windowTitle()
    if title=='Customize Froggo':
        listing=next(l for l in d.findChildren(QListWidget) if l.item(0).text()=='Back')
        listing.insertItem(0,listing.takeItem(1))
        d.findChildren(QKeySequenceEdit)[0].setKeySequence(QKeySequence('Ctrl+Alt+T'))
    elif title=='Customize Froggo home':
        d.findChild(QPlainTextEdit).setPlainText('Test | https://example.org/')
        d.findChild(QComboBox).setCurrentText('Lily pond')
        d.findChild(QCheckBox).setChecked(True)
    elif title=='Tabs and address bar':
        d.findChild(QSpinBox).setValue(1)
        d.findChildren(QCheckBox)[0].setChecked(True)
    d.findChild(QDialogButtonBox).button(QDialogButtonBox.StandardButton.Ok).click()
    return d.result()

def check():
    with TemporaryDirectory(dir=Path.cwd()) as data, patch.object(QStandardPaths,'writableLocation',return_value=data):
        base=Path(data)
        (base/'settings.json').write_text(json.dumps(dict(homepage_migrated=True,new_tab_mode='Froggo home',filter_auto=False,update_check=False)))
        from PySide6.QtWebEngineCore import QWebEngineProfile
        with patch('froggo.QWebEngineProfile',side_effect=lambda name,parent:QWebEngineProfile(parent)) as profile:
            profile.PersistentPermissionsPolicy=QWebEngineProfile.PersistentPermissionsPolicy
            w=Browser()
        w.show()
        wait(600)
        assert w.view().url().toString()==HOME
        def privacy_submit(dialog):
            for box in dialog.findChildren(QCheckBox):
                if 'Global Privacy' in box.text(): box.setChecked(True)
            dialog.findChild(QComboBox).setCurrentText('Strict')
            return 1
        with patch.object(QDialog,'exec',privacy_submit):
            w.privacy_dashboard()
        assert w.interceptor.privacy==(True,True)
        assert len(w.profile.scripts().find('froggo-gpc'))==1
        assert not (base/'settings.json').exists()
        print('Privacy dashboard, GPC and migration OK')
        def check_plus():
            wait(140)
            bar=w.tabs.tabBar()
            button=w.new_tab_button
            end=bar.x()+bar.tabRect(bar.count()-1).right()+1
            assert button.isVisible() and 0<=button.x()-end<=4,(button.geometry(),bar.geometry(),end)
            assert w.tabs.childAt(button.geometry().center()) is button
            return button.x()
        for name in ('Modern Light','Modern Dark','Classic IE'):
            w.set_theme(name)
            old=check_plus()
            assert w.toolbars['Links'].isVisible()==(name=='Classic IE')
            assert w.menuBar().isVisible()==(name=='Classic IE')
            w.populate_app_menu()
            w.new_tab_button.click()
            assert check_plus()>old
            w.close_tab(1)
            check_plus()
        w.set_theme('Modern Dark')
        w.resize(690,550)
        for i in range(9): w.new_tab(HOME)
        wait(350)
        print('Overflow',w.tabs.tabBar().geometry(),w.new_tab_button.geometry())
        assert w.new_tab_button.x()>=w.tabs.tabBar().geometry().right()+1
        assert w.new_tab_button.geometry().right()<w.tabs.width()
        while w.tabs.count()>1: w.close_tab(1)
        w.resize(1150,750)
        w.set_theme('Classic IE')
        check_plus()
        print('Plus position, overflow and classic toolbar restoration OK')
        w.populate_app_menu()
        with patch.object(QDialog,'exec',submit):
            w.tab_options()
            w.customize()
            w.home_options()
        wait(500)
        assert w.config['wallpaper']=='Lily pond'
        assert w.config['shortcuts']['New tab']=='Ctrl+Alt+T'
        assert w.toolbars['Standard Buttons'].actions()[0].text()=='Forward'
        assert w.side.isVisible() and not w.tabs.tabBar().isVisible()
        w.reader()
        wait(400)
        assert any(d.windowTitle()=='Reader' and 'Test' in d.findChild(QPlainTextEdit).toPlainText() for d in w.findChildren(QDialog))
        print('Reader, local shortcuts, vertical tabs, toolbar order and key binding OK')
        first=w.view()
        second=w.new_tab(HOME)
        wait(500)
        w.toggle_pin(second)
        second.page().setAudioMuted(True)
        w.close_tab(0)
        assert w.tabs.count()==2 and w.tabs.widget(0) is second and w.rows.count()==2
        first.idle_since=0
        w.sleep_idle()
        print('Background state:',first.page().lifecycleState(),first.page().recommendedState())
        assert first.page().lifecycleState()==STATE.Frozen
        w.rows.setCurrentRow(1)
        assert w.view() is first and first.page().lifecycleState()==STATE.Active
        w.config['bookmarks']=[dict(url='https://example.org/',title='Sample')]
        w.address.setFocus()
        w.address.clear()
        from PySide6.QtTest import QTest
        QTest.keyClicks(w.address,'samp')
        wait(150)
        assert w.matches.stringList()==['https://example.org/']
        assert w.complete.popup().isVisible()
        w.complete.popup().hide()
        w.persist_session()
        saved,index=backup_data(w.backup)
        assert saved[0]['pinned'] and saved[0]['muted'] and index==1
        assert w.marker.exists()
        w.close()
        wait(100)
        assert not w.marker.exists()
        print('Pin, mute, wake and session storage OK')
        for i in range(w.tabs.count()): w.tabs.widget(i).deleteLater()
        w.deleteLater()
        wait(300)
        # Simulate an unclean shutdown with a stale primary session.
        (base/'session-open').write_text('open')
        from profile_crypto import read_private, write_private
        assert not (base/'settings.json').exists()
        config=read_private(base/'settings.json.dpapi')
        config['session']=[dict(url=HOME,group='stale')]
        write_private(base/'settings.json.dpapi',config)
        with patch('froggo.QWebEngineProfile',side_effect=lambda name,parent:QWebEngineProfile(parent)) as profile:
            profile.PersistentPermissionsPolicy=QWebEngineProfile.PersistentPermissionsPolicy
            restored=Browser()
        restored.show()
        wait(500)
        assert restored.unclean and restored.tabs.count()==2
        assert restored.tabs.widget(0).pinned and restored.tabs.widget(0).page().isAudioMuted()
        assert restored.tabs.currentIndex()==1
        assert restored.previous.exists()
        assert restored.side.isVisible()
        restored.config['restore_session']=False
        restored.close()
        assert not restored.backup.exists() and not restored.previous.exists()
        for i in range(restored.tabs.count()): restored.tabs.widget(i).deleteLater()
        restored.deleteLater()
        wait(300)
        print('Autocomplete, simulated crash recovery, flags and cleanup OK')

if __name__=='__main__':
    register_home_scheme()
    app=QApplication(['power-smoke'])
    app.setOrganizationName('FroggoSmoke')
    app.setApplicationName('FroggoSmoke')
    app.setQuitOnLastWindowClosed(False)
    failures=[]
    def report(*args):
        failures.append(args)
        sys.__excepthook__(*args)
    sys.excepthook=report
    check()
    assert not failures
