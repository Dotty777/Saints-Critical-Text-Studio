"""Tests for the trilingual layer's command line, writers and manifests (``studio/trilingual/cli.py``,
``report.py``, ``manifest.py`` and ``__main__.py``; the entry point is ``python -m studio.trilingual``).

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported (AGENTS.md invariant 1).  Groups:

* helpers and renderers: label scrubbing, the apparatus lexical relation (field contract), Markdown of
  undetermined coverage / pair findings / Latin follows, ``differ_minor`` numbers, keyed provenance and
  ``excluded_from_open_output`` rows, and the summary counts;
* the run marker (``report.RUN_MARKER``): mode and digests, refusals (other mode, legacy markerless output,
  unlisted or changed files), stale files removed only when unchanged, the version records written through
  ``versions.registry.write_records``;
* synthetic: chapter exports (Psalms 9-11 in three languages and a Greek Psalms 39 mixing open and
  local-only witnesses) and a small Concordance pack written by ``tests/trilingual_fixtures.py`` into
  temporary folders; the CLI is run in-process (``cli.main``) and as a subprocess (``python -m
  studio.trilingual``): files, per-chapter JSON of ``compare --chapter``, the licence gate, refusals and exit
  codes, the TVTMS opinion (on by default; ``--no-tvtms-opinion``), determinism (two runs with different hash
  seeds give the same canonical content -- decompressed, JSON re-serialised, compared by sha256 -- apart from
  ``manifest.json``), portable paths in every output, no ``studio.db`` anywhere, the engine never imported;
* real data: the committed chapter exports and Concordance pack of this checkout for Ruth and Psalms 9-10
  (skipped when absent).  Exact counts are asserted only when the inputs equal the pinned public snapshot
  (``trilingual_fixtures.require_public_snapshot``); invariants run on any exports.  The bridge and the
  lemmatizer are built once into a temporary folder (about a minute), or into ``CTS_TRILINGUAL_TEST_CACHE``
  when that names a folder outside the repository.

Run:  python3 -B -m unittest tests.test_trilingual_cli -v
"""

from __future__ import annotations

import gzip
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

_SANDBOX = tempfile.mkdtemp(prefix="cts_trilingual_cli_tests_")
os.environ.setdefault("CTS_DATA_DIR", os.path.join(_SANDBOX, "data"))
os.environ.setdefault("CTS_OUTPUT_ROOT", os.path.join(_SANDBOX, "out"))

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import trilingual_fixtures as fx  # noqa: E402

from studio import catalog  # noqa: E402
from studio.exporter import KNOWN_TIER5_SIGLA  # noqa: E402
from studio.trilingual import cli as CLI  # noqa: E402
from studio.trilingual import manifest as M  # noqa: E402
from studio.trilingual import report as RP  # noqa: E402

PS = fx.FIXTURE_BOOKS["psalms"][0]
PS_DIR = "03_Wisdom/21_Psalms"
LOCAL_TEXTS = ("tier five words", "nc words", "nd words", "no licence words", "undescribed words")

ENGLISH_PSALMS = """PSALMS — SYNTHETIC SAINTS ENGLISH (TEST FIXTURE)
1 January 2026
Synthetic header line for the test fixture.


PSALMS 9

9:1 grc psalms nine one in English.
9:2 grc psalms nine two in English.
9:3 grc psalms nine three in English.
"""


