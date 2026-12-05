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

Licence: the *most restrictive* of the labels seen wins (``licence_rank``: NonCommercial / NoDerivatives >
unknown > ShareAlike > Attribution > Public Domain / CC0).  The labels are the file's own ``license``, the
owner's ``LICENCE_MANIFEST.json`` in the directory (read tolerantly: ``{"files": {...}}``, a list of
entries, or ``{filename: licence}``), the vendored table of known labels and relabels
(``vendored/sefaria_known_licences.json``: e.g. Sefaria relabelled the Torat Emet Onkelos from Public
Domain to CC-BY-NC in Nov 2026; Targum Sheni and Neofiti are 'unknown'; Pseudo-Jonathan is Public Domain
but flagged 'upstream unclear') and a ``licence`` given by the caller.  Every label seen, its source and
the winner are kept in ``record.licence_decision``.  No label -> ``unknown`` -> ``local_only``.  Each
file is one record (one edition); records are never pooled.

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
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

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
# Licence manifest
# ---------------------------------------------------------------------------------------------------

_NAME_KEYS = ("file", "filename", "file_name", "path", "name", "local_name", "local_file", "json")
_LIC_KEYS = ("licence", "license", "licence_id", "license_id", "spdx", "rights", "licence_name", "license_name")


def _entry_licence(val: Any) -> Optional[str]:
    if isinstance(val, str):
        return val.strip() or None
    if isinstance(val, dict):
        for k in _LIC_KEYS:
            v = val.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()
            if isinstance(v, dict):
                for kk in ("id", "name", "spdx", "label"):
                    if isinstance(v.get(kk), str) and v[kk].strip():
                        return v[kk].strip()
    return None


def _entry_name(val: Any) -> Optional[str]:
    if isinstance(val, dict):
        for k in _NAME_KEYS:
            v = val.get(k)
            if isinstance(v, str) and v.strip():
                return v.strip()
    return None


def read_manifest(directory: Union[str, Path]) -> Tuple[Dict[str, str], List[str]]:
    """``({file basename (lower case): licence}, problems)`` from a licence manifest, read tolerantly.
    A missing manifest gives ``({}, [])``; an unreadable one gives ``({}, [problem])``."""
    d = Path(directory)
    path = None
    for n in MANIFEST_NAMES:
        for cand in (d / n, d / n.lower()):
            if cand.is_file():
                path = cand
                break
        if path:
            break
    if path is None:
        return {}, []
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        return {}, ["%s unreadable (%s); per-file licences used" % (path.name, exc)]
    pairs: List[Tuple[Optional[str], Any]] = []

    def take_list(items: Iterable[Any]) -> None:
        for e in items:
            pairs.append((_entry_name(e), e))

    if isinstance(data, list):
        take_list(data)
    elif isinstance(data, dict):
        container = None
        for k in ("files", "entries", "records", "items", "manifest"):
            if k in data:
                container = data[k]
                break
        if isinstance(container, dict):
            pairs.extend(container.items())
        elif isinstance(container, list):
            take_list(container)
        else:
            pairs.extend((k, v) for k, v in data.items() if str(k).lower().endswith(".json"))
    out: Dict[str, str] = {}
    problems: List[str] = []
    for name, val in pairs:
        if not name:
            name = _entry_name(val)
        lic = _entry_licence(val)
        if not name:
            continue
        base = Path(str(name).replace("\\", "/")).name.lower()
        if lic:
            out[base] = lic
        else:
            problems.append("manifest entry %s has no licence" % base)
    return out, problems


# ---------------------------------------------------------------------------------------------------
# Known labels and the most-restrictive rule
# ---------------------------------------------------------------------------------------------------

@lru_cache(maxsize=1)
def known_licences() -> Tuple[Dict[str, Any], ...]:
    """The vendored table of known Sefaria licence labels / relabels (entries in match order)."""
    data = json.loads(KNOWN_LICENCES_PATH.read_text(encoding="utf-8"))
    return tuple(data.get("entries", []))


def match_known_licence(meta: Mapping[str, Any],
                        table: Optional[Sequence[Mapping[str, Any]]] = None) -> Optional[Dict[str, Any]]:
    """The first table entry whose ``match`` patterns (on 'title', 'versionTitle', 'versionSource' ...) all
    match the file's metadata (case-insensitive); None when none does."""
    for e in (known_licences() if table is None else table):
        m = e.get("match") or {}
        if m and all(re.search(pat, str(meta.get(k) or ""), re.I) for k, pat in m.items()):
            return dict(e)
    return None


