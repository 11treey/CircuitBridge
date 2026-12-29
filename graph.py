import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw
from pathlib import Path
import json,sys

def lines(a,vertical):
    b=cv.morphologyEx(a,cv.MORPH_OPEN,np.ones((17,1) if vertical else (1,17),np.uint8))
    for x,y,w,h,_ in cv.connectedComponentsWithStats(b)[2][1:].tolist():
        if vertical: x,y,w,h=y,x,h,w
        if h<=10: yield x,x+w-1,y+h//2,h

def recognize(im, routes=False):
    a=(np.asarray(im.convert('L'))<140).astype('uint8')
    items=[]
    # Closed rectangular voids with leads on opposite sides.
    contours,hier=cv.findContours(a,cv.RETR_CCOMP,cv.CHAIN_APPROX_SIMPLE)
    if hier is None: raise ValueError('blank')
    for c,info in zip(contours,hier[0]):
        if info[3]<0:continue
        x,y,w,h=cv.boundingRect(c)
        if not (1.5<max(w,h)/min(w,h)<4 and min(w,h)>=12 and cv.contourArea(c)>.84*w*h):continue
        v=h>w
        b=a.T if v else a
        if v:x,y,w,h=y,x,h,w
        m=y+h//2
        if x<12 or x+w+12>b.shape[1] or not b[m,x-12:x].all() or not b[m,x+w:x+w+12].all():continue
        b[y-7:y+h+7,x-6:x+w+6]=0
        items.append(('R',v,x-6,x+w+5,m))
    for v in (False,True):
        b=a.T if v else a
        bars=list(lines(b,True))
        for u,t,x,s in bars:
            m=(u+t)//2
            if x<12 or not b[m,x-12:x].all():continue
            for l,r,z,q in bars:
                if not (6<=z-x<=min(40,(t-u)*.65) and abs(l-u)<=3 and abs(r-t)<=3):continue
                if not b[m,z:z+12].all() or b[m,(x+z)//2]:continue
                if b[u:u+3,x+4:z-3].any() or b[t-2:t+1,x+4:z-3].any():continue
                b[u-3:t+4,x-s:z+q+1]=0
                items.append(('C',v,x-s,z+q,m))
                break
    if not items:raise ValueError('未找到阻容符号')
    seg=[list(lines(a,v)) for v in (False,True)]
    parent={(v,i):(v,i) for v in range(2) for i in range(len(seg[v]))}
    def root(k):
        while parent[k]!=k:k=parent[k]
        return k
    marks=[]
    for i,(l,r,y,w) in enumerate(seg[0]):
        for j,(u,t,x,h) in enumerate(seg[1]):
            if l-3<=x<=r+3 and u-3<=y<=t+3:
                cross=min(x-l,r-x,y-u,t-y)>7
                radius=cv.distanceTransform(a[max(0,y-14):y+15,max(0,x-14):x+15],cv.DIST_L2,5).max()
                join=not cross or radius>max(w,h)*1.05
                if join:parent[root((0,i))]=root((1,j))
                marks.append((x,y,bool(join)))
    names={}
    out={}
    for k,v,l,r,m in items:
        ref=k+str(1+sum(t.startswith(k) for t in out))
        pins=[]
        for end,p in [(1,l),(0,r)]:
            hits=[i for i,s in enumerate(seg[v]) if abs(s[end]-p)<=7 and abs(s[2]-m)<=3]
            if len(hits)!=1:raise ValueError(f'{ref} 引线不明确 {p},{m}')
            key=root((int(v),hits[0]))
            pins.append(names.setdefault(key,'N'+str(len(names)+1)))
        out[ref]=dict(nets=pins,center=[m,(l+r)//2] if v else [(l+r)//2,m],vertical=v)
    if any(root(k) not in names for k in parent):raise ValueError('存在未识别线段')
    if routes:
        for item in out.values():
            item['center']=[round(a/5)*5 for a in item['center']]
            item['rotation']=270 if item['vertical'] else 0
            item['device']='Res_0603'
        for ref,item in out.items():
            if ref.startswith('C'):item['device']='CC0805KKX7R0BB104'
        for k in parent:
            v,i=k
            l,r,m,_=seg[v][i]
            net=names[root(k)]
            line=[round(a/5)*5 for a in ([m,l,m,r] if v else [l,m,r,m])]
            for obj in out.values():
                if obj['vertical']!=bool(v):continue
                center=obj['center']
                if abs(center[1-v]-m)>3:continue
                for end,side in [(0,1),(2,0)]:
                    if isinstance(line[end],str):continue
                    gap=(line[end+v]-center[v])*(1 if side else -1)
                    if 0<gap<75 and obj['nets'][side]==net:
                        line[end:end+2]=[next(n for n,o in out.items() if o is obj),side+1]
            next(o for o in out.values() if net in o['nets']).setdefault('wires',[]).append([net,line])
    return out,marks

if __name__=='__main__':
    path=Path(sys.argv[1])
    im=Image.open(path).convert('RGB')
    parts,marks=recognize(im)
    d=ImageDraw.Draw(im)
    for ref,item in parts.items():
        x,y=item['center']
        d.text((x+14,y-50),ref+' '+ '/'.join(item['nets']),fill='#1256c4',font_size=17)
    for x,y,j in marks:d.ellipse((x-10,y-10,x+10,y+10),outline='green' if j else 'red',width=2)
    im.save(path.with_suffix('.review.png'))
    path.with_suffix('.graph.json').write_text(json.dumps(parts,indent=2))
    print(parts)
    if '--build' in sys.argv:
        from reconstruct import build
        build(parts)



