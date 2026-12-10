# -*- coding: utf-8 -*-
"""0.3.144 the List view's last rows get their chips at once (skin 0.58.0, resources/lib/endchips.py).

While the Videos window shows a library view (0.3.145: any view the skin lists in endchips.json) of a big list, this reads the DBID / DBType / path
of the list's last ROWS rows (and, when the focus sits in a stretch Kodi has not reached yet, the rows around it)
through JSON-RPC (Kodi's main thread, as guiread does), asks the library for the stream details of the rows that are
still empty, and publishes one Window(Home) property per chip test the skin makes (extras/endchips.json): the paths of
the rows that pass it. The skin's rows test String.Contains(that property, ListItem.FileNameAndPath) while their own
field is empty. Nothing is published for a list Kodi fills within a few seconds anyway (fewer than MIN_ITEMS)."""
import json
import threading
import time

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import endchips

LIST = 510                    # skins without a "views" list in endchips.json (skin 0.58.0-0.58.3: the List view)
FLIP = 'aeon.tail.flip'          # skin 0.58.0: the List view's item layout swaps on it (endchips_0580.py)
MIN_ITEMS = 300               # Kodi fills a list of 300 films in about 2 s
AROUND = 40                   # rows read either side of a focus Kodi has not reached
METHODS = {'movie': ('VideoLibrary.GetMovieDetails', 'movieid', 'moviedetails'),
           'episode': ('VideoLibrary.GetEpisodeDetails', 'episodeid', 'episodedetails'),
           'musicvideo': ('VideoLibrary.GetMusicVideoDetails', 'musicvideoid', 'musicvideodetails')}
# one call for many rows, filtered by file name: 100 films in 0.9 s on the box, where 100 detail calls took 16 s
# (each reads the whole film record from MySQL)
LISTS = {'movie': ('VideoLibrary.GetMovies', 'movies', 'movieid'),
         'episode': ('VideoLibrary.GetEpisodes', 'episodes', 'episodeid'),
         'musicvideo': ('VideoLibrary.GetMusicVideos', 'musicvideos', 'musicvideoid')}
SINGLE = 10                   # rows a file-name filter did not find (stacks ...) asked one by one, at most
LIMIT = 4000                  # stream details kept between lists


def rpc(method, params):
    try:
        got = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
    except Exception:
        return {}
    return got.get('result') or {}


def file_name(path):
    """the library's "filename" of a row's path (the part after the last slash; none for a stack)"""
    path = path or ''
    if not path or path.startswith('stack://'):
        return ''
    return path.replace(chr(92), '/').rstrip('/').rsplit('/', 1)[-1]


def skin_file():
    """special://skin/extras/endchips.json: {'tests': [...], 'views': [list ids]} ({} when the skin has none)"""
    path = xbmcvfs.translatePath('special://skin/extras/endchips.json')
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f) or {}
    except Exception:
        return {}


def tests():
    """the skin's chip tests ([] when the skin has none)"""
    return [tuple(t) for t in skin_file().get('tests') or []]


def views():
    """0.3.145 (skin 0.58.4): the library views' list ids; every view, not only the List view (user 2026-12-10)"""
    return [int(v) for v in skin_file().get('views') or [LIST]]


def wanted(total, focus, focus_loaded, rows=endchips.ROWS, around=AROUND):
    """absolute places (0-based) to read: the last rows, and the rows around a focus Kodi has not reached"""
    places = set(endchips.last_rows(total, rows))
    if focus >= 0 and not focus_loaded:
        places.update(range(max(0, focus - around), min(total, focus + around + 1)))
    return sorted(places)


