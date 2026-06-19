"""Aggregate everything the dashboard needs into dashboard_data.json (compact)."""
import csv, json, re, sys, os
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.abspath(__file__))

THEMES = {1:"Tawhid & Divine Attributes",2:"Prophethood & Revelation",3:"Resurrection & Judgment",
 4:"The Unseen",5:"Prophetic Narratives",6:"Destruction of Past Nations",7:"Worship & Ritual",
 8:"Faith, Taqwa & Sincerity",9:"Patience, Trial & Tawakkul",10:"Repentance, Mercy & Forgiveness",
 11:"Moral Character & Ethics",12:"Wealth, Charity & Justice",13:"Family, Marriage & Inheritance",
 14:"Law & Legal Rulings",15:"Disbelief, Shirk & Hypocrisy",16:"Struggle & Warfare",
 17:"Signs in Creation & Nature",18:"Admonition & Gratitude"}

meta = {int(k):v for k,v in json.load(open(ROOT+"/surah_meta.json",encoding="utf-8")).items()}
amap = json.load(open(ROOT+"/ayah_theme_map.json",encoding="utf-8"))

DROP={"Ramadhan","Dua Al Qunoot -","Dua Al Qunoot","New Posts -","New Posts","Fix","bud"}
MERGE={"Ahmad Hameed -":"Hameed","Ahmad Hameed":"Hameed"}
def canon(n): n=n.strip().rstrip("-").strip(); return MERGE.get(n,n)

rows=list(csv.DictReader(open(ROOT+"/events_full.csv",encoding="utf-8-sig")))
for r in rows:
    r["imam"]=canon(r["imam"]) if r["imam"] else ""
    r["nums"]=[int(x) for x in r["surah_nums"].split(",") if x]
    r["yr"]=r["date"][:4]
def valid(r): return r["imam"] and r["imam"] not in DROP
def yint(r): return r["yr"].isdigit() and 2006<=int(r["yr"])<=2026

inscope=[r for r in rows if r["in_scope"]=="True" and valid(r) and yint(r)]
free=[r for r in rows if r["category_type"]=="daily" and r["sunnah_fixed"]=="False" and r["surahs"] and valid(r) and yint(r)]
years=[str(y) for y in range(2007,2027)]

# ---- imams
imam_tot=Counter(r["imam"] for r in inscope)
top_imams=[im for im,_ in imam_tot.most_common(18)]
imam_by_year={im:{y:0 for y in years} for im in top_imams}
imam_mosque={im:{"Makkah":0,"Madinah":0} for im in top_imams}
for r in inscope:
    im=r["imam"]
    if im in imam_by_year and r["yr"] in imam_by_year[im]: imam_by_year[im][r["yr"]]+=1
    if im in imam_mosque and r["mosque"] in imam_mosque[im]: imam_mosque[im][r["mosque"]]+=1
imams=[{"name":im,"total":imam_tot[im],"makkah":imam_mosque[im]["Makkah"],
        "madinah":imam_mosque[im]["Madinah"],"byYear":[imam_by_year[im][y] for y in years]}
       for im in top_imams]

# ---- surahs (free-choice daily)
sur_overall=Counter()
sur_by_imam=defaultdict(Counter)
for r in free:
    for s in r["nums"]:
        sur_overall[s]+=1; sur_by_imam[r["imam"]][s]+=1
def surlist(cnt,n): return [{"name":meta[s]["name"],"type":meta[s]["type"],"count":c} for s,c in cnt.most_common(n)]
surahs={"overall":surlist(sur_overall,15),
        "byImam":{im:surlist(sur_by_imam[im],8) for im in top_imams if sur_by_imam[im]}}

# ---- makki/madani
from collections import Counter as C
avail_c=C(m["type"] for m in meta.values()); avail_a=C()
for m in meta.values(): avail_a[m["type"]]+=m["ayat"]
rec=C(); rec_prayer=defaultdict(C); rec_year=defaultdict(C)
for r in free:
    pr="Fajr" if "fajr" in r["prayer"].lower() else "Maghrib" if "maghrib" in r["prayer"].lower() else "Isha"
    for s in r["nums"]:
        t=meta[s]["type"]; rec[t]+=1; rec_prayer[pr][t]+=1
        if r["yr"] in years: rec_year[r["yr"]][t]+=1
makki={"availCount":dict(avail_c),"availAyat":dict(avail_a),"recited":dict(rec),
       "byPrayer":{p:dict(rec_prayer[p]) for p in ("Fajr","Maghrib","Isha")},
       "byYear":{y:dict(rec_year[y]) for y in years}}

# ---- themes
def expand(surahs_str):
    out=[]
    for seg in surahs_str.split(";"):
        m=re.match(r"(\d+):(\S+)(?:\s+(\S+))?",seg.strip())
        if not m: continue
        s=int(m.group(1)); rng=m.group(3); n=meta[s]["ayat"]
        if not rng: a,b=1,n
        else:
            mm=re.match(r"(\d+)-(\d+|end)",rng)
            if mm: a=int(mm.group(1)); b=n if mm.group(2)=="end" else int(mm.group(2))
            else:
                d=re.match(r"\d+",rng); a=b=int(d.group()) if d else 1
        for ay in range(a,min(b,n)+1): out.append(f"{s}:{ay}")
    return out
label_ay=Counter(); ev_prim=Counter(); prim_year=defaultdict(Counter)
for r in free:
    epr=Counter(); got=False
    for k in expand(r["surahs"]):
        info=amap.get(k)
        if not info: continue
        got=True
        for t in info["labels"]: label_ay[t]+=1
        epr[info["primary"]]+=1
    if got:
        dom=epr.most_common(1)[0][0]; ev_prim[dom]+=1
        if r["yr"] in years: prim_year[r["yr"]][dom]+=1
tl=sum(label_ay.values()); te=sum(ev_prim.values())
themes={"names":THEMES,
        "mostMentioned":[{"id":t,"name":THEMES[t],"ayahWt":round(100*label_ay[t]/tl,1),
                          "primary":round(100*ev_prim[t]/te,1)} for t in sorted(THEMES,key=lambda t:-ev_prim[t])],
        "byYear":{y:{str(t):prim_year[y][t] for t in THEMES} for y in years}}

# ---- special prayers
def special(ct):
    occ=Counter()
    for r in rows:
        if r["category_type"]==ct:
            for s in r["nums"]: occ[s]+=1
    return [{"name":meta[s]["name"],"count":c} for s,c in occ.most_common(6)]
special_p={"eid":special("eid"),"eclipse":special("eclipse"),"jumuah":special("friday")}

out={
 "meta":{"events":len(rows),"inScope":len(inscope),"freeDaily":len(free),
         "nImams":len(imam_tot),"years":years,
         "byCategory":dict(Counter(r["category_type"] for r in rows)),
         "perYear":{y:sum(1 for r in inscope if r["yr"]==y) for y in years}},
 "imams":imams,"surahs":surahs,"makki":makki,"themes":themes,"special":special_p}
json.dump(out,open(ROOT+"/dashboard_data.json","w",encoding="utf-8"),ensure_ascii=False)
print("wrote dashboard_data.json:",os.path.getsize(ROOT+"/dashboard_data.json"),"bytes")
print("imams:",len(imams),"| top surah:",surahs["overall"][0],"| themes:",themes["mostMentioned"][0]["name"])
