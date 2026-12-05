"""Tests for the trilingual layer's command line, writers and manifests (``studio/trilingual/cli.py``,
``report.py``, ``manifest.py``, ``__main__.py`` and the ``trilingual`` hook of the root ``cli.py``).

The Studio is pointed at a fresh temporary folder (CTS_DATA_DIR / CTS_OUTPUT_ROOT) before ``studio`` is
imported (AGENTS.md invariant 1).  Groups:

* synthetic: chapter exports (Psalms 9-11 in three languages and a Greek Psalms 39 mixing open and
  local-only witnesses) and a small Concordance pack written by ``tests/trilingual_fixtures.py`` into
  temporary folders; the CLI is run in-process (``cli.main``) and as a subprocess (``python -m
  studio.trilingual`` and ``python cli.py trilingual``): files, the licence gate, refusals and exit codes,
  determinism (two runs with different hash seeds give identical bytes apart from ``manifest.json``), no
  ``studio.db`` anywhere, the root hook never imports the engine;
* real data: the committed chapter exports and Concordance pack of this checkout for Ruth and Psalms 9-10
  (skipped when absent).  The bridge and the lemmatizer are built once into a temporary folder (about a
  minute), or into ``CTS_TRILINGUAL_TEST_CACHE`` when that names a folder outside the repository.

Run:  python3 -B -m unittest tests.test_trilingual_cli -v
"""

from __future__ import annotations

import gzip
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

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

