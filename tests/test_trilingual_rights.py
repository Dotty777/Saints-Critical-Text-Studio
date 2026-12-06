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

Round 5 adds: a pack licence or a Sefaria manifest licence given as a URL (a Creative Commons NC / ND deed is
restricted, any other URL unknown: never open); 'License' / 'LICENSE' fields of a Sefaria version file;
restrictions stated as yes / no flags, as mapping keys or in nested objects (pack metadata, manifest rows and
top level, version-file fields); which non-trilingual ``studio`` modules a compare run imports.

Symlink tests are skipped where ``os.symlink`` is not permitted (Windows without the privilege; a junction
behaves the same way for ``os.path.realpath`` on Python 3.8+).

Run:  python3 -B -m unittest tests.test_trilingual_rights -v
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
import re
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
    # review round 7: a licence status stated as unsettled is a restriction (was unknown; both close)
    "CC BY 4.0 (licence status unknown)",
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
           "Public Domain (status unknown)", "CC0 / unknown", "unknown / CC BY 4.0",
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
                # a manifest outside its known schema (a 'licence' key, a 'files' value that is no file name) closes
                # every stream (repair 5)
                if "top-level" not in name and not exports.schema_findings(spec.get("manifest") or PACK_SCHEMA,
                                                                           P.MANIFEST_SCHEMA):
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
                                attribution=[{"data": "Brief lexicon glosses (Gloss column only)",
                                              "source": "STEPBible TBESH/TBESG, Tyndale House Cambridge",
                                              "licence": "CC BY 4.0"}]))
        _rewrite_payload(d, "grc", changes="Changes made: only content words indexed")
        pk = P.ConcordancePack(d)
        self.assertEqual(pk.local_only_streams(), [])
        self.assertTrue(pk.lang("greek").present)
        # 'licence_checked' is no key of a pack file (repair 5, owner decision 13): the schema alone closes it
        _rewrite_payload(d, "grc", licence_checked=True)
        self.assertTrue(_pack_schema_only(P.ConcordancePack(d, open_only=False).lang("greek")))
        # an attribution source the committed pack does not carry closes as well (repair 5, owner decision 13)
        d2 = _pack(_tmp("pk_benign") / "p2", greek_marked=False, manifest=dict(m, attribution=[
            {"data": "Brief lexicon glosses (Gloss column only)", "source": "synthetic", "licence": "CC BY 4.0"}]))
        self.assertTrue(_pack_schema_only(P.ConcordancePack(d2, open_only=False).lang("greek")))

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
        for extra in ({"licence_checked": True}, {"licence_reviewed": None},
                      {"license_details": {"url": "https://creativecommons.org/publicdomain/zero/1.0/"}}):
            with self.subTest(extra=extra):
                d = self._tree(json.dumps({"kept": [dict(row, **extra)], "excluded": []}))
                rec = sefaria.load_file(d / SEF_FILE)
                # no restriction; since repair 5 these keys are outside the known row schema (owner decision 13)
                self.assertTrue(_sef_schema_only(rec), rec.licence_decision)
                self.assertEqual(sefaria.load_report(d).invalid_manifests, [])
        d = self._tree(json.dumps({"kept": [row], "excluded": []}))
        self.assertEqual(sefaria.load_file(d / SEF_FILE).distribution, "open")
        # since repair 4 (the allow-list rule for rights-scoped fields, owner decision 13) prose in a licence note
        # and a link that is no recognised open licence URL close too, as do the restrictions below
        for extra in ({"licence_notes": ["checked by owner", "2026-11-30"]},
                      {"license_details": {"url": "https://example.org/cc0"}},
                      {"licence_notes": ["non-commercial use only"]}, {"terms": "CC0, but no commercial use"},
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


# ---------------------------------------------------------------------------------------------------
# Round 5: licence URLs, case variants of 'license', restrictions stated as flags or keys; import hygiene
# ---------------------------------------------------------------------------------------------------

NC_URL = "https://creativecommons.org/licenses/by-nc/4.0/"
NC_SA_URL = "https://creativecommons.org/licenses/by-nc-sa/4.0/"
NC_ND_URL = "https://creativecommons.org/licenses/by-nc-nd/4.0/"
BY_URL = "https://creativecommons.org/licenses/by/4.0/"
#: Strings of the committed pack's attribution entries: since repair 5 an entry's 'data', 'source' and 'link' must be
#: exactly one of the committed strings (``pack.ATTRIBUTION_SCHEMA``; any other closes, owner decision 13).
ATTR_DATA = "Greek NT lemmas"
ATTR_SOURCE = "STEPBible TAGNT, Tyndale House Cambridge"
ATTR_LINK = "https://STEPBible.github.io/STEPBible-Data"
GRC = "saints-concordance-grc.json.gz"
PACK_SCHEMA = {"schema": "saints-concordance-pack/v3"}


def _pack_case(base: Path, name: str, spec) -> Path:
    """A marked pack changed by ``spec``: ``payload`` (grc payload fields) and / or ``manifest`` (manifest.json)."""
    d = _pack(base / name, manifest=spec.get("manifest"))
    if spec.get("payload"):
        _rewrite_payload(d, "grc", **spec["payload"])
    return d


def _compare_open(testcase: unittest.TestCase, pack_dir: Path, case: str) -> None:
    """An open ``compare`` over ``pack_dir`` is refused (exit 2) and writes no marker anywhere."""
    base = _tmp("r5_cli")
    ex = _exports(base / "exports")
    out = base / "out"
    code, so, err = _run(["compare", "--book", "psalms", "--chapter", "9-10", "--out", out, "--exports-root", ex,
                          "--pack-dir", pack_dir, "--quiet"])
    testcase.assertEqual(code, CLI.EXIT_USAGE, (case, err))
    testcase.assertIn("--include-local-only", err)
    testcase.assertNotIn(PACK_MARK, _all_text(out) + so.casefold() + err.casefold(), case)


class PackLicenceUrlTests(unittest.TestCase):
    """Review round 5, R1: a licence given as a Creative Commons deed URL (the file's own licence, an attribution
    entry, a ``licence_url`` field, a manifest attribution entry or ``licences`` map value) is judged, never
    dropped: an NC / ND deed closes the stream, and a URL that is the only primary licence label is unknown
    (fail closed).  URLs outside licence fields ('link', the committed pack's shape) leave an open stream open."""

    CASES = {
        "c attribution licence URL by-nc": (dict(payload={"attribution": [
            {"data": ATTR_DATA, "source": ATTR_SOURCE, "licence": NC_URL}]}), P.PACK_RIGHTS_LICENCE),
        "d payload licence NC URL, manifest CC BY": (dict(payload={"licence": NC_URL}, manifest=dict(
            PACK_SCHEMA, licences={GRC: "CC BY 4.0"})), P.PACK_RIGHTS_LICENCE),
        "e payload licence_url NC-SA URL beside CC BY": (dict(payload={"licence_url": NC_SA_URL}),
                                                         P.PACK_RIGHTS_LICENCE),
        "e2 manifest attribution licence URL NC-ND": (dict(manifest=dict(PACK_SCHEMA, attribution=[
            {"data": ATTR_DATA, "source": ATTR_SOURCE, "licence": NC_ND_URL}])), P.PACK_RIGHTS_LICENCE),
        "e3 manifest licences grc NC URL": (dict(manifest=dict(PACK_SCHEMA, licences={GRC: NC_URL})),
                                            P.PACK_RIGHTS_LICENCE),
        "open deed URL as the only licence": (dict(payload={"licence": BY_URL}), P.PACK_RIGHTS_UNKNOWN),
        "other URL as the only licence": (dict(payload={"licence": "https://example.org/terms"}),
                                          P.PACK_RIGHTS_UNKNOWN),
        "manifest licences grc open deed URL": (dict(payload={"licence": None}, manifest=dict(
            PACK_SCHEMA, licences={GRC: BY_URL})), P.PACK_RIGHTS_UNKNOWN),
    }

    def test_library_gate(self):
        base = _tmp("r5_pack_url")
        for i, (case, (spec, reason)) in enumerate(self.CASES.items()):
            with self.subTest(case=case):
                d = _pack_case(base, "p%d" % i, spec)
                g = P.ConcordancePack(d).lang("greek")
                self.assertEqual(g.reason, P.PACK_EXCLUDED, (case, g.rights))
                self.assertIn(reason, g.rights["reasons"], (case, g.rights))
                self.assertNotIn(PACK_MARK, _dump(P.ConcordancePack(d).info()))
                local = P.ConcordancePack(d, open_only=False).lang("greek")
                self.assertTrue(local.present)
                self.assertEqual(local.distribution, "local_only", case)

    def test_cli_refuses_each_case(self):
        base = _tmp("r5_pack_url_cli")
        for i, (case, (spec, _)) in enumerate(self.CASES.items()):
            with self.subTest(case=case):
                _compare_open(self, _pack_case(base, "p%d" % i, spec), case)

    def test_urls_outside_licence_fields_keep_an_open_stream_open(self):
        d = _pack(_tmp("r5_pack_url_ok") / "p", greek_marked=False, manifest=dict(
            PACK_SCHEMA, licences={GRC: "CC BY 4.0"},
            attribution=[{"data": ATTR_DATA, "source": ATTR_SOURCE, "licence": "CC BY 4.0", "link": ATTR_LINK}]))
        _rewrite_payload(d, "grc", attribution=[{"data": ATTR_DATA, "licence": "CC BY 4.0",
                                                 "link": "https://github.com/morphgnt/strongs-dictionary-xml"}])
        pk = P.ConcordancePack(d)
        self.assertEqual(pk.local_only_streams(), [])
        self.assertTrue(pk.lang("greek").present)
        # repair 5: 'licence_url' and 'source' are no keys of a pack file, an attribution's licence is a label, not
        # an object, and its link is one the committed pack carries (an open deed or another page is not): the
        # schema alone closes these (owner decision 13)
        for i, fields in enumerate((
                {"licence_url": BY_URL}, {"source": "https://example.org/synthetic"},
                {"attribution": [{"data": ATTR_DATA, "licence": {"name": "CC BY 4.0", "url": BY_URL}}]},
                {"attribution": [{"data": ATTR_DATA, "licence": "CC BY 4.0", "link": BY_URL}]},
                {"attribution": [{"data": ATTR_DATA, "licence": "CC BY 4.0",
                                  "link": "https://github.com/someone/synthetic-lexicon-data/tree/main"}]})):
            with self.subTest(schema=fields):
                d2 = _pack(_tmp("r5_pack_url_ok") / ("s%d" % i), greek_marked=False)
                _rewrite_payload(d2, "grc", **fields)
                self.assertTrue(_pack_schema_only(P.ConcordancePack(d2, open_only=False).lang("greek")), fields)


class FlagAndKeyRestrictionTests(unittest.TestCase):
    """Review round 5, R4: restrictions stated as yes / no flags ('"noncommercial": true', '"commercial_use":
    false'), as mapping keys ('{"rights": {"CC BY-NC 4.0": [...]}}') or inside nested objects close a pack stream,
    a Sefaria manifest row, a manifest and a version file; flags and keys stating no restriction close nothing."""

    def test_helpers(self):
        restricting = [("noncommercial", True), ("NonCommercial", "yes"), ("nc", True), ("isNonCommercial", True),
                       ("no_derivatives", "TRUE"), ("study_only", True), ("commercialUseProhibited", True),
                       ("commercial_use", False), ("allowCommercialUse", "no"), ("derivatives_allowed", False),
                       ("redistribution", "N"), ("canShare", False), ("isOpen", False), ("CC BY-NC 4.0", True),
                       ("commercial_use", 0)]
        for k, v in restricting:
            with self.subTest(flag=(k, v)):
                t = exports.flag_restriction(k, v)
                self.assertIsNotNone(t)
                self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
                self.assertIsNotNone(exports.explicit_restriction(t), t)
        for k, v in [("noncommercial", False), ("commercial_use", True), ("share_alike", False),
                     ("attribution_required", False), ("licence_checked", True), ("copyright_expired", False),
                     ("isSource", True), ("isPrimary", False), ("digitizedBySefaria", True), ("hasErrorMargin", False),
                     ("noncommercial", None), ("public_domain", "false")]:
            with self.subTest(no_flag=(k, v)):
                self.assertIsNone(exports.flag_restriction(k, v))
        # repair 3 (structural rule): an answer for a permission that is not recognised as open restricts
        t = exports.flag_restriction("commercial_use", "see terms")
        self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        for k in ("CC BY-NC 4.0", "NonCommercial", "nc_terms", "Commercial use: no"):
            self.assertEqual(exports.key_restriction(k, ["x"]), k)
            self.assertEqual(exports.key_restriction(k, ["x"], label=True), k)
        for k in ("copyright", "restrictions", "terms_of_use", "licence_notes", "Permissions", "url", "grc",
                  GRC, "CC BY 4.0"):
            self.assertIsNone(exports.key_restriction(k, []), k)
            self.assertIsNone(exports.key_restriction(k, [], label=True), k)
        self.assertIsNone(exports.key_restriction("NonCommercial", False))      # a flag: flag_restriction decides
        self.assertEqual(exports.key_restriction("CC BY 4.0 (personal use)", "x", label=True),
                         "CC BY 4.0 (personal use)")                            # judged like a label below rights

    PACK_CASES = {
        "f flags commercial_use false + noncommercial true": dict(payload={"commercial_use": False,
                                                                           "noncommercial": True}),
        "noncommercial true": dict(payload={"noncommercial": True}),
        "commercial_use 'no'": dict(payload={"commercial_use": "no"}),
        "g rights keyed by an NC label": dict(payload={"rights": {"CC BY-NC 4.0": [GRC]}}),
        "nested flag": dict(payload={"meta": {"usage": {"derivatives": False}}}),
        "nested NC key": dict(payload={"notes": {"NonCommercial": "applies to the glosses"}}),
        "manifest flag": dict(manifest=dict(PACK_SCHEMA, noncommercial=True)),
        "manifest rights keyed by an NC-ND label": dict(manifest=dict(PACK_SCHEMA, rights={"CC BY-NC-ND 4.0": GRC})),
    }

    def test_pack(self):
        base = _tmp("r5_pack_flags")
        for i, (case, spec) in enumerate(self.PACK_CASES.items()):
            with self.subTest(case=case):
                d = _pack_case(base, "p%d" % i, spec)
                g = P.ConcordancePack(d).lang("greek")
                self.assertEqual(g.reason, P.PACK_EXCLUDED, (case, g.rights))
                # a manifest key outside its known schema makes the manifest unusable (repair 5): every stream
                self.assertIn(P.PACK_RIGHTS_MANIFEST if "manifest" in spec else P.PACK_RIGHTS_LICENCE,
                              g.rights["reasons"], case)
                self.assertEqual(P.ConcordancePack(d, open_only=False).lang("greek").distribution, "local_only")
        for case in ("f flags commercial_use false + noncommercial true", "g rights keyed by an NC label"):
            with self.subTest(cli=case):
                _compare_open(self, _pack_case(base, "cli%d" % len(case), self.PACK_CASES[case]), case)

    def test_pack_flags_and_keys_stating_no_restriction(self):
        d = _pack(_tmp("r5_pack_flags_ok") / "p", greek_marked=False)
        _rewrite_payload(d, "grc", noncommercial=False, commercial_use=True, share_alike=False, restrictions=[],
                         copyright="none", rights={"licence": "CC BY 4.0", "url": BY_URL}, licence_checked="yes")
        # no flag or key rule closes the stream; since repair 5 these keys are outside the known schema of a pack
        # file, which alone closes it (owner decision 13)
        self.assertTrue(_pack_schema_only(P.ConcordancePack(d, open_only=False).lang("greek")))

    def _sef(self, file_fields=None, manifest=None) -> Path:
        d = _sefaria_tree(_tmp("r5_sef_flags") / "targ")
        if file_fields:
            f = d / SEF_FILE
            j = json.loads(f.read_text(encoding="utf-8"))
            j.update(file_fields)
            f.write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
        if manifest is not None:
            (d / "LICENCE_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
        return d

    def test_sefaria(self):
        f = SEF_FILE.as_posix()
        cases = {
            "row noncommercial true": dict(manifest={"files": [{"path": f, "licence": "CC0", "noncommercial": True}]}),
            "row commercial_use false": dict(manifest={"files": [{"path": f, "licence": "CC0",
                                                                   "commercial_use": False}]}),
            "row nested flag": dict(manifest={"kept": [{"path": f, "licence": "CC0",
                                                        "conditions": {"commercialUse": "no"}}]}),
            "row rights keyed by an NC label": dict(manifest={"files": [{"path": f, "licence": "CC0",
                                                                         "rights_notes": {"CC BY-NC 4.0": ["x"]}}]}),
            "manifest-level flag": dict(manifest={"noncommercial": True, "files": [{"path": f, "licence": "CC0"}]}),
            "file nested rights licence": dict(file_fields={"rights": {"license": "CC BY-NC 4.0"}}),
            "file commercial_use false": dict(file_fields={"commercial_use": False}),
            "file nested NC flag": dict(file_fields={"meta": {"NonCommercial": "yes"}}),
            "file nested NC key": dict(file_fields={"usage": {"CC BY-NC 4.0": "glosses"}}),
        }
        for case, spec in cases.items():
            with self.subTest(case=case):
                d = self._sef(**spec)
                self.assertEqual(sefaria.load_file(d / SEF_FILE).distribution, "local_only", case)
                self.assertEqual([r.distribution for r in sefaria.load_report(d).records], ["local_only"], case)
                out = _tmp("r5_sef_flags_out") / "out"
                code, so, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
                self.assertEqual(code, 0, err)
                self.assertNotIn(SEF_MARK, _all_text(out) + so.casefold(), case)

    def test_sefaria_flags_stating_no_restriction(self):
        f = SEF_FILE.as_posix()
        d = self._sef(file_fields={"isSource": True, "isPrimary": True, "digitizedBySefaria": True,
                                   "status": "locked"}, manifest={"files": [{"path": f, "licence": "CC0"}]})
        rec = sefaria.load_file(d / SEF_FILE)
        self.assertEqual(rec.distribution, "open", rec.licence_decision)
        self.assertEqual([r.distribution for r in sefaria.load_report(d).records], ["open"])
        # no flag rule closes these; since repair 5 their keys are outside the known schemas (owner decision 13)
        d = self._sef(file_fields={"noncommercial": False},
                      manifest={"files": [{"path": f, "licence": "CC0", "commercial_use": True, "licence_checked": True,
                                           "copyright": "none", "restrictions": []}]})
        rec = sefaria.load_file(d / SEF_FILE)
        self.assertTrue(_sef_schema_only(rec), rec.licence_decision)


class SefariaLicenceUrlTests(unittest.TestCase):
    """Review round 5, R2: a licence manifest row whose licence is a URL (in the row's licence field, in a kept
    list, or in an auxiliary '*licen*' field beside 'CC0') is a label: an NC deed closes the record, any other
    URL in a licence field is unknown and closes it too; a URL in a field that is no licence field changes
    nothing.  At the tree root and in the file's own folder, through load_file, load_report and the CLI."""

    F = SEF_FILE.as_posix()

    def _tree(self, manifest, where: str) -> Path:
        root = _sefaria_tree(_tmp("r5_sef_url") / "targ")
        d = root if where == "root" else root / "Onkelos"
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
        return root

    def test_rows(self):
        f = self.F
        cases = {
            "row licence NC URL": {"files": [{"path": f, "licence": NC_URL}]},
            "kept row licence NC URL": {"kept": [{"path": f, "licence": NC_URL}]},
            "row CC0 + licence_url NC URL": {"files": [{"path": f, "licence": "CC0", "licence_url": NC_URL}]},
            "row CC0 + source_license NC URL": {"files": [{"path": f, "licence": "CC0", "source_license": NC_URL}]},
            "row licence open deed URL only": {"files": [{"path": f, "licence": BY_URL}]},
            "row licence other URL only": {"kept": [{"path": f, "license": "https://example.org/terms"}]},
            "row spdx NC URL": {"files": [{"path": f, "spdx": NC_URL}]},
            "row CC0 + rights NC URL": {"files": [{"path": f, "licence": "CC0", "rights": NC_URL}]},
        }
        for case, man in cases.items():
            for where in ("root", "sub"):
                with self.subTest(case=case, where=where):
                    root = self._tree(man, where)
                    rec = sefaria.load_file(root / SEF_FILE)
                    self.assertEqual(rec.distribution, "local_only", (case, rec.licence_decision))
                    self.assertIn(R.RIGHTS_LICENCE, rec.licence_decision["local_only_reasons"])
                    rep = sefaria.load_report(root)
                    self.assertEqual([r.distribution for r in rep.records], ["local_only"])
                    self.assertEqual(rep.invalid_manifests, [])
                    out = _tmp("r5_sef_url_out") / "out"
                    code, so, err = _run(["versions", "import", "--targum-dir", root, "--out", out, "--quiet"])
                    self.assertEqual(code, 0, err)
                    self.assertNotIn(SEF_MARK, _all_text(out) + so.casefold(), case)

    def test_url_outside_licence_fields(self):
        root = self._tree({"files": [{"path": self.F, "licence": "CC0", "source_url": "https://example.org/synthetic",
                                      "license_details": {"url": BY_URL}}]}, "root")
        rec = sefaria.load_file(root / SEF_FILE)
        # the URLs add no restriction; since repair 5 'source_url' and 'license_details' are outside the known row
        # schema, which alone closes the file (owner decision 13)
        self.assertTrue(_sef_schema_only(rec), rec.licence_decision)
        self.assertEqual(sefaria.load_report(root).invalid_manifests, [])


class SefariaLicenceFieldCaseTests(unittest.TestCase):
    """Review round 5, R3: a version file's 'License' / 'LICENSE' / 'licence' fields are read: each label is
    judged in full (restriction only), and licence fields that disagree make the record local-only.  A variant
    alone never establishes a licence (a record is never more open than when the variant was ignored)."""

    def _tree(self, fields, manifest=None) -> Path:
        d = _sefaria_tree(_tmp("r5_sef_case") / "targ")
        f = d / SEF_FILE
        j = json.loads(f.read_text(encoding="utf-8"))
        j.pop("license", None)
        j.update(fields)
        f.write_text(json.dumps(j), encoding="utf-8")
        if manifest is not None:
            (d / "LICENCE_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
        return d

    def test_variants_close(self):
        row = {"files": [{"path": SEF_FILE.as_posix(), "licence": "CC0"}]}
        cases = {
            "License NC + manifest CC0": ({"License": "CC BY-NC 4.0"}, row),
            "LICENSE NC + manifest CC0": ({"LICENSE": "CC BY-NC 4.0"}, row),
            "license CC0 + License NC": ({"license": "CC0", "License": "CC BY-NC 4.0"}, None),
            "license CC0 + LICENSE NC-ND": ({"license": "CC0", "LICENSE": "CC BY-NC-ND 4.0"}, None),
            "license CC0 + License NC URL": ({"license": "CC0", "License": NC_URL}, None),
            "license CC0 + License unknown": ({"license": "CC0", "License": "unknown"}, None),
            "license CC0 + License a number": ({"license": "CC0", "License": 7}, None),
            "license CC0 + Licence CC BY (disagree)": ({"license": "CC0", "Licence": "CC BY 4.0"}, None),
        }
        for case, (fields, man) in cases.items():
            with self.subTest(case=case):
                d = self._tree(fields, man)
                rec = sefaria.load_file(d / SEF_FILE)
                self.assertEqual(rec.distribution, "local_only", (case, rec.licence_decision))
                self.assertEqual([r.distribution for r in sefaria.load_report(d).records], ["local_only"])
                out = _tmp("r5_sef_case_out") / "out"
                code, so, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
                self.assertEqual(code, 0, err)
                self.assertNotIn(SEF_MARK, _all_text(out) + so.casefold(), case)
        rec = sefaria.load_file(self._tree({"license": "CC0", "Licence": "CC BY 4.0"}) / SEF_FILE)
        self.assertTrue(any("disagree" in x["detail"] for x in rec.licence_decision["local_only_details"]))

    def test_agreeing_or_lone_variants(self):
        rec = sefaria.load_file(self._tree({"license": "CC0", "License": "CC0"}) / SEF_FILE)
        # the labels agree; since repair 5 'License' is outside the known version-file schema (owner decision 13)
        self.assertTrue(_sef_schema_only(rec), rec.licence_decision)
        self.assertEqual(rec.licence, "CC0")
        lone = sefaria.load_file(self._tree({"License": "CC0"}) / SEF_FILE)
        self.assertEqual(lone.distribution, "local_only")         # no evidence: as before the variant was read
        self.assertIn(R.RIGHTS_UNVERIFIED, lone.licence_decision["local_only_reasons"])


# ---------------------------------------------------------------------------------------------------
# Round 5, repair 1: other spellings of a flag, permissions listed as restricted, nested licence labels and
# free text, URL forms; flags, counts and links stating no restriction leave an open source open
# ---------------------------------------------------------------------------------------------------

NC_SA_LEGALCODE = "https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode"
NC_URL_ESCAPED = NC_URL.replace("by-nc", "by%2Dnc")
CC0_URL = "https://creativecommons.org/publicdomain/zero/1.0/"

#: Restrictions stated with another spelling of a flag, a generic flag read with its key or descriptor, a
#: permission listed under a restriction key, or a flag below a data-like key: each closes a pack stream (payload
#: field), a Sefaria manifest row and a version file.
RESTRICTING_FIELDS = {
    "commercial_use 0": {"commercial_use": 0},
    "commercial_use '0'": {"commercial_use": "0"},
    "allowCommercialUse 0": {"allowCommercialUse": 0},
    "commercialUse 'No.'": {"commercialUse": "No."},
    "commercialUse 'never'": {"commercialUse": "never"},
    "commercialUse 'none'": {"commercialUse": "none"},
    "commercialUse 'off'": {"commercialUse": "off"},
    "commercialUse 'Nein'": {"commercialUse": "Nein"},
    "commercialUse ['no']": {"commercialUse": ["no"]},
    "commercial_use {allowed: false}": {"commercial_use": {"allowed": False}},
    "permissions {commercial: {allowed: false}}": {"permissions": {"commercial": {"allowed": False}}},
    "usage [{type: commercial, allowed: false}]": {"usage": [{"type": "commercial", "allowed": False}]},
    "restrictions {commercial: true}": {"restrictions": {"commercial": True}},
    "restrictions ['commercial use']": {"restrictions": ["commercial use"]},
    "limitations ['commercial-use']": {"limitations": ["commercial-use"]},
    "prohibitions ['commercial use']": {"prohibitions": ["commercial use"]},
    "derivatives 'not permitted'": {"derivatives": "not permitted"},
    "noncommercial 1": {"noncommercial": 1},
    "noncommercial 'Yes.'": {"noncommercial": "Yes."},
    "nc 'on'": {"nc": "on"},
    "nc_postings {noncommercial: true}": {"nc_postings": {"noncommercial": True}},
}

#: Fields that state no restriction: a count below a count key, an empty list, links whose host (not path) holds
#: 'nd' / 'nc'.  An open pack stream, a Sefaria manifest row and a manifest stay open with them.  (A state of the
#: work answered no -- 'modified', 'adapted', 'derivative', 'isDerivative', 'hasSharedRoots': false, 'changes_flags':
#: {'modified': 'no'} -- closes since repair 4: an action on the text answered no, ``ALLOW_LIST_CLOSURES``.)
OPEN_FIELDS = {
    "free_text false": {"free_text": False},
    "counts {NonCommercial: 5}": {"counts": {"NonCommercial": 5}},
    "excluded_by_reason {NonCommercial: 5}": {"excluded_by_reason": {"NonCommercial": 5}},
    "licence_counts {CC BY: 4, NC: 0}": {"licence_counts": {"CC BY": 4, "NC": 0}},
    "restricted_streams []": {"restricted_streams": []},
    "link at nd.edu": {"link": "https://archives.nd.edu/words.html"},
    "link at a .nc.gov host": {"link": "https://www.dbs.nc.gov/"},
    "source_link at ncbi": {"source_link": "https://www.ncbi.nlm.nih.gov/"},
}

#: The top-level strings of a version file are judged as written, host included, as before this round; links
#: below a top-level object are judged on their path.
FILE_OPEN_FIELDS = dict({k: v for k, v in OPEN_FIELDS.items() if "link" not in k},
                        links={"links": {"home": "https://archives.nd.edu/words.html",
                                         "mirror": "https://www.dbs.nc.gov/"}})


def _sef_case(file_fields=None, manifest=None, where: str = "root") -> Path:
    """A synthetic Sefaria tree (version file licensed CC0) with ``file_fields`` added to the version file and
    ``manifest`` written as LICENCE_MANIFEST.json at the root or in the file's folder."""
    root = _sefaria_tree(_tmp("r5b_sef") / "targ")
    if file_fields:
        f = root / SEF_FILE
        j = json.loads(f.read_text(encoding="utf-8"))
        j.update(file_fields)
        f.write_text(json.dumps(j, ensure_ascii=False), encoding="utf-8")
    if manifest is not None:
        d = root if where == "root" else root / "Onkelos"
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    return root


def _sef_dist(root: Path):
    """(``load_file`` distribution, ``load_report`` distributions, invalid manifests) of the synthetic file."""
    rep = sefaria.load_report(root)
    return (sefaria.load_file(root / SEF_FILE).distribution, [r.distribution for r in rep.records],
            rep.invalid_manifests)


def _sef_import_hides(testcase: unittest.TestCase, root: Path, case: str) -> None:
    """``versions import`` of ``root`` succeeds and writes no text of the synthetic file."""
    out = _tmp("r5b_sef_out") / "out"
    code, so, err = _run(["versions", "import", "--targum-dir", root, "--out", out, "--quiet"])
    testcase.assertEqual(code, 0, err)
    testcase.assertNotIn(SEF_MARK, _all_text(out) + so.casefold(), case)


def _sef_open_or_schema(testcase: unittest.TestCase, root: Path, fits: bool, case: str) -> None:
    """The synthetic record is open when the fields added keep to their place's known schema; otherwise it is
    local-only by the schema rule alone (review round 5, repair 5; owner decision 13), never by another rule."""
    if fits:
        testcase.assertEqual(_sef_dist(root), ("open", ["open"], []), case)
    else:
        rec = sefaria.load_file(root / SEF_FILE)
        testcase.assertTrue(_sef_schema_only(rec), (case, rec.licence_decision))


def _pack_open_or_schema(testcase: unittest.TestCase, pack_dir: Path, fits: bool, case: str) -> None:
    """The Greek stream of ``pack_dir`` is open when the fields added keep to the known schema; otherwise it is
    local-only by the schema rule alone (review round 5, repair 5; owner decision 13)."""
    g = P.ConcordancePack(pack_dir, open_only=False).lang("greek")
    if fits:
        testcase.assertEqual(g.distribution, "open", (case, g.rights))
    else:
        testcase.assertTrue(_pack_schema_only(g), (case, g.rights))


class FlagSpellingAndListTests(unittest.TestCase):
    """Review round 5, repair 1 (flags): '0', 'No.', 'never', 'none', 'off', 'Nein', ['no'] are 'no';
    ``{"commercial_use": {"allowed": false}}`` and ``[{"type": "commercial", "allowed": false}]`` read the generic
    flag with its key or descriptor; a permission listed under a restriction key is restricted; a state of the
    work ('modified', 'derivative', 'shared') and a count are not permissions."""

    def test_helpers(self):
        for k, v in [("commercial_use", "0"), ("allowCommercialUse", 0), ("commercialUse", "No."),
                     ("commercialUse", "never"), ("commercialUse", "none"), ("commercialUse", "off"),
                     ("commercialUse", "Nein"), ("commercialUse", ["no"]), ("noncommercial", 1),
                     ("derivatives", False), ("openAccess", False)]:
            with self.subTest(flag=(k, v)):
                t = exports.flag_restriction(k, v)
                self.assertIsNotNone(t)
                self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        generic = [("allowed", False, dict(parent="commercial_use")),
                   ("allowed", False, dict(siblings=exports.descriptor_words({"type": "commercial", "allowed": 0}))),
                   ("commercial", True, dict(parent="restrictions"))]
        for k, v, kw in generic:
            with self.subTest(generic=(k, v, kw)):
                t = exports.flag_restriction(k, v, **kw)
                self.assertIsNotNone(t)
                self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        for k, v, kw in [("allowed", False, {}), ("commercial", False, dict(parent="restrictions")),
                         ("free_text", False, {}), ("NonCommercial", 5, {}),
                         ("NonCommercial", 0, dict(counting=True)), ("untagged_share_of_tokens", 0, {})]:
            with self.subTest(no_flag=(k, v, kw)):
                self.assertIsNone(exports.flag_restriction(k, v, **kw))
        # since repair 4 an action on the text, or a state resulting from one, answered no closes (owner decision 13)
        for k, v, kw in [("modified", False, {}), ("adapted", False, {}), ("derivative", False, {}),
                         ("isDerivative", False, {}), ("shared", False, {}), ("distributed", False, {}),
                         ("reused", False, {}), ("hasSharedRoots", False, {}),
                         ("modified", "no", dict(parent="changes_flags"))]:
            with self.subTest(state=(k, v, kw)):
                self.assertIsNotNone(exports.flag_restriction(k, v, **kw))
        for key in ("counts", "excluded_by_reason", "licence_counts", "measured"):
            self.assertTrue(exports.counting_key(key), key)
        self.assertFalse(exports.counting_key("noncommercial"))
        self.assertIsNone(exports.key_restriction("NonCommercial", 5, counting=True))
        self.assertIsNone(exports.key_restriction("NC", 0, label=True, counting=True))
        self.assertIsNone(exports.key_restriction("restricted_streams", []))
        for key, text in [("restrictions", "commercial use"), ("limitations", "commercial-use"),
                          ("prohibitions", "Commercial use")]:
            t = exports.listed_restriction(key, text)
            self.assertIsNotNone(t, (key, text))
            self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        for key, text in [("restrictions", "commercial use is allowed"), ("notes", "commercial use"),
                          ("restrictions", "attribution")]:
            self.assertIsNone(exports.listed_restriction(key, text), (key, text))

    def test_pack(self):
        base = _tmp("r5b_pack_flags")
        for i, (case, fields) in enumerate(RESTRICTING_FIELDS.items()):
            with self.subTest(case=case):
                d = _pack(base / ("p%d" % i))
                _rewrite_payload(d, "grc", **fields)
                g = P.ConcordancePack(d).lang("greek")
                self.assertEqual(g.reason, P.PACK_EXCLUDED, (case, g.rights))
                self.assertIn(P.PACK_RIGHTS_LICENCE, g.rights["reasons"], case)
                self.assertEqual(P.ConcordancePack(d, open_only=False).lang("greek").distribution, "local_only")
        for i, case in enumerate(("commercial_use 0", "commercial_use {allowed: false}",
                                  "usage [{type: commercial, allowed: false}]", "restrictions ['commercial use']")):
            with self.subTest(cli=case):
                d = _pack(base / ("cli%d" % i))
                _rewrite_payload(d, "grc", **RESTRICTING_FIELDS[case])
                _compare_open(self, d, case)

    def test_sefaria_rows_and_files(self):
        f = SEF_FILE.as_posix()
        for case, fields in RESTRICTING_FIELDS.items():
            row = dict({"path": f, "licence": "CC0"}, **fields)
            for name, root in (("row", _sef_case(manifest={"files": [row]})),
                               ("file", _sef_case(file_fields=fields))):
                with self.subTest(case=case, where=name):
                    one, everything, invalid = _sef_dist(root)
                    self.assertEqual((one, everything, invalid), ("local_only", ["local_only"], []), case)
        for case in ("commercial_use 0", "usage [{type: commercial, allowed: false}]"):
            with self.subTest(cli=case):
                row = dict({"path": f, "licence": "CC0"}, **RESTRICTING_FIELDS[case])
                _sef_import_hides(self, _sef_case(manifest={"files": [row]}), case)
                _sef_import_hides(self, _sef_case(file_fields=RESTRICTING_FIELDS[case]), case)

    def test_fields_stating_no_restriction(self):
        # No flag, key or link rule closes these fields.  Since repair 5 their keys are outside the known schema of
        # every place, which alone closes the material there (owner decision 13).
        base = _tmp("r5b_pack_open")
        for i, (case, fields) in enumerate(OPEN_FIELDS.items()):
            with self.subTest(pack=case):
                d = _pack(base / ("p%d" % i), greek_marked=False)
                _rewrite_payload(d, "grc", **fields)
                _pack_open_or_schema(self, d, _fits("pack payload", fields), case)
                m = _pack(base / ("m%d" % i), greek_marked=False, manifest=dict(PACK_SCHEMA, **fields))
                _pack_open_or_schema(self, m, _fits("pack manifest", fields), case)
        f = SEF_FILE.as_posix()
        for case, fields in OPEN_FIELDS.items():
            with self.subTest(sefaria=case):
                row = dict({"path": f, "licence": "CC0"}, **fields)
                _sef_open_or_schema(self, _sef_case(manifest={"files": [row]}), _fits("row", fields), case)
                top = dict({"files": [{"path": f, "licence": "CC0"}]}, **fields)
                _sef_open_or_schema(self, _sef_case(manifest=top), _fits("manifest top level", fields), case)
        for case, fields in FILE_OPEN_FIELDS.items():
            with self.subTest(file=case):
                _sef_open_or_schema(self, _sef_case(file_fields=fields), _fits("file", fields), case)
        # since repair 5 an attribution entry's link must be one the committed pack carries: a link at nd.edu or a
        # .nc.gov host closes by the schema alone (owner decision 13), never by the link rule; the committed links
        # keep an open stream open
        d = _pack(base / "nd", greek_marked=False)
        _rewrite_payload(d, "grc", attribution=[
            {"data": ATTR_DATA, "licence": "CC BY 4.0", "link": "https://archives.nd.edu/words.html"},
            {"data": ATTR_DATA, "licence": "CC BY 4.0", "link": "https://www.dbs.nc.gov/"}])
        self.assertTrue(_pack_schema_only(P.ConcordancePack(d, open_only=False).lang("greek")))
        d = _pack(base / "cli", greek_marked=False)
        _rewrite_payload(d, "grc", attribution=[
            {"data": ATTR_DATA, "licence": "CC BY 4.0", "link": ATTR_LINK},
            {"data": "Latin lemmas and word families", "licence": "CC BY 4.0",
             "link": "https://github.com/PerseusDL/lexica"}])
        out = _tmp("r5b_pack_open_cli") / "out"
        code, so, err = _run(["compare", "--book", "psalms", "--chapter", "9-10", "--out", out, "--exports-root",
                              _exports(_tmp("r5b_pack_open_ex") / "exports"), "--pack-dir", d, "--quiet"])
        self.assertEqual(code, 0, err)


class NestedLicenceAndTextTests(unittest.TestCase):
    """Review round 5, repair 1 (R3 / R4 follow-up): a licence label nested in a manifest row, at a manifest's top
    level or in a version file ('{"source": {"license": ...}}', '{"versionInfo": {"License": ...}}') is judged in
    full -- restricted or unknown closes, the most restrictive label wins -- and free text stating a restriction in
    a non-rights field closes too, at the tree root and in the file's own folder."""

    ROW_FIELDS = {
        "source {license: NC}": {"source": {"license": "CC BY-NC 4.0"}},
        "meta {rights: NC}": {"meta": {"rights": "CC BY-NC 4.0"}},
        "upstream {licence: NC URL}": {"upstream": {"licence": NC_URL}},
        "description 'non-commercial use only'": {"description": "non-commercial use only"},
        "commercial_use 'prohibited'": {"commercial_use": "prohibited"},
        "versions [{license: NC}]": {"versions": [{"license": "CC BY-NC 4.0"}]},
        "rights_holder {licence: NC}": {"rights_holder": {"licence": "CC BY-NC 4.0"}},
        "source {License: unknown}": {"source": {"License": "unknown"}},
        "source {license: a number}": {"source": {"license": 4}},
        "source {license: a terms page URL only}": {"source": {"license": "https://example.org/terms"}},
        "source {license: [open deed URL]} (a URL alone)": {"source": {"license": [CC0_URL]}},
    }
    ROW_SECTIONS = ("versions [{license: NC}]",)
    TOP_FIELDS = {
        "source {licence: NC}": {"source": {"licence": "CC BY-NC 4.0"}},
        "description 'non-commercial use only'": {"description": "non-commercial use only"},
        "dataset {rights: {license: NC}}": {"dataset": {"rights": {"license": "CC BY-NC 4.0"}}},
        "license {name: CC0, url: NC deed}": {"license": {"name": "CC0", "url": NC_URL}},
        "license_url NC deed": {"license_url": NC_URL},
        "source NC deed": {"source": NC_URL},
    }
    FILE_FIELDS = {
        "source {license: NC}": {"source": {"license": "CC BY-NC 4.0"}},
        "description 'non-commercial use only'": {"description": "non-commercial use only"},
        "versionInfo {license: unknown}": {"versionInfo": {"license": "unknown"}},
        "versionInfo {License: 'CC BY 4.0 (personal use)'}": {"versionInfo": {"License": "CC BY 4.0 (personal use)"}},
        "rights {license: 'Not public domain'}": {"rights": {"license": "Not public domain"}},
        "versionInfo {license: NC}": {"versionInfo": {"license": "CC BY-NC 4.0"}},
        "terms {url: NC deed, percent-encoded}": {"terms": {"url": NC_URL_ESCAPED}},
    }

    def test_rows(self):
        f = SEF_FILE.as_posix()
        for case, fields in self.ROW_FIELDS.items():
            for where in ("root", "sub"):
                with self.subTest(case=case, where=where):
                    root = _sef_case(manifest={"files": [dict({"path": f, "licence": "CC0"}, **fields)]},
                                     where=where)
                    if case in self.ROW_SECTIONS:
                        # since review round 7 (C1) a row container inside a row ('versions': [...]) is a row the
                        # reader does not read: the whole manifest is invalid (listed in ``invalid_manifests``)
                        self.assertEqual(_sef_dist(root)[:2], ("local_only", ["local_only"]), case)
                        self.assertTrue(_sef_dist(root)[2], case)
                    else:
                        self.assertEqual(_sef_dist(root), ("local_only", ["local_only"], []), case)
                    if where == "root":
                        _sef_import_hides(self, root, case)

    def test_manifest_top_level(self):
        f = SEF_FILE.as_posix()
        for case, fields in self.TOP_FIELDS.items():
            with self.subTest(case=case):
                root = _sef_case(manifest=dict({"files": [{"path": f, "licence": "CC0"}]}, **fields))
                # since repair 5 a top-level key or value form outside the known schema also makes the manifest
                # invalid (listed in ``invalid_manifests``)
                self.assertEqual(_sef_dist(root)[:2], ("local_only", ["local_only"]), case)
                _sef_import_hides(self, root, case)

    def test_version_files(self):
        for case, fields in self.FILE_FIELDS.items():
            with self.subTest(case=case):
                root = _sef_case(file_fields=fields)
                self.assertEqual(_sef_dist(root), ("local_only", ["local_only"], []), case)
                _sef_import_hides(self, root, case)

    def test_most_restrictive_nested_label_wins_and_stays_open(self):
        # The most restrictive label still wins the record's licence.  Since repair 5 'versionInfo', 'rights' and
        # a row's 'source' are outside the known schemas, which alone close the record (owner decision 13).
        rec = sefaria.load_file(_sef_case(file_fields={"versionInfo": {"license": "CC BY-SA 3.0"}}) / SEF_FILE)
        self.assertTrue(_sef_schema_only(rec), rec.licence_decision)
        self.assertEqual(rec.licence, "CC BY-SA 3.0")
        same = sefaria.load_file(_sef_case(file_fields={"rights": {"license": "CC0", "url": CC0_URL}}) / SEF_FILE)
        self.assertTrue(_sef_schema_only(same), same.licence_decision)
        self.assertEqual(same.licence, "CC0")
        f = SEF_FILE.as_posix()
        for nested in ({"license": ["CC0", CC0_URL]}, {"license": {"name": "CC0", "url": CC0_URL}}):
            with self.subTest(nested=nested):
                root = _sef_case(manifest={"files": [{"path": f, "licence": "CC0", "source": nested}]})
                _sef_open_or_schema(self, root, False, str(nested))       # a URL beside its label: no restriction

    def test_pack_nested_label(self):
        d = _pack(_tmp("r5b_pack_nested") / "p")
        _rewrite_payload(d, "grc", attribution=[{"data": "Greek lemmas", "licence": "CC BY 4.0 (personal use)"}])
        g = P.ConcordancePack(d).lang("greek")
        self.assertEqual(g.reason, P.PACK_EXCLUDED, g.rights)
        self.assertIn(P.PACK_RIGHTS_LICENCE, g.rights["reasons"])
        _compare_open(self, d, "attribution licence 'CC BY 4.0 (personal use)'")


class LicenceUrlFormTests(unittest.TestCase):
    """Review round 5, repair 1 (URLs): a URL outside a licence label is judged on its path, query and fragment, as
    written and percent-decoded, never its host: an NC / ND deed in any spelling closes (percent-encoded hyphen,
    angle brackets, legal code), a host such as 'archives.nd.edu' does not; a URL under a primary licence key
    beside a licence label of the same scope accompanies it; an auxiliary licence URL beside a Sefaria row's
    licence is restriction only."""

    CLOSING_PACK = {
        "licence_url percent-encoded NC deed": {"licence_url": NC_URL_ESCAPED},
        "licence_url lower-case percent escape": {"licence_url": NC_SA_URL.replace("by-nc", "by%2dnc")},
        "attribution link in angle brackets": {"attribution": [{"data": "x", "licence": "CC BY 4.0",
                                                                "link": "<%s>" % NC_SA_LEGALCODE}]},
        "notes link without a scheme": {"notes": "see creativecommons.org/licenses/by-nc/4.0/ for terms"},
        "licence list [CC BY, NC deed]": {"licence": ["CC BY 4.0", NC_URL]},
    }

    def test_url_forms(self):
        forms = exports.judged_forms("https://creativecommons.org/licenses/by%2Dnc/4.0/")
        self.assertIn("/licenses/by-nc/4.0/", forms)
        self.assertEqual(exports.judged_forms("https://archives.nd.edu/words.html"), [])   # no deed token
        self.assertTrue(exports.is_url("<%s>" % NC_SA_LEGALCODE))
        self.assertTrue(any(exports.licence_verdict(x)[0] == exports.LICENCE_RESTRICTED
                            for x in exports.judged_forms("<%s>" % NC_SA_LEGALCODE)))
        self.assertEqual(exports.judged_forms("CC BY 4.0"), ["CC BY 4.0"])

    def test_pack_closing(self):
        base = _tmp("r5b_pack_urls")
        for i, (case, fields) in enumerate(self.CLOSING_PACK.items()):
            with self.subTest(case=case):
                d = _pack(base / ("p%d" % i))
                _rewrite_payload(d, "grc", **fields)
                g = P.ConcordancePack(d).lang("greek")
                self.assertEqual(g.reason, P.PACK_EXCLUDED, (case, g.rights))
                self.assertIn(P.PACK_RIGHTS_LICENCE, g.rights["reasons"], case)
        d = _pack(base / "cli")
        _rewrite_payload(d, "grc", **self.CLOSING_PACK["licence_url percent-encoded NC deed"])
        _compare_open(self, d, "licence_url percent-encoded NC deed")

    def test_pack_staying_open(self):
        base = _tmp("r5b_pack_urls_ok")
        # a payload licence given as a list or an object is not the file's own top-level label (as before this
        # round), so these cases name the stream's licence in manifest.json, as the committed pack does
        named = dict(PACK_SCHEMA, licences={GRC: "CC BY 4.0"})
        cases = {
            "payload licence [CC BY, its deed URL]": dict(payload={"licence": ["CC BY 4.0", BY_URL]}, manifest=named),
            "attribution links of the committed pack": dict(manifest=dict(PACK_SCHEMA, attribution=[
                {"data": ATTR_DATA, "source": ATTR_SOURCE, "licence": "CC BY 4.0", "link": ATTR_LINK},
                {"data": "Latin lemmas and word families", "licence": "CC BY 4.0",
                 "link": "https://github.com/PerseusDL/lexica"}])),
            "attribution links at nd.edu / nc.gov / ncbi": dict(manifest=dict(PACK_SCHEMA, attribution=[
                {"data": "Latin forms", "source": "Whitaker", "licence": "CC BY 4.0",
                 "link": "https://archives.nd.edu/words.html"},
                {"data": "x", "licence": "CC BY 4.0", "link": "https://www.dbs.nc.gov/"},
                {"data": "y", "licence": "CC BY 4.0", "link": "https://www.ncbi.nlm.nih.gov/"}])),
            "payload licence {name, url}": dict(payload={"licence": {"name": "CC BY 4.0", "url": BY_URL}},
                                                manifest=named),
        }
        for i, (case, spec) in enumerate(cases.items()):
            with self.subTest(case=case):
                d = _pack(base / ("p%d" % i), greek_marked=False, manifest=spec.get("manifest"))
                if spec.get("payload"):
                    _rewrite_payload(d, "grc", **spec["payload"])
                # since repair 5 a pack file's 'licence' is a label, never a list or an object, and an attribution
                # entry holds only the committed pack's strings (links at nd.edu / nc.gov / ncbi close by the schema
                # alone, owner decision 13)
                fits = _fits("pack payload", spec.get("payload") or {}) and not exports.schema_findings(
                    spec.get("manifest") or PACK_SCHEMA, P.MANIFEST_SCHEMA)
                _pack_open_or_schema(self, d, fits, case)

    def test_sefaria_rows(self):
        f = SEF_FILE.as_posix()
        open_rows = {
            "license_url CC0 deed beside CC0": {"license_url": CC0_URL},
        }
        # since repair 4 a link in a licence-scoped field must be a recognised open licence URL (the allow-list rule,
        # owner decision 13): a link to another page there closes the row's file
        for case, fields in {
                "licence_link wikisource page": {"licence_link": "https://he.wikisource.org/wiki/%D7%AA%D7%A8%D7%92"},
                "license_source Sefaria page": {"license_source": "https://www.sefaria.org/Onkelos_Genesis?lang=bi"},
                "licence_notes link at nd.edu": {"licence_notes": "https://archives.nd.edu/words.html"}}.items():
            with self.subTest(allow_list=case):
                root = _sef_case(manifest={"files": [dict({"path": f, "licence": "CC0"}, **fields)]})
                self.assertEqual(_sef_dist(root)[:2], ("local_only", ["local_only"]), case)
        for case, fields in open_rows.items():
            for section in ("files", "kept"):
                with self.subTest(case=case, section=section):
                    root = _sef_case(manifest={section: [dict({"path": f, "licence": "CC0"}, **fields)]})
                    # no restriction; since repair 5 'license_url' is outside the known row schema (decision 13)
                    _sef_open_or_schema(self, root, _fits("row", fields), case)
        top = _sef_case(manifest={"license": {"name": "CC0", "url": CC0_URL}, "files": [{"path": f, "licence": "CC0"}]})
        self.assertEqual(_sef_dist(top), ("open", ["open"], []))
        for case, fields in {"licence_url percent-encoded NC deed": {
                                 "licence_url": "https://creativecommons.org/licenses/by%2Dnc/4.0/"},
                             "license_link NC-SA legal code": {"license_link": NC_SA_LEGALCODE}}.items():
            with self.subTest(closing=case):
                root = _sef_case(manifest={"files": [dict({"path": f, "licence": "CC0"}, **fields)]})
                self.assertEqual(_sef_dist(root), ("local_only", ["local_only"], []), case)
        only_url = _sef_case(manifest={"files": [{"path": f, "license_url": CC0_URL}]})
        _sef_open_or_schema(self, only_url, False, "license_url only")      # the row schema closes (repair 5)
        rec = sefaria.load_file(_sef_case(file_fields={"license": None},
                                          manifest={"files": [{"path": f, "license_url": CC0_URL}]}) / SEF_FILE)
        self.assertEqual(rec.distribution, "local_only", rec.licence_decision)       # a URL alone is no evidence


# ---------------------------------------------------------------------------------------------------
# Round 5, repair 2: '-able' flags and other phrasings, metadata under data-like keys, HTML attributes, licence-named
# fields, labels keyed below a licence key, path-named row fields, structure fields, URL and data-string edges;
# descriptive fields and links to copyright / permission / terms pages leave an open source open
# ---------------------------------------------------------------------------------------------------

#: A permission set to no or unknown in other phrasings ('-able' adjectives, 'denied', 'nope', 'F', '✗', 0.0, 'n/a'),
#: a list of permitted uses naming only limited ones, 'private': true: each closes a pack stream (payload field), a
#: Sefaria manifest row and a version file.
RESTRICTING_FIELDS_2 = {
    "redistributable false": {"redistributable": False},
    "isRedistributable false": {"isRedistributable": False},
    "distributable 'no'": {"distributable": "no"},
    "shareable false": {"shareable": False},
    "sharable false": {"sharable": False},
    "reusable false": {"reusable": False},
    "copyable false": {"copyable": False},
    "publicly_redistributable false": {"publicly_redistributable": False},
    "commercial_use 'denied'": {"commercial_use": "denied"},
    "allowCommercialUse 'nope'": {"allowCommercialUse": "nope"},
    "allowCommercialUse 'F'": {"allowCommercialUse": "F"},
    "allowCommercialUse 'falsch'": {"allowCommercialUse": "falsch"},
    "allowCommercialUse '✗'": {"allowCommercialUse": "✗"},
    "allowCommercialUse 0.0": {"allowCommercialUse": 0.0},
    "commercialUseAllowed 'n/a'": {"commercialUseAllowed": "n/a"},
    "permitted_use 'research'": {"permitted_use": "research"},
    "allowedUses ['academic', 'teaching']": {"allowedUses": ["academic", "teaching"]},
    "private true": {"private": True},
}

#: Fields that describe the work or link to a page and state no restriction: what was changed ('modifications':
#: 'none', 'copies': 0), 'public_domain': false on an openly licensed source, 'hasCopies': false, a permitted-use list
#: that includes commercial use, and links to a copyright, permission or terms page or to an owner whose name starts
#: with 'nc'.  An open pack stream, a Sefaria manifest row and a manifest's top level stay open with them.
#: ('adaptations': 'none' and 'sharing': 'none' close since repair 3: ``ConservativeClosureTests``; 'hasCopies':
#: false closes since repair 4: ``ALLOW_LIST_CLOSURES``.)
OPEN_FIELDS_2 = {
    "modifications 'none'": {"modifications": "none"},
    "copies 0": {"copies": 0},
    "change_log {modifications: 0, additions: 3}": {"change_log": {"modifications": 0, "additions": 3}},
    "public_domain false": {"public_domain": False},
    "allowedUses ['research', 'commercial']": {"allowedUses": ["research", "commercial"]},
    "link to a copyright page": {"link": "https://example.org/web/copyright.htm"},
    "link to a permission page": {"link": "https://example.org/policy/permission.html"},
    "link to terms of use": {"link": "https://example.org/terms-of-use"},
    "link to copyright and permissions": {"link": "https://example.org/about/copyright-and-permissions/"},
    "link to an owner starting with 'nc'": {"link": "https://github.com/ncsomeone/synthetic-lemmas"},
    "source_url ending /Copyright": {"source_url": "https://example.org/lexicon/Copyright"},
}

#: In a version file the top-level strings are judged as written (host and path included, as at 3f01b97), so the
#: links sit one level down there.
FILE_OPEN_FIELDS_2 = dict({k: v for k, v in OPEN_FIELDS_2.items() if "link" not in k and "source_url" not in k},
                          links={"links": {"l%d" % i: list(v.values())[0]
                                           for i, (k, v) in enumerate(OPEN_FIELDS_2.items())
                                           if "link" in k or "source_url" in k}})


class FlagPhrasingTests(unittest.TestCase):
    """Review round 5, repair 2 (R4 / V5): '-able' permission adjectives ('redistributable': false), more 'no'
    spellings ('denied', 'nope', 'F', 'falsch', '✗', 0.0), an unknown answer for a permission ('n/a'), a
    permitted-use list naming only limited uses and 'private': true close a pack stream, a Sefaria manifest row and a
    version file; a 'none' / 0 that states what was done ('modifications': 'none', 'copies': 0), 'public_domain':
    false and 'hasCopies': false do not."""

    def test_helpers(self):
        for k, v in [(k, v) for f in RESTRICTING_FIELDS_2.values() for k, v in f.items()]:
            with self.subTest(flag=(k, v)):
                t = exports.flag_restriction(k, v)
                self.assertIsNotNone(t)
                self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
                self.assertIsNotNone(exports.explicit_restriction(t), t)
        for k, v in [("modifications", "none"), ("copies", 0), ("modifications", 0),
                     ("public_domain", False), ("isPublicDomain", "no"),
                     ("allowedUses", ["research", "commercial"]),
                     ("permitted_use", "any"), ("redistributable", "yes"), ("private", False),
                     ("status", "n/a")]:
            with self.subTest(no_flag=(k, v)):
                self.assertIsNone(exports.flag_restriction(k, v))
        # a quantity answer still closes a key naming an activity; a clear 'no' closes any permission key; since
        # repair 3 (structural rule) 'none' on a permission noun other than a record of changes ('adaptations',
        # 'sharing') and an unknown answer for any permission close too (owner decision 13)
        for k, v in [("commercialUse", "none"), ("commercial_use", 0), ("allowModifications", "none"),
                     ("modifications", "No"), ("derivatives", False), ("hasCommercialRights", False),
                     ("adaptations", "none"), ("sharing", "none"), ("modifications", "unknown"),
                     ("hasCopies", False), ("hasModifications", "no")]:       # repair 4: an action answered no
            with self.subTest(still=(k, v)):
                self.assertIsNotNone(exports.flag_restriction(k, v))

    def test_pack_rows_and_files(self):
        base = _tmp("r5c_pack_flags")
        f = SEF_FILE.as_posix()
        for i, (case, fields) in enumerate(RESTRICTING_FIELDS_2.items()):
            with self.subTest(pack=case):
                d = _pack(base / ("p%d" % i))
                _rewrite_payload(d, "grc", **fields)
                g = P.ConcordancePack(d).lang("greek")
                self.assertEqual(g.reason, P.PACK_EXCLUDED, (case, g.rights))
                self.assertIn(P.PACK_RIGHTS_LICENCE, g.rights["reasons"], case)
            row = dict({"path": f, "licence": "CC0"}, **fields)
            for name, root in (("row", _sef_case(manifest={"files": [row]})), ("file", _sef_case(file_fields=fields))):
                with self.subTest(case=case, where=name):
                    self.assertEqual(_sef_dist(root), ("local_only", ["local_only"], []), case)
        d = _pack(base / "cli")
        _rewrite_payload(d, "grc", redistributable=False)
        _compare_open(self, d, "redistributable false")
        _sef_import_hides(self, _sef_case(file_fields={"redistributable": False}), "file redistributable false")
        _sef_import_hides(self, _sef_case(manifest={"files": [{"path": f, "licence": "CC0", "shareable": False}]}),
                          "row shareable false")

    def test_descriptive_fields_and_page_links_stay_open(self):
        base = _tmp("r5c_open")
        f = SEF_FILE.as_posix()
        # No flag, key or link rule closes these fields.  Since repair 5 their keys are outside the known schema
        # of every place (an attribution entry has only 'data', 'source', 'licence' and 'link'), which alone
        # closes the material there (owner decision 13); a link in a known link field stays open.
        for i, (case, fields) in enumerate(OPEN_FIELDS_2.items()):
            with self.subTest(pack=case):
                d = _pack(base / ("p%d" % i), greek_marked=False)
                _rewrite_payload(d, "grc", **fields)
                _pack_open_or_schema(self, d, _fits("pack payload", fields), case)
                man = dict(PACK_SCHEMA, attribution=[dict({"data": ATTR_DATA, "licence": "CC BY 4.0"}, **fields)],
                           **fields)
                m = _pack(base / ("m%d" % i), greek_marked=False, manifest=man)
                _pack_open_or_schema(self, m, not exports.schema_findings(man, P.MANIFEST_SCHEMA), case)
                if "link" in fields:
                    # an attribution link the committed pack does not carry closes by the schema alone (repair 5)
                    man = dict(PACK_SCHEMA, attribution=[dict({"data": ATTR_DATA, "licence": "CC BY 4.0"}, **fields)])
                    a = _pack(base / ("a%d" % i), greek_marked=False, manifest=man)
                    _pack_open_or_schema(self, a, not exports.schema_findings(man, P.MANIFEST_SCHEMA), case)
            with self.subTest(sefaria=case):
                row = dict({"path": f, "licence": "CC0"}, **fields)
                _sef_open_or_schema(self, _sef_case(manifest={"files": [row]}), _fits("row", fields), case)
                top = dict({"files": [{"path": f, "licence": "CC0"}]}, **fields)
                _sef_open_or_schema(self, _sef_case(manifest=top), _fits("manifest top level", fields), case)
        for case, fields in FILE_OPEN_FIELDS_2.items():
            with self.subTest(file=case):
                _sef_open_or_schema(self, _sef_case(file_fields=fields), _fits("file", fields), case)
        d = _pack(base / "cli", greek_marked=False, manifest=dict(PACK_SCHEMA, attribution=[
            {"data": ATTR_DATA, "licence": "CC BY 4.0", "link": "https://github.com/openscriptures/GreekResources"}]))
        out = _tmp("r5c_open_cli") / "out"
        code, so, err = _run(["compare", "--book", "psalms", "--chapter", "9-10", "--out", out, "--exports-root",
                              _exports(_tmp("r5c_open_ex") / "exports"), "--pack-dir", d, "--quiet"])
        self.assertEqual(code, 0, err)
        root = _sef_case(file_fields={"versionNotes": 'See <a href="https://example.org/copyright-policy">the '
                                                      'policy</a>.'}, manifest={"files": [{"path": f, "licence": "CC0"}]})
        out = _tmp("r5c_open_sef") / "out"
        code, so, err = _run(["versions", "import", "--targum-dir", root, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn(SEF_MARK, _all_text(out))                      # the open record's text is written


class PackDataKeyTests(unittest.TestCase):
    """Review round 5, repair 2 (R4, pre-existing at 3f01b97): only the payload's own data keys -- the exact
    top-level keys the loader reads -- are skipped.  A manifest.json section named like a data key ('lemmas',
    'books', 'Lemmas', 'lemma_postings'), a payload key spelt otherwise (' books') and metadata below a key ending in
    'postings' are judged; base64 postings strings stay data and the committed pack stays open."""

    CASES = {
        "manifest 'lemmas' section licence NC": dict(manifest=dict(PACK_SCHEMA, lemmas={
            "source": "Synthetic", "licence": "CC BY-NC 4.0"})),
        "manifest 'books' section licence NC-ND": dict(manifest=dict(PACK_SCHEMA, books={
            "licence": "CC BY-NC-ND 4.0"})),
        "manifest 'lemma_postings' licence NC": dict(manifest=dict(PACK_SCHEMA, lemma_postings={
            "licence": "CC BY-NC 4.0"})),
        "manifest 'Lemmas' licence NC": dict(manifest=dict(PACK_SCHEMA, Lemmas={"licence": "CC BY-NC 4.0"})),
        "manifest 'roots' notes": dict(manifest=dict(PACK_SCHEMA, roots={"notes": "non-commercial use only"})),
        "payload ' books' (leading space) licence NC": dict(payload={" books": {"licence": "CC BY-NC 4.0"}}),
        "payload extra_postings licence NC": dict(payload={"extra_postings": {"licence": "CC BY-NC 4.0"}}),
        "payload extra_postings notes": dict(payload={"extra_postings": {"notes": "non-commercial use only"}}),
        "payload nc_postings string": dict(payload={"nc_postings": "CC BY-NC 4.0"}),
        "manifest grc_postings licence NC": dict(manifest=dict(PACK_SCHEMA, grc_postings={"licence": "CC BY-NC 4.0"})),
    }

    def test_library_gate(self):
        base = _tmp("r5c_datakeys")
        for i, (case, spec) in enumerate(self.CASES.items()):
            with self.subTest(case=case):
                d = _pack_case(base, "p%d" % i, spec)
                g = P.ConcordancePack(d).lang("greek")
                self.assertEqual(g.reason, P.PACK_EXCLUDED, (case, g.rights))
                # a manifest key outside the known schema makes the manifest unusable (repair 5): every stream
                self.assertIn(P.PACK_RIGHTS_MANIFEST if "manifest" in spec else P.PACK_RIGHTS_LICENCE,
                              g.rights["reasons"], case)
        for case in ("manifest 'lemmas' section licence NC", "payload extra_postings licence NC"):
            with self.subTest(cli=case):
                _compare_open(self, _pack_case(base, "cli%d" % len(case), self.CASES[case]), case)

    def test_postings_data_stays_open(self):
        d = _pack(_tmp("r5c_datakeys_ok") / "p", greek_marked=False)
        _rewrite_payload(d, "grc", extra_postings={"1": "mvviBOq/BarmF6biywT0hMwJ4LTaBNKNBvCukCbU", "2": "AQI=",
                                                   "3": "NCdF+9", "4": "ncNDnc1/" * 12})
        # the postings strings state nothing; since repair 5 only the exact data keys are data, and
        # 'extra_postings' is outside the known schema of a pack file (owner decision 13)
        self.assertTrue(_pack_schema_only(P.ConcordancePack(d, open_only=False).lang("greek")))
        self.assertEqual(P.ConcordancePack(_pack(_tmp("r5c_datakeys_ok") / "q", greek_marked=False))
                         .local_only_streams(), [])
        self.assertTrue(P._data_string("mvviBOq/BarmF6biywT0hMwJ4LTaBNKNBvCukCbU", postings=True))
        self.assertFalse(P._data_string("NonCommercialUseOnly" * 5))           # letters only: text
        self.assertFalse(P._data_string("NonCommercial", postings=True))


class PrimaryKeyLabelTests(unittest.TestCase):
    """Review round 5, repair 2 (R4 mapping keys): directly below a licence key a key can only be a label, so a
    restricted licence named as a key closes the stream whatever its value ('', [], {}, false); a flag-shaped key
    ('noncommercial': false) is left to the flag rule."""

    OWN = dict(PACK_SCHEMA, licences={GRC: "CC BY 4.0"})
    CASES = {
        "licence {NC label: ''}": dict(payload={"licence": {"CC BY-NC 4.0": ""}}, manifest=OWN),
        "licence {NC deed URL: ''}": dict(payload={"licence": {NC_URL: ""}}, manifest=OWN),
        "rights {NC label: []}": dict(payload={"rights": {"CC BY-NC 4.0": []}}),
        "rights {NC label: {}}": dict(payload={"rights": {"CC BY-NC 4.0": {}}}),
        "licence {NC label: false}": dict(payload={"licence": {"CC BY-NC 4.0": False}}, manifest=OWN),
    }

    def test_pack(self):
        base = _tmp("r5c_keys")
        for i, (case, spec) in enumerate(self.CASES.items()):
            with self.subTest(case=case):
                d = _pack_case(base, "p%d" % i, spec)
                g = P.ConcordancePack(d).lang("greek")
                self.assertEqual(g.reason, P.PACK_EXCLUDED, (case, g.rights))
                self.assertIn(P.PACK_RIGHTS_LICENCE, g.rights["reasons"], case)
        _compare_open(self, _pack_case(base, "cli", self.CASES["licence {NC label: ''}"]), "licence {NC label: ''}")
        self.assertIsNone(exports.key_restriction("noncommercial", False, label=True, any_value=True))
        self.assertEqual(exports.key_restriction("CC BY-NC 4.0", "", label=True, any_value=True), "CC BY-NC 4.0")

    def test_sefaria(self):
        f = SEF_FILE.as_posix()
        cases = {
            "row source {license: {NC label: ''}}": dict(manifest={"files": [
                {"path": f, "licence": "CC0", "source": {"license": {"CC BY-NC 4.0": ""}}}]}),
            "file versionInfo {license: {NC label: false}}": dict(file_fields={
                "versionInfo": {"license": {"CC BY-NC 4.0": False}}}),
            "file versionInfo {licenseName: {NC deed URL: []}}": dict(file_fields={
                "versionInfo": {"licenseName": {NC_URL: []}}}),
        }
        for case, spec in cases.items():
            with self.subTest(case=case):
                root = _sef_case(**spec)
                self.assertEqual(_sef_dist(root), ("local_only", ["local_only"], []), case)
        _sef_import_hides(self, _sef_case(**cases["file versionInfo {license: {NC label: false}}"]), "file key")


class SefariaFieldShapeTests(unittest.TestCase):
    """Review round 5, repair 2 (R3 / V2 / V4, R2 / R4 rows): a licence link or attribute text inside HTML
    ('<a href="<NC deed>">', '<img alt="non-commercial use only">') is judged like the same text written plainly; a
    field naming a licence ('licenseType', 'licence_label', 'license_id'; camelCase nested 'licenseName') is judged
    in full (unknown closes); a manifest row's path-named field closes unless it holds the row's path; a version
    file's 'schema' is judged for nested licence labels and its 'sectionNames' as text."""

    FILE_CASES = {
        "versionNotes <a href=NC deed>": {"versionNotes": 'Licensed under <a href="%s">this licence</a>.' % NC_URL},
        "versionNotes <a href=NC deed> single quotes": {"versionNotes": "Text: <a href='%s'>terms</a>" % NC_URL},
        "versionNotesInHebrew <a href=NC-SA deed>": {"versionNotesInHebrew": '<a href="%s">x</a>' % NC_SA_URL},
        "nested {about: <a href=NC deed>}": {"versionInfo": {"about": '<a href=%s>x</a>' % NC_URL}},
        "versionNotes <img alt=...>": {"versionNotes": "<img src='x.png' alt='non-commercial use only'>"},
        "licenseType unknown": {"licenseType": "unknown"},
        "licence_label unknown": {"licence_label": "unknown"},
        "license_id 'see terms'": {"license_id": "see terms"},
        "nested versionInfo {licenseType: unknown}": {"versionInfo": {"licenseType": "unknown"}},
        "schema {license: NC}": {"schema": {"license": "CC BY-NC 4.0"}},
        "sectionNames [Chapter, NC label]": {"sectionNames": ["Chapter", "CC BY-NC 4.0"]},
    }

    def test_version_files(self):
        for case, fields in self.FILE_CASES.items():
            with self.subTest(case=case):
                root = _sef_case(file_fields=fields)
                self.assertEqual(_sef_dist(root), ("local_only", ["local_only"], []), case)
        _sef_import_hides(self, _sef_case(file_fields=self.FILE_CASES["versionNotes <a href=NC deed>"]), "href")
        _sef_import_hides(self, _sef_case(file_fields=self.FILE_CASES["licenseType unknown"]), "licenseType")
        # since repair 5 'licenseName', 'versionInfo' and a schema node's 'titles' / 'sectionNames' are outside the
        # known version-file schema (owner decision 13); 'versionNotes' and 'sectionNames' keep to it
        for case, fields in {"versionNotes <a href=open deed>": {"versionNotes": '<a href="%s">CC0</a>' % CC0_URL},
                             "licenseName CC0": {"licenseName": "CC0"},
                             "nested versionInfo {licenseName: CC0}": {"versionInfo": {"licenseName": "CC0"}},
                             "schema with titles": {"schema": {"titles": [{"text": "Genesis", "lang": "en"}],
                                                               "sectionNames": ["Chapter", "Verse"]}},
                             "schema with nodes": {"schema": {"heTitle": "x", "enTitle": "Onkelos Genesis",
                                                              "key": "Onkelos Genesis",
                                                              "nodes": [{"heTitle": "y", "enTitle": "Genesis"}]}},
                             "sectionNames [Chapter, Verse]": {"sectionNames": ["Chapter", "Verse"]}}.items():
            with self.subTest(open=case):
                _sef_open_or_schema(self, _sef_case(file_fields=fields), _fits("file", fields), case)

    def test_rows(self):
        f = SEF_FILE.as_posix()
        closing = {
            "json {license: NC}": {"json": {"license": "CC BY-NC 4.0"}},
            "target 'non-commercial use only'": {"target": "non-commercial use only"},
            "name 'CC BY-NC 4.0 edition'": {"name": "CC BY-NC 4.0 edition"},
            "source {licenseName: unknown}": {"source": {"licenseName": "unknown"}},
        }
        for case, fields in closing.items():
            with self.subTest(case=case):
                root = _sef_case(manifest={"files": [dict({"path": f, "licence": "CC0"}, **fields)]})
                self.assertEqual(_sef_dist(root), ("local_only", ["local_only"], []), case)
        for case, fields in {"target holds a path": {"target": "out/onkelos_genesis_synthetic.json"},
                             "name holds the row's path": None}.items():
            with self.subTest(open=case):
                row = {"name": f, "licence": "CC0"} if fields is None else dict({"path": f, "licence": "CC0"}, **fields)
                self.assertEqual(_sef_dist(_sef_case(manifest={"files": [row]})), ("open", ["open"], []), case)


class UrlEdgeTests(unittest.TestCase):
    """Review round 5, repair 2 (V3 / V4): a URL's path is judged for licence-deed restriction tokens only, decoded
    until stable and with its user information; a creativecommons.org licence other than CC BY / CC BY-SA is
    restricted; a long string of letters only is text, not data."""

    OWN = dict(PACK_SCHEMA, licences={GRC: "CC BY 4.0"})
    CASES = {
        "notes 'NonCommercialUseOnly' x5 (letters only)": dict(payload={"notes": "NonCommercialUseOnly" * 5}),
        "licence [CC BY, double-encoded NC deed]": dict(payload={"licence": [
            "CC BY 4.0", NC_URL.replace("by-nc", "by%252Dnc")]}, manifest=OWN),
        "licence [CC BY, CC Sampling deed]": dict(payload={"licence": [
            "CC BY 4.0", "https://creativecommons.org/licenses/sampling/1.0/"]}, manifest=OWN),
        "licence {name CC BY, url with NC user information}": dict(payload={"licence": {
            "name": "CC BY 4.0", "url": "https://by-nc@creativecommons.org/x"}}, manifest=OWN),
    }

    def test_helpers(self):
        self.assertEqual(exports.judged_forms("https://archives.nd.edu/words.html"), [])
        self.assertEqual(exports.judged_forms("https://example.org/web/copyright.htm"), [])
        self.assertEqual(exports.judged_forms("https://github.com/ncsomeone/x"), [])
        self.assertIn("/licenses/by-nc/4.0/", exports.judged_forms(NC_URL.replace("by-nc", "by%252Dnc")))
        self.assertTrue(exports.judged_forms("https://creativecommons.org/licenses/sampling+/1.0/"))
        self.assertEqual(exports.judged_forms(BY_URL), [])
        self.assertEqual(exports.judged_forms(CC0_URL), [])
        self.assertEqual(exports.key_restriction("https://example.org/web/copyright.htm", ["x"]), None)

    def test_pack(self):
        base = _tmp("r5c_urls")
        for i, (case, spec) in enumerate(self.CASES.items()):
            with self.subTest(case=case):
                d = _pack_case(base, "p%d" % i, spec)
                g = P.ConcordancePack(d).lang("greek")
                self.assertEqual(g.reason, P.PACK_EXCLUDED, (case, g.rights))
                self.assertIn(P.PACK_RIGHTS_LICENCE, g.rights["reasons"], case)
        _compare_open(self, _pack_case(base, "cli", self.CASES["licence [CC BY, CC Sampling deed]"]), "sampling")


# ---------------------------------------------------------------------------------------------------
# review round 5, repair 3: the structural fail-closed rule and the verifier's round-2 findings
# ---------------------------------------------------------------------------------------------------

#: Restrictions the round-2 verifier found open (value phrasings, generic sub-keys, nested lists, 'none' / 0 /
#: unknown answers for a permission, other-language keys and values, layer words, restriction lists under other
#: key words, exclusion / denial words, URL forms).  Each closes a pack stream (payload and manifest), a Sefaria
#: manifest row, a manifest's top level and a version file (top level and nested).
RESTRICTING_FIELDS_3 = {
    "A1 commercial_use 'No (contact the owner)'": {"commercial_use": "No (contact the owner)"},
    "A2 commercial_use 'no - ask first'": {"commercial_use": "no - ask first"},
    "A3 commercial_use 'excluded'": {"commercial_use": "excluded"},
    "A4 commercial_use 'not granted'": {"commercial_use": "not granted"},
    "A5 commercial_use 'requires a separate licence'": {"commercial_use": "requires a separate licence"},
    "A6 commercial_use {status: 'no'}": {"commercial_use": {"status": "no"}},
    "A7 commercial_use {answer: false}": {"commercial_use": {"answer": False}},
    "A8 commercial_use {state: 'denied'}": {"commercial_use": {"state": "denied"}},
    "A9 rules [{permission: commercial, status: denied}]": {"rules": [{"permission": "commercial",
                                                                       "status": "denied"}]},
    "A10 commercial_use [[false]]": {"commercial_use": [[False]]},
    "A11 commercial_use {'': false}": {"commercial_use": {"": False}},
    "B1 derivatives 'none'": {"derivatives": "none"},
    "B2 redistribution 'none'": {"redistribution": "none"},
    "B3 redistribution 0": {"redistribution": 0},
    "B4 derivatives 0": {"derivatives": 0},
    "B5 derivative_works 'none'": {"derivative_works": "none"},
    "B6 sharing 0": {"sharing": 0},
    "B7 resale 'none'": {"resale": "none"},
    "B8 adaptations 'n/a'": {"adaptations": "n/a"},
    "B9 redistribution 'unknown'": {"redistribution": "unknown"},
    "B10 commercial 'unknown'": {"commercial": "unknown"},
    "C1 nichtkommerziell true": {"nichtkommerziell": True},
    "C2 uso_no_comercial true": {"uso_no_comercial": True},
    "C3 pas_d_utilisation_commerciale true": {"pas_d_utilisation_commerciale": True},
    "C4 non_commerciale true": {"non_commerciale": True},
    "C5 commercial_use 'nur mit Genehmigung'": {"commercial_use": "nur mit Genehmigung"},
    "C6 personal_use_only 'yes'": {"personal_use_only": "yes"},
    "C7 for_personal_use true": {"for_personal_use": True},
    "C8 academic_only true": {"academic_only": True},
    "C9 internal_use true": {"internal_use": True},
    "C10 proprietary true": {"proprietary": True},
    "C11 confidential true": {"confidential": True},
    "C12 restricted true": {"restricted": True},
    "C13 open 'no'": {"open": "no"},
    "C14 public false": {"public": False},
    "C15 is_open_licence false": {"is_open_licence": False},
    "C16 openLicense false": {"openLicense": False},
    "C17 publishable false": {"publishable": False},
    "C18 publish false": {"publish": False},
    "C19 can_publish 'no'": {"can_publish": "no"},
    "C20 distribution 'local only'": {"distribution": "local only"},
    "C21 distribution 'local_only'": {"distribution": "local_only"},
    "C22 tier 5": {"tier": 5},
    "C23 tier 'Tier 5'": {"tier": "Tier 5"},
    "C24 quarantine true": {"quarantine": True},
    "D1 exclusions ['commercial use']": {"exclusions": ["commercial use"]},
    "D2 not_permitted ['commercial use']": {"not_permitted": ["commercial use"]},
    "D3 disallowed_uses 'commercial'": {"disallowed_uses": "commercial"},
    "D4 cannot ['sell', 'redistribute']": {"cannot": ["sell", "redistribute"]},
    "D5 prohibits 'Distribution'": {"prohibits": "Distribution"},
    "D6 cc:prohibits 'cc:DerivativeWorks'": {"cc:prohibits": "cc:DerivativeWorks"},
    "D8 requires ['cc:NonCommercial']": {"requires": ["cc:NonCommercial"]},
    "E1 commercial_use_excluded true": {"commercial_use_excluded": True},
    "E2 exclude_commercial_use true": {"exclude_commercial_use": True},
    "E3 derivatives_excluded true": {"derivatives_excluded": True},
    "E4 redistribution_banned true": {"redistribution_banned": True},
    "E5 commercial_use_denied true": {"commercial_use_denied": True},
    "E6 commercial_use_blocked true": {"commercial_use_blocked": True},
    "E7 commercial_use 'ask the publisher'": {"commercial_use": "ask the publisher"},
    "U1 licence_url '/terms/no-commercial-use'": {"licence_url": "https://example.org/terms/no-commercial-use"},
    "U2 terms_url '/personal-use-only'": {"terms_url": "https://example.org/personal-use-only"},
    "U3 link to a CC Developing Nations deed in an archive URL": {
        "link": "https://web.archive.org/web/2010/http://creativecommons.org/licenses/devnations/2.0/"},
    "U4 licence_url with a four-times encoded by-nc": {
        "licence_url": "https://example.org/licenses/by%2525252Dnc/4.0/"},
    "U5 link with an HTML character reference by&#45;nc": {"link": "https://example.org/licenses/by&#45;nc/4.0/"},
    "U6 copyright 'https://example.org/ccbync40'": {"copyright": "https://example.org/ccbync40"},
    "U7 licence_url '/allrightsreserved'": {"licence_url": "https://example.org/allrightsreserved"},
}

#: Open controls for the structural rule: an answer recognised as open, a lower tier, an open distribution, a
#: count, a holder's name, a record of changes, a full ccREL permission list (since repair 4 a 'permits' list
#: without cc:DerivativeWorks is an ND grant and closes: ``RESTRICTING_FIELDS_4`` N21).  Open everywhere.
OPEN_FIELDS_3 = {
    "tier 4": {"tier": 4},
    "tier 'Tier 4'": {"tier": "Tier 4"},
    "distribution 'open'": {"distribution": "open"},
    "distribution 'public'": {"distribution": "public"},
    "quarantine false": {"quarantine": False},
    "commercial_use 'yes'": {"commercial_use": "yes"},
    "commercial_use {status: 'allowed'}": {"commercial_use": {"status": "allowed"}},
    "commercial_use {allowed: true}": {"commercial_use": {"allowed": True}},
    "redistribution 'allowed'": {"redistribution": "allowed"},
    "usage 'free'": {"usage": "free"},
    "commercial_use_excluded false": {"commercial_use_excluded": False},
    "counts {excluded: 5}": {"counts": {"excluded": 5}},
    "licence_checked true": {"licence_checked": True},
    "copyright 'Synthetic Press'": {"copyright": "Synthetic Press"},
    "copyright 'none'": {"copyright": "none"},
    "status 'locked'": {"status": "locked"},
    "priority 1.0": {"priority": 1.0},
    "untagged_share_of_tokens 0.03": {"untagged_share_of_tokens": 0.03},
    "permits [cc:Reproduction, cc:Distribution, cc:DerivativeWorks]": {"permits": [
        "cc:Reproduction", "cc:Distribution", "cc:DerivativeWorks"]},
    "exclusions []": {"exclusions": []},
}


def _places(fields):
    """``{place: distribution}`` of ``fields`` added to a pack payload and manifest (Greek stream), a Sefaria
    manifest row, a manifest's top level, and a version file's top level and its nested ``versionInfo``."""
    base = _tmp("r5d_places")
    f = SEF_FILE.as_posix()
    d = _pack(base / "payload", greek_marked=False)
    _rewrite_payload(d, "grc", **fields)
    m = _pack(base / "manifest", greek_marked=False, manifest=dict(PACK_SCHEMA, **fields))
    return {
        "pack payload": P.ConcordancePack(d, open_only=False).lang("greek").distribution,
        "pack manifest": P.ConcordancePack(m, open_only=False).lang("greek").distribution,
        "row": _sef_dist(_sef_case(manifest={"files": [dict({"path": f, "licence": "CC0"}, **fields)]}))[0],
        "manifest top level": _sef_dist(_sef_case(manifest=dict({"files": [{"path": f, "licence": "CC0"}]},
                                                                **fields)))[0],
        "file": _sef_dist(_sef_case(file_fields=fields))[0],
        "file nested": _sef_dist(_sef_case(file_fields={"versionInfo": fields}))[0],
    }


#: The places ``_places`` puts its fields in.
_PLACES = ("pack payload", "pack manifest", "row", "manifest top level", "file", "file nested")


def _fits(place: str, fields) -> bool:
    """Whether ``fields``, added where ``_places`` adds them, keep to that place's known schema (review round 5,
    repair 5: ``exports.schema_findings``).  Outside it the material is local-only whatever the fields say (owner
    decision 13); inside it the licence, flag, key and free-text rules alone decide."""
    f = SEF_FILE.as_posix()
    if place == "pack payload":
        return not exports.schema_findings(fields, P.PAYLOAD_SCHEMA)
    if place == "pack manifest":
        return not exports.schema_findings(dict(PACK_SCHEMA, **fields), P.MANIFEST_SCHEMA)
    if place == "row":
        return not exports.schema_findings(dict({"path": f, "licence": "CC0"}, **fields), sefaria.MANIFEST_ROW_SCHEMA)
    if place == "manifest top level":
        return sefaria._manifest_schema_problem(dict({"files": [{"path": f, "licence": "CC0"}]}, **fields),
                                                "files-list", "LICENCE_MANIFEST.json") is None
    if place == "file":
        return not exports.schema_findings(fields, sefaria.VERSION_FILE_SCHEMA, refs=sefaria._VERSION_FILE_REFS)
    return False                                # 'file nested': 'versionInfo' is no key of a version file


def _expected_open(fields):
    """``_places`` of an open control (fields stating no restriction): open where they keep to the place's known
    schema, local_only (the schema rule, owner decision 13) where they do not."""
    return {place: "open" if _fits(place, fields) else "local_only" for place in _PLACES}


def _pack_schema_only(lp) -> bool:
    """A pack stream local-only by the known-schema rule alone (no licence, path or label reason)."""
    det = lp.rights.get("details") or []
    return (lp.distribution == "local_only" and lp.rights["reasons"] in ([P.PACK_RIGHTS_METADATA],
                                                                         [P.PACK_RIGHTS_MANIFEST])
            and bool(det) and all("known schema" in str(x.get("detail")) for x in det))


def _sef_schema_only(rec) -> bool:
    """A Sefaria record local-only by the known-schema rules alone (version file, manifest row, manifest top level):
    every local-only detail names the schema."""
    det = (rec.licence_decision or {}).get("local_only_details") or []
    return rec.distribution == "local_only" and bool(det) and all("schema" in str(x.get("detail")) for x in det)


class StructuralFlagTests(unittest.TestCase):
    """Review round 5, repair 3 (R4, verifier round 2): in rights-scoped metadata a flag-like value whose meaning
    is not recognised as open closes the material (``exports.flag_restriction``: a permission answered by anything
    but a recognised open answer, a key that excludes / bans / denies / blocks a permission set to yes, a layer word
    -- 'local only', tier 5 or above, quarantine --, a restriction list under 'exclusions' / 'cannot', a URL that
    spells a restriction out).  Only recognised open statements keep it open."""

    def test_every_variant_closes_everywhere(self):
        for case, fields in RESTRICTING_FIELDS_3.items():
            with self.subTest(case=case):
                got = _places(fields)
                self.assertEqual(set(got.values()), {"local_only"}, (case, got))

    def test_open_controls_stay_open_everywhere(self):
        # since repair 5 a control stays open only where its key is in the place's known schema ('status': 'locked'
        # and 'priority': 1.0 in a version file); elsewhere the schema rule closes it (owner decision 13)
        for case, fields in OPEN_FIELDS_3.items():
            with self.subTest(case=case):
                got = _places(fields)
                self.assertEqual(got, _expected_open(fields), case)
        self.assertEqual(_places({"status": "locked"})["file"], "open")
        self.assertEqual(_places({"priority": 1.0})["file"], "open")

    def test_helpers(self):
        for k, v in [("commercial_use_excluded", True), ("redistribution_banned", True), ("commercial_use", "excluded"),
                     ("commercial_use", "ask the publisher"), ("derivatives", "none"), ("redistribution", 0),
                     ("redistribution", "unknown"), ("internal_use", True), ("publishable", False),
                     ("distribution", "local_only"), ("tier", 5), ("tier", "Tier 5"), ("tier", True),
                     ("quarantine", True), ("pas_d_utilisation_commerciale", True)]:
            with self.subTest(flag=(k, v)):
                t = exports.flag_restriction(k, v)
                self.assertIsNotNone(t)
                self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        for k, v, kw in [("status", "no", dict(parent="commercial_use")), ("", False, dict(parent="commercial_use")),
                         ("commercial_use", [[False]], {})]:
            with self.subTest(generic=(k, v, kw)):
                self.assertIsNotNone(exports.flag_restriction(k, v, **kw))
        for key, text in [("exclusions", "commercial use"), ("cannot", "sell")]:
            with self.subTest(listed=(key, text)):
                self.assertIsNotNone(exports.listed_restriction(key, text))
        for k, v in [("tier", 4), ("distribution", "open"), ("commercial_use", "yes"),
                     ("commercial_use_excluded", False), ("licence_checked", True), ("copyright", "Synthetic Press"),
                     ("priority", 1.0)]:
            with self.subTest(no_flag=(k, v)):
                self.assertIsNone(exports.flag_restriction(k, v))
        self.assertIsNone(exports.flag_restriction("excluded", 5, counting=True))

    def test_cli(self):
        base = _tmp("r5d_cli")
        f = SEF_FILE.as_posix()
        for case in ("E1 commercial_use_excluded true", "C21 distribution 'local_only'", "C22 tier 5",
                     "A6 commercial_use {status: 'no'}", "U1 licence_url '/terms/no-commercial-use'"):
            with self.subTest(case=case):
                fields = RESTRICTING_FIELDS_3[case]
                d = _pack(base / ("p%d" % len(case)))
                _rewrite_payload(d, "grc", **fields)
                _compare_open(self, d, case)
                _sef_import_hides(self, _sef_case(file_fields=fields), case)
                _sef_import_hides(self, _sef_case(manifest={"files": [dict({"path": f, "licence": "CC0"}, **fields)]}),
                                  case)


#: Links in the top-level HTML notes of a version file that state nothing (a host or page name holding 'nd' / 'nc',
#: 'copyright' or 'terms of use'): the file stays open, as at 3f01b97.
FILE_NOTE_LINKS = {
    "versionNotes: a policy page named Terms_of_Use": {
        "versionNotes": 'Under <a href="%s">CC BY-SA</a> per the <a href="https://foundation.example.org/wiki/'
                        'Policy:Terms_of_Use">site policy</a>.' % "https://creativecommons.org/licenses/by-sa/3.0/"},
    "versionNotes: a wiki copyright page": {
        "versionNotes": 'See <a href="https://he.example.org/wiki/Wikisource:Copyrights">the policy</a>.'},
    "versionNotes: a host starting with 'nd.'": {
        "versionNotes": 'Lexicon: <a href="https://archives.nd.edu/cgi-bin/words.exe">Words</a>'},
    "versionNotes: /terms-of-use": {"versionNotes": '<a href="https://example.org/terms-of-use">terms</a>'},
    "versionNotes: a host starting with 'ncbi.'": {
        "versionNotes": '<a href="https://www.ncbi.nlm.nih.gov/books/NBK1/">article</a>'},
    "versionNotes: a host starting with 'ncsu.'": {
        "versionNotes": '<a href="https://www.lib.ncsu.edu/x">library</a>'},
    "versionNotes: an /about/copyright page": {
        "versionNotes": 'Scanned from <a href="https://books.example.org/about/copyright">the archive</a>.'},
    "extendedNotes: a /copyright page": {
        "extendedNotes": '<p>See <a href="https://example.org/copyright">source</a></p>'},
}


class HtmlNoteLinkTests(unittest.TestCase):
    """Review round 5, repair 3 (verifier round 2, problem 1): the prose of a version file's HTML notes is judged
    without its tags, as written; each tag attribute (href, src, title, alt ...) is judged on its own and on its
    deed tokens only, as a link anywhere else.  A link to a terms or copyright page, or to a host holding 'nd' /
    'nc', states nothing; a by-nc badge image or a link to an NC deed closes."""

    def test_page_links_stay_open(self):
        for case, fields in FILE_NOTE_LINKS.items():
            with self.subTest(case=case):
                # 'extendedNotes' is outside the known version-file schema since repair 5 (owner decision 13)
                _sef_open_or_schema(self, _sef_case(file_fields=fields), _fits("file", fields), case)
        root = _sef_case(file_fields=FILE_NOTE_LINKS["versionNotes: a policy page named Terms_of_Use"])
        out = _tmp("r5d_notes_cli") / "out"
        code, so, err = _run(["versions", "import", "--targum-dir", root, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn(SEF_MARK, _all_text(out))                      # the open record's text is written

    def test_deed_links_and_badges_close(self):
        for case, fields in {
                "a by-nc badge image": {"versionNotes": '<img src="https://i.creativecommons.org/l/by-nc/4.0/'
                                                        '88x31.png" alt="licence">'},
                "a link to the NC deed": {"versionNotes": 'Under <a href="%s">this licence</a>.' % NC_URL},
                "an alt text stating a restriction": {
                    "versionNotes": "<img src='x.png' alt='non-commercial use only'>"},
                "prose stating a restriction": {"versionNotes": "<p>For non-commercial use only.</p>"}}.items():
            with self.subTest(case=case):
                self.assertEqual(_sef_dist(_sef_case(file_fields=fields)), ("local_only", ["local_only"], []), case)


class LicenceMapTests(unittest.TestCase):
    """Review round 5, repair 3 (verifier round 2, problem 6): a licence map keyed by a part of the data ('all',
    'default', 'glosses') holds licence labels of its own.  Below a primary key (pack) or in a licence object
    (Sefaria: a licence field, a nested 'licenses', any 'licen...' key holding an object, a manifest-level
    'licences' / 'licenses'), a field other than one that accompanies a label ('url', 'note', 'holder', 'version'
    ...) is judged in full: a URL that is its only label, 'unknown' or a custom licence closes.  A URL is paired
    only with a label of its own entry."""

    CUSTOM = "https://example.org/custom-licence"
    PACK = {
        "M1 manifest licences {all: custom URL}": dict(manifest=dict(PACK_SCHEMA, licences={"all": CUSTOM})),
        "M2 manifest licences {default: custom URL}": dict(manifest=dict(PACK_SCHEMA, licences={"default": CUSTOM})),
        "M3 manifest licences {glosses: custom URL, lemmas: CC BY}": dict(manifest=dict(PACK_SCHEMA, licences={
            "glosses": CUSTOM, "lemmas": "CC BY 4.0"})),
        "M4 manifest licences {glosses: 'unknown'}": dict(manifest=dict(PACK_SCHEMA, licences={"glosses": "unknown"})),
        "M5 manifest licences {glosses: 'Custom Licence 1.0'}": dict(manifest=dict(PACK_SCHEMA, licences={
            "glosses": "Custom Licence 1.0"})),
        "M6 manifest licence {glosses: BY deed URL}": dict(manifest=dict(PACK_SCHEMA, licence={"glosses": BY_URL})),
        "M7 payload licences {glosses: 'unknown'}": dict(payload={"licences": {"glosses": "unknown"}}),
        "M8 payload licence {glosses: custom URL}": dict(payload={"licence": {"glosses": CUSTOM}}),
        "M9 payload rights {glosses: 'proprietary?'}": dict(payload={"rights": {"glosses": "proprietary?"}}),
    }
    OWN = dict(PACK_SCHEMA, licences={GRC: "CC BY 4.0"})
    PACK_OPEN = {
        "licence [CC BY, its deed URL]": dict(payload={"licence": ["CC BY 4.0", BY_URL]}, manifest=OWN),
        "licence {name: CC BY, url: deed}": dict(payload={"licence": {"name": "CC BY 4.0", "url": BY_URL}},
                                                 manifest=OWN),
        "licence {name, version, holder}": dict(payload={"licence": {"name": "CC BY 4.0", "version": "4.0",
                                                                     "holder": "Synthetic Press"}}, manifest=OWN),
        "licence {glosses: [CC BY, its deed URL]}": dict(payload={"licence": {"glosses": ["CC BY 4.0", BY_URL]}},
                                                         manifest=OWN),
    }
    F = SEF_FILE.as_posix()
    SEFARIA = {
        "F1 file licenses {glosses: 'unknown'}": dict(file_fields={"licenses": {"glosses": "unknown"}}),
        "F2 file License {all: custom URL}": dict(file_fields={"License": {"all": CUSTOM}}),
        "F3 file licence {notes: 'unknown'}": dict(file_fields={"licence": {"notes": "unknown"}}),
        "F4 file versionInfo {licenses: {glosses: custom URL}}": dict(file_fields={"versionInfo": {
            "licenses": {"glosses": CUSTOM}}}),
        "F5 file license_terms {all: custom URL}": dict(file_fields={"license_terms": {"all": CUSTOM}}),
        "R1 row licences {glosses: 'unknown'}": dict(manifest={"files": [{"path": F, "licence": "CC0",
                                                                          "licences": {"glosses": "unknown"}}]}),
        "R2 row license_terms {all: custom URL}": dict(manifest={"files": [{"path": F, "licence": "CC0",
                                                                            "license_terms": {"all": CUSTOM}}]}),
        "T1 top licence {all: custom URL}": dict(manifest={"files": [{"path": F, "licence": "CC0"}],
                                                           "licence": {"all": CUSTOM}}),
        "T2 top licences {glosses: 'unknown'}": dict(manifest={"files": [{"path": F, "licence": "CC0"}],
                                                               "licences": {"glosses": "unknown"}}),
        "TP1 top licences 'unknown'": dict(manifest={"files": [{"path": F, "licence": "CC0"}], "licences": "unknown"}),
        "TP2 top licenses custom URL": dict(manifest={"files": [{"path": F, "licence": "CC0"}], "licenses": CUSTOM}),
        "TP3 top licenses ['Custom Licence 1.0']": dict(manifest={"files": [{"path": F, "licence": "CC0"}],
                                                                  "licenses": ["Custom Licence 1.0"]}),
        "TP4 top license_terms {all: custom URL}": dict(manifest={"files": [{"path": F, "licence": "CC0"}],
                                                                  "license_terms": {"all": CUSTOM}}),
    }
    SEFARIA_OPEN = {
        "file license_terms {url: CC0 deed}": dict(file_fields={"license_terms": {"url": CC0_URL}}),
        "row licence_counts {CC0: 1}": dict(manifest={"files": [{"path": F, "licence": "CC0",
                                                                 "licence_counts": {"CC0": 1}}]}),
        "row licences {glosses: CC0}": dict(manifest={"files": [{"path": F, "licence": "CC0",
                                                                 "licences": {"glosses": "CC0"}}]}),
        "top licences {all: CC0}": dict(manifest={"files": [{"path": F, "licence": "CC0"}],
                                                  "licences": {"all": "CC0"}}),
    }

    def test_pack(self):
        base = _tmp("r5d_maps")
        for i, (case, spec) in enumerate(self.PACK.items()):
            with self.subTest(case=case):
                d = _pack_case(base, "c%d" % i, spec)
                g = P.ConcordancePack(d).lang("greek")
                self.assertEqual(g.reason, P.PACK_EXCLUDED, (case, g.rights))
        for i, (case, spec) in enumerate(self.PACK_OPEN.items()):
            with self.subTest(open=case):
                d = _pack_case(base, "o%d" % i, spec)
                # a pack file's 'licence' is a label, never a list or an object (repair 5, owner decision 13)
                _pack_open_or_schema(self, d, _fits("pack payload", spec.get("payload") or {}), case)
        m3 = self.PACK["M3 manifest licences {glosses: custom URL, lemmas: CC BY}"]
        _compare_open(self, _pack_case(base, "cli", m3), "M3")

    def test_sefaria(self):
        for case, spec in self.SEFARIA.items():
            with self.subTest(case=case):
                self.assertEqual(_sef_dist(_sef_case(**spec))[:2], ("local_only", ["local_only"]), case)
        for case, spec in self.SEFARIA_OPEN.items():
            with self.subTest(open=case):
                # no restriction; the keys or value forms are outside the known schemas since repair 5
                _sef_open_or_schema(self, _sef_case(**spec), False, case)
        _sef_import_hides(self, _sef_case(**self.SEFARIA["F1 file licenses {glosses: 'unknown'}"]), "F1")
        _sef_import_hides(self, _sef_case(**self.SEFARIA["TP1 top licences 'unknown'"]), "TP1")


#: A version file giving a key twice in one object (``json`` keeps the last value only): the first value -- a
#: restriction -- would be lost, so the file is local-only.
DUPLICATE_KEY_FILES = {
    "V1 license NC then license CC0": '"license": "CC BY-NC 4.0", "license": "CC0"',
    "V2 versionNotes NC then versionNotes ''": '"license": "CC0", "versionNotes": "non-commercial use only", '
                                               '"versionNotes": ""',
    "V3 nested rights license NC then CC0": '"license": "CC0", "rights": {"license": "CC BY-NC 4.0", '
                                            '"license": "CC0"}',
    "V4 noncommercial true then false": '"license": "CC0", "noncommercial": true, "noncommercial": false',
}


class DuplicateKeyTests(unittest.TestCase):
    """Review round 5, repair 3 (verifier round 2, problem 7): a version file that gives a key more than once in
    one object (exactly as written; ``json`` keeps only the last value) is local-only through the library
    (``load_file``, ``load_report``) and ``versions import``."""

    @staticmethod
    def _tree(fields: str) -> Path:
        """The synthetic tree with the version file's '"license": "CC0"' replaced by the JSON text ``fields``."""
        root = _sefaria_tree(_tmp("r5d_dup") / "targ")
        f = root / SEF_FILE
        text = f.read_text(encoding="utf-8")
        assert '"license": "CC0", ' in text
        f.write_text(text.replace('"license": "CC0", ', fields + ", ", 1), encoding="utf-8")
        return root

    def test_duplicates_close(self):
        for case, fields in DUPLICATE_KEY_FILES.items():
            with self.subTest(case=case):
                root = self._tree(fields)
                self.assertEqual(_sef_dist(root)[:2], ("local_only", ["local_only"]), case)
                rec = sefaria.load_file(root / SEF_FILE)
                self.assertTrue(any("more than once" in str(x.get("detail", ""))
                                    for x in rec.licence_decision.get("local_only_details", [])), case)
                _sef_import_hides(self, root, case)

    def test_controls(self):
        root = self._tree('"license": "CC0", "License": "CC BY-NC 4.0"')      # keys differing in case: both kept
        self.assertEqual(_sef_dist(root)[:2], ("local_only", ["local_only"]))
        root = self._tree('"license": "CC0", "versionNotes": "Synthetic notes."')
        self.assertEqual(_sef_dist(root), ("open", ["open"], []))


class PackScopeKeyTests(unittest.TestCase):
    """Review round 5, repair 3 (verifier round 2, problem 10): a manifest label keyed by a name that is no file of
    the pack or of its layout ('greek.json' maps to the Greek stream; 'grc-lex.json.gz', an underscore spelling, a
    trailing invisible character, '.json.gzip') applies to every stream; a key naming another stream's file or the
    hubs file does not touch the Greek stream."""

    CLOSING = ["greek.json", "grc.json.gz", "saints-concordance-greek.json.gz", "saints_concordance_grc.json.gz",
               "saints-concordance-grc.json.gz\u200b", "grc-lex.json.gz", "saints-concordance-grc.json.gzip",
               "Saints-Concordance-GRC.JSON.GZ", "C:\\packs\\saints-concordance-grc.json.gz"]
    OTHER_FILES = ["saints-concordance-heb.json.gz", "saints-concordance-lat-lex.json.gz",
                   "saints-concordance-hubs.json.gz", "saints-concordance-decoder.js"]

    def test_scope_keys(self):
        base = _tmp("r5d_scope")
        for i, key in enumerate(self.CLOSING):
            with self.subTest(key=key):
                d = _pack(base / ("c%d" % i), manifest=dict(PACK_SCHEMA, licences={key: "CC BY-NC 4.0"}))
                g = P.ConcordancePack(d).lang("greek")
                self.assertEqual(g.reason, P.PACK_EXCLUDED, (key, g.rights))
        for i, key in enumerate(self.OTHER_FILES):
            with self.subTest(other=key):
                d = _pack(base / ("o%d" % i), greek_marked=False, manifest=dict(PACK_SCHEMA, licences={
                    key: "CC BY-NC 4.0"}))
                self.assertEqual(P.ConcordancePack(d, open_only=False).lang("greek").distribution, "open", key)
        d = _pack(base / "cli", manifest=dict(PACK_SCHEMA, licences={"grc-lex.json.gz": "CC BY-NC 4.0"}))
        _compare_open(self, d, "grc-lex.json.gz")


class UrlSpeltRestrictionTests(unittest.TestCase):
    """Review round 5, repair 3 (verifier round 2, problems 11 and 12): a URL's path, query and fragment, decoded
    until stable (percent escapes and HTML character references), are judged for deed tokens and for restrictions
    spelt out; a non-open Creative Commons code inside an archive URL is restricted.  Page names and hosts state
    nothing; a path segment that merely begins with a token (an owner 'byncorp') closes (fail closed)."""

    def test_helpers(self):
        for u in ("https://example.org/terms/no-commercial-use", "https://example.org/not-for-commercial-use",
                  "https://example.org/commercial-use-prohibited", "https://example.org/personal-use-only",
                  "https://example.org/research-only", "https://example.org/nonderivative",
                  "https://example.org/ccbync40", "https://example.org/CCBYNC", "https://example.org/allrightsreserved",
                  "https://example.org/p?commercial=no",
                  "https://web.archive.org/web/2010/http://creativecommons.org/licenses/devnations/2.0/",
                  "https://example.org/licenses/by%2525252Dnc/4.0/", "https://example.org/licenses/by&#45;nc/4.0/",
                  "https://github.com/byncorp/data"):
            with self.subTest(url=u):
                forms = exports.judged_forms(u)
                self.assertTrue(any(exports.licence_verdict(f)[0] == exports.LICENCE_RESTRICTED for f in forms),
                                (u, forms))
        for u in (BY_URL, CC0_URL, "https://example.org/web/copyright.htm", "https://example.org/terms-of-use",
                  "https://example.org/policy/permission.html", "https://archives.nd.edu/words.html",
                  "https://github.com/ncsomeone/x", "https://example.org/texts?x=1#y"):
            with self.subTest(open=u):
                self.assertEqual(exports.judged_forms(u), [], u)


class ExtensionlessRowTests(unittest.TestCase):
    """Review round 5, repair 3 (verifier round 2, problem 13): a manifest row whose path names a file without its
    '.json' ending matches that file as restriction-only evidence (never as the file's licence)."""

    def test_row_without_extension(self):
        stem = SEF_FILE.as_posix()[:-len(".json")]
        for field in ("path", "relative_path"):
            with self.subTest(field=field):
                root = _sef_case(manifest={"files": [{field: stem, "licence": "CC BY-NC 4.0"}]})
                self.assertEqual(_sef_dist(root)[:2], ("local_only", ["local_only"]), field)
        root = _sef_case(manifest={"files": [{"path": SEF_FILE.as_posix(), "licence": "CC0"},
                                             {"path": "Onkelos/another_file", "licence": "CC BY-NC 4.0"}]})
        self.assertEqual(_sef_dist(root)[:2], ("open", ["open"]))
        _sef_import_hides(self, _sef_case(manifest={"files": [{"path": stem, "licence": "CC BY-NC 4.0"}]}), "stem")


#: Owner decision 13 (docs section 16): synthetic open variants the structural rule closes (conservative
#: closures).  Pinned so that relaxing one is a deliberate owner decision.
CONSERVATIVE_CLOSURES = {
    "exclusion filter flag 'exclude_nc': true": {"exclude_nc": True},
    "exclusion filter count 'dropped_nc_count': 2": {"dropped_nc_count": 2},
    "a flag describing the work 'for_sale': false": {"for_sale": False},
    "a flag describing the work 'isCommercial': false": {"isCommercial": False},
    "'open': false / 'free': false": {"open": False},
    "'none' on a permission noun 'sharing': 'none'": {"sharing": "none"},
    "'none' on a permission noun 'adaptations': 'none'": {"adaptations": "none"},
    "an unknown answer 'modifications': 'unknown'": {"modifications": "unknown"},
    "a yes / no answer in a rights field 'rights_holder': 'None (public domain)'": {
        "rights_holder": "None (public domain)"},
    "a tier other than 1-4 'tier': '4a'": {"tier": "4a"},
}


class ConservativeClosureTests(unittest.TestCase):
    """Review round 5, repair 3: the classes of synthetic open variants that the structural fail-closed rule closes
    (owner decision 13).  Each closes at least the Sefaria version file and a pack stream."""

    def test_flag_classes(self):
        for case, fields in CONSERVATIVE_CLOSURES.items():
            with self.subTest(case=case):
                got = _places(fields)
                self.assertEqual(got["file"], "local_only", (case, got))
                self.assertEqual(got["pack manifest"], "local_only", (case, got))

    def test_other_classes(self):
        f = SEF_FILE.as_posix()
        rows = {"an open deed URL beside a name label in another field": {
                    "path": f, "license": "Public Domain",
                    "rights": "https://creativecommons.org/publicdomain/mark/1.0/"},
                "a deed URL as the licence beside its name in 'license_name'": {
                    "path": f, "license": "https://creativecommons.org/licenses/by-sa/3.0/",
                    "license_name": "CC BY-SA 3.0"}}
        for case, row in rows.items():
            with self.subTest(row=case):
                self.assertEqual(_sef_dist(_sef_case(manifest={"files": [row]}))[0], "local_only", case)
        files = {"a title attribute 'Copyright information'": {
                     "versionNotes": '<a href="https://example.org/" title="Copyright information">site</a>'},
                 "nested prose naming an 'nd.' host": {"meta": {"notes": "Checked against https://archives.nd.edu/x"}},
                 "the same key twice with the same open value": None}
        for case, fields in files.items():
            with self.subTest(file=case):
                if fields is None:
                    root = DuplicateKeyTests._tree('"license": "CC0", "license": "CC0"')
                else:
                    root = _sef_case(file_fields=fields)
                self.assertEqual(_sef_dist(root)[0], "local_only", case)
        base = _tmp("r5d_cons_pack")
        for i, meta in enumerate(({"licence": {"name": "CC BY 4.0", "type": "permissive"}},
                                  {"rights": BY_URL, "licences": {GRC: "CC BY 4.0"}},
                                  {"licences": {"greek-lex.json": "CC BY-NC 4.0"}})):
            with self.subTest(pack=meta):
                d = _pack(base / ("p%d" % i), greek_marked=False, manifest=dict(PACK_SCHEMA, **meta))
                self.assertEqual(P.ConcordancePack(d, open_only=False).lang("greek").distribution, "local_only", meta)


# ---------------------------------------------------------------------------------------------------
# review round 5, repair 4: the allow-list rule for rights-scoped metadata (verifier round 3)
# ---------------------------------------------------------------------------------------------------

#: Restrictions the round-3 verifier found open: a 'no' to an action on the text in any phrasing (N1-N13, N20),
#: the layer's own statements under 'access' / 'visibility' / 'status' / a 'Tier-5' key (N14-N18, T1-T5), a ccREL
#: grant without DerivativeWorks or Distribution (N19, N21), exceptions to a permission (O5, O6), statements below a
#: summary / reasons key (S1-S6), a permission answered in prose (L1-L3), ODRL prohibitions (O1-O4).  Each closes a
#: pack stream (payload and manifest), a Sefaria manifest row, a manifest's top level and a version file (top level
#: and nested).
RESTRICTING_FIELDS_4 = {
    "N1 permissions {reproduction: false}": {"permissions": {"reproduction": False}},
    "N2 reproduction_allowed false": {"reproduction_allowed": False},
    "N3 permissions {translation: false}": {"permissions": {"translation": False}},
    "N4 translations_allowed false": {"translations_allowed": False},
    "N5 rights {for_profit_use: false}": {"rights": {"for_profit_use": False}},
    "N6 can_reproduce false": {"can_reproduce": False},
    "N7 may_translate 'no'": {"may_translate": "no"},
    "N8 printing_allowed 'no'": {"printing_allowed": "no"},
    "N9 permissions [{permission: reproduction, granted: false}]": {"permissions": [{"permission": "reproduction",
                                                                                      "granted": False}]},
    "N10 licence_terms {publication: false}": {"licence_terms": {"publication": False}},
    "N11 usage {online_display: false}": {"usage": {"online_display": False}},
    "N12 terms {mirroring: false}": {"terms": {"mirroring": False}},
    "N13 permissions {reproduction: {allowed: false}}": {"permissions": {"reproduction": {"allowed": False}}},
    "N14 Tier-5 true": {"Tier-5": True},
    "N15 access 'private'": {"access": "private"},
    "N16 access 'local'": {"access": "local"},
    "N17 visibility 'local only (tier 5)'": {"visibility": "local only (tier 5)"},
    "N18 tier '4 (pending 5)'": {"tier": "4 (pending 5)"},
    "N19 permits [cc:Reproduction]": {"permits": ["cc:Reproduction"]},
    "N20 reproduction 'not permitted'": {"reproduction": "not permitted"},
    "N21 permits [cc:Reproduction, cc:Distribution] (an ND grant)": {"permits": ["cc:Reproduction",
                                                                                 "cc:Distribution"]},
    "N22 requires [cc:Notice, cc:NonCommercial]": {"requires": ["cc:Notice", "cc:NonCommercial"]},
    "N23 business_use false": {"business_use": False},
    "N24 quotation false": {"quotation": False},
    "N25 bulk_download false": {"bulk_download": False},
    "N26 monetization false": {"monetization": False},
    "N27 ai_training 'no'": {"ai_training": "no"},
    "O1 prohibition [{action: commercialize}]": {"prohibition": [{"action": "commercialize"}]},
    "O2 odrl:prohibition [{odrl:action: odrl:commercialize}]": {"odrl:prohibition": [{
        "odrl:action": "odrl:commercialize"}]},
    "O4 policy {prohibition: [{action: {@id: odrl:sell}}]}": {"policy": {"prohibition": [{"action": {
        "@id": "odrl:sell"}}]}},
    "O5 commercial_use {allowed: true, exceptions: [resale]}": {"commercial_use": {"allowed": True,
                                                                                   "exceptions": ["resale"]}},
    "O6 except ['commercial use']": {"except": ["commercial use"]},
    "S1 rights_summary {redistribution: 'unknown'}": {"rights_summary": {"redistribution": "unknown"}},
    "S2 summary {distribution: 'local_only'}": {"summary": {"distribution": "local_only"}},
    "S3 licence_summary {tier: 5}": {"licence_summary": {"tier": 5}},
    "S4 summary {commercial_use: 'n/a'}": {"summary": {"commercial_use": "n/a"}},
    "S5 reasons {quarantine: 'yes'}": {"reasons": {"quarantine": "yes"}},
    "S6 usage_summary {derivatives: 'ask first'}": {"usage_summary": {"derivatives": "ask first"}},
    "L1 commercial_use: prose (contact the publisher)": {
        "commercial_use": "Please contact the publisher before any commercial reuse of this text."},
    "L2 derivatives: prose (ask the editors)": {
        "derivatives": "You must ask the editors first if you want to adapt this work in any way."},
    "L3 redistribution: prose (only within your institution)": {
        "redistribution": "Copies may be shared only within your own institution and nowhere else."},
    "T1 status 'local-only (Tier 5)'": {"status": "local-only (Tier 5)"},
    "T2 distribution_status 'Tier 5 - local only'": {"distribution_status": "Tier 5 - local only"},
    "T3 tier_5 true": {"tier_5": True},
    "T4 rights {tier: 'five'}": {"rights": {"tier": "five"}},
    "T5 quarantine_status 'active'": {"quarantine_status": "active"},
    "P1 copyright_expired false": {"copyright_expired": False},
    "P2 in_copyright true": {"in_copyright": True},
}

#: Open controls of the allow-list rule: a full ccREL grant, open ccREL requirements, a year / date / status /
#: holder below 'copyright', a public-domain statement ('copyright_expired': true, 'in_copyright': false), a status
#: on the allow-list, a tier from 1 to 4, an open answer.  Open everywhere.
OPEN_FIELDS_4 = {
    "permits [Reproduction, Distribution, DerivativeWorks]": {"permits": ["cc:Reproduction", "cc:Distribution",
                                                                          "cc:DerivativeWorks"]},
    "cc:permits with full ccREL URIs and Sharing": {"cc:permits": [
        "http://creativecommons.org/ns#Reproduction", "http://creativecommons.org/ns#Distribution",
        "http://creativecommons.org/ns#DerivativeWorks", "http://creativecommons.org/ns#Sharing"]},
    "requires [cc:Notice, cc:Attribution, cc:ShareAlike]": {"requires": ["cc:Notice", "cc:Attribution",
                                                                         "cc:ShareAlike"]},
    "copyright_status 'Public Domain'": {"copyright_status": "Public Domain"},
    "copyrightStatus 'public domain'": {"copyrightStatus": "public domain"},
    "copyright_year 1921": {"copyright_year": 1921},
    "copyright_date '1921'": {"copyright_date": "1921"},
    "copyright_expired true": {"copyright_expired": True},
    "copyright_free true": {"copyright_free": True},
    "in_copyright false": {"in_copyright": False},
    "copyright {year: 1921, holder: 'Synthetic Press'}": {"copyright": {"year": 1921, "holder": "Synthetic Press"}},
    "copyright_owner 'Synthetic Press'": {"copyright_owner": "Synthetic Press"},
    "permissions {reproduction: true, translation: 'allowed'}": {"permissions": {"reproduction": True,
                                                                                 "translation": "allowed"}},
    "access 'public'": {"access": "public"},
    "open_access true": {"open_access": True},
    "distribution {tier: 3}": {"distribution": {"tier": 3}},
    "summary {commercial_use: true}": {"summary": {"commercial_use": True}},
    "restrictions 'none'": {"restrictions": "none"},
    "isPrimary false (no action named)": {"isPrimary": False},
    "digitizedBySefaria false (no action named)": {"digitizedBySefaria": False},
    "use_count 0 (a count)": {"use_count": 0},
}


class AllowListScopeTests(unittest.TestCase):
    """Review round 5, repair 4 (verifier round 3, problems A, D, E, G, J): below a key naming a licence, rights,
    terms, a permission, usage, access, a restriction, distribution, a tier, a status or visibility, every leaf must
    be recognised as open (``exports.scope_findings``); no key word below ('summary', 'reasons', 'total') switches
    that off.  Outside such a scope a 'no' to an action on the text closes ('reproduction_allowed': false), and so
    does any statement of the layer ('Tier-5': true).  A year, a date, a holder or a public-domain statement below
    'copyright' stays open.  Since repair 5 the walker is replaced by the known schemas (``SchemaAllowListTests``):
    every variant still closes everywhere, and the controls stay open only where their keys are in the schema."""

    def test_every_variant_closes_everywhere(self):
        for case, fields in RESTRICTING_FIELDS_4.items():
            with self.subTest(case=case):
                got = _places(fields)
                self.assertEqual(set(got.values()), {"local_only"}, (case, got))

    def test_open_controls_stay_open_everywhere(self):
        # since repair 5 the keys of these controls are outside every place's known schema except 'isPrimary' and
        # 'digitizedBySefaria' in a version file, which stay open there (owner decision 13)
        for case, fields in OPEN_FIELDS_4.items():
            with self.subTest(case=case):
                got = _places(fields)
                self.assertEqual(got, _expected_open(fields), case)
        self.assertEqual(_places({"isPrimary": False, "digitizedBySefaria": False})["file"], "open")

    def test_helpers(self):
        # repair 5: the allow-list walker of repair 4 (``scope_findings``) is replaced by the known schemas
        # (``exports.schema_findings``); the open licence URL allow-list stays
        self.assertFalse(hasattr(exports, "scope_findings"))
        self.assertTrue(exports.open_licence_url(BY_URL))
        self.assertTrue(exports.open_licence_url(CC0_URL))
        for u in (NC_URL, "https://example.org/licenses/custom/1.0/", BY_URL + "?x=1", "https://example.org/"):
            with self.subTest(url=u):
                self.assertFalse(exports.open_licence_url(u))

    def test_cli(self):
        base = _tmp("r5e_cli")
        f = SEF_FILE.as_posix()
        for case in ("N2 reproduction_allowed false", "S2 summary {distribution: 'local_only'}",
                     "N19 permits [cc:Reproduction]"):
            with self.subTest(case=case):
                fields = RESTRICTING_FIELDS_4[case]
                d = _pack(base / ("p%d" % len(case)))
                _rewrite_payload(d, "grc", **fields)
                _compare_open(self, d, case)
                _sef_import_hides(self, _sef_case(file_fields=fields), case)
                _sef_import_hides(self, _sef_case(manifest={"files": [dict({"path": f, "licence": "CC0"}, **fields)]}),
                                  case)


class AuxiliaryFieldTests(unittest.TestCase):
    """Review round 5, repair 4 (verifier round 3, problem B): a field accompanying a licence label ('url', 'note',
    'holder' ...) is recognised on the whole words of its key, never on a substring ('verse_text', 'updates',
    'commentary_notes' are parts of the data), and only inside an object that holds a label: an object holding
    nothing but such a field ({'url': '<custom>'}) is a label of its own.  A compound key naming a part and a licence
    ('glosses_licence', 'licence_glosses', 'lemmaLicense') is a licence of its own."""

    CUSTOM = "https://example.org/custom-licence"
    VALUES = {"unknown": "unknown", "a custom label": "Custom Licence 1.0", "a custom URL": CUSTOM}
    PARTS = ["glosses", "text", "verse_text", "notes", "updates", "commentary_notes", "holders"]
    COMPOUND = ["glosses_licence", "licence_glosses", "lemmaLicense", "text_license"]

    def test_helper(self):
        for key in ("url", "licence_url", "legalcode", "holder", "notes", "Licence Note"):
            with self.subTest(aux=key):
                self.assertTrue(exports.licence_aux_field(key))
        for key in ("verse_text", "updates", "commentary_notes", "holdings", "glosses", "translation_text"):
            with self.subTest(part=key):
                self.assertFalse(exports.licence_aux_field(key))

    def test_parts_and_compound_keys_close(self):
        f = SEF_FILE.as_posix()
        base = _tmp("r5e_aux")
        n = 0
        for part in self.PARTS:
            for vn, v in self.VALUES.items():
                with self.subTest(part=part, value=vn):
                    n += 1
                    d = _pack_case(base, "m%d" % n, dict(manifest=dict(PACK_SCHEMA, licences={part: v})))
                    self.assertEqual(P.ConcordancePack(d).lang("greek").reason, P.PACK_EXCLUDED, (part, vn))
                    self.assertEqual(_sef_dist(_sef_case(file_fields={"licenses": {part: v}}))[0], "local_only")
                    self.assertEqual(_sef_dist(_sef_case(manifest={"files": [
                        {"path": f, "licence": "CC0", "licences": {part: v}}]}))[0], "local_only")
        for key in self.COMPOUND:
            for vn, v in self.VALUES.items():
                with self.subTest(compound=key, value=vn):
                    self.assertEqual(set(_places({key: v}).values()), {"local_only"}, (key, vn))

    def test_label_less_objects_close(self):
        base = _tmp("r5e_auxo")
        for i, obj in enumerate(({"url": self.CUSTOM}, {"link": self.CUSTOM}, {"text": "unknown"},
                                 {"source": "Custom Licence 1.0"}, {"version": "unknown"}, {"terms": "unknown"})):
            with self.subTest(obj=obj):
                d = _pack_case(base, "o%d" % i, dict(manifest=dict(PACK_SCHEMA, licence=obj)))
                self.assertEqual(P.ConcordancePack(d).lang("greek").reason, P.PACK_EXCLUDED, obj)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"licenses": {"all": obj}}))[0], "local_only", obj)

    def test_open_licence_url_alone_and_beside_a_label(self):
        own = dict(PACK_SCHEMA, licences={GRC: "CC BY 4.0"})
        base = _tmp("r5e_auxok")
        for i, payload in enumerate(({"licence": {"name": "CC BY 4.0", "url": BY_URL}},
                                     {"licence": {"name": "CC BY 4.0", "holder": "Synthetic Press"}})):
            with self.subTest(payload=payload):
                d = _pack_case(base, "k%d" % i, dict(payload=payload, manifest=own))
                # no restriction; a pack file's 'licence' is a label since repair 5 (owner decision 13)
                _pack_open_or_schema(self, d, False, str(payload))
        for fields in ({"licence": {"name": "CC0", "url": CC0_URL}}, {"license_terms": {"url": CC0_URL}}):
            with self.subTest(file=fields):
                root = _sef_case(file_fields=fields)
                _sef_open_or_schema(self, root, False, str(fields))       # outside the version-file schema
                self.assertEqual(sefaria.load_file(root / SEF_FILE).licence, "CC0")
        # an open licence object at a manifest's top level keeps to the known schema and stays open
        top = _sef_case(manifest={"license": {"name": "CC0", "url": CC0_URL},
                                  "files": [{"path": SEF_FILE.as_posix(), "licence": "CC0"}]})
        self.assertEqual(_sef_dist(top), ("open", ["open"], []))


#: Lists of licence objects (verifier round 3, problem C): each object is a licence statement of its own, so a URL
#: or label in one is never paired with another object's label.
LICENCE_OBJECT_LISTS = {
    "LE5 [{source: lemmas, licence: CC BY}, {source: glosses, licence: custom URL}]": [
        {"source": "lemmas", "licence": "CC BY 4.0"}, {"source": "glosses", "licence": AuxiliaryFieldTests.CUSTOM}],
    "LE6 [{note: lemmas, name: CC BY}, {note: glosses, name: custom URL}]": [
        {"note": "lemmas", "name": "CC BY 4.0"}, {"note": "glosses", "name": AuxiliaryFieldTests.CUSTOM}],
    "LE7 [{licence: CC BY}, {licence: custom URL}]": [{"licence": "CC BY 4.0"},
                                                      {"licence": AuxiliaryFieldTests.CUSTOM}],
}


class LicenceObjectListTests(unittest.TestCase):
    """Review round 5, repair 4 (verifier round 3, problem C): in a list of licence objects each object is judged
    on its own (pack manifest and payload, version file, manifest row); a list of open label objects stays open."""

    def test_lists_close(self):
        f = SEF_FILE.as_posix()
        base = _tmp("r5e_lists")
        for i, (case, v) in enumerate(LICENCE_OBJECT_LISTS.items()):
            with self.subTest(case=case):
                d = _pack_case(base, "m%d" % i, dict(manifest=dict(PACK_SCHEMA, licences=v)))
                self.assertEqual(P.ConcordancePack(d).lang("greek").reason, P.PACK_EXCLUDED, case)
                d = _pack_case(base, "p%d" % i, dict(payload={"licences": v}))
                self.assertEqual(P.ConcordancePack(d).lang("greek").reason, P.PACK_EXCLUDED, case)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"licenses": v}))[0], "local_only", case)
                self.assertEqual(_sef_dist(_sef_case(manifest={"files": [
                    {"path": f, "licence": "CC0", "licences": v}]}))[0], "local_only", case)
        d = _pack_case(base, "cli", dict(manifest=dict(PACK_SCHEMA, licences=LICENCE_OBJECT_LISTS[
            "LE5 [{source: lemmas, licence: CC BY}, {source: glosses, licence: custom URL}]"])))
        _compare_open(self, d, "LE5")

    def test_open_lists_stay_open(self):
        v = [{"source": "lemmas", "licence": "CC BY 4.0"}, {"source": "glosses", "licence": "CC0"}]
        # no restriction; since repair 5 'licenses' in a version file and a list as a pack file's 'licence' are
        # outside the known schemas (owner decision 13)
        _sef_open_or_schema(self, _sef_case(file_fields={"licenses": v}), False, "licenses list")
        d = _pack_case(_tmp("r5e_lists_ok"), "o", dict(payload={"licence": v},
                                                       manifest=dict(PACK_SCHEMA, licences={GRC: "CC BY 4.0"})))
        _pack_open_or_schema(self, d, False, "licence list")
        # a list of open labels at a manifest's top level keeps to the known schema
        top = _sef_case(manifest={"licenses": ["CC0", {"name": "CC BY 4.0", "url": BY_URL}],
                                  "files": [{"path": SEF_FILE.as_posix(), "licence": "CC0"}]})
        self.assertEqual(_sef_dist(top), ("open", ["open"], []))


