# Printed-source follow-up — 17 November 2026

Codex reviewed the previously deferred passages directly through Studio's local engine. No model API was used. Review runs have `offline_locked=True`, use `offline_philological`, and block socket connections. Original witness files remain unchanged; these notes do not represent human locks or a claim of historical originality.

## Confirmed import repairs

**2 Kings 23:31:** the First1KGreek transcription and its Swete Clean derivative begin with `τους γνωριστας om τους Α τα θεραειν om τα A γη pr τη A`. This is apparatus material for verse 24, also present in the XML's proper footnote. [Swete I, p. 797](https://archive.org/download/oldtestamenting01swet/page/n828.jpg) confirms that it is not verse 31. Studio excludes that exact intrusive prefix and marks the missing digital opening with `…`. It does not invent the missing opening or copy it into the OCR witness from the keyed transcription. The full keyed reading remains available. A digital source lacuna remains, so this verse stays marked for review.

**Psalm 88:46/48 (Greek numbering):** [Swete II, p. 334](https://archive.org/download/oldtestamenting02swet/page/n353.jpg) prints `διάψαλμα` after verse 46, not inside verse 48. The OCR transcriptions misplaced it inside the entry misnumbered 88:84. Studio now moves the word back to 88:46, conditional on both exact damaged passages matching. Content alignment still records 88:84 as the source reference for 88:48. The separate marker at verse 49 remains untouched. The keyed copy corroborates the printed placement.

Both repairs are restricted to the two bundled OCR witness IDs and parser types. They leave raw parser results and source files unchanged, are idempotent, and write explicit `versification_notes` into chapter exports. They do not create another edition vote.

## Deferred readings checked against print

| Studio reference | Finding and retained reading | Printed evidence |
| --- | --- | --- |
| Genesis 36:11 | `Σωφάρ, Γοθὸμ` are separate names across the printed page break. Retain the corrected comma spacing and the attested list. | [I, p. 68](https://archive.org/download/oldtestamenting01swet/page/n99.jpg), [p. 69](https://archive.org/download/oldtestamenting01swet/page/n100.jpg) |
| Genesis 36:29 | The printed opening has `οὗτοι ἡγεμόνες`, without `δὲ`. Retain the keyed reading; do not add Brenton's particle merely to harmonize editions. | [I, p. 70](https://archive.org/download/oldtestamenting01swet/page/n101.jpg) |
| 2 Kings 8:6 | Print has one `πάντα` and no extra `τὰ` before `αὐτῆς`: `Ἐπίστρεψον πάντα αὐτῆς τὰ γενήματα`. Retain it. | [I, p. 758](https://archive.org/download/oldtestamenting01swet/page/n789.jpg) |
| 2 Kings 12:10 | The unusual clause `παρὰ ἰαμειβεὶν ἐν τῷ οἴκῳ ἀνδρός, οἴκῳ Κυρίου` is actually printed. Retain the attested clause rather than treating its unfamiliar wording as corruption. Swete numbers this verse 12:9. | [I, p. 769](https://archive.org/download/oldtestamenting01swet/page/n800.jpg) |
| Psalm 70:13 | Print starts at `αἰσχυνθήτωσαν`; `ὁ θεός, μὴ μακρύνῃς ἀπ᾽ ἐμοῦ` belongs to verse 12. Retain the verse division and the edition's wording. | [II, p. 303](https://archive.org/download/oldtestamenting02swet/page/n322.jpg) |
| Psalm 88:48 | No `διάψαλμα` inside this verse; placement is discussed above. Retain the keyed continuous text. | [II, p. 334](https://archive.org/download/oldtestamenting02swet/page/n353.jpg) |

**Edition limitation:** the available scans are volume I dated 1887 and volume II dated 1907. The local First1KGreek headers cite 1901 and 1896 respectively. These pages corroborate the specific readings above; they do not establish that every reading of all those editions is identical. The King's apparatus intrusion is independently identifiable within the local XML itself. This review concerns accurate source representation, not a determination of the original biblical wording.

## Coverage gaps checked

| Entry | Local evidence | Studio behavior |
| --- | --- | --- |
| Greek Proverbs 30 | All three Swete copies end at chapter 29. Brenton has an empty `\c 30` immediately followed by `\c 31`; chapter 31 begins at verse 10. Some material numbered chapter 30 in other traditions occurs in this ordering at 24:22. | Explain the numbering gap and need for a verified crosswalk; do not synthesize a chapter. |
| Hebrew Sirach 1–51 | Neither admitted Hebrew source, MAM nor WLC, contains Sirach. | Explain the missing local transcription; do not imply that no Hebrew Sirach survives. |
| Hebrew Psalm 151 | MAM and WLC each provide chapters 1–150. | Keep the catalogue entry and explain the source gap. |
| Latin Psalm 151 | Both Clementine transcriptions provide chapters 1–150; the loaded Amiatinus transcription is Genesis only. | Keep the catalogue entry and explain the source gap. |

These are 54 unavailable chapter entries, not 54 proven missing passages. The new explanations appear only after all admitted sources fail to provide the requested chapter. A newly imported source can supply coverage normally. Greek Psalm 151 and the available neighbouring chapters remain usable. Hebrew and Latin wording has not been edited.

## Validation and persistence

The complete test suite passed: **108 tests in 32.454 seconds**. New regressions cover scoped and logged repairs, preservation of raw inputs, the Psalm marker's destination, export notes, coverage explanations, and accepting new coverage.

The full Greek rerun processed **1,290 chapters / 34,199 verse records in 327.25 seconds**, with stable code hashes. The before/after comparison found **zero displayed-text changes**, no added or removed verse records, no confidence changes, and only the three intended witness-passage changes (2 Kings 23:31; Psalms 88:46 and 88:48). Apparatus details changed at two verses; the substantive alternative readings remain visible. The only unavailable Greek chapter remains Proverbs 30.

**Six chapters / 208 verses were refreshed in Studio**, with **ten direct printed-source review notes** on the specifically checked verses. The save recorded zero network attempts and preserved human locks, settings, credentials, and source admission/weights. The prior database and existing chapter exports were backed up before saving. The 2 Kings 23:31 digital lacuna retains a review flag. Saving these chapters does not certify all their verses.

- [Full comparison and source evidence](SOURCE-REVIEW-EVIDENCE-2026-11-17.json)
- [Saved chapters, review notes, and backup location](SOURCE-REVIEW-SAVED-2026-11-17.json)

Source images remain in the downloaded temporary evidence directory identified in the evidence manifest. Automatic approval review blocked copying them into the repository, without a specific reason; the source links above remain available.

The previous [corpus review](DIRECT-CORPUS-REVIEW-2026-11-17.md) remains a historical record; this follow-up resolves its six deferred printed-page checks and the apparatus-prefix investigation, while explicitly retaining the digital lacuna and coverage limitations. Reopen an already-running Studio to load the code changes; the saved chapters and review notes are already in its database and exports.
