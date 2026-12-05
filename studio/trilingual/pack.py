"""Read-only loader and decoder of the Saints Concordance pack (schema ``saints-concordance-pack/v3``).

Files read (default folder ``<repo>/Saints-Concordance-Pack``; the ``pack_dir`` argument or the
environment variable ``CTS_TRILINGUAL_PACK_DIR`` override it)::

    saints-concordance-{heb,grc,lat}.json.gz       lemmas, roots, books and lemma_postings
    saints-concordance-{heb,grc,lat}-lex.json.gz   the same lemmas / roots / books without postings
    manifest.json                                  measured counts, licences, attribution

Pack layout (as read by ``saints-concordance-decoder.js``, the reference implementation):

* ``lemmas``: ``[id, lang, lemma, key, rootId, pos, gloss, formula, content(0/1), verseCount, translit]``;
* ``roots``: ``[id, lang, label, homograph, gloss, source, translit]``;
* ``books``: ``[order, slug, usfm, title]``;
* ``lemma_postings[str(id)]``: base64 of unsigned LEB128 varints (7 bits per byte, low group first,
  high bit = "more bytes follow"); each varint is the difference from the previous anchor id and the
  first is the difference from 0, so the decoded list is the running sum.

``decode_varints`` is a line-by-line port of ``decodeVarints`` in the JS decoder (it accumulates with
multiplication by powers of two in JS; Python's integers make ``<<`` equivalent and overflow-free).
Measured on the committed pack (4 Dec 2026, commit 8cba0d5): decoding every posting list gives exactly
the manifest's ``lemma_verse_pairs`` (heb 208,028; grc 353,687; lat 311,390), every list is strictly
increasing, every anchor has subverse 0, and every lemma's ``verseCount`` equals its decoded length.

Anchors are Saints.Bible verses (``book*10000000 + chapter*10000 + verse*10``).  The pack indexes
content words only, and files every word of a source verse under the FIRST Saints verse of a
one-to-several mapping (``studio.lexica.versification``): a Saints verse that is only a secondary
target of a shared source verse may lack lemmas its text really has.  Source verses without a Saints
counterpart (extra-site verses) are not in the packs at all.

An absent pack (or an absent language file) is not an error: the loader reports ``missing_data``.

Licence gate (``open_only=True`` by default, like every reader of this layer).  Each language stream (its main
or lex file) gets ``LanguagePack.distribution`` / ``rights`` from the same classification as a witness
(``exports.licence_verdict`` / ``path_is_local_only``) over every licence label of the file's metadata (the
payload without its data keys) and of ``manifest.json``, wherever and however it is keyed (``metadata_labels``:
``licence`` / ``license`` / ``licences`` / ``rights`` / ``spdx`` ... in any case and at any depth, maps keyed by
file name -- './' and case variants included -- applying to that file only, attribution entries, licence
objects).  A label under a primary licence key is judged in full: an explicit restriction (NC / ND / closed /
negated / conditioned) or a label naming no open licence makes the stream local-only.  A label under any other
rights key (``licence_notes``, ``copyright``, ``terms``, a non-label field of a licence object, a bare string
attribution) only ever restricts: an explicit restriction makes the stream local-only, anything else adds
nothing.  Every other string of the metadata (``notes``, ``changes``, ``description``, an attribution's
``source``; not the data keys or long space-free data strings) is free text: it closes the stream when it states
an explicit restriction (``exports.explicit_restriction``).  A key naming a stream scopes its labels to that
stream: a file name with or without '.json' / '.gz' ('saints-concordance-grc.json' and '...grc.json.gz' are the
same stream) or the stream's language code or name ('grc', 'Greek').  ``manifest.json`` in another case
('MANIFEST.json' on a case-sensitive file system) is read too.  The most restrictive label wins, and a stream
with no primary label at all is local-only.  The pack
folder, the file and ``manifest.json`` are checked as supplied AND resolved (a symlink or Windows junction into
``05_Tier5_*`` / ``Quarantined`` / ``.local-nc-only``).  A present ``manifest.json`` that cannot be read, gives
a key twice in one object or has an invalid shape makes every stream local-only (``pack_manifest_unreadable``);
a file whose own metadata does so is local-only (``pack_metadata_invalid``).  In open mode a local-only
stream is left out BEFORE anything is derived from it: ``status`` / ``postings_status`` ``missing_data``,
reason ``local_only_pack_excluded``, no lemma, root, posting, licence label or attribution in memory, so no
lemma, bridge link, lexical finding, filing or count can come from it; ``rights`` keeps the reason codes.
With ``open_only=False`` the stream is loaded and labelled ``local_only`` (for local reports only).
``ConcordancePack.rights()`` is recorded in the bridge / lemmatizer cache fingerprints, so a cache trained on a
local-only stream is never reused by an open run (it is rebuilt without the stream); ``gated()`` gives the
open view of a pack loaded in local mode.  The command line refuses an open run over a pack with a local-only
stream (``cli.Run.pack``).

``ConcordancePack.info()`` / ``LanguagePack.info()`` describe the pack for reports with portable provenance only:
file NAMES, the folder as ``exports.portable_location`` gives it (``Saints-Concordance-Pack`` inside the
repository, ``<external>`` elsewhere) and the manifest's line-ending independent sha256 (``snapshot``); never an
absolute path.
"""

from __future__ import annotations

import base64
import binascii
import gzip
import json
import os
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import Any, Dict, FrozenSet, Iterable, List, Mapping, Optional, Sequence, Tuple, Union

from .. import catalog
from .refs import (
    LANGS,
    PACK_CODES,
    PRESENT,
    STATUS_MISSING_DATA,
    cross_check_pack_books,
    decode_anchor,
    encode_anchor,
    norm_lang,
)

ENV_PACK_DIR = "CTS_TRILINGUAL_PACK_DIR"
PACK_DIRNAME = "Saints-Concordance-Pack"
SCHEMA = "saints-concordance-pack/v3"
LEX_SCHEMA = SCHEMA + ".lex"

