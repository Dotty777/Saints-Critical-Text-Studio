"""Tests for New Testament quotations of the Old Testament in the non-voting comparison layer
(``studio/trilingual/quotations.py``): Swete's table (parser and vendored file), the numbering bridge, the Greek
n-gram detection, introductory formulas, the LXX / MT / Latin comparison of a candidate and the quotation index.

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported (AGENTS.md invariant 1).  Groups:

* synthetic: printed references, a small HTML page in the shape of the CCEL page (rowspan, continuation rows,
  alternates, ASV hyperlinks that disagree with the printed text, a footnote, the Synoptic header), a tiny
  Greek world read through a fake reader (shingles, thresholds, the quotation index) and fake pack / bridge /
  lemmatizer objects for the agreement categories;
* the vendored table (``studio/trilingual/vendored/swete_nt_quotations.json``): counts, known rows, format;
  re-parsing the saved CCEL page when ``CTS_TRILINGUAL_SWETE_HTML`` names it (skipped otherwise);
* real data: the committed chapter exports and Concordance pack of this checkout (skipped when absent).  The
  bridge and the lemmatizer are built once (about a minute) into a temporary folder, or into
  ``CTS_TRILINGUAL_TEST_CACHE`` when that names a folder (never inside the repository).

Run:  python3 -B -m unittest tests.test_trilingual_quotations -v
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import unicodedata
import unittest
import warnings
from pathlib import Path
from types import SimpleNamespace

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_quotations_tests_")
os.environ.setdefault("CTS_DATA_DIR", os.path.join(_SANDBOX, "data"))
os.environ.setdefault("CTS_OUTPUT_ROOT", os.path.join(_SANDBOX, "out"))

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio.exporter import KNOWN_TIER5_SIGLA  # noqa: E402
from studio.trilingual import exports, pack  # noqa: E402
from studio.trilingual import quotations as Q  # noqa: E402
from studio.trilingual.lemmatize import greek_bare, tokenize  # noqa: E402
from studio.trilingual.refs import PRESENT, STATUS_ALIGNED, STATUS_MISSING_DATA, STATUS_UNCERTAIN  # noqa: E402


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def _consonants(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if "\u05d0" <= ch <= "\u05ea" or ch == " ")


# =====================================================================================================
# printed references
# =====================================================================================================

class PrintedReferenceTests(unittest.TestCase):
    def test_roman_numerals(self):
        for s, n in [("i", 1), ("iv", 4), ("ix", 9), ("xiv", 14), ("xix", 19), ("xxxix", 39), ("xl", 40),
                     ("xcvi", 96), ("cix", 109), ("cxvii", 117), ("CL", 150)]:
            self.assertEqual(Q.roman_to_int(s), n, s)
        for bad in ("", "Mt", "12", "x.1"):
            with self.assertRaises(ValueError):
                Q.roman_to_int(bad)

    def test_book_names(self):
        for printed, slug in [("2 Regn.", "2-samuel"), ("3 Regn.", "1-kings"), ("4 Regn.", "2-kings"),
                              ("1 Paral.", "1-chronicles"), ("Ps.", "psalms"), ("Os.", None), ("Hos.", "hosea"),
                              ("Zach.", "zechariah"), ("Mt.", "matthew"), ("Mc.", "mark"), ("Lc.", "luke"),
                              ("Jo.", "john"), ("1 Pet.", "1-peter"), ("Apoc.", "revelation"), ("Jude", "jude")]:
            got, known = Q.book_slug(printed)
            if slug is None:
                self.assertFalse(known, printed)
            else:
                self.assertEqual((got, known), (slug, True), printed)
        self.assertEqual(Q.book_slug("1 Esdr."), (None, True))      # known, outside the Studio's books

    def _cell(self, text, book="", chapter=None):
        notes = []
        ctx = Q.ItemContext(book, chapter)
        return Q.parse_cell(text, ctx, notes), ctx, notes

    def test_items_carry_book_and_chapter(self):
        cell, ctx, notes = self._cell("xix. 4, Mc. x. 6", "Mt.")
        self.assertEqual([s.label() for s in cell["spans"]], ["matthew 19:4", "mark 10:6"])
        self.assertEqual((ctx.book_printed, ctx.chapter), ("Mc.", 10))
        cell, _ctx, _n = self._cell("5, 7", "Mc.", 10)                 # continuation: chapter carried
        self.assertEqual([s.label() for s in cell["spans"]], ["mark 10:5", "mark 10:7"])
        self.assertEqual(notes, [])

    def test_f_ff_ranges_and_half_verses(self):
        cell, _c, _n = self._cell("iii. 22 f.", "Acts")
        s = cell["spans"][0]
        self.assertEqual((s.verse, s.end, s.suffix), (22, 23, "f."))
        self.assertEqual(s.verses(), [(3, 22), (3, 23)])
        cell, _c, _n = self._cell("iii. 5 ff.", "Exod.")
        s = cell["spans"][0]
        self.assertEqual((s.end, s.suffix, s.label()), (None, "ff.", "exodus 3:5ff."))
        self.assertEqual(s.verses(), [(3, v) for v in range(5, 6 + Q.FF_SPAN)])
        cell, _c, _n = self._cell("xxxix. 7—9", "Ps.")
        self.assertEqual(cell["spans"][0].label(), "psalms 39:7-9")
        cell, _c, _n = self._cell("xii. 3 b", "Gen.")
        self.assertEqual((cell["spans"][0].part, cell["spans"][0].label()), ("b", "genesis 12:3b"))

    def test_slips_are_logged_not_hidden(self):
        cell, _c, notes = self._cell("xi. 44. f.", "Lev.")
        self.assertEqual(cell["spans"][0].label(), "leviticus 11:44-45")
        self.assertTrue(any("stray period" in n for n in notes))
        cell, _c, notes = self._cell("iv. 7,, 10", "Mt.")
        self.assertEqual([s.label() for s in cell["spans"]], ["matthew 4:7", "matthew 4:10"])
        self.assertTrue(any("',,'" in n for n in notes))
        cell, _c, notes = self._cell("Xyz. iv. 7", "Mt.")
        self.assertEqual(cell["spans"], [])
        self.assertTrue(any("unknown book" in n for n in notes))

    def test_greek_book_names_and_esdras(self):
        cell, _c, _n = self._cell("2 Esdr. xix. 29")
        s = cell["spans"][0]
        self.assertEqual(s.label(), "nehemiah 9:29")
        self.assertIn("2 Esdras 19 = Nehemiah 9", s.note)
        cell, _c, _n = self._cell("2 Esdr. ix. 11")
        self.assertEqual(cell["spans"][0].label(), "ezra 9:11")
        cell, _c, _n = self._cell("2 Regn. vii. 14")
        self.assertEqual(cell["spans"][0].label(), "2-samuel 7:14")
        cell, _c, _n = self._cell("9", "Jude")                         # one-chapter book
        self.assertEqual(cell["spans"][0].label(), "jude 1:9")

    def test_parentheses(self):
        cell, _c, _n = self._cell("xxxii. 43 (Ps. xcvi. 7)", "Deut.")
        self.assertEqual([s.label() for s in cell["spans"]], ["deuteronomy 32:43"])
        self.assertEqual([s.label() for s in cell["alternates"]], ["psalms 96:7"])   # kept, never merged
        cell, _c, _n = self._cell("i. 27 (v. 2)", "Gen.")
        self.assertEqual([s.label() for s in cell["alternates"]], ["genesis 5:2"])
        cell, _c, _n = self._cell("xvii. 1 (17)", "Ps.")
        self.assertEqual((cell["other_numbering"], cell["alternates"]), (["17"], []))
        cell, _c, _n = self._cell("xii. 21 (?)", "Heb.")
        self.assertTrue(cell["query"])
        self.assertEqual(cell["spans"][0].label(), "hebrews 12:21")
        cell, _c, _n = self._cell("lxiv. 4 (cf. lxv. 17)", "Isa.")
        self.assertEqual([s.label() for s in cell["cf"]], ["isaiah 65:17"])
        cell, _c, _n = self._cell("Isa. xxv. 8 + Hos. xiii. 14")
        self.assertTrue(cell["composite"])
        self.assertEqual([s.label() for s in cell["spans"]], ["isaiah 25:8", "hosea 13:14"])

    def test_span_round_trip(self):
        s = Q.Span("psalms", 39, 7, 9, "range", "", None, "xxxix. 7—9", "Ps.", "")
        self.assertEqual(Q.Span.from_dict(s.to_dict()), s)


# =====================================================================================================
# a page in the shape of the CCEL page
# =====================================================================================================

def _a(href: str, text: str) -> str:
    return '<a class="scripRef" href="/ccel/bible/asv.%s">%s</a>' % (href, text)


PAGE = """<html><head><style>p {{ color: black }}</style><script>var x = "Table of O. T. passages";</script></head>
<body>
<p id="p1">Swete distinguishes formal quotations<sup class="Note"><a class="Note">1</a></sup><span class="mnote">
<sup>1</sup>A footnote that must not be read.</span>.</p>
<span class="pb" id="v.ii-Page_382">p. 382</span>
<p class="center"><i>Table of O. T. passages quoted in the N. T.</i></p>
<table id="t1">
 <tr id="r1"><td rowspan="2">Gen.</td><td>{gen127} ({gen52})</td><td>Mt.</td><td>xix. 4, Mc. x. 6</td></tr>
 <tr id="r2"><td>ii. 2<sup class="Note"><a class="Note">2</a></sup></td><td>Heb.</td><td>iv. 4</td></tr>
 <tr id="r3"><td></td><td>xxii. 16 f.</td><td></td><td>vi. 13 f.</td></tr>
 <tr id="r4"><td>Deut.</td><td>xxxii. 43 (Ps. xcvi. 7)</td><td>Heb.</td><td>i. 6</td></tr>
 <tr id="r5"><td>2 Regn.</td><td>vii. 8, 14</td><td>2 Cor.</td><td>vi. 18, Heb. i. 5</td></tr>
 <tr id="r6"><td>Ps.</td><td>{ps39}</td><td>Heb.</td><td>x. 5—7</td></tr>
 <tr id="r7"><td>xv. 8—11</td><td>Acts</td><td>ii. 25—28</td></tr>
