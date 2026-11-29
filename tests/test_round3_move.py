import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for name in ('xbmc', 'xbmcgui', 'xbmcvfs'):
    sys.modules.setdefault(name, types.ModuleType(name))
from resources.lib import round3

REAL_TIME = round3.time.time
REAL_RPC = round3.rpc
C = 'Container(9310).'


class RowTo(unittest.TestCase):
    """row_to reads the row over JSON-RPC (CurrentItem / NumItems / each card's index) and steps it by the
    difference until it stays on the card"""
    def setUp(self):
        self.sent = []
        self.top = True
        self.rows = []                     # (CurrentItem, card indexes) per read of the row; the last one repeats
        self.clock = [0.0]
        self.reads = 0
        round3.xbmc.getCondVisibility = lambda c: self.top
        round3.xbmc.executebuiltin = self.sent.append
        round3.xbmc.sleep = lambda ms: self.clock.__setitem__(0, self.clock[0] + ms / 1000.0)
        round3.time.time = lambda: self.clock[0]

        def rpc(method, params):
            cur, cards = self.rows[min(self.reads, len(self.rows) - 1)]
            names = params['labels']
            if names[0] == C + 'CurrentItem':
                return {C + 'CurrentItem': cur, C + 'NumItems': str(len(cards))}
            self.reads += 1
            return {C + 'ListItemAbsolute(%d).Property(index)' % i: x for i, x in enumerate(cards)}
        round3.rpc = rpc

    def tearDown(self):
        round3.time.time = REAL_TIME
        round3.rpc = REAL_RPC

    def test_steps_from_the_first_card(self):
        self.rows = [('1', ['2', '3', '0', '1']), ('4', ['2', '3', '0', '1'])]
        round3.row_to(9310, '1')
        self.assertEqual(self.sent, ['Control.Move(9310,3)'])

    def test_steps_back_from_where_the_row_is(self):
        self.rows = [('4', ['2', '3', '0', '1']), ('2', ['2', '3', '0', '1'])]
        round3.row_to(9310, '3')
        self.assertEqual(self.sent, ['Control.Move(9310,-2)'])

    def test_already_there_sends_nothing(self):
        self.rows = [('3', ['2', '3', '0', '1'])]
        round3.row_to(9310, '0')
        self.assertEqual(self.sent, [])

    def test_a_reload_puts_it_back_moves_again(self):
        cards = ['2', '3', '0', '1']
        self.rows = [('1', cards), ('4', cards), ('1', cards), ('4', cards)]
        round3.row_to(9310, '1')
        self.assertEqual(self.sent, ['Control.Move(9310,3)', 'Control.Move(9310,3)'])

    def test_no_such_card_sends_nothing(self):
        self.rows = [('1', ['2', '3'])]
        round3.row_to(9310, '7')
        self.assertEqual(self.sent, [])

    def test_not_while_another_dialog_is_on_top(self):
        self.top = False
        self.rows = [('1', ['2', '3', '0', '1'])]
        round3.row_to(9310, '1')
        self.assertEqual(self.sent, [])


if __name__ == '__main__':
    unittest.main()
