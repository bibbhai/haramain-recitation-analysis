"""
Build the per-ayah theme map (the crosswalk's payload).

Primary source: QUL Ayah-Theme (tiles ~99% of the Quran in contiguous segments);
each unique description is classified into our 18 themes by an auditable keyword
ruleset (multi-label + a primary). Supplementary labels come from the Topics
index (ayah_themes_index.json) built earlier.

Outputs: ayah_theme_map.json  ({ "S:A": {"primary": id, "labels": [ids]} })
         theme_descriptions_classified.csv  (audit: description -> themes)
"""
import sqlite3, json, re, csv, sys, os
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

# Auditable keyword ruleset: theme id -> regex alternation of signal phrases.
KW = {
 1:  r"worship (him|allah|the )|oneness|tawhid|no god but|only.*(worship|deity)|divine|attribute|names of allah|lordship|monotheism|glory of allah|majesty of|power of allah|sovereignty|one and only|only god|gods besides allah|deities besides allah|invented gods|other gods besides|besides allah (has|there|no)|no (other )?god besides|true religio|allah is the (one|sustainer|rabb of)",
 2:  r"prophet|messenger|apostle|revelation|revealed|qur'?an|al-quran|scripture|torah|gospel|muhammad|sent down|miracle|prophethood|rasool|rusul|\bnabi\b|the book of allah|word of allah|book.*guidance",
 3:  r"resurrect|judge?ment|hereafter|paradise|\bhell\b|hellfire|\bfire\b|reckoning|afterlife|\bgrave\b|recompense|doomsday|final hour|day of (judge?ment|reckoning|resurrection|accountability|doom)|accountabilit|reward and punishment|the last day|life after death|\bdeath\b|escape from death|has to die|dead to life|the hour\b|hour of doom|scene from the hour|called to account|burden of another",
 4:  r"angel|jinn|satan|devil|iblis|unseen|\bspirit\b|shaitan|shaytan|whisper|slinking",
 5:  r"story of|people of (aad|thamud|noah|lot|midian)|moses|pharaoh|abraham|noah|joseph|jesus|\bmary\b|\blot\b|solomon|david|children of israel|israelite|saleh|hud|shu'aib|zachariah|jonah|adam|calf|the cow|musa|\bnuh\b|ibrahim|ibraheem|yusuf|sulaiman|sulaimaan|dawud|dawood|haroon|\bharun\b|yaqoob|ya'qoob|ishaq|ismail|ayyub|yunus|zakariya|idris|\bisa\b|fir'?on|firaun|talut|namrud|nimrod|queen of sheba|hoopoe|\bbenjamin\b|banu al-nadir|\blut\b|maryem|ilyas|elias",
 6:  r"destroy|destruction|perish|drowned|annihilat|torment.*(nation|people)|wrath|doom of|earlier nations|previous (nation|generation)|punishment of.*(people|town)|scourge|swallowed|stoned",
 7:  r"\bprayer\b|salah|salat|fasting|\bfast\b|zakat|alms|pilgrimage|\bhajj\b|ablution|worship|ritual|supplication|\bdua\b|remembrance of allah|dhikr|qiblah|prostrat|masjid|masajid|mosque|zakah|\bsawm\b|night of qadr",
 8:  r"\bfaith\b|believe|believers|belief|\bpiety\b|\bpious\b|god-fearing|taqwa|sincer|certainty|conviction|the righteous believe|migrat|hijrah|salvation|righteousness|soul pure|right (way|path)|seeks guidance|fear allah|obedience of",
 9:  r"patien|persever|steadfast|\btrial\b|\btest(ed|ing|s)?\b|hardship|adversity|reliance on allah|tawakkul|endure|affliction|trust in allah|after grief|seek allah's help|prescription to seek",
 10: r"repent|forgiv|mercy|merciful|pardon|turn to allah|seek forgiveness|atone|relent|virtues remove evils",
 11: r"character|manners|etiquette|humility|arrogance|honest|\blying\b|\blie\b|truthful|kindness|good (deeds|conduct)|backbit|\benvy\b|\banger\b|modesty|neighbou?r|gossip|slander|boast|conduct|advise|advice|consult|jealous|courteous|greeting|forget yourselves|social welfare",
 12: r"charity|spend in|\bpoor\b|orphan|needy|wealth|usury|interest|\briba\b|\btrade\b|business|\bdebt\b|alms|zakat|spending|provision for the|zakah|sadaqah|infaq|niggardly|distribution of zakah|give in the cause",
 13: r"marriage|marry|divorce|\bwife\b|\bwives\b|spouse|husband|inherit|\bfamily\b|children|parents|kinship|dowry|\bwidow\b|nursing|relatives|conjugal|menstruation|breast feeding|estate|last will",
 14: r"\blaw\b|legal|ruling|permissible|forbidden|prohibit|lawful|unlawful|penalty|retaliation|\boath\b|contract|witness|hudud|punishment for|injunction|commandment|retribution|justice|killing of a human|security deposit|treaties|honored",
 15: r"disbelief|disbeliever|reject (faith|the truth)|hypocri|shirk|associate.*allah|polytheism|\bpagan\b|\bidol\b|\bdeny\b|denier|\bkufr\b|people of the book|\bjews?\b|christian|unbeliev|those who reject|infidel|mock|faithless|transgress|disobedience|covenant|mushrik|munafiq|kuffar|\bkafir\b|astray|misgui|conjecture|forefathers|blind following|sects|divide the religion|deny allah",
 16: r"battle|\bwar\b|\bfight|jihad|\benemy\b|\barmy\b|expedition|spoils|captive|treaty|defen[cs]e|martyr|combat|conquest|mujahid|help the cause of allah|victory comes",
 17: r"creation|heavens and the earth|\bsky\b|\bearth\b|\bsun\b|\bmoon\b|\bstar|\brain\b|mountain|\bsea\b|\bwind\b|night and day|nature|universe|\bcattle\b|\bfruit|signs of allah|natural|created all things|subjected the seas|created.*pair|life cycle|animals for the benefit",
 18: r"reminder|admonition|warning|warn|heedless|gratitude|thankful|ingratitude|ungrateful|mankind|\blesson\b|parable|exhortation|negligen|reflect|take heed|life of this world|worldly life|play.*amusement|respite|common sense",
}
# Supplementary rules to recover the residual unclassified tail (merged into KW).
EXTRA = {
 1:  r"begotten|having a son|only reality|harm.{0,6}benefit|sustenance besides|truer (in promise|than)|words of allah|allah's words|belong to allah|guardian over|close to his devotee|every (and every )?soul|no one (can|other than allah)|recognize your creator|the only reality|directions belong",
 3:  r"call to account|judge between|reward and (their )?punishment|right-hand group|sentence of punishment|righteous will be given|fortunate people|day of your rabb",
 4:  r"seek refuge|guardian angl|\bangl(e|es)\b",
 5:  r"\bcow\b|egypt|state of sleep|waken up|caravan|lessons in this story|kidnapped him",
 7:  r"safa and marwah|symbols of allah|baptism",
 8:  r"\bislam\b|muslim|wants to guide|guidance has come|insha allah|fulfil.{0,6}obligation|matters of religion|die as a muslim|chest to islam|obedience \(islam\)",
 11: r"huquq|rights of (other|human)|in your dealings|jumping to conclusion|collective action|ownership of|decent.{0,8}dress|good word.*bad word|do not be ?friend|behaviou?r of a muslim|investigate|promise.*future",
 13: r"marri|liberty to.*slave|single people",
 14: r"meat on which|name has been pronounced|misuse oaths|trust property|feebleminded|bribe",
 17: r"night a mantle|sleep to rest|made the night",
 18: r"change.{0,8}blessings unless|changes the condition|good talk|matter of amusement",
}
KW = {k: re.compile(v + "|" + EXTRA.get(k, "a\\bz"), re.I) for k, v in KW.items()}
# tie-break priority for choosing the primary when scores tie (specific -> generic)
PRIORITY = [6, 5, 7, 13, 14, 12, 16, 4, 17, 3, 1, 9, 10, 15, 2, 8, 11, 18]

