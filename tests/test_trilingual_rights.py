"""Rights-gate tests of the trilingual layer: what may reach open output, decided on licence text AND on the
paths material is read from (as supplied and as resolved), before anything is derived from it.

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported.  Every input is synthetic (``tests/trilingual_fixtures.py`` plus invented marker words such as
``ZZNCPACKMARKER``) and written into temporary folders; the entry points are run for real (``cli.main``
in-process, ``ConcordancePack``, ``Bridge`` / ``Lemmatizer.build_or_load``, ``sefaria.load_file`` /
``load_report``, ``registry.load_version``) and every open output is searched, gzip decompressed, for the marker.

Groups:

* licence text (``exports.licence_verdict`` / ``classify_distribution`` / ``registry.licence_rank``): a table of
  restricted, negated, open and unknown labels, with dash / minus / underscore / dot / slash / NBSP / repeated
  space / case / full-width (NFKC) variants;
* ``exports.distribution_for_path`` (the helper the English loader is to call): quarantine (supplied or
  resolved) and tier first, an explicit restriction next; an owner opt-in only replaces an unknown licence;
* the Concordance pack gate (``pack.ConcordancePack``): an NC / ND / unlabelled stream, a restrictive
  ``manifest.json`` entry or attribution, an unreadable or ill-shaped ``manifest.json``, a pack folder or file
  reached through a symlink into ``05_Tier5_Quarantined`` (or named so) -- left out in open mode, refused by
  the CLI, loaded and labelled ``local_only`` with ``--include-local-only``; caches trained on such a stream
  are never reused by an open run; the committed pack stays open;
* Sefaria licence manifests that are present but unreadable / malformed / of an invalid shape (own folder or
  an ancestor): every record below them is ``local_only`` with ``manifest_unreadable_or_invalid`` and a note,
  through the file and the directory entry points and the CLI;
* symlinks into quarantine (and quarantine-named links out of it): exports root, Targum folder, SWORD zip,
  TSV, Text-Fabric folder, pack folder and pack file.

Round 3 adds: several licence manifests in one folder (all apply); '<link>/..' paths (checked as the OS opens
them); the lemmatizer fingerprint (no count or digest of local-only export files; a stale open cache is
rebuilt); manifest rows naming another file by a shared file name; restrictions glued into one word or written
in free text (Sefaria fields, SWORD .conf keys, pack metadata and manifest notes, case-variant manifest names,
language-keyed licence maps).

Symlink tests are skipped where ``os.symlink`` is not permitted (Windows without the privilege; a junction
behaves the same way for ``os.path.realpath`` on Python 3.8+).

Run:  python3 -B -m unittest tests.test_trilingual_rights -v
"""

from __future__ import annotations

import gzip
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_rights_tests_")
os.environ.setdefault("CTS_DATA_DIR", os.path.join(_SANDBOX, "data"))
os.environ.setdefault("CTS_OUTPUT_ROOT", os.path.join(_SANDBOX, "out"))

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import trilingual_fixtures as fx  # noqa: E402

from studio.trilingual import bridge as B  # noqa: E402
from studio.trilingual import cli as CLI  # noqa: E402
from studio.trilingual import exports  # noqa: E402
from studio.trilingual import lemmatize as L  # noqa: E402
from studio.trilingual import manifest as M  # noqa: E402
from studio.trilingual import pack as P  # noqa: E402
from studio.trilingual import report as RP  # noqa: E402
from studio.trilingual.versions import registry as R  # noqa: E402
from studio.trilingual.versions import sefaria  # noqa: E402
from studio.trilingual.versions import sword_versification as sv  # noqa: E402

PS = fx.FIXTURE_BOOKS["psalms"][0]
PACK_MARK = "zzncpackmarker"
SEF_MARK = "zzsefariamarker"
SWORD_MARK = "zzswordmarker"
TSV_MARK = "zztsvmarker"
QUARANTINE = "05_Tier5_Quarantined_Synthetic"


# ---------------------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------------------

def _tmp(name: str) -> Path:
    return Path(tempfile.mkdtemp(prefix=name + "_", dir=_SANDBOX))


def _symlink(target: Path, link: Path, testcase: unittest.TestCase) -> Path:
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(str(target), str(link), target_is_directory=Path(target).is_dir())
    except (OSError, NotImplementedError) as exc:          # Windows without the symlink privilege
        testcase.skipTest("os.symlink not permitted here: %s" % exc)
    return link


def _run(argv, env=None):
    """``cli.main(argv)`` in-process with the trilingual env variables masked; (code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("CTS_TRILINGUAL_")}
    try:
        for k, v in (env or {}).items():
            os.environ[k] = v
        with redirect_stdout(out), redirect_stderr(err):
            code = CLI.main([str(a) for a in argv])
    finally:
        for k in (env or {}):
            os.environ.pop(k, None)
        os.environ.update(saved)
    return code, out.getvalue(), err.getvalue()


def _read_any(p: Path) -> str:
    data = p.read_bytes()
    if p.name.endswith(".gz"):
        data = gzip.decompress(data)
    return data.decode("utf-8", errors="replace")


def _all_text(folder: Path) -> str:
    """Every file under ``folder`` (gzip decompressed), concatenated and casefolded (headword indexes keep
    casefolded lemmas); '' when the folder does not exist."""
    if not Path(folder).exists():
        return ""
    return "\n".join(_read_any(p) for p in sorted(Path(folder).rglob("*")) if p.is_file()).casefold()


def _dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False).casefold()


def _marked_lemmas(code: str):
    """``fx.synthetic_lemmas`` with the marker in the lemma, key-free gloss and transliteration."""
    rows = fx.synthetic_lemmas(code)
    for r in rows:
        r[2] = "%s-%s" % (r[2], PACK_MARK)
        r[6] = "%s %s" % (r[6], PACK_MARK)
    return rows


def _posts():
    return {1: [fx.anchor(PS, 9, v) for v in range(1, 11)], 2: [fx.anchor(PS, 9, v) for v in range(5, 16)],
            3: [fx.anchor(PS, 9, v) for v in range(12, 21)]}


def _rewrite_payload(pack_dir: Path, code: str, **changes) -> None:
    """Change fields of a language's main and lex payloads (``None`` deletes the field)."""
    for name in ("saints-concordance-%s.json.gz" % code, "saints-concordance-%s-lex.json.gz" % code):
        p = pack_dir / name
        if not p.is_file():
            continue
        data = json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))
        for k, v in changes.items():
            if v is None:
                data.pop(k, None)
            else:
                data[k] = v
        fx.write_gz_json(p, data)


def _pack(pack_dir: Path, *, greek_marked: bool = True, manifest=None) -> Path:
    """A three-language pack whose Greek lemmas carry ``PACK_MARK``; every payload is CC BY 4.0."""
    packs = {}
    for lang, code in fx.PACK_CODES.items():
        lemmas = _marked_lemmas(code) if (lang == "greek" and greek_marked) else fx.synthetic_lemmas(code)
        packs[lang] = (lemmas, _posts())
    return fx.write_pack(pack_dir, packs, manifest=manifest)


def _nc_pack(pack_dir: Path, licence: str = "CC BY-NC 4.0") -> Path:
    _pack(pack_dir)
    _rewrite_payload(pack_dir, "grc", licence=licence)
    return pack_dir


def _exports(root: Path) -> Path:
    fx.psalms_9_10_tree(root)
    return root


def _rawtext_zip(dest: Path, licence_line: str, text: str) -> Path:
    """A one-verse RawText SWORD module (John 1:1) zipped to ``dest``."""
    src = Path(tempfile.mkdtemp(prefix="sword_", dir=_SANDBOX))
    name = "Synth"
    data_path = "./modules/texts/rawtext/%s/" % name.lower()
    (src / "mods.d").mkdir(parents=True)
    (src / "mods.d" / "synth.conf").write_text("[%s]\nDataPath=%s\nModDrv=RawText\nEncoding=UTF-8\n%s\n"
                                               % (name, data_path, licence_line), encoding="utf-8")
    testament, slot = sv.get("KJV").slot("John", 1, 1)
    ddir = src / data_path
    ddir.mkdir(parents=True)
    data, idx = b"", b""
    for i in range(slot + 1):
        b = (text if i == slot else "").encode("utf-8")
        idx += struct.pack("<IH", len(data), len(b))
        data += b
    (ddir / testament).write_bytes(data)
    (ddir / (testament + ".vss")).write_bytes(idx)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(dest, "w") as zf:
        for p in sorted(src.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(src).as_posix())
    return dest


def _sefaria_tree(root: Path, licence: str = "CC0") -> Path:
    """A Targum folder (with ``.trilingual-root``) holding one Sefaria version file labelled ``licence``."""
    root.mkdir(parents=True, exist_ok=True)
    (root / ".trilingual-root").write_text("", encoding="utf-8")
    sub = root / "Onkelos"
    sub.mkdir(parents=True, exist_ok=True)
    (sub / "onkelos_genesis_synthetic.json").write_text(json.dumps({
        "title": "Onkelos Genesis", "language": "he", "versionTitle": "Synthetic Edition", "license": licence,
        "versionSource": "https://example.org/synthetic",
        "text": [["%s one" % SEF_MARK, "%s two" % SEF_MARK]]}, ensure_ascii=False), encoding="utf-8")
    return root


SEF_FILE = Path("Onkelos") / "onkelos_genesis_synthetic.json"


# ---------------------------------------------------------------------------------------------------
# licence text
# ---------------------------------------------------------------------------------------------------

#: Labels that must never be open: explicit restriction (NC / ND / closed / use-limited) or negation, in
#: separator / space / case / width variants.
RESTRICTED = [
    "CC BY-NC-SA 4.0", "CC BY\u2011NC\u2011SA 4.0", "CC BY\u2013NC 4.0", "CC BY\u2212ND 4.0", "CC BY\u2014NC",
    "CC BY\u2010NC", "CC BY\u2012ND", "CC\u00a0BY\u00a0NC", "CC  BY   NC 4.0", "CC_BY_NC_4.0", "cc.by.nc",
    "CC/BY/NC", "\uff23\uff23 \uff22\uff39-\uff2e\uff23", "CC-BY-NC", "cc by-nc-nd", "CC BY-NC\u00ad4.0",
    "CC BY\u200bNC", "GPL (non-commercial only)", "GPL (non\u2011commercial only)", "GPL non commercial",
    "GPL without commercial use", "Not Public Domain", "not public domain", "NOT  PUBLIC\u00a0DOMAIN",
    "non-public-domain", "No public domain", "Public Domain? No", "CC0 except commentary",
    "Public domain (personal use only)", "Creative Commons Attribution-NonCommercial 4.0",
    "Attribution-NoDerivatives 4.0", "All rights reserved", "\u00a9 2020 Example", "Copyright 2020", "Proprietary",
    "Used by permission", "For study use only", "No redistribution", "CC BY-SA 4.0 (non commercial)",
    "CC BY 4.0 / NC", "CC BY-NC 4.0 (Some Rights Reserved)", "No Rights Reserved? No: all rights reserved",
    # separator variants of NC / ND made of single letters, abbreviations, prohibitions and conditions
    "CC BY-N.C. 4.0", "CC BY N C", "CC BY-N/D", "CC BY-NonCom 4.0", "CC BY-NCSA", "CC-BY-NC-SA-4.0",
    "CC BY 4.0 (commercial use prohibited)", "CC BY 4.0; commercial use forbidden",
    "CC BY 4.0, commercial use requires permission", "CC BY 4.0, redistribution prohibited",
    "CC BY 4.0 (sharing prohibited)", "Public Domain (c) 2019 Synthetic Publisher", "Public Domain (C) 2019",
    "Public Domain \u24b8 2019", "PD \u00a9 2019", "CC BY-SA 4.0 (personal use)", "CC0 (scholarly use)",
    "CC BY (academic use)", "CC BY, nonprofit use only", "CC BY 4.0 for non-profit use", "CC BY (non-profit use)",
    "CC BY 4.0 \u2014 commercial reuse not allowed", "CC BY 4.0, no commercial use", "CC BY 4.0, not for resale",
    "Public domain (Not for sale)", "Public domain, redistribution prohibited", "CC BY 4.0 (do not redistribute)",
    "CC BY 4.0 (church use)", "Public domain (US only)", "CC BY 4.0 (members only)", "MIT Press, used under licence",
    "Public domain; transcription \u00a9 2020 Synthetic", "GPL; free for church use",
    "CC BY 4.0 (contains NC material)", "Distributed under GPL; commentary is proprietary",
    "CC BY 4.0 / CC BY-NC 4.0 dual", "Public domain, ask before reuse", "CC BY\u200dNC", "CC BY\u0336NC",
    "CC BY 4.0 commercial use banned", "Public domain in the USA",
    # stand-alone prohibitions (no open licence named) are restrictions too, e.g. in a rights note
    "no commercial use", "Commercial use: no", "commercial use is not allowed", "Without redistribution rights",
    "Redistribution: never",
    # round 3: restrictions and negations glued into one word (bracketed text included), and other languages
    "CC BY 4.0 (NoCommercial)", "GPL (nocommercial)", "CC BY-SA 4.0 (NoComercial)", "CC BY 4.0 (CCBYNC)",
    "CC BY 4.0 (ccbyncsa4)", "MIT (nonfree)", "GPL (unfree)", "CC BY 4.0 (Uncommercial)", "CC BY 4.0 (anticommercial)",
    "CC BY 4.0 (nonsale)", "CCBYNC", "nocommercial", "Public Domain (NoCommercial)", "CC BY 4.0 (NoMods)",
    "CC BY 4.0 (No Mods)", "CC0 (NoDerivs)", "CC BY 4.0 (NietCommercieel)", "CC BY 4.0 (Reconocimiento-NoComercial)",
    "CC BY 4.0 (sin fines comerciales)", "CC0 (nicht kommerziell)", "nicht kommerziell",
    "CC BY 4.0 (keine Bearbeitung)", "CC BY 4.0 (No\u2011Commercial)",
    # scope / status / place / mark qualifiers beside an open name, Codex Sinaiticus Project, copyright years
    "CC BY 4.0 (Tier 5)", "CC BY 4.0 (Quarantined)", "Public Domain (partly)", "Public Domain (Partly)",
    "Public Domain (in part)", "CC BY 4.0 (gratis)", "CC BY 4.0 (beta)", "CC BY 4.0 (revocable)",
    "CC BY 4.0 (until 2030)", "Public Domain (Canada)", "Public Domain (Crown)", "CC BY 4.0 (TM)",
    "CC BY 4.0 (\u2122)", "CC BY 4.0 (\u00ae)", "Public Domain (CSP)", "CC BY 4.0 (Codex Sinaiticus Project)",
    "CC BY 4.0 (cr. 2020)", "CC BY 4.0 (\U0001f16a)", "Public Domain (expired)", "CC BY 4.0 (offline copy)",
]