def _env_clean() -> dict:
    """The environment for subprocesses: this process's, without any trilingual input variables."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("CTS_TRILINGUAL_")}
    env["PYTHONPATH"] = str(ROOT) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    env.pop("PYTHONHASHSEED", None)
    return env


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
    if p.suffix == ".gz":
        data = gzip.decompress(data)
    return data.decode("utf-8", errors="replace")


def _all_text(out: Path) -> str:
    return "\n".join(_read_any(p) for p in sorted(out.rglob("*")) if p.is_file())


def _tree_bytes(out: Path, skip=("manifest.json",)) -> dict:
    return {p.relative_to(out).as_posix(): p.read_bytes() for p in sorted(out.rglob("*"))
            if p.is_file() and p.name not in skip}


def _canonical(rel: str, data: bytes) -> str:
    """sha256 of a file's canonical content: gzip decompressed, JSON re-serialised with sorted keys, the run
    marker without its digests (they hash the gzip bytes); never the gzip bytes themselves."""
    if rel.endswith(".gz"):
        data = gzip.decompress(data)
    if rel.endswith((".json", ".json.gz")):
        obj = json.loads(data.decode("utf-8"))
        if rel == RP.RUN_MARKER:
            obj["files"] = [{k: v for k, v in e.items() if k != "sha256"} for e in obj["files"]]
        data = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(data).hexdigest()


def _canonical_tree(out: Path, skip=("manifest.json",)) -> dict:
    return {rel: _canonical(rel, b) for rel, b in _tree_bytes(out, skip).items()}


#: Absolute paths in serialised text: POSIX roots, Windows drive letters (raw or JSON-escaped), UNC shares.
_POSIX_ABS = re.compile(r"(?<![\w.:<>/~-])/(?:home|tmp|Users|root|var|private|mnt|opt|usr|etc|srv|Volumes|workspace)/")
_DRIVE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:(?:/|\\)")
_UNC = re.compile(r"\\{2,}[A-Za-z0-9._$-]+\\")


def _abs_path_hits(out: Path, needles=()) -> list:
    """(file, match) for every absolute path (POSIX, drive letter, UNC) or given folder found in any file
    under ``out`` (gzip decompressed)."""
    folders = {str(x) for x in needles if x and str(x) not in ("/", ".")}
    folders |= {f.replace("\\", "/") for f in folders}
    try:
        home = str(Path.home())
        if len(home) > 1:
            folders.add(home)
    except (RuntimeError, OSError, KeyError):
        pass
    hits = []
    for p in sorted(out.rglob("*")):
        if not p.is_file():
            continue
        text = _read_any(p)
        rel = p.relative_to(out).as_posix()
        for rx in (_POSIX_ABS, _DRIVE, _UNC):
            for m in rx.finditer(text):
                hits.append((rel, text[max(0, m.start() - 30):m.end() + 30]))
        for f in folders:
            if f in text:
                hits.append((rel, f))
    return hits


def _pack_world(pack_dir: Path) -> None:
    """Three lemmas per language filed under Psalms 9 verses (Saints anchors)."""
    posts = {1: [fx.anchor(PS, 9, v) for v in range(1, 11)], 2: [fx.anchor(PS, 9, v) for v in range(5, 16)],
             3: [fx.anchor(PS, 9, v) for v in range(12, 21)]}
    fx.write_pack(pack_dir, {lang: (fx.synthetic_lemmas(code), posts) for lang, code in fx.PACK_CODES.items()})


class World:
    """The synthetic exports / pack / English folders, built once for the module."""
    base: Path
    exports: Path
    pack: Path
    english: Path
    cache: Path

    @classmethod
    def build(cls) -> None:
        cls.base = Path(tempfile.mkdtemp(prefix="world_", dir=_SANDBOX))
        cls.exports = cls.base / "exports"
        fx.psalms_9_10_tree(cls.exports, skip=[("latin", 9, 5)])
        fx.write_chapter(cls.exports, fx.gate_chapter_payload())
        cls.pack = cls.base / "pack"
        _pack_world(cls.pack)
        cls.english = cls.base / "english"
        cls.english.mkdir()
        (cls.english / "Psalms.txt").write_text(ENGLISH_PSALMS, encoding="utf-8")
        cls.cache = cls.base / "cache"

    @classmethod
    def args(cls, *extra, cache=True):
        a = ["--exports-root", cls.exports, "--pack-dir", cls.pack, "--quiet"]
        if cache:
            a += ["--cache-dir", cls.cache]
        return a + list(extra)


def setUpModule() -> None:
    World.build()


def tearDownModule() -> None:
    shutil.rmtree(_SANDBOX, ignore_errors=True)


def _out(name: str) -> Path:
    return Path(tempfile.mkdtemp(prefix=name + "_", dir=_SANDBOX)) / "out"


# =====================================================================================================
# writers and helpers
# =====================================================================================================

class TestReportHelpers(unittest.TestCase):

    def test_md_cell_escapes_pipes_and_newlines(self):
        self.assertEqual(RP.md_cell("a|b\nc"), "a\\|b<br>c")
        self.assertEqual(RP.md_cell(None), "")

    def test_gzip_is_deterministic(self):
        a = RP.gzip_bytes(b"x" * 1000)
        b = RP.gzip_bytes(b"x" * 1000)
        self.assertEqual(a, b)
        self.assertEqual(gzip.decompress(a), b"x" * 1000)
        self.assertEqual(a[4:8], b"\0\0\0\0")            # mtime 0

    def test_strip_volatile(self):
        d = {"seconds": 1.2, "a": [{"seconds": 3, "b": 1}], "index": {"seconds_for_whole_run": 4}, "c": 2}
        self.assertEqual(RP.strip_volatile(d), {"a": [{"b": 1}], "c": 2})

    def test_paths_follow_the_export_convention(self):
        self.assertEqual(RP.chapter_md_rel("psalms", 9), PS_DIR + "/21_Psalms_09_Trilingual.md")
        self.assertEqual(RP.book_json_rel("psalms"), PS_DIR + "/21_Psalms_Trilingual.json.gz")
        self.assertEqual(RP.english_rel("ruth", "md"), "english/02_Judgement/08_Ruth/08_Ruth_English_Check.md")

    def test_output_dir_rules(self):
        with self.assertRaises(RP.OutputRefused):
            RP.check_output_dir(ROOT / "data" / "x")
        with self.assertRaises(RP.OutputRefused):
            RP.check_output_dir(ROOT / "Saints-Greek-Critical-Text" / "x")
        with self.assertRaises(RP.OutputRefused):
            RP.check_output_dir(ROOT / "Saints-Concordance-Pack" / "x")
        with self.assertRaises(RP.OutputRefused):
            RP.check_output_dir(ROOT)
        with self.assertRaises(RP.OutputRefused):
            RP.check_output_dir(Path(catalog.DATA_DIR) / "x")
        with self.assertRaises(RP.OutputRefused):
            RP.check_output_dir(ROOT / "trilingual-local", open_only=False)
        with self.assertRaises(RP.OutputRefused):
            RP.check_output_dir("")
        ok = RP.check_output_dir(Path(_SANDBOX) / "fine", open_only=False)
        self.assertEqual(ok, (Path(_SANDBOX) / "fine").resolve())
        self.assertEqual(RP.check_output_dir(ROOT / "build" / "trilingual-x"), (ROOT / "build" / "trilingual-x").resolve())
        self.assertFalse((ROOT / "build" / "trilingual-x").exists())

    def test_display_path_and_tree_digest(self):
        self.assertEqual(M.display_path(ROOT / "studio" / "catalog.py"), "studio/catalog.py")
        self.assertEqual(M.display_path(Path(_SANDBOX) / "a" / "b.txt", "x", Path(_SANDBOX)), "<x>/a/b.txt")
        d = Path(tempfile.mkdtemp(dir=_SANDBOX))
        (d / "a.txt").write_text("a")
        (d / "b.txt").write_text("b")
        one = M.tree_digest([d / "b.txt", d / "a.txt"], d)
        two = M.tree_digest([d / "a.txt", d / "b.txt"], d)
        self.assertEqual(one, two)
        self.assertEqual(one["files"], 2)

    def test_manifest_records_environment_and_checkout(self):
        man = M.build_manifest(command="t", argv=["x"], open_only=True, include_local_only=False, inputs=[],
                               parameters={"p": 1})
        self.assertEqual(man["schema"], M.SCHEMA)
        self.assertEqual(man["environment"]["python"].split(".")[0], "3")
        self.assertIn("commit", man["studio_checkout"])
        self.assertTrue(man["open_only"])
        json.dumps(man)


# =====================================================================================================
# the command line on the synthetic world
# =====================================================================================================

GEN74_HOW = "visually verified by a Codex agent against the source scan; no human sign-off recorded."


def _view(lang, ref=(9, 1), status="aligned"):
    return {"lang": lang, "status": status, "reason": "ok", "notes": [],
            "refs": [{"ref": list(ref), "text": "%s words" % lang, "status": "present"}]}


def _row(**over):
    """A minimal ``compare.VerseComparison`` dict for the renderers."""
    row = {"kind": "saints_verse", "book": "psalms", "chapter": 9, "verse": 1, "in_studio": True,
           "langs": {l: _view(l) for l in ("greek", "hebrew", "latin")}, "pairs": {}, "signals": [],
           "latin_follows": {"status": "computed", "items": [], "summary": {"verdict": "no_divergence", "counts": {}}},
           "apparatus": {"units": []}, "keyed_apparatus": [], "keyed_apparatus_status": {"status": "available"},
           "versions": [], "warnings": []}
    row.update(over)
    return row


def _unit(*readings, **extra):
    u = {"source_ref": [9, 1], "variant_type": "", "readings": [
        {"role": "lemma" if i == 0 else "variant", "reading": "r%d" % i, "witnesses": ["B"], "lemmas": list(lem),
         "unresolved_tokens": list(unres), "distinct_lemmas": []} for i, (lem, unres) in enumerate(readings)]}
    u.update(extra)
    return u


class TestRenderers(unittest.TestCase):
    """Markdown and counts of the compare fields (lead decisions for fix round 2, apparatus field contract)."""

    def test_scrub_text_replaces_labelled_paths_only(self):
        w = RP.ReportWriter(_out("scrub"), True, claims=[])
        base = Path(_SANDBOX) / "inputs-x"
        w.add_label(base, "exports-root")
        w._labels.append(("C:\\Users\\someone\\Saints", "<english-dir>"))
        w._label_re = None
        t = w.scrub_text("a %s/Saints-Greek-Critical-Text/x.json b %s-other c" % (base, base))
        self.assertIn("<exports-root>/Saints-Greek-Critical-Text/x.json", t)
        self.assertIn("%s-other" % base, t)                                 # another folder: not a label match
        j = w.scrub_text(json.dumps({"p": "C:\\Users\\someone\\Saints\\Psalms.txt"}))
        self.assertEqual(json.loads(j)["p"], "<english-dir>/Psalms.txt")
        # real JSON: a newline right after the root stays a newline; a real child beginning with n stays a child
        for ascii_only in (True, False):
            def via_json(x: str) -> str:
                return json.loads(w.scrub_text(json.dumps({"d": x}, ensure_ascii=ascii_only)))["d"]
            self.assertEqual(via_json(str(base) + "\nnext"), "<exports-root>\nnext")
            self.assertEqual(via_json(str(base / "nnext" / "notes.json")), "<exports-root>/nnext/notes.json")

    def test_scrub_keeps_json_escapes_after_a_labelled_windows_root(self):
        """Codex QA on cb66353 (Windows): ``_label_sub`` read the JSON escape ``\\n`` right after a labelled
        Windows root as a separator and wrote ``/n``.  JSON text is now read with its escapes decoded: only the
        escape of a backslash (``\\\\``) separates path components; any other escape ends the path."""
        w = RP.ReportWriter(_out("scrub-json"), True, claims=[])
        win, uni = "C:\\Users\\someone\\exports", "C:\\Users\\someone\\Écritures"
        w._labels += [(win, "<exports-root>"), (win.replace("\\", "/"), "<exports-root>"), (uni, "<english-dir>"),
                      ("E:\\", "<drive-root>"), ("E:/", "<drive-root>"), ("\\\\nas\\share\\", "<share-root>"),
                      ("/srv/xroot", "<posix>")]
        w._label_re = None
        cases = [
            (win + "\nnext", "<exports-root>\nnext"),                       # root, then a newline
            (win + "\\nnext", "<exports-root>/nnext"),                      # root, then a child beginning with n
            (win + "\\notes\\new.json\nnext", "<exports-root>/notes/new.json\nnext"),
            (win + "\\n\\t.txt\tnext", "<exports-root>/n/t.txt\tnext"),
            ('say "%s\\a.txt" ok' % win, 'say "<exports-root>/a.txt" ok'),   # an escaped quote ends the path
            (win + "\\café\\x.txt", "<exports-root>/café/x.txt"),          # \u00e9 inside a component
            (win + "é\\x.txt", win + "é\\x.txt"),                          # another folder: no label
            (win + "\\\n", "<exports-root>\\\n"),                          # trailing separator, then a newline
            (uni + "\\Psalms.txt", "<english-dir>/Psalms.txt"),            # non-ASCII root, either escaping
            ("/srv/xroot\n/srv/xroot/a", "<posix>\n<posix>/a"),
            ("/srv/xroot\\books", "<posix>\\books"),                        # a literal backslash ends the path
            ("C:/Users/someone/exports\\books\\x.txt", "<exports-root>\\books\\x.txt"),  # forward-slash spelling
            ("E:\\books\\x.txt\nnext", "<drive-root>/books/x.txt\nnext"),          # a drive root ends in a separator
            ("E:\\\nnext", "<drive-root>\nnext"),
            ("E:/books/x.txt", "<drive-root>/books/x.txt"),
            ("NOTE: E: drive", "NOTE: E: drive"),
            ("\\\\nas\\share\\dir\\a.txt\tnext", "<share-root>/dir/a.txt\tnext"),
        ]
        for raw, want in cases:
            with self.subTest(raw=raw):
                self.assertEqual(w.scrub(raw), want)
                self.assertEqual(w.scrub([raw, {"k": (raw,)}]), [want, {"k": (want,)}])
                self.assertEqual(w.scrub_text("- source: %s\n" % raw), "- source: %s\n" % want)   # Markdown line
                # JSON text is scrubbed with json_text=True (every writer does); the default raw mode also reads it
                # right except after a root spelled with its own separator (raw 'E:\\' is a prefix of JSON 'E:\\\\')
                modes = (True,) if raw.startswith(("E:", "\\\\")) else (True, False)
                for ascii_only in (True, False):
                    for json_text in modes:
                        text = w.scrub_text(json.dumps({"d": raw}, ensure_ascii=ascii_only), json_text=json_text)
                        self.assertEqual(json.loads(text)["d"], want)
        # raw (non-JSON) text: one backslash is a separator; a real newline ends the path
        self.assertEqual(w.scrub_text(win + "\\nnext and " + win + "\nnext"),
                         "<exports-root>/nnext and <exports-root>\nnext")
        # serialising after scrubbing equals scrubbing the serialised text (seeded random strings)
        rnd = __import__("random").Random(20261205)
        alphabet = ["\\", "\\\\", "\n", "\t", '"', "'", "n", "u", "t", "b", "00e9", "é", "a", " ", "/", ":", "<",
                    "\u2028", "\xa0", win, win.replace("\\", "/"), uni, "E:\\", "E:/", "\\\\nas\\share\\", "/srv/xroot"]
        for _ in range(4000):
            raw = "".join(rnd.choice(alphabet) for _ in range(rnd.randint(0, 10)))
            for ascii_only in (True, False):
                text = w.scrub_text(json.dumps([raw], ensure_ascii=ascii_only), json_text=True)
                self.assertEqual(json.loads(text)[0], w.scrub(raw), raw)
        # a relative input is never a label: only absolute spellings are kept
        w2 = RP.ReportWriter(_out("scrub-relative"), True, claims=[])
        w2.add_label(Path("cache"), "cache-dir")
        self.assertTrue(w2._labels)
        self.assertFalse([s for s, _ in w2._labels if not (os.path.isabs(s) or re.match(r"^[A-Za-z]:[\\/]", s))])
        self.assertEqual(w2.scrub_text('{"cache": "cache"}', json_text=True), '{"cache": "cache"}')
        self.assertEqual(w2.scrub(str(Path("cache").resolve() / "bridge.json.gz")), "<cache-dir>/bridge.json.gz")
        # the writers: JSON, gzip JSON and the manifest keep every escape and stay valid JSON
        value = {"d": win + "\nnext", "c": win + "\\nnext", "q": 'x "%s\\a" y' % win,
                 "o": "C:\\elsewhere\\b.txt\nnext", win + "\\key": 1}
        w.write_json("scrub.json", value, "test_json")
        w.write_json("scrub.json.gz", value, "test_json", gz=True, compact=True)
        for got in (json.loads((w.out / "scrub.json").read_text("utf-8")),
                    json.loads(gzip.decompress((w.out / "scrub.json.gz").read_bytes()))):
            self.assertEqual(got, {"d": "<exports-root>\nnext", "c": "<exports-root>/nnext",
                                   "q": 'x "<exports-root>/a" y', "o": "C:\\elsewhere\\b.txt\nnext",
                                   "<exports-root>/key": 1})
        RP.write_manifest(w, {"inputs": value})
        man = json.loads((w.out / RP.MANIFEST_NAME).read_text("utf-8"))["inputs"]
        self.assertEqual(man["d"], "<exports-root>\nnext")
        self.assertEqual(man["c"], "<exports-root>/nnext")
        self.assertEqual(man["q"], 'x "<exports-root>/a" y')
        self.assertEqual(man["o"], "<path>/b.txt\nnext")                    # unlabelled: last component only
        self.assertIn("<exports-root>/key", man)

    def test_lexical_relation_follows_the_field_contract(self):
        A, B, C = "α", "β", "γ"
        # Gen 5:9 shape: three different resolved sets, none with a globally exclusive lemma
        gen59 = _unit(([A, B], []), ([A, C], []), ([B, C], []))
        self.assertEqual(RP.unit_lexical_relation(gen59), "different")
        self.assertEqual(RP.unit_lexical_relation(_unit(([A], ["xx"]), ([B], []))), "different")
        self.assertEqual(RP.unit_lexical_relation(_unit(([A], ["xx"]), ([A], []))), "undetermined")
        self.assertEqual(RP.unit_lexical_relation(_unit(([A], []), ([A], []))), "same")
        # the unit's own field wins (compare sets it); same_lemmas / distinct_lemmas are never read
        u = _unit(([A], []), ([A], []), lexical_relation="undetermined", same_lemmas=True)
        self.assertEqual(RP.unit_lexical_relation(u), "undetermined")
        md = "\n".join(RP.verse_markdown(_row(apparatus={"units": [gen59, u]})))
        self.assertIn("different lemmas", md)
        self.assertIn("lexical relation undetermined", md)
        self.assertNotIn("same lemmas", md)
        weak = _unit(([A], ["xx"]), ([B], []), lexical_relation="different", difference_confirmed=False)
        weak["readings"][0]["unresolved_content_tokens"] = ["xx"]
        md = "\n".join(RP.verse_markdown(_row(apparatus={"units": [weak]})))
        self.assertIn("different lemmas (not confirmed", md)
        self.assertIn("[unresolved: xx]", md)

    def test_undetermined_coverage_pairs_numbers_and_latin(self):
        pairs = {
            "heb-grc": {"status": "aligned", "reason": "ok",
                        "coverage": {"status": "undetermined", "reason": "hebrew_lemmas_not_filed", "value": None,
                                     "a_to_b": None, "b_to_a": None},
                        "undetermined": [{"finding": "coverage", "reason": "hebrew_lemmas_not_filed"}],
                        "numbers": {"verdict": "differ_minor", "only_a": [1], "only_b": []}},
            "lat-grc": {"status": "aligned", "reason": "ok",
                        "coverage": {"status": "computed", "value": 0.5, "a_to_b": {"matched": 1, "bridgeable": 2},
                                     "b_to_a": {"matched": 1, "bridgeable": 2}},
                        "numbers": {"verdict": "differ", "only_a": [7], "only_b": [40]}},
            "lat-heb": {"status": "aligned", "reason": "ok",
                        "coverage": {"status": "computed", "value": 1.0, "a_to_b": {"matched": 2, "bridgeable": 2},
                                     "b_to_a": {"matched": 2, "bridgeable": 2}},
                        "numbers": {"verdict": "undetermined", "reason": "no_number_lexicon"}}}
        lf = {"status": "undetermined", "reason": "hebrew: no lemma filed", "items": [],
              "streams": [{"lang": "hebrew", "cause": "no_lemmas_filed", "lemma_scope": "empty"}],
              "summary": {"verdict": "undetermined", "counts": {}}}
        md = "\n".join(RP.verse_markdown(_row(pairs=pairs, latin_follows=lf)))
        self.assertNotIn("None/None", md)
        self.assertIn("heb-grc `undetermined` (hebrew_lemmas_not_filed)", md)
        self.assertIn("**Undetermined**", md)
        self.assertIn("coverage: hebrew_lemmas_not_filed", md)
        self.assertIn("heb-grc minor difference", md)
        self.assertIn("lat-grc differ (", md)
        self.assertIn("lat-heb `undetermined` (no_number_lexicon)", md)
        self.assertIn("**Latin follows** (heuristic) `undetermined`: Hebrew no_lemmas_filed", md)
        # a language with no text here is already in the table: no extra Latin-follows line
        lf2 = dict(lf, streams=[{"lang": "hebrew", "cause": "missing_text"}])
        self.assertNotIn("Latin follows", "\n".join(RP.verse_markdown(_row(latin_follows=lf2))))
        st = RP.compare_stats({"book": "psalms", "chapters": [{"chapter": 9, "rows": [
            _row(pairs=pairs, latin_follows=lf),
            _row(verse=2, latin_follows=lf2, apparatus={"units": [_unit((["α"], ["x"]), (["α"], []))]})]}]})
        self.assertEqual(st["latin_follows"], {"undetermined": 2})
        self.assertNotIn("not_applicable", st["latin_follows"])
        self.assertEqual(st["latin_follows_undetermined_causes"], {"hebrew:missing_text": 1,
                                                                   "hebrew:no_lemmas_filed": 1})
        self.assertEqual(st["pair_undetermined"], {"heb-grc": {"coverage": 1}})
        self.assertEqual(st["numbers"], {"heb-grc": {"differ_minor": 1}, "lat-grc": {"differ": 1},
                                         "lat-heb": {"undetermined": 1}})
        self.assertEqual(st["apparatus"]["lexical_relation"], {"undetermined": 1})
        self.assertNotIn("same_lemmas_units", st["apparatus"])
        self.assertEqual(st["coverage"]["lat-grc"]["with_value"], 1)
        self.assertNotIn("heb-grc", st["coverage"])
        sec = {"compare-21-psalms": {"data": dict(st, whole_book=True, chapters_written=[9])}}
        s = RP.summary_markdown(sec)
        self.assertIn("`differ_minor`", s)
        self.assertIn("hebrew:no_lemmas_filed 1", s)
        self.assertIn("same 0 · different 0 · undetermined 1", s)

    def test_keyed_provenance_status_and_excluded_rows(self):
        entry = {"short_title": "Brooke-McLean", "volume": 1, "part": 1, "year": 1906, "printed_page": 16,
                 "apparatus_band": "Greek", "printed_line": "x", "lemma": "λ", "reading_as_printed": "ρ",
                 "sigla_as_printed": ["A"], "classification": "verified_pilot", "verified_by": "Codex agent",
                 "verified_how": GEN74_HOW, "verified_on": "2026-11-01", "human_signoff": None,
                 "source_url": "https://example.org/scan"}
        md = "\n".join(RP.verse_markdown(_row(keyed_apparatus=[entry])))
        self.assertIn(GEN74_HOW, md)
        self.assertIn("human sign-off: none recorded", md)
        bad = {"status": "keyed_apparatus_unavailable", "reason": "ValueError: broken file", "entries": 0}
        md = "\n".join(RP.verse_markdown(_row(keyed_apparatus_status=bad)))
        self.assertIn("`keyed_apparatus_unavailable`: ValueError: broken file", md)
        rows = [{"family": "targum", "version_id": None, "status": "missing_data",
                 "reason": "excluded_from_open_output", "other_editions_shown": False},
                {"family": "peshitta", "version_id": None, "status": "missing_data", "reason": "version_not_loaded"}]
        md = "\n".join(RP.verse_markdown(_row(versions=rows)))
        self.assertIn("targum `excluded_from_open_output` · a local-only edition was supplied", md)
        self.assertIn("peshitta `missing_data` · version_not_loaded", md)
        ch = {"book": "psalms", "chapter": 9, "rows": [_row(warnings=[{"warning": "mapping_opinion_unavailable",
                                                                       "reason": "OSError: tables"}])] * 2}
        text = RP.chapter_markdown(ch)
        self.assertIn("`mapping_opinion_unavailable` (2 verse(s)): OSError: tables", text)

    def test_versions_errata_carry_the_review_record(self):
        """The versions summary carries each TVTMS erratum's review record (``report.ERRATA_KEYS``: reviewer,
        review sources, the upstream anchor as printed with its TVTMS.txt lines, the corrected anchor and what
        stays uncertain) and the Markdown shows it.  Input: the vendored TVTMS tables (``tvtms.default()``)."""
        from studio.trilingual.versions import tvtms as T
        payload = RP.versions_payload(None, open_only=True)
        errata = payload["tvtms"]["errata"]
        self.assertTrue(errata)
        for e in errata:
            self.assertEqual(set(e), set(RP.ERRATA_KEYS))
            self.assertEqual(e["reviewed_by"], T.REVIEWED_BY)
            self.assertTrue(e["review_sources"])
            self.assertEqual(e["corrected_anchor"], e["standard"])
            self.assertEqual(e["upstream_anchor"]["standard"], e["standard_was"])
            self.assertEqual(e["upstream_anchor"]["file"], "TVTMS.txt")
            self.assertIsInstance(e["upstream_anchor"]["expanded_line"], int)
        by_id = {e["id"]: e for e in errata}
        dan = by_id["dan-greek2-4:33!0"]
        self.assertIn("uncertain at subverse level", dan["uncertainty"])
        self.assertEqual(by_id["mal-greek2-3:22"]["uncertainty"], "")
        md = RP.versions_markdown(payload, True)
        self.assertIn("| Upstream anchor (as printed) | Corrected anchor |", md)
        self.assertIn("Dan.4:30!0 (TVTMS.txt @ %s; expanded line 20455; condensed lines 2723 (header), 2728)"
                      % dan["upstream_anchor"]["commit"], md)
        self.assertIn(T.REVIEWED_BY, md)
        self.assertIn(dan["review_sources"][0], md)
        self.assertIn(dan["uncertainty"], md)
        self.assertEqual(md.count("| " + T.REVIEWED_BY + " |"), len(errata))
        # an erratum without a review record says so; no "None" leaks into the table
        bare = dict(by_id["mal-greek2-3:22"], reviewed_by=None, review_sources=[], upstream_anchor=None,
                    uncertainty=None)
        md = RP.versions_markdown({"tvtms": {"routes_use": "vendored", "errata": [bare]}}, True)
        self.assertIn("| not reviewed |", md)
        self.assertNotIn("None", md)

    def test_quotation_analysis_names_its_basis_and_alternatives(self):
        """A quotation candidate's Markdown names the basis its agreement was computed on (``analysis['ot_basis']``)
        and lists every alternative analysis with its basis and agreement; a basis whose verses equal an earlier
        one's is shown as analysed once.  Input: one hand-written candidate (not real data)."""
        def ob(basis, primary, ot, nt):
            return {"basis": basis, "primary": primary, "label": ot, "nt_label": nt}
        def analysis(basis, primary, ot, nt, lxx, mt, lxx_only=()):
            return {"ot_basis": ob(basis, primary, ot, nt), "lxx_agreement": lxx, "mt_agreement": mt,
                    "specific_agreements": {"lxx_only": [{"lemma": x} for x in lxx_only], "mt_only": []},
                    "mt_lemmas": []}
        cand = {"ot": {"label": "Isaiah 7:14", "numbering": "Studio Greek"}, "sources": ["swete", "ngram"],
                "analysis_bases": [
                    {"basis": "cited", "ot_label": "Isaiah 7:14", "nt_label": "Matthew 1:23", "same_as": None},
                    {"basis": "detected", "ot_label": "Isaiah 7:14-15", "nt_label": "Matthew 1:23", "same_as": None},
                    {"basis": "numbering_suggestion", "ot_label": "Isaiah 7:14", "nt_label": "Matthew 1:23",
                     "same_as": "cited"}],
                "analysis": analysis("cited", True, "Isaiah 7:14", "Matthew 1:23", 0.75, 0.5, ["παρθένος"]),
                "alternative_analyses": {
                    "detected": analysis("detected", False, "Isaiah 7:14-15", "Matthew 1:23", 0.6, 0.4)}}
        text = "\n".join(RP._candidate_lines(1, cand))
        self.assertIn("agreement (statistical; never a vote) on the cited basis, primary (OT Isaiah 7:14; "
                      "NT Matthew 1:23): LXX 0.75 · MT 0.5; LXX-only lemmas:", text)
        self.assertIn("παρθένος", text)
        self.assertIn("alternative analysis on the detected basis (OT Isaiah 7:14-15; NT Matthew 1:23): "
                      "LXX 0.6 · MT 0.4", text)
        self.assertIn("numbering_suggestion basis (OT Isaiah 7:14; NT Matthew 1:23) = the cited basis's verses: "
                      "analysed once", text)
        self.assertLess(text.index("on the cited basis"), text.index("alternative analysis on the detected"))
        st = RP.quotations_stats([{"nt": {"book": "matthew"}, "cardinality": "one", "candidates": [cand]}])
        self.assertEqual(st["analysis_bases"], {"cited": 1, "detected": 1, "numbering_suggestion": 1})
        self.assertEqual(st["primary_analysis_basis"], {"cited": 1})
        self.assertEqual(st["alternative_analyses"], {"detected": 1})
        # no analysis (``--no-analyse``): no agreement line, no alternative lines
        bare = {k: v for k, v in cand.items() if k not in ("analysis", "alternative_analyses")}
        text = "\n".join(RP._candidate_lines(1, bare))
        self.assertNotIn("agreement", text)
        self.assertNotIn("alternative analysis", text)


