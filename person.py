# -*- coding: utf-8 -*-
"""Person page (helper 0.3.140, skin 0.57.6, Custom_1180_Person.xml).

The user, 2026-12-08: "when clicking on an actor thumb you get A, then when you push down you get C the timeline, push
down again and you get a poster wall of other work not in library."

OK on a cast member of the information page cannot be caught by the skin (Kodi's own list 50 runs no <onclick>; Kodi
searches the library and shows the titles in a select dialog, or "no results"). The skin marks list 50 while it has the
focus (Window(Home).Property(aeon.castpick)); with that mark the select / OK dialog draws nothing and runs
  RunScript(script.aeon.helper,person,cast)
which closes it, reads the cast member from list 50 over JSON-RPC (XBMC.GetInfoLabels, Kodi's main thread: guiread.py)
and opens window 1180. 0.3.141 (skin 0.57.7): library titles get the skin's own cast row (also id 50, filled by
plugin.py ?info=playercast), whose OK runs RunScript(script.aeon.helper,person,pick): the same without Kodi's search,
which took about 20 s on a MySQL library. Sets and add-on items keep Kodi's row and the route above. Then it opens window 1180 with Window(Home) properties aeon.pp.*; the lists come from
plugin://script.aeon.helper/?info=person&part=lib|axis|wall|pics&id=<tmdb id>&t=<token> (plugin.py reads the file this
writes). Other commands:
  RunScript(script.aeon.helper,person,open,<movie|tvshow>,<dbid>)   a library title of the page: its information page
  RunScript(script.aeon.helper,person,player)                       cast row 9504 of the playback information screen
  RunScript(script.aeon.helper,person,bio)                          the whole biography (text viewer)
  RunScript(script.aeon.helper,person,test,<name>[,movie|tv,<tmdb>])  build the data only (tests)
Facts (birthday, place, ...) and credits come from TMDb Helper's own cache, read only (ItemDetails.db), after its
details call; without the cache its stars_in_movies / stars_in_tvshows lists, page by page."""
import datetime
import glob
import json
import os
import sqlite3
import time
import zlib

try:
    from urllib.parse import quote
except ImportError:                      # pragma: no cover
    from urllib import quote

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

import videocache
from resources.lib import online as matching
from resources.lib import persondata as pd

WIN = 1180
TMDBH = 'plugin://plugin.video.themoviedb.helper/'
P = 'aeon.pp.'
FIELDS = ['title', 'year', 'art', 'uniqueid', 'cast', 'votes', 'rating', 'premiered']
KEEP = 12                                # people kept in the data folder
S_AGED, S_FILMS, S_SHOWS, S_INLIB, S_WATCHED, S_PROGRESS, S_AS = 32899, 32900, 32901, 32902, 32903, 32904, 32910
S_LOOKUP, S_NOHELPER, S_NOTFOUND = 32913, 32914, 32915
DEPARTMENTS = {'Acting': 32916, 'Directing': 32917, 'Writing': 32918, 'Production': 32919}
HOME = xbmcgui.Window(10000)


def log(msg):
    xbmc.log('[script.aeon.helper] person: %s' % msg, xbmc.LOGINFO)


def rpc(method, params=None):
    request = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}})
    try:
        reply = json.loads(xbmc.executeJSONRPC(request))
    except Exception:
        return {}
    if 'error' in reply:
        log('%s: %s' % (method, reply['error']))
    return reply.get('result') or {}


def labels(names):
    return rpc('XBMC.GetInfoLabels', {'labels': list(names)})


def bools(names):
    return rpc('XBMC.GetInfoBooleans', {'booleans': list(names)})


EN = {32899: 'aged %s', 32900: '%s films', 32901: '%s TV shows', 32902: '%s in your library', 32903: '%s watched',
      32904: '%s in progress', 32910: 'as %s', 32913: 'Looking up %s...', 32915: 'Nothing found on TMDb for %s.',
      32914: 'TMDb Helper is not installed.', 32916: 'Acting', 32917: 'Directing', 32918: 'Writing',
      32919: 'Production'}


