"""Version records, the licence gate and numbering routes for versional witnesses (never voting).

A *version record* is one edition of one versional witness as read from one source: a SWORD module, one
Sefaria version file, a Text-Fabric corpus or a ``ref<TAB>text`` file.  Records are never merged: two
Sefaria editions of Onkelos are two records, displayed side by side and never counted as votes.

Every record carries ``licence``, ``tier`` and ``distribution`` (``open`` | ``local_only``).  The gate is the
one of ``studio.trilingual.exports.classify_distribution`` (build spec section 6): a path containing
``05_Tier5``, ``Quarantined`` or ``.local-nc-only``, tier >= 5, or a NonCommercial / NoDerivatives /
unknown licence makes a record ``local_only``.  ``filter_open`` re-checks both the stored distribution and
the licence/path on every call, so a record whose fields were edited after loading cannot slip through.

Numbering
---------
Records keep their verses under the *source-native* reference ``(book_slug, chapter, verse)`` in the
record's ``numbering``.  ``lookup_native`` reads that directly.  ``lookup_saints`` routes every native verse
of the book to Saints.Bible numbering and inverts the result:

* ``MT`` / ``ETCBC``  -> Studio Hebrew (MT) -> ``to_saints('hebrew')``;
* ``Sefaria-MT``      -> MT, with Sefaria's own numbering of Exod 20 (23 verses), Deut 5 (30) and Num 25-26
  undone when the record's chapter has exactly those counts (otherwise the chapter is flagged);
* ``KJV`` OT          -> TVTMS ``kjv_to_hebrew`` -> MT -> ``to_saints('hebrew')`` (partial / several targets
  -> uncertain);
* ``KJV`` NT          -> the same number in the Studio Greek NT -> ``to_saints('greek')``; where TVTMS says the
  KJV and Studio-Greek numbering differ, TVTMS's Greek refs are added and the verse is ``uncertain_alignment``;
  a ref the Studio Greek does not have is ``uncertain_alignment`` too;
* ``Vulg-Stuttgart``  -> Clementine (Stuttgart Ps 115:10-19 = Clementine 115:1-10, Ps 147:12-20 =
  147:1-9) -> ``to_saints('latin')``; optional TVTMS Studio-Latin -> Studio-Hebrew cross-check (disagreement
  -> uncertain);
* ``Clementine`` / ``Studio-Greek`` / ``Saints`` -> the Studio stream of that numbering;
* anything else       -> identity assumed and labelled ``uncertain_alignment`` (heuristic).

The TVTMS tables used are the vendored ones unless ``use_tvtms(path)`` (or ``VersionRegistry.from_paths(...,
tvtms_path=...)``) chose another file.

Licence of known SWORD modules: ``Vulgate_HebPs`` is labelled Public Domain by CrossWire / CCEL, but its text
matches the Stuttgart (Weber-Gryson) Vulgate, which the project treats as Tier 5: it loads ``local_only``
(tier 5) unless the owner opts in (``accept_crosswire_pd_label=True`` or env
``CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1``); ``record.licence_decision`` records which, and why.  The CrossWire
Peshitta NT (BFBS 1905, Public Domain) is open; its OT files are empty, so OT books are ``missing_data``.

Rights are decided from the edition's *identity and licence evidence* only (``decide_rights``), never from a
numbering profile: a loader that is told not to apply a profile (``apply_profile=False``) gives the same
licence, tier and distribution.  Evidence that can establish a licence is the source's own label, an
applying row of the owner's licence manifest, or an exact known edition identity; labels given by a caller
or matched by pattern can only restrict.  No evidence -> ``unknown`` -> ``local_only`` with reason
``unverified_edition``; every local-only record lists its reason codes in
``licence_decision['local_only_reasons']`` (``RIGHTS_REASONS``).

Paths: serialised records carry portable provenance only: ``source_path`` is relative to the input root (or
the licence manifest's folder), with forward slashes, and ``source_label`` a display label
(``<root folder name>/<relative path>``; a root named after the user becomes ``<input>``).  The absolute
path the record was read from is kept only in the runtime attribute ``local_path`` (``local_path_of``),
which ``metadata`` / ``summary`` / ``to_dict`` never include.

Export: ``write_records(records, out_dir, open_only=True)`` writes one JSON per record, ``versions-index.json``
and a product marker ``.trilingual-versions-export.json`` (mode ``open`` | ``local_only``, files and sha256).
Open and local-only exports never share a directory: an open export refuses a directory marked local-only
or holding any product JSON whose metadata says local-only (markerless legacy products included), a
local-only export refuses one marked open.  A repeated export removes the stale product files its previous
marker listed, but only when their sha256 still equals the marker's; any stale product file that cannot be
removed safely (changed since, or a markerless legacy product) makes the export fail before anything is
written, asking for a fresh output directory (``ExportIsolationError`` names the offending files).  The
export directory is also checked against the run-marker isolation of ``studio.trilingual.report``
(``check_mode_isolation``): an open export refuses to sit inside, above or beside local-only output, and the
reverse.  The export marker, the index and every product name must be regular files (``lstat``: a symbolic
link, a folder or a special file there is refused, never followed).  Every file is written as bytes with
``\\n`` line ends, so a record has the same bytes and sha256 on every platform.  ``export_index`` reads what an
export holds; ``withdraw_records`` takes records out of it (records a run no longer holds open) and rewrites
notes an older open export wrote naming skipped input files, without rewriting the rest: every file it keeps
must be unchanged since the marker (a CR LF spelling is written back as the recorded LF bytes), and the new
marker records the digest of the bytes each file holds.

Each lookup returns ``{text, status, reason, source_refs, ...}`` with status ``aligned``,
``missing_material`` (the record covers the book but has no text here), ``missing_data`` (the record does
not cover the book / is not loaded) or ``uncertain_alignment``.  A native verse that maps onto several
Saints verses is reported under ``shared`` with its full target list and is never ``aligned``.
"""

from __future__ import annotations

import json
import os
import re
import stat
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, Iterator, List, Mapping, Optional, Sequence, Set, Tuple, Union

from ..exports import (
    DISTRIBUTION_LOCAL,
    DISTRIBUTION_OPEN,
    LOCAL_ONLY_PATH_MARKERS,
    classify_distribution,
    gate_paths,
    label_is_local_only,
    licence_match_text,
    path_is_local_only,
    path_local_only_reason,
)
from ..refs import (
    STATUS_ALIGNED,
    STATUS_MISSING_DATA,
    STATUS_MISSING_MATERIAL,
    STATUS_UNCERTAIN,
    STATUSES,
)

Ref = Tuple[int, int]
NativeKey = Tuple[str, int, int]

#: Re-exported from ``studio.trilingual.exports`` so callers of this module see the one gate it applies.
GATE = {"open": DISTRIBUTION_OPEN, "local_only": DISTRIBUTION_LOCAL, "path_markers": LOCAL_ONLY_PATH_MARKERS,
        "path_is_local_only": path_is_local_only}

# ---------------------------------------------------------------------------------------------------
# Vocabulary
# ---------------------------------------------------------------------------------------------------

NUMBERING_MT = "MT"
NUMBERING_ETCBC = "ETCBC"                  # ETCBC Text-Fabric corpora use MT numbering
NUMBERING_SEFARIA = "Sefaria-MT"           # MT except Sefaria's Exod 20 / Deut 5 / Num 25-26
NUMBERING_KJV = "KJV"
NUMBERING_VULG_STUTTGART = "Vulg-Stuttgart"
NUMBERING_CLEMENTINE = "Clementine"        # = the Studio Latin stream
NUMBERING_STUDIO_GREEK = "Studio-Greek"
NUMBERING_SAINTS = "Saints"
NUMBERING_UNKNOWN = "unknown"
NUMBERINGS = (NUMBERING_MT, NUMBERING_ETCBC, NUMBERING_SEFARIA, NUMBERING_KJV, NUMBERING_VULG_STUTTGART,
              NUMBERING_CLEMENTINE, NUMBERING_STUDIO_GREEK, NUMBERING_SAINTS, NUMBERING_UNKNOWN)

_NUMBERING_ALIASES = {
    "mt": NUMBERING_MT, "masoretic": NUMBERING_MT, "hebrew": NUMBERING_MT, "bhs": NUMBERING_MT,
    "etcbc": NUMBERING_ETCBC, "bhsa": NUMBERING_ETCBC,
    "sefaria": NUMBERING_SEFARIA, "sefaria-mt": NUMBERING_SEFARIA,
    "kjv": NUMBERING_KJV, "eng-kjv": NUMBERING_KJV, "english": NUMBERING_KJV,
    "vulg-stuttgart": NUMBERING_VULG_STUTTGART, "stuttgart": NUMBERING_VULG_STUTTGART,
    "clementine": NUMBERING_CLEMENTINE, "latin": NUMBERING_CLEMENTINE, "vulg": NUMBERING_CLEMENTINE,
    "vulgate": NUMBERING_CLEMENTINE,
    "studio-greek": NUMBERING_STUDIO_GREEK, "greek": NUMBERING_STUDIO_GREEK, "swete": NUMBERING_STUDIO_GREEK,
    "saints": NUMBERING_SAINTS,
    "unknown": NUMBERING_UNKNOWN, "": NUMBERING_UNKNOWN,
}

KIND_SWORD = "sword"
KIND_SEFARIA = "sefaria"
KIND_TEXTFABRIC = "textfabric"
KIND_TSV = "tsv"

#: Tier given to a versional witness when neither the path (``NN_TierN``) nor the caller says otherwise.
DEFAULT_VERSION_TIER = 4

# Reasons (machine-readable; the per-lookup ``reason`` joins the ones that apply with ';').
R_NOT_LOADED = "version_not_loaded"
R_BOOK_NOT_COVERED = "version_does_not_cover_book"
R_BOOK_NOT_IN_STUDIO = "book_not_in_studio"
R_NATIVE_PRESENT = "native_verse_present"
R_NATIVE_EMPTY = "native_slot_empty"
R_NATIVE_ABSENT = "native_verse_absent"
R_NO_NATIVE_COUNTERPART = "no_native_counterpart"
R_NOT_SAINTS_VERSE = "not_a_saints_verse"          # the requested ref is not in the Saints numbering
R_NO_SAINTS_COUNTERPART = "no_saints_counterpart"
R_ONE_TO_ONE = "one_to_one"
R_SEVERAL_WHOLE = "several_whole_source_verses"
R_SHARED = "shared_source_verse"
R_SOME_EMPTY = "some_native_verses_empty"
R_NUMBERING_UNKNOWN = "numbering_unknown_identity_assumed"
R_NOT_IN_STUDIO_INVENTORY = "ref_not_in_studio_inventory"
R_TVTMS_DIFFERS = "tvtms_kjv_and_greek_numbering_differ"
R_TVTMS_PARTIAL = "tvtms_partial_or_several"
R_TVTMS_UNCERTAIN = "tvtms_anchor_uncertain"       # a TVTMS row kept as printed but marked uncertain
R_TVTMS_NONE = "tvtms_no_counterpart"
R_TVTMS_CROSSCHECK = "tvtms_crosscheck_disagrees"
R_CHAPTER_LENGTH = "chapter_length_differs_from_mt"
R_SEFARIA_EXCEPTION = "sefaria_numbering_exception"
R_OVERRIDE = "curated_slot_override"
R_SPLIT = "split_at_inline_verse_number"


def norm_numbering(name: Optional[str]) -> str:
    """Canonical numbering name; unknown names become ``'unknown'`` (never silently MT/KJV)."""
    if name in NUMBERINGS:
        return name  # type: ignore[return-value]
    return _NUMBERING_ALIASES.get(str(name or "").strip().lower(), NUMBERING_UNKNOWN)


# ---------------------------------------------------------------------------------------------------
# Licence gate
# ---------------------------------------------------------------------------------------------------

_TIER_RE = re.compile(r"(?:^|[/\\])0?(\d)_Tier(\d)", re.I)


def tier_from_path(path: Any) -> Optional[int]:
    """The tier a corpus folder name declares (``04_Tier4_...`` -> 4), or None."""
    if path is None:
        return None
    found = _TIER_RE.findall(str(path))
    return int(found[-1][1]) if found else None


def classify_licence(licence: Optional[str], tier: Any = None, path: Any = None, siglum: Optional[str] = None) -> str:
    """``'open'`` or ``'local_only'`` (delegates to ``exports.classify_distribution`` so the trilingual layer
    has a single gate)."""
    return classify_distribution(licence, tier=tier, siglum=siglum, path=path)


def is_local_only(path: Any, licence: Optional[str], tier: Any = None) -> bool:
    """True when material read from ``path`` under ``licence`` must stay local: a quarantine path marker
    (``05_Tier5``, ``Quarantined``, ``.local-nc-only``), tier >= 5, or an NC / ND / unknown licence."""
    return classify_licence(licence, tier=tier, path=path) == DISTRIBUTION_LOCAL


# ---------------------------------------------------------------------------------------------------
# Rights: licence evidence and the most-restrictive rule (independent of numbering profiles)
# ---------------------------------------------------------------------------------------------------

#: Reason codes of a local-only decision (``licence_decision['local_only_reasons']``).
RIGHTS_UNVERIFIED = "unverified_edition"          # no own label, no applying manifest row, no exact known edition
RIGHTS_MERGED = "merged_version"                  # a composite of several versions (Sefaria 'merged' / 'versions')
RIGHTS_DIGEST_MISMATCH = "manifest_digest_mismatch"   # a manifest row's pinned sha256 contradicts the file
RIGHTS_LEFT_OUT = "manifest_left_out"             # the owner's manifest lists the file as left out
RIGHTS_NOT_KEPT = "not_on_kept_list"              # a manifest with a kept list does not keep the file
RIGHTS_RESTRICTED_TEXT = "restricted_text"        # a known module whose text the project treats as restricted
RIGHTS_ALWAYS_LOCAL = "local_only_source_kind"    # a source kind that is never published (Text-Fabric)
RIGHTS_LICENCE = "licence_label"                  # the winning label is NC / ND / unknown / closed
RIGHTS_PATH = "path_or_tier"                      # a quarantine path marker (supplied or resolved) or tier >= 5
RIGHTS_CALLER = "caller_requested_local_only"     # a caller asked for local_only
#: A licence manifest at or above the file is present but cannot be read / parsed or has an invalid shape:
#: every record it could govern is local-only (``sefaria.read_manifest_rows`` -> ``Manifest.invalid``).
RIGHTS_MANIFEST_INVALID = "manifest_unreadable_or_invalid"
RIGHTS_REASONS = (RIGHTS_UNVERIFIED, RIGHTS_MERGED, RIGHTS_DIGEST_MISMATCH, RIGHTS_LEFT_OUT, RIGHTS_NOT_KEPT,
                  RIGHTS_RESTRICTED_TEXT, RIGHTS_ALWAYS_LOCAL, RIGHTS_LICENCE, RIGHTS_PATH, RIGHTS_CALLER,
                  RIGHTS_MANIFEST_INVALID)

