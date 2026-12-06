"""Tests for the Saints English fidelity check (studio/trilingual/english.py).

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported (AGENTS.md invariant 1).  Groups:

* parser: synthetic ``<Book>.txt`` / ``verses.json`` text covering every label shape the Saints English uses
  (lettered sub-verses, ``5:preface``, ranges, dual references, compound labels, the Sirach Prologue,
  Susanna / Bel sections, Diapsalma lines, editorial notes, ⟦ ⟧ spans, stated bases), mapped onto the real
  ``studio.lexica.versification`` tables (code, no data files);
* sources: the pinned metadata (``vendored/english_sources.json``) and the fetch helper, with a fake opener
  (no network);
* check: ``check_book`` on synthetic chapter exports and a synthetic Greek pack (``trilingual_fixtures``):
  presence both ways, brackets, numbers (local and ``compare.extract_numbers`` sources), names, apparatus
  translation impact with DRAFT notes, the rival heuristic, the base-difference tag and the open-licence gate;
* resolver: the statistical lemmatizer is the default (trained on the synthetic exports), the prefix rule is
  its fallback (``prefix_fallback``), an explicit resolver wins; a fake lemmatizer pins the order; the report
  bytes are the same whether the lemmatizer was trained, loaded from a cache, built without one or given, and
  an unreadable (corrupt) cache is trained again and rewritten, never left to the prefix rule;
* English licence gate: in open output of a ``local_only`` English, a scan of ``to_dict()`` finds no English
  word of the source (allowed: JSON keys, pack-side glosses, and the words of the same report computed on an
  English-free twin of the book, i.e. labels and module text); the scan is shown to catch leaks
  (``redact_english=False``) and the owner's declaration / a local report includes the fragments;
* lexical base check (``base_difference_lexical``, off by default): a Psalms 39:7-like synthetic verse with a
  Hebrew pack and a fake heb-grc bridge, and the apparatus path (Hebrews 10:6);
* real data (skipped when absent): ``CTS_TRILINGUAL_ENGLISH_DIR`` (``<Book>.txt`` files) and
  ``CTS_TRILINGUAL_ENGLISH_JSON_DIR`` (``<slug>/verses.json``), with the committed chapter exports and pack:
  Psalms 9/10, Daniel, Jeremiah, Hebrews 10:5, Psalms 39:7 (lexical check), the open-output scan.  The
  Greek lemmatizer (about 17 s to train) and the bridge are cached in ``CTS_TRILINGUAL_TEST_CACHE`` when that
  names a folder outside the repository, else in a temporary folder.

Run:  CTS_TRILINGUAL_ENGLISH_DIR=... python3 -B -m unittest tests.test_trilingual_english -v
"""

from __future__ import annotations

import dataclasses
import io
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_english_tests_")
os.environ["CTS_DATA_DIR"] = os.path.join(_SANDBOX, "data")
os.environ["CTS_OUTPUT_ROOT"] = os.path.join(_SANDBOX, "out")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import trilingual_fixtures as fx  # noqa: E402

from studio.trilingual import english as E  # noqa: E402
from studio.trilingual import exports, pack, refs  # noqa: E402
from studio.trilingual.lemmatize import Resolution  # noqa: E402
from studio.lexica import versification as vf  # noqa: E402


# ---------------------------------------------------------------------------------------------------
# synthetic English
# ---------------------------------------------------------------------------------------------------

DANIEL_TXT = """﻿DANIEL — BESPOKE SAINTS ENGLISH TRANSLATION
15 October 2026
Old Greek Daniel in Rahlfs–Hanhart 2006 remains the user-authorized provisional base. Focused checks are recorded.
Plain text Scripture only.


DANIEL 4

4:4 In the eighteenth year of his reign he said, “I was at peace.”
4:17 It was cut down.
4:17a Before me it was cut down in one day,
and its destruction came within one hour.
Editorial note: this note is not Scripture.
4:18 The king saw it.

DANIEL 5

5:preface King Baltasar held a great reception.
5:26–28 This is the interpretation.
6:1 A label whose chapter differs from its heading.

DANIEL — SUSANNA

Susanna 1:6 And judicial cases came to them.
Susanna 1:7–8 They went in.

DANIEL — BEL AND THE DRAGON

Bel and Dragon 1:1 From the prophecy of Habakkuk.
"""

JEREMIAH_TXT = """JEREMIAH — BESPOKE SAINTS ENGLISH TRANSLATION
15 October 2026
Rahlfs–Hanhart 2006 remains the user-authorized provisional base.

JEREMIAH 25

25:13; 32:13 I will bring upon that land all my words.
25:14;25:20 What Jeremiah prophesied against the nations.

JEREMIAH 33

33:24 The last verse of the chapter.
33:25 A verse the Saints numbering does not have.
"""

ESTHER_TXT = """ESTHER — BESPOKE SAINTS ENGLISH TRANSLATION
15 October 2026
Rahlfs–Hanhart 2006 remains the user-authorized provisional base.

ESTHER 5

5:1–1c On the third day she took off the garments.
5:1d–1f; 5:2 He raised his face.
"""

SIRACH_TXT = """SIRACH — BESPOKE SAINTS ENGLISH TRANSLATION
15 October 2026
Rahlfs–Hanhart 2006 remains the user-authorized provisional base.

SIRACH — TRANSLATOR’S PROLOGUE

Prologue 1 Since many great things have been given to us,
Prologue 1a but lovers of learning should also benefit those outside.

SIRACH 1

1:1 All wisdom is from the Lord.
"""

PSALMS_TXT = """PSALMS — BESPOKE SAINTS ENGLISH TRANSLATION
14 October 2026
Rahlfs–Hanhart 2006 remains the user-authorized provisional base.

PSALMS 2

2:2 The kings of the earth stood by,
against the Lord and against His anointed.
Diapsalma.
2:3 “Let us tear apart their bonds.”

PSALMS 144

144:13a The Lord is faithful in His words.
"""

MARK_TXT = """MARK — BESPOKE SAINTS ENGLISH TRANSLATION
15 October 2026
NA28 is the user-authorized provisional New Testament base.

MARK 16

16:8 They said nothing to anyone, for they were afraid.
16:9 ⟦After He had risen early on the first day,
16:10 she went and told those who had been with Him.⟧
16:11 And they, when they heard ⟦that He was alive⟧, did not believe.
"""

NOBASE_TXT = """Bespoke Saints English — Deuteronomy
Provisional editorial edition · 14 October 2026
Ordinary address uses you/your.
Stray header line.

DEUTERONOMY 1

1:1 These are the words which Moses spoke.
"""


def _labels(eb):
    return [u.label for u in eb.verses]


def _unit(eb, label):
    return next(u for u in eb.verses if u.label == label)


class ParserTxtTests(unittest.TestCase):
    def test_header_title_date_and_stated_base(self):
        eb = E.parse_txt(DANIEL_TXT, "daniel", source="synthetic")
        self.assertEqual(eb.book, "daniel")
        self.assertEqual(eb.title_line, "DANIEL — BESPOKE SAINTS ENGLISH TRANSLATION")   # BOM stripped
        self.assertEqual(eb.date, "15 October 2026")
        self.assertEqual(eb.stated_base["id"], E.BASE_OG_DANIEL)
        self.assertTrue(eb.stated_base["line"].startswith("Old Greek Daniel in Rahlfs–Hanhart 2006"))
        self.assertEqual(eb.source_format, "txt")
        self.assertIn("Plain text Scripture only.", eb.header_lines)
        self.assertEqual(eb.problems, ())
        self.assertIs(eb.pinned_match, False)   # synthetic bytes do not match the pinned blob

    def test_bases_detected(self):
        self.assertEqual(E.parse_txt(JEREMIAH_TXT, "jeremiah").stated_base["id"], E.BASE_RAHLFS)
        self.assertEqual(E.parse_txt(MARK_TXT, "mark").stated_base["id"], E.BASE_NA28)
        nob = E.parse_txt(NOBASE_TXT, "deuteronomy")
        self.assertIsNone(nob.stated_base)
        self.assertEqual(nob.date, "14 October 2026")
        self.assertIn("Stray header line.", nob.header_lines)

    def test_daniel_labels_verbatim_and_anchors(self):
        eb = E.parse_txt(DANIEL_TXT, "daniel")
        self.assertEqual(_labels(eb), ["4:4", "4:17", "4:17a", "4:18", "5:preface", "5:26–28", "6:1",
                                       "Susanna 1:6", "Susanna 1:7–8", "Bel and Dragon 1:1"])
        sub = _unit(eb, "4:17a")
        self.assertEqual(sub.anchors, ((4, 17),))
        self.assertEqual(sub.mapping.kind, "subverse")
        self.assertEqual(sub.mapping.subverse, "17a")
        self.assertEqual(sub.mapping.cardinality, "1")
        # continuation line appended, editorial note kept apart
        self.assertEqual(sub.text, "Before me it was cut down in one day, and its destruction came within one hour.")
        self.assertEqual(sub.continuation_lines, 1)
        self.assertEqual(eb.editorial_notes, (("4:17a", "this note is not Scripture."),))
        self.assertNotIn("Editorial", sub.text)
        pre = _unit(eb, "5:preface")
        self.assertEqual(pre.anchors, ())
        self.assertEqual(pre.mapping.reason, "unnumbered_preface")
        self.assertEqual(pre.mapping.cardinality, "0")
        rng = _unit(eb, "5:26–28")
        self.assertEqual(rng.anchors, ((5, 26), (5, 27), (5, 28)))
        self.assertEqual((rng.mapping.kind, rng.mapping.cardinality), ("range", "many"))
        for lab in ("Susanna 1:6", "Susanna 1:7–8", "Bel and Dragon 1:1"):
            u = _unit(eb, lab)
            self.assertEqual(u.anchors, ())
            self.assertEqual(u.mapping.reason, "outside_saints_numbering")
        self.assertEqual(_unit(eb, "Susanna 1:6").section, E.SECTION_SUSANNA)
        self.assertEqual(_unit(eb, "Bel and Dragon 1:1").section, E.SECTION_BEL)
        self.assertEqual(eb.headings, ("DANIEL 4", "DANIEL 5", "DANIEL — SUSANNA", "DANIEL — BEL AND THE DRAGON"))
        self.assertTrue(any("differs from heading chapter 5" in n for n in _unit(eb, "6:1").notes))

    def test_dual_references_and_unnumbered_verse(self):
        eb = E.parse_txt(JEREMIAH_TXT, "jeremiah")
        a = _unit(eb, "25:13; 32:13")
        self.assertEqual(a.anchors, ((25, 13),))
        self.assertEqual(a.mapping.alt_refs, ("32:13",))
        b = _unit(eb, "25:14;25:20")
        self.assertEqual(b.anchors, ((25, 14),))
        self.assertEqual(b.mapping.alt_refs, ("25:20",))
        c = _unit(eb, "33:25")
        self.assertEqual(c.anchors, ())
        self.assertEqual(c.mapping.reason, "not_in_saints_numbering")

    def test_compound_labels_esther(self):
        eb = E.parse_txt(ESTHER_TXT, "esther")
        a = _unit(eb, "5:1–1c")
        self.assertEqual((a.anchors, a.mapping.kind, a.mapping.subverse), (((5, 1),), "subverse", "1–1c"))
        b = _unit(eb, "5:1d–1f; 5:2")
        self.assertEqual(b.anchors, ((5, 1), (5, 2)))
        self.assertEqual(b.mapping.kind, "compound")
        self.assertEqual(b.mapping.cardinality, "many")

    def test_sirach_prologue(self):
        eb = E.parse_txt(SIRACH_TXT, "sirach")
        self.assertEqual(_labels(eb), ["Prologue 1", "Prologue 1a", "1:1"])
        for lab in ("Prologue 1", "Prologue 1a"):
            u = _unit(eb, lab)
            self.assertEqual(u.anchors, ())
            self.assertEqual(u.mapping.reason, "unnumbered_prologue")
        self.assertEqual(_unit(eb, "1:1").anchors, ((1, 1),))

    def test_psalms_diapsalma_and_subverse(self):
        eb = E.parse_txt(PSALMS_TXT, "psalms")
        u = _unit(eb, "2:2")
        self.assertTrue(u.diapsalma)
        self.assertEqual(u.continuation_lines, 2)
        self.assertFalse(_unit(eb, "2:3").diapsalma)
        s = _unit(eb, "144:13a")
        self.assertEqual((s.anchors, s.mapping.kind), (((144, 13),), "subverse"))

    def test_brackets_across_units(self):
        eb = E.parse_txt(MARK_TXT, "mark")
        self.assertEqual([u.bracket for u in eb.verses], ["", "whole", "whole", "partial"])

    def test_text_before_first_label_is_a_problem(self):
        txt = "MARK — BESPOKE SAINTS ENGLISH TRANSLATION\n\nMARK 1\n\nstray words\n1:1 The beginning.\n"
        eb = E.parse_txt(txt, "mark")
        self.assertEqual(_labels(eb), ["1:1"])
        self.assertEqual(len(eb.problems), 1)
        self.assertIn("before the first verse label", eb.problems[0])

    def test_label_must_not_swallow_text_after_a_dash(self):
        eb = E.parse_txt("MARK — BESPOKE\n\nMARK 4\n\n4:17 —and then\n", "mark")
        self.assertEqual(_labels(eb), ["4:17"])
        self.assertEqual(eb.verses[0].text, "—and then")

    def test_is_label(self):
        for lab in ("4:17a", "5:preface", "5:26–28", "25:13; 32:13", "25:14;25:20", "5:1–1c", "5:1d–1f; 5:2",
                    "Prologue 1a", "Susanna 1:6", "Bel and Dragon 1:1", "Bel and the Dragon 1:22"):
            self.assertTrue(E.is_label(lab), lab)
        for bad in ("4:17 —and", "chapter 4", "4-17", ""):
            self.assertFalse(E.is_label(bad), bad)

    def test_to_dict_without_text_by_default(self):
        eb = E.parse_txt(DANIEL_TXT, "daniel")
        blob = json.dumps(eb.to_dict(), ensure_ascii=False)
        self.assertNotIn("Baltasar", blob)
        self.assertNotIn("not Scripture", blob)
        self.assertEqual(eb.to_dict()["editorial_notes_count"], 1)
        self.assertIn("Baltasar", json.dumps(eb.to_dict(include_text=True), ensure_ascii=False))

    def test_distribution_local_only_unless_owner_declares_open(self):
        with mock.patch.dict(os.environ, {E.ENV_ENGLISH_OPEN: ""}):
            self.assertEqual(E.parse_txt(MARK_TXT, "mark").distribution, E.DISTRIBUTION_LOCAL)
        with mock.patch.dict(os.environ, {E.ENV_ENGLISH_OPEN: "1"}):
            self.assertEqual(E.parse_txt(MARK_TXT, "mark").distribution, E.DISTRIBUTION_OPEN)
        self.assertEqual(E.parse_txt(MARK_TXT, "mark", owner_declares_open=True).distribution,
                         E.DISTRIBUTION_OPEN)


class MapLabelTests(unittest.TestCase):
    def test_cardinalities(self):
        cases = {
            ("daniel", "4:17a"): (((4, 17),), "1"),
            ("daniel", "5:preface"): ((), "0"),
            ("daniel", "5:26–28"): (((5, 26), (5, 27), (5, 28)), "many"),
            ("daniel", "7:27–28"): (((7, 27), (7, 28)), "many"),
            ("jeremiah", "33:25"): ((), "0"),
            ("psalms", "9:1"): (((9, 1),), "1"),
            ("hebrews", "10:5"): (((10, 5),), "1"),
        }
        for (book, lab), (anchors, card) in cases.items():
            m = E.map_label(book, lab)
            self.assertEqual((m.anchors, m.cardinality), (anchors, card), (book, lab))
            self.assertEqual(m.label, lab)

    def test_saints_gaps_are_not_anchored(self):
        # Saints Daniel 4 has no 4:1-3; Saints Jeremiah 25 stops at 25:19
        self.assertFalse(vf.saints_has("daniel", 4, 1))
        self.assertEqual(E.map_label("daniel", "4:1").anchors, ())
        self.assertEqual(E.map_label("jeremiah", "25:20").anchors, ())

    def test_label_from_id(self):
        cases = {"v9-1": "9:1", "v4-37a": "4:37a", "v5-preface": "5:preface", "v5-26-28": "5:26–28",
                 "v25-13-32-13": "25:13; 32:13", "v25-14-25-20": "25:14; 25:20", "vPrologue-1a": "Prologue 1a"}
        for vid, lab in cases.items():
            self.assertEqual(E.label_from_id(vid), lab, vid)


class ParserJsonTests(unittest.TestCase):
    def test_dict_shape(self):
        obj = {"edition": "Bespoke Saints English Translation", "book": "Daniel", "date": "2026-10-15",
               "source_status": "Old Greek Daniel in Rahlfs–Hanhart 2006 remains the user-authorized base.",
               "chapters": [
                   {"chapter": 4, "title": "Daniel 4", "verses": [
                       {"reference": "Daniel 4:17a", "id": "v4-17a", "text": "Before me it was cut down."},
                       {"reference": "Daniel 4:18", "id": "v4-18", "text": "The king saw it.",
                        "continuation_paragraphs": ["More."]}]},
                   {"chapter": 5, "verses": [
                       {"reference": "Daniel 5:preface", "id": "v5-preface", "text": "A reception."},
                       {"reference": "Daniel 5:26–28", "id": "v5-26-28", "text": "Interpretation."}]},
                   {"chapter": "Susanna", "section": "Susanna", "verses": [
                       {"reference": "Susanna 1:6", "id": "vSusanna-1-6", "text": "Cases came."}]}]}
        eb = E.parse_verses_json(obj, "daniel", source="synthetic.json")
        self.assertEqual(eb.source_format, "verses_json")
        self.assertEqual(eb.stated_base["id"], E.BASE_OG_DANIEL)
        self.assertEqual(eb.date, "2026-10-15")
        self.assertEqual(_labels(eb), ["4:17a", "4:18", "5:preface", "5:26–28", "Susanna 1:6"])
        self.assertEqual(_unit(eb, "4:17a").anchors, ((4, 17),))
        self.assertEqual(_unit(eb, "5:26–28").mapping.cardinality, "many")
        self.assertEqual(_unit(eb, "Susanna 1:6").anchors, ())
        self.assertEqual(_unit(eb, "4:18").source_id, "v4-18")

    def test_flat_list_shape(self):
        obj = [{"chapter": 1, "ref": "1:1", "id": "v1-1", "text": "And the Lord spoke unto Moses.", "line_breaks": 0},
               {"chapter": 1, "ref": "1:2", "id": "v1-2", "text": "Take the sum."}]
        eb = E.parse_verses_json(obj, "numbers")
        self.assertEqual(_labels(eb), ["1:1", "1:2"])
        self.assertIsNone(eb.stated_base)
        self.assertEqual(eb.verses[1].anchors, ((1, 2),))


class LoadTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(dir=_SANDBOX))

    def test_layouts_and_env(self):
        flat = self.tmp / "flat"
        flat.mkdir()
        (flat / "Mark.txt").write_text(MARK_TXT, encoding="utf-8")
        nested = self.tmp / "nested" / "jeremiah"
        nested.mkdir(parents=True)
        (nested / "Jeremiah.txt").write_text(JEREMIAH_TXT, encoding="utf-8")
        js = self.tmp / "json" / "numbers"
        js.mkdir(parents=True)
        (js / "verses.json").write_text(json.dumps([{"chapter": 1, "ref": "1:1", "id": "v1-1", "text": "x"}]),
                                        encoding="utf-8")
        self.assertEqual(E.load_english(flat, "mark").labels(), ["16:8", "16:9", "16:10", "16:11"])
        self.assertEqual(E.load_english(self.tmp / "nested", "jeremiah").book, "jeremiah")
        self.assertEqual(E.load_english(self.tmp / "json", "numbers").source_format, "verses_json")
        self.assertEqual(E.load_english(flat / "Mark.txt", "mark").source_format, "txt")
        with mock.patch.dict(os.environ, {E.ENV_ENGLISH_DIR: str(flat)}):
            self.assertEqual(E.load_english(None, "mark").book, "mark")
        with self.assertRaises(E.EnglishSourceMissing):
            E.load_english(flat, "hebrews")
        with mock.patch.dict(os.environ, {E.ENV_ENGLISH_DIR: ""}):
            with self.assertRaises(E.EnglishSourceMissing):
                E.load_english(None, "mark")

    def test_retired_folders_never_read(self):
        bad = self.tmp / "Modern-English-NT"
        bad.mkdir()
        (bad / "Mark.txt").write_text(MARK_TXT, encoding="utf-8")
        with self.assertRaises((E.EnglishSourceMissing, PermissionError)):
            E.load_english(bad, "mark")


# ---------------------------------------------------------------------------------------------------
# pinned sources and fetch
# ---------------------------------------------------------------------------------------------------

class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        self.close()
        return False


