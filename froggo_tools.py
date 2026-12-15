"""Tools for the local home page, command palette and privacy preferences."""
import ctypes
import datetime
import ipaddress
import secrets
import string
import time
import wave
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from PySide6.QtCore import Qt, QTimer, QUrl, QEvent
from PySide6.QtWidgets import (QDialog,QDialogButtonBox,QCheckBox,QVBoxLayout,
    QLabel,QLineEdit,QListWidget,QMessageBox,QInputDialog,QFileDialog,QToolTip)
from PySide6.QtWebEngineCore import QWebEngineScript
from profile_crypto import write_private

REJECT = r"""(() => {
 if (location.protocol!=='https:' || window!==top) return;
 const targets = [
   '#onetrust-banner-sdk button#onetrust-reject-all-handler',
   '#CybotCookiebotDialog #CybotCookiebotDialogBodyButtonDecline',
   '#didomi-host button#didomi-notice-disagree-button',
   '.cky-consent-container button.cky-btn-reject'
 ];
 const reject = () => {
   for (const selector of targets) {
     const b=document.querySelector(selector);
     if (!b || !b.checkVisibility({visibilityProperty:true,opacityProperty:true}) ||
         b.form || b.closest('form') || b.disabled || b.hasAttribute('href')) continue;
     if (/^(reject( all)?( cookies)?|decline( all)?|deny all|necessary only|only necessary cookies)$/i.test(b.innerText.trim())) {
       b.click(); return true;
     }
   }
   return false;
 };
 if (!reject()) {
   let attempts=0;
   const timer=setInterval(()=>{if (++attempts>=20 || reject()) clearInterval(timer)},500);
 }
})()"""

FILL = r"""([site,user,secret]) => {
 if (location.origin!==site || location.protocol!=='https:' || top!==window) return false;
 const visible = e => !e.disabled && !e.readOnly && e.getBoundingClientRect().width>0 &&
   e.getBoundingClientRect().height>0 && e.checkVisibility({visibilityProperty:true,opacityProperty:true});
 const fields = [...document.querySelectorAll('input[type=password]')].filter(visible);
 if (fields.length!==1) return false;
 const pass=fields[0], form=pass.form;
 if (!form || pass.autocomplete==='new-password' || new URL(form.action).origin!==site ||
     form.method.toLowerCase()!=='post') return false;
 const users=[...form.elements].filter(e=>e instanceof HTMLInputElement &&
    ['email','text'].includes(e.type) && visible(e));
 if (users.length!==1 || (users[0].value && users[0].value!==user)) return false;
 users[0].value=user;
 pass.value=secret;
 for (const field of [users[0],pass]) field.dispatchEvent(new Event('input',{bubbles:true}));
 return true;
}"""


def generate_password():
    groups=[string.ascii_lowercase,string.ascii_uppercase,string.digits,'!@#$%+-_=']
    alphabet=''.join(groups)
    while True:
        result=''.join(secrets.choice(alphabet) for _ in range(24))
        if all(any(c in result for c in group) for group in groups):
            return result


def memory_pressure():
    if not hasattr(ctypes,'WinDLL'):
        return False
    status=(ctypes.c_uint32*16)()
    status[0]=ctypes.sizeof(status)
    return bool(ctypes.WinDLL('kernel32',winmode=0x800).GlobalMemoryStatusEx(status) and status[1]>=85)


def translation_url(url,lang):
    name=url.host().lower().rstrip('.')
    if (url.scheme()!='https' or not url.isValid() or url.userInfo() or url.port(443)!=443
            or '.' not in name or name.endswith(('.local','.localhost','.internal','.lan','.home.arpa'))):
        return ''
    try:
        ipaddress.ip_address(name)
        return ''
    except ValueError:
        pass
    clean=QUrl(url)
    clean.setQuery(None)
    clean.setFragment(None)
    return 'https://translate.google.com/translate?'+urlencode(
        dict(sl='auto',tl=lang,u=bytes(clean.toEncoded()).decode()))