# Matched on ``exports.licence_match_text`` text (dash / underscore / spacing / case variants are one label).
_NC_ND_RE = re.compile(r"\b(?:nc|nd|non ?commercial\w*|noncomm\w*|no ?deriv\w*|noderiv\w*)\b")
_CLOSED_RE = re.compile(r"\b(?:all rights reserved|rights reserved|proprietary|copyright\w*|confidential)\b")
_SA_RE = re.compile(r"\b(?:sa|share ?alike|gfdl)\b")
_PD_RE = re.compile(r"\b(?:public domain|pd|cc0|cc ?zero)\b")


def licence_rank(licence: Optional[str]) -> int:
    """How restrictive a label is: 5 closed / copyrighted, 4 NonCommercial or NoDerivatives, 3 unknown or
    not recognisably open (any other restriction or a negated open label included), 2 ShareAlike, 1 other
    open (Attribution), 0 Public Domain / CC0.  Compared in ``exports.licence_match_text`` form (normalised,
    without the Creative Commons 'no / some rights reserved' taglines)."""
    s = licence_match_text(licence)
    if not s or s == "unknown":
        return 3
    if _CLOSED_RE.search(s):
        return 5
    if _NC_ND_RE.search(s):
        return 4
    if classify_licence(licence) == DISTRIBUTION_LOCAL:
        return 3
    if _SA_RE.search(s):
        return 2
    if _PD_RE.search(s):
        return 0
    return 1


def decide_licence(labels: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """``{"rule", "labels_seen", "winner", "licence"}``: the most restrictive of ``labels``
    (``[{"source", "licence", ...}]``; the first of equally restrictive labels wins); no label ->
    'unknown'.  Every label counts here; ``decide_rights`` separates evidence from restrictions."""
    seen = []
    for lab in labels:
        lic = str(lab.get("licence") or "").strip()
        if not lic:
            continue
        d = dict(lab)
        d["licence"] = lic
        d["rank"] = licence_rank(lic)
        d["verdict"] = classify_licence(lic)
        seen.append(d)
    if not seen:
        seen = [{"source": "no licence label found", "licence": "unknown", "rank": 3,
                 "verdict": DISTRIBUTION_LOCAL}]
    win = max(seen, key=lambda d: d["rank"])  # max keeps the first of equal ranks
    return {"rule": "most restrictive label wins", "labels_seen": seen,
            "winner": {"source": win["source"], "licence": win["licence"]}, "licence": win["licence"]}


def decide_rights(labels: Sequence[Dict[str, Any]], *, tier: Any = None, path: Any = None,
                  force_local: Sequence[Tuple[str, str]] = ()) -> Dict[str, Any]:
    """The rights decision of one record, from licence evidence only (never from a numbering profile).

    ``labels``: ``[{"source", "licence", "evidence": bool, ...}]`` in display order.  ``evidence`` True
    (the default) marks a label that can establish a licence: the source's own label, an applying row of
    the owner's licence manifest, an exact known edition identity, a known module's recorded rights.
    ``evidence`` False marks a label that can only restrict (a caller's ``licence=``, a known-table
    pattern, project policy).  The winner is the most restrictive label seen; with no evidence label at
    all the licence is ``unknown`` (reason ``unverified_edition``).  ``force_local``: ``(reason code,
    detail)`` pairs that make the record local-only whatever the labels say.  ``tier`` / ``path`` go
    through the gate as usual (``classify_licence``); ``path`` may be one path or a list of spellings of it
    (``exports.gate_paths``: as found, absolute with '..' kept, lexical abspath), each checked as supplied
    and resolved.

    Returns ``{"rule", "labels_seen", "winner", "licence", "evidence_labels", "distribution"}`` and, for a
    local-only decision only, ``"local_only_reasons"`` (codes, in order) and ``"local_only_details"``
    (``[{"code", "detail"}]``)."""
    seen: List[Dict[str, Any]] = []
    for lab in labels:
        lic = str(lab.get("licence") or "").strip()
        if not lic:
            continue
        d = dict(lab)
        d["licence"] = lic
        d["evidence"] = bool(d.get("evidence", True))
        d["rank"] = licence_rank(lic)
        d["verdict"] = classify_licence(lic)
        seen.append(d)
    details: List[Dict[str, str]] = []

    def add(code: str, detail: str) -> None:
        if not any(x["code"] == code and x["detail"] == detail for x in details):
            details.append({"code": code, "detail": detail})

    n_evidence = sum(1 for d in seen if d["evidence"])
    if not n_evidence:
        seen.append({"source": "no licence evidence (no own label, no applying manifest row, no exact known "
                               "edition identity)", "licence": "unknown", "evidence": False, "rank": 3,
                     "verdict": DISTRIBUTION_LOCAL, "sentinel": True})
        add(RIGHTS_UNVERIFIED, "no verifiable licence evidence for this edition; labels from callers or "
                               "known-table patterns can only restrict")
    win = max(seen, key=lambda d: d["rank"])  # max keeps the first of equal ranks
    lic = win["licence"]
    if not win.get("sentinel") and classify_licence(lic) == DISTRIBUTION_LOCAL:
        add(RIGHTS_LICENCE, "the most restrictive label, %r from %s, is not open" % (lic, win["source"]))
    if classify_licence("Public Domain", tier=tier, path=path) == DISTRIBUTION_LOCAL:
        where = path_local_only_reason(path) if path is not None else None
        add(RIGHTS_PATH, ("quarantine path marker on the %s" % where) if where else
            "quarantine path marker or tier %s" % (tier,))
    for code, detail in force_local:
        add(str(code), str(detail))
    dist = DISTRIBUTION_LOCAL if details else DISTRIBUTION_OPEN
    out = {"rule": "most restrictive label wins; only evidence labels (own label, applying manifest row, "
                   "exact known edition) can establish a licence",
           "labels_seen": seen, "winner": {"source": win["source"], "licence": lic}, "licence": lic,
           "evidence_labels": n_evidence, "distribution": dist}
    if details:
        out["local_only_reasons"] = [x["code"] for x in details]
        out["local_only_details"] = details
    return out


# ---------------------------------------------------------------------------------------------------
# Portable paths (serialised records never carry an absolute path, drive letter or user name)
# ---------------------------------------------------------------------------------------------------

#: A file that marks the top of a Studio input tree: ancestor searches (licence manifests) stop there.
ROOT_MARKER = ".trilingual-root"


def _user_names() -> Set[str]:
    names: Set[str] = set()
    try:
        import getpass
        names.add(getpass.getuser())
    except Exception:  # noqa: BLE001 - no login name available
        pass
    for k in ("USER", "USERNAME", "LOGNAME"):
        if os.environ.get(k):
            names.add(os.environ[k])
    try:
        names.add(Path.home().name)
    except (RuntimeError, OSError, KeyError):
        pass
    return {n.casefold() for n in names if n and n.strip()}


def safe_name(name: str) -> str:
    """A folder name fit for serialised output: ``<input>`` for an empty name (a drive or filesystem
    root) or one equal to the user's login / home folder name."""
    n = str(name or "").strip()
    if not n or n.casefold() in _user_names() or re.match(r"^[A-Za-z]:$", n):
        return "<input>"
    return n


def portable_path(path: Any, root: Any = None) -> str:
    """``path`` relative to ``root`` with forward slashes (the file name when there is no root, or the
    path is not below it); '' for no path.  Never absolute."""
    if path is None or str(path) == "":
        return ""
    p = Path(path)
    if root is not None and str(root) != "":
        try:
            rel = os.path.relpath(os.path.abspath(str(p)), os.path.abspath(str(root)))
        except ValueError:                       # another drive (Windows)
            rel = ""
        rel_p = Path(rel) if rel else None
        if rel_p is not None and rel not in (".", "") and not rel_p.is_absolute() and rel_p.parts[0] != "..":
            return rel_p.as_posix()
    return p.name or safe_name("")


def path_label(path: Any, root: Any = None) -> str:
    """A display label for ``path``: ``<root folder name>/<path relative to root>`` (root defaults to the
    path's parent folder); the root name passes ``safe_name``."""
    if path is None or str(path) == "":
        return ""
    p = Path(path)
    r = Path(root) if root is not None and str(root) != "" else Path(os.path.abspath(str(p))).parent
    rel = portable_path(p, r)
    base = safe_name(Path(os.path.abspath(str(r))).name)
    return "%s/%s" % (base, rel) if rel and rel != base else base


#: Absolute local paths in free text: a drive letter, a UNC share, '~/', or a '/' that starts a path.
_ABS_PATH_RE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]:[\\/][^\s'\"<>|]*|\\\\[^\s'\"<>|\\/]+[\\/][^\s'\"<>|]*"
                          r"|(?<![\w.:/\\~-])~[\\/][^\s'\"<>|]*|(?<![\w.:/\\~<>-])/(?=[^\s/])[^\s'\"<>|]*")


def scrub_paths(text: Any, replacements: Sequence[Tuple[Any, str]] = ()) -> str:
    """``text`` with absolute local paths removed: each ``(path, label)`` of ``replacements`` (every
    spelling: as given, absolute, resolved, forward slashes) becomes its label, and any other absolute path
    (drive letter, UNC, '~/', '/...') becomes ``<path>/<last component>``."""
    s = str(text)
    for path, label in replacements:
        if path is None or str(path) == "":
            continue
        spellings = {str(path), os.path.abspath(str(path))}
        try:
            spellings.add(str(Path(path).resolve()))
        except OSError:
            pass
        spellings |= {x.replace("\\", "/") for x in list(spellings)}
        for sp in sorted(spellings, key=len, reverse=True):
            if len(sp) > 1:
                s = s.replace(sp, label)

    def tail(m: "re.Match[str]") -> str:
        parts = [x for x in re.split(r"[\\/]+", m.group(0).rstrip(".:)")) if x]
        return "<path>/" + (parts[-1] if parts else "")
    return _ABS_PATH_RE.sub(tail, s)


def local_path_of(record: Any) -> Optional[Path]:
    """The local file / folder a record was read from (runtime attribute ``local_path``), or None.  For
    hashing and display on this machine only: never write it into shared output."""
    lp = getattr(record, "local_path", None)
    if lp:
        return Path(lp)
    sp = getattr(record, "source_path", "") or ""
    if sp and Path(sp).is_absolute():
        return Path(sp)
    return None


# ---------------------------------------------------------------------------------------------------
# Records
# ---------------------------------------------------------------------------------------------------

@dataclass
class NativeVerse:
    """One verse of a version under its source-native reference.  ``raw`` is the text as stored (markup
    included); ``text`` the plain text; ``source_ref`` says where it was read (slot, file, node)."""

    book: str
    chapter: int
    verse: int
    text: str
    raw: str
    source_ref: str
    notes: Tuple[str, ...] = ()

    @property
    def key(self) -> NativeKey:
        return (self.book, self.chapter, self.verse)

    def to_dict(self, include_raw: bool = True) -> Dict[str, Any]:
        d = {"book": self.book, "chapter": self.chapter, "verse": self.verse, "text": self.text,
             "source_ref": self.source_ref}
        if include_raw:
            d["raw"] = self.raw
        if self.notes:
            d["notes"] = list(self.notes)
        return d


@dataclass
class Override:
    """A curated statement about one native verse: where it goes in a Studio stream, with its status.
    Used for slot-order anomalies verified against the slot content (e.g. Peshitta Rom 16:24-27)."""

    studio_lang: str                      # 'hebrew' | 'latin' | 'greek' | 'saints'
    refs: Tuple[Ref, ...]
    status: str
    reason: str


@dataclass
class VersionRecord:
    """One edition of one versional witness.  ``verses`` maps native ``(book_slug, chapter, verse)`` to
    ``NativeVerse``; ``empty_refs`` are native refs whose slot/entry exists but holds no text; ``books``
    are the book slugs the record covers (anything else is ``missing_data``)."""

    id: str
    title: str
    language: str                         # as declared by the source (e.g. Sefaria 'he' for Aramaic)
    script: str
    numbering: str
    licence: str
    tier: Optional[int]
    distribution: str
    kind: str
    classification: str = ""              # our classification (e.g. 'arc' for a Targum declared 'he')
    #: Portable: relative to the input root / licence manifest folder, forward slashes (never absolute).
    source_path: str = ""
    source_url: str = ""
    sha256: Optional[str] = None
    edition: Dict[str, Any] = field(default_factory=dict)
    sections: Dict[str, str] = field(default_factory=dict)
    verses: Dict[NativeKey, NativeVerse] = field(default_factory=dict)
    empty_refs: Set[NativeKey] = field(default_factory=set)
    books: Tuple[str, ...] = ()
    overrides: Dict[NativeKey, Override] = field(default_factory=dict)
    crosscheck: Optional[str] = None      # e.g. 'tvtms-latin-hebrew'
    notes: List[str] = field(default_factory=list)
    #: How the licence / distribution was decided: labels seen and the winner (Sefaria), or an owner
    #: opt-in such as 'owner accepted CrossWire PD label' (Vulgate_HebPs), with the reason.
    licence_decision: Dict[str, Any] = field(default_factory=dict)
    #: Display label of the source: ``<root folder name>/<source_path>`` (portable).
    source_label: str = ""
    #: Runtime only: the absolute local path the record was read from (never serialised; ``local_path_of``).
    local_path: Optional[str] = field(default=None, repr=False, compare=False)
    _cache: Dict[Any, Any] = field(default_factory=dict, repr=False, compare=False)

    def _stamp(self) -> Tuple[int, int, int]:
        return (len(self.verses), len(self.empty_refs), len(self.overrides))

    def cached(self, key: Any, build: Callable[[], Any]) -> Any:
        """Per-record cache, rebuilt when verses / empty refs / overrides change size."""
        hit = self._cache.get(key)
        stamp = self._stamp()
        if hit is None or hit[0] != stamp:
            hit = (stamp, build())
            self._cache[key] = hit
        return hit[1]

    # -- access ---------------------------------------------------------------------------------------

    @property
    def is_open(self) -> bool:
        return self.distribution == DISTRIBUTION_OPEN

    def covers_book(self, book_slug: str) -> bool:
        return book_slug in self.books

    def verse(self, book_slug: str, chapter: int, verse: int) -> Optional[NativeVerse]:
        return self.verses.get((book_slug, chapter, verse))

    def chapter_length(self, book_slug: str, chapter: int) -> int:
        """Highest native verse number present or declared empty in a chapter (0 when none)."""
        return _chapter_lengths(self).get((book_slug, chapter), 0)

    def native_refs(self, book_slug: str) -> List[Ref]:
        refs = {(c, v) for (b, c, v) in self.verses if b == book_slug}
        refs |= {(c, v) for (b, c, v) in self.empty_refs if b == book_slug}
        return sorted(refs)

    def nonempty_count(self) -> int:
        return sum(1 for nv in self.verses.values() if nv.text)

    def metadata(self) -> Dict[str, Any]:
        return {
            "id": self.id, "title": self.title, "language": self.language, "classification": self.classification,
            "script": self.script, "numbering": self.numbering, "licence": self.licence, "tier": self.tier,
            "distribution": self.distribution, "kind": self.kind, "source_path": self.source_path,
            "source_label": self.source_label, "source_url": self.source_url, "sha256": self.sha256, "edition": dict(self.edition),
            "books": list(self.books), "section_names": sorted(self.sections), "notes": list(self.notes),
            "verse_count": self.nonempty_count(), "empty_count": len(self.empty_refs),
            "licence_decision": dict(self.licence_decision),
        }

    def stored_slots(self) -> Dict[str, Any]:
        """For a SWORD record: the non-empty verse *slots* stored in the module (total, books, chapters,
        per book) as read from the index.  These are stored slots, not claims of native verse coverage or
        omissions (a slot may hold several native verses or none).  Empty dict for other kinds."""
        per_book = self.edition.get("nonempty_verse_slots")
        if not isinstance(per_book, dict):
            return {}
        chapters = self.edition.get("nonempty_slot_chapters") or {}
        return {"total": int(sum(per_book.values())), "books": len(per_book),
                "chapters": int(sum(chapters.values())) if chapters else None,
                "per_book": dict(per_book), "chapters_per_book": dict(chapters),
                "note": "stored slots (KJV index), not claims of native verse coverage or omissions"}

    def summary(self) -> Dict[str, Any]:
        """A short description: id, title, language, numbering, licence, distribution, verse counts and
        (SWORD) stored-slot counts."""
        slots = self.stored_slots()
        return {"id": self.id, "title": self.title, "language": self.language,
                "classification": self.classification, "numbering": self.numbering, "licence": self.licence,
                "tier": self.tier, "distribution": self.distribution, "kind": self.kind,
                "books": len(self.books), "verse_count": self.nonempty_count(), "empty_count": len(self.empty_refs),
                "stored_slots": slots.get("total") if slots else None,
                "stored_slot_books": slots.get("books") if slots else None,
                "stored_slot_chapters": slots.get("chapters") if slots else None,
                "licence_decision": dict(self.licence_decision), "source_path": self.source_path,
                "source_label": self.source_label}

    def to_dict(self, include_text: bool = True, include_raw: bool = False) -> Dict[str, Any]:
        d = self.metadata()
        if include_text:
            d["sections"] = dict(self.sections)
            d["verses"] = [self.verses[k].to_dict(include_raw) for k in sorted(self.verses, key=_key_order)]
        return d


