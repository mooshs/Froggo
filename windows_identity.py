"""Windows taskbar identity and optional per-user shortcuts, without extra packages."""
import ctypes as C
import sys
import uuid
from pathlib import Path

APP_ID = 'Froggo.Browser.Desktop'
ROOT = Path(__file__).resolve().parent


def set_process_identity():
    """Call before creating QApplication or any top-level windows."""
    if sys.platform != 'win32':
        return False
    try:
        fn = C.WinDLL('shell32').SetCurrentProcessExplicitAppUserModelID
        fn.argtypes = [C.c_wchar_p]
        fn.restype = C.c_long
        hr = fn(APP_ID)
        if hr < 0:
            raise OSError(f'AppUserModelID HRESULT 0x{hr & 0xffffffff:08X}')
        return True
    except (OSError, AttributeError) as exc:
        print(f'Froggo Windows identity: {exc}', file=sys.stderr)
        return False


class GUID(C.Structure):
    _fields_ = [('bytes', C.c_ubyte * 16)]

    @classmethod
    def parse(cls, text):
        return cls.from_buffer_copy(uuid.UUID(text).bytes_le)


class PROPERTYKEY(C.Structure):
    _fields_ = [('fmtid', GUID), ('pid', C.c_uint32)]


class _Value(C.Union):
    # PROPVARIANT's largest relevant union member is two pointer-sized slots.
    _fields_ = [('pwszVal', C.c_wchar_p), ('padding', C.c_void_p * 2)]


class PROPVARIANT(C.Structure):
    _fields_ = [('vt', C.c_ushort), ('reserved', C.c_ushort * 3), ('value', _Value)]


def _check(hr):
    if hr < 0:
        raise OSError(f'Windows shell HRESULT 0x{hr & 0xffffffff:08X}')


def _call(obj, slot, argtypes, *args, restype=C.c_long):
    vtable = C.cast(obj, C.POINTER(C.POINTER(C.c_void_p))).contents
    return C.WINFUNCTYPE(restype, C.c_void_p, *argtypes)(vtable[slot])(obj, *args)


def _query(obj, iid):
    result = C.c_void_p()
    _check(_call(obj, 0, [C.POINTER(GUID), C.POINTER(C.c_void_p)],
                 C.byref(GUID.parse(iid)), C.byref(result)))
    return result


def _release(obj):
    if obj:
        _call(obj, 2, [], restype=C.c_ulong)


def _known_folder(shell, ole, folder_id):
    path = C.c_void_p()
    _check(shell.SHGetKnownFolderPath(C.byref(GUID.parse(folder_id)), 0, None, C.byref(path)))
    try:
        return Path(C.wstring_at(path))
    finally:
        ole.CoTaskMemFree(path)


def shortcut_command(root, pythonw):
    if pythonw.parent.name=='runtime':
        launcher=root.parent/'Froggo.exe'
        if root.name=='Source' and launcher.is_file():
            return launcher, ''
        return pythonw, f'"{root / "start_portable.py"}"'
    return pythonw, f'"{root / "froggo.py"}"'


def _create_link(ole, destination, pythonw):
    link = C.c_void_p()
    props = persist = None
    _check(ole.CoCreateInstance(
        C.byref(GUID.parse('00021401-0000-0000-c000-000000000046')), None, 1,
        C.byref(GUID.parse('000214f9-0000-0000-c000-000000000046')), C.byref(link)))
    try:
        # IShellLinkW: SetPath, SetArguments, SetWorkingDirectory, SetDescription, SetIconLocation.
        target, arguments = shortcut_command(ROOT,pythonw)
        for slot, value in [(20, str(target)), (11, arguments),
                            (9, str(ROOT)), (7, 'Froggo Browser')]:
            _check(_call(link, slot, [C.c_wchar_p], value))
        _check(_call(link, 17, [C.c_wchar_p, C.c_int], str(ROOT/'frog.ico'), 0))
        props = _query(link, '886d8eeb-8cf2-4446-8d02-cdba1dbdcf99')
        key = PROPERTYKEY(GUID.parse('9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3'), 5)
        value = PROPVARIANT(); value.vt = 31  # VT_LPWSTR
        buf = C.create_unicode_buffer(APP_ID)
        value.value.pwszVal = C.cast(buf, C.c_wchar_p)
        _check(_call(props, 6, [C.POINTER(PROPERTYKEY), C.POINTER(PROPVARIANT)], C.byref(key), C.byref(value)))
        _check(_call(props, 7, []))
        persist = _query(link, '0000010b-0000-0000-c000-000000000046')
        _check(_call(persist, 6, [C.c_wchar_p, C.c_int], str(destination), 1))
    finally:
        _release(persist); _release(props); _release(link)


def create_shortcuts():
    if sys.platform != 'win32':
        raise OSError('Shortcuts are supported on Windows only.')
    pythonw = ROOT/'runtime'/'pythonw.exe'
    if not pythonw.is_file():
        pythonw = ROOT/'.venv'/'Scripts'/'pythonw.exe'
    if not pythonw.is_file():
        raise OSError('Run Install.bat first.')
    ole = C.WinDLL('ole32'); shell = C.WinDLL('shell32')
    ole.CoInitializeEx.argtypes = [C.c_void_p, C.c_uint32]
    ole.CoInitializeEx.restype = C.c_long
    ole.CoCreateInstance.argtypes = [C.POINTER(GUID), C.c_void_p, C.c_uint32, C.POINTER(GUID), C.POINTER(C.c_void_p)]
    ole.CoCreateInstance.restype = C.c_long
    ole.CoTaskMemFree.argtypes = [C.c_void_p]; ole.CoTaskMemFree.restype = None
    ole.CoUninitialize.argtypes = []; ole.CoUninitialize.restype = None
    shell.SHGetKnownFolderPath.argtypes = [C.POINTER(GUID), C.c_uint32, C.c_void_p, C.POINTER(C.c_void_p)]
    shell.SHGetKnownFolderPath.restype = C.c_long
    _check(ole.CoInitializeEx(None, 2))
    try:
        for folder in ('b4bfcc3a-db2c-424c-b029-7fe99a87c641', 'a77f5d77-2e2b-44c3-a6a2-aba601054a51'):
            dest = _known_folder(shell, ole, folder)/'Froggo.lnk'
            _create_link(ole, dest, pythonw)
            print(f'Created or updated {dest}')
    finally:
        ole.CoUninitialize()


if __name__ == '__main__':
    try:
        create_shortcuts()
    except OSError as exc:
        print(f'Shortcut setup failed: {exc}', file=sys.stderr)
        sys.exit(1)
