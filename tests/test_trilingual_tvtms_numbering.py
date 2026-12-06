"""Round C numbering repairs of the trilingual layer: the TVTMS second opinion (N2) and the placement of
source-only rows (N3).

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported (AGENTS.md invariant 1).  Groups:

* synthetic: a small TVTMS file (group and long-verse 'Concatenation' rows on the source and the target side,
  rows that fail their tests in the source and in the target stream, a chapter whose end a row of a missing verse
  contradicts, chapters without rows, a forced-column row that fails its test, Sirach's renumbered block) on
  made-up inventories: ``Tvtms.convert(per_verse=True)``, ``Tvtms.opinion_exclusions``, ``Tvtms.opinion_chapters``,
  ``Tvtms.opinion_chapter_marks``, ``Tvtms.opinion_long_verses_kept``, ``Tvtms.failed_target_rows``,
  ``Tvtms.opinion_target_exclusions``, ``Tvtms.forced_failed_keys``, ``Tvtms.renumbered_blocks``,
  ``Correspondence.identity_withheld`` and ``mapping_opinion(...).parameters()``;
* real tables (the vendored compact TVTMS file and the pinned ``studio.lexica.versification`` tables, code and
  committed data only): the Saints verses whose status changed (Jer 30:6 and 30:1 Hebrew, Rev 12:18 Latin,
  1 Sam 20:42 / 21:1, Exod 38:19, Sir 36:1 and 30:25 Latin, Esther and Ps 15:11 Latin, Sir 5:6 Latin), those
  that must not change (Sir 11:19 Latin, the long verses 3 Kgdms 2:35, 2:46 and 5:1, Theodotion Dan 4 read
  through its forced column), why each chapter is marked, the owner checks A1-A4 on Saints Sir 31-33 Latin
  (Swete's transposed block read in TVTMS's 'Greek' chapters 31-33; the reverse into the Studio Greek then gives no
  verse for Latin Sir 34:1-36:12, and says why), the known limits (Exod 40:8, Sir 44:22 Latin),
  and ``before_saints`` of every pinned source-only row (which follows the source order).

Run:  python3 -B -m unittest tests.test_trilingual_tvtms_numbering -v
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_tvtms_numbering_")
os.environ["CTS_DATA_DIR"] = os.path.join(_SANDBOX, "data")
os.environ["CTS_OUTPUT_ROOT"] = os.path.join(_SANDBOX, "out")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio.lexica import versification as vf  # noqa: E402
from studio.trilingual import mapping as M  # noqa: E402
from studio.trilingual.refs import STATUS_ALIGNED, STATUS_UNCERTAIN  # noqa: E402
from studio.trilingual.versions import tvtms  # noqa: E402


def tearDownModule():
    shutil.rmtree(_SANDBOX, ignore_errors=True)


_HEAD = "SourceType\tSourceRef\tStandardRef\tAction\tNoteMarker\tReversification Note\tVersification Note" \
        "\tAncient Versions\tTests"


def _row(types: str, src: str, std: str, action: str, tests: str) -> str:
    return "\t".join((types, src, std, action, "Acd.", "", "", "", tests))


# Made-up rows shaped like the real ones (1 Sam 20:42-21:1, 3 Kgdms 2:35, Swete's Jer 30, Latin Sir 5:6-9 and
# 11:19-20, the Clementine Ps 15); the tests name chapter ends of the made-up inventories below.
SNIPPET = "\n".join([
    "TVTMS synthetic test file (round C numbering)",
    "#DataStart(Condensed)\t\t\t",
    "$Section (in Eng refs)\tEnglish KJV\tHebrew\tLatin\tGreek",
    "#DataEnd(Condensed)\t\t\t",
    "#DataStart(Expanded)\t\t\t\t\t\t\t\t",
    _HEAD,
    _row("Eng-KJV", "1Sa.20:42", "1Sa.20:42", "Keep verse", "1Sa.20:42=Exist"),
    _row("Hebrew+Greek", "1Sa.20:42-21:1", "1Sa.20:42", "Concatenation", "1Sa.20:42=Exist & 1Sa.20:42=Last"),
    _row("Hebrew+Greek", "1Sa.20:42", "1Sa.20:42!a", "Renumber verse", "1Sa.20:42=Exist & 1Sa.20:42=Last"),
    _row("Hebrew+Greek", "1Sa.21:1", "1Sa.20:42!b", "DividedPrev verse", "1Sa.21:1=Exist & 1Sa.20:42=Last"),
    _row("Latin", "1Sa.20:42-43", "1Sa.20:42", "Concatenation", "1Sa.20:42=Exist & 1Sa.20:43=Last"),
    _row("Latin", "1Sa.20:42", "1Sa.20:42!a", "Renumber verse", "1Sa.20:42=Exist & 1Sa.20:43=Last"),
    _row("Latin", "1Sa.20:43", "1Sa.20:42!b", "DividedPrev verse", "1Sa.20:43=Exist & 1Sa.20:43=Last"),
    # a long verse: one Greek verse holding several standard verses; its tests fail on the made-up inventory
    _row("Greek", "1Ki.2:35", "1Ki.2:35; 3:1; 9:24", "Concatenation", "1Ki.2:35=Exist & 1Ki.4:19=Last"),
    _row("Greek", "1Ki.2:8", "1Ki.2:8", "Keep verse", "1Ki.2:8=Exist & 1Ki.4:19=Last"),
    # the only test-failed verse of its chapter is a long verse: it keeps its opinion and still marks chapter 3
    _row("Greek", "1Ki.3:1", "1Ki.3:1; 9:16", "Concatenation", "1Ki.3:1=Exist & 1Ki.4:19=Last"),
    # rows numbering another edition (its chapters 30 and 31 end at 16 and 4; the made-up Studio Greek's at 20
    # and 3)
    _row("Greek", "Jer.30:6", "Jer.49:28", "Renumber verse*", "Jer.30:6=Exist & Jer.30:16=Last"),
    _row("Greek", "Jer.31:2", "Jer.48:2", "Renumber verse*", "Jer.31:2=Exist & Jer.31:4=Last"),
    # rows of verses the made-up Studio Greek lacks: TVTMS's chapter 32 ends at 12, the Studio Greek's at 10 (the
    # chapter is marked); 49:30 fails only another chapter's end (chapter 49 is not marked)
    _row("Greek", "Jer.32:12", "Jer.25:12", "Renumber verse*", "Jer.32:12=Exist & Jer.32:12=Last"),
    _row("Greek", "Jer.49:30", "Jer.49:30", "Renumber verse*", "Jer.49:30=Exist & Jer.31:4=Last"),
    # target side: the made-up Clementine Ps 15 ends at 10, so the Latin rows for 15:10-11 fail their tests
    _row("Greek", "Psa.15:10", "Psa.16:10", "Renumber verse", "Psa.15:10=Exist & Psa.15:11=Last"),
    _row("Greek", "Psa.15:11", "Psa.16:11", "Renumber verse", "Psa.15:11=Exist & Psa.15:11=Last"),
    _row("Latin", "Psa.15:10", "Psa.16:10", "Renumber verse", "Psa.15:10=Exist & Psa.15:11=Last"),
    _row("Latin", "Psa.15:11", "Psa.16:11", "Renumber verse", "Psa.15:11=Exist & Psa.15:11=Last"),
    # target-side group rows: Latin 5:6-9 said to be standard 5:6, while the own rows of 5:8-9 make them 5:7;
    # Latin 11:19 has no row of its own; no Latin row names standard 35:18!c
    _row("Greek", "Sir.5:6", "Sir.5:6", "Keep verse", "Sir.5:6=Exist"),
    _row("Latin", "Sir.5:6-9", "Sir.5:6", "Concatenation", "Sir.5:6=Exist"),
    _row("Latin", "Sir.5:6", "Sir.5:6!a", "Renumber verse", "Sir.5:6=Exist"),
    _row("Latin", "Sir.5:7", "Sir.5:6!b", "DividedPrev verse", "Sir.5:7=Exist"),
    _row("Latin", "Sir.5:8-9", "Sir.5:7", "Concatenation", "Sir.5:8=Exist"),
    _row("Latin", "Sir.5:8", "Sir.5:7!a", "Renumber verse", "Sir.5:8=Exist"),
    _row("Latin", "Sir.5:9", "Sir.5:7!b", "DividedPrev verse", "Sir.5:9=Exist"),
    _row("Greek", "Sir.11:19", "Sir.11:19", "Keep verse", "Sir.11:19=Exist"),
    _row("Latin", "Sir.11:19-20", "Sir.11:19", "Concatenation", "Sir.11:19=Exist"),
    _row("Latin", "Sir.11:20", "Sir.11:19!b", "DividedPrev verse", "Sir.11:20=Exist"),
    _row("Latin", "Sir.11:21", "Sir.11:20", "Renumber verse", "Sir.11:21=Exist"),
    _row("Greek", "Sir.35:21", "Sir.35:18!c", "DividedPrev verse", "Sir.35:21=Exist"),
    _row("Latin", "Sir.35:22-23", "Sir.35:18", "Concatenation", "Sir.35:22=Exist"),
    _row("Latin", "Sir.35:22", "Sir.35:18!a", "Renumber verse", "Sir.35:22=Exist"),
    _row("Latin", "Sir.35:23", "Sir.35:18!b", "DividedPrev verse", "Sir.35:23=Exist"),
    # a forced column (Studio-Greek reads Daniel 4 in the KJV column): the made-up Greek Dan 3 ends at 97, so the
    # row's test fails; it is recorded, not excluded
    _row("Eng-KJV", "Dan.4:1", "Dan.4:1", "Keep verse", "Dan.4:1=Exist & Dan.3:30=Last"),
    # Sirach's transposed block (Stream.renumbered): Swete's 34:v, 35:v, 36:1-15 are TVTMS Greek 31:v, 32:v, 33:v;
    # the Greek 32:5 row's test, renumbered 'Sir.35:23=Last', fails on the made-up Greek 35 (24 verses)
    _row("Eng-KJV+Greek", "Sir.31:12", "Sir.31:12", "Keep verse", "Sir.31:12=Exist & Sir.31:31=Last"),
    _row("Latin", "Sir.31:12-13", "Sir.31:12", "Concatenation", "Sir.31:12=Exist & Sir.31:42=Last"),
    _row("Latin", "Sir.31:12", "Sir.31:12!a", "Renumber verse", "Sir.31:12=Exist & Sir.31:42=Last"),
    _row("Latin", "Sir.31:13", "Sir.31:12!b", "DividedPrev verse", "Sir.31:13=Exist & Sir.31:42=Last"),
    _row("Eng-KJV+Greek", "Sir.32:5", "Sir.32:5", "Keep verse", "Sir.32:5=Exist & Sir.32:23=Last"),
    _row("Latin", "Sir.32:7", "Sir.32:5", "Renumber verse", "Sir.32:7=Exist & Sir.32:28=Last"),
    "#DataEnd(Expanded)\t\t\t",
])


def _verses(n: int) -> frozenset:
    return frozenset(range(1, n + 1))


_GREEK = {"1-samuel": {20: _verses(42), 21: _verses(15)},
          "1-kings": {2: _verses(46), 3: _verses(28), 4: _verses(34), 9: _verses(28)},
          "jeremiah": {30: _verses(20), 31: _verses(3), 32: _verses(10), 49: _verses(28)},
          "psalms": {15: _verses(11)},
          "sirach": {5: _verses(15), 11: _verses(34), 31: _verses(31), 32: _verses(23), 34: _verses(31),
                     35: _verses(24), 36: _verses(31)},
          "daniel": {3: _verses(97), 4: _verses(37)}}
_HEBREW = {"1-samuel": {20: _verses(42), 21: _verses(16)},
           "1-kings": {2: _verses(46), 3: _verses(28), 4: _verses(20), 9: _verses(28)},
           "jeremiah": {25: _verses(38), 30: _verses(24), 31: _verses(40), 48: _verses(47), 49: _verses(39)},
           "psalms": {16: _verses(11)}}
_LATIN = {"1-samuel": {20: _verses(43), 21: _verses(15)},
          "1-kings": {2: _verses(46), 3: _verses(28), 4: _verses(34), 9: _verses(28)},
          "jeremiah": {25: _verses(38), 30: _verses(24), 31: _verses(40), 48: _verses(47), 49: _verses(39)},
          "psalms": {15: _verses(10)},
          "sirach": {5: _verses(18), 11: _verses(36), 31: _verses(42), 32: _verses(28), 35: _verses(26)}}
INVENTORIES = {"greek": _GREEK, "hebrew": _HEBREW, "latin": _LATIN}


class PerVerseSyntheticTests(unittest.TestCase):
    def setUp(self):
        self.t = tvtms.Tvtms(tvtms.parse_tvtms_text(SNIPPET), inventories=INVENTORIES)

    def test_group_concatenation_is_left_out_per_verse(self):
        t = self.t
        # read as a group: Greek 20:42 and 21:1 TOGETHER are standard 20:42, so each names both MT verses
        for v in ((20, 42), (21, 1)):
            self.assertEqual(t.convert("Studio-Greek", "Studio-Hebrew", "1-samuel", *v).pairs, [(20, 42), (21, 1)])
        # per verse: each verse's own row (20:42 -> 20:42!a, 21:1 -> 20:42!b) decides
        self.assertEqual(t.convert("Studio-Greek", "Studio-Hebrew", "1-samuel", 20, 42, per_verse=True).pairs,
                         [(20, 42)])
        self.assertEqual(t.convert("Studio-Greek", "Studio-Hebrew", "1-samuel", 21, 1, per_verse=True).pairs,
                         [(21, 1)])
        # on the target side too: the Latin part b of standard 20:42 is Latin 20:43 alone, not its group
        self.assertEqual(t.convert("Studio-Greek", "Studio-Latin", "1-samuel", 21, 1).pairs, [(20, 42), (20, 43)])
        self.assertEqual(t.convert("Studio-Greek", "Studio-Latin", "1-samuel", 21, 1, per_verse=True).pairs,
                         [(20, 43)])
        self.assertEqual(t.convert("Studio-Greek", "Studio-Latin", "1-samuel", 20, 42, per_verse=True).pairs,
                         [(20, 42)])

    def test_long_verse_and_lone_group_rows_are_kept(self):
        t = self.t
        # a 'Concatenation' row of ONE source verse is not a group row: per verse it still names every verse
        got = t.convert("Studio-Greek", "Studio-Hebrew", "1-kings", 2, 35, per_verse=True).pairs
        self.assertEqual(got, t.convert("Studio-Greek", "Studio-Hebrew", "1-kings", 2, 35).pairs)
        self.assertEqual(got, [(2, 35), (3, 1), (9, 24)])
        # a group row with no row of the verse's own is all there is: kept (Latin standard 20:42 read whole)
        lone = tvtms.Tvtms(tvtms.parse_tvtms_text("\n".join(
            [ln for ln in SNIPPET.split("\n") if not ln.startswith("Latin\t1Sa.20:42\t")
             and not ln.startswith("Latin\t1Sa.20:43\t")])), inventories=INVENTORIES)
        self.assertEqual(lone.convert("Studio-Latin", "Studio-Hebrew", "1-samuel", 20, 43, per_verse=True).pairs,
                         [(20, 42), (21, 1)])

    def test_target_side_group_rows(self):
        """On the target side each verse's own rows decide whether it holds the standard verse (or part) looked
        up; a group row stands where the verse has no own row, or where nothing else would answer."""
        t = self.t

        def lat(c, v, per_verse=True):
            return t.convert("Studio-Greek", "Studio-Latin", "sirach", c, v, per_verse=per_verse).pairs

        # 'Latin Sir.5:6-9 -> Sir.5:6' read whole adds Latin 5:8-9, whose own rows make them standard 5:7
        self.assertEqual(lat(5, 6, per_verse=False), [(5, 6), (5, 7), (5, 8), (5, 9)])
        self.assertEqual(lat(5, 6), [(5, 6), (5, 7)])
        # Latin 11:19 has no row of its own: the group row stands for it
        self.assertEqual(lat(11, 19), [(11, 19), (11, 20)])
        # no Latin row names standard 35:18!c: the group Latin 35:22-23 holds it (TVTMS's own Greek 35:21; the
        # Studio Greek reads its 35:21 in the renumbered block, as Greek 32:21)
        self.assertEqual(t.convert("Greek", "Studio-Latin", "sirach", 35, 21, per_verse=True).pairs,
                         [(35, 22), (35, 23)])

    def test_failed_target_rows(self):
        """A conversion that reads a test-failed row of the target stream (the made-up Clementine Ps 15 ends at 10,
        TVTMS's Latin rows for 15:10-11 assume 11 verses): no opinion in that language only."""
        t = self.t
        conv = t.convert("Studio-Greek", "Studio-Latin", "psalms", 15, 11, per_verse=True)
        self.assertEqual(t.failed_target_rows(conv, per_verse=True), (("Psa", 15, 11),))
        conv = t.convert("Studio-Greek", "Studio-Hebrew", "psalms", 15, 11, per_verse=True)
        self.assertEqual((conv.pairs, t.failed_target_rows(conv, per_verse=True)), ([(16, 11)], ()))
        self.assertEqual(t.opinion_target_exclusions("latin"),
                         {("Psa", 15, 10): (("Psa", 15, 10),), ("Psa", 15, 11): (("Psa", 15, 11),)})
        self.assertEqual(t.opinion_target_exclusions("hebrew"), {})
        by = getattr(tvtms.mapping_opinion(t), M.OPINION_BY_GREEK_ATTR)
        self.assertIsNone(by("latin", "psalms", 15, 11))
        self.assertEqual(by("hebrew", "psalms", 15, 11), [(16, 11)])
        self.assertEqual(tvtms.Tvtms(tvtms.parse_tvtms_text(SNIPPET), inventories=False)
                         .opinion_target_exclusions("latin"), {})

    def test_opinion_exclusions(self):
        t = self.t
        ex = t.opinion_exclusions("Studio-Greek")
        self.assertEqual(ex[("Jer", 30, 6)], "test_failed")
        self.assertEqual(ex[("Jer", 31, 2)], "test_failed")
        # the other verses of a chapter that holds a test-failed verse: the identity fallback is not trusted
        for v in (1, 5, 7, 20):
            self.assertEqual(ex[("Jer", 30, v)], "identity_in_test_failed_chapter")
        for v in (1, 3):
            self.assertEqual(ex[("Jer", 31, v)], "identity_in_test_failed_chapter")
        # chapter 49 holds no failing row of a Studio Greek verse, and the failing row of 49:30 (a verse the Studio
        # Greek lacks) fails another chapter's end
        self.assertNotIn(("Jer", 49, 28), ex)
        # 3 Kgdms 2:8 fails its tests (a 'Keep verse' row): excluded, and so is the rest of chapter 2 ...
        self.assertEqual(ex[("1Ki", 2, 8)], "test_failed")
        self.assertEqual(ex[("1Ki", 2, 1)], "identity_in_test_failed_chapter")
        # ... but the long verse 2:35 keeps its opinion, though its row fails the same test
        self.assertNotIn(("1Ki", 2, 35), ex)
        # a test-failed long verse keeps its opinion but marks its chapter (3 Kgdms 3:1 is the only one there)
        self.assertNotIn(("1Ki", 3, 1), ex)
        for v in (2, 28):
            self.assertEqual(ex[("1Ki", 3, v)], "identity_in_test_failed_chapter")
        self.assertEqual(t.opinion_long_verses_kept("Studio-Greek"), [("1Ki", 2, 35), ("1Ki", 3, 1)])
        # TVTMS's row for Jer 32:12, a verse the Studio Greek lacks, fails the end of its own chapter: chapter 32
        # is numbered otherwise, so its identity fallbacks give no opinion
        for v in range(1, 11):
            self.assertEqual(ex[("Jer", 32, v)], "identity_in_test_failed_chapter")
        self.assertEqual(t.opinion_chapters("Studio-Greek"),
                         [("1Ki", 2), ("1Ki", 3), ("Jer", 30), ("Jer", 31), ("Jer", 32)])
        self.assertEqual(t.opinion_chapter_marks("Studio-Greek"),
                         {("1Ki", 2): (tvtms.MARK_LONG_VERSE, tvtms.MARK_TEST_FAILED),
                          ("1Ki", 3): (tvtms.MARK_LONG_VERSE,),
                          ("Jer", 30): (tvtms.MARK_TEST_FAILED,), ("Jer", 31): (tvtms.MARK_TEST_FAILED,),
                          ("Jer", 32): (tvtms.MARK_CHAPTER_END,)})
        self.assertNotIn(("1Sa", 20, 42), ex)
        self.assertEqual(set(ex.values()), {"test_failed", "identity_in_test_failed_chapter"})
        # Jer 30, 31 and 32 whole, 3 Kgdms 2 and 3 without their long verses
        self.assertEqual(len(ex), 20 + 3 + 10 + 45 + 27)
        # a stream without an inventory runs no tests and excludes nothing
        self.assertEqual(tvtms.Tvtms(tvtms.parse_tvtms_text(SNIPPET), inventories=False)
                         .opinion_exclusions("Studio-Greek"), {})

    def test_forced_column_rows_are_recorded_not_excluded(self):
        """A forced column is a reviewed choice: its rows are read even when their tests fail (Theodotion Dan 4 in
        the KJV column fails 'Dan.3:30=Last'); the verse is listed, not excluded, and keeps its opinion."""
        t = self.t
        self.assertEqual(t.forced_failed_keys("Studio-Greek"), [("Dan", 4, 1)])
        self.assertEqual((t.forced_failed_keys("Studio-Hebrew"), t.forced_failed_keys("Studio-Latin")), ([], []))
        self.assertNotIn(("Dan", 4, 1), t.opinion_exclusions("Studio-Greek"))
        self.assertNotIn(("Dan", 4), t.opinion_chapters("Studio-Greek"))
        self.assertEqual(t.convert("Studio-Greek", "Studio-Latin", "daniel", 4, 1, per_verse=True).pairs, [(4, 1)])
        # without an inventory no test runs, so nothing is recorded
        self.assertEqual(tvtms.Tvtms(tvtms.parse_tvtms_text(SNIPPET), inventories=False)
                         .forced_failed_keys("Studio-Greek"), [])

    def test_renumbered_block(self):
        """Swete's transposed Sirach block (``Stream.renumbered``, a reviewed choice): his 34:v / 35:v / 36:1-15 are
        read as TVTMS Greek 31:v / 32:v / 33:v, through the column's row (re-keyed, its tests renumbered) or, without
        one, as the identity in that column.  The standard refs a block reads are its own: the stream's 31:12, read
        through the same TVTMS row, is not looked up from the standard side, while its own conversion is unchanged.
        A renumbered row that fails its renumbered test is recorded, not excluded."""
        t = self.t

        def conv(src, dst, c, v):
            return t.convert(src, dst, "sirach", c, v, per_verse=True).pairs

        self.assertEqual(conv("Studio-Greek", "Studio-Latin", 34, 12), [(31, 12), (31, 13)])
        self.assertEqual(conv("Studio-Greek", "Studio-Latin", 35, 5), [(32, 7)])
        self.assertEqual(conv("Studio-Greek", "Studio-Latin", 36, 1), [(33, 1)])        # no row: the identity there
        self.assertEqual(conv("Studio-Greek", "Studio-Latin", 36, 16), [(36, 16)])      # outside the block
        self.assertEqual(conv("Studio-Latin", "Studio-Greek", 31, 12), [(34, 12)])
        self.assertEqual(conv("Studio-Latin", "Studio-Greek", 32, 7), [(35, 5)])
        self.assertEqual(conv("Studio-Greek", "Studio-Latin", 31, 12), [(31, 12), (31, 13)])
        rep = t.stream_report("Studio-Greek")["Studio-Greek"]
        self.assertEqual((rep["renumbered"], rep["not_indexed_by_standard"]), ({"Sir": 70}, {"Sir": 2}))
        self.assertEqual([(b["verses"], b["read_as"], b["keys"], b["rows_failing_tests"], b["standard_refs_unread"])
                          for b in t.renumbered_blocks("Studio-Greek")],
                         [("34:1-31", "Greek 31:1-31", 31, 0, 31), ("35:1-24", "Greek 32:1-24", 24, 1, 24),
                          ("36:1-15", "Greek 33:1-15", 15, 0, 15)])
        self.assertEqual(t.renumbered_blocks("Studio-Latin"), [])
        # the reverse: standard 34:1's number is a block key (read as standard 31:1), so it gets no Studio Greek verse,
        # and the reason says so (not 'outside the Studio-Greek tradition's books')
        c = t.convert("Studio-Latin", "Studio-Greek", "sirach", 34, 1, per_verse=True)
        self.assertEqual((c.pairs, c.actions, c.identity_withheld),
                         ([], (), ("Studio-Greek Sir.34:1 is read as standard Sir.31:1 (renumbered block)",)))
        self.assertEqual(c.describe(), "Studio-Latin Sir.34:1 -> Studio-Greek none [no TVTMS row, no identity: "
                                       "Studio-Greek Sir.34:1 is read as standard Sir.31:1 (renumbered block)]")
        self.assertFalse([k for k in t.opinion_exclusions("Studio-Greek") if k[0] == "Sir"])
        self.assertEqual(tvtms._renumber_tests("Sir.31:12=Exist & Sir.31:31=Last & Sir.30:25=Last", "Sir", 31, 34),
                         "Sir.34:12=Exist & Sir.34:31=Last & Sir.30:25=Last")
        self.assertEqual(tvtms._renumber_tests("", "Sir", 31, 34), "")
        # without an inventory the block still applies, and no test runs
        plain = tvtms.Tvtms(tvtms.parse_tvtms_text(SNIPPET), inventories=False)
        self.assertEqual(plain.convert("Studio-Greek", "Studio-Latin", "sirach", 34, 12, per_verse=True).pairs,
                         [(31, 12), (31, 13)])
        self.assertEqual(sum(b["rows_failing_tests"] for b in plain.renumbered_blocks("Studio-Greek")), 0)

    def test_identity_withheld_reason(self):
        """A conversion with no target says why: the target numbers that verse as other text (``identity_withheld``,
        also after a TVTMS action), or the book is outside the target's books."""
        t = self.t
        c = t.convert("Studio-Hebrew", "Studio-Greek", "jeremiah", 30, 6)
        self.assertEqual((c.pairs, c.identity_withheld), ([], ("Studio-Greek Jer.30:6 is read as standard Jer.49:28",)))
        self.assertEqual(c.describe(), "Studio-Hebrew Jer.30:6 -> Studio-Greek none [no TVTMS row, no identity: "
                                       "Studio-Greek Jer.30:6 is read as standard Jer.49:28]")
        # the block's identity entry is an action; Latin 31:13's own row reads it as 31:12!b (with the group row
        # 'Sir.31:12-13 -> Sir.31:12' unless read per verse)
        c = t.convert("Studio-Greek", "Studio-Latin", "sirach", 34, 13, per_verse=True)
        self.assertEqual((c.pairs, c.actions), ([], ("Renumber verse",)))
        self.assertEqual(c.describe(), "Studio-Greek Sir.34:13 -> Studio-Latin none [TVTMS Renumber verse, "
                                       "no identity: Studio-Latin Sir.31:13 is read as standard Sir.31:12!b]")
        self.assertEqual(t.convert("Studio-Greek", "Studio-Latin", "sirach", 34, 13).identity_withheld,
                         ("Studio-Latin Sir.31:13 is read as standard Sir.31:12+Sir.31:12!b",))
        c = t.convert("Studio-Greek", "Studio-Hebrew", "sirach", 5, 6)
        self.assertEqual((c.pairs, c.identity_withheld), ([], ()))
        self.assertTrue(c.describe().endswith("[no TVTMS row and the verse is outside the Studio-Hebrew tradition's "
                                              "books]"), c.describe())
        self.assertEqual(t.convert("Studio-Latin", "Studio-Greek", "sirach", 31, 12).identity_withheld, ())

    def test_opinion_parameters_and_none_for_excluded_verses(self):
        fn = tvtms.mapping_opinion(self.t)
        p = fn.parameters()
        self.assertEqual(p["excluded_greek_verses"], 105)
        self.assertEqual(p["excluded_by_reason"], {"identity_in_test_failed_chapter": 102, "test_failed": 3})
        self.assertEqual(p["excluded_by_book"], {"1-kings": 72, "jeremiah": 33})
        self.assertEqual(p["test_failed_long_verses_kept"], ["1Ki 2:35", "1Ki 3:1"])
        self.assertEqual(p["identity_fallback_chapters"], ["1Ki 2", "1Ki 3", "Jer 30", "Jer 31", "Jer 32"])
        self.assertEqual(p["excluded_by_target_rows"],
                         {"hebrew": {"greek_verses": 0, "by_book": {}},
                          "latin": {"greek_verses": 2, "by_book": {"psalms": 2}}})
        self.assertIn("per verse", p["concatenation_rows"])

        # per chapter: why it is marked and what it loses (3 Kgdms 2: 2:8 test-failed, 44 identities, 2:35 kept)
        def chap(marks, failed, ident):
            return {"marked_by": list(marks), "test_failed": failed, "identity_in_test_failed_chapter": ident}
        self.assertEqual(p["excluded_by_chapter"],
                         {"1Ki 2": chap([tvtms.MARK_LONG_VERSE, tvtms.MARK_TEST_FAILED], 1, 44),
                          "1Ki 3": chap([tvtms.MARK_LONG_VERSE], 0, 27),
                          "Jer 30": chap([tvtms.MARK_TEST_FAILED], 1, 19),
                          "Jer 31": chap([tvtms.MARK_TEST_FAILED], 1, 2),
                          "Jer 32": chap([tvtms.MARK_CHAPTER_END], 0, 10)})
        self.assertEqual(sum(c["test_failed"] + c["identity_in_test_failed_chapter"]
                             for c in p["excluded_by_chapter"].values()), p["excluded_greek_verses"])
        self.assertEqual(p["forced_rows_failing_tests"],
                         {"Studio-Greek": {"daniel": 1}, "Studio-Hebrew": {}, "Studio-Latin": {}})
        self.assertEqual({s: [(b["book"], b["verses"], b["rows_failing_tests"]) for b in bl]
                          for s, bl in p["renumbered_blocks"].items()},
                         {"Studio-Greek": [("sirach", "34:1-31", 0), ("sirach", "35:1-24", 1),
                                           ("sirach", "36:1-15", 0)], "Studio-Hebrew": [], "Studio-Latin": []})
        by = getattr(fn, M.OPINION_BY_GREEK_ATTR)
        for lang in ("hebrew", "latin"):
            self.assertIsNone(by(lang, "jeremiah", 30, 6))
            self.assertIsNone(by(lang, "jeremiah", 30, 1))


class TvtmsNumberingRealTests(unittest.TestCase):
    """The vendored compact TVTMS file read by ``mapping_opinion`` against the pinned versification."""

    @classmethod
    def setUpClass(cls):
        cls.t = tvtms.default()
        cls.ops = {"tvtms": tvtms.mapping_opinion()}       # in a dict: a function class attribute would bind

    @property
    def fn(self):
        return self.ops["tvtms"]

    def row(self, book, c, v, lang):
        return M.saints_row(book, c, v, opinions=self.ops)[lang]

    def test_rows_numbering_another_edition_give_no_opinion(self):
        """Swete's Jer 30:6 is MT 49:12; TVTMS's Greek row (Rahlfs's order) says 49:28 and fails its tests on the
        Studio Greek.  Swete's Jer 30:1 is MT 49:7; TVTMS has no Greek row for it, so it would number it 30:1
        (the identity) in a chapter whose rows fail.  Both were mapping_sources_disagree before round C."""
        ex = self.t.opinion_exclusions("Studio-Greek")
        self.assertEqual(ex[("Jer", 30, 6)], "test_failed")
        self.assertEqual(ex[("Jer", 30, 1)], "identity_in_test_failed_chapter")
        for v, mt in ((6, (49, 12)), (1, (49, 7))):
            for lang in ("hebrew", "latin"):
                m = self.row("jeremiah", 30, v, lang)
                self.assertEqual((m.status, m.reason, m.refs, m.opinions["tvtms"]),
                                 (STATUS_ALIGNED, M.REASON_ONE_TO_ONE, (mt,), None), (v, lang, m.notes))
        p = self.fn.parameters()
        self.assertEqual(p["excluded_greek_verses"], 392)
        self.assertEqual(p["excluded_by_reason"], {"identity_in_test_failed_chapter": 210, "test_failed": 182})
        self.assertEqual(p["excluded_by_book"],
                         {"1-kings": 88, "deuteronomy": 13, "exodus": 35, "jeremiah": 143, "sirach": 113})

    def test_identity_fallbacks_in_marked_chapters(self):
        """Chapters whose numbering the tests show to differ, beyond those holding a test-failed Studio Greek verse
        that gives no opinion: Exod 38 (its only test-failed verse is the long verse 38:27, which keeps its own
        opinion), and Sir 33, Deut 14, Exod 28, Jer 34 (TVTMS's rows for verses Swete lacks fail the end of the
        same chapter: 'Sir.33:33=Last', Swete's Sir 33 ends at 12)."""
        ex = self.t.opinion_exclusions("Studio-Greek")
        chapters = self.t.opinion_chapters("Studio-Greek")
        for chap in (("Exo", 38), ("Sir", 33), ("Deu", 14), ("Exo", 28), ("Jer", 34), ("Jer", 30)):
            self.assertIn(chap, chapters)
        self.assertEqual(self.fn.parameters()["identity_fallback_chapters"], ["%s %s" % c for c in chapters])
        # why each is marked, and what each loses (owner decision pending on the chapter-end rule: the chapters it
        # alone marks are Deut 14, Exod 28, Jer 34 and Sir 33, 46 identity fallbacks)
        by_chapter = self.fn.parameters()["excluded_by_chapter"]
        self.assertEqual(sorted(by_chapter), ["%s %s" % c for c in chapters])
        self.assertEqual(sum(c["test_failed"] + c["identity_in_test_failed_chapter"] for c in by_chapter.values()),
                         len(ex))
        end_only = {k: c["identity_in_test_failed_chapter"] for k, c in by_chapter.items()
                    if c["marked_by"] == [tvtms.MARK_CHAPTER_END]}
        self.assertEqual(end_only, {"Deu 14": 13, "Exo 28": 21, "Jer 34": 0, "Sir 33": 12})
        self.assertEqual(by_chapter["Exo 38"],
                         {"marked_by": [tvtms.MARK_LONG_VERSE], "test_failed": 0, "identity_in_test_failed_chapter": 1})
        # Swete's Exod 38:19 is on the rings; the identity MT / Latin 38:19 is on the pillars, and the Studio gives
        # it no counterpart: no longer a disagreement
        self.assertEqual(ex[("Exo", 38, 19)], "identity_in_test_failed_chapter")
        for lang in ("hebrew", "latin"):
            m = self.row("exodus", 38, 19, lang)
            self.assertEqual((m.status, m.reason, m.refs, m.opinions["tvtms"]),
                             (M.STATUS_MISSING_MATERIAL, M.REASON_NO_COUNTERPART, (), None), (lang, m.notes))
        # Swete's Sir 33:1-2 ('Ἐλέησον ἡμᾶς, δέσποτα') are Latin 36:1-2 ('Miserere nostri, Deus omnium'), and
        # Swete's 33:12 is Latin 30:27; the identities 33:1-2 / 33:12 gave a false disagreement
        self.assertEqual(ex[("Sir", 33, 1)], "identity_in_test_failed_chapter")
        for c, v, reason, refs in ((36, 1, M.REASON_WHOLE_VERSES, ((36, 1), (36, 2))),
                                   (30, 25, M.REASON_ONE_TO_ONE, ((30, 27),))):
            m = self.row("sirach", c, v, "latin")
            self.assertEqual((m.status, m.reason, m.refs, m.opinions["tvtms"]),
                             (STATUS_ALIGNED, reason, refs, None), (c, v, m.notes))

    def test_rows_of_the_target_stream_that_fail_their_tests(self):
        """TVTMS's Latin column numbers the Esther additions as letter chapters ('Est.E:1 -> Est.16:1'), which the
        Clementine Latin lacks, and its Latin Ps 15 rows assume 11 verses (the Clementine's chapter has 10): the
        conversions that read them give no Latin opinion.  Swete's Esther 8:12 holds the edict ('Βασιλεὺς μέγας
        Ἀρταξέρξης'), Clementine 16:1-24, as the Studio says."""
        p = self.fn.parameters()["excluded_by_target_rows"]
        self.assertEqual(p, {"hebrew": {"greek_verses": 0, "by_book": {}},
                             "latin": {"greek_verses": 18, "by_book": {"esther": 7, "psalms": 11}}})
        rows = self.t.failed_target_rows(
            self.t.convert("Studio-Greek", "Studio-Latin", "esther", 8, 12, per_verse=True), per_verse=True)
        self.assertIn(("Est", 8, 12), rows)
        self.assertIn(("Est", "E", 1), rows)
        for c, v in ((1, 1), (3, 13), (4, 17), (5, 1), (5, 2), (8, 12), (10, 3)):
            m = self.row("esther", c, v, "latin")
            self.assertEqual((m.status, m.reason, m.opinions["tvtms"]),
                             (STATUS_ALIGNED, M.REASON_WHOLE_VERSES, None), (c, v, m.notes))
        self.assertEqual(self.row("esther", 8, 12, "latin").refs[:2], ((8, 12), (16, 1)))
        # Ps 15:11: TVTMS gave nothing (its Latin 15:11 is not in the Clementine); the Studio's Latin 15:10 holds
        # 'Notas mihi fecisti vias vitae' (MT 16:11); the row keeps the Studio's own status
        m = self.row("psalms", 15, 11, "latin")
        self.assertEqual((m.status, m.reason, m.refs, m.opinions["tvtms"]),
                         (STATUS_UNCERTAIN, M.REASON_SHARED, ((15, 10),), None), m.notes)
        self.assertIsNotNone(self.row("psalms", 15, 11, "hebrew").opinions["tvtms"])

    def test_target_group_row_read_per_verse(self):
        """Sir 5:6 Latin: the group row 'Latin Sir.5:6-9 -> Sir.5:6' would add Latin 5:8-9, whose own rows make them
        standard 5:7 (Latin 5:8-9 'Non tardes converti ad Dominum' is Greek 5:7); read per verse it agrees with the
        Studio."""
        self.assertEqual(self.t.convert("Studio-Greek", "Studio-Latin", "sirach", 5, 6).pairs,
                         [(5, 6), (5, 7), (5, 8), (5, 9)])
        m = self.row("sirach", 5, 6, "latin")
        self.assertEqual((m.status, m.reason, m.refs, m.opinions["tvtms"]),
                         (STATUS_ALIGNED, M.REASON_WHOLE_VERSES, ((5, 6), (5, 7)), ((5, 6), (5, 7))), m.notes)

    def test_concatenation_partners_are_not_added(self):
        """Greek Rev 12:18 and 13:1 together are standard 13:1 (a group row); each verse's own row names its own
        Latin verse.  Likewise 1 Sam 20:42 / 21:1 (MT 20:42 + 21:1 = standard 20:42; Latin 20:42-43)."""
        for args, dst, whole, own in ((("revelation", 12, 18), "Studio-Latin", [(12, 18), (13, 1)], [(12, 18)]),
                                      (("revelation", 13, 1), "Studio-Latin", [(12, 18), (13, 1)], [(13, 1)]),
                                      (("1-samuel", 20, 42), "Studio-Hebrew", [(20, 42), (21, 1)], [(20, 42)]),
                                      (("1-samuel", 21, 1), "Studio-Hebrew", [(20, 42), (21, 1)], [(21, 1)]),
                                      (("1-samuel", 21, 1), "Studio-Latin", [(20, 42), (20, 43)], [(20, 43)])):
            self.assertEqual(self.t.convert("Studio-Greek", dst, *args).pairs, whole, (args, dst))
            self.assertEqual(self.t.convert("Studio-Greek", dst, *args, per_verse=True).pairs, own, (args, dst))
        for book, c, v, lang, refs in (("revelation", 12, 18, "latin", ((12, 18),)),
                                       ("revelation", 13, 1, "latin", ((13, 1),)),
                                       ("1-samuel", 20, 42, "hebrew", ((20, 42),)),
                                       ("1-samuel", 20, 42, "latin", ((20, 42),)),
                                       ("1-samuel", 21, 1, "hebrew", ((21, 1),)),
                                       ("1-samuel", 21, 1, "latin", ((20, 43),))):
            m = self.row(book, c, v, lang)
            self.assertEqual((m.status, m.reason, m.refs, m.opinions["tvtms"]),
                             (STATUS_ALIGNED, M.REASON_ONE_TO_ONE, refs, refs), (book, c, v, lang, m.notes))

    def test_group_row_that_is_the_only_answer_still_agrees(self):
        """Sir 11:19 Latin: the Latin per-verse row of standard 11:19 is not kept upstream, so the group row
        (Latin 11:19-20) is the only answer and is read whole; it agrees with the Studio (no new disagreement)."""
        m = self.row("sirach", 11, 19, "latin")
        self.assertEqual((m.status, m.reason, m.opinions["tvtms"]),
                         (STATUS_ALIGNED, M.REASON_WHOLE_VERSES, ((11, 19), (11, 20))), m.notes)

    def test_test_failed_long_verses_stay_flagged(self):
        """3 Kgdms 2:35 and 2:46 (Swete's additions 2:35a-o, 2:46a-l) and Exod 38:27 fail their tests only on
        another chapter's end ('1Ki.4:19=Last', 'Exo.40:32=Last'); their long-verse rows name MT verses the Studio
        map leaves out (MT 3:1, 5:9-10 ...; Exod 40:30), so they keep their opinion and stay flagged.  The fourth
        kept long verse, 3 Kgdms 5:1, keeps its opinion too and agrees."""
        self.assertEqual(self.t.opinion_long_verses_kept("Studio-Greek"),
                         [("1Ki", 2, 35), ("1Ki", 2, 46), ("1Ki", 5, 1), ("Exo", 38, 27)])
        self.assertEqual(self.fn.parameters()["test_failed_long_verses_kept"],
                         ["1Ki 2:35", "1Ki 2:46", "1Ki 5:1", "Exo 38:27"])
        for book, c, v in (("1-kings", 2, 35), ("1-kings", 2, 46), ("exodus", 38, 27)):
            for lang in ("hebrew", "latin"):
                m = self.row(book, c, v, lang)
                self.assertEqual((m.status, m.reason), (STATUS_UNCERTAIN, M.REASON_SOURCES_DISAGREE), (book, v, lang))
                self.assertIsNotNone(m.opinions["tvtms"])
        self.assertIn((3, 1), self.row("1-kings", 2, 35, "hebrew").opinions["tvtms"])
        self.assertNotIn((3, 1), self.row("1-kings", 2, 35, "hebrew").refs)
        # the fourth kept long verse, 3 Kgdms 5:1, agrees with the Studio (not flagged)
        for lang, refs in (("hebrew", ((5, 7), (5, 8))), ("latin", ((4, 27), (4, 28)))):
            m = self.row("1-kings", 5, 1, lang)
            self.assertEqual((m.status, m.refs, m.opinions["tvtms"]), (STATUS_ALIGNED, refs, refs), lang)

    def test_forced_daniel_4_keeps_its_opinion(self):
        """Theodotion Dan 4 is read through its forced KJV column (a reviewed choice); all 37 verses fail
        'Dan.3:30=Last' (Swete's Dan 3 holds the additions and ends at 97) and are recorded, not excluded.  Every
        Saints Dan 4 row agrees with TVTMS in Hebrew and Latin."""
        self.assertEqual(self.fn.parameters()["forced_rows_failing_tests"],
                         {"Studio-Greek": {"daniel": 37}, "Studio-Hebrew": {}, "Studio-Latin": {}})
        forced = self.t.forced_failed_keys("Studio-Greek")
        self.assertEqual(forced, [("Dan", 4, v) for v in range(1, 38)])
        self.assertFalse(set(forced) & set(self.t.opinion_exclusions("Studio-Greek")))
        for v in sorted(vf.inventory("saints")["daniel"][4]):
            for lang in ("hebrew", "latin"):
                m = self.row("daniel", 4, v, lang)
                self.assertEqual(m.status, STATUS_ALIGNED, (v, lang, m.notes))
                self.assertEqual(m.opinions["tvtms"], m.refs, (v, lang))

    def test_known_limit_exod_40_8(self):
        """A known limit (docs section 16): Swete's Exod 40:8 also holds MT 40:10a; TVTMS's 'Renumber verse' row
        (standard 40:10) fails only 'Exo.40:32=Last' on the Studio Greek, so the verse gets no opinion and the
        partial doubt is no longer flagged.  Pinned so that a change of the rule shows here."""
        self.assertEqual(self.t.opinion_exclusions("Studio-Greek")[("Exo", 40, 8)], "test_failed")
        for lang in ("hebrew", "latin"):
            m = self.row("exodus", 40, 8, lang)
            self.assertEqual((m.status, m.reason, m.opinions["tvtms"]), (STATUS_ALIGNED, M.REASON_ONE_TO_ONE, None))

    def test_known_limit_sir_44_22(self):
        """A known limit (docs section 16): Swete's Sir 44:22 ends 'εὐλογίαν πάντων ἀνθρώπων καὶ διαθήκην', the first
        half of Latin 44:25, but the Studio gives Saints 44:22 Latin 44:24 only.  The old flag came only from TVTMS's
        group row 'Latin Sir.44:24-27 -> Sir.44:22'; read per verse TVTMS agrees, so nothing marks the partial
        overlap now.  Saints 44:23 (Latin 44:25-26) stays flagged."""
        m = self.row("sirach", 44, 22, "latin")
        self.assertEqual((m.status, m.reason, m.refs, m.opinions["tvtms"]),
                         (STATUS_ALIGNED, M.REASON_ONE_TO_ONE, ((44, 24),), ((44, 24),)), m.notes)
        m = self.row("sirach", 44, 23, "latin")
        self.assertEqual((m.status, m.reason, m.refs),
                         (STATUS_UNCERTAIN, M.REASON_SOURCES_DISAGREE, ((44, 25), (44, 26))))

    def test_owner_anchors_sirach_transposed_block(self):
        """Owner checks A1-A3.  Swete prints Sirach in the manuscripts' order: his 34:1-31, 35:1-24 and 36:1-15 are
        TVTMS's Greek 31:1-31, 32:1-24 and 33:1-15, and the Studio Greek stream now reads them there (a reviewed
        renumbered block).  A1: Saints 31:12 (Swete 34:12 'Ἐπὶ τραπέζης μεγάλης ἐκάθισας') is whole Latin 31:12 + 31:13
        ('Supra mensam magnam sedisti ... Non dicas sic'), as TVTMS's Greek 31:12 says; A2: Saints 32:5 (Swete 35:5
        'σφραγὶς ἄνθρακος') is Latin 32:7 ('Gemmula carbunculi'); neither refers to Latin 34:12 / 35:8 any more.  A3
        (control): Saints 31:19, TVTMS Latin 31:22 + 31:23 against the Studio's 31:22 alone, stays flagged."""
        for c, v, reason, refs in ((31, 12, M.REASON_WHOLE_VERSES, ((31, 12), (31, 13))),
                                   (32, 5, M.REASON_ONE_TO_ONE, ((32, 7),))):
            m = self.row("sirach", c, v, "latin")
            self.assertEqual((m.status, m.reason, m.refs, m.opinions["tvtms"]), (STATUS_ALIGNED, reason, refs, refs),
                             (c, v, m.notes))
        self.assertNotIn((34, 12), self.fn("latin", "sirach", 31, 12))
        self.assertNotIn((35, 8), self.fn("latin", "sirach", 32, 5))
        m = self.row("sirach", 31, 19, "latin")
        self.assertEqual((m.status, m.reason, m.refs, m.opinions["tvtms"]),
                         (STATUS_UNCERTAIN, M.REASON_SOURCES_DISAGREE, ((31, 22),), ((31, 22), (31, 23))), m.notes)
        # the stream: the three blocks, none of whose rows fails its renumbered test ('Sir.34:31=Last' ...)
        self.assertEqual(self.t.renumbered_blocks("Studio-Greek"),
                         [{"book": "sirach", "verses": "34:1-31", "read_as": "Greek 31:1-31", "keys": 31,
                           "rows_failing_tests": 0, "standard_refs_unread": 31},
                          {"book": "sirach", "verses": "35:1-24", "read_as": "Greek 32:1-24", "keys": 24,
                           "rows_failing_tests": 0, "standard_refs_unread": 24},
                          {"book": "sirach", "verses": "36:1-15", "read_as": "Greek 33:1-15", "keys": 15,
                           "rows_failing_tests": 0, "standard_refs_unread": 10}])
        self.assertEqual(self.fn.parameters()["renumbered_blocks"]["Studio-Greek"],
                         self.t.renumbered_blocks("Studio-Greek"))
        rep = self.t.stream_report("Studio-Greek")["Studio-Greek"]
        self.assertNotIn("Sir 34", rep["chapter_columns"])
        self.assertEqual((rep["renumbered"], rep["not_indexed_by_standard"]), ({"Sir": 70}, {"Sir": 43}))

        def conv(src, dst, c, v):
            return self.t.convert(src, dst, "sirach", c, v, per_verse=True).pairs

        self.assertEqual(conv("Studio-Greek", "Studio-Latin", 34, 12), [(31, 12), (31, 13)])
        self.assertEqual(conv("Studio-Latin", "Studio-Greek", 31, 12), [(34, 12)])
        self.assertEqual(conv("Studio-Latin", "Studio-Greek", 32, 7), [(35, 5)])
        # Swete's 36:16 straddles the end of the block (Latin 33:16 + 36:13): read in its own chapter, as before
        self.assertEqual(conv("Studio-Greek", "Studio-Latin", 36, 16), [(36, 13)])
        self.assertFalse([k for k in self.t.opinion_exclusions("Studio-Greek")
                          if k[0] == "Sir" and k[1] in (34, 35, 36)])
        # the reverse into the Studio Greek: Latin 34:1-31, 35:1-26 and 36:1-12 land on standard refs whose numbers
        # are block keys (Latin 34:1 'Vana spes' is Swete's 31:1, in the half that is not renumbered), so they get
        # no Studio Greek verse, and the reason names the block (not 'outside the ... books')
        c = self.t.convert("Studio-Latin", "Studio-Greek", "sirach", 34, 1)
        self.assertEqual((c.pairs, c.identity_withheld),
                         ([], ("Studio-Greek Sir.34:1 is read as standard Sir.31:1 (renumbered block)",)))
        self.assertNotIn("outside", c.describe())
        self.assertEqual(self.fn.source_greek_refs("latin", "sirach", 34, 1), [])
        lat = vf.inventory("latin")["sirach"]
        none = []
        for ch in (33, 34, 35, 36, 37):
            for v in sorted(lat.get(ch, ())):
                c = self.t.convert("Studio-Latin", "Studio-Greek", "sirach", ch, v)
                if not c.pairs:
                    self.assertNotIn("outside", c.describe(), (ch, v))
                    if any("(renumbered block)" in w for w in c.identity_withheld):
                        none.append((ch, v))
        self.assertEqual(none, [(34, v) for v in range(1, 32)] + [(35, v) for v in range(1, 27)]
                         + [(36, v) for v in range(1, 13)])

    def test_no_target_reason_is_true(self):
        """A Studio Latin / Hebrew verse that converts into the Studio Greek with no verse is said to lie 'outside the
        Studio-Greek tradition's books' only when it does (before round C r4 the identity withheld for a number the
        Studio Greek reads as other text was reported so: Exod 28:23-28, Jer 25:14, Swete's Sir 34-36)."""
        books = tvtms._TRADITION_BOOKS["Studio-Greek"]
        withheld = 0
        for lang, stream in (("latin", "Studio-Latin"), ("hebrew", "Studio-Hebrew")):
            for slug, chapters in sorted(vf.inventory(lang).items()):
                for ch in sorted(chapters):
                    for v in sorted(chapters[ch]):
                        c = self.t.convert(stream, "Studio-Greek", slug, ch, v)
                        if c.refs:
                            continue
                        if "outside the" in c.describe():
                            self.assertFalse([s for s in c.via if s[0] in books], c.describe())
                        withheld += bool(c.identity_withheld)
        self.assertGreater(withheld, 69)

    def test_owner_check_a4_sirach_31_33_latin(self):
        """Owner check A4: the 87 Saints Sir 31-33 Latin rows flagged mapping_sources_disagree at 2bebbc3, row by row.

        * 70 rows 31:1-31, 32:1-24, 33:1-15 (Swete 34:1-36:15, renumbered): 51 aligned with TVTMS agreeing; 6 agree
          with TVTMS but keep the Studio's own doubt (shared_source_verse: a Greek verse shared by two Saints
          verses); 13 stay mapping_sources_disagree, residual differences now named in the same chapter: partial
          overlaps (31:19, the owner's control; 32:8, where TVTMS has Latin 32:9 + 32:12 and the Studio 32:11 + 32:12)
          or a neighbouring verse where Swete's and Rahlfs's verse divisions differ (Swete 36:9 'ἀπ᾽ αὐτῶν ἀνύψωσεν' is
          Latin 33:10 'Ex ipsis exaltavit', as the Studio says; TVTMS, reading Rahlfs's 33:9, says Latin 33:9).
        * 17 rows 33:16-29, 33:31-33 (Swete 30:25-40, the other half of the block): no TVTMS opinion since round C,
          because Swete's Sir 30 has 40 verses and TVTMS's 'Sir.30:25=Last' fails there (30:25 test_failed,
          30:26-40 identity fallbacks in that chapter).  The identity was wrong: Swete 30:26 'κατανοήσατε ὅτι οὐκ ἐμοὶ
          μόνῳ ἐκοπίασα' is Latin 33:18 'Respicite quoniam non mihi soli laboravi', not Latin 30:26 'Zelus et
          iracundia'.  13 are aligned; 4 keep the Studio's shared_source_verse doubt.
        No Saints Sir 30-36 Latin row is mapping_sources_disagree outside the 13."""
        # the 13 residuals: Saints verse -> (Studio Latin refs, TVTMS Latin refs)
        residual = {(31, 19): ("31:22", "31:22 31:23"), (31, 20): ("31:23 31:24", "31:24"),
                    (31, 27): ("31:32 31:33 31:35", "31:32 31:33 31:34 31:35"), (31, 28): ("31:36", "31:36 31:37"),
                    (31, 29): ("31:38 31:39", "31:38"), (31, 30): ("31:40", "31:39 31:40"),
                    (32, 1): ("32:1 32:2", "32:1"), (32, 8): ("32:11 32:12", "32:9 32:12"),
                    (32, 18): ("32:22", "32:22 32:23"), (33, 8): ("33:8 33:9", "33:8"), (33, 9): ("33:10", "33:9"),
                    (33, 13): ("33:13 33:14", "33:13"), (33, 14): ("33:15", "33:14")}

        def refs(text):
            return tuple(tuple(int(x) for x in r.split(":")) for r in text.split())

        shared_in70 = [(32, 2), (32, 7), (32, 20), (32, 21), (33, 10), (33, 15)]
        others_aligned = [(33, v) for v in range(16, 27)] + [(33, 29), (33, 33)]
        others_shared = [(33, 27), (33, 28), (33, 31), (33, 32)]
        in70 = [(31, v) for v in range(1, 32)] + [(32, v) for v in range(1, 25)] + [(33, v) for v in range(1, 16)]
        ex = self.t.opinion_exclusions("Studio-Greek")
        seen = {"agree": 0, "shared": 0, "residual": 0, "others_aligned": 0, "others_shared": 0}
        for cv in in70 + others_aligned + others_shared:
            m = self.row("sirach", cv[0], cv[1], "latin")
            got = (m.status, m.reason, m.opinions["tvtms"])
            if cv in residual:
                self.assertEqual((m.status, m.reason, m.refs, m.opinions["tvtms"]),
                                 (STATUS_UNCERTAIN, M.REASON_SOURCES_DISAGREE) + tuple(map(refs, residual[cv])), cv)
                seen["residual"] += 1
            elif cv in shared_in70:
                self.assertEqual(got, (STATUS_UNCERTAIN, M.REASON_SHARED, m.refs), cv)
                seen["shared"] += 1
            elif cv in in70:
                self.assertEqual((m.status, m.opinions["tvtms"]), (STATUS_ALIGNED, m.refs), cv)
                seen["agree"] += 1
            else:
                for g in vf.from_saints("greek", "sirach", *cv):
                    if g[0] == 30:
                        self.assertIn(ex[("Sir", 30, g[1])], ("test_failed", "identity_in_test_failed_chapter"), cv)
                if cv in others_aligned:
                    self.assertEqual((m.status, m.opinions["tvtms"]), (STATUS_ALIGNED, None), cv)
                    seen["others_aligned"] += 1
                else:
                    self.assertEqual(got, (STATUS_UNCERTAIN, M.REASON_SHARED, None), cv)
                    seen["others_shared"] += 1
        self.assertEqual(seen, {"agree": 51, "shared": 6, "residual": 13, "others_aligned": 13, "others_shared": 4})
        self.assertEqual(sum(seen.values()), 87)
        self.assertEqual(self.row("sirach", 33, 6, "latin").opinions["tvtms"], ((33, 6),))   # not Latin 36:6
        flagged = [(c, v) for c in range(30, 37) for v in sorted(vf.inventory("saints")["sirach"][c])
                   if self.row("sirach", c, v, "latin").reason == M.REASON_SOURCES_DISAGREE]
        self.assertEqual(flagged, sorted(residual))


class BeforeSaintsTests(unittest.TestCase):
    """``UnmappedSourceVerse.before_saints`` on the pinned source-only rows (N3): the first Saints target of the
    next mapped source verse, as ``export_only_source_verses`` sets it; None after the book's last one."""

    def test_examples(self):
        rows = {u.ref: u for u in M.unmapped_source_verses("hebrew", "jeremiah")}
        u = rows[(33, 14)]                       # MT Jer 33:14-26, absent in the Greek: no Saints verse
        self.assertEqual((u.kind, u.after_saints, u.before_saints), (M.KIND_SOURCE_ONLY, (40, 13), (41, 1)))
        self.assertEqual(rows[(33, 26)].before_saints, (41, 1))
        rows = {u.ref: u for u in M.unmapped_source_verses("hebrew", "1-kings")}
        self.assertEqual((rows[(6, 11)].after_saints, rows[(6, 11)].before_saints), ((6, 10), (6, 15)))
        self.assertEqual((rows[(6, 18)].after_saints, rows[(6, 18)].before_saints), ((6, 17), (6, 19)))
        # at the end of a book: none (Vulgate Daniel 13-14 follow the Saints Daniel's last verse)
        lat = [u for u in M.unmapped_source_verses("latin", "daniel") if u.ref[0] >= 13]
        self.assertEqual(len(lat), 107)
        self.assertTrue(all(u.after_saints == (12, 13) and u.before_saints is None for u in lat))
        # the Prologue part of Sirach 1:1 lies before the Saints verse that holds the rest of that source verse
        for lang in ("greek", "latin"):
            (pro,) = [u for u in M.unmapped_source_verses(lang, "sirach") if u.kind == M.KIND_PROLOGUE]
            self.assertEqual((pro.ref, pro.after_saints, pro.before_saints), ((1, 1), (0, 0), (1, 1)))
            self.assertEqual(pro.to_dict()["before_saints"], [1, 1])

    def test_every_pinned_row(self):
        """Recomputed independently for every book of each language: the next mapped source verse's first
        Saints target (the prologue row: its Saints verse), and a Saints verse that exists."""
        seen = none = earlier = equal = 0
        for lang in ("greek", "hebrew", "latin"):
            for book, chapters in vf.inventory(lang).items():
                order = [(c, v) for c in sorted(chapters) for v in sorted(chapters[c])]
                first = {}
                for cv in order:
                    targets = vf.to_saints(lang, book, *cv)
                    if targets:
                        first[cv] = (int(targets[0][0]), int(targets[0][1]))
                for u in M.unmapped_source_verses(lang, book):
                    seen += 1
                    if u.kind == M.KIND_PROLOGUE:
                        want = M.partial_source_of(lang, book, u.ref).saints
                    else:
                        later = [first[cv] for cv in order if cv > u.ref and cv in first]
                        want = later[0] if later else None
                    self.assertEqual(u.before_saints, want, (lang, book, u.ref))
                    if want is None:
                        none += 1
                    else:
                        self.assertTrue(vf.saints_has(book, *want), (lang, book, u.ref))
                        earlier += want < u.after_saints
                        equal += want == u.after_saints
        self.assertEqual((seen, none), (729, 107))
        # the source order, not the Saints order: 27 rows lie before a Saints verse earlier than the one they follow
        # (MT Prov 20:14-19, Jer 46:1, 48:45-47, 49:6, Dan 5:24, Exod 40:30), 23 between the same one
        self.assertEqual((earlier, equal), (27, 23))

    def test_before_saints_follows_the_source_order(self):
        """``before_saints`` is a reference point, not the end of an interval after ``after_saints``: MT Prov
        20:14-19 follow Saints 20:13 (MT 20:13) and precede MT 20:20, which is Saints 20:9; MT Exod 28:26-28 lie
        between source verses that both go to Saints 28:29."""
        rows = {u.ref: u for u in M.unmapped_source_verses("hebrew", "proverbs")}
        self.assertEqual((rows[(20, 14)].after_saints, rows[(20, 14)].before_saints), ((20, 13), (20, 9)))
        rows = {u.ref: u for u in M.unmapped_source_verses("hebrew", "exodus")}
        self.assertEqual((rows[(28, 26)].after_saints, rows[(28, 26)].before_saints), ((28, 29), (28, 29)))


if __name__ == "__main__":
    unittest.main()
