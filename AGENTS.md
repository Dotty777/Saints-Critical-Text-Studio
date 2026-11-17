# AGENTS.md — Guide for AI Coding Agents

Zero mandatory third-party dependencies; `app.py` (GUI) and `cli.py` talk only to `studio.engine.CriticalTextEngine`.

## Invariants (do not break)

1. **Tests never touch real data.** `tests/test_studio.py` sets `CTS_DATA_DIR` and `CTS_OUTPUT_ROOT` to a temp folder *before* importing `studio`. Keep it that way; any new test module must do the same.
2. **Offline first.** Everything except the cloud brain and Drive sync works with no network. Network code must check `config.offline_locked` and raise `PermissionError`; local LLM endpoints must be loopback-only.
3. **Licence quarantine.** `QUARANTINED_NC` / `DISREGARDED_*` witnesses never enter collation unless a human overrides them.
4. **One edition, one vote.** Digital copies of one printed edition share a family in `catalog.EDITION_FAMILIES`; their weights combine by `max()`. Disagreements *inside* a family are encoding differences, not variants.
5. **Never collate a verse against a different verse.** Witnesses are re-aligned to `catalog.VERSIFICATION_ANCHORS` by content (`collator.align_versification`). Do not go back to matching on verse numbers alone.
6. **Witness text = what the source actually says.** Parsers strip markup but must not substitute editorial readings (e.g. Amiatinus `<rdg>`/`<corr>`/`<supplied>`, CNTR corrector readings).
7. **Nothing disappears silently.** Orthographic decisions go to the disregarded log with a reason; verse-level absences go to the apparatus and the verse is printed in `⟦ ⟧`; AI model failures and rejected proposals are written into the rationale.
8. **AI models may only choose attested wording** (`brains.base.check_model_text_is_attested`) and may only make gatekeeper verdicts stricter (`brains.base.apply_model_gatekeeper_opinion`). The Claude review (`brains/claude_review.py`) goes further: it answers by reading number only and is advisory — keep it that way.
9. **Internal evidence is explained, not hidden.** The Textual Analysis Brain (`brains/textual_analysis.py`) adds findings to `ApparatusItem.analysis` (canon, note, which reading it favours/disfavours by canonical key, strength). Weight changes go only through `OfflinePhilologicalBrain._internal_evidence` and must each produce a finding.
10. **Whole-verse repairs stay visible.** Word conservation (`_conservation_fix`) and omission credit (`_omission_credit`) in `offline_philological.py` only ever choose among attested readings, write a note into the unit, compare words with the spelling-tolerant `_conservation_key`, and never reopen a unit decided by an OCR repair or override a decision made by witnesses that really lack the word. Restoring words and omission credit run on the Greek NT only; duplicate removal runs everywhere. Versification repairs in `engine.py` (`_split_merged_verses`, `_spill_split`, `_trim_overlong`, `_resolve_break_lacunae`, `_versification_duplicates`) and in `collator.align_versification` (folding) are logged in `versification_notes`; the anchor's own verses are never removed.
11. **Confidence means something.** `calibrated_unit_confidence` is fitted on the Greek NT; elsewhere it is labelled uncalibrated in the verse's "confidence" finding. Rule-based repairs (OCR, dittography) get 0.9, Hebrew conventions 0.99. Do not go back to averaging raw weights.
12. **One stream map.** `catalog.STREAM_OF_SIGLUM` / `stream_of()` is the only map of witnesses to text streams; the engine and both brains use it.
13. **Print what some witness reads, locally.** In the Greek NT a run of neighbouring variation units whose separately chosen readings no witness has together is decided as a whole (`_attested_run_fix`, canon `alignment: attested combination`). Keep the check; do not let one unit's lemma become another unit's rival word (John 14:7).
14. **OCR repairs need an OCR shape, not just counts.** A genuine rare reading of B occurs once in the corpus, exactly like a garbled word, so `_ocr_word_slip` repairs only changes `_ocr_shaped` accepts (confusable letters, one dropped/added letter, a swap); never preverbs (`_prefix_change`), itacism, movable ν or doubled consonants. Grammar checks (`_subscript_needed`, `_article_agreement_slip`), broken tokens (`_broken_token`), Latin letters (`_latin_letter_damage`) and dittography with loss are the only other repairs, all logged, all limited to a reading of one edition family; `_drop_duplicated_tails` (engine) is Greek OT only.

## Extending

- **New brain:** subclass `CriticalBrainProvider`, register in `studio/brains/__init__.py`, add to `BRAIN_OPTIONS` in `app.py`. Reuse the two guards above.
- **New witness format:** add a book-level parser returning `{chapter: {verse: text}}` to `studio/parsers.py` and dispatch it in `_load_book_cached`. Use `VERSE_ABSENT` ("") for "extant but lacks the verse", `LACUNA_MARK` ("…") for lost text inside a verse, and `⟦…⟧` for verses an edition brackets as later additions.
- **Changing built-in witness descriptions:** edit `seed_default_witnesses()` in `studio/db.py` and bump `SEED_VERSION` so existing databases refresh (rows with `human_override = 1` are left alone).

## Verify

```powershell
python -m unittest discover -s tests -v
```