#: Reason of a language stream left out of an open-mode pack (``LanguagePack.status`` / ``postings_reason``).
PACK_EXCLUDED = "local_only_pack_excluded"
#: Rights reason codes of a local-only stream (``LanguagePack.rights['reasons']``).
PACK_RIGHTS_PATH = "pack_path_quarantined"          # the pack folder, the file or manifest.json, supplied or resolved
PACK_RIGHTS_LICENCE = "pack_licence_restricted"     # NC / ND / closed / negated label (file, manifest, attribution)
PACK_RIGHTS_UNKNOWN = "pack_licence_unknown"        # no licence label, or one that names no open licence
PACK_RIGHTS_MANIFEST = "pack_manifest_unreadable"   # manifest.json present but unreadable / invalid shape
PACK_RIGHTS_METADATA = "pack_metadata_invalid"      # the file's own metadata ill-shaped (duplicate keys, attribution)
PACK_RIGHTS_REASONS = (PACK_RIGHTS_PATH, PACK_RIGHTS_LICENCE, PACK_RIGHTS_UNKNOWN, PACK_RIGHTS_MANIFEST,
                       PACK_RIGHTS_METADATA)

#: Payload keys holding pack data (never searched for licence labels; everything else is metadata).
_DATA_KEYS = frozenset({"lemmas", "roots", "books", "lemma_postings"})
#: A key whose value states rights: every string below it is a licence label (any case, either spelling).
_RIGHTS_KEY_RE = re.compile(r"licen[cs]|rights|copyright|spdx|terms|usage|permission|restrict", re.I)
#: Rights keys whose value IS the licence (judged in full: a restricted or unknown label makes the stream
#: local-only); any other rights key ('licence_notes', 'copyright', 'terms' ...) is judged restriction only.
_PRIMARY_RIGHTS_KEYS = frozenset({"licence", "license", "licences", "licenses", "licence_label", "license_label",
                                  "licence_name", "license_name", "licence_id", "license_id", "spdx", "rights",
                                  "file_licence", "file_license", "default_licence", "default_license"})
#: Inside a primary rights value that is an object: the fields naming the licence (others: restriction only).
_LABEL_FIELDS = frozenset({"id", "name", "spdx", "label", "licence", "license", "title", "code"})
#: Attribution keys: object entries are searched like the rest; a bare string entry is judged restriction only.
_ATTRIBUTION_KEY_RE = re.compile(r"attribut|credit", re.I)
#: A key naming a file (its labels apply to that file only): matched by normalised base name.
_FILE_KEY_RE = re.compile(r"\.(?:gz|json|js|csv|tsv|txt|xml|zip|md)\s*$", re.I)


def default_pack_dir() -> Path:
    """``$CTS_TRILINGUAL_PACK_DIR`` when set, else ``<repo>/Saints-Concordance-Pack`` (read at call time)."""
    env = os.environ.get(ENV_PACK_DIR)
    return Path(env) if env else Path(catalog.STUDIO_ROOT) / PACK_DIRNAME


def pack_file(lang: str, lex: bool = False) -> str:
    return "saints-concordance-%s%s.json.gz" % (PACK_CODES[norm_lang(lang)], "-lex" if lex else "")


