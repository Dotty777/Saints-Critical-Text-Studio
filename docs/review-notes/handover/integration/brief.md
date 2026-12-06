# Round C integration brief (main session; DRAFT until every stream's final patch is fixed)

Tree: /tmp/claude-0/s/053848108704/scratchpad/work/merge (full checkout, detached at 2bebbc3b240b9cb579e49ceea681987124c8866b).
R = /tmp/claude-0/s/053848108704/scratchpad/work/roundc. Notes: R/integration_notes.md (read it all first).
Per-stream final reports: R/cont/<stream>-impl-latest.json (changes_needed_elsewhere, docs_proposal, owner_decisions,
owner_checks). Environment: `source R/env.sh <name>` (fresh data/output/cache per name; real inputs).

## Hard rules (unchanged)
- Never touch: studio/engine.py, collator, brains, parsers, source_repairs, apparatus_witnesses, db seeding, catalog
  voting tables, studio/concordance*.py, studio/lexica/*, studio/exporter* (R5 import move stays an OWNER DECISION).
- Never write studio.db, data/, corpora, Saints-*-Critical-Text/, Saints-Concordance-Pack/ (exports are read-only).
- Tier5/NC/ND/unknown-licence material never reaches open outputs; fail closed. OCR/CATSS are not public apparatus.
- No real user names in test paths. No model ids in code, docs or commits. Do not commit .claude/worktrees/.
- rm of variable paths: "${S:?}/${d:?}" form only.

## Apply order (git apply --index; stop and report on any failure)
1. R/tvtms-numbering/sp-r4.patch                      304b4ef72bd71575... (FINAL)
2. stats-cache: sp-r7/r8 from wf_17ce5c71 IF it gates (bridge rounding fix, cold == warm on real compare/all), else
   R/stats-cache/sp-r6.patch 17ceadd8c3b9815b... and the bridge-rounding defect is reported as open
3. R/stats-lexical/sp-r5.patch                        704be9fa4196b39c... (FINAL; its cli/english proposals are MUST-APPLY)
4. cli-versions: final sp-rN (sp-r5 a16403c0c1c64e43... if its r5 verifiers gate)
5. output-safety: sp-r6 IF it gates, else sp-r5 eda3a57cbdb4015f...
6. rights-r5: final sp-rN (sp-r6 17cd7762e6ea9e50... if its r6 verifiers gate)

## Cross-stream edits (integrator = the only worker on the merge tree)
A. stats-cache: R/sp-stats-cache-repair-r4/proposal_cli.diff (51ddf7dc) + proposal_test_cli.diff (a9d01925).
B. cli-versions: R/sp-cli-versions-repair-r5/proposed/test_trilingual_versions.diff (c948ddd0); tvtms.py main() --stats
   ensure_ascii=True + backslashreplace path line; snapshot.py main() json.dump ensure_ascii=True.
C. tvtms: R/sp-tvtms-numbering-repair-r4/proposal_cli_compare.diff (2463354a). Its cli.py hunk conflicts with cli-versions'
   mapping_opinions_of(ctx, given_file=None): keep that signature + given branch, add
   `params = getattr(ctx, "opinion_parameters", None); if params: out["parameters"] = params` before the warnings block,
   extend the docstring.
D. stats-lexical (final round's changes_needed_elsewhere; r5 files under R/sp-stats-lexical-repair-r5/):
   proposal_report.diff (07ba920c) - MANUAL MERGE into output-safety's report.py: keep output-safety's
   FUNCTION_WORDS_DIFFER_TEXT / LEXICAL_RELATION_TERMS / lexical_relation_definition(); add PAIR_BASIS_TEXT, the
   spelling-pair and [repeated: lemma xn] rendering and the undetermined wording; make LEXICAL_RELATION_TERMS agree with the
   'counted with repeats' rule; proposal_test_report.diff (c16932ae); proposal_cli_cached_build.diff (20030622);
   proposal_english_cache_status.diff (5376de99); proposal_snapshot_zlib.diff (dfa197a6); REQUIRED english.py 1.b
   (_content_tokens judges function words by form, keeps content homographs) and 1.a (reading_for_compare from lemmatize).
   If sp-r4 is used instead of sp-r5, take the r4 changes_needed_elsewhere instead.
E. output-safety (final round's changes_needed_elsewhere): cli wiring - RP.mark_cache_dir after mkdir in Run._cache_path
   and cmd_versions_fetch; run.check_cache_dir() BEFORE run.make_writer() in compare / all / bridge / english;
   registry.write_records items as listed.
F. cli-versions report.py items (output-safety's file, integrator): R2 atomic writes (tmp in same folder + os.replace for
   write_bytes / write_marker / write_manifest); R3 write_compare_book resets self.scope in finally; R4 output_sizes:
   versions/record-ledger.json counted as 'record ledger' (share LEDGER_REL). R1 (claiming-rerun resume after SIGKILL) is a
   design change: do NOT implement; list as follow-up/owner decision. Item 6 (NOTES.txt in versions/records refused):
   leave fail-closed, list for the owner.
G. rights: cli.py _print_versions + versions import summary print the reason when a Targum licence manifest is invalid
   (rights changes_needed_elsewhere 5, S5 visibility); --tvtms path gate (exports.gate_paths on the supplied path) if the
   final reports still ask for it and it is small; otherwise list it.
H. Owner's bridge cold-path determinism test: two independent direct `bridge build` runs -> reports identical, reuse flags
   built/built (stats-cache file tests/test_trilingual_stats_cache.py or test_cli).
I. docs/TRILINGUAL-COMPARISON.md: apply every stream's final docs_proposal; add the owner-decision list.
J. stats-cache r8 -> tests/test_trilingual_rights.py: R/sp-stats-cache-repair-r8/proposal_test_rights.diff (da513e56): the
   bridge cache without pack_rights is now REBUILT (K5), not reused; apply after the rights final patch. Also the pack.py
   same_cache_source docstring sentence it suggests.
K. report.py output_sizes kind_of: return None for top-level '.trilingual-*' bookkeeping dotfiles (.trilingual-pending.jsonl
   from cli-versions r7+), so the summary never counts a transient file (cli r8 also filters it in-stream).

## Checks on the integrated tree (each scoped to its conditions; record exact commands, times, counts)
1. Full suite: real (python -m unittest discover -s tests), ci312, ci313; also once with a ZIP in TMPDIR (output-safety
   regress minor). Trial stall re-check (faulthandler every 300 s).
2. measure.py counts; ciopfs (case-insensitive) run.
3. Owner checks: CRLF legacy versions fixture; lexical cases 1-3 + P1-P5 (R/main-p5/p5.py); cache warm==cold;
   unchanged-pack reuse of both caches; TVTMS A1-A4 (R/cont/owner-tvtms-numbering.md); CLI snapshot fixture (refuse +
   all products byte-identical; plain list exit 0) (R/cont/owner-cli-versions.md); rights owner checks (c)/(d).
4. Joel: english --book joel --include-local-only, pinned inputs, cold / warm / no --cache-dir: only manifest.json may
   differ (list TRILINGUAL-SUMMARY.md, the Joel detail JSON, summary/english-33-joel.json, summary/english.json).
5. Translation QA rows (owner T1-T3, reviewer R1-R13): english (deuteronomy, mark, leviticus from R/codex-ed/pinned) and
   compare (deuteronomy 6, mark 12) vs R/owner-tq/base: Deut 6:4/6:5, Mark 12:29/30/33, Lev 19:17 - status, lexical
   relation, flags, Latin-only item kept; report every difference from base.

## How the earlier checkpoint checks were run (reuse)
- /tmp/claude-0/s/053848108704/scratchpad/work/merge-run/run_all.sh: real = trilingual tests with real inputs (python3,
  env as in the script), ci312 / ci313 = full suite under xvfb-run with python3.12 / python3.13 and a copied test cache.
  At 3f01b97: real 572 OK; ci312 1051 OK (skipped 346); ci313 1025 with the 3 KNOWN env failures (python3.13 here has no
  tkinter: test_concordance, test_translit import errors; test_studio.test_outputs_go_to_sandbox). Same 3 on the trial.
- measure.py (work/merge-run/measure.py, also work/roundc/measure.py): status counts with/without TVTMS; compare with
  merge-run/after_3f01b97.json / measure_3f01b97.log.
- Trial integration (wt/trial-c6) found one cross-stream test interaction: output-safety's _open_folder fixture writes a
  quotations Markdown without its JSON -> cli-versions' I2 rule refuses (fix the fixture).

## If the feature branch has moved before the push (e.g. owner/reviewer PR #1 merged) - main-session protocol
(from the PR #1 integration-interaction lens, wf_3ca05bfa-7b5 pr-integration; R/codex-ed/pr1/pr-integration.json)
- Integrate and gate on 2bebbc3 FIRST (integrate.js BASE stays 2bebbc3). Before pushing, `git fetch origin
  claude/great-maxwell-kzbpt9`; if it is no longer 2bebbc3, merge FETCH_HEAD as the LAST step (own merge message with the
  attribution trailers), never force, never rebase. PR #1 touches only Matthew 22 Greek json/md/tsv, studio/collator.py,
  studio/apparatus_witnesses.py, tests/test_studio.py - disjoint from Round C paths; each Round C patch applies identically
  on 2bebbc3, af43c10, 60e472c and fa9e858 (git apply --cached --check).
- Post-merge checks (do NOT re-run the sparse checks: they read exports from the main checkout at 2bebbc3 and the trilingual
  code is byte-identical across the merge):
  1. `git diff --name-only <integration sha> <merge sha>` == exactly the incoming commits' paths (PR #1: the 6 above; re-read
     the PR head right before - it moved three times).
  2. Forbidden-file check against FETCH_HEAD (not 2bebbc3): `git diff --name-only FETCH_HEAD <merge sha>` == the
     integration's own paths only.
  3. Full suite on the merge commit TWICE: (a) with the merged exports - expect extra 'local mode' skips (CI at fa9e858:
     1055 tests, skipped 368 vs 346 at 2bebbc3; >= 20 skip lines "greek 05_Salvation/44_Matthew: file contents differ from
     the public snapshot 8cba0d5"), report them as expected with this cause; (b) with CTS_TRILINGUAL_EXPORTS_ROOT pointing at
     unchanged 2bebbc3 exports so the exact-count assertions still run. Re-pinning vendored/public_snapshot.json is an OWNER
     DECISION - do not re-pin in Round C.
  4. Targeted Matthew 22 runs on the merged exports (english Matthew 22; compare Matthew 22 with and without
     --include-nt-apparatus; quotations Matthew 22:37-39) and compare with the PRE-REGISTERED expected differences (attribute
     to 'PR #1 (head <sha>)', not to a stream): English 22:39 B-misalignment findings 3 -> 0, 22:37 singular flags swapped,
     book-summary deltas; compare 22:39 text, lat-grc b_tokens 10 -> 9 (ratio 1.0 -> 1.1111, relative 1.1111 -> 1.2346);
     quotations 'matthew 22:39' texts.greek, Lev 19:18 coverage 0.6 -> 0.6667, nt_tokens 10 -> 9; 'matthew 22:37-38'
     unchanged; measure.py matthew 22:39 greek length 60 -> 57; every product's exports/greek input digest differs; lemmatizer
     caches rebuild once (only the δέ statistic changes), bridge cache reused - do not compare cold/warm timings or 'reused'
     flags across the merge.