def _key_order(k: NativeKey) -> Tuple[int, str, int, int]:
    from ..refs import book_order
    try:
        order = book_order(k[0])
    except Exception:
        order = 10_000
    return (order, k[0], k[1], k[2])


def _chapter_lengths(record: VersionRecord) -> Dict[Tuple[str, int], int]:
    def build() -> Dict[Tuple[str, int], int]:
        out: Dict[Tuple[str, int], int] = {}
        for (b, c, v) in list(record.verses) + list(record.empty_refs):
            if v > out.get((b, c), 0):
                out[(b, c)] = v
        return out
    return record.cached("chapter_lengths", build)


def make_record(*, id: str, title: str, language: str, script: str, numbering: str, licence: Optional[str],
                kind: str, source_path: Any = "", tier: Optional[int] = None, distribution: Optional[str] = None,
                input_root: Any = None, source_label: Optional[str] = None, **kw: Any) -> VersionRecord:
    """Build a record with the licence gate applied: tier from the argument, else the path, else
    ``DEFAULT_VERSION_TIER``; distribution is the gate's verdict and can only be made *stricter* by the
    caller (asking for 'open' on NC material still gives 'local_only').

    ``source_path`` is the local path read; the record stores it relative to ``input_root`` (default: the
    path's folder) with forward slashes, a display label (``source_label``, default ``path_label``) and
    the absolute path in the runtime-only ``local_path``.  The gate sees the full local path."""
    lic = (licence or "").strip() or "unknown"
    local = os.path.abspath(str(source_path)) if source_path not in (None, "") else None
    t = tier if tier is not None else tier_from_path(local)
    if t is None:
        t = DEFAULT_VERSION_TIER
    # the gate sees the path as given and its absolute form with '..' kept (``gate_paths``), not only the
    # lexical abspath: '<link>/../x' opens the link target's sibling, which only the unnormalised form resolves to
    gate = classify_licence(lic, tier=t, path=gate_paths(source_path) if local else None)
    dist = DISTRIBUTION_LOCAL if (gate == DISTRIBUTION_LOCAL or distribution == DISTRIBUTION_LOCAL) else DISTRIBUTION_OPEN
    rec = VersionRecord(id=id, title=title, language=language, script=script, numbering=norm_numbering(numbering),
                        licence=lic, tier=t, distribution=dist, kind=kind,
                        source_path=portable_path(local, input_root) if local else "", **kw)
    rec.source_label = (source_label if source_label is not None else
                        (path_label(local, input_root) if local else ""))
    rec.local_path = local
    return rec


def filter_open(records: Iterable[VersionRecord]) -> List[VersionRecord]:
    """Only records that may go into committed / public output: stored distribution 'open' AND the gate
    still says open for their licence, tier and every path known (the runtime local path, the label and
    the portable source path: defence in depth)."""
    out = []
    for r in records:
        if r.distribution != DISTRIBUTION_OPEN:
            continue
        # the runtime local path is a real path (checked as supplied and resolved); the label and the portable
        # source path are relative strings, judged on their own text (never against the working directory)
        local = getattr(r, "local_path", None)
        if classify_licence(r.licence, tier=r.tier, path=gate_paths(local) if local else None) != DISTRIBUTION_OPEN:
            continue
        if any(label_is_local_only(p) for p in (getattr(r, "source_label", ""), r.source_path) if p):
            continue
        out.append(r)
    return out


# ---------------------------------------------------------------------------------------------------
# Known modules (profiles measured on the real downloads; see tests)
# ---------------------------------------------------------------------------------------------------

KNOWN_MODULES: Dict[str, Dict[str, Any]] = {
    "vulgate_hebps": {
        "id": "sword-vulgate-hebps",
        "title": "Psalterium iuxta Hebraeos (Jerome), CrossWire Vulgate_HebPs",
        "language": "la", "script": "Latn", "classification": "lat-iuxta-hebraeos",
        "numbering": NUMBERING_VULG_STUTTGART,
        "crosscheck": "tvtms-latin-hebrew",
        # Licence: local_only unless the owner opts in (sword.load_record(accept_crosswire_pd_label=True) or
        # env CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1).
        "restricted_text": {
            "tier": 5,
            "siglum": "Stuttgart-BSV",
            "env": "CTS_TRILINGUAL_HEBPS_ACCEPT_PD",
            "reason": ("CrossWire / CCEL label Vulgate_HebPs Public Domain, but its text matches the modern "
                       "Stuttgart (Weber-Gryson) Vulgate, which the project treats as Tier 5 (restricted; the "
                       "exporter's KNOWN_TIER5_SIGLA has 'Stuttgart-BSV')"),
            "accepted": "owner accepted CrossWire PD label",
        },
        "notes": [
            "Slots follow the KJV index, but the content is numbered like the Stuttgart Vulgate (Gallican "
            "chapter:verse, titles counted as verses): KJV slot Ps 39:7 holds 'aures fodisti mihi' (MT 40:7).",
            "Verses the KJV table cannot hold are packed into the chapter's last slot as '[ (Psalms 9:21) ... ]' "
            "and are split out under the number the module prints.",
            "Stuttgart Ps 115:10-19 and 147:12-20 are Clementine 115:1-10 and 147:1-9.",
            "Measured on v1.1: slot Ps 150:6 is empty (the module has no text there).",
        ],
    },
    "peshitta": {
        "id": "sword-peshitta-nt",
        "title": "Syriac Peshitta NT (BFBS 1905), CrossWire Peshitta",
        "language": "syc", "script": "Syrc", "classification": "syc",
        "numbering": NUMBERING_KJV,
        "inline_splits": {("Mark", 9, 49): 50},
        "overrides": {
            ("Phil", 1, 16): ("greek", ((1, 16),), STATUS_ALIGNED,
                              "Peshitta slot Phil 1:16 holds the Greek (NA) 1:16 clause ('defence of the gospel'), "
                              "not KJV 1:16"),
            ("Phil", 1, 17): ("greek", ((1, 17),), STATUS_ALIGNED,
                              "Peshitta slot Phil 1:17 holds the Greek (NA) 1:17 clause ('out of contention')"),
            ("Rom", 16, 24): ("greek", ((16, 25),), STATUS_ALIGNED,
                              "Peshitta slots Rom 16:24-26 hold the doxology (Greek 16:25-27)"),
            ("Rom", 16, 25): ("greek", ((16, 26),), STATUS_ALIGNED,
                              "Peshitta slots Rom 16:24-26 hold the doxology (Greek 16:25-27)"),
            ("Rom", 16, 26): ("greek", ((16, 27),), STATUS_ALIGNED,
                              "Peshitta slots Rom 16:24-26 hold the doxology (Greek 16:25-27)"),
            ("Rom", 16, 27): ("greek", ((16, 24),), STATUS_UNCERTAIN,
                              "Peshitta slot Rom 16:27 holds the grace benediction (KJV 16:24) after the doxology; "
                              "placed at Studio Greek 16:24, position differs"),
        },
        "notes": [
            "OT data files are 0 bytes: the OT is missing_data, not missing_material.",
            "Slot Mark 9:50 is empty; slot 9:49 carries the verse after an inline '50' and is split there.",
            "Rom 16:24-27 and Phil 1:16-17 follow the Greek order, not the KJV slot order (curated overrides, "
            "checked against the slot text).",
        ],
    },
}


#: Rights of known modules, keyed by module identity (the module name; ``sword.load_record`` also
#: recognises the pinned ZIP sha256 of ``sword.KNOWN_ZIP_SHA256``).  Read whatever ``apply_profile`` /
#: ``profile`` say: a numbering profile can never change a distribution (Codex QA, second batch).
KNOWN_MODULE_RIGHTS: Dict[str, Dict[str, Any]] = {
    name: {"restricted_text": dict(prof["restricted_text"])}
    for name, prof in KNOWN_MODULES.items() if prof.get("restricted_text")
}


# ---------------------------------------------------------------------------------------------------
# Numbering routes
# ---------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Route:
    """Where one native verse goes: refs in a Studio stream, then Saints refs."""

    studio_lang: Optional[str]
    studio_refs: Tuple[Ref, ...]
    saints_refs: Tuple[Ref, ...]
    status: str                    # aligned | uncertain_alignment (the verse-level doubt)
    reasons: Tuple[str, ...] = ()
    via: Tuple[str, ...] = ()


def _versification():
    from ...lexica import versification
    return versification


@lru_cache(maxsize=8)
def _inventory(lang: str) -> Dict[str, Dict[int, frozenset]]:
    return _versification().inventory(lang)


def _in_inventory(lang: str, slug: str, c: int, v: int) -> bool:
    return v in _inventory(lang).get(slug, {}).get(c, ())


_TVTMS_STATE: Dict[str, Any] = {"tv": None, "source": "vendored"}


def use_tvtms(source: Any = None) -> Any:
    """Choose the TVTMS tables the numbering routes use: None -> the vendored compact file; a path (an
    original TVTMS ``.txt`` or a compact file) or a loaded ``tvtms.Tvtms``.  Returns the tables.  Cached
    routes are keyed by this choice, so switching never serves stale routes."""
    from . import tvtms
    if source is None:
        _TVTMS_STATE.update(tv=None, source="vendored")
        return tvtms.default()
    if isinstance(source, tvtms.Tvtms):
        _TVTMS_STATE.update(tv=source, source="object:%x" % id(source))
        return source
    tv = tvtms.load_tvtms(source)
    _TVTMS_STATE.update(tv=tv, source=str(source))
    return tv


def tvtms_source() -> str:
    """Which TVTMS tables the routes use ('vendored', a path, or an object id)."""
    return str(_TVTMS_STATE["source"])


def _tvtms():
    if _TVTMS_STATE["tv"] is not None:
        return _TVTMS_STATE["tv"]
    from . import tvtms
    return tvtms.default()


#: Sefaria numbers some chapters differently from the Studio MT (measured on the Onkelos / Jonathan
#: files: Exod 20 has 23 verses, Deut 5 has 30, Num 25 has 18 with MT 25:19 opening Sefaria 26:1).
SEFARIA_EXCEPTIONS = {
    ("exodus", 20): {"length": 23, "merged": 13, "span": 4},
    ("deuteronomy", 5): {"length": 30, "merged": 17, "span": 4},
}


def sefaria_to_mt(record: Optional[VersionRecord], slug: str, c: int, v: int) -> Tuple[List[Ref], List[str], List[str]]:
    """MT refs for a Sefaria-numbered verse, the doubts that apply and a description of what was done.

    Sefaria's own Tanakh structure (measured on the Onkelos / Jonathan files): Exod 20 has 23 verses and
    Deut 5 has 30, the verse holding the four short commandments being MT 20:13-16 / 5:17-20 (one source
    verse, four MT verses: reported as shared downstream) and later verses shifted by 3; Num 25 has 18
    verses and Sefaria 26:1 is MT 25:19 + 26:1.  These hold for any record declared ``Sefaria-MT`` whose
    chapter is not longer than Sefaria's (fragmentary texts drop trailing empty verses).  A chapter longer
    than that, a complete chapter shorter than it, or any other chapter whose length differs from the
    Studio MT is flagged ``chapter_length_differs_from_mt``."""
    exc = SEFARIA_EXCEPTIONS.get((slug, c))
    length = record.chapter_length(slug, c) if record is not None else 0
    gaps = record is not None and _chapter_has_gaps(record, slug, c)
    if exc and length <= exc["length"]:
        reasons = []
        if length < exc["length"] and not gaps:
            reasons.append("%s(%d vs Sefaria %d)" % (R_CHAPTER_LENGTH, length, exc["length"]))
        m, span = exc["merged"], exc["span"]
        if v < m:
            return [(c, v)], reasons, []
        if v == m:
            refs = [(c, m + i) for i in range(span)]
            return refs, reasons, ["%s: Sefaria %d:%d = MT %d:%d-%d" % (R_SEFARIA_EXCEPTION, c, v, c, m, m + span - 1)]
        return [(c, v + span - 1)], reasons, ["%s: Sefaria %d:%d = MT %d:%d" % (R_SEFARIA_EXCEPTION, c, v, c, v + span - 1)]
    if slug == "numbers" and c in (25, 26) and record is not None and record.chapter_length("numbers", 25) <= 18:
        if c == 26 and v == 1:
            return [(25, 19), (26, 1)], [], ["%s: Sefaria 26:1 = MT 25:19 + 26:1" % R_SEFARIA_EXCEPTION]
        if c == 25:
            n25 = record.chapter_length("numbers", 25)
            if n25 < 18 and not _chapter_has_gaps(record, "numbers", 25):
                return [(c, v)], ["%s(%d vs Sefaria 18)" % (R_CHAPTER_LENGTH, n25)], []
            return [(c, v)], [], []
    reasons: List[str] = []
    via: List[str] = []
    if length:
        mt = _inventory("hebrew").get(slug, {}).get(c)
        if mt and length != max(mt):
            if length < max(mt) and gaps:
                # A fragmentary text (Targum Jerusalem): Sefaria drops trailing empty verses, so a short
                # chapter with gaps is not a numbering difference.
                via.append("fragmentary chapter (%d of %d MT verses, with gaps)" % (length, max(mt)))
            else:
                reasons.append("%s(%d vs %d)" % (R_CHAPTER_LENGTH, length, max(mt)))
    return [(c, v)], reasons, via


