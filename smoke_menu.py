"""Windows interaction and geometry checks for the hamburger panel."""
import sys
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
from PySide6.QtCore import Qt, QRect, QStandardPaths
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication
from froggo import Browser, HOME, register_home_scheme
from smoke_windows import wait
from themes import PALETTES


def check():
    with TemporaryDirectory(dir=Path.cwd()) as tmp, patch.object(QStandardPaths,'writableLocation',return_value=tmp), patch.object(Browser,'home',return_value=HOME):
        w=Browser(private=True)
        w.show()
        wait(350)
        m=w.app_menu
        def bounded():
            wait(60)
            assert m.isVisible()
            bounds=QRect(w.mapToGlobal(w.rect().topLeft()),w.size())
            panel=QRect(m.mapToGlobal(m.rect().topLeft()),m.size())
            assert bounds.contains(panel),(bounds,panel)
            assert m.screen().availableGeometry().contains(panel)
        def click(label):
            matches=m.rows.findItems(label,Qt.MatchFlag.MatchExactly)
            assert matches,label
            item=matches[0]
            m.rows.scrollToItem(item)
            wait(40)
            QTest.mouseClick(m.rows.viewport(),Qt.MouseButton.LeftButton,pos=m.rows.visualItemRect(item).center())
            wait(50)
        def open_panel():
            QTest.mouseClick(w.app_menu_button,Qt.MouseButton.LeftButton)
            bounded()
            assert m.rows.count()==11
        for theme in PALETTES:
            w.set_theme(theme)
            w.resize(820,560)
            wait(60)
            if theme in ('Modern Dark','Modern Light'):
                strip=w.tabs.grab().toImage()
                scale=strip.devicePixelRatio()
                colors={strip.pixel(x,y) for x in (strip.width()//2,strip.width()-int(12*scale))
                        for y in range(int((w.tabs.tabBar().height()-2)*scale))}
                assert len(colors)==1,(theme,colors)
            open_panel()
            if theme=='Modern Dark' and '--capture' in sys.argv:
                m.grab().save('menu-preview.png')
            QTest.keyClick(m.rows,Qt.Key.Key_Escape)
            assert not m.isVisible()
        w.set_theme('Modern Dark')
        w.resize(720,320)
        wait(80)
        open_panel()
        assert m.rows.verticalScrollBar().maximum()>0
        w.resize(800,550)
        bounded()
        assert m.rows.verticalScrollBar().maximum()==0
        QTest.mouseClick(w.address,Qt.MouseButton.LeftButton)
        assert not m.isVisible()
        w.resize(720,320)
        wait(80)
        open_panel()
        click('More tools')
        bounded()
        click('All menus')
        click('Tools')
        bounded()
        QTest.keyClick(m.rows,Qt.Key.Key_End)
        wait(50)
        assert m.rows.currentRow()==m.rows.count()-1
        for _ in range(3):
            QTest.keyClick(m.rows,Qt.Key.Key_Left)
        assert not m.stack
        click('Customize')
        click('Themes')
        bounded()
        click('Modern Light')
        assert w.config['theme']=='Modern Light'
        w.config['bookmarks']=[dict(title='Bookmark '+str(i),url='https://example.org/',folder='') for i in range(120)]
        open_panel()
        click('Bookmarks')
        bounded()
        assert m.rows.count()>=120 and m.rows.verticalScrollBar().maximum()>0
        QTest.mouseClick(m.back,Qt.MouseButton.LeftButton)
        click('New tab')
        assert w.tabs.count()==2 and not m.isVisible()
        w.config.update(new_tab_mode='Google homepage',fast_new_tabs=True)
        QTest.mouseClick(w.new_tab_button,Qt.MouseButton.LeftButton)
        assert w.tabs.count()==3 and w.address.hasFocus()
        QTest.keyClicks(w.address,'first words')
        wait(450)
        assert w.view().url().toString()==HOME and w.address.text()=='first words',w.address.text()
        w.tabs.setCurrentIndex(0)
        assert w.address.text()!='first words'
        w.key_actions['New tab'][0].trigger()
        wait(350)
        assert w.address.hasFocus() and not w.address.text(), w.address.text()
        print('11 themes, compact height, nested navigation, scrolling, shortcuts and new tab OK')
        w.close()
        wait(200)


if __name__=='__main__':
    register_home_scheme()
    app=QApplication(['menu-check'])
    app.setQuitOnLastWindowClosed(False)
    errors=[]
    def report(*args):
        errors.append(args)
        sys.__excepthook__(*args)
    sys.excepthook=report
    check()
    assert not errors
