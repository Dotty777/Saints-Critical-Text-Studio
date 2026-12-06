"""Scan the Latin edition pair and compare to the earlier English baseline.

Run from any directory inside the repository. Python 3.10+ and Git required.
"""

import argparse
import collections
import json
import re
import subprocess
import sys
from pathlib import Path


DRAFT = "486dbb8d"
EARLIER = "618988b3"
ENGLISH = "Saints-English-Critical-Text/Saints-Latin-English-Critical-Text"
LATIN = "Saints-Latin-Critical-Text"
LEGACY = "Saints-English-Critical-Text/Latin-English"
NUMBERS = {
    "quattuor": (4, "four"), "quatuor": (4, "four"),
    "quinque": (5, "five"), "septem": (7, "seven"), "octo": (8, "eight"),
    "novem": (9, "nine"), "decem": (10, "ten"), "undecim": (11, "eleven"),
    "duodecim": (12, "twelve"), "viginti": (20, "twenty"),
    "triginta": (30, "thirty"), "quadraginta": (40, "forty"),
    "quinquaginta": (50, "fifty"), "sexaginta": (60, "sixty"),
    "septuaginta": (70, "seventy"), "octoginta": (80, "eighty"),
    "nonaginta": (90, "ninety"), "centum": (100, "hundred"),
}
NEGATIVE = re.compile(
    r"\b(?:no|not|never|neither|nor|none|without|nothing|nobody|cannot|"
    r"unless|lest|only|noone|unworthy|unable|unfit|impossible)\b|n['’]t\b", re.I)
TEENS = {"septem": "seventeen", "octo": "eighteen", "novem": "nineteen"}
LEXICAL_PAIRS = {
    "anathema": (r"\banathema\b", r"\banathema\b"),
    "person and standing": (r"\bperson(am|arum)\b", r"\bperson(s)?\b"),
    "living soul": (r"\banim(a|am|ae)\s+vivent", r"\bliving (and moving )?soul\b"),
    "confusion": (r"\bconfus", r"\bconfusion\b"),
    "excuse": (r"\bexcusa", r"\bexcus"),
}


def files(repository, revision, prefix, suffix):
    result = subprocess.check_output(
        ["git", "ls-tree", "-r", "--format=%(objectname) %(path)",
         revision, "--", prefix], cwd=repository).decode("utf-8")
    entries = (line.split(" ", 1) for line in result.splitlines())
    return {path: oid for oid, path in entries if path.endswith(suffix)}


def load_blob(pipe, oid):
    pipe.stdin.write((oid + "\n").encode("ascii"))
    pipe.stdin.flush()
    _, kind, length = pipe.stdout.readline().split()
    assert kind == b"blob"
    data = json.loads(pipe.stdout.read(int(length)))
    assert pipe.stdout.read(1) == b"\n"
    return data


def words(value):
    return re.findall(r"[^\W_]+", value.casefold().replace("æ", "ae").replace("œ", "oe"))


def normalized(value):
    return " ".join(words(value))


def earlier_english(pipe, paths):
    # A Latin passage can recur. Restrict to the same book and exactly matching
    # normalized Latin and retain only unique occurrences, never the nearest ID.
    by_text = collections.defaultdict(list)
    for path, oid in paths.items():
        data = load_blob(pipe, oid)
        # Some of the individual book files use different metadata schemas.
        slug = path.split("/")[-2]
        for chapter in data["chapters"]:
            for verse in chapter["verses"]:
                if verse.get("latin") and verse.get("english"):
                    by_text[(slug, normalized(verse["latin"]))].append(verse["english"])
    return {key: items[0] for key, items in by_text.items() if len(items) == 1}


