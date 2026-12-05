"""Repository hygiene of the trilingual comparison layer (``studio/trilingual/``), checked statically.

(a) No file of the layer, its tests or its documentation carries an absolute local path of a development machine
    (this build container's home and scratch folders, or a Windows / macOS user folder).  Synthetic fixtures use
    placeholder user names (``someone``, ``example`` ...), which are allowed.
(b) Vendored data files are small (``VENDORED_BUDGET_BYTES`` each, measured on disk) and carry provenance and
    licence / attribution fields.
(c) No module of the layer (and no trilingual test module) imports ``studio.engine``, ``studio.collator``, the
    gatekeeper (``studio.brains``), ``studio.db`` or the exporter's writers; ``studio.exporter.KNOWN_TIER5_SIGLA``
    and the two pure scrub helpers are the only exporter names allowed (AGENTS.md, trilingual section, item 1).
(d) The root ``cli.py`` and ``app.py`` reach no ``studio`` module outside the allowed set of the existing invariant
    ``tests/test_concordance.py::test_app_and_cli_only_talk_to_engine`` (that test checks ``from studio... import``;
    this one adds plain ``import studio...`` statements and dynamic imports such as ``importlib.import_module``,
    reading the allowed set from that test so there is one source of truth).

Everything here reads source files only: ``studio`` is never imported, so no database or output folder is
created.  The CTS_DATA_DIR / CTS_OUTPUT_ROOT sandbox is still set first, as AGENTS.md invariant 1 asks of every
test module.  Paths are built with pathlib, so the checks run unchanged on Windows.
"""

from __future__ import annotations

import ast
import gzip
import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

_OWN_SANDBOX = None
if "CTS_DATA_DIR" not in os.environ:
    _OWN_SANDBOX = tempfile.mkdtemp(prefix="cts_tri_hygiene_")
    os.environ["CTS_DATA_DIR"] = os.path.join(_OWN_SANDBOX, "data")
    os.environ.setdefault("CTS_OUTPUT_ROOT", os.path.join(_OWN_SANDBOX, "out"))

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "studio" / "trilingual"
TESTS = ROOT / "tests"
DOC = ROOT / "docs" / "TRILINGUAL-COMPARISON.md"

# (b) Budget per vendored file, on disk (a .gz file is measured compressed).  When this test was written the largest
# was studio/trilingual/vendored/swete_nt_quotations.json, 276,638 bytes, and the eight files totalled 475,828 bytes
# (working tree of branch claude/great-maxwell-kzbpt9, 5 Dec 2026).
VENDORED_BUDGET_BYTES = 400 * 1024


def tearDownModule() -> None:
    if _OWN_SANDBOX:
        shutil.rmtree(_OWN_SANDBOX, ignore_errors=True)


def _rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def _layer_files() -> list[Path]:
    """Every file of the layer (package incl. vendored data, its tests and its documentation), no bytecode."""
    files = [p for p in PACKAGE.rglob("*")
             if p.is_file() and "__pycache__" not in p.parts and p.suffix not in (".pyc", ".pyo")]
    files += sorted(TESTS.glob("test_trilingual_*.py"))
    files += [p for p in (TESTS / "trilingual_fixtures.py", DOC) if p.exists()]
    return sorted(set(files))


def _read_text(p: Path) -> str:
    data = p.read_bytes()
    if p.name.endswith(".gz"):
        data = gzip.decompress(data)
    return data.decode("utf-8", errors="replace")


# ---------------------------------------------------------------------------------------------------------------
# (a) absolute local paths
# ---------------------------------------------------------------------------------------------------------------
# Built from pieces so that this file does not contain the very strings it looks for.
_CONTAINER_PATHS = ("/" + "home" + "/" + "user", "/" + "tmp" + "/" + "claude-0")
_SEP = r"(?:\\|/)+"
_WINDOWS_USER = re.compile(r"(?<![A-Za-z])[A-Za-z]:" + _SEP + r"(?:Users|Documents and Settings)" + _SEP
                           + r"([^\\/\s\"'<>|]+)", re.IGNORECASE)
_MAC_USER = re.compile(r"(?<![\w.~])/" + "Users" + r"/([^/\s\"'<>]+)")
# Placeholder user names that synthetic fixtures and examples may use (e.g. the Windows manifest fixture and the
# absolute-path detector cases in tests/test_trilingual_versions.py); any other user name is taken to be a real
# machine's.
_PLACEHOLDER_USERS = {"someone", "me", "example", "user", "username", "<user>", "%username%", "<username>",
                      "yourname", "<you>", "you", "name", "<name>", "owner", "test", "alice", "bob", "public",
                      "default", "...", "…"}


