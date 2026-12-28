# -*- coding: utf-8 -*-
"""Recent searches for the skin (Home > Search shows them; 0.31.0).

The service watches the Search window (1150): once the keyboard has closed on a query, the query is added to
addon_data/script.aeon.helper/searches.json and published as Window(Home).Property(aeon.search.1..10) with
aeon.search.count. RunScript(script.aeon.helper,search,N) opens the Search window and types recent search N into
its keyboard (JSON-RPC Input.SendText, done), so the results load as if typed; search,clear forgets them all."""
import json
import os

import xbmc
import xbmcgui
import xbmcvfs

from resources.lib import searches

FILE = 'special://profile/addon_data/script.aeon.helper/searches.json'
WATCH = 'Window.IsActive(1150) + !Window.IsActive(virtualkeyboard)'


def path():
    p = xbmcvfs.translatePath(FILE)
    folder = os.path.dirname(p)
    if not os.path.isdir(folder):
        os.makedirs(folder)
    return p


def load():
    try:
        with open(path(), 'r', encoding='utf-8') as handle:
            data = json.load(handle)
        return [q for q in data if isinstance(q, str)][:searches.LIMIT]
    except (OSError, ValueError):
        return []


def save(history):
    p = path()
    with open(p + '.tmp', 'w', encoding='utf-8') as handle:
        json.dump(history, handle, ensure_ascii=False)
    os.replace(p + '.tmp', p)


def own_keys():
    """The Search window types into Window(Home).Property(aeon.q): Fused Glass since 0.3.73, every look since skin 0.59.1."""
    if xbmc.getCondVisibility('Skin.HasSetting(aeon.fglass)'):
        return True
    return searches.at_least(xbmc.getInfoLabel('System.AddonVersion(skin.aeon.fuse)'), (0, 59, 1))


def publish(history):
    home = xbmcgui.Window(10000)
    for i in range(searches.LIMIT):
        home.setProperty('aeon.search.%d' % (i + 1), history[i] if i < len(history) else '')
    home.setProperty('aeon.search.count', str(len(history)))


def tick(state):
    """Called from the service loop: publish once at start, then record queries done in the Search window. With the page's
    own keys (own_keys): the window types into Window(Home).Property(aeon.q); the last query is recorded when the window closes."""
    if 'search' not in state:
        state['search'] = ''
        publish(load())
    if own_keys():
        if xbmc.getCondVisibility('Window.IsActive(1150)'):
            state['fused'] = searches.clean(xbmcgui.Window(10000).getProperty('aeon.q'))
        elif state.get('fused'):
            query, state['fused'] = state['fused'], ''
            history = searches.add(load(), query)
            save(history)
            publish(history)
        return
    if not xbmc.getCondVisibility(WATCH):
        state['search'] = ''
        return
    query = searches.clean(xbmc.getInfoLabel('Control.GetLabel(9001).index(1)'))
    if not query or query == state['search']:
        return
    state['search'] = query
    history = searches.add(load(), query)
    save(history)
    publish(history)


def typed(arg):
    """kbsearch,N: the keyboard is already open (Search page, Aeon menu styles): type recent search N and press Done."""
    history = load()
    try:
        query = history[int(arg) - 1]
    except (ValueError, IndexError):
        return
    if not xbmc.getCondVisibility('Window.IsActive(virtualkeyboard)'):
        return
    xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Input.SendText',
                                    'params': {'text': query, 'done': True}}))


def run(arg):
    """search,N (1-based): open the Search window with recent search N; search,clear: forget them all."""
    if arg == 'clear':
        save([])
        publish([])
        return
    history = load()
    try:
        query = history[int(arg) - 1]
    except (ValueError, IndexError):
        return
    if own_keys():
        # the window reads its query from aeon.q; aeon.q.keep stops it clearing the query on open
        home = xbmcgui.Window(10000)
        home.setProperty('aeon.q', query)
        home.setProperty('aeon.q.keep', '1')
        xbmc.executebuiltin('ActivateWindow(1150)')
        return
    xbmc.executebuiltin('ActivateWindow(1150)')
    # the window opens the keyboard by itself when its field is empty; type the query there and press Done
    for _ in range(40):
        xbmc.sleep(100)
        if xbmc.getCondVisibility('Window.IsActive(virtualkeyboard)'):
            break
    else:
        return
    xbmc.sleep(200)
    xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Input.SendText',
                                    'params': {'text': query, 'done': True}}))
    # on top again, though the service will also see it
    history = searches.add(history, query)
    save(history)
    publish(history)
