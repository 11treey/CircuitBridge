"""Read-only symbol verification between transcription and draft creation."""
import re
import subprocess
from matcher import catalog, match, norm
from jlc_live import inspect_devices


def check_symbol(item, entry, symbol):
    pins = symbol.get('pins')
    if symbol.get('pkg') != entry['package'] or symbol.get('name') != entry['name']:
        raise ValueError(f"型号或封装不符 {symbol.get('name')} {symbol.get('pkg')}")
    if not pins:
        return False
    layout = dict(pins)
    if len(layout) != len(pins) or layout != entry['pins']:
        raise ValueError('官方脚号或脚名与本地器件定义不一致')
    labels = item.get('pin_names') or {}
    if not isinstance(labels, dict):
        raise ValueError('脚名表格式异常')
    for number, label in labels.items():
        if label and (number not in layout or norm(str(label)) != norm(layout[number])):
            raise ValueError(f'图片 {number} 脚 {label}，官方 {layout.get(number, "无此脚")}')
    nets = item.get('nets')
    if isinstance(nets, dict):
        # A pin name is usable only if it identifies exactly one physical pin.
        fixed = {}
        for key, net in nets.items():
            ids = [key] if key in layout else [k for k,v in layout.items() if v == key]
            if len(ids) != 1 or (ids[0] in fixed and fixed[ids[0]] != net):
                raise ValueError(f'脚号或脚名冲突 {key}')
            fixed[ids[0]] = net
        if set(fixed) != set(layout):
            raise ValueError('缺少脚号 '+','.join(sorted(set(layout)-set(fixed))))
        item['nets'] = fixed
    elif not isinstance(nets, list) or len(nets) != len(layout):
        raise ValueError(f'官方符号有 {len(layout)} 脚，请检查网络数量')
    return True


def reconcile(parts, issues, progress, geometry=None):
    queries, refs = {}, {}
    for ref, item in parts.items():
        raw = item['device']
        code, exact = match(ref,raw)
        if exact:
            queries[code] = catalog[code]['name']
            refs[ref] = (code, True)
        elif raw != ref and re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.()+ /-]{2,63}',raw):
            queries.setdefault(raw, '')
            refs[ref] = (raw, False)
        else:
            issues.append(f'{ref} CLI 缺少可检索型号，需人工复核')
    if not queries:
        return
    try:
        progress('正在连接嘉立创官方器件库…')
        results = inspect_devices(list(queries.items()), progress)
    except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        issues.insert(0,f'CLI 未完成核验，使用本地候选，请人工核对。{str(exc)[:180]}')
        return
    passed = blocked = 0
    for ref, (q, exact) in refs.items():
        rows = results.get(q)
        if not rows:
            reason = '查询失败' if rows is None else '未查到对应料号'
            issues.append(f'{ref} CLI {q} {reason}，未核验')
            continue
        if not exact:
            nets = parts[ref].get('nets')
            count = len(nets) if isinstance(nets,(dict,list)) else 0
            options = [f"{x.get('id')} {x.get('name')} {x.get('pkg')}" for x in rows
                       if count and len(x.get('pins') or []) == count]
            issues.append(f'{ref} CLI 仅供复核，脚数相同的候选：'+(' / '.join(options) or '无'))
            continue
        try:
            matches = [x for x in rows if x.get('id') == q]
            if len(matches) != 1:
                raise ValueError('料号无法唯一确认')
            if check_symbol(parts[ref],catalog[q],matches[0]):
                passed += 1
                if geometry is not None and matches[0].get('geometry'):
                    geometry[q]=(matches[0]['geometry'],list(catalog[q]['pins']))
            else:
                issues.append(f'{ref} CLI 缺失符号引脚，未核验')
        except ValueError as exc:
            blocked += 1
            issues.append(f'{ref} CLI {q} 已隔离，{exc}')
            del parts[ref]
    issues.insert(0,f'嘉立创 CLI 查询 {len(queries)} 种，符号结构通过 {passed} 个，冲突隔离 {blocked} 个。未验证实际接线。')
