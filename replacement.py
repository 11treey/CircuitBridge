"""Manual pin review for an exact supplier selection, including rejected parts."""
import re
from matcher import catalog
from jlc_live import inspect_devices


def definition(item):
    return catalog.get(item.get('device')) or item.get('library') or {}


def candidate(row):
    code=row.get('supplierId')
    if not re.fullmatch('C[0-9]+',code or ''):
        raise ValueError('候选缺少立创料号，请选择其他候选')
    rows=inspect_devices([(code,row['name'])],lambda _:None).get(code) or []
    matches=[x for x in rows if x.get('id')==code and x.get('name')==row['name']
             and x.get('pkg') and x['pkg']==row.get('footprintName')]
    if len(matches)!=1:raise ValueError('官方型号和封装无法唯一核实，请重新查询')
    return make_entry(matches[0])


def make_entry(symbol):
    code=symbol['id']
    pairs=symbol.get('pins') or []
    pins=dict(pairs)
    if not pins or len(pins)!=len(pairs) or not all(str(k).strip() for k in pins):
        raise ValueError('官方引脚缺失或重复，无法建立唯一映射')
    if code in catalog:
        entry=catalog[code]
        if (symbol['name'],symbol['pkg'],pins)!=(entry['name'],entry['package'],entry['pins']):
            raise ValueError('官方符号与本地记录不一致，请复核库版本')
        return code,entry
    order=sorted(pins,key=lambda k:(0,int(k)) if k.isdigit() else (1,k))
    return code,dict(name=symbol['name'],package=symbol['pkg'],pins={k:pins[k] for k in order})


def old_mapping(source):
    nets=source.get('nets',{})
    if isinstance(nets,dict):return nets
    if not isinstance(nets,list):return {}
    ids=definition(source).get('pins') or [str(i+1) for i in range(len(nets))]
    return dict(zip(ids,nets))


def update_part(parts,ref,source,code,entry,nets):
    from engine import validate
    if not all(nets.get(k,'').strip() for k in entry['pins']):
        raise ValueError('请填写每个物理脚号对应的网络')
    obj=dict(device=code,center=source['center'],rotation=source.get('rotation',0),
             nets=[nets[k].strip() for k in entry['pins']])
    if source.get('mirror'):obj['mirror']=True
    if code not in catalog:obj['library']=entry
    if entry.get('value'):obj['value']=entry['value']
    data={k:{a:b for a,b in v.items() if a!='wires'} for k,v in parts.items()}
    data[ref]=obj
    return validate(data)