def local_path_hits(text: str) -> list[str]:
    hits = [needle for needle in _CONTAINER_PATHS if needle in text]
    for rx in (_WINDOWS_USER, _MAC_USER):
        for m in rx.finditer(text):
            if m.group(1).strip().lower() not in _PLACEHOLDER_USERS:
                hits.append(m.group(0))
    return hits


class NoLocalAbsolutePaths(unittest.TestCase):
    def test_detector_on_synthetic_text(self):
        home = _CONTAINER_PATHS[0]
        self.assertEqual(local_path_hits("see %s/repo/x.py" % home), [home])
        self.assertTrue(local_path_hits("C:\\" + "Users\\Jane Doe\\Studio\\a.json"))
        self.assertTrue(local_path_hits("D:/" + "Users/jdoe/x"))
        self.assertTrue(local_path_hits("/" + "Users/jdoe/Documents/x"))
        self.assertEqual(local_path_hits("C:\\\\" + "Users\\\\someone\\\\Studio\\\\x.json"), [])   # placeholder
        self.assertEqual(local_path_hits("Saints-Hebrew-Critical-Text/04_Tier4/x.json, ./a\\b.json"), [])

    def test_layer_files_carry_no_local_absolute_path(self):
        files = _layer_files()
        self.assertIn(PACKAGE / "__init__.py", files)
        self.assertTrue(DOC.exists(), _rel(DOC))
        bad = {}
        for p in files:
            hits = local_path_hits(_read_text(p))
            if hits:
                bad[_rel(p)] = sorted(set(hits))[:5]
        self.assertEqual(bad, {}, "absolute local paths found (use repository-relative paths or placeholders)")


# ---------------------------------------------------------------------------------------------------------------
# (b) vendored data: size budget, provenance and licence fields
# ---------------------------------------------------------------------------------------------------------------
# Per known file: key paths that must be present and non-empty ('*' = every value of a dict / item of a list).
# 'licence' None = the file holds no third-party content (reason given); its provenance is still required.
_KNOWN_VENDORED = {
    "vendored/brooke_mclean_verified.json": {
        "provenance": ["editions.*.edition", "entries.*.source_url", "entries.*.verified_by", "entries.*.verified_how"],
        "licence": ["editions.*.licence", "entries.*.licence"]},
    "vendored/english_sources.json": {
        "provenance": ["repository", "commit", "raw_url_template"], "licence": ["licence"]},
    "vendored/swete_nt_quotations.json": {
        "provenance": ["source.title", "source.url"], "licence": ["source.licence"]},
    "vendored/number_words.json": {
        "provenance": ["schema", "description", "provenance.compiled_by", "provenance.keys_from",
                       "provenance.checked_by", "provenance.review"],
        "licence": ["licence"]},
    "vendored/public_snapshot.json": {
        "provenance": ["repo_commit", "method", "measured", "provenance.inputs", "provenance.computed_by"],
        "licence": ["licence"]},
    "versions/vendored/sefaria_known_licences.json": {
        "provenance": ["_about", "_decided", "entries.*.reason"], "licence": ["entries.*.licence"]},
    "versions/vendored/sword_v11n_kjv_vulg.json": {
        "provenance": ["_source_url", "_source_sha256", "_changes"], "licence": ["_attribution"]},
    "versions/vendored/tvtms_compact.json.gz": {
        "provenance": ["_source.repository", "_source.commit", "_source.sha256", "_changes"],
        "licence": ["_attribution"]},
}
# For a vendored file not listed above: at least one top-level provenance key and a licence / attribution key
# within three levels.
_PROVENANCE_KEYS = {"source", "_source", "_source_url", "source_url", "repository", "repo_commit", "editions",
                    "provenance", "_provenance", "_attribution", "attribution", "_about"}
_LICENCE_KEY = re.compile(r"licen[cs]e|attribution", re.IGNORECASE)
_LICENCE_WORDS = re.compile(r"\bCC[ -]?BY|CC0|Creative Commons|Public Domain|L?GPL|\bMIT\b|licen[cs]e", re.IGNORECASE)


def _vendored_files() -> list[Path]:
    return sorted(p for d in PACKAGE.rglob("vendored") if d.is_dir() for p in d.rglob("*")
                  if p.is_file() and "__pycache__" not in p.parts)


def _values_at(obj, path: str) -> list:
    """Values at a dotted key path; '*' expands every dict value / list item.  Missing keys yield nothing."""
    level = [obj]
    for part in path.split("."):
        nxt = []
        for o in level:
            if part == "*":
                nxt.extend(o.values() if isinstance(o, dict) else o if isinstance(o, list) else [])
            elif isinstance(o, dict) and part in o:
                nxt.append(o[part])
        level = nxt
    return level


