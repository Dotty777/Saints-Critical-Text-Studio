# Rahlfs check of the Greek Old Testament (17 November 2026)

**What this is.** The Studio's Greek OT text was compared with Rahlfs's *Septuaginta* (1935), verse by verse. Rahlfs is
used as a yardstick only: it stays quarantined, casts no vote, and no Rahlfs text is stored in the Studio or in this
report. Its data are CC BY-NC-SA plus the CCAT user declaration, which allows this private comparison but not
publication.

**Method.**
- Rahlfs's verses were read from the LXX-Rahlfs-1935 CSV (verse index = line numbers) and mapped to Saints.Bible
  numbering by content, using the Studio's own `align_versification`.
- Rahlfs's B text was used for Joshua and Judges, and Theodotion for Daniel.
- Each verse was scored by word agreement, ignoring accents, case and punctuation.
- Two builds were compared: the committed build before the Swete transcription (`26c5f93`) and the Studio at `99ab008`.
- Every verse whose agreement went *down* was then judged by reviewers against the three copies of Swete, Brenton,
  the Larger Cambridge (Brooke–McLean) OCR, Codex Sinaiticus and Swete's own apparatus in the First1KGreek TEI.

## Agreement with Rahlfs (26,205 verses)

| | Before (`26c5f93`) | Now (`99ab008`) |
| :--- | ---: | ---: |
| Mean word agreement | 0.940 | 0.955 |
| Verses identical to Rahlfs | 11,098 | 13,996 |
| Verses at ≥ 95 % | 15,560 | 18,332 |
| Verses below 70 % | 645 | 509 |

- **Direction:** 5,820 verses moved closer to Rahlfs, 270 moved away and 20,115 are unchanged.
- **By book:** every book improved. The largest gains are in Genesis, 1–2 Samuel, 1–2 Kings, Exodus, Joshua and Judges.
- **Why full agreement is not the goal:** Rahlfs is eclectic, and the Studio prints Swete's Codex Vaticanus, so many
  differences are genuine.

## The 270 verses that moved away from Rahlfs

| Verdict | Verses | Meaning |
| :--- | ---: | :--- |
| Swete's reading | 196 | The move is right: B's spellings of names (ει for ι: Ὀζειήλ, Λευείτης), Swete's word division (μή ποτε, διὰ τί), restored words the OCR had lost, or places where the OCR copies had been patched from Rahlfs |
| Boundary, correct | 19 | A clause moved to the neighbouring verse, and its new place matches Brenton (Saints.Bible numbering) |
| New error | 36 | A mistake this change introduced (listed below) |
| Boundary, wrong | 8 | A clause now sits in the wrong neighbouring verse, and in two places it is printed twice |
| Both wrong | 5 | Wrong before and still wrong, in a different way |
| Unclear | 6 | Ecclesiastes, where the transcription is the only copy of Swete; these need a look at Swete's printed page |

So about 2 in 1,000 Greek OT verses (44 of 26,239) carried an error or misplaced clause that this change introduced.
All but a few were fixed later the same day: see "Fixed later on 17 November" below.
That has to be weighed against the 5,820 verses that moved closer to Rahlfs and the OCR damage removed elsewhere
(section 9 of `AUDIT-2026-11-16.md`).

## Fixed later on 17 November

Once Gemini and ChatGPT had finished editing the Studio, the problems below were fixed. The repairs were measured
with a sandboxed dump of every Greek OT verse, diffed against the build before them, and every changed verse was
checked. Then every Greek OT chapter edition was regenerated, after a backup to
`data/backups/rahlfs-fixes-20261117T191023Z`.

**Already fixed by the other tools' rule changes:** 1 Macc 14:35, 1 Macc 16:10, 2 Chr 2:3, Hos 6:1, Josh 6:17,
Num 16:29 and Prov 31:28.

