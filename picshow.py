# -*- coding: utf-8 -*-
"""Pictures > Showcase (skin 0.57.0, the approved Aeon 2 ideas board): what Kodi's own picture list cannot say.

While the Pictures window shows the Showcase (540) or one of its folder views (541 Photo wall, 542 Film strip,
543 Mosaic), the service keeps in Window(Home):
- aeon.psc.letters: the first letters of the folder's items ('#' for anything else), for the A-Z band;
- aeon.psc.path / aeon.psc.line / aeon.psc.n: the focused folder card's path, "3 folders · 9 photos · 3 – 4 Oct 2026"
  and its number of photos and videos (the skin shows the line only while aeon.psc.path is the focused card);
- aeon.psc.range: "start,end" in percent, the focused item's place in the folder, for the scroll bar (a ranges control);
- aeon.psc.p<k> / aeon.psc.a<k> (k 0-7): a folder card's path and its newest photo. Kodi 22 draws a picture folder as a
  2 x 2 collage (image://picturefolder@...); the boards show one photo. The card at place j of the list uses slot j % 8
  and shows the photo only while the slot holds its own path, so a scroll never shows a wrong picture (the collage
  stands in until the photo is known). aeon.psc.art / aeon.psc.artpath: the focused card's photo (the Fused backdrop).
Folders are read with JSON-RPC Files.GetDirectory on a short-lived thread (a network share can be slow), once each."""
import json
import threading

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib import picfolders as pf

VIEWS = (540, 541, 542, 543)
ACTIVE = 'Window.IsActive(pictures) + [%s]' % ' | '.join('Control.IsVisible(%d)' % v for v in VIEWS)


def rpc(method, params):
    request = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})
    try:
        return json.loads(xbmc.executeJSONRPC(request)).get('result') or {}
    except Exception:
        return {}


def listdir(path):
    return rpc('Files.GetDirectory', {'directory': path, 'media': 'pictures',
                                      'properties': ['lastmodified', 'mimetype']}).get('files') or []


def letter(label):
    c = (label or '').strip()[:1].upper()
    return c if 'A' <= c <= 'Z' else '#'


def words():
    """the skin's own words: photos / photo, videos / video, folders / folder"""
    skin = xbmcaddon.Addon('skin.aeon.fuse')
    get = skin.getLocalizedString
    return {'photos': get(32631), 'photo': get(32632), 'videos': get(32633), 'video': get(32634),
            'folders': get(32857), 'folder': get(32858)}


def count(n, many, one):
    return '%d %s' % (n, one if n == 1 else many)


def summary(entries, months, w):
    """(line, number of photos and videos) for a folder's entries"""
    folders = photos = videos = 0
    dates = []
    for e in entries:
        k = pf.kind(e)
        if k == 'folder':
            folders += 1
        elif k in ('photo', 'video'):
            if k == 'photo':
                photos += 1
            else:
                videos += 1
            if e.get('lastmodified'):
                dates.append(e['lastmodified'])
    parts = []
    if folders:
        parts.append(count(folders, w['folders'], w['folder']))
    if photos:
        parts.append(count(photos, w['photos'], w['photo']))
    if videos:
        parts.append(count(videos, w['videos'], w['video']))
    if dates:
        parts.append(pf.date_range(min(dates), max(dates), months))
    return '  ·  '.join(p for p in parts if p), photos + videos


class PicShow(object):
    def __init__(self):
        self.folder = None
        self.card = None
        self.range = None
        self.lines = {}            # folder path -> (line, n)
        self.busy = set()
        self.months = None
        self.first = {}            # folder path -> its newest photo ('' when none)
        self.slots = {}            # slot -> (path, picture) published
        self.words = None

    def tick(self):
        if not xbmc.getCondVisibility(ACTIVE):
            if self.folder is not None:
                self.folder = self.card = self.range = None
            return
        home = xbmcgui.Window(10000)
        if self.months is None:
            self.months = [xbmc.getLocalizedString(51 + i) for i in range(12)]
            self.words = words()
        folder = xbmc.getInfoLabel('Container.FolderPath')
        if folder != self.folder:
            self.folder = folder
            home.setProperty('aeon.psc.letters', '')
            threading.Thread(target=self.letters, args=(folder,), name='aeon-psc-letters').start()
        view = next((v for v in VIEWS if xbmc.getCondVisibility('Control.IsVisible(%d)' % v)), 540)
        # the scroll bar: the focused item's share of the folder
        try:
            cur = int(xbmc.getInfoLabel('Container(%d).CurrentItem' % view) or 0)
            num = int(xbmc.getInfoLabel('Container(%d).NumItems' % view) or 0)
        except ValueError:
            cur = num = 0
        rng = '%.3f,%.3f' % ((cur - 1) * 100.0 / num, cur * 100.0 / num) if num and cur else ''
        if rng != self.range:
            self.range = rng
            home.setProperty('aeon.psc.range', rng)
        if view != 540:
            return
        self.cards(home, cur)
        card = xbmc.getInfoLabel('Container(540).ListItem.FolderPath') \
            if xbmc.getCondVisibility('Container(540).ListItem.IsFolder') else ''
        if card == self.card:
            return
        self.card = card
        if not card or xbmc.getCondVisibility('Container(540).ListItem.IsParentFolder'):
            return
        if card in self.lines:
            self.publish(card)
        elif card not in self.busy:
            self.busy.add(card)
            threading.Thread(target=self.read, args=(card,), name='aeon-psc-card').start()

    def cards(self, home, cur):
        """the folder cards around the focused one: their newest photo in the slots (place j: slot j % 8)"""
        if not cur:
            return
        art = ''
        for k in range(-3, 4):
            path = xbmc.getInfoLabel('Container(540).ListItemNoWrap(%d).FileNameAndPath' % k)
            if not path or not path.endswith(('/', '\\')):
                continue
            pic = self.first.get(path)
            if pic is None:
                if path not in self.busy:
                    self.busy.add(path)
                    threading.Thread(target=self.newest, args=(path,), name='aeon-psc-art').start()
                continue
            if k == 0:
                art = pic
            slot = (cur - 1 + k) % 8
            if pic and self.slots.get(slot) != (path, pic):
                self.slots[slot] = (path, pic)
                home.setProperty('aeon.psc.a%d' % slot, pic)
                home.setProperty('aeon.psc.p%d' % slot, path)
        focus = xbmc.getInfoLabel('Container(540).ListItem.FileNameAndPath')
        if (focus, art) != (home.getProperty('aeon.psc.artpath'), home.getProperty('aeon.psc.art')) and art:
            home.setProperty('aeon.psc.art', art)
            home.setProperty('aeon.psc.artpath', focus)

    def newest(self, path):
        try:
            pics = [(e.get('lastmodified') or '', e.get('file') or '') for e in listdir(path) if pf.kind(e) == 'photo']
            self.first[path] = max(pics)[1] if pics else ''
        finally:
            self.busy.discard(path)

    def letters(self, folder):
        found = sorted({letter(e.get('label')) for e in listdir(folder)})
        if folder == self.folder:
            xbmcgui.Window(10000).setProperty('aeon.psc.letters', ''.join(found))

    def read(self, card):
        try:
            self.lines[card] = summary(listdir(card), self.months, self.words)
        finally:
            self.busy.discard(card)
        if card == self.card:
            self.publish(card)

    def publish(self, card):
        line, n = self.lines[card]
        home = xbmcgui.Window(10000)
        home.setProperty('aeon.psc.line', line)
        home.setProperty('aeon.psc.n', str(n) if n else '')
        home.setProperty('aeon.psc.path', card)