def classify(text):
    scores = {t: len(rx.findall(text)) for t, rx in KW.items()}
    labels = [t for t, s in scores.items() if s > 0]
    if not labels:
        return None, []
    best = max(scores.values())
    top = [t for t in labels if scores[t] == best]
    primary = sorted(top, key=lambda t: PRIORITY.index(t))[0]
    return primary, sorted(labels)

# load Ayah-Theme, dedupe
con = sqlite3.connect(os.path.join(ROOT, "ayah-themes.db")); con.row_factory = sqlite3.Row
seen = set(); records = []
for r in con.execute("SELECT * FROM themes"):
    key = (r["surah_number"], r["ayah_from"], r["ayah_to"], r["theme"])
    if key in seen:
        continue
    seen.add(key); records.append(r)

# classify unique descriptions
# Exact-match overrides for the idiosyncratic residual (the description set is closed).
OVERRIDE = {
    'Allah has said, "In fact, your religion is one religion; I am your Rabb, so fear Me alone"': 1,
    "Allah punishes the wrongdoers and blesses those who dread His eminence": 3,
    "Example of horses who are more grateful to their owners than men to their Rabb": 18,
    "It is Allah Who gives daughters and sons as He pleases": 1,
    "It is not vouchsafed for any human being that Allah should speak to him face to face": 2,
    "Plotting evil recoil none but the author of it and If Allah was to punish people for their wrong doings, He would have not left even and animal around": 11,
    "Seekers of guidance should be given preference in conveying Allah's message": 2,
    "Their false claim and its punishment": 15,
    "Victory of knowledge": 5,
    "When good and bad are treated alike, criminals are appointed as their ringleaders": 11,
    "Wrongdoers are protectors of one another while the protector of righteous is Allah Himself": 1,
}

