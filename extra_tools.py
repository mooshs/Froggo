"""Optional desktop tools for Froggo."""
import ctypes
import re
from PySide6.QtCore import QEvent, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import (QColorDialog, QComboBox, QDialog,
    QDialogButtonBox, QDockWidget, QFileDialog, QFormLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton, QVBoxLayout)
from shiboken6 import isValid
from profile_crypto import read_private, write_private
from themes import stylesheet, PALETTES

# Use the top layer in the isolated application world. Keep the live video
# element in its original document, including its playback state.
FOCUS_VIDEO = """(() => {
 const videos = [...document.querySelectorAll('video')].filter(v =>
   v.clientWidth && v.clientHeight && !v.disablePictureInPicture && !v.hasAttribute('popover'));
 const score = v => (!v.paused ? 1e9 : 0) + v.clientWidth * v.clientHeight;
 const v = videos.sort((a,b) => score(b)-score(a))[0];
 if (!v || !v.showPopover) return false;
 const props = {width:'100vw',height:'100vh','max-width':'none','max-height':'none',
   position:'fixed',inset:'0',margin:'0',border:'none',padding:'0',background:'black',
   'object-fit':'contain',transform:'none'};
 const old = Object.keys(props).map(k => [k,v.style.getPropertyValue(k),v.style.getPropertyPriority(k)]);
 const controls = v.controls;
 window.froggoRestoreVideo = () => {
   if (v.matches(':popover-open')) v.hidePopover();
   v.removeAttribute('popover');
   v.controls = controls;
   old.forEach(([k,val,p]) => v.style.setProperty(k,val,p));
   delete window.froggoRestoreVideo;
 };
 try {
   v.popover = 'manual';
   v.showPopover();
   v.controls = true;
   Object.entries(props).forEach(([k,val]) => v.style.setProperty(k,val,'important'));
   return true;
 } catch (_) { window.froggoRestoreVideo(); return false; }
})()"""

COMMANDS = ('Off','Back','Forward','Reload','New tab','Close tab','Search tabs')


def memory(pid):
    if not pid:
        return '-'
    kernel = ctypes.WinDLL('kernel32')
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = kernel.OpenProcess(0x1000 | 0x10,False,pid)
    if not handle:
        return '-'
    try:
        counters = (ctypes.c_size_t * 9)()
        size = ctypes.sizeof(counters)
        if ctypes.WinDLL('psapi').GetProcessMemoryInfo(ctypes.c_void_p(handle),counters,size):
            return f'{counters[2]//1048576} MB'
        return '-'
    finally:
        kernel.CloseHandle(ctypes.c_void_p(handle))


def chrome(config):
    css = stylesheet(config['theme'])
    colors = config['custom_colors'].get(config['theme'],{})
    if isinstance(colors,dict):
        for label, selector, prop in [('Toolbar','QToolBar','background'),
                                     ('Selected tab','QTabBar::tab:selected','background'),
                                     ('Tab text','QTabBar::tab:selected','color'),
                                     ('Address','QLineEdit#addressBar','background'),
                                     ('Address text','QLineEdit#addressBar','color')]:
            value = colors.get(label)
            if isinstance(value,str) and re.fullmatch('#[a-fA-F0-9]{6}',value):
                css += f'\n{selector} {{{prop}:{value};}}'
    return css