_NC_ND_RE = re.compile(r"(\bnc\b|non-?commercial|\bnd\b|no-?deriv)", re.I)
_CLOSED_RE = re.compile(r"(all rights reserved|proprietary|\bcopyrighted\b)", re.I)
_SA_RE = re.compile(r"(\bsa\b|share-?alike|\bgfdl\b)", re.I)
_PD_RE = re.compile(r"(public domain|\bpd\b|\bcc0\b|cc-?zero)", re.I)


def licence_rank(licence: Optional[str]) -> int:
    """How restrictive a label is: 5 closed / copyrighted, 4 NonCommercial or NoDerivatives, 3 unknown or
    not recognisably open, 2 ShareAlike, 1 other open (Attribution), 0 Public Domain / CC0."""
    s = (licence or "").strip()
    if not s or s.lower() == "unknown":
        return 3
    if _CLOSED_RE.search(s):
        return 5
    if _NC_ND_RE.search(s):
        return 4
    if R.classify_licence(s) == R.DISTRIBUTION_LOCAL:
        return 3
    if _SA_RE.search(s):
        return 2
    if _PD_RE.search(s):
        return 0
    return 1


def decide_licence(labels: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    """``{"rule", "labels_seen", "winner", "licence"}``: the most restrictive of ``labels``
    (``[{"source", "licence", ...}]``; the first of equally restrictive labels wins); no label ->
    'unknown'."""
    seen = []
    for lab in labels:
        lic = str(lab.get("licence") or "").strip()
        if not lic:
            continue
        d = dict(lab)
        d["licence"] = lic
        d["rank"] = licence_rank(lic)
        d["verdict"] = R.classify_licence(lic)
        seen.append(d)
    if not seen:
        seen = [{"source": "no licence label found", "licence": "unknown", "rank": 3,
                 "verdict": R.DISTRIBUTION_LOCAL}]
    win = max(seen, key=lambda d: d["rank"])  # max keeps the first of equal ranks
    return {"rule": "most restrictive label wins", "labels_seen": seen,
            "winner": {"source": win["source"], "licence": win["licence"]}, "licence": win["licence"]}


# ---------------------------------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------------------------------

_EDITION_KEYS = ("title", "heTitle", "versionTitle", "versionTitleInHebrew", "versionSource", "versionNotes",
                 "license", "language", "actualLanguage", "languageFamilyName", "status", "priority", "isSource",
                 "isPrimary", "direction", "categories", "sectionNames", "heSectionNames", "digitizedBySefaria")


def _slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-") or "x"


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


def load_file(path: Union[str, Path], manifest_licence: Optional[str] = None, licence: Optional[str] = None,
              tier: Optional[int] = None, record_id: Optional[str] = None,
              numbering: str = R.NUMBERING_SEFARIA,
              known: Optional[Sequence[Mapping[str, Any]]] = None) -> R.VersionRecord:
    """One Sefaria version file -> one record.  ``known``: the table of known labels (default: the vendored
    one; ``()`` for none).  ``licence`` (caller) is one more label: it can make the record stricter, never
    more open."""
    p = Path(path)
    data_bytes = p.read_bytes()
    j = json.loads(data_bytes.decode("utf-8-sig"))
    if not isinstance(j, dict) or "text" not in j:
        raise ValueError("%s is not a Sefaria version file (no 'text')" % p.name)
    title = str(j.get("title") or p.stem)
    vtitle = str(j.get("versionTitle") or "").strip()
    declared = str(j.get("language") or j.get("actualLanguage") or "und")
    work, classification = classify(title, declared)
    file_lic = (str(j.get("license")).strip() if j.get("license") else "")
    entry = match_known_licence(j, known)
    labels: List[Dict[str, Any]] = []
    if file_lic:
        labels.append({"source": "file 'license' field", "licence": file_lic})
    if manifest_licence:
        labels.append({"source": "LICENCE_MANIFEST.json", "licence": manifest_licence})
    if entry is not None:
        labels.append({"source": "known licence table (%s): %s" % (KNOWN_LICENCES_PATH.name, entry.get("id")),
                       "licence": entry.get("licence"), "reason": entry.get("reason", "")})
    if licence:
        labels.append({"source": "caller (licence=)", "licence": licence})
    decision = decide_licence(labels)
    flags = list(entry.get("flags") or []) if entry else []
    decision["flags"] = flags
    decision["known_entry"] = entry.get("id") if entry else None
    chosen = decision["licence"]
    stricter = None
    notes: List[str] = []
    for lab in decision["labels_seen"]:
        if R.classify_licence(lab["licence"], tier=tier, path=p) == R.DISTRIBUTION_LOCAL:
            stricter = R.DISTRIBUTION_LOCAL
    distinct = sorted({lab["licence"] for lab in decision["labels_seen"]})
    if len(distinct) > 1:
        notes.append("licence: labels disagree (%s); the most restrictive, %r from %s, applies" % (
            "; ".join("%s: %r" % (lab["source"], lab["licence"]) for lab in decision["labels_seen"]),
            chosen, decision["winner"]["source"]))
    if "upstream unclear" in flags:
        notes.append("licence: upstream unclear (%s)" % (entry.get("reason") if entry else ""))
    merged = vtitle.lower() == "merged" or "versions" in j
    if merged:
        notes.append("Sefaria 'merged' export: a composite of several versions, not one edition")
    script = {"he": "Hebr", "arc": "Hebr", "en": "Latn", "fr": "Latn", "de": "Latn", "es": "Latn"}.get(
        declared.lower(), "")
    rec = R.make_record(
        id=record_id or "sefaria-%s--%s" % (_slugify(title), _slugify(vtitle)),
        title="%s (%s)" % (title, vtitle) if vtitle else title,
        language=declared, script=script, classification=classification, numbering=numbering,
        licence=chosen, kind=R.KIND_SEFARIA, source_path=str(p), tier=tier, distribution=stricter,
        source_url=str(j.get("versionSource") or ""),
        sha256=hashlib.sha256(data_bytes).hexdigest(), notes=notes, licence_decision=decision,
    )
    rec.edition = {k: j[k] for k in _EDITION_KEYS if k in j}
    rec.edition.update({"file": p.name, "work": work, "declared_language": declared,
                        "manifest_licence": manifest_licence, "file_licence": file_lic or None,
                        "known_licence_entry": decision["known_entry"], "merged": merged})
    if merged and isinstance(j.get("versions"), list):
        rec.edition["merged_versions"] = j["versions"]
    file_book = book_from_title(title)
    books: List[str] = []
    text = j["text"]
    label = "%s (%s) %s" % (title, vtitle or "?", p.name)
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


def load_dir(directory: Union[str, Path], licence: Optional[str] = None, tier: Optional[int] = None,
             strict: bool = False, known: Optional[Sequence[Mapping[str, Any]]] = None) -> List[R.VersionRecord]:
    """Every ``*.json`` version file of a directory (the licence manifest excluded) -> one record each.
    Files that are not version files are skipped (listed in the first record's notes) unless ``strict``."""
    d = Path(directory)
    manifest, problems = read_manifest(d)
    records: List[R.VersionRecord] = []
    skipped: List[str] = []
    seen: Dict[str, int] = {}
    for p in sorted(d.glob("*.json")):
        if p.name.lower() in {n.lower() for n in MANIFEST_NAMES}:
            continue
        try:
            rec = load_file(p, manifest_licence=manifest.get(p.name.lower()), licence=licence, tier=tier,
                            known=known)
        except (ValueError, OSError) as exc:
            if strict:
                raise
            skipped.append("%s (%s)" % (p.name, exc))
            continue
        if rec.id in seen:
            seen[rec.id] += 1
            rec.id = "%s--%s" % (rec.id, _slugify(p.stem))
        else:
            seen[rec.id] = 1
        if manifest and p.name.lower() not in manifest:
            rec.notes.append("not listed in the licence manifest; the other labels decide")
        records.append(rec)
    if records and (problems or skipped):
        records[0].notes.extend(problems + ["skipped: " + s for s in skipped])
    return records


def load_path(path: Union[str, Path], **kw: Any) -> List[R.VersionRecord]:
    """A directory (all files) or one file."""
    p = Path(path)
    if p.is_dir():
        return load_dir(p, **{k: v for k, v in kw.items() if k in ("licence", "tier", "strict", "known")})
    manifest, _ = read_manifest(p.parent)
    return [load_file(p, manifest_licence=manifest.get(p.name.lower()),
                      **{k: v for k, v in kw.items() if k in ("licence", "tier", "record_id", "numbering", "known")})]


def licence_summary(records: Iterable[R.VersionRecord]) -> Dict[str, Any]:
    """Counts of open / local_only records and, per record, the labels seen and the winner."""
    recs = list(records)
    return {
        "open": sum(1 for r in recs if r.distribution == R.DISTRIBUTION_OPEN),
        "local_only": sum(1 for r in recs if r.distribution != R.DISTRIBUTION_OPEN),
        "records": [{"id": r.id, "file": r.edition.get("file"), "licence": r.licence,
                     "distribution": r.distribution,
                     "labels_seen": [(d.get("source"), d.get("licence"))
                                     for d in r.licence_decision.get("labels_seen", [])],
                     "winner": r.licence_decision.get("winner"), "flags": r.licence_decision.get("flags", [])}
                    for r in recs],
    }
