import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for name in ('xbmc', 'xbmcgui', 'xbmcvfs'):
    sys.modules.setdefault(name, types.ModuleType(name))
import logocache  # noqa: E402


class OsdCast(unittest.TestCase):
    """The names under the plot beside Fusion's player controls (skin 0.59.1)."""

    def test_first_four_on_one_line(self):
        self.assertEqual(logocache.first_names("Peter O'Toole\nAlec Guinness\nAnthony Quinn\nJack Hawkins\nOmar Sharif"),
                         "Peter O'Toole, Alec Guinness, Anthony Quinn, Jack Hawkins")

    def test_empty_and_doubles(self):
        self.assertEqual(logocache.first_names(''), '')
        self.assertEqual(logocache.first_names('A\n\nA\n B '), 'A, B')

    def test_subtitle_language_by_name(self):
        said, label = [], ['eng']
        xbmc, gui = logocache.xbmc, logocache.xbmcgui
        old = {k: getattr(m, k, None) for m, k in ((xbmc, 'getInfoLabel'), (xbmc, 'getCondVisibility'), (gui, 'Window'))}
        window = type('W', (), {'setProperty': lambda self, k, v: said.append((k, v))})()
        name = logocache.playerfacts.language_name
        xbmc.getInfoLabel, xbmc.getCondVisibility, gui.Window = lambda _: label[0], lambda _: True, lambda _: window
        logocache.playerfacts.language_name = lambda code: {'eng': 'English', 'nor': 'Norwegian'}.get(code, code)
        try:
            state = {}
            logocache.tick_subs(state); logocache.tick_subs(state)
            label[0] = 'nor'; logocache.tick_subs(state)
            label[0] = ''; logocache.tick_subs(state)
        finally:
            logocache.playerfacts.language_name = name
            xbmc.getInfoLabel, xbmc.getCondVisibility, gui.Window = old['getInfoLabel'], old['getCondVisibility'], old['Window']
        self.assertEqual(said, [('aeon.osd.subs', 'English'), ('aeon.osd.subs', 'Norwegian'), ('aeon.osd.subs', '')])


if __name__ == '__main__':
    unittest.main()