class SourcesTests(unittest.TestCase):
    def test_vendored_metadata_covers_the_canon(self):
        meta = json.loads(E.SOURCES_PATH.read_text(encoding="utf-8"))
        self.assertEqual(meta["repository"], "Dotty777/Greek-Translation")
        self.assertRegex(meta["commit"], r"^[0-9a-f]{40}$")
        self.assertRegex(meta["pinned_on"], r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(set(meta["books"]), {b.slug for b in refs.books()})
        self.assertEqual(len(meta["books"]), 70)
        for slug, rec in meta["books"].items():
            for kind in ("txt", "verses_json"):
                self.assertTrue(rec[kind]["path"].startswith(slug + "/"), (slug, kind))
                self.assertRegex(rec[kind]["git_blob_sha1"], r"^[0-9a-f]{40}$")
                self.assertNotIn("Modern-English", rec[kind]["path"])
        self.assertEqual(meta["distribution_default"], "local_only")
        self.assertNotIn("text", json.dumps(meta["books"]))    # metadata only

    def test_pinned_url_uses_the_commit(self):
        meta = E.pinned_sources()
        url = E.pinned_url("daniel")
        self.assertEqual(url, "https://raw.githubusercontent.com/Dotty777/Greek-Translation/%s/daniel/Daniel.txt"
                         % meta["commit"])
        self.assertTrue(E.pinned_url("psalms", "verses_json").endswith("/psalms/verses.json"))

    def test_git_blob_sha1(self):
        # `printf 'hello\\n' | git hash-object --stdin`
        self.assertEqual(E.git_blob_sha1(b"hello\n"), "ce013625030ba8dba906f756967f9e9ca394464a")


class FetchTests(unittest.TestCase):
    PAYLOAD = b"DANIEL \xe2\x80\x94 BESPOKE SAINTS ENGLISH TRANSLATION\n"

    def setUp(self):
        self.cache = Path(tempfile.mkdtemp(dir=_SANDBOX))
        self.meta = {"repository": "Dotty777/Greek-Translation", "commit": "a" * 40,
                     "raw_url_template": "https://raw.githubusercontent.com/Dotty777/Greek-Translation/{commit}/{path}",
                     "retired_folders": ["Modern-English-NT", "Modern-English-OT", "Modern-English-Pilot"],
                     "books": {"daniel": {"txt": {"path": "daniel/Daniel.txt",
                                                  "git_blob_sha1": E.git_blob_sha1(self.PAYLOAD),
                                                  "size": len(self.PAYLOAD)}}}}
        self.patch = mock.patch.object(E, "pinned_sources", return_value=self.meta)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.calls = []

    def opener(self, payload):
        def _open(url, timeout=None):
            self.calls.append(url)
            return _Resp(payload)
        return _open

    def test_refuses_without_allow_network(self):
        with self.assertRaises(PermissionError):
            E.fetch_english("daniel", self.cache, opener=self.opener(self.PAYLOAD))
        self.assertEqual(self.calls, [])

    def test_refuses_under_offline_lock(self):
        settings = self.cache / "settings.json"
        settings.write_text(json.dumps({"offline_locked": True}), encoding="utf-8")
        with self.assertRaises(PermissionError):
            E.fetch_english("daniel", self.cache, allow_network=True, settings_path=settings,
                            opener=self.opener(self.PAYLOAD))
        self.assertEqual(self.calls, [])

    def test_fetch_verify_and_reuse(self):
        settings = self.cache / "unlocked.json"
        settings.write_text(json.dumps({"offline_locked": False}), encoding="utf-8")
        out = E.fetch_english("daniel", self.cache, allow_network=True, settings_path=settings,
                              opener=self.opener(self.PAYLOAD))
        self.assertEqual(out, (self.cache / "daniel" / "Daniel.txt").resolve())
        self.assertEqual(out.read_bytes(), self.PAYLOAD)
        self.assertEqual(self.calls, ["https://raw.githubusercontent.com/Dotty777/Greek-Translation/%s/daniel/Daniel.txt"
                                      % ("a" * 40)])
        # cached file with the right blob: no network, even without allow_network
        again = E.fetch_english("daniel", self.cache, opener=self.opener(b"never read"))
        self.assertEqual(again, out)
        self.assertEqual(len(self.calls), 1)

    def test_blob_mismatch_leaves_nothing(self):
        settings = self.cache / "unlocked.json"
        settings.write_text(json.dumps({"offline_locked": False}), encoding="utf-8")
        with self.assertRaises(ValueError):
            E.fetch_english("daniel", self.cache, allow_network=True, settings_path=settings,
                            opener=self.opener(b"tampered"))
        self.assertEqual([p for p in self.cache.rglob("*") if p.is_file() and p.name != "unlocked.json"], [])

    def test_retired_and_escaping_paths_refused(self):
        settings = self.cache / "unlocked.json"
        settings.write_text(json.dumps({"offline_locked": False}), encoding="utf-8")
        self.meta["books"]["daniel"]["txt"]["path"] = "Modern-English-OT/Daniel.txt"
        with self.assertRaises(PermissionError):
            E.fetch_english("daniel", self.cache, allow_network=True, settings_path=settings,
                            opener=self.opener(self.PAYLOAD))
        self.meta["books"]["daniel"]["txt"]["path"] = "../outside/Daniel.txt"
        with self.assertRaises(PermissionError):
            E.fetch_english("daniel", self.cache, allow_network=True, settings_path=settings,
                            opener=self.opener(self.PAYLOAD))
        self.assertEqual(self.calls, [])


# ---------------------------------------------------------------------------------------------------
# Greek helpers
# ---------------------------------------------------------------------------------------------------

class NumberAndNameTests(unittest.TestCase):
    def vals(self, items):
        return [(n.value, n.kind) for n in items]

    def test_english_numbers(self):
        self.assertEqual(self.vals(E.english_numbers("two hundred and thirty men, twenty-seven days")),
                         [(230, "card"), (27, "card")])
        self.assertEqual(self.vals(E.english_numbers("the six hundred and first year")), [(601, "ord")])
        self.assertEqual(self.vals(E.english_numbers("tens of thousands of lambs")), [(10000, "card")])
        self.assertEqual(self.vals(E.english_numbers("ten thousandfold")), [(10000, "mult")])
        self.assertEqual(self.vals(E.english_numbers("by hundreds and by fifties")), [(100, "card"), (50, "card")])
        self.assertEqual(self.vals(E.english_numbers("Four-footed creatures, both of them")),
                         [(4, "weak"), (2, "weak")])
        self.assertEqual(E.english_numbers("Hallelujah. One: Alph. Blessed are"), [])   # Ps 118 stanza marker
        self.assertEqual(E.english_numbers("[5] text"), [])

    def test_greek_numbers(self):
        self.assertEqual(self.vals(E.greek_numbers("ἐν τῷ ἑνὶ καὶ ἑξακοσιοστῷ ἔτει")), [(601, "ord")])
        self.assertEqual(self.vals(E.greek_numbers("ἑβδόμῃ καὶ εἰκάδι τοῦ μηνός")), [(27, "ord")])
        self.assertEqual(self.vals(E.greek_numbers("ἓν τριάκοντα καὶ ἓν ἑξήκοντα καὶ ἓν ἑκατόν")),
                         [(30, "card"), (60, "card"), (100, "card")])
        self.assertEqual(self.vals(E.greek_numbers("πέντε χιλιάδες")), [(5000, "card")])
        self.assertEqual(self.vals(E.greek_numbers("ὡς ἐν μυριάσιν ἀρνῶν")), [(10000, "card")])
        self.assertEqual(self.vals(E.greek_numbers("Ἔτους ὀκτωκαιδεκάτου")), [(18, "ord")])
        self.assertEqual(E.greek_numbers("ἔγνω τὴν δύσιν αὐτοῦ"), [])          # setting, not 'two'
        self.assertEqual(E.greek_numbers("εἰς τὸν οἶκον ἐν ἡμέρᾳ ἐξ αὐτῶν"), [])  # prepositions, not numbers
        self.assertEqual(self.vals(E.greek_numbers("ψαλτηρίῳ δεκαχόρδῳ")), [(10, "compound")])

    def test_compare_numbers(self):
        r = E.compare_numbers(E.english_numbers("seventeen shekels"), E.greek_numbers("ἑπτὰ σίκλους καὶ δέκα"))
        self.assertTrue(r["agree"])
        r = E.compare_numbers(E.english_numbers("three loaves"), E.greek_numbers("δύο ἄρτους"))
        self.assertEqual([n["value"] for n in r["english_only"]], [3])
        self.assertEqual([n["value"] for n in r["greek_only"]], [2])
        r = E.compare_numbers(E.english_numbers("four-footed beasts"), E.greek_numbers("τετράποδα"))
        self.assertTrue(r["agree"])
        r = E.compare_numbers(E.english_numbers("one man"), E.greek_numbers("εἷς ἀνήρ"))
        self.assertTrue(r["agree"])      # value 1 ignored

    def test_names(self):
        names = E.english_names("Then Moses said to Aaron, “The Lord is God.” Daniel answered.")
        self.assertIn(("Moses", False), names)
        self.assertIn(("Aaron", False), names)
        self.assertIn(("Daniel", True), names)
        self.assertNotIn("Lord", [n for n, _i in names])
        self.assertGreaterEqual(E.name_similarity("Moses", "Mōusēs"), E.NAME_THRESHOLD)
        self.assertGreaterEqual(E.name_similarity("Nebuchadnezzar", "Nabouchodonosor"), E.NAME_THRESHOLD)
        self.assertLess(E.name_similarity("Mizpah", "Massēpha"), 1.0)

    def test_classify_and_draft_note(self):
        self.assertEqual(E.classify_unit("λόγος", "λογος"), "orthographic")
        self.assertEqual(E.classify_unit("καὶ εἶπεν", "εἶπεν δὲ"), "function_words")
        self.assertEqual(E.classify_unit("εἶπεν αὐτῷ", "αὐτῷ εἶπεν"), "word_order")
        self.assertEqual(E.classify_unit("σῶμα", "ὠτία"), "content")
        note = E.draft_note("σῶμα", "ὠτία", ["X", "Y"], [{"gloss": "body"}], [{"gloss": "ear"}], ["Y"])
        self.assertEqual(note, "DRAFT: Some Greek witnesses read ὠτία [gloss: ear] (X, Y; apparatus-only: Y) "
                               "for σῶμα [gloss: body].")
        self.assertTrue(E.draft_note("σῶμα", "om.", ["X"], [], []).startswith("DRAFT: Some Greek witnesses omit σῶμα"))
        self.assertTrue(E.draft_note("om.", "μοι", ["X"], [], []).startswith("DRAFT: Some Greek witnesses add μοι"))
        self.assertEqual(E.reading_for_compare("του θυ̅ (= του θεοῦ)"), "του θεοῦ")


# ---------------------------------------------------------------------------------------------------
# check_book on synthetic exports and pack
# ---------------------------------------------------------------------------------------------------

NA28_WITNESS = {"siglum": "NA28 (TAGNT)", "title": "synthetic NA28", "tier": 3, "license": "CC BY 4.0",
                "role": "apparatus only (recorded, not voting)"}
OG_WITNESS = {"siglum": "OG-Daniel", "title": "synthetic Old Greek Daniel", "tier": 3, "license": "Public Domain",
              "role": "apparatus only (recorded, not voting)"}
SWETE, BRENTON = "Swete-Amicarelli", "Sixtine/Brenton"

HEBREWS_TXT_HEAD = """HEBREWS — BESPOKE SAINTS ENGLISH TRANSLATION
15 October 2026
NA28 is the user-authorized provisional New Testament base.

HEBREWS 10

"""
HEBREWS_SPECIAL = {
    5: "Therefore He says, “A body You prepared for Me.”",
    6: "and ears You prepared for Me.",
    7: "Then three loaves were set out.",
    8: "Moses said this to Aaron.",
    9: "⟦He said, “Behold, I have come.”⟧",
    12: "But this priest offered one sacrifice.",
}


class _FakeLemmatizer:
    """Stands in for ``lemmatize.Lemmatizer``: a fixed form table; other forms are 'unseen' unless listed in
    ``seen`` (then 'seen_in_training_unsupported')."""

    params = {"fake": True}

    def __init__(self, table, seen=(), languages=("greek",)):
        self.table = dict(table)
        self.seen = set(seen)
        self.languages = tuple(languages)

    def resolve_detail(self, lang, token):
        lid = self.table.get(token)
        if lid is not None:
            return Resolution(token, lid, "stat:form:prefix", "form", token, 1.0, 1, "")
        return Resolution(token, None, "unresolved", None, None,
                          reason="seen_in_training_unsupported" if token in self.seen else "unseen")


class _FakeBridge:
    """Stands in for ``bridge.Bridge``: fixed Hebrew -> Greek partners."""

    def __init__(self, partners):
        self.table = {int(k): set(v) for k, v in partners.items()}

    def partners(self, x_lang, x_id, y_lang):
        if (x_lang, y_lang) != ("hebrew", "greek"):
            return set()
        return set(self.table.get(int(x_id), ()))


# --- English leak scan -------------------------------------------------------------------------------

_WORD_RE = re.compile(r"[A-Za-z]+")
_PACK_SIDE_KEYS = frozenset({"gloss", "hebrew_gloss", "adopted_glosses", "translit"})
_ENUM_KEYS = frozenset({"kind", "reason", "status", "method"})        # module-authored enumerations
_GLOSS_IN_NOTE = re.compile(r"\[gloss: ([^\]]*)\]")


def _words(text):
    return {w.lower() for w in _WORD_RE.findall(str(text))}


def _output_words(obj):
    """(every word of a JSON-ready value, words of its keys and enumeration values (kind, reason, status,
    method), words of its pack-side gloss fields)."""
    every, keys, pack_side = set(), set(), set()

    def walk(o, key):
        if isinstance(o, dict):
            for k, v in o.items():
                keys.update(_words(k))
                walk(v, str(k))
        elif isinstance(o, (list, tuple)):
            for x in o:
                walk(x, key)
        elif o is not None:
            w = _words(o)
            every.update(w)
            if key in _PACK_SIDE_KEYS:
                pack_side.update(w)
            if key in _ENUM_KEYS:
                keys.update(w)
            for g in _GLOSS_IN_NOTE.findall(str(o)):
                pack_side.update(_words(g))

    walk(obj, "")
    return every | keys, keys, pack_side


def _module_words():
    """Words of the module's own text constants (rules, labels, notes; not its docstring)."""
    out = set()
    for name, val in vars(E).items():
        if not name.isupper():
            continue
        if isinstance(val, str):
            out |= _words(val)
        elif name in ("BASE_LABELS", "EXTRA_GLOSSES"):
            for v in dict(val).values():
                out |= _words(v)
    return out


def english_free(eb):
    """The same parsed book with every English word removed (labels, structure and hashes kept)."""
    base = dict(eb.stated_base) if eb.stated_base else None
    if base is not None:
        base["line"] = ""
    return dataclasses.replace(
        eb, title_line="", header_lines=tuple("" for _ in eb.header_lines), stated_base=base,
        headings=tuple("" for _ in eb.headings),
        verses=tuple(dataclasses.replace(u, text="", heading="") for u in eb.verses),
        editorial_notes=tuple((a, "") for a, _n in eb.editorial_notes),
        problems=tuple(re.sub(r"«[^»]*»", "«»", p) for p in eb.problems))


def english_leaks(out, source_text, eb, twin_reports):
    """English words of ``source_text`` found in the report dict ``out`` that are none of: JSON keys and
    enumeration values (kind / reason / status / method), pack-side gloss words, words of the module's text constants, words of the verse labels, or words of the
    same report computed on ``english_free(eb)`` (``twin_reports``: those reports)."""
    every, keys, pack_side = _output_words(out)
    allowed = keys | pack_side | _module_words()
    for u in eb.verses:
        allowed |= _words(u.label)
    for twin in twin_reports:
        for d in (twin.to_dict(), twin.to_dict(include_text=True, redact_english=False)):
            allowed |= _output_words(d)[0]
    return sorted((_words(source_text) & every) - allowed)


class CheckBookSyntheticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp(dir=_SANDBOX))
        cls.exports_root = cls.root / "exports"
        cls.pack_dir = cls.root / "pack"
        heb_verses = [v for c, v in refs.saints_verses("hebrews", 10)]
        rows = {}
        for v in heb_verses:
            rows[v] = fx.verse_row(v, "λόγος ἀγαθός.", {SWETE: "λόγος ἀγαθός."})
        u = fx.apparatus_unit
        rows[5] = fx.verse_row(5, "σῶμα δὲ κατηρτίσω μοι·", {SWETE: "σῶμα δὲ κατηρτίσω μοι·"},
                               [u("σῶμα", [SWETE], [("ὠτία", ["NA28 (TAGNT)"])])],
                               apparatus_witnesses=["NA28 (TAGNT)"])
        rows[6] = fx.verse_row(6, "σῶμα δὲ κατηρτίσω μοι.", {SWETE: "σῶμα δὲ κατηρτίσω μοι."},
                               [u("σῶμα", [SWETE], [("ὠτία", [BRENTON, "NA28 (TAGNT)"])])])
        rows[7] = fx.verse_row(7, "τότε δύο ἄρτοι ἐτέθησαν.", {SWETE: "τότε δύο ἄρτοι ἐτέθησαν."},
                               [u("δύο", [SWETE], [("τρεῖς", [BRENTON])])])
        rows[8] = fx.verse_row(8, "Μωϋσῆς εἶπεν ταῦτα.", {SWETE: "Μωϋσῆς εἶπεν ταῦτα."},
                               [u("εἶπεν", [SWETE], [("ἔγραψεν", [fx.TIER5_SIGLUM])])])
        rows[12] = fx.verse_row(12, "οὗτος δὲ μίαν προσενέγκας θυσίαν.", {SWETE: "οὗτος δὲ μίαν προσενέγκας θυσίαν."},
                                [u("θυσίαν", [SWETE], [("om.", [BRENTON])])])
        del rows[10]
        payload = fx.chapter_payload("greek", "hebrews", 10, rows,
                                     admitted=fx.OPEN_WITNESSES["greek"],
                                     apparatus_witnesses=[NA28_WITNESS, fx.TIER5_WITNESS])
        fx.write_chapter(cls.exports_root, payload)
        # Daniel 4 (Theodotion) with an Old Greek apparatus-only reading at 4:4
        dan_rows = {v: fx.verse_row(v, "λόγος ἀγαθός.", {SWETE: "λόγος ἀγαθός."}) for v in range(1, 38)}
        dan_rows[4] = fx.verse_row(4, "Ἐγὼ Ναβουχοδονοσορ εὐθηνῶν ἤμην ἐν τῷ οἴκῳ μου.",
                                   {SWETE: "Ἐγὼ Ναβουχοδονοσορ εὐθηνῶν ἤμην ἐν τῷ οἴκῳ μου."},
                                   [u("Ἐγὼ", [SWETE], [("Ἔτους ὀκτωκαιδεκάτου τῆς βασιλείας", ["OG-Daniel"])])],
                                   apparatus_witnesses=["OG-Daniel"])
        fx.write_chapter(cls.exports_root, fx.chapter_payload("greek", "daniel", 4, dan_rows,
                                                              admitted=fx.OPEN_WITNESSES["greek"],
                                                              apparatus_witnesses=[OG_WITNESS]))
        h = lambda v: refs.encode_anchor("hebrews", 10, v)  # noqa: E731
        d = lambda v: refs.encode_anchor("daniel", 4, v)  # noqa: E731
        lemmas = [
            [1, "grc", "σῶμα", "G4983", 1, "N", "body", "", 1, 2, "sōma"],
            [2, "grc", "ὠτίον", "G5621", 1, "N", "ear", "", 1, 1, "ōtion"],
            [3, "grc", "ἄρτος", "G740", 1, "N", "bread; loaf", "", 1, 1, "artos"],
            [4, "grc", "Μωϋσῆς", "G3475", 1, "PROPN", "Moses", "", 1, 1, "Mōusēs"],
            [5, "grc", "θυσία", "G2378", 1, "N", "sacrifice", "", 1, 1, "thusia"],
            [6, "grc", "λόγος", "G3056", 1, "N", "word", "", 1, 50, "logos"],
            [7, "grc", "ἔτος", "G2094", 1, "N", "year", "", 1, 1, "etos"],
            [8, "grc", "βασιλεία", "G932", 1, "N", "kingdom; reign", "", 1, 1, "basileia"],
            [9, "grc", "Ναβουχοδονοσορ", "G9999", 1, "PROPN", "Nebuchadnezzar", "", 1, 1, "Nabouchodonosor"],
            [10, "grc", "οἶκος", "G3624", 1, "N", "house", "", 1, 1, "oikos"],
            [11, "grc", "ἱερεύς", "G2409", 1, "N", "priest", "", 1, 1, "hiereus"],
        ]
        postings = {1: [h(5), h(6)], 3: [h(7)], 4: [h(8)], 5: [h(12)], 9: [d(4)], 10: [d(4)],
                    6: [h(v) for v in heb_verses if v not in (5, 6, 7, 8, 10, 12)]}
        fx.write_pack(cls.pack_dir, {"greek": (lemmas, postings)}, with_lex=False)
        cls.ctx = E.EnglishCheckContext(exports_root=cls.exports_root, pack_dir=cls.pack_dir)
        lines = []
        for v in heb_verses:
            if v in HEBREWS_SPECIAL:
                lines.append("10:%d %s" % (v, HEBREWS_SPECIAL[v]))
            else:
                lines.append("10:%d A good word." % v)
            if v == 11:
                lines.append("10:11a A lettered half-verse.")
        lines.append("10:%d A verse the Saints numbering does not have." % (max(heb_verses) + 1))
        cls.heb_txt = HEBREWS_TXT_HEAD + "\n".join(lines) + "\n"
        cls.heb = E.parse_txt(cls.heb_txt, "hebrews", source="synthetic")
        cls.rep = E.check_book(cls.ctx, "hebrews", cls.heb, chapters=[10])
        dlines = ["DANIEL — BESPOKE SAINTS ENGLISH TRANSLATION", "15 October 2026",
                  "Old Greek Daniel in Rahlfs–Hanhart 2006 remains the user-authorized provisional base.", "",
                  "DANIEL 4", ""]
        for c, v in refs.saints_verses("daniel", 4):
            if v == 4:
                dlines.append("4:4 In the eighteenth year of his reign Nebuchadnezzar said, “I was at peace in my house.”")
            else:
                dlines.append("4:%d A good word." % v)
        cls.dan_txt = "\n".join(dlines) + "\n"
        cls.dan = E.parse_txt(cls.dan_txt, "daniel")
        cls.drep = E.check_book(cls.ctx, "daniel", cls.dan, chapters=[4])

    def kinds_at(self, rep, v, c=10):
        return sorted({f.kind for f in rep.findings_at(c, v)})

    def test_base_difference_tag_on_every_finding(self):
        bd = self.rep.base_difference
        self.assertEqual(bd["kind"], "base_difference")
        self.assertEqual(bd["english_base_id"], E.BASE_NA28)
        self.assertEqual(bd["critical_text_base_id"], "studio_greek_nt")
        self.assertIn("NA28", bd["note"])
        self.assertEqual(bd["english_base_witness_sigla"], ["NA28 (TAGNT)"])
        self.assertTrue(self.rep.findings)
        for f in self.rep.findings + self.drep.findings:
            self.assertIsNotNone(f.base_difference)
            self.assertIn(f.base_difference["kind"], ("base_difference", "base_unstated"))
        dbd = self.drep.base_difference
        self.assertEqual((dbd["english_base_id"], dbd["critical_text_base_id"]),
                         (E.BASE_OG_DANIEL, "studio_greek_theodotion_daniel"))
        self.assertIn("Theodotion", dbd["note"])

    def test_presence_both_ways(self):
        miss = self.rep.findings_of("studio_greek_without_english")
        self.assertEqual(miss, [])
        no_gk = self.rep.findings_of("english_without_studio_greek")
        self.assertEqual([f.saints for f in no_gk], [((10, 10),)])
        self.assertEqual(no_gk[0].status, "missing_material")
        extra = self.rep.findings_of("english_unit_without_saints_anchor")
        self.assertEqual(len(extra), 1)
        self.assertEqual(extra[0].reason, "not_in_saints_numbering")
        folded = self.rep.findings_of("english_label_folded")
        self.assertEqual([(f.saints, f.english_labels) for f in folded], [(((10, 11),), ("10:11a",))])
        row = self.rep.row(10, 5)
        self.assertEqual((row.greek_status, row.greek_refs, row.english_labels), ("aligned", ((10, 5),), ("10:5",)))

    def test_greek_without_english(self):
        heb = E.parse_txt(self.heb_txt.replace("10:4 A good word.\n", ""), "hebrews")
        rep = E.check_book(self.ctx, "hebrews", heb, chapters=[10])
        self.assertEqual([f.saints for f in rep.findings_of("studio_greek_without_english")], [((10, 4),)])

    def test_apparatus_translation_impact_and_draft_note(self):
        fs = [f for f in self.rep.findings_at(10, 5) if f.kind == "apparatus_translation_impact"]
        self.assertEqual(len(fs), 1)
        d = fs[0].detail
        self.assertEqual((d["lemma"], d["reading"], d["witnesses"]), ("σῶμα", "ὠτία", ["NA28 (TAGNT)"]))
        self.assertEqual(d["apparatus_only_witnesses"], ["NA28 (TAGNT)"])
        self.assertEqual(d["draft_note"], "DRAFT: Some Greek witnesses read ὠτία [gloss: ear] (NA28 (TAGNT); "
                                          "apparatus-only: NA28 (TAGNT)) for σῶμα [gloss: body].")
        # English 'body' follows the adopted σῶμα: no rival flag at 10:5
        self.assertNotIn("english_may_follow_rival_reading", self.kinds_at(self.rep, 5))

    def test_rival_heuristic(self):
        fs = [f for f in self.rep.findings_at(10, 6) if f.kind == "english_may_follow_rival_reading"]
        self.assertEqual(len(fs), 1)
        f = fs[0]
        self.assertEqual((f.reason, f.method), ("rival_gloss_in_english", E.HEURISTIC))
        self.assertEqual(f.detail["rival_gloss_hits"], {"2": ["ear"]})
        self.assertTrue(f.detail["english_base_witness_reads"])
        self.assertIn("heuristic", f.detail["rule_text"])
        # rival omission: θυσία has a gloss the English carries -> no flag
        self.assertNotIn("english_may_follow_rival_reading", self.kinds_at(self.rep, 12))

    def test_numbers(self):
        fs = [f for f in self.rep.findings_at(10, 7) if f.kind == "number_mismatch"]
        self.assertEqual(len(fs), 1)
        d = fs[0].detail
        self.assertEqual([n["value"] for n in d["english_only"]], [3])
        self.assertEqual([n["value"] for n in d["greek_only"]], [2])
        self.assertEqual([x["value"] for x in d["found_in_apparatus"]], [3])
        self.assertIn("local", d["implementation"])
        # Daniel 4:4: 'eighteenth' is the Old Greek's reading (apparatus), not Theodotion's
        dn = [f for f in self.drep.findings_at(4, 4) if f.kind == "number_mismatch"]
        self.assertEqual(len(dn), 1)
        self.assertEqual([n["value"] for n in dn[0].detail["english_only"]], [18])
        self.assertEqual([(x["value"], x["witnesses"]) for x in dn[0].detail["found_in_apparatus"]],
                         [(18, ["OG-Daniel"])])

    def test_daniel_rival_follows_english_base_witness(self):
        fs = [f for f in self.drep.findings_at(4, 4) if f.kind == "english_may_follow_rival_reading"]
        self.assertEqual(len(fs), 1)
        self.assertTrue(fs[0].detail["english_base_witness_reads"])
        self.assertTrue(fs[0].detail["singular_apparatus_witness"])
        self.assertIn("7", fs[0].detail["rival_gloss_hits"])           # ἔτος 'year'

    def test_names(self):
        fs = [f for f in self.rep.findings_at(10, 8) if f.kind == "name_unmatched"]
        self.assertEqual(len(fs), 1)
        self.assertEqual(fs[0].detail["english_only"], ["Aaron"])
        self.assertEqual(fs[0].detail["greek_only"], [])
        self.assertEqual([m["english"] for m in fs[0].detail["matched"]], ["Moses"])
        self.assertNotIn("name_unmatched", self.kinds_at(self.drep, 4, 4))

    def test_brackets(self):
        fs = [f for f in self.rep.findings_at(10, 9) if f.kind == "bracketed_text"]
        self.assertEqual(len(fs), 1)

    def test_open_gate(self):
        # the variant at 10:8 is read only by a Tier 5 (local-only) witness: absent through the open gate
        impact = ("apparatus_translation_impact", "apparatus_impact_undetermined")
        for kind in impact:
            self.assertNotIn(kind, self.kinds_at(self.rep, 8))
        full = E.EnglishCheckContext(exports.ExportsReader(self.exports_root, open_only=False),
                                     pack.ConcordancePack(self.pack_dir, langs=("greek",)))
        rep = E.check_book(full, "hebrews", self.heb, chapters=[10])
        self.assertFalse(rep.open_only)
        # εἶπεν / ἔγραψεν: neither word resolves in the synthetic pack, so the local report says the unit's
        # lexical relation is undetermined (field contract) -- never 'same lemmas', never a translation impact
        fs = [f for f in rep.findings_at(10, 8) if f.kind in impact]
        self.assertEqual([f.kind for f in fs], ["apparatus_impact_undetermined"])
        d = fs[0].detail
        self.assertEqual(d["lexical_relation"], E.LEXICAL_UNDETERMINED)
        self.assertEqual((d["unresolved_adopted"], d["unresolved_reading"]), (["εἶπεν"], ["ἔγραψεν"]))
        self.assertEqual(fs[0].reason, "unresolved_content_words")
        n = len([f for f in rep.findings if f.kind == "apparatus_impact_undetermined"])
        self.assertGreaterEqual(n, 1)
        self.assertEqual(rep.summary["apparatus"]["translation_impact_undetermined"], n)
        self.assertEqual(rep.summary["apparatus"]["lexical_undetermined"], n)
        self.assertNotIn("english_may_follow_rival_reading", self.kinds_at(rep, 8))
        self.assertTrue(self.rep.open_only)
        blob = json.dumps(self.rep.to_dict(), ensure_ascii=False)
        self.assertNotIn(fx.TIER5_SIGLUM, blob)

    def test_report_without_english_text(self):
        blob = json.dumps(self.rep.to_dict(), ensure_ascii=False)
        self.assertNotIn("A good word", blob)
        self.assertNotIn("Behold, I have come", blob)
        d = json.loads(blob)
        self.assertEqual(d["english_distribution"], E.DISTRIBUTION_LOCAL)
        self.assertEqual(d["english_fragments"], "withheld")
        self.assertTrue(self.rep.english_redacted)
        # open output of a local_only English: include_text is ignored
        self.assertNotIn("A good word", json.dumps(self.rep.to_dict(include_text=True), ensure_ascii=False))
        # a local report asks for the text explicitly
        self.assertIn("A good word", json.dumps(self.rep.to_dict(include_text=True, redact_english=False),
                                                ensure_ascii=False))
        self.assertNotIn("A good word", json.dumps(self.rep.to_dict(redact_english=False), ensure_ascii=False))

    # -- English licence gate: no English words in open output --------------------------------------------
    def _twin(self, eb, chapters, **kw):
        return E.check_book(self.ctx, eb.book, english_free(eb), chapters=chapters, **kw)

    def test_open_output_has_no_english_words(self):
        cases = [(self.rep, self.heb_txt, self.heb, [10], {}), (self.drep, self.dan_txt, self.dan, [4], {})]
        lex = E.check_book(self.ctx, "hebrews", self.heb, chapters=[10], lexical_check=True)
        self.assertTrue(lex.findings_of("base_difference_lexical"))
        cases.append((lex, self.heb_txt, self.heb, [10], {"lexical_check": True}))
        for rep, src, eb, chapters, kw in cases:
            twin = self._twin(eb, chapters, **kw)
            for d in (rep.to_dict(), rep.to_dict(include_text=True)):
                self.assertEqual(d["english_fragments"], "withheld")
                self.assertEqual(english_leaks(d, src, eb, [twin]), [], eb.book)
                blob = json.dumps(d, ensure_ascii=False)
                for line in [eb.title_line] + list(eb.header_lines) + list(eb.headings):
                    self.assertNotIn(line, blob)
        d = self.rep.to_dict()
        eng = d["english"]
        self.assertEqual((eng["title_line"], eng["header_lines"], eng["headings"]), (None, [], []))
        self.assertEqual((eng["header_lines_count"], eng["headings_count"]), (2, 1))
        self.assertEqual(eng["stated_base"], {"id": E.BASE_NA28, "label": E.BASE_LABELS[E.BASE_NA28]})
        self.assertEqual(eng["date"], "2026-10-15")
        self.assertEqual(d["base_difference"]["english_base_line"], E.WITHHELD)
        by = {f["kind"]: f for f in d["findings"]}
        self.assertEqual(by["name_unmatched"]["detail"]["english_only"], [E.WITHHELD])
        self.assertEqual([m["english"] for m in by["name_unmatched"]["detail"]["matched"]], [E.WITHHELD])
        self.assertEqual(by["name_unmatched"]["detail"]["matched"][0]["greek"], "Μωϋσῆς")   # Greek side stays
        nm = by["number_mismatch"]["detail"]
        self.assertEqual([(n["value"], n["words"]) for n in nm["english_only"]], [(3, E.WITHHELD)])
        self.assertEqual([(n["value"], n["words"]) for n in nm["greek_only"]], [(2, "δύο")])
        self.assertEqual(by["english_may_follow_rival_reading"]["detail"]["rival_gloss_hits"], {"2": [E.WITHHELD]})
        lx = [f for f in lex.to_dict()["findings"] if f["kind"] == "base_difference_lexical"][0]["detail"]
        self.assertEqual([(i["english_word"], [m["lemma"] for m in i["matches"]]) for i in lx["items"]],
                         [(E.WITHHELD, ["ὠτίον"])])

    def test_leak_scan_catches_english_words(self):
        twin = self._twin(self.heb, [10])
        leaks = english_leaks(self.rep.to_dict(redact_english=False), self.heb_txt, self.heb, [twin])
        for w in ("aaron", "three", "provisional", "bespoke"):
            self.assertIn(w, leaks)
        leaks = english_leaks(self.rep.to_dict(include_text=True, redact_english=False), self.heb_txt, self.heb,
                              [twin])
        self.assertIn("loaves", leaks)
        self.assertIn("offered", leaks)
        dtwin = self._twin(self.dan, [4])
        self.assertIn("eighteenth", english_leaks(self.drep.to_dict(redact_english=False), self.dan_txt, self.dan,
                                                  [dtwin]))

    def test_owner_declaration_and_local_report_include_fragments(self):
        heb_open = E.parse_txt(self.heb_txt, "hebrews", source="synthetic", owner_declares_open=True)
        rep = E.check_book(self.ctx, "hebrews", heb_open, chapters=[10])
        self.assertFalse(rep.english_redacted)
        d = rep.to_dict()
        self.assertEqual((d["english_distribution"], d["english_fragments"]), (E.DISTRIBUTION_OPEN, "included"))
        by = {f["kind"]: f for f in d["findings"]}
        self.assertEqual(by["name_unmatched"]["detail"]["english_only"], ["Aaron"])
        self.assertEqual(by["number_mismatch"]["detail"]["english_only"][0]["words"], "three")
        self.assertIn("A good word", json.dumps(rep.to_dict(include_text=True), ensure_ascii=False))
        with mock.patch.dict(os.environ, {E.ENV_ENGLISH_OPEN: "1"}):
            self.assertEqual(E.parse_txt(self.heb_txt, "hebrews").distribution, E.DISTRIBUTION_OPEN)
        with mock.patch.dict(os.environ, {E.ENV_ENGLISH_OPEN: ""}):
            self.assertEqual(E.parse_txt(self.heb_txt, "hebrews").distribution, E.DISTRIBUTION_LOCAL)
        local = E.EnglishCheckContext(exports.ExportsReader(self.exports_root, open_only=False),
                                      pack.ConcordancePack(self.pack_dir, langs=("greek",)),
                                      lemmatizer=self.ctx.statistical)
        lrep = E.check_book(local, "hebrews", self.heb, chapters=[10])
        self.assertFalse(lrep.english_redacted)
        ld = lrep.to_dict()
        self.assertEqual(ld["english_fragments"], "included")
        self.assertIn("open_only=False", ld["english_fragments_reason"])
        self.assertEqual({f["kind"]: f for f in ld["findings"]}["name_unmatched"]["detail"]["english_only"],
                         ["Aaron"])
        self.assertEqual(E.check_book(self.ctx, "hebrews", None, chapters=[10]).to_dict()["english_fragments"],
                         "none")

    def test_open_output_paths_are_portable(self):
        folder = Path(tempfile.mkdtemp(dir=_SANDBOX))
        (folder / "Hebrews.txt").write_text(self.heb_txt, encoding="utf-8")
        eb = E.load_english(folder, "hebrews")
        self.assertEqual(Path(eb.source).parent, folder)
        d = E.check_book(self.ctx, "hebrews", eb, chapters=[10]).to_dict()
        self.assertEqual(d["english"]["source"], "Hebrews.txt")
        blob = json.dumps(d, ensure_ascii=False)
        for root in (folder, self.root):
            self.assertNotIn(str(root), blob)
            self.assertNotIn(root.as_posix(), blob)
        # local reports (English words kept on request) carry portable paths too
        full = E.EnglishCheckContext(exports.ExportsReader(self.exports_root, open_only=False),
                                     pack.ConcordancePack(self.pack_dir, langs=("greek",)), open_only=False)
        local = E.check_book(full, "hebrews", eb, chapters=[10]).to_dict(include_text=True, redact_english=False)
        self.assertEqual(local["english"]["source"], "Hebrews.txt")
        self.assertEqual(fx.absolute_path_hits(local, [folder, self.root]), [])
        self.assertEqual(E._iso_date("15 October 2026"), "2026-10-15")
        self.assertEqual(E._iso_date("2026-10-15"), "2026-10-15")
        self.assertIsNone(E._iso_date("Michaelmas 2026"))

    # -- resolver ---------------------------------------------------------------------------------------
    def _ctx(self, **kw):
        return E.EnglishCheckContext(exports_root=self.exports_root, pack_dir=self.pack_dir, **kw)

    def test_statistical_lemmatizer_is_the_default_resolver(self):
        self.assertEqual(self.ctx.lemmatizer_status["status"], "built")      # trained on the synthetic exports
        self.assertEqual(self.ctx.prefix_fallback, "unseen")
        self.assertEqual(self.ctx.resolve_with_method("σῶμα"), (1, E.METHOD_STATISTICAL))
        self.assertEqual(self.ctx.resolve_with_method("ἄρτοι"), (3, E.METHOD_STATISTICAL))
        self.assertEqual(self.ctx.resolve_with_method("ὠτία"), (2, E.METHOD_PREFIX_FALLBACK))   # never seen
        self.assertEqual(self.ctx.resolve_with_method("δύο"), (None, E.METHOD_UNRESOLVED))      # seen, no lemma
        res = self.rep.summary["resolver"]
        # the report says 'used', never built / loaded / given, a cache name or seconds (cache state)
        self.assertEqual(res["lemmatizer"]["status"], E.STATUS_USED)
        self.assertEqual(set(res["lemmatizer"]), {"status", "reason", "params"})
        self.assertEqual(list(res["lemmatizer"]["params"]), sorted(res["lemmatizer"]["params"]))
        self.assertEqual(res["prefix_fallback"], "unseen")
        self.assertGreater(res["words_by_method"].get("adopted:" + E.METHOD_STATISTICAL, 0), 0)
        self.assertGreater(res["words_by_method"].get("reading:" + E.METHOD_PREFIX_FALLBACK, 0), 0)

    def test_resolver_order_and_prefix_fallback(self):
        fake = _FakeLemmatizer({"ὦτα": 2, "ὠτία": 2, "ξένον": 999}, seen={"ἄρτων"})
        ctx = self._ctx(lemmatizer=fake)
        self.assertEqual(ctx.lemmatizer_status["status"], "given")
        self.assertEqual(ctx.resolve_with_method("ὦτα"), (2, E.METHOD_STATISTICAL))
        self.assertIsNone(self._ctx(use_lemmatizer=False).resolve("ὦτα"))       # the prefix rule cannot
        self.assertEqual(ctx.resolve_with_method("ἄρτους"), (3, E.METHOD_PREFIX_FALLBACK))   # unseen form
        self.assertEqual(ctx.resolve_with_method("ἄρτων"), (None, E.METHOD_UNRESOLVED))      # seen, unsupported
        self.assertEqual(ctx.resolve_with_method("ξένον"), (None, E.METHOD_UNRESOLVED))      # not a pack lemma
        self.assertEqual(self._ctx(lemmatizer=fake, prefix_fallback="all").resolve_with_method("ἄρτων"),
                         (3, E.METHOD_PREFIX_FALLBACK))
        self.assertEqual(self._ctx(lemmatizer=fake, prefix_fallback="none").resolve_with_method("ἄρτους"),
                         (None, E.METHOD_UNRESOLVED))
        plain = self._ctx(use_lemmatizer=False)
        self.assertEqual(plain.lemmatizer_status["status"], "disabled")
        self.assertIsNone(plain.statistical)
        self.assertEqual(plain.resolve_with_method("ἄρτους"), (3, E.METHOD_PREFIX))
        self.assertEqual(plain.resolve_prefix("ἄρτους"), 3)
        explicit = self._ctx(lemmatizer=fake, lemma_resolver=lambda t: 5 if t == "θυσίαν" else None)
        self.assertEqual(explicit.lemmatizer_status["status"], "not_used")
        self.assertEqual(explicit.resolve_with_method("θυσίαν"), (5, E.METHOD_RESOLVER))
        self.assertEqual(explicit.resolve_with_method("ὦτα"), (None, E.METHOD_UNRESOLVED))
        self.assertEqual(self._ctx(lemmatizer=_FakeLemmatizer({}, languages=("hebrew",))).lemmatizer_status["status"],
                         "unavailable")
        with self.assertRaises(ValueError):
            self._ctx(prefix_fallback="sometimes")
        with self.assertRaises(ValueError):
            self._ctx(number_source="abacus")
        rep = E.check_book(ctx, "hebrews", self.heb, chapters=[10])
        impact = [f for f in rep.findings_at(10, 5) if f.kind == "apparatus_translation_impact"][0]
        self.assertEqual([i["lemma_id"] for i in impact.detail["reading_only"]], [2])
        self.assertEqual(rep.summary["resolver"]["lemmatizer"]["status"], E.STATUS_USED)       # given: cache state
        self.assertGreater(rep.summary["resolver"]["words_by_method"]["reading:" + E.METHOD_STATISTICAL], 0)
        self.assertEqual(plain.lemmatizer_report, {"status": "disabled",
                                                   "reason": plain.lemmatizer_status["reason"]})

    def test_lexical_diff_three_way_relation(self):
        """The apparatus field contract: 'different' when the resolved sets differ (whatever is unresolved),
        'undetermined' when they agree but an unresolved word is left over, 'same' only when nothing is left
        -- unresolved words spelt the same (same orthographic key) pair off and count as one word."""
        table = {"θυσίαν": 5, "θυσίας": 5, "ἄρτους": 3, "ἄρτων": 3}
        ctx = self._ctx(lemma_resolver=table.get)

        def rel(a, b):
            return E.lexical_diff(ctx, a, b, [])
        self.assertEqual(rel("θυσίαν ἄρτους", "θυσίας ἄρτων")["relation"], E.LEXICAL_SAME)
        d = rel("θυσίαν εἶπεν", "θυσίας ἔγραψεν")
        self.assertEqual(d["relation"], E.LEXICAL_UNDETERMINED)
        self.assertEqual((d["unresolved_adopted"], d["unresolved_reading"]), (["εἶπεν"], ["ἔγραψεν"]))
        self.assertEqual(rel("θυσίαν εἶπεν", "ἄρτους")["relation"], E.LEXICAL_DIFFERENT)
        self.assertEqual(rel("θυσίαν", "θυσίας ἔγραψεν")["relation"], E.LEXICAL_UNDETERMINED)
        self.assertEqual(rel("θυσίαν εἶπεν", "εἶπεν θυσίας")["relation"], E.LEXICAL_SAME)     # identical spelling
        if E.gk_ortho("εἶπεν") == E.gk_ortho("εἴπεν"):                                         # accent only
            self.assertEqual(rel("εἶπεν", "εἴπεν")["relation"], E.LEXICAL_SAME)
        self.assertEqual(rel("θυσίαν", "om.")["relation"], E.LEXICAL_DIFFERENT)
        self.assertEqual(set(E.LEXICAL_RELATIONS), {"same", "different", "undetermined"})

    def test_function_words_by_form_keep_content_homographs(self):
        """K4 1.b (the owner's rule: do not exclude every function-shaped token) with the r9 decision (the English
        check keeps its 2bebbc3 function-word set): a word is left out only when both rules call it a function
        word, the check's own list by orthographic key and the form rule (lemmatize.is_greek_function_token).  A
        content word with a function word's letters is kept (by its accent; an unaccented one as a possible content
        word); the prepositions, ἀλλά and the other function forms the list lacks stay content words, as at
        2bebbc3; an accented listed function word, an elided one and one written with iota adscript are dropped;
        negations count."""
        def content(text):
            return [t for t, _k in E._content_tokens(text)]
        self.assertEqual(content("ἦν ἥν εἶ εἰ ἕν ἐν ᾖ ἡ ὦ ᾧ ἄλλα ἀλλά Δία διά"),
                         ["ἦν", "εἶ", "ἕν", "ἐν", "ᾖ", "ὦ", "ἄλλα", "ἀλλά", "Δία", "διά"])
        self.assertEqual(content("ην ει εν η ω την και"), ["ην", "ει", "εν", "η", "ω"])      # unaccented: kept
        self.assertEqual(content("υἱοί εἰμί ἰδεῖν δεῖ μοι"), ["υἱοί", "εἰμί", "ἰδεῖν", "δεῖ"])  # the ortho key's merges
        self.assertEqual(content("οὐ οὐκ μή οὗ οὐδ’"), ["οὐ", "οὐκ", "μή", "οὐδ’"])         # οὗ 'where' is no negation
        self.assertEqual(content("δ’ τ’ ἵν’ τῆι αυτωι ταυτηι λόγος"), ["λόγος"])         # elided, iota adscript
        # r10: an unaccented ωι is ᾧ (ὦ has no subscript), ηι may be ᾗ or ᾖ; a lunate sigma is σ
        self.assertEqual(content("ωι ηι ὯΙ τηϲ λόγοϲ"), ["ηι", "λόγοϲ"])
        # function forms the check's list lacks stay content words, as at 2bebbc3 (owner decision pending):
        # prepositions (elided too), ἔμπροσθεν, ἐνώπιον, ἰδού, ἀλλά, πλήν, ἕως; and the list's words that are not
        # function forms (ὡσεί, ἑαυτοῦ); εἰς and ἐπί are left out, as at 2bebbc3, by their keys (ἧς, ἐπεί)
        self.assertEqual(content("ἐκ ἀπὸ πρὸς ἀπ’ κατ᾽ ἀλλʼ ἔμπροσθεν ἐνώπιον ἰδού πλὴν ἕως ὡσεί ἑαυτοῦ εἰς ἐπί ἐπ’"),
                         ["ἐκ", "ἀπὸ", "πρὸς", "ἀπ’", "κατ᾽", "ἀλλʼ", "ἔμπροσθεν", "ἐνώπιον", "ἰδού", "πλὴν", "ἕως",
                          "ὡσεί", "ἑαυτοῦ"])
        # an elided content homograph is content like its full form (ἄλλ’ = ἄλλα), ἀλλ’ = ἀλλά a function form
        self.assertEqual([E._is_function_word(w) for w in ("ἄλλα", "ἄλλ’", "ἀλλ’", "Ἄλλ’")],
                         [False, False, True, False])
        self.assertEqual(content("om."), [])
        # the relation: εἶ 'you are' is a content word, εἰ 'if' is not a second one; ἦν 'was' is not ἥν 'whom'
        ctx = self._ctx(lemma_resolver={"εἶ": 7, "ἦν": 9}.get)
        self.assertEqual(E.lexical_diff(ctx, "εἶ εἰ", "εἶ", [])["relation"], E.LEXICAL_SAME)
        for adopted, reading, lid in (("εἶ", "εἰ", 7), ("ἦν", "ἥν", 9)):
            d = E.lexical_diff(ctx, adopted, reading, [])
            self.assertEqual((d["relation"], [i["lemma_id"] for i in d["adopted_only"]], d["reading_only"]),
                             (E.LEXICAL_DIFFERENT, [lid], []), (adopted, reading))
        # an unaccented transcription's ην may be ἦν: unresolved, it leaves the relation undetermined, never same
        self.assertEqual(E.lexical_diff(ctx, "λόγος", "λόγος ην", [])["relation"], E.LEXICAL_UNDETERMINED)

    def test_unaccented_homograph_letters_are_never_resolved(self):
        """r9 (E2): an unaccented word in the letters of a function word and a content word (εις / εισ, δια, εν, η,
        ει, ον) is never given a lemma, by any resolver: εις is εἰς or εἷς 'one', δια is διά, not διάγω 'to live'.
        Facing that function word, accented, on the other side it is the same word (lexical_diff's
        same-word rule); facing nothing, it leaves the relation undetermined, never different, and no gloss of the
        content homograph reaches a DRAFT note."""
        table = {"εις": 50, "εισ": 50, "Δια": 51, "δια": 52, "διὰ": 52, "λόγος": 6, "οἶκον": 9, "οικον": 9,
                 "παντὸς": 53, "πασης": 53, "Μαρία": 54, "μαρια": 54, "Μαγδαληνὴ": 55, "μαγδαλενη": 55, "ἐν": 56,
                 "ου": 57, "ηι": 58, "ειϲ": 50}
        ctx = self._ctx(lemma_resolver=table.get)
        for w in ("εις", "εισ", "Δια", "εν", "η", "ει", "ον", "ου", "ηι", "ειϲ"):
            self.assertEqual(ctx.resolve_with_method(w), (None, E.METHOD_UNRESOLVED), w)
        self.assertEqual(ctx.resolve_with_method("ἐν"), (56, E.METHOD_RESOLVER))           # accented: resolved
        # r10: a lower-case unaccented δια is the preposition (only Δια may be Δία, Acts 14:12)
        self.assertEqual(ctx.resolve_with_method("δια"), (52, E.METHOD_RESOLVER))
        d = E.lexical_diff(ctx, "λόγος", "λόγος εις", [])
        self.assertEqual((d["relation"], d["unresolved_reading"], [i["lemma_id"] for i in d["reading_only"]]),
                         (E.LEXICAL_UNDETERMINED, ["εις"], [None]))
        for adopted, reading in (("εἰς οἶκον", "εισ οικον"), ("καὶ διὰ", "και δια"), ("ἐν τῷ λόγῳ", "εν λόγῳ"),
                                 ("Μαρία ἡ Μαγδαληνὴ", "μαρια η μαγδαλενη"), ("καὶ διὰ παντὸς", "και δια πασης"),
                                 ("εἰς οἶκον", "ειϲ οικον"), ("ᾗ λόγος", "ηι λόγος"), ("οὗ λόγος", "ου λόγος")):
            for a, b in ((adopted, reading), (reading, adopted)):
                d = E.lexical_diff(ctx, a, b, [])
                self.assertEqual((d["relation"], d["adopted_only"], d["reading_only"]), (E.LEXICAL_SAME, [], []),
                                 (a, b))
        # two unaccented copies count as one word; an unaccented copy is one for one with the accented word
        self.assertEqual(E.lexical_diff(ctx, "η λόγος", "η λόγος", [])["relation"], E.LEXICAL_SAME)
        self.assertEqual(E.lexical_diff(ctx, "ἡ λόγος", "η η λόγος", [])["relation"], E.LEXICAL_UNDETERMINED)
        # the prefix rule: no εἷς for εις / εισ, no διάγω for δια; the accented words still resolve
        h = refs.encode_anchor("hebrews", 10, 5)
        lemmas = [[30, "grc", "εἷς", "G1520", 1, "ADJ", "one", "", 1, 1, "heis"],
                  [31, "grc", "διάγω", "G1236", 1, "V", "to live", "", 1, 1, "diagō"],
                  [32, "grc", "εἰς", "G1519", 1, "PREP", "into", "", 1, 1, "eis"],
                  [33, "grc", "διά", "G1223", 1, "PREP", "through", "", 1, 1, "dia"]]
        pk = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "pack"
        fx.write_pack(pk, {"greek": (lemmas, {i: [h] for i in (30, 31, 32, 33)})}, with_lex=False)
        plain = E.EnglishCheckContext(exports_root=self.exports_root, pack_dir=pk, use_lemmatizer=False)
        self.assertEqual([plain.resolve_prefix(w, [30, 31]) for w in ("εις", "εισ", "Δια", "ΕΙΣ")], [None] * 4)
        self.assertEqual([plain.resolve(w, [30, 31]) for w in ("εις", "Δια")], [None, None])
        self.assertEqual([plain.resolve_prefix(w, [lid]) for w, lid in (("εἷς", 30), ("διάγειν", 31), ("εἰς", 32),
                                                                         ("διά", 33))], [30, 31, 32, 33])
        # lower-case δια is the preposition: διά, not διάγω, even with διάγω filed under the verse
        self.assertEqual(plain.resolve_prefix("δια", [30, 31]), 33)
        with mock.patch.object(E, "_unmarked_homograph", return_value=False):          # what r8 gave
            self.assertEqual(plain.resolve_prefix("εις", [30, 31]), 30)

    def test_classify_unit_and_the_compared_words_agree(self):
        """r9 (E1): classify_unit and lexical_diff read the same content words (_compared_content), so a unit is
        'function_words' exactly when only function words of the check differ, and is then never counted
        'content' with 'same lemmas'.  With a resolver that gives each spelling (orthographic key) its own lemma, a
        'function_words' unit has nothing to compare and a 'content' unit is never 'same'."""
        ids = {}

        def by_key(t):
            return ids.setdefault(E.gk_ortho(t), 100 + len(ids))
        ctx = self._ctx(lemma_resolver=by_key)
        units = [("om.", "ἔμπροσθέν σου"), ("ἐκ", "ἀπὸ"), ("ἐν", "om."), ("Διότι", "Ὅτι"), ("καὶ εἶπεν", "εἶπεν δὲ"),
                 ("εἰς τὸν οἶκον", "εισ οικον"), ("ἐν τῷ", "εν"), ("καὶ διὰ παντὸς", "και δια πασης"),
                 ("Μαρία ἡ Μαγδαληνὴ", "μαρια η μαγδαλενη"), ("οἱ υἱοί", "ὁ υἱός"), ("ἦν", "ἥν"), ("ὡς εἰ", "ὡσεί"),
                 ("τῇ ἡμέρᾳ", "τηι ημερα"), ("αὐτῷ", "αυτωι"), ("ἀλλά", "ἄλλα"), ("ἀλλ’ ἐγώ", "ἄλλ’ ἐγώ"),
                 ("οὗ", "οὐ"), ("ἡ αὐτή", "η"), ("εἰς", "om."), ("ἐπὶ τῆς γῆς", "ἐν τῇ γῇ"), ("καὶ ἰδού", "καί"),
                 # r10: a function word of the check and its unaccented spelling on the other side are one word
                 ("ὅτι δεῖ ἐλθεῖν", "δι ελθειν"), ("Μωϋσῆς ἡμῖν", "ὁ μωυσησ ημειν"), ("οὗ ἦλθεν", "ου ηλθεν ὁ"),
                 ("ᾧ ὁ νυμφίος", "ωι ο νυμφιοσ"), ("ἐκ τοῦ οἴκου", "εξ οικου"), ("τῷ λόγῳ σοι", "λογω σιν"),
                 ("οἱ υἱοί", "οι"), ("εἰς οἶκον", "ειϲ οικον")]
        seen = set()
        for a, b in units:
            cls = E.classify_unit(a, b)
            seen.add(cls)
            d = E.lexical_diff(ctx, a, b, [])
            if cls == "function_words":
                self.assertEqual((d["relation"], d["adopted_only"], d["reading_only"]), (E.LEXICAL_SAME, [], []),
                                 (a, b))
            elif cls == "content":
                self.assertNotEqual(d["relation"], E.LEXICAL_SAME, (a, b))
        self.assertEqual(seen, {"orthographic", "function_words", "content"})
        # E1 (owner decision pending): a preposition added, omitted or replaced is content, as at 2bebbc3
        self.assertEqual([E.classify_unit(a, b) for a, b in units[:4]], ["content"] * 4)
        self.assertEqual([E.classify_unit(a, b) for a, b in units[4:7]], ["function_words"] * 3)
        # r10 (F1): the unaccented spelling pairs with the function word one for one, only with a function word
        # the first side lacks ('οἱ υἱοί' against 'οι' still lacks υἱοί), and a negation only in its own letters
        self.assertEqual([E.classify_unit(a, b) for a, b in units[21:27]],
                         ["function_words", "function_words", "function_words", "function_words", "function_words",
                          "function_words"])
        self.assertEqual(E.classify_unit("οἱ υἱοί", "οι"), "content")
        self.assertEqual([t for t, _k in E._compared_content("μή λόγος", "μοι λόγος")[0]], ["μή", "λόγος"])
        self.assertEqual([t for t, _k in E._compared_content("οὗ", "ουκ")[1]], ["ουκ"])

    def test_reading_for_compare_is_the_lemmatizer_s(self):
        """K4 1.a: the English check reads an apparatus reading as compare does (lemmatize.reading_for_compare):
        an expansion that holds parentheses (Mark 16:8, the only such reading of the committed exports) is
        compared alone, not together with the transcription before it."""
        from studio.trilingual import lemmatize as L
        self.assertIs(E.reading_for_compare, L.reading_for_compare)
        self.assertEqual(E.reading_for_compare("α ις̅ β (γ) (= α ἰησοῦσ β (γ))"), "α ἰησοῦσ β (γ)")
        self.assertEqual(E.reading_for_compare("θυ̅ (= θεοῦ)"), "θεοῦ")
        self.assertEqual(E.reading_for_compare("α (β)"), "α (β)")

    def test_prefix_rule_gives_no_content_word_a_function_word_s_lemma(self):
        """K4 1.d: the prefix rule refuses, as the lemmatizer's guard does, a function word's lemma (πρό, PREP)
        for a content word (προδοῖ, even with πρό filed under the verse), and for any word, function words
        included, the lemma of a preposition that is not a function word (ἐπάνω) when the word runs on past it by
        more than lemmatize.GREEK_SHORT_LEMMA_RUN_ON letters; the words themselves still resolve."""
        h = refs.encode_anchor("hebrews", 10, 5)
        lemmas = [[20, "grc", "πρό", "G4253", 1, "PREP", "before", "", 1, 1, "pro"],
                  [21, "grc", "ἐπάνω", "G1883", 1, "PREP", "above", "", 1, 1, "epanō"],
                  [22, "grc", "λόγος", "G3056", 1, "N", "word", "", 1, 1, "logos"]]
        pk = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "pack"
        fx.write_pack(pk, {"greek": (lemmas, {20: [h], 21: [h], 22: [h]})}, with_lex=False)
        ctx = E.EnglishCheckContext(exports_root=self.exports_root, pack_dir=pk, use_lemmatizer=False)
        self.assertIsNone(ctx.resolve_prefix("προδοῖ", [20]))
        self.assertIsNone(ctx.resolve_prefix("ἐπανωτέρον", [21]))
        self.assertEqual(ctx.resolve_prefix("πρό", [20]), 20)
        self.assertEqual(ctx.resolve_prefix("ἐπάνω", [21]), 21)
        self.assertEqual(ctx.resolve_prefix("λόγους", [22]), 22)
        # what the rule gave before (no guard): the function word's / preposition's lemma
        with mock.patch.object(E, "is_greek_function_token", return_value=False), \
                mock.patch.object(E, "GREEK_SHORT_LEMMA_RUN_ON", 99):
            self.assertEqual((ctx.resolve_prefix("προδοῖ", [20]), ctx.resolve_prefix("ἐπανωτέρον", [21])), (20, 21))
        # read as a function word, a token may take a function word's lemma, but only one with its own orthographic
        # key (r10: a function word never takes a look-alike's lemma by prefix), and the run-on bound still holds
        # (lemmatize._decide: its lemma_prep test does not depend on the form)
        with mock.patch.object(E, "_is_function_word", return_value=True):
            self.assertEqual((ctx.resolve_prefix("προδοῖ", [20]), ctx.resolve_prefix("ἐπανωτέρον", [21])),
                             (None, None))
            self.assertEqual(ctx.resolve_prefix("προ", [20]), 20)

    def test_misspelt_function_words_take_no_look_alike_lemma(self):
        """r10 (F1, F2): the prefix rule gives a function word, or a word whose orthographic key is that of a word of
        the check's list (a function word misspelt: ημειν for ἡμῖν, τιναις for τινες, ιδοι for ἤδη, σιν for σοί; or
        a pronoun form the form rule lacks: ἐκεῖνά), only a lemma with its own key that is no proper name.  So
        ἐκεῖνά is never ἐκεῖσε 'there' (Mark 7:15, a rival flag at r9), ημειν never ἡμέρα 'day', even with the
        look-alike filed under the verse; ἤδη, ὡσεί, διά and δεῖ keep their lemmas.  A word that begins with the
        negation, or a word that begins with οὐκ, takes only a lemma spelt as it is (μήτε is not μήτηρ 'mother', οὐδέ
        not οὐδείς, ουκ not Ουκαν), a word in οὐδ- no proper name's; εἰσίν, ἦσαν, ὄντες, οὖσιν are εἰμί (never εἷς
        'one', Ἠσαῦ, ὄντως 'really', οὐσία), and a nomen sacrum (an overline) is not resolved by prefix."""
        h = refs.encode_anchor("hebrews", 10, 5)
        rows = [(60, "ἡμέρα", "N", "day"), (61, "τίνω", "V", "to pay"), (62, "Σιν", "PROPN", "Sin"),
                (63, "ἐκεῖσε", "ADV", "there"), (64, "Ουκαν", "PROPN", "Aqan"), (65, "εἷς", "NUM", "one"),
                (66, "εἰς", "PREP", "toward"), (67, "εἰμί", "V", "to be"), (68, "ἤδη", "ADV", "already"),
                (69, "ὡσεί", "PREP", "like"), (70, "διά", "PREP", "through"), (71, "διάγω", "V", "to live"),
                (72, "Ιιηλ", "PROPN", "Iiel"), (73, "δεῖ", "V", "be necessary"), (74, "Ιδουδ", "PROPN", "Idoud"),
                (75, "Μωϋσῆς", "PROPN", "Moses"), (76, "μήτηρ", "N", "mother"), (77, "οὐδείς", "ADJ", "none"),
                (78, "Ἠσαῦ", "PROPN", "Esau"), (79, "ὄντως", "ADV", "really"), (80, "Ουδια", "PROPN", "Oudia"),
                (81, "οὐσία", "N", "estate")]
        lemmas = [[i, "grc", w, "G%d" % i, 1, pos, gl, "", 1, 1, "x"] for i, w, pos, gl in rows]
        pk = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "pack"
        fx.write_pack(pk, {"greek": (lemmas, {i: [h] for i, *_r in rows})}, with_lex=False)
        plain = E.EnglishCheckContext(exports_root=self.exports_root, pack_dir=pk, use_lemmatizer=False)
        every = [i for i, *_r in rows]
        refused = ("ημειν", "τιναις", "τιν", "σιν", "ἐκεῖνά", "εκεινα", "εκεινας", "εκειναι", "ουκ", "ουκετι",
                   "ιιησ", "ιιησ̅", "ιιηλ̅", "εισω", "ιδοι", "μητε", "μήτε", "μητι", "μηδε", "ουδε", "ουδισ",
                   "τίνει")     # the cost: τίνει 'pays' is spelt (itacism) like τινί, so it is left unresolved too
        self.assertEqual({w: plain.resolve_prefix(w, every) for w in refused}, {w: None for w in refused})
        self.assertEqual({w: plain.resolve_with_method(w, every) for w in ("ημειν", "ἐκεῖνά", "ουκ")},
                         {w: (None, E.METHOD_UNRESOLVED) for w in ("ημειν", "ἐκεῖνά", "ουκ")})
        # Mark 12:19 (the verifier's case): a misspelt ἡμῖν added after Μωϋσῆς leaves the unit undetermined
        d = E.lexical_diff(plain, "Μωϋσῆς", "μωυσησ ημειν", every)
        self.assertEqual((d["relation"], [i["lemma_id"] for i in d["reading_only"]], d["unresolved_reading"]),
                         (E.LEXICAL_UNDETERMINED, [None], ["ημειν"]))
        self.assertEqual(E.lexical_diff(plain, "δεῖ ἐλθεῖν", "δι ελθειν", every)["relation"], E.LEXICAL_SAME)
        kept = {"ηδη": 68, "ωσει": 69, "δια": 70, "δει": 73, "εισιν": 67, "εισι": 67, "εἰσίν": 67, "ἡμέραν": 60,
                "τίνω": 61, "ησαν": 67, "ημεν": 67, "οντεσ": 67, "ὄντας": 67, "ουσιν": 67, "ουσησ": 67, "ουδεν": 77,
                "μητερα": 76, "ὄντως": 79}
        self.assertEqual({w: plain.resolve_prefix(w, every) for w in kept}, kept)
        # what r9 gave (no key rule, no homograph run-on rule, no εἰσί(ν) entry, no overline rule)
        with mock.patch.object(E, "_FUNCTION_ORTHO", {}), mock.patch.object(E, "_HOMOGRAPH_BARE", frozenset()), \
                mock.patch.object(E, "_IRREGULAR_FORMS", {}), mock.patch.object(E, "_OVERLINES", frozenset()), \
                mock.patch.object(E, "_is_function_word", return_value=False):
            self.assertEqual([plain.resolve_prefix(w, every)
                              for w in ("ημειν", "ἐκεῖνά", "εισιν", "ιιησ̅", "ησαν", "ιιηλ̅", "εισω")],
                             [60, 63, 65, 72, 78, 72, 65])

    def test_a_rebuild_whose_save_fails_is_not_called_a_reuse(self):
        """K4 1.e: the lemmatizer's state is what build_or_load did (Lemmatizer.cache_status), not the cache file's
        mtime.  A cache that cannot be read is retrained; when the new one cannot be written (simulated: a
        PermissionError, as a Windows sharing violation gives), the old file keeps its bytes and its mtime, and
        the run is still 'built', never 'loaded'."""
        from studio.trilingual import lemmatize as L
        cache = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "lemmatizer-greek.json.gz"
        cache.write_bytes(b"not a lemmatizer cache")
        before = (cache.read_bytes(), cache.stat().st_mtime_ns)
        with mock.patch.object(L, "write_cache_bytes", side_effect=PermissionError("sharing violation (simulated)")):
            ctx = self._ctx(lemmatizer_cache=cache)
            st = ctx.lemmatizer_status
        self.assertEqual(ctx.statistical.cache_status, L.CACHE_BUILT_NOT_SAVED)
        self.assertEqual((st["status"], st["cache"]), ("built", cache.name))
        self.assertEqual((cache.read_bytes(), cache.stat().st_mtime_ns), before)
        ok = self._ctx(lemmatizer_cache=cache)                         # the next run writes it, then reuses it
        self.assertEqual((ok.lemmatizer_status["status"], ok.statistical.cache_status), ("built", L.CACHE_BUILT))
        again = self._ctx(lemmatizer_cache=cache)
        self.assertEqual((again.lemmatizer_status["status"], again.statistical.cache_status),
                         ("loaded", L.CACHE_LOADED))

    def test_lemmatizer_cache(self):
        cache = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "lemmatizer-greek.json.gz"
        a = self._ctx(lemmatizer_cache=cache)
        self.assertEqual(a.lemmatizer_status["status"], "built")
        self.assertTrue(cache.is_file())
        b = self._ctx(lemmatizer_cache=cache)
        self.assertEqual((b.lemmatizer_status["status"], b.lemmatizer_status["cache"]), ("loaded", cache.name))
        self.assertEqual(b.resolve_with_method("σῶμα"), (1, E.METHOD_STATISTICAL))
        c = E.EnglishCheckContext.coerce({"exports_root": str(self.exports_root), "pack_dir": str(self.pack_dir),
                                          "lemmatizer_cache": str(cache)})
        self.assertEqual(c.lemmatizer_status["status"], "loaded")
        # params sorted whatever the cache state (a trained lemmatizer keeps DEFAULT_PARAMS order)
        for ctx in (a, b):
            self.assertEqual(list(ctx.lemmatizer_status["params"]), sorted(ctx.lemmatizer_status["params"]))

    def test_report_bytes_do_not_depend_on_the_lemmatizer_cache_state(self):
        """review cli #9: a run that trains the lemmatizer (writing the cache), one that loads it, one without a
        cache and one given the lemmatizer write the same report and summary bytes."""
        cache = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "lemmatizer-greek.json.gz"
        trained = self._ctx(lemmatizer_cache=cache)
        loaded = self._ctx(lemmatizer_cache=cache)
        no_cache = self._ctx()
        reps = {}
        for name, ctx in (("trained", trained), ("loaded", loaded), ("no_cache", no_cache)):
            reps[name] = E.check_book(ctx, "hebrews", self.heb, chapters=[10])
        self.assertEqual((trained.lemmatizer_status["status"], loaded.lemmatizer_status["status"]),
                         ("built", "loaded"))
        reps["given"] = E.check_book(self._ctx(lemmatizer=loaded.statistical), "hebrews", self.heb, chapters=[10])

        def dump(obj):
            return json.dumps(obj, ensure_ascii=False, indent=1).encode("utf-8")
        want = (dump(reps["trained"].to_dict()), dump(E.summary_counts(reps["trained"])))
        for name, rep in reps.items():
            self.assertEqual((dump(rep.to_dict()), dump(E.summary_counts(rep))), want, name)
        blob = want[0].decode("utf-8")
        for word in ('"built"', '"loaded"', '"given"', cache.name):
            self.assertNotIn(word, blob)

    def test_unreadable_lemmatizer_cache_is_retrained_not_dropped(self):
        """end-to-end review (corrupt cache): a cache whose gzip stream is corrupt is trained again and
        rewritten, so the report is the same as a cold run's, never the prefix rule only.  lemmatize.py's
        build_or_load did not catch zlib.error (5 Dec 2026), so the context retries without the cache; the
        second part forces that path whatever build_or_load catches."""
        from studio.trilingual.lemmatize import Lemmatizer
        d = Path(tempfile.mkdtemp(dir=_SANDBOX))
        cold = E.check_book(self._ctx(lemmatizer_cache=d / "cold.json.gz"), "hebrews", self.heb, chapters=[10])
        gz = (d / "cold.json.gz").read_bytes()

        def dump(r):
            return json.dumps([r.to_dict(), E.summary_counts(r)], ensure_ascii=False, indent=1)

        def corrupt(name):
            p = d / name
            p.write_bytes(gz[:10] + bytes([0x07]) + gz[11:])                # deflate block type 3 (reserved)
            return p
        # 1. a real corrupt file: trained, same report, rewritten (the next context loads it)
        cache = corrupt("lemmatizer-greek.json.gz")
        ctx = self._ctx(lemmatizer_cache=cache)
        rep = E.check_book(ctx, "hebrews", self.heb, chapters=[10])
        self.assertEqual(ctx.lemmatizer_status["status"], "built")
        self.assertEqual(dump(rep), dump(cold))
        self.assertNotIn("cache_unreadable", dump(rep))
        self.assertEqual(self._ctx(lemmatizer_cache=cache).lemmatizer_status["status"], "loaded")
        # 2. build_or_load raising on the cache (as it does for zlib.error): the context's own retry
        orig = Lemmatizer.build_or_load

        def raising(reader, pack, cache_path=None, **kw):
            if cache_path is not None:
                raise zlib.error("Error -3 while decompressing data: invalid block type")
            return orig(reader, pack, cache_path, **kw)
        cache = corrupt("forced.json.gz")
        with mock.patch.object(Lemmatizer, "build_or_load", side_effect=raising):
            ctx = self._ctx(lemmatizer_cache=cache)
            rep = E.check_book(ctx, "hebrews", self.heb, chapters=[10])
            missing = self._ctx(lemmatizer_cache=d / "absent.json.gz")      # no cache file: no retry, reported
            self.assertEqual(missing.lemmatizer_status["status"], "unavailable")
        st = ctx.lemmatizer_status
        self.assertEqual((st["status"], st["cache"]), ("built", cache.name))
        self.assertEqual(st["cache_unreadable"], "zlib.error")              # cache state, kept out of the report
        self.assertEqual(rep.summary["resolver"]["lemmatizer"]["status"], E.STATUS_USED)
        self.assertEqual(dump(rep), dump(cold))
        self.assertEqual(self._ctx(lemmatizer_cache=cache).lemmatizer_status["status"], "loaded")   # rewritten

    # -- numbers ----------------------------------------------------------------------------------------
    def test_number_sources(self):
        self.assertEqual(E.NUMBERS_DEFAULT, E.NUMBERS_LOCAL)
        self.assertEqual(self.ctx.number_status["greek"], E.NUMBERS_LOCAL)
        self.assertIsNone(self.ctx.number_context())
        self.assertEqual(self.rep.summary["numbers"]["greek"], E.NUMBERS_LOCAL)
        self.assertIn(E.NUMBERS_LOCAL, self.rep.to_dict()["rules"]["numbers"])
        for src in (E.NUMBERS_COMPARE, E.NUMBERS_BOTH):
            ctx = self._ctx(number_source=src)
            self.assertEqual(ctx.number_status["greek"], src)
            self.assertIsNotNone(ctx.number_context())
            rep = E.check_book(ctx, "hebrews", self.heb, chapters=[10])
            nm = [f for f in rep.findings_at(10, 7) if f.kind == "number_mismatch"]
            self.assertEqual(len(nm), 1)
            self.assertEqual([n["value"] for n in nm[0].detail["english_only"]], [3])
            self.assertIn(src, nm[0].detail["implementation"])
            self.assertEqual(rep.summary["numbers"]["greek"], src)
            if src == E.NUMBERS_BOTH:      # the local items are always kept
                self.assertEqual([n["value"] for n in nm[0].detail["greek_only"]], [2])
        no_lem = self._ctx(number_source=E.NUMBERS_COMPARE, use_lemmatizer=False)
        self.assertEqual(no_lem.number_status["greek"], E.NUMBERS_LOCAL)     # compare needs the lemmatizer
        self.assertIn("lemmatizer", no_lem.number_status["reason"])
        self.assertEqual([n.value for n in no_lem.greek_number_items("τότε δύο ἄρτοι")], [2])

    # -- lexical base check (apparatus evidence) ----------------------------------------------------------
    def test_lexical_check_apparatus_path(self):
        self.assertFalse(E.LEXICAL_CHECK_DEFAULT)
        self.assertEqual(self.rep.findings_of("base_difference_lexical"), [])        # off by default
        self.assertFalse(self.rep.summary["lexical_check"]["enabled"])
        rep = E.check_book(self.ctx, "hebrews", self.heb, chapters=[10], lexical_check=True)
        fs = rep.findings_of("base_difference_lexical")
        self.assertEqual([f.saints for f in fs], [((10, 6),)])          # 10:5 'body' is the adopted σῶμα
        f = fs[0]
        self.assertEqual((f.method, f.reason), (E.HEURISTIC, "english_word_glossed_only_by_an_alternative_lemma"))
        item = f.detail["items"][0]
        self.assertEqual(item["english_word"], "ears")
        m = item["matches"][0]
        self.assertEqual((m["lemma"], m["gloss_word"]), ("ὠτίον", "ear"))
        self.assertEqual([(e["source"], e["reading"]) for e in m["evidence"]], [("studio_greek_apparatus", "ὠτία")])
        self.assertTrue(f.detail["hebrew_status"].startswith("not_used"))          # Hebrews has no Hebrew
        self.assertEqual(rep.summary["lexical_check"]["flags"], 1)
        self.assertEqual(rep.summary["lexical_check"]["label"], E.HEURISTIC)
        ctx_on = self._ctx(lexical_check=True)
        self.assertEqual(len(E.check_book(ctx_on, "hebrews", self.heb, chapters=[10]).findings_of(
            "base_difference_lexical")), 1)
        self.assertEqual(E.check_book(ctx_on, "hebrews", self.heb, chapters=[10], lexical_check=False).findings_of(
            "base_difference_lexical"), [])

    def test_summary_counts(self):
        s = E.summary_counts(self.rep)
        self.assertEqual(s["book"], "hebrews")
        self.assertEqual(s["saints_verses_checked"], len(refs.saints_verses("hebrews", 10)))
        self.assertEqual(s["findings_by_kind"]["english_without_studio_greek"], 1)
        self.assertEqual(sum(s["findings_by_kind"].values()), len(self.rep.findings))
        self.assertTrue(s["pack_used"])
        self.assertIn("measured_on", s)
        self.assertEqual(s["english_stated_base"], E.BASE_LABELS[E.BASE_NA28])
        json.dumps(s)

    def test_missing_english_and_pure(self):
        rep = E.check_book(self.ctx, "hebrews", None, chapters=[10])
        self.assertEqual(rep.english_status, "missing_data")
        self.assertEqual([f.kind for f in rep.findings], ["english_book_missing"])
        again = E.check_book(self.ctx, "hebrews", self.heb, chapters=[10])
        self.assertEqual([f.to_dict() for f in again.findings], [f.to_dict() for f in self.rep.findings])

    def test_context_coercion(self):
        self.assertIs(E.EnglishCheckContext.coerce(self.ctx), self.ctx)
        c = E.EnglishCheckContext.coerce({"exports_root": str(self.exports_root), "pack_dir": str(self.pack_dir)})
        rep = E.check_book(c, "hebrews", self.heb, chapters=[10])
        self.assertEqual(len(rep.findings), len(self.rep.findings))
        with self.assertRaises(ValueError):
            E.check_book(self.ctx, "romans", self.heb)


