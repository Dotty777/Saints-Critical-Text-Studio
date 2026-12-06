"""Locate earlier, double-read Hebrew and Latin proposals in the native English draft.

Print one JSON record per proposal. The index is by whole source wording within a
book, independent of verse numbering. Hebrew retains vowel signs. Ambiguous matches
are left for readers. Wording classes compare English, never adjudicate meaning.
"""
import argparse
import csv
from collections import defaultdict
import io
import json
from pathlib import PurePosixPath
import re
import subprocess
import unicodedata


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args])


def source_key(value, language, consonants_only=False):
    value = unicodedata.normalize("NFD", value).casefold()
    if language == "Hebrew":
        pattern = r"[\u05d0-\u05ea]" if consonants_only else r"[\u05d0-\u05ea\u05b0-\u05bc\u05c1\u05c2\u05c7]"
        words = re.split(r"[\s\u05be]+", value)
        tokens = ("".join(re.findall(pattern, word)) for word in words)
        return " ".join(filter(None, tokens))
    plain = "".join(c for c in value if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z]+", plain.replace("æ", "ae").replace("œ", "oe")))


def english_key(value):
    return tuple(re.findall(r"[a-z0-9]+", value.lower().replace("’", "'")))


def compare(studio, revision, companion, language, prior_revision):
    proposal_path = "corrections/2026-11-09-full-review/proposed-english-corrections.json"
    proposals = json.loads(git(companion, "show", prior_revision + ":" + proposal_path))["corrections"]
    folder = f"Saints-English-Critical-Text/Saints-{language}-English-Critical-Text"
    by_source = defaultdict(list)
    by_consonants = defaultdict(list)
    paths = git(studio, "ls-tree", "-r", "--name-only", revision, "--", folder).decode().splitlines()
    with subprocess.Popen(["git", "-C", str(studio), "cat-file", "--batch"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as batch:
        for name in paths:
            if not name.endswith("_English_Critical_Text.tsv"):
                continue
            stem = PurePosixPath(name).parent.name.split("_", 1)[1].lower().replace("_", "-")
            batch.stdin.write((revision + ":" + name + "\n").encode())
            batch.stdin.flush()
            header = batch.stdout.readline().split()
            if len(header) != 3 or header[1] != b"blob":
                raise ValueError(f"Missing chapter {name}")
            data = batch.stdout.read(int(header[2]))
            if batch.stdout.read(1) != b"\n":
                raise ValueError(f"Truncated chapter {name}")
            for v in csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter="\t"):
                key = source_key(v["Source_Critical_Text"], language)
                if key:
                    pair = (v["Chapter"] + ":" + v["Verse"], v["English_Text"])
                    by_source[stem, key].append(pair)
                    if language == "Hebrew":
                        by_consonants[stem, source_key(v["Source_Critical_Text"], language, True)].append(pair)
        batch.stdin.close()
    for i, item in enumerate(proposals, 1):
        key = source_key(item[language.lower()], language)
        choices = by_source.get((item["slug"], key), []) if key else []
        match_basis = "normalized-source"
        if not choices and key and language == "Hebrew":
            choices = by_consonants.get((item["slug"], source_key(item["hebrew"], language, True)), [])
            match_basis = "consonants-only"
        status, english = "source-unmatched", ""
        if len(choices) == 1:
            english = choices[0][1]
            current = english_key(english)
            old, proposed = (english_key(item[k]) for k in ("english", "proposed_english"))
            if current == old == proposed:
                status = "wording-test-inconclusive"
            elif current == old:
                status = "matches-earlier-wording"
            elif current == proposed:
                status = "matches-proposed-wording"
            else:
                status = "reworded"
        elif choices:
            status = "source-ambiguous"
        yield {"language": language, "proposal": i, "book": item["slug"],
               "earlier_ref": item["ref"], "native_refs": [ref for ref, _ in choices],
               "match_basis": match_basis if choices else None,
               "severity_in_prior_review": item["severity"], "comparison": status}, item, english


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("studio")
    parser.add_argument("hebrew_repo")
    parser.add_argument("latin_repo")
    parser.add_argument("--draft", default="486dbb8d")
    args = parser.parse_args()
    for lang, repo, rev in [("Hebrew", args.hebrew_repo, "4b52c781fa6b"),
                            ("Latin", args.latin_repo, "d35cd5d5f743")]:
        for row, _, _ in compare(args.studio, args.draft, repo, lang, rev):
            print(json.dumps(row, ensure_ascii=False))
