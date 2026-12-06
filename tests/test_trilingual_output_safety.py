"""Output-folder safety of the trilingual layer (``studio/trilingual/report.py``) and the line ends of the
Swete table writer (``quotations.write_swete_json``).

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported (AGENTS.md invariant 1).  Every test drives the real ``ReportWriter`` or the real command line
(``cli.main`` in-process, ``python -m studio.trilingual`` as a subprocess) in temporary folders, on the
synthetic chapter exports and Concordance pack of ``tests/trilingual_fixtures.py``:

* run-marker paths: a marker listing ``../x``, an absolute path, ``a/../../x`` or ``..\\x`` (with the right
  sha256) is refused as a whole and nothing outside ``--out`` is hashed or removed; a listed file that is a
  symbolic link out of the folder is never followed (``begin``, ``remove_stale``; an open folder refuses the
  link itself);
* protected folders: the corpus / export folders the Studio is configured to use (``CTS_OUTPUT_ROOT``,
  ``CTS_REPO_ROOT``, the sibling translation repositories, ``catalog``'s roots) and any folder named like a
  corpus or the pack, case-insensitively;
* mode isolation of folder trees: local-only output inside an open output folder and the reverse, in both
  orders, nested same-mode runs, unreadable markers above, versions export markers above and below -- also
  when part of the tree is reached through a symbolic link (a local folder and the lenient checks follow it;
  link loops end), when a link leads to a SUB-folder or a file of an output folder of the other mode, when
  ``<out>/versions`` is a link to another export (no own-records exemption for it), and when only the link's
  target text passes through such a folder;
* an open run's ``--out`` holds no symbolic link, junction, name-surrogate or unknown reparse point (simulated
  tags; a cloud-file placeholder, a WOF-compressed and a deduplicated file are accepted, and so is a rerun into a
  folder whose files a sync client turned into placeholders: simulated), no mount point (a simulated mount table,
  the device fallback where there is none, and a real bind mount where the test may mount), no entry the listing
  shows but that cannot be found by that name (simulated: a Windows name ending in a dot), no file with several
  hard links (a hard-linked file of the output is told to be replaced by a copy of itself), whatever it leads to,
  and no input of the run by identity: an input given by its real path and linked or hard-linked below ``--out``
  is refused before anything is written; a local folder holding the same links is accepted; names are looked up
  in the ``\\\\?\\`` form on Windows (simulated spelling);
* a run marker (or another file every run writes) that is a folder, a symbolic link or a FIFO: refused before
  anything is written;
* case-insensitive file systems: the probe agrees with this file system, a case variant of a protected
  folder is refused where the file system ignores case and accepted where it does not, a simulated
  case-insensitive volume refuses a second spelling of the checkout, and a second mount of a folder
  (simulated identities; a real bind mount where the test may mount) refuses protected folders below it that
  do not exist yet; a bind mount of a SUB-folder (an input's, the checkout's, a git work tree's: a simulated mount
  table, and a real bind mount where the test may mount) is that folder's other spelling;
* platform artefacts: ``.DS_Store`` / ``Thumbs.db`` / ``desktop.ini`` / AppleDouble files never lock a folder
  (an AppleDouble companion of every product, the ``.json.gz`` and the run marker included, on a rerun);
  a checkout that turned LF into CR LF is accepted (and rewritten with LF) while any real change is refused;
* the Swete table and the report writers write ``\\n`` line ends even where text mode would write CR LF;
* '..' in ``--out`` / ``--cache-dir``: ``A/../B`` beside an output folder ``A`` is accepted in both modes (also
  as a relative ``../B`` run from inside ``A``), ``A/../A/x`` is refused, and no message mentions a symbolic
  link where none is involved;
* a folder (or a link to one) named like a marker below ``--out`` is refused as the same entry above it is, and
  so is a case variant of a marker name where the volume ignores case (real where the sandbox ignores case,
  simulated elsewhere); the case-insensitivity probe does not rely on inode numbers and swaps the case of ASCII
  letters only (NTFS simulated: a folder named ``Weiß``); ``<out>/Versions/records`` is the folder's own export
  where the volume ignores case (real or simulated); names are compared fully case-folded there (``Weiß`` and
  ``Weiss`` are one folder: simulated);
* local-only output and a local run's cache are refused inside a git work tree (a ``.git`` folder holding
  ``HEAD``, or a ``gitdir:`` file; an empty ``.git`` folder, a stray ``.git`` file and a FIFO do not count) and
  inside the exports root; ``--out`` equal to ``--cache-dir`` (or inside it) is refused on the first run;
* an open run's ``--out`` never takes, holds or lies inside a folder a local run used as its ``--cache-dir`` (a
  synthetic CC BY-NC pack: both orders), nor version records copied out of a local-only export without their
  marker; one cache folder still serves open and local runs (the documented recipe); a bridge cache's mode comes
  from the pack rights it records, and the cache marker (``mark_cache_dir``) records the modes that wrote there;
  nor a download of ``versions fetch``: at or below it by the fetch's layout (each pinned module ZIP name and
  Saints English path, ``.part`` variants, a module's text files in a folder named like the module) and by its
  bytes under any name (a Saints English file also with CR LF / LF line ends or a byte-order mark, and as a Windows
  tool re-wrote it: UTF-16 or cp1252, CR CR LF, a lone CR, a ^Z mark, no final line end; a module's text files),
  also inside an archive (a ZIP, a tar -- V7 too --, gzip / bzip2 / xz / LZMA, nested; a member in the fetch's
  Saints English layout whatever its bytes); refused there as well, with the reason named: an archive that cannot be
  read in full (a ZIP cut before its central directory under a browser's partial-download names, at the top level
  and nested, its local entries named; an unrelated cut ZIP; a cut ZIP whose remaining bytes end with a complete
  ZIP, joined ZIPs and any ZIP entry its central directory does not list, while bytes after an end record are looked
  into; an encrypted or Deflate64 member; too deep, too large, too much to read), an archive of a format this check
  cannot read (7-Zip, RAR, zstd, LZ4, cabinet, ar, cpio) and a file that cannot be opened (simulated; an OS
  artefact excepted below the smallest English download's size); above it, and
  as an input of the run lying in a folder above it, by its bytes only (a Saints English variant under a pinned
  English name only; synthetic bytes added to the pinned table for the test: ``_pinned_as``), whatever the English
  opt-in says (the command line, with the message's remedy followed); a ``manifest.json`` that is not an open run's
  manifest is checked like any other file; a CrossWire module ZIP of the fetch below it under any name or extension
  (nested, ``\\`` separators) and an unpacked one; while a home folder named like a book, a ``Peshitta.zip`` or
  ``<book>/verses.json`` whose bytes are not the fetch's above it, an unrelated ``<book>/verses.json`` below it and
  the ``english-json/`` layout are accepted; nor what a local run that did not finish left (``.~<8 hex>.tmp``), local
  records lying directly in a folder above it, or (at or below it) a JSON file that cannot be read (simulated); a
  bridge cache without recorded rights is refused with its remedy (delete it);
* an open output folder never holds an input of the run (targum folder, English folder, a ZIP, the pack; also
  through a link), except its own cache folder holding only caches; local output may hold its inputs;
* a folder's own markers: a local run's ``--cache-dir`` that is an open output folder (and the reverse) is
  refused and nothing is added to it; an open run into a local-only versions export, a run into any versions
  export, and a run into a folder whose own ``versions/records`` marker is a folder, a FIFO or a link are
  refused before anything is written;
* the apparatus Markdown: ``same lemmas; function words differ``, the relation labelled statistical, and the
  summary's definition (``compare.LEXICAL_BASIS`` quoted, the text every unit records as ``lexical_basis``) and
  count of the ``same`` units whose function words differ;
* ``versions.registry.write_records`` may ask for the same rules (``check_mode_isolation(...,
  local_material=open_only)``);
* the writer's files: written atomically under a short temporary name (``.~<8 hex>.tmp``, never longer than the
  product's name; a failed move leaves the old file whole and no temporary file; Windows' retry of a move a scanner
  holds up: simulated, on any platform), the old file's permission bits kept and a read-only product refused before
  anything is written, what a killed run leaves (never a product; removed by the next run when its run marker shows
  which file it was for, refused and named otherwise; a cut ``.json.gz`` one refused with the advice to delete it),
  the record ledger counted on its own in the summary's sizes, and the writer's scope after a book that failed
  half-way.

The tests do not depend on where the temporary folder lies: when it lies inside a git work tree (a TMPDIR inside
a repository), that outer work tree is not seen while they run (``_git_work_tree_in_sandbox``).  A temporary folder
that the open rules refuse (one holding a download of `versions fetch`, say) stops them at once with one message
(``_sandbox_problem``): set TMPDIR (TEMP on Windows) to an empty folder of its own.

Run:  python3 -B -m unittest tests.test_trilingual_output_safety -v
"""

from __future__ import annotations

import _pyio
import gzip
import hashlib
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import nullcontext, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_outsafe_tests_")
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
from studio.trilingual import quotations as Q  # noqa: E402
from studio.trilingual import report as RP  # noqa: E402

PS = fx.FIXTURE_BOOKS["psalms"][0]
PS_DIR = "03_Wisdom/21_Psalms"
MD9 = PS_DIR + "/21_Psalms_09_Trilingual.md"
MD10 = PS_DIR + "/21_Psalms_10_Trilingual.md"
SUMMARY_JSON = "summary/compare-21-psalms.json"
QUOT_MD = "quotations/NT-OT-Quotations.md"
CLAIMS = ("compare:psalms", "compare:psalms:*")


# ---------------------------------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------------------------------

def _fresh(name: str) -> Path:
    """A new empty folder under the sandbox (no output folder above it)."""
    return Path(tempfile.mkdtemp(prefix=name + "_", dir=_SANDBOX))


