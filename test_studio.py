import unittest
from unittest.mock import patch
from engine import *
from pathlib import Path
class StudioTest(unittest.TestCase):
    def image(self,name):
        return Image.open(Path(__file__).with_name(name)).convert('RGB')
    def test_routes(self):
        parts=local(self.image('network.png'),'RC')
        self.assertEqual(parts['C1']['rotation'],270)
        self.assertEqual(sum(len(o.get('wires',[])) for o in parts.values()),11)
    def test_model(self):
        part={'D1':dict(center=[10,20],nets=['A','B'],device='1N4148',rotation=180)}
        with patch.dict(os.environ,VISION_URL='http://localhost:1234/chat',VISION_MODEL='test'),patch('urllib.request.urlopen') as req:
            req.return_value.__enter__.return_value=io.BytesIO(json.dumps({'choices':[{'message':{'content':json.dumps({'parts':part})}}]}).encode())
            self.assertEqual(vision(self.image('pinlist.png')),part)
            self.assertIn(b'data:image/png',req.call_args.args[0].data)
        with self.assertRaises(ValueError):decode('{"uncertain":["Q1"]}')
        part['D1']['nets'].pop()
        with self.assertRaises(ValueError):validate(part)
    def test_pins(self):
        p=local(self.image('pinlist.png'),'Pins')
        self.assertEqual(p['U1']['nets'],['OUT','NEG','POS','GND','PLUS','MINUS','CTRL','VCC'])
        self.assertEqual(p['Q1']['nets'],['GND','BASE','NODE'])
        self.assertEqual(p['D1']['nets'],['VCC','NODE'])
        self.assertEqual(p['LED1']['nets'],['GND','LIGHT'])