#: Deliberately conservative: open licences named with a negation, 'copyright', 'restrictions' or a condition
#: word -- even a benign one -- are restricted (fail closed; none of these occurs in the committed exports, the
#: pack, the vendored tables or the real inputs).  Listed so that any loosening is a visible change.
CONSERVATIVE_RESTRICTED = [
    "CC0 (no attribution required)", "MIT (no warranty)", "Public Domain (no known restrictions)",
    "Public Domain (copyright expired)", "Public Domain; no known copyright", "Public Domain (no copyright)",
    "CC BY 4.0 (no changes made)", "CC BY 4.0 (non-exclusive)", "CC BY-SA 4.0 (no restrictions)",
    "Public Domain, restricted", "Public Domain (used by permission)", "CC BY 4.0 (attribution required)",
]

#: Genuinely open labels stay open in every variant.
OPEN = [
    "CC BY 4.0", "CC BY-SA 4.0", "CC-BY-SA-4.0", "cc by sa", "CC0", "CC BY\u2011SA 4.0", "CC BY-S.A. 4.0",
    "CC0 1.0", "CC0-1.0", "Public Domain", "PUBLIC DOMAIN", "Public Domain (CrossWire)", "GPL",
    "GPL-3.0", "GPLv3", "GPL-2.0-only", "GPL-2.0-or-later", "LGPL-2.1", "MIT", "MIT License",
    "MIT (Saints.Bible code)", "Unlicense", "Apache-2.0", "ODbL", "ODbL 1.0", "CC BY 4.0 International",
    "CC BY-SA 3.0", "CC-BY", "CC0 1.0 Universal (No Rights Reserved)", "CC BY 4.0 \u2014 Some Rights Reserved",
    "Public Domain / GPL-3.0", "Public Domain / CC BY-SA 4.0", "Public Domain / Unlicense",
    "CC BY 4.0 (STEPBible.org / Tyndale House Cambridge)", "CC BY-SA 4.0 (source texts CC BY-SA 3.0)",
    "Public Domain (DivinumOfficium Latin-Bea)", "CC BY-SA 4.0 (Digital Latin Library transcription)",
    # labels of the Studio catalogue / committed metadata with attribution in brackets
    "CC BY-SA 4.0 (Rey & Reymond / Biblissima+)", "Public Domain (reference pairs from H. B. Swete, transcribed by CCEL)",
    "GPL-3.0 (Old Testament); CC BY-SA 4.0 (New Testament)",
    "CC BY-SA 4.0 (Greek, Latin) / CC BY 4.0 (Hebrew) (Saints Concordance Pack)",
    "CC BY-SA 4.0 (Saints Greek Critical Text, New Testament)", "cc0 1.0 universal (no rights reserved)",
    "CC BY 4.0 (Juno Free Press)",
]

#: Spellings the earlier gate (exact spelling) did not call open stay closed: normalisation is used to catch
#: restrictions, never to open a label (licence decisions only get stricter).
BASE_CLOSED_SPELLINGS = ["public-domain", "Public-Domain", "public_domain", "CC_BY_4.0",
                         "CC\u00a0BY\u2011SA\u00a04.0", "\uff23\uff23 \uff22\uff39 4.0"]

#: No open licence named: closed by default (unknown), never open.
UNKNOWN = ["", "PD", "see LICENSE", "unknown", "none stated",
           # the status stated as unknown / uncertain beside an open name (0ba6960 kept these local too)
           "Public Domain (status unknown)", "CC0 / unknown", "unknown / CC BY 4.0", "CC BY 4.0 (licence status unknown)",
           "Public Domain / unknown", "CC0 or unknown", "CC BY 4.0 unknown", "Public Domain (Unknown author)",
           "Public domain, author unknown", "CC BY-SA 4.0 (unknown contributors)", "Public Domain?",
           "CC-BY-SA (unverified)", "Public Domain (pending review)",
           # not exactly an open licence outside brackets, or look-alike letters
           "CC BY-N\u0421 4.0", "Creative Commons Attribution 4.0", "Licence: CC BY 4.0", "Copyleft (GPL)",
           "CC BY-XYZ 4.0", "Public Domain Synthetic Press", "CC BY 4.0 (unbalanced",
           # round 3: a symbol the gate cannot read, a lower-case qualifier in brackets that is no attribution
           "CC BY 4.0 (\U0001f12f)", "CC BY 4.0 (verbatim copying)", "CC BY 4.0 (lightly edited)",
           "CC0 (draft-free)"]


class LicenceTextTests(unittest.TestCase):

    def test_table(self):
        for label in RESTRICTED:
            with self.subTest(label=label):
                self.assertEqual(exports.licence_verdict(label)[0], exports.LICENCE_RESTRICTED)
                self.assertEqual(exports.classify_distribution(label), exports.DISTRIBUTION_LOCAL)
                self.assertEqual(R.classify_licence(label), exports.DISTRIBUTION_LOCAL)
                self.assertGreaterEqual(R.licence_rank(label), 3)
        for label in OPEN:
            with self.subTest(label=label):
                self.assertEqual(exports.licence_verdict(label)[0], exports.LICENCE_OPEN)
                self.assertEqual(exports.classify_distribution(label), exports.DISTRIBUTION_OPEN)
                self.assertLessEqual(R.licence_rank(label), 2)
        for label in UNKNOWN:
            with self.subTest(label=label):
                self.assertEqual(exports.licence_verdict(label)[0], exports.LICENCE_UNKNOWN)
                self.assertEqual(exports.classify_distribution(label), exports.DISTRIBUTION_LOCAL)
                self.assertEqual(R.licence_rank(label), 3)
        for label in CONSERVATIVE_RESTRICTED + BASE_CLOSED_SPELLINGS:
            with self.subTest(label=label):
                self.assertNotEqual(exports.licence_verdict(label)[0], exports.LICENCE_OPEN)
                self.assertEqual(exports.classify_distribution(label), exports.DISTRIBUTION_LOCAL)
                self.assertGreaterEqual(R.licence_rank(label), 3)

    def test_never_more_open_than_the_earlier_gate(self):
        """Every label of the tables: open now only if the 0ba6960 test (exact spelling) also called it open."""
        import re as _re
        non_open = _re.compile(r"(?:\bby[- ]nc\b|\bnc[- ](?:sa|nd)\b|\bby[- ]nd\b|\bnon[- ]?commercial\b|\bnoderiv"
                               r"|\bstudy[- ]only\b|\bcopyrighted\b|\ball rights reserved\b|\bproprietary\b|\bunknown\b)",
                               _re.I)
        is_open = _re.compile(r"(?:public domain|\bcc0\b|\bcc[ -]?by(?:-sa)?\b|\bgpl|\blgpl|\bmit\b|\bunlicense\b"
                              r"|\bapache\b|\bbsd\b|\bmpl\b|\bodbl\b|\bopen government licen[cs]e\b)", _re.I)
        for label in RESTRICTED + OPEN + UNKNOWN + CONSERVATIVE_RESTRICTED + BASE_CLOSED_SPELLINGS:
            if exports.classify_distribution(label) == exports.DISTRIBUTION_OPEN:
                lic = label.strip()
                self.assertTrue(lic and not non_open.search(lic) and is_open.search(lic), label)

    def test_the_real_labels_keep_their_decision(self):
        """Every distinct label of the committed exports, the pack, the vendored tables, the SWORD confs and the
        Targum simulation (collected 5 Dec 2026) classifies as on 0ba6960."""
        expected_open = ["CC BY 4.0", "CC BY 4.0 (INTF / IGNTP)", "CC BY 4.0 (STEPBible.org / Tyndale House Cambridge)",
                         "CC BY 4.0 (STEPBible.org / Tyndale House)", "CC BY 4.0 (UBIRA eData / IGNTP)",
                         "CC BY 4.0 (UBIRA eData / ITSEE Birmingham)", "CC BY 4.0 (UBIRA eData / ITSEE COMPAUL)",
                         "CC BY-SA", "CC BY-SA 3.0", "CC BY-SA 4.0", "CC BY-SA 4.0 (Digital Latin Library transcription)",
                         "CC BY-SA 4.0 (source texts CC BY-SA 3.0)", "CC-BY-SA", "CC0", "GPL-3.0",
                         "MIT (Saints.Bible code)", "Public Domain", "Public Domain (DivinumOfficium Latin-Bea)",
                         "Public Domain / CC BY-SA 4.0", "Public Domain / GPL-3.0", "Public Domain / Unlicense",
                         "CC BY 4.0 (STEPBible TVTMS)"]
        for label in expected_open:
            self.assertEqual(exports.classify_distribution(label), exports.DISTRIBUTION_OPEN, label)
        for label in ("CC-BY-NC", "unknown", "none stated (no LICENSE file at the pinned commit; GitHub reports no licence)"):
            self.assertEqual(exports.classify_distribution(label), exports.DISTRIBUTION_LOCAL, label)

    def test_variants_normalise_alike(self):
        base = exports.normalise_licence("CC BY-NC-SA 4.0")
        for v in ("CC BY\u2011NC\u2011SA 4.0", "cc_by_nc_sa_4.0", "CC.BY.NC.SA.4.0", "CC/BY/NC/SA/4.0",
                  "CC\u00a0BY\u2013NC\u2212SA  4.0", "\uff43\uff43 by-nc-sa 4.0"):
            self.assertEqual(exports.normalise_licence(v), base, v)

    def test_most_restrictive_label_wins_in_a_decision(self):
        for bad in ("GPL (non\u2011commercial only)", "Not Public Domain", "CC BY\u2212ND 4.0"):
            dec = R.decide_rights([{"source": "file", "licence": "CC BY-SA 4.0"},
                                   {"source": "manifest", "licence": bad}])
            self.assertEqual(dec["distribution"], "local_only", bad)
            self.assertIn(R.RIGHTS_LICENCE, dec["local_only_reasons"])

    def test_witness_classification_uses_the_same_text_rules(self):
        self.assertEqual(exports.classify_distribution("CC BY\u2013NC 4.0", tier=2), "local_only")
        self.assertEqual(exports.classify_distribution("CC BY 4.0", tier=2), "open")
        self.assertEqual(exports.classify_distribution("CC BY 4.0", tier=5), "local_only")


# ---------------------------------------------------------------------------------------------------
# paths: supplied and resolved
# ---------------------------------------------------------------------------------------------------

class PathMarkerTests(unittest.TestCase):

    def setUp(self):
        self.base = _tmp("paths")
        self.q = self.base / QUARANTINE / "data"
        self.q.mkdir(parents=True)
        (self.q / "a.json").write_text("{}", encoding="utf-8")
        self.open = self.base / "open" / "data"
        self.open.mkdir(parents=True)
        (self.open / "b.json").write_text("{}", encoding="utf-8")

    def test_supplied_markers(self):
        self.assertTrue(exports.path_is_local_only(self.q / "a.json"))
        self.assertEqual(exports.path_local_only_reason(self.q / "a.json"), "supplied path")
        self.assertTrue(exports.path_is_local_only("C:\\x\\05_Tier5_Quarantined\\a.json"))
        self.assertTrue(exports.path_is_local_only("/x/quarantined/a.json"))        # case-insensitive
        self.assertFalse(exports.path_is_local_only(self.open / "b.json"))

    def test_symlink_into_quarantine_is_local(self):
        link = _symlink(self.q, self.base / "looks-open", self)
        self.assertFalse(any(m.lower() in str(link).lower() for m in exports.LOCAL_ONLY_PATH_MARKERS))
        self.assertTrue(exports.path_is_local_only(link))
        self.assertTrue(exports.path_is_local_only(link / "a.json"))
        self.assertIn("resolved", exports.path_local_only_reason(link / "a.json"))
        flink = _symlink(self.q / "a.json", self.open / "c.json", self)
        self.assertTrue(exports.path_is_local_only(flink))

    def test_quarantine_named_link_out_of_quarantine_is_local(self):
        link = _symlink(self.open, self.base / ("x." + "local-nc-only") / "data", self)
        self.assertEqual(exports.path_local_only_reason(link / "b.json"), "supplied path")

    def test_registry_decision_names_the_resolved_path(self):
        link = _symlink(self.q, self.base / "looks-open2", self)
        dec = R.decide_rights([{"source": "file", "licence": "CC0"}], path=str(link / "a.json"))
        self.assertEqual(dec["distribution"], "local_only")
        self.assertIn(R.RIGHTS_PATH, dec["local_only_reasons"])
        self.assertTrue(any("resolved" in d["detail"] for d in dec["local_only_details"]))


