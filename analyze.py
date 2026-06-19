import csv, sys
from collections import Counter, defaultdict
sys.stdout.reconfigure(encoding="utf-8")

rows = list(csv.DictReader(open("events_full.csv", encoding="utf-8-sig")))

# ---- resolution by category_type
seg = Counter(); res = Counter()
for r in rows:
    if r["in_scope"] != "True":
        continue
    seg[r["category_type"]] += int(r["n_surahs"])
    res[r["category_type"]] += int(r["n_resolved"])
print("resolution by category_type (in-scope):")
for ct in sorted(seg, key=lambda x: -seg[x]):
    s, rr = seg[ct], res[ct]
    print(f"  {ct:9} {rr}/{s} = {100*rr/max(s,1):.1f}%")

# daily-only events with zero resolved surahs (real misses)
daily = [r for r in rows if r["category_type"] == "daily"]
zero = [r for r in daily if int(r["n_surahs"]) > 0 and int(r["n_resolved"]) == 0]
print(f"\ndaily events: {len(daily)} | with a recitation but 0 resolved: {len(zero)} "
      f"({100*len(zero)/len(daily):.2f}%)")

# top unresolved among DAILY only
und = Counter()
for r in daily:
    for nm in (r["unresolved_names"] or "").split("; "):
        if nm.strip():
            und[nm.strip().lower()] += 1
print("\ntop unresolved tokens in DAILY events:")
for nm, n in und.most_common(20):
    print(f"  {n:4}  {nm}")

# ---- imam disambiguation
targets = ["Hameed", "Humaid", "Ahmad Hameed -", "Ahmad Hameed",
           "Hudaify", "Ahmad al Hudhaify"]
info = {t: {"dates": [], "mosque": Counter(), "prayer": Counter()} for t in targets}
slot = defaultdict(set)  # (date, prayer) -> set of (imam, mosque)
for r in rows:
    im = r["imam"]
    if im in info:
        info[im]["dates"].append(r["date"])
        info[im]["mosque"][r["mosque"] or "?"] += 1
        info[im]["prayer"][r["prayer"] or "?"] += 1
    if im in targets and r["mosque"]:
        slot[(r["date"], r["prayer"])].add((im, r["mosque"]))

print("\n=== imam profiles ===")
for t in targets:
    d = info[t]["dates"]
    if not d:
        print(f"  {t!r}: (none)"); continue
    print(f"  {t!r}: n={len(d)} range={min(d)}..{max(d)} "
          f"mosque={dict(info[t]['mosque'])}")

def clash(a, b):
    """same date+prayer, both imams, at DIFFERENT mosques => provably different people."""
    days_both = 0; diff_mosque = 0
    for (date, prayer), s in slot.items():
        ims = {im for im, mq in s}
        if a in ims and b in ims:
            days_both += 1
            mqs = {mq for im, mq in s if im in (a, b)}
            if len(mqs) > 1:
                diff_mosque += 1
    return days_both, diff_mosque

print("\n=== co-occurrence tests (proof of distinctness) ===")
for a, b in [("Hameed", "Humaid"), ("Hameed", "Ahmad Hameed -"),
             ("Humaid", "Ahmad Hameed -"), ("Hudaify", "Ahmad al Hudhaify")]:
    db, dm = clash(a, b)
    verdict = "DIFFERENT people" if dm > 0 else "no proof of distinctness (maybe same)"
    print(f"  {a!r} vs {b!r}: same date+prayer={db}, at different mosques={dm} -> {verdict}")
