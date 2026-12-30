"""Local visual evidence. Only read model bytes from the supplied archive."""
import ast,os,zipfile,re
from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image

@lru_cache(1)
def detector():
    import onnxruntime as ort
    source=os.getenv('CB_DETECTOR')
    if not source:
        source=next((Path.home()/s/'最终作品.zip' for s in ('桌面','Desktop')
                     if (Path.home()/s/'最终作品.zip').is_file()),None)
    if not source:raise FileNotFoundError('未配置 CB_DETECTOR')
    if str(source).lower().endswith('.zip'):
        with zipfile.ZipFile(source) as archive:
            source=archive.read('models/pcb_det_stage8.onnx')
    opt=ort.SessionOptions()
    opt.intra_op_num_threads=3
    model=ort.InferenceSession(source,opt,providers=['CPUExecutionProvider'])
    return model,ast.literal_eval(model.get_modelmeta().custom_metadata_map['names'])

def detect(im):
    model,names=detector()
    size=model.get_inputs()[0].shape[-1]
    ratio=size/max(im.size)
    w,h=[round(i*ratio) for i in im.size]
    dx,dy=(size-w)//2,(size-h)//2
    canvas=Image.new('RGB',(size,size),(114,114,114))
    canvas.paste(im.resize((w,h)),(dx,dy))
    x=np.asarray(canvas,dtype=np.float32).transpose(2,0,1)[None]/255
    pred=model.run(None,{model.get_inputs()[0].name:x})[0][0].T
    pred=pred[pred[:,4:].max(1)>.35]
    if not len(pred):return []
    scores=pred[:,4:].max(1)
    classes=pred[:,4:].argmax(1)
    xy=pred[:,:4].copy()
    xy[:,:2]-=[dx,dy]
    xy/=ratio
    corners=xy.copy()
    corners[:,:2]-=xy[:,2:]/2
    out=[]
    for i in np.asarray(cv.dnn.NMSBoxes(corners.tolist(),scores.tolist(),.35,.45)).flatten():
        u,v,w,h=map(round,xy[i].tolist())
        if 0<=u<im.width and 0<=v<im.height and w>0 and h>0:
            out.append(dict(kind=names[int(classes[i])],center=[u,v],size=[w,h],score=round(float(scores[i]),3)))
    return out

types={'R':{'r'},'C':{'c'},'D':{'d'},'LED':{'led'},'Q':{'bjt','mosfet'},
       'U':{'box'},'USB':{'connector','box'},'CARD':{'connector','box'},
       'P':{'connector','box'},'BOOT':{'switch'},'RST':{'switch'}}

def align(data,boxes):
    matches={}
    issues=data.setdefault('uncertain',[])
    # A model can compress or translate a complete row. Match by order only
    # when both observations form one horizontal bank of equal cardinality.
    bank=[i for i,b in enumerate(boxes) if b['kind']=='r' and b['score']>=.6 and b['size'][1]>b['size'][0]]
    refs=[r for r in data['parts'] if re.fullmatch('R[0-9]+',r)]
    if len(bank)==len(refs)>=3:
        bank.sort(key=lambda i:boxes[i]['center'][0])
        refs.sort(key=lambda r:data['parts'][r]['center'][0])
        src=np.array([data['parts'][r]['center'] for r in refs])
        dst=np.array([boxes[i]['center'] for i in bank])
        height=np.median([boxes[i]['size'][1] for i in bank])
        if (np.ptp(src[:,1])<height*.45 and np.ptp(dst[:,1])<height*.3
                and np.max(abs(src[:,1]-dst[:,1]))<height
                and min(np.diff(src[:,0]))>4 and min(np.diff(dst[:,0]))>4
                and abs(src[:,0].mean()-dst[:,0].mean())<np.ptp(dst[:,0])*.5):
            matches=dict(zip(bank,([r] for r in refs)))
    for ref,item in data['parts'].items():
        if ref in refs and matches and any(ref in names for names in matches.values()):continue
        kinds=types.get(re.sub(r'\d+$','',ref),set())
        x,y=item['center']
        nearby=sorted((float(np.hypot(x-u,y-v)),i) for i,b in enumerate(boxes)
                      for u,v in [b['center']] if b['kind'] in kinds and b['score']>=.55)
        if not nearby:continue
        dist,i=nearby[0]
        b=boxes[i]
        if dist>max(10,max(b['size'])*.45):continue
        if len(nearby)>1 and nearby[1][0]<dist*1.5+3:
            issues.append(ref+' 邻近多个符号，保留模型坐标')
            continue
        matches.setdefault(i,[]).append(ref)
    for i,refs in matches.items():
        if len(refs)>1:
            issues.append(','.join(refs)+' 竞争同一检测框，需核对位号')
            continue
        b=boxes[i]
        b['ref']=refs[0]
        item=data['parts'][refs[0]]
        b['original']=item['center']
        item['center']=b['center']
        w,h=b['size']
        if b['kind']=='r' and max(w,h)>1.35*min(w,h):
            if (h>w)!=(item['rotation'] in (90,270)):
                issues.append(refs[0]+' 朝向与检测框不符，请核对')
    data['evidence']=boxes
    return data

