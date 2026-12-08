# -*- coding: utf-8 -*-
"""Person page (helper 0.3.140, skin 0.57.6): the facts, credits, time line and leader-line pictures of one person.
No Kodi imports; tests/test_persondata.py.

The user, 2026-12-08: "when clicking on an actor thumb you get A, then when you push down you get C the timeline, push
down again and you get a poster wall of other work not in library" (mockups in skin.glass/mockups/person-page).

Credits come from TMDb Helper's own cache (ItemDetails.db, read only: one details call of the add-on fills it with
every cast and crew credit of the person, ~1 s; credits_from_rows) or, without it, from its stars_in_movies /
stars_in_tvshows lists over JSON-RPC (20 a page, ~1.2 s each; credits). A credit is in the library when the TMDb id
matches (or title and year for library items without one, resources.lib.online)."""
import re
import struct
import unicodedata
import zlib

COLS = 84                      # time line columns (20 px each, x 130 - 1810 in the skin)
SLOTS = 11                     # library posters on screen in the time line row
DOTS = 6                       # most dots stacked under one column
MIN_SPAN = 30                  # years the time line shows at least (a short career sits in the middle)


def norm(text):
    text = unicodedata.normalize('NFKD', text or '')
    text = ''.join(ch for ch in text if not unicodedata.combining(ch)).lower()
    return re.sub(r'[^a-z0-9]+', ' ', text).strip()


def tmdb_id_of(path):
    m = re.search(r'[?&]tmdb_id=(\d+)', path or '')
    return int(m.group(1)) if m else 0


def person_from_list(files, name):
    """TMDb id of the person called name in a TMDb Helper people list (cast of a title, or a search): an exact name
    first, then the first entry of a search. 0 when nobody matches."""
    want = norm(name)
    for entry in files or ():
        if norm(entry.get('label') or entry.get('title')) == want:
            pid = tmdb_id_of(entry.get('file'))
            if pid:
                return pid
    return 0


def year_of(entry):
    year = int(entry.get('year') or 0)
    if not year:
        text = entry.get('premiered') or entry.get('firstaired') or ''
        year = int(text[:4]) if text[:4].isdigit() else 0
    return year


def role_of(entry, name):
    cast = entry.get('cast') or ()
    want = norm(name)
    for member in cast:
        if norm(member.get('name')) == want and member.get('role'):
            return member['role']
    return (cast[0].get('role') or '') if len(cast) == 1 else ''


def credits(movies, shows, name):
    """[{kind, tmdb, title, year, role, poster, fanart, rating, votes, order}] from TMDb Helper's two lists, one per
    title (a title listed twice keeps its first role), in TMDb's order (most popular first)."""
    out, seen = [], set()
    for kind, files in (('movie', movies), ('tv', shows)):
        for entry in files or ():
            if entry.get('type') not in ('movie', 'tvshow'):
                continue                    # "next page" and other folders of the add-on
            tmdb = str((entry.get('uniqueid') or {}).get('tmdb') or tmdb_id_of(entry.get('file')) or '')
            key = (kind, tmdb or norm(entry.get('label')))
            if key in seen:
                continue
            seen.add(key)
            art = entry.get('art') or {}
            try:
                votes = int(entry.get('votes') or 0)
            except (TypeError, ValueError):
                votes = 0
            out.append({'kind': kind, 'tmdb': tmdb, 'title': entry.get('title') or entry.get('label') or '',
                        'year': year_of(entry), 'role': role_of(entry, name), 'poster': art.get('poster') or art.get('thumb') or '',
                        'fanart': art.get('fanart') or '', 'rating': round(float(entry.get('rating') or 0), 1),
                        'votes': votes, 'order': len(out), 'dbid': 0})
    return out


IMG = 'https://image.tmdb.org/t/p/'


