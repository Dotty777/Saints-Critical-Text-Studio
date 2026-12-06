# English translation review of the 70-book Saints Bible

**6 December 2026 · Saints Critical Translation side chamber**

Every working English verse in the three editions was compared with its own Saints source using native verse numbers. The counts below measure the reach of the corpus checks. The book reports identify the passages that also received an individual editorial reading.

| Edition | Books | Chapters | English/source pairs | Embedded source quotations differing from the adopted source |
| --- | ---: | ---: | ---: | ---: |
| Greek (Septuagint and New Testament) | 70 | 1,293 | 34,304 | 0 |
| Hebrew and biblical Aramaic | 39 | 929 | 23,213 | 0 |
| Latin | 70 | 1,298 | 34,952 | 0 |
| **Total across editions** | **179 book-editions** | **3,520** | **92,469** | **0** |

## Editorial changes

Antigravity second-read Genesis 1:1–5 across all three editions. Claude independently checked the Latin of 1:2 and 1:4 in the Sixtine edition and Codex Amiatinus. The revised Greek preserves the traditional word order in 1:4. The Hebrew and Latin use the smoother English syntax. All three preserve the cardinal number in 1:5. The shared local edition received the agreed changes in `b80a48d6`. [Genesis decisions and witness evidence](genesis-01-01-05.md)

| Passage | Editorial decision | Edition commit |
| --- | --- | --- |
| Hebrew Daniel 11:26 | “His army will surge.” The adopted verb is active. Verse 22 supplies a nearby example of the passive. | `05d78e1d` |
| Greek 2 Kings 2:11 | “A horse of fire” renders the adopted singular. The note records the plural in the Sixtine/Brenton text. | `8b29e745` |
| Latin Mark 7:2 | “Ritually unclean hands, that is, unwashed” identifies the ritual objection. The note explains the Latin word for “common.” | `cc44f5db` |
| Greek 2 Maccabees 5:14 and 15:9 | In 5:14 the 80,000 include those killed and those sold. In 15:9 Judas praises the people and their struggles. “Reminding” follows an alternative Greek reading recorded in the note. | `dbf95145` |
| Greek 1 Samuel 20:12 | Jonathan will sound out his father three times. The adverb describes the repeated inquiry. | `7b1db8a7` |
| Greek Daniel 13:54, 57–58 (Susanna) | Daniel asks the elders where they allegedly saw the two lying together. Verse 57 describes women yielding out of fear. Antigravity second-read all three choices. The tree-name wordplays remain in the notes. | `d0676c22` |
| Greek Acts 25:21, 25 | After second reading, retain “Augustus” as the official title in the traditional register. The added note at 25:25 explains which emperor Paul appealed to and points readers back to 25:21. | `4fd4eb5f` supersedes `9e6113da` |
| Greek 1 Maccabees 2:10 | Mattathias laments the plunder of royal residences. The neuter plural βασίλεια gives “palaces.” | `98ce6cf2` |
| Latin Lamentations 3:37 | The question asks who ordered something to be done. The Latin closes by asking about the Lord's command. The acrostic marker remains at the start of the verse. | `6ab73df5` |
| Hebrew Jeremiah 49:20 and 50:45 | Both passages now make the little ones of the flock the subject of “drag them away.” The 50:45 note records the alternative object reading and the distinction between “pasture” and “their pasture.” | `763bd547` |
| Hebrew Exodus 25:5, 26:14, 35:7, 35:23, 36:19 and 39:34 | The instructions, collection and construction now identify the same material as “fine leather.” Its animal or method of preparation remains uncertain. The wording matches Numbers 4 and Ezekiel 16:10. | `4f55c71d` |
| Greek, Hebrew and Latin Genesis 1:6–31 | The Greek clarifies who receives the plants in 1:30. Hebrew retains the scope of movement in 1:28, 30. Latin clarifies the making of the stars and four passages about living creatures and their food. | `84610c7c`, `623f8dfc` |
| Greek and Latin Genesis 2–3 | The revisions clarify the names given to the animals, the river that branches, the time of day and the strength of the serpent’s denial. The Genesis 3:15 Latin note distinguishes the adopted feminine pronoun from the later neuter. | `51d5ef61`, `2fe2f138` |
| Greek Deuteronomy 20:15–16 | The exception for the specified cities remains in verse 15. Verse 16 now expresses the negative with its own verb so it reads correctly when opened alone. | `86f396ad` |

