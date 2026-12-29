from matcher import catalog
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
        expected={ref:dict(zip(catalog[item['device']]['pins'],item['nets'])) if item.get('device') in catalog else {str(i):n for i,n in enumerate(item['nets'],1)} for ref,item in parts.items()}
        if actual!=expected or len(comps)!=len(parts): raise ValueError((expected,actual))
        for c in comps.values():
            props=c['props']
            ref=props['Designator']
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


def build(parts):
    lib={o['device']:catalog[o['device']] for o in parts.values() if o.get('device') in catalog} if isinstance(parts,dict) else {}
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
        if not invoke(s,code): raise RuntimeError('save')
    finally:cli('session','close','--session',s)
    s=cli('open','--mode','half_offline' if lib else 'offline','--path',str(path))['sessionId']
    try:
        for _ in range(10):
            if invoke(s,page): break
        else: raise RuntimeError("page")
        result=invoke(s,'return [(await eda.sch_PrimitiveComponent.getAll()).map(c=>c.designator),(await eda.sch_PrimitiveWire.getAll()).length,await eda.sch_Netlist.getNetlist()]')
        path.with_suffix('.review.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
        verify(parts,result)
        return path
    finally:cli('session','close','--session',s)
if __name__=='__main__':
    parts=parse(Image.open(sys.argv[1]))
    print(parts,flush=True)
    build(parts)




