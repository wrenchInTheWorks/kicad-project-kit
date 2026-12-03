# JLCPCB parts search (runs on the Mac). Usage: python3 jlc_search.py <out.json> "<keyword>" ["<keyword>" ...]
# Results keep componentLibraryType: base = Basic, expand = Extended.
import json, subprocess, sys
def jlc(k, n=25):
    cmd=["curl","-s","--max-time","20","-A","Mozilla/5.0","-H","Content-Type: application/json","-X","POST","-d",json.dumps({"keyword":k,"currentPage":1,"pageSize":n}),
         "https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList"]
    d=json.loads(subprocess.run(cmd,capture_output=True,check=True).stdout)
    return ((d.get("data") or {}).get("componentPageInfo") or {}).get("list") or []
out={}
for k in sys.argv[2:]:
    out[k]=[{x:c.get(x) for x in ["componentCode","componentModelEn","componentBrandEn","componentSpecificationEn","describe","componentLibraryType","preferredComponentFlag","stockCount","componentPrices"]} for c in jlc(k)]
json.dump(out,open(sys.argv[1],"w"),indent=1,ensure_ascii=False); print("ok",len(out))
