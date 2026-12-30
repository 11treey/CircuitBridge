import unittest
from PIL import Image, ImageDraw
from geometry import contacts, register


class GeometryTests(unittest.TestCase):
    # Deliberately asymmetric, not present in the project catalog.
    symbol=dict(body=dict(minX=-30,maxX=30,minY=-25,maxY=25),
                pins=[['A',-40,20,180],['B',-40,5,180],['C',-40,-20,180],
                      ['Q',40,10,0],['T',20,35,90],['P',-10,-35,270]])

    def sample(self,s,wire):
        im=Image.new('RGB',(200*s+1,200*s+1),'white')
        pen=ImageDraw.Draw(im)
        for x,y,u,v in [(60,80,-1,0),(60,95,-1,0),(60,120,-1,0),
                        (140,90,1,0),(120,65,0,-1),(90,135,0,1)]:
            pen.line(((x-10*u)*s,(y-10*v)*s,x*s,y*s),fill='red',width=s)
            pen.line((x*s,y*s,(x+14*u)*s,(y+14*v)*s),fill=wire,width=s)
        return im

    def test_transforms(self):
        for s,color in [(1,'green'),(2,'blue'),(3,'green')]:
            for mirror in (False,True):
                for angle in (0,90,180,270):
                    with self.subTest(scale=s,mirror=mirror,angle=angle):
                        im=self.sample(s,color)
                        if mirror:im=im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                        im=im.rotate(angle)
                        size=[60*s,50*s]
                        mark=dict(center=[100*s+3,100*s-2],size=size[::-1] if angle%180 else size)
                        pose=register(self.symbol,mark,0,contacts(im))
                        self.assertTrue(pose and pose['accepted'])
                        self.assertEqual((pose['rotation'],pose['mirror']),(angle,mirror))
                        self.assertFalse(pose['ambiguous'])
                        self.assertTrue(all(p[3] for p in pose['pins'].values()))

    def test_monochrome_abstain(self):
        im=self.sample(1,'green').convert('L')
        self.assertIsNone(register(self.symbol,dict(center=[100,100],size=[60,50]),0,contacts(im)))

    def test_one_sided_connector_missing_wire(self):
        from geometry import align_image
        # Irregular pitch. One missing wire and a nearby unrelated line.
        ys=[-30,-10,0,10,15,30]
        pins=[[str(i),-25,y,180] for i,y in enumerate(ys)]
        symbol=dict(body=dict(minX=-15,maxX=15,minY=-35,maxY=35),pins=pins)
        im=Image.new('RGB',(300,300),'white')
        pen=ImageDraw.Draw(im)
        for y in ys:
            pen.line((180,150-2*y,200,150-2*y),fill='red',width=2)
            if y!=10:pen.line((200,150-2*y,270,150-2*y),fill='green',width=2)
        pen.line((80,150,160,150),fill='green')
        marks=[dict(ref='X42',center=[151,149],size=[60,140])]
        obj=dict(device='unknown',rotation=0,nets=['N'+str(i) for i in range(6)])
        align_image(im,{'X42':obj},marks,{'unknown':(symbol,[p[0] for p in pins])},[])
        self.assertTrue(obj['mirror'])
        self.assertFalse(marks[0]['alignment']['pins']['3'][3])
        self.assertEqual(obj['nets'][3],'N3')

    def test_symmetric_polarity(self):
        import numpy as np
        sym=dict(body=self.symbol['body'],pins=[['a',-40,0,180],['k',40,0,0]])
        mark=dict(center=[100,100],size=[60,50])
        points=np.array([[60,100,2],[140,100,0]])
        pose=register(sym,mark,180,points)
        self.assertTrue(pose['ambiguous'])
        self.assertEqual(pose['rotation'],180)
        self.assertFalse(register(sym,mark,90,points)['accepted'])
