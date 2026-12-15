"""Power-user controls shared by normal and private browser windows."""
from profile_crypto import read_private, write_private
import json
import time
from PySide6.QtCore import Qt, QTimer, QStringListModel, QUrl
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox,
    QDockWidget, QFormLayout, QKeySequenceEdit, QLabel,
    QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton,
    QSpinBox, QTabWidget, QVBoxLayout, QWidget)
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineScript
from browser_data import (LOCAL_HOME, WALLPAPERS, web_url, clean_session,
                          atomic_write, valid_bookmarks)

PERMISSIONS = {'Geolocation':'Location', 'MediaAudioCapture':'Microphone',
               'MediaVideoCapture':'Camera', 'Notifications':'Notifications'}
STATE = QWebEnginePage.LifecycleState

def origin(url):
    if url.scheme() != 'https' or not url.host() or url.userInfo():
        return ''
    host = url.host()
    if ':' in host:
        host = '[' + host + ']'
    port = url.port(443)
    return 'https://' + host + ('' if port == 443 else f':{port}')

def suggestions(config, query):
    query = query.strip().casefold()
    if not query:
        return []
    result = []
    for source in (config['bookmarks'], config['history']):
        for entry in source:
            url = entry['url']
            if query in (url+' '+str(entry.get('title',''))).casefold() and url not in result:
                result.append(url)
                if len(result) == 12:
                    return result
    return result

def dialog(window, title):
    d = QDialog(window)
    d.setWindowTitle(title)
    layout = QVBoxLayout(d)
    return d, layout

def accept_dialog(d, layout):
    buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    buttons.accepted.connect(d.accept)
    buttons.rejected.connect(d.reject)
    layout.addWidget(buttons)
    result = d.exec()
    d.deleteLater()
    return result

def backup_data(path):
    try:
        if path.stat().st_size > 24_000_000:
            return [], 0
        data = read_private(path)
        tabs = clean_session(data['tabs'])
        active = data.get('active', 0)
        return tabs, active if type(active) is int and 0 <= active < len(tabs) else 0
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        return [], 0