def _work_tree(folder: Path) -> Path:
    """``folder`` made a git work tree the way git sees one: a ``.git`` folder holding ``HEAD``."""
    (folder / ".git").mkdir(parents=True)
    (folder / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
    return folder


#: The git work tree the sandbox itself lies in (a TMPDIR inside a repository, a home folder kept in git), or None.
#: Local-only output is refused in any git work tree (``report.git_work_tree``); these tests are about the folders
#: they create, so while they run that outer work tree is not seen (``_git_work_tree_in_sandbox``).  Work trees
#: the tests create below the sandbox (``.git`` folders or files) are seen as usual.
_REAL_GIT_WORK_TREE = RP.git_work_tree
_OUTER_WORK_TREE = _REAL_GIT_WORK_TREE(_SANDBOX)
_PATCHES: list = []


def _git_work_tree_in_sandbox(path):
    """``report.git_work_tree``, blind to the work tree that holds the sandbox (``_OUTER_WORK_TREE``)."""
    found = _REAL_GIT_WORK_TREE(path)
    return None if found is not None and found == _OUTER_WORK_TREE else found


def _writer(out, open_only=True, claims=CLAIMS):
    return RP.ReportWriter(out, open_only, claims=list(claims))


def _finish(w):
    w.remove_stale()
    RP.write_manifest(w, {"schema": "test"})
    return w.write_marker()


def _pinned_as(*downloads):
    """A patch adding synthetic downloads to the pinned table of `versions fetch` (``report._fetch_tables``): each
    ``(bytes, pinned path)`` by its size and digest -- git blob SHA-1 for an ``english/`` path, SHA-256 for a module
    ZIP or a module's text file --, as the real table pins the real downloads (whose bytes the tests never hold); an
    ``english/`` file also widens the sizes its variants can have (``text_range``, as ``_fetch_tables`` does: a third
    of its size for a cp1252 copy of UTF-8 text with CR LF made LF, four times it for UTF-16 with LF made CR LF) and
    adds its name to the pinned English names."""
    from studio.trilingual import english as E
    t = RP._fetch_tables()
    by_size = {k: list(v) for k, v in t["by_size"].items()}
    (lo, hi), names = t["text_range"], set(t["english_names"])
    for data, path in downloads:
        if path.startswith("english/"):
            digest = ("blob", E.git_blob_sha1(data))
            lo, hi = min(lo, max(0, len(data) // 3 - 3)), max(hi, 4 * len(data) + 8)
            names.add(path.rsplit("/", 1)[-1].casefold())
        else:
            digest = ("sha256", hashlib.sha256(data).hexdigest())
        by_size.setdefault(len(data), []).append(digest + (path,))
    return mock.patch.dict(RP._FETCH_TABLES, by_size=by_size, text_range=(lo, hi), english_names=frozenset(names),
                           largest=max([hi, *by_size]))


class _Unseekable(io.RawIOBase):
    """A target ``zipfile`` cannot seek in, so it writes data descriptors (as a jar tool or ``zip`` to a pipe)."""

    def __init__(self) -> None:
        super().__init__()
        self.data = bytearray()

    def writable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return False

    def write(self, b) -> int:
        self.data += b
        return len(b)


def _tar_bytes(members) -> bytes:
    """A plain tar holding each ``(name, bytes)``."""
    import tarfile
    bio = io.BytesIO()
    with tarfile.open(fileobj=bio, mode="w") as tf:
        for name, data in members:
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    return bio.getvalue()


def _zip_of(members) -> bytes:
    """A deflated ZIP holding each ``(name, bytes)``."""
    import zipfile
    bio = io.BytesIO()
    with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members:
            z.writestr(name, data)
    return bio.getvalue()


def _tree(folder: Path) -> dict:
    """{relative path: bytes} of every file under ``folder`` ({} when it does not exist)."""
    if not folder.exists():
        return {}
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def _open_folder(out: Path, open_only: bool = True) -> RP.ReportWriter:
    """A finished output folder holding two chapter files (scopes compare:psalms:9 / :10), a summary JSON and the
    quotations JSON and Markdown (scope quotations: both files, as ``quotations`` writes them, so a later command-line
    run into the folder finds the scope complete)."""
    w = _writer(out, open_only, claims=("compare:psalms:9", "compare:psalms:10", "quotations"))
    w.mark_local_only()
    w.scope = "compare:psalms:9"
    w.write_text(MD9, "# nine\n\nline one\nline two", "compare_chapter_md")
    w.write_json(SUMMARY_JSON, {"open_only": open_only, "rows": [1, 2, {"a": "b"}]}, "summary_json")
    w.scope = "compare:psalms:10"
    w.write_text(MD10, "# ten\n\nline", "compare_chapter_md")
    w.scope = "quotations"
    w.write_json(RP.QUOTATIONS_JSON, RP.quotations_payload([], open_only=open_only, parameters={}, swete={}, inputs=[]),
                 "quotations_json_gz", gz=True, compact=True)
    w.write_text(QUOT_MD, "# quotations\n\nq", "quotations_md")
    _finish(w)
    return w


def _add_marker_entry(out: Path, rel: str, target: Path, scope: str = "compare:psalms:9") -> bytes:
    """Append a marker entry ``rel`` carrying the sha256 of ``target``; returns the new marker bytes."""
    mp = out / RP.RUN_MARKER
    m = json.loads(mp.read_text(encoding="utf-8"))
    m["files"].append({"path": rel, "scope": scope, "kind": "compare_chapter_md",
                       "sha256": hashlib.sha256(target.read_bytes()).hexdigest()})
    mp.write_text(json.dumps(m), encoding="utf-8")
    return mp.read_bytes()


def _to_crlf(out: Path, suffixes=(".md", ".json", ".txt")) -> list:
    """Turn every LF of the text files under ``out`` into CR LF (what ``core.autocrlf=true`` does)."""
    done = []
    for p in sorted(out.rglob("*")):
        if p.is_file() and p.name.endswith(suffixes):
            p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
            done.append(p.relative_to(out).as_posix())
    return done


def _case_insensitive_here() -> bool:
    d = _fresh("probe")
    (d / "Probe").mkdir()
    return (d / "probe").exists()


def _can_symlink() -> bool:
    d = _fresh("symlink_probe")
    try:
        os.symlink(d / "a", d / "b")
    except (OSError, NotImplementedError):
        return False
    return True


class World:
    """Synthetic exports (Psalms 9-10 in three languages) and Concordance pack, built once."""
    base: Path
    exports: Path
    pack: Path
    cache: Path

    @classmethod
    def build(cls) -> None:
        cls.base = _fresh("world")
        cls.exports = cls.base / "exports"
        fx.psalms_9_10_tree(cls.exports)
        cls.pack = cls.base / "pack"
        posts = {1: [fx.anchor(PS, 9, v) for v in range(1, 11)], 2: [fx.anchor(PS, 9, v) for v in range(5, 16)],
                 3: [fx.anchor(PS, 9, v) for v in range(12, 21)]}
        fx.write_pack(cls.pack, {lang: (fx.synthetic_lemmas(code), posts) for lang, code in fx.PACK_CODES.items()})
        cls.cache = cls.base / "cache"

    @classmethod
    def args(cls, *extra):
        return (["--exports-root", cls.exports, "--pack-dir", cls.pack, "--cache-dir", cls.cache, "--quiet"]
                + list(extra))


def _sandbox_problem(sandbox: Path) -> str:
    """Why open output folders cannot be written below ``sandbox`` (the tests' temporary folder), or "".  The open
    rules look at every folder an open output folder lies in, so a download of `versions fetch` (a CrossWire module
    ZIP, a Saints English file) or local-only material lying in the temporary folder (TMPDIR, TEMP on Windows)
    refuses every open run below it: by design, not a failure of the code under test."""
    try:
        RP.check_mode_isolation(sandbox / "precondition", open_only=True, strict=True)
    except RP.OutputRefused as exc:
        return str(exc)
    return ""


def setUpModule() -> None:
    if _OUTER_WORK_TREE is not None:
        _PATCHES.append(mock.patch.object(RP, "git_work_tree", _git_work_tree_in_sandbox))
    for p in _PATCHES:
        p.start()
    problem = _sandbox_problem(Path(_SANDBOX))
    if problem:
        tearDownModule()
        raise RuntimeError("these tests write open output folders below %s, and the open rules refuse that folder "
                           "(run them with TMPDIR -- TEMP on Windows -- set to an empty folder of its own): %s"
                           % (_SANDBOX, problem))
    World.build()


def tearDownModule() -> None:
    while _PATCHES:
        _PATCHES.pop().stop()
    shutil.rmtree(_SANDBOX, ignore_errors=True)


def _run(argv, env=None):
    """``cli.main(argv)`` in-process with the trilingual env variables masked (and ``env`` set); (code, stdout,
    stderr)."""
    out, err = io.StringIO(), io.StringIO()
    saved = {k: os.environ.pop(k) for k in list(os.environ) if k.startswith("CTS_TRILINGUAL_")}
    try:
        os.environ.update(env or {})
        with redirect_stdout(out), redirect_stderr(err):
            code = CLI.main([str(a) for a in argv])
    finally:
        for k in (env or {}):
            os.environ.pop(k, None)
        os.environ.update(saved)
    return code, out.getvalue(), err.getvalue()


def _compare(out, *extra):
    return _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + list(extra) + World.args())


def _env_clean() -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("CTS_TRILINGUAL_")}
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    return env


# =====================================================================================================
# run-marker paths (a marker never names a file outside the folder)
# =====================================================================================================

class TestMarkerPaths(unittest.TestCase):

    def test_unsafe_marker_path_rules(self):
        for ok in (MD9, RP.SUMMARY_NAME, "summary/compare-21-psalms.json", "versions/records/x.json"):
            self.assertIsNone(RP.unsafe_marker_path(ok), ok)
        for bad in ("", "../victim.txt", "/etc/passwd", "a/../../victim.txt", "..\\victim.txt", "./x.md",
                    "a//b.md", "a/", "C:/x.md", "C:x.md", "//host/share/x.md", "x\x00.md", ".."):
            self.assertIsNotNone(RP.unsafe_marker_path(bad), bad)

    def test_marker_listing_a_path_outside_the_folder_is_refused(self):
        for rel_of in (lambda v, o: "../victim.txt", lambda v, o: str(v), lambda v, o: "a/../../victim.txt",
                       lambda v, o: "..\\victim.txt", lambda v, o: os.path.relpath(v, o).replace(os.sep, "/")):
            base = _fresh("marker_paths")
            victim = base / "victim.txt"
            victim.write_bytes(b"owner notes\n")
            out = base / "out"
            _open_folder(out)
            rel = rel_of(victim, out)
            marker = _add_marker_entry(out, rel, victim)
            before = _tree(out)
            with self.assertRaises(RP.OutputRefused) as cm:
                _writer(out, claims=("compare:psalms:9",))
            self.assertIn("outside the folder", str(cm.exception), rel)
            self.assertEqual(victim.read_bytes(), b"owner notes\n", rel)
            self.assertEqual((out / RP.RUN_MARKER).read_bytes(), marker, rel)
            self.assertEqual(_tree(out), before, rel)

    def test_command_line_refuses_such_a_marker_and_removes_nothing(self):
        base = _fresh("marker_cli")
        victim = base / "victim.txt"
        victim.write_bytes(b"owner notes\n")
        out = base / "out"
        code, _o, err = _compare(out)
        self.assertEqual(code, CLI.EXIT_OK, err)
        _add_marker_entry(out, "../victim.txt", victim)
        before = _tree(out)
        code, _o, err = _compare(out)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("outside the folder", err)
        self.assertEqual(victim.read_bytes(), b"owner notes\n")
        self.assertEqual(_tree(out), before)

    def test_listed_file_linking_out_of_the_folder_is_never_followed(self):
        if not _can_symlink():
            self.skipTest("no symbolic links here")
        base = _fresh("marker_link")
        out = base / "out"
        _open_folder(out)
        victim = base / "victim.md"
        victim.write_bytes((out / MD10).read_bytes())          # the same bytes: the recorded sha256 matches
        (out / MD10).unlink()
        os.symlink(victim, out / MD10)
        with self.assertRaises(RP.OutputRefused) as cm:      # an open folder holds no link at all
            _writer(out)
        self.assertIn("is a symbolic link", str(cm.exception))
        self.assertTrue(victim.is_file())
        loc = base / "local"                                   # a local folder may hold links: never hashed through
        _open_folder(loc, open_only=False)
        victim_l = base / "victim-local.md"
        victim_l.write_bytes((loc / MD10).read_bytes())
        (loc / MD10).unlink()
        os.symlink(victim_l, loc / MD10)
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(loc, open_only=False)
        self.assertIn("outside the folder", str(cm.exception))
        self.assertTrue(victim_l.is_file())
        # the link appears after begin: remove_stale refuses and deletes nothing
        (out / MD10).unlink()
        (out / MD10).write_bytes(victim.read_bytes())
        w = _writer(out, claims=CLAIMS)                        # compare:psalms:10 is claimed, MD10 not rewritten
        w.scope = "compare:psalms"
        w.write_text(MD9, "# nine again", "compare_chapter_md")
        (out / MD10).unlink()
        os.symlink(victim, out / MD10)
        with self.assertRaises(RP.OutputRefused):
            w.remove_stale()
        self.assertTrue(victim.is_file())
        self.assertTrue(os.path.islink(out / MD10))


# =====================================================================================================
# protected folders: the Studio's configured corpus and export folders, wherever they lie
# =====================================================================================================

class TestProtectedFolders(unittest.TestCase):

    def assertRefused(self, target, **kw):
        existed = Path(target).exists()
        for open_only in (True, False):
            with self.assertRaises(RP.OutputRefused, msg=(target, open_only)):
                RP.check_output_dir(target, open_only=open_only, **kw)
        self.assertEqual(Path(target).exists(), existed, target)

    def test_configured_corpus_and_export_folders_are_refused(self):
        s = _fresh("configured")
        env = {"CTS_OUTPUT_ROOT": str(s / "studio-out"), "CTS_REPO_ROOT": str(s / "corpora"),
               "CTS_EN_GREEK_REPO": str(s / "greek-translation-clone")}
        (s / "corpora" / "Latin-Translation").mkdir(parents=True)
        with mock.patch.dict(os.environ, env):
            for target in (s / "studio-out" / "Saints-Greek-Critical-Text" / "trilingual",
                           s / "studio-out",                                     # the output root itself
                           s / "corpora",                                        # the corpus root itself
                           s / "corpora" / "Latin-Translation" / "trilingual",
                           s / "corpora" / "Hebrew-Translation" / "x",
                           s / "greek-translation-clone" / "x",
                           Path(catalog.CRITICAL_OUTPUT_ROOTS["greek"]) / "trilingual",
                           Path(catalog.HEBREW_RESEARCH_ROOT) / "trilingual",
                           Path(catalog.LATIN_TRANSLATION_ROOT) / "trilingual",
                           ROOT.parent / "Greek-Translation" / "trilingual"):
                self.assertRefused(target)
            for fine in (s / "fine", s / "studio-out2" / "x", s / "notes-Saints-Greek-Critical-Text-copy" / "x"):
                self.assertEqual(RP.check_output_dir(fine, open_only=False), fine.resolve())
                self.assertFalse(fine.exists())

    def test_corpus_names_are_protected_anywhere_whatever_their_case(self):
        s = _fresh("names")
        for target in (s / "SAINTS-greek-critical-text" / "x", s / "Saints-Concordance-Pack" / "x",
                       s / "saints-concordance-pack", s / "Gemini-Latin-Research-Texts" / "x",
                       s / "Saints-Hebrew-Research-Texts" / "deep" / "x"):
            self.assertRefused(target)
            self.assertIsNotNone(RP.protected_name(target), target)
        self.assertIsNone(RP.protected_name(ROOT / "build" / "trilingual-x"))

    def test_subprocess_with_configured_roots_writes_nothing(self):
        s = _fresh("configured_proc")
        (s / "corpora" / "Latin-Translation").mkdir(parents=True)
        (s / "studio-out" / "Saints-Greek-Critical-Text").mkdir(parents=True)
        env = _env_clean()
        env.update({"CTS_DATA_DIR": str(s / "data"), "CTS_OUTPUT_ROOT": str(s / "studio-out"),
                    "CTS_REPO_ROOT": str(s / "corpora")})
        for out in (s / "corpora" / "Latin-Translation" / "trilingual",
                    s / "studio-out" / "Saints-Greek-Critical-Text" / "trilingual", s / "studio-out"):
            before = _tree(s)
            r = subprocess.run([sys.executable, "-B", "-m", "studio.trilingual", "compare", "--book", "psalms",
                                "--chapter", "9", "--out", str(out)] + [str(a) for a in World.args()],
                               cwd=str(s), env=env, capture_output=True, text=True, timeout=600)
            self.assertEqual(r.returncode, CLI.EXIT_USAGE, (out, r.stderr))
            self.assertIn("refusing to write", r.stderr)
            self.assertEqual(_tree(s), before, out)
            if out.name == "trilingual":
                self.assertFalse(out.exists(), out)


# =====================================================================================================
# open and local-only output never share a folder tree; output folders do not nest
# =====================================================================================================

class TestModeIsolation(unittest.TestCase):

    def test_local_only_inside_an_open_folder_is_refused(self):
        a = _fresh("iso_a") / "open"
        self.assertEqual(_compare(a)[0], CLI.EXIT_OK)
        before = _tree(a)
        code, _o, err = _compare(a / "local", "--include-local-only")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("never share a folder tree", err)
        self.assertFalse((a / "local").exists())
        self.assertEqual(_tree(a), before)

    def test_open_output_into_the_parent_of_a_local_folder_is_refused(self):
        b = _fresh("iso_b") / "tree"
        self.assertEqual(_compare(b / "local", "--include-local-only")[0], CLI.EXIT_OK)
        before = _tree(b)
        code, _o, err = _compare(b)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("local-only output", err)
        self.assertEqual(_tree(b), before)
        self.assertEqual(sorted(p.name for p in b.iterdir()), ["local"])

    def test_open_output_inside_a_local_folder_is_refused(self):
        c = _fresh("iso_c") / "local"
        self.assertEqual(_compare(c, "--include-local-only")[0], CLI.EXIT_OK)
        code, _o, err = _compare(c / "sub")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertFalse((c / "sub").exists())

    def test_output_folders_do_not_nest_in_the_same_mode(self):
        d = _fresh("iso_d") / "open"
        self.assertEqual(_compare(d)[0], CLI.EXIT_OK)
        code, _o, err = _compare(d / "sub")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("do not nest", err)
        self.assertFalse((d / "sub").exists())
        e = _fresh("iso_e") / "tree"
        self.assertEqual(_compare(e / "sub")[0], CLI.EXIT_OK)
        before = _tree(e)
        code, _o, err = _compare(e)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("do not nest", err)
        self.assertEqual(_tree(e), before)
        self.assertEqual(_compare(e / "sub")[0], CLI.EXIT_OK)                 # the folder itself: runs accumulate

    def test_an_unreadable_marker_above_refuses_both_modes(self):
        f = _fresh("iso_f")
        (f / RP.RUN_MARKER).write_text("{broken", encoding="utf-8")
        for extra in ((), ("--include-local-only",)):
            code, _o, err = _compare(f / "sub", *extra)
            self.assertEqual(code, CLI.EXIT_USAGE, (extra, err))
            self.assertIn("cannot be read", err)
        self.assertFalse((f / "sub").exists())

    def test_versions_export_markers_above_and_below_count(self):
        from studio.trilingual.versions import registry as R
        self.assertEqual(RP.VERSIONS_EXPORT_MARKER, R.EXPORT_MARKER)
        g = _fresh("iso_g")
        R.write_records([], g / "deep" / "local-records", open_only=False)      # local-only export, no run marker
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(g)
        self.assertIn("local-only output", str(cm.exception))
        with self.assertRaises(RP.OutputRefused):
            _writer(g / "deep" / "local-records" / "sub")                    # open output inside it
        h = _fresh("iso_h")
        R.write_records([], h / "open-records")
        with self.assertRaises(RP.OutputRefused):
            _writer(h / "open-records" / "local", open_only=False)
        with self.assertRaises(RP.OutputRefused):                             # the lenient check too
            RP.check_mode_isolation(h / "open-records" / "local", open_only=False)
        RP.check_mode_isolation(h / "open-records" / "sub", open_only=True)   # same mode: fine for a registry

    def test_the_run_folders_own_version_records_are_not_a_nested_folder(self):
        class _NoRecords:
            inputs = {}

            def records(self, open_only=True):
                return []

        i = _fresh("iso_i") / "out"
        for _ in range(2):                                                    # the second run sees its own records
            w = _writer(i, claims=("versions-records",))
            RP.write_version_records(w, _NoRecords())
            _finish(w)
        self.assertTrue((i / RP.VERSION_RECORDS_DIR / RP.VERSIONS_EXPORT_MARKER).is_file())
        RP.check_mode_isolation(i / RP.VERSION_RECORDS_DIR, open_only=True)  # what registry.write_records may call
        with self.assertRaises(RP.OutputRefused):
            RP.check_mode_isolation(i / RP.VERSION_RECORDS_DIR, open_only=True, strict=True)
        with self.assertRaises(RP.OutputRefused):
            RP.check_mode_isolation(i / RP.VERSION_RECORDS_DIR, open_only=False)

    def test_a_cache_folder_follows_the_mode_rule(self):
        j = _fresh("iso_j") / "open"
        _open_folder(j)
        with self.assertRaises(RP.OutputRefused):
            RP.check_output_dir(j / "cache", open_only=False)               # a local run's cache in open output
        self.assertEqual(RP.check_output_dir(j / "cache", open_only=True), (j / "cache").resolve())


# =====================================================================================================
# symbolic links never join open and local-only output; a marker that is not a file is refused
# =====================================================================================================

class TestLinksAndNonFiles(unittest.TestCase):

    def setUp(self):
        if not _can_symlink():
            self.skipTest("no symbolic links here")

    def test_local_output_spelt_through_a_link_in_an_open_folder_is_refused(self):
        s = _fresh("link_a")
        a = s / "A"
        self.assertEqual(_compare(a)[0], CLI.EXIT_OK)
        (s / "elsewhere").mkdir()
        os.symlink(s / "elsewhere" / "L", a / "priv")
        before = _tree(a)
        code, _o, err = _compare(a / "priv", "--include-local-only")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("never share a folder tree", err)
        self.assertIn("symbolic link", err)
        code, _o, err = _compare(a / "priv")                                  # open: output folders do not nest
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("do not nest", err)
        self.assertEqual(list((s / "elsewhere").iterdir()), [])                # nothing written behind the link
        self.assertEqual(_tree(a), before)
        code, _o, err = _compare(a)                                           # an open folder holds no link at all,
        self.assertEqual(code, CLI.EXIT_USAGE, err)                           # one that leads nowhere yet included
        self.assertIn("is a symbolic link", err)
        self.assertEqual(_tree(a), before)
        # the same through a linked parent: X/via -> A, out X/via/sub
        x = s / "X"
        x.mkdir()
        os.symlink(a, x / "via")
        with self.assertRaises(RP.OutputRefused) as cm:
            RP.check_output_dir(x / "via" / "sub", open_only=False)
        self.assertIn("never share a folder tree", str(cm.exception))

    def test_open_output_reaching_local_output_through_a_link_is_refused(self):
        s = _fresh("link_b")
        loc = s / "L"
        self.assertEqual(_compare(loc, "--include-local-only")[0], CLI.EXIT_OK)
        a = s / "A"
        a.mkdir()
        os.symlink(loc, a / "priv")
        before = _tree(loc)
        code, _o, err = _compare(a)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("%s, which is a symbolic link (to %s)" % (a.resolve() / "priv", loc), err)
        self.assertEqual(sorted(p.name for p in a.iterdir()), ["priv"])
        self.assertEqual(_tree(loc), before)
        with self.assertRaises(RP.OutputRefused) as cm:                       # the lenient check follows the link
            RP.check_mode_isolation(a, open_only=True)
        self.assertIn("local-only output", str(cm.exception))
        self.assertIn("through a symbolic link", str(cm.exception))
        # and the reverse: a local run into a folder whose link reaches open output
        o = s / "O"
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)
        b = s / "B"
        b.mkdir()
        os.symlink(o, b / "pub")
        code, _o, err = _compare(b, "--include-local-only")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertEqual(sorted(p.name for p in b.iterdir()), ["pub"])
        # a local output folder that links to another local one: they do not nest either
        loc2 = s / "L2"
        self.assertEqual(_compare(loc2, "--include-local-only")[0], CLI.EXIT_OK)
        c = s / "C"
        c.mkdir()
        os.symlink(loc2, c / "priv")
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(c, open_only=False)
        self.assertIn("do not nest", str(cm.exception))

    def test_link_loops_end_and_harmless_links_are_accepted(self):
        # links below a LOCAL output folder (and below any folder checked leniently: a --cache-dir) are followed;
        # an open run's --out holds none (TestLinksBelowAnOpenOutput)
        s = _fresh("link_loops")
        out = s / "out"
        _open_folder(out, open_only=False)
        plain = s / "plain" / "inner"
        plain.mkdir(parents=True)
        os.symlink(out, out / "self")                                         # a loop to the folder itself
        os.symlink("..", out / PS_DIR / "back")                               # a link back up
        os.symlink(s / "plain", out / "plainlink")                            # a folder with no output
        os.symlink(plain, plain / "loop")                                     # a loop below that
        os.symlink(s / "missing", out / "dangling")                           # leads nowhere
        self.assertEqual(RP.check_mode_isolation(out, open_only=False, strict=True), out.resolve())
        self.assertEqual(RP.check_mode_isolation(out, open_only=False), out.resolve())  # lenient (--cache-dir)
        w = _writer(out, open_only=False, claims=("compare:psalms:9",))
        w.scope = "compare:psalms:9"
        w.write_text(MD9, "# nine\n\nline one\nline two", "compare_chapter_md")
        _finish(w)
        # once open output appears behind the harmless link, the local folder is refused
        _open_folder(s / "plain" / "O")
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(out, open_only=False)
        self.assertIn("symbolic link", str(cm.exception))
        self.assertIn("holds open output", str(cm.exception))

    def test_folders_above_follow_the_spelling(self):
        s = _fresh("link_above")
        (s / "X").mkdir()
        (s / "Y" / "deep").mkdir(parents=True)
        (s / "Z").mkdir()
        os.symlink(s / "Y" / "deep", s / "X" / "l1")                          # X/l1 -> Y/deep
        os.symlink(s / "Z", s / "Y" / "deep" / "l2")                          # Y/deep/l2 -> Z
        spelled = s / "X" / "l1" / "l2" / "out"
        above = RP._folders_above(spelled, spelled.resolve())
        r = s.resolve()
        for folder in (r / "Z", r, r / "X", r / "Y" / "deep", r / "Y"):
            self.assertIn(folder, above)
        self.assertNotIn(r / "Z" / "out", above)
        # '..' after a link is the link target's parent, as the operating system resolves it
        above = RP._folders_above(s / "X" / "l1" / ".." / "out2", (s / "Y" / "out2").resolve())
        self.assertIn(r / "Y", above)
        self.assertIn(r / "X", above)                                        # passed through on the way
        with self.assertRaises(RP.OutputRefused):                             # a marker in Y counts
            (s / "Y" / RP.LOCAL_MARKER).write_text("x", encoding="utf-8")
            RP.check_output_dir(s / "X" / "l1" / "l2" / "out")

    def test_a_link_to_a_sub_folder_of_output_of_the_other_mode_is_refused(self):
        s = _fresh("link_sub")
        loc, o = s / "L", s / "O"
        self.assertEqual(_compare(loc, "--include-local-only")[0], CLI.EXIT_OK)
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)
        before_o, before_l = _tree(o), _tree(loc)
        for target in (loc / "03_Wisdom", loc / PS_DIR):                     # one level down, and deeper
            os.symlink(target, o / "priv")
            code, _out, err = _compare(o)                                     # an open --out holds no link at all
            self.assertEqual(code, CLI.EXIT_USAGE, (target, err))
            self.assertIn("is a symbolic link (to %s)" % target, err)
            with self.assertRaises(RP.OutputRefused) as cm:                   # the lenient check (--cache-dir)
                RP.check_output_dir(o, open_only=True)                        # follows it into the local output
            self.assertIn("through a symbolic link", str(cm.exception))
            self.assertIn("lies inside %s" % loc.resolve(), str(cm.exception))
            self.assertIn("local-only output", str(cm.exception))
            os.unlink(o / "priv")
            self.assertEqual(_tree(o), before_o)                              # nothing written
        self.assertEqual(_tree(loc), before_l)
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)                         # without the link: fine again
        # the reverse: a local run into a folder linking to a sub-folder of open output
        os.symlink(o / "summary", loc / "pub")
        code, _out, err = _compare(loc, "--include-local-only")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("lies inside %s" % o.resolve(), err)
        self.assertIn("holds open output", err)
        os.unlink(loc / "pub")
        self.assertEqual(_tree(loc), before_l)
        # the same mode: output folders do not nest, through a link to a sub-folder either
        l2 = s / "L2"
        self.assertEqual(_compare(l2, "--include-local-only")[0], CLI.EXIT_OK)
        os.symlink(l2 / "summary", loc / "priv")
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(loc, open_only=False)
        self.assertIn("do not nest", str(cm.exception))
        RP.check_mode_isolation(loc, open_only=False)                         # lenient: same mode is fine

    def test_a_link_to_a_file_of_output_of_the_other_mode_is_refused(self):
        s = _fresh("link_file")
        loc, o = s / "L", s / "O"
        self.assertEqual(_compare(loc, "--include-local-only")[0], CLI.EXIT_OK)
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)
        before = _tree(o)
        os.symlink(loc / MD9, o / "notes.md")                                 # not a product name: no other check
        code, _out, err = _compare(o)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("notes.md, which is a symbolic link", err)
        with self.assertRaises(RP.OutputRefused) as cm:                       # lenient: followed to its folder
            RP.check_mode_isolation(o, open_only=True)
        self.assertIn("lies inside %s" % loc.resolve(), str(cm.exception))
        self.assertIn("local-only output", str(cm.exception))
        os.unlink(o / "notes.md")
        self.assertEqual(_tree(o), before)                                    # nothing was written
        os.symlink(s / "missing.md", o / "notes.md")                          # a dangling link reaches nothing
        os.symlink(s / "plain.txt", o / "plain.txt")
        (s / "plain.txt").write_text("plain\n", encoding="utf-8")            # a file outside any output folder
        self.assertEqual(RP.check_mode_isolation(o, open_only=True), o.resolve())   # lenient: harmless
        code, _out, err = _compare(o)                                         # an open --out: no link at all
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("is a symbolic link", err)
        os.unlink(o / "notes.md")
        os.unlink(o / "plain.txt")
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)
        os.symlink(o / RP.SUMMARY_NAME, loc / "open-summary.md")              # and the reverse
        code, _out, err = _compare(loc, "--include-local-only")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("holds open output", err)

    def test_a_linked_versions_folder_is_not_the_folders_own_records(self):
        from studio.trilingual.versions import registry as R
        s = _fresh("link_versions")
        o = s / "O"
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)
        v = s / "elsewhere" / "V"
        R.write_records([], v / "records", open_only=False)                  # a local-only export elsewhere
        before = _tree(o)
        os.symlink(v, o / "versions")                                         # <out>/versions -> it
        code, _out, err = _compare(o)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("versions, which is a symbolic link", err)
        for strict in (True, False):                                          # what write_records would call too
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(o, open_only=True, strict=strict)
        self.assertIn("local-only output (%s)" % RP.VERSIONS_EXPORT_MARKER, str(cm.exception))   # lenient: followed
        self.assertIn("through a symbolic link", str(cm.exception))
        os.unlink(o / "versions")
        (o / "versions").mkdir()                                              # a real versions/, linked records/
        os.symlink(v / "records", o / RP.VERSION_RECORDS_DIR)
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(o)
        self.assertIn("records, which is a symbolic link", str(cm.exception))
        with self.assertRaises(RP.OutputRefused) as cm:
            RP.check_mode_isolation(o, open_only=True)
        self.assertIn("local-only output", str(cm.exception))
        os.unlink(o / RP.VERSION_RECORDS_DIR)
        (o / "versions").rmdir()
        self.assertEqual(_tree(o), before)
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)

    def test_folders_a_link_target_passes_through_count(self):
        s = _fresh("link_chain")
        m, p = s / "m", s / "p"
        m.mkdir()
        p.mkdir()
        os.symlink(p, m / "n")                                                # m/n -> p
        (m / RP.LOCAL_MARKER).write_text("local\n", encoding="utf-8")        # m: local-only output
        a = s / "A"
        a.mkdir()
        os.symlink(m / "n", a / "l")                                          # A/l -> m/n -> p
        r = s.resolve()
        self.assertIn(r / "m", RP._folders_above(a / "l" / "sub", (p / "sub").resolve()))
        self.assertIn(r / "m", RP._folders_above(a / "l", p.resolve()))      # the last name a link too
        with self.assertRaises(RP.OutputRefused) as cm:                       # --out spelt through it
            RP.check_output_dir(a / "l" / "sub", open_only=True)
        self.assertIn("never share a folder tree", str(cm.exception))
        o = s / "O"                                                           # and a link below an output folder
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)
        os.symlink(m / "n", o / "priv")
        code, _out, err = _compare(o)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("priv, which is a symbolic link", err)
        with self.assertRaises(RP.OutputRefused) as cm:                       # the lenient check follows it
            RP.check_mode_isolation(o, open_only=True)
        self.assertIn("the link's target passes through %s" % m.resolve(), str(cm.exception))
        os.unlink(o / "priv")
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)

    def test_a_run_marker_that_is_not_a_file_is_refused_before_writing(self):
        s = _fresh("marker_kinds")
        d = s / "D"
        (d / RP.RUN_MARKER).mkdir(parents=True)                               # a folder named like the marker
        code, _o, err = _compare(d)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("is a folder, not a file", err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(sorted(p.name for p in d.iterdir()), [RP.RUN_MARKER])
        # a link to a valid marker elsewhere: never written through
        src = s / "src"
        _open_folder(src)
        e = s / "E"
        e.mkdir()
        target = s / "kept-marker.json"
        target.write_bytes((src / RP.RUN_MARKER).read_bytes())
        os.symlink(target, e / RP.RUN_MARKER)
        before = target.read_bytes()
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(e)
        self.assertIn("symbolic link", str(cm.exception))
        self.assertEqual(target.read_bytes(), before)
        if hasattr(os, "mkfifo"):                                             # never opened: no hang
            f = s / "F"
            f.mkdir()
            os.mkfifo(f / RP.RUN_MARKER)
            with self.assertRaises(RP.OutputRefused) as cm:
                _writer(f)
            self.assertIn("special file", str(cm.exception))
            with self.assertRaises(RP.OutputRefused):                         # the same marker above
                _writer(f / "sub")

    def test_other_files_every_run_writes_must_be_files(self):
        s = _fresh("fixed_kinds")
        for name in (RP.SUMMARY_NAME, RP.MANIFEST_NAME, RP.LOCAL_MARKER):
            d = s / ("d-" + name)
            (d / name).mkdir(parents=True)
            for open_only in (True, False):
                with self.assertRaises(RP.OutputRefused, msg=(name, open_only)):
                    _writer(d, open_only=open_only)
            self.assertEqual(sorted(p.name for p in d.iterdir()), [name])
        code, _o, err = _compare(s / ("d-" + RP.SUMMARY_NAME))
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertNotIn("Traceback", err)


# =====================================================================================================
# case-insensitive file systems (macOS APFS, Windows)
# =====================================================================================================

class TestCaseInsensitiveFileSystems(unittest.TestCase):

    def test_probe_agrees_with_this_file_system(self):
        d = _fresh("ci_probe")
        (d / "Probe").mkdir()
        self.assertEqual(RP._case_insensitive_fs(d / "Probe" / "missing" / "x"), (d / "probe").exists())

    def test_case_variant_of_an_existing_protected_folder(self):
        s = _fresh("ci_real")
        prot = s / "Prot"
        prot.mkdir()
        variant = s / "prot" / "x"
        if _case_insensitive_here():                                          # macOS, Windows: the same folder
            with self.assertRaises(RP.OutputRefused):
                RP.check_output_dir(variant, pack_dir=prot)
            self.assertTrue(RP.fs_within(variant, prot))
        else:                                                                 # Linux: a different folder
            self.assertEqual(RP.check_output_dir(variant, pack_dir=prot), variant.resolve())
            self.assertFalse(RP.fs_within(variant, prot))
            self.assertFalse((s / "prot").exists())
        self.assertTrue(RP.fs_within(prot / "x", prot))

    def test_folder_identity_alone_finds_a_protected_folder(self):
        # a second mount or spelling of a folder: simulated by switching the name comparison off
        s = _fresh("ci_identity")
        prot = s / "prot"
        (prot / "deep").mkdir(parents=True)
        with mock.patch.object(RP, "is_within", return_value=False), \
                mock.patch.object(RP, "_case_insensitive_fs", return_value=False):
            self.assertTrue(RP.fs_within(prot / "deep" / "new" / "x", prot))
            self.assertFalse(RP.fs_within(s / "other" / "x", prot))
            with self.assertRaises(RP.OutputRefused):
                RP.check_output_dir(prot / "deep" / "out", pack_dir=prot)
            self.assertEqual(RP.check_output_dir(s / "other", pack_dir=prot), (s / "other").resolve())

    def _second_mount(self, real: Path, alias: Path):
        """``alias`` reported as a second mount of ``real`` (the same st_dev / st_ino), as a bind mount is."""
        orig = RP._PathProbe._identity
        real_id = orig(real)

        def fake(p):
            return real_id if Path(p) == alias else orig(p)
        return mock.patch.object(RP._PathProbe, "_identity", staticmethod(fake))

    def test_second_mount_refuses_protected_folders_not_created_yet(self):
        s = _fresh("ci_mount")
        real, alias = s / "real", s / "alias"
        real.mkdir()
        alias.mkdir()
        env = {"CTS_DATA_DIR": str(real / "notyet" / "data"), "CTS_OUTPUT_ROOT": str(real / "studio-out")}
        with mock.patch.dict(os.environ, env):
            self.assertEqual(RP.check_output_dir(alias / "notyet" / "data" / "x"),     # unrelated folders
                             (alias / "notyet" / "data" / "x").resolve())
            with self._second_mount(real, alias), \
                    mock.patch.object(RP, "_case_insensitive_fs", return_value=False):
                self.assertTrue(RP.fs_within(alias / "notyet" / "data" / "x", real / "notyet" / "data"))
                self.assertFalse(RP.fs_within(alias / "notyet" / "other", real / "notyet" / "data"))
                self.assertFalse(RP.fs_within(alias / "notyet" / "DATA" / "x", real / "notyet" / "data"))
                with self.assertRaises(RP.OutputRefused):                             # CTS_DATA_DIR below
                    RP.check_output_dir(alias / "notyet" / "data" / "x")
                with self.assertRaises(RP.OutputRefused) as cm:                      # CTS_OUTPUT_ROOT itself
                    RP.check_output_dir(alias / "studio-out")
                self.assertIn("itself", str(cm.exception))
                self.assertEqual(RP.check_output_dir(alias / "notyet" / "other"),
                                 (alias / "notyet" / "other").resolve())
            with self._second_mount(real, alias), \
                    mock.patch.object(RP, "_case_insensitive_fs", return_value=True):  # names folded there
                self.assertTrue(RP.fs_within(alias / "NotYet" / "DATA" / "x", real / "notyet" / "data"))
        self.assertFalse(any(real.iterdir()))
        self.assertFalse(any(alias.iterdir()))

    def test_a_real_bind_mount_of_the_checkout(self):
        unshare = shutil.which("unshare")
        if not (hasattr(os, "geteuid") and os.geteuid() == 0 and unshare):
            self.skipTest("needs root and unshare to bind-mount")
        alias = _fresh("bind") / "alias"
        alias.mkdir()
        probe = ("import json, sys; from pathlib import Path; from studio.trilingual import report as RP\n"
                 "a = Path(sys.argv[1]); res = {}\n"
                 "for k, p, oo in (('data', a / 'data' / 'x', True), ('local', a / 'local-out', False),\n"
                 "                 ('self', a, True), ('open', a / 'build' / 'open-x', True)):\n"
                 "    try: RP.check_output_dir(p, open_only=oo); res[k] = 'accepted'\n"
                 "    except RP.OutputRefused: res[k] = 'refused'\n"
                 "print('RESULT ' + json.dumps(res))\n")
        script = ('mount --bind "$1" "$2" 2>/dev/null || { echo NOMOUNT; exit 0; }; '
                  'cd "$1" && "$3" -B -c "$4" "$2"')
        r = subprocess.run([unshare, "-m", "sh", "-c", script, "sh", str(ROOT), str(alias), sys.executable, probe],
                           env=_env_clean(), capture_output=True, text=True, timeout=120)
        lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("RESULT ", "NOMOUNT"))]
        if r.returncode != 0 and not lines or lines and lines[0] == "NOMOUNT":
            self.skipTest("bind mounts are not allowed here: %s" % (r.stderr.strip()[:200] or "NOMOUNT"))
        self.assertTrue(lines, r.stderr)
        res = json.loads(lines[0][len("RESULT "):])
        data_exists = (ROOT / "data").exists()
        self.assertEqual(res, {"data": "refused", "local": "refused", "self": "refused", "open": "accepted"},
                         (data_exists, r.stderr))

    @staticmethod
    def _mountinfo(path: Path, *mounts) -> Path:
        """A mount table (``/proc/self/mountinfo`` lines) at ``path``: each ``(device, root, mount point)``."""
        def esc(p):
            return "".join("\\%03o" % ord(c) if c in " \t\n\\" else c for c in str(p))
        path.write_text("".join("%d 1 %s %s %s rw - zzfs zz rw\n" % (i + 1, dev, esc(root), esc(mp))
                                for i, (dev, root, mp) in enumerate(mounts)), encoding="utf-8")
        return path

    def test_a_bind_mount_of_a_sub_folder(self):
        # `mount --bind T/sub V` (simulated: a mount table naming V a mount of T/sub, and V reported as T/sub by
        # identity): V and every folder below it lie inside T, which neither V's spelling nor its parents show; the
        # mount table gives that other spelling (``_bind_aliases``) for the input, protected-folder and git rules
        s = _fresh("bind_sub").resolve()
        t, v = s / "T", s / "V"
        (t / "sub").mkdir(parents=True)
        v.mkdir()
        mi = self._mountinfo(s / "mountinfo", ("0:99", "/", "/"), ("0:99", t / "sub", v))
        whole = self._mountinfo(s / "mountinfo-whole", ("0:99", "/", "/"), ("0:98", "/", v))
        for out in (v, v / "out"):                                             # no such mount: another folder
            self.assertEqual(RP.check_output_dir(out, inputs=[t]), out)
        with mock.patch.object(RP, "_MOUNTINFO", str(whole)), self._second_mount(t / "sub", v):
            self.assertEqual(RP._bind_aliases(v), [])                         # a whole file system mounted at V
        with mock.patch.object(RP, "_MOUNTINFO", str(mi)):
            self.assertEqual(RP._bind_aliases(v), [])                         # not the same folder by identity
            with self._second_mount(t / "sub", v):
                self.assertEqual(RP._bind_aliases(v), [t / "sub"])
                self.assertEqual(RP._bind_aliases(t / "sub"), [])
                for out in (v, v / "out", v / "a" / "b"):
                    alias = t / "sub" / out.relative_to(v)
                    for open_only in (True, False):
                        with self.assertRaises(RP.OutputRefused, msg=(out, open_only)) as cm:
                            RP.check_output_dir(out, open_only=open_only, inputs=[t])
                        self.assertIn("refusing to write inside an input folder (%s) (%s is also %s, through a bind "
                                      "mount)" % (t, out, alias), str(cm.exception))
                    self.assertTrue(RP.fs_within(out, t))
                self.assertEqual(RP.check_output_dir(v / "out", inputs=[s / "other"]), v / "out")
                with mock.patch.dict(os.environ, {"CTS_DATA_DIR": str(t / "data")}):
                    self.assertEqual(RP.check_output_dir(v / "data" / "x"), v / "data" / "x")   # T/sub/data: not it
                with mock.patch.dict(os.environ, {"CTS_DATA_DIR": str(t)}):
                    with self.assertRaises(RP.OutputRefused) as cm:           # a protected folder holding T/sub
                        RP.check_output_dir(v / "x")
                    self.assertIn("through a bind mount", str(cm.exception))
                _work_tree(t)                                                  # T a git work tree
                with self.assertRaises(RP.OutputRefused) as cm:
                    RP.check_output_dir(v / "local-out", open_only=False)
                self.assertIn("git", str(cm.exception))
                self.assertIn("through a bind mount", str(cm.exception))
        self.assertEqual(RP.check_output_dir(v / "local-out", open_only=False), v / "local-out")
        self.assertFalse(any(v.iterdir()))

    def test_a_real_bind_mount_of_a_sub_folder(self):
        # the same with a real bind mount (root, a private mount namespace): an input's sub-folder and a sub-folder
        # of the checkout bind-mounted elsewhere
        unshare = shutil.which("unshare")
        if not (hasattr(os, "geteuid") and os.geteuid() == 0 and unshare):
            self.skipTest("needs root and unshare to bind-mount")
        s = _fresh("bind_real_sub").resolve()
        t, v, v2 = s / "T", s / "V", s / "V2"
        for d in (t / "sub", v, v2):
            d.mkdir(parents=True)
        probe = ("import json, sys; from pathlib import Path; from studio.trilingual import report as RP\n"
                 "t, v, v2 = map(Path, sys.argv[1:4]); res = {}\n"
                 "for k, p, oo, inp in (('input', v, True, [t]), ('input-below', v / 'out', True, [t]),\n"
                 "                      ('repo', v2 / 'local-out', False, []), ('other', v / 'out', True, [])):\n"
                 "    try: RP.check_output_dir(p, open_only=oo, inputs=inp); res[k] = 'accepted'\n"
                 "    except RP.OutputRefused: res[k] = 'refused'\n"
                 "print('RESULT ' + json.dumps(res))\n")
        script = ('mount --bind "$1/sub" "$2" 2>/dev/null && mount --bind "$4" "$3" 2>/dev/null '
                  '|| { echo NOMOUNT; exit 0; }; cd "$4" && "$5" -B -c "$6" "$1" "$2" "$3"')
        r = subprocess.run([unshare, "-m", "sh", "-c", script, "sh", str(t), str(v), str(v2), str(ROOT / "tests"),
                            sys.executable, probe], env=dict(_env_clean(), PYTHONPATH=str(ROOT)),
                           capture_output=True, text=True, timeout=120)
        lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("RESULT ", "NOMOUNT"))]
        if r.returncode != 0 and not lines or lines and lines[0] == "NOMOUNT":
            self.skipTest("bind mounts are not allowed here: %s" % (r.stderr.strip()[:200] or "NOMOUNT"))
        self.assertTrue(lines, r.stderr)
        self.assertEqual(json.loads(lines[0][len("RESULT "):]),
                         {"input": "refused", "input-below": "refused", "repo": "refused", "other": "accepted"},
                         r.stderr)
        self.assertFalse(any(v.iterdir()))

    def test_second_spelling_of_the_checkout_on_a_case_insensitive_volume(self):
        alias = ROOT.parent / ROOT.name.swapcase()
        self.assertNotEqual(alias.name, ROOT.name)
        s = _fresh("ci_sim")
        with mock.patch.object(RP, "_case_insensitive_fs", return_value=True), \
                mock.patch.dict(os.environ, {"CTS_DATA_DIR": str(s / "Data-Dir")}):
            with self.assertRaises(RP.OutputRefused):                         # local output inside the checkout
                RP.check_output_dir(alias / "local-out", open_only=False)
            with self.assertRaises(RP.OutputRefused):                         # the checkout itself
                RP.check_output_dir(alias)
            with self.assertRaises(RP.OutputRefused):                         # its data folder
                RP.check_output_dir(alias / "DATA" / "x")
            with self.assertRaises(RP.OutputRefused):                         # a protected folder not created yet
                RP.check_output_dir(s / "data-dir" / "x")
            self.assertTrue(RP.fs_within(alias / "a", ROOT))
        if not alias.exists():                                                # case-sensitive: another folder
            self.assertEqual(RP.check_output_dir(alias / "local-out"), (alias / "local-out").resolve())
            if RP.git_work_tree(ROOT.parent) is None:     # (a checkout nested in another work tree refuses it)
                self.assertEqual(RP.check_output_dir(alias / "local-out", open_only=False),
                                 (alias / "local-out").resolve())
            self.assertFalse(alias.exists())


# =====================================================================================================
# platform artefacts and line ends never lock a folder; real changes still do
# =====================================================================================================

