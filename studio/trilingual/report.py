"""Writers of the trilingual layer's outputs (Markdown, JSON, JSON.gz).  Informational; never a vote.

Every writer goes through a ``ReportWriter`` bound to one explicit output folder (``--out``).  Nothing is
written anywhere else: never into ``studio.db``, ``data/``, a ``Saints-*-Critical-Text`` folder or the
Concordance pack (``check_output_dir`` refuses those, an input folder, the repository folder itself and
its parents).

Licence gate (build spec section 6).  ``open_only=True`` (the default) is for anything that may be committed
or published: the comparison objects handed in were built through the open gate (``ExportsReader``,
``registry.records(open_only=True)``), the English check is written only when the English source is open,
and local-only material leaves no text, siglum or count behind.  ``open_only=False`` (local reports) is
refused unless the output folder lies OUTSIDE the repository tree; such a folder gets the marker file
``LOCAL-ONLY-OUTPUT.txt`` and a banner in every Markdown file.

Output-folder safety (the same rules as ``versions.registry.write_records``).  Every run leaves a run marker
``.trilingual-output.json`` (``RUN_MARKER``: the mode ``open`` | ``local_only`` and every product file with
its sha256 and *scope*, e.g. ``compare:psalms``, ``english:psalms``, ``quotations``).  Before anything is
written (``ReportWriter.begin``):

* an open run refuses a folder whose marker says ``local_only`` (and a local run one marked ``open``);
* a folder holding trilingual product files but no marker (legacy output, or output of a failed copy) is
  refused: its files cannot be verified, so nothing there is overwritten or removed (the message says when
  it holds local-only output);
* a product file the marker does not list, or a listed file whose sha256 no longer matches, makes the run
  refuse the folder (the output can no longer be vouched for).

A run *claims* the scopes it recomputes (``compare --book psalms`` claims ``compare:psalms`` and its chapter
scopes; ``english`` claims ``english:<book>`` even when the English is withheld from open output).  After the
run (``ReportWriter.remove_stale``), the files of a claimed scope that this run did not rewrite are *stale*:
they are removed when their sha256 still equals the marker's, and otherwise the run FAILS (``OutputRefused``,
asking for a fresh ``--out``) -- it never reports success with stale files present.  Files of scopes the run
did not claim are kept (runs accumulate: ``compare --book ruth`` then ``--book psalms`` into one folder).
``compare --chapter`` writes per-chapter JSON (``<NN_Book>_<CC>_Trilingual.json.gz``, scope
``compare:<book>:<chapter>``) and never the book JSON; a whole-book run supersedes (removes) those, and a
chapter run into a folder holding the whole-book comparison of that book is refused by the CLI (the book JSON
would no longer match the chapter files).  Version records (``versions import``) are written by
``versions.registry.write_records`` into ``versions/records/`` with its own export marker and isolation.

Layout of an output folder::

    <out>/.trilingual-output.json                     run marker (mode, files, sha256, scopes)
    <out>/TRILINGUAL-SUMMARY.md                       measured counts of every section present
    <out>/manifest.json                               reproducibility manifest of the last run (manifest.py)
    <out>/summary/<section>.json                      per-section counts the summary is built from
    <out>/<division>/<NN_Book>/<NN_Book>_<CC>_Trilingual.md     one per Saints chapter (``compare``)
    <out>/<division>/<NN_Book>/<NN_Book>_Trilingual.json.gz     one per book (``compare --book``)
    <out>/<division>/<NN_Book>/<NN_Book>_<CC>_Trilingual.json.gz  one per chapter (``compare --chapter``)
    <out>/quotations/NT-OT-Quotations.json.gz / .md   quotation index (``quotations``)
    <out>/english/<division>/<NN_Book>/<NN_Book>_English_Check.md / .json.gz   (``english``)
    <out>/versions/VERSIONS-SUMMARY.md / versions-summary.json  (``versions``); records/ (``versions import``)
    <out>/bridge/BRIDGE-SUMMARY.md / bridge-summary.json / trilingual-bridge.json.gz  (``bridge build``)
    <out>/witnesses/WITNESS-MANIFEST.md / witness-manifest.json  (``manifest``)

Division / ``NN_Book`` / chapter padding follow the chapter exports (``studio.exporter``:
``<division>/<folder_name>/<folder_name>_<CC:02d>_...``).

Determinism.  JSON is written with a fixed key order (the producers' insertion order), ``ensure_ascii=False``
and ``\\n`` line ends; gzip with ``mtime=0`` and no file name; timings (``seconds`` fields) are removed and
kept for the manifest only.  Two runs on the same inputs give the same files apart from ``manifest.json``
(compare JSON.gz by its decompressed content: gzip bytes may differ between zlib builds).  Provenance is
portable: absolute input paths are replaced by labels such as ``<english-dir>/Joel.txt``
(``ReportWriter.add_label``) in every file written; no absolute path, drive letter or user name is written.

Field contract (apparatus lexical comparison, shared with ``compare.py`` and ``english.py``): each Greek
apparatus unit carries ``lexical_relation`` ``same`` | ``different`` | ``undetermined``; this module counts and
renders that field (``unit_lexical_relation``), never infers sameness from ``distinct_lemmas``.
"""

from __future__ import annotations

import gzip
import io
import json
import os
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from .. import catalog
from .exports import DISTRIBUTION_LOCAL, DISTRIBUTION_OPEN, EXPORT_DIRS
from .manifest import GENERATOR, GENERATOR_VERSION, display_path, is_within, repo_root, sha256_bytes, sha256_file
from .refs import LANGS, SOURCE_NUMBERING, STATUSES, book as book_info, cv

SCHEMA_BOOK = "saints-trilingual-book/v1"
SCHEMA_CHAPTER = "saints-trilingual-chapter/v1"
SCHEMA_QUOTATIONS = "saints-trilingual-quotations/v1"
SCHEMA_SECTION = "saints-trilingual-summary-section/v1"
SCHEMA_VERSIONS = "saints-trilingual-versions-summary/v1"
SCHEMA_BRIDGE = "saints-trilingual-bridge-summary/v1"

SUMMARY_NAME = "TRILINGUAL-SUMMARY.md"
MANIFEST_NAME = "manifest.json"
LOCAL_MARKER = "LOCAL-ONLY-OUTPUT.txt"
SECTIONS_DIR = "summary"

LABEL_NEVER_VOTE = "informational comparison (never a vote)"
LANG_NAMES = {"greek": "Greek", "hebrew": "Hebrew", "latin": "Latin"}
PAIR_NAMES = {"heb-grc": "Hebrew–Greek", "lat-grc": "Latin–Greek", "lat-heb": "Latin–Hebrew"}
PAIR_SIDES = {"heb-grc": ("Hebrew", "Greek"), "lat-grc": ("Latin", "Greek"), "lat-heb": ("Latin", "Hebrew")}

STATUS_HELP = {
    "aligned": "a mapping exists and nothing makes it doubtful",
    "missing_material": "the source covers the book but has no counterpart text here",
    "missing_data": "no data for this language / witness here (book absent, file absent, not loaded)",
    "uncertain_alignment": "a mapping exists but is doubtful (shared source verse, sources disagree, low "
                           "lexical coverage below the stated threshold)",
}

#: Show at most this many lemmas per list in Markdown (the JSON has all of them).
MD_LIST_LIMIT = 12


class OutputRefused(ValueError):
    """An output folder (or a local-only write) the licence / safety rules do not allow."""


# ---------------------------------------------------------------------------------------------------
# Output folder rules
# ---------------------------------------------------------------------------------------------------

def protected_dirs(exports_root: Any = None, pack_dir: Any = None) -> List[Path]:
    """Folders no output may go into: ``data/`` (and ``CTS_DATA_DIR``), every ``Saints-*-Critical-Text``
    folder of the repository and of the exports root, and the Concordance pack folder(s)."""
    root = repo_root()
    out: List[Path] = [root / "data", Path(catalog.DATA_DIR), root / "Saints-Concordance-Pack"]
    env_data = os.environ.get("CTS_DATA_DIR")
    if env_data:
        out.append(Path(env_data))           # the data folder a Studio started now would use
    bases = [root]
    if exports_root is not None:
        bases.append(Path(exports_root))
    for base in bases:
        out.extend(base / name for name in EXPORT_DIRS.values())
        try:
            out.extend(p for p in base.glob("Saints-*-Critical-Text") if p.is_dir())
        except OSError:
            pass
    if pack_dir is not None:
        out.append(Path(pack_dir))
    seen, uniq = set(), []
    for p in out:
        key = str(p)
        if key not in seen:
            seen.add(key)
            uniq.append(p)
    return uniq


def check_output_dir(out: Union[str, Path], *, open_only: bool = True, exports_root: Any = None,
                     pack_dir: Any = None, inputs: Iterable[Any] = ()) -> Path:
    """The resolved output folder, or ``OutputRefused`` saying why it may not be used.

    Refused: a folder inside ``data/`` / ``CTS_DATA_DIR``, a ``Saints-*-Critical-Text`` folder or a pack
    folder; the repository folder itself or one of its parents (outputs would be scattered over the
    checkout); the exports root itself; a folder inside an input folder (``inputs``); with
    ``open_only=False`` any folder inside the repository; with ``open_only=True`` a folder holding
    local-only output (``LOCAL-ONLY-OUTPUT.txt``)."""
    if out is None or str(out).strip() == "":
        raise OutputRefused("an explicit output folder (--out) is required")
    p = Path(out).expanduser()
    rp = p.resolve()
    root = repo_root()
    for prot in protected_dirs(exports_root, pack_dir):
        if is_within(rp, prot):
            raise OutputRefused("refusing to write into %s (protected input / database folder %s)"
                                % (rp, display_path(prot)))
    if rp == root or rp in root.parents:
        raise OutputRefused("refusing to write into the repository folder itself or one of its parents (%s); "
                            "use a sub-folder" % rp)
    if exports_root is not None and rp == Path(exports_root).resolve():
        raise OutputRefused("refusing to write into the exports root itself (%s)" % rp)
    for inp in inputs:
        if inp is None or str(inp) == "":
            continue
        ip = Path(inp)
        if ip.is_dir() and is_within(rp, ip):
            raise OutputRefused("refusing to write inside an input folder (%s)" % ip)
    if not open_only and is_within(rp, root):
        raise OutputRefused("local-only output (--include-local-only) must go to a folder OUTSIDE the "
                            "repository tree (got %s)" % rp)
    if open_only and (rp / LOCAL_MARKER).exists():
        raise OutputRefused("%s holds local-only output (%s); write open output to another folder"
                            % (rp, LOCAL_MARKER))
    return rp


# ---------------------------------------------------------------------------------------------------
# Deterministic serialisation
# ---------------------------------------------------------------------------------------------------

def dumps_json(obj: Any, compact: bool = False) -> bytes:
    if compact:
        text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    else:
        text = json.dumps(obj, ensure_ascii=False, indent=1)
    return (text + "\n").encode("utf-8")


def gzip_bytes(data: bytes) -> bytes:
    """gzip with no file name and ``mtime=0``: the same input gives the same bytes."""
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=0, compresslevel=9) as fh:
        fh.write(data)
    return buf.getvalue()


_VOLATILE_KEYS = frozenset({"seconds", "seconds_for_whole_run"})


def strip_volatile(obj: Any) -> Any:
    """A copy without timing fields (``seconds``, ``seconds_for_whole_run``) and without a then-empty
    ``index`` block (quotation records)."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in _VOLATILE_KEYS:
                continue
            v2 = strip_volatile(v)
            if k == "index" and isinstance(v2, dict) and not v2:
                continue
            out[k] = v2
        return out
    if isinstance(obj, list):
        return [strip_volatile(x) for x in obj]
    return obj


# ---------------------------------------------------------------------------------------------------
# The run marker (output-folder safety)
# ---------------------------------------------------------------------------------------------------

RUN_MARKER = ".trilingual-output.json"
RUN_MARKER_SCHEMA = "saints-trilingual-output/v1"
MODE_OPEN = DISTRIBUTION_OPEN
MODE_LOCAL = DISTRIBUTION_LOCAL
#: Scope of the files every run rewrites (summary, manifest, local-only marker): never stale.
SCOPE_RUN = "run"
#: Top-level folders whose files are products of this writer.
PRODUCT_DIRS = ("summary", "quotations", "english", "versions", "bridge", "witnesses")
VERSION_RECORDS_DIR = "versions/records"


def is_product_rel(rel: str) -> bool:
    """True for a path (relative to an output folder, '/' separators) that this writer produces."""
    rel = rel.replace("\\", "/")
    if rel in (SUMMARY_NAME, MANIFEST_NAME, LOCAL_MARKER, RUN_MARKER):
        return True
    if rel.split("/", 1)[0] in PRODUCT_DIRS:
        return True
    name = rel.rsplit("/", 1)[-1]
    return name.endswith(("_Trilingual.md", "_Trilingual.json.gz"))


def product_files(out: Union[str, Path]) -> List[str]:
    """Product files present in ``out`` (relative, '/' separators, sorted), the run marker excluded."""
    root = Path(out)
    if not root.is_dir():
        return []
    found = []
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            rel = (Path(dirpath) / f).relative_to(root).as_posix()
            if rel != RUN_MARKER and is_product_rel(rel):
                found.append(rel)
    return sorted(found)


def read_run_marker(out: Union[str, Path]) -> Optional[Dict[str, Any]]:
    """The run marker of ``out`` (``RUN_MARKER``) or None; ``OutputRefused`` when one exists but cannot be
    read (the folder's mode is then unknown)."""
    p = Path(out) / RUN_MARKER
    if not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OutputRefused("the run marker %s is unreadable (%s); the folder's mode is unknown -- use a fresh "
                            "--out" % (p, type(exc).__name__))
    if (not isinstance(data, dict) or data.get("schema") != RUN_MARKER_SCHEMA
            or data.get("mode") not in (MODE_OPEN, MODE_LOCAL) or not isinstance(data.get("files"), list)):
        raise OutputRefused("the run marker %s is not valid (schema %s with a mode and a file list); use a fresh "
                            "--out" % (p, RUN_MARKER_SCHEMA))
    return data


def _local_only_hint(out: Path, rels: Sequence[str]) -> List[str]:
    """Product files of ``out`` that say they hold local-only material (the marker file, a Markdown banner,
    a JSON ``open_only: false`` / ``distribution: local_only``): for refusal messages."""
    import re
    flag = re.compile(r'"open_only"\s*:\s*false|"distribution"\s*:\s*"local_only"|"mode"\s*:\s*"local_only"')
    hits = []
    for rel in rels:
        p = out / rel
        try:
            if rel == LOCAL_MARKER:
                hits.append(rel)
            elif rel.endswith(".md"):
                with p.open("rb") as fh:
                    if b"LOCAL-ONLY OUTPUT" in fh.read(8192):
                        hits.append(rel)
            elif rel.endswith(".json.gz"):
                with gzip.open(p, "rb") as fh:
                    if flag.search(fh.read(1 << 16).decode("utf-8", "replace")):
                        hits.append(rel)
            elif rel.endswith(".json"):
                with p.open("rb") as fh:
                    if flag.search(fh.read(1 << 16).decode("utf-8", "replace")):
                        hits.append(rel)
        except (OSError, EOFError, ValueError):
            continue
    return hits


def _short_list(items: Sequence[str], n: int = 6) -> str:
    items = list(items)
    return ", ".join(items[:n]) + (" ... (+%d more)" % (len(items) - n) if len(items) > n else "")


def scope_matches(scope: Optional[str], claims: Iterable[str]) -> bool:
    """True when ``scope`` is claimed: equal to a claim, or below a claim ending in ``*``
    (``compare:psalms:*`` claims every chapter scope of Psalms)."""
    if not scope:
        return False
    for c in claims:
        if c == scope or (c.endswith("*") and scope.startswith(c[:-1])):
            return True
    return False


# ---------------------------------------------------------------------------------------------------
# The writer
# ---------------------------------------------------------------------------------------------------

#: the character after a labelled path that ends it (or the end of the text)
_LABEL_BOUNDARY = re.compile(r"[\\/\"'\s`)\]|<>,;:]")
#: a character of a path component after a labelled Windows root
_LABEL_SEG_CHAR = re.compile(r"[^\\\s\"'<>|`]")
#: one JSON string escape: ``\\uXXXX`` or ``\\`` + one of ``"\\/bfnrt``
_JSON_ESCAPE = re.compile(r"\\(?:u([0-9a-fA-F]{4})|([\"\\/bfnrt]))")
_JSON_SIMPLE_ESCAPES = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}


