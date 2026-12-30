"""Register library symbols against directional pin/wire transitions in a raster."""
import cv2 as cv
import numpy as np


def contacts(im):
    rgb = np.asarray(im.convert('RGB'), dtype=np.int16)
    r,g,b = rgb.transpose(2,0,1)
    lead = ((r-g>35) & (r-b>35)).astype('uint8')
    # Reject short coloured text fragments. Allow green or blue wire strokes.
    green=(g-r>32)&(g-b>22)
    blue=(b-r>32)&(b-g>22)
    wire=(green|blue).astype('uint8')
    found = []
    for i,(dx,dy) in enumerate(((1,0),(0,-1),(-1,0),(0,1))):
        def sample(mask,n):
            return np.roll(mask,(-dy*n,-dx*n),axis=(0,1))
        straight=sample(wire,2) & sample(wire,3) & sample(wire,4) & sample(wire,6)
        # A pin may end directly on a perpendicular bus or a junction dot.
        cross=sample(wire.T,6).T & sample(wire.T,-6).T
        mask = sample(lead,-2) & sample(lead,-3) & (straight|cross)
        mask[:5]=mask[-5:]=0
        mask[:,:5]=mask[:,-5:]=0
        centers=cv.connectedComponentsWithStats(mask)[3][1:]
        found.extend((x,y,i) for x,y in centers)
    return np.asarray(found,float).reshape(-1,3)


def template(symbol,turn,mirror):
    b=symbol['body']
    center=np.array([(b['minX']+b['maxX'])/2,(b['minY']+b['maxY'])/2])
    pins=np.array([p[1:] for p in symbol['pins']],float)
    xy=pins[:,:2]-center
    dirs=pins[:,2]/90
    if mirror:
        xy[:,0]*=-1
        dirs=2-dirs
    for _ in range(turn):
        xy=np.column_stack((-xy[:,1],xy[:,0]))
    xy[:,1]*=-1
    size=np.array([b['maxX']-b['minX'],b['maxY']-b['minY']])
    return xy,(dirs+turn)%4,size[::-1] if turn%2 else size


def register(symbol,mark,rotation,points,nc=()):
    """Vote on pose from observed contacts. Compare against distinct rival poses."""
    center=np.asarray(mark['center'],float)
    size=np.asarray(mark['size'],float)
    if len(symbol['pins'])<2 or min(size)<=0:return None
    local=points[(abs(points[:,:2]-center)<size*.94+16).all(1)]
    if len(local)<2:return None
    candidates=[]
    for mirror in ([False,True] if len(symbol['pins'])>2 else [False]):
        for turn in range(4):
            xy,dirs,span=template(symbol,turn,mirror)
            if min(span)<=0:continue
            nominal=max(size)/max(span)
            radius=max(4,min(size)*.25)
            if len(xy)==2:radius=max(radius,max(size)*.27)
            # Only pair points with matching outward directions.
            pi,oi=np.where(dirs[:,None]==local[:,2])
            if not len(pi):continue
            best=None
            for scale in nominal*np.linspace(.68,1.32,33):
                offsets=xy*scale
                proposals=local[oi,:2]-offsets[pi]
                proposals=proposals[(abs(proposals-center)<=radius).all(1)]
                if not len(proposals):continue
                cells,counts=np.unique(np.rint(proposals/2),axis=0,return_counts=True)
                for cell in cells[np.argsort(-counts)[:3]]:
                    anchor=cell*2
                    delta=local[oi,:2]-offsets[pi]-anchor
                    tol=max(2,min(5,scale*1.9))
                    near=np.linalg.norm(delta,axis=1)<=tol+1
                    if not near.any():continue
                    anchor=anchor+np.median(delta[near],axis=0)
                    dist=np.linalg.norm(local[oi,:2]-offsets[pi]-anchor,axis=1)
                    used=set();hits={}
                    for j in np.argsort(dist):
                        if dist[j]>tol:break
                        if oi[j] in used or pi[j] in hits:continue
                        hits[pi[j]]=float(dist[j])
                        used.add(oi[j])
                    if len(hits)<max(2,len(xy)*.6):continue
                    contradictions=sum(str(symbol['pins'][i][0]) in nc for i in hits)
                    score=((len(hits)-2*contradictions)/len(xy)-.12*np.mean(list(hits.values()))/tol
                           -.1*np.linalg.norm(anchor-center)/radius-.08*abs(scale/nominal-1))
                    if best is None or score>best['score']:
                        best=dict(score=float(score),center=anchor.round().astype(int).tolist(),
                                  scale=float(scale),rotation=turn*90,mirror=mirror,
                                  pins={str(pin[0]):[float(x),float(y),int(d)*90,i in hits]
                                        for i,(pin,(x,y),d) in enumerate(zip(symbol['pins'],offsets+anchor,dirs))})
            if best:candidates.append(best)
    if not candidates:return None
    top=max(x['score'] for x in candidates)
    rivals=[x for x in candidates if top-x['score']<.075]
    # Never infer polarity or a reflection from a symmetric outline.
    pick=min(rivals,key=lambda x:(x['mirror'],x['rotation']!=rotation,-x['score']))
    pick['ambiguous']=len(rivals)>1
    pick['accepted']=bool(pick['score']>=.65 and (len(rivals)==1 or
        (not pick['mirror'] and pick['rotation']==rotation)))
    return pick


def align_image(im,parts,marks,library,issues):
    points=contacts(im)
    if not len(points):
        issues.append('符号几何未找到彩色引脚与导线交界，保留原识别结果')
        return
    accepted=matched=total=0
    ambiguous=[]
    for mark in marks:
        ref=mark.get('ref')
        if ref not in parts or not mark.get('size'):continue
        item=parts[ref]
        record=library.get(item['device'])
        if not record:continue
        symbol,order=record
        nc={k for k,n in zip(order,item['nets']) if n.startswith('NC_')}
        pose=register(symbol,mark,item['rotation'],points,nc)
        if not pose or not pose['accepted']:
            issues.append(f'{ref} 几何证据不足或朝向有歧义，保留原结果')
            continue
        if pose['ambiguous']:ambiguous.append(ref)
        mark['alignment']=pose
        if pose['rotation']!=item['rotation'] or pose['mirror']:
            issues.append(f"{ref} 几何建议已应用，旋转 {pose['rotation']}°，镜像 {pose['mirror']}，请核对脚序")
        item.update(center=pose['center'],rotation=pose['rotation'])
        if pose['mirror']:item['mirror']=True
        accepted+=1
        for k,(_,_,_,hit) in pose['pins'].items():
            if k not in nc:
                matched+=int(hit)
                total+=1
    if ambiguous:issues.append('对称或近似符号沿用原脚序，请核对 '+', '.join(ambiguous))
    issues.insert(0,f'符号几何对齐 {accepted} 个，非占位引脚交界支持 {matched}/{total}，不代表网络名称已验证')
