"""Bilingual lemma equivalences learned from verse co-occurrence over Saints.Bible anchors.  Label: statistical.

Inputs
    The Concordance pack only (``pack.ConcordancePack``): for each Saints verse (anchor) the content-lemma set
    of each language, filed under Saints numbering.  Nothing else is read and nothing is written unless the
    caller passes a cache path.

Pairs (a, b)
    ``heb-grc``  Hebrew-Greek over Old Testament books that have both;
    ``lat-grc``  Latin-Greek over all books;
    ``lat-heb``  Latin-Hebrew over Old Testament books (the only books with Hebrew).

Units
    A unit is a Saints verse whose lemma sets in both languages are non-empty and, with ``aligned_only=True``
    (default), whose mapping (``mapping.saints_row``) is ``aligned`` in both languages, so verses with a shared
    / partial source verse or without a counterpart are left out.  ``N`` = number of units of the pair.

Association, per lemma pair (x in a, y in b)
    ``cooc`` = units holding both; ``a_count`` / ``b_count`` = units holding x / y.  From the 2x2 table
    ``[[cooc, a_count-cooc], [b_count-cooc, N-a_count-b_count+cooc]]``: the log-likelihood ratio ``g2``
    (Dunning 1993) and ``dice = 2*cooc/(a_count+b_count)``.  A pair is a candidate only when
    ``cooc >= min_cooc`` (default 3), it is positively associated (``cooc > a_count*b_count/N``) and
    ``g2 >= min_g2`` (default 10.83, chi-square 1 df p < 0.001).

Kept links
    For every lemma, its ``top_k`` (default 5) candidates by ``g2`` (ties: dice, cooc, then the partner id),
    in both directions, so many:1 equivalences (several Hebrew verbs -> one Greek verb) stay visible; ``rank``
    is the partner's rank among the a-lemma's candidates and ``b_rank`` the a-lemma's rank among the
    b-lemma's candidates (None when not computed).  ``linked`` marks the 1:1 competitive linking (Melamed
    2000): all candidates sorted by ``g2`` (same ties, then the ids), a pair is linked when neither lemma is
    linked yet.  A linked pair is always kept.

Partners (what ``compare`` uses)
    ``partners(x)`` = the kept links of x whose ``dice >= partner_dice_ratio * best dice of x`` (default
    0.5; the 1:1 link always counts).  This keeps a lemma's real equivalents (and its many:1 alternatives)
    and drops weak collocates that also made its top-k.  The ratio is a heuristic; ``compare`` says so.
    The test is exact: Dice is the fraction ``2*cooc / (a_count+b_count)`` of the link's integer counts and
    the ratio is the decimal it is written as (0.5 = 1/2), so a Dice of exactly ratio x best counts, and
    the floats (rounded in the cache) play no part.
    Measured on the committed pack (5 Dec 2026), as the separation of the coverage of true verse pairs from
    the coverage of the same a-verse against the next b-verse (content lemmas, POS PREP/CONJ/PART/PRON/ART/DET
    left out; probability that a true pair scores higher): this rule 0.978 (heb-grc), 0.981 (lat-grc), 0.982
    (lat-heb); the 1:1 link alone 0.974 / 0.975 / 0.975; every kept link 0.977 / 0.977 / 0.980.

Measured build (committed pack, default parameters, 5 Dec 2026): heb-grc 22,815 units -> 20,966 kept links
(2,890 linked) in 2.8 s; lat-grc 33,883 units -> 25,871 (3,774) in 3.9 s; lat-heb 22,779 units -> 21,113
(2,923) in 3.0 s; about 10 s in all, plus about 1.3 s to load the pack.

Determinism and cache
    Every iteration is over sorted ids; scores are rounded to 4 decimals only in the output.  ``Bridge.save``
    writes JSON (gzip for ``.gz``; ``Bridge.load`` tells gzip by its magic bytes, so the case of the name does
    not matter) with ``source`` (``source_info``: the cache algorithm version, the text
    sha256 of the pack manifest and the digests of the pack files' decompressed payloads, all line-ending
    independent) and the parameters; ``build_or_load`` reuses a cache only when they match (every parameter
    stored, in value and in JSON type).  Loading (``Bridge.from_dict``) recomputes ``dice`` and ``g2`` from the
    stored integers (``cooc``, ``a_count``, ``b_count`` and the pair's ``units``) and only checks the rounded
    stored values against them.  ``build_or_load`` rebuilds a cache that departs from what ``Bridge.save``
    writes in any of these ways: a stored score that does not match its counts; a link field or a ``stats``
    value of another JSON type (``linked`` a string, a count a float: nothing is converted), a rank below 1 or
    a negative stats count; a link between other languages than its pair's (``a_lang`` "Hebrew" or "heb" under
    ``heb-grc``); a lemma pair twice in a pair; a lemma in two 1:1 links; ``stats`` with other keys than the
    build writes, whose ``kept_links`` / ``linked`` are not the pair's numbers of links / 1:1 links, without a
    pair or with another pair; a parameter missing; a corrupt gzip stream, JSON nested too deeply to decode, a
    payload of the wrong shape or numbers out of range.  It also rebuilds links that ``_learn_pair`` cannot
    have written with the cache's own parameters over the pair's ``units`` (``_check_pair_build``): rows out of
    its order (``a_id``, ``rank``, ``b_id``); a lemma with two counts; a link below ``min_cooc`` or ``min_g2``,
    or not positively associated; a link in neither top-``k`` list that is not a 1:1 link; a missing rank, or
    ranks that do not number a lemma's candidates from 1 in the build's order (``g2``, ``dice``, ``cooc``
    descending, then the partner id); 1:1 flags other than the competitive linking replayed over the links
    (exact: a candidate that was not kept was never linked, so it never blocked one); stats counts smaller than
    the links show, or a ``candidates`` count outside the bounds the ranks set (a pair emptied of its links
    while its stats still count candidates); and ids that are not lemmas of the pack, or lemma strings other
    than the pack's for them (checked by ``build_or_load`` once the source matches).  A cache whose ``source``
    holds no ``pack_rights`` for the pack's streams (written before the licence gate) is rebuilt, never reused or
    relabelled; the streams compared are those the build reads (``PAIRS``), loaded first, so a pack that loads its
    languages lazily (the English check's) reuses a cache written from the same pack files.  ``build_or_load``
    records what it did in ``Bridge.cache_status`` (cache state, not an output).
    A bridge loaded from its cache therefore holds the same links and partners as the bridge it was saved from,
    and a run gives the same outputs whether it built the bridge or loaded it.  A reused cache takes the current
    ``source_info``, so outputs that show the source do not depend on which (equivalent) source an older cache
    recorded, and a ``Bridge`` holds its stats in the build's order (``STATS_ORDER``, pairs by name), so outputs
    do not depend on the key order of the cache either.  An edit that keeps all of these invariants is read as written,
    because finding it would mean counting the pack again, which is the work the cache saves: for example the
    counts of a lemma changed in all its rows together with their scores, a link added or removed with the
    ranks, 1:1 flags and stats restated to match, the ranks of links above ``top_k`` (kept from the other side
    or as 1:1 links) changed within their order, or the stats counts ``units`` (checked only through the
    scores), ``a_lemmas``, ``b_lemmas``, ``pairs_counted`` and ``candidates`` changed within the bounds the
    links set.  A ``g2`` is recomputed with this platform's ``math.log``; where that reorders stored links or
    puts a stored link below ``min_g2``, the cache is rebuilt.  A candidate the cache does not hold (below
    ``min_g2``, or in no top-``k`` there) is not seen, so a cache moved between platforms can differ from a cold
    run there by such a link (none on the committed pack with the default parameters: no pair within 1e-6 of
    ``min_g2`` and no kept / not kept near-tie, 6 Dec 2026).
"""