class TestPlatformArtefacts(unittest.TestCase):

    def test_os_artefacts_never_lock_a_folder(self):
        out = _fresh("artefacts") / "out"
        _open_folder(out)
        artefacts = ["summary/.DS_Store", "quotations/Thumbs.db", "summary/desktop.ini", "summary/Desktop.INI",
                     PS_DIR + "/._21_Psalms_09_Trilingual.md", ".DS_Store", "quotations/.directory"]
        for rel in artefacts:
            (out / rel).write_bytes(b"\x00\x01finder")
            self.assertTrue(RP.is_os_artefact(rel), rel)
        self.assertEqual([r for r in RP.product_files(out) if RP.is_os_artefact(r)], [])
        w = _writer(out)                                                      # accepted
        w.scope = "compare:psalms"
        w.write_text(MD9, "# nine again", "compare_chapter_md")
        _finish(w)
        listed = {e["path"] for e in RP.read_run_marker(out)["files"]}
        for rel in artefacts:
            self.assertTrue((out / rel).is_file(), rel)                       # left in place, never listed
            self.assertNotIn(rel, listed)
        self.assertFalse(RP.is_os_artefact("summary/compare-21-psalms.json"))

    def test_appledouble_companions_of_every_product(self):
        # macOS keeps a file's extended attributes in an AppleDouble companion '._<name>' (a binary header, no JSON)
        # on a volume that has none (exFAT, FAT, SMB): beside a .json or .json.gz product it is no unreadable JSON
        # file, and a rerun is accepted; a '._' file is still a file whose bytes count
        import struct
        ad = struct.pack(">II16sH", 0x00051607, 0x00020000, b"Mac OS X        ", 0) + b"\x00" * 64
        out = _fresh("appledouble") / "out"
        self.assertEqual(_compare(out)[0], CLI.EXIT_OK)
        products = [e["path"] for e in RP.read_run_marker(out)["files"]] + [RP.RUN_MARKER]
        self.assertTrue(any(p.endswith(".json.gz") for p in products), products)
        self.assertIn(RP.MANIFEST_NAME, products)
        for rel in products:
            folder, _sep, name = rel.rpartition("/")
            (out / folder / ("._" + name)).write_bytes(ad)
        for _ in range(2):
            code, _o, err = _compare(out)
            self.assertEqual(code, CLI.EXIT_OK, err)
        eb = b"zz synthetic saints english\n" * 3
        with _pinned_as((eb, "english/joel/Joel.txt")):
            (out / "summary" / "._notes.txt").write_bytes(eb)
            code, _o, err = _compare(out)
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("._notes.txt, a copy of the `versions fetch` download english/joel/Joel.txt", err)

    def test_crlf_checkout_is_accepted_and_rewritten(self):
        out = _fresh("crlf") / "out"
        _open_folder(out)
        recorded = {e["path"]: e["sha256"] for e in RP.read_run_marker(out)["files"]}
        converted = _to_crlf(out)
        self.assertIn(MD9, converted)
        self.assertIn(QUOT_MD, converted)
        w = _writer(out, claims=("compare:psalms:9",))                        # accepted
        w.scope = "compare:psalms:9"
        w.write_text(MD9, "# nine\n\nline one\nline two", "compare_chapter_md")
        _finish(w)
        self.assertNotIn(b"\r", (out / MD9).read_bytes())                     # rewritten with LF
        self.assertIn(b"\r\n", (out / QUOT_MD).read_bytes())                  # not claimed: kept as it is
        files = {e["path"]: e["sha256"] for e in RP.read_run_marker(out)["files"]}
        self.assertEqual(files[QUOT_MD], recorded[QUOT_MD])                   # the LF digest stays recorded
        _writer(out, claims=())                                               # and is accepted again

    def test_crlf_stale_file_is_removed(self):
        out = _fresh("crlf_stale") / "out"
        _open_folder(out)
        (out / MD10).write_bytes((out / MD10).read_bytes().replace(b"\n", b"\r\n"))
        w = _writer(out, claims=CLAIMS)
        w.scope = "compare:psalms"
        w.write_text(MD9, "# nine", "compare_chapter_md")
        self.assertIn(MD10, w.remove_stale())
        self.assertFalse((out / MD10).exists())

    def test_real_changes_are_still_refused(self):
        def changed(mutate):
            out = _fresh("crlf_changed") / "out"
            _open_folder(out)
            _to_crlf(out)
            p = out / QUOT_MD
            p.write_bytes(mutate(p.read_bytes()))
            with self.assertRaises(RP.OutputRefused) as cm:
                _writer(out, claims=())
            self.assertIn("restore", str(cm.exception))
            self.assertIn(QUOT_MD, str(cm.exception))

        changed(lambda b: b + b"appended line\r\n")                           # a real edit
        changed(lambda b: b.replace(b"\r\n", b"\r", 1))                       # a lone CR for a line end
        changed(lambda b: b.replace(b"\r\n", b"\r\r\n", 1))                   # an extra CR
        changed(lambda b: b.replace(b"\r\n", b"\n\n", 1))                     # an extra line
        gz = _fresh("gz") / "x.json.gz"
        raw = RP.gzip_bytes(b'{\n "a": 1\n}\n') + b"\n"                     # gzip bytes holding an LF byte
        gz.write_bytes(raw)
        sha = hashlib.sha256(raw).hexdigest()
        self.assertTrue(RP.digest_matches(gz, sha))
        gz.write_bytes(raw.replace(b"\n", b"\r\n"))                           # never normalised
        self.assertFalse(RP.digest_matches(gz, sha))

    def test_unlisted_product_message_says_what_to_do(self):
        out = _fresh("unlisted") / "out"
        _open_folder(out)
        (out / "summary" / "notes-from-a-copy.json").write_text("{}", encoding="utf-8")
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(out)
        self.assertIn("move them out", str(cm.exception))
        self.assertIn("summary/notes-from-a-copy.json", str(cm.exception))

    def test_command_line_reruns_after_finder_and_autocrlf(self):
        out = _fresh("cli_crlf") / "out"
        self.assertEqual(_compare(out)[0], CLI.EXIT_OK)
        _to_crlf(out)
        (out / "summary" / ".DS_Store").write_bytes(b"\x00finder")
        (out / PS_DIR / ".DS_Store").write_bytes(b"\x00finder")
        code, _o, err = _compare(out)
        self.assertEqual(code, CLI.EXIT_OK, err)
        self.assertNotIn(b"\r", (out / MD9).read_bytes())
        m = RP.read_run_marker(out)
        self.assertTrue(m["last_run_complete"])
        for e in m["files"]:
            if e["sha256"]:
                self.assertTrue(RP.digest_matches(out / e["path"], e["sha256"]), e["path"])


# =====================================================================================================
# line ends: '\n' on every platform
# =====================================================================================================

class TestLineEnds(unittest.TestCase):
    """CPython's Windows text mode writes CR LF for every '\\n' (``newline=None``): simulated here by the pure
    Python ``io`` with ``os.linesep`` = CR LF, the rule ``_pyio.TextIOWrapper`` applies."""

    def _windows_text_mode(self):
        return mock.patch.object(os, "linesep", "\r\n"), mock.patch("io.open", _pyio.open)

    def test_the_simulation_turns_text_mode_into_crlf(self):
        p = _fresh("lineends") / "probe.txt"
        a, b = self._windows_text_mode()
        with a, b:
            p.write_text("one\ntwo\n", encoding="utf-8")
        self.assertEqual(p.read_bytes(), b"one\r\ntwo\r\n")                   # the test below is meaningful

    def test_swete_table_is_written_with_lf(self):
        data = {"schema": "synthetic", "source": "x", "rows": [{"nt": "Matt 1:23", "ot": "Isa 7:14"}, {"nt": "b"}],
                "pairs": [["a", "b"]]}
        p = _fresh("swete") / "table.json"
        a, b = self._windows_text_mode()
        with a, b:
            Q.write_swete_json(data, p)
        raw = p.read_bytes()
        self.assertNotIn(b"\r", raw)
        self.assertEqual(raw, Q.dump_swete_json(data).encode("utf-8"))

    def test_report_writer_files_are_written_with_lf(self):
        out = _fresh("lineends_writer") / "out"
        a, b = self._windows_text_mode()
        with a, b:
            w = _writer(out, open_only=False)
            w.mark_local_only()
            w.write_text(MD9, "# nine\n\nline", "compare_chapter_md")
            w.write_json(SUMMARY_JSON, {"a": [1, 2]}, "summary_json")
            _finish(w)
        for rel, data in _tree(out).items():
            self.assertNotIn(b"\r", data, rel)


# =====================================================================================================
# '..' in a spelling; marker-named folders below --out; where local-only output may go; --out and --cache-dir
# =====================================================================================================

def _compare_with(out, *extra, cache=None, exports=None):
    """``compare`` of Psalms 9 with an explicit cache folder and exports root."""
    return _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out, "--exports-root",
                 exports or World.exports, "--pack-dir", World.pack, "--cache-dir", cache or World.cache,
                 "--quiet"] + list(extra))


class TestDotDotSpelling(unittest.TestCase):
    """``--out A/../B`` is the folder B beside A: the folder a '..' is looked up in is not a folder the output
    lies in.  No symbolic link is involved, so no message mentions one."""

    def test_a_sibling_spelt_through_an_output_folder_is_accepted(self):
        s = _fresh("dotdot")
        a = s / "A"
        self.assertEqual(_compare(a)[0], CLI.EXIT_OK)
        r = s.resolve()
        above = RP._folders_above(a / ".." / "B", r / "B")
        self.assertNotIn(r / "A", above)
        self.assertIn(r, above)
        for out, extra in ((a / ".." / "B", ()),                              # open, beside A
                           (a / ".." / "C", ("--include-local-only",)),      # local-only, beside A
                           (s / "B" / ".." / "A", ()),                        # a rerun into A spelt through B
                           (a / PS_DIR / ".." / ".." / ".." / "D", ())):      # several '..' from deep inside A
            code, _o, err = _compare(out, *extra)
            self.assertEqual(code, CLI.EXIT_OK, (out, err))
        for name in ("B", "C", "D"):
            self.assertTrue((s / name / RP.RUN_MARKER).is_file(), name)
        self.assertTrue((s / "C" / RP.LOCAL_MARKER).is_file())
        self.assertFalse((a / RP.LOCAL_MARKER).exists())
        before = _tree(a)
        # a '..' that leads back into A is still inside A
        code, _o, err = _compare(a / ".." / "A" / "x", "--include-local-only")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("never share a folder tree", err)
        self.assertNotIn("symbolic link", err)
        code, _o, err = _compare(a / ".." / "A" / "y")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("do not nest", err)
        self.assertNotIn("symbolic link", err)
        self.assertEqual(_tree(a), before)
        self.assertFalse((a / "x").exists() or (a / "y").exists())

    def test_a_relative_out_from_inside_an_output_folder(self):
        s = _fresh("dotdot_rel")
        a = s / "A"
        self.assertEqual(_compare(a)[0], CLI.EXIT_OK)
        cwd = os.getcwd()
        os.chdir(a)
        try:
            beside = _compare(os.path.join("..", "D"))
            inside = _compare("x")
        finally:
            os.chdir(cwd)
        self.assertEqual(beside[0], CLI.EXIT_OK, beside[2])
        self.assertTrue((s / "D" / RP.RUN_MARKER).is_file())
        self.assertEqual(inside[0], CLI.EXIT_USAGE, inside[2])
        self.assertIn("do not nest", inside[2])
        self.assertFalse((a / "x").exists())

    def test_a_cache_dir_spelt_through_an_output_folder(self):
        s = _fresh("dotdot_cache")
        a = s / "A"
        self.assertEqual(_compare(a)[0], CLI.EXIT_OK)
        code, _o, err = _compare_with(s / "L", "--include-local-only", cache=a / ".." / "cache")
        self.assertEqual(code, CLI.EXIT_OK, err)
        self.assertTrue((s / "cache").is_dir())
        code, _o, err = _compare_with(s / "L2", "--include-local-only", cache=a / ".." / "A" / "cache")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("--cache-dir", err)
        self.assertNotIn("symbolic link", err)
        self.assertFalse((a / "cache").exists())


class TestMarkerNamedEntriesBelow(unittest.TestCase):
    """A marker name held by a folder (or a link to one) below ``--out`` counts as it does above ``--out``:
    ``LOCAL-ONLY-OUTPUT.txt`` says local-only, a run or export marker that is not a file has an unknown mode."""

    CASES = (("sub/" + RP.LOCAL_MARKER, "holds local-only output"),
             ("sub/" + RP.RUN_MARKER, "cannot be read"),
             ("sub/versions/records/" + RP.VERSIONS_EXPORT_MARKER, "cannot be read"))

    def test_a_marker_named_folder_below_out_is_refused(self):
        s = _fresh("marker_dirs")
        for i, (rel, words) in enumerate(self.CASES):
            out = s / ("O%d" % i)
            (out / rel).mkdir(parents=True)
            before = sorted(p.relative_to(out).as_posix() for p in out.rglob("*"))
            code, _o, err = _compare(out)
            self.assertEqual(code, CLI.EXIT_USAGE, (rel, err))
            self.assertIn(words, err, rel)
            self.assertNotIn("Traceback", err)
            self.assertEqual(sorted(p.relative_to(out).as_posix() for p in out.rglob("*")), before, rel)
            code, _o, err = _compare(out / "sub" / "x")                       # the same entry above --out
            self.assertEqual(code, CLI.EXIT_USAGE, (rel, err))
        # a local run: a LOCAL-ONLY-OUTPUT.txt folder below is local-only output of the same mode
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(s / "O0", open_only=False)
        self.assertIn("do not nest", str(cm.exception))
        self.assertEqual(RP.check_mode_isolation(s / "O0", open_only=False), (s / "O0").resolve())

    def test_a_link_named_like_a_marker_below_out_is_refused(self):
        if not _can_symlink():
            self.skipTest("no symbolic links here")
        s = _fresh("marker_dir_links")
        (s / "plain").mkdir()
        out = s / "O"
        (out / "sub").mkdir(parents=True)
        os.symlink(s / "plain", out / "sub" / RP.LOCAL_MARKER)
        code, _o, err = _compare(out)                                         # an open --out holds no link at all
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("is a symbolic link", err)
        self.assertEqual(list((s / "plain").iterdir()), [])
        with self.assertRaises(RP.OutputRefused) as cm:                       # the lenient check: the marker's name
            RP.check_mode_isolation(out, open_only=True)
        self.assertIn("holds local-only output", str(cm.exception))
        os.unlink(out / "sub" / RP.LOCAL_MARKER)
        os.symlink(s / "missing", out / "sub" / RP.LOCAL_MARKER)              # dangling: leads nowhere, as above
        self.assertEqual(RP.check_mode_isolation(out, open_only=True), out.resolve())
        self.assertEqual(_compare(out)[0], CLI.EXIT_USAGE)


class TestWhereLocalOutputMayGo(unittest.TestCase):
    """``--include-local-only`` output (and a local run's cache) never goes into a git work tree -- another
    checkout of the repository, say -- or into the exports root, where it could be committed."""

    def test_local_output_inside_a_git_work_tree_is_refused(self):
        s = _fresh("work_trees")
        if RP.git_work_tree(s) is not None:
            self.skipTest("the temporary folder lies inside a git work tree")
        clone = _work_tree(s / "clone")                                       # a checkout: a .git folder
        linked = s / "linked"
        linked.mkdir()
        (linked / ".git").write_text("gitdir: /elsewhere/worktrees/linked\n", encoding="utf-8")  # a linked one
        for tree in (clone, linked):
            out = tree / "zz-local"
            self.assertEqual(RP.git_work_tree(out / "deep"), tree.resolve())
            code, _o, err = _compare(out, "--include-local-only")
            self.assertEqual(code, CLI.EXIT_USAGE, (tree, err))
            self.assertIn("git work tree", err)
            self.assertIn("ignored folders included", err)
            self.assertFalse(out.exists(), tree)
            with self.assertRaises(RP.OutputRefused):
                RP.check_output_dir(tree, open_only=False)                    # the work tree itself
            code, _o, err = _compare(tree / "zz-open")                        # open output may be committed
            self.assertEqual(code, CLI.EXIT_OK, (tree, err))
        code, _o, err = _compare_with(s / "local-out", "--include-local-only", cache=clone / "cache")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("--cache-dir", err)
        self.assertIn("git work tree", err)
        self.assertFalse((clone / "cache").exists())
        self.assertIsNone(RP.git_work_tree(s / "local-out"))
        self.assertEqual(RP.check_output_dir(s / "local-out", open_only=False), (s / "local-out").resolve())

    def test_local_output_inside_the_exports_root_is_refused(self):
        s = _fresh("exports_inside")
        exports = s / "exports"
        shutil.copytree(World.exports, exports)
        before = _tree(exports)
        code, _o, err = _compare_with(exports / "zz-local", "--include-local-only", exports=exports)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("outside the exports root", err)
        self.assertEqual(_tree(exports), before)
        code, _o, err = _compare_with(exports / "zz-open", exports=exports)    # open output: as before
        self.assertEqual(code, CLI.EXIT_OK, err)
        # with no exports root given, the default one (CTS_TRILINGUAL_EXPORTS_ROOT) counts
        with mock.patch.dict(os.environ, {"CTS_TRILINGUAL_EXPORTS_ROOT": str(exports)}):
            with self.assertRaises(RP.OutputRefused):
                RP.check_output_dir(exports / "x", open_only=False)
            self.assertEqual(RP.check_output_dir(s / "beside", open_only=False), (s / "beside").resolve())

    def test_only_a_git_entry_git_would_use_counts(self):
        s = _fresh("git_entries")
        if RP.git_work_tree(s) is not None:
            self.skipTest("the temporary folder lies inside a git work tree")
        empty = s / "empty"
        (empty / ".git").mkdir(parents=True)                                 # an empty .git folder: no repository
        self.assertIsNone(RP.git_work_tree(empty / "x"))
        (empty / ".git" / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        self.assertEqual(RP.git_work_tree(empty / "x"), empty.resolve())
        stray = s / "stray"
        stray.mkdir()
        (stray / ".git").write_text("", encoding="utf-8")                    # a stray .git file without 'gitdir:'
        self.assertIsNone(RP.git_work_tree(stray / "x"))
        self.assertEqual(RP.check_output_dir(stray / "x", open_only=False), (stray / "x").resolve())
        (stray / ".git").write_text("gitdir: ../elsewhere/.git/worktrees/stray\n", encoding="utf-8")
        self.assertEqual(RP.git_work_tree(stray / "x"), stray.resolve())
        with self.assertRaises(RP.OutputRefused):
            RP.check_output_dir(stray / "x", open_only=False)
        if hasattr(os, "mkfifo"):                                             # never opened: no hang
            fifo = s / "fifo"
            fifo.mkdir()
            os.mkfifo(fifo / ".git")
            self.assertIsNone(RP.git_work_tree(fifo / "x"))
        locked = s / "locked"
        (locked / ".git").mkdir(parents=True)
        locked = locked.resolve()
        real_stat = os.stat

        def denied(p, *a, **kw):
            """``os.stat`` of a ``.git`` entry that cannot be examined (simulated)."""
            if os.fspath(p) == os.fspath(locked / ".git"):
                raise PermissionError(13, "denied", os.fspath(p))
            return real_stat(p, *a, **kw)
        with mock.patch.object(os, "stat", denied):                          # fail closed: it counts
            self.assertEqual(RP.git_work_tree(locked / "x"), locked)


class TestOutAndCacheDir(unittest.TestCase):
    """``--out`` equal to ``--cache-dir``, or inside it, is refused on the first run (the cache folder does not
    exist yet) as on every later one."""

    def test_out_equal_to_cache_dir_is_refused_on_the_first_run(self):
        s = _fresh("out_is_cache")
        for extra in ((), ("--include-local-only",)):
            same = s / ("same-local" if extra else "same")
            code, _o, err = _compare_with(same, *extra, cache=same)
            self.assertEqual(code, CLI.EXIT_USAGE, (extra, err))
            self.assertIn("is an input folder of this run", err)
            self.assertFalse(same.exists(), extra)                           # nothing written: no cache either
        inside = s / "cache"
        code, _o, err = _compare_with(inside / "out", cache=inside)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("inside an input folder", err)
        self.assertFalse(inside.exists())
        # a later run (the cache folder exists): the same answer
        self.assertEqual(_compare_with(s / "first", cache=s / "c2")[0], CLI.EXIT_OK)
        self.assertTrue((s / "c2").is_dir())
        code, _o, err = _compare_with(s / "c2", cache=s / "c2")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("is an input folder of this run", err)


class TestOwnMarkers(unittest.TestCase):
    """A folder's own markers count for ``--out`` and ``--cache-dir`` alike: a local run's cache never goes into an
    open output folder (and the reverse), an open run never into a local-only versions export, and a run never
    into a folder that is a versions export of its own or whose own records marker is not a file."""

    def test_a_local_runs_cache_dir_is_never_an_open_output_folder(self):
        s = _fresh("own_cache")
        o = s / "O"
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)
        before = _tree(o)
        for strict in (True, False):                                          # the library checks
            with self.assertRaises(RP.OutputRefused, msg=strict):
                RP.check_mode_isolation(o, open_only=False, strict=strict)
        with self.assertRaises(RP.OutputRefused) as cm:                       # --cache-dir / versions fetch
            RP.check_output_dir(o, open_only=False)
        self.assertIn("holds open output (%s)" % RP.RUN_MARKER, str(cm.exception))
        code, _o, err = _compare_with(s / "L", "--include-local-only", cache=o)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("--cache-dir", err)
        self.assertIn("holds open output", err)
        self.assertEqual(_tree(o), before)                                    # no cache file added
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)                         # O itself is untouched and usable
        # the reverse: an open run's cache in local-only output
        loc = s / "Loc"
        self.assertEqual(_compare(loc, "--include-local-only")[0], CLI.EXIT_OK)
        before = _tree(loc)
        code, _o, err = _compare_with(s / "O2", cache=loc)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("--cache-dir", err)
        self.assertEqual(_tree(loc), before)
        # the same mode: a local run's cache in another local-only folder is fine, and that folder stays usable
        code, _o, err = _compare_with(s / "L3", "--include-local-only", cache=loc)
        self.assertEqual(code, CLI.EXIT_OK, err)
        self.assertEqual(_compare(loc, "--include-local-only")[0], CLI.EXIT_OK)

    def test_an_open_run_into_a_versions_export_is_refused(self):
        from studio.trilingual.versions import registry as R
        s = _fresh("own_export")
        g = s / "local-export"
        R.write_records([], g, open_only=False)                               # a local-only export, at the top
        before = _tree(g)
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(g)
        self.assertIn("holds local-only output (%s)" % RP.VERSIONS_EXPORT_MARKER, str(cm.exception))
        code, _o, err = _compare(g)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertEqual(_tree(g), before)
        self.assertFalse((g / RP.RUN_MARKER).exists())
        # an export of the same mode is another writer's folder: a run refuses it, the registry may write it again
        h = s / "open-export"
        R.write_records([], h)
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(h)
        self.assertIn("is a versions export folder", str(cm.exception))
        self.assertEqual(RP.check_mode_isolation(h, open_only=True), h.resolve())   # what write_records calls
        self.assertEqual(RP.check_output_dir(h), h.resolve())                 # an open cache folder may be it
        with self.assertRaises(RP.OutputRefused):
            RP.check_output_dir(h, open_only=False)                           # a local run's cache may not
        R.write_records([], h)                                                 # the registry's own rerun

    def test_the_folders_own_records_marker_must_be_a_file(self):
        s = _fresh("own_records")
        marker = Path(RP.VERSION_RECORDS_DIR) / RP.VERSIONS_EXPORT_MARKER
        d = s / "D"
        (d / marker).mkdir(parents=True)                                     # a folder of the marker's name
        code, _o, err = _compare(d)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("is a folder, not a file", err)
        self.assertNotIn("Traceback", err)
        self.assertEqual(sorted(p.relative_to(d).as_posix() for p in d.rglob("*")),
                         ["versions", "versions/records", marker.as_posix()])
        for open_only in (True, False):
            with self.assertRaises(RP.OutputRefused):
                _writer(d, open_only=open_only, claims=("versions-records",))
        if hasattr(os, "mkfifo"):                                             # never opened: no hang
            f = s / "F"
            (f / RP.VERSION_RECORDS_DIR).mkdir(parents=True)
            os.mkfifo(f / marker)
            with self.assertRaises(RP.OutputRefused) as cm:
                _writer(f, claims=("versions-records",))
            self.assertIn("special file", str(cm.exception))
        if _can_symlink():                                                    # never written through
            e = s / "E"
            (e / RP.VERSION_RECORDS_DIR).mkdir(parents=True)
            kept = s / "kept-export-marker.json"
            kept.write_text(json.dumps({"mode": RP.MODE_OPEN}), encoding="utf-8")
            os.symlink(kept, e / marker)
            with self.assertRaises(RP.OutputRefused) as cm:
                _writer(e, claims=("versions-records",))
            self.assertIn("symbolic link", str(cm.exception))

    def test_the_own_records_marker_states_the_mode_of_a_folder_without_a_run_marker(self):
        from studio.trilingual.versions import registry as R
        s = _fresh("own_records_mode")
        c = s / "C"
        R.write_records([], c / RP.VERSION_RECORDS_DIR, open_only=False)    # local-only records, no run marker
        with self.assertRaises(RP.OutputRefused) as cm:                       # an open run's cache may not be C
            RP.check_output_dir(c)
        self.assertIn("holds local-only output (%s/%s)" % (RP.VERSION_RECORDS_DIR, RP.VERSIONS_EXPORT_MARKER),
                      str(cm.exception))
        before = _tree(c)
        code, _o, err = _compare_with(s / "O", cache=c)
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertEqual(_tree(c), before)
        self.assertEqual(RP.check_output_dir(c, open_only=False), c.resolve())   # a local cache may
        # with a run marker, the run marker states the folder's mode; the registry reads the records' own marker
        # when it writes records (test_trilingual_cli.TestVersionRecordsExport.test_registry_isolation_is_applied)

    def test_a_cache_dir_refusal_names_the_folder_it_refused(self):
        # cli.py builds the --out writer before it checks --cache-dir: the message speaks of the refused folder only
        s = _fresh("cache_message")
        clone = _work_tree(s / "clone")
        code, _o, err = _compare_with(s / "local-out", "--include-local-only", cache=clone / "cache")
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("(nothing was written there)", err)
        self.assertNotIn("(nothing was written)", err)
        self.assertIn("ignored folders included", err)
        self.assertIn("a folder outside your home folder", err)
        self.assertNotIn("unless it is ignored", err)                         # the rule refuses ignored folders too
        self.assertNotIn("could be committed", err)
        self.assertFalse((clone / "cache").exists())
        self.assertFalse((s / "local-out").exists())                         # nothing written: not even its marker
        with self.assertRaises(RP.OutputRefused) as cm:                       # also the versions fetch cache
            RP.check_output_dir(clone / "crosswire", open_only=False)
        self.assertIn("the downloads of `versions fetch`", str(cm.exception))


class TestCaseRulesBelowOut(unittest.TestCase):
    """A case variant of a marker name counts below ``--out`` as above it where the volume ignores case; the probe
    of a case-insensitive volume does not depend on file numbers."""

    @staticmethod
    def _folding_marker_mode():
        """``_marker_mode`` as on a volume that ignores case: a name is found under any case (simulated)."""
        orig = RP._marker_mode

        def fake(p):
            p = Path(p)
            found = orig(p)
            if found is None and p.parent.is_dir():
                for n in os.listdir(p.parent):
                    if n.casefold() == p.name.casefold():
                        return RP.MODE_LOCAL if p.name == RP.LOCAL_MARKER else orig(p.parent / n)
            return found
        return mock.patch.object(RP, "_marker_mode", fake)

    def test_a_case_variant_below_out_counts_where_case_is_ignored(self):
        s = _fresh("ci_below")
        (s / "up").mkdir()
        (s / "up" / RP.LOCAL_MARKER.lower()).write_text("x", encoding="utf-8")
        (s / "down" / "sub").mkdir(parents=True)
        (s / "down" / "sub" / RP.LOCAL_MARKER.lower()).write_text("x", encoding="utf-8")
        if _case_insensitive_here():                                          # a real volume that ignores case
            for out in (s / "up" / "sub", s / "down"):
                with self.assertRaises(RP.OutputRefused, msg=out):
                    RP.check_mode_isolation(out, open_only=True)
        else:                                                                 # Linux: another file, both ways
            self.assertEqual(RP.check_mode_isolation(s / "up" / "sub"), (s / "up" / "sub").resolve())
            self.assertEqual(RP.check_mode_isolation(s / "down"), (s / "down").resolve())
        with self._folding_marker_mode():                                     # simulated: refused both ways
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(s / "up" / "sub", open_only=True)
            self.assertIn("lies inside", str(cm.exception))
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(s / "down", open_only=True)
            self.assertIn("below it", str(cm.exception))
            self.assertIn("holds local-only output", str(cm.exception))

    def test_the_probe_does_not_rely_on_file_numbers(self):
        s = _fresh("ci_ino")
        (s / "Probe").mkdir()
        real_lstat = os.lstat
        other = str(s / "pROBE")

        def own_numbers(p, *a, **kw):
            """``lstat`` of a volume that ignores case and gives each spelling its own inode number (simulated)."""
            if os.fspath(p) == other:
                st = real_lstat(s / "Probe")
                return os.stat_result((st.st_mode, st.st_ino + 1) + tuple(st)[2:])
            return real_lstat(p, *a, **kw)
        with mock.patch.object(os, "lstat", own_numbers):
            self.assertTrue(RP._case_insensitive_fs(s / "Probe" / "x"))
        self.assertEqual(RP._case_insensitive_fs(s / "Probe" / "x"), _case_insensitive_here())
        if not _case_insensitive_here():                                      # two real entries: case matters
            (s / "pROBE").mkdir()
            self.assertFalse(RP._case_insensitive_fs(s / "Probe" / "x"))

    @staticmethod
    def _ntfs_like(base: Path):
        """``os.path.lexists`` / ``exists`` / ``os.lstat`` / ``os.stat`` as on NTFS for names below ``base``
        (simulated): a name is found under any spelling whose characters upper-case one by one to the same
        characters, the way NTFS's upper-case table compares them -- 'ß' upper-cases to itself, so 'WEISS' is not
        a spelling of 'Weiß' there."""
        base = base.resolve()

        def up(n):
            return "".join(c.upper() if len(c.upper()) == 1 else c for c in n)

        def stored(p):
            p = os.path.abspath(os.fspath(p))
            if not p.startswith(str(base)):
                return p
            cur = str(base)
            for part in Path(p).relative_to(base).parts:
                try:
                    hit = [n for n in os.listdir(cur) if up(n) == up(part)]
                except OSError:
                    return None
                if not hit:
                    return None
                cur = os.path.join(cur, hit[0])
            return cur
        real = {"lexists": os.path.lexists, "exists": os.path.exists, "lstat": os.lstat, "stat": os.stat}

        def lexists(p):
            r = stored(p)
            return r is not None and real["lexists"](r)

        def exists(p):
            r = stored(p)
            return r is not None and real["exists"](r)

        def lstat(p, *a, **kw):
            r = stored(p)
            if r is None:
                raise FileNotFoundError(2, "not found", os.fspath(p))
            return real["lstat"](r)

        def stat_(p, *a, **kw):
            r = stored(p)
            if r is None:
                raise FileNotFoundError(2, "not found", os.fspath(p))
            return real["stat"](r, *a, **kw)
        from contextlib import ExitStack
        stack = ExitStack()
        for target, fake in (("os.path.lexists", lexists), ("os.path.exists", exists), ("os.lstat", lstat),
                             ("os.stat", stat_)):
            stack.enter_context(mock.patch(target, fake))
        return stack

    def test_the_probe_swaps_ascii_letters_only(self):
        s = _fresh("ci_sharp_s")
        weiss = s / "a" / "Weiß"                                              # 'ß'.swapcase() is 'SS'
        weiss.mkdir(parents=True)
        greek = s / "Βίβλος" / "Ψαλμοί"                                       # no ASCII letter: the parent decides
        greek.mkdir(parents=True)
        self.assertEqual(RP._case_insensitive_fs(weiss / "Same"), _case_insensitive_here())
        with self._ntfs_like(s.parent):                                       # the sandbox: s's own name included
            self.assertTrue(RP._case_insensitive_fs(weiss / "Same"))
            self.assertTrue(RP._PathProbe(weiss / "Same").same(weiss / "same"))
            self.assertTrue(RP._case_insensitive_fs(greek / "x"))
        if not _case_insensitive_here():
            self.assertFalse(RP._PathProbe(weiss / "Same").same(weiss / "same"))

    def test_the_folders_own_records_in_another_case_are_its_own(self):
        from studio.trilingual.versions import registry as R
        s = _fresh("ci_records")
        vi = s / "vi"
        R.write_records([], vi / "Versions" / "records")                    # 'Versions' as created before the run
        if _case_insensitive_here():                                          # one folder: the run's own records
            self.assertEqual(RP.check_mode_isolation(vi, strict=True), vi.resolve())
        else:                                                                 # case matters: another folder
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(vi, strict=True)
            self.assertIn("do not nest", str(cm.exception))
        # simulated: a volume that ignores case and keeps the case as typed in real paths (macOS, ciopfs)
        with mock.patch.object(RP, "_case_insensitive_fs", return_value=True):
            for strict in (True, False):
                self.assertEqual(RP.check_mode_isolation(vi, strict=strict), vi.resolve())
            (vi / "Elsewhere" / "records").mkdir(parents=True)                # any other export still nests
            R.write_records([], vi / "Elsewhere" / "records")
            with self.assertRaises(RP.OutputRefused):
                RP.check_mode_isolation(vi, strict=True)

    def test_out_and_cache_dir_that_differ_in_case_only(self):
        s = _fresh("ci_same")
        if _case_insensitive_here():                                          # one folder: refused
            code, _o, err = _compare_with(s / "Same", cache=s / "same")
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("is an input folder of this run", err)
            self.assertFalse((s / "same").exists())
        with mock.patch.object(RP, "_case_insensitive_fs", return_value=True):   # simulated on any volume
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_output_dir(s / "Same2", inputs=[s / "same2"])
            self.assertIn("is an input folder of this run", str(cm.exception))

    def test_names_are_compared_fully_case_folded(self):
        # documented: where the volume ignores case, 'Weiß' and 'Weiss' count as one folder (str.casefold), also
        # on NTFS, which keeps them apart -- a refusal too many, never one too few (simulated on any volume)
        s = _fresh("ci_fold")
        (s / "Weiß").mkdir()
        (s / "Weiss").mkdir(exist_ok=True)                                    # one folder already where ß folds to ss
        with mock.patch.object(RP, "_case_insensitive_fs", return_value=True):
            self.assertTrue(RP._PathProbe(s / "Weiß" / "out").same(s / "Weiss" / "out"))
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_output_dir(s / "Weiß" / "out", inputs=[s / "Weiss" / "out"])
            self.assertIn("is an input folder of this run", str(cm.exception))


