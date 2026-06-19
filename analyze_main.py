"""
Theme-free analyses of the Haramain recitation master table.

Answers three of the five project questions directly from events_full.csv:
  1. Each imam's most-recited surah(s)
  2. Makki vs Madani split, proportional to availability (by occurrence and by ayat)
  3. Imams with most appearances, overall / by period / by mosque
Plus special-prayer recitation choices (Eid, eclipse/kusuf, Jumuah).

Conventions:
  - "free-choice daily" = category_type == daily AND not sunnah_fixed AND a surah recorded.
  - imam names canonicalized per the ratified map (drop non-imams, merge Ahmad Hameed).
  - surah frequency counted per surah-occurrence (an event may recite several surahs).
"""
import csv, json, sys
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding="utf-8")

ROOT = "C:/Users/User/Desktop/Projects/Haramain Recitation Analysis/"
meta = {int(k): v for k, v in json.load(open(ROOT + "surah_meta.json", encoding="utf-8")).items()}

DROP = {"Ramadhan", "Dua Al Qunoot -", "Dua Al Qunoot", "New Posts -", "New Posts", "Fix", "bud"}
MERGE = {"Ahmad Hameed -": "Hameed", "Ahmad Hameed": "Hameed"}
def canon_imam(name):
    name = name.strip().rstrip("-").strip()
    return MERGE.get(name, name)

rows = list(csv.DictReader(open(ROOT + "events_full.csv", encoding="utf-8-sig")))
for r in rows:
    r["imam"] = canon_imam(r["imam"]) if r["imam"] else ""
    r["nums"] = [int(x) for x in r["surah_nums"].split(",") if x]

def valid_imam(r):
    return r["imam"] and r["imam"] not in DROP

# free-choice daily recitation events (the heart of the surah/Makki-Madani analysis)
free = [r for r in rows if r["category_type"] == "daily" and r["sunnah_fixed"] == "False"
        and r["nums"] and valid_imam(r)]

def line(c="-"): print(c * 70)

# ============================================================= Q3 appearances
print("\n" + "#" * 70 + "\n# IMAM APPEARANCES\n" + "#" * 70)
inscope = [r for r in rows if r["in_scope"] == "True" and valid_imam(r)]
allc = Counter(r["imam"] for r in inscope)
print(f"\nTotal in-scope prayer events with a known imam: {len(inscope)}")
print("\nTop 15 imams overall (all audible prayers, incl. blank-surah events):")
for n, (im, c) in enumerate(allc.most_common(15), 1):
    print(f"  {n:2}. {im:22} {c:5}")

print("\nBy mosque:")
for mosque in ("Makkah", "Madinah"):
    mc = Counter(r["imam"] for r in inscope if r["mosque"] == mosque)
    print(f"  {mosque}: " + ", ".join(f"{im}({c})" for im, c in mc.most_common(8)))

print("\nBy period (in-scope events):")
periods = [("2007-2016", range(2007, 2017)), ("2017-2026", range(2017, 2027))]
for label, yrs in periods:
    pc = Counter(r["imam"] for r in inscope if r["date"][:4].isdigit() and int(r["date"][:4]) in yrs)
    print(f"  {label}: " + ", ".join(f"{im}({c})" for im, c in pc.most_common(8)))

# ============================================================= Q1 most-recited surah per imam
print("\n" + "#" * 70 + "\n# EACH IMAM'S MOST-RECITED SURAH (free-choice daily)\n" + "#" * 70)
by_imam = defaultdict(Counter)
for r in free:
    for s in r["nums"]:
        by_imam[r["imam"]][s] += 1
top_imams = [im for im, _ in allc.most_common(15)]
for im in top_imams:
    cnt = by_imam[im]
    if not cnt:
        continue
    tops = "; ".join(f"{meta[s]['name']}({c})" for s, c in cnt.most_common(5))
    print(f"  {im:22} [{sum(cnt.values())} recitations]  {tops}")

# overall most-recited surahs
print("\nMost-recited surahs overall (free-choice daily):")
overall = Counter()
for r in free:
    for s in r["nums"]:
        overall[s] += 1
for n, (s, c) in enumerate(overall.most_common(15), 1):
    print(f"  {n:2}. {meta[s]['name']:18} ({meta[s]['type']:6}) {c}")

# ============================================================= Q2 Makki/Madani
print("\n" + "#" * 70 + "\n# MAKKI vs MADANI SPLIT\n" + "#" * 70)
# availability baselines from the mushaf itself
avail_count = Counter(m["type"] for m in meta.values())
avail_ayat = Counter()
for m in meta.values():
    avail_ayat[m["type"]] += m["ayat"]
tot_c = sum(avail_count.values()); tot_a = sum(avail_ayat.values())
print(f"\nAvailability in the Qur'an:")
print(f"  by surah count : Makki {avail_count['Makki']} ({100*avail_count['Makki']/tot_c:.1f}%) | "
      f"Madani {avail_count['Madani']} ({100*avail_count['Madani']/tot_c:.1f}%)")
print(f"  by total ayat  : Makki {avail_ayat['Makki']} ({100*avail_ayat['Makki']/tot_a:.1f}%) | "
      f"Madani {avail_ayat['Madani']} ({100*avail_ayat['Madani']/tot_a:.1f}%)")

# recited: by occurrence
rec_occ = Counter()
for r in free:
    for s in r["nums"]:
        rec_occ[meta[s]["type"]] += 1
tot_o = sum(rec_occ.values())
print(f"\nRecited (free-choice daily), by surah-occurrence:")
print(f"  Makki {rec_occ['Makki']} ({100*rec_occ['Makki']/tot_o:.1f}%) | "
      f"Madani {rec_occ['Madani']} ({100*rec_occ['Madani']/tot_o:.1f}%)")
print("\nRepresentation index (recited share / availability share; >1 = over-recited):")
for t in ("Makki", "Madani"):
    rec_share = rec_occ[t] / tot_o
    print(f"  {t}: vs surah-count {rec_share/(avail_count[t]/tot_c):.2f}x | "
          f"vs ayat-length {rec_share/(avail_ayat[t]/tot_a):.2f}x")

print("\nBy prayer (occurrence %% Makki):")
for prayer in ("Fajr", "Maghrib", "Isha", "'Isha"):
    pr = [r for r in free if r["prayer"].replace("'", "") .startswith(prayer.replace("'", ""))]
    occ = Counter(meta[s]["type"] for r in pr for s in r["nums"])
    t = sum(occ.values())
    if t:
        print(f"  {prayer:8} Makki {100*occ['Makki']/t:.1f}%  (n={t})")

# ============================================================= special prayers
print("\n" + "#" * 70 + "\n# SPECIAL PRAYERS — recitation choices\n" + "#" * 70)
for ctype, label in [("eid", "Eid"), ("eclipse", "Eclipse (kusuf)"), ("friday", "Jumuah")]:
    sp = [r for r in rows if r["category_type"] == ctype and r["nums"]]
    occ = Counter()
    for r in sp:
        for s in r["nums"]:
            occ[s] += 1
    tops = "; ".join(f"{meta[s]['name']}({c})" for s, c in occ.most_common(6))
    print(f"  {label:16} [{len(sp)} events w/ surah]  {tops}")

print("\n(analysis complete)")
