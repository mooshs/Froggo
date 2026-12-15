"""Native settings and browser managers. Web pages cannot call these privileged UI actions."""
import json, time, threading, subprocess, sys, copy
from datetime import datetime
from pathlib import Path
from PySide6.QtCore import Qt, QUrl, QTimer, QObject, Signal, QBuffer, QIODevice
from PySide6.QtGui import QDesktopServices, QAction
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QFormLayout,QTabWidget,QWidget,QLabel,QCheckBox,QComboBox,QLineEdit,QSpinBox,QPushButton,QDialogButtonBox,QFileDialog,QMessageBox,QInputDialog,QListWidget,QListWidgetItem,QMenu,QScrollArea)
from PySide6.QtWebEngineCore import QWebEngineUrlScheme,QWebEngineUrlSchemeHandler,QWebEngineUrlRequestJob
from browser_data import (session_snapshot,merge_bookmarks,DEFAULTS,HOME_MODES,profile_id,web_url,session_url,clean_session,append_history,valid_bookmarks,import_bookmarks,home_html,install_sound_pack,atomic_write)
from security_tools import read_list,update_feed,check_release,TERMS_URL,phishing_urls
from search_engines import ENGINES,CUSTOM,validate_template,home_url
from themes import PALETTES, MODERN_THEMES
import PySide6

HOME='froggo://home/'

def register_home_scheme():
    scheme=QWebEngineUrlScheme(b'froggo'); scheme.setSyntax(QWebEngineUrlScheme.Syntax.Host)
    QWebEngineUrlScheme.registerScheme(scheme)

class HomeHandler(QWebEngineUrlSchemeHandler):
    def __init__(self,browser): super().__init__(browser); self.browser=browser
    def requestStarted(self,job):
        if job.requestUrl().toString()!=HOME:
            job.fail(QWebEngineUrlRequestJob.Error.UrlNotFound); return
        c=self.browser.config
        from froggo_tools import widgets
        payload=home_html(c['theme'],c['bookmarks'],c['wallpaper'],c['quick_links'],widgets(c,self.browser.interceptor.total()),c['search_engine'],c['home_links']).encode('utf-8')
        buffer=QBuffer(job); buffer.setData(payload); buffer.open(QIODevice.OpenModeFlag.ReadOnly); job.reply(b'text/html',buffer)

class SecuritySignals(QObject):
    finished=Signal(object,object)

from power_tools import PowerTools
from privacy import Privacy
from updates import check_app
from browser_data import tab_record

