import unittest
from branding import rename_abc, media_file


class BrandingTests(unittest.TestCase):
    def test_records(self):
        for source, expected in [('Orbira', 'VIO'), ('关于 Orbira', '关于 VIO'),
                                 ('Orbira 星轨浏览器', 'VIO 浏览器'), ('星轨', 'VIO'),
                                 ('Chromium HarmonyOS Adapter', 'VIO')]:
            def record(text):
                return bytes([2 * len(text) + int(text.isascii())]) + text.encode() + b'\0'
            before = b'prefix\0' + record(source) + b'next\0'
            after = rename_abc(before)
            self.assertEqual(len(after), len(before))
            self.assertTrue(after.startswith(b'prefix\0' + record(expected)))
            self.assertTrue(after.endswith(b'next\0'))

    def test_invalid_string(self):
        with self.assertRaises(ValueError):
            rename_abc(b'\0\x01Orbira\0')

    def test_dark_mark(self):
        self.assertEqual(media_file('resources/dark/media/orbira_logo.png'), 'mark-dark.png')
        self.assertEqual(media_file('resources/base/media/orbira_logo_onlight.png'), 'mark-light.png')