from __future__ import annotations

import gzip
import json
import math
import time
import zlib
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any, Dict, FrozenSet, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

from .lemmatize import write_cache_bytes
from .pack import cache_rights, same_cache_source
from .refs import PRESENT, STATUS_ALIGNED, books as all_books, norm_lang, pack_code

SCHEMA = "saints-trilingual-bridge/v1"
#: Cache algorithm version, part of ``source_info`` (2: line-ending / gzip independent source digests, 6 Dec 2026).
VERSION = 2
LABEL = "statistical"

#: (a, b) language pairs and their names.
PAIRS: Tuple[Tuple[str, str], ...] = (("hebrew", "greek"), ("latin", "greek"), ("latin", "hebrew"))
PAIR_NAMES: Dict[Tuple[str, str], str] = {p: "%s-%s" % (pack_code(p[0]), pack_code(p[1])) for p in PAIRS}

DEFAULT_PARAMS: Dict[str, Any] = {
    "min_cooc": 3,
    "min_g2": 10.83,
    "top_k": 5,
    "partner_dice_ratio": 0.5,
    "aligned_only": True,
}

#: ``Bridge.cache_status`` after ``Bridge.build_or_load`` (the values of ``lemmatize.Lemmatizer.cache_status``): the
#: cache was reused; built and the cache written; built but the cache could not be written (the old file, if any,
#: is left as it was); built with no cache path.  ``None`` for a bridge made any other way.  Cache state for a run
#: manifest only: never part of ``to_dict`` or of an output.
CACHE_LOADED = "loaded"
CACHE_BUILT = "built"
CACHE_BUILT_NOT_SAVED = "built_not_saved"
CACHE_BUILT_NO_CACHE = "built_no_cache"


def pair_name(a: str, b: str) -> str:
    return "%s-%s" % (pack_code(a), pack_code(b))


def _xlogx(x: float) -> float:
    return x * math.log(x) if x > 0 else 0.0


def g2_score(cooc: int, a_count: int, b_count: int, n: int) -> float:
    """Log-likelihood ratio G^2 of the 2x2 contingency table (Dunning 1993)."""
    k11 = cooc
    k12 = a_count - cooc
    k21 = b_count - cooc
    k22 = n - a_count - b_count + cooc
    if min(k11, k12, k21, k22) < 0:
        raise ValueError("inconsistent counts %r" % ((cooc, a_count, b_count, n),))
    cells = _xlogx(k11) + _xlogx(k12) + _xlogx(k21) + _xlogx(k22)
    rows = _xlogx(k11 + k12) + _xlogx(k21 + k22)
    cols = _xlogx(k11 + k21) + _xlogx(k12 + k22)
    return max(0.0, 2.0 * (cells - rows - cols + _xlogx(n)))


def dice_score(cooc: int, a_count: int, b_count: int) -> float:
    return 2.0 * cooc / (a_count + b_count) if (a_count + b_count) else 0.0


def dice_exact(cooc: int, a_count: int, b_count: int) -> Fraction:
    """``dice_score`` as an exact fraction (the partner rule compares these, never the floats)."""
    return Fraction(2 * cooc, a_count + b_count) if (a_count + b_count) else Fraction(0)


def exact_ratio(value: Any) -> Fraction:
    """A ratio parameter as an exact fraction: an int or a ``Fraction`` as it is, a float as the decimal it is
    written as (``repr``: 0.5 -> 1/2, 0.3 -> 3/10, not the binary approximation of 0.3)."""
    if isinstance(value, bool):
        raise ValueError("a ratio cannot be a boolean (%r)" % (value,))
    if isinstance(value, (int, Fraction)):
        return Fraction(value)
    return Fraction(repr(float(value)))


#: How far a stored score may be from the one recomputed from its counts: the 4-decimal rounding of
#: ``Link.to_dict`` (half a unit in the 4th decimal) plus float error.
STORED_SCORE_TOLERANCE = 0.5e-4 + 1e-9