# =====================================================================================================
# the run marker
# =====================================================================================================

MD9 = PS_DIR + "/21_Psalms_09_Trilingual.md"
MD10 = PS_DIR + "/21_Psalms_10_Trilingual.md"


def _writer(out, open_only=True, claims=("compare:psalms", "compare:psalms:*")):
    return RP.ReportWriter(out, open_only, claims=list(claims))


def _finish(w):
    w.remove_stale()
    RP.write_manifest(w, {"schema": "test"})
    return w.write_marker()


class TestRunMarker(unittest.TestCase):

    def test_marker_lists_mode_scopes_and_digests(self):
        out = _out("marker")
        w = _writer(out)
        w.scope = "compare:psalms"
        w.write_text(MD9, "nine", "compare_chapter_md")
        _finish(w)
        m = RP.read_run_marker(out)
        self.assertEqual((m["schema"], m["mode"], m["open_only"], m["last_run_complete"]),
                         (RP.RUN_MARKER_SCHEMA, "open", True, True))
        files = {e["path"]: e for e in m["files"]}
        self.assertEqual(files[MD9]["scope"], "compare:psalms")
        self.assertEqual(files[MD9]["sha256"], hashlib.sha256(b"nine\n").hexdigest())
        self.assertIsNone(files[RP.MANIFEST_NAME]["sha256"])               # rewritten by every run
        self.assertNotIn("time", json.dumps(m))

    def test_other_mode_is_refused_both_ways(self):
        local = _out("marker_local")
        w = _writer(local, open_only=False)
        w.mark_local_only()
        w.write_text(MD9, "nine", "compare_chapter_md")
        _finish(w)
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(local)
        self.assertIn("local-only", str(cm.exception))
        opened = _out("marker_open")
        w = _writer(opened)
        w.write_text(MD9, "nine", "compare_chapter_md")
        _finish(w)
        before = _tree_bytes(opened, skip=())
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(opened, open_only=False)
        self.assertIn("open output", str(cm.exception))
        self.assertEqual(_tree_bytes(opened, skip=()), before)

    def test_legacy_output_without_marker_is_refused(self):
        legacy = _out("legacy")
        (legacy / PS_DIR).mkdir(parents=True)
        (legacy / MD9).write_text("# x\n> **LOCAL-ONLY OUTPUT — never commit or publish.**\n", encoding="utf-8")
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(legacy)
        self.assertIn("local-only output", str(cm.exception))
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(legacy, open_only=False)
        self.assertIn("without a run marker", str(cm.exception))
        plain = _out("legacy_open")
        (plain / "summary").mkdir(parents=True)
        (plain / "summary" / "compare-21-psalms.json").write_text('{"open_only": true}', encoding="utf-8")
        with self.assertRaises(RP.OutputRefused):
            _writer(plain)
        other = _out("not_ours")                                              # no product file: fine
        other.mkdir(parents=True)
        (other / "notes.txt").write_text("mine", encoding="utf-8")
        w = _writer(other)
        w.write_text(MD9, "nine", "compare_chapter_md")
        _finish(w)
        self.assertEqual((other / "notes.txt").read_text(encoding="utf-8"), "mine")
        self.assertNotIn("notes.txt", {e["path"] for e in RP.read_run_marker(other)["files"]})

    def test_unlisted_or_changed_files_are_refused(self):
        out = _out("changed")
        w = _writer(out)
        w.write_text(MD9, "nine", "compare_chapter_md")
        _finish(w)
        (out / MD10).write_text("planted", encoding="utf-8")                  # a product file nobody listed
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(out)
        self.assertIn("does not list", str(cm.exception))
        (out / MD10).unlink()
        with open(out / MD9, "a", encoding="utf-8") as fh:
            fh.write("\n")                                                    # one newline is a change
        with self.assertRaises(RP.OutputRefused) as cm:
            _writer(out)
        self.assertIn("fresh --out", str(cm.exception))
        (out / RP.RUN_MARKER).write_text("{broken", encoding="utf-8")
        with self.assertRaises(RP.OutputRefused):
            _writer(out)

    def test_stale_files_removed_only_when_unchanged_and_claimed(self):
        out = _out("stale")
        w = _writer(out, claims=["compare:psalms:9", "compare:psalms:10", "quotations"])
        w.scope = "compare:psalms:9"
        w.write_text(MD9, "nine", "compare_chapter_md")
        w.scope = "compare:psalms:10"
        w.write_text(MD10, "ten", "compare_chapter_md")
        w.scope = "quotations"
        w.write_text(RP.QUOTATIONS_MD, "q", "quotations_md")
        _finish(w)
        w = _writer(out, claims=["compare:psalms", "compare:psalms:*"])       # the whole book: 10 is stale
        w.scope = "compare:psalms"
        w.write_text(MD9, "nine again", "compare_chapter_md")
        self.assertEqual(w.stale_files(), [MD10])
        self.assertEqual(w.remove_stale(), [MD10])
        RP.write_manifest(w, {})
        w.write_marker()
        self.assertFalse((out / MD10).exists())
        self.assertTrue((out / RP.QUOTATIONS_MD).is_file())                   # not claimed: kept
        files = {e["path"]: e["scope"] for e in RP.read_run_marker(out)["files"]}
        self.assertEqual(files[MD9], "compare:psalms")
        self.assertEqual(files[RP.QUOTATIONS_MD], "quotations")
        self.assertNotIn(MD10, files)

    def test_stale_file_without_digest_fails_the_run(self):
        out = _out("nodigest")
        w = _writer(out, claims=["compare:psalms:10"])
        w.scope = "compare:psalms:10"
        w.write_text(MD10, "ten", "compare_chapter_md")
        _finish(w)
        m = json.loads((out / RP.RUN_MARKER).read_text(encoding="utf-8"))
        for e in m["files"]:
            if e["path"] == MD10:
                e["sha256"] = None
        (out / RP.RUN_MARKER).write_text(json.dumps(m), encoding="utf-8")
        w = _writer(out)
        w.scope = "compare:psalms"
        w.write_text(MD9, "nine", "compare_chapter_md")
        with self.assertRaises(RP.OutputRefused) as cm:
            w.remove_stale()
        self.assertIn("no digest recorded", str(cm.exception))
        self.assertTrue((out / MD10).is_file())

    def test_incomplete_run_keeps_the_folder_verifiable(self):
        out = _out("incomplete")
        w = _writer(out)
        w.write_text(MD9, "nine", "compare_chapter_md")
        w.write_marker(complete=False)
        m = RP.read_run_marker(out)
        self.assertFalse(m["last_run_complete"])
        self.assertIn(MD9, {e["path"] for e in m["files"]})
        w = _writer(out)                                                      # the next run may use it
        w.write_text(MD9, "nine", "compare_chapter_md")
        _finish(w)


