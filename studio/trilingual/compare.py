"""Per Saints.Bible verse comparison of the Greek, Hebrew and Latin critical texts.  Informational, never a vote.

For one Saints verse ``compare_verse`` reports, per language, what the committed chapter exports say under the
explicit verse map (``mapping``), and, per language pair, how the Concordance-pack lemmas relate through the
statistical bridge (``bridge``).  Nothing here changes, weights or votes on a critical text; nothing is written.

Per language (``langs``)
    ``status`` / ``reason`` (``aligned`` / ``missing_material`` / ``missing_data`` / ``uncertain_alignment``,
    from ``mapping.row_texts``), the source-native refs (0 / 1 / many, each with its export status, text and,
    for a shared source verse, its full Saints target list and whether this verse is the primary target), the
    text shown, the licence / distribution of that text, and the pack lemmas filed under the verse.  The pack
    files a shared source verse's words under its FIRST Saints target only (``pack_filing``).  ``lemma_scope``
    says how far the lemma set stands for THIS verse (``verse``; ``superset`` = primary target of a shared
    source verse; ``partial`` = secondary target; ``empty`` = no lemma filed; ``unavailable`` = no text / no
    pack) and ``text_scope`` whether the text is this verse only (``verse``) or a shared source verse
    (``shared_span``), each with a ``*_reason``.  Saints Sirach 1:1 (Greek, Latin: ``mapping.PARTIAL_SOURCES``,
    the source verse holds the Prologue followed by 1:1): the ref carries ``partial``; with an exact split the
    text is the 1:1 part only (``text_scope`` ``verse``), otherwise the whole verse (``shared_span``).  The pack
    files no word of that source verse (no Saints verse in the versification), so ``lemma_scope`` is ``empty``
    with that reason; the Prologue is the source-only row ``kind`` ``prologue`` before 1:1.

Undetermined findings
    A finding is computed only from material that stands for the verse: every lexical finding (coverage,
    pluses / minuses, names, numbers, Latin affinity, apparatus support) needs ``lemma_scope`` ``verse`` on
    the languages it reads; the length ratio needs ``text_scope`` ``verse``.  Otherwise the finding says
    ``undetermined`` with the reason (pair ``undetermined`` list) -- never a 0 coverage, a minus or a
    ``neither`` computed against an empty, partial or enlarged set (Codex QA on WIP 2986cf5).

Per pair (``pairs``: ``heb-grc``, ``lat-grc``, ``lat-heb``)
    * lexical coverage, both directions: of the a-lemmas that have any bridge partner in b ("bridgeable"), the
      fraction whose partner is present in b's lemma set; the pair value is the smaller direction.  Below the
      pair's threshold (with at least ``min_bridgeable`` bridgeable lemmas on both sides) the verse gets an
      ``uncertain_alignment`` signal ``low_lexical_coverage``.  Thresholds = the 5th percentile of the pair
      value over every Saints verse aligned in both languages with enough bridgeable lemmas
      (``measure_coverage_thresholds``; the measured values and inputs are in ``DEFAULT_THRESHOLDS``);
    * unmatched content lemmas both ways with their pack gloss (pluses / minuses), and unbridgeable lemmas;
    * numbers: values per language from number lemmas (``vendored/number_words.json``; irregular forms the
      lemmatizer leaves unresolved from the table's ``forms``), adjacent number words composed (hundreds /
      thousands multiplied only in plural or after-number forms; no connector before a larger number, or two
      numbers of the same decade class, start a new value), Latin roman numerals; a number word whose value
      no pack lemma of the verse has is dropped (``extract_numbers``); the multisets and sums compared:
      ``none`` / ``match`` / ``sum_match`` / ``differ_minor`` (the only difference is one lone 1 or 2:
      idiomatic heis / unus 'a certain', shneihem 'both') / ``differ`` / ``undetermined``;
    * proper names: the pack's proper nouns matched across languages by transliteration similarity
      (``name_similarity``; Latin lemmas stand for their own transliteration), with the score;
    * length ratio (word tokens a / b) against the median ratio of the book.

Per verse
    * ``latin_follows``: where Greek and Hebrew diverge (a Greek lemma with Hebrew partners none of which is
      present = Greek plus; the reverse = Hebrew plus), whether the Latin has the bridged equivalent ->
      ``greek`` | ``hebrew`` | ``both`` | ``neither`` per item and a verse summary (rules at ``_latin_follows``);
      ``status`` ``computed``, or ``undetermined`` with the reason and the failing ``streams`` when a required
      Greek / Hebrew / Latin lemma stream is missing or only a shared target (e.g. Latin Num 27:3 on Saints
      27:4, the Hebrew of every NT verse);
    * ``apparatus``: the Greek export's apparatus units (Old Testament books by default): each reading's tokens
      lemmatised (``lemmatize``) and the Hebrew / Latin support (bridged partners present) of its lemmas and of
      the lemmas only it has, with the fixed caveat ``APPARATUS_CAVEAT``.  Apparatus-only witnesses (e.g. the
      Old Greek of Daniel) are flagged; their readings are apparatus entries, never a witness text.  Each unit
      carries ``lexical_relation`` ``same`` / ``different`` / ``undetermined`` (``lexical_relation``: the
      resolved content lemmas of the readings shown, counted with repeats, function words judged by form, with
      the unresolved content tokens that could hide a difference and the orthographic pairs that may be one word
      spelt two ways; Codex QA sixth batch, Gen 5:9 slot 3; review of 5 Dec 2026), ``same_lemmas`` ==
      (``lexical_relation`` == 'same'), ``orthographic_pairs`` (each with its ``basis``), and per reading ``lemma_ids``,
      ``repeated_lemmas``, ``function_word_lemmas``, ``unresolved_content_tokens`` and ``distinct_lemmas``
      (the lemmas no other reading has: a display, never the test of sameness);
    * ``keyed_apparatus``: verified Brooke-McLean entries (``keyed_apparatus``), each with its provenance
      (``verified_by`` / ``verified_how`` / ``human_signoff``); ``keyed_apparatus_status`` says whether the
      keyed file could be loaded (``keyed_apparatus_unavailable`` + reason otherwise, also in ``warnings``);
    * ``versions`` (``version_columns``): versional witnesses from a ``versions.registry.VersionRegistry``
      (Targums for the Hebrew Old Testament, Jerome's Psalter iuxta Hebraeos for Psalms, the Peshitta for the
      New Testament), each with its status and source refs; without a registry they are ``missing_data`` /
      ``version_not_loaded``; a family loaded only as local-only records is ``excluded_from_open_output`` in
      open output (no text, no siglum, no count);
    * ``warnings``: context problems that touch every verse (keyed file unavailable, mapping opinion
      unavailable) and per-verse lookup failures; ``mapping_opinions``: the second mapping opinions in use
      (default ``['tvtms']``, see ``CompareContext``).

Licence gate: ``open_only=True`` (default) reads the exports through the open gate (``ExportsReader``), drops any
apparatus siglum that is not an open witness of the chapter, uses only open version records
(``registry.records(open_only=True)``) and only ``open`` keyed entries.  Local-only material leaves no text,
siglum or count behind.

Heuristic outputs carry ``label: 'heuristic'`` and their thresholds; statistical ones ``label: 'statistical'``.
"""

from __future__ import annotations

import difflib
import json
import re
import statistics
import time
import unicodedata
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

from . import mapping
from .bridge import PAIRS, Bridge, pair_name
from .exports import DISTRIBUTION_LOCAL, DISTRIBUTION_OPEN, PSEUDO_SIGLA, ExportsReader, portable_location
from .lemmatize import (Lemmatizer, greek_bare, greek_ortho_key, hebrew_consonants, hebrew_pointed,
                        is_greek_function_token, latin_norm, reading_for_compare, tokenize)
from .pack import ConcordancePack, cache_rights, open_pack
from .refs import (
    LANGS,
    PRESENT,
    STATUS_ALIGNED,
    STATUS_MISSING_DATA,
    STATUS_MISSING_MATERIAL,
    STATUS_UNCERTAIN,
    book as book_info,
    cv,
    format_source_ref,
    is_canon_book,
    norm_lang,
    saints_verses,
)

LABEL = "informational comparison (never a vote)"
HEURISTIC = "heuristic"
STATISTICAL = "statistical"

APPARATUS_CAVEAT = ("Agreement with the MT can reflect later (e.g. Hexaplaric) correction toward the Hebrew; "
                    "this is never a vote.")

#: Licences of the committed critical texts (README.md, "Reconstructed Critical Texts"): Greek OT GPL-3.0;
#: Greek NT, Hebrew and Latin CC BY-SA 4.0.  All are open.
CRITICAL_TEXT_LICENCES: Dict[Tuple[str, str], str] = {
    ("greek", "OT"): "GPL-3.0", ("greek", "NT"): "CC BY-SA 4.0",
    ("hebrew", "OT"): "CC BY-SA 4.0", ("hebrew", "NT"): "CC BY-SA 4.0",
    ("latin", "OT"): "CC BY-SA 4.0", ("latin", "NT"): "CC BY-SA 4.0",
}

#: Default thresholds.  ``low_lexical_coverage`` values are the 5th percentile of the pair coverage measured by
#: ``measure_coverage_thresholds`` (see ``measured_on``); the others are fixed heuristics.
DEFAULT_THRESHOLDS: Dict[str, Any] = {
    # The 5th percentile of the pair coverage (min of both directions; partners = kept bridge links within half
    # the best Dice, or the competitive link) over every Saints verse aligned in both languages with >= 3
    # bridgeable pack lemmas on each side: measure_coverage_thresholds() over all books.  Distribution
    # (1/5/10/25/50th percentiles): heb-grc 0.125/0.3/0.4167/0.5714/0.7 (n 22,383); lat-grc
    # 0.125/0.2857/0.375/0.5/0.6471 (n 33,254); lat-heb 0.1429/0.3333/0.4286/0.5714/0.7143 (n 22,381).
    # Re-measured 5 Dec 2026 after shared source verses were excluded from the population (same pack, bridge
    # cache built from it): opinions={} -> n 22,383 / 33,253 / 22,381; default TVTMS opinion -> n 22,244 /
    # 32,847 / 22,202; the 1/5/10/25/50th percentiles of every pair are unchanged in both.  Re-measured 5 Dec
    # 2026 with the TVTMS span gate and the Sirach 1:1 partial source (0ba6960 + numbering fix): opinions={}
    # unchanged; TVTMS -> n 22,244 / 32,847 / 22,212 (verses newly aligned at lat-heb only: the others have a
    # shared Greek ref and stay out of the population); percentiles unchanged.
    "low_lexical_coverage": {
        "heb-grc": 0.3, "lat-grc": 0.2857, "lat-heb": 0.3333,
        "min_bridgeable": 3,
        "percentile": 5,
        "measured_on": ("committed Saints-Concordance-Pack (manifest sha256 0501fcf759e6e269...) and the bridge "
                        "built from it (algorithm v1, default parameters); repository commit fcf1044, 2026-12-05"),
    },
    "length_ratio": {"low": 0.6, "high": 1.67},
    "name_similarity": 0.6,
}

_NUMBERS_PATH = Path(__file__).resolve().parent / "vendored" / "number_words.json"
_CONNECTORS = {"greek": {"\u03ba\u03b1\u03b9"}, "latin": {"et", "ac", "atque"}, "hebrew": set()}
_ROMAN_RE = re.compile(r"^[MDCLXVI]+$")
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
_TEEN_TEN_KEYS = frozenset({"H6240"})     # Hebrew 'ten' of the teens (asar / esreh)
_HEB_DUAL = "\u05b7\u05d9\u05b4\u05de"     # -ayim (patah, yod, hiriq, mem) in the pointed key


# ---------------------------------------------------------------------------------------------------
# Context
# ---------------------------------------------------------------------------------------------------

#: Name of the default second mapping opinion: STEPBible TVTMS (``versions.tvtms.mapping_opinion()``).
DEFAULT_OPINION = "tvtms"

#: Context / verse warnings (``CompareContext.warnings``, ``VerseComparison['warnings']``).
W_KEYED_UNAVAILABLE = "keyed_apparatus_unavailable"
W_KEYED_REJECTED = "keyed_apparatus_entries_rejected"
W_KEYED_LOOKUP = "keyed_apparatus_lookup_failed"
W_OPINION_UNAVAILABLE = "mapping_opinion_unavailable"


def _portable_reason(exc: BaseException, path: Any = None, shown: str = "") -> str:
    """'<ExceptionType>: <message>' that never quotes an absolute path: an ``OSError`` gives its strerror and the
    file's shown name only; ``path`` (when given) is replaced by ``shown`` in any other message, and every other
    absolute-looking path by its last component."""
    if isinstance(exc, OSError) and (exc.strerror or exc.filename):
        name = shown or (Path(str(exc.filename)).name if exc.filename else "")
        return "%s: %s%s" % (type(exc).__name__, exc.strerror or "error", (" (%s)" % name) if name else "")
    msg = str(exc)
    if path is not None:
        for form in {str(path), str(Path(str(path)).resolve()) if str(path) else "", Path(str(path)).as_posix()}:
            if form:
                msg = msg.replace(form, shown or Path(str(path)).name)
    msg = _ABS_PATH_RE.sub(lambda m: Path(m.group(0).replace("\\", "/")).name, msg)
    return "%s: %s" % (type(exc).__name__, msg)


_ABS_PATH_RE = re.compile(r"(?:(?<![\w.])/(?:[^/\s'\"]+/)+[^/\s'\",;)]+|[A-Za-z]:[\\/][^\s'\",;)]+|\\\\[^\s'\",;)]+)")


def default_opinions() -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """``({'tvtms': versions.tvtms.mapping_opinion()}, warnings)``: the second mapping opinion a context uses
    when none is given.  When the TVTMS tables cannot be read, the opinion is left out and the reason is
    returned as a ``mapping_opinion_unavailable`` warning (never a silent fallback)."""
    try:
        from .versions import tvtms as _tvtms
        return {DEFAULT_OPINION: _tvtms.mapping_opinion()}, []
    except Exception as exc:                                  # noqa: BLE001 - any failure is reported
        return {}, [{"warning": W_OPINION_UNAVAILABLE, "opinion": DEFAULT_OPINION,
                     "reason": _portable_reason(exc)}]


def _short_path(path: Any) -> str:
    """A path as shown in outputs: the vendored file relative to the package, else the file name only."""
    p = Path(str(path))
    try:
        return p.resolve().relative_to(Path(__file__).resolve().parent).as_posix()
    except (ValueError, OSError):
        return p.name


def open_mode_pack(pack: Any, derived: Sequence[Tuple[str, Any, str]] = ()) -> Any:
    """The pack an open-licence context reads: ``pack.open_pack(pack)`` (every local-only stream left out,
    ``local_only_pack_excluded``).  ``derived``: ``(name, object, attribute)`` of a bridge / lemmatizer given with
    the pack, whose ``attribute`` (``Bridge.source`` / ``Lemmatizer.fingerprint``) records ``pack_rights``.  When
    the pack holds a local-only stream, such an object built from that stream's content -- or recording no
    ``pack_rights`` at all, so it cannot be told -- is refused (``ValueError``): build it from the gated pack."""
    gated = open_pack(pack)
    try:
        rights = cache_rights(pack) or {}
    except Exception:                                    # noqa: BLE001 - a test double without rights
        rights = {}
    closed = sorted(l for l, v in rights.items() if isinstance(v, Mapping) and v.get("distribution") != DISTRIBUTION_OPEN)
    for name, obj, attr in derived:
        if obj is None:
            continue
        rec = getattr(obj, attr, None)
        pr = rec.get("pack_rights") if isinstance(rec, Mapping) else None
        used = None if not isinstance(pr, Mapping) else sorted(
            l for l, v in pr.items()
            if isinstance(v, Mapping) and v.get("distribution") != DISTRIBUTION_OPEN and v.get("used", True))
        # the object's OWN record decides (it may come from another pack, or from streams not loaded here);
        # an object that records nothing is refused only when this pack holds a local-only stream
        if used:
            raise ValueError(
                "open-licence context: the %s given was built from local-only Concordance pack stream(s) %s; "
                "build it from pack.open_pack(pack) (or use a local context, open_only=False)"
                % (name, ", ".join(used)))
        if used is None and closed:
            raise ValueError(
                "open-licence context: the Concordance pack's %s stream(s) are local-only, and the %s given records "
                "no pack_rights; build it from pack.open_pack(pack) (or use a local context, open_only=False)"
                % (", ".join(closed), name))
    return gated


