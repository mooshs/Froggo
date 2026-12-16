"""Build a public Windows ZIP from source plus the verified Python.org archive."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import sys
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PYTHON_SHA256 = 'd012f3aa29cf07436dae8aea1fec0fd195c2612a0b059b1f915ae0afb9ad1f62'
VERSION = '0.5.2'


def compile_launcher(destination):
    compiler = Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    subprocess.run([str(compiler), '/nologo', '/target:winexe', '/platform:x64',
                    '/optimize+', '/reference:System.Windows.Forms.dll',
                    '/reference:System.Drawing.dll', '/win32icon:'+str(ROOT/'frog.ico'),
                    '/out:'+str(destination), str(ROOT/'portable/Launcher.cs')],
                   cwd=ROOT, check=True)


def build(python_zip, output):
    if hashlib.sha256(python_zip.read_bytes()).hexdigest() != PYTHON_SHA256:
        raise ValueError('Expected official Python 3.15.2 Windows x64 embeddable ZIP')
    folder = f'Froggo-{VERSION}/'
    prefix = folder+'Source/'
    with tempfile.TemporaryDirectory(dir=output.resolve().parent) as tmp:
        exe=Path(tmp)/'Froggo.exe'
        compile_launcher(exe)
        launcher=exe.read_bytes()
    with ZipFile(output, 'w', ZIP_DEFLATED) as out, ZipFile(python_zip) as runtime:
        out.writestr(folder+'Froggo.exe',launcher)
        out.write(ROOT/'portable/START HERE.txt',folder+'START HERE.txt')
        for name in runtime.namelist():
            contents = runtime.read(name)
            if name == 'python315._pth':
                contents = b'python315.zip\r\n.\r\npackages\r\n..\r\n'
            out.writestr(prefix+'runtime/'+name,contents)
        for name in ('froggo.py','app_menu.py','containers.py','froggo_tools.py','annotations.py','extensions_ui.py','extra_tools.py','advanced_blocking.py','blocking.py','browser_data.py',
                     'browser_features.py','power_tools.py','scientist_sounds.py',
                     'search_engines.py','security_tools.py','subscriptions.py','themes.py',
                     'ui_sounds.py','windows_identity.py','youtube_tools.py','frog.ico',
                     'frog.svg','PSL-LICENSE.txt','public_suffix_list.dat','rules.txt',
                     'CONTRIBUTORS.md','profile_crypto.py','privacy.py','protections.py',
                     'release_key.py','updates.py','start_portable.py','SECURITY.md','PRIVACY.md'):
            out.write(ROOT/name,prefix+name)
        for icon in ROOT.glob('icons/*/*.svg'):
            out.write(icon,prefix+icon.relative_to(ROOT).as_posix())
        for pattern in ('test_*.py','smoke_*.py','*_test_helper.py','signature_fixture.py'):
            for script in ROOT.glob(pattern):
                out.write(script,prefix+script.name)
        for name in ('README.md','requirements.txt'):
            out.write(ROOT/name,prefix+name)
        for name in ('Launcher.cs','build.py','build_setup.py','setup.nsi','START HERE.txt','Start Froggo.bat','CreateShortcuts.bat',
                     'Rollback.bat','bootstrap.py','wheels.json'):
            out.write(ROOT/'portable'/name,prefix+'portable/'+name)
        for name in ('Start Froggo.bat','CreateShortcuts.bat','Rollback.bat','bootstrap.py','wheels.json'):
            data=(ROOT/'portable'/name).read_bytes()
            if name.endswith('.bat'):
                data=data.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            out.writestr(prefix+name,data)


if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
