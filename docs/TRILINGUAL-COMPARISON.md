# Trilingual comparison layer (non-voting)

`studio/trilingual/` compares the separately adjudicated Greek, Hebrew and Latin critical texts verse by verse under the
Saints.Bible numbering, shows versional witnesses (Targums, Jerome's Psalter *iuxta Hebraeos*, the Peshitta), New
Testament quotations of the Old Testament and a fidelity check of the Saints English against the Greek. **It is
informational only: nothing in it votes, weights, edits or re-adjudicates any critical text.**

This document describes the branch `claude/great-maxwell-kzbpt9` as checked on 5 Dec 2026 (commit `1be5242` plus the
working-tree edits of that day). Every number below names the inputs it was measured on. Where the code and this
document disagree, the code (and its module docstrings, which carry the detailed rules) wins.

Contents: [1 Purpose](#1-purpose-and-boundaries) · [2 Numbering](#2-numbering-model) ·
[3 Statuses](#3-status-vocabulary) · [4 0/1/many](#4-the-01many-mapping-model) ·
[5 What is compared](#5-what-is-compared) · [6 Statistical vs heuristic](#6-statistical-vs-heuristic-outputs-and-their-thresholds) ·
[7 Licence gate](#7-licence-gate-and-licence-decisions) · [8 Brooke–McLean](#8-brookemclean-verified-entries-policy) ·
[9 Swete table](#9-nt-quotations-swetes-table) · [10 Latin voting](#10-which-latin-witnesses-vote-today) ·
[11 Greek OT inputs](#11-greek-ot-inputs-that-would-strengthen-brookemclean-coverage) ·
[12 Local validation](#12-local-validation-without-the-existing-database-or-worktree) ·
[13 Real inputs](#13-real-inputs-for-the-real-data-checks) · [14 Limitations](#14-known-limitations-and-open-items) ·
[15 CI](#15-continuous-integration)

---

## 1. Purpose and boundaries

The three critical texts are adjudicated **separately**, each by its own voting panel (see
[section 10](#10-which-latin-witnesses-vote-today) and the README). The trilingual layer reads their committed chapter
exports and the Saints Concordance Pack and reports, per Saints.Bible verse:

- the source-native verse(s) each language prints there (0, 1 or many), with text and status;
- per language pair (`heb-grc`, `lat-grc`, `lat-heb`): lexical coverage through a statistical lemma bridge, unmatched
  content lemmas (pluses / minuses) with glosses, numbers, proper names and a length ratio;
- where Greek and Hebrew diverge, which side the Latin follows (`latin_follows`);
- for Greek Old Testament apparatus units, the Hebrew / Latin lexical support of each reading, always with the caveat
  "Agreement with the MT can reflect later (e.g. Hexaplaric) correction toward the Hebrew; this is never a vote."
  (`compare.APPARATUS_CAVEAT`);
- hand-keyed, visually verified Brooke–McLean apparatus entries ([section 8](#8-brookemclean-verified-entries-policy));
- versional witnesses, displayed and never voting;
- NT → OT quotation candidates (`quotations.py`) and the Saints English fidelity check (`english.py`).

Hard boundaries (enforced in code and tests; see also the AGENTS.md section "Trilingual comparison layer"):

1. **Never votes.** No module imports or calls `studio.engine`, `studio.collator`, the gatekeeper or the exporter's
   writers. The only exporter names used are the constant `KNOWN_TIER5_SIGLA` and the pure scrub helpers.
2. **Read-only inputs.** It never opens `studio.db`, never writes into `data/`, a `Saints-*-Critical-Text/` folder or
   `Saints-Concordance-Pack/`. Every writer goes through `report.ReportWriter` bound to an explicit `--out` folder
   (`report.check_output_dir` refuses the forbidden folders, the repository root and its parents, and input folders).
3. **Open by default.** `open_only=True` is the default everywhere; local-only material leaves no text, siglum or count
   in open output ([section 7](#7-licence-gate-and-licence-decisions)).
4. **Offline first.** Network only in `versions fetch` with `--allow-network`, never while the Studio's offline lock is
   on, and only into `--cache-dir`.
5. **Stdlib only**, Python 3.11+.

Entry points: `python -m studio.trilingual <command>` and `python cli.py trilingual <command>` (the hook in `cli.py`
dispatches before the engine is imported). Commands: `compare`, `quotations`, `english`, `versions list|import|fetch`,
`bridge build`, `manifest`, `all`. Run `python -m studio.trilingual <command> --help` for the options; exit codes are
0 ok, 2 usage error or refusal, 3 missing input.

Package map: `refs` (book table, anchors, status vocabulary) · `exports` (read-only chapter-export loader + open gate) ·
`pack` (Concordance pack decoder) · `mapping` (explicit per-Saints-verse map) · `lemmatize` and `bridge` (statistical) ·
`compare` · `keyed_apparatus` · `quotations` · `english` · `versions/` (`sword`, `sword_versification`, `tvtms`,
`sefaria`, `textfabric`, `tsv`, `registry`) · `report`, `manifest`, `cli`.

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
`book*10000000 + chapter*10000 + verse*10`.

Examples (from `mapping.saints_row(..., opinions={})` at `1be5242`):

| Saints verse | Greek | Hebrew (MT) | Latin (Clementine) |
| :--- | :--- | :--- | :--- |
| Ps 9:1 (title verse in all three) | 9:1 | 9:1 | 9:1 |
| Ps 9:22 | 9:22 | 10:1 | 9:22 |
| Ps 10:1 | 10:1 | 11:1 | 10:1 + 10:2 (`many`, whole verses → `aligned`) |
| Dan 3:24 | 3:24 | — (`missing_material`: MT lacks the Greek 3:24–90) | 3:24 |
| Dan 4:37 | 4:1–3 + 4:37 | 3:31–33 + 4:34 | 3:98–100 + 4:34 |
| Num 27:3 / 27:4 | 27:3 shared by both | 27:3 / 27:4 | 27:3 shared by both (primary target 27:3) |
| Heb 10:5 | 10:5 | — (`missing_data`: no Hebrew NT) | 10:5 |
| Jer 40:13 | 40:13 | 33:13, then MT 33:14–26 as source-only rows | 33:13, then Latin 33:14–26 as source-only rows |

MT Jer 33:14 has `to_saints == []` but `to_extra_site_anchor == (33, 14)`: it is kept as a **source-only row**
(`kind: 'source_only'`, `missing_material` / `no_saints_counterpart`) placed after the Saints verse of the nearest
preceding mapped source verse. Saints Dan 6:16 has no counterpart in any of the three streams (by design of the
versification module).

**Second mapping opinion.** STEPBible TVTMS (`versions/tvtms.py`, vendored compact tables) can be supplied as a second
opinion; where it gives other source refs than the Studio, the language becomes `uncertain_alignment` /
`mapping_sources_disagree` and both opinions are kept. `compare.CompareContext` uses it **by default**
(`opinions=None`); pass `opinions={}` to compare with the Studio's own versification only. TVTMS streams:
`Studio-Greek` (TVTMS 'Greek' column; Malachi in 'Greek2' with three chapters; Theodotion Daniel 4 numbered like the
KJV), `Studio-Hebrew`, `Studio-Latin`; elsewhere a column is chosen by running TVTMS's own row tests on the Studio verse
inventory (a heuristic; `Tvtms.stream_report()` lists every choice). Seven errata of the pinned TVTMS file
(Greek2 Mal 3:22–24, Greek2 Dan 4:33!0/a/b/c) are applied from a data table (`tvtms.ERRATA`) with reason and evidence.

Measured mapping-level status counts over all 34,188 Saints verses (inputs: `studio/lexica/versification.py` and the
vendored TVTMS compact, decompressed sha256 `c3889938…5776`, at `1be5242`; no exports or pack involved):

| Language | opinion | aligned | missing_material | missing_data | uncertain_alignment |
| :--- | :--- | ---: | ---: | ---: | ---: |
| Greek | none / TVTMS | 34,078 | 21 | 0 | 89 |
| Hebrew | none | 22,864 | 86 | 11,222 | 16 |
| Hebrew | TVTMS | 22,701 | 76 | 11,222 | 189 (183 `mapping_sources_disagree`) |
| Latin | none | 33,961 | 32 | 0 | 195 |
| Latin | TVTMS | 33,508 | 12 | 0 | 668 (554 `mapping_sources_disagree`) |

Source-only verses (`mapping.unmapped_source_verses`, same inputs): Greek 34, Hebrew 261, Latin 434. TVTMS gives no
opinion for Greek (the hub itself), so the Greek row is identical in both runs. The export-level statuses can differ
from these (an absent export file is `missing_data`, an absent verse `missing_material`).

## 3. Status vocabulary

Every language view, pair, version column and quotation mapping carries `status` (one of four) and a
machine-readable `reason` (`studio/trilingual/refs.py`, `mapping.py`, `versions/registry.py`).

| Status | Meaning | Examples (`reason`) |
| :--- | :--- | :--- |
| `aligned` | a mapping exists and nothing below applies | Ps 9:22 Hebrew 10:1 (`one_to_one`); Ps 10:1 Latin 10:1+10:2 (`several_whole_source_verses`) |
| `missing_material` | the source covers the book/chapter but has no counterpart text here | MT for Dan 3:24–90 (`no_counterpart`); MT Jer 33:14–26 as source-only rows (`no_saints_counterpart`); a verse absent from a present export file (`verse_absent_in_export`); a versional module that covers the book but has an empty slot (`native_slot_empty`) |
| `missing_data` | we hold no data for this language / witness here | Hebrew of Tobit, Wisdom, Sirach, 1–2 Maccabees and the NT (`language_lacks_book`); Tobit is outside the 70-book canon (`book_not_in_studio`); Peshitta OT (0-byte data files); a version not loaded (`version_not_loaded`), a loaded version that does not cover the book (`version_does_not_cover_book`), or one excluded from open output (`excluded_from_open_output`); an absent export chapter file |
| `uncertain_alignment` | a mapping exists but is doubtful | a source verse shared by several Saints verses (`shared_source_verse`, e.g. Latin Num 27:3 on Saints 27:3 and 27:4); two mapping sources disagree (`mapping_sources_disagree`); a pair signal `low_lexical_coverage`; a Swete reference the Studio Greek lacks (`printed_ref_not_in_studio_greek`) |

`shared_source_verse_reviewed` (`aligned`) is used only where the versification docstring documents the division of a
shared verse clause by clause (Latin Sirach 42:1 on 4 Dec 2026).

## 4. The 0/1/many mapping model

For each Saints verse and language, `mapping.SaintsRow` gives:

- `refs`: the source-native `(chapter, verse)` list, in source order — **never a silent 1:1 assumption**;
- `cardinality`: `'0'`, `'1'` or `'many'`;
- `shared`: for every ref that maps onto several Saints verses, its full target list and whether this verse is the
  `primary` (first) target. The first target holds most of the verse's text, but the split point is not known, so the
  row is `uncertain_alignment`;
- `status` / `reason` (section 3) and, with a second opinion, `opinions`.

Consequences used downstream:

- The pack files a shared source verse's lemmas under its **first** Saints target only. `compare` therefore records
  `pack_filing` (`complete` / `secondary_target` / `none` / ...), `lemma_scope` (`verse`, `superset`, `partial`,
  `empty`, `unavailable`) and `text_scope` (`verse` / `shared_span`). Every lexical finding needs `lemma_scope: verse`
  on the languages it reads; otherwise it is `undetermined` with the reason — never a 0 coverage, a minus or a
  `neither` computed against an empty, partial or enlarged set. `latin_follows` is `undetermined` with the failing
  `streams` when a Greek / Hebrew / Latin lemma stream is missing or only a secondary shared target.
- Quotation candidates per NT passage are 0, 1 or many; **none is chosen** (Heb 1:6 lists Deut 32:43 LXX and
  Ps 96:7 LXX / MT 97:7 side by side).
- English units map onto 0 / 1 / many Saints verses (`english.map_label`); a range is `shared` by the verses it covers.

## 5. What is compared

Per verse (`compare.compare_verse` → `VerseComparison`; `compare_chapter`, `compare_book`): `langs`, `pairs`,
`latin_follows`, `apparatus` (Greek OT units by default; `--include-nt-apparatus` adds the NT), `keyed_apparatus` with
`keyed_apparatus_status`, `versions` (`version_columns`), `signals`, `warnings`, `mapping_opinions`. A keyed file that
cannot be loaded is never skipped silently: the context and every verse carry `keyed_apparatus_unavailable` with the
reason.

Versional families looked for (`compare.expected_families`): `targum` for Hebrew OT books, `vulgate_hebps` for Psalms,
`peshitta` for NT books. Each record is one edition from one source (two Sefaria editions of Onkelos are two records),
displayed side by side and never pooled or counted.

Outputs (`report.py`): per chapter `<out>/<division>/<NN_Book>/<NN_Book>_<CC>_Trilingual.md`, per book
`<NN_Book>_Trilingual.json.gz`, `quotations/NT-OT-Quotations.{md,json.gz}`, `english/...`, `versions/...`, `bridge/...`,
`witnesses/...`, `summary/<section>.json`, `TRILINGUAL-SUMMARY.md` and `manifest.json` (inputs with sha256,
parameters, caches, outputs, timings). Apart from `manifest.json`, two runs on the same inputs give byte-identical
files (gzip with `mtime=0`; tests compare decompressed content, never gzip bytes).

## 6. Statistical vs heuristic outputs and their thresholds

Outputs carry `label: 'statistical'` (learned from co-occurrence over the committed data) or `label: 'heuristic'`
(fixed rules with stated thresholds). Neither is a vote.

| Output | Label | Rule and default parameters | Measured on |
| :--- | :--- | :--- | :--- |
| Surface → lemma (`lemmatize.py`) | statistical | trained only on mapping rows with cardinality `'1'` and status `aligned`; `min_support 1`, `min_share 0.75`, prefix guard ≥ 3 chars; high-confidence set `hc_support 5`, `hc_share 0.9`, `hc_lift 2`, `hc_runner_up 0.6`; `ambiguity_margin 0.1`; fallback levels off (`use_fallback_levels 0`: they measured 0.70 Hebrew / 0.88 Greek precision). Unresolved stays unresolved | hold-out (Saints verse % 10 == 0), committed exports + pack, 5 Dec 2026: resolution / precision estimate Greek 0.520 / 0.995 (54,795 tokens), Hebrew 0.627 / 0.987 (24,416), Latin 0.521 / 0.998 (47,754). The precision is an upper bound (pack-set membership); no OSHB morphology in this checkout |
| Lemma bridge (`bridge.py`) | statistical | units = Saints verses `aligned` in both languages with non-empty lemma sets; candidate if `cooc ≥ 3`, positive association, G² ≥ 10.83 (χ² 1 df, p < 0.001); top 5 per lemma both ways + 1:1 competitive linking; partners = kept links with Dice ≥ 0.5 × best Dice | committed pack (manifest sha256 `0501fcf7…`), 5 Dec 2026: heb-grc 22,815 units → 20,966 kept links (2,890 linked); lat-grc 33,883 → 25,871 (3,774); lat-heb 22,779 → 21,113 (2,923). Separation of true vs shifted verse pairs 0.978 / 0.981 / 0.982 |
| `low_lexical_coverage` signal | statistical | pair coverage (min of both directions) below the pair's 5th percentile: **heb-grc 0.3, lat-grc 0.2857, lat-heb 0.3333**, with ≥ 3 bridgeable lemmas on each side | `compare.measure_coverage_thresholds` over every Saints verse aligned in both languages, shared source verses excluded (n 22,383 / 33,253 / 22,381 with `opinions={}`; 22,244 / 32,847 / 22,202 with the TVTMS opinion; same percentiles), committed pack `0501fcf7…` and the bridge built from it, commit `fcf1044`; `DEFAULT_THRESHOLDS['low_lexical_coverage']['measured_on']` |
| Length ratio | heuristic | word tokens a / b against the book median; outlier below 0.6 × or above 1.67 × | fixed |
| Proper names | heuristic | transliteration similarity ≥ 0.6 (`name_similarity`) | fixed |
| Numbers | heuristic | values from number lemmas (`vendored/number_words.json`), composition rules, Latin roman numerals; verdicts `none` / `match` / `sum_match` / `differ_minor` (only a lone 1 or 2 differs) / `differ` / `undetermined` | fixed |
| `latin_follows` | heuristic (built on the statistical bridge) | a Greek lemma none of whose Hebrew partners is present = Greek plus (and the reverse); does the Latin have the bridged equivalent → `greek` / `hebrew` / `both` / `neither` | — |
| Apparatus support | statistical + caveat | Hebrew / Latin partners present for each reading's lemmas | — |
| TVTMS stream column choice | heuristic | TVTMS row tests run on the Studio inventory (only Exist / NotExist / Last are decidable) | `Tvtms.stream_report()` |
| Quotation detection | heuristic | Greek word trigrams, accent-stripped; informative if ≤ 2 of the 100 most frequent forms and ≤ 30 OT occurrences; candidate if ≥ 4 NT tokens covered, ≥ 2 of them not frequent, IDF sum ≥ 12.0. **The last four were tuned in-sample on Swete's own pairs**, so recall against that table (0.548 for `ot_order` primary pairs, reported by the quotations build agent) is optimistic | committed Greek exports, 5 Dec 2026 |
| Quotation MT agreement | statistical | an NT lemma "agrees with the MT" when one of its bridge partners is in the MT verse's pack lemma set | — |
| English checks | heuristic | names ≥ 0.6 (`NAME_THRESHOLD`), rival-omission coverage ≥ 0.6, spelling similarity ≥ 0.8; `english_may_follow_rival_reading` rule text in `english.RIVAL_RULE` | — |

The coverage thresholds belong to one pack build. After a pack rebuild, re-run `measure_coverage_thresholds(ctx)` and
update `DEFAULT_THRESHOLDS` and its `measured_on` string (the bridge and lemmatizer caches rebuild themselves when the
pack changes; the thresholds do not).

## 7. Licence gate and licence decisions

**Rule (build spec §6).** Every witness or version record carries `licence`, `tier` and `distribution` ∈ {`open`,
`local_only`}. A path containing `05_Tier5`, `Quarantined` or `.local-nc-only`, tier ≥ 5, or a NonCommercial,
NoDerivatives or unknown licence makes it `local_only`. With `open_only=True` (the default; anything that may be
committed or published):

- the exports are read through `exports.ExportsReader(open_only=True)`: Tier-5 / NonCommercial sigla known to the
  exporter (`studio.exporter.KNOWN_TIER5_SIGLA` and its `is_tier5_witness` test) are scrubbed with the exporter's own
  scrub helpers, and, stricter than the exporter, witnesses with an empty / unknown / NoDerivatives licence and sigla
  that occur without being described in the chapter's witness lists are removed too; free-text fields naming an
  excluded siglum are blanked; a file under a local-only path counts as absent;
- version records are filtered by `registry.filter_open`, which re-checks the stored distribution and the
  licence / path on every call;
- a versional family whose records covering the book are all local-only shows as `missing_data` /
  `excluded_from_open_output`: no text, siglum or count;
- local-only English reports are refused in open mode.

`--include-local-only` (local reports) is accepted only with an `--out` folder **outside the repository**; that folder
gets `LOCAL-ONLY-OUTPUT.txt` and a banner in every Markdown file, and an open run refuses a folder carrying the marker.
`versions/registry.write_records` keeps open and local-only exports in separate folders (product marker
`.trilingual-versions-export.json`). **Never commit local-only output.**

Owner policy of 5 Dec 2026: every decision that needs the owner's sign-off keeps its conservative `local_only` default
until signed off; nothing is promoted, merged or published by this layer.

### Decisions

**Vulgate_HebPs (CrossWire, Jerome's Psalter *iuxta Hebraeos*) — `local_only` by default.** CrossWire / CCEL label it
Public Domain, but its text matches the modern Stuttgart (Weber–Gryson) Vulgate, which this project treats as Tier 5
(`Stuttgart-BSV` is a Tier 5 study-only witness in THIRD_PARTY_NOTICES.md §3). So the record loads at tier 5,
`local_only`, unless the owner opts in: `accept_crosswire_pd_label=True`, env `CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1`, or the
CLI flag `--accept-crosswire-pd-label` (an explicit `False` overrides the env). The opt-in is recorded in
`record.licence_decision` as "owner accepted CrossWire PD label"; a quarantine path still forces `local_only`.
Numbering: Stuttgart → Clementine (Stuttgart Ps 115:10–19 = Clementine 115:1–10, Ps 147:12–20 = 147:1–9) →
`to_saints('latin')`; slot Ps 150:6 is empty in v1.1. It is the only input here that is Jerome's Psalter from the
Hebrew: the Pianum, Tridentine and Gallican Latin psalters are not.

**Peshitta.** The CrossWire `Peshitta` module (BFBS 1905 NT, Public Domain) is `open`; its OT data files are 0 bytes, so
OT books are `missing_data` (`empty_files`), not empty verses. The ETCBC Peshitta (Text-Fabric; text CC BY-NC 4.0, code
MIT) and ETCBC `syrnt` (SEDRA, non-commercial) are `local_only`; `versions/textfabric.py` records are always
`local_only`, whatever path or licence is given.

**SWORD stored slots.** With the JSword KJV index, the Peshitta has 7,956 non-empty verse slots across the 27 NT books
and Vulgate_HebPs 1,704 non-empty slots spanning all 150 Psalms (Codex QA lead of 4 Dec 2026; the real-data tests
reproduce both). These are **stored slots**, not claims of native verse coverage or omissions.

**Sefaria Targums — the most restrictive label wins.** Each Sefaria version file is one record (never merged). Its
labels are the file's own `license`, its row in the owner's `LICENCE_MANIFEST.json`, the vendored table of known labels
(`versions/vendored/sefaria_known_licences.json`) and a caller-given licence; `sefaria.licence_rank` orders them
(closed 5 > NonCommercial / NoDerivatives 4 > unknown 3 > ShareAlike 2 > Attribution 1 > Public Domain / CC0 0) and the
most restrictive wins; no label → `unknown` → `local_only`. Decisions entered in the table (5 Dec 2026, pending owner
confirmation): Torat Emet Onkelos → CC-BY-NC (Sefaria relabelled it from Public Domain in Nov 2026) → `local_only`; Taj
Onkelos → CC-BY-SA; Targum Jonathan on the Prophets and the Writings targums → Public Domain; Pseudo-Jonathan → Public
Domain, flagged `upstream unclear`; Chronicles and Targum Jerusalem → treated as CC BY-SA (Sefaria says Public Domain);
Targum Sheni and Neofiti → `unknown` → `local_only`. Sefaria labels the Aramaic targums `language: he`; the declared
language is kept and our `classification` says `arc`. See [section 14](#14-known-limitations-and-open-items) for the
rights-gate fixes still pending.

**Tier 5.** Tier-5 apparatus witnesses inherited from the exports (e.g. `Rahlfs (1935)`, `א (01) [CSP-OT]`, `BHS (BHSA)`,
`Stuttgart-BSV`) never appear in open output; in a local report they are labelled `local_only`.

**Saints English.** The repository `Dotty777/Greek-Translation` states no licence, so English text is `local_only` unless
the owner declares it open (`CTS_TRILINGUAL_ENGLISH_OPEN=1` or `owner_declares_open=True`). Saints English is the only
official English; the retired `Modern-English-*` folders are never read or fetched.

**Derived data vendored in the package** (attribution in THIRD_PARTY_NOTICES.md, "Trilingual comparison layer"):
TVTMS compact subset (CC BY 4.0), JSword versification counts (facts), Swete reference pairs (Public Domain), the
Brooke–McLean pilot entry (Public Domain), the English pin table (paths and blob hashes only, no text).

## 8. Brooke–McLean verified-entries policy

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
(`human_signoff: null`). The tool did not re-check the page image.

Entries are mapped from Studio-Greek numbering to Saints verses with `to_saints('greek', ...)`; an entry whose native
verse maps onto several Saints verses is returned for each, with `saints_targets` and `primary`.

## 9. NT quotations: Swete's table

The committed seed of OT → NT pairs is H. B. Swete, *An Introduction to the Old Testament in Greek* (public domain),
Part II ch. II, "Table of O. T. passages quoted in the N. T.", as transcribed by CCEL:
https://ccel.org/ccel/swete/greekot/greekot.v.ii.html (saved copy of 4 Dec 2026: 485,916 bytes, sha256
`e4e0369d7bc707b19348549598f87de293c15d021710ef4ee80b163a7b69beef`).

- `quotations.parse_swete_html` parses the **printed** references only (Swete's Greek numbering: `2 Regn.` = 2 Samuel,
  roman numerals, `f.` / `ff.`, ranges, half verses, continuation rows, `(?)`, `(cf. ...)`); CCEL's ASV hyperlink
  targets are ignored because they do not convert Swete's numbering. Parenthesised OT passages are kept as
  **alternates** (Deut 32:43 with (Ps 96:7) → Heb 1:6), never merged into the primary. A row printing several OT and
  several NT passages is listed as every combination, marked `pairing: 'cross_product_of_row'`.
- Vendored result `studio/trilingual/vendored/swete_nt_quotations.json`: 5 tables in OT order (171 rows — the count
  Codex gave — and 270 primary pairs), 8 tables in NT order (197 rows); 368 rows and 590 pairs in all. Only the
  reference pairs, the printed reference strings and the citation are stored (facts from a public-domain book).
- Printed references are read as Studio Greek references and checked verse by verse (`check_numbering`): a nearby verse
  that shares more text is reported as a suggestion, never substituted (e.g. the Studio Greek has no Joel 2:28–32; its
  Joel 3:1–5 holds the text).
- Slips of the source are reported, not corrected (e.g. row `nt-138` prints 1 Cor "ii. 9" with "20").
- A fresh GET of the CCEL page returns the same 485,916 bytes but a different raw sha256: the only changing bytes are a
  per-request CSRF meta token (Codex QA, 4 Dec 2026). Keep the archived copy for the pinned re-parse check.

Candidates from the n-gram channel and from Swete are listed together, each with its sources (`ngram`, `swete`); per
candidate the analysis reports agreement with the LXX and, through the bridge, with the MT (e.g. Heb 10:5 σῶμα = LXX
against MT אֹזֶן 'ear'), plus Latin columns.

## 10. Which Latin witnesses vote today

The README until 5 Dec 2026 said that `Clem1598-USFX` + `Clem-Saints` (one family) and `Amiatinus (A)` (Genesis) vote.
The code says otherwise:

- `studio/catalog.py` `APPARATUS_ONLY` contains `lat-amiatinus` (Genesis), `lat-amiatinus-nt`, `lat-saints-staging`
  (`Clem-Saints`), `lat-vulg-hetzenauer`, `lat-vulg-conte`, `lat-vulg-sistina`, `lat-psalter-pianum`,
  `lat-quarantine-stuttgart` and every Old Latin / COMPAUL witness;
- `studio/db.py` (`SEED_VERSION = 10`) seeds 27 ADMITTED Latin witnesses; 26 of them are in `APPARATUS_ONLY` (counted
  from the seed list and the frozenset by AST, 5 Dec 2026). **The only voting Latin witness is `lat-clementine-usfx`
  (`Clem1598-USFX`, Sixto-Clementine 1598, Public Domain)**, which is also the Latin versification anchor
  (`VERSIFICATION_ANCHORS[('latin', ...)]` = `usfx_xml`). The v10 refresh note in `db.py` records the change: "switched
  Latin to native Sixto-Clementine Vulgate versification anchor … and moved lat-amiatinus [Genesis] and
  lat-saints-staging to catalog.APPARATUS_ONLY";
- the committed Latin exports agree: all 1,298 chapter files list `admitted_witnesses = [Clem1598-USFX]`;
  `Clem-Saints`, Hetzenauer, Sixtine and Conte appear only under `apparatus_witnesses` with role "apparatus only
  (recorded, not voting)" (counted 5 Dec 2026 on the exports committed at `8cba0d5`).
  (Hetzenauer's seed summary in `db.py` still says "votes once in clementine_edition"; `APPARATUS_ONLY` wins.)

For comparison (same count on the committed exports): Greek admitted witnesses are `Swete-Amicarelli`, `1st1K-LXX`,
`Swete (B/A/א)` and `Sixtine/Brenton` in the OT (953 of the 1,031 OT chapter files list all four; 78 list a subset), and `SRGNT`, `SBLGNT`, `BHP`, `Nestle1904`, `RP2018 (Byz)`,
`TR (KJTR)`, `א (01)`, `B (03)` in the NT (`B (03)` is absent from 40 NT chapter files); Hebrew admitted witnesses are `MAM (Aleppo)` and `WLC (L)` in all 929
chapters. The trilingual layer reads only the adjudicated `critical_text` and the apparatus; which witnesses vote does
not change anything it does.

## 11. Greek OT inputs that would strengthen Brooke–McLean coverage

Nothing below is built; these are future inputs, each needing the owner's decision.

- **More verified hand-keyed entries** from the US-public-domain Brooke–McLean volumes: I.1 Genesis (1906) to II.2
  Kings (1930). Volumes II.3 (1932), II.4 (1935) and III.1 (1940) are probably not US public domain (95-year terms;
  an inference by the research agent, not verified) and cannot enter this file, which accepts only `Public Domain` /
  `open` entries. Useful first targets: verses where the comparison shows Greek apparatus units with divided Hebrew
  support, and the quotation fixtures (Ps 39:7 for Heb 10:5; Deut 32:43 for Heb 1:6).
- **What a verifier must record** for each entry (all required by `keyed_apparatus.REQUIRED_FIELDS`): edition,
  short title, volume, part, book (Studio slug), year, printed page, apparatus band (`upper/orthographic`,
  `main/manuscripts` or `lower/hexaplaric`), `native_ref` (book, chapter, verse, numbering `Studio-Greek`; note any
  difference between the printed verse number and the Studio Greek in `notes`), the running-text lemma, the reading
  **exactly as printed** (unaccented as printed, no normalisation), the sigla **exactly as printed** (as a list),
  the classification (`orthographic`, `lexical`, `omission`, `addition`, `transposition`, `other`), `voting: false`,
  who verified it, how (must describe a visual check of the page image; never OCR or CATSS), the date (YYYY-MM-DD), an
  https URL where the page can be seen (scan page as well as printed page), licence `Public Domain`, distribution
  `open`; optionally the printed line, notes and a `human_signoff` `{by, on, how}` when a person signs it off. Without
  `human_signoff`, the provenance may not claim a human, owner or reviewer check.
- **Swete's own apparatus** (readings of A, ℵ, Q, F, Γ, R, T, U …) is in the First1KGreek TEI files the Studio already
  uses for the voting `1st1K-LXX` witness (`<note type="footnote">`, one page per note, CC BY-SA 4.0); no parser for it
  exists (inference from `studio/parsers.py`). It would be the cheapest open source of non-B evidence, but its Greek is
  an unaccented digitisation with OCR noise (research agent), so under the policy above it is not a source for public
  apparatus entries without verification; using it needs an owner decision.
- **Lagarde (1883) and Field's Hexapla (1875)** are public domain with no digital transcription found; the same
  hand-keyed, visually verified route would apply (a new `editions` entry in the keyed file).
- The four voting Greek OT witnesses are all Vaticanus-type (Swete's three copies and Sixtine/Brenton), so another
  Swete main text adds little; Ottley's Codex A Isaiah and the Old Greek of Daniel are already apparatus-only.
- Reported digitisation gaps of First1KGreek (verify before relying): Deut 32:43 drops three cola; Theodotion Dan
  3:71–72, 10:8, 12:5–13 are absent. These are missing data in a voting witness, outside this layer; reported only.

## 12. Local validation without the existing database or worktree

Validate on a **fresh clone of the branch** in a temporary folder, with the Studio's data and output folders pointed at
temporary folders. Do not use the owner's working tree: its local exports differ from the committed ones (they include
Daniel 13–14, Tobit and CSP-OT), and several real-data tests assert exact counts measured on the committed exports.
None of the commands below opens or creates a `studio.db`: importing the trilingual modules imports neither
`studio.engine`, `studio.collator` nor `studio.db` (checked 5 Dec 2026 by inspecting `sys.modules`); at run time the
open-licence gate imports `studio.exporter` for `KNOWN_TIER5_SIGLA` and its scrub helpers, which loads the `studio.db`
module without opening or creating a database. Checked on 5 Dec 2026 with the Ruth command below (working tree at
`1be5242`, sandboxed `CTS_DATA_DIR` / `CTS_OUTPUT_ROOT`, cold cache): exit 0, 8 files written, 56 s, no `studio.db` and
no `data/` folder created anywhere.

Environment variables:

| Variable | Use |
| :--- | :--- |
| `CTS_DATA_DIR`, `CTS_OUTPUT_ROOT` | Studio data / output folders: point both at a temporary folder (the test modules also set their own) |
| `CTS_TRILINGUAL_TEST_CACHE` | optional; a folder **outside the clone** where the real-data tests keep the bridge and lemmatizer caches (cold builds take about a minute or more per module, as reported by the build agents; warm runs are much faster) |
| `CTS_TRILINGUAL_EXPORTS_ROOT`, `CTS_TRILINGUAL_PACK_DIR` | leave **unset** so the clone's committed exports and pack are read |
| `CTS_TRILINGUAL_HEBPS_ZIP`, `CTS_TRILINGUAL_PESHITTA_ZIP`, `CTS_TRILINGUAL_TARGUM_DIR`, `CTS_TRILINGUAL_TVTMS`, `CTS_TRILINGUAL_SWETE_HTML`, `CTS_TRILINGUAL_ENGLISH_DIR`, `CTS_TRILINGUAL_ENGLISH_JSON_DIR` | optional real inputs ([section 13](#13-real-inputs-for-the-real-data-checks)); each enables its real-data tests, which skip cleanly when unset |
| `CTS_TRILINGUAL_HEBPS_ACCEPT_PD`, `CTS_TRILINGUAL_ENGLISH_OPEN` | owner opt-ins; leave unset for the default (conservative) behaviour |

### bash (Linux / macOS / Git Bash)

```bash
WORK="$(mktemp -d)"
git clone -c core.autocrlf=false --branch claude/great-maxwell-kzbpt9 --single-branch \
    https://github.com/Dotty777/Saints-Critical-Text-Studio.git "$WORK/studio"
cd "$WORK/studio"
export CTS_DATA_DIR="$WORK/data" CTS_OUTPUT_ROOT="$WORK/out" CTS_TRILINGUAL_TEST_CACHE="$WORK/cache"
unset CTS_TRILINGUAL_EXPORTS_ROOT CTS_TRILINGUAL_PACK_DIR CTS_REPO_ROOT
# "python" below means Python 3.11+ (use python3 where python is not on PATH)
# optional real inputs (section 13), e.g.:
# export CTS_TRILINGUAL_HEBPS_ZIP=/path/Vulgate_HebPs.zip CTS_TRILINGUAL_PESHITTA_ZIP=/path/Peshitta.zip

python -B -c "import sys, studio.trilingual.cli, studio.trilingual.compare, studio.trilingual.quotations, \
studio.trilingual.english, studio.trilingual.versions; \
print('engine/db imported:', [m for m in ('studio.engine', 'studio.collator', 'studio.db') if m in sys.modules])"
python -B -m unittest discover -s tests -p "test_trilingual_*.py" -v      # the trilingual layer
python -B -m unittest discover -s tests -v                                # the whole suite
python -B -m studio.trilingual compare --book ruth --out "$WORK/out-ruth" --cache-dir "$WORK/cache"
test ! -e data/studio.db && echo "no studio.db in the clone"
```

### Windows PowerShell

```powershell
$Work = Join-Path $env:TEMP ("cts-trilingual-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
New-Item -ItemType Directory -Path $Work | Out-Null
git clone -c core.autocrlf=false --branch claude/great-maxwell-kzbpt9 --single-branch `
    https://github.com/Dotty777/Saints-Critical-Text-Studio.git "$Work\studio"
Set-Location "$Work\studio"
$env:CTS_DATA_DIR = "$Work\data"
$env:CTS_OUTPUT_ROOT = "$Work\out"
$env:CTS_TRILINGUAL_TEST_CACHE = "$Work\cache"
Remove-Item Env:CTS_TRILINGUAL_EXPORTS_ROOT, Env:CTS_TRILINGUAL_PACK_DIR, Env:CTS_REPO_ROOT -ErrorAction SilentlyContinue
# optional real inputs (section 13), e.g.:
# $env:CTS_TRILINGUAL_HEBPS_ZIP = "C:\path\Vulgate_HebPs.zip"

python -B -c "import sys, studio.trilingual.cli, studio.trilingual.compare, studio.trilingual.quotations, studio.trilingual.english, studio.trilingual.versions; print('engine/db imported:', [m for m in ('studio.engine', 'studio.collator', 'studio.db') if m in sys.modules])"
python -B -m unittest discover -s tests -p "test_trilingual_*.py" -v
python -B -m unittest discover -s tests -v
python -B -m studio.trilingual compare --book ruth --out "$Work\out-ruth" --cache-dir "$Work\cache"
if (-not (Test-Path data\studio.db)) { "no studio.db in the clone" }
```

`-c core.autocrlf=false` keeps the committed bytes (export files and vendored data are fingerprinted by content).
Expect the corpus-dependent Studio tests (`test_studio`, `test_stage1_*`, lexica) to skip or fail without the
git-ignored research corpora; see [section 14](#14-known-limitations-and-open-items) for the ones that still error.
The import line should print `engine/db imported: []`. Checked on 5 Dec 2026 with the bash steps on a local clone of
the branch at `cf2d32d` (cloned from the working copy, not from GitHub; Python 3.13, cold cache): the import line
printed `[]`; `test_trilingual_*.py` ran 330 tests in 3 min 30 s with `failures=1, skipped=24` (the failure is the
English-check test `test_report_without_english_text`, whose module was being changed that day); no `studio.db` and
no `data/` folder appeared in the clone.

## 13. Real inputs for the real-data checks

Committed inputs (in the branch): the chapter exports (1,291 Greek, 929 Hebrew, 1,298 Latin chapter files as committed
at `8cba0d5`) and the Concordance pack (`Saints-Concordance-Pack/manifest.json` sha256
`0501fcf759e6e269be250437f2b19069d9c61f6ddfe31ecce2b6d94d42666b66`). Optional inputs, not in the repository:

| Input | Variable / CLI option | Where to get it | sha256 (bytes) |
| :--- | :--- | :--- | :--- |
| CrossWire `Vulgate_HebPs` v1.1 (zText, OT Psalms only) | `CTS_TRILINGUAL_HEBPS_ZIP` / `--hebps-zip` | https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/Vulgate_HebPs.zip, or `python -m studio.trilingual versions fetch --allow-network --cache-dir DIR --module Vulgate_HebPs` | `29b660834be26864e7b9249e5ee498f72103ffe75e2a735aeff5262f8c021db5` (79,571) |
| CrossWire `Peshitta` v2.0 (BFBS 1905, NT populated, OT 0 bytes) | `CTS_TRILINGUAL_PESHITTA_ZIP` / `--peshitta-zip` | https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/Peshitta.zip, or `versions fetch ... --module Peshitta` | `badce0aa0a9b70a9c81891ed48d5a9e86de1e24d12ad4ad378e060e03cabc7b9` (324,100) |
| STEPBible TVTMS (full file) | `CTS_TRILINGUAL_TVTMS` / `--tvtms` | https://github.com/STEPBible/STEPBible-Data at commit `5de0a47f35f0fc13dfe1430d104e5db8a4285f9c`, file `Versification/TVTMS - Translators Versification Traditions with Methodology for Standardisation for Eng+Heb+Lat+Grk+Others - STEPBible.org CC BY.txt` (local input only: the file asks not to be re-posted) | `c42cdfec1ae82d3e0c7e2f6a89d73bbed28ede4cf3fe18d5582626881e8d5c78` (5,791,001) |
| Swete table page (CCEL) | `CTS_TRILINGUAL_SWETE_HTML` | archived copy of https://ccel.org/ccel/swete/greekot/greekot.v.ii.html (a fresh download differs in its CSRF token) | `e4e0369d7bc707b19348549598f87de293c15d021710ef4ee80b163a7b69beef` (485,916) |
| Sefaria Targum directory | `CTS_TRILINGUAL_TARGUM_DIR` / `--targum-dir` | the owner's `Saints-Hebrew-Critical-Text/04_Tier4_Aramaic_Targums_Open/` (nested version files + `LICENCE_MANIFEST.json`; Codex QA, 5th batch, on `fab4a4c`: 49/49 manifest rows matched, 44 open, 5 Torat Emet Onkelos `local_only`) or a Sefaria export | no single digest: per-file digests in the manifest; a run's `manifest.json` records a rolled-up tree sha256 |
| Saints English `.txt` | `CTS_TRILINGUAL_ENGLISH_DIR` / `--english-dir` | `Dotty777/Greek-Translation` at commit `9bd952d74c86baacf14e3753d67842393f0d0e69`, `<slug>/<Book>.txt`; or `versions fetch --allow-network --cache-dir DIR --english BOOK` (or `all`) | git blob SHA-1 per book in `studio/trilingual/vendored/english_sources.json` (checked on fetch) |
| Saints English `verses.json` | `CTS_TRILINGUAL_ENGLISH_JSON_DIR` (tests only) | same repository and commit, `<slug>/verses.json` | same table |

What the real-data tests check (`tests/test_trilingual_*.py`): the SWORD stored-slot counts (1,704 / 7,956), HebPs
local-only default and opt-in, Peshitta OT `missing_data`; full intended Targum coverage (every kept manifest row
matched, nonzero records); TVTMS file statistics and that the regenerated compact equals the vendored one (compared as
decompressed JSON, never gzip bytes); the Swete re-parse equals the vendored JSON; the English parsers and checks on the
pinned books; and, with the committed exports and pack, the compare / quotations / CLI end-to-end runs.

## 14. Known limitations and open items

Observed on the working tree of 5 Dec 2026 (`1be5242`); items marked *pending* are Codex QA requirements not yet
implemented when this was written.

Licence and rights gate:

1. *Pending (Codex QA, 2nd and 5th batch):* the Sefaria known-licence table matches by regular expression on the title
   (plus versionTitle / versionSource only where an entry gives them), not on a verified edition identity. A synthetic
   unlabelled file titled "Targum Jonathan on Isaiah" with versionTitle "Unverified Modern Transcription" and an
   unrelated versionSource loads as Public Domain / `open` (rule `targum-jonathan-prophets`), and an unlabelled
   "Targum Jonathan on Genesis" (merged / Pseudo-Jonathan text) as Public Domain / `open` (rule `pseudo-jonathan`).
   Required: exact title + versionTitle + versionSource matching, `unverified_edition` → `local_only`.
2. *Pending (5th and 6th batch):* manifest rows are not yet tied to the file's digest (`manifest_digest_mismatch`), and
   a child-directory import does not walk up to ancestor `LICENCE_MANIFEST.json` files.
3. *Pending (2nd batch):* `versions.sword.load_record(<Vulgate_HebPs.zip>, apply_profile=False)` returns an `open`
   tier-4 record, bypassing the HebPs `local_only` default (the default path and `registry.load_version` give
   `local_only`, tier 5).
4. *Pending (6th batch):* `VersionRecord.source_path` (in `metadata()`, `summary()`, `to_dict()`) holds absolute local
   paths. The CLI writers replace them with labels (`<hebps-zip>/...`), but other writers (`registry.write_records`) do
   not yet. (The English report's `summary.measured_on` names the source file, not its path, as of the English fixes in
   progress on 5 Dec 2026; `EnglishBook.to_dict(redact=True)` gives the file name as `source`.)
5. Until 1–4 are fixed and the licence decisions of section 7 are confirmed by the owner, treat Targum and versional
   output as unreviewed; do not publish it.

Comparison and data:

6. *Known issue:* `compare.CompareContext` uses the TVTMS opinion by default, and the CLI passes `opinions=None` when
   `--tvtms-opinion` is absent, so CLI comparisons always include TVTMS, while the run's `parameters.mapping_opinions`
   records `[]`. The CLI's per-status counts for 5 Dec 2026 equal the TVTMS row of the table in section 2.
7. *Pending (6th batch):* an apparatus unit is labelled `same_lemmas` when no reading has a lemma of its own
   (`compare.py`, `all(not r['distinct_lemmas'] ...)`); Codex found three different lemma sets labelled so at Gen 5:9
   (Greek slot 3). Required: compare the resolved lemma sets, `undetermined` when unresolved tokens could hide a
   difference.
8. The pack files a shared source verse's lemmas under its first Saints target only, so lexical findings on secondary
   targets are `undetermined`.
9. About half of all tokens stay unresolved (mostly function words, which the pack does not index); the lemmatizer's
   precision is a hold-out proxy, not checked against morphology.
10. `numbers` is a heuristic; idiomatic 'a certain' / 'both' differences are `differ_minor`.
11. The coverage thresholds are tied to pack `0501fcf7…` (section 6).
12. TVTMS: the 7 errata were entered by a build agent; the Codex review of 5 Dec 2026 (Rahlfs–Hanhart, BHS) is not yet
    recorded in the errata provenance (*pending*). The TVTMS SourceType counts in the build notes (Greek 7,576 / Latin
    7,854 / Hebrew 5,023) are not reproduced; the parser's counts are pinned in the tests (see the `tvtms` docstring).
13. Greek apparatus readings of `LXX-Orthodox (Οʹ)` in the exports contain stray characters (e.g. Joel 1:5 `ἐξῃ£ρθη`);
    an upstream encoding problem, reported by the CLI build agent.

Quotations and English:

14. Quotation thresholds are tuned in-sample; non-LXX renderings with no shared trigram (Matt 2:15 / Hos 11:1, John
    19:37 / Zech 12:10) are found only through Swete's table; formula detection is heuristic (γέγραπται inside a
    quotation, Heb 10:7, is reported). *Pending (2nd batch):* the cited span (from Swete) and the detected span (from
    n-grams) are to be kept as distinct analysis bases.
15. The English check reports base differences, not errors: the English translates Rahlfs–Hanhart (OT), the Old Greek
    of Daniel and NA28 (NT), while the critical text is Swete-based with Theodotion Daniel. NT `apparatus_translation_impact`
    findings are numerous because the apparatus carries single-manuscript transcriptions (flagged
    `singular_apparatus_witness`).

Tests and validation:

16. *Pending (3rd batch):* real-data tests that assert exact counts measured on the committed exports do not yet check
    that the exports match that snapshot first; run them on a fresh clone (section 12), not on the owner's newer local
    exports.
17. *Pending (4th batch):* `test_reparse_saved_page_equals_vendored` turns every warning into an error, so a freshly
    downloaded CCEL page (different CSRF token, different raw sha256) fails; use the archived copy.
18. Real-data test modules build the bridge and lemmatizer cold (about a minute each; 56 s for the Ruth CLI run measured here) unless `CTS_TRILINGUAL_TEST_CACHE`
    names a folder outside the repository.
19. Full-suite ordering on an interpreter without `tkinter`: `tests/test_concordance.py` fails at `import tkinter`
    before it imports `tests/test_studio.py`, so `tests/test_concordance_align.py` (which only `setdefault`s the
    sandbox variables) is the first module to import `studio`. `studio.catalog` then fixes its output roots and
    `studio.db` its database path under that module's sandbox; `test_studio.TestSandboxing.test_outputs_go_to_sandbox`
    fails and `tests/test_stage1_greek.py` fails at import (its sandbox assertion). Both are still sandboxes (real data
    is not touched). Importing `test_studio` first in `test_concordance_align.py` fixes the ordering but lets
    `test_stage1_greek.py` run, and its corpus-dependent tests then error without the research corpora (11 errors
    measured on 5 Dec 2026 running that module alone), so the fix needs skip guards in `test_stage1_greek.py` too.

## 15. Continuous integration

`.github/workflows/tests.yml` runs the whole suite on `ubuntu-latest` with Python 3.12 and 3.13: it installs
`python3-tk` and `xvfb` (the GUI tests need a display), points `CTS_DATA_DIR`, `CTS_OUTPUT_ROOT` and
`CTS_TRILINGUAL_TEST_CACHE` at the runner's temporary folder and runs `python -m unittest discover -s tests -v` under
`xvfb-run`. It needs no network data: the real-data trilingual tests use the committed exports and pack; every other
real input is optional and skipped. The research corpora are git-ignored, so the corpus-dependent Studio tests skip
there. A CI-like local run on 5 Dec 2026 (Python 3.12 with Tk under `xvfb-run`, sandboxed variables as in the workflow,
this checkout without the research corpora, working tree at `cf2d32d` plus in-progress edits) gave `Ran 809 tests`,
`failures=1, errors=11, skipped=322`: the 11 errors are all `tests/test_stage1_greek.py`, which reads the git-ignored
Greek corpora and has no skip guard yet (section 14, item 19), and the failure was an English-check test whose module
was being edited at the time. With Tk present the module order is right, so `test_outputs_go_to_sandbox` passes. The
workflow stays red until `test_stage1_greek.py` skips cleanly without the corpora.
