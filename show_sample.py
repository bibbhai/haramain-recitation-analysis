import csv, sys
sys.stdout.reconfigure(encoding="utf-8")
rows = list(csv.DictReader(open("pilot_events.csv", encoding="utf-8-sig")))

def show(r):
    print(f"  {r['date']} | {r['mosque']:7} {r['prayer']:8} | {r['imam']:18} | "
          f"{r['surahs']:34} | whole={r['whole_surah']} fixed={r['sunnah_fixed']}")

def first(pred, n):
    out = [r for r in rows if pred(r)][:n]
    for r in out: show(r)

print("— multi-surah —");        first(lambda r: int(r["n_surahs"]) > 1 and r["surahs"], 4)
print("— whole surah —");        first(lambda r: r["whole_surah"] == "True" and r["surahs"], 4)
print("— with ayah range —");    first(lambda r: "-" in r["surahs"], 4)
print("— sunnah-fixed flagged —"); first(lambda r: r["sunnah_fixed"] == "True", 4)