def _path_ok(obj, path: str) -> bool:
    vals = _values_at(obj, path)
    if not vals:
        return False
    if "*" in path:   # every expanded item must carry the key: count containers vs values
        containers = _values_at(obj, path.rsplit(".", 1)[0])
        if len(vals) != len(containers):
            return False
    return all(v not in (None, "", [], {}) for v in vals)


def _keys_within(obj, depth: int) -> set:
    keys: set = set()
    if depth < 0:
        return keys
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(str(k))
            keys |= _keys_within(v, depth - 1)
    elif isinstance(obj, list):
        for v in obj[:50]:
            keys |= _keys_within(v, depth - 1)
    return keys


def _load_json(p: Path):
    return json.loads(_read_text(p))


class VendoredData(unittest.TestCase):
    def test_field_contract_helpers(self):
        doc = {"source": {"url": "https://example.org/x", "licence": "Public Domain"},
               "entries": [{"licence": "CC BY 4.0"}, {"licence": ""}], "editions": {"a": {"licence": "PD"}, "b": {}}}
        self.assertTrue(_path_ok(doc, "source.url"))
        self.assertFalse(_path_ok(doc, "source.sha256"))
        self.assertFalse(_path_ok(doc, "entries.*.licence"))          # one entry has an empty licence
        self.assertFalse(_path_ok(doc, "editions.*.licence"))         # one edition lacks the key
        doc["entries"][1]["licence"] = "unknown"
        doc["editions"]["b"]["licence"] = "CC BY-SA 4.0"
        self.assertTrue(_path_ok(doc, "entries.*.licence") and _path_ok(doc, "editions.*.licence"))
        self.assertIn("licence", _keys_within(doc, 3))

    def test_vendored_files_are_within_budget(self):
        files = _vendored_files()
        self.assertTrue(files, "no vendored files found")
        over = {_rel(p): p.stat().st_size for p in files if p.stat().st_size > VENDORED_BUDGET_BYTES}
        self.assertEqual(over, {}, "vendored files over %d bytes each" % VENDORED_BUDGET_BYTES)

    def test_vendored_files_carry_provenance_and_licence(self):
        problems = {}
        for p in _vendored_files():
            key = p.relative_to(PACKAGE).as_posix()
            if not (p.name.endswith(".json") or p.name.endswith(".json.gz")):
                problems[key] = "not JSON / JSON.gz: give it a JSON provenance record or list it here"
                continue
            try:
                data = _load_json(p)
            except (ValueError, OSError) as exc:
                problems[key] = "unreadable: %s" % exc
                continue
            if not isinstance(data, dict):
                problems[key] = "top level is not an object (no room for provenance fields)"
                continue
            spec = _KNOWN_VENDORED.get(key)
            if spec is None:
                if not (_PROVENANCE_KEYS & set(data)):
                    problems[key] = "no top-level provenance key (one of %s)" % sorted(_PROVENANCE_KEYS)
                elif not any(_LICENCE_KEY.search(k) for k in _keys_within(data, 3)):
                    problems[key] = "no licence / attribution key"
                continue
            missing = [path for path in spec["provenance"] if not _path_ok(data, path)]
            if spec["licence"] is None:
                self.assertTrue(spec.get("reason"), key)
            else:
                missing += [path for path in spec["licence"] if not _path_ok(data, path)]
                for path in spec["licence"]:
                    if path.endswith("_attribution"):
                        if not all(_LICENCE_WORDS.search(str(v)) for v in _values_at(data, path)):
                            missing.append(path + " (names no licence)")
            if missing:
                problems[key] = "missing or empty: %s" % ", ".join(missing)
        self.assertEqual(problems, {})

    def test_known_table_names_existing_files(self):
        present = {p.relative_to(PACKAGE).as_posix() for p in _vendored_files()}
        self.assertEqual(sorted(set(_KNOWN_VENDORED) - present), [],
                         "a vendored file listed in this test is gone: update _KNOWN_VENDORED")


# ---------------------------------------------------------------------------------------------------------------
# (c) forbidden imports in the layer
# ---------------------------------------------------------------------------------------------------------------
_FORBIDDEN_PREFIXES = ("studio.engine", "studio.collator", "studio.brains", "studio.db")
_EXPORTER = "studio.exporter"
_EXPORTER_ALLOWED = {"KNOWN_TIER5_SIGLA", "scrub_chapter_for_open_export", "scrub_verse_for_open_export"}
_DYNAMIC_IMPORTERS = {"import_module", "__import__"}


