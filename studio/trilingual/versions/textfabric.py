"""Minimal reader for ETCBC Text-Fabric (``.tf``) corpora -> one version record, always ``local_only``.

Only what a verse text needs is read: ``otype`` (node types as ranges), ``oslots`` (the slots of each
non-slot node), the section features ``book`` / ``chapter`` / ``verse`` and a word feature (the first
present of ``g_word_utf8``, ``word``, ``surface``, ``text``, ``g_cons_utf8``, ``word_etcbc``) with its
trailer (``trailer_utf8`` / ``trailer``) when there is one.  Nothing from Text-Fabric itself is used or
needed.

TF data lines: ``node<TAB>value`` or just ``value`` (the node is the previous node + 1, starting at 1);
a node spec may be ``n``, ``n-m`` or a comma list of those; values escape ``\\t``, ``\\n`` and ``\\\\``.
Edge features (``oslots``) give ``from<TAB>to`` or just ``to`` (from implicit), ``to`` being a spec.
Book names are ETCBC Latin names (``Reges_I`` = 1 Kings, ``Samuel_I`` = 1 Samuel); numbering is MT.

The owner's ETCBC Peshitta (OT) lives under ``05_Tier5_Quarantined_Syriac_Peshitta_NC``: whatever path or
licence is given, a Text-Fabric record is ``local_only`` (build spec section 6) and never reaches open
output.
"""

from __future__ import annotations

import bisect
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Sequence, Tuple, Union

from . import registry as R
from .sword_versification import slug_for_book_name

WORD_FEATURES = ("g_word_utf8", "word", "surface", "text", "g_cons_utf8", "word_etcbc")
TRAILER_FEATURES = ("trailer_utf8", "trailer")


def parse_spec(spec: str) -> List[int]:
    """``'1-3,7'`` -> [1, 2, 3, 7]."""
    out: List[int] = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return out


def _spec_ranges(spec: str) -> List[Tuple[int, int]]:
    out = []
    for part in spec.split(","):
        part = part.strip()
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            out.append((int(a), int(b)))
        else:
            out.append((int(part), int(part)))
    return out


def unescape(value: str) -> str:
    out = []
    i = 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            out.append({"t": "\t", "n": "\n", "\\": "\\"}.get(nxt, "\\" + nxt))
            i += 2
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _read_lines(path: Path) -> Tuple[Dict[str, str], str, Iterator[str]]:
    """(metadata, kind 'node'|'edge'|'config', data lines iterator)."""
    fh = path.open("r", encoding="utf-8", newline="\n")
    meta: Dict[str, str] = {}
    kind = "node"
    for line in fh:
        line = line.rstrip("\n").rstrip("\r")
        if line.startswith("@"):
            body = line[1:]
            if "=" in body:
                k, v = body.split("=", 1)
                meta[k.strip()] = v
            elif body in ("node", "edge", "config"):
                kind = body
            else:
                meta[body] = ""
            continue
        if line == "":
            break
        # A file without the blank separator: this is already data.
        def chain(first: str = line):
            yield first
            for rest in fh:
                yield rest.rstrip("\n").rstrip("\r")
            fh.close()
        return meta, kind, chain()

    def rest_lines():
        for rest in fh:
            yield rest.rstrip("\n").rstrip("\r")
        fh.close()
    return meta, kind, rest_lines()


def read_node_feature(path: Union[str, Path], want: Optional[set] = None) -> Tuple[Dict[str, str], Dict[int, Any]]:
    """{node: value} of a node feature (``valueType=int`` values become ints).  ``want``: keep only these
    nodes (memory)."""
    meta, kind, lines = _read_lines(Path(path))
    is_int = meta.get("valueType", "str").strip() == "int"
    out: Dict[int, Any] = {}
    prev = 0
    for line in lines:
        if "\t" in line:
            spec, val = line.split("\t", 1)
            nodes = parse_spec(spec) if spec else [prev + 1]
        else:
            nodes, val = [prev + 1], line
        val = unescape(val)
        value: Any = val
        if is_int:
            try:
                value = int(val)
            except ValueError:
                value = None
        for n in nodes:
            if want is None or n in want:
                out[n] = value
        prev = max(nodes)
    return meta, out


