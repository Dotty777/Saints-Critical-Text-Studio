# Explicit negatives in the Hebrew and Aramaic edition

At `2fe2f138`, the adopted source and English matched by native verse ID in all 23,213 rows, covering 929 chapters in 39 books. The selected Hebrew and Aramaic particles occur 6,056 times in 4,535 verses. I read the negative clauses and their English in every verse flagged by the count, plus the extra checks below. **No definite lost prohibition or reversed assertion emerged.** One judicial formula merits a translator’s note.

## Exodus 22:7 in the edition’s numbering

The first לֹא governs the thief’s failure to be found. The second occurs in אִם־לֹא שָׁלַח יָדוֹ, concerning the householder’s handling of another person’s property. The draft asks whether he has laid hands on it. That leaves guilt open and is a defensible construal. At 22:10 the same Hebrew words follow an explicitly named oath, and the English gives the custodian’s denial. An optional note at 22:7 could read **“The Hebrew clause can also introduce a declaration that the householder has not taken his neighbor’s goods. Compare the explicit oath in 22:10.”** The NET translators also document the indirect-question and oath interpretations at their Exodus 22:8. [NET translator’s note, especially note 4](https://classic.net.bible.org/verse.php?book=Exo&chapter=22&theme=wiki&verse=8)

## How the verses were selected

The comparison used the independent Hebrew-edition chapter JSON and its corresponding English chapter JSON at the pinned commit. The chapter and verse identifiers and the embedded source string were checked. For selection, parenthesized written alternatives were removed, the Unicode text was decomposed, and cantillation and meteg were removed while retaining vowel points. Maqqef separates tokens. אַל and וְאַל were counted by the pataḥ under aleph, which distinguishes the prohibition from אֶל “to” and אֵל “God.”

| Source particle family | Occurrences |
| --- | ---: |
| Hebrew לֹא and לוֹא, and Aramaic לָא, including attested conjunctions, prepositional and interrogative forms | 5,254 |
| Prohibitive אַל and וְאַל | 733 |
| Poetic בַּל and its conjunction forms | 69 |

The English test counted matches of `NEGATIVE` in [scan.py](scan.py) in the running translation, independently of its notes. There were 63 native-negative verses with zero English cue matches and 51 with some matches but fewer than the number of selected native particles. All 114 are accounted for below. A single English negative can govern several verbs. Conversely, equal counts can conceal a negative attached to the wrong predicate. Other negative expressions, such as אֵין or בְּלִי on their own, are outside this particle inventory.

For reproduction, use the chapter loader and Aramaic range function of the linked script with revision `2fe2f138`. After the normalization above, retain the observed forms below. Count each occurrence, then select a verse when the native count exceeds the number of `NEGATIVE.finditer(english_text)` matches. The older script’s default source screen tests a narrower set.

- לֹא family: לֹא, לֹּא, לוֹא, וְלֹא, וָלֹא, וְלוֹא, הֲלֹא, הֲלוֹא, וַהֲלוֹא, בְּלֹא, בְלֹא, בְּלוֹא, וּבְלוֹא, לְלֹא, לְּלֹא, וּלְלֹא, לְלוֹא, כְּלוֹא, שֶׁלֹּא. In the Aramaic passages also retain לָא, וְלָא and הֲלָא.
- אַל family: אַל, וְאַל. בַּל family: בַּל, בַל, וּבַל.

## Dispositions of the 114 count shortfalls

| Reading | Rows | Native references | How the English conveys the construction |
| --- | ---: | --- | --- |
| Unwillingness | 25 | Genesis 24:5, 24:8 · Exodus 10:27 · Leviticus 26:21 · Deuteronomy 1:26, 10:10, 23:6 · Judges 11:17 · 1 Samuel 26:23 · 2 Samuel 2:21, 12:17, 13:14, 13:16, 13:25, 14:29, 23:16, 23:17 · 1 Chronicles 10:4, 11:18, 11:19 · Isaiah 28:12, 30:9, 30:15, 42:24 · Ezekiel 20:8 | The negative of אבה is carried by *unwilling*. At 2 Samuel 14:29, English repeats the refusal for each summons. At Isaiah 42:24 the question about the LORD and the final refusal to listen also retain their separate scope. |
| Negative shared across coordinated actions or objects | 28 | Leviticus 19:13, 27:10, 27:28 · Deuteronomy 4:31, 5:9, 13:9, 15:7, 18:22 · Judges 19:30 · 1 Samuel 30:12 · 1 Kings 3:8, 8:5, 13:8 · 2 Kings 19:32 · 1 Chronicles 28:20 · 2 Chronicles 5:6 · Nehemiah 9:31 · Isaiah 44:19, 48:19 · Jeremiah 16:6, 19:5, 22:3, 31:40 · Ezekiel 18:6, 18:8, 18:15, 31:14 · Daniel 3:28 | English coordinates the Hebrew predicates under one negative. In Leviticus 19:13 the prohibition covers both oppression and robbery, and a second negative governs the wage. In Daniel 3:28 it covers both serving and worshiping. |
| Assurance or oath | 28 | Numbers 14:28, 14:35 · Joshua 14:9, 22:24 · Judges 11:10 · 1 Kings 20:23, 20:25 · 2 Kings 9:26 · Job 1:11, 2:5, 17:2, 22:20, 31:36 · Psalms 131:2 · Isaiah 14:24 · Jeremiah 15:11, 22:6, 49:20, 50:45 · Ezekiel 3:6, 5:11, 17:16, 17:19, 20:33, 33:27, 36:5, 36:7, 38:19 | The elliptical oath or emphatic אִם לֹא affirms the proposition. Jeremiah 15:11 and 49:20/50:45 make both assurances. At Jeremiah 22:6 the separate prediction of uninhabited cities remains negative. Ezekiel 3:6 preserves the exclusion and the difficulty of understanding before its emphatic conditional. |
| Temporal or limiting idiom | 10 | Leviticus 15:25 · 2 Kings 20:4 · Job 15:32, 22:16 · Ecclesiastes 7:17, 12:2, 12:6 · Song Of Songs 6:12 · Isaiah 40:24 · Zephaniah 2:2 | English gives a time outside the menstrual period, an event still to come, or a condition barely established. The three בַּל clauses in Isaiah 40:24 successively describe planting, sowing and taking root before the wind destroys them. The two threatening arrivals in Zephaniah 2:2 remain prospective. |
| Lexical negative | 13 | Leviticus 14:32 · 2 Chronicles 21:20, 30:18 · Job 11:2, 20:26, 36:26 · Psalms 43:1 · Lamentations 4:8 · Jeremiah 6:8, 31:18, 48:30 · Hosea 13:13 · Zephaniah 2:1 | Meaning is carried by insufficient means, an unregretted death, action contrary to the written rule, unanswered speech, an unfanned fire, years beyond searching, an unfaithful nation, unrecognized people, uninhabited land, an untrained calf, an empty boast, an unwise son, or a shameless nation, respectively. The note at Zephaniah 2:1 explains the disputed predicate. |
| Personal names | 4 | Hosea 1:6, 1:8, 1:9, 2:25 | Lo-ruhamah and Lo-ammi retain their negative element in transliteration. The accompanying declarations of withheld compassion or disavowal in chapter 1, and the affirmations reversing them at 2:25, are present. |
| Contrast across a verse boundary | 1 | Genesis 24:38 | Genesis 24:37 prohibits a Canaanite wife. Verse 38 introduces the contrasting instruction about the father's family. The English adversative marks the contrast. |
| Rhetorical construction | 4 | 1 Samuel 20:14 · 2 Samuel 2:26 · 2 Chronicles 32:15 · Psalms 56:14 | The first negative of 1 Samuel 20:14 resumes after a parenthetical condition, as the edition note explains. In 2 Samuel 2:26 an English question about how long until the order is given conveys the continuing delay. In 2 Chronicles 32:15 the final question argues from lesser to greater. Psalm 56:14 gives the expected affirmative answer to הֲלֹא. |
| Interpretive note worth adding | 1 | Exodus 22:7 | The initial negative condition concerns finding the thief. The final clause has both a judicial-question reading and a negative-declaration reading. See below. |

## Additional clause checks

**Aramaic.** All 85 selected particle occurrences in 63 verses in the Aramaic or mixed passages were checked against the relevant English clause. Daniel 3:18 preserves the initial negative condition and the two refusals, 3:27 preserves all four exclusions, and 5:23 distinguishes three incapacities of the idols from the king’s failure to honor God. In Ezra 7:22 the unrestricted quantity of salt answers לָא כְתָב. Jeremiah 10:11 places the negative on the gods’ making of heaven and earth. The prediction of their perishing remains affirmative. Daniel 3:28 is also in the table above.

**English cues with several possible uses.** A second pass selected the 28 additional verses for which removing English matches beginning with *unable, unless, lest, fail, lack* or *refus* would create a shortfall. All relevant predicates keep their polarity. In 23 verses inability represents a negated capability verb. These are Genesis 13:6, 31:35, 36:7, 37:4, 45:3, 48:10 · Exodus 7:24, 40:35 · Numbers 22:37, 24:13 · Deuteronomy 1:9 · Joshua 15:63, 17:12 · Judges 14:13, 14:14 · 1 Samuel 4:15 · 1 Kings 8:11 · 1 Chronicles 21:30 · 2 Chronicles 7:2, 30:3 · Nehemiah 7:61 · Isaiah 46:2 · Hosea 8:5. In Deuteronomy 25:7 the final refusal is conveyed by *unwilling*. Deuteronomy 32:30, Joshua 7:12 and Proverbs 4:16 use *unless* for a negative condition. Proverbs 13:23 expresses the absence of justice with *lack*.

These readings cover 204 distinct verses after allowing for the overlap at Daniel 3:28. The remaining negative-bearing verses received the lexical screen.