#: The JSON type ``Link.to_dict`` writes for each field; ``Link.from_dict`` refuses any other, because a
#: conversion would read a foreign value as a different one (``bool("false")`` is True, ``int(5.7)`` is 5).
#: ``count``: an int, never a bool; ``number``: an int or a float, never a bool; ``rank``: an int of at least 1
#: (``_learn_pair`` counts ranks from 1) or None.
LINK_FIELD_TYPES: Tuple[Tuple[str, str], ...] = (
    ("a_lang", "str"), ("a_id", "count"), ("a_lemma", "str"), ("b_lang", "str"), ("b_id", "count"),
    ("b_lemma", "str"), ("cooc", "count"), ("a_count", "count"), ("b_count", "count"), ("g2", "number"),
    ("dice", "number"), ("rank", "rank"), ("b_rank", "rank"), ("linked", "bool"))

#: The keys of a pair's ``stats`` as ``_learn_pair`` writes them, all counts; ``Bridge.build`` adds ``seconds``.
STATS_KEYS: FrozenSet[str] = frozenset(("units", "a_lemmas", "b_lemmas", "pairs_counted", "candidates", "kept_links",
                                        "linked"))
#: The order in which ``Bridge.build`` writes a pair's ``stats`` keys; a ``Bridge`` holds its stats in this order
#: (pairs by name), so outputs that write them do not depend on the key order of a cache it was loaded from.
STATS_ORDER: Tuple[str, ...] = ("units", "a_lemmas", "b_lemmas", "pairs_counted", "candidates", "kept_links", "linked",
                                "seconds")


def _stats_in_order(stats: Mapping[str, Any]) -> Dict[str, Any]:
    """``stats`` with its pairs sorted by name and each pair's keys in ``STATS_ORDER`` (other keys after them,
    sorted): the order ``Bridge.build`` writes for ``PAIRS``.  Values are kept as they are."""
    def key_order(k: Any) -> Tuple[int, str]:
        return (STATS_ORDER.index(k) if k in STATS_ORDER else len(STATS_ORDER), str(k))

    return {name: ({k: st[k] for k in sorted(st, key=key_order)} if isinstance(st, Mapping) else st)
            for name, st in sorted(stats.items(), key=lambda item: str(item[0]))}


def _json_type_ok(value: Any, kind: str) -> bool:
    """True when ``value`` has the JSON type ``kind`` of ``LINK_FIELD_TYPES``."""
    if kind == "bool":
        return isinstance(value, bool)
    if kind == "str":
        return isinstance(value, str)
    if isinstance(value, bool):
        return False
    if kind == "number":
        return isinstance(value, (int, float))
    if kind == "rank":
        return value is None or (isinstance(value, int) and value >= 1)
    return isinstance(value, int)


@dataclass(frozen=True)
class Link:
    a_lang: str
    a_id: int
    a_lemma: str
    b_lang: str
    b_id: int
    b_lemma: str
    cooc: int
    a_count: int
    b_count: int
    g2: float
    dice: float
    rank: Optional[int]
    b_rank: Optional[int]
    linked: bool

    def to_dict(self) -> Dict[str, Any]:
        return {"a_lang": self.a_lang, "a_id": self.a_id, "a_lemma": self.a_lemma, "b_lang": self.b_lang,
                "b_id": self.b_id, "b_lemma": self.b_lemma, "cooc": self.cooc, "a_count": self.a_count,
                "b_count": self.b_count, "g2": round(self.g2, 4), "dice": round(self.dice, 4), "rank": self.rank,
                "b_rank": self.b_rank, "linked": self.linked, "label": LABEL}

    @classmethod
    def from_dict(cls, d: Mapping[str, Any], units: Optional[int] = None) -> "Link":
        """The link of a ``to_dict`` row.  Every field must have the JSON type ``to_dict`` writes for it
        (``LINK_FIELD_TYPES``; a missing ``rank`` / ``b_rank`` reads as None), else ``ValueError``: nothing is
        converted.  ``dice`` is recomputed from the stored counts, and ``g2`` too when ``units`` (the pair's unit
        count N) is given, so the link equals the one that was saved, not its 4-decimal rounding.  The stored
        scores only serve as a check: one further from the recomputed value than that rounding
        (``STORED_SCORE_TOLERANCE``) raises ``ValueError``."""
        for key, kind in LINK_FIELD_TYPES:
            if (key not in d and kind != "rank") or not _json_type_ok(d.get(key), kind):
                raise ValueError("bridge link %r %r / %r %r: %s is %r, not a %s"
                                 % (d.get("a_lang"), d.get("a_id"), d.get("b_lang"), d.get("b_id"), key, d.get(key),
                                    kind))
        cooc, a_count, b_count = d["cooc"], d["a_count"], d["b_count"]
        dice = dice_score(cooc, a_count, b_count)
        g2 = float(d["g2"]) if units is None else g2_score(cooc, a_count, b_count, int(units))
        for name, value in (("dice", dice), ("g2", g2)):
            stored = float(d[name])
            if not abs(stored - value) <= STORED_SCORE_TOLERANCE:
                raise ValueError("bridge link %s %s / %s %s: stored %s %r does not match its counts (%r)" % (
                    d.get("a_lang"), d.get("a_id"), d.get("b_lang"), d.get("b_id"), name, stored, value))
        return cls(d["a_lang"], d["a_id"], d["a_lemma"], d["b_lang"], d["b_id"], d["b_lemma"], cooc, a_count, b_count,
                   g2, dice, d.get("rank"), d.get("b_rank"), d["linked"])


def same_params(cached: Mapping[str, Any], current: Mapping[str, Any]) -> bool:
    """True when a cache's parameters equal ``current`` in value AND in type: ``3.0 == 3`` and ``1 == True`` hold
    in Python, but a reused cache's parameters are written into the run's outputs as the cache holds them."""
    return dict(cached).keys() == dict(current).keys() and \
        all(type(cached[k]) is type(current[k]) and cached[k] == current[k] for k in current)


