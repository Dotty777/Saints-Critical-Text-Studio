# Working review ledger: Round C repairs and translation QA (WORKING NOTES, NOT A FINAL REPORT)

Status, 2026-12-06: these are the integration session's working notes, copied as they stand so the review record is
visible on GitHub. They are not a final report, and nothing in them is an owner decision unless it says so. Nothing
here has been promoted, merged into main or published.

- The code in the same commit is a work-in-progress snapshot of the six Round C repair streams (see the commit
  message). It is not a validation candidate. The checked integration will replace it and this file will be
  superseded by the final report.
- Identifiers such as `wf_...` and agent ids name the review tooling's internal runs. Paths such as `R/...`,
  `cont/...` or `wt/...` refer to the session's scratch folder, not to files in this repository.
- Translation-QA rows (T, R, RV, ED, RL, RM, RX) are reviewer records, not owner decisions; no source edition was
  changed because of them.

---

# Round C integration notes (main session)

## Owner checks to carry into the integration review
- Owner's native-Windows legacy CRLF versions export fixture (owner will retest at the integrated SHA): a legacy CRLF
  versions export rewritten as LF -> its unchanged stale record is removed by its raw-file digest; unrelated notes stay
  byte-for-byte; surviving record / index / marker digests all match. Integration review must exercise this on Linux
  (simulate a CRLF legacy export) against the cli-versions C11 change (report.digest_matches CRLF tolerance) and the
  registry newline="\n" writes.
- Owner's lexical regression (stats-lexical): see stats-lexical/owner_cases.md; separate workflow wf_b07f0e7d-359.

## Cross-stream edits the integrator applies (from changes_needed_elsewhere; re-read finals)
- stats-cache -> cli.py do_english (lemmatizer_report vs status; caches block), test_trilingual_cli assertion.
- stats-lexical -> english.py (gk_ortho -> greek_ortho_key; _content_tokens -> is_greek_function_token; lexical_diff pairing),
  report.py rendering of different_confirmed/unconfirmed.
- tvtms-numbering -> compare.py CompareContext.info() mapping_opinion_parameters; cli.py mapping_opinions_of parameters.
- cli-versions -> tests/test_trilingual_versions.py (offline_locked absent -> True; CRLF test -> lone CR); report.py
  summary_markdown versions diagnostics.
- output-safety -> registry.check_export_target git_work_tree (optional), cli.cmd_versions_fetch message (optional).

## Not applied (owner decision / forbidden file)
- rights-r5 R5: studio/exporter.py lazy `utc_now` import (exporter* is off-limits) -> stays open, owner decision.

## Owner cache check (second message)
- Lemmatizer fingerprint omits pack payload digests -> stale headword on warm build after a headword correction with an
  identical manifest. Routed to the stats-lexical worker (lemmatize.py owner), workflow wf_f35ec356-aa0
  (stats-lexical/owner_cache_case.md).
- Owner confirmed bridge-only cold / warm / independent cold give identical reports and correct reuse flags. Cold bridge
  CACHE hashes differ because the cache serializes pair timings (cache file, not a product file).
- Integrator TODO after the stats-cache stream finishes (its file): add a cold-path determinism test that compares two
  independent direct `bridge build` runs (reports identical; reuse flags built/built), complementing the existing
  `all` then `bridge build` test that warms the cache first. Decide whether bridge cache bytes should exclude timings
  (owner did not ask; mention in report).

## Owner's real-corpus Windows bridge check (as reported by the owner, on exact public checkpoint 2bebbc3)
- Fresh bridge + lemmatizer caches: 87.6 s; reusing both: 8.2 s. Manifest reuse flags false/false then true/true.
- SHA-256 matched (cold vs warm) for the bridge Markdown, summary JSON, decompressed link JSON and summary/bridge.json.
- Owner: this is the unchanged-input baseline; the isolated same-manifest Greek headword correction still proves
  stale lemmatizer-cache reuse on 2bebbc3 (being fixed by the stats-lexical worker, wf_f35ec356-aa0).
- Integration check: after the fingerprint change, an UNCHANGED committed pack must still reuse both caches (no
  needless rebuild), and cold vs warm product files must still match byte-for-byte.

## cli-versions r1 changes_needed_elsewhere (re-read final; apply after owning streams finish)
1. tests/test_trilingual_versions.py (tvtms-numbering owns): test_fetch_is_gated absent -> assertTrue; add lock-off case.
2. same file, StaleExportTests: change_one_newline must change content; add sibling CR LF-only accepted test
   (removed_stale == ['rec-b.json']) -> also matches the owner's legacy CRLF fixture.
3. versions/tvtms.py main() (tvtms-numbering owns): --stats JSON ensure_ascii=True; path line via backslashreplace (C3 cp1252).
4. snapshot.py main() (unowned): json.dump(..., ensure_ascii=True) (C3 cp1252).
5. optional report.py summary_markdown: licence_manifest_problems line (output-safety owns report.py).

## Owner TVTMS Sirach anchors (owner-verified; folded into the running TVTMS continuation wf_593e3ccc-df1)
- cont/owner-tvtms-numbering.md checks A1-A4 (Saints Sir 31:12 L agrees 31:12+13; Sir 32:5 L agrees 32:7; control
  Sir 31:19 L stays flagged (TVTMS 31:22+23 vs Studio 31:22); only the 70 verified alignments of the 87 base flags in
  Sir 31-33 L are cleared). Re-run A1-A4 on the merged tree in the integration review.

## output-safety r2 -> cli.py wiring the integrator applies (cross-stream; cli stream verified against the older underlay)
- Run._cache_path and cmd_versions_fetch: RP.mark_cache_dir(cd, open_only=...) after mkdir (R2-1 blocker coverage for
  versions fetch downloads); tests: local run marks C local_only; open --out C exits 2 naming .trilingual-cache.json;
  versions fetch into F then open --out F exits 2.
- R2-6/V5: call run.check_cache_dir() BEFORE run.make_writer(...) in cmd_compare / cmd_all / cmd_bridge / english.
- Re-read the FINAL output-safety report's changes_needed_elsewhere before applying.

## stats-cache old workflow wf_ab10c193 finished at r2 (e3bc0408); continued sparse as wf_ae725740-ac6 (r3..r5)
- Major (cross-stream, integrator applies): stats-cache-r2/proposal_cli.diff + proposal_test_cli.diff (cli.py do_english:
  fixed lem_from text, greek_lemmatizer_status from ectx.lemmatizer_report, cache state in run.caches
  ["english_greek_lemmatizer"]). Verifier r2 measured with it: english joel cold/warm 7/1 and cold/no-cache 7/1
  (manifest.json only). Brief now tells r3+ verifiers to re-verify it on a scratch tree rather than count it against the stream.
- Routed to stats-lexical (lemmatize.py owner) via its brief: L-C1 corrupt/deep lemmatizer cache -> compare exit 1;
  L-C2 reused pre-pack_rights lemmatizer keeps old fingerprint. Proposal stats-cache-r2/proposal_lemmatize.diff.
  If stats-lexical closes before picking these up, the integrator applies the reconciled proposal and the review checks it.
- r3 in-stream: bridge.Link.from_dict strict field types; docstring reflow. Docs §16 known-limits line: main session.

## Trial combination (main session, sparse worktree wt/trial-int at 2bebbc3 + latest patches as of ~15:20:
## rights r2 c777dc93, output-safety retry-r2 d20aac86, cli sp-r2 8676a76d, stats-cache r2 e3bc0408,
## stats-lexical owner-r1 3865d549, tvtms sp-r2 d4aa7052)
- All six apply with plain `git apply --index`, no conflicts (disjoint files).
- Run 1 (verbose, 90-min cap): stopped by the cap inside test_trilingual_rights
  CompareLibraryPackTests.test_open_contexts_refuse_derived_and_local_parts. That test alone: 6 s on trial and on base.
  Run 2 (fresh run dir, faulthandler dumps every 300 s): 808 tests in 1281 s, no stall. Cause of run 1's stall unknown;
  load ~10 on 4 CPUs, memory-pressure counters show earlier stall time. Not reproduced; re-check on the integrated tree.
