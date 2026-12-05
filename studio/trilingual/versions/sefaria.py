"""Import Sefaria version JSON files (one record per file; editions are never merged or voted).

A Sefaria export version file is ``{"title", "language", "versionTitle", "versionSource", "license", ...,
"text": ...}``.  ``text`` is either

* nested lists ``chapter -> verse`` (a verse may itself be a list of paragraphs: Targum Sheni on Esther), or
* a dictionary whose keys are book names (``Targum Jerusalem``: Genesis ... Deuteronomy), the empty key
  (the default node of the file's own book) or named sections such as ``Title`` / ``Introduction``;
  sections are kept in ``record.sections`` and never mixed into verses.

Every file keeps its edition metadata (versionTitle, versionSource, licence, section names, ...).  Sefaria
labels the Aramaic Targums ``language: he``: the declared language is kept as declared and our own
``classification`` says ``arc`` for a Targum (Onkelos, Jonathan, Jerusalem, Sheni, "Aramaic Targum"),
``jrb`` for Saadia's Tafsir (Judeo-Arabic); English translations stay ``en``.

Directories (``load_dir`` / ``load_report``) are read *recursively*: Sefaria exports keep each version in
nested folders (``Onkelos/Torah/Onkelos Genesis/Hebrew/Torat Emet.json``; many files share a name).  Every
``*.json`` is parsed once and recognised by content (``version_file_problem``: an object with
``versionTitle`` and ``text`` plus ``title`` / ``language``); licence manifests, index / schema files,
``books.json`` and other JSON are skipped, each listed with its reason.

Licence manifests: the owner's ``LICENCE_MANIFEST.json`` files are read by ``read_manifest_rows`` (a
``kept`` list and lists of rows left out; rows carrying a kept / excluded status; ``{"files": [...]}`` /
``{"files": {...}}``; a list of rows; ``{file: licence}``), with the path taken from ``PATH_KEYS``
(``relative_path``, ``path``, ``file``, ``filename``, ``dest`` ...) and the licence from ``LICENCE_KEYS``
(``licence``, ``license``, ``licence_label`` ...).  Every manifest in a file's folder and in the folders
above it, up to the evidence stop (``manifest_chain``: the nearest folder holding a ``.trilingual-root``
marker or ``.git``, else the filesystem root), applies to it, whichever entry point is used (a parent
folder, a child folder or the single file: the evidence and provenance are the same).  A manifest's rows
apply relative to its own folder and are matched once over every version file below that folder
(``match_manifest``): normalised relative path (``norm_relpath``: backslashes, NFC, case, './', doubled
slashes), a whole-segment path tail, sha256, and only then a file name or title + versionTitle borne by
exactly one file.  A row that pins a sha256 applies only to the file with that digest: when the file its
path names has another digest the record is ``local_only`` (``manifest_digest_mismatch``; expected and
actual digests in the provenance).  Every record keeps ``edition['provenance']`` (relative path from the
evidence root, the matched row's index, section and raw fields, how it matched, every manifest above the
file).  ``LoadReport.coverage()`` states the intended coverage: with a kept list every kept row (in the
imported folder's scope) must match a loaded record and every record a kept row; without one every version
file found must load.  A file a manifest lists as left out, or that is missing from a kept list, is
``local_only``.

Licence (``registry.decide_rights``): the *most restrictive* of the labels seen wins (``licence_rank``:
NonCommercial / NoDerivatives > unknown > ShareAlike > Attribution > Public Domain / CC0), but only
*evidence* can establish a licence: the file's own ``license``, the licence fields of an applying manifest
row, or an exact known edition identity in the vendored table (``vendored/sefaria_known_licences.json``:
title AND versionTitle AND versionSource equal after ``norm_identity``).  The table's title patterns
(e.g. Sefaria relabelled the Torat Emet Onkelos from Public Domain to CC-BY-NC in Nov 2026; Targum Sheni
and Neofiti are 'unknown'), ambiguous manifest rows and a caller's ``licence`` can only restrict.  No
evidence -> ``unknown`` -> ``local_only`` (``unverified_edition``); a merged / mixed export (versionTitle
'merged' or a ``versions`` list) is always ``local_only`` (``merged_version``).  Every label seen, whether
it is evidence, the winner and the local-only reasons are kept in ``record.licence_decision``.  Each file
is one record (one edition); records are never pooled.  Serialised records carry relative paths only
(``record.source_path`` relative to the evidence root, ``source_label``); the local path is the runtime
attribute ``record.local_path``.

Text: footnotes (``<sup class="footnote-marker">`` + ``<i class="footnote">``) are removed, other tags
dropped with their content kept (Sefaria's ``<small>`` editorial sigla such as ``נ"א`` stay as text),
entities decoded, whitespace collapsed; ``raw`` keeps the stored string.

Numbering: Sefaria's Tanakh numbering is MT except Exod 20 (23 verses), Deut 5 (30) and Num 25-26
(Sefaria 26:1 = MT 25:19 + 26:1); the registry's ``Sefaria-MT`` route undoes those (only when the
chapter has exactly Sefaria's count) and flags any other chapter whose length differs from the Studio MT.
"""

from __future__ import annotations

import hashlib
import html
import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from . import registry as R
from .sword_versification import slug_for_book_name

MANIFEST_NAMES = ("LICENCE_MANIFEST.json", "LICENSE_MANIFEST.json")
KNOWN_LICENCES_PATH = Path(__file__).resolve().parent / "vendored" / "sefaria_known_licences.json"

# ---------------------------------------------------------------------------------------------------
# Text
# ---------------------------------------------------------------------------------------------------

_FOOTNOTE_START = re.compile(
    r"<(sup|i)\b[^>]*\bclass\s*=\s*[\"'][^\"']*\bfootnote(?:-marker)?\b[^\"']*[\"'][^>]*>", re.I)
_TAG_TOKEN = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)\b([^>]*)>")
_BREAK = re.compile(r"<\s*br\s*/?\s*>", re.I)
_TAG = re.compile(r"<[^<>]*>")
_SPACE = re.compile(r"\s+")


def _drop_footnotes(s: str) -> str:
    out: List[str] = []
    pos = 0
    while True:
        m = _FOOTNOTE_START.search(s, pos)
        if not m:
            out.append(s[pos:])
            break
        out.append(s[pos:m.start()])
        tag = m.group(1).lower()
        depth, j = 1, m.end()
        while depth and j < len(s):
            t = _TAG_TOKEN.search(s, j)
            if not t:
                j = len(s)
                break
            if t.group(2).lower() == tag and not t.group(3).rstrip().endswith("/"):
                depth += -1 if t.group(1) else 1
            j = t.end()
        pos = j
        out.append(" ")
    return "".join(out)


def strip_html(raw: str) -> str:
    """Plain text of a Sefaria segment: footnotes removed, tags dropped (content kept), entities decoded."""
    if not raw:
        return ""
    s = _drop_footnotes(raw)
    s = _BREAK.sub(" ", s)
    s = _TAG.sub("", s)
    s = html.unescape(s)
    return _SPACE.sub(" ", s).strip()


def _flatten(x: Any) -> str:
    if x is None:
        return ""
    if isinstance(x, str):
        return x
    if isinstance(x, (int, float)):
        return str(x)
    if isinstance(x, list):
        return " ".join(p for p in (_flatten(e) for e in x) if p)
    if isinstance(x, dict):
        return " ".join(p for p in (_flatten(e) for e in x.values()) if p)
    return ""


# ---------------------------------------------------------------------------------------------------
# Classification and books
# ---------------------------------------------------------------------------------------------------

_TARGUM_RE = re.compile(r"\b(targum|onkelos|jonathan|aramaic)\b", re.I)
_TAFSIR_RE = re.compile(r"\b(tafsir|saadia|rasag)\b", re.I)


def classify(title: str, language: str) -> Tuple[str, str]:
    """``(work, classification)``: work 'targum' | 'tafsir' | ''; classification 'arc' for a Targum in
    the original (declared 'he'/'arc'), 'jrb' for the Tafsir, else the declared language."""
    lang = (language or "").strip().lower() or "und"
    if _TAFSIR_RE.search(title or ""):
        return "tafsir", ("jrb" if lang in ("he", "ar", "jrb", "und") else lang)
    if _TARGUM_RE.search(title or ""):
        return "targum", ("arc" if lang in ("he", "arc", "und") else lang)
    return "", lang


def book_from_title(title: str) -> Optional[str]:
    """Studio slug of the book a Sefaria title is about ('Targum Jonathan on I Samuel' -> '1-samuel');
    None when no Studio book can be identified.  Longest matching suffix wins."""
    words = (title or "").replace("_", " ").split()
    for i in range(len(words)):
        cand = " ".join(words[i:])
        try:
            slug = slug_for_book_name(cand, "english")
        except ValueError:
            continue
        return slug
    return None


def _book_key(name: str) -> Tuple[bool, Optional[str]]:
    """(is a book name, slug) for a dictionary key."""
    try:
        return True, slug_for_book_name(name, "english")
    except ValueError:
        return False, None


# ---------------------------------------------------------------------------------------------------
# Relative paths
# ---------------------------------------------------------------------------------------------------

def norm_relpath(path: Any) -> str:
    """The key a relative path is compared by: Unicode NFC; backslashes -> '/'; empty and '.' segments
    dropped (so a leading './' or '/' and doubled slashes vanish); trailing spaces and dots of each
    segment dropped (Windows drops them when it saves a name); case folded.  ``'.\\\\Onkelos\\\\Taj .json'``
    and ``'onkelos/taj .json'`` give the same key."""
    s = unicodedata.normalize("NFC", str(path)).replace("\\", "/")
    parts = []
    for seg in s.split("/"):
        seg = seg.rstrip(" .") if seg not in (".", "..") else seg
        if seg in ("", "."):
            continue
        parts.append(seg)
    return "/".join(parts).casefold()


def _basename_key(key: str) -> str:
    return key.rsplit("/", 1)[-1]


def _looks_absolute(value: str) -> bool:
    s = str(value).replace("\\", "/")
    return bool(re.match(r"^(?:[A-Za-z]:/|/|~/|//)", s))


