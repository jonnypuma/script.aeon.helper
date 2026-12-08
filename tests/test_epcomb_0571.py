# -*- coding: utf-8 -*-
"""0.3.135: album length text and the album folder paths the Song list knows."""
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
for name in ('xbmc', 'xbmcaddon', 'xbmcgui'):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules.setdefault('nextaired', types.ModuleType('nextaired'))
import epcomb  # noqa: E402


class AlbumTest(unittest.TestCase):
    def test_length(self):
        self.assertEqual(epcomb.album_length(45 * 60 + 10), '45 min')
        self.assertEqual(epcomb.album_length(64 * 60), '1h 04m')

    def test_paths(self):
        for path, albumid in (('musicdb://artists/12/34/', '34'), ('musicdb://albums/7/', '7'),
                              ('musicdb://genres/3/-1/88/', '88'), ('musicdb://artists/12/34/?xsp=x', '34')):
            self.assertEqual(epcomb.ALBUM_PATH.match(path).group(1), albumid, path)
        for path in ('musicdb://songs/', 'musicdb://artists/12/', 'videodb://movies/titles/'):
            self.assertIsNone(epcomb.ALBUM_PATH.match(path), path)


if __name__ == '__main__':
    unittest.main()