def _module_package(p: Path, root: Path) -> list[str]:
    """Dotted package of a source file below ``root`` ('studio/trilingual/x.py' -> ['studio', 'trilingual'];
    an __init__.py is its own package).  tests/ is not a package: []."""
    parts = p.relative_to(root).with_suffix("").parts
    return list(parts[:-1]) if parts and parts[0] == "studio" else []


def _resolve(pkg: list[str], level: int, module: str | None) -> str:
    if level == 0:
        return module or ""
    base = pkg[: len(pkg) - (level - 1)] if level - 1 <= len(pkg) else []
    return ".".join(base + ([module] if module else []))


def _call_name(node: ast.Call) -> str | None:
    fn = node.func
    return fn.attr if isinstance(fn, ast.Attribute) else fn.id if isinstance(fn, ast.Name) else None


def imported_names(p: Path, root: Path = ROOT) -> list[tuple[str, int]]:
    """(target, line) for every import in a source file: 'pkg.mod' for modules, and for from-imports also
    'pkg.mod:Name' and 'pkg.mod.Name' (so 'from studio import engine' is seen as studio.engine); relative imports
    resolved; string literals given to importlib.import_module / __import__ included."""
    tree = ast.parse(p.read_text(encoding="utf-8"), filename=p.name)
    pkg = _module_package(p, root)
    out: list[tuple[str, int]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [(a.name, node.lineno) for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            mod = _resolve(pkg, node.level, node.module)
            out.append((mod, node.lineno))
            for a in node.names:
                out.append(("%s:%s" % (mod, a.name), node.lineno))
                out.append(("%s.%s" % (mod, a.name) if mod else a.name, node.lineno))
        elif isinstance(node, ast.Call) and _call_name(node) in _DYNAMIC_IMPORTERS and node.args \
                and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            target = node.args[0].value
            if target.startswith(".") and len(node.args) > 1 and isinstance(node.args[1], ast.Constant):
                dots = len(target) - len(target.lstrip("."))
                target = _resolve(str(node.args[1].value).split("."), dots, target.lstrip(".") or None)
            out.append((target, node.lineno))
    return out


def forbidden_imports(p: Path, root: Path = ROOT) -> list[str]:
    names = imported_names(p, root)
    where = lambda line: "%s:%d" % (p.relative_to(root).as_posix(), line)  # noqa: E731
    bad = []
    for target, line in names:
        mod, _, name = target.partition(":")
        if any(mod == f or mod.startswith(f + ".") for f in _FORBIDDEN_PREFIXES) or "gatekeep" in target.lower():
            bad.append("%s %s" % (where(line), target))
        elif name and mod == _EXPORTER and name not in _EXPORTER_ALLOWED:
            bad.append("%s %s (exporter name not allowed)" % (where(line), target))
        elif not name and mod == _EXPORTER and not any(t.startswith(_EXPORTER + ":") and ln == line
                                                       for t, ln in names):
            bad.append("%s %s (the whole exporter module)" % (where(line), mod))
        elif not name and (mod == "test_studio" or mod.endswith(".test_studio")):
            bad.append("%s imports tests/test_studio.py" % where(line))
    return bad


class LayerImports(unittest.TestCase):
    def test_detector_on_synthetic_modules(self):
        root = Path(tempfile.mkdtemp(prefix="cts_tri_hygiene_probe_"))
        try:
            pkg = root / "studio" / "trilingual" / "versions"
            pkg.mkdir(parents=True)
            probe = pkg / "probe.py"
            probe.write_text("import json\nimport studio.engine\nfrom ... import collator\n"
                             "from ...exporter import KNOWN_TIER5_SIGLA, export_chapter_files\n"
                             "from studio.exporter import scrub_verse_for_open_export\n"
                             "from studio import exporter\nimport importlib\nimportlib.import_module('studio.db')\n"
                             "importlib.import_module('.textual_analysis', 'studio.brains')\n"
                             "from studio.brains.base import apply_model_gatekeeper_opinion\n"
                             "from .. import refs\nfrom ...lexica import versification\n", encoding="utf-8")
            self.assertEqual(_resolve(["studio", "trilingual", "versions"], 3, "collator"), "studio.collator")
            self.assertEqual(_resolve(["studio", "trilingual"], 1, "refs"), "studio.trilingual.refs")
            joined = "\n".join(forbidden_imports(probe, root))
            for expected in ("probe.py:2 studio.engine", "probe.py:3 studio.collator", "export_chapter_files",
                             "probe.py:6 studio.exporter (the whole exporter module)", "probe.py:8 studio.db",
                             "probe.py:9 studio.brains.textual_analysis", "apply_model_gatekeeper_opinion"):
                self.assertIn(expected, joined)
            for allowed in ("KNOWN_TIER5_SIGLA", "scrub_verse_for_open_export", "json", "refs", "versification",
                            "probe.py:4 studio.exporter (the whole"):
                self.assertNotIn(allowed, joined)
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_layer_and_its_tests_import_no_voting_or_writer_module(self):
        files = sorted(p for p in PACKAGE.rglob("*.py") if "__pycache__" not in p.parts)
        files += sorted(TESTS.glob("test_trilingual_*.py"))
        files += [p for p in (TESTS / "trilingual_fixtures.py",) if p.exists()]
        self.assertIn(PACKAGE / "compare.py", files)
        bad = []
        for p in files:
            try:
                bad += forbidden_imports(p)
            except SyntaxError as exc:
                bad.append("%s: does not parse (%s)" % (_rel(p), exc))
        self.assertEqual(bad, [])


# ---------------------------------------------------------------------------------------------------------------
# (d) root cli.py / app.py
# ---------------------------------------------------------------------------------------------------------------
_EXISTING_INVARIANT = ("test_concordance.py", "test_app_and_cli_only_talk_to_engine")


def _existing_allowed_set() -> set:
    """The allowed studio modules of tests/test_concordance.py::test_app_and_cli_only_talk_to_engine (read with
    ast, not imported: that module needs tkinter and re-points the sandbox)."""
    path = TESTS / _EXISTING_INVARIANT[0]
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == _EXISTING_INVARIANT[1]:
            for sub in ast.walk(node):
                if isinstance(sub, ast.Set) and sub.elts and all(
                        isinstance(e, ast.Constant) and isinstance(e.value, str) for e in sub.elts):
                    return {e.value for e in sub.elts}
    raise AssertionError("%s::%s (or its allowed-module set) not found; this test reads its allowed set from there"
                         % _EXISTING_INVARIANT)


def entry_point_violations(path: Path, allowed: set) -> list[str]:
    """Plain `import ...` statements and dynamic imports (importlib.import_module, __import__, runpy, spec loaders)
    in a root entry point that reach a studio module outside ``allowed`` or anything named trilingual; a dynamic
    import without a literal target counts as a violation (it cannot be checked)."""
    bad = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"), filename=path.name)):
        targets = []
        if isinstance(node, ast.Import):
            targets = [a.name for a in node.names]
        elif isinstance(node, ast.Call):
            name = _call_name(node)
            if name in _DYNAMIC_IMPORTERS or name in ("spec_from_file_location", "run_module", "run_path"):
                targets = [a.value for a in node.args if isinstance(a, ast.Constant)
                           and isinstance(a.value, str)] or ["<non-literal %s>" % name]
        for t in targets:
            if (t.startswith("studio") and t not in allowed) or t.startswith("<non-literal") or "trilingual" in t:
                bad.append((node.lineno, "%s:%d %s" % (path.name, node.lineno, t)))
    return [text for _line, text in sorted(bad)]


class RootEntryPoints(unittest.TestCase):
    def test_existing_invariant_allows_only_engine_catalog_and_brains_base(self):
        self.assertEqual(_existing_allowed_set(), {"studio.engine", "studio.catalog", "studio.brains.base"})

    def test_detector_on_a_synthetic_hook(self):
        d = Path(tempfile.mkdtemp(prefix="cts_tri_hygiene_cli_"))
        try:
            probe = d / "cli.py"
            # the shape of the root hook removed in fix round 2 (importlib past the from-import invariant)
            probe.write_text("import sys\nimport importlib\nimport studio.lexica\n"
                             "if sys.argv[1:2] == ['trilingual']:\n"
                             "    importlib.import_module('studio.trilingual.cli').main(sys.argv[2:])\n"
                             "name = 'x'\n__import__(name)\nfrom studio.engine import CriticalTextEngine\n",
                             encoding="utf-8")
            self.assertEqual(entry_point_violations(probe, _existing_allowed_set()),
                             ["cli.py:3 studio.lexica", "cli.py:5 studio.trilingual.cli",
                              "cli.py:7 <non-literal __import__>"])
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_cli_and_app_reach_no_other_studio_module(self):
        """Complements the existing invariant (which checks `from studio... import`): plain `import studio...`
        statements and dynamic imports must stay in the same allowed set, so no hook reaches studio.trilingual
        (or any other module) past that test.  The entry point of the layer is `python -m studio.trilingual`."""
        allowed = _existing_allowed_set()
        bad = []
        for fname in ("cli.py", "app.py"):
            bad += entry_point_violations(ROOT / fname, allowed)
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
