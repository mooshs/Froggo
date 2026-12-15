"""Named browsing contexts. Never use a user supplied name as a directory."""
import hashlib
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QInputDialog, QMessageBox
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEngineProfileBuilder
from browser_data import valid_container


class Containers:
    def style_container(self,view):
        name=view.container
        if not name:
            return
        colors=['#19614a','#67419a','#814813','#215898','#8d3451']
        label=self.container_badge.defaultWidget()
        index=self.container_names().index(name) if name in self.container_names() else 0
        label.setStyleSheet('QLabel {background:'+colors[index%len(colors)]+';color:white;'
                            'padding:3px 7px;border-radius:6px;font-weight:600;}')
        label.setText(label.fontMetrics().elidedText(name,Qt.ElideRight,105))
        label.setToolTip(name+' container')

    def container_names(self):
        return list(dict.fromkeys(['Work','Gaming','Banking','Shopping','Social']+
            [n for n in self.config['containers'] if valid_container(n)]))

    def pick_container(self, url=None):
        entries=['Default']+self.container_names()+['Create container…']
        name,ok=QInputDialog.getItem(self,'Container tabs',
            'Separate cookies and storage. Shared history and bookmarks.\n'
            +('Private containers last until this window closes.' if self.private else
              'Extensions run only in Default.'),entries,0,False)
        if not ok:
            return
        if name==entries[-1]:
            name,ok=QInputDialog.getText(self,'Create container','Name (up to 24 letters, numbers, spaces or hyphens)')
            if not ok:
                return
            name=name.strip()
            if not valid_container(name):
                QMessageBox.warning(self,'Containers','Use a unique name other than Default, starting with a letter or number.')
                return
            name=next((n for n in self.container_names() if n.casefold()==name.casefold()),name)
            if name not in self.container_names():
                self.config['containers'].append(name)
                self.save()
        container='' if name=='Default' else name
        if url:
            self.new_tab(url,container=container)
        else:
            self.open_new_tab(container)

    def container_tab(self):
        self.pick_container()

    def tab_profile(self,view):
        # Keep ownership on the window. PySide can invalidate a profile wrapper
        # obtained via page.profile() when that page is destroyed.
        return self.contexts[getattr(view,'container','')]

    def profile_for(self,name):
        if name in self.contexts:
            return self.contexts[name]
        if not valid_container(name):
            raise ValueError('Invalid container')
        if self.private:
            p=QWebEngineProfile(self)
        else:
            key=hashlib.sha256(name.encode()).hexdigest()
            root=self.data/'containers'/key
            builder=QWebEngineProfileBuilder()
            builder.setPersistentStoragePath(str(root/'profile'))
            builder.setCachePath(str(root/'cache'))
            p=builder.createProfile(self.profile.storageName()+'-container-'+key,self)
            if p is None:
                raise RuntimeError('Could not open container '+name)
        p.setPersistentPermissionsPolicy(QWebEngineProfile.PersistentPermissionsPolicy.AskEveryTime)
        p.setUrlRequestInterceptor(self.interceptor)
        p.installUrlSchemeHandler(b'froggo',self.home_handler)
        p.downloadRequested.connect(self.download)
        self.configure_profile(p)
        self.profile_privacy(p)
        index={}
        self.cookie_indexes[p]=index
        store=p.cookieStore()
        def key(c):
            return (c.domain(),c.path(),bytes(c.name()))
        store.cookieAdded.connect(lambda c:index.update({key(c):c}))
        store.cookieRemoved.connect(lambda c:index.pop(key(c),None))
        store.loadAllCookies()
        self.contexts[name]=p
        return p