# ---------------------------------------------------------------------------------------------------
# Licence manifest
# ---------------------------------------------------------------------------------------------------

#: Field names read as the file path of a manifest row, in order of preference (case-insensitive).
PATH_KEYS = ("relative_path", "rel_path", "relpath", "local_relative_path", "local_path", "path", "file",
             "filename", "file_name", "local_file", "local_name", "dest", "destination", "dest_path", "target",
             "target_path", "saved_as", "saved_to", "output", "output_path", "json", "json_path", "name")
#: Field names read as the licence of a manifest row, in order of preference (case-insensitive); any
#: other field whose name contains 'licen' is read too (all labels go to the most-restrictive rule).
LICENCE_KEYS = ("licence", "license", "licence_label", "license_label", "licence_name", "license_name",
                "licence_id", "license_id", "spdx", "rights", "owner_licence", "owner_license",
                "sefaria_licence", "sefaria_license", "version_licence", "version_license", "file_licence",
                "file_license")
_SHA_KEYS = ("sha256", "sha_256", "sha256sum", "sha", "hash", "checksum", "digest")
_TITLE_KEYS = ("title", "book_title", "index_title")
_VTITLE_KEYS = ("versiontitle", "version_title", "version")
_STATUS_KEYS = ("status", "decision", "action", "result", "state", "kept", "keep", "include", "included",
                "selected")
#: Section names (top-level or under 'files' / 'manifest') holding kept rows / rows the owner left out.
KEPT_SECTIONS = ("kept", "keep", "kept_files", "kept_versions", "included", "include", "selected", "retained")
EXCLUDED_SECTIONS = ("excluded", "exclude", "skipped", "skip", "rejected", "dropped", "removed", "omitted",
                     "discarded", "excluded_files", "skipped_files")
_CONTAINER_KEYS = ("files", "entries", "records", "items", "manifest", "versions", "rows")
_KEPT_WORDS = {"kept", "keep", "included", "include", "selected", "retained", "yes", "true", "ok", "downloaded"}
_EXCLUDED_WORDS = {"excluded", "exclude", "skipped", "skip", "rejected", "dropped", "removed", "omitted",
                   "discarded", "no", "false"}


def _ci_get(d: Mapping[str, Any], key: str) -> Any:
    for k, v in d.items():
        if str(k).lower() == key:
            return v
    return None


def _licence_value(v: Any) -> Optional[str]:
    if isinstance(v, str):
        s = v.strip()
        return s if s and not s.lower().startswith(("http://", "https://")) else None
    if isinstance(v, dict):
        for kk in ("id", "name", "spdx", "label", "licence", "license"):
            x = _ci_get(v, kk)
            if isinstance(x, str) and x.strip():
                return x.strip()
    return None


def _entry_licence(val: Any) -> Optional[str]:
    """The first licence label of a manifest value (a bare string, or a row's preferred licence field)."""
    if isinstance(val, str):
        return val.strip() or None
    labels = _row_licences(val) if isinstance(val, dict) else []
    return labels[0][1] if labels else None


def _row_licences(row: Mapping[str, Any]) -> List[Tuple[str, str]]:
    """``[(field, label)]``: every licence label of a row, preferred fields first."""
    out: List[Tuple[str, str]] = []
    seen_fields = set()
    for key in LICENCE_KEYS:
        for k, v in row.items():
            if str(k).lower() == key and k not in seen_fields:
                lab = _licence_value(v)
                seen_fields.add(k)
                if lab:
                    out.append((str(k), lab))
    for k, v in row.items():
        if k in seen_fields or "licen" not in str(k).lower():
            continue
        lab = _licence_value(v)
        if lab:
            out.append((str(k), lab))
    return out


def _row_paths(row: Mapping[str, Any]) -> List[Tuple[str, str]]:
    """``[(field, value)]``: the row's path-like values, preferred fields first, then any other string
    value ending in '.json' (URLs excluded)."""
    out: List[Tuple[str, str]] = []
    used = set()
    for key in PATH_KEYS:
        for k, v in row.items():
            if str(k).lower() == key and isinstance(v, str) and v.strip() and k not in used:
                if v.strip().lower().startswith(("http://", "https://")):
                    continue
                out.append((str(k), v.strip()))
                used.add(k)
    for k, v in row.items():
        if k in used or not isinstance(v, str):
            continue
        s = v.strip()
        if s.lower().endswith(".json") and not s.lower().startswith(("http://", "https://")):
            out.append((str(k), s))
    return out


def _entry_name(val: Any) -> Optional[str]:
    if isinstance(val, dict):
        paths = _row_paths(val)
        return paths[0][1] if paths else None
    return None


def _first_str(row: Mapping[str, Any], keys: Sequence[str]) -> Optional[str]:
    for key in keys:
        v = _ci_get(row, key)
        if isinstance(v, str) and v.strip():
            return v
    return None


def _row_kept(row: Mapping[str, Any]) -> Optional[bool]:
    for key in _STATUS_KEYS:
        v = _ci_get(row, key)
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            w = v.strip().lower()
            if w in _KEPT_WORDS:
                return True
            if w in _EXCLUDED_WORDS:
                return False
    return None


@dataclass
class ManifestRow:
    """One row of the owner's licence manifest, as read (``raw`` is the row as stored)."""

    index: int                              # position in reading order (0-based)
    section: str                            # 'kept', 'excluded', 'files', '(list)', '(top level)', ...
    kept: Optional[bool]                    # True kept, False left out by the owner, None: not said
    raw: Any
    paths: Tuple[Tuple[str, str], ...] = ()          # (field, value) path candidates, preferred first
    licences: Tuple[Tuple[str, str], ...] = ()       # (field, label), preferred first
    sha256: Optional[str] = None
    title: Optional[str] = None
    version_title: Optional[str] = None

    @property
    def path(self) -> Optional[str]:
        return self.paths[0][1] if self.paths else None

    @property
    def licence(self) -> Optional[str]:
        return self.licences[0][1] if self.licences else None

    @property
    def keys(self) -> List[str]:
        out: List[str] = []
        for _, v in self.paths:
            k = norm_relpath(v)
            if k and k not in out:
                out.append(k)
        return out

    def describe(self) -> str:
        return "row %d (%s)%s" % (self.index, self.section, (": %s" % self.path) if self.path else "")

    def to_dict(self) -> Dict[str, Any]:
        return {"index": self.index, "section": self.section, "kept": self.kept, "path": self.path,
                "path_fields": [f for f, _ in self.paths], "licence": self.licence,
                "licence_fields": [f for f, _ in self.licences], "sha256": self.sha256,
                "title": self.title, "versionTitle": self.version_title}


@dataclass
class Manifest:
    """The owner's ``LICENCE_MANIFEST.json`` read tolerantly.  ``shape``: 'kept-list' (a list of kept rows,
    optionally with lists of rows left out), 'status-rows' (rows carrying a kept / excluded status),
    'files-list', 'files-dict', 'list', 'name-licence' (``{file: licence}``), 'none' (no manifest) or
    'unreadable'."""

    path: Optional[Path] = None
    rows: List[ManifestRow] = field(default_factory=list)
    shape: str = "none"
    has_kept_list: bool = False
    problems: List[str] = field(default_factory=list)
    sha256: Optional[str] = None

    @property
    def found(self) -> bool:
        return self.path is not None

    def kept_rows(self) -> List[ManifestRow]:
        return [r for r in self.rows if r.kept is True]

    def to_dict(self) -> Dict[str, Any]:
        return {"file": self.path.name if self.path else None, "sha256": self.sha256, "shape": self.shape,
                "has_kept_list": self.has_kept_list, "rows": len(self.rows), "kept_rows": len(self.kept_rows()),
                "rows_left_out": sum(1 for r in self.rows if r.kept is False), "problems": list(self.problems)}


def find_manifest(directory: Union[str, Path]) -> Optional[Path]:
    """``LICENCE_MANIFEST.json`` / ``LICENSE_MANIFEST.json`` directly in ``directory`` (name compared
    case-insensitively), or None."""
    d = Path(directory)
    if not d.is_dir():
        return None
    wanted = {n.lower() for n in MANIFEST_NAMES}
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return None
    for n in MANIFEST_NAMES:
        for m in names:
            if m.lower() == n.lower() and m.lower() in wanted and (d / m).is_file():
                return d / m
    return None


def _make_row(index: int, section: str, kept: Optional[bool], raw: Any, name: Optional[str] = None) -> ManifestRow:
    if isinstance(raw, dict):
        paths = _row_paths(raw)
        if name and not any(v == name for _, v in paths):
            paths = [("(key)", name)] + paths
        licences = _row_licences(raw)
        sha = _first_str(raw, _SHA_KEYS)
        st = _row_kept(raw)
        return ManifestRow(index=index, section=section, kept=kept if st is None else (st if kept is None else kept and st),
                           raw=raw, paths=tuple(paths), licences=tuple(licences),
                           sha256=sha.strip().lower() if sha else None, title=_first_str(raw, _TITLE_KEYS),
                           version_title=_first_str(raw, _VTITLE_KEYS))
    if isinstance(raw, str):
        if name:                                    # {file: licence}
            return ManifestRow(index=index, section=section, kept=kept, raw=raw, paths=(("(key)", name),),
                               licences=(("(value)", raw.strip()),) if raw.strip() else ())
        return ManifestRow(index=index, section=section, kept=kept, raw=raw, paths=(("(value)", raw.strip()),))
    return ManifestRow(index=index, section=section, kept=kept, raw=raw,
                       paths=(("(key)", name),) if name else ())


