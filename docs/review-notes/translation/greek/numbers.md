# Greek numerical fidelity across the 70-book edition

**Three wording changes and one interpretive note emerged from 258 flagged groups.** One change restores the distinction between three occasions and the third day. A second preserves the adopted singular at a documented variant. The third assigns the right outcome to the people counted. All three use the Greek text at `486dbb8d98c5f34605dde0dee64b719dd806009e`.

## Decisions

| Current Greek verse | Proposed action | Source evidence |
| --- | --- | --- |
| **1 Samuel 20:12** | Render Jonathan’s promise as **“I will question my father three times as opportunity allows.”** The draft currently places the inquiry on the third day. | In ἀνακρινῶ τὸν πατέρα μου … τρισσῶς the adverb expresses repeated inquiry. Both the open Swete transcription and Sixtine/Brenton have τρισσῶς. The separate Hebrew text has the temporal expression מחר השלשית, which explains the attraction of a calendar reading. The contrast between readings is demonstrable, while the route by which the draft acquired its wording is unknown. [Adopted Greek](https://github.com/Dotty777/Saints-Critical-Text-Studio/blob/486dbb8d98c5f34605dde0dee64b719dd806009e/Saints-Greek-Critical-Text/02_Judgement/09_1_Samuel/09_1_Samuel_20_Critical_Text.json) · [Public-domain Brenton, 20:12 and marginal note at 20:19](https://ebible.org/pdf/eng-Brenton/eng-Brenton_book.pdf#page=308) |
| **2 Kings 2:11** | Render the second element of the apparition as **“a horse of fire.”** Add the plural alternative to a note. Retain the separation of the two men. | The adopted ἵππος is nominative singular. The chapter’s apparatus records plural ἵπποι in open Sixtine/Brenton and singular in the Swete tradition. The draft follows the plural. The machine’s flag on the same verse concerned ἀμφοτέρων, which correctly counts Elijah and Elisha. [Adopted Greek and apparatus](https://github.com/Dotty777/Saints-Critical-Text-Studio/blob/486dbb8d98c5f34605dde0dee64b719dd806009e/Saints-Greek-Critical-Text/02_Judgement/12_2_Kings/12_2_Kings_02_Critical_Text.json) |
| **2 Maccabees 5:14** | Prefer **“Eighty thousand in all came to ruin over the three days.”** Then identify forty thousand killed and at least as many sold. | ὀκτὼ … μυριάδες gives the overall loss of 80,000. τέσσαρες carries forward “myriads,” giving 40,000 killed. The final ἐπράθησαν identifies people sold, with οὐχ ἧττον setting a lower bound relative to those killed. The draft’s verb for the total suggests all 80,000 died. The figures themselves are correct. [Adopted Greek](https://github.com/Dotty777/Saints-Critical-Text-Studio/blob/486dbb8d98c5f34605dde0dee64b719dd806009e/Saints-Greek-Critical-Text/02_Judgement/19_2_Maccabees/19_2_Maccabees_05_Critical_Text.json) |
| **1 Samuel 20:19** | Ask the second reader to judge whether to keep the three-day interpretation with a note or to use **“do this three times, and keep watch.”** | The verb τρισσεύσεις marks a threefold action. Neither the action of staying nor the noun “days” is expressed in this clause. At 20:20 the same verb describes Jonathan shooting three times. The narrative can motivate a temporal interpretation at 20:19, and Brenton gives the three-day interpretation in the text with the literal verb in the margin. The specific action at 20:19 is less certain than the count at 20:12. [Adopted Greek](https://github.com/Dotty777/Saints-Critical-Text-Studio/blob/486dbb8d98c5f34605dde0dee64b719dd806009e/Saints-Greek-Critical-Text/02_Judgement/09_1_Samuel/09_1_Samuel_20_Critical_Text.json) · [Public-domain Brenton](https://ebible.org/pdf/eng-Brenton/eng-Brenton_book.pdf#page=308) |

## Disposition of all 258 groups

| Disposition | Groups | What was checked |
| --- | ---: | --- |
| Wording change | 3 | The three bold proposals above concern repetition, grammatical number, and the scope of a total. |
| Interpretive note or second reading | 1 | 1 Samuel 20:19. |
| Comparison paired different passages | 14 | Exodus 39 has three affected groups, Leviticus 8 four, Deuteronomy 29 two and Sirach five. Comparison against each English row’s native Greek removes the mismatch. For example, Exodus 39:6 has 1,775 shekels on both sides. Sirach 32:11 has a sevenfold return and 35:7 has the instruction about speaking twice. |
| No numerical change justified | 240 | These include Greek numeric letters and compounds, English idioms, named feasts, the division of large numerals and punctuation between separate quantities. |
| **Total** | **258** | **257 groups had been marked aligned and one uncertain. Fourteen proved to have a grouping or reference problem on inspection.** |

Several apparently large discrepancies disappear on reading the Greek. Genesis 7:11 gives the six-hundredth year. The parser added six to one hundred. In Numbers 7:13 and eleven parallel offerings it joined the weight of **130** to the **one** bowl that followed. At Nehemiah 7:29 the parser dropped the final εἷς, giving 720 where the Greek and current English both give 721. At 1 Maccabees 1:54 the adopted year is 45, even though neighboring chronological formulas name the hundreds. Supplying a century here would change the adopted wording.

The same principles cover less obvious cases. At 2 Maccabees 5:27 Judas himself is about the tenth member, so nine companions preserves the count. At 2 Peter 2:5 Noah is the eighth among those preserved, so the seven companions in English are correct. Two myriads of myriads in Revelation 9:16 gives 200 million. Keep those readings. The scope of this review is the reported flags. It does not establish completeness for numerals the checker missed entirely.

## Coverage and reproduction

The 70 deep book reports in the local working run were searched for `findings[].kind == "number_mismatch"`. There were 187 English-only, 44 Greek-only and 27 two-sided signals, spread across 45 books. Twenty-five books had zero number flags. The 258 groups contained 259 English labels because one Leviticus finding covered two rows. For all 259, the working English string matched the native English chapter at `486dbb8d`, and the embedded Greek matched the independent Greek chapter at the same ref. Each indicated number was checked in context. The book reports were used to identify candidates. The evidence for the decisions above comes from the adopted public Greek and the open editions cited.

The table uses **native chapter English labels** to let a reader find each verse and its Greek in the current edition. Verse numbers following the same colon belong to the same chapter. The group count for Leviticus includes the combined finding once.

| Book | Flagged groups | Native references |
| --- | ---: | --- |
| Genesis | 7 | 7:11 · 26:12 · 31:2,5 · 41:34 · 45:22 · 47:26 |
| Exodus | 7 | 26:5 · 28:17 · 29:40 · 36:17 · 39:5,6,7 |
| Leviticus | 16 | 5:16,24 · 8:20,21,22,24,25 · 19:10 · 22:14 · 27:3,7,13,15,19,27,30,31 |
| Numbers | 26 | 2:16,31 · 5:7,15 · 7:13,19,25,31,37,43,49,55,61,67,73,79 · 11:31 · 26:31,47 · 28:21,29 · 29:4,10,13,15 · 33:38 |
| Deuteronomy | 5 | 1:3 · 17:18 · 19:3 · 29:4,5 |
| Joshua | 4 | 4:13,18 · 14:10 · 15:32 |
| Judges | 4 | 6:25 · 9:34 · 14:10 · 19:2 |
| Ruth | 2 | 1:19 · 2:11 |
| 1 Samuel | 13 | 1:21 · 4:7 · 9:20 · 10:11 · 14:21 · 19:7 · 20:12,19,20 · 23:18 · 26:8 · 29:2 · 30:13 |
| 2 Samuel | 6 | 3:17 · 5:2 · 13:23 · 16:19 · 18:4 · 20:10 |
| 1 Kings | 9 | 3:18 · 6:1 · 7:38,42,47 · 16:23 · 18:34,43 · 21:20 |
| 2 Kings | 12 | 2:6,7,8,11 · 5:14 · 7:16,18 · 11:10 · 13:5 · 15:8 · 23:4 · 25:18 |
| 1 Chronicles | 12 | 6:45,47 · 11:2,23 · 16:5 · 21:5 · 24:17 · 25:28 · 26:11,31 · 28:1 · 29:7 |
| 2 Chronicles | 5 | 31:12,16 · 34:1 · 35:24 · 36:11 |
| Ezra | 2 | 2:26,58 |
| Nehemiah | 12 | 7:26,27,29,30,37,41 · 10:38,39 · 12:44 · 13:5,12,21 |
| Esther | 4 | 1:7 · 4:8 · 8:12 · 9:19 |
| 1 Maccabees | 12 | 1:20,54 · 2:70 · 3:37,49 · 4:52 · 6:16 · 9:4,44 · 10:31 · 11:35,47 |
| 2 Maccabees | 33 | 4:23 · 5:14,24,27 · 6:11,24 · 8:9,21,30,34 · 10:3,17,20,23,31 · 11:21,30,33,38 · 12:20,23,26,28,32,38 · 13:1,2,22 · 14:1,4 · 15:3,4,27 |
| Job | 1 | 1:17 |
| Psalms | 1 | 67:18 |
| Proverbs | 2 | 22:20 · 24:16 |
| Ecclesiastes | 1 | 4:12 |
| Wisdom of Solomon | 3 | 7:2 · 12:22 · 18:24 |
| Sirach | 9 | 1:1 · 32:7,11 · 35:7,8 · 36:15 · 42:24 · 47:21 · 50:21 |
| Isaiah | 2 | 6:13 · 15:5 |
| Jeremiah | 1 | 52:24 |
| Ezekiel | 10 | 16:30 · 23:15 · 39:12,14 · 40:10 · 41:24 · 42:3 · 45:2 · 48:16,20 |
| Daniel | 3 | 1:20 · 4:29 · 9:27 |
| Amos | 1 | 5:25 |
| Haggai | 1 | 2:1 |
| Zechariah | 1 | 8:19 |
| Matthew | 2 | 2:16 · 24:51 |
| Luke | 2 | 12:6,46 |
| John | 2 | 4:35 · 11:39 |
| Acts | 12 | 2:1 · 7:23 · 13:18 · 19:19 · 20:9,16,31 · 24:27 · 26:7 · 27:41 · 28:13,30 |
| 1 Corinthians | 1 | 16:8 |
| 2 Corinthians | 1 | 12:2 |
| Galatians | 1 | 2:1 |
| Philippians | 2 | 3:5 · 4:16 |
| 1 Timothy | 1 | 2:5 |
| Hebrews | 3 | 7:8,9 · 11:37 |
| 2 Peter | 1 | 2:5 |
| Jude | 1 | 1:5 |
| Revelation | 2 | 5:11 · 9:16 |