def text(sid):
    """Kodi's string, or the skin's (32000+: strings_0576_person.py) with English when the skin has none."""
    if sid >= 32000:
        try:
            got = xbmcaddon.Addon('skin.aeon.fuse').getLocalizedString(sid)
        except RuntimeError:
            got = ''
    else:
        got = xbmc.getLocalizedString(sid)
    return got or EN.get(sid, '')


def fmt(sid, value):
    got = text(sid)
    return got % value if got.count('%s') == 1 else ('%s %s' % (got, value)).strip()


def folder():
    path = xbmcvfs.translatePath('special://profile/addon_data/script.aeon.helper/person/')
    if not xbmcvfs.exists(path + 'empty/'):
        # the skin's lists read this empty folder while a person loads (skin 0.57.7, $VAR[PP_Src*]): they drop the
        # last person's items without a plugin run
        xbmcvfs.mkdirs(path + 'empty/')
    return path


def data_path(pid):
    return os.path.join(folder(), '%d.json' % pid)


def load(pid):
    try:
        with open(data_path(int(pid)), 'r') as handle:
            return json.load(handle)
    except (IOError, OSError, ValueError, TypeError):
        return None


def files_of(path, fields=FIELDS):
    got = rpc('Files.GetDirectory', {'directory': path, 'media': 'video', 'properties': fields})
    return got.get('files') or []


def setp(name, value):
    HOME.setProperty(P + name, value or '')


# ---------------------------------------------------------------- from the information page
def close_search():
    """Close Kodi's search results / "no results" note that OK on the cast member opened; True once the information
    page is the top dialog again."""
    for _ in range(60):
        b = bools(['Window.IsActive(selectdialog)', 'Window.IsActive(okdialog)', 'Window.IsActive(progressdialog)',
                   'Window.IsDialogTopmost(movieinformation)'])
        if b.get('Window.IsActive(selectdialog)'):
            xbmc.executebuiltin('Dialog.Close(selectdialog,true)')
        elif b.get('Window.IsActive(okdialog)'):
            xbmc.executebuiltin('Dialog.Close(okdialog,true)')
        elif not b.get('Window.IsActive(progressdialog)') and b.get('Window.IsDialogTopmost(movieinformation)'):
            return True
        xbmc.sleep(50)
    return False


def context():
    """The cast member and the title of the information page."""
    got = labels(['Container(50).ListItem.Label', 'Container(50).ListItem.Label2', 'Container(50).ListItem.Art(thumb)',
                  'ListItem.DBType', 'ListItem.DBID', 'ListItem.UniqueID(tmdb)', 'ListItem.TvShowDBID',
                  'ListItem.Art(fanart)', 'ListItem.Art(tvshow.fanart)'])
    kind = got.get('ListItem.DBType') or ''
    tmdb = got.get('ListItem.UniqueID(tmdb)') or ''
    if kind in ('season', 'episode'):
        show = rpc('VideoLibrary.GetTVShowDetails', {'tvshowid': int(got.get('ListItem.TvShowDBID') or 0),
                                                     'properties': ['uniqueid']}).get('tvshowdetails') or {}
        tmdb = str((show.get('uniqueid') or {}).get('tmdb') or '')
    return {'name': got.get('Container(50).ListItem.Label') or '', 'role': got.get('Container(50).ListItem.Label2') or '',
            'thumb': got.get('Container(50).ListItem.Art(thumb)') or '',
            'kind': 'movie' if kind == 'movie' else ('tv' if kind in ('tvshow', 'season', 'episode') else ''),
            'tmdb': tmdb, 'fanart': got.get('ListItem.Art(fanart)') or got.get('ListItem.Art(tvshow.fanart)') or ''}


def cache_dbs():
    base = xbmcvfs.translatePath('special://profile/addon_data/plugin.video.themoviedb.helper/')
    return sorted(glob.glob(os.path.join(base, 'database_*', 'ItemDetails.db')), reverse=True)


def cache_rows(sql, args):
    """Rows of the first TMDb Helper cache that has any (read only); [] when none has."""
    for db in cache_dbs():
        try:
            con = sqlite3.connect('file:%s?mode=ro' % db, uri=True, timeout=3)
            rows = con.execute(sql, args).fetchall()
            con.close()
        except Exception as exc:
            log('TMDb Helper cache: %r' % exc)
            continue
        if rows:
            return rows
    return []


