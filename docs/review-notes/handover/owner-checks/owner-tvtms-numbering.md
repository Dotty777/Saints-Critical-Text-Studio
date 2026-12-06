# Owner anchors for the TVTMS Sirach repair (owner-verified with the pinned raw TVTMS file and the bundled editions)

Quoted from the owner:
> Saints 31:12 keeps native Greek 34:12 and aligns whole Latin 31:12+13. Raw TVTMS uses Greek 31:12 and gives Latin
> 31:12-13 (condensed line 3223, expanded 23528-23530). Saints 32:5 keeps native Greek 35:5 and aligns Latin 32:7.
> Raw TVTMS uses Greek 32:5 and gives Latin 32:7 (condensed 3241, expanded 23660). At 2bebbc3 the TVTMS opinion refers
> to unrelated Latin 34:12 and 35:8, respectively. The base has 87 flagged rows across those chapters, so preserve
> genuine residual differences outside the 70 verified alignments. Useful control: Sirach 31:19 still has TVTMS Latin
> 31:22+23 versus the Studio landing only on 31:22.

Main-session check of the cited lines in the pinned file (S/build/tvtms/TVTMS.txt, 29,896 lines): line 3223 is
`SubdividedVerse Sir.31:12 -> Sir.31:12-13 | Sir.31:12 | Sir.31:13`; line 3241 is `OneToOne Sir.32:4-6 -> Sir.32:6-8`;
lines 23528-23530 are the Latin rows 31:12-13 -> 31:12 (Concatenation), 31:12 -> 31:12!a, 31:13 -> 31:12!b; line 23660 is
Latin 32:7 -> 32:5 (Renumber verse). All as the owner cites.

MANDATORY CHECKS (repairer: make them hold; verifiers: run them, and report any failure as a MAJOR problem):
A1. Saints Sirach 31:12 Latin: the TVTMS opinion agrees with the Studio (whole Latin 31:12 + 31:13); not
    mapping_sources_disagree; no reference to Latin 34:12.
A2. Saints Sirach 32:5 Latin: the TVTMS opinion agrees with the Studio (Latin 32:7); not mapping_sources_disagree; no
    reference to Latin 35:8.
A3. Control, Saints Sirach 31:19 Latin: TVTMS gives Latin 31:22+23 while the Studio lands only on 31:22. This is a
    GENUINE residual difference and must STAY flagged (mapping_sources_disagree or the existing partial / span rule).
A4. Count: the base (2bebbc3) has 87 flagged rows across Saints Sirach 31-33 Latin. Exactly the 70 verified
    alignments may be cleared; every other flagged row in those chapters must be accounted for row by row (still flagged,
    or cleared with a stated reason the verifier can check). Report the before / after list.
