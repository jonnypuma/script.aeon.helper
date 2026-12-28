# -*- coding: utf-8 -*-
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from resources.lib import ratecard as r  # noqa: E402


def ep(n, played=1, path=None):
    return {'episodeid': 100 + n, 'episode': n, 'playcount': played, 'file': path or 'e%d.mkv' % n}


def test_finished():
    assert r.finished(0, 0, True)
    assert r.finished(5400, 6000, False)            # stopped in the credits
    assert not r.finished(5399, 6000, False)
    assert not r.finished(10, 0, False)             # length never known


def test_season_over():
    season = [ep(1), ep(2), ep(3, 0)]
    assert r.season_over(season, 103)               # its own play is not counted yet
    assert not r.season_over(season, 102)           # not the last one
    assert not r.season_over([ep(1), ep(2, 0), ep(3, 0)], 103)      # episode 2 was skipped
    assert not r.season_over([ep(1, 0)], 101)       # one episode is not a season
    assert not r.season_over(season, 999)
    assert not r.season_over([], 101)


def test_season_over_double_episode():
    season = [ep(1), ep(2, 0, 'two.mkv'), ep(3, 0, 'two.mkv')]
    assert r.season_over(season, 102)               # Kodi plays the file as its first episode
    assert r.season_over(season, 103)


def test_coming():
    entries = [{'showtitle': 'Last Samurai Standing', 'season': 2, 'episode': 4}, {'showtitle': 'Other', 'season': '1', 'episode': None}]
    assert r.coming(entries, 'last samurai standing', 2, 3)
    assert not r.coming(entries, 'Last Samurai Standing', 2, 4)
    assert not r.coming(entries, 'Last Samurai Standing', 1, 6)
    assert not r.coming(entries, 'Other', 1, 1)
    assert not r.coming(None, 'Other', 1, 1)


def test_fresh():
    assert r.fresh('2026-12-14', '2026-12-21')
    assert not r.fresh('2026-11-01', '2026-12-21')
    assert not r.fresh('', '2026-12-21')


def test_picture():
    assert r.picture({'landscape': 'l', 'fanart': 'f'}) == 'f'
    assert r.picture({'tvshow.fanart': 't', 'poster': 'p'}) == 't'
    assert r.picture({'poster': 'p'}) == ''
    assert r.picture(None) == ''


def test_cover():
    assert r.cover({'album.thumb': 'c', 'artist.fanart': 'f', 'artist.thumb': 'a'}) == 'f'
    assert r.cover({'album.thumb': 'c', 'artist.clearlogo': 'l'}) == 'c'
    assert r.cover(None) == ''


def test_star_at():
    assert r.star_at(9) == 109 and r.star_at(10) == 110 and r.star_at(1) == 101
    assert r.star_at(0) == 107 and r.star_at(None) == 107 and r.star_at('x') == 107
