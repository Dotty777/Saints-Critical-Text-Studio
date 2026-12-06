"""Run the Studio Greek-English fidelity report on native chapter drafts.

Point --studio at the local corpus checkout and --tooling at the Round C
checkout containing studio.trilingual. The CLI enforces its local-output rules.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile


def prepare_books(studio, revision, destination):
    pattern = ":(glob)Saints-English-Critical-Text/Saints-Greek-English-Critical-Text/*/*/*_English_Critical_Text.json"
    command = ["git", "-C", str(studio), "archive", "--format=tar", revision, "--", pattern]
    books = defaultdict(list)
    with subprocess.Popen(command, stdout=subprocess.PIPE) as proc:
        with tarfile.open(fileobj=proc.stdout, mode="r|") as stream:
            for member in stream:
                if not member.isfile():
                    continue
                chapter = json.load(stream.extractfile(member))
                slug, number = chapter["book_slug"], chapter["chapter"]
                if not slug or Path(slug).name != slug or slug in (".", ".."):
                    raise ValueError(f"Unexpected book slug {slug!r}")
                for row in chapter["verses"]:
                    books[slug].append({"chapter": number, "ref": f"{number}:{row['verse']}",
                                        "text": row["english_text"]})
        if proc.wait():
            raise RuntimeError("Could not read the English draft at " + revision)
    if not books:
        raise ValueError("No Greek-English chapters at " + revision)
    for slug, rows in books.items():
        folder = destination / slug
        folder.mkdir()
        (folder / "verses.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return len(books), sum(map(len, books.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--studio", type=Path, required=True)
    parser.add_argument("--tooling", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache-dir", type=Path)
    parser.add_argument("--draft", default="486dbb8d")
    args = parser.parse_args()
    studio = args.studio.resolve()
    with tempfile.TemporaryDirectory(prefix="saints-native-greek-") as tmp:
        book_count, verse_count = prepare_books(studio, args.draft, Path(tmp))
        print(f"Loaded {book_count} native books and {verse_count} verse rows.", flush=True)
        cmd = [sys.executable, "-B", "-m", "studio.trilingual", "english", "--all",
               "--english-dir", tmp, "--exports-root", str(studio),
               "--pack-dir", str(studio / "Saints-Concordance-Pack"),
               "--out", str(args.out.resolve()), "--include-local-only"]
        if args.cache_dir:
            cmd.extend(["--cache-dir", str(args.cache_dir.resolve())])
        subprocess.run(cmd, cwd=args.tooling.resolve(), check=True)