def pet_values(state,now):
    def value(key):
        when=state.get(key,now)
        if not isinstance(when,(int,float)) or not 0<=when<=now:
            when=now
        return max(0,100-int((now-when)/864))
    return value('fed'),value('played')


def widgets(config,blocked):
    parts=[]
    if config['home_date']:
        parts.append('<p>'+datetime.date.today().strftime('%A, %d %B %Y')+'</p>')
    if config['home_stats']:
        parts.append(f'<p>{blocked:,} requests blocked in this window · {len(config["bookmarks"])} favorites</p>')
    if config['home_pet']:
        state=config['frog_pet']
        food,fun=pet_values(state,time.time())
        name=escape(str(state.get('name','Pip'))[:24])
        mood='Ready for a snack' if food<35 else 'Wants to play' if fun<35 else 'Happy'
        parts.append(f'<section><b>{name} · {mood}</b><p>Food {food}% &nbsp; Play {fun}%</p>'
                     '<a href="froggo://pet/feed">Feed</a> &nbsp; <a href="froggo://pet/play">Play</a>'
                     ' &nbsp; <a href="froggo://pet/name">Rename</a></section>')
    return ''.join(parts)


def backup_data(config):
    keys=('bookmarks','quick_links','theme','custom_colors','wallpaper','toolbar_hidden',
          'toolbar_buttons','toolbar_order','shortcuts','gestures','containers','vertical_tabs',
          'home_date','home_pet','home_stats','home_links','fast_new_tabs','sleep_minutes','auto_memory','tab_previews',
          'reject_cookies','tracking_mode','restrict_third_party','global_privacy',
          'blocking','https_only','search_engine','scientist_volume','scientist_frequency')
    return dict(format='froggo-preferences-1',settings={k:config[k] for k in keys if k in config})


