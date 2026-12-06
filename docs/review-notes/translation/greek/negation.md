# Negation in the Greek-English edition

**No reversal of meaning was established in the 263 cases examined.** At Deuteronomy 20:15–16 the continuous English preserves a prohibition, but the verse break puts the sole English “not” in v. 15. A reader opening v. 16 alone encounters an apparently affirmative command. Putting an explicit negative with its verb would improve the translation for verse-by-verse reading.

**Correction verified at `86f396ad`.** In Deuteronomy 20:15, “excluding the cities of these nations” distinguishes those cities from the distant ones. The relative clause continues into v. 16, but its main clause now contains “nothing”, which independently conveys οὐ with the verb. Verse 17 continues the contrast. All 20 chapter rows match the adopted Greek, the JSON and TSV, and both Markdown verse presentations. The four translator notes agree across formats. All source and English human-lock flags are false and unchanged. The counts below preserve the pre-correction baseline.

## Scope

At local edition revision `2fe2f1385eb8ae7d2eaa1427d0001421fd6212f0`, I compared all 34,304 native verse rows in 70 books. For every row I checked the independent Greek chapter's `critical_text` against the `source_text` accompanying the English. All matched.

The first rule selected words matching οὐ, οὔ, οὐκ, οὐχ, οὐχί or μή, ignoring case and treating grave accents as acute. It preserved breathing marks to distinguish the relative pronoun οὗ. Of 8,130 verses containing at least one tested particle, 247 lacked every word or contraction in this list (*no, not, none, nor, neither, never, nobody, nothing, nowhere, cannot, without, lest, unless, n’t*). Both apostrophe styles counted. I read all 247 in context. A candidate could include other English negative expressions, such as “refused”, “unlifted” or “too small to”.

A second rule checked for a lost negative in verses that passed the first English word test. It compared multi-part Greek and English verses with the same number of punctuation-delimited segments, split at sentence punctuation and semicolons and additionally at Greek raised dots. It flagged a Greek segment starting with a tested particle if its English counterpart lacked a marked negative. Segments ending in a Greek question mark were excluded from this second rule. All 16 additional flags were checked against the complete verse.

Both tests can miss a different negation in a verse that already has a negative English word. The second rule addresses only segment-initial particles at qualifying punctuation boundaries. Constructions using only compound negatives such as οὐδείς or μηδέ were outside the selection rule.

## Primary disposition of the 247 whole-verse flags

| Code | Verses | Finding |
| --- | ---: | --- |
| Q | 112 | The Greek introduces a question, often one that expects a negative answer. The English preserves the question. Its force may depend on the surrounding reply or comparison. |
| L | 83 | English expresses the same restriction through a verb, adjective, preposition or comparative. Examples include inability, refusal, keeping someone from acting, and “at least as many” for a lower bound. |
| X | 17 | Exceptions, alternatives or conditions become “except”, “otherwise”, “only” or an equivalent construction. |
| F | 9 | A rejecting wish or formula becomes “Far be it”. Romans 9:14 also contains a preceding rhetorical question. |
| I | 9 | The idiom conveys possibility, entreaty or a temporal limit. Examples include “perhaps”, “I pray” and “before”. |
| O | 8 | The oath or asseverative construction gives a positive assurance. A mechanical “not” would reverse it. |
| D | 7 | A fixed or contextually adversative expression is rendered with “nevertheless” or “but rather”. Psalm 130:2 has an existing textual note on this interpretation. |
| B | 2 | The English negative is attached to the adjacent native verse. Both statements retain their polarity in continuous reading. |

## Decisions at the closest cases

