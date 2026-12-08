# -*- coding: utf-8 -*-
"""Skin settings > Reset this category (helper 0.3.137, skin 0.57.3; the user, 2026-12-08: "do all 1-4", idea 3).

RunScript(script.aeon.helper,resetcat,<page key>) from the last row of a Skin settings page. Lists the rows on that page
that are off their default (the same rows the skin marks with a dot, resources/lib/settingsreset.py), asks once, then
puts their settings back (Skin.Reset). Rows that do not exist in the current look are left alone, like the theme, skin
style, colours and fonts, which have rows of their own."""
import glob
import os

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

import guiread
from findsetting import SKIN, Text, _read
from resources.lib import settingsreset

S_TITLE, S_NONE, S_ASK = 32870, 32874, 32875


def _skin_texts():
    """every window file of the skin, for which settings are strings and which values equal the default"""
    folder = xbmcvfs.translatePath('special://skin/1080i/')
    out = []
    for path in glob.glob(os.path.join(folder, '*.xml')):
        with open(path, encoding='utf-8') as handle:
            out.append(handle.read())
    return out


def changed_rows(page, text):
    guiread._load_skin()
    rows = [r for r in settingsreset.rows(_read('special://skin/1080i/SkinSettings.xml')) if r['page'] == page]
    texts = _skin_texts()
    strings = settingsreset.kinds(*texts)
    equiv = settingsreset.equivalents(*texts, names=set(n for r in rows for n in r["settings"]))
    out = []
    for row in rows:
        if not all(xbmc.getCondVisibility(guiread.expand(c)) for c in row['visible']):
            continue
        if not xbmc.getCondVisibility(settingsreset.condition(row['settings'], strings, equiv)):
            continue
        out.append(dict(row, name=text(row['label'])))
    return out


def run(page):
    text = Text()
    title = text.skin(S_TITLE)
    rows = changed_rows(page, text)
    dialog = xbmcgui.Dialog()
    if not rows:
        dialog.notification(title, text.skin(S_NONE), xbmcgui.NOTIFICATION_INFO, 3000)
        return
    names = [r['name'] for r in rows]
    if not dialog.yesno(title, text.skin(S_ASK) + '[CR][CR]' + ', '.join(names)):
        return
    settings = []
    for row in rows:
        settings.extend(row['settings'])
    for call in settingsreset.builtins(settings, None):
        xbmc.executebuiltin(call)
    # the rows' value texts that the pickers write: back to all-default
    from resources.lib import chips, places
    if any(n in settingsreset.CHIP_FLAGS for n in settings):
        xbmc.executebuiltin('Skin.SetString(aeon.chips.shown,%s)' % chips.summary(chips.shown(lambda flag: False)))
    for kind in ('chip', 'rate'):
        if any(n.startswith('aeon.%soff.' % kind) for n in settings):
            xbmc.executebuiltin('Skin.SetString(aeon.%s.places,%s)'
                                % (kind, places.summary(kind, range(len(places.places(kind))))))
    if 'aeon.libremote.pwset' in settings:
        xbmcaddon.Addon().setSetting('libremote_pass', '')
    if any(n.startswith('aeon.snd.') for n in settings):     # 0.3.139: Kodi's sound settings follow the strings
        import sounds
        sounds.reset(settings)
    xbmc.log('[script.aeon.helper] resetcat %s: %s' % (page, ', '.join(settingsreset.to_reset(settings))), xbmc.LOGINFO)
    if settingsreset.needs_reload(settings):
        xbmc.sleep(300)
        xbmc.executebuiltin('ReloadSkin()')
