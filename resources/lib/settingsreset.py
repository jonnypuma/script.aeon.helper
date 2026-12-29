# -*- coding: utf-8 -*-
"""Skin settings > changed-setting marks and Reset this category (helper 0.3.137, skin 0.57.3), the part without Kodi
imports. The skin generator (_src/changedmarks_0573.py) and the helper (resetcat.py) both read the row -> settings map
from here, so the dot on a row and what the reset puts back always agree.

A setting's default is Kodi's own: a skin bool unset, a skin string empty (what Reset all skin settings gives).
A row's settings are the ones its button's OK writes (Skin.ToggleSetting / SetBool / SetString / Reset ...), plus
EXTRA for rows whose OK runs a helper script. Rows left out: the look choices (theme, skin style, colours, fonts: Kodi
settings or a restart), rows that only run something (export, wizard, ...), and settings another add-on owns."""
import re

try:                                    # in Kodi: resources.lib.settingsreset
    from . import settingsfind, skincond
except ImportError:                     # the tests and the skin generator put resources/lib on the path
    import settingsfind
    import skincond

# pages that are editors, not settings
SKIP_PAGES = ('homemenu', 'ctxmenu')
# rows never marked or reset: theme 9744, skin style / menu theme 9748, colours 9740, fonts 9542 (the look choices),
# lyrics saving 9762 (CU LRC Lyrics' own setting: the helper copies it back), reset all 9541
SKIP_ROWS = (9744, 9748, 9740, 9542, 9762, 9541)
# settings the helper keeps in step with something else: never marked, never reset by a category
DERIVED = ('aeon.fglass', 'aeon.vglass', 'aeon.fgmat', 'aeon.menutheme', 'aeon.fgmenu', 'aeon.migrated',
           'aeon.palbase', 'aeon.chips.shown', 'aeon.chip.places', 'aeon.rate.places', 'aeon.lyrics.save',
           'aeon.libremote.status', 'aeon.cinema.countryname')

CHIP_FLAGS = ['aeon.hide.res', 'aeon.hide.aspect', 'aeon.hide.hdr', 'aeon.hide.dvp', 'aeon.hide.audio',
              'aeon.hide.channels', 'aeon.hide.source', 'aeon.chip.vsource', 'aeon.chip.vcodec', 'aeon.chip.edition',
              'aeon.chip.container', 'aeon.chip.bitrate', 'aeon.chip.size', 'aeon.chip.subs', 'aeon.chip.chapters',
              'aeon.chip.commentary', 'aeon.chip.3d', 'aeon.chip.fps', 'aeon.chip.bitdepth']
PLACES = ('lib', 'info', 'widgets', 'spot', 'player', 'ss', 'pvr')
# rows whose OK runs a helper script: the settings that script writes
EXTRA = {
    9780: CHIP_FLAGS,                                                          # media info chips (chippick)
    9501: ['aeon.chipoff.%s' % p for p in PLACES if p != 'pvr'],              # media info shown in (placepick chip)
    9500: ['aeon.rateoff.%s' % p for p in PLACES if p != 'ss'],               # ratings shown in (placepick rate)
    9779: ['aeon.cinema.country'],                                             # In cinemas now: country
    9503: ['aeon.libremote.host'],                                             # remote library: address
    9504: ['aeon.libremote.user'],                                             # remote library: user name
    9505: ['aeon.libremote.pwset'],                                            # remote library: password
    9866: ['aeon.snd.set'],                                                    # Sounds: sound set (sounds.py)
    9867: ['aeon.snd.mode'],                                                   # Sounds: play GUI sounds
    9868: ['aeon.snd.vol'],                                                    # Sounds: volume
}
# reset together with a setting, never part of its mark
ALSO = {'aeon.cinema.country': ['aeon.cinema.countryname'], 'aeon.libremote.host': ['aeon.libremote.status'],
        'aeon.libremote.user': ['aeon.libremote.status'], 'aeon.libremote.pwset': ['aeon.libremote.status']}
# a change of these needs the skin loaded again (their rows do ReloadSkin too)
RELOAD = ('aeon.fgfocus', 'aeon.agfocus')

SETTER = re.compile(r'Skin\.(?:ToggleSetting|SetBool|SetString|Reset|SetPath|SetImage|SetFile|SetNumeric)\(([A-Za-z0-9_.\-]+)')
STRING_USE = re.compile(r'Skin\.(?:String|SetString|SetPath|SetImage|SetFile|SetNumeric)\(([A-Za-z0-9_.\-]+)')


