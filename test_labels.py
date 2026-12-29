import unittest,json
from labels import parse_labels,Image,Path
ROOT=Path(__file__).parent
class Timer(unittest.TestCase):
    def setUp(self):
        self.rows=json.loads((ROOT/'timer.ocr.json').read_text())
        self.im=Image.open(ROOT/'timer.png').convert('RGB')
    def test_reference(self):
        parts=parse_labels(self.rows,self.im)
        expected={'POWER':'R1.1 U1.4 U1.8','GND':'C1.2 C2.2 U1.1','CTRL':'C2.1 U1.5','TIME':'C1.1 R2.2 U1.2 U1.6','DIS':'R1.2 R2.1 U1.7','OUTPUT':'U1.3'}
        nets={}
        for ref,p in parts.items():
            for i,n in enumerate(p['nets'],1):
                nets.setdefault(n,[]).append(f'{ref}.{i}')
        self.assertEqual({k:' '.join(sorted(v)) for k,v in nets.items()},expected)
    def test_missing(self):
        with self.assertRaises(ValueError):parse_labels([r for r in self.rows if r[1]!='7'],self.im)
    def test_value(self):
        for row in self.rows:row[1]=row[1].replace('10K','22K')
        with self.assertRaises(ValueError):parse_labels(self.rows,self.im)