- **Deuteronomy 20:15–16.** The adopted text has οὐχί in v. 15 and οὐ ζωγρήσετε in v. 16. The English carries the earlier negative forward using inverted word order. Give the contrast in v. 15 its own wording and begin the principal clause of v. 16 with “you shall not leave alive anything that breathes”. This keeps the negation legible at the same reference as the verb. The two-part Greek construction is also visible in Swete. [Swete, Deuteronomy 20](https://biblehub.com/sepd/deuteronomy/20.htm)
- **Ezekiel 24:25–26.** The question opens with οὐχί in v. 25. English puts “shall not” in v. 26, where the question reaches its verb and subject. Retain the continuous sentence.
- **James 2:1.** The adopted line ends with a Greek question mark. μή introduces a question in this text and “do you hold … with acts of partiality?” preserves that choice. The existing note identifies the possible imperative reading. The example that follows makes the objection to favoritism explicit.
- **1 John 2:22.** εἰ μή is represented by “except”. Within the same verse οὐκ follows a verb of denial. The draft correctly says the person “denies that Jesus is the Christ”. Adding another English “not” inside that construction would reverse the proposition denied. [Burton, *Syntax of the Moods and Tenses in New Testament Greek*, discussion of 1 John 2:22](https://biblicalelearning.org/wp-content/uploads/2022/01/Burton-Moods-Tenses.pdf#page=200)
- **1 Corinthians 9:6.** The question has two negative expressions. “Lack the right” renders οὐκ ἔχομεν ἐξουσίαν, and “refrain from working” accounts for μὴ ἐργάζεσθαι.
- **1 Samuel 26:10 and Nehemiah 1:5, 11.** In Samuel the opening oath licenses the assurance “surely”. In Nehemiah the repeated form of entreaty is explained at 1:5. Adding a prohibition to either prayer would change its meaning.

**The 16 additional segment flags.** Thirteen arose from differences in punctuation, with the negative expressed elsewhere in the same English verse. They were Genesis 21:17, Numbers 27:14, Joshua 3:4, Psalm 38:13, Matthew 28:5, Mark 5:36 and 16:6, Luke 1:13, 1:60, 8:50 and 16:30, and Acts 16:37 and 27:24. Esther 8:12 uses “unable to bear”. Romans 6:15 and 7:7 use “Far be it”. These 16 locations are additional to the following 247.

<details>
<summary>Native references and disposition codes for all 247 whole-verse flags</summary>

| Greek book | Native coordinates and codes |
| --- | --- |
| Genesis | 16:2 L, 18:14 Q, 18:17 Q, 19:9 Q, 27:38 Q, 30:2 Q, 31:14 Q, 37:8 Q, 37:35 L, 41:38 Q, 42:20 X, 43:7 Q, 43:12 I, 44:7 F, 44:17 F, 48:19 L, 50:15 I |
| Exodus | 2:14 Q, 4:23 L, 10:3 L, 10:4 L, 10:27 L, 14:5 L, 15:23 L, 16:28 L |
| Leviticus | 10:19 Q |
| Numbers | 9:7 Q, 11:12 Q, 11:22 Q, 11:29 Q, 14:35 O, 16:9 Q, 16:13 Q, 20:10 Q, 32:7 L |
| Deuteronomy | 20:16 B |
| Joshua | 22:29 F, 24:16 F |
| Judges | 3:24 I, 6:31 Q, 8:15 Q, 9:9 Q, 9:11 Q, 9:13 Q, 11:25 Q, 18:19 Q |
| Ruth | 1:11 Q, 1:12 L |
| 1 Samuel | 15:9 L, 16:1 L, 19:17 X, 23:28 L, 25:26 L, 25:33 L, 26:10 O, 26:19 L, 28:23 L |
| 2 Samuel | 2:23 L, 6:10 L, 13:9 L, 18:16 L, 19:43 Q |
| 1 Kings | 2:27 L, 8:64 L, 15:13 L, 18:27 I, 20:3 F |
| 2 Kings | 9:26 O, 18:33 Q |
| 2 Chronicles | 11:14 L, 15:16 L, 32:14 Q |
| Nehemiah | 1:5 I, 1:11 I, 13:27 Q |
| Esther | 6:6 X |
| 1 Maccabees | 10:16 Q, 15:31 X |
| 2 Maccabees | 3:5 L, 5:14 L, 14:43 L |
| Job | 1:5 I, 2:5 D, 4:2 Q, 4:17 Q, 5:8 D, 6:12 Q, 6:22 Q, 8:3 Q, 13:3 D, 15:7 Q, 16:3 Q, 21:17 D, 22:15 Q, 22:20 O, 26:5 Q, 27:7 D, 27:10 Q, 32:3 L, 33:1 D, 33:18 L, 33:28 L, 34:10 F, 37:20 Q, 40:2 Q |
| Psalms | 29:10 Q, 33:14 L, 35:4 L, 42:1 L, 49:13 Q, 77:19 Q, 77:20 Q, 84:6 Q, 87:11 Q, 87:12 Q, 87:13 Q, 88:48 Q, 93:20 Q, 118:37 L, 130:2 D |
| Proverbs | 11:25 L |
| Ecclesiastes | 12:2 I, 12:6 I |
| Song of Songs | 3:3 Q |
| Lamentations | 4:14 L |
| Wisdom of Solomon | 11:14 L, 17:6 L |
| Isaiah | 5:8 Q, 7:13 Q, 15:7 Q, 16:1 Q, 23:8 Q, 27:7 Q, 28:24 Q, 30:29 Q, 30:33 Q, 36:5 Q, 36:19 Q, 37:12 Q, 40:19 Q, 42:14 Q, 49:24 Q |
| Jeremiah | 2:14 Q, 3:5 Q, 7:10 L, 7:11 Q, 8:5 L, 9:5 L, 11:10 L, 11:15 Q, 12:9 Q, 18:14 Q, 27:33 L, 27:45 O, 30:14 O, 32:28 L, 39:27 Q, 45:21 L, 51:9 Q, 52:20 L |
| Ezekiel | 8:17 Q, 15:4 Q, 17:16 O, 17:18 Q, 17:19 O, 18:23 Q, 24:25 B, 28:4 Q |
| Daniel | 13:21 X, 13:39 L, 13:40 L, 14:19 L, 14:29 X |
| Hosea | 8:5 L, 11:5 L |
| Joel | 4:4 Q |
| Amos | 5:25 Q |
| Habakkuk | 3:8 Q |
| Zechariah | 1:5 Q, 7:5 Q, 8:6 Q |
| Matthew | 7:9 Q, 7:10 Q, 9:15 Q, 11:23 Q, 18:30 L, 19:9 X, 22:3 L, 23:4 L, 27:34 L |
| Mark | 2:4 L, 2:7 X, 6:5 L, 6:26 L, 9:28 L |
| Luke | 5:21 X, 5:34 Q, 10:15 Q, 13:11 L, 15:28 L, 17:9 Q, 18:13 L |
| John | 4:12 Q, 4:33 Q, 5:40 L, 6:67 Q, 7:31 Q, 7:47 Q, 7:48 Q, 14:11 X |
| Acts | 4:16 L, 7:28 Q, 7:39 L, 7:42 Q, 13:46 L, 14:18 L, 25:7 L |
| Romans | 3:3 Q, 3:5 Q, 6:2 F, 7:13 F, 9:14 F, 9:20 Q, 11:15 X |
| 1 Corinthians | 1:13 Q, 7:17 X, 9:6 L, 12:29 Q, 12:30 Q, 15:9 L |
| 2 Corinthians | 2:2 X, 3:1 Q, 3:14 L, 12:17 Q |
| Galatians | 5:7 L |
| Ephesians | 4:9 X |
| 1 Timothy | 5:8 L |
| Hebrews | 3:19 L, 9:9 L, 11:1 L, 11:35 L |
| James | 2:1 Q |
| 1 Peter | 3:10 L |
| 2 Peter | 1:9 L |
| 1 John | 2:22 X, 5:5 X |
| Revelation | 2:16 X |

</details>
