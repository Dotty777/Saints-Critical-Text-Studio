# Does each English verse belong with its source?

At `486dbb8d`, a held-out lexical comparison scored the English of all 92,469 edition-verse pairs against each verse’s adopted source and adjacent English candidates. The English at the same reference outscored both available neighbors (one at chapter boundaries) in 90,934 rows. Direct reading of the original-language text and English confirmed the verse order for all 700 adequately supported directional flags, comprising 230 Greek, 411 Hebrew/Aramaic and 59 Latin. A different result emerged within Greek 2 Maccabees 15:9, where translation of a single verb followed an alternative reading. Commit `dbf95145` corrected the English. The remaining 286 directional preferences and all 549 tied rows also received direct readings. Across the 1,535 flagged or tied rows the source supported the present verse placement in every case. A separate wording inconsistency in Hebrew Exodus concerned the material used for the tabernacle. [Higher-support readings](TRIAGE.md) · [Lower-support readings](low-support-preferences.md) · [Tied readings](ties.md)

## Full-corpus results

| Measure | Greek | Hebrew/Aramaic | Latin | Total |
| --- | ---: | ---: | ---: | ---: |
| Edition-verse pairs scored | 34,304 | 23,213 | 34,952 | 92,469 |
| English at its own reference strictly beat every adjacent candidate | 33,833 | 22,322 | 34,779 | 90,934 |
| Best adjacent candidate tied with the English at its own reference | 184 | 276 | 89 | 549 |
| At least one adjacent candidate scored higher | 287 | 615 | 84 | 986 |
| Rows with at least four supported tokens on each side | 33,347 | 20,583 | 34,025 | 87,955 |
| Own English strictly beat all neighbors in this better-supported set | 33,092 | 20,155 | 33,963 | 87,210 |
| Better-supported rows where a neighbor scored higher | 230 | 411 | 59 | 700 |
| Fewer than four supported tokens on one or both sides | 957 | 2,630 | 927 | 4,514 |
| No supported tokens at all on at least one side | 95 | 114 | 72 | 281 |
| Own English strictly beat a distant English verse in the same book | 34,102 | 22,789 | 34,854 | 91,745 |

A paired control deliberately switches the English of two adjacent verses and asks which ordering has the higher combined score. All 88,949 within-chapter adjacent pairs were compared. Both verses met the four-token threshold in 81,706 pairs. For 81,658 of those, the original order won; 30 tied and 18 favored the switched order. Among the 18, just one pair independently favored the switch in **both** directions. This control measures discrimination between neighboring verses. The count of 18 is a review queue, not an estimate of actual transpositions.

| Better-supported adjacent pair control | Greek | Hebrew/Aramaic | Latin |
| --- | ---: | ---: | ---: |
| Comparable pairs | 31,454 | 18,115 | 32,137 |
| Original order scores higher | 31,431 | 18,091 | 32,136 |
| Equal score | 18 | 11 | 1 |
| Switched order scores higher | 5 | 13 | 0 |

## What the flags actually show

I read the adopted source and current English on both sides of the ten largest one-way preferences in each edition and every better-supported pair with a higher combined score after switching. Three pairs occurred on both lists, leaving 45 distinct pairs. References below are native to the relevant edition.

| Case | What differentiates the two verses |
| --- | --- |
| Greek Acts 27:14–15 | Verse 14 names the storm wind; v. 15 describes the ship yielding to it. Both actions and the named wind remain at their proper references. |
| Greek Sirach 8:12–13 | The advice moves from lending to furnishing surety. The two parallel warnings retain their distinct verbs and consequences. |
| Greek 2 Maccabees 2:27–28 | The banquet illustration in v. 27 gives way to the work of abridgment in v. 28. The unusual reference to lacking strength follows the adopted reading. The printed English note already identifies the alternative reading about taking pains. |
| Hebrew Genesis 6:15–16 | Length, breadth and height belong to v. 15. The opening, side door and three levels belong to v. 16. Shared ark and measurement vocabulary favored the wrong neighbor. |
| Hebrew Leviticus 15:10–11 | The single reciprocal flag repeats the washing prescription. Verse 10 treats touching or carrying an object beneath the man; v. 11 treats the man directly touching someone before rinsing his hands. Each English line retains its own condition. |
| Hebrew Psalm 22:10–11 | The first verse speaks of being drawn out and trusting at the breast; the next of being cast upon God from the womb. The shared parental imagery explains the model’s higher score for the switched pair. |
| Hebrew/Aramaic Daniel 6:7–8 | The first line is the officials’ approach and greeting. The second sets out their proposal and its penalty. Their repeated titles do not indicate a transposition. |
| Latin Exodus 36:19–20 | The narrative shifts from two skin coverings to upright wooden boards. The material and object agree with the native Latin in both verses. |
| Latin Ezra 2:38–39 | Adjacent entries share a list formula, but both the family and its number distinguish the rows. The draft assigns 1,247 to Pashhur and 1,017 to Harim. |