#: Restrictions in the raw text of a version file's HTML notes that tag stripping drops (verifier round 3,
#: problem F): a comment, text in angle brackets, a srcset list, an aria-label, a meta content, an object's data.
RAW_HTML_NOTES = {
    "H1 an HTML comment": "Edition text. <!-- non-commercial use only -->",
    "H2 a label in angle brackets": "Licence <CC BY-NC 4.0>",
    "H3 an img srcset NC badge": '<img srcset="https://licensebuttons.net/l/by-nc/4.0/88x31.png 1x" alt="badge">',
    "H4 an aria-label": '<a href="https://example.org/x" aria-label="Non-commercial use only">terms</a>',
    "H5 a meta content": '<meta name="license" content="CC BY-NC 4.0">',
    "H6 an object's data": '<object data="https://creativecommons.org/licenses/by-nc/4.0/rdf"></object>',
    "H7 a licence URL that is no open licence": '<a href="https://example.org/licenses/custom/1.0/">licence</a>',
}


class RawHtmlNoteTests(unittest.TestCase):
    """Review round 5, repair 4 (verifier round 3, problem F): the raw text of an HTML note -- comments, text in
    angle brackets, every attribute value -- is judged too: a restriction stated anywhere in it, a link whose path
    states one, or a licence URL that is not on the allow-list of open licence URLs closes the file (top level and
    nested).  A link to a page (terms, copyright) states nothing."""

    def test_raw_html_closes(self):
        for case, note in RAW_HTML_NOTES.items():
            with self.subTest(case=case):
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": note}))[0], "local_only", case)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionInfo": {"versionNotes": note}}))[0],
                                 "local_only", case)
        _sef_import_hides(self, _sef_case(file_fields={"versionNotes": RAW_HTML_NOTES["H1 an HTML comment"]}), "H1")

    def test_open_licence_links_stay_open(self):
        for note in ('Under <a href="%s">CC BY 4.0</a>.' % BY_URL,
                     '<img src="https://licensebuttons.net/l/by-sa/4.0/88x31.png" alt="CC BY-SA">',
                     '<!-- digitised 2020 --> Edition text.'):
            with self.subTest(note=note):
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": note})), ("open", ["open"], []))