desc_map = {}
for r in records:
    text = (r["theme"] or "") + " " + (r["keywords"] or "")
    primary, labels = classify(text)
    if primary is None and r["theme"] in OVERRIDE:
        primary = OVERRIDE[r["theme"]]; labels = [primary]
    desc_map[r["theme"]] = (primary, labels)
unclassified = [d for d, (p, _) in desc_map.items() if p is None]

# supplementary topic labels
topic_idx = {}
p = os.path.join(ROOT, "ayah_themes_index.json")
if os.path.exists(p):
    topic_idx = json.load(open(p, encoding="utf-8"))

# build per-ayah map from the tiling
ayah_map = {}
for r in records:
    primary, labels = desc_map[r["theme"]]
    if primary is None:
        continue
    for a in range(r["ayah_from"], r["ayah_to"] + 1):
        key = f"{r['surah_number']}:{a}"
        cur = ayah_map.setdefault(key, {"primary": primary, "labels": set()})
        cur["labels"].update(labels)
        cur["labels"].update(topic_idx.get(key, []))

out = {k: {"primary": v["primary"], "labels": sorted(v["labels"])} for k, v in ayah_map.items()}
json.dump(out, open(os.path.join(ROOT, "ayah_theme_map.json"), "w", encoding="utf-8"))

with open(os.path.join(ROOT, "theme_descriptions_classified.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f); w.writerow(["description", "primary", "labels"])
    for d, (pr, lab) in sorted(desc_map.items()):
        w.writerow([d, THEMES.get(pr, ""), "; ".join(THEMES[t] for t in lab)])

# ---- diagnostics
print(f"unique passage descriptions : {len(desc_map)}")
print(f"  unclassified (no keyword) : {len(unclassified)} ({100*len(unclassified)/len(desc_map):.1f}%)")
print(f"ayahs themed                : {len(out)} / 6236 ({100*len(out)/6236:.1f}%)")
prim = Counter(v["primary"] for v in out.values())
lab = Counter(t for v in out.values() for t in v["labels"])
print("\ntheme distribution across the Qur'an (by ayah):")
print(f"  {'theme':38} {'primary':>8} {'any-label':>10}")
for t in range(1, 19):
    print(f"  {t:2} {THEMES[t]:35} {prim[t]:8} {lab[t]:10}")
print("\nsample classifications:")
for d, (pr, l) in list(desc_map.items())[:10]:
    if pr: print(f"  [{THEMES[pr][:22]:22}] {d[:64]}")
print("\nsample UNCLASSIFIED (need rule tweaks):")
for d in unclassified[:12]:
    print(f"  - {d[:72]}")
