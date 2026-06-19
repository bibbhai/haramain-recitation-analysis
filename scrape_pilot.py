"""
Haramain recitation pilot scraper.

Pulls sample months from the haramain.info Blogger feed, parses each prayer
entry into a structured row, resolves surah names against canonical metadata,
and writes a CSV plus a diagnostics report. Purpose: measure data coverage and
surah-name parse quality before committing to a full ~20-year pull.

Run:  python scrape_pilot.py
Out:  pilot_events.csv, pilot_unresolved.csv, and a printed diagnostics summary.
"""
import sys, json, re, csv, html, time, urllib.request, urllib.parse, difflib
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")

FEED = "http://www.haramain.info/feeds/posts/default"
SURAH_META_CACHE = "surah_meta.json"

# Sample windows chosen to stress the parser across eras (title/body format drift).
SAMPLE_MONTHS = [
    ("2008-02-01", "2008-03-01"),
    ("2015-06-01", "2015-07-01"),
    ("2025-02-01", "2025-03-01"),
]

GREG_MONTHS = {m.lower(): i for i, m in enumerate(
    ["January","February","March","April","May","June","July","August",
     "September","October","November","December"], 1)}

# Known transliteration variants blog -> canonical surah number. Seeded from
# observed data; the pilot's unresolved report tells us what else to add.
ALIASES = {
    "taubah": 9, "tauba": 9, "bara'ah": 9, "baraah": 9,
    "rad": 13, "raad": 13,
    "burooj": 85, "adiyat": 100, "humaza": 104, "feel": 105, "fil": 105,
    "jathiya": 45, "jaathiya": 45, "ahqaf": 46,
    "muminoon": 23, "muminun": 23, "momineen": 23,
    "shooraa": 42, "shura": 42, "kafiroon": 109, "kafirun": 109,
    "insaan": 76, "dahr": 76, "qiyamah": 75, "qiyama": 75,
    "maarij": 70, "ma'arij": 70, "tawbah": 9, "saff": 61, "hijr": 15,
    "naba": 78, "naziat": 79, "nazi'at": 79, "abasa": 80,
}

