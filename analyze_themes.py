"""
Join recitation events to the per-ayah theme map and answer the two theme questions:
  - most-mentioned themes (length-weighted by ayah, and by event-primary)
  - overarching themes per year / decade
Scope: free-choice daily recitation (category daily, not sunnah_fixed, surah recorded).
"""
import csv, json, re, sys, os
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.abspath(__file__))

THEMES = {
    1: "Tawhid & Divine Attributes", 2: "Prophethood & Revelation",
    3: "Resurrection & Judgment", 4: "The Unseen (Angels/Jinn/Satan)",
    5: "Prophetic Narratives", 6: "Destruction of Past Nations",
    7: "Worship & Ritual", 8: "Faith, Taqwa & Sincerity",
    9: "Patience, Trial & Tawakkul", 10: "Repentance, Mercy & Forgiveness",
    11: "Moral Character & Social Ethics", 12: "Wealth, Charity & Economic Justice",
    13: "Family, Marriage & Inheritance", 14: "Law & Legal Rulings",
    15: "Disbelief, Shirk & Hypocrisy", 16: "Struggle, Warfare & Community Defense",
    17: "Signs in Creation & Nature", 18: "Admonition, Gratitude & Human Condition",
}
meta = {int(k): v for k, v in json.load(open(os.path.join(ROOT, "surah_meta.json"), encoding="utf-8")).items()}
amap = json.load(open(os.path.join(ROOT, "ayah_theme_map.json"), encoding="utf-8"))

def expand(surahs):
    """'3:Aal-i-Imraan 178-189; 61:As-Saff 7-14' -> list of (surah, ayah)."""
    out = []
    for seg in surahs.split(";"):
        seg = seg.strip()
        m = re.match(r"(\d+):(\S+)(?:\s+(\S+))?", seg)
        if not m:
            continue
        s = int(m.group(1)); rng = m.group(3)
        n = meta[s]["ayat"]
        if not rng:
            a, b = 1, n
        else:
            mm = re.match(r"(\d+)-(\d+|end)", rng)
            if mm:
                a = int(mm.group(1)); b = n if mm.group(2) == "end" else int(mm.group(2))
            else:
                a = b = int(re.match(r"\d+", rng).group()) if re.match(r"\d+", rng) else 1
        for ay in range(a, min(b, n) + 1):
            out.append((s, ay))
    return out

rows = list(csv.DictReader(open(os.path.join(ROOT, "events_full.csv"), encoding="utf-8-sig")))
free = [r for r in rows if r["category_type"] == "daily" and r["sunnah_fixed"] == "False" and r["surahs"]]

label_ayahs = Counter()      # length-weighted: ayahs touching each theme (any-label)
event_primary = Counter()    # event-level dominant primary theme
by_year_primary = defaultdict(Counter)
themed_ayahs = total_ayahs = 0
events_themed = 0

for r in free:
    ayahs = expand(r["surahs"])
    total_ayahs += len(ayahs)
    ev_prim = Counter()
    got = False
    for s, ay in ayahs:
        info = amap.get(f"{s}:{ay}")
        if not info:
            continue
        themed_ayahs += 1; got = True
        for t in info["labels"]:
            label_ayahs[t] += 1
        ev_prim[info["primary"]] += 1
    if got:
        events_themed += 1
        dom = ev_prim.most_common(1)[0][0]      # event's overarching theme
        event_primary[dom] += 1
        by_year_primary[r["year"]][dom] += 1

def bar(n, scale): return "#" * int(n / scale)

print(f"free-choice daily events with surah: {len(free)}")
print(f"  events themed                    : {events_themed}")
print(f"  ayah coverage by theme map       : {themed_ayahs}/{total_ayahs} "
      f"({100*themed_ayahs/total_ayahs:.1f}%)")

print("\n" + "="*70 + "\nMOST-MENTIONED THEMES\n" + "="*70)
tot_lab = sum(label_ayahs.values()); tot_ev = sum(event_primary.values())
print(f"\n{'theme':38} {'ayah-wt %':>10} {'event-primary %':>16}")
for t in sorted(THEMES, key=lambda t: -label_ayahs[t]):
    print(f"  {THEMES[t]:36} {100*label_ayahs[t]/tot_lab:8.1f}%  {100*event_primary[t]/tot_ev:14.1f}%")

print("\n" + "="*70 + "\nOVERARCHING THEME PER YEAR (top primary theme that year)\n" + "="*70)
for y in sorted(by_year_primary):
    if not y.isdigit():
        continue
    c = by_year_primary[y]; tot = sum(c.values())
    top3 = "; ".join(f"{THEMES[t].split(' ')[0]} {100*n/tot:.0f}%" for t, n in c.most_common(3))
    print(f"  {y}: {top3}")

print("\n" + "="*70 + "\nDECADE COMPARISON (event-primary share)\n" + "="*70)
for label, yrs in [("2007-2016", range(2007, 2017)), ("2017-2026", range(2017, 2027))]:
    c = Counter()
    for y, cc in by_year_primary.items():
        if y.isdigit() and int(y) in yrs:
            c.update(cc)
    tot = sum(c.values())
    print(f"\n{label} (n={tot}):")
    for t, n in c.most_common(6):
        print(f"  {THEMES[t]:36} {100*n/tot:5.1f}%  {bar(n, tot/40)}")
