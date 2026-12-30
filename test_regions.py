import unittest
from PIL import Image,ImageDraw
from regions import regions,merge,scan
from unittest.mock import patch

class Regions(unittest.TestCase):
    def test_layout(self):
        im=Image.new('RGB',(800,400),'white')
        self.assertEqual(regions(im),[(0,0,800,400)])
        draw=ImageDraw.Draw(im)
        for x in [20,400]:
            draw.rectangle((x,20,x+380,380),outline='black',width=2)
            draw.line((x+10,100,x+320,100),fill='green')
        self.assertEqual(len(regions(im)),2)

    def test_collision(self):
        row={'parts':{'R1':dict(device='10K',nets=['A','B'],center=[20,30],rotation=0)}}
        self.assertEqual(merge([row,row])[0],{})
        with patch('regions.vision',return_value=row):
            got=scan(Image.new('RGB',(800,400)),(400,0,600,200))
        self.assertEqual(got['parts']['R1']['center'],[405,8])

    def test_independent_nc(self):
        p=dict(device='CH340N',nets={str(i):None for i in range(1,9)},center=[10,10],rotation=0)
        parts,issues=merge([{'parts':{'U3':p}}])
        self.assertEqual(len(set(parts['U3']['nets'])),8)
        self.assertTrue(issues)
