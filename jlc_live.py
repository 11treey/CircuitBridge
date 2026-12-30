"""Live 嘉立创EDA library lookup through the installed desktop client."""
import json, subprocess
import time

def _run(*args):
    p = subprocess.run(["lceda-pro", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60)
    raw = (p.stdout or p.stderr).strip()
    result = json.loads(raw[raw.find("{"):])
    if not result.get("ok"):
        raise RuntimeError(result.get("error", result))
    return result

from contextlib import contextmanager

@contextmanager
def library_session():
    session = _run("open", "--mode", "half_offline", "--headless")["value"]["sessionId"]
    try:
        yield session
    finally:
        try: _run("session", "close", "--session", session, "--destroy")
        except Exception: pass

def invoke(session, code):
    for attempt in range(8):
        try:
            return _run("invoke", "--session", session, "--code", code)["value"]
        except RuntimeError as exc:
            if "DOCUMENT_NOT_READY" not in str(exc) or attempt == 7: raise
            time.sleep(1)

def inspect_devices(queries, progress):
    # Keep image data and net names out of library requests.
    results = {}
    with library_session() as session:
        for i in range(0, len(queries), 4):
            batch = queries[i:i+4]
            progress(f"嘉立创 CLI 核对符号与封装 {i+len(batch)}/{len(queries)}")
            code = 'const batch='+json.dumps(batch)+';'+"""
            return await Promise.all(batch.map(async ([q,alias])=>{
              try {
                let xs=await eda.lib_Device.search(q);
                if(alias && !xs.some(x=>x.supplierId===q)) xs=await eda.lib_Device.search(alias);
                if(alias) xs=xs.filter(x=>x.supplierId===q);
                return await Promise.all(xs.slice(0,3).map(async x=>{
                  const g=await eda.lib_Symbol.getGeometry(x.symbolUuid,x.symbol?.libraryUuid||x.libraryUuid);
                  return {id:x.supplierId,name:x.name,pkg:x.footprintName,
                    geometry:g && {body:g.bodyBBox,full:g.fullBBox,
                      pins:g.pins.map(p=>[String(p.pinNumber),p.x,p.y,p.rotation])},
                    pins:g?.pins.map(p=>[String(p.pinNumber),String(p.pinName)])};
                }));
              } catch(e) {
                if(e.code==="DOCUMENT_NOT_READY") throw e;
                return null;
              }
            }))
            """
            results.update((q, rows) for (q,_), rows in zip(batch,invoke(session,code),strict=True))
    return results

def search(query, limit=8):
    code = ("const q=" + json.dumps(query, ensure_ascii=False) + ";"
            "const xs=await eda.lib_Device.search(q,undefined,undefined,undefined," + str(limit) + ");"
            "return xs.map(x=>({name:x.name,uuid:x.uuid,supplierId:x.supplierId,"
            "manufacturerId:x.manufacturerId,footprintName:x.footprintName,symbolName:x.symbolName,"
            "otherProperty:x.otherProperty}));")
    with library_session() as session:
        return invoke(session,code)

if __name__ == "__main__":
    import sys
    print(json.dumps(search(" ".join(sys.argv[1:])), ensure_ascii=False, indent=2))
