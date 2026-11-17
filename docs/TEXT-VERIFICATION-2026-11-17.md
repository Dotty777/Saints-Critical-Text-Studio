# Matthew 1:18 verification — 17 November 2026

**Matthew 1:18 is corrected and verified.** Sinaiticus’s first-hand `μνησστευθισησ` is now recorded as a spelling difference against `μνηστευθείσης`, rather than a lexical substitution. The original witness transcription and the printed verse wording are preserved. The separate `γένεσις`/`γέννησις` reading, the Christ/Jesus word order, and the presence/absence of `γάρ` remain in the apparatus.

## Evidence and fix

The local [CNTR Sinaiticus transcription](<../Saints-Greek-Critical-Text/04_Tier4_Ancient_Manuscripts/NT_CNTR_Early_MSS/class 1/01.txt>) has `x{μνησ/στευθισησ} {μνησ/τευθεισησ}` at verse code `40001018`. Its MES documentation distinguishes the first hand from the correction. The parser already retained the first-hand reading correctly. The [online transcription comparison](https://greeknewtestament.net/mt1-18) also prints the doubled-sigma form for Sinaiticus.

The classification combines the existing single/double-sigma convention with ι/ει spelling. It does not extend the rule to λλ/νν tense and word distinctions. The distinct χειμάρρων/χιμάρων words in Micah 6:7 are protected as a counterexample. Spelling-pool logging also retains the actual source form when the displayed spelling comes from another group.

The [verified verse snapshot](MATTHEW-1-18-VERIFIED-2026-11-17.json) contains the printed text, source readings, three substantive units, and the spelling log. This verifies the software’s treatment of the loaded digital evidence; it does not certify historical originality. No manuscript images were inspected.

## Checks and saved state

Six focused tests passed in 16.173 seconds, covering first-hand parsing, combined spelling, preservation of other readings, pooling and logging, the real Matthew apparatus, and the word-order unit. They used temporary data and output directories.

```powershell
python -m unittest discover -s tests -v -k matthew_1_18 -k combined_itacism -k combined_spelling
```

The existing Greek Matthew 1 chapter was regenerated locally with the Textual Analysis Brain and network access locked. Its Markdown, JSON, and TSV exports were refreshed. The database and prior chapter exports were backed up under `data/backups/text-verification-20261117T125301Z/`. Saved settings, API credentials, and human locks were checked and preserved.

## OpenAI connection

**Later diagnosis:** [OpenAI connection investigation](OPENAI-CONNECTION-2026-11-17.md) confirmed `credit_balance_exhausted`, verified model access, and fixed the Studio's error reporting. The user chose to handle billing later. No successful live model review is claimed.

The Studio has a saved OpenAI API key, and the focused request used it. The request returned HTTP 429 (rate limit or API quota reached), so no API model judgment was received. [The request record](OPENAI-FOCUSED-REVIEWS-2026-11-17.json) explicitly marks the Matthew 1:18 units as not reviewed. It must not be counted as an independent model endorsement.

## Broader audit continuation

**Later continuation:** the user authorized direct local review of the remaining corpus without the API. See [Direct local corpus review](DIRECT-CORPUS-REVIEW-2026-11-17.md) for the completed corpus pass, confirmed corrections, saved review notes, and unresolved source questions. The following notes describe the earlier stopping point and are retained as history.

The user narrowed this task to finishing Matthew while Claude continues working in the shared repository. No further corpus-wide verification is being claimed. Broader edits already made remain in the shared working tree for continued review; they were not rolled back over Claude’s concurrent work.

Working notes for continuation:

- The temporary audit directory is `C:/Users/penna/AppData/Local/Temp/saints_spelling_audit_js7r11a6`. `before.jsonl` is the original baseline; the completed `release.jsonl` is an intermediate result, not the current final code. Both contain 34,199 verses across 1,290 available Greek chapters. Proverbs 30 had no admitted verse coverage in both runs.
- The broader work includes numeral-value checks and alignment, logging, protection against borrowing a verse from another chapter, ordinary-word protection in suffix-echo repair, and one-edition handling of omissions. The latest sister-copy phrase-corroboration change still needs a full before/after verification.
- An earlier full suite passed 98 tests. The latest full-suite attempt failed the Joshua 18 test with `KeyError: Swete-Amicarelli` while shared files were being edited. A subsequent isolated local collation contained that witness and kept the correctly located verse. This does not establish a clean full-suite result for the current shared tree.
- The new Joshua phrase assertion also needs punctuation-tolerant comparison: the current display can place a comma after `υἱῶν`. Preserve the substantive wording check when continuing.
- Re-run the complete sandboxed suite and full Greek comparison on a stable source snapshot before signing off the broader changes. The completed Matthew check above is the only final verification delivered by this turn.
