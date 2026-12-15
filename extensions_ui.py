"""Profile-scoped Manifest V3 management."""
import hashlib
import json
import stat
import tempfile
import zipfile
import zlib
from PySide6.QtWebEngineCore import QWebEnginePage
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtWidgets import (QDialog, QFileDialog, QHBoxLayout, QLabel,
    QListWidget, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout)
from PySide6.QtWebEngineWidgets import QWebEngineView

LIMIT = 64 * 1024 * 1024


def stage(source, dest):
    """Review the exact snapshot Qt will install, without extracting links."""
    seen = set()
    remaining = LIMIT

    def copy(name, stream):
        nonlocal remaining
        parts = name.split('/')
        if any(not p or p in ('.', '..') or p.endswith((' ', '.')) or
               any(c in p for c in '\\:*?"<>|\0') or
               p.split('.')[0].upper() in ('CON','AUX','PRN','NUL',*DEVICES)
               for p in parts):
            raise ValueError('Invalid Windows path in extension')
        if len(seen) >= 5000 or name.casefold() in seen:
            raise ValueError('Too many files or duplicate filename')
        seen.add(name.casefold())
        target = dest.joinpath(*parts)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as out:
            while data := stream.read(65536):
                remaining -= len(data)
                if remaining < 0:
                    raise ValueError('Extension exceeds 64 MB')
                out.write(data)

    if source.is_dir():
        if source.resolve() in dest.resolve().parents:
            raise ValueError('Select only the extension folder')
        def visit(folder):
            for file in folder.iterdir():
                if file.is_symlink() or file.is_junction():
                    raise ValueError('Linked files are unsupported')
                if file.is_dir():
                    visit(file)
                elif file.is_file():
                    with file.open('rb') as stream:
                        copy(file.relative_to(source).as_posix(), stream)
                else:
                    raise ValueError('Unsupported file')
        visit(source)
    else:
        with zipfile.ZipFile(source) as archive:
            for entry in archive.infolist():
                if stat.S_ISLNK(entry.external_attr >> 16) or entry.flag_bits & 1:
                    raise ValueError('Linked or encrypted files are unsupported')
                if not entry.is_dir():
                    with archive.open(entry) as stream:
                        copy(entry.filename, stream)
    manifest = dest / 'manifest.json'
    if not manifest.is_file() or manifest.stat().st_size > 512000:
        raise ValueError('Expected manifest.json at the root (maximum 512 KB)')
    return review(manifest)


DEVICES = {prefix+str(n) for prefix in ('COM','LPT') for n in range(10)}


def review(path):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError('Duplicate manifest keys')
        return result
    m = json.loads(path.read_text('utf-8-sig'), object_pairs_hook=unique)
    if not isinstance(m, dict) or m.get('manifest_version') != 3:
        raise ValueError('Only Manifest V3 extensions are supported')
    if not all(isinstance(m.get(k), str) and m[k].strip() for k in ('name','version')):
        raise ValueError('Missing extension name or version')
    lines = [m['name'], 'Version '+m['version']]
    for key in ('permissions','host_permissions','optional_permissions','optional_host_permissions'):
        items = m.get(key, [])
        if not isinstance(items, list) or not all(isinstance(i,str) for i in items):
            raise ValueError('Invalid '+key)
        lines.append(key.replace('_',' ').capitalize()+': '+(', '.join(items) or 'None'))
    scripts = m.get('content_scripts', [])
    if not isinstance(scripts, list):
        raise ValueError('Invalid content scripts')
    for script in scripts:
        if not isinstance(script,dict) or not isinstance(script.get('matches'),list):
            raise ValueError('Invalid content script matches')
        lines.append('Runs on: '+json.dumps(script['matches']))
    return '\n'.join(lines)+'\n\nFull manifest\n'+json.dumps(m, indent=2)


def fingerprint(e):
    root = Path(e.path())
    digest = hashlib.sha256()
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or path.is_junction():
            raise ValueError('Linked extension file')
        if path.is_file():
            digest.update(hashlib.sha256(path.relative_to(root).as_posix().encode()).digest())
            with path.open('rb') as stream:
                digest.update(hashlib.file_digest(stream,'sha256').digest())
    return digest.hexdigest()


