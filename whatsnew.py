# -*- coding: utf-8 -*-
"""The What's new card (helper 0.3.138, skin 0.57.4; idea 4 of 2026-12-08, the user: "do all 1-4 in order").

RunScript(script.aeon.helper,whatsnew,check): the skin's timer aeonwhatsnew, once a Kodi session on Home after the
start-up splash. When the skin's version is not the one in Skin.String(aeon.news.seen), the version is stored and
(unless Skin settings > What's new after an update is off) the skin's own yes/no dialog shows the notes of every
version since then (addon.xml <news>), with Full changelog (CHANGELOG.md in the text viewer) and Close.
RunScript(script.aeon.helper,whatsnew,show): the same card for this version, from the Skin settings row.
A fresh install never sees it: the setup wizard stores the version when it finishes."""
import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

from findsetting import SKIN, Text, _read
from resources.lib import whatsnew

S_HEADING, S_FULL, S_MORE = 32877, 32878, 32882
CLOSE = 15067
SEEN = 'aeon.news.seen'
READY = ('Window.IsActive(home) + !System.HasActiveModalDialog + !Player.HasMedia + !System.ScreenSaverActive'
         ' + Skin.HasSetting(aeon.wizard.done)')


def _log(msg):
    xbmc.log('[script.aeon.helper] whatsnew: %s' % msg, xbmc.LOGINFO)


def _skin():
    addon = xbmcaddon.Addon(SKIN)
    path = addon.getAddonInfo('path')
    if not path.endswith(('/', '\\')):
        path += '/'
    return addon, path


def full_changelog(text, path, since='', name='Aeon Fuse'):
    md = _read(path + 'CHANGELOG.md') if xbmcvfs.exists(path + 'CHANGELOG.md') else ''
    if not md:
        _log('no CHANGELOG.md in %s' % path)
        return
    xbmcgui.Dialog().textviewer('%s  ·  %s' % (name, text.skin(S_FULL)), whatsnew.changelog_text(md, since))


def show(text, addon, path, since):
    version = addon.getAddonInfo('version')
    name = addon.getAddonInfo('name') or 'Aeon Fuse'
    notes, more = whatsnew.card(whatsnew.parse_news(_read(path + 'addon.xml')), since)
    heading = text.skin(S_HEADING)
    heading = heading % ('%s %s' % (name, version)) if '%s' in heading else '%s  ·  %s %s' % (heading, name, version)
    body = whatsnew.message(notes, text.skin(S_MORE) if more else '')
    if xbmcgui.Dialog().yesno(heading, body, nolabel=xbmc.getLocalizedString(CLOSE), yeslabel=text.skin(S_FULL),
                              defaultbutton=xbmcgui.DLG_YESNO_NO_BTN):
        full_changelog(text, path, since, name)


def run(mode='check'):
    addon, path = _skin()
    version = addon.getAddonInfo('version')
    text = Text()
    if mode == 'show':
        show(text, addon, path, '')
        return
    if mode == 'full':
        full_changelog(text, path, '', addon.getAddonInfo('name') or 'Aeon Fuse')
        return
    home = xbmcgui.Window(10000)
    seen = xbmc.getInfoLabel('Skin.String(%s)' % SEEN)
    if seen == version:
        return
    if not xbmc.getCondVisibility(READY):
        home.clearProperty('aeon.news.ran')          # the timer tries again when Home is free
        _log('not now (%s -> %s)' % (seen or '-', version))
        return
    xbmc.executebuiltin('Skin.SetString(%s,%s)' % (SEEN, version))
    if whatsnew.vkey(seen) > whatsnew.vkey(version):
        _log('older version %s after %s: no card' % (version, seen))
        return
    if xbmc.getCondVisibility('Skin.HasSetting(aeon.news.off)'):
        _log('%s -> %s, card off' % (seen or '-', version))
        return
    _log('%s -> %s' % (seen or '-', version))
    show(text, addon, path, seen)


def mark_seen():
    """the setup wizard's Finish: a fresh install starts on this version's card already seen"""
    try:
        version = xbmcaddon.Addon(SKIN).getAddonInfo('version')
    except RuntimeError:
        return
    xbmc.executebuiltin('Skin.SetString(%s,%s)' % (SEEN, version))
