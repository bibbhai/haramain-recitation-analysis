"""
Build the crosswalk: QUL Topics thematic tree -> our 18 headline themes,
then a per-ayah multi-label theme index. Reports Quran-wide coverage and the
per-theme ayah distribution so the crosswalk can be audited before we join it
to recitation events.

Output: ayah_themes_index.json  ({ "S:A": [theme_ids...] })  + printed diagnostics.
"""
import sqlite3, json, sys, os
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

# Crosswalk: QUL thematic node NAME -> theme id. For any topic, the nearest
# (deepest) ancestor present here decides the theme. Order within file irrelevant.
ANCHORS = {
    # Worship & ritual
    "The Five Pillars of Islam": 7, "Fasting": 7, "Prayer": 7, "Pilgrimage": 7,
    "Purification": 7, "Supplications": 7, "Minor Pilgrimage": 7, "Places of worship": 7,
    "Prostration verses": 7,
    # Charity / wealth / economic justice
    "Alms-tax": 12, "Charity (ṣadaqah)": 12, "Financial": 12, "Interest": 12,
    "Debts": 12, "Business guidelines": 12, "Bribery": 12, "Bequests": 12,
    "Caring for Orphans": 12, "Feeding": 12,
    # Tawhid & divine attributes
    "Belief in Allah": 1, "Divine Qualities": 1, "Allah": 1, "Beautiful Names": 1,
    # Signs in creation & nature
    "Order to reflect on the marvels of his creation": 17, "Signs in creation": 17,
    "Scientific refrences": 17, "Living beings": 17, "Plants and fruits": 17,
    # Prophethood & revelation
    "Belief in Muhammad ﷺ": 2, "Qualities": 2, "Honours bestowed on the Prophet ﷺ": 2,
    "Challenges faced by the Prophet ﷺ": 2, "Scriptures": 2, "Quran": 2, "Torah": 2,
    "Gospel": 2, "Psalms": 2, "Scrolls of Abraham": 2, "Messengers": 2, "Prophets of Islam": 2,
    # Struggle / warfare (the Prophet's battles)
    "Lessons from the life of the Prophet ﷺ": 16,
    # Faith / taqwa / sincerity
    "Basic tenets": 8, "Fate and destiny": 8, "Faith perfected": 8,
    # Disbelief / shirk / hypocrisy / People of the Book
    "Devotion to the one true Allah": 15, "Faith-communities": 15,
    "Pagan practices outlawed": 15, "Objects of worship": 15, "Relegious titles": 15,
    # Resurrection & judgment
    "Day of Judgment": 3, "Day of Judgement": 3, "Record of deeds": 3, "Types of people": 3,
    "Paradise": 3, "Hell": 3, "Death": 3, "Resurrection": 3, "Final Hour": 3, "Regrets": 3,
    # The Unseen
    "Satan": 4, "Jinn": 4, "Angels": 4, "Devils": 4,
    # Family / marriage / inheritance
    "Inheritance": 13, "Marriage": 13, "Divorce": 13, "Adoption": 13, "Separation": 13,
    # Law & legal rulings
    "Legal": 14, "Justice": 14, "Retaliation": 14, "Anti-terrorism law ": 14, "Oaths": 14,
    # Moral character & social ethics
    "Political": 11, "Equality": 11, "Humility": 11, "Decency": 11,
    "Encourging good and forbidding evil": 11, "Kindness to non-muslins": 11,
    "Qualities of the righteous": 11, "Qualities of the wicked": 11, "Major Sins": 11,
    # Repentance / mercy / forgiveness
    "Doors to forgiveness": 10, "Forgiveness": 10,
    # Prophetic narratives / parables / admonition
    "Prophets(25 mentioned by name)": 5, "Other-Stories": 5, "Parabels": 18,
    "Road to the hereafter": 18,
}

con = sqlite3.connect(os.path.join(ROOT, "topics.db")); con.row_factory = sqlite3.Row
topics = con.execute("SELECT * FROM topics").fetchall()
byid = {r["topic_id"]: r for r in topics}

def theme_for(topic):
    """Walk up the thematic tree; nearest ancestor in ANCHORS sets the theme."""
    seen = set()
    cur = topic
    while cur is not None and cur["topic_id"] not in seen:
        seen.add(cur["topic_id"])
        if cur["name"] in ANCHORS:
            return ANCHORS[cur["name"]]
        pid = cur["thematic_parent_id"]
        cur = byid.get(pid) if pid else None
    return None

# per-ayah multi-label index
ayah_themes = defaultdict(set)
mapped_topics = unmapped_with_ayahs = 0
unmapped_names = Counter()
for t in topics:
    ayahs = [a.strip() for a in (t["ayahs"] or "").split(",") if a.strip()]
    if not ayahs:
        continue
    th = theme_for(t)
    if th is None:
        unmapped_with_ayahs += 1
        unmapped_names[t["name"][:40]] += len(ayahs)
        continue
    mapped_topics += 1
    for a in ayahs:
        a = a.replace(" ", "")
        if ":" in a:
            ayah_themes[a].add(th)

# save index
out = {k: sorted(v) for k, v in ayah_themes.items()}
json.dump(out, open(os.path.join(ROOT, "ayah_themes_index.json"), "w", encoding="utf-8"))

# diagnostics
print(f"topics with ayahs mapped to a theme : {mapped_topics}")
print(f"topics with ayahs but UNMAPPED      : {unmapped_with_ayahs}")
print(f"distinct ayahs with >=1 theme       : {len(ayah_themes)} / 6236 "
      f"({100*len(ayah_themes)/6236:.1f}%)")
dist = Counter()
for ths in ayah_themes.values():
    for t in ths:
        dist[t] += 1
print("\nayahs per theme (Quran-wide, multi-label):")
for tid in range(1, 19):
    bar = "#" * (dist[tid] // 25)
    print(f"  {tid:2} {THEMES[tid]:34} {dist[tid]:5}  {bar}")
print("\nTop UNMAPPED topic names (with ayah counts) — crosswalk gaps to review:")
for nm, n in unmapped_names.most_common(15):
    print(f"  {n:4}  {nm}")