def unit_count(stats: Any, name: str) -> Optional[int]:
    """The pair's unit count N from a bridge's ``stats`` (``None`` when it is missing or not a count)."""
    st = stats.get(name) if isinstance(stats, Mapping) else None
    n = st.get("units") if isinstance(st, Mapping) else None
    return n if isinstance(n, int) and not isinstance(n, bool) and n >= 0 else None


def _check_stats(name: str, st: Any) -> None:
    """``ValueError`` unless ``st`` holds a pair's ``stats`` as ``Bridge.build`` writes them: exactly the keys of
    ``STATS_KEYS``, each a count (an int, not a bool, not negative), and optionally ``seconds`` (a finite number,
    not negative).  A reused cache's stats go into the bridge summary of a run as stored."""
    if not isinstance(st, Mapping) or set(st) - {"seconds"} != STATS_KEYS:
        raise ValueError("bridge cache: the stats of %r do not hold exactly %s"
                         % (name, ", ".join(sorted(STATS_KEYS))))
    for key, value in st.items():
        if key == "seconds":
            ok = _json_type_ok(value, "number") and math.isfinite(value) and value >= 0
        else:
            ok = _json_type_ok(value, "count") and value >= 0
        if not ok:
            raise ValueError("bridge cache: stats %r %s is %r, not a %s"
                             % (name, key, value, "time" if key == "seconds" else "count"))


def _check_pair_links(name: str, links: Sequence[Link], st: Optional[Mapping[str, Any]]) -> None:
    """``ValueError`` unless the links of pair ``name`` are as ``_learn_pair`` writes them: each between the
    pair's two languages under their canonical names ("hebrew", not "Hebrew" or "heb"), no lemma pair twice, no
    lemma in two 1:1 links, and, when the pair has ``stats``, ``kept_links`` and ``linked`` equal to its numbers
    of links and of 1:1 links (the bridge summary shows both)."""
    for a, b in sorted({(l.a_lang, l.b_lang) for l in links}):
        if norm_lang(a) != a or norm_lang(b) != b or pair_name(a, b) != name:
            raise ValueError("bridge cache: a link of %r is a %r-%r link" % (name, a, b))
    if len({(l.a_id, l.b_id) for l in links}) != len(links):
        raise ValueError("bridge cache: %r holds a lemma pair twice" % (name,))
    linked = [l for l in links if l.linked]
    if len({l.a_id for l in linked}) != len(linked) or len({l.b_id for l in linked}) != len(linked):
        raise ValueError("bridge cache: a lemma of %r is in two 1:1 links" % (name,))
    if st is not None and (st["kept_links"], st["linked"]) != (len(links), len(linked)):
        raise ValueError("bridge cache: the stats of %r count %r links (%r 1:1), the cache holds %d (%d)"
                         % (name, st["kept_links"], st["linked"], len(links), len(linked)))


def _candidate_order(l: Link) -> Tuple[float, float, int, int, int]:
    """``_learn_pair``'s order of candidates (its ``order``): ``g2``, ``dice``, ``cooc`` descending, then the ids."""
    return (-l.g2, -l.dice, -l.cooc, l.a_id, l.b_id)


