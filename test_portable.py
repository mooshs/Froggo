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
