"""Current-user Windows DPAPI storage for Froggo-owned data."""
import base64
import ctypes as C
import json
import os
from pathlib import Path
from browser_data import atomic_write

MAGIC = 'Froggo-DPAPI-1:'
FILES = ('settings.json', 'session-backup.json', 'previous-session.json')


class Blob(C.Structure):
    _fields_ = [('size', C.c_uint32), ('data', C.c_void_p)]


def crypt(raw, decrypt=False):
    if os.name != 'nt':
        raise OSError('Windows DPAPI required')
    dll = C.WinDLL('crypt32', use_last_error=True, winmode=0x800)
    kernel = C.WinDLL('kernel32', winmode=0x800)
    kernel.LocalFree.argtypes = [C.c_void_p]
    kernel.LocalFree.restype = C.c_void_p
    fn = dll.CryptUnprotectData if decrypt else dll.CryptProtectData
    fn.argtypes = [C.POINTER(Blob), C.c_void_p, C.c_void_p, C.c_void_p, C.c_void_p,
                   C.c_uint32, C.POINTER(Blob)]
    buffer = C.create_string_buffer(raw)
    source = Blob(len(raw), C.addressof(buffer))
    out = Blob()
    if not fn(C.byref(source), None, None, None, None, 1, C.byref(out)):
        raise C.WinError(C.get_last_error())
    try:
        return C.string_at(out.data, out.size)
    finally:
        kernel.LocalFree(out.data)


def write_private(path, obj):
    raw = json.dumps(obj, ensure_ascii=True, separators=(',', ':')).encode()
    ciphertext = crypt(raw)
    atomic_write(path, MAGIC + base64.b64encode(ciphertext).decode('ascii'))


def read_private(path):
    text = Path(path).read_text(encoding='ascii')
    if not text.startswith(MAGIC):
        raise ValueError('Expected an encrypted Froggo profile')
    data = json.loads(crypt(base64.b64decode(text[len(MAGIC):], validate=True), True))
    if not isinstance(data, dict):
        raise ValueError('Invalid profile record')
    return data


def migrate(directory):
    # Use separate names so legacy builds cannot overwrite protected files.
    pending = []
    for name in FILES:
        old = directory/name
        new = directory/(name+'.dpapi')
        existing = read_private(new) if new.exists() else None
        if old.exists():
            data = json.loads(old.read_text(encoding='utf-8-sig'))
            if not isinstance(data, dict) or (existing is not None and existing != data):
                raise ValueError('Conflicting or invalid profile records: '+name)
            pending.append((old,new,data))
    for old,new,data in pending:
        write_private(new,data)
        if read_private(new) != data:
            raise ValueError('Profile verification failed')
    for old,new,data in pending:
        old.unlink()
    path = directory/'settings.json.dpapi'
    return read_private(path) if path.exists() else {}
