# Gemini Critical Text Studio

**Offline-capable desktop app and witness gatekeeper for building open-source critical texts of the Bible in Greek, Hebrew and Latin.**

Licensed under the [MIT License](LICENSE).

---

## What it does

1. **Gatekeeps witnesses.** Every source file is checked before it may vote: licence (NonCommercial / NoDerivatives / protected editions are quarantined), script purity and encoding damage (corrupt files are disregarded), and duplication (a copy of an admitted witness is disregarded or down-weighted).
2. **Aligns verse numbering by content.** Editions number chapters differently (Swete vs. Brenton in Joel and Malachi, the Vulgate vs. Saints.Bible numbering, the Septuagint tribe order in Numbers 1…). Each witness is re-aligned to the language's numbering anchor by comparing wording across the current and neighbouring chapters, so a verse is never collated against a different verse. Every re-alignment is listed in the chapter's output.
3. **Collates word by word** and sorts each difference into:
   - **orthographic noise** — spelling conventions (movable ν, itacism, elision κατὰ/κατʼ, doubled ρ/π/κ/σ and Ἰωάννης — but not λλ, which separates tenses such as βάλλειν/βαλεῖν — u/v, plene/defective Hebrew spelling, qamats qaṭan, divine-name pointing; an iota subscript difference such as γῆ/γῇ is a case difference and stays in the apparatus), nomina sacra (`ιυ̅` = Ἰησοῦ), letter-numerals (`ιδʹ` = δεκατέσσαρες), punctuation, and differences between two digital copies of one printed edition. These never change the wording and are kept in a "Disregarded Surface Noise" log with the reason;
   - **substantive variants** — which go to the critical apparatus.
