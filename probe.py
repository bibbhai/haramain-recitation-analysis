import sys, json, urllib.request, urllib.parse, re
sys.stdout.reconfigure(encoding="utf-8")

BASE = "http://www.haramain.info/feeds/posts/default"

def fetch(params):
    url = BASE + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)

def total(mind, maxd):
    d = fetch({"orderby":"published","published-min":mind+"T00:00:00",
               "published-max":maxd+"T00:00:00","max-results":1,"alt":"json"})
    return d["feed"]["openSearch$totalResults"]["$t"]

def strip_html(s):
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def sample(params, label):
    d = fetch(params)
    f = d["feed"]
    print(f"\n##### {label} (total matching: {f['openSearch$totalResults']['$t']}) #####")
    for e in f.get("entry", []):
        title = e["title"]["$t"]
        pub = e["published"]["$t"][:10]
        cats = [c["term"] for c in e.get("category",[])]
        body = strip_html(e.get("content",{}).get("$t","") or e.get("summary",{}).get("$t",""))
        print("----")
        print("date :", pub)
        print("title:", title)
        print("cats :", cats)
        print("body :", body[:300])

# recent era
sample({"max-results":4,"alt":"json"}, "RECENT (2026)")
# old era (2008)
sample({"orderby":"published","published-min":"2008-02-10T00:00:00",
        "published-max":"2008-02-15T00:00:00","max-results":4,"alt":"json"}, "OLD (Feb 2008)")
# mid era (2015)
sample({"orderby":"published","published-min":"2015-06-10T00:00:00",
        "published-max":"2015-06-15T00:00:00","max-results":4,"alt":"json"}, "MID (Jun 2015)")

# 2) coverage across eras
print("\n=== monthly coverage ===")
for mn, mx in [("2008-02-01","2008-03-01"),("2015-06-01","2015-07-01"),("2025-02-01","2025-03-01")]:
    print(mn[:7], "->", total(mn, mx), "posts")