class DistributionForPathTests(unittest.TestCase):
    """The helper ``english.load_english`` is to call: an owner opt-in never overrides quarantine or tier."""

    def setUp(self):
        self.base = _tmp("dfp")
        self.q = self.base / QUARANTINE / "english"
        self.q.mkdir(parents=True)
        (self.q / "Psalms.txt").write_text("PSALMS\n\n9:1 synthetic\n", encoding="utf-8")
        self.open = self.base / "english"
        self.open.mkdir()
        (self.open / "Psalms.txt").write_text("PSALMS\n\n9:1 synthetic\n", encoding="utf-8")

    def test_opt_in_only_replaces_an_unknown_licence(self):
        d = exports.distribution_for_path([self.open, self.open / "Psalms.txt"], None, owner_opt_in=True)
        self.assertEqual((d["distribution"], d["opt_in_applied"]), ("open", True))
        d = exports.distribution_for_path([self.open, self.open / "Psalms.txt"], None)
        self.assertEqual((d["distribution"], d["reasons"]), ("local_only", ["licence_unknown"]))
        d = exports.distribution_for_path(self.open / "Psalms.txt", "CC BY 4.0")
        self.assertEqual((d["distribution"], d["opt_in_applied"]), ("open", False))

    def test_opt_in_never_overrides_quarantine_tier_or_restriction(self):
        cases = {
            "supplied": ([self.q, self.q / "Psalms.txt"], {}),
            "tier": ([self.open / "Psalms.txt"], {"tier": 5}),
            "restricted": ([self.open / "Psalms.txt"], {"licence": "CC BY\u2011NC 4.0"}),
        }
        for name, (paths, kw) in cases.items():
            with self.subTest(case=name):
                lic = kw.pop("licence", None)
                d = exports.distribution_for_path(paths, lic, owner_opt_in=True, **kw)
                self.assertEqual(d["distribution"], "local_only")
                self.assertFalse(d["opt_in_applied"])
                self.assertTrue(d["details"])
                self.assertNotIn(str(self.base), json.dumps(d))

    def test_opt_in_never_overrides_a_resolved_quarantine(self):
        link = _symlink(self.q, self.base / "english-link", self)
        d = exports.distribution_for_path([link, link / "Psalms.txt"], None, owner_opt_in=True)
        self.assertEqual((d["distribution"], d["reasons"], d["opt_in_applied"]),
                         ("local_only", ["path_quarantined"], False))
        self.assertIn("resolved", d["details"][0]["detail"])


ENGLISH_PSALMS = ("PSALMS \u2014 SYNTHETIC SAINTS ENGLISH (TEST FIXTURE)\n1 January 2026\nSynthetic header line.\n\n\n"
                  "PSALMS 9\n\n9:1 zzenglishmarker nine one.\n9:2 zzenglishmarker nine two.\n")
ENGLISH_MARK = "nine one"          # quoted by the number check from verse 9:1 (an English fragment)


class EnglishPathCliTests(unittest.TestCase):
    """``english`` with the owner's opt-in (CTS_TRILINGUAL_ENGLISH_OPEN=1): a Saints English folder under a
    quarantine folder, as supplied or through a symlink, stays local-only (``cli.load_english_books`` applies
    ``exports.distribution_for_path`` to the folder given and the file read)."""

    @classmethod
    def setUpClass(cls):
        cls.base = _tmp("english")
        cls.exports = _exports(cls.base / "exports")
        cls.pack = _pack(cls.base / "pack", greek_marked=False)
        cls.q = cls.base / QUARANTINE / "english"
        cls.q.mkdir(parents=True)
        (cls.q / "Psalms.txt").write_text(ENGLISH_PSALMS, encoding="utf-8")
        cls.ok = cls.base / "english-open"
        cls.ok.mkdir()
        (cls.ok / "Psalms.txt").write_text(ENGLISH_PSALMS, encoding="utf-8")

    def _english(self, folder, *extra):
        out = _tmp("eng_out") / "out"
        code, so, err = _run(["english", "--book", "psalms", "--english-dir", folder, "--out", out,
                              "--exports-root", self.exports, "--pack-dir", self.pack, "--quiet"] + list(extra),
                             env={"CTS_TRILINGUAL_ENGLISH_OPEN": "1"})
        return code, err, out

    def test_opt_in_opens_an_open_folder(self):
        code, err, out = self._english(self.ok)
        self.assertEqual(code, 0, err)
        self.assertIn(ENGLISH_MARK, _all_text(out))

    def test_opt_in_never_opens_a_quarantined_folder(self):
        link = _symlink(self.q, self.base / "english-looks-open", self)
        for name, folder in (("supplied", self.q), ("resolved", link)):
            with self.subTest(path=name):
                code, err, out = self._english(folder)
                self.assertEqual(code, CLI.EXIT_USAGE, err)
                self.assertIn("quarantine", err)
                self.assertNotIn(ENGLISH_MARK, _all_text(out))
        code, err, out = self._english(link, "--include-local-only")
        self.assertEqual(code, 0, err)
        self.assertEqual(RP.read_run_marker(out)["mode"], "local_only")
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertTrue(any("local_only Saints English (psalms)" in n for n in man.get("notes", [])), man.get("notes"))


# ---------------------------------------------------------------------------------------------------
# Concordance pack gate
# ---------------------------------------------------------------------------------------------------

class PackGateLibraryTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.base = _tmp("packlib")
        cls.nc = _nc_pack(cls.base / "nc")
        cls.ok = _pack(cls.base / "ok", greek_marked=False)
        cls.exports = _exports(cls.base / "exports")

    def test_open_mode_leaves_the_stream_out_before_loading(self):
        pk = P.ConcordancePack(self.nc)
        g = pk.lang("greek")
        self.assertEqual((g.status, g.reason, g.postings_reason), ("missing_data", P.PACK_EXCLUDED, P.PACK_EXCLUDED))
        self.assertTrue(g.excluded)
        self.assertEqual((dict(g.lemmas), g.licence, dict(g.meta), g.books), ({}, "", {}, ()))
        self.assertEqual(g.rights["distribution"], "local_only")
        self.assertEqual(g.rights["reasons"], [P.PACK_RIGHTS_LICENCE])
        self.assertEqual(pk.lang("hebrew").distribution, "open")
        self.assertTrue(pk.lang("hebrew").present)
        self.assertNotIn(PACK_MARK, _dump(pk.info()))
        self.assertEqual(pk.info()["languages"]["greek"]["rights_reasons"], [P.PACK_RIGHTS_LICENCE])
        self.assertEqual([x["lang"] for x in pk.local_only_streams()], ["greek"])
        self.assertEqual(pk.rights()["greek"], {"distribution": "local_only", "used": False})
        self.assertEqual(pk.distribution, "open")                     # nothing local-only is held
        self.assertNotIn("greek", pk.present_languages)

    def test_local_mode_loads_and_labels(self):
        pk = P.ConcordancePack(self.nc, open_only=False)
        g = pk.lang("greek")
        self.assertTrue(g.present)
        self.assertEqual((g.distribution, g.licence), ("local_only", "CC BY-NC 4.0"))
        self.assertTrue(any(PACK_MARK in l.lemma.casefold() for l in g.lemmas.values()))
        self.assertEqual(pk.distribution, "local_only")
        self.assertEqual(pk.rights()["greek"], {"distribution": "local_only", "used": True})
        gated = pk.gated()
        self.assertTrue(gated.open_only)
        self.assertEqual(gated.lang("greek").reason, P.PACK_EXCLUDED)
        self.assertEqual(dict(gated.lang("greek").lemmas), {})
        self.assertIs(gated.lang("hebrew"), pk.lang("hebrew"))
        self.assertIs(P.open_pack(pk).lang("greek").excluded, True)
        self.assertIs(P.open_pack(gated), gated)

    def test_input_records(self):
        recs = {r["name"]: r for r in M.pack_inputs(P.ConcordancePack(self.nc))}
        g = recs["pack/greek"]
        self.assertEqual((g["sha256"], g["licence"], g["distribution"], g["used"]),
                         (None, None, "local_only", False))
        self.assertEqual(g["rights_reasons"], [P.PACK_RIGHTS_LICENCE])
        self.assertEqual(recs["pack/hebrew"]["distribution"], "open")
        recs = {r["name"]: r for r in M.pack_inputs(P.ConcordancePack(self.nc, open_only=False))}
        self.assertEqual((recs["pack/greek"]["distribution"], len(recs["pack/greek"]["sha256"])), ("local_only", 64))

    def test_licence_sources(self):
        """The file's own label, the manifest's entry for the file, every attribution licence; no label at all."""
        measured = {"schema": "saints-concordance-pack/v3"}
        cases = {
            "manifest": dict(manifest=dict(measured, licences={"saints-concordance-grc.json.gz": "CC BY\u2013NC-SA 4.0",
                                                                 "saints-concordance-heb.json.gz": "CC BY 4.0"})),
            "attribution": dict(payload={"attribution": [{"data": "x", "licence": "CC BY 4.0"},
                                                         {"data": "y", "license": "GPL (non\u2011commercial only)"}]}),
            "manifest_attribution": dict(manifest=dict(measured, attribution=[{"licence": "Not Public Domain"}])),
            "unlabelled": dict(payload={"licence": None}),
            "nd": dict(payload={"licence": "CC BY\u2212ND 4.0"}),
        }
        want = {"manifest": P.PACK_RIGHTS_LICENCE, "attribution": P.PACK_RIGHTS_LICENCE,
                "manifest_attribution": P.PACK_RIGHTS_LICENCE, "unlabelled": P.PACK_RIGHTS_UNKNOWN,
                "nd": P.PACK_RIGHTS_LICENCE}
        for name, spec in cases.items():
            with self.subTest(case=name):
                d = _pack(self.base / ("src_" + name), manifest=spec.get("manifest"))
                if spec.get("payload"):
                    _rewrite_payload(d, "grc", **spec["payload"])
                pk = P.ConcordancePack(d)
                self.assertIn(want[name], pk.lang("greek").rights["reasons"])
                self.assertEqual(pk.lang("greek").reason, P.PACK_EXCLUDED)
                if name != "manifest_attribution":
                    self.assertTrue(pk.lang("hebrew").present, name)

    def test_unusable_manifest_makes_every_stream_local(self):
        bad = {"bad_json": b"{broken", "list": b"[]", "licences_list": b'{"licences": ["CC BY 4.0"]}',
               "licence_int": b'{"licences": {"saints-concordance-grc.json.gz": 4}}',
               "attribution_str": b'{"attribution": "CC BY 4.0"}', "latin1": b'{"note": "caf\xe9"}'}
        for name, data in bad.items():
            with self.subTest(case=name):
                d = _pack(self.base / ("man_" + name))
                (d / "manifest.json").write_bytes(data)
                pk = P.ConcordancePack(d)
                self.assertTrue(pk.manifest_problem)
                for lang in ("greek", "hebrew", "latin"):
                    self.assertEqual(pk.lang(lang).reason, P.PACK_EXCLUDED, lang)
                    self.assertIn(P.PACK_RIGHTS_MANIFEST, pk.lang(lang).rights["reasons"])
                self.assertIn("manifest_problem", pk.info())
                local = P.ConcordancePack(d, open_only=False)
                self.assertTrue(local.lang("hebrew").present)
                self.assertEqual(local.lang("hebrew").distribution, "local_only")
        folder = _pack(self.base / "man_folder")
        (folder / "manifest.json").unlink()
        (folder / "manifest.json").mkdir()
        self.assertEqual(P.ConcordancePack(folder).lang("latin").reason, P.PACK_EXCLUDED)

    def test_absent_manifest_and_wrong_schema_unchanged(self):
        d = _pack(self.base / "noman", greek_marked=False)
        (d / "manifest.json").unlink()
        pk = P.ConcordancePack(d)
        self.assertIsNone(pk.manifest)
        self.assertIsNone(pk.manifest_problem)
        self.assertEqual(pk.distribution, "open")
        self.assertTrue(pk.lang("greek").present)
        w = _pack(self.base / "schema", greek_marked=False)
        _rewrite_payload(w, "grc", schema="something/else")
        with self.assertRaises(ValueError):
            P.ConcordancePack(w)

    def test_committed_pack_stays_open(self):
        pk = P.ConcordancePack()
        if not pk.present_languages:
            self.skipTest("no committed Concordance pack in this checkout")
        self.assertEqual(pk.local_only_streams(), [])
        self.assertEqual(pk.distribution, "open")
        for lang in pk.present_languages:
            self.assertEqual(pk.lang(lang).distribution, "open", lang)
        self.assertIsNone(pk.manifest_problem)

    def test_pack_folder_and_file_symlinks(self):
        q = _pack(self.base / QUARANTINE / "pack", greek_marked=False)
        link = _symlink(q, self.base / "pack-looks-open", self)
        pk = P.ConcordancePack(link)
        for lang in ("greek", "hebrew", "latin"):
            self.assertEqual(pk.lang(lang).reason, P.PACK_EXCLUDED, lang)
            self.assertEqual(pk.lang(lang).rights["reasons"], [P.PACK_RIGHTS_PATH])
        self.assertIn("resolved", pk.lang("greek").rights["details"][0]["detail"])
        named = _symlink(self.ok, self.base / "Quarantined" / "pack", self)          # supplied path marker
        self.assertEqual(P.ConcordancePack(named).lang("latin").rights["reasons"], [P.PACK_RIGHTS_PATH])
        mixed = _pack(self.base / "pack-file-link", greek_marked=False)
        target = self.base / QUARANTINE / "files" / "saints-concordance-grc.json.gz"
        target.parent.mkdir(parents=True)
        shutil.move(str(mixed / "saints-concordance-grc.json.gz"), str(target))
        _symlink(target, mixed / "saints-concordance-grc.json.gz", self)
        pk = P.ConcordancePack(mixed)
        self.assertEqual(pk.lang("greek").reason, P.PACK_EXCLUDED)
        self.assertTrue(pk.lang("hebrew").present)
        mlink = _pack(self.base / "pack-manifest-link", greek_marked=False)
        qman = self.base / QUARANTINE / "manifests" / "manifest.json"
        qman.parent.mkdir(parents=True)
        shutil.move(str(mlink / "manifest.json"), str(qman))
        _symlink(qman, mlink / "manifest.json", self)
        pk = P.ConcordancePack(mlink)
        self.assertEqual(pk.lang("latin").rights["reasons"], [P.PACK_RIGHTS_PATH])

    def test_caches_trained_locally_are_not_reused_open(self):
        cache = _tmp("pack_cache")
        local = P.ConcordancePack(self.nc, open_only=False)
        reader_local = exports.ExportsReader(self.exports, open_only=False)
        lem_local = L.Lemmatizer.build_or_load(reader_local, local, cache / "lem.json.gz")
        self.assertIn(PACK_MARK, _dump(lem_local.to_dict()))
        br_local = B.Bridge.build_or_load(local, cache / "bridge.json.gz")
        self.assertEqual(br_local.source["pack_rights"]["greek"], {"distribution": "local_only", "used": True})
        opened = P.ConcordancePack(self.nc)
        reader_open = exports.ExportsReader(self.exports, open_only=True)
        with mock.patch.object(L.Lemmatizer, "train", wraps=L.Lemmatizer.train) as tr:
            lem_open = L.Lemmatizer.build_or_load(reader_open, opened, cache / "lem.json.gz")
            self.assertTrue(tr.called, "a lemmatizer trained on a local-only stream was reused by an open run")
        self.assertNotIn(PACK_MARK, _dump(lem_open.to_dict()))
        self.assertNotIn("greek", lem_open.to_dict().get("tables", {}))
        with mock.patch.object(B.Bridge, "build", wraps=B.Bridge.build) as bd:
            br_open = B.Bridge.build_or_load(opened, cache / "bridge.json.gz")
            self.assertTrue(bd.called, "a bridge learnt from a local-only stream was reused by an open run")
        self.assertEqual(br_open.source["pack_rights"]["greek"], {"distribution": "local_only", "used": False})
        self.assertNotIn(PACK_MARK, _dump(br_open.to_dict()))
        # the rewritten caches hold nothing of the stream either
        self.assertNotIn(PACK_MARK, _all_text(cache))
        # an all-open pack's cache is reused (pack_rights trivial), including one written without pack_rights
        ok = P.ConcordancePack(self.ok)
        built = B.Bridge.build_or_load(ok, cache / "bridge-ok.json.gz")
        with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
            B.Bridge.build_or_load(ok, cache / "bridge-ok.json.gz")
        old = built.to_dict()
        old["source"] = {k: v for k, v in old["source"].items() if k != "pack_rights"}
        L.write_cache_bytes(cache / "bridge-old.json.gz", json.dumps(old, ensure_ascii=False).encode("utf-8"))
        with mock.patch.object(B.Bridge, "build", side_effect=AssertionError("rebuilt")):
            B.Bridge.build_or_load(ok, cache / "bridge-old.json.gz")
        self.assertFalse(P.same_cache_source(dict(old["source"]), B.source_info(opened)))


