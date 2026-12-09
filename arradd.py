# -*- coding: utf-8 -*-
"""Add a film to Radarr or a show to Sonarr (helper 0.3.143, skin 0.57.8).

  RunScript(script.aeon.helper,arradd,add,<movie|tv>,<tmdb id>[,<title>])   OK on a title of a person page's wall
                                                                  (not in the library): "Add movie?" / "Add TV show?",
                                                                  then add; the title only names it when the app does
                                                                  not know it (Sonarr knows TheTVDB's shows only)
  RunScript(script.aeon.helper,arradd,search,<movie|tv>)          the Add movie / Add TV show context items of the
                                                                  libraries: type a name, pick a result, then add
  RunScript(script.aeon.helper,arradd,pick,<radarr|sonarr>,<profile|root>)   the settings' Quality profile / Root
                                                                  folder buttons: choose from the app's own lists

The address and API key are the Planner sources settings (arrfeed.py); the key goes only to that address, in the
X-Api-Key header. A title the app holds already is not sent again: it says what the app has of it. Decisions and the
bodies sent are in resources/lib/arrlink.py."""
import json

try:
    from urllib.error import HTTPError
    from urllib.parse import urlencode
    from urllib.request import Request, urlopen
except ImportError:                      # pragma: no cover
    from urllib import urlencode
    from urllib2 import HTTPError, Request, urlopen

import xbmc
import xbmcaddon
import xbmcgui

from resources.lib import arrlink
from resources.lib.lang import L

STATE = {'have': 32063, 'wanted': 32064, 'off': 32065}


def addon():
    return xbmcaddon.Addon('script.aeon.helper')


def setting(name):
    return (addon().getSetting(name) or '').strip()


def where(app):
    import arrfeed
    url, key = setting('%s_url' % app), setting('%s_key' % app)
    return (arrfeed.base_url(url), key) if url and key else (None, None)


def ask(app, method, api, params=None, body=None):
    """One call to the app: the JSON answer. Raises on a network error; an HTTP error is raised with the app's text."""
    url, key = where(app)
    full = '%s%s%s' % (url, api, ('?' + urlencode(params)) if params else '')
    data = json.dumps(body).encode('utf-8') if body is not None else None
    headers = {'X-Api-Key': key, 'Accept': 'application/json', 'User-Agent': 'Kodi'}
    if data is not None:
        headers['Content-Type'] = 'application/json'
    request = Request(full, data=data, headers=headers)
    request.get_method = lambda: method
    with urlopen(request, timeout=30) as answer:
        raw = answer.read()
    return json.loads(raw.decode('utf-8')) if raw else None


class Busy(object):
    def __enter__(self):
        xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
        return self

    def __exit__(self, *exc):
        xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
        return False


def ready(app, quiet=False):
    """Address and key set? If not, say where to set them: a note on the person page (quiet), else a dialog and the
    settings."""
    if where(app)[0]:
        return True
    if quiet:
        xbmcgui.Dialog().notification('%s  ·  %s' % (arrlink.NAMES[app], L(32030)), L(32045), xbmcgui.NOTIFICATION_INFO, 4000)
        return False
    xbmcgui.Dialog().ok(arrlink.NAMES[app], L(32045))
    xbmc.executebuiltin('Addon.OpenSettings(script.aeon.helper)')
    return False


def unreachable(app, error):
    xbmc.log('[script.aeon.helper] %s: %s' % (arrlink.NAMES[app], error), xbmc.LOGWARNING)
    xbmcgui.Dialog().notification(arrlink.NAMES[app], '%s %s' % (arrlink.NAMES[app], L(32044)), xbmcgui.NOTIFICATION_ERROR, 5000)


def full(app, entry):
    """The app's own record of a title it holds: a search answer has no file state (Radarr: no hasFile; Sonarr:
    statistics all 0), so 'Downloaded' / 'Wanted' come from /movie/<id> or /series/<id>."""
    try:
        got = ask(app, 'GET', '/api/v3/%s/%d' % ('movie' if app == 'radarr' else 'series', int(entry.get('id'))))
        return got if isinstance(got, dict) and got.get('title') else entry
    except Exception:  # noqa: BLE001 - keep the search answer
        return entry