def cached_person(ctx):
    """0.3.142: the person's TMDb id from the cast of the title in TMDb Helper's cache (no add-on call, which took
    about 2 s on the box); 0 when the cache does not have that cast."""
    if not (ctx['kind'] and ctx['tmdb']):
        return 0
    want = pd.norm(ctx['name'])
    for pid, name in cache_rows('select c.tmdb_id, p.name from castmember c join person p on p.tmdb_id = c.tmdb_id '
                                'where c.parent_id = ?', ('%s.%s' % (ctx['kind'], ctx['tmdb']),)):
        if pid and pd.norm(name or '') == want:
            return int(pid)
    return 0


def cache_fresh(pid):
    """True when TMDb Helper's cache holds the person's full details (its details call ran: data level 5) and they
    have not expired: the page then reads the cache without calling the add-on."""
    rows = cache_rows('select datalevel, expiry from baseitem where id = ?', ('person.%d' % pid,))
    return bool(rows) and int(rows[0][0] or 0) >= 5 and int(rows[0][1] or 0) > time.time()


def find_person(ctx):
    pid = cached_person(ctx)
    if pid:
        return pid
    if ctx['kind'] and ctx['tmdb']:
        pid = pd.person_from_list(files_of(TMDBH + '?info=cast&tmdb_type=%s&tmdb_id=%s' % (ctx['kind'], ctx['tmdb']),
                                           ['title']), ctx['name'])
        if pid:
            return pid
    found = files_of(TMDBH + '?info=search&tmdb_type=person&query=%s' % quote(ctx['name'].encode('utf-8')), ['title'])
    return pd.person_from_list(found, ctx['name']) or (pd.tmdb_id_of(found[0].get('file')) if found else 0)


def player_context():
    """0.3.148 (skin 0.58.11): the cast row of the information screen during playback (list 9504 of fullscreeninfo);
    the title is the playing item, not a ListItem."""
    got = labels(['Container(9504).ListItem.Label', 'Container(9504).ListItem.Label2',
                  'Container(9504).ListItem.Art(thumb)', 'Player.Art(fanart)', 'Player.Art(tvshow.fanart)'])
    item = (rpc('Player.GetItem', {'playerid': 1, 'properties': ['tvshowid', 'uniqueid']}) or {}).get('item') or {}
    kind = item.get('type') or ''
    tmdb = str((item.get('uniqueid') or {}).get('tmdb') or '')
    if kind == 'episode':
        tmdb = ''
        if int(item.get('tvshowid') or -1) > 0:
            show = rpc('VideoLibrary.GetTVShowDetails', {'tvshowid': int(item['tvshowid']),
                                                         'properties': ['uniqueid']}).get('tvshowdetails') or {}
            tmdb = str((show.get('uniqueid') or {}).get('tmdb') or '')
    return {'name': got.get('Container(9504).ListItem.Label') or '',
            'role': got.get('Container(9504).ListItem.Label2') or '',
            'thumb': got.get('Container(9504).ListItem.Art(thumb)') or '',
            'kind': 'movie' if kind == 'movie' else ('tv' if kind in ('tvshow', 'season', 'episode') else ''),
            'tmdb': tmdb, 'fanart': got.get('Player.Art(fanart)') or got.get('Player.Art(tvshow.fanart)') or ''}


def from_cast(search=True, player=False):
    """search: Kodi's own cast search ran first (list 50 of Kodi); False for the skin's own cast row of library titles
    (0.3.141, skin 0.57.7: person,pick), whose OK runs no search at all."""
    if search and not close_search():
        log('the information page did not come back on top')
        return
    ctx = player_context() if player else context()
    if not ctx['name']:
        return
    folder()                                   # its empty folder, for the lists while loading
    for name in ('id', 'bio', 'years', 'born', 'place', 'died', 'known', 'knownfor', 'chips', 'pics', 't', 'note',
                 'nlib', 'nwall', 'nfilms', 'nshows', 'tl', 'dates', 'src', 'kind'):
        setp(name, '')
    setp('name', ctx['name'])
    setp('thumb', ctx['thumb'])
    setp('fanart', ctx['fanart'])
    setp('state', 'loading')
    setp('note', fmt(S_LOOKUP, ctx['name']))
    xbmc.executebuiltin('ActivateWindow(%d)' % WIN)
    try:
        build(ctx)
    except Exception as exc:                   # the page stays open with what it has
        log('failed: %r' % exc)
        setp('state', 'ready')


