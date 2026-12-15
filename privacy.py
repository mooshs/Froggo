"""Froggo's native privacy dashboard and per-window privacy controls."""
from pathlib import Path
import threading
from PySide6.QtCore import QTimer, Qt, QUrl, QObject, Signal
from PySide6.QtWidgets import (QDialog,QCheckBox,QComboBox,QDialogButtonBox,QFormLayout,
                               QLabel,QMessageBox,QPushButton,QSpinBox,QTabWidget,QVBoxLayout,QWidget)
from PySide6.QtWebEngineCore import QWebEngineScript
from protections import SOURCES, defender_scan, domain_lists, expire_history
from updates import ROOT, base_folder

GPC_SCRIPT = """(()=>{if(location.protocol==='https:' || location.protocol==='http:')
Object.defineProperty(Navigator.prototype,'globalPrivacyControl',{get:()=>true,configurable:true});})()"""


class Signals(QObject):
    lists=Signal(object,object)
    scan=Signal(str)


def cookie_allowed(request, restricted):
    return not (restricted and request.thirdParty)


def site_origin(url):
    # Build a fresh origin. QUrl.adjusted rejects UrlFormattingOption in PySide 6.12.
    result=QUrl()
    result.setScheme(url.scheme())
    result.setHost(url.host())
    default=443 if url.scheme()=='https' else 80
    if url.port(default)!=default:
        result.setPort(url.port())
    return result


