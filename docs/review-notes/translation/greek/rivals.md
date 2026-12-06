# Greek rival-reading flags in the English draft

**1 Maccabees 2:10 needs an English correction.** Two additional readings need a source editor's judgment. The other flags either have an explanation in the adopted text or concern how precisely English should convey it.

## Scope and counts

The fidelity run over the 70-book Greek collection returned 555 `english_may_follow_rival_reading` records at 512 distinct native coordinates in 339 chapters of 54 books. The other 16 books yielded zero records of this kind. I compared each flagged unit with the working English in context and checked all 555 extracted English strings against the pinned chapter JSON and their Greek strings against both the embedded source and the separate voting-text TSV. All matched. Coordinates below use the numbering in those files. This pass addresses the named textual issue at each flagged location. It does not certify the accuracy of every clause in these verses. [Pinned edition](https://github.com/Dotty777/Saints-Critical-Text-Studio/tree/486dbb8d98c5f34605dde0dee64b719dd806009e)

| Disposition | Omission suggested by tool | Rival gloss suggested by tool | Total flags |
| --- | ---: | ---: | ---: |
| Revise the English | 0 | 1 | 1 |
| Refer the reading or its interpretation to a source editor | 0 | 2 | 2 |
| Consider a more specific English rendering | 0 | 6 | 6 |
| Resolve by reading adjacent verse rows together | 1 | 8 | 9 |
| Resolve by checking the multi-verse alignment | 1 | 0 | 1 |
| Current wording accounts for the adopted reading, or the English cannot distinguish the readings | 296 | 240 | 536 |
| **Total** | **298** | **257** | **555** |

The two diagnostic columns reproduce `rival_omission` and `rival_gloss_in_english`. They count flags rather than distinct variants or textual errors. The first five dispositions are enumerated below. All remaining records belong to the last disposition. The independently identified issue at 2 Maccabees 15:9 did not occur among the 555.

## English correction

**1 Maccabees 2:10.** Replace “inherited kingdoms” with **“taken possession of palaces”**. Mattathias is lamenting the plunder of Jerusalem. The object βασίλεια is neuter plural and can denote royal residences. The English plural “kingdoms” would normally require βασιλείας. “Her palaces” also works if the editors wish to supply Jerusalem as possessor in the first half, as the Greek explicitly does for the spoils in the second. [Saints adopted Greek](https://github.com/Dotty777/Saints-Critical-Text-Studio/blob/486dbb8d98c5f34605dde0dee64b719dd806009e/Saints-Greek-Critical-Text/02_Judgement/18_1_Maccabees/18_1_Maccabees_02_Critical_Text.tsv) · [LSJ on βασίλειον](https://atlas.perseus.tufts.edu/dictionaries/entry/urn%3Acite2%3Ascaife-viewer%3Adictionaries.v1%3Alsj-n19544/) · [Independent interlinear, 1 Maccabees 2:10](https://www.openbible.info/labs/apocrypha-interlinear/1Macc.2)

## Source-editor decisions

| Native location | Reason for referral |
| --- | --- |
| 2 Kings 11:12 | The adopted ἐκράτησεν τῇ χειρί gives a singular verb ordinarily meaning “took hold” and an instrumental dative, “with his hand”. The English has “he clapped with his hand”. Its existing translation note expressly takes the printed verb as a spelling of a clapping verb. The public-domain Brenton tradition also attests clapping, with a plural verb. Decide whether to keep the documented interpretation or render the adopted verb and move the interpretation into the note. A literal rendering may leave the object of “took hold” implicit. [Studio text and note](https://github.com/Dotty777/Saints-Critical-Text-Studio/blob/486dbb8d98c5f34605dde0dee64b719dd806009e/Saints-English-Critical-Text/Saints-Greek-English-Critical-Text/02_Judgement/12_2_Kings/12_2_Kings_11_English_Critical_Text.json) · [LSJ on κρατέω](https://atlas.perseus.tufts.edu/dictionaries/entry/urn%3Acite2%3Ascaife-viewer%3Adictionaries.v1%3Alsj-n59708/) · [Brenton, 4 Kings 11](https://en.wikisource.org/wiki/Septuagint_%28Brenton_1879%29/Kings_IV#Chapter_11) |
| Esther 8:12, royal decree | The native row includes all of Addition E. In the clause about those appointed to authority, the printed form τεταγμένεν has an anomalous ending in the genitive plural construction. The draft's “those appointed to authority” makes sense. Check the underlying open transcription and the source image before altering either the adopted form or its interpretation. [Studio chapter](https://github.com/Dotty777/Saints-Critical-Text-Studio/blob/486dbb8d98c5f34605dde0dee64b719dd806009e/Saints-Greek-Critical-Text/02_Judgement/17_Esther/17_Esther_08_Critical_Text.tsv) |

## Diction for the English editors

| Native location | Candidate and reason |
| --- | --- |
| Genesis 19:8 | “Under my roof” makes the hospitality image of στέγην immediately intelligible. “Under my roof beams” could preserve the following τῶν δοκῶν. The current “shelter of my beams” already conveys protection. |
| 2 Maccabees 15:30 | περιφέρειν can suggest carrying the trophies around or on display. The current “bear them to Jerusalem” conveys their destination. Consider “carry them to Jerusalem for display” if the editors accept that inference from vv. 31–35. |
| Psalm 34:5 | Consider “chaff before the wind” for χνοῦς. The same noun occurs in the wind image at 1:4, where Saints also uses “dust”. Fine dust is a possible sense in both places, so review the two images together. [LSJ, χνόος](https://atlas.perseus.tufts.edu/dictionaries/entry/urn%3Acite2%3Ascaife-viewer%3Adictionaries.v1%3Alsj-n114250/) |
| Isaiah 27:3 | “A fortified city, a city under siege” sharpens ὀχυρά in the setting of walls and siege. “A strong city” conveys the basic sense. |
| Mark 15:14 | “They cried out vehemently” translates περισσῶς. The current “all the more vehemently” makes an explicit comparison. The earlier shout in v. 13 gives the crescendo contextual support. |
| John 19:28 | Consider “so that Scripture might be brought to completion”. The current “might be fulfilled” is intelligible. The candidate lets the reader hear the relationship between τελειωθῇ here, τετέλεσται just before it, and the final declaration in v. 30. |

## Verse boundaries and representative closures

- **Matthew 25:15–16, two flags.** εὐθέως ends the adopted v. 15 after a sentence break. English places “Immediately” at the start of v. 16 with the servant's action. It is translated once. Count those rows together in alignment checks.
- **1 Corinthians 7:33–34, seven flags on v. 34.** The Greek and English both put the married man's division and the start of the next sentence in v. 33. Verse 34 continues the description of the unmarried woman. The seven records refer to possible sequence differences at this single boundary. Reading the two rows together accounts for the draft.
- **Exodus 39:21, one alignment warning.** This is the only tool record using three English labels, 39:19–21, for one Greek reference. The native v. 21 actually includes δέρματα and the English translates hides/skins. Close the English omission allegation and preserve the tool's warning about its three-row map.
- **2 Kings 2:20 and 2 Chronicles 2:9.** “They brought it to him” and “wheat” both have support within the adopted lines, in ἔλαβον πρὸς αὐτόν and σῖτον respectively. An absent second expression with a similar gloss need not change the English.
- **1 Maccabees 6:49.** The Greek says that he “made” something with the inhabitants of Beth-zur, without an overt object. The settlement and evacuation explain the supplied “peace”. The existing translation note discloses that decision.
- **Matthew 14:8, John 10:29 and Acts 5:9.** The speech verb φησίν appears inside the quotation in Matthew. The comparative μεῖζον belongs elsewhere in the same adopted line in John. The verbless speech introduction in Acts supports English “Peter said to her”. These are three different reasons a matching English word cannot diagnose a foreign reading.
- **Luke 9:27, Acts 19:37 and Revelation 14:6.** Adverbial αὐτοῦ allows “here” where the speaker stands. In Acts the feminine article τὴν identifies θεόν as the goddess in context. In Revelation καθημένους can designate the people who dwell on the earth. [Thayer on the locative adverb](https://biblehub.com/greek/847.htm) · [Thayer on κάθημαι in Revelation 14:6](https://biblehub.com/strongs/greek/2521.htm)
- **Ephesians 5:21–22.** Verse 22 has no finite verb. The draft supplies one from the preceding participle and its note makes that explicit. A translation could carry the syntactic dependence across the English verse break. The presence of an English predicate is insufficient to infer a different source.
- **Revelation 22:19.** Two records concern different points in one verse. “Book of this prophecy” and “tree of life” both correspond to the adopted nouns in their respective clauses.

Only the adopted Saints text and publicly attributable reference works are cited here. The repository's [Greek review and edition-source notes](findings.md) identify the source directories and licensing split.
