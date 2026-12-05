# Greek Susanna and Bel & the Dragon as Daniel 13–14 (4–5 Dec 2026)

**Asked by the owner** (4 Dec 2026, after the cross-language divergence report showed the Clementine's Daniel 13–14
with no Greek counterpart in the Studio): "Yes, add them".

## What changed

The Studio Greek now prints Theodotion's **Susanna as Daniel 13 (1–64)** and **Bel & the Dragon as Daniel 14
(1–42)**, the text Swete, Brenton and First1KGreek print as separate books. The Clementine Vulgate already prints them
as Daniel 13–14, so the three critical texts can now be compared there.

| File | Change |
| :--- | :--- |
| `studio/catalog.py` | `LANGUAGE_CHAPTER_COUNTS[("greek", "daniel")] = 14` |
| `studio/parsers.py` | `DANIEL_ADDITIONS`: each Greek witness reads chapters 13–14 from its own copy of the separate book (Swete CSV `Sut`/`Bet`, First1KGreek `tlg055`/`tlg059`, Swete Clean `55.`/`59.`, Brenton `50-SUS`/`51-BEL`, Orthodox LXX `SUS`/`BEL`, Rahlfs `SusTh`/`BelTh`; OG-Daniel reads the Old Greek `tlg054`/`tlg058`). Only Greek witnesses; parsed under the separate book's own name, so no Daniel rule touches them. |
| `studio/lexica/versification.py` | Greek inventory `13:64 14:42`; Latin → Greek rules `13:65 = 14:1`, `14:1-40 = 14:2-41`, `14:41-42 in 14:42` (read verse by verse against Brenton's Bel; the Vulgate's 14:42 "Paveant omnes…" has no Theodotion counterpart and is filed with Bel 42). The site prints neither book: both stay extra-site verses, now under the Greek numbering both languages share. |
| `studio/lexica/greek.py` | LXX lemma files for Daniel also try `SusTh`/`SusOG` (offset −12) and `BelTh`/`BelOG` (−13). |
| `studio/lexica/glaux.py` | `EXTRA_BOOK_FILES`: GLAUx `0527-055` (Susanna, CC BY-SA 3.0) and `0527-059` (Bel, CC BY-SA 3.0) read as Daniel 13–14. |
| `studio/lexicon.py` | `LEXICON_FORMAT = 5`: the Greek frequency lexicon is rebuilt with Susanna and Bel counted. |
| `tests/test_daniel_additions.py` | New, 9 tests. `tests/test_stage1_latin.py`: two expectations updated (Greek Daniel has 14 chapters; the Vulgate's 14:1 is now anchored with Bel 2). `tests/test_lexica_versification.py`: coverage measured without the extra-site Susanna/Bel verses. |
| `README.md`, this file | One line in the witness table; this record. Pre-change copies of every edited file: `Website/susanna-bel-2026-12-04/baseline/`. |

## Witness coverage

Voting (one Swete family + Brenton): Swete-Amicarelli 64 / 42 verses, Sixtine/Brenton 64 / 42, the two Swete OCR copies
64 / 36 (First1KGreek's Theodotion Bel stops in verse 36, mid-sentence; their silence casts no vote). Apparatus:
OG-Daniel (Old Greek, 43 / 35), LXX-Orthodox (64 / 42), Rahlfs 1935 (Tier 5, 64 / 42). Codex Sinaiticus has no Daniel.

## Checks

- **Sandbox first** (copy of `studio.db`, SHA-256 `23f39dbd…`): Daniel 13 = 64 verses (45 with apparatus), Daniel 14 =
  42 (37), none flagged for review. 53/64 and 32/42 verses word-identical to the Swete transcription; the others differ
  only by Brenton's verse division (13:13/14, 13:28/29, 13:40/41, 13:61/62, 14:20/21), the transcription's accent slips
  (θὺραν, πὰντα, τὶνος, παιδαρὶοις) and the existing ἴδεν → εἶδεν spelling rule (14:30; still an open owner decision).
  No existing verse changed (92,363 → 92,469 verses).
- **Lexicon impact**: the rebuilt lexicon changes 851 word counts (58 rare words, 4 preferred accent forms). All 516
  Greek chapters whose readings contain an affected word (16,137 verses) were re-collated twice in sandboxes, with the
  old and with the new lexicon: old = new = the live database in every verse. The change alters no existing text.
- **Concordance**: Daniel re-indexed in all three languages. Outside Daniel the word index is unchanged (1,542,491 word
  anchors, identical). Daniel gains 1,994 Greek words (100% lemma-tagged); the Vulgate's 13:65 (Bel 1) is now filed with
  14:1; 13 more Latin words are tagged through the Greek parallel. The one anchor this left empty (`Dan.13.65*`) was
  removed. 33 older empty anchors `Dan.1.22*`–`Dan.1.60*` (no words, no alignments; from an earlier Latin numbering)
  were left as they were.
- **Tests**: see the live verification below.

## Live verification (5 Dec 2026, ~01:00 UTC)

- Live database: 92,363 → 92,469 verses (the 106 new ones all Greek Daniel 13–14, identical to the sandbox
  rehearsal); 3,518 → 3,520 chapters; no existing verse changed; word index outside Daniel identical; `Dan.13.65*`
  removed, nothing else. New snapshot SHA-256 `3c1d5457…` (SQLite backup copy).
- Full test suite: **488 / 488 OK** (the 479 of 24 Nov + 9 new). `tests/test_lexica_versification.py::test_coverage`
  now measures the Greek share mapped to the site without the 106 deliberately extra-site Susanna/Bel verses
  (34,164 / 34,198 = 99.90 %, the same bar of 99.8 %) and checks those 106 explicitly.
- Cross-language report rerun on the new snapshot (`Website/cross-language-report-2026-12-04`): Daniel 13–14 =
  106 verses Theodotion + Clementine have and the MT lacks, 18 short Greek/Latin differences, 1 with manuscript
  evidence, 1 long (the Vulgate's 14:42 "Paveant omnes…"); all 18 named-edition checks found as expected.

## Backup

`data/backups/susanna-bel-pre-20261205T004058Z/` (`studio.db` via SQLite backup, `settings.json`, the format-4
`lexicon_greek.json`, SHA256SUMS). Rollback: restore those three files and the six files listed above from version
control, and delete `Saints-Greek-Critical-Text/04_Providence/31_Daniel/31_Daniel_1{3,4}_Critical_Text.*`.

## Not done

- The Saints Concordance pack and the site plugin data were **not** re-exported (site changes need the owner's yes).
- Nothing was committed: the Studio has uncommitted work from several tools since 18 Nov.