**A limit of the score.** Latin 2 Kings 19:25, independently flagged for its use of “fighting hills,” scores 0.29607 for its own verse, 0.02161 for the preceding verse and 0.02711 for the following one. The shared city and destruction vocabulary identifies the verse. Deciding whether the Latin pictures hills in conflict or fortified cities belonging to warriors requires grammatical and historical evidence. Both interpretations occur in earlier English translations from the Vulgate. The [Latin adjudication](../latin/prior-001-160.md) documents them. The diagnostic also cannot establish divine-name policy, distinguish every negation, choose among manuscript variants or detect a mistranslation shared by an edition.

## Training, testing and reproduction

The [script](check.py) reads the **separate** adopted-language chapter JSON and the English chapter JSON using Git. It joins on book, native chapter and verse number, checks for duplicate or missing verse IDs, and scores the two texts. It never uses the source-text copies inside the English records. No source readings, trained word lists or corpus texts are included in the published output.

For each edition independently, the numbered books are divided into five folds by their position in the Saints canon. Each book is tested once and excluded completely from its fold’s training data. No verse in a test book contributes bilingual counts, frequency thresholds or lexical weights to its own model. Biblical books sometimes contain parallel texts, so a shared tradition can still contribute cross-book evidence.

| Fold | Greek train / test | Hebrew train / test | Latin train / test |
| --- | ---: | ---: | ---: |
| 1 | 25,780 / 8,524 | 16,830 / 6,383 | 26,335 / 8,617 |
| 2 | 27,490 / 6,814 | 19,068 / 4,145 | 27,718 / 7,234 |
| 3 | 28,423 / 5,881 | 19,638 / 3,575 | 29,057 / 5,895 |
| 4 | 27,430 / 6,874 | 18,608 / 4,605 | 27,971 / 6,981 |
| 5 | 28,093 / 6,211 | 18,708 / 4,505 | 28,727 / 6,225 |

The model case-folds tokens and removes combining marks for retrieval. It counts each token once per verse. A token must occur in at least three training verses and no more than a quarter of the training verses. It scores each source and English token combination using their co-occurrence count divided by the geometric mean of their occurrence counts, discounted by the factor `count / (count + 4)`. Each source token retains up to eight associations supported by at least three verses and a score of 0.075 or higher. A source token with at least one retained association and a frequency-eligible English token count toward their respective support thresholds.

The verse score combines best matches from source to English and from English to source, normalized by the number of eligible tokens. All rows receive a score, including zero when one side lacks trained features. Adjacent comparisons stop at native chapter boundaries. The distant control chooses a verse half a book away in the same book’s native ordering. The score does not use word order, lemmatization, accents, pointing or discourse structure. Formulaic passages, names, short verses, and sections written in Aramaic especially benefit from direct reading.

Run with Python 3.10 or later and Git from the repository. Only the Python standard library is required.

```powershell
python docs/review-notes/translation/alignment/check.py
```

The JSON output gives the fold counts, ten strongest one-way flags, reciprocal flags and every above-threshold pair favoring reversed order. The initial 45 distinct pairs and a further 42 priority pairs accounted for 87 directional flags plus one supplemental pair control, with a two-way flag in Hebrew Leviticus 15:10–11. The completion pass checked the other 613 directional flags. The directional and supplemental checks together establish the verse order of 700 distinct neighboring pairs. Separate tables document the completed readings for [286 lower-support preferences](low-support-preferences.md) and [549 ties](ties.md). [Review ledger](reviewed-pairs.tsv) · [Greek and Latin completion cues](greek-latin-dispositions.tsv) · [Hebrew and Aramaic completion cues](hebrew-dispositions.tsv)