# ---------------------------------------------------------------- the person's data
CREDITS_SQL = """
select c.parent_id, coalesce(m.title, t.title), coalesce(m.year, t.year), coalesce(m.premiered, t.premiered), c.role,
       coalesce(m.votes, t.votes), coalesce(m.rating, t.rating), %(crew)s, %(ordering)s,
       (select a.icon from art a where a.parent_id = c.parent_id and a.type = 'posters'
         order by (a.iso_language = ?) desc, (a.iso_language = 'en') desc, a.rating desc limit 1),
       (select a.icon from art a where a.parent_id = c.parent_id and a.type = 'backdrops'
         order by (ifnull(a.iso_language, '') = '') desc, a.rating desc limit 1)
from %(table)s c left join movie m on m.id = c.parent_id left join tvshow t on t.id = c.parent_id
where c.tmdb_id = ?"""
ROW_KEYS = ('parent', 'title', 'year', 'premiered', 'role', 'votes', 'rating', 'crew', 'ordering', 'poster', 'fanart')


def tmdb_cache(pid):
    """Facts (birthday, place ...) and every cast / crew credit of the person from TMDb Helper's cache (read only),
    which its details call has just filled: ({}, []) when it is not there."""
    lang = (xbmc.getLanguage(xbmc.ISO_639_1) or 'en').lower()
    for db in cache_dbs():
        try:
            con = sqlite3.connect('file:%s?mode=ro' % db, uri=True, timeout=3)
            row = con.execute('select name, known_for_department, biography, birthday, deathday, place_of_birth '
                              'from person where tmdb_id=?', (pid,)).fetchone()
            pics = [r[0] for r in con.execute("select icon from art where parent_id=? and type='profiles' "
                                              "order by rating desc", ('person.%d' % pid,)).fetchall()]
            rows = []
            for table, crew, ordering in (('castmember', '0', 'c.ordering'), ('crewmember', '1', '0')):
                rows += [dict(zip(ROW_KEYS, r)) for r in con.execute(
                    CREDITS_SQL % {'table': table, 'crew': crew, 'ordering': ordering}, (lang, pid)).fetchall()]
            con.close()
        except Exception as exc:
            log('TMDb Helper cache: %r' % exc)
            continue
        if row:
            return ({'name': row[0] or '', 'known': row[1] or '', 'bio': row[2] or '', 'born': row[3] or '',
                     'died': row[4] or '', 'place': row[5] or '', 'pics': pics}, rows)
    return {}, []


def files_all(path, pages=10):
    """A TMDb Helper list with its "Next page" folders followed (20 titles a page)."""
    out = []
    for _ in range(pages):
        got = files_of(path)
        more = [f for f in got if f.get('filetype') == 'directory' and 'page=' in (f.get('file') or '')
                and f.get('type') not in ('movie', 'tvshow')]
        out += [f for f in got if f not in more]
        if not more:
            break
        path = more[0]['file']
    return out


# 0.3.142: what the time line row shows of a library title is read here once, with the batch calls below, and kept in
# the person's file ('li'); plugin.py makes the row from it. Before, the row asked the library title by title
# (about 13 s for 90 titles on a MySQL library) and the actor list brought every title's whole cast (for one role).
LIB = {'movie': ('VideoLibrary.GetMovies', 'movies', 'movieid', 'VideoLibrary.GetMovieDetails', 'moviedetails',
                 ['title', 'year', 'uniqueid', 'art', 'playcount', 'resume', 'file']),
       'tv': ('VideoLibrary.GetTVShows', 'tvshows', 'tvshowid', 'VideoLibrary.GetTVShowDetails', 'tvshowdetails',
              ['title', 'year', 'uniqueid', 'art', 'playcount', 'episode', 'watchedepisodes', 'season'])}


