# AGENTS.md — Guide for AI Coding Agents & Automated Overhauls

This repository is intentionally structured with zero mandatory third-party dependencies and strict separation of concerns so any AI agent (Antigravity, Claude, Codex, Gemini, Cursor, local agents) or human engineer can safely inspect, test, extend, or overhaul any subsystem.

## Core Design Invariants (Do Not Break)

1. **Offline-First Guarantee**:
   - The app MUST launch and perform full witness gatekeeping, multi-witness collation, eclectic adjudication, human overrides, and `MD`/`JSON`/`TSV` export with **zero internet access**.
   - Any brain or sync module that uses external network sockets MUST check `config.offline_locked` first and raise `PermissionError` when `True`.
   - Local LLM adapters (`studio/brains/local_llm.py`) MUST assert loopback-only hosts (`127.0.0.1`, `localhost`, `::1`).

2. **Open-Source License Quarantine (Tier 5 Guardrail)**:
   - Witnesses marked `QUARANTINED_NC` (Tier 5, such as `CC BY-NC*`, `CC BY-ND`, Deutsche Bibelgesellschaft, Stuttgart, NA28/UBS5) or `DISREGARDED_*` MUST NEVER be ingested into `collate_and_adjudicate` unless a human explicitly overrides their status to `ADMITTED`.

3. **Edition-Family Deduplication**:
   - Multiple digital encodings of the same printed edition (e.g., `Swete_Clean` + `1st1K-LXX`, or `Clem1598-USFX` + `Clem-Saints`) share an edition family in `_edition_family()` (`studio/brains/offline_philological.py`) so their weights combine via `max()` rather than `sum()`, preventing duplicate digital files from outvoting older independent manuscripts.

## How to Extend Key Subsystems

- **Add a New AI Brain Backend**:
  1. Subclass `CriticalBrainProvider` in `studio/brains/your_brain.py` implementing `evaluate_witness()` and `adjudicate_chapter()`.
  2. Register the class in `BRAIN_REGISTRY` inside `studio/brains/__init__.py` and add its `(id, label)` tuple to `BRAIN_OPTIONS` in `app.py`.
- **Add a New Manuscript Format Parser**:
  1. Add a parser function `_parse_<format>(path, book, chapter) -> Dict[int, str]` in `studio/parsers.py`.
  2. Dispatch it in `load_chapter_from_witness()` and `parse_custom_witness_chapter()`.
- **Upgrade the Desktop UI**:
  - `app.py` only talks to `studio.engine.CriticalTextEngine`—never raw SQL or file parsers directly. You can overhaul or replace the Tkinter frontend (e.g., with PySide6/Qt, wxPython, Tauri, or WPF) without touching `studio/*`.

## Verification Command
Always run the offline test suite after any edit:
```powershell
python -m unittest discover -s tests -v
```
