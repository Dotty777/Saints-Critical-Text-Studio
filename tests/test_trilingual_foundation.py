"""Tests for the foundation of the trilingual comparison layer (studio/trilingual: refs, exports, pack,
mapping).

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported (AGENTS.md invariant 1).  Three groups:

* synthetic: chapter exports and Concordance packs built by ``tests/trilingual_fixtures.py`` in temporary
  folders (layout, padding, missing_data vs missing_material, the open-licence gate, the varint decoder);
* mapping: ``studio.trilingual.mapping`` against the real ``studio.lexica.versification`` tables (code, no
  data files): Psalms 9/10 with their superscriptions, Daniel (Old Greek vs Theodotion, the Greek additions
  of chapter 3), Jeremiah 33:14-26, Tobit, Hebrews 10:5-7, the second-opinion hook;
* real data: the committed chapter exports and Concordance pack of this checkout (skipped when absent;
  ``CTS_TRILINGUAL_EXPORTS_ROOT`` / ``CTS_TRILINGUAL_PACK_DIR`` point them elsewhere).  An optional parity
  test runs the repository's own ``saints-concordance-decoder.js`` under Node when ``node`` is on PATH.

Run:  python3 -B -m unittest tests.test_trilingual_foundation -v
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest
from pathlib import Path
from unittest import mock

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_tests_")
os.environ["CTS_DATA_DIR"] = os.path.join(_SANDBOX, "data")
os.environ["CTS_OUTPUT_ROOT"] = os.path.join(_SANDBOX, "out")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import trilingual_fixtures as fx  # noqa: E402

from studio import catalog  # noqa: E402
from studio.exporter import KNOWN_TIER5_SIGLA  # noqa: E402
from studio.lexica import versification as vf  # noqa: E402
from studio.trilingual import (  # noqa: E402
    PRESENT,
    STATUS_ALIGNED,
    STATUS_MISSING_DATA,
    STATUS_MISSING_MATERIAL,
    STATUS_UNCERTAIN,
    STATUSES,
)
from studio.trilingual import exports, mapping, pack, refs  # noqa: E402


def _consonants(text: str) -> str:
    """Hebrew letters only (points and accents removed), for stable assertions on MT text."""
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if "א" <= ch <= "ת")


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _tree_snapshot(root: Path) -> dict:
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob("*")) if p.is_file()}


class _TempDirCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="trilingual_", dir=_SANDBOX))
        exports.clear_cache()

    def tearDown(self) -> None:
        exports.clear_cache()
        shutil.rmtree(self.tmp, ignore_errors=True)


# =====================================================================================================
# refs
# =====================================================================================================

class RefsTests(unittest.TestCase):
    def test_book_table_from_catalog(self):
        books = refs.books()
        self.assertEqual(len(books), 70)
        self.assertEqual([b.order for b in books], list(range(1, 71)))
        ps = refs.book("psalms")
        self.assertEqual((ps.order, ps.title, ps.testament, ps.usfm, ps.chapters), (21, "Psalms", "OT", "PSA", 151))
        self.assertEqual(ps.languages(), ("greek", "hebrew", "latin"))
        self.assertEqual(refs.book("hebrews").languages(), ("greek", "latin"))
        self.assertFalse(refs.book("sirach").hebrew)
        self.assertFalse(refs.book("1-maccabees").has("heb"))
        self.assertEqual(refs.book("daniel").native_chapters("latin"), 14)
        for b in books:
            spec = catalog.BOOKS_BY_SLUG[b.slug]
            self.assertEqual((b.order, b.title, b.testament, b.division, b.folder_name),
                             (spec.order, spec.title, spec.testament, spec.division, spec.folder_name))

    def test_aliases_and_canon(self):
        self.assertEqual(refs.book("PSA").slug, "psalms")
        self.assertEqual(refs.book("1 Kingdoms").slug, "1-samuel")
        self.assertEqual(refs.book("3 Kingdoms").slug, "1-kings")
        self.assertEqual(refs.book("Song of Songs").slug, "song-of-songs")
        self.assertEqual(refs.book(62).slug, "hebrews")
        with self.assertRaises(KeyError):
            refs.book("tobit")
        self.assertFalse(refs.is_canon_book("tobit"))
        self.assertFalse(refs.is_canon_book("judith"))

    def test_catalogue_flags_agree_with_versification_inventories(self):
        self.assertEqual(refs.availability_problems(), [])

    def test_anchor_round_trip(self):
        a = refs.encode_anchor("psalms", 9, 22)
        self.assertEqual(a, 210090220)
        self.assertEqual(refs.decode_anchor(a), (21, 9, 22, 0))
        self.assertEqual(refs.anchor_ref(a), ("psalms", 9, 22))
        self.assertEqual(refs.encode_anchor(31, 4, 6, refs.EXTRA_SITE_SUBVERSE), 310040069)
        self.assertEqual(refs.decode_anchor(310040069).subverse, 9)
        self.assertEqual(refs.decode_anchor(310040069).slug, "daniel")
        for bad in ((21, 1000, 1), (21, 1, 1000), (0, 1, 1)):
            with self.assertRaises(ValueError):
                refs.encode_anchor(*bad)
        with self.assertRaises(ValueError):
            refs.encode_anchor("psalms", 1, 1, 10)
        with self.assertRaises(ValueError):
            refs.decode_anchor(12345)

    def test_parse_and_format(self):
        self.assertEqual(refs.parse_ref("psalms 9:22"), ("psalms", 9, 22))
        self.assertEqual(refs.parse_ref("Psalms 9:22"), ("psalms", 9, 22))
        self.assertEqual(refs.parse_ref("PSA 9.22"), ("psalms", 9, 22))
        self.assertEqual(refs.parse_ref("1 Samuel (1 Kingdoms) 17:4"), ("1-samuel", 17, 4))
        with self.assertRaises(ValueError):
            refs.parse_ref("daniel 4:37c")
        with self.assertRaises(KeyError):
            refs.parse_ref("tobit 1:1")
        self.assertEqual(refs.format_ref("psalms", 9, 22), "psalms 9:22")
        self.assertEqual(refs.format_ref("psalms", 9, 22, "title"), "Psalms 9:22")
        self.assertEqual(refs.format_ref("psalms", 9, 22, "usfm"), "PSA 9:22")
        self.assertEqual(refs.format_source_ref("heb", "psalms", (10, 1)), "hebrew psalms 10:1")
        self.assertEqual(refs.parse_cv("10:1"), (10, 1))
        self.assertEqual(refs.cv((10, 1)), "10:1")

    def test_language_vocabulary(self):
        self.assertEqual(refs.norm_lang("grc"), "greek")
        self.assertEqual(refs.norm_lang("HEB"), "hebrew")
        self.assertEqual(refs.pack_code("latin"), "lat")
        with self.assertRaises(ValueError):
            refs.norm_lang("syriac")
        self.assertEqual(set(STATUSES), {"aligned", "missing_material", "missing_data", "uncertain_alignment"})

    def test_cross_check_pack_books(self):
        good = [[b.order, b.slug, b.usfm, b.title] for b in refs.books()]
        self.assertEqual(refs.cross_check_pack_books(good), [])
        bad = [list(r) for r in good[:-1]]
        bad[20][3] = "Psalter"
        problems = refs.cross_check_pack_books(bad + [[99, "tobit", "TOB", "Tobit"]])
        self.assertTrue(any("Psalter" in p for p in problems))
        self.assertTrue(any("tobit" in p for p in problems))
        self.assertTrue(any("revelation" in p for p in problems))

    def test_fixture_tables_match_catalog_and_inventories(self):
        for slug, (order, folder, division, usfm, title) in fx.FIXTURE_BOOKS.items():
            spec = catalog.BOOKS_BY_SLUG[slug]
            self.assertEqual((order, folder, division, usfm, title),
                             (spec.order, spec.folder_name, spec.division, spec.usfm_code, spec.title))
        for lang, chapters in fx.PSALMS_9_11_COUNTS.items():
            for ch, n in chapters.items():
                self.assertEqual(max(vf.inventory(lang)["psalms"][ch]), n, (lang, ch))
                self.assertEqual(len(vf.inventory(lang)["psalms"][ch]), n, (lang, ch))


# =====================================================================================================
# pack decoder (synthetic)
# =====================================================================================================

class PackDecoderTests(_TempDirCase):
    def test_known_byte_vectors(self):
        # 5 = 0x05; 300 = 0xAC 0x02 (low 7 bits first, high bit = continue); running sum of deltas.
        self.assertEqual(pack.decode_varints("BQ=="), [5])
        self.assertEqual(pack.decode_varints("rAI="), [300])
        self.assertEqual(pack.decode_varints("BawC"), [5, 305])
        self.assertEqual(pack.decode_varints(""), [])
        self.assertEqual(pack.decode_varints(None), [])
        self.assertEqual(pack.decode_varints("BawC\n"), [5, 305])       # atob ignores whitespace
        self.assertEqual(pack.decode_varints("rAI"), [300])             # ... and missing padding
        self.assertEqual(pack.decode_varints("BYA="), [5])              # unfinished last varint dropped
        with self.assertRaises(ValueError):
            pack.decode_varints("!!!!")

    def test_round_trip_with_independent_encoder(self):
        anchors = [fx.anchor(21, 9, 22), fx.anchor(21, 9, 23), fx.anchor(62, 10, 5), fx.anchor(70, 22, 21)]
        b64 = fx.leb128_b64(anchors)
        self.assertEqual(pack.decode_varints(b64), anchors)
        self.assertEqual(pack.encode_varints(anchors), b64)
        big = [1, 2 ** 35, 2 ** 35 + 1]
        self.assertEqual(pack.decode_varints(fx.leb128_b64(big)), big)
        with self.assertRaises(ValueError):
            pack.encode_varints([5, 3])

    def _write_three(self, **kw):
        a1, a2, a3 = fx.anchor(21, 39, 7), fx.anchor(62, 10, 5), fx.anchor(21, 39, 8)
        packs = {
            "greek": (fx.synthetic_lemmas("grc"), {1: [a1, a2], 2: [a1], 3: [a1, a2, a3]}),
            "hebrew": (fx.synthetic_lemmas("heb"), {1: [a3], 2: [a1], 3: [a1, a3]}),
            "latin": (fx.synthetic_lemmas("lat"), {1: [a2], 2: [a1], 3: [a1]}),
        }
        return fx.write_pack(self.tmp / "pack", packs, **kw), (a1, a2, a3)

    def test_synthetic_pack(self):
        pdir, (a1, a2, a3) = self._write_three()
        p = pack.ConcordancePack(pdir)
        self.assertEqual(sorted(p.present_languages), ["greek", "hebrew", "latin"])
        g = p["grc"]
        self.assertEqual(g.status, PRESENT)
        lem = g.lemma("grc:K1")
        self.assertEqual((lem.id, lem.lemma, lem.gloss, lem.pos, lem.content, lem.verse_count, lem.translit),
                         (1, "grc-body", "body", "N", True, 2, "body"))
        self.assertIs(g.lemma(1), lem)
        self.assertIs(g.lemma("1"), lem)
        self.assertIsNone(g.lemma("nope"))
        self.assertEqual(g.lemma_anchors(1), (a1, a2))
        self.assertEqual(g.lemma_refs(1), [("psalms", 39, 7), ("hebrews", 10, 5)])
        self.assertEqual(g.verse_lemmas("psalms", 39, 7), frozenset({1, 2, 3}))
        self.assertEqual(p.verse_lemmas("hebrew", "psalms", 39, 8), frozenset({1, 3}))
        self.assertEqual(p.verse_lemmas("latin", "genesis", 1, 1), frozenset())
        self.assertEqual(g.root(1).label, "root")
        self.assertEqual(g.measured()["lemma_verse_pairs"], 6)
        report = p.verify_against_manifest()
        self.assertTrue(all(report[l]["all_match"] for l in ("greek", "hebrew", "latin")), report)
        self.assertTrue(any("revelation" in x for x in report["greek"]["books_problems"]))  # fixture has 7 books

    def test_manifest_mismatch_is_reported(self):
        pdir, _ = self._write_three(manifest={"schema": "x", "measured": {"grc": {"lemmas": 3, "roots": 1,
                                                                                  "lemma_verse_pairs": 999}}})
        report = pack.ConcordancePack(pdir).verify_against_manifest()
        self.assertFalse(report["greek"]["all_match"])
        self.assertEqual(report["greek"]["counts"]["lemma_verse_pairs"], {"manifest": 999, "decoded": 6, "match": False})
        self.assertFalse(report["hebrew"]["all_match"])   # no manifest numbers -> not "matched"

    def test_absent_pack_is_missing_data(self):
        p = pack.ConcordancePack(self.tmp / "nowhere")
        self.assertEqual(p.present_languages, [])
        self.assertIsNone(p.manifest)
        for lang in ("greek", "hebrew", "latin"):
            self.assertEqual(p.status(lang), (STATUS_MISSING_DATA, "pack_file_absent"))
            self.assertEqual(p.verse_lemmas(lang, "psalms", 39, 7), frozenset())
            self.assertEqual(p[lang].lemma_anchors(1), ())
        self.assertEqual(p.verify_against_manifest()["greek"]["status"], STATUS_MISSING_DATA)

    def test_lex_only_pack(self):
        pdir, _ = self._write_three(main=False)
        g = pack.ConcordancePack(pdir)["greek"]
        self.assertEqual(g.status, PRESENT)
        self.assertEqual((g.postings_status, g.postings_reason), (STATUS_MISSING_DATA, "postings_file_absent"))
        self.assertEqual(g.lemma("grc:K2").gloss, "ear")
        self.assertEqual(g.lemma_anchors(2), ())

    def test_wrong_schema_rejected(self):
        bad = fx.pack_payload("grc", fx.synthetic_lemmas("grc"), {1: [5]})
        bad["schema"] = "saints-concordance-pack/v2"
        fx.write_gz_json(self.tmp / "p" / "saints-concordance-grc.json.gz", bad)
        with self.assertRaises(ValueError):
            pack.ConcordancePack(self.tmp / "p", langs=("greek",))

    def test_env_override(self):
        pdir, _ = self._write_three()
        with mock.patch.dict(os.environ, {pack.ENV_PACK_DIR: str(pdir)}):
            self.assertEqual(pack.default_pack_dir(), pdir)
            self.assertEqual(pack.ConcordancePack().pack_dir, pdir)


# =====================================================================================================
# chapter exports (synthetic)
# =====================================================================================================

class ExportsSyntheticTests(_TempDirCase):
    def test_layout_padding_and_states(self):
        root = fx.psalms_9_10_tree(self.tmp / "ex", skip=[("hebrew", 10, 5)], omit_chapters=[("latin", 11)])
        fx.write_chapter(root, fx.chapter_payload("greek", "psalms", 100, {1: "grc psalms 100:1"}))
        fx.write_chapter(root, fx.chapter_payload("greek", "psalms", 101, {1: "grc psalms 101:1"}), pad=2)
        rd = exports.ExportsReader(root)
        files = rd.chapter_files("greek", "psalms")
        self.assertEqual(sorted(files), [9, 10, 11, 100, 101])
        self.assertTrue(files[100].name.endswith("_100_Critical_Text.json"))
        self.assertEqual(rd.verse("greek", "psalms", 100, 1).text, "grc psalms 100:1")
        self.assertEqual(rd.verse("greek", "psalms", 101, 1).status, PRESENT)
        self.assertEqual(rd.books_available("hebrew"), ["psalms"])

        hit = rd.verse("hebrew", "psalms", 10, 1)
        self.assertEqual((hit.status, hit.reason, hit.text), (PRESENT, "ok", "heb psalms 10:1"))
        self.assertTrue(hit.path.startswith("Saints-Hebrew-Critical-Text/03_Wisdom/21_Psalms/"))
        gap = rd.verse("hebrew", "psalms", 10, 5)
        self.assertEqual((gap.status, gap.reason), (STATUS_MISSING_MATERIAL, "verse_absent_in_export"))
        no_file = rd.verse("latin", "psalms", 11, 1)
        self.assertEqual((no_file.status, no_file.reason), (STATUS_MISSING_DATA, "export_chapter_absent"))
        no_book = rd.chapter("hebrew", "hebrews", 10)
        self.assertEqual((no_book.status, no_book.reason), (STATUS_MISSING_DATA, "language_lacks_book"))
        tobit = rd.chapter("hebrew", "tobit", 1)
        self.assertEqual((tobit.status, tobit.reason), (STATUS_MISSING_DATA, "book_not_in_studio"))
        empty = exports.ExportsReader(self.tmp / "empty").chapter("greek", "psalms", 9)
        self.assertEqual((empty.status, empty.reason), (STATUS_MISSING_DATA, "export_root_absent"))
        self.assertEqual([l.text for l in rd.verses("latin", "psalms", [(10, 2), (10, 1)])],
                         ["lat psalms 10:2", "lat psalms 10:1"])

    def test_file_checks(self):
        root = self.tmp / "ex"
        wrong = fx.chapter_payload("greek", "psalms", 12, {1: "x"})
        wrong["book_slug"] = "proverbs"                       # a Proverbs file filed as Psalms 12
        wp = fx.chapter_path(root, "greek", "psalms", 12)
        wp.parent.mkdir(parents=True, exist_ok=True)
        wp.write_text(json.dumps(wrong), encoding="utf-8")
        p = fx.chapter_path(root, "greek", "psalms", 13)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("{not json", encoding="utf-8")
        dup = fx.chapter_payload("greek", "psalms", 14, {1: "first"})
        dup["verses"].append(fx.verse_row(1, "second"))
        dup["verses"].append({"critical_text": "no number"})
        fx.write_chapter(root, dup)
        fx.write_chapter(root, fx.chapter_payload("greek", "psalms", 15, {1: "catalogue folder"}))
        stray = root / fx.EXPORT_DIRS["greek"] / "99_Old" / "21_Psalms_old" / "21_Psalms_15_Critical_Text.json"
        stray.parent.mkdir(parents=True)
        stray.write_text(json.dumps(fx.chapter_payload("greek", "psalms", 15, {1: "stray copy"})), encoding="utf-8")
        rd = exports.ExportsReader(root)
        ch15 = rd.chapter("greek", "psalms", 15)
        self.assertEqual(ch15.verses[1].critical_text, "catalogue folder")
        self.assertTrue(any("21_Psalms_old" in p for p in ch15.problems), ch15.problems)
        self.assertEqual(rd.chapter("greek", "psalms", 12).reason, "export_file_mismatch")
        self.assertEqual(rd.chapter("greek", "psalms", 13).reason, "export_unreadable")
        ch14 = rd.chapter("greek", "psalms", 14)
        self.assertEqual(ch14.verses[1].critical_text, "first")
        self.assertEqual(len(ch14.problems), 2, ch14.problems)

    def test_records_fields_brackets_and_immutability(self):
        root = self.tmp / "ex"
        fx.write_chapter(root, fx.gate_chapter_payload())
        rd = exports.ExportsReader(root, open_only=False)
        ch = rd.chapter("greek", "psalms", 39)
        v8 = ch.verses[8]
        self.assertTrue(v8.bracketed and v8.has_bracketed_text and v8.needs_review)
        self.assertEqual(v8.confidence, 0.5)
        self.assertFalse(ch.verses[7].bracketed)
        self.assertEqual(ch.meta["edition"], "Synthetic greek fixture")
        self.assertIs(rd.chapter("greek", "psalms", 39), ch)          # LRU cache
        with self.assertRaises(TypeError):
            ch.verses[7].witness_readings["X"] = "y"                     # frozen mapping
        with self.assertRaises(TypeError):
            ch.verses[7].apparatus[0]["note"] = "y"
        json.dumps(ch.verses[7].to_dict(), ensure_ascii=False)             # JSON-ready copy
        json.dumps(rd.verse("greek", "psalms", 39, 7).to_dict(), ensure_ascii=False)

    def test_open_gate_strips_every_local_only_siglum(self):
        root = self.tmp / "ex"
        fx.write_chapter(root, fx.gate_chapter_payload())
        before = _tree_snapshot(root)
        ch = exports.ExportsReader(root, open_only=True).chapter("greek", "psalms", 39)
        self.assertEqual(ch.status, PRESENT)
        dumped = json.dumps({
            "verses": [v.to_dict() for v in ch.verses.values()],
            "licences": exports.chapter_licence_summary(ch),
            "notes": list(ch.versification_notes), "meta": exports.thaw(ch.meta), "problems": list(ch.problems),
        }, ensure_ascii=False)
        for sig in fx.LOCAL_ONLY_SIGLA:
            self.assertNotIn(sig, dumped, sig)
        for sig in KNOWN_TIER5_SIGLA:
            self.assertNotIn(sig, dumped, sig)
        self.assertNotIn("tier five words", dumped)
        self.assertNotIn("septem", dumped)                     # a variant only Tier 5 reads disappears
        v7 = ch.verses[7]
        self.assertEqual(set(v7.witness_readings), {"Swete-Amicarelli", "Sixtine/Brenton"})
        self.assertEqual(len(v7.apparatus), 2)
        self.assertEqual(list(v7.apparatus[0]["variants"][0]["witnesses"]), ["LXX-Orthodox (Οʹ)"])
        self.assertEqual(v7.apparatus[0]["note"], "")          # it named the NC witness
        self.assertEqual(list(v7.apparatus[1]["variants"][0]["witnesses"]), [fx.GROUP_LABEL])  # label kept
        self.assertEqual(v7.rationale, "")
        self.assertEqual([a["note"] for a in v7.analysis], ["open note"])
        self.assertEqual(v7.apparatus_witnesses, ("LXX-Orthodox (Οʹ)",))
        self.assertEqual(v7.absent_witnesses, ())
        self.assertEqual(ch.versification_notes, ("Swete-Amicarelli: 39:8 kept",))
        self.assertEqual([w.siglum for w in ch.apparatus_witnesses], ["LXX-Orthodox (Οʹ)"])
        self.assertTrue(all(w.distribution == "open" for w in ch.admitted_witnesses + ch.apparatus_witnesses))
        self.assertEqual(ch.verses[8].rationale, "Printed inside brackets.")
        self.assertEqual(_tree_snapshot(root), before)        # read-only

    def test_full_mode_keeps_and_labels_local_witnesses(self):
        root = self.tmp / "ex"
        fx.write_chapter(root, fx.gate_chapter_payload())
        ch = exports.ExportsReader(root, open_only=False).chapter("greek", "psalms", 39)
        v7 = ch.verses[7]
        self.assertIn(fx.TIER5_SIGLUM, v7.witness_readings)
        self.assertEqual(len(v7.apparatus), 3)
        dist = {w.siglum: w.distribution for w in ch.apparatus_witnesses}
        self.assertEqual(dist, {"LXX-Orthodox (Οʹ)": "open", fx.TIER5_SIGLUM: "local_only", fx.NC_SIGLUM: "local_only",
                                fx.ND_SIGLUM: "local_only", fx.NOLICENCE_SIGLUM: "local_only"})
        self.assertEqual(ch.witness(fx.NOLICENCE_SIGLUM).licence, "unknown")
        self.assertEqual(ch.undescribed_sigla, (fx.UNDESCRIBED_SIGLUM,))
        self.assertEqual(len(ch.versification_notes), 2)

    def test_local_only_path(self):
        root = self.tmp / "05_Tier5_Quarantined_copy"
        fx.write_chapter(root, fx.chapter_payload("latin", "psalms", 9, {1: "lat psalms 9:1"}))
        ch = exports.ExportsReader(root, open_only=True).chapter("latin", "psalms", 9)
        self.assertEqual((ch.status, ch.reason), (STATUS_MISSING_DATA, "local_only_source_excluded"))
        full = exports.ExportsReader(root, open_only=False).chapter("latin", "psalms", 9)
        self.assertEqual(full.status, PRESENT)
        self.assertTrue(all(w.distribution == "local_only" for w in full.admitted_witnesses))

    def test_classify_distribution(self):
        c = exports.classify_distribution
        self.assertEqual(c("Public Domain"), "open")
        self.assertEqual(c("CC BY-SA 4.0 (Digital Latin Library transcription)"), "open")
        self.assertEqual(c("GPL-3.0"), "open")
        self.assertEqual(c("Public Domain / Unlicense"), "open")
        self.assertEqual(c("CC BY-NC-SA 4.0"), "local_only")
        self.assertEqual(c("CC BY-ND 4.0"), "local_only")
        self.assertEqual(c(""), "local_only")
        self.assertEqual(c("see website"), "local_only")
        self.assertEqual(c("CC BY 4.0", tier=5), "local_only")
        self.assertEqual(c("CC BY 4.0", siglum="Rahlfs (1935)"), "local_only")
        self.assertEqual(c("CC BY 4.0", path="x/witness-cache/.local-nc-only/a.json"), "local_only")
        self.assertTrue(exports.path_is_local_only("Saints-Hebrew-Critical-Text/05_Tier5_Quarantined_Syriac_Peshitta_NC/x"))

    def test_env_root_override(self):
        root = fx.psalms_9_10_tree(self.tmp / "ex")
        with mock.patch.dict(os.environ, {exports.ENV_EXPORTS_ROOT: str(root)}):
            self.assertEqual(exports.default_exports_root(), root)
            self.assertEqual(exports.ExportsReader().verse("latin", "psalms", 10, 2).text, "lat psalms 10:2")


# =====================================================================================================
# mapping (real versification tables; synthetic texts)
# =====================================================================================================

class MappingTests(_TempDirCase):
    def _assert(self, m, refs_, card, status, reason):
        self.assertEqual((m.refs, m.cardinality, m.status, m.reason), (tuple(refs_), card, status, reason), m.notes)

    def test_psalms_9_10_with_superscriptions(self):
        r = mapping.saints_row("psalms", 9, 1)
        for lang in ("greek", "hebrew", "latin"):           # all three number the title as verse 1
            self._assert(r[lang], [(9, 1)], "1", STATUS_ALIGNED, mapping.REASON_ONE_TO_ONE)
        r = mapping.saints_row("psalms", 9, 22)
        self._assert(r["hebrew"], [(10, 1)], "1", STATUS_ALIGNED, mapping.REASON_ONE_TO_ONE)
        self._assert(r["greek"], [(9, 22)], "1", STATUS_ALIGNED, mapping.REASON_ONE_TO_ONE)
        self._assert(r["latin"], [(9, 22)], "1", STATUS_ALIGNED, mapping.REASON_ONE_TO_ONE)
        r = mapping.saints_row("psalms", 10, 1)
        self._assert(r["latin"], [(10, 1), (10, 2)], "many", STATUS_ALIGNED, mapping.REASON_WHOLE_VERSES)
        self.assertEqual(dict(r["latin"].shared), {})
        self._assert(r["greek"], [(10, 1)], "1", STATUS_ALIGNED, mapping.REASON_ONE_TO_ONE)
        self._assert(r["hebrew"], [(11, 1)], "1", STATUS_ALIGNED, mapping.REASON_ONE_TO_ONE)
        self.assertEqual(r.anchor, refs.encode_anchor("psalms", 10, 1))
        self.assertEqual(mapping.saints_row("psalms", 9, 39)["hebrew"].refs, ((10, 18),))
        json.dumps(r.to_dict())

    def test_psalms_texts_come_from_the_right_source_verses(self):
        root = fx.psalms_9_10_tree(self.tmp / "ex")
        rd = exports.ExportsReader(root)
        t = mapping.row_texts(mapping.saints_row("psalms", 9, 22), rd)
        self.assertEqual(t["hebrew"].texts, [((10, 1), "heb psalms 10:1")])
        self.assertEqual(t["greek"].texts, [((9, 22), "grc psalms 9:22")])
        t = mapping.row_texts(mapping.saints_row("psalms", 10, 1), rd)
        self.assertEqual(t["latin"].texts, [((10, 1), "lat psalms 10:1"), ((10, 2), "lat psalms 10:2")])
        self.assertEqual(t["latin"].status, STATUS_ALIGNED)
        self.assertEqual(t["hebrew"].texts, [((11, 1), "heb psalms 11:1")])
        t = mapping.row_texts(mapping.saints_row("psalms", 9, 1), rd)
        self.assertEqual({l: x.texts for l, x in t.items()},
                         {"greek": [((9, 1), "grc psalms 9:1")], "hebrew": [((9, 1), "heb psalms 9:1")],
                          "latin": [((9, 1), "lat psalms 9:1")]})

    def test_export_gaps_refine_status(self):
        root = fx.psalms_9_10_tree(self.tmp / "ex", skip=[("hebrew", 10, 1), ("latin", 10, 2)],
                                   omit_chapters=[("hebrew", 11)])
        rd = exports.ExportsReader(root)
        t = mapping.row_texts(mapping.saints_row("psalms", 9, 22), rd)
        self.assertEqual((t["hebrew"].status, t["hebrew"].reason), (STATUS_MISSING_MATERIAL, "verse_absent_in_export"))
        t = mapping.row_texts(mapping.saints_row("psalms", 10, 1), rd)
        self.assertEqual((t["hebrew"].status, t["hebrew"].reason), (STATUS_MISSING_DATA, "export_chapter_absent"))
        self.assertEqual((t["latin"].status, t["latin"].reason), (STATUS_UNCERTAIN, mapping.REASON_EXPORT_PARTIAL))
        self.assertEqual(t["latin"].texts, [((10, 1), "lat psalms 10:1")])

    def test_daniel_additions_are_missing_material_in_the_mt(self):
        # The Studio Greek (Theodotion, Swete) pairs crosswise at 54/55, 58/59 and 77/78 and lacks the site's
        # 3:67-70 (versification _SITE_RULES); the Vulgate numbers the additions like the site.
        swapped = {54: 55, 55: 54, 58: 59, 59: 58, 77: 78, 78: 77}
        for v in range(24, 91):
            r = mapping.saints_row("daniel", 3, v)
            self._assert(r["hebrew"], [], "0", STATUS_MISSING_MATERIAL, mapping.REASON_NO_COUNTERPART)
            self.assertNotEqual(r["hebrew"].status, STATUS_MISSING_DATA)
            self.assertEqual(r["latin"].refs, ((3, v),))
            if 67 <= v <= 70:
                self._assert(r["greek"], [], "0", STATUS_MISSING_MATERIAL, mapping.REASON_NO_COUNTERPART)
            else:
                self.assertEqual(r["greek"].refs, ((3, swapped.get(v, v)),), v)
        self.assertEqual(mapping.saints_row("daniel", 3, 91)["hebrew"].refs, ((3, 24),))
        self.assertEqual(mapping.saints_row("daniel", 3, 97)["hebrew"].refs, ((3, 30),))

    def test_daniel_old_greek_vs_theodotion(self):
        r = mapping.saints_row("daniel", 4, 4)                # same-number pairing by Rahlfs' numbers
        self._assert(r["greek"], [(4, 4)], "1", STATUS_ALIGNED, mapping.REASON_ONE_TO_ONE)
        self.assertEqual((r["hebrew"].refs, r["latin"].refs), (((4, 1),), ((4, 1),)))
        self.assertTrue(any("Theodotion" in n for n in r["greek"].notes))
        r = mapping.saints_row("daniel", 4, 37)               # Theodotion 4:1-3 = Old Greek 4:37c
        self._assert(r["greek"], [(4, 1), (4, 2), (4, 3), (4, 37)], "many", STATUS_ALIGNED, mapping.REASON_WHOLE_VERSES)
        self.assertEqual(r["hebrew"].refs, ((3, 31), (3, 32), (3, 33), (4, 34)))
        self.assertEqual(mapping.saints_row("daniel", 5, 17)["greek"].refs, ((5, 17), (5, 25)))  # the inscription
        for v in (1, 2, 3, 6, 7, 8, 9, 35):                   # not Saints.Bible verses
            with self.assertRaises(KeyError):
                mapping.saints_row("daniel", 4, v)
        r = mapping.saints_row("daniel", 6, 16)               # Old Greek only: no counterpart anywhere
        for lang in ("greek", "hebrew", "latin"):
            self.assertEqual(r[lang].status, STATUS_MISSING_MATERIAL)
        only = mapping.unmapped_source_verses("greek", "daniel")
        self.assertEqual([u.ref for u in only],
                         [(4, 6), (4, 7), (4, 8), (4, 9), (4, 35), (5, 14), (5, 15), (5, 18), (5, 19), (5, 20),
                          (5, 21), (5, 22), (5, 24), (6, 16)])
        self.assertTrue(all(u.kind == "source_only" and u.status == STATUS_MISSING_MATERIAL for u in only))
        placed = {u.ref: u.after_saints for u in only}
        self.assertEqual(placed[(4, 6)], (4, 5))
        self.assertEqual(placed[(4, 35)], (4, 34))
        self.assertEqual(placed[(6, 16)], (6, 15))
        self.assertEqual(only[0].after_source, (4, 5))
        self.assertEqual(only[0].extra_site_anchor, (4, 6))

    def test_jeremiah_33_14_26_mt_only(self):
        only = [u for u in mapping.unmapped_source_verses("hebrew", "jeremiah") if u.ref[0] == 33]
        self.assertEqual([u.ref for u in only], [(33, v) for v in range(14, 27)])
        after = tuple(vf.to_saints("hebrew", "jeremiah", 33, 13)[0])
        self.assertEqual(after, (40, 13))
        self.assertTrue(all(u.after_saints == after and u.after_source == (33, 13) for u in only))
        self.assertTrue(all(u.reason == mapping.REASON_NO_SAINTS_COUNTERPART for u in only))

    def test_books_a_language_does_not_have(self):
        self.assertEqual(mapping.language_book_status("hebrew", "tobit"),
                         (STATUS_MISSING_DATA, mapping.REASON_BOOK_NOT_IN_STUDIO))
        self.assertEqual(mapping.language_book_status("greek", "tobit")[0], STATUS_MISSING_DATA)
        with self.assertRaises(KeyError):
            mapping.saints_row("tobit", 1, 1)
        self.assertEqual(mapping.language_book_status("hebrew", "sirach"),
                         (STATUS_MISSING_DATA, mapping.REASON_LANGUAGE_LACKS_BOOK))
        self.assertEqual(mapping.language_book_status("greek", "sirach"), (PRESENT, "ok"))
        self.assertEqual(mapping.unmapped_source_verses("hebrew", "sirach"), [])
        for v in (5, 6, 7):                                   # no Hebrew NT
            r = mapping.saints_row("hebrews", 10, v)
            self._assert(r["hebrew"], [], "0", STATUS_MISSING_DATA, mapping.REASON_LANGUAGE_LACKS_BOOK)
            self._assert(r["greek"], [(10, v)], "1", STATUS_ALIGNED, mapping.REASON_ONE_TO_ONE)
            self._assert(r["latin"], [(10, v)], "1", STATUS_ALIGNED, mapping.REASON_ONE_TO_ONE)
            self.assertIsNone(r["hebrew"].opinions[mapping.PRIMARY_OPINION])
        self.assertEqual(mapping.saints_row("1-maccabees", 1, 1)["hebrew"].status, STATUS_MISSING_DATA)

    def test_shared_source_verse_is_uncertain(self):
        # Studio Greek Gen 47:4 maps onto Saints 47:5 (most of it) and 47:4.
        r4 = mapping.saints_row("genesis", 47, 4)["greek"]
        self._assert(r4, [(47, 4)], "1", STATUS_UNCERTAIN, mapping.REASON_SHARED)
        self.assertEqual(dict(r4.shared), {(47, 4): ((47, 5), (47, 4))})
        self.assertFalse(r4.is_primary((47, 4)))
        r5 = mapping.saints_row("genesis", 47, 5)["greek"]
        self.assertEqual(r5.cardinality, "many")
        self.assertEqual(r5.status, STATUS_UNCERTAIN)
        self.assertTrue(r5.is_primary((47, 4)))
        self.assertTrue(any("split point is not recorded" in n for n in r5.notes))
        shared_json = r5.to_dict()["shared"]
        self.assertEqual(shared_json, [{"ref": [47, 4], "targets": [[47, 5], [47, 4]], "primary": True}])

    def test_reviewed_shared_table(self):
        for (lang, book, c, v) in mapping.REVIEWED_SHARED:   # drift guard: every entry is still shared
            self.assertGreater(len(vf.to_saints(lang, book, c, v)), 1, (lang, book, c, v))
        for v in (26, 27):
            m = mapping.saints_row("sirach", 41, v)["latin"]
            self._assert(m, [(42, 1)], "1", STATUS_ALIGNED, mapping.REASON_SHARED_REVIEWED)
            self.assertTrue(any(n.startswith("reviewed division:") for n in m.notes))
        m = mapping.saints_row("sirach", 41, 26, reviewed={})["latin"]
        self.assertEqual(m.status, STATUS_UNCERTAIN)

    def test_second_opinion_hook(self):
        disagree = {("hebrew", "psalms", 9, 22): [(9, 22)]}
        m = mapping.saints_row("psalms", 9, 22, opinions={"tvtms": disagree})["hebrew"]
        self.assertEqual((m.status, m.reason), (STATUS_UNCERTAIN, mapping.REASON_SOURCES_DISAGREE))
        self.assertEqual(m.refs, ((10, 1),))
        self.assertEqual(dict(m.opinions), {"versification": ((10, 1),), "tvtms": ((9, 22),)})
        agree = mapping.saints_row("psalms", 9, 22, opinions={"tvtms": lambda l, b, c, v: [(10, 1)] if l == "hebrew" else None})
        self.assertEqual(agree["hebrew"].status, STATUS_ALIGNED)
        self.assertEqual(agree["hebrew"].opinions["tvtms"], ((10, 1),))
        self.assertIsNone(agree["greek"].opinions["tvtms"])
        self.assertEqual(agree["greek"].status, STATUS_ALIGNED)
        # an opinion that finds a counterpart the Studio lacks makes a missing_material verse uncertain
        mm = mapping.saints_row("daniel", 3, 24, opinions={"tvtms": {("hebrew", "daniel", 3, 24): [(3, 23)]}})["hebrew"]
        self.assertEqual((mm.status, mm.reason, mm.refs), (STATUS_UNCERTAIN, mapping.REASON_SOURCES_DISAGREE, ()))
        # no data stays no data
        nd = mapping.saints_row("hebrews", 10, 5, opinions={"tvtms": {("hebrew", "hebrews", 10, 5): [(40, 7)]}})["hebrew"]
        self.assertEqual(nd.status, STATUS_MISSING_DATA)
        self.assertTrue(any("tvtms" in n for n in nd.notes))
        with self.assertRaises(ValueError):
            mapping.saints_row("psalms", 9, 22, opinions={mapping.PRIMARY_OPINION: {}})

    def test_rows_are_consistent_and_partition_every_source_verse(self):
        """Over all 70 books: statuses and cardinalities follow the rules, and each source verse of each
        language is either a ref of some Saints row or listed by unmapped_source_verses (never both)."""
        seen = {lang: set() for lang in ("greek", "hebrew", "latin")}
        for row in mapping.iter_rows():
            for lang, m in row.langs.items():
                self.assertIn(m.status, STATUSES)
                self.assertEqual(m.cardinality, {0: "0", 1: "1"}.get(len(m.refs), "many"))
                self.assertTrue(set(m.shared) <= set(m.refs))
                for r, targets in m.shared.items():
                    self.assertGreater(len(targets), 1)
                    self.assertIn(row.ref, targets)
                if m.status == STATUS_MISSING_DATA:
                    self.assertFalse(mapping.language_has_book(lang, row.book))
                if not m.refs and mapping.language_has_book(lang, row.book):
                    self.assertEqual(m.status, STATUS_MISSING_MATERIAL)
                seen[lang].update((row.book,) + r for r in m.refs)
        for lang in seen:
            listed = set()
            for b in refs.books():
                for u in mapping.unmapped_source_verses(lang, b.slug):
                    listed.add((b.slug,) + u.ref)
            inv = {(b, c, v) for b, chs in vf.inventory(lang).items() for c, vs in chs.items() for v in vs}
            self.assertEqual(seen[lang] & listed, set(), lang)
            self.assertEqual(seen[lang] | listed, inv, lang)


# =====================================================================================================
# real data: committed exports and Concordance pack
# =====================================================================================================

_REAL_EXPORTS = exports.default_exports_root()
_HAVE_EXPORTS = all((_REAL_EXPORTS / d).is_dir() for d in exports.EXPORT_DIRS.values())
_REAL_PACK = pack.default_pack_dir()
_HAVE_PACK = all((_REAL_PACK / pack.pack_file(l)).is_file() for l in ("greek", "hebrew", "latin"))


@unittest.skipUnless(_HAVE_EXPORTS, "committed chapter exports not found under %s" % _REAL_EXPORTS)
class RealExportsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rd = exports.ExportsReader(_REAL_EXPORTS)

    def _raw(self, lang, book, ch, v):
        """The verse read straight from the JSON file, independently of the loader."""
        path = self.rd.chapter_files(lang, book)[ch]
        data = json.loads(path.read_text(encoding="utf-8"))
        return next(x["critical_text"] for x in data["verses"] if x["verse"] == v)

    def test_psalm_39_7_and_hebrews_10_5(self):
        t = mapping.row_texts(mapping.saints_row("psalms", 39, 7), self.rd)
        (gref, gtext), = t["greek"].texts
        (lref, ltext), = t["latin"].texts
        (href, htext), = t["hebrew"].texts
        self.assertEqual((gref, lref, href), ((39, 7), (39, 7), (40, 7)))
        self.assertIn(_nfc("σῶμα"), _nfc(gtext))
        self.assertIn("aures autem perfecisti mihi", ltext)
        self.assertIn("אזנים", _consonants(htext))                 # 'ears'
        self.assertEqual(htext, self._raw("hebrew", "psalms", 40, 7))
        t = mapping.row_texts(mapping.saints_row("hebrews", 10, 5), self.rd)
        self.assertIn(_nfc("σῶμα"), _nfc(t["greek"].texts[0][1]))
        self.assertIn("corpus autem aptasti mihi", t["latin"].texts[0][1])
        self.assertEqual((t["hebrew"].status, t["hebrew"].lookups), (STATUS_MISSING_DATA, ()))
        self.assertEqual(self.rd.chapter("hebrew", "hebrews", 10).reason, "language_lacks_book")
        for v in (6, 7):
            self.assertEqual(mapping.row_texts(mapping.saints_row("hebrews", 10, v), self.rd)["greek"].status,
                             STATUS_ALIGNED)

    def test_psalms_9_10_real_texts(self):
        t = mapping.row_texts(mapping.saints_row("psalms", 9, 1), self.rd)
        self.assertIn(_nfc("κρυφίων"), _nfc(t["greek"].texts[0][1]))
        self.assertIn("למנצח", _consonants(t["hebrew"].texts[0][1]))
        self.assertIn("pro occultis", t["latin"].texts[0][1])
        t = mapping.row_texts(mapping.saints_row("psalms", 9, 22), self.rd)
        self.assertEqual(t["hebrew"].texts, [((10, 1), self._raw("hebrew", "psalms", 10, 1))])
        self.assertTrue(_consonants(t["hebrew"].texts[0][1]).startswith("למה"))
        self.assertIn(_nfc("ἀφέστηκας"), _nfc(t["greek"].texts[0][1]))
        self.assertIn("recessisti", t["latin"].texts[0][1])
        t = mapping.row_texts(mapping.saints_row("psalms", 10, 1), self.rd)
        (r1, x1), (r2, x2) = t["latin"].texts
        self.assertEqual((r1, r2), ((10, 1), (10, 2)))
        self.assertEqual(x1, "In finem. Psalmus David.")
        self.assertTrue(x2.startswith("In Domino confido"))
        self.assertEqual(t["hebrew"].texts[0][0], (11, 1))

    def test_daniel_real(self):
        t = mapping.row_texts(mapping.saints_row("daniel", 3, 24), self.rd)
        self.assertEqual((t["hebrew"].status, t["hebrew"].reason), (STATUS_MISSING_MATERIAL, mapping.REASON_NO_COUNTERPART))
        self.assertEqual(self.rd.chapter("hebrew", "daniel", 3).status, PRESENT)   # material, not data
        self.assertIn(_nfc("περιεπάτουν"), _nfc(t["greek"].texts[0][1]))
        self.assertIn("ambulabant", t["latin"].texts[0][1])
        t = mapping.row_texts(mapping.saints_row("daniel", 3, 91), self.rd)
        self.assertEqual(t["hebrew"].texts, [((3, 24), self._raw("hebrew", "daniel", 3, 24))])
        t = mapping.row_texts(mapping.saints_row("daniel", 4, 37), self.rd)
        self.assertEqual([r for r, _ in t["greek"].texts], [(4, 1), (4, 2), (4, 3), (4, 37)])
        self.assertIn(_nfc("Ναβουχοδονοσὸρ"), _nfc(t["greek"].texts[0][1]))
        for u in mapping.unmapped_source_verses("greek", "daniel"):    # Theodotion-only verses have text
            self.assertEqual(self.rd.verse("greek", "daniel", *u.ref).status, PRESENT, u.ref)

    def test_jeremiah_33_14_has_text_but_no_saints_verse(self):
        for u in mapping.unmapped_source_verses("hebrew", "jeremiah"):
            if u.ref[0] == 33:
                self.assertEqual(self.rd.verse("hebrew", "jeremiah", *u.ref).status, PRESENT)

    def test_tobit_absent_everywhere(self):
        for lang in ("greek", "hebrew", "latin"):
            self.assertEqual(self.rd.chapter(lang, "tobit", 1).reason, "book_not_in_studio")
            names = {p.name.lower() for p in self.rd.language_dir(lang).rglob("*")}
            self.assertFalse(any("tobit" in n or "tobias" in n for n in names))

    def test_verse_sets_equal_versification_inventories(self):
        for lang in ("greek", "hebrew", "latin"):
            for book in ("psalms", "daniel", "jeremiah", "sirach", "hebrews", "esther", "joel", "malachi"):
                inv = vf.inventory(lang).get(book, {})
                files = self.rd.chapter_files(lang, book)
                self.assertEqual(sorted(files), sorted(inv), (lang, book))
                for c in files:
                    self.assertEqual(set(self.rd.chapter(lang, book, c).verses), set(inv[c]), (lang, book, c))

    def test_committed_exports_pass_the_gate_unchanged(self):
        for lang, book, ch in (("greek", "psalms", 39), ("greek", "romans", 14), ("greek", "matthew", 1),
                               ("hebrew", "psalms", 40), ("latin", "psalms", 39), ("latin", "romans", 5)):
            open_ = self.rd.chapter(lang, book, ch)
            full = exports.ExportsReader(_REAL_EXPORTS, open_only=False).chapter(lang, book, ch)
            self.assertEqual(open_.status, PRESENT)
            self.assertEqual([v.to_dict() for v in open_.verses.values()],
                             [v.to_dict() for v in full.verses.values()], (lang, book, ch))
            self.assertEqual(full.undescribed_sigla, ())
            dumped = json.dumps([v.to_dict() for v in open_.verses.values()], ensure_ascii=False)
            for sig in KNOWN_TIER5_SIGLA:
                self.assertNotIn('"%s"' % sig, dumped, (lang, book, ch, sig))
        rom = self.rd.chapter("greek", "romans", 14)
        self.assertTrue(rom.verses[24].bracketed)
        self.assertIn("all other witnesses", exports.PSEUDO_SIGLA)
        self.assertIn('"all other witnesses"', json.dumps(rom.verses[24].to_dict(), ensure_ascii=False))

    def test_chapter_witness_licences(self):
        ch = self.rd.chapter("greek", "psalms", 39)
        lxx = ch.witness("LXX-Orthodox (Οʹ)")
        self.assertEqual((lxx.role, lxx.licence, lxx.distribution), ("apparatus", "Public Domain", "open"))
        self.assertEqual(ch.witness("Swete-Amicarelli").licence, "GPL-3.0")
        dan = self.rd.chapter("greek", "daniel", 3)
        self.assertIn("OG-Daniel", [w.siglum for w in dan.apparatus_witnesses])
        self.assertEqual(self.rd.chapter("latin", "psalms", 151).reason, "export_chapter_absent")
        self.assertEqual(self.rd.chapter("greek", "psalms", 151).status, PRESENT)


@unittest.skipUnless(_HAVE_PACK, "Concordance pack not found under %s" % _REAL_PACK)
class RealPackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pack = pack.ConcordancePack(_REAL_PACK)

    def test_decoded_counts_equal_the_manifest(self):
        report = self.pack.verify_against_manifest()
        for lang in ("greek", "hebrew", "latin"):
            self.assertTrue(report[lang]["all_match"], report[lang])
            self.assertEqual(report[lang]["books_problems"], [])
        want = {"heb": 208028, "grc": 353687, "lat": 311390}   # manifest.json on 4 Dec 2026 (8cba0d5)
        if self.pack.manifest and all(self.pack.manifest["measured"][c]["lemma_verse_pairs"] == n for c, n in want.items()):
            for lang, code in (("hebrew", "heb"), ("greek", "grc"), ("latin", "lat")):
                self.assertEqual(self.pack[lang].measured()["lemma_verse_pairs"], want[code])

    def test_lemmas_and_postings(self):
        g, h, l = self.pack["greek"], self.pack["hebrew"], self.pack["latin"]
        soma = g.lemma("G4983")
        self.assertEqual((soma.lemma, soma.gloss), ("σῶμα", "body"))
        self.assertEqual(len(g.lemma_anchors("G4983")), soma.verse_count)
        self.assertIn(soma.id, g.verse_lemmas("psalms", 39, 7))
        self.assertIn(soma.id, g.verse_lemmas("hebrews", 10, 5))
        self.assertIn("auris", {l.lemma(i).lemma for i in l.verse_lemmas("psalms", 39, 7)})
        self.assertIn("אֹזֶן", {h.lemma(i).lemma for i in h.verse_lemmas("psalms", 39, 7)})   # filed under Saints numbering
        self.assertEqual(h.verse_lemmas("hebrews", 10, 5), frozenset())                       # no Hebrew NT
        self.assertEqual({refs.decode_anchor(a).book_order for a in h.inverted()},
                         {b.order for b in refs.books() if b.hebrew})
        for lp in (g, h, l):
            for lid in list(lp.lemmas)[:200]:
                anchors = lp.lemma_anchors(lid)
                self.assertEqual(list(anchors), sorted(set(anchors)))
                self.assertTrue(all(refs.decode_anchor(a).subverse == 0 for a in anchors))

    def test_unmapped_counts_equal_the_pack_coverage(self):
        """The manifest's coverage block counts extra-site verses and skipped duplicates per language;
        unmapped_source_verses must find the same verses."""
        cov = (self.pack.manifest or {}).get("coverage")
        if not cov:
            self.skipTest("manifest has no coverage block")
        for lang in ("greek", "hebrew", "latin"):
            kinds = {"source_only": 0, "duplicate_or_placeholder": 0}
            for b in refs.books():
                for u in mapping.unmapped_source_verses(lang, b.slug):
                    kinds[u.kind] += 1
            self.assertEqual(kinds["source_only"], cov[lang]["extra_site_verses"], lang)
            self.assertEqual(kinds["duplicate_or_placeholder"], cov[lang]["skipped_duplicate_verses"], lang)

    @unittest.skipUnless(shutil.which("node"), "node not on PATH")
    def test_parity_with_the_javascript_decoder(self):
        """Decode every posting list with the repository's saints-concordance-decoder.js under Node and
        compare totals and a checksum with the Python decoder."""
        js = r"""
