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
    Measured on the committed pack (5 Dec 2026), as the separation of the coverage of true verse pairs from
    the coverage of the same a-verse against the next b-verse (content lemmas, POS PREP/CONJ/PART/PRON/ART/DET
    left out; probability that a true pair scores higher): this rule 0.978 (heb-grc), 0.981 (lat-grc), 0.982
    (lat-heb); the 1:1 link alone 0.974 / 0.975 / 0.975; every kept link 0.977 / 0.977 / 0.980.

Measured build (committed pack, default parameters, 5 Dec 2026): heb-grc 22,815 units -> 20,966 kept links
(2,890 linked) in 2.8 s; lat-grc 33,883 units -> 25,871 (3,774) in 3.9 s; lat-heb 22,779 units -> 21,113
(2,923) in 3.0 s; about 10 s in all, plus about 1.3 s to load the pack.

Determinism and cache
    Every iteration is over sorted ids; scores are rounded to 4 decimals only in the output.  ``Bridge.save``
    writes JSON (gzip for ``.gz``) with ``source`` (``source_info``: the cache algorithm version, the text
    sha256 of the pack manifest and the digests of the pack files' decompressed payloads, all line-ending
    independent) and the parameters; ``build_or_load`` reuses a cache only when they match.
"""

from __future__ import annotations

import gzip
import json
import math
import time
from collections import Counter, defaultdict
from dataclasses import dataclass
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
    def from_dict(cls, d: Mapping[str, Any]) -> "Link":
        return cls(str(d["a_lang"]), int(d["a_id"]), str(d["a_lemma"]), str(d["b_lang"]), int(d["b_id"]),
                   str(d["b_lemma"]), int(d["cooc"]), int(d["a_count"]), int(d["b_count"]), float(d["g2"]),
                   float(d["dice"]), None if d.get("rank") is None else int(d["rank"]),
                   None if d.get("b_rank") is None else int(d["b_rank"]), bool(d["linked"]))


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
        self.stats = dict(stats or {})
        self.links: Dict[str, List[Link]] = {k: list(v) for k, v in links.items()}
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
        ratio = float(self.params.get("partner_dice_ratio", 0.5))
        for key, by_id in idx.items():
            self._index[key] = {i: sorted(ls, key=lambda l: (-l.g2, -l.dice, l.a_id, l.b_id)) for i, ls in by_id.items()}
            parts: Dict[int, FrozenSet[int]] = {}
            for i, ls in self._index[key].items():
                best = max(l.dice for l in ls)
                chosen = set()
                for l in ls:
                    other = l.b_id if l.a_lang == key[0] else l.a_id
                    if l.linked or l.dice >= ratio * best:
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
        if d.get("schema") != SCHEMA:
            raise ValueError("not a bridge cache (schema %r)" % d.get("schema"))
        links = {name: [Link.from_dict(x) for x in rows] for name, rows in (d.get("links") or {}).items()}
        return cls(links, d.get("params"), d.get("source"), d.get("stats"))

    @classmethod
    def load(cls, path: Union[str, Path]) -> "Bridge":
        p = Path(path)
        if p.name.endswith(".gz"):
            with gzip.open(p, "rt", encoding="utf-8") as fh:
                return cls.from_dict(json.load(fh))
        return cls.from_dict(json.loads(p.read_text(encoding="utf-8")))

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
        """Reuse ``cache_path`` when its pack hash and parameters match, else build (and write it if given)."""
        prm = dict(DEFAULT_PARAMS)
        prm.update(params or {})
        if cache_path is not None and Path(cache_path).is_file():
            try:
                cached = cls.load(cache_path)
            except (OSError, EOFError, ValueError, KeyError):    # unreadable / truncated cache: rebuild
                cached = None
            if cached is not None and cached.params == prm and same_cache_source(cached.source, source_info(pack)):
                return cached
        bridge = cls.build(pack, params=prm)
        if cache_path is not None:
            try:
                bridge.save(cache_path)
            except OSError:                                       # the cache is an optimisation only
                pass
        return bridge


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
           "dice_score", "Link", "pair_books", "pair_units", "Bridge", "source_info"]
