# -*- coding: utf-8 -*-
"""Skin settings > Find a setting (helper 0.3.136, skin 0.57.2), the part without Kodi imports.

index(xml_text) reads SkinSettings.xml and lists every setting row: its button id, its label (a $LOCALIZE / $ADDON
token or plain text), the page it lives on (Window(Home) aeon.skincat key), the section heading above it on that page,
and the visible conditions that decide whether the row exists in the current look. categories() lists the category
buttons (key -> id, label). search() ranks rows against what was typed."""
import re
import unicodedata
import xml.etree.ElementTree as ET

CAT = re.compile(r'String\.IsEqual\(Window\(Home\)\.Property\(aeon\.skincat\),([a-z]+)\)')


def _params(inc):
    return {p.get('name'): (p.text if p.text is not None else p.get('value')) for p in inc.findall('param')}


def categories(root):
    """[(key, button id, label)] in the order of the category column"""
    out = []
    for inc in root.iter('include'):
        if inc.get('content') == 'Dlg_SkinCategory':
            p = _params(inc)
            if p.get('key') and p.get('id'):
                out.append((p['key'], int(p['id']), p.get('label') or '', int(p.get('top') or 0)))
    out.sort(key=lambda c: c[3])
    return [c[:3] for c in out]


def _heading(item):
    """a grouplist item that is a section heading: labels but no button and no row chrome"""
    if item.find('.//include[@content="Dlg_SkinRowChrome"]') is not None:
        return None
    if any(c.get('type') in ('button', 'radiobutton', 'togglebutton') for c in item.iter('control')):
        return None
    for lab in item.iter('control'):
        if lab.get('type') == 'label':
            text = (lab.findtext('label') or '').strip()
            if text:
                return text
    return None


def index(xml_text):
    root = ET.fromstring(xml_text)
    parent = {c: p for p in root.iter() for c in p}
    rows, seen = [], set()

    def page_of(el):
        conds = []
        while el in parent:
            vis = el.find('visible')
            if vis is not None and vis.text:
                m = CAT.search(vis.text)
                if m:
                    return m.group(1), el, conds
                conds.append(vis.text.strip())
            el = parent[el]
        return None, None, conds

    for inc in root.iter('include'):
        if inc.get('content') != 'Dlg_SkinRowChrome':
            continue
        p = _params(inc)
        if not p.get('id') or not p.get('id').isdigit() or not p.get('label'):
            continue
        rid = int(p['id'])
        if rid in seen:
            continue
        holder = parent.get(inc)
        button = None
        for c in (holder.iter('control') if holder is not None else []):
            if c.get('id') == str(rid):
                button = c
                break
        start = button if button is not None else inc
        key, page, conds = page_of(start)
        if not key:
            continue
        if button is not None:
            vis = button.find('visible')
            if vis is not None and vis.text and vis.text.strip() not in conds:
                conds.insert(0, vis.text.strip())
        # the section heading above the row: the last heading item before the row's item in the same grouplist
        heading = ''
        item = start
        while item in parent and parent[item].get('type') != 'grouplist' and parent[item] is not page:
            item = parent[item]
        gl = parent.get(item)
        if gl is not None and gl.get('type') == 'grouplist':
            for child in gl:
                if child is item:
                    break
                h = _heading(child) if child.tag == 'control' else None
                if h is not None:
                    heading = h
        seen.add(rid)
        rows.append({'id': rid, 'label': p['label'], 'page': key, 'heading': heading,
                     'visible': [c for c in conds if 'Control.HasFocus' not in c]})
    cats = categories(root)
    keys = [c[0] for c in cats]
    # the Home menu and Context menu pages have no row chrome: their buttons carry a number and a $VAR name
    for key in ('homemenu', 'ctxmenu'):
        for page in root.iter('control'):
            if CAT.search(page.findtext('visible') or '') is None or CAT.search(page.findtext('visible')).group(1) != key:
                continue
            for button in page.iter('control'):
                bid = button.get('id')
                if button.get('type') != 'button' or not bid or not bid.isdigit() or int(bid) in seen:
                    continue
                text = ''
                for lab in parent[button].iter('control'):
                    if lab.get('type') == 'label' and (lab.findtext('label') or '').strip():
                        text = re.sub(r'^\d+\s+', '', lab.findtext('label').strip())
                        break
                if text:
                    seen.add(int(bid))
                    rows.append({'id': int(bid), 'label': text, 'page': key, 'heading': '', 'visible': []})
    rows = [r for r in rows if r['page'] in keys]
    rows.sort(key=lambda r: keys.index(r['page']))          # category order; rows keep their page order
    return {'categories': cats, 'rows': rows}


def helps(xml_text):
    """{row id: help token} from the Dlg_SkinHelp variable (Includes_Settings.xml)"""
    i = xml_text.find('<variable name="Dlg_SkinHelp">')
    if i < 0:
        return {}
    body = xml_text[i:xml_text.index('</variable>', i)]
    return {int(a): b for a, b in re.findall(r'Control\.HasFocus\((\d+)\)">([^<]*)<', body)}


def fold(text):
    """lower case, accents off, Kodi tags and $TOKENS out"""
    text = re.sub(r'\[/?[A-Z]+[^\]]*\]', '', text or '')
    text = unicodedata.normalize('NFKD', text)
    return ''.join(c for c in text if not unicodedata.combining(c)).lower().strip()


def search(query, rows):
    """rows: [{'name', 'help', ...}] -> the matching rows, best first. Every typed word must be in the name (or, ranked
    after all name matches, in the help text)."""
    words = fold(query).split()
    if not words:
        return []
    scored = []
    for n, row in enumerate(rows):
        name, help_ = fold(row.get('name', '')), fold(row.get('help', ''))
        if all(w in name for w in words):
            if name.startswith(words[0]):
                rank = 0
            elif all(re.search(r'(^|\W)' + re.escape(w), name) for w in words):
                rank = 1
            else:
                rank = 2
        elif all(w in name + ' ' + help_ for w in words):
            rank = 3
        else:
            continue
        scored.append((rank, n, row))
    scored.sort(key=lambda s: (s[0], s[1]))
    return [s[2] for s in scored]