def _chapter_has_gaps(record: VersionRecord, slug: str, c: int) -> bool:
    gaps = record.cached("gaps", lambda: {(b, cc) for (b, cc, _v) in record.empty_refs})
    return (slug, c) in gaps


_STUTTGART_SHIFT = {115: 9, 147: 11}   # Stuttgart verse - shift = Clementine verse (Ps 115 from 10, 147 from 12)


def stuttgart_to_clementine(slug: str, c: int, v: int) -> List[Ref]:
    if slug == "psalms" and c in _STUTTGART_SHIFT:
        nv = v - _STUTTGART_SHIFT[c]
        return [(c, nv)] if nv >= 1 else []
    return [(c, v)]


def clementine_to_stuttgart(slug: str, c: int, v: int) -> Ref:
    if slug == "psalms" and c in _STUTTGART_SHIFT:
        return (c, v + _STUTTGART_SHIFT[c])
    return (c, v)


def _osis(slug: str) -> Optional[str]:
    from .sword_versification import slug_to_osis
    return slug_to_osis(slug)


def _kjv_nt_targets(slug: str, c: int, v: int) -> Tuple[List[Ref], List[str], List[str]]:
    """Studio Greek refs for a KJV-numbered NT verse, reasons, via."""
    V = _versification()
    reasons: List[str] = []
    via = ["KJV NT = Studio Greek number"]
    refs: List[Ref] = []
    if V.studio_greek_has(slug, c, v):
        refs.append((c, v))
    else:
        reasons.append(R_NOT_IN_STUDIO_INVENTORY)
    try:
        corr = _tvtms().convert("KJV", "Studio-Greek", slug, c, v)
    except (KeyError, ValueError):
        corr = None
    if corr is not None and not corr.identity:
        extra = [(int(cc), int(vv)) for (cc, vv) in corr.pairs if isinstance(cc, int) or str(cc).isdigit()]
        extra = [r for r in extra if V.studio_greek_has(slug, r[0], r[1])]
        if corr.refs or corr.actions:
            reasons.append(R_TVTMS_DIFFERS)
            via.append("TVTMS: " + corr.describe())
        for r in extra:
            if r not in refs:
                refs.append(r)
    if corr is not None and getattr(corr, "uncertain", False):
        reasons.append(R_TVTMS_UNCERTAIN)
    return refs, reasons, via


def native_route(record: VersionRecord, slug: str, c: int, v: int) -> Route:
    """Route one native verse of ``record`` to Studio and Saints numbering."""
    V = _versification()
    ov = record.overrides.get((slug, c, v))
    if ov is not None:
        lang = ov.studio_lang
        saints = _to_saints(lang, slug, ov.refs)
        return Route(lang, tuple(ov.refs), saints, ov.status, (R_OVERRIDE,), ("override: " + ov.reason,))

    num = record.numbering
    reasons: List[str] = []
    via: List[str] = []
    lang: Optional[str]
    refs: List[Ref]
    if num in (NUMBERING_MT, NUMBERING_ETCBC, NUMBERING_SEFARIA):
        lang = "hebrew"
        if num == NUMBERING_SEFARIA:
            refs, rs, vi = sefaria_to_mt(record, slug, c, v)
            reasons += rs
            via += vi
        else:
            refs = [(c, v)]
        if slug not in _inventory("hebrew"):
            reasons.append(R_BOOK_NOT_IN_STUDIO)
            refs = []
        elif any(not _in_inventory("hebrew", slug, *r) for r in refs):
            reasons.append(R_NOT_IN_STUDIO_INVENTORY)
            refs = [r for r in refs if _in_inventory("hebrew", slug, *r)]
    elif num == NUMBERING_KJV:
        from .sword_versification import get as v11n_get
        osis = _osis(slug)
        testament = v11n_get("KJV").testament_of(osis) if osis else None
        if testament == "nt":
            lang = "greek"
            refs, rs, vi = _kjv_nt_targets(slug, c, v)
            reasons += rs
            via += vi
        else:
            lang = "hebrew"
            try:
                corr = _tvtms().kjv_to_hebrew(slug, c, v)
            except (KeyError, ValueError):
                corr = None
            if corr is None:
                refs = [(c, v)]
                reasons.append(R_TVTMS_NONE)
            else:
                refs = [(int(cc), int(vv)) for (cc, vv) in corr.pairs
                        if isinstance(cc, int) or str(cc).isdigit()]
                if not corr.identity:
                    via.append("TVTMS: " + corr.describe())
                if not refs:
                    reasons.append(R_TVTMS_NONE)
                elif corr.partial or corr.maybe_empty or len(refs) > 1 or corr.alternatives:
                    reasons.append(R_TVTMS_PARTIAL)
                if getattr(corr, "uncertain", False):
                    reasons.append(R_TVTMS_UNCERTAIN)
            if slug not in _inventory("hebrew"):
                reasons.append(R_BOOK_NOT_IN_STUDIO)
                refs = []
    elif num == NUMBERING_VULG_STUTTGART:
        lang = "latin"
        refs = stuttgart_to_clementine(slug, c, v)
        if refs and refs[0] != (c, v):
            via.append("Stuttgart -> Clementine %d:%d" % refs[0])
    elif num == NUMBERING_CLEMENTINE:
        lang, refs = "latin", [(c, v)]
    elif num == NUMBERING_STUDIO_GREEK:
        lang, refs = "greek", [(c, v)]
    elif num == NUMBERING_SAINTS:
        lang, refs = "saints", [(c, v)]
    else:
        lang, refs = "saints", [(c, v)]
        reasons.append(R_NUMBERING_UNKNOWN)

    if lang in ("latin", "greek") and refs:
        missing = [r for r in refs if not _in_inventory(lang, slug, *r)]
        if missing and lang == "latin":
            reasons.append(R_NOT_IN_STUDIO_INVENTORY)
            refs = [r for r in refs if r not in missing]
    saints = _to_saints(lang, slug, refs)
    if lang == "saints":
        saints = tuple(r for r in saints if V.saints_has(slug, r[0], r[1]))

    if record.crosscheck == "tvtms-latin-hebrew" and lang == "latin" and saints:
        alt = _latin_hebrew_crosscheck(slug, refs)
        if alt is not None and set(alt) != set(saints):
            reasons.append(R_TVTMS_CROSSCHECK)
            via.append("TVTMS Latin->Hebrew gives Saints " + ", ".join("%d:%d" % r for r in alt))

    doubtful = [r for r in reasons if r not in (R_BOOK_NOT_IN_STUDIO,)]
    status = STATUS_UNCERTAIN if doubtful else STATUS_ALIGNED
    return Route(lang, tuple(refs), saints, status, tuple(reasons), tuple(via))


def _to_saints(lang: Optional[str], slug: str, refs: Sequence[Ref]) -> Tuple[Ref, ...]:
    if not lang or not refs:
        return ()
    if lang == "saints":
        return tuple(dict.fromkeys(tuple(r) for r in refs))
    V = _versification()
    out: List[Ref] = []
    for (c, v) in refs:
        for t in V.to_saints(lang, slug, c, v):
            t = (int(t[0]), int(t[1]))
            if t not in out:
                out.append(t)
    return tuple(sorted(out))


def _latin_hebrew_crosscheck(slug: str, clementine_refs: Sequence[Ref]) -> Optional[Tuple[Ref, ...]]:
    """Saints refs reached from Clementine refs through TVTMS Studio-Latin -> Studio-Hebrew ->
    ``to_saints('hebrew')``; None when TVTMS has nothing to say (book outside its Latin/Hebrew tables)."""
    out: List[Ref] = []
    try:
        tv = _tvtms()
        for (c, v) in clementine_refs:
            corr = tv.convert("Studio-Latin", "Studio-Hebrew", slug, c, v)
            heb = [(int(cc), int(vv)) for (cc, vv) in corr.pairs if isinstance(cc, int) or str(cc).isdigit()]
            for r in _to_saints("hebrew", slug, heb):
                if r not in out:
                    out.append(r)
    except (KeyError, ValueError):
        return None
    return tuple(out) if out else None


def _numbering_inventory(record: VersionRecord, slug: str) -> List[Ref]:
    """Native refs the record's numbering defines for a book (so an absent verse is ``missing_material``
    and not ``no counterpart``)."""
    num = record.numbering
    if num in (NUMBERING_MT, NUMBERING_ETCBC):
        inv = _inventory("hebrew").get(slug, {})
    elif num == NUMBERING_CLEMENTINE:
        inv = _inventory("latin").get(slug, {})
    elif num == NUMBERING_VULG_STUTTGART:
        inv = _inventory("latin").get(slug, {})
        return [clementine_to_stuttgart(slug, c, v) for c, vs in inv.items() for v in vs]
    elif num == NUMBERING_STUDIO_GREEK:
        inv = _inventory("greek").get(slug, {})
    elif num == NUMBERING_SAINTS:
        inv = _inventory("saints").get(slug, {})
    elif num == NUMBERING_KJV:
        from .sword_versification import get as v11n_get
        osis = _osis(slug)
        try:
            counts = v11n_get("KJV").chapters(osis) if osis else ()
        except KeyError:
            counts = ()
        return [(c, v) for c, n in enumerate(counts, 1) for v in range(1, n + 1)]
    else:
        return []
    return [(c, v) for c, vs in inv.items() for v in vs]


def saints_index(record: VersionRecord, book_slug: str) -> Tuple[Dict[Ref, List[Tuple[Ref, Route]]], Dict[Ref, Route]]:
    """``({saints_ref: [(native_ref, route), ...]}, {native_ref: route})`` for one book of a record."""
    def build():
        native = set(record.native_refs(book_slug)) | set(_numbering_inventory(record, book_slug))
        forward: Dict[Ref, Route] = {}
        inverse: Dict[Ref, List[Tuple[Ref, Route]]] = {}
        for ref in sorted(native):
            route = native_route(record, book_slug, ref[0], ref[1])
            forward[ref] = route
            for s_ in route.saints_refs:
                inverse.setdefault(s_, []).append((ref, route))
        return inverse, forward
    return record.cached(("saints_index", book_slug, record.numbering, record.crosscheck, tvtms_source()), build)


def unmapped_native_verses(record: VersionRecord, book_slug: str) -> List[Dict[str, Any]]:
    """Native verses with text that reach no Saints verse (e.g. a Studio-absent ref), with their reasons."""
    _inv, forward = saints_index(record, book_slug)
    out = []
    for ref, route in sorted(forward.items()):
        nv = record.verse(book_slug, *ref)
        if nv is not None and nv.text and not route.saints_refs:
            out.append({"native_ref": "%d:%d" % ref, "source_ref": nv.source_ref,
                        "reasons": [R_NO_SAINTS_COUNTERPART] + list(route.reasons), "via": list(route.via),
                        "studio_lang": route.studio_lang, "studio_refs": ["%d:%d" % r for r in route.studio_refs]})
    return out


# ---------------------------------------------------------------------------------------------------
# Lookups
# ---------------------------------------------------------------------------------------------------

def _result(record: Optional[VersionRecord], status: str, reason: str, text: str = "",
            source_refs: Sequence[str] = (), **extra: Any) -> Dict[str, Any]:
    assert status in STATUSES, status
    d: Dict[str, Any] = {"text": text, "status": status, "reason": reason, "source_refs": list(source_refs),
                         "native_refs": [], "shared": {}, "via": [], "empty_native_refs": []}
    if record is not None:
        d.update({"version_id": record.id, "numbering": record.numbering, "licence": record.licence,
                  "tier": record.tier, "distribution": record.distribution, "language": record.language,
                  "classification": record.classification})
    d.update(extra)
    return d


def lookup_native(record: Optional[VersionRecord], book_slug: str, chapter: int, verse: int) -> Dict[str, Any]:
    """The record's own verse under its native reference."""
    if record is None:
        return _result(None, STATUS_MISSING_DATA, R_NOT_LOADED)
    if not record.covers_book(book_slug):
        return _result(record, STATUS_MISSING_DATA, R_BOOK_NOT_COVERED)
    nv = record.verse(book_slug, chapter, verse)
    ref = "%s %d:%d" % (book_slug, chapter, verse)
    if nv is not None and nv.text:
        return _result(record, STATUS_ALIGNED, R_NATIVE_PRESENT, nv.text, [nv.source_ref], raw=nv.raw,
                       native_refs=[ref], notes=list(nv.notes))
    why = R_NATIVE_EMPTY if (nv is not None or (book_slug, chapter, verse) in record.empty_refs) else R_NATIVE_ABSENT
    return _result(record, STATUS_MISSING_MATERIAL, why, "", [nv.source_ref] if nv else [], native_refs=[ref])


def lookup_saints(record: Optional[VersionRecord], book_slug: str, chapter: int, verse: int) -> Dict[str, Any]:
    """The record's text for one Saints.Bible verse, with status, reason and the native refs used."""
    if record is None:
        return _result(None, STATUS_MISSING_DATA, R_NOT_LOADED)
    if not record.covers_book(book_slug):
        return _result(record, STATUS_MISSING_DATA, R_BOOK_NOT_COVERED)
    inverse, _forward = saints_index(record, book_slug)
    cands = inverse.get((chapter, verse), [])
    if not cands:
        why = R_NO_NATIVE_COUNTERPART
        if not _versification().saints_has(book_slug, chapter, verse):
            why = R_NOT_SAINTS_VERSE
        return _result(record, STATUS_MISSING_MATERIAL, why, native_refs=[])
    texts: List[str] = []
    source_refs: List[str] = []
    native_refs: List[str] = []
    reasons: List[str] = []
    via: List[str] = []
    shared: Dict[str, List[str]] = {}
    empty: List[str] = []
    slot_exists = False
    uncertain = False
    for nref, route in cands:
        label = "%s %d:%d" % (book_slug, nref[0], nref[1])
        native_refs.append(label)
        nv = record.verse(book_slug, *nref)
        if nv is None or not nv.text:
            empty.append(label)
            if nv is not None or (book_slug, nref[0], nref[1]) in record.empty_refs:
                slot_exists = True
            continue
        texts.append(nv.text)
        source_refs.append(nv.source_ref)
        via.extend(x for x in route.via if x not in via)
        if route.status == STATUS_UNCERTAIN:
            uncertain = True
            reasons.extend(r for r in route.reasons if r not in reasons)
        elif route.reasons:
            reasons.extend(r for r in route.reasons if r not in reasons)
        if len(route.saints_refs) > 1:
            shared[label] = ["%d:%d" % r for r in route.saints_refs]
            uncertain = True
            if R_SHARED not in reasons:
                reasons.append(R_SHARED)
        for n in nv.notes:
            if n.startswith(R_SPLIT) and R_SPLIT not in reasons:
                reasons.append(R_SPLIT)
    if not texts:
        why = R_NATIVE_EMPTY if slot_exists else R_NATIVE_ABSENT
        return _result(record, STATUS_MISSING_MATERIAL, why, native_refs=native_refs)
    if empty:
        uncertain = True
        reasons.append(R_SOME_EMPTY)
    if not uncertain:
        reasons.insert(0, R_ONE_TO_ONE if len(texts) == 1 else R_SEVERAL_WHOLE)
    status = STATUS_UNCERTAIN if uncertain else STATUS_ALIGNED
    return _result(record, status, ";".join(reasons), " ".join(texts), source_refs, native_refs=native_refs,
                   shared=shared, via=via, empty_native_refs=empty)


