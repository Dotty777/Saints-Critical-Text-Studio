"""Tests for the versional witnesses of the trilingual layer (studio/trilingual/versions).

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported (AGENTS.md invariant 1).  Groups:

* synthetic: a tiny zText module (zlib + struct; short index, overflow block, inline split, markup,
  Latin-1 default, 0-byte OT files) as a directory and as a ZIP (SHA-256 gate); a rawText module; a
  Sefaria directory (nested lists, a named-book dictionary with Title/Introduction, footnotes,
  LICENCE_MANIFEST.json, duplicate editions, a 'merged' export); the owner's real Targum layout (version
  files only in nested folders, a root manifest with a 'kept' list in Windows paths, files sharing a name,
  index / books JSON to skip); a Text-Fabric directory; a TSV file; a TVTMS snippet; the licence gate
  proved through ``filter_open`` / ``write_records``; open / local-only export isolation (product marker,
  repeated exports);
* final rights gate (Codex final QA): exact known-edition identities (merged and unverified editions stay
  local_only), the manifest digest rule, ancestor / nested manifests from every entry point, rights
  independent of numbering profiles (``apply_profile=False``), no absolute path in anything serialised,
  stale export files (a changed newline, a markerless folder, a metadata-only rerun); the TVTMS errata
  review record and its seven anchors;
* vendored tables: JSword-derived KJV/Vulg slot tables and the compact TVTMS file;
* real data, each skipped unless its variable is set:
  ``CTS_TRILINGUAL_HEBPS_ZIP`` (CrossWire Vulgate_HebPs.zip), ``CTS_TRILINGUAL_PESHITTA_ZIP``
  (CrossWire Peshitta.zip), ``CTS_TRILINGUAL_TARGUM_DIR`` (a directory of Sefaria version files),
  ``CTS_TRILINGUAL_TVTMS`` (an original TVTMS .txt).

Run:  python3 -B -m unittest tests.test_trilingual_versions -v
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path
from unittest import mock

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_versions_")
# The licence-evidence search (LICENCE_MANIFEST.json files above an imported folder) stops at this marker,
# so a stray manifest in the system temp folder can never reach these tests.
Path(_SANDBOX, ".trilingual-root").write_text("", encoding="utf-8")
os.environ["CTS_DATA_DIR"] = os.path.join(_SANDBOX, "data")
os.environ["CTS_OUTPUT_ROOT"] = os.path.join(_SANDBOX, "out")

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from studio.lexica import versification as vf  # noqa: E402
from studio.trilingual.refs import (  # noqa: E402
    STATUS_ALIGNED,
    STATUS_MISSING_DATA,
    STATUS_MISSING_MATERIAL,
    STATUS_UNCERTAIN,
    STATUSES,
)
from studio.trilingual.versions import registry as R  # noqa: E402
from studio.trilingual.versions import sefaria, sword, textfabric, tsv, tvtms  # noqa: E402
from studio.trilingual.versions import sword_versification as sv  # noqa: E402

ENV_HEBPS = "CTS_TRILINGUAL_HEBPS_ZIP"
ENV_PESHITTA = "CTS_TRILINGUAL_PESHITTA_ZIP"
ENV_TARGUM = "CTS_TRILINGUAL_TARGUM_DIR"
ENV_TVTMS = "CTS_TRILINGUAL_TVTMS"


# ---------------------------------------------------------------------------------------------------
# Fixture builders
# ---------------------------------------------------------------------------------------------------

def build_ztext(root: Path, name: str, slots: dict, conf_extra: str = "", index_len: dict = None,
                empty_testaments=(), block_size: int = 2, encoding: str = "latin-1", four: bool = False) -> Path:
    """A zText module under ``root``: ``slots`` = {testament: {slot: text}}; ``index_len`` truncates an
    index (short index); ``empty_testaments`` get 0-byte files."""
    data_path = "./modules/texts/ztext/%s/" % name.lower()
    mods = root / "mods.d"
    mods.mkdir(parents=True, exist_ok=True)
    (mods / (name.lower() + ".conf")).write_text(
        "[%s]\nDataPath=%s\nModDrv=%s\nCompressType=ZIP\nBlockType=BOOK\n%s"
        % (name, data_path, "zText4" if four else "zText", conf_extra), encoding="utf-8")
    ddir = root / data_path
    ddir.mkdir(parents=True, exist_ok=True)
    rec_fmt = "<III" if four else "<IIH"
    for t, entries in slots.items():
        order = sorted(entries)
        blocks, where = [], {}
        for i in range(0, len(order), block_size):
            chunk = order[i:i + block_size]
            buf = b""
            for s in chunk:
                data = entries[s].encode(encoding)
                where[s] = (len(blocks), len(buf), len(data))
                buf += data
            blocks.append(buf)
        bzz, bzs = b"", b""
        for buf in blocks:
            comp = zlib.compress(buf)
            bzs += struct.pack("<III", len(bzz), len(comp), len(buf))
            bzz += comp
        n = (index_len or {}).get(t, max(order) + 1)
        bzv = b"".join(struct.pack(rec_fmt, *where.get(i, (0, 0, 0))) for i in range(n))
        (ddir / (t + ".bzs")).write_bytes(bzs)
        (ddir / (t + ".bzz")).write_bytes(bzz)
        (ddir / (t + ".bzv")).write_bytes(bzv)
    for t in empty_testaments:
        for ext in (".bzs", ".bzz", ".bzv"):
            (ddir / (t + ext)).write_bytes(b"")
    return root


def build_rawtext(root: Path, name: str, slots: dict, conf_extra: str = "") -> Path:
    data_path = "./modules/texts/rawtext/%s/" % name.lower()
    (root / "mods.d").mkdir(parents=True, exist_ok=True)
    (root / "mods.d" / (name.lower() + ".conf")).write_text(
        "[%s]\nDataPath=%s\nModDrv=RawText\nEncoding=UTF-8\n%s" % (name, data_path, conf_extra), encoding="utf-8")
    ddir = root / data_path
    ddir.mkdir(parents=True, exist_ok=True)
    for t, entries in slots.items():
        data, idx = b"", b""
        for i in range(max(entries) + 1):
            b = entries.get(i, "").encode("utf-8")
            idx += struct.pack("<IH", len(data), len(b))
            data += b
        (ddir / t).write_bytes(data)
        (ddir / (t + ".vss")).write_bytes(idx)
    return root


def zip_dir(src: Path, dest: Path) -> Path:
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(src.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(src).as_posix())
    return dest


KJV = sv.get("KJV")


def slot(osis, c, v):
    return KJV.slot(osis, c, v)


def nt_fixture_slots():
    """NT slots: Matt 1:1-2, Matt 1 chapter heading, Mark 9:49 with an inline '50', 3 John 1:14."""
    t, s_mt1 = slot("Matt", 1, 1)
    _, s_mt2 = slot("Matt", 1, 2)
    _, s_hd = slot("Matt", 1, 0)
    _, s_mk49 = slot("Mark", 9, 49)
    _, s_3jn = slot("3John", 1, 14)
    return {
        s_hd: "<title>Genealogy heading</title>",
        s_mt1: "The book of the <w lemma=\"x\">generation</w> café<note type=\"x-study\">a note</note> of Jesus",
        s_mt2: "Abraham &amp; Isaac",
        s_mk49: "For every one shall be salted with fire. 50 Salt is good",
        s_3jn: "I trust I shall shortly see thee",
    }


def ps_fixture_slots():
    """OT (Psalms only) in Vulgate content numbering, KJV slots, with a '[ (Psalms 9:21) ... ]' overflow."""
    out = {}
    for c, v, text in [(3, 1, "canticum David"), (9, 1, "victori pro morte filii"),
                       (9, 20, "surge Domine [ (Psalms 9:21) pone Domine terrorem ] [ (Psalms 9:22) quare Domine stas a longe ]"),
                       (10, 1, "victori David"), (10, 2, "in Domino speravi"),
                       (39, 7, "victima et oblatione non indiges aures fodisti mihi"),
                       (40, 0, '<title canonical="true">To the chief Musician</title>'),
                       (40, 6, "Sacrifice and offering thou didst not desire; mine ears hast thou opened")]:
        out[slot("Ps", c, v)[1]] = text
    return out


# ---------------------------------------------------------------------------------------------------
# Synthetic SWORD
# ---------------------------------------------------------------------------------------------------

class SwordSyntheticTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(dir=_SANDBOX))

    def test_conf_parsing(self):
        conf = sword.parse_conf("[Mod]\nDataPath=./modules/texts/ztext/mod/\nModDrv=zText\nAbout=line one\\\n"
                                "line two\nDistributionLicense=Public Domain\nVersion=1.0\nTextSource=src\n"
                                "History_1.0=a\nHistory_1.0=b\n")
        self.assertEqual(conf.name, "Mod")
        self.assertEqual(conf.versification, "KJV")             # SWORD default when absent
        self.assertIsNone(conf.versification_declared)
        self.assertEqual(conf.license, "Public Domain")
        self.assertIn("line two", conf.about)
        self.assertEqual(conf.raw["History_1.0"], ["a", "b"])
        with self.assertRaises(sword.SwordError):
            sword.parse_conf("no header\n")

    def test_slot_arithmetic(self):
        self.assertEqual(KJV.index_size("ot"), 24115)
        self.assertEqual(KJV.index_size("nt"), 8246)
        self.assertEqual(slot("Ps", 1, 1), ("ot", 14440))
        self.assertEqual(slot("Matt", 1, 1), ("nt", 4))       # 0 module, 1 testament, 2 book, 3 chapter
        self.assertEqual(slot("Gen", 1, 1), ("ot", 4))
        self.assertEqual(slot("Mal", 4, 6), ("ot", 24114))
        self.assertEqual(sv.ref_for_slot("KJV", "nt", 4), ("Matt", 1, 1))
        vulg = sv.get("Vulg")
        self.assertEqual(vulg.index_size("ot"), 28985)
        self.assertEqual(vulg.index_size("nt"), 9714)
        self.assertEqual(len(vulg.chapters("Ps")), 150)
        self.assertIn("LGPL", sv.attribution())

    def test_book_naming_traditions(self):
        self.assertEqual(sv.slug_for_book_name("3 Regum", "vulgate"), "1-kings")
        self.assertEqual(sv.slug_for_book_name("1 Kings", "vulgate"), "1-samuel")
        self.assertEqual(sv.slug_for_book_name("1 Kings", "english"), "1-kings")
        self.assertEqual(sv.slug_for_book_name("Reges_I", "etcbc"), "1-kings")
        self.assertEqual(sv.slug_for_book_name("Samuel_II", "etcbc"), "2-samuel")
        self.assertEqual(sv.slug_for_book_name("1 Kingdoms", "lxx"), "1-samuel")
        self.assertIsNone(sv.slug_for_book_name("Tobit", "english"))
        with self.assertRaises(ValueError):
            sv.slug_for_book_name("2 Esdras", "lxx")
        with self.assertRaises(ValueError):
            sv.slug_for_book_name("Nonesuch", "english")
        self.assertEqual(sv.osis_to_slug("1Sam"), "1-samuel")
        self.assertIsNone(sv.osis_to_slug("Tob"))

    def _nt_module(self, name="TestNT", extra="DistributionLicense=Public Domain\n"):
        root = self.tmp / name
        nt = nt_fixture_slots()
        return build_ztext(root, name, {"nt": nt}, conf_extra=extra, index_len={"nt": max(nt) + 1},
                           empty_testaments=("ot",))

    def test_ztext_directory_read(self):
        root = self._nt_module()
        with sword.SwordModule.open(root) as m:
            self.assertEqual(m.testament_status("nt"), sword.TESTAMENT_PRESENT)
            self.assertEqual(m.testament_status("ot"), sword.TESTAMENT_EMPTY_FILES)
            self.assertGreater(m.missing_index_records("nt"), 0)        # short index tolerated
            v = m.verse("Matt", 1, 1)
            self.assertEqual(v.text, "The book of the generation café of Jesus")   # Latin-1 default, note gone
            self.assertIn("<note", v.raw)
            self.assertEqual(m.verse("Matt", 1, 2).text, "Abraham & Isaac")
            self.assertEqual(m.verse("Rev", 22, 21).text, "")              # past the short index: empty
            self.assertEqual(m.verse("Gen", 1, 1).text, "")                # 0-byte OT
            self.assertEqual(m.nonempty_verse_slots(), {"Matt": 2, "Mark": 1, "3John": 1})
            self.assertEqual([h[:2] for h in m.headings()], [("Matt", 1)])

    def test_ztext4_and_rawtext(self):
        nt = {slot("John", 1, 1)[1]: "In the beginning"}
        root4 = build_ztext(self.tmp / "z4", "Four", {"nt": nt}, four=True)
        with sword.SwordModule.open(root4) as m:
            self.assertEqual(m.verse("John", 1, 1).text, "In the beginning")
        rroot = build_rawtext(self.tmp / "raw", "Raw", {"nt": {slot("John", 1, 1)[1]: "ἐν ἀρχῇ"}})
        with sword.SwordModule.open(rroot) as m:
            self.assertEqual(m.verse("John", 1, 1).text, "ἐν ἀρχῇ")
            self.assertEqual(m.testament_status("ot"), sword.TESTAMENT_ABSENT)

    def test_zip_and_checksum_gate(self):
        root = self._nt_module()
        z = zip_dir(root, self.tmp / "TestNT.zip")
        with sword.SwordModule.open(z) as m:
            self.assertEqual(m.sha256, hashlib.sha256(z.read_bytes()).hexdigest())
            self.assertIsNone(m.sha256_verified)
        with self.assertRaises(sword.ChecksumMismatch):
            sword.SwordModule.open(z, expected_sha256="0" * 64)
        with sword.SwordModule.open(z, expected_sha256="0" * 64, force=True) as m:
            self.assertFalse(m.sha256_verified)
            self.assertTrue(any("force" in w for w in m.warnings))
        # A module whose name is a known download must match the pinned hash.
        proot = self._nt_module(name="Peshitta")
        pz = zip_dir(proot, self.tmp / "Peshitta.zip")
        with self.assertRaises(sword.ChecksumMismatch):
            sword.SwordModule.open(pz)
        rec = sword.load_record(pz, force=True)
        self.assertFalse(rec.edition["sha256_verified"])

    def test_fetch_is_gated(self):
        with self.assertRaises(PermissionError):
            sword.fetch_known_module("Peshitta", self.tmp / "cache")            # no allow_network
        with self.assertRaises(ValueError):
            sword.fetch_known_module("NotAModule", self.tmp / "cache", allow_network=True)
        self.assertFalse((self.tmp / "cache").exists())
        settings = self.tmp / "settings.json"
        settings.write_text(json.dumps({"offline_locked": True}), encoding="utf-8")
        self.assertTrue(sword.offline_locked(settings))
        with self.assertRaises(PermissionError):
            sword.fetch_known_module("Peshitta", self.tmp / "cache", allow_network=True, settings_path=settings)
        settings.write_text("{broken", encoding="utf-8")
        self.assertTrue(sword.offline_locked(settings))                       # unreadable -> locked
        self.assertFalse(sword.offline_locked(self.tmp / "absent.json"))
        self.assertFalse((self.tmp / "cache").exists())

    def test_record_routes_nt(self):
        rec = R.load_version(self._nt_module(), kind="sword")
        self.assertEqual(rec.numbering, R.NUMBERING_KJV)
        self.assertEqual(rec.distribution, "open")
        self.assertEqual(rec.tier, R.DEFAULT_VERSION_TIER)
        self.assertEqual(set(rec.books), {"matthew", "mark", "3-john"})
        self.assertIn("heading Matt 1", rec.sections)
        x = R.lookup_saints(rec, "matthew", 1, 1)
        self.assertEqual(x["status"], STATUS_ALIGNED)
        self.assertIn("generation", x["text"])
        self.assertEqual(R.lookup_saints(rec, "genesis", 1, 1)["status"], STATUS_MISSING_DATA)
        self.assertEqual(R.lookup_saints(rec, "matthew", 1, 3)["status"], STATUS_MISSING_MATERIAL)
        # KJV 3 John 1:14 = Greek 1:14-15: shared, uncertain, with the full target list.
        y = R.lookup_saints(rec, "3-john", 1, 15)
        self.assertEqual(y["status"], STATUS_UNCERTAIN)
        self.assertEqual(y["shared"], {"3-john 1:14": ["1:14", "1:15"]})
        # Without a profile there is no inline split: Mark 9:50 is empty material.
        self.assertEqual(R.lookup_saints(rec, "mark", 9, 50)["status"], STATUS_MISSING_MATERIAL)
        rec2 = sword.load_record(self._nt_module(name="Split"), profile={"inline_splits": {("Mark", 9, 49): 50}})
        z = R.lookup_saints(rec2, "mark", 9, 50)
        self.assertEqual(z["text"], "Salt is good")
        self.assertIn(R.R_SPLIT, z["reason"])
        self.assertEqual(R.lookup_saints(rec2, "mark", 9, 49)["text"], "For every one shall be salted with fire.")

    def test_record_routes_psalms_vulgate_content(self):
        root = build_ztext(self.tmp / "ps", "TestPs", {"ot": ps_fixture_slots()},
                           conf_extra="DistributionLicense=Public Domain\n")
        rec = sword.load_record(root, profile={"numbering": R.NUMBERING_VULG_STUTTGART})
        self.assertEqual(rec.books, ("psalms",))
        self.assertEqual(rec.verse("psalms", 9, 21).text, "pone Domine terrorem")       # overflow split out
        self.assertEqual(rec.verse("psalms", 9, 20).text, "surge Domine")
        self.assertEqual(R.lookup_saints(rec, "psalms", 9, 22)["text"], "quare Domine stas a longe")
        self.assertIn("aures", R.lookup_saints(rec, "psalms", 39, 7)["text"])
        ten = R.lookup_saints(rec, "psalms", 10, 1)                    # Saints 10:1 <- Latin 10:1 + 10:2
        self.assertEqual(ten["native_refs"], ["psalms 10:1", "psalms 10:2"])
        self.assertEqual(ten["status"], STATUS_ALIGNED)
        # The same slots read as KJV content would put Ps 39:7 elsewhere: numbering is declared, not guessed.
        rec_kjv = sword.load_record(root, profile={"numbering": R.NUMBERING_KJV}, record_id="as-kjv")
        self.assertNotIn("aures", R.lookup_saints(rec_kjv, "psalms", 39, 7)["text"])
        # KJV-numbered content: KJV Ps 40:6 -> MT 40:7 (TVTMS) -> Saints; the canonical title in the chapter
        # heading slot is native verse 0 -> MT 40:1 (partial: uncertain).
        ears = R.lookup_saints(rec_kjv, "psalms", *vf.to_saints("hebrew", "psalms", 40, 7)[0])
        self.assertIn("mine ears", ears["text"])
        self.assertEqual(ears["status"], STATUS_ALIGNED)
        title = R.lookup_saints(rec_kjv, "psalms", *vf.to_saints("hebrew", "psalms", 40, 1)[0])
        self.assertEqual(title["text"], "To the chief Musician")
        self.assertEqual(title["status"], STATUS_UNCERTAIN)
        self.assertIn(R.R_TVTMS_PARTIAL, title["reason"])
        self.assertEqual(rec.sections["heading Ps 40"], "To the chief Musician")
        self.assertIsNone(rec.verse("psalms", 40, 0))


# ---------------------------------------------------------------------------------------------------
# Synthetic Sefaria
# ---------------------------------------------------------------------------------------------------

def _chapters(n_ch, n_v, tag, overrides=None):
    out = [["%s %d:%d" % (tag, c, v) for v in range(1, n_v + 1)] for c in range(1, n_ch + 1)]
    for (c, v), text in (overrides or {}).items():
        while len(out[c - 1]) < v:
            out[c - 1].append("")
        out[c - 1][v - 1] = text
    return out


def build_sefaria_dir(d: Path) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    exod = _chapters(20, 3, "onk-ex")
    exod[19] = ["onk-ex 20:%d" % v for v in range(1, 24)]                   # Sefaria Exod 20: 23 verses
    exod[19][12] = "lo tiqtol lo tigof lo tignov lo tashed"
    exod[0][0] = ('beginning <b>bold</b><sup class="footnote-marker">1</sup>'
                  '<i class="footnote">note with <i>nested</i> italics</i> end &amp; more')
    base = {"title": "Onkelos Exodus", "language": "he", "actualLanguage": "he", "status": "locked",
            "sectionNames": ["Chapter", "Verse"]}
    files = {
        "onkelos_exod_taj.json": {**base, "versionTitle": "Taj", "versionSource": "https://example.org/taj",
                                  "license": "CC-BY-SA", "text": exod},
        "onkelos_exod_te.json": {**base, "versionTitle": "Torat Emet", "versionSource": "https://example.org/te",
                                 "license": "CC-BY-NC", "text": _chapters(20, 3, "te-marker")},
        "targum_jerusalem.json": {"title": "Targum Jerusalem", "language": "he", "versionTitle": "Fragments",
                                  "versionSource": "https://example.org/tj", "license": "Public Domain",
                                  "text": {"Title": "Targum Yerushalmi", "Introduction": ["intro <b>one</b>", "intro two"],
                                           "Genesis": [["tj-gen 1:1", ""], [], ["", "tj-gen 3:2"]],
                                           "Exodus": [["tj-ex 1:1"]]}},
        "targum_sheni.json": {"title": "Targum Sheni on Esther", "language": "he", "versionTitle": "Berlin",
                              "text": [[["para a", "para b"], "verse two"]]},
        "onkelos_exod_merged.json": {**base, "versionTitle": "merged", "versions": [["Taj", "he"]], "text": exod},
        "not_a_version.json": {"hello": "world"},
        "onkelos_exod_en.json": {**base, "language": "en", "versionTitle": "Community", "license": "CC0",
                                 "text": [["In the beginning (en)"]]},
    }
    for name, data in files.items():
        (d / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    manifest = {"note": "tolerant reader test",
                "files": [{"file": "onkelos_exod_taj.json", "licence": "CC-BY-SA"},
                          {"filename": "targum_jerusalem.json", "license": {"id": "Public Domain"}},
                          {"path": "sub/onkelos_exod_te.json", "licence": "CC-BY-SA"}]}
    (d / "LICENCE_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
    return d


class SefariaSyntheticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = build_sefaria_dir(Path(tempfile.mkdtemp(dir=_SANDBOX)) / "04_Tier4_Aramaic_Targums_Open")
        cls.records = R.load_versions(cls.dir)
        cls.by_file = {r.edition["file"]: r for r in cls.records}

    def test_one_record_per_file_and_metadata(self):
        self.assertEqual(sorted(self.by_file), ["onkelos_exod_en.json", "onkelos_exod_merged.json",
                                                "onkelos_exod_taj.json", "onkelos_exod_te.json",
                                                "targum_jerusalem.json", "targum_sheni.json"])
        self.assertEqual(len({r.id for r in self.records}), len(self.records))
        taj = self.by_file["onkelos_exod_taj.json"]
        self.assertEqual(taj.language, "he")                 # declared label kept
        self.assertEqual(taj.classification, "arc")          # our classification
        self.assertEqual(taj.edition["versionTitle"], "Taj")
        self.assertEqual(taj.edition["versionSource"], "https://example.org/taj")
        self.assertEqual(taj.edition["sectionNames"], ["Chapter", "Verse"])
        self.assertEqual(taj.tier, 4)                        # from the folder name
        self.assertEqual(self.by_file["onkelos_exod_en.json"].classification, "en")
        self.assertTrue(self.by_file["onkelos_exod_merged.json"].edition["merged"])
        self.assertTrue(any("skipped: not_a_version.json" in n for n in self.records[0].notes))

    def test_licences_manifest_and_fallbacks(self):
        self.assertEqual(self.by_file["onkelos_exod_taj.json"].distribution, "open")
        # File and manifest say Public Domain; the known-licence table treats Targum Jerusalem as CC BY-SA:
        # the most restrictive label wins (still open).
        tj = self.by_file["targum_jerusalem.json"]
        self.assertEqual(tj.licence, "CC BY-SA")
        self.assertEqual(tj.distribution, "open")
        self.assertEqual([d["licence"] for d in tj.licence_decision["labels_seen"]],
                         ["Public Domain", "Public Domain", "CC BY-SA"])
        self.assertIn("targum-jerusalem", tj.licence_decision["winner"]["source"])
        te = self.by_file["onkelos_exod_te.json"]        # manifest CC-BY-SA, file CC-BY-NC: stricter wins
        self.assertEqual(te.distribution, "local_only")
        self.assertEqual(te.licence, "CC-BY-NC")
        self.assertTrue(any("labels disagree" in n for n in te.notes))
        self.assertEqual(self.by_file["targum_sheni.json"].licence, "unknown")
        self.assertEqual(self.by_file["targum_sheni.json"].distribution, "local_only")
        self.assertEqual(self.by_file["onkelos_exod_merged.json"].distribution, "local_only")
        self.assertEqual(self.by_file["onkelos_exod_en.json"].distribution, "open")      # CC0, not in manifest

    def test_text_cleaning_and_sections(self):
        taj = self.by_file["onkelos_exod_taj.json"]
        v = taj.verse("exodus", 1, 1)
        self.assertEqual(v.text, "beginning bold end & more")
        self.assertIn("footnote", v.raw)
        tj = self.by_file["targum_jerusalem.json"]
        self.assertEqual(tj.sections["Title"], "Targum Yerushalmi")
        self.assertEqual(tj.sections["Introduction"], "intro one intro two")
        self.assertEqual(set(tj.books), {"genesis", "exodus"})
        self.assertIn(("genesis", 1, 2), tj.empty_refs)
        self.assertEqual(R.lookup_native(tj, "genesis", 1, 2)["status"], STATUS_MISSING_MATERIAL)
        self.assertEqual(R.lookup_native(tj, "genesis", 3, 2)["text"], "tj-gen 3:2")
        self.assertEqual(R.lookup_saints(tj, "leviticus", 1, 1)["status"], STATUS_MISSING_DATA)
        sheni = self.by_file["targum_sheni.json"]
        self.assertEqual(sheni.verse("esther", 1, 1).text, "para a para b")

    def test_sefaria_numbering_to_mt_and_saints(self):
        taj = self.by_file["onkelos_exod_taj.json"]
        mt = vf.from_saints("hebrew", "exodus", 20, 17)
        self.assertEqual(R.sefaria_to_mt(taj, "exodus", 20, 13)[0], [(20, 13), (20, 14), (20, 15), (20, 16)])
        self.assertEqual(R.sefaria_to_mt(taj, "exodus", 20, 14)[0], [(20, 17)])
        self.assertEqual(R.sefaria_to_mt(taj, "exodus", 20, 12)[0], [(20, 12)])
        decalogue = R.lookup_saints(taj, "exodus", *vf.to_saints("hebrew", "exodus", 20, 14)[0])
        self.assertEqual(decalogue["status"], STATUS_UNCERTAIN)
        self.assertIn(R.R_SHARED, decalogue["reason"])
        self.assertEqual(len(decalogue["shared"]["exodus 20:13"]), 4)
        after = R.lookup_saints(taj, "exodus", *vf.to_saints("hebrew", "exodus", 20, 17)[0])
        self.assertEqual(after["text"], "onk-ex 20:14")
        self.assertEqual(after["status"], STATUS_ALIGNED)
        self.assertTrue(mt)
        # Chapters whose length differs from the MT (3 verses here) are flagged, never silently aligned.
        ch1 = R.lookup_saints(taj, "exodus", 1, 2)
        self.assertEqual(ch1["status"], STATUS_UNCERTAIN)
        self.assertIn(R.R_CHAPTER_LENGTH, ch1["reason"])

    def test_duplicate_editions_are_separate_results(self):
        reg = R.VersionRegistry(self.records)
        everything = reg.lookup_saints("exodus", 1, 1, open_only=False)
        ids = [x["version_id"] for x in everything]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(sum(1 for i in ids if i.startswith("sefaria-onkelos-exodus")), 3)
        open_ids = {x["version_id"] for x in reg.lookup_saints("exodus", 1, 1)}
        self.assertNotIn(self.by_file["onkelos_exod_te.json"].id, open_ids)
        missing = reg.lookup_saints("exodus", 1, 1, ids=["no-such-version"])
        self.assertEqual(missing[0]["status"], STATUS_MISSING_DATA)

    def test_manifest_shapes(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX))
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps({"a.json": "CC0", "b.json": {"licence": "CC-BY"}}))
        self.assertEqual(sefaria.read_manifest(d)[0], {"a.json": "CC0", "b.json": "CC-BY"})
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps([{"name": "c.json", "spdx": "CC-BY-SA-4.0"}]))
        self.assertEqual(sefaria.read_manifest(d)[0], {"c.json": "CC-BY-SA-4.0"})
        (d / "LICENCE_MANIFEST.json").write_text("{not json")
        got, problems = sefaria.read_manifest(d)
        self.assertEqual(got, {})
        self.assertTrue(problems)

    def test_book_from_title_and_classify(self):
        self.assertEqual(sefaria.book_from_title("Targum Jonathan on I Samuel"), "1-samuel")
        self.assertEqual(sefaria.book_from_title("Aramaic Targum to Song of Songs"), "song-of-songs")
        self.assertEqual(sefaria.book_from_title("Targum of II Chronicles"), "2-chronicles")
        self.assertIsNone(sefaria.book_from_title("Targum Jerusalem"))
        self.assertEqual(sefaria.classify("Onkelos Genesis", "he"), ("targum", "arc"))
        self.assertEqual(sefaria.classify("Tafsir Rasag", "he"), ("tafsir", "jrb"))
        self.assertEqual(sefaria.classify("Genesis", "he"), ("", "he"))


# ---------------------------------------------------------------------------------------------------
# Sefaria: the owner's real layout (nested folders, root LICENCE_MANIFEST.json with a 'kept' list)
# ---------------------------------------------------------------------------------------------------

_TAJ_VT = "Targum Onkelos, vocalized according to the Yemenite Taj"
_NESTED = {
    # relative path (as on disk) -> file content.  Mirrors the Sefaria export layout of the owner's
    # 04_Tier4_Aramaic_Targums_Open (no version file at the root; several files share a name).
    "Tanakh/Targum/Onkelos/Torah/Onkelos Exodus/Hebrew/%s.json" % _TAJ_VT: {
        "title": "Onkelos Exodus", "language": "he", "versionTitle": _TAJ_VT, "license": "CC-BY-SA",
        "versionSource": "https://he.wikisource.org/x", "text": [["taj-ex 1:1", "taj-ex 1:2"]]},
    "Tanakh/Targum/Onkelos/Torah/Onkelos Exodus/Hebrew/Torat Emet.json": {
        "title": "Onkelos Exodus", "language": "he", "versionTitle": "Torat Emet", "license": "Public Domain",
        "versionSource": "http://toratemetfreeware.com/", "text": [["TEMARKER 1:1", "TEMARKER 1:2"]]},
    "Tanakh/Targum/Targum Jonathan/Prophets/Targum Jonathan on Isaiah/Hebrew/Mikraot Gedolot.json": {
        "title": "Targum Jonathan on Isaiah", "language": "he", "versionTitle": "Mikraot Gedolot",
        "license": "Public Domain", "text": [["tj-isa 1:1"]]},
    "Tanakh/Targum/Targum Jonathan/Prophets/Targum Jonathan on Jeremiah/Hebrew/Mikraot Gedolot.json": {
        "title": "Targum Jonathan on Jeremiah", "language": "he", "versionTitle": "Mikraot Gedolot",
        "license": "Public Domain", "text": [["tj-jer 1:1"]]},
    "Tanakh/Targum/Targum Jerusalem/Targum Jerusalem/Hebrew/Targum Jerusalem on Torah.json": {
        "title": "Targum Jerusalem", "language": "he", "versionTitle": "Targum Jerusalem on Torah",
        "license": "Public Domain",
        "text": {"Title": "Targum Yerushalmi", "Introduction": ["intro one"], "Genesis": [["tj-gen 1:1"]]}},
    # Not version files: must be skipped, each with a reason.
    "Tanakh/Targum/Onkelos/Onkelos Exodus_index.json": {"title": "Onkelos Exodus", "categories": ["Tanakh"],
                                                          "schema": {"nodeType": "JaggedArrayNode"}},
    "books.json": {"books": [{"title": "Onkelos Exodus"}]},
    # A manifest in a subfolder with no rows: licence evidence for the files below it (none here), and
    # never a version file.  (One with rows applies to them: SefariaManifestChainTests.)
    "Tanakh/Targum/LICENCE_MANIFEST.json": {"note": "per-folder notes kept by the owner", "files": []},
}


def build_owner_targum_dir(d: Path, extra_rows=(), manifest=True, kept_override=None) -> Path:
    """The owner's layout: nested version files, a root manifest with a 'kept' list (Windows paths, mixed
    spellings), an 'excluded' list for a file left out, and non-version JSON."""
    d.mkdir(parents=True, exist_ok=True)
    for rel, data in _NESTED.items():
        p = d / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    import unicodedata
    win = lambda rel: rel.replace("/", "\\")  # noqa: E731
    kept = [
        # plain Windows relative path
        {"relative_path": win("Tanakh/Targum/Onkelos/Torah/Onkelos Exodus/Hebrew/%s.json" % _TAJ_VT),
         "license": "CC BY-SA", "title": "Onkelos Exodus", "versionTitle": _TAJ_VT},
        # './' prefix, doubled separators, different case
        {"path": ".\\Tanakh\\\\targum\\Onkelos\\TORAH\\Onkelos Exodus\\Hebrew\\Torat Emet.json",
         "licence": "Public Domain"},
        # decomposed Unicode (NFD) + forward slashes
        {"file": unicodedata.normalize("NFD", "Tanakh/Targum/Targum Jonathan/Prophets/Targum Jonathan on "
                                              "Isaiah/Hebrew/Mikraot Gedolot.json"), "licence_label": "Public Domain"},
        # an absolute local path (matched by its tail; never copied into provenance)
        {"local_path": "C:\\Users\\someone\\Studio\\04_Tier4_Aramaic_Targums_Open\\Tanakh\\Targum\\Targum Jonathan"
                       "\\Prophets\\Targum Jonathan on Jeremiah\\Hebrew\\Mikraot Gedolot.json",
         "license": "Public Domain"},
        {"dest": win("Tanakh/Targum/Targum Jerusalem/Targum Jerusalem/Hebrew/Targum Jerusalem on Torah.json"),
         "license": "Public Domain"},
    ]
    if kept_override is not None:
        kept = kept_override
    if manifest:
        man = {"generated_by": "owner download script", "counts": {"kept": len(kept), "excluded": 1},
               "kept": kept + list(extra_rows),
               "excluded": [{"relative_path": win("Tanakh/Targum/Onkelos/Torah/Onkelos Exodus/Hebrew/Sifsei "
                                                  "Chachomim Chumash, Metsudah Publications, 2009.json"),
                             "license": "CC-BY-NC", "reason": "NonCommercial"}]}
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps(man, ensure_ascii=False), encoding="utf-8")
    return d


class SefariaNestedOwnerLayoutTests(unittest.TestCase):
    """Codex QA on 2986cf5: the owner's directory has no version file at its root; load_dir loaded 0 and
    read_manifest returned 0.  These fixtures mirror that layout."""

    @classmethod
    def setUpClass(cls):
        cls.dir = build_owner_targum_dir(Path(tempfile.mkdtemp(dir=_SANDBOX)) / "04_Tier4_Aramaic_Targums_Open")
        cls.rep = sefaria.load_report(cls.dir)
        cls.by_rel = {r.edition["relative_path"]: r for r in cls.rep.records}

    def test_recursive_discovery_by_content(self):
        self.assertEqual(len(self.rep.records), 5)
        self.assertEqual(sorted(self.by_rel), sorted(k for k, v in _NESTED.items() if "versionTitle" in v))
        skipped = {s["path"]: s["reason"] for s in self.rep.skipped}
        self.assertEqual(set(skipped), {"LICENCE_MANIFEST.json", "books.json", "Tanakh/Targum/LICENCE_MANIFEST.json",
                                        "Tanakh/Targum/Onkelos/Onkelos Exodus_index.json"})
        self.assertIn("index / schema", skipped["Tanakh/Targum/Onkelos/Onkelos Exodus_index.json"])
        self.assertIn("no 'text'", skipped["books.json"])
        self.assertIn("licence manifest in a subfolder", skipped["Tanakh/Targum/LICENCE_MANIFEST.json"])
        self.assertTrue(any(n.startswith("skipped: books.json") for n in self.rep.records[0].notes))
        # The round-1 behaviour (top level only) finds nothing here: that is what Codex measured (0 loaded).
        self.assertEqual(sefaria.load_dir(self.dir, recursive=False), [])
        self.assertEqual(len(sefaria.load_dir(self.dir)), 5)
        self.assertEqual(len(R.load_versions(self.dir)), 5)                 # detect_kind: nested Sefaria dir
        self.assertEqual(R.detect_kind(self.dir), R.KIND_SEFARIA)
        with self.assertRaises(ValueError):
            sefaria.load_dir(self.dir, strict=True)                          # strict: non-version JSON raises

    def test_kept_list_read_and_matched_by_normalised_path(self):
        man = sefaria.read_manifest_rows(self.dir)
        self.assertEqual((man.shape, man.has_kept_list, len(man.kept_rows()), len(man.rows)), ("kept-list", True, 5, 6))
        flat, problems = sefaria.read_manifest(self.dir)
        self.assertEqual(len(flat), 6)                                       # was 0 on the owner's manifest
        self.assertEqual(problems, [])
        how = {m["relative_path"]: m["matched_by"] for m in self.rep.matches}
        self.assertEqual(len(how), 5)
        jer = "Tanakh/Targum/Targum Jonathan/Prophets/Targum Jonathan on Jeremiah/Hebrew/Mikraot Gedolot.json"
        self.assertEqual(how.pop(jer), "relative path suffix")               # absolute path -> tail
        self.assertEqual(set(how.values()), {"relative path"})               # case / ./ / \\ / NFD normalised
        cov = self.rep.coverage()
        self.assertTrue(cov["complete"], self.rep.problems())
        self.assertEqual((cov["kept_rows"], cov["kept_rows_matched"], cov["records_matched_to_kept_row"]), (5, 5, 5))
        self.assertEqual(self.rep.unmatched_files, [])
        self.assertEqual([(r["section"], r["kept"]) for r in self.rep.unmatched_rows], [("excluded", False)])
        self.assertEqual(self.rep.problems(), [])
        self.rep.raise_if_incomplete()

    def test_manifest_kept_shapes(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX))
        shapes = {
            "kept-list": {"kept": {"a\\b.json": "CC0", "c.json": {"licence": "CC BY-SA"}}, "skipped": ["x.json"]},
            "status-rows": [{"file": "a.json", "license": "CC0", "status": "kept"},
                            {"file": "b.json", "license": "CC-BY-NC", "status": "skipped"}],
        }
        for want, data in shapes.items():
            (d / "LICENCE_MANIFEST.json").write_text(json.dumps(data), encoding="utf-8")
            man = sefaria.read_manifest_rows(d)
            self.assertEqual((man.shape, man.has_kept_list), (want, True))
            self.assertEqual([r.kept for r in man.rows], [True, True, False] if want == "kept-list" else [True, False])
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps({"files": {"kept": [{"rel_path": "a.json",
                                                                                  "license_label": "CC0"}]}}))
        man = sefaria.read_manifest_rows(d)
        self.assertEqual((man.shape, man.rows[0].section, man.rows[0].path, man.rows[0].licence),
                         ("kept-list", "files.kept", "a.json", "CC0"))
        self.assertEqual(sefaria.read_manifest(d)[0], {"a.json": "CC0"})

    def test_norm_relpath(self):
        n = sefaria.norm_relpath
        self.assertEqual(n(".\\A\\\\b//C.json"), "a/b/c.json")
        self.assertEqual(n("/a/./b/c.JSON"), "a/b/c.json")
        self.assertEqual(n("e\u0301/x.json"), n("\u00e9/X.json"))           # NFC
        self.assertEqual(n("dir. /x.json"), "dir/x.json")                    # Windows drops trailing ' .'
        self.assertEqual(n("Taj .json"), "taj .json")                        # ... but not inside a name

    def test_provenance_on_each_record(self):
        for rel, r in self.by_rel.items():
            prov = r.edition["provenance"]
            self.assertEqual(prov["relative_path"], rel)
            self.assertEqual(prov["directory"], "04_Tier4_Aramaic_Targums_Open")
            self.assertEqual(prov["manifest"], "LICENCE_MANIFEST.json")
            self.assertEqual(prov["manifest_section"], "kept")
            self.assertTrue(prov["manifest_kept"])
            self.assertIsInstance(prov["manifest_row"], int)
            self.assertEqual(prov["sha256"], r.sha256)
            self.assertEqual(r.edition["file"], Path(rel).name)
            # Portable: relative to the evidence root (the topmost manifest's folder), forward slashes; the
            # local path is a runtime attribute only.
            self.assertEqual(r.source_path, rel)
            self.assertEqual(r.source_label, "04_Tier4_Aramaic_Targums_Open/" + rel)
            self.assertEqual(os.path.normcase(str(R.local_path_of(r))), os.path.normcase(str(self.dir / rel)))
            self.assertNotIn("local_path", r.to_dict(include_text=False))
            self.assertEqual([m["manifest"] for m in prov["manifests"]],
                             ["LICENCE_MANIFEST.json", "Tanakh/Targum/LICENCE_MANIFEST.json"])
        jer = next(r for k, r in self.by_rel.items() if "Jeremiah" in k)
        prov = jer.edition["provenance"]
        self.assertEqual(prov["manifest_fields_relativised"], ["local_path"])
        self.assertNotIn("someone", json.dumps(jer.metadata(), ensure_ascii=False))   # no user folder carried
        self.assertTrue(prov["manifest_row_fields"]["local_path"].endswith("Jeremiah/Hebrew/Mikraot Gedolot.json"))
        taj = next(r for k, r in self.by_rel.items() if "Taj" in k)
        self.assertEqual(taj.edition["provenance"]["manifest_row_fields"]["license"], "CC BY-SA")
        self.assertEqual(taj.edition["provenance"]["matched_by"], "relative path")
        # Two files called 'Mikraot Gedolot.json' stay two records with distinct ids.
        ids = [r.id for r in self.rep.records]
        self.assertEqual(len(ids), len(set(ids)))

    def test_licences_most_restrictive_with_manifest_rows(self):
        te = next(r for k, r in self.by_rel.items() if k.endswith("Torat Emet.json"))
        self.assertEqual((te.licence, te.distribution), ("CC-BY-NC", "local_only"))       # known relabel wins
        self.assertIn("LICENCE_MANIFEST.json", [d["source"] for d in te.licence_decision["labels_seen"]])
        taj = next(r for k, r in self.by_rel.items() if "Taj" in k)
        self.assertEqual(taj.distribution, "open")
        self.assertEqual([d["licence"] for d in taj.licence_decision["labels_seen"]][:2], ["CC-BY-SA", "CC BY-SA"])
        tj = next(r for k, r in self.by_rel.items() if "Jerusalem" in k)
        self.assertEqual((tj.licence, tj.distribution), ("CC BY-SA", "open"))
        self.assertEqual(tj.sections["Title"], "Targum Yerushalmi")                         # named-book dict
        self.assertEqual(tj.sections["Introduction"], "intro one")
        self.assertEqual(tj.verse("genesis", 1, 1).text, "tj-gen 1:1")
        isa = next(r for k, r in self.by_rel.items() if "Isaiah" in k)
        self.assertEqual(isa.edition["provenance"]["manifest_row_fields"]["licence_label"], "Public Domain")
        self.assertEqual(isa.edition["manifest_licence"], "Public Domain")

    def test_unmatched_rows_and_files_are_reported(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "t"
        ghost = {"relative_path": "Tanakh\\Targum\\Onkelos\\Torah\\Onkelos Genesis\\Hebrew\\Torat Emet.json",
                 "license": "Public Domain"}
        build_owner_targum_dir(d, extra_rows=[ghost])
        extra = d / "Tanakh" / "Extra" / "Hebrew" / "Unlisted.json"
        extra.parent.mkdir(parents=True)
        extra.write_text(json.dumps({"title": "Aramaic Targum to Ruth", "language": "he", "versionTitle": "X",
                                     "license": "Public Domain", "text": [["UNLISTED 1:1"]]}), encoding="utf-8")
        rep = sefaria.load_report(d)
        cov = rep.coverage()
        self.assertFalse(cov["complete"])
        self.assertEqual(cov["kept_rows_unmatched"], ["row 5 (kept): %s" % ghost["relative_path"]])
        self.assertEqual(cov["records_without_kept_row"], ["Tanakh/Extra/Hebrew/Unlisted.json"])
        self.assertEqual(rep.unmatched_files, ["Tanakh/Extra/Hebrew/Unlisted.json"])
        unlisted = next(r for r in rep.records if r.edition["relative_path"].endswith("Unlisted.json"))
        self.assertEqual(unlisted.distribution, "local_only")             # not on the owner's kept list
        self.assertIn("kept list", unlisted.licence_decision["forced_local_only"])
        probs = rep.problems()
        self.assertTrue(any("matched no loaded record" in p for p in probs))
        self.assertTrue(any("matched no kept manifest row" in p for p in probs))
        with self.assertRaises(ValueError):
            rep.raise_if_incomplete()

    def test_left_out_file_stays_local_only(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "t"
        build_owner_targum_dir(d)
        p = d / "Tanakh/Targum/Onkelos/Torah/Onkelos Exodus/Hebrew/Sifsei Chachomim Chumash, Metsudah Publications, 2009.json"
        p.write_text(json.dumps({"title": "Onkelos Exodus", "language": "he", "versionTitle": "Sifsei", "license": "Public Domain",
                                 "text": [["SIFSEIMARKER"]]}), encoding="utf-8")
        rep = sefaria.load_report(d)
        rec = next(r for r in rep.records if "Sifsei" in r.edition["relative_path"])
        self.assertEqual(rec.distribution, "local_only")
        self.assertEqual(rec.licence, "CC-BY-NC")                          # the row's label is seen too
        self.assertEqual(rep.not_kept_files[0]["section"], "excluded")
        self.assertFalse(rep.complete)                                     # a record without a kept row

    def test_basename_fallback_only_when_unique(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "t"
        kept = [{"filename": "Torat Emet.json", "license": "Public Domain"},
                {"filename": "Mikraot Gedolot.json", "license": "Public Domain"},
                {"filename": "Mikraot Gedolot.json", "license": "Public Domain"}]
        build_owner_targum_dir(d, kept_override=kept)
        rep = sefaria.load_report(d)
        how = {m["relative_path"]: m["matched_by"] for m in rep.matches}
        self.assertEqual(how, {"Tanakh/Targum/Onkelos/Torah/Onkelos Exodus/Hebrew/Torat Emet.json": "file name (unique)"})
        te = next(r for r in rep.records if r.edition["relative_path"].endswith("Torat Emet.json"))
        self.assertTrue(any("matched by file name (unique)" in n for n in te.notes))
        self.assertEqual(len(rep.ambiguous), 2)                            # 'Mikraot Gedolot.json' x 2 files x 2 rows
        self.assertFalse(rep.complete)
        self.assertEqual(len(rep.coverage()["kept_rows_unmatched"]), 2)

    def test_sha256_and_title_fallbacks(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "t"
        build_owner_targum_dir(d)
        isa = d / "Tanakh/Targum/Targum Jonathan/Prophets/Targum Jonathan on Isaiah/Hebrew/Mikraot Gedolot.json"
        sha = hashlib.sha256(isa.read_bytes()).hexdigest()
        kept = [{"path": "elsewhere/renamed.json", "sha256": sha, "license": "Public Domain"},
                {"path": "elsewhere/other.json", "title": "Targum Jonathan on Jeremiah",
                 "versionTitle": "mikraot gedolot ", "license": "Public Domain"}]
        build_owner_targum_dir(d, kept_override=kept)
        rep = sefaria.load_report(d)
        how = {Path(m["relative_path"]).parent.parent.name: m["matched_by"] for m in rep.matches}
        self.assertEqual(how, {"Targum Jonathan on Isaiah": "sha256",
                               "Targum Jonathan on Jeremiah": "title + versionTitle (unique)"})

    def test_registry_and_single_file_use_the_manifest(self):
        reg = R.VersionRegistry.from_paths(targum_dir=self.dir)
        info = reg.inputs["targum_dir"]
        self.assertEqual(len(info["records"]), 5)
        self.assertTrue(info["coverage_complete"])
        self.assertEqual(len(info["load_report"].records), 5)
        f = self.dir / "Tanakh/Targum/Onkelos/Torah/Onkelos Exodus/Hebrew/Torat Emet.json"
        (rec,) = sefaria.load_path(f)
        self.assertEqual(rec.edition["provenance"]["matched_by"], "relative path")
        self.assertEqual(rec.edition["manifest_licence"], "Public Domain")
        self.assertEqual(rec.distribution, "local_only")
        # A directory whose only root JSON is absent still reads as Sefaria (nested files only).
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "t"
        build_owner_targum_dir(d, manifest=False)
        (d / "books.json").unlink()
        self.assertEqual(R.detect_kind(d), R.KIND_SEFARIA)
        rep = sefaria.load_report(d)
        self.assertEqual((len(rep.records), rep.coverage()["rule"]), (5, "no kept list: every version file found loads"))
        self.assertTrue(rep.complete)


# ---------------------------------------------------------------------------------------------------
# Synthetic Text-Fabric, TSV
# ---------------------------------------------------------------------------------------------------

def build_tf(d: Path) -> Path:
    d.mkdir(parents=True, exist_ok=True)
    files = {
        "otype.tf": "@node\n@valueType=str\n@writtenBy=test\n\n1-6\tword\n7\tbook\n8\tchapter\n9-10\tverse\n",
        "oslots.tf": "@edge\n@valueType=str\n\n7\t1-6\n1-6\n1-3\n4,5-6\n",
        "book.tf": "@node\n@valueType=str\n\n7\tReges_I\n",
        "chapter.tf": "@node\n@valueType=int\n\n8\t2\n",
        "verse.tf": "@node\n@valueType=int\n\n9\t1\n2\n",
        "g_word_utf8.tf": "@node\n@valueType=str\n\nא\nב\\tב\nג\nד\nה\nו\n",
        "trailer_utf8.tf": "@node\n@valueType=str\n\n \n \n׃ \n \n \n׃\n",
    }
    for name, text in files.items():
        (d / name).write_text(text, encoding="utf-8")
    return d


class TextFabricAndTsvTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(dir=_SANDBOX))

    def test_tf_parsing_helpers(self):
        self.assertEqual(textfabric.parse_spec("1-3,7"), [1, 2, 3, 7])
        self.assertEqual(textfabric.unescape("a\\tb\\\\c\\nd"), "a\tb\\c\nd")

    def test_tf_record_is_local_only(self):
        rec = R.load_version(build_tf(self.tmp / "plain_tf"), licence="Public Domain")
        self.assertEqual(rec.kind, R.KIND_TEXTFABRIC)
        self.assertEqual(rec.distribution, "local_only")         # always, whatever the licence
        self.assertEqual(rec.books, ("1-kings",))                 # ETCBC 'Reges_I' = 1 Kings
        self.assertEqual(rec.verse("1-kings", 2, 1).text, "א ב ב ג׃")
        self.assertEqual(rec.verse("1-kings", 2, 2).text, "ד ה ו׃")
        x = R.lookup_saints(rec, "1-kings", *vf.to_saints("hebrew", "1-kings", 2, 1)[0])
        self.assertIn("א", x["text"])
        q = R.load_version(build_tf(self.tmp / "05_Tier5_Quarantined_Syriac_Peshitta_NC" / "tf"))
        self.assertEqual(q.tier, 5)
        self.assertEqual(q.distribution, "local_only")

    def test_tsv_import(self):
        p = self.tmp / "my-version.tsv"
        p.write_text("#title: Test TSV\n#language: syc\n#numbering: KJV\n#licence: CC-BY\n# a comment\n"
                     "Matthew 1:1\tfirst\nMatt.1.2\tsecond\nmatthew 1:1\tduplicate\nTobit 1:1\tskip\n"
                     "nonsense\tline\nMatthew 1:3\t\n", encoding="utf-8")
        rec = R.load_version(p)
        self.assertEqual((rec.title, rec.language, rec.numbering, rec.distribution), ("Test TSV", "syc", "KJV", "open"))
        self.assertEqual(rec.verse("matthew", 1, 1).text, "first")            # first line kept
        self.assertIn(("matthew", 1, 3), rec.empty_refs)
        self.assertTrue(any("repeated" in n for n in rec.notes))
        self.assertTrue(any("unreadable" in n for n in rec.notes))
        self.assertEqual(R.lookup_saints(rec, "matthew", 1, 2)["status"], STATUS_ALIGNED)
        self.assertEqual(R.lookup_saints(rec, "matthew", 1, 3)["reason"], R.R_NATIVE_EMPTY)
        p2 = self.tmp / "undeclared.tsv"
        p2.write_text("John 1:1\tin principio\n", encoding="utf-8")
        rec2 = R.load_version(p2)
        self.assertEqual(rec2.numbering, R.NUMBERING_UNKNOWN)
        self.assertEqual(rec2.distribution, "local_only")                     # licence unknown
        y = R.lookup_saints(rec2, "john", 1, 1)
        self.assertEqual(y["status"], STATUS_UNCERTAIN)
        self.assertIn(R.R_NUMBERING_UNKNOWN, y["reason"])


# ---------------------------------------------------------------------------------------------------
# Licence gate
# ---------------------------------------------------------------------------------------------------

class LicenceGateTests(unittest.TestCase):
    def test_is_local_only(self):
        self.assertTrue(R.is_local_only("/x/05_Tier5_Quarantined_Syriac/a.json", "Public Domain"))
        self.assertTrue(R.is_local_only("/x/Quarantined/a.json", "CC0"))
        self.assertTrue(R.is_local_only("/x/a.local-nc-only/a.json", "CC0"))
        self.assertTrue(R.is_local_only("/x/a.json", "CC-BY-NC"))
        self.assertTrue(R.is_local_only("/x/a.json", "CC BY-ND 4.0"))
        self.assertTrue(R.is_local_only("/x/a.json", "unknown"))
        self.assertTrue(R.is_local_only("/x/a.json", ""))
        self.assertTrue(R.is_local_only("/x/a.json", "Public Domain", tier=5))
        self.assertFalse(R.is_local_only("/x/04_Tier4_Aramaic_Targums_Open/a.json", "Public Domain"))
        self.assertFalse(R.is_local_only("/x/a.json", "CC-BY-SA"))

    def test_open_writer_never_carries_local_only_material(self):
        tmp = Path(tempfile.mkdtemp(dir=_SANDBOX))
        sef = R.load_versions(build_sefaria_dir(tmp / "sefaria"))
        tf = R.load_version(build_tf(tmp / "05_Tier5_Quarantined_Syriac_Peshitta_NC" / "tf"), licence="Public Domain")
        nc = tmp / "nc.tsv"
        nc.write_text("#licence: CC BY-NC 4.0\n#numbering: KJV\nJohn 1:1\tNCMARKER text\n", encoding="utf-8")
        q = tmp / "Quarantined"
        q.mkdir()
        (q / "q.tsv").write_text("#licence: Public Domain\n#numbering: KJV\nJohn 1:1\tQUARANTINEMARKER text\n",
                                 encoding="utf-8")
        recs = sef + [tf, R.load_version(nc), R.load_version(q / "q.tsv")]
        # A record tampered with after loading (distribution flipped to 'open') is still refused.
        tampered = R.load_version(nc, record_id="tampered")
        tampered.distribution = "open"
        recs.append(tampered)
        local = [r for r in recs if r.distribution == "local_only" or r is tampered]
        self.assertTrue(local)
        opened = R.filter_open(recs)
        self.assertTrue(opened)
        self.assertFalse(set(map(id, opened)) & set(map(id, local)))
        out = tmp / "out_open"
        written = R.write_records(recs, out)
        blob = b"".join(p.read_bytes() for p in written)
        for marker in ("NCMARKER", "QUARANTINEMARKER", "te-marker", "א ב", "para a", "tampered"):
            self.assertNotIn(marker.encode("utf-8"), blob, marker)
        for r in local:
            self.assertNotIn(r.id.encode("utf-8"), blob)
        self.assertIn(b"onk-ex 20:14", blob)                      # open material does get written
        index = json.loads((out / "versions-index.json").read_text(encoding="utf-8"))
        self.assertTrue(all(x["distribution"] == "open" for x in index["records"]))
        # The same call with open_only=False does include them (so the assertions above are meaningful).
        blob_all = b"".join(p.read_bytes() for p in R.write_records(recs, tmp / "out_all", open_only=False))
        self.assertIn(b"NCMARKER", blob_all)
        reg = R.VersionRegistry(recs)
        self.assertEqual({r.id for r in reg.records()}, {r.id for r in opened})
        self.assertTrue(all(x["distribution"] == "open" for x in reg.lookup_saints("john", 1, 1)))

    def test_make_record_cannot_open_closed_material(self):
        r = R.make_record(id="x", title="x", language="la", script="Latn", numbering="MT", licence="CC-BY-NC",
                          kind=R.KIND_TSV, distribution="open")
        self.assertEqual(r.distribution, "local_only")
        r2 = R.make_record(id="y", title="y", language="la", script="Latn", numbering="weird", licence="CC0",
                           kind=R.KIND_TSV, distribution="local_only")
        self.assertEqual(r2.distribution, "local_only")             # stricter request honoured
        self.assertEqual(r2.numbering, R.NUMBERING_UNKNOWN)
        for r in (r, r2):
            for k in ("licence", "tier", "distribution"):
                self.assertIn(k, r.metadata())


class ExportIsolationTests(unittest.TestCase):
    """Codex QA on 2986cf5: a local-only export followed by an open export into the same directory left the
    restricted JSON behind.  Open and local-only exports must stay in separate directories."""

    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp(dir=_SANDBOX))
        nc = tmp / "nc.tsv"
        nc.write_text("#licence: CC BY-NC 4.0\n#numbering: KJV\nJohn 1:1\tNCSECRET text\n", encoding="utf-8")
        q = tmp / "05_Tier5_Quarantined"
        q.mkdir()
        (q / "q.tsv").write_text("#licence: Public Domain\n#numbering: KJV\nJohn 1:2\tQSECRET text\n", encoding="utf-8")
        op = tmp / "open.tsv"
        op.write_text("#licence: CC0\n#numbering: KJV\nJohn 1:1\topen words\n", encoding="utf-8")
        op2 = tmp / "open2.tsv"
        op2.write_text("#licence: Public Domain\n#numbering: KJV\nJohn 1:3\tsecond open words\n", encoding="utf-8")
        cls.local = [R.load_version(nc, record_id="nc-record-ZQ"), R.load_version(q / "q.tsv", record_id="tier5-record-ZQ")]
        cls.open_a = R.load_version(op, record_id="open-a")
        cls.open_b = R.load_version(op2, record_id="open-b")
        cls.restricted_tokens = [b"NCSECRET", b"QSECRET", b"nc-record-ZQ", b"tier5-record-ZQ", b"nc_record_ZQ",
                                 b"tier5_record_ZQ", b"CC BY-NC", b"local_only"]
        assert all(r.distribution == "local_only" for r in cls.local)
        assert cls.open_a.distribution == cls.open_b.distribution == "open"

    @staticmethod
    def snapshot(d: Path):
        return {p.relative_to(d).as_posix(): p.read_bytes() for p in sorted(d.rglob("*")) if p.is_file()}

    def test_local_then_open_same_dir_is_refused_and_nothing_changes(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "exp"
        R.write_records(self.local + [self.open_a], d, open_only=False)
        marker = json.loads((d / R.EXPORT_MARKER).read_text(encoding="utf-8"))
        self.assertEqual(marker["mode"], "local_only")
        self.assertEqual(len(marker["files"]), 4)                            # 3 records + index
        self.assertTrue(all(len(e["sha256"]) == 64 for e in marker["files"]))
        before = self.snapshot(d)
        with self.assertRaises(R.ExportIsolationError) as cm:
            R.write_records([self.open_a], d)
        self.assertIn(R.EXPORT_MARKER, cm.exception.offending)
        self.assertIn("nc-record-ZQ.json", cm.exception.offending)
        self.assertIn("separate directory", str(cm.exception))
        self.assertEqual(self.snapshot(d), before)                             # no file changed
        with self.assertRaises(ValueError):                                     # it is a ValueError
            R.check_export_target(d, open_only=True)

    def test_open_then_local_same_dir_is_refused(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "exp"
        R.write_records([self.open_a], d)
        before = self.snapshot(d)
        with self.assertRaises(R.ExportIsolationError):
            R.write_records(self.local, d, open_only=False)
        self.assertEqual(self.snapshot(d), before)

    def test_open_then_open_removes_only_its_own_stale_files(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "exp"
        R.write_records([self.open_a, self.open_b], d)
        self.assertTrue((d / "open-b.json").is_file())
        (d / "notes.txt").write_text("my notes", encoding="utf-8")
        (d / "mine.json").write_text(json.dumps({"hello": "world"}), encoding="utf-8")
        sub = d / "sub"
        sub.mkdir()
        (sub / "open-b.json").write_text("{}", encoding="utf-8")
        written = R.write_records([self.open_a], d)
        self.assertFalse((d / "open-b.json").exists())                         # stale, listed by the marker
        self.assertEqual((d / "notes.txt").read_text(encoding="utf-8"), "my notes")
        self.assertEqual(json.loads((d / "mine.json").read_text(encoding="utf-8")), {"hello": "world"})
        self.assertEqual((sub / "open-b.json").read_text(encoding="utf-8"), "{}")
        marker = json.loads((d / R.EXPORT_MARKER).read_text(encoding="utf-8"))
        self.assertEqual(marker["removed_stale"], ["open-b.json"])
        self.assertEqual(sorted(e["name"] for e in marker["files"]), ["open-a.json", "versions-index.json"])
        self.assertEqual([p.name for p in written], ["open-a.json", "versions-index.json", R.EXPORT_MARKER])
        self.assertEqual(marker["left_in_place"], [])
        # A stale file changed since the last export cannot be removed safely: the export fails, names it and
        # changes nothing (it never reports success with a stale file left behind).
        R.write_records([self.open_a, self.open_b], d)
        (d / "open-b.json").write_text((d / "open-b.json").read_text(encoding="utf-8") + " ", encoding="utf-8")
        before = self.snapshot(d)
        with self.assertRaises(R.ExportIsolationError) as cm:
            R.write_records([self.open_a], d)
        self.assertEqual(cm.exception.offending, ["open-b.json"])
        self.assertIn("fresh output directory", str(cm.exception))
        self.assertEqual(self.snapshot(d), before)

    def test_local_then_local_is_fine(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "exp"
        R.write_records(self.local + [self.open_a], d, open_only=False)
        R.write_records(self.local[:1], d, open_only=False)
        self.assertEqual(sorted(p.name for p in d.iterdir()),
                         sorted([R.EXPORT_MARKER, "nc-record-ZQ.json", "versions-index.json"]))
        self.assertEqual(json.loads((d / R.EXPORT_MARKER).read_text(encoding="utf-8"))["mode"], "local_only")

    def test_legacy_local_product_without_marker_is_refused(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "exp"
        R.write_records(self.local, d, open_only=False)
        (d / R.EXPORT_MARKER).unlink()                                          # a round-1 export: no marker
        before = self.snapshot(d)
        with self.assertRaises(R.ExportIsolationError) as cm:
            R.write_records([self.open_a], d)
        self.assertEqual(sorted(cm.exception.offending), ["nc-record-ZQ.json", "tier5-record-ZQ.json",
                                                          "versions-index.json"])
        self.assertEqual(self.snapshot(d), before)
        # A single restricted record file with no index is found too.
        d2 = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "exp"
        d2.mkdir()
        (d2 / "old.json").write_text(json.dumps(self.local[0].to_dict()), encoding="utf-8")
        with self.assertRaises(R.ExportIsolationError):
            R.write_records([self.open_a], d2)
        # A markerless legacy OPEN product is overwritten by an open export (it is this writer's product) ...
        d3 = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "exp"
        R.write_records([self.open_a], d3)
        (d3 / R.EXPORT_MARKER).unlink()
        R.write_records([self.open_a], d3)
        # ... but a user's file that happens to have a product's name is not.
        d4 = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "exp"
        d4.mkdir()
        (d4 / "open-a.json").write_text(json.dumps({"mine": True}), encoding="utf-8")
        with self.assertRaises(R.ExportIsolationError) as cm:
            R.write_records([self.open_a], d4)
        self.assertEqual(cm.exception.offending, ["open-a.json"])
        self.assertEqual(json.loads((d4 / "open-a.json").read_text(encoding="utf-8")), {"mine": True})
        # An unreadable marker makes the mode unknown: refused.
        (d3 / R.EXPORT_MARKER).write_text("{broken", encoding="utf-8")
        with self.assertRaises(R.ExportIsolationError):
            R.write_records([self.open_a], d3)

    def test_sibling_directories_keep_the_modes_apart(self):
        base = Path(tempfile.mkdtemp(dir=_SANDBOX))
        everything = self.local + [self.open_a, self.open_b]
        for _ in range(2):                                                      # repeated export path
            R.write_records(everything, base / "local", open_only=False)
            R.write_records(everything, base / "open")
        self.assertEqual(json.loads((base / "open" / R.EXPORT_MARKER).read_text(encoding="utf-8"))["mode"], "open")
        blob_local = b"".join(self.snapshot(base / "local").values())
        for tok in (b"NCSECRET", b"QSECRET", b"nc-record-ZQ"):
            self.assertIn(tok, blob_local)                                      # the scan below is meaningful
        for rel, data in self.snapshot(base / "open").items():                  # every file, every byte
            for tok in self.restricted_tokens:
                self.assertNotIn(tok, data, (rel, tok))
        self.assertEqual(sorted(self.snapshot(base / "open")),
                         sorted([R.EXPORT_MARKER, "open-a.json", "open-b.json", "versions-index.json"]))


# ---------------------------------------------------------------------------------------------------
# TVTMS
# ---------------------------------------------------------------------------------------------------

TVTMS_SNIPPET = "\n".join([
    "TVTMS synthetic test file",
    "#DataStart(Condensed)\t\t\t",
    "#OneToOne\tGen.1:1\tGen.1:1\tGen.1:1",
    "#DataEnd(Condensed)\t\t\t",
    "#DataStart(Expanded)\t\t\t\t\t\t\t\t",
    "SourceType\tSourceRef\tStandardRef\tAction\tNoteMarker\tReversification Note\tVersification Note\tAncient Versions\tTests",
    "'=====\t\t\t\t\t\t\t\t",
    "\t\t\t\t\t\t\t\t",
    "Eng-KJV+Hebrew+Latin+Greek\tGen.2:25\tGen.2:25\tKeep verse\tAcd.\t\t\t(Hebrew=2:25)\t",
    "Greek2\tGen.3:1\tGen.2:25-3:1\tConcatenation\tOpt.\t\t\t\t",
    "Hebrew\tMal.3:19\tMal.4:1\tRenumber verse\tNec.\t\t\t\t",
    "Eng-KJV+Latin+Greek\tMal.4:1\tMal.4:1\tKeep verse\tAcd.\t\t\t\t",
    "Hebrew\tPsa.40:7\tPsa.40:6\tRenumber verse\tOpt.\t\t\t\t",
    "Eng-KJV\tPsa.40:6\tPsa.40:6\tKeep verse\tAcd.\t\t\t\t",
    "Latin+Greek\tPsa.39:7\tPsa.40:6\tRenumber verse\tOpt.\t\t\t\t",
    "Hebrew\tPsa.40:1\tPsa.40:Title\tRenumber title\tOpt.\t\t\t\t",
    "Eng-KJV\tPsa.40:Title\tPsa.40:Title\tKeep verse\tAcd.\t\t\t\t",
    "#DataEnd(Expanded)\t\t\t",
])


class TvtmsTests(unittest.TestCase):
    def test_parse_refs(self):
        self.assertEqual(tvtms.parse_refs("Psa.40:6"), [("Psa", 40, 6, "")])
        self.assertEqual(tvtms.parse_refs("Psa.40:Title"), [("Psa", 40, 0, "")])
        self.assertEqual(tvtms.parse_refs("Psa.13:6!a"), [("Psa", 13, 6, "a")])
        self.assertEqual(tvtms.parse_refs("Gen.31:55-32:1"), [("Gen", 31, 55, ""), ("Gen", 32, 1, "")])
        self.assertEqual(tvtms.book_code("1-samuel"), "1Sa")
        self.assertEqual(tvtms.book_code("Ps"), "Psa")

    def test_synthetic_file_and_compact_roundtrip(self):
        rows = tvtms.parse_tvtms_text(TVTMS_SNIPPET)
        self.assertEqual(len(rows), 9)                                   # the Greek2 row is kept
        self.assertEqual(rows[1].traditions, ("Greek2",))
        t = tvtms.Tvtms(rows, inventories=False)
        self.assertEqual(t.kjv_to_hebrew("malachi", 4, 1).pairs, [(3, 19)])
        self.assertEqual(t.convert("Hebrew", "Greek", "psalms", 40, 7).pairs, [(39, 7)])
        self.assertEqual(t.kjv_to_hebrew("psalms", 40, 6).pairs, [(40, 7)])
        title = t.kjv_to_hebrew("psalms", 40, 0)
        self.assertEqual(title.pairs, [(40, 1)])
        self.assertTrue(title.partial)
        self.assertTrue(t.kjv_to_hebrew("genesis", 2, 25).identity)
        compact = tvtms.build_compact(rows, {"commit": "test"})
        self.assertIn("STEPBible", compact["_attribution"])
        self.assertIn("No reference was changed", compact["_changes"])
        p = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "c.json.gz"
        p.write_bytes(gzip.compress(json.dumps(compact).encode("utf-8")))
        t2 = tvtms.load_tvtms(p)
        for args in [("Eng-KJV", "Hebrew", "malachi", 4, 1), ("Hebrew", "Greek", "psalms", 40, 7),
                     ("Eng-KJV", "Hebrew", "psalms", 40, 0), ("Latin", "Hebrew", "psalms", 39, 7)]:
            self.assertEqual(t.convert(*args), t2.convert(*args))
        o = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "TVTMS.txt"
        o.write_text(TVTMS_SNIPPET, encoding="utf-8")
        self.assertEqual(tvtms.load_tvtms(o).kjv_to_hebrew("malachi", 4, 1).pairs, [(3, 19)])
        with self.assertRaises(ValueError):
            tvtms.parse_tvtms_text("no sections here")

    def test_vendored_compact(self):
        data = json.loads(gzip.decompress(tvtms.VENDORED_COMPACT.read_bytes()))
        self.assertIn("CC BY", data["_attribution"])
        self.assertEqual(data["_source"]["commit"], "5de0a47f35f0fc13dfe1430d104e5db8a4285f9c")
        self.assertEqual(len(data["_source"]["sha256"]), 64)
        cases = {
            ("Eng-KJV", "Hebrew", "psalms", 40, 6): [(40, 7)],
            ("Eng-KJV", "Hebrew", "psalms", 40, 0): [(40, 1)],
            ("Eng-KJV", "Hebrew", "malachi", 4, 1): [(3, 19)],
            ("Eng-KJV", "Hebrew", "joel", 2, 28): [(3, 1)],
            ("Eng-KJV", "Hebrew", "genesis", 31, 55): [(32, 1)],
            ("Hebrew", "Greek", "psalms", 40, 7): [(39, 7)],
            ("Latin", "Hebrew", "psalms", 9, 22): [(10, 1)],
            ("Hebrew", "Latin", "psalms", 116, 10): [(115, 1)],
            ("Eng-KJV", "Greek", "2-corinthians", 13, 14): [(13, 13)],
            ("Eng-KJV", "Greek", "3-john", 1, 14): [(1, 14), (1, 15)],
            ("Greek", "Hebrew", "daniel", 3, 24): [],
            ("Eng-KJV", "Hebrew", "romans", 1, 1): [],
        }
        for args, want in cases.items():
            self.assertEqual(tvtms.opinion(*args).pairs, want, args)
        self.assertEqual(tvtms.kjv_to_hebrew("psalms", 40, 6).pairs, [(40, 7)])
        self.assertTrue(tvtms.opinion("Hebrew", "Greek", "jeremiah", 33, 14).maybe_empty)
        self.assertTrue(tvtms.default().kjv_to_hebrew("psalms", 13, 6).partial)
        self.assertLessEqual(len(tvtms.default().unparsed), 1)

    def test_vendored_compact_round2(self):
        data = json.loads(gzip.decompress(tvtms.VENDORED_COMPACT.read_bytes()))
        self.assertEqual(data["format"], tvtms.COMPACT_FORMAT)
        self.assertEqual(data["_source"]["sha256"],
                         "c42cdfec1ae82d3e0c7e2f6a89d73bbed28ede4cf3fe18d5582626881e8d5c78")
        self.assertEqual(data["_source"]["licence"], "CC BY 4.0")
        self.assertIn("Greek2", data["traditions"].values())
        self.assertTrue(data["tests"])
        self.assertLess(tvtms.VENDORED_COMPACT.stat().st_size, 150_000)       # a small derived subset
        t = tvtms.default()
        self.assertEqual(len(t.rows), 18854)
        self.assertTrue(all(e["applied"] for e in t.errata_report), t.errata_report)
        # IfEmpty rows whose tradition lacks the text are missing material, not targets.
        g = t.convert("Greek", "Hebrew", "jeremiah", 33, 14)
        self.assertEqual(g.pairs, [(26, 14)])
        h = t.convert("Hebrew", "Greek", "jeremiah", 33, 14)
        self.assertEqual(h.pairs, [])
        self.assertTrue(h.absent_in_target and h.missing)
        self.assertEqual(t.convert("Hebrew", "Greek", "jeremiah", 26, 14).pairs, [(33, 14)])
        # Streams: Theodotion Daniel 4, three-chapter Malachi (errata applied), Psalms in the Greek column.
        self.assertEqual(t.convert("Studio-Greek", "Hebrew", "daniel", 4, 1).pairs, [(3, 31)])
        self.assertEqual(t.convert("Greek", "Hebrew", "daniel", 4, 1).pairs, [(4, 1)])      # Old Greek
        self.assertEqual(t.convert("Studio-Greek", "Hebrew", "daniel", 4, 4).pairs, [(4, 1)])
        for heb, grk in ((22, 24), (23, 22), (24, 23)):
            self.assertEqual(t.convert("Hebrew", "Studio-Greek", "malachi", 3, heb).pairs, [(3, grk)])
            self.assertEqual(t.convert("Studio-Greek", "Hebrew", "malachi", 3, grk).pairs, [(3, heb)])
            self.assertEqual(vf.to_studio_greek("hebrew", "malachi", 3, heb), [(3, grk)])
        self.assertEqual(t.convert("Latin", "Studio-Greek", "malachi", 4, 5).pairs, [(3, 22)])
        self.assertEqual(t.convert("Studio-Greek", "Hebrew", "psalms", 9, 22).pairs, [(10, 1)])
        self.assertEqual(t.stream_summary()["Studio-Greek"]["columns"][2]["book"], "Psa")
        # Tests-based column choice: Swete keeps the Hebrew chapter division of Exod 7-8.
        self.assertEqual(t.convert("Studio-Greek", "Hebrew", "exodus", 7, 26).pairs, [(7, 26)])
        self.assertEqual(t.convert("Studio-Greek", "Hebrew", "exodus", 8, 1).pairs, [(8, 1)])
        self.assertEqual(t.convert("Greek", "Hebrew", "exodus", 8, 1).pairs, [(7, 26)])
        self.assertIn("Exo", t.stream_report("Studio-Greek")["Studio-Greek"]["chapter_switched"])
        # A psalm title lies in the tradition's own verse 1 (KJV Ps 11 title -> Greek 10:1).
        self.assertEqual(t.convert("Eng-KJV", "Greek", "psalms", 11, 0).refs, (("Psa", 10, 1, "title"),))


TVTMS_SNIPPET2 = "\n".join([
    "TVTMS synthetic test file 2",
    "#DataStart(Condensed)\t\t\t",
    "$Section (in Eng refs)\tEnglish KJV\tHebrew\tLatin\tGreek",
    "$Jer.26:1-24\tEnglish KJV\tHebrew\tLatin\tGreek",
    "OneToOne\tJer.26:14\tJer.26:14\tJer.26:14\tJer.33:14",
    "$Exo.8:1-8:32\tEnglish KJV\tHebrew\tLatin\tGreek",
    "#DataEnd(Condensed)\t\t\t",
    "#DataStart(Expanded)\t\t\t\t\t\t\t\t",
    "SourceType\tSourceRef\tStandardRef\tAction\tNoteMarker\tReversification Note\tVersification Note\tAncient Versions\tTests",
    "Greek\tJer.33:14\tJer.26:14\tRenumber verse*\tNec.\t\t\t(Hebrew=26:14 • Latin=26:14 • Greek=33:14)\tJer.33:14=Exist & Jer.52:34=Last",
    "Greek\tJer.33:14\tJer.33:14\tIfEmpty verse\tAcd.\t\t\t(Hebrew=33:14 • Latin=33:14 • Greek= --)\tJer.33:14=Exist",
    "Eng-KJV+Hebrew+Latin\tJer.33:14\tJer.33:14\tIfEmpty verse\tAcd.\t\t\t(Hebrew=33:14 • Latin=33:14 • Greek= --)\tJer.33:14=Exist",
    "Hebrew\tMal.3:19\tMal.4:1\tRenumber verse\tNec.\t\t\t\t",
    "Hebrew\tMal.3:22\tMal.4:4\tRenumber verse\tNec.\t\t\t\t",
    "Hebrew\tMal.3:23\tMal.4:5\tRenumber verse\tNec.\t\t\t\t",
    "Hebrew\tMal.3:24\tMal.4:6\tRenumber verse\tNec.\t\t\t\t",
    "Greek2\tMal.3:19\tMal.4:1\tRenumber verse\tNec.\t\t\t\t",
    "Greek2\tMal.3:22\tMal.4:6\tRenumber verse\tNec.\t\t\t\t",          # as printed (rotated)
    "Greek2\tMal.3:23\tMal.4:4\tRenumber verse\tNec.\t\t\t\t",
    "Greek2\tMal.3:24\tMal.4:5\tRenumber verse\tNec.\t\t\t\t",
    "Hebrew\tDan.3:31\tDan.4:1\tRenumber verse\tNec.\t\t\t\t",
    "Hebrew\tDan.4:1\tDan.4:4\tRenumber verse\tNec.\t\t\t\t",
    "Eng-KJV+Latin\tDan.4:1\tDan.4:1\tKeep verse\tAcd.\t\t\t\t",
    "Eng-KJV+Latin\tDan.4:4\tDan.4:4\tKeep verse\tAcd.\t\t\t\t",
    "Greek\tDan.4:1\tDan.4:4\tRenumber verse\tNec.\t\t\t(Hebrew=4:1 • Latin=4:4 • Greek=4:1)\tDan.4:34=Last",
    "Greek\tDan.4:1\tDan.4:1\tIfEmpty verse\tAcd.\t\t\t(Hebrew=3:31 • Latin=4:1 • Greek= --)\t",
    "Hebrew\tExo.7:26\tExo.8:1\tRenumber verse\tNec.\t\t\t\tExo.7:26=Exist & Exo.7:29=Last",
    "Eng-KJV+Latin+Greek\tExo.8:1\tExo.8:1\tKeep verse\tAcd.\t\t\t\tExo.8:1=Exist & Exo.7:25=Last",
    "Hebrew\tExo.8:1\tExo.8:5\tRenumber verse\tNec.\t\t\t\tExo.8:1=Exist & Exo.7:29=Last",
    "Eng-KJV+Latin+Greek\tExo.8:5\tExo.8:5\tKeep verse\tAcd.\t\t\t\tExo.8:5=Exist & Exo.7:25=Last",
    "Hebrew\tExo.8:5\tExo.8:9\tRenumber verse\tNec.\t\t\t\tExo.8:5=Exist & Exo.7:29=Last",
    "Eng-KJV+Latin+Greek\tExo.8:9\tExo.8:9\tKeep verse\tAcd.\t\t\t\tExo.8:9=Exist & Exo.7:25=Last",
    "Greek\tPsa.9:22\tPsa.10:1\tRenumber verse\tNec.\t\t\t\tPsa.9:22=Exist & Psa.9:39=Last",
    "AllBibles\tGen.1:1\tGen.1:1\tIfEmpty verse\tAcd.\t\t\t\t",
    "#DataEnd(Expanded)\t\t\t",
])

_SWETE_LIKE = {"greek": {"exodus": {7: frozenset(range(1, 30)), 8: frozenset(range(1, 29))},
                         "psalms": {9: frozenset(range(1, 22))}}}
_ENGLISH_LIKE = {"greek": {"exodus": {7: frozenset(range(1, 26)), 8: frozenset(range(1, 33))}}}


class TvtmsRound2Tests(unittest.TestCase):
    def setUp(self):
        self.rows = tvtms.parse_tvtms_text(TVTMS_SNIPPET2)

    def test_parse_keeps_greek2_absent_and_tests(self):
        self.assertEqual(len(self.rows), 24)                          # the AllBibles row is dropped
        ifempty = [r for r in self.rows if r.action == tvtms.IFEMPTY]
        self.assertEqual([r.absent for r in ifempty], [("Greek",), (), ("Greek",)])
        self.assertEqual(self.rows[0].tests, "Jer.33:14=Exist & Jer.52:34=Last")
        self.assertEqual(tvtms._absent_traditions("(Hebrew=1:1 • Greek= --)", ("Greek2", "Hebrew")), ("Greek2",))
        st = tvtms.file_statistics(TVTMS_SNIPPET2)
        self.assertEqual((st["expanded_rows"], st["condensed_dollar_lines"], st["condensed_blocks"]), (25, 3, 2))
        self.assertEqual(st["kept_rows"], 24)
        self.assertEqual(st["tokens"]["Greek2"], 4)

    def test_ifempty_is_missing_material_not_a_target(self):
        t = tvtms.Tvtms(self.rows, inventories=False)
        self.assertEqual(t.convert("Greek", "Hebrew", "jeremiah", 33, 14).pairs, [(26, 14)])
        h = t.convert("Hebrew", "Greek", "jeremiah", 33, 14)
        self.assertEqual((h.pairs, h.absent_in_target, h.missing, h.maybe_empty), ([], True, True, True))
        self.assertIn("absent in Greek", h.describe())
        self.assertEqual(t.convert("Hebrew", "Greek", "jeremiah", 26, 14).pairs, [(33, 14)])
        self.assertEqual(t.convert("Eng-KJV", "Hebrew", "jeremiah", 33, 14).pairs, [(33, 14)])  # Hebrew has it
        self.assertEqual(t.convert("Greek", "Hebrew", "daniel", 4, 1).pairs, [(4, 1)])          # not [4:1, 3:31]

    def test_errata_correct_rotated_greek2_malachi(self):
        t = tvtms.Tvtms(self.rows, inventories=False)
        applied = {e["id"]: e["applied"] for e in t.errata_report}
        self.assertTrue(applied["mal-greek2-3:22"] and applied["mal-greek2-3:23"] and applied["mal-greek2-3:24"])
        self.assertFalse(applied["dan-greek2-4:33!0"])                  # row not in this file: not forced
        for heb, grk in ((22, 24), (23, 22), (24, 23)):
            self.assertEqual(t.convert("Hebrew", "Studio-Greek", "malachi", 3, heb).pairs, [(3, grk)])
            self.assertEqual(t.convert("Hebrew", "Greek2", "malachi", 3, heb).pairs, [(3, grk)])
        self.assertEqual(t.convert("Hebrew", "Studio-Greek", "malachi", 3, 19).pairs, [(3, 19)])
        printed = tvtms.Tvtms(self.rows, errata=(), inventories=False)
        self.assertEqual(printed.convert("Hebrew", "Greek2", "malachi", 3, 22).pairs, [(3, 23)])
        self.assertEqual(printed.errata_report, [])
        for e in tvtms.ERRATA:
            self.assertTrue(e.reason and e.evidence and e.verified_by, e.id)

    def test_daniel_stream_is_theodotion(self):
        t = tvtms.Tvtms(self.rows, inventories=False)
        self.assertEqual(t.convert("Studio-Greek", "Hebrew", "daniel", 4, 1).pairs, [(3, 31)])
        self.assertEqual(t.convert("Studio-Greek", "Hebrew", "daniel", 4, 4).pairs, [(4, 1)])
        self.assertEqual(t.convert("Hebrew", "Studio-Greek", "daniel", 3, 31).pairs, [(4, 1)])
        self.assertEqual(tvtms.norm_tradition("swete"), "Studio-Greek")
        self.assertEqual(tvtms.STREAMS["Studio-Greek"].column_for("Dan", 4), "Eng-KJV")
        self.assertEqual(tvtms.STREAMS["Studio-Greek"].column_for("Dan", 5), "Greek")
        self.assertEqual(tvtms.STREAMS["Studio-Greek"].column_for("Mal", 3), "Greek2")

    def test_evaluate_tests(self):
        inv = _SWETE_LIKE["greek"]
        self.assertTrue(tvtms.evaluate_tests("Exo.7:26=Exist & Exo.7:29=Last", inv, own=("Exo", 7, 26, "")))
        self.assertFalse(tvtms.evaluate_tests("Exo.8:1=Exist & Exo.7:25=Last", inv))
        self.assertIsNone(tvtms.evaluate_tests("Exo.8:1=Exist", inv, own=("Exo", 8, 1, "")))
        self.assertIsNone(tvtms.evaluate_tests("Exo.25:33<Exo.25:34", inv))           # length: undecidable
        self.assertIsNone(tvtms.evaluate_tests("Tob.1:1=Exist", inv))                 # book not in inventory
        self.assertTrue(tvtms.evaluate_tests("Exo.9:1=NotExist", inv))
        self.assertIsNone(tvtms.evaluate_tests("Gen.6:1.2=Exist & Psa.3:TextBeforeV1=NotExist", inv))

    def test_stream_column_chosen_by_tests_on_the_inventory(self):
        swete = tvtms.Tvtms(self.rows, inventories=_SWETE_LIKE)
        self.assertEqual(swete.convert("Studio-Greek", "Hebrew", "exodus", 7, 26).pairs, [(7, 26)])
        self.assertEqual(swete.convert("Studio-Greek", "Hebrew", "exodus", 8, 1).pairs, [(8, 1)])
        self.assertEqual(swete.convert("Studio-Greek", "Hebrew", "exodus", 8, 5).pairs, [(8, 5)])
        self.assertEqual(swete.convert("Hebrew", "Studio-Greek", "exodus", 7, 26).pairs, [(7, 26)])
        rep = swete.stream_report("Studio-Greek")["Studio-Greek"]
        self.assertEqual(rep["chapter_columns"], {"Exo 8": "Hebrew"})
        self.assertEqual(rep["switched"], {"Exo": {"Hebrew": 1}})                   # Exod 7:26
        # Psalms are forced to the Greek column whatever the inventory says.
        self.assertEqual(swete.convert("Studio-Greek", "Hebrew", "psalms", 9, 22).pairs, [(10, 1)])
        self.assertEqual(rep["forced"], {"Dan": 2, "Mal": 4, "Psa": 1})
        english = tvtms.Tvtms(self.rows, inventories=_ENGLISH_LIKE)
        self.assertEqual(english.convert("Studio-Greek", "Hebrew", "exodus", 8, 1).pairs, [(7, 26)])
        self.assertEqual(english.stream_report("Studio-Greek")["Studio-Greek"]["switched_total"], 0)
        plain = tvtms.Tvtms(self.rows, inventories=False)
        self.assertEqual(plain.convert("Studio-Greek", "Hebrew", "exodus", 8, 1).pairs, [(7, 26)])
        self.assertIsNone(plain.stream_report("Studio-Greek")["Studio-Greek"]["inventory"])

    def test_compact_generator_roundtrip(self):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX))
        src = d / "TVTMS.txt"
        src.write_text(TVTMS_SNIPPET2, encoding="utf-8")
        out1 = tvtms.write_compact(src, d / "a.json.gz", commit="abc", repo_path="Versification/x.txt")
        out2 = tvtms.write_compact(src, d / "b.json.gz", commit="abc", repo_path="Versification/x.txt")
        # Deterministic content: compare the decompressed JSON and its sha256, never the gzip bytes
        # (zlib builds differ, e.g. zlib-ng on Windows Python 3.15; Codex QA 5 Dec 2026).
        raw1, raw2 = gzip.decompress(out1.read_bytes()), gzip.decompress(out2.read_bytes())
        self.assertEqual(raw1, raw2)
        self.assertEqual(hashlib.sha256(raw1).hexdigest(), hashlib.sha256(raw2).hexdigest())
        data = json.loads(raw1)
        self.assertEqual(data["format"], 2)
        self.assertEqual(data["_source"]["sha256"], hashlib.sha256(src.read_bytes()).hexdigest())
        self.assertEqual(data["_source"]["commit"], "abc")
        self.assertIn("Tests column is stored once", data["_changes"])
        self.assertEqual(tvtms.load_tvtms(out1).rows, self.rows)                   # absent + tests survive
        self.assertEqual(tvtms.load_tvtms(src).rows, self.rows)
        plain = tvtms.write_compact(src, d / "c.json")
        self.assertEqual(json.loads(plain.read_text(encoding="utf-8"))["rows"], data["rows"])
        # A format-1 compact (four fields, no tests) still loads.
        old = {"rows": [["H", "Mal.3:19", "Mal.4:1", "R"]], "_source": {}}
        (d / "old.json").write_text(json.dumps(old), encoding="utf-8")
        self.assertEqual(tvtms.load_tvtms(d / "old.json", inventories=False).kjv_to_hebrew("malachi", 4, 1).pairs,
                         [(3, 19)])

    def test_studio_latin_psalms_42_125_135_read_in_greek_column(self):
        # TVTMS's 'Latin' column divides the last verse of these psalms (42:5-6, 125:6-7, 135:26-27); the
        # Clementine prints it undivided, like the 'Greek' column: the stream switches whole chapters.
        tv = tvtms.default()
        cols = tv.stream_report("Studio-Latin")["Studio-Latin"]["chapter_columns"]
        self.assertEqual({k: cols[k] for k in ("Psa 42", "Psa 125", "Psa 135")},
                         {"Psa 42": "Greek", "Psa 125": "Greek", "Psa 135": "Greek"})
        for (c, v), mt in (((42, 5), (43, 5)), ((125, 6), (126, 6)), ((135, 26), (136, 26)), ((42, 1), (43, 1))):
            corr = tv.convert("Studio-Latin", "Hebrew", "psalms", c, v)
            self.assertEqual(corr.pairs, [mt])
            self.assertFalse(corr.partial, corr.describe())                  # whole verse, not an a/b part
            saints = vf.to_saints("latin", "psalms", c, v)
            self.assertEqual([r for s in saints for r in vf.from_saints("hebrew", "psalms", *s)], [mt])
        latin_col = tv.convert("Latin", "Hebrew", "psalms", 42, 5)
        self.assertTrue(latin_col.partial)                                   # what the switch avoids
        for c in (42, 125, 135):
            self.assertEqual(max(vf.inventory("latin")["psalms"][c]), {42: 5, 125: 6, 135: 26}[c])

    def test_crosscheck_and_mapping_opinion_on_vendored(self):
        rep = tvtms.crosscheck_versification(books=["malachi", "daniel", "exodus"], examples=2)
        self.assertEqual(rep["errata_applied"], rep["errata"])
        pw = tvtms.disagreement_counts(rep, "pairwise")
        self.assertNotIn("malachi", pw["hebrew"])
        self.assertNotIn("daniel", pw["hebrew"])
        self.assertGreater(rep["pairwise"]["hebrew"]["exodus"]["compared"], 1000)
        self.assertIn("saints_hebrew", rep["totals"])
        fn = tvtms.mapping_opinion()
        for c, v in ((3, 22), (3, 23), (3, 24)):
            self.assertEqual(fn("hebrew", "malachi", c, v), vf.from_saints("hebrew", "malachi", c, v))
        self.assertIsNone(fn("greek", "malachi", 3, 22))
        self.assertEqual(fn("hebrew", "psalms", 9, 22), [(10, 1)])

    def test_mapping_opinion_declares_whole_greek_verse_scope(self):
        from studio.trilingual import mapping as M
        fn = tvtms.mapping_opinion()
        self.assertEqual(tvtms.OPINION_SCOPE, M.OPINION_SCOPE_GREEK_SOURCE)
        self.assertEqual(getattr(fn, M.OPINION_SCOPE_ATTR), M.OPINION_SCOPE_GREEK_SOURCE)
        self.assertEqual(M.opinion_scope(fn), M.OPINION_SCOPE_GREEK_SOURCE)
        self.assertEqual(M.opinion_scope(lambda *a: None), M.OPINION_SCOPE_VERSE)
        # by_greek_ref: the conversion of one whole Studio Greek verse; fn is its union over a Saints verse's
        # Greek verses (Lev 8:18-21, Num 27:3-5, Gen 47:4-5: shared and unshared Greek verses)
        by = getattr(fn, M.OPINION_BY_GREEK_ATTR)
        self.assertIsNone(by("greek", "leviticus", 8, 18))
        self.assertIsNone(by("hebrew", "sirach", 1, 2))                  # no Hebrew Sirach
        for book, c, vs in (("leviticus", 8, range(17, 23)), ("numbers", 27, range(2, 7)), ("genesis", 47, range(3, 7))):
            for v in vs:
                for lang in ("hebrew", "latin"):
                    parts = [by(lang, book, *g) for g in vf.from_saints("greek", book, c, v)]
                    want = None if any(p is None for p in parts) else sorted({r for p in parts for r in p})
                    self.assertEqual(fn(lang, book, c, v), want, (book, c, v, lang))

    def test_shared_greek_verse_is_not_contested_per_verse(self):
        """Swete's Lev 8:18 is shared by Saints 8:18-19, Num 27:3 by Saints 27:3-4: TVTMS converts the WHOLE Greek
        verse, so its answer for Saints 8:19 / 27:4 is a statement about the span; compared at span level it
        does not contest the unambiguous MT / Latin 8:19 and MT 27:4 (the span provenance is recorded).  Lev
        8:20-21 (via Greek 8:19) stays flagged: TVTMS names MT / Latin 8:19, which the Studio maps to Saints
        8:19, for that span."""
        from studio.trilingual import mapping as M
        fn = tvtms.mapping_opinion()
        cases = {("leviticus", 8, 18): "8:18-19 via Greek 8:18", ("leviticus", 8, 19): "8:18-19 via Greek 8:18",
                 ("numbers", 27, 3): "27:3-4 via Greek 27:3", ("numbers", 27, 4): "27:3-4 via Greek 27:3"}
        verdicts = {}
        for (book, c, v), span in cases.items():
            row = M.saints_row(book, c, v, opinions={"tvtms": fn})
            for lang in ("hebrew", "latin"):
                m = row[lang]
                self.assertNotEqual(m.reason, M.REASON_SOURCES_DISAGREE, (book, c, v, lang, m.notes))
                self.assertEqual(m.refs, tuple(vf.from_saints(lang, book, c, v)))
                self.assertIsNone(m.opinions["tvtms"])               # no verse-level opinion recorded
                sp = m.span_opinions["tvtms"]
                self.assertEqual(sp.label, "Saints " + span)
                self.assertTrue(any("tvtms (span Saints %s)" % span in n for n in m.notes), m.notes)
                verdicts[(book, c, v, lang)] = sp.verdict
                self.assertEqual(m.to_dict()["span_opinions"]["tvtms"]["level"], "span")
        self.assertEqual(verdicts[("leviticus", 8, 19, "hebrew")], M.SPAN_COVERS_PART)
        self.assertEqual(verdicts[("leviticus", 8, 19, "latin")], M.SPAN_COVERS_PART)
        self.assertEqual(verdicts[("numbers", 27, 4, "hebrew")], M.SPAN_COVERS_PART)
        self.assertEqual(verdicts[("numbers", 27, 4, "latin")], M.SPAN_AGREE)     # Latin 27:3 is itself shared
        m = M.saints_row("numbers", 27, 4, opinions={"tvtms": fn})["hebrew"]
        self.assertEqual((m.status, m.reason, m.refs), (STATUS_ALIGNED, M.REASON_ONE_TO_ONE, ((27, 4),)))
        self.assertEqual(dict(m.span_opinions["tvtms"].elsewhere), {(27, 4): ((27, 5),)})
        # visible on the verse: TVTMS names its MT 27:4 only at Saints 27:5, where it is compared (and flagged)
        self.assertIn("tvtms names this verse's hebrew 27:4 at Saints 27:5 only, outside the span (compared there)",
                      m.notes)
        self.assertEqual(M.saints_row("numbers", 27, 5, opinions={"tvtms": fn})["hebrew"].reason,
                         M.REASON_SOURCES_DISAGREE)
        for lang in ("hebrew", "latin"):
            m = M.saints_row("leviticus", 8, 19, opinions={"tvtms": fn})[lang]
            self.assertIn("tvtms names this verse's %s 8:19 at Saints 8:20, 8:21 only, outside the span (compared "
                          "there)" % lang, m.notes)
            # Lev 8:21: its unshared Greek 8:20 is converted to MT / Latin 8:20 (the Studio: 8:21): a verse-level
            # conflict, recorded on the span (already flagged at span level)
            m = M.saints_row("leviticus", 8, 21, opinions={"tvtms": fn})[lang]
            self.assertEqual([u.to_dict() for u in m.span_opinions["tvtms"].unshared],
                             [{"saints": [8, 21], "greek": [8, 20], "opinion": [[8, 20]], "studio": [[8, 21]],
                               "extra": [[8, 20]]}])
            self.assertTrue(any("unshared Greek 8:20 (wholly Saints 8:21)" in n for n in m.notes), m.notes)
        for v in (20, 21):                                   # a genuine span-level disagreement stays flagged
            for lang in ("hebrew", "latin"):
                m = M.saints_row("leviticus", 8, v, opinions={"tvtms": fn})[lang]
                self.assertEqual((m.status, m.reason), (STATUS_UNCERTAIN, M.REASON_SOURCES_DISAGREE))
                sp = m.span_opinions["tvtms"]
                self.assertEqual((sp.verdict, sp.outside), (M.SPAN_DISAGREE, ((8, 19),)))
                self.assertTrue(any("over the span Saints 8:20-21 via Greek 8:19" in n for n in m.notes), m.notes)
        # a chained span (Jer 10:4, 10:5, 10:9 via the shared Greek 10:5 AND 10:9) matches as a union, but TVTMS
        # converts the whole Greek 10:5 to MT / Latin 10:5, which the Studio gives neither of Greek 10:5's own
        # Saints verses (10:9, 10:4): a real disagreement, still flagged on every verse of the span (verifier
        # finding on the round-2 gate; at 0ba6960 all six were flagged at verse level)
        for v in (4, 5, 9):
            for lang in ("hebrew", "latin"):
                m = M.saints_row("jeremiah", 10, v, opinions={"tvtms": fn})[lang]
                self.assertEqual((m.status, m.reason), (STATUS_UNCERTAIN, M.REASON_SOURCES_DISAGREE),
                                 (v, lang, m.notes))
                sp = m.span_opinions["tvtms"]
                self.assertEqual((sp.label, sp.verdict, sp.outside, sp.unplaced),
                                 ("Saints 10:4, 10:5, 10:9 via Greek 10:5, 10:9", M.SPAN_DISAGREE, (), ()))
                self.assertEqual(sp.opinion, sp.studio)                # the union alone would agree
                self.assertEqual([(c.greek, c.targets, c.opinion, c.extra, dict(c.extra_at)) for c in sp.via_conflicts],
                                 [((10, 5), ((10, 9), (10, 4)), ((10, 5),), ((10, 5),), {(10, 5): ((10, 5),)})])
                self.assertTrue(any("converts the shared Greek 10:5 (Saints 10:9, 10:4) to %s 10:5" % lang in n
                                    for n in m.notes), m.notes)
        # a verse with no Greek counterpart (Sir 1:1: the Prologue + 1:1 source verse) gets no opinion
        self.assertIsNone(fn("latin", "sirach", 1, 1))
        m = M.saints_row("sirach", 1, 1, opinions={"tvtms": fn})["latin"]
        self.assertEqual((m.status, m.reason, m.refs), (STATUS_UNCERTAIN, M.REASON_HOLDS_PROLOGUE, ((1, 1),)))
        rep = tvtms.crosscheck_versification(books=["leviticus", "numbers"], examples=50)
        for lang in ("hebrew", "latin"):
            lev = rep["saints"][lang]["leviticus"]
            self.assertGreater(lev["span_level"], 0)
            self.assertNotIn("8:19", [e["saints"] for e in lev["examples"]])
            self.assertIn({"saints": "8:20", "span": "Saints 8:20-21 via Greek 8:19"},
                          [{k: e[k] for k in ("saints", "span")} for e in lev["examples"] if "span" in e])
        self.assertNotIn("27:4", [e["saints"] for e in rep["saints"]["hebrew"]["numbers"]["examples"]])
        self.assertEqual(rep["totals"]["saints_hebrew"]["span_level"],
                         sum(rep["saints"]["hebrew"][b]["span_level"] for b in ("leviticus", "numbers")))
        for lang in ("hebrew", "latin"):
            tot = rep["totals"]["saints_" + lang]
            # in Leviticus and Numbers the vendored TVTMS answers every verse of every span and drops no Greek ref of
            # one (nothing incomplete), and its unshared-Greek conflicts all lie in spans that disagree anyway
            self.assertEqual((tot["span_incomplete"], tot["span_unshared_conflict"]), (0, 0), tot)
            self.assertEqual(tot["compared"], tot["agree"] + tot["disagree"])

    def test_span_refs_dropped_by_the_studio_greek_inventory_are_not_contested(self):
        """MT / Latin Jer 23:7-8 are TVTMS Greek 23:7-8, which the Studio Greek (Swete) holds inside its 23:40, a
        verse shared by Saints 23:7, 23:8, 23:40; Latin Sir 6:1 is TVTMS Greek 6:1, inside Swete's 6:2 (Saints
        5:15, 6:2).  TVTMS's conversion of the Studio Greek drops those Greek refs (the inventory filter), so it
        names the Studio refs at no Saints verse: not comparable, the span 'incomplete', nothing flagged (verifier
        finding on the round-3 gate; Jer 23:40 H / L and Sir 6:2 L were flagged there, Jer 23:7-8 H / L and Sir
        5:15 L also at 0ba6960).  Sir 33:32-33 L, flagged here until round C because TVTMS gave the span no
        counterpart at all, now gets no opinion: that answer was the identity fallback in a test-failed chapter."""
        from studio.trilingual import mapping as M
        fn = tvtms.mapping_opinion()
        rev = getattr(fn, M.OPINION_SOURCE_GREEK_ATTR)
        t = tvtms.default()
        for lang in ("hebrew", "latin"):
            for v in (7, 8):
                self.assertEqual(rev(lang, "jeremiah", 23, v), [(23, v)])
                self.assertEqual(rev(lang, "jeremiah", 23, v),
                                 t.studio_refs(lang, "greek", "jeremiah", 23, v, inventory_filter=False))
                self.assertEqual(t.studio_refs(lang, "greek", "jeremiah", 23, v), [])
                self.assertNotIn(v, vf.inventory("greek")["jeremiah"][23])
        self.assertIsNone(rev("greek", "jeremiah", 23, 7))
        self.assertIsNone(rev("hebrew", "sirach", 6, 1))                 # no Hebrew Sirach
        self.assertEqual(rev("latin", "sirach", 6, 1), [(6, 1)])
        self.assertNotIn(1, vf.inventory("greek")["sirach"][6])
        cases = [("jeremiah", 23, v, lang, "Saints 23:7, 23:8, 23:40 via Greek 23:40",
                  {(23, 7): ((23, 7),), (23, 8): ((23, 8),)}) for v in (7, 8, 40) for lang in ("hebrew", "latin")]
        cases += [("sirach", c, v, "latin", "Saints 5:15, 6:2 via Greek 6:2", {(6, 1): ((6, 1),)})
                  for c, v in ((5, 15), (6, 2))]
        for book, c, v, lang, label, gone in cases:
            m = M.saints_row(book, c, v, opinions={"tvtms": fn})[lang]
            self.assertEqual(m.status, STATUS_ALIGNED, (book, c, v, lang, m.notes))
            self.assertIn(m.reason, (M.REASON_ONE_TO_ONE, M.REASON_WHOLE_VERSES))
            sp = m.span_opinions["tvtms"]
            self.assertEqual((sp.label, sp.verdict, sp.unplaced, sp.outside, sp.via_conflicts, sp.no_answer),
                             (label, M.SPAN_INCOMPLETE, (), (), (), ()))
            self.assertEqual(dict(sp.not_in_studio_stream), gone)
            self.assertFalse(any("at no Saints verse" in n or "placed nowhere" in n for n in m.notes), m.notes)
            self.assertTrue(any("which the Studio Greek stream does not have" in n for n in m.notes), m.notes)
        # Sir 33:32-33 L (via Swete's 30:40, which is Latin 33:32-33): TVTMS has no row for Greek 30:40, and its
        # identity fallback (Greek 30:40 -> standard 30:40, no Latin) lies in a chapter whose rows fail their tests
        # on the Studio Greek, so the opinion gives none (round C, N2); flagged before ('no counterpart at all')
        self.assertEqual(t.opinion_exclusions("Studio-Greek")[("Sir", 30, 40)], "identity_in_test_failed_chapter")
        for v, status, reason in ((32, STATUS_UNCERTAIN, M.REASON_SHARED), (33, STATUS_ALIGNED, M.REASON_WHOLE_VERSES)):
            m = M.saints_row("sirach", 33, v, opinions={"tvtms": fn})["latin"]
            self.assertEqual((m.status, m.reason, m.opinions["tvtms"]), (status, reason, None), m.notes)
            self.assertNotIn("tvtms", m.span_opinions)
        rep = tvtms.crosscheck_versification(books=["jeremiah"], examples=200)
        for lang in ("hebrew", "latin"):
            jer = rep["saints"][lang]["jeremiah"]
            self.assertEqual(jer["span_incomplete"], 3)                   # Saints 23:7, 23:8, 23:40
            self.assertFalse({"23:7", "23:8", "23:40"} & {e["saints"] for e in jer["examples"]})

    def test_covers_part_needs_a_landing_verse_the_studio_does_not_give_the_ref(self):
        """Sir 51:11-12 (Latin, span via the shared Greek 51:12): TVTMS converts Greek 51:12 to Latin 51:16-17 and
        names the Studio's Latin 51:15 only at Saints 51:10 (via Greek 51:11), where the Studio gives it too
        (Latin 51:15 is shared by Saints 51:10 and 51:11).  The comparison at 51:10 agrees, so 'covers_part' would
        leave the difference flagged nowhere: the span disagrees (verifier finding, option A) -- both 51:11 and
        51:12 are mapping_sources_disagree, as at 0ba6960, now with the span named."""
        from studio.trilingual import mapping as M
        fn = tvtms.mapping_opinion()
        by = getattr(fn, M.OPINION_BY_GREEK_ATTR)
        self.assertEqual((by("latin", "sirach", 51, 11), by("latin", "sirach", 51, 12)), ([(51, 15)], [(51, 16), (51, 17)]))
        self.assertEqual(vf.to_saints("latin", "sirach", 51, 15), [(51, 10), (51, 11)])
        for v in (11, 12):
            m = M.saints_row("sirach", 51, v, opinions={"tvtms": fn})["latin"]
            self.assertEqual((m.status, m.reason), (STATUS_UNCERTAIN, M.REASON_SOURCES_DISAGREE), m.notes)
            sp = m.span_opinions["tvtms"]
            self.assertEqual((sp.label, sp.verdict, dict(sp.elsewhere), dict(sp.elsewhere_held)),
                             ("Saints 51:11-12 via Greek 51:12", M.SPAN_DISAGREE, {}, {(51, 15): ((51, 10),)}))
            self.assertTrue(any("over the span Saints 51:11-12 via Greek 51:12" in n for n in m.notes), m.notes)
            self.assertFalse(any("(compared there)" in n for n in m.notes), m.notes)
        m = M.saints_row("sirach", 51, 10, opinions={"tvtms": fn})["latin"]
        self.assertEqual((m.reason, m.opinions["tvtms"]), (M.REASON_SHARED, ((51, 14), (51, 15))))
        # the other covers_part spans keep their verdict: each landing verse lacks the ref in the Studio
        for book, c, v, lang in (("leviticus", 8, 19, "hebrew"), ("numbers", 27, 4, "hebrew"),
                                 ("exodus", 39, 13, "latin"), ("sirach", 41, 19, "latin")):
            sp = M.saints_row(book, c, v, opinions={"tvtms": fn})[lang].span_opinions["tvtms"]
            self.assertEqual((sp.verdict, dict(sp.elsewhere_held)), (M.SPAN_COVERS_PART, {}), (book, c, v, lang))
        # a landing verse inside a span is compared at span level: Latin 41:27 lands at Saints 41:24-25 (a span via
        # Greek 41:22) whose union the Studio gives it too, so no comparison there shows it (not '(compared there)')
        m = M.saints_row("sirach", 41, 23, opinions={"tvtms": fn})["latin"]
        sp = m.span_opinions["tvtms"]
        self.assertEqual((sp.verdict, dict(sp.elsewhere), dict(sp.elsewhere_held)),
                         (M.SPAN_DISAGREE, {}, {(41, 27): ((41, 24), (41, 25))}), m.notes)
        self.assertFalse(any("(compared there)" in n for n in m.notes), m.notes)
        # each landing verse says how the Studio holds the ref: Saints 41:24 itself, 41:25 only through its span
        self.assertEqual(sp.held_how[(41, 27)],
                         ("to Saints 41:24", "to the span Saints 41:24-25 via Greek 41:22, compared as a whole"))
        self.assertTrue(any("gives it too (to Saints 41:24; to the span Saints 41:24-25 via Greek 41:22, compared "
                            "as a whole)" in n for n in m.notes), m.notes)


# ---------------------------------------------------------------------------------------------------
# Sefaria licence labels (most restrictive wins), HebPs opt-in, registry construction
# ---------------------------------------------------------------------------------------------------

def _sefaria_file(d: Path, name: str, **meta) -> Path:
    data = {"language": "he", "text": [["v1", "v2"]], **meta}
    (d / name).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return d / name


class SefariaLicenceRuleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "targums"
        d.mkdir()
        te = "http://toratemetfreeware.com/"
        _sefaria_file(d, "onk_te_march.json", title="Onkelos Genesis", versionTitle="Onkelos Genesis",
                      versionSource=te, license="Public Domain")
        _sefaria_file(d, "onk_te_nov.json", title="Onkelos Genesis", versionTitle="Torat Emet",
                      versionSource=te, license="CC-BY-NC")
        _sefaria_file(d, "onk_taj.json", title="Onkelos Genesis",
                      versionTitle="Targum Onkelos, vocalized according to the Yemenite Taj",
                      versionSource="https://he.wikisource.org/x", license="CC-BY-SA")
        _sefaria_file(d, "tpj.json", title="Targum Jonathan on Genesis", versionTitle="Targum Jonathan on Genesis",
                      versionSource=te, license="Public Domain")
        _sefaria_file(d, "tj_isa.json", title="Targum Jonathan on Isaiah", versionTitle="Mikraot Gedolot",
                      versionSource="https://www.sefaria.org", license="Public Domain")
        _sefaria_file(d, "tg_ps.json", title="Aramaic Targum to Psalms", versionTitle="Mikraot Gedolot",
                      license="Public Domain")
        _sefaria_file(d, "tg_chr.json", title="Targum of I Chronicles", versionTitle="Wikisource",
                      license="Public Domain")
        _sefaria_file(d, "sheni.json", title="Targum Sheni on Esther", versionTitle="Berlin, 1898",
                      license="Public Domain")
        _sefaria_file(d, "neofiti.json", title="Targum Neofiti Genesis", versionTitle="Neofiti 1",
                      license="Public Domain")
        _sefaria_file(d, "manifest_nc.json", title="Targum Jonathan on Joshua", versionTitle="Mikraot Gedolot",
                      license="Public Domain")
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps({"manifest_nc.json": "CC BY-NC 4.0",
                                                             "tj_isa.json": "Public Domain"}), encoding="utf-8")
        cls.dir = d
        cls.recs = {r.edition["file"]: r for r in sefaria.load_dir(d)}

    def test_relabels_and_most_restrictive(self):
        r = self.recs
        march = r["onk_te_march.json"]                      # old 'Public Domain' label, relabelled CC-BY-NC
        self.assertEqual((march.licence, march.distribution), ("CC-BY-NC", "local_only"))
        self.assertEqual(march.licence_decision["known_entry"], "torat-emet-onkelos")
        self.assertEqual([d["licence"] for d in march.licence_decision["labels_seen"]], ["Public Domain", "CC-BY-NC"])
        self.assertIn("torat-emet-onkelos", march.licence_decision["winner"]["source"])
        self.assertEqual(r["onk_te_nov.json"].distribution, "local_only")
        self.assertEqual((r["onk_taj.json"].licence, r["onk_taj.json"].distribution), ("CC-BY-SA", "open"))
        tpj = r["tpj.json"]
        self.assertEqual((tpj.licence, tpj.distribution), ("Public Domain", "open"))
        self.assertEqual(tpj.licence_decision["flags"], ["upstream unclear"])
        self.assertTrue(any("upstream unclear" in n for n in tpj.notes))
        self.assertEqual(r["tj_isa.json"].distribution, "open")
        self.assertEqual(r["tg_ps.json"].distribution, "open")
        self.assertEqual((r["tg_chr.json"].licence, r["tg_chr.json"].distribution), ("CC BY-SA", "open"))
        for f in ("sheni.json", "neofiti.json"):
            self.assertEqual((r[f].licence, r[f].distribution), ("unknown", "local_only"), f)
        nc = r["manifest_nc.json"]                            # the owner's manifest is stricter than the file
        self.assertEqual((nc.licence, nc.distribution), ("CC BY-NC 4.0", "local_only"))
        self.assertEqual(nc.licence_decision["winner"]["source"], "LICENCE_MANIFEST.json")

    def test_editions_stay_separate_and_summary(self):
        ids = [x.id for x in self.recs.values() if x.title.startswith("Onkelos Genesis")]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids), 3)
        summ = sefaria.licence_summary(self.recs.values())
        self.assertEqual((summ["open"], summ["local_only"]), (5, 5))
        self.assertEqual(len(summ["records"]), 10)

    def test_table_can_be_disabled_and_caller_only_tightens(self):
        p = self.dir / "onk_te_march.json"
        plain = sefaria.load_file(p, known=())
        self.assertEqual((plain.licence, plain.distribution), ("Public Domain", "open"))
        loose = sefaria.load_file(self.dir / "onk_te_nov.json", licence="CC0")
        self.assertEqual(loose.distribution, "local_only")               # a caller cannot open NC material
        tight = sefaria.load_file(self.dir / "tj_isa.json", licence="CC BY-NC")
        self.assertEqual(tight.distribution, "local_only")

    def test_licence_rank_and_decide(self):
        rank = sefaria.licence_rank
        self.assertEqual([rank(x) for x in ("Public Domain", "CC0", "CC BY 4.0", "CC-BY-SA", "unknown", "",
                                            "CC-BY-NC", "CC BY-NC-SA 4.0", "All rights reserved")],
                         [0, 0, 1, 2, 3, 3, 4, 4, 5])
        dec = sefaria.decide_licence([{"source": "a", "licence": "CC-BY-SA"}, {"source": "b", "licence": "CC BY-SA"}])
        self.assertEqual(dec["winner"], {"source": "a", "licence": "CC-BY-SA"})       # first of equals
        self.assertEqual(sefaria.decide_licence([])["licence"], "unknown")
        self.assertTrue(sefaria.known_licences())
        self.assertIsNone(sefaria.match_known_licence({"title": "Genesis"}))


def _hebps_dir(root: Path) -> Path:
    return build_ztext(root, "Vulgate_HebPs", {"ot": ps_fixture_slots()},
                       conf_extra="DistributionLicense=Public Domain\nVersion=1.1\n")


class RegistryRound2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(dir=_SANDBOX))
        cls.hebps = _hebps_dir(cls.tmp / "hebps")
        cls.nt = build_ztext(cls.tmp / "nt", "Peshitta", {"nt": nt_fixture_slots()},
                             conf_extra="DistributionLicense=Public Domain\nVersification=KJV\n",
                             empty_testaments=("ot",))
        cls.targums = build_sefaria_dir(cls.tmp / "targums")

    def test_hebps_local_only_by_default(self):
        with mock.patch.dict(os.environ, {"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": ""}):
            rec = sword.load_record(self.hebps)
        self.assertEqual((rec.distribution, rec.tier, rec.licence), ("local_only", 5, "Public Domain"))
        self.assertFalse(rec.licence_decision["owner_opt_in"])
        self.assertIn("Stuttgart", rec.licence_decision["why"])
        self.assertEqual(R.filter_open([rec]), [])
        self.assertEqual(rec.numbering, R.NUMBERING_VULG_STUTTGART)
        self.assertIn("quare Domine", R.lookup_saints(rec, "psalms", 9, 22)["text"])    # still usable locally

    def test_hebps_owner_opt_in(self):
        rec = sword.load_record(self.hebps, accept_crosswire_pd_label=True)
        self.assertEqual((rec.distribution, rec.tier), ("open", R.DEFAULT_VERSION_TIER))
        self.assertEqual(rec.licence_decision["decision"], "owner accepted CrossWire PD label")
        self.assertEqual(rec.licence_decision["how"], "accept_crosswire_pd_label=True")
        self.assertTrue(any("owner accepted CrossWire PD label" in n for n in rec.notes))
        self.assertEqual(rec.metadata()["licence_decision"]["decision"], "owner accepted CrossWire PD label")
        with mock.patch.dict(os.environ, {"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": "1"}):
            env_rec = sword.load_record(self.hebps)
            refused = sword.load_record(self.hebps, accept_crosswire_pd_label=False)   # explicit False wins
        self.assertEqual(env_rec.distribution, "open")
        self.assertEqual(env_rec.licence_decision["how"], "env CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1")
        self.assertEqual(refused.distribution, "local_only")
        # The opt-in never opens a quarantined path.
        q = _hebps_dir(self.tmp / "05_Tier5_Quarantined" / "hebps")
        self.assertEqual(sword.load_record(q, accept_crosswire_pd_label=True).distribution, "local_only")

    def test_from_paths_and_summary(self):
        with mock.patch.dict(os.environ, {"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": ""}):     # no owner opt-in
            reg = R.VersionRegistry.from_paths(hebps_zip=self.hebps, peshitta_zip=self.nt, targum_dir=self.targums)
        self.assertEqual(reg.inputs["hebps_zip"]["records"], ["sword-vulgate-hebps"])
        self.assertEqual(reg.inputs["peshitta_zip"]["records"], ["sword-peshitta-nt"])
        self.assertEqual(reg.inputs["tvtms_path"]["status"], "not_given")
        self.assertEqual(len(reg.inputs["targum_dir"]["records"]), 6)
        all_ids = {r["id"] for r in reg.records_summary(open_only=False)}
        open_ids = {r["id"] for r in reg.records_summary()}
        self.assertIn("sword-vulgate-hebps", all_ids)
        self.assertNotIn("sword-vulgate-hebps", open_ids)                 # local_only by default
        self.assertIn("sword-peshitta-nt", open_ids)
        pesh = next(r for r in reg.records_summary() if r["id"] == "sword-peshitta-nt")
        for k in ("id", "title", "language", "numbering", "licence", "distribution", "verse_count",
                  "stored_slots", "stored_slot_books", "stored_slot_chapters"):
            self.assertIn(k, pesh)
        self.assertEqual((pesh["stored_slots"], pesh["stored_slot_books"], pesh["licence"]), (4, 3, "Public Domain"))
        self.assertEqual(R.lookup_saints(reg.get("sword-peshitta-nt"), "genesis", 1, 1)["status"], STATUS_MISSING_DATA)
        targum = next(r for r in reg.records_summary(open_only=False) if r["id"].startswith("sefaria-"))
        self.assertIsNone(targum["stored_slots"])
        opened = R.VersionRegistry.from_paths(hebps_zip=self.hebps, accept_crosswire_pd_label=True)
        self.assertEqual([r["id"] for r in opened.records_summary()], ["sword-vulgate-hebps"])
        with self.assertRaises(FileNotFoundError):
            R.VersionRegistry.from_paths(targum_dir=self.tmp / "absent")
        soft = R.VersionRegistry.from_paths(targum_dir=self.tmp / "absent", strict=False)
        self.assertEqual(soft.inputs["targum_dir"]["status"], "error")
        self.assertEqual(len(soft), 0)

    def test_from_env_and_tvtms_path(self):
        txt = self.tmp / "TVTMS.txt"
        txt.write_text(TVTMS_SNIPPET2, encoding="utf-8")
        env = {"CTS_TRILINGUAL_HEBPS_ZIP": str(self.hebps), "CTS_TRILINGUAL_HEBPS_ACCEPT_PD": "1",
               "CTS_TRILINGUAL_TVTMS": str(txt)}
        try:
            reg = R.VersionRegistry.from_env(env)
            self.assertEqual(reg.get("sword-vulgate-hebps").distribution, "open")
            self.assertEqual(reg.inputs["peshitta_zip"]["status"], "not_given")
            self.assertEqual(reg.inputs["tvtms_path"]["form"], "original")
            self.assertEqual(R.tvtms_source(), str(txt))
            self.assertIs(R._tvtms(), reg.tvtms)
            self.assertEqual(R.VersionRegistry.from_env({}).inputs["hebps_zip"]["status"], "not_given")
        finally:
            R.use_tvtms(None)
        self.assertEqual(R.tvtms_source(), "vendored")
        self.assertEqual(len(R.VersionRegistry.from_env({})), 0)


# ---------------------------------------------------------------------------------------------------
# Final rights gate (Codex final QA): exact edition identities, manifest digests, the manifest chain,
# rights independent of numbering profiles, portable provenance, stale export files
# ---------------------------------------------------------------------------------------------------

def _write_json(p: Path, data) -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return p


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _rights(rec):
    """What decides publication, and nothing that depends on how the record was reached."""
    dec = rec.licence_decision
    return {"licence": rec.licence, "distribution": rec.distribution, "tier": rec.tier,
            "reasons": sorted(dec.get("local_only_reasons", [])),
            "labels": [(d["source"], d["licence"], d.get("evidence")) for d in dec.get("labels_seen", [])]}


def _same_record_view(rec):
    """A record's rights and provenance as serialised (canonical JSON), to compare entry points."""
    return _canonical_json(json.dumps({"id": rec.id, "source_path": rec.source_path, "source_label": rec.source_label,
                                       "relative_path": rec.edition.get("relative_path"),
                                       "provenance": rec.edition.get("provenance"),
                                       "licence_decision": rec.licence_decision, **_rights(rec)}))


