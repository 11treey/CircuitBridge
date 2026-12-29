from PIL import Image,ImageDraw,ImageFont
import imageio_ffmpeg as ff, numpy as np, math
from bridge import *
from functools import lru_cache
@lru_cache(None)
def font(n):return ImageFont.truetype('C:/Windows/Fonts/msyhbd.ttc',n)
def txt(x,y,s,n,c='#eefaff'):d.text((x,y),s,font=font(n),fill=c)
mint='#53f8c4'
red='#ff886e'
movie=ff.write_frames('../CircuitBridge.mp4',(1280,720),fps=24,codec='libx264',quality=8)
movie.send(None)
slides=[('只有截图，','还要重画一遍？','从参考电路到可编辑工程','项目愿景'),('CircuitBridge AI','原理图重建与验证','识别元件   /   还原连线   /   回读核对','规划流程')]
for name,title in zip(['555','typec','stm32'],['电容少接了一根线','两条信号线接反了','阻值差了十倍']):
    errs=audit(*(json.loads(Path(name+'-'+s+'.json').read_text()) for s in ['ref','bad']))
    slides.append((name.upper().replace('TYPEC','USB Type-C'),title,errs[0],'模拟网表实测'))
slides.append(('CircuitBridge AI','让每根线都有据可查',' #嘉立创EDA AI生态热身赛','开发中'))
for k,(a,b,c,e) in enumerate(slides):
 for i in range(96):
    im=Image.new('RGB',(1280,720),'#071327')
    d=ImageDraw.Draw(im)
    for x in range(700,1280,28):
        for y in range(100,630,28):d.point((x,y),'#527896')
    txt(70,53,'CB   /   CIRCUITBRIDGE     +     '+e,21,mint)
    txt(1110,53,'0%d / 06'%(k+1),20)
    x=68-int(70*math.exp(-i/6))
    txt(x,218,a,66)
    txt(x,318,b,48,mint)
    if i>12:txt(70,442,c,26,red if k in (2,3,4) else '#aac5df')
    for j in range(8):
        y=214+j*42
        end=1100
        Y=y
        color=mint
        if k==3 and j in (3,4):Y+=42 if j==3 else -42;color=red
        if k==2 and j==3:end=963;color=red
        pts=[(810,y),(910,y),(end-35,Y),(end,Y)]
        d.line(pts,color,3)
        for X,H in [(810,y),(1100,y)]:
            d.ellipse((X-7,H-7,X+7,H+7),'#071327',color,3)
        f=((i+j*9)%48)/48
        X=810+(end-810)*f
        H=y+(Y-y)*max(0,min(1,(X-910)/(end-945)))
        d.ellipse((X-4,H-4,X+4,H+4),'white')
    if k==4:
        d.rounded_rectangle((875,324,1035,405),9,'#071327',red,3)
        txt(915,339,'10k' if i<38 else '1k',34,red)
    txt(808,580,'PIN   /   NETWORK   /   PIN',18,'#93afcc')
    d.rectangle((70,655,70+1140*(k+i/96)/6,658),mint)
    movie.send(np.asarray(im))
movie.close()