</table>
<span class="pb" id="v.ii-Page_383">p. 383</span>
<table id="t2">
 <tr id="r8"><td>2 Esdr.</td><td>xix. 29</td><td>Rom.</td><td>x. 5</td></tr>
 <tr id="r9"><td>Hos.</td><td>xi. 1</td><td>Mt.</td><td>ii. 15</td></tr>
 <tr id="r10"><td>Zech.</td><td>iii. 2</td><td>Jude</td><td>9 (?)</td></tr>
</table>
<p>Thus upon a rough estimate the passages directly quoted are counted.</p>
<p class="center">(1) <i>Quotations in the Synoptic Gospels.</i></p>
<table id="t3">
 <tr><td colspan="2">Mt.</td><td colspan="2">Mc.</td><td colspan="2">Lc.</td><td>O.T.</td></tr>
 <tr id="s1"><td>ii.</td><td>15</td><td></td><td></td><td></td><td></td><td>Hos. xi. 1</td></tr>
 <tr id="s2"><td></td><td>18</td><td></td><td></td><td></td><td></td><td>Jer. xxxviii. 15</td></tr>
 <tr id="s3"><td>xxvi.</td><td>31</td><td>xiv.</td><td>27</td><td></td><td></td><td>Zech. xiii. 7</td></tr>
</table>
<p class="center">(2) <i>Quotations in the Fourth Gospel.</i></p>
<table id="t4">
 <tr id="j1"><td>Jo.</td><td>xix. 36</td><td>Exod.</td><td>xii. 46 (Num. ix. 12)</td></tr>
 <tr id="j2"><td></td><td>37</td><td></td><td>Zech. xii. 10</td></tr>