def say_held(app, entry):
    if app == 'sonarr' or 'hasFile' not in entry:
        entry = full(app, entry)
    xbmcgui.Dialog().notification(L(32055) % arrlink.NAMES[app],
                                  '%s  ·  %s' % (arrlink.title_year(entry), L(STATE[arrlink.state(app, entry)])),
                                  arrlink.poster(entry) or xbmcgui.NOTIFICATION_INFO, 5000)


# ---------------------------------------------------------------- quality profile and root folder
def choose(app, what, current=''):
    """Pick from the app's own list; stores the choice and returns it ((id, name) or path), None when cancelled."""
    try:
        with Busy():
            answer = ask(app, 'GET', '/api/v3/qualityprofile' if what == 'profile' else '/api/v3/rootfolder')
    except Exception as error:  # noqa: BLE001 - down / wrong key
        unreachable(app, error)
        return None
    if what == 'profile':
        rows = arrlink.profiles(answer)
        labels = [name for _id, name in rows]
        names = [str(i) for i, _n in rows]
    else:
        rows = arrlink.folders(answer)
        labels = [('%s   ·   %s' % (path, L(32062) % free)) if free else path for path, free in rows]
        names = [path for path, _f in rows]
    if not rows:
        return None
    if len(rows) == 1:
        got = 0
    else:
        heading = '%s  ·  %s' % (arrlink.NAMES[app], L(32058 if what == 'profile' else 32059))
        got = xbmcgui.Dialog().select(heading, labels, preselect=names.index(current) if current in names else -1)
        if got < 0:
            return None
    settings = addon()
    if what == 'profile':
        settings.setSetting('%s_profile_id' % app, str(rows[got][0]))
        settings.setSetting('%s_profile' % app, rows[got][1])
        return rows[got]
    settings.setSetting('%s_root' % app, rows[got][0])
    return rows[got][0]


def pick(app, what):
    """The settings' buttons (the settings close first): choose, then open the settings again."""
    if app in arrlink.NAMES and what in ('profile', 'root') and ready(app):
        choose(app, what, setting('%s_profile_id' % app) if what == 'profile' else setting('%s_root' % app))
    xbmc.executebuiltin('Addon.OpenSettings(script.aeon.helper)')


def kept_where(app):
    """(profile id, profile name, root) to add with; asks for what is not chosen yet. None when cancelled."""
    pid, pname, root = setting('%s_profile_id' % app), setting('%s_profile' % app), setting('%s_root' % app)
    if not (pid and pid.isdigit()):
        got = choose(app, 'profile')
        if not got:
            return None
        pid, pname = str(got[0]), got[1]
    if not root:
        root = choose(app, 'root')
        if not root:
            return None
    return int(pid), pname, root


# ---------------------------------------------------------------- add
def confirm_and_add(app, kind, entry):
    """'Add movie?' with where it goes, then the add; a note says how it went."""
    kept = kept_where(app)
    if not kept:
        return False
    pid, pname, root = kept
    search = addon().getSettingBool('arr_search')
    lines = ['[B]%s[/B]' % arrlink.title_year(entry), '%s  ·  %s  ·  %s' % (arrlink.NAMES[app], pname, root)]
    if search:
        lines.append(L(32069))
    heading = L(32053 if kind == 'movie' else 32054)
    if not xbmcgui.Dialog().yesno(heading, '[CR]'.join(lines), nolabel=xbmc.getLocalizedString(222),
                                  yeslabel=xbmc.getLocalizedString(15019)):
        return False
    if app == 'radarr':
        body, api = arrlink.movie_body(entry, pid, root, search), '/api/v3/movie'
    else:
        body, api = arrlink.series_body(entry, pid, root, search), '/api/v3/series'
    try:
        with Busy():
            ask(app, 'POST', api, body=body)
    except HTTPError as error:
        try:
            reason = arrlink.error_text(error.read())
        except Exception:  # noqa: BLE001
            reason = ''
        xbmc.log('[script.aeon.helper] %s refused %s: %s %s' % (arrlink.NAMES[app], arrlink.title_year(entry), error, reason),
                 xbmc.LOGWARNING)
        xbmcgui.Dialog().ok(L(32061) % arrlink.NAMES[app], reason or str(error))
        return False
    except Exception as error:  # noqa: BLE001 - down
        unreachable(app, error)
        return False
    xbmc.log('[script.aeon.helper] added to %s: %s (search %s)' % (arrlink.NAMES[app], arrlink.title_year(entry), search),
             xbmc.LOGINFO)
    xbmcgui.Dialog().notification(L(32056 if search else 32057) % arrlink.NAMES[app], arrlink.title_year(entry),
                                  arrlink.poster(entry) or xbmcgui.NOTIFICATION_INFO, 5000)
    return True


