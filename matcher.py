import re,json
import numpy as np
from pathlib import Path
root=Path(__file__).parent
catalog=json.loads((root/'catalog.json').read_text(encoding='utf8'))
def norm(s):
    return re.sub(r'\s+','',s.upper()).replace('Μ','U').replace('Ω','').replace('OHM','')
def aliases(code):
    o=catalog[code]
    return {norm(x) for x in (code,o['name'],o['value']) if x}
def tokens(s):
    s='^'+norm(s)+'$'
    return {s[i:i+n] for n in (1,2,3) for i in range(len(s)-n+1)}
def train():
    examples=[]
    for i,code in enumerate(catalog):
        for alias in sorted(aliases(code)):
            for s in sorted({alias,alias.replace('-',''),alias.replace('0','O'),alias.replace('1','I')}):
                examples.append((tokens(s),i))
    vocab=sorted(set.union(*(t for t,_ in examples)))
    X=np.array([[k in t for k in vocab] for t,_ in examples],float)
    X/=np.linalg.norm(X,axis=1,keepdims=True)
    Y=np.eye(len(catalog))[[i for _,i in examples]]
    W=X.T@np.linalg.solve(X@X.T+.08*np.eye(len(X)),Y)
    np.savez(root/'matcher.npz',words=vocab,weights=W,classes=list(catalog))
    print(len(examples),'examples',len(catalog),'classes')
def match(ref,text):
    kind=re.sub('[0-9]+$','',ref)
    if kind in ('BOOT','RST'):kind='SW'
    with np.load(root/'matcher.npz') as model:
        features=tokens(text)
        scores=np.array([k in features for k in model['words'].tolist()],float)@model['weights']
        ranked=[str(model['classes'][i]) for i in np.argsort(-scores) if catalog[str(model['classes'][i])]['kind']==kind]
    exact=[c for c in ranked if norm(text) in aliases(c)]
    if len(exact)==1:return exact[0],True
    return (ranked[0],False) if ranked and len(norm(text))>=5 else (None,False)
if __name__=='__main__':train()
