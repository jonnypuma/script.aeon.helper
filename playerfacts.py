# -*- coding: utf-8 -*-
"""Facts about the video playing, for the Fused Glass information screen's "File and season" page (0.3.72).

RunScript(script.aeon.helper,playerfacts) when the screen opens publishes on Window(Home):
  aeon.pf.subs       subtitle languages, "Arabic, English x2, ..." (sorted, duplicates counted)
  aeon.pf.subcount   number of subtitle tracks
  aeon.pf.audio      audio tracks, "English · Portuguese"
  aeon.pf.audiocount number of audio tracks
  aeon.pf.size       file size, "7.9 GB"
  aeon.pf.file       the file name (no folder)
  aeon.pf.seasonpath videodb://tvshows/titles/<show>/<season>/ for a library episode (the page's season list)
  aeon.pf.seasonpos  the row of the episode playing in that list, from 0 (0.3.148: the list opens on it)
Kodi has no infolabels for these while playing; everything comes from JSON-RPC."""
import json
import os
import time

import xbmc
import xbmcgui

PROPS = ('aeon.pf.subs', 'aeon.pf.subcount', 'aeon.pf.audio', 'aeon.pf.audiocount', 'aeon.pf.size', 'aeon.pf.file', 'aeon.pf.seasonpath',
         'aeon.pf.seasonpos')


def rpc(method, params):
    request = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})
    return json.loads(xbmc.executeJSONRPC(request)).get('result') or {}


def language_name(code):
    if not code:
        return ''
    try:
        name = xbmc.convertLanguage(code, xbmc.ENGLISH_NAME)
    except Exception:
        name = ''
    return name or code


def counted(names):
    """['English', 'Arabic', 'English'] -> 'Arabic, English x2' (sorted)."""
    seen = {}
    for name in names:
        if name:
            seen[name] = seen.get(name, 0) + 1
    return ', '.join('%s x%d' % (n, c) if c > 1 else n for n, c in sorted(seen.items(), key=lambda kv: kv[0].lower()))


def playing_item(pid=None):
    """The library item playing: {'type': 'episode'|'movie'|..., 'id': n, 'tvshowid': n, 'season': n}."""
    if pid is None:
        players = [p for p in (rpc('Player.GetActivePlayers', {}) or []) if p.get('type') == 'video']
        if not players:
            return {}
        pid = players[0]['playerid']
    return rpc('Player.GetItem', {'playerid': pid, 'properties': ['tvshowid', 'season']}).get('item') or {}


def season_row(item):
    """Row of the episode playing in its season list (sorted by episode number, as Kodi lists a season)."""
    eps = rpc('VideoLibrary.GetEpisodes', {'tvshowid': item['tvshowid'], 'season': item.get('season', 0),
                                           'sort': {'method': 'episode'}}).get('episodes') or []
    ids = [e.get('episodeid') for e in eps]
    return ids.index(item.get('id')) if item.get('id') in ids else 0


def open_on(row, epid, home, limit=600.0):
    """The season list (9502) sits on a page Kodi only fills once it shows, so the skin's SetFocus(9502,<row>) on the
    first Down finds it empty and lands on the first episode. Wait (while the information screen is open) until the
    list has its rows, then step its selection to the episode playing, once; later visits find the list filled and
    the skin's SetFocus does it. Read over JSON-RPC (Kodi's main thread, no list-read freeze)."""
    t = time.time()
    while time.time() - t < limit:
        if not xbmc.getCondVisibility('Window.IsActive(fullscreeninfo)'):
            return
        got = rpc('XBMC.GetInfoLabels', {'labels': ['Container(9502).NumItems', 'Container(9502).CurrentItem']}) or {}
        num, cur = got.get('Container(9502).NumItems', ''), got.get('Container(9502).CurrentItem', '')
        if num.isdigit() and int(num) and cur.isdigit():
            names = ['Container(9502).ListItemAbsolute(%d).DBID' % i for i in range(int(num))]
            ids = rpc('XBMC.GetInfoLabels', {'labels': names}) or {}
            where = [i for i, n in enumerate(names) if ids.get(n) == str(epid)]
            if where:                          # the list's own order wins over the episode numbers
                row = where[0]
                home.setProperty('aeon.pf.seasonpos', str(row))
            if int(cur) == 1 and row:
                xbmc.executebuiltin('Control.Move(9502,%d)' % row)
            return
        xbmc.sleep(250)


