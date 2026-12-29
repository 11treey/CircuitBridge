from graph import *

def fixture(dot=False):
    im=Image.new('L',(880,560),255)
    d=ImageDraw.Draw(im)
    for line in [(50,160,820,160),(300,160,300,440,740,440,740,160),(520,30,520,530)]:
        d.line(line,0,4)
    for x,y in [(160,160),(420,160),(620,440)]:
        d.rectangle((x-42,y-18,x+42,y+18),255,0,4)
    for x,y in [(300,310),(740,310),(520,310)]:
        d.rectangle((x-30,y-10,x+30,y+10),255)
        for t in [y-10,y+10]:d.line((x-30,t,x+30,t),0,4)
    if dot:d.ellipse((512,152,528,168),0)
    return im
if __name__=='__main__':
    fixture(True).save('network.png')
import unittest
class GraphTest(unittest.TestCase):
    def test_cross(self):
        for dot in (True,False):
            parts,_=recognize(fixture(dot))
            by_x={(v['center'][0],ref[0]):v['nets'] for ref,v in parts.items()}
            self.assertEqual(len(parts),6)
            self.assertEqual(by_x[160,'R'][1],by_x[300,'C'][0])
            self.assertEqual(by_x[420,'R'][0],by_x[300,'C'][0])
            self.assertEqual(by_x[620,'R'][0],by_x[300,'C'][1])
            self.assertEqual(by_x[620,'R'][1],by_x[740,'C'][1])
            self.assertEqual(by_x[420,'R'][1],by_x[740,'C'][0])
            self.assertEqual(by_x[520,'C'][0]==by_x[740,'C'][0],dot)
            self.assertNotEqual(by_x[520,'C'][1],by_x[620,'R'][0])
    def test_rotate(self):
        self.assertEqual(len(recognize(fixture().transpose(Image.Transpose.ROTATE_90))[0]),6)
    def test_blank(self):
        with self.assertRaises(ValueError):recognize(Image.new('L',(100,100),255))