4. **Adjudicates** each variant by weighted vote of independent edition families (two digital copies of one edition count once), with a small lectio-brevior bonus for omissions supported by Vaticanus, Sinaiticus or Amiatinus. A whole verse that weightier witnesses lack (e.g. Mark 16:9–20, John 7:53–8:11) is printed in `⟦ ⟧` with a verse-level apparatus entry — never silently deleted. Printed NT editions that simply skip a verse number (SBLGNT has no Matt 17:21) count as lacking it; a verse found in one NT text stream only (RP/TR's Acts 19:41, Rom 14:24–26) is bracketed with low confidence and its duplicate elsewhere is named.
   Two safety nets work on the whole verse after the word-by-word vote, because the aligner can put one phrase at two places:
   - **word conservation** (Greek NT) — a word that witnesses with most of the weight contain, but whose support was split between two positions so that it lost at both (Matt 20:30 κύριε, Matt 22:43 κύριον, John 14:16 ᾖ), is printed once at the better-supported position. Words are compared by a spelling-tolerant key (ἐπίσταται = ἐφίσταται), a forced reading may only add words that are themselves missing, a position backed by a single witness is used only when the word is near-certain, and a word that witnesses really lacking it outvoted is left alone;
   - **duplicate removal** (all languages) — a content word printed more often than any witness has it (a transposed phrase adopted at both places) is removed again; units decided by an OCR repair are never reopened;
   - **omission credit follows the words** (Greek NT) — a witness whose copy of the "omitted" words sits in a neighbouring unit where its reading loses is not counted as omitting them (Mark 3:14 and Luke 22:31 in Sinaiticus); a witness that merely transposed the words keeps its vote.
   Spelling variants of one reading (γινώσκομεν / B's γεινωσκομεν) are pooled before the vote.
   **Versification repairs** before collation: a witness verse that runs across the anchor's verse division is re-divided there (Swete's Gen 3:1 = Brenton's 2:25 + 3:1, MAM's Num 26:1 = WLC's 25:19 + 26:1, Swete's Ezra 6:19 = Brenton's 6:19 + 6:20, Swete's 2 Sam 11:27 running into 12:1); a witness verse left without a partner whose words the anchor prints in the neighbouring verse is folded into it (Swete's Joshua 9:3–8 = Brenton's 9:2, RP's 2 Cor 13:13 = SBLGNT's 13:12b, Swete's Prov 24:24–37 = Brenton's 24:22); an over-long witness verse whose extra words the anchor prints elsewhere is trimmed (Swete's Sir 30:24); leftovers whose words are printed under another number are left out and logged (stale Swete Clean verses, MAM's 1 Sam 23:29 = 24:1). The anchor edition's verses are never dropped. Where Swete's digitisation lost words at a chapter break (the chapter numeral stood there: Gen 9:1, 27:46, Exod 5:23, 6:1), its silence at that edge casts no vote, unless the words turn up in its neighbouring verse. Every witness verse that finds no place is logged.
   **Confidence** is a calibrated probability per unit (softmax over pooled, family-deduplicated support, with the Byzantine–TR dependence and singular readings of 01/03 discounted; fitted on the Greek NT with a whole witness stream held out). A verse's confidence is the product of its units' confidences, so it reads as "the chance that the whole verse is right". Outside the Greek NT the same formula is used but is labelled uncalibrated.
5. **Lets a human decide.** Any verse can be edited and locked; locked verses survive re-collation. "Adopt variant" swaps exactly the lemma's words by position.
6. **Exports** each chapter as Markdown (four-section edition), JSON (full collation and provenance) and TSV (for translation pipelines) into `Gemini-{Greek,Hebrew,Latin}-Critical-Text/<division>/<book>/`.

### Witnesses on disk (as registered by default)

| Language | Admitted | Notes |
| :--- | :--- | :--- |
| Greek OT | Swete (= First1KGreek tlg0527, one edition; Swete Clean weighted just below First1KGreek, which supplies the spelling), Brenton/Sixtine | Only two independent families, so Swete's OCR slips are caught with a corpus-frequency check (see below). Daniel uses Theodotion. In Isaiah, Swete Clean's file is really Ottley's Codex A and is left out; in Sirach, First1KGreek is read from Swete's file, not Hart's minuscule 248. A Swete-vs-Brenton split is labelled a policy decision (two prints of Vaticanus), not independent evidence. |
| Greek NT | SRGNT, SBLGNT, BHP, Nestle 1904, Robinson–Pierpont 2018, KJTR, Codex Sinaiticus (01), Codex Vaticanus (03) | CNTR manuscript markup (corrections, lacunae, nomina sacra, numerals) is decoded; "verse absent" lines count as omission votes. |
| Hebrew | MAM (Aleppo tradition), WLC (Leningrad) | A ketiv is printed in parentheses before its qere, as MAM does: `(הוצא) הַיְצֵ֣א`. Pointing conventions (a dagesh or shewa one edition leaves out, hataf vs full vowel, holem placement, bare ketiv vs pointed form) are logged as conventions; vowel-quality differences (אַל/אֶל), shewa against a full vowel (שְׁמַע/שָׁמַע), a suffix mappiq and shin/sin swaps stay in the apparatus. MAM's deliberate absence of WLC's Joshua 21:36–37 is recorded (the verses are bracketed). |
| Latin | Clementine (USFX) + Saints.Bible Latin column (one edition), Codex Amiatinus (Genesis only) | Amiatinus is read as the manuscript stands; its `#c/#r/#s` source tags name printed editions (Clementine 1906, Rome, Stuttgart) and are never substituted into its text. Words the transcription supplies (scribal omissions, letters added inside a word) cast no vote. Adopted Amiatinus readings are re-spelt in the Clementine orthography (inluminent → illuminent, uobis → vobis); b/u interchanges (corbum/corvum) are logged with a tense warning. Each Amiatinus-vs-Clementine unit is labelled a policy decision (one manuscript against one edition). |

Quarantined by default: Rahlfs 1935 suite, Pickering f35 (CC BY-NC-ND), the Codex Sinaiticus Project XML (CC BY-NC-SA); disregarded: the eBible Leningrad USFX (glued words).

### Corpus-frequency safeguard (Greek)

Where the two Greek OT families disagree by one or two letters and the winning form occurs almost nowhere in the whole Greek corpus while the other form is common (e.g. Swete's OCR `Γαντοκράτωρ` vs `παντοκράτωρ`, `νεαυίσκοι` vs `νεανίσκοι`), the common form is adopted and the decision is logged as a probable transcription error. Accent forms found almost nowhere else (`τοὺ` for `τοῦ`) are corrected the same way. The lexicon is cached in `data/lexicon_greek.json` and rebuilt when witnesses change.

Counts alone never decide: a genuine rare reading of Codex B occurs once in the corpus, just like a garbled word, so a repair also needs a change OCR actually makes — a visually confusable letter (ρ/π, ο/α, ν/υ, γ/λ…), one letter dropped or added, or two letters swapped — and is refused when another common word is an equally good reading of the damaged letter. Preverb changes, itacism, movable ν, doubled consonants and elided forms are never "repaired". Tokens with punctuation, '/' or '(??)' inside them are broken tokens; Latin look-alike letters are read as Greek when that gives an attested word (’Aχεικὰμ → Ἀχεικὰμ, keeping B's spelling), footnote digits are removed (θρό9νου → θρόνου), and stray sigla ('B', 'ABBREV') are dropped.

Two grammar checks catch OCR slips that make another common form, where counts cannot decide: a word that differs from the other edition only by a lost iota subscript right after ἐν, σύν, τῇ or τῷ, or right after a dative with the same ending and no punctuation between (`ἐν τῆ γῆ`, `τῇ ἡμέρα τῇ ἕκτη`, `ἐν ὅλῃ γῆ` → the dative; never a capitalised name such as the indeclinable Φαραώ), and Swete's υ-for-ν slip making a genitive right after the accusative article τόν/τό (`τὸν οἶκου` → `οἶκον`; genitive pronouns such as `τὸν αὐτοῦ` are left alone). Both apply only when the damaged reading is one edition family's and are logged with the reason.

### AI brains (`studio/brains/`)

- `offline_philological` *(default)* — the deterministic engine described above; no network.
- `textual_analysis` — **Textual Analysis Brain** (written by Claude for the Studio; offline). Everything the deterministic engine does, plus the internal-evidence reasoning of a textual critic, written into the apparatus for every unit:
  - *eye-skip* (Greek NT) — an omission explicable by homoeoteleuton, homoeoarcton or haplography between longer words (e.g. the Byzantine omission in 1 John 2:23 between the two "τὸν πατέρα ἔχει") gets no shorter-reading credit, unless B and א both omit; a skip between short words (καί/τό) is noted only; additions repeating adjacent words are dittography;
  - *harmonisation* (Greek NT) — a reading reproducing the wording of another passage is noted with that passage (Matthew 1:25 → Luke 2:7, Mark 1:14 → Matthew 4:23, Colossians 1:14 → Ephesians 1:7), using a word-trigram index of the corpus. Only an addition of real words counts against a reading; for substitutions the note is neutral. Spelling conventions (ἕνεκα/ἕνεκεν, -ατε/-ετε), closing formulae and the same sentence under a neighbouring verse number are never called harmonisations. A verse missing from two or more witnesses that reproduces another passage (Matt 18:11 = Luke 19:10) gets a whole-verse note;
  - *variant types* — omission/addition, transposition, substitution, inflection or spelling (same stem), proper-name spelling, conflation, sacred-name additions (called a "pious expansion" only when B and א lack the name and at least two families omit it), liturgical ἀμήν (neutral after a doxology);
  - *independent evidence* — which text streams (early manuscripts, modern editions, Byzantine; Swete vs Brenton; Aleppo vs Leningrad; Amiatinus vs Clementine) support each reading;
  - *review flags* — a verse is marked ⚑ when the vote is close and internal evidence points the other way, when a whole verse is bracketed, or when the optional Claude review disagrees.
  Neighbouring words that divide the witnesses the same way are presented as one variation unit (an omitted clause is one entry, a word-order change is one transposition).
  **Optional Claude review** (off by default; needs the Offline Lock off, `pip install anthropic` and an Anthropic key or `ant auth login`): sends each contested verse to `claude-opus-5-5` (effort `high`, JSON-schema output, cached system prompt, server-side refusal fallback). Claude can only point at a reading the witnesses attest — it never writes text — and its opinion is recorded beside the deterministic decision; a disagreement flags the verse for review instead of changing it.
- `local_ollama` — a local model at `127.0.0.1` / `localhost` only.
- `cloud_gemini` — Gemini via the Interactions API and `gemini-decision-1` (Decisions API); only when the Strict Offline Lock is off and an API key is set. Untested here (no key configured).

Safeguards for both model brains: a model may make a gatekeeper verdict **stricter** but never admit a witness the deterministic checks rejected; a model's proposed verse text is accepted **only if every word is attested by a witness** (otherwise the deterministic text is kept and the rejection is noted); whole-verse presence/absence is never delegated to a model; failures are written into the rationale instead of being swallowed.

The **Strict Offline Lock** is an application-level guard: while it is on, the cloud brain and Google Drive sync refuse to run. It does not firewall other software.

---

## Quick start

```powershell
python app.py                      # desktop app (or double-click Launch-Critical-Text-Studio.vbs)
python cli.py status               # list witnesses and gatekeeper statuses
python cli.py collate --lang greek --book matthew --chapters 1-5
python cli.py collate --lang hebrew --book genesis --chapters all
python cli.py gatekeep --lang greek --siglum "P46" --title "Chester Beatty Pauline Papyrus" --scope NT --license "CC BY-SA 4.0" --file path\to\p46.txt
python -m unittest discover -s tests -v
```

Python 3.11+ and the standard library only (`pymupdf` optional for PDF witnesses, `google-genai` optional for the cloud brain, `anthropic` optional for the Claude review).

### Paths

The Studio locates everything relative to its own folder: research corpora in the parent folder (`Saints-*-Research-Texts`, `Latin-Translation`) and outputs in `Gemini-*-Critical-Text` beside it. Override with environment variables:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `CTS_REPO_ROOT` | parent of the Studio folder | where the research corpora live |
| `CTS_OUTPUT_ROOT` | same as `CTS_REPO_ROOT` | where the three critical-text folders are written |
| `CTS_DATA_DIR` | `<Studio>/data` | `studio.db`, settings, API key, lexicon cache, user witnesses |

The test suite sets `CTS_OUTPUT_ROOT` and `CTS_DATA_DIR` to a temporary folder, so running it never touches your real database or critical-text folders.

---

## Versification

- **Greek:** Septuagint numbering as in Brenton/eBible (the Saints.Bible numbering) for the OT; standard NT numbering (anchor: SBLGNT).
- **Hebrew:** Masoretic numbering. Psalms 10–147 therefore carry MT numbers, one higher than the Greek and Latin files for the same psalm.
- **Latin:** Saints.Bible numbering (anchor: the Saints Latin column). The Clementine USFX is re-aligned to it by content. Where the Saints column pads a verse number with a copy of another verse (same card id: Gen 5:32 = 5:31, 49:32 = 49:30, 50:23 = 50:22), the copy is ignored; the Vulgate has no separate verse there, so that number is absent from the Latin critical text rather than printed twice.
- **Sirach:** chapters 30–36 stand in a different order in Swete and in Brenton, so Sirach verses are re-aligned from up to six chapters away (one chapter elsewhere).

---

## Repository layout

```text
Gemini-Critical-Text-Studio/
├── app.py                  # Tk desktop GUI
├── cli.py                  # headless CLI
├── studio/
│   ├── catalog.py          # 70-book canon, paths, versification anchors, edition families
│   ├── db.py               # SQLite store and built-in witness catalogue (refreshed on upgrade; human overrides kept)
│   ├── parsers.py          # witness readers (Swete, First1K TEI, USFM, CNTR, SBLGNT, Nestle, RP, WLC, MAM, USFX, Saints JSON, Amiatinus TEI, uploads)
│   ├── collator.py         # word alignment, comparison keys, orthographic rules, verse re-alignment
│   ├── lexicon.py          # corpus word frequencies for the Greek OCR safeguard
│   ├── engine.py           # orchestration: load → re-align → collate → adjudicate → persist → export
│   ├── exporter.py         # Markdown / JSON / TSV (+ optional gdrive CLI sync)
│   └── brains/             # offline, local-LLM and cloud adjudicators
└── tests/test_studio.py    # offline unit and corpus regression tests (sandboxed)
```
