"""
Haramain recitation FULL extractor.

Walks the haramain.info Blogger feed month-by-month (2006 -> present) with
start-index pagination to defeat the 150-per-request cap, parses every prayer
entry, resolves surahs against cached canonical metadata, classifies category
type (daily / friday / eid / eclipse / istisqa / taraweeh[out-of-scope] / noise),
and flags sunnah-fixed recitations.

Outputs:
  events_full.csv      one row per recitation event
  unresolved_full.csv  surah tokens the parser could not resolve (with counts)
  imam_roster.csv      distinct imam labels + appearance counts (for human merge review)

Run:  python scrape_full.py
"""
import sys, json, re, csv, html, time, urllib.request, urllib.parse, difflib
from collections import Counter, defaultdict

sys.stdout.reconfigure(encoding="utf-8")

FEED = "http://www.haramain.info/feeds/posts/default"
SURAH_META_CACHE = "surah_meta.json"
START_YEAR, START_MONTH = 2006, 1
END_YEAR, END_MONTH = 2026, 6
PAGE = 150          # Blogger hard cap per request
SLEEP = 0.25        # politeness between requests

GREG_MONTHS = {m.lower(): i for i, m in enumerate(
    ["January","February","March","April","May","June","July","August",
     "September","October","November","December"], 1)}

# Transliteration variants blog -> canonical surah number (extend from unresolved report).
ALIASES = {
    "taubah": 9, "tauba": 9, "tawbah": 9, "bara'ah": 9, "baraah": 9,
    "rad": 13, "raad": 13, "ahqaf": 46,
    "burooj": 85, "adiyat": 100, "humaza": 104, "feel": 105, "fil": 105,
    "jathiya": 45, "jaathiya": 45, "muminoon": 23, "muminun": 23, "momineen": 23,
    "shooraa": 42, "shura": 42, "kafiroon": 109, "kafirun": 109,
    "insaan": 76, "dahr": 76, "qiyamah": 75, "qiyama": 75,
    "maarij": 70, "ma'arij": 70, "saff": 61, "hijr": 15,
    "naba": 78, "naziat": 79, "nazi'at": 79, "abasa": 80, "teen": 95, "tin": 95,
    "anam": 6, "an'aam": 6, "an'am": 6, "rum": 30, "room": 30,
    "muddaththir": 74, "muddathir": 74, "muzzammil": 73, "muzammil": 73,
    "fussilat": 41, "haaqqah": 69, "haqqah": 69, "qalam": 68, "nun": 68,
    "inshirah": 94, "sharh": 94, "ashsharh": 94, "falak": 113, "falaq": 113,
    "infatir": 82, "infitar": 82, "quraysh": 106, "qureysh": 106, "quraish": 106,
    "ambiya": 21, "anbiya": 21, "anbiyaa": 21, "lahab": 111, "masad": 111,
    "kawthar": 108, "kausar": 108, "kusar": 108, "kuthar": 108,
    "jumuah": 62, "jumah": 62, "maidah": 5, "maeda": 5, "maedah": 5,
    "imran": 3, "ale imran": 3, "aal imran": 3, "al imran": 3, "imraan": 3,
    "zalzalah": 99, "zilzaal": 99, "duha": 93, "dhuha": 93, "layl": 92,
    "tariq": 86, "shams": 91, "balad": 90, "fajr": 89, "ghashiyah": 88,
    "ala": 87, "aala": 87, "buruj": 85, "mutaffifin": 83, "takwir": 81,
    "naas": 114, "nas": 114, "qadr": 97, "alaq": 96, "bayyinah": 98,
}

# Words to scrub out of a surah segment before name-matching.
STOPWORDS = {"from","to","the","of","first","second","third","last","st","nd","rd","th",
             "rakat","rakaat","rakah","rak","ramadan","ramdan","ayaat","ayaah","ayah",
             "ayat","verse","verses","part","end","complete","whole","beginning"}

# ------------------------------------------------------------------ surah meta
def load_surah_meta():
    try:
        with open(SURAH_META_CACHE, encoding="utf-8") as f:
            return {int(k): v for k, v in json.load(f).items()}
    except FileNotFoundError:
        pass
    with urllib.request.urlopen("https://api.alquran.cloud/v1/surah", timeout=30) as r:
        data = json.load(r)["data"]
    meta = {s["number"]: {
        "number": s["number"], "name": s["englishName"],
        "type": "Makki" if s["revelationType"] == "Meccan" else "Madani",
        "ayat": s["numberOfAyahs"]} for s in data}
    with open(SURAH_META_CACHE, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta

def normalize_name(s):
    s = s.lower().strip()
    s = re.sub(r"^(al|ad|ar|as|at|an|az|ash|adh|ath)[\s\-]+", "", s)  # strip article (space or hyphen)
    s = re.sub(r"[^a-z]", "", s)            # drop apostrophes/spaces/digits
    s = s.replace("ee", "i").replace("oo", "u")  # long-vowel spellings
    s = re.sub(r"(.)\1+", r"\1", s)         # collapse remaining doubles
    return s

def build_index(meta):
    idx = {normalize_name(m["name"]): num for num, m in meta.items()}
    for alias, num in ALIASES.items():
        idx[normalize_name(alias)] = num
    return idx

# ------------------------------------------------------------------ feed
def _get(params):
    url = FEED + "?" + urllib.parse.urlencode(params)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=60) as r:
                return json.load(r)["feed"]
        except Exception as ex:
            if attempt == 2:
                raise
            time.sleep(1.5)