class CompareContext:
    """Everything a comparison reads.  Build one with ``CompareContext.default()`` or pass the parts.

    ``registry``: an optional ``versions.registry.VersionRegistry``.

    ``keyed``: keyed apparatus entries (each validated with ``keyed_apparatus.validate_entry``; rejected ones
    are named in a ``keyed_apparatus_entries_rejected`` warning), or None = the file ``keyed_path`` (default:
    the vendored Brooke-McLean file).  A file that cannot be loaded (missing, unreadable, wrong schema, any
    invalid entry) is never skipped silently: ``keyed_status`` is ``keyed_apparatus_unavailable`` with the
    reason, the context's ``warnings`` and every verse's ``warnings`` / ``keyed_apparatus_status`` say so.

    ``opinions``: second mapping opinions for ``mapping.saints_row`` (``{name: callable | table}``).  None (the
    default) = ``default_opinions()``, i.e. STEPBible TVTMS (``versions.tvtms.mapping_opinion()``); pass ``{}``
    to compare with the Studio's own versification only.  Where an opinion gives other source refs than the
    Studio, the language is ``uncertain_alignment`` / ``mapping_sources_disagree`` (``mapping``).  The names
    in use are ``opinion_names``; ``opinion_source`` is 'default', 'given' or 'none'.
    """

    def __init__(self, reader: ExportsReader, pack: ConcordancePack, bridge: Bridge,
                 lemmatizer: Optional[Lemmatizer] = None, registry: Any = None,
                 keyed: Optional[Sequence[Mapping[str, Any]]] = None, open_only: bool = True,
                 thresholds: Optional[Mapping[str, Any]] = None, opinions: Optional[Mapping[str, Any]] = None,
                 include_nt_apparatus: bool = False, keyed_path: Any = None) -> None:
        self.open_only = bool(open_only)
        if self.open_only and not getattr(reader, "open_only", True):
            reader = ExportsReader(reader.root, open_only=True)      # the gate is never weaker than the context
        self.reader = reader
        if self.open_only:
            # local-only pack streams are left out, and a bridge / lemmatizer given must not carry one
            pack = open_mode_pack(pack, (("bridge", bridge, "source"), ("lemmatizer", lemmatizer, "fingerprint")))
        self.pack = pack
        self.bridge = bridge
        self.lemmatizer = lemmatizer
        self.registry = registry
        self.keyed = keyed
        self.keyed_path = keyed_path
        self.warnings: List[Dict[str, Any]] = []
        if opinions is None:
            self.opinions, warn = default_opinions()
            self.opinion_source = "default"
            self.warnings.extend(warn)
        else:
            self.opinions = dict(opinions)
            self.opinion_source = "given" if self.opinions else "none"
        self.include_nt_apparatus = bool(include_nt_apparatus)
        th = json.loads(json.dumps(DEFAULT_THRESHOLDS))
        for k, v in (thresholds or {}).items():
            if isinstance(v, Mapping) and isinstance(th.get(k), dict):
                th[k].update(v)
            else:
                th[k] = v
        self.thresholds = th
        self._medians: Dict[Tuple[str, str], Optional[float]] = {}
        self._numbers = _number_table()
        self._keyed_entries, self.keyed_status = self._load_keyed()

    @property
    def opinion_names(self) -> List[str]:
        """Names of the second mapping opinions in use (``[]`` = the Studio's versification only)."""
        return sorted(self.opinions)

    def _load_keyed(self) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        from .keyed_apparatus import DEFAULT_PATH, load_entries, validate_entry
        if self.keyed is not None:
            good: List[Dict[str, Any]] = []
            rejected = []
            for i, e in enumerate(self.keyed):
                probs = validate_entry(e)
                if probs:
                    eid = str(e.get("id") or "") if isinstance(e, Mapping) else ""
                    rejected.append({"index": i, "id": eid, "problems": probs})
                else:
                    good.append(dict(e))
            if rejected:
                self.warnings.append({"warning": W_KEYED_REJECTED, "source": "entries given to the context",
                                      "reason": "%d of %d keyed entries failed validation and are not shown"
                                                % (len(rejected), len(self.keyed)),
                                      "rejected": rejected})
            return good, {"status": "available", "source": "entries given to the context", "entries": len(good),
                          "rejected": len(rejected)}
        path = Path(self.keyed_path) if self.keyed_path is not None else DEFAULT_PATH
        shown = _short_path(path)
        try:
            entries = load_entries(path, strict=True)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            reason = _portable_reason(exc, path, shown)
            status = {"status": W_KEYED_UNAVAILABLE, "source": shown, "entries": 0, "reason": reason}
            self.warnings.append({"warning": W_KEYED_UNAVAILABLE, "source": shown, "reason": reason})
            return [], status
        return entries, {"status": "available", "source": shown, "entries": len(entries), "rejected": 0}

    @classmethod
    def default(cls, exports_root: Any = None, pack_dir: Any = None, bridge_cache: Any = None,
                lemmatizer_cache: Any = None, registry: Any = None, keyed_path: Any = None, open_only: bool = True,
                **kw: Any) -> "CompareContext":
        """Everything from committed data: the chapter exports (``exports_root`` / env / repo), the pack
        (``pack_dir`` / env / repo), the bridge and the lemmatizer (built, or loaded from the optional cache
        paths), the vendored keyed apparatus (or ``keyed_path``; a broken file gives a warning, not an error)
        and the default TVTMS mapping opinion (``opinions={}`` to leave it out)."""
        reader = ExportsReader(exports_root, open_only=open_only)
        pk = ConcordancePack(pack_dir, open_only=open_only)
        br = Bridge.build_or_load(pk, bridge_cache)
        lem = Lemmatizer.build_or_load(reader, pk, lemmatizer_cache)
        return cls(reader, pk, br, lem, registry=registry, keyed_path=keyed_path, open_only=open_only, **kw)

    def describe(self) -> Dict[str, Any]:
        """What the context reads, with portable provenance only: the exports root and the pack folder as
        ``ExportsReader.info()`` / ``ConcordancePack.info()`` label them (``exports.portable_location``: ``.`` /
        a path inside the repository / ``<external>``), the pack manifest's text sha256 (CR LF -> LF), never an
        absolute path."""
        rd_info = self.reader.info() if hasattr(self.reader, "info") else {}
        pk_info = self.pack.info() if hasattr(self.pack, "info") else {}
        return {"open_only": self.open_only,
                "exports_root": rd_info.get("exports_root", portable_location(self.reader.root)),
                "pack_dir": pk_info.get("pack_dir", portable_location(self.pack.pack_dir)),
                "pack_manifest_sha256": pk_info.get("manifest_sha256"),
                "bridge": {"params": self.bridge.params, "source": self.bridge.source},
                "lemmatizer": None if self.lemmatizer is None else {"params": self.lemmatizer.params},
                "registry_records": None if self.registry is None else len(self.registry.records(self.open_only)),
                "mapping_opinions": self.opinion_names, "mapping_opinion_source": self.opinion_source,
                "keyed_apparatus": dict(self.keyed_status),
                "warnings": json.loads(json.dumps(self.warnings, ensure_ascii=False)),
                "thresholds": self.thresholds}


def _number_form_key(lang: str, token: str) -> str:
    if lang == "greek":
        return greek_bare(token)
    if lang == "latin":
        return latin_norm(token)
    return hebrew_consonants(token)


@lru_cache(maxsize=4)
def _number_table(path: Optional[Path] = None) -> Dict[str, Any]:
    """The vendored number-word table plus a normalised index of its fallback forms
    (``_form_index[lang][normalised form] = pack key``; ``_ambiguous[lang]`` = normalised ambiguous forms)."""
    table = json.loads(Path(path or _NUMBERS_PATH).read_text(encoding="utf-8"))
    index: Dict[str, Dict[str, str]] = {}
    for lang, by_key in (table.get("forms") or {}).items():
        for key, forms in by_key.items():
            for f in forms:
                index.setdefault(lang, {})[_number_form_key(lang, f)] = key
    table["_form_index"] = index
    table["_ambiguous"] = {lang: {_number_form_key(lang, f) for f in forms}
                           for lang, forms in (table.get("ambiguous_forms") or {}).items()}
    return table


def _number_form(ctx: "CompareContext", lang: str, token: str) -> Tuple[Optional[str], bool]:
    """(pack key, ambiguous) of a fallback number form, trying the token as is and (Hebrew) without a leading
    conjunction vav and one of he/bet/lamed/kaf."""
    index = ctx._numbers["_form_index"].get(lang, {})
    if not index:
        return None, False
    amb = ctx._numbers["_ambiguous"].get(lang, set())
    k = _number_form_key(lang, token)
    cands = [k]
    if lang == "hebrew":
        base = k[1:] if k.startswith("\u05d5") and len(k) > 2 else k
        cands += [base] + ([base[1:]] if base[:1] in ("\u05d4", "\u05d1", "\u05dc", "\u05db") and len(base) > 2 else [])
    for c in cands:
        if c in index:
            return index[c], c in amb
    return None, False


# ---------------------------------------------------------------------------------------------------
# Result records
# ---------------------------------------------------------------------------------------------------

class _Record:
    """A JSON-ready result: ``data`` holds plain dicts / lists in a stable key order."""

    def __init__(self, data: Dict[str, Any]) -> None:
        self.data = data

    def __getitem__(self, key: str) -> Any:
        return self.data[key]

    def get(self, key: str, default: Any = None) -> Any:
        return self.data.get(key, default)

    def to_dict(self) -> Dict[str, Any]:
        return json.loads(json.dumps(self.data, ensure_ascii=False))

    def to_json(self, **kw: Any) -> str:
        return json.dumps(self.data, ensure_ascii=False, **kw)


class VerseComparison(_Record):
    """One Saints verse (``kind`` 'saints_verse') or a source-only row (``kind`` 'source_only')."""

    @property
    def kind(self) -> str:
        return self.data["kind"]


class ChapterComparison(_Record):
    @property
    def rows(self) -> List[VerseComparison]:
        return self.data["_rows"]

    def to_dict(self) -> Dict[str, Any]:
        d = {k: v for k, v in self.data.items() if k != "_rows"}
        d["rows"] = [r.to_dict() for r in self.rows]
        return json.loads(json.dumps(d, ensure_ascii=False))


class BookComparison(_Record):
    @property
    def chapters(self) -> List[ChapterComparison]:
        return self.data["_chapters"]

    def to_dict(self) -> Dict[str, Any]:
        d = {k: v for k, v in self.data.items() if k != "_chapters"}
        d["chapters"] = [c.to_dict() for c in self.chapters]
        return json.loads(json.dumps(d, ensure_ascii=False))


# ---------------------------------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------------------------------

def _testament(slug: str) -> str:
    try:
        return book_info(slug).testament
    except KeyError:
        return "OT"


def _lemma_info(ctx: CompareContext, lang: str, lid: int) -> Dict[str, Any]:
    lem = ctx.pack.lang(lang).lemma(int(lid))
    if lem is None:
        return {"id": int(lid), "lemma": "", "gloss": "", "pos": ""}
    return {"id": lem.id, "lemma": lem.lemma, "gloss": lem.gloss, "pos": lem.pos}


def _pack_set(ctx: CompareContext, lang: str, slug: str, c: int, v: int) -> Tuple[Set[int], str]:
    lp = ctx.pack.lang(lang)
    if lp.postings_status != PRESENT:
        return set(), "pack_" + lp.postings_reason
    return set(lp.verse_lemmas(slug, c, v)), "ok"


def _token_count(lang: str, text: str) -> int:
    return len(tokenize(lang, text))


def _allowed_sigla(ctx: CompareContext, lang: str, slug: str, chapter: int) -> Tuple[Set[str], Set[str], Dict[str, str]]:
    """(open sigla, apparatus-only sigla, siglum -> distribution) of a chapter, as the reader gives them."""
    ch = ctx.reader.chapter(lang, slug, chapter)
    allowed: Set[str] = set()
    app: Set[str] = set()
    dist: Dict[str, str] = {}
    for w in ch.admitted_witnesses + ch.apparatus_witnesses:
        dist[w.siglum] = w.distribution
        if w.distribution == DISTRIBUTION_OPEN:
            allowed.add(w.siglum)
        if w.role == "apparatus":
            app.add(w.siglum)
    return allowed, app, dist


def _gate_sigla(ctx: CompareContext, sigla: Iterable[str], allowed: Set[str]) -> List[str]:
    from ..exporter import KNOWN_TIER5_SIGLA
    out = []
    for s in sigla:
        s = str(s)
        if ctx.open_only and s not in PSEUDO_SIGLA and (s in KNOWN_TIER5_SIGLA or s not in allowed):
            continue
        out.append(s)
    return out


# ---------------------------------------------------------------------------------------------------
# Languages
# ---------------------------------------------------------------------------------------------------