def lib_fields(kind, item):
    """What the time line row needs of a library title (its own title, year, art, path and watch state)."""
    art = item.get('art') or {}
    out = {'title': item.get('title') or item.get('label') or '', 'year': int(item.get('year') or 0),
           'poster': art.get('poster') or '', 'thumb': art.get('thumb') or '', 'fanart': art.get('fanart') or '',
           'playcount': int(item.get('playcount') or 0)}
    if kind == 'movie':
        r = item.get('resume') or {}
        out.update({'file': item.get('file') or '', 'resume': [float(r.get('position') or 0), float(r.get('total') or 0)]})
    else:
        out.update({'episodes': int(item.get('episode') or 0), 'seen': int(item.get('watchedepisodes') or 0),
                    'seasons': int(item.get('season') or 0)})
    return out


def library_by_actor(name):
    """Library films and shows that list the person (by name), with the watch state; no role yet (cast_roles, only
    for the titles the person's credits do not have)."""
    flt = {'field': 'actor', 'operator': 'is', 'value': name}
    out = []
    for kind in ('movie', 'tv'):
        method, key, idkey, _, _, props = LIB[kind]
        for item in rpc(method, {'filter': flt, 'properties': props}).get(key) or ():
            c = {'kind': kind, 'dbid': item.get(idkey), 'title': item.get('title') or '', 'year': int(item.get('year') or 0),
                 'tmdb': str((item.get('uniqueid') or {}).get('tmdb') or ''), 'role': '',
                 'poster': (item.get('art') or {}).get('poster') or '', 'fanart': (item.get('art') or {}).get('fanart') or '',
                 'rating': 0, 'votes': 0, 'order': 9999, 'li': lib_fields(kind, item)}
            c.update(state_of(kind, item))
            out.append(c)
    return out


def cast_roles(extras, name):
    """The role of library titles the person's credits do not have: one call per kind with the titles' cast (six
    titles one by one took 0.9 s on the box, together 0.3 s), title by title for a title the batch did not bring."""
    for kind in ('movie', 'tv'):
        todo = [c for c in extras if c['kind'] == kind]
        if not todo:
            continue
        method, key, idkey, one, onekey, _ = LIB[kind]
        rules = [{'field': 'title', 'operator': 'is', 'value': t} for t in sorted(set(c['title'] for c in todo if c['title']))]
        got = {}
        if rules:
            flt = rules[0] if len(rules) == 1 else {'or': rules}
            got = dict((it.get(idkey), it) for it in rpc(method, {'filter': flt, 'properties': ['cast']}).get(key) or ())
        for c in todo:
            c['role'] = pd.role_of(got.get(c['dbid']) or rpc(one, {idkey: c['dbid'], 'properties': ['cast']}).get(onekey) or {},
                                   name)


def library_details(lib):
    """'li' and the watch state of the library titles the actor list did not bring (crew credits, other names): one
    call per kind, by title, then title by title for the few whose library title differs."""
    for kind in ('movie', 'tv'):
        todo = [c for c in lib if c['kind'] == kind and 'li' not in c]
        if not todo:
            continue
        method, key, idkey, one, onekey, props = LIB[kind]
        rules = [{'field': 'title', 'operator': 'is', 'value': t} for t in sorted(set(c['title'] for c in todo if c['title']))]
        got = {}
        if rules:
            flt = rules[0] if len(rules) == 1 else {'or': rules}
            got = dict((it.get(idkey), it) for it in rpc(method, {'filter': flt, 'properties': props}).get(key) or ())
        for c in todo:
            item = got.get(c['dbid']) or rpc(one, {idkey: c['dbid'], 'properties': props}).get(onekey)
            if not item:              # gone from the library since the helper's list was made: other work then
                c['dbid'] = 0         # (it used to leave a gap in the row, and the leader lines one poster off)
                continue
            c['li'] = lib_fields(kind, item)
            c.update(state_of(kind, item))