class DesktopTools:
    pane = None
    gesture_start = None
    capturing = False

    def more_commands(self):
        return [('Search tabs',self.search_tabs),('Task manager',self.tasks),
                ('Workspaces',self.workspaces),('Split view',self.split),
                ('Picture in picture',self.float_tab),('Full-page screenshot',self.screenshot),
                ('Passwords',self.passwords),('Theme editor',self.theme_editor),
                ('Mouse gestures',self.gestures)]

    def search_tabs(self):
        self.tab_list(False)

    def tasks(self):
        self.tab_list(True)

    def tab_list(self, tasks):
        d = QDialog(self)
        d.setWindowTitle('Task manager' if tasks else 'Search tabs')
        d.resize(670,420)
        layout = QVBoxLayout(d)
        search = QLineEdit(placeholderText='Filter by title or URL')
        layout.addWidget(search)
        if tasks:
            layout.addWidget(QLabel('Renderer PID and working set. Tabs can share one process.'))
        rows = QListWidget()
        layout.addWidget(rows)
        views = []
        def selected():
            i = rows.currentRow()
            return views[i] if 0 <= i < len(views) and isValid(views[i]) else None
        def fill():
            old = selected()
            views.clear()
            rows.clear()
            for i in range(self.tabs.count()):
                v = self.tabs.widget(i)
                label = ('['+v.container+'] ' if v.container else '')+(v.title() or 'New tab')+'   '+v.url().toDisplayString()
                if search.text().casefold() not in label.casefold():
                    continue
                if tasks:
                    pid = v.page().renderProcessPid()
                    label = f'{pid}   {memory(pid)}   {v.page().lifecycleState().name}   '+label
                rows.addItem(label)
                views.append(v)
            rows.setCurrentRow(views.index(old) if old in views else 0)
        def activate():
            if selected():
                self.tabs.setCurrentWidget(selected())
                d.accept()
        def close():
            if selected():
                self.close_tab(self.tabs.indexOf(selected()))
                fill()
        search.textChanged.connect(fill)
        search.returnPressed.connect(activate)
        rows.itemActivated.connect(activate)
        if tasks:
            timer = QTimer(d)
            timer.timeout.connect(fill)
            timer.start(2000)
            b = QPushButton('Close selected tab',autoDefault=False)
            b.clicked.connect(close)
            layout.addWidget(b)
        fill()
        d.exec()
        d.deleteLater()

    def workspaces(self):
        spaces = self.config['workspaces']
        action,ok = QInputDialog.getItem(self,'Workspaces','Private workspaces last until close.' if self.private else
            'Snapshots contain web addresses only and open in additional tabs.',
            ['Save open tabs','Open workspace','Delete workspace'],0,False)
        if not ok:
            return
        if action=='Save open tabs':
            name,ok = QInputDialog.getText(self,'Save workspace','Name')
            name = name.strip()
            if not ok or not name:
                return
            if name in spaces and QMessageBox.question(self,'Replace workspace','Overwrite this snapshot?',
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                return
            views = [self.tabs.widget(i) for i in range(self.tabs.count())]
            if self.pane:
                views.insert(self.pane[2],self.pane[1])
            spaces[name] = [dict(url=v.url().toString(),container=v.container) if v.container else v.url().toString()
                            for v in views if v.url().scheme() in ('http','https') and not v.url().userInfo()]
        else:
            if not spaces:
                self.notify('Save a workspace first.',4000)
                return
            name,ok = QInputDialog.getItem(self,'Workspaces','Name',sorted(spaces),0,False)
            if not ok:
                return
            if action=='Open workspace':
                from browser_data import valid_container
                for item in spaces[name]:
                    if isinstance(item,dict) and valid_container(item.get('container')):
                        url,container=item.get('url'),item['container']
                    elif isinstance(item,str):
                        url,container=item,''
                    else:
                        continue
                    if isinstance(url,str) and QUrl(url).scheme() in ('http','https'):
                        self.new_tab(url,container=container)
                return
            if QMessageBox.question(self,'Delete workspace','Delete the selected snapshot?',
                    QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                return
            del spaces[name]
        self.save()

    def split(self):
        self.detach(False)

    def float_tab(self):
        self.detach(True)

    def detach(self, floating):
        if self.pane:
            self.restore_pane()
            return
        v = self.view()
        if v.pinned:
            self.notify('Unpin the tab first.',4000)
            return
        if self.tabs.count()==1:
            self.new_tab(self.home())
        i = self.tabs.indexOf(v)
        dock = QDockWidget(self)
        dock.setFeatures(QDockWidget.DockWidgetFeature.DockWidgetClosable)
        self.pane = (dock,v,i)
        self.tabs.removeTab(i)
        dock.setWidget(v)
        dock.setWindowTitle(v.url().host() or 'Froggo')
        v.urlChanged.connect(lambda url: dock.setWindowTitle(url.host() or 'Froggo') if isValid(dock) else None)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea,dock)
        if floating:
            dock.setFloating(True)
            dock.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint,True)
            dock.resize(520,340)
            def focused(ok):
                if isValid(self) and self.pane and self.pane[0] is dock and not ok:
                    self.notify('No eligible video found. Floating the entire tab.',4000)
            v.page().runJavaScript(FOCUS_VIDEO,1,focused)
        else:
            self.resizeDocks([dock],[self.width()//2],Qt.Orientation.Horizontal)
        dock.show()
        v.show()
        self.refresh_rows()

    def restore_pane(self):
        if self.pane:
            dock,v,i = self.pane
            self.pane = None
            if dock.isFloating():
                v.page().runJavaScript('window.froggoRestoreVideo?.()',1)
            v.setParent(self.tabs)
            self.tabs.insertTab(i,v,v.icon(),v.title())
            self.removeDockWidget(dock)
            dock.deleteLater()
            self.refresh_rows()

    def desktop_event(self,obj,event):
        kind = event.type()
        if self.pane and obj is self.pane[0] and kind==QEvent.Type.Close:
            self.restore_pane()
            return True
        if kind not in (QEvent.Type.MouseButtonPress,QEvent.Type.MouseButtonRelease):
            return False
        if not self.config['gestures'] or event.button()!=Qt.MouseButton.RightButton:
            return False
        v = self.view()
        if not v or not (obj is v or (obj.isWidgetType() and v.isAncestorOf(obj))):
            self.gesture_start = None
            return False
        if kind==QEvent.Type.MouseButtonPress:
            self.gesture_start = event.globalPosition()
        elif self.gesture_start is not None:
            delta = event.globalPosition()-self.gesture_start
            self.gesture_start = None
            x,y = delta.x(),delta.y()
            if max(abs(x),abs(y))>=60:
                direction = ('Left' if x<0 else 'Right') if abs(x)>abs(y) else ('Up' if y<0 else 'Down')
                action = self.config['gestures'].get(direction)
                fn = {'Back':v.back,'Forward':v.forward,'Reload':v.reload,
                      'New tab':lambda:self.new_tab(self.home()),'Search tabs':self.search_tabs,
                      'Close tab':lambda:self.close_tab(self.tabs.indexOf(v))}.get(action)
                if fn:
                    QTimer.singleShot(0,fn)
                    return True
        return False

    def gestures(self):
        d = QDialog(self)
        d.setWindowTitle('Right-button gestures')
        layout = QFormLayout(d)
        layout.addRow(QLabel('Hold right-click and drag at least 60 pixels.'))
        fields = {}
        for k in ('Left','Right','Up','Down'):
            box = QComboBox()
            box.addItems(COMMANDS)
            box.setCurrentText(self.config['gestures'].get(k,'Off'))
            fields[k] = box
            layout.addRow(k,box)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
        buttons.accepted.connect(d.accept)
        buttons.rejected.connect(d.reject)
        layout.addRow(buttons)
        if d.exec():
            self.config['gestures'] = {k:b.currentText() for k,b in fields.items() if b.currentIndex()>0}
            self.save()
        d.deleteLater()

    def theme_editor(self):
        name = self.config['theme']
        key,ok = QInputDialog.getItem(self,'Theme editor',name,
            ['Toolbar','Selected tab','Tab text','Address','Address text','Reset colors'],0,False)
        if not ok:
            return
        colors = self.config['custom_colors'].setdefault(name,{})
        if key=='Reset colors':
            colors.clear()
        else:
            color = QColorDialog.getColor(QColor(colors.get(key,PALETTES[name][1])),self,key)
            if not color.isValid():
                return
            colors[key] = color.name()
        self.set_theme(name)

    def passwords(self):
        if self.private:
            self.notify('Passwords are unavailable in private windows.',4000)
            return
        path = self.data/'passwords.dpapi'
        try:
            entries = read_private(path) if path.exists() else {}
            from froggo_tools import generate_password
            from power_tools import origin as site_origin
            import json
            action,ok = QInputDialog.getItem(self,'Passwords','Windows account encryption. Fill only on request.',
                ['Fill login','Add login','Generate and save','Show password','Delete login'],0,False)
            if not ok:
                return
            if action in ('Add login','Generate and save','Fill login'):
                view=self.view()
                url = view.url()
                if not site_origin(url):
                    self.notify('Open the HTTPS site first.',4000)
                    return
                origin = QUrl()
                origin.setScheme('https')
                origin.setHost(url.host())
                origin.setPort(url.port())
                site = bytes(origin.toEncoded()).decode()
                if action=='Fill login':
                    from froggo_tools import FILL
                    prefix=site+'  /  '
                    users=[key[len(prefix):] for key in entries if key.startswith(prefix)]
                    if not users:
                        self.notify('No saved logins for this exact site.',4000)
                        return
                    user,ok=QInputDialog.getItem(self,'Fill login',site+'  /  '+(view.container or 'Default')+
                        '\nThis page will be able to read your login. Choose an account.',users,0,False)
                    if not ok or self.view() is not view or view.url()!=url:
                        return
                    payload=json.dumps([site_origin(url),user,entries[prefix+user]])
                    view.page().runJavaScript('('+FILL+')('+payload+')',1,
                        lambda result:self.notify('Login filled. Review before submitting.' if result else
                            'No eligible same-site login form found.',5000) if isValid(self) else None)
                    return
                user,ok = QInputDialog.getText(self,'Add login',site+'  /  Username')
                if not ok or not user:
                    return
                key = site+'  /  '+user
                if key in entries and QMessageBox.question(self,'Replace login','Replace saved password?',
                        QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                    return
                if action=='Generate and save':
                    secret,ok=QInputDialog.getText(self,'Generated password','Review and save this generated password',
                        QLineEdit.Normal,generate_password())
                else:
                    secret,ok = QInputDialog.getText(self,'Add login','Password',QLineEdit.Password)
                if not ok or not secret:
                    return
                entries[key] = secret
            else:
                if not entries:
                    self.notify('No saved passwords.',4000)
                    return
                key,ok = QInputDialog.getItem(self,'Saved logins','Account',sorted(entries),0,False)
                if not ok:
                    return
                if action=='Show password':
                    box = QMessageBox(self)
                    box.setWindowTitle('Saved password')
                    box.setTextFormat(Qt.PlainText)
                    box.setText(entries[key])
                    box.exec()
                    box.deleteLater()
                    return
                if QMessageBox.question(self,'Delete login','Remove the selected login?',
                        QMessageBox.Yes|QMessageBox.No,QMessageBox.No)!=QMessageBox.Yes:
                    return
                del entries[key]
            write_private(path,entries)
        except (ValueError,OSError) as exc:
            QMessageBox.warning(self,'Password storage',str(exc))

    def annotate_page(self):
        self.screenshot(True)

    def screenshot(self,markup=False):
        if self.capturing:
            return
        path,_ = QFileDialog.getSaveFileName(self,'Save full page','Froggo.png','PNG (*.png)')
        if not path:
            return
        v = self.view()
        page = v.page()
        size = page.contentsSize().toSize().expandedTo(v.size())
        if size.width()*size.height()>32000000 or max(size.width(),size.height())>30000:
            self.notify('Page too large for a screenshot.',5000)
            return
        image = QImage(size,QImage.Format_RGB32)
        if image.isNull():
            return
        self.capturing = True
        original = page.scrollPosition().toPoint()
        url = v.url()
        w,h = v.width(),v.height()
        points = iter((x,y) for y in range(0,size.height(),h) for x in range(0,size.width(),w))
        def scroll(x,y):
            page.runJavaScript(f"window.scrollTo({{left:{x},top:{y},behavior:'instant'}})",1)
        def finish(message):
            self.capturing = False
            if isValid(v) and v.url()==url:
                scroll(original.x(),original.y())
            self.notify(message,4000)
        def capture(first=False):
            if not isValid(self):
                return
            if not isValid(v) or self.view()!=v or v.url()!=url or (v.width(),v.height())!=(w,h):
                finish('Capture cancelled.')
                return
            if not first:
                pos = page.scrollPosition().toPoint()
                if not (pos.x()<=self.cx<pos.x()+w and pos.y()<=self.cy<pos.y()+h):
                    finish('Page did not scroll. Capture cancelled.')
                    return
                painter = QPainter(image)
                painter.drawPixmap(pos.x(),pos.y(),v.grab())
                painter.end()
            point = next(points,None)
            if point is None:
                if markup:
                    from annotations import annotate
                    if not annotate(self,image):
                        finish('Screenshot cancelled.')
                        return
                finish('Screenshot saved.' if image.save(path,'PNG') else 'Could not save screenshot.')
                return
            self.cx,self.cy = point
            scroll(*point)
            QTimer.singleShot(200,capture)
        image.fill(Qt.white)
        capture(True)
