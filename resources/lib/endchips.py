# -*- coding: utf-8 -*-
"""0.3.144 the chips of a big list's last rows, at once (skin 0.58.0, no Kodi imports).

Kodi fills a library list from the first item to the last (about 7.5 ms a film from a MySQL library), so after Up
from the first film of 6,129 the last rows had no resolution / HDR / audio / aspect for 46 seconds (user, 2026-12-09:
"we need to do that for every view so the helper can help paint all the chips if user decides to go to the last
entry"). The helper reads the stream details of the list's last rows from the library and publishes, per chip value,
one Window(Home) property listing the rows' paths: aeon.tail.<field> (every row with a value) and aeon.tail.<field>.<op>.<v>
(rows whose value passes the skin's test). The skin's rows test
String.Contains(Window(Home).Property(aeon.tail.<...>),ListItem.FileNameAndPath) while their own field is still empty
(Kodi 22 resolves a plain infolabel as String.Contains' second parameter per row; $INFO inside a property name or
around text does not work, tested on the box 2026-12-09).

The values are the ones Kodi itself gives a row (CStreamDetails: best video = biggest picture, best audio = most
channels then codec priority; resolution and aspect brackets as in StreamDetails.cpp)."""

FIELDS = ('VideoResolution', 'HdrType', 'AudioCodec', 'AudioChannels', 'VideoAspect')
ROWS = 100              # the list's last rows read at once (Up from the first item shows the last ~12)
SEP = '|'
# a field whose chip text only comes from the skin's tests (an unknown codec would be printed raw, which the skin cannot
# do for a row Kodi has not reached): such a row counts as "has a value" only when one of the tests knows its value
STRICT = ('AudioCodec',)


def resolution(width, height):
    """StreamDetails.cpp VideoDimsToResolutionDescription"""
    w, h = int(width or 0), int(height or 0)
    if not w or not h:
        return ''
    # Kodi 22 order (checked on 1,223 films): 540 before 576, and 576 up to 1024 wide (720x538 = 540, 1024x576 = 576)
    for mw, mh, name in ((720, 480, '480'), (960, 544, '540'), (1024, 576, '576'), (1280, 962, '720'),
                         (1920, 1440, '1080'), (4096, 3072, '4K'), (8192, 6144, '8K')):
        if w <= mw and h <= mh:
            return name
    return ''


_ASPECTS = ((1.0909, '1.00'), (1.2581, '1.19'), (1.3499, '1.33'), (1.3997, '1.37'), (1.5407, '1.43'),
            (1.7190, '1.66'), (1.8147, '1.78'), (1.8748, '1.85'), (1.9494, '1.90'), (2.0976, '2.00'), (2.2738, '2.20'), (2.3749, '2.35'), (2.4739, '2.40'),
            (2.6529, '2.55'))


def aspect(value):
    """StreamDetails.cpp VideoAspectToAspectDescription: the nearest common ratio (Kodi 22 has 1.43, 1.90 and 2.00; the cut-offs are the
    geometric means of the neighbours)"""
    try:
        a = float(value or 0)
    except (TypeError, ValueError):
        return ''
    if a <= 0:
        return ''
    for cut, name in _ASPECTS:
        if a < cut:
            return name
    return '2.76'


def codec_priority(codec):
    """StreamUtils::GetCodecPriority"""
    c = (codec or '').lower()
    if c in ('flac', 'wav', 'pcm', 'mlp', 'truehd', 'dtshd_ma', 'dtshd_hra'):
        return 7
    if c == 'eac3':
        return 6
    if c == 'dts':
        return 5
    if c == 'ac3':
        return 4
    if c == 'aac':
        return 3
    if c == 'mp3':
        return 2
    return 1


def best_video(videos):
    best = None
    for v in videos or []:
        if best is None or int(best.get('width') or 0) * int(best.get('height') or 0) < \
                int(v.get('width') or 0) * int(v.get('height') or 0):
            best = v
    return best or {}


def best_audio(audios):
    best = None
    for a in audios or []:
        if '/' in (a.get('codec') or ''):
            continue                 # Kodi 22 passes over "truehd/atmos" (3 films of 1,223 on the box)
        if best is None:
            best = a
            continue
        # channels first, then codec priority (CStreamDetailAudio::IsWorseThan; checked on 1,223 films in Kodi 22)
        bc, ac = int(best.get('channels') or 0), int(a.get('channels') or 0)
        if bc != ac:
            if bc < ac:
                best = a
        elif codec_priority(a.get('codec')) > codec_priority(best.get('codec')):
            best = a
    return best or {}


def values(streamdetails):
    """{field: the text Kodi shows for the row} from JSON-RPC streamdetails"""
    sd = streamdetails or {}
    v = best_video(sd.get('video'))
    a = best_audio(sd.get('audio'))
    out = {'VideoResolution': resolution(v.get('width'), v.get('height')),
           'HdrType': v.get('hdrtype') or '',
           'AudioCodec': a.get('codec') or '',
           'AudioChannels': str(a.get('channels')) if a.get('channels') else '',
           'VideoAspect': aspect(v.get('aspect'))}
    return out


def passes(op, value, test):
    """Kodi's String.* tests (case-insensitive)"""
    v, t = (value or '').lower(), (test or '').lower()
    if op == 'eq':
        return v == t
    if op == 'sw':
        return v.startswith(t)
    if op == 'ew':
        return v.endswith(t)
    if op == 'has':
        return t in v
    return False


def key(field, op=None, test=None):
    """the Home property of a field (rows with a value) or of one test the skin makes"""
    if op is None:
        return 'aeon.tail.%s' % field.lower()
    return 'aeon.tail.%s.%s.%s' % (field.lower(), op, clean(test))


def clean(test):
    return ''.join(ch if ch.isalnum() else '_' for ch in (test or '').lower())


def publish_map(rows, tests):
    """rows: [(path, {field: value})]; tests: [(field, op, test)] the skin uses.
    -> {property: '|path|path|'} for every property that should be set (others are cleared)."""
    out = {}
    for path, vals in rows:
        if not path:
            continue
        known = set()
        for field, op, test in tests:
            if vals.get(field) and passes(op, vals.get(field), test):
                out.setdefault(key(field, op, test), []).append(path)
                known.add(field)
        for field in FIELDS:
            if vals.get(field) and (field not in STRICT or field in known):
                out.setdefault(key(field), []).append(path)
    return dict((k, SEP + SEP.join(v) + SEP) for k, v in out.items())


def last_rows(total, rows=ROWS):
    """the absolute places (0-based) of a list's last rows"""
    if total <= 0:
        return []
    return list(range(max(0, total - rows), total))