# =====================================================================================================
# local-only material without an output-folder marker: a local run's caches, copied version records
# =====================================================================================================

#: A synthetic word that marks every Greek lemma of the NC pack below (never a real text).
NC_MARK = "zzsyntheticncmark"


def _nc_pack(root: Path) -> Path:
    """The synthetic pack with its Greek streams labelled ``CC BY-NC 4.0`` and every Greek lemma carrying
    ``NC_MARK``, so that whatever a local run derives from it can be found."""
    posts = {1: [fx.anchor(PS, 9, v) for v in range(1, 11)], 2: [fx.anchor(PS, 9, v) for v in range(5, 16)],
             3: [fx.anchor(PS, 9, v) for v in range(12, 21)]}

    def lemmas(code, marked):
        rows = fx.synthetic_lemmas(code)
        if marked:
            for r in rows:
                r[2] = "%s-%s" % (r[2], NC_MARK)
                r[6] = "%s %s" % (r[6], NC_MARK)
        return rows
    fx.write_pack(root, {lang: (lemmas(code, lang == "greek"), posts) for lang, code in fx.PACK_CODES.items()})
    for name in ("saints-concordance-grc.json.gz", "saints-concordance-grc-lex.json.gz"):
        p = root / name
        d = json.loads(gzip.decompress(p.read_bytes()))
        d["licence"] = "CC BY-NC 4.0"
        fx.write_gz_json(p, d)
    return root


def _holding_mark(folder: Path) -> list:
    """Files under ``folder`` whose (decompressed) bytes hold ``NC_MARK``."""
    found = []
    for p in sorted(folder.rglob("*")) if folder.exists() else ():
        if p.is_file():
            b = p.read_bytes()
            b = gzip.decompress(b) if p.name.endswith(".gz") else b
            if NC_MARK.encode() in b:
                found.append(p.relative_to(folder).as_posix())
    return found


def _bridge_cache(path: Path, rights) -> Path:
    """A bridge cache file as ``bridge.Bridge.save`` writes it, reduced to the header the checks read."""
    source = {"pack_manifest_sha256": "0" * 64, "algorithm_version": 2}
    if rights is not None:
        source["pack_rights"] = rights
    return fx.write_gz_json(path, {"schema": "saints-trilingual-bridge/v1", "version": 2, "label": "statistical",
                                   "params": {}, "source": source, "stats": {}, "links": {}})


