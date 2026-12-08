# -*- coding: utf-8 -*-
"""Art shapes (no Kodi imports): which library pictures have the wrong shape for their art type, and which picture in
the same folder could stand in for one.

Kodi takes local art by file name only. A folder with both season06-poster.jpg (a real 2:3 poster) and
season06-poster.png (a 500 x 281 landscape picture) gives the season the .png on every refresh, because the file
listed last wins. Nothing checks the shape."""

try:
    from urllib.parse import unquote
except ImportError:                      # Python 2 (not used by Kodi 19+)
    from urllib import unquote

# art type -> (lowest, highest) width / height that fits. A 2:3 poster is 0.67, a 16:9 picture 1.78, a banner 5.4.
SHAPES = {
    'poster': (0.4, 0.9),
    'keyart': (0.4, 0.9),
    'banner': (2.5, 12.0),
    'landscape': (1.2, 2.6),
    'fanart': (1.2, 2.6),
}
IMAGE_EXTS = ('.jpg', '.jpeg', '.png', '.webp', '.tbn', '.bmp', '.gif')


def checked(art_type):
    return art_type in SHAPES


def fits(art_type, width, height):
    """True when a width x height picture has the shape art_type needs (types without a rule always fit)."""
    if art_type not in SHAPES:
        return True
    if not width or not height:
        return True                      # unknown size: leave it alone
    low, high = SHAPES[art_type]
    return low <= float(width) / float(height) <= high


def unwrap(url):
    """'image://nfs%3a%2f%2fhost%2fShow%2fposter.jpg/' -> 'nfs://host/Show/poster.jpg'; other paths as they are."""
    if url.startswith('image://'):
        url = unquote(url[len('image://'):])
        if url.endswith('/'):
            url = url[:-1]
    return url


def is_local(path):
    """A file Kodi reads from a share or disk (not a web address or a picture inside another file)."""
    low = path.lower()
    if not low or low.startswith(('http://', 'https://', 'image://', 'video@', 'music@', 'special://temp')):
        return False
    return low.endswith(IMAGE_EXTS)


def split(path):
    """(folder with its separator, file name) for nfs://, smb:// and local paths."""
    cut = max(path.rfind('/'), path.rfind('\\'))
    return path[:cut + 1], path[cut + 1:]


def stem(name):
    dot = name.rfind('.')
    return name[:dot] if dot > 0 else name


def ext_rank(name):
    """Order to try pictures of the same name in: .jpg first, then .png, ..."""
    ext = name[name.rfind('.'):].lower() if '.' in name else ''
    return (IMAGE_EXTS.index(ext) if ext in IMAGE_EXTS else len(IMAGE_EXTS), name)


def type_from_name(name):
    """The art type a local picture's file name says it is ('' when it does not say): season06-poster.png -> poster,
    folder.jpg -> poster, Heat.1995-banner.jpg -> banner, fanart12.jpg -> fanart."""
    base = stem(name).lower()
    if base == 'folder':
        return 'poster'
    for art_type in ('poster', 'keyart', 'banner', 'landscape'):
        if base == art_type or base.endswith('-' + art_type):
            return art_type
    tail = base.rsplit('-', 1)[-1]
    if tail.startswith('fanart') and tail[len('fanart'):].isdigit() or tail == 'fanart':
        return 'fanart'
    return ''


def candidates(path, art_type, names):
    """Pictures in the same folder that could stand in for path (an art_type picture): the same name with another
    extension (season06-poster.png -> season06-poster.jpg), and for a show / film poster.* also folder.*. In the
    order to try them; path itself is left out."""
    folder, name = split(path)
    base = stem(name).lower()
    bases = [base]
    if art_type == 'poster' and base == 'poster':
        bases.append('folder')
    found = []
    for want in bases:
        for other in sorted(names, key=ext_rank):
            if other == name or stem(other).lower() != want or not other.lower().endswith(IMAGE_EXTS):
                continue
            found.append(folder + other)
    return found


def best(art_type, measured):
    """measured: [(path, width, height)]; the largest picture that fits art_type, or None."""
    good = [(w * h, path) for path, w, h in measured if w and h and fits(art_type, w, h)]
    if not good:
        return None
    good.sort(key=lambda item: -item[0])
    return good[0][1]


