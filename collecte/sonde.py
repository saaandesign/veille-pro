import urllib.request, re
UA="VeillePro/1.0 (veille personnelle d'offres d'emploi)"
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Accept":"text/html"}),timeout=25)
        return r.status, r.geturl(), r.read().decode("utf-8","replace")
    except Exception as e:
        return str(e), u, ""
for u in ["https://fr.jooble.org/robots.txt","https://ixdf.org/robots.txt"]:
    s,_,t=get(u); print("=====",u,s); print(t[:1500])
for u in ["https://www.jobijoba.com/fr/emploi/Motion+designer/Ile-de-France",
          "https://www.jobijoba.com/fr/emploi/Motion+designer/Paris",
          "https://www.jobijoba.com/fr/emploi/Motion+designer",
          "https://fr.jooble.org/emploi-motion-designer/Paris",
          "https://ixdf.org/jobs?q=motion+designer&location=Paris"]:
    s,f,t=get(u); print("=====",u,s,f,len(t))
    titres=re.findall(r'offer-header-title">\s*([^<]+)',t)[:10]; print("titres jobijoba:",titres)
    dates=re.findall(r'publication_date">\s*([^<]+)',t)[:10]; print("dates:",dates)
    print("annonces:",len(re.findall(r'/fr/annonce/',t)), "| ld:",len(re.findall('ld\\+json',t)))
    if "jooble" in u or "ixdf" in u:
        print(re.sub(r"\s+"," ",re.sub(r"<script.*?</script>|<style.*?</style>","",t,flags=re.S))[:3000])
