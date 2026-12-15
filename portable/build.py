"""Build a public Windows ZIP from source plus the verified Python.org archive."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import hashlib
import sys

ROOT = Path(__file__).resolve().parents[1]
PYTHON_SHA256 = 'd012f3aa29cf07436dae8aea1fec0fd195c2612a0b059b1f915ae0afb9ad1f62'
VERSION = '0.3.1'


def build(python_zip, output):
    if hashlib.sha256(python_zip.read_bytes()).hexdigest() != PYTHON_SHA256:
        raise ValueError('Expected official Python 3.15.2 Windows x64 embeddable ZIP')
    prefix = f'Froggo-{VERSION}/'
    with ZipFile(output, 'w', ZIP_DEFLATED) as out, ZipFile(python_zip) as runtime:
        for name in runtime.namelist():
            contents = runtime.read(name)
            if name == 'python315._pth':
                contents = b'python315.zip\r\n.\r\npackages\r\n..\r\n'
            out.writestr(prefix+'runtime/'+name,contents)
        for name in ('froggo.py','advanced_blocking.py','blocking.py','browser_data.py',
                     'browser_features.py','power_tools.py','scientist_sounds.py',
                     'search_engines.py','security_tools.py','subscriptions.py','themes.py',
                     'ui_sounds.py','windows_identity.py','youtube_tools.py','frog.ico',
                     'frog.svg','PSL-LICENSE.txt','public_suffix_list.dat','rules.txt',
                     'CONTRIBUTORS.md','profile_crypto.py','privacy.py','protections.py',
                     'release_key.py','updates.py','start_portable.py','SECURITY.md','PRIVACY.md'):
            out.write(ROOT/name,prefix+name)
        for icon in ROOT.glob('icons/*/*.svg'):
            out.write(icon,prefix+icon.relative_to(ROOT).as_posix())
        for name in ('Start Froggo.bat','CreateShortcuts.bat','Rollback.bat','START HERE.txt','bootstrap.py','wheels.json'):
            data=(ROOT/'portable'/name).read_bytes()
            if name.endswith('.bat'):
                data=data.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')
            out.writestr(prefix+name,data)


if __name__=='__main__':
    build(Path(sys.argv[1]),Path(sys.argv[2]))
