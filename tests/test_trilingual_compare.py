"""Tests for the non-voting comparison layer of the trilingual Studio: the statistical lemmatizer
(``studio/trilingual/lemmatize.py``), the lemma bridge (``bridge.py``), the hand-keyed Brooke-McLean apparatus
(``keyed_apparatus.py``) and the verse / chapter / book comparison (``compare.py``).

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported (AGENTS.md invariant 1).  Three groups:

* synthetic: a small world (Genesis 1, Psalms 9-11, Jeremiah 33/40, Hebrews 10) of chapter exports and a
  Concordance pack written by ``tests/trilingual_fixtures.py`` into temporary folders.  Every word of Genesis 1
  appears in the verses whose number has a given bit set, so the lemmatizer and the bridge have something to
  learn; single verses carry the differences the comparison must find (a Greek plus, numbers, a name, a long
  verse, a Greek apparatus unit with open, Tier 5 and NonCommercial witnesses, a verse missing from an export);
* the keyed apparatus file (vendored) and its validation;
* real data: the committed chapter exports and Concordance pack of this checkout (skipped when absent).  The
  bridge and the lemmatizer are built once (about a minute) into a temporary folder, or into
  ``CTS_TRILINGUAL_TEST_CACHE`` when that names a folder (never inside the repository).

Run:  python3 -B -m unittest tests.test_trilingual_compare -v
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import shutil
import sys
import tempfile
import unicodedata
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_compare_tests_")
os.environ.setdefault("CTS_DATA_DIR", os.path.join(_SANDBOX, "data"))
os.environ.setdefault("CTS_OUTPUT_ROOT", os.path.join(_SANDBOX, "out"))

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import trilingual_fixtures as fx  # noqa: E402

from studio.exporter import KNOWN_TIER5_SIGLA  # noqa: E402
from studio.trilingual import (  # noqa: E402
    STATUS_ALIGNED,
    STATUS_MISSING_DATA,
    STATUS_MISSING_MATERIAL,
    STATUS_UNCERTAIN,
)
from studio.trilingual import bridge as B  # noqa: E402
from studio.trilingual import compare as C  # noqa: E402
from studio.trilingual import exports, mapping, pack  # noqa: E402
from studio.trilingual import keyed_apparatus as K  # noqa: E402
from studio.trilingual import lemmatize as L  # noqa: E402
from studio.trilingual.versions import registry as R  # noqa: E402


def tearDownModule() -> None:
    # the sandbox holds the Studio folders and, without CTS_TRILINGUAL_TEST_CACHE, the real-data caches (disk)
    shutil.rmtree(_SANDBOX, ignore_errors=True)


def _nfc(s: str) -> str:
    return unicodedata.normalize("NFC", s)


def canonical_cache_json(path) -> bytes:
    """The canonical JSON of a cache file (decompressed when ``.gz``): sorted keys, compact, UTF-8.  Caches are
    compared through this and its sha256, never through gzip bytes (the gzip header differs between zlib builds
    and platforms; Codex QA, fourth batch)."""
    p = Path(path)
    if p.name.endswith(".gz"):
        with gzip.open(p, "rb") as fh:
            obj = json.loads(fh.read().decode("utf-8"))
    else:
        obj = json.loads(p.read_text(encoding="utf-8"))
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def canonical_sha256(path) -> str:
    return hashlib.sha256(canonical_cache_json(path)).hexdigest()


def _consonants(text: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if "א" <= ch <= "ת")


# =====================================================================================================
# the synthetic world
# =====================================================================================================

GEN_ORDER = fx.FIXTURE_BOOKS["genesis"][0]
BITS = 5                                         # bit k of the verse number -> word k is in the verse
G_TOK = ["θεὸς", "γῆ", "οὐρανὸς", "ποιεῖ", "φῶς"]
H_TOK = ["אֱלֹהִים", "אֶרֶץ", "שָׁמַיִם", "עָשָׂה", "אוֹר"]
L_TOK = ["deus", "terra", "caelum", "facit", "lux"]
GLOSSES = ["God", "earth", "heaven", "make", "light"]

#  [id, lang, lemma, key, rootId, pos, gloss, formula, content, verseCount, translit]
G_LEMMAS = [
    [101, "grc", "θεός", "G2316", 1, "N", "God", "", 1, 0, "theos"],
    [102, "grc", "γῆ", "G1093", 1, "N", "earth", "", 1, 0, "ge"],
    [103, "grc", "οὐρανός", "G3772", 1, "N", "heaven", "", 1, 0, "ouranos"],
    [104, "grc", "ποιέω", "G4160", 1, "V", "make", "", 1, 0, "poieo"],
    [105, "grc", "φῶς", "G5457", 1, "N", "light", "", 1, 0, "phos"],
    [106, "grc", "ἑπτά", "G2033", 1, "NUM", "seven", "", 1, 0, "hepta"],
    [107, "grc", "τεσσαράκοντα", "G5062", 1, "NUM", "forty", "", 1, 0, "tessarakonta"],
    [108, "grc", "Ἀβραάμ", "G0011", 1, "PROPN", "Abraham", "", 1, 0, "Abraam"],
    [109, "grc", "τρεῖς", "G5140", 1, "NUM", "three", "", 1, 0, "treis"],
]
H_LEMMAS = [
    [201, "heb", "אֱלֹהִים", "H0430", 1, "N", "God", "", 1, 0, "ʾelohim"],
    [202, "heb", "אֶרֶץ", "H0776", 1, "N", "earth", "", 1, 0, "ʾerets"],
    [203, "heb", "שָׁמַיִם", "H8064", 1, "N", "heaven", "", 1, 0, "shamayim"],
    [204, "heb", "עָשָׂה", "H6213", 1, "V", "make", "", 1, 0, "ʿasah"],
    [205, "heb", "אוֹר", "H0216", 1, "N", "light", "", 1, 0, "ʾor"],
    [206, "heb", "שֶׁבַע", "H7651", 1, "NUM", "seven", "", 1, 0, "shevaʿ"],
    [207, "heb", "אַרְבָּעִים", "H0705", 1, "NUM", "forty", "", 1, 0, "ʾarbaʿim"],
    [208, "heb", "אַבְרָהָם", "H0085", 1, "PROPN", "Abraham", "", 1, 0, "ʾAvraham"],
]
L_LEMMAS = [
    [301, "lat", "deus", "lat:deus", 1, "N", "God", "", 1, 0, ""],
    [302, "lat", "terra", "lat:terra", 1, "N", "earth", "", 1, 0, ""],
    [303, "lat", "caelum", "lat:caelum", 1, "N", "heaven", "", 1, 0, ""],
    [304, "lat", "facio", "lat:facio", 1, "V", "make", "", 1, 0, ""],
    [305, "lat", "lux", "lat:lux", 1, "N", "light", "", 1, 0, ""],
    [306, "lat", "septem", "lat:septem", 1, "NUM", "seven", "", 1, 0, ""],
    [307, "lat", "quadraginta", "lat:quadraginta", 1, "NUM", "forty", "", 1, 0, ""],
    [308, "lat", "Abraham", "lat:Abraham", 1, "PROPN", "Abraham", "", 1, 0, ""],
    [309, "lat", "tres", "lat:tres", 1, "NUM", "three", "", 1, 0, ""],
]

AMBIGUOUS = "κοινὸν"                          # only in verses with both God and earth: two equal candidates
FILLER = ["καὶ"] * 12                           # makes Greek 1:31 an outlier in length
GEN_VERSES = range(1, 32)
SWETE, BRENTON = fx.OPEN_WITNESSES["greek"][0]["siglum"], fx.OPEN_WITNESSES["greek"][1]["siglum"]
APP_SIGLUM = fx.OPEN_APPARATUS_WITNESS["siglum"]


def bits(v: int):
    return [k for k in range(BITS) if (v >> k) & 1]


def gen_texts():
    """{lang: {verse: [tokens]}} and {lang: {lemma id: [verses]}} of Genesis 1 in the synthetic world."""
    toks = {"greek": {}, "hebrew": {}, "latin": {}}
    post = {"greek": {}, "hebrew": {}, "latin": {}}
    base = {"greek": (G_TOK, 101), "hebrew": (H_TOK, 201), "latin": (L_TOK, 301)}
    for v in GEN_VERSES:
        for lang, (words, first) in base.items():
            toks[lang][v] = [words[k] for k in bits(v)]
            for k in bits(v):
                post[lang].setdefault(first + k, []).append(v)
        if v & 3 == 3:
            toks["greek"][v].append(AMBIGUOUS)
    extras = {
        3: {"greek": [("οὐρανὸς", 103)]},                                   # a Greek plus
        7: {"greek": [("ἑπτὰ", 106)], "hebrew": [("שֶׁבַע", 206)], "latin": [("septem", 306)]},
        11: {"greek": [("τεσσαράκοντα", 107)], "hebrew": [("אַרְבָּעִים", 207)], "latin": [("septem", 306)]},
        13: {"greek": [("Ἀβραὰμ", 108)], "hebrew": [("אַבְרָהָם", 208)], "latin": [("Abraham", 308)]},
    }
    for v, by_lang in extras.items():
        for lang, items in by_lang.items():
            for tok, lid in items:
                toks[lang][v].append(tok)
                post[lang].setdefault(lid, []).append(v)
    toks["greek"][31] += FILLER
    return toks, post


def _with_counts(lemmas, post):
    out = []
    for row in lemmas:
        r = list(row)
        r[9] = len(set(post.get(r[0], [])))
        out.append(r)
    return out


def write_world(root: Path) -> dict:
    """Write the synthetic exports and pack under ``root``; return {'exports': path, 'pack': path}."""
    ex = root / "exports"
    toks, post = gen_texts()
    # Genesis 1: Hebrew 1:9 is missing from its export (-> missing_material)
    for lang in ("greek", "hebrew", "latin"):
        verses = {}
        for v in GEN_VERSES:
            if lang == "hebrew" and v == 9:
                continue
            verses[v] = " ".join(toks[lang][v])
        app_w = ()
        if lang == "greek":
            verses[5] = fx.verse_row(
                5, verses[5], {SWETE: verses[5]},
                apparatus=[fx.apparatus_unit("θεὸς", [SWETE, BRENTON],
                                             [("οὐρανὸς", [APP_SIGLUM]), ("γῆ", [fx.TIER5_SIGLUM]),
                                              ("φῶς", [fx.NC_SIGLUM])])],
                apparatus_witnesses=[APP_SIGLUM, fx.TIER5_SIGLUM, fx.NC_SIGLUM])
            app_w = [fx.OPEN_APPARATUS_WITNESS, fx.TIER5_WITNESS, fx.NC_WITNESS]
        fx.write_chapter(ex, fx.chapter_payload(lang, "genesis", 1, verses, apparatus_witnesses=app_w))
    # Psalms 9-11 (placeholders naming their source verse)
    fx.psalms_9_10_tree(ex)
    # Jeremiah: Hebrew 33:1-26 (33:14-26 have no Saints verse)
    fx.write_chapter(ex, fx.chapter_payload("hebrew", "jeremiah", 33,
                                            {v: fx.placeholder("hebrew", "jeremiah", 33, v) for v in range(1, 27)}))
    # Hebrews 10 (Greek with an apparatus unit, Latin); no Hebrew NT
    gverses = {v: fx.placeholder("greek", "hebrews", 10, v) for v in range(1, 40)}
    gverses[5] = fx.verse_row(5, "σῶμα δὲ κατηρτίσω μοι", {SWETE: "σῶμα δὲ κατηρτίσω μοι"},
                              apparatus=[fx.apparatus_unit("σῶμα", [SWETE], [("ὠτία", [BRENTON])])])
    fx.write_chapter(ex, fx.chapter_payload("greek", "hebrews", 10, gverses))
    fx.write_chapter(ex, fx.chapter_payload("latin", "hebrews", 10,
                                            {v: fx.placeholder("latin", "hebrews", 10, v) for v in range(1, 40)}))
    packs = {}
    for lang, lemmas in (("greek", G_LEMMAS), ("hebrew", H_LEMMAS), ("latin", L_LEMMAS)):
        postings = {lid: sorted({fx.anchor(GEN_ORDER, 1, v) for v in vs}) for lid, vs in post[lang].items()}
        packs[lang] = (_with_counts(lemmas, post[lang]), postings)
    pdir = fx.write_pack(root / "pack", packs)
    return {"exports": ex, "pack": pdir}


ONE_BOOK = {name: ["genesis"] for name in B.PAIR_NAMES.values()}


class _World:
    """The synthetic world, built once per process (training and bridge learning are deterministic)."""
    _cache = None

    @classmethod
    def get(cls):
        if cls._cache is None:
            root = Path(tempfile.mkdtemp(prefix="world_", dir=_SANDBOX))
            paths = write_world(root)
            exports.clear_cache()
            reader = exports.ExportsReader(paths["exports"], open_only=True)
            pk = pack.ConcordancePack(paths["pack"])
            lem = L.Lemmatizer.train(reader, pk, books=["genesis"])
            br = B.Bridge.build(pk, books=ONE_BOOK)
            cls._cache = {"root": root, "paths": paths, "reader": reader, "pack": pk, "lemmatizer": lem,
                          "bridge": br}
        return cls._cache


def world_ctx(open_only=True, **kw) -> C.CompareContext:
    w = _World.get()
    reader = exports.ExportsReader(w["paths"]["exports"], open_only=open_only)
    return C.CompareContext(reader, w["pack"], w["bridge"], w["lemmatizer"], open_only=open_only, **kw)


def synthetic_keyed_entry(**over) -> dict:
    e = {
        "id": "synthetic-gen-001-005", "edition": "brooke-mclean", "short_title": "Brooke-McLean", "volume": "I",
        "part": "I", "book": "genesis", "year": 1906, "printed_page": 1, "apparatus_band": "main/manuscripts",
        "native_ref": {"book": "genesis", "chapter": 1, "verse": 5, "numbering": "Studio-Greek"},
        "lemma": "θεός", "reading_as_printed": "κυριος", "sigla_as_printed": ["A", "M"],
        "classification": "lexical", "voting": False, "verified_by": "a synthetic agent",
        "verified_how": "visual check of the printed page image", "verified_on": "2026-12-04",
        "source_url": "https://example.org/page-1", "licence": "Public Domain", "distribution": "open",
    }
    e.update(over)
    return e


# =====================================================================================================
# lemmatizer
# =====================================================================================================

class LemmatizerNormalisationTests(unittest.TestCase):
    def test_greek(self):
        self.assertEqual(L.greek_bare("Θεὸς"), "θεοσ")
        self.assertEqual(L.greek_accented("θεὸς"), L.greek_accented("θεός"))      # grave -> acute
        self.assertNotEqual(L.greek_accented("θεός"), L.greek_bare("θεός"))
        self.assertEqual(L.greek_bare("ᾠδῇ"), "ωδη")                               # iota subscript stripped

    def test_hebrew(self):
        self.assertEqual(L.hebrew_consonants("אֶרֶץ"), "ארצ")                      # final -> medial
        self.assertEqual(L.hebrew_pointed("אֶ֖רֶץ"), L.hebrew_pointed("אֶרֶץ"))    # cantillation stripped
        self.assertNotEqual(L.hebrew_pointed("שֶׁבַע"), L.hebrew_pointed("שָׂבַע"))
        self.assertEqual(L.tokenize("hebrew", "בְרִית־אַבְרָם (ויבאו) וַיָּבֹאוּ׃"),
                         ["בְרִית", "אַבְרָם", "וַיָּבֹאוּ"])                       # maqaf split, ketiv dropped

    def test_latin(self):
        self.assertEqual(L.latin_norm("Iustitiæ"), "iustitiae")
        self.assertEqual(L.latin_norm("Vox"), "uox")
        self.assertEqual(L.latin_norm("ejus"), "eius")
        self.assertIn("filii", L.latin_enclitic_alternates("filiique"))
        self.assertEqual(L.latin_enclitic_alternates("quoque"), [])
        self.assertEqual(L.tokenize("latin", "Et dixit Deus: Fiat lux."), ["Et", "dixit", "Deus", "Fiat", "lux"])

    def test_prefix_guard(self):
        self.assertGreater(L.prefix_guard("latin", L.guard_key("latin", "terram"), L.guard_key("latin", "terra")), 0)
        self.assertEqual(L.prefix_guard("latin", L.guard_key("latin", "fecit"), L.guard_key("latin", "facio")), 0)
        self.assertGreater(L.prefix_guard("hebrew", L.guard_key("hebrew", "הָאָרֶץ"), L.guard_key("hebrew", "אֶרֶץ")), 0)


class LemmatizerSyntheticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = _World.get()
        cls.lem = cls.w["lemmatizer"]

    def test_resolves_what_it_learned(self):
        for lang, words, first in (("greek", G_TOK, 101), ("hebrew", H_TOK, 201), ("latin", L_TOK, 301)):
            for k, tok in enumerate(words):
                self.assertEqual(self.lem.resolve(lang, tok), first + k, (lang, tok))
        self.assertEqual(self.lem.resolve("latin", "Deus"), 301)
        self.assertEqual(self.lem.resolve("latin", "deusque"), 301)                 # enclitic alternate
        self.assertEqual(self.lem.resolve("greek", "θεός"), 101)                    # acute = grave
        self.assertEqual(self.lem.resolve("greek", "ἑπτὰ"), 106)                    # one verse, share 1.0, guard
        self.assertEqual(self.lem.lemma_ids("latin", "deus terra et lux"), [301, 302, 305])
        r = self.lem.resolve_detail("greek", "θεὸς")
        self.assertTrue(r.method.startswith("stat:accented"))
        self.assertEqual((r.share, r.level), (1.0, "accented"))
        json.dumps(r.to_dict())

    def test_unresolved_stays_unresolved(self):
        self.assertIsNone(self.lem.resolve("greek", AMBIGUOUS))                    # two equal candidates
        r = self.lem.resolve_detail("greek", AMBIGUOUS)
        self.assertEqual((r.lemma_id, r.method), (None, "unresolved"))
        self.assertIsNone(self.lem.resolve("greek", "ξένος"))                      # never seen, no headword
        self.assertIsNone(self.lem.resolve("greek", "καὶ"))                        # function word: no lemma
        self.assertIsNone(self.lem.resolve("latin", "septemque" + "x"))

    def test_headword_fallback_for_unseen_forms(self):
        r = self.lem.resolve_detail("greek", "τρεῖς")                              # pack headword, no postings
        self.assertEqual(r.lemma_id, 109)
        self.assertTrue(r.method.startswith("headword"), r.method)

    def test_training_uses_only_one_to_one_aligned_rows(self):
        root = Path(tempfile.mkdtemp(prefix="card_", dir=_SANDBOX))
        fx.psalms_9_10_tree(root / "ex")
        a922, a101 = fx.anchor(21, 9, 22), fx.anchor(21, 10, 1)
        lem = [[1, "lat", "uerbum", "lat:verbum", 1, "N", "word", "", 1, 2, ""]]
        pdir = fx.write_pack(root / "pack", {"latin": (lem, {1: [a922, a101]})})
        rd = exports.ExportsReader(root / "ex")
        got = [a for a, _t, _l in L.training_verses(rd, pack.ConcordancePack(pdir), "latin", books=["psalms"])]
        self.assertIn(a922, got)                                                    # Latin 9:22: one verse
        self.assertNotIn(a101, got)                                                 # Saints 10:1 = Latin 10:1-2

    def test_deterministic_cache_round_trip(self):
        w = self.w
        again = L.Lemmatizer.train(w["reader"], w["pack"], books=["genesis"])
        self.assertEqual(again.to_dict(), self.lem.to_dict())
        d = Path(tempfile.mkdtemp(prefix="lemcache_", dir=_SANDBOX))
        p1, p2 = self.lem.save(d / "a.json.gz"), again.save(d / "b.json.gz")
        # equal canonical decompressed JSON and digest (never gzip bytes: platform-dependent headers)
        self.assertEqual(canonical_cache_json(p1), canonical_cache_json(p2))
        self.assertEqual(canonical_sha256(p1), canonical_sha256(p2))
        self.assertEqual(L.Lemmatizer.load(p1).to_dict(), self.lem.to_dict())
        plain = self.lem.save(d / "c.json")
        self.assertEqual(json.loads(plain.read_text(encoding="utf-8"))["schema"], L.SCHEMA)
        self.assertEqual(canonical_sha256(plain), canonical_sha256(p1))           # .json and .json.gz: same data
        self.assertEqual(sorted(x.name for x in d.iterdir()), ["a.json.gz", "b.json.gz", "c.json"])   # no temp left

    def test_truncated_or_broken_cache_is_retrained(self):
        w = self.w
        d = Path(tempfile.mkdtemp(prefix="lemcache_", dir=_SANDBOX))
        good = L.Lemmatizer.build_or_load(w["reader"], w["pack"], d / "lem.json.gz")
        data = (d / "lem.json.gz").read_bytes()
        for name, broken in (("truncated", data[:len(data) // 2]), ("not gzip", b"{not gzip"), ("empty", b"")):
            with self.subTest(cache=name):
                (d / "lem.json.gz").write_bytes(broken)
                with mock.patch.object(L.Lemmatizer, "train", return_value=good) as tr:
                    got = L.Lemmatizer.build_or_load(w["reader"], w["pack"], d / "lem.json.gz")
                self.assertTrue(tr.called)
                self.assertEqual(got.to_dict(), good.to_dict())
                want = json.loads(json.dumps(good.to_dict(), ensure_ascii=False))   # as stored (JSON keys)
                self.assertEqual(canonical_sha256(d / "lem.json.gz"), hashlib.sha256(
                    json.dumps(want, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                    .encode("utf-8")).hexdigest())                                 # rewritten whole
        with mock.patch.object(L.Lemmatizer, "save", side_effect=PermissionError("cache folder is read-only")):
            self.assertEqual(L.Lemmatizer.build_or_load(w["reader"], w["pack"], d / "other.json.gz",
                                                        params={"min_share": 0.8}).params["min_share"], 0.8)

    def test_build_or_load_reuses_a_matching_cache(self):
        w = self.w
        d = Path(tempfile.mkdtemp(prefix="lemcache_", dir=_SANDBOX))
        cache = d / "lem.json.gz"
        with mock.patch.object(L, "training_verses", wraps=L.training_verses) as spy:
            first = L.Lemmatizer.build_or_load(w["reader"], w["pack"], cache)
            self.assertTrue(spy.called)
        self.assertTrue(cache.is_file())
        with mock.patch.object(L.Lemmatizer, "train", side_effect=AssertionError("retrained")):
            second = L.Lemmatizer.build_or_load(w["reader"], w["pack"], cache)
        self.assertEqual(second.to_dict(), first.to_dict())
        with mock.patch.object(L.Lemmatizer, "train", return_value=first) as tr:   # other parameters: retrain
            L.Lemmatizer.build_or_load(w["reader"], w["pack"], cache, params={"min_share": 0.8})
            self.assertTrue(tr.called)
        fp = L.fingerprint(w["reader"], w["pack"])
        self.assertIn("pack_manifest_sha256", json.dumps(fp))

    def test_evaluate_reports_rate_and_precision(self):
        w = self.w
        rep = L.evaluate(self.lem, w["reader"], w["pack"])
        for lang in ("greek", "hebrew", "latin"):
            r = rep[lang]
            self.assertGreater(r["resolution_rate"], 0.5)
            self.assertEqual(r["precision"], 1.0)
            self.assertIn("by_method", r)
        held = L.holdout_split(10, 0)
        self.assertTrue(held(fx.anchor(1, 1, 10)))
        self.assertFalse(held(fx.anchor(1, 1, 11)))


# =====================================================================================================
# bridge
# =====================================================================================================

class BridgeScoreTests(unittest.TestCase):
    def test_g2_and_dice(self):
        self.assertAlmostEqual(B.g2_score(2, 4, 4, 8), 0.0, places=9)             # independent
        self.assertGreater(B.g2_score(4, 4, 4, 8), 10.83)                          # perfect association
        self.assertGreater(B.g2_score(10, 10, 10, 100), B.g2_score(5, 10, 10, 100))
        self.assertEqual(B.dice_score(2, 4, 4), 0.5)
        self.assertEqual(B.dice_score(0, 0, 0), 0.0)
        self.assertEqual([B.pair_name(a, b) for a, b in B.PAIRS], ["heb-grc", "lat-grc", "lat-heb"])
        self.assertEqual(B.DEFAULT_PARAMS["min_cooc"], 3)


class BridgeSyntheticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = _World.get()
        cls.br = cls.w["bridge"]

    def test_links_learned(self):
        for a, b, first_a, first_b in (("hebrew", "greek", 201, 101), ("latin", "greek", 301, 101),
                                       ("latin", "hebrew", 301, 201)):
            for k in range(BITS):
                ln = self.br.link(a, first_a + k, b)
                self.assertIsNotNone(ln, (a, b, k))
                self.assertEqual((ln.b_id, ln.linked, ln.rank), (first_b + k, True, 1))
                self.assertGreaterEqual(ln.cooc, 15)
                self.assertGreater(ln.g2, B.DEFAULT_PARAMS["min_g2"])
                self.assertEqual(self.br.partners(a, first_a + k, b), frozenset({first_b + k}))
                self.assertEqual(self.br.partners(b, first_b + k, a), frozenset({first_a + k}))
        d = self.br.link("hebrew", 201, "greek").to_dict()
        self.assertEqual(set(d) - {"b_rank"}, {"a_lang", "a_id", "a_lemma", "b_lang", "b_id", "b_lemma", "cooc",
                                               "a_count", "b_count", "g2", "dice", "rank", "linked", "label"})
        self.assertEqual((d["a_lemma"], d["b_lemma"], d["label"]), ("אֱלֹהִים", "θεός", "statistical"))

    def test_rare_pairs_below_min_cooc_are_not_linked(self):
        self.assertEqual(self.br.partners("hebrew", 206, "greek"), frozenset())    # seven: one verse only
        self.assertFalse(self.br.has_entry("latin", 308, "greek"))
        self.assertIsNone(self.br.find("hebrew", 206, "greek", 106))

    def test_save_load_and_cache_key(self):
        d = Path(tempfile.mkdtemp(prefix="brcache_", dir=_SANDBOX))
        p = self.br.save(d / "bridge.json.gz")
        self.assertEqual(B.Bridge.load(p).to_dict(), self.br.to_dict())
        again = B.Bridge.from_dict(json.loads(json.dumps(self.br.to_dict()))).save(d / "again.json.gz")
        self.assertEqual(canonical_cache_json(p), canonical_cache_json(again))      # canonical JSON, not gzip bytes
        self.assertEqual(canonical_sha256(p), canonical_sha256(again))
        self.assertEqual(sorted(x.name for x in d.iterdir()), ["again.json.gz", "bridge.json.gz"])
        (d / "again.json.gz").write_bytes((d / "again.json.gz").read_bytes()[:40])  # truncated: rebuilt
        with mock.patch.object(B.Bridge, "build", return_value=self.br) as bd:
            B.Bridge.build_or_load(self.w["pack"], d / "again.json.gz")
            self.assertTrue(bd.called)
        with gzip.open(p, "rt", encoding="utf-8") as fh:
            raw = json.load(fh)
        self.assertEqual(raw["source"]["pack_manifest_sha256"], self.br.source["pack_manifest_sha256"])
        self.assertEqual(raw["label"], "statistical")
        self.assertTrue(all(l["label"] == "statistical" for ls in raw["links"].values() for l in ls))
        # build_or_load: reuse when the pack manifest hash matches, rebuild when it does not
        root = Path(tempfile.mkdtemp(prefix="brpack_", dir=_SANDBOX))
        toks, post = gen_texts()
        packs = {lang: (_with_counts(lem, post[lang]),
                        {lid: sorted({fx.anchor(GEN_ORDER, 1, v) for v in vs}) for lid, vs in post[lang].items()})
                 for lang, lem in (("greek", G_LEMMAS), ("hebrew", H_LEMMAS), ("latin", L_LEMMAS))}
        pdir = fx.write_pack(root / "pack", packs)
        pk = pack.ConcordancePack(pdir)
        cache = root / "b.json.gz"
        with mock.patch.object(B, "pair_books", return_value=["genesis"]):
            built = B.Bridge.build_or_load(pk, cache)
            self.assertTrue(cache.is_file())
            with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
                self.assertEqual(B.Bridge.build_or_load(pk, cache).to_dict(), built.to_dict())
            man = json.loads((pdir / "manifest.json").read_text(encoding="utf-8"))
            man["changed"] = "yes"
            (pdir / "manifest.json").write_text(json.dumps(man), encoding="utf-8")
            pk2 = pack.ConcordancePack(pdir)
            with mock.patch.object(B.Bridge, "build", return_value=built) as bd:
                B.Bridge.build_or_load(pk2, cache)
                self.assertTrue(bd.called)


class LineEndingCacheTests(unittest.TestCase):
    """The lemmatizer fingerprint and the bridge's ``source_info`` do not depend on line endings or gzip bytes
    (integration item, 6 Dec 2026): a checkout with ``core.autocrlf`` (CR LF exports and manifest) and a pack
    re-compressed with another zlib level reuse caches built from the LF files; a content change does not;
    a cache of the previous algorithm version (no / another ``algorithm_version``) is rebuilt once."""

    @classmethod
    def setUpClass(cls):
        w = _World.get()
        src = w["paths"]
        root = Path(tempfile.mkdtemp(prefix="crlf_", dir=_SANDBOX))
        cls.ex = {"lf": root / "lf" / "exports", "crlf": root / "crlf" / "exports"}
        for f in sorted(Path(src["exports"]).rglob("*.json")):
            rel = f.relative_to(src["exports"])
            data = f.read_bytes().replace(b"\r\n", b"\n")
            for kind, out in (("lf", data), ("crlf", data.replace(b"\n", b"\r\n"))):
                (cls.ex[kind] / rel).parent.mkdir(parents=True, exist_ok=True)
                (cls.ex[kind] / rel).write_bytes(out)
        cls.pk = {"lf": root / "lf" / "pack", "crlf": root / "crlf" / "pack"}
        for d in cls.pk.values():
            d.mkdir(parents=True)
        for f in sorted(Path(src["pack"]).iterdir()):
            if not f.is_file():
                continue
            if f.name == "manifest.json":           # indented, so that it has line ends to convert
                text = json.dumps(json.loads(f.read_text(encoding="utf-8")), ensure_ascii=False, indent=1)
                (cls.pk["lf"] / f.name).write_bytes(text.encode("utf-8"))
                (cls.pk["crlf"] / f.name).write_bytes(text.replace("\n", "\r\n").encode("utf-8"))
            elif f.name.endswith(".gz"):            # same payload, other zlib level and gzip header
                (cls.pk["lf"] / f.name).write_bytes(f.read_bytes())
                (cls.pk["crlf"] / f.name).write_bytes(gzip.compress(gzip.decompress(f.read_bytes()),
                                                                    compresslevel=1, mtime=12345))
            else:
                (cls.pk["lf"] / f.name).write_bytes(f.read_bytes())
                (cls.pk["crlf"] / f.name).write_bytes(f.read_bytes())
        exports.clear_cache()
        cls.reader = {k: exports.ExportsReader(v, open_only=True) for k, v in cls.ex.items()}
        cls.pack = {k: pack.ConcordancePack(v) for k, v in cls.pk.items()}
        cls.root = root

    def test_inputs_really_differ_in_bytes(self):
        lf = sorted(self.ex["lf"].rglob("*.json"))
        crlf = sorted(self.ex["crlf"].rglob("*.json"))
        self.assertEqual(len(lf), len(crlf))
        self.assertGreater(sum(p.stat().st_size for p in crlf), sum(p.stat().st_size for p in lf))
        self.assertIn(b"\r\n", (self.pk["crlf"] / "manifest.json").read_bytes())
        gz = [p.name for p in self.pk["lf"].glob("*.gz")]
        self.assertTrue(gz)
        self.assertTrue(any((self.pk["lf"] / n).read_bytes() != (self.pk["crlf"] / n).read_bytes() for n in gz))

    def test_lemmatizer_fingerprint_and_cache_reuse(self):
        fl = L.fingerprint(self.reader["lf"], self.pack["lf"])
        fc = L.fingerprint(self.reader["crlf"], self.pack["crlf"])
        self.assertEqual(fl, fc)
        self.assertEqual(fl["algorithm_version"], L.VERSION)
        self.assertGreaterEqual(L.VERSION, 2)
        self.assertGreater(fl["exports"]["greek"]["files"], 0)
        self.assertEqual(len(fl["pack_manifest_sha256"]), 64)
        self.assertNotIn("bytes", json.dumps(fl))
        # the pack files' DECOMPRESSED payload digests, as bridge.source_info records them (owner's cache check,
        # 5 Dec 2026): equal for the re-compressed pack files
        self.assertEqual(fl["pack_files"], B.source_info(self.pack["lf"])["pack_files"])
        self.assertTrue(fl["pack_files"]["saints-concordance-grc.json.gz"])
        cache = self.root / "lem.json.gz"
        built = L.Lemmatizer.build_or_load(self.reader["lf"], self.pack["lf"], cache)
        with mock.patch.object(L.Lemmatizer, "train", side_effect=AssertionError("retrained")):
            again = L.Lemmatizer.build_or_load(self.reader["crlf"], self.pack["crlf"], cache)
        self.assertEqual(again.to_dict(), built.to_dict())
        # an older cache (fingerprint without this algorithm version) is retrained once
        old = built.to_dict()
        old["fingerprint"] = dict(old["fingerprint"], algorithm_version=L.VERSION - 1)
        old_path = self.root / "lem-old.json.gz"
        L.write_cache_bytes(old_path, json.dumps(old, ensure_ascii=False).encode("utf-8"))
        with mock.patch.object(L.Lemmatizer, "train", return_value=built) as tr:
            L.Lemmatizer.build_or_load(self.reader["lf"], self.pack["lf"], old_path)
            self.assertTrue(tr.called)
        # a content change (one word of one export file) changes the fingerprint
        f = sorted(self.ex["crlf"].rglob("*_Critical_Text.json"))[0]
        data = json.loads(f.read_bytes().decode("utf-8"))
        data["verses"][0]["critical_text"] = data["verses"][0]["critical_text"] + " changed"
        changed = self.root / "changed" / "exports"
        for g in self.ex["crlf"].rglob("*.json"):
            rel = g.relative_to(self.ex["crlf"])
            (changed / rel).parent.mkdir(parents=True, exist_ok=True)
            (changed / rel).write_bytes(g.read_bytes())
        (changed / f.relative_to(self.ex["crlf"])).write_text(json.dumps(data, ensure_ascii=False, indent=1),
                                                             encoding="utf-8")
        exports.clear_cache()
        fx_ = L.fingerprint(exports.ExportsReader(changed, open_only=True), self.pack["crlf"])
        self.assertNotEqual(fx_["exports"], fl["exports"])

    def test_bridge_source_info_and_cache_reuse(self):
        sl, sc = B.source_info(self.pack["lf"]), B.source_info(self.pack["crlf"])
        self.assertEqual(sl, sc)
        self.assertEqual(sl["algorithm_version"], B.VERSION)
        self.assertGreaterEqual(B.VERSION, 2)
        self.assertEqual(len(sl["pack_manifest_sha256"]), 64)
        self.assertTrue(any(v for k, v in sl["pack_files"].items() if k.endswith(".gz")))
        self.assertNotIn("pack_file_bytes", sl)
        cache = self.root / "bridge.json.gz"
        with mock.patch.object(B, "pair_books", return_value=["genesis"]):
            built = B.Bridge.build_or_load(self.pack["lf"], cache)
            with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
                self.assertEqual(B.Bridge.build_or_load(self.pack["crlf"], cache).to_dict(), built.to_dict())
            old = built.to_dict()
            old["source"] = dict(old["source"], algorithm_version=B.VERSION - 1)
            old_path = self.root / "bridge-old.json.gz"
            L.write_cache_bytes(old_path, json.dumps(old, ensure_ascii=False).encode("utf-8"))
            with mock.patch.object(B.Bridge, "build", return_value=built) as bd:
                B.Bridge.build_or_load(self.pack["lf"], old_path)
                self.assertTrue(bd.called)


# =====================================================================================================
# keyed apparatus
# =====================================================================================================

class KeyedApparatusTests(unittest.TestCase):
    def test_vendored_gen_7_4_entry_bytes(self):
        entries = K.load_entries()
        self.assertEqual(len(entries), 1)
        e = entries[0]
        self.assertEqual(e["reading_as_printed"].encode("utf-8"),
                         b"\xce\xb1\xce\xbd\xce\xb1\xcf\x83\xcf\x84\xce\xb5\xce\xbc\xce\xb1")   # αναστεμα
        self.assertEqual(e["sigla_as_printed"], ["A"])
        self.assertEqual(e["sigla_as_printed"][0].encode("ascii"), b"A")
        self.assertIs(e["voting"], False)
        self.assertEqual((e["classification"], e["apparatus_band"]), ("orthographic", "upper/orthographic"))
        self.assertEqual(e["native_ref"], {"book": "genesis", "chapter": 7, "verse": 4, "numbering": "Studio-Greek"})
        self.assertEqual(K.validate_entry({k: v for k, v in e.items() if k != "edition_title"}), [])
        raw = K.DEFAULT_PATH.read_bytes()
        self.assertIn('"reading_as_printed": "αναστεμα"'.encode("utf-8"), raw)    # stored as printed, unescaped
        self.assertIn(b'"sigla_as_printed": ["A"]', raw)
        for f in ("verified_by", "verified_how", "source_url"):
            self.assertIsNone(K.FORBIDDEN_PROVENANCE_RE.search(e[f]), f)

    def test_vendored_gen_7_4_provenance_is_a_codex_agent_without_human_signoff(self):
        e, = K.load_entries()
        self.assertEqual(e["verified_how"],
                         "visually verified by a Codex agent against the source scan; no human sign-off recorded.")
        self.assertEqual(e["verified_how"], K.CODEX_VISUAL_PROVENANCE)
        self.assertEqual(e["verified_by"], "a Codex agent")
        self.assertIn("human_signoff", e)
        self.assertIsNone(e["human_signoff"])                                       # none recorded
        raw = K.DEFAULT_PATH.read_text(encoding="utf-8").lower()
        for word in ("owner", "reviewer", "checked by a person"):
            self.assertNotIn(word, raw, word)
        for f in ("verified_by", "verified_how", "notes"):
            self.assertIsNone(K.HUMAN_CLAIM_RE.search(e[f]), f)
        got, = K.entries_for_saints("genesis", 7, 4)
        self.assertIsNone(got["human_signoff"])

    def test_human_signoff_field(self):
        self.assertIn("human_signoff", K.OPTIONAL_FIELDS)
        self.assertNotIn("human_signoff", K.REQUIRED_FIELDS)
        self.assertEqual(K.validate_entry(synthetic_keyed_entry()), [])                     # absent = none
        self.assertEqual(K.validate_entry(synthetic_keyed_entry(human_signoff=None)), [])
        codex = synthetic_keyed_entry(verified_by="a Codex agent", verified_how=K.CODEX_VISUAL_PROVENANCE,
                                      human_signoff=None)
        self.assertEqual(K.validate_entry(codex), [])
        # a claim of a human / owner review needs a recorded sign-off
        claims = [synthetic_keyed_entry(verified_by="owner's verification reviewer (relayed via Codex)"),
                  synthetic_keyed_entry(verified_how="visual check of the page, checked by a person"),
                  synthetic_keyed_entry(notes="Verified by Codex's reviewer"),
                  synthetic_keyed_entry(verified_how="human review of the printed page, visually")]
        for e in claims:
            self.assertTrue(any("human_signoff" in p for p in K.validate_entry(e)), e)
        signed = dict(claims[0], human_signoff={"by": "A. Person", "on": "2026-12-06", "how": "compared the scan"})
        self.assertEqual(K.validate_entry(signed), [])
        for bad in ("yes", {"by": "", "on": "2026-12-06"}, {"by": "A. Person", "on": "6 Dec"},
                    {"by": "A. Person", "on": "2026-12-06", "extra": 1}):
            self.assertTrue(K.validate_entry(synthetic_keyed_entry(human_signoff=bad)), bad)

    def test_entries_for_saints(self):
        got = K.entries_for_saints("genesis", 7, 4)
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]["saints_targets"], got[0]["primary"], got[0]["label"]), ([[7, 4]], True, K.LABEL))
        self.assertEqual(K.entries_for_saints("genesis", 7, 5), [])
        self.assertEqual(K.entries_for_saints("tobit", 1, 1), [])
        got[0]["reading_as_printed"] = "changed"                                    # copies, not the cache
        self.assertEqual(K.entries_for_saints("Gen", 7, 4)[0]["reading_as_printed"], "αναστεμα")

    def test_validation_rejects_votes_and_ocr(self):
        self.assertEqual(K.validate_entry(synthetic_keyed_entry()), [])
        bad = {
            "votes": synthetic_keyed_entry(voting=True),
            "string false": synthetic_keyed_entry(voting="false"),
            "ocr": synthetic_keyed_entry(verified_how="OCR of the page image"),
            "catss how": synthetic_keyed_entry(verified_how="taken from the CATSS remapping"),
            "ccat url": synthetic_keyed_entry(source_url="https://ccat.sas.upenn.edu/gopher/text/religion/biblical/"),
            "machine-read": synthetic_keyed_entry(verified_by="machine-read transcription"),
            "no visual check": synthetic_keyed_entry(verified_how="copied from a list"),
            "local only": synthetic_keyed_entry(distribution="local_only"),
            "licence": synthetic_keyed_entry(licence="CC BY-NC 4.0"),
            "date": synthetic_keyed_entry(verified_on="4 Dec 2026"),
            "http": synthetic_keyed_entry(source_url="http://example.org"),
            "unknown field": synthetic_keyed_entry(extra="x"),
            "padded reading": synthetic_keyed_entry(reading_as_printed=" κυριος"),
            "no sigla": synthetic_keyed_entry(sigla_as_printed=[]),
            "band": synthetic_keyed_entry(apparatus_band="middle"),
            "numbering": synthetic_keyed_entry(native_ref={"book": "genesis", "chapter": 1, "verse": 5,
                                                           "numbering": "Rahlfs"}),
            "book": synthetic_keyed_entry(book="tobit"),
        }
        for name, e in bad.items():
            self.assertTrue(K.validate_entry(e), name)
        missing = synthetic_keyed_entry()
        del missing["voting"]
        self.assertTrue(any("voting" in p for p in K.validate_entry(missing)))
        self.assertEqual(K.validate_entry("not an entry"), ["entry is not an object"])

    def test_files_are_read_as_printed_and_strictly(self):
        d = Path(tempfile.mkdtemp(prefix="keyed_", dir=_SANDBOX))
        nfd = unicodedata.normalize("NFD", "ἀνάστημα")
        good = synthetic_keyed_entry(reading_as_printed=nfd, sigla_as_printed=["A*", "a₂"])
        doc = {"schema": K.SCHEMA, "editions": {"brooke-mclean": {"edition": "B-M"}}, "entries": [good]}
        p = d / "ok.json"
        p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        e, = K.load_entries(p)
        self.assertEqual(e["reading_as_printed"], nfd)                              # not normalised to NFC
        self.assertEqual(e["reading_as_printed"].encode("utf-8"), nfd.encode("utf-8"))
        self.assertEqual(e["sigla_as_printed"], ["A*", "a₂"])
        self.assertEqual(e["edition_title"], "B-M")
        doc["entries"] = [good, synthetic_keyed_entry(id="v", voting=True), dict(good)]
        p2 = d / "bad.json"
        p2.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        with self.assertRaises(ValueError):
            K.load_entries(p2)
        self.assertEqual(len(K.load_entries(p2, strict=False)), 1)
        ok, bad = K.load_report(p2)
        self.assertEqual([i for i, _id, _p in bad], [1, 2])                         # vote; duplicate id
        p3 = d / "wrong.json"
        p3.write_text(json.dumps({"schema": "other", "entries": []}), encoding="utf-8")
        with self.assertRaises(ValueError):
            K.load_entries(p3)


# =====================================================================================================
# numbers (a stub lemmatizer over number lemmas)
# =====================================================================================================

NUM_LEMMAS = {
    "greek": ["G1812", "G5505", "G5153", "G4001", "G4004", "G1520", "G5144", "G1540", "G2033", "G1442", "G5140"],
    "hebrew": ["H8337", "H3967", "H0505", "H7969", "H2568", "H2572", "H7651", "H8147", "H6240", "H6235", "H0259",
               "H8141"],
    "latin": ["lat:sescenti", "lat:tres", "lat:mille", "lat:quingenti", "lat:quinquaginta", "lat:septimus",
              "lat:septem", "lat:vir", "lat:centum", "lat:triginta"],
}
NUM_FORMS = {        # normalised surface form -> pack key (what the stub lemmatizer "resolves")
    "greek": {"εξακοσιαι": "G1812", "χιλιαδεσ": "G5505", "τρισχιλιοι": "G5153", "πεντακοσιοι": "G4001",
              "πεντηκοντα": "G4004", "εν": "G1520", "τριακοντα": "G5144", "εκατον": "G1540", "επτα": "G2033",
              "εβδομω": "G1442"},
    "hebrew": {"שש": "H8337", "מאות": "H3967", "אלפ": "H0505", "ושלשת": "H7969", "אלפימ": "H0505",
               "וחמש": "H2568", "וחמשימ": "H2572", "שבע": "H7651", "שני": "H8147", "שנימ": "H8147",
               "עשר": "H6240", "עשרה": "H6235", "אחת": "H0259", "מאתימ": "H3967", "שנה": "H8141"},
    "latin": {"millia": "lat:mille", "uirorum": "lat:vir", "quingenti": "lat:quingenti",
              "quinquaginta": "lat:quinquaginta", "septimo": "lat:septimus", "septem": "lat:septem",
              "centum": "lat:centum", "triginta": "lat:triginta"},
}


class _StubLemmatizer:
    def __init__(self, pk):
        self.ids = {lang: {k: pk.lang(lang).lemma(k).id for k in keys} for lang, keys in NUM_LEMMAS.items()}

    def resolve(self, lang, tok):
        key = NUM_FORMS[lang].get(C._number_form_key(lang, tok))
        return self.ids[lang].get(key) if key else None


def number_ctx():
    root = Path(tempfile.mkdtemp(prefix="nums_", dir=_SANDBOX))
    packs = {}
    for n, (lang, keys) in enumerate(NUM_LEMMAS.items()):
        code = fx.PACK_CODES[lang]
        rows = [[1000 * (n + 1) + i, code, key.split(":")[-1], key, 1, "NUM", "", "", 1, 0, ""]
                for i, key in enumerate(keys)]
        packs[lang] = (rows, {})
    pk = pack.ConcordancePack(fx.write_pack(root / "pack", packs))
    ctx = C.CompareContext(exports.ExportsReader(root / "none"), pk, B.Bridge({}), _StubLemmatizer(pk))
    return ctx, pk


class NumberTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx, cls.pk = number_ctx()

    def ids(self, lang, *keys):
        return {self.pk.lang(lang).lemma(k).id for k in keys}

    def vals(self, lang, text, confirm=None):
        return C.extract_numbers(self.ctx, lang, text, confirm)["values"]

    def test_numbers_1_46_in_three_languages(self):
        self.assertEqual(self.vals("greek", "ἑξακόσιαι χιλιάδες καὶ τρισχίλιοι καὶ πεντακόσιοι καὶ πεντήκοντα."),
                         [603550])
        self.assertEqual(self.vals("hebrew", "שֵׁשׁ־מֵאוֹת אֶלֶף וּשְׁלֹשֶׁת אֲלָפִים וַחֲמֵשׁ מֵאוֹת וַחֲמִשִּׁים׃"),
                         [603550])
        r = C.extract_numbers(self.ctx, "latin", "sexcenta tria millia virorum quingenti quinquaginta.")
        self.assertEqual(r["values"], [550, 603000])                               # a noun splits the number
        self.assertEqual(r["fallback_tokens"], ["sexcenta", "tria"])               # irregular forms: the table
        self.assertEqual(r["label"], C.HEURISTIC)

    def test_composition_breaks(self):
        self.assertEqual(self.vals("greek", "ἓν τριάκοντα καὶ ἑκατὸν"), [1, 130])  # 'one (bowl), 130 (weight)'
        self.assertEqual(self.vals("hebrew", "שְׁנֵים עָשָׂר"), [12])                # teen: 'two ten'
        self.assertEqual(self.vals("hebrew", "אַחַת עֲשָׂרָה"), [1, 10])             # 'one (pan of) ten'
        self.assertEqual(self.vals("hebrew", "שֶׁבַע שְׁנֵי רָעָב"), [2, 7])          # two units never add up
        self.assertEqual(self.vals("hebrew", "מָאתַיִם"), [200])                     # dual of a hundred
        self.assertEqual(self.vals("latin", "centum triginta"), [130])
        self.assertEqual(self.vals("latin", "anno XL et II"), [42])                 # Roman numerals
        self.assertEqual(self.vals("latin", "I"), [])                               # 'I' alone is not a number
        r = C.extract_numbers(self.ctx, "latin", "mense septimo")
        self.assertEqual([(i["value"], i["kind"]) for i in r["items"]], [(7, "ordinal")])

    def test_pack_confirmation(self):
        confirm = self.ids("hebrew", "H7651", "H8141")                            # seven; year (no 'two')
        r = C.extract_numbers(self.ctx, "hebrew", "שֶׁבַע שְׁנֵי רָעָב", confirm)
        self.assertEqual((r["values"], r["unconfirmed_tokens"]), ([7], ["שְׁנֵי"]))
        self.assertEqual(self.vals("latin", "tribus"), [])                          # ambiguous: three / tribe
        self.assertEqual(self.vals("latin", "tribus", self.ids("latin", "lat:tres")), [3])
        self.assertEqual(self.vals("latin", "tribus", self.ids("latin", "lat:vir")), [])
        self.assertEqual(self.vals("greek", "τρία"), [3])                           # unambiguous fallback form
        self.assertEqual(self.vals("hebrew", "וְאַחַת"), [1])                       # fallback after vav

    def test_compare_numbers(self):
        mk = lambda vals: {"values": vals, "sum": sum(vals)}                       # noqa: E731
        self.assertEqual(C._compare_numbers(mk([7]), mk([7]))["verdict"], "match")
        self.assertEqual(C._compare_numbers(mk([603550]), mk([550, 603000]))["verdict"], "sum_match")
        v = C._compare_numbers(mk([7]), mk([40]))
        self.assertEqual((v["verdict"], v["only_a"], v["only_b"]), ("differ", [7], [40]))
        self.assertEqual(C._compare_numbers(mk([]), mk([]))["verdict"], "none")
        # a lone 1 or 2 is the softer verdict (idiomatic 'a certain' / 'both')
        self.assertEqual(C._compare_numbers(mk([1]), mk([]))["verdict"], "differ_minor")
        self.assertEqual(C._compare_numbers(mk([7]), mk([2, 7]))["verdict"], "differ_minor")
        self.assertEqual(C._compare_numbers(mk([]), mk([3]))["verdict"], "differ")
        self.assertEqual(C._compare_numbers(mk([1, 1]), mk([]))["verdict"], "differ")        # not lone
        self.assertEqual(C._compare_numbers(mk([1]), mk([2]))["verdict"], "differ")          # two differences
        self.assertEqual(C._compare_numbers(mk([2]), mk([1, 1]))["verdict"], "sum_match")
        self.assertEqual(C.MINOR_NUMBER_VALUES, (1, 2))

    def test_vendored_table_is_consistent(self):
        t = json.loads(C._NUMBERS_PATH.read_text(encoding="utf-8"))
        for lang, by_key in t["forms"].items():
            for key in by_key:
                self.assertIn(key, t["values"][lang])
        for lang, m in t["multipliers"].items():
            for key in m:
                self.assertIn(key, t["values"][lang])
        for lang, forms in t["ambiguous_forms"].items():
            listed = {f for fs in t["forms"][lang].values() for f in fs}
            self.assertTrue(set(forms) <= listed, lang)


# =====================================================================================================
# comparison on the synthetic world
# =====================================================================================================

class CompareSyntheticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = world_ctx()

    def cv(self, ctx, book, c, v):
        return C.compare_verse(ctx, book, c, v).to_dict()

    def test_verse_record(self):
        d = self.cv(self.ctx, "genesis", 1, 15)                                    # God, earth, heaven, make
        self.assertEqual((d["kind"], d["book"], d["chapter"], d["verse"], d["label"]),
                         ("saints_verse", "genesis", 1, 15, C.LABEL))
        for lang in ("greek", "hebrew", "latin"):
            x = d["langs"][lang]
            self.assertEqual((x["status"], x["cardinality"]), (STATUS_ALIGNED, "1"))
            self.assertEqual([r["ref"] for r in x["refs"]], [[1, 15]])
            self.assertEqual(x["distribution"], "open")
            self.assertEqual(x["pack_filing"], "complete")
        self.assertEqual(d["langs"]["latin"]["text"], "deus terra caelum facit")
        self.assertEqual([l["gloss"] for l in d["langs"]["hebrew"]["pack_lemmas"]], GLOSSES[:4])
        p = d["pairs"]["heb-grc"]
        self.assertEqual((p["status"], p["coverage"]["value"]), (STATUS_ALIGNED, 1.0))
        self.assertEqual(p["coverage"]["a_to_b"]["bridgeable"], 4)
        self.assertEqual(d["signals"], [])
        self.assertEqual(d["latin_follows"]["summary"]["verdict"], "no_divergence")
        self.assertEqual(json.loads(C.compare_verse(self.ctx, "genesis", 1, 15).to_json()), d)
        self.assertEqual(C.compare_verse(self.ctx, "genesis", 1, 15)["kind"], "saints_verse")
        with self.assertRaises(KeyError):
            C.compare_verse(self.ctx, "genesis", 1, 99)

    def test_greek_plus_and_latin_follows(self):
        d = self.cv(self.ctx, "genesis", 1, 3)                                     # Greek adds 'heaven'
        p = d["pairs"]["heb-grc"]
        self.assertEqual(p["unmatched"]["a"], [])
        plus, = p["unmatched"]["b"]
        self.assertEqual((plus["lemma"], plus["gloss"], plus["partners"]), ("οὐρανός", "heaven", ["שָׁמַיִם"]))
        self.assertEqual(p["coverage"]["b_to_a"]["value"], round(2 / 3, 4))
        self.assertEqual(p["coverage"]["label"], "statistical")
        lf = d["latin_follows"]
        self.assertEqual(lf["status"], "computed")
        item, = lf["items"]
        self.assertEqual((item["lemma"], item["side"], item["verdict"]), ("οὐρανός", "greek_plus", "hebrew"))
        self.assertEqual(lf["summary"]["verdict"], "hebrew")
        self.assertEqual(lf["label"], C.HEURISTIC)

    def test_numbers(self):
        d = self.cv(self.ctx, "genesis", 1, 7)
        self.assertEqual({l: n["values"] for l, n in d["numbers"].items()}, {"greek": [7], "hebrew": [7], "latin": [7]})
        self.assertEqual({k: p["numbers"]["verdict"] for k, p in d["pairs"].items()},
                         {"heb-grc": "match", "lat-grc": "match", "lat-heb": "match"})
        d = self.cv(self.ctx, "genesis", 1, 11)
        self.assertEqual({k: p["numbers"]["verdict"] for k, p in d["pairs"].items()},
                         {"heb-grc": "match", "lat-grc": "differ", "lat-heb": "differ"})
        self.assertEqual(sorted((s["pair"], s["signal"]) for s in d["signals"] if s["signal"].startswith("numbers")),
                         [("lat-grc", "numbers_differ"), ("lat-heb", "numbers_differ")])

    def test_proper_names(self):
        d = self.cv(self.ctx, "genesis", 1, 13)
        m, = d["pairs"]["heb-grc"]["names"]["matches"]
        self.assertEqual((m["a_lemma"], m["b_lemma"], m["score"], m["bridged"]), ("אַבְרָהָם", "Ἀβραάμ", 1.0, False))
        m, = d["pairs"]["lat-grc"]["names"]["matches"]
        self.assertEqual((m["a_lemma"], m["b_lemma"]), ("Abraham", "Ἀβραάμ"))
        self.assertEqual(d["pairs"]["heb-grc"]["names"]["threshold"], C.DEFAULT_THRESHOLDS["name_similarity"])
        self.assertEqual(C.name_similarity("Abraam", "ʾAvraham"), 1.0)
        self.assertLess(C.name_similarity("Moses", "Dauid"), C.DEFAULT_THRESHOLDS["name_similarity"])
        self.assertEqual(C.name_key("Ph"), ("p", "p"))

    def test_length_ratio_against_the_book_median(self):
        self.assertEqual(C.book_median_ratio(self.ctx, "genesis", "hebrew", "greek"), 1.0)
        d = self.cv(self.ctx, "genesis", 1, 31)
        ln = d["pairs"]["heb-grc"]["length"]
        self.assertEqual((ln["a_tokens"], ln["b_tokens"]), (5, 5 + 1 + len(FILLER)))
        self.assertTrue(ln["outlier"])
        self.assertEqual(ln["thresholds"], C.DEFAULT_THRESHOLDS["length_ratio"])
        self.assertIn(("heb-grc", "length_ratio_outlier"), [(s["pair"], s["signal"]) for s in d["signals"]])
        self.assertFalse(d["pairs"]["lat-heb"]["length"]["outlier"])

    def test_low_lexical_coverage_threshold(self):
        th = C.DEFAULT_THRESHOLDS["low_lexical_coverage"]
        self.assertNotIn("placeholder", th["measured_on"])
        self.assertTrue(all(0 < th[k] < 1 for k in ("heb-grc", "lat-grc", "lat-heb")))
        ctx = world_ctx(thresholds={"low_lexical_coverage": {"heb-grc": 1.01}})
        d = C.compare_verse(ctx, "genesis", 1, 15).to_dict()
        p = d["pairs"]["heb-grc"]
        self.assertEqual((p["status"], p["reason"]), (STATUS_UNCERTAIN, "low_lexical_coverage"))
        sig, = [s for s in p["signals"] if s["signal"] == "low_lexical_coverage"]
        self.assertEqual((sig["value"], sig["threshold"], sig["min_bridgeable"]), (1.0, 1.01, 3))
        self.assertEqual(d["langs"]["hebrew"]["status"], STATUS_ALIGNED)           # the mapping is untouched
        d = C.compare_verse(ctx, "genesis", 1, 3).to_dict()                         # 2 Hebrew lemmas: too few
        self.assertEqual(d["pairs"]["heb-grc"]["status"], STATUS_ALIGNED)
        self.assertEqual(ctx.thresholds["low_lexical_coverage"]["lat-grc"], th["lat-grc"])   # merged

    def test_missing_material_in_one_export(self):
        d = self.cv(self.ctx, "genesis", 1, 9)
        self.assertEqual((d["langs"]["hebrew"]["status"], d["langs"]["hebrew"]["reason"]),
                         (STATUS_MISSING_MATERIAL, "verse_absent_in_export"))
        for name in ("heb-grc", "lat-heb"):
            self.assertEqual(d["pairs"][name]["status"], STATUS_MISSING_MATERIAL)
            self.assertIsNone(d["pairs"][name]["coverage"])
        self.assertEqual(d["pairs"]["lat-grc"]["status"], STATUS_ALIGNED)
        lf = d["latin_follows"]
        self.assertEqual((lf["status"], lf["summary"]["verdict"], lf["items"]), ("undetermined", "undetermined", []))
        st, = lf["streams"]
        self.assertEqual((st["lang"], st["cause"], st["lemma_scope"]), ("hebrew", "missing_text", C.SCOPE_UNAVAILABLE))
        self.assertIn("verse_absent_in_export", lf["reason"])

    def test_greek_apparatus_open_only(self):
        d = self.cv(self.ctx, "genesis", 1, 5)
        ap = d["apparatus"]
        self.assertEqual(ap["caveat"], C.APPARATUS_CAVEAT)
        self.assertIn("never a vote", ap["label"])
        unit, = ap["units"]
        self.assertEqual([(r["role"], r["reading"]) for r in unit["readings"]], [("lemma", "θεὸς"), ("variant", "οὐρανὸς")])
        lemma, var = unit["readings"]
        self.assertEqual((lemma["witnesses"], lemma["apparatus_only"]), ([SWETE, BRENTON], False))
        self.assertEqual((var["witnesses"], var["apparatus_only"]), ([APP_SIGLUM], True))
        self.assertEqual(var["distinct_lemmas"], ["οὐρανός"])
        # the lexical relation of the unit (resolved content-lemma sets) and its per-reading basis
        self.assertEqual((unit["lexical_relation"], unit["difference_confirmed"], unit["same_lemmas"]),
                         (C.LEX_DIFFERENT, True, False))
        self.assertEqual((unit["undetermined_tokens"], unit["function_words_differ"], unit["lexical_basis"]),
                         ([], False, C.LEXICAL_BASIS))
        self.assertIn("sets differ", unit["lexical_relation_reason"])
        for r, lem in ((lemma, "θεός"), (var, "οὐρανός")):
            self.assertEqual((r["lemmas"], r["unresolved_tokens"], r["unresolved_content_tokens"],
                              r["spelling_resolved"]), ([lem], [], [], []))
            self.assertEqual(len(r["lemma_ids"]), 1)
        self.assertEqual([s["lemma"] for s in var["distinct_hebrew_support"]["supported"]], ["οὐρανός"])
        self.assertEqual(var["distinct_latin_support"]["score"], 1.0)
        blob = json.dumps(d, ensure_ascii=False)
        for s in (fx.TIER5_SIGLUM, fx.NC_SIGLUM) + tuple(KNOWN_TIER5_SIGLA):
            self.assertNotIn(s, blob)
        full = C.compare_verse(world_ctx(open_only=False), "genesis", 1, 5).to_dict()
        readings = full["apparatus"]["units"][0]["readings"]
        self.assertEqual(len(readings), 4)
        self.assertEqual(readings[2]["witness_distribution"], {fx.TIER5_SIGLUM: "local_only"})
        self.assertIn(fx.NC_SIGLUM, json.dumps(full, ensure_ascii=False))

    def test_context_never_weaker_than_open_only(self):
        w = _World.get()
        loose = exports.ExportsReader(w["paths"]["exports"], open_only=False)
        ctx = C.CompareContext(loose, w["pack"], w["bridge"], w["lemmatizer"])
        self.assertTrue(ctx.open_only)
        self.assertTrue(ctx.reader.open_only)
        self.assertEqual(ctx.describe()["open_only"], True)

    def test_keyed_entries(self):
        e_open = synthetic_keyed_entry()
        e_vote = synthetic_keyed_entry(id="vote", voting=True)
        e_local = synthetic_keyed_entry(id="local", distribution="local_only")
        ctx = world_ctx(keyed=[e_open, e_vote, e_local])
        w, = [x for x in ctx.warnings if x["warning"] == C.W_KEYED_REJECTED]
        self.assertEqual([r["id"] for r in w["rejected"]], ["vote", "local"])
        self.assertEqual((ctx.keyed_status["status"], ctx.keyed_status["entries"], ctx.keyed_status["rejected"]),
                         ("available", 1, 2))
        got = C.compare_verse(ctx, "genesis", 1, 5).to_dict()["keyed_apparatus"]
        self.assertEqual([g["id"] for g in got], ["synthetic-gen-001-005"])
        self.assertEqual((got[0]["reading_as_printed"], got[0]["sigla_as_printed"], got[0]["voting"]),
                         ("κυριος", ["A", "M"], False))
        self.assertEqual(got[0]["label"], K.LABEL)
        self.assertEqual(C.compare_verse(ctx, "genesis", 1, 6)["keyed_apparatus"], [])

    def test_versional_witnesses_open_only(self):
        def rec(rid, licence, text):
            nv = R.NativeVerse("genesis", 1, 1, text, text, "synthetic slot")
            return R.make_record(id=rid, title="Synthetic Targum " + rid, language="he", script="Hebr",
                                 numbering="MT", licence=licence, kind="tsv", classification="arc",
                                 verses={("genesis", 1, 1): nv}, books=("genesis",))
        reg = R.VersionRegistry([rec("tg-open", "CC0", "open targum words"),
                                 rec("tg-nc", "CC BY-NC 4.0", "noncommercial targum words")])
        d = C.compare_verse(world_ctx(registry=reg), "genesis", 1, 1).to_dict()
        fams = [(x["family"], x["version_id"], x["voting"]) for x in d["versions"]]
        self.assertEqual(fams, [("targum", "tg-open", False), ("targum", None, False)])
        self.assertEqual((d["versions"][1]["status"], d["versions"][1]["reason"]),
                         (STATUS_MISSING_DATA, C.R_EXCLUDED_FROM_OPEN))
        self.assertEqual(d["versions"][0]["text"], "open targum words")
        self.assertIs(d["versions"][1]["other_editions_shown"], True)
        blob = json.dumps(d, ensure_ascii=False)
        self.assertNotIn("noncommercial", blob)
        self.assertNotIn("tg-nc", blob)                                             # no siglum / id
        full = C.compare_verse(world_ctx(open_only=False, registry=reg), "genesis", 1, 1).to_dict()
        self.assertEqual(sorted(x["version_id"] for x in full["versions"]), ["tg-nc", "tg-open"])
        only_nc = R.VersionRegistry([rec("tg-nc", "CC BY-NC 4.0", "noncommercial targum words")])
        d = C.compare_verse(world_ctx(registry=only_nc), "genesis", 1, 1).to_dict()
        row, = d["versions"]
        self.assertEqual((row["family"], row["status"], row["reason"], row["other_editions_shown"]),
                         ("targum", STATUS_MISSING_DATA, C.R_EXCLUDED_FROM_OPEN, False))
        self.assertNotEqual(row["reason"], R.R_NOT_LOADED)
        self.assertEqual((row["version_id"], row["title"], row["text"], row["source_refs"], row["licence"]),
                         (None, None, "", [], None))                                  # no text, no siglum, no count
        self.assertNotIn("noncommercial", json.dumps(d, ensure_ascii=False))
        full = C.compare_verse(world_ctx(open_only=False, registry=only_nc), "genesis", 1, 1).to_dict()
        self.assertEqual([(x["version_id"], x["text"]) for x in full["versions"]], [("tg-nc", "noncommercial targum words")])
        d = C.compare_verse(world_ctx(registry=None), "genesis", 1, 1).to_dict()
        self.assertEqual([(x["family"], x["reason"]) for x in d["versions"]], [("targum", R.R_NOT_LOADED)])
        d = C.compare_verse(world_ctx(registry=reg), "psalms", 9, 22).to_dict()
        self.assertEqual([(x["family"], x["reason"]) for x in d["versions"]],
                         [("targum", R.R_BOOK_NOT_COVERED), ("vulgate_hebps", R.R_NOT_LOADED)])
        # the public accessor (quotations uses it) with any object that has registry / open_only
        from types import SimpleNamespace
        ns = SimpleNamespace(registry=only_nc, open_only=True)
        self.assertEqual([(x["family"], x["reason"]) for x in C.version_columns(ns, "genesis", 1, 1)],
                         [("targum", C.R_EXCLUDED_FROM_OPEN)])
        self.assertEqual(C.version_columns(ns, "genesis", 1, 1, families=["peshitta"]), [])
        self.assertEqual(C.version_columns(SimpleNamespace(), "tobit", 1, 1), [])
        self.assertEqual([(x["family"], x["reason"]) for x in C.version_columns(SimpleNamespace(), "hebrews", 10, 5)],
                         [("peshitta", R.R_NOT_LOADED)])

    def test_families(self):
        self.assertEqual(C.expected_families("genesis"), ["targum"])
        self.assertEqual(C.expected_families("psalms"), ["targum", "vulgate_hebps"])
        self.assertEqual(C.expected_families("hebrews"), ["peshitta"])
        self.assertEqual(C.expected_families("sirach"), [])
        mk = lambda **kw: mock.Mock(**{"classification": "", "title": "", "id": "", **kw})   # noqa: E731
        self.assertEqual(C._family(mk(classification="arc")), "targum")
        self.assertEqual(C._family(mk(id="Vulgate_HebPs", classification="lat-iuxta-hebraeos")), "vulgate_hebps")
        self.assertEqual(C._family(mk(classification="syc")), "peshitta")
        self.assertEqual(C._family(mk()), "other")

    def test_psalm_9_22_and_the_superscriptions(self):
        d = self.cv(self.ctx, "psalms", 9, 22)
        h = d["langs"]["hebrew"]
        self.assertEqual(([r["ref"] for r in h["refs"]], h["text"]), ([[10, 1]], "heb psalms 10:1"))
        self.assertEqual(d["langs"]["greek"]["text"], "grc psalms 9:22")
        d = self.cv(self.ctx, "psalms", 9, 1)
        self.assertEqual({l: [r["ref"] for r in x["refs"]] for l, x in d["langs"].items()},
                         {"greek": [[9, 1]], "hebrew": [[9, 1]], "latin": [[9, 1]]})
        d = self.cv(self.ctx, "psalms", 10, 1)
        self.assertEqual(([r["ref"] for r in d["langs"]["latin"]["refs"]], d["langs"]["latin"]["cardinality"]),
                         ([[10, 1], [10, 2]], "many"))
        self.assertEqual(d["langs"]["latin"]["text"], "lat psalms 10:1 lat psalms 10:2")
        self.assertEqual(d["langs"]["hebrew"]["refs"][0]["ref"], [11, 1])

    def test_hebrews_10_5(self):
        d = self.cv(self.ctx, "hebrews", 10, 5)
        self.assertEqual((d["langs"]["hebrew"]["status"], d["langs"]["hebrew"]["reason"]),
                         (STATUS_MISSING_DATA, mapping.REASON_LANGUAGE_LACKS_BOOK))
        self.assertEqual(d["pairs"]["heb-grc"]["status"], STATUS_MISSING_DATA)
        self.assertEqual(d["pairs"]["lat-grc"]["status"], STATUS_ALIGNED)
        self.assertEqual(d["langs"]["greek"]["text"], "σῶμα δὲ κατηρτίσω μοι")
        self.assertEqual(d["apparatus"]["status"], "not_applicable")               # Greek OT apparatus only
        self.assertEqual([(x["family"], x["reason"]) for x in d["versions"]], [("peshitta", R.R_NOT_LOADED)])
        lf = d["latin_follows"]                                    # the Hebrew pack stream is absent (NT)
        self.assertEqual((lf["status"], lf["summary"]["verdict"]), ("undetermined", "undetermined"))
        # (the synthetic pack files no Hebrews lemma, so the Greek and Latin sets are empty as well)
        self.assertEqual([(s["lang"], s["cause"]) for s in lf["streams"]],
                         [("greek", "no_lemmas_filed"), ("hebrew", "missing_text"), ("latin", "no_lemmas_filed")])
        self.assertIn(mapping.REASON_LANGUAGE_LACKS_BOOK, lf["reason"])
        self.assertEqual(d["langs"]["hebrew"]["lemma_scope"], C.SCOPE_UNAVAILABLE)
        d = C.compare_verse(world_ctx(include_nt_apparatus=True), "hebrews", 10, 5).to_dict()
        self.assertEqual(len(d["apparatus"]["units"]), 1)

    def test_tobit(self):
        d = self.cv(self.ctx, "tobit", 1, 1)
        self.assertFalse(d["in_studio"])
        for lang in ("greek", "hebrew", "latin"):
            self.assertEqual((d["langs"][lang]["status"], d["langs"][lang]["reason"]),
                             (STATUS_MISSING_DATA, mapping.REASON_BOOK_NOT_IN_STUDIO))
        self.assertTrue(all(p["status"] == STATUS_MISSING_DATA for p in d["pairs"].values()))
        lf = d["latin_follows"]                                    # no Hebrew (or any) pack stream: undetermined
        self.assertEqual((lf["status"], lf["summary"]["verdict"]), ("undetermined", "undetermined"))
        self.assertEqual([(s["lang"], s["cause"]) for s in lf["streams"]],
                         [("greek", "missing_text"), ("hebrew", "missing_text"), ("latin", "missing_text")])
        self.assertIn(mapping.REASON_BOOK_NOT_IN_STUDIO, lf["reason"])
        b = C.compare_book(self.ctx, "tobit").to_dict()
        self.assertEqual((b["status"], b["chapters"]), (STATUS_MISSING_DATA, []))
        self.assertEqual(C.compare_chapter(self.ctx, "tobit", 1).to_dict()["rows"], [])

    def test_chapter_inserts_source_only_rows(self):
        ch = C.compare_chapter(self.ctx, "jeremiah", 40)
        d = ch.to_dict()
        kinds = [(r["kind"], r.get("verse"), r.get("source_ref")) for r in d["rows"]]
        i = kinds.index(("saints_verse", 13, None))
        # Hebrew 33:14-26 then Latin 33:14-26 (the Vulgate has them too), all after Saints 40:13
        self.assertEqual([(r["kind"], r.get("lang"), r.get("source_ref")) for r in d["rows"][i + 1:]],
                         [("source_only", "hebrew", [33, v]) for v in range(14, 27)]
                         + [("source_only", "latin", [33, v]) for v in range(14, 27)])
        row = d["rows"][i + 1]
        self.assertEqual((row["lang"], row["after_saints"], row["text"], row["status"], row["export_status"]),
                         ("hebrew", [40, 13], "heb jeremiah 33:14", STATUS_MISSING_MATERIAL, "present"))
        lat = d["rows"][i + 14]
        self.assertEqual((lat["text"], lat["export_status"], lat["licence"]), ("", STATUS_MISSING_DATA, None))
        self.assertEqual((d["rows_saints"], d["rows_source_only"]), (13, 26))
        self.assertEqual(d["rows"][0]["langs"]["hebrew"]["refs"][0]["ref"], [33, 1])
        self.assertEqual(d["rows"][0]["langs"]["greek"]["status"], STATUS_MISSING_DATA)   # no Greek file
        self.assertEqual(ch.rows[i + 1].kind, "source_only")

    def test_book_and_iteration(self):
        b = C.compare_book(self.ctx, "genesis", chapters=[1])
        d = b.to_dict()
        self.assertEqual((d["book"], d["chapters_compared"]), ("genesis", 1))
        self.assertEqual(sum(d["status_counts"]["greek"].values()), 31)
        self.assertEqual(d["status_counts"]["hebrew"], {STATUS_ALIGNED: 30, STATUS_MISSING_MATERIAL: 1})
        self.assertIn("seconds", d)
        self.assertEqual(len(b.chapters[0].rows), 31)
        n = sum(1 for _ in C.iter_verse_comparisons(self.ctx, ["ruth"]))
        self.assertEqual(n, len(mapping.book_rows("ruth")))
        m = C.measure_coverage_thresholds(self.ctx, ["genesis"])
        self.assertEqual(m["pairs"]["lat-grc"]["threshold"], 1.0)
        self.assertGreater(m["pairs"]["lat-grc"]["n"], 0)


# =====================================================================================================
# exports newer than the public snapshot (local mode): Daniel 13-14, a Greek Daniel 3:67, Tobit
# =====================================================================================================

class LocalExportTests(unittest.TestCase):
    """Verses and books a newer local export holds beyond the pinned versification become source-only rows
    (``uncertain_alignment`` / ``not_in_pinned_versification``), never paired by number; the world's pack,
    bridge and lemmatizer are reused (they file nothing in Daniel or Tobit)."""

    @classmethod
    def setUpClass(cls):
        cls.root = Path(tempfile.mkdtemp(prefix="local_exports_", dir=_SANDBOX))
        fx.daniel_13_14_tree(cls.root, extra_greek_3=[67])
        fx.tobit_tree(cls.root)
        exports.clear_cache()
        w = _World.get()
        cls.reader = exports.ExportsReader(cls.root, open_only=True)
        cls.ctx = C.CompareContext(cls.reader, w["pack"], w["bridge"], w["lemmatizer"])

    def test_daniel_greek_13_14_are_not_in_pinned_source_only_rows(self):
        ch = C.compare_chapter(self.ctx, "daniel", 12).to_dict()
        self.assertTrue(ch["in_studio"])
        self.assertEqual(ch["rows_saints"], 13)
        extra = [r for r in ch["rows"] if r["kind"] == "source_only"]
        by = Counter((r["lang"], r["source_ref"][0], r["source_kind"]) for r in extra)
        self.assertEqual(by, Counter({("greek", 13, mapping.KIND_NOT_IN_PINNED): 64,
                                      ("greek", 14, mapping.KIND_NOT_IN_PINNED): 42,
                                      ("latin", 13, mapping.KIND_SOURCE_ONLY): 65,
                                      ("latin", 14, mapping.KIND_SOURCE_ONLY): 42}))
        for r in extra:
            if r["lang"] == "greek":
                self.assertEqual((r["status"], r["reason"]), (STATUS_UNCERTAIN, mapping.REASON_NOT_IN_PINNED))
            self.assertEqual(r["after_saints"], [12, 13])
            self.assertTrue(r["text"])
            self.assertEqual(r["export_status"], "present")
        saints = [r for r in ch["rows"] if r["kind"] == "saints_verse"]
        self.assertEqual([r["verse"] for r in saints], list(range(1, 14)))
        for r in saints:                                          # Greek 13:1 is never read as Saints 12:1 etc.
            self.assertEqual([x["ref"] for x in r["langs"]["greek"]["refs"]], [[12, r["verse"]]])
        self.assertEqual(fx.absolute_path_hits(ch, folders=[self.root, _SANDBOX]), [])

    def test_greek_daniel_3_67_is_a_source_only_row(self):
        ch = C.compare_chapter(self.ctx, "daniel", 3).to_dict()
        extra = [r for r in ch["rows"] if r["kind"] == "source_only" and r["lang"] == "greek"]
        self.assertEqual([r["source_ref"] for r in extra], [[3, 67]])
        r, = extra
        self.assertEqual((r["status"], r["reason"], r["source_kind"]),
                         (STATUS_UNCERTAIN, mapping.REASON_NOT_IN_PINNED, mapping.KIND_NOT_IN_PINNED))
        self.assertEqual(r["text"], fx.placeholder("greek", "daniel", 3, 67))
        self.assertIn("before_saints", r)
        self.assertIsInstance(r["notes"], list)

    def test_tobit_book_and_chapters(self):
        b = C.compare_book(self.ctx, "Tobit")
        d = b.to_dict()
        self.assertEqual((d["book"], d["in_studio"], d["status"], d["reason"]),
                         ("tobit", False, STATUS_UNCERTAIN, mapping.REASON_NOT_IN_PINNED))
        n = sum(fx.TOBIT_COUNTS.values())
        self.assertEqual((d["chapters_compared"], d["rows_source_only"]), (len(fx.TOBIT_COUNTS), 2 * n))
        for ch in b.chapters:
            c = ch.to_dict()
            self.assertEqual((c["in_studio"], c["rows_saints"]), (False, 0))
            rows = c["rows"]
            self.assertEqual([(r["lang"], r["source_ref"]) for r in rows],
                             [(l, [c["chapter"], v]) for l in ("greek", "latin")
                              for v in range(1, fx.TOBIT_COUNTS[c["chapter"]] + 1)])
            for r in rows:
                self.assertEqual((r["kind"], r["status"], r["reason"], r["licence"]),
                                 ("source_only", STATUS_UNCERTAIN, mapping.REASON_NOT_IN_PINNED, None))
                self.assertEqual(r["text"], fx.placeholder(r["lang"], "tobit", *r["source_ref"]))
        one = C.compare_chapter(self.ctx, "tobit", 1).to_dict()
        self.assertEqual(one["rows_source_only"], 2 * fx.TOBIT_COUNTS[1])
        absent = C.compare_chapter(self.ctx, "tobit", 9).to_dict()               # a chapter the export lacks
        self.assertEqual((absent["status"], absent["reason"], absent["rows"]),
                         (STATUS_MISSING_DATA, "export_chapter_absent", []))
        v = C.compare_verse(self.ctx, "tobit", 1, 1).to_dict()                 # no Saints verse: never paired
        self.assertEqual({l: x["status"] for l, x in v["langs"].items()},
                         {l: STATUS_MISSING_DATA for l in ("greek", "hebrew", "latin")})
        self.assertEqual(fx.absolute_path_hits(d, folders=[self.root, _SANDBOX]), [])
        # a book the export lacks stays missing_data with no chapter
        self.assertEqual(C.compare_book(self.ctx, "judith").to_dict()["chapters"], [])

    def test_local_mode_invariants(self):
        summary = fx.local_mode_invariants(self, self.reader, ["daniel", "tobit"], chapters={"daniel": [3, 12]})
        self.assertGreater(summary["source_only"][mapping.KIND_NOT_IN_PINNED], 0)

    def test_tobit_report_renders_source_only_rows(self):
        """report.py writes a book outside the canon (``compare_book`` with ``in_studio`` False) as source-only
        rows: its own output folder, no Saints verse or Saints chapter counted, never paired by number."""
        from studio.trilingual import report as RP
        b = C.compare_book(self.ctx, "tobit").to_dict()
        out = Path(tempfile.mkdtemp(prefix="tobit_report_", dir=_SANDBOX)) / "out"
        w = RP.ReportWriter(out, True, claims=RP.compare_claims("tobit"))
        stats = RP.write_compare_book(w, b, parameters={})
        w.remove_stale()
        RP.write_summary(w)
        w.write_marker()
        n = sum(fx.TOBIT_COUNTS.values())
        self.assertEqual((stats["saints_verses"], stats["chapters"], stats["source_only_chapters"]),
                         (0, 0, len(fx.TOBIT_COUNTS)))
        self.assertEqual(stats["source_only_rows"], {"greek": n, "latin": n})
        self.assertFalse(stats["in_studio"])
        self.assertEqual(RP.book_dir("tobit"), RP.OUTSIDE_CANON_DIVISION + "/Tobit")
        md = (out / RP.chapter_md_rel("tobit", 1)).read_text(encoding="utf-8")
        self.assertTrue(md.startswith("# Tobit 1 — Greek · Hebrew · Latin (source-only rows)"), md[:80])
        self.assertIn("`uncertain_alignment` · not_in_pinned_versification — this book is outside the Saints.Bible canon", md)
        self.assertIn("### Source-only verse: Greek 1:1 (outside the Saints.Bible canon)", md)
        self.assertIn(fx.placeholder("latin", "tobit", 1, 22), md)
        self.assertNotIn("\n## ", md)                       # no Saints verse block
        self.assertEqual(md.count("### Source-only verse:"), 2 * fx.TOBIT_COUNTS[1])
        with gzip.open(out / RP.book_json_rel("tobit"), "rt", encoding="utf-8") as fh:
            payload = json.load(fh)
        self.assertEqual((payload["book"], payload["in_studio"], payload["division"], payload["folder"]),
                         ("tobit", False, RP.OUTSIDE_CANON_DIVISION, "Tobit"))
        rows = [r for ch in payload["chapters"] for r in ch["rows"]]
        self.assertEqual(len(rows), 2 * n)
        self.assertTrue(all(r["kind"] == "source_only" and r["status"] == STATUS_UNCERTAIN for r in rows))
        summary = (out / RP.SUMMARY_NAME).read_text(encoding="utf-8")
        self.assertIn("tobit (outside the Saints.Bible canon: source-only rows)", summary)
        self.assertIn("Saints verses: 0", summary)
        self.assertTrue((out / "summary" / "compare-99-tobit.json").is_file())
        self.assertEqual(fx.absolute_path_hits(payload, folders=[self.root, _SANDBOX]), [])


class PortableProvenanceTests(unittest.TestCase):
    def test_portable_reason(self):
        err = FileNotFoundError(2, "No such file or directory", "/home/someone/data/brooke.json")
        self.assertEqual(C._portable_reason(err), "FileNotFoundError: No such file or directory (brooke.json)")
        err = PermissionError(13, "Permission denied", "C:\\Users\\someone\\cache\\x.json")
        self.assertEqual(C._portable_reason(err, shown="vendored/x.json"),
                         "PermissionError: Permission denied (vendored/x.json)")
        err = ValueError("bad JSON in /tmp/abc/def/keyed.json at line 3; see C:\\x\\y.json")
        got = C._portable_reason(err)
        self.assertEqual(got, "ValueError: bad JSON in keyed.json at line 3; see y.json")
        self.assertEqual(fx.absolute_path_hits([got]), [])
        err = ValueError("cannot read %s" % (Path(_SANDBOX) / "k.json"))
        self.assertEqual(C._portable_reason(err, Path(_SANDBOX) / "k.json", "k.json"), "ValueError: cannot read k.json")

    def test_describe_and_outputs_are_portable(self):
        ctx = world_ctx()
        desc = ctx.describe()
        self.assertEqual(fx.absolute_path_hits(desc, folders=[_SANDBOX, ROOT, Path.home()]), [])
        self.assertEqual(desc["exports_root"], exports.portable_location(ctx.reader.root))
        d = C.compare_verse(ctx, "genesis", 1, 5).to_dict()
        self.assertEqual(fx.absolute_path_hits(d, folders=[_SANDBOX, ROOT, Path.home()]), [])
        ch = C.compare_chapter(ctx, "jeremiah", 40).to_dict()
        self.assertEqual(fx.absolute_path_hits(ch, folders=[_SANDBOX, ROOT, Path.home()]), [])


# =====================================================================================================
# the lexical relation of an apparatus unit (field contract: lexical_relation / lemmas / unresolved_tokens /
# distinct_lemmas; same_lemmas == (lexical_relation == 'same'))
# =====================================================================================================

class LexicalRelationTests(unittest.TestCase):
    """``compare.lexical_relation`` on token lists with given lemma ids (None = unresolved)."""

    def rel(self, *readings):
        return C.lexical_relation([list(r) for r in readings])

    def test_vocabulary(self):
        self.assertEqual(C.LEXICAL_RELATIONS, ("same", "different", "undetermined"))
        self.assertEqual((C.LEX_SAME, C.LEX_DIFFERENT, C.LEX_UNDETERMINED), C.LEXICAL_RELATIONS)

    def test_equal_sets_are_same(self):
        r = self.rel([("θεὸς", 1), ("γῆ", 2)], [("γῆ", 2), ("θεὸς", 1)])            # order does not matter
        self.assertEqual((r["relation"], r["difference_confirmed"], r["undetermined_tokens"]), (C.LEX_SAME, None, []))
        self.assertEqual([x["lemma_ids"] for x in r["readings"]], [[1, 2], [1, 2]])
        self.assertIn("no unresolved content token", r["reason"])

    def test_gen_5_9_shape_no_exclusive_lemma_but_different_sets(self):
        """The old rule (no reading has a lemma no other reading has) called this 'same'."""
        r = self.rel([("ἑκατὸν", 1), ("ἐνενήκοντα", 2), ("ἔτη", 3)],
                     [("ἔτη", 3), ("ἑκατὸν", 1), ("ἐννεήκοντα", None)],
                     [("ἑκατὸν", 1), ("ἐνενήκοντα", 2)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, True))
        self.assertEqual([x["lemma_ids"] for x in r["readings"]], [[1, 2, 3], [1, 3], [1, 2]])
        self.assertEqual(r["readings"][1]["unresolved_content"], ["ἐννεήκοντα"])

    def test_difference_not_confirmed_when_the_reading_lacking_a_lemma_has_unresolved_content(self):
        r = self.rel([("θεὸς", 1), ("γῆ", 2)], [("θεὸς", 1), ("ἄγνωστον", None)])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, False))
        self.assertIn("not confirmed", r["reason"])
        r = self.rel([("θεὸς", 1), ("γῆ", 2)], [])                                  # an omission: confirmed
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, True))

    def test_unresolved_content_makes_equal_sets_undetermined(self):
        r = self.rel([("θεὸς", 1)], [("θεὸς", 1), ("ἄγνωστον", None)])
        self.assertEqual(r["relation"], C.LEX_UNDETERMINED)
        self.assertEqual(r["undetermined_tokens"], [{"reading": 1, "tokens": ["ἄγνωστον"]}])
        self.assertIsNone(r["difference_confirmed"])
        self.assertIn("could hide a difference", r["reason"])

    def test_negation_counts_as_content(self):
        r = self.rel([("οὐκ", None), ("οἶδα", 7)], [("οἶδα", 7)])
        self.assertEqual(r["relation"], C.LEX_UNDETERMINED)
        self.assertEqual(r["readings"][0]["unresolved_content"], ["οὐκ"])
        r = self.rel([("καὶ", None), ("οἶδα", 7)], [("οἶδα", 7)])                     # a function word only
        self.assertEqual((r["relation"], r["function_words_differ"]), (C.LEX_SAME, True))
        self.assertEqual((r["readings"][0]["unresolved"], r["readings"][0]["unresolved_content"]), (["καὶ"], []))

    def test_unresolved_spelling_alike_in_every_reading_is_same(self):
        r = self.rel([("θεὸς", 1), ("ἐννεήκοντα", None)], [("ἐννεήκοντα", None), ("θεός", 1)])
        self.assertEqual(r["relation"], C.LEX_SAME)
        self.assertIn("same unresolved spelling", r["reason"])
        r = self.rel([("θεὸς", 1), ("ἐννεήκοντα", None)], [("θεὸς", 1), ("ἐνενήκοντα", None)])  # spelt apart
        self.assertEqual(r["relation"], C.LEX_UNDETERMINED)
        self.assertEqual([x["reading"] for x in r["undetermined_tokens"]], [0, 1])

    def test_spelling_propagation(self):
        r = self.rel([("ᾔδει", 5)], [("Ἤδει", None)])
        self.assertEqual(r["relation"], C.LEX_SAME)
        self.assertEqual(r["readings"][1]["spelling_resolved"], [{"token": "Ἤδει", "lemma_id": 5, "from_reading": 0}])
        self.assertEqual((r["readings"][1]["lemma_ids"], r["readings"][1]["unresolved"]), ([5], []))
        # a spelling that resolves to two lemmas in the unit is not propagated
        r = self.rel([("λόγος", 1)], [("λόγος", 2)], [("λόγος", None)])
        self.assertEqual(r["readings"][2]["spelling_resolved"], [])
        self.assertEqual((r["relation"], r["difference_confirmed"]), (C.LEX_DIFFERENT, True))

    def test_function_words_differ_is_reported_apart(self):
        r = self.rel([("ὁ", None), ("θεὸς", 1)], [("θεὸς", 1)])
        self.assertEqual((r["relation"], r["function_words_differ"]), (C.LEX_SAME, True))
        r = self.rel([("θεὸς", 1)], [("θεὸς", 1)])
        self.assertFalse(r["function_words_differ"])


# =====================================================================================================
# undetermined findings: shared source verses, empty and missing pack streams (Codex QA, WIP 2986cf5)
# =====================================================================================================
#
# Genesis 5 in the real versification: Latin 5:31 is shared by Saints 5:31 (first target: the pack files all its
# words there) and Saints 5:32 (secondary target: no Latin lemma is filed there).  The mini world below reuses
# the lemma ids of the Genesis 1 world, so the world's bridge and lemmatizer apply.
#
#   Saints 5:29  all three sets stand for the verse; Greek adds the idiomatic 'one' (ἕνα = 1)
#   Saints 5:30  the Latin text is there but no Latin lemma is filed            -> Latin lemma scope 'empty'
#   Saints 5:31  Latin 5:31 is shared and this is its first target              -> 'superset'
#   Saints 5:32  Latin 5:31 is shared and this is a secondary target            -> 'partial'
#                (Greek adds 'light' against the Hebrew; the old code said the Latin follows the Hebrew
#                because it compared against the empty Latin set, although the Latin text has 'lux')

SHARED_G = {29: "θεὸς γῆ ἕνα", 30: "θεὸς γῆ", 31: "θεὸς γῆ", 32: "οὐρανὸς ποιεῖ φῶς"}
SHARED_H = {29: "אֱלֹהִים אֶרֶץ", 30: "אֱלֹהִים אֶרֶץ", 31: "אֱלֹהִים אֶרֶץ", 32: "שָׁמַיִם עָשָׂה"}
SHARED_L = {29: "deus terra", 30: "deus terra", 31: "deus terra caelum facit lux"}
SHARED_POST = {
    "greek": {101: [29, 30, 31], 102: [29, 30, 31], 103: [32], 104: [32], 105: [32]},
    "hebrew": {201: [29, 30, 31], 202: [29, 30, 31], 203: [32], 204: [32]},
    "latin": {301: [29, 31], 302: [29, 31], 303: [31], 304: [31], 305: [31]},      # nothing at 5:30 / 5:32
}


def write_shared_world(root: Path, langs=("greek", "hebrew", "latin")) -> dict:
    ex = root / "exports"
    for lang, verses in (("greek", SHARED_G), ("hebrew", SHARED_H), ("latin", SHARED_L)):
        fx.write_chapter(ex, fx.chapter_payload(lang, "genesis", 5, dict(verses)))
    packs = {}
    for lang, lemmas in (("greek", G_LEMMAS), ("hebrew", H_LEMMAS), ("latin", L_LEMMAS)):
        if lang not in langs:
            continue
        post = SHARED_POST[lang]
        postings = {lid: sorted(fx.anchor(GEN_ORDER, 5, v) for v in vs) for lid, vs in post.items()}
        packs[lang] = (_with_counts(lemmas, post), postings)
    return {"exports": ex, "pack": fx.write_pack(root / "pack", packs)}


def shared_ctx(langs=("greek", "hebrew", "latin"), **kw) -> C.CompareContext:
    w = _World.get()
    root = Path(tempfile.mkdtemp(prefix="shared_", dir=_SANDBOX))
    paths = write_shared_world(root, langs)
    reader = exports.ExportsReader(paths["exports"], open_only=True)
    return C.CompareContext(reader, pack.ConcordancePack(paths["pack"]), w["bridge"], w["lemmatizer"], **kw)


class UndeterminedFindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = shared_ctx()
        cls.rows = {v: C.compare_verse(cls.ctx, "genesis", 5, v).to_dict() for v in (29, 30, 31, 32)}

    def test_lemma_scopes(self):
        got = {v: {l: (x["lemma_scope"], x["pack_filing"], x["text_scope"]) for l, x in d["langs"].items()}
               for v, d in self.rows.items()}
        self.assertEqual(got[29]["latin"], (C.SCOPE_VERSE, "complete", C.SCOPE_VERSE))
        self.assertEqual(got[30]["latin"], (C.SCOPE_EMPTY, "none", C.SCOPE_VERSE))
        self.assertEqual(got[31]["latin"], (C.SCOPE_SUPERSET, "complete", C.SCOPE_SHARED_SPAN))
        self.assertEqual(got[32]["latin"], (C.SCOPE_PARTIAL, "secondary_target", C.SCOPE_SHARED_SPAN))
        for v in (29, 30, 31, 32):
            self.assertEqual(got[v]["greek"][0], C.SCOPE_VERSE)
            self.assertEqual(got[v]["hebrew"][0], C.SCOPE_VERSE)
        lat = self.rows[32]["langs"]["latin"]
        self.assertEqual(lat["text"], SHARED_L[31])                    # the whole shared source verse
        self.assertIn("secondary target", lat["lemma_scope_reason"])
        self.assertIn("5:31", lat["lemma_scope_reason"])

    def test_latin_affinity_secondary_target_is_undetermined(self):
        d = self.rows[32]
        plus, = d["pairs"]["heb-grc"]["unmatched"]["b"]              # the Greek plus is still found
        self.assertEqual(plus["lemma"], "φῶς")
        lf = d["latin_follows"]
        self.assertEqual((lf["status"], lf["summary"]["verdict"], lf["items"]), ("undetermined", "undetermined", []))
        st, = lf["streams"]
        self.assertEqual((st["lang"], st["cause"], st["lemma_scope"], st["pack_filing"]),
                         ("latin", "secondary_shared_target", C.SCOPE_PARTIAL, "secondary_target"))
        self.assertIn("secondary target", lf["reason"])
        self.assertNotIn(lf["summary"]["verdict"], ("hebrew", "neither", "greek", "mixed"))

    def test_latin_affinity_primary_target_and_empty_set_are_undetermined(self):
        lf = self.rows[31]["latin_follows"]
        self.assertEqual((lf["status"], [(s["lang"], s["cause"]) for s in lf["streams"]]),
                         ("undetermined", [("latin", "primary_shared_target")]))
        lf = self.rows[30]["latin_follows"]
        self.assertEqual((lf["status"], [(s["lang"], s["cause"]) for s in lf["streams"]]),
                         ("undetermined", [("latin", "no_lemmas_filed")]))
        lf = self.rows[29]["latin_follows"]
        self.assertEqual((lf["status"], lf["streams"]), ("computed", []))

    def test_pairwise_findings_against_unusable_sets_are_undetermined(self):
        for v in (30, 31, 32):
            d = self.rows[v]
            for name in ("lat-grc", "lat-heb"):
                p = d["pairs"][name]
                self.assertEqual(p["coverage"]["status"], "undetermined", (v, name))
                self.assertIsNone(p["coverage"]["value"], (v, name))                # never a 0 coverage
                self.assertIsNone(p["unmatched"], (v, name))                        # no pluses / minuses
                self.assertIsNone(p["unbridgeable"], (v, name))
                self.assertEqual(p["numbers"]["verdict"], "undetermined", (v, name))
                self.assertEqual((p["names"]["status"], p["names"]["unmatched_a"], p["names"]["unmatched_b"]),
                                 ("undetermined", [], []))
                self.assertEqual({u["finding"] for u in p["undetermined"]} >= {"coverage", "unmatched", "names",
                                                                                 "numbers"}, True)
                self.assertFalse([s for s in p["signals"] if s["signal"] in ("low_lexical_coverage", "numbers_differ")])
            hg = d["pairs"]["heb-grc"]
            self.assertEqual(hg["coverage"]["status"], "computed")
        # the length ratio needs the text of this verse only: undetermined for the shared Latin verse
        self.assertEqual(self.rows[30]["pairs"]["lat-grc"]["length"]["status"], "computed")
        for v in (31, 32):
            ln = self.rows[v]["pairs"]["lat-grc"]["length"]
            self.assertEqual((ln["status"], ln["outlier"], ln["ratio"]), ("undetermined", False, None))
            self.assertIn("shared", ln["reason"])
        # numbers of a partial set are not 'confirmed' against it (that would drop real number words)
        self.assertTrue(self.rows[32]["numbers"]["latin"]["confirmation"].startswith("none"))
        self.assertEqual(self.rows[29]["numbers"]["latin"]["confirmation"], "pack lemmas of the verse")

    def test_numbers_differ_minor(self):
        d = self.rows[29]
        self.assertEqual(d["numbers"]["greek"]["values"], [1])                      # ἕνα, from the form table
        self.assertEqual({k: p["numbers"]["verdict"] for k, p in d["pairs"].items()},
                         {"heb-grc": "differ_minor", "lat-grc": "differ_minor", "lat-heb": "none"})
        sig = sorted((s["pair"], s["signal"]) for s in d["signals"] if s["signal"].startswith("numbers"))
        self.assertEqual(sig, [("heb-grc", "numbers_differ_minor"), ("lat-grc", "numbers_differ_minor")])

    def test_apparatus_support_needs_a_verse_set(self):
        sup = C._support(self.ctx, [101], "latin", set(), ("undetermined", "latin lemma scope partial"))
        self.assertEqual((sup["status"], sup["reason"], sup["score"]), ("undetermined", "latin lemma scope partial", None))
        self.assertEqual(C._support(self.ctx, [101], "latin", set(), False)["status"], "not_available")

    def test_missing_pack_stream(self):
        ctx = shared_ctx(langs=("greek", "hebrew"))                                  # no Latin pack at all
        d = C.compare_verse(ctx, "genesis", 5, 29).to_dict()
        lat = d["langs"]["latin"]
        self.assertEqual((lat["lemma_scope"], lat["pack_filing"]), (C.SCOPE_UNAVAILABLE, "pack_pack_file_absent"))
        lf = d["latin_follows"]
        self.assertEqual([(s["lang"], s["cause"]) for s in lf["streams"]], [("latin", "missing_pack_stream")])
        self.assertEqual(lf["status"], "undetermined")
        self.assertEqual(d["pairs"]["lat-grc"]["coverage"]["status"], "undetermined")
        self.assertEqual(d["pairs"]["heb-grc"]["coverage"]["status"], "computed")


class KeyedFileTests(unittest.TestCase):
    def broken(self, name, content):
        d = Path(tempfile.mkdtemp(prefix="keyed_broken_", dir=_SANDBOX))
        p = d / name
        if content is not None:
            p.write_text(content, encoding="utf-8")
        return p

    def assert_unavailable(self, ctx, needle):
        self.assertEqual(ctx.keyed_status["status"], C.W_KEYED_UNAVAILABLE)
        self.assertIn(needle, ctx.keyed_status["reason"])
        w, = [x for x in ctx.warnings if x["warning"] == C.W_KEYED_UNAVAILABLE]
        self.assertIn(needle, w["reason"])
        self.assertEqual(ctx.describe()["keyed_apparatus"]["status"], C.W_KEYED_UNAVAILABLE)
        d = C.compare_verse(ctx, "genesis", 1, 5).to_dict()
        self.assertEqual(d["keyed_apparatus"], [])
        self.assertEqual(d["keyed_apparatus_status"]["status"], C.W_KEYED_UNAVAILABLE)
        self.assertIn(C.W_KEYED_UNAVAILABLE, [x["warning"] for x in d["warnings"]])
        self.assertNotIn(_SANDBOX, json.dumps(d, ensure_ascii=False))           # no local path in the output
        t = C.compare_verse(ctx, "tobit", 1, 1).to_dict()
        self.assertIn(C.W_KEYED_UNAVAILABLE, [x["warning"] for x in t["warnings"]])

    def test_broken_files_are_reported_not_skipped(self):
        bad_entry = synthetic_keyed_entry(voting=True)
        cases = {
            "not json": (self.broken("k.json", "{not json"), "JSONDecodeError"),
            "wrong schema": (self.broken("k.json", json.dumps({"schema": "x", "entries": []})), "schema"),
            "invalid entry": (self.broken("k.json", json.dumps({"schema": K.SCHEMA, "entries": [bad_entry]})),
                              "voting must be false"),
            "missing": (self.broken("absent.json", None), "FileNotFoundError"),
        }
        for name, (path, needle) in cases.items():
            with self.subTest(name):
                self.assert_unavailable(world_ctx(keyed_path=path), needle)

    def test_broken_vendored_file(self):
        path = self.broken("brooke_mclean_verified.json", '{"schema": "saints-trilingual-keyed-apparatus/v1"')
        with mock.patch.object(K, "DEFAULT_PATH", path):
            self.assert_unavailable(world_ctx(), "JSONDecodeError")

    def test_vendored_file_available(self):
        ctx = world_ctx()
        self.assertEqual((ctx.keyed_status["status"], ctx.keyed_status["entries"], ctx.keyed_status["source"]),
                         ("available", 1, "vendored/brooke_mclean_verified.json"))
        self.assertFalse([w for w in ctx.warnings if w["warning"].startswith("keyed")])
        d = C.compare_verse(ctx, "genesis", 1, 5).to_dict()
        self.assertEqual((d["keyed_apparatus_status"]["status"], d["warnings"]), ("available", []))

    def test_lookup_failure_is_a_verse_warning(self):
        ctx = world_ctx(keyed=[synthetic_keyed_entry()])
        with mock.patch.object(K, "entries_for_saints", side_effect=KeyError("broken table")):
            d = C.compare_verse(ctx, "genesis", 1, 5).to_dict()
        self.assertEqual(d["keyed_apparatus"], [])
        self.assertEqual(d["keyed_apparatus_status"]["cause"], C.W_KEYED_LOOKUP)
        self.assertIn(C.W_KEYED_LOOKUP, [w["warning"] for w in d["warnings"]])


class MappingOpinionTests(unittest.TestCase):
    def test_tvtms_is_the_default_and_can_be_disabled(self):
        ctx = world_ctx()
        self.assertEqual((ctx.opinion_names, ctx.opinion_source), (["tvtms"], "default"))
        self.assertEqual(ctx.describe()["mapping_opinions"], ["tvtms"])
        d = C.compare_verse(ctx, "genesis", 1, 15).to_dict()
        self.assertEqual(d["mapping_opinions"], ["tvtms"])
        self.assertIn("tvtms", json.dumps(mapping.saints_row("genesis", 1, 15, opinions=ctx.opinions).to_dict()))
        off = world_ctx(opinions={})
        self.assertEqual((off.opinion_names, off.opinion_source), ([], "none"))
        self.assertEqual(C.compare_verse(off, "genesis", 1, 15).to_dict()["mapping_opinions"], [])

    def test_disagreement_is_uncertain_alignment(self):
        def fake(lang, book, c, v):
            return [(c, v + 1)] if lang == "hebrew" else None
        ctx = world_ctx(opinions={"fake": fake})
        self.assertEqual((ctx.opinion_names, ctx.opinion_source), (["fake"], "given"))
        d = C.compare_verse(ctx, "genesis", 1, 15).to_dict()
        h = d["langs"]["hebrew"]
        self.assertEqual((h["status"], h["reason"]), (STATUS_UNCERTAIN, mapping.REASON_SOURCES_DISAGREE))
        self.assertTrue(any("fake" in n for n in h["notes"]))
        self.assertEqual([r["ref"] for r in h["refs"]], [[1, 15]])                  # the Studio's refs stay
        self.assertEqual(d["langs"]["latin"]["status"], STATUS_ALIGNED)

    def test_unreadable_tvtms_is_a_warning(self):
        from studio.trilingual.versions import tvtms as T
        with mock.patch.object(T, "mapping_opinion", side_effect=OSError("tables unreadable")):
            ctx = world_ctx()
        self.assertEqual(ctx.opinion_names, [])
        w, = [x for x in ctx.warnings if x["warning"] == C.W_OPINION_UNAVAILABLE]
        self.assertIn("tables unreadable", w["reason"])
        d = C.compare_verse(ctx, "genesis", 1, 15).to_dict()
        self.assertIn(C.W_OPINION_UNAVAILABLE, [x["warning"] for x in d["warnings"]])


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


def check_apparatus_invariants(tc, ap, where=()):
    """Field contract of an apparatus block on any exports: the relation follows from the per-reading sets."""
    tc.assertIn(ap["status"], ("computed", "not_applicable", STATUS_MISSING_DATA), where)
    for u in ap.get("units", []):
        w = tuple(where) + (u["source_ref"], u["slot_index"])
        rel = u["lexical_relation"]
        tc.assertIn(rel, C.LEXICAL_RELATIONS, w)
        tc.assertIs(u["same_lemmas"], rel == C.LEX_SAME, w)
        tc.assertEqual(u["lexical_basis"], C.LEXICAL_BASIS, w)
        rs = u["readings"]
        tc.assertGreaterEqual(len(rs), 2, w)
        # content lemmas counted with repeats (review of 5 Dec 2026: a repeated word is a difference)
        bags = [frozenset({**{lem: 1 for lem in r["lemmas"]},
                           **{x["lemma"]: x["count"] for x in r["repeated_lemmas"]}}.items()) for r in rs]
        pairs = u["orthographic_pairs"]
        for r in rs:
            tc.assertEqual(len(r["lemmas"]), len(r["lemma_ids"]), w)
            tc.assertTrue(set(r["distinct_lemmas"]) <= set(r["lemmas"]), w)
            tc.assertTrue(set(r["unresolved_content_tokens"]) <= set(r["unresolved_tokens"]), w)
            tc.assertTrue({x["lemma"] for x in r["repeated_lemmas"]} <= set(r["lemmas"]), w)
            tc.assertTrue(all(x["count"] > 1 for x in r["repeated_lemmas"]), w)
        for x in pairs:  # a resolved word against an unresolved one or a function word, never two content lemmas
            other = rs[x["other_reading"]]
            # the compared text: the expansion of a reading written 'raw (= expansion)'
            other_toks = L.tokenize("greek", L.reading_for_compare(other["reading"]))
            pieces = x["other_token"].split(" ")
            tc.assertIn(x["basis"], ("orthographic_key", "same_letters", "word_division", "near_spelling"), w)
            if x["basis"] == "orthographic_key":
                tc.assertIn(x["other_token"], other["unresolved_content_tokens"], w)
                tc.assertEqual(C._ortho_key(x["other_token"]), C._ortho_key(x["token"]), w)
            elif x["basis"] == "same_letters":
                tc.assertTrue(L.is_greek_function_token(x["other_token"]), w)
                tc.assertIn(x["other_token"], other_toks, w)
                tc.assertEqual(L.greek_bare(x["other_token"]), L.greek_bare(x["token"]), w)
            elif x["basis"] == "word_division":         # 2 or 3 adjacent words of the other reading join to it
                tc.assertTrue(2 <= len(pieces) <= C.LEXICAL_DIVISION_MAX_WORDS, w)
                tc.assertTrue(any(other_toks[i:i + len(pieces)] == pieces for i in range(len(other_toks))), w)
                tc.assertEqual(C._ortho_key("".join(pieces)), C._ortho_key(x["token"]), w)
                for t in pieces:
                    tc.assertTrue(t in other["unresolved_content_tokens"] or L.is_greek_function_token(t), w)
            else:                                       # near_spelling: a lone unmarked preposition
                tc.assertEqual(other_toks, [x["other_token"]], w)
                tc.assertIn(L.greek_bare(x["other_token"]), C.LEXICAL_FRAGMENT_FORMS, w)
                tc.assertEqual((C._accent(x["other_token"]), C._breathing(x["other_token"])), (None, None), w)
            tc.assertIn(x["lemma"], rs[x["reading"]]["lemmas"], w)
        if rel == C.LEX_DIFFERENT:
            tc.assertGreater(len(set(bags)), 1, w)
            tc.assertIn(u["difference_confirmed"], (True, False), w)
        else:
            if not pairs:
                tc.assertEqual(len(set(bags)), 1, w)
            tc.assertIsNone(u["difference_confirmed"], w)
        if rel == C.LEX_SAME:
            tc.assertEqual((u["undetermined_tokens"], pairs), ([], []), w)
        if rel == C.LEX_UNDETERMINED:
            tc.assertTrue(u["undetermined_tokens"] or pairs, w)
        else:
            tc.assertEqual(u["undetermined_tokens"], [], w)
        if any(r["distinct_lemmas"] for r in rs):
            # an exclusive lemma is a difference, unless the readings that lack it hold an unresolved word spelt
            # like it (orthographic pair): then the unit is undetermined
            tc.assertIn(rel, (C.LEX_DIFFERENT, C.LEX_UNDETERMINED) if pairs else (C.LEX_DIFFERENT,), w)


@unittest.skipUnless(_HAVE_EXPORTS and _HAVE_PACK, "committed chapter exports / Concordance pack not found")
class RealDataTests(unittest.TestCase):
    """The committed exports and pack.  Facts measured on the public snapshot (GitHub main 8cba0d5: words of a
    text, apparatus units, numbers, bridge links, source-only rows) are asserted after
    ``fx.require_public_snapshot`` (skipped on other local exports, inside a subTest where the rest of a test
    still runs); the ``test_local_mode_*`` tests check invariants on any exports."""

    @classmethod
    def setUpClass(cls):
        cache = _cache_dir()
        cls.ctx = C.CompareContext.default(bridge_cache=cache / "bridge.json.gz",
                                           lemmatizer_cache=cache / "lemmatizer.json.gz")

    def cv(self, book, c, v):
        return C.compare_verse(self.ctx, book, c, v).to_dict()

    def public_snapshot(self, what, pack_too=True):
        return fx.require_public_snapshot(self, exports=True, pack=pack_too, what=what)

    def _raw(self, lang, book, ch, v):
        path = self.ctx.reader.chapter_files(lang, book)[ch]
        data = json.loads(path.read_text(encoding="utf-8"))
        return next(x["critical_text"] for x in data["verses"] if x["verse"] == v)

    def test_bridge_sanity_pairs(self):
        self.public_snapshot("bridge links learned from the public pack", pack_too=True)
        br, pk = self.ctx.bridge, self.ctx.pack
        for (a, ka), (b, kb) in [(("hebrew", "H3068"), ("greek", "G2962")), (("hebrew", "H0430"), ("greek", "G2316")),
                                 (("latin", "lat:deus"), ("greek", "G2316")),
                                 (("latin", "lat:dominus"), ("greek", "G2962")),
                                 (("latin", "lat:rex"), ("greek", "G0935")), (("latin", "lat:terra"), ("greek", "G1093")),
                                 (("hebrew", "H0776"), ("greek", "G1093")), (("hebrew", "H4428"), ("greek", "G0935"))]:
            ia, ib = pk.lang(a).lemma(ka).id, pk.lang(b).lemma(kb).id
            ln = br.find(a, ia, b, ib)
            self.assertIsNotNone(ln, (ka, kb))
            self.assertTrue(ln.linked, (ka, kb))
            self.assertEqual(ln.rank, 1, (ka, kb))
            self.assertGreaterEqual(ln.cooc, B.DEFAULT_PARAMS["min_cooc"])
            self.assertIn(ib, br.partners(a, ia, b))

    def test_number_words_exist_in_the_pack(self):
        t = json.loads(C._NUMBERS_PATH.read_text(encoding="utf-8"))
        for lang, keys in t["values"].items():
            for key in keys:
                self.assertIsNotNone(self.ctx.pack.lang(lang).lemma(key), (lang, key))

    def test_psalm_9_22_is_hebrew_10_1_and_superscriptions(self):
        d = self.cv("psalms", 9, 22)
        h = d["langs"]["hebrew"]
        self.assertEqual([r["ref"] for r in h["refs"]], [[10, 1]])
        self.assertEqual(h["text"], self._raw("hebrew", "psalms", 10, 1))
        d1 = self.cv("psalms", 9, 1)
        self.assertEqual({l: [r["ref"] for r in x["refs"]] for l, x in d1["langs"].items()},
                         {"greek": [[9, 1]], "hebrew": [[9, 1]], "latin": [[9, 1]]})
        d10 = self.cv("psalms", 10, 1)
        self.assertEqual([r["ref"] for r in d10["langs"]["latin"]["refs"]], [[10, 1], [10, 2]])
        self.assertEqual(d10["langs"]["hebrew"]["refs"][0]["ref"], [11, 1])
        with self.subTest("public snapshot"):
            self.public_snapshot("the words of Ps 9:1, 9:22 and 10:1", pack_too=False)
            self.assertTrue(_consonants(h["text"]).startswith("למה"))
            self.assertIn(_nfc("ἀφέστηκας"), _nfc(d["langs"]["greek"]["text"]))
            self.assertIn("recessisti", d["langs"]["latin"]["text"])
            self.public_snapshot("the Ps 9:22 pair status", pack_too=True)
            self.assertEqual(d["pairs"]["heb-grc"]["status"], STATUS_ALIGNED)
            self.assertIn("למנצח", _consonants(d1["langs"]["hebrew"]["text"]))
            self.assertIn(_nfc("κρυφίων"), _nfc(d1["langs"]["greek"]["text"]))
            self.assertTrue(d10["langs"]["latin"]["text"].startswith("In finem. Psalmus David."))

    def test_daniel_3_additions_are_missing_material_in_hebrew(self):
        for v in range(24, 91):
            d = self.cv("daniel", 3, v)
            self.assertEqual(d["langs"]["hebrew"]["status"], STATUS_MISSING_MATERIAL, v)
            self.assertEqual(d["pairs"]["heb-grc"]["status"], STATUS_MISSING_MATERIAL, v)
            self.assertNotEqual(d["langs"]["latin"]["status"], STATUS_MISSING_DATA, v)
            if not 67 <= v <= 70:
                self.assertTrue(d["langs"]["greek"]["text"], v)
        with self.subTest("public snapshot"):
            self.public_snapshot("the words and pair status of Dan 3:24")
            d = self.cv("daniel", 3, 24)
            self.assertIn(_nfc("περιεπάτουν"), _nfc(d["langs"]["greek"]["text"]))
            self.assertEqual(d["pairs"]["lat-grc"]["status"], STATUS_ALIGNED)

    def test_daniel_4_theodotion_text_old_greek_apparatus_only(self):
        d = self.cv("daniel", 4, 4)
        g = d["langs"]["greek"]
        self.assertEqual([r["ref"] for r in g["refs"]], [[4, 4]])
        self.assertTrue(any("Theodotion" in n for n in g["notes"]))
        self.assertEqual(g["text"], self._raw("greek", "daniel", 4, 4))           # the critical (Theodotion) text
        self.public_snapshot("the Old Greek apparatus entries and source-only rows of Daniel 4")
        og = [r for u in d["apparatus"]["units"] for r in u["readings"] if "OG-Daniel" in r["witnesses"]]
        self.assertTrue(og)
        for r in og:
            self.assertEqual(r["role"], "variant")
            self.assertTrue(r["apparatus_only"])
            if not r["omission"]:
                self.assertNotEqual(_nfc(r["reading"]), _nfc(g["text"]))           # an entry, not the text
        texts = json.dumps(d["langs"], ensure_ascii=False)
        self.assertNotIn("OG-Daniel", texts)                                        # never witness text
        ch = C.compare_chapter(self.ctx, "daniel", 4).to_dict()
        rows = [(r["kind"], r.get("verse"), r.get("source_ref")) for r in ch["rows"]]
        i = rows.index(("saints_verse", 5, None))
        self.assertEqual(rows[i + 1:i + 5], [("source_only", None, [4, v]) for v in (6, 7, 8, 9)])
        so = ch["rows"][i + 1]
        self.assertEqual((so["lang"], so["text"]), ("greek", self._raw("greek", "daniel", 4, 6)))

    def test_jeremiah_33_14_after_saints_40_13(self):
        d = C.compare_chapter(self.ctx, "jeremiah", 40).to_dict()
        rows = [(r["kind"], r.get("verse"), r.get("lang"), r.get("source_ref")) for r in d["rows"]]
        i = rows.index(("saints_verse", 13, None, None))
        self.public_snapshot("the Hebrew source-only rows of Jeremiah 33:14-26", pack_too=False)
        self.assertEqual(rows[i + 1:i + 14], [("source_only", None, "hebrew", [33, v]) for v in range(14, 27)])
        row = d["rows"][i + 1]
        self.assertEqual(row["after_saints"], [40, 13])
        self.assertEqual(row["text"], self._raw("hebrew", "jeremiah", 33, 14))
        self.assertEqual(row["reason"], mapping.REASON_NO_SAINTS_COUNTERPART)

    def test_tobit_missing_data(self):
        d = self.cv("tobit", 1, 1)
        self.assertEqual({l: (x["status"], x["reason"]) for l, x in d["langs"].items()},
                         {l: (STATUS_MISSING_DATA, mapping.REASON_BOOK_NOT_IN_STUDIO) for l in ("greek", "hebrew", "latin")})

    def test_latin_numbers_27_3_shared_by_two_saints_verses(self):
        seen = {}
        for v in (3, 4):
            lat = self.cv("numbers", 27, v)["langs"]["latin"]
            ref, = lat["refs"]
            self.assertEqual((ref["ref"], ref["shared"], ref["saints_targets"]), ([27, 3], True, [[27, 3], [27, 4]]))
            self.assertEqual(lat["status"], STATUS_UNCERTAIN)
            self.assertEqual(lat["text"], self._raw("latin", "numbers", 27, 3))
            seen[v] = (ref["primary"], lat["pack_filing"])
        self.assertEqual(seen[3][0], True)
        self.assertEqual(seen[4], (False, "secondary_target"))

    def test_latin_affinity_num_27_3_4_is_undetermined(self):
        # Latin (and Greek) Num 27:3 is shared by Saints 27:3 and 27:4; the pack files its words under 27:3
        d4 = self.cv("numbers", 27, 4)
        self.assertEqual((d4["langs"]["latin"]["lemma_scope"], d4["langs"]["greek"]["lemma_scope"],
                          d4["langs"]["hebrew"]["lemma_scope"]), (C.SCOPE_PARTIAL, C.SCOPE_PARTIAL, C.SCOPE_VERSE))
        lf = d4["latin_follows"]
        self.assertEqual((lf["status"], lf["summary"]["verdict"], lf["items"]), ("undetermined", "undetermined", []))
        causes = {s["lang"]: s["cause"] for s in lf["streams"]}
        self.assertEqual(causes, {"greek": "secondary_shared_target", "latin": "secondary_shared_target"})
        self.assertIn("latin numbers 27:3", lf["reason"])
        d3 = self.cv("numbers", 27, 3)
        lf = d3["latin_follows"]
        self.assertEqual({s["lang"]: s["cause"] for s in lf["streams"]},
                         {"greek": "primary_shared_target", "latin": "primary_shared_target"})
        for d in (d3, d4):
            for name, p in d["pairs"].items():
                self.assertEqual(p["coverage"]["status"], "undetermined", name)
                self.assertIsNone(p["coverage"]["value"], name)
                self.assertIsNone(p["unmatched"], name)
                self.assertEqual(p["numbers"]["verdict"], "undetermined", name)

    def test_latin_affinity_gen_5_32_secondary_target(self):
        # Latin Gen 5:31 is shared by Saints 5:31 and 5:32; before the fix 5:32 said 'neither'
        d = self.cv("genesis", 5, 32)
        lf = d["latin_follows"]
        self.assertEqual((lf["status"], [(s["lang"], s["cause"]) for s in lf["streams"]]),
                         ("undetermined", [("latin", "secondary_shared_target")]))
        self.assertEqual(d["pairs"]["heb-grc"]["coverage"]["status"], "computed")
        self.assertEqual(d["pairs"]["lat-grc"]["coverage"]["status"], "undetermined")

    def test_latin_affinity_without_a_hebrew_stream(self):
        for book, c, v in (("hebrews", 10, 5), ("matthew", 2, 15), ("tobit", 1, 1)):
            lf = self.cv(book, c, v)["latin_follows"]
            self.assertEqual((lf["status"], lf["summary"]["verdict"]), ("undetermined", "undetermined"), book)
            self.assertIn(("hebrew", "missing_text"), [(s["lang"], s["cause"]) for s in lf["streams"]], book)

    def test_sirach_1_1_prologue_split_with_and_without_tvtms(self):
        """Saints Sir 1:1: the Greek and Latin are present (the part after the Prologue), never missing; the
        Prologue is the source-only row before 1:1.  Same with the default TVTMS opinion and without it."""
        from studio import concordance_site
        off = C.CompareContext(self.ctx.reader, self.ctx.pack, self.ctx.bridge, self.ctx.lemmatizer, opinions={})
        for ctx in (self.ctx, off):
            d = C.compare_verse(ctx, "sirach", 1, 1).to_dict()
            for lang, code in (("greek", "grc"), ("latin", "lat")):
                x = d["langs"][lang]
                raw = self._raw(lang, "sirach", 1, 1)
                split = concordance_site.split_sirach_prologue(raw, code)
                self.assertNotIn(x["status"], (STATUS_MISSING_MATERIAL, STATUS_MISSING_DATA), lang)
                self.assertEqual((x["mapping_status"], x["mapping_reason"]),
                                 (STATUS_UNCERTAIN, mapping.REASON_HOLDS_PROLOGUE))
                (ref,) = x["refs"]
                self.assertEqual((ref["ref"], ref["partial"]["left_out"]), ([1, 1], "Prologue"))
                if split is None:                     # a newer local export whose split is not exact
                    self.assertEqual((x["status"], x["text"], x["text_scope"]), (STATUS_UNCERTAIN, raw, C.SCOPE_SHARED_SPAN))
                    continue
                self.assertEqual((x["status"], x["reason"]), (STATUS_ALIGNED, mapping.REASON_PROLOGUE_SPLIT))
                self.assertEqual((x["text"], ref["partial"]["split"], x["text_scope"]), (split[1], "exact", C.SCOPE_VERSE))
                self.assertEqual(x["lemma_scope"], C.SCOPE_EMPTY)            # the pack files no word of source 1:1
                self.assertTrue(any("split exact" in n for n in x["notes"]), x["notes"])
            pr = d["pairs"]["lat-grc"]                                       # nothing lexical judged on it
            self.assertEqual((pr["coverage"]["status"], pr["numbers"]["verdict"]), ("undetermined", "undetermined"))
            self.assertEqual(d["pairs"]["heb-grc"]["status"], STATUS_MISSING_DATA)   # no Hebrew Sirach
        ch = C.compare_chapter(self.ctx, "sirach", 1).to_dict()
        rows = [(r["kind"], r.get("verse"), r.get("lang"), r.get("source_ref")) for r in ch["rows"]]
        first = rows.index(("saints_verse", 1, None, None))
        pro = [r for r in ch["rows"][:first] if r["kind"] == "source_only"]
        self.assertEqual(sorted((r["lang"], r["source_ref"], r["source_kind"]) for r in pro),
                         [("greek", [1, 1], mapping.KIND_PROLOGUE), ("latin", [1, 1], mapping.KIND_PROLOGUE)])
        for r in pro:
            raw = self._raw(r["lang"], "sirach", 1, 1)
            split = concordance_site.split_sirach_prologue(raw, {"greek": "grc", "latin": "lat"}[r["lang"]])
            if split is not None:
                self.assertEqual((r["text"], r["status"], r["reason"]),
                                 (split[0], STATUS_MISSING_MATERIAL, mapping.REASON_UNNUMBERED_PROLOGUE))
        # the Markdown says only the Prologue part is source-only, shows each row's notes and marks the partial ref
        from studio.trilingual import report as R
        md = R.chapter_markdown(ch)
        for name in ("Greek", "Latin"):
            self.assertIn("### Source-only verse: %s 1:1 (before the first verse of the book)" % name, md)
        self.assertEqual(md.count("the Prologue part of this source verse has no Saints.Bible verse "
                                  "(the rest is Saints 1:1)"), 2, md[:3000])
        self.assertGreaterEqual(md.count("- **Notes**: "), 2)
        exact = md.count("1:1 (part after the Prologue; split exact)")
        whole = md.count("1:1 (holds the Prologue + this verse; split not exact: whole source verse shown)")
        self.assertEqual(exact + whole, 2, md[:6000])

    def test_partial_ref_and_not_in_pinned_wording(self):
        """Report wording (review of the checkpoint): the ref cell calls the text 'the part after the Prologue'
        only when the split is exact (then the part is shown); otherwise it says the whole source verse is shown /
        the split was not checked.  A not_in_pinned_versification source-only row says the pinned versification
        does not hold the verse, never that Saints.Bible has none."""
        from studio.trilingual import report as R
        def view(split):
            pt = {"left_out": "Prologue"}
            if split is not None:
                pt["split"] = split
            return {"lang": "greek", "status": STATUS_UNCERTAIN, "reason": mapping.REASON_HOLDS_PROLOGUE,
                    "refs": [{"ref": [1, 1], "partial": pt}], "text": "t"}
        cells = {k: R._lang_rows(view(k))[0][1] for k in ("exact", "not_exact", None)}
        self.assertEqual(cells, {"exact": "1:1 (part after the Prologue; split exact)",
                                 "not_exact": "1:1 (holds the Prologue + this verse; split not exact: whole source "
                                              "verse shown)",
                                 None: "1:1 (holds the Prologue + this verse; split not checked)"})
        row = {"kind": "source_only", "lang": "greek", "book": "daniel", "source_ref": [3, 67],
               "after_saints": [3, 66], "status": STATUS_UNCERTAIN, "reason": mapping.REASON_NOT_IN_PINNED,
               "source_kind": mapping.KIND_NOT_IN_PINNED, "export_status": "present", "text": "t"}
        md = "\n".join(R.source_only_markdown(row))
        self.assertIn("the pinned versification does not hold this source verse: no Saints.Bible verse is assumed",
                      md)
        self.assertNotIn("this source verse has no Saints.Bible verse", md)

    def test_tvtms_does_not_contest_shared_greek_spans(self):
        """Default TVTMS opinion: Saints Lev 8:19 (Greek 8:18 shared by 8:18-19) and Num 27:4 (Greek 27:3 shared
        by 27:3-4) are not mapping_sources_disagree; the span-level provenance is in the notes."""
        for book, c, v, span in (("leviticus", 8, 19, "8:18-19"), ("numbers", 27, 4, "27:3-4")):
            d = self.cv(book, c, v)
            for lang in ("hebrew", "latin"):
                x = d["langs"][lang]
                self.assertNotEqual(x["mapping_reason"], mapping.REASON_SOURCES_DISAGREE, (book, lang, x["notes"]))
                self.assertTrue(any("tvtms (span Saints %s" % span in n for n in x["notes"]), x["notes"])
        h = self.cv("numbers", 27, 4)["langs"]["hebrew"]
        self.assertEqual(([r["ref"] for r in h["refs"]], h["mapping_status"]), ([[27, 4]], STATUS_ALIGNED))
        # a chained span whose shared Greek 10:5 TVTMS converts to a ref none of its own Saints verses has stays
        # contested, at span level
        for lang in ("hebrew", "latin"):
            x = self.cv("jeremiah", 10, 9)["langs"][lang]
            self.assertEqual(x["mapping_reason"], mapping.REASON_SOURCES_DISAGREE, x["notes"])
            self.assertTrue(any("converts the shared Greek 10:5" in n for n in x["notes"]), x["notes"])
            # MT / Latin Jer 23:7-8 are TVTMS Greek 23:7-8, which the Studio Greek lacks (inside Swete's 23:40): the
            # span is not comparable there, not contested
            x = self.cv("jeremiah", 23, 40)["langs"][lang]
            self.assertEqual((x["mapping_status"], x["mapping_reason"]), (STATUS_ALIGNED, mapping.REASON_ONE_TO_ONE),
                             x["notes"])
            self.assertTrue(any("which the Studio Greek stream does not have" in n for n in x["notes"]), x["notes"])
        # Latin 51:15, which TVTMS names only at Saints 51:10 where the Studio gives it too: the span 51:11-12 disagrees
        x = self.cv("sirach", 51, 12)["langs"]["latin"]
        self.assertEqual(x["mapping_reason"], mapping.REASON_SOURCES_DISAGREE, x["notes"])

    def test_tvtms_opinion_default_and_disabled(self):
        self.assertEqual(self.ctx.opinion_names, ["tvtms"])
        d = self.cv("genesis", 31, 48)          # Studio: MT 31:48 + 31:51; TVTMS: 31:48 only
        h = d["langs"]["hebrew"]
        self.assertEqual((h["status"], h["reason"]), (STATUS_UNCERTAIN, mapping.REASON_SOURCES_DISAGREE))
        self.assertEqual([r["ref"] for r in h["refs"]], [[31, 48], [31, 51]])
        off = C.CompareContext(self.ctx.reader, self.ctx.pack, self.ctx.bridge, self.ctx.lemmatizer, opinions={})
        h = C.compare_verse(off, "genesis", 31, 48).to_dict()["langs"]["hebrew"]
        self.assertNotEqual(h["reason"], mapping.REASON_SOURCES_DISAGREE)

    def test_hebrews_10_5(self):
        d = self.cv("hebrews", 10, 5)
        self.assertEqual((d["langs"]["hebrew"]["status"], d["langs"]["hebrew"]["reason"]),
                         (STATUS_MISSING_DATA, mapping.REASON_LANGUAGE_LACKS_BOOK))
        self.assertEqual(d["pairs"]["heb-grc"]["status"], STATUS_MISSING_DATA)
        p = d["pairs"]["lat-grc"]
        self.assertEqual(p["status"], STATUS_ALIGNED)
        self.assertIsNotNone(p["coverage"]["value"])
        self.assertEqual(d["apparatus"]["status"], "not_applicable")
        self.public_snapshot("the words of Heb 10:5", pack_too=False)
        self.assertIn(_nfc("σῶμα"), _nfc(d["langs"]["greek"]["text"]))
        self.assertIn("corpus autem aptasti mihi", d["langs"]["latin"]["text"])

    def test_genesis_5_9_slot_3_is_a_different_lemma_set(self):
        """Codex QA: the three readings of Gen 5:9 slot 3 have no exclusive lemma each, so the old
        ``same_lemmas`` said True; their resolved sets differ ({ἔτος, ἑκατόν, ἐνενήκοντα} / {ἔτος, ἑκατόν} with
        ἐννεήκοντα unresolved / {ἑκατόν, ἐνενήκοντα}), and the third reading has no unresolved token, so the
        difference is confirmed."""
        d = self.cv("genesis", 5, 9)
        check_apparatus_invariants(self, d["apparatus"], ("genesis", 5, 9))
        self.public_snapshot("the Gen 5:9 apparatus unit and its lemmatization")
        u, = [u for u in d["apparatus"]["units"] if u["slot_index"] == 3]
        self.assertEqual((u["lexical_relation"], u["difference_confirmed"], u["same_lemmas"]),
                         (C.LEX_DIFFERENT, True, False))
        got = [(_nfc(r["reading"]), sorted(_nfc(x) for x in r["lemmas"]), [_nfc(t) for t in r["unresolved_tokens"]],
                r["distinct_lemmas"]) for r in u["readings"]]
        self.assertEqual(got, [
            (_nfc("ἑκατὸν ἐνενήκοντα ἔτη"), sorted(_nfc(x) for x in ("ἔτος", "ἑκατόν", "ἐνενήκοντα")), [], []),
            (_nfc("ἔτη ἑκατὸν ἐννεήκοντα"), sorted(_nfc(x) for x in ("ἔτος", "ἑκατόν")), [_nfc("ἐννεήκοντα")], []),
            (_nfc("ἑκατὸν ἐνενήκοντα"), sorted(_nfc(x) for x in ("ἑκατόν", "ἐνενήκοντα")), [], [])])
        self.assertEqual([_nfc(t) for t in u["readings"][1]["unresolved_content_tokens"]], [_nfc("ἐννεήκοντα")])

    def test_local_mode_invariants(self):
        """Any exports: the mapping / text invariants of ``fx.local_mode_invariants`` on two books and the
        comparison's own contract (apparatus relation, statuses, portable provenance) on a few chapters."""
        summary = fx.local_mode_invariants(self, self.ctx.reader, ["ruth", "daniel"], chapters={"daniel": [3, 4]})
        self.assertGreater(summary["rows"], 0)
        units = Counter()
        for book, c in (("genesis", 5), ("daniel", 4), ("ruth", 1)):
            ch = C.compare_chapter(self.ctx, book, c).to_dict()
            self.assertEqual(ch["rows_saints"] + ch["rows_source_only"], len(ch["rows"]))
            for row in ch["rows"]:
                if row["kind"] != "saints_verse":
                    continue
                for lang, x in row["langs"].items():
                    self.assertIn(x["status"], (STATUS_ALIGNED, STATUS_MISSING_DATA, STATUS_MISSING_MATERIAL,
                                                STATUS_UNCERTAIN), (book, c, row["verse"], lang))
                check_apparatus_invariants(self, row["apparatus"], (book, c, row["verse"]))
                units.update(u["lexical_relation"] for u in row["apparatus"].get("units", []))
            self.assertEqual(fx.absolute_path_hits(ch, folders=[ROOT, _SANDBOX, Path.home(), _cache_dir()]), [],
                             (book, c))
        self.assertGreater(sum(units.values()), 0)
        desc = self.ctx.describe()
        self.assertEqual(fx.absolute_path_hits(desc, folders=[ROOT, Path.home(), _cache_dir()]), [])
        self.assertEqual(desc["exports_root"], exports.portable_location(self.ctx.reader.root))
        self.assertEqual(len(desc["pack_manifest_sha256"]), 64)

    def test_genesis_7_4_keyed_brooke_mclean_entry(self):
        d = self.cv("genesis", 7, 4)
        e, = d["keyed_apparatus"]                                                   # vendored: any exports
        self.assertEqual((e["reading_as_printed"], e["sigla_as_printed"], e["voting"], e["classification"]),
                         ("αναστεμα", ["A"], False, "orthographic"))
        self.assertEqual(e["reading_as_printed"].encode("utf-8"),
                         b"\xce\xb1\xce\xbd\xce\xb1\xcf\x83\xcf\x84\xce\xb5\xce\xbc\xce\xb1")
        self.assertEqual(e["label"], K.LABEL)
        self.assertEqual(e["verified_how"],
                         "visually verified by a Codex agent against the source scan; no human sign-off recorded.")
        self.assertIsNone(e["human_signoff"])
        self.assertEqual(d["keyed_apparatus_status"]["status"], "available")
        blob = json.dumps(d, ensure_ascii=False)
        for s in KNOWN_TIER5_SIGLA:
            self.assertNotIn(s, blob)
        self.public_snapshot("the numbers of Gen 7:4")
        self.assertEqual({l: n["values"] for l, n in d["numbers"].items()},
                         {"greek": [7, 40, 40], "hebrew": [7, 40, 40], "latin": [7, 40, 40]})

    def test_numbers_1_46(self):
        self.public_snapshot("the numbers of Num 1:46")
        d = self.cv("numbers", 1, 46)
        self.assertEqual({l: n["values"] for l, n in d["numbers"].items()},
                         {"greek": [603550], "hebrew": [603550], "latin": [550, 603000]})
        self.assertEqual({k: p["numbers"]["verdict"] for k, p in d["pairs"].items()},
                         {"heb-grc": "match", "lat-grc": "sum_match", "lat-heb": "sum_match"})


if __name__ == "__main__":
    unittest.main()
