"""Greek Susanna (Daniel 13) and Bel & the Dragon (Daniel 14), added 4 Dec 2026 at the owner's request.

The Studio Greek files Theodotion's Susanna (1-64) as Daniel 13 and Bel (1-42) as Daniel 14, from each
witness's own copy of the separate books, so the Clementine's Daniel 13-14 has a Greek counterpart.
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from studio import catalog, parsers  # noqa: E402
from studio.lexica import versification as vz  # noqa: E402

GREEK = catalog.GREEK_RESEARCH_ROOT
DAN = catalog.BOOKS_BY_SLUG["daniel"]


def _witness(wid, kind, rel, language="greek"):
    return {"id": wid, "parser_kind": kind, "file_path": str(GREEK / rel), "language": language}


BRENTON = _witness("grk-brenton-sixtine", "brenton_usfm", "02_Tier2_Historic_Critical_PD/OT_Brenton_LXX_USFM")
SWETE_CSV = _witness("grk-swete-csv", "swete_csv", "01_Tier1_Modern_Critical_Open/OT_LXX_Swete_CSV")
FIRST1K = _witness("grk-1st1k-lxx", "first1k_tei", "01_Tier1_Modern_Critical_Open/OT_LXX_First1KGreek_tlg0527/data/tlg0527")
OG = _witness("grk-ot-og-daniel", "first1k_og_daniel",
              "01_Tier1_Modern_Critical_Open/OT_LXX_First1KGreek_tlg0527/data/tlg0527")


def _have(w):
    return Path(w["file_path"]).exists()


class TestCatalog(unittest.TestCase):
    def test_greek_daniel_has_14_chapters(self):
        self.assertEqual(catalog.chapters_for_language(DAN, "greek"), 14)
        self.assertEqual(catalog.chapters_for_language(DAN, "latin"), 14)
        self.assertEqual(catalog.chapters_for_language(DAN, "hebrew"), 12)


@unittest.skipUnless(_have(BRENTON) and _have(SWETE_CSV) and _have(FIRST1K), "Greek corpora not on disk")
class TestParsers(unittest.TestCase):
    def test_voting_witnesses_read_susanna_and_bel(self):
        bt = parsers.load_book_from_witness(BRENTON, DAN)
        self.assertEqual((len(bt[13]), len(bt[14])), (64, 42))
        self.assertTrue(bt[13][1].startswith("ΚΑΙ ἦν ἀνὴρ οἰκῶν ἐν Βαβυλῶνι"))
        self.assertIn("Ἀστυάγης", bt[14][1])
        csv = parsers.load_book_from_witness(SWETE_CSV, DAN)
        self.assertEqual((len(csv[13]), len(csv[14])), (64, 42))
        # First1KGreek's Theodotion Bel stops in verse 36 (its digitisation); its silence casts no vote
        f1k = parsers.load_book_from_witness(FIRST1K, DAN)
        self.assertEqual(len(f1k[13]), 64)
        self.assertEqual(max(int(v) for v in f1k[14]), 36)

    def test_daniel_1_to_12_unchanged(self):
        bt = parsers.load_book_from_witness(BRENTON, DAN)
        self.assertEqual(sorted(bt), list(range(1, 15)))
        self.assertEqual(len(bt[12]), 13)

    def test_old_greek_witness_reads_the_old_greek(self):
        bt = parsers.load_book_from_witness(OG, DAN)
        self.assertIn(13, bt)
        self.assertTrue(any("Ἀμβακοὺμ" in t or "Ἀμβακοὐμ" in t for t in bt[14].values()))

    def test_only_greek_witnesses_get_the_additions(self):
        latin_like = dict(BRENTON, language="latin")
        self.assertNotIn(13, parsers.load_book_from_witness(latin_like, DAN))


class TestVersification(unittest.TestCase):
    def test_vulgate_to_greek(self):
        cases = [((13, 1), [(13, 1)]), ((13, 64), [(13, 64)]), ((13, 65), [(14, 1)]), ((14, 1), [(14, 2)]),
                 ((14, 40), [(14, 41)]), ((14, 41), [(14, 42)]), ((14, 42), [(14, 42)])]
        for (c, v), want in cases:
            self.assertEqual(vz.to_studio_greek("latin", "daniel", c, v), want, (c, v))

    def test_shared_extra_site_anchors(self):
        self.assertEqual(vz.to_saints("greek", "daniel", 13, 46), [])
        self.assertEqual(vz.to_extra_site_anchor("greek", "daniel", 13, 46), (13, 46))
        self.assertEqual(vz.to_extra_site_anchor("latin", "daniel", 13, 46), (13, 46))
        self.assertEqual(vz.to_extra_site_anchor("latin", "daniel", 13, 65), (14, 1))
        self.assertEqual(vz.to_extra_site_anchor("greek", "daniel", 14, 1), (14, 1))
        self.assertEqual(vz.from_extra_site_anchor("latin", "daniel", 14, 42), [(14, 41), (14, 42)])
        self.assertTrue(vz.studio_greek_has("daniel", 13, 64))
        self.assertTrue(vz.studio_greek_has("daniel", 14, 42))
        self.assertFalse(vz.studio_greek_has("daniel", 14, 43))


class TestLexica(unittest.TestCase):
    def test_lxx_lemma_files(self):
        from studio.lexica import greek
        files = dict(greek._LXX_FILES["daniel"])
        self.assertEqual(files["SusTh"], -12)
        self.assertEqual(files["BelTh"], -13)

    def test_glaux_reads_susanna_and_bel_as_daniel_13_14(self):
        from studio.lexica import glaux
        if not glaux.corpus_available():
            self.skipTest("GLAUx corpus not on disk")
        idx = glaux.book_index("daniel")
        for key in ((1, 1), (12, 13), (13, 1), (13, 64), (14, 1), (14, 42)):
            self.assertIn(key, idx.by_label, key)


if __name__ == "__main__":
    unittest.main()