def _is_absolute_spelling(s: str) -> bool:
    """True for an absolute path in this OS's or Windows spelling (drive, UNC, rooted)."""
    import ntpath
    return os.path.isabs(s) or ntpath.isabs(s)


def _trailing_separator(form: str, decoded: bool) -> int:
    """Length of the separator a labelled spelling ends with (``E:\\`` raw: 1; ``E:\\\\`` JSON: 2; '/': 1), else 0."""
    if form.endswith("/"):
        return 1
    n = len(form) - len(form.rstrip("\\"))
    if not n:
        return 0
    return 2 if decoded and n % 2 == 0 else (0 if decoded else 1)


def _label_token(text: str, i: int, json_text: bool) -> Optional[Tuple[str, int]]:
    """(character, end) of the token at ``i``, or None at the end of ``text``.  In JSON text an escape is
    one token holding the character it stands for (``\\n`` -> newline, ``\\\\`` -> backslash)."""
    if i >= len(text):
        return None
    if json_text and text[i] == "\\":
        m = _JSON_ESCAPE.match(text, i)
        if m:
            return (chr(int(m.group(1), 16)) if m.group(1) else _JSON_SIMPLE_ESCAPES[m.group(2)]), m.end()
    return text[i], i + 1


def _label_boundary(text: str, i: int, json_text: bool) -> bool:
    t = _label_token(text, i, json_text)
    return t is None or bool(_LABEL_BOUNDARY.match(t[0]))


def _label_tail(text: str, i: int, json_text: bool) -> Tuple[int, str]:
    """The rest of a path after a labelled Windows root at ``i``: (end, rewritten).  Each separator (one or
    two backslash characters) becomes '/' and needs a component after it; components keep their spelling."""
    parts: List[str] = []
    end = i
    while True:
        j, nsep = end, 0
        while nsep < 2:
            t = _label_token(text, j, json_text)
            if t is None or t[0] != "\\":
                break
            j, nsep = t[1], nsep + 1
        if not nsep:
            break
        k = j
        while True:
            t = _label_token(text, k, json_text)
            if t is None or not _LABEL_SEG_CHAR.match(t[0]):
                break
            k = t[1]
        if k == j:
            break
        parts.append("/" + text[j:k])
        end = k
    return end, "".join(parts)


