# -*- coding: utf-8 -*-
"""Trimmed clearlogos for the skin's Low list and the Fused player card (addon_data/script.aeon.helper/logos).

The skin shows Window(Home).Property(aeon.logo) while aeon.logo.src is the logo of the item on screen, and
aeon.osd.logo while aeon.osd.logo.src is the logo of what is playing (0.3.72, the Now playing pill); until the trimmed
copy exists it shows the original."""
import os
import threading

import xbmc
import xbmcgui
import xbmcvfs

import playerfacts
from resources.lib import logotrim

FOLDER = 'special://profile/addon_data/script.aeon.helper/logos/'
VIEWS = 'Control.IsVisible(527)'            # views that line the logo up
_busy = set()
_failed = set()


def folder():
    path = xbmcvfs.translatePath(FOLDER)
    if not os.path.isdir(path):
        os.makedirs(path)
    return path


def current():
    return xbmc.getInfoLabel('ListItem.Art(tvshow.clearlogo)') or xbmc.getInfoLabel('ListItem.Art(clearlogo)')


def playing():
    return xbmc.getInfoLabel('Player.Art(tvshow.clearlogo)') or xbmc.getInfoLabel('Player.Art(clearlogo)')


def publish(source, target, prop='aeon.logo'):
    home = xbmcgui.Window(10000)
    home.setProperty(prop, target)
    home.setProperty(prop + '.src', source)


def make(source, target):
    try:
        handle = xbmcvfs.File(source)
        try:
            data = bytes(handle.readBytes())
        finally:
            handle.close()
        trimmed = logotrim.trim(data) if data else b''
        if not trimmed:
            _failed.add(source)
            return
        with open(target + '.tmp', 'wb') as out:
            out.write(trimmed)
        os.replace(target + '.tmp', target)
        if current() == source:
            publish(source, target)
        if playing() == source:
            publish(source, target, 'aeon.osd.logo')
    except Exception as error:               # a logo that cannot be read is simply shown as it is
        _failed.add(source)
        xbmc.log('[script.aeon.helper] logo: %s' % error, xbmc.LOGINFO)
    finally:
        _busy.discard(source)


def tick(state):
    """Called from the service loop: follow the logo of the focused item while a view that needs it is open, and the
    logo of the video playing (the Fused player card's Now playing pill)."""
    tick_player(state)
    tick_cast(state)
    tick_subs(state)
    if not xbmc.getCondVisibility(VIEWS):
        return
    source = current()
    if source == state.get('logo'):
        return
    state['logo'] = source
    if not source or source in _failed:
        return
    target = os.path.join(folder(), logotrim.cache_name(source))
    if os.path.isfile(target):
        publish(source, target)
    elif source not in _busy:
        _busy.add(source)
        threading.Thread(target=make, args=(source, target)).start()


def tick_player(state):
    source = playing() if xbmc.getCondVisibility('Player.HasVideo') else ''
    if source == state.get('osdlogo'):
        return
    state['osdlogo'] = source
    if not source or source in _failed:
        return
    target = os.path.join(folder(), logotrim.cache_name(source))
    if os.path.isfile(target):
        publish(source, target, 'aeon.osd.logo')
    elif source not in _busy:
        _busy.add(source)
        threading.Thread(target=make, args=(source, target)).start()


def first_names(text, count=4):
    """The first names of Kodi's cast (one per line) as one line: 'A, B, C, D'."""
    names = []
    for name in (n.strip() for n in text.split('\n')):
        if name and name not in names:
            names.append(name)
    return ', '.join(names[:count])


def tick_subs(state):
    """aeon.osd.subs = the name of the subtitle language showing ("English"); Kodi's own label only has the code ("eng")."""
    code = xbmc.getInfoLabel('VideoPlayer.SubtitlesLanguage') if xbmc.getCondVisibility('Player.HasVideo') else ''
    if code != state.get('subcode', ''):
        state['subcode'] = code
        xbmcgui.Window(10000).setProperty('aeon.osd.subs', playerfacts.language_name(code))


def tick_cast(state):
    """aeon.osd.cast = the first four names of the cast playing, on one line, with aeon.osd.cast.src = its file (Fusion's
    player controls, skin 0.59.1). Kodi fills the cast a moment after the start, so it is asked again for a while."""
    path = xbmc.getInfoLabel('Player.FilenameAndPath') if xbmc.getCondVisibility('Player.HasVideo') else ''
    if path != state.get('castfile'):
        state['castfile'], state['casttries'] = path, 20 if path else 0
    if not state.get('casttries'):
        return
    state['casttries'] -= 1
    names = first_names(xbmc.getInfoLabel('VideoPlayer.Cast'))
    if names:
        state['casttries'] = 0
        publish(path, names, 'aeon.osd.cast')
