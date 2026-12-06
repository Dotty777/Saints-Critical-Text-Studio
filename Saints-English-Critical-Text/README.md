# Saints English Critical Text: the three English translations

This folder holds the English translations that accompany the Studio's three critical texts:

- `Greek-Saints-English/`: Saints English, the official Saints.Bible translation, made from the Greek (70 books);
- `Hebrew-English/`: the Hebrew–English column of the Saints.Bible Parallel Reader (39 books);
- `Latin-English/`: the Latin–English column of the Saints.Bible Parallel Reader (70 books).

**Read [NOTICE.md](NOTICE.md) first.** These are the owner's own texts. No licence is granted, they are outside the
Studio's licence, and the folder is local only: nothing from it may go into an open output.

## Layout

```
Saints-English-Critical-Text/
  NOTICE.md      licence and origin facts
  SOURCES.json   provenance of every file (repository, commit, source path, git blob SHA-1, SHA-256, size)
  Greek-Saints-English/<book-slug>/<Book>.txt + verses.json
  Hebrew-English/<book-slug>/<Book>.txt + verses.json
  Latin-English/<book-slug>/<Book>.txt + verses.json
```

The book slugs are the source repositories' own folder names, for example `1-chronicles` or `wisdom-of-solomon`.
The longest path, measured from a checkout in a Windows Documents folder, stays well under the 260-character limit.

## Checking the copies

Every file must hash to the git blob SHA-1 recorded in `SOURCES.json`. From the repository root:

```bash
python3 -c "import json,subprocess; s=json.load(open('Saints-English-Critical-Text/SOURCES.json',encoding='utf-8')); bad=[f['dest_path'] for src in s['sources'] for f in src['files'] if subprocess.run(['git','hash-object',f['dest_path']],capture_output=True,text=True).stdout.strip()!=f['git_blob_sha1']]; print('all files match' if not bad else bad)"
```

On Windows, a checkout with `core.autocrlf=true` changes line endings in the working folder only. The committed
files are unchanged, so run this check against a checkout with `core.autocrlf=false`, or compare
`git ls-files -s` with `SOURCES.json` instead.

## Refreshing from newer source commits

1. Pick the new commit of each source repository.
2. Copy only `<book-slug>/<Book>.txt` and `<book-slug>/verses.json` for each book, as unchanged blobs, for example
   `git -C <source repo> cat-file blob <commit>:<path> > <dest>`.
3. Rewrite `SOURCES.json` with the new commits and hashes, and update the counts in `NOTICE.md`.

Never copy the retired Modern English folders or the Traditional English drafts.

## Status

This folder was added on 2026-12-06 as part of a work-in-progress snapshot on the feature branch. The Verse
Inspector English tab, which shows each verse's English beside the Greek, Hebrew or Latin, is still being built
and checked, and will follow in a later commit.