def _lang_view(ctx: CompareContext, slug: str, chapter: int, verse: int, lt: Any, lemmas: Set[int],
               pack_reason: str) -> Dict[str, Any]:
    m = lt.mapping
    look = {(l.chapter, l.verse): l for l in lt.lookups}
    parts = getattr(lt, "parts", None) or {}
    refs: List[Dict[str, Any]] = []
    for r in m.refs:
        l = look.get(r)
        targets = m.shared.get(r)
        ps = m.partial.get(r) if getattr(m, "partial", None) else None
        refs.append({
            "ref": list(r), "label": format_source_ref(lt.lang, slug, r),
            "status": l.status if l is not None else m.status, "reason": l.reason if l is not None else m.reason,
            "text": l.text if l is not None else "",
            "bracketed": bool(l.record.bracketed) if (l is not None and l.record is not None) else False,
            "source": l.path if l is not None else None,
            "shared": targets is not None,
            "saints_targets": [list(t) for t in targets] if targets is not None else None,
            "primary": (targets[0] == (chapter, verse)) if targets is not None else True,
            # a mapping.PARTIAL_SOURCES ref (Sirach 1:1 = Prologue + 1:1): which part, and whether the export
            # text split exactly ('exact': ``text`` is this verse's part only; 'not_exact': the whole verse;
            # None: not checked, no text)
            "partial": None if ps is None else {"part": "after_" + ps.left_out.lower(), "left_out": ps.left_out,
                                               "split": (parts.get(r) or {}).get("split")},
        })
    texts = [t for _r, t in lt.texts]
    non_primary = [x for x in refs if x["shared"] and not x["primary"]]
    primary_shared = [x for x in refs if x["shared"] and x["primary"]]
    partial_refs = [x for x in refs if x["partial"] is not None]
    unsplit = [x for x in partial_refs if x["partial"]["split"] != "exact"]
    # How the pack files this verse's lemmas: 'complete'; 'secondary_target' when a shared source verse is
    # filed under another Saints verse (its primary target), so this verse's set lacks (some of) its words;
    # 'none' (no lemma filed) or 'pack_<reason>' (no pack data for the language).
    if pack_reason != "ok":
        filing = pack_reason
    elif non_primary:
        filing = "secondary_target"
    elif not lemmas:
        filing = "none"
    else:
        filing = "complete"
    scope, scope_reason = _lemma_scope(lt.lang, lt.status, lt.reason, bool(texts), pack_reason, non_primary,
                                       primary_shared, bool(lemmas), partial_refs)
    shared_labels = [x["label"] for x in refs if x["shared"]]
    if texts and unsplit and not shared_labels:
        text_scope, text_scope_reason = SCOPE_SHARED_SPAN, (
            "%s holds the %s followed by this Saints verse and the split was not exact: the text is the whole "
            "source verse, a span larger than this Saints verse" % (
                ", ".join(x["label"] for x in unsplit), unsplit[0]["partial"]["left_out"]))
    else:
        text_scope = SCOPE_UNAVAILABLE if not texts else SCOPE_SHARED_SPAN if shared_labels else SCOPE_VERSE
        text_scope_reason = ("ok" if texts and not shared_labels else
                             "%s shared with other Saints verses: the text is the whole source verse, a span "
                             "larger than this Saints verse whose split point is not recorded"
                             % ", ".join(shared_labels) if texts else
                             "no %s text (%s: %s)" % (lt.lang, lt.status, lt.reason))
        if text_scope == SCOPE_VERSE and partial_refs:
            text_scope_reason = ("%s: the %s is split off exactly (mapping.PARTIAL_SOURCES); the text is this "
                                 "verse's part only" % (", ".join(x["label"] for x in partial_refs),
                                                        partial_refs[0]["partial"]["left_out"]))
    licence = CRITICAL_TEXT_LICENCES.get((lt.lang, _testament(slug)), "")
    return {
        "lang": lt.lang,
        "status": lt.status, "reason": lt.reason,
        "mapping_status": m.status, "mapping_reason": m.reason,
        "cardinality": m.cardinality,
        "refs": refs,
        "text": " ".join(texts),
        # + the export-level notes of a partial source verse (how the Sirach 1:1 text was split)
        "notes": list(m.notes) + (list(lt.notes) if parts else []),
        "licence": licence if texts else None,
        "distribution": DISTRIBUTION_OPEN if texts else None,
        "source": "committed chapter export (critical text)" if texts else None,
        "pack_lemmas": [_lemma_info(ctx, lt.lang, i) for i in sorted(lemmas)],
        "pack_filing": filing,
        "pack_licence": ctx.pack.lang(lt.lang).licence or None,
        "lemma_scope": scope, "lemma_scope_reason": scope_reason,
        "text_scope": text_scope, "text_scope_reason": text_scope_reason,
    }


#: ``langs[lang]['lemma_scope']``: how far the pack lemma set of a language stands for THIS Saints verse.
#: Lexical findings (coverage, pluses / minuses, names, numbers, Latin affinity, apparatus support) are
#: computed only when both sides are ``verse``; otherwise they are ``undetermined`` with the reason.
SCOPE_VERSE = "verse"                 # the set is the words of this verse's source text (no shared source verse)
SCOPE_SUPERSET = "superset"           # primary target of a shared source verse: also words of other Saints verses
SCOPE_PARTIAL = "partial"             # secondary target: the shared verse's words are filed under another verse
SCOPE_EMPTY = "empty"                 # text present but no lemma filed under this verse
SCOPE_UNAVAILABLE = "unavailable"     # no text in the language here, or no pack data for the language
#: ``langs[lang]['text_scope']``: ``verse``, ``shared_span`` (a shared source verse, or a partial source verse
#: whose split was not exact -- Sirach 1:1 with the Prologue: the text is longer than this Saints verse; length
#: ratio and numbers are not judged) or ``unavailable``.
SCOPE_SHARED_SPAN = "shared_span"


def _lemma_scope(lang: str, status: str, reason: str, has_text: bool, pack_reason: str,
                 non_primary: Sequence[Mapping[str, Any]], primary_shared: Sequence[Mapping[str, Any]],
                 has_lemmas: bool, partial: Sequence[Mapping[str, Any]] = ()) -> Tuple[str, str]:
    if not has_text:
        return SCOPE_UNAVAILABLE, "no %s text here (%s: %s), so no %s pack stream for this verse" % (
            lang, status, reason, lang)
    if pack_reason != "ok":
        return SCOPE_UNAVAILABLE, "no %s pack stream (%s)" % (lang, pack_reason)
    if partial and not non_primary:
        # mapping.PARTIAL_SOURCES (Sirach 1:1 = Prologue + 1:1): the pinned versification gives that source verse
        # no Saints verse, so the pack (Saints anchors only, extra-site verses left out) files none of its words
        labels = ", ".join(x["label"] for x in partial)
        if not has_lemmas:
            return SCOPE_EMPTY, ("the pack files no word of %s: the versification gives that source verse (the %s "
                                 "followed by this verse) no Saints verse, and the pack leaves such verses out"
                                 % (labels, partial[0]["partial"]["left_out"]))
        return SCOPE_SUPERSET, ("%s holds the %s followed by this verse; the %s lemma set filed under this verse may "
                                "also hold words of the %s (not checked)" % (labels, partial[0]["partial"]["left_out"],
                                                                            lang, partial[0]["partial"]["left_out"]))
    if non_primary:
        return SCOPE_PARTIAL, "; ".join(
            "%s is shared by Saints %s and the pack files its words under Saints %s (its first target): "
            "this verse is only a secondary target, so its %s lemma set lacks those words"
            % (x["label"], ", ".join(cv(t) for t in x["saints_targets"]), cv(x["saints_targets"][0]), lang)
            for x in non_primary)
    if not has_lemmas:
        return SCOPE_EMPTY, "no %s lemma is filed under this Saints verse in the pack" % lang
    if primary_shared:
        return SCOPE_SUPERSET, "; ".join(
            "%s is shared by Saints %s and the pack files all its words under this verse (its first target): "
            "the %s lemma set also holds words of the other Saints verse(s)"
            % (x["label"], ", ".join(cv(t) for t in x["saints_targets"]), lang) for x in primary_shared)
    return SCOPE_VERSE, "ok"


def _scope_problem(views: Sequence[Mapping[str, Any]], key: str = "lemma_scope") -> Optional[str]:
    """None when every view's ``key`` scope is ``verse``, else the reasons (one per language)."""
    bad = [v for v in views if v.get(key) != SCOPE_VERSE]
    if not bad:
        return None
    return "; ".join("%s %s %s: %s" % (v["lang"], key.replace("_", " "), v.get(key), v.get(key + "_reason"))
                     for v in bad)


def _missing_lang_view(lang: str, reason: str) -> Dict[str, Any]:
    why = "no %s text here (%s: %s), so no %s pack stream for this verse" % (lang, STATUS_MISSING_DATA, reason, lang)
    return {"lang": lang, "status": STATUS_MISSING_DATA, "reason": reason, "mapping_status": STATUS_MISSING_DATA,
            "mapping_reason": reason, "cardinality": "0", "refs": [], "text": "", "notes": [], "licence": None,
            "distribution": None, "source": None, "pack_lemmas": [], "pack_filing": "none", "pack_licence": None,
            "lemma_scope": SCOPE_UNAVAILABLE, "lemma_scope_reason": why,
            "text_scope": SCOPE_UNAVAILABLE, "text_scope_reason": "no %s text (%s: %s)" % (lang, STATUS_MISSING_DATA, reason)}


# ---------------------------------------------------------------------------------------------------
# Pairs: coverage, numbers, names, length
# ---------------------------------------------------------------------------------------------------

def _coverage(ctx: CompareContext, a: str, b: str, sa: Set[int], sb: Set[int]) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    unmatched: Dict[str, List[Dict[str, Any]]] = {}
    unbridgeable: Dict[str, List[Dict[str, Any]]] = {}
    for x_lang, y_lang, xs, ys, key in ((a, b, sa, sb, "a_to_b"), (b, a, sb, sa, "b_to_a")):
        bridgeable = matched = 0
        um: List[Dict[str, Any]] = []
        ub: List[Dict[str, Any]] = []
        for x in sorted(xs):
            parts = ctx.bridge.partners(x_lang, x, y_lang)
            if not parts:
                ub.append(_lemma_info(ctx, x_lang, x))
                continue
            bridgeable += 1
            if parts & ys:
                matched += 1
            else:
                info = _lemma_info(ctx, x_lang, x)
                info["partners"] = [_lemma_info(ctx, y_lang, p)["lemma"] for p in sorted(parts)][:5]
                um.append(info)
        out[key] = {"value": round(matched / bridgeable, 4) if bridgeable else None, "matched": matched,
                    "bridgeable": bridgeable, "lemmas": len(xs)}
        side = "a" if key == "a_to_b" else "b"
        unmatched[side] = um
        unbridgeable[side] = ub
    vals = [out[k]["value"] for k in ("a_to_b", "b_to_a") if out[k]["value"] is not None]
    out["value"] = min(vals) if vals else None
    out["label"] = STATISTICAL
    return {"coverage": out, "unmatched": unmatched, "unbridgeable": unbridgeable}


def _roman_value(tok: str) -> Optional[int]:
    if not _ROMAN_RE.match(tok) or (len(tok) == 1 and tok in ("I", "V")):
        return None
    total = 0
    prev = 0
    for ch in reversed(tok):
        v = _ROMAN_VALUES[ch]
        if v < prev:
            total -= v
        else:
            total += v
            prev = v
    return total if _to_roman(total) == tok else None