# ---------------------------------------------------------------- Choose art's picker (0.3.136)
# The picker warns when the focused picture has the wrong shape for the type being chosen. The library rules above
# plus the types the picker also shows; clear logos, clear art and character art come in any shape and get no rule.
PICK = dict(SHAPES, thumb=(1.2, 2.6), discart=(0.85, 1.18), disc=(0.85, 1.18))
# the shape each type should have, as the warning names it
WANT = {'poster': '2:3', 'keyart': '2:3', 'banner': '5.4:1', 'landscape': '16:9', 'fanart': '16:9', 'thumb': '16:9',
        'discart': '1:1', 'disc': '1:1'}
NAMED = ((2.0 / 3, '2:3'), (0.7, '0.7:1'), (1.0, '1:1'), (4.0 / 3, '4:3'), (1.5, '3:2'), (16.0 / 9, '16:9'),
         (1.85, '1.85:1'), (2.39, '2.39:1'), (5.4, '5.4:1'))


def pick_rule(art_type):
    """The picker's rule key for a Kodi art type (fanart1, fanart2 ... are fanart), or '' for a type without one."""
    if art_type.startswith('fanart'):
        return 'fanart'
    return art_type if art_type in PICK else ''


def pick_fits(art_type, width, height):
    rule = pick_rule(art_type)
    if not rule or not width or not height:
        return True
    low, high = PICK[rule]
    return low <= float(width) / float(height) <= high


def ratio_name(width, height):
    """1920 x 1080 -> '16:9', 1000 x 1500 -> '2:3', 1000 x 185 -> '5.4:1', an odd shape -> '1.26:1'."""
    r = float(width) / float(height)
    for value, name in NAMED:
        if abs(r - value) / value < 0.03:
            return name
    return '%.2f:1' % r if r >= 1 else '1:%.2f' % (1 / r)


def _be16(b, i):
    return (b[i] << 8) | b[i + 1]


def _le16(b, i):
    return b[i] | (b[i + 1] << 8)


def _le24(b, i):
    return b[i] | (b[i + 1] << 8) | (b[i + 2] << 16)


def image_size(data):
    """(width, height) from the first bytes of a JPEG, PNG, WebP, GIF or BMP file, or None. Kodi's Python on the box
    has no Pillow; a picture's header gives its size."""
    b = bytearray(data)
    n = len(b)
    if n >= 24 and b[:8] == b'\x89PNG\r\n\x1a\n':
        return ((b[16] << 24) | (b[17] << 16) | (b[18] << 8) | b[19], (b[20] << 24) | (b[21] << 16) | (b[22] << 8) | b[23])
    if n >= 10 and b[:6] in (b'GIF87a', b'GIF89a'):
        return _le16(b, 6), _le16(b, 8)
    if n >= 26 and b[:2] == b'BM':
        h = _le16(b, 22) | (_le16(b, 24) << 16)
        return _le16(b, 18) | (_le16(b, 20) << 16), (1 << 32) - h if h & 0x80000000 else h      # top-down: negative
    if n >= 30 and b[:4] == b'RIFF' and b[8:12] == b'WEBP':
        kind = bytes(b[12:16])
        if kind == b'VP8 ':
            return _le16(b, 26) & 0x3fff, _le16(b, 28) & 0x3fff
        if kind == b'VP8L':
            bits = b[21] | (b[22] << 8) | (b[23] << 16) | (b[24] << 24)
            return (bits & 0x3fff) + 1, ((bits >> 14) & 0x3fff) + 1
        if kind == b'VP8X':
            return _le24(b, 24) + 1, _le24(b, 27) + 1
        return None
    if n >= 4 and b[0] == 0xFF and b[1] == 0xD8:
        i = 2
        while i + 9 < n:
            if b[i] != 0xFF:
                i += 1
                continue
            marker = b[i + 1]
            if marker == 0xFF:
                i += 1
                continue
            if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
                i += 2
                continue
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                return _be16(b, i + 7), _be16(b, i + 5)
            i += 2 + _be16(b, i + 2)
        return None
    return None
