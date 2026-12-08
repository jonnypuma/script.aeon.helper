# -*- coding: utf-8 -*-
"""resources/lib/soundsets.py: Skin settings > Sounds, the mirror strings of Kodi's sound settings."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'resources', 'lib'))
import soundsets as ss  # noqa: E402


class SoundSets(unittest.TestCase):
    def test_ids(self):
        self.assertEqual(ss.addon_id(''), 'resource.uisounds.aeonfuse.glass')
        self.assertEqual(ss.addon_id('glass'), 'resource.uisounds.aeonfuse.glass')
        self.assertEqual(ss.addon_id('felt'), 'resource.uisounds.aeonfuse.felt')
        self.assertEqual(ss.addon_id('kodi'), 'resource.uisounds.kodi')

    def test_names(self):
        self.assertEqual(ss.name_of('resource.uisounds.aeonfuse.glass'), '')
        self.assertEqual(ss.name_of('resource.uisounds.aeonfuse.tick'), 'tick')
        self.assertEqual(ss.name_of('resource.uisounds.kodi'), 'kodi')
        self.assertEqual(ss.name_of(''), 'none')
        self.assertEqual(ss.name_of(None), 'none')
        self.assertEqual(ss.name_of('resource.uisounds.someone.else'), 'other')
        self.assertEqual(ss.name_of('resource.uisounds.aeonfuse.unknown'), 'other')
        for name in ss.SETS:
            self.assertEqual(ss.name_of(ss.addon_id(name)), name)

    def test_mode(self):
        self.assertEqual(ss.mode_value(''), 1)
        self.assertEqual(ss.mode_value('idle'), 1)
        self.assertEqual(ss.mode_value('always'), 2)
        self.assertEqual(ss.mode_value('never'), 0)
        self.assertEqual([ss.mode_name(v) for v in (1, 2, 0, None, 'x')], ['', 'always', 'never', '', ''])

    def test_volume(self):
        self.assertEqual(ss.vol_value(''), 100)
        self.assertEqual(ss.vol_value('40'), 40)
        self.assertEqual(ss.vol_value(250), 100)
        self.assertEqual([ss.vol_name(v) for v in (100, 80, 20, 55, None)], ['', '80', '20', '55', ''])

    def test_mirror_and_builtins(self):
        m = ss.mirror('resource.uisounds.kodi', 0, 60)
        self.assertEqual(m, {'aeon.snd.set': 'kodi', 'aeon.snd.mode': 'never', 'aeon.snd.vol': '60'})
        self.assertEqual(ss.builtins(ss.mirror('resource.uisounds.aeonfuse.glass', 1, 100)),
                         ['Skin.Reset(aeon.snd.set)', 'Skin.Reset(aeon.snd.mode)', 'Skin.Reset(aeon.snd.vol)'])
        self.assertIn('Skin.SetString(aeon.snd.set,kodi)', ss.builtins(m))

    def test_first_default(self):
        self.assertEqual(ss.first_default('resource.uisounds.kodi'), 'resource.uisounds.aeonfuse.glass')
        self.assertIsNone(ss.first_default(''))
        self.assertIsNone(ss.first_default('resource.uisounds.aeonfuse.felt'))
        self.assertIsNone(ss.first_default('resource.uisounds.other'))

    def test_sfx(self):
        self.assertEqual(ss.sfx('kodi'), 'special://xbmc/addons/resource.uisounds.kodi/resources/click.wav')
        self.assertEqual(ss.sfx(''), 'special://home/addons/resource.uisounds.aeonfuse.glass/resources/click.wav')


if __name__ == '__main__':
    unittest.main()
