# -*- coding: utf-8 -*-
"""0.3.152: the library matches of Home > Search carry title, file and folder (without them OK did nothing in Kodi)."""
import os
import sys
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
for name in ('xbmc', 'xbmcaddon', 'xbmcgui'):
    sys.modules.setdefault(name, types.ModuleType(name))
sys.modules.setdefault('nextaired', types.ModuleType('nextaired'))
import searchwin  # noqa: E402

SHOW = {'tvshowid': 7, 'title': 'Cliff', 'label': 'Cliff', 'year': 2020, 'file': 'smb://nas/tv/Cliff (2020)/'}
FILM = {'movieid': 12, 'title': 'Red Cliff', 'label': 'Red Cliff', 'year': 2008, 'file': 'smb://nas/films/Red Cliff/Red Cliff.mkv',
        'resume': {'position': 60, 'total': 600}}


def ListItem(*_args, **_kw):
    item = mock.MagicMock()
    item.getVideoInfoTag.return_value = item.tag
    return item


def items(kind, shows, films):
    asked = []

    def rpc(method, params):
        asked.append((method, params))
        return {'tvshows': shows} if method.endswith('GetTVShows') else {'movies': films}
    with mock.patch.object(searchwin, 'rpc', rpc), mock.patch.object(searchwin.xbmcgui, 'ListItem', ListItem, create=True), \
            mock.patch.object(searchwin.xbmc, 'getLocalizedString', str, create=True):
        return searchwin.library_items(kind, 'cliff'), asked


class SearchLibTest(unittest.TestCase):
    def test_film_is_complete(self):
        (found,), asked = items('movie', [], [FILM])
        path, item, isfolder = found
        self.assertEqual((path, isfolder), ('videodb://movies/titles/12', False))
        item.tag.setTitle.assert_called_once_with('Red Cliff')
        item.tag.setFilenameAndPath.assert_called_once_with('smb://nas/films/Red Cliff/Red Cliff.mkv')
        item.tag.setPath.assert_called_once_with('smb://nas/films/Red Cliff/')
        item.tag.setResumePoint.assert_called_once_with(60.0, 600.0)
        self.assertIn('file', asked[0][1]['properties'])

    def test_show_is_complete(self):
        found, asked = items('all', [SHOW], [FILM])
        path, item, isfolder = found[0]
        self.assertEqual((len(found), path, isfolder), (2, 'videodb://tvshows/titles/7/', True))
        item.tag.setTitle.assert_called_once_with('Cliff')
        item.tag.setPath.assert_called_once_with('smb://nas/tv/Cliff (2020)/')
        self.assertIn('file', asked[0][1]['properties'])

    def test_film_without_file_keeps_its_title(self):
        (found,), _asked = items('movie', [], [dict(FILM, file='')])
        found[1].tag.setTitle.assert_called_once_with('Red Cliff')
        found[1].tag.setPath.assert_not_called()

    def test_folder(self):
        for path, want in (('smb://nas/a/b.mkv', 'smb://nas/a/'), ('D:\\films\\a\\b.mkv', 'D:\\films\\a\\'), ('', ''),
                           ('stack://smb://nas/a/cd1.avi , smb://nas/a/cd2.avi', 'smb://nas/a/')):
            self.assertEqual(searchwin.folder(path), want, path)


if __name__ == '__main__':
    unittest.main()