class ManifestSummaryTests(unittest.TestCase):
    """Review round 5, repair 4 (verifier round 3, problems H and I): a manifest-level map of labels to counts
    ({'licenses': {'Public Domain': 1}}) gives its keys as labels (no invalid manifest); an open label in a summary
    under a plural key adds nothing (the record keeps its own licence), any other closes every file.  A variant
    licence field holding a licence object is read field by field: a link beside its label accompanies it."""

    F = SEF_FILE.as_posix()

    def _top(self, **top):
        return _sef_case(manifest=dict({"files": [{"path": self.F, "licence": "CC0"}]}, **top))

    def test_summaries(self):
        self.assertEqual(_sef_dist(self._top(licenses={"CC0": 1})), ("open", ["open"], []))
        # 'licence_counts' is no key of a manifest's top level since repair 5 (owner decision 13)
        root = self._top(licence_counts={"CC0": 1})
        self.assertTrue(_sef_schema_only(sefaria.load_file(root / SEF_FILE)))
        self.assertTrue(_sef_dist(root)[2])
        root = self._top(licenses=["CC0", "CC BY-SA 4.0"])
        self.assertEqual(_sef_dist(root), ("open", ["open"], []))
        self.assertEqual(sefaria.load_file(root / SEF_FILE).licence, "CC0")
        for top in ({"licenses": {"CC0": 1, "CC BY-NC 4.0": 5}}, {"licenses": {"unknown": 2}},
                    {"licenses": ["CC0", "Custom Licence 1.0"]}):
            with self.subTest(top=top):
                got = _sef_dist(self._top(**top))
                self.assertEqual(got[:2], ("local_only", ["local_only"]), top)
                self.assertEqual(got[2], [], top)

    def test_variant_licence_objects(self):
        root = _sef_case(file_fields={"licence": {"name": "CC0", "url": CC0_URL}})
        # no restriction; 'licence' is outside the known version-file schema since repair 5 (owner decision 13)
        _sef_open_or_schema(self, root, False, "licence object")
        self.assertEqual(sefaria.load_file(root / SEF_FILE).licence, "CC0")
        for fields in ({"licence": {"name": "CC0", "url": NC_URL}}, {"licence": {"name": "CC BY-NC 4.0"}},
                       {"licence": {"name": "CC0", "url": "https://example.org/licenses/custom/1.0/"}}):
            with self.subTest(fields=fields):
                self.assertEqual(_sef_dist(_sef_case(file_fields=fields))[0], "local_only", fields)


