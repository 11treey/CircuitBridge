import json, re, sys
from pathlib import Path
from itertools import combinations

def pairs(data):
    seen, result = set(), set()
    for net in data["nets"].values():
        raw = net["hyperGraph"]
        pins = re.findall(r"[^(),\s]+", raw) if isinstance(raw,str) else raw
        if not pins:
            raise ValueError("空网络")
        for pin in pins:
            if not re.fullmatch(r".+\.[^.\s]+", pin) or pin.rsplit(".",1)[0] not in data["components"]:
                raise ValueError("需确认位号和引脚 "+pin)
            if pin in seen:
                raise ValueError("重复引脚 "+pin)
            seen.add(pin)
        result.update(combinations(sorted(pins),2))
    if not result:
        raise ValueError("缺少可核验连接")
    return result,seen

def audit(a,b):
    x,p = pairs(a)
    y,q = pairs(b)
    errors = []
    for label,items in [('缺失引脚',p-q),('新增引脚',q-p),('漏连',x-y),('多连',y-x)]:
        for item in sorted(items):
            errors.append(label+'  '+(item if isinstance(item,str) else ' — '.join(item)))
    ac,bc = a['components'],b['components']
    for ref in sorted(ac.keys() | bc.keys()):
        if ref not in ac or ref not in bc:
            errors.append(('缺少' if ref in ac else '新增')+'元件 '+ref)
            continue
        for key in ['type','Name','value']:
            u,v = ac[ref].get(key),bc[ref].get(key)
            if u!=v:
                errors.append(f'{ref} {key}  {u} → {v}')
    return errors

if __name__=='__main__':
    if len(sys.argv)!=3:
        sys.exit('python bridge.py reference.json candidate.json')
    errors=audit(*(json.loads(Path(f).read_text(encoding='utf-8-sig')) for f in sys.argv[1:]))
    print(json.dumps(dict(consistent=not errors,issues=errors),ensure_ascii=False,indent=2))
    sys.exit(int(bool(errors)))