def state_of(kind, d):
    """{'played', 'pct'} of a library film (playcount, resume) or show (episode, watchedepisodes)."""
    if kind == 'movie':
        r = d.get('resume') or {}
        return {'played': int(d.get('playcount') or 0) > 0,
                'pct': int(round(100.0 * r['position'] / r['total'])) if r.get('position') and r.get('total') else 0}
    total, seen = int(d.get('episode') or 0), int(d.get('watchedepisodes') or 0)
    return {'played': bool(total) and seen >= total, 'pct': int(round(100.0 * seen / total)) if total and 0 < seen < total else 0}


def match_library(credits, name):
    """dbid (and the watch state) of the credits in the library: by TMDb id or title and year against the helper's
    library list (videocache; when it is not built yet, e.g. just after Kodi starts, only the next step), then the
    library titles that list the person by name."""
    library = videocache.load()
    for kind in ('movie', 'tv'):
        if not library:
            break
        by_tmdb, by_title = matching.index(library.get(kind) or (), 'dbid')
        for c in credits:
            if c['kind'] == kind and not c['dbid']:
                c['dbid'] = matching.find({'uniqueid': {'tmdb': c['tmdb']}, 'title': c['title'], 'year': c['year']},
                                          by_tmdb, by_title) or 0
    found = dict(((c['kind'], c['dbid']), c) for c in credits if c['dbid'])
    unknown = []
    for extra in library_by_actor(name):
        mine = found.get((extra['kind'], extra['dbid']))
        if mine is None:
            same = [c for c in credits if c['kind'] == extra['kind'] and
                    ((extra['tmdb'] and c['tmdb'] == extra['tmdb']) or
                     (pd.norm(c['title']) == pd.norm(extra['title']) and c['year'] == extra['year']))]
            free = [c for c in same if not c['dbid']]
            if free:
                mine = free[0]
                mine['dbid'] = extra['dbid']
            else:
                extra['order'] = len(credits)
                if same and not any(same[0] is u for u in unknown):
                    # a second copy of a title already matched: its role, no call (0.3.142)
                    extra['role'] = same[0]['role']
                    if same[0].get('crew'):
                        extra['crew'] = True
                else:
                    unknown.append(extra)
                credits.append(extra)
                mine = extra
            found[(extra['kind'], extra['dbid'])] = mine
        mine['played'], mine['pct'], mine['li'] = extra['played'], extra['pct'], extra['li']
    cast_roles(unknown, name)
    return credits


def prune(keep):
    base = folder()
    people = sorted(glob.glob(os.path.join(base, '*.json')), key=os.path.getmtime, reverse=True)
    for old in people[KEEP:]:
        pid = os.path.basename(old)[:-5]
        if pid == str(keep):
            continue
        for f in [old] + glob.glob(os.path.join(base, '%s_*.png' % pid)):
            try:
                os.remove(f)
            except OSError:
                pass