class ReportWriter:
    """Writes files under one checked output folder and remembers what it wrote (for the manifest and the run
    marker).

    Use: ``ReportWriter(out, open_only, claims=[...])`` (or ``begin(claims)`` before the first write) ->
    writes (``scope`` names the scope of what follows) -> ``remove_stale()`` -> summary / manifest ->
    ``write_marker()`` (``finalize()`` does the last two steps for callers without a summary).  ``begin``
    refuses a folder the rules above do not allow before anything is written (``OutputRefused``)."""

    def __init__(self, out: Union[str, Path], open_only: bool = True, *, exports_root: Any = None,
                 pack_dir: Any = None, inputs: Iterable[Any] = (), claims: Optional[Iterable[str]] = None) -> None:
        self.open_only = bool(open_only)
        self.out = check_output_dir(out, open_only=self.open_only, exports_root=exports_root,
                                    pack_dir=pack_dir, inputs=inputs)
        self.written: Dict[str, Dict[str, Any]] = {}
        self._labels: List[Tuple[str, str]] = []
        self.scope = SCOPE_RUN
        self.claims: List[str] = []
        self.previous: Dict[str, Dict[str, Any]] = {}
        self.previous_marker: Optional[Dict[str, Any]] = None
        self.removed: List[str] = []
        self._begun = False
        if claims is not None:
            self.begin(claims)

    # -- paths ------------------------------------------------------------------------------------
    @property
    def distribution(self) -> str:
        return DISTRIBUTION_OPEN if self.open_only else DISTRIBUTION_LOCAL

    @property
    def mode(self) -> str:
        return MODE_OPEN if self.open_only else MODE_LOCAL

    def path(self, rel: str) -> Path:
        p = (self.out / rel).resolve()
        if not is_within(p, self.out):
            raise OutputRefused("%r leaves the output folder" % rel)
        return p

    # -- the run marker -----------------------------------------------------------------------------
    def begin(self, claims: Iterable[str] = ()) -> None:
        """Check the folder against its run marker (module docstring) and remember the scopes this run
        claims.  Nothing is written.  ``OutputRefused`` names the files and asks for a fresh ``--out``."""
        self.claims = list(claims)
        if self._begun:
            return
        out = self.out
        if out.exists() and not out.is_dir():
            raise OutputRefused("%s exists and is not a folder" % out)
        marker = read_run_marker(out)
        products = product_files(out)
        if marker is None:
            if products:
                local = _local_only_hint(out, products)
                if self.open_only and local:
                    raise OutputRefused(
                        "%s holds local-only output (%s) and no run marker; open output must go to another folder "
                        "(nothing was written)" % (out, _short_list(local)))
                raise OutputRefused(
                    "%s holds trilingual output without a run marker (%s: %d file(s), e.g. %s) -- legacy output or "
                    "files copied in; they cannot be verified, so nothing there is overwritten or removed. Use a "
                    "fresh --out (nothing was written)" % (out, RUN_MARKER, len(products), _short_list(products)))
            self.previous, self.previous_marker = {}, None
            self._begun = True
            return
        if marker["mode"] != self.mode:
            raise OutputRefused(
                "%s holds %s output (run marker %s); %s output must go to a separate folder (nothing was written)"
                % (out, "local-only" if marker["mode"] == MODE_LOCAL else "open", RUN_MARKER,
                   "open" if self.open_only else "local-only"))
        listed: Dict[str, Dict[str, Any]] = {}
        for e in marker["files"]:
            if isinstance(e, dict) and isinstance(e.get("path"), str):
                listed[e["path"]] = dict(e)
        unlisted = [r for r in products if r not in listed]
        if unlisted:
            local = _local_only_hint(out, unlisted)
            raise OutputRefused(
                "%s holds %d product file(s) its run marker does not list (%s)%s; they cannot be verified -- use a "
                "fresh --out (nothing was written)" % (out, len(unlisted), _short_list(unlisted),
                                                      ("; local-only: %s" % _short_list(local)) if local else ""))
        changed = []
        for rel, e in sorted(listed.items()):
            p = out / rel
            if not p.exists():
                continue
            if not p.is_file():
                changed.append("%s (not a file)" % rel)
            elif e.get("sha256") and sha256_file(p) != e["sha256"]:
                changed.append(rel)
        if changed:
            raise OutputRefused(
                "%s: %d file(s) changed since the run that wrote them (sha256 differs from the run marker: %s); "
                "this folder can no longer be vouched for -- use a fresh --out (nothing was written)"
                % (out, len(changed), _short_list(changed)))
        if self.open_only and (out / LOCAL_MARKER).exists():
            raise OutputRefused("%s holds local-only output (%s); write open output to another folder"
                                % (out, LOCAL_MARKER))
        self.previous, self.previous_marker = listed, marker
        self._begun = True

    def previous_scopes(self) -> Dict[str, int]:
        """{scope: number of files} of the previous run marker."""
        out: Dict[str, int] = {}
        for e in self.previous.values():
            s = str(e.get("scope") or "")
            out[s] = out.get(s, 0) + 1
        return dict(sorted(out.items()))

    def stale_files(self) -> List[str]:
        """Files of the previous marker in a scope this run claims that this run did not rewrite."""
        out = []
        for rel, e in sorted(self.previous.items()):
            if e.get("scope") == SCOPE_RUN or rel in self.written:
                continue
            if scope_matches(e.get("scope"), self.claims) and (self.out / rel).exists():
                out.append(rel)
        return out

    def remove_stale(self) -> List[str]:
        """Remove the stale files whose sha256 still equals the marker's; ``OutputRefused`` (nothing removed)
        when any stale file cannot be removed safely (changed since, no recorded digest, not a file)."""
        self._ensure_begun()
        stale = self.stale_files()
        unsafe, removable = [], []
        for rel in stale:
            p = self.out / rel
            sha = self.previous[rel].get("sha256")
            if not p.is_file():
                unsafe.append("%s (not a file)" % rel)
            elif not sha:
                unsafe.append("%s (no digest recorded)" % rel)
            elif sha256_file(p) != sha:
                unsafe.append("%s (changed since it was written)" % rel)
            else:
                removable.append(rel)
        if unsafe:
            raise OutputRefused(
                "%s: %d stale file(s) of an earlier run would be left behind and cannot be removed safely (%s); "
                "use a fresh --out" % (self.out, len(unsafe), _short_list(unsafe)))
        for rel in removable:
            p = self.out / rel
            try:
                p.unlink()
            except OSError as exc:
                raise OutputRefused("stale file %s could not be removed (%s); use a fresh --out"
                                    % (rel, type(exc).__name__))
            self.removed.append(rel)
            parent = p.parent
            while parent != self.out and is_within(parent, self.out):
                try:
                    parent.rmdir()               # only when empty
                except OSError:
                    break
                parent = parent.parent
        return list(removable)

    def marker_files(self) -> List[Dict[str, Any]]:
        files: Dict[str, Dict[str, Any]] = {}
        for rel, e in self.previous.items():
            if rel in self.written or rel in self.removed or not (self.out / rel).is_file():
                continue
            files[rel] = {"path": rel, "scope": e.get("scope"), "kind": e.get("kind"), "sha256": e.get("sha256")}
        for rel, rec in self.written.items():
            files[rel] = {"path": rel, "scope": rec.get("scope"), "kind": rec.get("kind"), "sha256": rec.get("sha256")}
        if (self.out / MANIFEST_NAME).is_file():
            files[MANIFEST_NAME] = {"path": MANIFEST_NAME, "scope": SCOPE_RUN, "kind": "manifest_json",
                                    "sha256": None}
        return [files[k] for k in sorted(files)]

    def write_marker(self, complete: bool = True) -> Path:
        """Write the run marker (``RUN_MARKER``): mode and every product file with scope and sha256
        (``manifest.json`` without a digest: every run rewrites it).  Deterministic (no timestamps)."""
        self._ensure_begun()
        marker = {"schema": RUN_MARKER_SCHEMA, "writer": "studio.trilingual.report.ReportWriter",
                  "mode": self.mode, "open_only": self.open_only,
                  "note": ("open-licence output: no local-only text, siglum or count" if self.open_only else
                           "LOCAL-ONLY OUTPUT: may hold restricted material; never commit or publish this folder"),
                  "rules": "a later run refuses this folder when a listed file changed or an unlisted product file "
                           "appears; stale files of the scopes a run claims are removed only when unchanged",
                  "last_run_complete": bool(complete),
                  "files": self.marker_files()}
        self.out.mkdir(parents=True, exist_ok=True)
        p = self.out / RUN_MARKER
        p.write_bytes(dumps_json(marker))
        return p

    def finalize(self) -> Path:
        """``remove_stale()`` then ``write_marker()``."""
        self.remove_stale()
        return self.write_marker()

    def _ensure_begun(self) -> None:
        if not self._begun:
            self.begin(self.claims)

    # -- labels -----------------------------------------------------------------------------------
    def add_label(self, path: Any, label: str) -> None:
        """Replace the absolute ``path`` by ``<label>`` in every file written (and in ``scrub``).  Only
        absolute spellings are kept (as given, ``abspath``, resolved, forward slashes): a relative input such
        as ``--cache-dir cache`` must not turn every bare word ``cache`` into a label."""
        if path is None or str(path) == "":
            return
        p = Path(path)
        spellings = {str(p), os.path.abspath(str(p))}
        try:
            spellings.add(str(p.resolve()))
        except OSError:
            pass
        spellings |= {x.replace("\\", "/") for x in list(spellings)}
        for s in spellings:
            if len(s) > 1 and _is_absolute_spelling(s) and (s, "<%s>" % label) not in self._labels:
                self._labels.append((s, "<%s>" % label))
        self._labels.sort(key=lambda x: (-len(x[0]), x[0]))
        self._label_re = None

    def _compiled(self, json_text: bool = False) -> Tuple[List[Tuple[str, str, bool, bool, int]], Any]:
        """(forms, pattern) for raw text (``json_text=False``) or for JSON text.  A form is (spelling, label,
        decode, windows, sep): ``decode`` -- JSON escapes are decoded after it; ``windows`` -- the label's path
        has a backslash, so the rest of the path is taken too and its separators become '/'; ``sep`` -- the
        length of a separator the spelling ends with (a drive or share root such as ``E:\\``), 0 if none.
        Raw text: every raw spelling, read raw, plus the JSON-escaped spellings that differ from it (JSON
        embedded in Markdown), read decoded.  JSON text: only the JSON-escaped spellings (``ensure_ascii`` False
        and True), read decoded -- a raw Windows spelling cannot occur in valid JSON text."""
        if getattr(self, "_label_re", None) is None:
            raw: Dict[str, Tuple[str, bool, bool]] = {}
            esc: Dict[str, Tuple[str, bool, bool]] = {}
            for prefix, label in self._labels:
                windows = "\\" in prefix
                if len(prefix) > 1:
                    raw.setdefault(prefix, (label, False, windows))
                for ascii_only in (False, True):
                    form = json.dumps(prefix, ensure_ascii=ascii_only)[1:-1]
                    if len(form) > 1:
                        esc.setdefault(form, (label, True, windows))
                        if form != prefix:
                            raw.setdefault(form, (label, True, windows))

            def table(forms: Mapping[str, Tuple[str, bool, bool]]):
                # raw spellings first (longest first), then the JSON-escaped fallbacks: at one position of raw text
                # a raw spelling wins over a JSON spelling that happens to match doubled backslashes there
                items = sorted(((f, lab, dec, win, _trailing_separator(f, dec)) for f, (lab, dec, win) in forms.items()),
                               key=lambda x: (x[2], -len(x[0]), x[0]))   # JSON table: all decoded
                return items, (re.compile("|".join(re.escape(x[0]) for x in items)) if items else None)
            self._label_re = {False: table(raw), True: table(esc)}
        return self._label_re[bool(json_text)]

    def scrub_text(self, text: str, json_text: bool = False) -> str:
        """``text`` with every labelled absolute path replaced by its label.  ``json_text=True`` for serialised
        JSON (the JSON-text passes of ``write_json`` / ``write_manifest``), False (default) for raw text:
        Markdown, string values, messages.

        A labelled spelling counts only when the character after it ends a path component (separator, quote,
        space, bracket, ...) or the spelling itself ends with a separator (a drive or share root).  In JSON
        text that next character is read with its JSON escape decoded, so ``\\n`` after a root is a newline,
        never a separator; in raw text a backslash after a root is always a separator.  After a Windows
        spelling the rest of the path follows: each separator (one or two backslashes -- in JSON text the
        escape ``\\\\``) becomes '/', the components keep their spelling (JSON escapes included).  So
        ``json.loads(scrub_text(json.dumps(x), json_text=True)) == scrub(x)``."""
        forms, rx = self._compiled(json_text)
        if not rx:
            return text
        out: List[str] = []
        last = pos = 0
        while True:
            m = rx.search(text, pos)
            if m is None:
                break
            start, hit = m.start(), None
            for form, label, decode, windows, sep in forms:
                if not text.startswith(form, start):
                    continue
                if sep or _label_boundary(text, start + len(form), decode):
                    hit = (form, label, decode, windows, sep)
                    break
            if hit is None:
                pos = start + 1
                continue
            form, label, decode, windows, sep = hit
            end, rest = start + len(form) - sep, ""      # a root's own separator starts the rest of the path
            if windows:
                tail_end, rest = _label_tail(text, end, decode)
                end = tail_end if rest else end + sep        # nothing under the root: the separator goes too
            out.append(text[last:start])
            out.append(label + rest)
            last = pos = end
        out.append(text[last:])
        return "".join(out)

    def scrub(self, obj: Any) -> Any:
        """A JSON-ready value with labelled absolute paths replaced (``scrub_text`` on every string value of
        dicts, lists and plain tuples; raw text).  Keys are left to the JSON-text pass of ``write_json``."""
        if not self._labels:
            return obj
        if isinstance(obj, str):
            return self.scrub_text(obj)
        if isinstance(obj, dict):
            return {k: self.scrub(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.scrub(x) for x in obj]
        if type(obj) is tuple:
            return tuple(self.scrub(x) for x in obj)
        return obj

    # -- writing ----------------------------------------------------------------------------------
    def mark_local_only(self) -> None:
        if self.open_only:
            return
        saved, self.scope = self.scope, SCOPE_RUN
        try:
            self.write_bytes(LOCAL_MARKER, (
                "LOCAL-ONLY OUTPUT\n\nThis folder was written with --include-local-only: it may hold text, sigla or "
                "counts from local-only sources (Tier 5, NonCommercial, NoDerivatives, unknown licence, the Saints "
                "English without a stated licence).  Never commit or publish it.  An open-licence run refuses to "
                "write into this folder.\n").encode("utf-8"), "local_marker")
        finally:
            self.scope = saved

    def _record(self, rel: str, size: int, sha: str, kind: str) -> None:
        self.written[rel] = {"path": rel, "kind": kind, "bytes": size, "sha256": sha, "scope": self.scope}

    def write_bytes(self, rel: str, data: bytes, kind: str) -> Path:
        self._ensure_begun()
        rel = Path(rel).as_posix()
        p = self.path(rel)
        if p.exists() and rel not in self.previous and rel not in self.written:
            raise OutputRefused("refusing to overwrite %s in %s: no run marker of this folder lists it"
                                % (rel, self.out))
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        self._record(rel, len(data), sha256_bytes(data), kind)
        return p

    def write_text(self, rel: str, text: str, kind: str) -> Path:
        if not text.endswith("\n"):
            text += "\n"
        return self.write_bytes(rel, self.scrub_text(text).encode("utf-8"), kind)

    def write_json(self, rel: str, obj: Any, kind: str, gz: bool = False, compact: bool = False) -> Path:
        if self._labels:
            obj = self.scrub(obj)          # every string value before serialising: nothing to mistake for JSON
        data = dumps_json(obj, compact=compact)
        if self._labels:                   # then the JSON text (keys; JSON-escape aware, see ``scrub_text``)
            data = self.scrub_text(data.decode("utf-8"), json_text=True).encode("utf-8")
        return self.write_bytes(rel, gzip_bytes(data) if gz else data, kind)

    def register_external(self, path: Union[str, Path], kind: str) -> None:
        """Record a file another writer put under the output folder (``versions.registry.write_records``)."""
        p = Path(path)
        rel = p.resolve().relative_to(self.out).as_posix()
        self._record(rel, p.stat().st_size, sha256_file(p), kind)

    def outputs(self) -> List[Dict[str, Any]]:
        return [{k: v for k, v in self.written[k].items()} for k in sorted(self.written)]

    def sizes_by_kind(self) -> Dict[str, Dict[str, int]]:
        out: Dict[str, Dict[str, int]] = {}
        for rec in self.written.values():
            d = out.setdefault(rec["kind"], {"files": 0, "bytes": 0})
            d["files"] += 1
            d["bytes"] += rec["bytes"]
        return dict(sorted(out.items()))


# ---------------------------------------------------------------------------------------------------
# Markdown helpers
# ---------------------------------------------------------------------------------------------------

def md_cell(value: Any) -> str:
    """Text safe inside a Markdown table cell (pipes escaped, line breaks as <br>)."""
    s = "" if value is None else str(value)
    s = s.replace("\r\n", "\n").replace("\r", "\n").replace("|", "\\|")
    return "<br>".join(x.strip() for x in s.split("\n")) if "\n" in s else s


def md_table(header: Sequence[str], rows: Iterable[Sequence[Any]]) -> List[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    for r in rows:
        out.append("| " + " | ".join(md_cell(x) for x in r) + " |")
    return out


def _num(x: Any) -> str:
    if x is None:
        return "–"
    if isinstance(x, float):
        s = ("%.4f" % x).rstrip("0").rstrip(".")
        return s or "0"
    return str(x)


def _status(status: Optional[str], reason: Optional[str] = None) -> str:
    if not status:
        return ""
    return "`%s` · %s" % (status, reason) if reason else "`%s`" % status


def _lemma_list(items: Sequence[Mapping[str, Any]], limit: int = MD_LIST_LIMIT) -> str:
    parts = []
    for it in items[:limit]:
        g = it.get("gloss") or ""
        parts.append("%s ‘%s’" % (it.get("lemma") or "?", g) if g else str(it.get("lemma") or "?"))
    if len(items) > limit:
        parts.append("… (+%d more in the JSON)" % (len(items) - limit))
    return ", ".join(parts)


def _plain_list(items: Sequence[Any], limit: int = MD_LIST_LIMIT) -> str:
    parts = [str(x) for x in items[:limit]]
    if len(items) > limit:
        parts.append("… (+%d more)" % (len(items) - limit))
    return ", ".join(parts)


def _banner(open_only: bool) -> List[str]:
    if open_only:
        return ["> Open-licence output: local-only material (Tier 5, NonCommercial, NoDerivatives, unknown "
                "licence) is excluded — no text, siglum or count from it."]
    return ["> **LOCAL-ONLY OUTPUT — never commit or publish.** This file may hold text, sigla or counts "
            "from local-only sources; see `LOCAL-ONLY-OUTPUT.txt`."]


def _legend() -> List[str]:
    return [
        "> **Informational comparison — never a vote.** Nothing here changes, weights or votes on any critical text.",
        "> Rows follow Saints.Bible numbering; every language shows its own source-native references "
        "(Studio Greek = Swete numbering, Hebrew = MT, Latin = Clementine), 0, 1 or many per verse.",
        "> Status: `aligned` · `missing_material` (the source covers the book but has no text here) · "
        "`missing_data` (no data for this language here) · `uncertain_alignment` (a mapping exists but is doubtful).",
        "> Labels: *statistical* = learned from co-occurrence in the Concordance pack (lemma bridge, lemmatizer); "
        "*heuristic* = a fixed rule with the threshold stated next to it.",
    ]


def _generator_line() -> str:
    return "Generated by `%s` %s." % (GENERATOR, GENERATOR_VERSION)


# ---------------------------------------------------------------------------------------------------
# Paths of the per-book outputs (the chapter-export convention)
# ---------------------------------------------------------------------------------------------------

#: Output division of a book outside the 70-book canon that a newer local export holds (e.g. Tobit): it has
#: no Saints.Bible verse, so its comparison holds source-only rows only (``compare.compare_book``).
OUTSIDE_CANON_DIVISION = "00_Outside_Saints_Canon"
#: Section-name order number of such a book (after the 70 canon books).
OUTSIDE_CANON_ORDER = 99


@dataclass(frozen=True)
class BookMeta:
    """What the writers need of a book: the canon book's slug, title, division, folder name and order, or for a
    book outside the canon its export key (``exports.norm_book_key``), a title and folder made from that key
    (letters and digits only), ``OUTSIDE_CANON_DIVISION`` and ``OUTSIDE_CANON_ORDER``."""

    slug: str
    title: str
    division: str
    folder_name: str
    order: int
    in_canon: bool


def book_meta(slug: str) -> BookMeta:
    try:
        b = book_info(slug)
    except KeyError:
        from .exports import norm_book_key
        key = norm_book_key(slug)
        words = [w for w in re.split(r"[^0-9A-Za-z]+", key) if w]
        folder = "_".join(w[:1].upper() + w[1:] for w in words) or "Book_%s" % sha256_bytes(key.encode("utf-8"))[:8]
        return BookMeta(key, " ".join(folder.split("_")), OUTSIDE_CANON_DIVISION, folder, OUTSIDE_CANON_ORDER, False)
    return BookMeta(b.slug, b.title, b.division, b.folder_name, b.order, True)


def _scope_key(slug: str) -> str:
    """The book part of a scope / section name: the canon slug, or a book key outside the canon reduced to
    lower-case letters, digits and hyphens."""
    m = book_meta(slug)
    return m.slug if m.in_canon else (re.sub(r"[^0-9a-z]+", "-", m.slug).strip("-") or m.folder_name.lower())


def book_dir(slug: str) -> str:
    m = book_meta(slug)
    return "%s/%s" % (m.division, m.folder_name)


def chapter_md_rel(slug: str, chapter: int) -> str:
    return "%s/%s_%02d_Trilingual.md" % (book_dir(slug), book_meta(slug).folder_name, int(chapter))


def book_json_rel(slug: str) -> str:
    return "%s/%s_Trilingual.json.gz" % (book_dir(slug), book_meta(slug).folder_name)


def chapter_json_rel(slug: str, chapter: int) -> str:
    """The JSON.gz of one chapter compared by ``compare --chapter`` (the book JSON is never rewritten with a
    subset of the book)."""
    return "%s/%s_%02d_Trilingual.json.gz" % (book_dir(slug), book_meta(slug).folder_name, int(chapter))


def compare_scope(slug: str, chapter: Optional[int] = None) -> str:
    """Run-marker scope of a whole compared book (``compare:<slug>``) or of one chapter compared alone
    (``compare:<slug>:<chapter>``)."""
    slug = _scope_key(slug)
    return "compare:%s" % slug if chapter is None else "compare:%s:%d" % (slug, int(chapter))


def compare_claims(slug: str, chapters: Optional[Sequence[int]] = None) -> List[str]:
    """Scopes a compare run of ``slug`` claims: the whole book claims the book and every chapter scope (their
    files become stale and are removed when unchanged); a chapter run claims its chapters only."""
    if chapters is None:
        return [compare_scope(slug), compare_scope(slug) + ":*"]
    return [compare_scope(slug, c) for c in chapters]


def english_rel(slug: str, ext: str) -> str:
    b = book_info(slug)
    return "english/%s/%s_English_Check.%s" % (book_dir(slug), b.folder_name, ext)


# ---------------------------------------------------------------------------------------------------
# Comparison: Markdown
# ---------------------------------------------------------------------------------------------------

def _lang_rows(view: Mapping[str, Any]) -> List[List[str]]:
    name = LANG_NAMES.get(view["lang"], view["lang"])
    st = _status(view.get("status"), view.get("reason"))
    refs = view.get("refs") or []
    if not refs:
        return [[name, "—", st, ""]]
    rows = []
    for i, r in enumerate(refs):
        notes = []
        if r.get("shared"):
            tg = ", ".join(_ref_text(t) for t in (r.get("saints_targets") or []))
            notes.append("shared: Saints %s%s" % (tg, "" if r.get("primary") else "; not the primary target"))
        if r.get("bracketed"):
            notes.append("printed in ⟦ ⟧")
        if r.get("partial"):
            # the text cell shows the part only when the split is exact; otherwise the whole source verse
            pt = r["partial"]
            left = pt.get("left_out") or "left-out text"
            if pt.get("split") == "exact":
                notes.append("part after the %s; split exact" % left)
            elif pt.get("split"):
                notes.append("holds the %s + this verse; split %s: whole source verse shown"
                             % (left, str(pt["split"]).replace("_", " ")))
            else:
                notes.append("holds the %s + this verse; split not checked" % left)
        ref = _ref_text(r["ref"]) + (" (%s)" % "; ".join(notes) if notes else "")
        text = r.get("text") or ""
        if r.get("status") not in ("present", None):
            text = "[%s: %s]%s" % (r.get("status"), r.get("reason"), (" " + text) if text else "")
        rows.append([name if i == 0 else "", ref, st if i == 0 else "", text])
    return rows


def _signal_text(s: Mapping[str, Any]) -> str:
    name = s.get("signal")
    pair = s.get("pair", "")
    if name == "low_lexical_coverage":
        return "`low_lexical_coverage` %s %s < %s (heuristic threshold, ≥ %s bridgeable lemmas each side) → `%s`" % (
            pair, _num(s.get("value")), _num(s.get("threshold")), s.get("min_bridgeable"), s.get("status"))
    if name == "length_ratio_outlier":
        th = s.get("thresholds") or {}
        return "`length_ratio_outlier` %s %s× the book median (heuristic, outside %s–%s)" % (
            pair, _num(s.get("value")), _num(th.get("low")), _num(th.get("high")))
    return "`%s` %s (%s)" % (name, pair, s.get("label") or "heuristic")


def _coverage_text(name: str, p: Mapping[str, Any]) -> str:
    c = p.get("coverage")
    if not c:
        return "%s not compared (`%s`: %s)" % (name, p.get("status"), p.get("reason"))
    if c.get("status") == "undetermined" or c.get("value") is None or not c.get("a_to_b") or not c.get("b_to_a"):
        return "%s `undetermined` (%s)" % (name, c.get("reason") or p.get("reason") or "no value")
    a, b = PAIR_SIDES.get(name, ("a", "b"))
    ab, ba = c.get("a_to_b") or {}, c.get("b_to_a") or {}
    return "%s %s (%s→%s %s/%s, %s→%s %s/%s)" % (
        name, _num(c.get("value")), a[0], b[0], ab.get("matched"), ab.get("bridgeable"),
        b[0], a[0], ba.get("matched"), ba.get("bridgeable"))


def _support_text(sup: Mapping[str, Any]) -> str:
    if not sup or sup.get("status") != "computed":
        return "n/a"
    n = len(sup.get("supported") or []) + len(sup.get("unsupported") or [])
    return "%d/%d" % (len(sup.get("supported") or []), n) if n else "–"


LEXICAL_RELATIONS = ("same", "different", "undetermined")
LEXICAL_RELATION_TEXT = {"same": "same lemmas", "different": "different lemmas",
                         "undetermined": "lexical relation undetermined (unresolved words)"}


def unit_lexical_relation(u: Mapping[str, Any]) -> str:
    """The apparatus unit's ``lexical_relation`` (field contract): the unit's own field when present, else
    derived from its readings -- 'different' when two readings' resolved lemma sets differ (whatever is
    unresolved), 'same' when every set is identical and no reading has an unresolved token, 'undetermined'
    otherwise.  Never derived from ``distinct_lemmas`` (display only)."""
    rel = u.get("lexical_relation")
    if rel in LEXICAL_RELATIONS:
        return str(rel)
    readings = list(u.get("readings") or [])
    sets = [frozenset(r.get("lemmas") or []) for r in readings]
    if len(set(sets)) > 1:
        return "different"
    if any(r.get("unresolved_tokens") for r in readings):
        return "undetermined"
    return "same"


def _apparatus_lines(app: Mapping[str, Any]) -> List[str]:
    units = app.get("units") or []
    if not units:
        return []
    out = ["- **Greek apparatus** (informational, never a vote; Hebrew / Latin support is statistical). "
           + str(app.get("caveat") or "")]
    for u in units:
        head = "%s" % _ref_text(u.get("source_ref") or (0, 0))
        if u.get("variant_type"):
            head += " · %s" % u["variant_type"]
        rel = unit_lexical_relation(u)
        head += " · %s" % LEXICAL_RELATION_TEXT[rel]
        if rel == "different" and u.get("difference_confirmed") is False:
            head += " (not confirmed: an unresolved word may account for it)"
        readings = []
        for r in u.get("readings") or []:
            wit = ", ".join(r.get("witnesses") or []) or "—"
            txt = "*%s* — %s" % (r.get("reading") or "om.", wit)
            if r.get("apparatus_only"):
                txt += " (apparatus-only)"
            unres = r.get("unresolved_content_tokens", r.get("unresolved_tokens")) or []
            if unres:
                txt += " [unresolved: %s]" % _plain_list(list(unres))
            if r.get("distinct_lemmas"):
                txt += " [only here: %s; Hebrew support %s, Latin support %s]" % (
                    ", ".join(r["distinct_lemmas"]), _support_text(r.get("distinct_hebrew_support") or {}),
                    _support_text(r.get("distinct_latin_support") or {}))
            readings.append(("lemma " if r.get("role") == "lemma" else "") + txt)
        out.append("  - %s: %s" % (head, " | ".join(readings)))
    return out


def _keyed_lines(entries: Sequence[Mapping[str, Any]], status: Optional[Mapping[str, Any]] = None) -> List[str]:
    """The keyed-apparatus entries of a verse, each with its provenance as recorded (``verified_by``,
    ``verified_how``, ``human_signoff``); a line when the keyed file could not be used."""
    out: List[str] = []
    st = dict(status or {})
    if st and st.get("status") not in (None, "available"):
        out.append("- **Keyed apparatus** `%s`%s: %s" % (
            st.get("status"), (" (%s)" % st["cause"]) if st.get("cause") else "", st.get("reason") or "no reason given"))
    if not entries:
        return out
    out.append("- **Keyed apparatus** (hand-keyed entries; apparatus only, never votes):")
    for e in entries:
        signoff = e.get("human_signoff")
        out.append("  - %s vol. %s part %s (%s) p. %s, %s band: printed `%s` — lemma %s, reading *%s*, sigla %s, "
                   "%s; verified by %s: %s (%s); human sign-off: %s; %s" % (
                       e.get("short_title") or e.get("edition"), e.get("volume"), e.get("part"), e.get("year"),
                       e.get("printed_page"), e.get("apparatus_band"),
                       e.get("printed_line") or e.get("reading_as_printed"), e.get("lemma"),
                       e.get("reading_as_printed"), " ".join(e.get("sigla_as_printed") or []),
                       e.get("classification"), e.get("verified_by"), e.get("verified_how"), e.get("verified_on"),
                       signoff if signoff else "none recorded", e.get("source_url")))
    return out


def _ref_text(r: Any) -> str:
    """A reference as printed: [c, v] -> 'c:v'; a string (a version's own label) as it is."""
    if isinstance(r, (list, tuple)) and len(r) == 2 and all(isinstance(x, int) for x in r):
        return cv(r)
    return str(r)


def _version_lines(versions: Sequence[Mapping[str, Any]]) -> List[str]:
    if not versions:
        return []
    present = [v for v in versions if v.get("version_id")]
    absent = [v for v in versions if not v.get("version_id")]
    out: List[str] = []

    def absent_text(v: Mapping[str, Any]) -> str:
        if v.get("reason") == "excluded_from_open_output":
            return "%s `excluded_from_open_output` · a local-only edition was supplied and is left out of open " \
                   "output (no text, siglum or count)%s" % (
                       v.get("family"), "; open editions of the family are shown" if v.get("other_editions_shown") else "")
        return "%s `%s` · %s" % (v.get("family"), v.get("status"), v.get("reason"))

    if absent:
        out.append("- **Versions** (displayed, never vote): " + "; ".join(absent_text(v) for v in absent))
    if present:
        if not absent:
            out.append("- **Versions** (displayed, never vote; one row per edition, never pooled):")
        else:
            out.append("- Loaded versions (one row per edition, never pooled):")
        out.append("")
        rows = []
        for v in present:
            native = ", ".join(_ref_text(r) for r in (v.get("native_refs") or []))
            source = ", ".join(_ref_text(r) for r in (v.get("source_refs") or []))
            rows.append([v.get("title") or v.get("version_id"),
                         "%s · %s" % (v.get("licence"), v.get("distribution")),
                         native or "—", source if source and source != native else "",
                         _status(v.get("status"), v.get("reason")), v.get("text") or ""])
        out.extend("  " + line for line in md_table(["Version", "Licence · distribution", "Native ref",
                                                     "Source key", "Status", "Text"], rows))
        out.append("")
    return out


def verse_markdown(row: Mapping[str, Any]) -> List[str]:
    """Markdown block of one ``compare.VerseComparison`` dict (``kind`` 'saints_verse')."""
    title = "%s %d:%d" % (book_info(row["book"]).title.split(" (", 1)[0], row["chapter"], row["verse"]) \
        if row.get("in_studio", True) else "%s %d:%d" % (row["book"], row["chapter"], row["verse"])
    out = ["## %s" % title, ""]
    rows: List[List[str]] = []
    for lang in LANGS:
        view = row["langs"].get(lang)
        if view is not None:
            rows.extend(_lang_rows(view))
    out.extend(md_table(["Language", "Source ref (native)", "Status", "Text"], rows))
    out.append("")
    notes = []
    for lang in LANGS:
        for n in (row["langs"].get(lang) or {}).get("notes") or []:
            notes.append("%s: %s" % (LANG_NAMES[lang], n))
    if notes:
        out.append("- **Mapping notes**: " + " · ".join(notes))
    if row.get("signals"):
        out.append("- **Signals**: " + "; ".join(_signal_text(s) for s in row["signals"]))
    pairs = row.get("pairs") or {}
    if pairs:
        out.append("- **Lexical coverage** (statistical; share of bridgeable content lemmas whose bridge partner is "
                   "present): " + " · ".join(_coverage_text(n, p) for n, p in pairs.items()))
    und = []
    for name, p in pairs.items():
        items = [u for u in (p.get("undetermined") or []) if isinstance(u, Mapping)]
        if items:
            und.append("%s — %s" % (name, "; ".join("%s: %s" % (u.get("finding"), u.get("reason")) for u in items)))
    if und:
        out.append("- **Undetermined** (not computed; never read as a difference): " + " | ".join(und))
    um = []
    for name, p in pairs.items():
        u = p.get("unmatched") or {}
        a, b = PAIR_SIDES.get(name, ("a", "b"))
        parts = []
        if u.get("a"):
            parts.append("%s only: %s" % (a, _lemma_list(u["a"])))
        if u.get("b"):
            parts.append("%s only: %s" % (b, _lemma_list(u["b"])))
        if parts:
            um.append("%s — %s" % (name, "; ".join(parts)))
    if um:
        out.append("- **Unmatched content lemmas** (statistical; no bridge partner present on the other side): "
                   + " | ".join(um))
    nums = []
    for name, p in pairs.items():
        n = p.get("numbers")
        if not n or n.get("verdict") in (None, "none"):
            continue
        a, b = PAIR_SIDES.get(name, ("a", "b"))
        if n["verdict"] == "match":
            nums.append("%s match" % name)
        elif n["verdict"] == "undetermined":
            nums.append("%s `undetermined` (%s)" % (name, n.get("reason") or "no reason given"))
        else:
            word = NUMBER_VERDICT_TEXT.get(n["verdict"], n["verdict"])
            nums.append("%s %s (%s only %s; %s only %s)" % (name, word, a, _plain_list(n.get("only_a") or [])
                                                            or "–", b, _plain_list(n.get("only_b") or []) or "–"))
    if nums:
        out.append("- **Numbers** (heuristic): " + " · ".join(nums))
    names = []
    for name, p in pairs.items():
        nm = p.get("names")
        if not nm:
            continue
        a, b = PAIR_SIDES.get(name, ("a", "b"))
        bits = []
        if nm.get("unmatched_a"):
            bits.append("%s only %s" % (a, ", ".join(x.get("lemma") or "?" for x in nm["unmatched_a"][:MD_LIST_LIMIT])))
        if nm.get("unmatched_b"):
            bits.append("%s only %s" % (b, ", ".join(x.get("lemma") or "?" for x in nm["unmatched_b"][:MD_LIST_LIMIT])))
        if bits:
            names.append("%s — %s (%d matched)" % (name, "; ".join(bits), len(nm.get("matches") or [])))
    if names:
        thr = next((p["names"].get("threshold") for p in pairs.values() if p.get("names")), None)
        out.append("- **Names** (heuristic, transliteration similarity ≥ %s): %s" % (_num(thr), " | ".join(names)))
    lengths = []
    for name, p in pairs.items():
        ln = p.get("length")
        if ln and ln.get("outlier"):
            lengths.append("%s %s× the book median ratio (%s / %s word tokens)" % (
                name, _num(ln.get("relative")), ln.get("a_tokens"), ln.get("b_tokens")))
    if lengths:
        out.append("- **Length** (heuristic, outside %s–%s): %s" % (
            _num(DEFAULT_LENGTH["low"]), _num(DEFAULT_LENGTH["high"]), " · ".join(lengths)))
    lf = row.get("latin_follows") or {}
    summ = (lf.get("summary") or {})
    if lf.get("status") == "computed" and summ.get("verdict") not in (None, "no_divergence"):
        items = ", ".join("%s → %s" % (it.get("lemma"), it.get("verdict")) for it in (lf.get("items") or [])[:MD_LIST_LIMIT])
        counts = " · ".join("%s %d" % (k, v) for k, v in (summ.get("counts") or {}).items())
        out.append("- **Latin follows** (heuristic, where Greek and Hebrew diverge): %s (%s): %s"
                   % (summ.get("verdict"), counts, items))
    elif lf.get("status") == "undetermined":
        streams = [s for s in (lf.get("streams") or []) if isinstance(s, Mapping)]
        # a language with no text here (NT / Tobit Hebrew) is already in the table: say nothing more then
        if not streams or any(s.get("cause") != "missing_text" for s in streams):
            causes = "; ".join("%s %s" % (LANG_NAMES.get(s.get("lang"), s.get("lang")), s.get("cause"))
                               for s in streams) or (lf.get("reason") or "no reason given")
            out.append("- **Latin follows** (heuristic) `undetermined`: %s" % causes)
    out.extend(_apparatus_lines(row.get("apparatus") or {}))
    out.extend(_keyed_lines(row.get("keyed_apparatus") or [], row.get("keyed_apparatus_status")))
    out.extend(_version_lines(row.get("versions") or []))
    if out[-1] != "":
        out.append("")
    return out


DEFAULT_LENGTH = {"low": 0.6, "high": 1.67}
NUMBER_VERDICT_TEXT = {"sum_match": "sum match (different items, same total)",
                       "differ_minor": "minor difference (only a lone idiomatic one / two differs)",
                       "differ": "differ"}


def source_only_markdown(row: Mapping[str, Any]) -> List[str]:
    lang = row.get("lang")
    name = LANG_NAMES.get(lang, lang)
    ref = _ref_text(row["source_ref"])
    after = row.get("after_saints") or [0, 0]
    if not book_meta(str(row.get("book") or "")).in_canon:
        where = "outside the Saints.Bible canon"
    elif tuple(after) == (0, 0):
        where = "before the first verse of the book"
    else:
        where = "after Saints %s" % _ref_text(after)
    anchor = (" (extra-site anchor %s)" % _ref_text(row["extra_site_anchor"])) if row.get("extra_site_anchor") else ""
    if row.get("source_kind") == "prologue":
        # Sirach 1:1 = Prologue + Saints 1:1 (mapping.PARTIAL_SOURCES): only the left-out part is source-only
        from .mapping import partial_source_of
        part = partial_source_of(str(lang), str(row.get("book") or ""), tuple(row["source_ref"]))
        left = part.left_out if part is not None else "Prologue"
        rest = (" (the rest is Saints %s)" % _ref_text(part.saints)) if part is not None else ""
        what = "the %s part of this source verse has no Saints.Bible verse%s" % (left, rest)
    elif row.get("source_kind") == "not_in_pinned_versification":
        # only missing from the pinned inventory: whether Saints.Bible has a counterpart is not known
        what = ("the pinned versification does not hold this source verse: no Saints.Bible verse is assumed and it "
                "is never paired by number")
    else:
        what = "this source verse has no Saints.Bible verse"
    out = ["### Source-only verse: %s %s (%s)" % (name, ref, where), "",
           "%s — %s%s." % (_status(row.get("status"), row.get("reason")), what, anchor),
           ""]
    text = row.get("text") or ""
    if row.get("export_status") != "present":
        text = "[%s: %s]" % (row.get("export_status"), row.get("export_reason"))
    out.extend(md_table(["Language", "Source ref (native)", "Export", "Text"],
                        [[name, ref, row.get("export_status") or "", text]]))
    out.append("")
    notes = [str(n) for n in (row.get("notes") or []) if n]
    if notes:
        out.append("- **Notes**: " + " · ".join(notes))
        out.append("")
    return out


def _chapter_warnings(ch: Mapping[str, Any]) -> List[str]:
    """Distinct verse warnings of a chapter (context-wide ones repeat on every verse: shown once)."""
    seen: Dict[Tuple[str, str], int] = {}
    for r in ch.get("rows") or []:
        for w in r.get("warnings") or []:
            if isinstance(w, Mapping):
                key = (str(w.get("warning")), str(w.get("reason") or ""))
                seen[key] = seen.get(key, 0) + 1
    return ["- `%s` (%d verse(s)): %s" % (k[0], n, k[1] or "no reason given") for k, n in sorted(seen.items())]


def chapter_markdown(ch: Mapping[str, Any], open_only: bool = True, data_name: Optional[str] = None) -> str:
    """The Markdown file of one compared Saints chapter (``compare.ChapterComparison.to_dict()``).
    ``data_name``: the JSON file next to it holding the data (default: the book JSON)."""
    slug = ch["book"]
    b = book_meta(slug)
    in_studio = bool(ch.get("in_studio", True)) and b.in_canon
    lines = ["# %s %d — Greek · Hebrew · Latin (%s)" % (
        b.title, ch["chapter"], "Saints.Bible numbering" if in_studio else "source-only rows"), ""]
    lines += _legend() + _banner(open_only) + [""]
    lines.append("Saints verses: %d · source-only rows: %d · %s" % (
        ch.get("rows_saints", 0), ch.get("rows_source_only", 0), _generator_line()))
    lines.append("")
    if in_studio:
        counts = ch.get("status_counts") or {}
        lines.extend(md_table(["Language"] + list(STATUSES),
                              [[LANG_NAMES[l]] + [str((counts.get(l) or {}).get(s, 0)) for s in STATUSES]
                               for l in LANGS]))
    else:
        # a book outside the canon (a newer local export, e.g. Tobit): no Saints.Bible verse exists, so every
        # verse the export holds is a source-only row, never paired with a Saints verse by number
        lines.append("%s — this book is outside the Saints.Bible canon: every verse the export holds is listed "
                     "as a source-only row in source order, never paired with a Saints verse by number." % (
                         _status(ch.get("status"), ch.get("reason"))))
        lines.append("")
        per = Counter(r.get("lang") for r in ch.get("rows") or [] if r.get("kind") == "source_only")
        lines.extend(md_table(["Language", "Source-only rows"], [[LANG_NAMES[l], per.get(l, 0)] for l in LANGS]))
    lines.append("")
    lines.append("Data: `%s` (this folder). Inputs, hashes and thresholds: [%s](../../%s)." % (
        data_name or book_json_rel(slug).rsplit("/", 1)[-1], SUMMARY_NAME, SUMMARY_NAME))
    lines.append("")
    warns = _chapter_warnings(ch)
    if warns:
        lines += ["**Warnings** (the comparison ran; these parts are missing or doubtful):"] + warns + [""]
    for r in ch.get("rows") or []:
        if r.get("kind") == "source_only":
            lines.extend(source_only_markdown(r))
        else:
            lines.extend(verse_markdown(r))
    return "\n".join(lines).rstrip("\n") + "\n"


# ---------------------------------------------------------------------------------------------------
# Comparison: statistics, JSON and writing
# ---------------------------------------------------------------------------------------------------

def _bump(d: Dict[str, Any], *keys: str, n: int = 1) -> None:
    for k in keys[:-1]:
        d = d.setdefault(k, {})
    d[keys[-1]] = d.get(keys[-1], 0) + n


def compare_stats(book: Mapping[str, Any], min_bridgeable: int = 3) -> Dict[str, Any]:
    """Counts of one compared book (``compare.BookComparison.to_dict()``), the summary's raw material.

    ``coverage`` per pair: ``with_value`` (verses with a coverage value), ``eligible`` (at least
    ``min_bridgeable`` bridgeable lemmas both ways: the population the threshold was measured on), their
    sum and a histogram of the eligible values rounded to 2 decimals."""
    st: Dict[str, Any] = {"book": book.get("book"), "chapters": 0, "saints_verses": 0, "source_only_rows": {},
                          "status_counts": {}, "reason_counts": {}, "pair_status": {}, "coverage": {},
                          "signals": {}, "pack_filing": {}, "latin_follows": {},
                          "latin_follows_undetermined_causes": {}, "apparatus": {}, "pair_undetermined": {},
                          "numbers": {}, "keyed_entries": 0, "keyed_status": {}, "versions": {},
                          "version_records": {}}
    outside = not (bool(book.get("in_studio", True)) and book_meta(str(book.get("book") or "")).in_canon)
    if outside:
        st["in_studio"] = False             # a book outside the canon: source-only rows, no Saints chapter
        st["source_only_chapters"] = 0
    for ch in book.get("chapters") or []:
        if outside:
            st["source_only_chapters"] += 1
        else:
            st["chapters"] += 1
        for r in ch.get("rows") or []:
            if r.get("kind") == "source_only":
                _bump(st["source_only_rows"], r.get("lang") or "?")
                continue
            st["saints_verses"] += 1
            for lang, v in (r.get("langs") or {}).items():
                _bump(st["status_counts"], lang, v.get("status"))
                _bump(st["reason_counts"], lang, v.get("status"), v.get("reason") or "")
                _bump(st["pack_filing"], lang, v.get("pack_filing") or "none")
            for name, p in (r.get("pairs") or {}).items():
                _bump(st["pair_status"], name, p.get("status"))
                for u in p.get("undetermined") or []:
                    if isinstance(u, Mapping):
                        _bump(st["pair_undetermined"], name, str(u.get("finding") or "?"))
                nv = (p.get("numbers") or {}).get("verdict")
                if nv not in (None, "none"):
                    _bump(st["numbers"], name, nv)
                c = p.get("coverage")
                if c and c.get("value") is not None:
                    cov = st["coverage"].setdefault(name, {"with_value": 0, "eligible": 0, "eligible_sum": 0.0,
                                                           "hist": {}})
                    cov["with_value"] += 1
                    if (c["a_to_b"]["bridgeable"] >= min_bridgeable and c["b_to_a"]["bridgeable"] >= min_bridgeable):
                        cov["eligible"] += 1
                        cov["eligible_sum"] = round(cov["eligible_sum"] + float(c["value"]), 6)
                        _bump(cov["hist"], "%.2f" % float(c["value"]))
            for s in r.get("signals") or []:
                _bump(st["signals"], s.get("pair") or "?", s.get("signal") or "?")
            lf = r.get("latin_follows") or {}
            if lf.get("status") == "computed":
                _bump(st["latin_follows"], (lf.get("summary") or {}).get("verdict") or "?")
            else:
                _bump(st["latin_follows"], "undetermined")
                streams = [s for s in (lf.get("streams") or []) if isinstance(s, Mapping)]
                if not streams:
                    _bump(st["latin_follows_undetermined_causes"], "no_stream_cause")
                for s_ in streams:
                    _bump(st["latin_follows_undetermined_causes"], "%s:%s" % (s_.get("lang"), s_.get("cause")))
            app = r.get("apparatus") or {}
            units = app.get("units") or []
            if units:
                _bump(st["apparatus"], "verses_with_units")
                _bump(st["apparatus"], "units", n=len(units))
                for u in units:
                    _bump(st["apparatus"], "lexical_relation", unit_lexical_relation(u))
                rd = [x for u in units for x in (u.get("readings") or [])]
                _bump(st["apparatus"], "readings", n=len(rd))
                _bump(st["apparatus"], "apparatus_only_readings", n=sum(1 for x in rd if x.get("apparatus_only")))
            st["keyed_entries"] += len(r.get("keyed_apparatus") or [])
            ks = (r.get("keyed_apparatus_status") or {}).get("status")
            if ks:
                _bump(st["keyed_status"], str(ks))
            for v in r.get("versions") or []:
                _bump(st["versions"], v.get("family") or "?", v.get("status") or "?")
                if v.get("version_id"):
                    _bump(st["version_records"], v["version_id"], v.get("status") or "?")
    for cov in st["coverage"].values():
        cov["hist"] = dict(sorted(cov["hist"].items()))
    if "lexical_relation" in st["apparatus"]:
        st["apparatus"]["lexical_relation"] = dict(sorted(st["apparatus"]["lexical_relation"].items()))
    for k in ("status_counts", "pack_filing", "signals", "pair_status", "pair_undetermined", "numbers"):
        st[k] = {a: dict(sorted(b.items())) for a, b in sorted(st[k].items())}
    st["reason_counts"] = {l: {s: dict(sorted(r.items())) for s, r in sorted(v.items())}
                           for l, v in sorted(st["reason_counts"].items())}
    st["versions"] = {f: dict(sorted(v.items())) for f, v in sorted(st["versions"].items())}
    st["version_records"] = {f: dict(sorted(v.items())) for f, v in sorted(st["version_records"].items())}
    st["latin_follows"] = dict(sorted(st["latin_follows"].items()))
    st["latin_follows_undetermined_causes"] = dict(sorted(st["latin_follows_undetermined_causes"].items()))
    st["keyed_status"] = dict(sorted(st["keyed_status"].items()))
    st["source_only_rows"] = dict(sorted(st["source_only_rows"].items()))
    return st


def book_payload(book: Mapping[str, Any], *, open_only: bool, parameters: Mapping[str, Any],
                 inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    """The per-book JSON: the comparison of every compared chapter plus what it was computed with."""
    b = book_meta(book["book"])
    body = strip_volatile({k: v for k, v in book.items() if k not in ("chapters",)})
    return {
        "schema": SCHEMA_BOOK,
        "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
        "label": LABEL_NEVER_VOTE,
        "open_only": bool(open_only),
        "distribution": DISTRIBUTION_OPEN if open_only else DISTRIBUTION_LOCAL,
        "book": b.slug, "title": b.title, "division": b.division, "folder": b.folder_name,
        "in_studio": bool(book.get("in_studio", True)) and b.in_canon,
        "numbering": {"rows": "Saints.Bible", "refs": dict(SOURCE_NUMBERING)},
        "statuses": dict(STATUS_HELP),
        "summary": body,
        "parameters": dict(parameters),
        "inputs": [dict(x) for x in inputs],
        "chapters": strip_volatile(book.get("chapters") or []),
    }


def chapter_payload(book: Mapping[str, Any], ch: Mapping[str, Any], *, open_only: bool,
                    parameters: Mapping[str, Any], inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    """The JSON of one chapter compared alone (``compare --chapter``): the book payload's fields with one
    chapter and ``scope`` saying so (book medians are still measured on the whole book)."""
    d = book_payload(dict(book, chapters=[ch]), open_only=open_only, parameters=parameters, inputs=inputs)
    d["schema"] = SCHEMA_CHAPTER
    d["scope"] = {"whole_book": False, "chapter": int(ch["chapter"]),
                  "note": "one chapter compared alone; book-level medians (length ratio) are measured on the "
                          "whole book, so the rows equal those of a whole-book run"}
    return d


def write_compare_book(writer: ReportWriter, book: Mapping[str, Any], *, parameters: Mapping[str, Any],
                       inputs: Sequence[Mapping[str, Any]] = (), section_inputs: Optional[Sequence[Mapping[str, Any]]] = None,
                       whole_book: bool = True) -> Dict[str, Any]:
    """Write a compared book (``compare.BookComparison.to_dict()``) with its summary section(s).

    ``whole_book`` (every chapter compared): one Markdown file per chapter, the book's JSON.gz and the section
    ``compare_section_name`` (scope ``compare:<slug>``).  Otherwise (``compare --chapter``) each chapter is
    written alone: its Markdown, its own JSON.gz (``chapter_json_rel``; the book JSON is never rewritten with
    a subset) and its section ``compare_chapter_section_name`` (scope ``compare:<slug>:<chapter>``).
    Returns ``compare_stats`` of everything written (``chapters_written``)."""
    slug = book["book"]
    mb = int(((parameters.get("thresholds") or {}).get("low_lexical_coverage") or {}).get("min_bridgeable", 3))
    sec_inputs = inputs if section_inputs is None else section_inputs
    saved = writer.scope
    try:
        if whole_book:
            writer.scope = compare_scope(slug)
            for ch in book.get("chapters") or []:
                writer.write_text(chapter_md_rel(slug, ch["chapter"]), chapter_markdown(ch, writer.open_only),
                                  "compare_chapter_md")
            payload = book_payload(book, open_only=writer.open_only, parameters=parameters, inputs=inputs)
            writer.write_json(book_json_rel(slug), payload, "compare_book_json_gz", gz=True, compact=True)
            stats = compare_stats(book, mb)
            stats["whole_book"] = True
            stats["chapters_written"] = [int(ch["chapter"]) for ch in book.get("chapters") or []]
            write_section(writer, compare_section_name(slug), stats, inputs=sec_inputs, parameters=parameters)
            return stats
        for ch in book.get("chapters") or []:
            c = int(ch["chapter"])
            writer.scope = compare_scope(slug, c)
            jrel = chapter_json_rel(slug, c)
            writer.write_text(chapter_md_rel(slug, c), chapter_markdown(ch, writer.open_only,
                                                                        jrel.rsplit("/", 1)[-1]),
                              "compare_chapter_md")
            writer.write_json(jrel, chapter_payload(book, ch, open_only=writer.open_only, parameters=parameters,
                                                    inputs=inputs), "compare_chapter_json_gz", gz=True, compact=True)
            cst = compare_stats(dict(book, chapters=[ch]), mb)
            cst["whole_book"] = False
            cst["chapters_written"] = [c]
            write_section(writer, compare_chapter_section_name(slug, c), cst, inputs=sec_inputs,
                          parameters=parameters)
        stats = compare_stats(book, mb)
        stats["whole_book"] = False
        stats["chapters_written"] = [int(ch["chapter"]) for ch in book.get("chapters") or []]
        return stats
    finally:
        writer.scope = saved


# ---------------------------------------------------------------------------------------------------
# Quotations
# ---------------------------------------------------------------------------------------------------

QUOTATIONS_JSON = "quotations/NT-OT-Quotations.json.gz"
QUOTATIONS_MD = "quotations/NT-OT-Quotations.md"


def quotations_stats(records: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    card = Counter(r.get("cardinality") for r in records)
    sources = Counter("+".join(c.get("sources") or []) or "none" for r in records for c in r.get("candidates") or [])
    books = Counter(r["nt"]["book"] for r in records)
    formulas = Counter(f.get("kind") for r in records for x in r.get("formulas") or [] for f in x.get("formulas") or [])
    checks = Counter((s.get("numbering_check") or {}).get("outcome") or "none"
                     for r in records for c in r.get("candidates") or [] for s in c.get("swete") or [])
    in_swete = sum(1 for r in records for c in r.get("candidates") or [] if c.get("in_swete"))
    cands = [c for r in records for c in r.get("candidates") or []]
    bases = Counter(b.get("basis") or "?" for c in cands for b in c.get("analysis_bases") or [] if isinstance(b, Mapping))
    primary = Counter(((c.get("analysis") or {}).get("ot_basis") or {}).get("basis") or "?"
                      for c in cands if c.get("analysis"))
    alternatives = Counter(k for c in cands for k in (c.get("alternative_analyses") or {}))
    return {"passages": len(records), "candidates": sum(len(r.get("candidates") or []) for r in records),
            "candidates_in_swete": in_swete, "cardinality": dict(sorted(card.items())),
            "candidate_sources": dict(sorted(sources.items())), "nt_books": len(books),
            "passages_by_book": {k: books[k] for k in sorted(books, key=lambda s: book_info(s).order)},
            "formula_kinds": dict(sorted(formulas.items())), "swete_numbering_checks": dict(sorted(checks.items())),
            "analysis_bases": dict(sorted(bases.items())), "primary_analysis_basis": dict(sorted(primary.items())),
            "alternative_analyses": dict(sorted(alternatives.items()))}


def _texts_line(items: Sequence[Mapping[str, Any]]) -> str:
    parts = []
    for t in items:
        txt = t.get("text") or ("[%s]" % t.get("status"))
        parts.append("%s %s" % (_ref_text(t["ref"]), txt))
    return " ".join(parts)


#: Analysis bases of a quotation candidate in the order ``quotations`` chooses the primary one
#: (``quotations.BASES``): Swete's cited span, the n-gram channel's detected span, the numbering suggestion.
QUOTATION_BASES = ("cited", "detected", "numbering_suggestion")


def _basis_text(ob: Any, name: Optional[str] = None) -> str:
    """The analysis basis of a quotation analysis (``analysis['ot_basis']``) in words: which basis, its OT and NT
    verses, and whether it is the primary one."""
    if not isinstance(ob, Mapping):
        return "%s basis" % (name or "unnamed")
    return "%s basis%s (OT %s; NT %s)" % (ob.get("basis") or name or "unnamed",
                                         ", primary" if ob.get("primary") else "",
                                         ob.get("label") or "—", ob.get("nt_label") or "—")


def _agreement_text(a: Mapping[str, Any]) -> str:
    sa = a.get("specific_agreements") or {}
    return "LXX %s · MT %s%s%s" % (
        _num(a.get("lxx_agreement")), _num(a.get("mt_agreement")),
        ("; LXX-only lemmas: " + _lemma_list(sa.get("lxx_only") or [])) if sa.get("lxx_only") else "",
        ("; MT-only lemmas: " + _lemma_list(sa.get("mt_only") or [])) if sa.get("mt_only") else "")


def _candidate_lines(i: int, c: Mapping[str, Any]) -> List[str]:
    ot = c.get("ot") or {}
    head = "%d. **%s** (%s numbering) — sources: %s" % (i, ot.get("label"), ot.get("numbering") or "Studio Greek",
                                                       ", ".join(c.get("sources") or []) or "—")
    out = [head]
    det = c.get("detection")
    if det:
        out.append("   - detection (heuristic n-gram channel): %s NT tokens covered, best coverage %s, longest run %s"
                   % (det.get("covered"), _num(det.get("best_coverage")), det.get("longest_run")))
    for s in c.get("swete") or []:
        pr = s.get("printed") or {}
        printed = " ".join(str(pr.get(k)) for k in ("ot_book", "ot", "nt_book", "nt") if pr.get(k))
        chk = (s.get("numbering_check") or {})
        sug = chk.get("suggested")
        out.append("   - Swete %s (%s, p. %s, %s): printed “%s” → %s ⇐ %s; numbering check (heuristic): %s%s%s" % (
            s.get("row"), s.get("role"), s.get("page"), s.get("pairing"), printed, s.get("nt"), s.get("ot"),
            chk.get("outcome"), (" — suggests %s" % sug.get("label")) if sug else "",
            " (query)" if s.get("query") else ""))
    maps = []
    for m in c.get("mapping") or []:
        for sv in m.get("saints") or []:
            h, l = sv.get("hebrew") or {}, sv.get("latin") or {}
            maps.append("Saints %s → MT %s `%s`, Latin %s `%s`" % (
                _ref_text(sv["ref"]), ", ".join(_ref_text(x) for x in h.get("refs") or []) or "—", h.get("status"),
                ", ".join(_ref_text(x) for x in l.get("refs") or []) or "—", l.get("status")))
        if not m.get("saints"):
            maps.append("%s `%s` (%s)" % (m.get("label"), m.get("status"), m.get("reason")))
    if maps:
        out.append("   - mapping: " + "; ".join(maps))
    a = c.get("analysis")
    if a:
        out.append("   - agreement (statistical; never a vote) on the %s: %s" % (_basis_text(a.get("ot_basis")),
                                                                          _agreement_text(a)))
        lacking = [x for x in a.get("mt_lemmas") or [] if x.get("category") in ("neither", "lxx_only")]
        if lacking:
            out.append("   - MT lemmas with no Greek partner in the NT passage (statistical): " + _lemma_list(lacking))
        alts = c.get("alternative_analyses") or {}
        for name in sorted(alts, key=lambda k: (QUOTATION_BASES.index(k) if k in QUOTATION_BASES else 99, k)):
            alt = alts[name] or {}
            out.append("   - alternative analysis on the %s: %s" % (_basis_text(alt.get("ot_basis"), name),
                                                                    _agreement_text(alt)))
        same = [b for b in c.get("analysis_bases") or [] if isinstance(b, Mapping) and b.get("same_as")]
        for b in same:
            out.append("   - %s basis (OT %s; NT %s) = the %s basis's verses: analysed once" % (
                b.get("basis"), b.get("ot_label"), b.get("nt_label"), b.get("same_as")))
    t = c.get("texts") or {}
    if t.get("greek"):
        out.append("   - Greek OT: " + _texts_line(t["greek"]))
    for h in t.get("hebrew") or []:
        if h.get("texts"):
            out.append("   - Hebrew (MT %s): %s" % (", ".join(_ref_text(x) for x in h.get("hebrew_refs") or []),
                                                  _texts_line(h["texts"])))
    for l in t.get("latin") or []:
        if l.get("texts"):
            out.append("   - Latin (%s): %s" % (", ".join(_ref_text(x) for x in l.get("latin_refs") or []),
                                              _texts_line(l["texts"])))
    for v in t.get("latin_iuxta_hebraeos") or []:
        if v.get("text"):
            out.append("   - Latin iuxta Hebraeos (%s; %s · %s): %s" % (v.get("version_id"), v.get("licence"),
                                                                      v.get("distribution"), v.get("text")))
        elif v.get("status"):
            out.append("   - Latin iuxta Hebraeos: `%s` · %s" % (v.get("status"), v.get("reason")))
    return out


def quotations_markdown(payload: Mapping[str, Any], open_only: bool = True) -> str:
    recs = payload.get("records") or []
    st = payload.get("stats") or {}
    lines = ["# New Testament quotations of the Old Testament — Greek · Hebrew · Latin", ""]
    lines += ["> **Informational — never a vote.** Every candidate is listed; none is chosen. NT refs are Studio "
              "Greek NT numbering, OT refs Studio Greek (Swete) numbering, mapped to Saints.Bible, MT and Latin.",
              "> Candidates come from Swete's printed table (public domain) and an n-gram channel (*heuristic*, "
              "thresholds tuned on Swete's own pairs, in-sample); LXX / MT agreement goes through the lemma bridge "
              "(*statistical*). Agreement with the MT can reflect later correction toward the Hebrew."]
    lines += _banner(open_only) + [""]
    lines.append("Passages: %s · candidates: %s (in Swete: %s) · %s" % (
        st.get("passages"), st.get("candidates"), st.get("candidates_in_swete"), _generator_line()))
    lines.append("")
    lines.extend(md_table(["Cardinality", "Passages"], [[k, v] for k, v in (st.get("cardinality") or {}).items()]))
    lines.append("")
    current = None
    for r in recs:
        nt = r["nt"]
        if nt["book"] != current:
            current = nt["book"]
            lines += ["## %s" % book_info(current).title, ""]
        lines.append("### %s — %d candidate%s (%s)" % (nt.get("label"), r.get("n_candidates", 0),
                                                        "" if r.get("n_candidates") == 1 else "s", r.get("note")))
        lines.append("")
        for g in (r.get("texts") or {}).get("greek") or []:
            lines.append("> %s %s" % (_ref_text(g["ref"]), g.get("text") or ""))
        lines.append("")
        fm = ["%s %s «%s»" % (_ref_text(x["ref"]), f.get("kind"), f.get("matched"))
              for x in r.get("formulas") or [] for f in x.get("formulas") or []]
        if fm:
            lines.append("Introductory formulas (heuristic): " + "; ".join(fm))
            lines.append("")
        for i, c in enumerate(r.get("candidates") or [], 1):
            lines.extend(_candidate_lines(i, c))
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def quotations_payload(records: Sequence[Any], *, open_only: bool, parameters: Mapping[str, Any],
                       swete: Mapping[str, Any], inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    recs = strip_volatile([r.to_dict() if hasattr(r, "to_dict") else dict(r) for r in records])
    return {"schema": SCHEMA_QUOTATIONS, "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
            "label": "NT -> OT quotation candidates (informational; never a vote; none is chosen)",
            "open_only": bool(open_only), "distribution": DISTRIBUTION_OPEN if open_only else DISTRIBUTION_LOCAL,
            "parameters": dict(parameters), "swete": dict(swete), "inputs": [dict(x) for x in inputs],
            "stats": quotations_stats(recs), "records": recs}


def write_quotations(writer: ReportWriter, records: Sequence[Any], *, parameters: Mapping[str, Any],
                     swete: Mapping[str, Any], inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    payload = quotations_payload(records, open_only=writer.open_only, parameters=parameters, swete=swete,
                                 inputs=inputs)
    writer.write_json(QUOTATIONS_JSON, payload, "quotations_json_gz", gz=True, compact=True)
    writer.write_text(QUOTATIONS_MD, quotations_markdown(payload, writer.open_only), "quotations_md")
    return payload["stats"]


# ---------------------------------------------------------------------------------------------------
# English check
# ---------------------------------------------------------------------------------------------------

def english_stats(report: Mapping[str, Any]) -> Dict[str, Any]:
    s = dict(report.get("summary") or {})
    s.pop("measured_on", None)
    s["english_distribution"] = report.get("english_distribution")
    s["english_status"] = report.get("english_status")
    s["base_difference"] = (report.get("base_difference") or {}).get("kind")
    return s


def _finding_text(f: Mapping[str, Any]) -> str:
    d = f.get("detail") or {}
    if f.get("kind") == "apparatus_translation_impact" and d.get("draft_note"):
        extra = " (singular apparatus witness)" if d.get("singular_apparatus_witness") else ""
        return str(d["draft_note"]) + extra
    if f.get("kind") == "apparatus_impact_undetermined":
        return ("lexical relation `undetermined`: resolved lemmas agree, unresolved words could hide a "
                "difference (adopted: %s; reading *%s* — %s: %s)%s" % (
                    _plain_list(d.get("unresolved_adopted") or []) or "–", d.get("reading"),
                    ", ".join(d.get("witnesses") or []) or "—",
                    _plain_list(d.get("unresolved_reading") or []) or "–",
                    (" · spelling-similar pairs (information only): %s" % ", ".join(
                        "%s/%s" % tuple(x) for x in d.get("spelling_similar") or [] if len(x) == 2))
                    if d.get("spelling_similar") else ""))
    if f.get("kind") == "number_mismatch":
        return "English only %s; Greek only %s%s" % (
            _plain_list(d.get("english_only") or []) or "–", _plain_list(d.get("greek_only") or []) or "–",
            ("; found in the apparatus: %s" % _plain_list(d.get("found_in_apparatus") or []))
            if d.get("found_in_apparatus") else "")
    if f.get("kind") == "name_unmatched":
        return "English only %s; Greek only %s" % (_plain_list(d.get("english_only") or []) or "–",
                                                    _plain_list(d.get("greek_only") or []) or "–")
    if f.get("kind") == "english_may_follow_rival_reading":
        return "rule %s; rival reading *%s* (%s)" % (d.get("rule"), d.get("reading"),
                                                      ", ".join(d.get("witnesses") or []))
    keys = [k for k in ("reason_detail", "note", "labels", "reading", "lemma") if d.get(k)]
    return "; ".join("%s: %s" % (k, d[k]) for k in keys)


def english_markdown(report: Mapping[str, Any], open_only: bool = True) -> str:
    slug = report["book"]
    b = book_info(slug)
    eng = report.get("english") or {}
    lines = ["# %s — Saints English fidelity check against the Studio Greek critical text" % b.title, ""]
    lines += ["> **Informational fidelity check — never edits, weights or votes.** Findings marked *heuristic* "
              "use the stated thresholds; *rule* findings follow fixed rules.",
              "> A difference of base (Rahlfs–Hanhart / Old Greek Daniel / NA28 against the Swete-based, "
              "Theodotion-Daniel, eclectic-NT Studio text) is labelled `base_difference`, not an error."]
    lines += _banner(open_only) + [""]
    lines.append("English source: `%s` (%s; sha256 `%s`; pinned match: %s; licence: %s; distribution: %s) · %s" % (
        eng.get("source"), eng.get("source_format"), eng.get("sha256"), eng.get("pinned_match"), eng.get("licence"),
        eng.get("distribution"), _generator_line()))
    lines.append("")
    bd = report.get("base_difference") or {}
    if bd:
        lines.append("Base: `%s` — %s" % (bd.get("kind"), bd.get("note")))
        lines.append("")
    s = report.get("summary") or {}
    lines.extend(md_table(["Count", "Value"], [[k, s.get(k)] for k in (
        "english_units", "english_units_unanchored", "english_bracketed_units", "saints_verses_checked",
        "saints_verses_with_english", "saints_verses_with_studio_greek", "groups_compared",
        "groups_content_undetermined", "rival_flags")]))
    lines.append("")
    fk = s.get("findings_by_kind") or {}
    if fk:
        lines.extend(md_table(["Finding kind", "Count"], [[k, v] for k, v in fk.items()]))
        lines.append("")
    by_kind: Dict[str, List[Mapping[str, Any]]] = {}
    for f in report.get("findings") or []:
        by_kind.setdefault(f.get("kind"), []).append(f)
    for kind in sorted(by_kind):
        lines += ["## %s (%d)" % (kind, len(by_kind[kind])), ""]
        rows = []
        for f in by_kind[kind]:
            rows.append([", ".join(_ref_text(x) for x in f.get("saints") or []) or "—",
                         ", ".join(f.get("english_labels") or []) or "—",
                         ", ".join(_ref_text(x) for x in f.get("greek_refs") or []) or "—",
                         _status(f.get("status"), f.get("reason")), f.get("method"), _finding_text(f)])
        lines.extend(md_table(["Saints", "English label", "Greek ref", "Status", "Method", "Detail"], rows))
        lines.append("")
    rules = report.get("rules") or {}
    if rules:
        lines += ["## Rules", ""] + ["- %s: %s" % (k, v) for k, v in rules.items()]
    return "\n".join(lines).rstrip("\n") + "\n"


def write_english_book(writer: ReportWriter, report: Any) -> Dict[str, Any]:
    """Write one book's English check (JSON.gz without English verse text, and Markdown).  Refused in
    open mode when the English source is local-only."""
    d = report.to_dict(include_text=False) if hasattr(report, "to_dict") else dict(report)
    dist = d.get("english_distribution")
    if writer.open_only and dist not in (DISTRIBUTION_OPEN, None):
        raise OutputRefused("the Saints English of %s is %s; it is not written to open-licence output"
                            % (d.get("book"), dist))
    d = writer.scrub(d)
    slug = d["book"]
    d["generator"] = {"name": GENERATOR, "version": GENERATOR_VERSION}
    writer.write_json(english_rel(slug, "json.gz"), d, "english_json_gz", gz=True, compact=True)
    writer.write_text(english_rel(slug, "md"), english_markdown(d, writer.open_only), "english_md")
    return english_stats(d)


# ---------------------------------------------------------------------------------------------------
# Versions
# ---------------------------------------------------------------------------------------------------

VERSIONS_JSON = "versions/versions-summary.json"
#: Fields of a TVTMS erratum (``tvtms.Erratum.to_dict()``) carried into the versions summary: the correction,
#: who verified it and the review record (reviewer, sources, the upstream anchor as printed with its file lines,
#: the corrected anchor, and what stays uncertain).
ERRATA_KEYS = ("id", "tradition", "source", "standard_was", "standard", "applied", "rows", "reason", "verified_by",
               "reviewed_by", "review_sources", "upstream_anchor", "corrected_anchor", "uncertainty")
VERSIONS_MD = "versions/VERSIONS-SUMMARY.md"


def versions_payload(registry: Any, *, open_only: bool, inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    from .versions import registry as R
    # ``source_path`` is portable (relative to the input root); ``source_label`` names the input
    records = [] if registry is None else registry.records_summary(open_only=open_only)
    tv = getattr(registry, "tvtms", None) if registry is not None else None
    if tv is None:
        from .versions import tvtms as T
        tv = T.default()
    errata = list(getattr(tv, "errata_report", []) or [])
    return {"schema": SCHEMA_VERSIONS, "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
            "label": "versional witnesses (displayed, never voting; records are never pooled)",
            "open_only": bool(open_only), "distribution": DISTRIBUTION_OPEN if open_only else DISTRIBUTION_LOCAL,
            "inputs": [dict(x) for x in inputs], "records": records,
            "tvtms": {"routes_use": R.tvtms_source() if R.tvtms_source() == "vendored" else "given file",
                      "errata": [{k: e.get(k) for k in ERRATA_KEYS}
                                 if isinstance(e, dict) else str(e) for e in errata]},
            "stats": {"records": len(records),
                      "by_classification": dict(sorted(Counter(r.get("classification") or r.get("language") or "?"
                                                               for r in records).items())),
                      "by_licence": dict(sorted(Counter(r.get("licence") or "?" for r in records).items())),
                      "by_distribution": dict(sorted(Counter(r.get("distribution") or "?" for r in records).items())),
                      "verses": sum(int(r.get("verse_count") or 0) for r in records)}}


def versions_markdown(payload: Mapping[str, Any], open_only: bool = True) -> str:
    lines = ["# Versional witnesses — summary", "",
             "> **Displayed, never voting.** Each edition is its own record (several Sefaria editions of one Targum "
             "are never pooled). Stored SWORD slot counts are slots of the KJV index, not claims of native verse "
             "coverage or omissions."]
    lines += _banner(open_only) + ["", _generator_line(), ""]
    inp = payload.get("inputs") or []
    if inp:
        lines += ["## Inputs", ""]
        lines.extend(md_table(["Input", "Status", "Path", "sha256", "Licence · distribution", "Open records" if open_only
                               else "Records"],
                              [[x.get("name"), x.get("status") or "", "`%s`" % x.get("path") if x.get("path") else "",
                                x.get("sha256") or "", "%s · %s" % (x.get("licence"), x.get("distribution"))
                                if x.get("licence") else "",
                                len(x.get("open_records" if open_only else "records") or [])
                                if ("open_records" in x or "records" in x) else ""] for x in inp]))
        lines.append("")
    recs = payload.get("records") or []
    lines += ["## Records (%d)" % len(recs), ""]
    if recs:
        lines.extend(md_table(["Id", "Title", "Language / class", "Numbering", "Licence", "Tier", "Distribution",
                               "Books", "Verses", "Empty", "Stored slots", "Licence decision"],
                              [[r.get("id"), r.get("title"), "%s / %s" % (r.get("language"), r.get("classification")),
                                r.get("numbering"), r.get("licence"), r.get("tier"), r.get("distribution"),
                                r.get("books"), r.get("verse_count"), r.get("empty_count"),
                                r.get("stored_slots") if r.get("stored_slots") is not None else "",
                                (r.get("licence_decision") or {}).get("decision")
                                or (r.get("licence_decision") or {}).get("rule") or ""] for r in recs]))
    else:
        lines.append("No version records" + (" with an open licence" if open_only else "") + " were loaded.")
    lines.append("")
    tv = payload.get("tvtms") or {}
    errata = [e for e in tv.get("errata") or [] if isinstance(e, dict)]
    lines += ["## TVTMS", "", "Routes use the %s TVTMS tables; errata applied: %d." % (
        tv.get("routes_use"), sum(1 for e in errata if e.get("applied")))]
    if errata:
        lines += ["", "Errata (each keeps the upstream anchor as printed, with its file lines, and the corrected "
                      "anchor; an uncertain anchor stays `uncertain_alignment`):", ""]
        lines.extend(md_table(["Id", "Tradition · source", "Upstream anchor (as printed)", "Corrected anchor",
                               "Applied", "Verified by", "Reviewed by", "Review sources", "Uncertainty"],
                              [[e.get("id"), "%s %s" % (e.get("tradition"), e.get("source")),
                                _upstream_anchor_text(e.get("upstream_anchor")),
                                e.get("corrected_anchor") or e.get("standard") or "",
                                "yes (%s row%s)" % (e.get("rows"), "" if e.get("rows") == 1 else "s")
                                if e.get("applied") else "no",
                                e.get("verified_by") or "", e.get("reviewed_by") or "not reviewed",
                                ", ".join(str(x) for x in e.get("review_sources") or []) or "",
                                e.get("uncertainty") or "—"] for e in errata]))
    return "\n".join(lines).rstrip("\n") + "\n"


def _upstream_anchor_text(a: Any) -> str:
    """``tvtms.Erratum.to_dict()['upstream_anchor']`` in words: the standard anchor as printed and where."""
    if not isinstance(a, Mapping):
        return str(a or "")
    where = []
    if a.get("file"):
        where.append("%s%s" % (a["file"], " @ %s" % a["commit"] if a.get("commit") else ""))
    if a.get("expanded_line") is not None:
        where.append("expanded line %s" % a["expanded_line"])
    if a.get("condensed_lines"):
        where.append("condensed lines %s" % a["condensed_lines"])
    return "%s (%s)" % (a.get("standard"), "; ".join(where)) if where else str(a.get("standard") or "")


def write_versions_summary(writer: ReportWriter, registry: Any,
                           inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    payload = writer.scrub(versions_payload(registry, open_only=writer.open_only, inputs=inputs))
    writer.write_json(VERSIONS_JSON, payload, "versions_summary_json")
    writer.write_text(VERSIONS_MD, versions_markdown(payload, writer.open_only), "versions_summary_md")
    return payload["stats"]


def write_version_records(writer: ReportWriter, registry: Any) -> List[str]:
    """The version records (with text) under ``versions/records/`` (``versions import``), written by
    ``versions.registry.write_records``: one plain JSON per record, ``versions-index.json`` and the export
    marker, with the registry's isolation rules (``check_export_target``: an open export refuses a folder
    holding local-only records, a local-only export refuses an open one; stale records are removed only
    when unchanged).  Open mode writes open records only.  ``versions.registry.ExportIsolationError`` (a
    ``ValueError``) propagates; nothing is written then.  Returns the relative paths written."""
    from .versions import registry as R
    target = writer.path(VERSION_RECORDS_DIR)
    if not is_within(target, writer.out):
        raise OutputRefused("%s leaves the output folder" % VERSION_RECORDS_DIR)
    writer._ensure_begun()
    paths = R.write_records(registry.records(open_only=False), target, open_only=writer.open_only,
                            include_text=True)
    saved, writer.scope = writer.scope, "versions-records"
    try:
        for p in paths:
            writer.register_external(p, "version_records_export")
    finally:
        writer.scope = saved
    return sorted(Path(p).resolve().relative_to(writer.out).as_posix() for p in paths)


# ---------------------------------------------------------------------------------------------------
# Bridge / lemmatizer
# ---------------------------------------------------------------------------------------------------

BRIDGE_JSON = "bridge/trilingual-bridge.json.gz"
BRIDGE_SUMMARY_JSON = "bridge/bridge-summary.json"
BRIDGE_MD = "bridge/BRIDGE-SUMMARY.md"


def bridge_payload(bridge: Any, lemmatizer: Any = None) -> Dict[str, Any]:
    stats = strip_volatile(dict(bridge.stats or {}))
    out = {"schema": SCHEMA_BRIDGE, "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
           "label": "statistical lemma bridge (co-occurrence over Saints anchors; informational, never a vote)",
           "bridge": {"params": dict(sorted((bridge.params or {}).items())), "source": bridge.source, "stats": stats,
                      "links": {name: len(bridge.links[name]) for name in sorted(bridge.links)},
                      "linked": {name: sum(1 for l in bridge.links[name] if l.linked) for name in sorted(bridge.links)}}}
    if lemmatizer is not None:
        out["lemmatizer"] = {"params": dict(sorted((lemmatizer.params or {}).items())),
                             "fingerprint": lemmatizer.fingerprint, "stats": strip_volatile(lemmatizer.stats)}
    return out


def bridge_markdown(payload: Mapping[str, Any]) -> str:
    b = payload["bridge"]
    lines = ["# Lemma bridge (statistical) — summary", "",
             "> **Statistical, informational, never a vote.** Links are learned from co-occurrence of Concordance-pack "
             "lemmas over Saints.Bible verses (G² and Dice; competitive linking).", "", _generator_line(), ""]
    rows = []
    for name in sorted(b.get("links") or {}):
        st = (b.get("stats") or {}).get(name) or {}
        rows.append([name, st.get("units"), b["links"][name], b["linked"].get(name)])
    lines.extend(md_table(["Pair", "Units (verses)", "Kept links", "1:1 linked"], rows))
    lines += ["", "Parameters: " + ", ".join("%s=%s" % (k, v) for k, v in (b.get("params") or {}).items()),
              "", "Pack manifest sha256: `%s`" % ((b.get("source") or {}).get("pack_manifest_sha256"))]
    lem = payload.get("lemmatizer")
    if lem:
        lines += ["", "## Lemmatizer (statistical)", ""]
        lines.extend(md_table(["Language", "Training verses", "Forms (by level)", "Resolved forms (by level)"],
                              [[l, v.get("training_verses"), v.get("forms"), v.get("resolved_forms")]
                               for l, v in (lem.get("stats") or {}).items()]))
        lines += ["", "Parameters: " + ", ".join("%s=%s" % (k, v) for k, v in (lem.get("params") or {}).items())]
    return "\n".join(lines).rstrip("\n") + "\n"


def write_bridge(writer: ReportWriter, bridge: Any, lemmatizer: Any = None, include_links: bool = True) -> Dict[str, Any]:
    if writer.open_only:
        for name, rec in (("bridge", getattr(bridge, "source", None)), ("lemmatizer", getattr(lemmatizer, "fingerprint", None))):
            pr = rec.get("pack_rights") if isinstance(rec, Mapping) else None
            used = [l for l, v in (pr or {}).items() if isinstance(v, Mapping) and v.get("distribution") != DISTRIBUTION_OPEN
                    and v.get("used", True)]
            if used:
                raise OutputRefused("open output: the %s was built from local-only pack stream(s) %s" % (name, ", ".join(used)))
    payload = bridge_payload(bridge, lemmatizer)
    writer.write_json(BRIDGE_SUMMARY_JSON, payload, "bridge_summary_json")
    writer.write_text(BRIDGE_MD, bridge_markdown(payload), "bridge_summary_md")
    if include_links:
        full = strip_volatile(bridge.to_dict())
        saved, writer.scope = writer.scope, "bridge-links"
        try:
            writer.write_json(BRIDGE_JSON, full, "bridge_json_gz", gz=True, compact=True)
        finally:
            writer.scope = saved
    return {"links": payload["bridge"]["links"], "linked": payload["bridge"]["linked"],
            "units": {k: (v or {}).get("units") for k, v in (payload["bridge"]["stats"] or {}).items()},
            "params": payload["bridge"]["params"],
            "lemmatizer": None if lemmatizer is None else payload["lemmatizer"]["stats"]}


# ---------------------------------------------------------------------------------------------------
# Witness manifest
# ---------------------------------------------------------------------------------------------------

WITNESS_JSON = "witnesses/witness-manifest.json"
WITNESS_MD = "witnesses/WITNESS-MANIFEST.md"


def witness_markdown(wm: Mapping[str, Any], open_only: bool = True) -> str:
    lines = ["# Witness manifest", "",
             "> Only `voting` witnesses vote in the critical texts. `apparatus-only`, `versional` and `keyed` "
             "witnesses are displayed and recorded, never voting."]
    lines += _banner(open_only) + ["", "Scope: %s · %s" % (wm.get("scope"), _generator_line()), ""]
    lines.extend(md_table(["Role", "Witnesses"], [[k, v] for k, v in (wm.get("witnesses_by_role") or {}).items()]))
    lines.append("")
    lines.extend(md_table(["Language", "Chapter files read", "Books"],
                          [[LANG_NAMES[l], (wm.get("chapters_read") or {}).get(l, 0), (wm.get("books_read") or {}).get(l, 0)]
                           for l in LANGS]))
    lines.append("")
    rows = []
    for w in wm.get("witnesses") or []:
        rows.append([w.get("role"), w.get("language"), w.get("siglum"), w.get("title"), w.get("licence"),
                     w.get("tier") if w.get("tier") is not None else "", w.get("distribution"), w.get("chapters"),
                     w.get("books"), w.get("verses_with_reading"), w.get("verses_as_apparatus_witness"),
                     w.get("apparatus_readings")])
    lines.extend(md_table(["Role", "Language", "Siglum / id", "Title", "Licence", "Tier", "Distribution",
                           "Chapters", "Books", "Verses with a reading", "Verses as apparatus witness",
                           "Apparatus readings"], rows))
    return "\n".join(lines).rstrip("\n") + "\n"


def write_witness_manifest(writer: ReportWriter, wm: Mapping[str, Any]) -> Dict[str, Any]:
    if writer.open_only and not wm.get("open_only", True):
        raise OutputRefused("a witness manifest built with open_only=False cannot go to open-licence output")
    writer.write_json(WITNESS_JSON, wm, "witness_manifest_json")
    writer.write_text(WITNESS_MD, witness_markdown(wm, writer.open_only), "witness_manifest_md")
    return {"witnesses_by_role": wm.get("witnesses_by_role"), "chapters_read": wm.get("chapters_read"),
            "books_read": wm.get("books_read"), "witnesses": len(wm.get("witnesses") or []), "scope": wm.get("scope")}


# ---------------------------------------------------------------------------------------------------
# Sections and the summary
# ---------------------------------------------------------------------------------------------------

def section_rel(name: str) -> str:
    return "%s/%s.json" % (SECTIONS_DIR, name)


def compare_section_name(slug: str) -> str:
    b = book_meta(slug)
    return "compare-%02d-%s" % (b.order, _scope_key(slug))


def compare_chapter_section_name(slug: str, chapter: int) -> str:
    return "%s-c%03d" % (compare_section_name(slug), int(chapter))


def english_section_name(slug: str) -> str:
    b = book_info(slug)
    return "english-%02d-%s" % (b.order, b.slug)


#: Fields of an input record kept in a section file (the full record, with the version records each input
#: produced, is in ``manifest.json``).
SECTION_INPUT_KEYS = ("name", "kind", "path", "status", "sha256", "files", "bytes", "scope", "format",
                      "git_blob_sha1", "pinned_commit", "source_commit", "licence", "distribution")


def compact_input(x: Mapping[str, Any]) -> Dict[str, Any]:
    return {k: x[k] for k in SECTION_INPUT_KEYS if x.get(k) is not None}


def write_section(writer: ReportWriter, name: str, data: Mapping[str, Any], *,
                  inputs: Sequence[Mapping[str, Any]] = (), parameters: Optional[Mapping[str, Any]] = None) -> Path:
    payload = {"schema": SCHEMA_SECTION, "section": name, "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
               "open_only": writer.open_only, "inputs": [compact_input(x) for x in inputs],
               "parameters": dict(parameters or {}), "data": dict(data)}
    return writer.write_json(section_rel(name), payload, "summary_section_json")


def load_sections(out: Union[str, Path], open_only: bool = True) -> Dict[str, Dict[str, Any]]:
    """Every section file of an output folder.  In open mode a section written by a local-only run is
    refused (``OutputRefused``): open and local results are never mixed in one summary."""
    d = Path(out) / SECTIONS_DIR
    out_: Dict[str, Dict[str, Any]] = {}
    if not d.is_dir():
        return out_
    for p in sorted(d.glob("*.json")):
        try:
            payload = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if payload.get("schema") != SCHEMA_SECTION:
            continue
        if open_only and not payload.get("open_only", True):
            raise OutputRefused("%s was written by a local-only run; refusing to mix it into an open summary" % p)
        out_[payload.get("section") or p.stem] = payload
    return out_


def _merge_counts(dst: Dict[str, Any], src: Mapping[str, Any]) -> None:
    for k, v in src.items():
        if isinstance(v, Mapping):
            _merge_counts(dst.setdefault(k, {}), v)
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            dst[k] = round(dst.get(k, 0) + v, 6) if isinstance(v, float) else dst.get(k, 0) + v


def _hist_quantiles(hist: Mapping[str, int], qs: Sequence[float]) -> Dict[str, Optional[float]]:
    items = sorted((float(k), int(v)) for k, v in hist.items())
    n = sum(v for _k, v in items)
    out: Dict[str, Optional[float]] = {}
    for q in qs:
        if not n:
            out[str(q)] = None
            continue
        target = max(0, min(n - 1, int(round(q / 100.0 * (n - 1)))))
        acc = 0
        val = None
        for k, v in items:
            acc += v
            if acc > target:
                val = k
                break
        out[str(q)] = val
    return out


COMPARE_COUNT_KEYS = ("source_only_rows", "status_counts", "reason_counts", "pair_status", "pair_undetermined",
                      "coverage", "signals", "pack_filing", "latin_follows", "latin_follows_undetermined_causes",
                      "numbers", "apparatus", "keyed_status", "versions", "version_records")


def aggregate_compare(sections: Mapping[str, Mapping[str, Any]]) -> Dict[str, Any]:
    """Counts of every compare section.  A book is counted once: from its whole-book section when there is
    one (its chapter sections are then ignored), else from its chapter sections (``partial`` lists those
    books with the chapters compared)."""
    whole: Dict[str, Mapping[str, Any]] = {}
    parts: Dict[str, List[Mapping[str, Any]]] = {}
    for name, s in sorted(sections.items()):
        if not name.startswith("compare-"):
            continue
        d = s.get("data") or {}
        slug = str(d.get("book"))
        if d.get("whole_book", True) and not re.search(r"-c\d{3}$", name):
            whole[slug] = d
        else:
            parts.setdefault(slug, []).append(d)
    agg: Dict[str, Any] = {"books": [], "partial": {}, "chapters": 0, "saints_verses": 0}
    counts: Dict[str, Any] = {}
    order = sorted(set(whole) | set(parts), key=lambda x: (book_info(x).order if x in _known_slugs() else 999, x))
    for slug in order:
        datas = [whole[slug]] if slug in whole else parts.get(slug, [])
        agg["books"].append(slug)
        if slug not in whole:
            agg["partial"][slug] = sorted(int(c) for d in datas for c in (d.get("chapters_written") or []))
        for d in datas:
            agg["chapters"] += int(d.get("chapters") or 0)
            agg["saints_verses"] += int(d.get("saints_verses") or 0)
            _merge_counts(counts, {k: d.get(k) or {} for k in COMPARE_COUNT_KEYS})
            counts["keyed_entries"] = counts.get("keyed_entries", 0) + int(d.get("keyed_entries") or 0)
    agg.update(counts)
    return agg


def _known_slugs() -> set:
    from .refs import books as _books
    return {b.slug for b in _books()}


def _inputs_table(sections: Mapping[str, Mapping[str, Any]]) -> List[List[Any]]:
    seen: Dict[Tuple[str, Optional[str]], Dict[str, Any]] = {}
    for name, s in sorted(sections.items()):
        group = name.split("-", 1)[0]
        for x in s.get("inputs") or []:
            key = (x.get("name"), x.get("sha256"))
            rec = seen.get(key)
            if rec is None:
                rec = dict(x)
                rec["_sections"] = set()
                seen[key] = rec
            rec["_sections"].add(group)
    rows = []
    for (name, sha), x in sorted(seen.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        extra = []
        for k in ("files", "bytes", "commit", "pinned_commit", "source_commit", "git_blob_sha1", "scope", "status"):
            if x.get(k) not in (None, ""):
                extra.append("%s %s" % (k, x[k]))
        rows.append([name, "`%s`" % x.get("path") if x.get("path") else "", "`%s`" % sha if sha else "",
                     "; ".join(extra), "%s · %s" % (x.get("licence"), x.get("distribution")),
                     ", ".join(sorted(x["_sections"]))])
    return rows


def summary_markdown(sections: Mapping[str, Mapping[str, Any]], open_only: bool = True,
                     outputs: Optional[Mapping[str, Mapping[str, int]]] = None) -> str:
    """TRILINGUAL-SUMMARY.md from the section files (measured counts only; every number says its inputs)."""
    lines = ["# Saints trilingual comparison — summary", ""]
    lines += _legend() + _banner(open_only) + [""]
    lines.append("%s Every count below was measured by this generator on the inputs listed under *Inputs* "
                 "(hashes); the run's command, times and checkout state are in `manifest.json`." % _generator_line())
    lines.append("")
    comp = aggregate_compare(sections)
    if comp["books"]:
        lines += ["## Comparison (`compare`)", ""]
        names = [b + (" (chapters %s only)" % ", ".join(str(c) for c in comp["partial"][b])
                      if b in (comp.get("partial") or {}) else "")
                 + ("" if b in _known_slugs() else " (outside the Saints.Bible canon: source-only rows)")
                 for b in comp["books"]]
        lines.append("Books: %d (%s) · Saints chapters: %d · Saints verses: %d · source-only rows: %s" % (
            len(comp["books"]), ", ".join(names), comp["chapters"], comp["saints_verses"],
            ", ".join("%s %d" % (LANG_NAMES.get(k, k), v) for k, v in (comp.get("source_only_rows") or {}).items())
            or "0"))
        lines.append("")
        lines += ["### Status per language (Saints verses)", ""]
        sc = comp.get("status_counts") or {}
        lines.extend(md_table(["Language"] + list(STATUSES) + ["total"],
                              [[LANG_NAMES[l]] + [(sc.get(l) or {}).get(s, 0) for s in STATUSES]
                               + [sum((sc.get(l) or {}).values())] for l in LANGS]))
        lines.append("")
        lines += ["### Reasons", ""]
        rows = []
        for l in LANGS:
            for s, reasons in ((comp.get("reason_counts") or {}).get(l) or {}).items():
                for r, n in reasons.items():
                    rows.append([LANG_NAMES[l], s, r, n])
        lines.extend(md_table(["Language", "Status", "Reason", "Saints verses"], rows))
        lines.append("")
        lines += ["### Pairs", ""]
        ps = comp.get("pair_status") or {}
        lines.extend(md_table(["Pair"] + list(STATUSES), [[p] + [(ps.get(p) or {}).get(s, 0) for s in STATUSES]
                                                          for p in sorted(ps)]))
        lines.append("")
        pu = comp.get("pair_undetermined") or {}
        if pu:
            lines += ["Findings left `undetermined` (not computed for the stated reason; never read as a difference), "
                      "per pair and finding, in Saints verses:", ""]
            lines.extend(md_table(["Pair", "Finding", "Saints verses"],
                                  [[p, f, n] for p in sorted(pu) for f, n in sorted(pu[p].items())]))
            lines.append("")
        nm = comp.get("numbers") or {}
        if nm:
            lines += ["Numbers (heuristic; verdict per pair and Saints verse; `differ_minor` = the only difference is "
                      "a lone idiomatic one / two, shown apart from `differ`):", ""]
            verdicts = [v for v in ("match", "sum_match", "differ_minor", "differ", "undetermined")
                        if any(v in (nm.get(p) or {}) for p in nm)]
            verdicts += sorted({v for p in nm for v in (nm.get(p) or {})} - set(verdicts))
            lines.extend(md_table(["Pair"] + verdicts, [[p] + [(nm.get(p) or {}).get(v, 0) for v in verdicts]
                                                        for p in sorted(nm)]))
            lines.append("")
        lines += ["### Lexical coverage (statistical)", "",
                  "Coverage of a pair = the smaller of the two directions' share of bridgeable content lemmas whose "
                  "bridge partner is present. *Eligible* verses have at least the stated number of bridgeable lemmas "
                  "on both sides (the population the low-coverage threshold was measured on); quantiles are read "
                  "from a histogram of values rounded to 2 decimals.", ""]
        cov = comp.get("coverage") or {}
        rows = []
        for p in sorted(cov):
            c = cov[p]
            q = _hist_quantiles(c.get("hist") or {}, (5, 25, 50, 75))
            mean = (c.get("eligible_sum") or 0) / c["eligible"] if c.get("eligible") else None
            rows.append([p, c.get("with_value"), c.get("eligible"), _num(round(mean, 4) if mean is not None else None),
                         _num(q["5"]), _num(q["25"]), _num(q["50"]), _num(q["75"])])
        lines.extend(md_table(["Pair", "Verses with a value", "Eligible", "Mean (eligible)", "p5", "p25", "p50", "p75"],
                              rows))
        lines.append("")
        lines += ["### Signals (heuristic)", ""]
        sig = comp.get("signals") or {}
        lines.extend(md_table(["Pair", "Signal", "Saints verses"],
                              [[p, s, n] for p in sorted(sig) for s, n in sorted(sig[p].items())]))
        lines.append("")
        lines += ["### Pack filing, Latin follows, apparatus, keyed entries, versions", ""]
        pf = comp.get("pack_filing") or {}
        lines.extend(md_table(["Language", "Pack filing", "Saints verses"],
                              [[LANG_NAMES.get(l, l), k, v] for l in LANGS for k, v in (pf.get(l) or {}).items()]))
        lines.append("")
        lf = comp.get("latin_follows") or {}
        lines.append("Latin follows (heuristic; verdict per Saints verse): " +
                     (" · ".join("%s %d" % (k, v) for k, v in sorted(lf.items())) or "none"))
        lfc = comp.get("latin_follows_undetermined_causes") or {}
        if lfc:
            lines.append("Latin follows `undetermined`, by language stream and cause (a verse may have several): " +
                         " · ".join("%s %d" % (k, v) for k, v in sorted(lfc.items())))
        app = dict(comp.get("apparatus") or {})
        rel = app.pop("lexical_relation", {}) or {}
        lines.append("Greek apparatus units shown (Old Testament; informational, never a vote): " +
                     (" · ".join("%s %d" % (k, v) for k, v in sorted(app.items())) or "none"))
        if rel:
            lines.append("Apparatus units by lexical relation of their readings (`same` = every resolved lemma set "
                         "equal and nothing unresolved; `different` = two resolved sets differ; `undetermined` = "
                         "sets equal so far but unresolved words): " +
                         " · ".join("%s %d" % (k, int(rel.get(k, 0))) for k in LEXICAL_RELATIONS))
        ks = comp.get("keyed_status") or {}
        lines.append("Keyed apparatus entries shown: %d%s" % (int(comp.get("keyed_entries") or 0), (
            " (keyed file status per Saints verse: %s)" % " · ".join("%s %d" % (k, v) for k, v in sorted(ks.items())))
            if any(k != "available" for k in ks) else ""))
        vs = comp.get("versions") or {}
        lines.append("Versions (per Saints verse and family; never vote): " +
                     ("; ".join("%s: %s" % (f, ", ".join("%s %d" % (k, v) for k, v in sorted(c.items())))
                                for f, c in sorted(vs.items())) or "none"))
        lines.append("")
    if "quotations" in sections:
        q = sections["quotations"].get("data") or {}
        lines += ["## NT quotations (`quotations`)", ""]
        lines.append("Passages: %s · candidates: %s (in Swete's table: %s) · NT books: %s" % (
            q.get("passages"), q.get("candidates"), q.get("candidates_in_swete"), q.get("nt_books")))
        lines.append("")
        lines.extend(md_table(["Cardinality", "Passages"], [[k, v] for k, v in (q.get("cardinality") or {}).items()]))
        lines.append("")
        lines.extend(md_table(["Candidate sources", "Candidates"],
                              [[k, v] for k, v in (q.get("candidate_sources") or {}).items()]))
        lines.append("")
        lines.append("Swete numbering checks (heuristic): " + " · ".join(
            "%s %d" % (k, v) for k, v in (q.get("swete_numbering_checks") or {}).items()))
        lines.append("")
        if q.get("analysis_bases"):
            lines.append("Analysis bases (cited = Swete's printed span; detected = the n-gram channel's verses; "
                         "numbering_suggestion = heuristic): candidates with each basis %s · primary basis %s · "
                         "alternative analyses %s" % tuple(
                             " · ".join("%s %d" % (k, v) for k, v in (q.get(key) or {}).items()) or "none"
                             for key in ("analysis_bases", "primary_analysis_basis", "alternative_analyses")))
            lines.append("")
    eng = {name: s for name, s in sections.items() if name.startswith("english-")}
    if eng or "english" in sections:
        lines += ["## Saints English check (`english`)", ""]
        info = (sections.get("english") or {}).get("data") or {}
        if info.get("withheld"):
            lines.append("English reports withheld: %s" % info.get("withheld"))
            lines.append("")
        rows = []
        totals: Dict[str, int] = {}
        for name in sorted(eng):
            d = eng[name].get("data") or {}
            fk = d.get("findings_by_kind") or {}
            for k, v in fk.items():
                totals[k] = totals.get(k, 0) + int(v)
            rows.append([d.get("book"), d.get("english_units"), d.get("saints_verses_with_english"),
                         d.get("saints_verses_checked"), sum(int(v) for v in fk.values()), d.get("rival_flags"),
                         d.get("base_difference") or "", d.get("english_distribution")])
        if rows:
            lines.extend(md_table(["Book", "English units", "Saints verses with English", "Saints verses checked",
                                   "Findings", "Rival-reading flags (heuristic)", "Base", "English distribution"], rows))
            lines.append("")
            lines.extend(md_table(["Finding kind (all books)", "Count"], [[k, totals[k]] for k in sorted(totals)]))
            lines.append("")
    if "versions" in sections:
        v = sections["versions"].get("data") or {}
        lines += ["## Versional witnesses (`versions`)", ""]
        lines.append("Records%s: %s · verses: %s" % (" (open)" if open_only else "", v.get("records"), v.get("verses")))
        lines.append("")
        for k in ("by_classification", "by_licence", "by_distribution"):
            if v.get(k):
                lines.append("%s: %s" % (k.replace("_", " "), " · ".join("%s %d" % (a, b) for a, b in v[k].items())))
        lines.append("")
    if "bridge" in sections:
        b = sections["bridge"].get("data") or {}
        lines += ["## Lemma bridge and lemmatizer (statistical; `bridge build`)", ""]
        lines.extend(md_table(["Pair", "Units", "Kept links", "1:1 linked"],
                              [[p, (b.get("units") or {}).get(p), n, (b.get("linked") or {}).get(p)]
                               for p, n in (b.get("links") or {}).items()]))
        lines.append("")
    if "witnesses" in sections:
        w = sections["witnesses"].get("data") or {}
        lines += ["## Witness manifest (`manifest`)", ""]
        lines.append("Scope: %s · witnesses: %s · by role: %s" % (w.get("scope"), w.get("witnesses"), " · ".join(
            "%s %d" % (k, v) for k, v in (w.get("witnesses_by_role") or {}).items())))
        lines.append("")
    lines += ["## Thresholds and parameters used", ""]
    shown = set()
    for name, s in sorted(sections.items()):
        prm = s.get("parameters") or {}
        if not prm:
            continue
        key = json.dumps(prm, sort_keys=True, ensure_ascii=False)
        if key in shown:
            continue
        shown.add(key)
        groups = sorted({n.split("-", 1)[0] for n, x in sections.items()
                         if json.dumps(x.get("parameters") or {}, sort_keys=True, ensure_ascii=False) == key})
        lines.append("- %s: `%s`" % (", ".join(groups), json.dumps(prm, ensure_ascii=False, sort_keys=True)))
    lines.append("")
    lines += ["## Inputs", "", "Rolled-up sha256 = sha256 of the sorted lines `<relative path>\\t<sha256>\\t<bytes>`.", ""]
    lines.extend(md_table(["Input", "Path", "sha256", "Details", "Licence · distribution", "Used by"],
                          _inputs_table(sections)))
    lines.append("")
    if outputs:
        lines += ["## Output files of this folder (written by the runs recorded here)", ""]
        lines.extend(md_table(["Kind", "Files", "Bytes"], [[k, v["files"], v["bytes"]] for k, v in outputs.items()]))
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def output_sizes(out: Union[str, Path]) -> Dict[str, Dict[str, int]]:
    """Files and bytes per kind of everything in an output folder (except the summary and the manifest),
    by file-name pattern; deterministic when the files are."""
    root = Path(out)
    kinds: Dict[str, Dict[str, int]] = {}

    def kind_of(rel: str) -> Optional[str]:
        if rel in (SUMMARY_NAME, MANIFEST_NAME, LOCAL_MARKER, RUN_MARKER):
            return None
        if rel.startswith(SECTIONS_DIR + "/"):
            return "summary sections (json)"
        if rel.startswith("quotations/"):
            return "quotations (%s)" % ("json.gz" if rel.endswith(".gz") else "md")
        if rel.startswith("english/"):
            return "english (%s)" % ("json.gz" if rel.endswith(".gz") else "md")
        if rel.startswith("versions/records/"):
            return "version records (json)"
        if rel.startswith("versions/"):
            return "versions summary"
        if rel.startswith("bridge/"):
            return "bridge (%s)" % ("json.gz" if rel.endswith(".gz") else "summary")
        if rel.startswith("witnesses/"):
            return "witness manifest"
        if re.search(r"_\d+_Trilingual\.json\.gz$", rel):
            return "compare chapter json.gz"
        if rel.endswith("_Trilingual.json.gz"):
            return "compare book json.gz"
        if rel.endswith("_Trilingual.md"):
            return "compare chapter md"
        return "other"

    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        k = kind_of(rel)
        if k is None:
            continue
        d = kinds.setdefault(k, {"files": 0, "bytes": 0})
        d["files"] += 1
        d["bytes"] += p.stat().st_size
    return dict(sorted(kinds.items()))


def write_summary(writer: ReportWriter) -> Path:
    """(Re)build ``TRILINGUAL-SUMMARY.md`` from every section file of the output folder (call after
    ``ReportWriter.remove_stale``, so removed sections are not counted)."""
    sections = load_sections(writer.out, writer.open_only)
    saved, writer.scope = writer.scope, SCOPE_RUN
    try:
        text = summary_markdown(sections, writer.open_only, output_sizes(writer.out))
        return writer.write_text(SUMMARY_NAME, text, "summary_md")
    finally:
        writer.scope = saved


def write_manifest(writer: ReportWriter, manifest: Mapping[str, Any]) -> Path:
    """``manifest.json`` (the only output with timestamps); not listed in its own ``outputs``.  Labelled
    paths become their labels and any other absolute path ``<path>/<name>``
    (``versions.registry.scrub_paths``): the manifest carries portable provenance only.  Both run on every
    string (keys too) before serialising, so a JSON escape (``\\n``, ``\\"``) is never read as part of a
    path; the JSON text then gets ``writer.scrub_text`` (JSON-escape aware) once more."""
    from .versions.registry import scrub_paths

    def clean(v: Any) -> Any:
        if isinstance(v, str):
            return scrub_paths(writer.scrub_text(v))
        if isinstance(v, Mapping):
            return {(clean(k) if isinstance(k, str) else k): clean(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [clean(x) for x in v]
        return v

    writer._ensure_begun()
    text = writer.scrub_text(dumps_json(clean(dict(manifest))).decode("utf-8"), json_text=True)
    json.loads(text)                      # still JSON
    p = writer.path(MANIFEST_NAME)
    if p.exists() and MANIFEST_NAME not in writer.previous:
        raise OutputRefused("refusing to overwrite %s in %s: no run marker of this folder lists it"
                            % (MANIFEST_NAME, writer.out))
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(text.encode("utf-8"))
    return p


__all__ = [
    "SCHEMA_BOOK", "SCHEMA_CHAPTER", "SCHEMA_QUOTATIONS", "SCHEMA_SECTION", "SCHEMA_VERSIONS", "SCHEMA_BRIDGE", "SUMMARY_NAME",
    "MANIFEST_NAME", "LOCAL_MARKER", "SECTIONS_DIR", "OutputRefused", "protected_dirs", "check_output_dir",
    "dumps_json", "gzip_bytes", "strip_volatile", "ReportWriter", "md_cell", "md_table", "book_dir",
    "chapter_md_rel", "book_json_rel", "english_rel", "verse_markdown", "source_only_markdown",
    "chapter_markdown", "compare_stats", "book_payload", "write_compare_book", "QUOTATIONS_JSON",
    "QUOTATIONS_MD", "quotations_stats", "quotations_markdown", "quotations_payload", "write_quotations",
    "english_stats", "english_markdown", "write_english_book", "VERSIONS_JSON", "VERSIONS_MD",
    "versions_payload", "versions_markdown", "write_versions_summary", "write_version_records", "BRIDGE_JSON",
    "BRIDGE_SUMMARY_JSON", "BRIDGE_MD", "bridge_payload", "bridge_markdown", "write_bridge", "WITNESS_JSON",
    "WITNESS_MD", "witness_markdown", "write_witness_manifest", "section_rel", "compare_section_name",
    "english_section_name", "SECTION_INPUT_KEYS", "compact_input", "write_section", "load_sections", "aggregate_compare", "summary_markdown",
    "output_sizes", "write_summary", "write_manifest",
    "RUN_MARKER", "RUN_MARKER_SCHEMA", "SCOPE_RUN", "VERSION_RECORDS_DIR", "is_product_rel", "product_files",
    "read_run_marker", "scope_matches", "chapter_json_rel", "compare_scope", "compare_claims", "chapter_payload",
    "compare_chapter_section_name", "COMPARE_COUNT_KEYS", "LEXICAL_RELATIONS", "unit_lexical_relation",
    "NUMBER_VERDICT_TEXT",
]
