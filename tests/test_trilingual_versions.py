"""Tests for the versional witnesses of the trilingual layer (studio/trilingual/versions).

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported (AGENTS.md invariant 1).  Groups:

* synthetic: a tiny zText module (zlib + struct; short index, overflow block, inline split, markup,
  Latin-1 default, 0-byte OT files) as a directory and as a ZIP (SHA-256 gate); a rawText module; a
  Sefaria directory (nested lists, a named-book dictionary with Title/Introduction, footnotes,
  LICENCE_MANIFEST.json, duplicate editions, a 'merged' export); a Text-Fabric directory; a TSV file;
  a TVTMS snippet; the licence gate proved through ``filter_open`` / ``write_records``;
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
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile
import zlib
from pathlib import Path

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_versions_")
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
        self.assertEqual(self.by_file["targum_jerusalem.json"].licence, "Public Domain")
        te = self.by_file["onkelos_exod_te.json"]        # manifest CC-BY-SA, file CC-BY-NC: stricter wins
        self.assertEqual(te.distribution, "local_only")
        self.assertTrue(any("manifest says" in n for n in te.notes))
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
        self.assertEqual(len(rows), 8)                                   # Greek2 row ignored
        t = tvtms.Tvtms(rows)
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


# ---------------------------------------------------------------------------------------------------
# Real data (optional)
# ---------------------------------------------------------------------------------------------------

def _env_path(name):
    v = os.environ.get(name)
    return Path(v) if v and Path(v).exists() else None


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

    def test_fetch_reuses_a_verified_copy_without_network(self):
        cache = Path(tempfile.mkdtemp(dir=_SANDBOX))
        shutil.copyfile(self.path, cache / "Peshitta.zip")
        self.assertEqual(sword.fetch_known_module("peshitta", cache), cache / "Peshitta.zip")


@unittest.skipUnless(_env_path(ENV_TARGUM), "%s not set" % ENV_TARGUM)
class RealTargumDirTests(unittest.TestCase):
    def test_directory(self):
        d = _env_path(ENV_TARGUM)
        files = [p for p in d.glob("*.json") if p.name.lower() not in ("licence_manifest.json", "license_manifest.json")]
        recs = sefaria.load_dir(d)
        self.assertEqual(len({r.edition["file"] for r in recs}), len(recs))
        skipped = sum(1 for n in (recs[0].notes if recs else []) if n.startswith("skipped:"))
        self.assertEqual(len(recs) + skipped, len(files))
        manifest, _ = sefaria.read_manifest(d)
        for r in recs:
            for k in ("licence", "tier", "distribution"):
                self.assertTrue(r.metadata()[k] is not None, (r.id, k))
            raw = json.loads((d / r.edition["file"]).read_text(encoding="utf-8-sig"))
            self.assertEqual(r.language, raw.get("language") or raw.get("actualLanguage") or "und")
            if r.edition.get("work") == "targum" and r.language == "he":
                self.assertEqual(r.classification, "arc")
            if r.edition["file"].lower() in manifest:
                self.assertEqual(r.licence, manifest[r.edition["file"].lower()])
            if r.distribution == "open":
                self.assertEqual(R.classify_licence(r.licence, r.tier, r.source_path), "open")
        for r in recs:
            if r.covers_book("exodus") and r.chapter_length("exodus", 20) == 23 and r.verse("exodus", 20, 13):
                x = R.lookup_saints(r, "exodus", *vf.to_saints("hebrew", "exodus", 20, 13)[0])
                self.assertEqual(x["status"], STATUS_UNCERTAIN, r.id)
                self.assertIn("exodus 20:13", x["shared"])


@unittest.skipUnless(_env_path(ENV_TVTMS), "%s not set" % ENV_TVTMS)
class RealTvtmsTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
