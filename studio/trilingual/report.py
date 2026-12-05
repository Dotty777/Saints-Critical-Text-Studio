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
``LOCAL-ONLY-OUTPUT.txt`` and a banner in every Markdown file, and an open run refuses to write into a
folder that carries the marker (no mixing).

Layout of an output folder::

    <out>/TRILINGUAL-SUMMARY.md                       measured counts of every section present
    <out>/manifest.json                               reproducibility manifest of the last run (manifest.py)
    <out>/summary/<section>.json                      per-section counts the summary is built from
    <out>/<division>/<NN_Book>/<NN_Book>_<CC>_Trilingual.md     one per Saints chapter (``compare``)
    <out>/<division>/<NN_Book>/<NN_Book>_Trilingual.json.gz     one per book (``compare``)
    <out>/quotations/NT-OT-Quotations.json.gz / .md   quotation index (``quotations``)
    <out>/english/<division>/<NN_Book>/<NN_Book>_English_Check.md / .json.gz   (``english``)
    <out>/versions/VERSIONS-SUMMARY.md / versions-summary.json  (``versions``); records/ (``versions import``)
    <out>/bridge/BRIDGE-SUMMARY.md / bridge-summary.json / trilingual-bridge.json.gz  (``bridge build``)
    <out>/witnesses/WITNESS-MANIFEST.md / witness-manifest.json  (``manifest``)

Division / ``NN_Book`` / chapter padding follow the chapter exports (``studio.exporter``:
``<division>/<folder_name>/<folder_name>_<CC:02d>_...``).

