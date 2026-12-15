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
    for key in ('active','previous'):
        if state[key] is not None and not VERSION_RE.fullmatch(state[key]):
            raise ValueError('Invalid version pointer')
    return state


def activate(directory, state, rollback=False):
    pending=directory/'pending.json'
    if rollback:
        if not state['previous']:
            raise ValueError('No previous signed installation is available.')
        version=state['previous']
        pending.unlink(missing_ok=True)
    elif pending.exists():
        item=json.loads(pending.read_text(encoding='utf8'))
        version=item['version']
        info=validate(item['document'],version,state['active'])
        target=directory/version
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            root=unpack(directory/(version+'.zip'),version,info,Path(tmp))
            subprocess.run([str(root/'runtime/python.exe'),str(root/'bootstrap.py')],cwd=root,check=True)
            (root/'runtime/ready').write_text('ready')
            if target.exists():
                raise ValueError('Version already installed. Use Rollback.bat to switch versions.')
            root.rename(target)
    else:
        return state
    new={'active':version,'previous':state['active']}
    atomic_write(directory/'versions.json',json.dumps(new))
    pending.unlink(missing_ok=True)
    return new


def main():
    directory=ROOT/'.froggo-updates'
    directory.mkdir(exist_ok=True)
    state=read_state(directory)
    rollback='--rollback' in sys.argv
    try:
        state=activate(directory,state,rollback)
    except Exception as exc:
        ctypes.windll.user32.MessageBoxW(None,'The current installation was retained. '+str(exc),'Froggo update',48)
    root=ROOT if state['active']==VERSION else directory/state['active']
    if not (root/'runtime/pythonw.exe').is_file() or not (root/'froggo.py').is_file():
        root=ROOT
    subprocess.Popen([str(root/'runtime/pythonw.exe'),str(root/'froggo.py')],cwd=root)


if __name__=='__main__':
    main()