def _to_roman(n: int) -> str:
    vals = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
            (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    out = []
    for v, s in vals:
        while n >= v:
            out.append(s)
            n -= v
    return "".join(out)


def _magnitude(value: int) -> int:
    """0 for 1-9, 1 for 10-99, 2 for 100-999, ... (the decade class a number word fills in a compound)."""
    return len(str(abs(int(value)))) - 1 if value else 0


def _is_plural_multiplier(lang: str, key: str, token: str) -> bool:
    if lang == "hebrew":
        cons = hebrew_consonants(token)
        return cons.endswith("\u05d5\u05ea")                # מאות
    if lang == "latin":
        t = latin_norm(token)
        return t.startswith(("milia", "millia", "milib", "millib", "milium", "millium"))
    return False


def extract_numbers(ctx: CompareContext, lang: str, text: str,
                    confirm_lemmas: Optional[Iterable[int]] = None) -> Dict[str, Any]:
    """Number values of a text (heuristic).  Adjacent cardinal number words (connectors allowed between them)
    are composed into one value; ordinals and multiplicatives stay separate items.  A larger number that
    follows a smaller one without a connector (Greek kai, Latin et/ac/atque, Hebrew prefixed vav) and is not
    a multiplier or the Hebrew teen 'ten' (H6240) starts a new value, and so does a number of the same decade
    class as the one before it (two units never add up).

    A token the lemmatizer leaves unresolved is looked up in the table's fallback ``forms``; an ambiguous form
    (``ambiguous_forms``) counts only when ``confirm_lemmas`` (the verse's pack lemma ids for ``lang``) include a
    number word of the same value.  ``fallback_tokens`` lists the tokens taken from the form table.  When
    ``confirm_lemmas`` is a non-empty set, a number word the lemmatizer resolved whose value no pack lemma of
    the verse has is not counted (``unconfirmed_tokens``; measured on the training verses of the committed
    exports + pack, 5 Dec 2026: 23 of 7,318 Latin, 17 of 7,516 Greek and 55 of 6,634 Hebrew resolved number
    tokens, mostly homographs such as Hebrew shnei 'years of' / 'two of' and shesh 'linen' / 'six')."""
    lang = norm_lang(lang)
    table = ctx._numbers["values"].get(lang, {})
    lp_ = ctx.pack.lang(lang)
    confirm_values: Set[int] = set()
    confirm_set = set(confirm_lemmas or ())
    unconfirmed_tokens: List[str] = []
    for lid in confirm_set:
        lm = lp_.lemma(lid)
        if lm is not None and lm.key in table:
            confirm_values.add(int(table[lm.key][0]))
    fallback_tokens: List[str] = []
    mults = ctx._numbers["multipliers"].get(lang, {})
    dual = set(ctx._numbers.get("hebrew_dual_times_two", []))
    lp = ctx.pack.lang(lang)
    items: List[Dict[str, Any]] = []
    run: List[Tuple[str, int, str]] = []            # (token, value, mode)
    pending_connector: List[str] = []
    unresolved = 0

    def flush() -> None:
        if not run:
            return
        total = current = 0
        for tok, val, mode in run:
            if mode and current > 0 and (mode == "after_number" or mode == "plural"):
                current *= val
                if val >= 1000:
                    total += current
                    current = 0
            elif mode and current == 0 and val >= 1000:
                total += val
            else:
                current += val
        items.append({"value": total + current, "kind": "cardinal", "tokens": [t for t, _v, _m in run]})
        run.clear()

    for tok in tokenize(lang, text):
        if lang == "latin":
            rv = _roman_value(tok)
            if rv is not None:
                pending_connector.clear()
                run.append((tok, rv, ""))
                continue
        lid = ctx.lemmatizer.resolve(lang, tok) if ctx.lemmatizer is not None else None
        lem = lp.lemma(lid) if lid is not None else None
        key = lem.key if lem is not None else None
        hit = table.get(key) if key is not None else None
        if lid is None:
            fkey, ambiguous = _number_form(ctx, lang, tok)
            if fkey is not None and fkey in table and (not ambiguous or int(table[fkey][0]) in confirm_values):
                key, hit = fkey, table[fkey]
                fallback_tokens.append(tok)
        elif hit is not None and confirm_set and int(hit[0]) not in confirm_values:
            unconfirmed_tokens.append(tok)      # e.g. Hebrew shnei 'years of' read as 'two of' by the lemmatizer
            hit = None
        if hit is None:
            bare = greek_bare(tok) if lang == "greek" else latin_norm(tok) if lang == "latin" else hebrew_consonants(tok)
            if run and bare in _CONNECTORS.get(lang, set()):
                pending_connector.append(tok)
                continue
            flush()
            pending_connector.clear()
            continue
        value, kind = int(hit[0]), hit[1]
        if kind != "cardinal":
            flush()
            pending_connector.clear()
            items.append({"value": value, "kind": kind, "tokens": [tok]})
            continue
        mode = ""
        m = mults.get(key)
        if m == "after_number":
            mode = "after_number"
        elif m == "plural_only" and _is_plural_multiplier(lang, key, tok):
            mode = "plural"
        if lang == "hebrew" and key in dual and hebrew_pointed(tok).replace("\u05bc", "").endswith(_HEB_DUAL):
            value *= 2
            mode = ""
        joined = bool(pending_connector) or (lang == "hebrew" and hebrew_consonants(tok).startswith("\u05d5"))
        if run and not mode and not run[-1][2]:
            prev = run[-1][1]
            if _magnitude(value) == _magnitude(prev):
                flush()             # two units (or two tens...) never add up: 'seven years-of' is not 9
            elif value > prev and not joined and key not in _TEEN_TEN_KEYS:
                flush()             # 'one (bowl), thirty and a hundred (its weight)': a larger number that
                                    # follows without a connector starts a new number (Hebrew teens
                                    # 'two ten' = 12 use the teen form H6240, never H6235 'ten')
        pending_connector.clear()
        run.append((tok, value, mode))
    flush()
    values = sorted(x["value"] for x in items)
    return {"items": items, "values": values, "sum": sum(values), "fallback_tokens": fallback_tokens,
            "unconfirmed_tokens": unconfirmed_tokens, "label": HEURISTIC}


#: Values whose LONE difference gives the softer verdict ``differ_minor``: idiomatic 'one' / 'two' that one
#: language writes as a number word and another does not (Greek heis / Latin unus 'a certain', Hebrew
#: shneihem 'both (lit. the two of them)').
MINOR_NUMBER_VALUES: Tuple[int, ...] = (1, 2)
NUMBER_VERDICTS: Tuple[str, ...] = ("none", "match", "sum_match", "differ_minor", "differ", "undetermined")


def _compare_numbers(na: Mapping[str, Any], nb: Mapping[str, Any]) -> Dict[str, Any]:
    """Verdict on two number extractions (heuristic): ``none`` (no number either side), ``match`` (same
    multiset), ``sum_match`` (different items, same total), ``differ_minor`` (the ONLY difference is one
    value 1 or 2 on one side, ``MINOR_NUMBER_VALUES``), else ``differ``."""
    from collections import Counter
    ca, cb = Counter(na["values"]), Counter(nb["values"])
    only_a = sorted((ca - cb).elements())
    only_b = sorted((cb - ca).elements())
    if not ca and not cb:
        verdict = "none"
    elif not only_a and not only_b:
        verdict = "match"
    elif na["sum"] == nb["sum"]:
        verdict = "sum_match"
    elif len(only_a) + len(only_b) == 1 and (only_a + only_b)[0] in MINOR_NUMBER_VALUES:
        verdict = "differ_minor"
    else:
        verdict = "differ"
    return {"verdict": verdict, "status": "computed", "only_a": only_a, "only_b": only_b, "label": HEURISTIC,
            "minor_values": list(MINOR_NUMBER_VALUES)}


def _undetermined_numbers(reason: str) -> Dict[str, Any]:
    return {"verdict": "undetermined", "status": "undetermined", "reason": reason, "only_a": [], "only_b": [],
            "label": HEURISTIC, "minor_values": list(MINOR_NUMBER_VALUES)}


_NAME_SUBS = (("ph", "p"), ("th", "t"), ("ch", "k"), ("kh", "k"), ("sh", "s"), ("ts", "s"), ("tz", "s"),
              ("x", "ks"), ("c", "k"), ("q", "k"), ("j", "i"), ("y", "i"), ("w", "u"), ("v", "b"), ("f", "p"),
              ("z", "s"))


def name_key(translit: str) -> Tuple[str, str]:
    """(full key, consonant skeleton) of a transliterated name."""
    s = "".join(ch for ch in unicodedata.normalize("NFD", translit or "") if not unicodedata.combining(ch)).lower()
    s = re.sub(r"[^a-z]", "", s)
    for x, y in _NAME_SUBS:
        s = s.replace(x, y)
    s = s.replace("h", "")
    s = re.sub(r"(.)\1+", r"\1", s)
    skel = re.sub(r"[aeiou]", "", s)
    return s, skel


def name_similarity(t1: str, t2: str) -> float:
    """Mean of the difflib ratios of the full keys and of the consonant skeletons (0..1)."""
    f1, s1 = name_key(t1)
    f2, s2 = name_key(t2)
    if not f1 or not f2:
        return 0.0
    r_full = difflib.SequenceMatcher(None, f1, f2, autojunk=False).ratio()
    r_skel = difflib.SequenceMatcher(None, s1, s2, autojunk=False).ratio() if (s1 and s2) else r_full
    return round((r_full + r_skel) / 2.0, 4)


def _translit(ctx: CompareContext, lang: str, lid: int) -> str:
    lem = ctx.pack.lang(lang).lemma(lid)
    if lem is None:
        return ""
    if lem.translit:
        return lem.translit
    return latin_norm(lem.lemma) if lang == "latin" else lem.lemma


def _names(ctx: CompareContext, a: str, b: str, sa: Set[int], sb: Set[int]) -> Dict[str, Any]:
    thr = float(ctx.thresholds["name_similarity"])
    pa, pb = ctx.pack.lang(a), ctx.pack.lang(b)
    na = [i for i in sorted(sa) if pa.lemma(i) is not None and pa.lemma(i).pos == "PROPN"]
    nb = [i for i in sorted(sb) if pb.lemma(i) is not None and pb.lemma(i).pos == "PROPN"]
    scored = []
    for x in na:
        for y in nb:
            s = name_similarity(_translit(ctx, a, x), _translit(ctx, b, y))
            if s >= thr:
                scored.append((-s, x, y, s))
    scored.sort()
    used_a: Set[int] = set()
    used_b: Set[int] = set()
    matches = []
    for _neg, x, y, s in scored:
        if x in used_a or y in used_b:
            continue
        used_a.add(x)
        used_b.add(y)
        matches.append({"a_id": x, "a_lemma": pa.lemma(x).lemma, "a_translit": _translit(ctx, a, x),
                        "b_id": y, "b_lemma": pb.lemma(y).lemma, "b_translit": _translit(ctx, b, y), "score": s,
                        "bridged": y in ctx.bridge.partners(a, x, b)})

    def rest(lang: str, ids: List[int], used: Set[int], other: str, other_set: Set[int]) -> List[Dict[str, Any]]:
        out = []
        for i in ids:
            if i in used:
                continue
            info = _lemma_info(ctx, lang, i)
            info["translit"] = _translit(ctx, lang, i)
            info["bridge_partner_present"] = [_lemma_info(ctx, other, p)["lemma"]
                                              for p in ctx.bridge.partners_present(lang, i, other, other_set)]
            out.append(info)
        return out

    return {"matches": matches, "unmatched_a": rest(a, na, used_a, b, sb), "unmatched_b": rest(b, nb, used_b, a, sa),
            "threshold": thr, "label": HEURISTIC}


def book_median_ratio(ctx: CompareContext, slug: str, a: str, b: str) -> Optional[float]:
    """Median of (word tokens a / word tokens b) over the book's Saints verses where both texts are present
    and both languages are aligned (cached per context)."""
    key = (slug, pair_name(a, b))
    if key in ctx._medians:
        return ctx._medians[key]
    ratios: List[float] = []
    for row in mapping.book_rows(slug, opinions=ctx.opinions):
        if row.langs[a].status != STATUS_ALIGNED or row.langs[b].status != STATUS_ALIGNED:
            continue
        if row.langs[a].shared or row.langs[b].shared:
            continue                    # a reviewed shared verse: its text spans several Saints verses
        txt = mapping.row_texts(row, ctx.reader)
        if txt[a].status != STATUS_ALIGNED or txt[b].status != STATUS_ALIGNED:
            continue
        na = _token_count(a, " ".join(t for _r, t in txt[a].texts))
        nb = _token_count(b, " ".join(t for _r, t in txt[b].texts))
        if na and nb:
            ratios.append(na / nb)
    med = round(statistics.median(ratios), 4) if ratios else None
    ctx._medians[key] = med
    return med


def _length(ctx: CompareContext, slug: str, a: str, b: str, ta: str, tb: str) -> Dict[str, Any]:
    na, nb = _token_count(a, ta), _token_count(b, tb)
    ratio = round(na / nb, 4) if (na and nb) else None
    med = book_median_ratio(ctx, slug, a, b) if ratio is not None else None
    rel = round(ratio / med, 4) if (ratio is not None and med) else None
    th = ctx.thresholds["length_ratio"]
    outlier = rel is not None and (rel < float(th["low"]) or rel > float(th["high"]))
    return {"a_tokens": na, "b_tokens": nb, "ratio": ratio, "book_median": med, "relative": rel,
            "outlier": outlier, "thresholds": dict(th), "unit": "word tokens", "label": HEURISTIC}


def _pair_status(va: Mapping[str, Any], vb: Mapping[str, Any]) -> Tuple[str, str]:
    for st in (STATUS_MISSING_DATA, STATUS_MISSING_MATERIAL):
        bad = [v for v in (va, vb) if v["status"] == st]
        if bad:
            return st, "; ".join("%s: %s" % (v["lang"], v["reason"]) for v in bad)
    unc = [v for v in (va, vb) if v["status"] == STATUS_UNCERTAIN]
    if unc:
        return STATUS_UNCERTAIN, "; ".join("%s: %s" % (v["lang"], v["reason"]) for v in unc)
    return STATUS_ALIGNED, "both_aligned"


def _pair(ctx: CompareContext, slug: str, a: str, b: str, views: Mapping[str, Dict[str, Any]],
          sets: Mapping[str, Set[int]], numbers: Mapping[str, Dict[str, Any]]) -> Dict[str, Any]:
    """One language pair.  Without text on both sides every finding is None (the pair ``status`` says why).
    Lexical findings (coverage, unmatched / unbridgeable lemmas, names, numbers) need both lemma sets to stand
    for this verse (``lemma_scope`` ``verse``); the length ratio needs both texts to be this verse only
    (``text_scope`` ``verse``).  Otherwise the finding is ``undetermined`` with the reason (listed in
    ``undetermined``) -- never a 0 coverage, a plus / minus or a number difference computed against an empty,
    partial (secondary shared target) or enlarged (primary shared target) lemma set."""
    va, vb = views[a], views[b]
    status, reason = _pair_status(va, vb)
    name = pair_name(a, b)
    out: Dict[str, Any] = {"pair": name, "a": a, "b": b, "status": status, "reason": reason, "signals": [],
                           "undetermined": []}
    have_text = bool(va["text"]) and bool(vb["text"])
    if not have_text:
        out.update({"coverage": None, "unmatched": None, "unbridgeable": None, "numbers": None, "names": None,
                    "length": None})
        return out
    lex_problem = _scope_problem((va, vb), "lemma_scope")
    text_problem = _scope_problem((va, vb), "text_scope")
    if lex_problem is None:
        cov = _coverage(ctx, a, b, sets[a], sets[b])
        cov["coverage"]["status"] = "computed"
        out.update(cov)
        th = ctx.thresholds["low_lexical_coverage"]
        c = cov["coverage"]
        limit = th.get(name)
        enough = (c["a_to_b"]["bridgeable"] >= int(th["min_bridgeable"])
                  and c["b_to_a"]["bridgeable"] >= int(th["min_bridgeable"]))
        if c["value"] is not None and limit is not None and enough and c["value"] < float(limit):
            out["signals"].append({"signal": "low_lexical_coverage", "status": STATUS_UNCERTAIN, "value": c["value"],
                                   "threshold": float(limit), "min_bridgeable": int(th["min_bridgeable"]),
                                   "label": HEURISTIC})
            if out["status"] == STATUS_ALIGNED:
                out["status"], out["reason"] = STATUS_UNCERTAIN, "low_lexical_coverage"
        out["numbers"] = _compare_numbers(numbers[a], numbers[b])
        out["names"] = _names(ctx, a, b, sets[a], sets[b])
        out["names"]["status"] = "computed"
    else:
        out["coverage"] = {"status": "undetermined", "reason": lex_problem, "value": None, "a_to_b": None,
                           "b_to_a": None, "label": STATISTICAL}
        out["unmatched"] = None
        out["unbridgeable"] = None
        out["numbers"] = _undetermined_numbers(lex_problem)
        out["names"] = {"status": "undetermined", "reason": lex_problem, "matches": [], "unmatched_a": [],
                        "unmatched_b": [], "threshold": float(ctx.thresholds["name_similarity"]), "label": HEURISTIC}
        for finding in ("coverage", "unmatched", "names", "numbers"):
            out["undetermined"].append({"finding": finding, "reason": lex_problem})
    verdict = out["numbers"]["verdict"]
    if verdict in ("differ", "differ_minor", "sum_match"):
        sig = {"signal": "numbers_" + verdict, "status": "info", "label": HEURISTIC}
        if verdict == "differ_minor":
            sig["note"] = ("the only difference is a lone %s (idiomatic 'a certain' / 'both' and the like)"
                           % " or ".join(str(x) for x in MINOR_NUMBER_VALUES))
        out["signals"].append(sig)
    if text_problem is None:
        out["length"] = _length(ctx, slug, a, b, va["text"], vb["text"])
        out["length"]["status"] = "computed"
        if out["length"]["outlier"]:
            out["signals"].append({"signal": "length_ratio_outlier", "status": "info",
                                   "value": out["length"]["relative"], "thresholds": out["length"]["thresholds"],
                                   "label": HEURISTIC})
    else:
        th = dict(ctx.thresholds["length_ratio"])
        out["length"] = {"status": "undetermined", "reason": text_problem, "a_tokens": None, "b_tokens": None,
                         "ratio": None, "book_median": None, "relative": None, "outlier": False, "thresholds": th,
                         "unit": "word tokens", "label": HEURISTIC}
        out["undetermined"].append({"finding": "length", "reason": text_problem})
    return out


# ---------------------------------------------------------------------------------------------------
# Which side the Latin follows
# ---------------------------------------------------------------------------------------------------

def _latin_follows(ctx: CompareContext, views: Mapping[str, Dict[str, Any]], sets: Mapping[str, Set[int]],
                   pairs: Mapping[str, Dict[str, Any]]) -> Dict[str, Any]:
    """Rules (heuristic).  Greek plus g: a Greek lemma with Hebrew partners none of which is in the verse's
    Hebrew set; Hebrew plus h: the reverse.  For an item x of side S (other side O) with Latin partners of x
    present ``Lx``:

    * ``Lx`` non-empty: ``both`` when every lemma of ``Lx`` also has a partner present on side O (the Latin word
      is explained either way), else ``S``;
    * ``Lx`` empty: ``neither`` when O has pluses too and the Latin has the equivalent of none of them (a
      substitution where the Latin goes its own way, or bridge gaps), else ``O`` (the Latin lacks it like O);
    * an item without any Latin partner in the bridge is ``undetermined`` (excluded from the summary).

    Summary: ``no_divergence``; ``greek`` / ``hebrew`` when the items point one way (``both`` items allowed);
    ``both`` / ``neither`` when all items say so; ``mixed`` otherwise; ``undetermined`` when no item could be
    judged.

    Required streams: the Greek, Hebrew AND Latin lemma sets must all stand for this Saints verse
    (``lemma_scope`` ``verse``).  When one is missing -- no text in that language here (NT / Tobit Hebrew,
    missing material), no pack for the language, no lemma filed for the verse -- or is a shared source verse's
    secondary target (Latin Num 27:3 -> Saints 27:3-4: on Saints 27:4 the Latin words are filed under 27:3)
    or its enlarged primary target, the verse is ``status`` ``undetermined`` with the ``reason`` and one
    ``streams`` entry per failing language (``cause``: missing_text / missing_pack_stream / no_lemmas_filed /
    secondary_shared_target / primary_shared_target), never ``neither`` / a plus computed against an empty or
    partial set.
    """
    base: Dict[str, Any] = {"label": HEURISTIC, "items": [], "summary": None}
    streams = []
    for lang in ("greek", "hebrew", "latin"):
        v = views[lang]
        scope = v.get("lemma_scope")
        if scope == SCOPE_VERSE:
            continue
        if scope == SCOPE_UNAVAILABLE:
            cause = "missing_text" if not v["text"] else "missing_pack_stream"
        else:
            cause = {SCOPE_EMPTY: "no_lemmas_filed", SCOPE_PARTIAL: "secondary_shared_target",
                     SCOPE_SUPERSET: "primary_shared_target"}.get(scope, str(scope))
        streams.append({"lang": lang, "cause": cause, "lemma_scope": scope, "pack_filing": v.get("pack_filing"),
                        "status": v["status"], "reason": v.get("lemma_scope_reason") or v["reason"]})
    if streams:
        reason = "; ".join("%s: %s" % (s["lang"], s["reason"]) for s in streams)
        base.update({"status": "undetermined", "reason": reason, "streams": streams,
                     "summary": {"verdict": "undetermined", "counts": {}, "reason": reason}})
        return base
    pg = pairs["heb-grc"]
    if not pg.get("unmatched"):
        reason = (pg.get("coverage") or {}).get("reason") or "no lexical comparison of Greek and Hebrew"
        base.update({"status": "undetermined", "reason": reason, "streams": [],
                     "summary": {"verdict": "undetermined", "counts": {}, "reason": reason}})
        return base
    hebrew_plus = [x["id"] for x in pg["unmatched"]["a"]]
    greek_plus = [x["id"] for x in pg["unmatched"]["b"]]
    S = {"greek": sets["greek"], "hebrew": sets["hebrew"], "latin": sets["latin"]}

    def latin_has(lang: str, x: int) -> Tuple[bool, List[int]]:
        parts = ctx.bridge.partners(lang, x, "latin")
        return bool(parts), sorted(parts & S["latin"])

    plus = {"greek": greek_plus, "hebrew": hebrew_plus}
    has_other_latin = {side: any(latin_has(side, y)[1] for y in plus[side]) for side in plus}
    items = []
    for side, other in (("greek", "hebrew"), ("hebrew", "greek")):
        for x in plus[side]:
            bridgeable, lx = latin_has(side, x)
            info = _lemma_info(ctx, side, x)
            info["side"] = side + "_plus"
            info["latin_partners_present"] = [_lemma_info(ctx, "latin", i)["lemma"] for i in lx]
            if not bridgeable:
                verdict = "undetermined"
            elif lx:
                explained = all(ctx.bridge.partners("latin", i, other) & S[other] for i in lx)
                verdict = "both" if explained else side
            elif plus[other] and not has_other_latin[other]:
                verdict = "neither"
            else:
                verdict = other
            info["verdict"] = verdict
            items.append(info)
    counts: Dict[str, int] = {}
    for it in items:
        counts[it["verdict"]] = counts.get(it["verdict"], 0) + 1
    judged = {k for k in counts if k != "undetermined"}
    if not items:
        summ = "no_divergence"
    elif not judged:
        summ = "undetermined"
    elif judged == {"both"}:
        summ = "both"
    elif judged == {"neither"}:
        summ = "neither"
    elif judged <= {"greek", "both"}:
        summ = "greek"
    elif judged <= {"hebrew", "both"}:
        summ = "hebrew"
    else:
        summ = "mixed"
    summary: Dict[str, Any] = {"verdict": summ, "counts": dict(sorted(counts.items()))}
    if summ == "undetermined":
        summary["reason"] = "no divergent lemma has a Latin partner in the bridge"
    base.update({"status": "computed", "reason": "ok", "items": items, "streams": [], "summary": summary})
    return base


# ---------------------------------------------------------------------------------------------------
# Greek apparatus units with Hebrew / Latin support
# ---------------------------------------------------------------------------------------------------

def _support(ctx: CompareContext, lemmas: Sequence[int], target: str, tset: Set[int],
              available: Union[bool, Tuple[str, str]]) -> Dict[str, Any]:
    """Support of Greek lemmas in ``target``'s lemma set.  ``available``: True, or ``(status, reason)`` with
    status ``not_available`` (no text / pack for ``target``) or ``undetermined`` (the set does not stand for
    this verse: empty, a secondary or primary shared target)."""
    if available is not True:
        st, why = available if isinstance(available, tuple) else ("not_available", "")
        return {"status": st, "reason": why, "supported": [], "unsupported": [], "unbridgeable": [], "score": None}
    sup, unsup, unb = [], [], []
    for x in lemmas:
        parts = ctx.bridge.partners("greek", x, target)
        name = _lemma_info(ctx, "greek", x)["lemma"]
        if not parts:
            unb.append(name)
        elif parts & tset:
            sup.append({"lemma": name, "partners": [_lemma_info(ctx, target, p)["lemma"] for p in sorted(parts & tset)]})
        else:
            unsup.append(name)
    n = len(sup) + len(unsup)
    return {"status": "computed", "supported": sup, "unsupported": unsup, "unbridgeable": unb,
            "score": round(len(sup) / n, 4) if n else None}


#: ``units[*]['lexical_relation']`` of a Greek apparatus unit (``lexical_relation``).
LEX_SAME = "same"
LEX_DIFFERENT = "different"
LEX_UNDETERMINED = "undetermined"
LEXICAL_RELATIONS = (LEX_SAME, LEX_DIFFERENT, LEX_UNDETERMINED)
LEXICAL_BASIS = ("resolved content lemmas of the readings shown, counted with repeats (lemmatize.Lemmatizer, "
                 "statistical; a reading 'raw (= expansion)' is compared as its expansion; a token unresolved in "
                 "one reading takes the lemma its same bare spelling resolves to in another reading, also a "
                 "function-word form such as ην for ἦν (then only with no accent and the same breathing, if any: "
                 "ἤ is not ᾖ, ἀλλά not ἄλλα, nor is the proclitic εἰ εἶ), but a function-word "
                 "form, or a token whose own reading already has that spelling with that lemma, only up to the "
                 "number of times another reading has it); function words "
                 "(lemmatize.GREEK_FUNCTION_FORMS, judged by form with lemmatize.is_greek_function_token, resolved "
                 "or not) are not content words, negations are; a lemma that a reading lacks where it has an "
                 "unresolved word with the same orthographic key (lemmatize.greek_ortho_key, double lambda / nu "
                 "kept), a function word with the same letters (ἐν for ἕν), adjacent words that join to it (προ "
                 "τον for πρῶτον), or, as a whole reading, an unmarked, unresolved preposition alone that begins "
                 "it or differs from it by one letter (προ for προφάσει, ανα for ἕνα), is not counted as a "
                 "difference (undetermined)")

#: ``lexical_relation`` pairs a resolved word with an unresolved word of another reading when their
#: orthographic keys are equal (``lemmatize.greek_ortho_key`` with ``keep_double_liquids``: λλ / νν stay apart
#: from λ / ν, AGENTS.md rule 16), or with a resolved function word spelt with the same letters (ἐν / ἕν).
#: Such a pair never makes two readings ``same``: the key also merges different words (ἔστη / ἐστί), so a
#: difference explained only by pairs is ``undetermined``.
LEXICAL_ORTHO_KEEP_DOUBLE_LIQUIDS = True


def _ortho_key(token: str) -> str:
    return greek_ortho_key(token, keep_double_liquids=LEXICAL_ORTHO_KEEP_DOUBLE_LIQUIDS)


_BREATHINGS = {"\u0313": "smooth", "\u0314": "rough"}


def _breathing(token: str) -> Optional[str]:
    """``smooth`` / ``rough`` (the first breathing mark of ``token``), or None when it has none (an unmarked
    transcription)."""
    return next((_BREATHINGS[ch] for ch in unicodedata.normalize("NFD", token) if ch in _BREATHINGS), None)


#: acute and grave are one accent here (a grave is an acute before another word), the circumflex another
_ACCENTS = {"\u0301": "acute", "\u0300": "acute", "\u0342": "circumflex"}


def _accent(token: str) -> Optional[str]:
    """``acute`` (acute or grave) / ``circumflex`` (the first accent mark of ``token``), or None when it has none
    (a proclitic such as ``εἰ``, or a transcription with breathings only, ``ἠ``)."""
    return next((_ACCENTS[ch] for ch in unicodedata.normalize("NFD", token) if ch in _ACCENTS), None)


#: The proclitic function words as an accented text writes them: a breathing, if any, and no accent.  So written,
#: such a form is that proclitic (``εἰ`` 'if'), never the content word with its letters (``εἶ`` 'you are').
_GREEK_PROCLITICS = frozenset(unicodedata.normalize("NFC", w) for w in "ὁ ἡ οἱ αἱ ἐν εἰς ἐς ἐκ ἐξ εἰ ὡς".split())


def _function_form_may_borrow(token: str, reading: Sequence[str]) -> bool:
    """Whether an unresolved function-word form of ``reading`` may take the lemma of a content word with its letters
    in another reading (``lexical_relation`` step 2): only when it has no accent.  An accent the editor wrote is
    evidence, its place too: an accented function form is not the content word that shares its letters, whatever
    accent that word has (``ἤ`` 'or' is not ``ᾖ``, ``ἀλλά`` 'but' not ``ἄλλα`` 'other things', ``διά`` not
    ``Δία``, ``ἄρα`` not ``ἀρά``; a function form accented exactly as the content word is that content word,
    ``GREEK_FUNCTION_HOMOGRAPHS``).  A missing accent is evidence where the text writes breathings: a proclitic
    with its breathing (``_GREEK_PROCLITICS``: ``εἰ`` 'if', also alone, not ``εἶ``) was written so by the editor,
    and so was any form with a breathing but no accent in a reading with another accented word (``ἠ`` beside
    ``ἐκεῖ`` gives at most the same letters as ``ᾖ``).  Otherwise, in an unaccented transcription (``ην``,
    ``ει``) or alone without a proclitic's spelling (``ἠ``), it is no evidence and the form may borrow."""
    if _accent(token) is not None:
        return False
    if _breathing(token) is None:
        return True
    if unicodedata.normalize("NFC", token).lower() in _GREEK_PROCLITICS:
        return False
    return not any(_accent(u) is not None for u in reading if u != token)


#: ``lexical_relation`` step 4, besides equal keys: up to this many adjacent words of one reading may join to a word
#: of another (a word division of a transcription: ``προ τον`` for ``πρῶτον``, Luke 12:1; of an editor, with the
#: same letters: ``ἵνα τί`` for ``ἱνατί``).
LEXICAL_DIVISION_MAX_WORDS = 3
#: ... and a reading that is one unmarked, unresolved preposition alone (``_lone_fragment``) whose
#: orthographic key has at least this many letters may be a fragment of a word whose key it begins (``προ`` for
#: ``προφάσει``, Luke 20:47, where the next unit of that witness begins ``φασει``) or a slip of one letter (``ανα``
#: for ``ἕνα``, Acts 1:24).
LEXICAL_NEAR_MIN_LETTERS = 3
#: Bare forms of the eighteen proper prepositions, elided forms included (all in ``GREEK_FUNCTION_FORMS``): the
#: words a compound begins with, so the ones a transcription's word division or a unit boundary leaves alone.
LEXICAL_FRAGMENT_FORMS = frozenset(greek_bare(w) for w in """
ἀνά ἀντί ἀντ ἀπό ἀπ ἀφ διά δι εἰς ἐκ ἐξ ἐν ἐπί ἐπ ἐφ κατά κατ καθ μετά μετ μεθ παρά παρ περί πρό πρός σύν
ὑπέρ ὑπό ὑπ ὑφ ἀμφί""".split())


def _lone_fragment(seq: Sequence[Tuple[str, str, bool]]) -> bool:
    """Whether a reading (``seq`` as in ``_pair_occurrence``) is one unresolved preposition alone
    (``LEXICAL_FRAGMENT_FORMS``) written with no accent and no breathing, as a transcription writes it (an editor
    writes ``ἐν``, ``ἀνά``): more often a fragment, cut by the unit's boundary, or a slip, than a reading in its
    own right.  A difference that rests on it is never confirmed (``lexical_relation`` step 5: ``ανα`` against
    ``Ἅγια``, Heb 9:3), and a close spelling pairs with it (``near_spelling``)."""
    if len(seq) != 1:
        return False
    t, kind, resolved = seq[0]
    return (kind == "function" and not resolved and _accent(t) is None and _breathing(t) is None
            and greek_bare(t) in LEXICAL_FRAGMENT_FORMS)


def _one_edit(a: str, b: str) -> bool:
    """Whether ``a`` and ``b`` differ by at most one letter replaced, added or dropped."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i:] == b[i + 1:] if len(a) < len(b) else a[i + 1:] == b[i + 1:]


def _pair_occurrence(mine: Sequence[str], seq: Sequence[Tuple[str, str, bool]],
                     free: Sequence[Tuple[int, str, str]], used: Set[int],
                     shared: Set[int] = frozenset()) -> Optional[Tuple[List[int], str, str]]:
    """``lexical_relation`` step 4 for one missing occurrence of a lemma: (positions in the other reading, the token
    of ``mine`` matched, basis), or None.  ``mine``: the tokens with that lemma in the reading that has it more
    often; ``seq``: the other reading's tokens as (token, kind, resolved), kind ``content`` (a resolved content
    word: never paired), ``unresolved`` (content), ``function`` or ``other``; ``free``: (position, ``key`` /
    ``bare``, key) of its unresolved content words and function words, in that order; ``used``: positions already
    paired; ``shared``: positions whose word the reading that has the lemma also has (the same bare form, counted
    once each): such a word answers to that one and joins no word division (``ὡς ἡ`` against ``ὡσεὶ ἡ``: the
    article is in both).  Tried in turn:

    * ``orthographic_key``: an unresolved content word with the same orthographic key (``ιεσσε`` / ``Ἰεσσαί``);
    * ``same_letters``: a function word with the same letters (bare form; ``ἐν`` / ``ἕν``);
    * ``word_division``: 2 to ``LEXICAL_DIVISION_MAX_WORDS`` adjacent unresolved or function words that join to
      the token: unaccented (a transcription's) on the orthographic key (``προ τον`` / ``πρῶτον``), with an
      accent or a breathing (an editor's) only with the same letters (bare form: ``ἵνα τί`` / ``ἱνατί``,
      ``ὡς εἰ`` / ``ὡσεὶ``; not ``ὡς ἡ`` / ``ὡσεὶ``, nor ``μαίνεσθαι ὡς`` / ``Μενεσθέως``, readings in their own
      right);
    * ``near_spelling``: the other reading is one unresolved preposition alone with no accent and no breathing
      (``_lone_fragment``, a transcription's) whose orthographic key has at least
      ``LEXICAL_NEAR_MIN_LETTERS`` letters and begins the token's key or differs from it by one letter (``προ`` /
      ``προφάσει``, ``ανα`` / ``ἕνα``): read as a preposition it would confirm a difference that may be a fragment
      or a slip of the pen.  Not an accented preposition (the editor's reading), not one with other words in its
      reading, not another function word: ``ουτος`` / ``οὕτως``, ``οτι`` / ``ἔτι``, ``της`` / ``γῆς`` stay
      differences, as transcribed.

    Each sets the occurrence aside (``undetermined``, never ``same``)."""
    match = {"key": {_ortho_key(t): t for t in mine}, "bare": {greek_bare(t): t for t in mine}}
    for x, how, key in free:
        if x not in used and key in match[how]:
            return [x], match[how][key], "orthographic_key" if how == "key" else "same_letters"
    keys = [(t, _ortho_key(t)) for t in mine]
    for size in range(2, LEXICAL_DIVISION_MAX_WORDS + 1):
        for start in range(len(seq) - size + 1):
            xs = list(range(start, start + size))
            if any(x in used or x in shared or seq[x][1] not in ("unresolved", "function") for x in xs):
                continue
            run = "".join(seq[x][0] for x in xs)
            if any(_accent(seq[x][0]) or _breathing(seq[x][0]) for x in xs):   # an editor's: the same letters
                tok = next((t for t in mine if greek_bare(t) and greek_bare(t) == greek_bare(run)), None)
            else:                                                     # a transcription's: the same key
                tok = next((t for t, k in keys if k and k == _ortho_key(run)), None)
            if tok is not None:
                return xs, tok, "word_division"
    if _lone_fragment(seq) and 0 not in used and 0 not in shared:
        f = _ortho_key(seq[0][0])
        if len(f) >= LEXICAL_NEAR_MIN_LETTERS:
            tok = next((u for u, k in keys
                        if len(k) >= LEXICAL_NEAR_MIN_LETTERS and (k.startswith(f) or _one_edit(f, k))), None)
            if tok is not None:
                return [0], tok, "near_spelling"
    return None


def lexical_relation(readings: Sequence[Sequence[Tuple[str, Optional[int]]]]) -> Dict[str, Any]:
    """The lexical relation of the readings of one apparatus unit (field contract of the build spec).

    ``readings``: per reading its Greek tokens with the lemma id each resolves to (None = unresolved), e.g.
    ``[(t, lemmatizer.resolve('greek', t)) for t in tokenize('greek', text)]`` (an omission has no token).

    1. Function words: a token that is a function word by its form (``is_greek_function_token``: the bare form
       of the article, pronouns, conjunctions, particles and prepositions of ``GREEK_FUNCTION_FORMS``, except
       the content words with those letters listed in ``GREEK_FUNCTION_HOMOGRAPHS``, ``ἦν`` 'was', ``ἕν``
       'one' ...) is never content, whether it resolved or not (``ἐν`` resolves to the pack's preposition);
       negations are content.  Its bare form goes to the reading's function words, its lemma, if any, to
       ``function_lemma_ids``.
    2. Same spelling: an unresolved token takes the lemma that a content token with the same bare form
       (``greek_bare``) resolves to in ANOTHER reading of the unit, when that form resolves to one lemma only in
       the unit (``spelling_resolved``: the token, its lemma id and the reading it came from).  A token never
       takes a lemma from its own reading only (``ᾔδει Ἤδει`` against ``γῆ``: ``Ἤδει`` stays unresolved), and
       when its own reading already has that spelling with that lemma, only while its reading has it fewer times
       than some other reading has it (``ὄρος ὅρος`` against ``ὄρος``: ``ὅρος`` stays unresolved content, not a
       second 'mountain').
       This also holds for a token that step 1 would call a function word: it then has the letters of a
       content word of ``GREEK_FUNCTION_HOMOGRAPHS`` (``ἠ`` against ``ᾖ``, the unaccented ``ην`` against
       ``ἦν``: accents and iota subscript are editorial) and counts as that content word, but only (a) when it
       has no accent (``_function_form_may_borrow``: an accent the editor wrote is evidence, its place too, so
       ``ἤ`` 'or' is not ``ᾖ`` and ``ἀλλά`` 'but' not ``ἄλλα``; a missing one is evidence where the text writes
       breathings: the proclitic ``εἰ`` 'if', so written, is not ``εἶ``, also alone, and a breathed, unaccented
       form in a reading with another accented word was written so by the editor; an unaccented transcription's
       ``ην`` / ``ει``, or a lone ``ἠ``, still may) and no breathing or the breathing of that content word (``ἡ``,
       rough, is not ``ᾖ``, smooth), and (b)
       while its reading has that spelling with that lemma fewer times than some other reading has it, the
       content tokens of step 2 counted first: in ``εἶ εἰ`` against ``εἶ`` the ``εἰ`` is 'if', a function word,
       not a second 'you are'.  A function word that resolved never lends or takes a lemma this way.
    3. Per reading the resolved content lemmas COUNTED WITH REPEATS (``lemma_counts``; ``lemma_ids`` = the
       distinct ids) and the unresolved content tokens (``unresolved_content``).
    4. Orthographic pairs: where a lemma occurs more often in reading a than in reading b, an unresolved
       content token of b whose orthographic key (``greek_ortho_key``, λλ / νν kept apart) equals that of a
       token of a with that lemma may be the same word spelt differently (``Ἰεσσαί`` / ``ιεσσε``), or another
       word (``ἔστη`` / ``εστι``); so may a function word of b with the same letters (bare form) as that token
       of a, which is then one of ``GREEK_FUNCTION_HOMOGRAPHS``: ``ἐν`` against ``ἕν``; so may 2 or 3 adjacent
       unresolved or function words of b whose joined orthographic key is that token's (a word division of a
       transcription: ``προ τον`` against ``πρῶτον``, Luke 12:1; words with an accent or a breathing, an
       editor's, only with the same letters: ``ἵνα τί`` against ``ἱνατί``), not counting a word that a has too;
       and so may a reading b that is one unmarked, unresolved preposition alone (a transcription's) whose
       orthographic key, of 3 letters or more, begins that token's or differs from it by one letter (a fragment
       or a slip: ``προ`` against ``προφάσει``, Luke 20:47; ``ανα`` against ``ἕνα``, Acts 1:24), which would
       otherwise confirm the difference as a preposition (``_pair_occurrence``).
       Each such pair (one token or run of b per missing occurrence; ``basis``: ``orthographic_key``,
       ``same_letters``, ``word_division`` or ``near_spelling``) sets that occurrence aside
       (``orthographic_pairs``).  Two content words that both resolved are never paired.
    5. ``relation``:

       * ``different`` -- a lemma occurs more often in one reading than in another and no orthographic pair
         sets that aside: a lemma one reading lacks, or a repeat one reading lacks (``μάχαιρα`` /
         ``μάχαιρα μάχαιρα``); ``difference_confirmed`` is True when the reading that lacks it has no
         unresolved content token (the difference cannot be an artefact of an unresolved word) and is not one
         unmarked, unresolved preposition alone (``_lone_fragment``: ``ανα`` against ``Ἅγια``, a fragment or a
         slip more often than a reading), else False;
       * ``undetermined`` -- every difference of lemma counts is set aside by orthographic pairs, or the counts
         are equal but some reading has an unresolved content token not spelt alike (bare form, as often) in
         every reading: it could hide a difference (``undetermined_tokens`` per reading);
       * ``same`` -- the lemma counts are equal and no reading has an unresolved content token, except tokens
         spelt alike (bare form) as often in EVERY reading, which cannot hide a difference between them.

    ``function_words_differ``: the readings' function words differ (article, pronoun, preposition,
    conjunction...): not a lexical difference under this contract, reported so that ``same`` is not read as
    "identical readings".  Independent of the exclusive-lemma display (``distinct_lemmas``)."""
    n = len(readings)
    toks: List[List[Tuple[str, str, Optional[int], bool]]] = [
        [(t, greek_bare(t), i, is_greek_function_token(t)) for t, i in r] for r in readings]
    # step 2, same spelling: the content tokens that resolved, by bare form -> {lemma id: [(reading, token)]}
    by_key: Dict[str, Dict[int, List[Tuple[int, str]]]] = {}
    for k, r in enumerate(toks):
        for t, key, lid, func_word in r:
            if lid is not None and key and not func_word:
                by_key.setdefault(key, {}).setdefault(int(lid), []).append((k, t))

    def lender(k: int, key: str, breathing: Optional[str] = None) -> Optional[Tuple[int, int]]:
        """(lemma id, reading) for a token of reading ``k``: ``key`` resolves to one lemma in the unit and
        another reading has it (with ``breathing``, when given)."""
        lids = by_key.get(key)
        if not lids or len(lids) != 1:
            return None
        (lid, srcs), = lids.items()
        js = [j for j, tok in srcs if j != k and (breathing is None or _breathing(tok) == breathing)]
        return (lid, min(js)) if js else None

    lemma_of = [[lid for _t, _key, lid, _f in r] for r in toks]
    lent: List[Dict[int, int]] = [{} for _ in toks]           # token position -> reading it took its lemma from
    # per reading, how often each spelling that resolves to one lemma in the unit resolved to it directly
    direct = [Counter() for _ in toks]
    for key, lids in by_key.items():
        if len(lids) == 1:
            for j, _tok in next(iter(lids.values())):
                direct[j][key] += 1
    held = [Counter(d) for d in direct]
    for k, r in enumerate(toks):                              # content-form tokens first
        for x, (_t, key, lid, func_word) in enumerate(r):
            got = lender(k, key) if lid is None and not func_word else None
            if got is None:
                continue
            # a reading that already has the spelling with that lemma lends no more of it to itself than another
            # reading has (ὄρος ὅρος against ὄρος: ὅρος, 'boundary', is not a second 'mountain')
            if direct[k][key] and held[k][key] >= max((direct[j][key] for j in range(n) if j != k), default=0):
                continue
            lemma_of[k][x], lent[k][x] = got
            held[k][key] += 1
    # per reading, how often each spelling counts as content with the lemma it has in the unit
    have = [Counter(key for x, (_t, key, _l, func_word) in enumerate(r)
                    if not func_word and key in by_key and lemma_of[k][x] in by_key[key])
            for k, r in enumerate(toks)]
    content_have = [Counter(h) for h in have]                 # the bound: other readings' content counts
    for k, r in enumerate(toks):                              # then function-word forms, never above another reading
        for x, (t, key, lid, func_word) in enumerate(r):
            if lid is not None or not func_word or not _function_form_may_borrow(t, [u[0] for u in r]):
                continue
            got = lender(k, key, _breathing(t))
            if got is not None and have[k][key] < max((content_have[j][key] for j in range(n) if j != k), default=0):
                lemma_of[k][x], lent[k][x] = got
                have[k][key] += 1
    per: List[Dict[str, Any]] = []
    for k, r in enumerate(toks):
        counts: Dict[int, int] = {}
        lemma_tokens: Dict[int, List[str]] = {}
        spelled: List[Dict[str, Any]] = []
        unresolved: List[str] = []
        content_un: Dict[str, List[str]] = {}
        func: List[str] = []
        func_ids: Set[int] = set()
        func_tokens: List[str] = []
        seq: List[Tuple[str, str, bool]] = []    # per position (token, kind, resolved) for step 4
        un_pos: Dict[str, List[int]] = {}
        for x, (t, key, lid, func_word) in enumerate(r):
            if x in lent[k]:
                lid = lemma_of[k][x]
                spelled.append({"token": t, "lemma_id": lid, "from_reading": lent[k][x]})
                func_word = False                   # the letters of a content word of another reading
            if func_word:
                func.append(key)
                func_tokens.append(t)
                seq.append((t, "function", lid is not None))
                if lid is None:
                    unresolved.append(t)
                else:
                    func_ids.add(int(lid))
                continue
            if lid is not None:
                counts[int(lid)] = counts.get(int(lid), 0) + 1
                lemma_tokens.setdefault(int(lid), []).append(t)
                seq.append((t, "content", True))
                continue
            unresolved.append(t)
            seq.append((t, "unresolved" if key else "other", False))
            if key:
                content_un.setdefault(key, []).append(t)
                un_pos.setdefault(key, []).append(x)
        per.append({"lemma_ids": set(counts), "lemma_counts": counts, "function_lemma_ids": sorted(func_ids),
                    "spelling_resolved": spelled, "unresolved": unresolved,
                    "unresolved_content": [t for ts in content_un.values() for t in ts], "_ukeys": content_un,
                    "_tokens": lemma_tokens, "_func": sorted(func), "_func_tokens": func_tokens, "_seq": seq,
                    "_un_pos": [x for xs in un_pos.values() for x in xs]})
    out: Dict[str, Any] = {"relation": LEX_SAME, "reason": "", "difference_confirmed": None,
                           "undetermined_tokens": [], "function_words_differ": False, "orthographic_pairs": [],
                           "readings": per}
    if n:
        out["function_words_differ"] = any(p["_func"] != per[0]["_func"] for p in per[1:])
    excess_any = unexplained = confirmed = fragment = False
    pairs: List[Dict[str, Any]] = []
    for a in range(n):
        for b in range(n):
            if a == b:
                continue
            have = per[b]["lemma_counts"]
            excess = {lid: c - have.get(lid, 0) for lid, c in per[a]["lemma_counts"].items() if c > have.get(lid, 0)}
            if not excess:
                continue
            excess_any = True
            # an unresolved content token is matched on its orthographic key, a function word on its bare form
            # (the same letters: only a homograph of a function word can match it); then adjacent words that join
            # to it, then a lone unmarked preposition that may be a fragment or a slip of it (_pair_occurrence)
            seq = per[b]["_seq"]
            free = ([(x, "key", _ortho_key(seq[x][0])) for x in per[b]["_un_pos"]]
                    + [(x, "bare", greek_bare(t)) for x, (t, kind, _r) in enumerate(seq) if kind == "function"])
            used: Set[int] = set()
            avail = Counter(key for _t, key, _l, _f in toks[a])
            shared: Set[int] = set()
            for x, (t, _kind, _r) in enumerate(seq):
                if avail[greek_bare(t)] > 0:
                    avail[greek_bare(t)] -= 1
                    shared.add(x)
            left = 0
            for lid in sorted(excess):
                for _ in range(excess[lid]):
                    hit = _pair_occurrence(per[a]["_tokens"][lid], seq, free, used, shared)
                    if hit is None:
                        left += 1
                        continue
                    xs, tok, basis = hit
                    used.update(xs)
                    pairs.append({"reading": a, "token": tok, "lemma_id": lid, "other_reading": b,
                                  "other_token": " ".join(seq[x][0] for x in xs), "basis": basis})
            if left:
                unexplained = True
                # confirmed only where the reading that lacks it has no unresolved content token and is not one
                # unmarked, unresolved preposition alone (a fragment or a slip: ανα for Ἅγια, Heb 9:3)
                confirmed = confirmed or not (per[b]["_ukeys"] or _lone_fragment(seq))
                fragment = fragment or (not per[b]["_ukeys"] and _lone_fragment(seq))
    out["orthographic_pairs"] = pairs
    if unexplained:
        same_sets = all(p["lemma_ids"] == per[0]["lemma_ids"] for p in per[1:])
        out.update({"relation": LEX_DIFFERENT, "difference_confirmed": confirmed,
                    "reason": ("the readings' resolved content-lemma sets differ" if not same_sets else
                               "the readings have the same resolved content lemmas, but one occurs more often in "
                               "one reading (a repeated word)") + (
                        "" if confirmed else "; every reading that lacks a lemma of another has unresolved content "
                                             "tokens" + (", or is one unmarked preposition alone (perhaps a "
                                                         "fragment)" if fragment else "")
                        + ", which might hold it (difference not confirmed)")})
    else:
        # unresolved content spellings found as often in every reading cannot hide a difference between them
        common = set.intersection(*[set(p["_ukeys"]) for p in per]) if n else set()
        common = {key for key in common if len({len(p["_ukeys"][key]) for p in per}) == 1}
        left_toks = [[t for key, ts in p["_ukeys"].items() if key not in common for t in ts] for p in per]
        if excess_any or any(left_toks):
            out["relation"] = LEX_UNDETERMINED
            out["undetermined_tokens"] = [{"reading": k, "tokens": ts} for k, ts in enumerate(left_toks) if ts]
        if excess_any:
            # the wording of round 3 unless a word division or a lone preposition is among the pairs
            bases = {x["basis"] for x in pairs}
            ways = ["an unresolved word with the same orthographic key", "a function word with the same letters"]
            if "word_division" in bases:
                ways.append("words that join to it")
            if "near_spelling" in bases:
                ways.append("an unmarked preposition alone that begins it or differs from it by one letter")
            out["reason"] = ("the resolved content lemmas differ only where the reading that lacks one has "
                             + ", ".join(ways[:-1]) + ", or " + ways[-1] + ", which may be the same word "
                             + ("spelt or accented differently" if len(ways) == 2 else
                                "spelt, accented or divided differently, or cut short,")
                             + " or another word: "
                             + "; ".join(
                                 "reading %d %s / reading %d %s" % (x["reading"], x["token"], x["other_reading"],
                                                                    x["other_token"]) for x in pairs))
        elif any(left_toks):
            out["reason"] = ("the resolved content-lemma sets are equal, but unresolved content tokens could hide a "
                             "difference: " + "; ".join("reading %d: %s" % (x["reading"], ", ".join(x["tokens"]))
                                                        for x in out["undetermined_tokens"]))
        else:
            out["reason"] = "every reading has the same resolved content-lemma set" + (
                " and the same unresolved spelling(s) %s" % ", ".join(sorted(common)) if common
                else " and no unresolved content token")
    for p in per:
        for key in ("_ukeys", "_func", "_tokens", "_func_tokens", "_seq", "_un_pos"):
            p.pop(key)
        p["lemma_ids"] = sorted(p["lemma_ids"])
        p["lemma_counts"] = dict(sorted(p["lemma_counts"].items()))
    return out


def _apparatus(ctx: CompareContext, slug: str, views: Mapping[str, Dict[str, Any]], lt_greek: Any,
               sets: Mapping[str, Set[int]]) -> Dict[str, Any]:
    out: Dict[str, Any] = {"status": "computed", "reason": "ok", "units": [], "caveat": APPARATUS_CAVEAT,
                           "label": "informational; never a vote; support is " + STATISTICAL}
    if _testament(slug) != "OT" and not ctx.include_nt_apparatus:
        out.update({"status": "not_applicable", "reason": "Greek OT apparatus only (include_nt_apparatus=False)"})
        return out
    if ctx.lemmatizer is None:
        out.update({"status": STATUS_MISSING_DATA, "reason": "no_lemmatizer"})
        return out
    def usable(lang: str) -> Union[bool, Tuple[str, str]]:
        v = views[lang]
        g = views["greek"]
        if g.get("text_scope") == SCOPE_SHARED_SPAN and v.get("lemma_scope") != SCOPE_UNAVAILABLE:
            # a unit of a shared Greek verse may sit in the part that belongs to another Saints verse
            return "undetermined", g.get("text_scope_reason") or g["reason"]
        if v.get("lemma_scope") == SCOPE_VERSE:
            return True
        if v.get("lemma_scope") == SCOPE_UNAVAILABLE:
            return "not_available", v.get("lemma_scope_reason") or v["reason"]
        return "undetermined", v.get("lemma_scope_reason") or v["reason"]

    heb_ok = usable("hebrew")
    lat_ok = usable("latin")
    for look in lt_greek.lookups:
        if look.status != PRESENT or look.record is None or not look.record.apparatus:
            continue
        allowed, app_only, dist = _allowed_sigla(ctx, "greek", slug, look.chapter)
        for unit in look.record.apparatus:
            readings = []
            raw = [("lemma", unit.get("lemma") or "", unit.get("lemma_witnesses") or ())]
            raw += [("variant", v.get("reading") or "", v.get("witnesses") or ()) for v in (unit.get("variants") or ())]
            resolved: List[List[Tuple[str, Optional[int]]]] = []
            for role, text, wits in raw:
                wl = _gate_sigla(ctx, wits, allowed)
                if ctx.open_only and role == "variant" and not wl:
                    continue                      # a reading only local-only witnesses carry: not shown at all
                omission = text.strip() in ("om.", "om", "")
                # 'raw (= expansion)' is one reading: its words are compared once, in the expansion
                toks = [] if omission else tokenize("greek", reading_for_compare(text))
                resolved.append([(t, ctx.lemmatizer.resolve("greek", t)) for t in toks])
                readings.append({
                    "role": role, "reading": text, "omission": omission, "witnesses": wl,
                    "apparatus_only": bool(wl) and all(w in app_only for w in wl if w not in PSEUDO_SIGLA),
                    "witness_distribution": {w: dist.get(w, DISTRIBUTION_OPEN if w in PSEUDO_SIGLA else DISTRIBUTION_LOCAL)
                                             for w in wl},
                })
            if len(readings) < 2:
                continue
            rel = lexical_relation(resolved)
            ids_of = []
            for r, info in zip(readings, rel["readings"]):
                ids_of.append(list(info["lemma_ids"]))
                r["lemmas"] = [_lemma_info(ctx, "greek", i)["lemma"] for i in info["lemma_ids"]]
                r["lemma_ids"] = list(info["lemma_ids"])
                r["unresolved_tokens"] = list(info["unresolved"])
                r["unresolved_content_tokens"] = list(info["unresolved_content"])
                r["spelling_resolved"] = [{"token": x["token"], "lemma": _lemma_info(ctx, "greek", x["lemma_id"])["lemma"],
                                           "from_reading": x["from_reading"]} for x in info["spelling_resolved"]]
                # resolved function words (prepositions), set aside as function words
                r["function_word_lemmas"] = [_lemma_info(ctx, "greek", i)["lemma"] for i in info["function_lemma_ids"]]
                r["repeated_lemmas"] = [{"lemma": _lemma_info(ctx, "greek", i)["lemma"], "count": c}
                                        for i, c in info["lemma_counts"].items() if c > 1]
            for k, r in enumerate(readings):
                others = set().union(*[set(ids_of[j]) for j in range(len(readings)) if j != k])
                distinct = [i for i in ids_of[k] if i not in others]
                r["distinct_lemmas"] = [_lemma_info(ctx, "greek", i)["lemma"] for i in distinct]
                r["hebrew_support"] = _support(ctx, ids_of[k], "hebrew", sets["hebrew"], heb_ok)
                r["latin_support"] = _support(ctx, ids_of[k], "latin", sets["latin"], lat_ok)
                r["distinct_hebrew_support"] = _support(ctx, distinct, "hebrew", sets["hebrew"], heb_ok)
                r["distinct_latin_support"] = _support(ctx, distinct, "latin", sets["latin"], lat_ok)
            out["units"].append({
                "source_ref": [look.chapter, look.verse],
                "slot_index": unit.get("slot_index"), "word_index": unit.get("word_index"),
                # a unit kept from a split partial source verse (Sirach 1:1 after the Prologue): its whole-verse
                # positions (mapping.LangTexts.parts)
                **({"source_word_index": unit.get("source_word_index"),
                    "source_slot_index": unit.get("source_slot_index")} if "source_word_index" in unit else {}),
                "kind": unit.get("kind"), "variant_type": unit.get("variant_type") or "",
                "lexical_relation": rel["relation"], "lexical_relation_reason": rel["reason"],
                "difference_confirmed": rel["difference_confirmed"],
                "undetermined_tokens": rel["undetermined_tokens"],
                "function_words_differ": rel["function_words_differ"],
                "orthographic_pairs": [{"reading": x["reading"], "token": x["token"],
                                        "lemma": _lemma_info(ctx, "greek", x["lemma_id"])["lemma"],
                                        "other_reading": x["other_reading"], "other_token": x["other_token"],
                                        "basis": x["basis"]}
                                       for x in rel["orthographic_pairs"]],
                "lexical_basis": LEXICAL_BASIS,
                "same_lemmas": rel["relation"] == LEX_SAME,      # kept for callers: == (lexical_relation == 'same')
                "readings": readings,
            })
    if not out["units"]:
        out["reason"] = "no_apparatus_units"
    return out


# ---------------------------------------------------------------------------------------------------
# Versional witnesses
# ---------------------------------------------------------------------------------------------------

def _family(record: Any) -> str:
    cls = (getattr(record, "classification", "") or "").lower()
    title = (getattr(record, "title", "") or "").lower()
    rid = (getattr(record, "id", "") or "").lower()
    if cls == "arc" or "targum" in title:
        return "targum"
    if cls.startswith("lat-iuxta") or "hebps" in rid or "iuxta hebraeos" in title:
        return "vulgate_hebps"
    if cls.startswith(("syc", "syr")) or "peshitta" in title:
        return "peshitta"
    return "other"


def expected_families(slug: str) -> List[str]:
    """Versional witness families the comparison looks for in a book."""
    b = book_info(slug)
    out = []
    if b.testament == "OT" and b.hebrew:
        out.append("targum")
    if b.slug == "psalms":
        out.append("vulgate_hebps")
    if b.testament == "NT":
        out.append("peshitta")
    return out


#: Reason of a versional family whose loaded records covering the book are all local-only, in open output
#: (no text, no siglum, no count of the excluded records is shown).
R_EXCLUDED_FROM_OPEN = "excluded_from_open_output"


def _absent_family_row(fam: str, reason: str, **extra: Any) -> Dict[str, Any]:
    row = {"family": fam, "version_id": None, "title": None, "status": STATUS_MISSING_DATA, "reason": reason,
           "text": "", "source_refs": [], "native_refs": [], "shared": {}, "numbering": None,
           "licence": None, "tier": None, "distribution": None, "language": None, "classification": None,
           "voting": False}
    row.update(extra)
    return row


def version_columns(ctx: Any, book: str, chapter: int, verse: int,
                    families: Optional[Iterable[str]] = None) -> List[Dict[str, Any]]:
    """The versional witness columns of one Saints.Bible verse (never votes).

    ``ctx`` is a ``CompareContext`` or any object with ``registry`` (a ``versions.registry.VersionRegistry`` or
    None) and ``open_only``.  One row per shown record covering the book (``versions.registry.lookup_saints``:
    status, reason, text, source / native refs, licence, distribution), then one row per expected family of
    the book (``expected_families``) that no shown record covers, with status ``missing_data`` and reason:

    * ``excluded_from_open_output`` -- open output (``open_only``) and the family's records that cover the book
      are all local-only: nothing of them (text, siglum, count) is shown.  When open records of the family
      cover the book too, a row with this reason and ``other_editions_shown: True`` follows them, so the
      exclusion is never silent;
    * ``version_does_not_cover_book`` -- the family is loaded but no record covers the book;
    * ``version_not_loaded`` -- no record of the family is loaded.

    ``families`` keeps only the rows of those families.  A book outside the Studio gives ``[]``."""
    from .versions.registry import R_BOOK_NOT_COVERED, R_NOT_LOADED, lookup_saints
    if not is_canon_book(book):
        return []
    slug = book_info(book).slug
    c, v = int(chapter), int(verse)
    open_only = bool(getattr(ctx, "open_only", True))
    registry = getattr(ctx, "registry", None)
    wanted = None if families is None else set(families)
    out: List[Dict[str, Any]] = []
    expected = expected_families(slug)
    shown = [] if registry is None else list(registry.records(open_only=open_only))
    shown_ids = {r.id for r in shown}
    hidden = [] if (registry is None or not open_only) else [r for r in registry.records(open_only=False)
                                                               if r.id not in shown_ids]
    covered: Set[str] = set()
    present_families: Set[str] = set()
    for rec in shown:
        fam = _family(rec)
        present_families.add(fam)
        if not rec.covers_book(slug):
            continue
        covered.add(fam)
        if wanted is not None and fam not in wanted:
            continue
        res = lookup_saints(rec, slug, c, v)
        out.append({"family": fam, "version_id": rec.id, "title": rec.title, "status": res["status"],
                    "reason": res["reason"], "text": res["text"], "source_refs": list(res["source_refs"]),
                    "native_refs": list(res["native_refs"]), "shared": dict(res["shared"]),
                    "numbering": rec.numbering, "licence": rec.licence, "tier": rec.tier,
                    "distribution": rec.distribution, "language": rec.language,
                    "classification": rec.classification, "voting": False})
    hidden_families = {_family(r) for r in hidden}
    hidden_covering = {_family(r) for r in hidden if r.covers_book(slug)}
    for fam in expected + sorted(hidden_covering - set(expected)):
        if wanted is not None and fam not in wanted:
            continue
        if fam in hidden_covering:
            out.append(_absent_family_row(fam, R_EXCLUDED_FROM_OPEN, other_editions_shown=fam in covered))
            continue
        if fam in covered:
            continue
        if fam not in expected:
            continue
        reason = R_BOOK_NOT_COVERED if (fam in present_families or fam in hidden_families) else R_NOT_LOADED
        out.append(_absent_family_row(fam, reason))
    return out


def _versions(ctx: CompareContext, slug: str, c: int, v: int) -> List[Dict[str, Any]]:
    """Kept for callers of the round-2 name; use ``version_columns``."""
    return version_columns(ctx, slug, c, v)


# ---------------------------------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------------------------------

def _verse_warnings(ctx: Optional[CompareContext]) -> List[Dict[str, Any]]:
    """Context warnings every verse carries (the keyed apparatus or a mapping opinion could not be read)."""
    if ctx is None:
        return []
    keep = (W_KEYED_UNAVAILABLE, W_OPINION_UNAVAILABLE)
    return [dict(w) for w in getattr(ctx, "warnings", []) if w.get("warning") in keep]


def _keyed_status(ctx: Optional[CompareContext]) -> Dict[str, Any]:
    st = getattr(ctx, "keyed_status", None) if ctx is not None else None
    return dict(st) if st else {"status": "available", "source": None, "entries": 0, "rejected": 0}


def _not_in_studio(slug: str, c: int, v: int, ctx: Optional[CompareContext] = None) -> VerseComparison:
    langs = {l: _missing_lang_view(l, mapping.REASON_BOOK_NOT_IN_STUDIO) for l in LANGS}
    pairs = {pair_name(a, b): {"pair": pair_name(a, b), "a": a, "b": b, "status": STATUS_MISSING_DATA,
                               "reason": mapping.REASON_BOOK_NOT_IN_STUDIO, "signals": [], "undetermined": [],
                               "coverage": None, "unmatched": None, "unbridgeable": None, "numbers": None,
                               "names": None, "length": None} for a, b in PAIRS}
    why = "%s: the Studio holds no Greek, Hebrew or Latin text or pack stream of this book" % (
        mapping.REASON_BOOK_NOT_IN_STUDIO)
    streams = [{"lang": l, "cause": "missing_text", "lemma_scope": SCOPE_UNAVAILABLE, "pack_filing": "none",
                "status": STATUS_MISSING_DATA, "reason": langs[l]["lemma_scope_reason"]} for l in LANGS]
    return VerseComparison({
        "kind": "saints_verse", "book": slug, "chapter": int(c), "verse": int(v), "anchor": None,
        "label": LABEL, "in_studio": False, "langs": langs, "pairs": pairs, "numbers": {},
        "latin_follows": {"status": "undetermined", "reason": why, "streams": streams, "items": [],
                          "summary": {"verdict": "undetermined", "counts": {}, "reason": why}, "label": HEURISTIC},
        "apparatus": {"status": STATUS_MISSING_DATA, "reason": mapping.REASON_BOOK_NOT_IN_STUDIO, "units": [],
                      "caveat": APPARATUS_CAVEAT, "label": "informational; never a vote"},
        "keyed_apparatus": [], "keyed_apparatus_status": _keyed_status(ctx), "versions": [], "signals": [],
        "warnings": _verse_warnings(ctx),
    })


def _numbers_of(ctx: CompareContext, view: Mapping[str, Any], lemmas: Set[int]) -> Dict[str, Any]:
    """Numbers of a language's text; the verse's pack lemmas confirm them only when the set holds this verse's
    words (``lemma_scope`` verse / superset).  A partial (secondary target) or empty set would drop real
    number words as unconfirmed, so it is not used (``confirmation``)."""
    lang = view["lang"]
    if not view["text"]:
        return {"items": [], "values": [], "sum": 0, "fallback_tokens": [], "unconfirmed_tokens": [],
                "label": HEURISTIC, "confirmation": "no text"}
    scope = view.get("lemma_scope")
    use = scope in (SCOPE_VERSE, SCOPE_SUPERSET)
    out = extract_numbers(ctx, lang, view["text"], lemmas if use else None)
    out["confirmation"] = ("pack lemmas of the verse" if use and lemmas else
                           "none (lemma scope %s)" % scope)
    return out


def _compare_row(ctx: CompareContext, row: mapping.SaintsRow) -> VerseComparison:
    slug, c, v = row.book, row.chapter, row.verse
    texts = mapping.row_texts(row, ctx.reader)
    sets: Dict[str, Set[int]] = {}
    views: Dict[str, Dict[str, Any]] = {}
    for lang in LANGS:
        s, why = _pack_set(ctx, lang, slug, c, v)
        sets[lang] = s
        views[lang] = _lang_view(ctx, slug, c, v, texts[lang], s, why)
    numbers = {lang: _numbers_of(ctx, views[lang], sets[lang]) for lang in LANGS}
    pairs = {pair_name(a, b): _pair(ctx, slug, a, b, views, sets, numbers) for a, b in PAIRS}
    signals = []
    for name, p in pairs.items():
        for s in p["signals"]:
            sig = dict(s)
            sig["pair"] = name
            signals.append(sig)
    warnings = _verse_warnings(ctx)
    keyed_entries, keyed_warning = _keyed(ctx, slug, c, v)
    if keyed_warning is not None:
        warnings.append(keyed_warning)
    keyed = [e for e in keyed_entries if (not ctx.open_only or e.get("distribution") == DISTRIBUTION_OPEN)]
    kst = _keyed_status(ctx)
    if keyed_warning is not None:
        kst = {"status": W_KEYED_UNAVAILABLE, "cause": W_KEYED_LOOKUP, "source": kst.get("source"), "entries": 0,
               "reason": keyed_warning["reason"]}
    return VerseComparison({
        "kind": "saints_verse", "book": slug, "chapter": c, "verse": v, "anchor": row.anchor,
        "label": LABEL, "in_studio": True,
        "mapping_opinions": list(getattr(ctx, "opinion_names", [])),
        "langs": views, "pairs": pairs, "numbers": numbers,
        "latin_follows": _latin_follows(ctx, views, sets, pairs),
        "apparatus": _apparatus(ctx, slug, views, texts["greek"], sets),
        "keyed_apparatus": keyed,
        "keyed_apparatus_status": kst,
        "versions": version_columns(ctx, slug, c, v),
        "signals": signals,
        "warnings": warnings,
    })


def _keyed(ctx: CompareContext, slug: str, c: int, v: int) -> Tuple[List[Dict[str, Any]], Optional[Dict[str, Any]]]:
    """(keyed apparatus entries of the verse, warning or None).  The context loaded and validated the entries
    (``CompareContext.keyed_status``); a lookup that fails for this verse is a ``keyed_apparatus_lookup_failed``
    warning, never a silent empty list."""
    from .keyed_apparatus import entries_for_saints
    entries = getattr(ctx, "_keyed_entries", None)
    if entries is None:
        entries = ctx._load_keyed()[0] if isinstance(ctx, CompareContext) else []
    if not entries:
        return [], None
    try:
        return entries_for_saints(slug, c, v, entries=entries), None
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [], {"warning": W_KEYED_LOOKUP, "reason": _portable_reason(exc)}


def compare_verse(ctx: CompareContext, book: str, chapter: int, verse: int) -> VerseComparison:
    """The comparison of one Saints.Bible verse.  A book outside the Studio's 70 books (e.g. Tobit) gives a
    record with every language ``missing_data`` / ``book_not_in_studio``; a verse the site does not have raises
    ``KeyError`` (as ``mapping.saints_row``)."""
    if not is_canon_book(book):
        return _not_in_studio(str(book).strip().lower(), chapter, verse, ctx)
    row = mapping.saints_row(book, int(chapter), int(verse), opinions=ctx.opinions)
    return _compare_row(ctx, row)


def _source_only_row(ctx: CompareContext, u: mapping.UnmappedSourceVerse) -> VerseComparison:
    look = ctx.reader.verse(u.lang, u.book, u.ref[0], u.ref[1])
    # the Prologue row of Sirach 1:1 (kind 'prologue') shows the Prologue only when the split is exact
    text, status, reason, notes = mapping.source_only_text(u, look)
    canon = is_canon_book(u.book)
    try:
        label_ref = format_source_ref(u.lang, u.book, u.ref)
    except KeyError:                          # a book outside the canon (a newer local export, e.g. Tobit)
        label_ref = "%s %s %d:%d" % (u.lang, u.book, u.ref[0], u.ref[1])
    return VerseComparison({
        "kind": "source_only", "book": u.book, "lang": u.lang, "source_ref": list(u.ref),
        "label_ref": label_ref,
        "after_saints": list(u.after_saints), "after_source": list(u.after_source) if u.after_source else None,
        "before_saints": list(u.before_saints) if u.before_saints else None,
        "source_kind": u.kind, "extra_site_anchor": list(u.extra_site_anchor) if u.extra_site_anchor else None,
        "status": status, "reason": reason, "notes": list(notes),
        "export_status": look.status, "export_reason": look.reason, "text": text,
        "licence": (CRITICAL_TEXT_LICENCES.get((u.lang, _testament(u.book))) if canon else None) if text else None,
        "distribution": DISTRIBUTION_OPEN if text else None, "label": LABEL,
    })


def _unmapped_by_chapter(ctx: CompareContext, slug: str) -> Dict[int, List[mapping.UnmappedSourceVerse]]:
    """Source-only rows of a book per Saints chapter they are placed in.  The reader is passed on
    (``mapping.unmapped_source_verses(..., reader=)``), so verses the export holds beyond the pinned
    versification (a newer local export) become ``not_in_pinned_versification`` source-only rows, never
    paired by number.  A book outside the canon groups its rows by their own source chapter."""
    canon = is_canon_book(slug)
    first = min((c for c, _v in saints_verses(slug)), default=1) if canon else 1
    out: Dict[int, List[mapping.UnmappedSourceVerse]] = {}
    for lang in LANGS:
        for u in mapping.unmapped_source_verses(lang, slug, reader=ctx.reader):
            if not canon:
                ch = u.ref[0]
            else:
                ch = u.after_saints[0] if u.after_saints != (0, 0) else first
            out.setdefault(ch, []).append(u)
    return out


def _extra_book(ctx: CompareContext, book: str) -> Optional[str]:
    """The export's key of a book outside the canon that some language of the reader holds, else None."""
    from .exports import norm_book_key
    key = norm_book_key(book)
    for lang in LANGS:
        if key in ctx.reader.extra_books(lang):
            return key
    return None


def _extra_chapter(ctx: CompareContext, key: str, chapter: int,
                   unmapped: Optional[Dict[int, List[mapping.UnmappedSourceVerse]]] = None) -> ChapterComparison:
    """A chapter of a book outside the canon that the export holds (e.g. Tobit in a newer local export): no
    Saints verse exists, so every verse the export holds is a source-only row (``uncertain_alignment`` /
    ``not_in_pinned_versification``), in language order then source order; never paired by number."""
    unmapped = unmapped if unmapped is not None else _unmapped_by_chapter(ctx, key)
    items = sorted(unmapped.get(int(chapter), []), key=lambda u: (LANGS.index(u.lang), u.ref))
    rows = [_source_only_row(ctx, u) for u in items]
    held = any(int(chapter) in ctx.reader.chapter_files(lang, key) for lang in LANGS)
    status, reason = ((STATUS_UNCERTAIN, mapping.REASON_NOT_IN_PINNED) if held or rows
                      else (STATUS_MISSING_DATA, "export_chapter_absent"))
    return ChapterComparison({"book": key, "chapter": int(chapter), "label": LABEL, "in_studio": False,
                              "status": status, "reason": reason,
                              "rows_saints": 0, "rows_source_only": len(rows),
                              "status_counts": {l: {} for l in LANGS}, "_rows": rows})


def compare_chapter(ctx: CompareContext, book: str, chapter: int,
                    _unmapped: Optional[Dict[int, List[mapping.UnmappedSourceVerse]]] = None) -> ChapterComparison:
    """Rows of one Saints chapter in Saints order; source-only verses (``mapping.unmapped_source_verses`` with
    the context's reader) are inserted after the Saints verse they follow (``after_saints``), in language order
    then source order.  A book outside the canon that the export holds gives its source-only rows only
    (``_extra_chapter``); one the export lacks gives ``missing_data`` / ``book_not_in_studio`` and no rows."""
    if not is_canon_book(book):
        key = _extra_book(ctx, book)
        if key is not None:
            return _extra_chapter(ctx, key, int(chapter), _unmapped)
        return ChapterComparison({"book": str(book), "chapter": int(chapter), "label": LABEL, "in_studio": False,
                                  "status": STATUS_MISSING_DATA, "reason": mapping.REASON_BOOK_NOT_IN_STUDIO,
                                  "_rows": []})
    slug = book_info(book).slug
    chapter = int(chapter)
    unmapped = _unmapped if _unmapped is not None else _unmapped_by_chapter(ctx, slug)
    extra = sorted(unmapped.get(chapter, []), key=lambda u: (u.after_saints, LANGS.index(u.lang), u.ref))
    rows: List[VerseComparison] = []
    after: Dict[Tuple[int, int], List[mapping.UnmappedSourceVerse]] = {}
    for u in extra:
        after.setdefault(tuple(u.after_saints), []).append(u)
    for u in after.pop((0, 0), []):           # before the first verse of the book
        rows.append(_source_only_row(ctx, u))
    for row in mapping.chapter_rows(slug, chapter, opinions=ctx.opinions):
        rows.append(_compare_row(ctx, row))
        for u in after.pop((row.chapter, row.verse), []):
            rows.append(_source_only_row(ctx, u))
    for key in sorted(after):                 # after a Saints verse the chapter listing lacks (defensive)
        for u in after[key]:
            rows.append(_source_only_row(ctx, u))
    counts = _status_counts(rows)
    return ChapterComparison({"book": slug, "chapter": chapter, "label": LABEL, "in_studio": True,
                              "rows_saints": sum(1 for r in rows if r.kind == "saints_verse"),
                              "rows_source_only": sum(1 for r in rows if r.kind == "source_only"),
                              "status_counts": counts, "_rows": rows})


def _status_counts(rows: Sequence[VerseComparison]) -> Dict[str, Dict[str, int]]:
    out: Dict[str, Dict[str, int]] = {l: {} for l in LANGS}
    for r in rows:
        if r.kind != "saints_verse":
            continue
        for l, v in r.data["langs"].items():
            out[l][v["status"]] = out[l].get(v["status"], 0) + 1
    return {l: dict(sorted(c.items())) for l, c in out.items()}


def compare_book(ctx: CompareContext, book: str, chapters: Optional[Iterable[int]] = None) -> BookComparison:
    """All chapters of a book (or the given Saints chapters), in order.  A book outside the canon: the chapters
    the export holds, as source-only rows (``uncertain_alignment`` / ``not_in_pinned_versification``), or
    ``missing_data`` / ``book_not_in_studio`` with no chapter when the export has no such book."""
    if not is_canon_book(book):
        key = _extra_book(ctx, book)
        if key is None:
            return BookComparison({"book": str(book), "label": LABEL, "in_studio": False,
                                   "status": STATUS_MISSING_DATA, "reason": mapping.REASON_BOOK_NOT_IN_STUDIO,
                                   "_chapters": []})
        t0 = time.perf_counter()
        unmapped = _unmapped_by_chapter(ctx, key)
        held = sorted({c for lang in LANGS for c in ctx.reader.chapter_files(lang, key)})
        chs = held if chapters is None else [int(c) for c in chapters]
        out_x = [_extra_chapter(ctx, key, c, unmapped) for c in chs]
        return BookComparison({"book": key, "label": LABEL, "in_studio": False, "status": STATUS_UNCERTAIN,
                               "reason": mapping.REASON_NOT_IN_PINNED, "chapters_compared": len(out_x),
                               "status_counts": {l: {} for l in LANGS},
                               "rows_source_only": sum(len(c.rows) for c in out_x),
                               "seconds": round(time.perf_counter() - t0, 2), "_chapters": out_x})
    slug = book_info(book).slug
    t0 = time.perf_counter()
    unmapped = _unmapped_by_chapter(ctx, slug)
    chs = sorted({c for c, _v in saints_verses(slug)}) if chapters is None else [int(c) for c in chapters]
    out = [compare_chapter(ctx, slug, c, _unmapped=unmapped) for c in chs]
    totals: Dict[str, Dict[str, int]] = {l: {} for l in LANGS}
    for chc in out:
        for l, cnt in chc.data["status_counts"].items():
            for k, n in cnt.items():
                totals[l][k] = totals[l].get(k, 0) + n
    return BookComparison({"book": slug, "label": LABEL, "in_studio": True, "chapters_compared": len(out),
                           "status_counts": {l: dict(sorted(c.items())) for l, c in totals.items()},
                           "seconds": round(time.perf_counter() - t0, 2), "_chapters": out})


def iter_verse_comparisons(ctx: CompareContext, books: Optional[Iterable[str]] = None):
    """Yield the comparison of every Saints verse of the given books (default: all 70), without source-only
    rows (use ``compare_book`` for those)."""
    from .refs import books as all_books
    slugs = [book_info(b).slug for b in books] if books is not None else [b.slug for b in all_books()]
    for slug in slugs:
        for row in mapping.book_rows(slug, opinions=ctx.opinions):
            yield _compare_row(ctx, row)


def measure_coverage_thresholds(ctx: CompareContext, books: Optional[Iterable[str]] = None, percentile: float = 5.0,
                                min_bridgeable: Optional[int] = None) -> Dict[str, Any]:
    """The empirical distribution of the pair coverage over Saints verses aligned in both languages with at
    least ``min_bridgeable`` bridgeable lemmas on both sides, and its ``percentile`` per pair."""
    from .refs import books as all_books
    mb = int(min_bridgeable if min_bridgeable is not None else ctx.thresholds["low_lexical_coverage"]["min_bridgeable"])
    slugs = [book_info(b).slug for b in books] if books is not None else [b.slug for b in all_books()]
    values: Dict[str, List[float]] = {pair_name(a, b): [] for a, b in PAIRS}
    for slug in slugs:
        for row in mapping.book_rows(slug, opinions=ctx.opinions):
            sets = {l: set(ctx.pack.lang(l).anchor_lemmas(row.anchor)) if ctx.pack.lang(l).postings_status == PRESENT
                    else set() for l in LANGS}
            for a, b in PAIRS:
                if row.langs[a].status != STATUS_ALIGNED or row.langs[b].status != STATUS_ALIGNED:
                    continue
                if row.langs[a].shared or row.langs[b].shared:
                    continue            # a reviewed shared verse: its lemmas are not this verse's only
                if not sets[a] or not sets[b]:
                    continue
                cov = _coverage(ctx, a, b, sets[a], sets[b])["coverage"]
                if cov["a_to_b"]["bridgeable"] < mb or cov["b_to_a"]["bridgeable"] < mb or cov["value"] is None:
                    continue
                values[pair_name(a, b)].append(cov["value"])
    out: Dict[str, Any] = {"percentile": percentile, "min_bridgeable": mb, "pairs": {}}
    for name, vals in values.items():
        vals.sort()
        if not vals:
            out["pairs"][name] = {"n": 0}
            continue
        k = max(0, min(len(vals) - 1, int(round((percentile / 100.0) * (len(vals) - 1)))))
        qs = {str(p): vals[max(0, min(len(vals) - 1, int(round(p / 100.0 * (len(vals) - 1)))))] for p in (1, 5, 10, 25, 50)}
        out["pairs"][name] = {"n": len(vals), "threshold": vals[k], "quantiles": qs,
                              "mean": round(sum(vals) / len(vals), 4)}
    return out


__all__ = [
    "LABEL", "HEURISTIC", "STATISTICAL", "APPARATUS_CAVEAT", "CRITICAL_TEXT_LICENCES", "DEFAULT_THRESHOLDS",
    "DEFAULT_OPINION", "MINOR_NUMBER_VALUES", "NUMBER_VERDICTS", "R_EXCLUDED_FROM_OPEN", "SCOPE_VERSE",
    "SCOPE_SUPERSET", "SCOPE_PARTIAL", "SCOPE_EMPTY", "SCOPE_UNAVAILABLE", "SCOPE_SHARED_SPAN",
    "W_KEYED_UNAVAILABLE", "W_KEYED_REJECTED", "W_KEYED_LOOKUP", "W_OPINION_UNAVAILABLE",
    "CompareContext", "open_mode_pack", "VerseComparison", "ChapterComparison", "BookComparison", "default_opinions",
    "extract_numbers", "name_key", "name_similarity", "book_median_ratio", "expected_families", "version_columns",
    "compare_verse", "compare_chapter", "compare_book", "iter_verse_comparisons", "measure_coverage_thresholds",
]