PSALMS_39_7 = "Sacrifice and offering You did not desire, but ears You prepared for Me."


class LexicalCheckSyntheticTests(unittest.TestCase):
    """Psalms 39:7 (MT 40:7): the Greek has σῶμα 'body', the Hebrew אֹזֶן 'ear'; an English 'ears' is glossed
    by no lemma of the Greek verse but by ὠτίον, the bridge partner of the Hebrew word (fake bridge)."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp(dir=_SANDBOX))
        verses = [v for c, v in refs.saints_verses("psalms", 39)]
        plain = "λόγος ἀγαθός."
        rows = {v: fx.verse_row(v, plain, {SWETE: plain}) for v in verses}
        seven = "θυσίαν οὐκ ἠθέλησας, σῶμα δὲ κατηρτίσω μοι."
        rows[7] = fx.verse_row(7, seven, {SWETE: seven})
        fx.write_chapter(cls.root / "exports", fx.chapter_payload("greek", "psalms", 39, rows))
        a = lambda v: refs.encode_anchor("psalms", 39, v)  # noqa: E731
        glem = [[1, "grc", "σῶμα", "G4983", 1, "N", "body", "", 1, 1, "sōma"],
                [2, "grc", "ὠτίον", "G5621", 1, "N", "ear", "", 1, 0, "ōtion"],
                [5, "grc", "θυσία", "G2378", 1, "N", "sacrifice", "", 1, 1, "thusia"],
                [6, "grc", "λόγος", "G3056", 1, "N", "word", "", 1, 17, "logos"],
                [12, "grc", "θέλω", "G2309", 1, "V", "to will; to desire", "", 1, 1, "thelō"]]
        hlem = [[1, "heb", "אֹזֶן", "H241", 1, "N", "ear", "", 1, 1, "ozen"],
                [2, "heb", "זֶבַח", "H2077", 1, "N", "sacrifice", "", 1, 1, "zevach"],
                [3, "heb", "חָפֵץ", "H2654", 1, "V", "to delight", "", 1, 1, "chaphets"]]
        fx.write_pack(cls.root / "pack",
                      {"greek": (glem, {1: [a(7)], 5: [a(7)], 12: [a(7)], 6: [a(v) for v in verses if v != 7]}),
                       "hebrew": (hlem, {1: [a(7)], 2: [a(7)], 3: [a(7)]})}, with_lex=False)
        # Hebrew -> Greek partners: אֹזֶן -> ὠτίον, זֶבַח -> θυσία (rendered), חָפֵץ -> θέλω (rendered)
        cls.bridge = _FakeBridge({1: {2}, 2: {5}, 3: {12}})
        cls.ctx = E.EnglishCheckContext(exports_root=cls.root / "exports", pack_dir=cls.root / "pack",
                                        bridge=cls.bridge)
        cls.verses = verses

    def english(self, seven=PSALMS_39_7):
        lines = ["PSALMS — BESPOKE SAINTS ENGLISH TRANSLATION", "15 October 2026",
                 "Rahlfs–Hanhart 2006 is the stated base.", "", "PSALM 39", ""]
        for v in self.verses:
            lines.append("39:%d %s" % (v, seven if v == 7 else "A good word."))
        return "\n".join(lines) + "\n"

    def test_off_by_default(self):
        rep = E.check_book(self.ctx, "psalms", E.parse_txt(self.english(), "psalms"), chapters=[39])
        self.assertEqual(rep.findings_of("base_difference_lexical"), [])
        self.assertEqual(rep.summary["lexical_check"]["enabled"], False)
        self.assertEqual(rep.summary["lexical_check"]["default"], E.LEXICAL_CHECK_DEFAULT)

    def test_ears_flagged_from_the_hebrew(self):
        rep = E.check_book(self.ctx, "psalms", E.parse_txt(self.english(), "psalms"), chapters=[39],
                           lexical_check=True)
        fs = rep.findings_of("base_difference_lexical")
        self.assertEqual([f.saints for f in fs], [((39, 7),)])
        d = fs[0].detail
        self.assertEqual((d["hebrew_status"], d["hebrew_refs"], d["apparatus_used"]), ("used", [[40, 7]], False))
        self.assertEqual([i["english_word"] for i in d["items"]], ["ears"])   # 'desire' is θέλω's, 'offering' unmatched
        m = d["items"][0]["matches"]
        self.assertEqual([(x["lemma"], x["gloss_word"]) for x in m], [("ὠτίον", "ear")])
        ev = m[0]["evidence"]
        self.assertEqual([(e["source"], e["hebrew_lemma"], e["hebrew_refs"]) for e in ev],
                         [("hebrew_via_bridge", "אֹזֶן", [[40, 7]])])
        self.assertIn("heuristic", d["rule_text"])
        lc = rep.summary["lexical_check"]
        self.assertEqual((lc["enabled"], lc["flags"], lc["groups_with_hebrew"]), (True, 1, len(self.verses)))
        self.assertEqual(lc["bridge"]["status"], E.STATUS_USED)          # given / built / loaded: cache state
        self.assertEqual(set(lc["bridge"]), {"status", "reason"})
        self.assertEqual(self.ctx.bridge_status["status"], "given")
        # open output: the English word is withheld, the Greek / Hebrew evidence stays
        od = [f for f in rep.to_dict()["findings"] if f["kind"] == "base_difference_lexical"][0]["detail"]
        self.assertEqual(od["items"][0]["english_word"], E.WITHHELD)
        self.assertEqual(od["items"][0]["matches"][0]["gloss_word"], E.WITHHELD)
        self.assertEqual(od["items"][0]["matches"][0]["evidence"][0]["hebrew_lemma"], "אֹזֶן")

    def test_no_flag_when_the_greek_word_is_rendered(self):
        rep = E.check_book(self.ctx, "psalms", E.parse_txt(self.english(
            "Sacrifice and offering You did not desire, but a body You prepared for Me."), "psalms"),
            chapters=[39], lexical_check=True)
        self.assertEqual(rep.findings_of("base_difference_lexical"), [])

    def test_bridge_state_is_what_build_or_load_did(self):
        """K4 3.a: the bridge's state is Bridge.cache_status, not the cache file's mtime: a cache that cannot be
        read is rebuilt, and when the new one cannot be written (simulated PermissionError) the old file keeps its
        bytes and mtime while the state says 'built'; then 'built' (written) and 'loaded'."""
        from studio.trilingual import bridge as B
        cache = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "bridge.json.gz"
        cache.write_bytes(b"not a bridge cache")
        before = (cache.read_bytes(), cache.stat().st_mtime_ns)

        def ctx():
            return E.EnglishCheckContext(exports_root=self.root / "exports", pack_dir=self.root / "pack",
                                         bridge_cache=cache)
        with mock.patch.object(B, "write_cache_bytes", side_effect=PermissionError("sharing violation (simulated)")):
            failed = ctx()
            self.assertEqual((failed.bridge_status["status"], failed.bridge.cache_status),
                             ("built", B.CACHE_BUILT_NOT_SAVED))
        self.assertEqual((cache.read_bytes(), cache.stat().st_mtime_ns), before)
        for want, status in (("built", B.CACHE_BUILT), ("loaded", B.CACHE_LOADED)):
            c = ctx()
            self.assertEqual((c.bridge_status["status"], c.bridge.cache_status, c.bridge_status["cache"]),
                             (want, status, cache.name))
        self.assertEqual(failed.bridge_report, c.bridge_report)            # cache state never reaches the report

    def test_a_bridge_cache_is_reused_whatever_languages_the_pack_had_loaded(self):
        """r9 (E3): the context loads its pack with Greek only (Hebrew when the bridge is needed, Latin inside
        Bridge.build), so with a pack that has all three streams the rights its pack recorded at reuse time named
        fewer streams than the cache and the bridge was rebuilt and rewritten on every run.  Now: built, then
        loaded with the file untouched; a cache written from a pack that loaded all three (the CLI's) is reused as
        it is."""
        from studio.trilingual import bridge as B
        root = Path(tempfile.mkdtemp(dir=_SANDBOX))
        a = lambda v: refs.encode_anchor("psalms", 39, v)  # noqa: E731
        fx.write_pack(root / "pack", {
            "greek": ([[1, "grc", "σῶμα", "G4983", 1, "N", "body", "", 1, 1, "sōma"]], {1: [a(7)]}),
            "hebrew": ([[1, "heb", "אֹזֶן", "H241", 1, "N", "ear", "", 1, 1, "ozen"]], {1: [a(7)]}),
            "latin": ([[1, "lat", "corpus", "L1", 1, "N", "body", "", 1, 1, "corpus"]], {1: [a(7)]})}, with_lex=False)

        def ctx(cache):
            return E.EnglishCheckContext(exports_root=self.root / "exports", pack_dir=root / "pack", bridge_cache=cache)
        cache = root / "english" / "bridge.json.gz"
        cli = root / "cli" / "bridge.json.gz"
        first = ctx(cache)
        self.assertEqual((first.bridge_status["status"], first.bridge.cache_status), ("built", B.CACHE_BUILT))
        self.assertEqual(B.Bridge.build_or_load(pack.ConcordancePack(root / "pack"), cli).cache_status, B.CACHE_BUILT)
        for path in (cache, cli):
            before = (path.read_bytes(), path.stat().st_mtime_ns)
            with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
                again = ctx(path)
                self.assertEqual((again.bridge_status["status"], again.bridge.cache_status),
                                 ("loaded", B.CACHE_LOADED), path.parent.name)
            self.assertEqual((path.read_bytes(), path.stat().st_mtime_ns), before, path.parent.name)
        self.assertEqual(first.bridge_report, again.bridge_report)

    def test_no_hebrew_evidence_without_a_bridge_partner(self):
        ctx = E.EnglishCheckContext(exports_root=self.root / "exports", pack_dir=self.root / "pack",
                                    bridge=_FakeBridge({2: {5}, 3: {12}}))
        rep = E.check_book(ctx, "psalms", E.parse_txt(self.english(), "psalms"), chapters=[39], lexical_check=True)
        self.assertEqual(rep.findings_of("base_difference_lexical"), [])


class ApparatusFunctionWordTests(unittest.TestCase):
    """r9 (E1, E2) through check_book: the apparatus units of Mark 1:2 ('om.' / 'ἔμπροσθέν σου', the TR / Byzantine
    addition), Mark 1:10 ('ἐκ' / 'ἀπὸ') and Joel 4:17 ('ἐν' / 'om.') stay translation impacts with their witnesses,
    as at 2bebbc3 (owner decision pending); an unaccented copy of the adopted function word ('εισ' for 'εἰς') adds
    no difference, and an unaccented εις facing nothing is undetermined, never glossed 'one'.  The units sit in a
    synthetic Hebrews 10:5 (the fixture books); the witnesses are the fixture's."""

    @classmethod
    def setUpClass(cls):
        root = Path(tempfile.mkdtemp(dir=_SANDBOX))
        verses = [v for c, v in refs.saints_verses("hebrews", 10)]
        plain = "λόγος ἀγαθός."
        rows = {v: fx.verse_row(v, plain, {SWETE: plain}) for v in verses}
        u = fx.apparatus_unit
        cls.units = [u("om.", [SWETE], [("ἔμπροσθέν σου", [BRENTON, "NA28 (TAGNT)"])]),
                     u("ἐκ", [SWETE], [("ἀπὸ", [BRENTON])]),
                     u("ἐν", [SWETE], [("om.", [BRENTON])]),
                     u("εἰς τὸν οἶκον", [SWETE], [("εισ οικον", [BRENTON])]),
                     u("λόγος", [SWETE], [("λογος εις", [BRENTON])])]
        five = "λόγος ἐκ ἐν εἰς τὸν οἶκον."
        rows[5] = fx.verse_row(5, five, {SWETE: five}, cls.units, apparatus_witnesses=["NA28 (TAGNT)"])
        fx.write_chapter(root / "exports", fx.chapter_payload("greek", "hebrews", 10, rows,
                                                              admitted=fx.OPEN_WITNESSES["greek"],
                                                              apparatus_witnesses=[NA28_WITNESS]))
        h = lambda v: refs.encode_anchor("hebrews", 10, v)  # noqa: E731
        lemmas = [[41, "grc", "ἔμπροσθεν", "G1715", 1, "PREP", "before", "", 1, 1, "emprosthen"],
                  [42, "grc", "ἐκ", "G1537", 1, "PREP", "out of", "", 1, 1, "ek"],
                  [43, "grc", "ἀπό", "G575", 1, "PREP", "from", "", 1, 1, "apo"],
                  [44, "grc", "ἐν", "G1722", 1, "PREP", "in", "", 1, 1, "en"],
                  [45, "grc", "εἷς", "G1520", 1, "ADJ", "one", "", 1, 1, "heis"],
                  [46, "grc", "λόγος", "G3056", 1, "N", "word", "", 1, 1, "logos"],
                  [47, "grc", "οἶκος", "G3624", 1, "N", "house", "", 1, 1, "oikos"]]
        fx.write_pack(root / "pack", {"greek": (lemmas, {46: [h(v) for v in verses], 42: [h(5)], 44: [h(5)],
                                                         47: [h(5)]})}, with_lex=False)
        table = {"ἔμπροσθέν": 41, "ἐκ": 42, "ἀπὸ": 43, "ἐν": 44, "εις": 45, "λόγος": 46, "λογος": 46, "οἶκον": 47,
                 "οικον": 47}
        ctx = E.EnglishCheckContext(exports_root=root / "exports", pack_dir=root / "pack", lemma_resolver=table.get)
        text = HEBREWS_TXT_HEAD + "".join("10:%d A good word.\n" % v for v in verses)
        cls.rep = E.check_book(ctx, "hebrews", E.parse_txt(text, "hebrews"), chapters=[10])

    def by_unit(self, kind):
        return {f.detail["unit_index"]: f for f in self.rep.findings_at(10, 5) if f.kind == kind}

    def test_prepositions_stay_translation_impacts(self):
        impacts = self.by_unit("apparatus_translation_impact")
        self.assertEqual(sorted(impacts), [0, 1, 2])
        d = impacts[0].detail
        self.assertEqual((d["lemma"], d["reading"], d["witnesses"], d["lexical_relation"]),
                         ("om.", "ἔμπροσθέν σου", [BRENTON, "NA28 (TAGNT)"], E.LEXICAL_DIFFERENT))
        self.assertEqual([(i["word"], i["lemma"], i["gloss"]) for i in d["reading_only"]],
                         [("ἔμπροσθέν", "ἔμπροσθεν", "before")])
        self.assertEqual(d["draft_note"], "DRAFT: Some Greek witnesses add ἔμπροσθέν σου [gloss: before] "
                                          "(Sixtine/Brenton, NA28 (TAGNT); apparatus-only: NA28 (TAGNT)).")
        self.assertEqual(([i["lemma"] for i in impacts[1].detail["adopted_only"]],
                          [i["lemma"] for i in impacts[1].detail["reading_only"]]), (["ἐκ"], ["ἀπό"]))
        self.assertEqual([i["lemma"] for i in impacts[2].detail["adopted_only"]], ["ἐν"])

    def test_unaccented_copies_and_homograph_letters(self):
        self.assertNotIn(3, {f.detail.get("unit_index") for f in self.rep.findings_at(10, 5)})   # εισ is εἰς
        und = self.by_unit("apparatus_impact_undetermined")
        self.assertEqual(sorted(und), [4])
        d = und[4].detail
        self.assertEqual((d["unresolved_reading"], d["reading_only"][0]["lemma_id"]), (["εις"], None))
        self.assertNotIn("one", d["draft_note"])
        app = self.rep.summary["apparatus"]
        self.assertEqual([app.get(k, 0) for k in ("variants", "content", "function_words", "same_lemmas",
                                                  "translation_impact", "translation_impact_undetermined")],
                         [5, 4, 1, 0, 3, 1])


class LookAlikeLemmaTests(unittest.TestCase):
    """r10 (F1, F2) through check_book with the prefix rule (no lemmatizer): a misspelt or abbreviated function word
    never brings a look-alike's gloss into a DRAFT note, nor a rival flag.  Synthetic Hebrews 10:5 with the
    apparatus shapes of Mark 7:15 ('ἐκεῖνά' -> ἐκεῖσε 'there', a rival flag at r9), Mark 12:19 ('ημειν' ->
    ἡμέρα 'day'), Mark 9:11 ('δεῖ' against an unaccented 'δι'), Mark 6:26 (an unaccented 'δια' added: the
    preposition, a translation impact as at 2bebbc3) and Matt 26:36 ('οὗ' against 'ου'); the English says
    'there' and 'day', so the r9 resolutions would have made rival evidence of them."""

    @classmethod
    def setUpClass(cls):
        root = Path(tempfile.mkdtemp(dir=_SANDBOX))
        verses = [v for c, v in refs.saints_verses("hebrews", 10)]
        plain = "λόγος."
        rows = {v: fx.verse_row(v, plain, {SWETE: plain}) for v in verses}
        u = fx.apparatus_unit
        cls.units = [u("ἀγαθὸς λόγος", [SWETE], [("λόγος ἐκεῖνά", [BRENTON, "NA28 (TAGNT)"])]),
                     u("ἀγαθὸς λόγος", [SWETE], [("λόγος ημειν", [BRENTON, "NA28 (TAGNT)"])]),
                     u("ὅτι δεῖ ἐλθεῖν", [SWETE], [("οτι δι ελθειν", [BRENTON])]),
                     u("om.", [SWETE], [("δια", [BRENTON])]),
                     u("οὗ ἦλθεν", [SWETE], [("ου ηλθεν εκει", [BRENTON])])]
        five = "ἀγαθὸς λόγος ὅτι δεῖ ἐλθεῖν οὗ ἦλθεν."
        rows[5] = fx.verse_row(5, five, {SWETE: five}, cls.units, apparatus_witnesses=["NA28 (TAGNT)"])
        fx.write_chapter(root / "exports", fx.chapter_payload("greek", "hebrews", 10, rows,
                                                              admitted=fx.OPEN_WITNESSES["greek"],
                                                              apparatus_witnesses=[NA28_WITNESS]))
        h = lambda v: refs.encode_anchor("hebrews", 10, v)  # noqa: E731
        lemmas = [[80, "grc", "λόγος", "G3056", 1, "N", "word", "", 1, 1, "logos"],
                  [81, "grc", "ἀγαθός", "G18", 1, "ADJ", "good", "", 1, 1, "agathos"],
                  [82, "grc", "ἐκεῖσε", "G1566", 1, "ADV", "there", "", 1, 1, "ekeise"],
                  [83, "grc", "ἡμέρα", "G2250", 1, "N", "day", "", 1, 1, "hēmera"],
                  [84, "grc", "δεῖ", "G1163", 1, "V", "be necessary", "", 1, 1, "dei"],
                  [85, "grc", "διά", "G1223", 1, "PREP", "through", "", 1, 1, "dia"],
                  [86, "grc", "διάγω", "G1236", 1, "V", "to live", "", 1, 1, "diagō"],
                  [87, "grc", "ἐκεῖ", "G1563", 1, "ADV", "yonder", "", 1, 1, "ekei"]]
        fx.write_pack(root / "pack", {"greek": (lemmas, {80: [h(v) for v in verses], 81: [h(5)], 84: [h(5)],
                                                         86: [h(5)]})}, with_lex=False)
        ctx = E.EnglishCheckContext(exports_root=root / "exports", pack_dir=root / "pack", use_lemmatizer=False)
        text = HEBREWS_TXT_HEAD + "".join("10:%d The word.\n" % v for v in verses if v != 5) + \
            "10:5 The word came there on that day, through it, as it must.\n"
        cls.rep = E.check_book(ctx, "hebrews", E.parse_txt(text, "hebrews"), chapters=[10])

    def by_unit(self, kind):
        return {f.detail["unit_index"]: f for f in self.rep.findings_at(10, 5) if f.kind == kind}

    def test_no_look_alike_gloss_and_no_rival_flag(self):
        self.assertEqual(self.rep.findings_of("english_may_follow_rival_reading"), [])
        notes = " ".join(f.detail.get("draft_note", "") for f in self.rep.findings_at(10, 5))
        for gloss in ("there", "day", "to live"):
            self.assertNotIn("[gloss: %s" % gloss, notes)
        und = self.by_unit("apparatus_translation_impact")
        # ἀγαθός 'good' is adopted-only (resolved); ἐκεῖνά / ημειν are unpaired and unresolved, lemma None
        for ui, word in ((0, "ἐκεῖνά"), (1, "ημειν")):
            d = und[ui].detail
            self.assertEqual((d["lexical_relation"], d["unresolved_reading"],
                              [(i["word"], i["lemma_id"]) for i in d["reading_only"]]),
                             (E.LEXICAL_DIFFERENT, [word], [(word, None)]), ui)

    def test_unaccented_spellings_pair_and_dia_is_the_preposition(self):
        self.assertNotIn(2, {f.detail.get("unit_index") for f in self.rep.findings_at(10, 5)})  # δεῖ / δι: one word
        # οὗ / ου are one word: only the added εκει is a difference
        d = self.by_unit("apparatus_translation_impact")[4].detail
        self.assertEqual(([i["word"] for i in d["adopted_only"]], [(i["word"], i["gloss"]) for i in d["reading_only"]]),
                         ([], [("εκει", "yonder")]))
        d = self.by_unit("apparatus_translation_impact")[3].detail
        self.assertEqual([(i["word"], i["lemma"], i["gloss"]) for i in d["reading_only"]], [("δια", "διά", "through")])
        self.assertEqual(d["draft_note"], "DRAFT: Some Greek witnesses add δια [gloss: through] (Sixtine/Brenton).")


class LocalExportTests(unittest.TestCase):
    """A newer local export holds Greek Daniel 13-14 and 3:67, which the pinned versification lacks: the
    English check (which passes its reader to ``mapping.unmapped_source_verses``) lists them as Greek source
    verses without a Saints verse, ``uncertain_alignment`` / ``not_in_pinned_versification``, never paired with
    a Saints verse by number; the local-mode invariants hold."""

    @classmethod
    def setUpClass(cls):
        from studio.trilingual import mapping
        cls.mapping = mapping
        cls.root = Path(tempfile.mkdtemp(prefix="en_local_", dir=_SANDBOX))
        fx.daniel_13_14_tree(cls.root / "exports", extra_greek_3=[67])
        lemmas = [[1, "grc", "λόγος", "G3056", 1, "N", "word", "", 1, 1, "logos"]]
        fx.write_pack(cls.root / "pack", {"greek": (lemmas, {1: [refs.encode_anchor("daniel", 12, 1)]})},
                      with_lex=False)
        exports.clear_cache()
        cls.ctx = E.EnglishCheckContext(exports_root=cls.root / "exports", pack_dir=cls.root / "pack",
                                        use_lemmatizer=False)

    def test_export_only_greek_verses_are_reported_not_paired(self):
        M = self.mapping
        rep = E.check_book(self.ctx, "daniel", None, chapters=[3, 12, 13, 14], apparatus=False)
        fs = rep.findings_of("studio_greek_source_verse_without_saints_anchor")
        pinned = [f for f in fs if f.reason == M.REASON_NOT_IN_PINNED]
        by_chapter = {}
        for f in pinned:
            self.assertEqual(f.status, refs.STATUS_UNCERTAIN, f)
            self.assertIsNone(f.detail.get("extra_site_anchor"), f)
            self.assertEqual(f.detail.get("source_kind"), M.KIND_NOT_IN_PINNED, f)
            ref, = f.greek_refs
            by_chapter.setdefault(ref[0], []).append(ref[1])
        counts = fx.DANIEL_LOCAL_COUNTS["greek"]
        self.assertEqual(sorted(by_chapter.get(13, [])), list(range(1, counts[13] + 1)))
        self.assertEqual(sorted(by_chapter.get(14, [])), list(range(1, counts[14] + 1)))
        self.assertEqual(by_chapter.get(3), [67])
        for f in pinned:                                   # placed after a Saints verse, never on one
            if f.greek_refs[0][0] in (13, 14):
                self.assertEqual(f.saints, ((12, 13),), f)
                self.assertEqual(f.detail.get("after_saints"), [12, 13], f)
        # without the reader (the pinned versification only) these verses are not known at all
        self.assertFalse([u for u in M.unmapped_source_verses("greek", "daniel")
                          if u.reason == M.REASON_NOT_IN_PINNED])
        self.assertEqual(fx.absolute_path_hits(rep.to_dict(), folders=[self.root, _SANDBOX]), [])

    def test_local_mode_invariants(self):
        summary = fx.local_mode_invariants(self, self.ctx.reader, ["daniel"], chapters={"daniel": [3, 12]})
        self.assertGreater(summary["source_only"][self.mapping.KIND_NOT_IN_PINNED], 0)


class SirachPrologueSplitTests(unittest.TestCase):
    """Saints Sir 1:1 against a fabricated Greek export of source 1:1 (the Prologue followed by 1:1,
    ``mapping.PARTIAL_SOURCES``).  With an exact split the group of Saints 1:1 is compared on the 1:1 part only;
    when the split marker is not found exactly once the Greek is the whole source verse, so no content check is
    computed for that group (no number found in the Prologue -- 'the 38th year' -- is reported against English
    1:1), one ``content_checks_undetermined`` finding says so, and the Prologue finding takes its status / reason
    from ``mapping.source_only_text`` (as compare.py's source-only row).  Verifier finding on the round-3 patch."""

    PROLOGUE = ("Πολλῶν καὶ μεγάλων ἡμῖν διὰ τοῦ νόμου καὶ τῶν προφητῶν δεδομένων· ἐν γὰρ τῷ ὀγδόῳ καὶ τριακοστῷ "
                "ἔτει ἐπὶ τοῦ Εὐεργέτου βασιλέως παραγενηθεὶς εἰς Αἴγυπτον.")
    VERSE = "Πᾶσα σοφία παρὰ Κυρίου, καὶ μετ᾽ αὐτοῦ ἐστιν εἰς τὸν αἰῶνα."

    @classmethod
    def setUpClass(cls):
        from studio import concordance_site
        from studio.trilingual import mapping
        cls.mapping = mapping
        cls.root = Path(tempfile.mkdtemp(prefix="en_sir_", dir=_SANDBOX))
        texts = {"exact": cls.PROLOGUE + " " + cls.VERSE,
                 "not_exact": cls.PROLOGUE + " " + cls.VERSE.replace("Πᾶσα σοφία", "ΠΑΣΑ ΣΟΦΙΑ")}
        assert concordance_site.split_sirach_prologue(texts["exact"], "grc") == (cls.PROLOGUE, cls.VERSE)
        assert concordance_site.split_sirach_prologue(texts["not_exact"], "grc") is None
        for name, text in texts.items():
            rows = {1: fx.verse_row(1, text, {SWETE: text}),
                    2: fx.verse_row(2, "ἄμμον θαλασσῶν τίς ἐξαριθμήσει;", {SWETE: "ἄμμον θαλασσῶν τίς ἐξαριθμήσει;"})}
            fx.write_chapter(cls.root / name, fx.chapter_payload("greek", "sirach", 1, rows,
                                                                 admitted=fx.OPEN_WITNESSES["greek"]))
        lemmas = [[1, "grc", "σοφία", "G4678", 1, "N", "wisdom", "", 1, 1, "sophia"]]
        fx.write_pack(cls.root / "pack", {"greek": (lemmas, {1: [refs.encode_anchor("sirach", 1, 1)]})},
                      with_lex=False)
        exports.clear_cache()
        cls.english = E.parse_txt(
            "SIRACH — BESPOKE SAINTS ENGLISH TRANSLATION\n15 October 2026\n"
            "Rahlfs–Hanhart 2006 remains the user-authorized provisional base.\n\n"
            "SIRACH — TRANSLATOR’S PROLOGUE\n\n"
            "Prologue 1 Since many great things have been given to us; in the thirty-eighth year, under King "
            "Euergetes, I arrived in Egypt.\n\n"
            "SIRACH — CHAPTER 1\n\n"
            "1:1 All wisdom is from the Lord and is with Him for ever.\n"
            "1:2 Who can count the sand of the seas?\n", "sirach", source="synthetic")
        cls.reps = {name: E.check_book(E.EnglishCheckContext(exports_root=cls.root / name, pack_dir=cls.root / "pack",
                                                             use_lemmatizer=False),
                                       "sirach", cls.english, chapters=[1])
                    for name in texts}

    def _at_1_1(self, rep, kind):
        return [f for f in rep.findings_of(kind) if (1, 1) in f.saints]

    def test_exact_split_compares_the_1_1_part_only(self):
        M = self.mapping
        rep = self.reps["exact"]
        r = rep.row(1, 1)
        self.assertEqual((r.greek_status, r.greek_reason), (refs.STATUS_ALIGNED, M.REASON_PROLOGUE_SPLIT))
        self.assertEqual(rep.findings_of("content_checks_undetermined"), [])
        self.assertEqual(self._at_1_1(rep, "number_mismatch"), [])
        self.assertEqual(rep.summary["groups_content_undetermined"], 0)
        self.assertEqual(rep.summary["groups_compared"], 2)
        f, = rep.findings_of("studio_greek_source_verse_without_saints_anchor")
        self.assertEqual((f.greek_refs, f.status, f.reason, f.detail["source_kind"]),
                         (((1, 1),), refs.STATUS_MISSING_MATERIAL, M.REASON_UNNUMBERED_PROLOGUE, M.KIND_PROLOGUE))
        self.assertTrue(any("split exact" in n for n in f.detail["notes"]), f.detail)

    def test_split_not_exact_leaves_the_group_undetermined(self):
        M = self.mapping
        rep = self.reps["not_exact"]
        r = rep.row(1, 1)
        self.assertEqual((r.greek_status, r.greek_reason), (refs.STATUS_UNCERTAIN, M.REASON_HOLDS_PROLOGUE))
        for kind in ("number_mismatch", "name_unmatched", "bracketed_text", "diapsalma_mismatch",
                     "apparatus_translation_impact", "english_may_follow_rival_reading", "base_difference_lexical"):
            self.assertEqual(self._at_1_1(rep, kind), [], kind)
        u, = rep.findings_of("content_checks_undetermined")
        self.assertEqual((u.saints, u.greek_refs, u.status, u.reason, u.english_labels),
                         (((1, 1),), ((1, 1),), refs.STATUS_UNCERTAIN, "partial_source_split_not_exact", ("1:1",)))
        self.assertIn("not found exactly once", u.detail["note"])
        self.assertEqual(rep.summary["groups_content_undetermined"], 1)
        self.assertEqual(rep.summary["groups_compared"], 1)                       # 1:2 only
        f, = rep.findings_of("studio_greek_source_verse_without_saints_anchor")
        self.assertEqual((f.greek_refs, f.status, f.reason, f.detail["source_kind"]),
                         (((1, 1),), refs.STATUS_UNCERTAIN, M.REASON_HOLDS_PROLOGUE, M.KIND_PROLOGUE))
        # the same status / reason as compare.py's source-only row (mapping.source_only_text)
        uv, = [x for x in M.unmapped_source_verses("greek", "sirach") if x.kind == M.KIND_PROLOGUE]
        look = exports.ExportsReader(self.root / "not_exact").verse("greek", "sirach", 1, 1)
        self.assertEqual(M.source_only_text(uv, look)[1:3], (f.status, f.reason))
        self.assertEqual(fx.absolute_path_hits(rep.to_dict(), folders=[self.root, _SANDBOX]), [])


# ---------------------------------------------------------------------------------------------------
# real data
# ---------------------------------------------------------------------------------------------------

_EN_DIR = os.environ.get(E.ENV_ENGLISH_DIR, "").strip()
_EN_JSON_DIR = os.environ.get("CTS_TRILINGUAL_ENGLISH_JSON_DIR", "").strip()
_REAL_EXPORTS = exports.default_exports_root()
_HAVE_GREEK = (_REAL_EXPORTS / exports.EXPORT_DIRS["greek"]).is_dir()
_REAL_PACK = pack.default_pack_dir()
_HAVE_PACK = (_REAL_PACK / pack.pack_file("greek")).is_file()


def _have(book: str, directory: str = _EN_DIR, prefer: str = "txt") -> bool:
    return bool(directory) and Path(directory).is_dir() and E.find_english_file(directory, book, prefer) is not None


def _cache_dir() -> Path:
    env = os.environ.get("CTS_TRILINGUAL_TEST_CACHE")
    if env:
        p = Path(env).resolve()
        if ROOT not in p.parents and p != ROOT:
            p.mkdir(parents=True, exist_ok=True)
            return p
    return Path(tempfile.mkdtemp(prefix="real_cache_", dir=_SANDBOX))


@unittest.skipUnless(_EN_DIR and Path(_EN_DIR).is_dir(), "CTS_TRILINGUAL_ENGLISH_DIR not set")
@unittest.skipUnless(_HAVE_GREEK and _HAVE_PACK, "committed Greek exports / pack not found")
class RealDataTests(unittest.TestCase):
    """The pinned Saints English samples against the exports and pack (``CTS_TRILINGUAL_EXPORTS_ROOT`` / the
    committed ones).  Facts measured on the public snapshot (GitHub main 8cba0d5: which Greek verse an export
    lacks, apparatus numbers, rival-reading counts, lemmatizer results) are asserted after
    ``fx.require_public_snapshot`` (inside a ``public snapshot`` subTest where the rest of a test still runs);
    the English-side facts and ``test_local_mode_invariants`` run on any exports."""

    @classmethod
    def setUpClass(cls):
        cache = _cache_dir()
        cls.ctx = E.EnglishCheckContext(lemmatizer_cache=cache / "lemmatizer-greek-english.json.gz",
                                        bridge_cache=cache / "bridge.json.gz")

    def public_snapshot(self, what, pack_too=True):
        return fx.require_public_snapshot(self, exports=True, pack=pack_too, what=what)

    def load(self, book):
        if not _have(book):
            self.skipTest("%s not under %s" % (book, _EN_DIR))
        return E.load_english(_EN_DIR, book)

    def test_psalms_9_10(self):
        ps = self.load("psalms")
        self.assertEqual(ps.stated_base["id"], E.BASE_RAHLFS)
        p9 = [u for u in ps.verses if u.anchors and u.anchors[0][0] == 9]
        p10 = [u for u in ps.verses if u.anchors and u.anchors[0][0] == 10]
        self.assertEqual(p9[0].label, "9:1")
        self.assertTrue(p9[0].text.startswith("For the end"))           # 9:1 is the superscription
        self.assertEqual([u.label for u in p10], ["10:%d" % v for v in range(1, 8)])   # Ps 10 has 7 verses
        self.assertTrue(p10[0].text.startswith("For the end. A psalm of David."))
        self.assertEqual(len(p9), len(refs.saints_verses("psalms", 9)))
        rep = E.check_book(self.ctx, "psalms", ps, chapters=[9, 10])
        self.assertEqual(rep.findings_of("english_unit_without_saints_anchor"), [])     # English side only
        r = rep.row(9, 1)
        self.assertEqual(r.greek_refs, ((9, 1),))
        self.assertEqual(rep.base_difference["critical_text_base_id"], "studio_greek_ot_swete")
        self.assertEqual(rep.summary["saints_verses_checked"], len(p9) + len(p10))
        with self.subTest("public snapshot"):
            self.public_snapshot("the Studio Greek of every Saints verse of Ps 9-10", pack_too=False)
            for kind in ("english_without_studio_greek", "studio_greek_without_english"):
                self.assertEqual(rep.findings_of(kind), [], kind)
            self.assertEqual(r.greek_status, "aligned")

    def test_sirach_1_1_after_the_prologue(self):
        """Saints Sir 1:1 has its Studio Greek (source 1:1 after the Prologue, mapping.PARTIAL_SOURCES): never
        'english_without_studio_greek'; the Prologue part is the Greek source verse without a Saints anchor."""
        si = self.load("sirach")
        rep = E.check_book(self.ctx, "sirach", si, chapters=[1])
        r = rep.row(1, 1)
        self.assertEqual(r.greek_refs, ((1, 1),))
        self.assertEqual((r.mapping_status, r.mapping_reason), (refs.STATUS_UNCERTAIN, "source_verse_holds_prologue"))
        self.assertNotIn(((1, 1),), [f.saints for f in rep.findings_of("english_without_studio_greek")])
        f, = rep.findings_of("studio_greek_source_verse_without_saints_anchor")
        self.assertEqual((f.greek_refs, f.status, f.reason, f.detail["source_kind"]),
                         (((1, 1),), refs.STATUS_MISSING_MATERIAL, "unnumbered_prologue", "prologue"))
        self.assertTrue(rep.findings_of("english_unit_without_saints_anchor"))        # the English Prologue
        with self.subTest("public snapshot"):
            self.public_snapshot("the Studio Greek Sir 1:1 splits exactly at the 1:1 opening", pack_too=False)
            self.assertEqual((r.greek_status, r.greek_reason), (refs.STATUS_ALIGNED, "prologue_split_exact"))

    def test_daniel(self):
        da = self.load("daniel")
        self.assertEqual(da.stated_base["id"], E.BASE_OG_DANIEL)
        sub = [u for u in da.verses if u.label == "4:17a"]
        self.assertEqual(len(sub), 1)
        self.assertEqual(sub[0].anchors, ((4, 17),))
        outside = [u for u in da.verses if u.mapping.reason == "outside_saints_numbering"]
        self.assertTrue(outside and all(u.section in (E.SECTION_SUSANNA, E.SECTION_BEL) for u in outside))
        rep = E.check_book(self.ctx, "daniel", da, chapters=[4, 5, 6])
        bd = rep.base_difference
        self.assertEqual((bd["kind"], bd["english_base_id"], bd["critical_text_base_id"]),
                         ("base_difference", E.BASE_OG_DANIEL, "studio_greek_theodotion_daniel"))
        self.assertIn("OG-Daniel", bd["english_base_witness_sigla"])
        for f in rep.findings:
            self.assertEqual(f.base_difference["english_base_id"], E.BASE_OG_DANIEL)
        self.assertIn(((4, 17),), [f.saints for f in rep.findings_of("english_label_folded")])
        self.assertTrue(any(f.saints == ((5, 26), (5, 27), (5, 28)) for f in
                            rep.findings_of("english_unit_spans_several_saints_verses")))
        with self.subTest("public snapshot"):
            self.public_snapshot("the Daniel 4-6 apparatus numbers, absent Greek verse and rival readings")
            nm = [f for f in rep.findings_at(4, 4) if f.kind == "number_mismatch"]
            self.assertTrue(nm and 18 in [x["value"] for x in nm[0].detail["found_in_apparatus"]])
            self.assertIn(((6, 16),), [f.saints for f in rep.findings_of("english_without_studio_greek")])
            rivals = rep.findings_of("english_may_follow_rival_reading")
            self.assertTrue(rivals)
            self.assertGreater(sum(f.detail["english_base_witness_reads"] for f in rivals), len(rivals) // 2)

    def test_jeremiah(self):
        je = self.load("jeremiah")
        dual = {u.label: u for u in je.verses if u.mapping.alt_refs}
        self.assertEqual(dual["25:13; 32:13"].anchors, ((25, 13),))
        self.assertEqual(dual["25:14;25:20"].anchors, ((25, 14),))
        j33 = [u for u in je.verses if u.anchors and u.anchors[0][0] == 33]
        self.assertEqual(len(j33), len(refs.saints_verses("jeremiah", 33)))
        self.assertFalse(any(u.label in ("33:25", "33:26") for u in je.verses))   # Jer 33:14-26 MT has no LXX
        rep = E.check_book(self.ctx, "jeremiah", je, chapters=[25, 32, 33])
        kept = rep.findings_of("english_second_numbering_kept")
        self.assertEqual(sorted(f.detail["alt_refs"] for f in kept), [["25:20"], ["32:13"]])
        self.assertEqual(rep.findings_of("english_unit_without_saints_anchor"), [])

    def test_hebrews_10_5(self):
        he = self.load("hebrews")
        self.assertEqual(he.stated_base["id"], E.BASE_NA28)
        u = [x for x in he.verses if x.label == "10:5"][0]
        self.assertIn("body", u.text)
        rep = E.check_book(self.ctx, "hebrews", he, chapters=[10])
        r = rep.row(10, 5)
        self.assertEqual(r.greek_refs, ((10, 5),))
        bd = rep.base_difference
        self.assertEqual((bd["english_base_id"], bd["critical_text_base_id"]), (E.BASE_NA28, "studio_greek_nt"))
        g = self.ctx.greek
        soma = next(l for l in g.lemmas.values() if l.lemma == "σῶμα")
        self.assertTrue(E.gloss_hits(soma.gloss, E.english_stems(u.text)))
        with self.subTest("public snapshot"):
            self.public_snapshot("the Greek and the findings of Heb 10:5")
            self.assertEqual(r.greek_status, "aligned")
            lk = self.ctx.reader.verse("greek", "hebrews", 10, 5)
            self.assertIn("σῶμα", lk.text)
            self.assertEqual([f for f in rep.findings_at(10, 5) if f.kind in
                              ("english_may_follow_rival_reading", "number_mismatch")], [])

    def test_statistical_resolver_by_default(self):
        da = self.load("daniel")
        rep = E.check_book(self.ctx, "daniel", da, chapters=[4])
        res = rep.summary["resolver"]
        self.assertIn(self.ctx.lemmatizer_status["status"], ("built", "loaded"))
        self.assertEqual(res["lemmatizer"]["status"], E.STATUS_USED)       # no cache state in the report
        self.assertEqual(res["prefix_fallback"], "unseen")
        # what the lemmatizer learns depends on the exports and pack: measured on the public snapshot
        self.public_snapshot("the lemmatizer's resolution of Daniel 4 and of four Greek forms")
        wm = res["words_by_method"]
        self.assertGreater(wm.get("adopted:" + E.METHOD_STATISTICAL, 0), wm.get("adopted:" + E.METHOD_UNRESOLVED, 0))
        # augmented / suppletive forms: the prefix rule leaves them unresolved or picks a wrong lemma
        plain = E.EnglishCheckContext(self.ctx.reader, self.ctx.pack, use_lemmatizer=False)
        lemma = lambda r: (self.ctx.greek.lemmas[r[0]].lemma if r[0] is not None else None, r[1])  # noqa: E731
        self.assertEqual(lemma(self.ctx.resolve_with_method("ἦλθεν")), ("ἔρχομαι", E.METHOD_STATISTICAL))
        self.assertEqual(lemma(plain.resolve_with_method("ἦλθεν")), (None, E.METHOD_UNRESOLVED))
        self.assertEqual(lemma(self.ctx.resolve_with_method("ἔλαβεν")), ("λαμβάνω", E.METHOD_STATISTICAL))
        self.assertEqual(lemma(plain.resolve_with_method("ἔλαβεν")), ("ἐλαία", E.METHOD_PREFIX))

    def test_psalms_39_7_lexical(self):
        ps = self.load("psalms")
        # one finding with these Hebrew refs: measured on the public snapshot (statistical bridge of its pack)
        fx.require_public_snapshot(self, exports=True, pack=True, what="the Ps 39:7 lexical finding")
        self.assertEqual(E.check_book(self.ctx, "psalms", ps, chapters=[39]).findings_of("base_difference_lexical"),
                         [])                                              # off by default
        rep = E.check_book(self.ctx, "psalms", ps, chapters=[39], lexical_check=True)
        fs = [f for f in rep.findings_at(39, 7) if f.kind == "base_difference_lexical"]
        self.assertEqual(len(fs), 1)
        d = fs[0].detail
        self.assertEqual((d["hebrew_status"], d["hebrew_refs"]), ("used", [[40, 7]]))
        item = [i for i in d["items"] if i["english_word"] == "ears"]
        self.assertEqual(len(item), 1)
        m = [x for x in item[0]["matches"] if x["lemma"] == "οὖς"]
        self.assertEqual(len(m), 1)
        self.assertIn("אֹזֶן", [e.get("hebrew_lemma") for e in m[0]["evidence"]])
        self.assertIn("σῶμα", self.ctx.reader.verse("greek", "psalms", 39, 7).text)

    def test_local_mode_invariants(self):
        """Any exports: the mapping / text invariants (``fx.local_mode_invariants``) on the books checked here,
        and the English check's own contract: every finding has a status of the vocabulary and a reason, a
        Greek source verse without a Saints verse is never paired by number (one beyond the pinned
        versification is ``uncertain_alignment`` / ``not_in_pinned_versification``), no absolute path."""
        from studio.trilingual import mapping
        fx.local_mode_invariants(self, self.ctx.reader, ["psalms", "daniel", "hebrews"],
                                 chapters={"psalms": [9, 10, 39], "daniel": [3, 4, 12], "hebrews": [10]})
        checked = 0
        for slug, chapters in (("daniel", None), ("psalms", [9, 10, 39]), ("hebrews", [10])):
            if not _have(slug):
                continue
            rep = E.check_book(self.ctx, slug, self.load(slug), chapters=chapters, apparatus=False)
            for f in rep.findings:
                self.assertIn(f.status, refs.STATUSES + (refs.PRESENT,), (slug, f.kind))
                self.assertTrue(f.reason, (slug, f.kind))
            for f in rep.findings_of("studio_greek_source_verse_without_saints_anchor"):
                self.assertEqual(len(f.greek_refs), 1, f)
                if f.reason == mapping.REASON_NOT_IN_PINNED:
                    self.assertEqual(f.status, refs.STATUS_UNCERTAIN, f)
                    self.assertIsNone(f.detail.get("extra_site_anchor"), f)
            self.assertEqual(fx.absolute_path_hits(rep.to_dict(), folders=[ROOT, Path.home(), _cache_dir()]), [],
                             slug)
            checked += 1
        if not checked:
            self.skipTest("none of Daniel, Psalms, Hebrews under %s" % _EN_DIR)

    def test_open_output_has_no_english_words(self):
        checked = 0
        for slug, chapters in (("daniel", [3, 4, 5]), ("psalms", [39]), ("hebrews", [10]), ("esther", None)):
            if not _have(slug):
                continue
            eb = E.load_english(_EN_DIR, slug, owner_declares_open=False)
            src = E.find_english_file(_EN_DIR, slug, "txt").read_text(encoding="utf-8")
            rep = E.check_book(self.ctx, slug, eb, chapters=chapters, lexical_check=True)
            twin = E.check_book(self.ctx, slug, english_free(eb), chapters=chapters, lexical_check=True)
            d = rep.to_dict(include_text=True)
            self.assertEqual(d["english_fragments"], "withheld")
            self.assertEqual(english_leaks(d, src, eb, [twin]), [], slug)
            self.assertNotIn(_EN_DIR, json.dumps(d, ensure_ascii=False))
            self.assertTrue(english_leaks(rep.to_dict(redact_english=False), src, eb, [twin]), slug)   # sensitive
            checked += 1
        self.assertGreater(checked, 0)

    def test_pinned_and_counts_on_every_sample(self):
        seen = 0
        for b in refs.books():
            if not _have(b.slug):
                continue
            eb = E.load_english(_EN_DIR, b.slug)
            seen += 1
            self.assertTrue(eb.pinned_match, b.slug)
            self.assertEqual(eb.problems, (), b.slug)
            self.assertEqual(eb.distribution, E.DISTRIBUTION_LOCAL if not os.environ.get(E.ENV_ENGLISH_OPEN)
                             else eb.distribution)
            rep = E.check_book(self.ctx, b.slug, eb, apparatus=False)
            s = rep.summary
            self.assertEqual(s["saints_verses_checked"], len(refs.saints_verses(b.slug)))
            self.assertEqual(s["saints_verses_with_english"], s["saints_verses_checked"])
        self.assertGreater(seen, 0)


@unittest.skipUnless(_EN_JSON_DIR and Path(_EN_JSON_DIR).is_dir(), "CTS_TRILINGUAL_ENGLISH_JSON_DIR not set")
class RealJsonTests(unittest.TestCase):
    def test_verses_json_parses_and_matches_pin(self):
        seen = 0
        for b in refs.books():
            if not _have(b.slug, _EN_JSON_DIR, "json"):
                continue
            eb = E.load_english(_EN_JSON_DIR, b.slug, prefer="json")
            seen += 1
            self.assertEqual(eb.source_format, "verses_json")
            self.assertTrue(eb.pinned_match, b.slug)
            self.assertTrue(eb.verses, b.slug)
            self.assertEqual(eb.problems, (), b.slug)
        self.assertGreater(seen, 0)

    @unittest.skipUnless(_EN_DIR and Path(_EN_DIR).is_dir(), "CTS_TRILINGUAL_ENGLISH_DIR not set")
    def test_txt_and_json_agree(self):
        compared = 0
        for slug in ("daniel", "psalms", "jeremiah", "sirach", "mark", "genesis"):
            if not (_have(slug) and _have(slug, _EN_JSON_DIR, "json")):
                continue
            t = E.load_english(_EN_DIR, slug, prefer="txt")
            j = E.load_english(_EN_JSON_DIR, slug, prefer="json")
            self.assertEqual([(u.label, u.anchors) for u in t.verses], [(u.label, u.anchors) for u in j.verses], slug)
            self.assertEqual((t.stated_base or {}).get("id"), (j.stated_base or {}).get("id"), slug)
            compared += 1
        if not compared:
            self.skipTest("no book in both directories")


def setUpModule() -> None:
    os.makedirs(_SANDBOX, exist_ok=True)      # again when a run that mixes modules comes back to this one


def tearDownModule() -> None:
    shutil.rmtree(_SANDBOX, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
