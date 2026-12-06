"""Inspect pinned Saints Hebrew-English and Hebrew-source JSON without editing either."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
import json
from pathlib import Path
import re
import subprocess
import sys
import unicodedata


REF = "486dbb8d98c5f34605dde0dee64b719dd806009e"
ENGLISH = "Saints-English-Critical-Text/Saints-Hebrew-English-Critical-Text/"
SOURCE = "Saints-Hebrew-Critical-Text/"
ROOT = Path(__file__).resolve().parents[4]
NEGATIVE = re.compile(
    r"\b(?:not|no|nothing|never|neither|nor|none|nobody|nowhere|without|"
    r"unless|lest|fail\w*|lack\w*|refus\w*|unabl\w*|cannot|unable)\b|n['’]t\b", re.I
)
DECADES = {
    "עשר": (20, "twenty", "twentieth"), "שלש": (30, "thirty", "thirtieth"),
    "ארבע": (40, "forty", "fortieth"), "חמש": (50, "fifty", "fiftieth"),
    "שש": (60, "sixty", "sixtieth"), "שבע": (70, "seventy", "seventieth"),
    "שמנ": (80, "eighty", "eightieth"), "תשע": (90, "ninety", "ninetieth"),
}
NUMERALS = {stem + "ים": value for stem, value in DECADES.items()}
NUMERALS.update({"שלושים": DECADES["שלש"], "שמונים": DECADES["שמנ"],
                 "עשרין": DECADES["עשר"], "תלתין": DECADES["שלש"],
                 "ארבעין": DECADES["ארבע"], "חמשין": DECADES["חמש"],
                 "שתין": DECADES["שש"], "שבעין": DECADES["שבע"]})
DECADE_FOR_WORD = {pre + word: value for word, value in NUMERALS.items()
                   for pre in ("", "ו", "כ", "ב", "ל", "מ", "ה", "וכ", "וב", "ול", "וה")}


def consonants(text):
    # The written alternative in parentheses precedes the read form in this edition.
    read = re.sub(r"\([^)]*\)", "", text)
    return "".join(c for c in unicodedata.normalize("NFD", read)
                   if unicodedata.category(c) != "Mn")


def aramaic(book, chapter, verse):
    if book == "daniel":
        return (2, 4) <= (chapter, verse) <= (7, 28)
    if book == "ezra":
        return ((4, 8) <= (chapter, verse) <= (6, 18)
                or (7, 12) <= (chapter, verse) <= (7, 26))
    return (book, chapter, verse) in {("jeremiah", 10, 11), ("genesis", 31, 47)}


def get_blob(reader, path):
    reader.stdin.write(f"{REF}:{path}\n".encode())
    reader.stdin.flush()
    header = reader.stdout.readline().split()
    if len(header) != 3 or header[1] != b"blob":
        raise ValueError(f"Missing blob {path}")
    data = reader.stdout.read(int(header[2]))
    if reader.stdout.read(1) != b"\n":
        raise ValueError(f"Incomplete blob {path}")
    return json.loads(data)


def verses_by_id(chapter, path):
    verses = {int(v["verse"]): v for v in chapter["verses"]}
    if len(verses) != len(chapter["verses"]):
        raise ValueError(f"Duplicate verse IDs in {path}")
    return verses


def inspect():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--flags", action="store_true", help="List all heuristic hits")
    parser.add_argument("--verse", action="append", default=[], help="Inspect slug/chapter/verse")
    parser.add_argument("--by-book", action="store_true")
    parser.add_argument("--parallels", action="store_true", help="List low-overlap repeated source verses")
    args = parser.parse_args()
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    files = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", REF, "--", ENGLISH], cwd=ROOT
    ).decode().splitlines()
    paths = [p for p in files if p.endswith("_English_Critical_Text.json")]
    sources = subprocess.check_output(
        ["git", "ls-tree", "-r", "--name-only", REF, "--", SOURCE], cwd=ROOT
    ).decode().splitlines()
    mapped = {SOURCE + p.removeprefix(ENGLISH).replace("_English_Critical_Text.json",
                                                       "_Critical_Text.json") for p in paths}
    source_paths = {p for p in sources if p.endswith("_Critical_Text.json")}
    if mapped != source_paths:
        raise ValueError(f"Chapter file inventories differ: {sorted(mapped ^ source_paths)}")
    counts, book_sizes = Counter(), Counter()
    counts.update({"source quotation differs": 0, "empty English": 0, "no English king": 0})
    parallels = defaultdict(list)
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as reader:
        try:
            for path in paths:
                eng = get_blob(reader, path)
                source_path = SOURCE + path.removeprefix(ENGLISH).replace(
                    "_English_Critical_Text.json", "_Critical_Text.json"
                )
                heb = get_blob(reader, source_path)
                book, ch = eng["book_slug"], int(eng["chapter"])
                if (book, ch) != (heb["book_slug"], int(heb["chapter"])):
                    raise ValueError(f"Chapter identity differs: {path}")
                rows, originals = verses_by_id(eng, path), verses_by_id(heb, source_path)
                if rows.keys() != originals.keys():
                    raise ValueError(f"Verse sets differ: {path}")
                for v, row in rows.items():
                    ref = f"{book}/{ch}/{v}"
                    src = originals[v]["critical_text"]
                    eng_text = row["english_text"]
                    words = re.findall("[א-ת]+", consonants(src))
                    if len(words) >= 8:
                        eng_words = set(re.findall("[a-z]+", eng_text.lower()))
                        parallels[tuple(words)].append((ref, eng_words))
                    names = sum(bool(re.fullmatch("[ובלכמש]{0,3}יהוה", w)) for w in words)
                    targets = len(re.findall(r"\b(?:LORD|GOD)\b", eng_text))
                    n_neg = any(w in {"לא", "ולא"} for w in words)
                    aram = aramaic(book, ch, v)
                    king = aram and any(w in {"מלכא", "ומלכא", "למלכא", "דמלכא"} for w in words)
                    decades = {DECADE_FOR_WORD[w] for w in words if w in DECADE_FOR_WORD}
                    flags = []
                    if src != row["source_text"]:
                        flags.append("source quotation differs")
                    if not eng_text.strip():
                        flags.append("empty English")
                    if names != targets:
                        flags.append("name count differs")
                        counts["name rows with fewer English targets"] += names > targets
                    if n_neg and not NEGATIVE.search(eng_text):
                        flags.append("no English negative cue")
                    if king and not re.search(r"\bking\b", eng_text, re.I):
                        flags.append("no English king")
                    for number, cardinal, ordinal in sorted(decades):
                        if not re.search(rf"\b(?:{cardinal}|{ordinal}|{number})\b", eng_text, re.I):
                            flags.append(f"check {number}")
                    if ref in args.verse:
                        print(ref, src, eng_text, row["translator_note"], sep="\n")
                    if args.flags and flags:
                        print(f"{ref}\t{' | '.join(flags)}\t{names}/{targets}")
                    counts.update(flags)
                    counts["rows"] += 1
                    counts["source name tokens"] += names
                    counts["name bearing rows"] += bool(names)
                    counts["לא or ולא rows"] += n_neg
                    counts["Aramaic or mixed rows"] += aram
                    if aram:
                        counts[f"Aramaic or mixed in {book}"] += 1
                    counts["Aramaic king rows"] += king
                    counts["decade rows"] += bool(decades)
                    book_sizes[book] += 1
        finally:
            reader.stdin.close()
    print(f"books {len(book_sizes)}, chapters {len(paths)}")
    for key, value in sorted(counts.items()):
        print(f"{key}: {value}")
    if args.by_book:
        for book, value in book_sizes.items():
            print(f"{book}: {value}")
    pair_count, flagged = 0, []
    for instances in parallels.values():
        for (first, left), (second, right) in combinations(instances, 2):
            pair_count += 1
            overlap = len(left & right) / len(left | right) if left or right else 1
            if overlap < 0.75:
                flagged.append((overlap, first, second))
    print(f"Matching Hebrew consonantal verse pairs of eight or more words: {pair_count}")
    print(f"Pairs with English vocabulary overlap below 0.75: {len(flagged)}")
    if args.parallels:
        for score, first, second in sorted(flagged):
            print(f"{score:.3f}\t{first}\t{second}")


if __name__ == "__main__":
    inspect()