#: Owner decision 13, repair 4 (docs section 16): synthetic open variants the allow-list rule closes.  Pinned so
#: that relaxing one is a deliberate owner decision.  Real and committed inputs classify exactly as at base.
ALLOW_LIST_CLOSURES = {
    "a state word answered false outside a rights scope 'modified': false": {"modified": False},
    "'adapted': false": {"adapted": False},
    "'derivative': false": {"derivative": False},
    "'isDerivative': false": {"isDerivative": False},
    "'hasCopies': false": {"hasCopies": False},
    "'hasSharedRoots': false": {"hasSharedRoots": False},
    "'changes_flags': {'modified': 'no'}": {"changes_flags": {"modified": "no"}},
    "a medium below 'distribution' 'online'": {"distribution": "online"},
    "a distributor's name below 'distribution' 'Sefaria'": {"distribution": "Sefaria"},
    "a number of sales 'sales': 0": {"sales": 0},
    "prose in a rights field 'usage_notes': 'Free for any use, including commercial use, with attribution.'": {
        "usage_notes": "Free for any use, including commercial use, with attribution."},
    "a link to a page in a rights field 'terms_url': '<a copyright page>'": {
        "terms_url": "https://example.org/about/copyright"},
    "a name below an action key 'sharing': 'Sefaria'": {"sharing": "Sefaria"},
    "prose in a licence object {'name': 'CC0', 'note': 'see deed'}": {"licence": {"name": "CC0",
                                                                                 "note": "see deed"}},
    "a status not on the allow-list 'status': 'draft'": {"status": "draft"},
    "a link to a page that is no licence in a licence field 'licence_link': '<a wiki page>'": {
        "licence_link": "https://he.example.org/wiki/Page"},
    "a permission answered by an open word that does not grant it 'commercial_use': 'free'": {
        "commercial_use": "free"},
    "an empty object where a licence belongs 'rights': {}": {"rights": {}},
    "a number in a licence object that is no count, year or version {'name': 'CC0', 'n': 3}": {
        "licence": {"name": "CC0", "n": 3}},
}