class BrowserFeatures(PowerTools, Privacy):
    def init_features(self):
        c=self.config
        c['bookmarks']=valid_bookmarks(c['bookmarks']); c['session']=clean_session(c['session'])
        c['history']=[x for x in c['history'][:2000] if isinstance(x,dict) and web_url(x.get('url'))]
        c['downloads']=[x for x in c['downloads'][:200] if isinstance(x,dict) and isinstance(x.get('path'),str)]
        for key in ('scientist_volume','scientist_frequency'): c[key]=max(0,min(100,c[key]))
        self.closed_tabs=[]; self.download_jobs={}; self.security_busy=False; self.security_message='Not checked this session'; self.security_last=0
        self.security_signals=SecuritySignals(self); self.security_signals.finished.connect(self.security_finished)
        self.phishing_entries=frozenset(); self.init_privacy(); self.load_phishing()
        self.home_handler=HomeHandler(self); self.profile.installUrlSchemeHandler(b'froggo',self.home_handler)
        self.configure_sounds()
        self.session_timer=QTimer(self); self.session_timer.setSingleShot(True); self.session_timer.setInterval(800); self.session_timer.timeout.connect(self.persist_session)
        self.restoring=True
    def configure_sounds(self):
        self.sounds.volume=self.config['scientist_volume']; self.sounds.frequency=self.config['scientist_frequency']; self.sounds.custom_directory=self.data/'sound_pack' if self.config['custom_sound_pack'] else None
    def load_phishing(self):
        entries=read_list(self.data/'phishing_custom.txt')
        if self.config['phishing_feed']: entries |= read_list(self.data/'phishing_feed.txt')
        self.phishing_entries=entries
        self.active_domains={key:self.domains[key] for key in self.enabled_sources() if key in self.domains}
        self.interceptor.set_phishing(entries if self.config['phishing_enabled'] else frozenset(),self.active_domains)
    def check_security(self,force=False):
        if self.closing: return
        if self.private:
            if force: QMessageBox.information(self,'Private window','Check for updates from a normal profile window.'); return
            return
        if self.security_busy or (not force and time.monotonic()-self.security_last<3600 and self.security_last): return
        check=self.config['update_check'] or force; feed=self.config['phishing_enabled'] and self.config['phishing_feed']
        if self.enabled_sources(): self.load_domains(True,force)
        install=self.config['auto_install'] and self.config['update_check']
        cancel=self.update_cancel
        if not check and not feed: return
        self.security_busy=True; self.security_last=time.monotonic(); self.security_message='Checking upstream releases and enabled lists…'
        signal=self.security_signals; path=self.data/'phishing_feed.txt'
        def worker():
            lines=[]; newer=False
            if check:
                try:
                    update = (' Check for a new Windows package at https://github.com/mooshs/Froggo/releases/latest'
                              if (Path(__file__).parent/'runtime'/'python.exe').exists()
                              else ' Close Froggo and run UpdateEngine.bat.')
                    latest,newer=check_release(PySide6.__version__); lines.append(f'Installed PySide6: {PySide6.__version__}; latest stable on PyPI: {latest}.'+(' Update available.'+update if newer else ' No newer package reported; this does not establish security.'))
                except Exception as exc: lines.append(f'Release check failed: {exc}')
                try:
                    report,available=check_app(install,cancel)
                    newer=newer or available
                    lines.append(report)
                except Exception as exc:
                    lines.append(f'Froggo update check failed: {exc}')
            if feed:
                try: lines.append(update_feed(path,force))
                except Exception as exc: lines.append(f'Phishing update failed (previous cache retained): {exc}')
            try: signal.finished.emit('\n'.join(lines),newer)
            except RuntimeError: pass
        threading.Thread(target=worker,daemon=True).start()
    def security_finished(self,message,newer):
        self.security_busy=False; self.security_message=message; self.load_phishing()
        if newer: self.notify('Update available — Tools → Internet Options → Security',15000)
        if getattr(self,'security_label',None) is not None: self.security_label.setText(message)
    def import_phishing(self):
        if self.private: QMessageBox.information(self,'Private window','Import phishing lists from a normal profile window.'); return
        path,_=QFileDialog.getOpenFileName(self,'Import known phishing URLs','','Text (*.txt);;All files (*)')
        if not path: return
        try:
            p=Path(path)
            if p.stat().st_size>4*1024*1024: raise ValueError('Maximum 4 MiB')
            text=p.read_text(encoding='utf-8-sig'); entries=phishing_urls(text)
            if not entries: raise ValueError('No valid HTTP(S) URLs found')
            atomic_write(self.data/'phishing_custom.txt','\n'.join(sorted(entries))); self.load_phishing()
            QMessageBox.information(self,'Phishing list',f'{len(entries)} known URLs loaded. Previous custom list replaced.')
        except (OSError,ValueError,UnicodeError) as exc: QMessageBox.warning(self,'Import failed',str(exc))
    def start_session(self):
        saved=self.config['session'] if self.config['restore_session'] and not self.private else []
        active = self.config['session_active']
        if self.recovery_tabs and (self.unclean or not saved):
            saved, active = self.recovery_tabs, self.recovery_active
        opened = []
        for entry in saved:
            v=self.new_tab(entry['url'],container=entry.get('container',''))
            self.restore_flags(v,entry)
            opened.append(v)
        if saved:
            self.order_tabs()
            self.tabs.setCurrentWidget(opened[max(0,min(len(saved)-1,active))])
        else: self.new_tab(self.home())
        self.restoring=False; self.schedule_session()
        self.tabs.currentChanged.connect(self.schedule_session); self.tabs.tabBar().tabMoved.connect(self.schedule_session)
    def schedule_session(self,*_):
        if not self.closing and not self.private and not self.restoring: self.session_timer.start()
    def persist_session(self):
        if self.closing or self.private or self.restoring: return
        if not self.config['restore_session']: self.config['session']=[]; self.config['session_active']=0
        else:
            entries=[]; active=0
            for i in range(self.tabs.count()):
                v=self.tabs.widget(i); url=v.url().toString() or getattr(v,'frog_pending_url','')
                if session_url(url):
                    if i==self.tabs.currentIndex(): active=len(entries)
                    entries.append(tab_record(url,v.frog_group,v.pinned,v.page().isAudioMuted(),v.container))
            if getattr(self,'pane',None):
                _,v,i=self.pane
                url=v.url().toString()
                if session_url(url):
                    entries.insert(i,tab_record(url,v.frog_group,v.pinned,v.page().isAudioMuted(),v.container))
                    if i<=active: active+=1
            self.config['session'], self.config['session_active'] = session_snapshot(entries, active)
        self.update_backup()
        self.save()
    def note_history(self,v,ok):
        if self.closing: return
        if ok and not self.private and self.config['history_enabled']:
            new=append_history(self.config['history'],v.url().toString(),v.title())
            if new is not self.config['history']: self.config['history']=new; self.save()
        self.schedule_session()
    def history_manager(self):
        d=QDialog(self); d.setWindowTitle('Browsing history'); d.resize(760,480); layout=QVBoxLayout(d)
        search=QLineEdit(); search.setPlaceholderText('Filter by title or URL'); layout.addWidget(search); listing=QListWidget(); layout.addWidget(listing)
        def populate():
            listing.clear(); query=search.text().casefold()
            for x in self.config['history'] if not self.private else []:
                title=str(x.get('title','')); url=x['url']
                if query not in (title+' '+url).casefold(): continue
                try: date=datetime.fromtimestamp(float(x.get('time',0))).strftime('%Y-%m-%d %H:%M')
                except (ValueError,TypeError,OverflowError,OSError): date=''
                item=QListWidgetItem(f'{date}  {title}\n{url}'); item.setData(Qt.ItemDataRole.UserRole,url); listing.addItem(item)
        def open_item(item): self.new_tab(item.data(Qt.ItemDataRole.UserRole)); d.accept()
        def clear():
            if QMessageBox.question(d,'Clear history','Remove all saved browsing history?')==QMessageBox.StandardButton.Yes: self.config['history']=[]; self.matches.setStringList([]); self.save(); populate()
        search.textChanged.connect(populate); listing.itemDoubleClicked.connect(open_item); populate()
        self.buttons(layout,[('Open selected',lambda:open_item(listing.currentItem()) if listing.currentItem() else None),('Clear history',clear),('Close',d.accept)]); d.exec()
    def remember_closed(self,v):
        url=v.url().toString() or getattr(v,'frog_pending_url','')
        if session_url(url): self.closed_tabs.insert(0,tab_record(url,v.frog_group,v.pinned,v.page().isAudioMuted(),v.container)); del self.closed_tabs[30:]
    def reopen_closed(self):
        if not self.closed_tabs: self.notify('No recently closed tabs',3000); return
        x=self.closed_tabs.pop(0); v=self.new_tab(x['url'],container=x.get('container','')); self.restore_flags(v,x); self.order_tabs(); self.schedule_session()
    def recent_menu(self):
        self.recent_menu_widget.clear()
        for x in self.closed_tabs:
            self.action(self.recent_menu_widget,x['url'][:100],lambda _=False,e=x:self.reopen_entry(e))
        if not self.closed_tabs: self.recent_menu_widget.addAction('(Empty)').setEnabled(False)
    def reopen_entry(self,e):
        if e in self.closed_tabs: self.closed_tabs.remove(e); v=self.new_tab(e['url'],container=e.get('container','')); self.restore_flags(v,e); self.order_tabs(); self.schedule_session()
    def tab_context(self,pos):
        i=self.tabs.tabBar().tabAt(pos)
        self.tab_menu(i,self.tabs.tabBar().mapToGlobal(pos))
    def set_group(self,v,group):
        if self.tabs.indexOf(v)<0: return
        v.frog_group=group[:40].strip(); self.title_changed(v,v.title()); self.schedule_session()
    def assign_group(self,v):
        group,ok=QInputDialog.getText(self,'Tab group','Group name (empty = none):',text=getattr(v,'frog_group',''))
        if ok: self.set_group(v,group)
    def groups_manager(self):
        d=QDialog(self); d.setWindowTitle('Tab groups'); d.resize(550,420); layout=QVBoxLayout(d); listing=QListWidget(); layout.addWidget(listing)
        def populate():
            listing.clear()
            views=[self.tabs.widget(i) for i in range(self.tabs.count())]; views.sort(key=lambda v:getattr(v,'frog_group','').casefold())
            for v in views:
                item=QListWidgetItem(f"[{getattr(v,'frog_group','') or 'Ungrouped'}] {v.title() or v.url().toString()}"); item.setData(Qt.ItemDataRole.UserRole,self.tabs.indexOf(v)); listing.addItem(item)
        def select():
            if listing.currentItem(): self.tabs.setCurrentIndex(listing.currentItem().data(Qt.ItemDataRole.UserRole)); d.accept()
        def regroup():
            if listing.currentItem(): self.assign_group(self.tabs.widget(listing.currentItem().data(Qt.ItemDataRole.UserRole))); populate()
        def arrange():
            bar=self.tabs.tabBar(); ordered=sorted([self.tabs.widget(i) for i in range(self.tabs.count())],key=lambda v:getattr(v,'frog_group','').casefold())
            for i,v in enumerate(ordered): bar.moveTab(self.tabs.indexOf(v),i)
            populate()
        listing.itemDoubleClicked.connect(lambda _:select()); populate(); self.buttons(layout,[('Switch to tab',select),('Change group',regroup),('Arrange by group',arrange),('Close',d.accept)]); d.exec()
    def profile_manager(self):
        if self.private: QMessageBox.information(self,'Private window','Manage profiles from a normal window.'); return
        root=self.base_data/'profiles'; root.mkdir(exist_ok=True); names=['default']
        for p in sorted(root.iterdir()):
            try:
                if p.is_dir() and profile_id(p.name)==p.name and p.name!='default': names.append(p.name)
            except ValueError: pass
        name,ok=QInputDialog.getItem(self,'User profiles',f'Current: {self.profile_name}. Choose or type a new profile:',names,0,True)
        if not ok: return
        try:
            name=profile_id(name.strip())
            if name==self.profile_name: return
            subprocess.Popen([sys.executable,str(Path(__file__).parent/'froggo.py'),'--profile',name],cwd=str(Path(__file__).parent))
        except (OSError,ValueError) as exc: QMessageBox.warning(self,'Profile',str(exc))
    def record_download(self,request,path):
        entry={'path':str(path),'received':0,'total':0,'state':'DownloadInProgress','time':time.time()}
        self.config['downloads'].insert(0,entry); self.download_jobs[id(entry)]=request
        self.config['downloads']=[e for i,e in enumerate(self.config['downloads']) if i<200 or id(e) in self.download_jobs]
        def refresh():
            entry.update(received=request.receivedBytes(),total=request.totalBytes(),state=request.state().name,paused=request.isPaused())
            if request.isFinished() or entry['state'] in ('DownloadCompleted','DownloadCancelled','DownloadInterrupted'):
                if self.download_jobs.pop(id(entry),None) is not None:
                    if entry['state']=='DownloadInterrupted': self.play_scientist('download_failed')
                    if entry['state']=='DownloadCompleted' and self.config.get('defender_scan'):
                        self.scan_completed(path)
                self.save()
        request.receivedBytesChanged.connect(refresh); request.totalBytesChanged.connect(refresh); request.stateChanged.connect(refresh); request.isPausedChanged.connect(refresh); self.save()
    def download_manager(self):
        d=QDialog(self); d.setWindowTitle('Downloads'); d.resize(720,420); layout=QVBoxLayout(d); listing=QListWidget(); layout.addWidget(listing)
        # Keep references to the entries actually shown until the next refresh.
        displayed = []
        def selected():
            row = listing.currentRow()
            return displayed[row] if 0 <= row < len(displayed) else None
        def populate():
            old = selected()
            scroll = listing.verticalScrollBar().value()
            listing.clear()
            displayed[:] = self.config['downloads']
            for row, e in enumerate(displayed):
                received=e.get('received',0); total=e.get('total',0); state=e.get('state','Unknown'); progress=f'{received:,} / {total:,} bytes' if isinstance(total,int) and total>0 and isinstance(received,int) else f'{received} bytes'
                if state == 'DownloadInProgress':
                    if id(e) not in self.download_jobs: state='Interrupted (previous session)'
                    elif e.get('paused'): state='Paused'
                listing.addItem(f"{Path(e['path']).name}\n{state} · {progress}")
                if e is old:
                    listing.setCurrentRow(row)
            listing.verticalScrollBar().setValue(scroll)
        def operate(mode):
            e=selected(); job=self.download_jobs.get(id(e))
            if job:
                if mode=='cancel': job.cancel()
                elif job.isPaused(): job.resume()
                else: job.pause()
            populate()
        def reveal():
            e=selected()
            if e:
                folder=Path(e['path']).parent
                if folder.is_dir(): QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        def clear():
            self.config['downloads']=[e for e in self.config['downloads'] if id(e) in self.download_jobs]; self.save(); populate()
        t=QTimer(d); t.timeout.connect(populate); t.start(500); populate(); self.buttons(layout,[('Pause / resume',lambda:operate('pause')),('Cancel',lambda:operate('cancel')),('Show folder',reveal),('Clear finished',clear),('Close',d.accept)])
        try:
            d.exec()
        finally:
            t.stop()
            d.deleteLater()
    def bookmark_manager(self):
        d=QDialog(self); d.setWindowTitle('Favorites manager'); d.resize(720,450); layout=QVBoxLayout(d); listing=QListWidget(); layout.addWidget(listing)
        def populate():
            listing.clear()
            for b in self.config['bookmarks']: listing.addItem(f"[{b.get('folder') or 'Favorites'}] {b['title']}\n{b['url']}")
        def edit():
            i=listing.currentRow()
            if i<0: return
            b=self.config['bookmarks'][i]; folder,ok=QInputDialog.getText(d,'Move favorite','Folder path (e.g. Games/Retro):',text=b.get('folder',''))
            if ok: b['folder']=folder.strip('/')[:300]; self.save(); populate()
        def remove():
            i=listing.currentRow()
            if i>=0: self.config['bookmarks'].pop(i); self.save(); populate()
        def load():
            path,_=QFileDialog.getOpenFileName(d,'Import bookmarks','','HTML bookmarks (*.html *.htm)')
            if path:
                try:
                    existing = self.config['bookmarks']
                    merged, skipped = merge_bookmarks(existing, import_bookmarks(path))
                    self.config['bookmarks'] = merged
                    self.save()
                    populate()
                    message = f'Added {len(merged)-len(existing)} favorites.'
                    if skipped:
                        message += f' Skipped {skipped} because the favorites list is full.'
                    QMessageBox.information(d,'Import',message)
                except (OSError,ValueError) as exc: QMessageBox.warning(d,'Import failed',str(exc))
        def open_item():
            i=listing.currentRow()
            if i>=0: self.new_tab(self.config['bookmarks'][i]['url']); d.accept()
        populate(); listing.itemDoubleClicked.connect(lambda _:open_item()); self.buttons(layout,[('Open',open_item),('Move to folder',edit),('Remove',remove),('Import HTML',load),('Close',d.accept)]); d.exec()
    @staticmethod
    def buttons(layout,pairs):
        row=QHBoxLayout()
        for label,fn in pairs:
            b=QPushButton(label); b.clicked.connect(fn); row.addWidget(b)
        layout.addLayout(row)
    def toolbar_config(self):
        self.arrange_toolbar()
        modern=self.config['theme'] in MODERN_THEMES
        self.menuBar().setVisible(not modern)
        self.address_label.setVisible(not modern)
        self.search_label.setVisible(not modern)
        for name,toolbar in self.toolbars.items():
            toolbar.setVisible(name=='Address' or (not modern and name not in self.config['toolbar_hidden']))
            toolbar.toggleViewAction().setEnabled(name!='Address' and not modern)
        address=self.toolbars['Address']
        icons=[a for a,_,_ in self.nav_icons]
        for a in icons:
            address.removeAction(a)
        if modern:
            for a in self.toolbars['Standard Buttons'].actions():
                if a in icons: address.insertAction(self.modern_anchor,a)
        for name,action in self.toolbar_actions.items(): action.setVisible(name not in self.config['toolbar_buttons'])
    def settings_dialog(self):
        d=QDialog(self); d.setWindowTitle('Froggo — Internet Options'); d.resize(770,560); outer=QVBoxLayout(d)
        tabs=QTabWidget(); outer.addWidget(tabs); controls={}
        def page(name):
            w=QWidget(); layout=QVBoxLayout(w); form=QFormLayout(); layout.addLayout(form); layout.addStretch(); tabs.addTab(w,name); return layout,form
        def checkbox(form,key,label):
            b=QCheckBox(label); b.setChecked(self.config[key]); form.addRow(b); controls[key]=b; return b
        def combo(form,key,label,items):
            b=QComboBox(); b.addItems(items); b.setCurrentText(self.config[key]); form.addRow(label,b); controls[key]=b; return b
        def field(form,key,label):
            b=QLineEdit(self.config[key]); form.addRow(label,b); controls[key]=b; return b
        def number(form,key,label):
            b=QSpinBox(); b.setRange(0,100); b.setSuffix('%'); b.setValue(self.config[key]); form.addRow(label,b); controls[key]=b; return b
        def note(layout,text):
            b=QLabel(text); b.setWordWrap(True); layout.insertWidget(layout.count()-1,b)
        g,f=page('General'); checkbox(f,'restore_session','Restore normal-window tabs on startup'); checkbox(f,'history_enabled','Save browsing history (normal windows only)'); combo(f,'new_tab_mode','New tab / Home',list(HOME_MODES)); field(f,'new_tab_url','Custom URL (HTTPS)'); checkbox(f,'fast_new_tabs','Fast local new tabs when Home is Google'); note(g,'Froggo home loads locally. If you choose Google homepage, disable fast local tabs to open Google on every new tab. Search engine settings are independent. Session restoration saves up to 100 URLs and group names locally. Recently closed tabs and private browsing history are memory-only.'); self.buttons(g,[('History',self.history_manager),('Downloads',self.download_manager),('Profiles',self.profile_manager)])
        g,f=page('Security'); checkbox(f,'https_only','HTTPS-only navigation'); checkbox(f,'javascript','Enable JavaScript'); checkbox(f,'update_check','Check GitHub and PyPI for updates automatically'); checkbox(f,'phishing_enabled','Block known phishing URLs'); feed=checkbox(f,'phishing_feed','Use OpenPhish community feed (personal use; terms apply)'); note(g,'OpenPhish is optional: local exact-URL matching is limited to known entries, not Google Safe Browsing. No visited URL is sent. Read https://openphish.com/terms.html before enabling.'); note(g,'Version checks cannot guarantee that Chromium is fully patched. See Privacy and security for update installation options.'); self.security_label=QLabel(self.security_message); self.security_label.setTextFormat(Qt.TextFormat.PlainText); self.security_label.setWordWrap(True); g.insertWidget(g.count()-1,self.security_label); self.buttons(g,[('Check now',lambda:self.check_security(True)),('Import phishing list',self.import_phishing),('Feed terms',lambda:self.new_tab(TERMS_URL)),('Qt advisories',lambda:self.new_tab('https://www.qt.io/blog/tag/security'))])
        g,f=page('Adblocking'); checkbox(f,'blocking','Block ads and trackers'); checkbox(f,'cosmetic','Hide matching page elements'); checkbox(f,'filter_auto','Automatically update filter lists'); checkbox(f,'youtube_video_experimental','Experimental YouTube video-ad filtering'); note(g,'Experimental video filtering can affect playback. Turn it off and reload if videos fail. Sponsored page elements are filtered separately.'); self.buttons(g,[('Subscriptions',self.filter_options),('Filter status',self.filter_status),('Blocked requests',self.show_blocked)]); note(g,'Settings in this window apply when you press OK. Subscription and manager actions apply immediately.')
        g,f=page('Appearance'); combo(f,'theme','Theme',list(PALETTES)); hidden={}; buttons={}
        for name in self.toolbars:
            if name=='Address': continue
            b=QCheckBox('Show '+name+' toolbar'); b.setChecked(name not in self.config['toolbar_hidden']); f.addRow(b); hidden[name]=b
        for name in self.toolbar_actions:
            b=QCheckBox(name); b.setChecked(name not in self.config['toolbar_buttons']); buttons[name]=b
        row=QHBoxLayout(); col1=QVBoxLayout(); col2=QVBoxLayout()
        for i,b in enumerate(buttons.values()): (col1 if i%2==0 else col2).addWidget(b)
        row.addLayout(col1); row.addLayout(col2); g.insertLayout(g.count()-1,row); note(g,'Address bar remains available for safety. Hide individual toolbar buttons or entire optional toolbars.')
        g,f=page('Sounds'); checkbox(f,'ui_sounds','Enable UI sounds (Half-Life themes or custom pack)'); checkbox(f,'scientist_sounds','Enable scientist reactions'); checkbox(f,'scientist_extreme','Extreme scientist mode'); checkbox(f,'scientist_in_page','React to webpage clicks, typing, scrolling and navigation'); number(f,'scientist_frequency','Reaction frequency'); number(f,'scientist_volume','Scientist volume'); pack=checkbox(f,'custom_sound_pack','Use imported sound pack'); note(g,'Tab-close screams keep priority over other sounds, even at low reaction frequency. Zero volume mutes scientist reactions. Import a folder containing named PCM WAV files; missing files use defaults.'); self.buttons(g,[('Import pack…',self.import_pack),('Soundboard',self.scientist_soundboard)])
        g,f=page('Search'); combo(f,'search_engine','Search engine',[*ENGINES,CUSTOM]); field(f,'custom_search','Custom HTTPS template ({query})'); note(g,'Your selected provider receives search queries. The search box and address searches use this choice.')
        if self.private:
            for key in ('restore_session','history_enabled','update_check','phishing_feed','custom_sound_pack'): controls[key].setEnabled(False)
        box=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel); outer.addWidget(box)
        def accept():
            values={k:(v.isChecked() if isinstance(v,QCheckBox) else v.currentText() if isinstance(v,QComboBox) else v.value() if isinstance(v,QSpinBox) else v.text().strip()) for k,v in controls.items()}
            try:
                if values['search_engine']==CUSTOM: validate_template(values['custom_search'])
                if values['new_tab_mode']=='Custom URL' and (not web_url(values['new_tab_url']) or not values['new_tab_url'].lower().startswith('https://')): raise ValueError('Custom new tab must be a valid HTTPS URL.')
            except ValueError as exc: QMessageBox.warning(d,'Invalid setting',str(exc)); return
            if values['phishing_feed'] and not self.config['phishing_feed']:
                if QMessageBox.question(d,'OpenPhish terms','Enable the optional community feed? By enabling it you agree to its terms at https://openphish.com/terms.html (personal use).')!=QMessageBox.StandardButton.Yes: return
            old=self.config.copy(); self.config.update(values); self.config['toolbar_hidden']=[k for k,b in hidden.items() if not b.isChecked()]; self.config['toolbar_buttons']=[k for k,b in buttons.items() if not b.isChecked()]
            self.search.setPlaceholderText('Search '+self.config['search_engine']); self.configure_sounds(); self.set_theme(self.config['theme']); self.toolbar_config(); self.apply_rules(); self.apply_settings(); self.load_phishing(); self.sync_menu_checks(); self.persist_session(); self.save(); self.update_status()
            if any(old[k]!=self.config[k] for k in ('blocking','cosmetic','javascript','https_only','youtube_video_experimental')): self.reload_tabs()
            if not self.private and old['update_check'] and not self.config['update_check']:
                self.cancel_update()
            if self.config['filter_auto']: self.auto_filters()
            if self.config['update_check'] or self.config['phishing_feed']:
                if self.config['phishing_feed'] and not old['phishing_feed']: self.security_last=0
                self.check_security(False)
            d.accept()
        box.accepted.connect(accept); box.rejected.connect(d.reject); d.exec(); self.security_label=None
    def sync_menu_checks(self):
        for key,a in self.check_actions.items():
            previous=a.blockSignals(True); a.setChecked(self.config[key]); a.blockSignals(previous)
        for a in self.theme_group.actions(): a.setChecked(a.text()==self.config['theme'])
    def import_pack(self):
        if self.private: QMessageBox.information(self,'Private window','Import sound packs from a normal window.'); return
        path=QFileDialog.getExistingDirectory(self,'Select sound pack folder')
        if path:
            try:
                count=install_sound_pack(path,self.data/'sound_pack'); QMessageBox.information(self,'Sound pack',f'{count} WAV files imported. Enable the custom sound pack checkbox and press OK to use them.')
            except Exception as exc: QMessageBox.warning(self,'Import failed',str(exc))
