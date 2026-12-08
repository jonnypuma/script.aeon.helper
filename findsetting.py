# -*- coding: utf-8 -*-
"""Skin settings > Find a setting (helper 0.3.136, skin 0.57.2; the user, 2026-12-08: "do all 1-4").

RunScript(script.aeon.helper,findsetting) from the search button in the Categories band: the keyboard, then every row
whose name (or help text) holds the typed words, with its category; OK opens that category and puts the focus on the
row. Rows that do not exist in the current look (their visible conditions are false) are left out. The rows come
from the skin's own SkinSettings.xml each time (resources/lib/settingsfind.py), so new rows are found at once."""
import re

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

import guiread
from resources.lib import settingsfind

SKIN = 'skin.aeon.fuse'
S_FIND, S_NONE = 32867, 32868


def _read(path):
    handle = xbmcvfs.File(path)
    try:
        return handle.read()
    finally:
        handle.close()


class Text(object):
    def __init__(self):
        try:
            self.addon = xbmcaddon.Addon(SKIN)
        except RuntimeError:
            self.addon = None

    def skin(self, ident):
        got = self.addon.getLocalizedString(ident) if self.addon else ''
        return got or xbmc.getInfoLabel('$ADDON[%s %d]' % (SKIN, ident))

    def __call__(self, token):
        out = []
        for kind, body in guiread.tokens(token or ''):
            if kind == 'text':
                out.append(body)
            elif kind == 'ADDON':
                m = re.match(r'\s*[\w.]+\s+(\d+)', body)
                out.append(self.skin(int(m.group(1))) if m else '')
            elif kind == 'LOCALIZE':
                out.append(xbmc.getLocalizedString(int(body)) if body.strip().isdigit() else '')
            elif kind in ('VAR', 'ESCVAR'):
                out.append(guiread.variable(guiread.split_args(body)[0].strip()))
            elif kind in ('INFO', 'ESCINFO'):
                out.append(xbmc.getInfoLabel(guiread.split_args(body)[0].strip()))
        text = ''.join(out)
        text = re.sub(r'\[/?(UPPERCASE|LOWERCASE|CAPITALIZE|B|I|LIGHT)\]', '', text)
        text = re.sub(r'\[/?COLOR[^\]]*\]', '', text)
        return re.sub(r'\s+', ' ', text).strip(' ·')


def rows_now(text):
    """the rows that exist in the current look, with their names, help and category names resolved"""
    guiread._load_skin()
    data = settingsfind.index(_read('special://skin/1080i/SkinSettings.xml'))
    helps = settingsfind.helps(_read('special://skin/1080i/Includes_Settings.xml'))
    cats = {key: text(label) for key, _cid, label in data['categories']}
    out = []
    for row in data['rows']:
        if not all(xbmc.getCondVisibility(guiread.expand(c)) for c in row['visible']):
            continue
        name = text(row['label'])
        if not name:
            continue
        heading = text(row['heading']) if row['heading'] else ''
        where = cats.get(row['page'], '')
        if heading and heading.lower() != where.lower():
            where = '%s  ·  %s' % (where, heading.title() if heading.isupper() else heading)
        out.append(dict(row, name=name, help=text(helps.get(row['id'], '')), where=where))
    return out


def jump(row):
    xbmc.executebuiltin('SetProperty(aeon.skincat,%s,home)' % row['page'])
    for _ in range(10):
        xbmc.sleep(120)
        xbmc.executebuiltin('SetFocus(%d)' % row['id'])
        xbmc.sleep(80)
        if xbmc.getInfoLabel('System.CurrentControlId') == str(row['id']):
            return True
    return False


def run():
    text = Text()
    title = text.skin(S_FIND)
    rows = rows_now(text)
    query = ''
    dialog = xbmcgui.Dialog()
    while True:
        query = dialog.input(title, defaultt=query, type=xbmcgui.INPUT_ALPHANUM)
        if not query:
            return
        found = settingsfind.search(query, rows)
        if not found:
            dialog.notification(title, '%s: %s' % (text.skin(S_NONE), query), xbmcgui.NOTIFICATION_INFO, 3000)
            continue
        items = []
        for row in found:
            item = xbmcgui.ListItem(row['name'], row['where'])
            items.append(item)
        pick = dialog.select('%s  ·  %s' % (title, query), items, useDetails=True)
        if pick < 0:
            continue
        if not jump(found[pick]):
            xbmc.log('[script.aeon.helper] findsetting: no focus on %d' % found[pick]['id'], xbmc.LOGWARNING)
        return
