# Direct local corpus review — 17 November 2026

Subsequent work: [printed-source follow-up](SOURCE-REVIEW-2026-11-17.md) checks the six deferred passages below, repairs the 2 Kings apparatus intrusion and Psalm marker placement, and documents the coverage gaps. The record below describes the earlier pass.

Codex continued the review through Studio's local engine with network connections blocked. No OpenAI, Gemini, Claude, or other model API was used. The original witness files were not edited.

## Completed scope

| Local corpus | Chapters processed | Verse records processed | Unavailable catalogue entries |
| --- | ---: | ---: | --- |
| Greek | 1,290 | 34,199 | Proverbs 30 |
| Hebrew | 929 | 23,213 | Psalm 151; Sirach 1–51 |
| Latin | 1,290 | 34,441 | Psalm 151 |
| Total | 3,509 | 91,853 | 54 chapter entries |

These are automated coverage and collation checks, not individual certifications of every reading. Greek received a complete before/after comparison; every continuous-text change from this turn's alignment repair was inspected against the local witnesses. Hebrew and Latin received a coverage/execution pass; no textual emendations were made to them.

Proverbs 30 has no separately numbered chapter in the admitted Greek files. Some corresponding material appears elsewhere in their Proverbs order, including 24:22. The result is a numbering/coverage limitation, not proof that the underlying passage is lost. Missing chapters were not invented or filled from quarantined sources.

## Confirmed alignment corrections

- **2 Kings 14:29:** the OCR copies lacked this numbered verse, and Studio borrowed their Joash passage from 13:13. The correct neighbouring location scores 0.8 against its anchor; the incorrect target scores about 0.615. The neighbour guard now protects strong matches of at least 0.8 that beat the proposed target by more than 0.1. The actual Swete Azarias/Amessias and Brenton Zacharias alternatives remain visible.
- **1 Kings 8:1:** the completion sentence from 7:50 was incorrectly appended to this verse's witnesses. It now stays in 7:50. All four local transcriptions support the corrected chapter opening.
- **2 Kings 23:31:** the witness matrix had borrowed the Josiah verse from 22:1. The properly located reading now supplies the apparatus evidence. Continuous wording is unchanged. Its OCR contains apparatus residue, so this verse is explicitly flagged for further review.
- **Numbers 27:5:** the repair changes initial capitalization to the correctly located keyed witness and corrects the supporting-witness attribution. Substantive wording is unchanged.

The complete Greek comparison for this turn found **three changes to displayed text** (two wording changes and one capitalization change), **four apparatus changes**, and two confidence changes. No Greek NT continuous wording changed. Both full Greek runs had stable source-code hashes.

## Earlier work checked and saved

The comparison against the earlier audit baseline includes shared working-tree changes: 47 displayed-text changes and 571 apparatus changes. These are not all newly authored changes or claims of historical correction. The evidence packet records their source readings and review disposition.

The earlier Matthew 1:18 spelling repair remains intact. Joshua 18:28 retains the attested Benjamin/city-count clause and excludes the borrowed Zebulun phrase. Other saved checks cover detached OCR tails, name transcription, and 31 verses with numeral expansions attested in the loaded witnesses. Different number values and grammatical alternatives remain in the apparatus.

**33 Greek chapters (1,206 verses) were saved through Studio's engine**, with **43 direct local Codex review notes** visible in the witness matrix and exports. Only the specifically noted verses received direct-review notes; saving a chapter does not certify every verse in it. The saved mode is the Offline Philological Brain, and the notes do not claim a successful API review or human verification.

Six earlier changed verses were kept out of this refresh: Genesis 36:11/29, 2 Kings 8:6 and 12:10, and Psalms 70:13 and 88:48. Their readings are documented, but unresolved transcription or verse-division questions need printed-source checking. Genesis 36:11's spacing change is supported; its chapter was withheld because 36:29 also changes under the shared edition policy. These remain follow-up work, not silently accepted corrections.

## Validation and saved evidence

- `python -m unittest discover -s tests -v`: **103 tests passed in 32.184 seconds**, including regressions for both new wording repairs and the previous Matthew/Joshua protections.
- Saved chapter wording was compared with the final sandbox output. Human locks, settings, admission rules, weights, and credentials were preserved. The saved review process recorded **zero network attempts**.
- [Evidence and comparisons](DIRECT-CORPUS-EVIDENCE-2026-11-17.json) contain coverage, source hashes, changed readings, and local witness evidence.
- [Saved chapters and review notes](DIRECT-CORPUS-SAVED-2026-11-17.json) list each refreshed chapter and reviewed verse.
- The database, previous exports where present, and compressed audit snapshots are backed up under `data/backups/corpus-review-20261117T132725Z/`.

An already-running Studio process needs reopening to load the updated alignment code. The saved chapters and review notes are already in its local database and exports. Printed-page/manuscript verification and unresolved readings remain open; this pass does not certify the entire Bible's historical originality.