**Documented repairs of the Swete copies** (`studio/source_repairs.py`; findings 1, 2, 4 and 5). Each repair runs only
while the copy reads exactly as recorded, runs once, and is logged with the chapter. No word is supplied. A wrong word
becomes `[…]`, which casts no vote, so the other copies of Swete decide.
- **Transcription slips:**
  - Misspellings: Σαμονὴλ, σηέρματός, ἤμεθα, μνημόσυνου, Ἰροδάνου, ποιήσετε, κατέιλπεν, ἐξολοθρευθήσεταί, χερίῳ, ἑμοί,
    εὐθέων, ὑμερυψοῦτε, ὀφόμεθα, βσαιλεῖ, lower-case βενιαμεὶν and φοβοῦμαι, and the stray comma in τῷ, Ἀροδεί.
  - Skipped words: 1 Chr 5:13, 1 Kgs 1:51, 1 Kgs 16:15 and Ezek 10:22.
  - The clause skipped in Judg 11:19.
  - Doubled words: Ruth 4:4 and Eccl 9:9.
  - Ruth 4:19's breathings.
  - In Ecclesiastes, where the transcription is the only copy of Swete: 7:22 καρδία and 9:12 καλῷ.
- **OCR words that follow Rahlfs, not Swete:** 3 Kgdms 2:3, 21:25 and 21:32, and two OCR losses (Num 29:36,
  2 Kgs 25:22).
- **Verse divisions moved to Brenton's:**
  - Judg 2:14–15, Song 6:12–7:1, Prov 29:45–46 (Brenton's 31:27, now printed once, in Swete's wording), Eccl 7:24–25,
    8:2–3 and 9:1–2, Sir 1:8–9, and Josh 12:20–22.
  - Dan 3:77–78 exchanged.
  - The transcription's Num 16:36–17:13 renumbered as Brenton numbers them, so 17:1 no longer takes λέγων.
- **Lam 1:1:** Swete Clean lost Swete's prologue in conversion. It is now marked as lost, so the whole prologue is
  printed (as in Swete and Rahlfs), not its first word alone.

**Rule change** (finding 3). A breathing, or a word's letters, that the keyed transcription and the OCR print alike is
Swete's own. It is no longer "corrected" from Brenton by the accent-frequency or transcription-error checks
(`catalog.independent_digitisations`).
- **Examples:** Ἰεροσόλυμα throughout Maccabees; θάλασσαι (Dan 3:77); Σαλούμ (Ezra 10:42); αὐτὴ where Brenton's
  frequency had made it αὕτη (Judg 4:4, 1 Kgs 3:27, Dan 2:44, Ezek 16:48; Rahlfs agrees); ἓν (1 Sam 6:4); εἷς
  (1 Kgs 4:15); ἠσθένησας (Hos 14:2).
- **Limits:** accents and iota subscripts are not protected. The transcription and the OCR share some misaccents
  (Κύριου, Amos 8:11), and a grave/acute difference is checked on the exact marks.

**Effect.**
- **Verses changed:** 117 of 26,236. Every one was checked. 18 moved further from Rahlfs, all expected: Brenton's
  division where Rahlfs divides like Swete, the Rahlfs-patched OCR words removed, and Swete readings that both
  independent copies print.
- **Agreement with Rahlfs:** the mean stays 0.955. Verses identical to Rahlfs rose from 14,014 to 14,024, and verses
  that moved away since the build before the transcription fell from 270 to 247.
- **Boundary scan:** pairs of neighbouring verses where a clause sits in the wrong verse by Brenton's division, or is
  printed twice, fell from 189 (before the transcription) to 131 (at `99ab008`) to 125.
  - Of the 125, 119 were there before the transcription.
  - The other 6 are true repetitions in the text, made visible where the transcription restored words the OCR had
    lost.
  - The list is in `BOUNDARY-SCAN-2026-11-17.json`. Those 119 are older problems, not checked one by one yet.
- **Tests:** 117 tests pass.

**Not fixed, or left on purpose.**
- **Eccl 1:16–17:** Swete and Brenton order the two clauses differently, so no division fits both. Swete's division
  is kept.
- **Eccl 9:11 συνατήσεται:** the transcription and the Brenton e-text share this typo, and no other copy of Swete has
  Ecclesiastes. It needs Swete's printed page.
