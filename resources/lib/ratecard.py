# -*- coding: utf-8 -*-
"""The rating card after a film or a season (helper 0.3.149, skin 0.59.0), the part without Kodi imports: was it watched
to the end, and was that the end of the season."""

SHARE = 0.9          # stopped in the closing credits counts as watched to the end (Kodi's own mark is 90 % too)
RECENT_DAYS = 14


def finished(seconds, length, ended):
    """True when playback ran out, or was stopped in the last tenth"""
    if ended:
        return True
    return length > 0 and seconds / float(length) >= SHARE


def coming(entries, showtitle, season, episode):
    """True when the Planner's list has a later episode of this season"""
    for entry in entries or ():
        if (entry.get('showtitle') or '').lower() != (showtitle or '').lower():
            continue
        try:
            if int(entry.get('season') or 0) == int(season) and int(entry.get('episode') or 0) > int(episode):
                return True
        except (TypeError, ValueError):
            continue
    return False


def season_over(episodes, episodeid):
    """True when this was the season's last episode in the library and every other one is watched. episodes: the season's
    [{'episodeid', 'episode', 'playcount', 'file'}]. A file with two episodes counts for both."""
    mine = [e for e in episodes if e.get('episodeid') == episodeid]
    if not mine or len(episodes) < 2:
        return False                     # one episode: a pilot or a new season's first, not a season
    path = mine[0].get('file')
    seen = [e for e in episodes if e.get('episodeid') == episodeid or (path and e.get('file') == path)]
    last = max(e.get('episode') or 0 for e in episodes)
    if max(e.get('episode') or 0 for e in seen) != last:
        return False
    return all((e.get('playcount') or 0) > 0 for e in episodes if e not in seen)


def fresh(aired, today, days=RECENT_DAYS):
    """True when the episode aired in the last days (ISO dates): without a Planner list nobody knows if more follow"""
    import datetime
    try:
        return (datetime.date.fromisoformat(today) - datetime.date.fromisoformat((aired or '')[:10])).days <= days
    except ValueError:
        return False


def picture(art):
    """a wide picture without a title drawn on it first; a season carries its show's art as tvshow.*"""
    for name in ('fanart', 'season.fanart', 'tvshow.fanart', 'landscape', 'tvshow.landscape', 'thumb'):
        if (art or {}).get(name):
            return art[name]
    return ''


def cover(art):
    """a song's picture on the card: the artist's wide one, else the album's cover"""
    for name in ('fanart', 'artist.fanart', 'albumartist.fanart', 'thumb', 'album.thumb', 'artist.thumb'):
        if (art or {}).get(name):
            return art[name]
    return ''


def star_at(rating):
    """the card's star (button 101-110) a title opens on: its own rating, else the seventh"""
    try:
        n = int(rating or 0)
    except (TypeError, ValueError):
        n = 0
    return 100 + (n if 1 <= n <= 10 else 7)