class AllowListClosureTests(unittest.TestCase):
    """Review round 5, repair 4: classes of synthetic open variants the allow-list rule closes (owner decision 13).
    Each closes the Sefaria version file and a pack stream (manifest)."""

    def test_classes(self):
        for case, fields in ALLOW_LIST_CLOSURES.items():
            with self.subTest(case=case):
                got = _places(fields)
                self.assertEqual(got["file"], "local_only", (case, got))
                self.assertEqual(got["pack manifest"], "local_only", (case, got))
        self.assertEqual(_sef_dist(_sef_case(manifest={"files": [{"path": SEF_FILE.as_posix(), "licence": "CC0"}],
                                                       "licenses": {"CC0": 1, "CC BY-NC 4.0": 5}}))[0], "local_only")


# ---------------------------------------------------------------------------------------------------
# Review round 5, repair 5: the known schemas of the metadata
# ---------------------------------------------------------------------------------------------------

#: Verifier round 4, problems 1-8, 12, 13 and 15: every repro variant.  Each key is outside every place's known
#: schema (keys compared exactly, case included), so each closes in every place of ``_places`` whatever it says
#: (owner decision 13).  Problems 9 (nested duplicates), 10 (an HTML licence link), 11 (free-text phrasing) and 14
#: (deep nesting) need raw JSON, a note or depth: ``SchemaAllowListTests`` covers them on their own.
SCHEMA_REPRO_FIELDS = {
    "P1 'versionStatus': 'locked'": {"versionStatus": "locked"},
    "P1 'heVersionStatus': 'locked'": {"heVersionStatus": "locked"},
    "P2 'Text': {'license': NC}": {"Text": {"license": "CC BY-NC 4.0"}},
    "P2 'TEXT': ['All rights reserved.']": {"TEXT": ["All rights reserved."]},
    "P2 'Versions': [[NC, '<a link>']]": {"Versions": [["CC BY-NC 4.0", "https://example.org/v"]]},
    "P2 'VERSIONS': {'licence': 'Tier 5'}": {"VERSIONS": {"licence": "Tier 5"}},
    "P2 'Text': ['synthetic'] (no statement)": {"Text": ["synthetic"]},
    "P3 'tier_number': 5": {"tier_number": 5},
    "P3 'tier': {'number': 5}": {"tier": {"number": 5}},
    "P3 'distribution': {'tier_number': 5}": {"distribution": {"tier_number": 5}},
    "P3 'restriction_count': 2": {"restriction_count": 2},
    "P3 'licence_counts': {NC: 3}": {"licence_counts": {"CC BY-NC 4.0": 3}},
    "P3 'licence_counts': {'local only': 2}": {"licence_counts": {"local only": 2}},
    "P3 'tiers': {'5': 1}": {"tiers": {"5": 1}},
    "P4 'copyright': 'Internal use only'": {"copyright": "Internal use only"},
    "P4 'copyright': {'holder': 'by arrangement'}": {"copyright": {"holder": "by arrangement"}},
    "P4 'terms': {'source': 'staff copy'}": {"terms": {"source": "staff copy"}},
    "P5 'permissions': {'modifications': 'with permission'}": {"permissions": {"modifications": "with permission"}},
    "P5 'permissions': {'reproduction': 'on request'}": {"permissions": {"reproduction": "on request"}},
    "P6 'terms': {'scope': 'classroom', 'ok': true}": {"terms": {"scope": "classroom", "ok": True}},
    "P7 'reproduction': 0": {"reproduction": 0},
    "P7 'sharing': 'with permission'": {"sharing": "with permission"},
    "P7 'visibility': 'private'": {"visibility": "private"},
    "P7 'dont_redistribute': true": {"dont_redistribute": True},
    "P8 'CCLicense': 'BY-NC'": {"CCLicense": "BY-NC"},
    "P8 'CCLicense': 'CC0' (an open label)": {"CCLicense": "CC0"},
    "P8 'DCRights': 'Some rights reserved'": {"DCRights": "Some rights reserved"},
    "P8 'PDStatus': 'not public domain'": {"PDStatus": "not public domain"},
    "P8 'ODRLPermissions': []": {"ODRLPermissions": []},
    "P8 'rights2': 'restricted'": {"rights2": "restricted"},
    "P8 'LICENSEterms': 'ask first'": {"LICENSEterms": "ask first"},
    "P8 'SPDXLicenseId': 'LicenseRef-custom'": {"SPDXLicenseId": "LicenseRef-custom"},
    "P8 'licence1': NC": {"licence1": "CC BY-NC 4.0"},
    "P8 'sublicence': false": {"sublicence": False},
    "P12 'postings': 'AAAA'": {"postings": "AAAA"},
    "P12 'tier_postings': 'AQID'": {"tier_postings": "AQID"},
    "P12 'sense_postings': {'tier': 5}": {"sense_postings": {"tier": 5}},
    "P13 'licenseVetted': true": {"licenseVetted": True},
    "P13 'licenseVetted': false": {"licenseVetted": False},
    "P15 'copyright': {'status': 'active'}": {"copyright": {"status": "active"}},
    "P15 'copyright_status': 'current'": {"copyright_status": "current"},
    "P15 'in_copyright': true": {"in_copyright": True},
}

#: For each place of ``_places`` but 'file nested': known keys with a value of the form real inputs give them,
#: stating nothing that restricts.
SCHEMA_KNOWN_KEYS = {
    "pack payload": {"licence": "CC BY 4.0", "numbering": "Saints.Bible (synthetic)", "changes": "synthetic",
                     "attribution": []},
    "pack manifest": {"changes": "synthetic", "licences": {GRC: "CC BY 4.0"}, "attribution": [],
                      "measured": {"grc": {"lemmas": 3}}},
    "row": {"title": "Onkelos Genesis", "versionTitle": "Synthetic Edition", "kept": True, "license": "CC0"},
    "manifest top level": {"note": "Synthetic manifest.", "licenses": {"CC0": 1}, "generated": "2026-12-06",
                           "counts": {"kept": 1}},
    "file": {"license": "CC0", "versionTitle": "Synthetic Edition", "status": "locked", "isPrimary": True,
             "priority": 1.0, "direction": "rtl", "text": [["synthetic"]]},
}

#: For each place: values of a form the known key does not take (a payload's 'language' or 'schema' are read
#: before the metadata and raise, as at base, so they are left out).
SCHEMA_BAD_FORMS = {
    "pack payload": [{"numbering": 5}, {"attribution": {"licence": "CC BY 4.0"}},
                     {"attribution": [{"source": "internal draft", "licence": "CC BY 4.0"}]},
                     {"attribution": [{"data": "Greek NT lemmas", "licence": "CC BY 4.0",
                                       "link": "https://example.org/x"}]},
                     {"licence": {"name": "CC BY 4.0"}}, {"changes": ["synthetic"]}],
    "pack manifest": [{"schema": "saints concordance pack v3"}, {"measured": {"grc": {"lemmas": -1}}},
                      {"measured": {"grc": {"lemmas": "3"}}}, {"measured": {"grc": {"lemmas": 1.5}}},
                      {"coverage": {"greek": {"indexed_share_of_tokens": True}}},
                      {"licences": {"saints concordance grc": "CC BY 4.0"}}, {"files": {"grc": "see the owner"}},
                      {"files": {"grc": "private.json"}}, {"files": {"local": GRC}},
                      {"changes": {"text": "synthetic"}},
                      {"attribution": [{"data": "Greek NT lemmas", "source": "by arrangement",
                                        "licence": "CC BY 4.0"}]}],
    "row": [{"sha256": "abc"}, {"kept": "maybe"}, {"licence": {"name": "CC0", "url": NC_URL}},
            {"licence": {"name": "CC0", "url": "https://example.org/terms"}}, {"title": 5}, {"status": "draft"},
            {"licence": ["CC0"]}],
    "manifest top level": [{"counts": {"kept": "1"}}, {"generated": 5}, {"licenses": {"CC0": -1}}, {"note": ["x"]},
                           {"licenses": {"CC0": 1.5}}, {"counts": {"kept": True}}],
    "file": [{"status": "draft"}, {"priority": "1"}, {"priority": -1}, {"priority": True}, {"isPrimary": "yes"},
             {"direction": "up"}, {"language": "Hebrew"}, {"license": {"name": "CC0"}}, {"versions": [["a", 1]]},
             {"categories": "Targum"}, {"purchaseInformationURL": "see the shop"},
             {"schema": {"heTitle": "a", "rights": "x"}}, {"schema": []}, {"sectionNames": [["Chapter"]]},
             {"languageFamilyName": "private"}, {"languageFamilyName": "Hebrew"}],
}


def _place(place: str, fields) -> "list[str]":
    """Every distribution the layer gives the synthetic material when ``fields`` are added in one place of
    ``_PLACES``: the Greek stream of a pack (payload or manifest); ``load_file`` and each ``load_report`` record of
    the Sefaria file (manifest row, manifest top level, version file and its nested ``versionInfo``)."""
    base = _tmp("r5f_place")
    f = SEF_FILE.as_posix()
    if place in ("pack payload", "pack manifest"):
        if place == "pack payload":
            d = _pack(base / "p", greek_marked=False)
            for name in (GRC, "saints-concordance-grc-lex.json.gz"):     # every value kept, null included
                data = json.loads(gzip.decompress((d / name).read_bytes()).decode("utf-8"))
                data.update(fields)
                fx.write_gz_json(d / name, data)
        else:
            d = _pack(base / "m", greek_marked=False, manifest=dict(PACK_SCHEMA, **fields))
        return [P.ConcordancePack(d, open_only=False).lang("greek").distribution]
    if place == "row":
        root = _sef_case(manifest={"files": [dict({"path": f, "licence": "CC0"}, **fields)]})
    elif place == "manifest top level":
        root = _sef_case(manifest=dict({"files": [{"path": f, "licence": "CC0"}]}, **fields))
    elif place == "file":
        root = _sef_case(file_fields=fields)
    else:
        root = _sef_case(file_fields={"versionInfo": fields})
    one, report, _invalid = _sef_dist(root)
    return [one] + list(report)


def _closed(got) -> bool:
    """No distribution of ``_place`` is open."""
    return bool(got) and "open" not in got


def _at_depth(place: str, key: str, value, depth: int):
    """Fields that put ``{key: value}`` ``depth`` objects below the place's top level, inside structures that
    place's schema knows (a pack's 'measured' counts or an attribution entry, a row's licence object, a manifest's
    'counts', a version file's ``schema`` nodes); the depth is capped where the place has no deeper structure."""
    leaf = {key: value}
    if depth <= 0 or place == "file nested":
        return leaf
    if place == "pack payload":
        return {"attribution": [leaf]}
    if place == "pack manifest":
        return {"measured": leaf} if depth == 1 else {"measured": {"grc": leaf}}
    if place == "row":
        return {"licence": dict({"name": "CC0"}, **leaf)}
    if place == "manifest top level":
        return {"counts": leaf}
    node = leaf
    for _ in range(depth - 1):
        node = {"nodes": [node]}
    return {"schema": node}


def _fuzz_cases(seed: int, count: int):
    """``count`` seeded random (key, value, depth) triples: keys in snake_case, camelCase, CamelCase, upper case,
    with digits, case variants of known keys and random letters; values of every JSON form, open-looking ones
    included ('CC0', 'yes', true, 0), nested up to three levels."""
    import random
    import string
    rng = random.Random(seed)
    words = ["licence", "license", "rights", "terms", "status", "tier", "copyright", "permission", "usage",
             "access", "share", "open", "public", "text", "versions", "note", "source", "data", "count", "hidden",
             "flag", "version", "title", "attribution", "measured", "changes", "kept", "priority", "schema"]
    known = sorted({k for keys in SCHEMA_KNOWN_KEYS.values() for k in keys})

    def key() -> str:
        kind = rng.randrange(6)
        ws = rng.sample(words, rng.randint(1, 3))
        if kind == 0:
            return "_".join(ws)
        if kind == 1:
            return ws[0] + "".join(w.capitalize() for w in ws[1:])
        if kind == 2:
            return "".join(w.upper() if rng.random() < 0.5 else w.capitalize() for w in ws)
        if kind == 3:
            return "".join(rng.choice(string.ascii_letters + string.digits + "_-")
                           for _ in range(rng.randint(1, 12)))
        if kind == 4:
            k = rng.choice(known)
            return "".join(c.upper() if rng.random() < 0.5 else c.lower() for c in k)
        return rng.choice(words) + str(rng.randint(0, 9))

    def value(depth: int):
        r = rng.random()
        if depth > 0 and r < 0.25:
            return {key(): value(depth - 1)}
        if depth > 0 and r < 0.4:
            return [value(depth - 1) for _ in range(rng.randint(0, 2))]
        return rng.choice(["CC0", "CC BY 4.0", "Public Domain", "open", "yes", "public", "", "none", "locked", True,
                           False, 0, 1, 2.5, None, CC0_URL, BY_URL, "Synthetic Edition"])

    return [(key(), value(rng.randint(0, 3)), rng.randint(0, 4)) for _ in range(count)]


def _raw_case(place: str, edit) -> "list[str]":
    """``_place`` of a tree whose JSON text in ``place`` is changed by ``edit`` (text -> text): raw JSON, so that a
    key may be given twice in one object."""
    base = _tmp("r5f_raw")
    f = SEF_FILE.as_posix()
    if place in ("pack payload", "pack manifest"):
        d = _pack(base / "p", greek_marked=False)
        if place == "pack payload":
            p = d / GRC
            p.write_bytes(gzip.compress(edit(gzip.decompress(p.read_bytes()).decode("utf-8")).encode("utf-8")))
        else:
            (d / "manifest.json").write_text(edit((d / "manifest.json").read_text(encoding="utf-8")),
                                             encoding="utf-8")
        return [P.ConcordancePack(d, open_only=False).lang("greek").distribution]
    if place in ("row", "manifest top level"):
        root = _sef_case()
        (root / "LICENCE_MANIFEST.json").write_text(edit(json.dumps({"files": [{"path": f, "licence": "CC0"}]})),
                                                    encoding="utf-8")
    else:
        root = _sef_case()
        p = root / SEF_FILE
        p.write_text(edit(p.read_text(encoding="utf-8")), encoding="utf-8")
    one, report, _invalid = _sef_dist(root)
    return [one] + list(report)


def _replace_once(old: str, new: str):
    def edit(text: str) -> str:
        assert old in text, (old, text[:200])
        return text.replace(old, new, 1)
    return edit


#: Duplicate keys, top level and nested, in every place: (place, text found, text put in its place).  Both values
#: of each duplicated key are the same open value, so only the duplicate closes.
SCHEMA_DUPLICATES = [
    ("pack payload", '"changes": "synthetic"', '"changes": "synthetic", "changes": "synthetic"'),
    ("pack payload", '"attribution": []', '"attribution": [{"licence": "CC BY 4.0", "licence": "CC BY 4.0"}]'),
    ("pack manifest", '"schema": "saints-concordance-pack/v3"',
     '"schema": "saints-concordance-pack/v3", "schema": "saints-concordance-pack/v3"'),
    ("pack manifest", '"grc": {"lemmas": 3', '"grc": {"lemmas": 3, "lemmas": 3'),
    ("row", '"licence": "CC0"', '"licence": "CC0", "licence": "CC0"'),
    ("row", '"licence": "CC0"', '"licence": {"name": "CC0", "name": "CC0"}'),
    ("manifest top level", '{"files"', '{"note": "Synthetic.", "note": "Synthetic.", "files"'),
    ("manifest top level", '{"files"', '{"counts": {"kept": 1, "kept": 1}, "files"'),
    ("file", '"license": "CC0"', '"license": "CC0", "license": "CC0"'),
    ("file", '"license": "CC0"', '"license": "CC0", "schema": {"heTitle": "a", "heTitle": "a"}'),
    ("file", '"license": "CC0"', '"license": "CC0", "schema": {"nodes": [{"nodes": [{"key": "a", "key": "a"}]}]}'),
]

#: The same places with each key given once: open.
SCHEMA_DUPLICATE_CONTROLS = [
    ("pack payload", '"attribution": []', '"attribution": [{"licence": "CC BY 4.0"}]'),
    ("pack manifest", '"grc": {"lemmas": 3', '"grc": {"lemmas": 3'),
    ("row", '"licence": "CC0"', '"licence": {"name": "CC0"}'),
    ("manifest top level", '{"files"', '{"note": "Synthetic.", "counts": {"kept": 1}, "files"'),
    ("file", '"license": "CC0"', '"license": "CC0", "schema": {"heTitle": "a", "nodes": [{"nodes": [{"key": "a"}]}]}'),
]


class SchemaAllowListTests(unittest.TestCase):
    """Review round 5, repair 5 (verifier round 4, problems 1-15; the round-5 schema directive): the metadata of
    every place -- a pack's ``manifest.json`` and payload metadata, a Sefaria manifest row and top level, a version
    file -- must keep to that place's known schema (``pack.MANIFEST_SCHEMA`` / ``PAYLOAD_SCHEMA``,
    ``sefaria.MANIFEST_ROW_SCHEMA`` / ``MANIFEST_TOP_SCHEMA`` / ``VERSION_FILE_SCHEMA``; ``exports.schema_findings``).
    Keys are compared exactly, case included; a value of another form, a duplicate key anywhere and nesting deeper
    than ``SCHEMA_MAX_DEPTH`` close too (owner decision 13).  Data -- a payload's lemmas / roots / books /
    lemma_postings, a version file's ``text`` -- is not metadata.  Real-input-shaped metadata stays open."""

    def test_repro_variants_close_everywhere(self):
        for case, fields in SCHEMA_REPRO_FIELDS.items():
            with self.subTest(case=case):
                for place in _PLACES:
                    self.assertFalse(_fits(place, fields), (case, place))
                got = _places(fields)
                self.assertEqual(set(got.values()), {"local_only"}, (case, got))
        # where nothing else restricts, the schema alone closes (the detail names it)
        for case in ("P2 'Text': ['synthetic'] (no statement)", "P1 'versionStatus': 'locked'",
                     "P13 'licenseVetted': true"):
            with self.subTest(case=case):
                self.assertTrue(_sef_schema_only(sefaria.load_file(_sef_case(file_fields=SCHEMA_REPRO_FIELDS[case])
                                                                   / SEF_FILE)), case)

    def test_repro_variants_cli(self):
        base = _tmp("r5f_cli")
        f = SEF_FILE.as_posix()
        for case in ("P2 'Text': {'license': NC}", "P3 'tier': {'number': 5}", "P8 'CCLicense': 'CC0' (an open label)",
                     "P12 'postings': 'AAAA'"):
            with self.subTest(case=case):
                fields = SCHEMA_REPRO_FIELDS[case]
                d = _pack(base / ("p%d" % len(case)))
                _rewrite_payload(d, "grc", **fields)
                _compare_open(self, d, case)
                _sef_import_hides(self, _sef_case(file_fields=fields), case)
                _sef_import_hides(self, _sef_case(manifest={"files": [dict({"path": f, "licence": "CC0"}, **fields)]}),
                                  case)

    def test_status_locked_stays_open_in_a_version_file(self):
        # problem 1: the version file's own 'status' key takes 'locked' (real inputs); 'versionStatus' is no key
        self.assertEqual(_places({"status": "locked"}), _expected_open({"status": "locked"}))
        self.assertEqual(_places({"status": "locked"})["file"], "open")
        self.assertEqual(_place("file", {"status": "Locked"}), ["local_only", "local_only"])

    def test_case_variants_of_known_keys_close(self):
        for place, known in SCHEMA_KNOWN_KEYS.items():
            for k, v in known.items():
                with self.subTest(place=place, key=k):
                    self.assertNotIn("local_only", _place(place, {k: v}), (place, k))         # the control
                for var in sorted({k.upper(), k.capitalize(), k.swapcase(), k[0].upper() + k[1:]} - {k}):
                    with self.subTest(place=place, key=var):
                        self.assertFalse(_fits(place, {var: v}), (place, var))
                        self.assertTrue(_closed(_place(place, {var: v})), (place, var))

    def test_value_forms_outside_the_schema_close(self):
        for place, cases in SCHEMA_BAD_FORMS.items():
            for fields in cases:
                with self.subTest(place=place, fields=fields):
                    self.assertFalse(_fits(place, fields), (place, fields))
                    self.assertTrue(_closed(_place(place, fields)), (place, fields))

    def test_seeded_fuzz_closes_every_place(self):
        # 64 random keys and values per seed, at depths 0-4 inside known structures, in every place; a case that
        # happens to keep to the place's schema is left to the other rules and not counted
        for seed in (5, 13):
            for place in _PLACES:
                checked = 0
                for key, value, depth in _fuzz_cases(seed, 64):
                    fields = _at_depth(place, key, value, depth)
                    if _fits(place, fields):
                        continue
                    checked += 1
                    with self.subTest(seed=seed, place=place, fields=fields):
                        self.assertTrue(_closed(_place(place, fields)), (seed, place, fields))
                self.assertGreaterEqual(checked, 50, (seed, place))

    def test_duplicate_keys_close_everywhere(self):
        for place, old, new in SCHEMA_DUPLICATES:
            with self.subTest(place=place, new=new):
                self.assertTrue(_closed(_raw_case(place, _replace_once(old, new))), (place, new))
        for place, old, new in SCHEMA_DUPLICATE_CONTROLS:
            with self.subTest(control=new):
                self.assertNotIn("local_only", _raw_case(place, _replace_once(old, new)), (place, new))

    def test_depth_cap(self):
        deep = exports.SCHEMA_MAX_DEPTH
        # a version file's 'schema' nodes with known keys only: open within the cap, local-only beyond it
        self.assertEqual(_place("file", _at_depth("file", "heTitle", "a", 5)), ["open", "open"])
        self.assertTrue(_closed(_place("file", _at_depth("file", "heTitle", "a", deep + 2))))
        node = {"heTitle": "a"}
        for _ in range(deep):
            node = {"nodes": [node]}
        self.assertTrue(any("deeper than" in x
                            for x in exports.schema_findings({"schema": node}, sefaria.VERSION_FILE_SCHEMA,
                                                             refs=sefaria._VERSION_FILE_REFS)))
        # problem 14: 990 and 3000 levels below a rights key and below a known list (raw JSON text): local-only,
        # no exception
        for n in (990, 3000):
            nested = '{"rights": ' * n + '"x"' + "}" * n
            listed = "[" * n + '"CC BY 4.0"' + "]" * n
            for place, old, new in (
                    ("pack payload", '"changes": "synthetic"', '"changes": "synthetic", "distribution": ' + nested),
                    ("pack payload", '"attribution": []', '"attribution": ' + listed),
                    ("pack manifest", '"schema": "saints-concordance-pack/v3"',
                     '"schema": "saints-concordance-pack/v3", "distribution": ' + nested),
                    ("pack manifest", '"schema": "saints-concordance-pack/v3"',
                     '"schema": "saints-concordance-pack/v3", "attribution": ' + listed),
                    ("file", '"license": "CC0"', '"license": "CC0", "rights": ' + nested),
                    ("file", '"license": "CC0"', '"license": "CC0", "categories": ' + listed),
                    ("row", '"licence": "CC0"', '"licence": "CC0", "rights": ' + nested),
                    ("manifest top level", '{"files"', '{"licenses": ' + listed + ', "files"')):
                with self.subTest(n=n, place=place, key=new[len(old) + 3:][:14]):
                    self.assertTrue(_closed(_raw_case(place, _replace_once(old, new))), (n, place))
        # deeper than the JSON reader goes: the version file is unreadable (ValueError from ``load_file``, no record
        # in ``load_report``), a pack stream local-only; nothing raises RecursionError
        n = 200000
        root = _sef_case()
        f = root / SEF_FILE
        f.write_text(_replace_once('"license": "CC0"', '"license": "CC0", "rights": ' + "[" * n + "]" * n)(
            f.read_text(encoding="utf-8")), encoding="utf-8")
        with self.assertRaises(ValueError):
            sefaria.load_file(f)
        self.assertEqual(sefaria.load_report(root).records, [])
        self.assertEqual(_raw_case("pack payload", _replace_once('"attribution": []', '"attribution": ' + "[" * n
                                                                 + "]" * n)), ["local_only"])
        self.assertEqual(_raw_case("pack manifest", _replace_once(
            '"schema": "saints-concordance-pack/v3"', '"schema": "saints-concordance-pack/v3", "attribution": '
            + "[" * n + "]" * n)), ["local_only"])

    def test_free_text_phrases(self):
        # problem 11: phrases in free text (a version file's notes, a pack's 'changes', a manifest's 'note')
        for note in ("Not for publication.", "No AI training or scraping.", "Do not share.", "Don't redistribute.",
                     "Please do not further share this file.", "View only.", "Excerpts only.", "Single copy only.",
                     "Ask the owner first.", "Rights not yet cleared.", "Pending clearance.", "Under contract.",
                     "Members only."):
            with self.subTest(note=note):
                self.assertEqual(_place("file", {"versionNotes": note}), ["local_only", "local_only"], note)
                self.assertEqual(_place("pack payload", {"changes": note}), ["local_only"], note)
                self.assertTrue(_closed(_place("manifest top level", {"note": note})), note)
        for note in ("Do not miss a good day; do not let your share of good pass you by.",
                     "A gap in one copy is filled from the other.", "Digitised from the 1910 edition."):
            with self.subTest(control=note):
                self.assertEqual(_place("file", {"versionNotes": note}), ["open", "open"], note)
                self.assertEqual(_place("pack payload", {"changes": note}), ["open"], note)

    def test_html_licence_links(self):
        # problem 10: a rel="license" link to a page that is no open licence, and a title asking first, close
        for note in ('<link rel="license" href="https://example.org/custom-licence">',
                     '<a rel="license" href="https://example.org/terms">terms</a>',
                     '<a rel="license" href="%s">licence</a>' % NC_URL,
                     '<a href="https://example.org/edition" title="ask first">source</a>'):
            with self.subTest(note=note):
                self.assertEqual(_place("file", {"versionNotes": note}), ["local_only", "local_only"], note)
        self.assertEqual(_place("file", {"versionNotes": '<a rel="license" href="%s">CC0</a>' % CC0_URL}),
                         ["open", "open"])

    def test_real_shaped_metadata_stays_open(self):
        f = SEF_FILE.as_posix()
        real_file = {
            "title": "Onkelos Genesis", "heTitle": "synthetic", "categories": ["Tanakh", "Targum", "Onkelos"],
            "language": "he", "actualLanguage": "arc", "languageFamilyName": "aramaic",
            "versionTitle": "Synthetic Edition", "versionTitleInHebrew": "synthetic",
            "versionSource": "https://example.org/synthetic", "versionNotes": "", "versionNotesInHebrew": "",
            "license": "CC0", "status": "locked", "isSource": False, "isPrimary": True, "digitizedBySefaria": False,
            "direction": "rtl", "sectionNames": ["Chapter", "Verse"], "priority": 1.0,
            "purchaseInformationImage": "https://example.org/cover.png",
            "purchaseInformationURL": "https://example.org/buy",
            "schema": {"heTitle": "a", "enTitle": "b", "key": "Onkelos Genesis",
                       "nodes": [{"heTitle": "c", "enTitle": "d", "key": "e"}]}}
        self.assertEqual(_place("file", real_file), ["open", "open"])
        digest = hashlib.sha256((_sef_case() / SEF_FILE).read_bytes()).hexdigest()
        row = {"path": f, "licence": {"name": "CC0", "url": CC0_URL}, "sha256": digest, "title": "Onkelos Genesis",
               "versionTitle": "Synthetic Edition", "kept": True}
        self.assertEqual(_sef_dist(_sef_case(manifest={"files": [row]})), ("open", ["open"], []))
        top = {"files": [{"path": f, "licence": "CC0"}], "generated": "2026-12-01", "generated_by": "synthetic",
               "source": "https://example.org", "note": "Synthetic manifest.", "counts": {"kept": 1},
               "licenses": {"CC0": 1}}
        self.assertEqual(_sef_dist(_sef_case(manifest=top)), ("open", ["open"], []))
        attribution = [{"data": "Greek NT lemmas", "source": "STEPBible TAGNT, Tyndale House Cambridge",
                        "licence": "CC BY 4.0", "link": "https://STEPBible.github.io/STEPBible-Data"}]
        man = {"files": {"grc": GRC, "grc-lex": "saints-concordance-grc-lex.json.gz"}, "licences": {GRC: "CC BY 4.0"},
               "measured": {"grc": {"lemmas": 3, "roots": 1, "lemma_verse_pairs": 20}, "hubs": {"hubs": 2},
                            "csv_rows": 4},
               "coverage": {"greek": {"tokens": 10, "indexed_share_of_tokens": 0.9}},
               "attribution": attribution, "changes": "Changes made by the synthetic builder."}
        self.assertEqual(_place("pack manifest", man), ["open"])
        self.assertEqual(_place("pack payload", {"attribution": attribution}), ["open"])

    def test_committed_pack_keeps_to_its_schema(self):
        pk = P.ConcordancePack()
        mpath = pk.pack_dir / "manifest.json"
        if not pk.present_languages or not mpath.is_file():
            self.skipTest("no committed Concordance pack in this checkout")
        self.assertEqual(exports.schema_findings(json.loads(mpath.read_text(encoding="utf-8")), P.MANIFEST_SCHEMA), [])
        for lang in pk.present_languages:
            self.assertEqual(pk.lang(lang).rights["reasons"], [], lang)
        for p in sorted(pk.pack_dir.glob("saints-concordance-*.json.gz")):
            if "hubs" in p.name:
                continue                                    # the hubs file is not read by the layer
            with self.subTest(file=p.name):
                meta = {k: v for k, v in json.loads(gzip.decompress(p.read_bytes()).decode("utf-8")).items()
                        if k not in ("lemmas", "roots", "books", "lemma_postings")}
                self.assertEqual(exports.schema_findings(meta, P.PAYLOAD_SCHEMA), [], p.name)

    def test_schema_findings_helper(self):
        form = exports.schema_map({"a": exports.SCHEMA_COUNT, "b": exports.schema_list(exports.SCHEMA_TEXT)})
        self.assertEqual(exports.schema_findings({"a": 1, "b": ["x"]}, form), [])
        self.assertEqual(len(exports.schema_findings({"A": 1, "b": "x", "c": None}, form)), 3)
        self.assertTrue(exports.schema_findings({"a": True}, form))                   # a boolean is no count
        self.assertTrue(exports.schema_findings({"a": float("nan")}, exports.schema_map({"a": exports.SCHEMA_NUMBER})))
        node = {"heTitle": "a"}
        for _ in range(100000):
            node = {"nodes": [node]}
        found = exports.schema_findings({"schema": node}, sefaria.VERSION_FILE_SCHEMA, refs=sefaria._VERSION_FILE_REFS)
        self.assertEqual(len(found), 1)                                               # no RecursionError
        self.assertIn("deeper than", found[0])
        deep = []
        for _ in range(100000):
            deep = [deep]
        self.assertEqual(exports.schema_findings({"b": [deep]}, form), ["b[0]: a list of 1 item is not a string"])
        self.assertIsNone(exports.schema_problem([], "x"))
        self.assertIn("known schema", exports.schema_problem(["a", "b", "c", "d"], "the file"))


