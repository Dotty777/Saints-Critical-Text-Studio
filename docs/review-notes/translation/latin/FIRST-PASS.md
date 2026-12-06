# Latin–English review across the 70-book Saints canon

The first passage review found three English expressions that can change what readers understand. In Joshua 6:17, “anathema to the Lord” can suggest that the Lord finds the city repugnant. In Leviticus 19:15 and Matthew 22:16, a literal rendering of *persona* obscures the point about impartiality. In Genesis 1:20–24, the subjects described as *anima vivens* include aquatic and land animals. Specific proposals follow. Each retains the adopted Latin.

## Editions and coverage

The critical edition and working English are pinned to `486dbb8d`, under `Saints-Latin-Critical-Text` and `Saints-English-Critical-Text/Saints-Latin-English-Critical-Text`. The earlier English is `618988b3:Saints-English-Critical-Text/Latin-English/<book>/verses.json`. All references below use native Latin chapter and verse. In the chapter JSON, `critical_text` supplies the adopted Latin and `apparatus` records alternative readings. Each English proposal below compares the earlier wording with the chapter draft for the same Latin.

| Corpus-wide check | Result |
| --- | ---: |
| Books, chapter pairs, verse pairs | 70 / 1,298 / 34,952 |
| Unpaired chapter, missing or duplicate verse number within a pair | 0 |
| Empty English rows | 0 |
| English rows whose embedded Latin differs verbatim from the adopted Latin | 0 |
| Adopted Latin rows with text for the chapter's named numbering-anchor witness | 34,952 |
| Normalized Latin wording differs from that recorded witness | 0 |
| Earlier English matches anchored to a unique normalized Latin passage in the same book | 33,395 |
| Of those matches, same normalized English wording | 880 |
| Selected Latin cardinal tokens missing their recognized English equivalent | 0 |
| Rows flagged for unusually short English / possible missing negative | 11 / 34 |
| Contextual lexical candidate hits across five paired rules | 38 |

The 1,557 verses without a unique earlier match require another alignment method. The script does not attach earlier English by bare verse number. Normalization lowercases, expands *æ* and *œ* and tokenizes words, so the witness comparison does not verify punctuation, capitalization or sigla. The recorded anchor is an edition witness in the project data. Agreement with it measures consistency and cannot establish agreement among independent manuscripts.

The cardinal screen checks a selected list of invariable words including *septem, octo, quadraginta* and *centum*. It accepts “eighteen” for *decem et octo*. It does not test all inflected numerals, totals, ordinals, or whether each number attaches to the right object. The length and negation flags are candidates for reading. For example, Numbers 31:22 names six metals in both texts despite the Latin's repeated *et*. Revelation 2:21 expresses *non vult* with “is unwilling.” Neither example needs a correction.

## Editorial decisions for peer review

| Native reference | Proposed English or decision | Evidence |
| --- | --- | --- |
| Genesis 1:6, 8 | Keep “expanse” in the running text if the approved register favors it. Preserve “firmament” as the earlier rendering in the lexical note. | *Firmamentum* stands between the waters in v. 6 and receives the name *Cælum* in v. 8. The two verses have no variation unit in the Latin apparatus. “Vault” is also possible; the precise physical picture is an interpretive decision. |
| Genesis 1:20–21, 24 | At v. 20 use “living things that creep” in place of “creeping creatures with living soul.” At v. 21 use “every living, moving creature.” At v. 24 use “Let the earth bring forth living creatures according to their kinds.” | The waters bring forth the creatures in vv. 20–21. Livestock, creeping things and wild animals identify the collective referent of *animam viventem* in v. 24. All three earlier English verses supply usable wording. At v. 21 the edition adopts *motabilem* for movement. Amiatinus has *mutabilem*, “changeable,” as an apparatus reading. No pertinent variant appears at vv. 20 or 24. |
| Genesis 1:30 | Consider “everything that moves on the earth and has life in it” for the clause ending *in quibus est anima vivens*. | The clause describes the recipients of food. “Has life in it” expresses the relation while avoiding the extra breath metaphor in the earlier “has living breath.” The verse has no recorded apparatus unit. Keep decisions for human or explicitly theological uses of *anima* separate. |
| Numbers 21:3 and Judges 1:17 | Render *Horma, id est, anathema* as “Hormah, that is, ‘Devoted to Destruction.’” | Both verses explain a place-name. The vow in Numbers 21:2 explicitly names destruction of cities. The working draft leaves “anathema” as the gloss, while the earlier edition explains it. No recorded variant changes this word in either verse. |
| Joshua 6:17 | Prefer the earlier “Let this city and everything in it be devoted to the Lord for destruction.” Keep the stated exception for Rahab and those with her, and v. 19's separate instruction for the metals. | *Sit … anathema … Domino* belongs to the order governing the city in vv. 16–21. In v. 19 the metals are consecrated and deposited in the treasury. The current “be anathema to the Lord” can be read as “be abhorrent to the Lord.” Verse 17 has no recorded apparatus unit. |
| Leviticus 19:15 | Restore “Do not favor the poor or show deference to the powerful.” | The preceding prohibition on unjust judgment and the concluding command to judge justly interpret *non consideres personam pauperis, nec honores vultum potentis*. The draft's “do not regard the person of the poor” can sound like a command to disregard poor people. The *Non/nec* variant does not alter the prohibition. |
| Isaiah 42:16–17 | In v. 16 use “I have done these things for them.” In v. 17 render *confundantur confusione* as “let them be utterly put to shame.” | In v. 16 the promised acts of guiding, lighting, and straightening supply the sense of *hæc verba feci*. The earlier English captures the sense; the working “these words I have done” obscures it. In v. 17 humiliation follows reliance on idols. The repeated root intensifies the shame. Keep the jussive *confundantur*. No recorded variant affects the proposed clauses. |
| Matthew 22:16 | For the end of the verse, “You are swayed by no one, for You show no regard for people's standing.” | The Herodians and Pharisees flatter Jesus before their question about Caesar. *Non enim respicis personam hominum* explains *non est tibi cura de aliquo*. Both earlier and current renderings can sound as though Jesus is indifferent to people. Old Latin d reads *ad faciem* in place of *personam* in the apparatus. |
| Luke 13:2–5 | In v. 4 use “Do you think they were more guilty than anyone else living in Jerusalem?” Add a note, “Literally, greater debtors,” if preserving the debt metaphor is important to the edition. Retain “eighteen.” | *Debitores* parallels *peccatores* in v. 2, and the response calls for repentance in vv. 3 and 5. “Debtors beyond all the people” in the draft and “more in debt” in the earlier edition both invite a financial reading here. The source retains the distinction between the two nouns. |
| Hebrews 12:19 | Render *excusaverunt se, ne eis fieret verbum* as “those who heard it begged to be spared another word.” | The request concerns further speech; v. 20 explains that they could not bear what was being said. The draft and earlier English both say “excused themselves,” which now suggests politely leaving or making an excuse. No apparatus unit is recorded at v. 19. |

These are passage-level recommendations. Some recover the earlier English, some retain the working draft and some propose a third wording. They have not been applied to the edition or approved for publication.

## Reproduce the checks

From the repository or this worktree, run:

```powershell
python docs/review-notes/translation/latin/scan.py
python docs/review-notes/translation/latin/scan.py --show idiom --limit 50
python docs/review-notes/translation/latin/scan.py --show negation --limit 40
```

The script reads pinned Git blobs through a single batch reader and never writes edition files. The full dataset was screened mechanically. Individual contextual recommendations above come from reading the indicated Latin, English and available apparatus.
