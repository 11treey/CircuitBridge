import unittest
from PIL import Image,ImageDraw
from regions import regions,merge,scan
from unittest.mock import patch

class Regions(unittest.TestCase):
    def test_shifted_bank(self):
        from evidence import align
        data={'parts':{f'R{i}':dict(center=[x,90],rotation=270) for i,x in enumerate([320,343,365,386,406,424],5)}}
        boxes=[dict(kind='r',score=.85,size=[20,40],center=[x,90]) for x in [255,328,291,218,364,400]]
        result=align(data,boxes)
        self.assertEqual([p['center'][0] for p in result['parts'].values()],[218,255,291,328,364,400])

    def test_class_conflict(self):
        from evidence import align
        data={'parts':{'D1':dict(center=[12,10],rotation=0)}}
        result=align(data,[dict(kind='led',score=.9,size=[20,20],center=[10,10])])
        self.assertEqual(result['parts']['D1']['center'],[12,10])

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