# ---------------------------------------------------------------------------------------------------
# Review round 6 (verifier round 5): every string a schema accepts is controlled or judged; every section a manifest
# schema accepts is read; status fields must agree
# ---------------------------------------------------------------------------------------------------

#: Restrictive strings put in each position a schema accepts a string: free text, a licence label, a URL, and
#: candidates for a pattern (each used only where it fits the pattern: a path ending in '.json', a language code, a
#: pack file name).  None states anything a real input states (``exports.explicit_restriction`` reads each).
S1_TEXT = ["CC BY-NC 4.0", "Non-commercial use only", "NC/ND only, see terms", "Not to be shared outside the project"]
S1_LABEL = ["CC BY-NC 4.0", "unknown"]
S1_URL = [NC_URL]
S1_PATTERN = ["CC BY-NC 4.0.json", "Onkelos/Non-commercial use only.json", "nc", "nd", "saints-concordance-by-nc.json.gz",
              "CC-BY-NC", "Tier5"]
#: Keys tried where a schema accepts keys by a pattern (the first that fits): a stream code, the synthetic file, a word.
S1_SAMPLE_KEYS = ["grc", SEF_FILE.as_posix(), "Synthetic"]


def _s1_positions(form, refs=None, depth: int = 0):
    """``[(where, build, kind, leaf)]``: every position of the schema ``form`` where a string is accepted -- a value of
    a leaf form 'text' / 'label' / 'url' / 'open_url' / 'enum' / 'pattern', or a key matched by a pattern (``kind``
    'key') -- each with ``build(s)``, a value of ``form`` holding the string ``s`` at that position.  A recursive form
    (a version file's ``schema`` nodes) is followed two levels down."""
    kind = form[0]
    if kind == "ref":
        return [] if depth > 2 else _s1_positions(refs[form[1]], refs, depth + 1)
    if kind in ("text", "label", "url", "open_url", "enum", "pattern"):
        return [("", lambda s: s, kind, form)]
    if kind == "list":
        return [("[0]" + w, (lambda s, b=b: [b(s)]), k, leaf) for w, b, k, leaf in _s1_positions(form[1], refs, depth)]
    if kind == "any":
        return [x for alt in form[1] for x in _s1_positions(alt, refs, depth)]
    if kind != "map":
        return []                                     # bool / count / number / data: no string
    fields, key_re, vform = form[1], form[2], form[3]
    out = []
    for k, sub in fields.items():
        out.extend(("." + k + w, (lambda s, b=b, k=k: {k: b(s)}), kk, leaf)
                   for w, b, kk, leaf in _s1_positions(sub, refs, depth))
    if key_re is not None:
        sample = {"data": "CC0", "count": 1, "label": "CC BY 4.0"}.get(vform[0], "CC0")
        out.append((".<key>", (lambda s, sample=sample: {s: sample}), "key", ("pattern", key_re)))
        key = next((c for c in S1_SAMPLE_KEYS if key_re.fullmatch(c)), None)
        if key is not None:
            out.extend((".<%s>%s" % (key, w), (lambda s, b=b, key=key: {key: b(s)}), kk, leaf)
                       for w, b, kk, leaf in _s1_positions(vform, refs, depth))
    return out


def _s1_values(kind: str, leaf) -> "list[str]":
    """The restrictive strings tried at a position: none for a controlled form (an enumerated value, an allow-listed
    open licence URL, a pattern no restrictive candidate fits: a sha256)."""
    if kind == "text":
        return S1_TEXT
    if kind == "label":
        return S1_LABEL
    if kind == "url":
        return S1_URL
    if kind in ("pattern", "key"):
        return [c for c in S1_PATTERN + S1_TEXT + S1_URL if leaf[1].fullmatch(c) and exports.explicit_restriction(c)]
    return []


#: Places for the enumeration: (place for ``_place``, schema, refs, top-level keys left out).  A Sefaria manifest's
#: top level is enumerated without its sections and containers (rows are checked by the row schema, and a section
#: beside the 'files' rows of ``_place`` is unread, which closes on its own: ``test_unread_sections_close``).
S1_PLACES = [
    ("file", sefaria.VERSION_FILE_SCHEMA, sefaria._VERSION_FILE_REFS, ("text",)),
    ("row", sefaria.MANIFEST_ROW_SCHEMA, None, ()),
    ("manifest top level", sefaria.MANIFEST_TOP_SCHEMA, None,
     sefaria.KEPT_SECTIONS + sefaria.EXCLUDED_SECTIONS + sefaria._CONTAINER_KEYS),
    ("pack payload", P.PAYLOAD_SCHEMA, None, ()),
    ("pack manifest", P.MANIFEST_SCHEMA, None, ()),
]


#: Pack files the studio never reads (the hubs, the decoder, the hub-occurrence table).  A 'licences' label keyed by
#: one of them is scoped to that file and closes no stream, as at 2bebbc3 (``pack._known_file_keys``).
S1_UNREAD_PACK_FILES = ("saints-concordance-hubs.json.gz", "saints-concordance-decoder.js",
                        "saints-concordance-hub-occurrences.csv")


def _s1_place(place: str, fields, where: str = "") -> "list[str]":
    """``_place``, except that a row whose 'path' is replaced keeps naming the synthetic file by 'relative_path', and
    that a pack manifest position naming the Hebrew or Latin files (``files.heb``, ``files.lat-lex``,
    ``licences.saints-concordance-heb.json.gz``, ``licences.hebrew``) is measured on that stream (a label scoped to
    one stream's files applies to that stream only)."""
    lang = ("hebrew" if re.search(r"[./-]heb", where) else "latin" if re.search(r"[./-]lat", where) else "greek")
    if place == "pack manifest" and lang != "greek":
        d = _pack(_tmp("r6_s1") / "m", greek_marked=False, manifest=dict(PACK_SCHEMA, **fields))
        return [P.ConcordancePack(d, open_only=False).lang(lang).distribution]
    if place == "row" and "path" in fields:
        root = _sef_case(manifest={"files": [dict({"relative_path": SEF_FILE.as_posix(), "licence": "CC0"}, **fields)]})
        one, report, _invalid = _sef_dist(root)
        return [one] + list(report)
    return _place(place, fields)


def _s1_cases():
    """``[(place, where, fields, kind)]`` of every judged position x restrictive value, and ``[(place, where, kind)]``
    of the controlled positions (no restrictive string fits there)."""
    judged, controlled = [], []
    for place, form, refs, left_out in S1_PLACES:
        for where, build, kind, leaf in _s1_positions(form, refs):
            top = where.split(".")[1].split("[")[0] if where.startswith(".") else ""
            if top in left_out:
                continue
            values = _s1_values(kind, leaf)
            if not values:
                controlled.append((place, where, kind))
            for v in values:
                fields = build(v)
                if where == ".<key>" and place == "manifest top level":
                    continue                          # a top-level key naming a file: ``test_file_key_names_are_judged``
                judged.append((place, where, fields, kind))
    return judged, controlled


#: Round-6 container repros (verifier round 5, problem 1): a manifest whose rows sit in a section or container the
#: reader does not read beside the ones it reads.  Each closes the synthetic file (the manifest is invalid).
def _s2_shapes():
    f = SEF_FILE.as_posix()
    ok = {"path": f, "licence": "CC0"}
    nc = {"path": f, "licence": "CC BY-NC 4.0"}
    ex = {"path": f, "license": "CC-BY-NC", "reason": "NonCommercial"}
    return {
        "files then entries (NC)": {"files": [ok], "entries": [nc]},
        "files then rows (NC)": {"files": [ok], "rows": [nc]},
        "files then versions (NC)": {"files": [ok], "versions": [nc]},
        "files then items.excluded": {"files": [ok], "items": {"excluded": [{"path": f}]}},
        "files object then records (NC)": {"files": {f: "CC0"}, "records": [nc]},
        "files.kept then manifest.excluded": {"files": {"kept": [ok]}, "manifest": {"excluded": [{"path": f}]}},
        "kept then files.excluded": {"kept": [ok], "files": {"excluded": [ex]}},
        "kept then files list (NC)": {"kept": [ok], "files": [nc]},
        "kept then entries object (NC)": {"kept": [ok], "entries": {f: "CC BY-NC 4.0"}},
        "excluded then files.kept": {"excluded": [ex], "files": {"kept": [ok]}},
        "skipped then manifest.kept": {"skipped": [ex], "manifest": {"kept": [ok]}},
        "files.kept then entries.excluded": {"files": {"kept": [ok]}, "entries": {"excluded": [ex]}},
        "files list then records object (NC)": {"files": [ok], "records": {f: "CC BY-NC 4.0"}},
        "kept object then rows (ND)": {"kept": {f: "CC0"}, "rows": [{"path": f, "licence": "CC BY-ND 4.0"}]},
        "entries (NC) then files (order)": {"entries": [nc], "files": [ok]},
        "files object holding excluded": {"files": {"excluded": {f: "CC-BY-NC"}}},
        "Entries (case) beside files": {"files": [ok], "Entries": [nc]},
    }


#: Real-shaped manifests that read every section they hold: open.
def _s2_controls():
    f = SEF_FILE.as_posix()
    ok = {"path": f, "licence": "CC0"}
    other = {"path": "Onkelos/other.json", "license": "CC-BY-NC", "reason": "NonCommercial"}
    return {
        "kept + excluded (the owner's shape)": {"generated": "simulation", "counts": {"kept": 1, "excluded": 1},
                                                "kept": [ok], "excluded": [other]},
        "files.kept + files.excluded": {"files": {"kept": [ok], "excluded": [other]}},
        "files list + excluded": {"files": [ok], "excluded": [other]},
        "files object": {"files": {f: "CC0"}},
        "a list of rows": [ok],
    }


#: Rows whose status fields disagree (verifier round 5, problem 2): each leaves its file out.
S3_ROWS = {
    "status kept, decision excluded": {"status": "kept", "decision": "excluded"},
    "status true, include false": {"status": True, "include": False},
    "kept true, selected false": {"kept": True, "selected": False},
    "action keep, result rejected": {"action": "keep", "result": "rejected"},
    "status ok, decision no": {"status": "ok", "decision": "no"},
    "status downloaded, decision excluded": {"status": "downloaded", "decision": "excluded"},
    "decision excluded, status kept (order)": {"decision": "excluded", "status": "kept"},
}
#: Rows whose status fields all say kept: open.
S3_CONTROLS = {
    "status kept": {"status": "kept"},
    "status kept, decision kept": {"status": "kept", "decision": "kept"},
    "kept true, selected true": {"kept": True, "selected": True},
    "status downloaded, include yes": {"status": "downloaded", "include": "yes"},
}

#: The round-6 free-text phrasings (verifier round 5, problem 6): each states a restriction.
R6_PHRASES = ["Licensed, not sold.", "Commercial use requires a licence.", "Not open licensed.",
              "Subject to the publisher's terms.", "Owned by Synthetic Publications.",
              "Unpublished draft, not for public release.", "Sefaria-only licence", "Sefaria only", "Ask the owner",
              "Not to be shared outside the project", "Keep private", "Private copy", "For review only",
              "This text is not in the public domain.", "Saints numbering (staff copy)"]
#: Prose of the same kind that states nothing: open.
R6_PHRASE_CONTROLS = ["Do not miss a good day; do not let your share of good pass you by.",
                      "Digitized by Sefaria from the public domain edition.", "Reviewed and corrected in 2020.",
                      "Licensed under CC BY-SA 4.0."]

#: versionNotes HTML naming a licence that is not open (verifier round 5, problem 7), and controls.
R6_HTML = {
    "property cc:license": '<a property="cc:license" href="https://example.org/our-terms">terms</a>',
    "rel dc:rights": '<a rel="dc:rights" href="https://example.org/our-terms">x</a>',
    "meta dcterms.license": '<meta name="dcterms.license" content="https://example.org/our-terms">',
    "meta DC.rights": '<meta name="DC.rights" content="https://example.org/our-terms">',
    "entity-encoded rel": '<a rel="&#108;icense" href="https://example.org/our-terms">x</a>',
    "link text License": '<a href="https://example.org/our-terms">License</a>',
    "plain Licence: host/path": "Licence: example.org/our-licence",
    "meta content label NC": '<meta name="license" content="CC BY-NC 4.0">',
    "itemprop license without target": '<span itemprop="license">ours</span>',
}
R6_HTML_CONTROLS = {
    "rel license to the CC0 deed": '<a rel="license" href="%s">CC0</a>' % CC0_URL,
    "link text License to the CC BY deed": '<a href="%s">License</a>' % BY_URL,
    "plain Licence: the CC0 deed without a scheme": "Licence: creativecommons.org/publicdomain/zero/1.0/",
    "meta license CC0 label": '<meta name="license" content="CC0">',
    "a plain link": '<a href="https://example.org/about">About this edition</a>',
}


class SchemaJudgedTests(unittest.TestCase):
    """Review round 6 (verifier round 5, problems 1-9): (S1) every string a schema accepts is either a controlled value
    (an enumerated value, a strict pattern: a path ending in '.json', a sha256) or judged (a licence label in full,
    free text by ``exports.explicit_restriction``, a pack manifest's format identifier by
    ``exports.identifier_restriction``) -- a version file's ``schema`` node titles, a manifest row's path fields, a key
    naming a file and long base64-shaped pack text included; (S2) every section and
    container a Sefaria manifest schema accepts is read, else the manifest is invalid; (S3) a row's status fields must
    all say kept (the first field never wins).  Real-shaped inputs stay open."""

    def test_every_accepted_string_position_closes_on_a_restriction(self):
        judged, controlled = _s1_cases()
        self.assertGreater(len(judged), 150)
        places = {p for p, _w, _f, _k in judged}
        self.assertEqual(places, {p for p, _s, _r, _l in S1_PLACES})
        for place, where, fields, kind in judged:
            with self.subTest(place=place, where=where, fields=fields):
                self.assertTrue(_fits(place, fields) or place == "row", (place, where, fields))
                unread = [n for n in S1_UNREAD_PACK_FILES if place == "pack manifest" and n in where]
                if unread:
                    # review round 8 (exact 'licences' keys): a label keyed by a file no stream reads is read and
                    # scoped to that file; no stream's own files carry that scope
                    labels = P.metadata_labels(fields, "manifest.json", data_keys=False)
                    self.assertEqual({x["scope"] for x in labels}, {P.file_key(unread[0])}, (where, labels))
                    self.assertNotIn(P.file_key(unread[0]), {P.file_key(P.pack_file(lang, lex=lex))
                                                             for lang in P.LANGS for lex in (False, True)})
                    continue
                got = _s1_place(place, fields, where)
                self.assertTrue(_closed(got), (place, where, kind, fields, got))
        # the controlled positions: enumerated values, allow-listed open licence URLs and patterns no prose fits
        self.assertTrue(all(k in ("enum", "open_url", "pattern") for _p, _w, k in controlled), controlled)
        names = {(p, w) for p, w, _k in controlled}
        for expected in [("row", ".sha256"), ("row", ".status"), ("file", ".status"), ("file", ".direction"),
                         ("pack payload", ".schema"), ("pack payload", ".language")]:
            self.assertIn(expected, names)

    def test_row_positions_fit_the_row_schema(self):
        # the row place of the enumeration: each restrictive value fits the row schema (it is judged, not refused)
        f = SEF_FILE.as_posix()
        judged, _controlled = _s1_cases()
        for place, where, fields, _kind in judged:
            if place != "row":
                continue
            base = {"relative_path": f, "licence": "CC0"} if "path" in fields else {"path": f, "licence": "CC0"}
            self.assertEqual(exports.schema_findings(dict(base, **fields), sefaria.MANIFEST_ROW_SCHEMA), [],
                             (where, fields))

    def test_real_shaped_positions_stay_open(self):
        f = SEF_FILE.as_posix()
        cases = [
            ("file", {"schema": {"heTitle": "אונקלוס בראשית", "enTitle": "Onkelos Genesis", "key": "Onkelos Genesis",
                                 "nodes": [{"heTitle": "פרק", "enTitle": "Chapter", "key": "Chapter"}]}}),
            ("file", {"categories": ["Tanakh", "Targum", "Onkelos"], "sectionNames": ["Chapter", "Verse"]}),
            ("row", {"relative_path": "Tanakh\\Targum\\Onkelos\\Torah\\Onkelos Genesis\\Hebrew\\Sifsei Chachomim "
                                      "Chumash, Metsudah Publications, 2009.json", "path": f}),
            ("row", {"local_path": "C:\\Users\\someone\\Targums\\Onkelos\\onkelos_genesis_synthetic.json"}),
            ("row", {"title": "Onkelos Genesis", "versionTitle": "Synthetic Edition"}),
            ("manifest top level", {"generated": "simulation", "source": "Sefaria export (simulated owner manifest)"}),
            ("pack payload", {"numbering": "Saints.Bible (Greek/Septuagint) verse numbering; anchor = book*10000000 "
                                           "+ chapter*10000 + verse*10"}),
            ("pack manifest", {"schema": "saints-concordance-pack/v4"}),
        ]
        for place, fields in cases:
            with self.subTest(place=place, fields=fields):
                self.assertTrue(_fits(place, fields), (place, fields))
                self.assertEqual(set(_s1_place(place, fields)), {"open"}, (place, fields))

    def test_unread_sections_close(self):
        for case, man in _s2_shapes().items():
            with self.subTest(case=case):
                root = _sef_case(manifest=man)
                one, report, invalid = _sef_dist(root)
                self.assertEqual((one, report), ("local_only", ["local_only"]), case)
                self.assertTrue(invalid, case)
                m = sefaria.read_manifest_rows(root)
                self.assertTrue(m.invalid, case)
        for case, man in _s2_controls().items():
            with self.subTest(control=case):
                root = _sef_case(manifest=man)
                self.assertEqual(_sef_dist(root), ("open", ["open"], []), case)
        # the reason names the sections that are not read
        m = sefaria.read_manifest_rows(_sef_case(manifest=_s2_shapes()["kept then files.excluded"]))
        self.assertTrue(any("'files'" in x and "does not read" in x for x in m.invalid), m.invalid)
        m = sefaria.read_manifest_rows(_sef_case(manifest=_s2_shapes()["files object holding excluded"]))
        self.assertTrue(any("'files.excluded'" in x for x in m.invalid), m.invalid)

    def test_unread_sections_cli(self):
        shapes = _s2_shapes()
        for case in ("kept then files.excluded", "files then entries (NC)"):
            with self.subTest(case=case):
                root = _sef_case(manifest=shapes[case])
                _sef_import_hides(self, root, case)
                out = _tmp("r6_list") / "out"
                code, so, err = _run(["versions", "list", "--targum-dir", root, "--out", out, "--quiet"])
                self.assertEqual(code, 0, err)
                self.assertNotIn("onkelos-genesis", so.casefold(), case)

    def test_status_fields_must_all_say_kept(self):
        f = SEF_FILE.as_posix()
        for case, status in S3_ROWS.items():
            for shape in ("files", "kept"):
                with self.subTest(case=case, shape=shape):
                    root = _sef_case(manifest={shape: [dict({"path": f, "licence": "CC0"}, **status)]})
                    self.assertEqual(_sef_dist(root)[:2], ("local_only", ["local_only"]), (case, shape))
                    self.assertFalse(sefaria._row_kept(dict({"path": f}, **status)), case)
        for case, status in S3_CONTROLS.items():
            with self.subTest(control=case):
                root = _sef_case(manifest={"files": [dict({"path": f, "licence": "CC0"}, **status)]})
                self.assertEqual(_sef_dist(root), ("open", ["open"], []), case)
                self.assertTrue(sefaria._row_kept(status), case)
        self.assertIsNone(sefaria._row_kept({"path": f}))
        _sef_import_hides(self, _sef_case(manifest={"files": [{"path": f, "licence": "CC0", "status": "downloaded",
                                                               "decision": "excluded"}]}), "downloaded + excluded")

    def test_path_fields_hold_paths(self):
        f = SEF_FILE.as_posix()
        values = ["CC BY-NC 4.0", "NC/ND only, see terms", NC_URL, "all rights reserved, do not share.json",
                  "Onkelos/CC BY-NC 4.0.json"]
        for key in sefaria.PATH_KEYS:
            for v in values:
                with self.subTest(key=key, value=v):
                    base = {"relative_path": f} if key == "path" else {"path": f}
                    root = _sef_case(manifest={"files": [dict(base, licence="CC0", **{key: v})]})
                    self.assertEqual(_sef_dist(root)[:2], ("local_only", ["local_only"]), (key, v))
        # a path field holding prose that is no path fails the row schema; a restrictive path ending in '.json' fits
        # it and is judged as free text
        self.assertTrue(exports.schema_findings({"target": "NC/ND only, see terms"}, sefaria.MANIFEST_ROW_SCHEMA))
        self.assertEqual(exports.schema_findings({"output": "all rights reserved, do not share.json"},
                                                 sefaria.MANIFEST_ROW_SCHEMA), [])
        self.assertTrue(sefaria._row_restrictions({"output": "all rights reserved, do not share.json"}))
        for bad in ("x.json\n", "https://example.org/x.json", "a|b.json", ".json", "Onkelos/"):
            self.assertIsNone(sefaria._PATH_RE.fullmatch(bad), bad)
        _sef_import_hides(self, _sef_case(manifest={"files": [{"path": f, "licence": "CC0",
                                                               "relative_path": "CC BY-NC 4.0"}]}), "relative_path")

    def test_file_key_names_are_judged(self):
        restrictive = "Onkelos/CC BY-NC 4.0 synthetic.json"
        plain = "Onkelos/plain synthetic.json"
        for name, closed in ((restrictive, True), (plain, False)):
            for shape in ("name-licence", "files object", "kept object", "bare kept list"):
                with self.subTest(name=name, shape=shape):
                    root = _sef_case()
                    (root / name).write_bytes((root / SEF_FILE).read_bytes())
                    (root / SEF_FILE).unlink()
                    man = {"name-licence": {name: "CC0"}, "files object": {"files": {name: "CC0"}},
                           "kept object": {"kept": {name: "CC0"}},
                           "bare kept list": {"kept": [name], "licence": "CC0"}}[shape]
                    (root / "LICENCE_MANIFEST.json").write_text(json.dumps(man), encoding="utf-8")
                    rep = sefaria.load_report(root)
                    dist = [r.distribution for r in rep.records]
                    self.assertEqual(dist, ["local_only"] if closed else ["open"], (name, shape, rep.invalid_manifests))
        # a bare row that is no path names nothing and fails the path form
        self.assertTrue(sefaria._make_row(0, "kept", True, "Not to be shared").invalid)
        self.assertFalse(sefaria._make_row(0, "kept", True, SEF_FILE.as_posix()).invalid)

    def test_schema_node_strings_are_judged(self):
        for v in ["CC BY-NC 4.0", "Non-commercial use only", "NC/ND only, see terms", NC_URL]:
            for k in ("heTitle", "enTitle", "key"):
                with self.subTest(key=k, value=v):
                    node = dict({"heTitle": "x", "enTitle": "Genesis", "key": "Genesis"}, **{k: v})
                    self.assertTrue(_fits("file", {"schema": node}))
                    root = _sef_case(file_fields={"schema": node})
                    self.assertEqual(_sef_dist(root)[:2], ("local_only", ["local_only"]), (k, v))
                    nested = {"enTitle": "Genesis", "nodes": [node]}
                    self.assertEqual(_sef_dist(_sef_case(file_fields={"schema": nested}))[:2],
                                     ("local_only", ["local_only"]), (k, v, "nested"))
        _sef_import_hides(self, _sef_case(file_fields={"schema": {"heTitle": "CC BY-NC 4.0", "enTitle": "Genesis",
                                                                  "key": "Genesis"}}), "heTitle")

    def test_long_base64_shaped_pack_text_is_judged(self):
        g = "CCBYNC40NonCommercialUseOnlyNotForRedistributionAllRightsReserved2024"
        self.assertTrue(exports.explicit_restriction(g))
        for place, fields in (("pack payload", {"changes": g}), ("pack payload", {"numbering": g}),
                              ("pack manifest", {"changes": g})):
            with self.subTest(place=place, fields=fields):
                self.assertTrue(_fits(place, fields))
                self.assertEqual(_place(place, fields), ["local_only"], (place, fields))
        # below a key ending in 'postings' (outside the known schemas) a base64 string is still data for the walker
        self.assertTrue(P._data_string("AAAA1+/=", postings=True))
        self.assertFalse(P._data_string(g + "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA0"))

    def test_round6_free_text_phrases(self):
        for t in R6_PHRASES:
            with self.subTest(phrase=t):
                self.assertTrue(exports.explicit_restriction(t), t)
                self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        for t in R6_PHRASE_CONTROLS:
            with self.subTest(control=t):
                self.assertIsNone(exports.explicit_restriction(t), t)
        for t in ("Licensed, not sold.", "Keep private", "Saints numbering (staff copy)"):
            for place, fields in (("file", {"versionNotes": t}), ("manifest top level", {"note": t}),
                                  ("pack payload", {"changes": t}), ("pack payload", {"numbering": t})):
                with self.subTest(phrase=t, place=place):
                    self.assertTrue(_closed(_place(place, fields)), (t, place))
        for t in R6_PHRASE_CONTROLS[:2]:
            with self.subTest(control=t):
                self.assertEqual(set(_place("file", {"versionNotes": t})), {"open"}, t)

    def test_html_licence_markup(self):
        for case, note in R6_HTML.items():
            with self.subTest(case=case):
                self.assertTrue(sefaria._raw_html_restrictions(note), case)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": note}))[:2],
                                 ("local_only", ["local_only"]), case)
        for case, note in R6_HTML_CONTROLS.items():
            with self.subTest(control=case):
                self.assertEqual(sefaria._raw_html_restrictions(note), [], case)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": note})), ("open", ["open"], []), case)

    def test_pack_manifest_schema_identifier(self):
        # an identifier stating access, the layer's decision or an unsettled status closes every stream; a space is
        # outside the identifier form
        for v in ("private", "internal", "draft", "local-only", "tier5", "pack/private-v1", "cc-by-nc-4.0",
                  "saints-concordance-pack/v3 draft"):
            with self.subTest(value=v):
                self.assertTrue(exports.identifier_restriction(v) or " " in v, v)
                self.assertTrue(P._schema_problem(dict(PACK_SCHEMA, schema=v), P.MANIFEST_SCHEMA, "manifest.json"))
                self.assertEqual(_place("pack manifest", {"schema": v}), ["local_only"], v)
                for lang in ("hebrew", "latin"):
                    d = _pack(_tmp("r6_ident") / "m", greek_marked=False, manifest=dict(PACK_SCHEMA, schema=v))
                    self.assertEqual(P.ConcordancePack(d, open_only=False).lang(lang).distribution, "local_only")
        # other identifiers name a format: the committed one, later versions, and another format's ('x', as in
        # tests/test_trilingual_foundation.py, whose counts verify_against_manifest still reports)
        for v in ("saints-concordance-pack/v3", "saints-concordance-pack/v4", "saints-concordance-pack/v3.1", "x",
                  "licence-manifest/v1"):
            with self.subTest(control=v):
                self.assertIsNone(exports.identifier_restriction(v), v)
                self.assertEqual(_place("pack manifest", {"schema": v}), ["open"], v)

    def test_deep_text_is_unreadable_not_a_recursion_error(self):
        root = _sef_case()
        p = root / SEF_FILE
        j = json.loads(p.read_text(encoding="utf-8"))
        for depth in (300, 400, 3000):
            with self.subTest(depth=depth):
                text = json.dumps(j, ensure_ascii=False).replace(
                    '"text": [["', '"text": ' + "[" * (depth - 2) + '[["', 1).rstrip("}") + "]" * (depth - 2) + "}"
                p.write_text(text, encoding="utf-8")
                if depth < 900:
                    self.assertEqual(json.loads(text)["license"], "CC0")      # valid JSON, only deep
                if depth == 300:
                    sefaria.load_file(p)                          # read as before (no Studio verse keyed so deep)
                    continue
                with self.assertRaises(ValueError) as cm:
                    sefaria.load_file(p)
                self.assertIn("nested too deeply", str(cm.exception))
                rep = sefaria.load_report(root)
                self.assertEqual(rep.records, [])
                self.assertEqual(len(rep.load_errors), 1)


