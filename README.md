# Haramain Recitation Analysis

An analysis of 20 years (2006–2026) of Qur'an recitation in the audible daily
prayers at Masjid al-Ḥarām (Makkah) and Masjid an-Nabawī (Madinah) — 48,751
prayer events, 28 imams. The interactive dashboard is **[index.html](index.html)**.

## Questions answered
- Most-recited surahs, overall and per imam
- Makki vs Madani split, proportional to the Qur'an's own composition
- Imam appearances over periods and by mosque
- Most-recited themes, and how the thematic profile changes by year/decade

## Headline findings
- **Eschatology dominates** — Resurrection & Judgment is the single most-recited theme.
- The **thematic profile is remarkably stable** across the whole 20 years.
- Recitation **mirrors the Qur'an's composition** (≈74% Makki); Madani is slightly over-recited (long Fajr surahs).
- A clear **generational shift** of imams between the two decades.

## Pipeline
| Step | Script |
|---|---|
| Scrape recitation logs (haramain.info Blogger feed) | `scrape_full.py` |
| Imam canonicalisation | `imam_canonical.py` |
| Surah/Makki-Madani/imam analyses | `analyze_main.py` |
| Theme crosswalk (QUL → 18 themes) | `build_crosswalk.py`, `build_themes.py` |
| Theme analysis + validation | `analyze_themes.py`, `validate.py` |
| Dashboard data + site | `gen_dashboard_data.py`, `build_site.py` |

Rebuild the site: `python gen_dashboard_data.py && python build_site.py`

## Data sources & scope
- Recitation logs: [haramain.info](http://www.haramain.info/)
- Surah metadata: [alquran.cloud](https://alquran.cloud/)
- Theme tagging: [Quranic Universal Library](https://qul.tarteel.ai/) (Ayah Theme + Topics)

Scope is audible (jahrī) prayers only — Fajr, Maghrib, ʿIshāʾ, plus Jumuʿah/Eid/eclipse.
Taraweeh and sunnah-fixed recitations are excluded from free-choice analysis. Theme
classification is an automated, source-validated first pass. Source datasets are not
redistributed here (see `.gitignore`).
