import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for name in ('xbmc', 'xbmcgui'):
    sys.modules.setdefault(name, types.ModuleType(name))
from resources.lib import livetv

CHANNELS = {
    'alltv': [{'channelid': 11, 'label': 'NO| Sports', 'channelnumber': 1, 'subchannelnumber': 0},
              {'channelid': 12, 'label': 'Viasat Ultra HD', 'channelnumber': 8, 'subchannelnumber': 0},
              {'channelid': 13, 'label': 'Sub', 'channelnumber': 8, 'subchannelnumber': 2}],
    'allradio': [{'channelid': 51, 'label': 'Radio One', 'channelnumber': 1, 'subchannelnumber': 0}],
}


class FindChannel(unittest.TestCase):
    def setUp(self):
        self._rpc = livetv.rpc
        livetv.rpc = lambda method, params=None: {'channels': CHANNELS[params['channelgroupid']]}

    def tearDown(self):
        livetv.rpc = self._rpc

    def test_number_and_name(self):
        self.assertEqual(livetv.find_channel('8', 'Viasat Ultra HD'), 12)

    def test_subchannel(self):
        self.assertEqual(livetv.find_channel('8.2', 'Sub'), 13)

    def test_tv_before_radio(self):
        self.assertEqual(livetv.find_channel('1', 'NO| Sports'), 11)
        self.assertEqual(livetv.find_channel('1', 'Radio One'), 51)

    def test_name_only_and_missing(self):
        self.assertEqual(livetv.find_channel('', 'viasat ultra hd'), 12)
        self.assertIsNone(livetv.find_channel('99', 'Nothing'))


if __name__ == '__main__':
    unittest.main()