class RightsIdentityTests(unittest.TestCase):
    """A known-licence rule opens a file only on an exact edition identity (title AND versionTitle AND
    versionSource, compared after NFC / whitespace / case folding).  Patterns only restrict.  Merged or
    unverified versions stay local_only, through the single-file and the directory loaders alike."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "targums"
        self.d.mkdir()

    def both(self, p: Path):
        one = sefaria.load_file(p)
        many = {r.edition["file"]: r for r in sefaria.load_dir(self.d)}
        self.assertEqual(_same_record_view(one), _same_record_view(many[p.name]))
        return one, many[p.name]

    def test_unlabelled_merged_targum_jonathan_on_genesis(self):
        p = _sefaria_file(self.d, "tj_gen_merged.json", title="Targum Jonathan on Genesis", versionTitle="merged",
                          versions=[["Targum Jonathan on Genesis", "he"]])
        for rec in self.both(p):
            self.assertEqual((rec.licence, rec.distribution), ("unknown", "local_only"))
            dec = rec.licence_decision
            self.assertEqual(sorted(dec["local_only_reasons"]), sorted([R.RIGHTS_MERGED, R.RIGHTS_UNVERIFIED]))
            self.assertIsNone(dec["known_identity_entry"])
            self.assertEqual(dec["evidence_labels"], 0)
            self.assertTrue(dec["winner"]["source"].startswith("no licence evidence"))
            self.assertEqual(R.filter_open([rec]), [])
        # A merged export stays local_only even when it carries an open label of its own.
        q = _sefaria_file(self.d, "onk_merged_pd.json", title="Onkelos Genesis", versionTitle="merged",
                          license="Public Domain", versions=[["Torat Emet", "he"]])
        rec = sefaria.load_file(q)
        self.assertEqual((rec.licence, rec.distribution), ("Public Domain", "local_only"))
        self.assertEqual(rec.licence_decision["local_only_reasons"], [R.RIGHTS_MERGED])

    def test_unverified_modern_transcription_of_isaiah(self):
        p = _sefaria_file(self.d, "tj_isa_unverified.json", title="Targum Jonathan on Isaiah",
                          versionTitle="Unverified Modern Transcription",
                          versionSource="https://example.invalid/unrelated")
        for rec in self.both(p):
            self.assertEqual((rec.licence, rec.distribution), ("unknown", "local_only"))
            dec = rec.licence_decision
            self.assertEqual(dec["local_only_reasons"], [R.RIGHTS_UNVERIFIED])
            self.assertIsNone(dec["known_identity_entry"])
            self.assertEqual(dec["known_restriction_entries"], [])
            self.assertEqual([d["evidence"] for d in dec["labels_seen"]], [False])     # the sentinel only
            self.assertTrue(any("unverified_edition" in n for n in rec.notes))
            self.assertEqual(R.filter_open([rec]), [])

    def test_exact_identity_is_evidence_and_nothing_less(self):
        ident = {"title": "Targum Jonathan on Isaiah", "versionTitle": "Mikraot Gedolot",
                 "versionSource": "https://www.sefaria.org"}
        exact = sefaria.load_file(_sefaria_file(self.d, "exact.json", **ident))
        self.assertEqual((exact.licence, exact.distribution), ("Public Domain", "open"))
        self.assertEqual(exact.licence_decision["known_identity_entry"], "targum-jonathan-prophets")
        self.assertNotIn("local_only_reasons", exact.licence_decision)
        spaced = dict(ident, title="  targum  jonathan on ISAIAH ", versionSource="https://www.sefaria.org ")
        self.assertEqual(sefaria.load_file(_sefaria_file(self.d, "spaced.json", **spaced)).distribution, "open")
        for name, change in (("other_source.json", {"versionSource": "https://www.sefaria.org/x"}),
                             ("no_source.json", {"versionSource": ""}),
                             ("other_version.json", {"versionTitle": "Mikraot Gedolot (edited)"}),
                             ("other_book.json", {"title": "Targum Jonathan on Genesis"})):
            rec = sefaria.load_file(_sefaria_file(self.d, name, **dict(ident, **change)))
            self.assertEqual((rec.licence, rec.distribution), ("unknown", "local_only"), name)
            self.assertEqual(rec.licence_decision["local_only_reasons"], [R.RIGHTS_UNVERIFIED], name)
        self.assertIsNone(sefaria.match_known_identity({"title": ident["title"], "versionTitle": ident["versionTitle"]}))
        self.assertEqual(sefaria.match_known_identity(ident)["id"], "targum-jonathan-prophets")
        self.assertEqual(sefaria.match_known_licence(ident), sefaria.match_known_identity(ident))
        self.assertIsNone(sefaria.match_known_licence(dict(ident, versionTitle="Unverified Modern Transcription")))

    def test_patterns_only_restrict(self):
        taj_vt = "Targum Onkelos, vocalized according to the Yemenite Taj"
        copy = sefaria.load_file(_sefaria_file(self.d, "taj_copy.json", title="Onkelos Exodus", versionTitle=taj_vt,
                                               versionSource="https://example.invalid/copy"))
        self.assertEqual((copy.licence, copy.distribution), ("unknown", "local_only"))
        self.assertEqual(copy.licence_decision["known_restriction_entries"], ["taj-onkelos"])
        self.assertIsNone(copy.licence_decision["known_identity_entry"])
        self.assertEqual(copy.licence_decision["local_only_reasons"], [R.RIGHTS_UNVERIFIED])
        # The caller's licence= can make a record stricter, never open an unverified one.
        loose = sefaria.load_file(_sefaria_file(self.d, "loose.json", title="Targum Jonathan on Isaiah",
                                                versionTitle="Unverified Modern Transcription"), licence="CC0")
        self.assertEqual(loose.distribution, "local_only")
        self.assertIn(R.RIGHTS_UNVERIFIED, loose.licence_decision["local_only_reasons"])


class ManifestDigestTests(unittest.TestCase):
    """Digest rule: a manifest row that pins a sha256 applies only to a file with that sha256, whether the
    folder or the single file is imported.  Fixture: two nested files share the name 'Mikraot Gedolot.json'
    and carry no licence of their own; the root manifest keeps one row with an open licence."""

    def build(self, row_path, row_sha):
        root = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "owner"
        a = _write_json(root / "Ruth" / "Hebrew" / "Mikraot Gedolot.json",
                        {"title": "Aramaic Targum to Ruth", "language": "he", "versionTitle": "Copy A",
                         "text": [["ruth-a 1:1"]]})
        b = _write_json(root / "Esther" / "Hebrew" / "Mikraot Gedolot.json",
                        {"title": "Aramaic Targum to Esther", "language": "he", "versionTitle": "Copy B",
                         "text": [["esther-b 1:1"]]})
        sha = {"a": _sha(a), "b": _sha(b), "other": "0" * 64}[row_sha]
        _write_json(root / "LICENCE_MANIFEST.json",
                    {"kept": [{"path": row_path, "licence": "Public Domain", "sha256": sha}], "excluded": []})
        return root, a, b

    def entry_points(self, root, f):
        """The record of ``f`` from load_path(folder), load_path(file) and load_report(folder)."""
        rel = f.relative_to(root).as_posix()
        from_dir = {r.edition["relative_path"]: r for r in sefaria.load_path(root)}[rel]
        from_file = sefaria.load_path(f)[0]
        self.assertEqual(_same_record_view(from_dir), _same_record_view(from_file))
        return from_dir, from_file

    def test_shared_name_and_contradicting_sha_stay_local_only(self):
        root, a, b = self.build("Mikraot Gedolot.json", "other")
        for f in (a, b):
            for rec in self.entry_points(root, f):
                self.assertEqual((rec.licence, rec.distribution), ("unknown", "local_only"), f)
                reasons = rec.licence_decision["local_only_reasons"]
                self.assertIn(R.RIGHTS_NOT_KEPT, reasons)
                self.assertIn(R.RIGHTS_UNVERIFIED, reasons)
                self.assertIsNone(rec.edition["provenance"]["manifest_row"])
                # The row's Public Domain is a restriction-only label here (it may name this file).
                self.assertEqual([d["evidence"] for d in rec.licence_decision["labels_seen"]
                                  if d["licence"] == "Public Domain"], [False])
        rep = sefaria.load_report(root)
        self.assertEqual(rep.matches, [])
        self.assertIn("ambiguous", rep.unmatched_rows[0]["reason"])
        self.assertFalse(rep.coverage()["complete"])

    def test_unique_path_with_contradicting_sha(self):
        root, a, b = self.build("Ruth\\Hebrew\\Mikraot Gedolot.json", "other")
        for rec in self.entry_points(root, a):
            self.assertEqual((rec.licence, rec.distribution), ("unknown", "local_only"))
            self.assertIn(R.RIGHTS_DIGEST_MISMATCH, rec.licence_decision["local_only_reasons"])
            prov = rec.edition["provenance"]
            self.assertIsNone(prov["manifest_row"])
            self.assertFalse(prov["sha256_matches_manifest"])
            mm = prov["manifest_digest_mismatch"]
            self.assertEqual(len(mm), 1)
            self.assertEqual((mm[0]["manifest"], mm[0]["row"], mm[0]["expected_sha256"], mm[0]["actual_sha256"]),
                             ("LICENCE_MANIFEST.json", 0, "0" * 64, _sha(a)))
            self.assertEqual(mm[0]["path_value"], "Ruth\\Hebrew\\Mikraot Gedolot.json")
        for rec in self.entry_points(root, b):        # the row names Ruth only: no digest claim on Esther
            self.assertEqual(rec.distribution, "local_only")
            self.assertNotIn(R.RIGHTS_DIGEST_MISMATCH, rec.licence_decision["local_only_reasons"])
            self.assertNotIn("manifest_digest_mismatch", rec.edition["provenance"])
        rep = sefaria.load_report(root)
        self.assertIn("manifest_digest_mismatch", rep.unmatched_rows[0]["reason"])

    def test_matching_sha_names_the_file(self):
        root, a, b = self.build("Mikraot Gedolot.json", "b")          # shared name, but the digest is B's
        rb = self.entry_points(root, b)
        for rec in rb:
            self.assertEqual((rec.licence, rec.distribution), ("Public Domain", "open"))
            self.assertEqual(rec.edition["provenance"]["matched_by"], "sha256")
            self.assertTrue(rec.edition["provenance"]["sha256_matches_manifest"])
        for rec in self.entry_points(root, a):
            self.assertEqual(rec.distribution, "local_only")
            self.assertIn(R.RIGHTS_NOT_KEPT, rec.licence_decision["local_only_reasons"])
        cov = sefaria.load_report(root).coverage()
        self.assertEqual((cov["kept_rows_matched"], cov["records_without_kept_row"], cov["complete"]),
                         (1, ["Ruth/Hebrew/Mikraot Gedolot.json"], False))          # Ruth is not kept


class SefariaManifestChainTests(unittest.TestCase):
    """Every licence manifest above a file applies, from every entry point (parent folder, child folder,
    single file), with identical provenance; each manifest's rows are relative to its own folder."""

    @classmethod
    def setUpClass(cls):
        root = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "Owner Targums"
        cls.root = root
        cls.child = root / "Prophets"
        cls.x = _write_json(cls.child / "Hebrew" / "x.json",          # own label Public Domain
                            {"title": "Targum Jonathan on Joshua", "language": "he", "versionTitle": "X edition",
                             "license": "Public Domain", "text": [["x 1:1"]]})
        cls.y = _write_json(cls.child / "Hebrew" / "y.json",          # own label PD; left out by the child manifest
                            {"title": "Targum Jonathan on Judges", "language": "he", "versionTitle": "Y edition",
                             "license": "Public Domain", "text": [["y 1:1"]]})
        cls.z = _write_json(cls.child / "Hebrew" / "z.json",          # own label PD; listed nowhere
                            {"title": "Targum Jonathan on Ruth", "language": "he", "versionTitle": "Z edition",
                             "license": "Public Domain", "text": [["z 1:1"]]})
        # The ancestor: rows for files below it, no kept list; x is CC-BY-NC there.
        _write_json(root / "LICENCE_MANIFEST.json",
                    {"files": [{"path": "Prophets/Hebrew/x.json", "licence": "CC-BY-NC"}]})
        # The child's own manifest: rows relative to its folder; y left out.
        _write_json(cls.child / "LICENCE_MANIFEST.json",
                    {"excluded": [{"path": "Hebrew/y.json", "licence": "CC-BY-NC", "reason": "NonCommercial"}]})

    def three(self, f: Path):
        rel = f.relative_to(self.root).as_posix()
        recs = [{r.edition["relative_path"]: r for r in sefaria.load_path(self.root)}[rel],
                {r.edition["relative_path"]: r for r in sefaria.load_path(self.child)}[rel],
                sefaria.load_path(f)[0]]
        views = [_same_record_view(r) for r in recs]
        self.assertEqual(views[0], views[1], rel)
        self.assertEqual(views[0], views[2], rel)
        return recs

    def test_ancestor_kept_row_is_stricter_than_the_file(self):
        for rec in self.three(self.x):
            self.assertEqual((rec.licence, rec.distribution), ("CC-BY-NC", "local_only"))
            self.assertEqual(rec.licence_decision["local_only_reasons"], [R.RIGHTS_LICENCE])
            prov = rec.edition["provenance"]
            self.assertEqual(prov["relative_path"], "Prophets/Hebrew/x.json")
            self.assertEqual(prov["directory"], "Owner Targums")
            self.assertEqual((prov["manifest"], prov["manifest_row"]), ("LICENCE_MANIFEST.json", 0))
            self.assertEqual([m["manifest"] for m in prov["manifests"]],
                             ["LICENCE_MANIFEST.json", "Prophets/LICENCE_MANIFEST.json"])
            self.assertEqual(rec.source_path, "Prophets/Hebrew/x.json")
            self.assertEqual(rec.source_label, "Owner Targums/Prophets/Hebrew/x.json")

    def test_child_manifest_left_out_row(self):
        for rec in self.three(self.y):
            self.assertEqual(rec.distribution, "local_only")
            self.assertIn(R.RIGHTS_LEFT_OUT, rec.licence_decision["local_only_reasons"])
            child = rec.edition["provenance"]["manifests"][1]
            self.assertEqual((child["manifest"], child["relative_path"], child["decision"]),
                             ("Prophets/LICENCE_MANIFEST.json", "Hebrew/y.json", "left out"))

    def test_file_listed_nowhere_keeps_its_own_label(self):
        for rec in self.three(self.z):
            self.assertEqual((rec.licence, rec.distribution), ("Public Domain", "open"))

    def test_child_import_report_is_scoped(self):
        rep = sefaria.load_report(self.child)
        self.assertEqual(rep.directory, "Prophets")
        self.assertIn("Owner Targums", rep.evidence_root)
        self.assertEqual(sorted(r.edition["relative_path"] for r in rep.records),
                         ["Prophets/Hebrew/x.json", "Prophets/Hebrew/y.json", "Prophets/Hebrew/z.json"])
        self.assertEqual([m["file"] for m in rep.manifests],
                         ["LICENCE_MANIFEST.json", "Prophets/LICENCE_MANIFEST.json"])
        self.assertEqual(rep.unmatched_rows, [])

    def test_nested_empty_kept_list_keeps_nothing_below_it(self):
        d = build_owner_targum_dir(Path(tempfile.mkdtemp(dir=_SANDBOX)) / "04_Tier4_Aramaic_Targums_Open")
        onk = d / "Tanakh" / "Targum" / "Onkelos"
        _write_json(onk / "LICENCE_MANIFEST.json", {"kept": []})
        taj = next(onk.rglob("*Yemenite Taj.json"))
        recs = [next(r for r in sefaria.load_path(d) if "Taj" in r.edition["relative_path"]),
                next(r for r in sefaria.load_path(onk) if "Taj" in r.edition["relative_path"]),
                sefaria.load_path(taj)[0]]
        for rec in recs:
            self.assertEqual(rec.distribution, "local_only")
            self.assertIn(R.RIGHTS_NOT_KEPT, rec.licence_decision["local_only_reasons"])
        self.assertEqual(len({_same_record_view(r) for r in recs}), 1)
        isa = next(r for r in sefaria.load_path(d) if "Isaiah" in r.edition["relative_path"])
        self.assertEqual(isa.distribution, "open")                       # not below that manifest

    def test_evidence_stops_at_the_root_marker(self):
        outer = Path(tempfile.mkdtemp(dir=_SANDBOX))
        _write_json(outer / "LICENCE_MANIFEST.json", {"kept": []})       # above the marker: ignored
        inner = outer / "project"
        (inner / R.ROOT_MARKER).parent.mkdir(parents=True)
        (inner / R.ROOT_MARKER).write_text("", encoding="utf-8")
        f = _write_json(inner / "t" / "a.json", {"title": "Targum Jonathan on Joshua", "language": "he",
                                                 "versionTitle": "A", "license": "Public Domain", "text": [["a"]]})
        self.assertEqual(sefaria.manifest_chain(f.parent), [])
        rec = sefaria.load_path(f)[0]
        self.assertEqual(rec.distribution, "open")
        self.assertEqual((rec.source_path, rec.source_label), ("t/a.json", "project/t/a.json"))
        self.assertEqual(sefaria.load_path(inner / "t")[0].source_path, "t/a.json")     # same from the folder