def fetch_month(y, m):
    ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
    mind, maxd = f"{y:04d}-{m:02d}-01T00:00:00", f"{ny:04d}-{nm:02d}-01T00:00:00"
    base = {"orderby": "published", "published-min": mind, "published-max": maxd,
            "max-results": PAGE, "alt": "json"}
    f0 = _get({**base, "start-index": 1})
    total = int(f0["openSearch$totalResults"]["$t"])
    entries = f0.get("entry", [])
    start = 1 + PAGE
    while len(entries) < total:
        time.sleep(SLEEP)
        f = _get({**base, "start-index": start})
        page = f.get("entry", [])
        if not page:
            break
        entries += page
        start += PAGE
    seen, uniq = set(), []
    for e in entries:                       # dedupe by post id
        eid = e["id"]["$t"]
        if eid not in seen:
            seen.add(eid); uniq.append(e)
    return uniq, total

# ------------------------------------------------------------------ parsing
def strip_html(s):
    s = html.unescape(s or "")
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def latin_run(term):
    runs = re.findall(r"[A-Za-z][A-Za-z'’ .\-]+", term)
    return max(runs, key=len).strip() if runs else ""

MOSQUE_MAK = {"makkah", "makka", "mecca"}
MOSQUE_MAD = {"madina", "madinah", "madeenah", "medina"}

def classify_categories(cats):
    mosque = prayer = imam = imam_label = ""
    other = []
    for c in cats:
        eng = latin_run(c)
        low = eng.lower()
        if re.match(r"^\d\)", c) or "friday" in low or "salaat" in low or "khutbah" in low \
           or "eid" in low or "eclipse" in low or "istisqa" in low or "taraweeh" in low \
           or "qiyam" in low or "witr" in low:
            label = re.sub(r"^\d\)\s*", "", c).split(" - ")[0].strip()
            words = label.split()
            if words and words[0].lower() in MOSQUE_MAK:
                mosque, prayer = "Makkah", " ".join(words[1:])
            elif words and words[0].lower() in MOSQUE_MAD:
                mosque, prayer = "Madinah", " ".join(words[1:])
            else:
                prayer = label
        elif "sheikh" in low or (eng and len(eng) > 2):
            imam_label = c
            imam = re.sub(r"^sheikh\s+", "", eng, flags=re.I).strip()
        else:
            other.append(c)
    return mosque, prayer, imam, imam_label, other

def category_type(prayer, body, cats):
    p = (prayer or "").lower()
    blob = (p + " " + " ".join(cats)).lower()
    if "taraweeh" in blob or "qiyam" in blob or "witr" in blob:
        return "taraweeh"          # OUT OF SCOPE
    if "eclipse" in blob or "kusuf" in blob or "khusuf" in blob:
        return "eclipse"
    if "istisqa" in blob or "rain" in blob:
        return "istisqa"
    if "eid" in blob:
        return "eid"
    if "friday" in blob or "jumu" in blob:
        return "friday"
    if p in ("fajr", "maghrib", "isha", "'isha", "ishaa"):
        return "daily"
    if "fajr" in p or "maghrib" in p or "isha" in p:
        return "daily"
    return "other"                 # azan, pictures, exclusive, emotional, etc.

def extract_date(title, published):
    for m in re.finditer(r"(\d{1,2})(?:st|nd|rd|th)?\s+([A-Za-z]+)\s+(\d{4})", title):
        mon = m.group(2).lower()
        yr = int(m.group(3))
        if mon in GREG_MONTHS and 2005 <= yr <= 2027:   # ignore Hijri / typo years
            return f"{yr:04d}-{GREG_MONTHS[mon]:02d}-{int(m.group(1)):02d}"
    return published[:10]

AYAH_WORDS = re.compile(r"\b(ayaah|ayah|ayat|aayaat|verses?|v\.?)\b", re.I)
SURAH_WORDS = re.compile(r"\b(surahs?|suras?|surat|sooras?|soorah)\b", re.I)

def parse_segment(seg, idx, meta):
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
    name = re.sub(r"[\d:]+", " ", name)
    toks = [t for t in re.split(r"[\s\-]+", name) if t and t.lower() not in STOPWORDS]
    name = " ".join(toks).strip()
    key = normalize_name(name)
    num, conf = None, ""
    if key in idx:
        num, conf = idx[key], "exact"
    elif key:
        close = difflib.get_close_matches(key, idx.keys(), n=1, cutoff=0.74)
        if close:
            num, conf = idx[close[0]], "fuzzy"
    s = meta.get(num) if num else None
    return {"name": name, "num": num, "canon": s["name"] if s else "",
            "type": s["type"] if s else "", "range": rng, "match": conf}

