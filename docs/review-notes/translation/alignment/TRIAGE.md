# Triage of 700 neighboring-verse preferences

All 700 better-supported edition rows for which an adjacent English verse scored higher are in the [reference-only worklist](worklist.tsv). Each row gives the native reference, preferred neighbor, original and competing scores, score difference, reverse comparison, lexical support counts and triage group. Its final column records whether the verse order was checked directly. The file contains no biblical text.

Direct comparison of the adopted source and English confirmed the published verse order for all 700 directional flags. The initial priority readings covered 25 Greek, 52 Hebrew/Aramaic and 10 Latin flags. The completion readings covered the remaining 205 Greek, 359 Hebrew/Aramaic and 49 Latin flags. Each completion row gives a distinguishing cue for both references. [Greek and Latin readings](greek-latin-dispositions.tsv) · [Hebrew and Aramaic readings](hebrew-dispositions.tsv)

The 700 directional flags represent 699 distinct neighboring pairs because both directions flagged Hebrew Leviticus 15:10–11. The paired-order control also selected Greek 2 Maccabees 2:30–31, which lies outside the directional set. The full review therefore comprises 700 distinct pairs. The [review ledger](reviewed-pairs.tsv) preserves each direction and labels the supplemental control separately.

### English correction identified during reading

**Greek-English 2 Maccabees 15:9.** At `486dbb8d`, the English described Judas reminding the men of their struggles. The reminder reading occurs in the Sixtine text printed by Brenton. The adopted Swete reading describes Judas praising the men and their struggles. Commit `dbf95145` incorporated the praise reading into the English and added a translator’s note identifying the Sixtine alternative. The diagnostic flagged v. 10 against v. 9. The verse order was already correct.

**Greek-English 2 Kings 25:12–13.** The English keeps the Greek transliterations for an agricultural occupation and for temple fittings. A reader’s note could explain the corresponding Hebrew terms. NETS likewise retains transliterations and glosses the Hebrew parallels in notes d–e on p. 340. [NETS, 4 Reigns](https://ccat.sas.upenn.edu/nets/edition/12-4reigns-nets.pdf#page=21)

## Results by diagnostic group

| First applicable rule | Greek | Hebrew/Aramaic | Latin | Order confirmed |
| --- | ---: | ---: | ---: | ---: |
| Consecutive preferences in the same direction | 4 | 10 | 0 | 14 |
| Reversed pair has higher combined score, outside those runs | 3 | 12 | 0 | 15 |
| Shared source and English vocabulary | 64 | 70 | 22 | 156 |
| Possible sentence continuation across the boundary | 33 | 18 | 3 | 54 |
| Four or five supported tokens on at least one side | 23 | 123 | 10 | 156 |
| Remaining single-neighbor preferences | 103 | 178 | 24 | 305 |
| **Total** | **230** | **411** | **59** | **700** |

These categories prioritize inspection. They describe measurable features, not inferred causes. The shared-vocabulary rule requires at least 40% of the smaller verse's distinct words to occur in its neighbor in **each** language. The sentence-boundary rule detects a lower-case start or preceding open punctuation; it can also identify the introduction of direct speech. The run rule requires successive native rows from the same chapter to favor the same one-verse direction. The earlier [alignment report](RESULTS.md) counts all 18 better-supported pairs whose switched order wins. Three of these are not separate primary-group rows, owing to category precedence or a different best neighbor.

The initial 45 readings included the ten highest single-verse score preferences in each edition and all 18 pairs that favored switched order in total. A further 42 distinct pairs met one of three criteria for priority reading: a same-direction run of two or more, a gain of at least 0.05, or an original score of 0.02 or less with a gain of at least 0.035. The completion pass then checked every other directional flag that met the four-token threshold. Another [286 lower-support preferences](low-support-preferences.md) and [549 tied rows](ties.md) are documented individually in their own completed tables.

All seven same-direction runs consisted of two flagged source rows apiece. They reduce to the following native passages when the neighboring candidates are included.

| Edition and passage | How the direct reading distinguishes the verses |
| --- | --- |
| Greek Leviticus 11:5–7 | The animal changes from hare to rock badger to pig. The recurring purity formula stays with the respective animal. |
| Greek 2 Maccabees 4:40–42 | Lysimachus arms his men, the crowd seizes projectiles, then the attack ends in casualties. The English preserves that order of events. |
| Hebrew Psalms 5:2–4 | The petitions progress from the speaker’s words to the cry addressed to his king, then to the repeated morning setting. |
| Hebrew Psalms 102:1–3 | The title describing a prayer is followed by the request to be heard and then the plea for an answer in distress. |
| Hebrew Psalms 102:19–21 | The record for a later generation precedes the Lord looking down and then hearing the prisoner's groaning. |
| Hebrew Leviticus 11:4–6 | The named animals are camel, rock hyrax, and hare, in this order. Greek uses a different order at vv. 5–6; each English edition follows its own source. |
| Hebrew 1 Chronicles 25:21–23 | The fourteenth, fifteenth and sixteenth lots retain their corresponding names even though all three families number twelve. |

### Reproduce

From this repository run the [standard-library scanner](check.py). It reads the pinned Git blobs, assigns the groups and joins the ledger by edition, source reference and preferred neighbor, preserving the direction. It checks that the reviewed directional keys match the generated flags for the selected editions. The numerical support and ranking definitions are in the [alignment report](RESULTS.md).

```powershell
python docs/review-notes/translation/alignment/check.py --worklist docs/review-notes/translation/alignment/worklist.tsv
```
