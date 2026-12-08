# -*- coding: utf-8 -*-
import os
import struct
import sys
import unittest
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from resources.lib import persondata as pd  # noqa: E402

MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October',
          'November', 'December']


def film(tmdb, title, year, role='', votes=0, name="Peter O'Toole"):
    return {'type': 'movie', 'label': title, 'title': title, 'year': year, 'votes': str(votes), 'rating': 7.25,
            'uniqueid': {'tmdb': str(tmdb)}, 'art': {'poster': 'p%d' % tmdb},
            'file': 'plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=movie&tmdb_id=%d' % tmdb,
            'cast': [{'name': name, 'role': role}]}


class PersonData(unittest.TestCase):
    def test_person_from_list(self):
        files = [{'label': 'Alec Guinness', 'file': 'plugin://x/?info=details&tmdb_type=person&tmdb_id=12248'},
                 {'label': "Peter O’Toole", 'file': 'plugin://x/?info=details&tmdb_type=person&tmdb_id=11390'}]
        self.assertEqual(pd.person_from_list(files, "Peter O'Toole"), 11390)
        self.assertEqual(pd.person_from_list(files, 'Nobody'), 0)

    def test_credits(self):
        movies = [film(947, 'Lawrence of Arabia', 1962, 'T.E. Lawrence', 3000), film(947, 'Lawrence of Arabia', 1962),
                  {'type': 'directory', 'label': 'Next page'}, film(2062, 'Ratatouille', 2007, 'Anton Ego (voice)', 19000)]
        shows = [{'type': 'tvshow', 'label': 'The Tudors', 'year': 2007, 'uniqueid': {'tmdb': '2942'}, 'art': {},
                  'cast': [{'name': "Peter O'Toole", 'role': 'Pope Paul III'}]}]
        got = pd.credits(movies, shows, "Peter O'Toole")
        self.assertEqual([c['title'] for c in got], ['Lawrence of Arabia', 'Ratatouille', 'The Tudors'])
        self.assertEqual(got[0]['role'], 'T.E. Lawrence')
        self.assertEqual(got[2]['kind'], 'tv')
        self.assertEqual(pd.known_for(got, 2), ['Ratatouille', 'Lawrence of Arabia'])

    def test_dates(self):
        self.assertEqual(pd.long_date('1932-08-02', MONTHS), '2 August 1932')
        self.assertEqual(pd.long_date('', MONTHS), '')
        self.assertEqual(pd.age('1932-08-02', '2013-12-14', (2026, 12, 8)), 81)
        self.assertEqual(pd.age('1990-12-09', '', (2026, 12, 8)), 35)
        self.assertIsNone(pd.age('', '', (2026, 12, 8)))
        self.assertEqual(pd.short_place('Leeds, West Riding of Yorkshire, England, UK'), 'Leeds, England')
        self.assertEqual(pd.short_place('Connemara, Ireland'), 'Connemara, Ireland')

    def test_credits_from_rows(self):
        rows = [{'parent': 'movie.947', 'title': 'Lawrence of Arabia', 'year': 1962, 'role': 'Sherif Ali', 'votes': 3679,
                 'rating': 7.9, 'poster': '/a.jpg', 'fanart': '/b.jpg', 'crew': 0},
                {'parent': 'tv.60898', 'title': 'A Show', 'year': None, 'premiered': '2015-02-01', 'role': 'Narrator',
                 'votes': 10, 'crew': 0},
                {'parent': 'movie.1', 'title': 'Directed', 'year': 1990, 'role': 'Director', 'votes': 50, 'crew': 1},
                {'parent': 'movie.1', 'title': 'Directed', 'year': 1990, 'role': 'Writer', 'votes': 50, 'crew': 1},
                {'parent': 'movie.947', 'title': 'Lawrence of Arabia', 'year': 1962, 'role': 'Producer', 'votes': 3679,
                 'crew': 1},
                {'parent': 'collection.9', 'title': 'Not a title', 'votes': 999, 'crew': 0}]
        acted = pd.credits_from_rows(rows)
        self.assertEqual([c['title'] for c in acted], ['Lawrence of Arabia', 'A Show'])
        self.assertEqual(acted[0]['poster'], 'https://image.tmdb.org/t/p/w342/a.jpg')
        self.assertEqual((acted[0]['kind'], acted[0]['tmdb'], acted[0]['role']), ('movie', '947', 'Sherif Ali'))
        self.assertEqual((acted[1]['kind'], acted[1]['year']), ('tv', 2015))
        both = pd.credits_from_rows(rows, crew=True)
        self.assertEqual([c['title'] for c in both], ['Lawrence of Arabia', 'A Show', 'Directed'])
        self.assertEqual(both[0]['role'], 'Sherif Ali')
        self.assertFalse(both[0].get('crew'))
        self.assertEqual((both[2]['role'], both[2]['crew']), ('Director, Writer', True))

    def test_known_for_billing(self):
        items = [{'title': 'Voice part', 'votes': 17000, 'billing': 5}, {'title': 'Lead', 'votes': 3679, 'billing': 0},
                 {'title': 'Talk show', 'votes': 9000, 'billing': 0, 'role': 'Self - Guest'},
                 {'title': 'Small part', 'votes': 10000, 'billing': 8}]
        self.assertEqual(pd.known_for(items), ['Lead', 'Voice part', 'Small part'])
        self.assertTrue(pd.is_self({'role': 'Himself'}))
        self.assertFalse(pd.is_self({'role': 'Selfridge'}))

    def test_timeline(self):
        items = [{'year': 1962, 'dbid': 5}, {'year': 1962}, {'year': 1968}, {'year': 2012}, {'year': 0}]
        t = pd.timeline(items)
        self.assertEqual(len(t['cols']), pd.COLS)
        c62 = t['col'](1962)
        self.assertEqual(t['cols'][c62]['lib'], 1)
        self.assertEqual(t['cols'][c62]['n'], 1)
        self.assertEqual(t['cols'][t['col'](1970)]['decade'], '1970s')
        self.assertEqual(t['col'](1960), 0)                   # 1962 - 2 years
        self.assertGreaterEqual(t['col'](2014), pd.COLS - 2)  # 2012 + 2 years: the last year's share of columns
        self.assertEqual(sum(1 for c in t['cols'] if c['decade']), 6)
        short = pd.timeline([{'year': 2001}, {'year': 2005}])
        self.assertLess(short['col'](2001), short['col'](2005))
        self.assertGreater(short['col'](2001), 20)            # a short career sits in the middle
        late = pd.timeline([{'year': 1960}, {'year': 2010}, {'year': 2024, 'role': 'Self (archive footage)'},
                            {'year': 2022, 'role': 'Doctor'}, {'year': 2023, 'role': 'Himself', 'dbid': 4}], until=2016)
        self.assertEqual(late['first'], 1958)
        self.assertGreaterEqual(late['col'](2025), pd.COLS - 2)    # a library title (2023) sets the end, + 2 years
        self.assertEqual(sum(c['n'] for c in late['cols']), 4)     # everything inside the span leaves a dot
        cut = pd.timeline([{'year': 1960}, {'year': 2010}, {'year': 2024, 'role': 'Self (archive footage)'}], until=2016)
        self.assertGreaterEqual(cut['col'](2012), pd.COLS - 2)     # archive footage has no say in the span
        self.assertEqual(sum(c['n'] for c in cut['cols']), 2)      # and leaves no dot outside it
        long = pd.timeline([{'year': 1920}, {'year': 2020}])
        self.assertTrue(0 < long['col'](1920) < long['col'](2020) < pd.COLS)

    def test_png(self):
        lines = pd.leader_lines([10, 12, -1], 0)
        self.assertEqual(len(lines), 2)
        data = pd.png_lines(lines)
        self.assertTrue(data.startswith(b'\x89PNG'))
        w, h = struct.unpack('>II', data[16:24])
        self.assertEqual((w, h), (pd.PIC_W, pd.PIC_H))
        idat = data.index(b'IDAT')
        size = struct.unpack('>I', data[idat - 4:idat])[0]
        raw = zlib.decompress(data[idat + 4:idat + 4 + size])
        self.assertEqual(data[25], 4)                       # grey + alpha (0.3.142)
        self.assertEqual(len(raw), h * (1 + w * 2))
        x = pd.poster_cx(0) + (pd.SLOTS - 3) * pd.POSTER_STEP // 2   # three titles: centred
        row = 12
        alpha = raw[row * (1 + w * 2) + 1 + x * 2 + 1]
        self.assertGreater(alpha, 200)
        self.assertEqual(pd.offsets(5), [0])
        self.assertEqual(pd.offsets(13), [0, 1, 2])


if __name__ == '__main__':
    unittest.main()