def split_segments(inner):
    parts = re.split(r"\s*(?:&|\bwa\b|\band\b|\+|;|,|/)\s*", inner)
    return [p for p in parts if re.search(r"[A-Za-z]", p)]

def parse_recitation(body, idx, meta):
    """Try every parenthetical; keep the one yielding the most resolved surahs."""
    best_inner, best_segs, best_res = "", [], -1
    for inner in re.findall(r"\(([^)]*)\)", body):
        inner = inner.strip()
        segs = [parse_segment(s, idx, meta) for s in split_segments(inner)]
        res = sum(1 for s in segs if s["num"])
        if res > best_res or (res == best_res and not best_inner):
            best_inner, best_segs, best_res = inner, segs, res
    return best_inner, best_segs

def sunnah_fixed_flag(ctype, prayer, segs):
    nums = {s["num"] for s in segs if s["num"]}
    if ctype in ("friday", "eid"):
        return True
    if "fajr" in (prayer or "").lower() and {32, 76} <= nums:  # Fri Fajr: Sajda+Insan
        return True
    return False

# ------------------------------------------------------------------ main
def main():
    meta = load_surah_meta()
    idx = build_index(meta)

    rows, unresolved, imam_counter = [], Counter(), Counter()
    months = [(y, m) for y in range(START_YEAR, END_YEAR + 1) for m in range(1, 13)
              if (y, m) >= (START_YEAR, START_MONTH) and (y, m) <= (END_YEAR, END_MONTH)]
    grand_total = 0
    for y, m in months:
        try:
            entries, total = fetch_month(y, m)
        except Exception as ex:
            print(f"  !! {y}-{m:02d} FAILED: {ex}")
            continue
        grand_total += total
        if total:
            print(f"  {y}-{m:02d}: {len(entries)}/{total}")
        for e in entries:
            title = e["title"]["$t"]
            published = e["published"]["$t"]
            body = strip_html(e.get("content", {}).get("$t", "")
                              or e.get("summary", {}).get("$t", ""))
            cats = [c["term"] for c in e.get("category", [])]
            mosque, prayer, imam, imam_label, _ = classify_categories(cats)
            ctype = category_type(prayer, body, cats)
            date = extract_date(title, published)
            inner, segs = parse_recitation(body, idx, meta)
            for s in segs:
                if s["num"] is None and s["name"]:
                    unresolved[s["name"].lower()] += 1
            resolved = [s for s in segs if s["num"]]
            if imam and ctype not in ("other",):
                imam_counter[imam] += 1
            rows.append({
                "date": date, "year": date[:4], "mosque": mosque, "prayer": prayer,
                "category_type": ctype,
                "in_scope": ctype in ("daily", "friday", "eid", "eclipse", "istisqa"),
                "imam": imam, "raw_recitation": inner,
                "surahs": "; ".join(f"{s['num']}:{s['canon']}"
                                    + (f" {s['range']}" if s['range'] else "") for s in resolved),
                "surah_nums": ",".join(str(s["num"]) for s in resolved),
                "makki_madani": ",".join(s["type"] for s in resolved),
                "n_surahs": len(segs), "n_resolved": len(resolved),
                "whole_surah": bool(segs) and all(not s["range"] for s in segs),
                "sunnah_fixed": sunnah_fixed_flag(ctype, prayer, segs),
                "unresolved_names": "; ".join(s["name"] for s in segs
                                              if s["num"] is None and s["name"]),
                "imam_label": imam_label, "title": title, "published": published[:19],
            })

    rows.sort(key=lambda r: (r["date"], r["mosque"], r["prayer"]))
    with open("events_full.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    with open("unresolved_full.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["unresolved_name", "count"])
        for name, n in unresolved.most_common():
            w.writerow([name, n])
    with open("imam_roster.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["imam", "appearances"])
        for name, n in imam_counter.most_common():
            w.writerow([name, n])

    # diagnostics
    scoped = [r for r in rows if r["in_scope"]]
    segs_tot = sum(r["n_surahs"] for r in scoped)
    segs_res = sum(r["n_resolved"] for r in scoped)
    by_type = Counter(r["category_type"] for r in rows)
    by_year = Counter(r["year"] for r in scoped)
    print("\n" + "=" * 64)
    print(f"posts seen (feed totals): {grand_total}")
    print(f"rows written            : {len(rows)}")
    print(f"in-scope events         : {len(scoped)}")
    print(f"surah segments (scoped) : {segs_tot}")
    print(f"  resolved              : {segs_res} ({100*segs_res/max(segs_tot,1):.1f}%)")
    print("\nby category_type:")
    for k, n in by_type.most_common():
        print(f"  {k:10} {n}")
    print("\nin-scope events per year:")
    for yr in sorted(by_year):
        print(f"  {yr}: {by_year[yr]}")
    print(f"\ndistinct imams: {len(imam_counter)} | distinct unresolved tokens: {len(unresolved)}")
    print("Wrote events_full.csv, unresolved_full.csv, imam_roster.csv")

if __name__ == "__main__":
    main()