#: Rows inside a row, a list inside a row, a row list inside a licence object (verifier round 6, problem 1): no
#: reader reads them, so the manifest is invalid and every file below it is local-only (review round 7, C1).
def _r7_nested():
    f = SEF_FILE.as_posix()
    other = "Onkelos/absent_other.json"
    nc = {"path": f, "licence": "CC BY-NC 4.0"}
    return {
        "row holding rows": {"files": [{"path": other, "licence": "CC0", "rows": [nc]}]},
        "row holding excluded": {"files": [{"path": other, "licence": "CC0", "excluded": [{"path": f}]}]},
        "list row holding files": [{"path": other, "licence": "CC0", "files": [nc]}],
        "kept row holding excluded": {"kept": [{"path": other, "licence": "CC0", "excluded": [{"path": f}]}]},
        "excluded row holding rows": {"files": [{"path": other, "licence": "CC0"}],
                                      "excluded": [{"path": other, "rows": [nc]}]},
        "name-licence row holding rows": {other: {"licence": "CC0", "rows": [nc]}},
        "files object row holding rows": {"files": {other: {"licence": "CC0", "rows": [nc]}}},
        "licence object holding rows": {"files": [{"path": other, "licence": {"name": "CC0", "files": [nc]}}]},
        "row holding an object with a title and versionTitle": {"files": [{"path": other, "licence": "CC0", "also": {
            "title": "Synthetic Title", "versionTitle": "Synthetic Version", "licence": "CC BY-NC 4.0"}}]},
        "row holding an excluded path without '.json'": {"files": [{"path": other, "licence": "CC0",
                                                                    "excluded": [f[:-len(".json")]]}]},
        "row holding an escaped path": {"files": [{"path": other, "licence": "CC0",
                                                   "also": [f.replace("_", "%5F") + "\u200b"]}]},
    }


#: Objects and lists in a row that cannot name a file of their own: the row's judge reads them (restriction only, for
#: the row's own file), and the manifest stays valid (review round 7, C1 scope).
R7_ROW_SCOPE = {
    "source {url, license: NC}": {"source": {"url": "https://example.org/x", "license": "CC BY-NC 4.0"}},
    "allowedUses ['research']": {"allowedUses": ["research"], "licence": "CC BY-NC 4.0"},
    "licence object {name: NC, url}": {"licence": {"name": "CC BY-NC 4.0", "url": "https://example.org/x"}},
    "counts {kept: 1}": {"counts": {"kept": 1}, "licence": "CC BY-NC 4.0"},
}


#: A link stated as the licence that is no allow-listed open licence URL (verifier round 6, problem 2; C2), and
#: statements of an open licence by link or label.
R7_STATED_LINKS = ["Licence: https://example.org/our-terms", "License: http://example.org/our-terms",
                   "License = www.example.org/our-terms", "rights = //example.org/our-terms",
                   "Licence: example.org/our-terms", "The licence is https://example.org/our-terms",
                   "Licensed under https://example.org/our-terms", "License - example.org/our-terms"]
R7_STATED_LINK_CONTROLS = ["License: %s" % CC0_URL, "Licensed under %s" % BY_URL,
                           "Licence: creativecommons.org/publicdomain/zero/1.0/", "Licence: CC0",
                           "license:gpl-3.0", "Licensed under CC0. See https://www.sefaria.org/about"]
#: versionNotes HTML naming a licence by every target of a tag, by link text, title or aria-label (verifier round 6,
#: problems 2-4), and controls.
R7_HTML = {
    "tag: CC0 content, custom href": '<a rel="license" content="CC0" href="https://example.org/our-terms">x</a>',
    "tag: CC0 href, custom resource": '<a rel="license" href="%s" resource="https://example.org/our-terms">CC0</a>'
                                      % CC0_URL,
    "link text License info": '<a href="https://example.org/our-terms">License info</a>',
    "link text Licensing terms": '<a href="https://example.org/our-terms">Licensing terms</a>',
    "link text Reuse policy": '<a href="https://example.org/our-terms">Reuse policy</a>',
    "link text Lizenz": '<a href="https://example.org/our-terms">Lizenz</a>',
    "title License": '<a href="https://example.org/our-terms" title="License">here</a>',
    "aria-label Licence": "<a aria-label='Licence' href='https://example.org/our-terms'>here</a>",
    "stated link with a scheme": "<p>License: https://example.org/our-terms</p>",
}
R7_HTML_CONTROLS = {
    "tag: CC0 href and resource": '<a rel="license" href="%s" resource="%s">CC0</a>' % (CC0_URL, CC0_URL),
    "title License to the CC BY deed": '<a href="%s" title="License">CC BY 4.0</a>' % BY_URL,
    "stated CC0 deed": "<p>License: %s</p>" % CC0_URL,
    "a plain link": '<a href="https://example.org/about">About this edition</a>',
}
#: Round-7 free-text phrasings (verifier round 6, problem 4b): each states a restriction or an unsettled status.
R7_PHRASES = ["Licence unknown", "Rights status pending", "Licence TBD", "Licence to be confirmed", "Rights unclear",
              "Unknown licence", "Used with kind consent of the publisher", "By arrangement with Synthetic Publications",
              "Use requires written consent", "Licensed exclusively to Saints.Bible", "Usage limited to the team",
              "Only Saints.Bible may publish this", "Permitted for viewing in class", "Staff edition",
              "Internal draft", "Personal study edition", "No reposting", "Rights holder: Synthetic Publications",
              "secret", "researchonly", "allrightsreserved", "This text is owned by Synthetic Publications.",
              "Subject to the terms of the license agreement with the publisher"]
#: Prose the round-6 rules closed and round 7 leaves open (verifier round 6, problem 11: notes of real-shaped Public
#: Domain files), and other plain prose.
R7_PHRASE_CONTROLS = ["Ask the editors for corrections.", "This edition requires the license notice to be kept.",
                      "Public domain. Redistribution requires a license notice only for the cover image.",
                      "Licensed under CC BY-SA 3.0; reuse is subject to the terms of that license.",
                      "Text: Public Domain. Subject to the conditions of the CC0 waiver.",
                      "Digitized for Sefaria only from a public domain print edition.",
                      "The manuscript is owned by the British Library. Digitized by Sefaria.",
                      "Licence confirmed by the publisher.", "The Secret of the Psalms",
                      "Edition prepared with the help of volunteers."]
#: Format identifiers and licence-map keys stating access or an unreleased state (verifier round 6, problem 4c-d).
R7_IDENTIFIERS = ["saints-concordance-pack/v3-researchonly", "saints-concordance-pack/v3-allrightsreserved",
                  "saints-concordance-pack/v3-staff", "saints-concordance-pack/v3-secret",
                  "saints-concordance-pack/v3-personal", "saints-concordance-pack/v3-unreleased",
                  "saints-concordance-pack/v3-beta", "grc-private", "grc-staff", "heb-embargoed.json.gz"]


class ConsumedNodeAndStatedLinkTests(unittest.TestCase):
    """Review round 7 (verifier round 6): (C1) every node of a licence manifest is read -- a row inside a row, a list
    inside a row or a section nobody reads makes the manifest invalid, with a reason naming the file, the JSON path,
    the rule and the owner's remedy; a pack manifest's ``files`` is exact and its licence-map keys and ``schema``
    words are controlled; (C2) a link stated as the licence (prose, link text, title / aria-label, every target of a
    licence tag), with or without a scheme, is open only as an allow-listed open licence URL; more phrasings and
    identifier words close; closures name their remedy (S5); rows the matcher cannot tie to a file but that name it
    another way restrict it; a pack file of another language is left out, never a traceback.  The six real shapes
    of a manifest stay open."""

    def test_nested_rows_close_the_manifest(self):
        for case, man in _r7_nested().items():
            with self.subTest(case=case):
                root = _sef_case(manifest=man)
                self.assertEqual(_sef_dist(root)[:2], ("local_only", ["local_only"]), case)
                self.assertTrue(sefaria.read_manifest_rows(root).invalid, case)
        f = SEF_FILE.as_posix()
        controls = dict(_s2_controls(), **{"licence object with the CC0 deed": {
            "files": [{"path": f, "licence": {"name": "CC0", "url": CC0_URL}}]}})
        self.assertEqual(len(controls), 6)
        for case, man in controls.items():
            with self.subTest(control=case):
                self.assertEqual(_sef_dist(_sef_case(manifest=man)), ("open", ["open"], []), case)
        # the reason names the file, the JSON path, the rule and the remedy
        text = " ".join(sefaria.read_manifest_rows(_sef_case(manifest=_r7_nested()["row holding rows"])).invalid)
        for part in ("LICENCE_MANIFEST.json", "does not read", "files[0].rows", "rule:", "_read_manifest_rows",
                     "local_only"):
            self.assertIn(part, text)
        _sef_import_hides(self, _sef_case(manifest=_r7_nested()["row holding rows"]), "row holding rows")
        # an object or list in a row that cannot name another file is read by the row's judge: row scope only
        for case, fields in R7_ROW_SCOPE.items():
            with self.subTest(row_scope=case):
                man = {"files": [dict({"path": f, "licence": "CC0"}, **fields)]}
                self.assertEqual(_sef_dist(_sef_case(manifest=man)), ("local_only", ["local_only"], []), case)

    def test_stated_licence_links(self):
        for t in R7_STATED_LINKS:
            with self.subTest(text=t):
                self.assertTrue(exports.stated_licence_link(t), t)
                self.assertTrue(exports.explicit_restriction(t), t)
                self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        for t in R7_STATED_LINK_CONTROLS:
            with self.subTest(control=t):
                self.assertIsNone(exports.stated_licence_link(t), t)
                self.assertNotEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        for t in R7_STATED_LINKS[:2]:
            for place, fields in (("file", {"versionNotes": t}), ("manifest top level", {"note": t}),
                                  ("pack payload", {"changes": t})):
                with self.subTest(text=t, place=place):
                    self.assertTrue(_closed(_place(place, fields)), (t, place))
        self.assertEqual(set(_place("file", {"versionNotes": "License: %s" % CC0_URL})), {"open"})

    def test_html_licence_links(self):
        for case, note in R7_HTML.items():
            with self.subTest(case=case):
                self.assertTrue(sefaria._raw_html_restrictions(note), case)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": note}))[:2],
                                 ("local_only", ["local_only"]), case)
        for case, note in R7_HTML_CONTROLS.items():
            with self.subTest(control=case):
                self.assertEqual(sefaria._raw_html_restrictions(note), [], case)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": note})), ("open", ["open"], []), case)

    def test_round7_phrases_and_identifiers(self):
        for t in R7_PHRASES:
            with self.subTest(phrase=t):
                self.assertTrue(exports.explicit_restriction(t), t)
                self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        for t in R7_PHRASE_CONTROLS:
            with self.subTest(control=t):
                self.assertIsNone(exports.explicit_restriction(t), t)
        for t in ("Licence unknown", "Rights status pending"):
            for place, fields in (("file", {"versionNotes": t}), ("manifest top level", {"note": t}),
                                  ("pack payload", {"changes": t})):
                with self.subTest(phrase=t, place=place):
                    self.assertTrue(_closed(_place(place, fields)), (t, place))
        for v in R7_IDENTIFIERS:
            with self.subTest(identifier=v):
                self.assertTrue(exports.identifier_restriction(v), v)
        for v in ("saints-concordance-pack/v3", "saints-concordance-pack/v4", "x", "licence-manifest/v1", "grc",
                  "greek", GRC, "./saints-concordance-heb-lex.json.gz", "saints-concordance-hub-occurrences.csv"):
            with self.subTest(identifier_control=v):
                self.assertIsNone(exports.identifier_restriction(v), v)

    def test_pack_manifest_files_keys_and_schema_words(self):
        for fields in ({"files": dict(P.PACK_LAYOUT, grc="saints-concordance-grc-private.json.gz")},
                       {"files": dict(P.PACK_LAYOUT, hubs="saints-concordance-hubs-staff.json.gz")},
                       {"files": {"grc": "saints-concordance-heb.json.gz"}},
                       {"licences": {"grc-private": "CC BY 4.0"}}, {"licenses": {"heb-embargoed.json.gz": "CC BY 4.0"}},
                       {"schema": "saints-concordance-pack/v3-nonfree"}, {"schema": "saints-concordance-pack/v3-paid"}):
            with self.subTest(fields=fields):
                self.assertEqual(_place("pack manifest", fields), ["local_only"], fields)
        for fields in ({"files": dict(P.PACK_LAYOUT)}, {"licences": {GRC: "CC BY 4.0", "grc": "CC BY 4.0"}},
                       {"schema": "saints-concordance-pack/v3.1"}):
            with self.subTest(control=fields):
                self.assertEqual(_place("pack manifest", fields), ["open"], fields)
        problem = P._schema_problem(dict(PACK_SCHEMA, licences={"grc-private": "CC BY 4.0"}), P.MANIFEST_SCHEMA,
                                    "manifest.json")
        for part in ('licences."grc-private"', "'private'", "rule:", "MANIFEST_SCHEMA in studio/trilingual/pack.py",
                     "local_only"):
            self.assertIn(part, problem)

    def test_closures_name_their_remedy(self):
        f = SEF_FILE.as_posix()
        self.assertIn("MANIFEST_SCHEMA in studio/trilingual/pack.py",
                      P._schema_problem(dict(PACK_SCHEMA, extra=1), P.MANIFEST_SCHEMA, "manifest.json"))
        self.assertIn("PAYLOAD_SCHEMA in studio/trilingual/pack.py",
                      P._schema_problem({"schema": P.SCHEMA, "extra": 1}, P.PAYLOAD_SCHEMA, GRC))
        d = _pack(_tmp("r7_remedy") / "p", greek_marked=False, manifest=dict(PACK_SCHEMA, extra=1))
        details = P.ConcordancePack(d, open_only=False).lang("greek").rights["details"]
        self.assertTrue(any("MANIFEST_SCHEMA" in x["detail"] for x in details), details)
        m = sefaria.read_manifest_rows(_sef_case(manifest={"files": [{"path": f, "licence": "CC0"}], "total": 1}))
        self.assertTrue(any("MANIFEST_TOP_SCHEMA in studio/trilingual/versions/sefaria.py" in x for x in m.invalid))
        rec = sefaria.load_file(_sef_case(manifest={"files": [{"path": f, "licence": "CC0", "notes": "x"}]}) / SEF_FILE)
        self.assertEqual(rec.distribution, "local_only")
        self.assertIn("MANIFEST_ROW_SCHEMA", json.dumps(rec.licence_decision))
        rec = sefaria.load_file(_sef_case(file_fields={"extraField": "x"}) / SEF_FILE)
        self.assertEqual(rec.distribution, "local_only")
        self.assertIn("VERSION_FILE_SCHEMA", json.dumps(rec.licence_decision))

    def test_status_rows_of_a_name_licence_manifest(self):
        f = SEF_FILE.as_posix()
        root = _sef_case(manifest={f: {"licence": "CC0", "status": "kept", "decision": "excluded"}})
        self.assertEqual(sefaria.read_manifest_rows(root).invalid, [])
        rec = sefaria.load_file(root / SEF_FILE)
        self.assertEqual(rec.distribution, "local_only")
        self.assertEqual([d["code"] for d in rec.licence_decision["local_only_details"]], [R.RIGHTS_LEFT_OUT])
        root = _sef_case(manifest={f: {"licence": "CC0", "status": "kept"}})
        self.assertEqual(_sef_dist(root), ("open", ["open"], []))

    def test_rows_naming_the_file_another_way_restrict_it(self):
        f = SEF_FILE.as_posix()
        ok = {"path": f, "licence": "CC0"}
        tv = {"title": "Onkelos Genesis", "versionTitle": "Synthetic Edition"}
        cases = {
            "same edition NC at another path": {"files": [ok, dict(tv, path="Other/absent.json",
                                                                    licence="CC BY-NC 4.0")]},
            "same edition excluded at another path": {"kept": [ok], "excluded": [dict(tv, path="Other/absent.json")]},
            "excluded title string": {"kept": [ok], "excluded": ["Onkelos Genesis (Synthetic Edition)"]},
            "excluded path with escapes": {"kept": [ok], "excluded": ["Onkelos/onkelos%5Fgenesis%5Fsynthetic.json"]},
            "excluded path with a zero-width space": {"kept": [ok],
                                                      "excluded": ["Onkelos/onkelos_genesis_synthetic.json​"]},
        }
        for case, man in cases.items():
            with self.subTest(case=case):
                self.assertEqual(_sef_dist(_sef_case(manifest=man))[:2], ("local_only", ["local_only"]), case)
        controls = {
            "another edition at another path": {"files": [ok, {"title": "Onkelos Exodus", "versionTitle": "Synthetic "
                                                               "Edition", "path": "Other/absent.json",
                                                               "licence": "CC BY-NC 4.0"}]},
            "excluded string naming another edition": {"kept": [ok], "excluded": ["Onkelos Exodus (Synthetic Edition)"]},
            "excluded row of another sha256": {"kept": [ok], "excluded": [{"sha256": "0" * 64}]},
        }
        for case, man in controls.items():
            with self.subTest(control=case):
                self.assertEqual(_sef_dist(_sef_case(manifest=man)), ("open", ["open"], []), case)

    def test_pack_file_of_another_language_is_left_out(self):
        d = _pack(_tmp("r7_lang") / "p", greek_marked=True)
        _rewrite_payload(d, "grc", language="heb")
        g = P.ConcordancePack(d, open_only=False).lang("greek")
        self.assertEqual((g.distribution, g.reason), ("local_only", P.PACK_EXCLUDED))
        self.assertTrue(any("names the language" in x["detail"] for x in g.rights["details"]), g.rights)
        self.assertEqual(P.ConcordancePack(d, open_only=False).lang("hebrew").distribution, "open")
        _compare_open(self, d, "grc file naming Hebrew")


#: Review round 8 (verifier round 7, D1): objects in a row naming ANOTHER file that name the synthetic file the way
#: the manifest reader ties a top-level row to a file -- by its sha256, or by its title and version (any of the
#: reader's title and version keys, 'version' included) -- and state its NC licence or its exclusion.
def _r8_identifications(sha: str):
    nc = "CC BY-NC 4.0"
    return {
        "sha256 only": {"sha256": sha, "licence": nc},
        "title + version": {"title": "Onkelos Genesis", "version": "Synthetic Edition", "licence": nc},
        "book_title + version": {"book_title": "Onkelos Genesis", "version": "Synthetic Edition", "licence": nc},
        "sha256 + status excluded": {"sha256": sha, "status": "excluded"},
    }


def _r8_placements(obj):
    """Four places for ``obj`` below a row naming another (absent) file, beside or without the target's own row."""
    f = SEF_FILE.as_posix()
    other = "Onkelos/absent_other.json"
    ok = {"path": f, "licence": "CC0"}
    return {
        "files[1].also": {"files": [ok, {"path": other, "licence": "CC0", "also": obj}]},
        "files[1].also[0]": {"files": [ok, {"path": other, "licence": "CC0", "also": [obj]}]},
        "excluded[0].also": {"kept": [ok], "excluded": [{"path": other, "also": obj}]},
        "unlisted target, files[0].also": {"files": [{"path": other, "licence": "CC0", "also": obj}]},
    }


def _r8_row_scalars(sha: str):
    """Review round 8 (D2): scalar fields of a row naming another file that speak of the synthetic file."""
    f = SEF_FILE.as_posix()
    stem = f[:-len(".json")]
    other = "Onkelos/absent_other.json"
    ok = {"path": f, "licence": "CC0"}
    return {
        "key <target>.json: NC": {"files": [ok, {"path": other, "licence": "CC0", f: "CC BY-NC 4.0"}]},
        "key <target>.json: excluded": {"files": [ok, {"path": other, "licence": "CC0", f: "excluded"}]},
        "excluded: <target stem>": {"files": [ok, {"path": other, "licence": "CC0", "excluded": stem}]},
        "excluded: <target>.json": {"files": [ok, {"path": other, "licence": "CC0", "excluded": f}]},
        "excluded_sha256: <target digest>": {"files": [ok, {"path": other, "licence": "CC0", "excluded_sha256": sha}]},
        "nc_applies_to: <target stem>": {"files": [ok, {"path": other, "licence": "CC0", "nc_applies_to": stem}]},
        "kept list, excluded: <target stem>": {"kept": [ok, {"path": other, "licence": "CC0", "excluded": stem}]},
        "files object, excluded: <target stem>": {"files": {f: "CC0", other: {"licence": "CC0", "excluded": stem}}},
    }


#: Review round 8 (D3): a link stated as the licence in the ways prose, Markdown, JSON, YAML and HTML attributes
#: state it; each closes (``exports.stated_licence_link``).
R8_STATED_LINKS = [
    "Licence URL: https://example.org/our-terms", "License link: https://example.org/our-terms",
    "Licence terms: https://example.org/our-terms", "Licensing information: https://example.org/our-terms",
    "License https://example.org/our-terms", "Licence\nhttps://example.org/our-terms",
    "Licence: [Our terms](https://example.org/our-terms)", "Licence: our terms at https://example.org/our-terms",
    "Licence: available at https://example.org/our-terms", "The licence for this text is https://example.org/our-terms",
    "This text is licensed under the terms at https://example.org/our-terms",
    "Licence: \u201chttps://example.org/our-terms\u201d", "Licence: 'https://example.org/our-terms'",
    'Licence: "https://example.org/our-terms"', "Licence: {https://example.org/our-terms}",
    "License (https://example.org/our-terms)", "Licence \u2192 https://example.org/our-terms",
    "Licence\uff1ahttps://example.org/our-terms", "Licence: https://example.org", "Licence: example.org",
    '{"license": "https://example.org/our-terms"}', 'license="https://example.org/our-terms"',
    "license: 'https://example.org/our-terms'", "@license https://example.org/our-terms",
    "License:\thttps://example.org/our-terms", "LICENSE\n=======\nhttps://example.org/our-terms",
    '"licenseUrl": "https://example.org/our-terms"', "dc:rights <https://example.org/our-terms>"]
#: versionNotes HTML stating a link as the licence: the link's text and target are read as 'text (target)'.
R8_HTML_STATED = [
    'License: <a href="https://example.org/our-terms">our terms</a>',
    'Licence: <a href="https://example.org/our-terms">click here</a>',
    'Licensed under <a href="https://example.org/our-terms">these terms</a>.',
    'The licence is <a href="https://example.org/our-terms">here</a>.',
    'License: <a href="https://example.org/our-terms">CC BY 4.0</a>',
    '<b>License</b>: <a href="https://example.org/our-terms">Saints terms</a>',
    '<script type="application/ld+json">{"license": "https://example.org/our-terms"}</script>',
    "dc:rights <https://example.org/our-terms>", "License: <https://example.org/our-terms>"]
R8_STATED_CONTROLS = ["License: %s" % CC0_URL, "Licence: %s" % BY_URL, "Licensed under %s" % BY_URL,
                      "Licensed under CC0. See https://www.sefaria.org/about", '{"license": "%s"}' % CC0_URL]
R8_HTML_CONTROLS = ['License: <a href="%s">CC0</a>' % CC0_URL, 'License: <a href="%s">CC BY 4.0</a>' % BY_URL,
                    "<p>Licensed under CC0. See <a href=\"https://www.sefaria.org/about\">about</a>.</p>"]
#: Review round 8 (D5): 'requires the ...' phrasings that state a condition of their own close again (only the licence
#: notice, text, statement or attribution, or a licence 'to be kept / included / retained' is exempt).
R8_PHRASES = ["Use requires the licence.", "Requires the license.", "Requires the license fee to be paid.",
              "Requires the licence agreement.", "Requires the subscription."]
R8_PHRASE_CONTROLS = ["This edition requires the license notice to be kept.", "Reuse requires the licence text.",
                      "Requires the licence to be included with copies.",
                      "Sefaria export; texts free for personal and commercial use per row licence",
                      "Permitted for study or any purpose."]


