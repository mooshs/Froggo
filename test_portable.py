import hashlib
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch, Mock
from zipfile import ZipFile
from portable import bootstrap

class PortableTests(unittest.TestCase):
    def setUp(self):
        temp=TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        (self.root/'runtime').mkdir()
        raw=BytesIO()
        with ZipFile(raw,'w') as z:
            z.writestr('PySide6/test.txt','OK')
        self.content=raw.getvalue()
        self.package=dict(name='demo-win_amd64.whl',url='https://files.pythonhosted.org/demo-win_amd64.whl',
                          size=len(self.content),sha256=hashlib.sha256(self.content).hexdigest())
        self.opener=Mock()
        self.opener.open.return_value=BytesIO(self.content)

    def test_install_and_offline_restart(self):
        (self.root/'wheels.json').write_text(json.dumps([self.package]))
        with patch.object(bootstrap,'build_opener',return_value=self.opener), patch.object(bootstrap.importlib,'invalidate_caches') as invalidate:
            bootstrap.setup(self.root)
            bootstrap.setup(self.root)
            invalidate.assert_called_once()
        self.opener.open.assert_called_once()
        self.assertEqual((self.root/'runtime/packages/PySide6/test.txt').read_text(),'OK')

    def test_failed_hash_leaves_no_partial_install(self):
        self.package['sha256']='0'*64
        (self.root/'wheels.json').write_text(json.dumps([self.package]))
        with patch.object(bootstrap,'build_opener',return_value=self.opener), self.assertRaises(ValueError):
            bootstrap.setup(self.root)
        self.assertFalse(list((self.root/'runtime').iterdir()))

    def test_only_official_https(self):
        for prefix in ('http://files.pythonhosted.org','https://files.pythonhosted.org.example.com'):
            self.package['url']=prefix+'/'+self.package['name']
            with self.assertRaises(ValueError):
                bootstrap.install_wheel(self.package,self.root,self.opener)
        self.opener.open.assert_not_called()

    def test_exe_package_layout(self):
        from portable import build
        from unittest.mock import patch
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            runtime=root/'python.zip'
            with ZipFile(runtime,'w') as z:
                z.writestr('python315._pth','placeholder')
            sha=hashlib.sha256(runtime.read_bytes()).hexdigest()
            output=root/'release.zip'
            with patch.object(build,'PYTHON_SHA256',sha), patch.object(build,'compile_launcher',side_effect=lambda p:p.write_bytes(b'fixture')):
                build.build(runtime,output)
            prefix='Froggo-'+build.VERSION+'/'
            with ZipFile(output) as z:
                self.assertEqual({p[len(prefix):].split('/')[0] for p in z.namelist()},{'Source','START HERE.txt','Froggo.exe'})
                self.assertEqual(z.read(prefix+'Froggo.exe'),b'fixture')
                self.assertEqual(z.read(prefix+'Source/portable/Launcher.cs'),(build.ROOT/'portable/Launcher.cs').read_bytes())
                self.assertFalse(any(p.endswith(('.wav','.dpapi','.key')) for p in z.namelist()))
            import updates
            meta=dict(size=output.stat().st_size,sha256=hashlib.sha256(output.read_bytes()).hexdigest())
            app=updates.unpack(output,build.VERSION,meta,root/'unpacked')
            self.assertEqual(app.name,'Source')
            self.assertTrue((app/'froggo.py').is_file())
            self.assertEqual(updates.VERSION,build.VERSION)

    def test_shortcut_uses_launcher_only_for_exe_distribution(self):
        from windows_identity import shortcut_command
        with TemporaryDirectory() as tmp:
            root=Path(tmp)/'Source'
            pythonw=root/'runtime/pythonw.exe'
            self.assertEqual(shortcut_command(root,pythonw)[0],pythonw)
            launcher=root.parent/'Froggo.exe'
            launcher.touch()
            self.assertEqual(shortcut_command(root,pythonw),(launcher,''))
            dev=root/'.venv/Scripts/pythonw.exe'
            self.assertEqual(shortcut_command(root,dev),(dev,'"'+str(root/'froggo.py')+'"'))
