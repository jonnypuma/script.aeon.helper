# -*- coding: utf-8 -*-
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from resources.lib.reviews import build_path, clean, name, rows


class Clean(unittest.TestCase):
    def check(self, raw, want):
        self.assertEqual(clean(raw), want)

    def test_markdown_marks(self):
        self.check('**Score:** _88%_', 'Score: 88%')
        self.check('_**"Our scars can destroy us"**_ he says', '"Our scars can destroy us" he says')
        self.check('***Not fun, but tragic***', 'Not fun, but tragic')
        self.check("Todd Phillips' *Joker* is a film", "Todd Phillips' Joker is a film")
        self.check('(_Quitters_; _Louder Than Bombs_)', '(Quitters; Louder Than Bombs)')
        self.check('**two\nlines**', 'two\nlines')
        self.check('__strong__ and ~~gone~~ and `code`', 'strong and gone and code')

    def test_words_with_marks_inside_stay(self):
        for text in ('I p__ut a bullet', 'f**k this s**t', 'some_user_name', '5 * 3 * 2', 'a_b and c_d', 'x < 3 and y > 2', '4* out of 5*'):
            self.check(text, text)

    def test_a_mark_does_not_reach_into_the_next_paragraph(self):
        self.check('**open\n\nclosed**', '**open\n\nclosed**')

    def test_html(self):
        self.check("with <em>'Joker'</em> ever", "with 'Joker' ever")
        self.check('<em>\'<a href="https://letterboxd.com/x" rel="nofollow">Dunkirk</a>\'</em>', "'Dunkirk'")
        self.check('one<br>two<br />three', 'one\ntwo\nthree')
        self.check('Tom &amp; Jerry &quot;ok&quot;', 'Tom & Jerry "ok"')
        self.check('I <3 this <unknown> film', 'I <3 this <unknown> film')

    def test_lines(self):
        self.check('### Style Over Substance\r\ntext', 'Style Over Substance\ntext')
        self.check('> _A quote._\r\n>\r\n> **Man:** hi', 'A quote.\n\nMan: hi')
        self.check('a\r\n\r\n______\r\n\r\n\r\nb', 'a\n\nb')
        self.check('* one\n* two', '- one\n- two')
        self.check('- one\n- two', '- one\n- two')
        self.check('#1 film', '#1 film')

    def test_links_and_escapes(self):
        self.check('see [my blog](https://example.com/a_b "t") now', 'see my blog now')
        self.check('![poster](https://example.com/p.jpg)', 'poster')
        self.check('[takes a handkerchief] (and leaves)', '[takes a handkerchief] (and leaves)')
        self.check(r'5\* and snake\_case', '5* and snake_case')
        self.check('https://example.com/a_b_c', 'https://example.com/a_b_c')

    def test_empty(self):
        self.check(None, '')
        self.check(' \r\n ', '')


class Rows(unittest.TestCase):
    RED = '[COLOR=ffcc0000][I]%s[/I][/COLOR]'

    def test_name_has_no_colour(self):
        self.assertEqual(name({'label': self.RED % 'CinemaSerf', 'title': 'CinemaSerf'}), 'CinemaSerf')
        self.assertEqual(name({'label': self.RED % 'CinemaSerf'}), 'CinemaSerf')

    def test_shows_reviews_are_folders_and_the_next_page_goes(self):
        files = [{'label': self.RED % 'A', 'title': 'A', 'plot': '**x**', 'filetype': 'file'},
                 {'label': self.RED % 'B', 'title': 'B', 'plot': 'y', 'filetype': 'directory'},
                 {'label': 'Next page', 'title': '', 'plot': '', 'filetype': 'directory'}]
        self.assertEqual(rows(files), [('A', 'x'), ('B', 'y')])
        self.assertEqual(rows(None), [])


class Path(unittest.TestCase):
    def test_path(self):
        self.assertEqual(build_path('movie', 'Love & Monsters', '2020'),
                         'plugin://plugin.video.themoviedb.helper/?info=reviews&tmdb_type=movie&query=Love%20%26%20Monsters&year=2020')
        self.assertTrue(build_path('tv', u'Amélie').endswith('&query=Am%C3%A9lie'))
        self.assertIsNone(build_path('movie', ''))
        self.assertIsNone(build_path('person', 'x'))


if __name__ == '__main__':
    unittest.main()
