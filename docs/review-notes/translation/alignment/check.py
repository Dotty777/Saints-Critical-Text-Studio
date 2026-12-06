"""Cross-book, held-out lexical alignment of Saints source and English editions.
Usage: python docs/review-notes/translation/alignment/check.py [Latin|Greek|Hebrew]
Python 3.10+ and Git. No model downloads or third-party packages.
"""
import argparse
import collections
import csv
import heapq
import json
import math
import re
import subprocess
import unicodedata
from dataclasses import dataclass
from pathlib import Path


REVISION = "486dbb8d"
FOLDS = 5


@dataclass
class Row:
    book: int
    slug: str
    chapter: int
    verse: int
    source: tuple
    english: tuple
    starts_lower: bool
    ends_open: bool

    @property
    def ref(self):
        return f"{self.slug} {self.chapter}:{self.verse}"


def tokens(text):
    lowered = text.casefold().replace("æ", "ae").replace("œ", "oe")
    plain = "".join(c for c in unicodedata.normalize("NFD", lowered)
                    if not unicodedata.category(c).startswith("M"))
    return set(re.findall(r"[^\W_]+", plain))


def ids(terms, vocab):
    # Integers keep the corpus-wide co-occurrence counts tractable.
    return tuple(vocab.setdefault(t, len(vocab)) for t in sorted(terms))


def chapter_rows(repo, stream):
    english = f"Saints-English-Critical-Text/Saints-{stream}-English-Critical-Text"
    source = f"Saints-{stream}-Critical-Text"
    vocab_s, vocab_e = {}, {}
    entries = subprocess.check_output(
        ["git", "ls-tree", "-r", "--format=%(objectname) %(path)", REVISION,
         "--", source, english], cwd=repo).decode().splitlines()
    paths = {path: oid for oid, path in (e.split(" ", 1) for e in entries)
             if path.endswith("_Critical_Text.json")}
    rows = []
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=repo,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as p:
        def read(oid):
            p.stdin.write((oid + "\n").encode())
            p.stdin.flush()
            _, kind, n = p.stdout.readline().split()
            assert kind == b"blob"
            obj = json.loads(p.stdout.read(int(n)))
            assert p.stdout.read(1) == b"\n"
            return obj
        for path, oid in paths.items():
            if not path.startswith(english + "/"):
                continue
            src_path = source + path[len(english):].replace("_English_Critical_Text", "_Critical_Text")
            en, src = read(oid), read(paths[src_path])
            if (en["book_slug"], en["chapter"]) != (src["book_slug"], src["chapter"]):
                raise ValueError(f"Chapter mismatch at {path}")
            originals = {r["verse"]: r["critical_text"] for r in src["verses"]}
            verse_ids = [r["verse"] for r in en["verses"]]
            if len(originals) != len(src["verses"]) or len(set(verse_ids)) != len(verse_ids) or set(verse_ids) != originals.keys():
                raise ValueError(f"Unmatched verse IDs at {path}")
            for r in en["verses"]:
                line = r["english_text"].strip(" \t\n\"'“”‘’⟦⟧")
                rows.append(Row(int(path.split("/")[-2][:2]), src["book_slug"], src["chapter"],
                                r["verse"], ids(tokens(originals[r["verse"]]), vocab_s),
                                ids(tokens(line), vocab_e), line[:1].islower(),
                                line.endswith((",", ";", ":", "—"))))
        p.stdin.close()
    return sorted(rows, key=lambda r: (r.book, r.chapter, r.verse))


def fit(train):
    # Vocabulary membership, frequency thresholds and associations all come
    # exclusively from the training books. Only the integer labels are shared.
    sf, ef = collections.Counter(), collections.Counter()
    for row in train:
        sf.update(row.source)
        ef.update(row.english)
    sv = {s for s, n in sf.items() if 3 <= n <= len(train) * 0.25}
    ev = {e for e, n in ef.items() if 3 <= n <= len(train) * 0.25}
    co = collections.defaultdict(collections.Counter)
    for row in train:
        target = [e for e in row.english if e in ev]
        for s in row.source:
            if s in sv:
                co[s].update(target)
    lexicon = {}
    for s, collocations in co.items():
        # Cosine of occurrence sets, discounted for low joint support. Keep
        # up to eight English neighbors above a minimum association score.
        associations = [(n / math.sqrt(sf[s] * ef[e]) * n / (n + 4), e)
                        for e, n in collocations.items() if n >= 3]
        best = {e: w for w, e in heapq.nlargest(8, associations) if w >= 0.075}
        if best:
            lexicon[s] = best
    return lexicon, ev