class Privacy:
    def init_privacy(self):
        self.domains={}
        self.update_cancel=threading.Event()
        self.policy_signals=Signals(self)
        self.policy_signals.lists.connect(self.accept_domains)
        self.policy_signals.scan.connect(lambda text:self.notify(text,12000))
        self.cookie_index={}
        self.cookie_indexes={self.profile:self.cookie_index}
        store=self.profile.cookieStore()
        store.cookieAdded.connect(self.remember_cookie)
        store.cookieRemoved.connect(self.forget_cookie)
        store.loadAllCookies()
        self.apply_privacy()
        self.prune_history()
        if self.enabled_sources():
            self.load_domains(False)

    def remember_cookie(self,c):
        self.cookie_index[(c.domain(),c.path(),bytes(c.name()))]=c

    def forget_cookie(self,c):
        self.cookie_index.pop((c.domain(),c.path(),bytes(c.name())),None)

    def enabled_sources(self):
        return tuple(key for key in SOURCES if self.config[key] and self.config['phishing_enabled'])

    def load_domains(self,refresh,force=False):
        keys=self.enabled_sources()
        if not keys:
            return
        signals=self.policy_signals
        directory=self.data
        def worker():
            result,messages=domain_lists(directory,keys,refresh,force)
            try: signals.lists.emit(result,messages)
            except RuntimeError: pass
        threading.Thread(target=worker,daemon=True).start()

    def accept_domains(self,result,messages):
        self.domains.update(result)
        self.load_phishing()
        self.domain_status='\n'.join(messages)

    def apply_privacy(self):
        for p in self.contexts.values(): self.profile_privacy(p)

    def profile_privacy(self,p):
        self.banner_script(p)
        c=self.config
        strict=c['tracking_mode']=='Strict'
        restrict=c['restrict_third_party'] or strict
        p.cookieStore().setCookieFilter(lambda request:cookie_allowed(request,restrict))
        self.interceptor.privacy=(c['global_privacy'],strict)
        scripts=p.scripts()
        for script in scripts.find('froggo-gpc'):
            scripts.remove(script)
        if c['global_privacy']:
            script=QWebEngineScript()
            script.setName('froggo-gpc')
            script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
            script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld.value)
            script.setRunsOnSubFrames(True)
            script.setSourceCode(GPC_SCRIPT)
            scripts.insert(script)

    def prune_history(self):
        if self.private: return
        old=self.config['history']
        new=expire_history(old,self.config['history_days'])
        if len(new)!=len(old):
            self.config['history']=new
            if hasattr(self,'matches'): self.matches.setStringList([])
            self.save()

    def clear_on_exit(self):
        if self.private: return
        c=self.config
        if c['clear_history_exit']:
            c['history']=[]
            for p in self.contexts.values(): p.clearAllVisitedLinks()
        if c['clear_downloads_exit']: c['downloads']=[]
        if c['clear_sessions_exit']:
            c.update(session=[],session_active=0)
            for path in (self.previous,self.backup):
                try: path.unlink(missing_ok=True)
                except OSError as exc: QMessageBox.warning(self,'Session cleanup',str(exc))
        for p in self.contexts.values():
            if c['clear_cookies_exit']: p.cookieStore().deleteAllCookies()
            if c['clear_cache_exit']: p.clearHttpCache()
        self.save()

    def clear_current_site(self):
        view=self.view()
        url=view.url()
        host=url.host(QUrl.ComponentFormattingOption.FullyEncoded)
        if not host or url.scheme() not in ('https','http'):
            self.notify('Open a website to clear its data.',5000)
            return
        origin=site_origin(url)
        cookies=[]
        for cookie in self.cookie_indexes[self.tab_profile(view)].values():
            domain=cookie.domain().lower()
            if host==domain.lstrip('.') or (domain.startswith('.') and host.endswith(domain)):
                cookies.append(cookie)
        message=(f'Remove {len(cookies)} known cookies for {host}, including shared parent cookies? '
                 'Also clear local and session storage for the open origin. Other subdomains may sign out. '
                 'IndexedDB, service workers and HTTP cache are not removed.')
        if QMessageBox.question(self,'Clear site data',message,QMessageBox.StandardButton.Yes|
                QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
            return
        if self.view() is not view or view.url()!=url: return
        store=self.tab_profile(view).cookieStore()
        for cookie in cookies: store.deleteCookie(cookie,origin)
        import json
        code="""(()=>{if(location.origin!==ORIGIN)return false;
            try{localStorage.clear();sessionStorage.clear();return true}catch{return false}})()"""
        code=code.replace('ORIGIN',json.dumps(origin.toString(QUrl.ComponentFormattingOption.FullyEncoded)))
        view.page().runJavaScript(code,QWebEngineScript.ScriptWorldId.ApplicationWorld.value,
            lambda ok:self.notify('Cookie deletion requested. '+('Web storage cleared.' if ok else 'Web storage could not be cleared.'),7000))

    def warn_site(self,page,url,reason,hard):
        if self.tabs.indexOf(page.parent())<0: return
        d=QDialog(self)
        d.setWindowTitle('Froggo site protection')
        d.setMinimumWidth(460)
        box=QVBoxLayout(d)
        for text in ('Navigation blocked' if hard else 'Check this address carefully',
                     url.host(),reason,'Avoid entering credentials or downloading files from an unexpected site.'):
            label=QLabel()
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setText(text)
            label.setWordWrap(True)
            box.addWidget(label)
        if not hard:
            proceed=QPushButton('Visit once anyway')
            proceed.setAutoDefault(False)
            proceed.clicked.connect(d.accept)
            box.addWidget(proceed)
        safe=QPushButton('Stay on current page')
        safe.setDefault(True)
        safe.clicked.connect(d.reject)
        box.addWidget(safe)
        if d.exec() and not hard and page.parent() is self.view():
            page.approved_once=url.toString()
            page.setUrl(url)
        d.deleteLater()

    def scan_completed(self,path):
        signal=self.policy_signals.scan
        def worker():
            try:
                defender_scan(path)
                text='Defender scan requested. Check Windows Security for findings.'
            except Exception:
                text='Defender scan failed or unavailable. Check Windows Security before opening this download.'
            try: signal.emit(text)
            except RuntimeError: pass
        threading.Thread(target=worker,daemon=True).start()

    def cancel_update(self):
        self.update_cancel.set()
        self.update_cancel=threading.Event()
        try: (base_folder()/'.froggo-updates/pending.json').unlink(missing_ok=True)
        except OSError as exc: QMessageBox.warning(self,'Update',str(exc))

    def privacy_dashboard(self):
        d=QDialog(self)
        d.setWindowTitle('Privacy and security')
        d.resize(660,510)
        outer=QVBoxLayout(d)
        c=self.config
        outer.addWidget(QLabel(f'{self.interceptor.total():,} requests blocked  |  {len(self.cookie_indexes[self.tab_profile(self.view())]):,} cookies in memory  |  '
                               +('Private window' if self.private else f"{len(c['history']):,} history entries")))
        tabs=QTabWidget()
        outer.addWidget(tabs)
        checks={}
        def section(title):
            page=QWidget()
            tabs.addTab(page,title)
            return QFormLayout(page)
        def check(key,text,normal=False):
            box=QCheckBox(text)
            box.setChecked(c[key])
            box.setEnabled(not (normal and self.private))
            checks[key]=box
            form.addRow(box)
        def note(text):
            label=QLabel()
            label.setTextFormat(Qt.TextFormat.PlainText)
            label.setText(text)
            label.setWordWrap(True)
            form.addRow(label)
        def button(label,callback):
            b=QPushButton(label)
            b.clicked.connect(callback)
            form.addRow(b)
        form=section('Tracking')
        mode=QComboBox()
        mode.addItems(['Standard','Strict'])
        mode.setCurrentText(c['tracking_mode'])
        form.addRow('Tracking protection',mode)
        note('Strict restricts third-party storage and blocks cross-site pings. Some sign-ins and embedded content may stop working. Existing ad filter settings remain separate.')
        check('restrict_third_party','Restrict third-party cookies and storage in Standard mode')
        check('global_privacy','Send Global Privacy Control (GPC)')
        note('GPC signals a privacy preference. Sites decide how they respond. Reload open pages after changing these options.')
        button('Clear cookies and web storage for this site',self.clear_current_site)
        button('Site permissions',self.permissions_dialog)
        button('Blocked requests',self.show_blocked)
        form=section('Local data')
        note('Windows DPAPI protects Froggo settings, history, bookmarks and session files. Chromium data uses separate storage. Other apps under this Windows account may still access data.')
        days=QSpinBox()
        days.setRange(0,3650)
        days.setSpecialValueText('No age limit')
        days.setValue(c['history_days'])
        days.setEnabled(not self.private)
        form.addRow('Expire history after days',days)
        note('On normal window close')
        for key,label in [('history','Browsing history'),('sessions','Session and backup tabs'),
                          ('downloads','Download records (keep files)'),('cookies','Cookies'),('cache','HTTP cache')]:
            check('clear_'+key+'_exit','Clear '+label,True)
        note('Cookie and cache deletion is asynchronous. Closing after a crash cannot run cleanup.')
        form=section('Protection')
        check('warn_lookalikes','Warn about suspicious domains and deceptive addresses')
        check('risk_warnings','Warn before saving potentially dangerous files')
        check('defender_scan','Request Microsoft Defender scans after downloads')
        note('Scanning is optional and does not prevent opening a file. Windows Security controls detection, quarantine and cloud settings.')
        check('phishing_enabled','Block known phishing URLs and enabled domain lists')
        check('phishing_domains','Phishing.Database domain feed (GitHub)',True)
        check('malware_domains','HaGeZi TIF Mini domain feed (jsDelivr)',True)
        note('Opt-in lists download in full and match locally. Lists can miss threats or block legitimate sites. Private windows use cached lists only.')
        note(getattr(self,'domain_status','No extra domain lists loaded yet.'))
        form=section('Updates')
        check('update_check','Check GitHub releases and PyPI for updates',True)
        check('auto_install','Stage verified stable Froggo updates for the next start',True)
        checks['auto_install'].setEnabled(not self.private and (ROOT/'runtime/python.exe').is_file())
        note('Automatic installation applies to this portable installation across profiles. It requires release checks. Use Rollback.bat with all windows closed to return to the previous application version. Profiles are not rolled back.')
        status=QLabel(self.security_message)
        status.setTextFormat(Qt.TextFormat.PlainText)
        status.setWordWrap(True)
        form.addRow(status)
        self.security_signals.finished.connect(status.setText)
        button('Check now',lambda:self.check_security(True))
        controls=QDialogButtonBox(QDialogButtonBox.StandardButton.Ok|QDialogButtonBox.StandardButton.Cancel)
        controls.accepted.connect(d.accept)
        controls.rejected.connect(d.reject)
        outer.addWidget(controls)
        if d.exec():
            values={k:b.isChecked() for k,b in checks.items() if b.isEnabled()}
            if not self.private and days.value() and (c['history_days']==0 or days.value()<c['history_days']):
                if QMessageBox.question(self,'Expire history','Permanently remove older history now?',QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                    d.deleteLater()
                    return
            old_sources=self.enabled_sources()
            c.update(values,history_days=days.value(),tracking_mode=mode.currentText())
            self.prune_history()
            self.apply_privacy()
            self.load_phishing()
            if self.private and old_sources!=self.enabled_sources(): self.load_domains(False)
            if not self.private:
                if not c['update_check'] or not c['auto_install']:
                    self.cancel_update()
                self.save()
                self.security_last=0
                self.check_security()
        d.deleteLater()