class _FakeRegistry:
    def __init__(self, recs):
        self._recs = list(recs)
        self.inputs = {}

    def records(self, open_only=True):
        return [r for r in self._recs if not open_only or r.distribution == "open"]

    def get(self, rid):
        return {r.id: r for r in self._recs}.get(rid)


class TestVersionRecordsExport(unittest.TestCase):
    """``report.write_version_records`` writes through ``versions.registry.write_records``."""

    @classmethod
    def setUpClass(cls):
        from studio.trilingual.versions import registry as R
        cls.R = R
        d = Path(tempfile.mkdtemp(prefix="vrec_", dir=_SANDBOX))
        (d / "open.tsv").write_text("#licence: CC0\n#numbering: KJV\nJohn 1:1\topen words\n", encoding="utf-8")
        (d / "open2.tsv").write_text("#licence: Public Domain\n#numbering: KJV\nJohn 1:3\tsecond open words\n",
                                     encoding="utf-8")
        (d / "nc.tsv").write_text("#licence: CC BY-NC 4.0\n#numbering: KJV\nJohn 1:2\tNCSECRET words\n",
                                  encoding="utf-8")
        cls.open_a = R.load_version(d / "open.tsv", record_id="open-a")
        cls.open_b = R.load_version(d / "open2.tsv", record_id="open-b")
        cls.local = R.load_version(d / "nc.tsv", record_id="nc-record-ZQ")
        assert cls.local.distribution == "local_only" and cls.open_a.distribution == "open"
        cls.base = d

    def test_open_and_local_exports(self):
        R = self.R
        out = _out("vrec_open")
        w = RP.ReportWriter(out, True, claims=["versions-records"])
        rels = RP.write_version_records(w, _FakeRegistry([self.open_a, self.open_b, self.local]))
        self.assertEqual(rels, sorted(["versions/records/open-a.json", "versions/records/open-b.json",
                                       "versions/records/versions-index.json",
                                       "versions/records/" + R.EXPORT_MARKER]))
        _finish(w)
        text = _all_text(out)
        for tok in ("NCSECRET", "nc-record-ZQ", "CC BY-NC"):
            self.assertNotIn(tok, text)
        self.assertEqual(json.loads((out / "versions/records" / R.EXPORT_MARKER).read_text("utf-8"))["mode"], "open")
        scopes = {e["path"]: e["scope"] for e in RP.read_run_marker(out)["files"]}
        self.assertEqual(scopes["versions/records/open-a.json"], "versions-records")
        self.assertEqual(_abs_path_hits(out, [self.base, _SANDBOX]), [])
        # a later open import without open-b: the registry removes its unchanged stale record
        w = RP.ReportWriter(out, True, claims=["versions-records"])
        RP.write_version_records(w, _FakeRegistry([self.open_a, self.local]))
        _finish(w)
        self.assertFalse((out / "versions/records/open-b.json").exists())
        self.assertNotIn("versions/records/open-b.json", {e["path"] for e in RP.read_run_marker(out)["files"]})
        local = _out("vrec_local")
        w = RP.ReportWriter(local, False, claims=["versions-records"])
        RP.write_version_records(w, _FakeRegistry([self.open_a, self.local]))
        _finish(w)
        self.assertIn("NCSECRET", _all_text(local))
        self.assertEqual(json.loads((local / "versions/records" / R.EXPORT_MARKER).read_text("utf-8"))["mode"],
                         "local_only")
        self.assertEqual(_abs_path_hits(local, [self.base, _SANDBOX]), [])

    def test_registry_inputs_never_carry_the_load_report(self):
        reg = _FakeRegistry([self.open_a, self.local])
        reg.inputs = {"targum_dir": {"status": "loaded", "path": str(self.base), "coverage_complete": True,
                                     "records": ["open-a", "nc-record-ZQ"],
                                     "load_report": {"skipped": ["SECRET-LOAD-REPORT nc.tsv"]}}}
        for open_only in (True, False):
            blob = json.dumps(M.registry_inputs(reg, open_only), ensure_ascii=False)
            self.assertNotIn("SECRET-LOAD-REPORT", blob)
            self.assertNotIn("load_report", blob)
            self.assertEqual(fx.absolute_path_hits(json.loads(blob), [self.base]), [])
            self.assertEqual("nc-record-ZQ" in blob, not open_only)
        rec = M.registry_inputs(reg, True)[0]
        self.assertTrue(rec["coverage_complete"])
        # the record's own portable label (evidence root name / relative path) comes first
        self.assertEqual(rec["open_records"][0]["source"], self.open_a.source_label)
        self.assertEqual(rec["open_records"][0]["source"], "%s/open.tsv" % self.base.name)
        bare = self.R.load_version(self.base / "open.tsv", record_id="open-bare")
        bare.source_label = ""                         # no label: the CLI's input label + the relative path
        reg2 = _FakeRegistry([bare])
        reg2.inputs = {"targum_dir": {"status": "loaded", "path": str(self.base), "records": ["open-bare"]}}
        self.assertEqual(M.registry_inputs(reg2, True)[0]["open_records"][0]["source"], "<targum-dir>/open.tsv")

    def test_registry_isolation_is_applied(self):
        R = self.R
        out = _out("vrec_iso")
        w = RP.ReportWriter(out, True, claims=["versions-records"])
        RP.write_version_records(w, _FakeRegistry([self.open_a]))
        _finish(w)
        # the registry's own marker says local_only (a folder mixed by hand) and our marker vouches for it:
        # the registry refuses, nothing is written
        mp = out / "versions/records" / R.EXPORT_MARKER
        m = json.loads(mp.read_text(encoding="utf-8"))
        m["mode"], m["open_only"] = "local_only", False
        mp.write_text(json.dumps(m), encoding="utf-8")
        rm = json.loads((out / RP.RUN_MARKER).read_text(encoding="utf-8"))
        for e in rm["files"]:
            if e["path"].endswith(R.EXPORT_MARKER):
                e["sha256"] = hashlib.sha256(mp.read_bytes()).hexdigest()
        (out / RP.RUN_MARKER).write_text(json.dumps(rm), encoding="utf-8")
        before = _tree_bytes(out, skip=())
        w = RP.ReportWriter(out, True, claims=["versions-records"])
        with self.assertRaises(R.ExportIsolationError):
            RP.write_version_records(w, _FakeRegistry([self.open_a]))
        self.assertEqual(_tree_bytes(out, skip=()), before)