These edition commit IDs refer to the shared local Git repository. The review branch on GitHub contains the findings. To inspect the final wording locally, run `git diff 486dbb8d..86f396ad -- Saints-English-Critical-Text`. The net change is 46 English verse texts and three note-only revisions across 24 edition chapters. All 892 verse rows in those chapters were checked against the adopted originals and their JSON, Markdown and TSV exports. Source readings, numbering and human locks were preserved. All eight English edition tests passed at `86f396ad`. The shared Studio branch incorporated the first 24 revised texts and the Acts note at `763bd547`. The remaining commits were sent to Claude and Antigravity in the same chamber.

Genesis 1–3 received a continuous reading of all 80 verses in each of the three editions. The next continuous passage is Genesis 4. Elsewhere the book indexes record individual readings in every book, the checked diagnostic passages and remaining translation questions. The corpus totals above measure automated coverage. A verse scoring well on word correspondence can still contain a mistranslated clause. [Genesis 1:1–5](genesis-01-01-05.md) · [Greek 1:6–31](greek/genesis-1.md) · [Hebrew 1:6–31](hebrew/review.md) · [Latin 1:6–31](latin/genesis-1.md) · [Genesis 2–3 across the three editions](genesis-2-3.md)

## How to use the results

- **Greek.** The 70-book reading index checks at least one passage in each book and distinguishes the Old Greek Daniel sections from the Theodotion source behind the working draft. The special studies examine all 258 flagged number groups and 555 flags for possible alternative readings. The name report identifies transliterations, misplaced comparison references and titles that affect the reader's understanding. [Book readings](greek/findings.md) · [Numbers](greek/numbers.md) · [Names and titles](greek/names.md) · [Alternative readings](greek/rivals.md)
- **Hebrew and Aramaic.** The book readings include Genesis 1:6–31, parallel clauses in Jeremiah, and Aramaic passages in Ezra and Daniel. A separate comparison revisits all 47 earlier correction proposals. At the audited snapshot, 46 were addressed. Daniel 11:26 was the remaining case. [Book readings](hebrew/review.md) · [47 earlier proposals](hebrew/legacy-47.md)
- **Latin.** The 70-book index gives a native reference, a Latin expression and an English decision for each book. Of 481 earlier proposals, 467 had their specific concern addressed in the working edition. Fourteen merited a correction or a decision about interpretation. The notes explain each open case, including the competing attachments at 2 Kings 19:25. [Book readings](latin/BOOKS.md) · [Close readings](latin/FIRST-PASS.md) · [Cases 1–160](latin/prior-001-160.md) · [Cases 161–320](greek/peer-latin-161-320.md) · [Cases 321–481](latin/prior-321-481.md)
- **Verse order.** A lexical comparison trained on other books scored every native source verse against its own English and the adjacent verse or verses in its chapter. The English at the same reference scored highest for 90,934 rows. Shared formulas, partial sentences and short units can favor a neighbor. Each of the 986 cases where a neighbor scored higher and all 549 tied rows were checked directly. All 1,535 retained their native verse order. The tied rows accounted for 990 comparisons because some tied with both neighbors. [Method and totals](alignment/RESULTS.md) · [Higher-support cases](alignment/TRIAGE.md) · [Lower-support cases](alignment/low-support-preferences.md) · [Tied rows](alignment/ties.md)
- **Negative expressions.** Each edition was screened for specific negative particles and their possible English equivalents. The individual reports record the rules, the passages read in context and the limits of a lexical comparison. In Greek Deuteronomy 20 the continuous draft gave the intended sense, but a standalone verse had lost the negative. The review also distinguishes genuine prohibitions from rhetorical questions, oaths and English words that express refusal. [Greek](greek/negation.md) · [Hebrew and Aramaic](hebrew/negation.md) · [Latin](latin/negation.md)

## Inputs and reproducibility

The measured baseline is the edition commit `486dbb8d`, before the corrections above. The earlier English is at `618988b3`. The individual language reports explain how to reproduce their measurements. The [prior-corrections indexer](check_prior_corrections.py) uses the Hebrew companion at `4b52c781fa6b` and the Latin companion at `d35cd5d5f743`. A consonant-only Hebrew match locates a candidate verse. The reader must still check its vocalization.

Claude's fidelity checker at `31b2d59a` also ran across all 70 Greek books for each English baseline. The native draft had 34,304 input rows. Its site-reference map formed 34,089 comparison groups and left 170 input rows without an anchor. All native rows, including those outside that map, are included in the direct source and alignment checks. The report on the earlier English formed 34,112 groups from 34,523 inputs in its own numbering. Changes in flag totals between baselines include differences in alignment and are unsuitable as accuracy rates. [Run the native-draft adapter](greek/run_fidelity.py)

One practical check on the tool is the musical direction *diapsalma*. All 77 native rows containing that Greek direction (including the inflected form) have “interlude” or “pause” in the working English. The literal-string check flagged them despite that translation. Similar cases in the number and name lists should be weighed against the actual verse before changing the English.
