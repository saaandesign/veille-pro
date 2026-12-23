import sys, json
sys.path.insert(0, "collecte")
import collecte as c
reg = json.load(open("collecte/reglages.json"))
reg["jobijoba_metiers"] = ["Motion designer"]
lot = c.source_jobijoba(reg)
print("N", len(lot))
for o in lot[:30]:
    print({k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in o.items() if k != "texte"}, "| TEXTE:", o["texte"][:80])
    print("   ->", c.evaluer(o, reg, []), c.contrat_lisible(o))
import urllib.request, re
page = urllib.request.urlopen(urllib.request.Request("https://www.jobijoba.com/fr/emploi/Motion+designer/Ile-de-France", headers={"User-Agent": c.AGENT})).read().decode()
b = page.split('<div class="offer" data-id="ad_')[3]
print(re.sub(r"\s+", " ", b)[:3500])