# =====================================================================================================
# the command line on the synthetic world
# =====================================================================================================

PS_JSON = PS_DIR + "/21_Psalms_Trilingual.json.gz"
PS9_JSON = PS_DIR + "/21_Psalms_09_Trilingual.json.gz"
PS10_JSON = PS_DIR + "/21_Psalms_10_Trilingual.json.gz"


class TestCompareCommand(unittest.TestCase):
    """``compare --book psalms --chapter 9-10``: per-chapter Markdown, JSON and sections; no book JSON."""

    @classmethod
    def setUpClass(cls):
        cls.out = _out("compare")
        cls.code, cls.stdout, cls.stderr = _run(["compare", "--book", "psalms", "--chapter", "9-10", "--out", cls.out]
                                                + World.args())

    def test_exit_and_files(self):
        self.assertEqual(self.code, 0, self.stderr)
        for rel in (MD9, MD10, PS9_JSON, PS10_JSON, RP.SUMMARY_NAME, RP.MANIFEST_NAME, RP.RUN_MARKER,
                    "summary/compare-21-psalms-c009.json", "summary/compare-21-psalms-c010.json"):
            self.assertTrue((self.out / rel).is_file(), rel)
        self.assertFalse((self.out / PS_JSON).exists())                       # never a subset as the book JSON
        self.assertFalse((self.out / "summary/compare-21-psalms.json").exists())
        self.assertFalse((self.out / PS_DIR / "21_Psalms_11_Trilingual.md").exists())
        self.assertFalse((self.out / RP.LOCAL_MARKER).exists())
        scopes = {e["path"]: e["scope"] for e in RP.read_run_marker(self.out)["files"]}
        self.assertEqual(scopes[PS9_JSON], "compare:psalms:9")
        self.assertEqual(scopes[MD10], "compare:psalms:10")

    def test_chapter_json(self):
        d = json.loads(gzip.decompress((self.out / PS9_JSON).read_bytes()))
        self.assertEqual(d["schema"], RP.SCHEMA_CHAPTER)
        self.assertFalse(d["scope"]["whole_book"])
        self.assertTrue(d["open_only"])
        self.assertIn("never a vote", d["label"])
        self.assertEqual([c["chapter"] for c in d["chapters"]], [9])
        self.assertNotIn("seconds", json.dumps(d["summary"]))
        row = next(r for r in d["chapters"][0]["rows"] if r.get("verse") == 22 and r["kind"] == "saints_verse")
        self.assertEqual(row["langs"]["hebrew"]["refs"][0]["ref"], [10, 1])
        self.assertEqual(row["langs"]["hebrew"]["refs"][0]["text"], fx.placeholder("hebrew", "psalms", 10, 1))
        self.assertTrue(any(x["name"] == "exports/greek" and x["sha256"] for x in d["inputs"]))
        self.assertIn("21_Psalms_09_Trilingual.json.gz", (self.out / MD9).read_text(encoding="utf-8"))

    def test_markdown_shows_refs_statuses_and_labels(self):
        md = (self.out / MD9).read_text(encoding="utf-8")
        self.assertIn("never a vote", md)
        self.assertIn("*statistical*", md)
        self.assertIn("*heuristic*", md)
        self.assertNotIn("None/None", md)
        block = md.split("## Psalms 9:22", 1)[1].split("\n## ", 1)[0]
        self.assertIn("| Hebrew | 10:1 | `aligned`", block)
        self.assertIn(fx.placeholder("hebrew", "psalms", 10, 1), block)
        five = md.split("## Psalms 9:5\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("`missing_material`", five)       # Latin 9:5 was left out of its file

    def test_summary_counts(self):
        s = (self.out / RP.SUMMARY_NAME).read_text(encoding="utf-8")
        n = 0
        for c, sec in ((9, "compare-21-psalms-c009"), (10, "compare-21-psalms-c010")):
            data = json.loads((self.out / "summary" / (sec + ".json")).read_text(encoding="utf-8"))["data"]
            self.assertEqual((data["chapters"], data["chapters_written"], data["whole_book"]), (1, [c], False))
            for lang in ("greek", "hebrew", "latin"):
                self.assertEqual(sum(data["status_counts"][lang].values()), data["saints_verses"])
            self.assertEqual(sum(data["latin_follows"].values()), data["saints_verses"])
            n += data["saints_verses"]
            if c == 9:
                self.assertEqual(data["status_counts"]["latin"].get("missing_material"), 1)
        self.assertGreater(n, 0)
        self.assertIn("### Status per language", s)
        self.assertIn("psalms (chapters 9, 10 only)", s)
        self.assertIn("Saints verses: %d" % n, s)
        self.assertIn("low_lexical_coverage", s)          # thresholds used
        self.assertIn("## Inputs", s)

    def test_manifest(self):
        man = json.loads((self.out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertEqual(man["schema"], M.SCHEMA)
        self.assertEqual(man["command"], "compare")
        self.assertTrue(man["open_only"])
        self.assertTrue(man["started"] and man["finished"])
        names = {x["name"] for x in man["inputs"]}
        self.assertTrue({"exports/greek", "exports/hebrew", "exports/latin", "pack/manifest", "pack/greek"} <= names)
        self.assertTrue(all(x.get("sha256") for x in man["inputs"] if x["name"].startswith(("exports/", "pack/"))))
        rels = {o["path"] for o in man["outputs"]}
        self.assertIn(MD9, rels)
        self.assertNotIn(str(World.base), json.dumps(man))        # input paths are labelled, not absolute
        self.assertIn("<exports-root>", json.dumps(man))
        self.assertIn("thresholds", man["parameters"])
        self.assertEqual(set(man["caches"]), {"bridge", "lemmatizer"})

    def test_no_absolute_paths(self):
        self.assertEqual(_abs_path_hits(self.out, [World.base, _SANDBOX, ROOT]), [])


class TestChapterAndBookRuns(unittest.TestCase):
    """Chapter runs accumulate; a whole-book run supersedes them; a chapter run never overwrites a book."""

    def test_chapters_then_book_then_refused_chapter(self):
        out = _out("chapters")
        for c in ("9", "10"):
            code, _o, err = _run(["compare", "--book", "psalms", "--chapter", c, "--out", out] + World.args())
            self.assertEqual(code, 0, err)
        s = (out / RP.SUMMARY_NAME).read_text(encoding="utf-8")
        self.assertIn("psalms (chapters 9, 10 only)", s)
        self.assertTrue((out / PS9_JSON).is_file() and (out / PS10_JSON).is_file())
        code, _o, err = _run(["compare", "--book", "psalms", "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assertTrue((out / PS_JSON).is_file())
        for rel in (PS9_JSON, PS10_JSON, "summary/compare-21-psalms-c009.json", "summary/compare-21-psalms-c010.json"):
            self.assertFalse((out / rel).exists(), rel)                       # stale, unchanged: removed
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertIn(PS9_JSON, man["removed_stale"])
        s = (out / RP.SUMMARY_NAME).read_text(encoding="utf-8")
        self.assertNotIn("only)", s)
        self.assertIn("Books: 1 (psalms)", s)
        d = json.loads(gzip.decompress((out / PS_JSON).read_bytes()))
        self.assertEqual(d["schema"], RP.SCHEMA_BOOK)
        chapters = [c["chapter"] for c in d["chapters"]]
        self.assertEqual(chapters, sorted(set(chapters)))
        self.assertTrue({9, 10, 39} <= set(chapters))
        before = _tree_bytes(out, skip=())
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("whole-book comparison", err)
        self.assertEqual(_tree_bytes(out, skip=()), before)                  # nothing written

    def test_chapter_and_book_rows_agree(self):
        """Book-level medians are measured on the whole book, so a chapter run's rows equal the book's."""
        a, b = _out("rows_ch"), _out("rows_book")
        self.assertEqual(_run(["compare", "--book", "psalms", "--chapter", "9", "--out", a] + World.args())[0], 0)
        self.assertEqual(_run(["compare", "--book", "psalms", "--out", b] + World.args())[0], 0)
        ch = json.loads(gzip.decompress((a / PS9_JSON).read_bytes()))["chapters"][0]
        bk = next(c for c in json.loads(gzip.decompress((b / PS_JSON).read_bytes()))["chapters"] if c["chapter"] == 9)
        self.assertEqual(ch, bk)
        self.assertEqual((a / MD9).read_text(encoding="utf-8").replace("21_Psalms_09_Trilingual.json.gz",
                                                                      "21_Psalms_Trilingual.json.gz"),
                         (b / MD9).read_text(encoding="utf-8"))

    def test_changed_file_fails_the_rerun(self):
        out = _out("changed_run")
        self.assertEqual(_run(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args())[0], 0)
        with open(out / MD9, "a", encoding="utf-8") as fh:
            fh.write("\n")
        before = _tree_bytes(out, skip=())
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("fresh --out", err)
        self.assertEqual(_tree_bytes(out, skip=()), before)


class TestLicenceGate(unittest.TestCase):

    def test_open_output_has_no_local_only_material(self):
        out = _out("gate_open")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "39", "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        text = _all_text(out)
        self.assertIn("grc open text seven", text)
        for s in fx.LOCAL_ONLY_SIGLA + LOCAL_TEXTS:
            self.assertNotIn(s, text)
        code, _o, err = _run(["manifest", "--book", "psalms", "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        text = _all_text(out)
        for s in fx.LOCAL_ONLY_SIGLA:
            self.assertNotIn(s, text)
        wm = json.loads((out / RP.WITNESS_JSON).read_text(encoding="utf-8"))
        roles = {w["role"] for w in wm["witnesses"]}
        self.assertTrue({"voting", "apparatus-only", "keyed"} <= roles)
        self.assertIn(fx.OPEN_APPARATUS_WITNESS["siglum"], {w["siglum"] for w in wm["witnesses"]})
        self.assertEqual(_abs_path_hits(out, [World.base, _SANDBOX, ROOT]), [])

    def test_local_output_is_marked_and_kept_apart(self):
        out = _out("gate_local")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "39", "--include-local-only", "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        self.assertTrue((out / RP.LOCAL_MARKER).is_file())
        self.assertEqual(RP.read_run_marker(out)["mode"], "local_only")
        text = _all_text(out)
        self.assertIn("LOCAL-ONLY OUTPUT", (out / PS_DIR / "21_Psalms_39_Trilingual.md").read_text(encoding="utf-8"))
        self.assertTrue(any(s in text for s in fx.LOCAL_ONLY_SIGLA), "local run should show local-only sigla")
        self.assertFalse(json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))["open_only"])
        self.assertEqual(_abs_path_hits(out, [World.base, _SANDBOX, ROOT]), [])
        # an open run never writes into (or summarises) a local-only folder
        before = _tree_bytes(out, skip=())
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE)
        self.assertIn("local-only", err)
        self.assertEqual(_tree_bytes(out, skip=()), before)
        # legacy local output (no marker) is refused too, and named as local-only
        legacy = _out("gate_legacy")
        shutil.copytree(out, legacy)
        (legacy / RP.RUN_MARKER).unlink()
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", legacy] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE)
        self.assertIn("local-only output", err)
        # a local run into an open folder is refused
        opened = _out("gate_open2")
        self.assertEqual(_run(["compare", "--book", "psalms", "--chapter", "9", "--out", opened] + World.args())[0], 0)
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--include-local-only", "--out", opened]
                             + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE)
        self.assertIn("open output", err)

    def test_include_local_only_needs_out_outside_the_repo(self):
        target = ROOT / "trilingual-local-test-out"
        self.assertFalse(target.exists())
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--include-local-only", "--out", target]
                             + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE)
        self.assertIn("OUTSIDE", err)
        self.assertFalse(target.exists())
        code, _o, err = _run(["compare", "--book", "psalms", "--include-local-only"] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE)

    def test_english_is_local_only_by_default(self):
        out = _out("english_open")
        code, _o, err = _run(["english", "--book", "psalms", "--english-dir", World.english, "--out", out]
                             + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE, err)
        self.assertIn("local_only", err)
        self.assertFalse(out.exists())
        out = _out("english_local")
        code, _o, err = _run(["english", "--book", "psalms", "--english-dir", World.english, "--include-local-only",
                              "--out", out] + World.args())
        self.assertEqual(code, 0, err)
        self.assertTrue((out / RP.english_rel("psalms", "md")).is_file())
        self.assertTrue((out / RP.english_rel("psalms", "json.gz")).is_file())
        self.assertTrue((out / RP.LOCAL_MARKER).is_file())
        rep = json.loads(gzip.decompress((out / RP.english_rel("psalms", "json.gz")).read_bytes()))
        self.assertTrue(rep["english"]["source"].endswith("Psalms.txt"))
        self.assertNotIn(str(World.english), _all_text(out))
        self.assertEqual(_abs_path_hits(out, [World.base, _SANDBOX, ROOT]), [])
        sec = json.loads((out / "summary" / "english.json").read_text(encoding="utf-8"))
        self.assertIn("greek_lemmatizer", sec["parameters"])
        self.assertIn(sec["data"]["greek_lemmatizer_status"]["status"],
                      ("built", "loaded", "given", "unavailable", "disabled"))

    def test_withdrawn_english_opt_in_is_a_metadata_only_rerun(self):
        """Open English reports written under the owner's opt-in are stale once it is withdrawn: an `all`
        rerun removes them when unchanged and fails (fresh --out) when one was changed."""
        opt_in = {"CTS_TRILINGUAL_ENGLISH_OPEN": "1"}
        for changed in (False, True):
            out = _out("optin_%s" % changed)
            code, _o, err = _run(["english", "--book", "psalms", "--english-dir", World.english, "--out", out]
                                 + World.args(), env=opt_in)
            self.assertEqual(code, 0, err)
            md = out / RP.english_rel("psalms", "md")
            self.assertTrue(md.is_file())
            if changed:
                with open(md, "a", encoding="utf-8") as fh:
                    fh.write("\n")
            before = _tree_bytes(out, skip=())
            code, _o, err = _run(["all", "--book", "psalms", "--english-dir", World.english, "--out", out]
                                 + World.args())
            if changed:
                self.assertEqual(code, CLI.EXIT_USAGE, err)
                self.assertIn("fresh --out", err)
                self.assertEqual(_tree_bytes(out, skip=()), before)
            else:
                self.assertEqual(code, 0, err)
                self.assertFalse(md.exists())
                self.assertFalse((out / RP.english_rel("psalms", "json.gz")).exists())
                self.assertFalse((out / "summary" / "english-21-psalms.json").exists())
                s = (out / RP.SUMMARY_NAME).read_text(encoding="utf-8")
                self.assertIn("English reports withheld", s)
                self.assertFalse("English source: `" in _all_text(out), "an English report survived")
                self.assertEqual(_abs_path_hits(out, [World.base, _SANDBOX, ROOT]), [])


class TestRefusalsAndExitCodes(unittest.TestCase):

    def test_usage_errors(self):
        out = _out("usage")
        cases = [
            ["compare", "--book", "psalms"],                                         # no --out
            ["compare", "--out", out],                                               # no book
            ["compare", "--book", "psalms", "--book", "genesis", "--chapter", "9", "--out", out],
            ["compare", "--book", "psalms", "--chapter", "152", "--out", out],     # Saints Psalms ends at 151
            ["compare", "--book", "psalms", "--chapter", "9-x", "--out", out],
            ["compare", "--book", "nosuchbook", "--out", out],
            ["compare", "--book", "psalms", "--all", "--out", out],
            ["compare", "--book", "psalms", "--tvtms-opinion", "--no-tvtms-opinion", "--out", out],
            ["quotations", "--book", "psalms", "--out", out],                       # not an NT book
            ["versions", "fetch", "--cache-dir", out],                               # no --allow-network
            ["versions", "fetch", "--allow-network"],                                # no --cache-dir
            ["versions", "fetch", "--allow-network", "--cache-dir", ROOT / "build" / "trilingual-cache"],
            ["bridge", "build"],                                                     # neither --out nor --cache-dir
            ["nosuchcommand"],
        ]
        for argv in cases:
            code, _o, err = _run(argv + World.args(cache=False))
            self.assertEqual(code, CLI.EXIT_USAGE, (argv, err))
        self.assertFalse(out.exists())
        self.assertFalse((ROOT / "build" / "trilingual-cache").exists())

    def test_protected_output_folders(self):
        targets = [ROOT / "data" / "trilingual", ROOT / "Saints-Greek-Critical-Text" / "trilingual",
                   ROOT / "Saints-Concordance-Pack" / "trilingual", World.pack / "trilingual",
                   World.exports / "Saints-Greek-Critical-Text" / "trilingual", World.english / "trilingual",
                   Path(catalog.DATA_DIR) / "trilingual"]
        for t in targets:
            existed = t.exists()
            code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--english-dir", World.english,
                                  "--out", t] + World.args())
            self.assertEqual(code, CLI.EXIT_USAGE, (t, err))
            self.assertEqual(t.exists(), existed, t)

    def test_missing_inputs(self):
        out = _out("missing")
        empty = Path(tempfile.mkdtemp(dir=_SANDBOX))
        cases = [
            ["compare", "--book", "psalms", "--out", out, "--exports-root", World.exports, "--pack-dir", empty],
            ["compare", "--book", "psalms", "--out", out, "--exports-root", empty, "--pack-dir", World.pack],
            ["compare", "--book", "psalms", "--out", out, "--exports-root", World.exports, "--pack-dir", World.pack,
             "--hebps-zip", empty / "none.zip"],
            ["english", "--book", "psalms", "--out", out, "--exports-root", World.exports, "--pack-dir", World.pack],
            ["versions", "import", "--out", out],
        ]
        for argv in cases:
            code, _o, err = _run(argv + ["--quiet"])
            self.assertEqual(code, CLI.EXIT_MISSING, (argv, err))

    def test_env_fallbacks(self):
        out = _out("env")
        code, _o, err = _run(["manifest", "--book", "psalms", "--out", out, "--quiet"],
                             env={"CTS_TRILINGUAL_EXPORTS_ROOT": str(World.exports),
                                  "CTS_TRILINGUAL_PACK_DIR": str(World.pack)})
        self.assertEqual(code, 0, err)
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertEqual(man["options"]["exports_root"]["from"], "env CTS_TRILINGUAL_EXPORTS_ROOT")
        code, _o, err = _run(["compare", "--book", "psalms", "--out", out, "--quiet"],
                             env={"CTS_TRILINGUAL_EXPORTS_ROOT": str(World.exports),
                                  "CTS_TRILINGUAL_PACK_DIR": str(World.pack),
                                  "CTS_TRILINGUAL_TARGUM_DIR": str(Path(_SANDBOX) / "no-such-dir")})
        self.assertEqual(code, CLI.EXIT_MISSING, err)

    def test_tvtms_opinion_is_on_by_default_and_read_from_the_context(self):
        def params(out, *flags):
            code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out]
                                 + list(flags) + World.args())
            self.assertEqual(code, 0, err)
            man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
            sec = json.loads((out / "summary" / "compare-21-psalms-c009.json").read_text(encoding="utf-8"))
            self.assertEqual(man["parameters"]["mapping_opinions"], sec["parameters"]["mapping_opinions"])
            d = json.loads(gzip.decompress((out / PS9_JSON).read_bytes()))
            row = next(r for r in d["chapters"][0]["rows"] if r["kind"] == "saints_verse")
            return man["parameters"]["mapping_opinions"], row["mapping_opinions"]

        default, row = params(_out("tvtms_default"))
        self.assertEqual((default["names"], default["source"], row), (["tvtms"], "default", ["tvtms"]))
        self.assertIn("vendored", default["tables"])
        alias, _row = params(_out("tvtms_alias"), "--tvtms-opinion")              # documented no-op alias
        self.assertEqual(alias, default)
        none, row = params(_out("tvtms_none"), "--no-tvtms-opinion")
        self.assertEqual((none["names"], none["source"], row), ([], "none", []))
        # reported from what the context actually uses, never from the flags: tables that cannot be read
        from studio.trilingual import compare as C
        broken = ({}, [{"warning": C.W_OPINION_UNAVAILABLE, "opinion": "tvtms", "reason": "OSError: no tables"}])
        with mock.patch.object(C, "default_opinions", return_value=broken):
            out = _out("tvtms_broken")
            got, row = params(out)
        self.assertEqual((got["names"], got["source"], row), ([], "default", []))
        self.assertEqual(got["unavailable"][0]["reason"], "OSError: no tables")
        self.assertIn("mapping_opinion_unavailable", (out / MD9).read_text(encoding="utf-8"))

    def test_versions_list_without_inputs(self):
        code, out, err = _run(["versions", "list"])
        self.assertEqual(code, 0, err)
        self.assertIn("no version records", out)


