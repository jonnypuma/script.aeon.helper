# -*- coding: utf-8 -*-
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from resources.lib import arrlink

# shapes as Radarr 7.0 / Sonarr 4.0 send them (box, 2026-12-09), trimmed
FILM = {'title': 'Lawrence of Arabia', 'year': 1962, 'tmdbId': 947, 'monitored': False, 'minimumAvailability': 'announced',
        'folderName': '/x/Lawrence of Arabia (1962)', 'images': [{'coverType': 'poster', 'remoteUrl': 'https://image.tmdb.org/p.jpg',
                                                                 'url': '/MediaCover/1/poster.jpg'}]}
SHOW = {'title': 'Breaking Bad', 'year': 2008, 'tvdbId': 81189, 'tmdbId': 1396, 'remotePoster': 'https://artworks.thetvdb.com/b.jpg',
        'seasons': [{'seasonNumber': 1, 'monitored': True}], 'languageProfileId': 1, 'path': '/x/Breaking Bad', 'id': 0}
HELD = dict(SHOW, id=1765, monitored=True, statistics={'percentOfEpisodes': 100.0, 'episodeCount': 62})


class TestArrLink(unittest.TestCase):
    def test_app_and_title(self):
        self.assertEqual(arrlink.app_for('movie'), 'radarr')
        self.assertEqual(arrlink.app_for('TV'), 'sonarr')
        self.assertEqual(arrlink.app_for('album'), '')
        self.assertEqual(arrlink.title_year(FILM), 'Lawrence of Arabia (1962)')
        self.assertEqual(arrlink.title_year({'title': 'No year'}), 'No year')
        self.assertEqual(arrlink.title_year({'title': "Gulliver's Travels (1996)", 'year': 1996}), "Gulliver's Travels (1996)")
        self.assertEqual(arrlink.title_year({'title': 'Becket', 'year': 1964}), 'Becket (1964)')

    def test_free_and_folders(self):
        self.assertEqual(arrlink.free_text(129.9e12), '129.9 TB')
        self.assertEqual(arrlink.free_text(812e9), '812 GB')
        self.assertEqual(arrlink.free_text(5.6e12), '5.6 TB')
        self.assertEqual(arrlink.free_text(0), '')
        roots = [{'path': '/TS863/Media/4K Movies', 'accessible': True, 'freeSpace': 5.6e12},
                 {'path': '/gone', 'accessible': False}, {'path': '/EC2480/Media2/Movies', 'freeSpace': 129.9e12}]
        self.assertEqual(arrlink.folders(roots), [('/TS863/Media/4K Movies', '5.6 TB'), ('/EC2480/Media2/Movies', '129.9 TB')])
        self.assertEqual(arrlink.profiles([{'id': 4, 'name': 'HD-1080p'}, {'name': 'no id'}]), [(4, 'HD-1080p')])

    def test_poster_never_the_app_address(self):
        self.assertEqual(arrlink.poster(FILM), 'https://image.tmdb.org/p.jpg')
        self.assertEqual(arrlink.poster(SHOW), 'https://artworks.thetvdb.com/b.jpg')
        self.assertEqual(arrlink.poster({'images': [{'coverType': 'poster', 'url': '/MediaCover/1/poster.jpg'}]}), '')

    def test_state(self):
        self.assertEqual(arrlink.state('radarr', {'hasFile': True}), 'have')
        self.assertEqual(arrlink.state('radarr', {'monitored': True}), 'wanted')
        self.assertEqual(arrlink.state('radarr', {}), 'off')
        self.assertEqual(arrlink.state('sonarr', HELD), 'have')
        self.assertEqual(arrlink.state('sonarr', dict(HELD, statistics={'percentOfEpisodes': 40})), 'wanted')
        self.assertTrue(arrlink.in_app(HELD))
        self.assertFalse(arrlink.in_app(SHOW))
        self.assertFalse(arrlink.in_app(FILM))

    def test_series_match(self):
        other = dict(SHOW, title='Breaking Band', tmdbId=0)
        self.assertIs(arrlink.series_match([other, SHOW], '1396'), SHOW)
        self.assertIsNone(arrlink.series_match([other], 1396))
        self.assertIs(arrlink.series_match([other, SHOW], ''), other)
        self.assertIsNone(arrlink.series_match([], 1396))

    def test_movie_body(self):
        body = arrlink.movie_body(FILM, '4', '/EC2480/Media2/Movies', True)
        self.assertEqual(body['qualityProfileId'], 4)
        self.assertEqual(body['rootFolderPath'], '/EC2480/Media2/Movies')
        self.assertTrue(body['monitored'])
        self.assertEqual(body['minimumAvailability'], 'announced')
        self.assertEqual(body['addOptions'], {'searchForMovie': True, 'monitor': 'movieOnly'})
        self.assertNotIn('id', body)
        self.assertNotIn('folderName', body)
        self.assertEqual(body['tmdbId'], 947)
        self.assertFalse(FILM['monitored'])                     # the lookup itself is left alone
        self.assertFalse(arrlink.movie_body(FILM, 1, '/m', False)['addOptions']['searchForMovie'])

    def test_series_body(self):
        body = arrlink.series_body(SHOW, 6, '/EC2480/Media2/TV', True)
        self.assertEqual(body['qualityProfileId'], 6)
        self.assertEqual(body['rootFolderPath'], '/EC2480/Media2/TV')
        self.assertTrue(body['seasonFolder'])
        self.assertEqual(body['languageProfileId'], 1)
        self.assertEqual(body['addOptions'], {'monitor': 'all', 'searchForMissingEpisodes': True, 'searchForCutoffUnmetEpisodes': False})
        self.assertEqual(body['seriesType'], 'standard')
        self.assertNotIn('id', body)
        self.assertNotIn('path', body)
        self.assertEqual(body['tvdbId'], 81189)

    def test_error_text(self):
        self.assertEqual(arrlink.error_text('[{"propertyName": "Path", "errorMessage": "This movie has already been added"}]'),
                         'This movie has already been added')
        self.assertEqual(arrlink.error_text('{"message": "Unauthorized"}'), 'Unauthorized')
        self.assertEqual(arrlink.error_text(b'Bad Gateway'), 'Bad Gateway')
        self.assertEqual(arrlink.short('a  b\nc'), 'a b c')
        self.assertTrue(arrlink.short('x' * 200, 10).endswith('…'))


if __name__ == '__main__':
    unittest.main()
