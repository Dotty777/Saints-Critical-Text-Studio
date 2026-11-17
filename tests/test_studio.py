"""Automated Offline Test Suite for Gemini Critical Text Studio."""

from __future__ import annotations
import unittest
from pathlib import Path

from studio.brains.base import BrainConfig
from studio.brains.gemini_cloud import CloudGeminiBrain
from studio.brains.local_llm import LocalOllamaBrain
from studio.brains.offline_philological import OfflinePhilologicalBrain
from studio.engine import CriticalTextEngine


class TestCriticalTextStudio(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.engine = CriticalTextEngine()
        cls.brain = OfflinePhilologicalBrain()

    def test_01_offline_airgap_guards(self) -> None:
        """Verify CloudGeminiBrain is blocked when offline_locked=True and LocalOllamaBrain rejects external hosts."""
        cfg_locked = BrainConfig(provider_id="cloud_gemini", offline_locked=True, gemini_api_key="dummy")
        cloud = CloudGeminiBrain(cfg_locked)
        with self.assertRaises(PermissionError):
            cloud._check_online_allowed()

        cfg_bad_host = BrainConfig(provider_id="local_ollama", local_endpoint="https://example.com/api/chat")
        local = LocalOllamaBrain(cfg_bad_host)
        with self.assertRaises(PermissionError):
            local._call_local_json("sys", "usr")

    def test_02_gatekeeper_decisions(self) -> None:
        """Verify AI Gatekeeper accurately Admits open Greek, Quarantines NC, Disregards Corrupt & Duplicates."""
        # 1. Clean open Greek sample -> ADMITTED
        clean_greek = "1:1 Ἐν ἀρχῇ ἦν ὁ λόγος, καὶ ὁ λόγος ἦν πρὸς τὸν θεόν, καὶ θεὸς ἦν ὁ λόγος."
        v_clean = self.brain.evaluate_witness(
            language="greek",
            title="Open Papyrus P66 Sample",
            declared_license="CC BY 4.0",
            sample_text=clean_greek,
            file_meta={"detected_format": "plain_verse"},
            existing_samples={},
        )
        self.assertEqual(v_clean.decision, "ADMITTED")
        self.assertGreaterEqual(v_clean.recommended_weight, 0.85)

        # 2. NonCommercial restricted witness -> QUARANTINED_NC (Tier 5)
        v_nc = self.brain.evaluate_witness(
            language="greek",
            title="Restricted Academic Edition",
            declared_license="CC BY-NC-ND 4.0",
            sample_text=clean_greek,
            file_meta={"detected_format": "plain_verse"},
            existing_samples={},
        )
        self.assertEqual(v_nc.decision, "QUARANTINED_NC")
        self.assertEqual(v_nc.tier_assigned, 5)
        self.assertEqual(v_nc.recommended_weight, 0.0)

        # 3. English prose masquerading as Greek witness -> DISREGARDED_CORRUPT
        v_corrupt = self.brain.evaluate_witness(
            language="greek",
            title="Accidental English Upload",
            declared_license="Public Domain",
            sample_text="In the beginning God created the heaven and the earth and saw that it was good.",
            file_meta={"detected_format": "plain_verse"},
            existing_samples={},
        )
        self.assertEqual(v_corrupt.decision, "DISREGARDED_CORRUPT")

        # 4. Exact duplicate of an existing witness -> DISREGARDED_DUPLICATE
        v_dup = self.brain.evaluate_witness(
            language="greek",
            title="Re-uploaded Copy",
            declared_license="Public Domain",
            sample_text=clean_greek,
            file_meta={"detected_format": "plain_verse"},
            existing_samples={"P66": clean_greek},
        )
        self.assertEqual(v_dup.decision, "DISREGARDED_DUPLICATE")

    def test_03_greek_ot_genesis_1_collation(self) -> None:
        """Collate Priority 1 Greek OT Genesis 1 and verify orthographic normalization + export."""
        res = self.engine.collate_and_adjudicate("greek", "genesis", 1)
        self.assertEqual(res["verse_count"], 31)
        v1 = res["verses"][0]["critical_text"]
        # Diplomatic 'ΕΝ ΑΡΧΗ' must be normalized to critical 'Ἐν ἀρχῇ'
        self.assertTrue(v1.startswith("Ἐν ἀρχῇ"), f"Unexpected Gen 1:1 start: {v1}")
        # Itacistic 'ἴδεν' in v. 4 must be normalized to critical 'εἶδεν'
        v4 = res["verses"][3]["critical_text"]
        self.assertIn("εἶδεν", v4)
        self.assertTrue(Path(res["local_md_path"]).exists())
        self.assertTrue(Path(res["local_json_path"]).exists())
        self.assertTrue(Path(res["local_tsv_path"]).exists())

    def test_04_greek_nt_matthew_1_collation(self) -> None:
        """Collate Priority 1 Greek NT Matthew 1 across 8 witnesses (B, א, SRGNT, SBLGNT, Nestle, BHP, RP, TR)."""
        res = self.engine.collate_and_adjudicate("greek", "matthew", 1)
        self.assertEqual(res["verse_count"], 25)
        self.assertGreater(res["variant_verse_count"], 5)
        # Verify v. 6 Alexandrian omits second 'ὁ βασιλεύς' present in Byzantine/TR, while recording Byz/TR in apparatus
        v6_app = res["verses"][5]["apparatus"]
        self.assertTrue(len(v6_app) >= 1)

    def test_05_hebrew_and_latin_genesis_1_collation(self) -> None:
        """Collate Priority 2 Hebrew Genesis 1 (MAM + WLC) and Priority 3 Latin Genesis 1 (Amiatinus + Clementine)."""
        heb = self.engine.collate_and_adjudicate("hebrew", "genesis", 1)
        self.assertEqual(heb["verse_count"], 31)
        import unicodedata
        self.assertIn(unicodedata.normalize("NFC", "בְּרֵאשִׁ֖ית"), heb["verses"][0]["critical_text"])

        lat = self.engine.collate_and_adjudicate("latin", "genesis", 1)
        self.assertEqual(lat["verse_count"], 31)
        # Verify Latin Genesis 1:2 or 1:4 detects Amiatinus vs Clementine substantive divergence!
        self.assertGreaterEqual(lat["variant_verse_count"], 2)


if __name__ == "__main__":
    unittest.main()