class TestSubprocess(unittest.TestCase):
    """``python -m studio.trilingual`` in a fresh process: no database, no engine, the same canonical
    content across runs."""

    def _proc(self, args, cwd, data_dir, seed="0"):
        env = _env_clean()
        env["CTS_DATA_DIR"] = str(data_dir)
        env["CTS_OUTPUT_ROOT"] = str(Path(cwd) / "studio-out")
        env["PYTHONHASHSEED"] = seed
        return subprocess.run([sys.executable, "-B"] + [str(a) for a in args], cwd=str(cwd), env=env,
                              capture_output=True, text=True, timeout=600)

    def test_no_database_and_no_engine(self):
        cwd = Path(tempfile.mkdtemp(prefix="cwd_", dir=_SANDBOX))
        data = Path(tempfile.mkdtemp(prefix="data_", dir=_SANDBOX))
        repo_db = ROOT / "data" / "studio.db"
        before = repo_db.stat().st_mtime if repo_db.exists() else None
        out1 = cwd / "o1"
        r = self._proc(["-m", "studio.trilingual", "compare", "--book", "psalms", "--chapter", "9", "--out", out1]
                       + World.args(), cwd, data)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((out1 / MD9).is_file())
        r = self._proc(["-m", "studio.trilingual", "--help"], cwd, data)
        self.assertEqual(r.returncode, 0)
        self.assertIn("compare", r.stdout)
        self.assertIn("python -m studio.trilingual", r.stdout)
        code = ("import runpy, sys\n"
                "sys.argv = ['studio.trilingual', 'compare', '--book', 'psalms']\n"
                "try:\n"
                "    runpy.run_module('studio.trilingual', run_name='__main__', alter_sys=True)\n"
                "except SystemExit as e:\n"
                "    print('EXIT', e.code)\n"
                "print('ENGINE', 'studio.engine' in sys.modules, 'DB', 'studio.db' in sys.modules)\n")
        r = self._proc(["-c", code], cwd, data)
        self.assertIn("EXIT 2", r.stdout, r.stderr)
        self.assertIn("ENGINE False DB False", r.stdout)
        found = [p for base in (cwd, data, World.base) for p in base.rglob("studio.db")]
        self.assertEqual(found, [])
        self.assertEqual(list(data.iterdir()), [])
        after = repo_db.stat().st_mtime if repo_db.exists() else None
        self.assertEqual(before, after)

    def test_two_runs_have_the_same_canonical_content(self):
        cwd = Path(tempfile.mkdtemp(prefix="cwd_", dir=_SANDBOX))
        data = Path(tempfile.mkdtemp(prefix="data_", dir=_SANDBOX))
        cache = cwd / "cache"
        outs = []
        for i, seed in enumerate(("1", "4242")):
            out = cwd / ("run%d" % i)
            args = ["--exports-root", World.exports, "--pack-dir", World.pack, "--cache-dir", cache, "--quiet",
                    "--out", out]
            r = self._proc(["-m", "studio.trilingual", "all", "--book", "psalms"] + args, cwd, data, seed)
            self.assertEqual(r.returncode, 0, r.stderr)
            r = self._proc(["-m", "studio.trilingual", "bridge", "build"] + args, cwd, data, seed)
            self.assertEqual(r.returncode, 0, r.stderr)
            outs.append(out)
        a, b = _canonical_tree(outs[0]), _canonical_tree(outs[1])
        self.assertEqual(sorted(a), sorted(b))
        diff = [k for k in a if a[k] != b[k]]
        self.assertEqual(diff, [])
        for rel in (PS_DIR + "/21_Psalms_39_Trilingual.md", PS_JSON, RP.WITNESS_JSON, RP.VERSIONS_MD, RP.BRIDGE_MD,
                    RP.BRIDGE_JSON, RP.SUMMARY_NAME, RP.RUN_MARKER, "summary/english.json"):
            self.assertIn(rel, a)
        s = (outs[0] / RP.SUMMARY_NAME).read_text(encoding="utf-8")
        self.assertIn("English reports withheld", s)
        man = json.loads((outs[1] / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertTrue(man["caches"]["bridge"]["reused"])
        for out in outs:
            self.assertEqual(_abs_path_hits(out, [World.base, _SANDBOX, ROOT, cwd]), [])
            scopes = {e["scope"] for e in RP.read_run_marker(out)["files"]}
            self.assertTrue({"compare:psalms", "versions", "bridge", "bridge-links", "witnesses", "run"} <= scopes)


# =====================================================================================================
# real data (skipped when the committed exports / pack are absent)
# =====================================================================================================

#: The real inputs: the readers' defaults (the repository, or ``CTS_TRILINGUAL_EXPORTS_ROOT`` /
#: ``CTS_TRILINGUAL_PACK_DIR`` when set), read at import because ``_run`` hides the CTS_TRILINGUAL_* variables
#: from the CLI.  The snapshot gate (``fx.require_public_snapshot``) reads the same defaults, so exact counts are
#: asserted only when these inputs are the pinned public snapshot.
from studio.trilingual import exports as _EXPORTS  # noqa: E402
from studio.trilingual import pack as _PACK  # noqa: E402

REAL_ROOT = Path(_EXPORTS.default_exports_root())
REAL_PACK_DIR = Path(_PACK.default_pack_dir())
REAL_EXPORTS = all((REAL_ROOT / d).is_dir() for d in ("Saints-Greek-Critical-Text", "Saints-Hebrew-Critical-Text",
                                                       "Saints-Latin-Critical-Text"))
REAL_PACK = (REAL_PACK_DIR / "manifest.json").is_file()


def _real_cache() -> Path:
    env = os.environ.get("CTS_TRILINGUAL_TEST_CACHE")
    if env and Path(env).is_dir() and not M.is_within(env, ROOT):
        return Path(env)
    return Path(_SANDBOX) / "real-cache"


@unittest.skipUnless(REAL_EXPORTS and REAL_PACK, "committed chapter exports / Concordance pack not present")
class TestRealData(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.out = Path(tempfile.mkdtemp(prefix="real_", dir=_SANDBOX)) / "out"
        base = ["--exports-root", REAL_ROOT, "--pack-dir", REAL_PACK_DIR, "--cache-dir", _real_cache(),
                "--quiet", "--out", cls.out]
        cls.r1 = _run(["compare", "--book", "ruth"] + base)
        cls.r2 = _run(["compare", "--book", "psalms", "--chapter", "9-10"] + base)

    def test_runs(self):
        self.assertEqual(self.r1[0], 0, self.r1[2])
        self.assertEqual(self.r2[0], 0, self.r2[2])
        for ch in (1, 2, 3, 4):
            self.assertTrue((self.out / ("02_Judgement/08_Ruth/08_Ruth_%02d_Trilingual.md" % ch)).is_file())
        self.assertTrue((self.out / "02_Judgement/08_Ruth/08_Ruth_Trilingual.json.gz").is_file())
        for ch in (9, 10):
            self.assertTrue((self.out / PS_DIR / ("21_Psalms_%02d_Trilingual.md" % ch)).is_file())
            self.assertTrue((self.out / PS_DIR / ("21_Psalms_%02d_Trilingual.json.gz" % ch)).is_file())
        self.assertFalse((self.out / PS_JSON).exists())

    def test_psalm_9_22_is_mt_10_1(self):
        md = (self.out / MD9).read_text(encoding="utf-8")
        block = md.split("## Psalms 9:22", 1)[1].split("\n## ", 1)[0]
        self.assertIn("| Hebrew | 10:1 |", block)
        self.assertIn("| Greek | 9:22 |", block)

    def test_summary_invariants_and_no_tier5_sigla(self):
        s = (self.out / RP.SUMMARY_NAME).read_text(encoding="utf-8")
        self.assertIn("Books: 2 (ruth, psalms (chapters 9, 10 only))", s)
        sec = json.loads((self.out / "summary" / "compare-08-ruth.json").read_text(encoding="utf-8"))["data"]
        for lang in ("greek", "hebrew", "latin"):
            self.assertEqual(sum(sec["status_counts"][lang].values()), sec["saints_verses"])
        self.assertEqual(sum(sec["latin_follows"].values()), sec["saints_verses"])
        rel = sec["apparatus"].get("lexical_relation") or {}
        self.assertEqual(sum(rel.values()), sec["apparatus"].get("units", 0))
        self.assertNotIn("None/None", _all_text(self.out))
        text = _all_text(self.out)
        for sig in KNOWN_TIER5_SIGLA:
            self.assertNotIn(sig, text)
        self.assertEqual(_abs_path_hits(self.out, [_SANDBOX, ROOT, REAL_ROOT, REAL_PACK_DIR]), [])

    def test_local_mode_invariants(self):
        from studio.trilingual.exports import ExportsReader
        fx.local_mode_invariants(self, ExportsReader(REAL_ROOT), ["ruth"])

    def test_exact_counts_on_the_public_snapshot(self):
        fx.require_public_snapshot(self, exports=True, pack=True, what="Ruth comparison counts")
        sec = json.loads((self.out / "summary" / "compare-08-ruth.json").read_text(encoding="utf-8"))["data"]
        self.assertEqual((sec["chapters"], sec["saints_verses"]), REAL_RUTH["chapters_verses"])
        self.assertEqual(sec["status_counts"], REAL_RUTH["status_counts"])
        self.assertEqual((sec["apparatus"]["units"], sec["apparatus"]["readings"]), REAL_RUTH["apparatus_units_readings"])


#: Measured by this generator on the public snapshot (GitHub main 8cba0d5 exports + Concordance pack), Ruth
#: whole book, open mode, TVTMS opinion on (default), 5 Dec 2026.
REAL_RUTH = {"chapters_verses": (4, 85),
             "status_counts": {"greek": {"aligned": 85}, "hebrew": {"aligned": 85}, "latin": {"aligned": 85}},
             "apparatus_units_readings": (101, 207)}


if __name__ == "__main__":
    unittest.main()
