import unittest
from reconstruct import verify_layout


class LayoutTest(unittest.TestCase):
    def check(self,x,y,angle=0):
        positions={'R1':[100,400,0],'R2':[x,y,angle]}
        plan={k:dict(point=p[:2],bounds=[-30,-15,30,15]) for k,p in positions.items()}
        verify_layout({'R1':{},'R2':{}},plan,positions)

    def test_position(self):
        self.check(160,400)
        for point in [(4417,-55),(670,164),(125,400),(160,400,90)]:
            with self.subTest(point=point),self.assertRaises(ValueError):
                self.check(*point)
