"""0.3.150: the guide's day row marks the day of the programme in focus, not the channel's programme on now."""
import datetime
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for name in ('xbmc', 'xbmcgui'):
    sys.modules.setdefault(name, types.ModuleType(name))
from resources.lib import livetv


class Kodi(object):
    def __init__(self, labels):
        self.labels, self.home = labels, {}

    def getCondVisibility(self, condition):
        return True

    def getRegion(self, key):
        return '%d-%m-%Y'

    def getInfoLabel(self, key):
        return self.labels.get(key, '')

    def setProperty(self, key, value):
        self.home[key] = value


class GuideDays(unittest.TestCase):
    def setUp(self):
        today = datetime.date.today()
        self.day = lambda n: (today + datetime.timedelta(days=n)).strftime('%d-%m-%Y')
        self.kodi = Kodi({'Container(50).ListItem.StartDate': self.day(0), 'ListItem.StartDate': self.day(2), 'System.Time': '19:16'})
        self.old = livetv.xbmc, livetv.home, livetv.rpc, livetv.short_day, livetv.long_day
        livetv.xbmc = self.kodi
        livetv.home = lambda: self.kodi
        livetv.rpc = lambda method, params=None: {}
        livetv.short_day = lambda d, now: d.isoformat()
        livetv.long_day = lambda d: d.isoformat()
        self.days = livetv.Days()

    def tearDown(self):
        livetv.xbmc, livetv.home, livetv.rpc, livetv.short_day, livetv.long_day = self.old

    def test_the_programme_in_focus(self):
        self.days.tick()
        self.assertEqual(self.kodi.home['aeon.gd.cur'], '3')
        self.kodi.labels['ListItem.StartDate'] = self.day(0)
        self.days.tick()
        self.assertEqual(self.kodi.home['aeon.gd.cur'], '1')

    def test_a_dialog_without_a_programme_keeps_the_day(self):
        self.days.tick()
        self.kodi.labels['ListItem.StartDate'] = ''
        self.kodi.labels['System.Time'] = '19:31'
        self.days.tick()
        self.assertEqual(self.kodi.home['aeon.gd.cur'], '3')
        self.assertEqual(self.kodi.home['aeon.gd.half'], '19:30')      # the clock on the ruler goes on

    def test_beyond_the_row(self):
        self.kodi.labels['ListItem.StartDate'] = self.day(9)
        self.days.tick()
        self.assertEqual(self.kodi.home['aeon.gd.cur'], '')


if __name__ == '__main__':
    unittest.main()
