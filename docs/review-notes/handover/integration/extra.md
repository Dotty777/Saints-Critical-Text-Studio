DRAFT (main session; final at launch). Decisions already taken - follow them:
1. English check (stats-cache r9): the English check keeps the 2bebbc3 treatment of prepositions (and ἔμπροσθεν, ἐνώπιον,
   ἰδού) as content words; unaccented homograph letters never take a content lemma or gloss. Listed as an OWNER DECISION
   (whether prepositions / GREEK_FUNCTION_FORMS-only forms are function words for the English check). Do not change it.
2. stats-lexical K4 1.c (lexical_diff pairing) was declined by the stats-cache stream with measurements (false impacts on
   accented vs unaccented transcriptions): list it as a follow-up, do not implement.
3. report.py R1 (claiming-rerun resume after SIGKILL) and item 6 (NOTES.txt in versions/records) stay owner decisions /
   follow-ups. R3 (write_compare_book scope reset) was judged present by the output-safety r7 verifier (try/finally).
4. cli-versions V4 residual: a kill during the run-marker write. Check whether output-safety's atomic write_marker (R2)
   now covers it on the integrated tree; if yes, say so (test it with a kill during the marker write); if not, leave the
   fail-closed outcome and list it. A kill inside the records export (registry write_records / withdraw_records) stays
   fail closed and listed (changes_needed_elsewhere 4 of cli r7 is a follow-up, not for this integration unless small).
5. Cross-stream test diffs to apply: cli-versions' proposed tests/test_trilingual_versions.diff (C10/C11; latest copy in
   the cli final report), stats-cache r8 proposal_test_rights.diff (brief J), stats-lexical proposals (brief D).
6. U8 (rights cp1252 console lines in cli.py) is claimed fixed in cli r7: verify it is present and covers every human line
   that can carry manifest text (versions list, versions import summary, pack 'First reason', compare refusal).