def _check_pair_build(name: str, links: Sequence[Link], st: Mapping[str, Any], prm: Mapping[str, Any]) -> None:
    """``ValueError`` unless the links of pair ``name`` are what ``_learn_pair`` writes with the parameters ``prm``
    over ``st["units"]`` units (``links`` from ``Link.from_dict`` with those units: ``g2`` and ``dice`` recomputed,
    so they are the build's own floats).  Checked: every link ranked both ways, rows in the build's order
    (``a_id``, ``rank``, ``b_id``), one count per lemma, every link a candidate (``cooc >= min_cooc``, positively
    associated, ``g2 >= min_g2``) and kept (a rank of at most ``top_k`` or 1:1), each lemma's ranks numbering its
    candidates from 1 in ``_candidate_order`` (ranks up to ``top_k`` are always kept, so none of them is
    missing), 1:1 flags equal to competitive linking replayed over the links, stats counts not below what the
    links show, and ``candidates`` within the bounds the ranks set (at least each lemma's highest rank summed;
    with ``top_k`` >= 1 no more than the ranks allow, so a pair emptied of its links counts none; never a
    candidate without a 1:1 link).  The replay is exact: every 1:1 link is kept and a candidate that was not
    kept was never linked, so leaving those out changes no decision."""
    try:
        min_cooc, min_g2, top_k = int(prm["min_cooc"]), float(prm["min_g2"]), int(prm["top_k"])
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("bridge cache: unusable parameters (%s)" % (exc,))
    n = st["units"]
    a_counts: Dict[int, int] = {}
    b_counts: Dict[int, int] = {}
    by_a: Dict[int, List[Tuple[int, Tuple[float, float, int, int, int]]]] = defaultdict(list)
    by_b: Dict[int, List[Tuple[int, Tuple[float, float, int, int, int]]]] = defaultdict(list)
    ordered: List[Tuple[Tuple[float, float, int, int, int], bool]] = []
    previous: Optional[Tuple[int, int, int]] = None
    for l in links:
        if l.rank is None or l.b_rank is None:
            raise ValueError("bridge cache: a link of %r has no rank (the build ranks every link both ways)" % (name,))
        row = (l.a_id, l.rank, l.b_id)
        if previous is not None and row <= previous:
            raise ValueError("bridge cache: the links of %r are not in the build's order (a_id, rank, b_id)" % (name,))
        previous = row
        if a_counts.setdefault(l.a_id, l.a_count) != l.a_count or b_counts.setdefault(l.b_id, l.b_count) != l.b_count:
            raise ValueError("bridge cache: a lemma of %r has two counts (%r %r / %r %r)"
                             % (name, l.a_lang, l.a_id, l.b_lang, l.b_id))
        if l.cooc < min_cooc or l.cooc * n <= l.a_count * l.b_count or l.g2 < min_g2:
            raise ValueError("bridge cache: %r %r / %r %r of %r is not a candidate with these parameters"
                             % (l.a_lang, l.a_id, l.b_lang, l.b_id, name))
        if not (l.linked or l.rank <= top_k or l.b_rank <= top_k):
            raise ValueError("bridge cache: %r %r / %r %r of %r is neither in a top-%d nor 1:1"
                             % (l.a_lang, l.a_id, l.b_lang, l.b_id, name, top_k))
        order = _candidate_order(l)
        ordered.append((order, l.linked))
        by_a[l.a_id].append((l.rank, order))
        by_b[l.b_id].append((l.b_rank, order))
    highest: Dict[str, List[int]] = {}                      # per side, each lemma's highest rank
    for side, groups in (("a", by_a), ("b", by_b)):
        highest[side] = []
        for lemma_id, ranked in groups.items():
            ranked.sort()
            ranks = [r for r, _o in ranked]
            top = max(0, min(ranks[-1], top_k))             # ranks 1..top all exist and are all kept
            if len(set(ranks)) != len(ranks) or sum(1 for r in ranks if r <= top) != top \
                    or any(a[1] >= b[1] for a, b in zip(ranked, ranked[1:])):
                raise ValueError("bridge cache: the %s ranks of lemma %r in %r are not the build's"
                                 % (side, lemma_id, name))
            highest[side].append(ranks[-1])
    used_a: Set[int] = set()
    used_b: Set[int] = set()
    for order, linked in sorted(ordered):
        free = order[3] not in used_a and order[4] not in used_b
        if free != linked:
            raise ValueError("bridge cache: the 1:1 links of %r are not competitive linking over its links" % (name,))
        if free:
            used_a.add(order[3])
            used_b.add(order[4])
    if not (st["pairs_counted"] >= st["candidates"] >= st["kept_links"]) or st["a_lemmas"] < len(a_counts) \
            or st["b_lemmas"] < len(b_counts):
        raise ValueError("bridge cache: the stats of %r are below what its links show" % (name,))
    # The candidates the ranks imply.  A lemma has at least as many as its highest rank.  With top_k >= 1 every
    # lemma with a candidate is in a kept link (its rank 1 is kept), a lemma whose highest rank is below top_k
    # has exactly that many (its next one would be kept too) and none has more than the lemmas of the other side.
    # With any top_k, a pair with a candidate has a 1:1 link: the first candidate in the order is always linked.
    least = max(sum(highest["a"]), sum(highest["b"]))
    most = min(sum(r if r < top_k else len(by_b) for r in highest["a"]),
               sum(r if r < top_k else len(by_a) for r in highest["b"])) if top_k >= 1 else st["candidates"]
    if not least <= st["candidates"] <= most or (st["candidates"] and not used_a):
        raise ValueError("bridge cache: the stats of %r count %d candidates; its links allow %d to %d%s"
                         % (name, st["candidates"], least, most, "" if used_a else " and hold no 1:1 link"))


def _lemmas_match(bridge: "Bridge", pack: Any) -> bool:
    """True when every link's ids are lemmas of ``pack`` and its ``a_lemma`` / ``b_lemma`` are their ``lemma``
    strings, as ``_learn_pair`` writes them: its units come from ``LanguagePack.inverted``, which holds only ids
    of the pack's lemma table.  A reused bridge writes ids and strings into the bridge link file."""
    langs: Dict[str, Any] = {}
    seen: Dict[Tuple[str, int], Optional[str]] = {}
    for name in sorted(bridge.links):
        for l in bridge.links[name]:
            for lang, lemma_id, text in ((l.a_lang, l.a_id, l.a_lemma), (l.b_lang, l.b_id, l.b_lemma)):
                key = (lang, lemma_id)
                if key not in seen:
                    lp = langs.get(lang)
                    if lp is None:
                        lp = langs[lang] = pack.lang(lang)
                    lx = lp.lemma(lemma_id)
                    seen[key] = None if lx is None else lx.lemma
                if seen[key] is None or text != seen[key]:
                    return False
    return True


# ---------------------------------------------------------------------------------------------------
# Units
# ---------------------------------------------------------------------------------------------------

def pair_books(a: str, b: str) -> List[str]:
    """Slugs of the books a pair is learned on: books both languages hold (catalogue flags)."""
    a, b = norm_lang(a), norm_lang(b)
    return [bk.slug for bk in all_books() if bk.has(a) and bk.has(b)]


def pair_units(pack: Any, a: str, b: str, aligned_only: bool = True,
               books: Optional[Iterable[str]] = None) -> List[Tuple[int, FrozenSet[int], FrozenSet[int]]]:
    """(anchor, a lemma set, b lemma set) of every unit of a pair, in anchor order."""
    a, b = norm_lang(a), norm_lang(b)
    pa, pb = pack.lang(a), pack.lang(b)
    if pa.postings_status != PRESENT or pb.postings_status != PRESENT:
        return []
    inv_a, inv_b = pa.inverted(), pb.inverted()
    wanted = set(books) if books is not None else set(pair_books(a, b))
    out: List[Tuple[int, FrozenSet[int], FrozenSet[int]]] = []
    if aligned_only:
        from . import mapping
        for slug in [bk.slug for bk in all_books() if bk.slug in wanted]:
            for row in mapping.book_rows(slug):
                if row.langs[a].status != STATUS_ALIGNED or row.langs[b].status != STATUS_ALIGNED:
                    continue
                sa, sb = inv_a.get(row.anchor), inv_b.get(row.anchor)
                if sa and sb:
                    out.append((row.anchor, sa, sb))
        out.sort(key=lambda t: t[0])
        return out
    from .refs import book as book_info
    orders = {book_info(s).order for s in wanted}
    for anchor in sorted(set(inv_a) & set(inv_b)):
        if anchor // 10_000_000 in orders:
            out.append((anchor, inv_a[anchor], inv_b[anchor]))
    return out


