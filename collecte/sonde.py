import urllib.request, re, sys
UA="VeillePro/1.0 (veille personnelle d'offres d'emploi)"
def get(u):
    try:
        r=urllib.request.urlopen(urllib.request.Request(u,headers={"User-Agent":UA,"Accept":"text/html"}),timeout=25)
        return r.status, r.read().decode("utf-8","replace")
    except Exception as e:
        return str(e), ""
for u in ["https://www.jobijoba.com/robots.txt","https://www.hellowork.com/robots.txt"]:
    s,t=get(u); print("=====",u,s); print(t[:2500])
for u in ["https://www.jobijoba.com/fr/query/?what=motion+designer&where=Paris&where_type=city&perimeter=30",
          "https://www.hellowork.com/fr-fr/emploi/metier_motion-designer-ville_paris-75000.html"]:
    s,t=get(u); print("=====",u,s,len(t))
    print("ld+json:", len(re.findall(r'application/ld\+json',t)))
    i=t.find("otion"); 
    links=re.findall(r'href="([^"]*(?:annonce|emplois)/[^"]+)"',t)[:8]; print("liens:",links)
    for m in re.finditer(r'<script[^>]+ld\+json[^>]*>(.{0,1500})',t,re.S): print("LD:",m.group(1)[:1500]); break
    j=t.find(links[0]) if links else -1
    print("CONTEXTE:", re.sub(r"\s+"," ",t[max(0,j-1500):j+1500]) if j>0 else "")