# ---------------------------------------------------------------- surah meta
def load_surah_meta():
    """Fetch canonical surah metadata once and cache it locally."""
    try:
        with open(SURAH_META_CACHE, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        pass
    url = "https://api.alquran.cloud/v1/surah"
    with urllib.request.urlopen(url, timeout=30) as r:
        data = json.load(r)["data"]
    meta = {}
    for s in data:
        meta[s["number"]] = {
            "number": s["number"],
            "name": s["englishName"],
            "type": "Makki" if s["revelationType"] == "Meccan" else "Madani",
            "ayat": s["numberOfAyahs"],
        }
    with open(SURAH_META_CACHE, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return {int(k): v for k, v in meta.items()}

def normalize_name(s):
    """Collapse a surah name to a comparison key (drop article, diacritics, vowels noise)."""
    s = s.lower().strip()
    s = re.sub(r"[''`’\-_.]", "", s)
    s = re.sub(r"[^a-z ]", "", s).strip()
    # strip leading assimilated article (al, ad, ar, as, at, an, az, ash, ...)
    s = re.sub(r"^a[a-z]?\s*", "", s) if s.startswith("a") and len(s) > 4 else s
    s = s.replace(" ", "")
    s = re.sub(r"(.)\1+", r"\1", s)  # collapse doubled letters (aa->a, oo->o)
    return s

def build_index(meta):
    idx = {}
    for num, m in meta.items():
        idx[normalize_name(m["name"])] = num
    for alias, num in ALIASES.items():
        idx[normalize_name(alias)] = num
    return idx

# ---------------------------------------------------------------- feed
def fetch_range(mind, maxd, page=500):
    url = FEED + "?" + urllib.parse.urlencode({
        "orderby": "published",
        "published-min": mind + "T00:00:00",
        "published-max": maxd + "T00:00:00",
        "max-results": page, "alt": "json"})
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.load(r)["feed"].get("entry", [])

# ---------------------------------------------------------------- parsing
def strip_html(s):
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def latin_run(term):
    runs = re.findall(r"[A-Za-z][A-Za-z'’ .\-]+", term)
    return max(runs, key=len).strip() if runs else ""

def classify_categories(cats):
    mosque = prayer = imam = imam_label = ""
    for c in cats:
        eng = latin_run(c)
        low = eng.lower()
        if re.match(r"^\d\)", c) or "friday" in low or "salaat" in low or "khutbah" in low:
            label = re.sub(r"^\d\)\s*", "", c).split(" - ")[0].strip()
            words = label.split()
            if words and words[0].lower() in ("makkah", "makka", "mecca"):
                mosque, prayer = "Makkah", " ".join(words[1:])
            elif words and words[0].lower() in ("madina", "madinah", "madeenah", "medina"):
                mosque, prayer = "Madinah", " ".join(words[1:])
            else:
                prayer = label  # Friday Khutbah / Friday Salaat / Eid etc.
        elif "sheikh" in low or eng:
            imam_label, imam = c, re.sub(r"^sheikh\s+", "", eng, flags=re.I).strip()
    return mosque, prayer, imam, imam_label

def extract_date(title, published):
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+(\d{4})", title)
    if m and m.group(2).lower() in GREG_MONTHS:
        d, mon, y = int(m.group(1)), GREG_MONTHS[m.group(2).lower()], int(m.group(3))
        return f"{y:04d}-{mon:02d}-{d:02d}"
    return published[:10]

AYAH_WORDS = re.compile(r"\b(ayaah|ayah|ayat|aayaat|verses?|v\.?)\b", re.I)
SURAH_WORDS = re.compile(r"\b(surah|surat|soorah|surahs?|sura)\b", re.I)

def parse_segment(seg, idx, meta):
    raw = seg.strip()
    # ayah range: a-b, a to b, a-end, single a
    rng = ""
    mr = re.search(r"(\d+)\s*(?:-|to|–)\s*(end|\d+)", seg, re.I)
    if mr:
        rng = f"{mr.group(1)}-{mr.group(2).lower()}"
    else:
        ms = re.search(r"\b(\d+)\b", seg)
        if ms:
            rng = ms.group(1)
    name = AYAH_WORDS.sub(" ", seg)
    name = SURAH_WORDS.sub(" ", name)
    name = re.sub(r"\d+\s*(?:-|to|–)\s*(?:end|\d+)", " ", name, flags=re.I)
    name = re.sub(r"[\d:]+", " ", name)
    name = re.sub(r"\bend\b", " ", name, flags=re.I).strip(" -–")
    key = normalize_name(name)
    num, conf = None, ""
    if key in idx:
        num, conf = idx[key], "exact"
    elif key:
        close = difflib.get_close_matches(key, idx.keys(), n=1, cutoff=0.72)
        if close:
            num, conf = idx[close[0]], "fuzzy"
    surah = meta.get(num) if num else None
    return {
        "raw": raw, "name": name.strip(), "num": num,
        "canon": surah["name"] if surah else "", "type": surah["type"] if surah else "",
        "ayat_total": surah["ayat"] if surah else "", "range": rng, "match": conf,
    }

def parse_recitation(body):
    m = re.search(r"\(([^)]*)\)", body)
    if not m:
        return "", []
    inner = m.group(1).strip()
    parts = re.split(r"\s*(?:&|\bwa\b|\band\b|\+|;|,|/)\s*", inner)
    # keep only parts that look like recitation content (have letters)
    segs = [p for p in parts if re.search(r"[A-Za-z]", p)]
    return inner, segs

# Sunnah-fixed (locked-in) recitations — flagged, not dropped.
def sunnah_fixed_flag(prayer, segs):
    nums = {s["num"] for s in segs if s["num"]}
    p = prayer.lower()
    if "friday" in p or "jumu" in p:
        return True
    # Friday Fajr: Sajdah (32) + Insan (76)
    if "fajr" in p and {32, 76} & nums:
        return True
    return False

# ---------------------------------------------------------------- main
def main():
    meta = load_surah_meta()
    idx = build_index(meta)

    rows, unresolved = [], Counter()
    cov = defaultdict(int)
    imam_counter = Counter()
    seen_total = 0

    for mind, maxd in SAMPLE_MONTHS:
        entries = fetch_range(mind, maxd)
        seen_total += len(entries)
        print(f"  {mind[:7]}: {len(entries)} entries")
        for e in entries:
            title = e["title"]["$t"]
            published = e["published"]["$t"]
            body = strip_html(e.get("content", {}).get("$t", "")
                              or e.get("summary", {}).get("$t", ""))
            cats = [c["term"] for c in e.get("category", [])]
            mosque, prayer, imam, imam_label = classify_categories(cats)
            date = extract_date(title, published)
            inner, segs_raw = parse_recitation(body)
            segs = [parse_segment(s, idx, meta) for s in segs_raw]
            for s in segs:
                if s["num"] is None and s["name"]:
                    unresolved[s["name"].lower()] += 1
            resolved = [s for s in segs if s["num"]]
            whole = bool(segs) and all(not s["range"] for s in segs)
            cov[(mosque or "?", prayer or "?")] += 1
            if imam:
                imam_counter[imam] += 1
            rows.append({
                "date": date, "mosque": mosque, "prayer": prayer, "imam": imam,
                "raw_recitation": inner,
                "surahs": "; ".join(
                    f"{s['num']}:{s['canon']}" + (f" {s['range']}" if s['range'] else "")
                    for s in resolved),
                "surah_nums": ",".join(str(s["num"]) for s in resolved),
                "makki_madani": ",".join(s["type"] for s in resolved),
                "n_surahs": len(segs), "n_resolved": len(resolved),
                "whole_surah": whole,
                "sunnah_fixed": sunnah_fixed_flag(prayer, segs),
                "unresolved_names": "; ".join(
                    s["name"] for s in segs if s["num"] is None and s["name"]),
                "imam_label": imam_label, "title": title,
            })
        time.sleep(0.5)

    with open("pilot_events.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    with open("pilot_unresolved.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["unresolved_name", "count"])
        for name, n in unresolved.most_common():
            w.writerow([name, n])

    # ----- diagnostics
    total_segs = sum(r["n_surahs"] for r in rows)
    total_res = sum(r["n_resolved"] for r in rows)
    no_mosque = sum(1 for r in rows if not r["mosque"] and not r["prayer"])
    no_imam = sum(1 for r in rows if not r["imam"])
    no_recit = sum(1 for r in rows if r["n_surahs"] == 0)
    print("\n" + "=" * 60)
    print(f"EVENTS parsed         : {len(rows)}")
    print(f"surah segments        : {total_segs}")
    print(f"  resolved            : {total_res} ({100*total_res/max(total_segs,1):.1f}%)")
    print(f"events w/o mosque/pray: {no_mosque}")
    print(f"events w/o imam       : {no_imam}")
    print(f"events w/o recitation : {no_recit}")
    print(f"sunnah_fixed flagged  : {sum(1 for r in rows if r['sunnah_fixed'])}")
    print("\nCoverage by mosque/prayer:")
    for k in sorted(cov, key=lambda x: -cov[x]):
        print(f"  {k[0]:8} {k[1]:16} {cov[k]}")
    print("\nTop imams (by appearances in sample):")
    for name, n in imam_counter.most_common(12):
        print(f"  {n:4}  {name}")
    print(f"\nTop unresolved surah tokens (need alias or fix): {len(unresolved)} distinct")
    for name, n in unresolved.most_common(20):
        print(f"  {n:4}  {name}")
    print("\nWrote pilot_events.csv and pilot_unresolved.csv")

if __name__ == "__main__":
    main()