def check_columns(im,box,data):
    """Verify vertical pulls on the TF-15x15 left-hand 1..8 signal bank."""
    x0,y0,_,_=box
    rgb=np.asarray(im.crop(box).convert('RGB'),dtype=np.int16)
    r,g,b=rgb.transpose(2,0,1)
    green=((g-r>45)&(g-b>45)).astype('uint8')
    red=((r-g>80)&(r-b>80)).astype('uint8')
    dots=cv.connectedComponentsWithStats(cv.morphologyEx(red,cv.MORPH_OPEN,np.ones((5,5),'uint8')))[3][1:]
    tracks=cv.morphologyEx(green,cv.MORPH_CLOSE,np.ones((1,12),'uint8'))
    tracks=cv.morphologyEx(tracks,cv.MORPH_OPEN,np.ones((1,45),'uint8'))
    lines=cv.connectedComponentsWithStats(tracks)[2][1:]
    cards=[o for o in data['parts'].values() if o.get('device','').lower()=='tf-15x15' and o.get('rotation')==0]
    if len(cards)!=1:return
    pins=cards[0]['nets']
    if not isinstance(pins,dict):return
    cx=cards[0]['center'][0]-x0
    groups={}
    for x,y,w,h,_ in lines.tolist():
        if x+w<cx and h<=6:
            groups.setdefault(round((x+w)/10),[]).append((y+h//2,x+w))
    banks=[sorted(v) for v in groups.values() if len(v)==8]
    if len(banks)!=1:return
    bank=banks[0]
    gaps=np.diff([y for y,_ in bank])
    if min(gaps)<8 or max(gaps)>1.15*min(gaps):return
    for det in data['evidence']:
        if det['kind']!='r' or not det.get('ref') or det['size'][1]<=det['size'][0]:continue
        ref=det['ref']
        x,y=det['center'][0]-x0,det['center'][1]-y0
        hits=[]
        for u,v in dots:
            if abs(u-x)>4 or v<=y+det['size'][1]/2:continue
            col=int(round(u))
            top=y+det['size'][1]//2
            for k,(line,end) in enumerate(bank,1):
                if abs(v-line)>4 or end-col<12:continue
                # Exclude the symbol's red lead and the red junction itself.
                if line-top<22 or col<3 or line<3:continue
                if green[top+10:line-5,col-3:col+4].any(1).mean()<.8:continue
                if green[line-3:line+4,col+5:end-2].any(0).mean()<.8:continue
                hits.append((k,col,line))
        if len(hits)!=1:continue
        k,col,line=hits[0]
        net=pins.get(str(k))
        nets=data['parts'][ref]['nets']
        if not net or not isinstance(nets,list) or len(nets)!=2:continue
        det['junction']=[col+x0,line+y0]
        det['pin']=k
        det['net']=net
        if net not in nets:
            data['uncertain'].append(f'{ref} 像素连线指向卡座 {k} 脚 {net}，与模型 {nets} 冲突，暂不生成')
            del data['parts'][ref]
        elif nets.count(net)==1:
            data['parts'][ref]['rotation']=270 if nets[1]==net else 90

def fuse(im,box,data):
    from copy import deepcopy
    result=deepcopy(data)
    result['raw_parts']=deepcopy(data['parts'])
    boxes=detect(im.crop(box))
    for d in boxes:
        d['center']=[d['center'][i]+box[i] for i in range(2)]
    align(result,boxes)
    check_columns(im,box,result)
    return result
