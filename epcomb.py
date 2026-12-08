# -*- coding: utf-8 -*-
"""The Fused Glass library view Episode combined (skin 0.44.0, helper 0.3.75).

plugin://script.aeon.helper/?info=seasons&path=<Container.FolderPath>  (path last: it may hold & and ?)
    the seasons of the show of an episode list, for the view's season pills: label "Season 3", label2 the number of
    episodes, aeon.ec.done = 1 when every episode is watched, aeon.ec.here = 1 for the season on screen. As it runs it
    sets Window(Home) aeon.ec.stats ("3 of 8 episodes watched"), aeon.ec.prog ("1 in progress") and aeon.ec.next ("S3 E5 airs
    Wednesday 18 November") for the season on screen.
publish_focus(dbtype, dbid): the service, when the episode in focus of list 538 changes: aeon.ec.left ("38 min left")
    and aeon.ec.resume ("35:44 of 73:34 · 38 min left"), empty for an episode not started."""
import datetime
import json
import re

import xbmc
import xbmcaddon
import xbmcgui

import nextaired
from resources.lib import favspot

PATH = re.compile(r'videodb://[a-z]+/(?:titles/)?(\d+)/(-?\d+)/?(?:[?#]|$)')


def rpc(method, params):
    request = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})
    return json.loads(xbmc.executeJSONRPC(request)).get('result') or {}


def text(ident, default):
    try:
        return xbmcaddon.Addon('skin.aeon.fuse').getLocalizedString(ident) or default
    except Exception:
        return default


def show_season(path):
    """videodb://tvshows/titles/2301/3/ -> (2301, 3); (0, None) when the path is not one season of one show."""
    found = PATH.search(path or '')
    return (int(found.group(1)), int(found.group(2))) if found else (0, None)


def clock(seconds):
    seconds = int(seconds or 0)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return '%d:%02d:%02d' % (hours, minutes, secs) if hours else '%d:%02d' % (minutes, secs)


def seasons(path):
    """(path, ListItem, isfolder) for the season pills."""
    home = xbmcgui.Window(10000)
    showid, here = show_season(path)
    if not showid:
        home.clearProperty('aeon.ec.stats')
        home.clearProperty('aeon.ec.prog')
        home.clearProperty('aeon.ec.next')
        return []
    found = rpc('VideoLibrary.GetSeasons', {'tvshowid': showid, 'properties': ['season', 'episode', 'watchedepisodes']}).get('seasons') or []
    word = xbmc.getLocalizedString(20373)
    items = []
    for season in sorted(found, key=lambda s: (s.get('season', 0) == 0, s.get('season', 0))):
        number = season.get('season', 0)
        label = xbmc.getLocalizedString(20381) if number == 0 else '%s %d' % (word, number)
        item = xbmcgui.ListItem(label, str(season.get('episode') or 0), offscreen=True)
        if season.get('episode') and season.get('watchedepisodes', 0) >= season.get('episode'):
            item.setProperty('aeon.ec.done', '1')
        if number == here:
            item.setProperty('aeon.ec.here', '1')
        items.append(('videodb://tvshows/titles/%d/%d/' % (showid, number), item, True))
    # the season on screen: how far you are, and the next airing of the show
    episodes = rpc('VideoLibrary.GetEpisodes', {'tvshowid': showid, 'season': here, 'properties': ['playcount', 'resume']}).get('episodes') or []
    started = sum(1 for e in episodes if not e.get('playcount') and ((e.get('resume') or {}).get('position') or 0) > 0)
    watched = sum(1 for e in episodes if e.get('playcount'))
    # 0.3.135 (skin 0.57.1, the info panel rule): "0 of 8 episodes watched · 1 in progress", as the other season views
    # its season block is narrow: "1 in progress" goes on a line of its own (aeon.ec.prog)
    stats = prog = ''
    if episodes:
        stats = u'%d %s %d %s' % (watched, text(32285, 'of'), len(episodes), text(32323, 'episodes watched'))
        if started:
            prog = favspot.fill(text(32541, '{n} in progress'), n=started)
    home.setProperty('aeon.ec.stats', stats)
    home.setProperty('aeon.ec.prog', prog)
    title = (rpc('VideoLibrary.GetTVShowDetails', {'tvshowid': showid, 'properties': ['title']}).get('tvshowdetails') or {}).get('title')
    today = datetime.date.today()
    airing = favspot.next_airing(nextaired.kept('episodes'), title, today)
    nxt = ''
    if airing:
        date = favspot.air_date(airing.get('premiered'), today, [xbmc.getLocalizedString(n) for n in range(11, 18)],
                                [xbmc.getLocalizedString(n) for n in range(21, 33)],
                                {'today': xbmc.getLocalizedString(33006), 'tomorrow': xbmc.getLocalizedString(33007)})
        nxt = favspot.fill(text(32513, '{episode} airs {date}'), episode=favspot.episode_tag(airing.get('season'), airing.get('episode')), date=date)
    home.setProperty('aeon.ec.next', nxt)
    return items