def human_size(size):
    if not size:
        return ''
    gb = size / 1073741824.0
    if gb >= 1:
        return '%.1f GB' % gb
    return '%d MB' % round(size / 1048576.0)


def main():
    home = xbmcgui.Window(10000)
    for prop in PROPS:
        home.clearProperty(prop)
    players = [p for p in (rpc('Player.GetActivePlayers', {}) or []) if p.get('type') == 'video']
    if not players:
        return
    pid = players[0]['playerid']
    props = rpc('Player.GetProperties', {'playerid': pid, 'properties': ['subtitles', 'audiostreams']})
    subs = [language_name(s.get('language')) or s.get('name', '') for s in props.get('subtitles') or []]
    audio = [language_name(a.get('language')) or a.get('name', '') for a in props.get('audiostreams') or []]
    home.setProperty('aeon.pf.subs', counted(subs))
    home.setProperty('aeon.pf.subcount', str(len(subs)) if subs else '')
    home.setProperty('aeon.pf.audio', '  ·  '.join(a for a in audio if a))
    home.setProperty('aeon.pf.audiocount', str(len(audio)) if audio else '')
    item = playing_item(pid)
    if item.get('type') == 'episode' and item.get('tvshowid', -1) >= 0:
        home.setProperty('aeon.pf.seasonpath', 'videodb://tvshows/titles/%d/%d/' % (item['tvshowid'], item.get('season', 0)))
        row = season_row(item)
        home.setProperty('aeon.pf.seasonpos', str(row))
    path = xbmc.getInfoLabel('Player.FilenameAndPath')
    home.setProperty('aeon.pf.file', xbmc.getInfoLabel('Player.Filename'))
    if path and not path.startswith(('pvr://', 'plugin://', 'http://', 'https://')):
        details = rpc('Files.GetFileDetails', {'file': path, 'media': 'video', 'properties': ['size']}).get('filedetails') or {}
        home.setProperty('aeon.pf.size', human_size(details.get('size')))
    if home.getProperty('aeon.pf.seasonpath'):
        open_on(int(home.getProperty('aeon.pf.seasonpos') or 0), item.get('id'), home)     # last: it waits


def cast(dbtype, dbid):
    """Cast of a library episode / film / TV show (0.3.141) as (name, role, photo); a photo only when it is a real
    path (the library can hold bare file names such as 'Morfydd_Clark.jpg' that Kodi cannot find)."""
    if not dbid:
        return []
    if dbtype == 'episode':
        details = rpc('VideoLibrary.GetEpisodeDetails', {'episodeid': dbid, 'properties': ['cast']}).get('episodedetails') or {}
    elif dbtype == 'movie':
        details = rpc('VideoLibrary.GetMovieDetails', {'movieid': dbid, 'properties': ['cast']}).get('moviedetails') or {}
    elif dbtype == 'tvshow':
        details = rpc('VideoLibrary.GetTVShowDetails', {'tvshowid': dbid, 'properties': ['cast']}).get('tvshowdetails') or {}
    else:
        return []
    people = []
    for person in sorted(details.get('cast') or [], key=lambda c: c.get('order', 0)):
        thumb = person.get('thumbnail') or ''
        raw = thumb[len('image://'):] if thumb.startswith('image://') else thumb
        real = ('%3a' in raw.lower()[:12] or '://' in raw or raw.startswith('/') or os.path.isabs(raw))
        people.append((person.get('name', ''), person.get('role', ''), thumb if real else ''))
    return people
