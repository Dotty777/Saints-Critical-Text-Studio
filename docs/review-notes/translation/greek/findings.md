# Greek to English review across the 70-book Saints Bible

## Decisions for the English editors

| Passage | What the adopted Greek says | Editorial decision |
| --- | --- | --- |
| Daniel 13:54, 57–58 (Theodotion) | Daniel repeats the ὁμιλ- verb in his two questions and in his accusation in v. 57. The elders demand sex, threaten false testimony, then claim a young man lay with Susanna (vv. 20–21, 37–39). | Revise the working draft's “conversing” in both questions and “out of fear they conversed with you” in v. 57. Suggested phrases are “under what tree did you see them lying together?” (54), “in their fear they yielded to you” (57), and “under what tree did you catch them lying together?” (58). Keep the allegations in the characters' speech. The choice describes the coercion and false accusation without implying that Susanna consented or that Daniel believed the elders. |
| Genesis 1:14 | The Saints text includes καὶ ἄρχειν τῆς ἡμέρας καὶ τῆς νυκτός. The three Swete-related feeds print the clause. The open Sixtine/Brenton entry omits it. | Retain “to rule the day and the night” from the current draft. Borrowing the earlier English sentence wholesale would lose this clause. The draft currently has no translator's note here. Add one naming the competing readings if the edition records substantive differences. [Swete, Genesis 1](https://beta.perseus.tufts.edu/urn:cts:greekLit:tlg0527.tlg001.1st1K-grc1:1/) |
| Romans 5:1 | The adopted ἔχωμεν is subjunctive. The variant ἔχομεν is indicative. | Keep the working draft's “let us have peace with God”. The earlier “we have peace with God” translates the other reading. In the note, print both Greek forms or use distinct transliterations *echōmen* and *echomen*. |
| 2 Maccabees 8:20 | The first number is eight thousand. In the next clause the adopted text names six thousand (οἱ ἑξακισχίλιοι). | Keep the draft's “the six thousand” in the second clause and its note about the variant. The previous English repeats eight thousand, following a reading attested in the local apparatus. |
| 2 Maccabees 12:20 | The Saints text gives 120,000 infantry and expresses the cavalry number as two thousand plus seven thousand. The three Swete feeds have that combination. The open Sixtine/Brenton entry has 1,000 plus 500. | Keep the draft's two-part figure when translating the Saints text. Expand its note to identify the Swete and Sixtine/Brenton readings and distinguish them from the previous English figure of 2,500. The large disparity deserves separate source-editor adjudication against a facsimile or diplomatic edition. No new manuscript collation is claimed here. |

