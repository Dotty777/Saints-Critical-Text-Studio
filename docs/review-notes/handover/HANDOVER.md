# Handover, 6 December 2026: finishing Round C and the English tab

Read this first if you are continuing this work in a new session, for example on the owner's computer. Everything
the cloud session worked from that is not already in the code is in this folder. Paths inside the copied files that
start with `R/`, `cont/`, `wt/` or `/tmp/claude-0/` point to the cloud session's scratch folder and are **not**
available. The text around them describes what they held.

## 1. Where the branch stands

Branch `claude/great-maxwell-kzbpt9`, oldest first:

| Commit | What it is |
|---|---|
| `2bebbc3` | Last fully checked checkpoint. GitHub CI there: 1052 tests, OK, 346 skipped. |
| `2dd3b49` | Merge of PR #1, the Matthew 22 manuscript display work. |
| `60e3710` | **WIP snapshot, not a validation candidate**: the six Round C stream patches as they stood (section 3). Tests fail. A local run of the trilingual tests had 17 failures in the first 451 of about 1,049 tests. GitHub's runs on this commit and the next one were still going when this was written. |
| `a1cb295` | `Saints-English-Critical-Text/` (section 5) and the review panel records. |
| this commit | This handover. |

**GitHub CI on `60e3710`, Python 3.12:** 1531 tests ran; 19 failed; 370 were skipped.
- 22 of the skip lines say "local mode": PR #1 changed the Matthew 22 export, so the snapshot-pinned tests skip until
  the snapshot is re-pinned.
- The failures are all in three test files:
  - `test_trilingual_cli_versions`: the killed-run recovery and folder-settling tests, 16 failures counting subtests;
  - `test_trilingual_rights`: `PackGateLibraryTests.test_caches_trained_locally_are_not_reused_open`;
  - `test_trilingual_versions`: `SwordSyntheticTests.test_fetch_is_gated` and
    `StaleExportTests.test_one_changed_newline_after_a_downgrade_fails`.
- These are where the integration brief's cross-stream edits apply: B (the versions tests), E and F (the `report.py`
  atomic writes and the CLI wiring) and J (the rights cache test). That match is likely but **not confirmed**: check
  each failure after applying the edits.

`main` is still `8cba0d5` (25 November 2026) and was not touched. Nothing has been promoted, merged into main or
published.

## 2. Ground rules (the owner's standing instructions)

- **Owner decisions stay pending.** Flag them and do not decide them. Release and licence promotion are deferred.
  Voting-table edits are deferred.
- **One file, one worker.** Each stream owns its files (table in section 3). Do not edit one stream's files while
  working on another's.
- **Files never touched:**
  - `studio/engine.py`, the collator, `studio/brains/*`, the parsers, `source_repairs`, `apparatus_witnesses`;
  - database seeding and the catalogue voting tables;
  - `studio/concordance*.py`, `studio/lexica/*`, `studio/exporter*`.
- **Never written:**
  - `studio.db`, `data/`, the corpora;
  - the existing `Saints-Greek/Hebrew/Latin-Critical-Text` exports and `Saints-Concordance-Pack/`.
  - The exception is the owner's new `Saints-English-Critical-Text/`.
- **Rights fail closed.** Tier 5, NC, ND or unknown-licence material never reaches an open output. OCR and CATSS are
  not public apparatus sources.
- **Translation-QA rows are reviewer records, not owner decisions.** No source edition is edited because of them.
- **Modern English is retired** (owner decision, 30 November 2026). Do not reintroduce it or use it as a label.
- **Pushing:** only to this branch. Never force-push or rebase, and open no pull request unless the owner asks. The
  push gate is "push the exact SHA when every stream passes review".
- **No real user names** in test paths. Use `someone`.

## Paused, 6 December 2026, about 16:00 UTC

At the owner's request, the cloud session stopped all its work so this session can take over. Work stopped
unfinished, whose partial results are **not** available:
- rights round 10: the repair had not produced a patch;
- stats-cache round 10: the regress review had not reported;
- cli-versions round 8: neither review had reported;
- the English tab: its mapping and licence reviews had not reported, and no code was written.

Everything that had finished is in this folder. GitHub's own test runs on the pushed commits finish on their own and
can be read on the repository's Actions page.

## 3. Round C: the six repair streams

A stream **passes** when two independent reviews of its latest patch both report the following:
- an "attack" review, which tries to break it;
- a "regress" review, which looks for anything that got worse;
- in both: a clean worktree, passing owner checks, and no blocker or major finding.

All code paths below are under `studio/trilingual/`, apart from the tests.

