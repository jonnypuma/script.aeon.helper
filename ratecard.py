# -*- coding: utf-8 -*-
"""The rating card (helper 0.3.149, skin 0.59.0; the user picked it from the ideas of 2026-12-21: "do 1 and 6").

When a library film ends, or the last episode of a season whose other episodes are watched, the skin's window 1181 asks
for the user's own rating (Kodi's user rating, 1 to 10; My rating on the information page shows it). Not asked: titles
already rated, anything stopped before the closing credits, specials, kiosk mode, "Sleep after this", or when something
else plays on (a playlist, Skippy's next episode). The card waits until no key was pressed for two seconds, so an OK
meant for the window underneath never lands on it, and gives up after 20 seconds.
Off: Skin settings > Player > Rating card at the end (aeon.ratecard.off).

RunScript(script.aeon.helper,rate,N): the card's star N, saved to the title in Window(Home) aeon.rate.type / .dbid.
RunScript(script.aeon.helper,rate,song) (0.3.150, skin 0.59.1): the card for the song playing, from the music controls;
a song that has a rating opens on it.
Test only: Window(Home) aeon.rate.test = "movie:123" stands in for the library item of whatever plays next."""
import datetime
import json
import time

import xbmc
import xbmcgui

from resources.lib import ratecard

WINDOW = 1181
WAIT_S = 20
SKIN = 'skin.aeon.fuse'
READY = ('!Player.HasVideo + !Window.IsVisible(fullscreenvideo) + !System.HasActiveModalDialog + '
         '!Window.IsVisible(busydialog) + !Window.IsVisible(busydialognocancel) + !System.ScreenSaverActive + '
         'String.IsEmpty(Window(Home).Property(aeon.sleepafter)) + String.IsEmpty(Window(Home).Property(aeon.splash)) + '
         'System.IdleTime(2)')

SAVE = {'movie': ('VideoLibrary.SetMovieDetails', 'movieid'), 'season': ('VideoLibrary.SetSeasonDetails', 'seasonid'),
        'song': ('AudioLibrary.SetSongDetails', 'songid')}


def _rpc(method, params):
    reply = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
    if 'error' in reply:
        _log('%s: %s' % (method, reply['error'].get('message')))
    return reply.get('result') or {}


def _log(text):
    xbmc.log('[script.aeon.helper] rating card: %s' % text, xbmc.LOGINFO)


def wanted():
    return (xbmc.getSkinDir() == SKIN and not xbmc.getCondVisibility('Skin.HasSetting(aeon.ratecard.off)')
            and not xbmc.getCondVisibility('Skin.HasSetting(aeon.kiosk)'))


def film(dbid):
    got = _rpc('VideoLibrary.GetMovieDetails', {'movieid': dbid, 'properties': ['title', 'year', 'userrating', 'art']}).get('moviedetails')
    if not got or got.get('userrating'):
        return None
    return {'type': 'movie', 'dbid': dbid, 'title': got.get('title') or got.get('label') or '',
            'sub': str(got.get('year') or ''), 'thumb': ratecard.picture(got.get('art'))}


def season(episodeid):
    """the season this episode ended, or None"""
    this = _rpc('VideoLibrary.GetEpisodeDetails', {'episodeid': episodeid, 'properties': [
        'season', 'episode', 'tvshowid', 'showtitle', 'seasonid', 'firstaired']}).get('episodedetails')
    if not this or (this.get('season') or 0) < 1 or (this.get('tvshowid') or 0) < 1 or (this.get('seasonid') or 0) < 1:
        return None
    rest = _rpc('VideoLibrary.GetEpisodes', {'tvshowid': this['tvshowid'], 'season': this['season'],
                                             'properties': ['episode', 'playcount', 'file']}).get('episodes') or []
    if not ratecard.season_over(rest, episodeid):
        return None
    import nextaired
    entries = nextaired.kept('episodes')
    last = max(e.get('episode') or 0 for e in rest)
    if ratecard.coming(entries, this.get('showtitle'), this['season'], last):
        return None
    if not entries and ratecard.fresh(this.get('firstaired'), datetime.date.today().isoformat()):
        return None                      # no Planner list: a series that still runs cannot be told from a finished one
    got = _rpc('VideoLibrary.GetSeasonDetails', {'seasonid': this['seasonid'], 'properties': [
        'title', 'showtitle', 'season', 'userrating', 'art']}).get('seasondetails')
    if not got or got.get('userrating'):
        return None
    name = got.get('title') or got.get('label') or '%s %d' % (xbmc.getLocalizedString(20373), this['season'])
    return {'type': 'season', 'dbid': this['seasonid'], 'title': got.get('showtitle') or this.get('showtitle') or '',
            'sub': name, 'thumb': ratecard.picture(got.get('art'))}


