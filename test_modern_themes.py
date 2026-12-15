import unittest
import xml.etree.ElementTree as ET
from themes import MODERN_THEMES, MODERN_ICONS, modern_icon, stylesheet, normalize_theme, PALETTES

class ModernThemeTests(unittest.TestCase):
    def test_modern_variants(self):
        for name in MODERN_THEMES:
            self.assertEqual(normalize_theme(name),name)
            s=stylesheet(name)
            self.assertIn('border-radius:7px',s)
            self.assertIn('QLineEdit#addressBar',s)
            self.assertIn('QTabBar::close-button',s)
            self.assertNotIn('border-top:1px solid #ffffff; border-left:',s)
    def test_icon_assets(self):
        for name in MODERN_THEMES:
            for icon in MODERN_ICONS:
                p=modern_icon(name,icon)
                root=ET.parse(p).getroot()
                self.assertEqual(root.attrib['viewBox'],'0 0 24 24')
                path=root.find('{http://www.w3.org/2000/svg}path')
                self.assertEqual(path.attrib['stroke'],PALETTES[name][2])
            self.assertIn(modern_icon(name,'close').as_posix(),stylesheet(name))
    def test_legacy_themes_still_available(self):
        for name in ('Classic IE','Half-Life','Black Mesa','Midnight','Windows XP','Portal','Windows 98'):
            self.assertEqual(normalize_theme(name),name)
            self.assertNotIn('QTabBar::close-button',stylesheet(name))
    def test_invalid_icons_rejected(self):
        for name,icon in [('Classic IE','home'),('Modern Dark','../outside')]:
            with self.assertRaises(ValueError): modern_icon(name,icon)
