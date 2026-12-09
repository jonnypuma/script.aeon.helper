# -*- coding: utf-8 -*-
"""Adding films to Radarr and shows to Sonarr (helper 0.3.143, skin 0.57.8): the decisions, no Kodi imports.

arradd.py asks the apps (Radarr v3 API, Sonarr v3 / v4 API) and shows the dialogs; this module turns their answers
into what is shown and what is sent. Checked against Radarr 7.0 and Sonarr 4.0 (2026-12-09):
  Radarr  GET /api/v3/movie?tmdbId=<id>          the film if it is in Radarr already (a list)
          GET /api/v3/movie/lookup/tmdb?tmdbId=   the film from TMDb (no 'id', even when it is in Radarr)
          GET /api/v3/movie/lookup?term=          search; a result that is in Radarr has its 'id'
          POST /api/v3/movie                      add
  Sonarr  GET /api/v3/series/lookup?term=tmdb:<id> | term=<words>   a result that is in Sonarr has its 'id'
          POST /api/v3/series                     add
Both: GET /api/v3/qualityprofile, /api/v3/rootfolder (with freeSpace)."""

NAMES = {'radarr': 'Radarr', 'sonarr': 'Sonarr'}
APP = {'movie': 'radarr', 'tv': 'sonarr'}


def app_for(kind):
    """'radarr' for a film, 'sonarr' for a show (kind as the person page and the context items name it)."""
    return APP.get((kind or '').strip().lower(), '')


def title_year(entry):
    """'Title (year)'; Sonarr's own titles may end in the year already ("Gulliver's Travels (1996)"): not twice."""
    title = ((entry or {}).get('title') or '').strip()
    year = (entry or {}).get('year') or 0
    if not year or title.endswith('(%d)' % year):
        return title
    return '%s (%d)' % (title, year)


def free_text(size):
    """Free space in a short form: 129.9 TB, 812 GB."""
    try:
        size = float(size or 0)
    except (TypeError, ValueError):
        return ''
    if size <= 0:
        return ''
    for unit, step in (('TB', 1e12), ('GB', 1e9), ('MB', 1e6)):
        if size >= step:
            value = size / step
            return ('%.1f %s' % (value, unit)) if value < 100 or unit == 'TB' else ('%d %s' % (int(round(value)), unit))
    return '%d B' % int(size)


def folders(roots):
    """[(path, free text)] of the root folders the app can reach, in its order."""
    out = []
    for root in roots or ():
        if not isinstance(root, dict) or not root.get('path'):
            continue
        if root.get('accessible') is False:
            continue
        out.append((root['path'], free_text(root.get('freeSpace'))))
    return out


def profiles(answer):
    """[(id, name)] of the quality profiles."""
    return [(p['id'], p.get('name') or str(p['id'])) for p in answer or () if isinstance(p, dict) and 'id' in p]


def poster(entry):
    """The poster's web address (TMDb / TheTVDB), never the app's own /MediaCover address (it needs the key)."""
    entry = entry or {}
    if entry.get('remotePoster'):
        return entry['remotePoster']
    for image in entry.get('images') or ():
        if image.get('coverType') == 'poster' and image.get('remoteUrl'):
            return image['remoteUrl']
    return ''


def state(app, entry):
    """What the app has of a title it already holds: 'have' (file there / every episode), 'wanted' (monitored, missing)
    or 'off' (not monitored)."""
    entry = entry or {}
    if app == 'radarr':
        if entry.get('hasFile'):
            return 'have'
    else:
        stats = entry.get('statistics') or {}
        try:
            if float(stats.get('percentOfEpisodes') or 0) >= 100 and int(stats.get('episodeCount') or 0) > 0:
                return 'have'
        except (TypeError, ValueError):
            pass
    return 'wanted' if entry.get('monitored') else 'off'


def in_app(entry):
    """True when a lookup result is a title the app holds already (it carries the app's own id)."""
    try:
        return int((entry or {}).get('id') or 0) > 0
    except (TypeError, ValueError):
        return False


def series_match(results, tmdb):
    """The show with this TMDb id among Sonarr's lookup results (term=tmdb:<id> gives one; a word search many)."""
    try:
        tmdb = int(tmdb)
    except (TypeError, ValueError):
        tmdb = 0
    results = [r for r in results or () if isinstance(r, dict)]
    for r in results:
        if tmdb and int(r.get('tmdbId') or 0) == tmdb:
            return r
    return results[0] if results and not tmdb else None


def _clean(entry):
    body = dict(entry or {})
    if not in_app(body):
        body.pop('id', None)
    return body


def movie_body(entry, profile_id, root, search):
    """POST /api/v3/movie: the lookup result plus where and how it is kept."""
    body = _clean(entry)
    body.update({'qualityProfileId': int(profile_id), 'rootFolderPath': root, 'monitored': True,
                 'minimumAvailability': body.get('minimumAvailability') or 'released',
                 'addOptions': {'searchForMovie': bool(search), 'monitor': 'movieOnly'}})
    body.pop('path', None)
    body.pop('folderName', None)
    return body


def series_body(entry, profile_id, root, search, language_id=1):
    """POST /api/v3/series: the lookup result plus where and how it is kept (every season monitored)."""
    body = _clean(entry)
    body.update({'qualityProfileId': int(profile_id), 'rootFolderPath': root, 'monitored': True, 'seasonFolder': True,
                 'languageProfileId': int(body.get('languageProfileId') or language_id or 1),
                 'addOptions': {'monitor': 'all', 'searchForMissingEpisodes': bool(search),
                                'searchForCutoffUnmetEpisodes': False}})
    body['seriesType'] = body.get('seriesType') or 'standard'
    body.pop('path', None)
    body.pop('folder', None)
    return body


def error_text(raw):
    """The app's reason when it refuses an add: its JSON error list ([{'errorMessage': ...}]) or {'message': ...}."""
    import json
    try:
        data = json.loads(raw) if isinstance(raw, (str, bytes)) else raw
    except ValueError:
        return (raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else str(raw or '')).strip()[:300]
    if isinstance(data, list):
        texts = [d.get('errorMessage') or d.get('message') or '' for d in data if isinstance(d, dict)]
        return '  '.join(t for t in texts if t)[:300]
    if isinstance(data, dict):
        return (data.get('message') or data.get('errorMessage') or data.get('description') or '')[:300]
    return ''


def short(text, size=160):
    text = ' '.join((text or '').split())
    return text if len(text) <= size else text[:size - 1].rstrip() + '…'
