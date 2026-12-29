import sys,re,json
from pathlib import Path
from rapidocr_onnxruntime import RapidOCR
from PIL import Image
import numpy as np

def parse_labels(rows,im):
    data=[]
    for box,text,score in rows:
        x,y=np.mean(box,axis=0)
        data.append((float(x),float(y),text.replace(' ',''),float(score)))
    chips=[t for t in data if re.fullmatch('U[0-9]+NE555P',t[2])]
    if len(chips)!=1:raise ValueError('需确认 NE555P 位号和型号')
    cx,cy,title,_=chips[0]
    pins={int(t[2]):t for t in data if re.fullmatch('[1-8]',t[2])}
    if set(pins)!=set(range(1,9)):raise ValueError('引脚号不完整')
    scale=abs(pins[8][0]-pins[1][0])/170
    ink=np.asarray(im.convert('L'))<45
    def net(x,y,side):
        found=[t for t in data if re.fullmatch('[A-Z][A-Z0-9_]*',t[2]) and abs(t[1]-y)<25*scale and 120*scale<(t[0]-x)*side<285*scale]
        if len(found)!=1:raise ValueError(f'需确认网络 {x},{y}')
        X,Y,name,score=found[0]
        a,b=sorted((int(x),int(X)))
        if score<.4 or ink[max(0,int(Y-15*scale)):int(Y+15*scale),a:b].sum(1).max()<60*scale:
            raise ValueError('需确认引线 '+name)
        return name
    nets=[net(pins[n][0],pins[n][1],-1 if pins[n][0]<cx else 1) for n in range(1,9)]
    parts={title[:-6]:dict(center=[round(cx*.65),round(np.mean([t[1] for t in pins.values()])*.65)],nets=nets,value='NE555P')}
    for x,y,text,score in data:
        m=re.fullmatch(r'([RC]\d+?)(10K|100nF)',text)
        if not m:continue
        ref,val=m.groups()
        if ref in parts or (ref[0],val) not in [('R','10K'),('C','100nF')]:raise ValueError(text)
        Y=y+65*scale
        parts[ref]=dict(center=[round(.65*x),round(.65*Y)],value=val,nets=[net(x,Y,i) for i in (-1,1)])
    if len(parts)!=5:raise ValueError('需要一颗芯片及四个已匹配的阻容')
    return parts

if __name__=='__main__':
    path=Path(sys.argv[1])
    rows=RapidOCR(text_score=.3)(str(path))[0]
    path.with_suffix('.ocr.json').write_text(json.dumps(rows,indent=2))
    parts=parse_labels(rows,Image.open(path))
    path.with_suffix('.graph.json').write_text(json.dumps(parts,indent=2))
    print(parts,flush=True)
    if '--build' in sys.argv:
        from reconstruct import build
        build(parts)
