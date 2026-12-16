from pathlib import Path
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from portable import build, bootstrap
import sys

with patch.dict(sys.modules, {'build':build,'bootstrap':bootstrap}):
    from portable.build_setup import compile_setup


class InstallerTests(unittest.TestCase):
    def test_offline_manifest(self):
        with TemporaryDirectory() as folder:
            root=Path(folder)
            stage=root/'files'
            stage.mkdir()
            (stage/'Froggo.exe').touch()
            (stage/'module.py').touch()
            output=root/'setup.exe'
            def inspect(command,check):
                script=Path(command[-1])
                text=script.read_text('utf-8-sig')
                manifest=(script.parent/'remove.nsh').read_text('utf-8-sig')
                self.assertIn('RequestExecutionLevel user',text)
                self.assertIn('WriteRegStr HKCU',text)
                self.assertNotIn('HKLM',text)
                self.assertNotIn('RMDir /r',text)
                self.assertNotIn('/DTESTROOT',command)
                self.assertIn('module.cpython-315.pyc',manifest)
                self.assertIn('module.py',manifest)
                self.assertNotIn('*',manifest)
                self.assertNotIn('Froggo.exe',manifest)
                output.touch()
            with patch('portable.build_setup.subprocess.run',side_effect=inspect):
                compile_setup(stage,stage/'Froggo.exe',output)
                with self.assertRaises(FileExistsError):
                    compile_setup(stage,stage/'Froggo.exe',output)