class PowerTools:
    def setup_power(self):
        self.backup = self.data/'session-backup.json.dpapi'
        self.marker = self.data/'session-open'
        self.previous = self.data/'previous-session.json.dpapi'
        self.unclean = False
        self.recovery_tabs = []
        if not self.private:
            self.unclean = self.marker.exists()
            if self.config['restore_session']:
                tabs, index = backup_data(self.backup)
                if self.unclean or not self.config['session']:
                    self.recovery_tabs, self.recovery_active = tabs, index
                try:
                    atomic_write(self.marker,'open')
                    if tabs:
                        write_private(self.previous,dict(tabs=tabs,active=index))
                except OSError as exc:
                    self.notify(str(exc),5000)
        self.side = QDockWidget('Tabs', self)
        self.side.setFeatures(QDockWidget.DockWidgetFeature.NoDockWidgetFeatures)
        pane = QWidget()
        layout = QVBoxLayout(pane)
        layout.setContentsMargins(3,3,3,3)
        add = QPushButton('+  New tab')
        add.clicked.connect(lambda:self.open_new_tab())
        layout.addWidget(add)
        self.rows = QListWidget()
        layout.addWidget(self.rows)
        close = QPushButton('Close selected tab')
        close.clicked.connect(lambda:self.close_tab(self.tabs.currentIndex()))
        layout.addWidget(close)
        self.side.setWidget(pane)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea,self.side)
        self.rows.currentRowChanged.connect(lambda i:self.tabs.setCurrentIndex(i) if i >= 0 else None)
        self.rows.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.rows.customContextMenuRequested.connect(
            lambda p:self.tab_menu(self.rows.indexAt(p).row(),self.rows.viewport().mapToGlobal(p)))
        self.tabs.currentChanged.connect(self.activate_tab)
        self.tabs.tabBar().tabMoved.connect(self.tabs_moved)
        self.sleep_timer = QTimer(self)
        self.sleep_timer.timeout.connect(self.sleep_idle)
        self.sleep_timer.start(30000)
        self.matches = QStringListModel(self)
        self.complete = QCompleter(self.matches,self.address)
        self.complete.setCompletionMode(QCompleter.CompletionMode.UnfilteredPopupCompletion)
        self.address.setCompleter(self.complete)
        self.address.textEdited.connect(self.suggest)
        self.apply_layout()
        self.apply_keys()

    def suggest(self, text):
        self.matches.setStringList(suggestions(self.config,text) if self.config['autocomplete'] else [])

    def apply_layout(self):
        vertical = self.config['vertical_tabs']
        self.side.setVisible(vertical)
        self.tabs.tabBar().setVisible(not vertical)
        self.new_tab_button.setVisible(not vertical)
        self.matches.setStringList([])
        if not vertical:
            self.rows.clear()
        self.refresh_rows()

    def refresh_rows(self):
        if not self.config['vertical_tabs']:
            return
        self.rows.blockSignals(True)
        try:
            scroll = self.rows.verticalScrollBar().value()
            self.rows.clear()
            for i in range(self.tabs.count()):
                item = QListWidgetItem(self.tabs.tabIcon(i),self.tabs.tabText(i).replace('&&','&'))
                item.setToolTip(self.tabs.tabToolTip(i))
                self.rows.addItem(item)
            self.rows.setCurrentRow(self.tabs.currentIndex())
            self.rows.verticalScrollBar().setValue(scroll)
        finally:
            self.rows.blockSignals(False)

    def activate_tab(self, index):
        now = time.monotonic()
        for i in range(self.tabs.count()):
            v = self.tabs.widget(i)
            if i == index:
                v.idle_since = None
                if v.page().lifecycleState() == STATE.Frozen:
                    v.page().setLifecycleState(STATE.Active)
            elif v.idle_since is None:
                v.idle_since = now
        self.refresh_rows()
        if self.config['vertical_tabs'] and self.rows.currentItem():
            self.rows.scrollToItem(self.rows.currentItem())

    def sleep_idle(self):
        minutes = self.config['sleep_minutes']
        if self.config.get('auto_memory'):
            from froggo_tools import memory_pressure
            if memory_pressure():
                minutes=1
        if minutes <= 0 or self.download_jobs:
            return
        now = time.monotonic()
        for i in range(self.tabs.count()):
            v = self.tabs.widget(i)
            p = v.page()
            if v is self.view() or v.pinned or v.idle_since is None or p.recentlyAudible():
                continue
            if (now-v.idle_since >= minutes*60 and p.lifecycleState() == STATE.Active
                    and p.recommendedState() != STATE.Active and not p.isLoading()):
                p.setLifecycleState(STATE.Frozen)

    def tabs_moved(self,*args):
        QTimer.singleShot(0,self.order_tabs)

    def order_tabs(self):
        views = [self.tabs.widget(i) for i in range(self.tabs.count())]
        for index,v in enumerate(sorted(views,key=lambda v:not v.pinned)):
            old = self.tabs.indexOf(v)
            if old != index:
                self.tabs.tabBar().moveTab(old,index)
        self.refresh_rows()

    def restore_flags(self,v,entry):
        v.frog_group = entry.get('group','')
        v.pinned = entry.get('pinned') is True
        v.page().setAudioMuted(entry.get('muted') is True)
        self.title_changed(v,v.title())

    def toggle_pin(self,v):
        v.pinned = not v.pinned
        if v.pinned:
            v.page().setLifecycleState(STATE.Active)
        self.order_tabs()
        self.title_changed(v,v.title())
        self.schedule_session()

    def tab_menu(self,i,point):
        if i < 0:
            return
        from PySide6.QtWidgets import QMenu
        v = self.tabs.widget(i)
        menu = QMenu(self)
        self.action(menu,'Unpin tab' if v.pinned else 'Pin tab',lambda:self.toggle_pin(v))
        self.action(menu,'Unmute tab' if v.page().isAudioMuted() else 'Mute tab',
                    lambda:v.page().setAudioMuted(not v.page().isAudioMuted()))
        if v.url().scheme() in ('http','https') and not v.url().userInfo():
            self.action(menu,'Open copy in container...',lambda:self.pick_container(v.url().toString()))
        self.action(menu,'Assign tab group...',lambda:self.assign_group(v))
        self.action(menu,'Remove from group',lambda:self.set_group(v,''))
        self.action(menu,'Tab groups...',self.groups_manager)
        self.action(menu,'Close tab',lambda:self.close_tab(self.tabs.indexOf(v)))
        menu.exec(point)
        menu.deleteLater()

    def tab_options(self):
        d,layout = dialog(self,'Tabs and address bar')
        form = QFormLayout()
        layout.addLayout(form)
        minutes = QSpinBox()
        minutes.setRange(0,1440)
        minutes.setSpecialValueText('Off')
        minutes.setValue(self.config['sleep_minutes'])
        form.addRow('Freeze idle tabs after (minutes)',minutes)
        checks = {}
        for key,label in [('vertical_tabs','Vertical tabs'),('autocomplete','Suggest local bookmarks and history')]:
            checks[key] = QCheckBox(label)
            checks[key].setChecked(self.config[key])
            form.addRow(checks[key])
        layout.addWidget(QLabel('Pinned and audible tabs stay awake. Select a frozen tab to wake it.'))
        if accept_dialog(d,layout):
            self.config['sleep_minutes'] = minutes.value()
            for key,box in checks.items():
                self.config[key] = box.isChecked()
            if not minutes.value():
                for i in range(self.tabs.count()):
                    self.tabs.widget(i).page().setLifecycleState(STATE.Active)
            self.apply_layout()
            self.save()

    def update_backup(self):
        if self.private:
            return
        try:
            if not self.config['restore_session']:
                self.backup.unlink(missing_ok=True)
                self.previous.unlink(missing_ok=True)
                self.recovery_tabs.clear()
                self.marker.unlink(missing_ok=True)
            else:
                if not self.marker.exists():
                    atomic_write(self.marker,'open')
                write_private(self.backup,dict(tabs=self.config['session'],active=self.config['session_active']))
        except OSError as exc:
            self.notify(str(exc),5000)

    def restore_backup(self):
        if self.private or not self.config['restore_session']:
            self.notify('Session recovery requires session restore in a normal window.',5000)
            return
        tabs,index = backup_data(self.previous)
        if not tabs:
            self.notify('No previous session available yet.',4000)
            return
        if QMessageBox.question(self,'Session backup',f'Open {len(tabs)} saved tabs alongside current tabs?') == QMessageBox.StandardButton.Yes:
            opened = []
            for entry in tabs:
                v = self.new_tab(entry['url'],container=entry.get('container',''))
                self.restore_flags(v,entry)
                opened.append(v)
            self.order_tabs()
            self.tabs.setCurrentWidget(opened[index])

    def renderer_exit(self,status):
        if status != QWebEnginePage.RenderProcessTerminationStatus.NormalTerminationStatus:
            self.play_scientist('crash')
            self.notify('A page process stopped. Reload the affected tab to retry.',8000)

    def request_permission(self,page,request):
        key = request.permissionType().name
        site = origin(request.origin())
        allowed = self.config['site_prompts'].get(site,[])
        if (not site or site != origin(page.url()) or self.view() is not page.parent()
                or not isinstance(allowed,list) or not self.isActiveWindow()):
            request.deny()
            return
        keys = ['MediaAudioCapture','MediaVideoCapture'] if key=='MediaAudioVideoCapture' else [key]
        if any(k not in PERMISSIONS or k not in allowed for k in keys):
            request.deny()
            return
        names = ' and '.join(PERMISSIONS[k] for k in keys)
        answer = QMessageBox.question(self,'Site permission',f'Allow {site} to use {names} for this request?',
                                      QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if request.isValid():
            if answer == QMessageBox.StandardButton.Yes and self.view() is page.parent() and origin(page.url()) == site:
                request.grant()
            else:
                request.deny()

    def permissions_dialog(self):
        d,layout = dialog(self,'Site permissions')
        layout.addWidget(QLabel('Checked permissions ask each time. All others are blocked.'))
        sites = QComboBox()
        current = origin(self.view().url())
        saved = self.config['site_prompts']
        sites.addItems(list(dict.fromkeys(([current] if current else [])+list(saved))))
        if not sites.count():
            d.deleteLater()
            self.notify('Open an HTTPS site to configure permissions.',5000)
            return
        layout.addWidget(sites)
        boxes = {key:QCheckBox(label) for key,label in PERMISSIONS.items()}
        for box in boxes.values():
            layout.addWidget(box)
        def populate(site):
            values = saved.get(site,[])
            for key,box in boxes.items():
                box.setChecked(isinstance(values,list) and key in values)
        sites.currentTextChanged.connect(populate)
        populate(sites.currentText())
        if accept_dialog(d,layout):
            site = sites.currentText()
            values = [k for k,b in boxes.items() if b.isChecked()]
            if values:
                saved[site] = values
            else:
                saved.pop(site,None)
            self.save()

    def reader(self):
        v = self.view()
        url = v.url()
        def show(text):
            if self.view() is not v or v.url()!=url or not self.isVisible():
                return
            if not isinstance(text,str) or not text.strip():
                self.notify('No readable text found.',4000)
                return
            d,layout = dialog(self,'Reader')
            d.resize(800,680)
            body = QPlainTextEdit()
            body.setReadOnly(True)
            body.setPlainText(text.strip())
            body.setStyleSheet('QPlainTextEdit {background:#faf6e9;color:#242820;padding:26px;font:15pt Georgia;}')
            layout.addWidget(body)
            self.buttons(layout,[('Smaller',lambda:body.zoomOut()),('Larger',lambda:body.zoomIn()),('Close',d.accept)])
            d.show()
            d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        v.page().runJavaScript("""(()=>{const el=document.querySelector('article')||document.querySelector('main')||document.body;
            return el ? el.innerText.slice(0,500000) : '';})()""",QWebEngineScript.ScriptWorldId.ApplicationWorld.value,show)

    def apply_keys(self):
        # Existing custom bindings take priority over defaults added in a later version.
        saved=self.config['shortcuts']
        reserved={QKeySequence(value).toString() for name,value in saved.items()
                  if name in self.key_actions and isinstance(value,str) and value}
        for label,(action,default) in self.key_actions.items():
            key = saved.get(label,'' if QKeySequence(default).toString() in reserved else default)
            action.setShortcut(QKeySequence(key if isinstance(key,str) else default))
        shortcut = self.key_actions['New tab'][0].shortcut().toString()
        self.new_tab_button.setToolTip('New tab' + (f' ({shortcut})' if shortcut else '')+' | Right-click for containers')

    def customize(self):
        d,layout = dialog(self,'Customize Froggo')
        tabs = QTabWidget()
        layout.addWidget(tabs)
        keys = QWidget()
        form = QFormLayout(keys)
        edits = {}
        from PySide6.QtWidgets import QScrollArea
        scroll=QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(keys)
        tabs.addTab(scroll,'Keyboard')
        for label,(action,default) in self.key_actions.items():
            edit = QKeySequenceEdit(action.shortcut())
            edit.setMaximumSequenceLength(1)
            edit.setClearButtonEnabled(True)
            edits[label] = edit
            form.addRow(label,edit)
        reset = QPushButton('Restore default keys')
        reset.clicked.connect(lambda:[e.setKeySequence(QKeySequence(self.key_actions[k][1])) for k,e in edits.items()])
        form.addRow(reset)
        lists = {}
        for name in ('Standard Buttons','Links'):
            pane = QWidget()
            column = QVBoxLayout(pane)
            column.addWidget(QLabel('Drag to reorder. Uncheck a button to hide it.'))
            listing = QListWidget()
            listing.setDragDropMode(QAbstractItemView.DragDropMode.InternalMove)
            listing.setDefaultDropAction(Qt.DropAction.MoveAction)
            mapping = {a:k for k,a in self.toolbar_actions.items()}
            for a in self.toolbars[name].actions():
                if a in mapping:
                    item = QListWidgetItem(mapping[a].split(': ',1)[1])
                    item.setData(Qt.ItemDataRole.UserRole,mapping[a])
                    item.setCheckState(Qt.CheckState.Unchecked if mapping[a] in self.config['toolbar_buttons'] else Qt.CheckState.Checked)
                    listing.addItem(item)
            column.addWidget(listing)
            lists[name] = listing
            tabs.addTab(pane,name)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(buttons)
        buttons.rejected.connect(d.reject)
        def commit():
            values = {label:e.keySequence().toString() for label,e in edits.items()}
            used = [v for v in values.values() if v]
            if len(used)!=len(set(used)):
                QMessageBox.warning(d,'Shortcut conflict','Each shortcut must be unique.')
                return
            if any(not (v.startswith(('Ctrl+','Alt+','Meta+')) or (v.startswith('F') and v[1:].isdigit())) for v in used):
                QMessageBox.warning(d,'Shortcut','Use Ctrl, Alt, the Windows key or a function key.')
                return
            self.config['shortcuts'] = values
            order,hidden = [],[]
            for listing in lists.values():
                for i in range(listing.count()):
                    item = listing.item(i)
                    key = item.data(Qt.ItemDataRole.UserRole)
                    order.append(key)
                    if item.checkState()!=Qt.CheckState.Checked:
                        hidden.append(key)
            self.config.update(toolbar_order=order,toolbar_buttons=hidden)
            self.toolbar_config()
            self.apply_keys()
            self.save()
            d.accept()
        buttons.accepted.connect(commit)
        d.exec()
        d.deleteLater()

    def arrange_toolbar(self):
        order = self.config['toolbar_order']
        if not order:
            return
        for name in ('Standard Buttons','Links'):
            bar = self.toolbars[name]
            keys = [k for k in self.toolbar_actions if k.startswith(name+': ')]
            for action in bar.actions():
                bar.removeAction(action)
                if action.isSeparator():
                    action.deleteLater()
            for key in sorted(keys,key=lambda k:order.index(k) if k in order else len(order)):
                bar.addAction(self.toolbar_actions[key])

    def home_options(self):
        d,layout = dialog(self,'Customize Froggo home')
        d.resize(680,480)
        wallpaper = QComboBox()
        wallpaper.addItems(list(WALLPAPERS))
        wallpaper.setCurrentText(self.config['wallpaper'])
        layout.addWidget(QLabel('Wallpaper'))
        layout.addWidget(wallpaper)
        layout.addWidget(QLabel('One shortcut per line: Name | https://example.org/\nLeave empty to show your first 12 favorites.'))
        links = QPlainTextEdit()
        links.setPlainText('\n'.join(b['title']+' | '+b['url'] for b in valid_bookmarks(self.config['quick_links'])))
        layout.addWidget(links)
        use = QCheckBox('Use Froggo home for new tabs and Home')
        use.setChecked(self.config['new_tab_mode']=='Froggo home')
        layout.addWidget(use)
        widgets={}
        for key,title in [('home_links','Show shortcuts or favorites'),('home_date','Local date'),('home_stats','Blocking and favorites totals'),('home_pet','Pet frog')]:
            widgets[key]=QCheckBox(title)
            widgets[key].setChecked(self.config[key])
            layout.addWidget(widgets[key])
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        layout.addWidget(buttons)
        buttons.rejected.connect(d.reject)
        def commit():
            result = []
            for line in links.toPlainText().splitlines():
                if not line.strip():
                    continue
                label,_,url = line.partition('|')
                url = url.strip()
                if len(result)>=12 or not web_url(url) or not url.startswith('https://') or not QUrl(url).isValid():
                    QMessageBox.warning(d,'Shortcut','Enter up to 12 shortcuts with valid HTTPS addresses.')
                    return
                result.append(dict(title=label.strip() or url,url=url))
            self.config.update({key:box.isChecked() for key,box in widgets.items()})
            self.config.update(quick_links=result,wallpaper=wallpaper.currentText())
            if use.isChecked():
                self.config['new_tab_mode']='Froggo home'
            elif self.config['new_tab_mode']=='Froggo home':
                self.config.update(new_tab_mode='Google homepage',fast_new_tabs=False)
            self.save()
            for i in range(self.tabs.count()):
                v = self.tabs.widget(i)
                if v.url().toString()==LOCAL_HOME:
                    v.reload()
            d.accept()
        buttons.accepted.connect(commit)
        d.exec()
        d.deleteLater()

    def power_menu(self,menu,keys=False):
        self.action(menu,"Privacy and security...",self.privacy_dashboard)
        self.action(menu,'Reader mode',self.reader,'Ctrl+Shift+R' if keys else None)
        self.action(menu,'Tabs and address bar...',self.tab_options)
        self.action(menu,'Site permissions...',self.permissions_dialog)
        self.action(menu,'Customize buttons and shortcuts...',self.customize)
        self.action(menu,'Customize Froggo home...',self.home_options)
        if not self.private:
            self.action(menu,'Open previous session...',self.restore_backup)
