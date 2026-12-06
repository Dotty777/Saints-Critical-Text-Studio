"""Tests for the command line and the versions export after the round-C repairs (``studio/trilingual/cli.py``,
``versions/registry.py``, ``manifest.py``, ``versions/sword.py``).

Every input is synthetic (temporary folders, made-up records and sigla); nothing is downloaded (``urlopen`` is
replaced) and the Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before
``studio`` is imported.  Groups:

* records an open run does not hold open (an owner opt-in withdrawn, a record now local_only, a record no
  input loads any more -- its file moved into a quarantine folder and its row to excluded --, another source now
  loading under a reused id, also after a run without version inputs: the record ledger carries each id's source)
  and English reports of a withdrawn ``CTS_TRILINGUAL_ENGLISH_OPEN``: ``versions list --out`` and ``all`` given
  the inputs take out what those inputs say is not open, out of ``versions/records`` and of earlier scopes;
  other commands refuse the folder (``bridge build`` and ``english`` too, loading the versional inputs given for
  the check, and refused when those cannot be loaded) and offer only remedies that work, those that delete
  nothing first; output a run cannot check (the input a record comes from not given, an empty or wrong Targum
  folder, a source cut short, a licence manifest that cannot be parsed, no ledger entry, no English folder
  given) is refused by every command, ``versions list --out`` and ``all`` included, with nothing changed; a
  source changed in place or an id another source now takes is refused unless a run rewrites the scopes;
* incomplete folders: a scope a listed file of which is gone (a compare chapter's JSON, the quotation index,
  the versions summary, the witness manifest) and the scopes of a run that stopped (a full disk -- simulated
  ENOSPC --, a file held open by another program -- simulated PermissionError) are refused by every run that
  does not rewrite them; a run that stops deletes nothing, exits 2 with one line, marks the folder incomplete
  (or puts it back byte for byte when nothing changed), and its rerun completes it; a changed or missing record
  ledger is refused; an older open export naming skipped input files is rewritten or refused;
  ``withdraw_records`` writes a CR LF survivor back as LF (an export converted to CR LF, and one written with CR
  LF digests by the old code on Windows);
* the Targum folder: a file the kept list of any licence manifest names (one in a sub-folder too) that is
  absent or truncated -> exit 3, decided before anything is written, in local runs too (a pinned absent file
  also when a file of the same name lies in a sub-folder); path-less kept rows of an unusable manifest, and kept
  rows naming a present file that is not a version file, are not missing inputs; unreadable files and
  licence-manifest problems -> warnings on stderr, in the run manifest and in VERSIONS-SUMMARY; an open records
  export never names a skipped file;
* console output on a cp1252 console: a real child process (``PYTHONIOENCODING=cp1252`` on the child only) and
  an in-process simulation (stdout / stderr an ``io.TextIOWrapper`` with encoding cp1252, errors 'strict',
  newline '\\r\\n'), human output and ``--json`` with Hebrew and a supplementary character;
* ``versions fetch`` failures (network, cut-off transfer, checksum change) and an --out / --cache-dir below a
  file: exit codes 3 / 2 / 2, never a traceback, no partial file left;
* line ends: the version records, index and export marker are LF-only bytes, also under a simulated Windows
  text mode (``io.open`` replaced by ``_pyio.open`` with ``os.linesep`` = '\\r\\n': text-mode writes then
  produce CR LF, as on Windows -- the control case shows it);
* the English withheld message states the quarantine reason; a quarantined ``--tvtms`` /
  ``CTS_TRILINGUAL_TVTMS`` is left out of open runs (the vendored tables serve, with a warning); ``--tvtms``
  feeds the comparison's TVTMS opinion and is recorded with where it was given; the offline lock reads an
  absent ``settings.json`` as locked, names that file and the key, and does not stop the reuse of a cached
  file with its pinned digest;
* the export isolation follow-ups: nested open / local exports in both orders, through a symbolic link, a
  link below an open export into a local one, the export marker / index checked with ``lstat``, CR LF-only
  changes tolerated (``report.digest_matches``) and real changes refused; a legacy export converted to CR LF
  throughout is re-exported to LF with an unrelated file left byte-identical;
* folders that settle (``FolderSettlesTests``): a take-out cut short is completed by its rerun; a byte-identical
  copy of a kept Targum file never takes out output whose source is still held; a half-written
  TRILINGUAL-SUMMARY.md is put back or registered; an English source cut short or changed is not vouched for;
  folders without a record ledger (2bebbc3) are judged from the pinned ZIP digest or the export index, and
  ``all`` given the inputs claims the records export there (the migration path); the advice names a command that
  is re-checked to pass and does not ping-pong; a local ``all`` leaves the records export alone; a licence
  manifest that cannot be used is named on stderr and in ``versions list --json``.

Run:  python3 -B -m unittest tests.test_trilingual_cli_versions -v
"""

from __future__ import annotations

import _pyio
import errno
import gzip
import hashlib
import http.client
import io
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import zipfile
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_cli_versions_")
# the licence-evidence search (LICENCE_MANIFEST.json above an imported folder) stops at this marker
Path(_SANDBOX, ".trilingual-root").write_text("", encoding="utf-8")
os.environ.setdefault("CTS_DATA_DIR", os.path.join(_SANDBOX, "data"))
os.environ.setdefault("CTS_OUTPUT_ROOT", os.path.join(_SANDBOX, "out"))

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import trilingual_fixtures as fx  # noqa: E402

from studio import catalog  # noqa: E402
from studio.trilingual import cli as CLI  # noqa: E402
from studio.trilingual import manifest as M  # noqa: E402
from studio.trilingual import report as RP  # noqa: E402
from studio.trilingual.versions import registry as R  # noqa: E402
from studio.trilingual.versions import sword  # noqa: E402
from studio.trilingual.versions import sword_versification as sv  # noqa: E402
from studio.trilingual.versions import tvtms as T  # noqa: E402

PS = fx.FIXTURE_BOOKS["psalms"][0]
#: Hebrew alef + a character outside the Basic Multilingual Plane (cp1252 has neither)
WIDE = "א\U0001d538"
HEBPS_ID = "sword-vulgate-hebps"
HEBPS_FILE = HEBPS_ID + ".json"
RECORDS = RP.VERSION_RECORDS_DIR


# ---------------------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------------------

@contextmanager
def _masked_env(extra=None):
    """The trilingual environment variables removed (the test runner may set real inputs), ``extra`` set."""
    saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("CTS_TRILINGUAL_")}
    try:
        os.environ.update(extra or {})
        yield
    finally:
        for k in list(os.environ):
            if k.startswith("CTS_TRILINGUAL_"):
                os.environ.pop(k)
        os.environ.update(saved)
        R.use_tvtms(None)


def _run(argv, env=None, stdout=None, stderr=None):
    """``cli.main(argv)`` in-process; (code, stdout text, stderr text).  ``stdout`` / ``stderr``: streams to use
    (default ``io.StringIO``); the text of a ``_Console`` is read back from its bytes."""
    out = stdout if stdout is not None else io.StringIO()
    err = stderr if stderr is not None else io.StringIO()
    with _masked_env(env), redirect_stdout(out), redirect_stderr(err):
        code = CLI.main([str(a) for a in argv])
    return code, _text_of(out), _text_of(err)


class _Console(io.TextIOWrapper):
    """A Windows console as Python opens it: cp1252, errors 'strict', newline '\\r\\n' (simulated)."""

    def __init__(self):
        self.raw_bytes = io.BytesIO()
        super().__init__(self.raw_bytes, encoding="cp1252", errors="strict", newline="\r\n")

    def text(self) -> str:
        self.flush()
        return self.raw_bytes.getvalue().decode("cp1252")


def _text_of(stream) -> str:
    return stream.text() if isinstance(stream, _Console) else stream.getvalue()


def _dir(name: str) -> Path:
    return Path(tempfile.mkdtemp(prefix=name + "_", dir=_SANDBOX))


def _out(name: str) -> Path:
    return _dir(name) / "out"


def _read_any(p: Path) -> str:
    data = p.read_bytes()
    if p.suffix == ".gz":
        data = gzip.decompress(data)
    return data.decode("utf-8", errors="replace")


def _all_text(out: Path) -> str:
    return "\n".join(_read_any(p) for p in sorted(out.rglob("*")) if p.is_file())


def _tree_bytes(out: Path, skip=()) -> dict:
    return {p.relative_to(out).as_posix(): p.read_bytes() for p in sorted(out.rglob("*"))
            if p.is_file() and p.name not in skip}


def _canonical_tree(out: Path) -> dict:
    """{relative path: canonical content} without ``manifest.json`` (timestamps): gzip decompressed."""
    tree = {}
    for rel, data in _tree_bytes(out, skip=(RP.MANIFEST_NAME,)).items():
        if rel.endswith(".gz"):
            data = gzip.decompress(data)
        tree[rel] = hashlib.sha256(data).hexdigest()
    return tree