def song():
    """the card for the library song that plays now"""
    dbid = xbmc.getInfoLabel('MusicPlayer.DBID')
    if not dbid.isdigit() or int(dbid) < 1:
        return _log('the song playing is not in the library')
    got = _rpc('AudioLibrary.GetSongDetails', {'songid': int(dbid), 'properties': [
        'title', 'displayartist', 'album', 'userrating', 'art']}).get('songdetails')
    if not got:
        return
    xbmcgui.Window(10000).setProperty('aeon.rate.at', str(ratecard.star_at(got.get('userrating'))))
    show({'type': 'song', 'dbid': int(dbid), 'title': got.get('title') or got.get('label') or '',
          'sub': '  ·  '.join(x for x in (got.get('displayartist'), got.get('album')) if x), 'thumb': ratecard.cover(got.get('art'))})


def show(card):
    home = xbmcgui.Window(10000)
    for key in ('type', 'dbid', 'title', 'sub', 'thumb'):
        home.setProperty('aeon.rate.' + key, str(card[key]))
    home.clearProperty('aeon.rate.saved')
    xbmc.executebuiltin('ActivateWindow(%d)' % WINDOW)
    _log('asks about %s %s' % (card['type'], card['dbid']))


def ask(what):
    """RunScript(script.aeon.helper,rate,ask,movie:ID / episode:ID): the card now, by the same rules (testing)"""
    kind, _, dbid = what.partition(':')
    if not dbid.isdigit():
        return
    card = film(int(dbid)) if kind == 'movie' else season(int(dbid))
    if card:
        show(card)
    else:
        _log('nothing to ask about %s' % what)


def save(value):
    """RunScript(script.aeon.helper,rate,N)"""
    home = xbmcgui.Window(10000)
    kind, dbid = home.getProperty('aeon.rate.type'), home.getProperty('aeon.rate.dbid')
    try:
        value, dbid = int(value), int(dbid)
    except ValueError:
        return
    if not 1 <= value <= 10 or kind not in SAVE:
        return
    method, key = SAVE[kind]
    if _rpc(method, {key: dbid, 'userrating': value}) == 'OK':
        _log('%s %d rated %d' % (kind, dbid, value))
        if kind == 'song':               # Kodi keeps the old rating of a playing song until it plays again
            home.setProperty('aeon.song.mine', str(value))
            home.setProperty('aeon.song.mineid', str(dbid))
    else:
        home.clearProperty('aeon.rate.saved')           # the card must not say Saved when it was not


class RateCard(xbmc.Player):
    """In the service: follows what plays, and opens the card when it is over"""

    def __init__(self):
        super(RateCard, self).__init__()
        self.item = None                 # ('movie' / 'episode', library id) of what plays
        self.at = self.length = 0
        self.next_look = 0
        self.over = None
        self.since = 0

    def onAVStarted(self):
        self.item = self.over = None
        self.at = self.length = 0
        try:
            if not self.isPlayingVideo():
                return
            tag = self.getVideoInfoTag()
            kind, dbid = tag.getMediaType(), tag.getDbId()
        except RuntimeError:
            return
        test = xbmcgui.Window(10000).getProperty('aeon.rate.test')
        if ':' in test:
            kind, dbid = test.split(':', 1)
            dbid = int(dbid) if dbid.isdigit() else 0
        if kind in ('movie', 'episode') and dbid > 0:
            self.item = (kind, dbid)

    def onPlayBackEnded(self):
        self.stopped(True)

    def onPlayBackStopped(self):
        self.stopped(False)

    def stopped(self, ended):
        item, self.item = self.item, None
        if item and ratecard.finished(self.at, self.length, ended) and wanted():
            self.over, self.since = item, time.time()

    def tick(self):
        now = time.time()
        if self.item and now >= self.next_look:
            self.next_look = now + 1
            try:
                self.at, self.length = self.getTime(), self.getTotalTime()
            except RuntimeError:
                pass                     # between two items
        if not self.over:
            return
        if now - self.since > WAIT_S:
            self.over = None
            return
        if now - self.since < 1.5 or not xbmc.getCondVisibility(READY):
            return
        (kind, dbid), self.over = self.over, None
        card = film(dbid) if kind == 'movie' else season(dbid)
        if card and xbmc.getCondVisibility(READY):
            show(card)