class PackGateCliTests(unittest.TestCase):
    """``python -m studio.trilingual`` over a pack with a CC BY-NC Greek stream."""

    @classmethod
    def setUpClass(cls):
        cls.base = _tmp("packcli")
        cls.exports = _exports(cls.base / "exports")
        cls.nc = _nc_pack(cls.base / "nc")
        cls.ok = _pack(cls.base / "ok", greek_marked=False)

    def _args(self, pack, cache=None):
        a = ["--exports-root", self.exports, "--pack-dir", pack, "--quiet"]
        return a + (["--cache-dir", cache] if cache is not None else [])

    def test_open_runs_refuse_the_pack_and_write_nothing_of_it(self):
        cache = self.base / "cache-open"
        for argv in (["compare", "--book", "psalms", "--chapter", "9-10"],
                     ["bridge", "build"], ["all", "--book", "psalms"]):
            with self.subTest(argv=argv):
                out = _tmp("open_" + argv[0]) / "out"
                code, so, err = _run(argv + ["--out", out] + self._args(self.nc, cache))
                self.assertEqual(code, CLI.EXIT_USAGE, err)
                self.assertIn("greek", err)
                self.assertIn("--include-local-only", err)
                self.assertNotIn(PACK_MARK, (so + err).casefold())
                self.assertNotIn(PACK_MARK, _all_text(out))
        self.assertNotIn(PACK_MARK, _all_text(cache))

    def test_cached_local_data_never_reaches_an_open_run(self):
        """A cache folder filled by a local run is refused by an open run over the same pack (the gate is before
        any cache is read); an open run over an open pack with that cache folder never shows the marker."""
        cache = self.base / "cache-shared"
        out = _tmp("local_first") / "out"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--include-local-only", "--out", out]
                             + self._args(self.nc, cache))
        self.assertEqual(code, 0, err)
        self.assertIn(PACK_MARK, _all_text(cache))
        out2 = _tmp("open_after") / "out"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out2]
                             + self._args(self.nc, cache))
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertNotIn(PACK_MARK, _all_text(out2))
        out3 = _tmp("open_ok") / "out"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out3]
                             + self._args(self.ok, cache))
        self.assertEqual(code, 0, err)
        self.assertNotIn(PACK_MARK, _all_text(out3))

    def test_local_mode_keeps_working_and_is_marked(self):
        out = _tmp("local") / "out"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--include-local-only",
                              "--out", out] + self._args(self.nc, self.base / "cache-local"))
        self.assertEqual(code, 0, err)
        self.assertEqual(RP.read_run_marker(out)["mode"], "local_only")
        self.assertTrue((out / RP.LOCAL_MARKER).is_file())
        text = _all_text(out)
        self.assertIn(PACK_MARK, text)
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertFalse(man["open_only"])
        self.assertTrue(any("local_only Concordance pack stream: greek" in n for n in man.get("notes", [])), man.get("notes"))
        g = next(x for x in man["inputs"] if x.get("name") == "pack/greek")
        self.assertEqual((g["distribution"], g["rights_reasons"]), ("local_only", [P.PACK_RIGHTS_LICENCE]))

    def test_malformed_pack_manifest_is_refused_open(self):
        d = _pack(self.base / "badman", greek_marked=True)
        (d / "manifest.json").write_text("{broken", encoding="utf-8")
        out = _tmp("badman") / "out"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + self._args(d))
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn(P.PACK_RIGHTS_MANIFEST, err)
        self.assertNotIn(PACK_MARK, _all_text(out))

    def test_quarantined_exports_root_is_refused_open_and_local_works(self):
        q = _exports(self.base / QUARANTINE / "exports")
        link = _symlink(q, self.base / "exports-looks-open", self)
        reader = exports.ExportsReader(link, open_only=True)
        self.assertTrue(reader.root_local_only)
        self.assertEqual(M.export_files(reader, "greek"), [])
        self.assertTrue(reader.info().get("exports_root_local_only"))
        out = _tmp("exq") / "out"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out,
                              "--exports-root", link, "--pack-dir", self.ok, "--quiet"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("quarantine", err)
        self.assertNotIn(fx.placeholder("greek", "psalms", 9, 1).casefold(), _all_text(out))
        out = _tmp("exq_local") / "out"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--include-local-only",
                              "--out", out, "--exports-root", link, "--pack-dir", self.ok, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertEqual(RP.read_run_marker(out)["mode"], "local_only")


# ---------------------------------------------------------------------------------------------------
# Sefaria licence manifests that cannot be used
# ---------------------------------------------------------------------------------------------------

BAD_MANIFESTS = {
    "bad_json": b"{broken",
    "int_top": b"42",
    "empty_object": b"{}",
    "section_not_list": b'{"kept": "Onkelos/onkelos_genesis_synthetic.json"}',
    "licence_int": b'{"files": [{"path": "Onkelos/onkelos_genesis_synthetic.json", "licence": 7}]}',
    "row_names_no_file": b'{"kept": [{"licence": "CC0"}]}',
    "row_not_object": b'{"kept": [1, 2]}',
    "latin1": b'{"files": [{"path": "Onkelos/onkelos_genesis_synthetic.json", "licence": "CC0 caf\xe9"}]}',
}