def read_otype(path: Union[str, Path]) -> Tuple[Dict[str, str], List[Tuple[int, int, str]]]:
    """``otype`` as sorted ranges ``(first, last, type)``."""
    meta, kind, lines = _read_lines(Path(path))
    out: List[Tuple[int, int, str]] = []
    prev = 0
    for line in lines:
        if "\t" in line:
            spec, val = line.split("\t", 1)
            ranges = _spec_ranges(spec) if spec else [(prev + 1, prev + 1)]
        else:
            ranges, val = [(prev + 1, prev + 1)], line
        val = unescape(val)
        for a, b in ranges:
            out.append((a, b, val))
            prev = max(prev, b)
    out.sort()
    return meta, out


def read_oslots(path: Union[str, Path], want: Optional[set] = None, max_slot: int = 0) -> Dict[int, List[int]]:
    """{node: [slots]} for the non-slot nodes in ``want`` (all when None).  Slots have no ``oslots``, so an
    implicit first node is ``max_slot + 1``."""
    _meta, _kind, lines = _read_lines(Path(path))
    out: Dict[int, List[int]] = {}
    prev = max_slot
    for line in lines:
        fields = line.split("\t")
        if len(fields) == 1:
            froms, to = [prev + 1], fields[0]
        else:
            froms, to = (parse_spec(fields[0]) if fields[0] else [prev + 1]), fields[1]
        if want is None or any(f in want for f in froms):
            slots = parse_spec(to)
            for f in froms:
                if want is None or f in want:
                    out[f] = slots
        prev = max(froms)
    return out


class TfCorpus:
    """A Text-Fabric feature directory, read lazily."""

    def __init__(self, directory: Union[str, Path]):
        self.dir = Path(directory)
        if not (self.dir / "otype.tf").is_file() or not (self.dir / "oslots.tf").is_file():
            raise FileNotFoundError("%s lacks otype.tf / oslots.tf" % self.dir)
        self.otype_meta, self.otype = read_otype(self.dir / "otype.tf")
        self.slot_type = self.otype[0][2] if self.otype else "word"
        self.max_slot = self.otype[0][1] if self.otype else 0

    def feature_path(self, name: str) -> Optional[Path]:
        p = self.dir / (name + ".tf")
        return p if p.is_file() else None

    def nodes_of(self, otype: str) -> List[int]:
        out: List[int] = []
        for a, b, t in self.otype:
            if t == otype:
                out.extend(range(a, b + 1))
        return out

    def word_feature(self, preferred: Optional[Sequence[str]] = None) -> Tuple[Optional[str], Optional[str]]:
        word = next((f for f in (preferred or WORD_FEATURES) if self.feature_path(f)), None)
        trailer = next((f for f in TRAILER_FEATURES if self.feature_path(f)), None)
        return word, trailer

    def verses(self, word_feature: Optional[Sequence[str]] = None) -> Iterator[Tuple[str, int, int, str, str, int]]:
        """(book name, chapter, verse, text, raw, verse node) in node order."""
        vnodes = self.nodes_of("verse")
        bnodes = self.nodes_of("book")
        cnodes = self.nodes_of("chapter")
        want = set(vnodes) | set(bnodes) | set(cnodes)
        oslots = read_oslots(self.dir / "oslots.tf", want, self.max_slot)
        feats: Dict[str, Dict[int, Any]] = {}
        for name in ("book", "chapter", "verse"):
            p = self.feature_path(name)
            feats[name] = read_node_feature(p, want)[1] if p else {}
        wf, tf = self.word_feature(word_feature)
        if wf is None:
            raise FileNotFoundError("%s has none of the word features %s" % (self.dir, ", ".join(WORD_FEATURES)))
        words = read_node_feature(self.dir / (wf + ".tf"))[1]
        trailers = read_node_feature(self.dir / (tf + ".tf"))[1] if tf else {}

        def spans(nodes: List[int], feat: str) -> Tuple[List[int], List[Tuple[int, Any]]]:
            rows = sorted((min(oslots[n]), max(oslots[n]), feats[feat].get(n)) for n in nodes if oslots.get(n))
            return [r[0] for r in rows], [(r[1], r[2]) for r in rows]

        b_starts, b_rows = spans(bnodes, "book")
        c_starts, c_rows = spans(cnodes, "chapter")

        def containing(starts: List[int], rows: List[Tuple[int, Any]], slot: int) -> Any:
            i = bisect.bisect_right(starts, slot) - 1
            if i >= 0 and slot <= rows[i][0]:
                return rows[i][1]
            return None

        for vn in vnodes:
            slots = oslots.get(vn)
            if not slots:
                continue
            first = min(slots)
            book = feats["book"].get(vn) or containing(b_starts, b_rows, first)
            chapter = feats["chapter"].get(vn) or containing(c_starts, c_rows, first)
            verse = feats["verse"].get(vn)
            if book is None or chapter is None or verse is None:
                continue
            parts = []
            for s in sorted(slots):
                w = words.get(s, "")
                t = trailers.get(s, " ") if tf else " "
                parts.append(str(w) + str(t if t is not None else ""))
            raw = "".join(parts)
            text = " ".join(raw.split())
            yield str(book), int(chapter), int(verse), text, raw, vn