def _buttons(xml_text):
    """{id: the text of every <onclick> of that button}"""
    out = {}
    for m in re.finditer(r'<control type="button" id="(\d+)">(.*?)</control>', xml_text, re.S):
        clicks = ' '.join(re.findall(r'<onclick[^>]*>([^<]*)</onclick>', m.group(2)))
        out.setdefault(int(m.group(1)), clicks)
    return out


def rows(xml_text):
    """[{'id', 'label', 'page', 'heading', 'visible', 'settings'}] for every row a category reset covers, page order"""
    idx = settingsfind.index(xml_text)
    clicks = _buttons(xml_text)
    out = []
    for r in idx['rows']:
        if r['page'] in SKIP_PAGES or r['id'] in SKIP_ROWS:
            continue
        names = EXTRA.get(r['id']) or []
        if not names:
            names = []
            for n in SETTER.findall(clicks.get(r['id'], '')):
                if n not in names and n not in DERIVED:
                    names.append(n)
        if names:
            out.append(dict(r, settings=names))
    return out


def kinds(*texts):
    """the settings used as skin strings anywhere in the given texts (all others are bools)"""
    found = set()
    for t in texts:
        found.update(STRING_USE.findall(t))
    return found


EQUIV = re.compile(r'String\.IsEmpty\(Skin\.String\(([A-Za-z0-9_.\-]+)\)\)\s*\|\s*String\.IsEqual\(Skin\.String\(\1\),([^)\s]+)\)')


SET_VALUE = re.compile(r'Skin\.SetString\(\s*([A-Za-z0-9_.\-]+)\s*,([^)]*)\)')
IS_VALUE = re.compile(r'String\.IsEqual\(\s*Skin\.String\(\s*([A-Za-z0-9_.\-]+)\s*\)\s*,([^)]*)\)', re.I)


def candidates(*texts):
    """{setting: {values}}: every literal value the skin writes to or compares with a skin string"""
    out = {}
    for t in texts:
        for pat in (SET_VALUE, IS_VALUE):
            for name, value in pat.findall(t):
                value = value.strip()
                if value and '$' not in value and '(' not in value:
                    out.setdefault(name, set()).add(value)
    return out


def equivalents(*texts, **kw):
    """{setting: {values}}: values the skin treats exactly like the empty string, its default. A choose row that writes
    its default option as a value ("fanart") draws that option as picked for an empty string too
    (String.IsEmpty(Skin.String(x)) | String.IsEqual(Skin.String(x),v)); and a row may name the empty string like one
    of its values (Memory hand-back: empty and free both read "When free RAM is low"): every condition and variable
    that reads the setting gives the same for v as for '' (skincond). names= limits the work to those settings."""
    names = kw.get('names')
    out = {}
    for t in texts:
        for name, value in EQUIV.findall(t):
            if names is None or name in names:
                out.setdefault(name, set()).add(value)
    skin = skincond.Skin(*texts)
    for name, values in candidates(*texts).items():
        if names is not None and name not in names:
            continue
        for v in sorted(values):
            if v not in out.get(name, ()) and skin.default_like(name, v):
                out.setdefault(name, set()).add(v)
    return out


# a setting whose default differs per look: (condition of the look, its default there, its default in the others). The empty
# string is the default in both. Spinning disc art: on in Fusion, off elsewhere (skin 0.59.3).
BY_LOOK = {'aeon.osd.discart': ('$EXP[FGS]', 'both', 'off')}


def changed(name, strings, equiv=None):
    """the condition: name is off its default"""
    if name in BY_LOOK:
        look, here, else_ = BY_LOOK[name]
        s = 'Skin.String(%s)' % name
        return '[!String.IsEmpty({0}) + [[{1} + !String.IsEqual({0},{2})] | [!{1} + !String.IsEqual({0},{3})]]]'.format(s, look, here, else_)
    if name not in strings:
        return 'Skin.HasSetting(%s)' % name
    c = '!String.IsEmpty(Skin.String(%s))' % name
    for v in sorted((equiv or {}).get(name, ())):
        c += ' + !String.IsEqual(Skin.String(%s),%s)' % (name, v)
    return c


def condition(names, strings, equiv=None):
    """true when any of names is off its default"""
    parts = [changed(n, strings, equiv) for n in names]
    if len(parts) == 1:
        return parts[0]
    return ' | '.join('[%s]' % p if '+' in p else p for p in parts)


def to_reset(names):
    """the settings a reset of names clears, in order, each once"""
    out = []
    for n in names:
        for x in [n] + ALSO.get(n, []):
            if x not in out:
                out.append(x)
    return out


def builtins(names, strings):
    return ['Skin.Reset(%s)' % n for n in to_reset(names)]


def needs_reload(names):
    return any(n in RELOAD for n in names)