Determinism.  JSON is written with a fixed key order (the producers' insertion order), ``ensure_ascii=False``
and ``\\n`` line ends; gzip with ``mtime=0`` and no file name; timings (``seconds`` fields) are removed and
kept for the manifest only.  Two runs on the same inputs give byte-identical files apart from
``manifest.json``.  Absolute input paths inside payloads (English sources, version records) are replaced by
labels such as ``<english-dir>/Joel.txt`` (``ReportWriter.add_label``).
"""

from __future__ import annotations

import gzip
import io
import json
import os
from collections import Counter
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from .. import catalog
from .exports import DISTRIBUTION_LOCAL, DISTRIBUTION_OPEN, EXPORT_DIRS
from .manifest import GENERATOR, GENERATOR_VERSION, display_path, is_within, repo_root, sha256_bytes
from .refs import LANGS, SOURCE_NUMBERING, STATUSES, book as book_info, cv

SCHEMA_BOOK = "saints-trilingual-book/v1"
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
# The writer
# ---------------------------------------------------------------------------------------------------

class ReportWriter:
    """Writes files under one checked output folder and remembers what it wrote (for the manifest)."""

    def __init__(self, out: Union[str, Path], open_only: bool = True, *, exports_root: Any = None,
                 pack_dir: Any = None, inputs: Iterable[Any] = ()) -> None:
        self.open_only = bool(open_only)
        self.out = check_output_dir(out, open_only=self.open_only, exports_root=exports_root,
                                    pack_dir=pack_dir, inputs=inputs)
        self.written: Dict[str, Dict[str, Any]] = {}
        self._labels: List[Tuple[str, str]] = []

    # -- paths ------------------------------------------------------------------------------------
    @property
    def distribution(self) -> str:
        return DISTRIBUTION_OPEN if self.open_only else DISTRIBUTION_LOCAL

    def path(self, rel: str) -> Path:
        p = (self.out / rel).resolve()
        if not is_within(p, self.out):
            raise OutputRefused("%r leaves the output folder" % rel)
        return p

    def add_label(self, path: Any, label: str) -> None:
        """Replace the absolute ``path`` by ``<label>`` inside written payloads."""
        if path is None or str(path) == "":
            return
        p = Path(path)
        for s in {str(p), str(p.resolve())}:
            if len(s) > 1:
                self._labels.append((s, "<%s>" % label))
        self._labels.sort(key=lambda x: -len(x[0]))

    def scrub(self, obj: Any) -> Any:
        if not self._labels:
            return obj
        if isinstance(obj, str):
            for prefix, label in self._labels:
                if prefix in obj:
                    obj = obj.replace(prefix, label)
            return obj.replace("\\", "/") if obj.startswith("<") and "\\" in obj else obj
        if isinstance(obj, dict):
            return {k: self.scrub(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.scrub(x) for x in obj]
        return obj

    # -- writing ----------------------------------------------------------------------------------
    def mark_local_only(self) -> None:
        if self.open_only:
            return
        p = self.out / LOCAL_MARKER
        if not p.exists():
            self.out.mkdir(parents=True, exist_ok=True)
            p.write_bytes(("LOCAL-ONLY OUTPUT\n\nThis folder was written with --include-local-only: it may hold "
                           "text, sigla or counts from local-only sources (Tier 5, NonCommercial, NoDerivatives, "
                           "unknown licence, the Saints English without a stated licence).  Never commit or "
                           "publish it.  An open-licence run refuses to write into this folder.\n").encode("utf-8"))

    def write_bytes(self, rel: str, data: bytes, kind: str) -> Path:
        p = self.path(rel)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        self.written[Path(rel).as_posix()] = {"path": Path(rel).as_posix(), "kind": kind, "bytes": len(data),
                                              "sha256": sha256_bytes(data)}
        return p

    def write_text(self, rel: str, text: str, kind: str) -> Path:
        if not text.endswith("\n"):
            text += "\n"
        return self.write_bytes(rel, text.encode("utf-8"), kind)

    def write_json(self, rel: str, obj: Any, kind: str, gz: bool = False, compact: bool = False) -> Path:
        data = dumps_json(obj, compact=compact)
        return self.write_bytes(rel, gzip_bytes(data) if gz else data, kind)

    def outputs(self) -> List[Dict[str, Any]]:
        return [self.written[k] for k in sorted(self.written)]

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

def book_dir(slug: str) -> str:
    b = book_info(slug)
    return "%s/%s" % (b.division, b.folder_name)


def chapter_md_rel(slug: str, chapter: int) -> str:
    b = book_info(slug)
    return "%s/%s_%02d_Trilingual.md" % (book_dir(slug), b.folder_name, int(chapter))


def book_json_rel(slug: str) -> str:
    b = book_info(slug)
    return "%s/%s_Trilingual.json.gz" % (book_dir(slug), b.folder_name)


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
        if u.get("same_lemmas"):
            head += " · same lemmas"
        readings = []
        for r in u.get("readings") or []:
            wit = ", ".join(r.get("witnesses") or []) or "—"
            txt = "*%s* — %s" % (r.get("reading") or "om.", wit)
            if r.get("apparatus_only"):
                txt += " (apparatus-only)"
            if r.get("distinct_lemmas"):
                txt += " [only here: %s; Hebrew support %s, Latin support %s]" % (
                    ", ".join(r["distinct_lemmas"]), _support_text(r.get("distinct_hebrew_support") or {}),
                    _support_text(r.get("distinct_latin_support") or {}))
            readings.append(("lemma " if r.get("role") == "lemma" else "") + txt)
        out.append("  - %s: %s" % (head, " | ".join(readings)))
    return out


def _keyed_lines(entries: Sequence[Mapping[str, Any]]) -> List[str]:
    if not entries:
        return []
    out = ["- **Keyed apparatus** (hand-keyed, visually verified entries; apparatus only, never votes):"]
    for e in entries:
        out.append("  - %s vol. %s part %s (%s) p. %s, %s band: printed `%s` — lemma %s, reading *%s*, sigla %s, "
                   "%s; verified by %s (%s, %s); %s" % (
                       e.get("short_title") or e.get("edition"), e.get("volume"), e.get("part"), e.get("year"),
                       e.get("printed_page"), e.get("apparatus_band"),
                       e.get("printed_line") or e.get("reading_as_printed"), e.get("lemma"),
                       e.get("reading_as_printed"), " ".join(e.get("sigla_as_printed") or []),
                       e.get("classification"), e.get("verified_by"), e.get("verified_how"), e.get("verified_on"),
                       e.get("source_url")))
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
    if absent:
        out.append("- **Versions** (displayed, never vote): " + "; ".join(
            "%s `%s` · %s" % (v.get("family"), v.get("status"), v.get("reason")) for v in absent))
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
        else:
            nums.append("%s %s (%s only %s; %s only %s)" % (name, n["verdict"], a, _plain_list(n.get("only_a") or [])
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
    out.extend(_apparatus_lines(row.get("apparatus") or {}))
    out.extend(_keyed_lines(row.get("keyed_apparatus") or []))
    out.extend(_version_lines(row.get("versions") or []))
    if out[-1] != "":
        out.append("")
    return out


DEFAULT_LENGTH = {"low": 0.6, "high": 1.67}


def source_only_markdown(row: Mapping[str, Any]) -> List[str]:
    lang = row.get("lang")
    name = LANG_NAMES.get(lang, lang)
    ref = _ref_text(row["source_ref"])
    after = row.get("after_saints") or [0, 0]
    where = "before the first verse of the book" if tuple(after) == (0, 0) else "after Saints %s" % _ref_text(after)
    out = ["### Source-only verse: %s %s (%s)" % (name, ref, where), "",
           "%s — this source verse has no Saints.Bible verse%s." % (
               _status(row.get("status"), row.get("reason")),
               (" (extra-site anchor %s)" % _ref_text(row["extra_site_anchor"])) if row.get("extra_site_anchor") else ""),
           ""]
    text = row.get("text") or ""
    if row.get("export_status") != "present":
        text = "[%s: %s]" % (row.get("export_status"), row.get("export_reason"))
    out.extend(md_table(["Language", "Source ref (native)", "Export", "Text"],
                        [[name, ref, row.get("export_status") or "", text]]))
    out.append("")
    return out


def chapter_markdown(ch: Mapping[str, Any], open_only: bool = True) -> str:
    """The Markdown file of one compared Saints chapter (``compare.ChapterComparison.to_dict()``)."""
    slug = ch["book"]
    b = book_info(slug)
    lines = ["# %s %d — Greek · Hebrew · Latin (Saints.Bible numbering)" % (b.title, ch["chapter"]), ""]
    lines += _legend() + _banner(open_only) + [""]
    lines.append("Saints verses: %d · source-only rows: %d · %s" % (
        ch.get("rows_saints", 0), ch.get("rows_source_only", 0), _generator_line()))
    lines.append("")
    counts = ch.get("status_counts") or {}
    lines.extend(md_table(["Language"] + list(STATUSES),
                          [[LANG_NAMES[l]] + [str((counts.get(l) or {}).get(s, 0)) for s in STATUSES] for l in LANGS]))
    lines.append("")
    lines.append("Book data: `%s` (this folder). Inputs, hashes and thresholds: [%s](../../%s)." % (
        book_json_rel(slug).rsplit("/", 1)[-1], SUMMARY_NAME, SUMMARY_NAME))
    lines.append("")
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
                          "signals": {}, "pack_filing": {}, "latin_follows": {}, "apparatus": {},
                          "keyed_entries": 0, "versions": {}, "version_records": {}}
    for ch in book.get("chapters") or []:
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
                _bump(st["latin_follows"], "not_applicable")
            app = r.get("apparatus") or {}
            units = app.get("units") or []
            if units:
                _bump(st["apparatus"], "verses_with_units")
                _bump(st["apparatus"], "units", n=len(units))
                _bump(st["apparatus"], "same_lemmas_units", n=sum(1 for u in units if u.get("same_lemmas")))
                rd = [x for u in units for x in (u.get("readings") or [])]
                _bump(st["apparatus"], "readings", n=len(rd))
                _bump(st["apparatus"], "apparatus_only_readings", n=sum(1 for x in rd if x.get("apparatus_only")))
            st["keyed_entries"] += len(r.get("keyed_apparatus") or [])
            for v in r.get("versions") or []:
                _bump(st["versions"], v.get("family") or "?", v.get("status") or "?")
                if v.get("version_id"):
                    _bump(st["version_records"], v["version_id"], v.get("status") or "?")
    for cov in st["coverage"].values():
        cov["hist"] = dict(sorted(cov["hist"].items()))
    for k in ("status_counts", "pack_filing", "signals", "pair_status"):
        st[k] = {a: dict(sorted(b.items())) for a, b in sorted(st[k].items())}
    st["reason_counts"] = {l: {s: dict(sorted(r.items())) for s, r in sorted(v.items())}
                           for l, v in sorted(st["reason_counts"].items())}
    st["versions"] = {f: dict(sorted(v.items())) for f, v in sorted(st["versions"].items())}
    st["version_records"] = {f: dict(sorted(v.items())) for f, v in sorted(st["version_records"].items())}
    st["latin_follows"] = dict(sorted(st["latin_follows"].items()))
    st["source_only_rows"] = dict(sorted(st["source_only_rows"].items()))
    return st


def book_payload(book: Mapping[str, Any], *, open_only: bool, parameters: Mapping[str, Any],
                 inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    """The per-book JSON: the comparison of every compared chapter plus what it was computed with."""
    b = book_info(book["book"])
    body = strip_volatile({k: v for k, v in book.items() if k not in ("chapters",)})
    return {
        "schema": SCHEMA_BOOK,
        "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
        "label": LABEL_NEVER_VOTE,
        "open_only": bool(open_only),
        "distribution": DISTRIBUTION_OPEN if open_only else DISTRIBUTION_LOCAL,
        "book": b.slug, "title": b.title, "division": b.division, "folder": b.folder_name,
        "numbering": {"rows": "Saints.Bible", "refs": dict(SOURCE_NUMBERING)},
        "statuses": dict(STATUS_HELP),
        "summary": body,
        "parameters": dict(parameters),
        "inputs": [dict(x) for x in inputs],
        "chapters": strip_volatile(book.get("chapters") or []),
    }


def write_compare_book(writer: ReportWriter, book: Mapping[str, Any], *, parameters: Mapping[str, Any],
                       inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    """Write one Markdown file per compared chapter and the book's JSON.gz; return ``compare_stats``."""
    slug = book["book"]
    for ch in book.get("chapters") or []:
        writer.write_text(chapter_md_rel(slug, ch["chapter"]), chapter_markdown(ch, writer.open_only),
                          "compare_chapter_md")
    payload = book_payload(book, open_only=writer.open_only, parameters=parameters, inputs=inputs)
    writer.write_json(book_json_rel(slug), payload, "compare_book_json_gz", gz=True, compact=True)
    mb = int(((parameters.get("thresholds") or {}).get("low_lexical_coverage") or {}).get("min_bridgeable", 3))
    stats = compare_stats(book, mb)
    stats["chapters_written"] = [int(ch["chapter"]) for ch in book.get("chapters") or []]
    return stats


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
    return {"passages": len(records), "candidates": sum(len(r.get("candidates") or []) for r in records),
            "candidates_in_swete": in_swete, "cardinality": dict(sorted(card.items())),
            "candidate_sources": dict(sorted(sources.items())), "nt_books": len(books),
            "passages_by_book": {k: books[k] for k in sorted(books, key=lambda s: book_info(s).order)},
            "formula_kinds": dict(sorted(formulas.items())), "swete_numbering_checks": dict(sorted(checks.items()))}


def _texts_line(items: Sequence[Mapping[str, Any]]) -> str:
    parts = []
    for t in items:
        txt = t.get("text") or ("[%s]" % t.get("status"))
        parts.append("%s %s" % (_ref_text(t["ref"]), txt))
    return " ".join(parts)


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
        sa = a.get("specific_agreements") or {}
        out.append("   - agreement (statistical; never a vote): LXX %s · MT %s%s%s" % (
            _num(a.get("lxx_agreement")), _num(a.get("mt_agreement")),
            ("; LXX-only lemmas: " + _lemma_list(sa.get("lxx_only") or [])) if sa.get("lxx_only") else "",
            ("; MT-only lemmas: " + _lemma_list(sa.get("mt_only") or [])) if sa.get("mt_only") else ""))
        lacking = [x for x in a.get("mt_lemmas") or [] if x.get("category") in ("neither", "lxx_only")]
        if lacking:
            out.append("   - MT lemmas with no Greek partner in the NT passage (statistical): " + _lemma_list(lacking))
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
        "saints_verses_with_english", "saints_verses_with_studio_greek", "groups_compared", "rival_flags")]))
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
VERSIONS_MD = "versions/VERSIONS-SUMMARY.md"


