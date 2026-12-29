import unittest
from matcher import match,catalog
from engine import review_result
class Matching(unittest.TestCase):
    def test_values(self):
        for ref,value,code in [('R1','5.1 kΩ','C23186'),('C1','100 μF','C15008'),('C2','10uF','C19702'),('C4','100nF','C14663'),('U2','ESP32-S3-WROOM-1U-N16R8','C3013946')]:
            self.assertEqual(match(ref,value),(code,True))
    def test_near(self):
        self.assertEqual(match('U2','ESP32-S3-WROOM-1U-N16R2'),('C3013946',False))
        self.assertFalse(match('R2','51kΩ')[1])
    def test_usb(self):
        pins=catalog['C668624']['pins']
        o=dict(device='TYPE-C 16P(073)',center=[100,200],rotation=0,nets=dict(reversed(list(pins.items()))))
        parts,_=review_result(dict(parts={'USB1':o}))
        self.assertEqual(parts['USB1']['nets'],list(pins.values()))
        del o['nets']['B8']
        self.assertFalse(review_result(dict(parts={'USB1':o}))[0])
