"""
Inspect the QUL SQLite files once downloaded into the project folder.
Auto-detects which .db is the Ayah-Theme export (table 'themes') and which is the
Topics & Concepts export (table 'topics'), then prints structure to drive the
crosswalk design. Run after placing the .db files here:  python themes_inspect.py
"""
import sqlite3, glob, os, sys
from collections import Counter
sys.stdout.reconfigure(encoding="utf-8")

ROOT = os.path.dirname(os.path.abspath(__file__))

def tables(con):
    return {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}

def find_dbs():
    found = {}
    for path in glob.glob(os.path.join(ROOT, "*.db")) + glob.glob(os.path.join(ROOT, "*.sqlite")):
        try:
            con = sqlite3.connect(path); t = tables(con)
            if "themes" in t:  found["themes"] = path
            if "topics" in t:  found["topics"] = path
            con.close()
        except Exception as e:
            print("skip", path, e)
    return found

def inspect_themes(path):
    con = sqlite3.connect(path); con.row_factory = sqlite3.Row
    rows = con.execute("SELECT * FROM themes").fetchall()
    print(f"\n### AYAH-THEME ({os.path.basename(path)}) — {len(rows)} records")
    print("columns:", rows[0].keys() if rows else "?")
    for r in rows[:4]:
        print(f"  {r['surah_number']}:{r['ayah_from']}-{r['ayah_to']} ({r['total_ayahs']}a)  "
              f"theme={r['theme'][:80]!r}  kw={str(r['keywords'])[:60]!r}")
    spans = Counter(("whole/short(<=3)" if (r["ayah_to"]-r["ayah_from"]+1) <= 3 else "passage")
                    for r in rows)
    print("span profile:", dict(spans))
    con.close()

def inspect_topics(path):
    con = sqlite3.connect(path); con.row_factory = sqlite3.Row
    rows = con.execute("SELECT * FROM topics").fetchall()
    print(f"\n### TOPICS & CONCEPTS ({os.path.basename(path)}) — {len(rows)} topics")
    print("columns:", rows[0].keys() if rows else "?")
    byid = {r["topic_id"]: r for r in rows}
    thematic = [r for r in rows if r["thematic"] == 1]
    print(f"thematic={len(thematic)}  ontology={sum(1 for r in rows if r['ontology']==1)}")
    # top-level thematic nodes (no thematic parent) -> these map to our 18 themes
    roots = [r for r in thematic if not r["thematic_parent_id"]]
    print(f"\nTOP-LEVEL thematic nodes ({len(roots)}):")
    kids = Counter()
    for r in thematic:
        if r["thematic_parent_id"]:
            kids[r["thematic_parent_id"]] += 1
    for r in sorted(roots, key=lambda x: -kids[x["topic_id"]]):
        n_ayah = len([a for a in (r["ayahs"] or "").split(",") if a.strip()])
        print(f"  [{r['topic_id']:4}] {r['name'][:40]:40} children={kids[r['topic_id']]:3} ayahs={n_ayah}")
    con.close()

if __name__ == "__main__":
    dbs = find_dbs()
    if not dbs:
        print("No .db/.sqlite files with 'themes' or 'topics' found in:\n ", ROOT)
        print("Download them from QUL (ayah-theme/62 and ayah-topics/45) into this folder.")
    if "themes" in dbs: inspect_themes(dbs["themes"])
    if "topics" in dbs: inspect_topics(dbs["topics"])
