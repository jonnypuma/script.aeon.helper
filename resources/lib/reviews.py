# -*- coding: utf-8 -*-
"""TMDb's reviews as plain text for the information page's Reviews row (0.3.150). No Kodi imports.

TMDb's reviews are written in Markdown with some HTML ("**Verdict:** _Excellent_", "<em>'Joker'</em>", "### Style").
Kodi shows such codes as they are, so clean() takes them out and keeps the words. TMDb Helper also wraps every
reviewer's name in its dark red "not aired yet" colour (a review has no air date): name() returns it without."""
import html
import re

from .online import plain, quote

HTML_TAGS = 'a|abbr|b|big|blockquote|br|center|cite|code|del|div|em|font|h[1-6]|hr|i|img|ins|li|ol|p|pre|q|s|small|span|strike|strong|sub|sup|u|ul'
TAG = re.compile(r'</?(?:%s)(?:\s[^<>]*)?/?>' % HTML_TAGS, re.I)
BREAK = re.compile(r'<(?:br|hr)\s*/?>|</(?:p|div|li|h[1-6]|blockquote)>', re.I)
RULE = re.compile(r'^[ \t]*([-_*])(?:[ \t]*\1){2,}[ \t]*$', re.M)                 # a line of ---, *** or ____
HEADING = re.compile(r'^[ \t]{0,3}#{1,6}[ \t]+(.*?)[ \t]*#*[ \t]*$', re.M)
QUOTE = re.compile(r'^[ \t]{0,3}(?:>[ \t]?)+', re.M)
BULLET = re.compile(r'^([ \t]*)[*+][ \t]+(?=\S)', re.M)
IMAGE = re.compile(r'!\[([^\]\n]*)\]\([^)\s]*(?:[ \t]+"[^"\n]*")?\)')
LINK = re.compile(r'\[([^\]\n]+)\]\((?:https?://|www\.|/)[^)\s]*(?:[ \t]+"[^"\n]*")?\)')
ESCAPE = re.compile(r'\\([\\`*_{}\[\]()#+\-.!>~|])')
# a run of the same mark around words, in one paragraph; not inside a word, so f**k, p__ut and some_name stay
STRONG = re.compile(r'(?<![\w*])(\*{2,3})(?!\*)((?:(?!\n[ \t]*\n).)+?)(?<!\*)\1(?![\w*])', re.S)
STRONG_ = re.compile(r'(?<![^\W_])(?<!_)(_{2,3})(?!_)((?:(?!\n[ \t]*\n).)+?)(?<!_)\1(?!\w)', re.S)
EM = re.compile(r'(?<![\w*])\*(?![\s*])((?:(?!\n[ \t]*\n)[^*])+?)(?<!\s)\*(?![\w*])', re.S)
EM_ = re.compile(r'(?<!\w)_(?![\s_])((?:(?!\n[ \t]*\n).)+?)(?<![\s_])_(?!\w)', re.S)
STRIKE = re.compile(r'~~(?=\S)([^~\n]+?)(?<=\S)~~')
CODE = re.compile(r'(`{1,3})(?!`)([^`]+?)\1(?!`)')


def name(entry):
    """The reviewer's name: the title, which TMDb Helper leaves alone, else the label without its colour."""
    return plain(entry.get('title')) or plain(entry.get('label'))


def clean(text):
    """The words of a review without its Markdown and HTML codes; paragraphs stay, one empty line apart."""
    text = (text or '').replace('\r\n', '\n').replace('\r', '\n')
    text = BREAK.sub('\n', text)
    text = TAG.sub('', text)
    text = html.unescape(text).replace(u'\xa0', ' ')
    text = RULE.sub('', text)
    text = QUOTE.sub('', text)
    text = HEADING.sub(r'\1', text)
    text = BULLET.sub(r'\1- ', text)
    text = LINK.sub(r'\1', IMAGE.sub(r'\1', text))
    kept = []                                                                    # \* and \_ are the characters themselves

    def keep(match):
        kept.append(match.group(1))
        return u'\ue000%d\ue001' % (len(kept) - 1)

    text = ESCAPE.sub(keep, text)
    text = CODE.sub(r'\2', text)
    for _round in range(3):                                                      # nested: _**both**_
        before = text
        for mark in (STRONG, STRONG_):
            text = mark.sub(r'\2', text)
        for mark in (EM, EM_, STRIKE):
            text = mark.sub(r'\1', text)
        if text == before:
            break
    text = re.sub(u'\ue000(\\d+)\ue001', lambda m: kept[int(m.group(1))], text)
    text = re.sub(r'[ \t]+\n', '\n', text)
    return re.sub(r'\n{3,}', '\n\n', text).strip()


def build_path(tmdb_type, query='', year=''):
    """TMDb Helper's list of a title's reviews; None for another type or without a title."""
    if tmdb_type not in ('movie', 'tv') or not query:
        return None
    path = 'plugin://plugin.video.themoviedb.helper/?info=reviews&tmdb_type=%s&query=%s' % (tmdb_type, quote(query, safe=''))
    return path + ('&year=%s' % year if str(year).isdigit() else '')


def rows(files):
    """[(name, text)] of the reviews in a directory answer. Its "Next page" row has no text and is left out (not told
    by the file type: TMDb Helper sends the reviews of a TV show as folders)."""
    out = []
    for entry in files or ():
        text = clean(entry.get('plot'))
        if text:
            out.append((name(entry), text))
    return out
