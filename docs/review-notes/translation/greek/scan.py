"""Compare the pinned Saints Greek, Greek–English and prior English editions.

Run from the Studio repository root. With --details, print every
row that needs inspection. A number flag is a review lead, never an emendation.
"""
import argparse
import collections
import csv
import io
import json
import re
import subprocess
import unicodedata
from pathlib import Path

EDITION = "486dbb8d98c5f34605dde0dee64b719dd806009e"
PRIOR = "618988b317bec892c712a2bf9d677465ac743076"
GREEK = "Saints-Greek-Critical-Text"
ENGLISH = "Saints-English-Critical-Text/Saints-Greek-English-Critical-Text"
BENCHMARK = "Saints-English-Critical-Text/Greek-Saints-English"
NUMBERS = {
    "δωδεκα": r"\b(?:twelve|twelfth|dozen|12(?:th)?)\b",
    "τεσσαρακοντα": r"\b(?:forty|fortieth|40(?:th)?)\b",
    "τεσσερακοντα": r"\b(?:forty|fortieth|40(?:th)?)\b",
    "τετταρακοντα": r"\b(?:forty|fortieth|40(?:th)?)\b",
    "πεντηκοντα": r"\b(?:fifty|fiftieth|50(?:th)?)\b",
    "εβδομηκοντα": r"\b(?:seventy|seventieth|threescore and ten|70(?:th)?)\b",
}


def files(ref, folder, suffix=".json"):
    raw = subprocess.check_output(["git", "ls-tree", "-r", "-z", ref, "--", folder])
    result = {}
    for entry in raw.split(b"\0"):
        if entry:
            meta, path = entry.decode().split("\t", 1)
            if path.endswith(suffix):
                result[path] = meta.split()[-1]
    return result


