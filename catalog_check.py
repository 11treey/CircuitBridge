from engine import *
from reconstruct import build
p={}
for i,(r,v) in enumerate(zip(['R1','C3','C6','D1','U1','U3','U2','CARD1','USB1','BOOT1'],['5.1kΩ','10uF','1uF','0603ESDA-05N','AMS1117-3.3','CH340N','ESP32-S3-WROOM-1U-N16R8','TF-15x15','TYPE-C 16P(073)','GT-TC029A-H030-L1N'])):
 c,ok=match(r,v);assert ok
 p[r]=dict(device=v,rotation=0,center=[130+i%5*295,170+i//5*380],nets={k:r+'_'+k for k in catalog[c]['pins']})
parts,issues=review_result(dict(parts=p))
assert len(parts)==10,issues
build(parts)