def credits_from_rows(rows, crew=False):
    """Credits from TMDb Helper's cache rows {'parent', 'title', 'year', 'premiered', 'role', 'ordering', 'votes',
    'rating', 'poster', 'fanart', 'crew'} (castmember / crewmember joined with movie / tvshow), in the same shape as
    credits(): cast first (a title listed twice keeps its first role), then crew titles when crew is True (a director,
    writer ...: their jobs as the role, 'crew': True). Most votes first."""
    out, seen = [], {}
    for row in sorted(rows or (), key=lambda r: (bool(r.get('crew')), -int(r.get('votes') or 0))):
        parent = row.get('parent') or ''
        kind = 'movie' if parent.startswith('movie.') else ('tv' if parent.startswith('tv.') else '')
        if not kind or not row.get('title') or (row.get('crew') and not crew):
            continue
        key = (kind, parent.split('.', 1)[1])
        if key in seen:
            if row.get('crew') and seen[key].get('crew') and row.get('role') and row['role'] not in seen[key]['role']:
                seen[key]['role'] += ', ' + row['role']
            continue
        year = int(row.get('year') or 0)
        if not year and (row.get('premiered') or '')[:4].isdigit():
            year = int(row['premiered'][:4])
        try:
            rating = round(float(row.get('rating') or 0), 1)
        except (TypeError, ValueError):
            rating = 0.0
        poster, fanart = row.get('poster') or '', row.get('fanart') or ''
        c = {'kind': kind, 'tmdb': key[1], 'title': row['title'], 'year': year, 'role': row.get('role') or '',
             'poster': (IMG + 'w342' + poster) if poster.startswith('/') else poster,
             'fanart': (IMG + 'w1280' + fanart) if fanart.startswith('/') else fanart,
             'rating': rating, 'votes': int(row.get('votes') or 0), 'order': len(out), 'dbid': 0,
             'billing': int(row.get('ordering') or 0)}
        if row.get('crew'):
            c['crew'] = True                # role is the job (Director, Writer ...), not a character
        seen[key] = c
        out.append(c)
    return out


SELF = re.compile(r'^(self|himself|herself|themselves|narrator|host|guest|presenter)\b', re.I)


def is_self(c):
    """A talk show, documentary or award show appearance as oneself, or archive footage (last on the wall, never
    "known for", no say in the time line's span)."""
    role = (c.get('role') or '').strip(' ()-')
    return bool(SELF.match(role)) or 'archive' in role.lower()


def known_for(items, n=3):
    """The gold line under the name: TMDb votes weighed by billing (a lead counts whole, the fifth name a fifth), no
    appearances as oneself."""
    def score(c):
        return int(c.get('votes') or 0) / (1.0 + max(0, int(c.get('billing') or 0)))
    ranked = sorted((c for c in items if c.get('title') and not is_self(c)), key=lambda c: (-score(c), c.get('order', 0)))
    names, seen = [], set()
    for c in ranked:
        if norm(c['title']) not in seen:
            seen.add(norm(c['title']))
            names.append(c['title'])
        if len(names) == n:
            break
    return names


# ---------------------------------------------------------------- dates
def split_date(text):
    m = re.match(r'(\d{4})-(\d{2})-(\d{2})', text or '')
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def long_date(text, months):
    """'1932-08-02' -> '2 August 1932' (months: the twelve month names of the user's language)."""
    d = split_date(text)
    if not d or not 1 <= d[1] <= 12:
        return ''
    return '%d %s %d' % (d[2], months[d[1] - 1], d[0])


def age(born, died, today):
    """Whole years from born to died (or today: (y, m, d)); None without a birthday."""
    b = split_date(born)
    if not b:
        return None
    end = split_date(died) or today
    years = end[0] - b[0] - ((end[1], end[2]) < (b[1], b[2]))
    return years if years >= 0 else None


def short_place(place):
    """'Leeds, West Riding of Yorkshire, England, UK' -> 'Leeds, England' (first and last part) for the narrow facts."""
    parts = [p.strip() for p in (place or '').split(',') if p.strip()]
    if len(parts) <= 2:
        return ', '.join(parts)
    last = parts[-1]
    if last.upper() in ('UK', 'USA', 'US') and len(parts) > 2:
        last = parts[-2]
    return '%s, %s' % (parts[0], last)


# ---------------------------------------------------------------- time line
def timeline(items, cols=COLS, until=0):
    """Columns of the time line: the career spread over the columns, so a column is a part of a year or several
    years. The span runs from the first to the last year of the work (two years either side, at least MIN_SPAN
    years); appearances as oneself, archive footage and, with until (a year: death + 3), later releases have no say
    in it and leave no dot outside it, library titles always count. {'first': first year, 'step': years per column,
    'cols': [{'col', 'year' (first year in it), 'n' (other work, at most DOTS), 'lib' (library titles), 'decade'
    ('1960s' on the column where the decade starts, else '')}], 'col': col(year)}."""
    dated = [c for c in items if c.get('year')]
    years = sorted(c['year'] for c in dated if c.get('dbid') or (not is_self(c) and (not until or c['year'] <= until)))
    if not years:
        years = sorted(c['year'] for c in dated)
    if not years:
        return {'first': 0, 'step': 1, 'cols': [], 'col': lambda y: -1}
    lo, hi = years[0] - 2, years[-1] + 2
    if hi - lo + 1 < MIN_SPAN:
        extra = MIN_SPAN - (hi - lo + 1)
        lo -= extra // 2
        hi += extra - extra // 2
    scale = cols / float(hi - lo + 1)            # columns per year

    def col(year):
        if not year:
            return -1
        return max(0, min(cols - 1, int((year - lo) * scale)))

    table = [{'col': i, 'year': lo + int(i / scale), 'n': 0, 'lib': 0, 'decade': ''} for i in range(cols)]
    for c in dated:
        if not c.get('dbid') and not lo <= c['year'] <= hi:
            continue
        k = col(c['year'])
        if c.get('dbid'):
            table[k]['lib'] += 1
        else:
            table[k]['n'] = min(DOTS, table[k]['n'] + 1)
    for y in range(lo, hi + 1):
        if y % 10 == 0:
            table[col(y)]['decade'] = '%ds' % y
    return {'first': lo, 'step': 1 / scale, 'cols': table, 'col': col}