class FroggoTools:
    def setup_extras(self):
        state=self.config['frog_pet']
        for key in ('fed','played'):
            state.setdefault(key,time.time())
        self.last_tracker=0
        self.next_reaction=0
        self.preview_timer=QTimer(self)
        self.preview_timer.setInterval(2500)
        self.preview_timer.timeout.connect(self.snapshot_tab)
        self.preview_timer.start()
        if not self.private and self.config['startup_sound']:
            QTimer.singleShot(350,self,self.play_startup)

    def pet(self,action,view):
        if self.view() is not view or view.url().toString()!='froggo://home/':
            return
        state=self.config['frog_pet']
        if action=='name':
            name,ok=QInputDialog.getText(self,'Rename frog','Name')
            if not ok or not name.strip():
                return
            state['name']=name.strip()[:24]
        elif action in ('feed','play'):
            state['fed' if action=='feed' else 'played']=time.time()
        self.save()
        view.reload()

    def new_commands(self):
        return [('Command palette',self.palette_search),('Privacy and performance',self.extra_options),
                ('Translate page',self.translate_page),('Home widgets',self.home_options),
                ('Export preferences and bookmarks',self.export_preferences),
                ('Startup sound',self.startup_options),('Annotate screenshot',self.annotate_page)]

    def palette_search(self):
        commands={label:act.trigger for label,(act,_) in self.key_actions.items() if act.isEnabled()}
        commands.update(self.more_commands()+self.new_commands())
        commands.update({'Extensions':self.show_extensions,'Settings':self.settings_dialog,
            'Site permissions':self.permissions_dialog,'Blocked requests':self.show_blocked,
            'Scientist soundboard':self.scientist_soundboard,'Privacy dashboard':self.privacy_dashboard,
            'Tab groups':self.groups_manager,'Customize toolbar':self.customize})
        commands.pop('Command palette',None)
        dialog=QDialog(self)
        dialog.setWindowTitle('Command palette')
        dialog.resize(480,380)
        layout=QVBoxLayout(dialog)
        search=QLineEdit(placeholderText='Search commands')
        rows=QListWidget()
        layout.addWidget(search)
        layout.addWidget(rows)
        def filter_rows():
            rows.clear()
            rows.addItems([k for k in sorted(commands) if all(t in k.casefold() for t in search.text().casefold().split())])
            rows.setCurrentRow(0)
        search.textChanged.connect(filter_rows)
        search.returnPressed.connect(dialog.accept)
        rows.itemActivated.connect(dialog.accept)
        filter_rows()
        accepted=dialog.exec()
        item=rows.currentItem()
        callback=commands.get(item.text()) if accepted and item else None
        dialog.deleteLater()
        if callback:
            callback()

    def translate_page(self):
        v=self.view()
        languages={'English':'en','Spanish':'es','French':'fr','German':'de','Portuguese':'pt',
                   'Italian':'it','Japanese':'ja','Chinese':'zh-CN','Korean':'ko','Hindi':'hi','Polish':'pl'}
        name,ok=QInputDialog.getItem(self,'Translate page','Translate a public page into',list(languages),0,False)
        if not ok or self.view() is not v:
            return
        link=translation_url(v.url(),languages[name])
        if not link:
            self.notify('Translation needs a public HTTPS web address.',5000)
            return
        box=QMessageBox(self)
        box.setWindowTitle('Translate with Google')
        box.setTextFormat(Qt.PlainText)
        from urllib.parse import parse_qs,urlsplit
        box.setText('Share this address with Google Translate? Only share public pages. '
                    'The path may contain private information. Query and fragment are removed.\n\n'
                    +parse_qs(urlsplit(link).query)['u'])
        box.setStandardButtons(QMessageBox.Yes|QMessageBox.No)
        box.setDefaultButton(QMessageBox.No)
        if box.exec()==QMessageBox.Yes and self.view() is v:
            self.new_tab(link,container=v.container)
        box.deleteLater()

    def extra_options(self):
        d=QDialog(self)
        d.setWindowTitle('Privacy and performance')
        layout=QVBoxLayout(d)
        checks={}
        for key,title in [('reject_cookies','Reject optional cookies on recognized HTTPS banners'),
                          ('tab_previews','Show recent page images on tab hover (held in memory)'),
                          ('auto_memory','Freeze eligible idle tabs sooner above 85% memory usage'),
                          ('tracker_sounds','Scientist reactions to blocked tracker pings')]:
            b=QCheckBox(title)
            b.setChecked(self.config[key])
            checks[key]=b
            layout.addWidget(b)
        hint=QLabel('Cookie rejection looks for known refusal buttons after a page loads. '
                    'Reload open pages to apply. Tracker reactions use scientist sound and in-page preferences.')
        hint.setWordWrap(True)
        layout.addWidget(hint)
        buttons=QDialogButtonBox(QDialogButtonBox.Ok|QDialogButtonBox.Cancel)
        buttons.accepted.connect(d.accept)
        buttons.rejected.connect(d.reject)
        layout.addWidget(buttons)
        if d.exec():
            self.config.update({k:b.isChecked() for k,b in checks.items()})
            self.apply_privacy()
            if not self.config['tab_previews']:
                for i in range(self.tabs.count()):
                    self.tabs.widget(i).preview=None
            self.save()
        d.deleteLater()

    def banner_script(self,profile):
        scripts=profile.scripts()
        for old in scripts.find('froggo-banner'):
            scripts.remove(old)
        if not self.config['reject_cookies']:
            return
        script=QWebEngineScript()
        script.setName('froggo-banner')
        script.setInjectionPoint(QWebEngineScript.InjectionPoint.Deferred)
        script.setWorldId(QWebEngineScript.ScriptWorldId.ApplicationWorld.value)
        script.setRunsOnSubFrames(False)
        script.setSourceCode(REJECT)
        scripts.insert(script)

    def snapshot_tab(self):
        v=self.view()
        if self.config['tab_previews'] and v and v.isVisible() and self.isActiveWindow() and not v.page().isLoading():
            picture=v.grab().scaled(264,154,Qt.KeepAspectRatio,Qt.SmoothTransformation)
            picture.setDevicePixelRatio(1)
            v.preview=picture

    def preview_event(self,obj,event):
        if event.type()!=QEvent.ToolTip or not self.config['tab_previews']:
            return False
        if obj is self.strip:
            i=self.strip.tabAt(event.pos())
        elif obj is self.rows.viewport():
            i=self.rows.indexAt(event.pos()).row()
        else:
            return False
        v=self.tabs.widget(i)
        picture=getattr(v,'preview',None)
        if not picture:
            return False
        from PySide6.QtCore import QBuffer,QIODevice
        buf=QBuffer()
        buf.open(QIODevice.WriteOnly)
        picture.save(buf,'PNG')
        data=bytes(buf.data().toBase64()).decode()
        QToolTip.showText(event.globalPos(),'<img src="data:image/png;base64,'+data+'"><br>'+
                          escape(self.tabs.tabText(i)),obj)
        return True

    def export_preferences(self):
        if self.private:
            self.notify('Export is unavailable in private windows.',4000)
            return
        path,_=QFileDialog.getSaveFileName(self,'Windows account encrypted export','Froggo-preferences.dpapi','Encrypted (*.dpapi)')
        if path:
            target=Path(path).resolve()
            if self.base_data.resolve() in target.parents:
                self.notify('Choose a destination outside the browser data folder.',5000)
                return
            try:
                write_private(target,backup_data(self.config))
                self.notify('Exported for this Windows account.',4000)
            except OSError as exc:
                QMessageBox.warning(self,'Export failed',str(exc))

    def startup_options(self):
        if self.private:
            self.notify('Choose a startup sound in a normal window.',4000)
            return
        choice,ok=QInputDialog.getItem(self,'Startup sound','Use a short local PCM WAV',['Choose WAV','Turn off'],0,False)
        if not ok:
            return
        if choice=='Turn off':
            self.config['startup_sound']=False
        else:
            path,_=QFileDialog.getOpenFileName(self,'Startup sound','','WAV (*.wav)')
            if not path:
                return
            try:
                with Path(path).open('rb') as src:
                    data=src.read(4194305)
                if len(data)>4194304:
                    raise ValueError('Maximum size is 4 MiB.')
                from io import BytesIO
                with wave.open(BytesIO(data),'rb') as wav:
                    if (wav.getsampwidth() not in (1,2) or wav.getnchannels() not in (1,2)
                            or not 8000<=wav.getframerate()<=48000 or not 0<wav.getnframes()<=10*wav.getframerate()
                            or len(wav.readframes(wav.getnframes()))!=wav.getnframes()*wav.getnchannels()*wav.getsampwidth()):
                        raise ValueError('Choose a complete 8/16-bit PCM WAV up to 10 seconds.')
                (self.data/'startup.wav').write_bytes(data)
                self.config['startup_sound']=True
            except (OSError,ValueError,wave.Error,EOFError) as exc:
                QMessageBox.warning(self,'Startup sound',str(exc))
                return
        self.save()

    def play_startup(self):
        if self.sounds.volume:
            try:
                self.sounds._play_file(self.sounds._scaled(self.data/'startup.wav'))
            except (OSError,ValueError,wave.Error,EOFError):
                self.notify('Could not play startup sound.',4000)

    def tracker_feedback(self):
        count=self.interceptor.tracker_count
        if count!=self.last_tracker:
            self.last_tracker=count
            if self.config['tracker_sounds'] and time.monotonic()>=self.next_reaction:
                self.play_scientist('tracker')
                self.next_reaction=time.monotonic()+30