class EndChips(object):
    def __init__(self):
        self.key = None
        self.cache = {}           # (dbtype, dbid) -> {field: value}
        self.published = set()    # Home property names set now
        self.values = {}          # what they hold
        self.tests = None
        self.views = None
        self.list = LIST
        self.lock = threading.Lock()
        self.want = None
        self.worker = None

    def clear(self):
        home = xbmcgui.Window(10000)
        for name in self.published:
            home.clearProperty(name)
        self.published = set()
        self.values = {}

    def publish(self, rows):
        values = endchips.publish_map(rows, self.tests or [])
        if values == self.values:
            return
        home = xbmcgui.Window(10000)
        for name, text in values.items():
            if self.values.get(name) != text:
                home.setProperty(name, text)
        for name in self.published - set(values):
            home.clearProperty(name)
        self.published = set(values)
        self.values = values
        # the List view's two item layouts swap on this: every row is laid out again and reads its chip texts anew
        # (a row drawn before this publish would keep empty texts; visibility alone is tested every frame)
        home.setProperty(FLIP, '' if home.getProperty(FLIP) else '1')

    def read_rows(self, places):
        """[(dbtype, dbid, path, loaded)] of the list's rows at `places`, read on Kodi's main thread"""
        fields = ('DBType', 'DBID', 'FileNameAndPath', 'VideoResolution')
        out = []
        for start in range(0, len(places), 60):
            chunk = places[start:start + 60]
            names = ['Container(%d).ListItemAbsolute(%d).%s' % (self.list, i, f) for i in chunk for f in fields]
            got = rpc('XBMC.GetInfoLabels', {'labels': names})
            for i in chunk:
                v = [got.get('Container(%d).ListItemAbsolute(%d).%s' % (self.list, i, f), '') for f in fields]
                out.append((v[0], v[1], v[2], bool(v[3])))
        return out

    def details(self, kind, dbid):
        method = METHODS.get(kind)
        if not method or not str(dbid).isdigit():
            return None
        name, idkey, result = method
        got = rpc(name, {idkey: int(dbid), 'properties': ['streamdetails']}).get(result) or {}
        return endchips.values(got.get('streamdetails') or {})

    def fetch(self, items):
        """stream details of [(kind, dbid, path)] into self.cache: one filtered list call per kind, then single calls"""
        by_kind = {}
        for kind, dbid, path in items:
            by_kind.setdefault(kind, []).append((dbid, path))
        for kind, rows in by_kind.items():
            method, result, idkey = LISTS[kind]
            for start in range(0, len(rows), 100):
                chunk = rows[start:start + 100]
                names = sorted(set(file_name(path) for _dbid, path in chunk if file_name(path)))
                if not names:
                    continue
                got = rpc(method, {'properties': ['streamdetails'],
                                   'filter': {'field': 'filename', 'operator': 'is', 'value': names}}).get(result) or []
                for entry in got:
                    self.store((kind, str(entry.get(idkey))), endchips.values(entry.get('streamdetails') or {}))
            missing = [dbid for dbid, _path in rows if (kind, dbid) not in self.cache]
            for dbid in missing[:SINGLE]:
                vals = self.details(kind, dbid)
                if vals is not None:
                    self.store((kind, dbid), vals)

    def store(self, item, vals):
        if len(self.cache) > LIMIT:
            self.cache.clear()
        self.cache[item] = vals

    def work(self):
        while True:
            with self.lock:
                job = self.want
                self.want = None
                if job is None:
                    self.worker = None
                    return
            key, places = job
            t0 = time.time()
            todo = [(kind, dbid, path) for kind, dbid, path, loaded in self.read_rows(places)
                    if not loaded and path and kind in METHODS and str(dbid).isdigit()]   # loaded: Kodi has them
            t1 = time.time()
            self.fetch([(kind, dbid, path) for kind, dbid, path in todo if (kind, dbid) not in self.cache])
            rows = [(path, self.cache[(kind, dbid)]) for kind, dbid, path in todo if (kind, dbid) in self.cache]
            if key == self.key:
                self.publish(rows)
            xbmc.log('[script.aeon.helper] endchips: %d rows read in %.1fs, %d published after %.1fs'
                     % (len(places), t1 - t0, len(rows), time.time() - t0), xbmc.LOGINFO)

    def tick(self):
        if not xbmc.getCondVisibility('Window.IsVisible(videos)'):
            if self.published:
                self.clear()
            self.key = None
            return
        if not xbmc.getCondVisibility('Window.IsActive(videos)'):
            return                            # a dialog over the list: keep what is published
        if self.views is None:
            self.views = views()
        shown = [v for v in self.views if xbmc.getCondVisibility('Control.IsVisible(%d)' % v)]
        if not shown:
            return
        self.list = shown[0]
        try:
            total = int(xbmc.getInfoLabel('Container(%d).NumItems' % self.list) or 0)
            focus = int(xbmc.getInfoLabel('Container(%d).CurrentItem' % self.list) or 0) - 1
        except ValueError:
            return
        if total < MIN_ITEMS:
            if self.published:
                self.clear()
            self.key = None
            return
        if self.tests is None:
            self.tests = tests()
        if not self.tests:
            return
        focus_loaded = bool(rpc('XBMC.GetInfoLabels', {'labels': ['Container(%d).ListItem.VideoResolution' % self.list,
                                                                  'Container(%d).ListItem.DBID' % self.list]})
                            .get('Container(%d).ListItem.VideoResolution' % self.list))
        block = -1 if focus_loaded else focus // AROUND
        key = (self.list, xbmc.getInfoLabel('Container.FolderPath'), total, xbmc.getInfoLabel('Container.SortMethod'),
               xbmc.getInfoLabel('Container.SortOrder'), block)
        if key == self.key:
            return
        self.key = key
        places = wanted(total, focus, focus_loaded)
        with self.lock:
            self.want = (key, places)
            if self.worker is None:
                self.worker = threading.Thread(target=self.work)
                self.worker.daemon = True
                self.worker.start()