- **Judg 11:19:** the restored clause has Brenton's spelling of two names (Ἀμοῤῥαίου, Ἐσεβῶν). The OCR copies lost or
  garbled that clause.
- **2 Kgs 25:22:** the restored verb is Brenton's κατέλιπε, without Swete's movable ν.
- **1 Kgs 21:32:** keeps the transcription's Ἁδὲρ (B: ᾿Αδὲρ).
- **Ps 27:1:** the transcription's ano teleia after ἐμοί is gone with its misspelt word.
- **Job 9:20:** prints ᾧ, as before; the right reading is ὦ.
- **Findings 6 and 7** are still open.

## Findings that bear on the Studio's rules

1. **The transcription is not independent of the Brenton e-text everywhere.** The two share rare typos in the same
   verses: σηέρματός (1 Sam 20:42), μνημόσυνου (Exod 28:29), Σαμονὴλ (1 Sam 3:20), Ἰροδάνου (Josh 4:5), βσαιλεῖ
   (3 Kgdms 4:20), συνατήσεται (Eccl 9:11), ὑμερυψοῦτε (Dan 3), ὀφόμεθα (Song 7:1). They also share omissions
   (1 Kgs 1:51, Ezek 10:22). Where they agree against an intact OCR copy of Swete, they are one source, not two. This
   weakens step 1 of `_sister_keep` (the copy another edition shares), the "settled: transcription + Brenton" class of
   the A/B triage, and the corpus-count typo check, since a typo that Brenton shares is not a hapax.
2. **The OCR copies (First1KGreek, Swete Clean) are patched from Rahlfs in places**, for example 2 Kgdms 19,
   3 Kgdms 2 and 21, and 4 Kgdms 13 and 25. They can be recognised by unaccented names (Βερζελλι, Δαυιδ, Σαρουιας)
   and run-together words. There they are not evidence of Swete's text, and they outvoted the transcription where it
   was right (1 Kgs 2:3, 21:25, 21:32).
3. **Brenton's form is imported when the transcription's word only has a wrong accent**, which loses Swete's movable ν
   (συνετήρησε 1 Macc 14:35, ἥρπακε Hos 6:1, ἀπέσταλκέ Num 16:29, ἀνέστησε Prov 31:28). It also brings in Brenton's
   spelling (Σελλοὺμ Ezra 10:42, Ἱεροσολύμων 2 Macc 11:5, θάλασσα Dan 3:77, joined διαπαντὸς τοπρωῒ 2 Chr 2:3). The
   Swete copy's word with its accent repaired should win instead.
4. **The transcription's keying slips win where no OCR copy outvotes them**:
   - a dropped word (1 Kgs 16:15 τὴν, 1 Chr 5:13 καὶ);
   - a skipped clause (Judg 11:19);
   - a doubled word (Josh 6:17 ἐστὶν ἐστὶν, Ruth 4:4, Eccl 9:9 ἡμέραι ἡμέραι);
   - a misspelt word (1 Macc 16:10 τὴς, 2 Kgs 25:22 κατέιλπεν, Num 15:12 ποιήσετε).
5. **Verse boundaries.** In 8 places a clause follows Swete's verse division instead of Brenton's (Ecclesiastes 1:16,
   8:3, 9:1, 9:2; Song 7:1; Judg 2:14) or is printed twice (Prov 31:26–27, Sir 1:8). Num 17:1 took λέγων from the wrong
   verse of the transcription. Lam 1:1 prints the first word of Swete's prologue without the rest.
6. **Two checks on disk that the Studio does not use yet.** Swete's own apparatus inside the First1KGreek TEI shows
   Swete's printed reading at many places where the copies disagree. The Larger Cambridge (Brooke–McLean) OCR prints
   the same Codex Vaticanus for the Octateuch to Tobit, so it is the strongest independent check there.
7. **Normalisations that are policy, not errors:** Δαυείδ → Δαυίδ and ἴδεν/ἴδον → εἶδεν/εἶδον. The reviewers flag
   them again and again; whether to keep them is the owner's decision.