def versions_payload(registry: Any, *, open_only: bool, inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    from .versions import registry as R
    records = [] if registry is None else registry.records_summary(open_only=open_only)
    for r in records:
        r.pop("source_path", None)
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
                      "errata": [{k: e.get(k) for k in ("id", "tradition", "source", "standard_was", "standard",
                                                        "applied", "rows", "reason", "verified_by")}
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
    lines += ["## TVTMS", "", "Routes use the %s TVTMS tables; errata applied: %d." % (
        tv.get("routes_use"), sum(1 for e in tv.get("errata") or [] if isinstance(e, dict) and e.get("applied")))]
    return "\n".join(lines).rstrip("\n") + "\n"


def write_versions_summary(writer: ReportWriter, registry: Any,
                           inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    payload = writer.scrub(versions_payload(registry, open_only=writer.open_only, inputs=inputs))
    writer.write_json(VERSIONS_JSON, payload, "versions_summary_json")
    writer.write_text(VERSIONS_MD, versions_markdown(payload, writer.open_only), "versions_summary_md")
    return payload["stats"]


def write_version_records(writer: ReportWriter, registry: Any) -> List[str]:
    """One JSON.gz per record (with text) under ``versions/records/`` (``versions import``).  Open mode writes
    open records only (``registry.records(open_only=True)``)."""
    import re
    written = []
    used = set()
    for r in registry.records(open_only=writer.open_only):
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", r.id).strip("_") or "record"
        base, n = name, 2
        while name.lower() in used:
            name, n = "%s_%d" % (base, n), n + 1
        used.add(name.lower())
        d = writer.scrub(r.to_dict(include_text=True))
        d.pop("source_path", None)
        rel = "versions/records/%s.json.gz" % name
        writer.write_json(rel, d, "version_record_json_gz", gz=True, compact=True)
        written.append(rel)
    return written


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
    payload = bridge_payload(bridge, lemmatizer)
    writer.write_json(BRIDGE_SUMMARY_JSON, payload, "bridge_summary_json")
    writer.write_text(BRIDGE_MD, bridge_markdown(payload), "bridge_summary_md")
    if include_links:
        full = strip_volatile(bridge.to_dict())
        writer.write_json(BRIDGE_JSON, full, "bridge_json_gz", gz=True, compact=True)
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
    b = book_info(slug)
    return "compare-%02d-%s" % (b.order, b.slug)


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


def aggregate_compare(sections: Mapping[str, Mapping[str, Any]]) -> Dict[str, Any]:
    books = [s for name, s in sorted(sections.items()) if name.startswith("compare-")]
    agg: Dict[str, Any] = {"books": [], "chapters": 0, "saints_verses": 0}
    counts: Dict[str, Any] = {}
    for s in books:
        d = s.get("data") or {}
        agg["books"].append(d.get("book"))
        agg["chapters"] += int(d.get("chapters") or 0)
        agg["saints_verses"] += int(d.get("saints_verses") or 0)
        _merge_counts(counts, {k: d.get(k) or {} for k in ("source_only_rows", "status_counts", "reason_counts",
                                                           "pair_status", "coverage", "signals", "pack_filing",
                                                           "latin_follows", "apparatus", "versions",
                                                           "version_records")})
        counts["keyed_entries"] = counts.get("keyed_entries", 0) + int(d.get("keyed_entries") or 0)
    agg.update(counts)
    return agg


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
        lines.append("Books: %d (%s) · Saints chapters: %d · Saints verses: %d · source-only rows: %s" % (
            len(comp["books"]), ", ".join(comp["books"]), comp["chapters"], comp["saints_verses"],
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
        app = comp.get("apparatus") or {}
        lines.append("Greek apparatus units shown (Old Testament; informational, never a vote): " +
                     (" · ".join("%s %d" % (k, v) for k, v in sorted(app.items())) or "none"))
        lines.append("Keyed apparatus entries shown: %d" % int(comp.get("keyed_entries") or 0))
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
        if rel in (SUMMARY_NAME, MANIFEST_NAME, LOCAL_MARKER):
            return None
        if rel.startswith(SECTIONS_DIR + "/"):
            return "summary sections (json)"
        if rel.startswith("quotations/"):
            return "quotations (%s)" % ("json.gz" if rel.endswith(".gz") else "md")
        if rel.startswith("english/"):
            return "english (%s)" % ("json.gz" if rel.endswith(".gz") else "md")
        if rel.startswith("versions/records/"):
            return "version records (json.gz)"
        if rel.startswith("versions/"):
            return "versions summary"
        if rel.startswith("bridge/"):
            return "bridge (%s)" % ("json.gz" if rel.endswith(".gz") else "summary")
        if rel.startswith("witnesses/"):
            return "witness manifest"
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
    """(Re)build ``TRILINGUAL-SUMMARY.md`` from every section file of the output folder."""
    sections = load_sections(writer.out, writer.open_only)
    text = summary_markdown(sections, writer.open_only, output_sizes(writer.out))
    return writer.write_text(SUMMARY_NAME, writer.scrub(text), "summary_md")


def write_manifest(writer: ReportWriter, manifest: Mapping[str, Any]) -> Path:
    """``manifest.json`` (the only output with timestamps); not listed in its own ``outputs``."""
    p = writer.path(MANIFEST_NAME)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(dumps_json(dict(manifest)))
    return p


__all__ = [
    "SCHEMA_BOOK", "SCHEMA_QUOTATIONS", "SCHEMA_SECTION", "SCHEMA_VERSIONS", "SCHEMA_BRIDGE", "SUMMARY_NAME",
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
]
