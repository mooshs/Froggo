from app_menu import AppMenu, menu_entries
from profile_crypto import FILES, migrate, write_private
import sys, json, threading, argparse, copy
import PySide6
from collections import deque
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QTimer, Signal, QObject, QStandardPaths, QEvent, QLockFile, QSize
from PySide6.QtGui import QAction, QActionGroup, QIcon, QKeySequence
from PySide6.QtWidgets import (QApplication, QMainWindow, QTabWidget, QLineEdit, QToolBar,
    QLabel, QMessageBox, QFileDialog, QInputDialog, QStyle, QDialog, QVBoxLayout,
    QPlainTextEdit, QDialogButtonBox, QComboBox, QWidget, QSizePolicy, QToolButton, QMenu, QToolTip)
from PySide6.QtWebEngineCore import (QWebEngineProfile, QWebEnginePage, QWebEngineSettings,
    QWebEngineUrlRequestInterceptor, QWebEngineUrlRequestInfo, QWebEngineScript)
from PySide6.QtWebEngineWidgets import QWebEngineView
from windows_identity import set_process_identity
from blocking import host, matches
from advanced_blocking import Engine
from subscriptions import SOURCES, read_cached, update as update_subscriptions
from search_engines import ENGINES, CUSTOM, DEFAULT_ENGINE, normalize_settings, validate_template, search_url, home_url

from browser_data import BOOKMARK_LIMIT, DEFAULTS, profile_path, profile_id, web_url, resolve_home, resolve_new_tab, migrate_home
from protections import blocked_reason, suspicious, download_risk, strict_tracker
from browser_features import BrowserFeatures, register_home_scheme, HOME
ROOT = Path(__file__).resolve().parent
from themes import PALETTES, DEFAULT_THEME, normalize_theme, stylesheet, MODERN_THEMES, modern_icon
from ui_sounds import UISounds
from scientist_sounds import CLIPS, allows_event
from youtube_tools import video_script, VIDEO_DIAGNOSTICS, is_youtube, is_watch_page, PlaybackRecovery, PLAYER_PROBE, RESUME_PLAYBACK


RESOURCE_MAP = {'ResourceTypeMainFrame':'document', 'ResourceTypeNavigationPreloadMainFrame':'document',
    'ResourceTypeSubFrame':'subdocument','ResourceTypeNavigationPreloadSubFrame':'subdocument',
    'ResourceTypeScript':'script','ResourceTypeImage':'image','ResourceTypeFavicon':'image',
    'ResourceTypeStylesheet':'stylesheet','ResourceTypeObject':'object','ResourceTypeXhr':'xmlhttprequest',
    'ResourceTypeFontResource':'font','ResourceTypeMedia':'media','ResourceTypePing':'ping',
    'ResourceTypeWebSocket':'websocket','ResourceTypeCspReport':'ping','ResourceTypeWorker':'script',
    'ResourceTypeSharedWorker':'script','ResourceTypeServiceWorker':'script'}

class FilterSignals(QObject):
    finished=Signal(object,object,object)

class Blocker(QWebEngineUrlRequestInterceptor):
    def __init__(self, parent=None):
        super().__init__(parent); self.lock=threading.Lock(); self.count=0; self.tracker_count=0; self.log=deque(maxlen=250)
        self.config=(Engine(''),frozenset(),True); self.phishing=frozenset(); self.domains={}; self.privacy=(False,False)
    def configure(self, engine, sites, enabled):
        with self.lock: self.config=(engine,frozenset(sites),enabled)
    def set_phishing(self, entries, domains):
        with self.lock: self.phishing=entries; self.domains=domains
    def interceptRequest(self, info):
        with self.lock: engine,sites,on=self.config; phishing=self.phishing; domains=self.domains
        gpc,strict=self.privacy
        if gpc and info.requestUrl().scheme() in ("http","https"): info.setHttpHeader(b"Sec-GPC",b"1")
        resource=RESOURCE_MAP.get(info.resourceType().name,'other')
        url=info.requestUrl().toString(); first=info.firstPartyUrl().toString()
        rule=blocked_reason(url,phishing,domains) if resource in ('document','subdocument') else ''
        if not rule and strict and info.resourceType().name=='ResourceTypePing' and strict_tracker(url,first,resource):
            rule='Strict tracking protection'
        if not rule: rule=engine.decision(url,first,resource,sites,on)
        if rule:
            info.block(True)
            # Store only destination host and resource type, never query strings or full browsing URLs.
            with self.lock:
                if strict_tracker(url,first,resource): self.tracker_count+=1
                self.count+=1; self.log.append((host(url),resource,rule))
    def total(self):
        with self.lock: return self.count
    def recent(self):
        with self.lock: return list(self.log)

class Page(QWebEnginePage):
    def __init__(self, window, profile, parent):
        super().__init__(profile,parent); self.window=window
        self.certificateError.connect(lambda error: error.rejectCertificate())
        self.permissionRequested.connect(lambda permission: window.request_permission(self,permission))
        self.fullScreenRequested.connect(lambda request: request.reject())
    def acceptNavigationRequest(self,url,kind,is_main):
        scheme=url.scheme().lower()
        if scheme=='froggo':
            if is_main and self.url().toString()==HOME and self.window.view() is self.parent():
                if kind==QWebEnginePage.NavigationType.NavigationTypeFormSubmitted and url.toString().startswith(HOME+'?q='):
                    from urllib.parse import parse_qs
                    query=parse_qs(url.query(QUrl.ComponentFormattingOption.FullyEncoded)).get('q',[''])[0].strip()
                    if query and len(query)<=8192:
                        QTimer.singleShot(0,self,lambda:self.home_action(query))
                    return False
                if kind==QWebEnginePage.NavigationType.NavigationTypeLinkClicked and url.toString()=='froggo://customize/':
                    QTimer.singleShot(0,self,lambda:self.home_action(None))
                    return False
            if (is_main and kind==QWebEnginePage.NavigationType.NavigationTypeLinkClicked
                    and self.url().toString()==HOME and url.toString() in
                    ('froggo://pet/feed','froggo://pet/play','froggo://pet/name')):
                QTimer.singleShot(0,self,lambda:self.window.pet(url.path()[1:],self.parent()))
                return False
            return is_main and url.toString()==HOME
        if is_main and scheme not in ('https','http','about'):
            return False
        if is_main and scheme=='http' and self.window.config['https_only']:
            secure=QUrl(url); secure.setScheme('https'); QTimer.singleShot(0,lambda: self.setUrl(secure)); return False
        if is_main and scheme in ('http','https'):
            approved=getattr(self,'approved_once',None)==url.toString()
            self.approved_once=None
            block=blocked_reason(url.toString(),self.window.phishing_entries,self.window.active_domains) if self.window.config['phishing_enabled'] else ''
            warn=suspicious(url.toString()) if self.window.config['warn_lookalikes'] and not approved else ''
            if block or warn:
                QTimer.singleShot(0,self,lambda:self.window.warn_site(self,url,block or warn,bool(block)))
                return False
        accepted = super().acceptNavigationRequest(url,kind,is_main)
        if accepted and is_main and self.window.view() is self.parent() and kind != QWebEnginePage.NavigationType.NavigationTypeRedirect:
            self.window.play_scientist('page_navigate')
        return accepted
    def home_action(self,query):
        if self.url().toString()!=HOME or self.window.view() is not self.parent():
            return
        if query is None:
            self.window.home_options()
        else:
            self.window.navigate(query)

    def createWindow(self, kind):
        # Only browser-engine approved user-initiated windows reach this when JS popups are disabled.
        return self.window.new_tab(container=self.parent().container).page()