def scan(repo, group, limit):
    originals = files(repo, DRAFT, LATIN, "_Critical_Text.json")
    drafts = files(repo, DRAFT, ENGLISH, "_English_Critical_Text.json")
    earlier = files(repo, EARLIER, LEGACY, "/verses.json")
    counts = collections.Counter()
    books = set()
    candidates = collections.defaultdict(list)
    with subprocess.Popen(["git", "cat-file", "--batch"], cwd=repo,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as pipe:
        legacy = earlier_english(pipe, earlier)
        pairs = set()
        for epath, oid in sorted(drafts.items()):
            spath = LATIN + epath[len(ENGLISH):].replace("_English_Critical_Text", "_Critical_Text")
            pairs.add(spath)
            if spath not in originals:
                raise ValueError(f"Missing source for {epath}")
            draft = load_blob(pipe, oid)
            source = load_blob(pipe, originals[spath])
            slug = draft["book_slug"]
            if (source["book_slug"], source["chapter"]) != (slug, draft["chapter"]):
                raise ValueError(f"Chapter identities differ: {epath}")
            books.add(slug)
            counts["chapters"] += 1
            source_rows = {r["verse"]: r for r in source["verses"]}
            draft_rows = {r["verse"]: r for r in draft["verses"]}
            if (source_rows.keys() != draft_rows.keys() or len(source_rows) != len(source["verses"])
                    or len(draft_rows) != len(draft["verses"])):
                raise ValueError(f"Verse count or IDs disagree: {epath}")
            for number, row in draft_rows.items():
                counts["verses"] += 1
                latin = source_rows[number]["critical_text"]
                english = row["english_text"]
                if latin != row["source_text"]:
                    counts["embedded Latin differs verbatim"] += 1
                if not english.strip():
                    counts["empty English"] += 1
                prior = legacy.get((slug, normalized(latin)))
                same = prior is not None and normalized(prior) == normalized(english)
                if prior is not None:
                    counts["unique same-Latin earlier match"] += 1
                    counts["same normalized English on match"] += same
                lw, ew = words(latin), words(english)
                lset, eset = set(lw), set(ew)
                label = f"{source['book_title']} {source['chapter']}:{number}"

                def flag(name, score, info):
                    counts[name] += 1
                    if group == name:
                        candidates[name].append((score, label, info, latin, english, prior))

                anchor = source["versification_anchor"]
                anchor_reading = source_rows[number]["witness_readings"].get(anchor)
                if isinstance(anchor_reading, str) and anchor_reading.strip():
                    counts["nonempty chapter-anchor witness reading"] += 1
                    if normalized(anchor_reading) != normalized(latin):
                        flag("anchor", len(lw), f"{anchor}: {anchor_reading}")
                if len(lw) >= 10 and len(ew) < 0.8 * len(lw):
                    flag("short", len(lw) / max(1, len(ew)), "low English/Latin word count")
                if "non" in lset and not NEGATIVE.search(english):
                    flag("negation", len(lw) / max(1, len(ew)), "no listed English negative")
                # Resolve compounds before testing remaining tokens. Otherwise
                # "decem et octo" would erroneously demand both "ten" and "eight".
                number_latin = " ".join(lw)
                for unit, teen in TEENS.items():
                    if teen in eset or str(10 + NUMBERS[unit][0]) in eset:
                        number_latin = re.sub(rf"\bdecem et {unit}\b", "", number_latin)
                for token in sorted(set(number_latin.split()) & NUMBERS.keys()):
                    value, name = NUMBERS[token]
                    if name not in eset and str(value) not in eset:
                        flag("number", len(lw) / max(1, len(ew)), token)
                for name, (lat_pat, eng_pat) in LEXICAL_PAIRS.items():
                    if re.search(lat_pat, " ".join(lw)) and re.search(eng_pat, " ".join(ew)):
                        flag("idiom", 0, name)
        if set(originals) != pairs:
            raise ValueError("Unpaired Latin chapters")
        pipe.stdin.close()
    for key in ("chapters", "verses", "embedded Latin differs verbatim", "empty English",
                "unique same-Latin earlier match", "same normalized English on match",
                "nonempty chapter-anchor witness reading", "anchor", "short", "number",
                "negation", "idiom"):
        print(f"{key}: {counts[key]}")
    print(f"books: {len(books)}; earlier book files: {len(earlier)}")
    for record in sorted(candidates[group], reverse=True)[:limit]:
        print(json.dumps(record, ensure_ascii=False))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--show", choices=("short", "number", "negation", "idiom", "anchor"))
    parser.add_argument("--limit", type=int, default=12)
    args = parser.parse_args()
    repository = Path(subprocess.check_output(
        ["git", "rev-parse", "--show-toplevel"]).decode().strip())
    scan(repository, args.show, args.limit)
