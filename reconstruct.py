from matcher import catalog
from replacement import definition
from PIL import Image,ImageDraw
import numpy as np
from pathlib import Path
import json,subprocess,sys,uuid

def demo():
    im=Image.new('L',(820,240),255)
    d=ImageDraw.Draw(im)
    d.line((50,120,770,120),0,4)
    for x in [200,620]:
        d.rectangle((x-50,95,x+50,145),255,0,4)
    d.rectangle((400,85,420,155),255)
    for x in [400,420]: d.line((x,85,x,155),0,4)
    return im

def groups(mask):
    return np.flatnonzero(np.diff(np.r_[0,mask,0])).reshape(-1,2)

def parse(im):
    a=np.asarray(im.convert('L'))<128
    y=int(a.sum(1).argmax())
    h=a.sum(0)
    nz=np.where(h)[0]
    left,right=nz[0],nz[-1]
    w=np.median(h[left:right][h[left:right]>0])
    blocks=groups(h>1.5*w)
    parts=[]
    i=0
    while i<len(blocks):
        l,r=blocks[i]
        if r-l>5*w:
            if not (a[:,l:r].all(1).sum()>=w and not a[y,(l+r)//2]):
                raise ValueError('非矩形电阻')
            kind='R'
        else:
            i+=1
            if i>=len(blocks): raise ValueError('缺少另一极板')
            j,r=blocks[i]
            if not 0<j-blocks[i-1,1]<12*w or a[y,(l+r)//2]:
                raise ValueError('无法确认极板')
            kind='C'
        if not a[y,left:l].all() or l-left<2*w: raise ValueError('导线不连续')
        parts.append(kind)
        left=r
        i+=1
    if not 1<=len(parts)<=7 or not a[y,left:right+1].all() or right-left<2*w:
        raise ValueError('仅支持带两端引线的单行串联图')
    return ''.join(parts)

def cli(*args):
    p=subprocess.run(['lceda-pro',*args],capture_output=True,timeout=90)
    res=json.loads(p.stdout or p.stderr)
    if not res['ok']: raise RuntimeError(res)
    return res['value']

def invoke(s,code):
    return cli('invoke','--session',s,'--code',code)

def open_session(*args):
    return cli('open','--mode','offline',*args)['sessionId']

def verify(parts,result):
    comps=json.loads(result[2])['components']
    actual={c['props']['Designator']:{p['number']:p['net'] for p in c['pinInfoMap'].values()} for c in comps.values()}
    if isinstance(parts,dict):
        expected={ref:dict(zip(definition(item)['pins'],item['nets'])) if definition(item) else {str(i):n for i,n in enumerate(item['nets'],1)} for ref,item in parts.items()}
        if actual!=expected or len(comps)!=len(parts): raise ValueError((expected,actual))
        for c in comps.values():
            props=c['props']
            ref=props['Designator']
            if parts[ref].get('library') and props.get('Supplier Part')!=parts[ref]['device']:
                raise ValueError('替换料号回读不符 '+ref)
            val=parts[ref].get('value')
            if val and props.get('Manufacturer Part' if ref.startswith('U') else 'Value')!=val:
                raise ValueError('value mismatch '+ref)
        print('PASS',actual)
        return
    nets=['IN']+['CB'+str(i) for i in range(1,len(parts))]+['OUT']
    expected={k+str(parts[:i+1].count(k)):{'1':nets[i],'2':nets[i+1]} for i,k in enumerate(parts)}
    if actual!=expected or len(comps)!=len(parts) or result[1]!=len(nets):
        raise ValueError((expected,actual))
    print('PASS',actual)


def verify_layout(parts,plan,positions):
    occupied={}
    for ref,item in parts.items():
        expected=[*plan[ref]['point'],item.get('rotation',0)]
        if positions.get(ref)!=expected:
            raise ValueError(f'{ref} 位置或角度回读不符 {expected} / {positions.get(ref)}')
        if 'bounds' not in plan[ref]:continue  # Existing routed drawings retain their own grid.
        x,y,_=positions[ref]
        l,b,r,t=[v+(x,y)[i%2] for i,v in enumerate(plan[ref]['bounds'])]
        if l<20 or b<20 or r>1150 or t>805 or (r>450 and b<205):
            raise ValueError(f'{ref} 越界或进入标题栏')
        for other,(u,v,w,h) in occupied.items():
            if l<w and r>u and b<h and t>v:raise ValueError(f'{ref} 与 {other} 重叠')
        occupied[ref]=(l,b,r,t)

def build(parts):
    lib={}
    if isinstance(parts,dict):
        for o in parts.values():
            entry=definition(o)
            if entry:
                lib[o['device']]=dict(entry,order=list(entry['pins']))
    name='CB_'+uuid.uuid4().hex[:8]
    s=open_session()
    try:
        uid=invoke(s,f'return await eda.dmt_Project.createProject("{name}",undefined,undefined,undefined,undefined,undefined,"eprj3")')
        if not uid: raise RuntimeError('创建失败')
    finally: cli('session','close','--session',s)
    path=Path.home()/'Documents/LCEDA-Pro/projects'/name/(name+'.eprj3')
    print(path,flush=True)
    if not path.exists():raise FileNotFoundError(path)
    s=cli('open','--mode','half_offline' if lib else 'offline','--path',str(path))['sessionId']
    page='let p=(await eda.dmt_Schematic.getAllSchematicsInfo())?.[0]?.page?.[0];return p?await eda.dmt_EditorControl.openDocument(p.uuid):false'
    try:
        for _ in range(10):
            if invoke(s,page): break
        else: raise RuntimeError("page")
        script='network.js' if isinstance(parts,dict) else 'place.js'
        code='const library='+json.dumps(lib)+';const parts='+json.dumps(parts)+';'+Path(__file__).with_name(script).read_text(encoding='utf8')
        plan=invoke(s,code)
        if not plan: raise RuntimeError('save')
    finally:cli('session','close','--session',s)
    s=cli('open','--mode','half_offline' if lib else 'offline','--path',str(path))['sessionId']
    try:
        for _ in range(10):
            if invoke(s,page): break
        else: raise RuntimeError("page")
        result=invoke(s,'const cs=await eda.sch_PrimitiveComponent.getAll();return [cs.map(c=>c.designator),(await eda.sch_PrimitiveWire.getAll()).length,await eda.sch_Netlist.getNetlist(),Object.fromEntries(cs.map(c=>[c.designator,[c.x,c.y,c.rotation]]))]')
        if isinstance(parts,dict):
            result.append(plan)
        path.with_suffix('.review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
        verify(parts,result)
        if isinstance(parts,dict):verify_layout(parts,plan,result[3])
        return path
    finally:cli('session','close','--session',s)
if __name__=='__main__':
    parts=parse(Image.open(sys.argv[1]))
    print(parts,flush=True)
    build(parts)