class Blobs:
    """Read exact versions even when local edition files have uncommitted changes."""
    def __init__(self):
        self.proc = subprocess.Popen(["git", "cat-file", "--batch"],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def read(self, oid):
        self.proc.stdin.write(oid.encode() + b"\n")
        self.proc.stdin.flush()
        _, kind, size = self.proc.stdout.readline().split()
        assert kind == b"blob"
        blob = self.proc.stdout.read(int(size))
        assert self.proc.stdout.read(1) == b"\n"
        return blob

    def close(self):
        self.proc.stdin.close()
        self.proc.stdout.close()
        if self.proc.wait():
            raise RuntimeError("git cat-file failed")


def normalized_words(value):
    return re.findall(r"[^\W_]+", value.casefold())


def without_accents(greek):
    return "".join(ch for ch in unicodedata.normalize("NFD", greek.lower())
                   if not unicodedata.combining(ch))


def number_flags(tidy, english):
    words = set(normalized_words(tidy))
    for word, pattern in NUMBERS.items():
        if word in words and not re.search(pattern, english, re.IGNORECASE):
            yield word


def previous_rows(blobs, counters, flags):
    result = collections.defaultdict(list)
    for path, oid in files(PRIOR, BENCHMARK).items():
        if not path.endswith("/verses.json"):
            continue
        book = Path(path).parent.name
        data = json.loads(blobs.read(oid))
        rows = ((row["chapter"], row) for row in data) if isinstance(data, list) else (
            (chapter["chapter"], verse) for chapter in data["chapters"] for verse in chapter["verses"])
        for section, row in rows:
            reference = row.get("reference") or row["ref"]
            if book == "daniel" and section in (13, 14):
                counters["prior rows in separate Old Greek additions"] += 1
                continue
            match = re.fullmatch(r"(?:(.*?) )?(\d+):(\d+[a-z]*)", reference, re.IGNORECASE)
            if match and int(match[2]) == section and (
                not match[1] or match[1].lower().replace(" ", "-") == book
            ):
                key = book, section, match[3].lower()
                result[key].append(row["text"])
            else:
                counters["prior compound or nonstandard reference"] += 1
                flags.append(("prior complex", book, reference))
    return result


def scan(details):
    counters = collections.Counter()
    flags = []
    books = set()
    tested_keys = set()
    blobs = Blobs()
    try:
        prior = previous_rows(blobs, counters, flags)
        sources = files(EDITION, GREEK, ".tsv")
        drafts = files(EDITION, ENGLISH)
        if not (sources and drafts and prior):
            raise RuntimeError("Expected edition folders and prior English at repository root.")
        source_paths_used = set()
        for path, oid in sorted(drafts.items()):
            if not path.endswith("_English_Critical_Text.json"):
                continue
            data = json.loads(blobs.read(oid))
            source_path = path.replace(ENGLISH + "/", GREEK + "/", 1).replace(
                "_English_Critical_Text.json", "_Critical_Text.tsv")
            source_paths_used.add(source_path)
            source = list(csv.DictReader(io.StringIO(blobs.read(sources[source_path]).decode("utf-8-sig")), delimiter="\t"))
            assert all(r["Book"] == data["usfm_code"] and int(r["Chapter"]) == data["chapter"] for r in source), path
            book, chapter = data["book_slug"], data["chapter"]
            books.add(book)
            counters["chapters"] += 1
            original = {r["Verse"]: r["Critical_Text"] for r in source}
            assert len(original) == len(source), source_path
            for row in data["verses"]:
                verse = str(row["verse"])
                key = book, chapter, verse
                assert key not in tested_keys, key
                tested_keys.add(key)
                ref = f"{book} {chapter}:{verse}"
                counters["draft rows"] += 1
                greek = original.pop(verse, None)
                if greek is None or row["source_text"] != greek:
                    counters["missing or differing Greek source"] += 1
                    flags.append(("source", ref, source_path))
                english = row["english_text"]
                if not english.strip():
                    counters["blank English"] += 1
                    flags.append(("empty", ref))
                matches = prior.get(key, [])
                if book == "daniel" and chapter in (13, 14):
                    counters["draft Theodotion addition rows compared separately"] += 1
                elif len(matches) == 1:
                    same = english == matches[0]
                    counters["prior exact text" if same else "prior differing text"] += 1
                else:
                    category = "prior duplicate key" if matches else "no prior exact key"
                    counters[category] += 1
                    flags.append((category, ref))
                if greek is not None:
                    draft_markers = [c for c in english if c in "⟦⟧"]
                    source_markers = [c for c in greek if c in "⟦⟧"]
                    if draft_markers != source_markers:
                        counters["differing bracket sequence"] += 1
                        flags.append(("brackets", ref))
                    tidy = without_accents(greek)
                    nums = list(number_flags(tidy, english))
                    if nums:
                        counters["number candidate verses"] += 1
                        flags.append(("number", ref, *nums))
                    accented = unicodedata.normalize("NFC", greek.lower())
                    if re.search(r"\bο[ὐὔ]\s+μ[ὴή]\b", accented):
                        counters["Greek ou me verses"] += 1
                        if not re.search(
                            r"\b(no|not|nor|neither|none|never|cannot|without|"
                            r"nothing|nowhere|nobody|lest|fail)\b|n['’]t\b", english, re.I
                        ):
                            counters["negative candidate verses"] += 1
                            flags.append(("negation", ref))
            for verse in original:
                counters["Greek rows absent from draft"] += 1
                flags.append(("Greek only", f"{book} {chapter}:{verse}"))
        expected = {path for path in sources if path.endswith("_Critical_Text.tsv")}
        assert source_paths_used == expected, sorted(expected - source_paths_used)
        counters["books"] = len(books)
        counters["prior numeric keys outside draft"] = len(prior.keys() - tested_keys)
        for book, chapter, verse in sorted(prior.keys() - tested_keys):
            flags.append(("prior only", f"{book} {chapter}:{verse}"))
    finally:
        blobs.close()
    print(json.dumps(dict(sorted(counters.items())), indent=2))
    if details:
        for flag in flags:
            print("\t".join(flag))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--details", action="store_true")
    scan(parser.parse_args().details)