def decode_varints(b64: Optional[str]) -> List[int]:
    """Decode one ``lemma_postings`` value into its sorted anchor ids (port of ``decodeVarints``).

    An empty / missing value gives ``[]``.  A truncated final varint (high bit set on the last byte) is
    dropped, exactly as the JS loop leaves an unfinished accumulator unused.
    """
    if not b64:
        return []
    # atob() is "forgiving": it ignores ASCII whitespace and accepts missing '=' padding.
    s = re.sub(r"[\t\n\f\r ]", "", str(b64))
    if len(s) % 4:
        s += "=" * (-len(s) % 4)
    try:
        raw = base64.b64decode(s, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("posting list is not valid base64: %s" % exc) from None
    out: List[int] = []
    acc = shift = prev = 0
    for b in raw:
        acc += (b & 0x7F) << shift
        if b & 0x80:
            shift += 7
        else:
            prev += acc
            out.append(prev)
            acc = shift = 0
    return out


def encode_varints(anchors: Iterable[int]) -> str:
    """Inverse of ``decode_varints`` for sorted, non-negative anchors (used by tests / fixtures)."""
    out = bytearray()
    prev = 0
    for a in anchors:
        a = int(a)
        delta = a - prev
        if delta < 0:
            raise ValueError("anchors must be sorted ascending")
        prev = a
        while True:
            byte = delta & 0x7F
            delta >>= 7
            if delta:
                out.append(byte | 0x80)
            else:
                out.append(byte)
                break
    return base64.b64encode(bytes(out)).decode("ascii")


@dataclass(frozen=True)
class Lemma:
    id: int
    lang: str            # pack code: 'heb' / 'grc' / 'lat'
    lemma: str
    key: str             # Strong's-style key ('H7225', 'G0746') or 'lat:<lemma>'
    root_id: int
    pos: str
    gloss: str
    formula: str
    content: bool
    verse_count: int
    translit: str

    @classmethod
    def from_row(cls, row: Sequence[Any]) -> "Lemma":
        return cls(int(row[0]), str(row[1]), str(row[2]), str(row[3] or ""), int(row[4] or 0), str(row[5] or ""),
                   str(row[6] or ""), str(row[7] or ""), bool(row[8]) if len(row) > 8 else True,
                   int(row[9] or 0) if len(row) > 9 else 0, str(row[10] or "") if len(row) > 10 else "")

    def to_dict(self) -> Dict[str, Any]:
        return {"id": self.id, "lang": self.lang, "lemma": self.lemma, "key": self.key, "root_id": self.root_id,
                "pos": self.pos, "gloss": self.gloss, "formula": self.formula, "content": self.content,
                "verse_count": self.verse_count, "translit": self.translit}


@dataclass(frozen=True)
class Root:
    id: int
    lang: str
    label: str
    homograph: Any
    gloss: str
    source: str
    translit: str

    @classmethod
    def from_row(cls, row: Sequence[Any]) -> "Root":
        return cls(int(row[0]), str(row[1]), str(row[2]), row[3] if len(row) > 3 else None,
                   str(row[4] or "") if len(row) > 4 else "", str(row[5] or "") if len(row) > 5 else "",
                   str(row[6] or "") if len(row) > 6 else "")


def _json_pairs_hook(duplicates: List[str]):
    """``object_pairs_hook`` recording keys that occur twice in one object (compared after NFC + casefold):
    ``json`` would keep only the last, so a restriction could be silently overwritten."""
    def hook(pairs: List[Tuple[Any, Any]]) -> Dict[Any, Any]:
        out: Dict[Any, Any] = {}
        seen: set = set()
        for k, v in pairs:
            f = unicodedata.normalize("NFC", k).casefold() if isinstance(k, str) else k
            if f in seen:
                duplicates.append(str(k))
            seen.add(f)
            out[k] = v
        return out
    return hook


def _read_gz_json(path: Path, duplicates: Optional[List[str]] = None) -> Any:
    with gzip.open(path, "rt", encoding="utf-8") as fh:
        if duplicates is None:
            return json.load(fh)
        return json.load(fh, object_pairs_hook=_json_pairs_hook(duplicates))


def file_key(name: Any) -> str:
    """A file name as manifest keys are compared: NFC, '\\' -> '/', leading './' and folders dropped, casefolded,
    and the '.gz' / '.json' endings dropped ('saints-concordance-grc.json.gz', '...grc.json' and '...grc' are one
    stream: a label keyed by any of them applies to it)."""
    s = unicodedata.normalize("NFC", str(name)).strip().replace("\\", "/")
    s = s.rsplit("/", 1)[-1].casefold().strip()
    while True:
        t = re.sub(r"\.(?:gz|json)$", "", s)
        if t == s:
            return s
        s = t


def _scope_key(key: str) -> Optional[str]:
    """The file a metadata key scopes its labels to (``file_key``), or None: a key naming a file
    (``_FILE_KEY_RE``), a stream's file name without its ending ('saints-concordance-grc'), or a language code or
    name of a stream ('grc', 'greek', 'heb', 'lat' ...: that stream's main file)."""
    ks = str(key)
    if _FILE_KEY_RE.search(ks):
        return file_key(ks)
    k = file_key(ks)
    if k.startswith("saints-concordance-"):
        return k
    try:
        return file_key(pack_file(norm_lang(k)))
    except (ValueError, KeyError):
        return None


def metadata_labels(obj: Any, source: str) -> List[Dict[str, Any]]:
    """Every licence label in pack metadata (a payload without its data keys, or ``manifest.json``), wherever and
    however it is keyed: ``[{"source", "licence", "scope", "kind", "top"}]``.

    * ``kind`` ``'primary'``: a string under a primary rights key (``licence`` / ``license`` / ``licences`` /
      ``rights`` / ``spdx`` ..., any case, any depth; in an object value only its label fields), judged in full;
    * ``kind`` ``'restriction'``: a string under any other rights key (``licence_notes``, ``copyright``, ``terms``,
      a non-label field of a licence object) or a bare string attribution entry, judged restriction only;
    * ``kind`` ``'text'``: any other string of the metadata ('notes', 'changes', 'description', an attribution's
      'source' ...): free text, which closes the stream only when it states an explicit restriction
      (``exports.explicit_restriction``: 'non-commercial use only', 'CC BY-NC 4.0', 'all rights reserved');
    * ``scope``: the normalised file name (``file_key``) when the label sits under a key naming a file or a stream
      (``licences`` / ``licenses`` / ``files`` maps keyed by file name with or without '.json' / '.gz', './' or
      case variants, or by a stream's language code or name: 'grc', 'greek'), else None (all files);
    * ``top``: the label is the object's own top-level licence field (``licence`` / ``license``, any case).
    URLs and empty strings are not labels; numbers / booleans / null carry no label."""
    out: List[Dict[str, Any]] = []

    def add(src: str, value: str, scope: Optional[str], kind: str, top: bool) -> None:
        v = value.strip()
        if v and not v.lower().startswith(("http://", "https://")):
            out.append({"source": src, "licence": v, "scope": scope, "kind": kind, "top": top})

    def under(v: Any, src: str, scope: Optional[str], kind: str, top: bool) -> None:
        if isinstance(v, str):
            add(src, v, scope, kind, top)
        elif isinstance(v, Mapping):
            for k, x in v.items():
                ks = str(k)
                named = _scope_key(ks)
                sc = named if named is not None else scope
                if named is not None:
                    sub_kind = kind
                elif kind == "primary" and ks.strip().casefold() not in _LABEL_FIELDS:
                    sub_kind = "restriction"
                else:
                    sub_kind = kind
                under(x, "%s[%s]" % (src, ks), sc, sub_kind, False)
        elif isinstance(v, (list, tuple)):
            for i, x in enumerate(v):
                under(x, "%s[%d]" % (src, i), scope, kind, False)

    def walk(v: Any, src: str, scope: Optional[str], depth: int) -> None:
        if isinstance(v, str):
            # free text under any other key ('notes', 'changes', 'description', an attribution's 'source'):
            # it closes the stream when it states an explicit restriction (``exports.explicit_restriction``),
            # never opens it.  A long string without any space is data (base64 postings), not a statement.
            if re.search(r"\s", v) or len(v) <= 64:
                add(src, v, scope, "text", False)
        elif isinstance(v, Mapping):
            for k, x in v.items():
                ks = str(k)
                kf = ks.strip().casefold()
                named = _scope_key(ks)
                sc = named if named is not None else scope
                sub = "%s %r" % (src, ks) if depth == 0 else "%s[%s]" % (src, ks)
                if kf in _DATA_KEYS or kf.endswith("postings"):
                    continue                                  # data, not metadata
                if _RIGHTS_KEY_RE.search(kf):
                    kind = "primary" if kf in _PRIMARY_RIGHTS_KEYS else "restriction"
                    under(x, sub, sc, kind, depth == 0 and kf in ("licence", "license"))
                elif _ATTRIBUTION_KEY_RE.search(kf):
                    entries = x if isinstance(x, (list, tuple)) else [x]
                    for i, e in enumerate(entries):
                        esrc = "%s[%d]" % (sub, i) if isinstance(x, (list, tuple)) else sub
                        if isinstance(e, str):
                            add(esrc, e, sc, "restriction", False)
                        else:
                            walk(e, esrc, sc, depth + 1)
                else:
                    walk(x, sub, sc, depth + 1)
        elif isinstance(v, (list, tuple)):
            for i, x in enumerate(v):
                walk(x, "%s[%d]" % (src, i), scope, depth + 1)

    walk(obj, source, None, 0)
    return out


def _metadata_shape_problem(meta: Mapping[str, Any], duplicates: Sequence[str], what: str) -> Optional[str]:
    """Why a payload's metadata / a manifest cannot be trusted as licence evidence, or None: a key given twice in
    one object; an attribution that is not a list of objects; a ``licences`` / ``licenses`` map that is not an
    object of labels (strings or label objects)."""
    if duplicates:
        return "%s gives the key %r more than once in one object (a label could be lost)" % (what, duplicates[0])
    for k, v in meta.items():
        kf = str(k).strip().casefold()
        if kf in ("licences", "licenses"):
            if not isinstance(v, Mapping):
                return "%s %r is a JSON %s, not an object" % (what, str(k), type(v).__name__)
            bad = [kk for kk, vv in v.items() if not isinstance(vv, (str, Mapping))]
            if bad:
                return "%s %r entry %r is not a licence label" % (what, str(k), bad[0])
        elif _ATTRIBUTION_KEY_RE.search(kf) and not (isinstance(v, list) and all(isinstance(e, Mapping) for e in v)):
            return "%s %r is not a list of objects" % (what, str(k))
    return None


def decide_stream_rights(labels: Sequence[Tuple[str, str]], *, own_label: Optional[str],
                         paths: Sequence[Any] = (), manifest_problem: Optional[str] = None,
                         restriction_only: Sequence[Tuple[str, str]] = (),
                         metadata_problem: Optional[str] = None) -> Dict[str, Any]:
    """The rights of one language stream (see the module docstring).  ``labels``: ``(source, licence)`` pairs
    judged in full (the file's own label first): a restricted or unknown one makes the stream local-only;
    ``restriction_only``: pairs that can only close it (a restricted verdict); ``own_label``: the label that can
    establish a licence (the file's own or the manifest's entry for the file; None: no evidence -> unknown).
    Returns ``{"distribution", "licence" (the most restrictive label, or 'unknown'), "labels" ([{source, licence,
    verdict[, restriction_only]}]), "reasons" (codes), "details" ([{code, detail}])}`` -- never an absolute path."""
    from .exports import (DISTRIBUTION_LOCAL, DISTRIBUTION_OPEN, LICENCE_OPEN, LICENCE_RESTRICTED,
                          licence_verdict, path_local_only_reason)
    seen = [{"source": src, "licence": lic, "verdict": licence_verdict(lic)[0]} for src, lic in labels]
    extra = [{"source": src, "licence": lic, "verdict": licence_verdict(lic)[0], "restriction_only": True}
             for src, lic in restriction_only]
    details: List[Dict[str, str]] = []

    def add(code: str, detail: str) -> None:
        if not any(d["code"] == code for d in details):
            details.append({"code": code, "detail": detail})
    for p in paths:
        if p is None:
            continue
        where = path_local_only_reason(p)
        if where is not None:
            add(PACK_RIGHTS_PATH, "the pack folder, file or manifest lies under a quarantine folder (%s)" % where)
    if manifest_problem:
        add(PACK_RIGHTS_MANIFEST, "manifest.json is present but cannot be used: %s" % manifest_problem)
    if metadata_problem:
        add(PACK_RIGHTS_METADATA, "the file's metadata cannot be used as licence evidence: %s" % metadata_problem)
    restricted = [x for x in seen + extra if x["verdict"] == LICENCE_RESTRICTED]
    unknown = [x for x in seen if x["verdict"] not in (LICENCE_OPEN, LICENCE_RESTRICTED)]
    if restricted:
        add(PACK_RIGHTS_LICENCE, "licence %r (%s) is not open" % (restricted[0]["licence"], restricted[0]["source"]))
    if not own_label:
        add(PACK_RIGHTS_UNKNOWN, "no licence label in the file or in manifest.json")
    elif unknown:
        add(PACK_RIGHTS_UNKNOWN, "licence %r (%s) names no open licence" % (unknown[0]["licence"], unknown[0]["source"]))
    win = (restricted or unknown or seen or [{"licence": "unknown"}])[0]["licence"]
    return {"distribution": DISTRIBUTION_LOCAL if details else DISTRIBUTION_OPEN, "licence": win,
            "labels": seen + extra, "reasons": [d["code"] for d in details], "details": details}


class LanguagePack:
    """The pack of one language.  ``status`` is ``present`` or ``missing_data`` (with ``reason``).

    ``postings_status`` says whether verse postings are available: a lex-only pack has lemma
    information but no postings (``missing_data`` / ``postings_file_absent``).

    ``distribution`` / ``rights``: the licence gate's decision for the stream (module docstring); with
    ``open_only`` a local-only stream is ``missing_data`` / ``local_only_pack_excluded`` and holds nothing.
    ``manifest_labels`` (``(source, licence)`` from ``manifest.json``) and ``manifest_problem`` come from the
    ``ConcordancePack``.
    """

    def __init__(self, lang: str, pack_dir: Path, open_only: bool = False, *,
                 manifest_labels: Sequence[Any] = (), manifest_attribution: Sequence[Tuple[str, str]] = (),
                 manifest_problem: Optional[str] = None, manifest_path: Optional[Path] = None) -> None:
        self.lang = norm_lang(lang)
        self.code = PACK_CODES[self.lang]
        self.pack_dir = Path(pack_dir)
        self.open_only = bool(open_only)
        self.status = STATUS_MISSING_DATA
        self.reason = "pack_file_absent"
        self.postings_status = STATUS_MISSING_DATA
        self.postings_reason = "pack_file_absent"
        self.path: Optional[Path] = None
        self.meta: Mapping[str, Any] = MappingProxyType({})
        self.books: Tuple[Tuple[Any, ...], ...] = ()
        self.lemmas: Mapping[int, Lemma] = MappingProxyType({})
        self.roots: Mapping[int, Root] = MappingProxyType({})
        self.by_key: Mapping[str, Lemma] = MappingProxyType({})
        self._postings: Mapping[str, str] = MappingProxyType({})
        self._decoded: Dict[int, Tuple[int, ...]] = {}
        self._inverted: Optional[Mapping[int, FrozenSet[int]]] = None
        #: The gate's decision (``decide_stream_rights``); None while no file of the stream exists.
        self.rights: Optional[Dict[str, Any]] = None
        #: True when ``open_only`` left this local-only stream out (nothing of it is held).
        self.excluded = False
        self._manifest_labels = tuple(manifest_labels)
        self._manifest_attribution = tuple(manifest_attribution)
        self._manifest_problem = manifest_problem
        self._manifest_path = manifest_path
        self._load()

    @property
    def distribution(self) -> Optional[str]:
        """``'open'`` / ``'local_only'`` of the stream (None when no file of it exists)."""
        return None if self.rights is None else self.rights["distribution"]

    # -- loading ------------------------------------------------------------------------------------
    def _load(self) -> None:
        main = self.pack_dir / pack_file(self.lang)
        lex = self.pack_dir / pack_file(self.lang, lex=True)
        payload = None
        duplicates: List[str] = []
        if main.is_file():
            payload = _read_gz_json(main, duplicates)
            if not isinstance(payload, dict) or payload.get("schema") != SCHEMA:
                raise ValueError("%s: unsupported pack schema %r" % (main.name, payload.get("schema")
                                                                     if isinstance(payload, dict) else None))
            self.path = main
            self.postings_status, self.postings_reason = PRESENT, "ok"
        elif lex.is_file():
            payload = _read_gz_json(lex, duplicates)
            if not isinstance(payload, dict) or payload.get("schema") not in (LEX_SCHEMA, SCHEMA):
                raise ValueError("%s: unsupported pack schema %r" % (lex.name, payload.get("schema")
                                                                    if isinstance(payload, dict) else None))
            self.path = lex
            self.postings_status, self.postings_reason = STATUS_MISSING_DATA, "postings_file_absent"
        if payload is None:
            return
        if payload.get("language") not in (None, self.code):
            raise ValueError("%s: language %r, expected %r" % (self.path.name, payload.get("language"), self.code))
        # -- licence gate: decided before anything of the payload is kept --------------------------------
        # Every label of the file's metadata (any key spelling / case / depth, attribution included) and every
        # label of manifest.json that applies to the stream's main or lex file (or to the whole pack).
        meta = {k: v for k, v in payload.items() if k not in _DATA_KEYS}
        found = metadata_labels(meta, self.path.name)
        names = {file_key(pack_file(self.lang)), file_key(pack_file(self.lang, lex=True))}
        mine: List[Dict[str, Any]] = []
        for x in self._manifest_labels:
            if isinstance(x, Mapping):
                if x.get("scope") is None or x.get("scope") in names:
                    mine.append(dict(x))
            elif isinstance(x, (tuple, list)) and len(x) == 2:        # (source, licence) from an older caller
                scope = next((n for n in names if str(x[0]).casefold().endswith("[%s]" % n)), None)
                mine.append({"source": str(x[0]), "licence": str(x[1]), "scope": scope, "kind": "primary",
                             "top": False})
        labels = [(x["source"], x["licence"]) for x in found + mine if x["kind"] == "primary"]
        from .exports import explicit_restriction
        restriction_only = [(x["source"], x["licence"]) for x in found + mine
                            if x["kind"] == "restriction" or (x["kind"] == "text" and explicit_restriction(x["licence"]))]
        labels.extend(self._manifest_attribution)          # (source, licence) pairs from older callers
        own_label = next((x["licence"] for x in found if x["kind"] == "primary" and x["top"]), None) or next(
            (x["licence"] for x in mine if x["kind"] == "primary" and x.get("scope") in names), None)
        meta_dups = [d for d in duplicates if str(d) in meta or _RIGHTS_KEY_RE.search(str(d))
                     or _ATTRIBUTION_KEY_RE.search(str(d))]
        self.rights = decide_stream_rights(labels, own_label=own_label,
                                           paths=(self.pack_dir, self.path, self._manifest_path),
                                           manifest_problem=self._manifest_problem,
                                           restriction_only=restriction_only,
                                           metadata_problem=_metadata_shape_problem(meta, meta_dups, self.path.name))
        if self.open_only and self.rights["distribution"] != "open":
            del payload
            self.excluded = True
            self.status, self.reason = STATUS_MISSING_DATA, PACK_EXCLUDED
            self.postings_status, self.postings_reason = STATUS_MISSING_DATA, PACK_EXCLUDED
            return
        self.status, self.reason = PRESENT, "ok"
        self.meta = MappingProxyType({k: payload.get(k) for k in ("schema", "language", "licence", "numbering",
                                                                  "changes", "attribution") if k in payload})
        self.books = tuple(tuple(b) for b in payload.get("books") or [])
        lemmas = {}
        by_key = {}
        for row in payload.get("lemmas") or []:
            lem = Lemma.from_row(row)
            lemmas[lem.id] = lem
            if lem.key:
                by_key[lem.key] = lem
        self.lemmas = MappingProxyType(lemmas)
        self.by_key = MappingProxyType(by_key)
        self.roots = MappingProxyType({r.id: r for r in (Root.from_row(x) for x in payload.get("roots") or [])})
        self._postings = MappingProxyType(dict(payload.get("lemma_postings") or {}))

    @property
    def present(self) -> bool:
        return self.status == PRESENT

    @property
    def licence(self) -> str:
        """The stream's licence label: the most restrictive label seen (file, manifest, attribution) when that is
        not the file's own; '' for a stream left out of an open-mode pack (its label is not shown)."""
        if self.excluded:
            return ""
        own = str(self.meta.get("licence") or "")
        if self.rights is not None and self.rights["distribution"] != "open" and self.rights.get("licence"):
            return str(self.rights["licence"])
        return own

    # -- lemma information --------------------------------------------------------------------------
    def lemma(self, id_or_key: Union[int, str]) -> Optional[Lemma]:
        """Lemma by numeric id or by key (Strong's 'G0746' / 'H7225' / 'lat:caput'), like ``c.lemma``."""
        if isinstance(id_or_key, int):
            return self.lemmas.get(id_or_key)
        s = str(id_or_key)
        if s.isdigit():
            return self.lemmas.get(int(s))
        return self.by_key.get(s)

    def root(self, root_id: int) -> Optional[Root]:
        return self.roots.get(int(root_id))

    # -- postings ------------------------------------------------------------------------------------
    def lemma_anchors(self, id_or_key: Union[int, str]) -> Tuple[int, ...]:
        """Sorted Saints anchor ids where the lemma occurs (``c.lemmaVerses``); () when unknown."""
        lem = self.lemma(id_or_key)
        if lem is None:
            return ()
        hit = self._decoded.get(lem.id)
        if hit is None:
            hit = tuple(decode_varints(self._postings.get(str(lem.id))))
            self._decoded[lem.id] = hit
        return hit

    def lemma_refs(self, id_or_key: Union[int, str]) -> List[Tuple[str, int, int]]:
        """(slug, chapter, verse) of every Saints verse of the lemma."""
        out = []
        for a in self.lemma_anchors(id_or_key):
            d = decode_anchor(a)
            out.append((self._slug(d.book_order), d.chapter, d.verse))
        return out

    def _slug(self, order: int) -> str:
        for b in self.books:
            if int(b[0]) == order:
                return str(b[1])
        from .refs import book
        return book(order).slug

    def inverted(self) -> Mapping[int, FrozenSet[int]]:
        """{anchor id: frozenset(lemma ids)} over every posting (built once, on first use)."""
        if self._inverted is None:
            inv: Dict[int, set] = {}
            for key in self._postings:
                lid = int(key)
                for a in self.lemma_anchors(lid):
                    inv.setdefault(a, set()).add(lid)
            self._inverted = MappingProxyType({a: frozenset(s) for a, s in inv.items()})
        return self._inverted

    def anchor_lemmas(self, anchor: int) -> FrozenSet[int]:
        return self.inverted().get(int(anchor), frozenset())

    def verse_lemmas(self, book_slug: str, chapter: int, verse: int) -> FrozenSet[int]:
        """Lemma ids filed under a Saints.Bible verse (content words only)."""
        return self.anchor_lemmas(encode_anchor(book_slug, chapter, verse))

    def info(self) -> Dict[str, Any]:
        """Portable description (file name only, no folder): status, postings, schema, licence, distribution and
        (for a local-only stream) the rights reason codes."""
        out = {"lang": self.lang, "code": self.code, "status": self.status, "reason": self.reason,
               "postings_status": self.postings_status, "postings_reason": self.postings_reason,
               "file": self.path.name if self.path is not None else None,
               "schema": self.meta.get("schema"), "licence": self.licence or None,
               "distribution": self.distribution}
        if self.rights is not None and self.rights["reasons"]:
            out["rights_reasons"] = list(self.rights["reasons"])
        return out

    def rights_summary(self) -> Optional[Dict[str, Any]]:
        """``{"distribution", "used"}`` of a stream whose file exists (None otherwise): what the bridge and the
        lemmatizer record in their cache fingerprints."""
        if self.rights is None:
            return None
        return {"distribution": self.rights["distribution"], "used": self.present}

    @classmethod
    def _excluded_copy(cls, lp: "LanguagePack") -> "LanguagePack":
        """An open-mode view of a stream loaded in local mode: the same file and rights, nothing of its content."""
        out = cls.__new__(cls)
        out.lang, out.code, out.pack_dir, out.open_only = lp.lang, lp.code, lp.pack_dir, True
        out.status, out.reason = STATUS_MISSING_DATA, PACK_EXCLUDED
        out.postings_status, out.postings_reason = STATUS_MISSING_DATA, PACK_EXCLUDED
        out.path = lp.path
        out.meta = MappingProxyType({})
        out.books = ()
        out.lemmas = MappingProxyType({})
        out.roots = MappingProxyType({})
        out.by_key = MappingProxyType({})
        out._postings = MappingProxyType({})
        out._decoded = {}
        out._inverted = None
        out.rights = lp.rights
        out.excluded = True
        out._manifest_labels, out._manifest_attribution = lp._manifest_labels, lp._manifest_attribution
        out._manifest_problem = lp._manifest_problem
        out._manifest_path = lp._manifest_path
        return out

    def measured(self) -> Dict[str, int]:
        """Counts measured by decoding this file (compare with the manifest's ``measured`` block)."""
        pairs = sum(len(self.lemma_anchors(int(k))) for k in self._postings)
        return {"lemmas": len(self.lemmas), "roots": len(self.roots), "lemma_verse_pairs": pairs,
                "posting_lists": len(self._postings), "anchors": len(self.inverted())}


class ConcordancePack:
    """The three language packs plus the manifest.  Absent files give ``missing_data``, not errors.

    >>> pack = ConcordancePack()                                  # doctest: +SKIP
    >>> pack.lang('greek').lemma('G4983').lemma                   # doctest: +SKIP
    'σῶμα'
    """

    def __init__(self, pack_dir: Optional[Any] = None, langs: Sequence[str] = LANGS, open_only: bool = True) -> None:
        self.pack_dir = Path(pack_dir) if pack_dir is not None else default_pack_dir()
        self.open_only = bool(open_only)
        self.manifest: Optional[Dict[str, Any]] = None
        #: Why a present manifest.json cannot be used (unreadable / invalid shape), else None: every stream is
        #: then local-only (``pack_manifest_unreadable``).
        self.manifest_problem: Optional[str] = None
        mpath = self.pack_dir / "manifest.json"
        #: Every licence label of manifest.json (``metadata_labels``), each scoped to a file name or the pack.
        self._manifest_found: List[Dict[str, Any]] = []
        if mpath.is_file() or (mpath.exists() and not mpath.is_dir()) or os.path.islink(mpath):
            dups: List[str] = []
            try:
                with open(mpath, "r", encoding="utf-8") as fh:
                    data = json.load(fh, object_pairs_hook=_json_pairs_hook(dups))
            except (OSError, ValueError, RecursionError) as exc:
                self.manifest_problem = "%s%s" % (type(exc).__name__, (": " + exc.strerror) if isinstance(
                    exc, OSError) and exc.strerror else (": " + str(exc)) if not isinstance(exc, OSError) else "")
            else:
                self.manifest_problem = _manifest_shape_problem(data) or (
                    _metadata_shape_problem(data, dups, "manifest.json") if isinstance(data, dict) else None)
                if isinstance(data, dict):
                    self.manifest = data
                    self._manifest_found = metadata_labels(data, "manifest.json")
        elif mpath.is_dir():
            self.manifest_problem = "manifest.json is a folder"
        self._read_manifest_variants(mpath)
        self._langs: Dict[str, LanguagePack] = {norm_lang(l): self._make(l) for l in langs}

    def _read_manifest_variants(self, mpath: Path) -> None:
        """Every other entry of the pack folder named ``manifest.json`` in another case ('MANIFEST.json',
        'Manifest.json' on a case-sensitive file system) is read too: its labels apply like manifest.json's,
        and one that cannot be read or is invalid makes every stream local-only (never ignored)."""
        try:
            names = sorted(os.listdir(self.pack_dir)) if self.pack_dir.is_dir() else []
        except OSError:
            names = []
        for n in names:
            if n.casefold() != "manifest.json" or n == "manifest.json":
                continue
            q = self.pack_dir / n
            try:
                if mpath.exists() and os.path.samefile(q, mpath):
                    continue                     # the same file (a case-insensitive file system)
            except OSError:
                pass
            dups: List[str] = []
            try:
                with open(q, "r", encoding="utf-8") as fh:
                    data = json.load(fh, object_pairs_hook=_json_pairs_hook(dups))
            except (OSError, ValueError, RecursionError) as exc:
                self.manifest_problem = self.manifest_problem or "%s cannot be read (%s)" % (n, type(exc).__name__)
                continue
            problem = _manifest_shape_problem(data) or (
                _metadata_shape_problem(data, dups, n) if isinstance(data, dict) else None)
            if problem is not None:
                self.manifest_problem = self.manifest_problem or "%s: %s" % (n, problem)
            elif isinstance(data, dict):
                self._manifest_found.extend(metadata_labels(data, n))

    def _make(self, lang: str) -> LanguagePack:
        key = norm_lang(lang)
        labels = list(self._manifest_found) if self.manifest_problem is None else []
        mpath = self.pack_dir / "manifest.json"
        return LanguagePack(key, self.pack_dir, self.open_only, manifest_labels=labels,
                            manifest_attribution=(), manifest_problem=self.manifest_problem,
                            manifest_path=mpath if (os.path.lexists(mpath) and self.manifest is not None) else None)

    def lang(self, lang: str) -> LanguagePack:
        key = norm_lang(lang)
        if key not in self._langs:
            self._langs[key] = self._make(key)
        return self._langs[key]

    def rights(self) -> Dict[str, Dict[str, Any]]:
        """``{lang: {"distribution", "used"}}`` of every loaded stream whose file exists (``used``: its content
        is held; False for a stream left out of an open-mode pack).  Recorded in the bridge / lemmatizer cache
        fingerprints."""
        out: Dict[str, Dict[str, Any]] = {}
        for l, p in sorted(self._langs.items()):
            r = p.rights_summary()
            if r is not None:
                out[l] = r
        return out

    def local_only_streams(self) -> List[Dict[str, Any]]:
        """The streams whose file exists and whose distribution is ``local_only``: ``{lang, file, licence,
        reasons, details, used}`` (``licence``: the most restrictive label; for messages and local reports)."""
        out: List[Dict[str, Any]] = []
        for l, p in sorted(self._langs.items()):
            if p.rights is not None and p.rights["distribution"] != "open":
                out.append({"lang": l, "file": p.path.name if p.path is not None else None,
                            "licence": p.rights.get("licence"), "reasons": list(p.rights["reasons"]),
                            "details": [dict(d) for d in p.rights["details"]], "used": p.present})
        return out

    @property
    def distribution(self) -> str:
        """``'local_only'`` when any stream this pack holds content of is local-only, else ``'open'``."""
        return "local_only" if any(x["used"] for x in self.local_only_streams()) else "open"

    def gated(self) -> "ConcordancePack":
        """The open-mode view of this pack without reloading: itself when it is already open-only, else a pack
        whose local-only streams are left out (``local_only_pack_excluded``) and whose open streams are shared."""
        if self.open_only:
            return self
        out = ConcordancePack.__new__(ConcordancePack)
        out.pack_dir, out.open_only = self.pack_dir, True
        out.manifest, out.manifest_problem = self.manifest, self.manifest_problem
        out._manifest_found = list(getattr(self, "_manifest_found", []))
        out._langs = {l: (p if p.rights is None or p.rights["distribution"] == "open" else LanguagePack._excluded_copy(p))
                      for l, p in self._langs.items()}
        return out

    def __getitem__(self, lang: str) -> LanguagePack:
        return self.lang(lang)

    @property
    def present_languages(self) -> List[str]:
        return [l for l, p in self._langs.items() if p.present]

    def status(self, lang: str) -> Tuple[str, str]:
        p = self.lang(lang)
        return p.status, p.reason

    def verse_lemmas(self, lang: str, book_slug: str, chapter: int, verse: int) -> FrozenSet[int]:
        return self.lang(lang).verse_lemmas(book_slug, chapter, verse)

    def info(self) -> Dict[str, Any]:
        """Portable provenance of the pack: folder label (``exports.portable_location``), manifest name and its
        text sha256 (CR LF -> LF; ``snapshot.text_digest_bytes``), and ``LanguagePack.info()`` per language."""
        from .exports import portable_location
        from .snapshot import text_digest_bytes
        mpath = self.pack_dir / "manifest.json"
        digest = None
        if self.manifest is not None:
            try:
                digest = text_digest_bytes(mpath.read_bytes())
            except OSError:
                digest = None
        out = {"pack_dir": portable_location(self.pack_dir),
               "manifest": "manifest.json" if self.manifest is not None else None,
               "manifest_sha256": digest, "schema": SCHEMA, "open_only": self.open_only,
               "languages": {l: p.info() for l, p in self._langs.items()}}
        if self.manifest_problem:
            out["manifest_problem"] = "manifest.json is present but cannot be used (every stream is local_only)"
        return out

    def verify_against_manifest(self) -> Dict[str, Dict[str, Any]]:
        """Per language: the manifest's measured counts, the decoded counts, and whether they agree.

        Compared: ``lemmas``, ``roots``, ``lemma_verse_pairs``.  Also reports the pack ``books`` list
        checked against the catalogue (``refs.cross_check_pack_books``).
        """
        out: Dict[str, Dict[str, Any]] = {}
        measured = (self.manifest or {}).get("measured", {})
        for lang, p in self._langs.items():
            if not p.present:
                out[lang] = {"status": p.status, "reason": p.reason}
                continue
            got = p.measured()
            want = measured.get(p.code, {})
            cmp = {k: {"manifest": want.get(k), "decoded": got[k], "match": want.get(k) == got[k]}
                   for k in ("lemmas", "roots", "lemma_verse_pairs") if p.postings_status == PRESENT or k != "lemma_verse_pairs"}
            out[lang] = {"status": p.status, "postings": p.postings_status, "counts": cmp,
                         "all_match": bool(want) and all(c["match"] for c in cmp.values()),
                         "books_problems": cross_check_pack_books(p.books)}
        return out


def _manifest_shape_problem(data: Any) -> Optional[str]:
    """Why a parsed manifest.json cannot be used as licence evidence, or None: the top level must be an object,
    ``licences`` / ``licenses`` (when present, any case) an object of file name -> label strings, ``attribution``
    (when present) a list of objects.  (``_metadata_shape_problem`` adds duplicate keys.)"""
    if not isinstance(data, dict):
        return "the top level is a JSON %s, not an object" % type(data).__name__
    for k, lic in data.items():
        if str(k).strip().casefold() not in ("licences", "licenses"):
            continue
        if not isinstance(lic, dict):
            return "%r is a JSON %s, not an object" % (str(k), type(lic).__name__)
        bad = [kk for kk, v in lic.items() if not isinstance(v, str)]
        if bad:
            return "%r entry %r is not a licence label" % (str(k), bad[0])
    for k, att in data.items():
        if _ATTRIBUTION_KEY_RE.search(str(k)) and not (isinstance(att, list) and all(isinstance(e, dict) for e in att)):
            return "%r is not a list of objects" % str(k)
    return None


def cache_rights(pack: Any, langs: Optional[Sequence[str]] = None) -> Dict[str, Dict[str, Any]]:
    """``{lang: {"distribution", "used"}}`` of ``pack`` (``ConcordancePack.rights``; restricted to ``langs`` when
    given), recorded as ``pack_rights`` in the bridge / lemmatizer cache fingerprints.  ``{}`` for an object
    without ``rights`` (a test double)."""
    if langs is not None:
        getter = getattr(pack, "lang", None)
        out: Dict[str, Dict[str, Any]] = {}
        for l in langs:
            lp = getter(l) if callable(getter) else None
            summ = getattr(lp, "rights_summary", None)
            r = summ() if callable(summ) else None
            if r is not None:
                out[norm_lang(l)] = r
        return dict(sorted(out.items()))
    fn = getattr(pack, "rights", None)
    return fn() if callable(fn) else {}


def _trivial_rights(rights: Any) -> bool:
    return isinstance(rights, Mapping) and all(isinstance(v, Mapping) and v.get("distribution") == "open"
                                               and v.get("used", True) for v in rights.values())


def same_cache_source(cached: Any, current: Any) -> bool:
    """Whether a cache's recorded source / fingerprint matches the current one.  ``pack_rights`` takes part
    unless it is trivial (every stream open and used) on that side, so a cache written before the licence gate
    from an all-open pack is still reused, while a cache trained on a local-only stream (or with it left out)
    never matches a run that holds the stream differently."""
    def norm(d: Any) -> Any:
        if not isinstance(d, Mapping):
            return d
        d = dict(d)
        if "pack_rights" in d and (d["pack_rights"] is None or _trivial_rights(d["pack_rights"])):
            d.pop("pack_rights")
        return d
    return norm(cached) == norm(current)


def open_pack(pack: Any) -> Any:
    """``pack.gated()`` for a ``ConcordancePack`` loaded in local mode, else ``pack`` itself: what an open-mode
    caller holding a pack of unknown mode should use (``compare.CompareContext``, ``english.EnglishCheckContext``)."""
    gated = getattr(pack, "gated", None)
    return gated() if callable(gated) else pack


__all__ = ["ENV_PACK_DIR", "SCHEMA", "LEX_SCHEMA", "PACK_EXCLUDED", "PACK_RIGHTS_PATH", "PACK_RIGHTS_LICENCE",
           "PACK_RIGHTS_UNKNOWN", "PACK_RIGHTS_MANIFEST", "PACK_RIGHTS_METADATA", "PACK_RIGHTS_REASONS", "file_key",
           "metadata_labels", "default_pack_dir", "pack_file",
           "decode_varints", "encode_varints", "decide_stream_rights", "open_pack", "cache_rights", "same_cache_source", "Lemma", "Root", "LanguagePack",
           "ConcordancePack"]
