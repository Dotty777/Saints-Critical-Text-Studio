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

Manifests fail closed.  A PRESENT manifest that cannot be read or trusted (unreadable bytes, not JSON / UTF-8,
a key given twice in one object, an invalid shape: ``Manifest.invalid``) makes every version file below its
folder ``local_only`` (``registry.RIGHTS_MANIFEST_INVALID``), with the manifest's name, digest and the reasons
in the record's provenance and ``LoadReport.invalid_manifests`` -- the same for the file and the folder entry
points.  The chain is the union of the manifests above the file as supplied AND above its resolved location
(a symlink or Windows junction; such entries say ``reached_through``), so a link into another tree cannot
shed that tree's manifests, and both paths are checked for quarantine markers.  Every further row naming a
file another row already matched (a second, restrictive or excluding row) and every manifest-level licence
field (``{"licence": ..., "files": [...]}``, ``default_licence``, restrictive text in another rights field)
only ever restricts; such rows are listed in ``LoadReport.contradicting_rows`` and make the coverage
incomplete.  A further row names a file by its path, path tail or sha256 -- by a file name or title +
versionTitle only when its own path is a bare file name (or absent) and exactly one file bears it -- so a row
whose multi-segment path names another, absent file never closes a file sharing its name ('Mikraot
Gedolot.json').  Several manifests in one folder (``LICENCE_MANIFEST.json`` beside ``LICENSE_MANIFEST.json``, or
case variants such as ``licence_manifest.json``: ``find_manifests``) all apply -- an unreadable, empty or too
deeply nested one is invalid -- and are listed in ``LoadReport.several_manifests`` (coverage incomplete).
Known schemas (review round 5, repair 5): a version file, a manifest row that can open its file and a manifest's
top level must keep to the keys and value forms of the real inputs (``VERSION_FILE_SCHEMA``,
``MANIFEST_ROW_SCHEMA``, ``MANIFEST_TOP_SCHEMA``; ``exports.schema_findings``).  Keys are compared exactly, case
included: 'License', 'licence', 'Text', 'Versions', 'versionStatus', 'licenseVetted', 'rights', 'notes', a
'reason' in a kept row ... are unknown keys.  Another value form (a status other than 'locked', an object where a
label belongs, a number where a text belongs), a duplicate key and nesting deeper than
``exports.SCHEMA_MAX_DEPTH`` close too.  A version file outside its schema is local-only (``licence_label``); a
row outside the row schema closes the file it names (``manifest_unreadable_or_invalid``); a top level outside its
schema makes the whole manifest invalid (every file below its folder is local-only).  A row left out closes its
file anyway, so its other fields ('reason': 'NonCommercial') are not checked.  Only the version file's ``text``
(exactly that key) is data, not metadata.  The schemas only ever close: everything they accept is still judged
by the rules below.  Review round 6: every string a schema accepts is either a controlled value (an enumerated
value; a strict pattern: a row's sha256, a path ending in '.json' with no URL, control or Windows-forbidden
character, ``_PATH_FORM``) or judged (a licence label in full, any other string as free text -- a path, a key naming
a file and a ``schema`` node's 'heTitle' / 'enTitle' / 'key' included); every section and container a manifest's
top-level schema accepts is read, and a manifest holding rows in one the reader does not read beside the ones it
reads ('files' beside 'kept', 'entries' beside 'files', 'files': {'excluded': ...} beside 'kept') is invalid; a
row's status fields ('status', 'decision', 'kept', 'include' ...) must all say kept for the row to open its file
(the first field never wins).  Review round 7 (the consumed-node rule): every object, list and value of a licence
manifest must be read by ``_read_manifest_rows`` -- a row inside a row, a 'kept' / 'excluded' section or a path
inside a row (whatever in a row could name a file of its own: ``_could_name_a_file``), a row list inside a licence
object or a section nobody reads makes the manifest invalid, with a reason naming the file, the JSON path, the rule
and the owner's remedy (``_Consumed``, ``_unread_problem``); any other object or list in a row is read by the row's
judge (restriction only, for the row's own file); a version file needs no such pass, since every one of its fields
but ``text`` is judged.  A row the matcher cannot tie to one file but that still names it
-- the same title + versionTitle at another path, a 'Title (versionTitle)' text, a path with escapes or invisible
characters -- restricts that file (``match_manifest``, ``secondary``).

Other fields of a version file (``versionNotes`` ..., nested objects included) and of a manifest row (every
field but its digest fields) restrict, never open, the record (``_value_restrictions``):

* a licence label nested at any depth (``{"source": {"license": "CC BY-NC 4.0"}}``, ``{"rights": {"License":
  ...}}``) is judged in full -- restricted or unknown closes; an open one in a version file is kept as a
  restriction-only label, so the most restrictive label still wins;
* other text in a rights field ('licence_notes', 'rights', 'terms', 'copyright', 'usage', an auxiliary
  'licence_url') closes when ``exports.licence_verdict`` calls it restricted, free text elsewhere ('title',
  'description', 'source') when it states an explicit restriction (``exports.explicit_restriction``); a URL
  outside a licence field is judged on its path, query and fragment, as written and percent-decoded
  (``exports.judged_forms``), never its host, so a deed path such as '/licenses/by-nc/4.0/' closes and a host
  such as 'archives.nd.edu' states nothing (a top-level version-file string is also judged as written, as
  before);
* a permission listed under a restriction key (``"limitations": ["commercial use"]``), a key stating a
  restriction and a yes / no flag stating one (``exports.flag_restriction``: ``"noncommercial": true``,
  ``"commercial_use": false`` or ``0``, ``{"commercial_use": {"allowed": false}}``, ``[{"type": "commercial",
  "allowed": false}]``) close too; a state of the work (``"modified": false``) and a number below a count key
  ('counts', 'stats') are not permissions.

A licence field in another case or spelling ('License', 'LICENSE', 'licence') is a restriction-only label judged
in full (an unknown label closes too), and licence fields that disagree make the record local-only.  In a manifest
row a URL in a licence field is a label like any other (a Creative Commons NC / ND deed URL is restricted, any
other URL unknown: no URL opens a record); a URL in an auxiliary licence field ('license_url', 'licence_link')
beside the row's licence is restriction only.  At the manifest's top level a licence field's URL beside a licence
label (``{"license": {"name": ..., "url": ...}}``) is judged on its path; a URL that is the field's only text is
judged in full; flags, keys and free text stating a restriction there restrict every file below the manifest.
The quarantine markers are checked on the path as found and its absolute form with '..' kept
(``exports.gate_paths``), each as supplied and resolved.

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
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

from ..exports import (SCHEMA_BOOL, SCHEMA_COUNT, SCHEMA_DATA, SCHEMA_LABEL, SCHEMA_NUMBER, SCHEMA_OPEN_URL,
                       SCHEMA_TEXT, SCHEMA_URL, schema_any, schema_enum, schema_findings, schema_list, schema_map,
                       schema_pattern, schema_problem, schema_ref)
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
#: The form of a file path in a manifest (review round 6: a controlled value, for a path field and a key naming a
#: file): a path ending in '.json' (any case; relative or absolute, '/' or '\\' separated, spaces and commas allowed:
#: 'Tanakh\\Targum\\Onkelos\\...\\Sifsei Chachomim Chumash, Metsudah Publications, 2009.json'), with no control
#: character, no character Windows forbids in a name ('<', '>', '"', '|', '?', '*') and no URL ('://').  Its text is
#: judged as free text as well (``_row_restrictions``, ``_key_name_restrictions``).
_PATH_FORM = r"(?i)(?!.*://)[^\x00-\x1f\x7f<>\"|?*]*[^\x00-\x1f\x7f<>\"|?*/\\]\.json"
_PATH_RE = re.compile(_PATH_FORM)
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
    """The licence label a manifest field holds: a non-empty string (a URL included: ``exports.licence_verdict``
    calls a Creative Commons NC / ND deed URL restricted and any other URL unknown, so a URL never opens a
    record), or the first label field of a licence object; else None."""
    if isinstance(v, str):
        s = v.strip()
        return s or None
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
    """``[(field, label)]``: every licence label of a row, preferred fields first.  A URL in an auxiliary
    '*licen*' field (``licence_url``, ``license_link``, ``source_license``: not one of ``LICENCE_KEYS``) is no label
    here: it accompanies the row's licence and is judged restriction only (``_row_restrictions``: an NC / ND deed
    path closes the record, any other URL adds nothing).  Since review round 5, repair 5 such a field, and a
    licence field spelt in another case ('License'), is outside the known row schema (``MANIFEST_ROW_SCHEMA``,
    keys compared exactly), so a row that can open its file and holds one closes that file whatever it says."""
    from ..exports import is_url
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
        if lab and not is_url(lab):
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
    """The row's kept / left-out status from EVERY status field it holds (``_STATUS_KEYS``, any case): True only when
    each of them says kept; False when any says left out (review round 6: fields that disagree -- 'status': 'kept'
    with 'decision': 'excluded' -- leave the file out; the first field never wins); None when none states one."""
    seen: List[bool] = []
    for k, v in row.items():
        if str(k).lower() not in _STATUS_KEYS:
            continue
        if isinstance(v, bool):
            seen.append(v)
        elif isinstance(v, str):
            w = v.strip().lower()
            if w in _KEPT_WORDS:
                seen.append(True)
            elif w in _EXCLUDED_WORDS:
                seen.append(False)
    return all(seen) if seen else None


#: Row / manifest fields whose text can state a restriction besides the licence fields (judged restriction only:
#: an explicit restriction, or an open licence with a negation / condition, closes; nothing here opens).
_RIGHTS_FIELD_RE = re.compile(r"licen[cs]|rights|copyright|terms|usage|permission|restrict|condition|note|comment"
                              r"|reason|remark", re.I)
#: Manifest-level fields that state the licence of every file below the manifest (judged in full, restriction
#: only: an unknown label closes too).
_MANIFEST_LICENCE_KEYS = frozenset(LICENCE_KEYS) | {
    "default_licence", "default_license", "licence_default", "license_default", "global_licence", "global_license",
    "manifest_licence", "manifest_license", "all_licence", "all_license", "common_licence", "common_license",
    "licences", "licenses", "default_licences", "default_licenses", "all_licences", "all_licenses"}
#: The plural manifest-level licence keys: a summary of the files' labels (an open label there adds nothing).
_MANIFEST_SUMMARY_KEYS = frozenset({"licences", "licenses", "default_licences", "default_licenses", "all_licences",
                                    "all_licenses"})


def _strings_in(v: Any) -> List[str]:
    """Every non-empty string in a JSON value (any depth), URLs included."""
    out: List[str] = []
    stack: List[Any] = [v]
    while stack:
        x = stack.pop()
        if isinstance(x, str):
            t = x.strip()
            if t:
                out.append(t)
        elif isinstance(x, Mapping):
            stack.extend(reversed(list(x.values())))
        elif isinstance(x, (list, tuple)):
            stack.extend(reversed(list(x)))
    return out


def _flag_and_key_restrictions(field: str, v: Any, *, label_keys: bool,
                                primary: bool = False) -> List[Tuple[str, str]]:
    """``[(where, text)]``: the restrictions stated by the field ``(field, v)`` itself -- a yes / no flag
    (``exports.flag_restriction``: ``"noncommercial": true``, ``"commercial_use": false`` or ``0``) or a field name
    stating an explicit restriction (``exports.key_restriction``) -- and by flags and mapping keys anywhere inside
    ``v`` (``label_keys``: ``v`` is a rights field's value, so its keys are judged like labels).  Directly below a
    licence field (``primary``) or a nested key naming a licence (``_names_licence``: ``{"source": {"licenseName":
    {...}}}``) a key that is no label field can only be a label: it is judged like a label whatever it holds
    (``{"license": {"CC BY-NC 4.0": ""}}``; ``exports.key_restriction(any_value=True)``).  A generic flag ('allowed',
    'permitted') is read with the key above it and its descriptor siblings (``"commercial_use": {"allowed":
    false}``, ``{"type": "commercial", "allowed": false}``); a number below a count key ('counts', 'stats',
    'excluded_by_reason') is a count, not a flag, and does not make its key a restriction.  Judged restriction
    only."""
    from ..exports import counting_key, descriptor_words, flag_restriction, key_restriction
    out: List[Tuple[str, str]] = []
    t = flag_restriction(field, v)
    if t:
        out.append((field, t))
    kr = key_restriction(field, v)
    if kr:
        out.append(("%s (key)" % field, kr))
    stack: List[Tuple[str, Any, str, bool, bool]] = [(field, v, field, counting_key(field), primary)]
    while stack:
        where, x, xkey, counting, prim = stack.pop()
        if isinstance(x, Mapping):
            siblings = descriptor_words(x)
            for k, y in x.items():
                ks = str(k)
                sub = "%s.%s" % (where, ks)
                t = flag_restriction(ks, y, parent=xkey, siblings=siblings, counting=counting)
                if t:
                    out.append((sub, t))
                any_value = prim and _licence_key_name(ks) not in _LICENCE_LABEL_FIELDS
                kr = key_restriction(ks, y, label=label_keys or prim, counting=counting, any_value=any_value)
                if kr:
                    out.append(("%s (key)" % sub, kr))
                stack.append((sub, y, ks, counting or counting_key(ks), _names_licence(ks)))
        elif isinstance(x, (list, tuple)):
            stack.extend(("%s[%d]" % (where, i), y, xkey, counting, prim) for i, y in enumerate(x))
    return out


#: A nested key naming a licence label, judged in full wherever it sits (compared after a camelCase split and
#: ``exports.normalise_licence``: ``_licence_key_name``): 'license' / 'licence' in any case or spelling, their
#: plurals, '... label / name / id / type' ('licenseType', 'licence_label', 'LicenseName'), 'spdx'.
_NESTED_LICENCE_NAMES = frozenset({"license", "licence", "licenses", "licences", "license label", "licence label",
                                   "license name", "licence name", "license id", "licence id", "license type",
                                   "licence type", "spdx"})
#: Inside a licence value that is an object: the fields naming the licence.
_LICENCE_LABEL_FIELDS = frozenset({"id", "name", "spdx", "label", "licence", "license", "title", "code"})
#: Inside a licence value that is an object: fields that accompany a label (a link, a note, a holder, a version
#: ...: ``exports.licence_aux_field``, whole words of the key, never a substring), judged restriction only, and only
#: when the same object holds a label field with a label.  Any other field there (a part of the text: 'glosses',
#: 'all', 'default', 'text', 'verse_text') keys a licence of its own and is judged in full (as in the pack).
#: A key holding 'licence' / 'license' in any spelling: an object below it is a licence object (``_licence_object``).
_LICENCE_WORD_RE = re.compile(r"licen[cs]", re.I)


def _licence_object(key: Any, value: Any) -> bool:
    """True for an object below a key holding 'licence' / 'license' that is not a count key ('license_terms':
    {"all": ...}; not 'licence_counts': {"CC BY": 4}): its fields are judged as a licence object's
    (``_value_restrictions``)."""
    from ..exports import counting_key
    return isinstance(value, Mapping) and _LICENCE_WORD_RE.search(str(key)) is not None and not counting_key(key)
#: A nested key whose value states rights, judged restriction only (as in the pack); 'note' / 'comment' are not
#: included, so ``versionNotes`` and other notes keep the free-text rule.
_NESTED_RIGHTS_RE = re.compile(r"licen[cs]|rights|copyright|terms|usage|permission|restrict|condition", re.I)


def _licence_key_name(key: Any) -> str:
    """A key as compared with ``_NESTED_LICENCE_NAMES`` / ``_LICENCE_LABEL_FIELDS``: camelCase split, then
    ``exports.normalise_licence`` ('licenseType' -> 'license type', 'Licence_Label' -> 'licence label')."""
    from ..exports import normalise_licence
    return normalise_licence(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(key)))


def _names_licence(key: Any) -> bool:
    """True when a key names a licence label ('license', 'License', 'licenseType', 'licence_label', 'spdx' ...:
    ``_NESTED_LICENCE_NAMES``)."""
    return _licence_key_name(key) in _NESTED_LICENCE_NAMES


def _value_restrictions(field: str, value: Any, *, context: str, skip: Iterable[str] = (),
                        top_full: bool = False, html: bool = False
                        ) -> Tuple[List[Tuple[str, str]], List[Tuple[str, str]]]:
    """``(closing, open_labels)``: ``(where, text)`` pairs from every string of ``value`` (any depth), each judged in
    the context it sits in.

    ``context`` is the field's own: ``'licence'`` (a licence field), ``'rights'`` (a rights field: licence notes,
    terms, copyright, conditions, an auxiliary ``licence_url`` ...) or ``'text'`` (free text: a title, description,
    source, a version file's ``schema`` node titles and keys: review round 6).  Below it, a key naming a
    licence (``_names_licence``: 'license', 'License', 'licenseType', 'licence_label' ...), and a key holding
    'licence' / 'license' whose value is an object (``"license_terms": {"all": ...}``), switches to ``'licence'``;
    inside a licence object that holds a label field, the fields that accompany the label
    (``exports.licence_aux_field``: whole words such as 'url', 'note', 'holder', 'version'; a recognised open
    licence URL in such a field, label or not) are ``'rights'``, and every other field (a label field, a licence
    name, a part of the text keying a licence of its own: ``{"licenses": {"glosses": "unknown"}}``) stays
    ``'licence'``; a rights key
    (``_NESTED_RIGHTS_RE``) below free text switches to ``'rights'``.  A string is judged

    * in ``'licence'``: in full (``exports.licence_verdict``): restricted or unknown -> ``closing``, open ->
      ``open_labels``; a number or boolean there -> ``closing`` as 'unknown'; a URL there is judged in full too when
      the licence value holds nothing but URLs (``{"license": "https://..."}``: an NC / ND deed is restricted, any
      other URL unknown), and beside a label (``["CC BY 4.0", "<its deed URL>"]``) accompanies it and is judged as in
      ``'rights'``;
    * in ``'rights'``: ``closing`` when ``licence_verdict`` calls one of its ``exports.judged_forms`` restricted (a
      URL on its path, query and fragment, as written and percent-decoded, never its host);
    * in ``'text'``: ``closing`` when ``exports.explicit_restriction`` finds a restriction in one of its forms.

    A permission listed under a restriction key (``exports.listed_restriction``: 'limitations': ['commercial use'])
    closes in any context.  Strings in ``skip`` (a row's own licence labels, judged as evidence elsewhere) are not
    judged.  ``top_full``: a string that is the field's value, or an item of a list that is, is also judged as
    written (host included) by ``explicit_restriction``, as every version-file field was before.  ``html``: a
    string's HTML tags are taken apart first; the prose without its tags is judged as above, and each tag attribute
    value (``_TAG_ATTR``: href, src, title, alt, cite, data-*) as a string of its own that is never top-level text,
    so a link in ``versionNotes`` is judged on its deed tokens only, as a link anywhere else ('/licenses/by-nc/4.0/'
    and a by-nc badge image close; a link to a copyright or terms page states nothing).
    Restriction only: nothing here can establish a licence."""
    from ..exports import (LICENCE_OPEN, LICENCE_RESTRICTED, counting_key, explicit_restriction, is_url,
                           judged_forms, licence_aux_field, licence_verdict, listed_restriction, open_licence_url)
    skip = set(skip)
    closing: List[Tuple[str, str]] = []
    open_labels: List[Tuple[str, str]] = []

    def urls_only(v: Any) -> bool:
        found = _strings_in(v)
        return bool(found) and all(is_url(t) for t in found)

    stack: List[Tuple[str, Any, str, str, bool, bool]] = [
        (field, value, context, field, True, context == "licence" and urls_only(value))]
    while stack:
        where, x, ctx, key, top, lone = stack.pop()
        if isinstance(x, Mapping):
            # a licence object holding a label field with a label ({"name": "CC0", "url": ...}): its fields that
            # accompany the label are rights text; without one ({"url": "<custom>"}) every field is a label
            labelled = any(_licence_key_name(kk) in _LICENCE_LABEL_FIELDS and isinstance(vv, str) and vv.strip()
                           for kk, vv in x.items())
            for k, y in reversed(list(x.items())):
                ks = str(k)
                kn = _licence_key_name(ks)
                sub_lone = False
                licence_object = _licence_object(ks, y)
                if ctx == "licence" and (kn in _LICENCE_LABEL_FIELDS or kn in _NESTED_LICENCE_NAMES):
                    c = "licence"
                    sub_lone = lone
                elif ctx == "licence" and (((labelled or (isinstance(y, str) and open_licence_url(y)))
                                            and licence_aux_field(ks)) or counting_key(ks)) and not licence_object:
                    # a field accompanying the label ('url', 'note', 'holder'; a link that is a recognised open
                    # licence URL, label or not: {"url": "<the CC0 deed>"}), a count
                    c = "rights"
                elif ctx == "licence" or kn in _NESTED_LICENCE_NAMES or licence_object:
                    c = "licence"                 # a part keying a licence of its own, or a licence object
                    sub_lone = urls_only(y)
                elif ctx == "text" and _NESTED_RIGHTS_RE.search(ks):
                    c = "rights"
                else:
                    c = ctx
                stack.append(("%s.%s" % (where, ks), y, c, ks, False, sub_lone))
        elif isinstance(x, (list, tuple)):
            # each item on its own: an object item of a licence list is a licence statement of its own, so a URL that
            # is its only label is judged in full, whatever another item says
            stack.extend(("%s[%d]" % (where, i), y, ctx, key, top,
                          urls_only(y) if (ctx == "licence" and isinstance(y, Mapping)) else lone)
                         for i, y in reversed(list(enumerate(x))))
        elif isinstance(x, str):
            # with ``html``: the prose with its tags removed is judged like any string; each tag attribute value
            # (href, src, title, alt ...) is judged on its own, never as written top-level text, so a link there is
            # judged on its deed tokens only ('/licenses/by-nc/4.0/', a by-nc badge), as a link anywhere else is
            pieces = [(x, top)] if not html else [(_TAG.sub(" ", x), top)] + [
                (a or b or c, False) for m in _TAG.finditer(x) for a, b, c in _TAG_ATTR.findall(m.group(0))]
            if html and x.strip() not in skip:
                closing.extend((where, t) for t in _raw_html_restrictions(x))
            for raw, ptop in pieces:
                s = raw.strip()
                if not s or s in skip:
                    continue
                listed = listed_restriction(key, s)
                if listed:
                    closing.append((where, listed))
                if top_full and ptop and explicit_restriction(s):
                    closing.append((where, s))
                    continue
                if ctx == "licence" and (lone or not is_url(s)):
                    (open_labels if licence_verdict(s)[0] == LICENCE_OPEN else closing).append((where, s))
                    continue
                for f in judged_forms(s):
                    if explicit_restriction(f) if ctx == "text" else licence_verdict(f)[0] == LICENCE_RESTRICTED:
                        closing.append((where, f))
                        break
        elif x is not None and ctx == "licence":
            closing.append((where, "unknown"))         # a number or boolean where a licence label belongs
    return closing, open_labels


def _row_restrictions(row: Mapping[str, Any]) -> List[Tuple[str, str]]:
    """``[(where, text)]``: what in a manifest row restricts its file besides the row's licence labels, judged
    restriction only, in every field but the path and digest fields (``_value_restrictions``): text in a licence or
    rights field (a ``licence_notes`` list, a ``terms`` / ``note`` / ``copyright`` field, a non-label field of a
    licence object, an auxiliary ``licence_url``) that ``exports.licence_verdict`` calls restricted, a URL there on
    its path; a licence label nested anywhere (``"source": {"license": ...}``) judged in full; free text in any other
    field (a title, ``description``, ``source``, ``derivatives``) stating an explicit restriction; a permission
    listed under a restriction key; and flags and keys stating a restriction in any field at any depth
    (``_flag_and_key_restrictions``: ``"noncommercial": true``, ``"commercial_use": false``).

    Only a digest field's string (64 hexadecimal digits under the row schema) is exempt.  Since review round 6 a path
    field's string is judged as free text too, like a title ('relative_path': 'CC BY-NC 4.0', 'target': 'NC/ND only,
    see terms', 'output': 'all rights reserved, do not share.json' close); no real path states a restriction.
    Independently of these rules, a row that can open its file must keep to the known row schema
    (``MANIFEST_ROW_SCHEMA``, checked in ``_make_row``): any other key, or another value form (a path field holding
    anything but a file path ending in '.json'), closes the file it names."""
    labels = {lab for _, lab in _row_licences(row)}
    out: List[Tuple[str, str]] = []
    for k, v in row.items():
        ks = str(k)
        kl = ks.lower()
        if kl in LICENCE_KEYS or _is_licence_field(ks) or _names_licence(ks) or _licence_object(ks, v):
            ctx = "licence"
        elif _RIGHTS_FIELD_RE.search(ks):
            ctx = "rights"
        else:
            ctx = "text"
        out.extend(_flag_and_key_restrictions(ks, v, label_keys=ctx != "text", primary=ctx == "licence"))
        if isinstance(v, str) and kl in _SHA_KEYS:
            continue                      # a digest (the schema admits 64 hexadecimal digits only)
        out.extend(_value_restrictions(ks, v, context=ctx, skip=labels)[0])
    return out


def _key_name_restrictions(name: str) -> List[Tuple[str, str]]:
    """``[(where, text)]``: a key naming a file (a row of ``{file: licence}`` or of a section / container object)
    that states an explicit restriction ('CC BY-NC 4.0.json', 'all rights reserved.json'), judged as free text like a
    path field (review round 6)."""
    from ..exports import explicit_restriction, judged_forms
    return [("(key)", f) for f in judged_forms(name) if explicit_restriction(f)][:1]


def _json_dup_hook(duplicates: List[str], *, fold: bool = True):
    """``object_pairs_hook`` recording keys given twice in one object (compared case-insensitively; with
    ``fold=False`` exactly as written, the keys ``json`` itself merges): ``json`` keeps only the last, so a
    restrictive licence or an exclusion could be silently overwritten."""
    def hook(pairs: List[Tuple[Any, Any]]) -> Dict[Any, Any]:
        out: Dict[Any, Any] = {}
        seen: set = set()
        for k, v in pairs:
            f = unicodedata.normalize("NFC", k).casefold() if fold and isinstance(k, str) else k
            if f in seen:
                duplicates.append(str(k))
            seen.add(f)
            out[k] = v
        return out
    return hook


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
    #: (field, text) of restrictive text in the row's other rights fields (``_row_restrictions``; restriction only)
    restrictions: Tuple[Tuple[str, str], ...] = ()
    #: Why the row's fields are outside the known row schema (``MANIFEST_ROW_SCHEMA``): a row that could open its
    #: file and holds an unknown key or value form closes the file it names (``registry.RIGHTS_MANIFEST_INVALID``).
    invalid: Tuple[str, ...] = ()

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
    'unreadable'.

    ``invalid`` lists why a PRESENT manifest cannot be trusted as licence evidence (unreadable bytes, not
    JSON / UTF-8, a top level that is not an object or a list, a section that is not a list or an object, a
    row that is neither an object nor a path, a row that names no file, a licence field that is not a label,
    no row at all and no recognised section -- an explicitly empty ``kept`` / ``files`` section is a valid
    statement).  Non-empty -> every record the manifest could govern (every version file below its
    folder) is ``local_only`` (``registry.RIGHTS_MANIFEST_INVALID``); a manifest never opens anything by
    failing to be read."""

    path: Optional[Path] = None
    rows: List[ManifestRow] = field(default_factory=list)
    shape: str = "none"
    has_kept_list: bool = False
    problems: List[str] = field(default_factory=list)
    sha256: Optional[str] = None
    invalid: List[str] = field(default_factory=list)
    #: (field, label) of manifest-level licence statements (``{"licence": ..., "files": [...]}``, a
    #: ``default_licence``, or restrictive text in another top-level rights field): applied to every version file
    #: below the manifest's folder as restriction-only labels.
    restrictions: List[Tuple[str, str]] = field(default_factory=list)
    #: (JSON path, text) of every text of the top level outside the rows ('note', 'source', a licence field, keys
    #: and texts inside them): a text naming a version file makes the manifest invalid (``_other_file_problem``,
    #: review round 9).
    top_texts: List[Tuple[str, str]] = field(default_factory=list)

    @property
    def found(self) -> bool:
        return self.path is not None

    @property
    def is_invalid(self) -> bool:
        return self.path is not None and bool(self.invalid)

    def kept_rows(self) -> List[ManifestRow]:
        return [r for r in self.rows if r.kept is True]

    def to_dict(self) -> Dict[str, Any]:
        return {"file": self.path.name if self.path else None, "sha256": self.sha256, "shape": self.shape,
                "has_kept_list": self.has_kept_list, "rows": len(self.rows), "kept_rows": len(self.kept_rows()),
                "rows_left_out": sum(1 for r in self.rows if r.kept is False), "problems": list(self.problems),
                "invalid": list(self.invalid), "manifest_level_labels": [lab for _, lab in self.restrictions]}


def find_manifests(directory: Union[str, Path]) -> List[Path]:
    """EVERY licence manifest directly in ``directory``: each entry whose name is ``LICENCE_MANIFEST.json`` or
    ``LICENSE_MANIFEST.json`` compared case-insensitively (``licence_manifest.json``, ``Licence_Manifest.json``
    ... on a case-sensitive file system), preferred first (``MANIFEST_NAMES`` order, the exact spelling before
    other cases, then by name).  Any entry of such a name counts as present -- also one that is not a regular
    file (a folder, a dangling link, an empty file): reading it then fails and that manifest is invalid (fail
    closed).  All of them apply (``manifest_chain``): a second manifest beside the first is never ignored."""
    d = Path(directory)
    if not d.is_dir():
        return []
    try:
        names = sorted(os.listdir(d))
    except OSError:
        return []
    out: List[Path] = []
    for n in MANIFEST_NAMES:
        hits = [m for m in names if m.lower() == n.lower()]
        hits.sort(key=lambda m: (m != n, m))
        out.extend(d / m for m in hits)
    return out


def find_manifest(directory: Union[str, Path]) -> Optional[Path]:
    """The preferred licence manifest directly in ``directory`` (``find_manifests``' first), or None.  Every
    other manifest-named entry in the folder applies too (``manifest_chain`` reads them all)."""
    found = find_manifests(directory)
    return found[0] if found else None



# -- the known schemas of a licence manifest and a version file (review round 5, repair 5) -----------------------------
#
# Provenance.  The version-file schema is built from real files (the Sefaria version files of the research corpus and
# the owner's Targum folder as simulated, Dec 2026).  The manifest schemas follow the owner's LICENCE_MANIFEST.json AS
# SIMULATED (``build_owner_sim.py``: top level 'generated', 'source', 'counts', 'kept', 'excluded'; rows 'title',
# 'versionTitle', 'relative_path', 'sha256', 'license', and 'reason' in left-out rows) plus the documented key tables
# above; the simulation's field names are a guess and are UNVERIFIED against the owner's real manifest, so any other
# key there closes every file below it until the owner confirms the real keys (owner decision 13).  Keys are compared
# exactly, case included (``exports.schema_findings``).  The schemas only close, and every string they accept is
# either a controlled value (an enumerated value, a strict pattern such as a path ending in '.json' or a sha256) or
# judged (a licence label in full; titles, paths, notes and node titles as free text: ``_row_licences``,
# ``_row_restrictions``, ``_file_restrictions`` ...); every section and container they accept is read (review round
# 6, ``_read_manifest_rows``).

#: A licence object in a manifest ({"id": "Public Domain"}, {"name": "CC0", "url": "<the CC0 deed>"}): its label
#: fields, and a link only when it is an allow-listed open licence URL (``exports.open_licence_url``).
_LICENCE_OBJECT_SCHEMA = schema_map(dict({k: SCHEMA_LABEL for k in sorted(_LICENCE_LABEL_FIELDS)}, url=SCHEMA_OPEN_URL))
_ROW_LICENCE_SCHEMA = schema_any(SCHEMA_LABEL, _LICENCE_OBJECT_SCHEMA)
#: A row's kept / left-out status, as the manifest reader acts on it (``_row_kept``).
_ROW_STATUS_SCHEMA = schema_any(SCHEMA_BOOL, schema_enum(*sorted(_KEPT_WORDS | _EXCLUDED_WORDS)))
#: A row of a licence manifest that can open its file: a path (``PATH_KEYS``: a file path ending in '.json',
#: ``_PATH_FORM``), a licence label or licence object (``LICENCE_KEYS``), a sha256 (64 hexadecimal digits), a title and
#: versionTitle (free text), a kept status (``_STATUS_KEYS``; every one the row holds must say kept, ``_row_kept``).
#: Each string it accepts is either such a controlled value or judged (labels in full, paths and titles as free
#: text, ``_row_restrictions``).  A row left out ('excluded' section, or a left-out status) closes its file whatever
#: it holds, so its other fields ('reason': 'NonCommercial') are not checked; in any other row, 'reason', 'notes' or
#: any other key closes the file.
MANIFEST_ROW_SCHEMA = schema_map(dict(
    {k: schema_pattern(_PATH_FORM) for k in PATH_KEYS},
    **{k: _ROW_LICENCE_SCHEMA for k in LICENCE_KEYS},
    **{k: schema_pattern(r"[0-9A-Fa-f]{64}") for k in _SHA_KEYS},
    **{k: SCHEMA_TEXT for k in _TITLE_KEYS + ("versionTitle", "version_title", "version")},  # ``_VTITLE_KEYS``
    **{k: _ROW_STATUS_SCHEMA for k in _STATUS_KEYS}))
#: A key naming a file (a row of ``{file: licence}``, a key of a section or container object): the path form.
_FILE_KEY_PATTERN = _PATH_FORM
#: A section ('kept', 'excluded' ...): a list of rows or an object of file -> row (each row checked on its own).
_SECTION_SCHEMA = schema_any(schema_list(SCHEMA_DATA), schema_map(keys=_FILE_KEY_PATTERN, values=SCHEMA_DATA))
#: A container ('files', 'entries' ...): a list of rows, an object of file -> row, or an object of sections.
_CONTAINER_SCHEMA = schema_any(schema_list(SCHEMA_DATA), schema_map(keys=_FILE_KEY_PATTERN, values=SCHEMA_DATA),
                               schema_map({k: _SECTION_SCHEMA for k in KEPT_SECTIONS + EXCLUDED_SECTIONS}))
#: A manifest-level licence statement (restriction only): a label, a licence object, a list of them, or a summary of
#: labels with their counts ({"licenses": {"Public Domain": 38}}).
_MANIFEST_LICENCE_SCHEMA = schema_any(SCHEMA_LABEL, _LICENCE_OBJECT_SCHEMA,
                                      schema_list(schema_any(SCHEMA_LABEL, _LICENCE_OBJECT_SCHEMA)),
                                      schema_map(keys=r"(?s).+", values=SCHEMA_COUNT))
#: The top level of a licence manifest (an object): sections, containers, manifest-level licence fields, rows keyed by
#: file name (the ``{file: licence}`` shape only), and the descriptive fields of the owner's manifest ('generated',
#: 'generated_by', 'source', 'note': free text; 'counts' of the sections).
MANIFEST_TOP_SCHEMA = schema_map(dict(
    {k: _SECTION_SCHEMA for k in KEPT_SECTIONS + EXCLUDED_SECTIONS},
    **{k: _CONTAINER_SCHEMA for k in _CONTAINER_KEYS},
    **{k: _MANIFEST_LICENCE_SCHEMA for k in sorted(_MANIFEST_LICENCE_KEYS)},
    generated=SCHEMA_TEXT, generated_by=SCHEMA_TEXT, source=SCHEMA_TEXT, note=SCHEMA_TEXT,
    counts=schema_map({k: SCHEMA_COUNT for k in KEPT_SECTIONS + EXCLUDED_SECTIONS})),
    keys=_FILE_KEY_PATTERN, values=SCHEMA_DATA)


def _manifest_schema_problem(data: Any, shape: str, name: str) -> Optional[str]:
    """Why a manifest's top level is outside ``MANIFEST_TOP_SCHEMA``, or None.  Also outside it: a top-level key naming
    a file beside a kept list or a container (the reader would not read it as a row), and a container object that
    mixes sections with keys naming files."""
    if not isinstance(data, Mapping):
        return None                        # a list of rows: each row is checked on its own (``_make_row``)
    found = schema_findings(data, MANIFEST_TOP_SCHEMA)
    sections = set(KEPT_SECTIONS) | set(EXCLUDED_SECTIONS)
    if shape != "name-licence":
        found.extend("%s: a key naming a file beside the manifest's %s (it would not be read as a row)"
                     % (k, "kept list" if shape == "kept-list" else "rows") for k in data
                     if str(k).lower().endswith(".json"))
    for k in _CONTAINER_KEYS:
        v = data.get(k)
        if isinstance(v, Mapping) and any(kk in sections for kk in v) and any(kk not in sections for kk in v):
            found.append("%s: an object mixing sections with keys naming files" % k)
    return R.scrub_paths(schema_problem(found, name, _TOP_REMEDY)) if found else None


def _manifest_shape_problems(data: Any, rows: Sequence[ManifestRow], name: str) -> List[str]:
    """Why a parsed manifest's shape cannot be trusted (``Manifest.invalid``): see ``Manifest``."""
    out: List[str] = []
    section_keys = set(KEPT_SECTIONS) | set(EXCLUDED_SECTIONS) | set(_CONTAINER_KEYS)

    def check_sections(obj: Mapping[str, Any], where: str) -> None:
        for k, v in obj.items():
            if str(k).lower() in section_keys and not isinstance(v, (list, dict)):
                out.append("%s%s: section %r holds a JSON %s, not a list or an object"
                           % (name, where, str(k), type(v).__name__))
            elif str(k).lower() in _CONTAINER_KEYS and isinstance(v, dict) and not where:
                check_sections(v, ".%s" % k)

    if isinstance(data, dict):
        check_sections(data, "")
    for r in rows:
        if not isinstance(r.raw, (dict, str)):
            out.append("%s %s is a JSON %s, not an object or a file path" % (name, r.describe(), type(r.raw).__name__))
            continue
        names_file = any(str(v).strip() for _, v in r.paths)
        if isinstance(r.raw, str) and not names_file:
            out.append("%s %s is an empty string" % (name, r.describe()))
            continue
        if not names_file and not r.sha256 and not (r.title and r.version_title):
            out.append("%s %s names no file (no path, sha256 or title + versionTitle)" % (name, r.describe()))
        if isinstance(r.raw, dict):
            for k, v in r.raw.items():
                # Only the licence fields proper must hold a label; another '*licen*' field (licence_checked: true,
                # licence_notes: [...], license_details: {url}) is auxiliary: judged for restrictions only.
                if str(k).lower() not in LICENCE_KEYS:
                    continue
                if v is None or (isinstance(v, str) and not v.strip()):
                    continue                                  # not stated
                if _licence_value(v) is None:
                    out.append("%s %s: licence field %r holds a JSON %s that is not a licence label"
                               % (name, r.describe(), str(k), type(v).__name__))
    if not rows:
        # An explicitly empty recognised section ({"kept": []}, {"files": []}) or an empty top-level list is a
        # statement (nothing kept / nothing listed); anything else without a single row says nothing usable.
        stated = isinstance(data, list) or (isinstance(data, dict) and any(
            str(k).lower() in section_keys and isinstance(v, (list, dict)) for k, v in data.items()))
        if not stated:
            out.append("%s holds no row that could be read and no recognised section" % name)
    return out


def _make_row(index: int, section: str, kept: Optional[bool], raw: Any, name: Optional[str] = None) -> ManifestRow:
    if isinstance(raw, dict):
        paths = _row_paths(raw)
        if name and not any(v == name for _, v in paths):
            paths = [("(key)", name)] + paths
        licences = _row_licences(raw)
        sha = _first_str(raw, _SHA_KEYS)
        st = _row_kept(raw)
        kept = kept if st is None else (st if kept is None else kept and st)
        # a row that could open its file must keep to the known row schema; a row left out closes its file anyway
        invalid = () if kept is False else tuple(schema_findings(raw, MANIFEST_ROW_SCHEMA))
        return ManifestRow(index=index, section=section, kept=kept,
                           raw=raw, paths=tuple(paths), licences=tuple(licences),
                           sha256=sha.strip().lower() if sha else None, title=_first_str(raw, _TITLE_KEYS),
                           version_title=_first_str(raw, _VTITLE_KEYS),
                           restrictions=tuple(_row_restrictions(raw) + (_key_name_restrictions(name) if name else [])),
                           invalid=invalid)
    if isinstance(raw, str):
        if name:                                    # {file: licence}
            return ManifestRow(index=index, section=section, kept=kept, raw=raw, paths=(("(key)", name),),
                               licences=(("(value)", raw.strip()),) if raw.strip() else (),
                               restrictions=tuple(_key_name_restrictions(name)))
        # a bare path: the row schema's path form (a controlled value), and judged as free text (review round 6)
        invalid = () if kept is False or _PATH_RE.fullmatch(raw) else (
            "(value): %s is not a file path ending in '.json'" % json.dumps(raw[:80], ensure_ascii=False),)
        return ManifestRow(index=index, section=section, kept=kept, raw=raw, paths=(("(value)", raw.strip()),),
                           restrictions=tuple(_key_name_restrictions(raw)), invalid=invalid)
    return ManifestRow(index=index, section=section, kept=kept, raw=raw,
                       paths=(("(key)", name),) if name else (),
                       restrictions=tuple(_key_name_restrictions(name)) if name else ())


#: Where an owner-visible closure's remedy points (review round 7, S5): the reader and the schemas live in this file.
_SOURCE_FILE = "studio/trilingual/versions/sefaria.py"
_TOP_REMEDY = ("If this field is legitimate, the owner adds it to MANIFEST_TOP_SCHEMA in %s; until then every file "
               "below this manifest stays local_only" % _SOURCE_FILE)
_ROW_REMEDY = ("If this field is legitimate, the owner adds it to MANIFEST_ROW_SCHEMA in %s; until then the file this "
               "row names stays local_only" % _SOURCE_FILE)
_FILE_REMEDY = ("If this field is legitimate, the owner adds it to VERSION_FILE_SCHEMA in %s; until then this version "
                "file stays local_only" % _SOURCE_FILE)
_UNREAD_REMEDY = ("If these entries are legitimate, the owner moves them into what the reader reads (rows as flat "
                  "objects in one 'kept' list and its 'excluded' list, or in one 'files' list), or has "
                  "_read_manifest_rows in %s extended to read them; until then every file below this manifest stays "
                  "local_only" % _SOURCE_FILE)


class _Consumed:
    """The nodes of a parsed licence manifest that its reader consumed (review round 7, C1: the consumed-node rule).

    The reader records each place it reads: ``take(parent, key)`` -- a key of an object or an index of a list -- and,
    for a value it reads as a whole (a flat licence object below a licence key, a list of labels, a summary of counts),
    ``whole=True``.  ``unread(data)`` then walks the whole parsed manifest (iteratively: no depth raises) and lists the
    path of every node no reader step took: a row inside a row (or anything in a row that could name a file of its
    own), an object in a place nobody reads, a section nobody reads.  Any such node makes the manifest invalid
    (``_read_manifest_rows``): it could hold a licence or an exclusion that would otherwise be lost."""

    def __init__(self) -> None:
        self.slots: Set[Tuple[int, Any]] = set()
        self.whole: Set[int] = set()

    def take(self, parent: Any, key: Any, *, whole: bool = False) -> None:
        self.slots.add((id(parent), key))
        if whole:
            self.whole.add(id(parent[key]))

    def take_row(self, parent: Any, key: Any) -> None:
        """A row at ``parent[key]``: the row itself, each scalar field of an object row, and each object or list in
        it that cannot name a file of its own (``_could_name_a_file``): the row's judge reads those (its licence
        fields, ``_row_restrictions`` and the row schema: restriction only, for the row's own file).  An object or
        list in the row that could name another file -- a row inside the row, a 'kept' / 'excluded' section in it,
        a path -- is not read: what it says of that file would be lost.  Nor is a scalar field that is a row or a
        section of its own (review round 8, D2): one under a key naming a '.json' file (``'<file>.json': 'CC BY-NC
        4.0'``, a ``{file: licence}`` row inside the row) or under a section or container key that is no status key
        (``'excluded': '<file>'``, ``'rows': ...``; 'kept': true and 'include': 'yes' stay the row's own status).
        Since review round 9 only a text under a section key is such a row: a boolean, a number or null there
        ('excluded': false, 'versions': 1) names no file, so it stays the row's own field, outside the row schema
        (the row closes its own file)."""
        self.take(parent, key)
        raw = parent[key]
        if not isinstance(raw, Mapping):
            return
        for k, v in raw.items():
            if not isinstance(v, (Mapping, list)):
                if not _scalar_is_a_row(k, v):
                    self.take(raw, k)
            elif not _could_name_a_file(k, v):
                self.take(raw, k, whole=True)

    def unread(self, data: Any) -> List[Tuple[str, Any]]:
        out: List[Tuple[str, Any]] = []
        stack: List[Tuple[str, Any]] = [("", data)]
        while stack:
            where, node = stack.pop()
            if id(node) in self.whole or not isinstance(node, (Mapping, list)):
                continue
            items = list(node.items()) if isinstance(node, Mapping) else list(enumerate(node))
            todo: List[Tuple[str, Any]] = []
            for k, v in items:
                sub = ("%s[%d]" % (where, k)) if isinstance(node, list) else ("%s.%s" % (where, k) if where else str(k))
                if (id(node), k) not in self.slots:
                    out.append((sub, v))
                elif isinstance(v, (Mapping, list)):
                    todo.append((sub, v))
            stack.extend(reversed(todo))
        return out


def _flat(v: Any) -> bool:
    """An object or list holding only scalars (no object or list inside)."""
    vals = v.values() if isinstance(v, Mapping) else v
    return all(not isinstance(x, (Mapping, list)) for x in vals)


def _reads_as_licence(key: Any) -> bool:
    """A row field ``_row_licences`` reads as a licence: one of ``LICENCE_KEYS`` (any case) or any '*licen*' field."""
    kl = str(key).lower()
    return kl in LICENCE_KEYS or "licen" in kl


_ROW_SECTION_KEYS = frozenset(KEPT_SECTIONS + EXCLUDED_SECTIONS + _CONTAINER_KEYS)


def _key_text(key: Any) -> str:
    """A key as the reader compares it with its own key names: NFKC, case folded, surrounding space dropped."""
    return unicodedata.normalize("NFKC", str(key)).strip().casefold()


def _json_path_text(s: Any) -> bool:
    """True for a text naming a '.json' file once percent escapes are decoded, invisible characters dropped and NFKC
    applied (``_loose_relpath``); a URL ('://') never."""
    t = str(s)
    return "://" not in t and unicodedata.normalize("NFKC", _loose_relpath(t)).endswith(".json")


def _scalar_is_a_row(key: Any, value: Any = "") -> bool:
    """True when a scalar field of a row is no field of that row but a row or a section of its own (review round 8,
    D2): its key names a '.json' file (``_json_path_text``: a ``{file: licence}`` row inside the row), or it is a
    text under a section or container key (``_ROW_SECTION_KEYS``: 'excluded', 'skipped', 'rows', 'files' ...) that
    is no status key (``_STATUS_KEYS``: 'kept': true and 'include': 'yes' are the row's own status).  The reader never
    reads such a field as what it says, so the consumed-node rule leaves it unread (the manifest is invalid).  A
    boolean, a number or null under a section key names no file (review round 9): it is the row's own field, outside
    the row schema, so the row closes its own file."""
    kt = _key_text(key)
    return _json_path_text(key) or (isinstance(value, str) and kt in _ROW_SECTION_KEYS and kt not in _STATUS_KEYS)


def _could_name_a_file(key: Any, value: Any) -> bool:
    """True when the object or list ``value`` below the row field ``key`` could name a file of its own (review round
    7, C1), anywhere inside it, by any identification the manifest reader itself uses for a row (``_make_row`` and
    ``match_manifest``; review round 8, D1): a key or text naming a '.json' path (escapes decoded, invisible
    characters dropped, NFKC; no URL), a row section or container ('kept', 'excluded', 'rows', 'files', 'versions'
    ...) that is not empty, or an object the reader would read as a row -- a path field (``PATH_KEYS`` holding text;
    the 'name' of a licence object below a licence field is its licence), a digest (any of ``_SHA_KEYS`` holding
    text: 'sha256', 'sha', 'hash', 'checksum', 'digest' ...), or a title (``_TITLE_KEYS``: 'title', 'book_title',
    'index_title') with a version title (``_VTITLE_KEYS``: 'versionTitle', 'version_title', 'version').  Keys are
    compared as the reader compares them (any case; NFKC too, so a full-width spelling counts)."""
    stack: List[Tuple[Any, Any, bool]] = [(key, value, _reads_as_licence(key))]
    sha_keys, title_keys, vtitle_keys = set(_SHA_KEYS), set(_TITLE_KEYS), set(_VTITLE_KEYS)
    while stack:
        k, v, in_licence = stack.pop()
        if k is not None and (_json_path_text(k) or (_key_text(k) in _ROW_SECTION_KEYS
                                                     and isinstance(v, (Mapping, list)) and len(v) > 0)):
            return True
        if isinstance(v, str):
            if _json_path_text(v):
                return True
        elif isinstance(v, Mapping):
            texts = {_key_text(kk) for kk, vv in v.items() if isinstance(vv, str) and vv.strip()}
            if any(p in texts for p in PATH_KEYS if not (in_licence and p == "name")):
                return True
            if texts & sha_keys or (texts & title_keys and texts & vtitle_keys):
                return True
            stack.extend((kk, vv, _reads_as_licence(kk)) for kk, vv in v.items())
        elif isinstance(v, list):
            stack.extend((None, x, in_licence) for x in v)
    return False


def _top_value_read(key: Any, v: Any) -> bool:
    """True when the manifest-level pass reads the top-level value ``v`` whole (``_read_manifest_rows``): a scalar
    (judged as a licence label, rights text or free text); below a manifest licence key a licence object, a list of
    labels or licence objects, or a summary of labels with their counts; below 'counts' an object of counts."""
    if not isinstance(v, (Mapping, list)):
        return True
    kl = str(key).lower()
    if kl in _MANIFEST_LICENCE_KEYS:
        if isinstance(v, Mapping):
            return _flat(v)
        return all(not isinstance(x, (Mapping, list)) or (isinstance(x, Mapping) and _flat(x)) for x in v)
    return kl == "counts" and isinstance(v, Mapping) and _flat(v)


def _unread_problem(name: str, unread: Sequence[Tuple[str, Any]]) -> str:
    """The visible reason of the consumed-node rule (review round 7, C1 / S5): the file, the JSON path and value of the
    first nodes nobody reads, the remedy, then the rule (review round 8: the remedy comes before the rule, so a
    display that cuts a long reason keeps it)."""
    from ..exports import _schema_shown, ascii_shown
    shown = "; ".join("%s (%s)" % (ascii_shown(w), _schema_shown(v)) for w, v in unread[:3])
    more = " (and %d more)" % (len(unread) - 3) if len(unread) > 3 else ""
    return R.scrub_paths(
        "%s holds %d entr%s the manifest reader does not read: %s%s. %s (rule: every object, list and value of a "
        "licence manifest is read; a row, a section or a path inside a row, or a section nobody reads, could hold a "
        "licence or an exclusion that would be lost)"
        % (name, len(unread), "y" if len(unread) == 1 else "ies", shown, more, _UNREAD_REMEDY))


#: A sha256 digest inside a text (64 hexadecimal digits, any case, with no hexadecimal digit on either side).
_HEX64_IN_TEXT_RE = re.compile(r"(?<![0-9A-Fa-f])[0-9A-Fa-f]{64}(?![0-9A-Fa-f])")
#: The key names of the known row schema (``MANIFEST_ROW_SCHEMA``), as ``_key_text`` gives them: a key spelt so is a
#: field of the row, never a name of another file (``_row_other_strings``).
_ROW_FIELD_NAMES = frozenset(_key_text(k) for k in PATH_KEYS + LICENCE_KEYS + _SHA_KEYS + _TITLE_KEYS + _VTITLE_KEYS
                             + _STATUS_KEYS)


def _first_key(row: Mapping[str, Any], keys: Sequence[str]) -> Optional[Any]:
    """The key of ``row`` whose text ``_first_str`` reads for ``keys`` (the row's own digest, title or version
    title), or None."""
    for key in keys:
        for k, v in row.items():
            if str(k).lower() == key:
                if isinstance(v, str) and v.strip():
                    return k
                break
    return None


def _same_identification(a: Any, b: Any, digest: bool) -> bool:
    """True when two texts give the same identification: digests in any case, titles once NFKC, case and every
    character but letters and digits are set aside (``_squashed_name``)."""
    if digest:
        return str(a).strip().lower() == str(b).strip().lower()
    sa = _squashed_name(a)
    return bool(sa) and sa == _squashed_name(b)


def _row_other_strings(row: ManifestRow) -> List[Tuple[str, str]]:
    """``[(where, text)]``: every text of a manifest row that is not the row's own identification (review round 8,
    D2), keys included, at any depth: the value of a ``{file: licence}`` row; in an object row every key outside the
    known row schema, every string value except the row's own identification, and every key and string inside its
    objects and lists.  The row's own identification is (review round 9): the values of its path fields proper
    (``PATH_KEYS``; another value ending in '.json' -- prose, a comma list under any key -- is judged like any text),
    its digest (the first of ``_SHA_KEYS``), its title and version title only when it holds both (a title alone is no
    identification the reader uses: the first of ``_TITLE_KEYS`` and of ``_VTITLE_KEYS``), and a value under another
    of those keys that repeats the first of its kind ('version' equal to 'versionTitle', 'index_title' equal to
    'title', 'hash' equal to 'sha256' in another case).  Such a text that is a digest other than the row's own, or
    that names another file of the folder, is a statement about that other file the reader does not read
    (``_stray_digest_problem``, ``_other_file_problem``)."""
    raw = row.raw
    if isinstance(raw, str):
        return [("(value)", raw)] if row.paths and row.paths[0][0] == "(key)" else []
    if not isinstance(raw, Mapping):
        return []
    own = {str(k) for k, _ in _row_paths(raw) if str(k).lower() in PATH_KEYS}
    sk, tk, vk = _first_key(raw, _SHA_KEYS), _first_key(raw, _TITLE_KEYS), _first_key(raw, _VTITLE_KEYS)
    firsts = [(sk, _SHA_KEYS, True)] + ([(tk, _TITLE_KEYS, False), (vk, _VTITLE_KEYS, False)]
                                        if tk is not None and vk is not None else [])
    for first, keys, digest in firsts:
        if first is None:
            continue
        own.add(str(first))
        own.update(str(k) for k, v in raw.items() if str(k).lower() in keys and isinstance(v, str)
                   and _same_identification(v, raw[first], digest))
    out: List[Tuple[str, str]] = []
    stack: List[Tuple[str, Any, Any, int]] = [(str(k), k, v, 0) for k, v in reversed(list(raw.items()))]
    while stack:
        where, k, v, depth = stack.pop()
        if k is not None and (depth > 0 or _key_text(k) not in _ROW_FIELD_NAMES):
            out.append((where + " (key)", str(k)))
        if isinstance(v, str):
            if depth > 0 or str(k) not in own:
                out.append((where, v))
        elif isinstance(v, Mapping):
            stack.extend(("%s.%s" % (where, kk), kk, vv, depth + 1) for kk, vv in reversed(list(v.items())))
        elif isinstance(v, list):
            stack.extend(("%s[%d]" % (where, i), None, x, depth + 1) for i, x in reversed(list(enumerate(v))))
    return out


def _stray_digest_problem(name: str, rows: Sequence[ManifestRow], top: Sequence[Tuple[str, str]] = ()
                          ) -> Optional[str]:
    """Why a manifest holds a digest the reader does not read (review round 8, D2), or None: a row text other than
    the row's own digest (``_row_other_strings``) that holds a sha256 other than the row's ('excluded_sha256': '<the
    digest of another file>', ``{"<digest>": "CC BY-NC 4.0"}``; since review round 9 also inside a longer text,
    'sha256:<digest>', 'duplicate of <digest>', NFKC applied), or any sha256 in a text of the manifest's top level
    (``top``).  A digest names a file, so the text is a statement about other content that would be lost: the
    manifest is invalid (every file below it local_only)."""
    from ..exports import _schema_shown, ascii_shown
    found: List[str] = []
    for r in rows:
        for where, text in _row_other_strings(r):
            if any(h.group(0).lower() != (r.sha256 or "") for h in _HEX64_IN_TEXT_RE.finditer(
                    unicodedata.normalize("NFKC", text))):
                found.append("%s, %s = %s" % (ascii_shown(r.describe()), ascii_shown(where), _schema_shown(text)))
    for where, text in top:
        if _HEX64_IN_TEXT_RE.search(unicodedata.normalize("NFKC", text)):
            found.append("(top level) %s = %s" % (ascii_shown(where), _schema_shown(text)))
    if not found:
        return None
    more = " (and %d more)" % (len(found) - 3) if len(found) > 3 else ""
    return R.scrub_paths(
        "%s holds a sha256 digest that is not the digest of the row holding it: %s%s. %s (rule: a digest names a file; "
        "a row or a top-level text holding another file's digest states something about that file that the reader "
        "does not read)" % (name, "; ".join(found[:3]), more, _UNREAD_REMEDY))


#: A word of a text that could name a file on its own (review round 9): letters, digits, '_', '.', '-', '/', '~' and
#: '%' (searched in the text as ``_loose_relpath_text`` gives it).
_NAME_TOKEN_RE = re.compile(r"[\w.\-/~%]+")
#: The shortest title + versionTitle (letters and digits) searched for inside a longer text.
_MIN_NAME_INSIDE = 8
#: How far before a '.json' ending a name with spaces may start, beyond the longest path form of the folder.
_NAME_MARGIN = 16


class _FileNames:
    """The ways a text of a manifest row can name one of the version files below the manifest's folder, as the
    matcher ties rows (``match_manifest``): a relative path or its tail of whole segments, with or without '.json'
    (the path forms ``norm_relpath`` and ``_loose_relpath`` give), or the file's title and versionTitle together
    (``_squashed_name``).  ``lookup`` gives the files the most specific form names when the whole text is that form
    (several when that form is shared: a file name borne by several files names all of them, as an ambiguous row
    does); ``mentions`` also finds the names inside a longer text (review round 9)."""

    def __init__(self, files: Sequence[Any]) -> None:
        self.by_form: Dict[str, Set[int]] = {}
        #: squashed title + versionTitle forms of at least ``_MIN_NAME_INSIDE`` characters, by their first characters
        self.by_head: Dict[str, List[Tuple[str, Set[int]]]] = {}
        for i, f in enumerate(files):
            segs = [s for s in str(f.key).split("/") if s]
            for j in range(len(segs)):
                tail = "/".join(segs[j:])
                self.by_form.setdefault(tail, set()).add(i)
                if tail.endswith(".json") and len(tail) > len(".json"):
                    self.by_form.setdefault(tail[:-len(".json")], set()).add(i)
            data = f.data if isinstance(f.data, Mapping) else {}
            t, vt = _squashed_name(data.get("title")), _squashed_name(data.get("versionTitle"))
            if t and vt:
                for form in (t + vt, vt + t):
                    self.by_form.setdefault("\x00" + form, set()).add(i)
        heads: Dict[str, Dict[str, Set[int]]] = {}
        for form, idx in self.by_form.items():
            if form.startswith("\x00") and len(form) - 1 >= _MIN_NAME_INSIDE:
                heads.setdefault(form[1:_MIN_NAME_INSIDE + 1], {})[form[1:]] = idx
        self.by_head = {h: list(d.items()) for h, d in heads.items()}
        self.window = min(512, max((len(f) for f in self.by_form if not f.startswith("\x00")), default=0)
                          + _NAME_MARGIN)
        #: the file names ('<name>.json') and folder names of the path forms, and their lengths, longest first
        #: (``_path_ending_at``)
        self.base_names: Set[str] = set()
        self.dir_names: Set[str] = set()
        for form in self.by_form:
            if not form.startswith("\x00") and form.endswith(".json"):
                segs = form.split("/")
                self.base_names.add(segs[-1])
                self.dir_names.update(segs[:-1])
        self.base_lengths = sorted({len(n) for n in self.base_names}, reverse=True)
        self.dir_lengths = sorted({len(n) for n in self.dir_names}, reverse=True)

    def mentions(self, text: Any) -> Set[int]:
        """The files a text names, whole (``lookup``) or inside a longer text (review round 9): a word holding '/',
        '\\', '_', '-' or a '.json' ending that names a file ('onkelos_genesis.json is CC BY-NC too', 'a.json,
        b.json', 'Onkelos/onkelos_genesis withdrawn'); a path or file name with spaces that ends in '.json', read from
        the start of the text or after any character that is no letter, digit, '.', '_' or '-' ('Leave out Torat
        Emet.json': the longest form a file bears); and a file's title and versionTitle written together inside the
        text ('Onkelos Genesis (Synthetic Edition) withdrawn', letters and digits only, at least
        ``_MIN_NAME_INSIDE``).  The text is read once escapes are decoded and invisible characters dropped
        (``_loose_relpath_text``), as written and with NFKC applied (a full-width spelling).  A single word without
        those characters ('merged') and a file stem with spaces and without '.json' inside prose ('superseded by
        Mikraot Gedolot') are not read as names.  Time: linear in the text; a name is looked for only in the last
        ``window`` characters of a word or of the text (``_tail``), and a '.json' ending is followed back only while
        it spells a known file and folder name (``_path_ending_at``)."""
        out = self._bounded_lookup(str(text), 3 * self.window)       # as written: its escapes are not yet decoded
        nfc = _loose_relpath_text(text)
        for low in dict.fromkeys((nfc, unicodedata.normalize("NFKC", nfc).casefold())):
            if low != nfc:
                out |= self._bounded_lookup(low, self.window)
            for tok in _NAME_TOKEN_RE.findall(low):
                tok = tok.rstrip(".")
                if tok and (tok.endswith(".json") or any(c in tok for c in "/_-")):
                    out |= self._bounded_lookup(tok, self.window)
            for m in re.finditer(r"\.json(?![\w-])", low):
                out |= self._path_ending_at(low, m.end())
        sq = _squashed_name(text)
        for i in range(len(sq) - _MIN_NAME_INSIDE + 1):
            for form, idx in self.by_head.get(sq[i:i + _MIN_NAME_INSIDE], ()):
                if sq.startswith(form, i):
                    out |= idx
        return out

    @staticmethod
    def _tail(t: str, limit: int) -> str:
        """``t`` when it is at most ``limit`` characters long; else its end from the first '/' or '\\' within its last
        ``limit`` characters (its last ``limit`` characters when there is none).  ``_path_lookup`` finds a path form
        only at the end of a text, and no form is longer than ``window``, so a longer text is looked up by its end (a
        time bound: ``_path_lookup`` tries every tail of segments)."""
        if len(t) <= limit:
            return t
        cut = len(t) - limit
        j = min((k for k in (t.find("/", cut), t.find("\\", cut)) if k >= 0), default=-1)
        return t[j:] if j >= 0 else t[cut:]

    def _path_ending_at(self, low: str, e: int) -> Set[int]:
        """The files of the longest path form (``by_form``, as ``norm_relpath`` reads a path) that ``low`` holds as a
        name ending at ``e`` (just after '.json') and starting at the start of the text or after a character that is
        no letter, digit, '.', '_' or '-' (a name with spaces: 'Leave out Torat Emet.json').  The file name is
        looked up among the known file names by their lengths, then the folders before it one segment at a time
        while the longer form is known, so the time per name is bounded by the number of name lengths and the
        folder's longest path form (``window``)."""
        lo = max(0, e - self.window)

        def starts_name(i: int) -> bool:
            return i == 0 or not (low[i - 1].isalnum() or low[i - 1] in "._-")

        def known(t: str, names: Set[str]) -> Optional[str]:
            if t in names:
                return t
            n = norm_relpath(t) if not t.isascii() else t
            return n if n in names else None

        for size in self.base_lengths:
            st = e - size
            if st < lo or not starts_name(st) or "/" in low[st:e]:
                continue
            tail = known(low[st:e], self.base_names)
            if tail is None:
                continue
            pos = st - 1                                  # the '/' before the form found so far, if any
            while pos >= lo and low[pos] == "/":
                prev = low.rfind("/", lo, pos)
                seg_start = prev + 1 if prev >= 0 else lo
                seg = low[seg_start:pos]
                segn = seg if seg in (".", "..") else seg.rstrip(" .")
                if not segn.isascii():
                    segn = norm_relpath(segn)
                if segn in ("", "."):                     # dropped by ``norm_relpath`` ('a//b.json', 'a/./b.json')
                    if prev < 0:
                        break
                    pos = prev
                    continue
                if prev >= 0 and segn + "/" + tail in self.by_form:
                    tail, pos = segn + "/" + tail, prev   # a whole folder name: try the folder before it
                    continue
                for size_d in self.dir_lengths:            # a name starting inside this folder name
                    k = len(segn) - size_d
                    if k >= 0 and starts_name(seg_start + k):
                        d = known(segn[k:], self.dir_names)
                        if d is not None and d + "/" + tail in self.by_form:
                            tail = d + "/" + tail
                            break
                break
            return set(self.by_form.get(tail, ()))
        return set()

    def lookup(self, text: Any) -> Set[int]:
        return self._path_lookup(text) | self._title_lookup(text)

    def _path_lookup(self, text: Any) -> Set[int]:
        """The files the most specific path form ending the text names (its whole path or a tail of segments)."""
        out: Set[int] = set()
        for form in dict.fromkeys((norm_relpath(text), _loose_relpath(text))):
            segs = [s for s in form.split("/") if s]
            hit = next((self.by_form["/".join(segs[j:])] for j in range(len(segs))
                        if "/".join(segs[j:]) in self.by_form), None)
            if hit:
                out |= hit
        return out

    def _title_lookup(self, text: Any) -> Set[int]:
        """The files whose title and versionTitle together are the whole text (letters and digits)."""
        sq = _squashed_name(text)
        return set(self.by_form.get("\x00" + sq, ())) if sq else set()

    def _bounded_lookup(self, text: str, limit: int) -> Set[int]:
        """``lookup`` with the path forms looked for in the end of the text only (``_tail``; review round 9)."""
        return self._path_lookup(self._tail(text, limit)) | self._title_lookup(text)


def _other_file_problem(name: str, rows: Sequence[ManifestRow], files: Sequence[Any], own: Mapping[int, Set[int]],
                        top: Sequence[Tuple[str, str]] = ()) -> Optional[str]:
    """Why a manifest holds a statement about a file that its reader does not read (review round 8, D2), or None: a
    row text other than the row's own identification (``_row_other_strings``: 'nc_applies_to':
    '<the stem of another file>', 'also': ['<Title (versionTitle) of another file>'], a key naming another file)
    that names a version file below the manifest's folder (``_FileNames.mentions``: whole, or inside a longer text
    since review round 9: 'note': '<file>.json is CC BY-NC 4.0 too') other than the files the row itself names
    (``own``: row index -> file indices matched, ambiguous, in digest conflict or named restriction-only); or a text
    of the manifest's top level (``top``: 'note', 'source', a licence field ...; ``Manifest.top_texts``) that names
    such a file ('Excluded: <file>.json', 'Leave out <path>').  The reader reads no row out of free text."""
    from ..exports import _schema_shown, ascii_shown
    names = _FileNames(files)
    found: List[str] = []
    for r in rows:
        mine = own.get(r.index, set())
        for where, text in _row_other_strings(r):
            others = sorted(names.mentions(text) - mine)
            if others:
                found.append("%s, %s = %s names %s" % (ascii_shown(r.describe()), ascii_shown(where),
                                                       _schema_shown(text), _schema_shown(files[others[0]].rel)))
    for where, text in top:
        others = sorted(names.mentions(text))
        if others:
            found.append("(top level) %s = %s names %s" % (ascii_shown(where), _schema_shown(text),
                                                          _schema_shown(files[others[0]].rel)))
    if not found:
        return None
    more = " (and %d more)" % (len(found) - 3) if len(found) > 3 else ""
    return R.scrub_paths(
        "%s holds a text naming a version file of its folder outside a row about that file: %s%s. %s "
        "(rule: a text that names a file -- by its path, its file name with or without '.json', or its title and "
        "versionTitle, whole or inside a longer text -- in a row about another file or at the manifest's top level "
        "states something about that file that the reader does not read)"
        % (name, "; ".join(found[:3]), more, _UNREAD_REMEDY))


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
        return _read_manifest_rows(p, man)
    except RecursionError:
        # nesting too deep to parse or to walk: never a reason to ignore the manifest
        man.shape = "unreadable"
        man.rows, man.restrictions = [], []
        man.problems.append("%s unreadable (nested too deeply to read): the files below its folder are local_only"
                            % p.name)
        man.invalid.append("%s cannot be read or parsed (RecursionError: nested too deeply)" % p.name)
        return man


def _read_manifest_rows(p: Path, man: Manifest) -> Manifest:
    duplicates: List[str] = []
    try:
        data_bytes = p.read_bytes()
        man.sha256 = hashlib.sha256(data_bytes).hexdigest()
        data = json.loads(data_bytes.decode("utf-8-sig"), object_pairs_hook=_json_dup_hook(duplicates))
    except (OSError, ValueError) as exc:
        man.shape = "unreadable"
        why = (type(exc).__name__ + (": " + exc.strerror if exc.strerror else "")) if isinstance(exc, OSError) \
            else "%s: %s" % (type(exc).__name__, exc)
        man.problems.append("%s unreadable (%s): the files below its folder are local_only" % (p.name, why))
        man.invalid.append("%s cannot be read or parsed (%s)" % (p.name, why))
        return man
    rows: List[ManifestRow] = []
    # review round 7 (C1): every node the reader reads is recorded; any other node makes the manifest invalid (below)
    used = _Consumed()

    def add_list(items: List[Any], section: str, kept: Optional[bool]) -> None:
        for i, e in enumerate(items):
            used.take_row(items, i)
            rows.append(_make_row(len(rows), section, kept, e))

    def add_dict(items: Mapping[str, Any], section: str, kept: Optional[bool],
                 only: Optional[Callable[[str], bool]] = None) -> None:
        for k, v in items.items():
            if only is not None and not only(str(k)):
                continue
            used.take_row(items, k)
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

    # review round 6: the top-level keys whose rows the reader reads (exactly as written); any other section or
    # container -- a second container beside the first, an 'excluded' section beside a holder of the kept list --
    # holds rows the reader would ignore, so the manifest is invalid (below)
    read: Set[str] = set()
    unread: List[str] = []

    def first_item(obj: Mapping[str, Any], key: str) -> Optional[Tuple[str, Any]]:
        return next(((str(k), v) for k, v in obj.items() if str(k).lower() == key), None)

    if isinstance(data, list):
        man.shape = "list"
        add_list(data, "(list)", None)
    elif isinstance(data, dict):
        secs = sections_of(data)
        holder = None
        if not any(kept for _, _, kept in secs):
            for k in _CONTAINER_KEYS:
                item = first_item(data, k)
                if item is not None and isinstance(item[1], dict) and any(kept for _, _, kept in sections_of(item[1])):
                    holder, secs = item[0], sections_of(item[1])
                    break
        if any(kept for _, _, kept in secs):
            man.shape, man.has_kept_list = "kept-list", True
            read.update([holder] if holder else [n for n, _, _ in secs])
            if holder:
                used.take(data, holder)
            for name, v, kept in secs:
                used.take(data[holder] if holder else data, name)
                section = "%s.%s" % (holder, name) if holder else name
                if isinstance(v, list):
                    add_list(v, section, kept)
                else:
                    add_dict(v, section, kept)
        else:
            container = None
            for k in _CONTAINER_KEYS:
                item = first_item(data, k)
                if item is not None and isinstance(item[1], (list, dict)):
                    container = item
                    break
            if container is not None:
                used.take(data, container[0])
            if container is not None and isinstance(container[1], list):
                man.shape = "files-list"
                add_list(container[1], container[0], None)
            elif container is not None:
                man.shape = "files-dict"
                # an object of files: a section inside it ({"files": {"excluded": {...}}}) would be read as a file
                unread.extend("%s.%s" % (container[0], n) for n, _, _ in sections_of(container[1]))
                add_dict(container[1], container[0], None)
            else:
                man.shape = "name-licence"
                add_dict(data, "(top level)", None, only=lambda k: k.lower().endswith(".json"))
            if container is not None:
                read.add(container[0])
            read.update(n for n, _, _ in secs)
            for name, v, kept in secs:                       # rows left out, without a kept list
                used.take(data, name)
                if isinstance(v, list):
                    add_list(v, name, kept)
                else:
                    add_dict(v, name, kept)
        row_keys = set(KEPT_SECTIONS) | set(EXCLUDED_SECTIONS) | set(_CONTAINER_KEYS)
        unread[:0] = [str(k) for k in data if str(k).lower() in row_keys and str(k) not in read]
        for k, v in data.items():
            if str(k).lower() in row_keys and not isinstance(v, (Mapping, list)):
                used.take(data, k)                   # a section holding a scalar: ``_manifest_shape_problems``
    else:
        man.shape = "unreadable"
        man.problems.append("%s holds a JSON %s, not rows: the files below its folder are local_only"
                            % (p.name, type(data).__name__))
        man.invalid.append("%s holds a JSON %s, not an object or a list of rows" % (p.name, type(data).__name__))
        return man
    read_shape = man.shape          # the shape the rows were read in (the file-key check below depends on it)
    if not man.has_kept_list and any(r.kept is True for r in rows):
        man.shape, man.has_kept_list = "status-rows", True
    for r in rows:
        if not r.paths:
            man.problems.append("manifest %s has no file path" % r.describe())
        elif not r.licences:
            man.problems.append("manifest %s has no licence" % r.describe())
    man.invalid.extend(_manifest_shape_problems(data, rows, p.name))
    if unread:
        man.invalid.append("%s holds rows in %s, which the manifest reader does not read beside the %s it reads (an "
                           "exclusion or a licence there would be lost)" % (
                               p.name, ", ".join(repr(u) for u in unread), "kept list" if man.has_kept_list else
                               "rows"))
    if duplicates:
        man.invalid.append("%s gives the key %r more than once in one object (only the last would count: a "
                           "licence or an exclusion could be lost)" % (p.name, duplicates[0]))
    if isinstance(data, dict):
        from ..exports import LICENCE_OPEN, LICENCE_RESTRICTED, is_url, judged_forms, licence_verdict
        section_keys = set(KEPT_SECTIONS) | set(EXCLUDED_SECTIONS) | set(_CONTAINER_KEYS)
        for k, v in data.items():
            kl = str(k).lower()
            if kl in section_keys or kl.endswith(".json"):
                continue
            if _top_value_read(k, v):
                used.take(data, k, whole=isinstance(v, (Mapping, list)))
            ks = str(k)
            rights = bool(_RIGHTS_FIELD_RE.search(kl))
            # a top-level key or yes / no flag stating a restriction, and flags or keys stating one at any depth
            # ({"noncommercial": true}, {"rights": {"CC BY-NC 4.0": [...]}}): restriction only, for every file
            man.restrictions.extend(_flag_and_key_restrictions(
                ks, v, label_keys=kl in _MANIFEST_LICENCE_KEYS or rights, primary=kl in _MANIFEST_LICENCE_KEYS))
            judged: Set[str] = set()
            if kl in _MANIFEST_LICENCE_KEYS:
                # Every string that is no URL is a manifest-level label, judged in full (restriction only).  A URL
                # beside one (a licence object's 'url') accompanies it and is judged on its path (an NC / ND deed
                # closes); a URL that is the field's only text is judged in full (unknown: closes every file).  A
                # map of labels to counts ({"licenses": {"Public Domain": 38, "CC-BY-NC": 5}}: a summary of the
                # files' labels) gives its keys as the labels.  In a summary under a plural key ('licences',
                # 'licenses' ...) an open label adds nothing (it cannot close, and a summary establishes no file's
                # licence); every other label of it is judged in full.
                counts = isinstance(v, Mapping) and bool(v) and all(
                    isinstance(x, (int, float)) and not isinstance(x, bool) for x in v.values())
                strings = [str(x).strip() for x in v if str(x).strip()] if counts else _strings_in(v)
                texts = [t for t in strings if not is_url(t)]
                urls = [t for t in strings if is_url(t)]
                if not texts:
                    texts, urls = urls, []
                if not texts and v is not None and not (isinstance(v, str) and not v.strip()):
                    man.invalid.append("%s: manifest-level licence field %r holds a JSON %s that is not a licence "
                                       "label" % (p.name, ks, type(v).__name__))
                judged.update(texts)
                if kl in _MANIFEST_SUMMARY_KEYS:
                    texts = [t for t in texts if licence_verdict(t)[0] != LICENCE_OPEN]
                man.restrictions.extend((ks, t) for t in texts)
                for u in urls:
                    f = next((f for f in judged_forms(u) if licence_verdict(f)[0] == LICENCE_RESTRICTED), None)
                    if f:
                        man.restrictions.append((ks, f))
            else:
                # a rights field (notes, terms, copyright ...) restricts every file when its text is restricted; any
                # other field ('description', 'source', a nested {'rights': {'license': ...}}) when it states an
                # explicit restriction or nests a licence label that is not open (``_value_restrictions``)
                # ({"license_terms": {"all": "<URL>"}}: an object below a key naming a licence is a licence object)
                ctx = "licence" if _licence_object(ks, v) else "rights" if rights else "text"
                man.restrictions.extend(_value_restrictions(ks, v, context=ctx)[0])
    # the known schema of a manifest's top level (``MANIFEST_TOP_SCHEMA``; rows are checked one by one, ``_make_row``)
    problem = _manifest_schema_problem(data, read_shape, p.name)
    if problem:
        man.invalid.append(problem)
    # the consumed-node rule (review round 7, C1): a node of the manifest that no step above read
    not_read = used.unread(data)
    if not_read:
        man.invalid.append(_unread_problem(p.name, not_read))
    # review round 8 (D2): a digest in a row that is not the row's own names other content (the texts of a row that
    # name another file of the folder are checked where the files are known: ``_Evidence.context``)
    man.top_texts = _top_texts(data)
    stray = _stray_digest_problem(p.name, rows, man.top_texts)
    if stray:
        man.invalid.append(stray)
    climbing = _climbing_problem(p.name, rows)
    if climbing:
        man.invalid.append(climbing)
    man.rows = rows
    return man


def _climbs_out(value: Any) -> bool:
    """True when a relative path climbs out of the folder it is relative to ('../Onkelos/<file>.json',
    'a/../../b.json'): its '..' segments go above its first segment.  An absolute path or a URL never does (review
    round 9)."""
    v = str(value).strip()
    if not v or _looks_absolute(v) or "://" in v:
        return False
    depth = 0
    for seg in _loose_relpath(v).split("/"):
        if seg == "..":
            depth -= 1
            if depth < 0:
                return True
        elif seg not in ("", "."):
            depth += 1
    return False


def _climbing_rows(rows: Sequence[ManifestRow]) -> List[Tuple[ManifestRow, str, str]]:
    """``[(row, field, path)]``: each path of a row that climbs out of the manifest's folder (``_climbs_out``)."""
    return [(r, fld, v) for r in rows for fld, v in r.paths if _climbs_out(v)]


def _climbing_problem(name: str, rows: Sequence[ManifestRow]) -> Optional[str]:
    """Why a manifest holds a row the reader cannot apply below its own folder (review round 9), or None: a row whose
    path climbs out of the manifest's folder ('../Onkelos/<file>.json').  The reader matches a manifest's rows only
    against the files below its folder, so what such a row says (a licence, an exclusion) would be lost: the manifest
    is invalid, and the row is applied, restriction only, to the file it names when that file is loaded with it
    (``_Evidence``)."""
    from ..exports import _schema_shown, ascii_shown
    found = ["%s, %s = %s" % (ascii_shown(r.describe()), ascii_shown(fld), _schema_shown(v))
             for r, fld, v in _climbing_rows(rows)]
    if not found:
        return None
    more = " (and %d more)" % (len(found) - 3) if len(found) > 3 else ""
    return R.scrub_paths(
        "%s holds a row whose path climbs out of the manifest's folder: %s%s. The owner moves the row into a licence "
        "manifest at or above that file's folder; until then every file below this manifest stays local_only and the "
        "file the row names is judged by the row restriction only (rule: a manifest's rows apply to the files below "
        "its own folder; a row naming a file elsewhere would be lost)" % (name, "; ".join(found[:3]), more))


def _top_texts(data: Any) -> List[Tuple[str, str]]:
    """``[(JSON path, text)]``: every text of a manifest's top level outside its rows (review round 9): the value of
    each field that is no section, container or key naming a file ('note', 'source', 'generated', a licence field),
    and every key and text inside such a field (walked iteratively).  ``_other_file_problem`` checks that none
    names a version file: the reader reads no row out of free text."""
    if not isinstance(data, Mapping):
        return []
    row_keys = set(KEPT_SECTIONS) | set(EXCLUDED_SECTIONS) | set(_CONTAINER_KEYS)
    out: List[Tuple[str, str]] = []
    stack: List[Tuple[str, Any, bool]] = [(str(k), v, False) for k, v in reversed(list(data.items()))
                                          if str(k).lower() not in row_keys and not _json_path_text(k)]
    while stack:
        where, v, nested = stack.pop()
        if isinstance(v, str):
            out.append((where, v))
        elif isinstance(v, Mapping):
            for kk, vv in reversed(list(v.items())):
                stack.append(("%s.%s" % (where, kk), vv, True))
            out.extend(("%s.%s (key)" % (where, kk), str(kk)) for kk in v)
        elif isinstance(v, list):
            stack.extend(("%s[%d]" % (where, i), x, True) for i, x in reversed(list(enumerate(v))))
    return out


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


#: A node of a version file's ``schema`` (a book with named parts: Targum Jerusalem's Genesis ... Deuteronomy).
_SCHEMA_NODE = schema_map({"heTitle": SCHEMA_TEXT, "enTitle": SCHEMA_TEXT, "key": SCHEMA_TEXT,
                           "nodes": schema_list(schema_ref("node"))})
_VERSION_FILE_REFS = {"node": _SCHEMA_NODE}
_LANGUAGE_CODE = schema_pattern(r"[a-z]{2,3}")
#: A version file's ``languageFamilyName``: the real files give 'hebrew'; the languages of this layer are accepted too.
#: Any other word ('private', 'yiddish') closes (owner decision 13).
_LANGUAGE_FAMILY = schema_enum("hebrew", "aramaic", "english", "greek", "latin")
#: The known schema of a Sefaria version file (review round 5, repair 5; ``exports.schema_findings``): exactly the
#: keys and value forms of the real version files (the 76 files of the research corpus and the owner's Targum folder,
#: Dec 2026).  ``text`` (exactly that key, at the top level) is the text, not metadata; ``versions`` is the list of
#: [versionTitle, versionSource] pairs of a merged export (always local-only).  Any other key ('License', 'licence',
#: 'Text', 'rights', 'versionStatus', 'licenseVetted'), another value form (a status other than 'locked', an object
#: where a label belongs) or deeper nesting makes the record local-only (``registry.RIGHTS_LICENCE``).
VERSION_FILE_SCHEMA = schema_map({
    "title": SCHEMA_TEXT, "heTitle": SCHEMA_TEXT, "categories": schema_list(SCHEMA_TEXT),
    "language": _LANGUAGE_CODE, "actualLanguage": _LANGUAGE_CODE, "languageFamilyName": _LANGUAGE_FAMILY,
    "versionTitle": SCHEMA_TEXT, "versionTitleInHebrew": SCHEMA_TEXT, "versionSource": SCHEMA_TEXT,
    "versionNotes": SCHEMA_TEXT, "versionNotesInHebrew": SCHEMA_TEXT, "license": SCHEMA_LABEL,
    "status": schema_enum("locked"), "isSource": SCHEMA_BOOL, "isPrimary": SCHEMA_BOOL,
    "digitizedBySefaria": SCHEMA_BOOL, "direction": schema_enum("rtl", "ltr"), "sectionNames": schema_list(SCHEMA_TEXT),
    "priority": SCHEMA_NUMBER, "purchaseInformationImage": SCHEMA_URL, "purchaseInformationURL": SCHEMA_URL,
    "schema": schema_ref("node"), "versions": schema_list(schema_list(SCHEMA_TEXT)), "text": SCHEMA_DATA,
})
#: Top-level fields of a version file that hold the text, compared exactly ('Text', 'VERSIONS' are unknown keys and
#: close): never read as rights statements.  ``text`` is data; ``versions`` must still be a list of [versionTitle,
#: versionSource] string pairs (``VERSION_FILE_SCHEMA``), and a file holding it is a merged export, always local-only.
_TEXT_FIELDS = frozenset({"text", "versions"})
#: Attributes of an HTML tag whose values are links or text ('<a href="...">', '<img alt="...">'): each value is
#: judged as a string of its own (``_value_restrictions`` with ``html``).
_TAG_ATTR = re.compile(r"""\b(?:href|src|title|alt|cite|data-[\w-]+)\s*=\s*"""
                       r"""(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""", re.I)


#: An HTML tag that names the licence or rights of the text by an attribute (review round 5, repair 5; widened in
#: round 6): '<link rel="license" href=...>', '<a rel="dc:rights" ...>', '<a property="cc:license" ...>', '<meta
#: name="dcterms.license" content=...>', '<span itemprop="license">'.  Its target is the licence of the text, judged
#: by ``_raw_html_restrictions`` (matched on the text as written and with HTML character references decoded, so
#: 'rel="&#108;icense"' counts).  Found in two steps, each linear in the text (review round 8, D4: one pattern with a
#: free prefix before the attribute took minutes on a long tag of repeated attributes): each tag (``_HTML_TAG``, a
#: quoted value may hold '<' or '>'), then its naming attributes (``_LICENCE_ATTR``) holding 'license', 'licence' or
#: 'rights' (``_LICENCE_TAG_WORD``).
_HTML_TAG = re.compile(r"""<(?:[^<>"']|"[^"]*"|'[^']*')*>?""")
#: Each tag read without quotes (review round 9): from '<' to the next '<' or '>'.  A stray '<' followed by an
#: unbalanced quote ('Readings < 5" wide; <span property="dc:rights">...') makes the quote-aware ``_HTML_TAG`` run
#: over the next tag, so both readings are used (``_tag_spans``).
_PLAIN_TAG = re.compile(r"""<[^<>]*>?""")
_LICENCE_ATTR = re.compile(r"""\b(?:rel|rev|property|name|itemprop)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'<>]+))""", re.I)
_LICENCE_TAG_WORD = re.compile(r"licen[cs]e|rights", re.I)
#: The name of a tag ('<cc:license', '<dc:rights', '<license'): a tag so named states the licence or rights of the
#: text, like a tag naming them by an attribute (review round 9: '<license rdf:resource="<link>"/>').
_TAG_NAME = re.compile(r"""<\s*([\w:.-]{1,64})""")
#: The attribute holding a licence tag's target: a link ('href', 'resource', 'src') or a value ('content').
_TARGET_ATTR = re.compile(r"""\b(?:href|content|resource|src)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""", re.I)
_HREF_ATTR = re.compile(r"""\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""", re.I)
#: A link ('<a href=...>License</a>') whose text, 'title' or 'aria-label' names the licence or rights of the text in
#: any wording ('License info', 'Licensing terms', 'Reuse policy', 'Usage', 'Lizenz', 'Licencia', title="License":
#: review round 7, ``_LICENCE_LINK_WORDS`` searched, not matched in full): its target is that licence.  A link whose
#: text is only 'terms' or 'copyright' stays a page link (review round 2: a terms or copyright page is no licence).
#: ``_LINK_ELEMENT`` gives a link's opening-tag attributes and its text, up to its '</a>' or, for a link left open, up
#: to the next link tag or the end (review round 8, D4: the text never runs past another '<a' or '</a', so each
#: character is read once, however many links are left open).
_LINK_ELEMENT = re.compile(r"""<a\b([^<>]*)>((?:(?!</?a\b).)*)(?:</a\s*>)?""", re.I | re.S)
_LINK_OPEN_TAG = re.compile(r"""<a\b([^<>]*)>?""", re.I)
#: A link written in angle brackets ('<https://example.org/terms>', '<www.example.org>'), no tag: it is kept, in
#: brackets, when the tags are taken out of the text for the stated-link check (review round 8, D3).
_AUTOLINK = re.compile(r"""<((?:[a-z][a-z0-9+.\-]{0,30}:)?//[^\s<>"']+|www\.[^\s<>"']+)>""", re.I)
_LICENCE_LINK_WORDS = re.compile(r"""licen[cs]|lizenz|licencia|licenza|rights|usage|re-?use|permissions?""", re.I)
_LABEL_ATTR = re.compile(r"""\b(?:title|aria-label)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""", re.I)
_SCHEMELESS_LINK = re.compile(r"""(?:www\.)?[a-z0-9][a-z0-9-]*(?:\.[a-z0-9-]+)+/\S*""", re.I)


#: A URL inside a text, as written ('https://...', '//host/...', 'www....'), up to whitespace, a quote or '<' / '>'.
#: The scheme starts where no scheme character precedes it and is at most 31 characters long (review round 8, D4: an
#: unbounded scheme read from every word start took quadratic time on 'a.a.a. ...'); a longer one leaves '//...'.
_URL_IN_TEXT = re.compile(r"""(?:(?<![a-z0-9+.\-])[a-z][a-z0-9+.\-]{0,30}:)?//[^\s"'<>]+|\bwww\.[^\s"'<>]+""", re.I)


def _licence_target_problem(target: str) -> Optional[str]:
    """Why a licence named by HTML markup is not open, or None: a link must be on the allow-list of open licence URLs
    (``exports.open_licence_url``), any other value must be an open licence label (``exports.licence_verdict``); no
    target at all is not open either."""
    from ..exports import LICENCE_OPEN, is_url, licence_verdict, open_licence_url
    t = target.strip()
    if not t:
        return "no target"
    if is_url(t) or _SCHEMELESS_LINK.fullmatch(t):
        return None if open_licence_url(t if is_url(t) else "https://" + t) else "no recognised open licence"
    return None if licence_verdict(t)[0] == LICENCE_OPEN else "no open licence label"


def _tag_spans(text: str) -> List[str]:
    """Each tag of ``text`` as the quote-aware ``_HTML_TAG`` reads it (a quoted value may hold '<' or '>') and as
    ``_PLAIN_TAG`` reads it (up to the next '<' or '>'), each span once (review round 9): a stray '<' and an
    unbalanced quote before a licence tag can hide that tag from one reading, never from both.  Linear in the text."""
    seen: Set[Tuple[int, int]] = set()
    out: List[str] = []
    for pattern in (_HTML_TAG, _PLAIN_TAG):
        for m in pattern.finditer(text):
            if m.span() not in seen:
                seen.add(m.span())
                out.append(m.group(0))
    return out


def _raw_html_restrictions(raw: str) -> List[str]:
    """Restrictions in the RAW text of an HTML field (review round 5, repair 4), comments, text in angle brackets and
    every attribute value included ('<!-- non-commercial use only -->', '<CC BY-NC 4.0>', 'aria-label="..."',
    '<meta content="CC BY-NC 4.0">', 'srcset="... 1x"', '<object data="...">'), judged as written and with HTML
    character references decoded (review round 6):

    * each URL in it (``_URL_IN_TEXT``; 'srcset' lists split at whitespace and commas) whose user information, path,
      query or fragment states a restriction (``exports.judged_forms``: '/l/by-nc/4.0/88x31.png'), or that names a
      licence (``exports.licence_url``: a licence host, a 'licenses' / 'legalcode' / 'deed' path) and is not on the
      allow-list of open licence URLs (``exports.open_licence_url``);
    * every target of each tag naming the text's licence or rights by an attribute ('rel', 'rev', 'property',
      'name', 'itemprop' holding 'license' / 'licence' / 'rights': ``_LICENCE_ATTR``; each of its 'href', 'content',
      'resource' and 'src': round 7) or by its own name ('<cc:license rdf:resource=...>', '<dc:rights>': round 9),
      each tag read with and without quotes (``_tag_spans``, round 9), and of each link whose text, title or
      aria-label names them in any wording ('<a href="...">License</a>', 'License info', 'Reuse policy',
      title="License": ``_LICENCE_LINK_WORDS``): closing unless it is an allow-listed open licence URL, or for a
      value that is no link, an open licence label (no target closes too);
    * a link stated as the licence in the text ('Licence: https://example.org/our-terms', 'rights =
      www.example.org/terms', with or without a scheme: ``exports.stated_licence_link``, review round 7) that is no
      allow-listed open licence URL;
    * the text with every URL taken out, judged by ``exports.explicit_restriction`` (a host is never judged here).

    Each returned text is restricted under ``exports.licence_verdict``."""
    from ..exports import (LICENCE_RESTRICTED, explicit_restriction, judged_forms, licence_url, licence_verdict,
                           open_licence_url, stated_licence_link)
    out: List[str] = []

    def attr_value(h: Any) -> str:
        return next((g for g in h.groups() if g is not None), "")
    for text in dict.fromkeys([raw, html.unescape(raw)]):
        for m in _URL_IN_TEXT.finditer(text):
            for u in re.split(r"[\s,]+", m.group(0)):
                u = u.rstrip(".,;:!)]}")
                if not u:
                    continue
                f = next((f for f in judged_forms(u) if licence_verdict(f)[0] == LICENCE_RESTRICTED), None)
                if f:
                    out.append("%s (a link in the raw HTML text: restricted)" % f[:200])
                elif licence_url(u) and not open_licence_url(u):
                    out.append("%s (a licence URL in the raw HTML text that is no recognised open licence: "
                               "restricted)" % u[:200])
        targets: List[Tuple[str, str]] = []
        for tag in _tag_spans(text):
            name = _TAG_NAME.match(tag)
            if not ((name and _LICENCE_TAG_WORD.search(name.group(1)))
                    or any(_LICENCE_TAG_WORD.search(attr_value(a)) for a in _LICENCE_ATTR.finditer(tag))):
                continue
            # every target attribute of the tag must be open ('<a rel="license" content="CC0" href="<custom>">')
            found = [attr_value(h) for h in _TARGET_ATTR.finditer(tag)]
            targets.extend(("a tag naming the licence or rights", t) for t in (found or [""]))
        for m in _LINK_ELEMENT.finditer(text):
            if _LICENCE_LINK_WORDS.search(_TAG.sub(" ", m.group(2))):
                h = _HREF_ATTR.search(m.group(1))
                targets.append(("a link whose text names the licence", attr_value(h) if h else ""))
        for m in _LINK_OPEN_TAG.finditer(text):
            if any(_LICENCE_LINK_WORDS.search(attr_value(a)) for a in _LABEL_ATTR.finditer(m.group(1))):
                h = _HREF_ATTR.search(m.group(1))
                targets.append(("a link whose title or aria-label names the licence", attr_value(h) if h else ""))
        # each link written as its text followed by its target in brackets (review round 8, D3), so 'License: <a
        # href="<link>">our terms</a>' is read as 'License: our terms (<link>)': the link stated as the licence; a
        # link in angle brackets ('dc:rights <link>') is kept in brackets
        def inline(m: Any) -> str:
            h = _HREF_ATTR.search(m.group(1))
            return " %s (%s) " % (m.group(2), attr_value(h)) if h else " %s " % m.group(2)
        link = stated_licence_link(_TAG.sub(" ", _AUTOLINK.sub(r" (\1) ", _LINK_ELEMENT.sub(inline, text))))
        if link:
            targets.append(("a link stated as the licence in the text", link))
        for what, target in targets:
            why = _licence_target_problem(target)
            if why:
                out.append("%s (the target of %s in the raw HTML text, %s: restricted)"
                           % (target.strip()[:200] or "no target", what, why))
        hit = explicit_restriction(_URL_IN_TEXT.sub(" ", text))
        if hit:
            out.append("%s (stated in the raw HTML text: restricted)" % hit[:200])
    return list(dict.fromkeys(out))


def _is_licence_field(key: Any) -> bool:
    """A version-file field naming its licence in any case or spelling: 'license', 'License', 'LICENSE',
    'licence', 'Licence' ... (after ``exports.normalise_licence``)."""
    from ..exports import normalise_licence
    return normalise_licence(key) in ("license", "licence")


def _licence_field_labels(j: Mapping[str, Any]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """The labels of every licence field of a version file other than the exact key ``license`` (the evidence
    label): ``License`` / ``LICENSE`` / ``licence`` ... -- each string inside (URLs included), or 'unknown' for a
    value that holds no string (a number, an empty object): restriction only, judged in full (an unknown label
    closes the record too).  Inside a licence object that holds a label field (``{"name": "CC0", "url": ...}``),
    a field that accompanies the label (``exports.licence_aux_field``: 'url', 'note', 'holder' ..., whole words) is
    no label: it is judged restriction only as rights text (``_value_restrictions``: an NC / ND deed path closes).
    Any licence field but the exact key ``license`` is also outside the known version-file schema
    (``VERSION_FILE_SCHEMA``, review round 5, repair 5), which closes the record whatever it holds.  Also returns the
    label text of every licence field (the exact key's included) in ``exports.licence_match_text`` form, so the
    caller can tell when the fields disagree."""
    from ..exports import licence_aux_field, licence_match_text, open_licence_url
    labels: List[Dict[str, Any]] = []
    texts: List[str] = []
    for k, v in j.items():
        if not _is_licence_field(k):
            continue
        found: List[str] = []
        aux: List[Tuple[str, str]] = []
        stack: List[Tuple[str, Any]] = [(str(k), v)]
        while stack:
            where, x = stack.pop()
            if isinstance(x, Mapping):
                labelled = any(_licence_key_name(kk) in _LICENCE_LABEL_FIELDS and isinstance(vv, str) and vv.strip()
                               for kk, vv in x.items())
                for kk, vv in reversed(list(x.items())):
                    sub = "%s.%s" % (where, kk)
                    if (labelled or (isinstance(vv, str) and open_licence_url(vv))) and licence_aux_field(kk) \
                            and _licence_key_name(kk) not in _LICENCE_LABEL_FIELDS and not _licence_object(kk, vv):
                        aux.extend(_value_restrictions(sub, vv, context="rights")[0])
                    else:
                        stack.append((sub, vv))
            elif isinstance(x, (list, tuple)):
                stack.extend((where + "[%d]" % i, y) for i, y in reversed(list(enumerate(x))))
            elif isinstance(x, str) and x.strip():
                found.append(x.strip())
        texts.extend(licence_match_text(t) for t in found)
        if k == "license":
            continue
        if not found and v is not None and not (isinstance(v, str) and not v.strip()):
            found = ["unknown"]
        labels.extend({"source": "file %r field (a variant of 'license'; restriction only)" % str(k),
                       "licence": t[:300], "evidence": False} for t in found)
        labels.extend({"source": "file %r field (beside a licence label; restriction only)" % where,
                       "licence": t[:300], "evidence": False} for where, t in aux)
    return labels, texts


def _file_restrictions(j: Mapping[str, Any]) -> List[Dict[str, Any]]:
    """Restriction-only labels from the version file's other fields (every field but the licence fields --
    ``_licence_field_labels`` -- and the text fields ``text`` / ``versions``), at any depth
    (``_value_restrictions``; HTML prose judged without its tags, each tag's link and text attributes on their
    own, never as top-level text):

    * a top-level string, or a string in a top-level list, stating an explicit restriction as written
      (``exports.explicit_restriction``: a ``versionNotes`` saying 'non-commercial use only' or '© 2020 ...'; free
      text, so the negation / condition rules for licence labels do not apply);
    * a licence label in a field naming a licence other than the ``license`` spellings ('licenseType',
      'licence_label', 'license_id') or nested at any depth (``{"source": {"license": "CC BY-NC 4.0"}}``,
      ``{"rights": {"License": "CC BY-SA 3.0"}}``, ``{"versionInfo": {"licenseName": ...}}``), judged in full: a
      label that is restricted or unknown closes the record; an open one is added as a restriction-only label too,
      so a label more restrictive than the file's own ``license`` wins and an open one cannot widen it;
    * in ``schema`` (its nodes' 'heTitle' / 'enTitle' / 'key'), free text like any other field (review round 6: every
      string the version-file schema accepts is judged; before, only nested licence labels, flags and keys were);
    * other nested text in a rights field ('rights', 'terms', 'usage', 'permissions' ...) that
      ``exports.licence_verdict`` calls restricted, and other nested free text stating an explicit restriction --
      a URL in either on its path, query and fragment, never its host;
    * a permission listed under a restriction key, and flags and keys stating a restriction
      (``_flag_and_key_restrictions``: ``"noncommercial": true``, ``"commercial_use": false`` or ``0``,
      ``{"commercial_use": {"allowed": false}}``).

    They can only close the record, never open it."""
    out: List[Dict[str, Any]] = []
    for k, v in j.items():
        ks = str(k)
        if ks in _TEXT_FIELDS or _is_licence_field(k):
            continue
        rights = bool(_NESTED_RIGHTS_RE.search(ks))
        named = _names_licence(ks) or _licence_object(ks, v)
        ctx = "licence" if named else "rights" if rights else "text"
        for where, t in _flag_and_key_restrictions(ks, v, label_keys=rights or named, primary=named):
            out.append({"source": "file %r field (restriction only)" % where, "licence": t[:300], "evidence": False})
        closing, open_labels = _value_restrictions(ks, v, context=ctx, top_full=True, html=True)
        for where, t in closing:
            out.append({"source": "file %r field (restriction only)" % where, "licence": t[:300], "evidence": False})
        for where, t in open_labels:
            out.append({"source": "file %r field (a nested licence label; restriction only)" % where,
                        "licence": t[:300], "evidence": False})
    return out


def _with_why(label: Mapping[str, Any]) -> Dict[str, Any]:
    """``label`` -- a restriction-only label that is not open -- with the reason it is not open added to its source
    (``exports.licence_verdict``: the phrase or the link that closed it, 'explicit restriction 'free for personal''),
    so a closure on free text names the words that closed it, not only the whole text (review round 8, D5).  The
    label's text is unchanged; an evidence label or an open one is returned as it is."""
    from ..exports import LICENCE_OPEN, licence_verdict
    d = dict(label)
    lic = str(d.get("licence") or "").strip()
    if d.get("evidence", True) or not lic:
        return d
    verdict, why = licence_verdict(lic)
    if verdict == LICENCE_OPEN or not why:
        return d
    src = str(d.get("source") or "")
    d["source"] = "%s; %s)" % (src[:-1], why) if src.endswith(")") else "%s (%s)" % (src, why)
    return d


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
    variant_labels, licence_texts = _licence_field_labels(j)
    labels.extend(variant_labels)
    labels.extend(_file_restrictions(j))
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
    # the known schema of a version file (``VERSION_FILE_SCHEMA``): any other key, in any case or spelling, or another
    # value form makes the record local-only; its licence stays the edition's own label
    problem = schema_problem(schema_findings(j, VERSION_FILE_SCHEMA, refs=_VERSION_FILE_REFS), "the version file",
                             _FILE_REMEDY)
    if problem:
        reasons.append((R.RIGHTS_LICENCE, R.scrub_paths("licence evidence that cannot be trusted: %s" % problem)))
    if len(set(licence_texts)) > 1:
        reasons.append((R.RIGHTS_LICENCE, "the version file states its licence in several fields that disagree (%s): "
                                          "contradictory licence evidence is never open"
                                          % ", ".join(repr(str(k)) for k in j if _is_licence_field(k))))
    if force_local:
        reasons.append((R.RIGHTS_NOT_KEPT if "kept list" in force_local else R.RIGHTS_LEFT_OUT, force_local))
    if merged:
        reasons.append((R.RIGHTS_MERGED, "a Sefaria 'merged' export (a composite of several versions), not one "
                                         "edition"))
    local = os.path.abspath(str(p))
    # the quarantine markers are checked on the path as found and its absolute form with '..' kept, each also
    # resolved (``exports.gate_paths``): abspath alone removes '..' before a symlink is followed
    decision = R.decide_rights([_with_why(x) for x in labels], tier=tier, path=R.gate_paths(p), force_local=reasons)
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
        licence=chosen, kind=R.KIND_SEFARIA, source_path=p, tier=tier, distribution=decision["distribution"],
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
    duplicates: Tuple[str, ...] = ()   # keys given twice in one object (``_duplicate_reasons``)


def _parse_version_json(b: bytes) -> Tuple[Any, Tuple[str, ...]]:
    """``(data, duplicate keys)`` of a version file's bytes: the keys given twice in one object, exactly as written
    (``json`` keeps only the last value of such a key, so a restrictive licence, note or flag given first would be
    lost).  JSON nested too deeply for the reader raises ValueError, as invalid JSON does (``load_file``), never
    RecursionError."""
    dups: List[str] = []
    try:
        data = json.loads(b.decode("utf-8-sig"), object_pairs_hook=_json_dup_hook(dups, fold=False))
    except RecursionError:
        raise ValueError("RecursionError: nested too deeply") from None
    return data, tuple(dups)


def _duplicate_reasons(duplicates: Sequence[str]) -> List[Tuple[str, str]]:
    """The local-only reason of a version file that gives a key more than once in one object (fail closed: the
    value read is the last, and an earlier one -- a licence, a note, a flag -- could restrict the file)."""
    if not duplicates:
        return []
    return [(R.RIGHTS_LICENCE, "the version file gives the key %r more than once in one object: only the last "
                               "value would count, so a licence or restriction could be lost" % str(duplicates[0]))]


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


def _folded_path(p: str) -> str:
    """An absolute path as climbing rows are compared (``_Evidence.climbing_rows``): normalised, case folded."""
    return os.path.normcase(os.path.normpath(os.path.abspath(p))).casefold()


def _is_manifest_name(name: str) -> bool:
    return name.lower() in {n.lower() for n in MANIFEST_NAMES}


def _same_file(a: Optional[Path], b: Optional[Path]) -> bool:
    return a is not None and b is not None and os.path.normcase(os.path.abspath(str(a))) == \
        os.path.normcase(os.path.abspath(str(b)))


class _Reader:
    """Every JSON file read and parsed at most once per load (keyed by absolute path)."""

    def __init__(self) -> None:
        self._cache: Dict[str, Tuple[bytes, Any, str, Optional[str]]] = {}
        self._duplicates: Dict[str, Tuple[str, ...]] = {}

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
                    data, self._duplicates[k] = _parse_version_json(b)
                except (ValueError, RecursionError) as exc:
                    hit = (b, None, sha, "unreadable JSON (%s)" % R.scrub_paths(
                        exc if isinstance(exc, ValueError) else "RecursionError: nested too deeply"))
                else:
                    hit = (b, data, sha, version_file_problem(data))
            self._cache[k] = hit
        return hit

    def found(self, p: Path, root: Path) -> _Found:
        rel = _relative(p, root)
        b, data, sha, problem = self.read(p)
        dups = self._duplicates.get(os.path.normcase(os.path.abspath(str(p))), ())
        return _Found(path=p, rel=rel, key=norm_relpath(rel), data_bytes=b, data=data, sha256=sha, problem=problem,
                      duplicates=dups)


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
#: Secondary (restriction-only) matches only: a row path naming the file without its '.json' ending.
_MATCH_NO_EXT = "relative path without '.json' (unique)"
#: Secondary (restriction-only) matches only (review round 7): a row path that names the file once its escapes are
#: decoded and invisible characters dropped ('onkelos%5Fgenesis.json', a zero-width space after '.json'), and a
#: row text that names the file's title and versionTitle together ('Onkelos Genesis (Synthetic Edition)').
_MATCH_LOOSE = "relative path once escapes are decoded and invisible characters dropped"
_MATCH_NAME_TEXT = "a text naming its title and versionTitle (unique)"


def _loose_relpath(value: Any) -> str:
    """``norm_relpath`` of ``value`` with percent escapes decoded and format / control characters dropped (a
    zero-width space, a BOM): the path a person meant, for restriction-only ties (``match_manifest``)."""
    from urllib.parse import unquote
    s = unquote(str(value))
    return norm_relpath("".join(ch for ch in s if unicodedata.category(ch) not in ("Cf", "Cc")))


def _loose_relpath_text(value: Any) -> str:
    """A text as ``_loose_relpath`` reads a path, kept whole: percent escapes decoded, format / control characters
    dropped, NFC, backslashes as '/', case folded (``_FileNames.mentions`` searches it for names ending in '.json')."""
    from urllib.parse import unquote
    s = unicodedata.normalize("NFC", unquote(str(value)))
    return "".join(ch for ch in s if unicodedata.category(ch) not in ("Cf", "Cc") or ch in "\t\n\r").replace(
        "\\", "/").casefold()


def _squashed_name(value: Any) -> str:
    """Letters and digits of ``value`` only, case folded (NFKC): 'Onkelos Genesis (Synthetic Edition)' and
    'onkelos genesis - synthetic edition' give the same text."""
    return "".join(ch for ch in unicodedata.normalize("NFKC", str(value or "")).casefold() if ch.isalnum())


def _strip_ci(s: Optional[str]) -> str:
    return unicodedata.normalize("NFC", str(s or "")).strip().casefold()


def match_manifest(files: Sequence[Tuple[str, str, Optional[str], Optional[str], Optional[str]]],
                   rows: Sequence[ManifestRow], *,
                   conflicts: Optional[Dict[int, List[Dict[str, Any]]]] = None,
                   secondary: Optional[Dict[int, List[Tuple[int, str]]]] = None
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
    ``secondary`` (when given) receives, per file, ``[(row index, how)]`` of every row matched to NO file that
    still names this file (a row pinning another sha256 excluded): by its relative path or path tail or sha256;
    or -- only for a row whose path is a bare file name, or that has no path -- by a file name or a title +
    versionTitle that exactly one of the files given bears (the primary passes' uniqueness rule; a path tail
    too must name exactly one file); or by its path without the '.json' ending ('Onkelos/onkelos_genesis' for
    'Onkelos/onkelos_genesis.json', whole or as a tail), when exactly one file is so named.  Such a row
    contradicts the row that matched (a second, restrictive or excluding row for the same file) and is applied
    as restriction-only evidence.  A row whose multi-segment path names another (absent) file never names this
    one by a shared file name ('Mikraot Gedolot.json' is borne by many Sefaria editions); since review round 7 it
    still names it by a title + versionTitle that exactly one file bears (the same edition listed under another
    path), and any row names it, restriction only, by a path that matches once escapes are decoded and invisible
    characters dropped (``_loose_relpath``: whole, or as a tail naming one file) or by a path value that holds the
    file's title and versionTitle together and nothing else (``_squashed_name``: 'Onkelos Genesis (Synthetic
    Edition)', one file so named).  Since review round 8 a row that IS matched to a file and whose title +
    versionTitle are those of exactly one OTHER file (its path names one edition, its title another) names that other
    file too, restriction only, unless the row pins a sha256 the other file does not have.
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

    def no_ext(row: ManifestRow, fi: int) -> Optional[str]:
        fk = files[fi][0]
        if not fk.endswith(".json"):
            return None
        stem = fk[:-len(".json")]
        for (_, v) in row.paths:
            rk = norm_relpath(v)
            if rk and not rk.endswith(".json") and (
                    rk == stem or rk.endswith("/" + stem) or stem.endswith("/" + rk)):
                return v
        return None

    def title(row: ManifestRow, fi: int) -> Optional[str]:
        if not (row.title and row.version_title):
            return None
        if _strip_ci(row.title) == _strip_ci(files[fi][3]) and _strip_ci(row.version_title) == _strip_ci(files[fi][4]):
            return row.path or "(title + versionTitle)"
        return None

    def loose(row: ManifestRow, fi: int) -> Optional[str]:
        fk = files[fi][0]
        for (_, v) in row.paths:
            lk = _loose_relpath(v)
            if lk and lk != norm_relpath(v) and (lk == fk or lk.endswith("/" + fk)
                                                 or ("/" in lk and fk.endswith("/" + lk))):
                return v
        return None

    def name_text(row: ManifestRow, fi: int) -> Optional[str]:
        t, vt = _squashed_name(files[fi][3]), _squashed_name(files[fi][4])
        if not (t and vt):
            return None
        for (_, v) in row.paths:
            if _squashed_name(v) in (t + vt, vt + t):
                return v
        return None

    run(_MATCH_EXACT, exact)
    run(_MATCH_SUFFIX, suffix)
    run(_MATCH_SHA, sha)
    run(_MATCH_BASENAME, basename, unique=lambda fi: n_base[_basename_key(files[fi][0])] == 1)
    run(_MATCH_TITLE, title, unique=lambda fi: n_title[(_strip_ci(files[fi][3]), _strip_ci(files[fi][4]))] == 1)
    for fi in list(conf):
        if fi in matched:
            conf[fi] = [c for c in conf[fi] if c["row"] != matched[fi][0]]
    amb_out = [a for ri, a in sorted(ambiguous.items()) if ri not in row_done]
    if secondary is not None:
        used = {ri for ri, _h, _v in matched.values()}
        amb_files = {(a["row"], rel) for a in amb_out for rel in a["files"]}
        conf_pairs = {(c["row"], fi) for fi, lst in conf.items() for c in lst}
        matched_file = {ri: fi for fi, (ri, _h, _v) in matched.items()}
        for ri, row in enumerate(rows):
            if ri in used:
                # review round 8: the row's title + versionTitle naming another file restrict that file too
                for fi in range(len(files)):
                    if fi == matched_file[ri] or (ri, files[fi][1]) in amb_files or (ri, fi) in conf_pairs:
                        continue
                    if row.sha256 and row.sha256 != (files[fi][2] or ""):
                        continue
                    if title(row, fi) is not None and n_title[(_strip_ci(files[fi][3]),
                                                               _strip_ci(files[fi][4]))] == 1:
                        secondary.setdefault(fi, []).append((ri, _MATCH_TITLE))
                continue
            row_keys = [norm_relpath(v) for (_, v) in row.paths]
            # a row with a multi-segment path names a file by that path (or its tail / a sha256) only
            bare = not any("/" in k for k in row_keys if k)
            n_tail = sum(1 for fj in range(len(files)) if suffix(row, fj) is not None)
            n_stem = sum(1 for fj in range(len(files)) if no_ext(row, fj) is not None)
            n_loose = sum(1 for fj in range(len(files)) if loose(row, fj) is not None)
            n_named = sum(1 for fj in range(len(files)) if name_text(row, fj) is not None)
            passes: List[Tuple[str, Callable[[ManifestRow, int], Optional[str]], Optional[Callable[[int], bool]]]] = [
                (_MATCH_EXACT, exact, None), (_MATCH_SUFFIX, suffix, lambda fi: n_tail == 1), (_MATCH_SHA, sha, None),
                (_MATCH_NO_EXT, no_ext, lambda fi: n_stem == 1), (_MATCH_LOOSE, loose, lambda fi: n_loose == 1),
                (_MATCH_NAME_TEXT, name_text, lambda fi: n_named == 1),
                (_MATCH_TITLE, title, lambda fi: n_title[(_strip_ci(files[fi][3]), _strip_ci(files[fi][4]))] == 1)]
            if bare:
                passes += [(_MATCH_BASENAME, basename, lambda fi: n_base[_basename_key(files[fi][0])] == 1)]
            for fi in range(len(files)):
                if (ri, files[fi][1]) in amb_files or (ri, fi) in conf_pairs:
                    continue
                if row.sha256 and row.sha256 != (files[fi][2] or ""):
                    continue
                for how, cand, unique in passes:
                    if cand(row, fi) is not None and (unique is None or unique(fi)):
                        secondary.setdefault(fi, []).append((ri, how))
                        break
    return matched, amb_out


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
    """The licence manifests that apply to the files of folder ``start``: every one in ``start`` and in every
    folder above it up to ``evidence_stop`` (inclusive), topmost folder first (within one folder, the
    preferred name first: ``find_manifests``).  Several manifests in one folder all apply: the most
    restrictive label wins and any invalid one makes the files below it local_only."""
    d = Path(os.path.abspath(str(start)))
    if not d.is_dir():
        d = d.parent
    stop = evidence_stop(d)
    per_folder: List[List[Path]] = []
    while True:
        ms = find_manifests(d)
        if ms:
            per_folder.append(ms)
        if (stop is not None and _same_file(d, stop)) or d.parent == d:
            break
        d = d.parent
    return [m for ms in reversed(per_folder) for m in ms]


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
    #: file index -> [(row index, how)] of rows matched to no file that still name it (``match_manifest``)
    secondary_by_file: Dict[int, List[Tuple[int, str]]] = field(default_factory=dict)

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
        #: review round 9: the file a row climbing out of its manifest's folder names (absolute, normalised, case
        #: folded) -> [(manifest context, row index)] (``_climbing_rows``), and the marked roots already searched
        self._climbing: Dict[str, List[Tuple[_ManifestCtx, int]]] = {}
        self._searched: Set[str] = set()

    def context(self, folder: Path, mpath: Path) -> _ManifestCtx:
        k = os.path.normcase(os.path.abspath(str(mpath))) + "|" + os.path.normcase(os.path.abspath(str(folder)))
        ctx = self._ctx.get(k)
        if ctx is None:
            man = read_manifest_rows(folder, mpath)
            man.problems = [R.scrub_paths(x) for x in man.problems]
            man.invalid = [R.scrub_paths(x) for x in man.invalid]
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
            secondary: Dict[int, List[Tuple[int, str]]] = {}
            matched, amb = match_manifest(keyed, man.rows, conflicts=conflicts, secondary=secondary)
            rel_index = {f.rel: i for i, f in enumerate(files)}
            amb_by_file: Dict[int, List[int]] = {}
            for a in amb:
                for rel in a["files"]:
                    amb_by_file.setdefault(rel_index[rel], []).append(a["row"])
            # review round 8 (D2): a row's text naming another file of this folder (not the files the row itself
            # names) is a statement nobody reads: the manifest is invalid, every file below it local_only
            own: Dict[int, Set[int]] = {}
            for fi, (ri, _h, _v) in matched.items():
                own.setdefault(ri, set()).add(fi)
            tied = list(secondary.items()) + [(fi, [(c["row"], "") for c in cs]) for fi, cs in conflicts.items()]
            for fi, lst in tied:
                for ri, _h in lst:
                    own.setdefault(ri, set()).add(fi)
            for fi, ris in amb_by_file.items():
                for ri in ris:
                    own.setdefault(ri, set()).add(fi)
            other = _other_file_problem(man.path.name if man.path is not None else "the licence manifest", man.rows,
                                        files, own, man.top_texts) if (man.rows or man.top_texts) and files else None
            if other:
                man.invalid.append(R.scrub_paths(other))
            by_key: Dict[str, int] = {}
            for i, f in enumerate(files):
                by_key.setdefault(f.key, i)
            ctx = _ManifestCtx(folder=Path(os.path.abspath(str(folder))), manifest=man, files=files, by_key=by_key,
                               matched=matched, conflicts={fi: c for fi, c in conflicts.items() if c},
                               ambiguous=amb, ambiguous_by_file=amb_by_file, secondary_by_file=secondary)
            self._ctx[k] = ctx
            for r, _fld, v in _climbing_rows(man.rows):
                # the path as the matcher reads one (escapes decoded, invisible characters dropped, '\\' as '/');
                # compared case folded
                target = os.path.normpath(os.path.join(str(ctx.folder), *_loose_relpath(v).split("/")))
                self._climbing.setdefault(_folded_path(target), []).append((ctx, r.index))
        return ctx

    def climbing_rows(self, cands: Sequence[Path]) -> List[Tuple[_ManifestCtx, int]]:
        """The rows of other folders' manifests that climb out of their folder and name one of ``cands`` (a file as
        supplied and as resolved; review round 9).  The manifests below the nearest folder holding a
        ``.trilingual-root`` marker are read first (once per marked root), so a single file loaded on its own sees
        them too; without a marker, only the manifests already read for this load count."""
        for c in cands:
            stop = evidence_stop(c.parent)
            if stop is None or not (stop / R.ROOT_MARKER).exists():
                continue
            key = _folded_path(str(stop))
            if key in self._searched:
                continue
            self._searched.add(key)
            for dirpath, dirnames, filenames in os.walk(str(stop)):
                dirnames[:] = [x for x in dirnames if x != ".git"]
                if any(_is_manifest_name(n) for n in filenames):
                    for m in find_manifests(Path(dirpath)):
                        self.context(Path(dirpath), m)
        out: List[Tuple[_ManifestCtx, int]] = []
        for c in cands:
            for hit in self._climbing.get(_folded_path(str(c)), []):
                if hit not in out:
                    out.append(hit)
        return out

    def _apparent_chain(self, d: Path) -> List[_ManifestCtx]:
        mpaths = manifest_chain(d)
        if self.override is not None:
            ofolder, opath = self.override
            ofolder = Path(os.path.abspath(str(ofolder)))
            if d == ofolder or ofolder in d.parents:
                # ``manifest_path`` replaces the folder's preferred manifest only: any other manifest-named
                # file in that folder still applies (never ignored)
                replaced = find_manifest(ofolder)
                mpaths = [m for m in mpaths if not _same_file(m, replaced) and not _same_file(m, opath)]
                above = [m for m in mpaths if m.parent in ofolder.parents]
                same = [m for m in mpaths if _same_file(m.parent, ofolder)]
                below = [m for m in mpaths if m not in above and m not in same]
                mpaths = above + [opath] + same + below
                return [self.context(ofolder if _same_file(m, opath) else m.parent, m) for m in mpaths]
        return [self.context(m.parent, m) for m in mpaths]

    def _overridden(self) -> set:
        """Real path of the manifest ``manifest_path`` replaces (never read back in through a resolved path)."""
        if self.override is None:
            return set()
        m = find_manifest(self.override[0])
        if m is None or _same_file(m, self.override[1]):
            return set()
        return {os.path.normcase(os.path.realpath(str(m)))}

    def chain(self, *folders: Path) -> List[_ManifestCtx]:
        """The manifests governing files of ``folders`` (a file's folder as supplied, and its resolved folder):
        ``manifest_chain`` of each folder as supplied AND as resolved (``os.path.realpath``: a folder reached
        through a symlink or Windows junction is governed by the manifests above its real location too), each
        manifest once (by real path), apparent chain first."""
        dirs = [Path(os.path.abspath(str(f))) for f in folders if f is not None]
        k = "|".join(os.path.normcase(str(d)) for d in dirs)
        hit = self._chains.get(k)
        if hit is None:
            hit = []
            seen = self._overridden()
            starts: List[Path] = []
            for d in dirs:
                for x in (d, Path(os.path.realpath(str(d)))):
                    if not any(os.path.normcase(str(x)) == os.path.normcase(str(y)) for y in starts):
                        starts.append(x)
            for i, d in enumerate(starts):
                ctxs = self._apparent_chain(d) if i == 0 else [self.context(m.parent, m) for m in manifest_chain(d)]
                for c in ctxs:
                    rk = os.path.normcase(os.path.realpath(str(c.manifest.path))) if c.manifest.path is not None \
                        else None
                    is_override = self.override is not None and _same_file(c.manifest.path, self.override[1])
                    if rk is not None and rk in seen and not (i == 0 and is_override):
                        continue
                    if rk is not None:
                        seen.add(rk)
                    hit.append(c)
            self._chains[k] = hit
        return hit

    @staticmethod
    def _under(p: Path, folder: Path) -> bool:
        a = os.path.normcase(os.path.abspath(str(p)))
        b = os.path.normcase(os.path.abspath(str(folder)))
        return a.startswith(b.rstrip(os.sep) + os.sep)

    def _file_in(self, ctx: _ManifestCtx, cands: Sequence[Path]) -> Tuple[Path, Optional[int]]:
        """Which spelling of the file (as supplied / resolved) ``ctx`` describes, and its index there: the first
        that a row of ``ctx`` matched, else the first below ``ctx.folder``."""
        below = [c for c in cands if self._under(c, ctx.folder)]
        for c in below:
            fi = ctx.by_key.get(norm_relpath(_relative(c, ctx.folder)))
            if fi is not None and fi in ctx.matched:
                return c, fi
        for c in below:
            fi = ctx.by_key.get(norm_relpath(_relative(c, ctx.folder)))
            if fi is not None:
                return c, fi
        return (below[0] if below else cands[0]), None

    def assess(self, p: Path, sha: str, entry_root: Path) -> Dict[str, Any]:
        """Labels, local-only reasons, provenance and evidence root of one version file.  The file is governed by
        the manifests above it as supplied AND above its resolved location (a symlink / Windows junction to the
        file or to any folder above it), each manifest once."""
        ap = Path(os.path.abspath(str(p)))
        rp = Path(os.path.realpath(str(p)))
        cands = [ap] + ([rp] if os.path.normcase(str(rp)) != os.path.normcase(str(ap)) else [])
        chain = self.chain(*[c.parent for c in cands])
        if chain:
            ev_root, how_root = chain[0].folder, "the topmost licence manifest's folder"
        else:
            marker = evidence_stop(p.parent)
            if marker is None and len(cands) > 1:
                marker = evidence_stop(rp.parent)
            if marker is not None and (marker / R.ROOT_MARKER).exists():
                ev_root, how_root = marker, "the folder holding %s" % R.ROOT_MARKER
            else:
                ev_root, how_root = Path(os.path.abspath(str(entry_root))), "the folder imported (no licence manifest)"
        rel = _relative(next((c for c in cands if self._under(c, ev_root)), p), ev_root)
        labels: List[Dict[str, Any]] = []
        reasons: List[Tuple[str, str]] = []
        entries: List[Dict[str, Any]] = []
        mismatches: List[Dict[str, Any]] = []
        for ctx in chain:
            man = ctx.manifest
            mlabel = _relative(man.path, ev_root) if man.path is not None else None
            fp, fi = self._file_in(ctx, cands)
            frel = _relative(fp, ctx.folder)
            entry: Dict[str, Any] = {"manifest": mlabel, "manifest_sha256": man.sha256, "manifest_shape": man.shape,
                                     "has_kept_list": man.has_kept_list, "relative_path": frel}
            if fp is not cands[0]:
                entry["reached_through"] = "the file's resolved location (symlink or junction)"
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
                for fld, txt in row.restrictions:
                    labels.append({"source": "%s (row %d, field %r; restriction only)" % (mlabel, ri, fld),
                                   "licence": txt, "evidence": False})
                if row.kept is False:
                    reasons.append((R.RIGHTS_LEFT_OUT, "the owner's licence manifest %s lists this file as left out "
                                                       "(%s)" % (mlabel, _describe(row))))
                    entry["decision"] = "left out"
                else:
                    entry["decision"] = "row applies"
                if row.invalid:
                    entry["row_outside_schema"] = list(row.invalid)
                    reasons.append(_row_schema_reason(mlabel, ri, row, "names this file"))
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
                        if row.invalid:
                            reasons.append(_row_schema_reason(mlabel, ri, row, "may name this file (ambiguous)"))
                if man.has_kept_list:
                    reasons.append((R.RIGHTS_NOT_KEPT, "not on the kept list of the owner's licence manifest (%s)"
                                    % mlabel))
                    entry.setdefault("decision", "not on the kept list")
                else:
                    entry.setdefault("decision", "not listed")
            for ri, how in (ctx.secondary_by_file.get(fi) or []) if fi is not None else []:
                # A row matched to no file that still names this one (a second row for the same file: restrictive,
                # excluding, or naming it another way): its labels can only restrict, its exclusion applies.
                row = man.rows[ri]
                entry.setdefault("rows_also_naming_this_file", []).append({"row": ri, "named_by": how,
                                                                          "kept": row.kept})
                for fld, lab in list(row.licences) + list(row.restrictions):
                    labels.append({"source": "%s (row %d, also names this file by %s; restriction only)"
                                             % (mlabel, ri, how), "licence": lab, "evidence": False})
                if row.kept is False:
                    reasons.append((R.RIGHTS_LEFT_OUT, "%s row %d (%s) also names this file (by %s) and lists it "
                                                       "as left out" % (mlabel, ri, row.section, how)))
                    entry["decision"] = "left out (another row)"
                if row.invalid:
                    reasons.append(_row_schema_reason(mlabel, ri, row, "also names this file (by %s)" % how))
            for fld, lab in man.restrictions:
                labels.append({"source": "%s (manifest-level field %r; restriction only)" % (mlabel, fld),
                               "licence": lab, "evidence": False})
            if man.is_invalid:
                # A present manifest that cannot be read / trusted governs every version file below its folder:
                # it never opens one by failing (owner manifest or an ancestor's, file or folder entry point).
                entry["manifest_invalid"] = list(man.invalid)
                entry["decision"] = "manifest unreadable or invalid"
                reasons.append((R.RIGHTS_MANIFEST_INVALID,
                                "the licence manifest %s is present but cannot be used as licence evidence (%s): "
                                "every version file below its folder is local_only"
                                % (mlabel, "; ".join(man.invalid))))
            entries.append(entry)
        outside: List[Dict[str, Any]] = []
        for ctx, ri in self.climbing_rows(cands):
            # review round 9: a row of another folder's manifest whose path climbs out of its folder and names this
            # file: restriction only (its manifest is invalid for the files below its own folder)
            if any(ctx is c for c in chain):
                continue
            row = ctx.manifest.rows[ri]
            mlabel = _relative(ctx.manifest.path, ev_root) if ctx.manifest.path is not None else None
            for fld, lab in list(row.licences) + list(row.restrictions):
                labels.append({"source": "%s (row %d, a path outside its folder naming this file; restriction only)"
                                         % (mlabel, ri), "licence": lab, "evidence": False})
            if row.kept is False:
                reasons.append((R.RIGHTS_LEFT_OUT, "%s row %d (%s) names this file by a path outside its own folder "
                                                   "and lists it as left out" % (mlabel, ri, row.section)))
            if row.invalid:
                reasons.append(_row_schema_reason(mlabel, ri, row, "names this file by a path outside its folder"))
            outside.append({"manifest": mlabel, "manifest_sha256": ctx.manifest.sha256, "row": ri, "kept": row.kept})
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
        if outside:
            prov["manifest_rows_outside_their_folder"] = outside
        if mismatches:
            prov["manifest_digest_mismatch"] = mismatches
        return {"labels": labels, "reasons": reasons, "prov": prov, "ev_root": ev_root, "rel": rel,
                "chain": chain, "entries": entries}


def _row_schema_reason(mlabel: Optional[str], ri: int, row: ManifestRow, how: str) -> Tuple[str, str]:
    """The local-only reason of a manifest row outside the known row schema (``MANIFEST_ROW_SCHEMA``) that names a
    file: a key or value the gate does not know could carry a licence or restriction it cannot read."""
    return (R.RIGHTS_MANIFEST_INVALID, R.scrub_paths(
        "%s row %d (%s) %s but holds metadata outside the known row schema (a key or value form not seen in real "
        "manifests: %s%s): the file is local_only. %s" % (mlabel, ri, row.section, how, "; ".join(row.invalid[:3]),
                                                          " (and %d more)" % (len(row.invalid) - 3)
                                                          if len(row.invalid) > 3 else "", _ROW_REMEDY)))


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
    #: Present licence manifests (at or above the folder) that cannot be read / trusted: ``{file, folder,
    #: invalid}``; every record below such a manifest's folder is local_only (``manifest_unreadable_or_invalid``).
    invalid_manifests: List[Dict[str, Any]] = field(default_factory=list)
    #: Rows of the primary manifest matched to no file that still name a loaded file another row matched (a
    #: second, restrictive or excluding row for the same file): applied to it as restriction-only evidence.
    contradicting_rows: List[Dict[str, Any]] = field(default_factory=list)
    #: Folders (at or above the folder imported, or below it) holding more than one licence manifest
    #: (``LICENCE_MANIFEST.json`` beside ``LICENSE_MANIFEST.json``, or case variants): ``{folder, files}``.  All
    #: of them apply (most restrictive wins; an invalid one makes the files below it local_only); the owner's
    #: statement is ambiguous, so coverage is not complete.
    several_manifests: List[Dict[str, Any]] = field(default_factory=list)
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
        if self.invalid_manifests:
            out["manifests_invalid"] = [dict(m) for m in self.invalid_manifests]
        if self.contradicting_rows:
            out["rows_naming_files_matched_by_another_row"] = [dict(r) for r in self.contradicting_rows]
        if self.several_manifests:
            out["folders_with_several_manifests"] = [dict(m) for m in self.several_manifests]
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
        out["complete"] = ok and not self.invalid_manifests and not self.contradicting_rows and \
            not self.several_manifests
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
        for m in self.invalid_manifests:
            out.append("licence manifest %s cannot be used (%s): the records below its folder are local_only"
                       % (m.get("file"), "; ".join(m.get("invalid") or [])))
        for m in self.several_manifests:
            out.append("folder %s holds %d licence manifests (%s): all apply, the most restrictive wins"
                       % (m.get("folder"), len(m.get("files") or []), ", ".join(m.get("files") or [])))
        for r in self.contradicting_rows:
            out.append("licence manifest row %s (%s) names %s, which row %s already matched: applied to it as "
                       "restriction-only evidence%s" % (r.get("row"), r.get("section"), r.get("path"),
                                                       r.get("matched_row"),
                                                       " (it lists the file as left out)" if r.get("kept") is False
                                                       else ""))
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
                "invalid_manifests": [dict(m) for m in self.invalid_manifests],
                "contradicting_rows": [dict(r) for r in self.contradicting_rows],
                "several_manifests": [dict(m) for m in self.several_manifests],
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
        # review round 9: every manifest governing a loaded file is read before any file is judged, so a row of one
        # folder's manifest that climbs out to a file of another loaded folder applies to it (``climbing_rows``)
        ev.chain(f.path.parent, Path(os.path.realpath(str(f.path))).parent)
    for f in versions:
        a = ev.assess(f.path, f.sha256, d)
        for ctx in a["chain"]:
            infos.setdefault(os.path.normcase(str(ctx.manifest.path)), _manifest_info(ctx, a["ev_root"]))
        try:
            rec = _record_from_json(f.path, f.data_bytes, f.data, manifest_licence=None,
                                    licence=licence, tier=tier, record_id=None, numbering=R.NUMBERING_SEFARIA,
                                    known=known, manifest_labels=a["labels"],
                                    force_reasons=list(a["reasons"]) + _duplicate_reasons(f.duplicates),
                                    provenance=a["prov"], input_root=a["ev_root"], apply_profile=apply_profile)
        except (ValueError, OSError, TypeError, RecursionError) as exc:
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
    for ctx in chain_d:                                  # manifests at / above the folder, even with no record
        infos.setdefault(os.path.normcase(str(ctx.manifest.path)),
                         _manifest_info(ctx, chain_d[0].folder if chain_d else d))
    rep.manifests = [infos[k] for k in sorted(infos, key=lambda k: (infos[k]["folder"].count("/"), infos[k]["folder"]))]
    rep.invalid_manifests = [{"file": m.get("file"), "folder": m.get("folder"), "invalid": list(m.get("invalid") or [])}
                             for m in rep.manifests if m.get("invalid")]
    by_folder: Dict[str, List[str]] = {}
    for m in rep.manifests:
        by_folder.setdefault(str(m.get("folder")), []).append(str(m.get("file")))
    rep.several_manifests = [{"folder": f, "files": sorted(fs)} for f, fs in by_folder.items() if len(fs) > 1]
    if primary is not None:
        rep.evidence_root = "the topmost licence manifest's folder (%s)" % R.safe_name(primary.folder.name)
        d_in = next((x for x in (Path(os.path.abspath(str(d))), Path(os.path.realpath(str(d))))
                     if _same_file(x, primary.folder) or _Evidence._under(x, primary.folder)), d)
        prefix = norm_relpath(_relative(d_in, primary.folder)) if not _same_file(d_in, primary.folder) else ""
        applied = primary.applied_rows()
        conflict_rows = {c["row"] for lst in primary.conflicts.values() for c in lst}
        amb_rows = {a["row"]: a for a in primary.ambiguous}
        loaded_keys = {os.path.normcase(os.path.realpath(str(f.path))) for f in versions}
        second: Dict[int, List[Tuple[int, str]]] = {}
        for fi, lst in primary.secondary_by_file.items():
            if os.path.normcase(os.path.realpath(str(primary.files[fi].path))) not in loaded_keys:
                continue
            for ri, how in lst:
                second.setdefault(ri, []).append((fi, how))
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
            elif ri in second:
                fi, how = second[ri][0]
                other = next((r0 for f0, (r0, _h, _v) in primary.matched.items() if f0 == fi), None)
                reason = ("names %s (by %s), which %s: applied to it as restriction-only evidence"
                          % (primary.files[fi].rel, how, "row %d matched" % other if other is not None else
                             "another row matched"))
                for fi2, how2 in second[ri]:
                    other2 = primary.matched.get(fi2, (None,))[0]
                    rep.contradicting_rows.append({"row": ri, "section": row.section, "kept": row.kept,
                                                   "path": primary.files[fi2].rel, "named_by": how2,
                                                   "matched_row": other2})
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
        if rep.several_manifests:
            extra.append("%d folder(s) hold more than one licence manifest: all apply, the most restrictive wins "
                         "(sefaria.load_report(...).several_manifests)" % len(rep.several_manifests))
        if rep.invalid_manifests:
            extra.append("licence manifest(s) present but unreadable or invalid: %d (the records below their folders "
                         "are local_only; sefaria.load_report(...).invalid_manifests)" % len(rep.invalid_manifests))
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
    a version file, or when it cannot be read: invalid JSON, or nesting too deep to read).  The licence manifests
    in its folder and above it apply exactly as for a directory import (``manifest_chain``; each matched over every
    version file below its own folder), so the record's
    licence, distribution and provenance do not depend on the entry point.  ``known``: the table of known
    editions / labels (default: the vendored one; ``()`` for none).  ``manifest_licence`` and ``licence``
    (caller) are restriction-only labels: they can make the record stricter, never more open."""
    p = Path(path)
    data_bytes = p.read_bytes()
    j, dups = _parse_version_json(data_bytes)
    ev = _Evidence()
    a = ev.assess(p, hashlib.sha256(data_bytes).hexdigest(), p.parent)
    try:
        return _record_from_json(p, data_bytes, j, manifest_licence=manifest_licence, licence=licence, tier=tier,
                                 record_id=record_id, numbering=numbering, known=known, manifest_labels=a["labels"],
                                 force_reasons=list(a["reasons"]) + _duplicate_reasons(dups), provenance=a["prov"],
                                 input_root=a["ev_root"], apply_profile=apply_profile)
    except RecursionError:
        # a text nested too deeply to read (hundreds of list levels): unreadable, as invalid JSON is, never a
        # RecursionError (review round 6; ``load_report`` lists such a file under ``load_errors``)
        raise ValueError("%s: RecursionError: nested too deeply to read" % p.name) from None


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
