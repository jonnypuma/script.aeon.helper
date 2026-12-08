# -*- coding: utf-8 -*-
"""0.3.135: which Showcase neighbours wrapped around to the end of the list."""
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
for name in ('xbmc', 'xbmcgui'):
    sys.modules.setdefault(name, types.ModuleType(name))
import wrapart  # noqa: E402


class WrappedTest(unittest.TestCase):
    def test_first_item_wraps_all_slots(self):
        self.assertEqual(wrapart.wrapped(1, 6124), list(range(1, 13)))

    def test_third_item_wraps_from_offset_three(self):
        self.assertEqual(wrapart.wrapped(3, 6124), list(range(3, 13)))

    def test_far_in_no_wrap(self):
        self.assertEqual(wrapart.wrapped(40, 6124), [])

    def test_short_list(self):
        self.assertEqual(wrapart.wrapped(1, 4), [1, 2, 3])
        self.assertEqual(wrapart.wrapped(1, 1), [])


if __name__ == '__main__':
    unittest.main()