def score(source, target):
    if not source or not target:
        return 0.0
    target_scores = {}
    source_sum = 0.0
    for weights in source:
        best = 0.0
        for word, strength in weights.items():
            if word in target:
                best = max(best, strength)
                target_scores[word] = max(target_scores.get(word, 0.0), strength)
        source_sum += best
    # Both denominators penalize an accidental match to an unrelated long verse.
    return 2.0 * math.sqrt(source_sum * sum(target_scores.values())) / (len(source) + len(target))


def containment(a, b):
    return len(a & b) / max(1, min(len(a), len(b)))


def group_flags(flags):
    # Consecutive flags must prefer the same offset, stay in the same chapter,
    # and cover neighboring rows of the edition rather than consecutive ranks.
    for start in range(len(flags)):
        if "run" in flags[start]:
            continue
        end = start + 1
        while end < len(flags):
            a, b = flags[end - 1], flags[end]
            if (a["book_chapter"] != b["book_chapter"] or b["index"] != a["index"] + 1
                    or a["direction"] != b["direction"]):
                break
            end += 1
        for f in flags[start:end]:
            f["run"] = end - start
    for f in flags:
        if f["run"] >= 2:
            group = "same-direction run"
        elif f["joint_reversal"]:
            group = "joint reversal"
        elif f["source_overlap"] >= 0.4 and f["english_overlap"] >= 0.4:
            group = "shared vocabulary"
        elif f["open_boundary"]:
            group = "open sentence boundary"
        elif min(f["source_support"], f["english_support"]) <= 5:
            group = "limited lexical support"
        else:
            group = "other neighbor preference"
        f["group"] = group
        del f["index"], f["book_chapter"]
    return flags


