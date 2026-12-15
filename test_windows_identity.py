import ctypes
import struct
import unittest
from unittest.mock import patch
from pathlib import Path
import windows_identity as w


class WindowsIdentityTests(unittest.TestCase):
    def test_non_windows_noop(self):
        with patch.object(w.sys, 'platform', 'linux'):
            self.assertFalse(w.set_process_identity())
            with self.assertRaises(OSError):
                w.create_shortcuts()

    def test_guid_and_property_key_layout(self):
        self.assertEqual(bytes(w.GUID.parse('00021401-0000-0000-c000-000000000046')).hex(), '0114020000000000c000000000000046')
        self.assertEqual(ctypes.sizeof(w.PROPERTYKEY), 20)
        self.assertEqual(ctypes.sizeof(w.PROPVARIANT), 8+2*ctypes.sizeof(ctypes.c_void_p))

    def test_icon_sizes(self):
        data = (w.ROOT/'frog.ico').read_bytes()
        reserved, kind, count = struct.unpack_from('<HHH', data)
        self.assertEqual((reserved, kind), (0, 1))
        sizes = set()
        for i in range(count):
            width, height, _, _, _, _, length, offset = struct.unpack_from('<BBBBHHII', data, 6+16*i)
            sizes.add((width or 256, height or 256))
            self.assertLessEqual(offset+length, len(data))
        self.assertTrue({(16,16),(32,32),(48,48),(256,256)} <= sizes)

    def test_identity_before_gui(self):
        text=(w.ROOT/'froggo.py').read_text(encoding='utf-8').split("if __name__=='__main__':",1)[1]
        self.assertLess(text.index('set_process_identity()'),text.index('QApplication('))
        self.assertIn("app.setWindowIcon(QIcon(str(ROOT/'frog.ico')))",text)


if __name__ == '__main__':
    unittest.main()
