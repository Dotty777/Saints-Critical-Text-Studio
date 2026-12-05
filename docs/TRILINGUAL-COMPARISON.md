# Trilingual comparison layer (non-voting)

`studio/trilingual/` compares the separately adjudicated Greek, Hebrew and Latin critical texts verse by verse under the
Saints.Bible numbering, shows versional witnesses (Targums, Jerome's Psalter *iuxta Hebraeos*, the Peshitta), New
Testament quotations of the Old Testament and a fidelity check of the Saints English against the Greek. **It is
informational only: nothing in it votes, weights, edits or re-adjudicates any critical text.**

This document was checked statement by statement against the code of branch `claude/great-maxwell-kzbpt9` at commit
`cb66353` (5 Dec 2026). Every number names the inputs it was measured on and who measured it ("build agent" = one of
the Claude agents that built the layer; "Codex" = the separate assistant that validates it on Windows). Where the code
and this document disagree, the code (and its module docstrings, which carry the detailed rules) wins.

Contents: [1 Purpose](#1-purpose-and-boundaries) · [2 Numbering](#2-numbering-model) ·
[3 Statuses](#3-status-vocabulary-and-reason-codes) · [4 0/1/many](#4-the-01many-mapping-model) ·
[5 What is compared](#5-what-is-compared) · [6 Outputs](#6-outputs-and-output-folders) ·
[7 Statistical vs heuristic](#7-statistical-vs-heuristic-outputs-thresholds-and-where-they-were-measured) ·
[8 Rights gate](#8-licence-and-rights-gate) · [9 Brooke–McLean](#9-brookemclean-verified-entries-policy) ·
[10 Quotations](#10-nt-quotations-swetes-table-and-the-two-analysis-bases) ·
[11 Snapshot / local mode](#11-snapshot-pinning-and-local-mode) · [12 Latin voting](#12-which-latin-witnesses-vote-today) ·
[13 Greek OT inputs](#13-greek-ot-inputs-that-would-strengthen-brookemclean-coverage) ·
[14 Validation](#14-validation-without-the-existing-database-or-worktree) · [15 Real inputs](#15-real-inputs) ·
[16 Known limits and owner decisions](#16-known-limits-and-owner-decisions) · [17 CI](#17-continuous-integration)

---

## 1. Purpose and boundaries

The three critical texts are adjudicated **separately**, each by its own voting panel ([section 12](#12-which-latin-witnesses-vote-today)
and the README). The trilingual layer reads their committed chapter exports and the Saints Concordance Pack and
reports, per Saints.Bible verse:

- the source-native verse(s) each language prints there (0, 1 or many), with text, status and reason;
- per language pair (`heb-grc`, `lat-grc`, `lat-heb`): lexical coverage through a statistical lemma bridge, unmatched
  content lemmas (pluses / minuses) with glosses, numbers, proper names and a length ratio;
- where Greek and Hebrew diverge, which side the Latin follows (`latin_follows`);
- for Greek Old Testament apparatus units, the lexical relation of the readings and the Hebrew / Latin lexical support
  of each reading, always with the caveat "Agreement with the MT can reflect later (e.g. Hexaplaric) correction toward
  the Hebrew; this is never a vote." (`compare.APPARATUS_CAVEAT`);
- hand-keyed, visually verified Brooke–McLean apparatus entries ([section 9](#9-brookemclean-verified-entries-policy));
- versional witnesses, displayed and never voting;
- NT → OT quotation candidates (`quotations.py`) and the Saints English fidelity check (`english.py`).

Hard boundaries (enforced in code and tests; see also the AGENTS.md section "Trilingual comparison layer"):

1. **Never votes.** No module imports or calls `studio.engine`, `studio.collator`, the gatekeeper or the exporter's
   writers. The only exporter names used are the constant `KNOWN_TIER5_SIGLA` and the pure scrub helpers
   (`tests/test_trilingual_repo_hygiene.py` checks the imports by AST).
2. **Read-only inputs.** It never opens `studio.db`, never writes into `data/`, a `Saints-*-Critical-Text/` folder or
   `Saints-Concordance-Pack/`. Every writer goes through `report.ReportWriter` bound to an explicit `--out` folder
   (`report.check_output_dir` refuses the protected folders, the repository folder itself and its parents, the exports
   root and input folders).
3. **Open by default.** `open_only=True` is the default everywhere; local-only material leaves no text, siglum or count
   in open output ([section 8](#8-licence-and-rights-gate)).
4. **Offline first.** Network only in `versions fetch` with `--allow-network`, never while the Studio's offline lock is
   on (`settings.json` `offline_locked`), and only into `--cache-dir`.
5. **Stdlib only**, Python 3.11+.

**Entry point:** `python -m studio.trilingual <command>` (the package's `__main__`). The Studio's root `cli.py` has **no**
trilingual command: it is the main-branch file, which talks only to the engine (AGENTS.md opening line). Whether to add
a root hook is an owner decision ([section 16](#16-known-limits-and-owner-decisions)). Commands: `compare`,
`quotations`, `english`, `versions list|import|fetch`, `bridge build`, `manifest`, `all`; run
`python -m studio.trilingual <command> --help` for the options. Exit codes: 0 done; 2 usage error or refused (an output
folder or write the rules do not allow, network without `--allow-network`, offline lock, a book outside the 70-book
canon such as `--book tobit`); 3 a required input is missing. Every input option falls back to an environment
variable (`--exports-root` / `CTS_TRILINGUAL_EXPORTS_ROOT`, `--pack-dir` / `CTS_TRILINGUAL_PACK_DIR`, `--hebps-zip` /
`CTS_TRILINGUAL_HEBPS_ZIP`, `--peshitta-zip` / `CTS_TRILINGUAL_PESHITTA_ZIP`, `--targum-dir` /
`CTS_TRILINGUAL_TARGUM_DIR`, `--tvtms` / `CTS_TRILINGUAL_TVTMS`, `--english-dir` / `CTS_TRILINGUAL_ENGLISH_DIR`,
`--accept-crosswire-pd-label` / `CTS_TRILINGUAL_HEBPS_ACCEPT_PD`); the run's `manifest.json` records which one was used.

Package map: `refs` (book table, anchors, status vocabulary) · `exports` (read-only chapter-export loader + open gate) ·
`pack` (Concordance pack decoder) · `mapping` (explicit per-Saints-verse map) · `snapshot` (public-snapshot fingerprint)
· `lemmatize` and `bridge` (statistical) · `compare` · `keyed_apparatus` · `quotations` · `english` · `versions/`
(`sword`, `sword_versification`, `tvtms`, `sefaria`, `textfabric`, `tsv`, `registry`) · `report`, `manifest`, `cli`.

## 2. Numbering model

**Saints.Bible numbering is the hub.** Every comparison row is keyed by a Saints.Bible verse (the live site's
numbering). Each language keeps its **source-native** numbering, the numbering of its committed exports:

| Stream | Source-native numbering |
| :--- | :--- |
| Studio Greek, OT | Swete's edition of Codex Vaticanus (the B text of Judges, KJV-style Deuteronomy 29, Sirach 30–36 in manuscript order, Swete's own divisions in Lev 8, Num 21/27, Ps 12, Exod 39, Wisd 17 …; `studio/lexica/versification.py` docstring) |
| Studio Greek, Daniel | **Theodotion** (Swete 57). Saints.Bible Daniel is the Old Greek in Rahlfs numbering, paired with Theodotion by Rahlfs numbers |
| Studio Greek, NT | standard NT numbering (versification anchor SBLGNT) |
| Hebrew | Masoretic (MT); Psalms 10–147 one higher than the Greek / Latin |
| Latin | native Sixto-Clementine Vulgate (Esther 1–16, Daniel 1–14, Joel 1–3, Malachi 1–4, Psalms 1–150) |

All conversions go through the public functions of `studio.lexica.versification` (`from_saints`, `to_saints`,
`inventory`, `saints_has`, `to_extra_site_anchor`, `is_duplicate_or_placeholder`); `mapping.py` re-derives nothing and
never pairs verses by raw number. The Concordance pack files lemmas under Saints anchors
`book*10000000 + chapter*10000 + verse*10`. (`catalog.VERSIFICATION_NOTES['greek']` still describes the Greek as
"Septuagint numbering as in Brenton/eBible"; the versification module says the Studio Greek follows Swete, and the
layer follows the versification module. See [section 16](#16-known-limits-and-owner-decisions).)

Examples (`mapping.saints_row(..., opinions={})`, re-run on 5 Dec 2026 at `cb66353`):

| Saints verse | Greek | Hebrew (MT) | Latin (Clementine) |
| :--- | :--- | :--- | :--- |
| Ps 9:1 (title verse in all three) | 9:1 | 9:1 | 9:1 |
| Ps 9:22 | 9:22 | 10:1 | 9:22 |
| Ps 10:1 | 10:1 | 11:1 | 10:1 + 10:2 (`many`, whole verses → `aligned` / `several_whole_source_verses`) |
| Dan 3:24 | 3:24 | — (`missing_material` / `no_counterpart`: MT lacks the Greek 3:24–90) | 3:24 |
| Dan 4:33 | 4:33 (one whole Theodotion verse) | 4:30 | 4:30 |
| Dan 4:37 | 4:1–3 + 4:37 | 3:31–33 + 4:34 | 3:98–100 + 4:34 |
| Num 27:3 / 27:4 | 27:3 shared by both (`uncertain_alignment` / `shared_source_verse`) | 27:3 / 27:4 | 27:3 shared by both (primary target 27:3) |
| Sir 1:1 | 1:1 = the translator's Prologue followed by 1:1 (`uncertain_alignment` / `source_verse_holds_prologue`; with the export text split exactly: the 1:1 part only, `aligned` / `prologue_split_exact`) | — (`missing_data`: no Hebrew Sirach) | 1:1, the same (native Clementine Prologue + 1:1) |
| Heb 10:5 | 10:5 | — (`missing_data` / `language_lacks_book`: no Hebrew NT) | 10:5 |
| Jer 40:13 | 40:13 | 33:13, then MT 33:14–26 as source-only rows | 33:13, then Latin 33:14–26 as source-only rows |

MT Jer 33:14 has `to_saints == []` but `to_extra_site_anchor == (33, 14)`: it is kept as a **source-only row**
(`kind: 'source_only'`, `missing_material` / `no_saints_counterpart`) placed after the Saints verse of the nearest
preceding mapped source verse. Saints Dan 6:16 has no counterpart in any of the three streams (by design of the
versification module).

**Sirach 1:1 (`mapping.PARTIAL_SOURCES`, the one reviewed addition to the versification).** Studio Greek and native
Clementine Sir 1:1 hold the translator's Prologue followed by Saints 1:1; the versification gives that source verse no
Saints verse (`from_saints` Saints 1:1 = `[]`, `to_saints` source 1:1 = `[]`). The layer reuses the verified split of
`studio/concordance_site.py` (`split_sirach_prologue`, markers `Πᾶσα σοφία παρὰ Κυρίου` / `Omnis sapientia a Domino Deo
est`; the Concordance site places the Prologue unnumbered and the rest at 1:1): at mapping level Saints 1:1 has the ref
1:1 with `partial` and is `uncertain_alignment` / `source_verse_holds_prologue` (never `missing_material`); `row_texts`
splits the export text and, only when the marker is found exactly once after some Prologue text, shows the 1:1 part
(`aligned` / `prologue_split_exact`, apparatus units of the Prologue left out); otherwise the whole verse stays
`uncertain_alignment` with a note. The Prologue part stays a source-only row (`kind: 'prologue'`, `missing_material` /
`unnumbered_prologue`, placed before Saints 1:1). A test checks that the versification still leaves the source verse
unmapped; if it comes to map it to Saints 1:1 alone, the entry still applies and the Prologue row stays listed (as
`concordance_site.critical_text_rows` keeps its unplaced Prologue row); any other mapping leaves the entry unapplied,
with a note. With an exact split, a kept apparatus unit's `word_index` is re-indexed into the 1:1 part; its
`slot_index` (a collation slot of the whole source verse, not a word offset) becomes -1, and the originals are kept as
`source_word_index` / `source_slot_index`.

### Second mapping opinion (TVTMS) — on by default

STEPBible TVTMS (`versions/tvtms.py`, vendored compact tables) is a second mapping opinion. Where it gives other source
refs than the Studio's versification, the language becomes `uncertain_alignment` / `mapping_sources_disagree`, and both
opinions are kept (`opinions`; the Studio's own refs stay in `refs`). It is **on by default**: `compare.CompareContext`
uses `compare.default_opinions()` (`{'tvtms': ...}`) when `opinions=None`; pass `opinions={}` to compare with the
Studio's versification only. CLI: on by default; `--no-tvtms-opinion` passes `opinions={}`; `--tvtms-opinion` is a
no-op alias kept for old scripts (giving both flags is a usage error, exit 2); `--tvtms FILE` reads an original TVTMS
`.txt` instead of the vendored tables. The run records `parameters.mapping_opinions` = `{names, source, tables,
unavailable}`. When the TVTMS tables cannot be read the opinion is left out and a `mapping_opinion_unavailable`
warning says why (never a silent fallback).

**Scope gate (span level).** TVTMS converts each Studio Greek verse **whole** (`tvtms.mapping_opinion`; the callable
declares `opinion_scope = 'whole_studio_greek_source_verses'`). Where a Studio Greek verse is shared by several Saints
verses (Swete's Lev 8:18 = Saints 8:18–19, Num 27:3 = Saints 27:3–4), its answer for one of them is a statement about
the whole span, not about that verse, so it is compared at **span level** (`mapping.span_opinion`): the span is the
closure of Saints verses linked through shared Studio Greek verses; the opinion's refs over the span are compared with
the Studio's refs over the span. `agree` (equal) and `covers_part` (every opinion ref is the Studio's for the span, and
every Studio ref it leaves out is named by the opinion at a Saints verse outside the span that the Studio does not give
that ref, so the placement is compared, and flagged, there; a landing verse that is itself part of a span is judged
against the Studio's refs over that span, unless that span's own verse-level checks below flag the ref at it) are no
disagreement; `disagree` makes every verse of the
span `uncertain_alignment` / `mapping_sources_disagree`, the span named in the note: a ref the Studio maps outside the
span; a left-out Studio ref the opinion names only at Saints verses the Studio also gives it (`elsewhere_held`: no
comparison anywhere would show the difference: Latin Sir 51:15 is Saints 51:10 and 51:11 in the Studio, TVTMS's Greek
51:11 = Latin 51:15 is Saints 51:10 only, so Saints 51:11–12 via Greek 51:12 are flagged); a left-out Studio ref the
opinion names at no Saints verse and converts back (`fn.source_greek_refs`, unfiltered) to no Greek ref or to one the
Studio Greek has (`unplaced`; none in the real data); no counterpart on one side (Latin Sir 33:32–33 via Greek 30:40,
for which TVTMS gives no Latin). The provenance is kept apart from the verse-level opinions: `opinions['tvtms']` is
`None` on such a verse and `span_opinions['tvtms']` records the span, the Greek verses linking it, both ref sets, the
verdict and what is placed where. Saints Lev 8:19 and Num 27:4 are therefore no longer contested for MT / Latin 8:19
and MT 27:4; Lev 8:20–21 (via Greek 8:19, for which TVTMS names MT / Latin 8:19) stays flagged. Each span verse also gets
a note naming where the opinion places its own refs instead (`tvtms names this verse's hebrew 27:4 at Saints 27:5 only,
outside the span (compared there)`). Three refinements keep the span union from hiding a disagreement, the first two
through `fn.by_greek_ref` (the conversion of one whole Greek verse): each **shared** Greek verse of the span is also
checked on its own, against the Studio's refs of its own Saints targets, and a ref outside them makes the span
`disagree` (`SpanOpinion.via_conflicts`; this matters only for a span chained by several shared Greek verses: Saints Jer
10:4, 10:5, 10:9 via Greek 10:5 and 10:9 match as a union, but TVTMS converts Greek 10:5 to MT / Latin 10:5, which the
Studio gives only Saints 10:5, a verse Greek 10:5 does not reach, so all three stay flagged); the span's **unshared**
Greek verses (each wholly one Saints verse) are compared at verse level: refs outside that Saints verse's Studio refs
make that verse `mapping_sources_disagree` (`SpanOpinion.unshared`; in the real data Exod 39:15, 39:16, 39:19, Lev 8:21
and Latin Sir 36:10, all in spans that disagree anyway); and a span that cannot be compared completely is `incomplete`
(recorded with a note, no flag) unless something above makes it `disagree`: the opinion has no answer for **some**
verse of the span (none in the real data), or a left-out Studio ref of the span is one TVTMS converts to Greek refs
the Studio Greek stream does not have (`not_in_studio_stream`). TVTMS's conversion of the Studio Greek drops such
Greek refs (the Studio inventory filter of `Tvtms.studio_refs`), so it names that Studio ref at no Saints verse for want
of a Greek ref to convert, not because it places the text nowhere: MT / Latin Jer 23:7–8 are TVTMS Greek 23:7–8, whose
text Swete prints inside his 23:40 (span Saints 23:7, 23:8, 23:40 via Greek 23:40); Latin Sir 6:1 is TVTMS Greek 6:1,
whose text is inside Swete's 6:2 (span Saints 5:15, 6:2 via Greek 6:2; the Studio Greek's chapter 6 starts at 6:2).
Opinions that declare no scope (tables, other callables) are compared per verse as before.

TVTMS streams: `Studio-Greek` (TVTMS 'Greek' column; Malachi in the corrected 'Greek2' column with three chapters;
Theodotion Daniel 4 numbered like the KJV), `Studio-Hebrew`, `Studio-Latin`. Elsewhere a column is chosen by running
TVTMS's own row tests on the Studio verse inventory (a heuristic: only verse existence and chapter ends are decidable;
`Tvtms.stream_report()` lists every choice).

**Errata (`tvtms.ERRATA`, 7 entries).** In the pinned TVTMS file (commit `5de0a47f`) the expanded Greek2 rows Mal
3:22–24 are rotated by one, and the expanded Greek2 rows Dan 4:33!0/a/b/c (TVTMS.txt lines 20455–20458) disagree with
the condensed block (line 2728). Each erratum keeps the upstream anchor as printed (`upstream_anchor`: standard ref,
commit, file, expanded line, condensed lines) **and** the corrected anchor (`corrected_anchor`), the reason, the
evidence, `verified_by` (the build agent that entered it) and the review: `reviewed_by` = "Codex agent, checked against
primary editions (Rahlfs–Hanhart LXX, BHS) on 5 Dec 2026; no human sign-off recorded", with `review_sources`
(die-bibel.de LXX and BHS Malachi 3 for Malachi; the NETS Daniel PDF p. 16 and die-bibel.de LXX Daniel 4 for Daniel).
**No human has signed the errata off.** Corrected anchors: Greek2 Mal 3:22 (Elijah) → KJV 4:5 / MT 3:23; 3:23 (hearts)
→ KJV 4:6 / MT 3:24; 3:24 (Moses) → KJV 4:4 / MT 3:22; Greek2 Dan 4:33!0/a/b/c keep 4:33!0/a/b/c in the standard column
(tests assert all four suffixes through `Tvtms.to_standard`). Errata are applied when the tables are loaded; the
vendored compact file keeps the rows exactly as printed. The errata table (with these columns) is written into
`versions/VERSIONS-SUMMARY.md` and `versions-summary.json`.

**Kept as printed but uncertain (`tvtms.UNCERTAIN_ROWS`).** The bare 'Greek' column for Malachi 4:4–6 (TVTMS.txt
expanded lines 21401–21403, condensed block line 2836) was left **uncorrected and uncertain** by the Codex review: a
`Correspondence` read through it has `uncertain` True with the reason (the Studio Greek stream reads Malachi in the
corrected Greek2 column, so the comparison itself does not use it). The Greek2 anchors Dan 4:33!0/a/b/c are TVTMS
anchors only and do not establish clause equivalence across editions: the comparison stays uncertain at subverse
level, with **one whole Studio Theodotion 4:33 mapping to MT / Latin 4:30** (the row above; TVTMS agrees at verse
level).

### Measured mapping-level status counts

Over all 34,188 Saints verses; inputs `studio/lexica/versification.py` and the vendored TVTMS compact (with the
errata applied); no exports or pack involved. First measured at `1be5242`; re-measured on 5 Dec 2026 on `0ba6960` with
the Sirach 1:1 partial source and the TVTMS scope gate (`mapping.iter_rows`):

| Language | opinion | aligned | missing_material | missing_data | uncertain_alignment |
| :--- | :--- | ---: | ---: | ---: | ---: |
| Greek | none / TVTMS | 34,078 | 20 | 0 | 90 (89 `shared_source_verse`, 1 `source_verse_holds_prologue`) |
| Hebrew | none | 22,864 | 86 | 11,222 | 16 |
| Hebrew | TVTMS | 22,714 | 77 | 11,222 | 175 (168 `mapping_sources_disagree`, 7 `shared_source_verse`) |
| Latin | none | 33,961 | 31 | 0 | 196 (195 `shared_source_verse`, 1 `source_verse_holds_prologue`) |
| Latin | TVTMS | 33,527 | 12 | 0 | 649 (532 `mapping_sources_disagree`, 116 `shared_source_verse`, 1 `source_verse_holds_prologue`) |

Before (`0ba6960`): Greek 34,078 / 21 / 0 / 89; Hebrew TVTMS 22,701 / 76 / 11,222 / 189 (183 disagree); Latin none
33,961 / 32 / 0 / 195; Latin TVTMS 33,508 / 12 / 0 / 668 (554 disagree). The difference is Sir 1:1 (Greek, Latin) and
the span gate: 37 verse-level `mapping_sources_disagree` removed (Hebrew 15, Latin 22) and none added. 21 are spans
where the span opinion equals the Studio's refs over the span (Gen 47:5, 1 Kgs 6:19, 22:4, 2 Kgs 25:10, 1 Chr 28:15,
Amos 8:2 H / L; Prov 15:6 H; Wis 4:19, Sir 23:17, 39:16, 40:4, 41:24, 41:25, 43:18, 47:24 L); 11 are spans that TVTMS
covers in part, naming the rest at a Saints verse outside the span that the Studio does not give it, where it stays
flagged (Exod 39:13, Lev 8:19, Num 21:20, Prov 31:25 H / L; Num 27:4, Ps 12:2 H; Sir 41:19 L); 5 are `incomplete` spans
whose left-out refs TVTMS converts to Greek refs the Studio Greek lacks (Jer 23:7, 23:8 H / L: MT / Latin 23:7–8 =
TVTMS Greek 23:7–8, inside Swete's 23:40; Sir 5:15 L: Latin 6:1 = TVTMS Greek 6:1, inside Swete's 6:2); Jer 23:40 H / L
and Sir 6:2 L, in the same spans, were not flagged at `0ba6960` and are not now. Still flagged, now at span level: Jer 10:4, 10:5, 10:9 H / L (shared
Greek 10:5, above) and Sir 51:11–12 L (`elsewhere_held`, above).
`tvtms.crosscheck_versification` (Saints level) gives the same: Hebrew 22,943 compared, 22,775 agree, 168 disagree, 23 no
opinion (38 compared at span level, 12 `covers_part`, 3 `incomplete`); Latin 34,162 compared, 33,630 agree, 532
disagree, 26 no opinion (84 at span level, 10 `covers_part`, 5 `incomplete`); vendored compact and original TVTMS.txt
alike.
With the committed exports Sir 1:1 Greek / Latin are `aligned` / `prologue_split_exact` (Greek 11 words of 246, Latin 15
of 247; 4 Latin apparatus units, all in the Prologue, left out).

Source-only verses (`mapping.unmapped_source_verses`, same inputs, no export reader): Greek 34 (1 of them the Sirach
Prologue, kind `prologue`), Hebrew 261, Latin 434 (1 `prologue`).
TVTMS gives no opinion for the Greek (the hub's own stream), so the Greek row is identical in both runs. Export-level
statuses can differ from these (an absent export file is `missing_data`, an absent verse `missing_material`).

## 3. Status vocabulary and reason codes

Every language view, pair, version column and quotation mapping carries `status` (one of four) and a
machine-readable `reason` (`refs.py`, `mapping.py`, `compare.py`, `versions/registry.py`).

| Status | Meaning | Examples (`reason`) |
| :--- | :--- | :--- |
| `aligned` | a mapping exists and nothing below applies | Ps 9:22 Hebrew 10:1 (`one_to_one`); Ps 10:1 Latin 10:1+10:2 (`several_whole_source_verses`); `shared_source_verse_reviewed` (only Latin Sirach 42:1, whose division the versification docstring documents clause by clause); `prologue_split_exact` (export level: Greek / Latin Sir 1:1, the Prologue split off exactly, the text is the 1:1 part only) |
| `missing_material` | the source covers the book/chapter but has no counterpart text here | MT for Dan 3:24–90 (`no_counterpart`); MT Jer 33:14–26 as source-only rows (`no_saints_counterpart`); the Sirach Prologue part of Greek / Latin 1:1 as a source-only row (`unnumbered_prologue`, kind `prologue`); a verse absent from a present export file (`verse_absent_in_export`); a versional module that covers the book but has an empty slot (`native_slot_empty`) |
| `missing_data` | we hold no data for this language / witness here | Hebrew of Tobit, Wisdom, Sirach, 1–2 Maccabees and the NT (`language_lacks_book`); a book the export lacks that is outside the 70-book canon (`book_not_in_studio`); an absent export chapter file (`export_chapter_absent`); Peshitta OT (0-byte data files); a version not loaded (`version_not_loaded`), a loaded version that does not cover the book (`version_does_not_cover_book`), or a versional family whose only records are local-only, in open output (`excluded_from_open_output`) |
| `uncertain_alignment` | a mapping exists but is doubtful | a source verse shared by several Saints verses (`shared_source_verse`, e.g. Latin Num 27:3 on Saints 27:3 and 27:4); two mapping sources disagree (`mapping_sources_disagree`; for TVTMS on a shared Studio Greek verse, at span level: section 2); a source verse that holds the Sirach Prologue followed by this verse (`source_verse_holds_prologue`: Greek / Latin Sir 1:1 at mapping level, and at export level when the split is not exact); a verse or book the export holds but the pinned versification does not know (`not_in_pinned_versification`, [section 11](#11-snapshot-pinning-and-local-mode)); a pair signal `low_lexical_coverage`; a Swete reference the Studio Greek lacks (`printed_ref_not_in_studio_greek`) |

`excluded_from_open_output` reveals only that a local-only edition of that family was supplied for the book: no text,
siglum, count or edition name ([section 16](#16-known-limits-and-owner-decisions), owner decision 7).

**Local-only reason codes** (`record.licence_decision['local_only_reasons']`, `registry.RIGHTS_REASONS`; present only
on local-only records):

| Code | Meaning |
| :--- | :--- |
| `unverified_edition` | no licence evidence: no own label, no applying manifest row, no exact known edition identity |
| `merged_version` | a composite of several versions (Sefaria versionTitle 'merged' or a `versions` list) |
| `manifest_digest_mismatch` | a manifest row's pinned sha256 contradicts the file it names (expected and actual digests in the provenance) |
| `manifest_left_out` | the owner's manifest lists the file as left out |
| `not_on_kept_list` | a manifest with a kept list does not keep the file |
| `restricted_text` | a known module whose text the project treats as restricted (Vulgate_HebPs = Stuttgart text, Tier 5) |
| `local_only_source_kind` | a source kind that is never published (Text-Fabric) |
| `licence_label` | the most restrictive label is NonCommercial, NoDerivatives, unknown or closed |
| `path_or_tier` | a quarantine path marker (`05_Tier5`, `Quarantined`, `.local-nc-only`) or tier ≥ 5 |
| `caller_requested_local_only` | a caller asked for local-only |

## 4. The 0/1/many mapping model

For each Saints verse and language, `mapping.SaintsRow` gives:

- `refs`: the source-native `(chapter, verse)` list, in source order — **never a silent 1:1 assumption**;
- `cardinality`: `'0'`, `'1'` or `'many'`;
- `shared`: for every ref that maps onto several Saints verses, its full target list and whether this verse is the
  `primary` (first) target. The first target holds most of the verse's text, but the split point is not known, so the
  row is `uncertain_alignment`;
- `partial`: a reviewed partial source verse (`mapping.PARTIAL_SOURCES`: only Greek / Latin Sir 1:1, the Prologue
  followed by 1:1) -> the entry; `row_texts` attaches only this verse's part when the split is exact (`LangTexts.parts`;
  kept apparatus units re-indexed, `slot_index` -1, whole-verse positions in `source_word_index` / `source_slot_index`);
- `status` / `reason` ([section 3](#3-status-vocabulary-and-reason-codes)) and, with a second opinion, `opinions`
  (verse level) and `span_opinions` (an opinion about whole shared Studio Greek verses compared at span level, section
  2; its `opinions` entry is then `None`; verdict `agree` / `covers_part` / `disagree` / `incomplete`, with `unshared`
  for the verse-level conflicts on the span's unshared Greek verses, `via_conflicts` for its shared Greek verses
  converted to refs none of their own Saints targets has, and, for the Studio refs of the span the opinion leaves out:
  `elsewhere` (named at a Saints verse outside the span that the Studio does not give it: compared there),
  `elsewhere_held` (named only at Saints verses the Studio also gives it: a disagreement; each entry's `how` says
  whether the Studio gives the ref to that verse itself or only to the span it belongs to), `not_in_studio_stream`
  (converted to Greek refs the Studio Greek lacks, listed: not compared, `incomplete`) and `unplaced` (named nowhere
  and converted to no such Greek ref: a disagreement)).

Consequences used downstream:

- The pack files a shared source verse's lemmas under its **first** Saints target only. `compare` therefore records
  `pack_filing` (`complete` / `secondary_target` / `none` / ...), `lemma_scope` (`verse`, `superset`, `partial`,
  `empty`, `unavailable`) and `text_scope` (`verse` / `shared_span`). Every lexical finding needs `lemma_scope: verse`
  on the languages it reads; otherwise it is `undetermined` with the reason — never a 0 coverage, a minus or a
  `neither` computed against an empty, partial or enlarged set. `latin_follows` is `undetermined` with the failing
  `streams` when a Greek / Hebrew / Latin lemma stream is missing or only a secondary shared target.
- Source verses with no Saints counterpart are source-only rows (`mapping.unmapped_source_verses`), placed after
  `after_saints` (and before `before_saints`, the first Saints target of the next mapped source verse).
- Quotation candidates per NT passage are 0, 1 or many; **none is chosen** (Heb 1:6 lists Deut 32:43 LXX and
  Ps 96:7 LXX / MT 97:7 side by side).
- English units map onto 0 / 1 / many Saints verses (`english.map_label`); a range is `shared` by the verses it covers.

## 5. What is compared

Per verse (`compare.compare_verse` → `VerseComparison`; `compare_chapter`, `compare_book`): `langs`, `pairs`,
`latin_follows`, `apparatus` (Greek OT units by default; `--include-nt-apparatus` adds the NT), `keyed_apparatus` with
`keyed_apparatus_status`, `versions` (`version_columns`), `signals`, `warnings`, `mapping_opinions`. A keyed file that
cannot be loaded is never skipped silently: the context and every verse carry `keyed_apparatus_unavailable` with the
reason.

Saints Sir 1:1 (Greek, Latin): the ref carries `partial` (`split` `exact` / `not_exact`); with an exact split `text` is
the 1:1 part only (`text_scope: verse`), otherwise the whole source verse (`text_scope: shared_span`). The pack files no
word of that source verse (the versification gives it no Saints verse), so `pack_filing` is `none` and `lemma_scope`
`empty` with that reason: lexical findings are `undetermined`. The Prologue is the source-only row (kind `prologue`)
before 1:1, with the Prologue text only when the split is exact (its `notes` say which). An apparatus unit kept from the
split also carries `source_word_index` / `source_slot_index` (none today: the 4 Latin units are all in the Prologue).
The English check (`english.check_book`) does the same: with an exact split the English 1:1 is compared with the 1:1
part only; when the split is not exact (a newer local export) the group of Saints 1:1 gets none of the content checks
(numbers, names, brackets, Diapsalma, lexical, apparatus) but one `content_checks_undetermined` finding
(`uncertain_alignment` / `partial_source_split_not_exact`; `summary['groups_content_undetermined']`), and its
Greek Prologue finding (`studio_greek_source_verse_without_saints_anchor`) takes its status / reason from
`mapping.source_only_text`, as compare's row does (`uncertain_alignment` / `source_verse_holds_prologue` then).

Versional families looked for (`compare.expected_families`): `targum` for Hebrew OT books, `vulgate_hebps` for Psalms,
`peshitta` for NT books. Each record is one edition from one source (two Sefaria editions of Onkelos are two records),
displayed side by side and never pooled or counted.

### Apparatus units: the `lexical_relation` contract

Each Greek apparatus unit carries (`compare.lexical_relation`; the same three-way relation is counted and rendered by
`report.py`, and `english.py`'s translation-impact check uses its own three-way `lexical_diff`):

- `lexical_relation` ∈ {`same`, `different`, `undetermined`}, from the **resolved content-lemma sets** of the readings
  (function words, `lemmatize.GREEK_FUNCTION_FORMS`, are not content; negations are):
  - `different`: at least two readings' resolved sets differ, whatever is unresolved; `difference_confirmed` is True
    when some lemma of one reading is missing from a reading that has no unresolved content token, else False (the
    Markdown then says "different lemmas (not confirmed: an unresolved word may account for it)");
  - `same`: every set is identical and no reading has an unresolved content token — **accepted extension**: unresolved
    content tokens that have the same bare spelling (`greek_bare`) in **every** reading still allow `same`, because
    they cannot hide a difference between the readings (measured effect below);
  - `undetermined`: the sets are equal but some reading has an unresolved content token not spelt alike in every
    reading (`undetermined_tokens` per reading).
  Before the sets are compared, an unresolved token takes the lemma that the same bare spelling resolves to in another
  reading of the unit, when that spelling resolves to one lemma only (`spelling_resolved`).
- `lexical_relation_reason`, `difference_confirmed` (None unless `different`), `undetermined_tokens`,
  `function_words_differ` (reported separately, never a lexical difference), `lexical_basis` (the rule text);
- `same_lemmas` (kept for compatibility) == (`lexical_relation` == 'same');
- per reading: **`lemmas` = lemma names** and **`lemma_ids` = the ids** (the field contract's "resolved ids" are in
  `lemma_ids`), `unresolved_tokens` (all still unresolved, function words included), `unresolved_content_tokens`,
  `spelling_resolved`, and `distinct_lemmas` (the lemmas no other reading has: a display only, never the test of
  sameness).

Measured by the compare build agent on 5 Dec 2026 (default `CompareContext`: open, TVTMS opinion; committed exports and
pack = public snapshot 8cba0d5; cached bridge and lemmatizer; NT with `include_nt_apparatus=True`):

| Apparatus units | OT | NT |
| :--- | ---: | ---: |
| units | 23,040 | 39,221 |
| `same` | 8,455 | 9,938 |
| `different` (of which confirmed) | 12,495 (7,891) | 23,457 (10,592) |
| `undetermined` | 2,090 | 5,826 |
| `same` only through the common-spelling extension (strict wording: `undetermined`) | 93 | 20 |

Codex's false positive (Genesis 5:9, Greek slot 3: three different resolved lemma sets once labelled `same_lemmas`) is
now `different`, confirmed (real-data test, public snapshot only).

### Books outside the 70-book canon (Tobit)

`refs.book('tobit')` raises: Tobit is not one of the 70 books and has no Saints.Bible verses. A newer local export that
holds it (the owner's local Studio did on 5 Dec 2026) is read (`ExportsReader.extra_books`), never mixed into a canon
book. In the library, `compare.compare_book('tobit')` returns `in_studio: False`, status `uncertain_alignment` /
`not_in_pinned_versification` and source-only rows only (language order, then source order); `report.write_compare_book`
renders them under `00_Outside_Saints_Canon/<Title>/` ("(source-only rows)", no Saints-verse table). A chapter the
export lacks is `missing_data` / `export_chapter_absent`; a book the export lacks is `missing_data` /
`book_not_in_studio` with no rows. The CLI still refuses `--book tobit` (exit 2): exposing it there is an open item
([section 16](#16-known-limits-and-owner-decisions)).

## 6. Outputs and output folders

Layout (`report.py` docstring):

```text
<out>/.trilingual-output.json                     run marker (mode, files, sha256, scopes)
<out>/TRILINGUAL-SUMMARY.md                       measured counts of every section present
<out>/manifest.json                               reproducibility manifest of the last run (inputs + sha256, parameters, caches, timings)
<out>/summary/<section>.json                      per-section counts the summary is built from
<out>/<division>/<NN_Book>/<NN_Book>_<CC>_Trilingual.md       one per Saints chapter (compare)
<out>/<division>/<NN_Book>/<NN_Book>_Trilingual.json.gz       one per book (compare --book / --all)
<out>/<division>/<NN_Book>/<NN_Book>_<CC>_Trilingual.json.gz  one per chapter (compare --chapter)
<out>/00_Outside_Saints_Canon/<Title>/...         source-only rows of a non-canon book (library only, see section 5)
<out>/quotations/NT-OT-Quotations.json.gz / .md
<out>/english/<division>/<NN_Book>/<NN_Book>_English_Check.md / .json.gz
<out>/versions/VERSIONS-SUMMARY.md / versions-summary.json;  versions/records/ (versions import)
<out>/bridge/BRIDGE-SUMMARY.md / bridge-summary.json / trilingual-bridge.json.gz
<out>/witnesses/WITNESS-MANIFEST.md / witness-manifest.json
```

`<CC>` is the chapter number with at least two digits (Psalms 100–151 have three), as in the chapter exports.

**Run marker and refusal rules** (`ReportWriter.begin`, the same rules as `versions.registry.write_records`). Every run
leaves `.trilingual-output.json` (schema `saints-trilingual-output/v1`: mode `open` | `local_only`,
`last_run_complete`, and every product file with its scope, kind and sha256). Before anything is written, a run
refuses (exit 2, nothing written):

- a folder whose marker is of the other mode (an open run into a folder marked `local_only`, and the reverse);
- a folder holding trilingual product files but no marker (legacy output; the message says when it is local-only);
- an unreadable marker, a product file the marker does not list, or a listed file whose sha256 changed.

`--include-local-only` is accepted only with an `--out` folder **outside the repository**; that folder gets
`LOCAL-ONLY-OUTPUT.txt` and a banner in every Markdown file. **Never commit local-only output.**

**Stale-file rule.** A run *claims* the scopes it recomputes (`compare:<book>`, `compare:<book>:<chapter>`,
`quotations`, `english[:<book>]`, `versions`, `versions-records`, `bridge`, `bridge-links`, `witnesses`). Files of a
claimed scope that the run did not rewrite are stale: they are removed when their sha256 still equals the marker's;
otherwise the run **fails** (`OutputRefused`) and asks for a fresh `--out` — it never reports success with stale files
present. Files of unclaimed scopes are kept, so runs accumulate (`--book ruth`, then `--book psalms`, into one folder).
A failed run rewrites the marker with `last_run_complete: false`.

**Chapter JSON.** `compare --chapter` writes `<NN_Book>_<CC>_Trilingual.json.gz` per chapter and never rewrites the book
JSON with a subset; a whole-book run supersedes (removes) those chapter files; a chapter run into a folder that holds
the whole-book comparison of that book is refused. The summary shows a chapter-only book as e.g. "psalms (chapters 9,
10 only)".

**Version records.** `versions import` writes through `versions.registry.write_records` into `versions/records/` (one
plain JSON per record, `versions-index.json`, the registry's own marker `.trilingual-versions-export.json`), with the
same isolation: an open export refuses a folder marked local-only or holding local-only product JSON, and any stale
product file that cannot be removed safely (changed since the marker, or markerless legacy) makes the export fail
before anything is written. `load_report` (runtime data with local paths) is never serialised.

**Determinism and provenance.** JSON has a fixed key order, `ensure_ascii=False`, `\n` line ends; gzip with `mtime=0`
and no file name; `seconds` fields go to `manifest.json` only. Two runs on the same inputs give the same files apart
from `manifest.json`; compare `.json.gz` by decompressed content (gzip bytes may differ between zlib builds; every
determinism test compares canonical decompressed JSON and its sha256). Outputs carry portable provenance only: labels
such as `<english-dir>/Joel.txt`, `<hebps-zip>/...`, `<repo>`; no absolute path, drive letter or user name
(scanned by the CLI tests in both modes).

**Caches.** `--cache-dir` (or `CTS_TRILINGUAL_TEST_CACHE` in tests) keeps the bridge and lemmatizer caches. Both carry
`algorithm_version` 2 (`bridge.VERSION`, `lemmatize.VERSION`): the cache fingerprint is now independent of line
endings and of gzip bytes (pack manifest text sha256 with CR LF → LF, each pack file's decompressed payload, each export
file's text digest), so a Windows checkout with `core.autocrlf` reuses a cache built from LF files. A version-1 cache
is rebuilt once. The learning algorithms did not change with version 2.

## 7. Statistical vs heuristic outputs, thresholds and where they were measured

Outputs carry `label: 'statistical'` (learned from co-occurrence over the committed data) or `label: 'heuristic'`
(fixed rules with stated thresholds). Neither is a vote.

| Output | Label | Rule and default parameters | Measured on (by whom) |
| :--- | :--- | :--- | :--- |
| Surface → lemma (`lemmatize.py`) | statistical | trained only on mapping rows with cardinality `'1'` and status `aligned`; `min_support 1`, `min_share 0.75`, prefix guard ≥ 3 chars; high-confidence set `hc_support 5`, `hc_share 0.9`, `hc_lift 2`, `hc_runner_up 0.6`; `ambiguity_margin 0.1`; fallback levels off (`use_fallback_levels 0`: they measured 0.63–0.70 Hebrew / 0.86–0.88 Greek precision). Unresolved stays unresolved | hold-out (Saints verse number % 10 == 0), committed exports + pack (manifest `0501fcf7…`), commit `fcf1044`, 5 Dec 2026 (lemmatizer build agent): resolution / precision proxy Greek 0.520 / 0.995 (54,795 tokens), Hebrew 0.627 / 0.987 (24,416), Latin 0.521 / 0.998 (47,754). The precision proxy counts a lemma as right if it is in the verse's pack set: an upper bound; no OSHB morphology in this checkout |
| Lemma bridge (`bridge.py`) | statistical | units = Saints verses `aligned` in both languages with non-empty lemma sets; candidate if `cooc ≥ 3`, positive association, G² ≥ 10.83 (χ² 1 df, p < 0.001); top 5 per lemma both ways + 1:1 competitive linking; partners = kept links with Dice ≥ 0.5 × best Dice | committed pack `0501fcf7…`, commit `fcf1044`, 5 Dec 2026 (same agent): heb-grc 22,815 units → 20,966 kept links (2,890 linked 1:1); lat-grc 33,883 → 25,871 (3,774); lat-heb 22,779 → 21,113 (2,923). AUC separating true from shifted verse pairs 0.978 / 0.981 / 0.982 |
| `low_lexical_coverage` signal | statistical | pair coverage (min of both directions) below the pair's 5th percentile: **heb-grc 0.3, lat-grc 0.2857, lat-heb 0.3333**, with ≥ 3 bridgeable lemmas on each side | `compare.measure_coverage_thresholds` over every Saints verse aligned in both languages, shared source verses excluded (n 22,383 / 33,253 / 22,381 with `opinions={}`; 22,244 / 32,847 / 22,202 with the TVTMS opinion, 22,244 / 32,847 / 22,212 with its span gate of 5 Dec 2026; same percentiles), committed pack `0501fcf7…` and the bridge built from it, commit `fcf1044`; `DEFAULT_THRESHOLDS['low_lexical_coverage']['measured_on']` |
| `lexical_relation` of apparatus units | statistical (lemmatizer) | [section 5](#apparatus-units-the-lexical_relation-contract) | counts in section 5 |
| Length ratio | heuristic | word tokens a / b against the book median; outlier below 0.6 × or above 1.67 × | fixed |
| Proper names | heuristic | transliteration similarity ≥ 0.6 (`name_similarity`) | fixed |
| Numbers | heuristic | values from number lemmas (`vendored/number_words.json`), composition rules, Latin roman numerals; verdicts `none` / `match` / `sum_match` / `differ_minor` (only a lone 1 or 2 differs) / `differ` / `undetermined` | fixed |
| `latin_follows` | heuristic (built on the statistical bridge) | a Greek lemma none of whose Hebrew partners is present = Greek plus (and the reverse); does the Latin have the bridged equivalent → `greek` / `hebrew` / `both` / `neither`; `undetermined` with stream causes | — |
| Apparatus support | statistical + caveat | Hebrew / Latin partners present for each reading's lemmas | — |
| TVTMS stream column choice | heuristic | TVTMS row tests run on the Studio inventory (only Exist / NotExist / Last are decidable) | `Tvtms.stream_report()` |
| Quotation detection | heuristic | Greek word trigrams, accent-stripped; informative if ≤ 2 of the 100 most frequent forms and ≤ 30 OT occurrences; candidate if ≥ 4 NT tokens covered, ≥ 2 of them not frequent, IDF sum ≥ 12.0. **These thresholds were tuned in-sample on Swete's own pairs** | committed Greek exports, 5 Dec 2026 (quotations build agent): recall of `ot_order` primary pairs 148 / 270 = 0.548 strict (0.582 with the numbering check), `nt_order` primary 144 / 256 = 0.5625 — optimistic, no held-out estimate |
| Quotation MT agreement | statistical | an NT lemma "agrees with the MT" when one of its bridge partners is in the MT verse's pack lemma set | — |
| English checks | heuristic | names ≥ 0.6 (`NAME_THRESHOLD`), rival-omission coverage ≥ 0.6 (`RIVAL_OMISSION_MIN_COVERAGE`), spelling similarity ≥ 0.8 (`SPELLING_SIMILARITY`); rule texts `english.RIVAL_RULE`, `english.LEXICAL_RULE`; numbers from the English module's own table by default (`NUMBERS_DEFAULT`); the lexical base-difference check is **off** by default (`LEXICAL_CHECK_DEFAULT = False`) | 14 pinned English books at `9bd952d7`, committed exports + pack, branch commit `c365dbd`, 5 Dec 2026 (English build agent): see [section 16](#16-known-limits-and-owner-decisions) |

The coverage thresholds belong to one pack build. After a pack rebuild, re-run `measure_coverage_thresholds(ctx)` and
update `DEFAULT_THRESHOLDS` and its `measured_on` string (the bridge and lemmatizer caches rebuild themselves when the
pack changes; the thresholds do not).

## 8. Licence and rights gate

**Rule.** Every witness or version record carries `licence`, `tier` and `distribution` ∈ {`open`, `local_only`}. A path
containing `05_Tier5`, `Quarantined` or `.local-nc-only`, tier ≥ 5, or a NonCommercial, NoDerivatives or unknown
licence makes it `local_only`. With `open_only=True` (the default; anything that may be committed or published):

- the exports are read through `exports.ExportsReader(open_only=True)`: Tier-5 / NonCommercial sigla known to the
  exporter (`studio.exporter.KNOWN_TIER5_SIGLA` and its `is_tier5_witness` test) are scrubbed with the exporter's own
  scrub helpers, and, stricter than the exporter, witnesses with an empty / unknown / NoDerivatives licence and sigla
  that occur without being described in the chapter's witness lists are removed too; free-text fields naming an
  excluded siglum are blanked; a file under a local-only path counts as absent. Known local-only sigla are matched
  after NFC and whitespace normalisation, so a re-spelt copy is not let through;
- **CSP-OT is always `local_only`**: anything from the Codex Sinaiticus Project (a siglum containing `CSP`, e.g.
  `א (01) [CSP-OT]`, or a title naming the Codex Sinaiticus Project; CC BY-NC-SA) is local-only whatever licence its
  metadata claims (seven synthetic variants are tested: NC, no licence, a claimed open licence, re-spelt, another
  siglum form, title only, undescribed);
- version records are filtered by `registry.filter_open`, which re-checks the stored distribution and the licence /
  path on every call;
- a versional family whose records covering the book are all local-only shows as `missing_data` /
  `excluded_from_open_output`: no text, siglum or count;
- the English check is written only when the English source is open ([below](#saints-english--local_only-by-default)).

Owner policy of 5 Dec 2026: every decision that needs the owner's sign-off keeps its conservative `local_only` default
until signed off; nothing is promoted, merged or published by this layer.

### How a version record's rights are decided (`registry.decide_rights`)

- **Only evidence can establish a licence**: the source's own label (a SWORD `.conf` `DistributionLicense`, a Sefaria
  file's `license`), an applying row of the owner's `LICENCE_MANIFEST.json`, or an **exact known edition identity** in
  the vendored table (`versions/vendored/sefaria_known_licences.json`, format 2: 9 entries holding 51 identity triples;
  a file matches only when its title **and** versionTitle **and** versionSource equal a listed triple after NFC,
  whitespace collapse and casefold). Labels from a caller (`licence=`), the table's title patterns and ambiguous
  manifest rows can only **restrict**.
- The **most restrictive** label seen wins (`licence_rank`: closed 5 > NonCommercial / NoDerivatives 4 > unknown 3 >
  ShareAlike 2 > Attribution 1 > Public Domain / CC0 0).
- No evidence → `unknown` → `local_only` (`unverified_edition`). A merged / mixed export is always `local_only`
  (`merged_version`), even with its own Public Domain label. A synthetic "Targum Jonathan on Isaiah" with versionTitle
  "Unverified Modern Transcription", an unrelated versionSource and no licence is therefore `local_only` (it once opened
  as Public Domain through a title match; Codex QA, 5th batch).
- **Ancestor manifests.** Every `LICENCE_MANIFEST.json` from the file's folder up to the evidence stop — the nearest
  folder holding a `.trilingual-root` marker file or `.git`, else the filesystem root — applies, relative to its own
  folder (`sefaria.manifest_chain`). A parent folder, a child folder and a single file therefore get identical rights
  and provenance (tested on all three entry points). The owner should put an empty `.trilingual-root` file at the top of
  the corpus folder so that the search stops there.
- **Digest rule.** A manifest row that pins a sha256 applies only to the file with that digest. When the file its path
  names has another digest, that record is `local_only` (`manifest_digest_mismatch`, expected and actual digests in
  the provenance), in the bulk and the single-file paths alike; a file name shared by several files makes a row
  ambiguous (it can only restrict), and no basename fallback is used.
- **Kept lists.** With a kept list, a file the manifest does not keep is `local_only` (`not_on_kept_list`); a file it
  lists as left out is `local_only` (`manifest_left_out`). This conservative default is new and awaits the owner's
  confirmation ([section 16](#16-known-limits-and-owner-decisions)).
- **Profile independence.** Rights are decided from identity and evidence only, never from a numbering profile:
  `apply_profile=False` (every loader: `sword`, `sefaria`, `tsv`, `textfabric`) changes numbering, never licence, tier
  or distribution.
- Records carry portable provenance only: `source_path` relative to the input or evidence root with `/` separators and
  `source_label` (`<root folder name>/<relative path>`); the absolute path is the runtime attribute `local_path`, never
  serialised.

### Paths, licence text, the Concordance pack and manifests (repairs of 5 Dec 2026)

Codex QA of `0ba6960` verified several ways into open output; the gate now closes them (synthetic markers only,
`tests/test_trilingual_rights.py`).

- **Paths as supplied and as resolved.** A quarantine marker (`05_Tier5`, `Quarantined`, `.local-nc-only`, matched
  case-insensitively after NFKC) on the path as given **or** on its resolved form (`os.path.realpath`: a symlink, or a
  Windows junction on Python 3.8+) makes the material `local_only`. `exports.gate_paths` also checks the absolute form
  that keeps `..` (`<link>/..` is judged as the OS opens it, not as `os.path.abspath` collapses it). A string relative
  to another base (a file's path inside the exports root, a record's portable `source_path` / `source_label`) is
  judged on its own text only (`exports.label_is_local_only`), so the decision never depends on the working
  directory. Hard links into quarantine cannot be seen from a path.
- **Licence text** (`exports.licence_verdict`, `classify_distribution`). Labels are NFKC-normalised and every dash,
  minus, underscore, dot, slash and space variant is folded. Explicit restrictions are checked first and win:
  NonCommercial / NoDerivatives in any spelling (`CC BY-NC-SA`, `CC BY–NC`, `CC BY−ND`, glued `CCBYNC`,
  `NonCommercial`), "non-commercial", "GPL (non-commercial only)", "Not Public Domain", ©, "all rights reserved".
  A negation or condition next to an open token closes the label. Anything else must pass an exact open-licence
  grammar; free text (notes, descriptions) is checked for explicit restrictions only. The new grammar is never more
  open than the earlier gate (checked on two label corpora against `0ba6960`: nothing newly open).
- **The Concordance pack** (`pack.ConcordancePack`). Licence labels are gathered from anywhere in a pack file's
  metadata and in `manifest.json` (case variants of the name included), scoped to their file or language; the
  strictest wins, and an unreadable or ill-shaped manifest makes every stream `local_only`. In open mode a
  `local_only` stream is left out before anything is derived from it (`local_only_pack_excluded`); the CLI refuses an
  open run with such a pack (exit 2) and `--include-local-only` loads and labels it. The bridge and lemmatizer caches
  record the pack's rights (`pack_rights`) and are never reused by a run that holds a stream differently. Library
  entry points do the same: an open `compare.CompareContext` or `english.EnglishCheckContext` handed a pack loaded in
  local mode reads it through `pack.open_pack` and refuses a bridge or lemmatizer whose own `pack_rights` record a
  local-only stream, whatever pack it is handed with (`compare.open_mode_pack`; one recording no `pack_rights` is
  refused when the pack holds a local-only stream); an open English check also refuses a local `compare_context` and
  reads a local reader through the open gate, and an open `report.ReportWriter` refuses to write a bridge summary
  built from a local-only stream (`write_bridge`). The `default()` constructors build the pack in the context's own
  mode. The English owner opt-in (`CTS_TRILINGUAL_ENGLISH_OPEN` / `owner_declares_open`) checks an absolute or
  existing source path as supplied and resolved; any other source string is a display label, judged on its own text.
- **Sefaria licence manifests.** A `LICENCE_MANIFEST.json` / `LICENSE_MANIFEST.json` that is present but malformed,
  unreadable, too deeply nested or of an invalid shape makes every record below it `local_only`
  (`manifest_unreadable_or_invalid`, listed in `LoadReport.invalid_manifests`), on the file and directory entry
  points alike. The chain is read along the supplied **and** the resolved path. Several manifests in one folder all
  apply and the most restrictive wins (`folders_with_several_manifests`, coverage `complete: false`). A row with a
  multi-segment path matches only by exact path, a unique suffix or sha256; a bare-name row only by a unique file
  name or title.
- **The lemmatizer fingerprint** of an open run leaves out export files that are local-only by their path, so moving
  a folder into quarantine invalidates the cache.

### Decisions

**Vulgate_HebPs (CrossWire, Jerome's Psalter *iuxta Hebraeos*) — `local_only` (tier 5) by default.** CrossWire / CCEL
label it Public Domain, but its text matches the modern Stuttgart (Weber–Gryson) Vulgate, which this project treats
as Tier 5 (`Stuttgart-BSV` is a Tier-5 study-only witness, THIRD_PARTY_NOTICES.md §3). The module is recognised by its
`.conf` name or by the pinned ZIP sha256 (`sword.KNOWN_ZIP_SHA256`), whatever profile is used
(`registry.KNOWN_MODULE_RIGHTS`). It becomes open only by the owner's opt-in: `accept_crosswire_pd_label=True`, env
`CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1`, or the CLI flag `--accept-crosswire-pd-label` (an explicit `False` overrides the
env). The opt-in is recorded in `record.licence_decision` ("owner accepted CrossWire PD label", `owner_opt_in`, how); a
quarantine path still forces `local_only`. Numbering: Stuttgart → Clementine (Stuttgart Ps 115:10–19 = Clementine
115:1–10, Ps 147:12–20 = 147:1–9) → `to_saints('latin')`; slot Ps 150:6 is empty in v1.1. It is the only input here
that is Jerome's Psalter from the Hebrew: the Pianum, Tridentine and Gallican Latin psalters are not.

**Peshitta.** The CrossWire `Peshitta` module (BFBS 1905 NT, Public Domain) is `open`; its OT data files are 0 bytes, so
OT books are `missing_data` (`empty_files`), not empty verses. The ETCBC Peshitta (Text-Fabric; text CC BY-NC 4.0, code
MIT) and ETCBC `syrnt` (SEDRA, non-commercial) are `local_only`; `versions/textfabric.py` records are always
`local_only` (`local_only_source_kind`), whatever path or licence is given.

**SWORD stored slots.** With the JSword KJV index, the Peshitta has 7,956 non-empty verse slots across the 27 NT books
and Vulgate_HebPs 1,704 non-empty slots spanning all 150 Psalms (Codex QA lead of 4 Dec 2026; the real-data tests
reproduce both). These are **stored slots**, not claims of native verse coverage or omissions.

**Sefaria Targums.** Each Sefaria version file is one record (never merged). Entries of the known-licence table (5 Dec
2026, **pending owner confirmation**): Torat Emet Onkelos → CC-BY-NC (Sefaria relabelled it from Public Domain in Nov
2026; the current label is kept even when an older file says Public Domain) → `local_only`; Taj Onkelos → CC-BY-SA;
Targum Jonathan on the Prophets and the Writings targums (Mikraot Gedolot) → Public Domain; Pseudo-Jonathan → Public
Domain per Sefaria, flagged **'upstream unclear'** (its source, toratemetfreeware.com, is the one whose Onkelos Sefaria
relabelled CC-BY-NC); the Chronicles targum and Targum Jerusalem → **treated as CC BY-SA** by project decision (Sefaria
says Public Domain); Targum Sheni and Neofiti → `unknown` → `local_only`. Sefaria labels the Aramaic targums
`language: he`; the declared language is kept and our `classification` says `arc`.

**Tier 5.** Tier-5 apparatus witnesses inherited from the exports (e.g. `Rahlfs (1935)`, `א (01) [CSP-OT]`, `BHS (BHSA)`,
`Stuttgart-BSV`) never appear in open output; in a local report they are labelled `local_only`.

#### Saints English — `local_only` by default

The repository `Dotty777/Greek-Translation` states no licence (no LICENSE file at the pinned commit), so the English is
`local_only` (`vendored/english_sources.json`: `distribution_default`) unless the owner declares it open
(`CTS_TRILINGUAL_ENGLISH_OPEN=1` or `owner_declares_open=True`). The opt-in only replaces the missing licence: an
English folder or file under a quarantine folder, as supplied or resolved, stays `local_only` whatever it says, in the
CLI and in the library entry points (`english.load_english`, and `parse_txt` / `parse_verses_json` with a `source`
path; `exports.distribution_for_path`). Open CLI runs skip the English reports with a note naming
`--include-local-only` and the env opt-in; in open-only `to_dict()` output of a local-only English no English word of
the source appears (`english_fragments: withheld`). Saints English is the only official English; the retired
`Modern-English-*` folders are never read or fetched.

**Derived data vendored in the package** (attribution in THIRD_PARTY_NOTICES.md §5): TVTMS compact subset (CC BY 4.0),
JSword versification counts (facts), Swete reference pairs (Public Domain), the Brooke–McLean pilot entry (Public
Domain), the Sefaria licence-label table and the English pin table (facts, no text). `number_words.json` and
`public_snapshot.json` are the project's own data (MIT, as the repository).

## 9. Brooke–McLean verified-entries policy

Brooke & McLean, *The Old Testament in Greek* (the Larger Cambridge Septuagint) has no usable digital transcription:
the scans' OCR has no usable Greek and the Penn CATSS remapping has redistribution restrictions. **Neither OCR nor CATSS
is a source** for apparatus imports. The only source is a visual reading of the printed page image, entered by hand in
`studio/trilingual/vendored/brooke_mclean_verified.json` (schema `saints-trilingual-keyed-apparatus/v1`) and checked by
`keyed_apparatus.validate_entry`, which rejects: a `voting` value other than literal `false`; provenance mentioning OCR,
CATSS / CCAT or machine reading; a `verified_how` that does not describe a visual check; a licence other than
`Public Domain`; a distribution other than `open`; a claim of a human, owner or reviewer check without a recorded
`human_signoff`; a bad date, a non-https URL, unknown fields, padded readings or a non-canon book. `load_entries` refuses
a file with any invalid entry. Readings and sigla are returned exactly as stored, never normalised or re-accented.

**One entry so far** (`bm-gen-007-004-01`): vol. I part I (Genesis, Cambridge 1906, public domain), printed page 16
(scan page 32), Genesis 7:4, running-text lemma ἀνάστημα; the upper (orthographic) apparatus prints `4 αναστεμα A`;
reading `αναστεμα` and siglum `A` kept exactly as printed; classification `orthographic`; apparatus-only, never voting;
source https://commons.wikimedia.org/w/index.php?page=32&title=File%3AThe_Old_Testeament_In_Greek.djvu .
Provenance: **"visually verified by a Codex agent against the source scan; no human sign-off recorded."**
(`human_signoff: null`; the reports print "human sign-off: none recorded"). The build agents did not re-check the page.

Entries are mapped from Studio-Greek numbering to Saints verses with `to_saints('greek', ...)`; an entry whose native
verse maps onto several Saints verses is returned for each, with `saints_targets` and `primary`.

## 10. NT quotations: Swete's table and the two analysis bases

The committed seed of OT → NT pairs is H. B. Swete, *An Introduction to the Old Testament in Greek* (public domain),
Part II ch. II, "Table of O. T. passages quoted in the N. T.", as transcribed by CCEL:
https://ccel.org/ccel/swete/greekot/greekot.v.ii.html (`quotations.SWETE_SOURCE`).

- `quotations.parse_swete_html` parses the **printed** references only (Swete's Greek numbering: `2 Regn.` = 2 Samuel,
  roman numerals, `f.` / `ff.`, ranges, half verses, continuation rows, `(?)`, `(cf. ...)`); CCEL's ASV hyperlink
  targets are ignored because they do not convert Swete's numbering. Parenthesised OT passages are kept as
  **alternates** (Deut 32:43 with (Ps 96:7) → Heb 1:6), never merged into the primary. A row printing several OT and
  several NT passages is listed as every combination, marked `pairing: 'cross_product_of_row'`.
- Vendored result `studio/trilingual/vendored/swete_nt_quotations.json`: 5 tables in OT order with **171 rows** (the
  count Codex gave; 27 / 39 / 44 / 40 / 21 per table; 270 primary pairs), 8 tables in NT order with 197 rows; **368 rows
  and 590 pairs** in all, 0 rows with parse errors (`quotations.EXPECTED_SHAPE`). Only the reference pairs, the printed
  reference strings and the citation are stored (facts from a public-domain book).
- Printed references are read as Studio Greek references and checked verse by verse (`check_numbering`): a nearby verse
  that shares more text is reported as a suggestion, never substituted (e.g. the Studio Greek has no Joel 2:28–32; its
  Joel 3:1–5 holds the text). Slips of the source are reported, not corrected (e.g. row `nt-138` prints 1 Cor "ii. 9"
  with "20").

**Page digests.** Two digests are pinned in `SWETE_SOURCE`: the **raw** sha256 of the archived copy of 4 Dec 2026,
`e4e0369d7bc707b19348549598f87de293c15d021710ef4ee80b163a7b69beef` (485,916 bytes), and a **CSRF-normalised** sha256,
`a075dab963542d2458b3bb630ffcc6a6fe73e508a3e43e0ddb0ddf8eb19c397b`: the sha256 of the page bytes after only the value of
the `<meta name="csrf-token" content="...">` attribute is replaced by the empty string (`quotations.normalise_swete_page`;
no line-ending, white-space or encoding normalisation; rule text `quotations.SWETE_NORMALISATION`). Codex found that
four GETs of the page returned the same length with four raw digests, differing only in that per-request token.

- **Archived copy (strict check):** `parse_swete_html(path, strict=True)` on the archived copy gives no warning,
  `sha256_matches: True`, and output equal to the vendored file (real-data test, `CTS_TRILINGUAL_SWETE_HTML`).
- **Freshly saved page:** the raw digest differs → one `SweteDigestWarning` (recorded, `sha256_matches: False`, never a
  failure); the normalised digest and the shape must still match, and the whole logical payload must equal the vendored
  one except the runtime fields `source.parsed_sha256` / `source.sha256_matches`. A page whose normalised digest or
  shape differs gives `SweteContentWarning` / `SweteShapeWarning` and, with `strict=True`, `SweteSourceError` (tests: a
  row with an extra cell or a removed row is rejected).

**Cited vs detected bases.** Candidates from the n-gram channel and from Swete are listed together, each with its
sources (`ngram`, `swete`). Each candidate has `analysis_bases`: Swete's **cited** span (his printed OT verses against
the NT verses his span covers), the n-gram **detected** span (the OT verses found against the NT verses they were found
for) and, where the numbering check suggests a nearby verse, a `numbering_suggestion` basis. A single n-gram hit inside
a two-verse citation never shrinks the cited span. `analysis` is the primary basis (cited, else detected, else the
suggestion) and names it (`analysis['ot_basis']['basis']`); every other distinct basis is analysed in
`alternative_analyses`; a basis with the same verses as another is analysed once (`same_as`). The Markdown prints
"agreement (statistical; never a vote) on the <basis> basis[, primary] …", one "alternative analysis on the …" line per
other basis, and "<basis> basis … analysed once" for identical ones. Per basis the analysis reports agreement with the
LXX and, through the bridge, with the MT (e.g. Heb 10:5 σῶμα = LXX against MT אֹזֶן 'ear'), plus Latin columns.
Measured by the compare build agent on 5 Dec 2026 (full NT, public-snapshot exports and pack): 589 records; bases
detected 767, cited 342, numbering_suggestion 30; 38 candidates have a cited span of two or more OT verses against a
one-verse detected span (e.g. Acts 7:49–50 / Isa 66:1–2).

## 11. Snapshot pinning and local mode

Several real-data tests assert exact numbers measured on the **public snapshot**: the chapter exports and Concordance
pack of GitHub main `8cba0d5` (1,291 Greek / 929 Hebrew / 1,298 Latin chapter files; pack manifest sha256
`0501fcf759e6e269be250437f2b19069d9c61f6ddfe31ecce2b6d94d42666b66`). The owner's local Studio may hold newer exports (on
5 Dec 2026: Greek Daniel 13–14, Tobit, CSP-OT readings). Those numbers are facts about one snapshot, not invariants.

- `studio/trilingual/vendored/public_snapshot.json` pins the snapshot's fingerprint (method version 1, with provenance
  and how it was measured): per language, every `*.json` below `Saints-<Lang>-Critical-Text/`, each hashed after
  CR LF → LF, rolled up by relative path; the pack's `manifest.json` and six `.json.gz` files, each hashed from its
  **decompressed** bytes. `.md`, `.tsv` and README files are not pinned.
- **Check command:** `python -m studio.trilingual.snapshot --check` prints the comparison (JSON) and exits 0 on a match,
  1 otherwise; `--full` also compares the contents of book groups whose listings agree; `--exports-root` /
  `--pack-dir` check another tree. On a clone of `cb66353` it printed "exports (greek, hebrew, latin) and Concordance
  pack match the public snapshot 8cba0d5" in about 1 s (5 Dec 2026, Linux).
- Tests gate exact counts with `tests/trilingual_fixtures.py::require_public_snapshot`: on other inputs they are
  skipped with "local mode: <what> not asserted -- <differences>" (e.g. "greek 04_Providence/31_Daniel: 14 JSON files
  (public snapshot 12)"), while `local_mode_invariants` still checks every row: statuses in the vocabulary,
  cardinality = number of refs, 0/1/many preserved through the export lookups, well-formed source-only rows, the
  open-only exclusion. Point `CTS_TRILINGUAL_EXPORTS_ROOT` / `CTS_TRILINGUAL_PACK_DIR` at another tree to run in local
  mode.
- **Exports newer than the pinned versification.** `studio.lexica.versification` is a pinned snapshot (inventories of
  18 Nov 2026). A verse that an export holds but the pinned inventory does not know (Greek Daniel 13–14 in a newer local
  export, any verse of Tobit, a verse added inside a known chapter) is never paired by its number: it becomes a
  source-only row with `kind` / `reason` `not_in_pinned_versification`, status `uncertain_alignment`
  (`mapping.export_only_source_verses`; compare passes `reader=` so these rows appear). Latin Daniel 13:1–65 and
  14:1–42 (107 verses) are in the pinned Latin inventory and are ordinary source-only rows (`no_saints_counterpart`)
  after Saints 12:13. On the public exports none of this fires (their verse sets equal the pinned inventories).

## 12. Which Latin witnesses vote today

Checked from the code on 5 Dec 2026 (`cb66353`):

- `studio/db.py` (`SEED_VERSION = 10`) seeds 27 Latin witnesses; `studio/catalog.py` `APPARATUS_ONLY` holds 26 of them.
  **The only voting Latin witness is `lat-clementine-usfx` (`Clem1598-USFX`, Sixto-Clementine 1598, Public Domain)**,
  which is also the Latin versification anchor (`VERSIFICATION_ANCHORS[('latin', ...)]` starts with `usfx_xml`). The v10
  refresh note in `db.py` records "switched Latin to native Sixto-Clementine Vulgate versification anchor … and moved
  lat-amiatinus [Genesis] and lat-saints-staging to catalog.APPARATUS_ONLY";
- the committed Latin exports agree: all 1,298 chapter files list `admitted_witnesses = [Clem1598-USFX]` (recounted
  5 Dec 2026 on the exports of `8cba0d5`); `Clem-Saints`, Hetzenauer, Sixtine and Conte appear only under
  `apparatus_witnesses` with role "apparatus only (recorded, not voting)". So the Latin `.tsv` voting text derives from
  the Public Domain Sixto-Clementine Vulgate alone. (The seed descriptions of Hetzenauer and Conte in `db.py` still say
  "votes once in clementine_edition"; `APPARATUS_ONLY` wins. See [section 16](#16-known-limits-and-owner-decisions).)

For comparison (counted on the same exports by the docs build agent, 5 Dec 2026): Greek admitted witnesses are
`Swete-Amicarelli`, `1st1K-LXX`, `Swete (B/A/א)` and `Sixtine/Brenton` in the OT (953 of the 1,031 OT chapter files list
all four; 78 list a subset), and `SRGNT`, `SBLGNT`, `BHP`, `Nestle1904`, `RP2018 (Byz)`, `TR (KJTR)`, `א (01)`, `B (03)`
in the NT (`B (03)` is absent from 40 NT chapter files); Hebrew admitted witnesses are `MAM (Aleppo)` and `WLC (L)` in
all 929 chapters. The trilingual layer reads only the adjudicated `critical_text` and the apparatus; which witnesses
vote does not change anything it does.

## 13. Greek OT inputs that would strengthen Brooke–McLean coverage

Nothing below is built; these are future inputs, each needing the owner's decision.

- **More verified hand-keyed entries** from the US-public-domain Brooke–McLean volumes: I.1 Genesis (1906) to II.2
  Kings (1930). Volumes II.3 (1932), II.4 (1935) and III.1 (1940) are probably not US public domain (95-year terms; an
  inference by the research agent, not verified) and cannot enter this file, which accepts only `Public Domain` /
  `open` entries. Useful first targets: verses where the comparison shows Greek apparatus units with divided Hebrew
  support, and the quotation fixtures (Ps 39:7 for Heb 10:5; Deut 32:43 for Heb 1:6).
- **What a verifier must record** for each entry (all required by `keyed_apparatus.REQUIRED_FIELDS`): edition, short
  title, volume, part, book (Studio slug), year, printed page, apparatus band (`upper/orthographic`,
  `main/manuscripts` or `lower/hexaplaric`), `native_ref` (book, chapter, verse, numbering `Studio-Greek`; note any
  difference between the printed verse number and the Studio Greek in `notes`), the running-text lemma, the reading
  **exactly as printed** (unaccented as printed, no normalisation), the sigla **exactly as printed** (as a list), the
  classification (`orthographic`, `lexical`, `omission`, `addition`, `transposition`, `other`), `voting: false`, who
  verified it, how (must describe a visual check of the page image; never OCR or CATSS), the date (YYYY-MM-DD), an
  https URL where the page can be seen (scan page as well as printed page), licence `Public Domain`, distribution
  `open`; optionally the printed line, notes and a `human_signoff` `{by, on, how}` when a person signs it off. Without
  `human_signoff`, the provenance may not claim a human, owner or reviewer check.
- **Swete's own apparatus** (readings of A, ℵ, Q, F, Γ, R, T, U …) is in the First1KGreek TEI files the Studio already
  uses for the voting `1st1K-LXX` witness (`<note type="footnote">`, one page per note, CC BY-SA 4.0); no parser for it
  exists (inference from `studio/parsers.py`). It would be the cheapest open source of non-B evidence (future work),
  but its Greek is an unaccented digitisation with OCR noise (research agent), so under the policy above it is not a
  source for public apparatus entries without verification; using it needs an owner decision.
- **Lagarde (1883) and Field's Hexapla (1875)** are public domain with no digital transcription found; the same
  hand-keyed, visually verified route would apply (a new `editions` entry in the keyed file).
- The four voting Greek OT witnesses are all Vaticanus-type (Swete's three copies and Sixtine/Brenton), so another
  Swete main text adds little; Ottley's Codex A Isaiah and the Old Greek of Daniel are already apparatus-only. Data
  observations on the two Swete OCR copies are in [section 16](#16-known-limits-and-owner-decisions).

## 14. Validation without the existing database or worktree

Validate on a **fresh clone of the branch** in a temporary folder, at the exact commit under review (`<SHA>` below),
with the Studio's data and output folders pointed at temporary folders. Do not use the owner's working tree: its local
exports differ from the committed ones (Daniel 13–14, Tobit, CSP-OT), so the exact-count tests would skip there (local
mode, [section 11](#11-snapshot-pinning-and-local-mode)). None of the commands opens or creates a `studio.db`: importing
the trilingual modules imports neither `studio.engine`, `studio.collator` nor `studio.db` (the import line below prints
`[]`); at run time the open-licence gate imports `studio.exporter` for `KNOWN_TIER5_SIGLA` and its scrub helpers, which
loads the `studio.db` module without opening or creating a database.

Environment variables:

| Variable | Use |
| :--- | :--- |
| `CTS_DATA_DIR`, `CTS_OUTPUT_ROOT` | Studio data / output folders: point both at a temporary folder (the test modules also set their own) |
| `CTS_TRILINGUAL_TEST_CACHE` | optional; a folder **outside the clone** where the real-data tests keep the bridge and lemmatizer caches (algorithm version 2); without it each real-data module builds them cold |
| `CTS_TRILINGUAL_EXPORTS_ROOT`, `CTS_TRILINGUAL_PACK_DIR` | leave **unset** so the clone's committed exports and pack (the public snapshot) are read; set them to another tree to run in local mode (exact counts skipped, invariants run) |
| `CTS_TRILINGUAL_HEBPS_ZIP` | CrossWire `Vulgate_HebPs.zip`: `RealHebPsTests` (ZIP sha256, 1,704 stored slots, Psalm 40 numbering, Stuttgart → Clementine frame, `local_only` default and opt-in, rights independent of profile); also the CLI's `--hebps-zip` default |
| `CTS_TRILINGUAL_PESHITTA_ZIP` | CrossWire `Peshitta.zip`: `RealPeshittaTests` (7,956 stored NT slots, OT `missing_data`, open NT, rights independent of profile); also `--peshitta-zip` |
| `CTS_TRILINGUAL_TARGUM_DIR` | a Sefaria Targum folder (e.g. the owner's `04_Tier4_Aramaic_Targums_Open`): `RealTargumDirTests` (nonzero and full intended coverage: every kept manifest row matched to a record; identical rights and provenance from every entry point; no absolute path in serialised output); also `--targum-dir` |
| `CTS_TRILINGUAL_TVTMS` | the original TVTMS `.txt`: `RealTvtmsTests` (file statistics, regenerated compact equals the vendored one as canonical JSON, the seven errata anchors and their cited lines, cross-check against the Studio versification); also `--tvtms` |
| `CTS_TRILINGUAL_ENGLISH_DIR` | Saints English `<Book>.txt` files at the pinned commit: the English real-data tests (parsers and checks on the pinned books, open-output leak scan, Ps 39:7 'ears' lexical case); also `--english-dir` |
| `CTS_TRILINGUAL_ENGLISH_JSON_DIR` | Saints English `<slug>/verses.json` files: `RealJsonTests` (tests only) |
| `CTS_TRILINGUAL_SWETE_HTML` | the archived CCEL Swete page: strict re-parse equals the vendored JSON; a fresh-token copy gives only the digest warning; broken rows are rejected |
| `CTS_TRILINGUAL_HEBPS_ACCEPT_PD`, `CTS_TRILINGUAL_ENGLISH_OPEN` | owner opt-ins; leave unset for the default (conservative) behaviour |

Each real-input variable only enables tests that otherwise skip cleanly. The CLI also reads them as defaults, so unset
them before an example run that should use no real input.

### bash (Linux / macOS / Git Bash)

```bash
WORK="$(mktemp -d)"
git clone -c core.autocrlf=false --branch claude/great-maxwell-kzbpt9 --single-branch \
    https://github.com/Dotty777/Saints-Critical-Text-Studio.git "$WORK/studio"
cd "$WORK/studio"
git checkout --detach <SHA>                    # the commit under review
export CTS_DATA_DIR="$WORK/data" CTS_OUTPUT_ROOT="$WORK/out" CTS_TRILINGUAL_TEST_CACHE="$WORK/cache"
unset CTS_REPO_ROOT CTS_TRILINGUAL_EXPORTS_ROOT CTS_TRILINGUAL_PACK_DIR CTS_TRILINGUAL_HEBPS_ZIP \
      CTS_TRILINGUAL_PESHITTA_ZIP CTS_TRILINGUAL_TARGUM_DIR CTS_TRILINGUAL_TVTMS CTS_TRILINGUAL_ENGLISH_DIR \
      CTS_TRILINGUAL_ENGLISH_JSON_DIR CTS_TRILINGUAL_SWETE_HTML CTS_TRILINGUAL_HEBPS_ACCEPT_PD CTS_TRILINGUAL_ENGLISH_OPEN
PY=python3                                     # Python 3.11+ ("python" where that is the 3.11+ interpreter)

$PY -B -c "import sys, studio.trilingual.cli, studio.trilingual.compare, studio.trilingual.quotations, studio.trilingual.english, studio.trilingual.versions; print('engine/collator/db imported:', [m for m in ('studio.engine', 'studio.collator', 'studio.db') if m in sys.modules])"
$PY -B -m studio.trilingual.snapshot --check > "$WORK/snapshot.json"; echo "snapshot check exit $? (0 = public snapshot)"
$PY -B -m unittest discover -s tests -p "test_trilingual_*.py" -v      # the trilingual layer
$PY -B -m unittest discover -s tests -v                                 # the whole suite

# example runs into fresh output folders outside the clone
$PY -B -m studio.trilingual compare --book ruth --out "$WORK/out-open" --cache-dir "$WORK/cache"
$PY -B -m studio.trilingual compare --book ruth --include-local-only --out "$WORK/out-local" --cache-dir "$WORK/cache"
$PY -B -m studio.trilingual compare --book ruth --out "$WORK/out-local" --cache-dir "$WORK/cache"; echo "exit $? (2 = refused: the folder is marked local_only)"
test ! -e data && echo "no data/ folder (so no data/studio.db) in the clone"

# optional: real inputs (section 15), then re-run the trilingual tests, or a full run with every input
# export CTS_TRILINGUAL_HEBPS_ZIP=/path/to/Vulgate_HebPs.zip CTS_TRILINGUAL_PESHITTA_ZIP=/path/to/Peshitta.zip
# export CTS_TRILINGUAL_TARGUM_DIR=/path/to/04_Tier4_Aramaic_Targums_Open CTS_TRILINGUAL_TVTMS=/path/to/TVTMS.txt
# export CTS_TRILINGUAL_ENGLISH_DIR=/path/to/english CTS_TRILINGUAL_ENGLISH_JSON_DIR=/path/to/english-json
# export CTS_TRILINGUAL_SWETE_HTML=/path/to/greekot.v.ii.html
# $PY -B -m unittest discover -s tests -p "test_trilingual_*.py" -v
# $PY -B -m studio.trilingual all --out "$WORK/all-open" --cache-dir "$WORK/cache"
# $PY -B -m studio.trilingual all --include-local-only --out "$WORK/all-local" --cache-dir "$WORK/cache"
```

### Windows PowerShell

```powershell
$Work = Join-Path $env:TEMP ("cts-trilingual-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Path $Work | Out-Null
git clone -c core.autocrlf=false --branch claude/great-maxwell-kzbpt9 --single-branch `
    https://github.com/Dotty777/Saints-Critical-Text-Studio.git "$Work\studio"
Set-Location "$Work\studio"
git checkout --detach <SHA>                    # the commit under review
$env:CTS_DATA_DIR = "$Work\data"
$env:CTS_OUTPUT_ROOT = "$Work\out"
$env:CTS_TRILINGUAL_TEST_CACHE = "$Work\cache"
Remove-Item Env:CTS_REPO_ROOT, Env:CTS_TRILINGUAL_EXPORTS_ROOT, Env:CTS_TRILINGUAL_PACK_DIR, Env:CTS_TRILINGUAL_HEBPS_ZIP, `
    Env:CTS_TRILINGUAL_PESHITTA_ZIP, Env:CTS_TRILINGUAL_TARGUM_DIR, Env:CTS_TRILINGUAL_TVTMS, Env:CTS_TRILINGUAL_ENGLISH_DIR, `
    Env:CTS_TRILINGUAL_ENGLISH_JSON_DIR, Env:CTS_TRILINGUAL_SWETE_HTML, Env:CTS_TRILINGUAL_HEBPS_ACCEPT_PD, `
    Env:CTS_TRILINGUAL_ENGLISH_OPEN -ErrorAction SilentlyContinue

python -B -c "import sys, studio.trilingual.cli, studio.trilingual.compare, studio.trilingual.quotations, studio.trilingual.english, studio.trilingual.versions; print('engine/collator/db imported:', [m for m in ('studio.engine', 'studio.collator', 'studio.db') if m in sys.modules])"
python -B -m studio.trilingual.snapshot --check > "$Work\snapshot.json"; "snapshot check exit $LASTEXITCODE (0 = public snapshot)"
python -B -m unittest discover -s tests -p "test_trilingual_*.py" -v
python -B -m unittest discover -s tests -v

python -B -m studio.trilingual compare --book ruth --out "$Work\out-open" --cache-dir "$Work\cache"
python -B -m studio.trilingual compare --book ruth --include-local-only --out "$Work\out-local" --cache-dir "$Work\cache"
python -B -m studio.trilingual compare --book ruth --out "$Work\out-local" --cache-dir "$Work\cache"; "exit $LASTEXITCODE (2 = refused: the folder is marked local_only)"
if (-not (Test-Path data)) { "no data\ folder (so no data\studio.db) in the clone" }

# optional: real inputs (section 15), e.g.
# $env:CTS_TRILINGUAL_HEBPS_ZIP = "C:\path\to\Vulgate_HebPs.zip"
# $env:CTS_TRILINGUAL_PESHITTA_ZIP = "C:\path\to\Peshitta.zip"
# $env:CTS_TRILINGUAL_TARGUM_DIR = "C:\path\to\04_Tier4_Aramaic_Targums_Open"
# $env:CTS_TRILINGUAL_TVTMS = "C:\path\to\TVTMS.txt"
# $env:CTS_TRILINGUAL_ENGLISH_DIR = "C:\path\to\english"; $env:CTS_TRILINGUAL_ENGLISH_JSON_DIR = "C:\path\to\english-json"
# $env:CTS_TRILINGUAL_SWETE_HTML = "C:\path\to\greekot.v.ii.html"
# python -B -m unittest discover -s tests -p "test_trilingual_*.py" -v
# python -B -m studio.trilingual all --out "$Work\all-open" --cache-dir "$Work\cache"
# python -B -m studio.trilingual all --include-local-only --out "$Work\all-local" --cache-dir "$Work\cache"
```

`-c core.autocrlf=false` keeps the committed bytes (the snapshot fingerprint and the caches are line-ending independent
now, but the committed bytes are what was measured). Expect the corpus-dependent Studio tests (`test_studio`,
`test_stage1_*`, lexica) to skip without the git-ignored research corpora. The GUI tests (`test_concordance`,
`test_translit`) need `tkinter` and a display: on an interpreter without `tkinter` they fail to import, and that also
breaks the sandbox ordering of `test_studio.TestSandboxing.test_outputs_go_to_sandbox` ([section 16](#16-known-limits-and-owner-decisions)).

**Results of these steps** (docs build agent, 5 Dec 2026, Linux, Python 3.13.18 **without** `tkinter`; a fresh clone of
the branch made from the local repository, code identical to `cb66353`; no real-input variable set; empty cache folder):

| Step | Result |
| :--- | :--- |
| import line | `engine/collator/db imported: []` |
| snapshot check | exit 0, "exports (greek, hebrew, latin) and Concordance pack match the public snapshot 8cba0d5" |
| trilingual tests | `Ran 478 tests` in 244 s, `OK (skipped=36)` (the skips are the optional real inputs) |
| `compare --book ruth` (open) | exit 0 in 42 s; 4 chapters, 85 Saints verses; 8 files + run marker (4 chapter `.md`, `08_Ruth_Trilingual.json.gz`, `TRILINGUAL-SUMMARY.md`, `manifest.json`, `summary/compare-08-ruth.json`) |
| `compare --book ruth --include-local-only` | exit 0 in 37 s; the same 8 files + `LOCAL-ONLY-OUTPUT.txt` + run marker |
| open run into the local-only folder | exit 2: "… holds local-only output (LOCAL-ONLY-OUTPUT.txt); write open output to another folder" |
| whole suite | `Ran 931 tests` in 148 s, `FAILED (failures=1, errors=2, skipped=333)`: `test_concordance` and `test_translit` cannot import `tkinter`, and `test_studio.TestSandboxing.test_outputs_go_to_sandbox` fails for the ordering reason above. With Tk (the CI set-up) the whole suite passes ([section 17](#17-continuous-integration)) |
| `data/` in the clone afterwards | absent (no `studio.db` created) |

## 15. Real inputs

Committed inputs (in the branch): the chapter exports (1,291 Greek, 929 Hebrew, 1,298 Latin chapter files as committed
at `8cba0d5`) and the Concordance pack (`Saints-Concordance-Pack/manifest.json` sha256
`0501fcf759e6e269be250437f2b19069d9c61f6ddfe31ecce2b6d94d42666b66`) — together the public snapshot. Optional inputs, not
in the repository (digests and pins as recorded in the code or vendored metadata named in the last column):

| Input | Variable / CLI option | Source URL | sha256 / pin | Recorded in |
| :--- | :--- | :--- | :--- | :--- |
| CrossWire `Vulgate_HebPs` v1.1 (zText, OT Psalms only; 79,571 bytes) | `CTS_TRILINGUAL_HEBPS_ZIP` / `--hebps-zip` | https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/Vulgate_HebPs.zip (or `python -m studio.trilingual versions fetch --allow-network --cache-dir DIR --module Vulgate_HebPs`) | `29b660834be26864e7b9249e5ee498f72103ffe75e2a735aeff5262f8c021db5` | `versions/sword.py` `KNOWN_ZIP_SHA256` (a mismatch raises `ChecksumMismatch` unless `force=True`) |
| CrossWire `Peshitta` v2.0 (BFBS 1905, NT populated, OT 0 bytes; 324,100 bytes) | `CTS_TRILINGUAL_PESHITTA_ZIP` / `--peshitta-zip` | https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/Peshitta.zip (or `versions fetch ... --module Peshitta`) | `badce0aa0a9b70a9c81891ed48d5a9e86de1e24d12ad4ad378e060e03cabc7b9` | same |
| STEPBible TVTMS, full file (5,791,001 bytes; local input only: the file asks not to be re-posted) | `CTS_TRILINGUAL_TVTMS` / `--tvtms` | https://github.com/STEPBible/STEPBible-Data, commit `5de0a47f35f0fc13dfe1430d104e5db8a4285f9c`, file `Versification/TVTMS - Translators Versification Traditions with Methodology for Standardisation for Eng+Heb+Lat+Grk+Others - STEPBible.org CC BY.txt` | `c42cdfec1ae82d3e0c7e2f6a89d73bbed28ede4cf3fe18d5582626881e8d5c78` | `versions/vendored/tvtms_compact.json.gz` `_source` |
| Swete table page (CCEL; 485,916 bytes) | `CTS_TRILINGUAL_SWETE_HTML` | https://ccel.org/ccel/swete/greekot/greekot.v.ii.html (use the archived copy of 4 Dec 2026 for the raw check; a fresh download differs in its CSRF token) | raw `e4e0369d7bc707b19348549598f87de293c15d021710ef4ee80b163a7b69beef`; CSRF-normalised `a075dab963542d2458b3bb630ffcc6a6fe73e508a3e43e0ddb0ddf8eb19c397b` | `quotations.SWETE_SOURCE` |
| Saints English `<slug>/<Book>.txt` and `<slug>/verses.json` | `CTS_TRILINGUAL_ENGLISH_DIR` / `--english-dir`; `CTS_TRILINGUAL_ENGLISH_JSON_DIR` (tests only) | `https://raw.githubusercontent.com/Dotty777/Greek-Translation/{commit}/{path}` (lowercase slug folder), or `versions fetch --allow-network --cache-dir DIR --english BOOK` (or `all`) | pinned commit `9bd952d74c86baacf14e3753d67842393f0d0e69` (5 Dec 2026); git blob SHA-1 per file (checked on fetch) | `vendored/english_sources.json` |
| Sefaria Targum version files + the owner's `LICENCE_MANIFEST.json` | `CTS_TRILINGUAL_TARGUM_DIR` / `--targum-dir` | the owner's `Saints-Hebrew-Critical-Text/04_Tier4_Aramaic_Targums_Open/` (nested version files) or a Sefaria export (`json/Tanakh/Targum/...`) | no single digest: per-file sha256 in the owner's manifest (the digest rule of section 8); a run's `manifest.json` records a rolled-up tree sha256. The code pins **no** Sefaria commit; the build's research notes (4 Dec 2026) name https://github.com/Sefaria/Sefaria-Export-Archive commit `3f1013631fdfe452e953a93a2c5f921319e394ed` (export of 22 Mar 2026, the last with `json/Tanakh/Targum`) as the immutable archive; the test copies came from Sefaria's current export (Nov 2026) | not in code (research notes only) |

Codex QA, 5th batch, on `fab4a4c` with the owner's real nested Targum folder: 49/49 manifest rows matched, 44 open, 5
Torat Emet Onkelos `local_only`.

## 16. Known limits and owner decisions

### Owner decisions pending

Every one of these keeps its conservative default (owner policy of 5 Dec 2026); nothing here is published or promoted.

1. **Saints English licence.** No licence is stated; the English is `local_only` by default and open runs skip it.
   Opt-in: `CTS_TRILINGUAL_ENGLISH_OPEN=1` / `owner_declares_open=True`.
2. **Vulgate_HebPs Public Domain label.** `local_only` (tier 5) by default because the text is the Stuttgart Vulgate;
   opt-in `--accept-crosswire-pd-label` / `CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1`.
3. **Sefaria known-licence table entries** (section 8): Torat Emet Onkelos CC-BY-NC (local-only); Taj Onkelos
   CC-BY-SA; Targum Jonathan on the Prophets and the Writings targums Public Domain; Pseudo-Jonathan Public Domain with
   the flag 'upstream unclear'; **Chronicles and Targum Jerusalem treated as CC BY-SA** although Sefaria says Public
   Domain; Targum Sheni and Neofiti unknown (local-only).
4. **New conservative default:** with a manifest kept list, any file not on it is `local_only` (`not_on_kept_list`);
   files listed as left out are `local_only` (`manifest_left_out`). The owner should also confirm putting an empty
   `.trilingual-root` at the top of the corpus folder (the ancestor-manifest search stops there).
5. **TVTMS errata** were entered by a build agent and **reviewed by a Codex agent** against Rahlfs–Hanhart and BHS on
   5 Dec 2026; **no human sign-off is recorded**. The bare Greek Malachi 4:4–6 column stays uncertain.
6. **Root CLI hook.** The root `cli.py` has no trilingual command (it is the main-branch file, which talks only to the
   engine); the entry point is `python -m studio.trilingual`. Adding a hook is the owner's decision; it would have to
   keep `cli.py`'s imports within the set that
   `tests/test_concordance.py::test_app_and_cli_only_talk_to_engine` and `tests/test_trilingual_repo_hygiene.py` allow.
7. **`excluded_from_open_output` row.** Open output shows that a local-only edition was supplied for a family and book
   (no text, siglum or count; measured by the CLI build agent: 31 occurrences in the open Genesis 1 output of a run with
   the simulated owner Targum folder). Confirm this is acceptable.
8. **`studio/db.py` seed descriptions (voting side, not changed here).** `lat-vulg-hetzenauer` and `lat-vulg-conte` say
   "votes once in clementine_edition" although both are in `catalog.APPARATUS_ONLY`; `lat-clementine-usfx` says "leads
   the clementine_edition family" (it is the only voting Latin witness). Changing them needs a `SEED_VERSION` bump.
9. **Vendored-file provenance wording.** `vendored/number_words.json` and `vendored/public_snapshot.json` now carry
   `provenance` and licence MIT (the repository's LICENSE); `number_words.json` names a Claude build agent and "no human
   review recorded", and how its values were compiled is not documented. Confirm or replace that wording.
10. **Tobit in the CLI.** Source-only rendering of a non-canon book exists in the library only; whether `--book tobit`
    should reach it is open.
11. **Brooke–McLean Gen 7:4** was visually verified by a Codex agent; no human sign-off.
12. **Sirach 1:1 partial source and the TVTMS span rule** (numbering fix of 5 Dec 2026, build agent; confirmed cases
    from a Codex QA of `0ba6960`; no human sign-off). `mapping.PARTIAL_SOURCES` reuses the Concordance site's verified
    split; the span rule counts a TVTMS answer that covers part of a shared-Greek span as consistent only when every
    Studio ref it leaves out is named at another Saints verse that the Studio does not give that ref (strict equality
    would flag 11 language spans: Exod 39:13–14, Lev 8:18–19, Num 21:19–20, Prov 31:24–25 H / L, Num 27:3–4, Ps
    12:1–2 H, Sir 41:18–19 L; Sir 51:11–12 L stays flagged because the Studio gives Saints 51:10, TVTMS's landing
    verse, Latin 51:15 too), and it does not compare a span whose left-out Studio refs TVTMS converts to Greek refs the
    Studio Greek lacks (`incomplete`, no flag: Jer 23:7–8, 23:40 H / L, Sir 5:15, 6:2 L). The `covers_part` rows no
    longer flagged that nobody has reviewed yet: Exod 39:13 H / L (LXX Exod 36–39 order; TVTMS puts MT 39:33 / Latin
    39:32 at Saints 39:12, which the Studio gives no MT), Num 21:20 H / L, Ps 12:2 H, Prov 31:25 H / L (now
    `shared_source_verse`), Latin Sir 41:19; each carries a note naming where TVTMS places its ref, and that landing
    verse is still flagged. The `incomplete` rows: whether Swete's Jer 23:40 and Sir 6:2 really hold the text TVTMS
    numbers Greek 23:7–8 and 6:1 was read on the export text (Greek 23:40 = MT 23:40 followed by 23:7–8; Greek 6:2 =
    Latin 6:1 followed by 6:2), not reviewed by a human; Jer 23:7–8 H / L and Sir 5:15 L were flagged at `0ba6960`.
    Confirm all three.
13. **Conservative licence-text closures** (rights repairs of 5 Dec 2026, build agent; fail closed, never more open
    than before). Labels that now read `unknown` or restricted although they may be genuinely open: a lower-case
    bracketed qualifier not on the attribution allowlist, a country name, an `r` / `tm` or trademark sign next to an
    open token, and some attribution tails. The verdict is also capped by the earlier exact-spelling gate (never more
    open than it), so genuinely open spellings it did not know stay `unknown`: Creative Commons deed URLs of open
    licences (`https://creativecommons.org/licenses/by/4.0/`, `.../publicdomain/zero/1.0/`), and Unicode dash, space
    or width variants of `CC BY` and `Public Domain` (`CC‑BY 4.0` with a non-breaking hyphen, `CC–BY`, `CC BY` or
    `Public Domain` with a no-break space, fullwidth `ＣＣ BY`). No committed or real input label changes its
    decision; two vendored MIT project-data description strings would read closed but are not classified at runtime.
    Confirm or relax.

### Known limits (each with its input)

- **Rights items still open at the intermediate checkpoint** (adversarial verification of the rights repairs,
  synthetic inputs; queued for the next repair round). A Concordance pack licence given only as a Creative Commons deed
  URL (e.g. `.../licenses/by-nc/4.0/`) is not read, so a stream labelled that way is not left out of open output; a
  Sefaria manifest row whose licence is a URL, and a Sefaria version file's `License` / `LICENSE` key (case
  variants of `license`), are not read either; restrictions stated only as booleans (`"noncommercial": true`), as
  mapping keys or in nested objects are not seen; a `--tvtms` file under a quarantine folder is used in open runs.
- **Other items still open at the intermediate checkpoint** (queued for the next round): the output-safety repairs
  (report / quotation writers, the `--out a/../b` spelling, an output folder inside another checkout or an
  exports-root subfolder, `--out` equal to `--cache-dir` on a first run) are not in this checkpoint; the bridge
  statistics differ between a cold and a warm cache; the CLI does not yet report an invalid Sefaria manifest in the
  open versions import / summary, and says "no stated licence" where an English source is withheld for quarantine;
  two Windows review items (cp1252 console encoding; CRLF line endings in records) are open; the TVTMS concatenation
  and `before_saints` numbering items remain.

- **Quotation recall about 0.55, in-sample.** 148 / 270 = 0.548 of Swete's `ot_order` primary pairs (0.582 with the
  numbering check; `nt_order` 144 / 256 = 0.5625), committed Greek exports, quotations build agent, 5 Dec 2026. The
  thresholds were tuned on those same pairs. Non-LXX renderings with no shared trigram (Matt 2:15 / Hos 11:1,
  John 19:37 / Zech 12:10) are found only through Swete's table; formula detection is heuristic (γέγραπται inside a
  quotation, Heb 10:7, is reported).
- **Lemmatizer resolution 52–63 %.** Hold-out resolution Greek 0.520, Hebrew 0.627, Latin 0.521 with precision proxy
  0.995 / 0.987 / 0.998 (an upper bound: pack-set membership, not morphology); committed exports + pack at `fcf1044`.
  Most unresolved tokens are function words, which the pack does not index.
- **Rival-reading heuristic about 60 %.** A hand check of 25 random new `english_may_follow_rival_reading` flags found
  about 15 plausible and about 10 gloss mismatches (English build agent, 14 pinned English books, `c365dbd`). Labelled
  heuristic.
- **Lexical English check off by default.** With it on, it flagged 1,335 of 11,461 verse groups (1,805 English words;
  834 on Hebrew evidence only), too noisy to enable (same inputs). Real cases among them: Ps 39:7 'ears', Ps 91:6
  'deep', Gen 24:32 'wash'.
- **Numbers.** `compare`'s `number_words.json` lacks δεκάτη, εἰκάς and the compound ordinals 13th–19th, reads δεκαδύο
  as 10 and the distributive ἓν τριάκοντα as 31 (English build agent); the English check therefore keeps its own table
  by default (number_mismatch: own table 86, compare's extractor 143, both 89, same inputs). Idiomatic 'a certain' /
  'both' differences are `differ_minor`.
- **Brooke–McLean:** one verified entry (section 9).
- **Swete's apparatus in First1KGreek** is future work (section 13).
- The pack files a shared source verse's lemmas under its first Saints target only, so lexical findings on secondary
  targets are `undetermined`. The coverage thresholds are tied to pack `0501fcf7…` (section 7).
- **Sirach 1:1** has no pack lemmas (the pack leaves the Prologue + 1:1 source verse out as an extra-site verse), so
  its lexical findings are `undetermined`; the split record keeps the whole verse's witness readings, rationale and
  confidence (only `critical_text` and the apparatus are cut); `quotations.map_ref('sirach', 1, 1)` still answers
  `no_saints_counterpart` (no Sirach ref is in Swete's NT table).
- **TVTMS span gate:** a span-level `disagree` flags every verse of the span, also a verse whose own ref is not in
  question (Jer 10:4, 10:5, 10:9: the conflict is on the shared Greek 10:5, whose targets are Saints 10:9 and 10:4;
  Sir 51:12 L: the left-out ref is Latin 51:15, a ref of Saints 51:11); the cause is in the span note. A `covers_part`
  verse is not flagged although TVTMS places its ref elsewhere (only the landing verse is; the note says so), and a
  verse whose ref TVTMS converts from another span verse's unshared Greek verse is likewise only noted. An
  `incomplete` span is not compared at all: TVTMS's conversion of the Studio Greek drops Greek refs the Studio Greek
  lacks (`Tvtms.studio_refs` inventory filter), and where the Studio Greek holds that text is not checked (Jer 23:7,
  23:8, 23:40 H / L; Sir 5:15, 6:2 L; `tvtms.crosscheck_versification` counts them as `span_incomplete`, in
  `no_opinion`). Latin Sir 33:32–33 (via Greek 30:40) stays flagged although its left-out refs are of the same kind
  (TVTMS Greek 33:31–33): TVTMS gives the span no Latin at all (one side empty). An opinion that declares the span
  scope without `by_greek_ref` is compared as a whole span only, and one without `source_greek_refs` reports every
  left-out ref it names nowhere as `unplaced`.
- The English check reports base differences, not errors: the English translates Rahlfs–Hanhart (OT), the Old Greek of
  Daniel and NA28 (NT), while the critical text is Swete-based with Theodotion Daniel. NT `apparatus_translation_impact`
  findings are numerous because the apparatus carries single-manuscript transcriptions (flagged
  `singular_apparatus_witness`).
- **Python without `tkinter`.** `tests/test_concordance.py` and `tests/test_translit.py` fail at import, and because
  `test_concordance` then never imports `test_studio`, `test_studio.TestSandboxing.test_outputs_go_to_sandbox` fails
  (another module fixed the sandbox first). Both are still sandboxes; CI installs Tk.

### Data observations (reported, not fixed: voting side or upstream)

- **Stray `£` / `±` characters in the Greek exports:** 116 occurrences in 53 Greek chapter JSON files across 27 book
  folders (`Saints-Greek-Critical-Text/**/*.json` of this checkout = `8cba0d5`; measured by the CLI build agent and
  recounted for this document on 5 Dec 2026). Almost all are in `LXX-Orthodox (Οʹ)` readings (e.g. Joel 1:5
  `ἐξῃ£ρθη`, Joel 4:11 `πρᾳυ±ς`; also Lamentations 1); one is in Numbers 23:30, where both Swete OCR copies
  (`1st1K-LXX` and `Swete (B/A/א)`) read `αὐτ£√`. Upstream encoding damage.
- **The two Swete OCR copies are one digitisation:** `1st1K-LXX` and `Swete (B/A/א)` are byte-identical in 24,521 Greek
  OT verses, differ in 90, `1st1K-LXX` only in 1,286, `Swete (B/A/א)` only in 1 (lead's spot check over all Greek OT
  exports at `8cba0d5`, 5 Dec 2026). The engine already counts them once (`catalog.DIGITISATION_OF_SIGLUM` → "Swete
  OCR"): a known dependence, not a new bug.
- **Deut 32:43:** both OCR copies drop three cola (θεοῦ· / καὶ ἐνισχυσάτωσαν αὐτῷ πάντες ἄγγελοι θεοῦ· / ἐκδικᾶται) and
  carry an OCR artefact "ἔ’ ἐχθροῖς"; the critical text adopted the full Swete-Amicarelli text (lead's spot check).
- **Theodotion Dan 12:5–13** is absent from both OCR copies and not listed in `absent_witnesses`: missing data, handled
  as such. The research report's claim that Dan 3:71–72 and 10:8 are absent was **not** supported (present in all Greek
  witnesses; same check).
- **`catalog.VERSIFICATION_NOTES['greek']`** says "Septuagint numbering as in Brenton/eBible (the Saints.Bible
  numbering)", while `studio/lexica/versification.py` says the Studio Greek follows Swete; the catalogue note looks
  stale (voting-side file, not edited).

## 17. Continuous integration

`.github/workflows/tests.yml` (committed in `cb66353`) runs the whole suite on `ubuntu-latest` with Python 3.12 and
3.13: it installs `python3-tk` and `xvfb`, points `CTS_DATA_DIR`, `CTS_OUTPUT_ROOT` and `CTS_TRILINGUAL_TEST_CACHE` at
the runner's temporary folder and runs `xvfb-run -a timeout --signal=ABRT 30m python -X faulthandler -m unittest
discover -s tests -v` (step limit 40 min; the timeout turns a hang into a failure with every thread's traceback). It
needs no network data: the trilingual real-data tests use the committed exports and pack; every other real input is
optional and skipped; the research corpora are git-ignored, so corpus-dependent Studio tests skip. The GUI tests patch
`app.messagebox` so the modal error dialog of the first background collation (no corpora) cannot hang them.

CI-like local runs on the code now committed as `cb66353` (integration build agent, 5 Dec 2026, fresh `CTS_*` folders,
no research corpora): Python 3.12.3 with Tk 8.6 under `xvfb-run`, the workflow's exact command: `Ran 957 tests`, `OK
(skipped=345)`; Python 3.13.18 without `tkinter`: `Ran 931 tests`, `FAILED (failures=1, errors=2, skipped=333)` — the
two `tkinter` import errors and `test_outputs_go_to_sandbox` (section 16), none from this layer. Python 3.13 on GitHub
gets `tkinter` from setup-python plus the apt Tk libraries; that is expected, not yet observed (the workflow's first
line prints the Tk version and fails fast without it).
