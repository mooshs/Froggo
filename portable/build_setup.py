"""Build a current-user offline installer from a trusted local release ZIP."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import tempfile
from zipfile import ZipFile
from build import VERSION
from bootstrap import setup


def compile_setup(stage, compiler, output, test=False):
    stage=stage.resolve(strict=True)
    files=sorted(stage.rglob('*'))
    if any(p.is_symlink() or p.is_junction() for p in files):
        raise ValueError('Linked files cannot be packaged')
    folder=output.resolve().parent
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        remove=Path(tmp)/'remove.nsh'
        lines=[]
        caches=set()
        for p in files:
            if p.is_file() and p.suffix=='.py':
                cache=p.parent/'__pycache__'/(p.stem+'.cpython-315.pyc')
                name=str(cache.relative_to(stage)).replace('$','$$')
                lines.append('Delete "$INSTDIR\\'+name+'"')
                caches.add(str(cache.parent.relative_to(stage)).replace('$','$$'))
        for directory in sorted(caches):
            lines.append('RMDir "$INSTDIR\\'+directory+'"')
        for p in reversed(files):
            name=str(p.relative_to(stage)).replace('$','$$')
            if name=='Froggo.exe':
                continue
            command='RMDir' if p.is_dir() else 'Delete'
            lines.append(f'{command} "$INSTDIR\\{name}"')
        remove.write_text('\n'.join(lines),encoding='utf-8-sig')
        source=Path(__file__).with_name('setup.nsi').read_text('utf-8-sig')
        values=dict(PAYLOAD=stage,OUTPUT=output.resolve(),TESTROOT=folder/'installer-test',
                    REMOVE=remove,VERSION=VERSION,SIZE=sum(p.stat().st_size for p in files if p.is_file())//1024)
        for key,value in values.items():
            source=source.replace('@'+key+'@',str(value).replace('$','$$'))
        script=Path(tmp)/'setup.nsi'
        script.write_text(source,encoding='utf-8-sig')
        subprocess.run([str(compiler.resolve(strict=True)),'/V2',*(['/DTESTROOT'] if test else []),str(script)],check=True)
    with output.open('rb') as artifact:
        print(output,hashlib.file_digest(artifact,'sha256').hexdigest())


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('archive',type=Path)
    parser.add_argument('sha256')
    parser.add_argument('--test',action='store_true')
    args=parser.parse_args()
    folder=args.archive.resolve().parent
    with tempfile.TemporaryDirectory(dir=folder) as tmp,args.archive.open('rb') as f:
        if hashlib.file_digest(f,'sha256').hexdigest()!=args.sha256.lower():
            raise ValueError('Unexpected ZIP hash')
        with ZipFile(f) as archive:
            archive.extractall(tmp)
        stage=Path(tmp)/('Froggo-'+VERSION)
        setup(stage/'Source')
        (stage/'Source/runtime/ready').write_text('ready')
        name='TestSetup' if args.test else 'Setup'
        compile_setup(stage,args.compiler,folder/f'Froggo-{name}-{VERSION}-x64.exe',args.test)


if __name__=='__main__':
    main()