def diagnostic(rows, worklist=None):
    totals = collections.Counter()
    fold_sizes = []
    gaps, swaps, joint_reversals = [], [], []
    for fold in range(FOLDS):
        test = [r for r in rows if (r.book - 1) % FOLDS == fold]
        train = [r for r in rows if (r.book - 1) % FOLDS != fold]
        lexicon, ev = fit(train)
        fold_sizes.append((len(train), len(test)))
        by_book = collections.defaultdict(list)
        for r in test:
            by_book[r.book].append(r)
        for verses in by_book.values():
            book_flags = []
            sources = [tuple(lexicon[w] for w in r.source if w in lexicon) for r in verses]
            targets = [frozenset(e for e in r.english if e in ev) for r in verses]
            adequate = [len(s) >= 4 and len(t) >= 4 for s, t in zip(sources, targets)]
            own = [score(s, t) for s, t in zip(sources, targets)]
            cross = {}
            for i in range(1, len(verses)):
                if verses[i].chapter != verses[i - 1].chapter:
                    continue
                cross[i - 1, i] = score(sources[i - 1], targets[i])
                cross[i, i - 1] = score(sources[i], targets[i - 1])
            for i, r in enumerate(verses):
                totals["rows"] += 1
                totals["empty trained source or target"] += not sources[i] or not targets[i]
                totals["adequate"] += adequate[i]
                neighbors = [j for j in (i - 1, i + 1) if (i, j) in cross]
                if neighbors:
                    best = max(neighbors, key=lambda j: cross[i, j])
                    delta = cross[i, best] - own[i]
                    totals["has neighbor"] += 1
                    totals["own exceeds all neighbors"] += delta < -1e-9
                    totals["neighbor ties own"] += abs(delta) <= 1e-9
                    if adequate[i]:
                        totals["adequate with neighbor"] += 1
                        totals["adequate own exceeds all neighbors"] += delta < -1e-9
                        totals["adequate tied"] += abs(delta) <= 1e-9
                        if delta > 1e-9:
                            gaps.append((round(delta, 4), r.ref, verses[best].ref))
                            if worklist is not None:
                                first, second = sorted((i, best))
                                other = verses[best]
                                reverse_delta = cross[best, i] - own[best]
                                book_flags.append(dict(
                                    reference=r.ref, neighbor=other.ref, index=i,
                                    book_chapter=(r.book, r.chapter), direction=best - i,
                                    own=round(own[i], 6), alternative=round(cross[i, best], 6),
                                    gain=round(delta, 6), reverse_gain=round(reverse_delta, 6),
                                    neighbor_adequate=adequate[best],
                                    joint_reversal=adequate[best] and delta + reverse_delta > 1e-9,
                                    source_support=len(sources[i]), english_support=len(targets[i]),
                                    source_overlap=containment(set(r.source), set(other.source)),
                                    english_overlap=containment(set(r.english), set(other.english)),
                                    open_boundary=verses[first].ends_open or verses[second].starts_lower,
                                ))
                # Compare the total score of original and artificially swapped
                # pairings. A reciprocal preference is stricter than a higher total.
                j = i + 1
                if (i, j) in cross:
                    gain_a = cross[i, j] - own[i]
                    gain_b = cross[j, i] - own[j]
                    totals["adjacent pairs"] += 1
                    if adequate[i] and adequate[j]:
                        totals["adequate adjacent pairs"] += 1
                        totals["recover artificial pair swap"] += gain_a + gain_b < -1e-9
                        totals["swap score tied"] += abs(gain_a + gain_b) <= 1e-9
                        if gain_a + gain_b > 1e-9:
                            joint_reversals.append((round(gain_a + gain_b, 4),
                                                    r.ref, verses[j].ref))
                        if min(gain_a, gain_b) > 1e-9:
                            totals["reciprocal preference"] += 1
                            swaps.append((round(min(gain_a, gain_b), 4), r.ref, verses[j].ref))
                # Distant contrast stays in the same book, even for short letters.
                k = (i + len(verses) // 2) % len(verses)
                if k != i:
                    far = score(sources[i], targets[k])
                    totals["has distant control"] += 1
                    totals["own exceeds distant"] += own[i] > far + 1e-9
            if worklist is not None:
                worklist.extend(group_flags(book_flags))
    return {"books": len({r.book for r in rows}), "folds_train_test": fold_sizes,
            "counts": dict(totals), "top_one_way": sorted(gaps, reverse=True)[:10],
            "top_reciprocal": sorted(swaps, reverse=True)[:10],
            "joint_reversals": sorted(joint_reversals, reverse=True)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("streams", nargs="*", metavar="STREAM")
    parser.add_argument("--worklist", type=Path, help="Write all supported flags as reference-only TSV.")
    args = parser.parse_args()
    repo = Path(subprocess.check_output(["git", "rev-parse", "--show-toplevel"]).decode().strip())
    worklist = []
    for stream in args.streams or ("Greek", "Hebrew", "Latin"):
        if stream not in {"Greek", "Hebrew", "Latin"}:
            parser.error(f"Unknown stream {stream}")
        flags = [] if args.worklist else None
        result = diagnostic(chapter_rows(repo, stream), flags)
        print(json.dumps({stream: result}, indent=2), flush=True)
        if flags is not None:
            worklist.extend(dict(stream=stream, **row) for row in flags)
    if args.worklist and worklist:
        with Path(__file__).with_name("reviewed-pairs.tsv").open(encoding="utf-8") as reviewed:
            checked = {}
            scanned = {row["stream"] for row in worklist}
            for entry in csv.DictReader(reviewed, delimiter="\t"):
                if entry["review_kind"] != "directional flag" or entry["stream"] not in scanned:
                    continue
                key = (entry["stream"], entry["reference"], entry["neighbor"])
                if key in checked:
                    raise ValueError(f"Duplicate directional review: {key}")
                checked[key] = entry["verse_order"]
        for row in worklist:
            key = (row["stream"], row["reference"], row["neighbor"])
            row["verse_order_status"] = checked.pop(key)
        if checked:
            raise ValueError(f"Reviewed directional flags absent from scan: {sorted(checked)}")
        with args.worklist.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(worklist[0]), delimiter="\t")
            writer.writeheader()
            writer.writerows(worklist)
