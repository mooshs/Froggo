"""Portable entry point. Keep the base installation intact for rollback."""
import ctypes
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from browser_data import atomic_write
from updates import ROOT, VERSION, VERSION_RE, validate, unpack


def read_state(directory):
    path=directory/'versions.json'
    if not path.exists():
        return {'active':VERSION,'previous':None}
    state=json.loads(path.read_text(encoding='utf8'))
    if not isinstance(state,dict) or 'previous' not in state:
        raise ValueError('Invalid version record')
    for key in ('active','previous'):
        value=state.get(key)
        if key=='previous' and value is None:
            continue
        if not isinstance(value,str) or not VERSION_RE.fullmatch(value):
            raise ValueError('Invalid version pointer')
    return state


def installation(directory,version):
    root=ROOT if version==VERSION else directory/version
    if not (root/'runtime/pythonw.exe').is_file() or not (root/'froggo.py').is_file():
        raise ValueError('Installation is incomplete: '+version)
    return root


def activate(directory, state, rollback=False):
    pending=directory/'pending.json'
    if rollback:
        if not state['previous']:
            raise ValueError('No previous signed installation is available.')
        version=state['previous']
        installation(directory,version)
        pending.unlink(missing_ok=True)
    elif pending.exists():
        item=json.loads(pending.read_text(encoding='utf8'))
        version=item['version']
        info=validate(item['document'],version,state['active'])
        target=directory/version
        if target.exists():
            raise ValueError('Version already installed. Use Rollback.bat to switch versions.')
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            root=unpack(directory/(version+'.zip'),version,info,Path(tmp))
            subprocess.run([str(root/'runtime/python.exe'),str(root/'bootstrap.py')],cwd=root,check=True)
            (root/'runtime/ready').write_text('ready')
            if not (root/'runtime/pythonw.exe').is_file() or not (root/'froggo.py').is_file():
                raise ValueError('Update is missing required launch files.')
            root.rename(target)
    else:
        return state
    new={'active':version,'previous':state['active']}
    atomic_write(directory/'versions.json',json.dumps(new))
    pending.unlink(missing_ok=True)
    return new


def main():
    directory=ROOT/'.froggo-updates'
    alert=ctypes.windll.user32.MessageBoxW
    try:
        directory.mkdir(exist_ok=True)
        state=read_state(directory)
        rollback='--rollback' in sys.argv
        try:
            state=activate(directory,state,rollback)
        except Exception as exc:
            alert(None,'The update was not applied. '+str(exc),'Froggo update',48)
        root=installation(directory,state['active'])
    except (OSError,ValueError,RecursionError) as exc:
        message=(f'Cannot open the selected installation. {exc}\n\n'
                 f'Open the original bundled version {VERSION} this time? '
                 'You can also cancel and extract a fresh release.')
        if alert(None,message,'Froggo recovery',0x134)!=6:
            return
        root=ROOT
    try:
        subprocess.Popen([str(root/'runtime/pythonw.exe'),str(root/'froggo.py')],cwd=root)
    except OSError as exc:
        alert(None,'Could not start Froggo. '+str(exc),'Froggo startup',16)
        return 1
    return 0


if __name__=='__main__':
    sys.exit(main())
