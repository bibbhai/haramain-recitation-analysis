"""
Validate the theme crosswalk.
 A. Cross-source agreement: keyword-classified primary (from Ayah-Theme) vs the
    INDEPENDENT Topics-tree labels (ayah_themes_index.json) on shared ayahs.
 B. Theme-2 audit: sample passages classified primary=Prophethood&Revelation.
 C. Unclassified descriptions (full list) to drive new rules.
 D. Writes validation_sample.csv: stratified ~8 passages/theme for human review.
"""
import json, csv, sys, os, random
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.abspath(__file__))
random.seed(7)

THEMES = {1:"Tawhid",2:"Prophethood&Revelation",3:"Resurrection&Judgment",4:"Unseen",
 5:"Prophetic Narratives",6:"Destruction of Nations",7:"Worship&Ritual",8:"Faith/Taqwa",
 9:"Patience/Trial",10:"Repentance/Mercy",11:"Moral Character",12:"Wealth/Charity",
 13:"Family/Marriage",14:"Law/Rulings",15:"Disbelief/Shirk/Hypocrisy",16:"Struggle/Warfare",
 17:"Signs in Creation",18:"Admonition/Gratitude"}

amap = json.load(open(os.path.join(ROOT, "ayah_theme_map.json"), encoding="utf-8"))
topic_idx = json.load(open(os.path.join(ROOT, "ayah_themes_index.json"), encoding="utf-8"))

# ---- A. cross-source agreement on shared ayahs
shared = [k for k in amap if k in topic_idx and topic_idx[k]]
strict = loose = 0
per_theme_tot = Counter(); per_theme_ok = Counter()
for k in shared:
    prim = amap[k]["primary"]; labs = set(amap[k]["labels"]); tl = set(topic_idx[k])
    per_theme_tot[prim] += 1
    if prim in tl:
        strict += 1; per_theme_ok[prim] += 1
    if labs & tl:
        loose += 1
n = len(shared)
print(f"A. CROSS-SOURCE AGREEMENT (n={n} ayahs in both datasets)")
print(f"   primary matches an independent Topics label : {100*strict/n:.1f}%")
print(f"   any label overlaps Topics labels            : {100*loose/n:.1f}%")
print("\n   per-primary-theme agreement (low = suspect):")
for t in sorted(per_theme_tot, key=lambda t: per_theme_tot[t], reverse=True):
    tot = per_theme_tot[t]
    print(f"     {THEMES[t]:26} {100*per_theme_ok[t]/tot:5.1f}%  (n={tot})")

# ---- B & C from the classified descriptions
rows = list(csv.DictReader(open(os.path.join(ROOT, "theme_descriptions_classified.csv"), encoding="utf-8-sig")))
by_primary = defaultdict(list)
unclassified = []
for r in rows:
    if r["primary"]:
        by_primary[r["primary"]].append(r["description"])
    else:
        unclassified.append(r["description"])

print(f"\nB. THEME-2 AUDIT — {len(by_primary.get('Prophethood & Revelation',[]))} descriptions primary=Prophethood&Revelation")
for d in random.sample(by_primary["Prophethood & Revelation"], 15):
    print(f"   - {d[:78]}")

print(f"\nC. UNCLASSIFIED descriptions: {len(unclassified)}")
for d in unclassified:
    print(f"   - {d[:80]}")

# ---- D. stratified human-review sheet
with open(os.path.join(ROOT, "validation_sample.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["description", "assigned_primary", "assigned_labels", "reviewer_verdict(ok/fix->)"])
    for r in rows:
        by_primary_key = r["primary"]
    pools = defaultdict(list)
    for r in rows:
        if r["primary"]:
            pools[r["primary"]].append(r)
    for prim, pool in pools.items():
        for r in random.sample(pool, min(8, len(pool))):
            w.writerow([r["description"], r["primary"], r["labels"], ""])
print("\nWrote validation_sample.csv (stratified ~8/theme for human review)")
