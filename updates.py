"""Stable release discovery and authenticated portable update staging."""
import base64
import ctypes as C
import hashlib
import json
from pathlib import Path
import re
import struct
import tempfile
from zipfile import ZipFile
from urllib.request import build_opener
from browser_data import atomic_write
from security_tools import fetch, version_tuple
from subscriptions import HTTPSRedirect
from release_key import PUBLIC_MODULUS

VERSION='0.3.2'
ROOT=Path(__file__).resolve().parent
REPO='https://github.com/mooshs/Froggo'
API='https://api.github.com/repos/mooshs/Froggo/releases/latest'
MAX_SIZE=100*1024*1024
VERSION_RE=re.compile(r'[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}')


def verify(data, signature):
    """Verify an RSA-3072 PKCS#1 SHA-256 signature with Windows CNG."""
    dll=C.WinDLL('bcrypt',winmode=0x800)
    modulus=base64.b64decode(PUBLIC_MODULUS,validate=True)
    if len(modulus)!=384 or len(signature)!=384:
        raise ValueError('Unexpected signature size')
    blob=struct.pack('<6I',0x31415352,3072,3,len(modulus),0,0)+b'\x01\x00\x01'+modulus
    alg,key=C.c_void_p(),C.c_void_p()
    try:
        if dll.BCryptOpenAlgorithmProvider(C.byref(alg),'RSA',None,0):
            raise OSError('Windows RSA support unavailable')
        if dll.BCryptImportKeyPair(alg,None,'RSAPUBLICBLOB',C.byref(key),blob,len(blob),0):
            raise OSError('Cannot import release verification key')
        padding=C.c_wchar_p('SHA256')
        digest=hashlib.sha256(data).digest()
        if dll.BCryptVerifySignature(key,C.byref(padding),digest,len(digest),signature,len(signature),2):
            raise ValueError('Invalid release signature')
    finally:
        if key: dll.BCryptDestroyKey(key)
        if alg: dll.BCryptCloseAlgorithmProvider(alg,0)


def validate(document, version, current):
    if not VERSION_RE.fullmatch(version) or version_tuple(version)<=version_tuple(current):
        raise ValueError('Invalid or outdated release')
    payload=base64.b64decode(document['payload'],validate=True)
    verify(payload,base64.b64decode(document['signature'],validate=True))
    info=json.loads(payload)
    if (info['product']!='Froggo-Windows-x64' or info['version']!=version
            or type(info['size']) is not int or not 0<info['size']<=MAX_SIZE
            or not re.fullmatch('[0-9a-f]{64}',info['sha256'])):
        raise ValueError('Invalid release metadata')
    return info


def base_folder(root=ROOT):
    if root.parent.name=='.froggo-updates' and VERSION_RE.fullmatch(root.name):
        return root.parent.parent
    return root


def check_app(install=False,cancel=None):
    response=json.loads(fetch(API,512*1024))
    tag=response['tag_name']
    version=tag.removeprefix('v')
    if response.get('draft') or response.get('prerelease') or not VERSION_RE.fullmatch(version) or tag!='v'+version:
        raise ValueError('Unexpected GitHub release')
    if version_tuple(version)<=version_tuple(VERSION):
        return f'Froggo {VERSION}. No newer stable release reported.',False
    message=f'Froggo {version} available. '+REPO+'/releases/latest'
    if not install or not (ROOT/'runtime/python.exe').is_file():
        return message,True
    directory=base_folder()/'.froggo-updates'
    directory.mkdir(exist_ok=True)
    # Keep a deliberate rollback in effect instead of restaging the same version.
    if (directory/version).exists():
        return message+' Already installed. Use Rollback.bat to switch back.',True
    url=REPO+'/releases/download/'+tag+'/'
    document=json.loads(fetch(url+'Froggo-update.json',8192))
    metadata=validate(document,version,VERSION)
    target=directory/(version+'.zip')
    if not target.exists() or not valid_file(target,metadata):
        with tempfile.TemporaryDirectory(dir=directory) as temp:
            path=Path(temp)/'package.zip'
            with build_opener(HTTPSRedirect()).open(url+f'Froggo-{version}-Windows-x64.zip',timeout=60) as response, path.open('wb') as out:
                while block:=response.read(1024*1024):
                    if out.tell()+len(block)>metadata['size']:
                        raise ValueError('Update too large')
                    out.write(block)
            if not valid_file(path,metadata):
                raise ValueError('Update hash mismatch')
            path.replace(target)
    if cancel and cancel.is_set():
        return message,True
    atomic_write(directory/'pending.json',json.dumps(dict(version=version,document=document)))
    return message+' Signed update ready for next launch.',True


def valid_file(path,meta):
    if path.stat().st_size!=meta['size']:
        return False
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()==meta['sha256']


def unpack(path, version, info, destination):
    # Verify the same bytes that will be extracted, including on restart.
    from io import BytesIO
    with path.open('rb') as f:
        contents=f.read(info['size']+1)
    if len(contents)!=info['size'] or hashlib.sha256(contents).hexdigest()!=info['sha256']:
        raise ValueError('Package verification failed')
    prefix='Froggo-'+version+'/'
    with ZipFile(BytesIO(contents)) as z:
        if sum(x.file_size for x in z.infolist())>512*1024*1024:
            raise ValueError('Package too large')
        for name in z.namelist():
            if not name.startswith(prefix) or '\\' in name or ':' in name or '..' in name.split('/'):
                raise ValueError('Invalid package path')
        z.extractall(destination)
    root=destination/prefix
    # EXE editions keep the runnable Python application under Source.
    if (root/'Source'/'start_portable.py').is_file():
        return root/'Source'
    return root
