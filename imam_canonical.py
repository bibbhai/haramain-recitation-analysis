"""Apply evidence-based imam canonicalization to the roster and report the result."""
import csv, json, sys
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8")

# Tokens that are NOT imams (leaked from non-prayer labels) -> dropped.
DROP = {"Ramadhan", "Dua Al Qunoot -", "Dua Al Qunoot", "New Posts -", "New Posts",
        "Fix", "bud"}

# Merges grounded in the co-occurrence test + mosque profiles + domain knowledge:
#  - Ahmad Hameed (Madinah) == Hameed (Ahmad Taleb Hameed, Madinah): never conflict, same era.
#  - Hameed (Madinah) and Humaid (Makkah) are DIFFERENT (140 same-day, different-mosque prayers).
#  - Hudaify (Ali Al-Hudhaify) and Ahmad al Hudhaify (his son) stay SEPARATE.
MERGE = {"Ahmad Hameed -": "Hameed", "Ahmad Hameed": "Hameed"}

def canon(name):
    name = name.strip().rstrip("-").strip()      # drop trailing "-" artifacts
    return MERGE.get(name, MERGE.get(name + " -", name))

rows = list(csv.DictReader(open("events_full.csv", encoding="utf-8-sig")))
counts = Counter()
for r in rows:
    im = r["imam"]
    if r["in_scope"] != "True" or not im or im in DROP:   # prayer events only
        continue
    counts[canon(im)] += 1   # appearances incl. blank-surah events (we know who led)

with open("imam_canonical_map.json", "w", encoding="utf-8") as f:
    json.dump({"drop": sorted(DROP), "merge": MERGE}, f, ensure_ascii=False, indent=2)

print("CANONICAL imam roster (appearances across all recorded prayers):")
for name, n in counts.most_common():
    print(f"  {n:5}  {name}")
print(f"\n{len(counts)} canonical imams. Wrote imam_canonical_map.json")