# ---------------------------------------------------------------------------------------------------
# Bridge
# ---------------------------------------------------------------------------------------------------

class Bridge:
    """Kept links per pair plus the partner index used by ``compare``."""

    def __init__(self, links: Mapping[str, Sequence[Link]], params: Optional[Mapping[str, Any]] = None,
                 source: Optional[Mapping[str, Any]] = None, stats: Optional[Mapping[str, Any]] = None) -> None:
        self.params = dict(DEFAULT_PARAMS)
        self.params.update(params or {})
        self.source = dict(source or {})
        self.stats = _stats_in_order(dict(stats or {}))  # the build's order, whatever order a cache stored
        self.links: Dict[str, List[Link]] = {k: list(v) for k, v in links.items()}
        self.cache_status: Optional[str] = None      # set by build_or_load only (CACHE_LOADED ...)
        self._index: Dict[Tuple[str, str], Dict[int, List[Link]]] = {}
        self._partners: Dict[Tuple[str, str], Dict[int, FrozenSet[int]]] = {}
        self._build_index()

    # -- index -------------------------------------------------------------------------------------------
    def _build_index(self) -> None:
        idx: Dict[Tuple[str, str], Dict[int, List[Link]]] = defaultdict(lambda: defaultdict(list))
        for name in sorted(self.links):
            for ln in self.links[name]:
                idx[(ln.a_lang, ln.b_lang)][ln.a_id].append(ln)
                idx[(ln.b_lang, ln.a_lang)][ln.b_id].append(ln)
        # the partner rule in exact arithmetic on the integer counts (module docstring), never on the floats
        ratio = exact_ratio(self.params.get("partner_dice_ratio", 0.5))
        for key, by_id in idx.items():
            self._index[key] = {i: sorted(ls, key=lambda l: (-l.g2, -l.dice, l.a_id, l.b_id)) for i, ls in by_id.items()}
            parts: Dict[int, FrozenSet[int]] = {}
            for i, ls in self._index[key].items():
                exact = [dice_exact(l.cooc, l.a_count, l.b_count) for l in ls]
                cut = ratio * max(exact)
                chosen = set()
                for l, d in zip(ls, exact):
                    other = l.b_id if l.a_lang == key[0] else l.a_id
                    if l.linked or d >= cut:
                        chosen.add(other)
                parts[i] = frozenset(chosen)
            self._partners[key] = parts

    @property
    def pair_names(self) -> List[str]:
        return sorted(self.links)

    def links_of(self, x_lang: str, x_id: int, y_lang: str) -> List[Link]:
        """Kept links between lemma ``x_id`` of ``x_lang`` and ``y_lang`` (best first)."""
        return list(self._index.get((norm_lang(x_lang), norm_lang(y_lang)), {}).get(int(x_id), ()))

    def partners(self, x_lang: str, x_id: int, y_lang: str) -> FrozenSet[int]:
        """Lemma ids of ``y_lang`` that count as equivalents of ``x_id`` (see the module docstring)."""
        return self._partners.get((norm_lang(x_lang), norm_lang(y_lang)), {}).get(int(x_id), frozenset())

    def has_entry(self, x_lang: str, x_id: int, y_lang: str) -> bool:
        """True when the lemma has at least one partner in ``y_lang`` (it is 'bridgeable')."""
        return bool(self.partners(x_lang, x_id, y_lang))

    def partners_present(self, x_lang: str, x_id: int, y_lang: str, y_set: Iterable[int]) -> List[int]:
        """Partners of ``x_id`` that occur in ``y_set`` (sorted)."""
        ps = self.partners(x_lang, x_id, y_lang)
        return sorted(ps.intersection(y_set)) if ps else []

    def link(self, x_lang: str, x_id: int, y_lang: str) -> Optional[Link]:
        """The 1:1 competitive link of ``x_id`` towards ``y_lang``, if any."""
        for l in self.links_of(x_lang, x_id, y_lang):
            if l.linked:
                return l
        return None

    def find(self, a_lang: str, a_id: int, b_lang: str, b_id: int) -> Optional[Link]:
        for l in self.links_of(a_lang, a_id, b_lang):
            if {l.a_id, l.b_id} == {int(a_id), int(b_id)}:
                return l
        return None

    # -- serialisation -----------------------------------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return {"schema": SCHEMA, "version": VERSION, "label": LABEL, "params": dict(sorted(self.params.items())),
                "source": self.source, "stats": self.stats,
                "links": {name: [l.to_dict() for l in self.links[name]] for name in sorted(self.links)}}

    def save(self, path: Union[str, Path]) -> Path:
        """Write the cache (gzip when the name ends in ``.gz``), atomically (``lemmatize.write_cache_bytes``)."""
        data = json.dumps(self.to_dict(), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        return write_cache_bytes(path, data)

    @classmethod
    def from_dict(cls, d: Mapping[str, Any]) -> "Bridge":
        """The bridge of a ``to_dict`` / cache payload; scores recomputed from the counts (``Link.from_dict``
        with the pair's ``units`` from ``stats``; without them ``g2`` keeps its stored, rounded value, which
        only orders ``links_of``: partners never depend on it).  ``ValueError`` for what ``to_dict`` never writes:
        ``params`` without every key of ``DEFAULT_PARAMS`` (the constructor would fill them in), ``stats`` not as
        ``_check_stats`` requires, or links not as ``Link.from_dict`` and ``_check_pair_links`` require; and, for
        a pair with ``stats``, links that ``_learn_pair`` cannot have written (``_check_pair_build``).  A pair
        without ``stats`` (a bridge made by hand) is read without that check; ``build_or_load`` never reuses one."""
        # a payload of the wrong shape is refused here (ValueError), never half-read
        if not isinstance(d, Mapping):
            raise ValueError("not a bridge cache (a JSON %s, not an object)" % type(d).__name__)
        if d.get("schema") != SCHEMA:
            raise ValueError("not a bridge cache (schema %r)" % d.get("schema"))
        for key in ("links", "stats", "params", "source"):
            if d.get(key) is not None and not isinstance(d[key], Mapping):
                raise ValueError("bridge cache: %r is not a mapping" % key)
        params = d.get("params")
        if not isinstance(params, Mapping) or not set(DEFAULT_PARAMS) <= set(params):
            raise ValueError("bridge cache: the parameters %r lack some of %s" % (params, ", ".join(DEFAULT_PARAMS)))
        stats, rows_by_pair = d.get("stats") or {}, d.get("links") or {}
        for name, st in stats.items():
            _check_stats(name, st)
        for name, rows in rows_by_pair.items():
            if not isinstance(rows, list) or not all(isinstance(x, Mapping) for x in rows):
                raise ValueError("bridge cache: the links of %r are not a list of link rows" % (name,))
        links = {name: [Link.from_dict(x, unit_count(stats, name)) for x in rows]
                 for name, rows in rows_by_pair.items()}
        for name, ls in links.items():
            _check_pair_links(name, ls, stats.get(name))
            if stats.get(name) is not None:
                _check_pair_build(name, ls, stats[name], params)
        return cls(links, params, d.get("source"), stats)

    @classmethod
    def load(cls, path: Union[str, Path]) -> "Bridge":
        """The bridge of a cache file (``from_dict``): gzip when the file starts with the gzip magic bytes, whatever
        its name (``BRIDGE.JSON.GZ`` on a case-insensitive volume is ``bridge.json.gz``), else plain JSON."""
        data = Path(path).read_bytes()
        if data[:2] == b"\x1f\x8b":
            data = gzip.decompress(data)
        return cls.from_dict(json.loads(data.decode("utf-8")))

    # -- building ----------------------------------------------------------------------------------------
    @classmethod
    def build(cls, pack: Any, pairs: Sequence[Tuple[str, str]] = PAIRS, params: Optional[Mapping[str, Any]] = None,
              books: Optional[Mapping[str, Iterable[str]]] = None) -> "Bridge":
        """Learn the links of ``pairs`` from ``pack``.  ``books`` optionally restricts each pair (by pair name)
        to some books (tests)."""
        prm = dict(DEFAULT_PARAMS)
        prm.update(params or {})
        links: Dict[str, List[Link]] = {}
        stats: Dict[str, Any] = {}
        for a, b in pairs:
            a, b = norm_lang(a), norm_lang(b)
            name = pair_name(a, b)
            t0 = time.perf_counter()
            units = pair_units(pack, a, b, bool(prm["aligned_only"]), (books or {}).get(name))
            links[name], st = _learn_pair(pack, a, b, units, prm)
            st["seconds"] = round(time.perf_counter() - t0, 2)
            stats[name] = st
        return cls(links, prm, source_info(pack), stats)

    @classmethod
    def build_or_load(cls, pack: Any, cache_path: Optional[Union[str, Path]] = None,
                      params: Optional[Mapping[str, Any]] = None) -> "Bridge":
        """Reuse ``cache_path`` when its pack hash and parameters match (``same_params``), it is complete
        (links and stats of every pair and no other, each with its ``units``) and its ids and lemma strings are
        the pack's (``_lemmas_match``), else build (and write it if given, replacing the old file; a bridge whose
        parameters JSON cannot hold, such as a ``Fraction`` ratio, is returned without writing it).  A cache that
        cannot be read (a corrupt gzip stream, not JSON, JSON nested too deeply to decode, numbers that do not
        fit a float, or anything ``Bridge.from_dict`` refuses: a payload of the wrong shape, parameters not all
        stored, a link field or a stats value of the wrong JSON type, scores that do not match their counts,
        links between other languages than their pair's, a lemma pair twice, a lemma in two 1:1 links, stats
        that do not count the links, links that ``_learn_pair`` cannot have written) is rebuilt the same way.
        So is a cache whose ``source`` records no ``pack_rights`` for the current pack's streams (a cache written
        before the licence gate, cb66353 and older, or with that record removed): ``pack.same_cache_source`` would
        accept it whenever the current rights are trivial, but nothing says which streams it was learnt from, so it
        is rebuilt (and rewritten with them) rather than relabelled.  The languages the build reads (``PAIRS``) are
        loaded first (``pack.lang``), so a pack that loads them lazily records the same streams as the pack the
        cache was written from.  A reused cache gets the current ``source``.
        The returned bridge's ``cache_status`` says what happened (``CACHE_LOADED`` / ``CACHE_BUILT`` /
        ``CACHE_BUILT_NOT_SAVED`` / ``CACHE_BUILT_NO_CACHE``), so that a caller need not infer a reuse from the
        file (a rebuild whose save failed leaves the old file, its bytes and its mtime as they were)."""
        prm = dict(DEFAULT_PARAMS)
        prm.update(params or {})
        getter = getattr(pack, "lang", None)
        if callable(getter):                    # as build() does, before source_info records the pack's streams
            for lang in sorted({x for pair in PAIRS for x in pair}):
                getter(lang)
        if cache_path is not None and Path(cache_path).is_file():
            try:
                cached = cls.load(cache_path)
            except (OSError, EOFError, zlib.error, ValueError, KeyError, TypeError, AttributeError, RecursionError,
                    ArithmeticError):
                # unreadable (corrupt gzip, not JSON, nested too deeply: RecursionError), truncated, inconsistent,
                # of the wrong shape or JSON types, or with numbers out of range (a huge count: OverflowError)
                cached = None
            if cached is not None and same_params(cached.params, prm) \
                    and sorted(cached.links) == sorted(cached.stats) == sorted(PAIR_NAMES.values()) \
                    and all(unit_count(cached.stats, name) is not None for name in cached.links):
                current = source_info(pack)
                if _records_rights(cached.source, current) and same_cache_source(cached.source, current) \
                        and _lemmas_match(cached, pack):
                    cached.source = current
                    cached.cache_status = CACHE_LOADED
                    return cached
        bridge = cls.build(pack, params=prm)
        bridge.cache_status = CACHE_BUILT_NO_CACHE
        if cache_path is not None:
            try:
                bridge.save(cache_path)
                bridge.cache_status = CACHE_BUILT
            except (OSError, TypeError, ValueError):              # the cache is an optimisation only
                bridge.cache_status = CACHE_BUILT_NOT_SAVED       # (TypeError: a parameter JSON cannot hold)
        return bridge


def _records_rights(cached: Mapping[str, Any], current: Mapping[str, Any]) -> bool:
    """Whether a cache's ``source`` records ``pack_rights`` for the streams the current ``source`` records them for
    (the same pack files give the same streams).  A cache without them is never reused (``build_or_load``)."""
    rights = cached.get("pack_rights")
    return isinstance(rights, Mapping) and sorted(rights) == sorted(current.get("pack_rights") or {})


def source_info(pack: Any) -> Dict[str, Any]:
    """What a cache was built from, independent of line endings and of gzip bytes (``snapshot.pack_fingerprint``:
    a Windows checkout with ``core.autocrlf`` or a re-compressed pack reuses the cache): the cache algorithm
    version (``VERSION``), the pack manifest's text sha256 (CR LF -> LF) and per pack file the text digest of its
    DECOMPRESSED payload (``None`` when absent); and ``pack_rights`` (``pack.cache_rights``: per stream its
    distribution and whether its content was used), so a bridge learnt from a local-only stream is never reused by
    an open run, which rebuilds it without the stream (``pack.same_cache_source``)."""
    from .snapshot import pack_fingerprint
    fp = pack_fingerprint(pack.pack_dir)
    return {"pack_manifest_sha256": fp["manifest_sha256"], "pack_files": dict(sorted(fp["files"].items())),
            "algorithm_version": VERSION, "pack_rights": cache_rights(pack)}


def _learn_pair(pack: Any, a: str, b: str, units: Sequence[Tuple[int, FrozenSet[int], FrozenSet[int]]],
                prm: Mapping[str, Any]) -> Tuple[List[Link], Dict[str, Any]]:
    n = len(units)
    a_count: Counter = Counter()
    b_count: Counter = Counter()
    pairs: Counter = Counter()
    for _anchor, sa, sb in units:
        a_count.update(sa)
        b_count.update(sb)
        sb_sorted = sorted(sb)
        for x in sorted(sa):
            pairs.update((x, y) for y in sb_sorted)
    min_cooc, min_g2, top_k = int(prm["min_cooc"]), float(prm["min_g2"]), int(prm["top_k"])
    cands: Dict[Tuple[int, int], Tuple[float, float, int]] = {}
    for (x, y), c in pairs.items():
        if c < min_cooc:
            continue
        ax, by = a_count[x], b_count[y]
        if c * n <= ax * by:           # not positively associated
            continue
        g = g2_score(c, ax, by, n)
        if g < min_g2:
            continue
        cands[(x, y)] = (g, dice_score(c, ax, by), c)

    def order(item):
        (x, y), (g, d, c) = item
        return (-g, -d, -c, x, y)

    ranked = sorted(cands.items(), key=order)
    # ranks in both directions
    by_a: Dict[int, List[int]] = defaultdict(list)
    by_b: Dict[int, List[int]] = defaultdict(list)
    for (x, y), _s in ranked:
        by_a[x].append(y)
        by_b[y].append(x)
    rank_a = {(x, y): i + 1 for x, ys in by_a.items() for i, y in enumerate(ys)}
    rank_b = {(x, y): i + 1 for y, xs in by_b.items() for i, x in enumerate(xs)}
    # competitive linking
    linked: Set[Tuple[int, int]] = set()
    used_a: Set[int] = set()
    used_b: Set[int] = set()
    for (x, y), _s in ranked:
        if x in used_a or y in used_b:
            continue
        linked.add((x, y))
        used_a.add(x)
        used_b.add(y)
    keep = {(x, y) for (x, y) in cands if rank_a[(x, y)] <= top_k or rank_b[(x, y)] <= top_k} | linked
    pa, pb = pack.lang(a), pack.lang(b)
    out: List[Link] = []
    for (x, y), (g, d, c) in ranked:
        if (x, y) not in keep:
            continue
        lx, ly = pa.lemma(x), pb.lemma(y)
        out.append(Link(a, x, lx.lemma if lx else "", b, y, ly.lemma if ly else "", c, a_count[x], b_count[y], g, d,
                        rank_a[(x, y)], rank_b[(x, y)], (x, y) in linked))
    out.sort(key=lambda l: (l.a_id, l.rank or 0, l.b_id))
    stats = {"units": n, "a_lemmas": len(a_count), "b_lemmas": len(b_count), "pairs_counted": len(pairs),
             "candidates": len(cands), "kept_links": len(out), "linked": len(linked)}
    return out, stats


__all__ = ["SCHEMA", "VERSION", "LABEL", "PAIRS", "PAIR_NAMES", "DEFAULT_PARAMS", "pair_name", "g2_score",
           "dice_score", "dice_exact", "exact_ratio", "STORED_SCORE_TOLERANCE", "LINK_FIELD_TYPES", "STATS_KEYS",
           "STATS_ORDER", "CACHE_LOADED", "CACHE_BUILT", "CACHE_BUILT_NOT_SAVED", "CACHE_BUILT_NO_CACHE", "Link",
           "same_params", "unit_count", "pair_books", "pair_units", "Bridge", "source_info"]