# ---------------------------------------------------------------------------------------------------
# Registry
# ---------------------------------------------------------------------------------------------------

class VersionRegistry:
    """A set of loaded records.  Lookups return one result per record (never merged, never voted)."""

    def __init__(self, records: Iterable[VersionRecord] = ()):
        self._records: Dict[str, VersionRecord] = {}
        self.inputs: Dict[str, Dict[str, Any]] = {}   # filled by from_paths / from_env
        self.tvtms: Any = None                          # the TVTMS tables chosen by from_paths, if any
        for r in records:
            self.add(r)

    def add(self, record: VersionRecord) -> VersionRecord:
        if record.id in self._records:
            base, n = record.id, 2
            while "%s#%d" % (base, n) in self._records:
                n += 1
            record.id = "%s#%d" % (base, n)
        self._records[record.id] = record
        return record

    def get(self, record_id: str) -> Optional[VersionRecord]:
        return self._records.get(record_id)

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self) -> Iterator[VersionRecord]:
        return iter(self._records.values())

    def records(self, open_only: bool = True) -> List[VersionRecord]:
        recs = list(self._records.values())
        return filter_open(recs) if open_only else recs

    def lookup_saints(self, book_slug: str, chapter: int, verse: int, open_only: bool = True,
                      ids: Optional[Sequence[str]] = None) -> List[Dict[str, Any]]:
        out = []
        wanted = list(ids) if ids is not None else None
        for r in self.records(open_only):
            if wanted is not None and r.id not in wanted:
                continue
            out.append(lookup_saints(r, book_slug, chapter, verse))
        if wanted is not None:
            have = {r.id for r in self.records(open_only)}
            for w in wanted:
                if w not in have:
                    out.append(_result(None, STATUS_MISSING_DATA, R_NOT_LOADED, version_id=w))
        return out

    def summary(self, open_only: bool = True) -> List[Dict[str, Any]]:
        return [r.metadata() for r in self.records(open_only)]

    def records_summary(self, open_only: bool = True) -> List[Dict[str, Any]]:
        """One short line per record (``VersionRecord.summary``: id, title, language, numbering, licence,
        distribution, verse counts, SWORD stored-slot counts, licence decision).  ``open_only=False``
        lists local-only records too (for local display, never for public output)."""
        return [r.summary() for r in self.records(open_only)]

    # -- construction from the known inputs ---------------------------------------------------------

    #: Environment variables read by ``from_env``.
    ENV = {"hebps_zip": "CTS_TRILINGUAL_HEBPS_ZIP", "peshitta_zip": "CTS_TRILINGUAL_PESHITTA_ZIP",
           "targum_dir": "CTS_TRILINGUAL_TARGUM_DIR", "tvtms_path": "CTS_TRILINGUAL_TVTMS",
           "accept_crosswire_pd_label": "CTS_TRILINGUAL_HEBPS_ACCEPT_PD"}

    @classmethod
    def from_paths(cls, hebps_zip: Optional[Union[str, Path]] = None, peshitta_zip: Optional[Union[str, Path]] = None,
                   targum_dir: Optional[Union[str, Path]] = None, tvtms_path: Optional[Union[str, Path]] = None,
                   accept_crosswire_pd_label: Optional[bool] = None, extra: Sequence[Union[str, Path]] = (),
                   strict: bool = True) -> "VersionRegistry":
        """A registry of the known versional inputs, each optional: the CrossWire ``Vulgate_HebPs`` and
        ``Peshitta`` ZIPs (SHA-256 checked), a directory of Sefaria Targum files (one record per file) and
        any ``extra`` sources (``load_versions``).  ``tvtms_path`` (an original TVTMS ``.txt`` or a compact
        file) replaces the vendored TVTMS tables for the routes (``use_tvtms``).
        ``accept_crosswire_pd_label``: True / False is the owner's decision for Vulgate_HebPs; None reads
        env ``CTS_TRILINGUAL_HEBPS_ACCEPT_PD`` (default: not accepted -> local_only).
        ``strict``: a given path that cannot be read raises; otherwise it is recorded in ``inputs`` and
        skipped.  ``inputs`` says, per input, ``loaded`` (with record ids), ``not_given`` or the error.
        A Targum *directory* is read recursively (``sefaria.load_report``): ``inputs['targum_dir']`` also
        holds ``load_report`` (the ``sefaria.LoadReport``: skipped JSON, manifest matches, unmatched rows and
        files; it names local-only files, so it is for local display only) and ``coverage_complete``.

        ``inputs[name]['path']`` is the local path as given (runtime only, for hashing on this machine);
        ``label`` is its portable name and ``error`` texts have local paths replaced by labels.  Serialise
        ``inputs_summary()``, never ``inputs`` itself."""
        reg = cls()
        reg.inputs = {}
        reg.tvtms = None

        def err_text(exc: BaseException, path: Any, label: str) -> str:
            return scrub_paths("%s: %s" % (type(exc).__name__, exc),
                               [(path, label), (Path(str(path)).parent, "<%s>" % label.split("/")[0])])

        def attempt(name: str, path: Any, load: Callable[[], List[VersionRecord]]) -> None:
            if path is None or str(path) == "":
                reg.inputs[name] = {"status": "not_given"}
                return
            label = path_label(path)
            try:
                recs = load()
            except Exception as exc:  # noqa: BLE001 - reported, or re-raised when strict
                if strict:
                    raise
                reg.inputs[name] = {"status": "error", "path": str(path), "label": label,
                                    "error": err_text(exc, path, label)}
                return
            ids = [reg.add(r).id for r in recs]
            reg.inputs[name] = {"status": "loaded", "path": str(path), "label": label, "records": ids}

        if tvtms_path:
            label = path_label(tvtms_path)
            # a TVTMS file under a quarantine folder (as supplied or resolved) is local_only by its location:
            # recorded here; the CLI leaves it out of an open run (it would shape open output)
            where = path_local_only_reason(gate_paths(tvtms_path))
            try:
                reg.tvtms = use_tvtms(tvtms_path)
                reg.inputs["tvtms_path"] = {"status": "loaded", "path": str(tvtms_path), "label": label,
                                            "form": reg.tvtms.meta.get("form")}
            except Exception as exc:  # noqa: BLE001
                if strict:
                    raise
                reg.inputs["tvtms_path"] = {"status": "error", "path": str(tvtms_path), "label": label,
                                            "error": err_text(exc, tvtms_path, label)}
            if where is not None:
                reg.inputs["tvtms_path"]["local_only_reason"] = "quarantine path marker on the %s" % where
        else:
            reg.inputs["tvtms_path"] = {"status": "not_given", "using": tvtms_source()}

        from . import sword as _sword
        attempt("hebps_zip", hebps_zip, lambda: [_sword.load_record(hebps_zip, module="Vulgate_HebPs",
                                                                    accept_crosswire_pd_label=accept_crosswire_pd_label)])
        attempt("peshitta_zip", peshitta_zip, lambda: [_sword.load_record(peshitta_zip, module="Peshitta")])
        targum_report: List[Any] = []

        def load_targums() -> List[VersionRecord]:
            from . import sefaria as _sefaria
            d = Path(targum_dir)
            if d.is_dir():
                rep = _sefaria.load_report(d)
                targum_report.append(rep)
                return rep.records
            return load_versions(targum_dir, kind=KIND_SEFARIA)

        attempt("targum_dir", targum_dir, load_targums)
        if targum_report and reg.inputs.get("targum_dir", {}).get("status") == "loaded":
            # The full report (names local-only files too: for local display, never for open output as is).
            reg.inputs["targum_dir"]["load_report"] = targum_report[0]
            reg.inputs["targum_dir"]["coverage_complete"] = targum_report[0].complete
            if targum_report[0].invalid_manifests:
                # diagnostic: a present licence manifest could not be read / trusted; its records are local_only
                reg.inputs["targum_dir"]["licence_manifest_invalid"] = True
            # full lines (row paths, key names, sub-folders: stderr and local output only) and open-safe lines
            probs = licence_manifest_problems(targum_report[0], open_only=False)
            if probs:
                reg.inputs["targum_dir"]["licence_manifest_problems"] = probs
                reg.inputs["targum_dir"]["licence_manifest_problems_open"] = licence_manifest_problems(
                    targum_report[0], open_only=True)
        for i, x in enumerate(extra or ()):
            attempt("extra[%d]" % i, x, lambda x=x: load_versions(x))
        return reg

    def inputs_summary(self, open_only: bool = True) -> Dict[str, Dict[str, Any]]:
        """``inputs`` in a form fit for output: per input its status, portable ``label``, the record ids
        (open records only with ``open_only``), the TVTMS form, ``coverage_complete`` for a Targum
        directory and the (path-scrubbed) error.  No local path and no ``load_report``; in open mode a
        local-only record is neither named nor counted."""
        shown = {r.id for r in self.records(open_only)}
        out: Dict[str, Dict[str, Any]] = {}
        for name in sorted(self.inputs):
            info = self.inputs[name]
            d: Dict[str, Any] = {"status": info.get("status")}
            for k in ("label", "form", "using", "error"):
                if info.get(k) is not None:
                    d[k] = scrub_paths(info[k]) if isinstance(info[k], str) else info[k]
            if "records" in info:
                d["records"] = [rid for rid in info["records"] if rid in shown]
            if "coverage_complete" in info:
                d["coverage_complete"] = bool(info["coverage_complete"])
            if info.get("licence_manifest_invalid"):
                d["licence_manifest_invalid"] = True
            problems = licence_manifest_problem_lines(info, open_only)
            if problems:
                d["licence_manifest_problems"] = problems
            if info.get("local_only_reason"):
                d["local_only_reason"] = info["local_only_reason"]
            out[name] = d
        return out

    @classmethod
    def from_env(cls, environ: Optional[Dict[str, str]] = None, strict: bool = False) -> "VersionRegistry":
        """``from_paths`` with the paths from ``CTS_TRILINGUAL_HEBPS_ZIP``, ``CTS_TRILINGUAL_PESHITTA_ZIP``,
        ``CTS_TRILINGUAL_TARGUM_DIR``, ``CTS_TRILINGUAL_TVTMS`` and the HebPs opt-in from
        ``CTS_TRILINGUAL_HEBPS_ACCEPT_PD`` ('1' / 'true' / 'yes').  Unset variables are skipped; an
        unreadable path is recorded in ``inputs`` (raised with ``strict``)."""
        env = os.environ if environ is None else environ
        get = lambda k: (env.get(cls.ENV[k]) or "").strip() or None  # noqa: E731
        accept = _truthy(env.get(cls.ENV["accept_crosswire_pd_label"]))
        return cls.from_paths(hebps_zip=get("hebps_zip"), peshitta_zip=get("peshitta_zip"),
                              targum_dir=get("targum_dir"), tvtms_path=get("tvtms_path"),
                              accept_crosswire_pd_label=accept, strict=strict)


def _truthy(val: Optional[str]) -> bool:
    return str(val or "").strip().lower() in ("1", "true", "yes", "on")


#: (substring of a ``sefaria`` manifest problem, the class open output names instead of the problem itself), in
#: the order they are tried (``sefaria._read_manifest_rows`` / ``_manifest_shape_problems``).
_MANIFEST_PROBLEM_CLASSES: Tuple[Tuple[str, str], ...] = (
    ("cannot be read or parsed", "cannot be read or parsed"),
    ("more than once in one object", "a key given more than once"),
    ("manifest-level licence field", "a manifest-level licence field is not a licence label"),
    (": section ", "a section is not a list or an object"),
    ("holds no row that could be read", "no row could be read"),
    ("not an object or a list of rows", "not an object or a list of rows"),
)
_ROW_PROBLEM_RE = re.compile(r"\brow \d+ \(")


def _manifest_problem_class(reason: str) -> str:
    """The generic class of one ``sefaria`` manifest problem (no row path, key name or file name)."""
    for needle, cls in _MANIFEST_PROBLEM_CLASSES:
        if needle in reason:
            return cls
    if _ROW_PROBLEM_RE.search(reason):
        return "a row is invalid"
    return "invalid"


def licence_manifest_problems(report: Any, open_only: bool = True) -> List[str]:
    """One portable line per licence-manifest problem of a ``sefaria.LoadReport``: a manifest that is present but
    cannot be used (``invalid_manifests``: every record below its folder is local_only) and a folder holding
    several manifests (``several_manifests``: all apply, the most restrictive wins).  Never a record, a text or
    a count of records.

    ``open_only=False`` (stderr and local output): the manifest file(s) by their path relative to the evidence
    root and the reasons word for word -- which may name a manifest row's file (``row N (section): <path>``), a
    key, or the sub-folder of local-only material.  ``open_only=True`` (the default; open output): a manifest is
    named only when it lies at the top of the evidence (folder ``.``), with the number of problems and their
    generic classes (``_manifest_problem_class``: 'cannot be read or parsed', 'a row is invalid', 'a key given
    more than once', ...); a manifest in a sub-folder is not named at all (its folder holds the records it makes
    local_only), and neither is a sub-folder holding several manifests -- both are named on stderr."""
    out: List[str] = []
    for m in getattr(report, "invalid_manifests", None) or []:
        reasons = [str(x) for x in m.get("invalid") or []]
        folder = str(m.get("folder") or ".")
        top = folder in (".", "")
        if not open_only:
            where = str(m.get("file") or "LICENCE_MANIFEST.json")
            if not top:
                where = "%s (folder %s)" % (where, folder)
            out.append(scrub_paths("licence manifest %s cannot be used (%s): every record below its folder is "
                                   "local_only" % (where, "; ".join(reasons) or "invalid")))
            continue
        classes = list(dict.fromkeys(_manifest_problem_class(r) for r in reasons)) or ["invalid"]
        what = "%d problem(s): %s" % (max(len(reasons), 1), "; ".join(classes))
        if top:
            name = safe_name(Path(str(m.get("file") or "LICENCE_MANIFEST.json")).name)
            out.append("licence manifest %s cannot be used (%s): every record below its folder is local_only "
                       "(the details are printed on the console)" % (name, what))
        else:
            out.append("a licence manifest in a sub-folder of the Targum folder cannot be used (%s): the records "
                       "below it are local_only (the manifest is named on the console)" % what)
    for m in getattr(report, "several_manifests", None) or []:
        files = [str(x) for x in m.get("files") or []]
        folder = str(m.get("folder") or ".")
        if not open_only:
            out.append(scrub_paths("folder %s holds %d licence manifests (%s): all apply, the most restrictive wins, "
                                   "and the coverage is not complete" % (folder, len(files), ", ".join(files))))
        elif folder in (".", ""):
            out.append("the top folder of the licence evidence holds %d licence manifests (%s): all apply, the most "
                       "restrictive wins, and the coverage is not complete"
                       % (len(files), ", ".join(safe_name(Path(f).name) for f in files)))
        else:
            out.append("a sub-folder of the Targum folder holds %d licence manifests (named on the console): all "
                       "apply, the most restrictive wins, and the coverage is not complete" % len(files))
    return out


