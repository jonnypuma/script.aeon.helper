# -*- coding: utf-8 -*-
"""The What's new card after a skin update (helper 0.3.138, skin 0.57.4), the part without Kodi imports: the skin's
addon.xml <news> as versions and notes, the card's lines for the versions since the one last seen, and CHANGELOG.md as
text for Kodi's text viewer."""
import re

try:
    from html import unescape
except ImportError:                     # pragma: no cover (Python 2)
    from HTMLParser import HTMLParser
    unescape = HTMLParser().unescape

VERSION = re.compile(r'^v?(\d+(?:\.\d+)+)\s*$')
# the card's text box: about 52 characters a line in the narrowest dialog (the Aeon menu styles' 688 px at 24 px); it
# shows four or five lines and scrolls by itself, so six lines are read in one pass
LINE_CHARS = 52
LINES = 6


def vkey(version):
    """'0.57.4' -> (0, 57, 4); anything else -> ()"""
    parts = re.findall(r'\d+', version or '')
    return tuple(int(p) for p in parts)


def parse_news(addon_xml):
    """[(version, [note, ...]), ...] newest first, from <news>v0.57.4 / - note / ...</news>"""
    m = re.search(r'<news>(.*?)</news>', addon_xml or '', re.S)
    if not m:
        return []
    out = []
    for line in unescape(m.group(1)).splitlines():
        line = line.strip()
        v = VERSION.match(line)
        if v:
            out.append((v.group(1), []))
        elif line.startswith('- ') and out:
            out[-1][1].append(line[2:].strip())
        elif line and out and out[-1][1] and not line.lower().startswith('full list'):
            out[-1][1][-1] += ' ' + line        # a note that went on to a second line
    return [(v, notes) for v, notes in out if notes]


def lines_of(note):
    return max(1, -(-(len(note) + 2) // LINE_CHARS))


def card(news, since):
    """(notes, more): the notes of every version newer than since (only the newest version when since is empty or
    unknown), as many as fit the card; more when some were cut or versions between since and the notes are missing"""
    if not news:
        return [], False
    newer = [(v, n) for v, n in news if since and vkey(v) > vkey(since)]
    if not newer:
        newer = news[:1]
    notes = [n for _, ns in newer for n in ns]
    more = bool(since) and vkey(since) < vkey(news[-1][0]) and len(newer) == len(news)
    out, used = [], 0
    for i, note in enumerate(notes):
        need = lines_of(note)
        room = LINES - (1 if (more or i < len(notes) - 1) else 0)
        if out and used + need > room:
            more = True
            break
        out.append(note)
        used += need
    return out, more


def message(notes, more_text=''):
    text = '[CR]'.join(u'• ' + n for n in notes)
    if more_text:
        text += '[CR]' + more_text
    return text


def _inline(text):
    text = re.sub(r'\*\*(.+?)\*\*', r'[B]\1[/B]', text)
    text = re.sub(r'`([^`]*)`', r'\1', text)
    return text


def changelog_text(md, since=''):
    """CHANGELOG.md for the text viewer: '## 0.57.4' bold, '- ' notes as bullets joined across their wrapped lines,
    code marks dropped; versions newer than since get ' · new'"""
    out = []
    for raw in (md or '').splitlines():
        line = raw.rstrip()
        if line.startswith('# '):
            continue
        head = re.match(r'##+\s+(.*)', line)
        if head:
            title = head.group(1).strip()
            tag = ''
            if since and vkey(title) and vkey(title) > vkey(since):
                tag = u'  ·  new'
            if out and out[-1] != '':
                out.append('')
            out.append('[B]%s[/B]%s' % (_inline(title), tag))
            continue
        bullet = re.match(r'(\s*)[-*]\s+(.*)', line)
        if bullet:
            indent = u'    – ' if bullet.group(1) else u'• '
            out.append(indent + _inline(bullet.group(2)))
            continue
        if not line.strip():
            if out and out[-1] != '':
                out.append('')
            continue
        if out and out[-1] and raw.startswith(' '):
            out[-1] += ' ' + _inline(line.strip())      # the wrapped rest of a note
        else:
            out.append(_inline(line.strip()))
    while out and out[0] == '':
        out.pop(0)
    return '\n'.join(out).strip()
