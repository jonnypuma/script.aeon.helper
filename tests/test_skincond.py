# -*- coding: utf-8 -*-
"""resources/lib/skincond.py: Kodi conditions without Kodi, and values the skin treats like an empty skin string."""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'resources', 'lib'))
import skincond as sc  # noqa: E402

X = 'aeon.memtrim.mode'


class Parse(unittest.TestCase):
    def test_precedence(self):
        # NOT before AND before OR: a | b + c is a | [b + c]
        tree = sc.parse('A | B + !C')
        val = {'A': False, 'B': True, 'C': False}
        self.assertTrue(sc.evaluate(tree, lambda a: val[a]))
        val['C'] = True
        self.assertFalse(sc.evaluate(tree, lambda a: val[a]))

    def test_brackets_and_inner_operators(self):
        tree = sc.parse('![String.IsEqual(Skin.String(x),a+b) | Control.HasFocus(9)]')
        self.assertEqual(sc.atoms(tree), ['String.IsEqual(Skin.String(x),a+b)', 'Control.HasFocus(9)'])

    def test_atom_value(self):
        self.assertTrue(sc.atom_value('String.IsEmpty(Skin.String(%s))' % X, X, ''))
        self.assertFalse(sc.atom_value('String.IsEqual(Skin.String(%s),idle)' % X, X, 'free'))
        self.assertIsNone(sc.atom_value('Skin.HasSetting(y)', X, ''))
        self.assertTrue(sc.atom_value('Integer.IsGreater(Skin.String(%s),3)' % X, X, '5'))
        with self.assertRaises(sc.Unknown):
            sc.atom_value('String.IsEqual(ListItem.Label,Skin.String(%s))' % X, X, '')


class Default(unittest.TestCase):
    SKIN = '''<includes>
    <variable name="Name"><value condition="String.IsEqual(Skin.String(aeon.memtrim.mode),idle)">When idle</value><value>When free RAM is low</value></variable>
    <control type="button"><onclick condition="String.IsEqual(Skin.String(aeon.memtrim.mode),idle)">Skin.SetString(aeon.memtrim.mode,free)</onclick>
    <onclick condition="!String.IsEqual(Skin.String(aeon.memtrim.mode),idle)">Skin.SetString(aeon.memtrim.mode,idle)</onclick></control>
    <variable name="Pick"><value condition="String.IsEqual(Skin.String(aeon.look),fanart)">Fanart</value><value condition="String.IsEmpty(Skin.String(aeon.look))">Fanart</value><value>Colours</value></variable>
    <control type="label"><visible>String.IsEqual(Skin.String(aeon.edge),soft) + Skin.HasSetting(z)</visible></control>
    <control type="label"><label>$INFO[Skin.String(aeon.raw)]</label></control>
    <expression name="Chg_9543">!String.IsEmpty(Skin.String(aeon.memtrim.mode)) + !String.IsEqual(Skin.String(aeon.memtrim.mode),free)</expression>
    </includes>'''

    def test_cases(self):
        skin = sc.Skin(self.SKIN)
        self.assertTrue(skin.default_like('aeon.memtrim.mode', 'free'))     # named like the empty string
        self.assertFalse(skin.default_like('aeon.memtrim.mode', 'idle'))
        self.assertTrue(skin.default_like('aeon.look', 'fanart'))           # same text from the whole variable
        self.assertFalse(skin.default_like('aeon.look', 'colours'))
        self.assertFalse(skin.default_like('aeon.edge', 'soft'))            # a condition tells them apart
        self.assertFalse(skin.default_like('aeon.raw', 'x'))                # shown as is

    def test_real_skin(self):
        import glob
        import io
        files = glob.glob(os.path.join(HERE, '..', '..', 'skin.aeon.fuse', '1080i', '*.xml'))
        if not files:
            self.skipTest('skin not beside the helper')
        skin = sc.Skin(*[io.open(p, encoding='utf-8').read() for p in files])
        self.assertTrue(skin.default_like('aeon.memtrim.mode', 'free'))
        self.assertFalse(skin.default_like('aeon.memtrim.mode', 'idle'))


if __name__ == '__main__':
    unittest.main()
