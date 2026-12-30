"""Module-level schematic transcription, in original image coordinates."""
import json
from pathlib import Path
import cv2 as cv
import numpy as np
from PIL import Image
from engine import vision,review_result,catalog,match
from copy import deepcopy

def regions(im):
    rgb=np.asarray(im.convert('RGB'))
    dark=(rgb.max(2)<160).astype('uint8')
    boxes=[]
    for c in cv.findContours(dark,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)[0]:
        x,y,w,h=cv.boundingRect(c)
        if w<im.width*.09 or h<im.height*.09 or w*h>im.width*im.height*.65:continue
        if cv.contourArea(c)<.90*w*h:continue
        if np.count_nonzero(np.ptp(rgb[y:y+h,x:x+w],axis=2)>80)<80:continue
        boxes.append((x,y,x+w,y+h))
    boxes=sorted(boxes,key=lambda b:(b[1],b[0]))
    if not 2<=len(boxes)<=16:return [(0,0,*im.size)]
    return boxes

def scan(im,box):
    x,y,r,b=box
    pad=round(.035*im.height) if y>.04*im.height else 0
    y=max(0,y-pad)
    crop=im.crop((x,y,r,b))
    scale=max(1,min(4,1600/max(crop.size)))
    big=crop.resize(tuple(round(i*scale) for i in crop.size),Image.Resampling.LANCZOS)
    data=vision(big,partial=True,raw_region=True)
    for ref,part in list(data['parts'].items()):
        if not isinstance(part,dict) or not isinstance(part.get('center'),list) or len(part['center'])!=2 or not all(type(n) in (int,float) for n in part['center']):
            data.setdefault('uncertain',[]).append(f'{ref} 坐标缺失，暂不生成')
            del data['parts'][ref]
            continue
        u,v=part['center']
        if not (0<=u<big.width and 0<=v<big.height):
            data.setdefault('uncertain',[]).append(f'{ref} 坐标超出分区')
            del data['parts'][ref]
            continue
        part['center']=[x+round(u/scale),y+round(v/scale)]
    try:
        from evidence import fuse
        return fuse(im,box,data)
    except Exception as exc:
        data.setdefault('uncertain',[]).append(f'CV 不可用，仅使用模型结果，请复核。{exc}')
        return data

def merge(rows, progress=None, im=None):
    parts={};issues=[];seen=set()
    for i,row in enumerate(rows,1):
        issues.extend(f'区域 {i}  {s}' for s in row.get('uncertain',[]))
        for ref,item in row['parts'].items():
            if ref in seen:
                parts.pop(ref,None)
                issues.append(f'区域 {i}  重复位号 {ref}，已隔离')
                continue
            seen.add(ref)
            item=deepcopy(item)
            try:
                raw=item['device'].removesuffix('模组').strip()
                item['device']=raw
                code,exact=match(ref,raw)
                nets=item['nets']
                if exact and isinstance(nets,dict):
                    pins=catalog[code]['pins']
                    for key in set(nets)-set(pins):
                        ids=[k for k,v in pins.items() if v==key]
                        if len(ids)==1 and ids[0] in nets and nets[ids[0]]==nets[key]:
                            del nets[key]
                    for pin,value in nets.items():
                        if value is None:
                            nets[pin]=f'NC_{ref}_{pin}'
                            issues.append(f'{ref}.{pin} 疑似未连接，草稿采用独立占位网络，请核实并在 EDA 设置未连接标记')
            except (KeyError,AttributeError,TypeError):
                issues.append(f'{ref} 数据不完整')
                continue
            parts[ref]=item
    geometry={}
    if progress is not None:
        from cli_review import reconcile
        reconcile(parts,issues,progress,geometry)
    valid,issues=review_result(dict(parts=parts,uncertain=issues))
    evidence=[b for row in rows for b in row.get('evidence',[])]
    if im is not None and geometry and evidence:
        from geometry import align_image
        progress('正在对齐官方符号与原图导线…')
        align_image(im,valid,evidence,geometry,issues)
    if evidence:
        issues.insert(0,f"CV 确认位置 {sum('ref' in b for b in evidence)} 个，追踪连接点 {sum('junction' in b for b in evidence)} 个")
        issues.extend(f"{b['ref']} → 卡座 {b['pin']} 脚 {b['net']}，连接点 {b['junction']}" for b in evidence if 'junction' in b)
    return valid,issues

def display_evidence(row,valid=None):
    marks=list(row.get('evidence',[]))
    known={m.get('ref') for m in marks}
    for ref,item in row['parts'].items():
        point=item.get('center') if isinstance(item,dict) else None
        if ref not in known and isinstance(point,list) and len(point)==2 and all(type(x) in (int,float) for x in point):
            marks.append(dict(ref=ref,center=point))
    if valid is not None:
        for mark in marks:
            ref=mark.get('ref')
            if ref in row['parts'] and ref not in valid:
                mark['pending']=row['parts'][ref]
    return marks

def analyze(im,boxes,progress=lambda s:None,folder=None,with_evidence=False):
    rows=[]
    for i,box in enumerate(boxes,1):
        progress(f'分区识别 · CV + 大模型 {i}/{len(boxes)}')
        try:row=scan(im,box)
        except Exception as e:row=dict(parts={},uncertain=[str(e)])
        rows.append(row)
        if folder: (folder/f'{i}.json').write_text(json.dumps(row,ensure_ascii=False,indent=2),encoding='utf8')
    result=merge(rows,progress,im)
    if with_evidence:return (*result,[display_evidence(row,result[0]) for row in rows])
    return result

def whole(im,progress,with_evidence=False):
    row=vision(im,partial=True,raw_region=True)
    result=merge([row],progress)
    if with_evidence:return (*result,[display_evidence(row,result[0])])
    return result

if __name__=='__main__':
    import sys
    im=Image.open(sys.argv[1]).convert('RGB')
    folder=Path(sys.argv[2]);folder.mkdir(exist_ok=True)
    boxes=regions(im)
    print(boxes,flush=True)
    parts,issues=analyze(im,boxes,print,folder)
    print(len(parts),len(issues))
