from engine import *
from pathlib import Path
import time,sys
for name in sys.argv[1:] or ['timer']:
    im=Image.open(name+'.png').convert('RGB')
    reference=local(im,{'timer':'OCR','pinlist':'Pins'}[name])
    report={'sample':name,'date':time.strftime('%Y-%m-%d')}
    t=time.monotonic()
    try:
        p=vision(im,report)
        report['seconds']=round(time.monotonic()-t,2)
        report['parts']=p
        report['correct']=[k for k,v in reference.items() if k in p and all(p[k][f]==v[f] for f in ['nets','device'])]
        report['passed']=set(report['correct'])==set(reference)==set(p)
        print(name,report['passed'],report['correct'],report['usage'],flush=True)
    except urllib.error.HTTPError as e:
        print('HTTP',e.code);sys.exit(1)
    except ValueError as e:
        print(str(e)[:160]);sys.exit(1)
    Path(name+'.deepseek.json').write_text(json.dumps(report,indent=2))
    if not report['passed']:sys.exit(1)