def _sefaria(path: Path, version_title: str, licence: str, title: str = "Onkelos Exodus") -> Path:
    """A synthetic Sefaria version file (two verses of Exodus 1)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {"title": title, "language": "he", "versionTitle": version_title, "license": licence,
            "versionSource": "https://example.org/synthetic", "text": [["synthetic one", "synthetic two"]]}
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


TRUNCATED = '{"title": "Onkelos Exodus", "language": "he", "versionTitle": "Cut", "text": [["x"'


def _sefaria_psalm9(path: Path, version_title: str, marker: str, licence: str = "CC-BY-SA") -> Path:
    """A synthetic Sefaria Targum of Psalms whose chapter 9 holds ``marker`` text (the World's chapters)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = [[] for _ in range(8)] + [["%s nine %d" % (marker, v) for v in range(1, 22)]]
    path.write_text(json.dumps({"title": "Aramaic Targum to Psalms", "language": "he", "versionTitle": version_title,
                                "license": licence, "versionSource": "https://example.org/synthetic", "text": text}),
                    encoding="utf-8")
    return path


def _licence_manifest(folder: Path, data) -> Path:
    """A ``LICENCE_MANIFEST.json`` holding ``data`` in ``folder``."""
    p = folder / "LICENCE_MANIFEST.json"
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


#: A synthetic Saints English Psalms file (three verses of Psalm 9) for the ``english`` command.
ENGLISH_PSALMS = """PSALMS \u2014 SYNTHETIC SAINTS ENGLISH (TEST FIXTURE)
1 January 2026
Synthetic header line for the test fixture.


PSALMS 9

9:1 grc psalms nine one in English.
9:2 grc psalms nine two in English.
9:3 grc psalms nine three in English.
"""


def _hebps_zip(dest: Path) -> Path:
    """A synthetic RawText module named Vulgate_HebPs (two Psalms verses), zipped.  Its SHA-256 is not the
    pinned one: callers patch ``sword.KNOWN_ZIP_SHA256`` with it."""
    src = dest.parent / (dest.stem + "_src")
    data_path = "./modules/texts/rawtext/vulgate_hebps/"
    (src / "mods.d").mkdir(parents=True)
    (src / "mods.d" / "vulgate_hebps.conf").write_text(
        "[Vulgate_HebPs]\nDataPath=%s\nModDrv=RawText\nEncoding=UTF-8\nDistributionLicense=Public Domain\n"
        "Version=1.1\n" % data_path, encoding="utf-8")
    kjv = sv.get("KJV")
    entries = {kjv.slot("Ps", 3, 1)[1]: "canticum David synthetic", kjv.slot("Ps", 10, 1)[1]: "victori synthetic"}
    entries.update({kjv.slot("Ps", 9, v)[1]: "HEBPSTEXT nine %d" % v for v in range(2, 8)})
    ddir = src / data_path
    ddir.mkdir(parents=True)
    data, idx = b"", b""
    for i in range(max(entries) + 1):
        b = entries.get(i, "").encode("utf-8")
        idx += struct.pack("<IH", len(data), len(b))
        data += b
    (ddir / "ot").write_bytes(data)
    (ddir / "ot.vss").write_bytes(idx)
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(src.rglob("*")):
            if p.is_file():
                zf.write(p, p.relative_to(src).as_posix())
    return dest


def _tsv_records():
    d = _dir("tsv")
    (d / "a.tsv").write_text("#licence: CC0\n#numbering: KJV\nJohn 1:1\talpha words\nJohn 1:2\tbeta words\n",
                             encoding="utf-8")
    (d / "b.tsv").write_text("#licence: Public Domain\n#numbering: KJV\nJohn 1:3\tgamma words\n", encoding="utf-8")
    (d / "nc.tsv").write_text("#licence: CC BY-NC 4.0\n#numbering: KJV\nJohn 1:4\tNCSECRET words\n",
                              encoding="utf-8")
    return (R.load_version(d / "a.tsv", record_id="rec-a"), R.load_version(d / "b.tsv", record_id="rec-b"),
            R.load_version(d / "nc.tsv", record_id="rec-nc"))


class World:
    """Synthetic chapter exports (Psalms 9-10) and Concordance pack, built once for the module."""
    base: Path
    exports: Path
    pack: Path
    cache: Path

    @classmethod
    def build(cls) -> None:
        cls.base = _dir("world")
        cls.exports = cls.base / "exports"
        fx.psalms_9_10_tree(cls.exports)
        cls.pack = cls.base / "pack"
        posts = {1: [fx.anchor(PS, 9, v) for v in range(1, 11)], 2: [fx.anchor(PS, 9, v) for v in range(5, 16)],
                 3: [fx.anchor(PS, 9, v) for v in range(12, 21)]}
        fx.write_pack(cls.pack, {lang: (fx.synthetic_lemmas(code), posts) for lang, code in fx.PACK_CODES.items()})
        cls.cache = cls.base / "cache"

    @classmethod
    def args(cls, *extra):
        return ["--exports-root", cls.exports, "--pack-dir", cls.pack, "--cache-dir", cls.cache, "--quiet"] \
            + list(extra)


def setUpModule() -> None:
    World.build()


def tearDownModule() -> None:
    R.use_tvtms(None)
    shutil.rmtree(_SANDBOX, ignore_errors=True)


# =====================================================================================================
# C1: an open run never keeps or vouches for a record it does not hold open
# =====================================================================================================

class RecordsNotHeldOpenTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.zip = _hebps_zip(_dir("hebps") / "Vulgate_HebPs.zip")
        cls.sha = hashlib.sha256(cls.zip.read_bytes()).hexdigest()

    def cli(self, argv, env=None):
        with mock.patch.dict(sword.KNOWN_ZIP_SHA256, {"vulgate_hebps": self.sha}):
            return _run(argv, env=env)

    def import_opted_in(self, out: Path, via_env: bool = False) -> Path:
        argv = ["versions", "import", "--hebps-zip", self.zip, "--out", out, "--quiet"]
        if not via_env:
            argv.append("--accept-crosswire-pd-label")
        code, _o, err = self.cli(argv, env={"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": "1"} if via_env else None)
        self.assertEqual(code, 0, err)
        rec = out / RECORDS / HEBPS_FILE
        self.assertTrue(rec.is_file())
        self.assertEqual(json.loads(rec.read_bytes())["distribution"], "open")
        return rec

    def assert_taken_out(self, out: Path, err: str) -> None:
        self.assertFalse((out / RECORDS / HEBPS_FILE).exists())
        self.assertIn("taking out earlier open output", err)                 # stderr names it
        self.assertIn("%s holds 1 version record(s)" % RECORDS, err)
        self.assertIn("%s: %s" % (HEBPS_FILE, HEBPS_ID), err)
        marker = RP.read_run_marker(out)
        self.assertTrue(marker["last_run_complete"])
        listed = {e["path"]: e for e in marker["files"]}
        self.assertNotIn("%s/%s" % (RECORDS, HEBPS_FILE), listed)
        for rel in ("%s/%s" % (RECORDS, R.INDEX_NAME), "%s/%s" % (RECORDS, R.EXPORT_MARKER)):
            self.assertEqual(listed[rel]["scope"], "versions-records")
            self.assertTrue(RP.digest_matches(out / rel, listed[rel]["sha256"]), rel)
        index = json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())
        self.assertEqual([m["id"] for m in index["records"]], [])
        em = json.loads((out / RECORDS / R.EXPORT_MARKER).read_bytes())
        self.assertEqual((em["mode"], em["removed_stale"]), ("open", []))
        self.assertEqual({f["name"] for f in em["files"]}, {R.INDEX_NAME})
        for f in em["files"]:
            self.assertEqual(f["sha256"], hashlib.sha256((out / RECORDS / f["name"]).read_bytes()).hexdigest())
        # open output neither names nor counts the record
        text = _all_text(out)
        self.assertNotIn(HEBPS_ID, text)
        self.assertNotIn("canticum David synthetic", text)
        self.assertNotIn("HEBPSTEXT", text)
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertTrue(any("was taken out: their files in %s" % RECORDS in n for n in man["notes"]), man["notes"])

    def test_versions_list_out_takes_the_record_out_when_the_opt_in_is_withdrawn(self):
        out = _out("c1_list")
        self.import_opted_in(out)
        code, stdout, err = self.cli(["versions", "list", "--hebps-zip", self.zip, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertNotIn(HEBPS_ID, stdout)
        self.assert_taken_out(out, err)
        # the folder verifies on the next run and nothing more is taken out
        before = _tree_bytes(out, skip=(RP.MANIFEST_NAME,))
        code, _o, err = self.cli(["versions", "list", "--hebps-zip", self.zip, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertNotIn("taking out", err)
        self.assertEqual(_tree_bytes(out, skip=(RP.MANIFEST_NAME,)).keys(), before.keys())

    def test_without_the_input_list_and_all_refuse_and_change_nothing(self):
        """Owner check 3 (synthetic): records and comparisons an opted-in run wrote, then the original input absent
        (no --hebps-zip, no CTS_TRILINGUAL_HEBPS_ZIP; the opt-in still given): ``versions list --out`` and ``all``
        refuse (exit 2) and leave every file byte for byte (round-3 code: they deleted it all); the message names
        the missing input and offers giving it first; plain ``versions list`` still works."""
        out = _out("c1_list_noinput")
        code, _o, err = self.cli(["compare", "--book", "psalms", "--hebps-zip", self.zip, "--accept-crosswire-pd-label",
                                  "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.import_opted_in(out, via_env=True)
        before = _tree_bytes(out)
        for argv in (["versions", "list", "--out", out, "--quiet"], ["all", "--book", "psalms", "--out", out]
                     + World.args()):
            for env in (None, {"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": "1"}):
                code, _o, err = self.cli(argv + ["--accept-crosswire-pd-label"] if env is None else argv, env=env)
                self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
                self.assertEqual(_tree_bytes(out), before, argv)
                self.assertIn("%s: this run is not given the Vulgate_HebPs input it comes from (--hebps-zip or "
                              "CTS_TRILINGUAL_HEBPS_ZIP), so it cannot check whether that input still holds it open"
                              % HEBPS_ID, err)
                self.assertIn("does not keep, rewrite or remove output it cannot check", err)
                keep = err.index("To go on without deleting anything, any one of these: give this run the inputs the "
                                 "earlier runs used (--hebps-zip or CTS_TRILINGUAL_HEBPS_ZIP) and run again")
                self.assertLess(keep, err.index("Or, to rewrite or delete those files in this folder instead"))
                self.assertNotIn("taking out", err)
        code, stdout, err = self.cli(["versions", "list", "--accept-crosswire-pd-label", "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertEqual(_tree_bytes(out), before)
        # given the input again, the same runs go on and keep the record
        code, _o, err = self.cli(["versions", "list", "--hebps-zip", self.zip, "--accept-crosswire-pd-label", "--out",
                                  out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertTrue((out / RECORDS / HEBPS_FILE).is_file())

    def test_the_opt_in_still_held_keeps_the_record(self):
        out = _out("c1_kept")
        rec = self.import_opted_in(out)
        before = rec.read_bytes()
        for argv, env in ((["--accept-crosswire-pd-label"], None), ([], {"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": "1"})):
            code, stdout, err = self.cli(["versions", "list", "--hebps-zip", self.zip, "--out", out, "--quiet"]
                                         + argv, env=env)
            self.assertEqual(code, 0, err)
            self.assertIn(HEBPS_ID, stdout)
            self.assertEqual(rec.read_bytes(), before)
            self.assertIn("%s/%s" % (RECORDS, HEBPS_FILE), {e["path"] for e in RP.read_run_marker(out)["files"]})

    def test_all_takes_the_record_out(self):
        out = _out("c1_all")
        self.import_opted_in(out)
        code, _o, err = self.cli(["all", "--book", "psalms", "--hebps-zip", self.zip, "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assert_taken_out(out, err)
        self.assertIn("compare:psalms", {e["scope"] for e in RP.read_run_marker(out)["files"]})

    def test_other_commands_refuse_the_folder(self):
        out = _out("c1_refuse")
        self.import_opted_in(out)
        before = _tree_bytes(out)
        optin = "the opt-in (--accept-crosswire-pd-label or CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1)"
        for argv in (["manifest", "--book", "psalms"], ["bridge", "build"], ["compare", "--book", "psalms"]):
            # no versional input at all: this run holds no record open (round-2 code: it kept the record when the
            # opt-in alone was repeated, without the module that holds it)
            code, _o, err = self.cli(argv + ["--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            # it cannot check them: said so, each record named once (round-4 text: "does not hold open")
            self.assertIn("%s holds 1 version record(s) this open run cannot check (%s)" % (RECORDS, HEBPS_ID), err)
            self.assertIn("this run is not given the Vulgate_HebPs input it comes from (--hebps-zip or "
                          "CTS_TRILINGUAL_HEBPS_ZIP)", err)
            self.assertIn("give this run the inputs the earlier runs used (--hebps-zip or CTS_TRILINGUAL_HEBPS_ZIP) "
                          "and repeat %s and run again" % optin, err)
            self.assertIn("run `versions list --out` or `all` on this folder with those inputs given (and without any "
                          "opt-in the owner withdraws)", err)
            self.assertNotIn("run `versions import`", err)                  # it needs a versional input
            self.assertEqual(_tree_bytes(out), before)                       # nothing written or removed
            # the module given, the opt-in not: the record loads as local_only
            code, _o, err = self.cli(argv + ["--hebps-zip", self.zip, "--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("if the owner still accepts it, repeat %s and run again" % optin, err)
            self.assertIn("run `versions list --out` or `all` on this folder with the same inputs and opt-ins as this "
                          "run: they take those files out", err)
            # one rerun clears it (test_versions_import_rewrites_the_export_without_it shows that it does)
            self.assertIn("run `versions import` with the current inputs: it rewrites the record export and the "
                          "versions summary", err)
            self.assertNotIn("No single rerun", err)
            self.assertEqual(_tree_bytes(out), before)
        # the first remedy offered works: the opt-in repeated with the module
        copy = _dir("c1_refuse_optin") / "out"
        shutil.copytree(out, copy)
        code, _o, err = self.cli(["manifest", "--book", "psalms", "--hebps-zip", self.zip,
                                  "--accept-crosswire-pd-label", "--out", copy] + World.args())
        self.assertEqual(code, 0, err)
        self.assertTrue((copy / RECORDS / HEBPS_FILE).is_file())

    def test_versions_import_rewrites_the_export_without_it(self):
        out = _out("c1_import")
        self.import_opted_in(out)
        code, _o, err = self.cli(["versions", "import", "--hebps-zip", self.zip, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertFalse((out / RECORDS / HEBPS_FILE).exists())

    def test_a_record_this_run_loads_as_local_only_is_taken_out(self):
        d = _dir("c1_targum") / "targums"
        f = _sefaria(d / "onk.json", "Synthetic", "CC-BY-SA")
        out = _out("c1_local_now")
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        index = json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())
        (rid,) = [m["id"] for m in index["records"]]
        _sefaria(f, "Synthetic", "CC-BY-NC")                               # the source now says NonCommercial
        code, _o, err = _run(["versions", "list", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("this run loads it as local_only", err)
        index = json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())
        self.assertEqual(index["records"], [])
        self.assertNotIn(rid, _all_text(out))

    def test_an_export_that_cannot_be_checked_is_refused(self):
        out = _out("c1_broken")
        self.import_opted_in(out)
        (out / RECORDS / R.EXPORT_MARKER).unlink()
        code, _o, err = self.cli(["versions", "list", "--out", out, "--quiet"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        # a listed file of the export is gone: the scope is incomplete, so no run vouches for it
        self.assertIn("versions-records: %s/%s is missing" % (RECORDS, R.EXPORT_MARKER), err)
        # this run is given no input: it cannot judge a command that would rewrite the export (U3), so it names
        # the inputs to give first
        self.assertIn("give this run the inputs the earlier runs used (--hebps-zip or CTS_TRILINGUAL_HEBPS_ZIP) and "
                      "the owner opt-ins they held, and run it again", err)
        self.assertNotIn("rerun `versions import`", err)
        code, _o, err = self.cli(["versions", "list", "--hebps-zip", self.zip, "--accept-crosswire-pd-label",
                                  "--out", out, "--quiet"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("rerun `versions import` with the same inputs and owner opt-ins as this run: it rewrites them",
                      err)
        before = _tree_bytes(out)
        code, _o, err = self.cli(["versions", "import", "--hebps-zip", self.zip, "--accept-crosswire-pd-label",
                                  "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)                           # the command offered passes
        self.assertNotEqual(_tree_bytes(out), before)
        self.assertTrue((out / RECORDS / HEBPS_FILE).exists())

    def test_compare_output_of_an_opted_in_run_is_not_kept(self):
        """HebPs text in compare output an opted-in run wrote (no records export): a later open run without the
        opt-in that does not rewrite it refuses; ``versions list --out`` removes it (base code: kept, vouched for)."""
        out = _out("c1_compare")
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9", "--hebps-zip", self.zip,
                                  "--accept-crosswire-pd-label", "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assertIn("HEBPSTEXT", (out / RP.chapter_md_rel("psalms", 9)).read_text(encoding="utf-8"))
        sec = json.loads((out / RP.section_rel(RP.compare_chapter_section_name("psalms", 9))).read_bytes())
        self.assertIn(HEBPS_ID, sec["data"]["version_records"])
        # the opt-in still held (env): another chapter goes in beside it
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "10", "--hebps-zip", self.zip,
                                  "--out", out] + World.args(), env={"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": "1"})
        self.assertEqual(code, 0, err)
        before = _tree_bytes(out)
        # withdrawn: every run that does not rewrite chapter 9 refuses, and nothing changes; a run without the
        # module cannot check it, so it offers giving the module first and no rerun (it would drop the record)
        for argv, given in ((["compare", "--book", "psalms", "--chapter", "10", "--hebps-zip", self.zip], True),
                            (["compare", "--book", "psalms", "--chapter", "10"], False),
                            (["manifest", "--book", "psalms"], False),
                            (["versions", "import", "--hebps-zip", self.zip], True)):
            code, _o, err = self.cli(argv + ["--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            self.assertIn("compare:psalms:9: %s" % HEBPS_ID, err)
            self.assertIn("repeat the opt-in", err)
            rerun = ("run `compare --book psalms --chapter 9,10` with the current inputs: it rewrites every scope that "
                     "holds them")
            if given:
                self.assertIn(rerun, err)
            else:
                self.assertNotIn(rerun, err)
                self.assertIn("give this run the inputs the earlier runs used (--hebps-zip or "
                              "CTS_TRILINGUAL_HEBPS_ZIP)", err)
            self.assertEqual(_tree_bytes(out), before, argv)
        # the rerun offered is not refused, and it rewrites both chapters without the record; without the module
        # it is refused (it would rewrite output it cannot check)
        rerun = _dir("c1_compare_rerun") / "out"
        shutil.copytree(out, rerun, symlinks=True)
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9,10", "--out", rerun] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("compare:psalms:10: %s; compare:psalms:9: %s" % (HEBPS_ID, HEBPS_ID), err)
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9,10", "--hebps-zip", self.zip,
                                  "--out", rerun] + World.args())
        self.assertEqual(code, 0, err)
        self.assertNotIn("HEBPSTEXT", _all_text(rerun))
        self.assertNotIn(HEBPS_ID, _all_text(rerun))
        # a scope whose JSON files are gone: the scope is incomplete (the run marker lists files that are not there),
        # so no run can check it -- refused even with the module given, until a run rewrites that scope (its
        # Markdown is never read for records: a version row names its record by title only)
        gone = _dir("c1_compare_md") / "out"
        shutil.copytree(out, gone, symlinks=True)
        for rel in (RP.section_rel(RP.compare_chapter_section_name("psalms", 9)), RP.chapter_json_rel("psalms", 9)):
            (gone / rel).unlink()
        gone_before = _tree_bytes(gone)
        for argv in (["compare", "--book", "psalms", "--chapter", "10", "--hebps-zip", self.zip],
                     ["versions", "list", "--hebps-zip", self.zip]):
            code, _o, err = self.cli(argv + ["--out", gone] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("1 earlier scope(s) are incomplete -- the run marker lists files that are gone -- so this "
                          "run cannot check what they hold and does not vouch for them: compare:psalms:9: %s is "
                          "missing, %s is missing" % (RP.chapter_json_rel("psalms", 9),
                                                      RP.section_rel(RP.compare_chapter_section_name("psalms", 9))),
                          err)
            # U3: `compare --chapter 9` is not offered (it is refused for chapter 10, below); `all` is, and passes
            self.assertIn("To go on without deleting anything, any one of these: restore those files as they were "
                          "written and run again; run `all --book psalms` with the same inputs and owner opt-ins as "
                          "this run: it rewrites them all", err)
            self.assertNotIn("rerun `compare --book psalms --chapter 9`", err)
            self.assertNotIn("run `versions list --out` or `all`", err)
            self.assertEqual(_tree_bytes(gone), gone_before, argv)
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9", "--hebps-zip", self.zip,
                                  "--out", gone] + World.args())
        self.assertIn("compare:psalms:10: %s" % HEBPS_ID, err)             # chapter 10 is still refused
        settled = _dir("c1_compare_md_all") / "out"
        shutil.copytree(gone, settled, symlinks=True)
        code, _o, err = self.cli(["all", "--book", "psalms", "--hebps-zip", self.zip, "--out", settled]
                                 + World.args())
        self.assertEqual(code, 0, err)
        self.assertNotIn("HEBPSTEXT", _all_text(settled))
        # `versions list --out` with the module takes both chapters out (only their files) and leaves a complete
        # open folder
        code, _o, err = self.cli(["versions", "list", "--hebps-zip", self.zip, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("taking out earlier open output", err)
        marker = RP.read_run_marker(out)
        self.assertTrue(marker["last_run_complete"])
        self.assertFalse({"compare:psalms:9", "compare:psalms:10"} & {e["scope"] for e in marker["files"]})
        text = _all_text(out)
        for gone_text in ("HEBPSTEXT", HEBPS_ID, "Psalterium iuxta Hebraeos"):
            self.assertNotIn(gone_text, text)
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertIn(RP.chapter_md_rel("psalms", 9), man["removed_stale"])
        self.assertTrue(any("the files of 2 earlier scope(s)" in n for n in man["notes"]), man["notes"])
        # an open run without the opt-in now goes on
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assertNotIn("HEBPSTEXT", _all_text(out))

    def test_all_takes_out_unclaimed_scopes_naming_the_record(self):
        """A quotation index and a witness manifest that name the record (synthetic, written as an earlier opted-in
        run would), the module given without the opt-in: ``compare`` refuses, ``manifest`` (it rewrites the witness
        manifest) still refuses for the quotation index, ``all --book psalms`` (no New Testament book: it does not
        claim the quotation index) removes it.  Without the module every one of them refuses and changes nothing."""
        out = _out("c1_scopes")
        entry = self._ledger_entry()
        w = RP.ReportWriter(out, True, claims=["quotations", "witnesses"])
        w.scope = "quotations"
        w.write_json(RP.QUOTATIONS_JSON, {"records": [{"hebps": [{"version_id": HEBPS_ID, "text": "HEBPSTEXT q"}]}]},
                     "quotations_json_gz", gz=True, compact=True)
        w.write_text(RP.QUOTATIONS_MD, "HEBPSTEXT q\n", "quotations_md")
        w.scope = "witnesses"
        w.write_json(RP.WITNESS_JSON, {"witnesses": [{"role": "versional", "siglum": HEBPS_ID}]},
                     "witness_manifest_json")
        w.scope = RP.SCOPE_RUN
        w.write_json(CLI.LEDGER_REL, {"schema": CLI.LEDGER_SCHEMA, "records": {HEBPS_ID: entry}}, "record_ledger")
        w.write_marker()
        before = _tree_bytes(out)
        zipped = ["--hebps-zip", self.zip]
        for argv in (["compare", "--book", "psalms", "--chapter", "9"], ["manifest", "--book", "psalms"],
                     ["all", "--book", "psalms"], ["versions", "list"]):
            code, _o, err = self.cli(argv + ["--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            self.assertIn("quotations: %s" % HEBPS_ID, err)
            self.assertIn("witnesses: %s" % HEBPS_ID, err)
            self.assertIn("this run is not given the Vulgate_HebPs input it comes from", err)
            self.assertEqual(_tree_bytes(out), before, argv)
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + zipped
                                 + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("quotations: %s" % HEBPS_ID, err)
        self.assertIn("witnesses: %s" % HEBPS_ID, err)
        self.assertEqual(_tree_bytes(out), before)
        code, _o, err = self.cli(["manifest", "--book", "psalms", "--out", out] + zipped + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("quotations: %s" % HEBPS_ID, err)
        self.assertNotIn("witnesses: %s" % HEBPS_ID, err)
        self.assertEqual(_tree_bytes(out), before)
        code, _o, err = self.cli(["all", "--book", "psalms", "--out", out] + zipped + World.args())
        self.assertEqual(code, 0, err)
        self.assertFalse((out / RP.QUOTATIONS_JSON).exists())
        self.assertNotIn(HEBPS_ID, _all_text(out))           # the record ledger included: no trace left
        self.assertNotIn("HEBPSTEXT", _all_text(out))
        self.assertTrue(RP.read_run_marker(out)["last_run_complete"])
        # an id a record ledger has no entry for cannot be checked: refused even by `all`, nothing changed
        bare = _out("c1_scopes_noledger")
        w = RP.ReportWriter(bare, True, claims=["quotations"])
        w.scope = "quotations"
        w.write_json(RP.QUOTATIONS_JSON, {"version_id": HEBPS_ID}, "quotations_json_gz", gz=True, compact=True)
        w.scope = RP.SCOPE_RUN
        w.write_json(CLI.LEDGER_REL, {"schema": CLI.LEDGER_SCHEMA, "records": {}}, "record_ledger")
        w.write_marker()
        bare_before = _tree_bytes(bare)
        code, _o, err = self.cli(["all", "--book", "psalms", "--out", bare] + zipped + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("%s: the folder's record ledger (%s) has no entry for it" % (HEBPS_ID, CLI.LEDGER_REL), err)
        self.assertEqual(_tree_bytes(bare), bare_before)
        # a folder written before record ledgers were kept (none listed): a CrossWire module's output was built
        # from the ZIP with the module's pinned sha256 (no other loads), so the entry is seeded from the pin and
        # the record withdrawn by the owner is taken out (round-5 code: refused by every command)
        legacy = _out("c1_scopes_legacy")
        w = RP.ReportWriter(legacy, True, claims=["quotations"])
        w.scope = "quotations"
        w.write_json(RP.QUOTATIONS_JSON, {"version_id": HEBPS_ID}, "quotations_json_gz", gz=True, compact=True)
        w.scope = RP.SCOPE_RUN
        w.write_marker()
        code, _o, err = self.cli(["all", "--book", "psalms", "--out", legacy] + zipped + World.args())
        self.assertEqual(code, 0, err)
        self.assertIn("taking out earlier open output", err)
        self.assertFalse((legacy / RP.QUOTATIONS_JSON).exists())
        self.assertNotIn(HEBPS_ID, _all_text(legacy))
        # with the opt-in held nothing is taken out or refused
        out2 = _out("c1_scopes_held")
        shutil.copytree(out, out2)
        w = RP.ReportWriter(out2, True, claims=["quotations"])
        w.scope = "quotations"
        w.write_json(RP.QUOTATIONS_JSON, {"version_id": HEBPS_ID}, "quotations_json_gz", gz=True, compact=True)
        w.scope = RP.SCOPE_RUN
        w.write_json(CLI.LEDGER_REL, {"schema": CLI.LEDGER_SCHEMA, "records": {HEBPS_ID: entry}}, "record_ledger")
        w.write_marker()
        code, _o, err = self.cli(["manifest", "--book", "psalms", "--hebps-zip", self.zip, "--out", out2]
                                 + World.args(), env={"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": "1"})
        self.assertEqual(code, 0, err)
        self.assertTrue((out2 / RP.QUOTATIONS_JSON).exists())
        # the opt-in held but the module not given: the run does not hold the record open
        code, _o, err = self.cli(["manifest", "--book", "psalms", "--out", out2] + World.args(),
                                 env={"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": "1"})
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("quotations: %s" % HEBPS_ID, err)

    def _ledger_entry(self) -> dict:
        """The record-ledger entry an opted-in run writes for the Vulgate_HebPs record (read back from one)."""
        side = _out("ledger_entry")
        code, _o, err = self.cli(["versions", "import", "--hebps-zip", self.zip, "--out", side, "--quiet"],
                                 env={"CTS_TRILINGUAL_HEBPS_ACCEPT_PD": "1"})
        self.assertEqual(code, 0, err)
        entry = json.loads((side / CLI.LEDGER_REL).read_bytes())["records"][HEBPS_ID]
        self.assertEqual((entry["input"], entry["kind"], entry["sha256"]), ("hebps_zip", "sword", self.sha))
        return entry

    def test_a_refusal_comes_before_any_change(self):
        """``all`` with a --cache-dir below a file, ``versions list`` with a kept Targum file truncated: refused
        (exit 2 / 3) before the withdrawal changes anything (round-1 code: the record was already removed)."""
        out = _out("c1_order")
        self.import_opted_in(out)
        before = _tree_bytes(out)
        f = _dir("c1_order_file") / "plain.txt"
        f.write_text("synthetic", encoding="utf-8")
        code, _o, err = self.cli(["all", "--book", "psalms", "--out", out, "--exports-root", World.exports,
                                  "--pack-dir", World.pack, "--cache-dir", f / "sub", "--quiet"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertEqual(_tree_bytes(out), before)
        d = _dir("c1_order_targum") / "targums"
        _sefaria(d / "a.json", "Kept A", "CC-BY-SA")
        (d / "b.json").write_text(TRUNCATED, encoding="utf-8")
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps(
            {"kept": [{"path": "a.json", "licence": "CC-BY-SA"}, {"path": "b.json", "licence": "CC-BY-SA"}]}),
            encoding="utf-8")
        code, _o, err = self.cli(["versions", "list", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, CLI.EXIT_MISSING, err)
        self.assertEqual(_tree_bytes(out), before)

    def test_no_single_rerun_is_offered_when_none_works(self):
        """Compare chapters and a records export, both from an opted-in run: each narrow rerun alone is refused
        while the other files remain, so neither is offered (round-1 text: '... or rerun `versions import`'); the
        rerun offered is re-judged first -- `all --book psalms`, which rewrites the export and the whole book (said
        so) -- and it does pass (round-5 text: 'No single rerun ...' although `all` settled it)."""
        out = _out("p7_two")
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9-10", "--hebps-zip", self.zip,
                                  "--accept-crosswire-pd-label", "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.import_opted_in(out)
        before = _tree_bytes(out)
        expected = ("run `all --book psalms` with the current inputs: it rewrites every scope that holds them and the "
                    "record export (it rewrites whole books: the whole of psalms, where this folder holds chapter(s) "
                    "9, 10; after it, chapter-only runs (`compare --chapter`) of psalms into this folder are refused "
                    "-- use a fresh --out for those)")
        for argv in (["versions", "import", "--hebps-zip", self.zip],
                     ["compare", "--book", "psalms", "--chapter", "9-10", "--hebps-zip", self.zip]):
            code, _o, err = self.cli(argv + ["--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            self.assertIn(expected, err)
            self.assertNotIn("run `versions import` with", err)
            self.assertNotIn("run `compare --book", err)
            self.assertIn("repeat the opt-in", err)
            self.assertIn("run `versions list --out` or `all` on this folder", err)
            self.assertEqual(_tree_bytes(out), before, argv)
        # what the message says: `all --book psalms` passes, and so does `versions list --out` (on a copy)
        copy = _out("p7_two_copy")
        shutil.copytree(out, copy, dirs_exist_ok=True)
        code, _o, err = self.cli(["all", "--book", "psalms", "--hebps-zip", self.zip, "--out", copy] + World.args())
        self.assertEqual(code, 0, err)
        self.assertNotIn(HEBPS_ID, _all_text(copy))
        self.assertNotIn("HEBPSTEXT", _all_text(copy))
        code, _o, err = self.cli(["versions", "list", "--hebps-zip", self.zip, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertNotIn(HEBPS_ID, _all_text(out))

    def test_a_partial_opt_in_is_named_as_partial(self):
        """The HebPs record (opt-in) and a Targum record that is now local_only: repeating the opt-in is not
        offered as a way on by itself; the message says it would keep one record but not the other."""
        d = _dir("p7_partial") / "tg"
        _sefaria(d / "ruth.json", "Ruth Partial", "CC-BY-SA", title="Aramaic Targum to Ruth")
        _licence_manifest(d, {"kept": [{"path": "ruth.json", "licence": "CC-BY-SA"}]})
        out = _out("p7_partial")
        code, _o, err = self.cli(["versions", "import", "--hebps-zip", self.zip, "--accept-crosswire-pd-label",
                                  "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        ids = [m["id"] for m in json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())["records"]]
        (rid,) = [i for i in ids if i != HEBPS_ID]
        _licence_manifest(d, {"kept": [], "excluded": [{"path": "ruth.json", "licence": "CC-BY-NC"}]})
        before = _tree_bytes(out)
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d,
                                  "--hebps-zip", self.zip, "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertNotIn("if the owner still accepts it, repeat the opt-in", err)
        self.assertIn("Repeating the opt-in (--accept-crosswire-pd-label or CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1) would "
                      "keep %s, but not %s (this run loads it as local_only (licence_label, manifest_left_out))."
                      % (HEBPS_ID, rid), err)
        self.assertEqual(_tree_bytes(out), before)
        # without the module: the opt-in would keep it only with the module given
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", out]
                                 + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("Giving this run --hebps-zip or CTS_TRILINGUAL_HEBPS_ZIP and repeating the opt-in "
                      "(--accept-crosswire-pd-label or CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1) would keep %s (if those "
                      "inputs still hold them open), but not %s (this run loads it as local_only (licence_label, "
                      "manifest_left_out))." % (HEBPS_ID, rid), err)
        self.assertEqual(_tree_bytes(out), before)

    def test_bridge_and_english_refuse_a_record_now_local_only(self):
        """A Targum record an earlier open run exported whose licence manifest now excludes it: ``bridge build`` and
        ``english`` given the Targum folder refuse the folder (round-1 code: they kept the record and vouched for
        it in a complete open run)."""
        d = _dir("p5") / "tg"
        _sefaria(d / "ruth.json", "Ruth Syn", "CC-BY-SA", title="Aramaic Targum to Ruth")
        _licence_manifest(d, {"kept": [{"path": "ruth.json", "licence": "CC-BY-SA"}]})
        out = _out("p5")
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        (rid,) = [m["id"] for m in json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())["records"]]
        _licence_manifest(d, {"kept": [], "excluded": [{"path": "ruth.json", "licence": "CC-BY-NC"}]})
        before = _tree_bytes(out)
        code, _o, err = _run(["bridge", "build", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("%s holds 1 version record(s) this open run does not hold open (%s.json: %s)"
                      % (RECORDS, rid, rid), err)
        self.assertIn("this run loads it as local_only", err)
        self.assertEqual(_tree_bytes(out), before)
        eng = _dir("p5_english")
        (eng / "Psalms.txt").write_text(ENGLISH_PSALMS, encoding="utf-8")
        code, _o, err = _run(["english", "--book", "psalms", "--english-dir", eng, "--targum-dir", d, "--out", out]
                             + World.args(), env={"CTS_TRILINGUAL_ENGLISH_OPEN": "1"})
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn(rid, err)
        self.assertIn("this run loads it as local_only", err)
        self.assertEqual(_tree_bytes(out), before)
        # control: with the Targum record open again, the same english run goes on
        _licence_manifest(d, {"kept": [{"path": "ruth.json", "licence": "CC-BY-SA"}]})
        code, _o, err = _run(["english", "--book", "psalms", "--english-dir", eng, "--targum-dir", d, "--out", out]
                             + World.args(), env={"CTS_TRILINGUAL_ENGLISH_OPEN": "1"})
        self.assertEqual(code, 0, err)

    def test_a_record_no_longer_loaded_is_not_kept(self):
        """Round-2 blocker: a Targum record an earlier open run exported and compared, then its file moved into a
        Tier 5 quarantine folder and its manifest row moved to excluded (CC-BY-NC), so no run loads it any more.
        ``versions list --out`` and ``all`` take it out when given the Targum input; ``manifest``, ``bridge build``
        and ``compare`` refuse, with or without the input (round-2 code: every run exited 0, kept the text and
        vouched for it).  Without the Targum input no run can check the records, so ``versions list --out`` and
        ``all`` refuse too and change nothing (round-3 major: they deleted every scope naming a record)."""
        base = _dir("p1")
        d = base / "tg"
        _sefaria_psalm9(d / "a.json", "Keep A", "SYNA")
        _sefaria_psalm9(d / "b.json", "Keep B", "SECRETB")
        _licence_manifest(d, {"kept": [{"path": "a.json", "licence": "CC-BY-SA"},
                                       {"path": "b.json", "licence": "CC-BY-SA"}], "excluded": []})
        out = _out("p1")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        rid_a, rid_b = ("sefaria-aramaic-targum-to-psalms--keep-a", "sefaria-aramaic-targum-to-psalms--keep-b")
        self.assertEqual(sorted(m["id"] for m in json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())["records"]),
                         [rid_a, rid_b])
        sec = json.loads((out / RP.section_rel(RP.compare_chapter_section_name("psalms", 9))).read_bytes())
        self.assertIn(rid_b, sec["data"]["version_records"])
        self.assertIn("SECRETB", _all_text(out))
        q = base / "q" / "05_Tier5_Quarantined"
        q.mkdir(parents=True)
        (d / "b.json").rename(q / "b.json")
        _licence_manifest(d, {"kept": [{"path": "a.json", "licence": "CC-BY-SA"}],
                              "excluded": [{"path": "b.json", "licence": "CC-BY-NC"}]})
        before = _tree_bytes(out)
        loaded = "%s: the licence manifest of the Targum folder given lists its source (b.json) as left out" % rid_b
        absent = ("%s, %s: this run is not given the Targum folder input it comes from (--targum-dir or "
                  "CTS_TRILINGUAL_TARGUM_DIR)" % (rid_a, rid_b))
        refused = ((["manifest", "--book", "psalms", "--targum-dir", d], loaded),
                   (["bridge", "build", "--targum-dir", d], loaded),
                   (["bridge", "build"], absent),
                   (["compare", "--book", "psalms", "--chapter", "10", "--targum-dir", d], loaded),
                   (["compare", "--book", "psalms", "--chapter", "10"], absent),
                   (["versions", "list"], absent),
                   (["all", "--book", "psalms"], absent))
        for argv, why in refused:
            code, _o, err = _run(argv + ["--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            if why == loaded:
                self.assertIn("%s.json: %s" % (rid_b, rid_b), err)            # the records export
            else:                                    # cannot check: each record named once, by id
                self.assertIn("%s holds 2 version record(s) this open run cannot check (%s, %s)"
                              % (RECORDS, rid_a, rid_b), err)
            self.assertIn("compare:psalms:9: ", err)                         # the compare scope
            self.assertIn(why, err)
            if why == loaded:
                self.assertIn("run `versions list --out` or `all` on this folder with the same inputs and opt-ins "
                              "as this run", err)
            else:                                    # nothing to delete first: give the input
                self.assertIn("To go on without deleting anything, any one of these: give this run the inputs the "
                              "earlier runs used (--targum-dir or CTS_TRILINGUAL_TARGUM_DIR) and run again", err)
                self.assertIn("run `versions list --out` or `all` on this folder with those inputs given", err)
            self.assertEqual(_tree_bytes(out), before, argv)
        for name, argv, kept in (("list", ["versions", "list", "--targum-dir", d], [rid_a]),
                                 ("all", ["all", "--book", "psalms", "--targum-dir", d], [rid_a])):
            copy = _dir("p1_" + name) / "out"
            shutil.copytree(out, copy)
            code, _o, err = _run(argv + ["--out", copy] + World.args())
            self.assertEqual(code, 0, (name, err))
            self.assertIn("taking out earlier open output", err)
            text = _all_text(copy)
            self.assertNotIn("SECRETB", text, name)
            self.assertNotIn(rid_b, text, name)
            index = json.loads((copy / RECORDS / R.INDEX_NAME).read_bytes())
            self.assertEqual([m["id"] for m in index["records"]], kept, name)
            marker = RP.read_run_marker(copy)
            self.assertTrue(marker["last_run_complete"], name)
            self.assertFalse(any("keep-b" in e["path"] for e in marker["files"]), name)
            for e in marker["files"]:
                if e["sha256"]:                                              # manifest.json: no digest
                    self.assertTrue(RP.digest_matches(copy / e["path"], e["sha256"]), (name, e["path"]))
            if name.startswith("list"):                                      # the scope was taken out as stale
                self.assertFalse((copy / RP.chapter_md_rel("psalms", 9)).exists(), name)
            # the folder now verifies for a run with the same inputs
            code, _o, err = _run((["manifest", "--book", "psalms"] + (["--targum-dir", d] if kept else []))
                                 + ["--out", copy] + World.args())
            self.assertEqual(code, 0, (name, err))

    def _interrupted(self, argv):
        """``argv`` run in-process with the write of a compare chapter's JSON.gz failing for a full disk (ENOSPC,
        simulated): the run stops after writing that chapter's Markdown, as ``write_compare_book`` writes it
        first.  It exits 2 with one line and no traceback, deletes nothing and marks the folder incomplete."""
        orig = RP.ReportWriter.write_json

        def full_disk(w, rel, *a, **k):
            if str(rel).endswith("_Trilingual.json.gz"):
                raise OSError(errno.ENOSPC, "No space left on device (simulated)")
            return orig(w, rel, *a, **k)
        with mock.patch.object(RP.ReportWriter, "write_json", full_disk):
            code, _o, err = _run(argv)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(len(err.strip().splitlines()), 1, err)
        self.assertIn("error: the run stopped: [Errno %d] No space left on device (simulated) (OSError)"
                      % errno.ENOSPC, err)
        self.assertIn("is marked incomplete (run marker last_run_complete false; the files written so far are kept "
                      "and listed, nothing was deleted because of the failure): rerun `compare --book psalms "
                      "--chapter 9` with the same inputs and opt-ins to complete it, or use a fresh --out", err)
        return err

    @staticmethod
    def _targum_ab(d: Path) -> None:
        _sefaria_psalm9(d / "a.json", "Keep A", "SYNA")
        _sefaria_psalm9(d / "b.json", "Keep B", "SECRETB")
        _licence_manifest(d, {"kept": [{"path": "a.json", "licence": "CC-BY-SA"},
                                       {"path": "b.json", "licence": "CC-BY-SA"}], "excluded": []})

    @staticmethod
    def _quarantine_b(base: Path, d: Path) -> None:
        q = base / "q" / "05_Tier5_Quarantined"
        q.mkdir(parents=True)
        (d / "b.json").rename(q / "b.json")
        _licence_manifest(d, {"kept": [{"path": "a.json", "licence": "CC-BY-SA"}],
                              "excluded": [{"path": "b.json", "licence": "CC-BY-NC"}]})

    def test_an_interrupted_compare_is_refused_until_rewritten(self):
        """Round-3 blocker: an open compare stopped by a full disk after writing its chapter Markdown leaves a
        scope the run marker lists by its Markdown only, whose version rows name Targum record B by title.  B then
        leaves the Targum folder (moved to a Tier 5 folder, its row to excluded as CC-BY-NC).  The run marker says
        the run did not finish and ``manifest.json`` names what it was rewriting, so every command that does not
        rewrite that scope refuses and changes nothing, ``versions list --out`` included (round-3 code: kept and
        vouched for it, exit 0); ``all`` over the book and a rerun of that compare rewrite it."""
        base = _dir("c1_enospc")
        d = base / "tg"
        self._targum_ab(d)
        out = _out("c1_enospc")
        self._interrupted(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", out]
                          + World.args())
        md = RP.chapter_md_rel("psalms", 9)
        marker = RP.read_run_marker(out)
        self.assertFalse(marker["last_run_complete"])
        self.assertEqual([e["path"] for e in marker["files"] if e["scope"] == "compare:psalms:9"], [md])
        self.assertIn("Keep B", (out / md).read_text(encoding="utf-8"))
        self._quarantine_b(base, d)
        before = _tree_bytes(out)
        for argv in (["bridge", "build", "--targum-dir", d], ["manifest", "--book", "psalms", "--targum-dir", d],
                     ["versions", "list", "--targum-dir", d], ["compare", "--book", "psalms", "--chapter", "10",
                                                                "--targum-dir", d], ["bridge", "build"]):
            code, _o, err = _run(argv + ["--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            self.assertIn("the last run into this folder (`compare --book psalms --chapter 9`) stopped before it "
                          "finished (run marker: last_run_complete false), so 1 scope(s) it was rewriting may hold "
                          "files of both runs, and this run does not vouch for them: compare:psalms:9", err)
            if "--targum-dir" in argv:
                # the same kinds of input and opt-ins as the stopped run: its rerun is judged here and offered
                self.assertIn("To go on without deleting anything, any one of these: rerun `compare --book psalms "
                              "--chapter 9` with the same inputs and owner opt-ins as this run (the ones it was "
                              "given): it completes them; run `all --book psalms` with the same inputs and owner "
                              "opt-ins as this run", err)
            else:
                # given no input, the chapter rewritten without any Targum passes (judged here: the scope's
                # records cannot be read, and a rewrite settles it); the stopped command as it was run is not
                # needed then
                self.assertIn("To go on without deleting anything, any one of these: run `compare --book psalms "
                              "--chapter 9` with the same inputs and owner opt-ins as this run: it rewrites every "
                              "scope concerned; run `all --book psalms`", err)
                self.assertNotIn("exactly as it was run", err)
                bare = _dir("c1_enospc_bare") / "out"
                shutil.copytree(out, bare)
                code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", bare] + World.args())
                self.assertEqual(code, 0, err)
                self.assertNotIn("Keep B", _all_text(bare))
            self.assertNotIn(str(d), err)
            self.assertEqual(_tree_bytes(out), before, argv)
        # `all` over the book rewrites that scope (it claims it): not refused, and the record is gone
        copy = _dir("c1_enospc_all") / "out"
        shutil.copytree(out, copy)
        code, _o, err = _run(["all", "--book", "psalms", "--targum-dir", d, "--out", copy] + World.args())
        self.assertEqual(code, 0, err)
        self.assertNotIn("SECRETB", _all_text(copy))
        self.assertNotIn("Keep B", _all_text(copy))
        # the rerun offered clears it
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        self.assertNotIn("SECRETB", _all_text(out))
        self.assertNotIn("Keep B", _all_text(out))
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, 0, err)

    def test_an_interrupted_rerun_deletes_nothing_and_is_refused_until_completed(self):
        """Round-4 major: a compare rerun stopped by a full disk after rewriting the chapter Markdown.  Nothing is
        deleted (round-4 code removed the scope's earlier JSON files): they stay, listed with their digests, the
        Markdown is listed with its new digest, the run marker says the run did not finish and ``manifest.json``
        names the rerun.  Every listed file is there with a matching digest; a run that does not rewrite the scope
        refuses it (it may hold files of both runs) and changes nothing; the rerun completes the folder."""
        out = _out("c1_half")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        old_json = [RP.chapter_json_rel("psalms", 9), RP.section_rel(RP.compare_chapter_section_name("psalms", 9))]
        old = {rel: (out / rel).read_bytes() for rel in old_json}
        d = _dir("c1_half_tg") / "tg"
        self._targum_ab(d)                   # the rerun's Markdown differs: it has Targum rows
        argv = ["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", out] + World.args()
        self._interrupted(argv)
        self.assertIn("Keep B", (out / RP.chapter_md_rel("psalms", 9)).read_text(encoding="utf-8"))
        for rel in old_json:
            self.assertEqual((out / rel).read_bytes(), old[rel], rel)
        self.assertTrue((out / RP.chapter_md_rel("psalms", 9)).is_file())
        marker = RP.read_run_marker(out)
        self.assertFalse(marker["last_run_complete"])
        listed = {e["path"] for e in marker["files"]}
        self.assertTrue(set(old_json) <= listed, listed)
        for e in marker["files"]:
            self.assertTrue((out / e["path"]).is_file(), e["path"])
            if e["sha256"]:
                self.assertTrue(RP.digest_matches(out / e["path"], e["sha256"]), e["path"])
        journal = json.loads((out / RP.MANIFEST_NAME).read_bytes())[CLI.JOURNAL_KEY]
        self.assertEqual(journal["rerun"], "compare --book psalms --chapter 9")
        self.assertIn("compare:psalms:9", journal["claims"])
        before = _tree_bytes(out)
        code, _o, err = _run(["bridge", "build", "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("stopped before it finished", err)
        self.assertEqual(_tree_bytes(out), before)
        code, _o, err = _run(argv)
        self.assertEqual(code, 0, err)
        self.assertTrue(RP.read_run_marker(out)["last_run_complete"])
        self.assertNotIn(CLI.JOURNAL_KEY, json.loads((out / RP.MANIFEST_NAME).read_bytes()))
        for rel in old_json:
            self.assertTrue((out / rel).is_file(), rel)
        code, _o, err = _run(["bridge", "build", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, 0, err)

    def test_a_failure_that_changed_nothing_puts_the_folder_back(self):
        """A rerun that fails before it writes any byte that differs (here: its Markdown is identical, its JSON.gz
        write fails): the run marker and ``manifest.json`` are put back as they were, so the folder is byte for byte
        what it was and later runs go on; exit 2, one line, no traceback."""
        out = _out("c1_same")
        argv = ["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args()
        code, _o, err = _run(argv)
        self.assertEqual(code, 0, err)
        before = _tree_bytes(out)
        orig = RP.ReportWriter.write_json

        def full_disk(w, rel, *a, **k):
            if str(rel).endswith("_Trilingual.json.gz"):
                raise OSError(errno.ENOSPC, "No space left on device (simulated)")
            return orig(w, rel, *a, **k)
        with mock.patch.object(RP.ReportWriter, "write_json", full_disk):
            code, _o, err = _run(argv)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertNotIn("Traceback", err)
        self.assertIn("; nothing in %s was changed" % out, err)
        self.assertEqual(_tree_bytes(out), before)
        code, _o, err = _run(["bridge", "build", "--out", out] + World.args())
        self.assertEqual(code, 0, err)

    def test_a_failed_final_marker_write_still_names_the_rerun(self):
        """A rerun whose last write -- the run marker, after the run manifest replaced the journal -- fails: the
        folder is marked incomplete and the run manifest still names what the run claimed (``RUN_CLAIMS_KEY``), so
        later runs refuse only that scope and the rerun completes the folder (without it every scope of the folder
        would count as suspect and no rerun would be accepted)."""
        out = _out("c1_lastwrite")
        argv = ["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args()
        code, _o, err = _run(argv)
        self.assertEqual(code, 0, err)
        code, _o, err = self.cli(["versions", "list", "--hebps-zip", self.zip, "--accept-crosswire-pd-label", "--out",
                                  out, "--quiet"])
        self.assertEqual(code, 0, err)
        orig = RP.ReportWriter.write_marker

        def failing(w, *a, **k):
            if k.get("complete", a[0] if a else True):
                raise OSError(errno.ENOSPC, "No space left on device (simulated)")
            return orig(w, *a, **k)
        rerun = argv + ["--no-tvtms-opinion", "--hebps-zip", self.zip, "--accept-crosswire-pd-label"]
        with mock.patch.object(RP.ReportWriter, "write_marker", failing):
            code, _o, err = self.cli(rerun)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("is marked incomplete", err)
        self.assertFalse(RP.read_run_marker(out)["last_run_complete"])
        man = json.loads((out / RP.MANIFEST_NAME).read_bytes())
        self.assertEqual(man[CLI.RUN_CLAIMS_KEY]["claims"], ["compare:psalms:9"])
        before = _tree_bytes(out)
        code, _o, err = self.cli(["bridge", "build", "--hebps-zip", self.zip, "--accept-crosswire-pd-label", "--out",
                                  out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("so 1 scope(s) it was rewriting may hold files of both runs, and this run does not vouch for "
                      "them: compare:psalms:9", err)
        self.assertEqual(_tree_bytes(out), before)
        code, _o, err = self.cli(rerun)
        self.assertEqual(code, 0, err)
        self.assertTrue(RP.read_run_marker(out)["last_run_complete"])

    def test_a_scope_naming_no_record_is_judged_by_its_run_not_its_markdown(self):
        """An interrupted compare without any versional input leaves a scope with no version rows.  It is refused
        because its run did not finish (not because of what its Markdown might hold), whatever the later run is
        given; once the rerun completes it, a later ``bridge build`` goes on, given a Targum folder whose kept file
        cannot be loaded or given no versional input (round-3 code: refused, as if the scope named records)."""
        out = _out("c1_mdnorec")
        argv9 = ["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args()
        self._interrupted(argv9)
        d = _dir("c1_mdnorec_tg") / "tg"
        _sefaria_psalm9(d / "a.json", "Keep A", "SYNA")
        _licence_manifest(d, {"kept": [{"path": "a.json", "licence": "CC-BY-SA"}]})
        (d / "a.json").write_text(TRUNCATED, encoding="utf-8")
        before = _tree_bytes(out)
        for argv in (["bridge", "build", "--targum-dir", d], ["bridge", "build"]):
            code, _o, err = _run(argv + ["--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            self.assertIn("stopped before it finished", err)
            self.assertEqual(_tree_bytes(out), before, argv)
        code, _o, err = _run(argv9)
        self.assertEqual(code, 0, err)
        for argv in (["bridge", "build", "--targum-dir", d], ["bridge", "build"]):
            code, _o, err = _run(argv + ["--out", out] + World.args())
            self.assertEqual(code, 0, (argv, err))

    def test_a_record_id_another_source_now_takes_is_not_kept(self):
        """Round-3 blocker: Sefaria record ids follow load order.  Two Targum files share title and versionTitle:
        a/x.json (marker SECRETNC) loads first and takes the base id, b/x.json (open, OPENTXT) an id with its path.
        a/x.json then leaves (moved to a Tier 5 folder, its row to excluded as CC-BY-NC) and b/x.json alone takes
        the base id.  The export recorded the base id with a/x.json's sha256, so the run sees another source under
        that id: ``manifest`` and ``versions list --out`` refuse and change nothing (round-3 code: took the open
        record out and kept the SECRETNC one, under the base id, as open; ``versions list --out`` takes out only
        what the input says is not open, and the path-suffixed id is not that); ``versions import``, the rerun
        offered, rewrites the export from the input as it is now: SECRETNC is gone."""
        base = _dir("c1_idreuse")
        d = base / "tg"
        _sefaria_psalm9(d / "a" / "x.json", "Dup", "SECRETNC")
        _sefaria_psalm9(d / "b" / "x.json", "Dup", "OPENTXT")
        _licence_manifest(d, {"kept": [{"path": "a/x.json", "licence": "CC-BY-SA"},
                                       {"path": "b/x.json", "licence": "CC-BY-SA"}], "excluded": []})
        out = _out("c1_idreuse")
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        base_id = "sefaria-aramaic-targum-to-psalms--dup"
        ids = sorted(m["id"] for m in json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())["records"])
        self.assertEqual(len(ids), 2)
        self.assertEqual(ids[0], base_id)
        self.assertIn("SECRETNC", (out / RECORDS / (base_id + ".json")).read_text(encoding="utf-8"))
        q = base / "q" / "05_Tier5_Quarantined"
        q.mkdir(parents=True)
        (d / "a").rename(q / "a")
        _licence_manifest(d, {"kept": [{"path": "b/x.json", "licence": "CC-BY-SA"}],
                              "excluded": [{"path": "a/x.json", "licence": "CC-BY-NC"}]})
        before = _tree_bytes(out)
        for argv in (["manifest", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args(),
                     ["versions", "list", "--targum-dir", d, "--out", out, "--quiet"]):
            code, _o, err = _run(argv)
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("%s: the licence manifest of the Targum folder given lists its source (a/x.json) as left "
                          "out" % base_id, err)
            self.assertIn("%s: its source (b/x.json) now loads under another id, %s (same-titled Targum files get "
                          "their ids in load order), so earlier output names it under an id that is no longer its "
                          "own" % (ids[1], base_id), err)
            self.assertIn("run `versions import` with the current inputs: it rewrites the record export and the "
                          "versions summary", err)
            self.assertEqual(_tree_bytes(out), before)
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertEqual([m["id"] for m in json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())["records"]],
                         [base_id])
        self.assertNotIn("SECRETNC", _all_text(out))
        self.assertIn("OPENTXT", (out / RECORDS / (base_id + ".json")).read_text(encoding="utf-8"))
        ledger = json.loads((out / CLI.LEDGER_REL).read_bytes())["records"]
        self.assertEqual(sorted(ledger), [base_id])
        self.assertEqual(ledger[base_id]["source"], "b/x.json")
        self.assertTrue(RP.read_run_marker(out)["last_run_complete"])
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, 0, err)

    def test_a_reused_id_with_no_sha256_recorded_is_not_kept(self):
        """The id-reuse case with no sha256 left in the run manifest (no records export; a later ``bridge build``
        rewrote manifest.json without version inputs): the record ledger carries each id's source forward.
        Chapter 9 is compared while only a/x.json (SECRETNC) is in the Targum folder, so it names a's record under
        the base id only.  b/x.json (open; same title and versionTitle) is added and chapter 10 compared: it names
        both, b's with a path suffix.  a/x.json then leaves and b/x.json takes the base id.  Chapter 9 is not kept
        (round-4 code: kept when the ids happened to line up; SECRETNC with it): ``manifest`` and ``versions list
        --out`` refuse and change nothing, the compare rerun offered rewrites both chapters without SECRETNC."""
        base = _dir("c1_idreuse_nosha")
        d = base / "tg"
        for rel, marker in (("a/x.json", "SECRETNC"), ("b/x.json", "OPENTXT")):
            f = d / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            text = [[] for _ in range(8)] + [["%s %d %d" % (marker, c, v) for v in range(1, 19)] for c in (9, 10)]
            f.write_text(json.dumps({"title": "Aramaic Targum to Psalms", "language": "he", "versionTitle": "Dup",
                                     "license": "CC-BY-SA", "versionSource": "https://example.org/synthetic",
                                     "text": text}), encoding="utf-8")
        held_b = d.parent / "b_later"
        (d / "b").rename(held_b)
        _licence_manifest(d, {"kept": [{"path": "a/x.json", "licence": "CC-BY-SA"}], "excluded": []})
        out = _out("c1_idreuse_nosha")
        base_id = "sefaria-aramaic-targum-to-psalms--dup"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        held_b.rename(d / "b")
        _licence_manifest(d, {"kept": [{"path": "a/x.json", "licence": "CC-BY-SA"},
                                       {"path": "b/x.json", "licence": "CC-BY-SA"}], "excluded": []})
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "10", "--targum-dir", d, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        sec = {c: sorted(json.loads((out / RP.section_rel(RP.compare_chapter_section_name("psalms", c)))
                                    .read_bytes())["data"]["version_records"]) for c in (9, 10)}
        self.assertEqual(sec, {9: [base_id], 10: [base_id, base_id + "--b-x"]})
        self.assertIn("SECRETNC", (out / RP.chapter_md_rel("psalms", 9)).read_text(encoding="utf-8"))
        code, _o, err = _run(["bridge", "build", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assertNotIn(base_id, (out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))   # no sha256 left
        q = base / "q" / "05_Tier5_Quarantined"
        q.mkdir(parents=True)
        (d / "a").rename(q / "a")
        _licence_manifest(d, {"kept": [{"path": "b/x.json", "licence": "CC-BY-SA"}],
                              "excluded": [{"path": "a/x.json", "licence": "CC-BY-NC"}]})
        ledger = json.loads((out / CLI.LEDGER_REL).read_bytes())["records"]
        self.assertEqual({k: v["source"] for k, v in ledger.items()},
                         {base_id: "a/x.json", base_id + "--b-x": "b/x.json"})
        before = _tree_bytes(out)
        for argv in (["manifest", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args(),
                     ["versions", "list", "--targum-dir", d, "--out", out, "--quiet"]):
            code, _o, err = _run(argv)
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("compare:psalms:9: %s)" % base_id, err)
            self.assertIn("%s: the licence manifest of the Targum folder given lists its source (a/x.json) as left "
                          "out" % base_id, err)
            self.assertIn("%s--b-x: its source (b/x.json) now loads under another id" % base_id, err)
            self.assertIn("run `compare --book psalms --chapter 9,10` with the current inputs", err)
            self.assertEqual(_tree_bytes(out), before)
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9,10", "--targum-dir", d, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        self.assertNotIn("SECRETNC", _all_text(out))
        self.assertIn("OPENTXT", _all_text(out))
        self.assertTrue(RP.read_run_marker(out)["last_run_complete"])
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, 0, err)

    def test_a_reused_id_after_a_run_without_version_inputs_is_refused(self):
        """Round-4 blocker: a/x.json (SECRETNC) is compared under the base id; ``bridge build`` then rewrites
        manifest.json, which names no record (round-4 code: no sha256 was left anywhere); a/x.json leaves for a Tier
        5 folder and a new same-titled b/x.json (OPENTXT) takes the base id.  The record ledger, carried unchanged
        through ``bridge build``, still ties the id to a/x.json: the Targum folder given holds none of the sources
        earlier output was built from, so every command refuses and changes nothing -- ``versions list --out``,
        ``all`` and the rerun of that compare included (round-4 code: exit 0, SECRETNC kept as open).  A fresh
        --out works; the source restored, the folder verifies again."""
        base = _dir("c1_ledger")
        d = base / "tg"
        _sefaria_psalm9(d / "a" / "x.json", "Dup", "SECRETNC")
        out = _out("c1_ledger")
        base_id = "sefaria-aramaic-targum-to-psalms--dup"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        ledger0 = (out / CLI.LEDGER_REL).read_bytes()
        entry = json.loads(ledger0)["records"][base_id]
        self.assertTrue(entry["source"].endswith("tg/a/x.json"), entry)
        self.assertEqual((entry["input"], entry["kind"], entry["version_title"], entry["sha256"]),
                         ("targum_dir", "sefaria", "Dup",
                          hashlib.sha256((d / "a" / "x.json").read_bytes()).hexdigest()))
        listed = {e["path"]: e for e in RP.read_run_marker(out)["files"]}
        self.assertEqual(listed[CLI.LEDGER_REL]["scope"], RP.SCOPE_RUN)
        code, _o, err = _run(["bridge", "build", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assertNotIn(base_id, (out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertEqual((out / CLI.LEDGER_REL).read_bytes(), ledger0)          # carried forward as it was
        q = base / "q" / "05_Tier5_Quarantined"
        q.mkdir(parents=True)
        (d / "a").rename(q / "a")
        _sefaria_psalm9(d / "b" / "x.json", "Dup", "OPENTXT")
        before = _tree_bytes(out)
        for argv in (["manifest", "--book", "psalms"], ["versions", "list"], ["all", "--book", "psalms"],
                     ["compare", "--book", "psalms", "--chapter", "9"],
                     ["compare", "--book", "psalms", "--chapter", "10"]):
            code, _o, err = _run(argv + ["--targum-dir", d, "--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            self.assertIn("compare:psalms:9: %s" % base_id, err)
            self.assertIn("%s: the Targum folder given holds none of the sources earlier output was built from"
                          % base_id, err)
            self.assertIn("This open run cannot check them all", err)
            self.assertIn("use a fresh --out", err)
            self.assertEqual(_tree_bytes(out), before, argv)
        self.assertIn("SECRETNC", (out / RP.chapter_md_rel("psalms", 9)).read_text(encoding="utf-8"))
        fresh = _out("c1_ledger_fresh")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", fresh]
                             + World.args())
        self.assertEqual(code, 0, err)
        self.assertIn("OPENTXT", _all_text(fresh))
        self.assertNotIn("SECRETNC", _all_text(fresh))
        # the source restored where it was: a/x.json loads first again and takes the base id with its sha256
        (q / "a").rename(d / "a")
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, 0, err)

    def test_a_changed_or_missing_record_ledger_is_refused(self):
        """The record ledger is listed by the run marker with its sha256: changed, every later run refuses it like
        any changed output file; gone, a run cannot tell which source earlier output was built from, so it refuses
        every scope naming a record it does not rewrite; nothing is written either way.  Restored, the folder
        verifies; or a rerun of the scopes concerned rebuilds them (and the ledger) from the inputs as they are."""
        d = _dir("c1_ledger_edit") / "tg"
        _sefaria_psalm9(d / "x.json", "Good", "OPENTXT")
        out = _out("c1_ledger_edit")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        ledger = out / CLI.LEDGER_REL
        good = ledger.read_bytes()
        ledger.write_bytes(good.replace(b'"sha256": "', b'"sha256": "0'))
        before = _tree_bytes(out)
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn(CLI.LEDGER_REL, err)
        self.assertEqual(_tree_bytes(out), before)
        ledger.unlink()
        before = _tree_bytes(out)
        for argv in (["manifest", "--book", "psalms"], ["versions", "list"]):
            code, _o, err = _run(argv + ["--targum-dir", d, "--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            self.assertIn("sefaria-aramaic-targum-to-psalms--good: the folder's record ledger (%s) is listed by the "
                          "run marker but missing, so this run cannot tell which source earlier output was built from"
                          % CLI.LEDGER_REL, err)
            self.assertIn("run `compare --book psalms --chapter 9` with the current inputs", err)
            self.assertEqual(_tree_bytes(out), before, argv)
        copy = _dir("c1_ledger_edit_rerun") / "out"
        shutil.copytree(out, copy)
        ledger.write_bytes(good)
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", copy]
                             + World.args())
        self.assertEqual(code, 0, err)
        self.assertEqual((copy / CLI.LEDGER_REL).read_bytes(), good)

    def test_a_locked_file_stops_a_rerun_without_deleting_and_the_scope_is_refused(self):
        """Round-4 blocker: a rerun of an open compare with the HebPs opt-in stops because the earlier chapter
        JSON.gz is held open by another program (a Windows sharing violation, simulated: writing and removing that
        one file raise PermissionError).  It exits 2 with one line, deletes nothing (round-4 code removed what it
        could and left new Markdown beside old JSON) and marks the folder incomplete.  With the opt-in withdrawn,
        ``compare`` of another chapter, ``versions list --out`` and ``manifest`` refuse that scope and change nothing
        (round-4 code: exit 0, the opt-in-only text kept and vouched for); the rerun without the opt-in rewrites it."""
        out = _out("c1_lock")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        old = {rel: (out / rel).read_bytes() for rel in (RP.chapter_json_rel("psalms", 9),
                                                         RP.section_rel(RP.compare_chapter_section_name("psalms", 9)))}
        lock = Path(RP.chapter_json_rel("psalms", 9)).name
        write_bytes, unlink = Path.write_bytes, Path.unlink

        def locked_write(p, data):
            if p.name == lock:
                raise PermissionError(errno.EACCES, "being used by another process (simulated)", str(p))
            return write_bytes(p, data)

        def locked_unlink(p, *a, **k):
            if p.name == lock:
                raise PermissionError(errno.EACCES, "being used by another process (simulated)", str(p))
            return unlink(p, *a, **k)
        with mock.patch.object(Path, "write_bytes", locked_write), mock.patch.object(Path, "unlink", locked_unlink):
            code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9", "--hebps-zip", self.zip,
                                      "--accept-crosswire-pd-label", "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertNotIn("Traceback", err)
        self.assertTrue(err.startswith("refused: "), err)
        self.assertIn("is marked incomplete", err)
        self.assertIn("nothing was deleted because of the failure", err)
        for rel, data in old.items():
            self.assertEqual((out / rel).read_bytes(), data, rel)
        self.assertIn("HEBPSTEXT", (out / RP.chapter_md_rel("psalms", 9)).read_text(encoding="utf-8"))
        marker = RP.read_run_marker(out)
        self.assertFalse(marker["last_run_complete"])
        for e in marker["files"]:
            if e["sha256"]:
                self.assertTrue(RP.digest_matches(out / e["path"], e["sha256"]), e["path"])
        before = _tree_bytes(out)
        for argv in (["compare", "--book", "psalms", "--chapter", "10", "--hebps-zip", self.zip],
                     ["versions", "list", "--hebps-zip", self.zip], ["manifest", "--book", "psalms"]):
            code, _o, err = self.cli(argv + ["--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            self.assertIn("stopped before it finished (run marker: last_run_complete false), so 1 scope(s) it was "
                          "rewriting may hold files of both runs, and this run does not vouch for them: "
                          "compare:psalms:9", err)
            self.assertEqual(_tree_bytes(out), before, argv)
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9", "--hebps-zip", self.zip,
                                  "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assertNotIn("HEBPSTEXT", _all_text(out))
        self.assertTrue(RP.read_run_marker(out)["last_run_complete"])

    def test_a_scope_whose_record_naming_json_is_deleted_is_refused(self):
        """Round-4 blocker: the versions summary, the witness manifest or the quotation index deleted (their
        Markdown and section left, which do not name the record by id): every run that does not rewrite that scope
        refuses, names the missing file and changes nothing -- ``bridge build`` with no versional input included
        (round-4 code: exit 0, the Markdown's open HebPs row kept and the marker forgot the file); the rerun of
        that scope without the opt-in rewrites it without the record."""
        zipped = ["--hebps-zip", self.zip]
        cases = (("versions", RP.VERSIONS_JSON, ["versions", "list"] + zipped + ["--accept-crosswire-pd-label"],
                  ["versions", "list"] + zipped),
                 ("witnesses", RP.WITNESS_JSON, ["manifest", "--book", "psalms"] + zipped
                  + ["--accept-crosswire-pd-label"], ["manifest", "--book", "psalms"] + zipped))
        for scope, rel, first, rerun in cases:
            out = _out("c1_gone_" + scope)
            code, _o, err = self.cli(first + ["--out", out] + World.args())
            self.assertEqual(code, 0, (scope, err))
            self.assertIn(HEBPS_ID, _all_text(out))
            (out / rel).unlink()
            before = _tree_bytes(out)
            for argv in (["bridge", "build"], ["compare", "--book", "psalms", "--chapter", "10"] + zipped):
                code, _o, err = self.cli(argv + ["--out", out] + World.args())
                self.assertEqual(code, CLI.EXIT_USAGE, (scope, argv, err))
                self.assertIn("1 earlier scope(s) are incomplete -- the run marker lists files that are gone -- so "
                              "this run cannot check what they hold and does not vouch for them: %s: %s is missing"
                              % (scope, rel), err)
                self.assertEqual(_tree_bytes(out), before, (scope, argv))
            code, _o, err = self.cli(rerun + ["--out", out] + World.args())
            self.assertEqual(code, 0, (scope, err))
            self.assertTrue((out / rel).is_file(), scope)
            self.assertNotIn(HEBPS_ID, _all_text(out), scope)
        # the quotation index (synthetic, as an opted-in run writes it): its JSON.gz gone
        out = _out("c1_gone_quotations")
        w = RP.ReportWriter(out, True, claims=["quotations"])
        w.scope = "quotations"
        w.write_json(RP.QUOTATIONS_JSON, {"records": [{"hebps": [{"version_id": HEBPS_ID, "text": "HEBPSTEXT q"}]}]},
                     "quotations_json_gz", gz=True, compact=True)
        w.write_text(RP.QUOTATIONS_MD, "Latin iuxta Hebraeos (%s; Public Domain - open): HEBPSTEXT q\n" % HEBPS_ID,
                     "quotations_md")
        w.scope = RP.SCOPE_RUN
        w.write_json(CLI.LEDGER_REL, {"schema": CLI.LEDGER_SCHEMA, "records": {HEBPS_ID: self._ledger_entry()}},
                     "record_ledger")
        w.write_marker()
        (out / RP.QUOTATIONS_JSON).unlink()
        before = _tree_bytes(out)
        code, _o, err = self.cli(["bridge", "build", "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("quotations: %s is missing" % RP.QUOTATIONS_JSON, err)
        self.assertEqual(_tree_bytes(out), before)

    def test_take_out_needs_positive_knowledge(self):
        """Round-4 major: ``versions list --out`` and ``all`` take earlier output out only when the input they load
        says a record is not open.  Given (a) an empty Targum folder, (b) the record's file cut short, (c) a licence
        manifest that cannot be parsed or (d) the file corrected in place, they refuse (exit 2) and change nothing
        (round-4 code: exit 0, the chapter and the record removed); the message names the non-destructive steps."""
        base = _dir("c1_pos")
        d = base / "tg"
        _sefaria_psalm9(d / "x.json", "Good", "OPENTXT")
        good = (d / "x.json").read_bytes()
        out = _out("c1_pos")
        rid = "sefaria-aramaic-targum-to-psalms--good"
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        before = _tree_bytes(out)
        empty = base / "empty"
        empty.mkdir()

        def cut():
            (d / "x.json").write_bytes(good[:120])

        def broken():
            (d / "LICENCE_MANIFEST.json").write_text('{"kept": [{"path": "x.json", "licence": "CC-BY-SA",}]}',
                                                     encoding="utf-8")

        def updated():
            _sefaria_psalm9(d / "x.json", "Good", "OPENTXT2")
        for name, folder, change, why in (
                ("empty", empty, None, "%s: the Targum folder given loads no version file, so this run cannot check it"
                 % rid),
                ("cut", d, cut, "could not be read"),
                ("broken", d, broken, "%s: this run loads it as local_only only because the input cannot be trusted "
                 "(manifest_unreadable_or_invalid), so it cannot check whether it is still open" % rid),
                ("updated", d, updated, "was changed in place")):
            if change is not None:
                change()
            for argv in (["versions", "list", "--targum-dir", folder, "--out", out, "--quiet"],
                         ["all", "--book", "psalms", "--targum-dir", folder, "--out", out] + World.args()):
                if name == "updated" and argv[0] == "all":
                    continue                     # it rewrites the folder from the source as it is (below)
                code, _o, err = _run(argv)
                self.assertEqual(code, CLI.EXIT_USAGE, (name, argv, err))
                self.assertIn(why, err, name)
                self.assertIn("(nothing was written)", err, name)
                self.assertNotIn("run `versions list --out` or `all` on this folder with the same inputs", err, name)
                self.assertEqual(_tree_bytes(out), before, (name, argv))
            (d / "x.json").write_bytes(good)
            if (d / "LICENCE_MANIFEST.json").exists():
                (d / "LICENCE_MANIFEST.json").unlink()
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        # the source corrected in place (a refresh): the advice names the one command that settles the folder, and
        # it does -- `all` claims the records export and rewrites it with every scope naming the record
        updated()
        code, _o, err = _run(["versions", "list", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("run `all --book psalms` with the current inputs: it rewrites every scope that holds them and "
                      "the record export (it rewrites whole books: the whole of psalms, where this folder holds "
                      "chapter(s) 9; after it, chapter-only runs (`compare --chapter`) of psalms into this folder are "
                      "refused -- use a fresh --out for those)", err)
        code, _o, err = _run(["all", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assertIn("OPENTXT2", _all_text(out))
        now = hashlib.sha256((d / "x.json").read_bytes()).hexdigest()
        ledger = json.loads((out / CLI.LEDGER_REL).read_bytes())["records"]
        self.assertEqual(ledger[rid]["sha256"], now)
        index = json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())["records"]
        self.assertEqual([(m["id"], m["sha256"]) for m in index], [(rid, now)])
        code, _o, err = _run(["versions", "list", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)

    def test_every_record_names_the_input_it_comes_from(self):
        """``_record_input``: every known SWORD module's record id names its option and environment variable (so a
        refusal can say which input to give), a Sefaria id names the Targum folder, an unknown id none."""
        for module, prof in R.KNOWN_MODULES.items():
            inp = CLI._record_input(prof["id"])
            self.assertIsNotNone(inp, module)
            self.assertTrue(inp[1].startswith("--") and inp[2].startswith("CTS_TRILINGUAL_"), (module, inp))
        self.assertEqual(CLI._record_input("sefaria-x--y")[1:3], ("--targum-dir", "CTS_TRILINGUAL_TARGUM_DIR"))
        self.assertIsNone(CLI._record_input("sword-not-a-known-module"))

    def test_unloadable_inputs_stop_bridge_and_english_only_where_records_are_named(self):
        """``bridge build`` with a Targum folder whose kept file is truncated: into a folder whose earlier output
        names a record it is refused (exit 2: the check cannot be made, the message says why and what works),
        into a fresh folder or one whose output names no record it goes on (round-2 code: exit 3 only when --out
        held earlier output, whatever it held)."""
        d = _dir("p6_tg") / "tg"
        _sefaria_psalm9(d / "a.json", "Keep A", "SYNA")
        _licence_manifest(d, {"kept": [{"path": "a.json", "licence": "CC-BY-SA"}]})
        named = _out("p6_named")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", d, "--out", named]
                             + World.args())
        self.assertEqual(code, 0, err)
        plain = _out("p6_plain")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", plain] + World.args())
        self.assertEqual(code, 0, err)
        (d / "a.json").write_text(TRUNCATED, encoding="utf-8")
        before = _tree_bytes(named)
        code, _o, err = _run(["bridge", "build", "--targum-dir", d, "--out", named] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("names version records, and this open run cannot check whether it holds them open: the "
                      "versional inputs given cannot be loaded", err)
        self.assertIn("use a fresh --out", err)
        self.assertEqual(_tree_bytes(named), before)
        for out in (plain, _out("p6_fresh")):
            code, _o, err = _run(["bridge", "build", "--targum-dir", d, "--out", out] + World.args())
            self.assertEqual(code, 0, (out, err))
        # a command that uses the inputs still stops on them (exit 3)
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", d, "--out", plain] + World.args())
        self.assertEqual(code, CLI.EXIT_MISSING, err)

    def test_english_reports_of_a_withdrawn_opt_in_are_not_kept(self):
        """English reports an open run wrote under ``CTS_TRILINGUAL_ENGLISH_OPEN=1``: a later open run without the
        opt-in refuses the folder, ``versions list --out`` and ``all`` given the English folder take them out, and
        with the opt-in held they stay (base code: kept and vouched for by every later open run).  Without the
        English folder no run can check them: every command refuses, ``all`` and ``versions list --out`` included,
        and offers giving the folder first."""
        eng = _dir("p8_english")
        (eng / "Psalms.txt").write_text(ENGLISH_PSALMS, encoding="utf-8")
        opt_in = {"CTS_TRILINGUAL_ENGLISH_OPEN": "1"}
        out = _out("p8")
        code, _o, err = _run(["english", "--book", "psalms", "--english-dir", eng, "--out", out] + World.args(),
                             env=opt_in)
        self.assertEqual(code, 0, err)
        md = out / RP.english_rel("psalms", "md")
        self.assertTrue(md.is_file())
        before = _tree_bytes(out)
        for argv in (["compare", "--book", "psalms", "--chapter", "9", "--english-dir", eng],
                     ["compare", "--book", "psalms", "--chapter", "9"], ["bridge", "build"], ["versions", "list"],
                     ["all", "--book", "psalms"]):
            code, _o, err = _run(argv + ["--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            self.assertIn("1 earlier English report scope(s) whose Saints English this open run %s (english:psalms: "
                          % ("does not hold open" if "--english-dir" in argv else "cannot check"), err)
            if "--english-dir" not in argv:
                self.assertIn("this run is not given the Saints English folder (--english-dir or "
                              "CTS_TRILINGUAL_ENGLISH_DIR)", err)
                self.assertIn("To go on without deleting anything, any one of these: give this run the inputs the "
                              "earlier runs used (--english-dir or CTS_TRILINGUAL_ENGLISH_DIR) and repeat the opt-in "
                              "(CTS_TRILINGUAL_ENGLISH_OPEN=1) and run again", err)
            self.assertEqual(_tree_bytes(out), before, argv)
        self.assertIn("if the owner still accepts it, repeat the opt-in (CTS_TRILINGUAL_ENGLISH_OPEN=1) and run "
                      "again", _run(["compare", "--book", "psalms", "--chapter", "9", "--english-dir", eng, "--out",
                                     out] + World.args())[2])
        # U3: `english --book psalms` is offered only while this run holds the English source open; without the
        # opt-in it would itself be refused (the source is local_only), so `all --book psalms` is offered -- and
        # passes (on a copy)
        err = _run(["compare", "--book", "psalms", "--chapter", "9", "--english-dir", eng, "--out", out]
                   + World.args())[2]
        self.assertNotIn("`english --book psalms`", err)
        self.assertIn("run `all --book psalms` with the current inputs", err)
        code, _o, err2 = _run(["english", "--book", "psalms", "--english-dir", eng, "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err2)
        self.assertEqual(_tree_bytes(out), before)
        copy = _dir("p8_u3") / "out"
        shutil.copytree(out, copy)
        code, _o, err2 = _run(["all", "--book", "psalms", "--english-dir", eng, "--out", copy] + World.args())
        self.assertEqual(code, 0, err2)
        # the opt-in held: the reports stay
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--english-dir", eng, "--out", out]
                             + World.args(), env=opt_in)
        self.assertEqual(code, 0, err)
        self.assertTrue(md.is_file())
        for name, argv in (("list", ["versions", "list", "--english-dir", eng]),
                           ("all", ["all", "--book", "psalms", "--english-dir", eng])):
            copy = _dir("p8_" + name) / "out"
            shutil.copytree(out, copy)
            code, _o, err = _run(argv + ["--out", copy] + World.args())
            self.assertEqual(code, 0, (name, err))
            self.assertFalse((copy / RP.english_rel("psalms", "md")).exists(), name)
            self.assertFalse((copy / RP.english_rel("psalms", "json.gz")).exists(), name)
            self.assertFalse((copy / RP.section_rel(RP.english_section_name("psalms"))).exists(), name)
            self.assertFalse("English source: `" in _all_text(copy), name)
            self.assertTrue(RP.read_run_marker(copy)["last_run_complete"], name)

    def test_a_legacy_export_naming_skipped_files_is_rewritten_or_refused(self):
        """An open records export written before open exports stopped naming skipped input files (simulated:
        ``_open_export_dict`` switched off for the import): a run that does not rewrite it refuses (``versions
        import`` is offered), ``versions list --out`` rewrites the notes of the unchanged files, and then no open
        file names the skipped file (round-2 code: kept and vouched for)."""
        d = _dir("p7_tg") / "tg"
        _sefaria_psalm9(d / "a.json", "Keep A", "SYNA")
        (d / "NCSECRET.json").write_text(TRUNCATED, encoding="utf-8")
        out = _out("p7")
        with mock.patch.object(R, "_open_export_dict", lambda x: x):
            code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("NCSECRET", _all_text(out / RECORDS))
        before = _tree_bytes(out)
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("written before open exports stopped naming the input folder's skipped files", err)
        self.assertIn("run `versions import` with the current inputs: it rewrites the record export", err)
        self.assertIn("run `versions list --out` or `all` on this folder with the same inputs and opt-ins as this run: "
                      "they rewrite the export's notes (only unchanged files)", err)
        self.assertEqual(_tree_bytes(out), before)
        code, _o, err = _run(["versions", "list", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("rewriting the notes of the earlier open records export", err)
        self.assertNotIn("NCSECRET", _all_text(out))
        index = json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())
        self.assertEqual(len(index["records"]), 1)
        self.assertIn("1 other JSON file(s) of the input folder were skipped", " ".join(index["records"][0]["notes"]))
        em = R.read_export_marker(out / RECORDS)
        for f in em["files"]:
            self.assertEqual(f["sha256"], hashlib.sha256((out / RECORDS / f["name"]).read_bytes()).hexdigest())
        marker = RP.read_run_marker(out)
        self.assertTrue(marker["last_run_complete"])
        for e in marker["files"]:
            if e["sha256"]:
                self.assertEqual(e["sha256"], hashlib.sha256((out / e["path"]).read_bytes()).hexdigest(), e["path"])
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", d, "--out", out] + World.args())
        self.assertEqual(code, 0, err)


class WithdrawRecordsTests(unittest.TestCase):
    """``registry.withdraw_records``: only unchanged regular files, the export's own mode, LF-only rewrite."""

    @classmethod
    def setUpClass(cls):
        cls.a, cls.b, cls.nc = _tsv_records()

    def test_withdraw(self):
        d = _dir("wd") / "exp"
        R.write_records([self.a, self.b], d)
        res = R.withdraw_records(d, ["rec-b"])
        self.assertEqual(res["removed"], ["rec-b.json"])
        self.assertFalse((d / "rec-b.json").exists())
        self.assertEqual([n for n, _m in R.export_index(d)], ["rec-a.json"])
        marker = R.read_export_marker(d)
        self.assertEqual({f["name"] for f in marker["files"]}, {"rec-a.json", R.INDEX_NAME})
        for f in marker["files"]:
            self.assertEqual(f["sha256"], hashlib.sha256((d / f["name"]).read_bytes()).hexdigest())
        for p in d.iterdir():
            self.assertNotIn(b"\r", p.read_bytes(), p.name)
        self.assertEqual(R.withdraw_records(d, ["no-such-record"]), {"removed": [], "written": []})
        # a later export over the withdrawn one is accepted
        R.write_records([self.a, self.b], d)
        self.assertTrue((d / "rec-b.json").exists())

    def test_changed_file_or_wrong_mode_is_refused_and_nothing_removed(self):
        d = _dir("wd_changed") / "exp"
        R.write_records([self.a, self.b], d)
        (d / "rec-b.json").write_bytes((d / "rec-b.json").read_bytes() + b" ")
        before = _tree_bytes(d)
        with self.assertRaises(R.ExportIsolationError):
            R.withdraw_records(d, ["rec-b"])
        self.assertEqual(_tree_bytes(d), before)
        with self.assertRaises(R.ExportIsolationError):
            R.withdraw_records(d, ["rec-a"], open_only=False)
        self.assertEqual(_tree_bytes(d), before)

    def test_survivors_of_a_legacy_crlf_export_are_lf_and_match_the_marker(self):
        """A legacy export converted to CR LF throughout, then one record withdrawn: the record kept is rewritten as
        the LF bytes the marker recorded, and every digest of the new marker matches its file (round-2 code: the
        survivor stayed CR LF under its old LF digest).  A survivor changed in another way stops the withdrawal
        before anything changes."""
        d = _dir("wd_crlf") / "exp"
        R.write_records([self.a, self.b], d)
        lf = (d / "rec-a.json").read_bytes()
        for p in d.iterdir():
            p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        res = R.withdraw_records(d, ["rec-b"])
        self.assertEqual(res["removed"], ["rec-b.json"])
        self.assertIn(d / "rec-a.json", res["written"])
        self.assertEqual((d / "rec-a.json").read_bytes(), lf)
        for p in d.iterdir():
            self.assertNotIn(b"\r", p.read_bytes(), p.name)
        for f in R.read_export_marker(d)["files"]:
            self.assertEqual(f["sha256"], hashlib.sha256((d / f["name"]).read_bytes()).hexdigest(), f["name"])
        # a survivor that changed beyond its line ends
        d2 = _dir("wd_crlf_changed") / "exp"
        R.write_records([self.a, self.b], d2)
        (d2 / "rec-a.json").write_bytes((d2 / "rec-a.json").read_bytes().replace(b"alpha", b"ALPHA"))
        before = _tree_bytes(d2)
        with self.assertRaises(R.ExportIsolationError) as cm:
            R.withdraw_records(d2, ["rec-b"])
        self.assertIn("rec-a.json (changed since the export marker recorded it)", str(cm.exception))
        self.assertEqual(_tree_bytes(d2), before)

    def test_survivors_of_a_genuine_legacy_crlf_export_are_rewritten_as_lf(self):
        """Round-4 minor: an export the old code wrote on Windows -- CR LF files whose export marker records their raw
        CR LF digests (not an LF export converted later) -- then one record withdrawn: the survivor, the index and
        the marker are LF, every digest of the new marker matches its file, and the survivor is among the files
        written (the run marker registers it)."""
        d = _dir("wd_crlf_genuine") / "exp"
        R.write_records([self.a, self.b], d)
        lf = (d / "rec-a.json").read_bytes()
        mpath = d / R.EXPORT_MARKER
        marker = json.loads(mpath.read_bytes())
        for p in d.iterdir():
            if p.name != R.EXPORT_MARKER:
                p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        for f in marker["files"]:
            f["sha256"] = hashlib.sha256((d / f["name"]).read_bytes()).hexdigest()
        mpath.write_bytes(json.dumps(marker, indent=1).encode("utf-8").replace(b"\n", b"\r\n"))
        self.assertIn(b"\r\n", (d / "rec-a.json").read_bytes())
        res = R.withdraw_records(d, ["rec-b"])
        self.assertEqual(res["removed"], ["rec-b.json"])
        self.assertIn(d / "rec-a.json", res["written"])
        self.assertEqual((d / "rec-a.json").read_bytes(), lf)
        for p in d.iterdir():
            self.assertNotIn(b"\r", p.read_bytes(), p.name)
        for f in R.read_export_marker(d)["files"]:
            self.assertEqual(f["sha256"], hashlib.sha256((d / f["name"]).read_bytes()).hexdigest(), f["name"])

    def test_a_clashing_name_survives_a_withdrawal(self):
        """Two ids with one safe name (``syn/a``, ``syn_a``): ``syn_a.json`` and ``syn_a_2.json``.  After the first is
        taken out, the export still reads (round-1 code: 'does not match its marker', every later run refused)."""
        tsv = _dir("clash")
        (tsv / "x.tsv").write_text("#licence: CC0\n#numbering: KJV\nJohn 1:1\tclash words\n", encoding="utf-8")
        recs = [R.load_version(tsv / "x.tsv", record_id=i) for i in ("syn/a", "syn_a")]
        d = _dir("wd_clash") / "exp"
        R.write_records(recs, d)
        self.assertEqual([(n, m["id"]) for n, m in R.export_index(d)],
                         [("syn_a.json", "syn/a"), ("syn_a_2.json", "syn_a")])
        R.withdraw_records(d, ["syn/a"])
        self.assertEqual([(n, m["id"]) for n, m in R.export_index(d)], [("syn_a_2.json", "syn_a")])
        self.assertEqual(sorted(p.name for p in d.iterdir()), sorted([R.EXPORT_MARKER, R.INDEX_NAME, "syn_a_2.json"]))
        res = R.withdraw_records(d, ["syn_a"])
        self.assertEqual(res["removed"], ["syn_a_2.json"])
        self.assertEqual(R.export_index(d), [])


# =====================================================================================================
# C2 / C6: the Targum folder -- kept files absent or truncated, unreadable files, licence-manifest problems
# =====================================================================================================

class TargumFolderTests(unittest.TestCase):

    def kept_folder(self) -> Path:
        d = _dir("c2_kept") / "targums"
        _sefaria(d / "a.json", "Kept A", "CC-BY-SA")
        (d / "b.json").write_text(TRUNCATED, encoding="utf-8")
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps(
            {"kept": [{"path": "a.json", "licence": "CC-BY-SA"}, {"path": "b.json", "licence": "CC-BY-SA"}]}),
            encoding="utf-8")
        return d

    def test_a_truncated_kept_file_is_a_missing_input(self):
        d = self.kept_folder()
        code, _o, err = _run(["versions", "list", "--targum-dir", d])
        self.assertEqual(code, CLI.EXIT_MISSING, err)
        self.assertIn("kept list names 1 file(s)", err)
        self.assertIn("b.json", err)
        self.assertIn("unreadable JSON", err)
        out = _out("c2_kept_import")
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, CLI.EXIT_MISSING, err)
        self.assertFalse(out.exists())                                       # nothing written
        (d / "b.json").unlink()                                              # absent: the same
        code, _o, err = _run(["versions", "list", "--targum-dir", d])
        self.assertEqual(code, CLI.EXIT_MISSING, err)
        self.assertIn("no version file matched", err)

    def test_an_unreadable_file_without_a_kept_list_is_a_warning(self):
        d = _dir("c2_free") / "targums"
        _sefaria(d / "a.json", "Free A", "CC-BY-SA")
        (d / "cutfile.json").write_text(TRUNCATED, encoding="utf-8")
        code, stdout, err = _run(["versions", "list", "--targum-dir", d, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("warning: --targum-dir: 1 file(s) could not be read or loaded and were left out: cutfile.json",
                      err)
        self.assertIn("Free A", stdout)
        out = _out("c2_free_out")
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("cutfile.json", err)                                   # quiet does not hide a warning
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertTrue(any("could not be read or loaded" in n for n in man["notes"]), man["notes"])
        sec = json.loads((out / "summary" / "versions.json").read_text(encoding="utf-8"))
        self.assertEqual(sec["data"]["targum_files_left_out"], 1)
        # no open file names it: the Sefaria loader's per-record "skipped: <file>" notes become one count-only note
        # in an open records export (registry.open_export_notes)
        self.assertNotIn("cutfile", _all_text(out))

    def test_an_invalid_licence_manifest_is_reported(self):
        d = _dir("c6_invalid") / "targums"
        _sefaria(d / "a.json", "Invalid A", "CC-BY-SA")
        (d / "LICENCE_MANIFEST.json").write_text("{not json", encoding="utf-8")
        out = _out("c6_invalid_out")
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("warning: --targum-dir: licence manifest LICENCE_MANIFEST.json", err)
        self.assertIn("cannot be used", err)
        md = (out / RP.VERSIONS_MD).read_text(encoding="utf-8")
        self.assertIn("licence manifest problem", md)
        self.assertIn("LICENCE_MANIFEST.json", md)
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertTrue(any("LICENCE_MANIFEST.json" in n and "cannot be used" in n for n in man["notes"]))
        sec = json.loads((out / "summary" / "versions.json").read_text(encoding="utf-8"))
        self.assertIn("cannot be used", sec["data"]["licence_manifest_problems"][0])
        # the record below the unusable manifest is local_only: not exported
        self.assertEqual(json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())["records"], [])

    def test_several_licence_manifests_are_reported(self):
        d = _dir("c6_several") / "targums"
        _sefaria(d / "a.json", "Several A", "CC-BY-SA")
        row = {"files": [{"file": "a.json", "licence": "CC-BY-SA"}]}
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps(row), encoding="utf-8")
        (d / "LICENSE_MANIFEST.json").write_text(json.dumps(row), encoding="utf-8")
        code, _o, err = _run(["versions", "list", "--targum-dir", d, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("holds 2 licence manifests", err)
        out = _out("c6_several_out")
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("holds 2 licence manifests", (out / RP.VERSIONS_MD).read_text(encoding="utf-8"))

    def test_open_output_never_names_a_manifest_row_or_a_sub_folder(self):
        """A manifest row whose licence is a number, and a broken manifest in a sub-folder: stderr and a local run
        give the details; open output gives the top manifest's name and the problems by class only (round-1
        code: the excluded row's file name and the sub-folder went into five open files)."""
        d = _dir("c6_rows") / "targums"
        _sefaria(d / "a.json", "Rows A", "CC-BY-SA")
        _sefaria(d / "SUBSECRET" / "b.json", "Sub B", "CC-BY-SA", title="Onkelos Genesis")
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps(
            {"kept": [{"path": "a.json", "licence": "CC-BY-SA"}],
             "excluded": [{"path": "ROWSECRET Edition.json", "license": 7}]}), encoding="utf-8")
        (d / "SUBSECRET" / "LICENCE_MANIFEST.json").write_text("{broken", encoding="utf-8")
        out = _out("c6_rows_out")
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("ROWSECRET Edition.json", err)                         # stderr: the full reasons
        self.assertIn("SUBSECRET", err)
        text = _all_text(out)
        self.assertNotIn("ROWSECRET", text)
        self.assertNotIn("SUBSECRET", text)
        self.assertIn("licence manifest LICENCE_MANIFEST.json cannot be used (1 problem(s): a row is invalid)", text)
        self.assertIn("a licence manifest in a sub-folder of the Targum folder cannot be used (1 problem(s): cannot "
                      "be read or parsed)", text)
        for rel in (RP.MANIFEST_NAME, RP.VERSIONS_MD, RP.SUMMARY_NAME, "summary/versions.json", RP.VERSIONS_JSON):
            self.assertIn("a row is invalid", _read_any(out / rel), rel)
        local = _dir("c6_rows_local") / "out"
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--include-local-only", "--out", local,
                              "--quiet"])
        self.assertEqual(code, 0, err)
        man = (local / RP.MANIFEST_NAME).read_text(encoding="utf-8")
        self.assertIn("ROWSECRET Edition.json", man)
        self.assertIn("SUBSECRET", man)

    def test_licence_manifest_problem_classes(self):
        rep = SimpleNamespace(
            invalid_manifests=[{"file": "LICENCE_MANIFEST.json", "folder": ".", "invalid": [
                "LICENCE_MANIFEST.json gives the key 'ROWKEY' more than once in one object (only the last would count)",
                "LICENCE_MANIFEST.json row 3 (excluded): ROWSECRET.json: licence field 'license' holds a JSON int "
                "that is not a licence label"]}],
            several_manifests=[{"folder": "SUBSECRET", "files": ["SUBSECRET/LICENCE_MANIFEST.json",
                                                                 "SUBSECRET/LICENSE_MANIFEST.json"]},
                               {"folder": ".", "files": ["LICENCE_MANIFEST.json", "LICENSE_MANIFEST.json"]}])
        lines = R.licence_manifest_problems(rep)                             # open by default
        self.assertEqual(lines[0], "licence manifest LICENCE_MANIFEST.json cannot be used (2 problem(s): a key given "
                                   "more than once; a row is invalid): every record below its folder is local_only "
                                   "(the details are printed on the console)")
        self.assertIn("a sub-folder of the Targum folder holds 2 licence manifests", lines[1])
        self.assertIn("(LICENCE_MANIFEST.json, LICENSE_MANIFEST.json)", lines[2])
        for secret in ("ROWKEY", "ROWSECRET", "SUBSECRET"):
            self.assertNotIn(secret, " ".join(lines))
            self.assertIn(secret, " ".join(R.licence_manifest_problems(rep, open_only=False)))

    def test_a_kept_file_with_another_digest_is_a_warning(self):
        """A kept row pinned by sha256 whose file was reformatted: the record is local_only (fail closed) and the
        run says so -- stderr names the row, the open run manifest counts it (round-1 code: silently dropped)."""
        d = _dir("c2_digest") / "targums"
        f = _sefaria(d / "a.json", "Pinned A", "CC-BY-SA")
        _sefaria(d / "b.json", "Free B", "CC-BY-SA", title="Onkelos Genesis")
        pin = hashlib.sha256(f.read_bytes()).hexdigest()
        (d / "LICENCE_MANIFEST.json").write_text(json.dumps(
            {"kept": [{"path": "a.json", "licence": "CC-BY-SA", "sha256": pin},
                      {"path": "b.json", "licence": "CC-BY-SA"}]}), encoding="utf-8")
        f.write_text(json.dumps(json.loads(f.read_text(encoding="utf-8")), ensure_ascii=False, indent=2),
                     encoding="utf-8")
        code, stdout, err = _run(["versions", "list", "--targum-dir", d, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("kept list has 1 row(s) that keep no loaded file", err)
        self.assertIn("a.json", err)
        self.assertIn("manifest_digest_mismatch", err)
        self.assertNotIn("Pinned A", stdout)
        self.assertIn("Free B", stdout)
        out = _out("c2_digest_out")
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        (note,) = [n for n in man["notes"] if "keep no loaded file" in n]
        self.assertIn("has 1 row(s)", note)
        self.assertNotIn("a.json", note)

    def test_an_open_export_never_names_a_skipped_file(self):
        """An NC file the licence manifest excludes, in a sub-folder: the loader skips it and notes 'skipped:
        <path> (...)' on every record of the load.  The open records export gives a count-only note; a local
        export keeps the path (round-1 code: the record and the index of the open export named the file)."""
        d = _dir("p2") / "targums"
        _sefaria(d / "a.json", "Open A", "CC-BY-SA")
        nc = d / "NCSECRET" / "NCSECRET Edition.json"
        nc.parent.mkdir(parents=True)
        nc.write_text(TRUNCATED, encoding="utf-8")
        _licence_manifest(d, {"kept": [{"path": "a.json", "licence": "CC-BY-SA"}],
                              "excluded": [{"path": "NCSECRET/NCSECRET Edition.json", "licence": "CC-BY-NC"}]})
        out = _out("p2_open")
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("NCSECRET", err)                                       # the console names it
        self.assertEqual([p.relative_to(out).as_posix() for p in sorted(out.rglob("*"))
                          if p.is_file() and b"NCSECRET" in p.read_bytes()], [])
        self.assertNotIn("NCSECRET", _all_text(out))
        ((name, meta),) = R.export_index(out / RECORDS)
        rec = json.loads((out / RECORDS / name).read_bytes())
        for notes in (meta["notes"], rec["notes"]):
            self.assertFalse([n for n in notes if n.startswith("skipped: ")], notes)
            self.assertIn("1 other JSON file(s) of the input folder were skipped (not a version file, or "
                          "unreadable); an open export does not name them", notes)
        local = _dir("p2_local") / "out"
        code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", local, "--include-local-only",
                              "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("NCSECRET", (local / RECORDS / R.INDEX_NAME).read_text(encoding="utf-8"))
        # the helper: count-only, other notes unchanged, nothing to replace -> the same list
        self.assertEqual(R.open_export_notes(["a", "skipped: x/y.json (unreadable)", "skipped: z.json (z)", "b"]),
                         ["a", "b", "2 other JSON file(s) of the input folder were skipped (not a version file, "
                                    "or unreadable); an open export does not name them"])
        self.assertEqual(R.open_export_notes(["a", "b"]), ["a", "b"])

    def test_path_less_kept_rows_of_an_unusable_manifest_are_not_missing_inputs(self):
        """A kept list whose rows name no file (an object without a path, a number): the manifest cannot be used
        (its records are local_only, a warning says why), but no kept file is missing (round-1 code: exit 3)."""
        for name, rows in (("row_names_no_file", [{"licence": "CC0"}]), ("row_not_object", [1, 2])):
            d = _dir("p3_" + name) / "targ"
            _sefaria(d / "Onkelos" / "onkelos_genesis_synthetic.json", "Synthetic", "CC0", title="Onkelos Genesis")
            _licence_manifest(d, {"kept": rows})
            code, stdout, err = _run(["versions", "list", "--targum-dir", d, "--quiet"])
            self.assertEqual(code, 0, (name, err))
            self.assertIn("cannot be used", err)
            self.assertNotIn("missing input", err)
            self.assertNotIn("Synthetic", stdout)                            # local_only: not listed open

    def test_a_kept_list_in_a_sub_folder_is_enforced(self):
        """A licence manifest in a sub-folder whose kept list names a truncated (later: absent) file: exit 3 whether
        the parent or the sub-folder is imported (round-1 code: exit 0 from the parent)."""
        n = _dir("p4") / "targ"
        sub = n / "Tanakh" / "Targum" / "Targum Jerusalem"
        _sefaria(sub / "Targum Jerusalem on Torah.json", "TJ", "CC-BY-SA", title="Targum Jerusalem")
        _sefaria(sub / "other.json", "Other", "CC-BY-SA", title="Onkelos Genesis")
        _licence_manifest(sub, {"kept": [{"path": "Targum Jerusalem on Torah.json", "licence": "CC-BY-SA"},
                                         {"path": "other.json", "licence": "CC-BY-SA"}]})
        code, _o, err = _run(["versions", "list", "--targum-dir", n, "--quiet"])      # control: all loaded
        self.assertEqual(code, 0, err)
        (sub / "Targum Jerusalem on Torah.json").write_text(TRUNCATED, encoding="utf-8")
        for folder, label in ((n, "Tanakh/Targum/Targum Jerusalem/LICENCE_MANIFEST.json"),
                              (sub, "LICENCE_MANIFEST.json")):
            code, _o, err = _run(["versions", "list", "--targum-dir", folder, "--quiet"])
            self.assertEqual(code, CLI.EXIT_MISSING, (folder, err))
            self.assertIn("%s row 0 (kept) Targum Jerusalem on Torah.json" % label, err)
            out = _out("p4_import")
            code, _o, err = _run(["versions", "import", "--targum-dir", folder, "--out", out, "--quiet"])
            self.assertEqual(code, CLI.EXIT_MISSING, (folder, err))
            self.assertFalse(out.exists())
        (sub / "Targum Jerusalem on Torah.json").unlink()
        code, _o, err = _run(["versions", "list", "--targum-dir", n, "--quiet"])
        self.assertEqual(code, CLI.EXIT_MISSING, err)
        self.assertIn("no version file matched", err)

    def test_a_kept_row_naming_a_present_non_version_file_is_a_warning(self):
        """A kept row naming a readable Sefaria index / schema file (no 'text'), in the topmost manifest and in a
        sub-folder's, imported from the parent and from the sub-folder: a warning that the row names a file that
        is not a version file, exit 0 (round-2 code: exit 3, 'absent or could not be loaded ... Restore them').
        A kept file that is truncated is still a missing input (exit 3)."""
        n = _dir("p5_index") / "targ"
        sub = n / "Tanakh" / "Onkelos"
        _sefaria(sub / "Onkelos Exodus.json", "Synthetic", "CC-BY-SA")
        (sub / "Onkelos Genesis_index.json").write_text(json.dumps(
            {"title": "Onkelos Genesis", "categories": ["Tanakh", "Targum"],
             "schema": {"nodeType": "JaggedArrayNode"}}),
            encoding="utf-8")
        rows = [{"path": "Tanakh\\Onkelos\\Onkelos Exodus.json", "licence": "CC-BY-SA"},
                {"path": "Tanakh\\Onkelos\\Onkelos Genesis_index.json", "licence": "CC-BY-SA"}]
        _licence_manifest(n, {"kept": rows})
        for folder in (n, sub):
            code, stdout, err = _run(["versions", "list", "--targum-dir", folder, "--quiet"])
            self.assertEqual(code, 0, (folder, err))
            self.assertIn("names a file that is not a version file (a Sefaria index / schema file (no 'text'))", err)
            self.assertNotIn("missing input", err)
            self.assertNotIn("Restore them", err)
            self.assertIn("Onkelos Exodus (Synthetic)", stdout)
        # the same row in a manifest of the sub-folder
        (n / "LICENCE_MANIFEST.json").unlink()
        _licence_manifest(sub, {"kept": [{"path": "Onkelos Exodus.json", "licence": "CC-BY-SA"},
                                         {"path": "Onkelos Genesis_index.json", "licence": "CC-BY-SA"}]})
        for folder in (n, sub):
            code, _o, err = _run(["versions", "list", "--targum-dir", folder, "--quiet"])
            self.assertEqual(code, 0, (folder, err))
            self.assertIn("names a file that is not a version file", err)
        # control: a truncated kept file is still missing
        (sub / "Onkelos Exodus.json").write_text(TRUNCATED, encoding="utf-8")
        code, _o, err = _run(["versions", "list", "--targum-dir", n, "--quiet"])
        self.assertEqual(code, CLI.EXIT_MISSING, err)
        self.assertIn("Onkelos Exodus.json: no version file matched", err)

    def test_an_absent_pinned_kept_file_is_missing_whatever_lies_in_a_sub_folder(self):
        """A kept row pinning the sha256 of x.json, which is absent, while a Sefaria index file of the same name
        lies in a sub-folder: a missing input (exit 3), not 'names a file that is not a version file' (round-3
        code: the loader's path-tail rule matched the index file and ignored the pin; exit 0)."""
        d = _dir("c2_tail") / "tg"
        _sefaria(d / "a.json", "Keep A", "CC-BY-SA")
        x = _sefaria(d / "x.json", "Keep X", "CC-BY-SA", title="Onkelos Genesis")
        pin = hashlib.sha256(x.read_bytes()).hexdigest()
        (d / "sub").mkdir()
        (d / "sub" / "x.json").write_text(json.dumps({"title": "Onkelos Genesis", "categories": ["Tanakh"],
                                                      "schema": {}}), encoding="utf-8")
        _licence_manifest(d, {"kept": [{"path": "a.json", "licence": "CC-BY-SA"},
                                       {"path": "x.json", "licence": "CC-BY-SA", "sha256": pin}]})
        code, _o, err = _run(["versions", "list", "--targum-dir", d, "--quiet"])
        self.assertEqual(code, 0, err)                                       # control: x.json there
        x.unlink()
        code, _o, err = _run(["versions", "list", "--targum-dir", d, "--quiet"])
        self.assertEqual(code, CLI.EXIT_MISSING, err)
        self.assertIn("x.json: no version file matched", err)
        self.assertNotIn("not a version file", err)

    def test_a_local_run_with_a_missing_kept_file_writes_nothing(self):
        """--include-local-only: the kept-list check comes before the run writes anything too (round-1 code: the
        message said 'nothing was written' while the run marker and folders were already there)."""
        d = self.kept_folder()
        for sub in ("import", "list"):
            out = _dir("p6_" + sub) / "out"
            code, _o, err = _run(["versions", sub, "--targum-dir", d, "--out", out, "--include-local-only",
                                  "--quiet"])
            self.assertEqual(code, CLI.EXIT_MISSING, (sub, err))
            self.assertIn("nothing was written", err)
            self.assertEqual(_tree_bytes(out) if out.exists() else {}, {}, sub)
            self.assertFalse((out / RP.RUN_MARKER).exists())


# =====================================================================================================
# C3: console output on a cp1252 console
# =====================================================================================================

class ConsoleEncodingTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.dir = _dir("c3") / ("targums " + WIDE)
        _sefaria(cls.dir / ("wide " + WIDE + ".json"), "Synthetic " + WIDE, "CC-BY-SA")

    def child(self, *argv):
        env = {k: v for k, v in os.environ.items() if not k.startswith("CTS_TRILINGUAL_")}
        env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env["PYTHONIOENCODING"] = "cp1252"                                  # the child only
        env.pop("PYTHONUTF8", None)
        return subprocess.run([sys.executable, "-B", "-m", "studio.trilingual"] + [str(a) for a in argv],
                              cwd=str(_dir("c3_cwd")), env=env, capture_output=True, timeout=300)

    def test_real_cp1252_child_human_output(self):
        r = self.child("versions", "list", "--targum-dir", self.dir)
        self.assertEqual(r.returncode, 0, r.stderr.decode("cp1252", "replace"))
        out = r.stdout.decode("cp1252")                                    # strict: it is cp1252
        self.assertIn("Synthetic \\u05d0\\U0001d538", out)
        self.assertNotIn("Traceback", r.stderr.decode("cp1252", "replace"))

    def test_real_cp1252_child_json_round_trips(self):
        r = self.child("versions", "list", "--json", "--targum-dir", self.dir)
        self.assertEqual(r.returncode, 0, r.stderr.decode("cp1252", "replace"))
        r.stdout.decode("ascii")                                            # ASCII JSON
        data = json.loads(r.stdout.decode("cp1252"))
        (rec,) = data["records"]
        self.assertEqual(rec["title"], "Onkelos Exodus (Synthetic %s)" % WIDE)
        self.assertIn(WIDE, rec["source_path"])
        self.assertEqual(json.loads(json.dumps(data, ensure_ascii=True)), data)

    def test_simulated_windows_console(self):
        for argv in (["versions", "list", "--targum-dir", self.dir], ["versions", "list", "--json", "--targum-dir",
                                                                          self.dir]):
            out, err = _Console(), _Console()
            code, text, err_text = _run(argv, stdout=out, stderr=err)       # base code: UnicodeEncodeError
            self.assertEqual(code, 0, err_text)
            if "--json" in argv:
                self.assertEqual(json.loads(text)["records"][0]["title"], "Onkelos Exodus (Synthetic %s)" % WIDE)
                self.assertIn("\r\n", text)                                 # the console's own line ends
            else:
                self.assertIn("\\u05d0\\U0001d538", text)
        # a warning naming a file with Hebrew goes to a cp1252 stderr as well
        d = _dir("c3_warn") / "targums"
        _sefaria(d / "a.json", "Plain", "CC-BY-SA")
        (d / ("cut " + WIDE + ".json")).write_text(TRUNCATED, encoding="utf-8")
        out, err = _Console(), _Console()
        code, _t, err_text = _run(["versions", "list", "--targum-dir", d], stdout=out, stderr=err)
        self.assertEqual(code, 0, err_text)
        self.assertIn("cut \\u05d0\\U0001d538.json", err_text)
        # an argparse error echoing an argument
        out, err = _Console(), _Console()
        code, _t, err_text = _run(["versions", "fetch", "--module", WIDE], stdout=out, stderr=err)
        self.assertEqual(code, CLI.EXIT_USAGE)
        self.assertIn("\\u05d0", err_text)

    def test_simulated_windows_console_fetch(self):
        cache = _dir("c3_fetch") / ("cache " + WIDE)

        def fake_fetch(name, cache_dir, allow_network=False, **kw):
            p = Path(cache_dir) / (name + ".zip")
            p.write_bytes(b"synthetic")
            return p

        out, err = _Console(), _Console()
        with mock.patch.object(sword, "offline_locked", return_value=False), \
                mock.patch.object(sword, "fetch_known_module", side_effect=fake_fetch):
            code, text, err_text = _run(["versions", "fetch", "--allow-network", "--module", "Peshitta",
                                         "--cache-dir", cache], stdout=out, stderr=err)
        self.assertEqual(code, 0, err_text)
        self.assertIn("Peshitta: ", text)
        self.assertIn("cache \\u05d0\\U0001d538", text)

    def test_safe_text_leaves_encodable_text_alone(self):
        self.assertEqual(CLI._safe_text("plain " + WIDE, io.StringIO()), "plain " + WIDE)
        utf8 = io.TextIOWrapper(io.BytesIO(), encoding="utf-8")
        self.assertEqual(CLI._safe_text("plain " + WIDE, utf8), "plain " + WIDE)
        self.assertEqual(CLI._safe_text("café " + WIDE, _Console()), "café \\u05d0\\U0001d538")


# =====================================================================================================
# C4 / C10: versions fetch failures, the offline lock, --out / --cache-dir below a file
# =====================================================================================================

class FetchTests(unittest.TestCase):

    def fetch(self, cache: Path, urlopen):
        with mock.patch.object(sword, "offline_locked", return_value=False), \
                mock.patch("urllib.request.urlopen", urlopen):
            return _run(["versions", "fetch", "--allow-network", "--module", "Peshitta", "--cache-dir", cache])

    def assert_nothing_kept(self, cache: Path) -> None:
        self.assertEqual(sorted(p.name for p in cache.iterdir()) if cache.exists() else [], [])

    def test_network_failure_is_a_missing_input(self):
        cache = _dir("c4_net") / "cache"
        code, _o, err = self.fetch(cache, mock.Mock(side_effect=urllib.error.URLError("synthetic: no route")))
        self.assertEqual(code, CLI.EXIT_MISSING, err)
        self.assertIn("could not be downloaded", err)
        self.assertNotIn("Traceback", err)
        self.assert_nothing_kept(cache)

    def test_cut_off_transfer_leaves_no_part_file(self):
        cache = _dir("c4_cut") / "cache"

        class Cut(io.BytesIO):
            def read(self, n=-1):
                raise http.client.IncompleteRead(b"partial")

        code, _o, err = self.fetch(cache, mock.Mock(return_value=Cut(b"")))
        self.assertEqual(code, CLI.EXIT_MISSING, err)
        self.assert_nothing_kept(cache)
        # the library removes the part file and re-raises
        with mock.patch.object(sword, "offline_locked", return_value=False), \
                mock.patch("urllib.request.urlopen", mock.Mock(return_value=Cut(b""))):
            with self.assertRaises(http.client.IncompleteRead):
                sword.fetch_known_module("Peshitta", cache, allow_network=True)
        self.assert_nothing_kept(cache)

    def test_checksum_change_is_refused(self):
        cache = _dir("c4_sha") / "cache"
        code, _o, err = self.fetch(cache, mock.Mock(return_value=io.BytesIO(b"synthetic, not the module")))
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("does not match the pinned SHA-256", err)
        self.assert_nothing_kept(cache)

    def test_offline_lock_reads_an_absent_settings_file_as_locked(self):
        d = _dir("c10")
        self.assertTrue(sword.offline_locked(d / "absent.json"))                     # behaviour change
        cases = {'{"offline_locked": false}': False, '{"offline_locked": true}': True, "{}": True, "[]": True,
                 "{broken": True, '{"offline_locked": 0}': False}
        for text, locked in cases.items():
            (d / "settings.json").write_text(text, encoding="utf-8")
            self.assertEqual(sword.offline_locked(d / "settings.json"), locked, text)
        empty = _dir("c10_data")
        with mock.patch.object(catalog, "DATA_DIR", empty), \
                mock.patch("urllib.request.urlopen", mock.Mock(side_effect=AssertionError("network used"))):
            self.assertTrue(sword.offline_locked())
            code, _o, err = _run(["versions", "fetch", "--allow-network", "--cache-dir", _dir("c10_cache") / "c"])
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            # the message names the file and the key that unlock it
            self.assertIn("the Studio settings file %s does not exist, and the Studio reads that as locked"
                          % (empty / "settings.json"), err)
            self.assertIn('set "offline_locked": false in that file', err)
            self.assertIn("Nothing was downloaded.", err)
            with self.assertRaises(PermissionError):
                sword.fetch_known_module("Peshitta", _dir("c10_lib"), allow_network=True)
            (empty / "settings.json").write_text('{"offline_locked": true}', encoding="utf-8")
            code, _o, err = _run(["versions", "fetch", "--allow-network", "--cache-dir", _dir("c10_cache2") / "c"])
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn('%s does not set "offline_locked": false' % (empty / "settings.json"), err)

    def test_a_cached_file_with_its_pinned_digest_is_reused_while_locked(self):
        """The offline lock guards the network: a module ZIP already in --cache-dir with its pinned SHA-256 is
        reused while locked, as the library does (round-1 code: refused before the cache was looked at); a module
        that would have to be downloaded is still refused, and nothing is downloaded."""
        cache = _dir("c10_reuse") / "cache"
        cache.mkdir()
        z = cache / "Peshitta.zip"
        z.write_bytes(b"synthetic module zip bytes")
        sha = hashlib.sha256(z.read_bytes()).hexdigest()
        with mock.patch.object(catalog, "DATA_DIR", _dir("c10_reuse_data")), \
                mock.patch.dict(sword.KNOWN_ZIP_SHA256, {"peshitta": sha}), \
                mock.patch("urllib.request.urlopen", mock.Mock(side_effect=AssertionError("network used"))):
            self.assertTrue(sword.offline_locked())
            code, stdout, err = _run(["versions", "fetch", "--allow-network", "--module", "Peshitta",
                                      "--cache-dir", cache])
            self.assertEqual(code, 0, err)
            self.assertIn("Peshitta: ", stdout)
            self.assertIn(sha, stdout)
            code, _o, err = _run(["versions", "fetch", "--allow-network", "--cache-dir", cache])   # + Vulgate_HebPs
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("Strict Offline Mode is LOCKED", err)
        self.assertEqual(sorted(p.name for p in cache.iterdir()), ["Peshitta.zip"])

    def test_out_and_cache_dir_below_a_file(self):
        f = _dir("c4_file") / "plain.txt"
        f.write_text("synthetic", encoding="utf-8")
        code, _o, err = _run(["versions", "list", "--out", f / "sub", "--quiet"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("exists and is not a folder", err)
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", f / "sub" / "deeper",
                              "--exports-root", World.exports, "--pack-dir", World.pack, "--quiet"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("exists and is not a folder", err)
        with mock.patch.object(sword, "offline_locked", return_value=False):
            code, _o, err = _run(["versions", "fetch", "--allow-network", "--cache-dir", f / "cache"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertEqual(f.read_text(encoding="utf-8"), "synthetic")

    def test_fetch_checks_the_repository_with_fs_within(self):
        calls = []

        def within(path, parent):
            calls.append((Path(path), Path(parent)))
            return True

        with mock.patch.object(CLI.RP, "fs_within", side_effect=within):
            code, _o, err = _run(["versions", "fetch", "--allow-network", "--cache-dir", _dir("c11_fs") / "c"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("outside the repository", err)
        self.assertEqual(calls[0][1], M.repo_root())


# =====================================================================================================
# C5: LF-only records, index and marker (bytes); a simulated Windows text mode
# =====================================================================================================

@contextmanager
def _windows_text_mode():
    """Text-mode files as on Windows: ``io.open`` -> ``_pyio.open`` (which reads ``os.linesep`` when a file is
    opened) with ``os.linesep`` = '\\r\\n'.  ``pathlib.Path.open`` / ``write_text`` call ``io.open``."""
    with mock.patch.object(io, "open", _pyio.open), mock.patch.object(os, "linesep", "\r\n"):
        yield


class LineEndTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.a, cls.b, cls.nc = _tsv_records()

    def assert_lf_only(self, d: Path) -> None:
        files = [p for p in sorted(d.iterdir()) if p.is_file()]
        self.assertTrue(files)
        for p in files:
            raw = p.read_bytes()
            self.assertIn(b"\n", raw, p.name)
            self.assertNotIn(b"\r", raw, p.name)
        marker = json.loads((d / R.EXPORT_MARKER).read_bytes())
        for f in marker["files"]:
            self.assertEqual(f["sha256"], hashlib.sha256((d / f["name"]).read_bytes()).hexdigest())

    def test_records_are_lf_only(self):
        d = _dir("c5") / "exp"
        R.write_records([self.a, self.b, self.nc], d, open_only=False)
        self.assert_lf_only(d)

    def test_simulated_windows_text_mode(self):
        probe = _dir("c5_probe") / "probe.txt"
        with _windows_text_mode():
            probe.write_text("one\ntwo\n", encoding="utf-8")                  # control: the simulation works
            self.assertEqual(probe.read_bytes(), b"one\r\ntwo\r\n")
            d = _dir("c5_win") / "exp"
            R.write_records([self.a, self.b], d)
            self.assert_lf_only(d)
            first = {p.name: p.read_bytes() for p in d.iterdir()}
            R.withdraw_records(d, ["rec-b"])
            self.assert_lf_only(d)
        linux = _dir("c5_linux") / "exp"
        R.write_records([self.a, self.b], linux)
        self.assertEqual({p.name: p.read_bytes() for p in linux.iterdir()}, first)   # the same bytes

    def test_cli_import_under_simulated_windows_text_mode(self):
        d = _dir("c5_cli") / "targums"
        _sefaria(d / "a.json", "Line Ends", "CC-BY-SA")
        out = _out("c5_cli_out")
        with _windows_text_mode():
            code, _o, err = _run(["versions", "import", "--targum-dir", d, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assert_lf_only(out / RECORDS)


# =====================================================================================================
# C7: the English withheld message states the quarantine reason
# =====================================================================================================

class EnglishWithheldTests(unittest.TestCase):
    QUARANTINE = "the supplied path lies under a quarantine folder (05_Tier5, Quarantined, .local-nc-only)"

    def test_reasons(self):
        found = {"psalms": SimpleNamespace(distribution="local_only"),
                 "ruth": SimpleNamespace(distribution="local_only"), "job": SimpleNamespace(distribution="open")}
        reasons = CLI.english_withheld_reasons(found, {"psalms": self.QUARANTINE})
        self.assertEqual(len(reasons), 2)
        self.assertIn(self.QUARANTINE, reasons[0])
        self.assertIn("no stated licence", reasons[1])
        del found["job"]
        why = CLI.english_refusal(found, {"psalms": self.QUARANTINE})
        self.assertIn("quarantine folder", why)
        self.assertIn("no stated licence", why)
        self.assertIn("quarantine folder", CLI.english_refusal({"psalms": found["psalms"]},
                                                               {"psalms": self.QUARANTINE}))
        self.assertIn("no stated licence", CLI.english_refusal({"ruth": found["ruth"]}, {}))

    def test_exact_wording(self):
        """The detail is used as a clause; the opt-in is offered only for what it can open (round-1 text: 'the
        Saints English source is under a quarantine folder: the supplied path lies under ... (distribution
        local_only)')."""
        found = {"psalms": SimpleNamespace(distribution="local_only"),
                 "ruth": SimpleNamespace(distribution="local_only")}
        clause = self.QUARANTINE + ", so the source stays local_only whatever CTS_TRILINGUAL_ENGLISH_OPEN says"
        self.assertEqual(CLI.english_withheld_reasons(found, {"psalms": self.QUARANTINE}),
                         [clause, "no stated licence (distribution local_only)"])
        local = "Pass --include-local-only with an --out folder OUTSIDE the repository for a local report"
        hint = ("set CTS_TRILINGUAL_ENGLISH_OPEN=1 if the owner declares the English open (it never opens a source "
                "under a quarantine folder)")
        self.assertEqual(CLI.english_refusal({"psalms": found["psalms"]}, {"psalms": self.QUARANTINE}),
                         "the Saints English source is local_only: %s; its fidelity reports are not written to "
                         "open-licence output.  %s." % (clause, local))
        self.assertEqual(CLI.english_refusal(found, {"psalms": self.QUARANTINE}),
                         "the Saints English sources are local_only (%s; no stated licence (distribution "
                         "local_only)), so their fidelity reports are not written to open-licence output.  %s, or, "
                         "for the sources without a licence statement, %s." % (clause, local, hint))
        self.assertEqual(CLI.english_refusal({"ruth": found["ruth"]}, {}),
                         "the Saints English source carries no stated licence (distribution local_only), so its "
                         "fidelity reports are not written to open-licence output.  %s, or %s." % (local, hint))

    def test_do_english_section_names_the_reason(self):
        out = _out("c7")
        with _masked_env():
            args = CLI.build_parser().parse_args(["english", "--book", "psalms", "--out", str(out)]
                                                 + [str(a) for a in World.args()])
            run = CLI.Run(args, [])
            run.make_writer(CLI.english_claims(["psalms"]))
            run.english_quarantined["psalms"] = self.QUARANTINE
            with mock.patch("studio.trilingual.english.EnglishCheckContext"):
                res = CLI.do_english(run, ["psalms"], {"psalms": SimpleNamespace(distribution="local_only")}, [])
        self.assertEqual((res["checked"], res["withheld"]), ([], 1))
        sec = json.loads((out / "summary" / "english.json").read_text(encoding="utf-8"))
        self.assertIn("quarantine folder", sec["data"]["withheld"])
        self.assertNotIn("no stated licence", sec["data"]["withheld"])


# =====================================================================================================
# C8 / C9: --tvtms -- a quarantined file is left out of open runs; a given file feeds the opinion
# =====================================================================================================

class TvtmsTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.base = base = _dir("tvtms")
        cls.quarantined = base / "05_Tier5_Quarantined" / "tvtms_compact.json.gz"
        cls.quarantined.parent.mkdir(parents=True)
        shutil.copyfile(T.VENDORED_COMPACT, cls.quarantined)
        cls.link_dir = base / "clean"
        cls.link_dir.mkdir()
        cls.link = cls.link_dir / "tvtms.json.gz"
        os.symlink(cls.quarantined, cls.link)
        cls.given = base / "given" / "tvtms_copy.json.gz"
        cls.given.parent.mkdir()
        shutil.copyfile(T.VENDORED_COMPACT, cls.given)

    def assert_left_out(self, out: Path, err: str, given_by: str, where: str) -> None:
        self.assertIn("warning: %s: the TVTMS file <tvtms>/" % given_by, err)
        self.assertIn("lies under a quarantine folder (05_Tier5_* / Quarantined / .local-nc-only) -- on the %s -- "
                      "so it is local_only, and this open run leaves it out: the vendored compact tables serve"
                      % where, err)
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertIn("warning: a TVTMS file given by %s lies under a quarantine folder, so it is local_only and "
                      "this open run left it out: the vendored compact tables were used (the file is named on the "
                      "console, not in open output)" % given_by, man["notes"])
        text = _all_text(out)
        self.assertNotIn("05_Tier5_Quarantined", text)
        self.assertNotIn(self.base.name, text)
        self.assertNotIn(str(self.link_dir), text)
        self.assertNotIn("local_only TVTMS", text)
        self.assertNotIn(_SANDBOX, text)
        self.assertEqual(R.tvtms_source(), "vendored")

    def test_quarantined_tvtms_is_left_out_of_an_open_run(self):
        """A quarantined --tvtms / CTS_TRILINGUAL_TVTMS in an open run: left out before anything reads it, the
        vendored tables serve, stderr and the run manifest say so (the manifest without naming the file).  Round-1
        code refused the run (exit 2), which made every open run with the variable set fail."""
        for p, where in ((self.quarantined, "supplied path"), (self.link, "resolved path (symlink or junction "
                                                                          "target)")):
            out = _out("c8_open")
            code, _o, err = _run(["versions", "list", "--tvtms", p, "--out", out, "--quiet"])
            self.assertEqual(code, 0, err)
            self.assert_left_out(out, err, "--tvtms", where)
            out = _out("c8_open_compare")
            code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out]
                                 + World.args(), env={"CTS_TRILINGUAL_TVTMS": str(p)})
            self.assertEqual(code, 0, err)
            self.assert_left_out(out, err, "CTS_TRILINGUAL_TVTMS", where)
            opinion = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))["parameters"][
                "mapping_opinions"]
            self.assertEqual((opinion["source"], opinion["names"]), ("default", ["tvtms"]))
            self.assertNotIn("tvtms_file", opinion)
            # a command that does not use TVTMS leaves it out without a word
            out = _out("c8_open_bridge")
            code, _o, err = _run(["bridge", "build", "--out", out] + World.args(),
                                 env={"CTS_TRILINGUAL_TVTMS": str(p)})
            self.assertEqual(code, 0, err)
            self.assertNotIn("TVTMS", err)
            self.assertNotIn("05_Tier5_Quarantined", _all_text(out))

    def test_quarantined_tvtms_in_a_local_run_is_labelled_local_only(self):
        out = _out("c8_local")
        code, _o, err = _run(["versions", "list", "--tvtms", self.link, "--include-local-only", "--out", out,
                              "--quiet"])
        self.assertEqual(code, 0, err)
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        (tv,) = [x for x in man["inputs"] if x.get("name") == "versions/tvtms"]
        self.assertEqual((tv["distribution"], tv["rights_reasons"]), ("local_only", ["quarantine_path"]))
        self.assertTrue(any("local_only TVTMS file" in n for n in man["notes"]))
        # the library backstop: an open manifest names it only as withheld
        reg = R.VersionRegistry.from_paths(tvtms_path=self.quarantined)
        try:
            rec = M.tvtms_input(reg, open_only=True)
        finally:
            R.use_tvtms(None)
        self.assertEqual((rec["status"], rec["distribution"]), ("withheld", "local_only"))
        self.assertNotIn("path", rec)
        self.assertNotIn("tvtms_compact", json.dumps(rec))
        # a caller that omits open_only gets the same (fails closed); a local manifest names the file
        reg = R.VersionRegistry.from_paths(tvtms_path=self.quarantined)
        try:
            self.assertEqual(M.tvtms_input(reg)["status"], "withheld")
            self.assertEqual(M.tvtms_input(reg, open_only=False)["distribution"], "local_only")
            self.assertIn("tvtms_compact", json.dumps(M.tvtms_input(reg, open_only=False)))
        finally:
            R.use_tvtms(None)

    def compare(self, out, *extra):
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + list(extra)
                             + World.args())
        self.assertEqual(code, 0, err)
        return json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))["parameters"]["mapping_opinions"]

    def test_given_tvtms_feeds_the_opinion_and_without_it_nothing_changes(self):
        before = _out("c9_before")
        default = self.compare(before)
        self.assertEqual((default["source"], default["names"]), ("default", ["tvtms"]))
        given = self.compare(_out("c9_given"), "--tvtms", self.given)
        self.assertEqual((given["source"], given["names"]), ("given", ["tvtms"]))
        self.assertEqual(given["tvtms_file"]["path"], "<tvtms>/tvtms_copy.json.gz")
        self.assertEqual(given["tvtms_file"]["sha256"], hashlib.sha256(self.given.read_bytes()).hexdigest())
        self.assertEqual(given["tvtms_file"]["form"], "compact")
        self.assertEqual(given["tables"], "given TVTMS file (--tvtms): <tvtms>/tvtms_copy.json.gz")
        # given by the environment only: the tables say so (round-1 text named --tvtms)
        out = _out("c9_env")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args(),
                             env={"CTS_TRILINGUAL_TVTMS": str(self.given)})
        self.assertEqual(code, 0, err)
        env = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))["parameters"]["mapping_opinions"]
        self.assertEqual(env["tables"], "given TVTMS file (CTS_TRILINGUAL_TVTMS): <tvtms>/tvtms_copy.json.gz")
        self.assertEqual(env["tvtms_file"], given["tvtms_file"])
        none = self.compare(_out("c9_none"), "--tvtms", self.given, "--no-tvtms-opinion")
        self.assertEqual((none["source"], none["names"]), ("none", []))
        after = _out("c9_after")
        self.assertEqual(self.compare(after), default)                     # no state left by the --tvtms run
        self.assertEqual(_canonical_tree(after), _canonical_tree(before))

    def test_given_tvtms_tables_build_the_opinion(self):
        """The opinion is built from the tables read from the given file, not from the vendored ones."""
        with mock.patch.object(T, "mapping_opinion", wraps=T.mapping_opinion) as spy:
            self.compare(_out("c9_spy"), "--tvtms", self.given)
        self.assertTrue(any(c.args and isinstance(c.args[0], T.Tvtms) and c.args[0].meta.get("path")
                            == str(self.given) for c in spy.call_args_list), spy.call_args_list)


# =====================================================================================================
# C11: export isolation follow-ups
# =====================================================================================================

class ExportIsolationFollowUpTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.a, cls.b, cls.nc = _tsv_records()

    def assert_refused(self, d, open_only, recs=None):
        with self.assertRaises(R.ExportIsolationError) as cm:
            R.write_records(recs or [self.a, self.nc], d, open_only=open_only)
        return str(cm.exception)

    def test_nested_open_and_local_in_both_orders(self):
        base = _dir("c11_nest")
        R.write_records([self.a], base / "open")
        R.write_records([self.a, self.nc], base / "local", open_only=False)
        self.assertIn("never share a folder tree", self.assert_refused(base / "open" / "inner", False))
        self.assertFalse((base / "open" / "inner").exists())
        self.assertIn("never share a folder tree", self.assert_refused(base / "local" / "inner", True))
        # the reverse: an export ABOVE a folder of the other mode
        base2 = _dir("c11_nest_up")
        R.write_records([self.a, self.nc], base2 / "top" / "deep", open_only=False)
        self.assert_refused(base2 / "top", True)
        self.assertFalse((base2 / "top" / R.EXPORT_MARKER).exists())
        base3 = _dir("c11_nest_up2")
        R.write_records([self.a], base3 / "top" / "deep")
        self.assert_refused(base3 / "top", False)
        # a local-only run folder (run marker) holds no open export either
        run = _dir("c11_run") / "local"
        w = RP.ReportWriter(run, False, claims=[])
        w.write_marker()
        self.assert_refused(run / "x", True)

    def test_through_a_symbolic_link(self):
        base = _dir("c11_link")
        R.write_records([self.a], base / "open")
        (base / "elsewhere").mkdir()
        os.symlink(base / "elsewhere", base / "open" / "lnk")
        self.assert_refused(base / "open" / "lnk", False)
        self.assertEqual(list((base / "elsewhere").iterdir()), [])
        # a link below an open folder into a local export
        local_export = _dir("c11_link_local")
        R.write_records([self.a, self.nc], local_export / "records", open_only=False)
        base2 = _dir("c11_link_open")
        (base2 / "open").mkdir()
        os.symlink(local_export / "records", base2 / "open" / "x")
        self.assert_refused(base2 / "open", True)
        self.assertFalse((base2 / "open" / R.EXPORT_MARKER).exists())

    def test_marker_and_index_checked_with_lstat(self):
        d = _dir("c11_marker_dir") / "exp"
        (d / R.EXPORT_MARKER).mkdir(parents=True)
        msg = self.assert_refused(d, True, [self.a])
        self.assertIn("not a file", msg)
        victim = _dir("c11_victim") / "victim.txt"
        victim.write_text("synthetic victim", encoding="utf-8")
        d = _dir("c11_marker_link") / "exp"
        d.mkdir()
        os.symlink(victim, d / R.EXPORT_MARKER)
        self.assertIn("symbolic link", self.assert_refused(d, True, [self.a]))
        self.assertEqual(victim.read_text(encoding="utf-8"), "synthetic victim")
        d = _dir("c11_index_link") / "exp"
        d.mkdir()
        os.symlink(victim, d / R.INDEX_NAME)
        self.assert_refused(d, True, [self.a])
        self.assertEqual(victim.read_text(encoding="utf-8"), "synthetic victim")
        d = _dir("c11_record_link") / "exp"
        d.mkdir()
        os.symlink(victim, d / "rec-a.json")
        self.assert_refused(d, True, [self.a])
        self.assertEqual(victim.read_text(encoding="utf-8"), "synthetic victim")

    def test_crlf_only_change_is_tolerated_a_real_change_is_not(self):
        d = _dir("c11_crlf") / "exp"
        R.write_records([self.a, self.b], d)
        p = d / "rec-b.json"
        p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))              # a Windows checkout of the export
        R.write_records([self.a], d)                                        # stale rec-b removed: unchanged
        self.assertFalse(p.exists())
        d = _dir("c11_changed") / "exp"
        R.write_records([self.a, self.b], d)
        p = d / "rec-b.json"
        p.write_bytes(p.read_bytes().replace(b"gamma", b"GAMMA"))
        before = _tree_bytes(d)
        self.assertIn("rec-b.json", self.assert_refused(d, True, [self.a]))
        self.assertEqual(_tree_bytes(d), before)
        removable, unsafe = R.stale_product_files(d, ["rec-a.json", R.INDEX_NAME])
        self.assertEqual((removable, [n for n, _w in unsafe]), ([], ["rec-b.json"]))

    def test_a_legacy_crlf_export_is_reexported_to_lf(self):
        """Every record, the index and the export marker converted to CR LF (a legacy Windows export) and an
        unrelated notes file added; a re-export without one record: the stale record is removed, the notes file is
        byte-identical, and the survivors, index and marker are LF with matching recorded digests.  Through the
        command line the run folder's own check (report.py) refuses a file its run marker does not list, so there
        the notes file is moved out first (the refusal changes nothing); every text file of the run converted to
        CR LF is accepted."""
        for via_cli in (False, True):
            if via_cli:
                tg = _dir("c11_legacy_cli_in") / "targums"
                _sefaria(tg / "a.json", "Legacy A " + WIDE, "CC-BY-SA")
                _sefaria(tg / "b.json", "Legacy B", "CC-BY-SA", title="Onkelos Genesis")
                out = _out("c11_legacy_cli")
                code, _o, err = _run(["versions", "import", "--targum-dir", tg, "--out", out, "--quiet"])
                self.assertEqual(code, 0, err)
                d = out / RECORDS
            else:
                d = _dir("c11_legacy") / "exp"
                R.write_records([self.a, self.b], d)
            names = sorted(p.name for p in d.iterdir())
            self.assertEqual(len(names), 4, names)
            converted = [p for p in (out.rglob("*") if via_cli else d.iterdir()) if p.is_file() and p.suffix != ".gz"]
            for q in converted:
                q.write_bytes(q.read_bytes().replace(b"\n", b"\r\n"))
            notes = d / "NOTES.txt"
            notes.write_bytes(b"owner notes\r\nkept as they are\n")
            notes_before = notes.read_bytes()
            if via_cli:
                (tg / "b.json").unlink()
                before = _tree_bytes(out)
                code, _o, err = _run(["versions", "import", "--targum-dir", tg, "--out", out, "--quiet"])
                self.assertEqual(code, CLI.EXIT_USAGE, err)
                self.assertIn("its run marker does not list (%s/NOTES.txt)" % RECORDS, err)
                self.assertEqual(_tree_bytes(out), before)
                moved = notes.parent.parent.parent / "NOTES.txt"
                notes.rename(moved)
                code, _o, err = _run(["versions", "import", "--targum-dir", tg, "--out", out, "--quiet"])
                self.assertEqual(code, 0, err)
                moved.rename(notes)
                self.assertEqual([p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()
                                  and p != notes and p.suffix != ".gz" and b"\r" in p.read_bytes()], [])
            else:
                R.write_records([self.a], d)
            survivors = sorted(p.name for p in d.iterdir())
            self.assertEqual(len(survivors), 4, survivors)                   # one record + index + marker + notes
            self.assertEqual(notes.read_bytes(), notes_before)
            marker = json.loads((d / R.EXPORT_MARKER).read_bytes())
            self.assertEqual(len(marker["removed_stale"]), 1)
            self.assertFalse((d / marker["removed_stale"][0]).exists())
            for name in survivors:
                if name == notes.name:
                    continue
                self.assertNotIn(b"\r", (d / name).read_bytes(), name)
            self.assertEqual({f["name"] for f in marker["files"]} | {R.EXPORT_MARKER, notes.name}, set(survivors))
            for f in marker["files"]:
                self.assertEqual(f["sha256"], hashlib.sha256((d / f["name"]).read_bytes()).hexdigest(), f["name"])
            if via_cli:
                listed = {e["path"]: e for e in RP.read_run_marker(out)["files"]}
                for name in survivors:
                    if name == notes.name:
                        continue
                    rel = "%s/%s" % (RECORDS, name)
                    self.assertTrue(RP.digest_matches(out / rel, listed[rel]["sha256"]), rel)
                    self.assertEqual(listed[rel]["sha256"], hashlib.sha256((out / rel).read_bytes()).hexdigest(),
                                     rel)


# =====================================================================================================
# Round 6: every refusal has a way on that works, and the folder settles
# =====================================================================================================

def _failing_write(name: str, half: bool = False, times: int = 1):
    """``Path.write_bytes`` failing for a full disk (ENOSPC, simulated) on the file called ``name``, ``times``
    times; ``half``: the file is left with the first half of the bytes, as a full disk leaves it."""
    orig = Path.write_bytes
    state = {"n": 0}

    def write_bytes(self, data):
        if self.name == name and state["n"] < times:
            state["n"] += 1
            if half:
                orig(self, data[: len(data) // 2])
            raise OSError(errno.ENOSPC, "No space left on device (simulated)", str(self))
        return orig(self, data)
    return mock.patch.object(Path, "write_bytes", write_bytes)


def _strip_ledger(out: Path) -> None:
    """Make ``out`` look like a folder written before record ledgers were kept (2bebbc3): no ledger file and no
    run-marker entry for it (simulated; the scripts in the round-6 report run the real 2bebbc3 tree)."""
    (out / CLI.LEDGER_REL).unlink()
    marker = json.loads((out / RP.RUN_MARKER).read_bytes())
    marker["files"] = [e for e in marker["files"] if e["path"] != CLI.LEDGER_REL]
    (out / RP.RUN_MARKER).write_bytes(RP.dumps_json(marker))


def _graft(src: Path, dst: Path, scopes) -> None:
    """Copy the files of ``scopes`` (as ``src``'s run marker lists them) into ``dst`` and list them in its marker,
    the way a later run of the same folder would have written them (simulated: one folder holding a comparison of
    one input and the records export of another, as a 2bebbc3 ``versions import`` given another input leaves it)."""
    sm = json.loads((src / RP.RUN_MARKER).read_bytes())
    dm = json.loads((dst / RP.RUN_MARKER).read_bytes())
    moved = [e for e in sm["files"] if e.get("scope") in scopes]
    paths = {e["path"] for e in moved}
    for e in moved:
        (dst / e["path"]).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / e["path"], dst / e["path"])
    dm["files"] = sorted([e for e in dm["files"] if e["path"] not in paths] + moved, key=lambda e: e["path"])
    (dst / RP.RUN_MARKER).write_bytes(RP.dumps_json(dm))


class FolderSettlesTests(unittest.TestCase):
    """Round-6 verifier problems: an interrupted take-out is completed by its rerun (a4); a byte-identical copy of
    a kept Targum file never makes a take-out delete output whose source is held open (a7); a half-written
    summary is put back (a3); English reports are tied to the digest of their source (a5b); folders written
    before record ledgers were kept are judged from the digest they pin (a6, La-Lg); ``all`` rewrites the records
    export (the refresh p1-p5); advice is re-judged before it is printed (the ping-pong q1-q3, M1-M5); licence
    manifests that cannot be used are named on the console and in ``versions list --json`` (U6)."""

    @classmethod
    def setUpClass(cls):
        cls.zip = _hebps_zip(_dir("r6_hebps") / "Vulgate_HebPs.zip")
        cls.sha = hashlib.sha256(cls.zip.read_bytes()).hexdigest()

    def cli(self, argv, env=None):
        with mock.patch.dict(sword.KNOWN_ZIP_SHA256, {"vulgate_hebps": self.sha}):
            return _run(argv, env=env)

    def opted_in_folder(self, name: str, compare: bool = True) -> Path:
        out = _out(name)
        if compare:
            code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9", "--hebps-zip", self.zip,
                                      "--accept-crosswire-pd-label", "--out", out] + World.args())
            self.assertEqual(code, 0, err)
        code, _o, err = self.cli(["versions", "import", "--hebps-zip", self.zip, "--accept-crosswire-pd-label",
                                  "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        return out

    def test_an_interrupted_take_out_is_completed_by_its_rerun(self):
        """a4: ``versions list --out`` / ``all`` take the HebPs output out (opt-in withdrawn) and stop on a full
        disk after the records were withdrawn; the rerun the message names exits 0 and the record is gone (round-5
        code: the rerun was refused for the records export it had itself been rewriting)."""
        for argv, failname in ((["versions", "list", "--hebps-zip", self.zip, "--quiet"], Path(RP.VERSIONS_JSON).name),
                               (["all", "--book", "psalms", "--hebps-zip", self.zip] + World.args(),
                                Path(RP.WITNESS_JSON).name)):
            out = self.opted_in_folder("r6_a4")
            with _failing_write(failname):
                code, _o, err = self.cli(argv + ["--out", out])
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("is marked incomplete", err)
            self.assertIn("rerun `all --book psalms`" if argv[0] == "all" else "rerun `versions list`", err)
            code, _o, err = self.cli(argv + ["--out", out])
            self.assertEqual(code, 0, (argv[0], err))
            self.assertFalse((out / RECORDS / HEBPS_FILE).exists())
            self.assertNotIn("HEBPSTEXT", _all_text(out))
            self.assertNotIn(HEBPS_ID, _all_text(out))
            self.assertTrue(RP.read_run_marker(out)["last_run_complete"])

    def test_a_take_out_stopped_inside_the_withdrawal_is_completed(self):
        """V3: the take-out stops inside ``registry.withdraw_records`` after it removed the record file (at the index
        write, at the export-marker write) or at that removal; the advised rerun -- the same command -- completes
        it (the journal says a take-out of the export was in progress: a record file it removed counts as removed),
        ``all`` given the versional inputs too (it completes the take-out, then rewrites the export, whose marker
        never names the record taken out).  A take-out the
        withdrawal would refuse (a record kept changed by hand) is refused before anything is written: no journal,
        no incomplete marker, every file unchanged."""
        unlink = Path.unlink

        def failing_unlink(name):
            state = {"n": 0}

            def ul(self, *a, **k):
                if self.name == name and state["n"] == 0:
                    state["n"] += 1
                    raise OSError(errno.EACCES, "Permission denied (simulated)", str(self))
                return unlink(self, *a, **k)
            return mock.patch.object(Path, "unlink", ul)
        tg = _dir("r7_v3_tg") / "tg"
        _sefaria_psalm9(tg / "x.json", "Keep", "SYNTHKEEPMARK")
        cases = [(["versions", "list", "--quiet"], _failing_write(R.INDEX_NAME)),
                 (["versions", "list", "--quiet"], _failing_write(R.EXPORT_MARKER)),
                 (["versions", "list", "--quiet"], failing_unlink(HEBPS_FILE)),
                 (["all", "--book", "psalms"] + World.args(), _failing_write(R.INDEX_NAME))]
        for argv, failing in cases:
            with self.subTest(argv=argv[:2]):
                out = _out("r7_v3")
                for a in (["compare", "--book", "psalms", "--chapter", "9"] + World.args(), ["versions", "import"]):
                    code, _o, err = self.cli(a + ["--hebps-zip", self.zip, "--accept-crosswire-pd-label",
                                                  "--targum-dir", tg, "--out", out])
                    self.assertEqual(code, 0, err)
                with failing:
                    code, _o, err = self.cli(argv + ["--hebps-zip", self.zip, "--targum-dir", tg, "--out", out])
                self.assertEqual(code, CLI.EXIT_USAGE, err)
                code, _o, err = self.cli(argv + ["--hebps-zip", self.zip, "--targum-dir", tg, "--out", out])
                self.assertEqual(code, 0, (argv, err))
                text = _all_text(out)
                self.assertNotIn("HEBPSTEXT", text)
                self.assertNotIn(HEBPS_ID, text)
                self.assertIn("SYNTHKEEPMARK", text)
                self.assertTrue(RP.read_run_marker(out)["last_run_complete"])
        # refused dry, before the first write
        out = self.opted_in_folder("r7_v3_dry")
        keep = out / RECORDS / R.INDEX_NAME
        data = json.loads(keep.read_bytes())
        data["note_by_hand"] = "edited"
        keep.write_bytes(RP.dumps_json(data))
        marker = json.loads((out / RP.RUN_MARKER).read_bytes())
        for e in marker["files"]:
            if e["path"] == "%s/%s" % (RECORDS, R.INDEX_NAME):
                e["sha256"] = hashlib.sha256(keep.read_bytes()).hexdigest()    # the run marker vouches for it
        (out / RP.RUN_MARKER).write_bytes(RP.dumps_json(marker))
        before = _tree_bytes(out)
        code, _o, err = self.cli(["versions", "list", "--hebps-zip", self.zip, "--out", out])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("changed since the export marker recorded it", err)
        self.assertNotIn("marked incomplete", err)
        self.assertEqual(_tree_bytes(out), before)

    _KILLED = (
        "import os, sys, pathlib\n"
        "n, out, argv = int(sys.argv[1]), os.path.realpath(sys.argv[2]), sys.argv[3:]\n"
        "from studio.trilingual import cli\n"
        "orig, count = pathlib.Path.write_bytes, [0]\n"
        "def wb(self, data):\n"
        "    r = orig(self, data)\n"
        "    if os.path.realpath(str(self)).startswith(out + os.sep):\n"
        "        count[0] += 1\n"
        "        if count[0] == n:\n"
        "            os._exit(137)\n"
        "    return r\n"
        "pathlib.Path.write_bytes = wb\n"
        "sys.exit(cli.main(argv))\n")

    def test_a_rerun_completes_a_run_killed_outright(self):
        """V4: a run killed outright (``os._exit`` right after its 3rd / 6th file write: simulated SIGKILL, so no
        ``mark_incomplete``) leaves changed and unlisted files.  The same command completes it (the files it
        logged in ``.trilingual-pending.jsonl`` under a scope both runs claim are suspects: rewritten, never read);
        a run that does not claim that scope, and a file changed that the log does not name, are still refused
        with every file unchanged."""
        tg = _dir("r7_v4_tg") / "tg"
        _sefaria_psalm9(tg / "x.json", "Killed", "SYNTHKILLMARK")
        env = {k: v for k, v in os.environ.items() if not k.startswith("CTS_TRILINGUAL_")}
        env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        for n in (3, 6):
            with self.subTest(write=n):
                out = _out("r7_v4")
                for ch in ("9", "10"):
                    code, _o, err = _run(["compare", "--book", "psalms", "--chapter", ch, "--out", out] + World.args())
                    self.assertEqual(code, 0, err)
                argv = ["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg, "--out", out] + \
                    World.args()
                r = subprocess.run([sys.executable, "-B", "-c", self._KILLED, str(n), str(out)]
                                   + [str(a) for a in argv], cwd=str(_dir("r7_v4_cwd")), env=env, capture_output=True,
                                   timeout=300)
                self.assertEqual(r.returncode, 137, r.stderr.decode("utf-8", "replace"))
                self.assertFalse(RP.read_run_marker(out)["last_run_complete"])
                self.assertTrue((out / CLI.PENDING_REL).is_file())
                before = _tree_bytes(out)
                code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "10", "--out", out] + World.args())
                self.assertEqual(code, CLI.EXIT_USAGE, err)
                self.assertEqual(_tree_bytes(out), before)
                edited = _dir("r7_v4_edit") / "out"
                shutil.copytree(out, edited)
                # write 3: a file of the scope both runs claim that the killed run had not logged yet; write 6: a
                # file of a scope only the earlier run wrote
                md = next(p for p in sorted(edited.rglob("*_09_Trilingual.json.gz" if n == 3
                                                         else "*_10_Trilingual.md")))
                md.write_bytes(md.read_bytes() + b"edited by hand\n")
                before_edit = _tree_bytes(edited)
                code, _o, err = _run([str(a).replace(str(out), str(edited)) for a in argv])
                self.assertEqual(code, CLI.EXIT_USAGE, err)
                self.assertIn("changed since the run that wrote them", err)
                self.assertEqual(_tree_bytes(edited), before_edit)
                code, _o, err = _run(argv)
                self.assertEqual(code, 0, err)
                self.assertTrue(RP.read_run_marker(out)["last_run_complete"])
                self.assertFalse((out / CLI.PENDING_REL).exists())
                self.assertIn("SYNTHKILLMARK", _all_text(out))
                code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "10", "--targum-dir", tg,
                                      "--out", out] + World.args())
                self.assertEqual(code, 0, err)

    def test_a_byte_identical_copy_never_takes_out_output_whose_source_is_held(self):
        """a7: a Windows Explorer copy ('x - Copy.json', 'x (1).json') of the kept a/x.json, not on the kept list,
        sorts first and takes the base id.  The source at the ledger's path is unchanged and held open, so
        ``versions list --out`` takes nothing out (round-5 code: it judged the copy and removed four files): it
        refuses, changes nothing and names ``all --book psalms``, which rewrites the folder from a/x.json under
        its new id -- no text lost, the copy never exported."""
        for copyname in ("x - Copy.json", "x (1).json"):
            tg = _dir("r6_a7") / "tg"
            _sefaria_psalm9(tg / "a" / "x.json", "Dup", "TEXTA")
            _licence_manifest(tg, {"kept": [{"path": "a/x.json", "licence": "CC-BY-SA"}]})
            out = _out("r6_a7")
            code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg, "--out", out]
                                 + World.args())
            self.assertEqual(code, 0, err)
            code, _o, err = _run(["versions", "import", "--targum-dir", tg, "--out", out, "--quiet"])
            self.assertEqual(code, 0, err)
            shutil.copyfile(tg / "a" / "x.json", tg / "a" / copyname)
            before = _tree_bytes(out)
            code, _o, err = _run(["versions", "list", "--targum-dir", tg, "--out", out, "--quiet"])
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertEqual(_tree_bytes(out), before)
            self.assertNotIn("taking out", err)
            self.assertIn("its source (a/x.json) now loads under another id", err)
            self.assertIn("run `all --book psalms` with the current inputs", err)
            code, _o, err = _run(["all", "--book", "psalms", "--targum-dir", tg, "--out", out] + World.args())
            self.assertEqual(code, 0, err)
            self.assertIn("TEXTA", _all_text(out))
            index = json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())["records"]
            self.assertEqual([m["source_path"] for m in index], ["a/x.json"])
            ledger = json.loads((out / CLI.LEDGER_REL).read_bytes())["records"]
            self.assertEqual({e["source"] for e in ledger.values()}, {"a/x.json"})

    def test_a_case_or_nfd_copy_of_a_kept_file_never_takes_its_output_out(self):
        """V6: a byte-identical copy of a kept Targum file whose name differs only in letter case or by Unicode
        normalisation (NFD) makes the manifest's kept row ambiguous, so the source loads local_only -- because of
        the copy, not because the owner left it out.  ``versions list --out`` and ``all`` stay closed and take
        nothing out: refused (cannot check), every file unchanged, and the message names the ambiguous row.
        (Linux holds both names; a case-insensitive Windows or macOS folder cannot hold the case-only copy.)"""
        import unicodedata
        orig = "\u00e9x.json"
        for copy in ("\u00c9x.json", unicodedata.normalize("NFD", orig)):
            for argv in (["versions", "list"], ["all", "--book", "psalms"] + World.args()):
                with self.subTest(copy=ascii(copy), argv=argv[:2]):
                    tg = _dir("r7_v6_tg") / "tg"
                    _sefaria_psalm9(tg / "a" / orig, "Dup", "SYNTHCASEMARK")
                    _licence_manifest(tg, {"kept": [{"relative_path": "a\\" + orig, "license": "CC-BY-SA"}]})
                    out = _out("r7_v6")
                    for a in (["compare", "--book", "psalms", "--chapter", "9"] + World.args(),
                              ["versions", "import", "--quiet"]):
                        code, _o, err = _run(a + ["--targum-dir", tg, "--out", out])
                        self.assertEqual(code, 0, err)
                    shutil.copyfile(tg / "a" / orig, tg / "a" / copy)
                    before = _tree_bytes(out)
                    code, _o, err = _run(argv + ["--targum-dir", tg, "--out", out])
                    self.assertEqual(code, CLI.EXIT_USAGE, err)
                    self.assertIn("matches several files", err)
                    self.assertNotIn("taking out", err)
                    self.assertEqual(_tree_bytes(out), before)

    def test_a_half_written_summary_is_put_back(self):
        """a3: the summary is written half and the disk is full.  The bytes it found go back, so 'nothing was
        changed' is true when the run's products were identical; otherwise the folder is marked incomplete; when
        even the restore fails the half-written summary is listed with its bytes.  Each time the rerun exits 0
        (round-5 code: the half-written summary was neither restored nor listed, and every rerun was refused)."""
        for grow, times in ((False, 1), (True, 1), (False, 2), (True, 2)):
            tg = _dir("r6_a3") / "tg"
            _sefaria_psalm9(tg / "a" / "x.json", "A", "TEXTA")
            out = _out("r6_a3")
            argv = ["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg, "--out", out] + World.args()
            code, _o, err = _run(argv)
            self.assertEqual(code, 0, err)
            if grow:
                _sefaria_psalm9(tg / "b" / "y.json", "B", "TEXTB")
            before = _tree_bytes(out)
            with _failing_write(RP.SUMMARY_NAME, half=True, times=times):
                code, _o, err = _run(argv)
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            case = (grow, times)
            if not grow and times == 1:
                self.assertIn("nothing in %s was changed" % out, err)
                self.assertEqual(_tree_bytes(out), before)
            else:
                self.assertNotIn("was changed", err, case)
                self.assertIn("is marked incomplete", err, case)
                listed = {e["path"]: e for e in RP.read_run_marker(out)["files"]}
                self.assertTrue(RP.digest_matches(out / RP.SUMMARY_NAME, listed[RP.SUMMARY_NAME]["sha256"]), case)
            code, _o, err = _run(argv)
            self.assertEqual(code, 0, (case, err))
            self.assertTrue(RP.read_run_marker(out)["last_run_complete"], case)

    def test_an_english_source_cut_short_or_changed_is_not_vouched_for(self):
        """a5b: an English report, then its source cut short (no verse left) or changed in place: ``versions list
        --out`` refuses and changes nothing (round-5 code: exit 0, the old report kept and vouched for); the
        changed source is settled by ``english --book psalms``, the rerun the message names."""
        opt = {"CTS_TRILINGUAL_ENGLISH_OPEN": "1"}
        for label in ("cut", "changed"):
            eng = _dir("r6_a5b")
            (eng / "Psalms.txt").write_text(ENGLISH_PSALMS, encoding="utf-8")
            out = _out("r6_a5b")
            code, _o, err = _run(["english", "--book", "psalms", "--english-dir", eng, "--out", out] + World.args(),
                                 env=opt)
            self.assertEqual(code, 0, err)
            src = eng / "Psalms.txt"
            if label == "cut":
                src.write_bytes(src.read_bytes()[:40])
            else:
                src.write_text(ENGLISH_PSALMS.replace("in English", "OTHERTEXT"), encoding="utf-8")
            before = _tree_bytes(out)
            code, _o, err = _run(["versions", "list", "--english-dir", eng, "--out", out, "--quiet"], env=opt)
            self.assertEqual(code, CLI.EXIT_USAGE, (label, err))
            self.assertEqual(_tree_bytes(out), before, label)
            self.assertIn("english:psalms", err)
            if label == "cut":
                self.assertIn("holds no verse of the book", err)
                self.assertNotIn("run `english", err)
            else:
                self.assertIn("its Saints English source was changed since the report was built from it", err)
                self.assertIn("run `english --book psalms` with the current inputs", err)
                code, _o, err = _run(["english", "--book", "psalms", "--english-dir", eng, "--out", out]
                                     + World.args(), env=opt)
                self.assertEqual(code, 0, err)
                sec = json.loads((out / RP.section_rel(RP.english_section_name("psalms"))).read_bytes())
                (rec,) = [x for x in sec["inputs"] if x.get("name") == "english/psalms"]
                self.assertEqual(rec["sha256"], hashlib.sha256(src.read_bytes()).hexdigest())
                code, _o, err = _run(["versions", "list", "--english-dir", eng, "--out", out, "--quiet"], env=opt)
                self.assertEqual(code, 0, err)

    def test_a_folder_without_a_record_ledger_is_judged_from_the_pinned_zip(self):
        """a6 / La-Lg (U4): a folder written before record ledgers were kept (simulated) with the HebPs record:
        the same inputs and opt-in keep it and write the ledger (seeded from the module's pinned sha256); the
        opt-in withdrawn, ``versions list --out`` and ``all`` take it out (round-5 code: every command refused
        the folder, 'no entry'); without the module given every command still refuses (cannot check)."""
        legacy = self.opted_in_folder("r6_legacy")
        _strip_ledger(legacy)
        same = _out("r6_legacy_same")
        shutil.copytree(legacy, same, dirs_exist_ok=True)
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9", "--hebps-zip", self.zip,
                                  "--accept-crosswire-pd-label", "--out", same] + World.args())
        self.assertEqual(code, 0, err)
        entry = json.loads((same / CLI.LEDGER_REL).read_bytes())["records"][HEBPS_ID]
        self.assertEqual((entry["input"], entry["sha256"]), ("hebps_zip", self.sha))
        for argv in (["versions", "list", "--hebps-zip", self.zip, "--quiet"],
                     ["all", "--book", "psalms", "--hebps-zip", self.zip] + World.args()):
            out = _out("r6_legacy_takeout")
            shutil.copytree(legacy, out, dirs_exist_ok=True)
            code, _o, err = self.cli(argv + ["--out", out])
            self.assertEqual(code, 0, (argv[0], err))
            self.assertIn("taking out earlier open output", err)
            self.assertNotIn(HEBPS_ID, _all_text(out))
            self.assertNotIn("HEBPSTEXT", _all_text(out))
        before = _tree_bytes(legacy)
        code, _o, err = self.cli(["versions", "list", "--accept-crosswire-pd-label", "--out", legacy, "--quiet"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("this run is not given the Vulgate_HebPs input it comes from", err)
        self.assertEqual(_tree_bytes(legacy), before)
        # another ZIP pinned since (a refreshed module): the folder's export pins the old digest, so the module
        # given now is judged as another file (not seeded from the new pin); ``all`` rewrites everything from it
        zip2 = _dir("r6_legacy_zip2") / "Vulgate_HebPs.zip"
        shutil.copyfile(self.zip, zip2)
        with zipfile.ZipFile(zip2, "a") as zf:
            zf.comment = b"refreshed (synthetic)"
        sha2 = hashlib.sha256(zip2.read_bytes()).hexdigest()
        self.assertNotEqual(sha2, self.sha)
        out = _out("r6_legacy_repinned")
        shutil.copytree(legacy, out, dirs_exist_ok=True)
        before = _tree_bytes(out)
        with mock.patch.dict(sword.KNOWN_ZIP_SHA256, {"vulgate_hebps": sha2}):
            code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--hebps-zip", zip2,
                                  "--accept-crosswire-pd-label", "--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("is another file than the one earlier output was built from", err)
            self.assertIn("run `all --book psalms` with the current inputs", err)
            self.assertEqual(_tree_bytes(out), before)
            code, _o, err = _run(["all", "--book", "psalms", "--hebps-zip", zip2, "--accept-crosswire-pd-label",
                                  "--out", out] + World.args())
            self.assertEqual(code, 0, err)
        self.assertEqual(json.loads((out / CLI.LEDGER_REL).read_bytes())["records"][HEBPS_ID]["sha256"], sha2)

    def test_a_targum_folder_without_a_ledger_is_judged_from_its_export(self):
        """U4, Sefaria: the sha256 the records export's index records for a Targum record seeds its entry for the
        export only (V1: per output), so an identical rerun of the comparison (which rewrites it) goes on; once the
        source changed, the comparison that records no digest cannot be checked and ``all`` (which rewrites it and
        the export) is advised and passes; a compare-only folder has no digest to pin either, so its record stays
        unchecked and the advice names the compare rerun, which passes."""
        tg = _dir("r6_legacy_tg") / "tg"
        _sefaria_psalm9(tg / "x.json", "Legacy", "LEGACYTXT")
        out = _out("r6_legacy_tg")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        code, _o, err = _run(["versions", "import", "--targum-dir", tg, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        _strip_ledger(out)
        copy = _out("r6_legacy_tg_copy")
        shutil.copytree(out, copy, dirs_exist_ok=True)
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg, "--out", copy]
                             + World.args())
        self.assertEqual(code, 0, err)
        self.assertTrue((copy / CLI.LEDGER_REL).is_file())
        _sefaria_psalm9(tg / "x.json", "Legacy", "LEGACYTXT2")
        before = _tree_bytes(out)
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", tg, "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("has no entry for it", err)
        self.assertIn("run `all --book psalms` with the current inputs", err)
        self.assertEqual(_tree_bytes(out), before)
        code, _o, err = _run(["all", "--book", "psalms", "--targum-dir", tg, "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assertIn("LEGACYTXT2", _all_text(out))
        # compare only: nothing pins the digest
        bare = _out("r6_legacy_tg_bare")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg, "--out", bare]
                             + World.args())
        self.assertEqual(code, 0, err)
        _strip_ledger(bare)
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", tg, "--out", bare] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("has no entry for it", err)
        self.assertIn("run `compare --book psalms --chapter 9` with the current inputs", err)
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg, "--out", bare]
                             + World.args())
        self.assertEqual(code, 0, err)

    def test_a_legacy_export_never_vouches_for_a_comparison_of_another_file(self):
        """V1: a 2bebbc3-shaped folder (no record ledger) whose comparison was built from a/x.json, the owner then
        moved a/x.json out of the input and added a same-titled b/y.json, and ``versions import`` exported it under
        the same id.  The export's index digest (b/y.json) seeds the export only: the comparison records no digest,
        so every command that does not rewrite it -- ``versions list --out`` included -- is refused with every file
        unchanged, and the advised comparison rerun passes and drops the old text."""
        base = _dir("r7_v1")
        tg_a, tg_b = base / "tg_a", base / "tg_b"
        _sefaria_psalm9(tg_a / "a" / "x.json", "Dup", "SYNTHOLDMARK")
        _sefaria_psalm9(tg_b / "b" / "y.json", "Dup", "SYNTHNEWMARK")
        out = _out("r7_v1_folder")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg_a, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        other = _out("r7_v1_export")
        code, _o, err = _run(["versions", "import", "--targum-dir", tg_b, "--out", other, "--quiet"])
        self.assertEqual(code, 0, err)
        _graft(other, out, ("versions-records", "versions"))
        _strip_ledger(out)
        before = _tree_bytes(out)
        self.assertIn("SYNTHOLDMARK", _all_text(out))
        for argv in (["versions", "list"], ["compare", "--book", "psalms", "--chapter", "10"], ["manifest"],
                     ["versions", "import"]):
            code, _o, err = _run(argv + ["--targum-dir", tg_b, "--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            self.assertIn("has no entry for it", err)
            self.assertIn("run `compare --book psalms --chapter 9` with the current inputs", err)
            self.assertEqual(_tree_bytes(out), before, argv)
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg_b, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        text = _all_text(out)
        self.assertNotIn("SYNTHOLDMARK", text)
        self.assertIn("SYNTHNEWMARK", text)

    def test_all_never_drops_a_record_only_because_its_source_is_absent(self):
        """V2: ``all`` rewrites the records export, but a record whose source is only absent from the input given
        (its file deleted, or ``--targum-dir`` naming a sub-folder) is no positive knowledge: ``all`` is refused
        with every file unchanged, like ``versions list --out``, and names ``versions import`` as the explicit
        choice that drops it -- which passes."""
        for variant in ("deleted", "sub-folder"):
            with self.subTest(variant=variant):
                tg = _dir("r7_v2_" + variant) / "tg"
                _sefaria_psalm9(tg / "ps" / "x.json", "PsVer", "SYNTHPSMARK")
                _sefaria(tg / "ex" / "b.json", "ExodusVer", "CC-BY-SA")
                out = _out("r7_v2_" + variant)
                code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg,
                                      "--out", out] + World.args())
                self.assertEqual(code, 0, err)
                code, _o, err = _run(["versions", "import", "--targum-dir", tg, "--out", out, "--quiet"])
                self.assertEqual(code, 0, err)
                given = tg
                if variant == "deleted":
                    (tg / "ex" / "b.json").unlink()
                else:
                    given = tg / "ps"
                before = _tree_bytes(out)
                self.assertTrue(any("exodus" in k for k in before if k.startswith("versions/records/")))
                for argv in (["all", "--book", "psalms"], ["versions", "list"]):
                    code, _o, err = _run(argv + ["--targum-dir", given, "--out", out] + World.args())
                    self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
                    self.assertIn("is not in the Targum folder given", err)
                    self.assertIn("run `versions import` with the current inputs", err)
                    self.assertIn("an explicit choice: `all` never drops a record only because its source is "
                                  "absent", err)
                    self.assertEqual(_tree_bytes(out), before, argv)
                code, _o, err = _run(["versions", "import", "--targum-dir", given, "--out", out] + World.args())
                self.assertEqual(code, 0, err)
                self.assertFalse(any("exodus" in k for k in _tree_bytes(out) if k.startswith("versions/records/")))

    def test_the_advice_does_not_ping_pong(self):
        """q1-q3 / M1-M5 / p1-p5: every refusal advises a command that passes, and the refusals agree on it.

        * Chapters 9 and 10 compared by two opted-in runs, then the opt-in withdrawn: each chapter run is refused
          for the other chapter, and both advise the run that rewrites both, which passes.
        * Chapter 9 compared and the records exported with a Targum record, then its file changed in place:
          ``compare``, ``versions import`` and ``versions list --out`` are each refused and each advises
          ``all --book psalms`` (round-5 code: no single command, as each settles only its own scope), which
          passes and holds the new text only.
        The real-data cross-book cases (refresh3.sh, legacy2.sh: chapter runs of two books advising each other in
        round 5) need two books; this module's synthetic exports hold Psalms only."""
        out = _out("r6_pingpong")
        for ch in ("9", "10"):
            code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", ch, "--hebps-zip", self.zip,
                                      "--accept-crosswire-pd-label", "--out", out] + World.args())
            self.assertEqual(code, 0, err)
        before = _tree_bytes(out)
        advice = "run `compare --book psalms --chapter 9,10` with the current inputs: it rewrites every scope"
        for ch in ("9", "10"):
            code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", ch, "--hebps-zip", self.zip,
                                      "--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn(advice, err)
            self.assertEqual(_tree_bytes(out), before)
        code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "9,10", "--hebps-zip", self.zip,
                                  "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assertNotIn(HEBPS_ID, _all_text(out))

        out = _out("r6_pingpong_tg")
        tg = _dir("r6_pingpong_tg") / "tg"
        _sefaria_psalm9(tg / "x.json", "Pong", "PONGOLD")
        for argv in (["compare", "--book", "psalms", "--chapter", "9"], ["versions", "import", "--quiet"]):
            code, _o, err = self.cli(argv + ["--targum-dir", tg, "--out", out] + World.args())
            self.assertEqual(code, 0, err)
        _sefaria_psalm9(tg / "x.json", "Pong", "PONGNEW")              # the same id, other bytes: changed in place
        before = _tree_bytes(out)
        advice = "run `all --book psalms` with the current inputs: it rewrites every scope that holds them"
        for argv in (["compare", "--book", "psalms", "--chapter", "9"], ["versions", "import"], ["versions", "list"]):
            code, _o, err = self.cli(argv + ["--targum-dir", tg, "--out", out] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
            self.assertIn("was changed in place", err)
            self.assertIn(advice, err)
            self.assertNotIn("No single command", err)
            self.assertEqual(_tree_bytes(out), before)
        code, _o, err = self.cli(["all", "--book", "psalms", "--targum-dir", tg, "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        text = _all_text(out)
        self.assertNotIn("PONGOLD", text)
        self.assertIn("PONGNEW", text)

    def test_an_interrupted_run_names_a_rerun_that_settles_it(self):
        """The interrupted command does not rewrite every scope concerned (an earlier run's chapter file is gone
        too): the message names the ``all`` that does, and says the interrupted command alone cannot."""
        out = _out("r6_settle")
        for ch in ("9", "10"):
            code, _o, err = _run(["compare", "--book", "psalms", "--chapter", ch, "--out", out] + World.args())
            self.assertEqual(code, 0, err)
        tg = _dir("r6_settle_tg") / "tg"
        _sefaria_psalm9(tg / "x.json", "Settle", "SETTLETXT")        # the rerun's Markdown changes
        orig = RP.ReportWriter.write_json

        def full_disk(w, rel, *a, **k):
            if str(rel).endswith("_Trilingual.json.gz"):
                raise OSError(errno.ENOSPC, "No space left on device (simulated)")
            return orig(w, rel, *a, **k)
        with mock.patch.object(RP.ReportWriter, "write_json", full_disk):
            code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg, "--out", out]
                                 + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("is marked incomplete", err)
        (out / RP.chapter_md_rel("psalms", 10)).unlink()
        code, _o, err = _run(["manifest", "--book", "psalms", "--targum-dir", tg, "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("stopped before it finished", err)
        # judged on this folder first (U3): offered with this run's inputs and opt-ins
        self.assertIn("run `all --book psalms` with the same inputs and owner opt-ins as this run: it rewrites every "
                      "scope concerned (`compare --book psalms --chapter 9` alone cannot: it does not rewrite them "
                      "all)", err)
        code, _o, err = _run(["all", "--book", "psalms", "--targum-dir", tg, "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assertTrue(RP.read_run_marker(out)["last_run_complete"])

    def test_a_local_all_leaves_the_records_export_alone(self):
        """Only an open ``all`` claims the records export: a local run judges no record, so rewriting the export
        there would drop the records of an input it is not given.  A local folder with a HebPs and a Targum record,
        then a local ``all`` given the HebPs ZIP only: both records stay, byte for byte."""
        tg = _dir("r6_local_tg") / "tg"
        _sefaria_psalm9(tg / "x.json", "Local", "LOCALTXT")
        out = _out("r6_local")
        code, _o, err = self.cli(["versions", "import", "--hebps-zip", self.zip, "--targum-dir", tg,
                                  "--include-local-only", "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        before = {n: b for n, b in _tree_bytes(out).items() if n.startswith(RECORDS + "/")}
        self.assertEqual(len([n for n in before if n.endswith(".json") and "index" not in n and
                              not n.split("/")[-1].startswith(".")]), 2, sorted(before))
        code, _o, err = self.cli(["all", "--book", "psalms", "--hebps-zip", self.zip, "--include-local-only",
                                  "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        after = {n: b for n, b in _tree_bytes(out).items() if n.startswith(RECORDS + "/")}
        self.assertEqual(after, before)

    def test_an_unusable_licence_manifest_is_named_on_the_console(self):
        """U6: a licence manifest giving a key twice cannot be used.  ``versions list`` (both modes) prints one
        stderr line per manifest (its name and the reasons, paths scrubbed, about 300 characters), and ``--json``
        carries ``invalid_manifests``; the exit code is unchanged and every record below the manifest is
        local_only.  An unknown top-level key is checked the same way where this tree's Sefaria loader flags it
        (the rights stream adds that check)."""
        cases = [("duplicate", '{"kept": [{"path": "a.json", "licence": "CC-BY-SA"}], "kept": []}', "'kept'"),
                 ("unknown", json.dumps({"kept": [{"path": "a.json", "licence": "CC-BY-SA"}], "UNKNOWNKEYX": 1}),
                  "UNKNOWNKEYX"),
                 ("long", json.dumps({"kept": [{"path": "a.json", "licence": "CC-BY-SA"}],
                                      "excluded": [{"path": "ROW%02d.json" % i, "license": 7} for i in range(12)]}),
                  "ROW00")]
        for name, text, key in cases:
            d = _dir("r6_u6_" + name) / "targums"
            _sefaria(d / "a.json", "Key A", "CC-BY-SA")
            plain_code, _o, _e = _run(["versions", "list", "--targum-dir", d])
            (d / "LICENCE_MANIFEST.json").write_text(text, encoding="utf-8")
            code, stdout, err = _run(["versions", "list", "--json", "--targum-dir", d])
            data = json.loads(stdout)
            if name == "unknown" and not data["invalid_manifests"]:
                continue                     # not flagged by this tree's loader (the record stays open)
            self.assertEqual(code, plain_code, name)
            self.assertEqual(data["records"], [], name)                  # open: every record is local_only
            (entry,) = data["invalid_manifests"]
            self.assertEqual(entry["manifest"], "LICENCE_MANIFEST.json", name)
            self.assertIn(key, entry["reason"], name)
            self.assertLessEqual(len(entry["reason"]), CLI.INVALID_MANIFEST_REASON_CHARS, name)
            if name == "long":
                self.assertTrue(entry["reason"].endswith("..."), entry["reason"])
            self.assertNotIn(str(d), stdout)
            code, stdout, err = _run(["versions", "list", "--targum-dir", d])
            self.assertEqual(code, plain_code, name)
            line = "warning: --targum-dir: licence manifest LICENCE_MANIFEST.json cannot be used: "
            self.assertEqual(sum(1 for ln in err.splitlines() if ln.startswith(line)), 1, err)
            self.assertIn(key, err)
            self.assertIn("every record below its folder is local_only", err)
            self.assertIn("(most common reason: 1 record(s) ", err)      # U8 (rights stream): console only
            self.assertNotIn(str(d), err)
            out = _out("r6_u6_local_" + name)
            code, stdout, err = _run(["versions", "list", "--json", "--include-local-only", "--targum-dir", d,
                                      "--out", out])
            self.assertEqual(code, plain_code, (name, err))
            data = json.loads(stdout)
            self.assertTrue(data["records"], name)
            self.assertEqual({r["distribution"] for r in data["records"]}, {"local_only"}, name)
            self.assertEqual([e["manifest"] for e in data["invalid_manifests"]], ["LICENCE_MANIFEST.json"], name)



class KilledRunRecoveryTests(unittest.TestCase):
    """Round-8 problems: a run killed outright (``os._exit`` right after the Nth file write under --out: a simulated
    SIGKILL, no clean failure path) is completed by the same command -- a whole-book rerun over chapter output
    (W1), the records export rewritten or taken out by the registry (W2), a take-out whose ledger was already
    rewritten (U3/V4); the owner granting the opt-in again after a stopped take-out (W4: `all` passes, and every
    advice printed passes); the summary never counts the pending log (W5); ``versions import`` says which records
    it drops (W3); the U8 reason line names the opt-in; the pending log is never written through a link."""

    _KILLED = (
        "import os, sys, pathlib\n"
        "n, out, argv = int(sys.argv[1]), os.path.realpath(sys.argv[2]), sys.argv[3:]\n"
        "from studio.trilingual import cli\n"
        "from studio.trilingual.versions import sword\n"
        "if os.environ.get('KILL_HEBPS_SHA'):\n"
        "    sword.KNOWN_ZIP_SHA256['vulgate_hebps'] = os.environ['KILL_HEBPS_SHA']\n"
        "orig, count = pathlib.Path.write_bytes, [0]\n"
        "def wb(self, data):\n"
        "    r = orig(self, data)\n"
        "    if os.path.realpath(str(self)).startswith(out + os.sep):\n"
        "        count[0] += 1\n"
        "        if count[0] == n:\n"
        "            os._exit(137)\n"
        "    return r\n"
        "pathlib.Path.write_bytes = wb\n"
        "code = cli.main(argv)\n"
        "print('WRITES=%d' % count[0])\n"
        "sys.exit(code)\n")

    @classmethod
    def setUpClass(cls):
        cls.zip = _hebps_zip(_dir("r8_hebps") / "Vulgate_HebPs.zip")
        cls.sha = hashlib.sha256(cls.zip.read_bytes()).hexdigest()

    def cli(self, argv, env=None):
        with mock.patch.dict(sword.KNOWN_ZIP_SHA256, {"vulgate_hebps": self.sha}):
            return _run(argv, env=env)

    def killed(self, n, argv, out):
        """Run ``argv`` in a child process killed (exit 137) right after its ``n``-th file write under ``out``;
        returns (exit code, the number of writes when it was not killed)."""
        env = {k: v for k, v in os.environ.items() if not k.startswith("CTS_TRILINGUAL_")}
        env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env["KILL_HEBPS_SHA"] = self.sha
        r = subprocess.run([sys.executable, "-B", "-c", self._KILLED, str(n), str(out)] + [str(a) for a in argv],
                           cwd=str(_dir("r8_kill_cwd")), env=env, capture_output=True, timeout=600)
        m = re.search(rb"WRITES=(\d+)", r.stdout)
        return r.returncode, int(m.group(1)) if m else None

    def assert_settled(self, out, leak=("HEBPSTEXT", HEBPS_ID)):
        """The run marker complete, no pending log, every listed file with its digest, nothing of ``leak``."""
        marker = RP.read_run_marker(out)
        self.assertTrue(marker["last_run_complete"])
        self.assertFalse((out / CLI.PENDING_REL).exists())
        for e in marker["files"]:
            if e["sha256"] is not None:                     # manifest.json: rewritten by every run, no digest
                self.assertTrue(RP.digest_matches(out / e["path"], e["sha256"]), e["path"])
        if (out / RECORDS / R.EXPORT_MARKER).exists():
            em = json.loads((out / RECORDS / R.EXPORT_MARKER).read_bytes())
            for e in em["files"]:
                self.assertEqual(hashlib.sha256((out / RECORDS / e["name"]).read_bytes()).hexdigest(), e["sha256"])
        text = _all_text(out)
        for x in leak:
            self.assertNotIn(x, text)

    def opted_in_folder(self, name, chapters=("9",)):
        out = _out(name)
        for ch in chapters:
            code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", ch, "--hebps-zip", self.zip,
                                      "--accept-crosswire-pd-label", "--out", out] + World.args())
            self.assertEqual(code, 0, err)
        code, _o, err = self.cli(["versions", "import", "--hebps-zip", self.zip, "--accept-crosswire-pd-label",
                                  "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        return out

    def test_a_whole_book_rerun_completes_a_kill_over_chapter_output(self):
        """W1: chapters 9 and 10 written by two chapter runs (scopes compare:psalms:9 and :10), then a whole-book
        ``compare --book psalms`` killed after its 5th and its 12th write (the chapter-9 Markdown, listed under
        compare:psalms:9, logged under compare:psalms).  The same command completes it (round-7 code: refused,
        the scopes were not equal); a chapter run, which claims less, is still refused with every file unchanged."""
        tg = _dir("r8_w1_tg") / "tg"
        _sefaria_psalm9(tg / "x.json", "Whole", "SYNTHWHOLEMARK")
        for n in (5, 12):
            with self.subTest(write=n):
                out = _out("r8_w1")
                for ch in ("9", "10"):
                    code, _o, err = _run(["compare", "--book", "psalms", "--chapter", ch, "--out", out] + World.args())
                    self.assertEqual(code, 0, err)
                argv = ["compare", "--book", "psalms", "--targum-dir", tg, "--out", out] + World.args()
                self.assertEqual(self.killed(n, argv, out)[0], 137)
                self.assertFalse(RP.read_run_marker(out)["last_run_complete"])
                before = _tree_bytes(out)
                code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "10", "--targum-dir", tg,
                                      "--out", out] + World.args())
                self.assertEqual(code, CLI.EXIT_USAGE, err)
                self.assertEqual(_tree_bytes(out), before)
                code, _o, err = _run(argv)
                self.assertEqual(code, 0, err)
                self.assert_settled(out, leak=())
                self.assertIn("SYNTHWHOLEMARK", _all_text(out))

    def test_a_kill_while_the_registry_writes_the_records_export_is_completed_by_the_same_command(self):
        """W2: the opt-in withdrawn, ``all --book psalms`` takes the HebPs record out of the records export
        (``withdraw_records``) and rewrites it (``write_records``); ``versions list --out`` takes it out.  Killed
        after each of the registry's writes (the index, the export marker) and after the run marker written
        again: the same command completes it (round-7 code: refused, the run marker still held the old export
        digests), with no HebPs text or id left and every digest matching."""
        for argv0, points in ((["all", "--book", "psalms", "--hebps-zip", self.zip] + World.args(), (3, 4, 5, 6, 7)),
                              (["versions", "list", "--hebps-zip", self.zip, "--quiet"], (3, 4, 5))):
            for n in points:
                with self.subTest(command=argv0[:2], write=n):
                    out = self.opted_in_folder("r8_w2")
                    argv = argv0 + ["--out", out]
                    self.assertEqual(self.killed(n, argv, out)[0], 137)
                    self.assertFalse(RP.read_run_marker(out)["last_run_complete"])
                    before = _tree_bytes(out)
                    # a run that does not rewrite the export is refused, and changes nothing
                    code, _o, err = self.cli(["compare", "--book", "psalms", "--chapter", "10", "--hebps-zip",
                                              self.zip, "--out", out] + World.args())
                    self.assertEqual(code, CLI.EXIT_USAGE, err)
                    self.assertEqual(_tree_bytes(out), before)
                    code, _o, err = self.cli(argv)
                    self.assertEqual(code, 0, err)
                    self.assert_settled(out)

    def test_a_kill_while_all_rewrites_a_refreshed_export_is_completed(self):
        """W2: a Targum source refreshed in place; ``all --book psalms`` rewrites the records export from it and
        is killed after its 3rd write (the export's index) and its 20th (a chapter file).  The same command
        completes it and the refreshed text is in the export."""
        for n in (3, 20):
            with self.subTest(write=n):
                tg = _dir("r8_w2r_tg") / "tg"
                _sefaria_psalm9(tg / "x.json", "Refresh", "SYNTHOLDMARK")
                out = _out("r8_w2r")
                for argv in (["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg] + World.args(),
                             ["versions", "import", "--targum-dir", tg, "--quiet"]):
                    code, _o, err = _run(argv + ["--out", out])
                    self.assertEqual(code, 0, err)
                _sefaria_psalm9(tg / "x.json", "Refresh", "SYNTHNEWMARK")
                argv = ["all", "--book", "psalms", "--targum-dir", tg, "--out", out] + World.args()
                self.assertEqual(self.killed(n, argv, out)[0], 137)
                code, _o, err = _run(argv)
                self.assertEqual(code, 0, err)
                self.assert_settled(out, leak=("SYNTHOLDMARK",))
                self.assertIn("SYNTHNEWMARK", (out / RECORDS / R.INDEX_NAME).read_text(encoding="utf-8")
                              + "".join(p.read_text(encoding="utf-8") for p in (out / RECORDS).glob("*.json")))

    def test_a_killed_take_out_is_completed_by_the_same_command_at_every_write(self):
        """U3/V4 (round-8 problem 4): ``versions list --out`` takes the HebPs output of two chapters and the
        export out (the opt-in withdrawn); killed after each of its writes -- after the record ledger is rewritten
        too, when the rerun finds nothing left to take out -- the same command completes it: it claims again the
        scopes the stopped run claimed (the same command words, kinds of input and opt-ins).  Its advice never
        names itself."""
        template = self.opted_in_folder("r8_u3", chapters=("9", "10"))
        argv0 = ["versions", "list", "--hebps-zip", self.zip, "--quiet"]
        probe = _dir("r8_u3_probe") / "out"
        shutil.copytree(template, probe)
        code, writes = self.killed(10 ** 6, argv0 + ["--out", probe], probe)
        self.assertEqual(code, 0)
        self.assertGreaterEqual(writes, 8)
        for n in range(1, writes + 1):
            with self.subTest(write=n):
                out = _dir("r8_u3_k") / "out"
                shutil.copytree(template, out)
                argv = argv0 + ["--out", out]
                self.assertEqual(self.killed(n, argv, out)[0], 137)
                code, _o, err = self.cli(argv)
                self.assertEqual(code, 0, err)
                self.assert_settled(out)

    def test_the_owner_grants_the_opt_in_again_after_a_take_out_stopped_at_the_index(self):
        """W4 (round-8 problem 6, regression from round 6): a take-out stopped by a full disk at the index write
        (the HebPs record file already removed); the owner grants the opt-in again.  ``all --book psalms`` with
        the opt-in passes (it rewrites the export whole: the record is written again, every digest matches).  The
        commands it does not cover are refused, and each way their advice names passes: ``all --book psalms`` with
        the same inputs and opt-ins, and the stopped take-out exactly as it was run (no opt-in) followed by the
        refused command again."""
        def stopped():
            out = self.opted_in_folder("r8_w4")
            orig = Path.write_bytes

            def wb(path, data):
                if path.name == R.INDEX_NAME:
                    raise OSError(errno.ENOSPC, "No space left on device (simulated)")
                return orig(path, data)
            with mock.patch.object(Path, "write_bytes", wb):
                code, _o, err = self.cli(["versions", "list", "--hebps-zip", self.zip, "--out", out, "--quiet"])
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertFalse((out / RECORDS / HEBPS_FILE).exists())
            return out
        G = ["--hebps-zip", self.zip, "--accept-crosswire-pd-label"]
        out = stopped()
        code, _o, err = self.cli(["all", "--book", "psalms"] + G + ["--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assert_settled(out, leak=())
        self.assertTrue((out / RECORDS / HEBPS_FILE).exists())
        self.assertIn("HEBPSTEXT", _all_text(out))
        for argv in (["versions", "list"] + G + ["--quiet"], ["versions", "import"] + G + ["--quiet"]):
            with self.subTest(argv=argv[:2]):
                out = stopped()
                before = _tree_bytes(out)
                code, _o, err = self.cli(argv + ["--out", out])
                self.assertEqual(code, CLI.EXIT_USAGE, err)
                self.assertEqual(_tree_bytes(out), before)
                self.assertNotIn("owner opt-ins still held", err)
                self.assertNotIn("rerun `%s`" % " ".join(argv[:2]), err)      # never the command just refused
                self.assertIn("run `all --book psalms` with the same inputs and owner opt-ins as this run", err)
                self.assertIn("rerun the command that stopped exactly as it was run, `versions list --hebps-zip "
                              "<zip>` (without --accept-crosswire-pd-label, which it did not hold): it completes "
                              "them; then run this command again", err)
                copy = _dir("r8_w4_all") / "out"
                shutil.copytree(out, copy)
                code, _o, err = self.cli(["all", "--book", "psalms"] + G + ["--out", copy] + World.args())
                self.assertEqual(code, 0, err)
                code, _o, err = self.cli(["versions", "list", "--hebps-zip", self.zip, "--out", out, "--quiet"])
                self.assertEqual(code, 0, err)
                self.assertNotIn("HEBPSTEXT", _all_text(out))
                code, _o, err = self.cli(argv + ["--out", out])
                self.assertEqual(code, 0, err)

    def test_identical_reruns_leave_the_summary_unchanged(self):
        """W5: the pending log (``.trilingual-pending.jsonl``, removed when the run finishes) is never counted in
        TRILINGUAL-SUMMARY.md, so an identical rerun leaves the summary byte for byte as it was (round-7 code:
        one more "other" file that no longer exists)."""
        out = _out("r8_w5")
        argv = ["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args()
        sums = []
        for _ in range(3):
            code, _o, err = _run(argv)
            self.assertEqual(code, 0, err)
            sums.append((out / RP.SUMMARY_NAME).read_bytes())
        self.assertEqual(sums[1], sums[0])
        self.assertEqual(sums[2], sums[0])
        self.assertNotIn(b"pending", sums[0])
        (out / CLI.PENDING_REL).write_bytes(b'{"path": "x", "scope": "run"}\n')
        with_log = RP.output_sizes(out)
        without = CLI._summary_sizes(out)
        (out / CLI.PENDING_REL).unlink()
        self.assertEqual(without, RP.output_sizes(out))
        self.assertNotEqual(with_log, without)

    def test_versions_import_says_which_records_it_drops(self):
        """W3 (round-8 problem 5): ``versions import`` rewrites the export from the inputs given, an explicit
        choice that drops a record whose source left the input.  It says so: one stderr warning per record dropped
        (its id and why, even with --quiet), and the run manifest counts the ones whose source is absent (no
        id)."""
        tg = _dir("r8_drop") / "tg"
        _sefaria_psalm9(tg / "ps" / "x.json", "PsVer", "SYNTHPSMARK")
        _sefaria(tg / "ex" / "b.json", "ExodusVer", "CC-BY-SA")
        out = _out("r8_drop")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--targum-dir", tg, "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        code, _o, err = _run(["versions", "import", "--targum-dir", tg, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        index = json.loads((out / RECORDS / R.INDEX_NAME).read_bytes())["records"]
        gone = next(m["id"] for m in index if "exodus" in m["id"])
        (tg / "ex" / "b.json").unlink()
        code, _o, err = _run(["versions", "import", "--targum-dir", tg, "--out", out, "--quiet"])
        self.assertEqual(code, 0, err)
        self.assertIn("warning: versions import: record %s of the earlier records export was not written again "
                      "(removed from %s): its source" % (gone, RECORDS), err)
        self.assertIn("is not in the Targum folder given", err)
        notes = json.dumps(json.loads((out / RP.MANIFEST_NAME).read_bytes()))
        self.assertIn("versions import removed 1 record(s) of the earlier records export whose source is not in the "
                      "inputs given", notes)
        self.assertNotIn(gone, notes)
        self.assertFalse((out / RECORDS / (gone + ".json")).exists())

    def test_the_reason_line_names_the_opt_in(self):
        """U8 (cosmetic): ``versions list`` without the HebPs opt-in: the "most common reason" line names the
        opt-in the owner can grant (restricted_text), not only the tier detail that reads as a quarantine."""
        code, _o, err = self.cli(["versions", "list", "--hebps-zip", self.zip])
        self.assertEqual(code, 0, err)
        self.assertIn("(most common reason: 1 record(s) restricted_text: open only by the owner's opt-in "
                      "(--accept-crosswire-pd-label or CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1), which this run does not "
                      "hold", err)

    @unittest.skipIf(os.name == "nt", "symbolic links need privileges on Windows")
    def test_the_pending_log_is_never_written_through_a_link(self):
        """A link in place of the pending log (to a file outside --out) is refused before anything is written:
        the run never appends to the file it points at."""
        out = _out("r8_link")
        argv = ["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args()
        code, _o, err = _run(argv)
        self.assertEqual(code, 0, err)
        target = _dir("r8_link_target") / "victim.txt"
        target.write_bytes(b"SYNTHVICTIM\n")
        os.symlink(str(target), str(out / CLI.PENDING_REL))
        before = _tree_bytes(out)
        code, _o, err = _run(argv)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("is not a regular file", err)
        self.assertEqual(target.read_bytes(), b"SYNTHVICTIM\n")
        self.assertEqual(_tree_bytes(out), before)


class RegistryResumeTests(unittest.TestCase):
    """``registry.write_records(resume=...)``: the files a killed export left (its caller's journal vouches for
    them) are overwritten or removed whatever their bytes; every other file is checked as before."""

    def export(self, name):
        tg = _dir(name + "_tg") / "tg"
        _sefaria_psalm9(tg / "x.json", "Res", "SYNTHRESMARK")
        _sefaria(tg / "b.json", "ResB", "CC-BY-SA")
        reg = R.VersionRegistry.from_paths(targum_dir=tg, strict=False)
        out = _dir(name) / "records"
        R.write_records(reg.records(open_only=False), out)
        return reg, out

    def test_resume_accepts_the_files_a_killed_export_left(self):
        """A killed export of a new record had written its file (unlisted: the export marker comes last) and begun
        another listed one: without ``resume`` the unlisted file is refused, with it both are rewritten and every
        digest matches."""
        reg, out = self.export("r8_res")
        recs = reg.records(open_only=False)
        names = R.export_file_names(recs)
        self.assertIn(R.INDEX_NAME, names)
        self.assertIn(R.EXPORT_MARKER, names)
        records = sorted(n for n in names if n not in (R.INDEX_NAME, R.EXPORT_MARKER))
        new = records[-1]
        older = [r for r in recs if R._export_names([r.id])[0] != new]
        shutil.rmtree(out)
        R.write_records(older, out)                             # the earlier export: without the new record
        (out / new).write_bytes(b"{half")                       # the killed export's own file
        (out / records[0]).write_bytes(b"{half")
        before = _tree_bytes(out)
        with self.assertRaises(R.ExportIsolationError):
            R.write_records(recs, out)                          # an unlisted file: refused as before
        self.assertEqual(_tree_bytes(out), before)
        R.write_records(recs, out, resume=[new])
        marker = R.read_export_marker(out)
        for e in marker["files"]:
            self.assertEqual(hashlib.sha256((out / e["name"]).read_bytes()).hexdigest(), e["sha256"])
        self.assertEqual(sorted(m["id"] for m in R.export_index_entries(out)),
                         sorted(r.id for r in R.filter_open(recs)))

    def test_resume_never_covers_a_file_it_does_not_name(self):
        reg, out = self.export("r8_res2")
        recs = reg.records(open_only=False)
        names = sorted(n for n in R.export_file_names(recs) if n not in (R.INDEX_NAME, R.EXPORT_MARKER))
        (out / names[0]).write_bytes(b"{edited by hand}")
        before = _tree_bytes(out)
        with self.assertRaises(R.ExportIsolationError):
            R.write_records(recs[:0], out, resume=names[1:])     # the edited file is stale and not resumed
        self.assertEqual(_tree_bytes(out), before)


if __name__ == "__main__":
    unittest.main()