class TestCompareCommand(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.out = _out("compare")
        cls.code, cls.stdout, cls.stderr = _run(["compare", "--book", "psalms", "--chapter", "9-10", "--out", cls.out]
                                                + World.args())

    def test_exit_and_files(self):
        self.assertEqual(self.code, 0, self.stderr)
        for rel in (PS_DIR + "/21_Psalms_09_Trilingual.md", PS_DIR + "/21_Psalms_10_Trilingual.md",
                    PS_DIR + "/21_Psalms_Trilingual.json.gz", RP.SUMMARY_NAME, RP.MANIFEST_NAME,
                    "summary/compare-21-psalms.json"):
            self.assertTrue((self.out / rel).is_file(), rel)
        self.assertFalse((self.out / PS_DIR / "21_Psalms_11_Trilingual.md").exists())
        self.assertFalse((self.out / RP.LOCAL_MARKER).exists())

    def test_book_json(self):
        d = json.loads(gzip.decompress((self.out / PS_DIR / "21_Psalms_Trilingual.json.gz").read_bytes()))
        self.assertEqual(d["schema"], RP.SCHEMA_BOOK)
        self.assertTrue(d["open_only"])
        self.assertIn("never a vote", d["label"])
        self.assertEqual([c["chapter"] for c in d["chapters"]], [9, 10])
        self.assertNotIn("seconds", json.dumps(d["summary"]))
        row = next(r for r in d["chapters"][0]["rows"] if r.get("verse") == 22 and r["kind"] == "saints_verse")
        self.assertEqual(row["langs"]["hebrew"]["refs"][0]["ref"], [10, 1])
        self.assertEqual(row["langs"]["hebrew"]["refs"][0]["text"], fx.placeholder("hebrew", "psalms", 10, 1))
        self.assertTrue(any(x["name"] == "exports/greek" and x["sha256"] for x in d["inputs"]))

    def test_markdown_shows_refs_statuses_and_labels(self):
        md = (self.out / PS_DIR / "21_Psalms_09_Trilingual.md").read_text(encoding="utf-8")
        self.assertIn("never a vote", md)
        self.assertIn("*statistical*", md)
        self.assertIn("*heuristic*", md)
        block = md.split("## Psalms 9:22", 1)[1].split("\n## ", 1)[0]
        self.assertIn("| Hebrew | 10:1 | `aligned`", block)
        self.assertIn(fx.placeholder("hebrew", "psalms", 10, 1), block)
        five = md.split("## Psalms 9:5\n", 1)[1].split("\n## ", 1)[0]
        self.assertIn("`missing_material`", five)       # Latin 9:5 was left out of its file

    def test_summary_counts(self):
        s = (self.out / RP.SUMMARY_NAME).read_text(encoding="utf-8")
        sec = json.loads((self.out / "summary" / "compare-21-psalms.json").read_text(encoding="utf-8"))
        data = sec["data"]
        self.assertEqual(data["chapters"], 2)
        n = data["saints_verses"]
        self.assertGreater(n, 0)
        for lang in ("greek", "hebrew", "latin"):
            self.assertEqual(sum(data["status_counts"][lang].values()), n)
        self.assertEqual(data["status_counts"]["latin"].get("missing_material"), 1)
        self.assertIn("### Status per language", s)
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
        self.assertIn(PS_DIR + "/21_Psalms_09_Trilingual.md", rels)
        self.assertNotIn(str(World.base), json.dumps(man))        # input paths are labelled, not absolute
        self.assertIn("<exports-root>", json.dumps(man))
        self.assertIn("thresholds", man["parameters"])
        self.assertEqual(set(man["caches"]), {"bridge", "lemmatizer"})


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

    def test_local_output_is_marked_and_kept_apart(self):
        out = _out("gate_local")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "39", "--include-local-only", "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        self.assertTrue((out / RP.LOCAL_MARKER).is_file())
        text = _all_text(out)
        self.assertIn("LOCAL-ONLY OUTPUT", (out / PS_DIR / "21_Psalms_39_Trilingual.md").read_text(encoding="utf-8"))
        self.assertTrue(any(s in text for s in fx.LOCAL_ONLY_SIGLA), "local run should show local-only sigla")
        self.assertFalse(json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))["open_only"])
        # an open run never writes into (or summarises) a local-only folder
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--out", out] + World.args())
        self.assertEqual(code, CLI.EXIT_USAGE)
        self.assertIn("local-only", err)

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
        self.assertEqual(rep["english"]["source"], "<english-dir>/Psalms.txt")
        self.assertNotIn(str(World.english), _all_text(out))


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

    def test_tvtms_opinion_is_opt_in_and_recorded(self):
        out = _out("tvtms")
        code, _o, err = _run(["compare", "--book", "psalms", "--chapter", "9", "--tvtms-opinion", "--out", out]
                             + World.args())
        self.assertEqual(code, 0, err)
        man = json.loads((out / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertEqual(man["parameters"]["mapping_opinions"], ["tvtms"])
        sec = json.loads((out / "summary" / "compare-21-psalms.json").read_text(encoding="utf-8"))
        self.assertEqual(sec["parameters"]["mapping_opinions"], ["tvtms"])

    def test_versions_list_without_inputs(self):
        code, out, err = _run(["versions", "list"])
        self.assertEqual(code, 0, err)
        self.assertIn("no version records", out)


class TestSubprocess(unittest.TestCase):
    """``python -m studio.trilingual`` and ``python cli.py trilingual`` in a fresh process: no database,
    no engine, byte-identical output across runs."""

    def _proc(self, args, cwd, data_dir, seed="0"):
        env = _env_clean()
        env["CTS_DATA_DIR"] = str(data_dir)
        env["CTS_OUTPUT_ROOT"] = str(Path(cwd) / "studio-out")
        env["PYTHONHASHSEED"] = seed
        return subprocess.run([sys.executable, "-B"] + [str(a) for a in args], cwd=str(cwd), env=env,
                              capture_output=True, text=True, timeout=600)

    def test_no_database_and_root_hook(self):
        cwd = Path(tempfile.mkdtemp(prefix="cwd_", dir=_SANDBOX))
        data = Path(tempfile.mkdtemp(prefix="data_", dir=_SANDBOX))
        repo_db = ROOT / "data" / "studio.db"
        before = repo_db.stat().st_mtime if repo_db.exists() else None
        out1, out2 = cwd / "o1", cwd / "o2"
        r = self._proc(["-m", "studio.trilingual", "compare", "--book", "psalms", "--chapter", "9", "--out", out1]
                       + World.args(), cwd, data)
        self.assertEqual(r.returncode, 0, r.stderr)
        r = self._proc([ROOT / "cli.py", "trilingual", "compare", "--book", "psalms", "--chapter", "9", "--out", out2]
                       + World.args(), cwd, data)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((out2 / PS_DIR / "21_Psalms_09_Trilingual.md").is_file())
        r = self._proc([ROOT / "cli.py", "trilingual", "compare", "--book", "psalms"], cwd, data)
        self.assertEqual(r.returncode, CLI.EXIT_USAGE, r.stderr)
        r = self._proc([ROOT / "cli.py", "trilingual", "--help"], cwd, data)
        self.assertEqual(r.returncode, 0)
        self.assertIn("compare", r.stdout)
        self.assertIn("cli.py trilingual", r.stdout)
        found = [p for base in (cwd, data, World.base) for p in base.rglob("studio.db")]
        self.assertEqual(found, [])
        self.assertEqual(list(data.iterdir()), [])
        after = repo_db.stat().st_mtime if repo_db.exists() else None
        self.assertEqual(before, after)

    def test_root_hook_never_imports_the_engine(self):
        cwd = Path(tempfile.mkdtemp(prefix="cwd_", dir=_SANDBOX))
        data = Path(tempfile.mkdtemp(prefix="data_", dir=_SANDBOX))
        code = ("import runpy, sys\n"
                "sys.argv = ['cli.py', 'trilingual', 'compare', '--book', 'psalms']\n"
                "try:\n"
                "    runpy.run_path(%r, run_name='__main__')\n"
                "except SystemExit as e:\n"
                "    print('EXIT', e.code)\n"
                "print('ENGINE', 'studio.engine' in sys.modules, 'DB', 'studio.db' in sys.modules)\n" % str(ROOT / "cli.py"))
        r = self._proc(["-c", code], cwd, data)
        self.assertIn("EXIT 2", r.stdout, r.stderr)
        self.assertIn("ENGINE False", r.stdout)

    def test_two_runs_are_byte_identical(self):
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
        a, b = _tree_bytes(outs[0]), _tree_bytes(outs[1])
        self.assertEqual(sorted(a), sorted(b))
        diff = [k for k in a if a[k] != b[k]]
        self.assertEqual(diff, [])
        for rel in (PS_DIR + "/21_Psalms_39_Trilingual.md", RP.WITNESS_JSON, RP.VERSIONS_MD, RP.BRIDGE_MD,
                    RP.BRIDGE_JSON, RP.SUMMARY_NAME, "summary/english.json"):
            self.assertIn(rel, a)
        s = a[RP.SUMMARY_NAME].decode("utf-8")
        self.assertIn("English reports withheld", s)
        man = json.loads((outs[1] / RP.MANIFEST_NAME).read_text(encoding="utf-8"))
        self.assertTrue(man["caches"]["bridge"]["reused"])


# =====================================================================================================
# real data (skipped when the committed exports / pack are absent)
# =====================================================================================================

REAL_EXPORTS = all((ROOT / d).is_dir() for d in ("Saints-Greek-Critical-Text", "Saints-Hebrew-Critical-Text",
                                                  "Saints-Latin-Critical-Text"))
REAL_PACK = (ROOT / "Saints-Concordance-Pack" / "manifest.json").is_file()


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
        base = ["--exports-root", ROOT, "--pack-dir", ROOT / "Saints-Concordance-Pack", "--cache-dir", _real_cache(),
                "--quiet", "--out", cls.out]
        cls.r1 = _run(["compare", "--book", "ruth"] + base)
        cls.r2 = _run(["compare", "--book", "psalms", "--chapter", "9-10"] + base)

    def test_runs(self):
        self.assertEqual(self.r1[0], 0, self.r1[2])
        self.assertEqual(self.r2[0], 0, self.r2[2])
        for ch in (1, 2, 3, 4):
            self.assertTrue((self.out / ("02_Judgement/08_Ruth/08_Ruth_%02d_Trilingual.md" % ch)).is_file())
        for ch in (9, 10):
            self.assertTrue((self.out / PS_DIR / ("21_Psalms_%02d_Trilingual.md" % ch)).is_file())

    def test_psalm_9_22_is_mt_10_1(self):
        md = (self.out / PS_DIR / "21_Psalms_09_Trilingual.md").read_text(encoding="utf-8")
        block = md.split("## Psalms 9:22", 1)[1].split("\n## ", 1)[0]
        self.assertIn("| Hebrew | 10:1 |", block)
        self.assertIn("| Greek | 9:22 |", block)

    def test_summary_has_both_books_and_no_tier5_sigla(self):
        s = (self.out / RP.SUMMARY_NAME).read_text(encoding="utf-8")
        self.assertIn("Books: 2 (ruth, psalms)", s)
        sec = json.loads((self.out / "summary" / "compare-08-ruth.json").read_text(encoding="utf-8"))["data"]
        self.assertEqual(sum(sec["status_counts"]["greek"].values()), sec["saints_verses"])
        text = _all_text(self.out)
        for sig in KNOWN_TIER5_SIGLA:
            self.assertNotIn(sig, text)


if __name__ == "__main__":
    unittest.main()
