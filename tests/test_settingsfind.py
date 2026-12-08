import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from resources.lib.settingsfind import fold, helps, index, search

XML = '''<window><controls>
<include content="Dlg_SkinCategory"><param name="id" value="9600"/><param name="top" value="199"/><param name="label" value="$LOCALIZE[31725]"/><param name="key" value="appearance"/></include>
<include content="Dlg_SkinCategory"><param name="id" value="9551"/><param name="top" value="269"/><param name="label" value="$LOCALIZE[10000]"/><param name="key" value="home"/></include>
<control type="group"><visible>String.IsEqual(Window(Home).Property(aeon.skincat),appearance)</visible>
 <control type="grouplist" id="9770">
  <control type="group"><include content="Dlg_SkinRowChrome"><param name="id" value="9744"/><param name="label" value="$ADDON[skin.aeon.fuse 32249]"/></include><control type="button" id="9744"/></control>
  <control type="group"><control type="label"><label>FUSED GLASS</label></control></control>
  <control type="group"><visible>$EXP[FGS]</visible><include content="Dlg_SkinRowChrome"><param name="id" value="9508"/><param name="label" value="Gold focus accent"/></include><control type="button" id="9508"/></control>
 </control>
</control>
<control type="group"><visible>String.IsEqual(Window(Home).Property(aeon.skincat),time)</visible>
  <control type="group"><include content="Dlg_SkinRowChrome"><param name="id" value="9511"/><param name="label" value="Dead page"/></include><control type="button" id="9511"/></control>
</control>
</controls></window>'''


class Find(unittest.TestCase):
    def test_index(self):
        d = index(XML)
        self.assertEqual([c[0] for c in d['categories']], ['appearance', 'home'])
        rows = {r['id']: r for r in d['rows']}
        self.assertEqual(sorted(rows), [9508, 9744])               # the dead page is left out
        self.assertEqual(rows[9508]['heading'], 'FUSED GLASS')
        self.assertEqual(rows[9508]['visible'], ['$EXP[FGS]'])
        self.assertEqual(rows[9744]['page'], 'appearance')

    def test_search(self):
        rows = [{'name': 'Panel shadow', 'help': ''}, {'name': 'Gold focus accent', 'help': 'the focus bar in gold'},
                {'name': 'Focus highlight', 'help': ''}, {'name': 'Menu background', 'help': 'Fanart or a plain shadow'}]
        self.assertEqual([r['name'] for r in search('focus', rows)], ['Focus highlight', 'Gold focus accent'])
        self.assertEqual([r['name'] for r in search('shadow', rows)], ['Panel shadow', 'Menu background'])
        self.assertEqual(search('   ', rows), [])
        self.assertEqual([r['name'] for r in search('GOLD acc', rows)], ['Gold focus accent'])

    def test_fold(self):
        self.assertEqual(fold('[UPPERCASE]Écran[/UPPERCASE]'), 'ecran')

    def test_helps(self):
        self.assertEqual(helps('<variable name="Dlg_SkinHelp">\n<value condition="Control.HasFocus(9508)">$ADDON[x 1]</value>\n</variable>'),
                         {9508: '$ADDON[x 1]'})


if __name__ == '__main__':
    unittest.main()