All 270 verdicts, with a one-line reason each, are in `RAHLFS-CHECK-2026-11-17.json` (Rahlfs's own text omitted).

## Verse lists

### New errors (36)

- **1 Chronicles 5:13**: Lost 'καὶ' before Ζοῦε (CSV typo; the same CSV verse also has 'ΣέΒεε'); Swete (F1K text, no apparatus note) reads 'Χιμὰ καὶ Ζοῦε'. κατ᾽ apostrophe change is harmless.
- **1 Kings 16:15**: τὴν dropped after Γαβαὼν on the CSV alone; Swete OCR and the Larger Cambridge B text read ἐπὶ Γαβαὼν τὴν τῶν ἀλλοφύλων.
- **1 Kings 1:51**: Dropped 'ὁ βασιλεὺς' before Σαλωμὼν; Swete (intact OCR text) has 'σήμερον ὁ βασιλεὺς Σαλωμὼν'. The CSV omission matches Brenton (a reading kept from the CSV's Brenton-like base), not Swete. Nothing moved to a neighbour.
- **1 Kings 2:4**: ἐξολοθρευθήσεταί is the CSV/Brenton spelling; Swete (both OCR copies, normal text) prints ἐξολεθρευθήσεταί, as Rahlfs does.
- **1 Maccabees 14:35**: συνετήρησε (Brenton's form, no movable ν) printed against every Swete copy; Swete has συνετήρησεν (OCR). The CSV's 'συνετὴρησεν' has only a wrong accent.
- **1 Maccabees 16:10**: εἰς τὴς Ἰουδαίαν takes a CSV typo (non-word); Swete OCR has τὴν. The other changes (ἔπεσαν, ἐν πυρί·) are fine.
- **1 Samuel 20:42**: σηέρματός is a typo (the Brenton e-text has the same typo); Swete reads σπέρματός.
- **1 Samuel 25:16**: Minor. Restored initial καὶ is right (CSV, Larger Cambridge B), but ἥμεθα → ἤμεθα follows the CSV: Swete OCR (here and at Bar 1:19) and Larger Cambridge print ἥμεθα.
- **1 Samuel 3:20**: Σαμονὴλ is a CSV keying typo (ν for υ; the only such spelling among 148 CSV occurrences); both OCR copies read Σαμουὴλ, which is Swete's text; the digital Brenton has the same typo, so it is not independent support.
- **2 Chronicles 2:3**: θυμιᾷν and the first διὰ παντός are right, but the second phrase became Brenton's joined διαπαντὸς τοπρωῒ καὶ τοδείλης; CSV, OCR and Larger Cambridge read διὰ παντὸς τὸ πρωὶ καὶ τὸ δείλης.
- **2 Maccabees 11:5**: χερίῳ is a CSV typo; Swete has χωρίῳ (OCR; apparatus 'χωριων (sic) A'). NEW also changed Ἰεροσολύμων to Brenton's Ἱεροσολύμων against both Swete copies.
- **2 Samuel 19:28**: Hybrid: NEW keeps the OCR's 'ἐν τῷ δούλῳ σου' but adds the CSV's 'πρὸς' ('…κύριόν μου, πρὸς τὸν βασιλέα·'). Swete (OCR, Swete's 19:27) reads 'πρὸς τὸν κύριόν μου τὸν βασιλέα,'. The CSV's own wording ('ὁ δοῦλός σου … πρὸς τὸν βασιλέα') matches no other witness.
- **Daniel 1:10**: Minor. μή ποτε and πρόσωπα are right, but Swete's speech capital Φοβοῦμαι (OCR) became the CSV's lowercase φοβοῦμαι.
- **Daniel 3:77**: Order is now right: Swete/B prints the seas-and-rivers line before the springs, which puts it at Brenton's 3:77. But NEW prints Brenton's singular θάλασσα; Swete (CSV and Clean OCR) has θάλασσαι. The neighbouring 3:78 also carries the CSV typo ὑμερυψοῦτε.
- **Daniel 3:78**: Verse now holds αἱ πηγαί, matching Brenton's 3:78 (Swete prints it as 3:77), but it adopts ὑμερυψοῦτε, a typo shared by the CSV and the Brenton e-text; Swete OCR ὑπερυψοῦτε. Neighbour 3:77 also took Brenton's θάλασσα for Swete's θάλασσαι.
- **Ecclesiastes 7:22**: Probable CSV slip: κακώσει καρδία σου (dropped ν) on the CSV alone (no OCR); Rahlfs.
- **Ecclesiastes 9:12**: Probable CSV slip: ἀμφιβλήστρῳ καλῷ for κακῷ on the CSV alone (no OCR); Rahlfs.
- **Ecclesiastes 9:9**: The added clause πᾶσαι ἡμέραι … ἀτμοῦ σου (CSV only) is probably B's own reading, but ἡμέραι is printed twice (ἡμέραι ἡμέραι), a probable CSV dittography.
- **Exodus 28:29**: μνημόσυνου is a typo (the Brenton e-text has the same typo); Swete reads μνημόσυνον (OCR). The other two changes are right: the OCR's λήιον/ληίου is a dictionary misreading of λόγιον/λογίου.
- **Ezekiel 10:22**: τοῦ dropped before Χοβάρ on the CSV (shared with the Brenton e-text); Swete OCR and the Sixtine read ἐπὶ τοῦ ποταμοῦ τοῦ Χοβάρ, as the CSV itself does in all seven other Chebar verses.
- **Ezra 10:42**: Σελλοὺμ is Brenton's form, imported against both Swete copies: the OCR reads Σαλούμ (as OLD had) and the CSV Σαλοὑμ, a mis-breathed Σαλούμ; Μαριά is right (CSV; B has Μαριά at Neh 12:2 in CSV and OCR, and the OCR's Μαρμά is a misread).
- **Hosea 6:1**: 'ἥρπακε,' (Brenton's form: no movable ν, extra comma) printed against every Swete copy; Swete has ἥρπακεν (OCR). The CSV's 'ἣρπακεν' has only a wrong accent.
- **Joshua 4:5**: Ἰροδάνου is a CSV keying typo (letters swapped); both OCR copies read Ἰορδάνου (Swete), as does the CSV 43 times elsewhere; the digital Brenton shares the typo.
- **Joshua 6:17**: ἐστὶν printed twice (ὅσα ἐστὶν ἐστὶν), a CSV dittography; OCR and Larger Cambridge: ὅσα ἐστὶν ἐν τῷ οἴκῳ αὐτῆς.
- **Judges 11:19**: Lost clause: Swete reads 'καὶ ἀπέστειλεν Ἰσραὴλ ἀγγέλους πρὸς Σηὼν βασιλέα τοῦ Ἀμορραίου βασιλέα Ἐσεβών, καὶ εἶπεν…' (OCR plus apparatus lemmas), but the CSV skipped 'Ἰσραὴλ ἀγγέλους … Ἐσεβών,'. The additions 'καὶ εἶπεν' and 'ἡμῶν' are right.
- **Judges 21:14**: Minor: Ἰαβεὶς is Swete's, but NEW took the CSV's lower-case βενιαμεὶν (its only lower-case instance among 178); Swete, the OCR and OLD have Βενιαμεὶν.
- **Lamentations 1:1**: Stray 'Καὶ' before Ἄλεφ: the first word of Swete's prologue (a title, 'Καὶ ἐγένετο … καὶ εἶπεν', present in the CSV and F1K) without the rest. Print the whole prologue or none; OLD had none, like Brenton's 1:1.
- **Numbers 15:12**: ἐὰν ποιήσετε adopts a CSV slip; Swete OCR and Larger Cambridge B read ὧν ἐὰν ποιήσητε.
- **Numbers 16:29**: ἀπέσταλκέ (Brenton's form, no movable ν) printed against every Swete copy; Swete has ἀπέσταλκέν (OCR). The CSV's 'ἀπέσταλκὲν' has only a wrong accent.
- **Numbers 17:1**: λέγων taken from the wrong CSV verse (CSV 17:1 = Brenton 17:16 ἐλάλησεν … λέγων); Swete 16:36 (CSV, OCR, Larger Cambridge) reads Καὶ εἶπεν Κύριος πρὸς Μωυσῆν, no λέγων.
- **Numbers 26:26**: Minor: Ἀροδεί and Ἀριηλεί are Swete's, but NEW took the CSV's stray comma after the article (τῷ, Ἀροδεί,); Swete/OCR have τῷ Ἀροδεί,.
- **Proverbs 31:28**: ἀνέστησε is Brenton's form; CSV and both OCR copies read ἀνέστησεν. Moving ἡ δὲ ἐλεημοσύνη αὐτῆς to 31:27 matches Brenton and is fine.
- **Psalms 111:2**: εὐθέων is the CSV/Brenton form; Swete's printed text (both OCR copies) has εὐθείων, as Rahlfs does. Moderate confidence: Swete's note 'ευθιων אT (ευθειων A)' is ambiguous.
- **Psalms 27:1**: μή ποτε is right, but ἐπ᾽ ἐμοί became ἐπ᾽ ἑμοί, a rough-breathing typo shared by the CSV and the Brenton e-text; Swete OCR ἐμοί.
- **Ruth 4:19**: Minor: Ἀμειναδάβ is Swete's, but NEW took two CSV breathing slips: Ἐσρὼν should be Ἑσρὼν (OCR; the CSV has Ἑσρών at 4:18) and the second Ἁρρὰν should be Ἀρρὰν (OCR, the verse's first Ἀρράν, 1 Chr 2:9-10); OLD had both right.
- **Ruth 4:4**: Inserts ἀγχιστεῦσαι, κἀγώ εἰμι from the CSV's dittography (the Brenton e-text has a similar one); Swete OCR and Larger Cambridge B: ὁ δὲ εἶπεν Ἐγώ εἰμι ἀγχιστεύσω.

### Boundary, wrong (8)

- **Ecclesiastes 1:16**: Brenton's 1:16 ends '…καὶ ἔδωκα καρδίαν μου τοῦ γνῶναι σοφίαν καὶ γνῶσιν'. NEW follows Swete's division and puts that clause, with Swete's extra 'καὶ καρδία μου εἶδεν πολλά, σοφίαν καὶ γνῶσιν', in 1:17. Nothing lost or doubled. ἐν τῇ καρδίᾳ and Ἐγὼ ἰδοὺ are Swete readings.
- **Ecclesiastes 8:3**: 'Μὴ σπουδάσῃς' moved to the end of 8:2 (Swete/Rahlfs division); Brenton starts 8:3 with it. Nothing lost or doubled. θελήσει is B's spelling.
- **Ecclesiastes 9:1**: ματαιότης ἐν τοῖς πᾶσιν now ends 9:1 (Swete/CSV division); Brenton begins 9:2 with it. Nothing lost or doubled. Dropping αἱ before ἐργασίαι is fine (Rahlfs, Sinaiticus agree).
- **Ecclesiastes 9:2**: 'Ματαιότης ἐν τοῖς πᾶσιν' moved to the end of 9:1 (Swete's division); Brenton and Rahlfs both start 9:2 with it. Not lost or doubled.
- **Judges 2:14**: NEW splits the clause: ἐν πᾶσιν οἷς ends 2:14 but ἐξεπορεύοντο. opens 2:15. Brenton has the whole clause in 2:14; Swete (CSV, OCR, Larger Cambridge) has all of it in 2:15. Nothing lost or doubled.
- **Proverbs 31:26**: 'τὸ στόμα δὲ ἀνοίγει … ἡ δὲ ἐλεημοσύνη αὐτῆς' belongs to Brenton's 31:27, and NEW's 31:27 prints it again in Brenton's wording ('σοφῶς καὶ νομοθέσμως. Ἡ δὲ ἐλεημοσύνη αὐτῆς'), so it appears twice. OLD already printed the first half twice.
- **Sirach 1:8**: 'Κύριος' added at the end of 1:8 (the CSV's verse split) while 1:9 still begins 'Κύριος αὐτὸς ἔκτισεν', so Κύριος is printed twice. Brenton (and Swete per F1K) has it only in 1:9.
- **Song of Songs 7:1**: 'Τί ὄψεσθε ἐν τῇ Σουμανείτιδι; … παρεμβολῶν.' moved to 7:2 (Swete's 7:1 starts there); Brenton keeps it in 7:1. Not lost or doubled. Σουμανεῖτις is Swete's. Separately, ὀφόμεθα in both OLD and NEW is a typo: Swete has ὀψόμεθα.

### Both wrong (5)

- **1 Kings 21:25**: Change right: τῆς φωνῆς αὐτοῦ (CSV, Brenton, Larger Cambridge B; the OCR in 3 Kgdms 21 is Rahlfs-tinged). Still not Swete: κατὰ τὴν ἵππον should be κατὰ τὸν ἵππον (CSV + Larger Cambridge).
- **1 Kings 21:32**: Change right: ψυχὴ ἡμῶν and ὁ ἀδελφός μού ἐστιν (CSV, confirmed by the Larger Cambridge B text). Still not Swete: σάκκους ἐπὶ τὰς ὀσφύας should be περὶ (CSV + Larger Cambridge), and Ἁδὲρ has the CSV's rough breathing (B text ᾿Αδὲρ).
- **1 Kings 2:3**: Change right: τὴν dropped and ἵνα συνήσεις (CSV = Larger Cambridge B). Still not Swete: NEW keeps κυρίου τοῦ from the Rahlfs-copied OCR; Swete/B read καὶ φυλάξεις φυλακὴν θεοῦ σου.
- **2 Kings 25:22**: OLD lacked the verb (OCR loss); NEW has the CSV typo κατέιλπεν; Swete/Larger Cambridge: οὓς κατέλιπεν.
- **Numbers 29:36**: OLD lost the words (OCR); NEW has the CSV's καρπώματα Κυρίου·, but the Larger Cambridge B text reads καρπώματα τῷ Κυρίῳ (Brenton the same); probable CSV error.

### Unclear (6)

- **Ecclesiastes 10:17**: σύ dropped on the CSV alone (no OCR); Sixtine/Brenton, Sinaiticus and Rahlfs read. Needs the scan.
- **Ecclesiastes 11:9**: καρδίας σου dropped on the CSV alone (no OCR); Sixtine/Brenton and Sinaiticus (both with the B-type ἄμωμος … μή) and Rahlfs. Needs the scan.
- **Ecclesiastes 2:6**: ξύλα dropped on the CSV alone (no OCR); Sixtine/Brenton, Sinaiticus and Rahlfs have. Needs the scan.
- **Ecclesiastes 4:9**: οἱ dropped before δύο on the CSV alone (no OCR); Sinaiticus, Rahlfs and Brenton. Needs the scan.
- **Ecclesiastes 5:19**: οὐκ ἄλλα for οὐ πολλά rests on the CSV alone (no OCR); not a mechanical slip, but Sinaiticus, Sixtine/Brenton and Rahlfs. Needs the scan.
- **Ecclesiastes 8:15**: Restored τοῦ φαγεῖν is fine (Rahlfs, Sinaiticus), but ὡς δ᾽ οὐκ ἔστιν for ὅτι οὐκ ἔστιν rests on the CSV alone (no OCR) and reads oddly. Needs the scan.

### Boundary, correct (19)

- **1 Chronicles 28:14**: 'λυχνιῶν τὴν ὁλκὴν ἔδωκεν αὐτῷ' moved from 28:15 (Swete's division) into 28:14 as in Brenton; 28:15 is now just 'καὶ τῶν λύχνων.'; nothing lost or doubled.
- **1 Chronicles 28:15**: λυχνιῶν τὴν ὁλκὴν ἔδωκεν αὐτῷ now ends 28:14 as in Brenton (Swete/B print it in v15); nothing lost or doubled; OCR garble λύχναων → λύχνων (CSV, Larger Cambridge).
- **1 Samuel 9:25**: καὶ ἐκοιμήθη moved from 9:26 into 9:25, as in Brenton, the CSV and Larger Cambridge; NEW 9:26 no longer has it; Βαμὰ fixes OCR βᾶμά.
- **2 Samuel 23:37**: Ἁδαοὶ ἀπὸ χειμάρρων, Γαδαβιὴλ υἱὸς τοῦ Ἀραβωθαίου (Swete/B print it after v39 as vv30-31; OLD had it at the end of 23:39) now sits in 23:37, Brenton's verse (37a-b); not doubled; within the verse it precedes Ἐλειὲ, whereas Brenton puts it after.
- **Isaiah 32:14**: πόλις πλουσία moved from the end of 32:13 (Swete: CSV + OCR) to the start of 32:14, as in Brenton; not doubled (NEW 32:13 lacks it).
- **Job 16:7**: καὶ ἐπελάβου μου moved from 16:8 into 16:7, as in Brenton (and the CSV's matching verse); NEW 16:8 no longer has it.
- **Job 16:8**: 'καὶ ἐπελάβου μου·' now ends 16:7, as in Brenton (whose 16:8 starts 'Εἰς μαρτύριον'); it appears once.
- **Numbers 15:1**: 'Λάλησον τοῖς υἱοῖς Ἰσραὴλ' moved from 15:2 (Swete's division) into 15:1 as in Brenton; Ἰσραὴλ is restored (the OCR dropped it). It appears once.
- **Numbers 15:2**: Counterpart of 15:1: 15:2 now begins 'καὶ ἐρεῖς', as in Brenton. κατοικήσεως is restored (apparatus 'κατοικησεως] κατασχεσεως A').
- **Psalms 77:34**: ὤρθριζον πρὸς τὸν θεόν moved to 77:35, where Brenton has it; not doubled.
- **Psalms 77:35**: 'ὤρθριζον πρὸς τὸν θεόν·' moved from 77:34 (Swete's division) to 77:35, as in Brenton; 77:34 now ends 'καὶ ἐπέστρεφον καὶ'. It appears once.
- **Psalms 77:60**: οὗ κατεσκήνωσεν ἐν ἀνθρώποις moved to 77:61 as in Brenton; not doubled; OCR garble σκήναωμα → σκήνωμα.
- **Psalms 77:61**: 'οὗ κατεσκήνωσεν ἐν ἀνθρώποις·' moved from 77:60 to 77:61, as in Brenton, and appears once. αὐτοῦ is Swete's reading (apparatus 'αυτου] αυτων אRT').
- **Sirach 23:7**: The heading Παιδεία στόματος moved from the end of 23:6 to the head of 23:7, where Brenton prints its heading (before v7); not doubled.
- **Sirach 30:25**: καὶ ὡς τρυγῶν ἐπλήρωσα ληνόν moved to 30:26, as in Brenton; not doubled.
- **Sirach 30:26**: 'καὶ ὡς τρυγῶν ἐπλήρωσα ληνόν.' moved from 30:25 (Swete's division) to 30:26, as in Brenton; it appears once.
- **Sirach 45:12**: ὡραῖα moved from the head of 45:13 (Swete OCR, Sinaiticus) to the end of 45:12 as in Brenton; not doubled; minor: it now follows the full stop (κοσμούμενα. ὡραῖα).
- **Wisdom of Solomon 4:14**: OCR garbles fixed (Κυρίῳ, ἔσπευσεν, πονηρίας) and οἱ δὲ λαοὶ ἰδόντες … τὸ τοιοῦτο moved to 4:15 as in Brenton; not doubled.
- **Wisdom of Solomon 4:15**: 'οἱ δὲ λαοὶ ἰδόντες … τὸ τοιοῦτο,' moved from 4:14 (Swete's division) to 4:15, as in Brenton, and appears once. The OCR garbles (ταῖς, αὐταῶ, αὐποῦ) are corrected.