</table>
<p>Some interesting results follow.</p>
<table id="t5"><tr><td>Gen.</td><td>i. 1</td><td>Jo.</td><td>i. 1</td></tr></table>
</body></html>
""".format(gen127=_a("Gen.1.html#Gen.1.27", "i. 27"), gen52=_a("Gen.5.html#Gen.5.2", "v. 2"),
           ps39=_a("Ps.40.html#Ps.40.6", "xxxix. 7—9"))    # the ASV link says Ps 40:6: never used


class SyntheticPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = Path(tempfile.mkdtemp(prefix="swete_page_", dir=_SANDBOX))
        cls.path = cls.dir / "page.html"
        cls.path.write_text(PAGE, encoding="utf-8")
        cls.sha, _size = Q._file_sha256(cls.path)
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            cls.data = Q.parse_swete_html(cls.path, expected_sha256=cls.sha, expected_ot_rows=10)
        cls.table = Q.SweteTable(cls.data)

    def row(self, tr_id):
        return next(r for r in self.table.rows if r.get("tr_id") == tr_id)

    def test_sections_and_counts(self):
        c = self.data["counts"]
        self.assertEqual((c["ot_order_tables"], c["nt_order_tables"]), (2, 2))
        self.assertEqual(c["ot_order"]["rows"], 10)
        self.assertEqual(c["ot_order"]["rows_per_table"], {1: 7, 2: 3})
        self.assertEqual(c["nt_order"]["rows"], 5)                   # header row skipped, t5 after the end
        self.assertEqual(c["ot_order"]["rows_with_errors"] + c["nt_order"]["rows_with_errors"], 0)
        self.assertTrue(all(r["checks"] == [] for r in self.table.rows))
        self.assertEqual([r["row"] for r in self.table.rows][:2], ["ot-001", "ot-002"])
        self.assertEqual(self.row("s1")["row"], "nt-001")
        self.assertEqual((self.row("r1")["page"], self.row("r8")["page"]), (382, 383))
        self.assertEqual(self.data["schema"], Q.SCHEMA)
        self.assertEqual(self.data["parser_version"], Q.PARSER_VERSION)
        self.assertTrue(self.data["source"]["sha256"] == Q.SWETE_SOURCE["sha256"])
        self.assertFalse(self.data["source"]["sha256_matches"])
        self.assertEqual(self.data["source"]["parsed_sha256"], self.sha)

    def test_printed_text_not_hyperlinks(self):
        r = self.row("r6")
        self.assertEqual(r["printed"]["ot"], "xxxix. 7—9")
        self.assertEqual([Q.Span.from_dict(s).label() for s in r["ot"]], ["psalms 39:7-9"])
        self.assertNotIn("Ps.40", json.dumps(self.data))
        self.assertNotIn("footnote", json.dumps(self.data, ensure_ascii=False))
        self.assertEqual(self.row("r2")["printed"]["ot"], "ii. 2")     # footnote marker dropped

    def test_rowspan_and_continuations(self):
        r1, r2, r3 = self.row("r1"), self.row("r2"), self.row("r3")
        self.assertEqual([Q.Span.from_dict(s).label() for s in r1["ot_alternates"]], ["genesis 5:2"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in r1["nt"]], ["matthew 19:4", "mark 10:6"])
        self.assertTrue(r2["ot_book_carried"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in r2["ot"]], ["genesis 2:2"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in r3["ot"]], ["genesis 22:16-17"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in r3["nt"]], ["hebrews 6:13-14"])
        self.assertTrue(r3["nt_book_carried"])
        r7 = self.row("r7")                                            # three cells, no rowspan
        self.assertEqual([Q.Span.from_dict(s).label() for s in r7["ot"]], ["psalms 15:8-11"])
        self.assertTrue(any("three cells" in n for n in r7["normalisations"]))
        r8, r9, r10 = self.row("r8"), self.row("r9"), self.row("r10")
        self.assertEqual([Q.Span.from_dict(s).label() for s in r8["ot"]], ["nehemiah 9:29"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in r9["ot"]], ["hosea 11:1"])
        self.assertTrue(r10["query"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in r10["nt"]], ["jude 1:9"])

    def test_pairs_roles_and_cross_product(self):
        heb16 = self.table.pairs_for_nt("hebrews", 1, 6)
        self.assertEqual(sorted((p.role, p.ot.label()) for p in heb16),
                         [("alternate", "psalms 96:7"), ("primary", "deuteronomy 32:43")])
        r5 = [p for p in self.table.pairs if p.row == self.row("r5")["row"]]
        self.assertEqual(len(r5), 4)
        self.assertTrue(all(p.pairing == Q.PAIRING_CROSS for p in r5))
        self.assertTrue(all(p.pairing == Q.PAIRING_PRINTED for p in heb16))
        self.assertEqual(self.data["counts"]["ot_order"]["rows_cross_product_pairing"], 1)
        compact = [p for p in self.data["pairs"] if p["row"] == self.row("r5")["row"]]
        self.assertTrue(all(p["pairing"] == Q.PAIRING_CROSS for p in compact))

    def test_nt_order_tables(self):
        s1, s3 = self.row("s1"), self.row("s3")
        self.assertEqual(s1["section"], "Quotations in the Synoptic Gospels")
        self.assertEqual([Q.Span.from_dict(s).label() for s in s1["nt"]], ["matthew 2:15"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in s1["ot"]], ["hosea 11:1"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in self.row("s2")["nt"]], ["matthew 2:18"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in s3["nt"]], ["matthew 26:31", "mark 14:27"])
        j1, j2 = self.row("j1"), self.row("j2")
        self.assertEqual([Q.Span.from_dict(s).label() for s in j1["ot_alternates"]], ["numbers 9:12"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in j2["nt"]], ["john 19:37"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in j2["ot"]], ["zechariah 12:10"])
        self.assertEqual(j2["section"], "Quotations in the Fourth Gospel")

    def test_warnings(self):
        with self.assertWarns(Q.SweteSourceWarning):
            Q.parse_swete_html(self.path, expected_ot_rows=None)          # default sha: not this page
        with self.assertWarns(Q.SweteSourceWarning):
            Q.parse_swete_html(self.path, expected_sha256=self.sha)       # 10 rows, 171 expected
        with self.assertWarns(Q.SweteSourceWarning):
            t = Q.load_swete_table(self.path)                             # .html: parsed on the fly
        self.assertEqual(len(t.rows), 15)

    def test_json_round_trip_and_format(self):
        out = self.dir / "table.json"
        Q.write_swete_json(self.data, out)
        text = out.read_text(encoding="utf-8")
        self.assertEqual(json.loads(text), json.loads(json.dumps(self.data, ensure_ascii=False)))
        self.assertEqual(Q.dump_swete_json(json.loads(text)), text)
        self.assertEqual(len(text.splitlines()), len(self.data) + 4 + len(self.data["rows"]) + len(self.data["pairs"]))
        self.assertEqual(Q.load_swete_table(out).to_dict(), json.loads(text))
        with self.assertRaises(ValueError):
            Q.SweteTable({"schema": "something else"})


# =====================================================================================================
# the vendored table
# =====================================================================================================

class VendoredTableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.table = Q.load_swete_table()
        cls.text = Q.VENDORED_PATH.read_text(encoding="utf-8")

    def rows(self, group, ot=None, nt=None):
        out = []
        for r in self.table.rows_of(group):
            if ot is not None and ot not in [Q.Span.from_dict(s).label() for s in r["ot"] + r["ot_alternates"]]:
                continue
            if nt is not None and nt not in [Q.Span.from_dict(s).label() for s in r["nt"]]:
                continue
            out.append(r)
        return out

    def test_source_and_counts(self):
        src = self.table.source
        self.assertEqual(src["sha256"], "e4e0369d7bc707b19348549598f87de293c15d021710ef4ee80b163a7b69beef")
        self.assertTrue(src["sha256_matches"])
        self.assertEqual(src["licence"], "Public Domain")
        self.assertIn("Swete", src["author"])
        self.assertEqual(self.table.parser_version, Q.PARSER_VERSION)
        c = self.table.counts
        self.assertEqual(c["ot_order"]["rows"], Q.EXPECTED_OT_ORDER_ROWS)
        self.assertEqual(c["ot_order"]["rows"], 171)
        self.assertEqual(c["ot_order"]["rows_per_table"], {"1": 27, "2": 39, "3": 44, "4": 40, "5": 21})
        self.assertEqual(c["ot_order_tables"], 5)
        self.assertEqual(c["nt_order_tables"], 8)
        self.assertEqual(c["ot_order"]["rows_with_errors"], 0)
        self.assertEqual(c["nt_order"]["rows_with_errors"], 0)
        self.assertEqual(len({r["row"] for r in self.table.rows}), len(self.table.rows))
        self.assertEqual(len(self.table.pairs), len(json.loads(self.text)["pairs"]))

    def test_known_rows(self):
        r = self.rows("ot_order", nt="hebrews 1:6")
        self.assertEqual(len(r), 1)
        self.assertEqual([Q.Span.from_dict(s).label() for s in r[0]["ot"]], ["deuteronomy 32:43"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in r[0]["ot_alternates"]], ["psalms 96:7"])
        r = self.rows("nt_order", nt="hebrews 1:6")
        self.assertEqual([Q.Span.from_dict(s).label() for s in r[0]["ot"]], ["psalms 96:7"])
        self.assertEqual([Q.Span.from_dict(s).label() for s in r[0]["ot_alternates"]], ["deuteronomy 32:43"])
        r = self.rows("ot_order", ot="psalms 15:8-11")
        self.assertEqual([Q.Span.from_dict(s).label() for s in r[0]["nt"]], ["acts 2:25-28"])
        self.assertEqual(r[0]["printed"]["ot"], "xv. 8—11")
        r = self.rows("ot_order", ot="psalms 39:7-9")
        self.assertEqual([Q.Span.from_dict(s).label() for s in r[0]["nt"]], ["hebrews 10:5-7"])
        r = self.rows("ot_order", ot="nehemiah 9:29")
        self.assertEqual(r[0]["printed"]["ot"], "xviii. 5 (2 Esdr. xix. 29)")
        self.assertEqual([Q.Span.from_dict(s).label() for s in r[0]["ot"]], ["leviticus 18:5"])
        r = self.rows("ot_order", ot="zechariah 3:2")
        self.assertEqual([Q.Span.from_dict(s).label() for s in r[0]["nt"]], ["jude 1:9"])
        self.assertEqual(self.rows("ot_order", ot="hosea 11:1", nt="matthew 2:15")[0]["printed"]["ot"], "xi. 1")
        # John 19:37 / Zech 12:10 is only in the New Testament order tables
        self.assertEqual(self.rows("ot_order", nt="john 19:37"), [])
        self.assertEqual(len(self.rows("nt_order", ot="zechariah 12:10", nt="john 19:37")), 1)

    def test_logged_slips_and_queries(self):
        slips = {r["row"]: r["normalisations"] for r in self.table.rows if r["normalisations"]}
        self.assertEqual(sorted(slips), ["ot-035", "ot-043", "ot-141"])
        self.assertEqual(sorted(r["row"] for r in self.table.rows if r["query"]), ["nt-137", "ot-045", "ot-163"])
        # nt-138 prints '20' under 'ii. 9' (1 Cor): read as 1 Cor 2:20, which does not exist; reported, not fixed
        checks = {r["row"]: r["checks"] for r in self.table.rows if r["checks"]}
        self.assertEqual(list(checks), ["nt-138"])
        self.assertIn("1-corinthians 2:20", checks["nt-138"][0])
        self.assertEqual(self.table.counts["nt_order"]["rows_with_checks"], 1)
        cross = sorted({p.row for p in self.table.pairs if p.pairing == Q.PAIRING_CROSS})
        self.assertEqual(cross, ["nt-026", "nt-063", "ot-043", "ot-046", "ot-060"])

    def test_every_pair_resolves_to_studio_books(self):
        for p in self.table.pairs:
            self.assertIsNotNone(p.nt.book, p)
            self.assertIsNotNone(p.ot.book, p)
            self.assertIn(p.nt.book, Q.nt_books_with_greek(), p)
            self.assertGreaterEqual(p.ot.verse, 1, p)

    def test_no_running_text_and_stable_format(self):
        refs_only = re.compile(r"^[A-Za-z0-9 .,;—–+()?-]*$")             # printed references, no prose
        for r in self.table.rows:
            for v in r["printed"].values():
                self.assertRegex(v, refs_only, r["row"])
                self.assertLess(len(v), 160, r["row"])
        self.assertEqual(Q.dump_swete_json(json.loads(self.text)), self.text)
        for s in KNOWN_TIER5_SIGLA:
            self.assertNotIn(s, self.text)

    def test_pairs_for_nt(self):
        got = {(p.row, p.role, p.ot.label()) for p in self.table.pairs_for_nt("acts", 2, 27)}
        self.assertIn(("ot-067", "primary", "psalms 15:8-11"), got)
        self.assertIn("hebrews", self.table.nt_books())

    @unittest.skipUnless(os.environ.get("CTS_TRILINGUAL_SWETE_HTML")
                         and Path(os.environ.get("CTS_TRILINGUAL_SWETE_HTML", "")).is_file(),
                         "CTS_TRILINGUAL_SWETE_HTML does not name the saved CCEL page")
    def test_reparse_saved_page_equals_vendored(self):
        with warnings.catch_warnings():
            warnings.simplefilter("error")
            data = Q.parse_swete_html(os.environ["CTS_TRILINGUAL_SWETE_HTML"])
        self.assertEqual(Q.dump_swete_json(data), self.text)


# =====================================================================================================
# numbering bridge (vendored versification; no exports needed)
# =====================================================================================================

class NumberingTests(unittest.TestCase):
    def test_greek_psalm_to_saints_and_mt(self):
        m = Q.map_ot_ref("psalms", 39, 7)
        self.assertTrue(m["in_studio_greek"])
        self.assertEqual(m["status"], STATUS_ALIGNED)
        s = m["saints"][0]
        self.assertEqual(s["ref"], [39, 7])
        self.assertEqual((s["hebrew"]["refs"], s["hebrew"]["cardinality"]), ([[40, 7]], "1"))
        self.assertEqual(s["latin"]["refs"], [[39, 7]])
        self.assertEqual(Q.map_ot_ref("psalms", 96, 7)["saints"][0]["hebrew"]["refs"], [[97, 7]])
        self.assertEqual(Q.map_ot_ref("psalms", 15, 8)["saints"][0]["hebrew"]["refs"], [[16, 8]])

    def test_printed_ref_missing_from_studio_greek(self):
        m = Q.map_ot_ref("joel", 2, 28)                              # the Studio Greek has Joel 3:1-5
        self.assertFalse(m["in_studio_greek"])
        self.assertEqual((m["status"], m["reason"]), (STATUS_UNCERTAIN, Q.REASON_NOT_IN_STUDIO_GREEK))
        self.assertEqual(m["saints"], [])
        m = Q.map_ot_ref("joel", 3, 1)
        self.assertEqual(m["saints"][0]["latin"]["refs"], [[2, 28]])

    def test_nt_refs(self):
        m = Q.map_nt_ref("hebrews", 10, 5)
        s = m["saints"][0]
        self.assertEqual(s["hebrew"]["status"], STATUS_MISSING_DATA)
        self.assertEqual(s["latin"]["refs"], [[10, 5]])


# =====================================================================================================
# formulas and tokens
# =====================================================================================================

class FormulaTests(unittest.TestCase):
    def kinds(self, text):
        return [(f["kind"], _nfc(f["matched"]), _nfc(f["segment_text"])) for f in Q.find_formulas(text)]

    def test_scripture_formulas(self):
        got = self.kinds("καὶ πάλιν ἑτέρα γραφὴ λέγει· Ὄψονται εἰς ὃν ἐξεκέντησαν.")
        self.assertIn((Q.FORMULA_SCRIPTURE, "γραφὴ", "Ὄψονται εἰς ὃν ἐξεκέντησαν."), got)
        got = self.kinds("ἵνα πληρωθῇ τὸ ῥηθὲν ὑπὸ κυρίου διὰ τοῦ προφήτου λέγοντος· Ἐξ Αἰγύπτου ἐκάλεσα τὸν υἱόν μου.")
        self.assertEqual([(k, m) for k, m, _s in got], [(Q.FORMULA_SCRIPTURE, "πληρωθῇ"), (Q.FORMULA_SCRIPTURE, "ῥηθὲν"),
                                                        (Q.FORMULA_SPEAKER, "προφήτου λέγοντος")])
        self.assertTrue(all(s == "Ἐξ Αἰγύπτου ἐκάλεσα τὸν υἱόν μου." for _k, _m, s in got))
        # final sigma: the word lists are bare keys too (γραφῆς, Μωϋσῆς)
        got = self.kinds("καθὼς ἡ γραφῆς φωνή· Ἰδού")
        self.assertEqual(got[0][:2], (Q.FORMULA_SCRIPTURE, "γραφῆς"))
        got = self.kinds("Μωϋσῆς γὰρ γράφει τὴν δικαιοσύνην")
        self.assertEqual(got[0][:2], (Q.FORMULA_SPEAKER, "Μωϋσῆς γὰρ γράφει"))
        got = self.kinds("καθὼς γέγραπται· Ἰδοὺ τίθημι ἐν Σιὼν λίθον προσκόμματος")
        self.assertEqual(got[0][:2], (Q.FORMULA_SCRIPTURE, "γέγραπται"))

    def test_speaker_and_speech(self):
        got = self.kinds("Δαυὶδ γὰρ λέγει εἰς αὐτόν· Προορώμην τὸν κύριον ἐνώπιόν μου διὰ παντός")
        self.assertEqual(got[0][:2], (Q.FORMULA_SPEAKER, "Δαυὶδ γὰρ λέγει"))
        self.assertTrue(got[0][2].startswith("Προορώμην"))
        got = self.kinds("διὸ εἰσερχόμενος εἰς τὸν κόσμον λέγει· Θυσίαν καὶ προσφορὰν οὐκ ἠθέλησας")
        self.assertEqual(got, [(Q.FORMULA_SPEECH, "λέγει", "Θυσίαν καὶ προσφορὰν οὐκ ἠθέλησας")])
        for f in Q.find_formulas("Δαυὶδ γὰρ λέγει εἰς αὐτόν· Προορώμην"):
            self.assertEqual(f["label"], Q.HEURISTIC)

    def test_no_formula(self):
        self.assertEqual(Q.find_formulas("Οὕτως γὰρ ἠγάπησεν ὁ θεὸς τὸν κόσμον ὥστε τὸν υἱὸν τὸν μονογενῆ ἔδωκεν"), [])
        self.assertEqual(Q.find_formulas(""), [])

    def test_greek_tokens(self):
        text = "καὶ ἐπιβλέψονται πρὸς μὲ ἀνθ᾽ ὧν κατωρχήσαντο, ἐπʼ αὐτῷ."
        toks = Q.greek_tokens(text)
        self.assertEqual([t.bare for t in toks], ["και", "επιβλεψονται", "προσ", "με", "ανθ", "ων", "κατωρχησαντο",
                                                  "επ", "αυτω"])
        nfc = _nfc(text)
        for t in toks:
            self.assertEqual(nfc[t.start:t.end], t.surface)

    def test_function_forms_are_bare(self):
        for f in Q.GREEK_FUNCTION_FORMS:
            self.assertEqual(greek_bare(f), f)
        self.assertIn("και", Q.GREEK_FUNCTION_FORMS)
        self.assertNotIn("σωμα", Q.GREEK_FUNCTION_FORMS)


# =====================================================================================================
# a tiny Greek world through a fake reader
# =====================================================================================================

class _Rec:
    def __init__(self, text):
        self.critical_text = text


class _Look:
    def __init__(self, text):
        self.status = PRESENT if text is not None else STATUS_MISSING_DATA
        self.text = text or ""


class _Chapter:
    def __init__(self, verses):
        self.present = True
        self.verses = {v: _Rec(t) for v, t in verses.items()}


class FakeReader:
    """The four calls of ``exports.ExportsReader`` that quotations.py makes."""

    open_only = True
    root = "fake"

    def __init__(self, texts):
        self.texts = texts                               # {(lang, book, c, v): text}

    def chapter_files(self, lang, book):
        return {c: "%s/%s/%d" % (lang, book, c) for (l, b, c, _v) in self.texts if l == lang and b == book}

    def chapter(self, lang, book, chapter):
        return _Chapter({v: t for (l, b, c, v), t in self.texts.items() if (l, b, c) == (lang, book, chapter)})

    def verse(self, lang, book, chapter, verse):
        return _Look(self.texts.get((lang, book, chapter, verse)))


FORMULAIC = "καὶ ἐλάλησεν κύριος πρὸς Μωυσῆν λέγων"
WORLD = {
    ("greek", "psalms", 39, 7): "θυσίαν καὶ προσφορὰν οὐκ ἠθέλησας, σῶμα δὲ κατηρτίσω μοι· ὁλοκαύτωμα καὶ περὶ "
                                "ἁμαρτίας οὐκ ᾔτησας.",
    ("greek", "psalms", 39, 8): "τότε εἶπον Ἰδοὺ ἥκω, ἐν κεφαλίδι βιβλίου γέγραπται περὶ ἐμοῦ·",
    ("greek", "psalms", 39, 9): "τοῦ ποιῆσαι τὸ θέλημά σου ὁ θεός μου ἐβουλήθην, καὶ τὸν νόμον σου ἐν μέσῳ τῆς "
                                "καρδίας μου.",
    ("greek", "hosea", 11, 1): "Ὅτι νήπιος Ἰσραὴλ καὶ ἐγὼ ἠγάπησα αὐτόν, καὶ ἐξ Αἰγύπτου μετεκάλεσα τὰ τέκνα αὐτοῦ.",
    ("greek", "hebrews", 10, 5): "διὸ εἰσερχόμενος εἰς τὸν κόσμον λέγει· Θυσίαν καὶ προσφορὰν οὐκ ἠθέλησας, σῶμα "
                                 "δὲ κατηρτίσω μοι·",
    ("greek", "hebrews", 10, 6): "ὁλοκαυτώματα καὶ περὶ ἁμαρτίας οὐκ εὐδόκησας.",
    ("greek", "hebrews", 10, 7): "τότε εἶπον· Ἰδοὺ ἥκω, ἐν κεφαλίδι βιβλίου γέγραπται περὶ ἐμοῦ, τοῦ ποιῆσαι, ὁ θεός, "
                                 "τὸ θέλημά σου.",
    ("greek", "hebrews", 10, 20): "ἣν ἐνεκαίνισεν ἡμῖν ὁδὸν πρόσφατον καὶ ζῶσαν διὰ τοῦ καταπετάσματος.",
    ("greek", "hebrews", 11, 1): "Ἔστιν δὲ πίστις ἐλπιζομένων ὑπόστασις, καθὼς γέγραπται· Μηδεὶς οἶδεν.",
    ("greek", "matthew", 2, 15): "καὶ ἦν ἐκεῖ ἕως τῆς τελευτῆς Ἡρῴδου· ἵνα πληρωθῇ τὸ ῥηθὲν ὑπὸ κυρίου διὰ τοῦ "
                                 "προφήτου λέγοντος· Ἐξ Αἰγύπτου ἐκάλεσα τὸν υἱόν μου.",
    ("greek", "matthew", 1, 2): " ".join([FORMULAIC] * 3) + " ἁγίοις ἀδελφοῖς",
}
for _v in range(1, 6):                                   # the formula, in five OT verses (more than max_df = 3)
    WORLD[("greek", "leviticus", 1, _v)] = FORMULAIC + " Λάλησον τοῖς υἱοῖς Ἰσραὴλ ἐν %s" % ["α", "β", "γ", "δ", "ε"][_v - 1]
WORLD[("greek", "leviticus", 2, 1)] = "ἁγίοις ἀδελφοῖς ἐν Χριστῷ πιστοῖς χάρις ὑμῖν"

TINY_PARAMS = {"n": 3, "stop_top_k": 3, "max_frequent": 1, "max_df": 3, "min_covered": 4, "min_content": 2,
               "min_idf": 0.0}


class ShingleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reader = FakeReader(WORLD)
        cls.index = Q.ShingleIndex(cls.reader, params=TINY_PARAMS)

    def toks(self, book, c, v):
        return Q.greek_tokens(WORLD[("greek", book, c, v)])

    def test_index_shape(self):
        d = self.index.describe()
        self.assertEqual(d["books"], 3)                     # leviticus, psalms, hosea (canonical order)
        self.assertEqual(self.index.books, ["leviticus", "psalms", "hosea"])
        self.assertEqual(d["label"], Q.HEURISTIC)
        self.assertEqual(self.index.frequent, frozenset({"και", "εν", "ισραηλ"}))   # the 3 most frequent forms
        self.assertNotIn("ελαλησεν κυριος προς", self.index.postings)        # formulaic: dropped
        self.assertGreaterEqual(self.index.dropped_formulaic, 1)
        self.assertIn("σωμα δε κατηρτισω", self.index.postings)
        # a shingle crossing the verse boundary 39:8 / 39:9 is posted to both verses
        cross = "περι εμου του"
        self.assertEqual(sorted(self.index.verses[i].verse for i in self.index.postings[cross]), [8, 9])

    def test_match_heb_10_5(self):
        got = Q.match_verse(self.index, ("hebrews", 10, 5), self.toks("hebrews", 10, 5))
        self.assertEqual([c.ot for c in got], [("psalms", 39, 7)])
        c = got[0]
        self.assertGreaterEqual(c.covered, 8)
        self.assertEqual(c.longest_run, c.covered)
        self.assertIn("σωμα δε κατηρτισω", c.shingles)
        self.assertEqual(c.to_dict()["label"], Q.HEURISTIC)
        self.assertEqual(Q.match_verse(self.index, ("hebrews", 10, 5), self.toks("hebrews", 10, 5),
                                       min_covered=99), [])

    def test_repeated_shingles_count_once(self):
        toks = Q.greek_tokens("σῶμα δὲ κατηρτίσω σῶμα δὲ κατηρτίσω σῶμα δὲ κατηρτίσω μοι")
        hits = self.index.match(toks)
        vid = self.index.by_ref[("psalms", 39, 7)]
        self.assertEqual(sorted(hits[vid]["covered"]), [0, 1, 2, 7, 8, 9])   # first occurrence of each shingle
        self.assertEqual(len(hits[vid]["shingles"]), len(set(hits[vid]["shingles"])))
        got = Q.match_verse(self.index, ("matthew", 1, 2), self.toks("matthew", 1, 2))
        self.assertEqual(got, [])                        # a refrain of the formula finds nothing

    def test_thresholds(self):
        toks = self.toks("matthew", 2, 15)               # shares only 'εξ αιγυπτου' with Hosea 11:1
        self.assertEqual(Q.match_verse(self.index, ("matthew", 2, 15), toks), [])
        toks = Q.greek_tokens("ἁγίοις ἀδελφοῖς ἐν Χριστῷ")
        got = Q.match_verse(self.index, ("x", 1, 1), toks)
        self.assertEqual([c.ot for c in got], [("leviticus", 2, 1)])
        self.assertEqual(Q.match_verse(self.index, ("x", 1, 1), toks, min_content=4), [])
        self.assertEqual(Q.match_verse(self.index, ("x", 1, 1), toks, min_idf=99.0), [])

    def test_detect_candidates(self):
        ctx = SimpleNamespace(reader=self.reader)
        det = Q.detect_candidates(ctx, nt_books=["hebrews"], index=self.index)
        self.assertEqual(sorted(det), [("hebrews", 10, 5), ("hebrews", 10, 6), ("hebrews", 10, 7),
                                       ("hebrews", 10, 20), ("hebrews", 11, 1)])
        self.assertEqual([c.ot for c in det[("hebrews", 10, 7)]], [("psalms", 39, 8), ("psalms", 39, 9)])
        self.assertEqual(det[("hebrews", 10, 20)], [])
        idx2 = Q.shingle_index(ctx, params=TINY_PARAMS)                   # a fake reader is not cached
        self.assertEqual(idx2.postings, self.index.postings)


class HebPsColumnTests(unittest.TestCase):
    """Jerome's Psalter iuxta Hebraeos columns go through ``compare.version_columns`` (the public accessor):
    a local-only record in open output is ``excluded_from_open_output``, never ``version_not_loaded``."""

    @staticmethod
    def registry(licence):
        from studio.trilingual.versions import registry as R
        nv = R.NativeVerse("psalms", 40, 7, "aures autem perfodisti mihi", "aures autem perfodisti mihi", "slot")
        rec = R.make_record(id="Vulgate_HebPs", title="Psalterium iuxta Hebraeos (synthetic)", language="la",
                            script="Latn", numbering="MT", licence=licence, kind="tsv",
                            classification="lat-iuxta-hebraeos", verses={("psalms", 40, 7): nv}, books=("psalms",))
        return R.VersionRegistry([rec])

    def cols(self, registry, open_only=True):
        return Q._hebps_columns(SimpleNamespace(registry=registry, open_only=open_only), "psalms", [(39, 7)])

    def test_not_loaded(self):
        got, = self.cols(None)
        self.assertEqual((got["family"], got["status"], got["reason"], got["saints"]),
                         ("vulgate_hebps", STATUS_MISSING_DATA, "version_not_loaded", [39, 7]))

    def test_local_only_record_is_excluded_not_missing(self):
        from studio.trilingual import compare as C
        reg = self.registry("CC BY-NC 4.0")
        got, = self.cols(reg)
        self.assertEqual((got["family"], got["status"], got["reason"]),
                         ("vulgate_hebps", STATUS_MISSING_DATA, C.R_EXCLUDED_FROM_OPEN))
        self.assertEqual((got["text"], got["version_id"], got["title"]), ("", None, None))
        self.assertNotIn("perfodisti", json.dumps(got, ensure_ascii=False))
        local, = self.cols(reg, open_only=False)
        self.assertEqual((local["version_id"], local["text"]), ("Vulgate_HebPs", "aures autem perfodisti mihi"))

    def test_open_record_is_shown(self):
        got, = self.cols(self.registry("Public Domain"))
        self.assertEqual((got["version_id"], got["text"], got["distribution"], got["voting"]),
                         ("Vulgate_HebPs", "aures autem perfodisti mihi", "open", False))
        self.assertEqual(Q._hebps_columns(SimpleNamespace(registry=None, open_only=True), "isaiah", [(1, 1)]), [])


class QuotationIndexSyntheticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reader = FakeReader(WORLD)
        cls.index = Q.ShingleIndex(cls.reader, params=TINY_PARAMS)
        cls.ctx = SimpleNamespace(reader=cls.reader, pack=None, bridge=None, lemmatizer=None, registry=None,
                                  open_only=True)
        path = Path(tempfile.mkdtemp(prefix="swete_page_", dir=_SANDBOX)) / "page.html"
        path.write_text(PAGE, encoding="utf-8")
        sha, _n = Q._file_sha256(path)
        cls.swete = Q.SweteTable(Q.parse_swete_html(path, expected_sha256=sha, expected_ot_rows=None))

    def records(self, **kw):
        kw.setdefault("index", self.index)
        kw.setdefault("analyse", False)
        return {r["nt"]["label"]: r for r in (x.to_dict() for x in Q.quotation_index(self.ctx, **kw))}

    def test_ngram_only(self):
        recs = self.records(nt_books=["hebrews"], swete=False)
        self.assertEqual(sorted(recs), ["hebrews 10:5-7", "hebrews 11:1"])
        r = recs["hebrews 10:5-7"]
        self.assertEqual(r["kind"], "nt_quotation_passage")
        self.assertEqual(r["label"], Q.LABEL)
        self.assertEqual((r["n_candidates"], r["cardinality"]), (1, "1"))
        c = r["candidates"][0]
        self.assertEqual((c["ot"]["label"], c["sources"], c["in_swete"]), ("psalms 39:7-9", ["ngram"], False))
        self.assertEqual(c["detection"]["params"], self.index.params)
        self.assertEqual(c["mapping"][0]["saints"][0]["hebrew"]["refs"], [[40, 7]])
        self.assertNotIn("analysis", c)
        f = recs["hebrews 11:1"]                                          # a formula and no candidate
        self.assertEqual((f["n_candidates"], f["cardinality"], f["candidates"]), (0, "0", []))
        self.assertEqual(f["formulas"][0]["formulas"][0]["kind"], Q.FORMULA_SCRIPTURE)
        self.assertNotIn("hebrews 11:1", self.records(nt_books=["hebrews"], swete=False, formula_only=False))
        self.assertIn("licences", r)

    def test_swete_marks_and_adds_candidates(self):
        recs = self.records(nt_books=["hebrews", "matthew"], swete=self.swete)
        c = recs["hebrews 10:5-7"]["candidates"][0]
        self.assertEqual((c["sources"], c["in_swete"]), (["ngram", "swete"], True))
        sw = c["swete"][0]
        self.assertEqual((sw["printed"]["ot"], sw["role"], sw["pairing"]), ("xxxix. 7—9", "primary", "printed"))
        self.assertEqual(sw["numbering_check"]["outcome"], Q.CHECK_PRINTED)
        # Matt 2:15: no n-gram candidate; both tables of the page name Hos 11:1
        m = recs["matthew 2:15"]
        self.assertEqual([(x["ot"]["label"], x["sources"]) for x in m["candidates"]], [("hosea 11:1", ["swete"])])
        self.assertIsNone(m["candidates"][0]["detection"])
        self.assertEqual(sorted(s["group"] for s in m["candidates"][0]["swete"]), ["nt_order", "ot_order"])
        # Heb 1:6 and 1:5 are not in the fake world: no record
        self.assertFalse(any(k.startswith("hebrews 1:") for k in recs))

    def test_nothing_is_chosen(self):
        recs = self.records(nt_books=["hebrews"], swete=self.swete)
        for r in recs.values():
            self.assertEqual(r["n_candidates"], len(r["candidates"]))
            self.assertIn("none is chosen", r["note"])
            for c in r["candidates"]:
                self.assertNotIn("chosen", c)
                self.assertNotIn("best", c)


# =====================================================================================================
# agreement categories with fake pack / bridge / lemmatizer
# =====================================================================================================

class _Lemma:
    def __init__(self, i, lemma, gloss=""):
        self.id, self.lemma, self.gloss = i, lemma, gloss


class _LangPack:
    postings_status = PRESENT
    postings_reason = ""

    def __init__(self, verses, lemmas):
        self.verses, self.lemmas = verses, lemmas

    def verse_lemmas(self, slug, c, v):
        return list(self.verses.get((slug, c, v), ()))

    def lemma(self, i):
        x = self.lemmas.get(i)
        return _Lemma(i, x) if x else None


class _Pack:
    def __init__(self, langs):
        self.langs = langs

    def lang(self, l):
        return self.langs[l]


class _Bridge:
    def __init__(self, g2h):
        self.g2h = {k: frozenset(v) for k, v in g2h.items()}
        h2g = {}
        for g, hs in g2h.items():
            for h in hs:
                h2g.setdefault(h, set()).add(g)
        self.h2g = {k: frozenset(v) for k, v in h2g.items()}

    def partners(self, x_lang, i, y_lang):
        if (x_lang, y_lang) == ("greek", "hebrew"):
            return self.g2h.get(i, frozenset())
        if (x_lang, y_lang) == ("hebrew", "greek"):
            return self.h2g.get(i, frozenset())
        return frozenset()


class _Lemmatizer:
    def __init__(self, forms):
        self.forms = {greek_bare(k): v for k, v in forms.items()}      # bare form -> id

    def lemmatize(self, lang, text):
        return [(t, self.forms.get(greek_bare(t))) for t in tokenize(lang, text)]


G = {1: "θυσία", 2: "προσφορά", 3: "θέλω", 4: "σῶμα", 5: "καταρτίζω", 6: "κόσμος", 7: "εἰσέρχομαι", 8: "λέγω",
     9: "ὁλοκαύτωμα", 10: "οὖς", 20: "υἱός", 21: "Αἴγυπτος", 22: "καλέω", 23: "τέκνον", 24: "μετακαλέω"}
H = {101: "זֶבַח", 102: "מִנְחָה", 103: "חָפֵץ", 104: "אֹזֶן", 105: "כָּרָה", 106: "בָּשָׂר", 120: "בֵּן",
     121: "מִצְרַיִם", 122: "קָרָא"}
L = {201: "corpus", 202: "apto", 203: "auris", 204: "perficio", 205: "oblatio"}


def _fake_ctx():
    greek = _LangPack({("hebrews", 10, 5): {7, 6, 8, 1, 2, 3, 4, 5}, ("psalms", 39, 7): {1, 2, 3, 4, 5, 9},
                       ("matthew", 2, 15): {20, 21, 22}, ("hosea", 11, 1): {21, 23, 24}}, G)
    hebrew = _LangPack({("psalms", 39, 7): {101, 102, 103, 104, 105}, ("hosea", 11, 1): {120, 121, 122}}, H)
    latin = _LangPack({("hebrews", 10, 5): {201, 202, 205}, ("psalms", 39, 7): {203, 204, 205}}, L)
    bridge = _Bridge({1: {101, 102}, 2: {102}, 3: {103}, 4: {106}, 9: {101}, 10: {104}, 20: {120}, 21: {121},
                      22: {122}, 23: {120}, 24: {122}})
    forms = {"εισερχομενος": 7, "κοσμον": 6, "λεγει": 8, "θυσιαν": 1, "προσφοραν": 2, "ηθελησας": 3, "σωμα": 4,
             "ολοκαυτωμα": 9, "αιγυπτου": 21, "εκαλεσα": 22, "υιον": 20, "τεκνα": 23, "μετεκαλεσα": 24}
    return SimpleNamespace(reader=FakeReader(WORLD), pack=_Pack({"greek": greek, "hebrew": hebrew, "latin": latin}),
                           bridge=bridge, lemmatizer=_Lemmatizer(forms), registry=None, open_only=True)


class AgreementTests(unittest.TestCase):
    def cat(self, a):
        return {x["lemma"]: (x["category"], x["via"]) for x in a["nt_lemmas"]}

    def test_heb_10_5_lxx_only_and_residual(self):
        ctx = _fake_ctx()
        a = Q.analyse_candidate(ctx, [("hebrews", 10, 5)], [("psalms", 39, 7)])
        self.assertEqual(a["label"], Q.STATISTICAL)
        self.assertEqual(a["segment"]["formula"]["kind"], Q.FORMULA_SPEECH)
        cats = self.cat(a)
        self.assertEqual(cats["θυσία"], (Q.AGREE_BOTH, "lemmatizer"))
        self.assertEqual(cats["σῶμα"], (Q.AGREE_LXX_ONLY, "lemmatizer"))
        # κατηρτίσω is not resolved; the pack lemma no token took is credited to the quoted words
        self.assertEqual(cats["καταρτίζω"], (Q.AGREE_LXX_UNBRIDGEABLE, "pack_residual"))
        self.assertEqual(a["segment"]["unresolved_tokens"],
                         [{"ref": [10, 5], "in_quoted_words": ["κατηρτίσω"], "outside": []}])
        self.assertNotIn("κόσμος", cats)                 # before the formula: not quoted
        self.assertEqual([x["lemma"] for x in a["specific_agreements"]["lxx_only"]], ["σῶμα"])
        mt = {x["lemma"]: x["category"] for x in a["mt_lemmas"]}
        self.assertEqual(mt["אֹזֶן"], "neither")         # the MT's 'ear': no partner in the NT or the LXX
        self.assertEqual(mt["כָּרָה"], "unbridgeable")
        self.assertEqual(mt["זֶבַח"], "nt_and_lxx")
        self.assertTrue(a["mt"]["available"])
        self.assertEqual(a["mt"]["refs"][0]["hebrew"]["refs"], [[40, 7]])
        self.assertEqual(a["latin_lemmas"]["nt_only"], ["corpus", "apto"])
        self.assertEqual(a["latin_lemmas"]["ot_only"], ["auris", "perficio"])
        self.assertEqual(a["latin_lemmas"]["shared"], ["oblatio"])
        self.assertEqual(a["lxx_agreement"], 1.0)

    def test_matt_2_15_mt_only(self):
        ctx = _fake_ctx()
        a = Q.analyse_candidate(ctx, [("matthew", 2, 15)], [("hosea", 11, 1)])
        cats = self.cat(a)
        self.assertEqual(cats["υἱός"][0], Q.AGREE_MT_ONLY)
        self.assertEqual(cats["καλέω"][0], Q.AGREE_MT_ONLY)
        self.assertEqual(cats["Αἴγυπτος"][0], Q.AGREE_BOTH)
        sp = a["specific_agreements"]["mt_only"]
        self.assertEqual({x["lemma"]: [p["lemma"] for p in x["mt_partners_present"]] for x in sp},
                         {"υἱός": ["בֵּן"], "καλέω": ["קָרָא"]})
        self.assertEqual(a["mt_agreement"], 1.0)
        self.assertEqual(a["lxx_agreement"], round(1 / 3, 4))

    def test_residual_left_unplaced_when_ambiguous(self):
        ctx = _fake_ctx()
        ctx.pack.langs["greek"].verses[("hebrews", 10, 5)] = {7, 6, 8, 1, 2, 3, 4, 5, 9}
        del ctx.lemmatizer.forms["κοσμον"]               # an unresolved content word before the formula
        a = Q.analyse_candidate(ctx, [("hebrews", 10, 5)], [("psalms", 39, 7)])
        self.assertNotIn("καταρτίζω", self.cat(a))
        self.assertEqual(sorted(a["segment"]["unplaced_pack_lemmas"]), sorted(["καταρτίζω", "κόσμος", "ὁλοκαύτωμα"]))

    def test_without_lemmatizer_pack_lemmas_are_used(self):
        ctx = _fake_ctx()
        ctx.lemmatizer = None
        a = Q.analyse_candidate(ctx, [("hebrews", 10, 5)], [("psalms", 39, 7)])
        self.assertIn("κόσμος", self.cat(a))
        self.assertIn("no lemmatizer", a["basis"]["nt_lemmas"])
        self.assertEqual(self.cat(a)["κόσμος"], (Q.AGREE_UNBRIDGEABLE, "pack"))


# =====================================================================================================
# real data
# =====================================================================================================

_REAL_EXPORTS = exports.default_exports_root()
_HAVE_EXPORTS = all((_REAL_EXPORTS / d).is_dir() for d in exports.EXPORT_DIRS.values())
_REAL_PACK = pack.default_pack_dir()
_HAVE_PACK = all((_REAL_PACK / pack.pack_file(l)).is_file() for l in ("greek", "hebrew", "latin"))


def _cache_dir() -> Path:
    env = os.environ.get("CTS_TRILINGUAL_TEST_CACHE")
    if env:
        p = Path(env).resolve()
        if ROOT not in p.parents and p != ROOT:
            p.mkdir(parents=True, exist_ok=True)
            return p
    return Path(tempfile.mkdtemp(prefix="real_cache_", dir=_SANDBOX))


@unittest.skipUnless(_HAVE_EXPORTS and _HAVE_PACK, "committed chapter exports / Concordance pack not found")
class RealDataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from studio.trilingual import compare as C
        cache = _cache_dir()
        cls.ctx = C.CompareContext.default(bridge_cache=cache / "bridge.json.gz",
                                           lemmatizer_cache=cache / "lemmatizer.json.gz")
        cls.records = Q.quotation_index(cls.ctx, nt_books=["matthew", "john", "acts", "hebrews"])

    def record(self, book, c, v):
        for r in self.records:
            if r["nt"]["book"] == book and [c, v] in r["nt"]["refs"]:
                return r.to_dict()
        self.fail("no record for %s %d:%d" % (book, c, v))

    def cand(self, rec, label_prefix):
        got = [c for c in rec["candidates"] if c["ot"]["label"].startswith(label_prefix)]
        self.assertTrue(got, (label_prefix, [c["ot"]["label"] for c in rec["candidates"]]))
        return got[0]

    def cats(self, cand):
        return {_nfc(x["lemma"]): x for x in cand["analysis"]["nt_lemmas"]}

    def test_heb_10_5_body_is_an_lxx_only_agreement(self):
        r = self.record("hebrews", 10, 5)
        c = self.cand(r, "psalms 39:7")
        self.assertTrue(c["in_swete"])
        self.assertEqual(c["sources"], ["ngram", "swete"])
        self.assertEqual(c["mapping"][0]["saints"][0]["ref"], [39, 7])
        self.assertEqual(c["mapping"][0]["saints"][0]["hebrew"]["refs"], [[40, 7]])
        soma = self.cats(c)[_nfc("σῶμα")]
        self.assertTrue(soma["in_lxx"])
        self.assertEqual(soma["category"], Q.AGREE_LXX_ONLY)
        mt = {_nfc(x["lemma"]): x["category"] for x in c["analysis"]["mt_lemmas"]}
        self.assertEqual(mt[_nfc("אֹזֶן")], "neither")    # the MT's 'ear' has no partner in the NT
        lat = " ".join(t["text"] for col in c["texts"]["latin"] for t in col["texts"])
        self.assertIn("aures autem perfecisti mihi", lat)
        self.assertIn("corpus", c["analysis"]["latin_lemmas"]["nt_only"])
        self.assertIn("auris", c["analysis"]["latin_lemmas"]["ot_only"])
        heb = " ".join(t["text"] for col in c["texts"]["hebrew"] for t in col["texts"])
        self.assertIn("אזנים", _consonants(heb))
        hp = c["texts"]["latin_iuxta_hebraeos"]                      # no registry passed: reported missing
        self.assertTrue(hp and all(x["status"] == STATUS_MISSING_DATA for x in hp))

    def test_heb_1_6_reports_every_candidate(self):
        r = self.record("hebrews", 1, 6)
        labels = {c["ot"]["label"]: c for c in r["candidates"]}
        self.assertIn("deuteronomy 32:43", labels)
        self.assertIn("psalms 96:7", labels)
        self.assertTrue(labels["deuteronomy 32:43"]["in_swete"] and labels["psalms 96:7"]["in_swete"])
        self.assertEqual(r["cardinality"], "many")
        self.assertEqual(labels["psalms 96:7"]["mapping"][0]["saints"][0]["hebrew"]["refs"], [[97, 7]])
        roles = {(s["row"], s["role"]) for c in r["candidates"] for s in c["swete"]}
        self.assertIn(("ot-059", "primary"), roles)
        self.assertIn(("nt-171", "primary"), roles)

    def test_matt_2_15_my_son_agrees_with_the_mt(self):
        r = self.record("matthew", 2, 15)
        c = self.cand(r, "hosea 11:1")
        self.assertTrue(c["in_swete"])
        self.assertNotIn("ngram", c["sources"])                    # not an LXX rendering: no shared trigram
        greek = " ".join(t["text"] for t in c["texts"]["greek"])
        self.assertIn(_nfc("τὰ τέκνα αὐτοῦ"), _nfc(greek))
        son = self.cats(c)[_nfc("υἱός")]
        self.assertEqual(son["category"], Q.AGREE_MT_ONLY)
        self.assertFalse(son["in_lxx"])
        self.assertIn(_nfc("בֵּן"), [_nfc(p["lemma"]) for p in son["mt_partners_present"]])

    def test_john_19_37_pierced_agrees_with_the_mt(self):
        r = self.record("john", 19, 37)
        c = self.cand(r, "zechariah 12:10")
        self.assertEqual([s["row"] for s in c["swete"]], ["nt-058"])
        greek = " ".join(t["text"] for t in c["texts"]["greek"])
        self.assertIn(_nfc("κατωρχήσαντο"), _nfc(greek))
        pierce = self.cats(c)[_nfc("ἐκκεντέω")]
        self.assertEqual(pierce["category"], Q.AGREE_MT_ONLY)
        self.assertEqual(pierce["via"], "pack_residual")           # the lemmatizer leaves ἐξεκέντησαν unresolved
        self.assertIn(_nfc("דָּקַר"), [_nfc(p["lemma"]) for p in pierce["mt_partners_present"]])

    def test_acts_2_25_psalm_15_is_mt_16(self):
        r = self.record("acts", 2, 25)
        self.assertEqual(r["nt"]["label"], "acts 2:25-28")
        c = self.cand(r, "psalms 15:8")
        self.assertEqual(c["sources"], ["ngram", "swete"])
        self.assertEqual([m["saints"][0]["hebrew"]["refs"][0] for m in c["mapping"]],
                         [[16, 8], [16, 9], [16, 10], [16, 11]])
        self.assertEqual(r["formulas"][0]["formulas"][0]["kind"], Q.FORMULA_SPEAKER)
        self.assertGreater(c["analysis"]["lxx_agreement"], 0.8)

    def test_recall_against_swete(self):
        rec = Q.measure_recall(self.ctx)
        g = rec["groups"]["ot_order"]
        self.assertEqual(g["pairs"], 270)
        # measured on this checkout's exports with DEFAULT_PARAMS (tuned on these pairs): 148 / 270 = 0.548
        self.assertGreaterEqual(g["recall_strict"], 0.5)
        self.assertGreaterEqual(g["recall_with_numbering_check"], g["recall_strict"])
        self.assertGreaterEqual(g["row_recall_strict"], g["recall_strict"])
        self.assertEqual(len(g["missed"]), g["measured"] - g["found_with_numbering_check"])
        self.assertGreaterEqual(rec["groups"]["nt_order"]["recall_strict"], 0.5)

    def test_numbering_check_suggests_without_replacing(self):
        t = Q.load_swete_table()
        p = next(p for p in t.pairs if p.row == "ot-118")                 # Joel ii. 28-32 -> Acts ii. 17-21
        chk = Q.check_numbering(self.ctx, p)
        self.assertEqual(chk["outcome"], Q.CHECK_ABSENT)
        self.assertEqual(p.ot.label(), "joel 2:28-32")
        r = self.record("acts", 2, 17)
        c = self.cand(r, "joel 3:1")
        self.assertTrue(c["in_swete"])
        self.assertEqual(c["swete"][0]["ot"], "joel 2:28-32")

    def test_deterministic_and_open_only(self):
        a = [r.to_dict() for r in Q.quotation_index(self.ctx, nt_books=["jude", "2-peter"])]
        b = [r.to_dict() for r in Q.quotation_index(self.ctx, nt_books=["jude", "2-peter"])]
        for x in a + b:
            x.pop("index", None)
        self.assertEqual(a, b)
        self.assertTrue(self.ctx.reader.open_only)
        dump = json.dumps([r.to_dict() for r in self.records], ensure_ascii=False)
        for s in KNOWN_TIER5_SIGLA:
            self.assertNotIn(s, dump)


if __name__ == "__main__":
    unittest.main()
