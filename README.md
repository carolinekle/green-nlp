# green-nlp

Computational NLP analysis of federal environmental website changes documented by EDGI's [Federal Environmental Web Tracker](https://envirodatagov.org/enviro-fed-web-tracker/).

---

EDGI has manually tracked and annotated over 1,400 significant changes to federal environmental websites since January 20, 2025. This project applies NLP to their dataset to see what computation adds to their existing qualitative work, not to replace manual annotation, but to find patterns across hundreds of documents at once.

---

- Fetched before/after page content for all 1,465 tracked changes using EDGI's own `wayback` Python library (1,463 successful fetches, 99.9%)
- Stored cleaned page text in SQLite
- Ran diff-level analysis, terminology shift detection, and spaCy NER on the corpus

---


**The erasure was front-loaded.** 86% of changes happened in January 2025 alone, concentrated in the week of January 26. By March it was essentially over.

**The terminology substitutions were coordinated.** "Environmental Justice and Equity" was renamed "Population Impacts" across at least 16 EPA pages - transportation, forests, freshwater, agriculture, health, coasts - in what appears to be a single editorial decision applied as a template. FEMA's climate resilience page was renamed "Future Conditions." NOAA's "Climate, Ecosystems, and Fisheries Initiative" became the "Changing Ecosystems and Fisheries Initiative."

**The Inflation Reduction Act was the most removed law in the corpus.** NER identified 63 before-text instances of the IRA that disappeared entirely from after-text. Bipartisan Infrastructure Law (35), Clean Air Act (33), and Clean Water Act (20) followed.

**Specific tools were erased.** EJScreen, ECHO, GREET, MOVES5, and the Global Change Explorer GCX all appear as removed PRODUCT entities in the NER output.

**The most specific finding:** the phrase "inappropriate influence" - a term of art in federal science policy for political interference in scientific findings - was removed from five EPA and NOAA pages simultaneously. Digging into those rows revealed that EPA quietly reverted its 2025 Scientific Integrity Policy to the weaker 2012 version, deleted the history of the update process, and erased the record of 1,700 public comments. NER found this by pattern, not by knowing to look for it.

---

## Limitations

- Dataset is a snapshot - EDGI's December 2025 wave of 80+ EPA climate removals isn't in this export
- Wayback Machine metadata injected noise into the terminology shift analysis
- Base spaCy model misses domain-specific entities like "EJScreen" and "Justice40" - results are a lower bound

---

## Stack

`wayback` · `beautifulsoup4` · `sqlite3` · `spacy` (en_core_web_trf) · `pandas` · `matplotlib`

> **Note:** `data/epa_tracker.db` is not included in this repo (128MB).