class SefariaManifestTests(unittest.TestCase):

    def _check_local(self, rec, case):
        self.assertEqual(rec.distribution, "local_only", case)
        self.assertIn(R.RIGHTS_MANIFEST_INVALID, rec.licence_decision["local_only_reasons"], case)
        self.assertTrue(any(d["code"] == R.RIGHTS_MANIFEST_INVALID and "cannot be used" in d["detail"]
                            for d in rec.licence_decision["local_only_details"]), case)

    def test_control_open_without_or_with_a_valid_manifest(self):
        d = _sefaria_tree(_tmp("sef_ok") / "targ")
        self.assertEqual(sefaria.load_file(d / SEF_FILE).distribution, "open")
        rep = sefaria.load_report(d)
        self.assertEqual([r.distribution for r in rep.records], ["open"])
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps(
            {"kept": [{"path": SEF_FILE.as_posix(), "licence": "CC0"}]}), encoding="utf-8")
        self.assertEqual(sefaria.load_file(d / SEF_FILE).distribution, "open")
        self.assertEqual(sefaria.load_report(d).invalid_manifests, [])
        (d / "LICENCE_MANIFEST.json").write_text('{"kept": []}', encoding="utf-8")          # valid: keeps nothing
        self.assertNotIn(R.RIGHTS_MANIFEST_INVALID,
                         sefaria.load_file(d / SEF_FILE).licence_decision.get("local_only_reasons", []))

    def test_both_entry_points_fail_closed(self):
        for case, data in BAD_MANIFESTS.items():
            for where in ("own", "ancestor"):
                with self.subTest(case=case, where=where):
                    d = _sefaria_tree(_tmp("sef_" + case) / "targ")
                    target = (d / "Onkelos") if where == "own" else d
                    (target / "LICENCE_MANIFEST.json").write_bytes(data)
                    self._check_local(sefaria.load_file(d / SEF_FILE), case)
                    self._check_local(R.load_version(d / SEF_FILE), case)
                    rep = sefaria.load_report(d)
                    self.assertEqual(len(rep.records), 1)
                    self._check_local(rep.records[0], case)
                    self.assertTrue(rep.invalid_manifests)
                    self.assertFalse(rep.coverage()["complete"])
                    self.assertTrue(any("cannot be used" in p for p in rep.problems()))
                    for rec in R.load_versions(d):
                        self._check_local(rec, case)

    def test_cli_open_import_and_list_keep_it_out(self):
        d = _sefaria_tree(_tmp("sef_cli") / "targ")
        (d / "LICENCE_MANIFEST.json").write_bytes(BAD_MANIFESTS["bad_json"])
        out = _tmp("sef_cli_out") / "out"
        code, so, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertNotIn(SEF_MARK, _all_text(out) + so.casefold())
        code, so, err = _run(["versions", "list", "--json", "--targum-dir", d, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertEqual(json.loads(so)["records"], [])
        code, so, err = _run(["versions", "list", "--json", "--include-local-only", "--targum-dir", d, "--quiet",
                              "--out", _tmp("sef_cli_list") / "out"])
        self.assertEqual(code, 0, err)
        recs = json.loads(so)["records"]
        self.assertEqual([r["distribution"] for r in recs], ["local_only"])
        local = _tmp("sef_cli_local") / "out"
        code, so, err = _run(["versions", "import", "--include-local-only", "--targum-dir", d, "--out", local,
                              "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertEqual(RP.read_run_marker(local)["mode"], "local_only")
        self.assertIn(R.RIGHTS_MANIFEST_INVALID.casefold(), _all_text(local))


# ---------------------------------------------------------------------------------------------------
# Loader paths through symlinks
# ---------------------------------------------------------------------------------------------------

class LoaderSymlinkTests(unittest.TestCase):

    def setUp(self):
        self.base = _tmp("loaders")

    def test_targum_dir_link_into_quarantine(self):
        q = _sefaria_tree(self.base / QUARANTINE / "targ")
        link = _symlink(q, self.base / "04_Tier4_Aramaic_Targums_Open", self)
        for rec in [sefaria.load_file(link / SEF_FILE)] + list(sefaria.load_report(link).records) + \
                R.load_versions(link):
            self.assertEqual(rec.distribution, "local_only")
            self.assertIn(R.RIGHTS_PATH, rec.licence_decision["local_only_reasons"])
        reg = R.VersionRegistry.from_paths(targum_dir=link)
        self.assertEqual(reg.records(open_only=True), [])
        out = _tmp("targ_cli") / "out"
        code, so, err = _run(["versions", "import", "--targum-dir", link, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertNotIn(SEF_MARK, _all_text(out))
        # the other way round: a quarantine-named link to an open folder is local as supplied
        ok = _sefaria_tree(self.base / "open-targ")
        named = _symlink(ok, self.base / "Quarantined" / "targ", self)
        self.assertEqual(sefaria.load_file(named / SEF_FILE).distribution, "local_only")
        self.assertEqual(sefaria.load_file(ok / SEF_FILE).distribution, "open")

    def test_sword_zip_link(self):
        real = _rawtext_zip(self.base / QUARANTINE / "Synth.zip", "DistributionLicense=Public Domain", SWORD_MARK)
        ok = _rawtext_zip(self.base / "open" / "Synth.zip", "DistributionLicense=Public Domain", SWORD_MARK)
        self.assertEqual(R.load_version(ok).distribution, "open")
        link = _symlink(real, self.base / "open" / "Linked.zip", self)
        rec = R.load_version(link)
        self.assertEqual(rec.distribution, "local_only")
        self.assertIn(R.RIGHTS_PATH, rec.licence_decision["local_only_reasons"])

    def test_tsv_and_textfabric_links(self):
        q = self.base / QUARANTINE / "v.tsv"
        q.parent.mkdir(parents=True)
        q.write_text("#title: T\n#language: syc\n#numbering: KJV\n#licence: CC BY 4.0\nJohn 1:1\t%s\n" % TSV_MARK,
                     encoding="utf-8")
        ok = self.base / "open.tsv"
        shutil.copy(q, ok)
        self.assertEqual(R.load_version(ok).distribution, "open")
        link = _symlink(q, self.base / "linked.tsv", self)
        rec = R.load_version(link)
        self.assertEqual(rec.distribution, "local_only")
        self.assertIn(R.RIGHTS_PATH, rec.licence_decision["local_only_reasons"])
        tf = self.base / QUARANTINE / "tf"
        tf.mkdir(parents=True)
        for name, text in {
            "otype.tf": "@node\n@valueType=str\n@writtenBy=test\n\n1-2\tword\n3\tbook\n4\tchapter\n5\tverse\n",
            "oslots.tf": "@edge\n@valueType=str\n\n3\t1-2\n1-2\n1-2\n",
            "book.tf": "@node\n@valueType=str\n\n3\tReges_I\n",
            "chapter.tf": "@node\n@valueType=int\n\n4\t2\n",
            "verse.tf": "@node\n@valueType=int\n\n5\t1\n",
            "g_word_utf8.tf": "@node\n@valueType=str\n\nא\nב\n",
            "trailer_utf8.tf": "@node\n@valueType=str\n\n \n׃\n",
        }.items():
            (tf / name).write_text(text, encoding="utf-8")
        tlink = _symlink(tf, self.base / "tf-looks-open", self)
        rec = R.load_version(tlink, licence="Public Domain")
        self.assertEqual(rec.distribution, "local_only")
        self.assertIn(R.RIGHTS_PATH, rec.licence_decision["local_only_reasons"])


# ---------------------------------------------------------------------------------------------------
# Round 2: verifier findings
# ---------------------------------------------------------------------------------------------------

UNK_WITNESS, UNK_READING = "ZZUNKWIT", "zzunkmark"


def _exports_with_witness(root: Path, licence: str) -> Path:
    """The Psalms 9-10 synthetic tree plus one apparatus witness labelled ``licence`` whose reading carries
    ``UNK_READING`` in Psalms 9:1 (Greek)."""
    fx.psalms_9_10_tree(root)
    p = fx.chapter_path(root, "greek", "psalms", 9)
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    d["apparatus_witnesses"].append({"siglum": UNK_WITNESS, "title": "Synthetic witness", "license": licence,
                                     "tier": 2})
    v = d["verses"][0]
    v.setdefault("witness_readings", {})[UNK_WITNESS] = "%s reading" % UNK_READING
    v["apparatus_witnesses"] = [UNK_WITNESS]
    v["apparatus"] = [fx.apparatus_unit("x", [d["admitted_witnesses"][0]["siglum"]], [(UNK_READING, [UNK_WITNESS])])]
    Path(p).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    return root


class UnknownStatusTests(unittest.TestCase):
    """A label naming an open licence and stating its status as unknown stays local (as on 0ba6960), through the
    actual ``versions import`` and ``compare`` entry points."""

    def test_versions_import_keeps_an_unknown_status_label_out(self):
        for lab in ("Public Domain (status unknown)", "CC0 / unknown", "unknown / CC BY 4.0"):
            with self.subTest(label=lab):
                d = _sefaria_tree(_tmp("unk_sef") / "targ", lab)
                self.assertEqual(sefaria.load_file(d / SEF_FILE).distribution, "local_only")
                self.assertEqual([r.distribution for r in R.load_versions(d)], ["local_only"])
                out = _tmp("unk_sef_out") / "out"
                code, so, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
                self.assertEqual(code, 0, err)
                self.assertNotIn(SEF_MARK, _all_text(out) + so.casefold())

    def test_compare_keeps_an_unknown_status_witness_out(self):
        base = _tmp("unk_wit")
        root = _exports_with_witness(base / "exports", "CC BY 4.0 (licence status unknown)")
        pk = _pack(base / "pack", greek_marked=False)
        out = base / "out"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out,
                              "--exports-root", root, "--pack-dir", pk, "--quiet"])
        self.assertEqual(code, 0, err)
        text = _all_text(out)
        self.assertTrue(text)
        self.assertNotIn(UNK_READING, text)
        self.assertNotIn(UNK_WITNESS.casefold(), text)
        local = base / "out-local"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", local,
                              "--include-local-only", "--exports-root", root, "--pack-dir", pk, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertEqual(RP.read_run_marker(local)["mode"], "local_only")
        self.assertIn(UNK_READING, _all_text(local))


class PackLabelsAnywhereTests(unittest.TestCase):
    """An NC label anywhere in the pack's own licence metadata (any key spelling / case / depth, attribution in
    any shape, manifest maps keyed by a './' or case variant of the file name, duplicate keys) closes the stream."""

    MEASURED = {"schema": "saints-concordance-pack/v3"}
    NC = "CC BY-NC 4.0"

    def cases(self):
        m = self.MEASURED
        return {
            "payload licence + license": dict(payload={"licence": "CC BY 4.0", "license": self.NC}),
            "payload Licence (case)": dict(payload={"licence": None, "Licence": self.NC}),
            "payload rights": dict(payload={"rights": self.NC}),
            "payload licence object": dict(payload={"licence": {"id": "CC BY 4.0", "note": "non-commercial use only"}}),
            "attribution strings": dict(payload={"attribution": ["Greek lemmas: synthetic corpus, CC BY-NC-SA 4.0"]}),
            "attribution object": dict(payload={"attribution": {"source": "synthetic", "licence": self.NC}}),
            "attribution licence '' + license": dict(payload={"attribution": [{"data": "x", "licence": "",
                                                                                "license": self.NC}]}),
            "attribution rights": dict(payload={"attribution": [{"data": "x", "rights": self.NC}]}),
            "attribution licence_note": dict(payload={"attribution": [{"data": "x", "licence": "CC BY 4.0",
                                                                         "licence_note": "no commercial use"}]}),
            "manifest licenses (US)": dict(manifest=dict(m, licenses={"saints-concordance-grc.json.gz": self.NC})),
            "manifest top-level licence": dict(manifest=dict(m, licence=self.NC)),
            "manifest key ./file": dict(manifest=dict(m, licences={"./saints-concordance-grc.json.gz": self.NC})),
            "manifest key case": dict(manifest=dict(m, licences={"Saints-Concordance-GRC.json.gz": self.NC})),
            "manifest files{name:{licence}}": dict(manifest=dict(m, files={"saints-concordance-grc.json.gz":
                                                                             {"licence": self.NC}})),
            "manifest lex file only": dict(manifest=dict(m, licences={"saints-concordance-grc-lex.json.gz": self.NC})),
        }

    def test_library_gate(self):
        base = _tmp("pk_any")
        for name, spec in self.cases().items():
            with self.subTest(case=name):
                d = _pack(base / name.replace(" ", "_").replace("/", "_").replace("{", "").replace("}", "")
                          .replace(":", "").replace("'", "").replace("+", "and").replace("(", "").replace(")", ""),
                          manifest=spec.get("manifest"))
                if spec.get("payload"):
                    _rewrite_payload(d, "grc", **spec["payload"])
                pk = P.ConcordancePack(d)
                g = pk.lang("greek")
                self.assertEqual(g.reason, P.PACK_EXCLUDED, (name, g.rights))
                self.assertEqual(g.distribution, "local_only")
                self.assertNotIn(PACK_MARK, _dump(pk.info()))
                if "top-level" not in name:
                    self.assertTrue(pk.lang("hebrew").present, name)
                local = P.ConcordancePack(d, open_only=False)
                self.assertEqual(local.lang("greek").distribution, "local_only")
                self.assertTrue(local.lang("greek").present)

    def test_other_files_and_benign_metadata_do_not_close(self):
        m = self.MEASURED
        d = _pack(_tmp("pk_benign") / "p", greek_marked=False,
                  manifest=dict(m, licences={"saints-concordance-grc.json.gz": "CC BY 4.0",
                                             "saints-concordance-hubs.json.gz": self.NC,
                                             "saints-concordance-decoder.js": "MIT (Saints.Bible code)"},
                                files={"grc": "saints-concordance-grc.json.gz"},
                                attribution=[{"data": "Brief glosses (Gloss column only)", "source": "synthetic",
                                              "licence": "CC BY 4.0"}]))
        _rewrite_payload(d, "grc", licence_checked=True, changes="Changes made: only content words indexed")
        pk = P.ConcordancePack(d)
        self.assertEqual(pk.local_only_streams(), [])
        self.assertTrue(pk.lang("greek").present)

    def test_duplicate_keys_close(self):
        base = _tmp("pk_dup")
        d = _pack(base / "man", greek_marked=True)
        (d / "manifest.json").write_text('{"schema": "saints-concordance-pack/v3", "licence": "CC BY-NC 4.0", '
                                         '"licence": "CC BY 4.0"}', encoding="utf-8")
        pk = P.ConcordancePack(d)
        self.assertIn("more than once", pk.manifest_problem)
        self.assertEqual(pk.lang("greek").reason, P.PACK_EXCLUDED)
        d2 = _pack(base / "payload", greek_marked=True)
        p = d2 / "saints-concordance-grc.json.gz"
        text = gzip.decompress(p.read_bytes()).decode("utf-8")
        text = text.replace('"licence": "CC BY 4.0"', '"licence": "CC BY-NC 4.0", "licence": "CC BY 4.0"', 1)
        self.assertIn('"licence": "CC BY-NC 4.0", "licence"', text)
        p.write_bytes(gzip.compress(text.encode("utf-8")))
        pk2 = P.ConcordancePack(d2)
        self.assertEqual(pk2.lang("greek").reason, P.PACK_EXCLUDED)
        self.assertIn(P.PACK_RIGHTS_METADATA, pk2.lang("greek").rights["reasons"])

    def test_cli_refuses_each_shape(self):
        base = _tmp("pk_any_cli")
        ex = _exports(base / "exports")
        for name in ("payload licence + license", "attribution strings", "manifest key ./file",
                     "manifest files{name:{licence}}"):
            with self.subTest(case=name):
                spec = self.cases()[name]
                d = _pack(base / ("p%d" % len(name)), manifest=spec.get("manifest"))
                if spec.get("payload"):
                    _rewrite_payload(d, "grc", **spec["payload"])
                out = base / ("out%d" % len(name))
                code, so, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out,
                                      "--exports-root", ex, "--pack-dir", d, "--quiet"])
                self.assertEqual(code, CLI.EXIT_USAGE, err)
                self.assertIn("--include-local-only", err)
                self.assertNotIn(PACK_MARK, _all_text(out) + so.casefold() + err.casefold())


class SefariaResolvedChainTests(unittest.TestCase):
    """A Sefaria folder or file reached through a symlink (a junction on Windows) is governed by the manifests
    above its REAL location too: a malformed ancestor manifest, an NC row, an exclusion."""

    MANIFESTS = {
        "broken": b"{broken",
        "nc_row": json.dumps({"files": [{"path": SEF_FILE.as_posix(), "licence": "CC BY-NC 4.0"}]}).encode(),
        "excluded": json.dumps({"kept": [], "excluded": [{"path": SEF_FILE.as_posix(), "reason": "NC"}]}).encode(),
    }

    def test_folder_and_file_links(self):
        for case, data in self.MANIFESTS.items():
            with self.subTest(case=case):
                base = _tmp("sef_chain_" + case)
                root = _sefaria_tree(base / "owner" / "targ")
                (root / "LICENCE_MANIFEST.json").write_bytes(data)
                self.assertEqual(sefaria.load_file(root / SEF_FILE).distribution, "local_only")
                link = _symlink(root / "Onkelos", base / "elsewhere" / "Onkelos-link", self)
                flink = _symlink(root / SEF_FILE, base / "elsewhere2" / SEF_FILE.name, self)
                recs = [sefaria.load_file(link / SEF_FILE.name), sefaria.load_file(flink),
                        R.load_version(link / SEF_FILE.name)]
                recs += list(sefaria.load_report(link).records) + list(R.load_versions(link))
                recs += list(sefaria.load_report(flink.parent).records)
                for rec in recs:
                    self.assertEqual(rec.distribution, "local_only", (case, rec.licence_decision))
                out = base / "out"
                code, so, err = _run(["versions", "import", "--targum-dir", link, "--out", out, "--quiet"])
                self.assertEqual(code, 0, err)
                self.assertNotIn(SEF_MARK, _all_text(out) + so.casefold())
                local = base / "out-local"
                code, so, err = _run(["versions", "import", "--include-local-only", "--targum-dir", link,
                                      "--out", local, "--quiet"])
                self.assertEqual(code, 0, err)
                self.assertEqual(RP.read_run_marker(local)["mode"], "local_only")
                self.assertIn(SEF_MARK, _all_text(local))

    def test_valid_open_manifest_through_a_link_stays_open(self):
        base = _tmp("sef_chain_ok")
        root = _sefaria_tree(base / "owner" / "targ")
        (root / "LICENCE_MANIFEST.json").write_text(json.dumps(
            {"kept": [{"path": SEF_FILE.as_posix(), "licence": "CC0"}]}), encoding="utf-8")
        link = _symlink(root / "Onkelos", base / "elsewhere" / "Onkelos-link", self)
        rec = sefaria.load_file(link / SEF_FILE.name)
        self.assertEqual(rec.distribution, "open", rec.licence_decision)
        prov = rec.edition["provenance"]["manifests"][0]
        self.assertEqual(prov["relative_path"], SEF_FILE.as_posix())
        self.assertIn("reached_through", prov)
        rep = sefaria.load_report(link)
        self.assertEqual([r.distribution for r in rep.records], ["open"])
        self.assertTrue(rep.complete, rep.problems())


class SefariaManifestEvidenceTests(unittest.TestCase):
    """Rows that contradict each other, duplicate keys, manifest-level licence fields, auxiliary licence fields."""

    F = SEF_FILE.as_posix()

    def _tree(self, manifest_text: str, licence: str = "CC0") -> Path:
        d = _sefaria_tree(_tmp("sef_ev") / "targ", licence)
        (d / "LICENCE_MANIFEST.json").write_text(manifest_text, encoding="utf-8")
        return d

    def _all_local(self, d: Path, case: str) -> sefaria.LoadReport:
        self.assertEqual(sefaria.load_file(d / SEF_FILE).distribution, "local_only", case)
        rep = sefaria.load_report(d)
        self.assertEqual([r.distribution for r in rep.records], ["local_only"], case)
        out = _tmp("sef_ev_out") / "out"
        code, so, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertNotIn(SEF_MARK, _all_text(out) + so.casefold(), case)
        return rep

    def test_contradicting_rows(self):
        f, name = self.F, SEF_FILE.name
        cases = {
            "basename NC row": {"files": [{"path": f, "licence": "CC0"}, {"path": name, "licence": "CC BY-NC 4.0"}]},
            "title NC row": {"files": [{"path": f, "licence": "CC0"},
                                       {"title": "Onkelos Genesis", "versionTitle": "Synthetic Edition",
                                        "licence": "CC BY-NC 4.0"}]},
            "excluded by basename": {"files": [{"path": f, "licence": "CC0"}],
                                     "excluded": [{"path": name, "reason": "NC"}]},
        }
        for case, man in cases.items():
            with self.subTest(case=case):
                rep = self._all_local(self._tree(json.dumps(man)), case)
                self.assertTrue(rep.contradicting_rows, case)
                self.assertFalse(rep.complete)
                self.assertTrue(any("restriction-only" in p for p in rep.problems()), rep.problems())
                self.assertTrue(any("restriction-only" in r["reason"] for r in rep.unmatched_rows), rep.unmatched_rows)

    def test_duplicate_keys_make_the_manifest_invalid(self):
        f = self.F
        for case, text in {
            "files twice": '{"files": [{"path": "%s", "licence": "CC BY-NC 4.0"}], "files": [{"path": "%s", '
                           '"licence": "CC0"}]}' % (f, f),
            "licence twice": '{"files": [{"path": "%s", "licence": "CC BY-NC 4.0", "licence": "CC0"}]}' % f,
            "Licence and licence": '{"files": [{"path": "%s", "Licence": "CC BY-NC 4.0", "licence": "CC0"}]}' % f,
        }.items():
            with self.subTest(case=case):
                rep = self._all_local(self._tree(text), case)
                self.assertTrue(rep.invalid_manifests)
                self.assertIn(R.RIGHTS_MANIFEST_INVALID, rep.records[0].licence_decision["local_only_reasons"])

    def test_manifest_level_licence_fields(self):
        f = self.F
        for case, man in {
            "licence NC, row without": {"licence": "CC BY-NC 4.0", "files": [{"path": f}]},
            "default_licence NC, row CC0": {"default_licence": "CC BY-NC 4.0", "files": [{"path": f, "licence": "CC0"}]},
            "licence unknown": {"license": "unknown", "files": [{"path": f, "licence": "CC0"}]},
            "terms restriction": {"terms": "non-commercial use only", "files": [{"path": f, "licence": "CC0"}]},
        }.items():
            with self.subTest(case=case):
                self._all_local(self._tree(json.dumps(man)), case)
        d = self._tree(json.dumps({"licence": "CC0", "note": "checked 30 Nov 2026",
                                   "files": [{"path": f, "licence": "CC0"}]}))
        self.assertEqual(sefaria.load_file(d / SEF_FILE).distribution, "open")

    def test_auxiliary_licence_fields(self):
        f = self.F
        row = {"title": "Onkelos Genesis", "versionTitle": "Synthetic Edition", "relative_path": f, "license": "CC0"}
        for extra in ({"licence_checked": True}, {"licence_notes": ["checked by owner", "2026-11-30"]},
                      {"license_details": {"url": "https://example.org/cc0"}}, {"licence_reviewed": None}):
            with self.subTest(extra=extra):
                d = self._tree(json.dumps({"kept": [dict(row, **extra)], "excluded": []}))
                rec = sefaria.load_file(d / SEF_FILE)
                self.assertEqual(rec.distribution, "open", rec.licence_decision)
                self.assertEqual(sefaria.load_report(d).invalid_manifests, [])
        for extra in ({"licence_notes": ["non-commercial use only"]}, {"terms": "CC0, but no commercial use"},
                      {"license_details": {"url": "https://example.org", "note": "CC BY-NC 4.0"}}):
            with self.subTest(extra=extra):
                self._all_local(self._tree(json.dumps({"kept": [dict(row, **extra)], "excluded": []})), str(extra))
        d = self._tree(json.dumps({"kept": [dict(row, licence=["CC0", "CC BY-NC"])]}))
        self.assertTrue(sefaria.load_report(d).invalid_manifests)        # a licence field proper must be a label


class SwordNotesTests(unittest.TestCase):

    def test_conf_notes_restrict_but_never_open(self):
        base = _tmp("sword_notes")
        cases = {
            "DistributionLicense=Public Domain\nDistributionNotes=non-commercial use only": "local_only",
            "DistributionLicense=Public Domain\nCopyright=Copyright 2001 Synthetic Society": "local_only",
            "DistributionLicense=Public Domain\nShortCopyright=(c) 2001 Synthetic Society": "local_only",
            "DistributionLicense=Public Domain\nDistributionLicense=CC BY-NC 4.0": "local_only",
            "DistributionLicense=CC BY-N.C. 4.0": "local_only",
            "DistributionLicense=Public Domain\nCopyright=Public Domain": "open",
            "DistributionLicense=Public Domain\nDistributionNotes=Use the KJV versification": "open",
            "DistributionLicense=Public Domain": "open",
        }
        for i, (conf, want) in enumerate(cases.items()):
            with self.subTest(conf=conf):
                z = _rawtext_zip(base / ("m%d" % i) / "Synth.zip", conf, SWORD_MARK)
                rec = R.load_version(z)
                self.assertEqual(rec.distribution, want, rec.licence_decision)


class FreshResolutionTests(unittest.TestCase):
    """Gate decisions resolve paths afresh: a link retargeted into quarantine between two runs in one process is
    caught by the second run."""

    def test_retargeted_pack_link(self):
        base = _tmp("retarget")
        ex = _exports(base / "exports")
        openpk = _pack(base / "openpk", greek_marked=False)
        qpk = _pack(base / QUARANTINE / "qpk", greek_marked=True)
        link = _symlink(openpk, base / "pklink", self)
        self.assertFalse(exports.path_is_local_only(link))
        argv = ["compare", "--book", "psalms", "--chapter", "9", "--exports-root", ex, "--pack-dir", link, "--quiet"]
        code, _o, err = _run(argv + ["--out", base / "out1"])
        self.assertEqual(code, 0, err)
        os.unlink(link)
        os.symlink(str(qpk), str(link), target_is_directory=True)
        self.assertTrue(exports.path_is_local_only(link))
        code, so, err = _run(argv + ["--out", base / "out2"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertNotIn(PACK_MARK, _all_text(base / "out2") + so.casefold())


# ---------------------------------------------------------------------------------------------------
# Round 3: verifier findings
# ---------------------------------------------------------------------------------------------------

def _manifest_entries(folder: Path) -> "list[str]":
    """The licence-manifest names a folder really holds, read from its directory entries: on a case-insensitive
    volume two case spellings of one name are one entry (``os.path.samefile`` is not relied on: some FUSE file
    systems give the two spellings different inode numbers)."""
    return sorted(n for n in os.listdir(folder) if n.casefold() in ("licence_manifest.json", "license_manifest.json"))


class SeveralSefariaManifestsTests(unittest.TestCase):
    """Every licence manifest in a folder applies (LICENCE_ / LICENSE_ / case variants side by side): a malformed,
    empty, too deeply nested, NC or excluding one beside a valid CC0 manifest makes the record local_only, through
    load_file, load_report, registry.load_versions and ``versions import`` in open mode."""

    F = SEF_FILE.as_posix()

    def _tree(self, name: str) -> Path:
        return _sefaria_tree(_tmp("sef_several") / name / "targ")

    def _check(self, d: Path, case: str, invalid: bool) -> sefaria.LoadReport:
        self.assertEqual(sefaria.load_file(d / SEF_FILE).distribution, "local_only", case)
        rep = sefaria.load_report(d)
        self.assertEqual([r.distribution for r in rep.records], ["local_only"], case)
        self.assertEqual([r.distribution for r in R.load_versions(d)], ["local_only"], case)
        self.assertEqual(bool(rep.invalid_manifests), invalid, case)
        if invalid:
            self.assertIn(R.RIGHTS_MANIFEST_INVALID, rep.records[0].licence_decision["local_only_reasons"])
        out = _tmp("sef_several_out") / "out"
        code, so, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertNotIn(SEF_MARK, _all_text(out) + so.casefold(), case)
        return rep

    def test_second_manifest_in_the_same_folder_is_read(self):
        ok = json.dumps({"files": [{"path": self.F, "licence": "CC0"}]})
        cases = [
            ("malformed LICENSE_ beside LICENCE_", ".", {"LICENSE_MANIFEST.json": b"{bad"}, True),
            ("NC row in LICENSE_", ".", {"LICENSE_MANIFEST.json": json.dumps(
                {"files": [{"path": self.F, "licence": "CC BY-NC 4.0"}]}).encode()}, False),
            ("malformed lower-case licence_manifest.json", ".", {"licence_manifest.json": b"{bad"}, True),
            ("Licence_Manifest.json excluding the file", ".", {"Licence_Manifest.json": json.dumps(
                {"excluded": [{"path": self.F, "reason": "NC"}]}).encode()}, False),
            ("empty LICENSE_ in the file's own folder", "Onkelos", {"LICENSE_MANIFEST.json": b""}, True),
        ]
        for case, where, extra, invalid in cases:
            with self.subTest(case=case):
                d = self._tree(case.split()[0] + str(len(where)))
                own = d / where
                (own / "LICENCE_MANIFEST.json").write_text(
                    ok if where == "." else json.dumps({"files": [{"path": SEF_FILE.name, "licence": "CC0"}]}),
                    encoding="utf-8")
                for name, data in extra.items():
                    (own / name).write_bytes(data)
                (name, data), = extra.items()
                entries = _manifest_entries(own)
                if name.casefold() != "licence_manifest.json":
                    # LICENSE_ beside LICENCE_: two names on every file system
                    self.assertEqual(len(entries), 2, entries)
                if len(entries) == 2:
                    rep = self._check(d, case, invalid)
                    self.assertTrue(rep.several_manifests, case)
                    self.assertFalse(rep.complete)
                    self.assertTrue(any("licence manifests" in p for p in rep.problems()), rep.problems())
                    prov = rep.records[0].edition["provenance"]["manifests"]
                    self.assertEqual(len(prov), 2, prov)
                else:
                    # a case-insensitive volume (NTFS, APFS / HFS+ default, a casefold folder): the case variant is
                    # the same file, so the restrictive bytes replaced the CC0 ones -- one effective manifest
                    self.assertEqual(len(entries), 1, entries)
                    self.assertEqual((own / entries[0]).read_bytes(), data, case)
                    self._check_one_effective(d, case, invalid)

    def test_case_variant_on_a_case_insensitive_volume_is_one_restrictive_manifest(self):
        """What a case-insensitive volume leaves when 'licence_manifest.json' / 'Licence_Manifest.json' is written
        beside 'LICENCE_MANIFEST.json' (one file, the later bytes): the record is still local_only, from one
        manifest, with no several-manifests report.  Built directly, so case-sensitive CI covers the same branch."""
        rows = [("malformed lower-case licence_manifest.json", b"{bad", True),
                ("Licence_Manifest.json excluding the file", json.dumps(
                    {"excluded": [{"path": self.F, "reason": "NC"}]}).encode(), False)]
        for case, data, invalid in rows:
            with self.subTest(case=case):
                d = self._tree("one_" + case.split()[0])
                (d / "LICENCE_MANIFEST.json").write_bytes(data)
                self.assertEqual(_manifest_entries(d), ["LICENCE_MANIFEST.json"])
                self._check_one_effective(d, case, invalid)

    def _check_one_effective(self, d: Path, case: str, invalid: bool) -> None:
        rep = self._check(d, case, invalid)
        self.assertFalse(rep.several_manifests, case)
        prov = rep.records[0].edition["provenance"]["manifests"]
        self.assertEqual(len(prov), 1, prov)

    def test_too_deeply_nested_manifest_is_invalid(self):
        d = self._tree("deep")
        (d / "LICENCE_MANIFEST.json").write_text("[" * 100000 + "]" * 100000, encoding="utf-8")
        self._check(d, "deeply nested", True)

    def test_two_identical_valid_manifests_stay_open_but_are_reported(self):
        d = self._tree("twins")
        ok = json.dumps({"files": [{"path": self.F, "licence": "CC0"}]})
        (d / "LICENCE_MANIFEST.json").write_text(ok, encoding="utf-8")
        (d / "LICENSE_MANIFEST.json").write_text(ok, encoding="utf-8")
        self.assertEqual(sefaria.load_file(d / SEF_FILE).distribution, "open")
        rep = sefaria.load_report(d)
        self.assertEqual([r.distribution for r in rep.records], ["open"])
        self.assertEqual(len(rep.several_manifests), 1)
        self.assertFalse(rep.complete)


class DotDotAfterLinkTests(unittest.TestCase):
    """'<link>/../x' opens the link target's sibling: the quarantine markers are checked on that path, not on the
    lexical abspath (which removes '..' before the link is followed)."""

    def setUp(self):
        self.base = _tmp("dotdot")
        (self.base / QUARANTINE / "sub").mkdir(parents=True)
        self.link = _symlink(self.base / QUARANTINE / "sub", self.base / "link", self)

    def test_gate_paths(self):
        p = self.link / ".." / "targ"
        self.assertNotIn(QUARANTINE.casefold(), os.path.abspath(str(p)).casefold())
        self.assertTrue(exports.path_is_local_only(p))
        self.assertTrue(exports.path_is_local_only(exports.gate_paths(p)))
        self.assertTrue(exports.path_is_local_only([str(self.base / "open"), str(p)]))

    def test_sefaria_entry_points_and_cli(self):
        _sefaria_tree(self.base / QUARANTINE / "targ")
        for decoy in (False, True):
            with self.subTest(open_decoy_at_the_lexical_path=decoy):
                if decoy:
                    _sefaria_tree(self.base / "targ")            # an open copy where abspath points
                d = self.link / ".." / "targ"
                recs = [sefaria.load_file(d / SEF_FILE)] + list(sefaria.load_report(d).records) + R.load_versions(d)
                for rec in recs:
                    self.assertEqual(rec.distribution, "local_only")
                    self.assertIn(R.RIGHTS_PATH, rec.licence_decision["local_only_reasons"])
                out = _tmp("dotdot_out") / "out"
                code, so, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
                self.assertEqual(code, 0, err)
                self.assertNotIn(SEF_MARK, _all_text(out) + so.casefold())

    def test_sword_and_tsv(self):
        _rawtext_zip(self.base / QUARANTINE / "Synth.zip", "DistributionLicense=Public Domain", SWORD_MARK)
        rec = R.load_version(self.link / ".." / "Synth.zip")
        self.assertEqual(rec.distribution, "local_only")
        self.assertIn(R.RIGHTS_PATH, rec.licence_decision["local_only_reasons"])
        (self.base / QUARANTINE / "v.tsv").write_text(
            "#title: T\n#language: syc\n#numbering: KJV\n#licence: CC BY 4.0\nJohn 1:1\t%s\n" % TSV_MARK, encoding="utf-8")
        self.assertEqual(R.load_version(self.link / ".." / "v.tsv").distribution, "local_only")


class LemmatizerFingerprintTests(unittest.TestCase):
    """An open fingerprint never counts or digests export files that are local-only by their path (supplied or
    resolved), and an open lemmatizer cache trained on a file that has since become local-only is rebuilt."""

    def _summary(self, out: Path):
        d = json.loads((out / "bridge" / "bridge-summary.json").read_text(encoding="utf-8"))
        lem = d.get("lemmatizer") or {}
        return lem.get("fingerprint") or {}, {l: (lem.get("stats", {}).get(l) or {}).get("training_verses")
                                              for l in ("greek", "hebrew", "latin")}

    def test_quarantined_book_folder(self):
        base = _tmp("fingerprint")
        ex = _exports(base / "exports")
        pk = _pack(base / "pk", greek_marked=False)
        cache = base / "cache"
        argv = ["bridge", "build", "--exports-root", ex, "--pack-dir", pk, "--cache-dir", cache, "--quiet"]
        code, _o, err = _run(argv + ["--out", base / "outA"])
        self.assertEqual(code, 0, err)
        fpA, statsA = self._summary(base / "outA")
        self.assertGreater(fpA["exports"]["latin"]["files"], 0)
        # the owner quarantines the Latin Psalms and leaves a link where the folder was
        lat = Path(fx.chapter_path(ex, "latin", "psalms", 9)).parent
        moved = base / QUARANTINE / "lat" / lat.name
        moved.parent.mkdir(parents=True)
        shutil.move(str(lat), str(moved))
        _symlink(moved, lat, self)
        reader = exports.ExportsReader(ex)
        fp = L.fingerprint(reader, P.ConcordancePack(pk))
        self.assertEqual(fp["exports"]["latin"]["files"], 0)
        local = L.fingerprint(exports.ExportsReader(ex, open_only=False), P.ConcordancePack(pk, open_only=False))
        self.assertEqual(local["exports"]["latin"]["files"], fpA["exports"]["latin"]["files"])
        code, _o, err = _run(argv + ["--out", base / "outB"])
        self.assertEqual(code, 0, err)
        fpB, statsB = self._summary(base / "outB")
        self.assertEqual(fpB["exports"]["latin"]["files"], 0)
        self.assertNotEqual(fpB["exports"]["latin"]["digest"], fpA["exports"]["latin"]["digest"])
        self.assertEqual(statsB.get("latin") or 0, 0)
        man = json.loads((base / "outB" / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertFalse(((man.get("caches") or {}).get("lemmatizer") or {}).get("reused"))
        code, _o, err = _run(["bridge", "build", "--exports-root", ex, "--pack-dir", pk, "--quiet",
                              "--out", base / "outC"])
        self.assertEqual(code, 0, err)
        self.assertEqual(self._summary(base / "outC")[1], statsB)


class SecondaryManifestRowTests(unittest.TestCase):
    """A manifest row whose multi-segment path names another (absent) file never restricts or excludes a file
    another row matched by path, however common its file name ('Mikraot Gedolot.json'); without sha256 pins."""

    MG = "Mikraot Gedolot.json"

    def _file(self, root: Path, book: str) -> str:
        rel = "Tanakh/Targum/Aramaic Targum/Writings/Aramaic Targum to %s/Hebrew/%s" % (book, self.MG)
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"title": "Aramaic Targum to %s" % book, "language": "he",
                                 "versionTitle": "Mikraot Gedolot", "license": "Public Domain",
                                 "versionSource": "https://www.sefaria.org",
                                 "text": [["%s %s" % (SEF_MARK, book)]]}), encoding="utf-8")
        return rel

    def _tree(self, present, absent_excluded):
        root = _tmp("secondary") / "04_Tier4_Open"
        root.mkdir(parents=True)
        (root / ".trilingual-root").write_text("", encoding="utf-8")
        kept = [{"title": "Aramaic Targum to %s" % b, "versionTitle": "Mikraot Gedolot",
                 "relative_path": self._file(root, b).replace("/", "\\"), "license": "Public Domain"} for b in present]
        excl = [{"title": "Aramaic Targum to %s" % b, "versionTitle": "Mikraot Gedolot", "license": "CC-BY-NC",
                 "relative_path": "Tanakh\\Targum\\Aramaic Targum\\Writings\\Aramaic Targum to %s\\Hebrew\\%s"
                                  % (b, self.MG)} for b in absent_excluded]
        (root / "LICENCE_MANIFEST.json").write_text(json.dumps({"kept": kept, "excluded": excl}), encoding="utf-8")
        return root

    def test_shared_file_name_does_not_contradict(self):
        for present, absent in ((["Ruth"], ["Esther"]), (["Ruth", "Job", "Psalms"], ["Esther"])):
            with self.subTest(present=present):
                root = self._tree(present, absent)
                rep = sefaria.load_report(root)
                self.assertEqual([r.distribution for r in rep.records], ["open"] * len(present))
                self.assertEqual(rep.contradicting_rows, [])
                self.assertTrue(rep.complete, rep.problems())
                rel = "Tanakh/Targum/Aramaic Targum/Writings/Aramaic Targum to Ruth/Hebrew/" + self.MG
                self.assertEqual(sefaria.load_file(root / rel).distribution, "open")
                out = _tmp("secondary_out") / "out"
                code, so, err = _run(["versions", "import", "--targum-dir", root, "--out", out, "--quiet"])
                self.assertEqual(code, 0, err)
                self.assertIn(SEF_MARK, _all_text(out))          # the open records are written

    def test_bare_file_name_row_still_contradicts_a_unique_file(self):
        root = self._tree(["Ruth"], [])
        man = json.loads((root / "LICENCE_MANIFEST.json").read_text(encoding="utf-8"))
        man["excluded"] = [{"path": self.MG, "licence": "CC BY-NC 4.0"}]
        (root / "LICENCE_MANIFEST.json").write_text(json.dumps(man), encoding="utf-8")
        rep = sefaria.load_report(root)
        self.assertEqual([r.distribution for r in rep.records], ["local_only"])
        self.assertTrue(rep.contradicting_rows)


class FreeTextRestrictionTests(unittest.TestCase):
    """Free text beside the licence (Sefaria fields, SWORD .conf keys, pack metadata and manifest notes) closes a
    source when it states an explicit restriction, and never opens one; prose such as the committed pack's
    attribution ('CC BY 4.0): per-word English used as alignment dictionary') does not close it."""

    def test_explicit_restriction(self):
        for t in ("Synthetic lexicon: non-commercial use only", "NonCommercial", "Derived from a CC BY-NC-ND 4.0 lexicon",
                  "Copyright 2001 Synthetic Society", "Synthetic Society (all rights reserved)", "nicht kommerziell"):
            self.assertIsNotNone(exports.explicit_restriction(t), t)
            self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        for t in ("STEPBible TAGNT (STEPBible.org / Tyndale House Cambridge, CC BY 4.0): per-word English used as "
                  "alignment dictionary", "Hebrew roots (BDB) and lemma glosses", "Courtesy John Richards. Public Domain",
                  "Juno Free Press"):
            self.assertIsNone(exports.explicit_restriction(t), t)

    def test_sefaria_version_notes(self):
        d = _sefaria_tree(_tmp("sef_notes") / "targ")
        f = d / SEF_FILE
        j = json.loads(f.read_text(encoding="utf-8"))
        self.assertEqual(sefaria.load_file(f).distribution, "open")
        j["versionNotes"] = "<p>Synthetic transcription &copy; 2020; non-commercial use only.</p>"
        f.write_text(json.dumps(j), encoding="utf-8")
        rec = sefaria.load_file(f)
        self.assertEqual(rec.distribution, "local_only")
        self.assertTrue(any("versionNotes" in x["source"] for x in rec.licence_decision["labels_seen"]))
        out = _tmp("sef_notes_out") / "out"
        code, so, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertNotIn(SEF_MARK, _all_text(out) + so.casefold())

    def test_sword_conf_text(self):
        base = _tmp("sword_text")
        cases = {
            "About=Licensed CC BY-NC-SA 4.0; synthetic module": "local_only",
            "ShortPromo=Non-commercial use only": "local_only",
            "TextSource=CC BY-NC 4.0 synthetic": "local_only",
            "CopyrightHolder=Synthetic Society (all rights reserved)": "local_only",
            "DistributionNotes=unknown": "local_only",
            "About=The text published by a synthetic society in 1905\\par Public Domain\\par Courtesy J. Doe.": "open",
            "TextSource=http://example.org/synthetic": "open",
            "Lang=nd": "open",
        }
        for i, (extra, want) in enumerate(cases.items()):
            with self.subTest(conf=extra):
                z = _rawtext_zip(base / ("m%d" % i) / "Synth.zip", "DistributionLicense=Public Domain\n" + extra,
                                 SWORD_MARK)
                self.assertEqual(R.load_version(z).distribution, want)

    def _refused(self, pk: Path, case: str) -> None:
        base = _tmp("pack_text")
        ex = _exports(base / "exports")
        out = base / "out"
        code, so, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out, "--exports-root", ex,
                              "--pack-dir", pk, "--quiet"])
        self.assertEqual(code, CLI.EXIT_USAGE, (case, err))
        self.assertIn("--include-local-only", err)
        self.assertNotIn(PACK_MARK, _all_text(out) + so.casefold(), case)

    def test_pack_free_text_and_keys(self):
        base = _tmp("pack_keys")
        cases = {
            "payload notes": lambda d: _rewrite_payload(d, "grc", notes="Synthetic lexicon: non-commercial use only"),
            "payload changes": lambda d: _rewrite_payload(d, "grc", changes="Derived from a CC BY-NC-ND 4.0 lexicon"),
            "attribution source": lambda d: _rewrite_payload(d, "grc", attribution=[
                {"data": "Greek lemmas", "source": "Synthetic Lexicon (CC BY-NC-SA 4.0)", "licence": "CC BY 4.0"}]),
            "manifest notes": {"schema": "saints-concordance-pack/v3", "notes": "grc stream is CC BY-NC 4.0"},
            "licences keyed by language": {"schema": "saints-concordance-pack/v3", "licences": {"grc": "unknown"}},
            "licences keyed by greek": {"schema": "saints-concordance-pack/v3", "licences": {"Greek": "CC BY-NC 4.0"}},
            ".json beside .json.gz": {"schema": "saints-concordance-pack/v3", "licences": {
                "saints-concordance-grc.json.gz": "CC BY 4.0", "saints-concordance-grc.json": "CC BY-NC 4.0"}},
        }
        for i, (case, change) in enumerate(cases.items()):
            with self.subTest(case=case):
                if callable(change):
                    d = _pack(base / ("p%d" % i))
                    change(d)
                else:
                    d = _pack(base / ("p%d" % i), manifest=change)
                pk = P.ConcordancePack(d, open_only=False)
                self.assertEqual(pk.lang("greek").distribution, "local_only", case)
                self._refused(d, case)

    def test_pack_manifest_in_another_case(self):
        d = _pack(_tmp("pack_case") / "pk")
        (d / "MANIFEST.json").write_text(json.dumps({"licences": {"saints-concordance-grc.json.gz": "CC BY-NC 4.0"}}),
                                         encoding="utf-8")
        if len([n for n in os.listdir(d) if n.casefold() == "manifest.json"]) < 2:
            self.skipTest("case-insensitive file system")
        self.assertEqual(P.ConcordancePack(d, open_only=False).lang("greek").distribution, "local_only")
        self._refused(d, "MANIFEST.json")
        d2 = _pack(_tmp("pack_case_bad") / "pk")
        (d2 / "Manifest.json").write_bytes(b"{bad")
        self.assertTrue(P.ConcordancePack(d2, open_only=False).manifest_problem)
        self._refused(d2, "malformed Manifest.json")

    def test_committed_pack_metadata_stays_open(self):
        pk = P.ConcordancePack()
        for lang in ("greek", "hebrew", "latin"):
            self.assertEqual(pk.lang(lang).distribution, "open", lang)



# ---------------------------------------------------------------------------------------------------
# Integration: the working directory; the English and compare library entry points
# ---------------------------------------------------------------------------------------------------

class WorkingDirectoryTests(unittest.TestCase):
    """Base-relative strings (a file's path inside the exports root, a record's portable source path) are judged
    on their own text, never resolved against the working directory: an open run started from a folder whose
    path holds a quarantine marker reads exactly what it reads from anywhere else."""

    def test_open_reading_does_not_depend_on_the_working_directory(self):
        base = _tmp("cwd")
        ex = _exports(base / "exports")
        pk = _pack(base / "pk", greek_marked=False)
        sword = _rawtext_zip(base / "open" / "Synth.zip", "DistributionLicense=Public Domain", "zzcwdmarker")
        here = base / QUARANTINE / "work"
        here.mkdir(parents=True)

        def snapshot():
            rd = exports.ExportsReader(ex)
            fp = L.fingerprint(rd, P.ConcordancePack(pk))
            rec = R.load_version(sword)
            return ({lang: rd.verse(lang, "psalms", 9, 2).status for lang in ("greek", "hebrew", "latin")},
                    {lang: fp["exports"][lang]["files"] for lang in ("greek", "hebrew", "latin")},
                    rec.distribution, len(R.filter_open([rec])))

        before = snapshot()
        self.assertEqual(before[0], {"greek": "present", "hebrew": "present", "latin": "present"})
        self.assertTrue(all(n > 0 for n in before[1].values()), before[1])
        self.assertEqual(before[2:], ("open", 1))
        old = os.getcwd()
        try:
            os.chdir(str(here))
            self.assertFalse(exports.label_is_local_only("greek/psalms/x_Critical_Text.json"))
            self.assertTrue(exports.label_is_local_only("lat/%s/x.json" % QUARANTINE))
            self.assertEqual(snapshot(), before)
        finally:
            os.chdir(old)


class EnglishLibraryOptInTests(unittest.TestCase):
    """``english.load_english`` / ``parse_txt`` (the library entry points, not only the CLI): the owner's opt-in
    opens an English file outside quarantine, never one under a quarantine folder as supplied or resolved."""

    @classmethod
    def setUpClass(cls):
        cls.base = _tmp("english_lib")
        cls.q = cls.base / QUARANTINE / "english"
        cls.q.mkdir(parents=True)
        (cls.q / "Psalms.txt").write_text(ENGLISH_PSALMS, encoding="utf-8")
        cls.ok = cls.base / "english-open"
        cls.ok.mkdir()
        (cls.ok / "Psalms.txt").write_text(ENGLISH_PSALMS, encoding="utf-8")

    def test_opt_in_never_opens_a_quarantined_source(self):
        from studio.trilingual import english as E
        self.assertEqual(E.load_english(self.ok, "psalms", owner_declares_open=True).distribution, "open")
        self.assertEqual(E.load_english(self.ok, "psalms", owner_declares_open=False).distribution, "local_only")
        with mock.patch.dict(os.environ, {E.ENV_ENGLISH_OPEN: "1"}):
            self.assertEqual(E.load_english(self.ok / "Psalms.txt", "psalms").distribution, "open")
        dlink = _symlink(self.q, self.base / "english-looks-open", self)
        flink = _symlink(self.q / "Psalms.txt", self.base / "file-looks-open" / "Psalms.txt", self)
        for name, src in (("folder", self.q), ("file", self.q / "Psalms.txt"), ("folder link", dlink),
                          ("file link", flink)):
            with self.subTest(source=name):
                self.assertEqual(E.load_english(src, "psalms", owner_declares_open=True).distribution, "local_only")
                with mock.patch.dict(os.environ, {E.ENV_ENGLISH_OPEN: "1"}):
                    self.assertEqual(E.load_english(src, "psalms").distribution, "local_only")
        text = ENGLISH_PSALMS
        self.assertEqual(E.parse_txt(text, "psalms", source=str(flink), owner_declares_open=True).distribution,
                         "local_only")
        self.assertEqual(E.parse_txt(text, "psalms", source=str(self.ok / "Psalms.txt"),
                                     owner_declares_open=True).distribution, "open")


class CompareLibraryPackTests(unittest.TestCase):
    """``compare.CompareContext`` / ``english.EnglishCheckContext`` (library entry points): an open context leaves
    the local-only pack stream out even when handed a pack loaded in local mode, refuses a bridge / lemmatizer
    built from that stream, and a local context keeps it."""

    @classmethod
    def setUpClass(cls):
        cls.base = _tmp("compare_lib")
        cls.nc = _nc_pack(cls.base / "nc")
        cls.exports = _exports(cls.base / "exports")

    def test_open_context_gates_a_local_mode_pack(self):
        from studio.trilingual import compare as C
        from studio.trilingual import english as E
        local = P.ConcordancePack(self.nc, open_only=False)
        self.assertTrue(local.lang("greek").present)
        reader = exports.ExportsReader(self.exports)
        gated = P.open_pack(local)
        ok_bridge = B.Bridge.build(gated)
        ctx = C.CompareContext(reader, local, ok_bridge, None, opinions={}, keyed=[])
        self.assertEqual(ctx.pack.lang("greek").reason, P.PACK_EXCLUDED)
        self.assertNotIn(PACK_MARK, _dump(C.compare_book(ctx, "psalms", [9]).to_dict()))
        for bad in (B.Bridge.build(local), L.Lemmatizer.build_or_load(exports.ExportsReader(self.exports, open_only=False), local, None)):
            with self.subTest(derived=type(bad).__name__):
                with self.assertRaises(ValueError):
                    if isinstance(bad, B.Bridge):
                        C.CompareContext(reader, local, bad, None, opinions={}, keyed=[])
                    else:
                        C.CompareContext(reader, local, ok_bridge, bad, opinions={}, keyed=[])
        ectx = E.EnglishCheckContext(reader, local)
        self.assertEqual(ectx.pack.lang("greek").reason, P.PACK_EXCLUDED)
        # local contexts keep the stream (the default constructors build the pack in the context's mode)
        lctx = C.CompareContext.default(exports_root=self.exports, pack_dir=self.nc, open_only=False, opinions={},
                                        keyed=[])
        self.assertTrue(lctx.pack.lang("greek").present)
        self.assertTrue(E.EnglishCheckContext(exports_root=self.exports, pack_dir=self.nc, open_only=False)
                        .pack.lang("greek").present)
        self.assertFalse(E.EnglishCheckContext(exports_root=self.exports, pack_dir=self.nc).pack.lang("greek").present)

    def test_open_contexts_refuse_derived_and_local_parts(self):
        """Review of the checkpoint: a bridge built from a local-only stream is refused by an open context even
        when the pack handed over holds no local-only stream (its own pack_rights decide); an open English check
        refuses a local compare_context and reads a local reader through the open gate; an open writer refuses
        such a bridge."""
        from studio.trilingual import compare as C
        from studio.trilingual import english as E
        from studio.trilingual import report as RP
        local = P.ConcordancePack(self.nc, open_only=False)
        gated = P.open_pack(local)
        reader = exports.ExportsReader(self.exports)
        bad = B.Bridge.build(local)
        with self.assertRaisesRegex(ValueError, "built from local-only"):
            C.open_mode_pack(gated, (("bridge", bad, "source"),))
        self.assertIs(C.open_mode_pack(gated, (("bridge", B.Bridge.build(gated), "source"),)).__class__,
                      gated.__class__)
        lctx = C.CompareContext(exports.ExportsReader(self.exports, open_only=False), local, bad, None,
                                opinions={}, keyed=[], open_only=False)
        with self.assertRaisesRegex(ValueError, "compare_context"):
            E.EnglishCheckContext(reader, gated, compare_context=lctx)
        up = E.EnglishCheckContext(exports.ExportsReader(self.exports, open_only=False), gated, open_only=True)
        self.assertTrue(up.open_only and up.reader.open_only)    # a local reader is read through the open gate
        self.assertFalse(E.EnglishCheckContext(exports.ExportsReader(self.exports, open_only=False), local)
                         .open_only)                         # no open_only given: the reader's mode
        out = _tmp("open_writer_bridge")
        w = RP.ReportWriter(out, open_only=True)
        with self.assertRaises(RP.OutputRefused):
            RP.write_bridge(w, bad)

    def test_english_display_label_is_judged_on_its_text(self):
        """A source that is neither absolute nor an existing path is a display label: judged on its own text (a
        quarantine marker closes the opt-in), never resolved against the working directory."""
        from studio.trilingual import english as E
        self.assertEqual(E._distribution(True, "english/Psalms.txt"), "open")
        self.assertEqual(E._distribution(True, "%s/english/Psalms.txt" % QUARANTINE), "local_only")

def tearDownModule() -> None:
    shutil.rmtree(_SANDBOX, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