def licence_manifest_problem_lines(info: Mapping[str, Any], open_only: bool = True) -> List[str]:
    """The licence-manifest problem lines of one registry input (``VersionRegistry.inputs[name]``) fit for the
    output mode: the open-safe lines for open output (``open_only``), the full ones otherwise."""
    key = "licence_manifest_problems_open" if open_only else "licence_manifest_problems"
    return [str(x) for x in info.get(key) or []]


#: ``unmatched_rows`` reasons of a kept row whose file is absent or could not be loaded (the other reasons -- a
#: sha256 pin that differs, an ambiguous row, a file another row matched, a file that is there but is not a
#: version file -- mean the file is there).
KEPT_ROW_MISSING_REASONS = ("no version file matched", "matched a version file that was not loaded")

#: Reason of a kept row whose file is there, readable, but not a version file (a Sefaria index / schema file,
#: ``books.json``, ...): not a missing input (``KEPT_ROW_MISSING_REASONS``), a row that keeps no record.
KEPT_ROW_NOT_A_VERSION_FILE = "names a file that is not a version file"


def _skipped_non_version_files(report: Any) -> Dict[str, Tuple[str, Path]]:
    """{normalised path relative to the folder imported: (skip reason, the file)} of the JSON files ``load_report``
    skipped because they are readable but not version files (an unreadable file, a licence manifest: not
    listed)."""
    from . import sefaria as S
    out: Dict[str, Tuple[str, Path]] = {}
    d = Path(str(getattr(report, "local_directory", None) or "."))
    for s in getattr(report, "skipped", None) or []:
        reason = str(s.get("reason") or "")
        if not reason or reason.startswith("unreadable") or "licence manifest" in reason:
            continue
        out[S.norm_relpath(s.get("path") or "")] = (reason, d / str(s.get("path") or ""))
    return out


def _row_names_skipped(row: Any, to_d: Callable[[str], Optional[str]],
                       skipped: Mapping[str, Tuple[str, Path]]) -> Optional[str]:
    """The skip reason of the file a kept ``row`` names when that file is one ``_skipped_non_version_files``
    lists: a key of the row (relative to its manifest's folder) made relative to the folder imported by ``to_d``
    equals a skipped file's key; or one of them ends with the other at a folder boundary (the loader's path-tail
    rule) AND the row pins no sha256 or the skipped file's sha256 is the pin -- so a kept file that is absent is
    never taken for another file of the same name elsewhere in the folder (it stays a missing input)."""
    pin = str(getattr(row, "sha256", None) or "").strip().lower()
    for k in getattr(row, "keys", None) or ():
        kd = to_d(k)
        if not kd:
            continue
        for sk, (why, path) in skipped.items():
            if sk == kd:
                return why
            if sk.endswith("/" + kd) or kd.endswith("/" + sk):
                if not pin:
                    return why
                try:
                    if _sha256_file(path) == pin:
                        return why
                except OSError:
                    continue
    return None


def kept_rows_not_loaded(report: Any) -> List[Dict[str, Any]]:
    """Kept rows (``kept: true``) of the licence manifests governing a Targum folder load (``sefaria.LoadReport``)
    that keep no loaded file, as ``{"manifest", "index", "section", "kept", "path", "reason"}``; the reason
    starts with one of ``KEPT_ROW_MISSING_REASONS`` when the file is absent or could not be loaded, and with
    ``KEPT_ROW_NOT_A_VERSION_FILE`` when it is there and readable but is not a version file (the loader skipped
    it, e.g. a Sefaria index / schema file with no 'text'): that file is not missing, it gives no record.

    * The primary (topmost) manifest: its ``unmatched_rows`` (``sefaria.load_report`` scopes them to the folder
      imported).
    * Every other manifest that governs files below the folder imported -- one in a sub-folder, a second one
      beside another, one at or above the folder below the topmost -- whose kept list ``load_report`` reads as
      licence evidence but does not check against what loaded: matched here with the loader's own matcher
      (``sefaria._Evidence``, read-only), only rows naming files below the folder imported.  So a kept file has
      the same verdict whichever folder ``--targum-dir`` names.
    * A manifest that cannot be used (``invalid``: e.g. a row naming no file, or one that is not an object) is
      left out: its records are local_only and ``licence_manifest_problems`` reports it.

    ``manifest`` is the manifest's path relative to the folder imported (``../NAME`` for one above it) and
    ``path`` the row's path as written: both name local files, for stderr only."""
    out: List[Dict[str, Any]] = []
    d_abs = getattr(report, "local_directory", None)
    skipped = _skipped_non_version_files(report) if d_abs else {}
    man = getattr(report, "manifest", None)
    if man is not None and not getattr(man, "is_invalid", False):
        from . import sefaria as S
        prefix0 = ""
        if d_abs and man.path:
            rel = os.path.relpath(os.path.abspath(str(d_abs)), os.path.abspath(str(Path(str(man.path)).parent)))
            prefix0 = "" if rel == "." else S.norm_relpath(rel)

        def to_d0(k: str) -> Optional[str]:
            if not prefix0:
                return k
            return k[len(prefix0) + 1:] if k.startswith(prefix0 + "/") else None

        rows = list(getattr(man, "rows", None) or [])
        for r in getattr(report, "unmatched_rows", None) or []:
            if r.get("kept") is not True:
                continue
            r = dict(r, manifest=safe_name(Path(str(man.path)).name) if man.path else None)
            idx = r.get("index")
            if (skipped and str(r.get("reason") or "").startswith("no version file matched")
                    and isinstance(idx, int) and 0 <= idx < len(rows)):
                why = _row_names_skipped(rows[idx], to_d0, skipped)
                if why is not None:
                    r["reason"] = "%s (%s)" % (KEPT_ROW_NOT_A_VERSION_FILE, why)
            out.append(r)
    if not d_abs:
        return out
    from . import sefaria as S
    d = Path(d_abs)
    key = lambda p: os.path.normcase(os.path.abspath(str(p)))  # noqa: E731
    chain = S.manifest_chain(d)
    others = list(chain[1:])                               # chain[0]: the primary, covered above
    for s in getattr(report, "skipped", None) or []:
        if str(s.get("reason") or "").startswith("a licence manifest in a subfolder"):
            others.append(d / str(s.get("path")))
    if not others:
        return out
    failed = {key(d / str(e.get("path"))) for e in getattr(report, "load_errors", None) or []}
    ev = S._Evidence()
    seen: Set[str] = {key(chain[0])} if chain else set()
    for mpath in others:
        if key(mpath) in seen:
            continue
        seen.add(key(mpath))
        folder = Path(os.path.abspath(str(mpath))).parent
        ctx = ev.context(folder, mpath)
        m = ctx.manifest
        if m.is_invalid or not m.has_kept_list:
            continue
        below = key(folder) == key(d) or key(folder).startswith(key(d).rstrip(os.sep) + os.sep)
        prefix = "" if below else S.norm_relpath(os.path.relpath(str(d), str(folder)))
        label = Path(os.path.relpath(str(mpath), str(d))).as_posix() if below else "../" + safe_name(mpath.name)
        applied = ctx.applied_rows()
        conflict_rows = {c["row"] for lst in ctx.conflicts.values() for c in lst}
        amb_rows = {a["row"]: a for a in ctx.ambiguous}
        second = {ri for lst in ctx.secondary_by_file.values() for ri, _how in lst}
        for row in m.kept_rows():
            fi = applied.get(row.index)
            if fi is not None:
                fkey = ctx.files[fi].key
                if prefix and not (fkey == prefix or fkey.startswith(prefix + "/")):
                    continue
                if key(ctx.files[fi].path) not in failed:
                    continue                               # kept and loaded
                reason = "matched a version file that was not loaded (%s)" % ctx.files[fi].rel
            else:
                if prefix and not S._in_scope(row, prefix):
                    continue
                if row.index in conflict_rows:
                    reason = "sha256 differs from the file(s) it names (manifest_digest_mismatch)"
                elif row.index in amb_rows:
                    reason = "ambiguous: %s" % (amb_rows[row.index].get("reason") or "several files match")
                elif row.index in second:
                    reason = "names a file another row matched"
                else:
                    sub = "" if key(folder) == key(d) else (
                        S.norm_relpath(os.path.relpath(str(folder), str(d))) if below else None)

                    def to_d(k: str, sub: Optional[str] = sub, prefix: str = prefix) -> Optional[str]:
                        if sub is None:                    # a manifest above the folder imported
                            return k[len(prefix) + 1:] if prefix and k.startswith(prefix + "/") else None
                        return (sub + "/" + k) if sub else k

                    why = _row_names_skipped(row, to_d, skipped) if skipped else None
                    reason = ("%s (%s)" % (KEPT_ROW_NOT_A_VERSION_FILE, why) if why is not None
                              else "no version file matched")
            out.append({"manifest": label, "index": row.index, "section": row.section, "kept": True,
                        "path": scrub_paths(row.path) if row.path else None, "reason": reason})
    return out


# ---------------------------------------------------------------------------------------------------
# Export (product files with an isolation marker)
# ---------------------------------------------------------------------------------------------------

#: The marker every ``write_records`` export leaves in its directory.
EXPORT_MARKER = ".trilingual-versions-export.json"
EXPORT_MARKER_SCHEMA = "trilingual-versions-export/v1"
EXPORT_MODE_OPEN = DISTRIBUTION_OPEN
EXPORT_MODE_LOCAL = DISTRIBUTION_LOCAL
INDEX_NAME = "versions-index.json"


class ExportIsolationError(ValueError):
    """An export was refused because its directory holds another mode's product (or files it must not
    overwrite).  ``offending`` names the files (relative to the directory); nothing was written."""

    def __init__(self, message: str, offending: Sequence[str] = ()):
        super().__init__(message)
        self.offending = list(offending)


def _sha256_file(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _has_local_only(obj: Any) -> bool:
    """True when parsed product JSON says anything in it is local-only (a ``distribution: local_only``
    anywhere, or a top-level ``open_only: false``)."""
    stack = [obj]
    top = True
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if x.get("distribution") == DISTRIBUTION_LOCAL:
                return True
            if top and x.get("open_only") is False:
                return True
            stack.extend(x.values())
        elif isinstance(x, list):
            stack.extend(x)
        top = False
    return False


def _looks_like_product(obj: Any, name: str) -> bool:
    """A JSON written by ``write_records`` (a record's ``to_dict`` or the index), with or without a marker."""
    if not isinstance(obj, dict):
        return False
    if name == INDEX_NAME:
        return "open_only" in obj and "records" in obj
    return {"id", "kind", "distribution", "licence"} <= set(obj)


def _json_bytes(obj: Any) -> bytes:
    """The bytes ``write_records`` writes for ``obj``: indented JSON, ``ensure_ascii=False``, UTF-8, ``\\n`` line
    ends on every platform (bytes, never text mode: no CR LF on Windows), no trailing newline."""
    return json.dumps(obj, ensure_ascii=False, indent=1).encode("utf-8")


def _not_a_regular_file(p: Path) -> Optional[str]:
    """None when ``p`` does not exist or is a regular file (not a symbolic link); else what it is.  An export never
    reads, writes or removes such an entry (a marker that is a folder would crash the export, one that is a link
    would be written through)."""
    try:
        st = os.lstat(p)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, ValueError) as exc:
        return "an entry that cannot be examined (%s)" % type(exc).__name__
    if stat.S_ISREG(st.st_mode):
        return None
    if stat.S_ISLNK(st.st_mode):
        return "a symbolic link"
    if stat.S_ISDIR(st.st_mode):
        return "a folder"
    return "a special file (FIFO, device or socket)"


def read_export_marker(out_dir: Union[str, Path]) -> Optional[Dict[str, Any]]:
    """The export marker of a directory (``EXPORT_MARKER``), or None.  Raises ExportIsolationError when a
    marker exists but is not a regular file (a folder, a symbolic link: checked with ``lstat``) or cannot be
    read (the directory's mode is then unknown)."""
    p = Path(out_dir) / EXPORT_MARKER
    why = _not_a_regular_file(p)
    if why is not None:
        raise ExportIsolationError("export marker %s is %s, not a file: the directory's mode is unknown (and the "
                                   "marker would be written %s) -- use an empty directory (nothing was written)"
                                   % (p, why, "through the link" if why == "a symbolic link" else "over it"),
                                   [EXPORT_MARKER])
    if not os.path.lexists(p):
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ExportIsolationError("export marker %s is unreadable (%s); the directory's mode is unknown — "
                                   "use an empty directory" % (p, exc), [EXPORT_MARKER])
    if not isinstance(data, dict) or data.get("mode") not in (EXPORT_MODE_OPEN, EXPORT_MODE_LOCAL):
        raise ExportIsolationError("export marker %s has no valid 'mode'; the directory's mode is unknown — "
                                   "use an empty directory" % p, [EXPORT_MARKER])
    return data