def read_manifest_rows(directory: Union[str, Path], manifest_path: Optional[Union[str, Path]] = None) -> Manifest:
    """The licence manifest of a directory as a ``Manifest`` (rows, shape, kept list, problems).

    Shapes read: ``{"kept": [rows], "excluded"/"skipped"/...: [rows], ...}`` (also under ``files`` /
    ``manifest``); a list of rows, or ``{"files"|"entries"|"records"|"items"|"versions"|"rows": [rows]}``,
    whose rows may carry a status ('kept' / 'excluded' / ``kept: true``); ``{"files": {file: licence|row}}``;
    ``{file.json: licence|row}``.  A row is an object whose path is read from ``PATH_KEYS`` (or any value
    ending in '.json') and whose licence from ``LICENCE_KEYS`` (or any field named '*licen*'), or a bare
    path string.  No manifest -> shape 'none'; an unreadable one -> 'unreadable' with the problem."""
    p = Path(manifest_path) if manifest_path else find_manifest(directory)
    man = Manifest()
    if p is None:
        return man
    man.path = p
    try:
        data_bytes = p.read_bytes()
        man.sha256 = hashlib.sha256(data_bytes).hexdigest()
        data = json.loads(data_bytes.decode("utf-8-sig"))
    except (OSError, ValueError) as exc:
        man.shape = "unreadable"
        man.problems.append("%s unreadable (%s); per-file licences used" % (p.name, exc))
        return man
    rows: List[ManifestRow] = []

    def add_list(items: Iterable[Any], section: str, kept: Optional[bool]) -> None:
        for e in items:
            rows.append(_make_row(len(rows), section, kept, e))

    def add_dict(items: Mapping[str, Any], section: str, kept: Optional[bool]) -> None:
        for k, v in items.items():
            rows.append(_make_row(len(rows), section, kept, v, name=str(k)))

    def sections_of(obj: Mapping[str, Any]) -> List[Tuple[str, Any, bool]]:
        found = []
        for k, v in obj.items():
            low = str(k).lower()
            if low in KEPT_SECTIONS and isinstance(v, (list, dict)):
                found.append((str(k), v, True))
            elif low in EXCLUDED_SECTIONS and isinstance(v, (list, dict)):
                found.append((str(k), v, False))
        return found

    if isinstance(data, list):
        man.shape = "list"
        add_list(data, "(list)", None)
    elif isinstance(data, dict):
        secs = sections_of(data)
        holder = None
        if not any(kept for _, _, kept in secs):
            for k in _CONTAINER_KEYS:
                v = _ci_get(data, k)
                if isinstance(v, dict) and any(kept for _, _, kept in sections_of(v)):
                    holder, secs = k, sections_of(v)
                    break
        if any(kept for _, _, kept in secs):
            man.shape, man.has_kept_list = "kept-list", True
            for name, v, kept in secs:
                section = "%s.%s" % (holder, name) if holder else name
                if isinstance(v, list):
                    add_list(v, section, kept)
                else:
                    add_dict(v, section, kept)
        else:
            container = None
            for k in _CONTAINER_KEYS:
                v = _ci_get(data, k)
                if isinstance(v, (list, dict)):
                    container = (k, v)
                    break
            if container is not None and isinstance(container[1], list):
                man.shape = "files-list"
                add_list(container[1], container[0], None)
            elif container is not None:
                man.shape = "files-dict"
                add_dict(container[1], container[0], None)
            else:
                man.shape = "name-licence"
                add_dict({k: v for k, v in data.items() if str(k).lower().endswith(".json")}, "(top level)", None)
            for name, v, kept in secs:                       # rows left out, without a kept list
                if isinstance(v, list):
                    add_list(v, name, kept)
                else:
                    add_dict(v, name, kept)
    else:
        man.shape = "unreadable"
        man.problems.append("%s holds a JSON %s, not rows; per-file licences used" % (p.name, type(data).__name__))
    if not man.has_kept_list and any(r.kept is True for r in rows):
        man.shape, man.has_kept_list = "status-rows", True
    for r in rows:
        if not r.paths:
            man.problems.append("manifest %s has no file path" % r.describe())
        elif not r.licences:
            man.problems.append("manifest %s has no licence" % r.describe())
    man.rows = rows
    return man


def read_manifest(directory: Union[str, Path]) -> Tuple[Dict[str, str], List[str]]:
    """``({normalised relative path: licence}, problems)`` from a directory's licence manifest, read
    tolerantly (``read_manifest_rows``; every row with a path and a licence, kept or not).  The key is
    ``norm_relpath`` of the row's path: for a flat manifest that is the lower-case file name
    (``'a.json'``); for nested rows the whole relative path (``'onkelos/onkelos genesis/taj.json'``).
    A missing manifest gives ``({}, [])``; an unreadable one gives ``({}, [problem])``."""
    man = read_manifest_rows(directory)
    out: Dict[str, str] = {}
    problems = list(man.problems)
    for r in man.rows:
        if not r.paths or not r.licence:
            continue
        key = r.keys[0] if r.keys else None
        if not key:
            continue
        if key in out and out[key] != r.licence:
            problems.append("manifest lists %s twice with different licences (%r, %r)" % (key, out[key], r.licence))
        out[key] = r.licence
    return out, problems


# ---------------------------------------------------------------------------------------------------
# Known labels and the most-restrictive rule
# ---------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def known_licences() -> Tuple[Dict[str, Any], ...]:
    """The vendored table of known Sefaria editions and licence relabels (entries in table order)."""
    data = json.loads(KNOWN_LICENCES_PATH.read_text(encoding="utf-8"))
    return tuple(data.get("entries", []))


#: The fields of a Sefaria edition identity, all three required for a known-edition match.
IDENTITY_FIELDS = ("title", "versionTitle", "versionSource")


def norm_identity(value: Any) -> str:
    """How identity fields are compared: Unicode NFC, whitespace runs collapsed, ends stripped, case
    folded.  Nothing else (no URL rewriting, no substring or pattern matching)."""
    return _SPACE.sub(" ", unicodedata.normalize("NFC", str(value or ""))).strip().casefold()


def edition_identity(meta: Mapping[str, Any]) -> Tuple[str, str, str]:
    """``(title, versionTitle, versionSource)`` of a version file, normalised (``norm_identity``)."""
    return tuple(norm_identity(meta.get(k)) for k in IDENTITY_FIELDS)  # type: ignore[return-value]


