# -*- coding: utf-8 -*-
"""resources/lib/settingsreset.py: the row -> settings map behind the changed-setting dots and Reset this category."""
import glob
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'resources', 'lib'))
import settingsreset as sr  # noqa: E402

SKIN = os.path.join(HERE, '..', '..', 'skin.aeon.fuse', '1080i')


class Map(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.xml = open(os.path.join(SKIN, 'SkinSettings.xml'), encoding='utf-8').read()
        cls.texts = [open(p, encoding='utf-8').read() for p in glob.glob(os.path.join(SKIN, '*.xml'))]
        cls.rows = sr.rows(cls.xml)

    def test_rows(self):
        self.assertGreater(len(self.rows), 80)
        pages = {r['page'] for r in self.rows}
        self.assertFalse(pages & set(sr.SKIP_PAGES))
        ids = {r['id'] for r in self.rows}
        self.assertFalse(ids & set(sr.SKIP_ROWS))
        for r in self.rows:
            self.assertTrue(r['settings'])
            self.assertFalse(set(r['settings']) & set(sr.DERIVED), r['id'])

    def test_extra(self):
        by = {r['id']: r for r in self.rows}
        self.assertEqual(by[9780]['settings'], sr.CHIP_FLAGS)
        self.assertIn('aeon.cinema.country', by[9779]['settings'])

    def test_condition(self):
        strings = sr.kinds(*self.texts)
        equiv = sr.equivalents(*self.texts)
        self.assertIn('neutral', equiv.get('aeon.vbg', ()))
        self.assertEqual(sr.condition(['aeon.vbg'], strings, equiv),
                         '!String.IsEmpty(Skin.String(aeon.vbg)) + !String.IsEqual(Skin.String(aeon.vbg),neutral)')
        self.assertEqual(sr.condition(['aeon.kiosk'], strings, equiv), 'Skin.HasSetting(aeon.kiosk)')
        two = sr.condition(['aeon.vbg', 'aeon.kiosk'], strings, equiv)
        self.assertTrue(two.startswith('[!String.IsEmpty') and two.endswith('| Skin.HasSetting(aeon.kiosk)'))

    def test_default_per_look(self):
        # Spinning disc art: on in Fusion while nothing is chosen, off in the other looks; the row and the player agree
        strings = sr.kinds(*self.texts)
        self.assertIn('aeon.osd.discart', strings)
        c = sr.condition(['aeon.osd.discart'], strings, {})
        self.assertIn('[$EXP[FGS] + !String.IsEqual(Skin.String(aeon.osd.discart),both)]', c)
        self.assertIn('[!$EXP[FGS] + !String.IsEqual(Skin.String(aeon.osd.discart),off)]', c)
        self.assertTrue(any('[String.IsEmpty(Skin.String(aeon.osd.discart)) + $EXP[FGS]]' in t for t in self.texts))

    def test_reset(self):
        self.assertEqual(sr.to_reset(['aeon.cinema.country', 'aeon.kiosk']),
                         ['aeon.cinema.country', 'aeon.cinema.countryname', 'aeon.kiosk'])
        self.assertEqual(sr.builtins(['aeon.kiosk'], None), ['Skin.Reset(aeon.kiosk)'])
        self.assertTrue(sr.needs_reload(['aeon.fgfocus']))
        self.assertFalse(sr.needs_reload(['aeon.kiosk']))


if __name__ == '__main__':
    unittest.main()