def check_export_target(out_dir: Union[str, Path], open_only: bool = True,
                        names: Sequence[str] = (), *, resume: Iterable[str] = ()) -> Dict[str, Any]:
    """Check that ``out_dir`` may receive an export in this mode; raise ``ExportIsolationError`` otherwise.

    * an open export refuses a directory whose marker says ``local_only``, or that holds any JSON product
      whose metadata says local-only (``distribution: local_only`` anywhere, or an index with
      ``open_only: false``) — markerless legacy products included;
    * a local-only export refuses a directory whose marker says ``open``, or that holds a markerless
      legacy open product (an index with ``open_only: true``);
    * a file the export would write (``names``) may replace only a product file: one listed in the
      directory's marker, or (no marker) a legacy product of this writer; any other file of that name is
      refused rather than overwritten, and so is one that is not a regular file (a folder, a symbolic link);
    * first of all, open and local-only output never share a folder tree (``report.check_mode_isolation``, on
      ``out_dir`` as given, so a folder its spelling passes through a symbolic link counts too): an output folder
      of the other mode (run marker, export marker or ``LOCAL-ONLY-OUTPUT.txt``) above ``out_dir`` or anywhere
      below it, or a marker there that cannot be read, is refused -- also when ``out_dir`` does not exist yet.
      Same-mode folders may nest (``report.write_version_records`` writes into ``<run folder>/versions/records``).
    ``resume``: names of files an export of this writer into ``out_dir`` was writing when it was stopped outright
    (SIGKILL, power loss), as the caller's own journal vouches (``cli``: its pending log, under a run marker that
    says the run did not finish): such a file may be overwritten although the export marker does not list it.
    Returns ``{"mode", "previous_marker", "previous_files"}`` (files listed in the previous marker)."""
    out = Path(out_dir)
    mode = EXPORT_MODE_OPEN if open_only else EXPORT_MODE_LOCAL
    info: Dict[str, Any] = {"mode": mode, "previous_marker": None, "previous_files": {}}
    from ..report import OutputRefused, check_mode_isolation   # lazy: report does not import this module
    try:
        check_mode_isolation(out_dir, open_only=open_only)      # as given (links count); strict=False
    except OutputRefused as exc:
        raise ExportIsolationError(str(exc), []) from None
    if not out.exists():
        return info
    if not out.is_dir():
        raise ExportIsolationError("%s exists and is not a directory" % out, [str(out)])
    marker = read_export_marker(out)
    listed: Dict[str, str] = {}
    if marker is not None:
        info["previous_marker"] = marker
        for e in marker.get("files") or []:
            if isinstance(e, dict) and isinstance(e.get("name"), str):
                listed[e["name"]] = str(e.get("sha256") or "")
        info["previous_files"] = listed
        if marker["mode"] != mode:
            raise ExportIsolationError(
                "%s holds a %s export (marker %s, %d files: %s); a %s export must go to a separate directory"
                % (out, marker["mode"], EXPORT_MARKER, len(listed), ", ".join(sorted(listed)) or "none", mode),
                [EXPORT_MARKER] + sorted(listed))
    offending: List[str] = []
    reasons: List[str] = []
    legacy_products: Set[str] = set()
    for p in sorted(out.rglob("*.json")):
        rel = p.relative_to(out).as_posix()
        if rel == EXPORT_MARKER or not p.is_file():
            continue
        try:
            obj = json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            obj = None
        if obj is None:
            continue
        product = _looks_like_product(obj, p.name)
        if product and "/" not in rel:
            legacy_products.add(rel)
        if mode == EXPORT_MODE_OPEN and _has_local_only(obj):
            offending.append(rel)
            reasons.append("%s: its metadata says local_only" % rel)
        elif (mode == EXPORT_MODE_LOCAL and marker is None and p.name == INDEX_NAME and isinstance(obj, dict)
              and obj.get("open_only") is True):
            offending.append(rel)
            reasons.append("%s: a markerless open export index" % rel)
    if offending:
        raise ExportIsolationError(
            "refusing the %s export into %s: %s. Keep open and local-only exports in separate directories "
            "(nothing was written)" % (mode, out, "; ".join(reasons)), offending)
    odd = [(n, why) for n in dict.fromkeys(list(names) + [INDEX_NAME]) for why in [_not_a_regular_file(out / n)] if why]
    if odd:
        raise ExportIsolationError(
            "refusing the %s export into %s: %s -- an export never writes over or through such an entry; move it "
            "away or use an empty directory (nothing was written)"
            % (mode, out, "; ".join("%s is %s, not a file" % x for x in odd)), [n for n, _ in odd])
    clash = []
    resumed = set(resume)
    for n in names:
        p = out / n
        if p.exists() and n not in listed and n not in resumed and not (marker is None and n in legacy_products):
            clash.append(n)
    if clash:
        raise ExportIsolationError(
            "refusing to overwrite %d file(s) in %s that no earlier export of this writer listed: %s "
            "(nothing was written)" % (len(clash), out, ", ".join(clash)), clash)
    return info