The Daniel decision is contextual. The verb can mean keeping company, including intimate relations. Translating it as conversation alone in v. 57 obscures what the elders did to the women who feared them. The Greek tree names still support the wordplays with splitting and sawing in vv. 54–55 and 58–59. The earlier Daniel JSON has 37 Old Greek Susanna rows under chapter 13, labeled Susanna 1. Its questions in vv. 54 and 58 describe being together and being intimate. They offer a narrative comparison with Theodotion, although each recension needs its own translation. [Greek lexicon entry for ὁμιλέω](https://atlas.perseus.tufts.edu/dictionaries/entry/urn%3Acite2%3Ascaife-viewer%3Adictionary-entries.atlas_v1%3Amiddle-liddell.perseus-eng2-n23135/) · [Theodotion's Susanna](https://patristica.app/works/pta-lxx/susthdt)

## Additional passages checked in context

| Passage | Result |
| --- | --- |
| Genesis 1:6–10 | In vv. 6–7 the earlier English “divide water from water” renders the repeated ἀνὰ μέσον construction idiomatically. Both versions carry the affirmation of goodness in v. 8 and the second, fulfilled gathering in v. 9. Keep both clauses when simplifying the prose. |
| Genesis 1:26, 31 | Retain the movement from singular ἄνθρωπον to the third-person plural ἀρχέτωσαν in v. 26. Both versions do so. Both express the force of λίαν in v. 31. |
| Deuteronomy 32:8 | Both English texts agree with ἀγγέλων θεοῦ, “angels of God”. This is a decision about the Saints Greek reading. Each Hebrew witness needs its own description in a cross-language note. |
| Isaiah 7:14 | Both versions convey παρθένος and second-person singular καλέσεις. “You shall call” preserves the person of the Greek verb. |
| Jonah 3:4 | Both English drafts reflect τρεῖς ἡμέραι, “three days”. Preserve the edition's number. |
| Daniel 14:1–3, 22, 27, 41 | The current English reflects the succession from Astyages to Cyrus in vv. 1–2, twelve dry measures, forty sheep, and six liquid measures in v. 3, the handover of Bel in v. 22, the three ingredients and the bursting of the dragon in v. 27, and the king's declaration in v. 41. Keep the different measures in v. 3. The earlier Old Greek Bel and the Dragon has a different opening, and its v. 3 lists four sheep and oil. Preserve the Theodotion forty sheep and wine in its own edition. |
| Mark 8:29 | Both English versions give Peter's confession as “the Christ”. The main Saints text here reads ὁ χριστός. An abbreviation in another witness or an interlinear gloss cannot supply additional words to the main English. |
| John 1:1, 18 | Both versions distinguish “with God” from “was God” in v. 1 and translate θεός in the adopted μονογενὴς θεός of v. 18. The lexical translation of μονογενής is a separate question. |
| Acts 8:37 | The draft preserves the whole-verse critical brackets and the declaration in the bracketed Greek. A simple prior-coordinate comparison finds no row here. |
| Jude 1:5 | Both English versions preserve Ἰησοῦς as the subject of the deliverance. |
| Revelation 13:18 | Both English versions correctly yield 666 from the three Greek number words. |

## Reproducible whole-corpus checks

The two fixed input commits are:

- `486dbb8d98c5f34605dde0dee64b719dd806009e` for the open Greek chapter TSVs under `Saints-Greek-Critical-Text` and the draft under `Saints-English-Critical-Text/Saints-Greek-English-Critical-Text`.
- `618988b317bec892c712a2bf9d677465ac743076` for `Saints-English-Critical-Text/Greek-Saints-English/<book>/verses.json`. Both the chapter-based and flat-list formats are read. Book, chapter and printed verse label are used for comparisons.

From the Studio repository root, run `python docs/review-notes/translation/greek/scan.py --details` with both commits available locally. Standard output contains counts followed by candidate references. The open Greek chapter TSV supplies the adopted text. The draft's embedded Greek is checked against it verse by verse, and all Greek chapter files must be accounted for.

| Check | Result |
| --- | ---: |
| Books / chapters / current English verses | 70 / 1,293 / 34,304 |
| Embedded source fields differing from the adopted Greek, Greek verses absent from the draft, or blank English fields | 0 |
| Differences in the sequence of double bracket characters between Greek and English | 0 |
| Current rows with a unique prior coordinate (outside Daniel 13–14) | 34,120 |
| Of those, identical English strings / differing strings after JSON decoding | 272 / 33,848 |
| Current rows without a matching prior coordinate / with more than one prior row at that coordinate | 78 / 0 |
| Prior numeric coordinates outside the draft / prior rows with other reference forms | 313 / 16 |
| Current Theodotion addition rows / earlier Old Greek addition rows treated separately | 106 / 74 |

The earlier Daniel JSON explicitly lists Susanna under chapter 13 and Bel and the Dragon under chapter 14, with 37 Old Greek units each. Their internal numbering starts at 1. The present edition has 64 and 42 Theodotion verses respectively. These sections require content-based comparison. The scanner also reserves eight Sirach prologue units, compound Esther and Jeremiah labels, and other nonstandard references for editorial alignment. Two editions can assign different clauses to the same verse number. Differences include punctuation and whitespace. Review the unmatched and duplicate coordinates against neighboring passages before classifying any loss. Bracket checks compare character sequences only; they do not verify the English words inside a bracketed span.

Across the whole corpus, the script also looked for selected explicit Greek cardinal forms for 12, 40, 50 and 70, and for the accented sequence οὐ μή with a recognizable negative expression anywhere in its English verse. It sent seven numeral cases and one possible polarity case to contextual review. All eight have valid equivalents in the English. In 1 Kings 18:4 and Mark 6:40 the English distributive is “by fifties”. In 1 Maccabees 11:45; 15:13; 2 Maccabees 8:20; 12:20; and Jonah 4:11 the amount is twelve groups of ten thousand, expressed in English as 120,000. The Greek negative sequence appeared in 593 verses. Hosea 8:5 expresses the negative through “unable”, with the question continuing into v. 6. The two Maccabean *additional* numbers above came to light during contextual inspection. The diagnostic pattern covers neither every numeral nor every way to negate a Greek clause.

The passage tables and the index below identify the passages checked by an editor in this pass. The other verses have received the stated mechanical checks. They still need contextual translation review and, where the apparatus affects the sense, assessment of the underlying witnesses. The local matrix contains several related transcriptions of Swete. Their textual agreement must not be counted as independent manuscript testimony.

## Editorial index for all 70 books

Each row records a decision about the indicated phrase in the current English. The earlier Greek-English wording was compared where a matching passage was available. “Uncertain” identifies a question for the next editor. A decision here applies to the phrase and its place in the verse.

Short Greek citations below come from the Saints **voting text**, also used by the scan. The Studio distributes its Greek OT voting text under GPL-3.0 and Greek NT voting text under CC BY-SA 4.0. The citations retain the project's wording. This report contains no restricted witness transcriptions. [Studio notices and attribution](../../../../THIRD_PARTY_NOTICES.md) · [GPL-3.0](https://www.gnu.org/licenses/gpl-3.0.html) · [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)

| Book and Saints reference | Adopted Greek phrase | English decision |
| --- | --- | --- |
| Genesis 1:14 | καὶ ἄρχειν | **Retain** the lights' function of ruling day and night. The earlier version omits it here. |
| Exodus 3:14 | ὁ ὤν | **Retain** the same title (“He who is”) in both clauses. Its second occurrence names the sender. |
| Leviticus 19:18 | ἡ χείρ | **Retain** “your hand” as the grammatical subject of the prohibition on vengeance. Both drafts preserve the image. |
| Numbers 6:25 | ἐλεήσαι σε | **Retain** the wish “may … have mercy upon you”. The blessing petitions for mercy. |
| Deuteronomy 32:8 | ἀγγέλων θεοῦ | **Retain** “angels of God” for this Greek edition. |
| Joshua 1:9 | ἴσχυε καὶ ἀνδρίζου | **Retain** the two imperatives addressed to Joshua. “Be strong and courageous” in the earlier draft is also idiomatic. |
| Judges 21:25 | ἐνώπιον αὐτοῦ | **Retain** “in his own sight”. The ending locates the judgment of what is upright with each individual. |
| Ruth 1:16 | αὐλισθῇς αὐλισθήσομαι | **Revise** “abide … abide” to “lodge … lodge”. The repeated verb makes Ruth's pledge about where she will stay for the night concrete. |
| 1 Samuel 3:10 | ὡς ἅπαξ καὶ ἅπαξ | **Revise** “as once and again” to “as before”. The repetition recalls the previous calls to Samuel. |
| 2 Samuel 1:19 | Στήλωσον | **Retain** the command to set up a memorial. Both versions preserve it at the opening of the lament. |
| 1 Kings 18:4 | κατὰ πεντήκοντα | **Retain** “by fifties”. The number distributes the one hundred prophets in groups. |
| 2 Kings 2:11 | ὡς εἰς τὸν οὐρανόν | **Retain** the qualifier before the direction of Elijah's ascent, as both English drafts do. |
| 1 Chronicles 16:11 | ζητήσατε καὶ ἰσχύσατε | **Retain** the two imperatives “seek and be strong”. The adopted first imperative has no expressed object. |
| 2 Chronicles 7:14 | ἐὰν ἐντραπῇ | **Uncertain.** The draft emphasizes humbling, the prior shame. In this conditional appeal, compare “if my people feel shame” with the middle/passive usage before choosing. |
| Ezra 7:10 | ζητῆσαι … καὶ ποιεῖν καὶ διδάσκειν | **Retain** all three aims. Ezra sets his heart on seeking, doing and teaching. |
| Nehemiah 8:10 | ἰσχὺς ἡμῶν | **Retain** “our strength”. The prior English shifts to “your”. The identity of the implied subject in this clause is a separate editorial question. |
| Esther 4:14 | ἄλλοθεν βοήθεια καὶ σκέπη | **Retain** both promised goods, help and protection, coming from elsewhere. |
| 1 Maccabees 11:45 | δώδεκα μυριάδας | **Retain** 120,000. The numeral multiplies units of ten thousand. |
| 2 Maccabees 12:20 | πρὸς τοῖς ἑπτακισχιλίοις | **Retain** “seven thousand besides”, following the adopted form. See the cavalry note above. |
| Job 1:21 | ὡς τῷ κυρίῳ ἔδοξεν | **Retain** the clause about what seemed good to the Lord. It precedes Job's blessing of the name. |
| Psalms 22:1 | Κύριος ποιμαίνει με | **Retain** “The Lord shepherds me”. The Greek frames the relationship as an action. |
| Proverbs 1:7 | ἀρχὴ αἰσθήσεως | **Retain** “beginning of perception” in the second maxim. Its noun differs from the earlier σοφίας in the same verse. |
| Ecclesiastes 12:2 | ἕως οὗ μὴ σκοτισθῇ | **Retain** “before … are darkened”, carrying forward the temporal frame in v. 1. |
| Song of Songs 2:1 | ἄνθος τοῦ πεδίου | **Retain** “a flower of the plain”. The Greek leaves the species of the first flower unspecified. |
| Lamentations 3:1 | ὁ βλέπων πτωχείαν | **Retain** the experience of “poverty” as the man's direct observation. The draft also preserves the separate acrostic heading Aleph. |
| Wisdom of Solomon 2:24 | φθόνῳ … διαβόλου | **Retain** the devil's envy as the means by which death enters the world. |
| Sirach 1:1 | Πολλῶν καὶ μεγάλων … Πᾶσα σοφία | **Retain** both the prologue and the opening maxim. Here Greek and current English combine them in one row. The earlier English gives the prologue its own entries. Keep a cross-reference when aligning them. |
| Isaiah 7:14 | καὶ καλέσεις | **Retain** the second-person singular “you shall call”. |
| Jeremiah 1:5 | προφήτην εἰς ἔθνη | **Retain** the appointment as prophet to the nations. The call extends beyond Jeremiah's own people. |
| Ezekiel 36:26 | καρδίαν σαρκίνην | **Retain** “heart of flesh”, paired with the promised removal of the stony heart. |
| Daniel 13:57 | φοβούμεναι ὡμίλουν ὑμῖν | **Revise** the draft's conversation wording to express yielding under fear. See the narrative evidence above. |
| Hosea 8:5 | οὐ μὴ δύνωνται | **Retain** the negative force conveyed by “be unable”. Read through the continuing question in v. 6. |
| Joel 2:13 | μετανοῶν ἐπὶ ταῖς κακίαις | **Retain** “relents over calamities”. The petition concerns a threatened disaster. |
| Amos 5:24 | χειμάρρους ἄβατος | **Retain** the torrent's impassability. The adjective conveys the strength of the flow. |
| Obadiah 1:15 | εἰς κεφαλήν σου | **Retain** the image of recompense returning upon the addressed person's head. |
| Jonah 3:4 | τρεῖς ἡμέραι | **Retain** the three-day interval in this Greek proclamation. |
| Micah 6:8 | ἕτοιμον εἶναι | **Retain** being ready to walk with the Lord. The Greek makes readiness explicit. |
| Nahum 1:7 | τοῖς ὑπομένουσιν αὐτὸν | **Retain** “those who wait for him”. They are the recipients of his goodness in distress. |
| Habakkuk 2:4 | ἐκ πίστεώς μου | **Retain** the first-person possessive in “by my faithfulness”. Both versions preserve it. |
| Zephaniah 3:17 | καινιεῖ σε | **Retain** “he will renew you”. The verb describes an act toward the addressee. |
| Haggai 2:4 | καὶ ποιεῖτε | **Retain** the plural call to work after the successive commands to take courage. |
| Zechariah 9:9 | σώζων αὐτός | **Retain** the active sense in the description of the king. For oral clarity consider “he comes to save” in place of “saving is He”. |
| Malachi 3:1 | ἐπιβλέψεται ὁδὸν | **Retain** the messenger's attention to the way ahead. “Survey the way” preserves the visual force. |
| Matthew 5:9 | κληθήσονται | **Retain** the future passive in the promised naming of the peacemakers. |
| Mark 8:29 | ὁ χριστός | **Retain** “the Christ” as Peter's answer in the adopted text. |
| Luke 2:14 | ἀνθρώποις εὐδοκίας | **Revise** “men of His good pleasure” to “people whom he favors”. This keeps the relation expressed by the genitive and avoids a misleading English idiom. |
| John 1:18 | μονογενὴς θεὸς | **Retain** “God” as the noun at this point in the adopted reading. |
| Acts 8:37 | ἐξ ὅλης τῆς καρδίας | **Retain** “with all your heart” inside the whole-verse brackets. |
| Romans 5:1 | εἰρήνην ἔχωμεν | **Retain** “let us have peace”, preserving the adopted subjunctive. |
| 1 Corinthians 13:4 | οὐ περπερεύεται | **Retain** “does not boast”. The clause describes love's conduct. |
| 2 Corinthians 5:17 | καινὴ κτίσις | **Retain** “a new creation”. Both versions let the verbless Greek phrase carry its broad sense. |
| Galatians 5:22 | ὁ … καρπὸς | **Retain** singular “fruit” introducing the list of qualities. |
| Ephesians 2:8 | ἐστε σεσῳσμένοι | **Retain** “you have been saved”. The auxiliary and perfect passive participle support the resulting state. |
| Philippians 2:6 | ἁρπαγμὸν | **Uncertain.** The working draft's “prize to be grasped” and the prior “something to exploit” imply different relationships to equality. Adjudicate with the movement from v. 6 to v. 7. |
| Colossians 1:15 | πρωτότοκος πάσης κτίσεως | **Retain** “firstborn of all creation”. The construction preserves both title and relation. |
| 1 Thessalonians 5:17 | ἀδιαλείπτως προσεύχεσθε | **Revise** to “pray unceasingly”. The earlier English has a more natural word order for the same continuing command. |
| 2 Thessalonians 3:10 | οὐ θέλει ἐργάζεσθαι | **Retain** “is unwilling to work”. The condition concerns willingness. |
| 1 Timothy 3:16 | Ὃς ἐφανερώθη | **Retain** “He who was manifested”. The adopted relative introduces a sequence of predicates with the same subject. |
| 2 Timothy 1:7 | σωφρονισμοῦ | **Retain** “self-discipline” as the final quality in the list. |
| Titus 2:13 | θεοῦ καὶ σωτῆρος ἡμῶν | **Retain** the combination “our … God and Savior” with Jesus Christ following as the named referent. |
| Philemon 1:16 | ὑπὲρ δοῦλον | **Revise** “more than a bondservant” to “more than a slave”, as in the earlier English. The social relationship makes the contrast with “beloved brother” intelligible. |
| Hebrews 11:1 | ἔλεγχος | **Revise** “the certain proof” to “the conviction” or “the proof”, depending on the adopted lexical sense. The adjective “certain” adds an independent intensifier. |
| James 2:17 | καθʼ ἑαυτήν | **Retain** the characterization of faith considered on its own, “by itself”, following the condition about works. |
| 1 Peter 5:7 | ἐπιρίψαντες ἐπʼ αὐτόν | **Retain** the participial “casting … upon him”. It continues the appeal in the previous verse. |
| 2 Peter 1:21 | φερόμενοι | **Retain** the passive “borne along”. The contrast sets human will against the action of the Holy Spirit. |
| 1 John 4:8 | ὁ θεὸς ἀγάπη ἐστίν | **Retain** the direction of the predicate, “God is love”. |
| 2 John 1:6 | κατὰ τὰς ἐντολὰς αὐτοῦ | **Retain** the plural “according to his commandments”, which precedes the singular command in the second clause. |
| 3 John 1:4 | τὰ ἐμὰ τέκνα | **Retain** “my own children”. The possessive adjective supports the speaker's personal emphasis. |
| Jude 1:5 | Ἰησοῦς | **Retain** Jesus as the subject of the rescue and subsequent judgment in this edition. |
| Revelation 13:18 | ἑξακόσιοι ἑξήκοντα ἕξ | **Retain** 666, adding the three expressed quantities. |