def match_known_identity(meta: Mapping[str, Any],
                         table: Optional[Sequence[Mapping[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    """The first table entry one of whose ``identity`` triples equals the file's (title AND versionTitle
    AND versionSource, exact after ``norm_identity``; an empty field never matches), or None.  Only such a
    verified edition identity counts as licence evidence."""
    ident = edition_identity(meta)
    if not all(ident):
        return None
    for e in (known_licences() if table is None else table):
        for t in e.get("identity") or ():
            if isinstance(t, Mapping) and edition_identity(t) == ident:
                return dict(e)
    return None


def match_known_restrictions(meta: Mapping[str, Any],
                             table: Optional[Sequence[Mapping[str, Any]]] = None) -> List[Dict[str, Any]]:
    """Every table entry whose ``restrict`` patterns (legacy entries: ``match``) all match the file's
    metadata (regular expressions, case-insensitive).  Their labels can only make a record stricter: a
    pattern match is never licence evidence."""
    out = []
    for e in (known_licences() if table is None else table):
        m = e.get("restrict") if "restrict" in e else e.get("match")
        if m and all(re.search(pat, str(meta.get(k) or ""), re.I) for k, pat in m.items()):
            out.append(dict(e))
    return out


def match_known_licence(meta: Mapping[str, Any],
                        table: Optional[Sequence[Mapping[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    """The known edition the file *is* (``match_known_identity``: exact title + versionTitle +
    versionSource), or None.  Pattern entries (``match_known_restrictions``) are not returned here: since
    the rights fixes of 5 Dec 2026 a title pattern never identifies an edition."""
    return match_known_identity(meta, table)


#: Re-exported from the registry, which decides rights for every loader.
licence_rank = R.licence_rank
decide_licence = R.decide_licence


# ---------------------------------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------------------------------

_EDITION_KEYS = ("title", "heTitle", "versionTitle", "versionTitleInHebrew", "versionSource", "versionNotes",
                 "license", "language", "actualLanguage", "languageFamilyName", "status", "priority", "isSource",
                 "isPrimary", "direction", "categories", "sectionNames", "heSectionNames", "digitizedBySefaria")


def _slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-") or "x"


def version_file_problem(data: Any) -> Optional[str]:
    """None when parsed JSON ``data`` is a Sefaria *version* file (an object with ``versionTitle`` and
    ``text`` plus ``title`` or ``language``); otherwise why it is not.  Index / schema files, ``books.json``,
    licence manifests and other JSON are not version files."""
    if not isinstance(data, dict):
        return "not a JSON object (a JSON %s)" % type(data).__name__
    if "text" not in data:
        if "schema" in data or "categories" in data and "title" in data:
            return "a Sefaria index / schema file (no 'text')"
        return "no 'text' field (not a Sefaria version file)"
    if not str(data.get("versionTitle") or "").strip():
        return "no 'versionTitle' (not a Sefaria version file)"
    if not any(str(data.get(k) or "").strip() for k in ("title", "language", "actualLanguage")):
        return "no 'title' or 'language' (not a Sefaria version file)"
    return None


def _add_chapters(rec: R.VersionRecord, slug: str, chapters: Any, label: str, books: List[str]) -> int:
    """Read ``chapter -> verse`` lists for one book; returns verses with text."""
    n = 0
    if not isinstance(chapters, list):
        return 0
    if chapters and all(isinstance(x, str) for x in chapters):
        chapters = [chapters]
        rec.notes.append("%s: depth-1 text read as chapter 1" % label)
    paragraphs = False
    for ci, ch in enumerate(chapters, 1):
        if not isinstance(ch, list):
            continue
        for vi, item in enumerate(ch, 1):
            if isinstance(item, list):
                paragraphs = True
            raw = _flatten(item)
            text = strip_html(raw)
            key = (slug, ci, vi)
            if text:
                rec.verses[key] = R.NativeVerse(slug, ci, vi, text, raw, "%s %d:%d" % (label, ci, vi))
                n += 1
            else:
                rec.empty_refs.add(key)
    if paragraphs:
        rec.notes.append("%s: some verses are lists of paragraphs (joined with a space)" % label)
    if n and slug not in books:
        books.append(slug)
    return n


def _walk_dict(rec: R.VersionRecord, node: Dict[str, Any], file_book: Optional[str], label: str,
               books: List[str], prefix: str = "") -> None:
    for key, val in node.items():
        name = str(key)
        where = (prefix + " / " + name).strip(" /") if name else prefix
        if name == "":
            if file_book and isinstance(val, list):
                _add_chapters(rec, file_book, val, label, books)
            elif isinstance(val, dict):
                _walk_dict(rec, val, file_book, label, books, prefix)
            else:
                rec.sections[prefix or "(default)"] = strip_html(_flatten(val))
                if isinstance(val, list):
                    rec.notes.append("%s: default node has verses but no Studio book was identified from the "
                                     "title; kept as a section" % label)
            continue
        is_book, slug = _book_key(name)
        if is_book and isinstance(val, list):
            if slug is None:
                rec.notes.append("%s: book %s is outside the Studio canon; skipped" % (label, name))
            else:
                _add_chapters(rec, slug, val, "%s [%s]" % (label, name), books)
            continue
        if isinstance(val, dict):
            _walk_dict(rec, val, slug if is_book else file_book, label, books, where)
            continue
        rec.sections[where] = strip_html(_flatten(val))


def _record_from_json(p: Path, data_bytes: bytes, j: Mapping[str, Any], *, manifest_licence: Optional[str],
                      licence: Optional[str], tier: Optional[int], record_id: Optional[str], numbering: str,
                      known: Optional[Sequence[Mapping[str, Any]]],
                      manifest_labels: Sequence[Mapping[str, Any]] = (),
                      force_local: Optional[str] = None,
                      provenance: Optional[Dict[str, Any]] = None,
                      force_reasons: Sequence[Tuple[str, str]] = (),
                      input_root: Optional[Path] = None,
                      apply_profile: bool = True) -> R.VersionRecord:
    """One record from a parsed version file.  Licence labels, in display order: the file's own
    ``license`` (evidence), ``manifest_labels`` (as given: rows of an applying manifest are evidence), an
    exact known edition identity (evidence), known-table patterns (restriction only), ``manifest_licence``
    and ``licence`` from a caller (restriction only).  ``R.decide_rights`` decides; a merged / mixed export
    is always local-only (``merged_version``); ``force_reasons`` (and the legacy ``force_local`` text)
    make it local-only too.  ``apply_profile=False``: numbering ``unknown`` (no Sefaria-to-MT table); the
    rights are decided exactly the same way."""
    problem = version_file_problem(j)
    if problem:
        raise ValueError("%s is not a Sefaria version file: %s" % (p.name, problem))
    title = str(j.get("title") or p.stem)
    vtitle = str(j.get("versionTitle") or "").strip()
    declared = str(j.get("language") or j.get("actualLanguage") or "und")
    work, classification = classify(title, declared)
    file_lic = (str(j.get("license")).strip() if j.get("license") else "")
    entry = match_known_identity(j, known)
    restrictions = match_known_restrictions(j, known)
    labels: List[Dict[str, Any]] = []
    if file_lic:
        labels.append({"source": "file 'license' field", "licence": file_lic, "evidence": True})
    labels.extend(dict(x) for x in manifest_labels)
    if entry is not None:
        labels.append({"source": "known edition identity (%s): %s" % (KNOWN_LICENCES_PATH.name, entry.get("id")),
                       "licence": entry.get("licence"), "reason": entry.get("reason", ""), "evidence": True})
    for e in restrictions:
        labels.append({"source": "known licence table (%s): %s (pattern; restriction only)"
                                 % (KNOWN_LICENCES_PATH.name, e.get("id")),
                       "licence": e.get("licence"), "reason": e.get("reason", ""), "evidence": False})
    if manifest_licence:
        labels.append({"source": "caller (manifest_licence=; restriction only)", "licence": manifest_licence,
                       "evidence": False})
    if licence:
        labels.append({"source": "caller (licence=; restriction only)", "licence": licence, "evidence": False})
    merged = vtitle.lower() == "merged" or "versions" in j
    reasons: List[Tuple[str, str]] = list(force_reasons)
    if force_local:
        reasons.append((R.RIGHTS_NOT_KEPT if "kept list" in force_local else R.RIGHTS_LEFT_OUT, force_local))
    if merged:
        reasons.append((R.RIGHTS_MERGED, "a Sefaria 'merged' export (a composite of several versions), not one "
                                         "edition"))
    local = os.path.abspath(str(p))
    decision = R.decide_rights(labels, tier=tier, path=local, force_local=reasons)
    flags: List[str] = []
    for e in ([entry] if entry else []) + restrictions:
        for fl in e.get("flags") or []:
            if fl not in flags:
                flags.append(fl)
    decision["flags"] = flags
    decision["profile_applied"] = bool(apply_profile)
    if not apply_profile:
        numbering = R.NUMBERING_UNKNOWN
    decision["known_identity_entry"] = entry.get("id") if entry else None
    decision["known_restriction_entries"] = [e.get("id") for e in restrictions]
    decision["known_entry"] = entry.get("id") if entry else (restrictions[0].get("id") if restrictions else None)
    chosen = decision["licence"]
    notes: List[str] = []
    forced = [x for x in decision.get("local_only_details", [])
              if x["code"] not in (R.RIGHTS_LICENCE, R.RIGHTS_PATH, R.RIGHTS_UNVERIFIED)]
    if forced:
        decision["forced_local_only"] = forced[0]["detail"]
    for x in decision.get("local_only_details", []):
        if x["code"] != R.RIGHTS_LICENCE:
            notes.append("local_only (%s): %s" % (x["code"], x["detail"]))
    distinct = sorted({lab["licence"] for lab in decision["labels_seen"]})
    if len(distinct) > 1:
        notes.append("licence: labels disagree (%s); the most restrictive, %r from %s, applies" % (
            "; ".join("%s: %r" % (lab["source"], lab["licence"]) for lab in decision["labels_seen"]),
            chosen, decision["winner"]["source"]))
    if "upstream unclear" in flags:
        why = next((e.get("reason") for e in ([entry] if entry else []) + restrictions
                    if "upstream unclear" in (e.get("flags") or [])), "")
        notes.append("licence: upstream unclear (%s)" % why)
    if merged:
        notes.append("Sefaria 'merged' export: a composite of several versions, not one edition")
    script = {"he": "Hebr", "arc": "Hebr", "en": "Latn", "fr": "Latn", "de": "Latn", "es": "Latn"}.get(
        declared.lower(), "")
    rec = R.make_record(
        id=record_id or "sefaria-%s--%s" % (_slugify(title), _slugify(vtitle)),
        title="%s (%s)" % (title, vtitle) if vtitle else title,
        language=declared, script=script, classification=classification, numbering=numbering,
        licence=chosen, kind=R.KIND_SEFARIA, source_path=local, tier=tier, distribution=decision["distribution"],
        input_root=input_root if input_root is not None else p.parent,
        source_url=str(j.get("versionSource") or ""),
        sha256=hashlib.sha256(data_bytes).hexdigest(), notes=notes, licence_decision=decision,
    )
    rec.edition = {k: j[k] for k in _EDITION_KEYS if k in j}
    row_lic = next((str(x.get("licence")) for x in manifest_labels if x.get("manifest_row_licence")), None)
    rec.edition.update({"file": p.name, "work": work, "declared_language": declared,
                        "manifest_licence": row_lic or manifest_licence, "file_licence": file_lic or None,
                        "known_licence_entry": decision["known_entry"], "merged": merged})
    if provenance is not None:
        rec.edition["relative_path"] = provenance.get("relative_path")
        rec.edition["provenance"] = provenance
    if merged and isinstance(j.get("versions"), list):
        rec.edition["merged_versions"] = j["versions"]
    file_book = book_from_title(title)
    books: List[str] = []
    text = j["text"]
    label = "%s (%s) %s" % (title, vtitle or "?", (provenance or {}).get("relative_path") or p.name)
    if isinstance(text, list):
        if file_book is None:
            rec.notes.append("no Studio book identified from title %r; verses not keyed" % title)
        else:
            _add_chapters(rec, file_book, text, label, books)
    elif isinstance(text, dict):
        _walk_dict(rec, text, file_book, label, books)
    else:
        rec.notes.append("unexpected 'text' type %s" % type(text).__name__)
    rec.books = tuple(books)
    rec.edition["section_names_found"] = sorted(rec.sections)
    return rec


# -- discovery and manifest matching -----------------------------------------------------------------

@dataclass
class _Found:
    """A JSON file found under the directory (parsed once)."""

    path: Path
    rel: str                       # relative path as found, '/'-separated
    key: str                       # norm_relpath(rel)
    data_bytes: bytes = b""
    data: Any = None
    sha256: str = ""
    problem: Optional[str] = None  # why it is not a version file (None: it is one)


def _relative(p: Path, root: Path) -> str:
    """``p`` relative to ``root`` with '/' (its file name when it is not below ``root``)."""
    return R.portable_path(p, root)


def discover_json(directory: Union[str, Path], recursive: bool = True) -> Tuple[List[Path], int]:
    """``(json files, other files)``: every ``*.json`` under ``directory`` (recursively unless told
    otherwise; symlinked directories are not followed), in a stable order (sorted by relative path), and
    the number of non-JSON files seen."""
    root = Path(directory)
    found: List[Path] = []
    other = 0
    if recursive:
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames.sort()
            for n in sorted(filenames):
                if n.lower().endswith(".json"):
                    found.append(Path(dirpath) / n)
                else:
                    other += 1
    else:
        for p in sorted(root.iterdir()):
            if p.is_file():
                if p.name.lower().endswith(".json"):
                    found.append(p)
                else:
                    other += 1
    found.sort(key=lambda q: _relative(q, root))
    return found, other


_SKIP_MANIFEST = "the licence manifest"
_SKIP_NESTED_MANIFEST = ("a licence manifest in a subfolder (licence evidence for the files below its own folder; "
                         "not a version file)")


def _is_manifest_name(name: str) -> bool:
    return name.lower() in {n.lower() for n in MANIFEST_NAMES}


def _same_file(a: Optional[Path], b: Optional[Path]) -> bool:
    return a is not None and b is not None and os.path.normcase(os.path.abspath(str(a))) == \
        os.path.normcase(os.path.abspath(str(b)))


class _Reader:
    """Every JSON file read and parsed at most once per load (keyed by absolute path)."""

    def __init__(self) -> None:
        self._cache: Dict[str, Tuple[bytes, Any, str, Optional[str]]] = {}

    def read(self, p: Path) -> Tuple[bytes, Any, str, Optional[str]]:
        k = os.path.normcase(os.path.abspath(str(p)))
        hit = self._cache.get(k)
        if hit is None:
            try:
                b = p.read_bytes()
            except OSError as exc:
                hit = (b"", None, "", "unreadable file (%s)" % type(exc).__name__)
            else:
                sha = hashlib.sha256(b).hexdigest()
                try:
                    data = json.loads(b.decode("utf-8-sig"))
                except ValueError as exc:
                    hit = (b, None, sha, "unreadable JSON (%s)" % R.scrub_paths(exc))
                else:
                    hit = (b, data, sha, version_file_problem(data))
            self._cache[k] = hit
        return hit

    def found(self, p: Path, root: Path) -> _Found:
        rel = _relative(p, root)
        b, data, sha, problem = self.read(p)
        return _Found(path=p, rel=rel, key=norm_relpath(rel), data_bytes=b, data=data, sha256=sha, problem=problem)


def _read_found(p: Path, root: Path, manifest_path: Optional[Path], reader: Optional[_Reader] = None) -> _Found:
    rel = _relative(p, root)
    if _same_file(p, manifest_path):
        return _Found(path=p, rel=rel, key=norm_relpath(rel), problem=_SKIP_MANIFEST)
    if _is_manifest_name(p.name):
        return _Found(path=p, rel=rel, key=norm_relpath(rel),
                      problem=_SKIP_MANIFEST if "/" not in rel else _SKIP_NESTED_MANIFEST)
    return (reader or _Reader()).found(p, root)


_MATCH_EXACT = "relative path"
_MATCH_SUFFIX = "relative path suffix"
_MATCH_SHA = "sha256"
_MATCH_BASENAME = "file name (unique)"
_MATCH_TITLE = "title + versionTitle (unique)"


def _strip_ci(s: Optional[str]) -> str:
    return unicodedata.normalize("NFC", str(s or "")).strip().casefold()


def match_manifest(files: Sequence[Tuple[str, str, Optional[str], Optional[str], Optional[str]]],
                   rows: Sequence[ManifestRow], *,
                   conflicts: Optional[Dict[int, List[Dict[str, Any]]]] = None
                   ) -> Tuple[Dict[int, Tuple[int, str, str]], List[Dict[str, Any]]]:
    """Match manifest rows to files one-to-one.  ``files``: ``(key, rel, sha256, title, versionTitle)`` per
    file: give *every* version file below the manifest's folder, so that a match does not depend on
    which part of the tree is being imported.  Passes, each over what is still unmatched, accepting only
    pairs that are unique on both sides:
    1. normalised relative path equal (``norm_relpath``);
    2. one path is a whole-segment tail of the other (an absolute path, or one relative to another folder);
    3. the row's sha256 equals the file's;
    4. file name (last segment) equal, and that name is borne by exactly one of ALL the files given;
    5. title + versionTitle equal (case-insensitive), and borne by exactly one of all the files given.
    Digest rule: a row that pins a sha256 is a candidate only for a file with that sha256.  When a row
    names one file (by path, path tail, or a file name / identity unique among all the files) whose sha256
    differs, the pair is recorded in ``conflicts`` (file index -> ``[{"row", "pass", "via"}]``) and the row
    is finished: it is matched to no file, in that pass or a later one.  A file name or identity shared by
    several files makes the row ambiguous (never a fallback match, and no digest conflict is claimed).
    Returns ``({file index: (row index, how, manifest path value)}, ambiguities)``."""
    from collections import Counter
    matched: Dict[int, Tuple[int, str, str]] = {}
    row_done: set = set()
    ambiguous: Dict[int, Dict[str, Any]] = {}
    conf = conflicts if conflicts is not None else {}
    n_base = Counter(_basename_key(f[0]) for f in files)
    n_title = Counter((_strip_ci(f[3]), _strip_ci(f[4])) for f in files)

    def run(how: str, cand: Callable[[ManifestRow, int], Optional[str]],
            unique: Optional[Callable[[int], bool]] = None) -> None:
        by_row: Dict[int, List[Tuple[int, str]]] = {}
        by_file: Dict[int, List[int]] = {}
        shared: Dict[int, set] = {}
        conflicted: set = set()
        for ri, row in enumerate(rows):
            if ri in row_done:
                continue
            for fi in range(len(files)):
                if fi in matched:
                    continue
                via = cand(row, fi)
                if via is None:
                    continue
                if unique is not None and not unique(fi):
                    shared.setdefault(ri, set()).add(fi)
                    continue
                if row.sha256 and row.sha256 != (files[fi][2] or ""):
                    lst = conf.setdefault(fi, [])
                    if not any(c["row"] == ri for c in lst):
                        lst.append({"row": ri, "pass": how, "via": via})
                    conflicted.add(ri)
                    continue
                by_row.setdefault(ri, []).append((fi, via))
                by_file.setdefault(fi, []).append(ri)
        row_done.update(conflicted)                  # a row contradicted by a file it names applies nowhere
        for ri, hits in by_row.items():
            if ri in shared or ri in conflicted:
                continue
            if len(hits) == 1 and len(by_file[hits[0][0]]) == 1:
                fi, via = hits[0]
                matched[fi] = (ri, how, via)
                row_done.add(ri)
                ambiguous.pop(ri, None)
            elif len(hits) > 1 or any(len(by_file[fi]) > 1 for fi, _ in hits):
                ambiguous.setdefault(ri, {"row": ri, "pass": how,
                                          "files": sorted({files[fi][1] for fi, _ in hits})})
        for ri, fis in shared.items():
            if ri in conflicted:
                continue
            fis = set(fis) | {fi for fi, _ in by_row.get(ri, [])}
            ambiguous.setdefault(ri, {"row": ri, "pass": how, "files": sorted({files[fi][1] for fi in fis}),
                                      "reason": "the %s is shared by several files" % (
                                          "file name" if how == _MATCH_BASENAME else "title + versionTitle")})

    def exact(row: ManifestRow, fi: int) -> Optional[str]:
        for (_, v) in row.paths:
            if norm_relpath(v) == files[fi][0]:
                return v
        return None

    def suffix(row: ManifestRow, fi: int) -> Optional[str]:
        fk = files[fi][0]
        for (_, v) in row.paths:
            rk = norm_relpath(v)
            if not rk or rk == fk:
                continue
            if rk.endswith("/" + fk) or ("/" in rk and fk.endswith("/" + rk)):
                return v
        return None

    def sha(row: ManifestRow, fi: int) -> Optional[str]:
        if row.sha256 and files[fi][2] and row.sha256 == files[fi][2]:
            return row.path or "(sha256)"
        return None

    def basename(row: ManifestRow, fi: int) -> Optional[str]:
        fb = _basename_key(files[fi][0])
        for (_, v) in row.paths:
            if _basename_key(norm_relpath(v)) == fb:
                return v
        return None

    def title(row: ManifestRow, fi: int) -> Optional[str]:
        if not (row.title and row.version_title):
            return None
        if _strip_ci(row.title) == _strip_ci(files[fi][3]) and _strip_ci(row.version_title) == _strip_ci(files[fi][4]):
            return row.path or "(title + versionTitle)"
        return None

    run(_MATCH_EXACT, exact)
    run(_MATCH_SUFFIX, suffix)
    run(_MATCH_SHA, sha)
    run(_MATCH_BASENAME, basename, unique=lambda fi: n_base[_basename_key(files[fi][0])] == 1)
    run(_MATCH_TITLE, title, unique=lambda fi: n_title[(_strip_ci(files[fi][3]), _strip_ci(files[fi][4]))] == 1)
    for fi in list(conf):
        if fi in matched:
            conf[fi] = [c for c in conf[fi] if c["row"] != matched[fi][0]]
    return matched, [a for ri, a in sorted(ambiguous.items()) if ri not in row_done]


def _shown_path(value: Optional[str], rel: str) -> Optional[str]:
    """A manifest path value as it may be shown or stored: an absolute local path becomes '…/' + ``rel``."""
    if value and _looks_absolute(value):
        return "…/" + rel
    return value


def _relativised_row(row: ManifestRow, rel: str) -> Tuple[Any, List[str]]:
    """The row's raw fields for the record's provenance; an absolute local path (drive letter, '/', '~')
    is replaced by '…/' + the matched relative path (a path to a .json file) or '…(absolute path omitted)'
    so that no user folder is carried into outputs."""
    if not isinstance(row.raw, dict):
        return (_shown_path(row.raw, rel) if isinstance(row.raw, str) else row.raw), []
    out, changed = {}, []
    for k, v in row.raw.items():
        if isinstance(v, str) and _looks_absolute(v.strip()):
            out[k] = ("…/" + rel) if v.strip().lower().endswith(".json") else "…(absolute path omitted)"
            changed.append(str(k))
        else:
            out[k] = v
    return out, changed


# -- licence evidence from every licence manifest above a file -------------------------------------

def evidence_stop(start: Union[str, Path]) -> Optional[Path]:
    """Where the search for licence manifests above a file or folder stops (inclusive): the nearest folder
    at or above ``start`` holding a ``.trilingual-root`` marker (``registry.ROOT_MARKER``) or ``.git``
    (a repository root).  None when there is none: the search then goes up to the filesystem root."""
    d = Path(os.path.abspath(str(start)))
    if not d.is_dir():
        d = d.parent
    while True:
        if (d / R.ROOT_MARKER).exists() or (d / ".git").exists():
            return d
        if d.parent == d:
            return None
        d = d.parent


def manifest_chain(start: Union[str, Path]) -> List[Path]:
    """The licence manifests that apply to the files of folder ``start``: the one in ``start`` and in every
    folder above it up to ``evidence_stop`` (inclusive), topmost first."""
    d = Path(os.path.abspath(str(start)))
    if not d.is_dir():
        d = d.parent
    stop = evidence_stop(d)
    out: List[Path] = []
    while True:
        m = find_manifest(d)
        if m is not None:
            out.append(m)
        if (stop is not None and _same_file(d, stop)) or d.parent == d:
            break
        d = d.parent
    return list(reversed(out))


@dataclass
class _ManifestCtx:
    """One licence manifest and what its rows say about every version file below its folder."""

    folder: Path
    manifest: Manifest
    files: List[_Found]
    by_key: Dict[str, int]
    matched: Dict[int, Tuple[int, str, str]]
    conflicts: Dict[int, List[Dict[str, Any]]]
    ambiguous: List[Dict[str, Any]]
    ambiguous_by_file: Dict[int, List[int]]

    def applied_rows(self) -> Dict[int, int]:
        return {ri: fi for fi, (ri, _h, _v) in self.matched.items()}


class _Evidence:
    """Licence evidence for the files of one load: the manifests above each file (``manifest_chain``),
    each matched once over all the version files below its own folder."""

    def __init__(self, override: Optional[Tuple[Path, Path]] = None) -> None:
        self.reader = _Reader()
        self.override = override
        self._ctx: Dict[str, _ManifestCtx] = {}
        self._chains: Dict[str, List[_ManifestCtx]] = {}

    def context(self, folder: Path, mpath: Path) -> _ManifestCtx:
        k = os.path.normcase(os.path.abspath(str(mpath))) + "|" + os.path.normcase(os.path.abspath(str(folder)))
        ctx = self._ctx.get(k)
        if ctx is None:
            man = read_manifest_rows(folder, mpath)
            man.problems = [R.scrub_paths(x) for x in man.problems]
            paths, _ = discover_json(folder, recursive=True)
            files: List[_Found] = []
            for q in paths:
                if _is_manifest_name(q.name) or _same_file(q, mpath):
                    continue
                f = self.reader.found(q, folder)
                if f.problem is None:
                    files.append(f)
            keyed = [(f.key, f.rel, f.sha256, str(f.data.get("title") or ""), str(f.data.get("versionTitle") or ""))
                     for f in files]
            conflicts: Dict[int, List[Dict[str, Any]]] = {}
            matched, amb = match_manifest(keyed, man.rows, conflicts=conflicts)
            rel_index = {f.rel: i for i, f in enumerate(files)}
            amb_by_file: Dict[int, List[int]] = {}
            for a in amb:
                for rel in a["files"]:
                    amb_by_file.setdefault(rel_index[rel], []).append(a["row"])
            by_key: Dict[str, int] = {}
            for i, f in enumerate(files):
                by_key.setdefault(f.key, i)
            ctx = _ManifestCtx(folder=Path(os.path.abspath(str(folder))), manifest=man, files=files, by_key=by_key,
                               matched=matched, conflicts={fi: c for fi, c in conflicts.items() if c},
                               ambiguous=amb, ambiguous_by_file=amb_by_file)
            self._ctx[k] = ctx
        return ctx

    def chain(self, folder: Path) -> List[_ManifestCtx]:
        d = Path(os.path.abspath(str(folder)))
        k = os.path.normcase(str(d))
        hit = self._chains.get(k)
        if hit is None:
            mpaths = manifest_chain(d)
            if self.override is not None:
                ofolder, opath = self.override
                ofolder = Path(os.path.abspath(str(ofolder)))
                if d == ofolder or ofolder in d.parents:
                    mpaths = [m for m in mpaths if not _same_file(m.parent, ofolder)]
                    above = [m for m in mpaths if m.parent == ofolder or m.parent in ofolder.parents]
                    below = [m for m in mpaths if m not in above]
                    mpaths = above + [opath] + below
                    hit = [self.context(ofolder if _same_file(m, opath) else m.parent, m) for m in mpaths]
            if hit is None:
                hit = [self.context(m.parent, m) for m in mpaths]
            self._chains[k] = hit
        return hit

    def assess(self, p: Path, sha: str, entry_root: Path) -> Dict[str, Any]:
        """Labels, local-only reasons, provenance and evidence root of one version file."""
        chain = self.chain(p.parent)
        if chain:
            ev_root, how_root = chain[0].folder, "the topmost licence manifest's folder"
        else:
            marker = evidence_stop(p.parent)
            if marker is not None and (marker / R.ROOT_MARKER).exists():
                ev_root, how_root = marker, "the folder holding %s" % R.ROOT_MARKER
            else:
                ev_root, how_root = Path(os.path.abspath(str(entry_root))), "the folder imported (no licence manifest)"
        rel = _relative(p, ev_root)
        labels: List[Dict[str, Any]] = []
        reasons: List[Tuple[str, str]] = []
        entries: List[Dict[str, Any]] = []
        mismatches: List[Dict[str, Any]] = []
        for ctx in chain:
            man = ctx.manifest
            mlabel = _relative(man.path, ev_root) if man.path is not None else None
            frel = _relative(p, ctx.folder)
            entry: Dict[str, Any] = {"manifest": mlabel, "manifest_sha256": man.sha256, "manifest_shape": man.shape,
                                     "has_kept_list": man.has_kept_list, "relative_path": frel}
            fi = ctx.by_key.get(norm_relpath(frel))
            m = ctx.matched.get(fi) if fi is not None else None
            if m is not None:
                ri, how, via = m
                row = man.rows[ri]
                raw, changed = _relativised_row(row, frel)
                entry.update({"row": ri, "section": row.section, "kept": row.kept, "row_fields": raw,
                              "matched_by": how, "path_value": _shown_path(via, frel)})
                if changed:
                    entry["fields_relativised"] = changed
                if row.sha256:
                    entry["sha256_matches_row"] = row.sha256 == sha
                for k, (fld, lab) in enumerate(row.licences):
                    labels.append({"source": mlabel if k == 0 else "%s (row %d, field %r)" % (mlabel, ri, fld),
                                   "licence": lab, "evidence": True, "manifest_row_licence": k == 0})
                if row.kept is False:
                    reasons.append((R.RIGHTS_LEFT_OUT, "the owner's licence manifest %s lists this file as left out "
                                                       "(%s)" % (mlabel, _describe(row))))
                    entry["decision"] = "left out"
                else:
                    entry["decision"] = "row applies"
            else:
                entry.update({"row": None, "matched_by": None})
                for c in (ctx.conflicts.get(fi) or []) if fi is not None else []:
                    row = man.rows[c["row"]]
                    mm = {"manifest": mlabel, "row": c["row"], "section": row.section, "named_by": c["pass"],
                          "path_value": _shown_path(c["via"], frel), "expected_sha256": row.sha256,
                          "actual_sha256": sha}
                    mismatches.append(mm)
                    entry.setdefault("digest_mismatch", []).append(mm)
                    reasons.append((R.RIGHTS_DIGEST_MISMATCH, "%s row %d (%s) pins sha256 %s but this file's sha256 is "
                                                              "%s: the row does not apply" % (mlabel, c["row"], c["pass"],
                                                                                              row.sha256, sha)))
                    entry["decision"] = "digest mismatch"
                amb = ctx.ambiguous_by_file.get(fi, []) if fi is not None else []
                if amb:
                    entry["ambiguous_rows"] = list(amb)
                    for ri in amb:
                        row = man.rows[ri]
                        for fld, lab in row.licences:
                            labels.append({"source": "%s (row %d, ambiguous: may name this file; restriction only)"
                                                     % (mlabel, ri), "licence": lab, "evidence": False})
                        if row.kept is False:
                            reasons.append((R.RIGHTS_LEFT_OUT, "%s row %d lists a file left out and may name this "
                                                               "file (ambiguous)" % (mlabel, ri)))
                if man.has_kept_list:
                    reasons.append((R.RIGHTS_NOT_KEPT, "not on the kept list of the owner's licence manifest (%s)"
                                    % mlabel))
                    entry.setdefault("decision", "not on the kept list")
                else:
                    entry.setdefault("decision", "not listed")
            entries.append(entry)
        prim = entries[0] if entries else None
        prov: Dict[str, Any] = {"directory": R.safe_name(ev_root.name), "relative_path": rel, "sha256": sha,
                                "evidence_root": how_root,
                                "manifest": prim["manifest"] if prim else None,
                                "manifest_sha256": prim["manifest_sha256"] if prim else None,
                                "manifest_shape": prim["manifest_shape"] if prim else "none"}
        if prim is not None and prim.get("row") is not None:
            prov.update({"manifest_row": prim["row"], "manifest_section": prim["section"],
                         "manifest_kept": prim["kept"], "manifest_row_fields": prim["row_fields"],
                         "matched_by": prim["matched_by"], "manifest_path_value": prim["path_value"]})
            if prim.get("fields_relativised"):
                prov["manifest_fields_relativised"] = prim["fields_relativised"]
            if "sha256_matches_row" in prim:
                prov["sha256_matches_manifest"] = prim["sha256_matches_row"]
        else:
            prov.update({"manifest_row": None, "matched_by": None})
            if prim is not None and prim.get("digest_mismatch"):
                prov["sha256_matches_manifest"] = False
        prov["manifests"] = entries
        if mismatches:
            prov["manifest_digest_mismatch"] = mismatches
        return {"labels": labels, "reasons": reasons, "prov": prov, "ev_root": ev_root, "rel": rel,
                "chain": chain, "entries": entries}


def _describe(row: ManifestRow) -> str:
    """``row.describe()`` with an absolute local path reduced to its last component."""
    return R.scrub_paths(row.describe())


def _row_dict(row: ManifestRow) -> Dict[str, Any]:
    d = row.to_dict()
    if isinstance(d.get("path"), str) and _looks_absolute(d["path"]):
        d["path"] = R.scrub_paths(d["path"])
    return d


@dataclass
class LoadReport:
    """What ``load_report`` found in a directory: the records loaded, every JSON skipped (with the reason),
    the manifest and how each record was matched to a manifest row, and what stayed unmatched.

    ``manifest`` is the *primary* licence manifest of the folder imported: the topmost one in the folder or
    above it (``manifest_chain``); ``manifests`` lists every manifest that gave evidence.  Rows apply relative
    to their manifest's own folder, and ``matches`` / ``unmatched_files`` / record paths are relative to the
    evidence root (the topmost manifest's folder), so importing a parent folder, a child folder or one file
    gives the same evidence.  For a child folder only the rows in its scope count (``row_scope``).

    ``coverage()`` states the intended coverage: with a kept list, every kept row in scope must be matched
    to a loaded record and every loaded record to a kept row; without one, every version file found must
    load.  ``complete`` is True only then and when at least one record loaded.

    ``directory`` is the folder's name (portable); the local path is the runtime-only ``local_directory``.
    ``to_dict`` / ``summary`` carry relative paths only, but name local-only files: for local display."""

    directory: str
    records: List[R.VersionRecord] = field(default_factory=list)
    manifest: Manifest = field(default_factory=Manifest)
    recursive: bool = True
    json_files: List[str] = field(default_factory=list)
    other_files: int = 0
    version_files: List[str] = field(default_factory=list)
    skipped: List[Dict[str, str]] = field(default_factory=list)
    load_errors: List[Dict[str, str]] = field(default_factory=list)
    matches: List[Dict[str, Any]] = field(default_factory=list)
    unmatched_rows: List[Dict[str, Any]] = field(default_factory=list)
    unmatched_files: List[str] = field(default_factory=list)
    not_kept_files: List[Dict[str, Any]] = field(default_factory=list)
    ambiguous: List[Dict[str, Any]] = field(default_factory=list)
    sha256_mismatches: List[Dict[str, Any]] = field(default_factory=list)
    manifests: List[Dict[str, Any]] = field(default_factory=list)
    row_scope: Optional[List[int]] = None
    evidence_root: str = ""
    local_directory: Optional[str] = field(default=None, repr=False, compare=False)

    def coverage(self) -> Dict[str, Any]:
        kept = self.manifest.kept_rows() if self.manifest.has_kept_list else []
        if self.row_scope is not None:
            scope = set(self.row_scope)
            kept = [r for r in kept if r.index in scope]
        kept_idx = {r.index for r in kept}
        matched_kept = {m["row_index"] for m in self.matches if m.get("row_index") in kept_idx}
        rec_on_kept = [m["relative_path"] for m in self.matches if m.get("row_index") in kept_idx]
        rec_paths = [r.edition.get("relative_path") for r in self.records]
        out = {"rule": ("kept list: every kept row matched to a loaded record and every loaded record to a kept "
                        "row" if self.manifest.has_kept_list else
                        "no kept list: every version file found loads"),
               "manifest": self.manifest.to_dict(), "json_files": len(self.json_files),
               "version_files": len(self.version_files), "records": len(self.records),
               "skipped": len(self.skipped), "load_errors": len(self.load_errors)}
        if self.row_scope is not None:
            out["row_scope"] = "rows naming files below the folder imported (%d of %d rows)" % (
                len(self.row_scope), len(self.manifest.rows))
        if self.manifest.has_kept_list:
            missing_rows = [_describe(r) for r in kept if r.index not in matched_kept]
            extra = [p for p in rec_paths if p not in set(rec_on_kept)]
            out.update({"kept_rows": len(kept), "kept_rows_matched": len(matched_kept),
                        "kept_rows_unmatched": missing_rows, "records_matched_to_kept_row": len(rec_on_kept),
                        "records_without_kept_row": extra})
            ok = bool(self.records) and not missing_rows and not extra and not self.load_errors
        else:
            ok = bool(self.records) and len(self.records) == len(self.version_files) and not self.load_errors
        out["complete"] = ok
        return out

    @property
    def complete(self) -> bool:
        return bool(self.coverage()["complete"])

    def problems(self) -> List[str]:
        """Human-readable reasons why the coverage is not complete (empty when it is)."""
        cov = self.coverage()
        out: List[str] = []
        if not self.records:
            out.append("no version record loaded from %s (%d JSON files found, %d version files)"
                       % (self.directory, len(self.json_files), len(self.version_files)))
        for e in self.load_errors:
            out.append("version file failed to load: %s (%s)" % (e["path"], e["reason"]))
        if self.manifest.has_kept_list:
            for r in cov["kept_rows_unmatched"]:
                out.append("kept manifest %s matched no loaded record" % r)
            for p in cov["records_without_kept_row"]:
                out.append("loaded record %s matched no kept manifest row" % p)
        elif len(self.records) != len(self.version_files):
            out.append("%d version files found but %d records loaded" % (len(self.version_files), len(self.records)))
        return out

    def raise_if_incomplete(self) -> None:
        probs = self.problems()
        if probs:
            raise ValueError("Sefaria directory %s: intended coverage not met:\n  %s"
                             % (self.directory, "\n  ".join(probs)))

    def to_dict(self) -> Dict[str, Any]:
        """Everything, for local display (relative paths only).  It names local-only files too: never write
        it to open output as is."""
        return {"directory": self.directory, "recursive": self.recursive, "evidence_root": self.evidence_root,
                "coverage": self.coverage(), "manifest": self.manifest.to_dict(), "manifests": list(self.manifests),
                "json_files": list(self.json_files),
                "other_files": self.other_files, "version_files": list(self.version_files),
                "skipped": list(self.skipped), "load_errors": list(self.load_errors),
                "matches": list(self.matches), "unmatched_manifest_rows": list(self.unmatched_rows),
                "unmatched_version_files": list(self.unmatched_files), "not_kept_files": list(self.not_kept_files),
                "ambiguous": list(self.ambiguous), "sha256_mismatches": list(self.sha256_mismatches),
                "records": [{"id": r.id, "relative_path": r.edition.get("relative_path"),
                             "distribution": r.distribution, "licence": r.licence,
                             "local_only_reasons": list(r.licence_decision.get("local_only_reasons") or [])}
                            for r in self.records]}

    def summary(self, open_only: bool = False) -> Dict[str, Any]:
        """Counts and the coverage verdict; with ``open_only`` nothing that names or counts a local-only
        record (only open records' paths are listed)."""
        cov = self.coverage()
        if not open_only:
            return {"directory": self.directory, "coverage": cov, "skipped": list(self.skipped),
                    "unmatched_manifest_rows": list(self.unmatched_rows),
                    "unmatched_version_files": list(self.unmatched_files),
                    "not_kept_files": list(self.not_kept_files), "ambiguous": list(self.ambiguous)}
        opened = R.filter_open(self.records)
        return {"open_records": [{"id": r.id, "relative_path": r.edition.get("relative_path")} for r in opened],
                "note": "open records only; local-only files are not named or counted"}


def _manifest_info(ctx: _ManifestCtx, ev_root: Path) -> Dict[str, Any]:
    d = ctx.manifest.to_dict()
    d["file"] = _relative(ctx.manifest.path, ev_root) if ctx.manifest.path is not None else None
    d["folder"] = _relative(ctx.folder, ev_root) if not _same_file(ctx.folder, ev_root) else "."
    d["version_files_below"] = len(ctx.files)
    return d


def _in_scope(row: ManifestRow, prefix: str) -> bool:
    if not prefix:
        return True
    for k in row.keys:
        if k == prefix or k.startswith(prefix + "/") or ("/" + prefix + "/") in ("/" + k):
            return True
    return False


def load_report(directory: Union[str, Path], licence: Optional[str] = None, tier: Optional[int] = None,
                strict: bool = False, known: Optional[Sequence[Mapping[str, Any]]] = None, *,
                recursive: bool = True, manifest_path: Optional[Union[str, Path]] = None,
                apply_profile: bool = True) -> LoadReport:
    """Load every Sefaria version file under ``directory`` (recursively by default) and report.

    * Discovery: every ``*.json`` is parsed once; it is a version file when ``version_file_problem`` says so
      (an object with ``versionTitle`` + ``text`` + ``title``/``language``).  Licence manifests, index /
      schema files, ``books.json`` and any other JSON are skipped, each listed in ``skipped`` with the reason.
    * Manifests: every ``LICENCE_MANIFEST.json`` in the file's folder and above it up to the evidence stop
      (``manifest_chain``: a ``.trilingual-root`` marker, a repository root, or the filesystem root), also
      above ``directory``; ``manifest_path`` replaces the manifest of ``directory`` itself.  Each manifest's
      rows apply relative to its own folder and are matched once over every version file below that folder
      (``match_manifest``: normalised relative path, path tail, sha256, a file name / title + versionTitle
      only when unique), so a parent folder, a child folder and a single file get the same evidence.
    * Records: one per version file; each carries ``edition['relative_path']`` (relative to the evidence root)
      and ``edition['provenance']`` (the compatible keys of the topmost manifest: row index, section, kept
      flag, raw fields with absolute paths relativised, how it matched, whether the row's sha256 agrees; and
      ``manifests``: the same for every manifest above the file).  Licence: ``registry.decide_rights`` over
      the file's own label, every licence field of each applying row, an exact known edition identity
      (evidence), known-table patterns and ``licence`` (caller; restriction only).  Local-only, with the
      reason code: a row listing the file as left out (``manifest_left_out``), a manifest with a kept list
      that does not keep it (``not_on_kept_list``), a row whose pinned sha256 contradicts the file
      (``manifest_digest_mismatch``; expected and actual digests in the provenance), a merged export
      (``merged_version``), no licence evidence (``unverified_edition``).
    * ``strict``: a JSON that is not a loadable version file (other than a manifest) raises ValueError.
    * ``apply_profile=False``: numbering ``unknown`` instead of Sefaria's (no Sefaria-to-MT table); licence,
      tier and distribution are decided exactly as with it."""
    d = Path(directory)
    if not d.is_dir():
        raise FileNotFoundError(str(d))
    ev = _Evidence(override=(d, Path(manifest_path)) if manifest_path else None)
    chain_d = ev.chain(d)
    primary = chain_d[0] if chain_d else None
    man = primary.manifest if primary is not None else Manifest()
    rep = LoadReport(directory=R.safe_name(Path(os.path.abspath(str(d))).name), manifest=man, recursive=recursive)
    rep.local_directory = os.path.abspath(str(d))
    own_manifest = next((c.manifest.path for c in chain_d if _same_file(c.folder, d)), None)
    paths, rep.other_files = discover_json(d, recursive=recursive)
    found = [_read_found(p, d, own_manifest, ev.reader) for p in paths]
    rep.json_files = [f.rel for f in found]
    versions = [f for f in found if f.problem is None]
    rep.version_files = [f.rel for f in versions]
    for f in found:
        if f.problem is not None:
            if strict and f.problem not in (_SKIP_MANIFEST, _SKIP_NESTED_MANIFEST):
                raise ValueError("%s is not a Sefaria version file: %s" % (f.rel, f.problem))
            rep.skipped.append({"path": f.rel, "reason": f.problem})
    seen: Dict[str, int] = {}
    loaded_rows: set = set()
    infos: Dict[str, Dict[str, Any]] = {}
    for f in versions:
        a = ev.assess(f.path, f.sha256, d)
        for ctx in a["chain"]:
            infos.setdefault(os.path.normcase(str(ctx.manifest.path)), _manifest_info(ctx, a["ev_root"]))
        try:
            rec = _record_from_json(f.path, f.data_bytes, f.data, manifest_licence=None,
                                    licence=licence, tier=tier, record_id=None, numbering=R.NUMBERING_SEFARIA,
                                    known=known, manifest_labels=a["labels"], force_reasons=a["reasons"],
                                    provenance=a["prov"], input_root=a["ev_root"], apply_profile=apply_profile)
        except (ValueError, OSError, TypeError) as exc:
            if strict:
                raise
            rep.load_errors.append({"path": f.rel, "reason": R.scrub_paths("%s: %s" % (type(exc).__name__, exc))})
            continue
        if rec.id in seen:
            seen[rec.id] += 1
            rec.id = "%s--%s" % (rec.id, _slugify(re.sub(r"\.json$", "", a["rel"], flags=re.I)))
        else:
            seen[rec.id] = 1
        for e in a["entries"]:
            if e.get("decision") == "left out":
                rep.not_kept_files.append({"path": a["rel"], "row": e["row"], "section": e["section"],
                                           "manifest": e["manifest"]})
            for mm in e.get("digest_mismatch") or []:
                rep.sha256_mismatches.append({"path": a["rel"], "row": mm["row"], "manifest": mm["manifest"],
                                              "manifest_sha256": mm["expected_sha256"], "file_sha256": mm["actual_sha256"]})
        prim = a["entries"][0] if a["entries"] else None
        if prim is not None and prim.get("row") is not None:
            loaded_rows.add(prim["row"])
            rep.matches.append({"record_id": rec.id, "relative_path": a["rel"], "row_index": prim["row"],
                                "section": prim["section"], "kept": prim["kept"], "matched_by": prim["matched_by"],
                                "manifest_path_value": prim["path_value"]})
            if prim["matched_by"] not in (_MATCH_EXACT,):
                rec.notes.append("licence manifest row %d matched by %s (%r)" % (prim["row"], prim["matched_by"],
                                                                                prim["path_value"]))
        else:
            rep.unmatched_files.append(a["rel"])
            if primary is not None:
                rec.notes.append("not listed in the licence manifest; the other labels decide"
                                 if not man.has_kept_list else
                                 "not on the licence manifest's kept list: local_only")
        rep.records.append(rec)
    rep.manifests = [infos[k] for k in sorted(infos, key=lambda k: (infos[k]["folder"].count("/"), infos[k]["folder"]))]
    if primary is not None:
        rep.evidence_root = "the topmost licence manifest's folder (%s)" % R.safe_name(primary.folder.name)
        prefix = norm_relpath(_relative(d, primary.folder)) if not _same_file(d, primary.folder) else ""
        applied = primary.applied_rows()
        conflict_rows = {c["row"] for lst in primary.conflicts.values() for c in lst}
        amb_rows = {a["row"]: a for a in primary.ambiguous}
        scope: List[int] = []
        for row in man.rows:
            fi = applied.get(row.index)
            if fi is not None:
                in_scope = not prefix or primary.files[fi].key == prefix or primary.files[fi].key.startswith(prefix + "/")
            else:
                in_scope = _in_scope(row, prefix)
            if in_scope:
                scope.append(row.index)
        rep.row_scope = scope if prefix else None
        for ri in scope:
            if ri in loaded_rows:
                continue
            row = man.rows[ri]
            if ri in applied:
                reason = "matched a version file that was not loaded (%s)" % primary.files[applied[ri]].rel
            elif ri in conflict_rows:
                reason = "sha256 differs from the file(s) it names (manifest_digest_mismatch)"
            elif ri in amb_rows:
                reason = "ambiguous: %s" % (amb_rows[ri].get("reason") or "several files match (%s)" % amb_rows[ri]["pass"])
            else:
                reason = "no version file matched"
            rep.unmatched_rows.append(dict(_row_dict(row), reason=reason))
        rep.ambiguous = [a for a in primary.ambiguous if a["row"] in set(scope)]
    else:
        rep.evidence_root = "the folder imported (no licence manifest at or above it)"
    if rep.records:
        # Non-version JSON skipped are named; manifest problems and failed version files only counted (they
        # may name a local-only file, and this note can travel with an open record): see the LoadReport.
        extra = ["skipped: %s (%s)" % (s["path"], s["reason"]) for s in rep.skipped
                 if s["reason"] not in (_SKIP_MANIFEST, _SKIP_NESTED_MANIFEST)]
        if man.problems:
            extra.append("licence manifest: %d problem(s) (sefaria.load_report(...).manifest.problems)"
                         % len(man.problems))
        if rep.load_errors:
            extra.append("%d version file(s) failed to load (sefaria.load_report(...).load_errors)"
                         % len(rep.load_errors))
        rep.records[0].notes.extend(extra)
    return rep


def load_dir(directory: Union[str, Path], licence: Optional[str] = None, tier: Optional[int] = None,
             strict: bool = False, known: Optional[Sequence[Mapping[str, Any]]] = None, *,
             recursive: bool = True, apply_profile: bool = True) -> List[R.VersionRecord]:
    """Every Sefaria version file under a directory (recursively; ``recursive=False`` reads the top level
    only) -> one record each.  ``load_report`` gives the same records with the full report (skipped JSON,
    manifest matches, unmatched rows and files, coverage); here the skipped files and manifest problems are
    listed in the first record's notes."""
    return load_report(directory, licence=licence, tier=tier, strict=strict, known=known,
                       recursive=recursive, apply_profile=apply_profile).records


def load_file(path: Union[str, Path], manifest_licence: Optional[str] = None, licence: Optional[str] = None,
              tier: Optional[int] = None, record_id: Optional[str] = None,
              numbering: str = R.NUMBERING_SEFARIA,
              known: Optional[Sequence[Mapping[str, Any]]] = None, *,
              apply_profile: bool = True) -> R.VersionRecord:
    """One Sefaria version file -> one record (raises ValueError when ``version_file_problem`` says it is not
    a version file).  The licence manifests in its folder and above it apply exactly as for a directory
    import (``manifest_chain``; each matched over every version file below its own folder), so the record's
    licence, distribution and provenance do not depend on the entry point.  ``known``: the table of known
    editions / labels (default: the vendored one; ``()`` for none).  ``manifest_licence`` and ``licence``
    (caller) are restriction-only labels: they can make the record stricter, never more open."""
    p = Path(path)
    data_bytes = p.read_bytes()
    j = json.loads(data_bytes.decode("utf-8-sig"))
    ev = _Evidence()
    a = ev.assess(p, hashlib.sha256(data_bytes).hexdigest(), p.parent)
    return _record_from_json(p, data_bytes, j, manifest_licence=manifest_licence, licence=licence, tier=tier,
                             record_id=record_id, numbering=numbering, known=known, manifest_labels=a["labels"],
                             force_reasons=a["reasons"], provenance=a["prov"], input_root=a["ev_root"],
                             apply_profile=apply_profile)


def _manifests_above(p: Path, levels: int = 8) -> List[Path]:
    """Licence manifests in the file's folder and up to ``levels - 1`` folders above, nearest first
    (kept for callers; the loaders use ``manifest_chain``)."""
    out: List[Path] = []
    d = p.parent
    for _ in range(levels):
        m = find_manifest(d)
        if m is not None:
            out.append(m)
        if d.parent == d:
            break
        d = d.parent
    return out


def load_path(path: Union[str, Path], **kw: Any) -> List[R.VersionRecord]:
    """A directory (all version files, recursively) or one file (``load_file``).  Either way every licence
    manifest at or above each file up to the evidence stop applies (``manifest_chain``)."""
    p = Path(path)
    if p.is_dir():
        return load_dir(p, **{k: v for k, v in kw.items()
                              if k in ("licence", "tier", "strict", "known", "recursive", "apply_profile")})
    return [load_file(p, **{k: v for k, v in kw.items()
                            if k in ("manifest_licence", "licence", "tier", "record_id", "numbering", "known",
                                     "apply_profile")})]


def licence_summary(records: Iterable[R.VersionRecord]) -> Dict[str, Any]:
    """Counts of open / local_only records and, per record, the labels seen and the winner."""
    recs = list(records)
    return {
        "open": sum(1 for r in recs if r.distribution == R.DISTRIBUTION_OPEN),
        "local_only": sum(1 for r in recs if r.distribution != R.DISTRIBUTION_OPEN),
        "records": [{"id": r.id, "file": r.edition.get("file"), "relative_path": r.edition.get("relative_path"),
                     "licence": r.licence, "distribution": r.distribution,
                     "labels_seen": [(d.get("source"), d.get("licence"))
                                     for d in r.licence_decision.get("labels_seen", [])],
                     "winner": r.licence_decision.get("winner"), "flags": r.licence_decision.get("flags", [])}
                    for r in recs],
    }