class TabSpacer(QWidget):
    def sizeHint(self):
        return self.minimumSize()

from extra_tools import DesktopTools, chrome

from containers import Containers

from froggo_tools import FroggoTools

class Browser(QMainWindow, BrowserFeatures, DesktopTools, Containers, FroggoTools):
    def __init__(self, private=False, search_preferences=None, appearance=None, sound_player=None, protection=None, profile_name="default"):
        super().__init__(); self.private=private; self.closing=False; self.children_windows=[]; self.key_actions={}
        self.profile_name=profile_id(profile_name); self.base_data=Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)); self.data=profile_path(self.base_data,self.profile_name); self.data.mkdir(parents=True,exist_ok=True); self.check_actions={}
        self.config={'gestures':{},'custom_colors':{},'workspaces':{},'extension_pins':[],'extension_enabled':{},'blocking':True,'https_only':True,'javascript':True,'sites':[],'bookmarks':[],'custom_rules':'','search_engine':DEFAULT_ENGINE,'custom_search':'','theme':DEFAULT_THEME,'ui_sounds':False,'scientist_sounds':False,'scientist_extreme':False,'filter_lists':['EasyList','EasyPrivacy','AdGuard DNS'],'filter_auto':True,'cosmetic':True, **copy.deepcopy(DEFAULTS)}
        if not private:
            try:
                saved=migrate(self.data)
                if isinstance(saved,dict):
                    for k,v in self.config.items():
                        if k in saved and type(saved[k]) is type(v): self.config[k]=saved[k]
            except (OSError,ValueError,RecursionError) as exc:
                raise RuntimeError('Profile could not be unlocked or migrated. Check the Windows account and profile backups. '+str(exc)) from exc
        if not private: migrate_home(self.config)
        if private and search_preferences is not None:
            self.config['search_engine'], self.config['custom_search'] = search_preferences
        if private and protection is not None:
            for key in ('blocking','https_only','javascript','sites','custom_rules','filter_lists','cosmetic','phishing_enabled','phishing_feed','scientist_volume','scientist_frequency','scientist_in_page','youtube_video_experimental','custom_sound_pack','new_tab_mode','fast_new_tabs','new_tab_url','toolbar_hidden','toolbar_buttons','toolbar_order','shortcuts','vertical_tabs','autocomplete','sleep_minutes','reject_cookies','auto_memory','wallpaper','phishing_domains','malware_domains','warn_lookalikes','risk_warnings','defender_scan','tracking_mode','restrict_third_party','global_privacy'):
                value=protection[key]; self.config[key]=list(value) if isinstance(value,list) else value
        self.config['filter_lists']=[n for n in SOURCES if n in self.config['filter_lists']]
        self.config['sites']=[n for n in self.config['sites'] if isinstance(n,str)]
        self.config['search_engine'], self.config['custom_search'] = normalize_settings(self.config['search_engine'], self.config['custom_search'])
        if private and appearance is not None:
            self.config['theme'], self.config['ui_sounds'], self.config['scientist_sounds'], self.config['scientist_extreme'] = appearance
        self.config['theme'] = normalize_theme(self.config['theme'])
        self.sounds = sound_player if sound_player is not None else UISounds(ROOT/'sounds')
        self.setStyleSheet(chrome(self.config))
        if private:
            self.profile=QWebEngineProfile(self)
        else:
            from PySide6.QtWebEngineCore import QWebEngineProfileBuilder
            builder=QWebEngineProfileBuilder()
            builder.setPersistentStoragePath(str(self.data/'profile'))
            builder.setCachePath(str(self.data/'cache'))
            self.profile=builder.createProfile('Froggo' if self.profile_name=='default' else 'Froggo-'+self.profile_name,self)
            if self.profile is None:
                raise RuntimeError('Cannot open this profile. Close any other Froggo windows using it.')
        self.profile.setPersistentPermissionsPolicy(QWebEngineProfile.PersistentPermissionsPolicy.AskEveryTime)
        self.contexts={'':self.profile}
        self.interceptor=Blocker(self); self.profile.setUrlRequestInterceptor(self.interceptor)
        self.filter_cache=self.data/'filter_lists'; self.filter_signals=FilterSignals(self); self.filter_signals.finished.connect(self.filters_finished)
        self.filter_busy=False; self.filter_messages=[]; self.engine=None; self.filter_key=None
        self.init_features(); self.apply_rules(); self.apply_settings(); self.profile.downloadRequested.connect(self.download)
        self.setWindowIcon(QIcon(str(ROOT/'frog.ico'))); self.resize(1150,750); self.setWindowTitle('Froggo')
        self.tabs=QTabWidget(); self.tabs.setDocumentMode(False); self.tabs.setTabsClosable(True); self.tabs.setMovable(True); self.setCentralWidget(self.tabs)
        self.tabs.tabCloseRequested.connect(self.close_tab); self.tabs.currentChanged.connect(self.sync); self.tabs.tabBar().setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu); self.tabs.tabBar().customContextMenuRequested.connect(self.tab_context)

        self.address=QLineEdit(); self.address.setObjectName('addressBar'); self.address.setPlaceholderText('Address'); self.address.returnPressed.connect(self.navigate)
        self.search=QLineEdit(); self.search.setObjectName('searchBar'); self.search.setPlaceholderText('Search ' + self.config['search_engine']); self.search.setMaximumWidth(220); self.search.returnPressed.connect(lambda:self.navigate(self.search.text(),True))

        bar=self.menuBar()
        self.file=bar.addMenu('&File'); self.action(self.file,'New tab',lambda:self.open_new_tab(),'Ctrl+T'); self.action(self.file,'New private window',self.private_window,'Ctrl+Shift+P'); self.action(self.file,'Close tab',lambda:self.close_tab(self.tabs.currentIndex()),'Ctrl+W'); self.action(self.file,'Exit',self.close)
        self.action(self.file,'Reopen closed tab',self.reopen_closed,'Ctrl+Shift+T'); self.recent_menu_widget=self.file.addMenu('Recently closed tabs'); self.recent_menu_widget.aboutToShow.connect(self.recent_menu); self.action(self.file,'User profiles...',self.profile_manager)
        edit=bar.addMenu('&Edit'); self.action(edit,'Find in page',self.find,'Ctrl+F'); self.action(edit,'Address bar',self.address.setFocus,'Ctrl+L')
        view=bar.addMenu('&View'); self.action(view,'Zoom in',lambda:self.zoom(.1),'Ctrl++'); self.action(view,'Zoom out',lambda:self.zoom(-.1),'Ctrl+-'); self.action(view,'Reset zoom',lambda:self.view().setZoomFactor(1),'Ctrl+0'); self.action(view,'Reload',lambda:self.view().reload(),'Ctrl+R')
        self.action(view,'Tab groups...',self.groups_manager)
        self.favs=bar.addMenu('F&avorites'); self.favs.aboutToShow.connect(self.populate_favs)
        self.tools=bar.addMenu('&Tools'); self.check_action(self.tools,'Ad and tracker blocking','blocking'); self.check_action(self.tools,'HTTPS-only mode','https_only'); self.check_action(self.tools,'Enable JavaScript','javascript'); self.action(self.tools,'Toggle blocking for this site',self.toggle_site); self.action(self.tools,'Edit custom blocking rules',self.edit_rules); self.action(self.tools,'Import filter list',self.import_rules); self.action(self.tools,'Clear cookies and cache',self.clear_data); self.action(self.tools,'Developer tools',self.devtools)
        self.action(self.tools,'Internet Options...',self.settings_dialog,'Ctrl+,'); self.action(self.tools,'Browsing history...',self.history_manager,'Ctrl+H'); self.action(self.tools,'Downloads...',self.download_manager,'Ctrl+J')
        self.action(self.tools,'New container tab',self.container_tab,'Ctrl+Alt+N')
        self.action(self.tools,'Extensions...',self.show_extensions)
        for label,command in self.new_commands():
            self.action(self.tools,label,command,'Ctrl+K' if label=='Command palette' else None)
        for label,command in self.more_commands():
            self.action(self.tools,label,command,'Ctrl+Shift+A' if label=='Search tabs' else None)
        filters=self.tools.addMenu('Adblocking filters'); self.check_action(filters,'Experimental YouTube video-ad filtering','youtube_video_experimental'); self.action(filters,'YouTube playback diagnostics',self.youtube_diagnostics); self.action(filters,'Toggle YouTube compatibility mode (this tab)',self.toggle_youtube_compatibility); self.check_action(filters,'Cosmetic filtering','cosmetic'); self.check_action(filters,'Automatic list updates','filter_auto'); self.action(filters,'Filter subscriptions...',self.filter_options); self.action(filters,'Update filters now',lambda:self.refresh_filters(True)); self.action(filters,'Filter status',self.filter_status); self.action(filters,'Blocked request inspector',self.show_blocked)
        self.appearance_menu = view.addMenu('Themes'); self.theme_group = QActionGroup(self); self.theme_group.setExclusive(True)
        for name in PALETTES:
            a = QAction(name, self.theme_group); a.setCheckable(True); a.setChecked(name == self.config['theme']); self.appearance_menu.addAction(a)
            a.triggered.connect(lambda checked, n=name: self.set_theme(n) if checked else None)
        self.appearance_menu.addSeparator()
        self.sound_action = self.appearance_menu.addAction('Enable Half-Life UI sounds'); self.sound_action.setCheckable(True); self.sound_action.setChecked(self.config['ui_sounds']); self.sound_action.toggled.connect(self.set_sounds)
        self.action(self.appearance_menu,'Preview sound',lambda: self.sounds.play('select'))
        scientist = self.appearance_menu.addMenu('Scientist sounds')
        self.scientist_action = scientist.addAction('Enable scientist reactions'); self.scientist_action.setCheckable(True); self.scientist_action.setChecked(self.config['scientist_sounds']); self.scientist_action.toggled.connect(self.set_scientist_sounds)
        self.extreme_action = scientist.addAction('Extreme scientist mode (frequent reactions and screams)'); self.extreme_action.setCheckable(True); self.extreme_action.setChecked(self.config['scientist_extreme']); self.extreme_action.toggled.connect(self.set_extreme)
        self.check_action(scientist,'In-page scientist reactions','scientist_in_page')
        self.action(scientist,'Play random scientist sound',lambda: self.preview_scientist())
        self.action(scientist,'Scientist soundboard...',self.scientist_soundboard)
        self.action(scientist,'Stop sound',self.sounds.stop)
        options=self.tools.addMenu('Options'); self.action(options,'Search Engine...',self.search_options)
        helpmenu=bar.addMenu('&Help'); self.action(helpmenu,'About Froggo',lambda:QMessageBox.about(self,'Froggo','Froggo 0.5.2\nChromium via Qt WebEngine\nClassic and modern themes with advanced ad and tracker filtering.\nExperimental browser; not independently security audited.'))

        nav=QToolBar('Standard Buttons'); nav.setMovable(False); self.addToolBar(nav)
        self.nav_icons=[]
        st=self.style(); SP=QStyle.StandardPixmap
        for label, icon, fn in [('Back',SP.SP_ArrowBack,lambda:self.view().back()),('Forward',SP.SP_ArrowForward,lambda:self.view().forward()),('Stop',SP.SP_BrowserStop,lambda:self.view().stop()),('Refresh',SP.SP_BrowserReload,lambda:self.view().reload()),('Home',SP.SP_DirHomeIcon,lambda:self.view().setUrl(QUrl(self.home())))]:
            a=nav.addAction(st.standardIcon(icon), label)
            a.triggered.connect(fn)
            self.nav_icons.append((a, QIcon(a.icon()), label.lower()))
        nav.addSeparator()
        nav.addAction('Favorites', self.show_favorites)
        nav.addAction('History', self.history_manager); nav.addAction('Downloads',self.download_manager)
        nav.addAction('Tools', self.tools_popup)

        self.addToolBarBreak()
        addr=QToolBar('Address'); addr.setMovable(False); self.addToolBar(addr)
        self.app_menu_button=QToolButton(self); self.app_menu_button.setObjectName('appMenuButton'); self.app_menu_button.setText('☰'); self.app_menu_button.setToolTip('Froggo menu'); self.app_menu_button.setAccessibleName('Froggo menu'); self.app_menu_button.setMinimumWidth(34)
        self.app_menu=AppMenu(self)
        self.app_menu_button.clicked.connect(self.app_menu.open_menu)
        addr.addWidget(self.app_menu_button)
        label=QLabel('Address'); label.setObjectName('toolbarLabel'); self.address_label=addr.addWidget(label)
        self.address.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.container_badge=addr.addWidget(QLabel())
        self.container_badge.setVisible(False)
        self.container_badge.defaultWidget().setAccessibleName('Current container')
        addr.addWidget(self.address)
        addr.addAction('Go', self.navigate)
        addr.addSeparator()
        search_label=QLabel('Search'); search_label.setObjectName('toolbarLabel'); self.search_label=addr.addWidget(search_label)
        addr.addWidget(self.search)

        self.addToolBarBreak()
        links=QToolBar('Links'); links.setMovable(False); self.addToolBar(links)
        links.addAction('Favorites', self.show_favorites)
        links.addAction('Add favorite', self.bookmark)
        links.addAction('New tab', lambda:self.open_new_tab())
        self.block_action=links.addAction('Blocking: ON', self.toggle_site)
        links.addAction('Search Engine', self.search_options)

        self.modern_anchor = self.address_label
        self.toolbars={'Standard Buttons':nav,'Address':addr,'Links':links}; self.toolbar_actions={f'{name}: {"Protection" if a is self.block_action else a.text()}':a for name,bar_ in self.toolbars.items() if name!='Address' for a in bar_.actions() if not a.isSeparator()}; self.toolbar_config()
        self.check_actions.update(ui_sounds=self.sound_action,scientist_sounds=self.scientist_action,scientist_extreme=self.extreme_action)
        self.extensions_ui=None
        if not private and hasattr(self.profile,'extensionManager'):
            from extensions_ui import Extensions
            self.extensions_ui=Extensions(self)
        self.last_notice=''; self.address.setToolTip('Enter a web address or search')
        for toolbar in (nav,addr,links):
            toolbar.actionTriggered.connect(lambda _action: self.play_sound('click'))
        for menu in (self.file,edit,view,self.favs,self.tools,helpmenu,options):
            menu.aboutToShow.connect(lambda: self.play_sound('menu'))
        self.tabs.tabBarClicked.connect(lambda _index: self.play_sound('tab'))
        self.new_tab_button=QToolButton(self.tabs); self.new_tab_button.setObjectName('newTabButton'); self.new_tab_button.setText('+'); self.new_tab_button.setToolTip('New tab (Ctrl+T)'); self.new_tab_button.setAccessibleName('New tab'); self.new_tab_button.setFixedWidth(30); self.new_tab_button.clicked.connect(lambda:self.open_new_tab()); self.tab_space=TabSpacer(self.tabs)
        self.new_tab_button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.new_tab_button.customContextMenuRequested.connect(lambda _:self.container_tab())
        self.tabs.setCornerWidget(self.tab_space,Qt.Corner.TopRightCorner)
        self.strip=self.tabs.tabBar()
        self.strip.setExpanding(False)
        self.plus_timer=QTimer(self)
        self.plus_timer.setSingleShot(True)
        self.plus_timer.timeout.connect(self.place_plus)
        self.apply_chrome_theme()
        self.address.returnPressed.connect(lambda: self.play_sound('select'))
        self.search.returnPressed.connect(lambda: self.play_sound('select'))
        self.timer=QTimer(self); self.timer.timeout.connect(self.update_status); self.timer.start(400)
        self.youtube_timer=QTimer(self); self.youtube_timer.timeout.connect(self.probe_youtube); self.youtube_timer.start(3000)
        self.power_menu(self.tools,True)
        self.setup_power()
        self.play_scientist('crash' if self.unclean else 'greeting')
        self.setup_extras()
        self.start_session()
        if not self.private:
            QTimer.singleShot(2500,self.check_security); self.security_timer=QTimer(self); self.security_timer.timeout.connect(self.check_security); self.security_timer.timeout.connect(self.prune_history); self.security_timer.start(60*60*1000)
            QTimer.singleShot(1200,self.auto_filters)
            self.filter_timer=QTimer(self); self.filter_timer.timeout.connect(self.auto_filters); self.filter_timer.start(60*60*1000)
        QApplication.instance().installEventFilter(self)
        self.tabs.currentChanged.connect(lambda _: self.play_scientist('switch_tab'))
    def place_plus(self):
        bar=self.strip
        button=self.new_tab_button
        if not bar.isVisible() or not bar.count() or self.config['vertical_tabs']:
            return
        right=bar.tabRect(bar.count()-1).right()+1
        # The corner spacer reserves room beyond Qt's scroll buttons on overflow.
        x=bar.x()+right+2
        if any(b.isVisible() and b.objectName() in ('ScrollLeftButton','ScrollRightButton')
               for b in bar.findChildren(QToolButton)):
            x=bar.geometry().right()+1
        button.resize(button.width(),bar.height())
        button.move(min(x,self.tabs.width()-button.width()),bar.y())
        button.raise_()

    def apply_chrome_theme(self):
        name = self.config['theme']; modern = name in MODERN_THEMES
        for action, original, icon in self.nav_icons:
            action.setIcon(QIcon(str(modern_icon(name,icon))) if modern else original)
        default_size = self.style().pixelMetric(QStyle.PixelMetric.PM_ToolBarIconSize)
        for toolbar in self.toolbars.values():
            toolbar.setIconSize(QSize(16,16) if modern else QSize(default_size,default_size))
        for button, icon, text in ((self.app_menu_button,'menu','☰'),(self.new_tab_button,'plus','+')):
            button.setText('' if modern else text)
            button.setIcon(QIcon(str(modern_icon(name,icon))) if modern else QIcon())
            button.setIconSize(QSize(16,16) if modern else QSize(18,18))
        self.app_menu_button.setMinimumWidth(26 if modern else 34)
        self.new_tab_button.setFixedWidth(28 if modern else 30)
        self.tab_space.setFixedSize(self.new_tab_button.width()+4,20)
        self.toolbar_config()
        # Document mode paints a split native baseline under the tabs and corner spacer.
        self.plus_timer.start(0)
        self.tabs.tabBar().setExpanding(False)
    def set_theme(self, name):
        self.config['theme'] = normalize_theme(name)
        self.sounds.stop()
        self.setStyleSheet(chrome(self.config))
        self.apply_chrome_theme()
        for action in self.theme_group.actions():
            action.setChecked(action.text() == self.config['theme'])
        self.save()
        self.play_sound('select')
        self.notify('Theme: '+self.config['theme'], 2500)
        for i in range(self.tabs.count()):
            v=self.tabs.widget(i)
            if v.url().toString()==HOME: v.reload()
    def set_sounds(self, enabled):
        self.config['ui_sounds'] = enabled
        self.save()
        if enabled: self.sounds.play('select')
        else: self.sounds.stop()
    def set_scientist_sounds(self, enabled):
        self.config['scientist_sounds'] = enabled
        self.save()
        if enabled: self.preview_scientist(event='greeting')
        elif not self.config['scientist_extreme']: self.sounds.stop()
    def set_extreme(self, enabled):
        self.config['scientist_extreme'] = enabled
        self.save()
        if enabled:
            self.preview_scientist(event='interaction')
            self.notify('Extreme scientist mode ON (may include loud screams)', 5000)
        else:
            self.sounds.stop()
            self.notify('Extreme scientist mode OFF', 2500)
    def play_scientist(self, event):
        extreme = self.config['scientist_extreme']
        if allows_event(event, self.config['scientist_sounds'], extreme, self.config['scientist_in_page']):
            self.sounds.play_scientist(event, extreme=extreme)
    def eventFilter(self, obj, event):
        if event.type() in (QEvent.Type.MouseButtonPress,QEvent.Type.KeyPress):
            current=self.view()
            if current and current.frog_recovery.resume_until:
                current.frog_recovery.resume_until=0
        if self.preview_event(obj,event): return True
        if self.desktop_event(obj,event): return True
        if self.app_menu.isVisible():
            if obj is self and event.type() in (QEvent.Type.Resize,QEvent.Type.Move):
                self.app_menu.fit()
            elif obj is self and event.type()==QEvent.Type.WindowDeactivate:
                self.app_menu.hide()
            elif event.type()==QEvent.Type.MouseButtonPress and isinstance(obj,QWidget):
                if obj is not self.app_menu_button and obj is not self.app_menu and not self.app_menu.isAncestorOf(obj):
                    self.app_menu.hide()
        if (obj is self.strip or obj is self.tabs) and event.type() in (
                QEvent.Type.Resize,QEvent.Type.LayoutRequest,QEvent.Type.Show,
                QEvent.Type.Move,QEvent.Type.Paint):
            if not self.plus_timer.isActive():
                self.plus_timer.start(0)
        # Only local input delivered to this window or its descendants.
        # No key text, URLs, or webpage contents are read or recorded.
        if self.config['scientist_extreme'] and self.isVisible() and event.type() in (
                QEvent.Type.MouseButtonRelease, QEvent.Type.KeyPress, QEvent.Type.Wheel):
            node = obj; inside_page = False
            while node is not None:
                if isinstance(node,QWebEngineView): inside_page=True
                if node is self:
                    self.play_scientist('page_interaction' if inside_page else 'interaction')
                    break
                node = node.parent()
        return False
    def preview_scientist(self, clip=None, event=None):
        if not self.sounds.play_scientist(event, clip=clip, manual=True):
            self.notify('Sound unavailable on this system.', 4000)
    def scientist_soundboard(self):
        name, ok = QInputDialog.getItem(self, 'Scientist soundboard', 'Choose a sound (some are loud screams):', list(CLIPS), 0, False)
        if ok: self.preview_scientist(clip=name)
    def play_sound(self, event):
        if self.config['ui_sounds'] and (self.config['theme'] in ('Half-Life','Black Mesa') or self.config['custom_sound_pack']):
            self.sounds.play(event)
    def action(self, menu, label, fn, shortcut=None):
        a=QAction(label,menu); a.triggered.connect(fn); menu.addAction(a)
        if shortcut:
            self.key_actions[label]=(a,shortcut)
            self.addAction(a)
            a.setShortcut(QKeySequence(shortcut))
        return a
    def check_action(self,menu,label,key):
        a=QAction(label,self); a.setCheckable(True); a.setChecked(self.config[key]); menu.addAction(a); a.toggled.connect(lambda state:self.change(key,state)); self.check_actions[key]=a; return a
    def change(self,key,state):
        self.config[key]=state; self.apply_rules(); self.apply_settings(); self.save(); self.update_status()
        if key in ('blocking','javascript','https_only','cosmetic','youtube_video_experimental') and self.view(): self.reload_tabs()
        if key=='filter_auto' and state: self.auto_filters()
        if key == 'blocking': self.play_scientist('blocked_on' if state else 'blocked_off')
    def filter_text(self):
        return (ROOT/'rules.txt').read_text(encoding='utf-8')+'\n'+read_cached(self.filter_cache,self.config['filter_lists'])+'\n'+self.config['custom_rules']
    def apply_rules(self,force=False):
        key=(tuple(self.config['filter_lists']),self.config['custom_rules'])
        if force or self.engine is None or key!=self.filter_key:
            self.engine=Engine(self.filter_text()); self.filter_key=key
        self.interceptor.configure(self.engine,self.config['sites'],self.config['blocking'])
    def reload_tabs(self):
        for i in range(self.tabs.count()):
            v=self.tabs.widget(i); self.install_video_script(v.page()); v.reload()
    def install_video_script(self,page):
        scripts=page.scripts()
        for old in scripts.find('froggo-youtube-experimental'): scripts.remove(old)
        if not (self.config['blocking'] and self.config['javascript'] and self.config['youtube_video_experimental']) or page.parent().frog_recovery.compatibility: return
        script=QWebEngineScript(); script.setName('froggo-youtube-experimental'); script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation); script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld.value); script.setRunsOnSubFrames(False)
        script.setSourceCode(video_script(self.config['sites'])); scripts.insert(script)
    def toggle_youtube_compatibility(self):
        v=self.view()
        if v is None or not is_youtube(v.url().toString()):
            QMessageBox.information(self,'YouTube playback','Open a YouTube tab first.'); return
        if not self.config['youtube_video_experimental']:
            QMessageBox.information(self,'YouTube playback','Experimental video filtering is already disabled globally. Ordinary adblocking is unchanged.'); return
        state=v.frog_recovery
        state.set_compatibility(not state.compatibility)
        self.install_video_script(v.page()); v.reload()
        self.notify('YouTube compatibility mode: '+('on (experimental script disabled)' if state.compatibility else 'off (experimental script restored)'),10000)
    def probe_youtube(self):
        v=self.view()
        if v is None or not self.isVisible(): return
        url=v.url().toString(); state=v.frog_recovery
        if not self.config['javascript'] or state.pending or not is_watch_page(url): return
        state.select_video(url)
        if state.repeated: return
        generation=state.generation; state.pending=True
        def result(data):
            # Callbacks can arrive after navigation, tab closure or engine destruction.
            if state.generation!=generation: return
            state.pending=False
            if data is None or self.view() is not v: return
            if v.url().toString()!=url or not self.config['javascript']: return
            experimental=(self.config['blocking'] and self.config['youtube_video_experimental']
                          and not state.compatibility and not matches(host(url),self.config['sites']))
            target=state.watch_sample(data,experimental,url)
            if not target and self.isActiveWindow() and state.should_resume(data):
                script=RESUME_PLAYBACK.replace('POSITION',str(state.failure_position))
                v.page().runJavaScript(script,QWebEngineScript.ScriptWorldId.ApplicationWorld.value)
            if state.repeated:
                self.notify('Playback failed again. Open YouTube playback diagnostics to retry manually.',10000)
            if target:
                if experimental: self.install_video_script(v.page())
                if target==url: v.reload()
                else: v.setUrl(QUrl(target))
                self.notify('YouTube playback error. Retrying once. '+state.retry_reason,12000)
        v.page().runJavaScript(PLAYER_PROBE,QWebEngineScript.ScriptWorldId.ApplicationWorld.value,result)
    def youtube_diagnostics(self):
        v=self.view()
        if v is None or not is_youtube(v.url().toString()):
            QMessageBox.information(self,'YouTube playback','Open a YouTube video first.'); return
        state=v.frog_recovery
        generation=state.generation
        header=f'PySide6 {PySide6.__version__}\nExperimental video filtering: {self.config["youtube_video_experimental"]}\nTab compatibility mode: {state.compatibility}\n'
        def result(data):
            if data is None or state.generation != generation or not self.isVisible() or self.view() is not v: return
            dialog=QMessageBox(self)
            dialog.setWindowTitle('YouTube playback diagnostics')
            dialog.setTextFormat(Qt.TextFormat.PlainText)
            dialog.setText(header+state.failure_summary()+'\nCurrent playback\n'+str(data)+
                           '\n\nCompatibility mode bypasses experimental player filtering only. Ordinary blocking remains unchanged.')
            dialog.setStandardButtons(QMessageBox.StandardButton.Close)
            target=state.manual_target(v.url().toString())
            retry=dialog.addButton('Retry near last position',QMessageBox.ButtonRole.ActionRole) if target else None
            dialog.exec()
            if (retry and dialog.clickedButton() is retry and state.generation==generation
                    and self.view() is v and state.manual_target(v.url().toString())==target):
                state.repeated=False
                state.failures=0
                state.retry_reason='Manual retry requested'
                if target==v.url().toString(): v.reload()
                else: v.setUrl(QUrl(target))
            dialog.deleteLater()
        v.page().runJavaScript(VIDEO_DIAGNOSTICS,QWebEngineScript.ScriptWorldId.ApplicationWorld.value,result)
    def populate_app_menu(self):
        def key(label):
            return self.key_actions[label][0]

        history=[('Show history',key('Browsing history...')),
                 ('Reopen closed tab',key('Reopen closed tab')),
                 ('Recently closed tabs',self.recent_menu_widget)]
        if not self.private:
            history.append(('Open previous session',self.restore_backup))
        page=[('Translate page',self.translate_page),('Annotate screenshot',self.annotate_page),('Search tabs',self.search_tabs),('Find in page',key('Find in page')),('Reader mode',key('Reader mode')),None,
              ('Zoom in',key('Zoom in')),('Zoom out',key('Zoom out')),('Reset zoom',key('Reset zoom'))]
        privacy=[('Privacy and performance',self.extra_options),('Export preferences and bookmarks',self.export_preferences),('Privacy dashboard',self.privacy_dashboard),('Site permissions',self.permissions_dialog),
                 None,('Protection status',self.show_protection_status),
                 ('Blocked requests',self.show_blocked),('Toggle site adblocking',self.toggle_site)]
        customize=[('Startup sound',self.startup_options),('Themes',self.appearance_menu),('Tabs and address bar',self.tab_options),
                   ('Buttons and shortcuts',self.customize),('Froggo home',self.home_options)]
        tools=[('Command palette',self.palette_search),('New container tab',self.container_tab),('Extensions',self.show_extensions),('Browser tools',self.more_commands()),('Tab groups',self.groups_manager),('Scientist soundboard',self.scientist_soundboard),
               ('YouTube',[('Playback diagnostics',self.youtube_diagnostics),
                           ('Toggle compatibility mode',self.toggle_youtube_compatibility)]),
               ('Developer tools',self.devtools)]
        if not self.private:
            tools.insert(0,('Profile: '+self.profile_name,self.profile_manager))
        if self.config['theme'] in MODERN_THEMES:
            tools.extend([None,('All menus',menu_entries(self.menuBar()))])
        return [('New tab',key('New tab')),('New private window',key('New private window')),None,
                ('History',history),('Bookmarks',self.favs),('Downloads',key('Downloads...')),None,
                ('Page tools',page),('Privacy and security',privacy),('Customize',customize),
                ('More tools',tools),None,('Settings',key('Internet Options...')),('Exit',self.close)]

    def auto_filters(self):
        if self.closing: return
        if self.config['filter_auto']: self.refresh_filters(False)
    def refresh_filters(self,force=False):
        if self.private:
            if force: QMessageBox.information(self,'Filters','Update subscriptions from a normal window. Private windows use cached lists.')
            return
        if self.filter_busy:
            if force: self.notify('Filter update already running',3000)
            return
        self.filter_busy=True; names=tuple(self.config['filter_lists']); custom=self.config['custom_rules']; cache=self.filter_cache
        signal=self.filter_signals
        self.notify('Checking filter subscriptions...')
        def worker():
            try:
                messages=update_subscriptions(cache,names,force)
                text=(ROOT/'rules.txt').read_text(encoding='utf-8')+'\n'+read_cached(cache,names)+'\n'+custom
                engine=Engine(text)
                signal.finished.emit(engine,(names,custom),messages)
            except Exception as exc:
                try: signal.finished.emit(None,(names,custom),[str(exc)])
                except RuntimeError: pass
        threading.Thread(target=worker,daemon=True).start()
    def filters_finished(self,engine,key,messages):
        self.filter_busy=False; self.filter_messages=messages
        if engine is not None and key==(tuple(self.config['filter_lists']),self.config['custom_rules']):
            self.engine=engine; self.filter_key=key; self.apply_rules()
        elif engine is not None: self.apply_rules(force=True)
        self.notify('Filters: '+ ' | '.join(messages),15000)
        for w in self.children_windows:
            if w.private: w.apply_rules(force=True)
    def filter_options(self):
        d=QDialog(self); d.setWindowTitle('Filter subscriptions'); layout=QVBoxLayout(d)
        from PySide6.QtWidgets import QCheckBox
        boxes=[]
        for name in SOURCES:
            b=QCheckBox(name); b.setChecked(name in self.config['filter_lists']); layout.addWidget(b); boxes.append(b)
        note=QLabel('Lists are downloaded over HTTPS and cached locally. Unsupported syntax is skipped. AdGuard DNS adds broader domain blocking.'); note.setWordWrap(True); layout.addWidget(note)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); layout.addWidget(buttons); buttons.accepted.connect(d.accept); buttons.rejected.connect(d.reject)
        if d.exec():
            self.config['filter_lists']=[b.text() for b in boxes if b.isChecked()]; self.apply_rules(force=True); self.save(); self.reload_tabs(); self.refresh_filters(True)
    def filter_status(self):
        states=['Update in progress'] if self.filter_busy else []
        for name in self.config['filter_lists']:
            path=self.filter_cache/SOURCES[name][0]; states.append(name+(': cached' if path.exists() else ': not downloaded'))
        text='\n'.join(states+self.filter_messages+[f'Network rules: {self.engine.network_count}',f'Cosmetic rules: {self.engine.cosmetic_count}',f'Unsupported/skipped: {self.engine.skipped}', 'Reload pages after updating filters.'])
        QMessageBox.information(self,'Filter status',text)
    def show_blocked(self):
        d=QDialog(self); d.setWindowTitle('Blocked request inspector (last 250)'); d.resize(780,460); layout=QVBoxLayout(d)
        editor=QPlainTextEdit(); editor.setReadOnly(True); editor.setPlainText('\n'.join(f'{kind:18} {domain}   {rule}' for domain,kind,rule in reversed(self.interceptor.recent()))); layout.addWidget(editor)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close); buttons.rejected.connect(d.reject); layout.addWidget(buttons); d.exec()
    def apply_cosmetics(self,v,ok):
        if not ok or not self.config['cosmetic'] or not self.config['blocking'] or not self.config['javascript']: return
        name=host(v.url().toString())
        if not name or matches(name,self.config['sites']): return
        selectors=self.engine.selectors(name)
        if not selectors: return
        # Data only: no third-party JS, scriptlets, external resources or CSS declarations.
        # Isolated world; fixed declaration; browser validates each selector.
        script="""(()=>{const selectors=%s;const style=document.createElement('style');
        (document.head||document.documentElement).appendChild(style);if(!style.sheet)return;
        for(const s of selectors){try{style.sheet.insertRule(s+'{display:none!important}',style.sheet.cssRules.length);}catch(e){}}
        })()""" % json.dumps(selectors)
        v.page().runJavaScript(script,QWebEngineScript.ScriptWorldId.ApplicationWorld.value)
    def apply_settings(self):
        for p in self.contexts.values(): self.configure_profile(p)
    def configure_profile(self,p):
        s=p.settings(); A=QWebEngineSettings.WebAttribute
        for key,value in [('JavascriptEnabled',self.config['javascript']),('JavascriptCanOpenWindows',False),('LocalContentCanAccessRemoteUrls',False),('LocalContentCanAccessFileUrls',False),('AllowRunningInsecureContent',False),('FullScreenSupportEnabled',False),('HyperlinkAuditingEnabled',False),('DnsPrefetchEnabled',False),('ScreenCaptureEnabled',False),('PluginsEnabled',False)]:
            if hasattr(A,key): s.setAttribute(getattr(A,key),value)
        s.setUnknownUrlSchemePolicy(QWebEngineSettings.UnknownUrlSchemePolicy.DisallowUnknownUrlSchemes)
    def save(self):
        if self.private or self.closing: return
        try:
            write_private(self.data/'settings.json.dpapi',self.config)
        except OSError as exc: self.notify(str(exc),5000)
    def view(self): return self.tabs.currentWidget()
    def open_new_tab(self,container=''):
        target=resolve_new_tab(self.config)
        v=self.new_tab(target,container=container)
        if target==HOME:
            v.fresh_local_entry=True
            self.address.clear()
            self.address.setFocus(Qt.FocusReason.ShortcutFocusReason)
        return v

    def new_tab(self,url=None,*,container=''):
        profile=self.profile_for(container)
        v=QWebEngineView(); v.pinned=False; v.idle_since=None; v.frog_recovery=PlaybackRecovery(); v.frog_group=''; v.frog_pending_url=url or ''; v.container=container; v.setPage(Page(self,profile,v)); self.install_video_script(v.page()); idx=self.tabs.addTab(v,('['+container+'] ' if container else '')+'New tab'); self.tabs.setCurrentIndex(idx)
        v.page().renderProcessTerminated.connect(lambda status,code:self.renderer_exit(status))
        v.page().audioMutedChanged.connect(lambda _:self.tab_flags_changed(v))
        v.page().lifecycleStateChanged.connect(lambda _:self.title_changed(v,v.title()))
        self.refresh_rows()
        v.titleChanged.connect(lambda title:self.title_changed(v,title)); v.urlChanged.connect(lambda _url:self.on_url_changed(v)); v.loadFinished.connect(lambda ok:self.notify('Page load failed or stopped',3000) if not ok and self.view() is v else None)
        v.loadFinished.connect(lambda ok: self.play_scientist('load_ok' if ok else 'load_failed') if self.view() is v else None)
        def update_icon(icon):
            index = self.tabs.indexOf(v)
            if index >= 0:
                self.tabs.setTabIcon(index,icon)
                if self.config['vertical_tabs'] and self.rows.item(index):
                    self.rows.item(index).setIcon(icon)
        v.iconChanged.connect(update_icon)
        v.loadStarted.connect(lambda:setattr(v,'preview',None))
        v.loadStarted.connect(v.frog_recovery.navigation); v.loadFinished.connect(lambda ok:self.apply_cosmetics(v,ok)); v.loadFinished.connect(lambda ok:self.note_history(v,ok))
        self.play_scientist('new_tab')
        if url: v.setUrl(QUrl(url))
        return v
    def on_url_changed(self, v):
        v.frog_pending_url=""; v.frog_recovery.navigation(); self.schedule_session()
        if self.view() is v:
            self.sync()
            self.play_scientist('page_navigate')
    def tab_flags_changed(self,v):
        self.title_changed(v,v.title())
        self.schedule_session()
    def title_changed(self,v,title):
        i=self.tabs.indexOf(v)
        if i>=0:
            prefix = (f'[{v.container}] ' if v.container else '') + ('[Pin] ' if v.pinned else '') + ('[Muted] ' if v.page().isAudioMuted() else '')
            if v.page().lifecycleState()==QWebEnginePage.LifecycleState.Frozen:
                prefix += '[Zzz] '
            if v.frog_group: prefix += '['+v.frog_group+'] '
            self.tabs.setTabText(i,(prefix+(title or 'New tab')[:32]).replace('&','&&'))
            self.tabs.setTabToolTip(i,title)
            self.refresh_rows()
        if v is self.view() and not self.address.hasFocus(): self.sync()
    def close_tab(self,i):
        if i<0 or i>=self.tabs.count():return
        if self.tabs.widget(i).pinned:
            self.notify('Unpin this tab before closing it.',3500)
            return
        self.play_scientist('close_tab')
        w=self.tabs.widget(i); w.frog_recovery.navigation(); self.remember_closed(w); self.tabs.removeTab(i); w.deleteLater(); self.schedule_session(); self.refresh_rows()
        if not self.tabs.count(): self.open_new_tab()
    def sync(self,tab_index=None):
        v=self.view()
        if v is None:return
        if self.extensions_ui: self.extensions_ui.sync_pins()
        self.style_container(v)
        self.container_badge.setVisible(bool(v.container))
        # A delayed local navigation must not overwrite the first keystrokes.
        if tab_index is not None or v.url().toString()!=HOME or not self.address.hasFocus():
            v.fresh_local_entry=False
        if not getattr(v,'fresh_local_entry',False):
            self.address.setText(v.url().toString())
        self.setWindowTitle(f'{v.title() or "New tab"} - Froggo'+(' (Private)' if self.private else '')+(' ['+self.profile_name+']' if self.profile_name!='default' else '')); self.update_status()
    def show_extensions(self):
        if self.extensions_ui is None:
            QMessageBox.information(self,'Extensions','Extensions require a normal profile and a compatible Qt build.')
            return
        self.extensions_ui.refresh()
        self.extensions_ui.exec()
    def navigate(self,text=None,force_search=False):
        if not isinstance(text,str): text=self.address.text()
        text=text.strip()
        if not text:return
        if not force_search and text.rstrip('/')=='froggo://extensions': self.show_extensions(); return
        if not force_search and text.rstrip('/')=='froggo://settings': self.settings_dialog(); return
        if not force_search and text.rstrip('/')=='froggo://home': self.view().setUrl(QUrl(HOME)); return
        if force_search or (' ' in text and '://' not in text) or ('.' not in text and '://' not in text and not text.startswith(('about:','localhost'))): url=QUrl(search_url(self.config['search_engine'],self.config['custom_search'],text))
        else: url=QUrl.fromUserInput(text)
        if url.scheme() not in ('http','https','about'): self.notify('Unsupported address scheme',4000); self.play_scientist('invalid_address'); return
        if url.scheme()=='http' and self.config['https_only']:url.setScheme('https')
        self.play_scientist('navigate'); self.view().setUrl(url)
    def home(self):
        return resolve_home(self.config)
    def search_options(self):
        dialog=QDialog(self); dialog.setWindowTitle('Internet Options - Search'); dialog.resize(520, 220)
        layout=QVBoxLayout(dialog)
        layout.addWidget(QLabel('Search provider:'))
        selector=QComboBox(); selector.addItems([*ENGINES, CUSTOM]); selector.setCurrentText(self.config['search_engine']); layout.addWidget(selector)
        layout.addWidget(QLabel('Custom HTTPS URL (use {query} for your search terms):'))
        custom=QLineEdit(self.config['custom_search']); custom.setPlaceholderText('https://example.com/search?q={query}'); layout.addWidget(custom)
        custom.setEnabled(selector.currentText()==CUSTOM)
        selector.currentTextChanged.connect(lambda name:custom.setEnabled(name==CUSTOM))
        note=QLabel('This changes the search box, address bar searches, Home, and new tabs.' + (' Private changes are temporary.' if self.private else '')); note.setWordWrap(True); layout.addWidget(note)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); layout.addWidget(buttons)
        def accept():
            engine=selector.currentText(); template=custom.text().strip()
            if engine==CUSTOM:
                try: validate_template(template)
                except ValueError as exc:
                    QMessageBox.warning(dialog,'Invalid search URL',str(exc)); return
            self.config['search_engine']=engine; self.config['custom_search']=template
            self.search.setPlaceholderText('Search '+engine); self.save(); dialog.accept()
        buttons.accepted.connect(accept); buttons.rejected.connect(dialog.reject); dialog.exec()
    def notify(self, message, timeout=5000):
        # No permanent status bar. Keep notices in the menu and briefly show them near the address field.
        self.last_notice=str(message)
        if self.isVisible() and hasattr(self,'address'):
            QToolTip.showText(self.address.mapToGlobal(self.address.rect().bottomLeft()), self.last_notice.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;"), self.address, self.address.rect(), timeout)
    def protection_summary(self):
        v=self.view()
        if v is None: return 'No active tab'
        url=v.url().toString(); name=host(url)
        active=self.config['blocking'] and not any(name==site or name.endswith('.'+site) for site in self.config['sites'])
        transport='Froggo internal page' if url==HOME else 'HTTPS address' if v.url().scheme()=='https' else 'Not HTTPS'
        return f'{transport} | Blocking {"on" if active else "off"} | Blocked: {self.interceptor.total()} (window total)'
    def show_protection_status(self):
        text=self.protection_summary()
        if self.last_notice: text+='\n\nLast browser notice: '+self.last_notice
        dialog=QMessageBox(self); dialog.setWindowTitle('Protection status'); dialog.setTextFormat(Qt.TextFormat.PlainText); dialog.setText(text); dialog.exec()
    def update_status(self):
        if hasattr(self,'last_tracker'): self.tracker_feedback()
        v=self.view()
        if v is None:return
        name=host(v.url().toString()); exempt=any(name==s or name.endswith('.'+s) for s in self.config['sites'])
        active=self.config['blocking'] and not exempt
        self.block_action.setText('Blocking: ON' if active else 'Blocking: OFF')
        self.block_action.setToolTip(self.protection_summary())
    def toggle_site(self):
        name=host(self.view().url().toString())
        if not name:return
        matched=[s for s in self.config['sites'] if name==s or name.endswith('.'+s)]
        if matched:self.config['sites']=[s for s in self.config['sites'] if s not in matched]
        else:self.config['sites'].append(name)
        self.apply_rules(); self.save(); self.reload_tabs(); self.update_status()
        self.play_scientist('blocked_on' if matched and self.config['blocking'] else 'blocked_off')
    def edit_rules(self):
        d=QDialog(self); d.setWindowTitle('Custom adblocking filters'); d.resize(580,400); layout=QVBoxLayout(d); layout.addWidget(QLabel('Domain rules, ABP URL patterns, resource types and plain cosmetic selectors.')); editor=QPlainTextEdit(self.config['custom_rules']); layout.addWidget(editor); buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); buttons.accepted.connect(d.accept); buttons.rejected.connect(d.reject); layout.addWidget(buttons)
        if d.exec(): self.set_rules(editor.toPlainText())
    def set_rules(self,text):
        custom=Engine(text); self.config['custom_rules']=text; self.apply_rules(); self.save(); QMessageBox.information(self,'Filters',f'{custom.network_count} network rules, {custom.cosmetic_count} cosmetic rules, {custom.skipped} unsupported lines skipped.'); self.reload_tabs()
    def import_rules(self):
        path,_=QFileDialog.getOpenFileName(self,'Import filter rules','','Text files (*.txt);;All files (*)')
        if path:
            try:
                p=Path(path)
                if p.stat().st_size>8_000_000: raise ValueError('List exceeds 8 MB')
                self.set_rules(self.config['custom_rules']+'\n'+p.read_text(encoding='utf-8-sig',errors='replace'))
            except (OSError,ValueError) as exc:QMessageBox.warning(self,'Import failed',str(exc))
    def bookmark(self):
        v=self.view(); url=v.url().toString()
        if web_url(url) and not any(b.get('url')==url for b in self.config['bookmarks']):
            if len(self.config['bookmarks']) >= BOOKMARK_LIMIT:
                self.notify('Favorites full. Remove a favorite before adding another.',5000)
                return
            self.config['bookmarks'].append({'url':url,'title':v.title() or url,'folder':''}); self.save()
    def populate_favs(self):
        self.favs.clear(); self.action(self.favs,'Add current page',self.bookmark); self.action(self.favs,'Manage / import favorites...',self.bookmark_manager); self.favs.addSeparator()
        folders={'':self.favs}
        for b in self.config['bookmarks']:
            parent=''
            for part in b.get('folder','').split('/'):
                if not part: continue
                key=parent+'/'+part
                if key not in folders: folders[key]=folders[parent].addMenu(part.replace('&','&&'))
                parent=key
            self.action(folders[parent],b['title'].replace('&','&&'),lambda _checked=False,u=b['url']:self.new_tab(u))
    def show_favorites(self):self.populate_favs(); self.favs.popup(self.cursor().pos())
    def tools_popup(self):self.tools.popup(self.cursor().pos())
    def find(self):
        text,ok=QInputDialog.getText(self,'Find','Text:')
        if ok:self.view().findText(text)
    def zoom(self,delta):self.view().setZoomFactor(max(.25,min(5,self.view().zoomFactor()+delta)))
    def clear_data(self):
        if QMessageBox.question(self,'Clear data','Delete cookies and cached files in the current container?')==QMessageBox.StandardButton.Yes:
            profile=self.tab_profile(self.view())
            profile.cookieStore().deleteAllCookies()
            profile.clearHttpCache()
    def download(self,request):
        path,_=QFileDialog.getSaveFileName(self,'Save download',str(Path.home()/'Downloads'/Path(request.downloadFileName()).name))
        if not path:request.cancel(); return
        p=Path(path)
        risk=download_risk(p.name) or download_risk(request.downloadFileName())
        if self.config['risk_warnings'] and risk:
            if QMessageBox.warning(self,'Potentially dangerous download',risk+' Save this file anyway?',
                    QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                request.cancel()
                return
        request.setDownloadDirectory(str(p.parent)); request.setDownloadFileName(p.name); self.record_download(request,p); request.accept(); self.play_scientist('download'); self.notify('Download started. Files are never opened automatically.',5000)
    def private_window(self):
        w=Browser(True,(self.config['search_engine'],self.config['custom_search']),(self.config['theme'],self.config['ui_sounds'],self.config['scientist_sounds'],self.config['scientist_extreme']),None,self.config,self.profile_name)
        self.children_windows.append(w)
        w.destroyed.connect(lambda: self.children_windows.remove(w))
        w.show()
    def devtools(self):
        dialog=QDialog(self); dialog.setWindowTitle('Developer tools'); dialog.resize(900,600); layout=QVBoxLayout(dialog); dev=QWebEngineView(dialog); dev.setPage(QWebEnginePage(self.tab_profile(self.view()),dev)); layout.addWidget(dev); self.view().page().setDevToolsPage(dev.page()); dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose); dialog.show()
    def closeEvent(self,event):
        if self.download_jobs and QMessageBox.question(self,"Active downloads","Close Froggo and interrupt active downloads?")!=QMessageBox.StandardButton.Yes: event.ignore(); return
        self.restore_pane()
        self.session_timer.stop()
        if not self.private and not self.config['clear_sessions_exit']:
            self.persist_session()
        self.sounds.stop()
        self.sleep_timer.stop()
        self.preview_timer.stop()
        self.clear_on_exit()
        self.closing=True
        self.timer.stop()
        self.youtube_timer.stop()
        if not self.private:
            self.filter_timer.stop()
            self.security_timer.stop()
            try: self.marker.unlink(missing_ok=True)
            except OSError: pass
        QApplication.instance().removeEventFilter(self)
        # A private child can keep the event loop running after this window closes.
        # Release every page before its profile and reject late persistence callbacks.
        for i in range(self.tabs.count()):
            view = self.tabs.widget(i)
            view.frog_recovery.navigation()
            view.page().setDevToolsPage(None)
            view.deleteLater()
        self.deleteLater()
        super().closeEvent(event)

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--profile',default='default'); args=parser.parse_args(); name=profile_id(args.profile)
    set_process_identity(); register_home_scheme()
    app=QApplication([sys.argv[0]]); app.setOrganizationName('Froggo'); app.setApplicationName('Froggo'); app.setStyle('Fusion')
    app.setWindowIcon(QIcon(str(ROOT/'frog.ico')))
    base=Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)); data=profile_path(base,name); data.mkdir(parents=True,exist_ok=True); lock=QLockFile(str(data/'profile.lock')); lock.setStaleLockTime(0)
    if not lock.tryLock(0): QMessageBox.warning(None,'Froggo','This profile is already open (or its lock could not be acquired).'); sys.exit(1)
    if any((data/f).exists() for f in FILES):
        response=QMessageBox.question(None,'Protect existing Froggo data',
            'This release will encrypt existing settings, history, bookmarks and tab backups for this Windows account. '
            'Older versions cannot read these files. Back up your profile before upgrading and do not reopen it in an older version. '
            'Choose No to exit without migrating. Proceed?',
            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
        if response!=QMessageBox.StandardButton.Yes: sys.exit(0)
    try:
        window=Browser(profile_name=name)
    except RuntimeError as exc:
        QMessageBox.critical(None,'Froggo startup',str(exc))
        sys.exit(1)
    window.show(); sys.exit(app.exec())
