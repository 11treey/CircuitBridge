"""Optional independent image review using a configured vision endpoint."""
import json,os,base64,sys,urllib.request
from pathlib import Path

def compare(parts,response):
    got=json.loads(response['choices'][0]['message']['content'])
    expected={ref:{k:item[k] for k in ('value','nets')} for ref,item in parts.items()}
    if got!=expected: raise ValueError('模型与 OCR 结果有差异，请人工复核')

def review(path):
    url=os.environ['VISION_URL']
    if not url.startswith('https://'):raise ValueError('HTTPS required')
    prompt='Read schematic. Return JSON only keyed by designator with fields value (IC model or exact passive marking) and nets (array of labels in numbered pin order, left first for passives). No guessing.'
    image='data:image/png;base64,'+base64.b64encode(path.read_bytes()).decode()
    data={'model':os.environ['VISION_MODEL'],'messages':[{'role':'user','content':[{'type':'text','text':prompt},{'type':'image_url','image_url':{'url':image}}]}]}
    request=urllib.request.Request(url,json.dumps(data).encode(),{'Authorization':'Bearer '+os.environ['VISION_KEY'],'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=90) as res: response=json.load(res)
    path.with_suffix('.vision.json').write_text(json.dumps(response,indent=2))
    compare(json.loads(path.with_suffix('.graph.json').read_text()),response)
    print('MATCH')
if __name__=='__main__':review(Path(sys.argv[1]))
