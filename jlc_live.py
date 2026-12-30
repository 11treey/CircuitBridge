"""Live 嘉立创EDA library lookup through the installed desktop client."""
import json, subprocess

def _run(*args):
    p = subprocess.run(["lceda-pro", *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60)
    raw = (p.stdout or p.stderr).strip()
    result = json.loads(raw[raw.find("{"):])
    if not result.get("ok"):
        raise RuntimeError(result.get("error", result))
    return result

def search(query, limit=8):
    session = _run("open", "--mode", "half_offline")["value"]["sessionId"]
    code = ("const q=" + json.dumps(query, ensure_ascii=False) + ";"
            "const xs=await eda.lib_Device.search(q,undefined,undefined,undefined," + str(limit) + ");"
            "return xs.map(x=>({name:x.name,uuid:x.uuid,supplierId:x.supplierId,"
            "manufacturerId:x.manufacturerId,footprintName:x.footprintName,symbolName:x.symbolName,"
            "otherProperty:x.otherProperty}));")
    try:
        return _run("invoke", "--session", session, "--code", code)["value"]
    finally:
        try: _run("session", "close", "--session", session)
        except Exception: pass

if __name__ == "__main__":
    import sys
    print(json.dumps(search(" ".join(sys.argv[1:])), ensure_ascii=False, indent=2))
