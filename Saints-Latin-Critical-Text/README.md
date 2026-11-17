# Saints Latin Critical Text

- **Priority Tier:** Priority 3
- **Editorial Scope:** Early Hieronymian Pandects (Amiatinus / Fuldensis), Vetus Latina & Sixto-Clementine
- **Method:** Reasoned Eclecticism over open-license Tiers 1–4 witnesses (Tier 5 NonCommercial/copyrighted editions strictly quarantined).
- **Home Location:** Self-contained inside [Saints Critical Text Studio](../README.md) (`Saints-Latin-Critical-Text/`).

## File Formats per Chapter
- `*_Critical_Text.md` — Scholarly four-section critical edition (Witness Declaration, Continuous Critical Text, Apparatus & Disregarded Noise Log, Verse-by-Verse Rationale).
- `*_Critical_Text.json` — Full structured collation, apparatus, confidence scores, and provenance.
- `*_Critical_Text.tsv` — Clean tab-separated (`Book`, `Chapter`, `Verse`, `Critical_Text`, `Confidence`, `Substantive_Variants`, `Human_Locked`, `Analysis_Flags`) for downstream translation pipelines. `Substantive_Variants` counts apparatus entries (a whole-verse entry included); `Human_Locked` is 1 for human-verified verses; `Analysis_Flags` lists the internal-evidence findings and review flags of the verse.