def lookup(app, tmdb):
    """(entry, held): the title from the app's lookup, and whether the app holds it already."""
    if app == 'radarr':
        held = ask(app, 'GET', '/api/v3/movie', {'tmdbId': tmdb}) or []
        if held:
            return held[0], True
        entry = ask(app, 'GET', '/api/v3/movie/lookup/tmdb', {'tmdbId': tmdb})
        return (entry if isinstance(entry, dict) and entry.get('title') else None), False
    entry = arrlink.series_match(ask(app, 'GET', '/api/v3/series/lookup', {'term': 'tmdb:%s' % tmdb}) or [], tmdb)
    return entry, arrlink.in_app(entry)


def add(kind, tmdb, title=''):
    app = arrlink.app_for(kind)
    if not app or not str(tmdb).strip().isdigit() or not ready(app, quiet=True):
        return
    try:
        with Busy():
            entry, held = lookup(app, str(tmdb).strip())
    except Exception as error:  # noqa: BLE001
        unreachable(app, error)
        return
    if not entry:
        xbmc.log('[script.aeon.helper] %s does not know %s (tmdb %s)' % (arrlink.NAMES[app], title or '?', tmdb), xbmc.LOGINFO)
        xbmcgui.Dialog().notification(title.strip() or arrlink.NAMES[app],
                                      '%s  ·  %s' % (arrlink.NAMES[app], xbmc.getLocalizedString(284)), xbmcgui.NOTIFICATION_INFO, 5000)
        return
    if held:
        say_held(app, entry)
        return
    confirm_and_add(app, kind, entry)


def search(kind):
    """Type a name, pick one of the app's results (poster, year, held or not), then the same add."""
    app = arrlink.app_for(kind)
    if not app or not ready(app):
        return
    heading = L(32053 if kind == 'movie' else 32054)
    term = xbmcgui.Dialog().input(heading)
    if not term.strip():
        return
    try:
        with Busy():
            found = ask(app, 'GET', '/api/v3/movie/lookup' if app == 'radarr' else '/api/v3/series/lookup',
                        {'term': term.strip()}) or []
    except Exception as error:  # noqa: BLE001
        unreachable(app, error)
        return
    found = [f for f in found if isinstance(f, dict) and f.get('title')][:40]
    if not found:
        xbmcgui.Dialog().notification(heading, xbmc.getLocalizedString(284), xbmcgui.NOTIFICATION_INFO, 4000)
        return
    items = []
    with Busy():                                       # the few the app holds: their own record (file state)
        found = [full(app, f) if arrlink.in_app(f) and n < 8 else f for n, f in enumerate(found)]
    for f in found:
        item = xbmcgui.ListItem(arrlink.title_year(f), offscreen=True)
        if arrlink.in_app(f):
            item.setLabel2('%s  ·  %s' % (L(32055) % arrlink.NAMES[app], L(STATE[arrlink.state(app, f)])))
        else:
            item.setLabel2(arrlink.short(f.get('overview'), 120))
        art = arrlink.poster(f)
        if art:
            item.setArt({'thumb': art, 'poster': art, 'icon': art})
        items.append(item)
    got = xbmcgui.Dialog().select('%s  ·  %s' % (heading, term.strip()), items, useDetails=True)
    if got < 0:
        return
    entry = found[got]
    if arrlink.in_app(entry):
        say_held(app, entry)
        return
    if app == 'radarr':                                # a word search does not tell whether Radarr has it: ask
        try:
            held = ask(app, 'GET', '/api/v3/movie', {'tmdbId': entry.get('tmdbId')}) or []
        except Exception:  # noqa: BLE001
            held = []
        if held:
            say_held(app, held[0])
            return
    confirm_and_add(app, kind, entry)


def run(argv):
    cmd = argv[0] if argv else ''
    if cmd == 'add' and len(argv) >= 3:
        add(argv[1], argv[2], ','.join(argv[3:]))
    elif cmd == 'search' and len(argv) >= 2:
        search(argv[1])
    elif cmd == 'pick' and len(argv) >= 3:
        pick(argv[1], argv[2])