def load_record(path: Union[str, Path], licence: Optional[str] = None, language: str = "hbo",
                script: str = "Hebr", record_id: Optional[str] = None, title: Optional[str] = None,
                tier: Optional[int] = None, word_feature: Optional[Sequence[str]] = None,
                naming: str = "etcbc", *, apply_profile: bool = True) -> R.VersionRecord:
    """A Text-Fabric directory -> one record.  ``distribution`` is always ``local_only`` (reason
    ``local_only_source_kind``), whatever the licence, path or ``apply_profile`` (False: numbering
    ``unknown`` instead of ETCBC/MT; the rights are the same)."""
    corpus = TfCorpus(path)
    p = Path(path)
    labels = [{"source": "caller (licence=; restriction only)", "licence": licence, "evidence": False}] if licence else []
    decision = R.decide_rights(labels, tier=tier, path=str(p.absolute()),
                               force_local=[(R.RIGHTS_ALWAYS_LOCAL, "Text-Fabric corpora are always local_only "
                                                                     "(build spec section 6)")])
    decision["profile_applied"] = bool(apply_profile)
    parent = R.safe_name(Path(str(p.absolute())).parent.name)
    rec = R.make_record(
        id=record_id or "tf-" + "-".join(x for x in (parent if parent != "<input>" else "", p.name) if x).lower().replace(" ", "-"),
        title=title or "Text-Fabric corpus %s" % p.name, language=language, script=script,
        classification=language, numbering=R.NUMBERING_ETCBC if apply_profile else R.NUMBERING_UNKNOWN,
        licence=decision["licence"], kind=R.KIND_TEXTFABRIC, source_path=p, tier=tier,
        distribution=R.DISTRIBUTION_LOCAL, licence_decision=decision,
        notes=["Text-Fabric corpora are always local_only (build spec section 6)."],
    )
    rec.edition = {"directory": p.name, "otype_meta": dict(corpus.otype_meta), "slot_type": corpus.slot_type,
                   "slots": corpus.max_slot}
    wf, tf = corpus.word_feature(word_feature)
    rec.edition.update({"word_feature": wf, "trailer_feature": tf})
    books: List[str] = []
    unknown: Dict[str, int] = {}
    for book, c, v, text, raw, node in corpus.verses(word_feature):
        try:
            slug = slug_for_book_name(book, naming)
        except ValueError:
            unknown[book] = unknown.get(book, 0) + 1
            continue
        if slug is None:
            unknown[book] = unknown.get(book, 0) + 1
            continue
        key = (slug, c, v)
        if text:
            rec.verses[key] = R.NativeVerse(slug, c, v, text, raw, "%s %s %d:%d (verse node %d)" % (p.name, book, c, v, node))
            if slug not in books:
                books.append(slug)
        else:
            rec.empty_refs.add(key)
    if unknown:
        rec.notes.append("books not resolved to Studio slugs: %s" % ", ".join("%s (%d)" % kv for kv in sorted(unknown.items())))
    rec.books = tuple(books)
    return rec
