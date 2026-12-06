# Notice: the English translations in this folder

**These texts are the Saints.Bible owner's own English translations. No licence is granted for them.**

- They are **not covered by the Saints Critical Text Studio's licence**. The `LICENSE` file and the `LICENSES/` folder
  at the repository root cover the Studio itself, not this folder. Ask the owner before reusing any of this text.
- The source repositories (listed below) carry no licence file either.
- **Local only.** No open output of the Studio may include text from this folder: the chapter exports, the Concordance
  Pack, the trilingual comparison reports and anything else published under an open licence. At the time of writing,
  no Studio code reads this folder at all. The planned Verse Inspector English tab will only display it.
- Every file is an unchanged copy of its source file at a pinned commit. Nothing was edited, corrected or
  re-encoded. `SOURCES.json` records each file's source path, git blob SHA-1, SHA-256 and size, so any copy can be
  checked.
- The files keep every field of their sources, including the Saints.Bible staging-site page addresses
  (`staging_url`, `staging_site`).

## The three translations

| Folder | Translation | Source repository and commit | Books | Verse records |
|---|---|---|---|---|
| `Greek-Saints-English/` | Saints English, the official Saints.Bible translation, made from the Greek | Dotty777/Greek-Translation @ `9bd952d74c86` | 70 | 34,523 |
| `Hebrew-English/` | Hebrew–English column of the Saints.Bible Parallel Reader ("Literal-Smooth, Rabbinic Priority") | Dotty777/Hebrew-Translation @ `4b52c781fa6b` | 39 | 23,375 |
| `Latin-English/` | Latin–English column of the Saints.Bible Parallel Reader | Dotty777/Latin-Translation @ `d35cd5d5f743` | 70 | 34,575 |

Each book folder holds two files: `<Book>.txt` (the reading text by chapter) and `verses.json` (the structured
records). Nothing else was copied. Left out on purpose:

- the retired Modern English folders (`Modern-English-*`);
- the Traditional English drafts (`Saints-English-NT`, `Saints-English-OT`);
- the source repositories' own copies of the critical texts;
- per-book READMEs, review and correction records, HTML and archives.

## What the source records say about their origin

These facts are restated from the sources, with counts taken from the copied files.

- **Saints English (from the Greek).** Book-by-book editorial editions with a per-book `source_status`; the source
  README gives each book's review status (for example "accepted benchmark" or "provisional editorial revision"). The
  paths and blob SHA-1s are the same as those the Studio already pins in
  `studio/trilingual/vendored/english_sources.json`.
- **Hebrew–English column.** Captured from the staging Parallel Reader. Each record also carries the Hebrew of the
  Westminster Leningrad Codex, which its `source_hebrew` field describes as "pointed text via Sefaria, supplied for
  reference". Verse numbers follow the Saints (Greek) column, and the record gives the Masoretic reference where it
  differs.
  - The source repository's own 9 November 2026 full review (`corrections/2026-11-09-full-review`) records findings
    that are **not** corrected in these copies: 47 proposed English corrections (6 major), 79 readings paired with
    the wrong Hebrew, and 232 Masoretic verses whose Hebrew is in no reading.
- **Latin–English column.** Captured from the staging Parallel Reader. Each record also carries the Clementine
  Vulgate Latin as displayed on the staging comparison pages. Verse numbers follow the Saints column, and the
  record gives the Vulgate reference where it differs.
  - The source repository's 9 November 2026 full review (`corrections/2026-11-09-full-review`) records 481 proposed
    English corrections (24 major), 61 span findings and 687 Clementine verses with no Latin in the record. They
    are **not** applied in these copies.
  - Each record's `english_origin` field says where its English comes from:

| `english_origin` | Records |
|---|---|
| rendering made for Saints.Bible | 26,334 |
| Douay-Rheims (Challoner), modernised | 4,009 |
| Douay-Rheims (Challoner), verbatim | 2,761 |
| Saints.Bible editorial revision against the Clementine Vulgate (2026-11-09) | 584 |
| rendering made for Saints.Bible (Comparison Library Latin–Greek edition) | 432 |
| Saints.Bible editorial revision from the Clementine Vulgate | 309 |
| no Latin text on the site (verse absent from the Vulgate) | 146 |
