# Gemini Critical Text Studio

**100% Offline-Capable Native Desktop Application & Pluggable AI Gatekeeper for Open-Source Biblical Textual Criticism (Greek · Hebrew · Latin)**

Licensed under the permissive **[MIT License](LICENSE)** so human developers, philologists, and AI coding agents can freely inspect, customize, extend, and overhaul every layer of the system.

---

## Key Capabilities

1. **Runs Natively on Desktop Without Internet (`Tk 9.0` + Python Stdlib)**
   - Zero browser required, zero mandatory pip packages, zero internet required.
   - Ships with a hard **`🔒 Strict Offline Lock`** (enabled by default) that blocks any non-loopback network socket before opening.
   - Double-click **`Launch-Critical-Text-Studio.vbs`** (windowless desktop launch) or run `python app.py`.

2. **Language Priority Architecture (7 Divisions · 70 Books)**
   - **Priority 1 — Greek (`Gemini-Greek-Critical-Text/`)**: 43 Septuagint/Old Greek books + 27 New Testament books, collating primary uncials (`B`, `א`, `A`), Swete, First1KGreek EpiDoc TEI-XML, Sixtine/Brenton, `SRGNT`, `SBLGNT`, `Nestle 1904`, `BHP`, `Robinson–Pierpont`, and `TR`.
   - **Priority 2 — Hebrew (`Gemini-Hebrew-Critical-Text/`)**: Tiberian Masoretic witnesses (`Miqra 'al-pi ha-Mesorah` Aleppo tradition + `Westminster Leningrad Codex` 1008 CE) plus future Dead Sea Scrolls / Samaritan Pentateuch uploads.
   - **Priority 3 — Latin (`Gemini-Latin-Critical-Text/`)**: Early Hieronymian pandects (`Codex Amiatinus` c. 700 CE first-hand `#s` and corrector `#c`) collated against Sixto-Clementine (`1598`) and Vetus Latina witnesses.

3. **Two-Stage AI Brain ("Add vs. Disregard")**
   - **Stage A — Witness Gatekeeper**: Evaluates any future `.txt`, `.usfm`, `.sfm`, `.xml`, `.tei`, `.osis`, `.usfx`, `.tsv`, `.csv`, `.json`, or `.pdf` file you add:
     - **Admits (`ADMITTED`, Tiers 1–4)** clean, open-license, independent manuscripts and editions.
     - **Quarantines (`QUARANTINED_NC`, Tier 5)** copyrighted or `NonCommercial`/`NoDerivatives` files so your Critical Text stays 100% open-source.
     - **Disregards (`DISREGARDED_CORRUPT` / `DISREGARDED_DUPLICATE`)** glued/corrupted exports, wrong-script uploads, and redundant duplicate files.
   - **Stage B — Verse-Level Eclectic Adjudicator**:
     - Groups duplicate digital encodings by **edition family** so two files of the same printed edition never double-vote.
     - Adopts the highest-probability reading into the **Critical Text**, formats substantive variants into the **Critical Apparatus**, and filters orthographic conventions, movable-nu shifts, Koine itacisms (`ἴδεν → εἶδεν`), uncial incipits (`ΕΝ ΑΡΧΗ → Ἐν ἀρχῇ`), breathing OCR errors, and adjacent dittography (`ἡμέρα ἡμέρα → ἡμέρα`) into a transparent **Disregarded Surface Noise** audit log.

4. **Three Hot-Swappable Brain Providers (`studio/brains/`)**
   - `offline_philological` *(Default)* — Deterministic philological, genealogical, and license-auditing engine (100% air-gapped).
   - `local_ollama` — Connects strictly over loopback (`http://127.0.0.1:11434/api/chat`) to local open-weight LLMs (`gemma4`, `llama3`, `qwen`, etc.) with zero internet access.
   - `cloud_gemini` *(Optional when unlocked)* — Uses Google's `gemini-decision-1` (`POST /v1beta/decisions`) for calibrated probabilities and `gemini-4-carbon` / `gemini-4-hydrogen` (`POST /v1/interactions`) for philological commentary.

---

## Quick Start

### Launch Native Desktop GUI
- **Windows Double-Click (No Console Window):** Double-click `Launch-Critical-Text-Studio.vbs`
- **From Terminal:**
  ```powershell
  python app.py
  ```

### Headless CLI (For Batch Runs, Scripts & AI Agents)
```powershell
# Inspect all registered, quarantined, and disregarded witnesses
python cli.py status

# Collate & export chapters offline (writes .md, .json, and .tsv)
python cli.py collate --lang greek --book genesis --chapters 1-5
python cli.py collate --lang greek --book matthew --chapters 1
python cli.py collate --lang hebrew --book genesis --chapters 1
python cli.py collate --lang latin --book genesis --chapters 1

# Gatekeep a newly added witness file offline
python cli.py gatekeep --lang greek --siglum "P46" --title "Chester Beatty Pauline Papyrus" --scope NT --license "CC BY 4.0" --file path\to\p46.txt
```

### Run Automated Offline Test Suite
```powershell
python -m unittest discover -s tests -v
```

---

## Repository Structure

```text
Gemini-Critical-Text-Studio/
├── app.py                              # Native Windows Desktop GUI (Tk 9.0 + HiDPI)
├── cli.py                              # Headless CLI for batch collation & AI agents
├── Launch-Critical-Text-Studio.vbs     # Windowless native desktop launcher
├── Launch-Critical-Text-Studio.bat     # Batch launcher
├── studio/
│   ├── catalog.py                      # 7-Division, 70-Book canon & witness path registry
│   ├── db.py                           # SQLite WAL persistence & initial corpus audit seeds
│   ├── parsers.py                      # Multi-format parsers (Swete, TEI-XML, USFM, USFX, OSIS, CNTR, CSV, PDF)
│   ├── collator.py                     # SequenceMatcher slot aligner & orthographic noise classifier
│   ├── exporter.py                     # Markdown / JSON / TSV local writer + optional gdrive sync
│   ├── engine.py                       # High-level orchestration facade
│   └── brains/
│       ├── base.py                     # Abstract CriticalBrainProvider & data models
│       ├── offline_philological.py     # 100% air-gapped philological & license brain
│       ├── local_llm.py                # 127.0.0.1 Ollama / llama.cpp offline LLM adapter
│       └── gemini_cloud.py             # Optional Gemini 4 + Decision-1 cloud adapter
├── tests/
│   └── test_studio.py                  # Offline unit & integration tests
├── AGENTS.md                           # Architecture & extension guide for AI coding agents
├── CONTRIBUTING.md                     # Developer guide for extending parsers, brains & UI
├── pyproject.toml                      # Standard Python package manifest (zero required deps)
└── LICENSE                             # MIT Open-Source License
```