def build(ctx):
    name = ctx['name']
    if not xbmc.getCondVisibility('System.AddonIsEnabled(plugin.video.themoviedb.helper)'):
        pid, facts, credits = 0, {}, []
        note = text(S_NOHELPER)
    else:
        pid = find_person(ctx)
        note = '' if pid else fmt(S_NOTFOUND, name)
        facts, credits = {}, []
        if pid:
            t0 = time.time()
            # the add-on's details call fills its cache; with the cache full and fresh it is not needed (0.3.142)
            details = [] if cache_fresh(pid) else files_of(TMDBH + '?info=details&tmdb_type=person&tmdb_id=%d' % pid,
                                                           ['title', 'plot', 'art'])
            facts, rows = tmdb_cache(pid)
            credits = pd.credits_from_rows(rows, crew=facts.get('known') not in ('', 'Acting'))
            if not credits:                       # no cache: the add-on's own lists, page by page
                credits = pd.credits(files_all(TMDBH + '?info=stars_in_movies&tmdb_type=person&tmdb_id=%d' % pid),
                                     files_all(TMDBH + '?info=stars_in_tvshows&tmdb_type=person&tmdb_id=%d' % pid), name)
            if details:
                facts['bio'] = facts.get('bio') or details[0].get('plot') or ''
                facts['thumb'] = (details[0].get('art') or {}).get('thumb') or ''
            log('%s (%d): %d credits in %.1f s' % (name, pid, len(credits), time.time() - t0))
    t1 = time.time()
    credits = match_library(credits, name)
    t2 = time.time()
    library_details([c for c in credits if c['dbid']])
    lib = sorted((c for c in credits if c['dbid']), key=lambda c: (c['year'] or 9999, pd.norm(c['title'])))
    wall = sorted((c for c in credits if not c['dbid']), key=lambda c: (pd.is_self(c), -c['votes'], c['order']))
    t3 = time.time()
    died = (facts.get('died') or '')[:4]
    tl = pd.timeline(credits, until=int(died) + 3 if died.isdigit() else 0)   # later releases: archive, leftovers
    for c in lib:
        c['col'] = tl['col'](c['year'])
    token = str(int(time.time()))
    key = pid or zlib.crc32(pd.norm(name).encode('utf-8')) % 1000000000
    data = {'id': key, 'name': name, 'facts': facts, 'lib': lib, 'wall': wall, 'axis': tl['cols'], 't': token}
    with open(data_path(key), 'w') as handle:
        json.dump(data, handle)
    # leader-line pictures, one per first-visible poster of the time line row: the first before the page shows, the
    # others after it (0.3.142; 87 of them took 5 s), in the order the row scrolls to them
    stem = os.path.join(folder(), '%d_%s_' % (key, token))
    cols = [c['col'] for c in lib]

    def picture(off):
        with open('%s%d.png' % (stem, off), 'wb') as handle:
            handle.write(pd.png_lines(pd.leader_lines(cols, off)))
    offs = pd.offsets(len(lib))
    picture(offs[0])
    prune(key)
    t4 = time.time()
    show(data, note)
    t5 = time.time()
    # the row and the axis first: written alongside, the pictures held the row back ~5 s on the box (one Python for all)
    want = [P + 'sent.lib', P + 'sent.axis'] if len(offs) > 1 else []
    monitor = xbmc.Monitor()
    while want and time.time() - t5 < 5 and not monitor.abortRequested():
        if all(HOME.getProperty(w) == token for w in want):
            break
        xbmc.sleep(50)
    t6 = time.time()
    for off in offs[1:]:
        picture(off)
    log('library match %.1f s, library details %.1f s, first picture %.1f s, page %.1f s, row in %.1f s, '
        '%d more pictures %.1f s' % (t2 - t1, t3 - t2, t4 - t3, t5 - t4, t6 - t5, len(offs) - 1, time.time() - t6))