- Run 2 failures (3), all expected:
  * test_trilingual_cli.TestSubprocess.test_no_database_and_no_engine: sparse-only artefact (no Saints-*-Critical-Text
    under the worktree; subprocess uses the worktree's own exports root). Passes on full checkouts (TVTMS r2 verifier).
  * test_trilingual_versions StaleExportTests.test_one_changed_newline_after_a_downgrade_fails and
    SwordSyntheticTests.test_fetch_is_gated: the cli-versions cross-stream test edits (items 1 and 2 above) not yet applied.

## GATE LEDGER (latest round meeting: both verifiers ok, no blocker/major, owner checks pass)
- stats-cache: sp-r3.patch sha 4a418803916b49ab... (wf_ae725740 r3; attack: 3 minor + 1 cosmetic; regress: 2 non-b/m).
  Cross-stream cli.py proposal re-verified by the r3 attack verifier. Round 4 running for minors; use r4 only if it
  also meets the gate, else r3.
- tvtms-numbering: sp-r3.patch sha 160cf38e498a418a... (wf_593e3ccc r3; both verifiers owner_checks_pass A1-A4 true,
  no blocker/major). Round 4 (the continuation's last) running; use r4 only if it also meets the gate, else r3.

## Owner P5 (hc path) and owner's staged Windows English check
- Owner reported (Windows, 2bebbc3): 5x τάχει {G1722} + 5x ἔλυσεν {G3089} -> τάχει [9189,1.0,5,"hc"]. Added as P5 to
  cont/owner-stats-lexical.md. Main-session probe (Linux): base reproduces; sp-r2 9929618b gives τάχει [None,1.0,5,''],
  ἔλυσεν [11283,1.0,5,'prefix']. Re-run main-p5/p5.py on the integrated tree.
- Owner has staged a standalone English cold/warm/no-cache output check on Windows for the stats-cache cli.py proposal
  (proposal_cli.diff). Integration review must run the Linux equivalent (english --book joel --include-local-only:
  cold vs warm and cold vs no --cache-dir: only manifest.json may differ).

## Owner's pinned Joel Windows baseline on 2bebbc3 (as reported by the owner; not a main-session measurement)
- Both Joel inputs taken from existing 9bd952d7 Git objects; matched the pinned blob hashes.
- Local-only `english --book joel`: 40.6 s cold, 4.2 s warm, 32.0 s with no cache directory.
- Cold vs warm and cold vs no-cache each changed the same four files outside manifest.json: TRILINGUAL-SUMMARY.md,
  the Joel detail JSON, summary/english-33-joel.json, summary/english.json. Warm summary says `loaded`; cold and
  no-cache say `built`.
- Owner will repeat this exact canonical comparison on the next gated SHA.
- Expected on the integrated tree (stats-cache english.py + proposal_cli.diff): only manifest.json differs in both
  comparisons. Main-session Linux evidence so far (scratch trees, verifier-measured): stats-cache r2 tree alone ->
  per-book English report identical cold/warm/no-cache, summary files still differ; r2 + proposal -> 7 identical,
  1 differing (manifest.json). Re-measure on the integrated tree with the same command, all four named files listed.

## Owner's snapshot fixture for the cli round-4 gate (as reported by the owner; Windows; added as owner check 3 in
## cont/owner-cli-versions.md before cli repair r4 started)
- 168 initial open products from the pinned Vulgate Hebraica CrossWire input + generated Psalms comparisons.
- Public 2bebbc3: with the original versional source omitted, `versions list --out` exits 0 and rewrites 6 products;
  `all --out` exits 0 and rewrites 160. Plain `versions list` without --out still works.
- Required at the next SHA: both write commands refuse with the original input absent and leave all 168 products
  byte-for-byte unchanged. Owner runs it with the complete isolated Windows suite once the gated SHA is on GitHub.
- Integration review: Linux equivalent (fixture with --hebps-zip + --accept-crosswire-pd-label, then the two write
  commands without the input: refuse, every sha256 unchanged; plain list exit 0), plus the cli r3 major repro.
- stats-cache: sp-r4.patch also meets the gate (wf_ae725740 r4: both verifiers no blocker/major). Ledger now r4; r5 (last) running.
- tvtms-numbering: FINAL sp-r4.patch sha 304b4ef72bd71575 (wf_593e3ccc done; r4 both verifiers A1-A4 pass, no blocker/major; 3 minors on describe() reason strings, 3 cosmetic). Ledger now r4.
- P5 main-session probe on stats-lexical sp-r3 (28990a7aa08cfca6): τάχει [None,1.0,5,''], ἔλυσεν [11283,1.0,5,'prefix'] (holds).
- stats-lexical: sp-r3.patch sha 28990a7aa08cfca6 meets the gate (wf_ff101427 r3: both verifiers owner_checks_pass incl. P1-P5 and the cache check, no blocker/major). r4 (last) running for minors; use r4 only if it also meets the gate.

## rights-r5: r4 (4817818b) attack verifier 4 blockers + 4 majors (exemption holes). Stopped wf_f1e4032b at the start
## of repair r5; relaunched as wf_12b36268-019 (repair r5 from sp-r4, max_round 7) with the ROUND-5 SCHEMA DIRECTIVE
## (known keys and value forms from real inputs only; anything new closes; duplicates and over-deep nesting close).

## Usage-limit interruption (Dec 5 ~20:00 UTC to Dec 6 04:00 UTC) and retry
- Failed with "monthly spend limit": rights repair r5 (wf_12b36268), stats-lexical repair r4 (wf_ff101427),
  cli-versions verify r4 x2 (wf_90d8ae9e), output-safety verify r4 x2 (wf_2d53df2a), stats-cache verify r5 x2 (wf_ae725740).
- Saved partial diffs (never verified): rights-r5/partial-sp-rights-r5-repair-r5.diff (dacd3af8cc8b),
  stats-lexical/partial-sp-stats-lexical-repair-r4.diff (982c9fb942e2); briefs point the retried repairers at them.
- Resumed all five with resumeFromRunId at 04:05 UTC Dec 6; each replayed its cache to the failed step.

## Owner's independent translation QA (read-only; as reported by the owner; for the English-fidelity / comparison review)
Owner checked the committed Studio exports at 2bebbc3 and the English files pinned by english_sources.json at
Greek-Translation 9bd952d (blob hashes matched).
- T1 Deut 6:5: Studio Greek διανοίας supports "mind"/"understanding"; both pinned Saints English formats read "heart".
  Hebrew לְבָבְךָ and Latin corde support "heart" in their own columns. Owner's editorial suggestion for an English
  draft expressly following the Studio Greek: "with all your mind, and with all your soul, and with all your strength."
  Required: flag the edition-specific difference for human review; the lexical bridge must NOT silently harmonize it.
- T2 Mark 12:30 (companion control): Greek and pinned English both list heart, soul, mind, strength.
- T3 Mark 12:33: Greek and pinned English list heart, understanding, strength; Studio Latin separately includes
  "ex tota anima". Preserve the Latin-only item when comparing those v33 rows.
- No source edition changes for this handoff (read-only observations).
Main-session confirmation (Linux, read-only): local research/english/{Deuteronomy,Mark}.txt and english-site/
{deuteronomy,mark}/verses.json have exactly the pinned git_blob_sha1 values (d6c12be3, eb8309b4, fa0a9b90, 2e0f4c9e).
Committed exports: Greek Deut 6:5 'ἐξ ὅλης τῆς διανοίας σου'; Hebrew 'בְּכׇל־לְבָבְךָ'; Latin 'ex toto corde tuo';
English (both formats) 'with all your heart, and with all your soul, and with all your strength.' Greek Mark 12:30
καρδίας / ψυχῆς / διανοίας / ἰσχύος; 12:33 καρδίας / συνέσεως / ἰσχύος; Latin 12:33 corde / intellectu / anima /
fortitudine; English 12:30 heart / soul / mind / strength, 12:33 heart / understanding / strength.
Integration review: run english (deuteronomy, mark) and compare (deuteronomy 6, mark 12) on the integrated tree and
report exactly how T1 and T3 appear (status, lexical relation, whether flagged for review, Latin-only item kept);
compare with 2bebbc3 (main-session base probe in work/roundc/owner-tq/).

## Codex independent editorial review (REVIEWER OBSERVATIONS, not owner decisions; as forwarded by the owner)
Scope stated by the reviewer: Studio 2bebbc3 exports + Greek chapter JSON apparatus; pinned Saints English 9bd952d,
both formats compared by hash and verse. Qualifies the owner's first handoff (T1/T3 above).
- R1 Deut 6:5: Greek adopts διανοίας ("mind") but its apparatus explicitly lists καρδίας ("heart") as a Greek variant.
  English (both) "heart" = Hebrew, Latin and that Greek variant; editorial basis unknown. Suggest "mind" for a
  rendering expressly following the adopted Greek, or an edition note if "heart" is retained.
- R2 Mark 12:33: adopted Greek heart / understanding / strength = English; Latin adds ex tota anima, but the Greek
  apparatus records readings with ψυχῆς, so "Latin-only" holds only for the displayed adopted columns. No Hebrew Mark
  export exists. Mark 12:30 is a separate four-term saying.
- R3 Deut 6:6 Greek + English "in your heart and in your soul"; Hebrew and Latin heart alone.
- R4 Deut 6:7 Greek and Hebrew speak of the words; Latin meditaberis differs from English "speak of them".
- R5 Deut 6:8 Greek ἀσάλευτον / English "immovable before your eyes" vs Latin movebuntur inter oculos tuos; Hebrew
  לְטֹטָפֹת בֵּין עֵינֶיךָ ("as frontlets between your eyes").
- R6 Deut 6:9 Greek plural houses and gates; Hebrew singular house, plural gates; English keeps Greek plural houses.
- R7 Lev 19:17 same διάνοια / לבב / cor contrast as Deut 6:5, but both English forms say "in your mind" -> evidence for
  an editorial CONSISTENCY QUERY, not a universal word-replacement rule.
- R8 Lev 19:18 English keeps Greek "your hand" in the vengeance clause; Hebrew and Latin lack the hand.
- R9 Mark 12:31 adopted Greek matches Lev 19:18 from ἀγαπήσεις to σεαυτόν; Latin amicum (Lev 19:18) vs proximum (Mk 12:31).
- R10 Mark 12:32 Greek εἷς ἐστιν (God implicit), English "He is one", Latin names Deus.
- R11 Mark 12:34 English "thoughtfully" fits νουνεχῶς; Latin sapienter.
- R12 (owner follow-up, same review) Deut 6:4: both English formats include "in the wilderness"; adopted Greek keeps the
  introductory passage but lacks ἐν τῇ ἐρήμῳ, which the Greek JSON records against an omission; Hebrew and Latin begin
  directly with the call to hear. Keep the rest of the Greek introduction; only the wilderness phrase goes up for an
  edition-specific note.
- R13 (same follow-up) Mark 12:29 Greek Ἄκουε, Ἰσραήλ ... "our God", as pinned English; Studio Latin adopts Deus tuus
  with noster in its apparatus; Deut 6:4 Latin reads Deus noster.
- Reviewer recommendations: review notes for Deut 6:5 and Mark 12:33 (and the Deut 6:4 wilderness phrase); retain the
  checked English text in the new rows; Hebrew Torah parallels are CROSS-REFERENCES, never a Hebrew textual witness for
  Mark. All observations apply to the pinned editions. No source edition changes.
- Main-session check of R12 so far: Greek Deut 6:4 apparatus slot 13 lemma 'om.' [Swete-Amicarelli, 1st1K-LXX,
  Swete (B/A/א)] over 'ἐν τῇ ἐρήμῳ' [Sixtine/Brenton, LXX-Orthodox (Οʹ)], weight 0.93 vs 0.84, confidence 0.28 (verse).
  Pinned English extracted from Greek-Translation 9bd952d git objects into work/roundc/codex-ed/pinned/ (blob hashes
  equal the pins, incl. leviticus/Leviticus.txt 9cacb8bc and leviticus/verses.json 579aa009).
- Main-session measurement (Linux, base 2bebbc3, `english --book deuteronomy --book mark --include-local-only`, default
  options, 1 min 47 s; output work/roundc/owner-tq/base/english):
  * Deut 6:5 -> one `apparatus_translation_impact` finding (lemma διανοίας [mind] vs reading καρδίας [heart],
    lexical_relation "different", draft note names both glosses). NOT harmonised (relation stays "different").
    But NO `english_may_follow_rival_reading` flag: καρδίας is a single apparatus-only witness (LXX-Orthodox (Οʹ)),
    and RIVAL_RULE suppresses such readings unless that witness is the English's stated base (Deuteronomy English
    states none). The pack files διάνοια (11000), not καρδία (10329), under Deut 6:5. `base_difference_lexical`,
    which would catch "heart", is OFF by default (LEXICAL_CHECK_DEFAULT = False, english.py:215).
  * Deut 6:4 -> one `apparatus_translation_impact` (lemma om. vs ἐν τῇ ἐρήμῳ, Sixtine/Brenton + LXX-Orthodox; not
    singular). No rival flag: ἐν is a preposition (no evidence) and the pack gloss of ἔρημος is "deserted", which the
    English "wilderness" does not match.
  * Mark 12:29-34 -> apparatus findings only (incl. 12:33 'om.' vs 'ψυχῆς καὶ ἐξ ὅλης τῆς' [RP2018, TR, 13, 700, A ...]
    and 'και εξ ολης της ψυχης' [1424]); no rival or lexical findings.
  => OPEN ITEM for the integration review / owner (not fixed in Round C): at 2bebbc3 the default English check shows the
     Deut 6:4 and 6:5 variants only among the generic apparatus findings (340 in Deuteronomy) and does not say that the
     English agrees with the variant. Possible remedies (owner decision; none applied): a curated edition-review note
     list, a rival flag for singular apparatus-only witnesses limited to verses whose English contains the variant's
     gloss, or turning base_difference_lexical on for these books. Leviticus baseline: pending (English for Leviticus is
     absent from research/english; run from the pinned 9bd952d extraction).
  * Leviticus baseline (same options, English from the pinned 9bd952d extraction: source leviticus/Leviticus.txt,
    git_blob_sha1 9cacb8bc..., pinned_match true; 16 s): Lev 19:17 and 19:18 have NO findings of any kind (English
    "mind" agrees with the adopted διάνοια; no Greek apparatus impact recorded there). Book totals: 212 apparatus
    impact, 12 rival, 16 undetermined, 16 name, 14 number, 1 English-without-Greek.
  * Compare baseline (same options; `compare --book deuteronomy --chapter 6` 3 min 52 s, `compare --book mark
    --chapter 12` 29 s; output work/roundc/owner-tq/base/cmp-*):
    - Deut 6:4: Greek apparatus line shows om. [Swete x3] | ἐν τῇ ἐρήμῳ [Sixtine/Brenton, LXX-Orthodox], "Hebrew support
      0/2, Latin support 0/2". (English is not part of compare.)
    - Deut 6:5: Greek apparatus line shows διανοίας [4 witnesses] "Hebrew support 1/1, Latin support 0/1" | καρδίας
      [LXX-Orthodox, apparatus-only] "Hebrew support 1/1, Latin support 1/1" -> the statistical heb-grc bridge counts
      לבב as support for BOTH (διάνοια and καρδία are both bridge partners), so Hebrew does not discriminate; Latin cor
      supports καρδίας. lat-grc unmatched lemmas list "Latin only: cor 'heart'" and "Greek only: ... διάνοια 'mind'"
      (contrast visible). heb-grc lists neither (bridge pairs לבב with διάνοια) - statistical pairing, labelled as such.
    - Mark 12:33: Hebrew row `missing_data` / language_lacks_book (no Hebrew Mark, as the reviewer says). lat-grc
      unmatched: "Latin only: anima 'soul'" -> the Latin item IS preserved/surfaced. The displayed Peshitta row reads
      ܡܢ ܟܠܗ ܠܒܐ ܘܡܢ ܟܠܗ ܪܥܝܢܐ ܘܡܢ ܟܠܗ ܢܦܫܐ ܘܡܢ ܟܠܗ ܚܝܠܐ (heart, mind, SOUL, strength), so "Latin-only" is true only of
      the three adopted language columns, not of the displayed versions either. The Greek ψυχῆς readings are NOT shown
      in compare by default (NT Greek apparatus needs --include-nt-apparatus); they do appear in the English check's
      apparatus findings and in the Greek export.
    - Mark 12:29: Latin "Dominus Deus tuus, Deus unus est" (also Deus for the second κύριος); Peshitta ܐܠܗܢ "our God".
      Compare does NOT flag ἡμῶν vs tuus: pronouns are not content lemmas (tool limitation, not a defect claim).
    - Mark 12:32: "Latin only: deus 'God'" surfaced (matches R10). Mark 12:30: Latin adds "Hoc est primum mandatum"
      (Latin only: mandatum, primum) - compare surfaces it.
- Read-only verification workflow wf_e5cef093 (13 agents: exact-text + adversarial lens per passage group, tool-behaviour
  code reader, next-passages checker, synthesis that re-checked every lens disagreement in the files). Full result:
  work/roundc/codex-ed/verify_result.json. Scope: Studio 2bebbc3 exports (clean tree), pinned 9bd952d English.
  * Every reviewer claim (R1-R13, owner R12/R13) is supported by the files; several need SCOPING (all to the adopted texts):
    R12 Deut 6:4: 'the Greek lacks it' = adopted text only; ἐν τῇ ἐρήμῳ is read by Sixtine/Brenton (admitted voting witness,
      weight 0.84, the file's versification anchor) + LXX-Orthodox; omission adopted at 0.529 ('Close to a coin flip');
      verse confidence 0.28 but needs_review false. JSON note string names only Sixtine/Brenton (witness list has both).
      Pinned English changes.json v6-4 "Retained after English editorial reading"; HTML note 14 says Brenton puts the
      preface at the end of 6:3 -> an edition note must name the verse division it follows.
    R1 Deut 6:5: καρδίας is recorded from ONE non-voting witness (LXX-Orthodox, weight 0.0); all 4 voting witnesses read
      διανοίας; verse confidence 0.99. 'Editorial basis unknown' is too strong at book level: pinned source-checks.json
      declares Rahlfs–Hanhart 2006 (provisional, user-authorized); changes.json v6-5 'thy heart'->'your heart' "inherited
      source reading retained"; HTML note 15 claims "The Greek here has heart, whereas Brenton prints mind" but sits
      under earlier notes "not all independently rechecked". What Rahlfs reads at 6:4/6:5 is NOT verified (no RH text here).
    R2/T3 Mark 12:33: 'Latin-only' = adopted texts only. Greek slot 18 ψυχῆς καὶ ἐξ ὅλης τῆς [RP2018 (Byz), TR (KJTR) voting,
      weight 1.32, + 9 non-voting]; slot 8 [1424]; D (05) and 33 have ψυχ- in witness_readings with NO apparatus entry
      (apparatus undercounts 12 vs 14); slots 17/18 list the same addition twice. Peshitta (displayed) also has soul.
      -> export-data observations for maintainers (voting/export code is out of scope here; nothing changed).
    R13 Mark 12:29: Greek apparatus also has ἡμῶν ] σου [1424, Ψ] (0.0); Latin noster only from Amiatinus (0.0); Latin
      Mark has a single admitted witness (Clem1598-USFX); second clause Latin 'Deus unus est' vs Deut 6:4 'Dominus unus est'.
    R9: Greek match is word-for-word but not byte-identical (Ἀγαπήσεις/ἀγαπήσεις, '.'/'·'); Latin also sicut/tamquam.
    R10: Greek apparatus has θεός (TR prints 0.6; 13, 565, 700, D, Θ) -> adopted Latin Deus matches a rejected Greek reading.
    R4: Latin does speak: 'et narrabis ea filiis tuis' (first clause); divergence is 'meditaberis in eis'.
    R5/R6: two Greek witnesses (1st1K-LXX, Swete (B/A/א)) lack ἀσάλευτον / οἰκιῶν ὑμῶν, filed by the Studio as encoding
      loss ('disregarded'); Latin 6:9 'in limine, et ostiis domus tuæ' (singular house, no gates).
    R7: consistency query stands but evidence differs (Lev 19:17 has no apparatus entry; Deut 6:5 has καρδίας 0.0); both
      English renderings inherited (word-study-changes 'in thy mind'; changes v6-5 'thy heart'); Mark 12:30 'mind' makes
      Deut 6:5 the outlier (interpretation).
    English TXT and verses.json agree EXACTLY for every row checked; chapter 'Editorial note:' lines exist only in the .txt.
  * Tool behaviour (TA/TD refuted, TB/TC qualified): see the main-session baseline above; in addition no mechanism carries
    an edition-scoped review note; needs_review is not propagated past exports.py; compare has no Latin apparatus and hides
    NT Greek apparatus by default; quotations Markdown omits NT Latin and MT-agreement categories carry no
    'cross-reference, not a witness for the NT verse' label (Hebrew is never placed as Mark's text). Pronoun contrasts
    (ἡμῶν/σου, noster/tuus) are invisible to all three tools. -> OWNER DECISIONS (not implemented in Round C).
  * Named next passages (checked read-only): Matthew 22:36-40 (English follows adopted Greek; 'with all your' vs Mark
    'with your whole'); Luke 10:25-28 (keeps order heart/soul/strength/mind and ἐξ->ἐν shift: 'from your whole heart' vs
    Mark 12:30 'with your whole heart'); Deut 11:13, 18-20 (11:13 English 'all His commandments' - no counterpart in any
    adopted column: Greek none, Hebrew/Latin 'my'; 11:19 'in the house' vs 6:7 'in your house'); Galatians 5:14.
    Named, not checked: Romans 13:9, James 2:8, Matthew 19:19, Deut 10:12, 30:6, 4 Kgdms 23:25, Joshua 22:5.
  * Reviewer-suggested note rows (NOT owner decisions; no source edits): Deut 6:4 (+ Mark 12:29 Latin in the same note),
    Deut 6:5, Mark 12:33; low priority Mark 12:30, 12:32, Lev 19:18/Mark 12:31 neighbour/neighbor spelling, Deut 6:8, 6:7.
  * Unresolved: Rahlfs–Hanhart readings at Deut 6:4/6:5; which verse division the 6:4 note cites; whether the 6:8/6:9
    two-witness gaps are encoding losses; Tier-5 sources not checkable in open exports; where an edition note would live.

## cli-versions after round 4 (wf_90d8ae9e done at max_round 4)
- sp-r4 5f2f3e76...: owner checks 1-3 PASS (incl. the owner's snapshot fixture rule: refuse + byte-identical), but
  attack verifier: 3 blockers (id reuse after a no-registry run rewrites manifest.json; locked-file rerun leaves new
  Markdown beside old JSON; scope vouched for after its record-naming JSON deleted) + 1 major (take-out on a wrong/broken
  Targum folder or in-place update). Regress: 3 minors. NOT gated.
- Continued as wf_5f37d622-80f (repair r5..r7) with a ROUND-5 DESIGN DIRECTIVE (I1 record ledger merged forward; I2 scope
  completeness from the run marker; I3 interruptions never delete; I4 positive knowledge for take-out; I5 canonical LF;
  I6 accumulation across shells = owner decision) appended to cont/cli-versions.json.

## stats-cache GATED at sp-r5 (wf_ae725740 done)
- sp-r5.patch sha256 5b7028c696ea315664ec71cb69bdc65076b545b16ca6bc2c50a4ac71211c48bc: both r5 verifiers worktree_ok, owner
  checks pass, no blocker/major. Outstanding minors (each with a verifier prototype fix): (1) a pair emptied of all links
  with candidates left as built is reused; (2) a reused cache with stats in another key order (incl. Bridge.build with
  reversed pairs, or re-saved sort_keys) gives different product bytes -> relevant to the owner's warm==cold Joel check
  in non-default cache states. Cross-stream proposals unchanged: sp-stats-cache-repair-r4 proposal_cli.diff (51ddf7dc...)
  and proposal_test_cli.diff (a9d01925...).
- Optional polish round r6 launched (wf_4a5b16b5-d1d, max_round 6) for those two minors; integrate r6 only if it also
  meets the gate, else r5.

## output-safety after round 4 (wf_2d53df2a done at max_round 4)
- sp-r4 52f6bbf3...: owner checks PASS, both verifiers worktree_ok; 1 major (OneDrive/WOF/dedup reparse placeholders of the
  writer's own products make every rerun into an open --out fail - a FALSE REFUSAL on Windows) + 9 minors (mostly false
  refusals from name-only rules above --out, e.g. a Peshitta/Vulgate_HebPs ZIP in /tmp blocking the docs' mktemp flow;
  bind mount of an input sub-folder; trailing-dot names; byte-identical English outside the fetch layout). NOT gated.
- Continued as wf_2814b500-6f6 (repair r5..r6) with a ROUND-5 DIRECTIVE (F1 refuse only name-surrogate reparse points;
  F2 provenance not names above --out: fetch marker or pinned size+sha256; content+layout below; F3 fail closed on
  unstat-able entries; F4 mount points below --out; F5 partial items fixed or listed as owner decisions).

## rights-r5 after round 5 (wf_12b36268 continues to r6/r7)
- sp-r5 d70c1198...: both verifiers owner checks PASS. Attack: 4 blockers (accepted-but-unjudged fields: unread
  sections, first-status-key-wins, free text in path fields, strings in Sefaria 'schema' nodes) + 5 minors. Regress: 1
  major (OVER-CLOSURE: one extra key in the owner's LICENCE_MANIFEST.json closes all Targums - 21/25 extra-field variants
  43/6 -> 0/49 - and the CLI gives no reason; the schema's field names come from the simulation) + 1 minor (rebuilt pack
  refused as 'pack_manifest_unreadable' with no field named).
- Brief steering appended (ROUND-6 NOTE S1-S4: close the accepted-but-unjudged class; S5: keep fail-closed, make every
  schema closure visible and actionable, docs list of accepted fields). Over-closure stays an OWNER DECISION (13):
  needs the owner's real LICENCE_MANIFEST.json field names.

## stats-lexical round 4 (wf_ff101427)
- sp-r4 sha 5f3100a65011...: attack verifier owner checks PASS (P1-P5 on the real Greek pack: P5 τάχει -> [None,1.0,5,''],
  ἔλυσεν -> [11283,1.0,5,'prefix']), no blocker/major; minors: stale exports-scan fingerprint in a long-lived process;
  _covers ignores the headword index; known out-of-stream items. Regress verifier pending.
- INTEGRATION RISK (attack cosmetic): english products are not byte-identical between a cold run and a run that reuses the
  LEMMATIZER cache (params key order; status text in standalone english). The owner's Joel check expects only
  manifest.json to differ cold vs warm vs no-cache -> must be measured on the integrated tree; if it fails, fix by a
  sorted/canonical params order (lemmatize.py, this stream's file) or the stats-cache english.py status text, re-verified.
- stats-lexical GATED at sp-r4 (5f3100a65011741410cbe17951c32ad4278edc024263caebc2cde273ebdd4164): both verifiers worktree_ok,
  owner checks pass, no blocker/major. Outstanding minors: stale exports-scan fingerprint; _covers ignores headwords;
  manifest says lemmatizer cache reused after a failed rewrite (cli.py change needed - integrator); effects on English /
  quotations / compare numbers unmeasured; Num 8:12 'different (not confirmed)'; Psalms 9:36 'same lemmas' without a
  function-word note. Cosmetic: lemmatizer-cache warm vs cold english bytes differ (Joel risk, above).
- Optional polish round r5 launched (max_round 5; brief ROUND-5 POLISH, byte identity first); integrate r5 only if it
  also meets the gate, else r4.
- Main-session dry run (scratch GIT_INDEX_FILE, no worktree, 06:30 UTC): on 2bebbc3 the gated tvtms sp-r4 (304b4ef7),
  stats-cache sp-r5 (5b7028c6), stats-lexical sp-r4 (5f3100a6), then stats-cache proposal_cli.diff (51ddf7dc) +
  proposal_test_cli.diff (a9d01925) and tvtms proposal_cli_compare.diff (2463354a) all apply cleanly in that order
  (12+ files). cli.py proposals still to be merged with the cli-versions patch when that stream gates (expect overlap).

## stats-cache FINAL = sp-r6 (wf_4a5b16b5 done, 06:46 UTC)
- sp-r6.patch sha 17ceadd8c3b9815bfd6d4ef524166929f870c8a80e891ef9adf20d38f6e6ae9b meets the gate: attack + regress
  verifiers worktree_ok, owner checks pass, no blocker/major. Supersedes sp-r5 (5b7028c6) in the integration order.
- Fixed: r5 #1 emptied pair reused (candidates bounds from stored ranks + 1:1 link rule); r5 #2 stats key order reached
  product bytes (STATS_ORDER normalisation in Bridge.__init__); docstring on platform math.log differences.
- Outstanding minor (attack): the new candidate bounds are not pinned by tests - two plausible regressions that would make
  warm runs refuse valid caches pass the module. Cosmetic: tests/test_trilingual_english.py leaves its
  cts_trilingual_english_tests_* sandbox in TMPDIR (already at base). Still reused by design: emptied pair with candidates
  also restated to 0; candidates exactly at the highest-rank sum (docstring limit).
- Re-run the dry-run apply order with sp-r6 in place of sp-r5 before integration.
- Dry run repeated (scratch index trial4, 06:50 UTC): on 2bebbc3, tvtms sp-r4 (304b4ef7), stats-cache sp-r6 (17ceadd8),
  stats-lexical sp-r4 (5f3100a6), proposal_cli.diff (51ddf7dc), proposal_test_cli.diff (a9d01925),
  proposal_cli_compare.diff (2463354a) apply cleanly in that order: 14 files, +5121 / -206.

## cli-versions round 5 repair done (wf_5f37d622, 06:5x UTC); verifiers attack+regress r5 running
- sp-r5.patch sha a16403c0c1c64e43cdd3dd4c69e77750cd67b1d5aeb630b06cc1924d1d97ef9b. Fixed P1-P5, P7, cosmetic; P6 (I6
  accumulation) docs_only + owner decision 8; I3 residue partial (SIGKILL between writes fails closed, no in-place resume).
- Repairer's owner checks: synthetic owner_checks.py 21 PASS / 0 FAIL; owner check 3 on real inputs PASS. (Verifier
  results pending.)
- Cross-stream (integrator, unless output-safety continues): carried r4 items 1-3 (test_trilingual_versions.py diff
  sp-cli-versions-repair-r5/proposed/test_trilingual_versions.diff c948ddd0...; tvtms.py/snapshot.py main()
  ensure_ascii); item 5 sefaria.py stable ids (recommended); item 6 report.py NOTES.txt in versions/records refused (owner
  check 2b CLI variant). NEW report.py (output-safety file) R1 claiming-rerun resume after SIGKILL, R2 atomic writes
  (tmp + os.replace), R3 write_compare_book scope reset in finally, R4 output_sizes counts record-ledger.json as
  'versions summary'. cli fails CLOSED without them. Plan: R2-R4 as integrator edits verified in the integration review;
  R1 is a design change -> list as follow-up / owner decision unless trivial to make safe.
- New owner decisions in r5: 2 (fail-closed without inputs incl. `all` and `versions list --out`; no take-out flag), 3
  (English folder without a readable file for the book now refused), 4 (incomplete scopes refused), 5 (legacy folders
  without a record ledger refused for open runs: one rewrite per legacy folder), 6 (take-out needs positive knowledge), 7
  (claiming run still refuses unverifiable records), 8 (I6 accumulation fail-closed).
- Dry run with cli sp-r5 (trial5 index): tvtms sp-r4, stats-cache sp-r6, stats-lexical sp-r4, cli-versions sp-r5,
  proposal_cli.diff, proposal_test_cli.diff, cli-versions proposed/test_trilingual_versions.diff apply cleanly.
  tvtms proposal_cli_compare.diff: compare.py / test_compare / test_cli hunks apply (offsets); its ONE cli.py hunk
  (mapping_opinions_of) conflicts because cli sp-r5 added a `given_file` parameter and an `elif src == "given"` branch.
  Integrator merge: keep the cli-versions signature/docstring + given branch, then add
  `params = getattr(ctx, "opinion_parameters", None); if params: out["parameters"] = params` before the warnings
  block, and extend the docstring with the parameters sentence.

## stats-lexical r5 polish repair done (wf_fe82befd); verifiers attack+regress r5 running
- sp-r5.patch sha 704be9fa4196b39ceabce17094a4b8a7efcb3708694e796f2ea7ccd2673e62ae (supersedes sp-r4 ONLY if it gates).
  Fixed: stale exports listing fingerprint (r5-1), _covers checks the headword index (r5-2), params sorted in
  Lemmatizer.__init__ (r5-3 in-stream half). Num 8:12 kept 'different (not confirmed)' (keys two edits apart; one-edit
  rule measured, not adopted). Lemmatizer cache bytes unchanged (c059f1c8b4be = r4).
- Repairer's Joel result (tree P = this patch + stats-cache sp-r6 english.py + proposal_cli.diff + proposal_test_cli.diff +
  the r5 proposals): english --book joel --include-local-only cold / warm / no --cache-dir differ in manifest.json only.
  To be re-measured by the main session on the integrated tree.
- New cross-stream proposals (sp-stats-lexical-repair-r5/): proposal_report.diff 07ba920c (report.py; "MUST land with
  this patch": function words differ, spelling pairs with basis, repeated lemmas, undetermined text, summary sentence),
  proposal_test_report.diff c16932ae (test_cli renderer test), proposal_cli_cached_build.diff 20030622 (cli
  Run._cached_build: reused/sha only when saved; cache_status), proposal_english_cache_status.diff 5376de99 (english.py on
  top of stats-cache sp-r6), proposal_snapshot_zlib.diff dfa197a6 (snapshot.pack_fingerprint unreadable:error).
  Still REQUIRED from r4: english.py _content_tokens judges function words by form (changes_needed_elsewhere 1.b).
- Full dry run trial6 (tvtms sp-r4, stats-cache sp-r6, stats-lexical sp-r5, cli sp-r5, output-safety sp-r5 + all
  proposals): everything applies except (a) tvtms proposal_cli_compare cli.py hunk (merge noted above) and (b)
  stats-lexical proposal_report.diff: output-safety sp-r5 already rewrote the lexical rendering in report.py
  (FUNCTION_WORDS_DIFFER_TEXT, LEXICAL_RELATION_TERMS, lexical_relation_definition() reading compare.LEXICAL_BASIS).
  Integrator merge: keep output-safety's structure; add PAIR_BASIS_TEXT + spelling-pair and [repeated: ...] rendering
  and the undetermined wording; check LEXICAL_RELATION_TERMS agrees with the r5 'counted with repeats' rule; run
  proposal_test_report's test and the output-safety tests on the merged report.py.

## rights-r5 round 6 repair done (wf_12b36268, ~07:0x UTC); verifiers attack+regress r6 running
- sp-r6.patch sha 17cd7762e6ea9e50b28602ad98b1d34475e967cfb54f325e56cd783a9b318677. Fixed r6-1..r6-9 (S1-S4 class rules:
  unread sections/containers close, disagreeing status fields close, path fields must be '.json' paths, 'schema' node
  strings judged, base64-shaped text, phrasing gaps, HTML licence markup, pack schema words, RecursionError).
  r6-10 (owner LICENCE_MANIFEST over-closure, major) PARTIAL: stays fail-closed (owner decision 13) - needs the owner's
  real key names (owner check (a), PowerShell key-names-only read). r6-11 (rebuilt pack with new 'measured' counter
  closes every stream) judged not_a_problem by the repairer (fail-closed by design; listed under decision 13).
- Cross-stream: R5 exporter.py import move (FORBIDDEN file for streams; owner decision), test tightening after it;
  --tvtms path gate (exports.gate_paths on the supplied path; CLI/TVTMS loader); docs_proposal (a)-(e); NEW cli.py
  _print_versions + versions import summary: print the reason when the Targum licence manifest is invalid (S5
  visibility) - integrator applies (cli.py is the cli-versions stream's file).
- Owner checks to hand over: (a) real LICENCE_MANIFEST.json key names (expected with matching keys: 49/49 rows, 44
  open, 5 local_only), (b) native Windows cp1252 compare refusal, (c)/(d) full-checkout tests.
- Dry run: rights sp-r6 (exports.py, pack.py, sefaria.py, test_trilingual_rights.py) applies cleanly on top of trial6 (all other patches + proposals): 26 files, +20010 / -551.

## output-safety GATED at sp-r5 (wf_2814b500, ~07:1x UTC); optional polish r6 running (max 6)
- sp-r5.patch sha eda3a57cbdb4015ff87a3964f911d30eb4b95712815e4a1661555b03f767474d (quotations.py, report.py,
  test_trilingual_output_safety.py): attack + regress verifiers worktree_ok, owner checks pass, no blocker/major.
- Outstanding minors (attack): CRLF/BOM-only English copy not recognised; loose CrossWire module files without mods.d;
  compressed/nested copies not inspected; manifest.json exempt; bind mount of an input sub-folder (already on base).
  (regress): AppleDouble '._' companion of a book .json.gz makes an open rerun fail (simulated macOS exFAT/SMB);
  NEW REFUSALS vs base - the pinned Saints English or a real CrossWire ZIP directly in the work folder refuses every
  open run beside it, and the test suite breaks when TMPDIR holds a ZIP (decision 13(b) family); English opt-in
  CTS_TRILINGUAL_ENGLISH_OPEN=1 does not lift the refusal for English kept beside --out although the message recommends
  it. Cosmetic: the 'move <file> into a folder of its own' advice is already met by the refused layout.
- The continuation loop runs repair r6 because minors remain (the script stops only on zero problems or max round).
  Integrate sp-r6 only if it gates; otherwise sp-r5. Either way the 'new refusals' minor must be reported to the owner
  (it can affect their Windows work-folder layout) and checked on the integrated tree (full suite with a ZIP in TMPDIR).
- stats-lexical r5 ATTACK verifier (704be9fa): worktree_ok, owner checks pass. 1 major, OUT OF STREAM: a failed lemmatizer
  cache save is recorded as reused with the old sha in the manifest (cli.py Run._cached_build; the same since r3, rated
  minor at r4). Verifier confirmed the fix in scratch tree P: proposal_cli_cached_build.diff + proposal_english_cache_status.diff
  -> {'reused': False, 'cache_status': 'built_not_saved'}, no hash. Minors: english cold/warm bytes need the out-of-stream
  english.py/cli.py pieces (fine in tree P); report.py summary sentence + Ps 9:36 note (proposal_report.diff); corrupt
  deflate -> exit 1 (proposal_snapshot_zlib.diff; same at base). Cosmetic: _covers docstring overclaims (count-preserving
  edits reused); Num 8:12 'two edits' rests on the key's ου encoding.
  DECISION (main session): treat the major as a MUST-APPLY integration item (cli.py is the cli-versions file; integrator
  applies the verified diffs and the integration review re-runs failsave_cli.py on the merged tree). stats-lexical r5 is
  used if its regress verifier shows no in-stream blocker/major; otherwise sp-r4 (whose gate stands) with the same
  integration items.

## rights-r5 round 6 ATTACK verifier (17cd7762): owner checks PASS; NOT gated
- Blocker: a row nested inside another row is never read -> its NC licence/exclusion is lost and the text reaches open
  output (10 shapes; `versions import` exits 0, `versions list` shows open). PREDATES 2bebbc3 (also at base and on the
  case-insensitive mount) -> the pushed checkpoint has this leak too; must be stated in the report.
- Major: 'Licence: https://example.org/our-terms' (link with a scheme) stays open (r6-7 rule covered scheme-less links only).
- Minors: two target attributes judged on the first; phrase/word gaps; cp1252 crash in `versions list --include-local-only`
  with non-cp1252 label text; name-licence row with a status closes with a wrong reason; excluded/NC rows the matcher can't
  tie beside a kept CC0 row ignored (predates); compare traceback when a pack file's 'language' names another stream
  (predates). Prototype fixes: sp-rights-r5-verify-attack-r6/proto_fix.diff (classification unchanged on real inputs).
- Steering appended to cont/rights-r5.json (ROUND-7 NOTE C1 consumed-node rule, C2 licence-stated links, C3 keep
  classification + controls, C4 out-of-stream diffs). r7 is the continuation's last round (max 7).

## cli-versions round 5 REGRESS verifier (a16403c0): owner checks PASS; NOT gated (3 majors = fail-closed dead ends)
- (1) 2bebbc3 folders with a records export refused by every command incl. identical reruns and take-out (fresh --out
  only); (2) after a source refresh + re-pin no command/sequence updates a folder with export + comparisons; (3) refusal
  advice ping-pongs. Minor: 2/689 suite tests fail (test update outside the stream). Cosmetic: ledger counted as
  'versions summary'; check_previous_output docstring; docs on `versions fetch --allow-network` / missing settings.json.
- Steering appended to cont/cli-versions.json (ROUND-6 NOTE U1-U5: rewriting settles for records the run loads open and
  trusted; `all` claims versions-records so one command settles a folder; advice re-judged before printing; legacy
  no_ledger seeded from pinned digests; re-run all scenarios). Attack verifier r5 still pending.

## stats-lexical FINAL = sp-r5 (wf_fe82befd done, ~08:0x UTC)
- 704be9fa4196b39ceabce17094a4b8a7efcb3708694e796f2ea7ccd2673e62ae: regress verifier worktree_ok, owner checks pass, no
  blocker/major; attack verifier owner checks pass, its one major is out of stream (cli manifest 'reused' after a failed
  save) -> MUST-APPLY integration items proposal_cli_cached_build.diff + proposal_english_cache_status.diff (verified in
  tree P), re-run failsave_cli.py on the merged tree. Regress minors: report.py proposal not landed; english status
  text (integration items); bridge rounding (below). Verifier incident: the regress verifier's pkill cut the attack
  verifier's owner_cache_cli_all run; checked: the attack verifier re-ran it (07:30, 1450/1450 warm == cold, complete).
- NEW DEFECT (pre-existing at 2bebbc3, bridge.py = stats-cache file): cold vs warm compare/all products differ on real
  data (Ruth 1:5 lat-heb partners: rounded dice in the cache vs exact dice cold at the partner_dice_ratio threshold).
  Owner acceptance (warm == cold products) fails for compare/all. Reopened stats-cache as round 7 (problems file
  cont/stats-cache-problems-r7.json; ROUND-7 NOTE K1-K3 in cont/stats-cache.json).
- rights r6 REGRESS verifier (17cd7762): owner checks PASS; 1 major = S5 visibility (one extra key in the owner's
  LICENCE_MANIFEST.json closes all 49 Targums; open CLI output gives no reason and no remedy; the 39-variant probe: 31
  close all 49). Fix split: remedy sentence in schema_problem (rights files, r7 repair has it in its problems list);
  CLI printing of invalid_manifests in human stderr + --json, open mode too -> routed to the cli-versions r6 brief as U6
  (cli.py owner). Minors: rebuilt pack refused with only 'pack_manifest_unreadable'; new phrases close real-shaped PD
  files whose notes state no restriction. rights r7 repair (last round) started.
- cli-versions r5 ATTACK verifier (a16403c0): owner checks PASS; 3 more majors: (a) interrupted take-out by `versions list
  --out`/`all` cannot be completed (advertised rerun refuses; withdrawn-opt-in text stays); (b) a byte-identical copy of a
  kept Targum file ('Mikraot Gedolot - Copy.json') takes the base id and `versions list --out` deletes 4 output files
  whose source the run still holds open (real data); (c) a truncating write of TRILINGUAL-SUMMARY.md (simulated ENOSPC)
  is neither restored nor registered and the message claims nothing changed. Minors: English reports not tied to source
  content; legacy-folder take-out (overlaps regress major 1). cli r6 repair started 08:1x with all 6 majors + U1-U6.
  Related root causes outside cli.py: sefaria.py id assignment (rights file; stable ids recommended since r4) and
  report.py non-atomic writes (output-safety file; R2) - integrator considers them if r6/r7 do not close the cases.
- Routed stats-lexical's english.py / bridge.py / test_english items (1.a-1.e, 3.a, 3.b, 7) to the stats-cache r7 brief
  as K4 (english.py and bridge.py are stats-cache files; stream active). If r7 misses them, r8 or the integrator.
- Trial integration (sparse wt/trial-c6, 08:15 UTC): every current patch + mechanical proposals apply; hand merges done
  (mapping_opinions_of; report.py: kept output-safety wording "; function words differ" / "lexical relation undetermined",
  added PAIR_BASIS_TEXT, "; possible spelling pair(s): ..." and " [repeated: lemma xn]"; adapted the stats-lexical
  renderer test to that wording). Full suite running there.

## stats-cache round 7 repair done (wf_17ce5c71, ~08:4x UTC); verifiers r7 running
- sp-r7.patch sha 1d22d11237fe82e4e894108ce9bf7f2de6fc5c3770e604c128eec0a6c1b749ba. KEY FINDING: the Ruth 1:5 cold/warm
  partner flip reproduces only WITHOUT the stats-cache bridge.py (2bebbc3: 58 partner sets differ between a build and
  its round trip). The stream's partner rule is already exact since r3 (Fraction dice from stored integers; stored
  4-decimal scores only checked), so the stats-lexical r5 regress verifier measured the base bridge.py. r7 measured
  compare --all cold vs warm 1,433 identical / 1 (manifest.json), and 2bebbc3 cold vs r7 cold 1,433 / 1 (0 rows differ).
  r7 added tests pinning the candidate bounds (1500 seeded trials) and the english test sandbox cleanup.
- K4 (stats-lexical's english.py/bridge.py items, appended ~08:20) was NOT picked up by the r7 repairer (it had already
  read the brief). The r7 verifiers read the brief with K4; r8 (max) can take it, else the integrator applies it.

## output-safety round 6 repair done (wf_2814b500, ~08:4x UTC); verifiers r6 running
- sp-r6.patch sha 291e30cf6a418811e5e49072cc850c8e1d8d25df3c6730ca017c7fcdd853d660: fixed R6-1..R6-6, R6-8, R6-C (CRLF/BOM
  English copies, CrossWire module text files without mods.d, compressed/nested copies, manifest.json checked, bind mount
  of an input sub-folder, AppleDouble, English opt-in lifts the beside-out refusal, advice wording). R6-7 (new refusals
  vs base: Saints English or a CrossWire ZIP directly in the work folder; test suite with a ZIP in TMPDIR) docs_only +
  owner decision 13(b) + test precondition (fixtures item 4).
- Cross-stream items routed: registry.check_export_target + cli mark_cache_dir + check_cache_dir order -> cli-versions
  brief U7; bridge heal/refuse caches lacking pack_rights -> stats-cache brief K5; test_rights sandbox precondition ->
  rights brief C5; fixtures + test_cli precondition -> integrator; LEXICAL_BASIS consistency satisfied by stats-lexical
  sp-r5 compare.py. Owner decision (R4-6): open --cache-dir inside a local-only output folder (relaxes a refusal; not done).

## Trial integration wt/trial-c6 (sparse; 2bebbc3 + tvtms sp-r4, stats-cache sp-r6, stats-lexical sp-r5, cli sp-r5,
## output-safety sp-r5, rights sp-r6 + every mechanical proposal + the two hand merges), full suite 08:25-09:05 UTC
- `python -m unittest discover -s tests` (faulthandler every 300 s), env-sparse.sh: Ran 1405 tests in 2399 s (load from 6
  parallel verifiers); failures 3, errors 2, skipped 298. No stall: 8 faulthandler dumps (one per 300 s), each at a different place inside ordinary training /
  bridge builds.
  * ENV: test_concordance, test_translit (no tkinter in this container); test_studio.test_outputs_go_to_sandbox
    (env.sh exports CTS_OUTPUT_ROOT; re-check on the integrated tree without it); test_no_database_and_no_engine (sparse).
  * REAL CROSS-STREAM INTERACTION: test_trilingual_output_safety.TestLinksBelowAnOpenOutput.test_a_rerun_into_a_synced_folder
    -> `compare` exits 2: cli-versions' I2 rule refuses the fixture folder because _open_folder() writes
    quotations/NT-OT-Quotations.md WITHOUT the quotations JSON that names its records ("1 earlier scope(s) are
    incomplete"). The fixture is unrealistic under owner decision 4, not a product defect. Integrator: make
    _open_folder() write the quotations JSON as the real command does (or drop 'quotations' from that test's claims),
    re-run the output-safety module on the merged tree.

## stats-cache r7 verifiers (1d22d112): GATED at sp-r7 on its own scope; r8 running for K4
- attack: owner checks pass; 1 major = K4 cross-stream request not done (english._content_tokens 1.b REQUIRED); minors:
  1.e/3.a/3.b not addressed; cosmetic: STORED_SCORE_TOLERANCE size not pinned.
- regress: owner checks pass; no blocker/major (minor: K4 not in sp-r7; cosmetic: warm bridge load ~3x 2bebbc3's cost,
  not stated; '<1 s' test-time claim not reproduced).
- VERIFIER MEASUREMENTS (real corpus, conditions: committed pack, empty --cache-dir then warm, fresh --out each):
  r7 cold vs warm: compare --book ruth 8/1, all --book ruth 18/1, compare psalms 9-10 8/1, bridge build 6/1,
  compare --all 1,433 identical / 1 (manifest.json only), 0 of 34,917 rows differ; caches byte-unchanged by warm runs.
  2bebbc3 cold vs r7 cold: 0 of 34,917 compare rows differ (only manifest caches.bridge).
  2bebbc3 ITSELF cold vs warm: compare --all 1,288 / 146 files, 437 of 34,917 rows in 48 books (2 Chr 28, Num 24,
  1 Chr 24, 2 Sam 23, Ezek 22, ...); Ruth 1:5 and Psalm 9 row 27 flips. -> REPORT: the pushed checkpoint 2bebbc3 gives
  different compare products cold vs warm; the next SHA fixes it (exact partner rule, stats-cache sp-r3+).
- Decision: integrate sp-r8 if it gates (K4 done), else sp-r7 + the integrator applies K4 (1.b REQUIRED, 1.e, 3.a, 3.b).

## rights round 7 repair done (wf_12b36268, ~09:2x UTC); verifiers r7 running (LAST round of this continuation)
- sp-r7.patch sha 75043b6406e2970fad2c8b867706591846ca60bcf1259d1dbba7ae7537a792f2: C1 consumed-node rule in
  sefaria._read_manifest_rows (any unread node -> manifest invalid, visible reason + remedy); nested-row blocker fixed;
  licence-stated links with a scheme judged (exports.stated_licence_link, open only via open_licence_url); two-target
  tags; link text/title/aria-label; unsettled-status phrasings; identifier words; pack PACK_LAYOUT exact file names and
  licence keys; name-licence status reason; untied excluded/NC rows matched (loose/name/title passes); pack payload
  naming another language -> excluded (no traceback).
- cli.py item 5 (cp1252 crash in _print_versions, most common local-only reason + remedy, pack 'First reason') routed to
  the cli-versions brief as U8 (diff sp-rights-r5-repair-r7/cli_changes.diff). R5 exporter.py import move stays an
  owner decision; --tvtms path gate still open (CLI/TVTMS loader).

## cli-versions round 6 repair done (wf_5f37d622, ~09:4x UTC); verifiers r6 running (max_round 7)
- sp-r6.patch sha 31a484d0644fdf85c2b3957484612e9420c91428951e033baadfda28325b5761. Repairer: owner checks 21 PASS / 0 FAIL.
  Fixed: interrupted take-out completes (a4); half-written summary restored/registered (a3); English reports tied to
  source digest (a5b); pre-ledger take-out (a6); legacy 2bebbc3 folders (La-Lg); refreshed source (p1-p5); advice
  ping-pong (q1-q3, M1-M5). Partial: a7 copy-file id (deletion fixed: refuses 'cannot vouch ... now loads under another
  id', `all --book psalms` rewrites; the id shift itself is sefaria.py's - rights file, recommended stable ids); U6
  visible invalid manifests (done for every command incl. --json invalid_manifests; unknown-key case needs the rights
  sefaria.py, tested only for duplicate keys here); I3 SIGKILL residue (needs report.py R1/R2). Not fixed: 2 suite tests
  need the out-of-stream test diff. U7/U8 (appended after this repair started) not expected in r6.

## output-safety round 6 verifiers (291e30cf): NOT gated (wf_2814b500 ended at max_round 6)
- attack: owner checks pass, no blocker/major (5 minors: Windows-tool text variants UTF-16/cp1252/CR CR LF/lone CR/^Z/
  dropped final EOL; unreadable archive formats accepted; cut ZIP accepted top-level but refused nested; unopenable file
  accepted unless JSON/pinned size; _known_module_zip test-only).
- regress: owner checks pass; 1 MAJOR = RIGHTS LEAK: a cut ZIP (no end-of-central-directory) copy of the real
  Vulgate_HebPs.zip under another name passes an open --out and is published (all 5 members recoverable). Fix: one
  line in _archive_download (prototype passes the module, 91 OK). Minors: large nested archive false refusal with wrong
  reasons; summary lexical-basis sentence (settled by stats-lexical compare.py); cache-inside-out layout refused after a
  hard kill during the lemmatizer cache write. Cosmetic: 'three' CR LF originals are four.
- Fallback sp-r5 (eda3a57c) also gated, but the cut-ZIP path is likely open there too (r5 used zipfile.is_zipfile as
  well) - to be checked if r7 fails.
- Continued as output-safety round 7 (ROUND-7 NOTE O1 cut-ZIP fail-closed, O2 report.py R2 atomic writes / R3 / R4 for
  cli-versions, O3 _open_folder fixture with quotations JSON, O4 minors).
- Checked (main session, by reading code): sp-r5 has the same cut-ZIP gap (_zip_download returns None when
  zipfile.is_zipfile is False, so a cut renamed copy is "not a ZIP"); 2bebbc3 has no scan of an open --out for
  `versions fetch` downloads at all (report.py/cli.py/registry.py: no such check), so at the pushed checkpoint any
  renamed module copy below an open --out is published -> pre-existing, report it. Falling back to r5 does NOT close it.
- Launched output-safety round 7: wf_f5639f1d-025 (continue-sparse, start repair, round 7, max 7, impl sp-r6 291e30cf,
  problems cont/output-safety-problems-r7.json, report cont/output-safety-impl-r6.json). Watcher re-armed (bcbqpjcai).

## rights-r5 round 7 REGRESS verifier (75043b64): owner checks pass, no blocker/major
- 676 trilingual tests OK (real inputs, 1,477 s); real-input classification byte-identical base vs r7; 21+6 CLI workflows
  identical; nested-node marker no longer reaches open output (base leaked it into 2 open import files).
- Minors: free-text 'source'/'note' prose can close all 49 Targum records (reason should name the matched phrase; docs
  decision 13 classes); '(?!the\b)' narrowing reopens some r6 closures (regex fix given); cp1252 crash reachable via
  manifest text in reasons -> cli changes_needed_elsewhere item 5 (_console_text + ensure_ascii) MUST be applied at
  integration (cli U8); quadratic _raw_html_restrictions on many unclosed <a>; closure reasons only in --json local list.
  Cosmetic: docs section 8 row matching (text given).
- Integration workflow draft: R/integrate/integrate.js (integrate -> 4 checks + 5 lens reviews -> 2 skeptics per
  blocker/major -> integrator repair loop, max 3).

## rights-r5 round 7 ATTACK verifier (75043b64): NOT gated - 2 blockers + 1 major (rights leaks); wf_12b36268 ended (max 7)
- B1: nested object naming the target by sha256 / title+'version' consumed as row scope -> NC lost (b1 16 placements,
  b8 fuzz 30/60 open). B2: take_row consumes every scalar, so '<target>.json': 'CC BY-NC 4.0' or 'excluded' inside a row
  is lost. M: stated-link grammar misses 'Licence URL: U', Markdown, HTML anchors, JSON-LD 'license'. Prototype
  sp-rights-r5-verify-attack-r7/proto_fix.diff measured: 20/20 + 60/60 closed, classification byte-identical, owner sim
  identical (39 variants). Minors: _STATED_LINK_RE quadratic; pack licences map keys judged by word list; S5 visibility.
- Continued as rights round 8: wf_67ce2ee7-ea4 (start repair, round 8, max 9; impl sp-r7; problems
  cont/rights-r5-problems-r8.json; brief ROUND-8 NOTE D1-D5 + invariants).

## cli-versions round 6 verifiers (31a484d0): NOT gated
- attack: owner checks 1-3 PASS; BLOCKER V1 U4 legacy seeding vouches for a compare scope from a source that left the
  input (id reused); MAJORS: V4 SIGKILL rerun cannot complete (I3 = R1 follow-up); V3 take-out stopped after unlink cannot
  be completed; V2 `all` deletes records whose source is only absent (real: ruth export 43 -> 1). U7/U8 not in sp-r6.
- regress: owner checks pass (45/45 checks 1-2; check 3 real 163 files); no blocker/major; full `all` rc 0 1448 files,
  rerun 0 changed; minors: english advice not re-judged; 2bebbc3 folders with Targum compare scopes refused until rerun.
- Round 7 (last, max 7) repair started with brief ROUND-7 NOTE V1-V6 (V5 = U8 cp1252 + U7 wiring).
- output-safety r7 repair: sp-r7.patch f8a236f35b5cf8a46ce4ddf8b2e884d2f7084071945537f04a89cf566eaf689c; O1 cut ZIP
  fixed, R6 minors fixed, O2 R2 atomic writes + R4 ledger count fixed, R3 judged not_a_problem, R1 not_fixed (owner/
  follow-up), O3 fixture fixed; output-safety module 100 OK (ext4 and ciopfs). r7 verifiers running.
- stats-cache r8 repair: sp-r8.patch 662f26b9367d73cc1ebb0b49f465832b3e0c95220632061b102d813053355349 (underlay
  stats-lexical sp-r5 = HARD DEPENDENCY, apply sp-r5 before/with it). K4 1.b/1.a/1.d/1.e/3.a/3.b+K5/7 fixed; 1.c (lexical_diff
  pairing) declined; cold/warm Ruth 1:5 fixed. Carried not_fixed: standalone english cold/warm/no-cache summary files
  (verify r1 #1 - CHECK at integration with the Joel owner check), corrupt lemmatizer cache stops compare/all, old
  lemmatizer cache -> different bridge-summary.json. Suite 682, 2 failures (sparse env; test_caches_trained_locally...
  intended - needs proposal_test_rights.diff da513e56 in tests/test_trilingual_rights.py = rights stream's file:
  INTEGRATOR applies it after the rights final patch). r8 verifiers running.
- output-safety r7 ATTACK (f8a236f3): owner pass; BLOCKER cut ZIP ending with a complete stored inner ZIP passes (is_zipfile
  finds the inner end record); MAJOR English fetch layout not applied inside archives. Minors: ar/cpio; OS-artefact names;
  quadratic cut-streaming message. Confirmed OK: earlier cut/unreadable/re-encoded repros refused; atomic writes (SIGKILL
  at os.replace / mid temp write: no half product); R3 finally present; R4 ledger counted; O3 fixture; cp1252 refusals.
  ROUND-8 NOTE Q1-Q3 written; continue after the r7 regress verifier.
- output-safety r7 REGRESS: owner pass; 673 OK real; real-output diffs all explained; 0 false-refusal changes over 25,466
  files; MAJOR Windows-only test assumes POSIX (test_windows_retries...); minor temp name lengthens paths (~11 chars,
  Windows MAX_PATH); cosmetic atomic rewrite resets mode/ACL. wf_f5639f1d ended (max 7) -> round 8 (Q1-Q6), max 9.
- stats-cache r8 REGRESS (662f26b9): owner pass; cold==warm real (Ruth compare 8 identical; all --book ruth 18); K5 real;
  upgrade from 2bebbc3 cache dir OK; 682 tests (1 expected K5 rights-test failure). 2 MAJORS from english 1.b: prepositions
  + ~40 forms dropped from the English check (Deut impacts 340->310, 28 from prepositions; classify_unit disagrees);
  unaccented εις/δια resolved to content lemmas ('one', 'to live'; Mark 109 εἷς glosses). MAIN-SESSION DECISION
  (conservative, owner decision listed): keep 2bebbc3's English function-word set; unaccented homographs unresolved.
  ROUND-9 NOTE E1-E3 written; continue after the r8 attack verifier (max was 8).
- NEW OWNER DECISION: whether prepositions / the GREEK_FUNCTION_FORMS-only forms are function words for the English check.
- stats-cache r8 ATTACK: owner pass; Joel cold/warm/no-cache identical apart from manifest.json (with cli proposal) -> the
  carried "verify r1 #1" english non-identity is resolved with the proposal; same 2 majors (prepositions; unaccented copies
  unpaired + wrong prefix lemma); prototype prototype_english_homographs.diff. Minors: bridge_cache in EnglishCheckContext
  never reused; '.gz' suffix case (pre-existing); dead _NEGATION_ORTHO. wf_17ce5c71 ended (max 8) -> round 9, max 10.
- cli-versions r7 repair: sp-r7.patch c2a47b24c45dafd6187126ec90f822277418d84d467acafd725cc4ffd1ddea70. V1-V4 fixed, V5/U8
  fixed, U7 partial, V6a/b fixed. Owner decisions: V2 `all` refuses absent-source records (confirm); V1 2bebbc3 folders with
  Sefaria ids in compare/quotations/witnesses refused until one rewrite run; V4 residual = kill inside records export or
  during the run-marker write -> fail closed 'fresh --out' (the marker part may be closed at integration by output-safety
  R2 atomic write_marker - check). Suite 704, 3 known failures (C10/C11 need proposed test_trilingual_versions.diff).
  r7 verifiers (last round) running.
- rights r8 repair done (sp-r8.patch, see wf_67ce2ee7 journal); r8 verifiers running.
- Dry run (main session, 11:58 UTC) on a throwaway index at 2bebbc3: tvtms sp-r4, stats-lexical sp-r5, stats-cache sp-r8,
  cli sp-r7, output-safety sp-r7, rights sp-r8 all apply in that order (24 files, +24931/-578); cli r6
  proposed/test_trilingual_versions.diff and stats-cache r8 proposal_test_rights.diff apply on top; the rights r7
  cli_changes.diff does NOT (cli r7 says it took U8 itself) -> integrator verifies U8 presence (integrate/extra.md item 6).
- cli-versions r7 ATTACK (c2a47b24): owner 1-3 pass; V1 fixed; no leak at any kill point; 2 MAJORS: V4 recovery incomplete
  (chapter-scope output under a whole-book rerun; any kill after the export rewrite - marker holds old export digests).
  Fail closed. ROUND-8 NOTE W1-W3 written; continue after the r7 regress verifier (max was 7).
- output-safety r8 repair: sp-r8.patch 2836c3a41fe51665d934e5bfeaa017748b0bbdafbc7cf9aded9b99cb28eba18c; r8 verifiers running.
- cli-versions r7 REGRESS: owner pass (54/54; real 163/207); 3 MAJORS: re-granted opt-in after a stopped take-out falsely
  refused (regression from r6); summary counts .trilingual-pending.jsonl (non-idempotent reruns); SIGKILL recovery claims
  overstated (same as attack). wf_5f37d622 ended (max 7) -> cli round 8 (W1-W6), max 9, with owner_file + underlay.
  Integrator brief K: report.py kind_of skips '.trilingual-*' bookkeeping dotfiles.
- stats-cache r9 repair: sp-r9.patch f9083c28aca91b46262338defca14f7504620d24b5a842639766ffb682faa076; r9 verifiers running.
- rights r8 verifiers (0390fcce): owner pass both. ATTACK: BLOCKER free text naming the target inside a longer text not
  read; MAJOR stated links (dotted keys, multi-line, RDF). REGRESS: 2 BLOCKERS = r8 narrowings reopened r7 closures
  (quote-aware _HTML_TAG with a stray '<'; 'free for ... and commercial/any/all' exception). r9 repair (last, max 9) started
  with the problems; ROUND-9/10 NOTE P1-P6 (monotonic closures, structural free-text rule, structural stated links) added
  for r9 verifiers and an r10 repairer if needed.
- stats-cache r9 REGRESS (f9083c28): owner pass; E1 restored; cold==warm; Joel identity; bridge reuse 40.5 s -> 4.2 s.
  2 MAJORS: unrelated-lemma DRAFT glosses for misspelt / abbreviated function words (Mark); new rival flag 7:15 from
  ἐκεῖνά -> ἐκεῖσε. ROUND-10 NOTE F1-F3 (headword-key rule, paradigm stems; prototype r9fix3) written before the r9 attack
  verifier finishes; r10 is the last round (max 10).

## Owner check in progress (as reported by the owner, 13:0x UTC): Mark 7:15 and Mark 1:2-3 with the Hebrew, Greek and Latin OT
parallels against the pinned sources, alongside Codex's continuing editorial passage review. Record the owner's results as
owner observations when they arrive (not as main-session measurements). Tool-side context already measured by stream
verifiers (unmerged patches; tool behaviour only, not textual verification): Mark 1:2 unit 4 'om.' / 'ἔμπροσθέν σου' is an
apparatus translation impact at base (16 witnesses, 14 apparatus-only; ἔμπροσθεν 'before'), lost in stats-cache r8,
restored in r9; Mark 7:15 unit 9 has no rival flag at base (impact lists only ἀπό), r9 added a false rival flag
(ἐκεῖνά -> ἐκεῖσε 'there'), r10 is to remove it (Mark rival count 82 at base). Integration check data-b now reports both.
- output-safety r8 ATTACK (2836c3a4): owner pass; Q1-Q6 repros refused; BLOCKER concatenated / damaged tars hide the module;
  MAJOR self-extracting archive inside another archive not read. ROUND-9 NOTE S1-S4 (every byte accounted for; embedded
  end records; monotonic) written before the r8 regress verifier finishes; r9 is the last round (max 9).

## Source-checked REVIEWER handoff: Mark 7:15 and Mark 1:2-3 (REVIEWER OBSERVATIONS, not owner decisions; as forwarded
## by the owner, received ~13:1x UTC Dec 6). Scope stated: Studio 2bebbc3, English 9bd952d (TXT and JSON blob IDs verified).
- RV1 Mark 7:15: adopted Greek has τὰ ... ἐκπορευόμενά ... τὰ κοινοῦντα; the substantivized participles support English
  "the things coming out ... are what defile". The demonstrative ἐκεῖνά is attested in a longer alternate, not adopted; it
  means "those [things]"; English "things" does not distinguish these readings. Latin independently uses illa.
- RV2 Mark 7:20 actually adopts singular ἐκεῖνο: keep it separate from 7:15.
- RV3 Recommendation: retain English; classify the specific automatic rival inference (7:15) as undetermined. Not a
  negative finding about the rest of the apparatus.
- RV4 Mark 7:16 is bracketed in Studio Greek (whole-verse omission recorded), present in Latin, and has no separate verse
  entry in either pinned English format. Preserve its edition status.
- RV5 Mark 1:2: preserve "Isaiah the prophet" (adopted Greek, Latin and English). Greek also records "the prophets".
- RV6 Mark 1:2: keep the first "before Thy face" aligned to adopted πρὸ προσώπου σου. A SECOND phrase ἔμπροσθέν σου after
  "your way" is a Greek alternate; Latin ante te occurs there too, but pinned English has no second "before you".
  Whole-verse keyword matches on "before" cannot establish that the English includes that final variant.
- RV7 Mark 1:2 echoes the messenger wording of Greek Exod 23:20 and the way preparation of Mal 3:1. Malachi's Hebrew /
  Greek / Latin have "before me"; Mark addresses "you". Greek Malachi's ἐπιβλέψεται differs from Mark's κατασκευάσει.
  Keep these as source parallels rather than replacing Mark's attribution.
- RV8 Mark 1:3 ends "His paths" (αὐτοῦ; Latin ejus), while Isa 40:3 Greek and Latin give "of our God" and the Hebrew
  "for our God". Both pinned English Isaiah formats include the closing line: preserve the TXT line continuations.
- All observations refer to these editions. Requested: record as reviewer observations; flag any independent
  disagreement or explicitly nominated next row. Main-session verification: pending (see below).

## Reviewer edition citations and findings (Deut 6, Deut 11:13, Matt 22:36-40) - REVIEWER OBSERVATIONS as forwarded by the
## owner (~13:1x UTC Dec 6). Not owner decisions; no source edition changes; no witness weights changed. External sources
## below were cited by the reviewer and NOT fetched by the main session (recorded as reported).
- ED0 Withdrawn by the reviewer: "editorial basis unknown" at BOOK level (Codex R1 wording). The English book's stated base
  is distinct from the Studio's adopted text (the independent review's distinction is accepted by the reviewer).
- ED1 Deut 6 (cite verse numbers BY EDITION):
  * German Bible Society text credits Rahlfs, revised by Hanhart, 2006
    (https://www.die-bibel.de/en/bible/LXX%2CVUL/DEU.6). There: wilderness phrase within v4; v5 reads καρδίας (matches
    "heart"); v7 prints the pronoun αὐτά.
  * Brenton English (https://ebible.org/eng-Brenton/DEU06.htm): wilderness preface at the END of 6:3; 6:4 begins with the
    call to hear; 6:5 reads "mind".
  * Pinned deuteronomy/source-checks.json names Rahlfs-Hanhart 2006; pinned changes.json v6-5 retains "heart".
  * Reviewer recommendation: retain the published English and annotate the Studio divergence.
  * 6:7: Latin narrabis and meditaberis belong to different clauses; adopted Studio Greek has the sons as an object but
    lacks the explicit neuter pronoun "them" (αὐτά) found in the named base.
- ED2 Swete, The Old Testament in Greek, Cambridge 1901, vol. I, printed p. 355, visually inspected by the reviewer
  (https://archive.org/details/oldtestamentingr01swetuoft/page/355/mode/1up): main line Deut 6:8 has ἀφάψεις and
  ἀσάλευτον; 6:9 prints τῶν οἰκιῶν ὑμῶν. The First1K TEI sourceDesc identifies that edition; its transcription omits both
  v8 words and truncates the v9 phrase
  (https://github.com/OpenGreekAndLatin/First1KGreek/blob/master/data/tlg0527/tlg005/tlg0527.tlg005.1st1K-grc1.xml).
  These discrepancies are transcription loss relative to print. Swete's printed apparatus also lists καρδίας at v5: do
  not generalise "one non-voting witness in the Studio export" to the history of the reading. No witness weights changed.
- ED3 Deut 11:13 "His": positively supported by the English book's declared Greek base - the publisher prints αὐτοῦ
  directly after "commandments" (https://www.die-bibel.de/en/bible/LXX%2CVUL/DEU.11). Studio Greek has no possessive;
  Hebrew and Latin have first-person "my". Mark as an EDITION DIFFERENCE; retain "His" for pinned Saints English. The
  change log shows it was already in the inherited English.
- ED4 Matt 22:36-40 (the nominated next passage): reviewer verified both pinned English formats and all five Studio Greek
  and Latin rows. v37: three terms heart/soul/mind in Greek, Latin and English; English "with all your" reflects Matthew's
  repeated ἐν ὅλῃ (Mark 12:30 repeats ἐξ ὅλης with four terms; Luke 10:27 starts with ἐξ then ἐν for the other three).
  Retain Matthew's three terms and wording. v38: Greek μεγάλη / English "great" differ in degree from Latin maximum
  ("greatest"). v39 repeats Lev 19:18. v40 retains both Law and Prophets. Hebrew Deut 6:5 and Lev 19:18 are QUOTATION
  SOURCES for Matthew, not a Hebrew Matthew witness.
- Main-session independent check of the locally checkable parts (pinned source-checks / changes logs, Studio rows, Matt
  22:36-40, Deut 11:13): pending (see below).

## output-safety r8 REGRESS verifier (a39fead2, ~13:05 UTC): worktree_ok, owner_checks_pass; 0 blocker/major; minors: cpio first
## name >~400 bytes fails open (S3 covers); temp file world-readable while written though the replaced file was 0600; unopenable
## OS artefact passes only below 746 bytes (size claim does not reproduce); cosmetic _temp_name docstring; cosmetic 'no run
## marker' refusal does not name a leftover writer temp. r9 repair (LAST, max 9) started ~13:05 with S1-S4 in the brief.
## Reviewer-handoff verification launched read-only: wf_dd817b03-880 (Mark 7 / Mark 1:2-3 + OT; tool; next rows) and
## wf_bbe7f995-01b (Deut 6 / 11:13 editions; Matt 22:36-40).

## Next passage nominated by the main session for the reviewer (~13:10 UTC Dec 6): Luke 10:25-28 (Studio Greek/Latin
## 2bebbc3 Luke 10; pinned English 9bd952d luke/Luke.txt + verses.json, which agree exactly for 10:25-28 - main-session check).
## Points to check (questions, not findings): v27 term order heart/soul/strength/mind (vs Mark 12:30 heart/soul/mind/strength)
## and ἐξ then ἐν x3 ("from ... with ... with ... with"), against Latin ex x4 and "virtutibus"; v27 the neighbour clause
## joined in one sentence (no separate second commandment); the 8 Greek / 2 Latin apparatus entries at v27; v28 "Do this
## and you will live" and any Lev 18:5 link in the quotations index (cross-reference only); quotation sources Deut 6:5 /
## Lev 19:18 never a Hebrew Luke witness. Verifier watcher: b8xbw1iyk (wf_dd817b03-880, wf_bbe7f995-01b).

## Reviewer findings: Luke 10:25-28 (complete) and Matt 22:37 variants - REVIEWER OBSERVATIONS as forwarded by the owner
## (~13:2x UTC Dec 6). Scope: Studio 2bebbc3, pinned English 9bd952d (both formats hash-checked). Not owner decisions.
- RL1 Recommend retaining all four English verses (Luke 10:25-28).
- RL2 vv25-26: the legal expert asks about inheriting eternal life; Jesus replies with two questions.
- RL3 v27: it is the EXPERT who joins the two Torah commands in one reply; avoid assigning those words to Jesus or
  inserting "the second".
- RL4 v27: adopted Greek heart/soul/strength/mind, ἐξ then three ἐν; English "from" then "with"; Latin ex four times incl.
  plural virtutibus. Luke changes the order of the last two terms relative to Mark. The Greek apparatus has competing
  prepositions and one omission at the mind phrase: qualify this as the ADOPTED sequence. The declared provisional NA28
  prints the same sequence but brackets the article before heart (https://www.die-bibel.de/en/bible/NA28/LUK.10; external,
  not fetched by the main session). The English change log kept the v27 wording.
- RL5 Apparatus counts in verse order: Greek 6/3/8/4, Latin 2/0/2/0.
- RL6 v28 "Do this and you will live" fits τοῦτο ποίει καὶ ζήσῃ and hoc fac et vives. Lev 18:5 has third person ("the
  person who does ... shall live") in Greek/Hebrew/Latin: a THEMATIC cross-reference, no quotation formula here. The
  Studio's vendored Swete index links Luke 10:27a -> Deut 6:4-5 and 10:27b -> Lev 19:18 and has no Luke 10:28 pair; USCCB
  cross-references Lev 18:5 at Luke 10:28 (https://bible.usccb.org/bible/luke/10; external, not fetched).
- RM1 Matt 22:37: two non-voting variants deserve a precise note: 33 and Θ substitute strength for soul; 13 records an
  insertion with strength. Neither warrants a fourth term in the adopted Matthew or an English change.

## Main-session verification, Mark 7 group, ADVERSARIAL lens only (wf_dd817b03-880 mark7-15-16-20:refute; exact-text lens and
## synthesis pending) - main-session measurements, provisional:
- RV1 confirmed_with_qualification: ἐκεῖνά in no adopted text / lemma witness; Latin illa in all six witnesses. Two 7:15
  readings contain it, both at slot 14: (a) 'ἐκπορευόμενα ἀπ αὐτοῦ ἐκεῖνά' RP2018, TR + 1, 13, A, TCGNT, TR editions,
  weight 1.32 - SAME length as the lemma (4 words: ἀπ αὐτοῦ for ἐκ τοῦ ἀνθρώπου, plus ἐκεῖνά); (b) 'εκ του ανου̅
  εκπορευομενα εκεινα' 33, 565, 700, 892, D, W, weight 0.0 - the only longer one. Interpretation: English "out of a
  person" fits ἐκ τοῦ ἀνθρώπου (adopted and b) better than ἀπ αὐτοῦ (a); "independently" (Latin) not establishable
  from the files; Latin 7:20 is plural illa where Greek adopts singular ἐκεῖνο.
- RV2 confirmed_with_qualification: 7:20 adopts singular ἐκεῖνο (voting witnesses unanimous); D alone reads εκεινα there
  (weight 0.0), so a string search for εκεινα hits 7:20 too; English 7:20 has no explicit "that".
- RV3 confirmed_with_qualification: English 7:15 (TXT = JSON) has no "those"; it has "There" ("There is nothing", for
  οὐδέν ἐστιν) and "that" (for ὃ) in the first sentence only. ἐκεῖσε occurs nowhere in Greek Mark 7. 2bebbc3 english.py
  RIVAL_RULE excludes pronouns and GREEK_FUNCTION_WORDS lists εκεινα (base: no rival flag). Main-session inference
  (LIKELY, not proven): the r9 flag that resolves ἐκεῖνά to ἐκεῖσε 'there' matched the sentence-initial "There".
  Pinned changes.json 7:15 changed false; source-checks NA28; NA28 (TAGNT) is a lemma witness at slot 14.
- RV4 confirmed_with_qualification: Studio Greek 7:16 is a full verse entry in ⟦ ⟧ (confidence 0.19, needs_review true),
  whole-verse apparatus lemma '⟦verse⟧' vs 'om. verse' (11 witnesses, weight 5.61); for six editions the omission is
  inferred from a missing verse number; L, Δ, 𝔓45 not recorded; "only one text stream" counts voting witnesses only
  (A, D, W, Θ, f1, f13, 33, 565, 700, 892, 1424 have it). English shows the status only by the numbering gap (v7-15 ->
  v7-17; same kind of gaps at 9:44, 9:46, 11:26, 15:28), consistent with its NA28 base. The Saints Latin column has 7:16.
- Mark 7 group, EXACT-TEXT lens (mark7-15-16-20:text) AGREES with the adversarial lens on RV1-RV4 (all
  confirmed_with_qualification, same qualifications). Adds: English 7:16 gap is not documented in the pinned chapter-7
  notes / changes, whereas the chapter-9 notes record "Existing gaps at 9:44,46 remain"; ἐκεῖσε occurs in Mark only in
  the 6:33 apparatus (700); apparatus reading 'ἀπ αὐτοῦ' drops the elision mark of the witness texts (normalization
  artifact); Latin 'de homine' parallels ἐκ τοῦ ἀνθρώπου (interpretation, not evidence of dependence); Latin
  communicant vs coinquinant (VulgConte, VulgSistina, weight 0.0) at 7:15 and 7:20.
- Luke 10:27 main-session measurement (Studio Greek 2bebbc3 apparatus): Byzantine ἐξ ὅλης at the soul / strength / mind
  phrases (RP2018, TR, 13, 33, A, C ...; weight 1.32 each); f1 'εν ολη καρδια', D 'εν ολη τη καρδια'; D omits the mind
  phrase (weight 0.0); WH1881, Ξ, 𝔓75 'ἐξ ὅλης καρδίας'; slot 11 omission of τῆς before καρδίας weight 2.93 (B, SRGNT,
  BHP, WH1881, Ξ, 𝔓75) - consistent with RL4 (competing prepositions; one omission at the mind phrase; NA28's bracketed
  article as reported). Counts Greek 6/3/8/4, Latin 2/0/2/0 match RL5. Not checked by the main session: Swete index pairs,
  Lev 18:5 texts, change log, vv25-26 speakers.
- Deut group, ADVERSARIAL lens (wf_bbe7f995-01b deut6-11-editions:refute; exact-text lens + synthesis pending), main-session
  measurements, provisional:
  ED1a confirmed: source-checks.json "declared_base": "Rahlfs–Hanhart Septuaginta, second revised edition (2006), provisional
    continuation authorized by the user"; scope "Selected main-text inspections only; no new full-book Greek collation";
    checked URL LXX/DEU.6 (not the LXX,VUL page); no DEU.11 check; it never says the English "follows" it.
  ED1b confirmed_with_qualification: changes.json v6-5 "heart" before and after; decision generic ("inherited source reading
    retained"); no explicit καρδίας / διανοίας decision; editorial-notes ties "heart and soul" to 6:6. Shows "heart" inherited
    and kept, not that 6:5 was checked for καρδίας.
  ED1c confirmed_with_qualification: adopted Greek 6:7 has τοὺς υἱούς σου, no αὐτά, BUT the Studio apparatus records αὐτὰ
    (Sixtine/Brenton voting + LXX-Orthodox, weight 0.84; adoption confidence 0.529, "close to a coin flip"); adopted
    ἐν αὐτοῖς supports "speak of them"; Hebrew suffix is masculine plural (interpretation).
  ED1d cannot_check (external) + local: the Studio's own Brenton GREEK column (Sixtine/Brenton) has the preface incl. ἐν τῇ
    ἐρήμῳ in 6:4, so "Brenton at the end of 6:3" holds only for the Brenton ENGLISH e-text; the adopted Studio Greek omits
    ἐν τῇ ἐρήμῳ (reading difference, verse confidence 0.28).
  ED2 confirmed_with_qualification: 1st1K-LXX lacks ἀφάψεις / ἀσάλευτον (6:8), truncates 6:9 to "τῶν οἱ"; Swete (B/A/א) (a
    derivative of First1KGreek) shows the same; the export already disregards these as encoding differences (adopted text
    complete); labels cite Swete 1909-1930 / 1930, not the 1901 printing; 6:5 καρδίας only LXX-Orthodox (non-voting, 0.0);
    Swete's apparatus is unparsed and Rahlfs excluded (Tier 5), so the caution is well founded.
  ED3 confirmed_with_qualification: Greek 11:13 no possessive (no αὐτοῦ / μου entry), Hebrew מִצְוֺתַי, Latin mandatis meis,
    English "His" both formats; inherited (changes v11-13). Nothing pinned shows "His" checked against the base; the
    edition-difference label rests on the reviewer's external report. Greek 11:8 has τὰς ἐντολὰς αὐτοῦ ("all His
    commandments"): harmonisation vs base difference cannot be decided locally (interpretation).
  Extra: 6:7 "your house" - no Greek column has σου (Hebrew / Latin have it; inherited); 6:4 / 6:5 / 6:7 divergences sit on
    the Swete vs Sixtine/Brenton split, except 6:5 (voting witnesses unanimous for διανοίας).
- Deut group, EXACT-TEXT lens (deut6-11-editions:text) AGREES in substance with the adversarial lens on ED1a-ED3 (ED1a
  'confirmed_with_qualification' vs 'confirmed': same point - the source check never says the English "follows" RH; its
  only "follow" sentence is about forms of address). Adds: the Studio's Sixtine/Brenton Greek column reads διανοίας at
  6:5 (consistent with the reported Brenton English "mind"); the 6:8 / 6:9 rationale lines say "Substantively unanimous"
  (confidence 0.99) although two Swete-OCR columns lack words - visible only in the Disregarded Surface Variant lines and
  witness matrix (display point); "no witness weights changed" is an action that cannot be verified from files (export
  weights 0.93 / 0.92 / 0.90 / 0.84); a First1K TEI copy for Deuteronomy downloaded earlier in this session (scratchpad
  research/greek_ot_and_quotes/dl_first1k_files/tlg0527.tlg005.1st1K-grc1.xml, 2026-12-05; provenance NOT verified)
  matches the reviewer's description of the TEI; studio/catalog.py DIGITISATION_OF_SIGLUM treats 1st1K-LXX and Swete
  (B/A/א) as one OCR. 6:4 "in the wilderness" follows the non-adopted Sixtine/Brenton reading (confidence 0.529) - the
  reviewer's 6:5 handling ("retain and annotate") would apply equally (reviewer-style suggestion, not decided).
- Mark 1:2 group, EXACT-TEXT lens (mark1-2:text; adversarial lens + synthesis pending), provisional:
  RV5 confirmed_with_qualification: adopted Greek ἐν τῷ Ἠσαΐᾳ τῷ προφήτῃ, Latin "in Isaia propheta", English (TXT = JSON)
    "in Isaiah the prophet". The 'prophets' reading is stored bundled as "τοῖς προφήταις Ἰδού ἐγὼ" (slot 3, weight 1.32 =
    RP2018 0.72 + TR 0.60; 10 other witnesses apparatus-only); Latin apparatus has no 'prophets' variant (single admitted
    Latin witness Clem1598-USFX). Pinned English side files record no 1:2 textual decision.
  RV6 confirmed_with_qualification: ἔμπροσθέν σου only at Greek slot 16 (adopted om., stated weight 5.73 vs 1.32); English
    has exactly one "before" (TXT = JSON text = display_text). Qualifications: pinned English reads "Thy way" (not "your
    way", which is the pre-revision "Your way" in changes.json); "ante te" is IN THE ADOPTED Latin (Clementine; only
    Amiatinus omits, weight 0) - adopted Latin and adopted Greek diverge here and the English matches the adopted Greek;
    a search for "before" in changes.json also hits its "before"/"display_before" keys.
  Extra: Latin "Ecce ego mitto" vs Greek without ἐγώ (ἐγώ split across slots 3 / 4 inconsistently in the apparatus);
    Isaiah/prophets and ἔμπροσθέν σου vary INDEPENDENTLY (33, 892, Δ, 565, f1: Isaiah + ἔμπροσθέν σου; W: prophets
    without it) - annotate separately, not as one Byzantine package; NA28 (TAGNT) agrees with the adopted Greek on all three;
    slot 16 stated weight 5.73 vs 5.61 at slots 0 / 3 (cause not verified); minor apparatus housekeeping (overlapping
    Amiatinus entries; 13's lacuna at ὃς unrecorded).

## Reviewer clarifications (~13:4x UTC Dec 6) - REVIEWER OBSERVATIONS, attached to the earlier rows:
- RV1 CLARIFICATION (reviewer accepts the main-session corrections after checking the literal Greek slot): the weighted
  RP/TR reading has four words, as does the adopted text; the D/W group is longer. "Things" alone cannot settle the
  demonstrative. "Out of a person" reflects ἐκ τοῦ ἀνθρώπου, shared by the adopted and D/W wording, whereas RP/TR has
  ἀπ αὐτοῦ. All six recorded Latin texts have illa; their independence was not established.
- ED1b / ED3 DISTINCTION (Deut 6:5, 11:13): "the English wording agrees with the declared base" (an external textual fact,
  reviewer-reported) is distinct from "an editor consulted the base at this verse" (UNESTABLISHED; nothing pinned records it).
- ED1d CITATION: cite Brenton 6:3 for the English preface; cite 6:4 for the Studio's aligned Greek row.
- ED2 NEW DIRECT EVIDENCE (reviewer, external, not fetched by the main session): the Vol. I scan linked from the
  LXX-Swete-1930 upstream README (https://github.com/eliranwong/LXX-Swete-1930) - the 1909 volume, printed p. 355
  (https://archive.org/details/theoldtestamenti00unknuoft/page/n387/mode/1up) - also shows ἀφάψεις and ἀσάλευτον in 6:8
  and the full τῶν οἰκιῶν ὑμῶν in 6:9; its 6:5 apparatus lists καρδίας with sigla A F. This confirms the losses against the
  volume linked to the second digital source as well as the 1901 volume cited by First1K. No new collation or witness vote
  follows. (Answers the main-session qualification that the export labels cite 1909-1930 / 1930, not 1901.)
- ED2 link chain, main-session local check (copies downloaded in this session on 2026-12-05 at pinned commits, see
  scratchpad research/greek_ot_and_quotes/sources_pins_hashes.json): the LXX-Swete-1930 README (pin 1d3efc3c) line 15
  "Public domain source: Vol I https://archive.org/details/theoldtestamenti00unknuoft" - matches the reviewer's link. The
  First1K TEI tlg0527.tlg005 (pin ed91552c) sourceDesc: Swete, The Old Testament in Greek, vol. 1, Cambridge University
  Press, 1901, ref archive.org oldtestamentingr01swetuoft; its text reads 6:8 "καὶ αὐτὰ εἰς σημεῖον ἐπὶ τῆς χειρός σου, καὶ
  ἔσται πρὸ ὀφθαλμῶν σου·" (no ἀφάψεις / ἀσάλευτον) and 6:9 "... τῶν οἱ καὶ τῶν πυλῶν ὑμῶν." - matches the reviewer's
  description and the export's 1st1K-LXX column. Printed pages not examined by the main session. The Studio's
  Swete-Amicarelli column (from LXX-Swete-1930) has both 6:8 words (exact-text lens).
- Mark 1:2 group, ADVERSARIAL lens (mark1-2:refute) AGREES with the exact-text lens (RV5, RV6 confirmed_with_qualification;
  same qualifications: bundled "τοῖς προφήταις Ἰδού ἐγὼ" unit, weight only RP2018 + TR; "ante te" in the ADOPTED Latin;
  English "Thy", not "your"). Adds: the right English test for the variant is "before Thee" / "ahead of Thee" (neither
  occurs in Mark 1:2, either format); Luke 7:27 English renders ἔμπροσθέν σου as "ahead of Thee", so a "before" search can
  also MISS the phrase where present; Studio Greek ADOPTS ἔμπροσθέν σου at Matt 11:10 and Luke 7:27 (Latin "ante te" there
  too) - the Mark 1:2 slot-16 analysis cites only homoeoteleuton, not assimilation to those parallels (interpretation: a
  standard consideration, not in the files); none of Exod 23:20 / Mal 3:1 / Isa 40:3 (Greek) contains ἔμπροσθέν σου; Latin
  .tsv row MRK 1 2 Substantive_Variants = 4 vs JSON rationale "zero substantive divergence" (the four are non-voting
  Amiatinus entries) - display inconsistency; slot-16 weight 5.73 vs 5.61 sum unexplained.

## RM1 CORRECTED by the reviewer (~14:0x UTC Dec 6), verified by the reviewer against the full Matt 22:37 witness_readings:
- 33 has heart / strength / mind (lacuna earlier in the verse); Θ (038) and 13 (f¹³) each have heart / soul / strength /
  mind; only these three witness strings contain a strength term. The generated slot ψυχῇ -> ισχυι groups 33 with Θ, so
  the earlier inference that Θ's whole verse substitutes strength for soul was wrong. Reviewer handling: retain the adopted
  three terms; annotate Θ WITH 13 in the whole-verse account; keep the generated apparatus line separately labelled.
- Main-session direct check (Studio Greek 2bebbc3 Matt 22 JSON, verse 37, all 29 witness_readings scanned for
  καρδ / ψυχ / διανοι / ισχυ after accent folding): CONFIRMS the correction exactly - 26 strings heart / soul / mind;
  33 "... εν […] τη καρδια σου και εν ολη τη ισχυι σου και εν ολη τη διανοια σου" (heart / strength / mind);
  Θ "... εν ολη καρδια σου και εν ολη ψυχη σου και εν ολη τη ισχυι σου και εν ολη τη διανοια σου" (four terms);
  13 "... εν ολη τη ψυχη σου και εν ολη τη ισχυι σου και εν ολη τη διανοια σου" (four terms). Apparatus: slot -1
  'ψυχῇ' -> 'ισχυι' [33, Θ (038)] weight 0.0, and a separate slot -1 'om.' -> 'ισχυι σου και εν ολη τη' [13 (f¹³)]
  weight 0.0. So the GENERATED APPARATUS misrepresents Θ: Θ's added strength phrase is recorded as a substitution for
  ψυχῇ (grouped with 33) instead of as an addition like 13's. A collator/apparatus-generation display defect (voting
  engine and exports untouched; non-voting witnesses, weight 0.0; adopted text unaffected) - listed for the owner, not
  fixed here. Reconcile with the matt22-36-40 lenses (wf_bbe7f995-01b) when they return.
- Mark 1:2, reviewer (same message): retain the distinct Isaiah/prophets and final-phrase notes, the literal English
  "prepare Thy way", and the adopted Latin "ante te"; full transcriptions of 33 and W confirm the two readings vary
  independently (agrees with both main-session lenses).

## stats-cache r9 ATTACK verifier (~14:0x UTC): worktree_ok, owner_checks_pass; 2 majors: misspelt (itacistic) unaccented
## function words compared as content with absurd prefix-rule glosses; εἰσίν / εισιν -> εἷς 'one' via the prefix rule. Minors:
## unaccented ου vs relative οὗ unpaired (Mark 13:30 gains an unresolved ου); real δια / αλλα additions demoted to undetermined;
## ουκ / ουκετι -> Ουκαν (pre-existing, r9 adds more); iota adscript / lunate sigma / εξ vs ἐκ unpaired; cosmetic docstring.
## Both majors fall under ROUND-10 F1-F3 (no prefix resolution unless key-equal or lemmatizer-resolved). r10 repair (LAST,
## max 10) started with the F1-F3 note in the brief and both verifiers' problems.
- Matt 22:36-40 group, EXACT-TEXT lens (matt22-36-40:text; adversarial lens + synthesis pending), provisional:
  RECONCILED WITH RM1 CORRECTION: the lens independently reports the Θ apparatus defect - Θ's witness string has four terms,
    but the apparatus records Θ only as 'ισχυι' for 'ψυχῇ' (slot -1, with 33), lists Θ under lemma 'τῇ' at slot 18 and under
    'om.' at word_index 23, so read as an apparatus it implies three terms and loses Θ's ψυχη; 13's ισχυι is recorded
    correctly as an insertion. Also: 33 is listed under slot 12 'om.' (no article before καρδίᾳ) although its text is
    'εν […] τη καρδια' (lacuna then τη) - possible alignment artefact; non-voting.
  ED4-0 confirmed: both English formats agree character for character at Matt 22:35-40, Mark 12:28-34, Luke 10:25-28,
    Lev 19:18, Deut 6:4-5.
  ED4-1 cwq: three terms in all adopted columns; Latin prepositions are ex / in / in ("ex toto corde ... in tota anima ... in
    tota mente"; Amiatinus ex / ex / in); Latin "Ait illi Jesus" vs adopted Greek without Ἰησοῦς (0.72 / 0.6 rivals) and
    English "He said to him" (English follows the Greek).
  ED4-2 cwq: three ἐν ὅλῃ / three "with all your" (rendering judgement is interpretation). Adopted article pattern (no τῇ
    before καρδίᾳ, slot 12 confidence 0.593 vs τῇ 3.32) matches only א and WH1881; NA28 (TAGNT) has ἐν ὅλῃ τῇ καρδίᾳ - Studio
    vs declared base diverge on articles, no English consequence. Cross-book English: Matthew "with all your", Mark "with
    your whole", Luke "from your whole ... with your whole"; Matthew source-check preserves the repeated "all".
  ED4-3 confirmed (Mark 12:30 Latin keeps "Hoc est primum mandatum", absent from adopted Greek and English).
  ED4-4 confirmed (Latin Luke ex x4; Latin Matthew ex / in / in although Greek Matthew has ἐν x3).
  ED4-5 cwq: degree reading is interpretation; Latin-only and uniform (all Latin maximum at v38; v36 Latin "magnum"); Θ
    'μιζων' (comparative) at v36, non-voting; English and Latin follow the adopted order (great, first), not Byzantine
    'πρώτη καὶ μεγάλη' (1.32).
  ED4-6 cwq: v39 repeats only the neighbour clause of Lev 19:18 (Greek word-identical there); Latin amicum (Lev) vs proximum
    (Matt); pinned English spelling "neighbour" (Leviticus) vs "neighbor" (Matthew) - cross-book spelling inconsistency.
  ED4-7 confirmed: English plural "hang the whole Law and the Prophets" vs Greek singular κρέμαται + καὶ οἱ προφῆται (Latin
    "pendet, et prophetæ"); same meaning (interpretation); English unchanged per changes.json. א and 1424 lack ὅλος at v40,
    recorded only inside a multi-word unit.
  ED4-8 cwq: not a Hebrew Matthew witness - fully supported; "quotation source" supported at passage level only (non-voting
    Swete-list table); at word level Matthew matches neither OT column (Hebrew heart / soul / might; Studio Greek Deut 6:5
    mind / soul / power, καρδίας only non-voting; Matthew ἐν vs Deut ἐξ).
  POSSIBLE ALIGNMENT DEFECT THAT COULD AFFECT AN ADOPTED READING (main session re-read the export): Matt 22:39, B (03)
    witness string "δευτερα ομοιωσ αγαπησισ τον πλησιον σου ωσ σεαυτον" (no δὲ; ὁμοίως for ὁμοία αὐτῇ; αγαπησισ = itacistic
    Ἀγαπήσεις). The apparatus aligns B as 'ομοιωσ' for δὲ (slot 1, 0.98), 'αγαπησισ' for ὁμοία αὐτῇ (slot 2) and 'om.' for
    Ἀγαπήσεις (slot 3, 1.1). If B's 0.98 counted for 'om.' in the δὲ unit, raw sums would be om. 2.93 + 0.98 = 3.91 vs δὲ
    3.14; the unit is already "undecided" (confidence 0.403; verse 0.395). NOT recomputed with the engine (engine / collator
    are off-limits); pre-existing at 2bebbc3; English "A second is like it" does not render δὲ (unaffected). OWNER item.
- Matt 22 group, ADVERSARIAL lens (matt22-36-40:refute) AGREES with the exact-text lens on every ED4 item (all confirmed /
  cwq) and independently reports the Θ mis-record at v37 (consistent with the corrected RM1) and the B (03) alignment
  artifact at v39 (apparatus implies B lacks the quotation verb; B's string has it and reads ὁμοίως for ὁμοία αὐτῇ).
  Adds: v37 verse confidence 0.519, v39 0.395 (needs_review false for both); English "A second is like it:" fits δὲ or its
  omission (interpretation); NA28 (TAGNT) has δὲ. Mark 12:30 non-voting D lacks διανοίας; Luke 10:27 f1 has ἐν x4, D ἐν x3
  with three terms; Latin Mark 12:33 has four terms incl. "ex tota anima" while adopted Greek and English have three (T3).
  English Matthew 22:37 "mind" vs English Deut 6:5 third term "strength" - consistent with Greek διανοίᾳ, worth recording
  next to the quotation-source note.
- Mark 1:2-3 / OT group, BOTH lenses (mark1-2-3-ot:text, :refute) AGREE: RV7, RV8 confirmed_with_qualification.
  RV7: first person "before me" holds in all four Malachi columns (Hebrew לְפָנָי, Greek πρὸ προσώπου μου, Latin ante faciem
    meam, English "before My face"); Mark is 2nd singular, English "Thy". The Exodus echo is GREEK-ONLY (Hebrew Exodus
    מַלְאָךְ without "my"; Latin Exodus "mittam ... qui præcedat te", no "ante faciem"); Latin Mark 1:2 "Ecce ego mitto
    angelum meum" matches Latin MALACHI word for word. "Way preparation" holds for Hebrew וּפִנָּה־דֶרֶךְ and Latin
    "præparabit viam" but NOT for Greek Malachi (ἐπιβλέψεται; English Malachi "he will look to a way"). Adopted Mark lacks
    the ἐγώ that Greek Exodus has. The Studio's vendored Swete quotation table (studio/trilingual/vendored/
    swete_nt_quotations.json, informational) pairs Mark 1:2 <- Mal 3:1 and Mark 1:3 <- Isa 40:3-5, with NO Exod 23:20
    pairing: the Exodus overlap is a new observation. English hides the Greek parallel: Exodus "My angel ... your face" vs
    Mark "My messenger ... Thy face" (recorded conventions: Mark ch. 1 Thou/Thee for the messenger quotation; Exodus angel
    pronouns lower case). Pinned notes have no cross-reference Mark 1:2-3 <-> Exod / Mal / Isa (a ledger entry would be new).
  RV8: Greek "τὰς τρίβους αὐτοῦ," (comma; sentence continues), Latin "semitas ejus."; English ends "make His paths
    straight.’”" (object "His paths", last word "straight"). Hebrew head noun singular מְסִלָּה ("highway"), and Hebrew
    בָּעֲרָבָה / Latin "in solitudine" have no Greek counterpart. Isaiah English: TXT continuation lines = display_text
    exactly; JSON "text" flattens line breaks to spaces (agree in substance); a parser reading only the labelled TXT line
    would DROP both continuation lines incl. the closing line (tool-behaviour check pending). Non-voting D "του θυ̅ υμων"
    ("your God"), W appends Isa 40:4-8 (weight 0.0). Mark 1:3 "make His paths straight" vs Isa 40:3 "make straight the
    paths of our God" for identical Greek εὐθείας ποιεῖτε τὰς τρίβους (word order; editorial choice). Isaiah ch. 40 notes:
    "Wilderness punctuation" pending specialist review (Hebrew accents may join "in the wilderness" to "prepare"; Greek,
    Mark and both English attach it to the voice - interpretation). No edition difference at Mark 1:2-3: NA28 (TAGNT)
    matches the adopted Greek word for word. Mal 3:1 Greek confidence 0.529 (ἐξέφνης / ἐξαίφνης only).

## Round close by the reviewer (~14:3x UTC Dec 6) - REVIEWER DECISIONS ON THE EDITORIAL ROWS (records, not owner licence /
## release decisions; no source edition edits):
- Matt 22:39 B (03): reviewer independently verified that B's full text contains αγαπησισ but the generated alignment assigns
  it to the preceding phrase and reports B as omitting the love verb. RECORDED AS A CONFIRMED APPARATUS ALIGNMENT ISSUE FOR
  TECHNICAL REVIEW (collator / apparatus generation; pre-existing at 2bebbc3; not fixed in this round - engine and collator
  are off-limits). Retain the English. Voting-weight consequences (the δὲ unit, confidence 0.403) LEFT OPEN pending a
  corrected alignment.
- Matt 22:37 Θ (038): the generated apparatus records Θ's added strength phrase as a substitution for ψυχῇ grouped with 33
  (RM1 corrected); listed with the B item for the same technical review (non-voting; adopted text unaffected).
- Mark 1:2 sources, kept DISTINCT: (a) a close verbal parallel to GREEK Exod 23:20 (reviewer and main-session observation; not
  in the Studio's quotation table; Greek-only); (b) the EXPLICIT Studio table pairing (vendored Swete list) Mark 1:2 <- Mal 3:1
  (and Mark 1:3 <- Isa 40:3-5).
- The Matthew, Deuteronomy and Mark editorial differences for this round are RESOLVED (reviewer).
- Luke 10:25-28: reviewer and main session agree on retaining the English, including the speaker (the expert joins the two
  commands in v27) and the order of the four terms (heart / soul / strength / mind).
- NEXT ROWS checker (wf_dd817b03-880 next-rows; single agent, main-session measurements): English matches the adopted Greek
  on the checked points at all five rows (N1 Matt 11:10, N2 Luke 7:27, N4 Luke 3:4, N5 John 1:23 confirmed; N3 Matt 3:3
  confirmed_with_qualification). Ranked review points:
  1 Matt 11:10: adopted Greek omits γάρ (slot 1, γάρ 1.32); Latin "Hic est enim" (Amiatinus "Hic enim est"); English "This
    is the one" follows the Greek. ἔμπροσθέν σου adopted and rendered "before Thee".
  2 Matt 3:3: λέγοντος adopted and in all 29 witness strings (Latin "dicentem") but has no English word (colon instead);
    at Luke 3:4 λέγοντος is the NON-adopted Byzantine addition (slot 8) - both English verses share one shape, hiding a real
    Greek difference (interpretation: defensible idiom).
  3 Same Greek, different English across the parallels (style, inherited): ἔμπροσθέν σου "before Thee" (Matt 11:10) vs "ahead
    of Thee" (Luke 7:27); Ἰδοὺ "Behold" (Matt 11:10, Luke 7:27) vs "Look" (Mark 1:2); "Prepare the way of the Lord" (Matt
    3:3, Mark 1:3) vs "Prepare the Lord’s way" (Luke 3:4); Luke 3:4 lacks the inner quotation marks.
  4 "His paths": no θεοῦ in any Matt 3:3 (0/29) or Luke 3:4 (0/27) witness string; only D (05) 'υμων' at Luke 3:4 (0.0).
  5 Isaiah named by every Greek witness at Matt 3:3, Luke 3:4, John 1:23; Matt 3:3 διὰ (adopted, English "through") vs ὑπό.
  6 Luke 7:27 apparatus-only: D omits ἔμπροσθέν σου (and σου after προσώπου); Ξ omits πρὸ προσώπου σου; 𝔓75 lacunose.
  7 ἐγώ: Matt 11:10 all 30 witnesses (Latin "Ecce ego"); Luke 7:27 adopted omission (ἐγὼ 1.32; Latin "Ecce mitto");
    English "I send" both.
  8 John 1:23 speech boundary: English puts "just as Isaiah the prophet said" inside the Baptist's speech (agrees with SRGNT /
    BHP punctuation; editorial).
  9 Export data quality (low): John 1:23 Latin Amiatinus 'profeta' vs 'propheta' between entries; John 1:23 Greek W's added
    paths clause recorded twice; Matt 11:10 Latin word order as two opposite add / omit entries, not one transposition;
    Luke 7:27 γάρ addition (1, 33, Θ) recorded twice.
  Pinned English records have no entry specific to these five verses; changes.json: Matt 3:3, Luke 3:4, John 1:23 unchanged;
  Matt 11:10, Luke 7:27 pronoun-only changes. Main-session NOMINATED NEXT ROW: Matthew 11:10 (pair with Luke 7:27).
- Deut / Matt run COMPLETE (wf_bbe7f995-01b synthesis; R/codex-ed/rv/verify_deut_matt_syn.json): 15 claims - none refuted;
  ED1d cannot_check (external); lens disagreements were label-only (ED1a) or resolved by re-reading (6:4 unit confidence
  0.529 vs verse 0.28). Its 'disagreements_with_reviewer' are the points already reported and resolved by the reviewer.
  New detail: the generic decision string "... inherited source reading retained" is on 725 of 959 Deuteronomy change
  entries (the other 234 "Retained after English editorial reading"). Tool behaviour: the OCR word loss at Deut 6:8-9 is
  hidden by studio/brains/offline_philological.py _sister_copy_split (:3382, called :2754; keep choice _sister_keep :3270)
  plus studio/catalog.py:249-261 DIGITISATION_OF_SIGLUM (1st1K-LXX and Swete (B/A/א) = one OCR); no Round C patch touches
  these (searched). Integration check (exports are read-only; no re-export in this round): none needed beyond the
  forbidden-file check. Next-row candidates from the synthesis: Deut 11:13-15 person shift (English "He shall give", Greek
  δώσει, Hebrew first person); a scan of Deut chapters with pinned source checks (5, 9, 26, 32, 33, 34) for 0.529 Swete-
  over-Sixtine/Brenton units where the English follows the non-adopted reading (as at 6:4, 6:7); whether the Θ-type
  segmentation fault affects other four-term / lacuna witnesses in the Synoptic parallels; Matt 22:39 δὲ recount (OPEN).

## Owner/reviewer is implementing the Matt 22:37 (Θ) and 22:39 (B) apparatus display repairs in an ISOLATED branch based on
## the Studio branch (~14:5x UTC). Main-session answer: NOT implemented on claude/great-maxwell-kzbpt9 (remote head = 2bebbc3)
## nor in any Round C stream patch - the latest patches touch only studio/trilingual/* and tests (tvtms r4: mapping.py,
## versions/tvtms.py; stats-lexical r5: compare.py, lemmatize.py; stats-cache r9: bridge.py, english.py; cli r7: cli.py,
## manifest.py, versions/registry.py, versions/sword.py; output-safety r8: quotations.py, report.py; rights r8: exports.py,
## pack.py, versions/sefaria.py). Collator / brains / apparatus_witnesses / exporter are off-limits in this work, so no
## overlap is expected; a re-export of Matt 22 in that branch would change trilingual outputs for those verses on merge.
## Next passage nominated (main session): MATTHEW 11:10 (initial reading recorded below; reviewer to verify independently).
- Matt 11:10 initial reading (Studio 2bebbc3, pinned 9bd952d; main-session measurement):
  Greek (conf 0.99): "οὗτός ἐστιν περὶ οὗ γέγραπται· Ἰδοὺ ἐγὼ ἀποστέλλω τὸν ἄγγελόν μου πρὸ προσώπου σου, ὃς κατασκευάσει
  τὴν ὁδόν σου ἔμπροσθέν σου." Apparatus: slot 1 om. vs γάρ (RP2018, TR, 1, 13, 1424, 33, 565, 700 ...; 1.32); 700
  spellings (γεγραπαι, αποστελλωι; 0.0); 565 'προ' addition = dittography ("προ προ προσωπου", 0.0). Latin (conf 0.99):
  "Hic est enim de quo scriptum est: Ecce ego mitto angelum meum ante faciem tuam, qui præparabit viam tuam ante te."
  (Amiatinus enim order recorded as two add/omit entries). English (TXT = JSON text = display_text): "This is the one about
  whom it is written: ‘Behold, I send My messenger before Thy face, who will prepare Thy way before Thee.’" changes.json:
  You -> Thy/Thee only; no editorial-notes / source-checks entry for 11:10. Studio quotation table: Matt 11:10 <- Mal 3:1
  (rows ot-125, nt-020), no Exod 23:20 pairing.

## Mark verification run (wf_dd817b03-880): TOOL-BEHAVIOUR agent result (read-only; main-session summary of its claims)
- TA confirmed_with_qualification (2bebbc3 English-check output, manifest commit 2bebbc3, tracked_changes 0): Mark 1:2 u4 =
  export slot_index 16 ('om.' adopted; ἔμπροσθέν σου 16 witnesses, 1.32) is apparatus_translation_impact, lexical 'different',
  NOT a rival flag - protected by two filters (ἔμπροσθεν PREP is no evidence; πρό already owns gloss 'before'), not by any
  alignment. The rival rule matches gloss words against the WHOLE English verse (english.py:3056-3057; stems at :2866); no
  word alignment. Mark 7:15 u9 (slot 14): no rival flag at 2bebbc3 at any of its three readings. 7:16 source-verse finding
  confirmed (studio Greek 7:16 bracketed, conf 0.19; 'om. verse' 5.61). Pinned English TXT = JSON for 1:2, 1:3, 7:15, 7:20;
  neither format has 7:16.
- TB "refuted" APPLIES TO r9's BEHAVIOUR, NOT TO THE REVIEWER: stats-cache sp-r9 adds a FALSE rival flag at Mark 7:15 u9
  (ἐκεῖνά resolved to ἐκεῖσε 'there', matched by English "There is nothing"), plus false impact rows 7:20 u4 and 8:1 u0.
  Mechanism: sp-r9 _is_check_function_word requires lemmatize form-rule membership; lemmatize.py:226 lacks ἐκεῖνα, ἐκεῖναι,
  ἐκείναις, ἐκείνας; the pack has no ἐκεῖνος lemma. r9fix3 prototype fixes only UNACCENTED rows. = the r9 attack's F2 MAJOR,
  already in the round-10 brief; verifier addendum appended to R/cont/stats-cache.json (checks 7:15 u9 no rival; 7:20 u4 no
  impact; 8:1 u0; the four forms; rival count vs 82; 1:2 u4 unchanged). Integration gate (integrate.js data-b) already
  requires 7:15 u9 no rival flag. Caveat recorded by the agent: its log 'base' = 2bebbc3 + stats-lexical sp-r5 (same rows as
  plain 2bebbc3 for these verses).
- TC confirmed_with_qualification (quotations; Mark rows from a 0ba6960 run - quotations.py and the vendored Swete table are
  byte-identical to 2bebbc3; not re-run): record 'mark 1:2' candidates Exod 23:20 (n-gram only, 7 shingles), Exod 33:2
  (n-gram), Mal 3:1 (Swete only, ot-125/nt-020); 'mark 1:3' separate, Isa 40:3-5 (n-gram + Swete, ot-141/nt-006). Hebrew
  never a Mark witness (nt_mapping hebrew 'missing_data'); every candidate listed, none chosen, 'informational (never a vote)'.
  Isaiah attribution kept only verbatim in the NT Greek/Latin text; _SPEAKER_FORMS lacks the dative Ἠσαΐᾳ, and 1:2/1:3 are not
  joined into one passage (different Swete rows and OT books).
- TD confirmed_with_qualification (Matthew quotations, 2bebbc3-tree run = 0ba6960 run): 'matthew 22:37-38' <- Deut 6:4-5
  (Swete only); 'matthew 22:39' <- Lev 19:18 (n-gram + Swete). Hebrew Deut 6:5 / Lev 19:18 only as OT-source columns.
  Qualifications: Swete 'f.' widens the spans (Deut 6:4, Matt 22:38); 'mt_only: καρδία' is relative to the Studio adopted
  Deut 6:5 (διανοίας) only - the tool ignores the export's non-voting 'καρδίας' - so it must not be read as "Matthew agrees
  with MT against LXX"; reviewer's external evidence cannot be checked here.
- Nothing in TA-TD reopens a resolved reviewer row. New detail for the ledger: the Studio LATIN Mark 1:2 adopts "ante te"
  (Amiatinus om., 0.0), i.e. the equivalent of ἔμπροσθέν σου, which the Studio Greek omits; the English has only "before Thy
  face" (consistent with the reviewer's resolved RV6: adopted Latin "ante te"; English "prepare Thy way").
- Listed for the final report (follow-ups / pre-existing, NOT fixed in Round C): (a) DRAFT notes at 2bebbc3 resting on wrong
  lemmas - Mark 7:20 u0 ελεγον -> ἐλέγχω 'to rebuke'; 7:15 u0 ουδ -> Ουδια; 1:3 u0 ερηι -> ἔρημα, σατε -> Σατι (singular
  readings, no rival flags); (b) rival rule has no alignment - English expletive/deictic words can be evidence (design
  follow-up, re-measure on the sample books before deciding); (c) quotations: composite citations (Mark 1:2-3) as linked
  records; dative speaker forms; state that lxx_only/mt_only are relative to the adopted OT text; flag Swete-'f.'-widened
  spans; n-gram channel finds neither Mal 3:1 (Mark 1:2) nor Deut 6:5 (Matt 22:37) - Swete only; (d) citation hygiene: cite
  English-check unit_index AND export slot_index (Mark 1:2 u4 = slot 16; 7:15 u9 = slot 14; 7:20 u0-u4 slot -1).
- Matthew 22 column details it adds (no translation consequence claimed): Latin 22:37 "Ait illi Jesus" vs Greek without
  Ἰησοῦς (apparatus additions 0.72 / 0.6; English "He said to him" follows the Greek); Latin 22:36 "magnum" vs 22:38
  "maximum"; Greek 22:38 order variant 'πρώτη καὶ μεγάλη' (1.32); 22:37 τῇ before καρδίᾳ (3.32) no translation effect.

## REVIEWER HANDOFF (~13:4x UTC): PR #1 + Matthew 11:10 (records as REPORTED by the reviewer; not owner decisions)
- RX1 (reviewer, INTF verse-level TEI, external, as reported): Matt 22:37 Θ (038) and 13 retain soul and ADD strength; 33
  SUBSTITUTES strength for soul. (Consistent with the reviewer's RM1 self-correction.)
- RX2 (reviewer, INTF TEI, as reported): Matt 22:39 B (03) first hand αγαπησις, corrected αγαπησεις; verb present in both.
- RX3 (reviewer, replay of all stored witnesses + Studio inspector): δὲ unit omission 3.91 vs inclusion 3.14, unit confidence
  .836. "This is a proposed Greek editorial change; no English update."
- RX4 (reviewer): draft PR #1 https://github.com/Dotty777/Saints-Critical-Text-Studio/pull/1 (base claude/great-maxwell-kzbpt9 @
  2bebbc3, head codex/matthew-manuscript-display @ af43c1004768bddd653e828a71d07a153424d57b; commits 421522bc, af43c100;
  files: Matthew 22 Greek export json/md/tsv, studio/apparatus_witnesses.py, studio/collator.py, tests/test_studio.py).
  NOT merged by the main session; nothing posted on GitHub; CI (unittest 3.12 / 3.13) in progress at ~13:40 UTC.
- RX5 (reviewer, Matt 11:10): TXT and JSON confirmed; all 30 Greek witnesses with ἐγώ; Latin enim / ante faciem tuam / ante
  te; Greek Exod 23:20 verbatim opening after καί; Hebrew Mal 3:1 "before me" vs Matthew "before you". Recommends RETAINING
  the English.
- RX6 (reviewer precision, correcting the main session's "three treatments" wording): Mark has no second Greek phrase to
  translate; Matthew and Luke present two English renderings of that phrase; Mark represents a Greek textual difference.
- Main-session measurements so far (git show 2bebbc3 vs refs/remotes/review/pr1 = af43c100; read-only):
  Matthew 22 JSON: only verses 37 and 39 differ (+ top-level updated_at). 22:39 critical_text "Δευτέρα δὲ ὁμοία αὐτῇ· ..."
  (0.395) -> "Δευτέρα ὁμοία αὐτῇ· Ἀγαπήσεις τὸν πλησίον σου ὡς σεαυτόν." (0.828); unit 1 'om.' [B (03), א (01), SRGNT,
  Nestle1904 | + THGNT, Tisch8, WH1881 apparatus-only] 3.91 vs 'δὲ' 3.14, unit confidence 0.836 (= RX3); unit 2 'ὁμοία
  αὐτῇ' 0.99 now over ομοιωσ (B, 0.98) and ομοια ταυτη (D, 0.0); the base's 'Ἀγαπήσεις' om. (B, 1.1) unit is gone. TSV 22:39
  variants 4 -> 3, note 'external: uncertain choice' dropped. NA28 (TAGNT) stays on the δὲ side (apparatus-only).
  Pinned English Matthew.txt 22:39 "A second is like it: ‘You shall love your neighbor as yourself.’" - no "And", so it
  already agrees with the omission (consistent with RX3 "no English update").
  Code: the fix is a verse-specific rule witness_alignment() in studio/collator.py (fires only for Greek matthew 22:37/39),
  used by align_witnesses_for_verse (voting) and record_apparatus_witnesses (apparatus-only). No Round C patch touches
  collator.py, apparatus_witnesses.py, tests/test_studio.py or the Matthew 22 export (grep of R/*/sp-r*.patch, *.diff).
  Independent read-only verification workflow launched: wf_3ca05bfa-7b5 (lenses pr-code, pr-data, pr-parallels,
  pr-integration, m1110-text, m1110-refute; synthesis).

## Mark verification run (wf_dd817b03-880) SYNTHESIS (R/codex-ed/rv/verify_mark_syn.json): COMPLETE
- 21 claims: RV1-RV8, TA, TC, TD, N1-N5, U1-U4 confirmed / confirmed_with_qualification; TB 'refuted' = r9 candidate-patch
  behaviour (false 7:15 rival flag), not a reviewer claim. Lenses agree on every claim. NOTHING REOPENS a resolved reviewer row;
  its 'disagreements_with_reviewer' are the qualifications already accepted (RV1 lengths/independence, RV6 adopted Latin
  'ante te' + 'ego') plus wording precisions: RV4 the Studio Greek does NOT drop Mark 7:16 - it prints it in ⟦ ⟧ (0.19,
  needs_review); "only one text stream" counts voting witnesses only (A, D, W, Θ, f1, f13, 33, 565, 700, 892, 1424 carry it as
  apparatus-only); RV7 Greek Malachi has ἐπιβλέψεται ὁδὸν (not preparation; the Hebrew וּפִנָּה־דֶרֶךְ is); RV8 D 'του θυ̅ υμων',
  W + Isa 40:4-8, Hebrew singular מְסִלָּה.
- RESOLVED technical-review item: Mark 1:2 slot 16 'om.' 5.73 = 5.61 + LECTIO_BREVIOR_BONUS 0.12
  (studio/brains/offline_philological.py:57, added at 2772-2776 to an 'om.' group holding a witness of weight >= 0.96; the weak
  function-word homoeoteleuton finding does not withhold it, textual_analysis.py:418-431). Not a defect; removed from the
  technical-review list (extra.md item 9 updated). Same mechanism plausibly explains the 2bebbc3 Matt 22:39 'Ἀγαπήσεις' om.
  (B) 1.1 = 0.98 + 0.12 (inference; pr-data lens asked to confirm).
- Tool findings for integration: = TA-TD above (already recorded); adds Mark 13:20 'εκεινας' to the ἐκεῖνος -> ἐκεῖσε r9
  mis-resolutions (log lines only); 'proto' run assumed = r9fix3 (not verified by the agent).
- Ranked next rows from the synthesis: (1) Matt 11:10 (already nominated); (2) Matt 3:3 vs Luke 3:4 - λέγοντος adopted in
  Matthew (Latin 'dicentem') but not rendered in the English; in Luke a non-adopted Byzantine addition (slot 8, 1.32); identical
  English shapes; (3) Mark 8:1 u0 / 13:20 ἐκεῖνος forms (tool, stats-cache r10); (4) English verse gaps Mark 9:44, 9:46, 11:26,
  15:28 like 7:16 (Studio bracket status not yet read); (5) Matt 22:39 δὲ - superseded by PR #1; (6) Luke 7:27 'ahead of Thee'
  vs Matt 11:10 'before Thee' (style); (7) John 1:23 speech boundary (punctuation).
- Unresolved / cannot_check: all external-edition claims (die-bibel RH 2006, Brenton, Swete 1901 print, First1K sourceDesc,
  printed NA28); Mark quotation rows from the 0ba6960 run (not re-run at 2bebbc3).

## REVIEWER UPDATE (~14:1x UTC): PR #1 head 60e472cfff5d644eb36780995d460287257ea65f (records as REPORTED; my checks separate)
- RX7 (reviewer): docstring of witness_alignment() rewritten at 60e472c: "Pair transcribed words before the engine classifies
  readings and counts their support. Reviewed spans can change which reading a manuscript supports, including an omission."
  Main-session check: git diff af43c100..60e472c = studio/collator.py only, docstring + operator spacing (adj + 2); no
  behaviour change. => my design-note wording point is ADDRESSED.
- RX8 (reviewer): the existing shorter-reading adjustment (LECTIO_BREVIOR_BONUS) accounts for .12 of the 3.91 omission score.
  Consistent with the main-session/Mark-synthesis finding (offline_philological.py:57, 2772-2776); arithmetic: 3.91 - 0.12 =
  3.79 witness weight (B 0.98 + א 0.96 + SRGNT + Nestle1904); base om. 2.93 = 2.81 + 0.12 (bonus already present at 2bebbc3
  via א 0.96) - inference from the totals; pr-data lens confirming from the code.
- RX9 (reviewer): NA28 prints δὲ; the proposed Studio reading (omission) remains in DRAFT. (Studio export: NA28 (TAGNT) is on
  the δὲ side, apparatus-only.)
- RX10 (reviewer, Windows): suite 1,054 tests, 384 skipped, 0 failures; both new regressions fail on the original checkout and
  pass on the repair; the Studio inspector and a fresh open trilingual chapter report display the correct readings; results
  and Münster source links are in the PR.
- GitHub CI (read-only gh api): af43c100 unittest 3.12 / 3.13 completed SUCCESS (two runs each); 60e472c in progress at
  ~14:1x UTC. Verification workflow wf_3ca05bfa-7b5 examines af43c100 (code identical to 60e472c apart from the docstring).

## PR #1 verification wf_3ca05bfa-7b5 - lens pr-code (af43c100; code = 60e472c except docstring) - R/codex-ed/pr1/pr-code.json
- Confirmed (stored strings / export / code, read-only): R1/P1 22:37 Θ, 13 keep soul + add strength (Θ also lacks τῇ before
  soul); 33 substitutes; R3/P4 3.91 / 3.14 / 0.836 match the export, and a replay of the COLLATION step only (8 stored voting
  texts, PR code, pivot SBLGNT or B) puts B under 'om.' in the δὲ unit (at 2bebbc3: under 'ομοιωσ'); brain not re-run (needs
  studio.db / lexicon / corpora). P5: witness strings identical; only verses 37, 39 change. O1: production passes book_slug,
  chapter, verse (engine.py:808 / :995); O2: opcodes in bounds, contiguous, both directions, no off-by-one; O3: CI green on
  af43c100. 22:37 rule never fires in the VOTING collation (no voter has the strength clause): apparatus-only change, Θ also
  moves to 'om.' of slot 18 τῇ; adopted text / 0.519 unchanged. In production 22:39 takes the forward branch (pivot SBLGNT).
- cannot_check: Münster corrector αγαπησεις (not in stored data; external); INTF TEI.
- Qualification R4: the desktop inspector is not an independent check - it shows the stored record and its collate actions
  call engine.collate_and_adjudicate, the same path that wrote the export.
- PR observations: PO1 MAJOR (editorial / convention): a hard-coded book/chapter/verse rule inside the voting collator changes
  the adopted Greek (δὲ dropped; 0.395 -> 0.828) and NOTHING in the output records that an alignment override applied (no unit
  note, versification note, finding or evidence pointer; cf. source_repairs.py logged exact-match entries and AGENTS.md
  invariants 9, 10, 14 on visible, logged repairs - no invariant names alignment overrides, so a convention gap). Suggest a
  small data table with evidence reference, a unit note when a span fires, a docs/AGENTS.md entry, owner approval for the
  22:39 text change. PO2 minor: docstring "never ... votes" inaccurate - ADDRESSED at 60e472c (main-session check), though
  'reviewed spans' still implies a registry that does not exist. PO3 minor: the 22:39 rule requires B's first-hand spelling
  αγαπησισ exactly (edition side accepts both); a re-import with the corrector's αγαπησεισ would silently fall back to the
  old misalignment in the voting collator (probe confirmed); accept both / compare folded keys; warn when a listed span does
  not apply. PO4 minor: tests check only the verb slot - not the δὲ unit, not an edition without δε (has_de False), not א's
  equal verb, not the engine wiring. Both new tests FAIL / ERROR at 2bebbc3 code (pin the fix). PO5 note: getattr fallbacks
  in apparatus_witnesses.py:444-445 would silently disable the rule (not reached in production). PO6 note: theoretical double
  insert at the same index (cannot happen on the real data). PO7 note: no other difflib path bypasses the rule for these
  verses. PO8 note: removing 'import difflib' safe; pyflakes clean.

## PR #1 verification - lens pr-data (git show 2bebbc3 vs af43c100 exports; R/codex-ed/pr1/pr-data.json)
- Confirmed: R2/R3/P1-P3 (22:37 Θ, 13 add strength; Θ om. article before soul; 33 substitutes; 22:39 B om. δὲ, ὁμοίως,
  verb present); R8 0.836; P6 only verses 37/39 change, witness strings identical; O1 verse confidences follow the product
  formula; O2 base 'Ἀγαπήσεις ] om. B' 1.1 = 0.98 + LECTIO_BREVIOR_BONUS 0.12 (CONFIRMS the main-session inference);
  O3 TSV/MD = JSON at 22:39. cannot_check: INTF TEI; B corrector αγαπησεις (not stored locally; local B form is from the CNTR
  transcription).
- Qualifications to the reviewer / PR body (not disagreements on the readings):
  (a) R7/P5: only the 8 voting witnesses carry weight; the 21 apparatus-only witnesses add 0.0 and split 3 om. / 18 δὲ by
      headcount, so "replaying ... 21 additional witnesses" does not support the omission; the decision is driven by the 8
      voters. 3.91 includes the 0.12 bonus (3.79 vs 3.14 without it; the lens reports 3.79 vs 2.54 on the calibrated scale).
  (b) R9: "no English update" holds (no English word depends on δέ), but after the PR the Saints Greek omits δὲ while the
      English's declared base NA28 (source-checks.json) and the Studio Latin "Secundum autem simile est huic" include it;
      the English "A second is like it" renders neither; the chapter-22 English records do not note this. Suggestion: if
      the owner accepts the Greek change, a one-line note that δέ / autem is unrendered by design.
  (c) P4: the spelling record pools B's αγαπησισ with א's identical form and BHP; it does not label it first hand; the
      correction is recorded nowhere locally.
  (d) M2 (my wording): 3.91 at 2bebbc3 was a sum across two readings (om. 2.93 + B's separate 'ομοιωσ' 0.98), not a
      recorded om. total.
- Base 22:37 mis-records were WORSE than I described: Θ's soul clause effectively dropped (Θ under 'τῇ' before ψυχῇ and
  'ισχυι' for ψυχῇ, absent from the insertion unit); 13's insertion before διανοίᾳ with shifted word boundaries. PR fixes
  all three; 22:37 adopted text, 0.519, voting weights, TSV row unchanged. No other tracked file holds the 22:39 Greek text.
- NEW PRE-EXISTING technical-review items (unchanged by the PR; list, do not fix): OBS4 Matt 22:37 slot 12: 33 listed under
  'om.' for the article before καρδίᾳ although its string reads 'εν […] τη καρδια σου' (gap word '[…]' paired with ὅλῃ;
  apparatus_witnesses.py:450 tests LACUNA_MARK '…', not GAP_WORD '[…]', for lost_inside - consistent with, not proven).
  OBS5 Matt 22:39 slot 2: αὕτη ('this') of WH1881, TCGNT, 565, 892, 13, 1424 folded into lemma ὁμοία αὐτῇ by
  accent-insensitive comparison, while the stored SBLGNT reference apparatus (verse 1 rationale) treats 'αὐτῇ ] αὕτη WH' as
  a real variant; that reference apparatus has no δὲ entry at 22:39 although stored WH1881 lacks δὲ (WH brackets external).
- PR observations: OBS1 note (verse-specific override; same patterns elsewhere not addressed - cf. pr-parallels lens);
  OBS3 minor: state in the PR record that the decision is driven by the 8 voters and the apparatus witnesses did not vote.

## PR #1 HEAD fa9e8589900767576f577e03ce2235053146920c (reviewer commit "Trace the reviewed alignments and preserve the
## adjacent manuscript readings"; ~14:3x UTC). Reviewer statements (RX11-RX16) and main-session checks kept separate.
- RX11 (reviewer): incorporated the in-verse findings: 33 now attests the article before heart after the damaged word; the
  six explicitly accented αὕτη transcriptions display as a separate non-voting reading; the verse note identifies the
  ambiguity of unaccented αυτη. RX12: both verses carry Münster citations visible in the inspector and exports. RX13: the
  alignment handles B's first-hand and corrected verb spelling with either pivot and with or without δὲ in the comparison
  edition. RX14: three focused tests pass; exact six sigla and both revised source notes verified in the inspector. RX15: δὲ
  decision and all witness texts unchanged from the earlier head; the 8 voting witnesses determine the scores, the other 21
  give apparatus evidence. RX16: the wider NT survey is to be tracked separately from these two repairs.
- Main-session checks (read-only git show / sparse scratch worktrees, removed afterwards; checkout still 2bebbc3, clean):
  * git diff 60e472c..fa9e858: collator.py (CollatedVerse.alignment_note; _MATTHEW_ALIGNMENT_NOTES with INTF docIDs 20038,
    30013, 30033 / 20003; witness_alignment(base, witness, language, cv) sets cv.alignment_note when a reviewed span fires;
    B side accepts αγαπησισ and αγαπησεισ), apparatus_witnesses.py (record_apparatus_witnesses appends an analysis entry
    canon 'reviewed manuscript alignment', strength 'info'; Matt 22:37 block splits 33's '[…] τη' so τη is an insertion;
    Matt 22:39 block assigns an exactly NFC 'αὕτη' segment to a separate variant), tests (3 Matthew tests), Matthew 22
    json/md/tsv.
  * Export: vs 60e472c AND vs 2bebbc3 only verses 37, 39 differ (+ updated_at); witness_readings identical to 2bebbc3 for
    all 46 verses; 37 and 39 critical_text and verse confidence unchanged (0.519 / 0.828); 22:39 δὲ unit unchanged (=RX15).
    37 slot 12: 33 moved from 'om.' lemma witnesses to the 'τῇ' variant (weight 3.32 unchanged; 33 apparatus-only; unit
    0.593 unchanged); stored 33 string "... εν […] τη καρδια σου ...". 39 slot 2: new variant 'ομοια αὕτη' [13 (f¹³), 1424,
    565, 892, TCGNT (Byz), WH1881] weight 0.0; their stored strings all have αὕτη (rough breathing + acute; WH1881 and
    TCGNT 'ὁμοία αὕτη'); L (019) 'αὐτη' (no accent), Θ 'αυτῆ', 33 'αὐτῆ', 1 / 700 'αὐτῆι', א / W / TR-Elzevir 'αυτη' stay
    with the lemma (= the note's unaccented-ambiguity point). Analysis entries with the INTF links present in JSON and MD;
    TSV note column 'reviewed manuscript alignment'.
  * Tests: TestCollatorRules on fa9e858 - 16 tests OK (python3 -B, scratch HOME/TMPDIR, no data needed); the three
    Matthew tests copied onto the 2bebbc3 code: 2 FAIL + 1 ERROR (they pin the repairs).
  * Earlier PR observations: PO1 main point ADDRESSED (a visible, cited 'reviewed manuscript alignment' entry now appears in
    the verse output); still open as notes: rules live as code in three places (collator + two apparatus blocks; the table
    holds only the notes), no docs/AGENTS entry, owner approval of the 22:39 text change (PR stays draft). PO2 addressed
    (60e472c). PO3 ADDRESSED (both spellings, tested). PO4 largely ADDRESSED (δε present/absent, both spellings, both
    pivots, δε deletion and ὁμοιωσ pairing asserted); engine wiring (engine passing book_slug / chapter) still untested.
    PO5 resolved in apparatus_witnesses (cv passed through; cv.chapter / cv.verse are CollatedVerse fields).
  * New notes (minor/cosmetic): the separate reading displays as 'ομοια αὕτη' (first word from an unaccented minuscule)
    while WH1881 / TCGNT print 'ὁμοία αὕτη'; witness_alignment now has a side effect (sets cv.alignment_note).
- Verification workflow wf_3ca05bfa-7b5 (running) examined af43c100: its pr-code / pr-data findings above are superseded
  where fa9e858 addressed them; its pr-parallels lens = the wider NT survey -> tracked SEPARATELY per RX16 (results recorded
  when they arrive, not tied to PR #1).

## PR #1 verification - lens pr-integration (measured at fa9e858 unless stated; R/codex-ed/pr1/pr-integration.json)
- No file overlap with any Round C patch or proposal diff (incl. output-safety sp-r9, rights sp-r9); every Round C patch
  applies identically on 2bebbc3 / af43c10 / 60e472c / fa9e858 (26 touched paths have identical blobs); nothing in Round C
  pins Matthew 22:37/39 values; PR code cannot reach the trilingual layer (no imports of collator / apparatus_witnesses);
  merge expected conflict-free (disjoint paths; no merge-tree run).
- MAJOR for the push procedure (O1): merging PR #1 makes the Greek exports differ from vendored/public_snapshot.json (pinned
  to GitHub main 8cba0d5) -> snapshot-gated exact-count trilingual tests skip as 'local mode'. Main-session check of GitHub
  Actions logs (read-only): fa9e858 run 47657399123, both jobs "Ran 1055 tests", "OK (skipped=368)", 20 skip lines
  "local mode ... greek 05_Salvation/44_Matthew: file contents differ from the public snapshot"; 2bebbc3 run 47512527652
  "Ran 1052", "OK (skipped=346)", 0 local-mode lines. Re-pinning = OWNER DECISION (not in Round C).
- MAJOR for the gate script (O2): integrate.js BASE=2bebbc3 would flag PR #1's legitimate collator / export changes as
  forbidden-file edits if the gate were re-run after a merge. Protocol added to R/integrate/brief.md (last section): gate on
  2bebbc3 first, merge FETCH_HEAD last, post-merge path checks against FETCH_HEAD, full suite twice (merged exports; 2bebbc3
  exports root), targeted Matthew 22 runs against pre-registered expected differences (O5).
- Minor/notes: O3 sparse checks read exports from the main checkout (would not see PR #1); O4 extra.md item 9 reworded to the
  PR state; O6 lemmatizer caches rebuild once after the merge (only the δέ statistic changes), bridge cache reused; O7 PR head
  moved af43c10 -> 60e472c -> fa9e858 (record SHAs); O8 the English check folds 'ομοια αὕτη' back as orthographic (no
  finding lost; both function words). Cosmetic (PR export): 22:39 'disregarded' slot-3 entry now lists BHP's form with a
  leading typographic quote '‘ἀγαπήσεις' (was 'ἀγαπήσεις'), reason 'Koine/Uncial itacistic spelling' (was 'Spelling variant
  pooled before the vote').
- English-check effect of a merge (2bebbc3 trilingual code, chapter 22 only): 22:39 three B-misalignment artefact findings
  disappear; 22:37 two findings swap their singular-witness flag; δὲ itself no English-check effect.

## Matt 11:10 verification - lens m1110-text (2bebbc3 exports, pinned 9bd952d; R/codex-ed/pr1/m1110-text.json)
- Reviewer RX5 claims: R1 TXT = JSON confirmed; R2 all 30 stored Greek witnesses have ἐγώ - confirmed (stored = exported
  witness_readings; raw corpora not in the checkout); R3 Latin enim / ante faciem tuam / ante te confirmed; R4 Greek omits
  γάρ, Latin has enim confirmed; R5 Greek Exod 23:20 after καί = Matthew's opening - confirmed for the Studio's adopted text
  and its printed-edition witnesses (Studio has no LXX manuscript witnesses for Exod 23; two editions' 'ἄλλελόν' glitch is
  disregarded); R6 Hebrew Mal 3:1 'before me' vs Matthew 'before you' confirmed - the prepare-the-way wording is in the
  Hebrew (וּפִנָּה־דֶרֶךְ) and the Latin, NOT the Studio Greek (ἐπιβλέψεται ὁδὸν); the Saints English Malachi 3:1 follows the
  Greek ("he will look to a way before My face"); R7 (RX6 precision) confirmed for the ADOPTED text (16 Mark witnesses carry
  ἔμπροσθέν σου, weight 1.32; the Studio Latin Mark 1:2 adopts 'ante te'); R8 retain the English - nothing in the data
  conflicts; retention is the owner's decision. R9 external citations cannot_check.
- Main-session points: M1-M3, M5-M7 confirmed; M4 ("the same Greek gets three treatments") REFUTED IN FRAMING (data points
  confirmed) - as the reviewer said (RX6); I withdraw that wording.
- Owner consistency note (not a change request): the adopted Greek of Matt 11:10 and Luke 7:27 differs only by ἐγώ, yet the
  English renders both "I send"; the English differs only by "before Thee" / "ahead of Thee" where the Greek ἔμπροσθέν σου is
  identical; neither chapter record explains "ahead of". The Studio Latin tracks ἐγώ ("Ecce ego mitto" / "Ecce mitto").
- NEW PRE-EXISTING technical-review item (Luke 7:27 apparatus, non-voting, adopted text unaffected): 33 ('ιδου εγω α
  ποστελλω') and Θ (038) ('ιδου εγω αποστελω') listed under 'om.' in the ἐγώ unit (slot 6) although their strings have εγω;
  13 (f¹³) under 'om.' in the γάρ unit although its string reads 'ουτως γαρ' (captured in a separate 'ουτως γαρ' unit); 𝔓75
  absent from the ἐγώ unit. (Supersedes the vaguer earlier 'Luke 7:27 γάρ addition recorded twice'.)
- Explained generally: the same six voting witnesses score 5.73 in omission units (Matt 11:10 γάρ, Luke 7:27 ἐγώ, Mark 1:2
  ἔμπροσθέν σου) and 5.61 in lexical units; difference = LECTIO_BREVIOR_BONUS 0.12.
- Repo still 2bebbc3, clean.

## Wider NT alignment survey (lens pr-parallels, wf_3ca05bfa-7b5; R/codex-ed/pr1/pr-parallels.json) - tracked SEPARATELY from
## PR #1 per the reviewer (RX16); pre-existing at 2bebbc3, unchanged by PR #1 except Matt 22:39 B
- Mechanical symptom scan (a witness recorded 'om.' for a word that stands nearby in its string, with a non-om. record one
  word away) over all 260 Greek NT chapters at 2bebbc3: 989 hits (141 voting, 848 apparatus-only); at 60e472c / fa9e858: 988
  (140 voting) - only Matt 22:39 B gone. Not every hit is a defect (transpositions, repeated words). Cause consistent with the
  collator's left-aligned 'replace' handling (not proven per hit). Greek OT: 42 hits, 14 voting (all Sixtine/Brenton, none
  can change an adopted reading).
- Possible text-changing analogues of 22:39 (own recount moving one witness's admitted weight; engine calibration / canons /
  word conservation not modelled - NO flip proven): Matt 21:29 δὲ (א 'υστερον μεταμεληθισ απηλθεν'; δὲ 3.14 vs om. 2.95 ->
  om. 3.91-4.03; conf 0.406); Matt 14:10 τὸν (B and Nestle1904 lack it; τὸν 3.14 vs om. 2.03 -> 3.91-4.03; conf 0.535);
  Acts 16:29 τῷ before Σιλᾷ (B; τῷ 3.22 vs om. 2.73 -> 3.71-3.83); Mark 14:72 uncertain. Matt 13:28 (א) and Mark 6:23
  (B, Nestle1904, BHP) are voting misrecords masked by verse-level word conservation.
- Synoptic love-commandment / Malachi parallels: no voting misrecord at 2bebbc3; apparatus-only misrecords recur (Mark 12:29
  C, 13, 700; Mark 12:33; Luke 10:27 𝔓45, D; Gal 5:14 D F G; Jas 2:8 C; Rom 13:9 A; Matt 19:19 1424; Luke 7:27 33, Θ ἐγώ and
  γαρ recorded twice for 1, 33, Θ). Inside Matt 22 at fa9e858: 22:37 700 εἶπεν lost, D's lack of ὁ δὲ unrecorded; 22:40
  apparatus-only witnesses recorded twice with κρέμανται.
- Addition-unit scan b'': 37 voting entries hand-triaged -> 2 genuine unrecorded additions (details in the JSON).
- Owner relevance: PR #1 fixes the class only at Matt 22:37/39; applying its principle consistently implies the analogues
  above could change too once a general alignment fix lands - an editorial-policy question for the owner.

## Matt 11:10 verification - lens m1110-refute (adversarial; R/codex-ed/pr1/m1110-refute.json)
- No refutation of any reviewer claim; one minor WORDING disagreement with RX6: "Mark has no second Greek phrase" holds for
  Mark's ADOPTED Greek only - 16 of 31 stored Mark 1:2 Greek texts carry ἔμπροσθέν σου (voting RP2018, TR + A, 33, 892, Δ,
  565, 1, 13, 1424 and 6 TR/Byz editions; om. 5.73 vs 1.32, 0.99), and the Studio Latin adopts 'ante te'. Suggested wording:
  "Mark's adopted Greek lacks the phrase (a variant within Mark); the English follows that text, so Matthew and Luke give two
  renderings." Agrees with the substance of the reviewer's correction of my 'three treatments' wording (refuted in framing).
- Qualifications: R1 '30 witnesses' = 30 stored texts, 14 of them manuscripts (6 are TR forms); R3 the verbatim Exodus match
  is GREEK only - Hebrew Exod 23:20 has מַלְאָךְ (no 'my'); Matthew's μου agrees with Greek Exodus and Malachi; in Latin,
  Matthew's "Ecce ego mitto angelum meum" matches Latin Malachi, not Latin Exodus ("Ecce ego mittam angelum meum, qui
  præcedat te"); R4 PRECISION: Malachi's "before me" corresponds to Matthew's SECOND phrase ἔμπροσθέν σου ("prepare the way
  before ..."), while πρὸ προσώπου σου agrees with Exod 23:20; R7 my "Mark lacks ἐγώ" holds for Mark's adopted Greek only -
  most stored Mark witnesses incl. voting א have ἐγώ; safe wording: "Matthew's ἐγώ is unanimous and adopted; in Mark (20/31)
  and Luke (12/28) ἐγώ is a rejected variant" - so Matthew is the only Synoptic form whose adopted text matches Greek Exod
  23:20 in full; R9 retaining the English is supported provisionally - it does not close the English record's own pending
  'quotation referents' review; the γάρ/enim divergence should stay documented. Pinned English Malachi 3:1 follows the Greek
  and lists 'the looking verb and messenger identities' for review.

## RX17 - reviewer's additional INTF evidence for Matthew 22:39 (recorded as reported; cannot_check - no external fetch)
Reported by the reviewer (INTF verse-level TEI, docIDs 20001, 20003, 20005, 20032, 20019, 20035):
- Sinaiticus (01) first hand omits δέ; a corrector supplies it.
- B (03) omits δέ, with the different predicate ὁμοίως.
- D (05), W (032), L (019) and Z (035) explicitly include δέ; Z's following pronoun is damaged, its δέ legible.
- The reviewer is running the snapshot-gated tests against the old verified exports with the reviewed PR code (result pending).
My read-only checks against the stored 2bebbc3 data (scoped to what the Studio stores, not the manuscripts):
- Z (035) is NOT among the Studio's stored Matt 22:39 witnesses, so it adds documentary evidence outside the Studio's count.
- The stored א string is the first-hand form without δε (the corrector's reading is not stored as a separate witness);
  the stored L, D and W strings contain δε. This agrees with the report as far as the stored strings go.

## Next passage after Matthew 11:10 (main session, read-only; 2bebbc3 exports, pinned English 9bd952d)
Recommendation: Matthew 3:3. Rationale: Matthew splits Mark's composite citation (Mark 1:2-3) - Mal 3:1 / Exod 23:20 at 11:10
(done) and Isa 40:3 at 3:3 - so 3:3 completes that quotation across Matthew, Mark 1:3, Luke 3:4 and John 1:23, with
Greek Isaiah and Hebrew Isaiah both stored. Luke 7:27 stays the alternative (its apparatus defects are already listed, item 9).
Initial findings (mine, not reviewer-checked):
F1 Greek (conf 0.98): unit slot 5 διὰ (adopted) vs ὑπὸ (12 witnesses, weight 1.32: RP2018, TR, L, 565, 892, 1424 ...);
   English 'through' follows διὰ. slot 20 ποιεῖτε vs ποιειται (א, W; itacism) and ποιητε (L): spelling, no English impact.
   Apparatus-only: 700 αυτος, 1 om. γάρ, 700 φωνηι, 1424 του.
F2 λέγοντος is not rendered as 'saying' - but this is the English's CONSISTENT convention for Matthew's formula
   quotations (1:22, 2:15, 2:17, 4:14, 8:17, 12:17, 13:35, 21:4, 22:31, 27:9 all end in a colon without 'saying'),
   not a 3:3-specific omission. The Latin renders it (dicentem). At most a style note; not a defect.
F3 Quotation: Matthew/Mark/Luke αὐτοῦ vs Isa 40:3 LXX τοῦ θεοῦ ἡμῶν and MT לֵאלֹהֵינוּ ('for our God', singular
   'highway', 'in the desert'). English Isaiah 40:3 'make straight the paths of our God' follows the Greek plural 'paths'
   and attaches 'in the wilderness' to the voice (the Greek/NT reading, not the Hebrew's). I have not checked the
   English Isaiah's stated base, so this is an observation only.
F4 English consistency for identical Greek Ἑτοιμάσατε τὴν ὁδὸν κυρίου: Matthew 3:3 and Mark 1:3 'Prepare the way of the
   Lord'; Luke 3:4 'Prepare the Lord's way'. Isaiah 40:3 'make straight the paths' vs the Gospels' 'make His paths
   straight'. Quotation nesting differs (Matthew nests single quotes; Luke's quotation runs on to 3:5-6). Editorial
   (owner) choice, not a defect.
F5 Luke 3:4 adopted Greek has no λέγοντος (Byzantine adds it: 12 witnesses 1.32, RP2018, TR, 33, A, C, PT1904; 13 λεγων);
   John 1:23 has Εὐθύνατε (a different verb) - English to be compared.
F6 changes.json Matthew 3:3: changed false, 'Successful wording retained after individual review'; chapter note does not
   mention λέγοντος or διὰ/ὑπό.
To verify (reviewer): F1 against NA28/INTF; whether the colon convention (F2) is documented in the style guide; F4 Luke
3:4 wording choice; John 1:23 English; the quotation table pairing ot-141 / nt-006.

## RX18 - reviewer's independent Matthew 3:3 comparison (recorded as reported; INTF/NA28/Vulgate web sources cannot_check)
Reported: INTF first hands 01/03/032 δια, L 019 υπο; all four λεγοντος. NA28 διὰ + λέγοντος; Vulgate per ... dicentem.
All ten control verses have λέγοντος and the English colon; 22:31 introduces God directly (not a prophet). Observed house
practice; no express colon rule found in the available Markdown style files. Chapter logs retain Matt 3:3 and Luke 3:4
without explaining the different English word order. Isaiah README names Rahlfs-Hanhart 2006. Greek Isaiah plural paths of
our God; Hebrew a highway for our God plus בערבה; Synoptics his paths. English John 1:23 'Make straight the way of the
Lord' distinguishes Εὐθύνατε. Swete ot-141 links all four Gospel passages to Isa 40:3-5. Recommends keeping the English.
Qualification of my F1 wording ACCEPTED: 'spelling difference only' was wrong. ποιειται (01, W) and ποιητε (L) are real
diplomatic forms; ποιεῖται admits a different parsing (3sg pres. mid./pass. indicative); B ποιειτε, the parallel imperative
Ἑτοιμάσατε and Latin facite support the adopted reading. The Studio itself classifies slot 20 as '[Lexical, morphological,
or word-order variant]', not orthographic. My addition (likely, not tested): unaccented ποιητε can also be parsed as the
subjunctive ποιῆτε; context favours the imperative, with η/ει interchange.
Snapshot follow-up (reported): all 23 previously skipped test methods passed on PR code with the fingerprint-matched original
corpus, zero skips, 286.589 s. Preliminary reviewer preference for 22:39: omit, with the inclusion case recorded; awaiting my
panel synthesis before merging PR #1 into the feature branch.
My read-only checks (2bebbc3 exports; English repo 9bd952d at /home/user/Greek-Translation):
- Stored strings agree: B, א, W δια; L υπο (also RP2018, TR, 1424, 565, 892, PT1904, TCGNT and the TR forms; 12 total,
  weight 1.32); λεγοντ in 29 of 29 stored texts; B ποιειτε, א/W ποιειται, L ποιητε. Latin 'rectas facite'.
- isaiah/README.md:7 names Rahlfs-Hanhart 2006 as the provisional base: confirmed. john/John.txt:31 confirmed verbatim.
  luke/changes.json v3-4: changed false, 'retained after individual review': confirmed; Luke ch.3 notes do not mention the
  wording (keyword search). TRANSLATION-STANDARD.md / README.md: no colon or 'saying' rule found (scoped to those files).
- 22:31 is God's speech (τὸ ῥηθὲν ὑμῖν ὑπὸ τοῦ θεοῦ λέγοντος): agreed; it was a weaker control than the nine prophet formulas.
- Count difference, unresolved: my earlier grep of the fa9e858 CI log found 20 lines with the 44_Matthew 'file contents
  differ' phrase; the pr-integration lens reported 22 'local mode' skips (= the net skip delta 368 - 346); the reviewer reports
  23 methods on Windows. The job logs now return 404 to a read-only GET, so I cannot recount. No consequence for the result
  (zero failures, zero skips in the reviewer's run).

## PR #1 verification synthesis (wf_3ca05bfa-7b5; saved R/codex-ed/pr1/synthesis.json) - NEW items only
Disagreements with the reviewer (new): stored B (03) at 22:39 is a CNTR transcription ('Codex Vaticanus Direct
Transcription (CNTR Early MSS)'), not INTF; the fa9e858 note cites INTF docID 20003 for it -> word as 'stored CNTR B reads
αγαπησισ, agreeing with the reviewer-reported INTF first hand'. 'Six stored transcriptions' -> six stored texts (TCGNT and
WH1881 are printed editions). Exod 23:20 verbatim only in printed LXX editions (no LXX MSS stored; Swete does not link Exod
23:20 to Matt 11:10). Matthew's ἔμπροσθέν σου answers Malachi, πρὸ προσώπου σου follows Exodus; English Malachi follows the
Greek ('he will look to a way'). Luke 7:27 'ahead of Thee' consistency stays open.
PR observations (new beyond PO/OBS rows): silent fallback when a listed span fails to match (the note just disappears); tests
do not exercise engine wiring (engine.py:808, 995) and getattr fallbacks would disable the rule silently; no data table or
docs entry for alignment overrides (cf. AGENTS.md invariant 10 for source_repairs). Pre-existing, PR-regenerated chapter
(apparatus-only, no weight): 22:37 700 'ο δε ις̅ ειπεν αυτωι' recorded only as ις̅ at ἔφη; D lacks ὁ δὲ, unrecorded; 22:40
twelve apparatus-only witnesses recorded twice (slots 7 and 8), unchanged by the PR. 𝔓75 absent from Luke 7:27 ἐγώ unit is
consistent with the lacuna rule (withdrawn as a defect).
Next-passage candidates from the synthesis (raw-weight recounts, not engine output): Matt 21:29 δὲ (א misplaced; 3.14 vs 2.95
-> 3.91; English 'but afterward' may render δέ), Matt 14:10 τὸν (Greek-only), Acts 16:29 τῷ (no pinned English).

## δὲ panel (wf_93c11689-9f0) interim lens results - single lenses, NOT the judged recommendation
- documentary (saved R/codex-ed/de2239/documentary.json): 11 of 13 stored MSS have δέ (only א, B lack); B's 'δευτερα ομοιωσ'
  is singular; Latin autem 6/6; counterfactuals: no bonus 3.79 v 3.14 (om.), B not counted 3.14 v 2.93 (δέ), א removed
  3.14 v 2.95 (δέ); Matthew precedent: all 10 δέ units where א and B both lack it are omitted at 0.98-0.99 (incl. 25:22),
  and the 4-v-4 split occurs 8 more times in Matthew, each omitted at 0.836.
- internal (saved internal.json): close to balanced, leaning slightly to δέ (Matthew's second-member δέ at 8:21, 21:30,
  26:71; δέ ~27/1000 words vs Mark ~14; among MSS only א simply omits, B has different wording); no parallel supplies δέ
  (Mark 12:31 adopted 'δευτέρα αὕτη'); no specific scribal mechanism; 0.84 not justified either way. Recommends: do not take the
  text change automatically - owner lock (README.md:88); decide 21:29 / 22:39 / 25:22 as one group (Saints today δέ, δέ, none;
  after PR δέ, none, none; NA28/SBLGNT δέ in all three); English 'A second is like it' fits both. Next passage: Matt 21:29.
  Lens conflict with documentary's precedent argument: for the judge.

## RX19 - reviewer's Matthew 21:29 follow-up (recorded as reported; INTF cannot_check; engine run not reproduced here)
Reported: the disputed δέ is the SECOND one (after ὕστερον). א* υστερον μεταμεληθις απηλθεν; W υστερον δε μεταμεληθεις
απηλθεν. B reverses the sons' replies: B 21:29 εγω κε και ουκ απηλθεν; B 21:30 the refusal + υστερον μεταμεληθεις απηλθεν
(hence the longer content-mapped B column at 21:29). NA28 and Latin 'postea autem' support the English 'but afterward he
changed his mind and went'. Studio's א misalignment confirmed (participle paired with δὲ, participle marked missing).
Isolated run of CriticalTextEngine.collate_and_adjudicate on the archived chapter strings with only that pairing corrected in
memory: the particle vote then favours omission, but verse-level word conservation restores δὲ (72% weighted support for two
occurrences in the content-mapped verse); the adopted Greek still has δὲ. The raw recount predicted a flip the pipeline does
not make. Whole-verse counts cannot identify which δέ B's reordered material supports. No repository edit. PR body corrected
(CNTR/INTF provenance; 'six stored texts'); the three inherited 22:37/22:40 display issues reproduced at both heads and
tracked in Dotty777/Saints-Critical-Text-Studio#2 (opened by the owner account; open).
CORRECTION of my earlier claims: the 'analogues' list (Matt 21:29 δὲ 3.14 v 2.95 -> 3.91; also the synthesis' next-passage
candidate 1 'same mechanism and the same numbers as 22:39') was a raw-weight recount. For 21:29 the reviewer's engine run
refutes the predicted text flip. Matt 14:10 τὸν and Acts 16:29 τῷ remain raw recounts, not pipeline results: unverified.
My read-only checks (2bebbc3 export; offline_philological.py _conservation_fix 2547-2663, _family_weighted_sum 151-156):
- Stored strings agree: א 'ο δε αποκριθεισ ειπεν ου θελω υστερον μεταμεληθισ απηλθεν' (1 δε); W 'ου θελω υστερον δε
  μεταμεληθεισ'; B and Nestle1904 at 21:29 begin 'προσελθων δε τω δευτερω ειπεν ωσαυτωσ ο δε αποκριθεισ ειπεν ου θελω
  υστερον μεταμεληθεισ' (2 δε, neither after ὕστερον); B 21:30 'ο δε αποκριθεισ ειπεν εγω κε̅ και ουκ απηλθεν'. English
  Matthew.txt:777 and Latin 'Postea autem, pœnitentia motus, abiit' confirmed. Unit slot 8: δὲ 3.14 v om. 2.95 [B, SRGNT,
  Nestle1904] and 'μεταμεληθισ' [א] 0.96; conf 0.406; verse 0.388.
- The 72% reproduces: voters with δε twice = SBLGNT, BHP, Nestle1904, RP2018, TR, B = 5.02 of 6.93 = 0.724 (each voter its
  own family under the _edition_family fallback; cv.witness_families at run time not checked). Lacking: SRGNT, א (1.91 +
  0.12 < 5.02), so the 'deliberate decision' exemption does not apply and the deficit rule restores δὲ.
- Which δε: B's and Nestle1904's second δε is the one in 'προσελθων δε τω δευτερω' (their reordered 21:30 material mapped into
  21:29), not one after ὕστερον. Counting only witnesses with δε after ὕστερον: 3.14 of 6.93 = 0.453 < 0.5, no restore.
  So under the corrected pairing the printed δὲ at 21:29 rests on that verse-level count (likely an artefact of the
  content mapping; not engine-tested here). This sharpens the reviewer's caveat; it does not change the result.
- 22:39 contrast: voters with δε = 3.14 of 6.93 = 0.453 < 0.5 -> conservation cannot restore; consistent with the PR export.
Consequence for the δὲ synthesis: the 21:29 / 22:39 / 25:22 consistency question remains editorial, but the pipeline's own
behaviour differs (21:29 keeps δὲ via conservation; 22:39 omits; 25:22 omits at 0.98-0.99). The judge lens of
wf_93c11689-9f0 cannot see RX19; the main session factors it into the final recommendation.
- policy lens (saved R/codex-ed/de2239/policy.json; single lens, interim): recommends printing the omission (moderate
  confidence) because it is the edition's own 8-witness rule once B is recorded as stored (3.79 v 3.14 before the 0.12
  bonus), with THGNT, WH1881, Tisch8 agreeing; keeping δέ would be the edition's first human lock (0 of 92,363 committed TSV
  rows Human_Locked) and would in effect let apparatus-only NA28 decide a unit. Conditions before merging: (1) record the
  text change as an explicit owner decision; (2) present the unit as contested (0.836, needs_review false and no 'uncertain
  choice' note overstate a unit where the stored modern editions split 5 to 3, 2 to 2 among voters; needs_review has no
  confidence threshold; the note appears only below 0.5); (3) decide the analogues. Re-derived: 2bebbc3 model already
  preferred om. (0.575) with 'uncertain choice ... Treat this unit as undecided'. Owner route to keep δέ: Adopt variant in the
  desktop Studio (lock in git-ignored data/studio.db; exports Human_Locked=1; verse confidence 1.0; apparatus would still show
  om. as adopted after re-collation - inferred from code, not run). No word-level bracket convention (44 whole-verse ⟦ ⟧).
  ITS POINT 5 IS PARTLY REFUTED: 'fixing would flip' Matt 21:29 is a raw recount; the reviewer's engine run (RX19) keeps δὲ.
  14:10 / Acts 16:29 unverified.
- advocate-omit lens (saved advocate-omit.json; interim): omission 'defensible' and more consistent with the edition's method:
  Luke 10:30 has the identical voter split (3.91 v 3.14, 0.836) and prints no δέ; at 2bebbc3, 66 of 68 NT units where B and
  א both lack δέ and a voter has it print the omission (NA28 and SBLGNT each omit in 64); Matt 25:22 already omits against
  NA28/THGNT/SBLGNT; at Mark 12:31 11 of 16 stored MSS add a connective to 'δευτέρα αὕτη' (pressure to add; harder reading
  without). Weaknesses it states: only א and B lack δέ (11 other MSS have it, incl. L, 33, 892); the win rests entirely on B,
  whose clause is reworded (ὁμοίως, B alone); without B 2.93 v 3.14; NA28 (the English's declared base) and SBLGNT keep δὲ.
  Recommends omission only as a recorded owner decision (lock), apparatus giving δὲ's full support and B's ὁμοίως, and
  confidence described as contested, not 84%. Internal inconsistency for the judge: 'critical editions 5 to 3' vs 'modern
  critical editions 3 to 3' (different sets). Its '21:29 identical corrected totals' is qualified by RX19 (pipeline keeps δὲ).

## δὲ panel JUDGE (wf_93c11689-9f0; saved R/codex-ed/de2239/judge.json) + main-session synthesis
Judge: print the omission (moderate confidence; 'no better than about 60/40', 0.836 overstates) on three conditions:
(1) explicit written owner decision (merging PR #1 is that decision); (2) unit shown as contested (6092e1c adds 'The presence
of δὲ is disputed…' to the JSON/MD verse note only; needs_review stays false, unit 0.836; TSV not in that commit); (3) one
written rule for the analogue units or recorded reasons. Evidence it re-derived: vote 3.79 v 3.14 (+0.12 -> 3.91); calibrated
support base δὲ 0.403 / om. 0.575, om. 0.588 with B left out (judge's recomputation of offline_philological.py:1077-1137;
NOT re-checked by me); Matt 25:22 omits at 0.98 against NA28/THGNT/SBLGNT + 12 MSS; Luke 10:30 same 4-v-4 split omits at
0.836. For δέ: 11 of 13 stored MSS; NA28/SBLGNT/BHP; B's omission inside singular ὁμοίως; Matthew's δέ habit; Latin autem 6/6.
Options: A omit (record ruling; unit-level contested flag + TSV; describe B as 'om. δὲ within singular ὁμοίως'; no lock);
B1 keep via Adopt variant lock (first committed lock, displays 1.000; apparatus still names om. after re-collation; vs 25:22);
B2 collate B's phrase as one unit (segmentation chosen for its result; contradicts the PR test); B3 do not merge (keeps B
misrecord) - not recommended; C word-level [δὲ] - no convention, needs new code. Timing: merge after the Round C push
(22 'local mode' skips at 6092e1c; integrate.js BASE pin); PR head now 6092e1c (note-only change; draft; CI success).
Next passage: Luke 7:27 (policy + next-passage lenses; the other four lenses picked Matt 21:29, which the judge keeps in the
δέ policy group).
MAIN-SESSION ADJUSTMENTS (not seen by the judge):
- RX19: the judge's '21:29 realigned -> 3.91 v 3.14' is arithmetic; the reviewer's engine run keeps δὲ at 21:29 through
  verse-level word conservation (72%, resting on B/Nestle1904's δε in the reordered προσελθων δε clause). Condition (3) stands
  in a changed form: after PR #1 the pipeline would print δέ at 21:29, none at 22:39 and 25:22 - the written rule must say
  whether 21:29's conservation-restored δέ is intended. 14:10 / Acts 16:29 remain unverified arithmetic.
- RX17: Z (035) adds a 12th manuscript with δέ (not stored); א's corrector supplies δέ (later hand; shows correction, not
  original reading); B's different predicate already weighed. These strengthen the inclusion column without changing the
  edition's 8-voter result.
- My recommendation: agree with the judge - omit, as an explicit owner decision with the unit marked contested; close call.

## PR #1 MERGED (checked read-only 2026-12-06 ~15:25 UTC)
gh api pulls/1: merged=true, merged_at 2026-12-06T15:19:17Z, merge commit 2dd3b4979984a958d25d4d5f6f0ab0cd8242b8e0, head
6092e1c. Remote claude/great-maxwell-kzbpt9 = 2dd3b49 (was 2bebbc3). Per the judge, the merge is the owner's editorial
decision for 22:39 (δὲ omitted). Remaining owner follow-ups: unit-level 'contested' presentation (needs_review false; TSV
note), the written rule for 21:29 / 22:39 / 25:22 (+ 14:10, Acts 16:29), issue #2 display items, snapshot re-pin.
Integration: follow brief.md 'If the feature branch has moved' - gate on 2bebbc3, merge FETCH_HEAD (2dd3b49 or later) last.
