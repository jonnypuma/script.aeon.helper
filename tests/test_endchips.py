# -*- coding: utf-8 -*-
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from resources.lib import endchips

# stream details as VideoLibrary.GetMovieDetails sends them (box, Kodi 22, 2026-12-09), trimmed
ZOOTOPIA = {'video': [{'width': 3840, 'height': 2160, 'aspect': 2.39, 'codec': 'hevc', 'hdrtype': 'dolbyvision'}],
            'audio': [{'channels': 8, 'codec': 'truehd_atmos'}, {'channels': 6, 'codec': 'ac3'}]}
OLD = {'video': [{'width': 720, 'height': 576, 'aspect': 1.33, 'codec': 'mpeg2video', 'hdrtype': ''}],
       'audio': [{'channels': 2, 'codec': 'ac3'}]}


class TestEndChips(unittest.TestCase):
    def test_resolution_brackets(self):
        # StreamDetails.cpp VideoDimsToResolutionDescription
        self.assertEqual(endchips.resolution(3840, 2160), '4K')
        self.assertEqual(endchips.resolution(3840, 1608), '4K')
        self.assertEqual(endchips.resolution(1920, 800), '1080')
        self.assertEqual(endchips.resolution(1280, 720), '720')
        self.assertEqual(endchips.resolution(720, 576), '576')
        self.assertEqual(endchips.resolution(720, 538), '540')
        self.assertEqual(endchips.resolution(1024, 576), '576')
        self.assertEqual(endchips.resolution(720, 480), '480')
        self.assertEqual(endchips.resolution(0, 1080), '')

    def test_aspect_names_as_kodi_22(self):
        # checked against 1,223 loaded films on the box: 1.43, 1.90 and 2.00 exist in Kodi 22
        self.assertEqual(endchips.aspect(2.39), '2.40')
        self.assertEqual(endchips.aspect(1.95), '2.00')
        self.assertEqual(endchips.aspect(1.90), '1.90')
        self.assertEqual(endchips.aspect(1.462), '1.43')
        self.assertEqual(endchips.aspect(1.778), '1.78')
        self.assertEqual(endchips.aspect(0), '')

    def test_best_audio_as_kodi_22_rc2(self):
        # each pair as Kodi showed it on the box, 2026-12-29
        for tracks, want in ((('dtshd_ma', 8), ('truehd_atmos', 8)), 1), ((('eac3', 8), ('dtshd_ma_x', 8)), 1), \
                ((('ac3', 6), ('eac3_ddp_atmos', 6)), 1), ((('eac3', 6), ('eac3_ddp_atmos', 6)), 1), ((('ac3', 6), ('aac', 6)), 1), \
                ((('ac3', 2), ('aac', 2)), 1), ((('dts', 8), ('eac3', 6)), 1), ((('truehd/atmos', 8), ('ac3', 6)), 1), \
                ((('truehd/atmos', 8),), 0):
            got = endchips.best_audio([{'codec': c, 'channels': n} for c, n in tracks])
            self.assertEqual((got['codec'], got['channels']), tracks[want], tracks)

    def test_codec_priority(self):
        p = endchips.codec_priority
        self.assertGreater(p('TrueHD_Atmos'), p('truehd'))
        self.assertGreater(p('dtshd_ma'), p('eac3_ddp_atmos'))
        self.assertGreater(p('eac3_ddp_atmos'), p('eac3'))
        self.assertEqual((p('pcm_s24le'), p('pcm_s16le'), p('pcm_u8'), p('truehd atmos'), p(None)), (11, 7, 1, 0, 0))

    def test_best_audio_surround_before_stereo(self):
        self.assertEqual(endchips.best_audio([{'channels': 6, 'codec': 'ac3'}, {'channels': 2, 'codec': 'pcm'}])['codec'], 'ac3')
        self.assertEqual(endchips.best_audio([{'channels': 6, 'codec': 'ac3'}, {'channels': 6, 'codec': 'dtshd_ma'}])['codec'],
                         'dtshd_ma')
        self.assertEqual(endchips.best_audio([{'channels': 6, 'codec': 'dtshd_ma'}, {'channels': 6, 'codec': 'ac3'}])['codec'],
                         'dtshd_ma')                     # a tie keeps the first
        self.assertEqual(endchips.best_audio([]), {})
        self.assertEqual(endchips.best_audio([{'channels': 8, 'codec': 'truehd/atmos'}, {'channels': 6, 'codec': 'ac3'}])['codec'],
                         'ac3')                          # Kodi 22 passes over a codec name with "/" in it

    def test_values(self):
        self.assertEqual(endchips.values(ZOOTOPIA), {'VideoResolution': '4K', 'HdrType': 'dolbyvision',
                                                     'AudioCodec': 'truehd_atmos', 'AudioChannels': '8',
                                                     'VideoAspect': '2.40'})
        self.assertEqual(endchips.values({})['VideoResolution'], '')

    def test_publish_map(self):
        tests = [('VideoResolution', 'eq', '4K'), ('AudioCodec', 'sw', 'truehd'), ('AudioCodec', 'has', 'atmos'),
                 ('AudioChannels', 'eq', '8'), ('VideoAspect', 'eq', '2.40')]
        rows = [('/m/Zootopia (2016)/Zootopia.mkv', endchips.values(ZOOTOPIA)), ('/m/Old/Old.mkv', endchips.values(OLD))]
        out = endchips.publish_map(rows, tests)
        self.assertEqual(out['aeon.tail.videoresolution.eq.4k'], '|/m/Zootopia (2016)/Zootopia.mkv|')
        self.assertEqual(out['aeon.tail.videoresolution'], '|/m/Zootopia (2016)/Zootopia.mkv|/m/Old/Old.mkv|')
        self.assertEqual(out['aeon.tail.audiocodec.has.atmos'], '|/m/Zootopia (2016)/Zootopia.mkv|')
        self.assertEqual(out['aeon.tail.videoaspect.eq.2_40'], '|/m/Zootopia (2016)/Zootopia.mkv|')
        # ac3 passes none of these tests: the row is left to Kodi rather than drawing an empty codec chip
        self.assertEqual(out['aeon.tail.audiocodec'], '|/m/Zootopia (2016)/Zootopia.mkv|')
        self.assertNotIn('aeon.tail.hdrtype.eq.dolbyvision', out)       # not a test the skin makes here

    def test_passes_is_case_insensitive_like_kodi(self):
        self.assertTrue(endchips.passes('eq', '4K', '4k'))
        self.assertTrue(endchips.passes('sw', 'dts-hd ma', 'dts-hd'))
        self.assertTrue(endchips.passes('ew', 'dtshd_ma', 'ma'))
        self.assertFalse(endchips.passes('lt', '1', '2'))

    def test_keys_match_the_skin_generator(self):
        self.assertEqual(endchips.key('AudioCodec', 'eq', 'ac-3'), 'aeon.tail.audiocodec.eq.ac_3')
        self.assertEqual(endchips.key('HdrType'), 'aeon.tail.hdrtype')

    def test_last_rows(self):
        self.assertEqual(endchips.last_rows(6129, 3), [6126, 6127, 6128])
        self.assertEqual(endchips.last_rows(2, 100), [0, 1])
        self.assertEqual(endchips.last_rows(0), [])


if __name__ == '__main__':
    unittest.main()
