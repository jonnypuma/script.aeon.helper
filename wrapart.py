# -*- coding: utf-8 -*-
"""0.3.135 posters of the Showcase's wrapped-around neighbours, at once (skin 0.57.1).

Showcase (wraplist 523) shows the titles left of the focused one; at the start of a list those are the list's last
titles. Kodi fills a library list's art from the first item to the last, so with 6,124 films those posters stayed
empty for about 45 seconds (user, 2026-12-06: "can't we for Showcase views try to load 10-20 posters at the end of the
library list as quickly as possible as well?"). While list 523 is on screen this reads, through guiread (JSON-RPC on
Kodi's main thread), the DBType / DBID / poster of up to SLOTS items left of the focus that wrapped around (their
place in the list is below 1), asks the library for the posters still empty (a worker thread, focusart's calls) and
publishes them as Window(Home).Property(aeon.sc<i>.poster) with aeon.sc<i>.type / aeon.sc<i>.dbid. The skin's
FG_L_ArtPoster falls back to them only while the item's own poster is empty and the names match."""
import threading

import xbmc
import xbmcgui

import focusart

SLOTS = 12


def wrapped(current, total, slots=SLOTS):
    """the offsets k (ListItem(-k)) left of the focus whose place wrapped around to the end of the list"""
    if total <= 1 or current < 1:
        return []
    return [k for k in range(1, min(slots, total - 1) + 1) if current - k < 1]


class WrapArt(object):
    def __init__(self):
        self.key = None
        self.shown = 0
        self.cache = {}
        self.lock = threading.Lock()
        self.want = None
        self.worker = None

    def clear(self):
        home = xbmcgui.Window(10000)
        for i in range(1, self.shown + 1):
            for name in ('poster', 'type', 'dbid'):
                home.clearProperty('aeon.sc%d.%s' % (i, name))
        self.shown = 0

    def publish(self, items):
        home = xbmcgui.Window(10000)
        n = 0
        for kind, dbid in items:
            poster = self.cache.get((kind, dbid), '')
            if not poster:
                continue
            n += 1
            home.setProperty('aeon.sc%d.poster' % n, poster)
            home.setProperty('aeon.sc%d.type' % n, kind)
            home.setProperty('aeon.sc%d.dbid' % n, dbid)
        for i in range(n + 1, self.shown + 1):
            for name in ('poster', 'type', 'dbid'):
                home.clearProperty('aeon.sc%d.%s' % (i, name))
        self.shown = n

    def work(self):
        while True:
            with self.lock:
                job = self.want
                self.want = None
                if job is None:
                    self.worker = None
                    return
            key, items = job
            for item in items:
                if item in self.cache:
                    continue
                call = focusart.request(*item)
                poster = ''
                if call:
                    method, params, result = call
                    poster = focusart.pick(item[0], (focusart.FocusArt.rpc(method, params).get(result) or {}).get('art'))['poster']
                with self.lock:
                    if len(self.cache) > focusart.LIMIT:
                        self.cache.clear()
                    self.cache[item] = poster
            if key == self.key:
                self.publish(items)

    def tick(self):
        if not (xbmc.getCondVisibility('Window.IsActive(videos)') and xbmc.getCondVisibility('Control.IsVisible(523)')):
            if self.shown:
                self.clear()
            self.key = None
            return
        try:
            current = int(xbmc.getInfoLabel('Container(523).CurrentItem') or 0)
            total = int(xbmc.getInfoLabel('Container(523).NumItems') or 0)
        except ValueError:
            return
        key = (xbmc.getInfoLabel('Container.FolderPath'), current, total)
        if key == self.key:
            return
        self.key = key
        items = []
        for k in wrapped(current, total):
            item = (xbmc.getInfoLabel('Container(523).ListItem(-%d).DBType' % k), xbmc.getInfoLabel('Container(523).ListItem(-%d).DBID' % k))
            if focusart.request(*item) is None:
                continue
            if xbmc.getInfoLabel('Container(523).ListItem(-%d).Art(poster)' % k):
                continue                       # Kodi has it already
            items.append(item)
        if not items:
            if self.shown:
                self.clear()
            return
        with self.lock:
            missing = [i for i in items if i not in self.cache]
            if missing:
                self.want = (key, items)
                if self.worker is None:
                    self.worker = threading.Thread(target=self.work)
                    self.worker.daemon = True
                    self.worker.start()
        if not missing:
            self.publish(items)