def show(data, note):
    facts = data['facts']
    today = datetime.date.today()
    months = [text(21 + i) for i in range(12)]
    born, died = facts.get('born') or '', facts.get('died') or ''
    years = [s[:4] for s in (born, died) if s[:4].isdigit()]
    aged = pd.age(born, died, (today.year, today.month, today.day))
    if aged is not None:
        years.append(fmt(S_AGED, aged))
    lib, wall = data['lib'], data['wall']
    films = sum(1 for c in lib + wall if c['kind'] == 'movie')
    shows = sum(1 for c in lib + wall if c['kind'] == 'tv')
    wall_films = sum(1 for c in wall if c['kind'] == 'movie')
    wall_shows = sum(1 for c in wall if c['kind'] == 'tv')
    played = sum(1 for c in lib if c.get('played'))
    going = sum(1 for c in lib if c.get('pct') and not c.get('played'))
    chips = [fmt(S_FILMS, films) if films else '', fmt(S_SHOWS, shows) if shows else '',
             fmt(S_INLIB, len(lib)) if lib else '', fmt(S_WATCHED, played) if played else '',
             fmt(S_PROGRESS, going) if going else '']
    for i in range(5):
        setp('chip%d' % i, '')
    for i, chip in enumerate(c for c in chips if c):
        setp('chip%d' % i, chip)
    known = facts.get('known') or ''
    setp('id', str(data['id']))
    if facts.get('thumb') and not HOME.getProperty(P + 'thumb'):
        setp('thumb', facts['thumb'])
    setp('bio', facts.get('bio') or '')
    setp('years', '  ·  '.join(years))
    setp('born', pd.long_date(born, months))
    setp('died', pd.long_date(died, months))
    setp('dates', '  –  '.join(d for d in (pd.long_date(born, months), pd.long_date(died, months)) if d))
    setp('place', pd.short_place(facts.get('place')))
    setp('placefull', facts.get('place') or '')
    setp('known', text(DEPARTMENTS[known]) if known in DEPARTMENTS else known)
    setp('knownfor', '  ·  '.join(pd.known_for(lib + wall)).upper())
    setp('pics', str(len(facts.get('pics') or ())))
    setp('nlib', str(len(lib)))
    setp('nwall', str(len(wall)))
    setp('nfilms', str(sum(1 for c in wall if c['kind'] == 'movie')))
    setp('nshows', str(sum(1 for c in wall if c['kind'] == 'tv')))
    setp('tl', os.path.join(folder(), '%d_%s_' % (data['id'], data['t'])) if lib else '')
    setp('note', note)
    setp('t', data['t'])
    # the lists' path (skin 0.57.7): one property, so each list is asked once, now that the file is written
    setp('src', 'id=%s&t=%s' % (data['id'], data['t']))
    setp('state', 'ready')
    if bools(['Window.IsActive(%d)' % WIN]).get('Window.IsActive(%d)' % WIN):
        # the tabs were all disabled while loading: the first one that has something
        first = [cid for cid, on in ((9101, lib), (9102, wall_films), (9103, wall_shows), (9104, facts.get('bio')), (9105, facts.get('pics')))
                 if on] or [9100]
        xbmc.executebuiltin('SetFocus(%d)' % first[0])


# ---------------------------------------------------------------- from the page
def open_item(kind, dbid):
    """A library title of the page: its own information page in place of the one under the person page."""
    try:
        dbid = int(dbid)
    except (TypeError, ValueError):
        return
    if kind == 'movie':
        d = rpc('VideoLibrary.GetMovieDetails', {'movieid': dbid, 'properties': ['title', 'file']}).get('moviedetails') or {}
        path = d.get('file') or ''
    else:
        d = rpc('VideoLibrary.GetTVShowDetails', {'tvshowid': dbid, 'properties': ['title']}).get('tvshowdetails') or {}
        path = 'videodb://tvshows/titles/%d/' % dbid
    if not d:
        return
    item = xbmcgui.ListItem(label=d.get('title') or '', path=path, offscreen=True)
    tag = item.getVideoInfoTag()
    tag.setMediaType('movie' if kind == 'movie' else 'tvshow')
    tag.setDbId(dbid)
    tag.setTitle(d.get('title') or '')
    xbmc.executebuiltin('Dialog.Close(%d,true)' % WIN)
    xbmc.executebuiltin('Dialog.Close(movieinformation,true)')
    for _ in range(40):
        if not xbmc.getCondVisibility('Window.IsVisible(movieinformation) | Window.IsVisible(%d)' % WIN):
            break
        xbmc.sleep(50)
    xbmcgui.Dialog().info(item)


def show_bio():
    name, bio = HOME.getProperty(P + 'name'), HOME.getProperty(P + 'bio')
    if bio:
        xbmcgui.Dialog().textviewer(name, bio)


def run(argv):
    cmd = argv[0] if argv else ''
    if cmd == 'cast':
        from_cast()
    elif cmd == 'pick':
        from_cast(search=False)
    elif cmd == 'player':                      # the cast row of the information screen during playback
        from_cast(search=False, player=True)
    elif cmd == 'open' and len(argv) > 2:
        open_item(argv[1], argv[2])
    elif cmd == 'bio':
        show_bio()
    elif cmd == 'test' and len(argv) > 1:      # person,test,<name>[,movie|tv,<tmdb id>]: build without the page
        build({'name': argv[1], 'role': '', 'thumb': '', 'fanart': '', 'kind': argv[2] if len(argv) > 2 else '',
               'tmdb': argv[3] if len(argv) > 3 else ''})