| Stream | Files it owns | Latest patch (already in `60e3710`) | Status at handover |
|---|---|---|---|
| tvtms-numbering | `mapping.py`, `versions/tvtms.py`, `tests/test_trilingual_tvtms_numbering.py`, `tests/test_trilingual_versions.py` | round 4 | **Final** (passed) |
| stats-lexical | `compare.py`, `lemmatize.py`, `tests/test_trilingual_compare.py`, `tests/test_trilingual_stats_lexical.py` | round 5 | **Final** for its own files. One major finding lies outside them: a failed lemmatizer cache save is recorded as a reuse. The cross-stream edits D `proposal_cli_cached_build.diff` and `proposal_english_cache_status.diff` fix it and **must land with it**. |
| stats-cache | `bridge.py`, `english.py`, `tests/test_trilingual_english.py`, `tests/test_trilingual_stats_cache.py` | round 10 | Attack review: 2 major, 3 minor (the export's υσ̅ is glossed "sow"; short or damaged forms fall through to look-alike lemmas such as διατί → διάγω). Regress review not in yet. |
| cli-versions | `cli.py`, `manifest.py`, `versions/registry.py`, `versions/sword.py`, `tests/test_trilingual_cli_versions.py` | round 8 | Under review. No review result yet: its empty findings file is **not** a pass. |
| output-safety | `quotations.py`, `report.py`, `tests/test_trilingual_output_safety.py` | round 9 | Both reviews in: owner checks pass; 4 blockers, 7 minor and 2 cosmetic. The blockers are all archive shapes that can hide a module from the check: a tar member of a type Python's reader does not know, a tar whose first name starts like a ZIP, a ZIP member whose headers misstate its data, and a ZIP folder entry that holds data. Like rights, this stream keeps finding new edge cases each round. |
| rights | `exports.py`, `pack.py`, `versions/sefaria.py`, `tests/test_trilingual_rights.py` | round 9 | 15 findings, 5 blocker or major: licence text in new shapes still slips through. Round 10 was running in the cloud session. **This stream is not converging.** See its task file for the convergence rules. Remaining cases may need to be documented as known limits under owner decision 13. |

Three files in `streams/` for each stream:
- `<stream>-task.json`: the stream's brief, plus the round notes added after each review.
- `<stream>-latest-report.json`: the latest repairer report, with items fixed, `changes_needed_elsewhere`,
  `docs_proposal`, `owner_decisions` and `owner_checks`.
- `<stream>-open-findings.json`: the review findings against that patch. Each has repro, observed, expected and
  suggested fix.

**To continue a stream:**
1. Start from the code at `60e3710`. That stream's files there are exactly its latest patch.
2. Fix the open findings and add tests for them.
3. Have both reviews done again by someone other than whoever wrote the fix.

## 4. Integrating Round C (once every stream passes)

- `integration/brief.md` is the integration plan.
  - Its apply order is already done: `60e3710` holds every stream's patch.
  - Still to do: the cross-stream edits **A–K**. The diffs are in `cross-stream/`, named by their letter in the
    brief.
  - Also still to do: the checks on the integrated tree. These are the full suite under Python 3.12 and 3.13, the
    owner checks, the status counts, the Joel cold/warm run and the translation-QA rows.
  - The brief's last section covers a branch that moved (PR #1). After the merge, expect extra "local mode" test
    skips. They go away only when `vendored/public_snapshot.json` is re-pinned, which is an owner decision.
- `integration/extra.md` lists the decisions already taken and the items the final report must list. These include
  the Matthew 22 apparatus items tracked in issue #2 and the Mark tool-behaviour notes.
- `owner-checks/` holds the owner's own regression checks for cli-versions, stats-lexical and tvtms-numbering, plus
  the lexical P1–P5 script.

## 5. The English translations

**Done** (`a1cb295`): `Saints-English-Critical-Text/` holds unchanged copies of the three translations:
- `Greek-Saints-English/`: Saints English, 70 books;
- `Hebrew-English/`: the Hebrew–English column, 39 books;
- `Latin-English/`: the Latin–English column, 70 books.

Each book is `<book-slug>/<Book>.txt` plus `verses.json`. The folder also has `SOURCES.json`, `README.md` and
`NOTICE.md`. The notice says it is the owner's text, no licence is granted, and the folder is local only.

**Remaining: the Verse Inspector English tab.** `english/inspector-design.json` is the cloud session's design
review of `app.py`; its prototype was tested headless. The constraints that decide the design:

- **`app.py` may import only `studio.engine`, `studio.catalog` and `studio.brains.base`.** Two tests enforce this:
  `tests/test_concordance.py::TestConcordanceArchitectureInvariants` and
  `tests/test_trilingual_repo_hygiene.py::RootEntryPoints`. So a new `studio/english_translations.py` should work out
  the pairings and write a small per-book reference index inside `Saints-English-Critical-Text/`. The index holds
  references only, no English text. `app.py` then reads that index and the copied `verses.json` with the standard
  `json` module, one book at a time when needed.
- **Pairing is not one-to-one by verse number.** The Hebrew records carry Masoretic references and the Latin records
  Vulgate references. The design file gives the measured rules and coverage.
- **Labels follow the sources:** "Saints English", "Hebrew–English column", "Latin–English column".
- The cloud session's mapping and licence reviews for the English tab had not finished at handover.

**Watch out:** Antigravity, on the owner's computer, was building a different `Saints-English-Critical-Text` layout:
per-chapter editions in `Saints-{Greek,Hebrew,Latin}-English-Critical-Text/` subfolders, including newly translated
Daniel 13–14. Choose one layout before combining the two.

## 6. Owner decisions still pending

- **Licences:**
  - the Round C rights closures under decision 13;
  - the Vulgate_HebPs public-domain label;
  - the Sefaria entries;
  - the English opt-in licence;
  - moving a lazy import in `studio/exporter.py`, a file this work may not touch.
- **Matthew 22:39:** PR #1 omits δὲ as the owner's editorial decision. Still open:
  - show the unit as contested;
  - write one rule for Matt 21:29 / 22:39 / 25:22 (and 14:10, Acts 16:29);
  - re-pin `vendored/public_snapshot.json`;
  - the display items in issue #2.
- **English check:** whether prepositions count as function words (`integration/extra.md`, item 1).
- **English approach:** which English approach and layout to keep, this branch's or Antigravity's local work.
- **`main`:** whether and when anything goes to `main`.

## 7. Where the full record is

- `docs/review-notes/2026-12-working-review-ledger.md`: the working ledger, with every QA row (T, R, RV, ED, RL, RM,
  RX1–RX19) and the PR #1 notes.
- `docs/review-notes/2026-12-panels/`: the raw review-panel records.