class ManifestIdentityAndLinkTests(unittest.TestCase):
    """Review round 8 (verifier round 7): (D1) an object in a row that names another file by the reader's own
    identification (sha256, title + version) is no row scope: the manifest is invalid; (D2) a row's scalar under a key
    naming a file or a section ('excluded', '<file>.json'), or a digest or name of another file of the folder in a row
    about a different file, makes the manifest invalid; (D3) a link stated as the licence in any ordinary way (prose,
    Markdown, quotes, JSON / YAML keys, HTML links written as 'text (target)', '<link>') closes unless it is an
    allow-listed open licence URL; (D4) the stated-link and HTML link checks take linear time; (D5) 'requires the
    ...' phrasings close again, a closure on free text names the words that closed it, the pack's licence-map keys
    are exact, and findings print on a cp1252 console."""

    def _sha(self) -> str:
        return hashlib.sha256((_sef_case() / SEF_FILE).read_bytes()).hexdigest()

    def test_nested_identifications_close(self):
        sha = self._sha()
        for name, obj in _r8_identifications(sha).items():
            for where, man in _r8_placements(obj).items():
                with self.subTest(identification=name, place=where):
                    root = _sef_case(manifest=man)
                    one, rep, _inv = _sef_dist(root)
                    self.assertTrue(_closed([one] + rep), (name, where))
                    self.assertTrue(sefaria.read_manifest_rows(root).invalid, (name, where))
        _sef_import_hides(self, _sef_case(manifest=_r8_placements(_r8_identifications(sha)["sha256 only"])[
            "files[1].also"]), "sha256 only")
        # the same objects as top-level rows: the reader ties them to the file
        for name, obj in _r8_identifications(sha).items():
            with self.subTest(top_level=name):
                man = {"files": [{"path": SEF_FILE.as_posix(), "licence": "CC0"}, obj]}
                self.assertTrue(_closed(list(_sef_dist(_sef_case(manifest=man))[:1])), name)

    def test_row_scalars_naming_a_file_close(self):
        sha = self._sha()
        for case, man in _r8_row_scalars(sha).items():
            with self.subTest(case=case):
                root = _sef_case(manifest=man)
                one, rep, _inv = _sef_dist(root)
                self.assertTrue(_closed([one] + rep), case)
        self.assertEqual(_sef_dist(_sef_case(manifest={"files": [{"path": SEF_FILE.as_posix(), "licence": "CC0"}]})),
                         ("open", ["open"], []))
        # a status scalar stays row status ('kept': true, 'include'); a row's own digest is its identification
        f = SEF_FILE.as_posix()
        for case, man in {"kept: true": {"files": [{"path": f, "licence": "CC0", "kept": True}]},
                          "own sha256": {"files": [{"path": f, "licence": "CC0", "sha256": sha}]}}.items():
            with self.subTest(control=case):
                self.assertEqual(_sef_dist(_sef_case(manifest=man)), ("open", ["open"], []), case)
        # the reasons name the row, the field, the value and the remedy
        text = " ".join(sefaria.read_manifest_rows(_sef_case(manifest=_r8_row_scalars(sha)[
            "excluded_sha256: <target digest>"])).invalid)
        for part in ("excluded_sha256", sha, "_read_manifest_rows", "local_only"):
            self.assertIn(part, text)
        rec = sefaria.load_file(_sef_case(manifest=_r8_row_scalars(sha)["nc_applies_to: <target stem>"]) / SEF_FILE)
        detail = " ".join(d["detail"] for d in rec.licence_decision["local_only_details"])
        for part in ("nc_applies_to", "names", "_read_manifest_rows"):
            self.assertIn(part, detail)

    def test_matched_row_naming_another_file_by_title(self):
        """A row matched to one file by its path whose title + versionTitle are another file's restricts that other
        file too (restriction only); a row pinning the matched file's sha256 does not."""
        f = SEF_FILE.as_posix()
        other = "Onkelos/onkelos_exodus_synthetic.json"

        def tree(rows):
            root = _sef_case(manifest={"files": rows})
            j = json.loads((root / SEF_FILE).read_text(encoding="utf-8"))
            j.update(title="Onkelos Exodus")
            (root / other).write_text(json.dumps(j), encoding="utf-8")
            return root
        tv = {"title": "Onkelos Genesis", "versionTitle": "Synthetic Edition"}
        for case, row in {"NC": dict(tv, path=other, licence="CC BY-NC 4.0"),
                          "excluded": dict(tv, path=other, licence="CC0", status="excluded")}.items():
            with self.subTest(case=case):
                root = tree([{"path": f, "licence": "CC0"}, row])
                self.assertEqual(sefaria.load_file(root / SEF_FILE).distribution, "local_only", case)
        root = tree([{"path": f, "licence": "CC0"}, {"path": other, "licence": "CC0"}])
        self.assertEqual(sefaria.load_file(root / SEF_FILE).distribution, "open")
        root = tree([{"path": f, "licence": "CC0"}])
        sha_other = hashlib.sha256((root / other).read_bytes()).hexdigest()
        root = tree([{"path": f, "licence": "CC0"}, dict(tv, path=other, licence="CC BY-NC 4.0", sha256=sha_other)])
        self.assertEqual(sefaria.load_file(root / SEF_FILE).distribution, "open")

    def test_seeded_fuzz_of_nested_statements(self):
        import random
        rnd = random.Random(8)
        f = SEF_FILE.as_posix()
        sha = self._sha()
        ids = [{"path": f}, {"path": f[:-len(".json")]}] + [{k: sha} for k in sorted(sefaria._SHA_KEYS)] + [
            {tk: "Onkelos Genesis", vk: "Synthetic Edition"} for tk in sorted(sefaria._TITLE_KEYS)
            for vk in ("versionTitle", "version_title", "version")]
        says = [{"licence": "CC BY-NC 4.0"}, {"status": "excluded"}, {"license": "CC BY-ND 4.0"}]
        keys = ["also", "see", "related", "parts", "extra", "details", "sub", "x", "meta", "info", "children", "data"]
        for i in range(24):
            node = dict(rnd.choice(ids), **rnd.choice(says))
            for _ in range(rnd.randint(0, 2)):
                node = rnd.choice([[node], {rnd.choice(keys): node}])
            man = {"files": [{"path": f, "licence": "CC0"},
                             {"path": "Onkelos/absent_other.json", "licence": "CC0", rnd.choice(keys): node}]}
            with self.subTest(case=i, manifest=man):
                one, rep, _inv = _sef_dist(_sef_case(manifest=man))
                self.assertTrue(_closed([one] + rep), man)

    def test_stated_links_close(self):
        for t in R8_STATED_LINKS:
            with self.subTest(text=t):
                self.assertTrue(exports.stated_licence_link(t) or sefaria._raw_html_restrictions(t), t)
                self.assertTrue(_closed(_place("file", {"versionNotes": t})), t)
        for t in R8_STATED_LINKS[:3] + ['{"license": "https://example.org/our-terms"}']:
            with self.subTest(text=t):
                self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
                for place, fields in (("manifest top level", {"note": t}), ("pack payload", {"changes": t})):
                    self.assertTrue(_closed(_place(place, fields)), (t, place))
        for note in R8_HTML_STATED:
            with self.subTest(html=note):
                self.assertTrue(sefaria._raw_html_restrictions(note), note)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": note}))[:2],
                                 ("local_only", ["local_only"]), note)
        _sef_import_hides(self, _sef_case(file_fields={"versionNotes": R8_HTML_STATED[0]}), "HTML stated link")
        for t in R8_STATED_CONTROLS:
            with self.subTest(control=t):
                self.assertIsNone(exports.stated_licence_link(t), t)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": t})), ("open", ["open"], []), t)
        for note in R8_HTML_CONTROLS:
            with self.subTest(html_control=note):
                self.assertEqual(sefaria._raw_html_restrictions(note), [], note)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": note})), ("open", ["open"], []),
                                 note)

    def test_judging_takes_linear_time(self):
        import time
        n = 200000
        plain = {"a long word after 'licence is'": "licence is " + "a" * n,
                 "'a-' after 'licence is'": "licence is " + "a-" * (n // 2),
                 "many licence words": "licence is " * (n // 11), "many 'licence:'": "licence: " * (n // 9),
                 "many 'license='": "license=" * (n // 8),
                 "licence words and links": ("licence " * 9 + "example.org ") * (n // 84),
                 "a link of '=//'": "licence =" + "//=" * (n // 3)}
        html = {"unclosed links naming the licence": "<a href=x>License " * (n // 18),
                "a long tag of repeated rel=": "<x rel=" + "rel=" * (n // 4), "'a.' repeated": "a." * (n // 2),
                "unclosed autolinks": "<https://" * (n // 9), "unclosed quoted titles": '<a title="' * (n // 10)}
        for case, t in plain.items():
            with self.subTest(case=case):
                start = time.perf_counter()
                exports.stated_licence_link(t)
                self.assertLess(time.perf_counter() - start, 1.0, case)
        for case, t in html.items():
            with self.subTest(html=case):
                start = time.perf_counter()
                for rx in (sefaria._LINK_ELEMENT, sefaria._HTML_TAG, sefaria._URL_IN_TEXT, sefaria._LINK_OPEN_TAG):
                    for m in rx.finditer(t):
                        pass
                exports.stated_licence_link(sefaria._TAG.sub(" ", sefaria._AUTOLINK.sub(" ", t)))
                self.assertLess(time.perf_counter() - start, 1.0, case)
                # the whole HTML judgement, which also runs the earlier free-text rules: linear, never minutes
                start = time.perf_counter()
                sefaria._raw_html_restrictions(t)
                self.assertLess(time.perf_counter() - start, 20.0, case)

    def test_requires_phrases_and_free_for_every_use(self):
        for t in R8_PHRASES:
            with self.subTest(phrase=t):
                self.assertTrue(exports.explicit_restriction(t), t)
                self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        for t in R8_PHRASE_CONTROLS:
            with self.subTest(control=t):
                self.assertIsNone(exports.explicit_restriction(t), t)
        self.assertTrue(exports.explicit_restriction("Free for personal use only."))

    def test_closure_reason_names_the_matched_words(self):
        f = SEF_FILE.as_posix()
        for note, words in (("Sefaria export (owner's personal edition of the manifest)", "personal edition"),
                            ("Sefaria export. Licences: see https://example.org/terms", "https://example.org/terms")):
            with self.subTest(note=note):
                root = _sef_case(manifest={"files": [{"path": f, "licence": "CC0"}], "source": note})
                rec = sefaria.load_file(root / SEF_FILE)
                self.assertEqual(rec.distribution, "local_only")
                detail = " ".join(d["detail"] for d in rec.licence_decision["local_only_details"])
                self.assertIn("restriction only; ", detail)
                self.assertIn(words, detail.split("restriction only; ", 1)[1])
                self.assertEqual(rec.licence, note)              # the label itself is unchanged

    def test_pack_licence_map_keys_are_exact(self):
        for key in ("grc-paid", "grc-withheld", "grc-donotpublish", "grc-paywalled", "grc-nopublish", "grc-notforweb",
                    "Saints-Concordance-GRC.json.gz", "saints-concordance-grc.json", "glosses",
                    # the restrictive key spellings the round-6 enumeration tried at '.licences.<key>'
                    "saints-concordance-by-nc.json.gz", "nc", "nd", "CC-BY-NC", "Tier5"):
            with self.subTest(key=key):
                self.assertEqual(_place("pack manifest", {"licences": {key: "CC BY 4.0"}}), ["local_only"], key)
        for key in ("grc", GRC, "./" + GRC, "greek"):
            with self.subTest(control=key):
                self.assertEqual(_place("pack manifest", {"licences": {key: "CC BY 4.0"}}), ["open"], key)
        problem = P._schema_problem(dict(PACK_SCHEMA, licences={"grc-paid": "CC BY 4.0"}), P.MANIFEST_SCHEMA,
                                    "manifest.json")
        for part in ('unknown key "grc-paid"', "LICENCE_MAP_KEYS", "local_only"):
            self.assertIn(part, problem)
        committed = Path(P.default_pack_dir()) / "manifest.json"
        if committed.is_file():                                  # the committed manifest keys its eight files
            self.assertLessEqual(set(json.loads(committed.read_text(encoding="utf-8")).get("licences", {})),
                                 P.LICENCE_MAP_KEYS)

    def test_findings_print_on_a_cp1252_console(self):
        f = SEF_FILE.as_posix()
        root = _sef_case(manifest={"files": [{"path": f, "licence": "CC0"}], "\u05e2\u05d1\u05e8\u05d9\u05ea": 1})
        rec = sefaria.load_file(root / SEF_FILE)
        self.assertEqual(rec.distribution, "local_only")
        detail = " ".join(d["detail"] for d in rec.licence_decision["local_only_details"])
        self.assertIn("\\u05e2", detail)
        detail.encode("cp1252")                                  # raises if a character outside cp1252 remained
        self.assertEqual(exports._schema_shown("\U0001f600 \u05d0"), '"\\ud83d\\ude00 \\u05d0"')
        root = _sef_case(manifest={"files": [{"path": "Onkelos/absent_other.json", "licence": "CC0", "\u05d0": [
            {"path": f, "licence": "CC BY-NC 4.0"}]}]})
        text = " ".join(sefaria.read_manifest_rows(root).invalid)
        self.assertIn("\\u05d0", text)
        text.encode("cp1252")


def _r9_tree(rows=None, top=None, exodus: bool = False, manifest=None, where: str = "root") -> Path:
    """The synthetic tree with a manifest of ``rows`` (plus ``top`` fields at its top level), or ``manifest`` as
    given, and with ``exodus`` a second version file 'Onkelos/onkelos_exodus_synthetic.json' (title 'Onkelos
    Exodus', CC0)."""
    if manifest is None:
        manifest = dict({"files": rows}, **(top or {}))
    root = _sef_case(manifest=manifest, where=where)
    if exodus:
        j = json.loads((root / SEF_FILE).read_text(encoding="utf-8"))
        j.update(title="Onkelos Exodus")
        (root / R9_EXODUS).write_text(json.dumps(j), encoding="utf-8")
    return root


R9_EXODUS = "Onkelos/onkelos_exodus_synthetic.json"


def _r9_full_width(s: str) -> str:
    return "".join(chr(ord(c) + 0xFEE0) if "!" <= c <= "~" else c for c in s)


def _r9_names_inside(sha: str):
    """Review round 9 (P1): a row about another file, or the manifest's top-level free text, naming the synthetic
    file inside a longer text (by its file name or path, its title and versionTitle written together, or its
    digest).  Each: (rows, top-level fields, with the second file present)."""
    f = SEF_FILE.as_posix()
    name = SEF_FILE.name
    other = "Onkelos/absent_other.json"
    ok = {"path": f, "licence": "CC0"}
    nc = "CC BY-NC 4.0"
    return {
        "note '<name> is NC too'": ([ok, {"path": other, "licence": "CC0", "note": name + " is CC BY-NC 4.0 too"}],
                                    None, False),
        "note 'also covers <path>'": ([ok, {"path": other, "licence": nc,
                                            "note": "this licence also covers " + f}], None, False),
        "note '<title> (<versionTitle>) withdrawn'": (
            [ok, {"path": other, "licence": "CC0", "note": "Onkelos Genesis (Synthetic Edition) withdrawn"}], None,
            False),
        "licence 'NC (also <name>)'": ([ok, {"path": other, "licence": "%s (also %s)" % (nc, name)}], None, False),
        "a comma list": ([ok, {"path": other, "licence": "CC0", "excluded_list": name + ", other.json"}], None,
                         False),
        "own title '<title> (<versionTitle>)', NC": (
            [ok, {"path": other, "title": "Onkelos Genesis (Synthetic Edition)", "licence": nc}], None, False),
        "'sha256:' + digest in a note": ([ok, {"path": other, "licence": "CC0", "note": "nc for sha256:" + sha}],
                                         None, False),
        "full-width file name": ([ok, {"path": other, "licence": "CC0", "note": _r9_full_width(name) + " is NC"}],
                                 None, False),
        "second file: own title of the first, NC": (
            [ok, {"path": R9_EXODUS, "title": "Onkelos Genesis (Synthetic Edition)", "licence": nc}], None, True),
        "second file: note '<name>: NC'": ([ok, {"path": R9_EXODUS, "licence": "CC0", "note": name + ": " + nc}],
                                           None, True),
        "top-level note 'Excluded: <name>'": ([ok], {"note": "Excluded: " + name}, False),
        "top-level source '<name> withdrawn'": ([ok], {"source": name + " withdrawn by the owner"}, False),
        "top-level note 'Leave out <path>'": ([ok], {"note": "Leave out " + f}, False),
        "top-level note naming a digest": ([ok], {"note": "checked " + sha}, False),
    }


#: Review round 9 (P2, P3): links stated as the licence in more layouts: dotted key names, a line break, 'e.g.' or
#: 'cf.' before the link, a second link after an open deed, hosts outside the common top-level domains, IP
#: addresses and localhost, mailto / urn / doi, JSON-escaped slashes, other languages' words, look-alike letters
#: and invisible characters inside the word, and multi-line YAML / JSON / Markdown / HTML layouts.
R9_STATED_LINKS = [
    '{"dcterms.license": "https://example.org/our-terms"}', "dcterms.license: https://example.org/our-terms",
    "DC.rights: https://example.org/our-terms", "metadata.license = https://example.org/our-terms",
    "The licence for this edition is\nhttps://example.org/our-terms", "Licence: see\nhttps://example.org/our-terms",
    "Licence (see e.g. https://example.org/our-terms)",
    "Licence: as agreed with the publisher in 2019 (cf. https://example.org/our-terms)",
    "Licences: %s, https://example.org/our-terms" % BY_URL,
    "Licence: %s and https://example.org/our-terms" % BY_URL,
    "Licence: %s plus the additional terms at https://example.org/our-terms" % BY_URL,
    "License: CC BY 4.0 (%s) with additional terms (https://example.org/our-terms)" % BY_URL,
    "License: [CC BY 4.0](%s) + [our terms](https://example.org/our-terms)" % BY_URL,
    "Licence: saints.bible", "Licence: example.co", "Licence: example.church", "Licence: Saints.Bible terms",
    "Licence: 203.0.113.7/terms", "Licence: localhost/terms", "Licence: mailto:rights@example.org",
    "Licence: urn:example:licence:1", "Licence: doi:10.1234/terms",
    "Licence: https:\\/\\/example.org\\/our-terms",
    "Licentie: https://example.org/our-terms", "Licença: https://example.org/our-terms",
    "רישיון: https://example.org/our-terms",
    "Nutzungsbedingungen: https://example.org/our-terms", "Licènce: https://example.org/our-terms",
    "Lіcence: https://example.org/our-terms", "Lic­ence: https://example.org/our-terms",
    "the_licence is https://example.org/our-terms",
    "license:\n  name: Saints terms\n  url: https://example.org/our-terms",
    '{\n  "license": {\n    "url": "https://example.org/our-terms"\n  }\n}',
    '{"license": {"@id": "https://example.org/our-terms"}}', '"license": [\n  "https://example.org/our-terms"\n]',
    "| Licence |\n|---|\n| https://example.org/our-terms |",
    "Licence\n-------\nSee the terms at https://example.org/our-terms"]
#: versionNotes HTML: RDF and Dublin Core elements and attributes, and a licence tag after a stray '<' and an
#: unbalanced quote (P7: the tag is still read).
R9_HTML_STATED = [
    '<meta name="dcterms.license" content="https://example.org/our-terms">',
    '<link rel="dcterms.license" href="https://example.org/our-terms">',
    '<license rdf:resource="https://example.org/our-terms"/>',
    '<cc:license rdf:resource="https://example.org/our-terms"/>',
    '<dc:rights rdf:resource="https://example.org/our-terms"/>',
    '<dl><dt>Licence</dt><dd>https://example.org/our-terms</dd></dl>',
    '<p>License:</p>\n<p><a href="https://example.org/our-terms">our terms</a></p>',
    'Scores: 5 < 6 "and more. <link rel="license" href="https://example.org/our-terms">',
    'Scores: 5 < 6 "and more. <a rel="license" href="https://example.org/our-terms">terms</a>',
    "It's 5 < 6 and <link rel='license' href='https://example.org/our-terms'>",
    'x < "y <meta name="dcterms.license" content="https://example.org/our-terms">',
    'x < "y <span itemprop="license">https://example.org/our-terms</span>',
    'x <"y <a rel="license" href="https://example.org/our-terms">terms</a> "',
    'Readings < 5" wide; <span property="dc:rights">https://example.org/our-terms</span>',
    'Readings < 5" wide; <a rel="license" href=https://example.org/our-terms>terms</a>']
R9_STATED_CONTROLS = ["Licence: %s" % BY_URL, "Licensed under CC0. See https://www.sefaria.org/about",
                      "Licence: CC0 (see e.g. the deed at %s)" % CC0_URL]
R9_HTML_CONTROLS = ['<cc:license rdf:resource="%s"/>' % CC0_URL, '<a href="https://www.sefaria.org/about">About</a>',
                    '<meta content="a<b" name="description">', 'a <b title="5 > 4">bold</b>']
#: Review round 9 (P8, P4): limits written as 'for X and/or all / any Y' (Y not 'use' or 'purpose' standing alone),
#: 'requires the owner's licence', and a fee.
R9_PHRASES = ["Free for personal or all educational purposes.", "Free for study and all academic uses.",
              "Allowed for members and commercial partners only.", "Permitted for internal and commercial partners.",
              "Free for teaching or any classroom use.", "Allowed for viewing and commercial licensing on request.",
              "Permitted for study and all church purposes.", "Reuse requires the owner's licence.",
              "Use requires the publisher's written licence.", "Available to scholars, plus a fee.",
              "Copies may be shared for a small fee.", "Available on payment of a fee."]
R9_PHRASE_CONTROLS = ["Free for personal and commercial use.", "Permitted for study or any purpose.",
                      "Free for personal or any other use.", "Free for private and all other purposes.",
                      "Free for personal and commercial use, provided attribution is given.",
                      "Requires attribution under the licence.", "This edition requires the license notice to be kept.",
                      "Reuse requires the text of the licence.", "Available for no charge.", "Free of charge."]


class NamesInTextAndLayoutTests(unittest.TestCase):
    """Review round 9 (verifier round 8): (P1) a row about another file, or the manifest's top-level free text,
    naming a version file of the folder inside a longer text makes the manifest invalid (the files the row itself
    ties stay its own; an excluded row's bookkeeping naming a kept edition closes too: owner decision 13); (P9) a
    row repeating its own title, versionTitle or digest under another key stays valid; (P10) a bool, number or null
    under a section key is the row's own field, not a row; (P5) a row whose path climbs out of its manifest's folder
    ('../Onkelos/<file>') makes the manifest invalid and restricts the file it names; (P2, P3, P7) stated links in
    more layouts, RDF elements, and licence tags after a stray '<' close; (P8, P4) 'for X and all Y' limits, 'the
    owner's licence' and fees close."""

    def _sha(self) -> str:
        return hashlib.sha256((_sef_case() / SEF_FILE).read_bytes()).hexdigest()

    def test_names_inside_texts_close(self):
        for case, (rows, top, exodus) in _r9_names_inside(self._sha()).items():
            with self.subTest(case=case):
                one, rep, inv = _sef_dist(_r9_tree(rows, top, exodus))
                self.assertTrue(_closed([one] + rep), case)
                self.assertTrue(inv, case)
        inv = _sef_dist(_r9_tree(*_r9_names_inside(self._sha())["top-level note 'Excluded: <name>'"]))[2]
        reason = " ".join(" ".join(m["invalid"]) for m in inv)
        for part in ("(top level) note", "names", SEF_FILE.as_posix(), "_read_manifest_rows", "local_only"):
            self.assertIn(part, reason)

    def test_own_identification_and_plain_texts_stay_open(self):
        f = SEF_FILE.as_posix()
        sha = self._sha()
        tv = {"title": "Onkelos Genesis", "versionTitle": "Synthetic Edition"}
        for case, (rows, top) in {
                "own 'version' repeating the versionTitle": ([dict(tv, path=f, licence="CC0",
                                                                   version="Synthetic Edition")], None),
                "own 'index_title' repeating the title": ([dict(tv, path=f, licence="CC0",
                                                                index_title="Onkelos Genesis")], None),
                "own digest in upper case under 'hash'": ([{"path": f, "licence": "CC0", "sha256": sha,
                                                           "hash": sha.upper()}], None),
                "top-level 'Sefaria export'": ([{"path": f, "licence": "CC0"}], {"source": "Sefaria export"}),
                "a top-level note naming no file": ([{"path": f, "licence": "CC0"}],
                                                    {"note": "checked against the 1910 print"})}.items():
            with self.subTest(control=case):
                self.assertEqual(_sef_dist(_r9_tree(rows, top)), ("open", ["open"], []), case)
        # P9: a second file whose file name is the versionTitle; the row repeating its own versionTitle under
        # 'version' does not name that file (round 8 made the manifest invalid)
        root = _r9_tree([dict(tv, path=f, licence="CC0", version="Synthetic Edition"),
                         {"path": "Jonathan/Synthetic Edition.json", "licence": "CC0"}])
        j = json.loads((root / SEF_FILE).read_text(encoding="utf-8"))
        j.update(title="Jonathan Genesis")
        (root / "Jonathan").mkdir()
        (root / "Jonathan" / "Synthetic Edition.json").write_text(json.dumps(j), encoding="utf-8")
        self.assertEqual(_sef_dist(root), ("open", ["open", "open"], []))
        # an excluded second file with a reason naming no file: the first stays open, the second is left out
        root = _r9_tree(manifest={"kept": [{"path": f, "licence": "CC0"}],
                                  "excluded": [{"path": R9_EXODUS, "reason": "NonCommercial"}]}, exodus=True)
        self.assertEqual(sefaria.load_file(root / SEF_FILE).distribution, "open")
        self.assertEqual(sefaria.load_file(root / R9_EXODUS).distribution, "local_only")
        self.assertEqual(sefaria.load_report(root).invalid_manifests, [])

    def test_bookkeeping_naming_a_kept_edition_closes(self):
        """Owner decision 13: an excluded row's reason naming a kept edition reads like a statement about that
        edition and cannot be told apart from one; the manifest is invalid and nothing of the folder is open."""
        f = SEF_FILE.as_posix()
        for case, extra in {"reason 'duplicate of <name>'": {"reason": "duplicate of " + SEF_FILE.name},
                            "duplicate_of: <digest>": {"duplicate_of": self._sha()}}.items():
            with self.subTest(case=case):
                root = _r9_tree(manifest={"kept": [{"path": f, "licence": "CC0"}],
                                          "excluded": [dict({"path": R9_EXODUS}, **extra)]}, exodus=True)
                one, rep, inv = _sef_dist(root)
                self.assertTrue(_closed([one] + rep), case)
                self.assertTrue(inv, case)

    def test_scalar_under_a_section_key_is_the_rows_own_field(self):
        f = SEF_FILE.as_posix()
        for key, value in (("excluded", False), ("retained", True), ("versions", 1), ("excluded", None)):
            with self.subTest(field=key, value=value):
                root = _r9_tree([{"path": f, "licence": "CC0", key: value}, {"path": R9_EXODUS, "licence": "CC0"}],
                                exodus=True)
                self.assertEqual(sefaria.read_manifest_rows(root).invalid, [], (key, value))
                self.assertEqual(sefaria.load_file(root / R9_EXODUS).distribution, "open", (key, value))
                self.assertEqual(sefaria.load_file(root / SEF_FILE).distribution, "local_only", (key, value))
        # a text under a section key is still a row of its own: the manifest is invalid
        root = _r9_tree([{"path": "Onkelos/absent_other.json", "licence": "CC0", "excluded": SEF_FILE.stem}])
        self.assertTrue(sefaria.read_manifest_rows(root).invalid)

    def test_rows_climbing_out_of_their_folder(self):
        jon = "Jonathan/jonathan_synthetic.json"

        def tree(manifest, marker=True):
            root = _sef_case()
            j = json.loads((root / SEF_FILE).read_text(encoding="utf-8"))
            j.update(title="Jonathan Genesis")
            (root / "Jonathan").mkdir()
            (root / jon).write_text(json.dumps(j), encoding="utf-8")
            (root / "Jonathan" / "LICENCE_MANIFEST.json").write_text(json.dumps(manifest), encoding="utf-8")
            if not marker:
                (root / ".trilingual-root").unlink()
            return root
        up = "../" + SEF_FILE.as_posix()
        own = {"path": "jonathan_synthetic.json", "licence": "CC0"}
        for case, man in {"NC": {"files": [own, {"path": up, "licence": "CC BY-NC 4.0"}]},
                          "excluded": {"kept": [own], "excluded": [up]},
                          "escaped, other case, NC": {"files": [own, {"path": "..%2FONKELOS%2F" + SEF_FILE.name,
                                                                      "licence": "CC BY-NC 4.0"}]}}.items():
            with self.subTest(case=case):
                root = tree(man)
                one, rep, inv = _sef_dist(root)
                self.assertEqual((one, rep), ("local_only", ["local_only", "local_only"]), case)
                self.assertTrue(inv, case)
                reason = " ".join(sefaria.read_manifest_rows(root / "Jonathan").invalid)
                for part in ("climbs out of the manifest's folder", "row 1", "local_only"):
                    self.assertIn(part, reason)
                rec = sefaria.load_file(root / SEF_FILE)
                self.assertTrue(rec.edition["provenance"].get("manifest_rows_outside_their_folder"), case)
                # without the root marker, a report of the common parent still applies the row
                self.assertTrue(_closed(_sef_dist(tree(man, marker=False))[1]), case)
        for marker in (True, False):
            with self.subTest(control=marker):
                self.assertEqual(_sef_dist(tree({"files": [own]}, marker=marker)), ("open", ["open", "open"], []))
        _sef_import_hides(self, tree({"files": [own, {"path": up, "licence": "CC BY-NC 4.0"}]}), "climbing row")

    def test_stated_link_layouts_close(self):
        for t in R9_STATED_LINKS:
            with self.subTest(text=t):
                self.assertTrue(exports.stated_licence_link(t) or sefaria._raw_html_restrictions(t), t)
                self.assertTrue(_closed(_place("file", {"versionNotes": t})), t)
        for t in R9_STATED_LINKS[:2] + R9_STATED_LINKS[8:9]:
            for place, fields in (("manifest top level", {"note": t}), ("pack payload", {"changes": t})):
                with self.subTest(text=t, place=place):
                    self.assertTrue(_closed(_place(place, fields)), (t, place))
        for note in R9_HTML_STATED:
            with self.subTest(html=note):
                self.assertTrue(sefaria._raw_html_restrictions(note), note)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": note}))[:2],
                                 ("local_only", ["local_only"]), note)
        for t in R9_STATED_CONTROLS:
            with self.subTest(control=t):
                self.assertIsNone(exports.stated_licence_link(t), t)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": t})), ("open", ["open"], []), t)
        for note in R9_HTML_CONTROLS:
            with self.subTest(html_control=note):
                self.assertEqual(sefaria._raw_html_restrictions(note), [], note)
                self.assertEqual(_sef_dist(_sef_case(file_fields={"versionNotes": note})), ("open", ["open"], []),
                                 note)

    def test_limit_phrases_close(self):
        for t in R9_PHRASES:
            with self.subTest(phrase=t):
                self.assertTrue(exports.explicit_restriction(t), t)
                self.assertEqual(exports.licence_verdict(t)[0], exports.LICENCE_RESTRICTED, t)
        for t in R9_PHRASE_CONTROLS:
            with self.subTest(control=t):
                self.assertIsNone(exports.explicit_restriction(t), t)

    def test_new_checks_take_linear_time(self):
        import time
        from types import SimpleNamespace
        n = 200000
        # a folder whose longest path form is about 500 characters: the widest window a name is looked for in
        deep = "Onkelos/" + "d" * 480 + "/" + SEF_FILE.name
        names = sefaria._FileNames([SimpleNamespace(key=SEF_FILE.as_posix(), data={
            "title": "Onkelos Genesis", "versionTitle": "Synthetic Edition"}), SimpleNamespace(key=deep, data={})])
        texts = {"many '.json' endings": "a.json " * (n // 7), "many '.json' after spaces": " .json" * (n // 6),
                 "one long word before '.json'": "a" * n + ".json", "many title heads": "onkelosg" * (n // 8),
                 "many slashes": "/" * n, "'/.json' repeated": "/.json" * (n // 6),
                 "'a/' runs before '.json'": ("a/" * 250 + ".json") * (n // 505),
                 "slashes before the file name": ("/" * 480 + SEF_FILE.name) * (n // 510),
                 "the deep path repeated": (" " + deep.lower()) * (n // 520), "escaped slashes": "a%2F" * (n // 4)}
        for case, t in texts.items():
            with self.subTest(names=case):
                start = time.perf_counter()
                names.mentions(t)
                self.assertLess(time.perf_counter() - start, 5.0, case)
        self.assertEqual(names.mentions("Leave out " + deep + ", please"), {1})   # its whole path: that file
        self.assertEqual(names.mentions("x" * n + " " + deep), {1})
        html = {"stray '<' and quotes": '< "' * (n // 3), "unclosed tags": "<a " * (n // 3),
                "unclosed RDF tags": "<cc:license rdf:resource=" * (n // 25)}
        for case, t in html.items():
            with self.subTest(html=case):
                start = time.perf_counter()
                sefaria._tag_spans(t)
                self.assertLess(time.perf_counter() - start, 5.0, case)
        plain = {"many words of the licence": "Lizenz " * (n // 7), "many 'e.g.'": "licence e.g. " * (n // 13),
                 "many hosts after a heading": "Licence:\n" + "example.church " * (n // 15),
                 "many escaped slashes": "licence " + "\\/" * (n // 2)}
        for case, t in plain.items():
            with self.subTest(plain=case):
                start = time.perf_counter()
                exports.stated_licence_link(t)
                self.assertLess(time.perf_counter() - start, 5.0, case)


#: Child-process code for ``CompareRunImportTests``: runs ``cli.main`` and prints the run's exit code, which of the
#: watched ``studio`` modules were imported, and the file whose code first imported ``studio.db``.
_IMPORT_PROBE = """\
import json, sys, traceback
seen = {}
class Probe:
    def find_spec(self, name, path=None, target=None):
        if name == "studio.db" and name not in seen:
            files = [f.filename.replace("\\\\", "/") for f in traceback.extract_stack()[:-1]
                     if not f.filename.startswith("<")]
            seen[name] = files[-1] if files else ""
        return None
sys.meta_path.insert(0, Probe())
from studio.trilingual import cli
rc = cli.main(sys.argv[1:])
watched = ("studio.engine", "studio.collator", "studio.db", "studio.parsers", "studio.concordance", "studio.exporter")
print(json.dumps({"rc": rc, "mods": sorted(m for m in sys.modules if m in watched),
                  "db_importer": seen.get("studio.db")}))
"""


class CompareRunImportTests(unittest.TestCase):
    """Review round 5, R5 (recorded, not fixed here): a compare run that writes output never imports the engine or
    the collator and never opens the database (no file appears in CTS_DATA_DIR).  It does import ``studio.db``
    (and with it ``studio.parsers`` / ``studio.concordance``), only through ``studio.exporter``, whose module
    imports ``utc_now`` from ``studio.db`` at load time; the layer takes ``KNOWN_TIER5_SIGLA`` and the scrub
    helpers from the exporter.  An import hook in the child records the file that first imports ``studio.db``:
    the test fails if it is anything but ``studio/exporter.py``."""

    def test_output_writing_run(self):
        import subprocess
        if _OUTER_GIT_PATCH is not None:
            # C5: the outer work tree is hidden in this process only; a child process would refuse open output there
            self.skipTest("the test sandbox lies inside a git work tree; run with TMPDIR (TEMP on Windows) outside "
                          "every work tree to run this child-process test")
        base = _tmp("r5_imports")
        ex = _exports(base / "exports")
        pk = _pack(base / "pk", greek_marked=False)
        data = base / "data"
        data.mkdir()
        out = base / "out"
        code = _IMPORT_PROBE
        env = {k: v for k, v in os.environ.items() if not k.startswith("CTS_TRILINGUAL_")}
        env.update({"CTS_DATA_DIR": str(data), "CTS_OUTPUT_ROOT": str(base / "studio-out"),
                    "PYTHONPATH": str(ROOT), "PYTHONDONTWRITEBYTECODE": "1"})
        r = subprocess.run([sys.executable, "-B", "-c", code, "compare", "--book", "psalms", "--chapter", "9",
                            "--out", str(out), "--exports-root", str(ex), "--pack-dir", str(pk), "--quiet"],
                           cwd=str(base), env=env, capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stderr)
        got = json.loads(r.stdout.strip().splitlines()[-1])
        self.assertEqual(got["rc"], 0, r.stderr)
        self.assertTrue(any(p.is_file() for p in out.rglob("*")))
        self.assertNotIn("studio.engine", got["mods"])
        self.assertNotIn("studio.collator", got["mods"])
        if "studio.db" in got["mods"]:
            self.assertIn("studio.exporter", got["mods"])
            self.assertTrue(got["db_importer"].endswith("studio/exporter.py"), got["db_importer"])
        self.assertEqual(list(data.iterdir()), [])
        self.assertEqual([p for p in base.rglob("studio.db")], [])


#: The patch hiding a git work tree around the sandbox from ``report.git_work_tree`` (C5), or None.
_OUTER_GIT_PATCH = None


def _hide_outer_git_work_tree(sandbox: str):
    """C5 (output-safety round 6, item 4): hide a git work tree AROUND the test sandbox from ``report.git_work_tree``
    (open output is refused inside a work tree; a temporary folder inside a checkout is the tests' setting, not the
    owner's).  Only that one outer tree is hidden: a work tree a test makes inside the sandbox is still found.  Uses
    ``trilingual_fixtures.hide_outer_git_work_tree`` when the fixtures have it; nothing to do where ``report`` has no
    ``git_work_tree``.  Returns the started patch, or None."""
    helper = getattr(fx, "hide_outer_git_work_tree", None)
    if helper is not None:
        return helper(sandbox)
    real = getattr(RP, "git_work_tree", None)
    if real is None:
        return None
    outer = real(sandbox)
    if outer is None:
        return None

    def blind(path):
        found = real(path)
        return None if found is not None and found == outer else found
    patch = mock.patch.object(RP, "git_work_tree", blind)
    patch.start()
    return patch


def _open_output_sandbox_problem(sandbox: str) -> str:
    """Why open output folders cannot be written below ``sandbox`` (a ZIP or a download in the temporary folder, a
    work tree ...: ``report.check_mode_isolation``), or ''.  Uses ``trilingual_fixtures.open_output_sandbox_problem``
    when the fixtures have it; '' where ``report`` has no ``check_mode_isolation``."""
    helper = getattr(fx, "open_output_sandbox_problem", None)
    if helper is not None:
        return helper(sandbox)
    check = getattr(RP, "check_mode_isolation", None)
    if check is None:
        return ""
    try:
        check(Path(sandbox) / "precondition", open_only=True, strict=True)
    except RP.OutputRefused as exc:
        return str(exc)
    return ""


def setUpModule() -> None:
    """C5: hide an outer git work tree around the sandbox, then fail ONCE, with a clear message, when open output
    cannot be written below the sandbox (instead of a cascade of refusals in every test).  No switch turns a
    refusal off: the precondition only says where to run the tests."""
    global _OUTER_GIT_PATCH
    _OUTER_GIT_PATCH = _hide_outer_git_work_tree(_SANDBOX)
    problem = _open_output_sandbox_problem(_SANDBOX)
    if problem:
        if _OUTER_GIT_PATCH is not None:
            _OUTER_GIT_PATCH.stop()
            _OUTER_GIT_PATCH = None
        shutil.rmtree(_SANDBOX, ignore_errors=True)
        raise RuntimeError("these tests write open output folders below %s, where open output is refused; run them "
                           "with TMPDIR -- TEMP on Windows -- set to an empty folder of its own: %s"
                           % (_SANDBOX, problem))


def tearDownModule() -> None:
    global _OUTER_GIT_PATCH
    if _OUTER_GIT_PATCH is not None:
        _OUTER_GIT_PATCH.stop()
        _OUTER_GIT_PATCH = None
    shutil.rmtree(_SANDBOX, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
