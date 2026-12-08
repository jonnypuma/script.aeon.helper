import os
import struct
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from resources.lib.artshape import image_size, pick_fits, pick_rule, ratio_name


def png(w, h):
    return b'\x89PNG\r\n\x1a\n' + struct.pack('>I4sII', 13, b'IHDR', w, h) + b'\x08\x02\x00\x00\x00'


def jpeg(w, h):
    app0 = b'\xff\xe0' + struct.pack('>H', 16) + b'JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00'
    sof = b'\xff\xc0' + struct.pack('>HBHHB', 11, 8, h, w, 1) + b'\x01\x11\x00'
    return b'\xff\xd8' + app0 + sof + b'\xff\xd9'


class PickShape(unittest.TestCase):
    def test_headers(self):
        self.assertEqual(image_size(png(1000, 1500)), (1000, 1500))
        self.assertEqual(image_size(jpeg(1920, 1080)), (1920, 1080))
        self.assertIsNone(image_size(b'not a picture at all, no'))
        self.assertIsNone(image_size(b''))

    def test_rules(self):
        self.assertEqual(pick_rule('fanart4'), 'fanart')
        self.assertEqual(pick_rule('clearlogo'), '')
        self.assertFalse(pick_fits('poster', 1920, 1080))
        self.assertTrue(pick_fits('poster', 1000, 1500))
        self.assertFalse(pick_fits('fanart2', 1000, 1500))
        self.assertTrue(pick_fits('discart', 1000, 1000))
        self.assertFalse(pick_fits('banner', 1920, 1080))
        self.assertTrue(pick_fits('clearlogo', 10, 400))     # no rule: any shape
        self.assertTrue(pick_fits('poster', 0, 0))           # unknown size: no warning

    def test_names(self):
        self.assertEqual(ratio_name(1920, 1080), '16:9')
        self.assertEqual(ratio_name(1000, 1500), '2:3')
        self.assertEqual(ratio_name(1000, 185), '5.4:1')
        self.assertEqual(ratio_name(1000, 1000), '1:1')
        self.assertEqual(ratio_name(640, 480), '4:3')
        self.assertEqual(ratio_name(500, 1500), '1:3.00')


if __name__ == '__main__':
    unittest.main()