# leader lines: geometry of the skin's time line (Custom_1180_Person.xml): posters 128 px wide every 150 px from x 146,
# the year under each, the lines from y 706 down to the axis at 812; the picture covers y 700 - 812 (112 px)
PIC_W, PIC_TOP, PIC_H = 1920, 700, 112
POSTER_X0, POSTER_STEP, POSTER_W = 146, 150, 128
AXIS_X0, COL_W = 130, 20


def poster_cx(slot):
    return POSTER_X0 + slot * POSTER_STEP + POSTER_W // 2


def col_cx(col):
    return AXIS_X0 + col * COL_W + COL_W // 2


def leader_lines(cols, offset, slots=SLOTS):
    """Polylines (picture coordinates) from the posters on screen (library titles offset .. offset+slots-1, their
    time line columns in cols) down to their columns. Fewer titles than slots sit in the middle of the row (the skin
    slides the list (slots - count) * 75 px)."""
    lines = []
    shift = max(0, slots - len(cols)) * POSTER_STEP // 2
    for slot in range(slots):
        i = offset + slot
        if i >= len(cols) or cols[i] < 0:
            continue
        px, tx = poster_cx(slot) + shift, col_cx(cols[i])
        lines.append([(px, 706 - PIC_TOP), (px, 724 - PIC_TOP), (tx, 786 - PIC_TOP), (tx, 806 - PIC_TOP)])
    return lines


def _plot(alpha, w, h, x, y, a):
    if 0 <= x < w and 0 <= y < h:
        i = y * w + x
        v = int(a * 255)
        if v > alpha[i]:
            alpha[i] = v


def _segment(alpha, w, h, x0, y0, x1, y1, a):
    """Anti-aliased segment (Xiaolin Wu), 2 px wide: two Wu lines a pixel apart. (0.3.142: _plot inlined, the same
    pixels, about twice as quick.)"""
    steep = abs(y1 - y0) > abs(x1 - x0)
    if steep:
        x0, y0, x1, y1 = y0, x0, y1, x1
    if x0 > x1:
        x0, x1, y0, y1 = x1, x0, y1, y0
    dx, dy = x1 - x0, y1 - y0
    grad = dy / float(dx) if dx else 0.0
    y = float(y0)
    full = int(a * 1.0 * 255)
    for x in range(int(round(x0)), int(round(x1)) + 1):
        yi = int(y)
        f = y - yi
        for yy, v in ((yi, int(a * (1.0 - f) * 255)), (yi + 1, full), (yi + 2, int(a * f * 255))):
            px, py = (yy, x) if steep else (x, yy)
            if 0 <= px < w and 0 <= py < h:
                i = py * w + px
                if v > alpha[i]:
                    alpha[i] = v
        y += grad


def png_lines(lines, w=PIC_W, h=PIC_H, a=1.0):
    """A white picture (alpha only; PNG grey + alpha) with the polylines drawn on it: PNG bytes. The skin tints it
    (colordiffuse). 0.3.142: grey + alpha instead of RGBA (half the bytes), blank rows made once, quick zlib."""
    alpha = bytearray(w * h)
    for line in lines:
        for (x0, y0), (x1, y1) in zip(line, line[1:]):
            _segment(alpha, w, h, x0, y0, x1, y1, a)
    blank = b'\x00' + b'\xff\x00' * w
    out = []
    for y in range(h):
        row = alpha[y * w:(y + 1) * w]
        if not any(row):
            out.append(blank)
            continue
        line = bytearray(b'\xff\x00') * w
        line[1::2] = row
        out.append(b'\x00' + bytes(line))

    def chunk(kind, data):
        body = kind + data
        return struct.pack('>I', len(data)) + body + struct.pack('>I', zlib.crc32(body) & 0xffffffff)
    head = struct.pack('>IIBBBBB', w, h, 8, 4, 0, 0, 0)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', head) + chunk(b'IDAT', zlib.compress(b''.join(out), 1)) + chunk(b'IEND', b'')


def offsets(count, slots=SLOTS):
    """The first-visible positions the time line row can show: 0 .. count - slots."""
    return list(range(max(1, count - slots + 1)))