7. The owner's and reviewer's translation-QA observations (owner T1-T3, Codex R1-R13, Deut 6:4 / Mark 12:29 distinction,
   reviewer RV1-RV8 for Mark 7:15-20 / Mark 1:2-3, reviewer ED0-ED4 for Deut 6 / 11:13 editions and Matt 22:36-40; 'editorial
   basis unknown' is WITHDRAWN at book level by the reviewer - the English book's stated base is Rahlfs-Hanhart 2006, distinct
   from the Studio's adopted text; cite verse numbers by edition) are records, not owner decisions: no source edition changes; the docs carry them as reviewer notes where the earlier
   checkpoint did.
8. Owner decisions stay pending (licences, Vulgate_HebPs PD label, Sefaria entries, decision 13 closures, R5 exporter
   move, English opt-in licence, ...): nothing is promoted, merged or published.
9. Technical-review items found in the translation-QA round (pre-existing at 2bebbc3; collator / apparatus generation is
   off-limits - do NOT fix, list them in the final report and docs' owner list): Matt 22:39 B (03) alignment (αγαπησισ
   assigned to ὁμοία αὐτῇ, B reported as omitting Ἀγαπήσεις; voting consequence for the δὲ unit left OPEN); Matt 22:37
   Θ (038) recorded as ψυχῇ -> ισχυι with 33 instead of an addition like 13; (Mark 1:2 slot-16 'om.' 5.73 vs 5.61 is EXPLAINED:
   LECTIO_BREVIOR_BONUS 0.12, offline_philological.py:57 / 2772-2776 - not a defect, do not list it); Mark 1:2 Latin .tsv Substantive_Variants 4 vs JSON 'zero substantive divergence'; Deut 6:8 / 6:9
   rationale 'Substantively unanimous' hides the Swete-OCR word loss (shown only in disregarded lines).
   Low-priority export data quality (same handling): John 1:23 Latin Amiatinus 'profeta' / 'propheta' between entries; John
   1:23 Greek W's added clause recorded twice; Matt 11:10 Latin transposition as two add / omit entries; Luke 7:27 γάρ
   addition recorded twice.
   Luke 7:27 apparatus (non-voting; adopted text unaffected): 33 and Θ (038) listed under 'om.' of ἐγώ (slot 6) although
   their strings have εγω; 13 (f¹³) under 'om.' of γάρ although its string reads 'ουτως γαρ'; 𝔓75 absent from the ἐγώ unit.
   Further pre-existing items from the PR #1 verification (Matt 22; list only): Matt 22:37 slot 12 - 33 listed under 'om.' of
   the article before καρδίᾳ although its string has 'εν […] τη καρδια σου' (gap word '[…]' not treated like the lacuna mark
   in apparatus_witnesses.py:450 - likely, not proven); Matt 22:39 slot 2 - αὕτη (WH1881, TCGNT, 565, 892, 13, 1424) folded
   into ὁμοία αὐτῇ by accent-insensitive comparison although the stored SBLGNT reference apparatus treats it as a variant.
   Matt 22 items (22:39 B alignment / δὲ unit, 22:37 Θ, 33 at 22:37 slot 12, αὕτη at 22:39 slot 2): word them against the
   PR state, re-reading the PR head right before writing. Not merged: "proposed in draft PR #1 (head <sha>); the 2bebbc3
   export is unchanged" (2bebbc3 values: 22:39 verse 0.395, δὲ unit 0.403). Merged before the push: "addressed by PR #1
   (merge <sha>)" - drop 'OPEN' and 0.395. Do not apply PR #1 in this integration; the main session merges FETCH_HEAD after
   the gate (brief.md, last section). Owner items from PR #1: whether to accept the 22:39 Greek change (δὲ omitted; NA28 and
   the Studio Latin 'autem' include it; English renders neither); whether to re-pin vendored/public_snapshot.json after the
   export change (snapshot-gated exact-count tests skip as 'local mode' until then). The English check folds the separated
   'ομοια αὕτη' back as orthographic (accent-insensitive keys): list it with the existing 'pronoun contrasts invisible to
   the tools' owner item.
   Also list (pre-existing at 2bebbc3, apparatus-only, unchanged by PR #1): Matt 22:37 700 'ο δε ις̅ ειπεν αυτωι' recorded only
   as ις̅ at ἔφη; D (05) lacks ὁ δὲ with no unit; Matt 22:40 twelve apparatus-only witnesses recorded in both slot 7 and slot 8. Tracked by the owner in
   Dotty777/Saints-Critical-Text-Studio#2 (cite the issue; list, do not fix).
   UPDATE 2026-12-06 15:19 UTC: PR #1 was MERGED into claude/great-maxwell-kzbpt9 (merge 2dd3b49, head 6092e1c). Use the
   merged wording ('addressed by PR #1 (merge 2dd3b49)'; drop 'OPEN' and 0.395) and the owner items that remain: contested
   presentation of the 22:39 δὲ unit, one written rule for Matt 21:29 / 22:39 / 25:22 (+ 14:10, Acts 16:29), snapshot re-pin,
   issue #2. Gate still on 2bebbc3; the main session merges FETCH_HEAD last.
   Wording: the stored B (03) is a CNTR transcription (not INTF); TCGNT and WH1881 are printed editions, not transcriptions.
10. Mark tool-behaviour check (wf_dd817b03-880; list in the final report and docs' follow-up list, do NOT implement unless the
   stats-cache final patch already does): pre-existing wrong-lemma DRAFT notes (Mark 7:20 u0 ελεγον -> ἐλέγχω; 7:15 u0 ουδ ->
   Ουδια; 1:3 u0 ερηι -> ἔρημα, σατε -> Σατι); the rival rule has no word alignment, so English expletive/deictic words
   (there, here, then) can be evidence; quotations: composite citations (Mark 1:2-3) as linked records, dative speaker forms
   (Ἠσαΐᾳ), lxx_only / mt_only stated as relative to the adopted OT text (the export's non-voting OT readings, e.g. Deut 6:5
   καρδίας, are ignored), Swete 'f.'-widened spans flagged. On the integrated tree CHECK: Mark 7:15 u9 (slot 14) no
   english_may_follow_rival_reading; 7:20 u4 no apparatus_translation_impact; no ἐκεῖνα / ἐκεῖναι / ἐκείναις / ἐκείνας
   form resolves to ἐκεῖσε or ἐκεῖ; Mark 1:2 u4 (slot 16) unchanged. Cite unit_index and slot_index together.