class ExtensionPage(QWebEnginePage):
    def __init__(self, browser, extension_id, view):
        super().__init__(browser.profile,view)
        self.extension_id = extension_id
        self.certificateError.connect(lambda error:error.rejectCertificate())
        self.permissionRequested.connect(lambda request:request.deny())

    def acceptNavigationRequest(self,url,kind,main):
        if main:
            return url.scheme()=='chrome-extension' and url.host()==self.extension_id
        return super().acceptNavigationRequest(url,kind,main)


class Extensions(QDialog):
    def __init__(self, browser):
        super().__init__(browser)
        self.browser = browser
        self.manager = browser.profile.extensionManager()
        self.pending = None
        self.pins = []
        self.setWindowTitle('Extensions')
        self.resize(620, 490)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel('Manifest V3  /  Default tabs only  /  Disabled in private windows'))
        self.rows = QListWidget()
        layout.addWidget(self.rows)
        self.details = QPlainTextEdit(readOnly=True)
        layout.addWidget(self.details, 2)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        buttons = QHBoxLayout()
        layout.addLayout(buttons)
        def button(text, callback):
            b = QPushButton(text)
            b.setAutoDefault(False)
            b.clicked.connect(callback)
            buttons.addWidget(b)
            return b
        self.zip = button('Install ZIP', lambda: self.choose(False))
        self.folder = button('Install folder', lambda: self.choose(True))
        self.toggle = button('Enable', self.switch)
        self.pin = button('Pin', self.pin_action)
        self.options = button('Options',self.open_options)
        self.remove = button('Remove', self.uninstall)
        self.rows.currentRowChanged.connect(self.select)
        self.manager.loadFinished.connect(self.loaded)
        self.manager.installFinished.connect(self.completed)
        self.manager.uninstallFinished.connect(self.completed)
        self.refresh()

    def loaded(self, e):
        if not e.isInstalled():
            return
        saved = self.browser.config['extension_enabled'].get(e.id())
        if saved and not e.isEnabled():
            try:
                if fingerprint(e) == saved:
                    self.manager.setExtensionEnabled(e,True)
                else:
                    self.status.setText('Extension files changed. Review before enabling.')
            except (OSError,ValueError) as exc:
                self.status.setText(str(exc))
        self.refresh()

    def current(self):
        i = self.rows.currentRow()
        return self.items[i] if 0 <= i < len(self.items) else None

    def refresh(self, focus=''):
        self.items = [e for e in self.manager.extensions() if e.isInstalled()]
        self.rows.clear()
        self.rows.addItems([('On   ' if e.isEnabled() else 'Off   ')+e.name() for e in self.items])
        self.rows.setCurrentRow(next((i for i,e in enumerate(self.items) if e.id()==focus),0))
        self.select()
        bar = self.browser.toolbars['Address']
        for action in self.pins:
            bar.removeAction(action)
            action.deleteLater()
        self.pins.clear()
        for e in self.items:
            if e.isEnabled() and e.id() in self.browser.config['extension_pins'] and self.popup_url(e):
                action = bar.addAction(e.name()[:14].replace('&','&&'))
                action.setToolTip('Extension: '+e.name())
                action.triggered.connect(lambda checked=False, ext=e: self.popup(ext))
                self.pins.append(action)
        self.sync_pins()

    def sync_pins(self):
        current=self.browser.view()
        for pin in self.pins:
            pin.setVisible(bool(current and not current.container))

    def options_url(self,e):
        try:
            manifest=json.loads((Path(e.path())/'manifest.json').read_text('utf-8-sig'))
            ui=manifest.get('options_ui',{})
            code=ui.get('page') or manifest.get('options_page')
            if isinstance(code,str) and code and QUrl(code).isRelative() and not code.startswith(('/','\\')):
                base=QUrl('chrome-extension://'+e.id()+'/')
                result=base.resolved(QUrl(code))
                if result.host()==e.id() and result.scheme()==base.scheme():
                    return result
        except (ValueError,OSError,AttributeError,RecursionError):
            pass
        return None

    def open_options(self):
        e=self.current()
        if e and e.isEnabled() and self.options_url(e):
            self.popup(e,self.options_url(e))

    def popup_url(self,e):
        url = e.actionPopupUrl()
        return url if url.scheme()=='chrome-extension' and url.host()==e.id() else None

    def popup(self,e,options=None):
        dialog = QDialog(self.browser)
        dialog.setWindowTitle('Extension | '+e.name())
        view = QWebEngineView(dialog)
        view.setPage(ExtensionPage(self.browser,e.id(),view))
        QVBoxLayout(dialog).addWidget(view)
        dialog.resize(420,500)
        if options:
            dialog.resize(720,540)
        view.load(options or self.popup_url(e))
        dialog.exec()
        dialog.deleteLater()

    def select(self):
        e = self.current()
        for b in (self.toggle,self.remove,self.pin):
            b.setEnabled(bool(e) and not self.pending)
        self.options.setEnabled(bool(e and e.isEnabled() and self.options_url(e)) and not self.pending)
        self.details.clear()
        if not e:
            self.details.setPlainText('Choose a trusted local ZIP or folder containing manifest.json.')
            return
        self.toggle.setText('Disable' if e.isEnabled() else 'Enable')
        self.pin.setEnabled(bool(self.popup_url(e)) and not self.pending)
        self.pin.setText('Unpin' if e.id() in self.browser.config['extension_pins'] else 'Pin')
        try:
            info = review(Path(e.path())/'manifest.json')
        except (ValueError,OSError,RecursionError) as exc:
            info = str(exc)
        self.details.setPlainText(e.id()+'\n'+e.error()+'\n'+info)

    def choose(self, folder):
        name = (QFileDialog.getExistingDirectory(self,'Extension folder') if folder else
                QFileDialog.getOpenFileName(self,'Extension ZIP','','ZIP (*.zip)')[0])
        if name:
            self.install(Path(name))

    def approve(self, text):
        dialog = QDialog(self)
        dialog.setWindowTitle('Review extension access')
        layout = QVBoxLayout(dialog)
        warning = QLabel('Only install trusted code. Extensions can read or change site data. '
                         'Froggo does not verify the publisher or automatically update extensions.')
        warning.setWordWrap(True)
        layout.addWidget(warning)
        layout.addWidget(QPlainTextEdit(text, readOnly=True))
        for label, callback in [('Cancel',dialog.reject),('Install',dialog.accept)]:
            b = QPushButton(label)
            b.clicked.connect(callback)
            b.setDefault(label=='Cancel')
            layout.addWidget(b)
        dialog.resize(560,480)
        result = dialog.exec()
        dialog.deleteLater()
        return result

    def install(self, source):
        tmp = tempfile.TemporaryDirectory()
        try:
            text = stage(source,Path(tmp.name))
            if self.approve(text):
                self.busy(tmp)
                self.manager.installExtension(tmp.name)
                return
        except (OSError,ValueError,RuntimeError,zipfile.BadZipFile,EOFError,zlib.error) as exc:
            self.status.setText('Cannot install: '+str(exc))
            self.busy(None)
        tmp.cleanup()

    def busy(self, pending):
        self.pending = pending
        self.zip.setEnabled(not pending)
        self.folder.setEnabled(not pending)
        self.select()
        if pending:
            self.status.setText('Working…')

    def completed(self, e):
        if isinstance(self.pending,tempfile.TemporaryDirectory):
            self.pending.cleanup()
        if self.pending is True and not e.error():
            self.browser.config['extension_enabled'].pop(e.id(),None)
            if e.id() in self.browser.config['extension_pins']:
                self.browser.config['extension_pins'].remove(e.id())
            self.browser.save()
        self.busy(None)
        self.status.setText(e.error() or ('Installed. Choose Enable to start.' if e.isInstalled() else 'Removed. Reload open tabs to apply changes.'))
        self.refresh(e.id())

    def switch(self):
        e = self.current()
        e = next(item for item in self.manager.extensions() if item.id()==e.id())
        enabled = self.browser.config['extension_enabled']
        if e.isEnabled():
            enabled.pop(e.id(),None)
        else:
            try:
                enabled[e.id()] = fingerprint(e)
            except (OSError,ValueError) as exc:
                self.status.setText(str(exc))
                return
        self.manager.setExtensionEnabled(e,not e.isEnabled())
        self.browser.save()
        QTimer.singleShot(100,lambda: self.refresh(e.id()))

    def pin_action(self):
        e = self.current()
        pins = self.browser.config['extension_pins']
        (pins.remove if e.id() in pins else pins.append)(e.id())
        self.browser.save()
        self.refresh(e.id())

    def uninstall(self):
        e = self.current()
        if QMessageBox.question(self,'Remove extension','Remove the selected extension from this profile?',
                                QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes:
            self.busy(True)
            self.manager.uninstallExtension(e)