const fs = require('fs'), zlib = require('zlib'), vm = require('vm'), path = require('path');
const dir = process.argv[1];
const box = { window: {}, atob: (s) => Buffer.from(s, 'base64').toString('latin1') };
vm.runInNewContext(fs.readFileSync(path.join(dir, 'saints-concordance-decoder.js'), 'utf8'), box);
const out = {};
for (const code of ['heb', 'grc', 'lat']) {
  const p = JSON.parse(zlib.gunzipSync(fs.readFileSync(path.join(dir, `saints-concordance-${code}.json.gz`))).toString('utf8'));
  const c = box.window.SaintsConcordance.create(p);
  let pairs = 0, sum = 0n;
  for (const id of Object.keys(p.lemma_postings)) {
    const vs = c.lemmaVerses(Number(id)); pairs += vs.length;
    for (const a of vs) sum += BigInt(a) * BigInt(Number(id));
  }
  out[code] = [pairs, sum.toString()];
}
console.log(JSON.stringify(out));
"""
        if not (_REAL_PACK / "saints-concordance-decoder.js").is_file():
            self.skipTest("decoder JS not in the pack folder")
        proc = subprocess.run(["node", "-e", js, str(_REAL_PACK)], capture_output=True, text=True, timeout=120)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        got = json.loads(proc.stdout)
        for lang, code in (("hebrew", "heb"), ("greek", "grc"), ("latin", "lat")):
            lp = self.pack[lang]
            pairs = total = 0
            for lid in lp.lemmas:
                anchors = lp.lemma_anchors(lid)
                pairs += len(anchors)
                total += sum(a * lid for a in anchors)
            self.assertEqual(got[code], [pairs, str(total)], code)


if __name__ == "__main__":
    unittest.main()
