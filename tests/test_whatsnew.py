# -*- coding: utf-8 -*-
"""resources/lib/whatsnew.py: the What's new card's notes and the changelog text."""
import io
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'resources', 'lib'))
import whatsnew as wn  # noqa: E402

SKIN = os.path.join(HERE, '..', '..', 'skin.aeon.fuse')
NEWS = """<addon><extension point="xbmc.addon.metadata"><news>v0.57.4
- What's new card after a skin update.
v0.57.3
- Skin settings: a dot marks every setting changed from its default; Reset this category on each page.
v0.57.2
- Skin settings: Find a setting (search tile in the Categories band).
Full list: CHANGELOG.md</news></extension></addon>"""


class News(unittest.TestCase):
    def test_parse(self):
        news = wn.parse_news(NEWS)
        self.assertEqual([v for v, _ in news], ['0.57.4', '0.57.3', '0.57.2'])
        self.assertEqual(news[0][1], ["What's new card after a skin update."])

    def test_skin_news_parses(self):
        with io.open(os.path.join(SKIN, 'addon.xml'), encoding='utf-8') as f:
            news = wn.parse_news(f.read())
        self.assertTrue(news and all(notes for _, notes in news))

    def test_card_since(self):
        news = wn.parse_news(NEWS)
        notes, more = wn.card(news, '0.57.3')
        self.assertEqual(notes, ["What's new card after a skin update."])
        self.assertFalse(more)
        notes, more = wn.card(news, '0.57.2')
        self.assertEqual(len(notes), 2)
        self.assertFalse(more)

    def test_card_empty_since_is_newest_only(self):
        notes, more = wn.card(wn.parse_news(NEWS), '')
        self.assertEqual(len(notes), 1)
        self.assertFalse(more)

    def test_card_skipped_versions(self):
        notes, more = wn.card(wn.parse_news(NEWS), '0.56.60')
        self.assertTrue(more)
        used = sum(wn.lines_of(n) for n in notes)
        self.assertLessEqual(used + 1, wn.LINES)

    def test_vkey(self):
        self.assertGreater(wn.vkey('0.57.10'), wn.vkey('0.57.9'))
        self.assertEqual(wn.vkey(''), ())


class Changelog(unittest.TestCase):
    def test_text(self):
        md = '# Aeon Fuse changelog\n\n## 0.57.4\n- A **bold** note that\n  wraps with `code`.\n  - nested\n\n## 0.57.3\n- Old.\n'
        text = wn.changelog_text(md, '0.57.3')
        lines = text.split('\n')
        self.assertEqual(lines[0], '[B]0.57.4[/B]  ·  new')
        self.assertEqual(lines[1], '• A [B]bold[/B] note that wraps with code.')
        self.assertEqual(lines[2], '    – nested')
        self.assertIn('[B]0.57.3[/B]', lines)
        self.assertNotIn('[B]0.57.3[/B]  ·  new', lines)

    def test_skin_changelog(self):
        with io.open(os.path.join(SKIN, 'CHANGELOG.md'), encoding='utf-8') as f:
            text = wn.changelog_text(f.read())
        self.assertTrue(text.startswith('[B]0.5'))
        self.assertNotIn('`', text)


if __name__ == '__main__':
    unittest.main()