class TestLocalMaterialWithoutAMarker(unittest.TestCase):
    """A folder a local run used as its ``--cache-dir`` (and version records copied out of a local-only export
    without their marker) never ends up in an open output folder tree, in either order; one cache folder still
    serves open and local runs alike."""

    @classmethod
    def setUpClass(cls):
        cls.base = _fresh("unmarked")
        cls.nc = _nc_pack(cls.base / "nc_pack")

    def _local(self, out, cache):
        return _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out, "--exports-root", World.exports,
                     "--pack-dir", self.nc, "--cache-dir", cache, "--quiet", "--include-local-only"])

    def test_a_local_runs_cache_folder_never_becomes_open_output(self):
        s = _fresh("nc_cache")
        c = s / "C"
        code, _o, err = self._local(s / "L", c)                               # A1: the local run's cache folder
        self.assertEqual(code, CLI.EXIT_OK, err)
        self.assertIn("lemmatizer-local.json.gz", _holding_mark(c))           # (the cache holds NC-derived data)
        before = _tree(c)
        code, _o, err = _compare_with(c, cache=s / "oc")                      # A2: an open --out that is that folder
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("a local run's cache", err)
        self.assertEqual(_tree(c), before)
        code, _o, err = _compare_with(c / "sub", cache=s / "oc")              # an open --out inside it
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("lies inside", err)
        self.assertFalse((c / "sub").exists())
        p = s / "P"
        code, _o, err = self._local(s / "L2", p / "cache")                    # B1: a cache folder inside P
        self.assertEqual(code, CLI.EXIT_OK, err)
        before = _tree(p)
        code, _o, err = _compare_with(p, cache=s / "oc")                      # B2: an open --out holding it
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("below it", err)
        self.assertEqual(_tree(p), before)
        self.assertFalse((p / RP.RUN_MARKER).exists())
        # the documented recipe: one cache folder beside the open and the local output folder, both orders
        work = s / "work"
        for argv in ((work / "out-open",), (work / "out-local", "local"), (work / "out-open",)):
            code, _o, err = (self._local(argv[0], work / "cache") if len(argv) > 1
                             else _compare_with(argv[0], cache=work / "cache"))
            self.assertEqual(code, CLI.EXIT_OK, (argv, err))
        self.assertEqual(_holding_mark(work / "out-open"), [])
        self.assertIn("lemmatizer-local.json.gz", _holding_mark(work / "cache"))
        # an open run's own cache inside its open output folder: open caches, accepted on every rerun
        x = s / "X"
        for _ in range(2):
            code, _o, err = _compare_with(x, cache=x / "cache")
            self.assertEqual(code, CLI.EXIT_OK, err)
        self.assertEqual(RP._bridge_cache_mode(x / "cache" / RP.BRIDGE_CACHE_NAME), RP.MODE_OPEN)

    def test_a_bridge_cache_states_its_mode_by_its_pack_rights(self):
        s = _fresh("bridge_modes")
        cases = {"open": {"greek": {"distribution": "open", "used": True}},
                 "local": {"greek": {"distribution": "local_only", "used": True},
                           "hebrew": {"distribution": "open", "used": True}},
                 "unknown": None}
        for name, rights in cases.items():
            folder = s / name
            _bridge_cache(folder / "cache" / RP.BRIDGE_CACHE_NAME, rights)
            self.assertEqual(RP.check_output_dir(folder / "cache"), (folder / "cache").resolve())   # a --cache-dir
            self.assertEqual(RP.check_mode_isolation(folder, open_only=True), folder.resolve())   # lenient
            if name == "open":
                self.assertEqual(RP.check_mode_isolation(folder, open_only=True, strict=True), folder.resolve())
                continue
            with self.assertRaises(RP.OutputRefused) as cm:                   # an open run's --out
                RP.check_mode_isolation(folder, open_only=True, strict=True)
            self.assertIn("a local run's cache" if name == "local" else "a cache whose mode cannot be read",
                          str(cm.exception))
            self.assertEqual(RP.check_mode_isolation(folder, open_only=False, strict=True), folder.resolve())
        damaged = s / "damaged" / RP.BRIDGE_CACHE_NAME
        damaged.parent.mkdir()
        damaged.write_bytes(b"\x1f\x8b not gzip")
        self.assertEqual(RP._cache_mode(damaged.parent), ("", RP.BRIDGE_CACHE_NAME))

    def test_the_cache_marker_records_the_modes_that_wrote_there(self):
        s = _fresh("cache_marker")
        c = s / "cache"
        p = RP.mark_cache_dir(c, open_only=True)
        self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["modes"], [RP.MODE_OPEN])
        self.assertEqual(RP.check_mode_isolation(s, open_only=True, strict=True), s.resolve())
        written = p.read_bytes()
        self.assertEqual(RP.mark_cache_dir(c, open_only=True), p)
        self.assertEqual(p.read_bytes(), written)
        self.assertNotIn(b"\r", written)
        RP.mark_cache_dir(c, open_only=False)                                 # a local run joins: both modes
        self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["modes"], [RP.MODE_LOCAL, RP.MODE_OPEN])
        for out, how in ((c, "which holds a local run's cache"), (s, "below it"), (c / "sub", "lies inside")):
            with self.assertRaises(RP.OutputRefused, msg=out) as cm:
                RP.check_mode_isolation(out, open_only=True, strict=True)
            self.assertIn(how, str(cm.exception))
            self.assertIn(RP.CACHE_MARKER, str(cm.exception))
        for open_only in (True, False):                                       # still a cache folder of both modes
            self.assertEqual(RP.check_output_dir(c, open_only=open_only), c.resolve())
        p.write_text("{", encoding="utf-8")                                   # unreadable: mode unknown
        with self.assertRaises(RP.OutputRefused) as cm:
            RP.check_mode_isolation(c, open_only=True, strict=True)
        self.assertIn("a cache whose mode cannot be read", str(cm.exception))
        RP.mark_cache_dir(c, open_only=True)
        self.assertIn(RP.MODE_LOCAL, json.loads(p.read_text(encoding="utf-8"))["modes"])   # assumes the worst
        d = s / "odd"
        (d / RP.CACHE_MARKER).mkdir(parents=True)                             # not a file: never written over
        with self.assertRaises(RP.OutputRefused) as cm:
            RP.mark_cache_dir(d, open_only=True)
        self.assertIn("is a folder, not a file", str(cm.exception))
        with self.assertRaises(RP.OutputRefused):
            RP.check_mode_isolation(d, open_only=True, strict=True)

    def test_version_records_copied_without_their_marker(self):
        from studio.trilingual.versions import registry as R
        s = _fresh("copied_records")
        g, h = s / "local-export", s / "open-export"
        R.write_records([], g, open_only=False)                               # versions-index.json: open_only false
        R.write_records([], h)
        record = {"id": "zz-synthetic-record", "title": "synthetic", "licence": "zzsynthetic", "tier": 5,
                  "distribution": "local_only", "kind": "sword", "verses": []}

        def copy_visible(src, dst, extra=None):
            """``cp src/*.json dst/``: the shell glob leaves the dot-file marker behind."""
            dst.mkdir(parents=True)
            for f in src.glob("*.json"):
                if not f.name.startswith("."):
                    shutil.copyfile(f, dst / f.name)
            if extra is not None:
                (dst / "zz-synthetic-record.json").write_text(json.dumps(extra, indent=1), encoding="utf-8")
        v = s / "v2b"
        copy_visible(g, v)
        p = s / "P2b"
        copy_visible(g, p / "rec")
        only = s / "records-only"
        only.mkdir()
        (only / "zz-synthetic-record.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
        for out, how in ((v, "versions-index.json"), (p, "below it"), (p / "rec" / "sub", "lies inside"),
                         (only, "zz-synthetic-record.json")):
            top = out if out.exists() else out.parent
            before = _tree(top)
            code, _o, err = _compare(out)
            self.assertEqual(code, CLI.EXIT_USAGE, (out, err))
            self.assertIn("says it holds local-only material", err)
            self.assertIn(how, err)
            self.assertEqual(_tree(top), before, out)
        # open records copied the same way, and an open record, are open material
        o = s / "open-copy"
        copy_visible(h, o, extra=dict(record, distribution="open", tier=1))
        code, _o, err = _compare(o)
        self.assertEqual(code, CLI.EXIT_OK, err)
        # a local run may write into a folder holding local-only material
        self.assertEqual(_compare(v, "--include-local-only")[0], CLI.EXIT_OK)

    def _refused(self, out, *how, top=None):
        """An open ``compare`` into ``out`` exits 2 naming each of ``how``, and nothing under ``top`` changes."""
        top = top or (out if out.exists() else out.parent)
        before = _tree(top)
        code, _o, err = _compare(out)
        self.assertEqual(code, CLI.EXIT_USAGE, (out, err))
        for h in how:
            self.assertIn(h, err, out)
        self.assertEqual(_tree(top), before, out)
        return err

    def test_every_download_of_versions_fetch(self):
        # at and below an open --out a download of `versions fetch` is known by the fetch's layout (each module ZIP name
        # and its .part, english/<book>/<file>, the .part of a pinned file in its book folder) and by its bytes under
        # any name; above it (and in a folder a link leads into) by its bytes only: a name alone there is no provenance
        # (a home folder named like a book, a Peshitta.zip in /tmp).  Synthetic bytes stand for the pinned downloads
        # where bytes count (``_pinned_as``)
        import zipfile
        from studio.trilingual import english as E
        from studio.trilingual.versions import sword as S
        t = RP._fetch_tables()
        self.assertEqual(set(t["modules"]), {k.casefold() for k in S.KNOWN_ZIP_SHA256})
        pinned = [rec["path"] for kinds in E.pinned_sources()["books"].values() for rec in kinds.values()]
        self.assertGreater(len(pinned), 100)
        self.assertEqual(t["unsized"], [])                                    # every download pinned by its size
        known = sorted(path for entries in t["by_size"].values() for _algo, _digest, path in entries)
        members = ["modules/texts/ztext/%s/%s of %s.zip" % (m, f, RP._CANONICAL_MODULE[m])
                   for m, f, _size, _sha in RP._MODULE_FILES]
        self.assertEqual(len(members), 6)                                     # a module's text files, by their bytes
        self.assertEqual(known, sorted(["english/" + rel for rel in pinned] + ["Peshitta.zip", "Vulgate_HebPs.zip"]
                                       + members))
        s = _fresh("fetch_cache")
        names = ["%s.zip" % m for m in ("Vulgate_HebPs", "Peshitta")]
        names += [n + ".part" for n in names]
        self.assertEqual({n.casefold() for n in names}, set(t["zips"]))
        rels = names + ["english/" + rel for rel in pinned] + ["english/" + rel + ".part" for rel in pinned[:4]]
        lib = s / "lib"
        for i, rel in enumerate(rels):                                         # by name and place, every path
            f = lib / ("f%03d" % i)
            (f / rel).parent.mkdir(parents=True, exist_ok=True)
            (f / rel).write_bytes(b"zzsynthetic download")
            with self.assertRaises(RP.OutputRefused, msg=rel) as cm:           # --out is the folder
                RP.check_mode_isolation(f, open_only=True, strict=True)
            self.assertIn("which holds %s, a download of `versions fetch` by its name and place" % (f / rel).resolve(),
                          str(cm.exception))
            g = lib / ("g%03d" % i)                                             # below --out
            (g / "old" / rel).parent.mkdir(parents=True, exist_ok=True)
            (g / "old" / rel).write_bytes(b"zzsynthetic download")
            with self.assertRaises(RP.OutputRefused, msg=rel) as cm:
                RP.check_mode_isolation(g, open_only=True, strict=True)
            self.assertIn("below it", str(cm.exception), rel)
            for out in (f / "sub", f.joinpath(*rel.split("/")[:-1], "x")):     # above --out a name is no provenance
                self.assertEqual(RP.check_mode_isolation(out, open_only=True, strict=True), out.resolve(), (rel, out))
            for open_only in (True, False):                                   # still a cache folder of either mode
                self.assertEqual(RP.check_output_dir(f, open_only=open_only), f.resolve())
            shutil.rmtree(f)
            shutil.rmtree(g)
        # by its bytes
        zb, eb = b"zzsynthetic module zip download\n" * 3, b"zzsynthetic saints english download\n" * 2
        with _pinned_as((zb, "Vulgate_HebPs.zip"), (eb, "english/joel/Joel.txt")):
            # above --out: a file directly in a folder above (any name), or in the fetch's layouts there
            for i, (rel, data, pin) in enumerate((("Vulgate_HebPs.zip", zb, "Vulgate_HebPs.zip"),
                                                  ("psalter.bin", zb, "Vulgate_HebPs.zip"),
                                                  ("my-notes.txt", eb, "english/joel/Joel.txt"),
                                                  ("joel/verses.json", eb, "english/joel/Joel.txt"),
                                                  ("English/Joel/Joel.txt", eb, "english/joel/Joel.txt"))):
                a = s / ("above%d" % i)
                (a / rel).parent.mkdir(parents=True)
                (a / rel).write_bytes(data)
                for out in (a / "out", a / "x" / "out"):
                    with self.assertRaises(RP.OutputRefused, msg=(rel, out)) as cm:
                        RP.check_mode_isolation(out, open_only=True, strict=True)
                    msg = str(cm.exception)
                    self.assertIn("lies inside %s, which holds %s, a copy of the `versions fetch` download %s (its size "
                                  "and digest match the pinned table)" % (a.resolve(), (a / rel).resolve(), pin), msg)
                    self.assertIn("keep %s in a sub-folder of its own (%s, say), not directly in %s, in %s%s<book>%s "
                                  "or in %s%s<book>%s, or use a folder outside %s for the open output"
                                  % ((a / rel).name, a.resolve() / "inputs", a.resolve(), a.resolve(), os.sep, os.sep,
                                     a.resolve() / "english", os.sep, os.sep, a.resolve()), msg)
                if i == 1:                                                     # the command line, the same
                    before = _tree(a)
                    code, _o, err = _compare(a / "out")
                    self.assertEqual(code, CLI.EXIT_USAGE, err)
                    self.assertIn("a copy of the `versions fetch` download Vulgate_HebPs.zip", err)
                    self.assertEqual(_tree(a), before)
            # a folder above holding a file it cannot read is passed over (a shared folder holds other users' files)
            u = s / "above-unreadable"
            u.mkdir()
            (u / "x.bin").write_bytes(b"z" * len(eb))
            with self._unreadable(u / "x.bin"):
                self.assertEqual(RP.check_mode_isolation(u / "out", open_only=True, strict=True), (u / "out").resolve())
            # the same names with other bytes, above --out: accepted (mktemp -d in /tmp beside a Peshitta.zip; a home
            # folder named like a book holding a verses.json of its own; the english-json layout)
            n = s / "names-only"
            for rel in ("Vulgate_HebPs.zip", "Peshitta.zip", "Peshitta.zip.part", "joel/Joel.txt", "mark/verses.json",
                        "english/joel/Joel.txt", "english/joel/verses.json.part", "english-json/mark/verses.json"):
                (n / rel).parent.mkdir(parents=True, exist_ok=True)
                (n / rel).write_bytes(b'{"zz": "synthetic, not a download"}')
            for out in (n / "tmp.zz1234" / "out", n / "mark" / "projects" / "out", n / "joel" / "out"):
                self.assertEqual(_compare(out)[0], CLI.EXIT_OK, out)
            # below --out: by its bytes under any name, anywhere, also as a member of a ZIP of any name
            for i, (rel, data, pin) in enumerate((("deep/er/psalter.bin", zb, "Vulgate_HebPs.zip"),
                                                  ("notes/eng.txt", eb, "english/joel/Joel.txt"),
                                                  ("eng-copy/joel/Joel.txt", eb, "english/joel/Joel.txt"))):
                b = s / ("below%d" % i)
                (b / rel).parent.mkdir(parents=True)
                (b / rel).write_bytes(data)
                with self.assertRaises(RP.OutputRefused, msg=rel) as cm:
                    RP.check_mode_isolation(b, open_only=True, strict=True)
                self.assertIn("%s holds %s below it, which holds %s, a copy of the `versions fetch` download %s"
                              % (b.resolve(), (b / rel).parent.resolve(), (b / rel).resolve(), pin), str(cm.exception))
                with self.assertRaises(RP.OutputRefused, msg=rel):             # at --out: its own files
                    RP.check_mode_isolation((b / rel).parent, open_only=True, strict=True)
            self._refused(s / "below0", "a copy of the `versions fetch` download Vulgate_HebPs.zip", "psalter.bin")
            # a book folder copied out of english/ under another name: above --out too, by its bytes
            for out in (s / "below2" / "eng-copy" / "joel" / "x", s / "below2" / "eng-copy" / "x"):
                with self.assertRaises(RP.OutputRefused, msg=out) as cm:
                    RP.check_mode_isolation(out, open_only=True, strict=True)
                self.assertIn("a copy of the `versions fetch` download english/joel/Joel.txt", str(cm.exception))
            zf = s / "below-zip"
            zf.mkdir()
            with zipfile.ZipFile(zf / "backup.dat", "w") as z:
                z.writestr("stuff/a.txt", eb)
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(zf, open_only=True, strict=True)
            self.assertIn("an archive holding stuff/a.txt (the bytes of english/joel/Joel.txt)", str(cm.exception))
            # below --out a file of a pinned size that cannot be read is refused (simulated: no access)
            ub = s / "below-unreadable"
            ub.mkdir()
            (ub / "x.bin").write_bytes(b"z" * len(eb))
            with self._unreadable(ub / "x.bin"), self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(ub, open_only=True, strict=True)
            self.assertIn("has the size of a download of `versions fetch` but cannot be read", str(cm.exception))
        # the command line, by name and place: --out is the folder, or holds it below; inside it is fine
        for rel in ("Vulgate_HebPs.zip", "Peshitta.zip.part", "english/joel/Joel.txt", "english/joel/verses.json.part"):
            f = s / ("cli_" + rel.replace("/", "_").replace(".", "_"))
            (f / rel).parent.mkdir(parents=True)
            (f / rel).write_bytes(b"zzsynthetic download")
            self._refused(f, "a download of `versions fetch`", rel.split("/")[-1])        # --out is the folder
            g = s / ("below_" + f.name)
            (g / "dl" / rel).parent.mkdir(parents=True)
            (g / "dl" / rel).write_bytes(b"zzsynthetic download")
            self._refused(g, "below it", rel.split("/")[-1])                    # --out holding it below
        self.assertEqual(_compare(s / "cli_Vulgate_HebPs_zip" / "sub")[0], CLI.EXIT_OK)   # a name above: no provenance
        # what is not a download: the English check's own product layout, a flat English folder, other names, a book
        # folder of the user's own (an unrelated <book>/verses.json), the english-json layout
        o = s / "not-downloads"
        (o / "keep" / "english" / "12_Prophets" / "29_Joel").mkdir(parents=True)
        (o / "keep" / "english" / "12_Prophets" / "29_Joel" / "Joel.txt").write_bytes(b"zz")
        (o / "keep" / "flat").mkdir()
        (o / "keep" / "flat" / "Joel.txt").write_bytes(b"zz")
        (o / "keep" / "joel").mkdir()
        (o / "keep" / "joel" / "notes.txt").write_bytes(b"zz")
        (o / "keep" / "mark").mkdir()
        (o / "keep" / "mark" / "verses.json").write_bytes(b'{"zz": "synthetic"}')
        (o / "keep" / "english-json" / "joel").mkdir(parents=True)
        (o / "keep" / "english-json" / "joel" / "verses.json").write_bytes(b'{"zz": "synthetic"}')
        (o / "keep" / "Vulgate.zip").write_bytes(b"zz")
        self.assertEqual(_compare(o)[0], CLI.EXIT_OK)

    @staticmethod
    def _unreadable(path):
        """``open`` in ``report`` fails for ``path`` (simulated: no access; root reads any file)."""
        target, real_open = os.fspath(Path(path).resolve()), open

        def fake_open(p, *a, **k):
            if isinstance(p, (str, os.PathLike)) and os.path.abspath(os.fspath(p)) == target:
                raise PermissionError(13, "simulated: no access", target)
            return real_open(p, *a, **k)
        return mock.patch.object(RP, "open", fake_open, create=True)

    @staticmethod
    def _archive_module(path):
        """The CrossWire module the archive ``path`` holds by ``_archive_download`` (None when it holds none)."""
        found = RP._archive_download(path)
        return found[1] if found else None

    def test_a_crosswire_module_under_another_name(self):
        # below an open --out a CrossWire module the fetch knows is refused by what it holds, whatever its name or
        # extension: a ZIP holding mods.d/<module>.conf (any depth, '\\' separators, any case), a ZIP holding a module
        # ZIP of the fetch's name, an unpacked module (a folder mods.d holding <module>.conf), a ZIP that cannot be
        # read.  Above --out, and as an input of the run lying in a folder above it, only the bytes of a pinned
        # download count (``_pinned_as``): a synthetic module ZIP there is no download
        import zipfile
        s = _fresh("module_zips")

        def module_zip(path, conf):
            path.parent.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(path, "w") as z:
                z.writestr(conf, "[zzsynthetic]\n")
                z.writestr("modules/texts/zz/ot", "zz")
            return path
        b = s / "B"
        for i, (conf, module) in enumerate((("mods.d/vulgate_hebps.conf", "vulgate_hebps"),
                                            ("mods.d/peshitta.conf", "peshitta"),
                                            ("Mods.d/Vulgate_HebPs.conf", "vulgate_hebps"),
                                            ("deep/MODS.D/peshitta.conf", "peshitta"),
                                            ("x\\mods.d\\vulgate_hebps.conf", "vulgate_hebps"))):
            z = module_zip(b / "keep" / ("psalter%d.bin" % i), conf)
            self.assertEqual(self._archive_module(z), module)
            with self.assertRaises(RP.OutputRefused, msg=conf) as cm:
                RP.check_mode_isolation(b, open_only=True, strict=True)
            self.assertIn("%s, the CrossWire module %s that `versions fetch` downloads, under another name (%s inside it)"
                          % (z.resolve(), module, conf.replace("\\", "/")), str(cm.exception))
            z.unlink()
        self.assertEqual(RP.check_mode_isolation(b, open_only=True, strict=True), b.resolve())
        module_zip(b / "keep" / "archive.zip", "mods.d/peshitta.conf")      # the command line
        self._refused(b, "the CrossWire module peshitta", "archive.zip")
        (b / "keep" / "archive.zip").unlink()
        module_zip(b / "keep" / "archive.zip", "mods.d/zzsynthetic.conf")   # a module the fetch does not know
        self.assertEqual(_compare(b)[0], CLI.EXIT_OK)
        # a fetch folder zipped (a member named like a module ZIP), an unpacked module, a ZIP that cannot be read
        c = s / "C"
        c.mkdir()
        with zipfile.ZipFile(c / "backup.zip", "w") as z:
            z.writestr("cache/Peshitta.zip", b"zz")
        with self.assertRaises(RP.OutputRefused) as cm:
            RP.check_mode_isolation(c, open_only=True, strict=True)
        self.assertIn("an archive holding cache/Peshitta.zip, a download of `versions fetch`", str(cm.exception))
        (c / "backup.zip").unlink()
        (c / "unpacked" / "Mods.d").mkdir(parents=True)
        (c / "unpacked" / "Mods.d" / "zzsynthetic.conf").write_text("[zz]\n", encoding="utf-8")
        self.assertEqual(RP.check_mode_isolation(c, open_only=True, strict=True), c.resolve())
        (c / "unpacked" / "Mods.d" / "Vulgate_HebPs.conf").write_text("[zz]\n", encoding="utf-8")
        with self.assertRaises(RP.OutputRefused) as cm:
            RP.check_mode_isolation(c, open_only=True, strict=True)
        self.assertIn("the unpacked CrossWire module vulgate_hebps", str(cm.exception))
        shutil.rmtree(c / "unpacked")
        data = module_zip(s / "plain.zip", "mods.d/zzsynthetic.conf").read_bytes()
        (c / "damaged.zip").write_bytes(data.replace(b"PK\x01\x02", b"PK\x09\x09"))    # central directory unreadable
        with self.assertRaises(RP.OutputRefused) as cm:
            RP.check_mode_isolation(c, open_only=True, strict=True)
        self.assertIn("whose contents cannot be read in full: it starts like a ZIP but its central directory cannot be "
                      "read", str(cm.exception))
        # above --out: a synthetic module ZIP, under any name (the fetch's own included), is no download
        w = s / "W"
        for name in ("psalter.zip", "Vulgate_HebPs.zip"):
            z = module_zip(w / name, "mods.d/vulgate_hebps.conf")
            for out in (w / "out", w / "a" / "out"):
                self.assertEqual(RP.check_output_dir(out, open_only=True, inputs=[z]), out.resolve())
                self.assertEqual(RP.check_mode_isolation(out, open_only=True, strict=True), out.resolve())
        (w / "Vulgate_HebPs.zip").unlink()
        z = w / "psalter.zip"
        with _pinned_as((z.read_bytes(), "Vulgate_HebPs.zip")):              # its bytes are the pinned download
            for out in (w / "out", w / "a" / "out"):
                with self.assertRaises(RP.OutputRefused, msg=out) as cm:
                    RP.check_output_dir(out, open_only=True, inputs=[z])
                self.assertIn("lies inside %s, which holds %s, a copy of the `versions fetch` download Vulgate_HebPs.zip"
                              % (w.resolve(), z.resolve()), str(cm.exception))
            self.assertEqual(RP.check_output_dir(w / "out", open_only=False, inputs=[z]), (w / "out").resolve())
            self.assertEqual(RP.check_output_dir(s / "elsewhere", open_only=True, inputs=[z]),
                             (s / "elsewhere").resolve())                     # not above: beside it
            if _can_symlink():                                                 # an input linked into a folder above
                real = s / "store" / "x.zip"
                real.parent.mkdir()
                shutil.copyfile(z, real)
                (s / "V").mkdir()
                os.symlink(real, s / "V" / "psalter.zip")
                with self.assertRaises(RP.OutputRefused) as cm:
                    RP.check_output_dir(s / "V" / "out", open_only=True, inputs=[s / "V" / "psalter.zip"])
                self.assertIn("which holds %s, a copy" % (s / "V" / "psalter.zip"), str(cm.exception))
                with self.assertRaises(RP.OutputRefused) as cm:                # the folder it really lies in
                    RP.check_output_dir(s / "store" / "out", open_only=True, inputs=[s / "V" / "psalter.zip"])
                self.assertIn("which holds %s (the input %s), a copy" % (real.resolve(), s / "V" / "psalter.zip"),
                              str(cm.exception))
            # the command line: a renamed download given as --hebps-zip directly above --out is refused before it is read
            h = s / "H"
            h.mkdir()
            shutil.copyfile(z, h / "psalter.zip")
            before = _tree(h)
            code, _o, err = _compare(h / "out", "--hebps-zip", h / "psalter.zip")
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("a copy of the `versions fetch` download Vulgate_HebPs.zip", err)
            self.assertEqual(_tree(h), before)
            self.assertFalse((h / "out").exists())
        other = module_zip(s / "U" / "other.zip", "mods.d/zzsynthetic.conf")  # a module the fetch does not know
        tv = s / "U" / "TVTMS.txt"
        tv.write_text("zz\n", encoding="utf-8")
        self.assertIsNone(self._archive_module(other))
        self.assertIsNone(self._archive_module(tv))
        self.assertEqual(RP.check_output_dir(s / "U" / "out", open_only=True, inputs=[other, tv]),
                         (s / "U" / "out").resolve())

    def test_a_saints_english_copy_with_other_line_ends(self):
        # a Saints English download whose line ends (LF <-> CR LF: a Git for Windows checkout with core.autocrlf, an
        # editor) or UTF-8 byte-order mark changed is still that download (``_text_variants``): at and below an open
        # --out under any name and inside an archive; above it under a pinned English file's name.  Four pinned
        # English files are CR LF originals, so both directions count.  Synthetic bytes (``_pinned_as``)
        import zipfile
        bom, lf = b"\xef\xbb\xbf", b"JOEL -- ZZ SYNTHETIC SAINTS ENGLISH\n\n1:1 zz one\n1:2 zz two\n"
        crlf = lf.replace(b"\n", b"\r\n")
        for data, others in ((lf, (crlf, bom + lf, bom + crlf)), (bom + crlf, (lf, crlf, bom + lf))):
            self.assertNotIn(data, RP._text_variants(data))
            for v in others:
                self.assertIn(v, RP._text_variants(data))
        self.assertIn(lf, RP._text_variants(lf.replace(b"\n", b"\r\n", 1)))   # mixed line ends
        note = ("a copy of the `versions fetch` download english/joel/Joel.txt, with its line ends or byte-order mark "
                "changed (its size and digest match the pinned table once its line ends and byte-order mark are "
                "those of the download)")
        s = _fresh("english_variants")
        for k, pinned in enumerate((lf, crlf)):
            with _pinned_as((pinned, "english/joel/Joel.txt")):
                for i, data in enumerate(v for v in (lf, crlf, bom + lf, bom + crlf) if v != pinned):
                    tag = "%d%d" % (k, i)
                    b = s / ("below" + tag)                                     # below --out: any name
                    (b / "notes").mkdir(parents=True)
                    (b / "notes" / ("eng-%s.txt" % tag)).write_bytes(data)
                    with self.assertRaises(RP.OutputRefused, msg=tag) as cm:
                        RP.check_mode_isolation(b, open_only=True, strict=True)
                    self.assertIn("%s, %s" % ((b / "notes" / ("eng-%s.txt" % tag)).resolve(), note), str(cm.exception))
                    z = s / ("zip" + tag)                                       # inside a ZIP below --out
                    z.mkdir()
                    with zipfile.ZipFile(z / "backup.zip", "w") as zf:
                        zf.writestr("x/Joel.txt", data)
                    with self.assertRaises(RP.OutputRefused, msg=tag) as cm:
                        RP.check_mode_isolation(z, open_only=True, strict=True)
                    self.assertIn("an archive holding x/Joel.txt (the bytes of english/joel/Joel.txt, with its line ends"
                                  " or byte-order mark changed)", str(cm.exception))
                    for j, rel in enumerate(("Joel.txt", "joel/Joel.txt", "english/joel/Joel.txt", "Joel/JOEL.TXT")):
                        a = s / ("above%s-%d" % (tag, j))                       # above --out: a pinned name
                        (a / rel).parent.mkdir(parents=True)
                        (a / rel).write_bytes(data)
                        with self.assertRaises(RP.OutputRefused, msg=(tag, rel)) as cm:
                            RP.check_mode_isolation(a / "out", open_only=True, strict=True)
                        self.assertIn("lies inside %s, which holds %s, %s" % (a.resolve(), (a / rel).resolve(), note),
                                      str(cm.exception))
                    o = s / ("other-name" + tag)                                # above, another name: not looked at
                    o.mkdir()
                    (o / "my-notes.txt").write_bytes(data)
                    self.assertEqual(RP.check_mode_isolation(o / "out", open_only=True, strict=True),
                                     (o / "out").resolve())
                c = s / ("control%d" % k)                                       # other bytes of the same sizes
                c.mkdir()
                for i, v in enumerate((lf, crlf, bom + lf)):
                    (c / ("x%d.txt" % i)).write_bytes(v.replace(b"zz one", b"zz eno"))
                self.assertEqual(RP.check_mode_isolation(c, open_only=True, strict=True), c.resolve())
                self.assertEqual(RP.check_mode_isolation(c / "out", open_only=True, strict=True), (c / "out").resolve())
            shutil.rmtree(s)
            s.mkdir()
        # the command line: the opt-in's English beside --out with CR LF line ends
        with _pinned_as((lf, "english/joel/Joel.txt")):
            w = s / "W"
            (w / "joel").mkdir(parents=True)
            (w / "joel" / "Joel.txt").write_bytes(crlf)
            self._refused(w / "out", note, "Joel.txt", top=w)

    def test_the_text_files_of_a_crosswire_module(self):
        # a CrossWire module the fetch knows, copied into another SWORD library without its mods.d (its text files
        # ot.bzz / ot.bzv / errata ...): by their pinned bytes anywhere (``_MODULE_FILES``, synthetic bytes here), by
        # their place at and below an open --out (a folder named like the module holding a *.bzz / *.bzv / *.bzs
        # file), and inside an archive by either
        import zipfile
        t = RP._fetch_tables()
        for module, member, size, sha in RP._MODULE_FILES:
            self.assertIn(("sha256", sha, "modules/texts/ztext/%s/%s of %s.zip"
                           % (module, member, RP._CANONICAL_MODULE[module])), t["by_size"][size])
        s = _fresh("module_files")
        for rel, module in (("lib/modules/texts/ztext/vulgate_hebps/ot.bzz", "vulgate_hebps"),
                            ("x/Peshitta/NT.BZV", "peshitta"), ("vulgate_hebps/ot.bzs", "vulgate_hebps")):
            d = s / ("layout-" + module + "-" + rel.split("/")[0])
            (d / rel).parent.mkdir(parents=True)
            (d / rel).write_bytes(b"zz synthetic module text")
            with self.assertRaises(RP.OutputRefused, msg=rel) as cm:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            self.assertIn("which holds %s, a download of `versions fetch` by its name and place" % (d / rel).resolve(),
                          str(cm.exception))
            self.assertEqual(RP.check_mode_isolation((d / rel).parent / "sub", open_only=True, strict=True),
                             ((d / rel).parent / "sub").resolve())             # above --out a name is no provenance
            with zipfile.ZipFile(s / ("m-%s.dat" % module), "w") as zf:          # in a ZIP without its conf
                zf.writestr("modules/texts/ztext/%s/%s" % (rel.split("/")[-2], rel.split("/")[-1]), b"zz")
            self.assertEqual(self._archive_module(s / ("m-%s.dat" % module)), module)
            (s / ("m-%s.dat" % module)).unlink()
        n = s / "not-a-module"
        for rel in ("zzsynthetic/ot.bzz", "vulgate_hebps/readme.txt", "notes/ot.bzz"):
            (n / rel).parent.mkdir(parents=True, exist_ok=True)
            (n / rel).write_bytes(b"zz")
        self.assertEqual(RP.check_mode_isolation(n, open_only=True, strict=True), n.resolve())
        mb = b"zz synthetic compressed module text\n" * 5
        pin = "modules/texts/ztext/vulgate_hebps/ot.bzz of Vulgate_HebPs.zip"
        with _pinned_as((mb, pin)):
            b = s / "bytes"
            (b / "data").mkdir(parents=True)
            (b / "data" / "psalter.bin").write_bytes(mb)                       # below --out, any name
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(b, open_only=True, strict=True)
            self.assertIn("a copy of the `versions fetch` download %s (its size and digest match" % pin,
                          str(cm.exception))
            with self.assertRaises(RP.OutputRefused) as cm:                    # above --out, any name
                RP.check_mode_isolation(b / "data" / "out", open_only=True, strict=True)
            self.assertIn("lies inside %s" % (b / "data").resolve(), str(cm.exception))
            (b / "data" / "psalter.bin").unlink()
            with zipfile.ZipFile(b / "data" / "x.zip", "w") as zf:
                zf.writestr("lib/zz/psalter.bin", mb)
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(b, open_only=True, strict=True)
            self.assertIn("an archive holding lib/zz/psalter.bin (the bytes of %s)" % pin, str(cm.exception))

    def test_archives_of_every_kind(self):
        # below an open --out an archive of any name is looked into: a ZIP, a tar (plain or gzip / bzip2 / xz
        # compressed), a gzip / bzip2 / xz file, and archives inside those (to ``_ARCHIVE_DEPTH`` levels); one that
        # cannot be read in full is refused (fail closed); other archives and compressed files are accepted
        import bz2
        import tarfile
        import zipfile
        try:
            import lzma
        except ImportError:                                                    # a Python built without lzma
            lzma = None
        eb, zb = b"zz synthetic saints english\n" * 3, b"zz synthetic module zip\n" * 4
        s = _fresh("archives")

        def tar_bytes(members, mode="w"):
            bio = io.BytesIO()
            with tarfile.open(fileobj=bio, mode=mode) as tf:
                for name, data in members:
                    info = tarfile.TarInfo(name)
                    info.size = len(data)
                    tf.addfile(info, io.BytesIO(data))
            return bio.getvalue()

        def zip_bytes(members):
            bio = io.BytesIO()
            with zipfile.ZipFile(bio, "w") as z:
                for name, data in members:
                    z.writestr(name, data)
            return bio.getvalue()

        def verdict(name, data):
            d = s / ("case%03d" % len(list(s.iterdir())))
            d.mkdir()
            (d / name).write_bytes(data)
            try:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            except RP.OutputRefused as exc:
                return str(exc)
            return "ACCEPTED"
        compressors = [("gz", gzip.compress), ("bz2", bz2.compress)] + ([("xz", lzma.compress)] if lzma else [])
        with _pinned_as((eb, "english/joel/Joel.txt"), (zb, "Vulgate_HebPs.zip")):
            for ext, comp in compressors:
                self.assertIn("an archive holding its decompressed bytes (the bytes of english/joel/Joel.txt)",
                              verdict("notes.txt." + ext, comp(eb)), ext)
                self.assertIn("an archive holding dl/english/joel/Joel.txt (the bytes of english/joel/Joel.txt)",
                              verdict("backup.tar." + ext, comp(tar_bytes([("dl/english/joel/Joel.txt", eb)]))), ext)
                self.assertEqual(verdict("other.txt." + ext, comp(b"zz other bytes\n" * 9)), "ACCEPTED", ext)
                self.assertEqual(verdict("other.tar." + ext, comp(tar_bytes([("a.txt", b"zz" * 40)]))), "ACCEPTED")
            self.assertIn("an archive holding x/Vulgate_HebPs.zip.part, a download of `versions fetch`",
                          verdict("b.tar", tar_bytes([("x/Vulgate_HebPs.zip.part", b"zz")])))
            self.assertIn("the CrossWire module peshitta that `versions fetch` downloads, under another name "
                          "(lib/mods.d/peshitta.conf inside it)",
                          verdict("lib.tgz", gzip.compress(tar_bytes([("lib/mods.d/peshitta.conf", b"[zz]\n")]))))
            nested = zip_bytes([("inner.zip", zip_bytes([("deep/x.bin", zb)]))])
            self.assertIn("an archive holding inner.zip > deep/x.bin (the bytes of Vulgate_HebPs.zip)",
                          verdict("outer.zip", nested))
            self.assertIn("an archive holding a.tar.gz (decompressed) > b.zip > Joel.txt (the bytes of",
                          verdict("all.tar", tar_bytes([("a.tar.gz", gzip.compress(tar_bytes(
                              [("b.zip", zip_bytes([("Joel.txt", eb)]))])))])))
            self.assertIn("an archive holding inner.bin (the bytes of Vulgate_HebPs.zip)",
                          verdict("x.docx", zip_bytes([("inner.bin", zb)])))    # a ZIP by its signature, any name
            self.assertEqual(verdict("ok.zip", zip_bytes([("a/b.txt", b"zz"), ("inner.zip", zip_bytes([]))])),
                             "ACCEPTED")
            # what cannot be read in full: damaged, nested too deep, too much to read out -- the reason named
            unknown = "an archive (or a file that starts like one) whose contents cannot be read in full: "
            self.assertIn(unknown + "its decompressed bytes cannot be read in full (cut short",
                          verdict("cut.gz", gzip.compress(eb)[:-12]))
            self.assertIn(unknown, verdict("cut.tar.gz", gzip.compress(tar_bytes([("a", b"zz" * 300)]))[:40]))
            enc = bytearray(zip_bytes([("photos/a.jpg", b"zz" * 900)]))     # an encrypted member: flag bit 0
            enc[6] |= 1
            enc[enc.find(b"PK\x01\x02") + 8] |= 1
            self.assertIn(unknown + "photos/a.jpg is encrypted", verdict("secret.zip", bytes(enc)))
            deep = b"zz other bytes"
            for _ in range(RP._ARCHIVE_DEPTH + 1):
                deep = gzip.compress(deep)
            self.assertIn("is an archive nested more than %d levels deep" % RP._ARCHIVE_DEPTH, verdict("deep.gz", deep))
            ok = b"zz other bytes"
            for _ in range(RP._ARCHIVE_DEPTH):
                ok = gzip.compress(ok)
            self.assertEqual(verdict("ok.gz", ok), "ACCEPTED")
            with mock.patch.object(RP, "_ARCHIVE_BUDGET", 2 * len(eb)):
                self.assertIn(unknown + "more than", verdict("many.tar", tar_bytes([("%d.txt" % i, b"%03d" % i + eb[3:])
                                                                                     for i in range(4)])))
            # above --out archives are not looked into (only the bytes of a file directly there count)
            a = s / "above"
            a.mkdir()
            (a / "notes.txt.gz").write_bytes(gzip.compress(eb))
            self.assertEqual(RP.check_mode_isolation(a / "out", open_only=True, strict=True), (a / "out").resolve())

    def test_a_saints_english_copy_re_written_by_a_windows_tool(self):
        # a Saints English download that a Windows tool re-wrote is still that download (``_variants``): PowerShell
        # 5.1's ``>`` / Out-File (UTF-16 with its byte-order mark, CR LF), Set-Content (cp1252, CR LF), ``copy /a`` (a
        # ^Z end-of-file mark), a text-mode write of CR LF text (CR CR LF), a lone CR, a dropped final line end -- at
        # and below an open --out under any name and inside an archive, above it under a pinned English file's name.
        # Synthetic bytes with letters outside ASCII (``_pinned_as``)
        import zipfile
        text = "JOEL — ZZ SYNTHETIC SAINTS ENGLISH\n\n1:1 zz café one\n1:2 zz ’two’\n"
        lf, win = text.encode("utf-8"), text.replace("\n", "\r\n")
        utf8 = "with its line ends or byte-order mark changed (its size and digest match the pinned table once its"
        reread = "(its size and digest match the pinned table once it is read as text and its line ends"
        cases = (("V1", b"\xff\xfe" + win.encode("utf-16-le"), "re-encoded as UTF-16 (its line ends and byte-order "
                  "mark aside) " + reread),
                 ("V1-be", b"\xfe\xff" + win.encode("utf-16-be"), "re-encoded as UTF-16"),
                 ("V2", win.encode("cp1252"), "re-encoded as cp1252 (its line ends and byte-order mark aside)"),
                 ("V3", lf.replace(b"\n", b"\r"), utf8),
                 ("V4", lf.replace(b"\n", b"\r\r\n"), utf8),
                 ("V5", lf.replace(b"\n", b"\r\n") + b"\x1a", "with its line ends or byte-order mark changed and a ^Z "
                  "end-of-file mark added " + reread),
                 ("V5-utf16", b"\xff\xfe" + win.encode("utf-16-le") + b"\x1a", "re-encoded as UTF-16 (its line ends "
                  "and byte-order mark aside) and a ^Z end-of-file mark added"),
                 ("V6", lf[:-1], utf8),
                 ("V6-crlf", lf.replace(b"\n", b"\r\n")[:-2], utf8),
                 ("V6-bom", b"\xef\xbb\xbf" + lf[:-1], utf8))
        s = _fresh("english_windows")
        with _pinned_as((lf, "english/joel/Joel.txt")):
            for tag, data, note in cases:
                self.assertNotEqual(data, lf, tag)
                b = s / ("below-" + tag)                                        # below --out: any name
                (b / "notes").mkdir(parents=True)
                (b / "notes" / "eng.txt").write_bytes(data)
                with self.assertRaises(RP.OutputRefused, msg=tag) as cm:
                    RP.check_mode_isolation(b, open_only=True, strict=True)
                self.assertIn("%s, a copy of the `versions fetch` download english/joel/Joel.txt, %s"
                              % ((b / "notes" / "eng.txt").resolve(), note), str(cm.exception))
                z = s / ("zip-" + tag)                                          # inside a ZIP below --out
                z.mkdir()
                with zipfile.ZipFile(z / "backup.zip", "w") as zf:
                    zf.writestr("x/Joel.txt", data)
                with self.assertRaises(RP.OutputRefused, msg=tag) as cm:
                    RP.check_mode_isolation(z, open_only=True, strict=True)
                self.assertIn("an archive holding x/Joel.txt (the bytes of english/joel/Joel.txt, ", str(cm.exception))
                a = s / ("above-" + tag)                                        # above --out: a pinned name
                (a / "joel").mkdir(parents=True)
                (a / "joel" / "Joel.txt").write_bytes(data)
                with self.assertRaises(RP.OutputRefused, msg=tag) as cm:
                    RP.check_mode_isolation(a / "out", open_only=True, strict=True)
                self.assertIn("lies inside %s, which holds %s, a copy of the `versions fetch` download "
                              "english/joel/Joel.txt" % (a.resolve(), (a / "joel" / "Joel.txt").resolve()),
                              str(cm.exception))
                self.assertIn("an open output folder never lies in a folder that holds such a download directly or "
                              "in the layouts `versions fetch` writes", str(cm.exception))
                c = s / ("control-" + tag)                                      # other words, the same re-writing
                c.mkdir()
                (c / "eng.txt").write_bytes(data.replace(b"one", b"eno").replace("one".encode("utf-16-le"),
                                                                                  "eno".encode("utf-16-le")))
                self.assertEqual(RP.check_mode_isolation(c, open_only=True, strict=True), c.resolve(), tag)
            # the command line, once: the opt-in's English re-written by PowerShell 5.1 beside --out
            w = s / "W"
            (w / "joel").mkdir(parents=True)
            (w / "joel" / "Joel.txt").write_bytes(cases[0][1])
            self._refused(w / "out", "re-encoded as UTF-16", "Joel.txt", top=w)

    def test_a_zip_cut_short(self):
        # a ZIP cut before its central directory (an interrupted copy or browser download: Chrome's .crdownload, a
        # Firefox or Safari "(1)" copy, a "-partial" name, any name) cannot be read as a ZIP, so what it holds is
        # unknown: refused at and below an open --out, at the top level as inside another archive; its local entries
        # are read for the message (a module's .conf, a member holding pinned bytes, a member of a pinned size whose
        # bytes are not all there).  An unrelated cut ZIP is refused as well.  Above --out archives are not looked into
        import tarfile
        import zipfile
        eb = b"zz synthetic saints english\n" * 3
        s = _fresh("cut_zips")

        def zip_bytes(members, method=zipfile.ZIP_DEFLATED):
            bio = io.BytesIO()
            with zipfile.ZipFile(bio, "w", compression=method) as z:
                for name, data in members:
                    z.writestr(name, data)
            return bio.getvalue()

        def cut(data):                                                          # before the central directory
            return data[:data.find(b"PK\x01\x02")]
        module = zip_bytes([("mods.d/vulgate_hebps.conf", b"[zzsynthetic]\n"),
                            ("modules/texts/ztext/vulgate_hebps/ot.bzz", b"zz" * 500)])
        names = ("psalter-backup.zip", "Vulgate_HebPs.zip.crdownload", "Unconfirmed 123456.crdownload",
                 "Vulgate_HebPs (1).zip", "vulgate_hebps-partial.zip", "notes.bin")
        for i, name in enumerate(names):
            for j, data in enumerate((cut(module), module[:len(module) // 2], module[:-22])):
                d = s / ("top%d-%d" % (i, j))
                d.mkdir()
                (d / name).write_bytes(data)
                with self.assertRaises(RP.OutputRefused, msg=(name, j)) as cm:
                    RP.check_mode_isolation(d, open_only=True, strict=True)
                self.assertIn("which holds %s: an archive (or a file that starts like one) whose contents cannot be "
                              "read in full: it starts like a ZIP but its central directory cannot be read: cut short "
                              "(an interrupted copy or download) or damaged; its local entries show mods.d/"
                              "vulgate_hebps.conf, a file of the CrossWire module vulgate_hebps" % (d / name).resolve(),
                              str(cm.exception))
        sf = s / "safari" / "Vulgate_HebPs.zip.download"                       # Safari's download folder
        sf.mkdir(parents=True)
        (sf / "Vulgate_HebPs (1).zip").write_bytes(cut(module))
        with self.assertRaises(RP.OutputRefused) as cm:
            RP.check_mode_isolation(s / "safari", open_only=True, strict=True)
        self.assertIn("its central directory cannot be read", str(cm.exception))
        with _pinned_as((eb, "english/joel/Joel.txt")):
            d = s / "english"                                                   # a member holding pinned bytes
            d.mkdir()
            (d / "backup.zip").write_bytes(cut(zip_bytes([("a.txt", b"zz"), ("dl/Joel.txt", eb)])))
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            self.assertIn("its local entries show dl/Joel.txt (the bytes of english/joel/Joel.txt)", str(cm.exception))
            stored = zip_bytes([("dl/Joel.txt", eb)], zipfile.ZIP_STORED)       # cut inside a member of a pinned size
            (d / "backup.zip").write_bytes(stored[:stored.find(eb) + len(eb) // 2])
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            self.assertIn("its local entries show dl/Joel.txt (%d bytes, the size of the download "
                          "english/joel/Joel.txt, its bytes not all there)" % len(eb), str(cm.exception))
        other = zip_bytes([("photos/a.jpg", b"zz" * 900), ("b.txt", b"zz")])  # an unrelated cut ZIP
        for k, data in enumerate((cut(other), other[:100])):
            d = s / ("other%d" % k)
            d.mkdir()
            (d / "photos.zip").write_bytes(data)
            with self.assertRaises(RP.OutputRefused, msg=k) as cm:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            self.assertIn("whose contents cannot be read in full: it starts like a ZIP but its central directory "
                          "cannot be read: cut short (an interrupted copy or download) or damaged; so whether",
                          str(cm.exception))
        self.assertEqual(RP.check_mode_isolation(s / "other0" / "out", open_only=True, strict=True),
                         (s / "other0" / "out").resolve())                     # above --out: not looked into
        for k, outer in enumerate((zip_bytes([("in/psalter.zip", cut(module))], zipfile.ZIP_STORED),
                                   gzip.compress(cut(module)))):               # nested: in a ZIP, in a gzip file
            d = s / ("nested%d" % k)
            d.mkdir()
            (d / ("outer.zip", "psalter.zip.gz")[k]).write_bytes(outer)
            with self.assertRaises(RP.OutputRefused, msg=k) as cm:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            self.assertIn("%s: it starts like a ZIP but its central directory cannot be read" %
                          ("in/psalter.zip", "its decompressed bytes")[k], str(cm.exception))
            self.assertIn("its local entries show mods.d/vulgate_hebps.conf", str(cm.exception))
        bio = io.BytesIO()                                                      # in a tar
        with tarfile.open(fileobj=bio, mode="w") as tf:
            info = tarfile.TarInfo("x/notes.bin")
            info.size = len(cut(other))
            tf.addfile(info, io.BytesIO(cut(other)))
        (s / "nested0" / "outer.zip").unlink()
        (s / "nested0" / "backup.tar").write_bytes(bio.getvalue())
        with self.assertRaises(RP.OutputRefused) as cm:
            RP.check_mode_isolation(s / "nested0", open_only=True, strict=True)
        self.assertIn("x/notes.bin: it starts like a ZIP but its central directory cannot be read", str(cm.exception))
        self._refused(s / "top0-0", "cannot be read in full", "psalter-backup.zip")   # the command line

    def test_a_cut_zip_whose_bytes_end_with_another_zip(self):
        # a ZIP cut before (or inside) its central directory whose remaining bytes end with a complete ZIP -- its last
        # member a stored .zip, as Info-ZIP and 7-Zip store compressed files -- is read by ``zipfile`` as that inner
        # ZIP alone, every byte before it a prefix; so whenever the central directory does not account for a range of
        # bytes holding a local entry (ZIPs joined, an end record added to a cut ZIP, a 'PK00' spanning marker before a
        # cut ZIP), the file is refused, at the top level and nested, its local entries named; bytes after a complete
        # ZIP's end record are looked into, never passed over.  Ordinary ZIPs (a stored ZIP inside, data descriptors, a
        # self-extracting stub) are accepted
        import tarfile
        import zipfile
        s = _fresh("cut_zip_inner")

        def zip_bytes(members, method=zipfile.ZIP_DEFLATED, stream=False):
            bio = io.BytesIO()
            target = _Unseekable() if stream else bio
            with zipfile.ZipFile(target, "w", compression=method) as z:
                for name, data in members:
                    if stream:
                        with z.open(name, "w") as f:
                            f.write(data)
                    else:
                        z.writestr(name, data)
            return bytes(target.data) if stream else bio.getvalue()

        def verdict(name, data):
            d = s / ("case%03d" % len(list(s.iterdir())))
            d.mkdir()
            (d / name).write_bytes(data)
            try:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            except RP.OutputRefused as exc:
                return str(exc)
            return "ACCEPTED"
        module = zip_bytes([("mods.d/vulgate_hebps.conf", b"[zzsynthetic]\n"),
                            ("modules/texts/ztext/vulgate_hebps/ot.bzz", b"zz" * 500)])
        scans = zip_bytes([("scan%02d.png" % i, bytes(range(i, i + 200))) for i in range(20)])
        backup = zip_bytes([("downloads/psalter.zip", module), ("downloads/scans.zip", scans)], zipfile.ZIP_STORED)
        cd = zipfile.ZipFile(io.BytesIO(backup)).start_dir
        unlisted = "it holds ZIP entries its central directory does not list (a local entry at byte "
        note = "its local entries show downloads/psalter.zip (the bytes of Vulgate_HebPs.zip)"
        cut = backup[:cd + 100]                                                  # 100 bytes into its central directory
        self.assertEqual([i.filename for i in zipfile.ZipFile(io.BytesIO(cut)).infolist()][:1], ["scan00.png"])
        for name in ("backup.zip.crdownload", "Vulgate_HebPs (1).zip", "notes.bin"):
            for data in (cut, backup[:cd]):                                       # inside it, or right before it
                got = verdict(name, data)
                self.assertIn("whose contents cannot be read in full: %s0)" % unlisted, got)
                self.assertIn("(an interrupted copy or download) whose remaining bytes end with another, complete ZIP",
                              got)
        bio = io.BytesIO()                                                       # nested: in a tar, a gzip, a ZIP
        with tarfile.open(fileobj=bio, mode="w") as tf:
            info = tarfile.TarInfo("old/backup.zip")
            info.size = len(cut)
            tf.addfile(info, io.BytesIO(cut))
        with _pinned_as((module, "Vulgate_HebPs.zip")):                      # the note names what it holds
            for name, data, where in (("in.tar", bio.getvalue(), "old/backup.zip: "),
                                      ("in.gz", gzip.compress(cut), "its decompressed bytes: "),
                                      ("in.zip", zip_bytes([("old/backup.zip", cut)]), "old/backup.zip: "),
                                      ("backup.zip", cut, "whose contents cannot be read in full: ")):
                got = verdict(name, data)
                self.assertIn(where + unlisted + "0)", got, name)
                self.assertIn(note, got, name)
        empty_end = b"PK\x05\x06" + b"\x00" * 18                                  # an end record added to a cut ZIP
        mcut = module[:module.find(b"PK\x01\x02")]
        for name, data in (("added-end.zip", mcut + empty_end), ("joined.zip", module + scans),
                           ("cut-joined.zip", mcut + scans),
                           ("mz-cut-joined.exe", b"MZ" + b"\x90" * 300 + mcut + scans)):
            got = verdict(name, data)
            self.assertIn(unlisted, got, name)
            self.assertIn("its local entries show mods.d/vulgate_hebps.conf, a file of the CrossWire module "
                          "vulgate_hebps", got, name)
        self.assertEqual(RP._blob_kind(b"PK00" + mcut[:600]), "zip")              # a spanning marker before a cut ZIP
        self.assertIn("it starts like a ZIP but its central directory cannot be read",
                      verdict("spanned.zip", b"PK00" + mcut))
        self.assertIn("its local entries show mods.d/vulgate_hebps.conf", verdict("spanned.zip", b"PK00" + mcut))
        trailing = scans + gzip.compress(b"zz synthetic saints english\n" * 3)  # bytes after a complete ZIP's end
        with _pinned_as((b"zz synthetic saints english\n" * 3, "english/joel/Joel.txt")):
            self.assertIn("an archive holding the %d bytes after its end record (decompressed) (the bytes of "
                          "english/joel/Joel.txt)" % (len(trailing) - len(scans)), verdict("a.zip", trailing))
        self.assertIn(unlisted, verdict("b.zip", scans + mcut))                  # a cut ZIP appended to a whole one
        # accepted: what ordinary ZIPs hold
        for name, data in (("plain.zip", scans), ("inner.zip", zip_bytes([("a.txt", b"zz"), ("in/b.zip", scans)],
                                                                          zipfile.ZIP_STORED)),
                           ("stream.jar", zip_bytes([("C%d.class" % i, b"zz%d" % i * 300) for i in range(30)],
                                                    stream=True)),
                           ("padded.zip", scans + b"\x00" * 4096),
                           ("setup.exe", b"MZ" + b"\x90" * 200 + b"PK\x03\x04\xff\xff" + b"\x90" * 200 + scans),
                           ("comment.zip", zip_bytes([("a.txt", b"zz")]) [:-2] + b"\x05\x00zz zz")):
            self.assertEqual(verdict(name, data), "ACCEPTED", name)
        self.assertEqual(verdict("a.tar", _tar_bytes([("a.zip", scans), ("b.zip", scans)])), "ACCEPTED")

    def _verdicts(self, label):
        """A ``verdict(name, data)`` helper: ``data`` written as ``name`` (a relative path) into a fresh folder, then
        the open, strict check of that folder: the refusal's text, or "ACCEPTED"."""
        s = _fresh(label)

        def verdict(name, data):
            d = s / ("case%03d" % len(list(s.iterdir())))
            (d / name).parent.mkdir(parents=True)
            (d / name).write_bytes(data)
            try:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            except RP.OutputRefused as exc:
                return str(exc)
            return "ACCEPTED"
        return verdict

    @staticmethod
    def _module_zip():
        """A synthetic CrossWire module ZIP the fetch knows (by its ``mods.d`` entry)."""
        return _zip_of([("mods.d/vulgate_hebps.conf", b"[zzsynthetic]\n"),
                        ("modules/texts/ztext/vulgate_hebps/ot.bzz", b"zz" * 500)])

    def test_every_byte_of_an_archive_is_accounted_for(self):
        # below an open --out an archive passes only when every byte of it is accounted for: after a tar's end-of-
        # archive blocks only NUL padding may follow, and a member header the reader cannot read is not passed over
        # (GNU tar skips to the next header: `cat a.tar b.tar`, plain or compressed, and members behind a damaged
        # header would be published unseen); a compressed stream is read to its end, every member of it, and bytes
        # after its last member that are not NUL padding are refused (Python's bzip2 and xz readers pass over them);
        # after a ZIP's end record only NUL padding or an archive may follow.  Ordinary files are accepted
        import bz2
        import zipfile
        try:
            import lzma
        except ImportError:                                                    # a Python built without lzma
            lzma = None
        verdict = self._verdicts("every_byte")
        module = self._module_zip()
        photos = bytes(range(256)) * 300
        a_tar, b_tar = _tar_bytes([("a.txt", b"zz")]), _tar_bytes([("psalter.zip", module), ("photos.bin", photos)])
        joined = "bytes follow the end of its tar archive at byte %d of the tar (a second archive joined to it, or a " \
                 "member header that cannot be read): what they hold is not looked into" % len(a_tar)
        self.assertIn("whose contents cannot be read in full: " + joined, verdict("backup.tar", a_tar + b_tar))
        self.assertIn(joined, verdict("backup.tar.gz", gzip.compress(a_tar) + gzip.compress(b_tar)))
        self.assertIn(joined, verdict("backup.tar.bz2", bz2.compress(a_tar) + bz2.compress(b_tar)))
        if lzma is not None:
            self.assertIn(joined, verdict("backup.tar.xz", lzma.compress(a_tar) + lzma.compress(b_tar)))
        self.assertIn("old/backup.tar: " + joined, verdict("dl.zip", _zip_of([("old/backup.tar", a_tar + b_tar)])))
        self.assertIn("bytes follow the end of its tar archive at byte %d" % len(a_tar),
                      verdict("t.tar", a_tar + module[:module.find(b"PK\x01\x02")]))      # a cut ZIP appended
        # (photos.bin last: a ZIP end record in a file's last 64 KiB has the file read as that ZIP, the module found)
        damaged = bytearray(_tar_bytes([("a.txt", b"zz"), ("b.txt", b"zz"), ("psalter.zip", module),
                                        ("photos.bin", photos)]))
        damaged[1024 + 10] ^= 1                                                # b.txt's header: its checksum fails
        self.assertIn("bytes follow the end of its tar archive at byte 1024 of the tar",
                      verdict("d.tar", bytes(damaged)))
        self.assertIn("bytes follow the end of its tar archive at byte 1024 of the tar",
                      verdict("d.tar.gz", gzip.compress(bytes(damaged))))
        text = b"zz ordinary log line\n" * 2000
        streams = [("gzip", "a.gz", gzip.compress(text)), ("bzip2", "a.bz2", bz2.compress(text))]
        if lzma is not None:
            streams += [("xz", "a.xz", lzma.compress(text)),
                        ("LZMA", "a.lzma", lzma.compress(text, format=lzma.FORMAT_ALONE))]
        for what, name, data in streams:
            for tail in (b"zz junk" * 3, module[:module.find(b"PK\x01\x02")]):
                self.assertIn("bytes follow the end of its %s stream at byte %d (another file joined to it, or damaged "
                              "bytes): what they hold is not looked into" % (what, len(data)),
                              verdict(name, data + tail), what)
            for tail in (b"", b"\x00" * 8, data):                              # padding, a second member
                self.assertEqual(verdict(name, data + tail), "ACCEPTED", (what, len(tail)))
        with mock.patch.dict(RP._FETCH_TABLES, RP._fetch_tables()), mock.patch.dict(RP._FETCH_TABLES, largest=4096):
            # a stream larger than any download is still read to its end
            self.assertIn("bytes follow the end of its gzip stream at byte %d" % len(gzip.compress(photos)),
                          verdict("log.gz", gzip.compress(photos) + module[:module.find(b"PK\x01\x02")]))
            self.assertIn("the CrossWire module vulgate_hebps that `versions fetch` downloads",   # (read as its ZIP)
                          verdict("log.gz", gzip.compress(photos) + module))
            self.assertIn("the CrossWire module vulgate_hebps that `versions fetch` downloads",
                          verdict("log.gz", gzip.compress(photos) + gzip.compress(module)))
            self.assertEqual(verdict("log.gz", gzip.compress(photos) + gzip.compress(photos)), "ACCEPTED")
        plain = _zip_of([("a.txt", b"zz")])
        self.assertIn("whose contents cannot be read in full: 7 bytes follow the end record of its ZIP (and its "
                      "comment), neither NUL padding nor an archive this check reads: what they hold is not looked "
                      "into", verdict("a.zip", plain + b"zz junk"))
        empty = io.BytesIO()
        zipfile.ZipFile(empty, "w").close()
        self.assertIn("7 bytes follow the end record of its ZIP", verdict("e.zip", empty.getvalue() + b"zz junk"))
        for name, data in (("a.tar", a_tar), ("b.tar", a_tar + b"\x00" * 5000), ("c.tar.gz", gzip.compress(a_tar)),
                           ("a.zip", plain + b"\x00" * 64), ("b.zip", plain + gzip.compress(b"zz")),
                           ("c.zip", _zip_of([("in.tar", a_tar), ("in.tar.gz", gzip.compress(a_tar))])),
                           # ordinary files that are no archive, which Python's tarfile or zipfile would open: a tar
                           # is one whose first block is a tar header, a ZIP one that lists an entry or starts like one
                           ("page.html", b"\x00" * 1024 + b"zz text\n" * 100),         # (tarfile: an empty tar)
                           ("memo.dbt", b"\\" + b"\x00" * 511 + b"\x1a\x1a" + b"\x00" * 1000),  # (is_tarfile: True)
                           ("disk.img.gz", gzip.compress(b"\x00" * 2048 + b"zz file system" * 500)),
                           ("code.pyc", b"\xcb\r\r\n" + b"zz code" * 40 + b"PK\x05\x06" + b"\x00" * 18
                            + b"zz more code" * 300)):                                  # (zipfile: an empty ZIP)
            self.assertEqual(verdict(name, data), "ACCEPTED", name)
        self.assertEqual(len(a_tar) % 10240, 0)                                # (tarfile pads to its record size)
        self.assertIsNotNone(zipfile)

    def test_a_self_extracting_archive_inside_another(self):
        # a member that does not start like an archive but whose last bytes hold a ZIP end record (an executable
        # stub followed by a ZIP: a self-extracting archive) is read in full and looked into as the same file at the
        # top level is -- inside a ZIP (deflated or stored), a tar, a tar.gz, and as a compressed file's bytes;
        # beyond the in-memory limit it is refused with that reason.  Reaching the end of compressed members counts
        # against the decompression budget.  A stub with an unrelated ZIP, and binary members, are accepted
        import zipfile
        verdict = self._verdicts("sfx_nested")
        module = self._module_zip()
        stub = b"MZ\x90\x00" + b"\x00" * 4092                                    # (NUL bytes: never text-like)
        photos = bytes(range(256)) * 300                                       # (more than 64 KiB: the tar is
                                                                               # not read as the ZIP at its end)
        sfx = stub + module
        inside = "(setup.exe > mods.d/vulgate_hebps.conf inside it)"
        top = verdict("setup.exe", sfx)
        self.assertIn("the CrossWire module vulgate_hebps that `versions fetch` downloads", top)
        stored = io.BytesIO()
        with zipfile.ZipFile(stored, "w", zipfile.ZIP_STORED) as z:
            z.writestr("setup.exe", sfx)
        for name, data in (("dl.zip", _zip_of([("setup.exe", sfx)])), ("dl-stored.zip", stored.getvalue()),
                           ("dl.tar", _tar_bytes([("setup.exe", sfx), ("photos.bin", photos)])),
                           ("dl.tar.gz", gzip.compress(_tar_bytes([("setup.exe", sfx)])))):
            got = verdict(name, data)
            self.assertIn("the CrossWire module vulgate_hebps that `versions fetch` downloads", got, name)
            self.assertIn(inside, got, name)
        with mock.patch.dict(RP._FETCH_TABLES, RP._fetch_tables()), mock.patch.dict(RP._FETCH_TABLES, largest=4096):
            self.assertIn("(its decompressed bytes > mods.d/vulgate_hebps.conf inside it)",
                          verdict("setup.exe.gz", gzip.compress(stub * 3 + module)))
        with mock.patch.object(RP, "_UNSIZED_ZIP_LIMIT", len(sfx) - 1):
            self.assertIn("setup.exe is an archive of %d bytes inside another archive, and archives inside archives "
                          "are read only up to %d bytes" % (len(sfx), len(sfx) - 1),
                          verdict("dl.zip", _zip_of([("setup.exe", sfx)])))
        binary = bytes(range(256)) * 400                                       # 100 KiB, no end record
        with mock.patch.object(RP, "_SKIM_BUDGET", 50000):
            self.assertIn("more than 50000 bytes would have to be decompressed to read it to its end",
                          verdict("bin.zip", _zip_of([("x.bin", binary)])))
        for name, data in (("ok.zip", _zip_of([("setup.exe", stub + _zip_of([("readme.txt", b"zz")]))])),
                           ("bin.zip", _zip_of([("x.bin", binary), ("y.bin", stub)])),
                           ("bin.tar", _tar_bytes([("x.bin", binary)]))):
            self.assertEqual(verdict(name, data), "ACCEPTED", name)

    def test_member_names_reach_a_terminal_escaped(self):
        # an archive member's name is the archive maker's text: in a message, a control character (ESC, BEL), a
        # character that reorders text (U+202E) and a byte a tar name could not decode are written as escapes
        import tarfile
        verdict = self._verdicts("escaped_names")
        seven = b"7z\xbc\xaf\x27\x1c\x00\x04" + b"zz" * 20
        got = verdict("a.zip", _zip_of([("a\x1b[31mred\x07.7z", seven)]))
        self.assertIn("a\\x1b[31mred\\x07.7z is a 7-Zip archive", got)
        bio = io.BytesIO()
        with tarfile.open(fileobj=bio, mode="w", format=tarfile.GNU_FORMAT, encoding="utf-8",
                          errors="surrogateescape") as tf:
            info = tarfile.TarInfo("bad\udcff\u202ename.7z")
            info.size = len(seven)
            tf.addfile(info, io.BytesIO(seven))
        got2 = verdict("b.tar", bio.getvalue())
        self.assertIn("bad\\xff\\u202ename.7z is a 7-Zip archive", got2)
        for text in (got, got2):
            self.assertTrue(all(c.isprintable() for c in text), ascii(text))
        self.assertEqual(RP._printable("ordinary/Ψαλμοί name.txt"), "ordinary/Ψαλμοί name.txt")

    def test_the_regression_corpus_of_refused_shapes(self):
        # one corpus of what rounds 1 to 9 refused below an open --out (synthetic bytes stand for the pinned
        # downloads): each shape is still refused; ordinary files beside them are still accepted
        import bz2
        import tarfile
        import zipfile
        try:
            import lzma
        except ImportError:                                                    # a Python built without lzma
            lzma = None
        verdict = self._verdicts("corpus")
        module = self._module_zip()
        mcut = module[:module.find(b"PK\x01\x02")]
        small = _zip_of([("readme.txt", b"zz")])
        eb = "JOEL ZZ SYNTHETIC SAINTS ENGLISH\n\n1:1 zz café one\n1:2 zz two\n".encode("utf-8") * 4
        stub = b"MZ\x90\x00" + b"\x00" * 4092
        a_tar = _tar_bytes([("a.txt", b"zz")])
        stored = io.BytesIO()
        with zipfile.ZipFile(stored, "w", zipfile.ZIP_STORED) as z:
            z.writestr("downloads/psalter.zip", module)
            z.writestr("downloads/scans.zip", small)
        backup = stored.getvalue()
        cd = zipfile.ZipFile(io.BytesIO(backup)).start_dir
        d64 = bytearray(_zip_of([("big/a.bin", b"zz" * 50)]))
        d64[8:10] = b"\x09\x00"
        d64[d64.find(b"PK\x01\x02") + 10:d64.find(b"PK\x01\x02") + 12] = b"\x09\x00"
        long_cpio = (b"070701" + b"".join(b"%08X" % v for v in (1, 0o100644, 0, 0, 1, 0, 2, 0, 0, 0, 0, 601, 0))
                     + b"d/" + b"x" * 598 + b"\x00" + b"\x00" * 3 + b"zz")
        shapes = [
            ("module ZIP under another name", "notes/psalter.bin", module),
            ("module ZIP name", "Vulgate_HebPs.zip", small), ("module ZIP .part", "dl/Vulgate_HebPs.zip.part", b"zz"),
            ("English by its place", "english/joel/Joel.txt", b"zz"), ("English .part", "joel/Joel.txt.part", b"zz"),
            ("English by its bytes", "notes/a.txt", eb), ("English CR LF", "notes/b.txt", eb.replace(b"\n", b"\r\n")),
            ("English with a BOM", "notes/c.txt", b"\xef\xbb\xbf" + eb),
            ("English UTF-16", "notes/d.txt", eb.decode("utf-8").replace("\n", "\r\n").encode("utf-16")),
            ("English ^Z", "notes/e.txt", eb + b"\x1a"),
            ("unpacked module", "lib/mods.d/vulgate_hebps.conf", b"[zz]\n"),
            ("module text file", "lib/vulgate_hebps/ot.bzz", b"zz"),
            ("gzip of the module", "m.gz", gzip.compress(module)), ("bzip2 of it", "m.bz2", bz2.compress(module)),
            ("tar of it", "m.tar", _tar_bytes([("p.zip", module)])),
            ("tar.gz of it", "m.tgz", gzip.compress(_tar_bytes([("p.zip", module)]))),
            ("ZIP in a ZIP in a tar", "m2.tar", _tar_bytes([("x.zip", _zip_of([("in/p.zip", module)]))])),
            ("cut module ZIP", "psalter.zip.crdownload", mcut), ("cut, renamed", "notes.bin", mcut[:len(mcut) // 2]),
            ("cut ZIP then a whole one", "backup.zip", backup[:cd + 10]), ("PK00 + cut", "s.zip", b"PK00" + mcut),
            ("end record added", "e.zip", mcut + b"PK\x05\x06" + b"\x00" * 18),
            ("joined ZIPs", "j.zip", module + small),
            ("English layout in a ZIP", "c.zip", _zip_of([("cache/english/joel/Joel.txt.part", b"zz")])),
            ("7z", "a.7z", b"7z\xbc\xaf\x27\x1c\x00\x04zz"), ("RAR", "a.rar", b"Rar!\x1a\x07\x01\x00zz"),
            ("zstd", "a.zst", b"\x28\xb5\x2f\xfdzz"), ("ar", "a.a", b"!<arch>\nzz"),
            ("cpio, a long first name", "a.cpio", long_cpio),
            ("cpio inside a ZIP", "c2.zip", _zip_of([("a.cpio", long_cpio)])),
            ("Deflate64 member", "d64.zip", bytes(d64)),
            ("cat a.tar b.tar", "cat.tar", a_tar + _tar_bytes([("p.zip", module)]) + bytes(range(256)) * 300),
            ("cat a.tar.gz b.tar.gz", "cat.tgz", gzip.compress(a_tar) + gzip.compress(_tar_bytes([("p.zip", module)]))),
            ("tar + cut module", "t.tar", a_tar + mcut),
            ("bzip2 + junk", "j.bz2", bz2.compress(b"zz" * 99) + b"zz junk"),
            ("ZIP + junk", "k.zip", small + b"zz junk"),
            ("self-extracting, nested", "sfx.zip", _zip_of([("setup.exe", stub + module)])),
            ("self-extracting in a tar", "sfx.tar", _tar_bytes([("setup.exe", stub + module)])),
        ]
        if lzma is not None:
            shapes += [("xz of the module", "m.xz", lzma.compress(module)),
                       ("LZMA-alone of it", "m.lzma", lzma.compress(module, format=lzma.FORMAT_ALONE)),
                       ("xz + a cut module", "x.xz", lzma.compress(b"zz" * 99) + mcut),
                       ("cat a.tar.xz b.tar.xz", "cat.txz", lzma.compress(a_tar) + lzma.compress(
                           _tar_bytes([("p.zip", module)])))]
        damaged = bytearray(_tar_bytes([("a.txt", b"zz"), ("b.txt", b"zz"), ("p.zip", module)]))
        damaged[1024 + 10] ^= 1
        shapes.append(("a damaged header before the module", "d.tar", bytes(damaged)))
        accepted = [("plain.zip", small), ("a.tar", a_tar), ("a.tar.gz", gzip.compress(a_tar)),
                    ("log.gz", gzip.compress(b"zz\n" * 99) * 2), ("pad.zip", small + b"\x00" * 99),
                    ("setup.exe", stub + small), ("notes.txt", b"zz ordinary notes\n" * 99),
                    ("joel/verses.json", b"{}"), ("doc.docx", _zip_of([("word/document.xml", b"<zz/>")]))]
        with _pinned_as((module, "Vulgate_HebPs.zip"), (eb, "english/joel/Joel.txt")):
            missed = [label for label, name, data in shapes if "(nothing was written there)" not in verdict(name, data)]
            wrongly = [name for name, data in accepted if verdict(name, data) != "ACCEPTED"]
        self.assertEqual(missed, [])
        self.assertEqual(wrongly, [])
        self.assertGreaterEqual(len(shapes), 40)
        self.assertIsNotNone(tarfile)

    def test_the_fetch_english_layout_inside_an_archive(self):
        # a member in the fetch's Saints English layout -- '<book>/<pinned file>.part', 'english/<book>/<pinned file>'
        # -- counts inside an archive as a plain file there does, whatever its bytes (a partial download, a cut copy):
        # in a ZIP, a tar.gz, and among the local entries of a cut ZIP; a member with the pinned bytes keeps the fuller
        # message; other names and places are accepted.  Synthetic text (``_pinned_as``)
        import zipfile
        eb = "JOEL ZZ SYNTHETIC SAINTS ENGLISH\n\n1:1 zz café one\n1:2 zz two\n".encode("utf-8") * 4
        s = _fresh("english_layout_archives")

        def zip_bytes(members):
            bio = io.BytesIO()
            with zipfile.ZipFile(bio, "w", zipfile.ZIP_DEFLATED) as z:
                for name, data in members:
                    z.writestr(name, data)
            return bio.getvalue()

        def verdict(name, data):
            d = s / ("case%03d" % len(list(s.iterdir())))
            d.mkdir()
            (d / name).write_bytes(data)
            try:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            except RP.OutputRefused as exc:
                return str(exc)
            return "ACCEPTED"
        part = eb[:len(eb) // 2]
        with _pinned_as((eb, "english/joel/Joel.txt")):
            for name, data, member in (
                    ("cache.zip", zip_bytes([("cache/english/joel/Joel.txt.part", part)]),
                     "cache/english/joel/Joel.txt.part"),                                          # B1
                    ("cache.zip", zip_bytes([("english/joel/Joel.txt", eb[:-20])]), "english/joel/Joel.txt"),  # B2
                    ("cache.tar.gz", gzip.compress(_tar_bytes([("english/joel/Joel.txt.part", part)])),
                     "english/joel/Joel.txt.part"),                                                # B3
                    ("w.zip", zip_bytes([("x\\JOEL\\joel.TXT.part", b"zz")]), "x/JOEL/joel.TXT.part"),
                    ("lib.zip", zip_bytes([("a.zip", zip_bytes([("English/Joel/Joel.txt", b"zz")]))]),
                     "a.zip > English/Joel/Joel.txt")):
                self.assertIn("an archive holding %s, a download of `versions fetch`" % member, verdict(name, data),
                              name)
            self.assertIn("an archive holding dl/english/joel/Joel.txt (the bytes of english/joel/Joel.txt)",
                          verdict("full.zip", zip_bytes([("dl/english/joel/Joel.txt", eb)])))
            stored = io.BytesIO()                                               # a cut ZIP's local entries
            with zipfile.ZipFile(stored, "w") as z:
                z.writestr("english/joel/Joel.txt.part", part)
                z.writestr("zz.txt", b"zz")
            data = stored.getvalue()
            self.assertIn("its local entries show english/joel/Joel.txt.part, a download of `versions fetch` by its "
                          "place in the fetch's layout", verdict("c.zip", data[:data.find(b"PK\x01\x02")]))
            for name, data in (("a.zip", zip_bytes([("joel/Joel.txt", b"zz")])),         # not the layout
                               ("b.zip", zip_bytes([("notes/joel/verses.json", b"{}")])),
                               ("c.zip", zip_bytes([("english/notabook/Joel.txt", b"zz")])),
                               ("d.zip", zip_bytes([("english/joel/notes.txt", b"zz")]))):
                self.assertEqual(verdict(name, data), "ACCEPTED", name)

    def test_ar_and_cpio_archives(self):
        # ar (a .deb's container, .a, .lib) and cpio (newc, odc and binary headers) have a signature at their start
        # but no reader in the standard library: refused below an open --out, named, at the top level and inside a
        # ZIP; text that merely starts with cpio's digits is not cpio
        s = _fresh("ar_cpio")
        zb = b"zz synthetic module zip\n" * 4

        def verdict(name, data):
            d = s / ("case%03d" % len(list(s.iterdir())))
            d.mkdir()
            (d / name).write_bytes(data)
            try:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            except RP.OutputRefused as exc:
                return str(exc)
            return "ACCEPTED"

        def ar(members):
            out = b"!<arch>\n"
            for n, d in members:
                out += ("%-16s%-12d%-6d%-6d%-8s%-10d" % (n + "/", 0, 0, 0, "100644", len(d))).encode() + b"`\n" + d
                out += b"\n" if len(d) % 2 else b""
            return out

        def newc(members, magic=b"070701"):
            out = b""
            for i, (n, d) in enumerate(members + [("TRAILER!!!", b"")]):
                nb = n.encode() + b"\0"
                out += magic + b"".join(b"%08X" % v for v in (i + 1, 0o100644, 0, 0, 1, 0, len(d), 0, 0, 0, 0,
                                                               len(nb), 0)) + nb
                out += b"\0" * (-len(out) % 4) + d + b"\0" * (-len(d) % 4)
            return out

        def odc(n, d):
            nb = n.encode() + b"\0"
            return (b"070707" + b"".join(b"%06o" % v for v in (0, 1, 0o100644, 0, 0, 1, 0)) + b"%011o" % 0
                    + b"%06o" % len(nb) + b"%011o" % len(d) + nb + d)

        def binary(n, d, order="<"):
            import struct
            nb = n.encode() + b"\0"
            return struct.pack(order + "8H2H H2H", 0o070707, 0, 1, 0o100644, 0, 0, 1, 0, 0, 0, len(nb), 0,
                               len(d)) + nb + (b"\0" if len(nb) % 2 else b"") + d
        with _pinned_as((zb, "Vulgate_HebPs.zip")):
            for name, data, what in (("pkg.a", ar([("psalter.zip", zb)]), "an ar archive (.a, .deb, .lib)"),
                                     ("x.deb", ar([("debian-binary", b"2.0\n")]), "an ar archive (.a, .deb, .lib)"),
                                     ("b.cpio", newc([("psalter.zip", zb)]), "a cpio archive"),
                                     ("c.cpio", newc([("a", b"zz")], b"070702"), "a cpio archive"),
                                     ("o.cpio", odc("psalter.zip", zb), "a cpio archive"),
                                     ("le.cpio", binary("psalter.zip", zb), "a cpio archive"),
                                     ("be.cpio", binary("psalter.zip", zb, ">"), "a cpio archive")):
                self.assertIn("whose contents cannot be read in full: it is %s, a format this check cannot look "
                              "into" % what, verdict(name, data), name)
                self.assertIn("in/%s is %s, a format this check cannot look into" % (name, what),
                              verdict("outer.zip", _zip_of([("in/" + name, data)])), name)
        for name, data in (("digits.txt", b"070701 is a number, not a header\n" * 20),
                           ("hex.txt", b"070701" + b"0" * 104 + b"no NUL-ended name here" * 20),
                           ("q.bin", b"\x71\xc7" + b"zz" * 300), ("arch.txt", b"!<arch> is a word\n")):
            self.assertEqual(verdict(name, data), "ACCEPTED", name)

    def test_archives_this_check_cannot_read(self):
        # an archive of a format the standard library cannot read (7-Zip, RAR, zstd, LZ4, a cabinet ...) may hold a
        # download, so at and below an open --out it is refused, named, at the top level and inside another archive;
        # an LZMA-alone (.lzma) file and an old V7 tar are read; a ZIP member compressed with a method Python lacks
        # (Deflate64, which Windows Explorer may write for large files) and a nested archive larger than the in-memory
        # limit are refused with their own reason
        import tarfile
        import zipfile
        eb = b"zz synthetic saints english\n" * 3
        s = _fresh("unreadable_formats")

        def verdict(name, data):
            d = s / ("case%03d" % len(list(s.iterdir())))
            d.mkdir()
            (d / name).write_bytes(data)
            try:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            except RP.OutputRefused as exc:
                return str(exc)
            return "ACCEPTED"

        def zip_bytes(members):
            bio = io.BytesIO()
            with zipfile.ZipFile(bio, "w") as z:
                for name, data in members:
                    z.writestr(name, data)
            return bio.getvalue()
        tail = b"\x00zz synthetic archive bytes" * 4
        for name, head, what in (("a.7z", b"7z\xbc\xaf\x27\x1c\x00\x04", "a 7-Zip archive"),
                                 ("a.rar", b"Rar!\x1a\x07\x01\x00", "a RAR archive"),
                                 ("a.zst", b"\x28\xb5\x2f\xfd", "a zstd-compressed file"),
                                 ("a.lz4", b"\x04\x22\x4d\x18", "an LZ4-compressed file"),
                                 ("a.cab", b"MSCF\x00\x00\x00\x00", "a Windows cabinet (.cab) file"),
                                 ("data.bin", b"7z\xbc\xaf\x27\x1c\x00\x03", "a 7-Zip archive")):
            self.assertIn("whose contents cannot be read in full: it is %s, a format this check cannot look into"
                          % what, verdict(name, head + tail), name)
            self.assertIn("in/%s is %s, a format this check cannot look into" % (name, what),
                          verdict("outer.zip", zip_bytes([("in/" + name, head + tail)])), name)
        try:
            import lzma
        except ImportError:                                                    # a Python built without lzma
            lzma = None
        with _pinned_as((eb, "english/joel/Joel.txt")):
            if lzma is not None:
                alone = lzma.compress(eb, format=lzma.FORMAT_ALONE)
                self.assertIn("an archive holding its decompressed bytes (the bytes of english/joel/Joel.txt)",
                              verdict("notes.lzma", alone))
                self.assertEqual(verdict("other.lzma", lzma.compress(b"zz other\n" * 9, format=lzma.FORMAT_ALONE)),
                                 "ACCEPTED")
            bio = io.BytesIO()                                                  # an old V7 tar (no "ustar" magic)
            with tarfile.open(fileobj=bio, mode="w", format=tarfile.USTAR_FORMAT) as tf:
                info = tarfile.TarInfo("dl/x.txt")
                info.size = len(eb)
                tf.addfile(info, io.BytesIO(eb))
            v7 = bytearray(bio.getvalue())
            v7[257:265] = b"\x00" * 8                                           # magic and version cleared
            v7[148:156] = b"%06o\x00 " % (sum(v7[:148]) + 8 * 32 + sum(v7[156:512]))
            self.assertIsNone(bytes(v7[257:262]).strip(b"\x00") or None)
            self.assertEqual(RP._blob_kind(bytes(v7[:512])), "tar")
            self.assertIn("an archive holding dl/x.txt (the bytes of english/joel/Joel.txt)",
                          verdict("old.tar", bytes(v7)))
            self.assertIn("an archive holding dl/x.txt (the bytes of", verdict("old.tar.gz", gzip.compress(bytes(v7))))
            self.assertIn("an archive holding in/old.tar > dl/x.txt (the bytes of",
                          verdict("outer.zip", zip_bytes([("in/old.tar", bytes(v7))])))      # nested: by its header
            d64 = bytearray(zip_bytes([("big/a.bin", b"zz" * 50)]))             # Deflate64 (method 9)
            d64[8:10] = b"\x09\x00"
            cd = d64.find(b"PK\x01\x02")
            d64[cd + 10:cd + 12] = b"\x09\x00"
            self.assertIn("big/a.bin is compressed with Deflate64, a method this Python's zipfile cannot read",
                          verdict("explorer.zip", bytes(d64)))
            inner = zip_bytes([("x.txt", b"zz" * 40)])
            with mock.patch.object(RP, "_UNSIZED_ZIP_LIMIT", len(inner) - 1):     # a nested archive too large
                self.assertIn("in/inner.zip is an archive of %d bytes inside another archive, and archives inside "
                              "archives are read only up to %d bytes" % (len(inner), len(inner) - 1),
                              verdict("outer.zip", zip_bytes([("in/inner.zip", inner)])))
            self.assertEqual(verdict("outer.zip", zip_bytes([("in/inner.zip", inner)])), "ACCEPTED")
        self.assertEqual(RP._size_words(64 << 20), "64 MiB")
        self.assertEqual(RP._size_words((70 << 20) + (1 << 19)), "70.5 MiB")
        self.assertEqual(RP._blob_kind(b"]" + b"zz plain text, no LZMA" * 20), None)   # text is never LZMA-alone
        self.assertEqual(RP._blob_kind(b"\x00" * 512), None)
        self.assertEqual(RP._blob_kind(b"\x1f\x9d\x90zz"), "compress")       # .Z: 16 bits, block mode
        self.assertIsNone(RP._blob_kind(b"\x1f\x9d\x07zz"))                  # not a .Z flags byte

    def test_a_file_that_cannot_be_opened(self):
        # at and below an open --out a file that cannot be opened (no access, a Windows sharing violation: simulated,
        # as root reads any file) may be or hold a download, so it is refused, whatever its name or size -- a file
        # with an operating-system artefact's name excepted while it is smaller than _ARTEFACT_UNOPENABLE_LIMIT (a
        # small desktop.ini; well below the smallest archive of a Saints English download measured); a Thumbs.db that
        # Explorer holds open (1,536 bytes at least) is refused with the reason; above --out it is passed over
        s = _fresh("unopenable")
        d = s / "d"
        (d / "notes").mkdir(parents=True)
        f = d / "notes" / "report.docx"
        f.write_bytes(b"zz synthetic bytes of no pinned size" * 3)
        with self._unreadable(f):
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(d, open_only=True, strict=True)
            self.assertIn("which holds %s: that file cannot be read (PermissionError: simulated: no access), so "
                          "whether it is or holds a download of `versions fetch` is unknown" % f.resolve(),
                          str(cm.exception))
            self.assertIn("or make that file readable (nothing was written there)", str(cm.exception))
            self.assertEqual(RP.check_mode_isolation(d / "notes" / "out", open_only=True, strict=True),
                             (d / "notes" / "out").resolve())                  # above --out: passed over
            self.assertEqual(RP.check_mode_isolation(d, open_only=False, strict=True), d.resolve())
        self.assertEqual(RP.check_mode_isolation(d, open_only=True, strict=True), d.resolve())    # readable
        f.unlink()
        for name in ("Thumbs.db", "desktop.ini", "._report.docx"):
            (d / "notes" / name).write_bytes(b"zz")
            with self._unreadable(d / "notes" / name):
                self.assertEqual(RP.check_mode_isolation(d, open_only=True, strict=True), d.resolve(), name)
            (d / "notes" / name).unlink()                                      # (one spelling at a time)
        cap = RP._ARTEFACT_UNOPENABLE_LIMIT
        self.assertEqual(cap, 256)
        for name, size in (("Thumbs.db", cap), ("DESKTOP.INI", cap + 4096), ("desktop.ini", cap - 1),
                           ("Thumbs.db", 1536)):
            f = d / "notes" / name
            f.write_bytes(b"z" * size)
            with self._unreadable(f):
                if size < cap:
                    self.assertEqual(RP.check_mode_isolation(d, open_only=True, strict=True), d.resolve(), name)
                    continue
                with self.assertRaises(RP.OutputRefused, msg=name) as cm:
                    RP.check_mode_isolation(d, open_only=True, strict=True)
                self.assertIn("that file cannot be read (PermissionError: simulated: no access), so whether it is or "
                              "holds a download of `versions fetch` is unknown (an operating-system file of that name "
                              "is passed over only below %d bytes)" % cap, str(cm.exception))
            f.unlink()

    def test_a_manifest_json_that_is_not_an_open_runs(self):
        # the run marker lists manifest.json without a digest (every run rewrites it), so an open output folder
        # checks a manifest.json that is not an open run's manifest like any file that is not a product: its bytes
        # (a pinned download), an archive, a local-only flag
        eb = b"zz synthetic saints english\n" * 3
        s = _fresh("manifest_swap")
        for i, (data, how) in enumerate(((eb, "a copy of the `versions fetch` download english/joel/Joel.txt"),
                                         (json.dumps({"open_only": False, "distribution": "local_only"}).encode(),
                                          "says it holds local-only material"),
                                         (gzip.compress(eb), "an archive holding its decompressed bytes"))):
            out = s / ("o%d" % i)
            _open_folder(out)
            with _pinned_as((eb, "english/joel/Joel.txt")):
                self.assertEqual(RP.check_mode_isolation(out, open_only=True, strict=True), out.resolve())
                (out / RP.MANIFEST_NAME).write_bytes(data)
                self.assertFalse(RP._open_manifest(out / RP.MANIFEST_NAME))
                with self.assertRaises(RP.OutputRefused, msg=i) as cm:
                    RP.check_mode_isolation(out, open_only=True, strict=True)
                self.assertIn("which holds %s" % (out / RP.MANIFEST_NAME).resolve(), str(cm.exception))
                self.assertIn(how, str(cm.exception))
                with self.assertRaises(RP.OutputRefused, msg=i):
                    _writer(out)
        # the command line: an open run's own manifest is accepted on every rerun
        o = s / "cli"
        for _ in range(2):
            self.assertEqual(_compare(o)[0], CLI.EXIT_OK)
        self.assertTrue(RP._open_manifest(o / RP.MANIFEST_NAME))

    def test_the_english_opt_in_does_not_lift_the_rule(self):
        # `english` with the owner's opt-in (CTS_TRILINGUAL_ENGLISH_OPEN=1): the opt-in makes a Saints English file
        # that states no licence open, but a download of `versions fetch` in a folder the output folder lies in is
        # refused all the same, and the message says so and where to keep it; kept in a sub-folder of its own, the
        # same run writes its reports.  Synthetic English (``_pinned_as``)
        text = ("PSALMS -- ZZ SYNTHETIC SAINTS ENGLISH\n1 January 2026\nzz header\n\n\nPSALMS 9\n\n"
                "9:1 zz psalms nine one.\n9:2 zz psalms nine two.\n").encode("utf-8")
        opt_in = {"CTS_TRILINGUAL_ENGLISH_OPEN": "1"}
        s = _fresh("english_opt_in")
        w = s / "W"
        (w / "english" / "psalms").mkdir(parents=True)
        (w / "english" / "psalms" / "Psalms.txt").write_bytes(text)
        argv = ["english", "--book", "psalms", "--out", w / "out"] + World.args()
        with _pinned_as((text, "english/psalms/Psalms.txt")):
            before = _tree(w)
            code, _o, err = _run(argv + ["--english-dir", w / "english"], env=opt_in)
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("a copy of the `versions fetch` download english/psalms/Psalms.txt", err)
            self.assertIn("CTS_TRILINGUAL_ENGLISH_OPEN and --accept-crosswire-pd-label do not lift this rule", err)
            self.assertIn("keep Psalms.txt in a sub-folder of its own (%s, say)" % (w.resolve() / "inputs"), err)
            self.assertEqual(_tree(w), before)
            (w / "inputs").mkdir()                                            # the advice followed
            shutil.move(str(w / "english"), str(w / "inputs" / "english"))
            code, _o, err = _run(argv + ["--english-dir", w / "inputs" / "english"], env=opt_in)
            self.assertEqual(code, CLI.EXIT_OK, err)
            self.assertTrue((w / "out" / RP.english_rel("psalms", "md")).is_file())

    def test_the_sandbox_precondition(self):
        # these tests stop at once, with one message, when their temporary folder holds what refuses every open run
        # below it (a download of `versions fetch`: a CrossWire ZIP left in TMPDIR, say) -- ``_sandbox_problem``
        s = _fresh("precondition")
        self.assertEqual(_sandbox_problem(s), "")
        zb = b"zz synthetic module zip\n" * 4
        (s / "Vulgate_HebPs.zip").write_bytes(zb)
        self.assertEqual(_sandbox_problem(s), "")                             # a name alone above --out: no download
        with _pinned_as((zb, "Vulgate_HebPs.zip")):
            self.assertIn("a copy of the `versions fetch` download Vulgate_HebPs.zip", _sandbox_problem(s))
        self.assertEqual(_sandbox_problem(Path(_SANDBOX)), "")

    def test_what_a_run_that_did_not_finish_left(self):
        s = _fresh("leftovers")
        d = s / "d1"
        d.mkdir()
        tmp = d / "lemmatizer-local.json.gz.tmp-4242"                       # lemmatize.write_cache_bytes
        tmp.write_bytes(gzip.compress(b'{"schema": "zzsynthetic"}'))
        for out, how in ((d, "did not finish"), (d / "sub", "lies inside")):
            with self.assertRaises(RP.OutputRefused, msg=out) as cm:
                RP.check_mode_isolation(out, open_only=True, strict=True)
            self.assertIn(how, str(cm.exception))
            self.assertIn("a local run's cache", str(cm.exception))
            self.assertIn("delete %s" % tmp.resolve(), str(cm.exception))
        self._refused(d / "sub", "lies inside", tmp.name)
        b = s / "b"
        b.mkdir()
        _bridge_cache(b / (RP.BRIDGE_CACHE_NAME + ".tmp-77"), {"greek": {"distribution": "open", "used": True}})
        self.assertEqual(RP.check_mode_isolation(b, open_only=True, strict=True), b.resolve())   # an open one
        (b / (RP.BRIDGE_CACHE_NAME + ".tmp-78")).write_bytes(gzip.compress(b'{"schema": "x", "source": {')[:-8])
        with self.assertRaises(RP.OutputRefused) as cm:                        # truncated: mode unknown
            RP.check_mode_isolation(b, open_only=True, strict=True)
        self.assertIn("a cache whose mode cannot be read (left by a run that did not finish)", str(cm.exception))
        self.assertEqual(RP.check_mode_isolation(b, open_only=False, strict=True), b.resolve())

    def test_local_records_directly_in_a_folder_above(self):
        s = _fresh("records_above")
        a = s / "A"
        a.mkdir()
        rec = a / "zz-synthetic-record.json"
        rec.write_text(json.dumps({"id": "zz-synthetic-record", "distribution": "local_only", "tier": 5}, indent=1),
                       encoding="utf-8")
        err = self._refused(a / "sub", "lies inside", rec.name, "says it holds local-only material")
        self.assertFalse((a / "sub").exists(), err)
        rec.write_text(json.dumps({"id": "zz-synthetic-record", "distribution": "open", "tier": 1}), encoding="utf-8")
        self.assertEqual(_compare(a / "sub")[0], CLI.EXIT_OK)

    def test_a_file_that_cannot_be_read(self):
        # simulated: the tests may run as root, which reads any file whatever its mode bits
        s = _fresh("unreadable")
        d = s / "d2"
        d.mkdir()
        rec = d / "zz-record.json"
        rec.write_text(json.dumps({"id": "zz", "distribution": "open"}), encoding="utf-8")
        real_open = open

        def deny(file, *a, **k):
            if Path(file).name == rec.name:
                raise PermissionError(13, "Permission denied (simulated)", str(file))
            return real_open(file, *a, **k)
        with mock.patch.object(RP, "open", deny, create=True):
            for out, how in ((d, "%s, which holds %s" % (d.resolve(), rec.resolve())),
                             (s, "below it")):
                with self.assertRaises(RP.OutputRefused, msg=out) as cm:     # at or below --out: unknown, refused
                    RP.check_mode_isolation(out, open_only=True, strict=True)
                self.assertIn(how, str(cm.exception))
                self.assertIn("cannot be read", str(cm.exception))
            # in a folder above --out (a shared /tmp holds other users' files): passed over
            self.assertEqual(RP.check_mode_isolation(d / "sub", open_only=True, strict=True), (d / "sub").resolve())
            self.assertEqual(RP.check_mode_isolation(d, open_only=False, strict=True), d.resolve())
        self.assertEqual(RP.check_mode_isolation(d, open_only=True, strict=True), d.resolve())   # readable: open

    def test_a_bridge_cache_without_rights_names_the_remedy(self):
        s = _fresh("old_bridge")
        x = s / "X"
        old = _bridge_cache(x / "cache" / RP.BRIDGE_CACHE_NAME, None)        # written before the licence gate
        for _ in range(2):
            code, _o, err = _compare_with(x, cache=x / "cache")
            self.assertEqual(code, CLI.EXIT_USAGE, err)
            self.assertIn("a cache whose mode cannot be read", err)
            self.assertIn("delete %s: the next run that uses that cache folder rebuilds it" % old.resolve(), err)
        old.unlink()
        for _ in range(2):                                                    # the one-step remedy
            code, _o, err = _compare_with(x, cache=x / "cache")
            self.assertEqual(code, CLI.EXIT_OK, err)
        self.assertEqual(RP._bridge_cache_mode(old), RP.MODE_OPEN)


class TestInputsInsideOpenOutput(unittest.TestCase):
    """An open output folder tree never holds an input of the run (a targum folder, the Saints English, a CrossWire
    ZIP, the pack may be local-only): refused before anything is written.  The run's own cache folder holding only
    caches may lie inside it; local output may hold its inputs."""

    def _held(self, out, *argv):
        before = _tree(out)
        code, _o, err = _compare(out, *argv)
        self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
        self.assertIn("an input of this run", err)
        self.assertEqual(_tree(out), before, argv)
        self.assertFalse((out / RP.RUN_MARKER).exists())
        return err

    def test_an_open_output_folder_never_holds_an_input(self):
        s = _fresh("inputs_inside")
        t = s / "T"
        (t / "targ").mkdir(parents=True)
        (t / "targ" / "zz-synthetic-targum.tsv").write_text("zz\tBY-NC\n", encoding="utf-8")
        self._held(t, "--targum-dir", t / "targ")
        e = s / "E"
        (e / "deep" / "eng").mkdir(parents=True)
        (e / "deep" / "eng" / "zz-synthetic.txt").write_text("zz\n", encoding="utf-8")
        self._held(e, "--english-dir", e / "deep" / "eng")
        h = s / "H"
        h.mkdir()
        (h / "zz-psalter.zip").write_bytes(b"zzsynthetic zip")
        err = self._held(h, "--hebps-zip", h / "zz-psalter.zip")
        self.assertIn("zz-psalter.zip", err)
        p = s / "P"
        shutil.copytree(World.pack, p / "pack")
        before = _tree(p)
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", p, "--exports-root",
                              World.exports, "--pack-dir", p / "pack", "--cache-dir", World.cache, "--quiet"])
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("an input of this run", err)
        self.assertEqual(_tree(p), before)
        # checked as a --cache-dir (no inputs given; a cache folder is never published), the same folder is accepted
        self.assertEqual(RP.check_output_dir(p, open_only=True, pack_dir=p / "pack"), p.resolve())
        if _can_symlink():                                                     # a link in --out to an input elsewhere
            k = s / "K"
            k.mkdir()
            elsewhere = s / "targ-elsewhere"
            shutil.copytree(t / "targ", elsewhere)
            os.symlink(elsewhere, k / "targ-link")
            self._held(k, "--targum-dir", k / "targ-link")
            j = s / "J"                                                        # an input that is a link INTO --out
            shutil.copytree(t / "targ", j / "targ")
            os.symlink(j / "targ", s / "link-into-J")
            self._held(j, "--targum-dir", s / "link-into-J")
        # the library rule: open output only; a local folder may hold its inputs
        with self.assertRaises(RP.OutputRefused):
            RP.check_output_dir(t, open_only=True, inputs=[t / "targ"])
        self.assertEqual(RP.check_output_dir(t, open_only=False, inputs=[t / "targ"]), t.resolve())
        code, _o, err = _compare_with(e, "--include-local-only", "--english-dir", e / "deep" / "eng", cache=s / "lc")
        self.assertEqual(code, CLI.EXIT_OK, err)

    def test_the_runs_own_cache_folder_may_lie_inside(self):
        s = _fresh("cache_inside")
        o = s / "O"
        for _ in range(2):                                                     # first run, then a rerun
            code, _o, err = _compare_with(o, cache=o / "cache")
            self.assertEqual(code, CLI.EXIT_OK, err)
        self.assertTrue(RP._only_caches(o / "cache"))
        for extra in ("Thumbs.db", RP.CACHE_MARKER, "lemmatizer-open.json.gz.tmp-12"):
            (o / "cache" / extra).write_bytes(b"{}")
            self.assertTrue(RP._only_caches(o / "cache"), extra)
            (o / "cache" / extra).unlink()
        notes, english = o / "cache" / "notes.txt", o / "cache" / "english"   # not a cache folder then: an input
        notes.write_bytes(b"zz")
        english.mkdir()
        for remove in (notes.unlink, english.rmdir):
            self.assertFalse(RP._only_caches(o / "cache"))
            with self.assertRaises(RP.OutputRefused):
                RP.check_output_dir(o, open_only=True, inputs=[o / "cache"])
            remove()
        self.assertEqual(RP.check_output_dir(o, open_only=True, inputs=[o / "cache"]), o.resolve())


class TestLinksBelowAnOpenOutput(unittest.TestCase):
    """An open run's ``--out`` holds no symbolic link, junction or other reparse point and no file with several hard
    links, whatever it leads to, and no input of the run by identity (a bind mount): the tree is walked without
    following anything, before anything is written.  Local output and ``--cache-dir`` checks still follow links."""

    def _refused(self, out, *argv, words=("is a symbolic link",)):
        before = _tree(out)
        code, _o, err = _compare(out, *argv)
        self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
        for w in words:
            self.assertIn(w, err, argv)
        self.assertEqual(_tree(out), before, argv)
        self.assertFalse((out / RP.RUN_MARKER).exists())
        return err

    def test_a_link_to_an_input_given_by_its_real_path(self):
        if not _can_symlink():
            self.skipTest("no symbolic links here")
        s = _fresh("links_inputs")
        targ = s / "T1" / "targ"
        targ.mkdir(parents=True)
        (targ / "zz-synthetic-targum.tsv").write_text("zz\tBY-NC\n", encoding="utf-8")
        o1 = s / "O1"
        o1.mkdir()
        os.symlink(targ, o1 / "targ-link")                                      # X1: the input given as itself
        self._refused(o1, "--targum-dir", targ, words=("targ-link, which is a symbolic link (to %s)" % targ,))
        o1c = s / "O1c"
        o1c.mkdir()
        os.symlink(targ.parent, o1c / "up")                                     # a link to the folder above it
        self._refused(o1c, "--targum-dir", targ)
        eng = s / "E1" / "eng"
        eng.mkdir(parents=True)
        (eng / "Joel.txt").write_text("zz\n", encoding="utf-8")
        o1b = s / "O1b"
        o1b.mkdir()
        os.symlink(eng, o1b / "english-link")                                   # X1b
        self._refused(o1b, "--english-dir", eng)
        h = s / "H2"
        h.mkdir()
        z = h / "psalter.zip"
        z.write_bytes(b"zzsynthetic zip")
        o2 = s / "O2"
        o2.mkdir()
        os.symlink(z, o2 / "psalter.zip")                                       # X2: a file link
        self._refused(o2, "--hebps-zip", z)
        # whatever the link leads to (here: nowhere), an open output folder holds none
        o4 = s / "O4"
        (o4 / "deep").mkdir(parents=True)
        os.symlink(s / "nowhere", o4 / "deep" / "dangling")
        self._refused(o4)
        os.unlink(o4 / "deep" / "dangling")
        # controls: the same inputs beside a plain --out; a local folder holding the same link; a lenient check
        w = RP.ReportWriter(s / "plain-out", True, inputs=[targ, eng, z], claims=list(CLAIMS))
        self.assertEqual(w.out, (s / "plain-out").resolve())
        self.assertEqual(_compare(o4)[0], CLI.EXIT_OK)
        loc = s / "L"
        loc.mkdir()
        os.symlink(targ, loc / "targ-link")
        self.assertEqual(RP.ReportWriter(loc, False, claims=list(CLAIMS)).out, loc.resolve())
        self.assertEqual(RP.check_output_dir(o1, open_only=True), o1.resolve())

    def test_a_hard_link_below_an_open_output(self):
        s = _fresh("links_hard")
        h = s / "H"
        h.mkdir()
        z = h / "psalter.zip"
        z.write_bytes(b"zzsynthetic zip")
        o3 = s / "O3"
        o3.mkdir()
        try:
            os.link(z, o3 / "psalter.zip")                                      # X3: a hard link to the input
        except (OSError, NotImplementedError):
            self.skipTest("no hard links on this volume")
        self._refused(o3, "--hebps-zip", z, words=("psalter.zip, which is a file with 2 hard links",))
        o4 = s / "O4"                                                            # to anything, deep below --out
        (o4 / "deep").mkdir(parents=True)
        (s / "plain.txt").write_text("plain\n", encoding="utf-8")
        os.link(s / "plain.txt", o4 / "deep" / "plain.txt")
        self._refused(o4, words=("plain.txt, which is a file with 2 hard links",))
        os.unlink(o4 / "deep" / "plain.txt")
        self.assertEqual(_compare(o4)[0], CLI.EXIT_OK)
        loc = s / "L"                                                            # local output: not refused
        loc.mkdir()
        os.link(z, loc / "psalter.zip")
        self.assertEqual(RP.ReportWriter(loc, False, claims=list(CLAIMS)).out, loc.resolve())
        # a file of the output itself, hard-linked by a backup (cp -al): the advice leads to an accepted rerun
        o5 = s / "O5"
        _open_folder(o5)
        os.link(o5 / MD9, s / "backup-md9")
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(o5)
        self.assertIn("replace it with a copy of itself (copy it, then move the copy over it)", str(cm.exception))
        shutil.copyfile(o5 / MD9, s / "md9.copy")
        os.replace(s / "md9.copy", o5 / MD9)
        _finish(_writer(o5))

    def test_junctions_and_reparse_points(self):
        # simulated: Linux has neither; on Windows ``os.path.isjunction`` and ``st_file_attributes`` say so
        import types
        s = _fresh("links_junction")
        o = s / "O"
        (o / "j").mkdir(parents=True)
        real_isjunction = getattr(os.path, "isjunction", lambda p: False)

        def isjunction(p):
            return Path(p) == (o / "j").resolve() or real_isjunction(p)
        with mock.patch.object(os.path, "isjunction", isjunction, create=True):
            with self.assertRaises(RP.OutputRefused) as cm:
                _writer(o)
            self.assertIn("j, which is a junction", str(cm.exception))
            self.assertEqual(RP.check_mode_isolation(o, open_only=False, strict=True), o.resolve())
        st = os.lstat(o / "j")
        fake = types.SimpleNamespace(st_mode=st.st_mode, st_nlink=st.st_nlink, st_dev=st.st_dev, st_ino=st.st_ino,
                                     st_file_attributes=RP._REPARSE_POINT, st_reparse_tag=0)
        # refused: a name surrogate (junction or volume mount point, symbolic link, WSL link), a tag not known to keep
        # the file's own data (an app execution alias, an unknown one), no tag that can be read
        for tag, words in ((0xA0000003, "it stands for another path"), (0xA000000C, "it stands for another path"),
                           (0xA000001D, "it stands for another path"), (0x8000001B, "not one known to keep"),
                           (0x0000BEEF, "not one known to keep"), (0, "its reparse tag cannot be read")):
            fake.st_reparse_tag = tag
            kind = RP._link_kind(o / "j", fake)
            self.assertTrue(kind is not None and kind.startswith("a reparse point ("), (hex(tag), kind))
            self.assertIn(words, kind, hex(tag))
        # accepted: cloud-file placeholders (OneDrive Files On-Demand: CLOUD and CLOUD_1 .. CLOUD_F), WOF, Dedup
        for tag in (0x9000001A, 0x9000101A, 0x9000301A, 0x9000F01A, 0x80000017, 0x80000013):
            fake.st_reparse_tag = tag
            self.assertIsNone(RP._link_kind(o / "j", fake), hex(tag))
        # os.lstat traverses a reparse point that is not a name surrogate and reports no tag: the listing's own
        # record of the entry (FindFirstFile on Windows) gives it
        fake.st_reparse_tag = 0
        listed = types.SimpleNamespace(st_file_attributes=RP._REPARSE_POINT, st_reparse_tag=0x9000301A)
        self.assertIsNone(RP._link_kind(o / "j", fake, listed))
        listed.st_reparse_tag = 0xA0000003
        self.assertIn("it stands for another path", RP._link_kind(o / "j", fake, listed))
        real_lstat, top, j = os.lstat, o.resolve(), str((o / "j").resolve())

        def lstat(p, *a, **k):                                                    # (os.lstat itself is patched)
            return fake if os.fspath(p) == j else real_lstat(p, *a, **k)
        with mock.patch.object(RP.os, "lstat", lstat):
            with self.assertRaises(RP.OutputRefused) as cm:                       # no tag anywhere: fail closed
                RP._refuse_links_below(top, {})
            self.assertIn("which is a reparse point (its reparse tag cannot be read)", str(cm.exception))
            cloud = types.SimpleNamespace(st_file_attributes=RP._REPARSE_POINT, st_reparse_tag=0x9000001A)
            with mock.patch.object(RP, "_listed_stat", lambda entry: cloud):
                RP._refuse_links_below(top, {})                                   # the listing says: a placeholder
            fake.st_reparse_tag = 0xA000000C
            with self.assertRaises(RP.OutputRefused) as cm:
                RP._refuse_links_below(top, {})
            self.assertIn("reparse tag 0xa000000c: it stands for another path", str(cm.exception))
        self.assertIsNone(RP._link_kind(o / "j", real_lstat(o / "j")))
        _finish(_writer(o))                                                      # a plain folder: fine

    def test_a_rerun_into_a_synced_folder(self):
        # simulated: OneDrive Files On-Demand turns the files of an open --out into cloud-file placeholders
        # (FILE_ATTRIBUTE_REPARSE_POINT with IO_REPARSE_TAG_CLOUD_3; "always keep on this device" adds PINNED); os.lstat
        # reports the tag, or -- when it traversed the placeholder -- none, and the listing has it
        import types
        s = _fresh("synced")
        o = s / "OneDrive" / "Documents" / "trilingual-open"
        _open_folder(o)
        real_lstat, top = os.lstat, str(o.resolve())

        def placeholders(tag):
            def lstat(p, *a, **k):
                st = real_lstat(p, *a, **k)
                if not os.fspath(p).startswith(top + os.sep):
                    return st
                ns = types.SimpleNamespace(**{n: getattr(st, n) for n in dir(st) if n.startswith("st_")})
                ns.st_file_attributes, ns.st_reparse_tag = RP._REPARSE_POINT | 0x80000, tag
                return ns
            return lstat
        cloud = types.SimpleNamespace(st_file_attributes=RP._REPARSE_POINT | 0x80000, st_reparse_tag=0x9000301A)
        with mock.patch.object(RP.os, "lstat", placeholders(0x9000301A)):
            _finish(_writer(o))
        with mock.patch.object(RP.os, "lstat", placeholders(0)), \
                mock.patch.object(RP, "_listed_stat", lambda entry: cloud):
            _finish(_writer(o))
        with mock.patch.object(RP.os, "lstat", placeholders(0x9000301A)):
            self.assertEqual(_compare(o)[0], CLI.EXIT_OK)                           # the command line, the same
        with mock.patch.object(RP.os, "lstat", placeholders(0xA0000003)):         # a junction in its place: refused
            with self.assertRaises(RP.OutputRefused):
                _writer(o)

    def test_a_name_the_listing_shows_but_that_cannot_be_found(self):
        # simulated: on Windows a name ending in a dot or a space is listed, but looked up without the \\?\ form it
        # is another name (or none); the listing's name that lstat cannot find is refused, and on Windows such a
        # name is refused outright
        s = _fresh("trailing_dot")
        o = s / "O"
        (o / "sub").mkdir(parents=True)
        (o / "sub" / "notes.").write_bytes(b"zzsynthetic")
        real_lstat = os.lstat

        def lstat(p, *a, **k):
            if os.fspath(p).endswith("."):
                raise FileNotFoundError(2, "simulated: not found", os.fspath(p))
            return real_lstat(p, *a, **k)
        with mock.patch.object(RP.os, "lstat", lstat):
            with self.assertRaises(RP.OutputRefused) as cm:
                RP._refuse_links_below(o.resolve(), {})
        self.assertIn("notes. is listed but cannot be found by that name", str(cm.exception))
        with mock.patch.object(RP, "_on_windows", lambda: True), \
                mock.patch.object(RP, "_exact_path", lambda p, nt=None: os.fspath(p)):
            with self.assertRaises(RP.OutputRefused) as cm:
                RP._refuse_links_below(o.resolve(), {})
            self.assertIn("'notes.' in %s, a name that ends with a dot or a space" % (o / "sub").resolve(),
                          str(cm.exception))
            os.rename(o / "sub" / "notes.", o / "sub" / "notes ")
            with self.assertRaises(RP.OutputRefused):
                RP._refuse_links_below(o.resolve(), {})
        os.unlink(o / "sub" / "notes ")
        RP._refuse_links_below(o.resolve(), {})
        # the \\?\ form (simulated spelling): every name is looked up exactly as listed
        self.assertEqual(RP._exact_path("C:\\Users\\someone\\out\\x.", nt=True), "\\\\?\\C:\\Users\\someone\\out\\x.")
        self.assertEqual(RP._exact_path("C:/Users/someone/out", nt=True), "\\\\?\\C:\\Users\\someone\\out")
        self.assertEqual(RP._exact_path("\\\\server\\share\\out", nt=True), "\\\\?\\UNC\\server\\share\\out")
        self.assertEqual(RP._exact_path("\\\\?\\C:\\out", nt=True), "\\\\?\\C:\\out")
        self.assertEqual(RP._exact_path("/home/someone/out", nt=False), "/home/someone/out")

    def test_a_mount_point_below_an_open_output(self):
        # the mount table (simulated): a mount point below an open --out is refused, whatever is mounted there; one
        # at --out itself, above it or beside it is not.  Without a mount table, a folder on another device than
        # the folder it lies in (simulated)
        import types
        s = _fresh("links_mount")
        o = s / "O"
        (o / "sub" / "m").mkdir(parents=True)
        top = o.resolve()
        for mounts, refused in (([str(top / "sub" / "m")], True), ([str(top / "sub")], True), ([str(top)], False),
                                ([str(s.resolve()), "/"], False), ([str(top) + "-beside"], False)):
            with mock.patch.object(RP, "_mount_points", lambda m=mounts: list(m)):
                if refused:
                    with self.assertRaises(RP.OutputRefused, msg=mounts) as cm:
                        RP.check_mode_isolation(o, open_only=True, strict=True)
                    self.assertIn("holds %s, which is a mount point" % mounts[0], str(cm.exception))
                    self.assertEqual(RP.check_mode_isolation(o, open_only=False, strict=True), top)   # local: fine
                else:
                    self.assertEqual(RP.check_mode_isolation(o, open_only=True, strict=True), top, mounts)
        with mock.patch.object(RP, "_mount_points", lambda: [str(top / "SUB" / "m")]), \
                mock.patch.object(RP, "_case_insensitive_fs", lambda p: True):    # case ignored: the same folder
            with self.assertRaises(RP.OutputRefused):
                RP.check_mode_isolation(o, open_only=True, strict=True)
        # /proc/self/mountinfo: the fifth field, octal escapes decoded
        mi = s / "mountinfo"
        mi.write_bytes(b"22 1 8:1 / / rw - ext4 /dev/sda1 rw\n"
                       b"36 22 8:1 /zz /mnt/with\\040space\\134x rw shared:1 - ext4 /dev/sda1 rw\n")
        with mock.patch.object(RP, "_MOUNTINFO", str(mi)):
            self.assertEqual(RP._mount_points(), ["/", "/mnt/with space\\x"])
        with mock.patch.object(RP, "_MOUNTINFO", str(s / "missing")):
            self.assertIsNone(RP._mount_points())
        real_lstat, m = os.lstat, str((o / "sub" / "m").resolve())

        def lstat(p, *a, **k):
            st = real_lstat(p, *a, **k)
            if os.fspath(p) != m:
                return st
            ns = types.SimpleNamespace(**{n: getattr(st, n) for n in dir(st) if n.startswith("st_")})
            ns.st_dev = st.st_dev + 1
            return ns
        with mock.patch.object(RP, "_mount_points", lambda: None), mock.patch.object(RP.os, "lstat", lstat):
            with self.assertRaises(RP.OutputRefused) as cm:
                RP.check_mode_isolation(o, open_only=True, strict=True)
            self.assertIn("which is a mount point (another device than the folder it lies in)", str(cm.exception))
        with mock.patch.object(RP, "_mount_points", lambda: None):
            self.assertEqual(RP.check_mode_isolation(o, open_only=True, strict=True), top)

    def test_an_input_reached_by_another_path_below_out(self):
        s = _fresh("links_identity")
        o, t = s / "O", s / "T"
        (o / "m").mkdir(parents=True)
        t.mkdir()
        (t / "zz-input.tsv").write_text("zz\n", encoding="utf-8")
        ident = (os.stat(o / "m").st_dev, os.stat(o / "m").st_ino)               # simulated: O/m is T, mounted
        with self.assertRaises(RP.OutputRefused) as cm:
            RP._refuse_links_below(o.resolve(), {ident: t})
        self.assertIn("which is %s, an input of this run, by another path" % t, str(cm.exception))
        self.assertEqual(set(RP._input_identities([t, s / "missing", None, ""]).values()), {t})
        (s / "C").mkdir()
        (s / "C" / RP.BRIDGE_CACHE_NAME).write_bytes(b"zz")
        self.assertEqual(RP._input_identities([s / "C"]), {})                    # a folder holding only caches
        unshare = shutil.which("unshare")
        if not (hasattr(os, "geteuid") and os.geteuid() == 0 and unshare):
            return                                                               # (a real bind mount needs root)
        probe = ("import sys; from studio.trilingual import report as RP\n"
                 "for table in ('mountinfo', 'not listed'):\n"
                 "    if table == 'not listed':\n"
                 "        RP._mount_points = lambda: []\n"
                 "    try:\n"
                 "        RP.ReportWriter(sys.argv[1], True, inputs=[sys.argv[2]], claims=['compare:psalms'])\n"
                 "        print('RESULT accepted')\n"
                 "    except RP.OutputRefused as exc:\n"
                 "        print('RESULT refused ' + str(exc))\n")
        script = 'mount --bind "$1" "$2" 2>/dev/null || { echo NOMOUNT; exit 0; }; "$3" -B -c "$4" "$5" "$1"'
        r = subprocess.run([unshare, "-m", "sh", "-c", script, "sh", str(t), str(o / "m"), sys.executable, probe,
                            str(o)], env=_env_clean(), capture_output=True, text=True, timeout=120, cwd=str(ROOT))
        lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("RESULT ", "NOMOUNT"))]
        if lines and lines[0] == "NOMOUNT":
            return                                                               # bind mounts not allowed here
        self.assertEqual(len(lines), 2, (r.returncode, r.stdout, r.stderr))
        self.assertIn("RESULT refused %s holds %s, which is a mount point" % (o.resolve(), (o / "m").resolve()),
                      lines[0])
        self.assertTrue(lines[1].startswith("RESULT refused"), lines)          # a mount table that does not list it
        self.assertIn("an input of this run, by another path", lines[1])
        # a sub-folder of the input, and an unrelated folder, bind-mounted below --out: mount points all the same
        (t / "sub").mkdir()
        (s / "other").mkdir()
        for src in (t / "sub", s / "other"):
            r = subprocess.run([unshare, "-m", "sh", "-c", script, "sh", str(src), str(o / "m"), sys.executable, probe,
                                str(o)], env=_env_clean(), capture_output=True, text=True, timeout=120, cwd=str(ROOT))
            lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("RESULT ", "NOMOUNT"))]
            self.assertTrue(lines, (r.returncode, r.stdout, r.stderr))
            self.assertIn("which is a mount point", lines[0], src)

    def test_the_library_writer_of_version_records_may_ask_for_these_rules(self):
        # versions.registry.write_records would call check_mode_isolation(out, open_only, local_material=open_only)
        s = _fresh("records_hook")
        f = s / "F"
        (f / "records" / "old").mkdir(parents=True)
        (f / "records" / "old" / "Vulgate_HebPs.zip").write_bytes(b"zzsynthetic download")   # below it, by its name
        data = b"zzsynthetic module zip download\n"
        (f / "psalter.bin").write_bytes(data)                                   # above it: a copy, by its bytes
        for pinned in (False, True):
            if pinned:
                shutil.rmtree(f / "records" / "old")
            with _pinned_as((data, "Vulgate_HebPs.zip")) if pinned else nullcontext():
                self.assertEqual(RP.check_mode_isolation(f / "records", open_only=True), (f / "records").resolve())
                with self.assertRaises(RP.OutputRefused, msg=pinned) as cm:
                    RP.check_mode_isolation(f / "records", open_only=True, local_material=True)
                self.assertIn("download Vulgate_HebPs.zip" if pinned else "a download of `versions fetch`",
                              str(cm.exception))
                self.assertEqual(RP.check_mode_isolation(f / "records", open_only=False, local_material=True),
                                 (f / "records").resolve())
        self.assertEqual(RP.check_mode_isolation(f / "records", open_only=True, local_material=True),
                         (f / "records").resolve())                           # a name above is no provenance
        o = s / "O"                                                              # a run's own records: same mode
        _open_folder(o)
        self.assertEqual(RP.check_mode_isolation(o / RP.VERSION_RECORDS_DIR, open_only=True, local_material=True),
                         (o / RP.VERSION_RECORDS_DIR).resolve())
        if _can_symlink():
            (o / "versions" / "records").mkdir(parents=True)
            os.symlink(s / "nowhere", o / "versions" / "records" / "x.json")
            with self.assertRaises(RP.OutputRefused):
                RP.check_mode_isolation(o / RP.VERSION_RECORDS_DIR, open_only=True, local_material=True)


# =====================================================================================================
# Markdown wording of the apparatus lexical relation (statistical; function words reported)
# =====================================================================================================

def _apparatus_unit(relation, function_words_differ, **extra):
    """A Greek apparatus unit with the compare fields the renderers read (synthetic readings)."""
    u = {"source_ref": [9, 1], "variant_type": "lexical substitution", "lexical_relation": relation,
         "difference_confirmed": True if relation == "different" else None,
         "function_words_differ": function_words_differ,
         "readings": [{"role": "lemma", "reading": "zzlemma", "witnesses": ["B"], "lemmas": ["zzalpha"],
                       "unresolved_tokens": [], "distinct_lemmas": []},
                      {"role": "variant", "reading": "zzvariant", "witnesses": ["A"], "lemmas": ["zzalpha"],
                       "unresolved_tokens": [], "distinct_lemmas": []}]}
    u.update(extra)
    return u


def _apparatus_row(units):
    return {"kind": "saints_verse", "book": "psalms", "chapter": 9, "verse": 1, "langs": {}, "pairs": {},
            "signals": [], "latin_follows": {"status": "computed", "summary": {"verdict": "no_divergence"}},
            "apparatus": {"units": units}, "keyed_apparatus": [], "versions": []}


class TestWriterFiles(unittest.TestCase):
    """How the writer puts its files in place: atomically (``_write_file``), what a killed run leaves, the record
    ledger in the summary's sizes, the writer's scope after a failed book."""

    def test_files_are_written_atomically(self):
        out = _fresh("atomic") / "out"
        _open_folder(out)
        temps = lambda: [r for r in _tree(out) if RP._WRITER_TEMP.fullmatch(r.rsplit("/", 1)[-1])]   # noqa: E731
        self.assertEqual(temps(), [])                                           # no temporary file left
        before = (out / MD9).read_bytes()
        w = _writer(out, claims=("compare:psalms:9",))
        w.scope = "compare:psalms:9"
        with mock.patch.object(RP.os, "replace", side_effect=OSError(28, "No space left on device (simulated)")):
            with self.assertRaises(OSError):
                w.write_text(MD9, "# nine, rewritten", "compare_chapter_md")
            with self.assertRaises(OSError):
                w.write_marker()
        self.assertEqual((out / MD9).read_bytes(), before)                     # the old file, whole
        self.assertEqual(temps(), [])                                           # and no temporary file
        taken = out / RP._temp_name("y.bin")                                    # a name taken: the next one
        taken.write_bytes(b"zz old")
        RP._write_file(out / "y.bin", b"zz new")
        self.assertEqual(((out / "y.bin").read_bytes(), taken.read_bytes()), (b"zz new", b"zz old"))
        self.assertEqual(sorted(p.name for p in out.iterdir() if RP._WRITER_TEMP.fullmatch(p.name)), [taken.name])
        taken.unlink()
        (out / "y.bin").unlink()

    def test_temporary_names_are_short_and_never_products(self):
        # the temporary name is '.~<8 hex digits>.tmp' (14 characters) whatever the product: a temporary path is no
        # longer than the product's own when the product's name is longer (on Windows, without long-path support, a
        # path of 260 characters or more cannot be opened), and no longer than the run marker's path in the root
        names = {Path(r).name for r in (MD9, MD10, SUMMARY_JSON, QUOT_MD, RP.QUOTATIONS_JSON, RP.SUMMARY_NAME,
                                        RP.RUN_MARKER, RP.LOCAL_MARKER, RP.VERSIONS_JSON, RP.VERSIONS_MD,
                                        RP.BRIDGE_JSON, RP.BRIDGE_MD, RP.WITNESS_JSON, RP.WITNESS_MD,
                                        RP.RECORD_LEDGER_REL, RP.english_rel("joel", "md"))}
        for name in sorted(names) + [RP.MANIFEST_NAME, "a.md"]:
            for n in (0, 1, RP._TEMP_NAMES - 1):
                t = RP._temp_name(name, n)
                self.assertTrue(RP._WRITER_TEMP.fullmatch(t), t)
                self.assertEqual(len(t), 14, t)
                self.assertFalse(RP.is_product_rel(t))
                self.assertFalse(RP.is_product_rel("summary/" + t))
                self.assertFalse(RP.is_product_rel(PS_DIR + "/" + t))
            if name != RP.MANIFEST_NAME and name != "a.md":
                self.assertGreaterEqual(len(name), 14, name)                    # every product name but manifest.json
        self.assertLess(len(RP.MANIFEST_NAME), len(RP.RUN_MARKER))              # (the marker beside it is longer)
        self.assertEqual(RP._temp_name("Ruth_01_Trilingual.md"), RP._temp_name("RUTH_01_TRILINGUAL.MD"))
        self.assertEqual(len({RP._temp_name("x.md", n) for n in range(RP._TEMP_NAMES)}), RP._TEMP_NAMES)
        self.assertIsNone(RP._WRITER_TEMP.fullmatch(".~ABCDEF12.tmp"))         # (lower-case hex only)
        self.assertTrue(RP.is_product_rel("summary/x.json.tmp-4242"))          # another name under a product folder:
        #                                                                        a product, as before this writer

    def test_windows_retries_a_move_a_scanner_holds_up(self):
        # simulated: Windows refuses os.replace while a virus scanner or the indexer holds the target open; elsewhere
        # (os.name forced to 'posix', so the test holds on native Windows too) the error is raised at once
        d = _fresh("replace_retry")
        real, calls, waits = os.replace, [], []

        def busy(src, dst):
            calls.append(dst)
            if len(calls) < 3:
                raise PermissionError(13, "simulated: in use by another process", str(dst))
            return real(src, dst)
        with mock.patch.object(RP.os, "replace", busy), mock.patch.object(RP.os, "name", "nt"), \
                mock.patch.object(RP.time, "sleep", waits.append):
            RP._write_file(d / "a.md", b"zz")
        self.assertEqual(((d / "a.md").read_bytes(), len(calls), waits), (b"zz", 3, [0.05, 0.1]))
        calls.clear()
        with mock.patch.object(RP.os, "replace", busy), mock.patch.object(RP.os, "name", "posix"), \
                mock.patch.object(RP.time, "sleep", waits.append):              # elsewhere: raised at once
            with self.assertRaises(PermissionError):
                RP._write_file(d / "b.md", b"zz")
        self.assertEqual((len(calls), waits, sorted(p.name for p in d.iterdir())), (1, [0.05, 0.1], ["a.md"]))

    def test_a_rewrite_keeps_permissions_and_refuses_a_read_only_file(self):
        # a rewrite is a new file moved into place: it is given the permission bits of the file it replaces (on
        # Windows the read-only attribute is the only one); a file made read-only is refused, not replaced -- before
        # anything is written when it is a file of the run's scopes (or one every run rewrites), else when it is
        # reached.  (Owners and ACLs are not carried over.)
        out = _fresh("perms") / "out"
        _open_folder(out)
        md9 = out / MD9
        if os.name != "nt":
            os.chmod(md9, 0o640)
            w = _writer(out, claims=("compare:psalms:9",))
            w.scope = "compare:psalms:9"
            w.write_text(MD9, "# nine, again", "compare_chapter_md")
            _finish(w)
            self.assertEqual(stat.S_IMODE(os.stat(md9).st_mode), 0o640)
            # the temporary file is never more open than the file it replaces, not even while it is written
            os.chmod(md9, 0o600)
            seen, real_replace, written = [], RP._replace, md9.read_bytes()

            def spy(src, dst):
                seen.append(stat.S_IMODE(os.stat(src).st_mode))
                return real_replace(src, dst)
            real_umask = os.umask(0o022)
            try:
                with mock.patch.object(RP, "open", lambda f, *a, **k: (
                        seen.append(stat.S_IMODE(os.fstat(f).st_mode)) if isinstance(f, int) else None,
                        open(f, *a, **k))[1], create=True), mock.patch.object(RP, "_replace", spy):
                    RP._write_file(md9, b"# nine, private")
            finally:
                os.umask(real_umask)
            self.assertEqual(seen, [0o600, 0o600])                              # as created, and before the move
            self.assertEqual(stat.S_IMODE(os.stat(md9).st_mode), 0o600)
            md9.write_bytes(written)                                            # (as the run marker lists it)
            os.chmod(md9, 0o640)
        before = _tree(out)
        os.chmod(md9, stat.S_IREAD)                                             # read-only (Windows: the attribute)
        try:
            self.assertTrue(RP._read_only(md9))
            with self.assertRaises(RP.OutputRefused) as cm:
                _writer(out, claims=("compare:psalms:9",))
            self.assertIn("1 file(s) this run would rewrite or remove are read-only (%s)" % MD9, str(cm.exception))
            self.assertIn("(nothing was written)", str(cm.exception))
            self.assertEqual(_tree(out), before)
            _finish(_writer(out, claims=("compare:psalms:10",)))                # another scope: not touched
            with self.assertRaises(RP.OutputRefused) as cm:                     # reached by the writer itself
                RP._write_file(md9, b"zz")
            self.assertIn("is read-only, and a run replaces the files it writes", str(cm.exception))
            self.assertEqual(md9.read_bytes(), before[MD9])
        finally:
            os.chmod(md9, stat.S_IREAD | stat.S_IWRITE)
        self.assertFalse(RP._read_only(md9))
        w = _writer(out, claims=("compare:psalms:9",))
        w.scope = "compare:psalms:9"
        w.write_text(MD9, "# nine, writable again", "compare_chapter_md")
        _finish(w)

    def test_what_a_killed_run_left_in_its_output_folder(self):
        # a hard kill between writing a temporary file and moving it into place leaves that file ('.~<hex>.tmp'):
        # never a product (no unlisted product, not counted, not listed).  One the run marker shows to be this tool's
        # (the temporary name of a file it lists, in that file's folder) is removed by the next run; any other is
        # refused, named, and left as it is; an open run also checks its bytes and what it says (a cut gzip one is
        # refused with the advice to delete it, a local-only one as local-only)
        out = _fresh("killed") / "out"
        _open_folder(out)
        left = out / PS_DIR / RP._temp_name(Path(MD9).name, 3)
        left.write_bytes(b"# nine, half")
        top = out / RP._temp_name(RP.RUN_MARKER)
        top.write_bytes(b'{"schema": "zz')
        rel = left.relative_to(out).as_posix()
        self.assertFalse(RP.is_product_rel(rel))
        self.assertNotIn(rel, RP.product_files(out))
        self.assertNotIn("other", RP.output_sizes(out))
        w = _writer(out, claims=())                                            # accepted: the marker shows them
        self.assertTrue(left.exists() and top.exists())                        # (nothing removed before the end)
        _finish(w)
        self.assertFalse(left.exists() or top.exists())
        self.assertEqual(json.loads((out / RP.RUN_MARKER).read_text(encoding="utf-8"))["files"],
                         json.loads(json.dumps(w.marker_files())))
        stray = out / PS_DIR / ".~0123abcd.tmp"                                 # named for no file the marker lists
        self.assertNotIn(stray.name, {RP._temp_name(Path(r).name, n) for r in RP.product_files(out)
                                      for n in range(RP._TEMP_NAMES)})
        local = _fresh("killed_local") / "out"                                 # a local folder: the same rule
        _open_folder(local, open_only=False)
        for folder, where in ((out, stray), (out, out / "summary" / RP._temp_name(Path(MD9).name)),
                              (local, local / RP._temp_name("zz-unlisted.md"))):
            where.write_bytes(b"# zz synthetic")
            before = _tree(folder)
            with self.assertRaises(RP.OutputRefused, msg=where) as cm:
                _writer(folder, folder == out, claims=())
            self.assertIn("holds 1 temporary file(s) of this writer that a run which did not finish left, or files "
                          "named like them (%s)" % where.relative_to(folder).as_posix(), str(cm.exception))
            self.assertIn("so they are not removed -- delete them", str(cm.exception))
            self.assertEqual(_tree(folder), before)
            where.unlink()
        first = _fresh("killed_first") / "out"                                 # a first run killed before its marker
        first.mkdir()
        (first / RP._temp_name(Path(MD9).name)).write_bytes(b"# nine")
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(first, claims=())
        self.assertIn("its run marker does not show which file each was for", str(cm.exception))
        cut = out / RP._temp_name(Path(RP.QUOTATIONS_JSON).name)               # (not in its product's folder)
        cut.write_bytes(RP.gzip_bytes(b'{"open_only": true, "rows": [1, 2, 3]}\n')[:-9])
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(out, claims=())
        self.assertIn("which holds %s: an archive (or a file that starts like one) whose contents cannot be read in "
                      "full" % cut.resolve(), str(cm.exception))
        self.assertIn("or delete it, a temporary file a run that did not finish left", str(cm.exception))
        cut.write_bytes(RP.gzip_bytes(json.dumps({"distribution": "local_only"}).encode()))
        with self.assertRaises(RP.OutputRefused) as cm:                        # and what it says counts
            _writer(out, claims=())
        self.assertIn("says it holds local-only material", str(cm.exception))
        cut.unlink()
        # a kill in the middle of writing a .json.gz product: the temporary file the marker shows to be this tool's
        # (in the product's folder) is a cut gzip; the rerun is not refused for that, and removes it at its end
        gz = out / RP.QUOTATIONS_JSON
        own = gz.with_name(RP._temp_name(gz.name))
        own.write_bytes(gz.read_bytes()[:len(gz.read_bytes()) // 2])
        w = _writer(out, claims=())
        self.assertTrue(own.exists())
        _finish(w)
        self.assertFalse(own.exists())
        # what it holds still counts: the temporary name of a listed product does not pass a download
        eb = b"zz synthetic saints english\n" * 9
        with _pinned_as((eb, "english/joel/Joel.txt")):
            for data, words in ((gzip.compress(eb), "an archive holding its decompressed bytes (the bytes of "
                                                    "english/joel/Joel.txt)"),
                                (b"7z\xbc\xaf\x27\x1c\x00\x04zz", "it is a 7-Zip archive")):
                own.write_bytes(data)
                with self.assertRaises(RP.OutputRefused) as cm:
                    _writer(out, claims=())
                self.assertIn(words, str(cm.exception))
                self.assertTrue(own.exists())
        # only a gzip stream cut short that holds the start of a JSON text (or nothing yet) is passed over
        whole = RP.gzip_bytes(b'{"open_only": true}\n' * 99)
        for data, cut in ((whole[:len(whole) // 2], True), (whole[:10], True), (whole, False), (whole + b"zz", False),
                          (RP.gzip_bytes(eb)[:40], False), (b"zz", False)):
            own.write_bytes(data)
            self.assertEqual(RP._cut_json_gzip(own), cut, len(data))
        own.write_bytes(RP.gzip_bytes(eb)[:40])                               # a cut gzip of something else
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(out, claims=())
        self.assertIn("whose contents cannot be read in full", str(cm.exception))
        self.assertTrue(own.exists())
        own.unlink()

    def test_the_summary_counts_the_record_ledger_on_its_own(self):
        out = _fresh("sizes")
        for rel, data in ((RP.RECORD_LEDGER_REL, b"{}\n"), (RP.VERSIONS_MD, b"# zz\n"),
                          ("versions/records/zz.json", b"{}\n")):
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            (out / rel).write_bytes(data)
        self.assertEqual(RP.output_sizes(out), {"record ledger (json)": {"files": 1, "bytes": 3},
                                                "version records (json)": {"files": 1, "bytes": 3},
                                                "versions summary": {"files": 1, "bytes": 5}})

    def test_a_failed_book_leaves_the_writers_scope_as_it_was(self):
        out = _fresh("scope") / "out"
        w = _writer(out, claims=("compare:psalms", "compare:psalms:*"))
        w.scope = "zz-before"
        for whole in (True, False):
            with mock.patch.object(RP, "chapter_markdown", side_effect=RuntimeError("zz simulated")):
                with self.assertRaises(RuntimeError):
                    RP.write_compare_book(w, {"book": "psalms", "chapters": [{"chapter": 9}]}, parameters={},
                                          whole_book=whole)
            self.assertEqual(w.scope, "zz-before", whole)


class TestApparatusWording(unittest.TestCase):

    def test_unit_lines_say_lemmas_function_words_and_statistical(self):
        lines = RP._apparatus_lines({"units": [
            _apparatus_unit("same", True), _apparatus_unit("same", False),
            _apparatus_unit("different", True, difference_confirmed=False), _apparatus_unit("undetermined", False)]})
        self.assertIn("the lexical relation of the readings and the Hebrew / Latin support are statistical", lines[0])
        self.assertIn("· same lemmas; function words differ: lemma *zzlemma*", lines[1])
        self.assertIn("· same lemmas: lemma *zzlemma*", lines[2])
        # the unit line names no basis of its own (which lemmas count is the one ``lexical_basis`` rule)
        self.assertNotIn("content lemmas", "\n".join(lines))
        self.assertNotIn("resolved lemmas", "\n".join(lines))
        self.assertIn("different lemmas (not confirmed: an unresolved word may account for it); function words "
                      "differ:", lines[3])
        self.assertIn("lexical relation undetermined: ", lines[4])        # whatever the basis sets aside
        self.assertNotIn("function words", lines[4])

    def test_summary_defines_the_relation_and_counts_function_word_differences(self):
        units = [_apparatus_unit("same", True), _apparatus_unit("same", False), _apparatus_unit("different", True)]
        st = RP.compare_stats({"book": "psalms", "chapters": [{"chapter": 9, "rows": [_apparatus_row(units)]}]})
        self.assertEqual(st["apparatus"]["lexical_relation"], {"different": 1, "same": 2})
        self.assertEqual(st["apparatus"][RP.SAME_FUNCTION_WORDS_DIFFER], 1)   # `same` units only
        sec = {"compare-21-psalms": {"data": dict(st, whole_book=True, chapters_written=[9])}}
        text = RP.summary_markdown(sec)
        line = [x for x in text.splitlines() if x.startswith("Apparatus units by lexical relation")][0]
        # one rule in the Markdown and in the JSON: the summary quotes the text every unit records as lexical_basis
        from studio.trilingual import compare as CMP
        self.assertIn("statistical, on the basis every unit records as `lexical_basis`: %s; " % CMP.LEXICAL_BASIS, line)
        self.assertEqual(line.count(CMP.LEXICAL_BASIS), 1)
        self.assertIn(RP.LEXICAL_RELATION_TERMS, line)
        self.assertIn("may still differ (`function words differ`)", line)
        self.assertNotIn("nothing unresolved", line)
        with mock.patch.object(CMP, "LEXICAL_BASIS", "zzsynthetic basis"):          # derived, never restated
            self.assertIn("`lexical_basis`: zzsynthetic basis; `same` =", RP.summary_markdown(sec))
        self.assertIn("same 2 · different 1 · undetermined 0 (`same` units whose function words differ: 1)", line)
        self.assertNotIn(RP.SAME_FUNCTION_WORDS_DIFFER, text)                # not listed as a unit count
        # a section written before the count existed: its book is named, the count is not guessed
        old = json.loads(json.dumps(st))
        del old["apparatus"][RP.SAME_FUNCTION_WORDS_DIFFER]
        old["book"] = "ruth"
        sec["compare-08-ruth"] = {"data": dict(old, whole_book=True, chapters_written=[1])}
        self.assertIn("same 4 · different 2 · undetermined 0 (`same` units whose function words differ: 1; not "
                      "counted for ruth)", RP.summary_markdown(sec))
        del sec["compare-21-psalms"]
        text = RP.summary_markdown(sec)
        self.assertIn("same 2 · different 1 · undetermined 0\n", text + "\n")


if __name__ == "__main__":
    unittest.main()
