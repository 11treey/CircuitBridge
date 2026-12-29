from bridge import audit,Path,json
from copy import deepcopy
cases = [
 ('555','U1.2 U1.6 C1.1','U1.2 U1.6', '漏连'),
 ('typec','J1.A5 R1.1,J1.B5 R2.1','J1.A5 R2.1,J1.B5 R1.1','多连'),
 ('stm32','U1.7 R1.1 C1.1','C1.1 R1.1 U1.7','value')]
def nets(s):
    return {str(i):dict(hyperGraph='('+','.join(t.split())+')') for i,t in enumerate(s.split(','))}
def run():
    for name,x,y,key in cases:
        a=dict(components={p.split('.')[0]:{} for p in x.replace(',',' ').split()},nets=nets(x))
        b=deepcopy(a)
        b['nets']=nets(y)
        if name=='stm32':
            a['components']['R1']['value']='10k'
            b['components']['R1']['value']='1k'
        for suffix,data in [('ref',a),('bad',b)]:
            Path(name+'-'+suffix+'.json').write_text(json.dumps(data,indent=2))
        issues=audit(a,b)
        assert any(key in s for s in issues) and not audit(a,a)
        print(name,issues)
    b['components']=a['components']
    assert not audit(a,b)
    b['nets']=nets('R1.1 U1.7,R1.1 C1.1')
    try: audit(a,b)
    except ValueError: return
    raise AssertionError
if __name__=='__main__':run()
