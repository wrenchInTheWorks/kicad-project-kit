# Live part lookups (runs on the Mac). Usage: python3 lookup.py <out.json> <id> [<id> ...]
# An id starting with C + digits is treated as an LCSC number; anything else is searched as an MPN.
import json, re, subprocess, sys, time
UA = {"User-Agent": "Mozilla/5.0"}
def get(url, data=None):
    # curl uses the macOS certificate store; python.org builds often lack root certificates.
    cmd = ["curl", "-s", "--max-time", "20", "-A", UA["User-Agent"]]
    if data is not None:
        cmd += ["-H", "Content-Type: application/json", "-X", "POST", "-d", json.dumps(data)]
    out = subprocess.run(cmd + [url], capture_output=True, check=True).stdout
    return json.loads(out.decode("utf-8"))
def jlc(keyword, n=5):
    d = get("https://jlcpcb.com/api/overseas-pcb-order/v1/shoppingCart/smtGood/selectSmtComponentList",
            {"keyword": keyword, "currentPage": 1, "pageSize": n})
    out = []
    for c in ((d.get("data") or {}).get("componentPageInfo") or {}).get("list") or []:
        out.append({k: c.get(k) for k in ["componentCode", "componentModelEn", "componentBrandEn", "componentSpecificationEn",
                    "describe", "componentLibraryType", "preferredComponentFlag", "stockCount", "componentPrices", "dataManualUrl"]})
    return out
def lcsc(code):
    r = (get(f"https://wmsc.lcsc.com/ftps/wm/product/detail?productCode={code}") or {}).get("result") or {}
    return {"code": r.get("productCode"), "mpn": r.get("productModel"), "manufacturer": r.get("brandNameEn"),
            "package": r.get("encapStandard"), "description": r.get("productIntroEn"), "stock": r.get("stockNumber"),
            "prices": [(p.get("ladder"), p.get("usdPrice")) for p in r.get("productPriceList") or []],
            "params": {p.get("paramNameEn"): p.get("paramValueEn") for p in r.get("paramVOList") or []},
            "datasheet": r.get("pdfUrl"), "category": r.get("catalogName") or r.get("parentCatalogName"),
            "parent_category": r.get("parentCatalogName")}
res = {}
for ident in sys.argv[2:]:
    entry = {"query": ident, "when": time.strftime("%Y-%m-%d %H:%M")}
    try:
        if re.fullmatch(r"C\d+", ident):
            entry["lcsc"] = lcsc(ident)
            entry["jlc"] = [c for c in jlc(ident, 3) if c["componentCode"] == ident]
        else:
            entry["jlc_search"] = jlc(ident, 6)
            exact = [c for c in entry["jlc_search"] if (c["componentModelEn"] or "").lower() == ident.lower()
                     and "JLCPCB Assembly" not in (c["componentBrandEn"] or "")]
            if exact:   # an MPN with an LCSC part: fetch the full detail too, so its parameters can fill fields
                entry["lcsc"] = lcsc(exact[0]["componentCode"])
                entry["jlc"] = [exact[0]]
    except Exception as e:
        entry["error"] = repr(e)
    res[ident] = entry
    time.sleep(0.5)
json.dump(res, open(sys.argv[1], "w"), indent=1, ensure_ascii=False)
print("ok", len(res))