class RightsIndependentOfProfileTests(unittest.TestCase):
    """Rights do not depend on numbering profiles: every loader, with ``apply_profile=False``, decides the
    licence, tier and distribution exactly as with its profile; the Weber-Gryson Psalter stays local_only."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(dir=_SANDBOX))
        cls.hebps = _hebps_dir(cls.tmp / "hebps")
        cls.hebps_zip = zip_dir(cls.hebps, cls.tmp / "hebps_synthetic.zip")      # not the pinned CrossWire ZIP
        cls.nt = build_ztext(cls.tmp / "nt", "Peshitta", {"nt": nt_fixture_slots()},
                             conf_extra="DistributionLicense=Public Domain\nVersification=KJV\n",
                             empty_testaments=("ot",))
        cls.targums = build_sefaria_dir(cls.tmp / "targums")
        cls.tf = build_tf(cls.tmp / "tf")
        cls.tsv_open = cls.tmp / "open.tsv"
        cls.tsv_open.write_text("#licence: CC0\n#numbering: KJV\nJohn 1:1\twords\n", encoding="utf-8")
        cls.tsv_nc = cls.tmp / "nc.tsv"
        cls.tsv_nc.write_text("#licence: CC BY-NC 4.0\n#numbering: KJV\nJohn 1:1\twords\n", encoding="utf-8")

    def test_sword_hebps_stays_local_only(self):
        with mock.patch.dict(os.environ, {"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": ""}):
            for src in (self.hebps, self.hebps_zip):            # force: a synthetic ZIP of a pinned module
                on = sword.load_record(src, force=True)
                off = sword.load_record(src, apply_profile=False, force=True)
                self.assertEqual(_rights(off), _rights(on), src.name)
                self.assertEqual((off.distribution, off.tier, off.licence), ("local_only", 5, "Public Domain"))
                self.assertIn(R.RIGHTS_RESTRICTED_TEXT, off.licence_decision["local_only_reasons"])
                self.assertFalse(off.licence_decision["profile_applied"])
                self.assertEqual(off.licence_decision["module_identity"], "vulgate_hebps")
                self.assertEqual(R.filter_open([off]), [])
                self.assertNotEqual(off.numbering, R.NUMBERING_VULG_STUTTGART)       # the profile is off
                via_registry = R.load_version(src, apply_profile=False, force=True)
                self.assertEqual(_rights(via_registry), _rights(on))
                # A caller profile cannot lift the restriction either.
                self.assertEqual(sword.load_record(src, profile={"numbering": "KJV"}, force=True).distribution,
                                 "local_only")
        # The owner's explicit opt-in decides the same way with or without the profile.
        self.assertEqual(_rights(sword.load_record(self.hebps, apply_profile=False, accept_crosswire_pd_label=True)),
                         _rights(sword.load_record(self.hebps, accept_crosswire_pd_label=True)))

    def test_sword_peshitta_same_rights(self):
        on, off = sword.load_record(self.nt), sword.load_record(self.nt, apply_profile=False)
        self.assertEqual(_rights(off), _rights(on))
        self.assertEqual(off.distribution, "open")

    def test_sefaria_same_rights(self):
        on = {r.edition["file"]: r for r in sefaria.load_dir(self.targums)}
        off = {r.edition["file"]: r for r in sefaria.load_dir(self.targums, apply_profile=False)}
        self.assertEqual(sorted(on), sorted(off))
        for name in on:
            self.assertEqual(_rights(off[name]), _rights(on[name]), name)
            self.assertEqual(off[name].numbering, R.NUMBERING_UNKNOWN)
            self.assertFalse(off[name].licence_decision["profile_applied"])
        one = sefaria.load_path(self.targums / "onkelos_exod_te.json", apply_profile=False)[0]
        self.assertEqual(_rights(one), _rights(on["onkelos_exod_te.json"]))
        self.assertEqual(sorted(_rights(r)["distribution"] for r in R.load_versions(self.targums, apply_profile=False)),
                         sorted(_rights(r)["distribution"] for r in on.values()))

    def test_tsv_and_textfabric_same_rights(self):
        for p in (self.tsv_open, self.tsv_nc):
            on, off = tsv.load_record(p), tsv.load_record(p, apply_profile=False)
            self.assertEqual(_rights(off), _rights(on), p.name)
            self.assertEqual(off.numbering, R.NUMBERING_UNKNOWN)
        self.assertEqual(tsv.load_record(self.tsv_open, apply_profile=False).distribution, "open")
        self.assertEqual(tsv.load_record(self.tsv_nc, apply_profile=False).distribution, "local_only")
        on, off = textfabric.load_record(self.tf, licence="CC0"), textfabric.load_record(self.tf, licence="CC0",
                                                                                         apply_profile=False)
        self.assertEqual(_rights(off), _rights(on))
        self.assertEqual(off.distribution, "local_only")
        self.assertIn(R.RIGHTS_ALWAYS_LOCAL, off.licence_decision["local_only_reasons"])


_ABS_PATH_PATTERNS = (
    ("Windows drive path", re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/]")),
    ("Windows UNC path", re.compile(r"(?:^|(?<=[\s\"'(=,;]))\\\\[A-Za-z0-9._$-]+\\")),
    ("POSIX absolute path", re.compile(r"(?<![\w.<>-])/(?:home|Users|tmp|var|private|root|mnt|media|opt|srv|"
                                       r"Volumes|etc|usr|data|workspace)/")),
    ("home-relative path", re.compile(r"(?<![\w.])~[\\/]")),
)


def _strings(obj):
    """Every string in a JSON-able object (dict keys included); a str is itself."""
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield str(k)
            yield from _strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _strings(v)
    elif obj is not None and not isinstance(obj, (int, float, bool)):
        yield str(obj)


def _absolute_path_hits(obj):
    """Every absolute local path (POSIX or Windows forms, or this test run's sandbox) in the strings of a
    serialised object: checked on the decoded strings, so JSON escaping cannot hide or fake a match."""
    sandbox = {str(_SANDBOX), Path(_SANDBOX).as_posix(), os.path.realpath(_SANDBOX)}
    hits = []
    for text in _strings(obj):
        hits += [(name, m.group(0)) for name, rx in _ABS_PATH_PATTERNS for m in rx.finditer(text)]
        hits += [("sandbox path", sp) for sp in sandbox if sp and sp in text]
    return hits


class PortableProvenanceTests(unittest.TestCase):
    """No absolute local path in anything serialised: record to_dict / metadata / summary, the Sefaria
    LoadReport, the registry's inputs summary, error texts and the files an export writes."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(dir=_SANDBOX))
        cls.hebps = _hebps_dir(cls.tmp / "hebps")
        cls.nt = build_ztext(cls.tmp / "nt", "Peshitta", {"nt": nt_fixture_slots()},
                             conf_extra="DistributionLicense=Public Domain\nVersification=KJV\n",
                             empty_testaments=("ot",))
        cls.nt_zip = zip_dir(cls.nt, cls.tmp / "Peshitta.zip")          # fails the pinned SHA-256 unless forced
        cls.owner = build_owner_targum_dir(cls.tmp / "04_Tier4_Aramaic_Targums_Open")   # a C:\Users\... row
        cls.flat = build_sefaria_dir(cls.tmp / "targums")
        cls.tsv = cls.tmp / "v.tsv"
        cls.tsv.write_text("#licence: CC0\n#numbering: KJV\nJohn 1:1\twords\n", encoding="utf-8")
        cls.tf = build_tf(cls.tmp / "tf")
        with mock.patch.dict(os.environ, {"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": ""}):
            cls.recs = (R.load_versions(cls.hebps) + R.load_versions(cls.nt_zip, force=True) + R.load_versions(cls.owner)
                        + R.load_versions(cls.flat) + R.load_versions(cls.tsv) + R.load_versions(cls.tf)
                        + [sefaria.load_file(next(cls.owner.rglob("Torat Emet.json")))])

    def assertNoAbsolutePath(self, obj, what):
        """``obj``: a JSON-able object, or JSON text (decoded first)."""
        if isinstance(obj, str):
            obj = json.loads(obj)
        self.assertEqual(_absolute_path_hits(obj), [], what)

    def test_the_scanner_finds_each_form(self):
        for bad in ("C:\\Users\\me\\x.json", "c:/data/x.json", "\\\\server\\share\\x.json", "/home/me/x.json",
                    "/Users/me/x.json", "/tmp/x/y.json", "~/x.json", str(Path(_SANDBOX) / "x.json"),
                    "read (C:\\Users\\me\\x.json)", "see \\\\nas\\owner\\x.json"):
            self.assertTrue(_absolute_path_hits({"p": [bad]}), bad)
            self.assertTrue(_absolute_path_hits({bad: 1}), bad)
        for fine in ("https://www.sefaria.org/x", "Tanakh/Targum/x.json", "<path>/x.json", "Mal.4:4",
                     "04_Tier4_Aramaic_Targums_Open/Tanakh/x.json", "cts/tmpab12/x.json",
                     "Tanakh\\Targum\\x.json", ".\\Tanakh\\\\targum\\x.json"):
            self.assertEqual(_absolute_path_hits({"p": fine}), [], fine)

    def test_records(self):
        self.assertEqual(len({r.kind for r in self.recs}), 4)
        for r in self.recs:
            for what, obj in (("to_dict", r.to_dict()), ("metadata", r.metadata()), ("summary", r.summary())):
                self.assertNoAbsolutePath(json.loads(json.dumps(obj, default=str)), (r.id, what))
            self.assertFalse(os.path.isabs(r.source_path), r.id)
            self.assertNotIn("\\", r.source_path)
            self.assertTrue(r.source_label, r.id)
            self.assertTrue(Path(R.local_path_of(r)).exists(), r.id)                # runtime only

    def test_load_report(self):
        for d in (self.owner, self.flat, self.owner / "Tanakh"):
            rep = sefaria.load_report(d)
            self.assertNoAbsolutePath(json.loads(json.dumps(rep.to_dict(), default=str)), d.name)
            self.assertFalse(os.path.isabs(rep.directory))

    def test_manifest_rows_with_absolute_paths(self):
        """Unmatched rows, rows left out and rows without a licence that hold absolute Windows / UNC / POSIX
        paths (in path fields and in free text) are reported without them."""
        d = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "owner"
        _write_json(d / "a" / "x.json", {"title": "Targum Jonathan on Joshua", "language": "he", "versionTitle": "X",
                                         "license": "Public Domain", "text": [["x"]]})
        _write_json(d / "LICENCE_MANIFEST.json", {
            "kept": [{"path": "a/x.json", "licence": "Public Domain"},
                     {"local_path": "C:\\Users\\someone\\Corpora\\owner\\gone.json", "licence": "Public Domain",
                      "note": "copied from C:\\Users\\someone\\Downloads"},
                     {"dest": "/home/someone/corpora/owner/no_licence.json"}],
            "excluded": [{"relative_path": "D:\\Data\\owner\\b.json", "abs": "\\\\nas\\share\\owner\\b.json",
                          "license": "CC-BY-NC"}]})
        rep = sefaria.load_report(d)
        self.assertEqual(len(rep.unmatched_rows), 3)
        self.assertTrue(rep.manifest.problems)                                   # the row without a licence
        self.assertNoAbsolutePath(json.loads(json.dumps(rep.to_dict(), default=str)), "load report")
        for r in rep.records:
            self.assertNoAbsolutePath(json.loads(json.dumps(r.to_dict(), default=str)), r.id)
            self.assertNotIn("someone", json.dumps(r.to_dict(), ensure_ascii=False))

    def test_registry_inputs_summary_and_errors(self):
        with mock.patch.dict(os.environ, {"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": ""}):
            reg = R.VersionRegistry.from_paths(hebps_zip=self.hebps, peshitta_zip=self.nt, targum_dir=self.owner,
                                               strict=False)
        summ = reg.inputs_summary(open_only=False)
        self.assertNoAbsolutePath(json.loads(json.dumps(summ, default=str)), "inputs_summary")
        self.assertNoAbsolutePath(json.loads(json.dumps(reg.records_summary(open_only=False), default=str)),
                                  "records_summary")
        self.assertEqual(summ["targum_dir"]["label"], "%s/%s" % (self.tmp.name, self.owner.name))
        self.assertEqual({k: v["status"] for k, v in summ.items()},
                         {"hebps_zip": "loaded", "peshitta_zip": "loaded", "targum_dir": "loaded",
                          "tvtms_path": "not_given"})
        soft = R.VersionRegistry.from_paths(targum_dir=self.tmp / "absent", peshitta_zip=self.nt_zip, strict=False)
        errs = soft.inputs_summary()
        self.assertEqual((errs["targum_dir"]["status"], errs["peshitta_zip"]["status"]), ("error", "error"))
        self.assertIn("absent", errs["targum_dir"]["error"])
        self.assertIn("Peshitta.zip: SHA-256", errs["peshitta_zip"]["error"])
        self.assertNoAbsolutePath(errs, "error text")

    def test_export_files(self):
        for open_only in (True, False):
            out = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "exp"
            written = R.write_records(self.recs, out, open_only=open_only)
            self.assertGreater(len(written), 2)
            for p in written:
                self.assertNoAbsolutePath(p.read_text(encoding="utf-8"), (open_only, p.name))


class StaleExportTests(unittest.TestCase):
    """Codex final QA: an export never reports success while a product file of an earlier export, which it
    does not rewrite, is left in the folder.  Fixture: record B is exported open, then downgraded
    (local-only), so the next open export drops it and its old file is stale."""

    @classmethod
    def setUpClass(cls):
        tmp = Path(tempfile.mkdtemp(dir=_SANDBOX))
        (tmp / "a.tsv").write_text("#licence: CC0\n#numbering: KJV\nJohn 1:1\talpha words\n", encoding="utf-8")
        (tmp / "b.tsv").write_text("#licence: Public Domain\n#numbering: KJV\nJohn 1:2\tBETASECRET words\n",
                                   encoding="utf-8")
        cls.a = R.load_version(tmp / "a.tsv", record_id="rec-a")
        cls.b = R.load_version(tmp / "b.tsv", record_id="rec-b")
        cls.b_down = R.load_version(tmp / "b.tsv", record_id="rec-b", licence="CC BY-NC 4.0")
        assert (cls.a.distribution, cls.b.distribution, cls.b_down.distribution) == ("open", "open", "local_only")

    snapshot = staticmethod(ExportIsolationTests.snapshot)

    def fresh(self):
        return Path(tempfile.mkdtemp(dir=_SANDBOX)) / "exp"

    @staticmethod
    def change_one_newline(p: Path):
        raw = p.read_bytes()
        assert b"\n" in raw
        p.write_bytes(raw.replace(b"\n", b"\r\n", 1))

    def test_unchanged_stale_file_is_removed_after_a_downgrade(self):
        d = self.fresh()
        R.write_records([self.a, self.b], d)
        R.write_records([self.a, self.b_down], d)
        self.assertFalse((d / "rec-b.json").exists())
        self.assertNotIn(b"BETASECRET", b"".join(self.snapshot(d).values()))
        marker = json.loads((d / R.EXPORT_MARKER).read_text(encoding="utf-8"))
        self.assertEqual((marker["removed_stale"], marker["left_in_place"]), (["rec-b.json"], []))

    def test_one_changed_newline_after_a_downgrade_fails(self):
        d = self.fresh()
        R.write_records([self.a, self.b], d)
        self.change_one_newline(d / "rec-b.json")
        before = self.snapshot(d)
        for kw in ({}, {"remove_stale": False}, {"include_text": False}):
            with self.assertRaises(R.ExportIsolationError) as cm:
                R.write_records([self.a, self.b_down], d, **kw)
            self.assertEqual(cm.exception.offending, ["rec-b.json"], kw)
            self.assertIn("fresh output directory", str(cm.exception))
            self.assertEqual(self.snapshot(d), before, kw)                     # nothing written or removed
        removable, unsafe = R.stale_product_files(d, ["rec-a.json", R.INDEX_NAME])
        self.assertEqual(removable, [])
        self.assertEqual([n for n, _ in unsafe], ["rec-b.json"])
        self.assertIn("changed since the previous export", unsafe[0][1])

    def test_legacy_markerless_directory_fails(self):
        d = self.fresh()
        R.write_records([self.a, self.b], d)
        (d / R.EXPORT_MARKER).unlink()                                          # a round-1 export: no marker
        before = self.snapshot(d)
        with self.assertRaises(R.ExportIsolationError) as cm:
            R.write_records([self.a, self.b_down], d)
        self.assertEqual(cm.exception.offending, ["rec-b.json"])
        self.assertIn("no export marker", str(cm.exception))
        self.assertEqual(self.snapshot(d), before)
        R.write_records([self.a, self.b], d)                                    # nothing left behind: fine
        self.assertEqual(json.loads((d / R.EXPORT_MARKER).read_text(encoding="utf-8"))["mode"], "open")

    def test_metadata_only_rerun_after_a_downgrade(self):
        d = self.fresh()
        R.write_records([self.a, self.b], d)
        R.write_records([self.a, self.b_down], d, include_text=False)
        self.assertEqual(sorted(self.snapshot(d)), sorted(["rec-a.json", R.INDEX_NAME, R.EXPORT_MARKER]))
        blob = b"".join(self.snapshot(d).values())
        self.assertNotIn(b"BETASECRET", blob)
        self.assertNotIn(b"alpha words", blob)                                  # metadata only
        removable, unsafe = R.stale_product_files(d, ["rec-a.json", R.INDEX_NAME])
        self.assertEqual((removable, unsafe), ([], []))


class TvtmsErrataReviewTests(unittest.TestCase):
    """The errata review record (Codex, 5 Dec 2026) and the seven corrected anchors, on the vendored compact
    TVTMS (the original file: RealTvtmsTests)."""

    REVIEWED_BY = ("Codex agent, checked against primary editions (Rahlfs\u2013Hanhart LXX, BHS) on 5 Dec 2026; "
                   "no human sign-off recorded")

    @classmethod
    def setUpClass(cls):
        cls.t = tvtms.default()
        cls.errata = {e.id: e.to_dict() for e in tvtms.ERRATA}

    def test_review_fields(self):
        self.assertEqual(len(self.errata), 7)
        for eid, d in self.errata.items():
            self.assertEqual(d["reviewed_by"], self.REVIEWED_BY, eid)
            self.assertEqual((d["upstream_anchor"]["commit"], d["upstream_anchor"]["file"]), ("5de0a47f", "TVTMS.txt"))
            self.assertEqual(d["upstream_anchor"]["standard"], d["standard_was"])
            self.assertEqual(d["corrected_anchor"], d["standard"])
            self.assertTrue(d["review_sources"] and all(u.startswith("https://") for u in d["review_sources"]))
            self.assertTrue(d["reason"] and d["evidence"] and d["verified_by"])
        mal = {k: (v["upstream_anchor"]["standard"], v["corrected_anchor"], v["upstream_anchor"]["expanded_line"])
               for k, v in self.errata.items() if k.startswith("mal-")}
        self.assertEqual(mal, {"mal-greek2-3:22": ("Mal.4:6", "Mal.4:5", 21413),
                               "mal-greek2-3:23": ("Mal.4:4", "Mal.4:6", 21414),
                               "mal-greek2-3:24": ("Mal.4:5", "Mal.4:4", 21415)})
        for k in mal:
            v = self.errata[k]
            self.assertEqual(v["upstream_anchor"]["condensed_lines"], "2836 (header), 2842-2844")
            self.assertEqual(v["review_sources"], list(tvtms.MALACHI_SOURCES))
            self.assertEqual(v["uncertainty"], "")
        for s, line in zip("0abc", (20455, 20456, 20457, 20458)):
            v = self.errata["dan-greek2-4:33!%s" % s]
            self.assertEqual((v["upstream_anchor"]["standard"], v["corrected_anchor"], v["upstream_anchor"]["expanded_line"],
                              v["upstream_anchor"]["condensed_lines"]),
                             ("Dan.4:30!%s" % s, "Dan.4:33!%s" % s, line, "2723 (header), 2728"))
            self.assertEqual(v["review_sources"], list(tvtms.DANIEL_SOURCES))
            self.assertIn("uncertain at subverse level", v["uncertainty"])

    def test_daniel_suffixes_via_to_standard(self):
        for s in ("0", "a", "b", "c"):
            refs, _actions, _missing = self.t.to_standard("Greek2", ("Dan", 4, 33, s))
            self.assertEqual(refs, [("Dan", 4, 33, s)], s)
            self.assertEqual(self.t.to_standard("Greek2", "Dan", 4, 33, s)[0], refs, s)     # the older call form
            self.assertTrue(self.t.uncertainty("Greek2", ("Dan", 4, 33, s)), s)

    def test_malachi_bare_greek_column_is_uncertain(self):
        for v in (4, 5, 6):
            c = self.t.convert("Greek", "Hebrew", "malachi", 4, v)
            self.assertTrue(c.uncertain, v)
            self.assertIn("UNCERTAIN", c.uncertain_reasons[0])
            self.assertIn("uncertain anchor", c.describe())
            self.assertTrue(self.t.uncertainty("Greek", ("Mal", 4, v, "")), v)
            self.assertIn(("Greek", "Mal.4:%d" % v), tvtms.UNCERTAIN_ROWS)
        for heb, grk in ((22, 24), (23, 22), (24, 23)):               # the corrected Greek2 / Studio stream
            for dst in ("Greek2", "Studio-Greek"):
                c = self.t.convert("Hebrew", dst, "malachi", 3, heb)
                self.assertEqual((c.pairs, c.uncertain), ([(3, grk)], False), (dst, heb))
        self.assertEqual(self.t.uncertainty("Hebrew", ("Gen", 1, 1, "")), [])

    def test_studio_theodotion_daniel_4_33(self):
        for other in ("Hebrew", "Latin"):
            self.assertEqual(self.t.convert("Studio-Greek", other, "daniel", 4, 33).pairs, [(4, 30)], other)
            self.assertEqual(self.t.convert(other, "Studio-Greek", "daniel", 4, 30).pairs, [(4, 33)], other)


# ---------------------------------------------------------------------------------------------------
# Real data (optional)
# ---------------------------------------------------------------------------------------------------

def _env_path(name):
    v = os.environ.get(name)
    return Path(v) if v and Path(v).exists() else None


def _canonical_json(data) -> bytes:
    """JSON text or bytes in one canonical form (sorted keys, fixed separators, UTF-8): what the tests
    compare instead of gzip or formatting bytes."""
    obj = json.loads(data.decode("utf-8-sig") if isinstance(data, bytes) else data)
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


@unittest.skipUnless(_env_path(ENV_HEBPS), "%s not set" % ENV_HEBPS)
class RealHebPsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = _env_path(ENV_HEBPS)
        cls.rec = R.load_version(cls.path)
        cls.mod = sword.SwordModule.open(cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.mod.close()

    def test_module_facts(self):
        m = self.mod
        self.assertTrue(m.sha256_verified)
        self.assertEqual(m.sha256, sword.KNOWN_ZIP_SHA256["vulgate_hebps"])
        self.assertEqual(m.conf.version, "1.1")
        self.assertIsNone(m.conf.versification_declared)      # no Versification key -> KJV
        self.assertEqual(m.v11n.name, "KJV")
        self.assertEqual(m.index_length("ot"), 24114)          # one record short of 24,115
        self.assertEqual(m.missing_index_records("ot"), 1)
        self.assertEqual(m.testament_status("nt"), sword.TESTAMENT_ABSENT)

    def test_codex_slot_count(self):
        counts = self.mod.nonempty_verse_slots()
        self.assertEqual(counts, {"Ps": 1704})                 # stored slots, not native coverage
        chapters = {sv_.chapter for sv_ in self.mod.iter_verses("ot") if sv_.text}
        self.assertEqual(chapters, set(range(1, 151)))

    def test_psalm_40_and_numbering(self):
        # Module key Ps 40:7 holds Vulgate 40:7 (= MT 41:7); 'aures fodisti mihi' (MT 40:7, KJV 40:6,
        # LXX 39:7) is at module key Ps 39:7: the content is Vulgate-numbered in KJV slots.
        self.assertTrue(self.mod.verse("Ps", 40, 7).text.startswith("et si venerit ut visitet"))
        self.assertIn("aures fodisti mihi", self.mod.verse("Ps", 39, 7).text)
        saints = R.lookup_saints(self.rec, "psalms", *vf.to_saints("hebrew", "psalms", 40, 7)[0])
        self.assertIn("aures", saints["text"])
        self.assertEqual(saints["status"], STATUS_ALIGNED)
        # Titles are verse 1 (Vulgate style); no heading slots are used.
        self.assertEqual(list(self.mod.headings()), [])
        self.assertTrue(self.mod.verse("Ps", 3, 1).text.startswith("canticum David"))
        # Ps 9 holds Vulgate 9:1-39 (= MT 9 + 10): 9:21-39 sit in the last slot as overflow blocks.
        ps920 = self.mod.verse("Ps", 9, 20)
        self.assertEqual([o[:2] for o in ps920.overflow], [(9, v) for v in range(21, 40)])
        self.assertTrue(self.mod.verse("Ps", 10, 1).text.startswith("victori David"))   # Vulg 10 = MT 11
        self.assertIn("quare Domine stas a longe", R.lookup_saints(self.rec, "psalms", 9, 22)["text"])
        # Stuttgart numbering of Ps 115 / 147.
        self.assertEqual(self.mod.verse("Ps", 115, 1).text, "")
        self.assertTrue(self.rec.verse("psalms", 115, 10).text.startswith("credidi"))
        self.assertTrue(R.lookup_saints(self.rec, "psalms", 115, 1)["text"].startswith("credidi"))
        self.assertEqual(R.lookup_saints(self.rec, "psalms", 150, 6)["status"], STATUS_MISSING_MATERIAL)
        self.assertEqual(R.lookup_saints(self.rec, "genesis", 1, 1)["status"], STATUS_MISSING_DATA)
        self.assertEqual(len(self.rec.verses), 2526)            # slot heads + 822 overflow verses

    def test_licence_default_and_opt_in(self):
        if os.environ.get("CTS_TRILINGUAL_HEBPS_ACCEPT_PD", "").strip() != "1":
            self.assertEqual(self.rec.distribution, "local_only")
        with mock.patch.dict(os.environ, {"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": ""}):
            rec = sword.load_record(self.path)
        self.assertEqual((rec.distribution, rec.tier, rec.licence), ("local_only", 5, "Public Domain"))
        self.assertIn("Weber-Gryson", rec.licence_decision["why"])
        opened = sword.load_record(self.path, accept_crosswire_pd_label=True)
        self.assertEqual(opened.distribution, "open")
        self.assertEqual(opened.licence_decision["decision"], "owner accepted CrossWire PD label")

    def test_rights_independent_of_profile(self):
        with mock.patch.dict(os.environ, {"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": ""}):
            on = sword.load_record(self.path)
            off = sword.load_record(self.path, apply_profile=False)
        self.assertEqual(_rights(off), _rights(on))
        self.assertEqual((off.distribution, off.tier, off.licence), ("local_only", 5, "Public Domain"))
        self.assertIn(R.RIGHTS_RESTRICTED_TEXT, off.licence_decision["local_only_reasons"])
        self.assertEqual(off.licence_decision["module_identity"], "vulgate_hebps")
        self.assertTrue(off.edition["sha256_verified"])
        self.assertEqual((off.source_path, off.source_label), (self.path.name, "%s/%s" % (self.path.parent.name,
                                                                                          self.path.name)))
        self.assertEqual(_absolute_path_hits(json.loads(json.dumps(off.to_dict(include_text=False), default=str))), [])

    def test_stuttgart_to_clementine_frame(self):
        # Every native psalm verse, moved into the Clementine frame (Ps 115 and 147 shifted), equals the
        # Studio Latin (Clementine) inventory of that psalm; the only gap is Ps 150:6 (empty slot).
        clem = vf.inventory("latin")["psalms"]
        diffs = {}
        for c in range(1, 151):
            native = {k[2] for k, nv in self.rec.verses.items() if k[0] == "psalms" and k[1] == c and k[2] > 0 and nv.text}
            mapped = {r for v in native for r in R.stuttgart_to_clementine("psalms", c, v)}
            want = {(c, v) for v in clem.get(c, ())}
            if mapped != want:
                diffs[c] = (sorted(want - mapped), sorted(mapped - want))
        self.assertEqual(diffs, {150: ([(150, 6)], [])})
        self.assertEqual(R.stuttgart_to_clementine("psalms", 115, 10), [(115, 1)])
        self.assertEqual(R.stuttgart_to_clementine("psalms", 147, 12), [(147, 1)])
        self.assertIn((150, 6), self.rec.native_refs("psalms"))                      # slot exists, empty
        summ = self.rec.summary()
        self.assertEqual((summ["stored_slots"], summ["stored_slot_books"], summ["stored_slot_chapters"]), (1704, 1, 150))
        self.assertEqual(summ["verse_count"], 2526)

    def test_all_saints_psalms_have_a_status(self):
        counts = {}
        for c, vs in vf.inventory("saints")["psalms"].items():
            for v in vs:
                st = R.lookup_saints(self.rec, "psalms", c, v)["status"]
                self.assertIn(st, STATUSES)
                counts[st] = counts.get(st, 0) + 1
        self.assertGreater(counts.get(STATUS_ALIGNED, 0), 2400)


@unittest.skipUnless(_env_path(ENV_PESHITTA), "%s not set" % ENV_PESHITTA)
class RealPeshittaTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = _env_path(ENV_PESHITTA)
        cls.rec = R.load_version(cls.path)

    def test_codex_slot_count(self):
        with sword.SwordModule.open(self.path) as m:
            self.assertTrue(m.sha256_verified)
            counts = m.nonempty_verse_slots()
            self.assertEqual(sum(counts.values()), 7956)
            self.assertEqual(len(counts), 27)
            self.assertEqual(m.testament_status("ot"), sword.TESTAMENT_EMPTY_FILES)
            self.assertEqual(m.conf.encoding.upper().replace("-", ""), "UTF8")
        self.assertEqual(self.rec.edition["nonempty_verse_slots_total"], 7956)
        self.assertEqual(len(self.rec.books), 27)

    def test_lookups(self):
        r = self.rec
        self.assertEqual(R.lookup_saints(r, "genesis", 1, 1)["status"], STATUS_MISSING_DATA)
        m = R.lookup_saints(r, "matthew", 1, 1)
        self.assertEqual(m["status"], STATUS_ALIGNED)
        self.assertIn("ܝܫܘܥ", m["text"])         # Yeshu'
        self.assertTrue(R.lookup_saints(r, "mark", 9, 50)["text"])   # split out of slot 9:49
        self.assertEqual(R.lookup_saints(r, "romans", 16, 25)["native_refs"], ["romans 16:24"])
        self.assertEqual(R.lookup_saints(r, "3-john", 1, 15)["status"], STATUS_UNCERTAIN)
        unmapped = {u["native_ref"] for u in R.unmapped_native_verses(r, "acts")}
        self.assertIn("8:37", unmapped)                              # Peshitta has it, Saints does not

    def test_open_nt_and_summary(self):
        self.assertEqual((self.rec.distribution, self.rec.licence), ("open", "Public Domain"))
        self.assertEqual(R.filter_open([self.rec]), [self.rec])
        summ = self.rec.summary()
        self.assertEqual((summ["stored_slots"], summ["stored_slot_books"]), (7956, 27))
        for b in ("genesis", "psalms", "malachi"):
            x = R.lookup_saints(self.rec, b, 1, 1)
            self.assertEqual((x["status"], x["reason"]), (STATUS_MISSING_DATA, R.R_BOOK_NOT_COVERED))
        reg = R.VersionRegistry.from_paths(peshitta_zip=self.path)
        self.assertEqual([r["id"] for r in reg.records_summary()], ["sword-peshitta-nt"])

    def test_rights_independent_of_profile(self):
        off = sword.load_record(self.path, apply_profile=False)
        self.assertEqual(_rights(off), _rights(self.rec))
        self.assertEqual(off.distribution, "open")
        self.assertEqual(_absolute_path_hits(json.loads(json.dumps(off.to_dict(include_text=False), default=str))), [])

    def test_fetch_reuses_a_verified_copy_without_network(self):
        cache = Path(tempfile.mkdtemp(dir=_SANDBOX))
        shutil.copyfile(self.path, cache / "Peshitta.zip")
        self.assertEqual(sword.fetch_known_module("peshitta", cache), cache / "Peshitta.zip")


def _independent_version_files(d: Path):
    """Version JSON files under ``d`` found WITHOUT the module's discovery (os.walk + a plain content check),
    so the real test cannot pass on two empty lists."""
    out, other_json = [], []
    for dirpath, _dirs, files in os.walk(d):
        for n in files:
            if not n.lower().endswith(".json"):
                continue
            p = Path(dirpath) / n
            try:
                data = json.loads(p.read_text(encoding="utf-8-sig"))
            except ValueError:
                other_json.append(p)
                continue
            if isinstance(data, dict) and "text" in data and str(data.get("versionTitle") or "").strip():
                out.append(p.relative_to(d).as_posix())
            else:
                other_json.append(p)
    return sorted(out), other_json


@unittest.skipUnless(_env_path(ENV_TARGUM), "%s not set" % ENV_TARGUM)
class RealTargumDirTests(unittest.TestCase):
    """The owner's ``04_Tier4_Aramaic_Targums_Open`` (or any Sefaria directory).  Must FAIL when nothing
    loads, and requires the full intended coverage: with a manifest kept list, every kept row matched to a
    loaded record and every loaded record to a kept row; without one, one record per version file found."""

    @classmethod
    def setUpClass(cls):
        cls.dir = _env_path(ENV_TARGUM)
        cls.rep = sefaria.load_report(cls.dir)
        cls.recs = cls.rep.records
        cls.expected, _ = _independent_version_files(cls.dir)

    def test_nonzero_and_full_intended_coverage(self):
        self.assertGreater(len(self.expected), 0, "no Sefaria version JSON found under %s (recursive)" % self.dir)
        self.assertGreater(len(self.recs), 0, "0 records loaded from %s: %s" % (self.dir, self.rep.problems()))
        got = sorted(r.edition["relative_path"] for r in self.recs)
        self.assertEqual(got, self.expected, "loaded records differ from the version files found")
        self.assertEqual(len({r.id for r in self.recs}), len(self.recs))
        raw_manifest = None
        mpath = sefaria.find_manifest(self.dir)
        if mpath is not None:
            raw_manifest = json.loads(mpath.read_text(encoding="utf-8-sig"))
        man = self.rep.manifest
        if man.has_kept_list:
            kept = man.kept_rows()
            if isinstance(raw_manifest, dict) and isinstance(raw_manifest.get("kept"), list):
                self.assertEqual(len(kept), len(raw_manifest["kept"]))          # every raw kept row was read
            self.assertGreater(len(kept), 0)
            cov = self.rep.coverage()
            unmatched_rows = cov["kept_rows_unmatched"]
            unmatched_recs = cov["records_without_kept_row"]
            self.assertEqual((unmatched_rows, unmatched_recs), ([], []),
                             "kept rows matched to no record: %s\nrecords matched to no kept row: %s\n"
                             "ambiguous: %s" % (unmatched_rows, unmatched_recs, self.rep.ambiguous))
            self.assertEqual(cov["kept_rows_matched"], len(kept))
            self.assertEqual(cov["records_matched_to_kept_row"], len(self.recs))
            self.assertEqual(len(self.recs), len(kept))
        else:
            self.assertEqual(len(self.recs), len(self.expected))
        self.assertEqual(self.rep.load_errors, [])
        self.assertTrue(self.rep.complete, self.rep.problems())

    def test_provenance_and_licences(self):
        man = self.rep.manifest
        for r in self.recs:
            for k in ("licence", "tier", "distribution"):
                self.assertTrue(r.metadata()[k] is not None, (r.id, k))
            prov = r.edition["provenance"]
            rel = prov["relative_path"]
            raw = json.loads((self.dir / rel).read_text(encoding="utf-8-sig"))
            self.assertEqual(prov["sha256"], hashlib.sha256((self.dir / rel).read_bytes()).hexdigest())
            self.assertEqual(r.language, raw.get("language") or raw.get("actualLanguage") or "und")
            if r.edition.get("work") == "targum" and r.language == "he":
                self.assertEqual(r.classification, "arc")
            # The most restrictive label wins: the winner is at least as restrictive as every label seen
            # (the file's own, the owner's manifest row, the known-relabels table).
            dec = r.licence_decision
            self.assertEqual(dec["winner"]["licence"], r.licence)
            self.assertTrue(all(sefaria.licence_rank(r.licence) >= d["rank"] for d in dec["labels_seen"]))
            if prov.get("manifest_row") is not None:
                row = man.rows[prov["manifest_row"]]
                if row.licence:
                    self.assertIn(row.licence, [d["licence"] for d in dec["labels_seen"]])
                self.assertTrue(prov.get("matched_by"))
            if r.distribution == "open":
                self.assertEqual(R.classify_licence(r.licence, r.tier, r.source_path), "open")
            title, src = raw.get("title") or "", raw.get("versionSource") or ""
            if title.startswith("Onkelos") and "toratemetfreeware" in src:
                self.assertEqual((r.licence, r.distribution), ("CC-BY-NC", "local_only"))
            if title.startswith(("Targum Sheni", "Targum Neofiti")):
                self.assertEqual(r.distribution, "local_only")
            if title.startswith("Targum Jonathan on") and title.split()[-1] in ("Genesis", "Exodus", "Leviticus",
                                                                                "Numbers", "Deuteronomy"):
                self.assertIn("upstream unclear", dec["flags"])
        for r in self.recs:
            if r.distribution != "open":
                self.assertTrue(r.licence_decision.get("local_only_reasons"), r.id)
            elif r.edition["provenance"].get("manifest") is None:
                # open with no manifest: only an own label or an exact known edition can have opened it
                self.assertTrue(r.licence_decision["evidence_labels"] > 0, r.id)
        for r in self.recs:
            if r.covers_book("exodus") and r.chapter_length("exodus", 20) == 23 and r.verse("exodus", 20, 13):
                x = R.lookup_saints(r, "exodus", *vf.to_saints("hebrew", "exodus", 20, 13)[0])
                self.assertEqual(x["status"], STATUS_UNCERTAIN, r.id)
                self.assertIn("exodus 20:13", x["shared"])


    def test_every_entry_point_gives_the_same_rights_and_provenance(self):
        """Each version file loaded on its own (``load_path(file)``) gets exactly the record view of the
        directory import: licence, distribution, reasons, labels, provenance, portable paths."""
        for r in self.recs:
            one = sefaria.load_path(R.local_path_of(r))[0]
            self.assertEqual(_same_record_view(one), _same_record_view(r), r.edition["relative_path"])

    def test_rights_independent_of_profile(self):
        off = {r.edition["relative_path"]: r for r in sefaria.load_report(self.dir, apply_profile=False).records}
        for r in self.recs:
            self.assertEqual(_rights(off[r.edition["relative_path"]]), _rights(r), r.id)

    def test_no_absolute_path_in_serialised_output(self):
        self.assertEqual(_absolute_path_hits(json.loads(json.dumps(self.rep.to_dict(), default=str))), [])
        for r in self.recs:
            for obj in (r.to_dict(include_text=False), r.metadata(), r.summary()):
                self.assertEqual(_absolute_path_hits(json.loads(json.dumps(obj, default=str))), [], r.id)
            self.assertFalse(os.path.isabs(r.source_path))


@unittest.skipUnless(_env_path(ENV_TVTMS), "%s not set" % ENV_TVTMS)
class RealTvtmsTests(unittest.TestCase):
    def test_file_statistics(self):
        # Measured on commit 5de0a47f: 22,874 expanded data rows; 429 '$' lines = 428 blocks + the header
        # line; tokens differ from the research agent's figures (Greek 7576 / Latin 7854 / Hebrew 5023),
        # which counted differently (see the tvtms module docstring).
        st = tvtms.file_statistics(_env_path(ENV_TVTMS).read_bytes().decode("utf-8-sig"))
        self.assertEqual(st["expanded_rows"], 22874)
        self.assertEqual((st["condensed_dollar_lines"], st["condensed_blocks"]), (429, 428))
        self.assertEqual({k: st["tokens"][k] for k in ("Eng-KJV", "Hebrew", "Latin", "Greek", "Greek2")},
                         {"Eng-KJV": 7141, "Hebrew": 5031, "Latin": 8276, "Greek": 7729, "Greek2": 895})
        self.assertEqual(st["tokens_exact"]["Latin"], 8240)
        self.assertEqual(st["kept_rows"], 18854)

    def test_regenerated_compact_equals_vendored(self):
        out = Path(tempfile.mkdtemp(dir=_SANDBOX)) / "tvtms_compact.json.gz"
        src = json.loads(gzip.decompress(tvtms.VENDORED_COMPACT.read_bytes()))["_source"]
        tvtms.write_compact(_env_path(ENV_TVTMS), out, commit=src["commit"], repo_path=src["path"])
        # Same content, regenerated: compared as canonical JSON (sorted keys, fixed separators) and its
        # sha256, never as gzip bytes (those depend on the zlib build; Codex measured zlib-ng on Windows
        # Python 3.15).
        got, want = gzip.decompress(out.read_bytes()), gzip.decompress(tvtms.VENDORED_COMPACT.read_bytes())
        self.assertEqual(_canonical_json(got), _canonical_json(want))
        self.assertEqual(hashlib.sha256(_canonical_json(got)).hexdigest(),
                         hashlib.sha256(_canonical_json(want)).hexdigest())
        full = tvtms.load_tvtms(_env_path(ENV_TVTMS))
        self.assertTrue(all(e["applied"] for e in full.errata_report))
        self.assertEqual(full.convert("Greek", "Hebrew", "jeremiah", 33, 14).pairs, [(26, 14)])
        self.assertEqual(full.convert("Studio-Greek", "Hebrew", "daniel", 4, 1).pairs, [(3, 31)])

    def test_seven_anchors_and_cited_lines(self):
        """The seven corrected anchors on the original file, and the upstream lines each erratum cites hold
        the row it describes (read as text: '\\n' line ends, a '\\r' from a Windows checkout stripped)."""
        path = _env_path(ENV_TVTMS)
        full = tvtms.load_tvtms(path)
        rep = {e["id"]: e for e in full.errata_report}
        self.assertEqual(sorted(rep), sorted(e.id for e in tvtms.ERRATA))
        self.assertTrue(all(e["applied"] and e["rows"] == 1 for e in rep.values()), rep)
        for s in ("0", "a", "b", "c"):
            self.assertEqual(full.to_standard("Greek2", ("Dan", 4, 33, s))[0], [("Dan", 4, 33, s)], s)
        for heb, grk in ((22, 24), (23, 22), (24, 23)):
            self.assertEqual(full.convert("Hebrew", "Greek2", "malachi", 3, heb).pairs, [(3, grk)], heb)
        for v in (4, 5, 6):
            self.assertTrue(full.convert("Greek", "Hebrew", "malachi", 4, v).uncertain, v)
        for other in ("Hebrew", "Latin"):
            self.assertEqual(full.convert("Studio-Greek", other, "daniel", 4, 33).pairs, [(4, 30)])
        lines = [ln.rstrip("\r") for ln in path.read_bytes().decode("utf-8-sig").split("\n")]
        for e in tvtms.ERRATA:
            cols = lines[e.expanded_line - 1].split("\t")
            self.assertEqual(cols[:3], [e.tradition, e.source, e.standard_was], e.id)
            header = int(e.condensed_lines.split()[0])
            self.assertTrue(lines[header - 1].startswith("$%s.%d:" % (e.source[:3], 4)), e.id)
        for (col, ref) in tvtms.UNCERTAIN_ROWS:
            if col == "Greek":
                self.assertTrue(any(ln.split("\t")[:2] == [col, ref] for ln in lines[21400:21403]), ref)

    def test_crosscheck_against_studio_versification(self):
        rep = tvtms.crosscheck_versification(tvtms.load_tvtms(_env_path(ENV_TVTMS)))
        for key in ("pairwise_hebrew", "pairwise_latin", "saints_hebrew", "saints_latin"):
            tot = rep["totals"][key]
            self.assertGreater(tot["compared"], 20000, key)
            self.assertLess(tot["disagree"] / tot["compared"], 0.03, (key, tot))   # measured 1.1% / 1.9% / 0.8% / 1.6%
        counts = tvtms.disagreement_counts(rep, "saints")
        self.assertNotIn("malachi", counts["hebrew"])
        self.assertNotIn("daniel", counts["hebrew"])

    def test_compact_equals_original(self):
        full = tvtms.load_tvtms(_env_path(ENV_TVTMS))
        comp = tvtms.default()
        data = json.loads(gzip.decompress(tvtms.VENDORED_COMPACT.read_bytes()))
        self.assertEqual(full.meta["sha256"], data["_source"]["sha256"])
        n = 0
        for osis in KJV.books():
            try:
                code = tvtms.book_code(osis)
            except ValueError:
                continue
            for c, nv in enumerate(KJV.chapters(osis), 1):
                for v in range(0, nv + 1):
                    for dst in ("Hebrew", "Greek", "Latin"):
                        self.assertEqual(full.convert("Eng-KJV", dst, code, c, v), comp.convert("Eng-KJV", dst, code, c, v))
                        n += 1
        self.assertGreater(n, 90000)


def tearDownModule():
    shutil.rmtree(_SANDBOX, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