def _export_name(record_id: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", record_id).strip("_") or "record"


def _export_names(ids: Sequence[str]) -> List[str]:
    """The file names ``write_records`` gives records with these ids, in this order (``<safe id>.json``; a name
    used before, case-insensitively, or the index's name gets ``_2``, ``_3``, ...)."""
    out: List[str] = []
    used: Set[str] = set()
    for rid in ids:
        name = _export_name(rid)
        base, n = name, 2
        while name.lower() in used or (name + ".json").lower() == INDEX_NAME:
            name, n = "%s_%d" % (base, n), n + 1
        used.add(name.lower())
        out.append(name + ".json")
    return out


def _listed_export_names(ids: Sequence[str], listed: Iterable[Any]) -> List[str]:
    """The file names of the records ``ids`` (index order) of an export whose marker lists the names ``listed``:
    per id the first of ``<safe id>.json``, ``<safe id>_2.json``, ... that the marker lists and no earlier id
    took (case-insensitively; never the index's name).  For an export as ``write_records`` wrote it these are
    ``_export_names(ids)``; after ``withdraw_records`` took out a record whose name had pushed a later one to
    ``_2``, the later record keeps its ``_2`` file and is still found.  An id none of whose names is listed gets
    the name ``write_records`` would give it (the caller reports it as not listed)."""
    names = {str(n) for n in listed if isinstance(n, str)}
    out: List[str] = []
    used: Set[str] = set()
    for rid, default in zip(ids, _export_names(ids)):
        base = _export_name(rid)
        name, n, chosen = base, 2, None
        for _ in range(len(names) + 2):
            cand = name + ".json"
            if cand in names and cand.lower() not in used and cand.lower() != INDEX_NAME:
                chosen = cand
                break
            name, n = "%s_%d" % (base, n), n + 1
        chosen = chosen or default
        used.add(chosen.lower())
        out.append(chosen)
    return out


def _digest_matches(p: Path, sha: str) -> bool:
    """``report.digest_matches``: the recorded file, or the same text with LF line ends spelt CR LF."""
    from ..report import digest_matches                      # lazy: report does not import this module
    return digest_matches(p, sha)


def stale_product_files(out_dir: Union[str, Path], rewrite: Sequence[str],
                        info: Optional[Dict[str, Any]] = None, *,
                        resume: Iterable[str] = ()) -> Tuple[List[str], List[Tuple[str, str]]]:
    """``(removable, unsafe)``: the product files of ``out_dir`` that an export writing ``rewrite`` would
    leave behind (*stale*): files the previous marker listed, and top-level JSON that looks like a product
    of this writer (``_looks_like_product``, markerless legacy output included), that this run does not
    rewrite.  ``removable``: listed in the marker with a sha256 equal to the file's.  ``unsafe``:
    ``(name, why)`` for every other stale file (changed since the marker, no recorded digest, not listed by
    any marker, or no marker at all): such a directory cannot take the export (``write_records`` fails).
    ``resume`` (``check_export_target``): a stale file an interrupted export of this writer was writing is
    removable whatever its bytes -- it is that run's own file, which no marker could record yet."""
    out = Path(out_dir)
    resumed = set(resume)
    if info is None:
        marker = read_export_marker(out) if out.is_dir() else None
        listed = {}
        for e in (marker or {}).get("files") or []:
            if isinstance(e, dict) and isinstance(e.get("name"), str):
                listed[e["name"]] = str(e.get("sha256") or "")
    else:
        marker = info.get("previous_marker")
        listed = dict(info.get("previous_files") or {})
    now = {n.lower() for n in rewrite} | {EXPORT_MARKER.lower()}
    removable: List[str] = []
    unsafe: List[Tuple[str, str]] = []
    if not out.is_dir():
        return removable, unsafe
    seen: Set[str] = set()
    for name, sha in sorted(listed.items()):
        if name.lower() in now:
            continue
        seen.add(name)
        p = out / name
        if "/" in name or "\\" in name or name in ("", ".", ".."):
            if p.exists():
                unsafe.append((name, "the marker lists a name that is not a top-level product file"))
            continue
        if not os.path.lexists(p):
            continue
        if _not_a_regular_file(p) is not None:
            unsafe.append((name, "listed in the marker but not a file (%s)" % _not_a_regular_file(p)))
        elif name in resumed:
            removable.append(name)
        elif not sha:
            unsafe.append((name, "listed in the marker without a sha256"))
        elif not _digest_matches(p, sha):
            unsafe.append((name, "changed since the previous export (sha256 differs from the marker)"))
        else:
            removable.append(name)
    for p in sorted(out.iterdir(), key=lambda q: q.name):
        if not p.is_file() or not p.name.lower().endswith(".json") or p.name in seen or p.name.lower() in now:
            continue
        if p.name in resumed and _not_a_regular_file(p) is None:
            removable.append(p.name)
            continue
        try:
            obj = json.loads(p.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if _looks_like_product(obj, p.name):
            unsafe.append((p.name, ("a product file no export marker lists" if marker is not None else
                                    "a legacy product file (no export marker: its digest cannot be checked)")))
    return removable, unsafe


def write_records(records: Iterable[VersionRecord], out_dir: Union[str, Path], open_only: bool = True,
                  include_text: bool = True, *, remove_stale: bool = True, resume: Iterable[str] = ()) -> List[Path]:
    """Write one JSON file per record plus ``versions-index.json`` into an explicit ``out_dir`` (created),
    and the export marker ``.trilingual-versions-export.json`` (mode ``open`` | ``local_only``, the files
    written with their sha256).  Returns the paths written (records, index, marker).

    With ``open_only`` (default) local-only records are excluded entirely: no file, no metadata, no counts.
    Records carry portable provenance only (``source_path`` relative, ``source_label``); no local path.

    Isolation (``check_export_target``, before anything is written): an open export refuses a directory
    marked ``local_only`` or holding any product JSON whose metadata says local-only (also markerless
    legacy products); a local-only export refuses a directory marked ``open`` (or a markerless open index);
    neither overwrites a file that no earlier export listed.

    Stale files (``stale_product_files``, also before anything is written): product files of an earlier
    export that this run does not rewrite are removed only when the previous marker lists them with a
    sha256 equal to the file's.  If any stale product file cannot be removed safely (changed since, even by
    one byte; no marker; not listed), or ``remove_stale`` is False while stale files exist, the export
    fails with ``ExportIsolationError`` naming them and asking for a fresh output directory: it never
    reports success with stale files present.  Refusal leaves the directory unchanged.

    ``resume``: the names of files an earlier export of this writer into ``out_dir`` was writing when it was stopped
    outright (no clean failure path), as the caller's journal vouches (``cli``: the pending log of a run marked
    incomplete, for a run that rewrites this export): they may be overwritten although the export marker does not
    list them (a record of a new id), and one this export does not rewrite is removed whatever its bytes
    (``stale_product_files``).  Every other file is checked as above.  The order of the writes (stale files
    removed, records, index, export marker last) leaves the export marker readable at every stop between two
    writes."""
    out = Path(out_dir)
    recs = list(records)
    chosen = filter_open(recs) if open_only else recs
    names: List[Tuple[str, VersionRecord]] = list(zip(_export_names([r.id for r in chosen]), chosen))
    rewrite = [n for n, _ in names] + [INDEX_NAME]
    resumed = sorted(set(resume))
    info = check_export_target(out, open_only=open_only, names=rewrite, resume=resumed)
    removable, unsafe = stale_product_files(out, rewrite, info, resume=resumed)
    if unsafe:
        raise ExportIsolationError(
            "refusing the %s export into %s: %d stale product file(s) from an earlier export would be left "
            "behind and cannot be removed safely (%s). Use a fresh output directory (nothing was written)"
            % (info["mode"], out, len(unsafe), "; ".join("%s: %s" % u for u in unsafe)), [n for n, _ in unsafe])
    if removable and not remove_stale:
        raise ExportIsolationError(
            "refusing the %s export into %s with remove_stale=False: %d stale product file(s) would be left "
            "behind (%s). Use a fresh output directory or allow their removal (nothing was written)"
            % (info["mode"], out, len(removable), ", ".join(removable)), removable)
    removed: List[str] = []
    for name in removable:
        p = out / name
        expected = info["previous_files"].get(name, "")
        try:
            if _not_a_regular_file(p) is not None or (name not in resumed and not _digest_matches(p, expected)):
                raise ExportIsolationError(
                    "stale file %s changed during the export; use a fresh output directory" % name, [name])
            p.unlink()
        except OSError as exc:
            raise ExportIsolationError("stale file %s could not be removed (%s); use a fresh output directory"
                                       % (name, type(exc).__name__), [name])
        removed.append(name)
    out.mkdir(parents=True, exist_ok=True)
    written: List[Path] = []
    # bytes, never text mode: '\n' line ends on every platform, so a record has the same bytes and sha256 on
    # Windows as on Linux (``_json_bytes``); an open export names no other input file (``_open_export_dict``)
    shown = _open_export_dict if open_only else (lambda d: d)
    for fname, r in names:
        p = out / fname
        p.write_bytes(_json_bytes(shown(r.to_dict(include_text=include_text))))
        written.append(p)
    index = {"open_only": open_only, "records": [shown(r.metadata()) for r in chosen]}
    (out / INDEX_NAME).write_bytes(_json_bytes(index))
    written.append(out / INDEX_NAME)
    marker = {"schema": EXPORT_MARKER_SCHEMA, "mode": info["mode"], "open_only": bool(open_only),
              "writer": "studio.trilingual.versions.registry.write_records",
              "note": _export_note(open_only),
              "files": [{"name": p.name, "sha256": _sha256_file(p)} for p in written],
              "removed_stale": removed, "left_in_place": []}
    mp = out / EXPORT_MARKER
    mp.write_bytes(_json_bytes(marker))
    written.append(mp)
    return written


#: Prefix of the notes ``sefaria.load_report`` adds to the first record of a folder for each other JSON file it
#: skipped ("skipped: <relative path> (<reason>)").  Such a file may be one the licence manifest leaves out
#: (NonCommercial, ...) or a local-only file, so an open export never names it.
_SKIPPED_NOTE_PREFIX = "skipped: "


def open_export_notes(notes: Iterable[Any]) -> List[str]:
    """``notes`` of a record as an open export shows them: a note naming another file of the input folder that
    the loader skipped (``skipped: <path> (<reason>)``) is replaced by one count-only note.  The other notes are
    kept as they are."""
    kept: List[str] = []
    skipped = 0
    for n in notes or ():
        if isinstance(n, str) and n.startswith(_SKIPPED_NOTE_PREFIX):
            skipped += 1
        else:
            kept.append(n)
    if skipped:
        kept.append("%d other JSON file(s) of the input folder were skipped (not a version file, or unreadable); an "
                    "open export does not name them" % skipped)
    return kept


def _open_export_dict(d: Dict[str, Any]) -> Dict[str, Any]:
    """A record's ``to_dict()`` / ``metadata()`` as an open export writes it (``open_export_notes``)."""
    if d.get("notes"):
        d = dict(d)
        d["notes"] = open_export_notes(d["notes"])
    return d


def _export_note(open_only: bool) -> str:
    return ("open export: no local-only record, text or count" if open_only else
            "LOCAL-ONLY export: holds restricted material; never publish this directory")


def export_index(out_dir: Union[str, Path]) -> Optional[List[Tuple[str, Dict[str, Any]]]]:
    """``[(file name, record metadata)]`` of the records an export in ``out_dir`` holds, read from its index
    (``versions-index.json``; file names as ``write_records`` gave them), or None when the directory holds no
    export (no export marker).  Raises ``ExportIsolationError`` when the marker or the index cannot be read, the
    index lists something that is not a record, or a record file the index names is not listed in the marker (the
    export cannot be vouched for then)."""
    out = Path(out_dir)
    if not out.is_dir():
        return None
    marker = read_export_marker(out)
    if marker is None:
        return None
    listed = {e.get("name") for e in marker.get("files") or [] if isinstance(e, dict)}
    why = _not_a_regular_file(out / INDEX_NAME)
    if why is not None:
        raise ExportIsolationError("the index %s of the export in %s is %s, not a file; the records it holds are "
                                   "unknown -- use a fresh output directory" % (INDEX_NAME, out, why), [INDEX_NAME])
    try:
        index = json.loads((out / INDEX_NAME).read_bytes().decode("utf-8-sig"))
    except (OSError, ValueError) as exc:
        raise ExportIsolationError("the index %s of the export in %s cannot be read (%s); the records it holds are "
                                   "unknown -- use a fresh output directory" % (INDEX_NAME, out, type(exc).__name__),
                                   [INDEX_NAME])
    metas = index.get("records") if isinstance(index, dict) else None
    if not isinstance(metas, list) or not all(isinstance(m, dict) and isinstance(m.get("id"), str) for m in metas):
        raise ExportIsolationError("the index %s of the export in %s does not list records (id per record); use a "
                                   "fresh output directory" % (INDEX_NAME, out), [INDEX_NAME])
    names = _listed_export_names([m["id"] for m in metas], listed)
    unlisted = [n for n in names if n not in listed]
    if unlisted or INDEX_NAME not in listed:
        raise ExportIsolationError("the export in %s does not match its marker (%s not listed); use a fresh output "
                                   "directory" % (out, ", ".join(unlisted or [INDEX_NAME])), unlisted or [INDEX_NAME])
    return list(zip(names, metas))


def export_file_names(records: Iterable[VersionRecord], open_only: bool = True) -> List[str]:
    """The names of every file ``write_records(records, ..., open_only)`` writes: one per record (open records only
    with ``open_only``), the index and the export marker.  For a caller that logs them before the export begins."""
    recs = list(records)
    chosen = filter_open(recs) if open_only else recs
    return _export_names([r.id for r in chosen]) + [INDEX_NAME, EXPORT_MARKER]


def export_index_entries(out_dir: Union[str, Path]) -> Optional[List[Dict[str, Any]]]:
    """The record metadata the index of the export in ``out_dir`` lists, read WITHOUT the check against the export
    marker that ``export_index`` makes (None when the index is not a regular file, cannot be read or does not list
    records by id).  Only to learn which records an export held when an export stopped between writing its index and
    its marker (``cli``): never to vouch for them."""
    p = Path(out_dir) / INDEX_NAME
    if _not_a_regular_file(p) is not None or not os.path.lexists(p):
        return None
    try:
        index = json.loads(p.read_bytes().decode("utf-8-sig"))
    except (OSError, ValueError):
        return None
    metas = index.get("records") if isinstance(index, dict) else None
    if not isinstance(metas, list) or not all(isinstance(m, dict) and isinstance(m.get("id"), str) for m in metas):
        return None
    return [dict(m) for m in metas]


def export_notes_to_rewrite(entries: Iterable[Tuple[str, Mapping[str, Any]]]) -> List[str]:
    """The ids of the records of an open export (``export_index`` entries) whose notes name a file of the input
    folder that the loader skipped (``skipped: <path> (<reason>)``: an export written before open exports
    stopped naming them, ``open_export_notes``).  Such an export is rewritten (``versions import``) or its notes
    are (``withdraw_records``) before an open run vouches for it."""
    return [str(meta.get("id")) for _name, meta in entries
            if any(isinstance(n, str) and n.startswith(_SKIPPED_NOTE_PREFIX) for n in meta.get("notes") or ())]


def withdraw_records(out_dir: Union[str, Path], ids: Iterable[str], open_only: bool = True, *,
                     resume: bool = False, dry_run: bool = False) -> Dict[str, Any]:
    """Take the records ``ids`` out of the export in ``out_dir`` (``write_records``): remove their files and rewrite
    the index and the export marker without them.  For a caller that must not keep a record it no longer holds
    open (an owner opt-in withdrawn, a record now local_only or no longer loaded) but does not rewrite the export.
    The new marker does not name the records taken out (``removed_stale`` stays empty): in an open export they are
    records this run does not hold open, which open output neither names nor counts.  In an open export the
    notes naming skipped input files (``export_notes_to_rewrite``) are rewritten too (``open_export_notes``), in
    the index and in the record files, even when no record is taken out.

    Every file concerned -- the records taken out, every record kept and the index -- must be a regular file
    unchanged since the marker recorded it (``report.digest_matches``: the recorded bytes, or the same text with
    LF line ends spelt CR LF); otherwise ``ExportIsolationError`` and nothing is removed or written.  A record kept
    is rewritten with LF bytes whenever it holds CR LF: a converted copy (its bytes are then the recorded ones
    again) and a genuine legacy export whose marker recorded the CR LF bytes alike (the canonical LF bytes, as
    ``write_records`` writes them); and from its parsed JSON when its notes must be rewritten.  The new marker
    records the sha256 of the bytes each file now holds, so every survivor, the index and the marker are LF.  The
    export's mode must be ``open_only``'s.  Returns ``{"removed": [file names], "written": [paths of
    the record files rewritten, the index and the marker]}`` (both empty when there is nothing to do).

    ``resume`` (the caller's run journal says an earlier take-out of this export -- this function -- stopped
    before it finished, and the run marker registered what it left): the order above (unlink the records taken
    out, rewrite the records kept, the index, the export marker last) makes what it left checkable, so the
    take-out is completed instead of refused: a record file taken out that is already gone counts as removed;
    a listed file that is gone and that the index no longer names (the earlier take-out had rewritten the index)
    is dropped from the listing; a record kept that the earlier take-out had rewritten with LF bytes is accepted
    when spelling each of its LF line ends CR LF gives exactly the bytes the export marker recorded (anything else,
    a half-written file included, is still refused); and an index the export marker does not record is accepted
    only when it parses and names nothing the marker does not list (``export_index``) -- the earlier take-out's
    own index, records taken out left out.  The export marker is then rewritten even when nothing is left to take
    out.  ``dry_run``: check only (the same ``ExportIsolationError``), write and remove nothing; returns
    ``{"removed": [the file names it would remove], "written": []}``."""
    import hashlib
    out = Path(out_dir)
    want = set(ids)
    entries = export_index(out)
    if entries is None:
        return {"removed": [], "written": []}
    marker = read_export_marker(out) or {}
    mode = EXPORT_MODE_OPEN if open_only else EXPORT_MODE_LOCAL
    if marker.get("mode") != mode:
        raise ExportIsolationError("%s holds a %s export; refusing to change it in a %s run"
                                   % (out, marker.get("mode"), mode), [EXPORT_MARKER])
    listed = {e["name"]: str(e.get("sha256") or "") for e in marker.get("files") or []
              if isinstance(e, dict) and isinstance(e.get("name"), str)}
    drop = [name for name, meta in entries if meta["id"] in want]
    keep = [(name, meta) for name, meta in entries if name not in drop]
    notes = set(export_notes_to_rewrite(keep)) if open_only else set()
    named = set(drop) | {n for n, _m in keep} | {INDEX_NAME, EXPORT_MARKER}
    # resume: what the earlier take-out left -- files gone that the index no longer names, records kept it had
    # rewritten with LF bytes, its own index
    gone = sorted(n for n in listed if n not in named and not os.path.lexists(out / n)) if resume else []
    relf: Set[str] = set()

    def _relf(p: Path, sha: str) -> bool:
        """``p`` holds the LF spelling of the CR LF bytes recorded as ``sha`` (``resume`` only)."""
        try:
            data = p.read_bytes()
        except OSError:
            return False
        return b"\r" not in data and hashlib.sha256(data.replace(b"\n", b"\r\n")).hexdigest() == sha
    unsafe = []
    for name in drop + [n for n, _m in keep] + [INDEX_NAME]:
        p = out / name
        why = _not_a_regular_file(p)
        if resume and name in drop and why is None and not os.path.lexists(p):
            continue                         # the earlier take-out removed it
        if why is not None or not os.path.lexists(p):
            unsafe.append("%s (%s)" % (name, why or "missing"))
        elif not listed.get(name):
            unsafe.append("%s (changed since the export marker recorded it)" % name)
        elif not _digest_matches(p, listed[name]):
            if resume and name == INDEX_NAME:
                relf.add(name)               # parsed and checked against the listing by ``export_index``
            elif resume and _relf(p, listed[name]):
                relf.add(name)
            else:
                unsafe.append("%s (changed since the export marker recorded it)" % name)
    pending = resume and bool(gone or relf or any(not os.path.lexists(out / n) for n in drop))
    if not drop and not notes and not pending and not unsafe:
        return {"removed": [], "written": []}
    # the bytes each record kept will hold: as recorded (CR LF spelling undone), or rewritten notes
    new_bytes: Dict[str, bytes] = {}
    for name, meta in keep:
        if any(u.startswith(name + " ") for u in unsafe):
            continue
        data = (out / name).read_bytes()
        if name in relf and meta["id"] not in notes:
            new_bytes[name] = data           # already rewritten with LF bytes by the earlier take-out
            continue
        if meta["id"] in notes:
            try:
                new_bytes[name] = _json_bytes(_open_export_dict(json.loads(data.decode("utf-8-sig"))))
            except ValueError as exc:
                unsafe.append("%s (cannot be read: %s)" % (name, type(exc).__name__))
        elif hashlib.sha256(data).hexdigest() != listed[name]:
            lf = data.replace(b"\r\n", b"\n")
            if hashlib.sha256(lf).hexdigest() != listed[name]:
                unsafe.append("%s (its LF bytes differ from the ones the export marker recorded)" % name)
            else:
                new_bytes[name] = lf
        elif b"\r" in data:
            # a genuine legacy CR LF export (written in text mode on Windows: the marker recorded the CR LF
            # bytes): rewritten with the canonical LF bytes, which the new marker records
            lf = data.replace(b"\r\n", b"\n")
            if b"\r" in lf:
                try:
                    lf = _json_bytes(json.loads(data.decode("utf-8-sig")))
                except ValueError as exc:
                    unsafe.append("%s (cannot be read: %s)" % (name, type(exc).__name__))
                    continue
            new_bytes[name] = lf
    if unsafe:
        raise ExportIsolationError("cannot %s the export in %s safely: %s -- use a fresh output directory (nothing "
                                   "was removed or written)"
                                   % ("take %d record(s) out of" % len(drop) if drop else
                                      "rewrite the notes of" if notes else "complete the earlier take-out of records "
                                      "from", out, "; ".join(unsafe)), [u.split(" ", 1)[0] for u in unsafe])
    if dry_run:
        return {"removed": [n for n in drop if os.path.lexists(out / n)], "written": []}
    index = json.loads((out / INDEX_NAME).read_bytes().decode("utf-8-sig"))
    for name in drop:
        if resume and not os.path.lexists(out / name):
            continue
        try:
            (out / name).unlink()
        except OSError as exc:
            raise ExportIsolationError("record file %s could not be removed (%s); use a fresh output directory"
                                       % (name, type(exc).__name__), [name])
    written: List[Path] = []
    for name, data in sorted(new_bytes.items()):
        (out / name).write_bytes(data)
        written.append(out / name)
    shown = _open_export_dict if open_only else (lambda d: d)
    index["records"] = [shown(meta) for _name, meta in keep]
    ip = out / INDEX_NAME
    ip.write_bytes(_json_bytes(index))
    files = [{"name": name, "sha256": _sha256_file(out / name)} for name, _meta in keep]
    files.append({"name": INDEX_NAME, "sha256": _sha256_file(ip)})
    new_marker = {"schema": EXPORT_MARKER_SCHEMA, "mode": mode, "open_only": bool(open_only),
                  "writer": "studio.trilingual.versions.registry.withdraw_records",
                  "note": _export_note(open_only) + ("; records the last run did not hold %s were taken out "
                                                     "(not named)" % ("open" if open_only else "at all")
                                                     if drop else "") + ("; notes naming skipped input files "
                                                                         "rewritten" if notes else ""),
                  "files": files, "removed_stale": [], "left_in_place": []}
    mp = out / EXPORT_MARKER
    mp.write_bytes(_json_bytes(new_marker))
    return {"removed": list(drop), "written": written + [ip, mp]}


# ---------------------------------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------------------------------

def detect_kind(path: Union[str, Path]) -> str:
    p = Path(path)
    if p.is_file():
        low = p.name.lower()
        if low.endswith(".zip"):
            return KIND_SWORD
        if low.endswith((".tsv", ".txt")):
            return KIND_TSV
        if low.endswith(".json"):
            return KIND_SEFARIA
        if low.endswith(".tf"):
            return KIND_TEXTFABRIC
        raise ValueError("cannot tell what kind of version file %s is" % p)
    if p.is_dir():
        if (p / "mods.d").is_dir():
            return KIND_SWORD
        names = [q.name.lower() for q in p.iterdir()]
        if "otype.tf" in names or any(n.endswith(".tf") for n in names):
            return KIND_TEXTFABRIC
        if any(n.endswith(".json") for n in names):
            return KIND_SEFARIA
        # Sefaria exports keep their version files in nested folders (none at the root).
        for _dirpath, _dirs, files in os.walk(p):
            if any(f.lower().endswith(".json") for f in files):
                return KIND_SEFARIA
        raise ValueError("cannot tell what kind of version directory %s is" % p)
    raise FileNotFoundError(str(p))


def load_versions(path: Union[str, Path], kind: Optional[str] = None, **kw: Any) -> List[VersionRecord]:
    """Load every record a source holds (a Sefaria directory gives one record per file)."""
    k = kind or detect_kind(path)
    if k == KIND_SWORD:
        from .sword import load_record
        return [load_record(path, **kw)]
    if k == KIND_SEFARIA:
        from .sefaria import load_path
        return load_path(path, **kw)
    if k == KIND_TEXTFABRIC:
        from .textfabric import load_record as tf_load
        return [tf_load(path, **kw)]
    if k == KIND_TSV:
        from .tsv import load_record as tsv_load
        return [tsv_load(path, **kw)]
    raise ValueError("unknown version kind %r" % k)


def load_version(path: Union[str, Path], kind: Optional[str] = None, **kw: Any) -> VersionRecord:
    """Load a source that holds exactly one record (raises ValueError otherwise)."""
    recs = load_versions(path, kind=kind, **kw)
    if len(recs) != 1:
        raise ValueError("%s holds %d records; use load_versions" % (path, len(recs)))
    return recs[0]
