import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock
from zipfile import ZipFile
from extensions_ui import stage, fingerprint
from extra_tools import chrome

class ExtensionTests(TestCase):
    def setUp(self):
        folder=TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        root=Path(folder.name)
        self.dest=root/'staged'
        self.dest.mkdir()
        self.source=root/'source'
        self.source.mkdir()
        self.manifest=self.source/'manifest.json'
        self.manifest.write_text(json.dumps(dict(name='Test',version='1',manifest_version=3,
            permissions=['storage'],optional_host_permissions=['https://example.org/*'],
            content_scripts=[dict(matches=['<all_urls>'],js=['demo.js'])])))

    def test_snapshot(self):
        text=stage(self.source,self.dest)
        self.assertIn('storage',text)
        self.assertIn('https://example.org/*',text)
        self.assertIn('<all_urls>',text)
        e=Mock()
        e.path.return_value=str(self.dest)
        before=fingerprint(e)
        self.manifest.write_text('changed')
        self.assertEqual(before,fingerprint(e))
        (self.dest/'demo.js').write_text('changed')
        self.assertNotEqual(before,fingerprint(e))

    def test_old_manifest(self):
        self.manifest.write_text('{"manifest_version":2,"name":"Old","version":"1"}')
        with self.assertRaises(ValueError):
            stage(self.source,self.dest)

    def test_duplicate_manifest(self):
        self.manifest.write_text('{"manifest_version":3,"name":"Old","name":"New","version":"1"}')
        with self.assertRaises(ValueError):
            stage(self.source,self.dest)

    def test_paths(self):
        for name in ('../out','/absolute','C:/out','..\\out','ads:stream','NUL.txt','con','a./b'):
            with self.subTest(name=name):
                z=self.source/'ext.zip'
                with ZipFile(z,'w') as out:
                    out.write(self.manifest,'manifest.json')
                    out.writestr(name,'bad')
                with TemporaryDirectory() as folder,self.assertRaises(ValueError):
                    stage(z,Path(folder))

    def test_ambiguous_archive(self):
        z=self.source/'ext.zip'
        with ZipFile(z,'w') as out:
            out.write(self.manifest,'manifest.json')
            out.writestr('MANIFEST.JSON','{}')
        with self.assertRaises(ValueError):
            stage(z,self.dest)

    def test_theme_colors(self):
        css=chrome(dict(theme='Modern Dark',custom_colors={'Modern Dark':{
            'Toolbar':'#123abc','Selected tab':'#abcdef; invalid'}}))
        self.assertIn('#123abc',css)
        self.assertNotIn('invalid',css)