DETAILS = {'movie': ('VideoLibrary.GetMovieDetails', 'movieid', 'moviedetails'),
           'episode': ('VideoLibrary.GetEpisodeDetails', 'episodeid', 'episodedetails'),
           'musicvideo': ('VideoLibrary.GetMusicVideoDetails', 'musicvideoid', 'musicvideodetails')}


def resume_text(dbtype, dbid):
    """("0·05 left", "53:19 of 58:09  ·  0·05 left") for a film, episode or music video in progress, else ('', '').
    0.3.135: the time left as the rows write it (user, skin 0.56.53: "3·29 left", not "209 min left")."""
    if dbtype not in DETAILS or not str(dbid).isdigit():
        return '', ''
    method, idkey, key = DETAILS[dbtype]
    details = rpc(method, {idkey: int(dbid), 'properties': ['resume', 'runtime']}).get(key) or {}
    position = float((details.get('resume') or {}).get('position') or 0)
    total = float((details.get('resume') or {}).get('total') or 0) or float(details.get('runtime') or 0)
    if position <= 0 or not total:
        return '', ''
    _pct, minutes = favspot.progress(details)
    minutes = max(1, int(minutes))
    left = favspot.fill(text(32606, '{t} left'), t=u'%d·%02d' % (minutes // 60, minutes % 60))
    return left, u'%s  ·  %s' % (favspot.fill(text(32546, '{time} of {total}'), time=clock(position), total=clock(total)), left)


def publish_focus(dbtype, dbid):
    """Episode combined (list 538): aeon.ec.left / aeon.ec.resume"""
    home = xbmcgui.Window(10000)
    left, resume = resume_text(dbtype, dbid) if dbtype == 'episode' else ('', '')
    home.setProperty('aeon.ec.left', left)
    home.setProperty('aeon.ec.resume', resume)


ALBUM_PATH = re.compile(r'^musicdb://(?:albums|artists/-?\d+|genres/\d+/-?\d+|years/\d+|recentlyaddedalbums|recentlyplayedalbums|top100/albums)/(\d+)/')
_ALBUM = {'path': None}
_ALBUM_LEN = {}


def album_length(seconds):
    """'45 min', '1h 04m' (as the skin's FG_M_Len writes an album's length)"""
    minutes = int(round(seconds / 60.0))
    return '%d min' % minutes if minutes < 60 else '%dh %02dm' % (minutes // 60, minutes % 60)


def publish_album(path):
    """0.3.135 (skin 0.57.1, the info panel rule): the Song list's album block says year · tracks · length · genres;
    Kodi gives no album length, so for the songs of one album on screen (musicdb://.../<albumid>/) the service
    publishes aeon.alb.len ("41 min") with aeon.alb.path, the folder it belongs to; both empty otherwise."""
    if path == _ALBUM['path']:
        return
    _ALBUM['path'] = path
    found = ALBUM_PATH.match(path or '')
    text = ''
    if found:
        albumid = int(found.group(1))
        if albumid not in _ALBUM_LEN:
            songs = rpc('AudioLibrary.GetSongs', {'filter': {'albumid': albumid}, 'properties': ['duration']}).get('songs') or []
            total = sum(int(song.get('duration') or 0) for song in songs)
            _ALBUM_LEN[albumid] = album_length(total) if total else ''
        text = _ALBUM_LEN[albumid]
    home = xbmcgui.Window(10000)
    home.setProperty('aeon.alb.len', text)
    home.setProperty('aeon.alb.path', path if text else '')


_SET_YEARS = {}


def publish_setyears(dbtype, dbid):
    """0.3.135 (skin 0.57.1, the info panel rule): for a movie set in focus the years of its first and last film,
    aeon.pf.setyears ("1998 – 2005", one year when they are the same) with aeon.pf.setid; both empty otherwise."""
    home = xbmcgui.Window(10000)
    years = ''
    if dbtype == 'set' and str(dbid).isdigit():
        setid = int(dbid)
        if setid not in _SET_YEARS:
            films = (rpc('VideoLibrary.GetMovieSetDetails', {'setid': setid, 'movies': {'properties': ['year']}}).get('setdetails') or {}).get('movies') or []
            found = sorted(f.get('year') for f in films if f.get('year'))
            _SET_YEARS[setid] = '' if not found else ('%d' % found[0] if found[0] == found[-1] else u'%d – %d' % (found[0], found[-1]))
        years = _SET_YEARS[setid]
    home.setProperty('aeon.pf.setyears', years)
    home.setProperty('aeon.pf.setid', str(dbid) if years else '')


def publish_resume(dbtype, dbid):
    """0.3.135 (skin 0.57.1, the info panel rule's status line): the item in focus of any library view, when in
    progress: aeon.pf.resume ("53:19 of 58:09  ·  0·05 left") with aeon.pf.rtype / aeon.pf.rid naming the item, so a
    panel shows it only for its own item in focus; all three empty otherwise."""
    home = xbmcgui.Window(10000)
    _left, resume = resume_text(dbtype, dbid)
    home.setProperty('aeon.pf.resume', resume)
    home.setProperty('aeon.pf.rtype', dbtype if resume else '')
    home.setProperty('aeon.pf.rid', str(dbid) if resume else '')


_SHOW_OF = {}


def publish_season(dbtype, dbid):
    """0.3.115: for a season in focus (Fused Glass season views, skin 0.56.53) the next airing of its show:
    aeon.sn.next ("S3 E7 airs Wednesday 25 November"), aeon.sn.dbid the season it belongs to; both empty otherwise."""
    home = xbmcgui.Window(10000)
    nxt = ''
    if dbtype == 'season' and str(dbid).isdigit():
        seasonid = int(dbid)
        if seasonid not in _SHOW_OF:
            details = rpc('VideoLibrary.GetSeasonDetails', {'seasonid': seasonid, 'properties': ['tvshowid', 'showtitle']}).get('seasondetails') or {}
            _SHOW_OF[seasonid] = details.get('showtitle') or ''
        title = _SHOW_OF[seasonid]
        today = datetime.date.today()
        airing = favspot.next_airing(nextaired.kept('episodes'), title, today) if title else None
        if airing:
            date = favspot.air_date(airing.get('premiered'), today, [xbmc.getLocalizedString(n) for n in range(11, 18)],
                                    [xbmc.getLocalizedString(n) for n in range(21, 33)],
                                    {'today': xbmc.getLocalizedString(33006), 'tomorrow': xbmc.getLocalizedString(33007)})
            nxt = favspot.fill(text(32513, '{episode} airs {date}'), episode=favspot.episode_tag(airing.get('season'), airing.get('episode')), date=date)
    home.setProperty('aeon.sn.next', nxt)
    home.setProperty('aeon.sn.dbid', str(dbid) if nxt else '')
