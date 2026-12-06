"""Writers of the trilingual layer's outputs (Markdown, JSON, JSON.gz).  Informational; never a vote.

Every writer goes through a ``ReportWriter`` bound to one explicit output folder (``--out``).  Nothing is
written anywhere else: never into ``studio.db``, ``data/``, a ``Saints-*-Critical-Text`` folder or the
Concordance pack (``check_output_dir`` refuses those -- every corpus / export folder the Studio is configured
to use, ``CTS_OUTPUT_ROOT`` / ``CTS_REPO_ROOT`` and the sibling layouts included, and any folder named like a
corpus or the pack wherever it lies --, an input folder, the repository folder itself and its parents).  Paths
are compared by name and by folder identity, and case-insensitively on a file system that ignores case
(macOS, Windows: ``fs_within``), so a second spelling of the checkout is still the checkout.

Licence gate (build spec section 6).  ``open_only=True`` (the default) is for anything that may be committed
or published: the comparison objects handed in were built through the open gate (``ExportsReader``,
``registry.records(open_only=True)``), the English check is written only when the English source is open,
and local-only material leaves no text, siglum or count behind.  ``open_only=False`` (local reports) is
refused unless the output folder lies OUTSIDE the repository tree, the exports root and every git work tree
(another checkout of the repository included); such a folder gets the marker file ``LOCAL-ONLY-OUTPUT.txt`` and
a banner in every Markdown file.

Output-folder safety (the same rules as ``versions.registry.write_records``).  Every run leaves a run marker
``.trilingual-output.json`` (``RUN_MARKER``: the mode ``open`` | ``local_only`` and every product file with
its sha256 and *scope*, e.g. ``compare:psalms``, ``english:psalms``, ``quotations``).  Before anything is
written (``ReportWriter.begin``):

* an open run refuses a folder whose marker says ``local_only`` (and a local run one marked ``open``);
* a folder holding trilingual product files but no marker (legacy output, or output of a failed copy) is
  refused: its files cannot be verified, so nothing there is overwritten or removed (the message says when
  it holds local-only output);
* a product file the marker does not list, or a listed file whose sha256 no longer matches, makes the run
  refuse the folder (the output can no longer be vouched for).  Operating-system artefacts (``.DS_Store``,
  ``Thumbs.db``, ``desktop.ini``, ``._*``: ``is_os_artefact``) are never products; a text product whose only
  change is LF line ends turned into CR LF (a ``core.autocrlf`` checkout) is unchanged (``digest_matches``);
* a marker that lists a path outside the folder (absolute, ``..``, a backslash: ``unsafe_marker_path``) is
  refused as a whole, and no listed file is hashed or removed through a symbolic link leading out of it;
* open and local-only output never share a folder tree, and output folders do not nest
  (``check_mode_isolation``): a run refuses an ``--out`` inside another output folder (run marker, versions
  export marker or ``LOCAL-ONLY-OUTPUT.txt``) or holding one below it -- of the other mode for every writer
  (``--cache-dir`` and ``versions.registry.write_records`` included), of either mode for a ``ReportWriter``.
  Symbolic links count: a folder the spelling of ``--out`` passes through (``A`` for ``A/link/sub``) is a
  folder above it, links to folders below a local ``--out`` (or a ``--cache-dir``) are followed (each folder
  once), and such a link brings in the folders its target lies in or passes through (``L/pub -> O/summary`` joins
  ``L`` to ``O``); a '..' after a plain name undoes it (``A/../B`` is ``B`` beside ``A``, not inside it);
  ``<out>/versions/records`` is ``--out``'s own export only where it really lies there (the same folder by
  identity, or case-folded where the volume ignores case); a marker name held by a folder (or a link to one)
  counts as the marker, below ``--out`` as above it, and so does a case variant of it where the volume ignores
  case;
* an open run's ``--out`` tree never holds local-only material that carries no output-folder marker: a folder
  holding a local run's caches (a ``--cache-dir`` marked ``local_only``, ``mark_cache_dir``; a
  ``lemmatizer-local.json.gz``; a ``bridge.json.gz`` built from a local-only stream or whose rights cannot be
  read), a download of ``versions fetch`` or a JSON file that says it is local-only (version records copied out
  of a local-only export without its marker) counts as local-only output.  A download is known by its bytes
  everywhere (a file whose size and sha256 -- git blob id for the Saints English -- equal a pinned download of
  the fetch or one of the files holding a pinned CrossWire module's text, under any name; a Saints English file
  whose only change is its line ends, a byte-order mark, a ^Z end-of-file mark or its encoding: UTF-16, cp1252),
  and at and below ``--out`` also inside an archive of any name (ZIP, tar, gzip, bzip2, xz, LZMA, nested) and by
  the fetch's layout (a module ZIP name or its ``.part``, ``english/<book>/<file>``, a module's text files in a
  folder named like it, an unpacked ``mods.d`` of a pinned module); there a file that cannot be opened, an archive
  that cannot be read in full (a ZIP cut before its central directory included) and an archive of a format this
  check cannot read (7-Zip, RAR, zstd, ...) are refused as well, since what they hold is unknown; a folder above
  ``--out`` is never refused for a name alone (a home folder named like a book, a ``Peshitta.zip`` in ``/tmp``).
  ``manifest.json`` is vouched for only when it is an open run's manifest.  A ``--cache-dir`` itself may serve
  runs of both modes;
* an open run's ``--out`` holds no symbolic link, junction, mount point or other name-surrogate reparse point,
  no reparse point of an unknown kind (a OneDrive placeholder, a deduplicated or compressed file keeps its own
  data and is accepted), no entry the folder lists but that cannot be found by that name (Windows: a name
  ending in a dot or a space) and no file with several hard links, whatever it leads to (the writer never makes
  one; a copy that follows it would publish its target), and no input of the run, however the input is spelt
  (by real path, and by file identity below ``--out``: a bind mount); the folder tree is walked without
  following anything.  The run's own ``--cache-dir`` holding only caches may lie inside it;
* the folder's own markers count too, for ``--out`` and ``--cache-dir`` alike (``_refuse_own_markers``): a
  local run's ``--cache-dir`` that is an open output folder, or an open ``--out`` that is a local-only versions
  export, is refused; a ``ReportWriter`` also refuses a folder that is a versions export of its own (an export
  marker at its top);
* a run marker that is not a regular file (a folder, a symbolic link, a FIFO), or a summary, manifest,
  ``LOCAL-ONLY-OUTPUT.txt`` or ``versions/records`` export marker that is not, is refused before anything is
  written.

Every file is written atomically (``_write_file``): into ``<name>.tmp-<pid>`` in the same folder, then moved into
place, so a kill, a full disk or a sharing violation never leaves a product, the manifest or the run marker
half-written.  A hard kill can leave such a temporary file behind; it is never a product (``is_product_rel``), and
an open run checks it like any other file that is not a product (a cut ``.json.gz.tmp-<pid>`` is refused, with the
advice to delete it).

A run *claims* the scopes it recomputes (``compare --book psalms`` claims ``compare:psalms`` and its chapter
scopes; ``english`` claims ``english:<book>`` even when the English is withheld from open output).  After the
run (``ReportWriter.remove_stale``), the files of a claimed scope that this run did not rewrite are *stale*:
they are removed when their sha256 still equals the marker's, and otherwise the run FAILS (``OutputRefused``,
asking for a fresh ``--out``) -- it never reports success with stale files present.  Files of scopes the run
did not claim are kept (runs accumulate: ``compare --book ruth`` then ``--book psalms`` into one folder).
``compare --chapter`` writes per-chapter JSON (``<NN_Book>_<CC>_Trilingual.json.gz``, scope
``compare:<book>:<chapter>``) and never the book JSON; a whole-book run supersedes (removes) those, and a
chapter run into a folder holding the whole-book comparison of that book is refused by the CLI (the book JSON
would no longer match the chapter files).  Version records (``versions import``) are written by
``versions.registry.write_records`` into ``versions/records/`` with its own export marker and isolation.

Layout of an output folder::

    <out>/.trilingual-output.json                     run marker (mode, files, sha256, scopes)
    <out>/TRILINGUAL-SUMMARY.md                       measured counts of every section present
    <out>/manifest.json                               reproducibility manifest of the last run (manifest.py)
    <out>/summary/<section>.json                      per-section counts the summary is built from
    <out>/<division>/<NN_Book>/<NN_Book>_<CC>_Trilingual.md     one per Saints chapter (``compare``)
    <out>/<division>/<NN_Book>/<NN_Book>_Trilingual.json.gz     one per book (``compare --book``)
    <out>/<division>/<NN_Book>/<NN_Book>_<CC>_Trilingual.json.gz  one per chapter (``compare --chapter``)
    <out>/quotations/NT-OT-Quotations.json.gz / .md   quotation index (``quotations``)
    <out>/english/<division>/<NN_Book>/<NN_Book>_English_Check.md / .json.gz   (``english``)
    <out>/versions/VERSIONS-SUMMARY.md / versions-summary.json  (``versions``); records/ (``versions import``)
    <out>/bridge/BRIDGE-SUMMARY.md / bridge-summary.json / trilingual-bridge.json.gz  (``bridge build``)
    <out>/witnesses/WITNESS-MANIFEST.md / witness-manifest.json  (``manifest``)

Division / ``NN_Book`` / chapter padding follow the chapter exports (``studio.exporter``:
``<division>/<folder_name>/<folder_name>_<CC:02d>_...``).

Determinism.  JSON is written with a fixed key order (the producers' insertion order), ``ensure_ascii=False``
and ``\\n`` line ends; gzip with ``mtime=0`` and no file name; timings (``seconds`` fields) are removed and
kept for the manifest only.  Two runs on the same inputs give the same files apart from ``manifest.json``
(compare JSON.gz by its decompressed content: gzip bytes may differ between zlib builds).  Provenance is
portable: absolute input paths are replaced by labels such as ``<english-dir>/Joel.txt``
(``ReportWriter.add_label``) in every file written; no absolute path, drive letter or user name is written.

Field contract (apparatus lexical comparison, shared with ``compare.py`` and ``english.py``): each Greek
apparatus unit carries ``lexical_relation`` ``same`` | ``different`` | ``undetermined``; this module counts and
renders that field (``unit_lexical_relation``), never infers sameness from ``distinct_lemmas``.  The Markdown
labels the relation statistical, says ``same lemmas`` and adds ``function words differ`` where the unit's
``function_words_differ`` is True; the summary states the rule as ``compare.LEXICAL_BASIS`` (the unit's
``lexical_basis`` in the JSON: one text for both) and counts the ``same`` units whose function words differ
(``same_function_words_differ`` in the section's ``apparatus`` counts).
"""

from __future__ import annotations

import fnmatch
import gzip
import hashlib
import io
import json
import os
import posixpath
import re
import stat
import struct
import sys
import tarfile
import time
import unicodedata
import zipfile
import zlib
from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath, PureWindowsPath
from typing import Any, Dict, Iterable, List, Mapping, Optional, Sequence, Set, Tuple, Union

from .. import catalog
from .exports import DISTRIBUTION_LOCAL, DISTRIBUTION_OPEN, EXPORT_DIRS, default_exports_root
from .manifest import GENERATOR, GENERATOR_VERSION, display_path, is_within, repo_root, sha256_bytes, sha256_file
from .refs import LANGS, SOURCE_NUMBERING, STATUSES, book as book_info, cv

SCHEMA_BOOK = "saints-trilingual-book/v1"
SCHEMA_CHAPTER = "saints-trilingual-chapter/v1"
SCHEMA_QUOTATIONS = "saints-trilingual-quotations/v1"
SCHEMA_SECTION = "saints-trilingual-summary-section/v1"
SCHEMA_VERSIONS = "saints-trilingual-versions-summary/v1"
SCHEMA_BRIDGE = "saints-trilingual-bridge-summary/v1"

SUMMARY_NAME = "TRILINGUAL-SUMMARY.md"
MANIFEST_NAME = "manifest.json"
LOCAL_MARKER = "LOCAL-ONLY-OUTPUT.txt"
SECTIONS_DIR = "summary"

LABEL_NEVER_VOTE = "informational comparison (never a vote)"
LANG_NAMES = {"greek": "Greek", "hebrew": "Hebrew", "latin": "Latin"}
PAIR_NAMES = {"heb-grc": "Hebrew–Greek", "lat-grc": "Latin–Greek", "lat-heb": "Latin–Hebrew"}
PAIR_SIDES = {"heb-grc": ("Hebrew", "Greek"), "lat-grc": ("Latin", "Greek"), "lat-heb": ("Latin", "Hebrew")}

STATUS_HELP = {
    "aligned": "a mapping exists and nothing makes it doubtful",
    "missing_material": "the source covers the book but has no counterpart text here",
    "missing_data": "no data for this language / witness here (book absent, file absent, not loaded)",
    "uncertain_alignment": "a mapping exists but is doubtful (shared source verse, sources disagree, low "
                           "lexical coverage below the stated threshold)",
}

#: Show at most this many lemmas per list in Markdown (the JSON has all of them).
MD_LIST_LIMIT = 12


class OutputRefused(ValueError):
    """An output folder (or a local-only write) the licence / safety rules do not allow."""


# ---------------------------------------------------------------------------------------------------
# Output folder rules
# ---------------------------------------------------------------------------------------------------

def protected_dirs(exports_root: Any = None, pack_dir: Any = None) -> List[Path]:
    """Folders no output may go into: ``data/`` (and ``CTS_DATA_DIR``), the Concordance pack folder(s), and
    every corpus / export folder the Studio is configured to use, wherever it lies: the
    ``Saints-*-Critical-Text`` / ``Saints-*-Research-Texts`` folders of the repository, of its parent folder
    (the legacy sibling layout), of ``CTS_REPO_ROOT`` and ``CTS_OUTPUT_ROOT`` (read now, like ``CTS_DATA_DIR``,
    and as ``catalog`` read them at import) and of the exports root; ``catalog.CRITICAL_OUTPUT_ROOTS`` and the
    research roots; the translation repositories (``catalog.LATIN_TRANSLATION_ROOT``, the sibling
    ``{Greek,Hebrew,Latin}-Translation`` folders and ``CTS_EN_{GREEK,HEBREW,LATIN}_REPO``).  Folders that do
    not exist (yet) are listed too.  ``check_output_dir`` also refuses any folder below one whose name is a
    corpus / pack name (``PROTECTED_NAME_PATTERNS``), wherever it lies."""
    root = repo_root()
    out: List[Path] = [root / "data", Path(catalog.DATA_DIR), root / "Saints-Concordance-Pack"]
    env_data = os.environ.get("CTS_DATA_DIR")
    if env_data:
        out.append(Path(env_data))           # the data folder a Studio started now would use
    # the corpus / export folders catalog resolved at import (its environment then)
    out.extend(Path(p) for p in getattr(catalog, "CRITICAL_OUTPUT_ROOTS", {}).values())
    for name in ("GREEK_RESEARCH_ROOT", "HEBREW_RESEARCH_ROOT", "LATIN_RESEARCH_ROOT", "LATIN_TRANSLATION_ROOT"):
        p = getattr(catalog, name, None)
        if p is not None:
            out.append(Path(p))
    corpus_bases = [root, root.parent, Path(catalog.REPO_ROOT)]
    env_repo = os.environ.get("CTS_REPO_ROOT")
    if env_repo:
        corpus_bases.append(Path(env_repo))   # the corpora a Studio started now would read
    bases = corpus_bases + [Path(catalog.OUTPUT_ROOT)]
    env_out = os.environ.get("CTS_OUTPUT_ROOT")
    if env_out:
        bases.append(Path(env_out))           # where a Studio started now would export
    if exports_root is not None:
        bases.append(Path(exports_root))
    titles = ("Greek", "Hebrew", "Latin")
    for base in bases:
        out.extend(base / name for name in EXPORT_DIRS.values())
        out.extend(base / ("Saints-%s-Research-Texts" % t) for t in titles)
        try:
            out.extend(p for pat in ("Saints-*-Critical-Text", "Saints-*-Research-Texts") for p in base.glob(pat)
                       if p.is_dir())
        except OSError:
            pass
    for base in corpus_bases:
        out.extend(base / ("%s-Translation" % t) for t in titles)
    for t in titles:
        env_en = os.environ.get("CTS_EN_%s_REPO" % t.upper())
        if env_en:
            out.append(Path(env_en))
    if pack_dir is not None:
        out.append(Path(pack_dir))
    seen, uniq = set(), []
    for p in out:
        key = str(p)
        if key not in seen:
            seen.add(key)
            uniq.append(p)
    return uniq


#: Folder names whose contents no output may go into, wherever they lie (compared case-insensitively on every
#: platform): the corpora and exports (``Saints-*-Critical-Text``, legacy ``Saints-*-Research-Texts`` and the
#: pre-rebrand ``Gemini-*`` names that ``parsers.resolve_corpus_path`` still finds) and the Concordance pack.
PROTECTED_NAME_PATTERNS = ("saints-*-critical-text", "saints-*-research-texts", "gemini-*-critical-text",
                           "gemini-*-research-texts", "saints-concordance-pack")


def protected_name(path: Union[str, Path]) -> Optional[str]:
    """The first component of ``path`` (itself or a parent) whose name is a protected corpus / pack name
    (``PROTECTED_NAME_PATTERNS``, case-insensitive), or None."""
    for part in Path(path).parts:
        folded = part.casefold()
        if any(fnmatch.fnmatchcase(folded, pat) for pat in PROTECTED_NAME_PATTERNS):
            return part
    return None


# -- path identity: one folder, several spellings ---------------------------------------------------------
#
# ``Path.resolve`` resolves symbolic links but keeps the case (and the Unicode normalisation) of every name as
# typed, and ``PosixPath`` compares strings exactly -- also on macOS, whose default volume (APFS) ignores case
# and normalisation.  So '~/saints-critical-text-studio' and '~/Saints-Critical-Text-Studio' name the same
# folder there but compare unequal.  The checks below therefore also compare existing folders by identity
# (st_dev, st_ino), and, on a file system that ignores case, compare NFC case-folded spellings.  On a
# case-sensitive file system (Linux) only the identity test is added: a case variant is a different folder.

def _nearest_existing(p: Path) -> Path:
    cur = p
    while not os.path.exists(cur) and cur != cur.parent:
        cur = cur.parent
    return cur


#: Swaps the case of the ASCII letters only: every volume that ignores case folds 'a' and 'A' together, while
#: other letters fold differently from one volume to the next ('ß'.swapcase() is 'SS', which NTFS does not
#: take for 'ß'; macOS and ciopfs do).
_ASCII_SWAP = str.maketrans("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ",
                            "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")


def _case_insensitive_fs(path: Union[str, Path]) -> bool:
    """True when the file system holding ``path`` (its nearest existing folder) ignores case in names: probed by
    looking the nearest existing name that has ASCII letters up again with the case of those letters swapped
    (``Weiß`` -> ``wEIß``; a name without an ASCII letter is skipped and its parent decides).  Decided from the
    parent folder's entries, not from file numbers (a FUSE or CIFS ``noserverino`` volume gives each spelling its
    own inode number): the other spelling is found (``os.path.lexists``) although the folder does not list both
    spellings as entries (names compared NFC-normalised).  Where the folder cannot be listed, the entries' identity
    (``lstat``: a symbolic link of that other spelling is not the same entry) decides.  With no name that has
    an ASCII letter, the platform's default (Windows and macOS: case-insensitive)."""
    cur = _nearest_existing(Path(path))
    for a in [cur, *cur.parents]:
        name = a.name
        swapped = name.translate(_ASCII_SWAP)
        if name and swapped != name:
            other = a.with_name(swapped)
            try:
                if not os.path.lexists(other):
                    return False                 # the other spelling names nothing: case matters here
                if os.path.samestat(os.lstat(a), os.lstat(other)):
                    return True                  # one entry, two spellings
                listed = {unicodedata.normalize("NFC", n) for n in os.listdir(a.parent)}
            except (OSError, ValueError):
                return False
            # both spellings are found: on a case-sensitive volume they are two entries, both listed; on one that
            # ignores case they are one entry, stored under one spelling (at most one of the two is listed)
            return not {unicodedata.normalize("NFC", name), unicodedata.normalize("NFC", other.name)} <= listed
    return sys.platform in ("win32", "darwin", "cygwin") or os.name == "nt"


def _fold_key(p: Union[str, Path]) -> str:
    return unicodedata.normalize("NFC", os.path.normcase(os.fspath(p))).casefold()


def _key_within(key: str, parent_key: str) -> bool:
    if key == parent_key:
        return True
    base = parent_key if parent_key.endswith(os.sep) else parent_key + os.sep
    return key.startswith(base)


class _PathProbe:
    """One resolved path and what identifies it on disk: the (st_dev, st_ino) of its nearest existing folder and
    of each parent, and whether that file system ignores case."""

    def __init__(self, path: Union[str, Path]) -> None:
        self.path = Path(path).expanduser().resolve()
        cur = _nearest_existing(self.path)
        #: identity -> (the existing folder that has it, the spelling of this path below that folder): this path's
        #: own folders first, then those of each spelling a bind mount of a sub-folder gives it (``aliases``)
        self.chain: Dict[Tuple[int, int], Tuple[Path, Path]] = {}
        for a in [cur, *cur.parents]:
            i = self._identity(a)
            if i is not None:
                self.chain.setdefault(i, (a, self.path))
        #: this path spelt through the other mounts of a bind-mounted sub-folder it lies in (``_bind_aliases``)
        self.aliases: List[Path] = [a.joinpath(*self.path.parts[len(cur.parts):]) for a in _bind_aliases(cur)]
        for alias in self.aliases:
            for a in alias.parents:
                i = self._identity(a)
                if i is not None:
                    self.chain.setdefault(i, (a, alias))
        self.own = self._identity(self.path)           # None when the path does not exist (yet)
        self.fold = _case_insensitive_fs(self.path)

    @staticmethod
    def _identity(p: Path) -> Optional[Tuple[int, int]]:
        """(st_dev, st_ino) of an existing folder; None when it does not exist or the file system gives no file
        numbers (st_ino 0, e.g. FAT on Windows: identity says nothing there)."""
        try:
            st = os.stat(p)
        except (OSError, ValueError):
            return None
        return (st.st_dev, st.st_ino) if st.st_ino else None

    def _below(self, other: Path) -> Optional[Tuple[Tuple[str, ...], Tuple[str, ...]]]:
        """Where ``other`` (resolved) meets this path on disk: (this path's names below the shared folder,
        ``other``'s names below it), or None.  The shared folder is ``other``'s nearest existing folder, found
        among this path's existing folders by identity -- so a folder that does not exist yet (``data/``,
        ``CTS_DATA_DIR``) is still found when this path reaches its existing parent by another spelling (a
        second mount, a bind mount)."""
        e = _nearest_existing(other)
        ident = self._identity(e)
        found = self.chain.get(ident) if ident is not None else None
        if found is None:
            return None
        x, spelling = found
        try:
            return spelling.relative_to(x).parts, other.relative_to(e).parts
        except ValueError:
            return None

    def _names_equal(self, a: Sequence[str], b: Sequence[str]) -> bool:
        if len(a) != len(b):
            return False
        if self.fold:
            return all(_fold_key(x) == _fold_key(y) for x, y in zip(a, b))
        return tuple(a) == tuple(b)

    def within(self, parent: Union[str, Path]) -> bool:
        """True when this path is ``parent`` or lies below it, by name, by folder identity (also when ``parent``
        does not exist yet: its nearest existing folder by identity, then the names below it) or (file system
        ignoring case) by case-folded name; also through a bind mount of a sub-folder (``aliases``)."""
        if is_within(self.path, parent) or any(is_within(a, parent) for a in self.aliases):
            return True
        try:
            rq = Path(parent).expanduser().resolve()
        except (OSError, RuntimeError):
            return False
        met = self._below(rq)
        if met is not None:
            mine, theirs = met
            if self._names_equal(mine[:len(theirs)], theirs):
                return True
        return self.fold and _key_within(_fold_key(self.path), _fold_key(rq))

    def same(self, other: Union[str, Path]) -> bool:
        """True when this path and ``other`` name the same folder (see ``within``)."""
        try:
            ro = Path(other).expanduser().resolve()
        except (OSError, RuntimeError):
            return False
        if ro == self.path:
            return True
        if self.own is not None and self._identity(ro) == self.own:
            return True
        met = self._below(ro)
        if met is not None and self._names_equal(*met):
            return True
        return self.fold and _fold_key(self.path) == _fold_key(ro)


def fs_within(path: Union[str, Path], parent: Union[str, Path]) -> bool:
    """``manifest.is_within`` that also holds when the file system gives one folder several spellings (case on
    macOS / Windows volumes, Unicode normalisation on macOS, a second mount of the same folder): existing folders
    are compared by identity, and on a case-insensitive file system names are compared case-folded."""
    return _PathProbe(path).within(parent)


def _is_git_entry(p: Path) -> bool:
    """True when the entry ``p`` (a folder's ``.git``) makes that folder a git work tree: a folder holding
    ``HEAD`` (git itself also wants ``objects`` and ``refs``), or a file whose first line starts with ``gitdir:``
    (a linked work tree, a submodule).  An entry that cannot be examined counts (fail closed); an empty folder or a
    file without that line is not a repository to git, and a special file (FIFO) is never opened."""
    try:
        st = os.stat(p)
    except (FileNotFoundError, NotADirectoryError):
        return False
    except (OSError, ValueError):
        return True
    try:
        if stat.S_ISDIR(st.st_mode):
            return os.path.lexists(p / "HEAD")
        if stat.S_ISREG(st.st_mode):
            with open(p, "rb") as fh:
                return fh.read(1024).startswith(b"gitdir:")
    except (OSError, ValueError):
        return True
    return False


def git_work_tree(path: Union[str, Path]) -> Optional[Path]:
    """The nearest folder at or above ``path`` (resolved) that holds a ``.git`` entry git would use
    (``_is_git_entry``: a folder holding ``HEAD``, or the ``gitdir:`` file of a linked work tree or submodule), or
    None: the git work tree ``path`` lies in, where ``git add`` can pick it up (a ``.gitignore`` entry is not
    consulted).  A work tree whose git folder lies elsewhere without a ``.git`` entry (``GIT_DIR`` /
    ``--work-tree``) is not seen."""
    rp = Path(path).expanduser().resolve()
    for a in (rp, *rp.parents):
        if _is_git_entry(a / ".git"):
            return a
    return None


def check_output_dir(out: Union[str, Path], *, open_only: bool = True, exports_root: Any = None,
                     pack_dir: Any = None, inputs: Iterable[Any] = (), run_output: bool = False) -> Path:
    """The resolved output folder, or ``OutputRefused`` saying why it may not be used.

    Refused: a folder inside ``data/`` / ``CTS_DATA_DIR``, a corpus / export folder or a pack folder
    (``protected_dirs``, and any folder below one named like a corpus or the pack, ``protected_name``); the
    repository folder itself or one of its parents (outputs would be scattered over the checkout); the exports
    root, ``CTS_OUTPUT_ROOT`` or ``CTS_REPO_ROOT`` itself; an input folder (``inputs``) or a folder inside one,
    also when that input folder does not exist yet (``--out`` equal to ``--cache-dir`` on a first run); with
    ``open_only=True`` a folder that holds an input (``inputs``: a file or folder at or below it, or a link there to
    one; ``_refuse_held_input``), except a cache folder holding only caches (``ReportWriter`` adds the exports root
    and the pack folder; its ``begin`` also refuses an input below ``--out`` by identity, and any link), or that lies
    in a folder holding an input which is a download of ``versions fetch`` by its bytes, whatever its name
    (``_pinned_download``: a renamed CrossWire ZIP, say); with
    ``open_only=False`` any folder inside the repository, inside the exports root (``exports_root``, else
    ``exports.default_exports_root()``) or inside any git work tree (``git_work_tree``: another checkout, say);
    with ``open_only=True`` a folder holding local-only output (``LOCAL-ONLY-OUTPUT.txt``); a folder whose own
    marker -- run marker, ``LOCAL-ONLY-OUTPUT.txt``, versions export marker at its top or (no run marker) in its
    ``versions/records`` -- states the other mode or an unknown one, or is not a regular file
    (``_refuse_own_markers``: so a local run's ``--cache-dir`` is never an open output folder, and an open
    ``--out`` never a local-only versions export); and
    a folder that would mix open and local-only output in one folder tree (``check_mode_isolation``).  Paths are
    compared by name and by folder identity, case-insensitively where the file system ignores case
    (``fs_within``), and -- where ``out`` lies on a bind mount of a sub-folder (Linux mount table) -- also by the
    folder's other spelling (``_PathProbe.aliases``: ``--out /mnt/V`` after ``mount --bind T/sub /mnt/V`` lies inside
    the input folder ``T``).

    ``run_output=True`` (``ReportWriter``: ``out`` is a run's ``--out``, never a cache folder): with ``open_only`` the
    folder tree is first walked WITHOUT following anything, and refused when it holds a symbolic link, a junction, a
    mount point or a reparse point that is a name surrogate or of an unknown kind, an entry listed but not found by its
    name, a file with several hard links, or an input of the run by identity (``_refuse_links_below``;
    the exports root and the pack folder count as inputs), before the tree is checked for output of the other mode
    (which follows links: ``check_mode_isolation``).

    The same function checks ``--out``, a run's ``--cache-dir`` and the cache of ``versions fetch``
    (``open_only=False``): its messages say "nothing was written there", about the folder refused."""
    if out is None or str(out).strip() == "":
        raise OutputRefused("an explicit output folder (--out) is required")
    inputs = list(inputs)                            # read twice below
    p = Path(out).expanduser()
    rp = p.resolve()
    probe = _PathProbe(rp)
    #: said where a rule holds only through a bind mount of a sub-folder (``_PathProbe.aliases``)
    bind = ("" if not probe.aliases else " (%s is also %s, through a bind mount)"
            % (rp, ", ".join(str(a) for a in probe.aliases)))
    root = repo_root()
    named = protected_name(rp)
    if named is not None:
        raise OutputRefused("refusing to write into %s (inside a corpus / Concordance pack folder named %s)"
                            % (rp, named))
    for prot in protected_dirs(exports_root, pack_dir):
        if probe.within(prot):
            raise OutputRefused("refusing to write into %s (protected input / database folder %s)%s"
                                % (rp, display_path(prot), bind))
    if any(probe.same(a) for a in [root, *root.parents]):
        raise OutputRefused("refusing to write into the repository folder itself or one of its parents (%s); "
                            "use a sub-folder" % rp)
    roots = [("the exports root", exports_root), ("the Studio's output root (CTS_OUTPUT_ROOT)", catalog.OUTPUT_ROOT),
             ("the Studio's output root (CTS_OUTPUT_ROOT)", os.environ.get("CTS_OUTPUT_ROOT")),
             ("the Studio's corpus root (CTS_REPO_ROOT)", catalog.REPO_ROOT),
             ("the Studio's corpus root (CTS_REPO_ROOT)", os.environ.get("CTS_REPO_ROOT"))]
    for what, r in roots:
        if r is not None and str(r) != "" and probe.same(r):
            raise OutputRefused("refusing to write into %s itself (%s); use a folder outside it" % (what, rp))
    for inp in inputs:
        if inp is None or str(inp) == "":
            continue
        ip = Path(inp)
        if ip.exists() and not ip.is_dir():
            continue                                 # an input file holds no folder
        # an input folder that does not exist yet (--cache-dir on a first run) counts as well
        if probe.same(ip):
            raise OutputRefused("refusing to write into %s: it is an input folder of this run (--cache-dir, for "
                                "example); give the output (--out) and each input a folder of its own "
                                "(nothing was written)" % rp)
        if probe.within(ip):
            raise OutputRefused("refusing to write inside an input folder (%s)%s" % (ip, bind))
    if open_only:
        # nor does an open output folder tree hold an input of the run (a targum folder, the Saints English, a
        # CrossWire ZIP may be local-only); a cache folder of the run holding only caches may lie inside it (their
        # modes are checked when the folder is opened: ``check_mode_isolation``)
        for inp in inputs:
            _refuse_held_input(rp, inp)
        # nor does it lie in a folder that holds an input which is a download of `versions fetch` by its bytes, under
        # whatever name (``--hebps-zip psalter.zip``), where the input lies or where a link to it lies
        above: Optional[Dict[Tuple[Any, ...], Path]] = None
        for inp in inputs:
            pinned = _pinned_download(inp) if inp is not None and str(inp) != "" else None
            if not pinned:
                continue
            if above is None:
                above = {_folder_key(a): a for a in _folders_above(p, rp)}
            ip = _spelled_absolute(inp)
            real = Path(os.path.realpath(ip))
            for folder, held in ((Path(os.path.realpath(ip.parent)), ip), (real.parent, real)):
                a = above.get(_folder_key(folder))
                if a is not None:
                    shown = held if held == ip else "%s (the input %s)" % (held, ip)
                    raise OutputRefused(_fetch_message("%s lies inside %s" % (rp, a), _above_fix(a, Path(held)),
                                                       shown, pinned=pinned, above=True))
    if not open_only:
        if probe.within(root):
            raise OutputRefused("%s must go to a folder OUTSIDE the repository tree (got %s)%s"
                                % (_LOCAL_FILES, rp, bind))
        er = exports_root if exports_root is not None and str(exports_root) != "" else default_exports_root()
        if probe.within(er):
            raise OutputRefused("%s must go to a folder outside the exports root %s (got %s%s); use a folder outside "
                                "it (nothing was written there)" % (_LOCAL_FILES, er, rp, bind))
        tree = git_work_tree(rp)
        for alias in probe.aliases:                  # (a bind mount of a sub-folder of a work tree)
            tree = tree or git_work_tree(alias)
        if tree is not None:
            raise OutputRefused("%s must go to a folder outside every git work tree, ignored folders included: %s "
                                "lies inside the git work tree %s%s, where git can pick it up -- use a folder outside "
                                "%s (when that work tree is your home folder, a folder outside your home folder) "
                                "(nothing was written there)" % (_LOCAL_FILES, rp, tree, bind, tree))
    if open_only and (rp / LOCAL_MARKER).exists():
        raise OutputRefused("%s holds local-only output (%s); write open output to another folder"
                            % (rp, LOCAL_MARKER))
    # the folder's own markers (also for --cache-dir: a cache folder of the other mode is refused), then the tree
    _refuse_own_markers(rp, MODE_OPEN if open_only else MODE_LOCAL, _own_markers(top_export=True))
    if run_output and open_only and rp.is_dir():       # an open --out: no link at all, before any link is followed
        _refuse_links_below(rp, _input_identities(inputs + [exports_root, pack_dir]))
    check_mode_isolation(p, open_only=open_only)       # the spelling: folders reached through a link count too
    return rp


def _only_caches(folder: Path) -> bool:
    """True when ``folder`` holds nothing but regular files named like a run's caches (``bridge.json.gz``,
    ``lemmatizer*.json.gz``, the cache marker, the temporary files of a run that did not finish) and operating-
    system artefacts: no sub-folder, no link.  False when it cannot be listed."""
    try:
        names = os.listdir(folder)
    except (OSError, ValueError):
        return False
    for name in names:
        try:
            if not stat.S_ISREG(os.lstat(folder / name).st_mode):
                return False
        except (OSError, ValueError):
            return False
        m = _CACHE_TEMP.fullmatch(name)
        base = m.group(1) if m is not None else name
        if not (is_os_artefact(name) or base in (BRIDGE_CACHE_NAME, CACHE_MARKER) or name == CACHE_MARKER + ".tmp"
                or fnmatch.fnmatchcase(base, "lemmatizer*.json.gz")):
            return False
    return True


def _refuse_held_input(rp: Path, inp: Any) -> None:
    """``OutputRefused`` when the open output folder ``rp`` (resolved) holds the input ``inp`` (a file or folder of
    the run, as given): the folder its entry lies in is ``rp`` or below it, or it leads (a symbolic link) to a place
    at or below ``rp`` -- except a folder holding only caches (``_only_caches``: an open run's ``--cache-dir`` inside
    its ``--out``).  Nothing when ``inp`` is not given or does not exist (yet)."""
    if inp is None or str(inp) == "":
        return
    ip = _spelled_absolute(inp)
    if not os.path.lexists(ip):
        return
    try:
        held = fs_within(Path(os.path.realpath(ip.parent)), rp) or fs_within(ip, rp)
    except (OSError, RuntimeError, ValueError):
        held = True                                  # cannot be placed: fail closed
    if held and not (os.path.isdir(ip) and _only_caches(ip)):
        raise OutputRefused("refusing to write into %s: it holds %s, an input of this run, and an open output folder "
                            "never holds the run's inputs (they may be local-only) -- give the output (--out) a "
                            "folder that holds none of them (nothing was written)" % (rp, ip))


#: What ``check_output_dir(open_only=False)`` is asked about (the local-only location rules name all three).
_LOCAL_FILES = ("local-only files (an --include-local-only report, a local run's --cache-dir, the downloads of "
                "`versions fetch`)")


#: The export marker ``versions.registry.write_records`` leaves (``registry.EXPORT_MARKER``; not imported here
#: so that this module does not load the version importers).
VERSIONS_EXPORT_MARKER = ".trilingual-versions-export.json"


def _marker_mode(p: Path) -> Optional[str]:
    """The mode an output-folder marker states, or None when there is no such file.  ``LOCAL-ONLY-OUTPUT.txt``
    says ``local_only``; a run marker or a versions export marker says its ``mode``; ``""`` when the file
    exists but cannot be read or names no valid mode (that folder's mode is then unknown)."""
    try:
        st = os.stat(p)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, ValueError):
        return ""
    if p.name == LOCAL_MARKER:
        return MODE_LOCAL
    if not stat.S_ISREG(st.st_mode):
        return ""
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return ""
    mode = data.get("mode") if isinstance(data, dict) else None
    return mode if mode in (MODE_OPEN, MODE_LOCAL) else ""


def _mode_words(mode: str) -> str:
    return "local-only" if mode == MODE_LOCAL else "open"


# -- caches and copied records: local-only material without an output-folder marker -----------------------------
#
# A run's ``--cache-dir`` is not an output folder: one cache folder may serve open and local runs alike (the bridge
# and lemmatizer caches record the rights they were built under, and an open run never reuses a local one).  But a
# local run's caches hold material derived from local-only inputs, so an OPEN output folder tree never holds them:
# ``check_mode_isolation(strict=True, open_only=True)`` (the ``--out`` of an open run) counts a folder holding them
# as local-only output, above, at and below ``--out``.  The same goes for version records copied out of a local-only
# export without its marker (``cp records/*.json``).

#: The marker a run leaves in its ``--cache-dir`` (``mark_cache_dir``): the modes of the runs that wrote there.
CACHE_MARKER = ".trilingual-cache.json"
CACHE_MARKER_SCHEMA = "saints-trilingual-cache/v1"
#: Cache files only a local run writes (``cli.Run.lemmatizer``, the English check's Greek lemmatizer).
LOCAL_CACHE_NAMES = ("lemmatizer-local.json.gz", "lemmatizer-greek-local.json.gz")
#: The bridge cache: written by open and local runs alike; its mode is read from the pack rights it records.
BRIDGE_CACHE_NAME = "bridge.json.gz"
#: What a run that did not finish leaves in its cache folder (``lemmatize.write_cache_bytes`` writes
#: ``<name>.tmp-<pid>`` and moves it into place at the end; the output writer's own are ``_WRITER_TEMP``).
_CACHE_TEMP = re.compile(r"(.+)\.tmp-\d+")
#: What a JSON file that holds local-only material says (``versions.registry`` records and index, run markers).
_LOCAL_JSON_FLAG = re.compile(rb'"open_only"\s*:\s*false|"distribution"\s*:\s*"local_only"|"mode"\s*:\s*"local_only"')


def mark_cache_dir(cache_dir: Union[str, Path], open_only: bool = True) -> Path:
    """Record in ``cache_dir`` (created) that a run of this mode writes caches there: ``CACHE_MARKER`` with the
    union of the modes of every run that did (``{"schema", "modes": ["local_only", "open"], "note"}``).  For
    ``cli`` to call after ``check_output_dir`` accepted the folder and before the first cache file is written
    (``versions fetch`` with ``open_only=False``).  An open output folder never holds a folder marked
    ``local_only`` (``check_mode_isolation``).  A marker that cannot be read counts as local-only; one that is
    not a regular file (a folder, a symbolic link, a FIFO) is refused (``OutputRefused``), never written over or
    through.  Returns the marker's path; the file is rewritten only when its modes change."""
    cd = Path(cache_dir)
    p = cd / CACHE_MARKER
    tmp = cd / (CACHE_MARKER + ".tmp")
    for entry in (p, tmp):
        why = _not_a_regular_file(entry)
        if why is not None:
            raise OutputRefused("%s: %s is %s, not a file -- move that entry away (nothing was written there)"
                                % (cd, entry.name, why))
    modes = {MODE_OPEN if open_only else MODE_LOCAL}
    old: Any = None
    if os.path.lexists(p):
        try:
            data = json.loads(p.read_text(encoding="utf-8-sig"))
            old = data.get("modes") if isinstance(data, dict) else None
        except (OSError, ValueError):
            old = None
        if isinstance(old, list) and old and all(m in (MODE_OPEN, MODE_LOCAL) for m in old):
            if modes <= set(old):
                return p
            modes.update(old)
        else:
            modes.add(MODE_LOCAL)                # unreadable: its writers' modes are unknown
    cd.mkdir(parents=True, exist_ok=True)
    body = {"schema": CACHE_MARKER_SCHEMA, "modes": sorted(modes),
            "note": ("bridge / lemmatizer caches and downloads; holds local-only material: never publish this "
                     "folder" if MODE_LOCAL in modes else "bridge / lemmatizer caches of open runs")}
    tmp.write_bytes(dumps_json(body))
    os.replace(tmp, p)
    return p


#: How often, and after how many seconds, ``_replace`` tries again when Windows refuses the move (``PermissionError``:
#: a virus scanner, the search indexer or a sync client holding the target open for a moment).
_REPLACE_RETRIES = (0.05, 0.1, 0.2, 0.4, 0.8)


def _replace(src: Path, dst: Path) -> None:
    """``os.replace(src, dst)``; on Windows tried again a few times on ``PermissionError`` (``_REPLACE_RETRIES``)."""
    for wait in _REPLACE_RETRIES + (None,):
        try:
            os.replace(src, dst)
            return
        except PermissionError:
            if os.name != "nt" or wait is None:
                raise
            time.sleep(wait)


#: The writer's temporary files (``_temp_name``): ``.~<8 hexadecimal digits>.tmp``.  Never a product
#: (``is_product_rel``); one a killed run left is removed by a later run only when its run marker shows it
#: (``ReportWriter.begin``).
_WRITER_TEMP = re.compile(r"\.~[0-9a-f]{8}\.tmp")
#: How many temporary names ``_write_file`` tries for one file.
_TEMP_NAMES = 100


def _temp_name(name: str, n: int = 0) -> str:
    """The ``n``-th temporary name for writing the file ``name`` in its folder: ``.~<8 hex digits>.tmp``, the digits
    the start of the SHA-256 of the case-folded ``name`` and ``n``.  Fourteen characters, whatever the product: a
    temporary path is never longer than the product's own when its name is longer (every product name but
    ``manifest.json`` is; the run marker beside it, written by every run, is longer still), so a folder whose
    products fit the Windows path limit fits their temporary files too.  Derived from the name, so that a run marker
    listing the product shows that a temporary file a killed run left is this tool's (``ReportWriter.begin``)."""
    return ".~%s.tmp" % hashlib.sha256(("%s\0%d" % (name.casefold(), n)).encode("utf-8")).hexdigest()[:8]


def _read_only(p: Path) -> bool:
    """True when ``p`` is a regular file (not a link) with no write permission bit -- on Windows, with the read-only
    attribute set (``os.stat`` reports it so)."""
    try:
        st = os.lstat(p)
    except (OSError, ValueError):
        return False
    return stat.S_ISREG(st.st_mode) and not st.st_mode & 0o222


def _write_file(p: Path, data: bytes, sync: bool = False) -> None:
    """Write ``data`` to ``p`` atomically: into a temporary file in the same folder (``_temp_name``, created
    exclusively; the next name when one is taken, created with no more permission bits than the file it replaces),
    flushed to disk when ``sync``, given the permission bits of the file it replaces (on Windows its read-only
    attribute; never its owner or ACL), then moved over ``p``
    (``_replace``).  ``p`` is either its old self or the new bytes, never half-written; on an error the temporary
    file is removed and the error raised.  A hard kill between the two steps leaves the temporary file (never a
    product, ``is_product_rel``).  A file ``p`` that was made read-only is refused (``OutputRefused``), not replaced
    (``ReportWriter.begin`` refuses such files of a run's scopes before anything is written)."""
    try:
        old: Any = os.lstat(p)
    except (OSError, ValueError):
        old = None
    if old is not None and not stat.S_ISREG(old.st_mode):
        old = None
    if old is not None and not old.st_mode & 0o222:
        raise OutputRefused("%s is read-only, and a run replaces the files it writes -- make it writable again "
                            "(chmod u+w; on Windows clear its Read-only attribute) and run again, or use a fresh --out"
                            % p)
    # never more open than the file it replaces, not even while it is written (the umask narrows it further)
    mode = stat.S_IMODE(old.st_mode) & 0o777 if old is not None else 0o666
    for n in range(_TEMP_NAMES):
        tmp = p.with_name(_temp_name(p.name, n))
        try:
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), mode)
            break
        except FileExistsError:
            continue
    else:
        raise OutputRefused("%s: could not create a temporary file next to it (%s and %d more names are taken)"
                            % (p, _temp_name(p.name), _TEMP_NAMES - 1))
    try:
        with open(fd, "wb") as fh:
            fh.write(data)
            if sync:
                fh.flush()
                os.fsync(fh.fileno())
        if old is not None:
            try:
                os.chmod(tmp, stat.S_IMODE(old.st_mode) & 0o777)
            except OSError:
                pass                             # (a file system without permission bits)
        _replace(tmp, p)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _writer_temps(out: Path) -> List[str]:
    """The writer's temporary files (``_WRITER_TEMP``) anywhere in the output folder ``out`` (relative, '/'
    separators, sorted)."""
    found = []
    for dirpath, _dirs, files in os.walk(out):
        for f in files:
            if _WRITER_TEMP.fullmatch(f):
                found.append((Path(dirpath) / f).relative_to(out).as_posix())
    return sorted(found)


def _bridge_cache_mode(p: Path) -> Optional[str]:
    """The mode of the bridge cache ``p`` from the pack rights it records (``bridge.source_info``:
    ``source.pack_rights``): ``open`` when every stream it was built from is open, ``local_only`` when one is not,
    ``""`` when that cannot be read (an older cache without rights, a damaged file); None when ``p`` is not a
    regular file.  Only the start of the file is read (the source comes before the links)."""
    try:
        if not stat.S_ISREG(os.stat(p).st_mode):
            return None
        with gzip.open(p, "rb") as fh:
            head = fh.read(1 << 20).decode("utf-8", "replace")
        i = head.find('"source":')
        if i < 0:
            return ""
        j = i + len('"source":')
        while j < len(head) and head[j] in " \t\r\n":
            j += 1
        source, _end = json.JSONDecoder().raw_decode(head, j)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, EOFError, ValueError, zlib.error):
        return ""
    rights = source.get("pack_rights") if isinstance(source, dict) else None
    if not isinstance(rights, dict) or not rights or not all(isinstance(v, dict) for v in rights.values()):
        return ""
    return MODE_OPEN if all(v.get("distribution") == MODE_OPEN for v in rights.values()) else MODE_LOCAL


def _cache_mode(folder: Path, listing: Optional[Iterable[str]] = None) -> Optional[Tuple[str, str]]:
    """``(mode, name)`` when ``folder`` holds caches that are not known to be open: ``local_only`` for a cache
    marker listing a local run (``mark_cache_dir``), a local run's lemmatizer cache (``LOCAL_CACHE_NAMES``), a
    bridge cache built from a local-only stream, or what a local run that did not finish left
    (``<lemmatizer-local name>.tmp-<pid>``); ``""`` (mode
    unknown) for a cache marker or bridge cache (or a bridge cache's temporary file) that cannot be read.  None when
    it holds none, or only open ones.  Fixed names are looked up by the volume's own rules; temporary files are
    found in the folder's listing (``listing``, else ``os.listdir``; names compared case-folded), and a folder that
    cannot be listed is not searched for them."""
    p = folder / CACHE_MARKER
    try:
        st: Optional[os.stat_result] = os.stat(p)
    except (FileNotFoundError, NotADirectoryError):
        st = None
    except (OSError, ValueError):
        return "", CACHE_MARKER
    if st is not None:
        modes: Any = None
        if stat.S_ISREG(st.st_mode):
            try:
                data = json.loads(p.read_text(encoding="utf-8-sig"))
                modes = data.get("modes") if isinstance(data, dict) else None
            except (OSError, ValueError):
                modes = None
        if not isinstance(modes, list) or not modes or any(m not in (MODE_OPEN, MODE_LOCAL) for m in modes):
            return "", CACHE_MARKER
        if MODE_LOCAL in modes:
            return MODE_LOCAL, CACHE_MARKER
    for name in LOCAL_CACHE_NAMES:
        if os.path.lexists(folder / name):
            return MODE_LOCAL, name
    mode = _bridge_cache_mode(folder / BRIDGE_CACHE_NAME)
    if mode is not None and mode != MODE_OPEN:
        return mode, BRIDGE_CACHE_NAME
    if listing is None:
        try:
            listing = os.listdir(folder)
        except (OSError, ValueError):
            listing = ()
    local = {n.casefold() for n in LOCAL_CACHE_NAMES}
    for entry in listing:
        m = _CACHE_TEMP.fullmatch(entry)
        if m is None:
            continue
        base = m.group(1).casefold()
        if base in local:
            return MODE_LOCAL, entry
        if base == BRIDGE_CACHE_NAME:
            mode = _bridge_cache_mode(folder / entry)
            if mode != MODE_OPEN:
                return mode or "", entry
    return None


def _json_mode(p: Path) -> Optional[str]:
    """``local_only`` when the JSON (``.json``) or gzip JSON (``.json.gz``, read decompressed) file ``p`` (or a
    temporary file of such a name, ``<name>.tmp-<pid>``; or one of the writer's, ``_WRITER_TEMP``, read decompressed
    when it starts like gzip) says, in its first 64 KiB, that it holds local-only material
    (``_LOCAL_JSON_FLAG``: ``"open_only": false``, ``"distribution": "local_only"``, ``"mode": "local_only"``): a
    version record or index of a local-only export, a local run's marker, a cache whose fingerprint names a
    local-only reader or pack stream.  ``""`` when it is a file that cannot be read or decompressed (what it holds is
    unknown); None otherwise.  Only a regular file is opened (a FIFO never hangs)."""
    try:
        st = os.stat(p)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, ValueError):
        return ""
    if not stat.S_ISREG(st.st_mode):
        return None
    try:
        temp = _CACHE_TEMP.fullmatch(p.name)          # (a temporary file left by a run: named like its target)
        gz = (temp.group(1) if temp else p.name).casefold().endswith(".gz")
        if _WRITER_TEMP.fullmatch(p.name):            # (the writer's: named for no target)
            with open(p, "rb") as fh:
                gz = fh.read(2) == b"\x1f\x8b"
        with (gzip.open if gz else open)(p, "rb") as fh:
            head = fh.read(1 << 16)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, EOFError, ValueError, zlib.error):
        return ""
    return MODE_LOCAL if _LOCAL_JSON_FLAG.search(head) is not None else None


def _json_files(folder: Path) -> List[Path]:
    """The ``.json`` / ``.json.gz`` entries directly in ``folder`` (names compared case-folded; no recursion), sorted;
    [] when it cannot be listed."""
    try:
        names = os.listdir(folder)
    except (OSError, ValueError):
        return []
    return [folder / n for n in sorted(names) if n.casefold().endswith((".json", ".json.gz"))]


def _open_manifest(p: Path) -> bool:
    """True when ``p`` (an output folder's ``manifest.json``) is an open run's manifest as ``write_manifest`` writes it:
    a regular file holding a JSON object that says ``"open_only": true`` and ``"distribution": "open"`` at its top.
    The run marker lists ``manifest.json`` without a digest (every run rewrites it), so an open output folder checks
    any other ``manifest.json`` like a file that is not a product (its bytes, a local-only flag); an open manifest's
    input records may name local-only streams the run left out, and are not read as such a flag."""
    try:
        st = os.stat(p)
        if not stat.S_ISREG(st.st_mode) or st.st_size > _UNSIZED_ZIP_LIMIT:
            return False
        with open(p, "rb") as fh:
            data = json.loads(fh.read().decode("utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("open_only") is True and data.get("distribution") == MODE_OPEN


# -- downloads of `versions fetch`, known by their provenance ----------------------------------------------------------
#
# ``versions fetch`` downloads into its ``--cache-dir``, a folder ``check_output_dir(open_only=False)`` keeps local
# (it may hold the Saints English, which states no licence, and the CrossWire Vulgate_HebPs, Tier 5 unless the owner
# accepts its Public Domain label); ``cli`` is to mark it (``mark_cache_dir(open_only=False)``, not yet done in
# ``cmd_versions_fetch``), and that marker then counts above, at and below an open ``--out`` (``_cache_mode``).  An open
# output folder tree never holds such a download, nor lies in a folder that holds one, whatever the run reads or
# accepts (the English opt-in and the CrossWire PD label do not lift this).  What the fetch can write comes from its
# pinned tables (``versions.sword.KNOWN_ZIP_SHA256``, ``english.pinned_sources()``): ``<Module>.zip`` for each CrossWire
# module it knows, ``english/<slug>/<file>`` for each pinned Saints English path, and each one's ``.part`` file (the
# download before its digest is checked).  A download is recognised
#
# * by its bytes, anywhere: a file whose size and digest equal a pinned download (``_pinned_download``: the size first,
#   the SHA-256 of a module ZIP or the git blob SHA-1 of a Saints English file only on a size match), or a Saints
#   English file whose only change is its line ends (LF, CR LF, CR CR LF, a lone CR, a final line end added or
#   dropped), a UTF-8 byte-order mark, a ^Z end-of-file mark or its encoding (UTF-16 with its byte-order mark,
#   cp1252) (``_text_variants``: a Git for Windows checkout with ``core.autocrlf``, an editor, PowerShell 5.1's ``>``,
#   ``Out-File`` and ``Set-Content``, ``copy /a``), or one of the files that hold a pinned module's text
#   (``_MODULE_FILES``: the module copied into another SWORD library without its ``mods.d``);
# * at and below an open ``--out``, also inside an archive of any name (``_archive_download``): a ZIP, a tar (plain or
#   compressed, POSIX or V7), a gzip / bzip2 / xz / LZMA file, and archives inside those, holding a file of those
#   bytes, ``mods.d/<module>.conf`` of a module the fetch knows, a module's text file in its ``<module>/`` folder, or
#   a member named like a module ZIP; and a folder ``mods.d`` holding that ``.conf`` (an unpacked module);
# * by its name and place, at and below an open ``--out`` only (``_fetch_layout``, fail closed: a ``.part`` cannot be
#   hashed, and a damaged copy has other bytes): a module ZIP name or its ``.part`` in any folder; a pinned English
#   file name in a book folder (named like the slug) that lies in a folder named ``english``; the ``.part`` of a pinned
#   English file in a book folder; a module's text file (``*.bzz``, ``*.bzv``, ``*.bzs``) in a folder named like the
#   module.  Names are compared case-folded.
#
# In a folder ABOVE ``--out`` a name alone is not a download (a home folder named ``mark`` holding a ``verses.json``,
# another user's ``Peshitta.zip`` in ``/tmp``): there only the cache marker the fetch leaves and the bytes count
# (``_fetch_above``), for the files directly in it and those in the fetch's own layouts below it (``<slug>/<file>``,
# ``english/<slug>/<file>``); archives there are not looked into, and the line-end / byte-order-mark variants are
# looked for in files named like a pinned English file only.

#: The pinned tables, read once (``_fetch_tables``).
_FETCH_TABLES: Dict[str, Any] = {}

#: Sizes of the CrossWire ZIPs pinned in ``versions.sword.KNOWN_ZIP_SHA256``, by their SHA-256 (the module table of
#: docs/TRILINGUAL-COMPARISON.md: Vulgate_HebPs v1.1 79,571 bytes, Peshitta v2.0 324,100 bytes).  ``sword.KNOWN_ZIP_SIZE``
#: ({module: size}) takes precedence where it exists.  A pinned ZIP whose size is known from neither is looked for in
#: every file named ``*.zip`` up to ``_UNSIZED_ZIP_LIMIT`` bytes (its SHA-256 computed).
_ZIP_SIZE_BY_SHA256 = {"29b660834be26864e7b9249e5ee498f72103ffe75e2a735aeff5262f8c021db5": 79571,
                       "badce0aa0a9b70a9c81891ed48d5a9e86de1e24d12ad4ad378e060e03cabc7b9": 324100}
_UNSIZED_ZIP_LIMIT = 64 << 20

#: The files of the pinned CrossWire module ZIPs that hold a module's text and its index (``modules/texts/ztext/
#: <module>/``: the compressed text ``*.bzz``, its verse index ``*.bzv``, the module's ``errata``), with their size and
#: SHA-256, read from the pinned ZIPs (Vulgate_HebPs v1.1, Peshitta v2.0): a module copied into another SWORD library
#: without its ``mods.d``, as loose files or in an archive, is known by these bytes.  The block indexes (``*.bzs``,
#: 12 and 348 bytes) and empty members hold no text and are left out.  Only the modules the fetch knows count.
_MODULE_FILES = (
    ("vulgate_hebps", "errata", 53765, "12d625d055d5f0939100b3e85de9d6f52bfc6ea892b8fb835734a044b8c761f6"),
    ("vulgate_hebps", "ot.bzv", 241140, "bae98c3a241df21dda7c00bd72cc633fd3baa4e895487a89b5943060fe64262a"),
    ("vulgate_hebps", "ot.bzz", 67981, "b7bdd864fe7c3e422b0ee749a071d307712aa3ba2307d877c396485ef7a55682"),
    ("peshitta", "nt.bzv", 82460, "4776db6f0666611a30ff70282603e6cd08e4920f04d8b645d5daa8d62fc61eef"),
    ("peshitta", "nt.bzz", 312983, "45a1948c5a760fe9b321899751213ac0534d32d9b02df1d3bc5ed96e1cc74c9d"),
    ("peshitta", "ot.bzv", 241150, "2540b76b8dea6c2e33755e045050b277fb953962c21eb52e09228bde18515ded"),
)
#: The data files of a SWORD compressed-text module (``ot.bzz``, ``nt.bzv``, ``ot.bzs`` ...).
_ZTEXT_SUFFIXES = (".bzz", ".bzv", ".bzs")
_CANONICAL_MODULE = {"vulgate_hebps": "Vulgate_HebPs", "peshitta": "Peshitta"}


def _fetch_tables() -> Dict[str, Any]:
    """What ``versions fetch`` can write, from its pinned tables (read lazily: ``versions.sword.KNOWN_ZIP_SHA256``,
    ``english.pinned_sources()``; ``cli`` is not imported), case-folded: ``zips`` (``<module>.zip`` and ``.zip.part``),
    ``english`` ({book folder: its file names and their ``.part`` names}), ``english_names`` (every pinned English file
    name), ``modules`` (module keys), ``by_size`` ({size: [(algorithm, digest, the download's path)]}: ``sha256`` for a
    module ZIP and a module's text file (``_MODULE_FILES``), ``blob`` (git blob SHA-1) for a Saints English file),
    ``text_range`` (the sizes a Saints English file can have once re-written by a tool, ``_text_variants``: a third
    of the smallest less 3 -- cp1252 spells a three-byte UTF-8 character in one byte, LF one byte of CR LF -- to four
    times the largest plus 8 -- UTF-16 spells an ASCII character in two bytes and a CR LF line end in four),
    ``largest`` (no pinned download, nor such a variant, is larger) and
    ``unsized`` (pinned ZIPs whose size is not known: [(sha256, path)]).  ``OutputRefused`` when they cannot be read
    or a record cannot be interpreted (a path that is not ``<book folder>/<file>``, no size or digest): whether a folder
    holds a download is then unknown (fail closed)."""
    if not _FETCH_TABLES:
        try:
            from .versions import sword
            from .english import pinned_sources
            sizes = {str(k).casefold(): v for k, v in (getattr(sword, "KNOWN_ZIP_SIZE", None) or {}).items()}
            modules = tuple(sorted({str(k).casefold() for k in sword.KNOWN_ZIP_SHA256}))
            by_size: Dict[int, List[Tuple[str, str, str]]] = {}
            unsized: List[Tuple[str, str]] = []
            for key, sha in sword.KNOWN_ZIP_SHA256.items():
                name = "%s.zip" % _CANONICAL_MODULE.get(str(key).casefold(), key)
                size = sizes.get(str(key).casefold(), _ZIP_SIZE_BY_SHA256.get(str(sha).lower()))
                if isinstance(size, int) and size > 0:
                    by_size.setdefault(size, []).append(("sha256", str(sha).lower(), name))
                else:
                    unsized.append((str(sha).lower(), name))
            for module, member, size, sha in _MODULE_FILES:
                if module in modules:
                    by_size.setdefault(size, []).append(
                        ("sha256", sha, "modules/texts/ztext/%s/%s of %s.zip"
                         % (module, member, _CANONICAL_MODULE.get(module, module))))
            english: Dict[str, Set[str]] = {}
            text_sizes: List[int] = []
            for kinds in (pinned_sources().get("books") or {}).values():
                for rec in (kinds or {}).values():
                    path = rec.get("path") if isinstance(rec, dict) else None
                    parts = PurePosixPath(str(path or "")).parts
                    size, blob = (rec.get("size"), rec.get("git_blob_sha1")) if isinstance(rec, dict) else (None, None)
                    if len(parts) != 2 or not isinstance(size, int) or not blob:
                        raise ValueError("pinned English record %r is not <book folder>/<file> with a size and a git "
                                         "blob SHA-1" % (rec,))
                    english.setdefault(parts[0].casefold(), set()).update(
                        {parts[1].casefold(), parts[1].casefold() + ".part"})
                    by_size.setdefault(size, []).append(("blob", str(blob).lower(), "english/" + str(path)))
                    text_sizes.append(size)
            text_range = (max(0, min(text_sizes) // 3 - 3), 4 * max(text_sizes) + 8) if text_sizes else (1, 0)
        except (ImportError, OSError, ValueError, AttributeError, TypeError) as exc:
            raise OutputRefused("the pinned download tables of `versions fetch` cannot be read (%s: %s), so whether a "
                                "folder holds a download cannot be checked (nothing was written there)"
                                % (type(exc).__name__, exc))
        _FETCH_TABLES.update(zips=frozenset(n for m in modules for n in (m + ".zip", m + ".zip.part")),
                             english={k: frozenset(v) for k, v in english.items()},
                             english_names=frozenset(n for v in english.values() for n in v
                                                     if not n.endswith(".part")),
                             modules=modules, by_size=by_size, unsized=unsized, text_range=text_range,
                             largest=max([text_range[1], *by_size]))
    return _FETCH_TABLES


def _listdir(folder: Path) -> List[str]:
    """``folder``'s entries, sorted; [] when it cannot be listed (not a folder, gone, no access)."""
    try:
        return sorted(os.listdir(folder))
    except (OSError, ValueError):
        return []


def _pinned_match(data: bytes, candidates: Iterable[Tuple[str, str, str]]) -> Optional[str]:
    """The path of the pinned download among ``candidates`` whose digest ``data`` has, or None."""
    for algo, digest, path in candidates:
        if algo == "sha256":
            got = hashlib.sha256(data).hexdigest()
        else:
            got = hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()
        if got == digest:
            return path
    return None


_BOM = b"\xef\xbb\xbf"
#: Said of a Saints English file recognised by ``_variant_match`` (UTF-8: its line ends or byte-order mark changed) ...
_VARIANT_NOTE = ", with its line ends or byte-order mark changed"
#: ... re-encoded by a Windows tool (PowerShell 5.1's ``>`` / ``Out-File``: UTF-16; ``Set-Content``: cp1252) ...
_REENCODED_NOTE = ", re-encoded as %s (its line ends and byte-order mark aside)"
#: ... and with the ^Z end-of-file mark ``copy /a`` adds.
_CTRL_Z_NOTE = " and a ^Z end-of-file mark added"


def _decoded_text(data: bytes) -> Optional[Tuple[str, str, bool]]:
    """``(text, encoding, ^Z dropped)``: ``data`` read as text the way a Windows tool may have re-written a UTF-8 file
    -- one trailing ^Z (0x1A, ``copy /a``) dropped; UTF-16 when it starts with a UTF-16 byte-order mark (PowerShell
    5.1's ``>`` and ``Out-File``, Notepad's "UTF-16"); else UTF-8 (its byte-order mark dropped); else cp1252
    (PowerShell 5.1's ``Set-Content``).  None when it is none of these (binary bytes, say)."""
    ctrl_z = data.endswith(b"\x1a")
    if ctrl_z:
        data = data[:-1]
    try:
        if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
            return data.decode("utf-16"), "UTF-16", ctrl_z
        try:
            return data.decode("utf-8-sig"), "UTF-8", ctrl_z
        except UnicodeDecodeError:
            return data.decode("cp1252"), "cp1252", ctrl_z
    except UnicodeDecodeError:
        return None


def _variants(data: bytes) -> Tuple[List[bytes], str]:
    """``(spellings, note)``: the spellings of the text ``data`` that a tool re-writing a Saints English download may
    have changed it from (``data`` itself left out) -- read as text (``_decoded_text``), every line end made LF or
    every one CR LF (a CR CR LF, a CR LF and a lone CR each read as one line end), with and without a final line end,
    with and without a UTF-8 byte-order mark, encoded as UTF-8; and ``data`` itself with its UTF-8 byte-order mark
    dropped or added, its line ends as they are (a pinned file with mixed line ends).  ``note``: what the message
    says of a match (``_VARIANT_NOTE``, ``_REENCODED_NOTE``, ``_CTRL_Z_NOTE``)."""
    found: List[bytes] = []

    def add(v: bytes) -> None:
        if v != data and v not in found:
            found.append(v)
    add(data[len(_BOM):] if data.startswith(_BOM) else _BOM + data)
    dec = _decoded_text(data)
    if dec is None:
        return found, _VARIANT_NOTE
    text, encoding, ctrl_z = dec
    text = text.replace("\r\r\n", "\n").replace("\r\n", "\n").replace("\r", "\n")
    body = text[:-1] if text.endswith("\n") else text
    for t in (body + "\n", body):
        for nl in ("\n", "\r\n"):
            enc = t.replace("\n", nl).encode("utf-8")
            add(enc)
            add(_BOM + enc)
    note = _VARIANT_NOTE if encoding == "UTF-8" else _REENCODED_NOTE % encoding
    return found, note + (_CTRL_Z_NOTE if ctrl_z else "")


def _text_variants(data: bytes) -> List[bytes]:
    """The spellings ``_variants`` gives for ``data``: a copy of the Saints English that a Git for Windows checkout
    (``core.autocrlf``), an editor or a Windows tool (PowerShell 5.1, ``copy /a``, a text-mode write of CR LF text)
    made is ``data`` for one of them, a pinned download."""
    return _variants(data)[0]


def _is_variant(pinned: str) -> bool:
    """True when ``pinned`` (a ``_pinned_download`` result) names a Saints English file recognised as a variant."""
    return _VARIANT_NOTE in pinned or ", re-encoded as " in pinned or _CTRL_Z_NOTE in pinned


def _text_like(head: bytes) -> bool:
    """True when a file starting with ``head`` may be text a Saints English file was re-written as: no NUL byte, or a
    UTF-16 byte-order mark (UTF-16 spells ASCII with NUL bytes).  A file that is not is never read as a variant."""
    return head[:2] in (b"\xff\xfe", b"\xfe\xff") or b"\x00" not in head


def _variant_match(data: bytes) -> Optional[str]:
    """The pinned Saints English file that ``data`` is, its line ends, byte-order mark, ^Z end-of-file mark and
    encoding aside (``_variants``; a spelling is hashed only when its size is a pinned English size), with the note
    saying so; None otherwise (also when ``data`` is outside ``text_range`` or not text)."""
    t = _fetch_tables()
    lo, hi = t["text_range"]
    if not lo <= len(data) <= hi or not _text_like(data[:512]):
        return None
    spellings, note = _variants(data)
    for v in spellings:
        candidates = [c for c in t["by_size"].get(len(v), ()) if c[0] == "blob"]
        found = _pinned_match(v, candidates) if candidates else None
        if found:
            return found + note
    return None


def _pinned_bytes(data: bytes) -> Optional[str]:
    """The pinned download whose bytes ``data`` is (``_pinned_match`` by size), or the Saints English file it is but
    for its line ends, byte-order mark, ^Z end-of-file mark and encoding (``_variant_match``); None otherwise."""
    return _pinned_match(data, _fetch_tables()["by_size"].get(len(data), ())) or _variant_match(data)


def _pinned_download(p: Union[str, Path], size: Optional[int] = None, *, variants: bool = True) -> Optional[str]:
    """The pinned download of ``versions fetch`` (its path, e.g. ``Vulgate_HebPs.zip`` or ``english/joel/Joel.txt``)
    whose bytes the regular file ``p`` (links followed) holds, whatever its name: its size first, then the digest
    (``_fetch_tables``: SHA-256 of a module ZIP or of a module's text file, git blob SHA-1 of a Saints English file);
    with ``variants``, also a Saints English file re-written by a tool (``_variant_match``: read when its size lies in
    ``text_range`` and its first bytes may be text, ``_text_like``).  None when it holds none (or is not a regular
    file); ``""`` when a file of a pinned size cannot be read (what it holds is unknown; a file that could only be a
    variant is passed over here: at and below an open ``--out`` ``_archive_download`` refuses it as a file that
    cannot be opened)."""
    t = _fetch_tables()
    try:
        if size is None:
            st = os.stat(p)
            if not stat.S_ISREG(st.st_mode):
                return None
            size = st.st_size
    except (OSError, ValueError):
        return None
    candidates = list(t["by_size"].get(size, ()))
    if t["unsized"] and size <= _UNSIZED_ZIP_LIMIT and Path(p).name.casefold().endswith(".zip"):
        candidates += [("sha256", sha, name) for sha, name in t["unsized"]]
    lo, hi = t["text_range"]
    text = variants and lo <= size <= hi
    if not candidates and not text:
        return None
    try:
        with open(p, "rb") as fh:
            data = fh.read(512)
            if not candidates and not _text_like(data):
                return None                          # binary bytes: no Saints English variant
            data += fh.read(max(0, size + 1 - len(data)))
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, ValueError):
        return "" if candidates else None
    if len(data) != size:
        return None                                  # changed meanwhile
    return (_pinned_match(data, candidates) if candidates else None) or (_variant_match(data) if text else None)


def _fetch_layout(folder: Path, names: Iterable[str], parent_name: Optional[str] = None) -> Optional[str]:
    """A download of ``versions fetch`` that ``folder`` (at or below an open ``--out``) holds by its name and place, the
    entry's name, or None: a module ZIP name or its ``.part`` (``Vulgate_HebPs.zip``, ``Peshitta.zip.part``); in a book
    folder (``folder`` named like a pinned slug) the ``.part`` of a pinned file of that book, and -- when that book
    folder lies in a folder named ``english`` (``parent_name``, else ``folder``'s parent's name) -- the pinned file
    itself (``english/joel/Joel.txt``); in a folder named like a module the fetch knows, a module's text file
    (``vulgate_hebps/ot.bzz``).  Names are compared case-folded."""
    t = _fetch_tables()
    names = sorted(names)
    for n in names:
        if n.casefold() in t["zips"]:
            return n
    if folder.name.casefold() in t["modules"]:
        for n in names:
            if n.casefold().endswith(_ZTEXT_SUFFIXES):
                return n
    own = t["english"].get(folder.name.casefold())
    if own:
        parent = (parent_name if parent_name is not None else folder.parent.name).casefold()
        for n in names:
            key = n.casefold()
            if key in own and (key.endswith(".part") or parent == "english"):
                return n
    return None


def _fetch_above(folder: Path, listing: Optional[Iterable[str]] = None) -> Optional[Tuple[str, str]]:
    """``(the file's path relative to folder, the pinned download it is)`` when ``folder`` -- a folder ABOVE an open
    ``--out``, or one a link leads into -- holds a download of ``versions fetch`` by its bytes (``_pinned_download``):
    a file directly in it (links followed), or one in the fetch's own layouts below it (``<slug>/<file>``,
    ``english/<slug>/<file>``, names case-folded); a Saints English file with other line ends, a byte-order mark, a ^Z
    mark or another encoding only under a pinned English file's name.  None otherwise.  A name alone does not count
    here, archives are not looked into, and a file that cannot be read is passed over (a shared folder above holds
    other users' files)."""
    t = _fetch_tables()
    names = sorted(listing) if listing is not None else _listdir(folder)

    def pinned_in(sub: Path, rel: str, slug: str) -> Optional[Tuple[str, str]]:
        for m in _listdir(sub):
            if m.casefold() in t["english"][slug] and not m.casefold().endswith(".part"):
                found = _pinned_download(sub / m)
                if found:
                    return "%s/%s" % (rel, m), found
        return None
    for n in names:
        found = _pinned_download(folder / n, variants=n.casefold() in t["english_names"])
        if found:
            return n, found
    for n in names:
        key = n.casefold()
        if key in t["english"]:
            hit = pinned_in(folder / n, n, key)
            if hit:
                return hit
        elif key == "english":
            for b in _listdir(folder / n):
                if b.casefold() in t["english"]:
                    hit = pinned_in(folder / n / b, "%s/%s" % (n, b), b.casefold())
                    if hit:
                        return hit
    return None


# -- archives below an open output folder ---------------------------------------------------------------------------
#
# A copy of a download inside an archive is published with the folder that holds the archive.  So at and below an open
# ``--out`` every file that is not a product of the run is looked into when it is an archive (``_archive_download``):
# a ZIP (by its signature, whatever its name: ``.docx`` and ``.jar`` files are ZIPs too), a tar (plain, or gzip / bzip2 /
# xz compressed; POSIX, GNU or V7), a gzip / bzip2 / xz / LZMA file of one file, and the archives inside those, to
# ``_ARCHIVE_DEPTH`` levels (each archive or compressed stream one level).  A member is read only when its size is that
# of a pinned download or, when its first bytes may be text, of a Saints English variant, when it starts like an
# archive, or when its last bytes hold a ZIP end record (a self-extracting archive, a prefixed ZIP: read in full and
# looked into as at the top level); at most ``_ARCHIVE_BUDGET`` bytes are read out of the archives of one file, at
# most ``_SKIM_BUDGET`` decompressed bytes are passed over, and a nested archive or decompressed stream is held in
# memory up to ``_UNSIZED_ZIP_LIMIT``.  Every byte is accounted for: a compressed stream is read to its end, every
# member of a multi-member one (``_Decompressed``); after a tar's end-of-archive blocks only NUL padding may follow,
# and a member header ``tarfile`` cannot read is not passed over (``_ArchiveScan.tar``); a ZIP's central directory
# lists every local entry it holds, and after its end record (with its comment) only NUL padding or an archive may
# follow (``_ArchiveScan.unlisted``).  A member in the fetch's Saints English layout
# (``english/<book>/<file>``, ``<book>/<file>.part``) counts by its place, as a plain file there does.  What cannot be
# told is refused, with the reason (``_Unknown``): an archive that cannot be read in full (damaged; a ZIP cut before
# its central directory, as an interrupted copy or download leaves it, at the top level as inside another archive; a
# ZIP whose central directory does not account for a local entry it holds, ``_zip_unlisted``: such a cut ZIP whose
# remaining bytes end with a complete stored ZIP, which ``zipfile`` alone would read; an encrypted member; a member
# compressed with a method Python cannot read, Deflate64 or PPMd say; a decompressor this Python lacks), one nested
# deeper or larger than those limits, one of a format the standard library cannot read (``_UNREADABLE_KINDS``: 7-Zip,
# RAR, zstd, ar, cpio ...), a file that cannot be opened (``_Unopenable``), and bytes no reader accounts for (after
# the end of a tar, a compressed stream or a ZIP).  Not recognised as archives: formats without a signature in their
# first bytes (Brotli, ISO images, disk images), an archive other than a ZIP behind other bytes (a 7-Zip
# self-extracting archive), and an archive behind other bytes that is cut short with no complete ZIP after it (a cut
# self-extracting archive).  Member names reach messages escaped (``_printable``).

_ARCHIVE_DEPTH = 6
_ARCHIVE_BUDGET = 256 << 20
#: Decompressed bytes that may be passed over (not kept) in the archives of one file, to read a stream to its end
#: or to reach the end of a compressed member (``_ArchiveScan.charge``); beyond it the file is refused.
_SKIM_BUDGET = 4 << 30
#: Where ``zipfile`` looks for an end-of-central-directory record: the last 22 bytes and a comment of up to 64 KiB.
_ZIP_TAIL = (1 << 16) + 22
#: Below an open ``--out``, a file that cannot be opened and bears an operating-system artefact's name
#: (``is_os_artefact``) is passed over only when it is smaller than this: a small ``desktop.ini``.  The smallest gzip,
#: bzip2, xz or ZIP of any 2,248-byte passage (the size of the smallest pinned Saints English download) of the 14
#: Saints English books measured was 432 bytes (a repetitive passage of Daniel); this lies well below it.  A
#: ``Thumbs.db`` (1,536 bytes at least) that Explorer holds open is refused, with its reason.
_ARTEFACT_UNOPENABLE_LIMIT = 256


class _Unknown(Exception):
    """What a file at or below an open ``--out`` holds cannot be told; the text says why (damaged or cut short,
    encrypted, a compression method or format this check cannot read, nested deeper than ``_ARCHIVE_DEPTH``, more than
    the archive budget to read out)."""


class _Unopenable(_Unknown):
    """The file cannot be opened at all (no access, a Windows sharing violation): the text names the error."""


#: Archive formats and compressed files the standard library cannot read, by their first bytes: what such a file
#: holds cannot be told, so at and below an open ``--out`` it is refused like an archive that cannot be read in full.
_UNREADABLE_SIGNATURES = ((b"7z\xbc\xaf\x27\x1c", "7z"), (b"Rar!\x1a\x07", "rar"), (b"\x28\xb5\x2f\xfd", "zstd"),
                          (b"\x04\x22\x4d\x18", "lz4"), (b"MSCF\x00\x00\x00\x00", "cab"), (b"LZIP\x01", "lzip"),
                          (b"\x1f\x9d", "compress"), (b"MSWIM\x00\x00\x00", "wim"), (b"xar!\x00\x1c", "xar"),
                          (b"!<arch>\n", "ar"))
_UNREADABLE_KINDS = {"7z": "a 7-Zip archive", "rar": "a RAR archive", "zstd": "a zstd-compressed file",
                     "lz4": "an LZ4-compressed file", "cab": "a Windows cabinet (.cab) file",
                     "lzip": "an lzip-compressed file", "compress": "a Unix compress (.Z) file",
                     "wim": "a Windows imaging (.wim) file", "xar": "a xar archive",
                     "ar": "an ar archive (.a, .deb, .lib)", "cpio": "a cpio archive"}
#: Compressed streams of one file: decompressed and looked into (``_decompressing``).
_STREAM_KINDS = ("gzip", "bz2", "xz", "lzma")
#: ZIP compression methods by number, for messages (Python's ``zipfile`` reads 0, 8, 12 and 14).
_ZIP_METHODS = {1: "Shrink", 6: "Implode", 9: "Deflate64", 10: "PKWARE DCL Implode", 12: "bzip2", 14: "LZMA",
                18: "IBM TERSE", 19: "IBM LZ77", 93: "zstd", 95: "xz", 96: "JPEG", 97: "WavPack", 98: "PPMd",
                99: "WinZip AES"}
#: The dictionary sizes an LZMA-alone (``.lzma``) header states: 2^n or 2^n + 2^(n-1) (xz utils, the LZMA SDK).
_LZMA_DICT_SIZES = frozenset({1 << n for n in range(12, 31)} | {(1 << n) + (1 << (n - 1)) for n in range(13, 31)})


def _cpio_header(head: bytes) -> bool:
    """True when ``head`` starts with a cpio header: ``070701`` / ``070702`` (newc / crc) and 104 hexadecimal
    digits, ``070707`` (odc) and 70 octal digits, or the old binary header (magic 070707 as a 16-bit number of
    either byte order) -- each followed by the NUL-ended name its header states, of a file type cpio writes (a name
    that runs past ``head``: no NUL in the part ``head`` holds).  Text that only starts with those digits is no cpio
    header."""
    def named(start: int, namesize: int) -> bool:
        end = start + namesize
        if not 0 < namesize <= 4096:
            return False
        if end > len(head):                          # (a long first name, past the bytes looked at)
            return 0 not in head[start:]
        return head[end - 1] == 0 and 0 not in head[start:end - 1]
    if head[:6] in (b"070701", b"070702") and len(head) >= 110:
        digits = head[6:110]
        return all(c in b"0123456789abcdefABCDEF" for c in digits) and named(110, int(digits[88:96], 16))
    if head[:6] == b"070707" and len(head) >= 76:
        digits = head[6:76]
        return all(c in b"01234567" for c in digits) and named(76, int(digits[53:59], 8))
    if head[:2] in (b"\xc7\x71", b"\x71\xc7") and len(head) >= 26:
        order = "<" if head[:2] == b"\xc7\x71" else ">"
        mode, namesize = struct.unpack_from(order + "H", head, 6)[0], struct.unpack_from(order + "H", head, 20)[0]
        return (mode & 0o170000) in (0o100000, 0o040000, 0o120000, 0o060000, 0o020000, 0o010000, 0o140000) and \
            named(26, namesize)
    return False


def _blob_kind(head: bytes) -> Optional[str]:
    """The archive or compressed stream whose first bytes are ``head`` (at least 512 for a tar): ``zip`` (a local
    header, an empty archive, a split archive's marker, alone or before a local header), ``gzip``, ``bz2``, ``xz``,
    ``lzma`` (LZMA-alone: the properties byte 0x5D of every common encoder, a dictionary size of 2^n or 2^n +
    2^(n-1), a plausible size), ``tar`` (POSIX / GNU ``ustar``, or an old V7 header whose checksum holds), a key of
    ``_UNREADABLE_KINDS`` (``cpio`` by its whole first header, ``_cpio_header``), or None."""
    if head[:4] in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08") or head[:8] == b"PK00PK\x03\x04":
        return "zip"
    if _cpio_header(head):
        return "cpio"
    if head[:2] == b"\x1f\x8b":
        return "gzip"
    if head[:3] == b"BZh" and head[3:4] in (b"1", b"2", b"3", b"4", b"5", b"6", b"7", b"8", b"9") and \
            head[4:10] in (b"1AY&SY", b"\x17rE8P\x90"):
        return "bz2"
    if head[:6] == b"\xfd7zXZ\x00":
        return "xz"
    for sig, kind in _UNREADABLE_SIGNATURES:
        if head.startswith(sig) and (kind != "compress" or (len(head) > 2 and not head[2] & 0x60
                                                             and 9 <= head[2] & 0x1F <= 16)):
            return kind                              # (.Z: its flags byte, 9 to 16 bits, too)
    if len(head) >= 13 and head[0] == 0x5D and int.from_bytes(head[1:5], "little") in _LZMA_DICT_SIZES:
        size = int.from_bytes(head[5:13], "little")
        if size == (1 << 64) - 1 or size < (1 << 40):
            return "lzma"
    if head[257:262] == b"ustar":
        return "tar"
    if len(head) >= 512 and head[:512].strip(b"\x00"):
        try:
            tarfile.TarInfo.frombuf(head[:512], "utf-8", "surrogateescape")   # a V7 header: its checksum holds
            return "tar"
        except Exception:                            # noqa: BLE001 -- (any parse error: not a tar header)
            pass
    return None


_STREAM_NAMES = {"gzip": "gzip", "bz2": "bzip2", "xz": "xz", "lzma": "LZMA"}


class _Decompressed(io.RawIOBase):
    """The decompressed bytes of the ``gzip`` / ``bz2`` / ``xz`` / ``lzma`` (LZMA-alone) stream in the file object
    ``raw`` (read from where it stands), read so that every byte of it is accounted for: each member of a multi-member
    stream in turn (``cat a.gz b.gz``), NUL bytes after a member as padding, and any other byte after a member's end
    that does not start a further member of the same kind raises ``_Unknown`` (Python's own ``bz2`` and ``lzma``
    readers pass over such bytes without a word, and they may be another file joined on).  A stream cut short raises
    ``EOFError``, damaged bytes the decompressor's error.  Seekable as ``tarfile`` needs it: forward by decompressing
    on, back into the last ``_WINDOW`` bytes made without decompressing again, further back from its start again."""

    _WINDOW = 1 << 16
    #: at most this many bytes are made at a time
    _STEP = 1 << 20

    def __init__(self, kind: str, raw: Any) -> None:
        super().__init__()
        self.kind, self.raw, self.origin = kind, raw, raw.tell()
        self._restart()

    def _decompressor(self) -> Any:
        if self.kind == "gzip":
            return zlib.decompressobj(16 + zlib.MAX_WBITS)
        if self.kind == "bz2":
            import bz2
            return bz2.BZ2Decompressor()
        import lzma                                  # (a Python built without lzma: ImportError, an unknown archive)
        return lzma.LZMADecompressor(lzma.FORMAT_ALONE if self.kind == "lzma" else lzma.FORMAT_XZ)

    def _restart(self) -> None:
        self.raw.seek(self.origin)
        self.d = self._decompressor()
        self.made = 0                                # decompressed bytes made so far
        self.kept = bytearray()                      # the last of them, up to ``made``
        self.at = 0                                  # where the next read starts (at most ``made``)
        self.done = False

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def tell(self) -> int:
        return self.at

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_CUR:
            offset += self.at
        elif whence == io.SEEK_END:
            self.at = self.made
            while self._make():
                self.at = self.made
            offset += self.made
        offset = max(0, offset)
        if offset < self.made - len(self.kept):
            self._restart()
        while self.made < offset:
            self.at = self.made                      # (the bytes passed over need not be kept)
            if not self._make():
                break
        self.at = min(offset, self.made)
        return self.at

    def read(self, n: Optional[int] = -1) -> bytes:
        out = []
        left = n if n is not None and n >= 0 else -1
        while left:
            if self.at == self.made and not self._make():
                break
            i = len(self.kept) - (self.made - self.at)
            piece = bytes(self.kept[i:i + left] if left > 0 else self.kept[i:])
            self.at += len(piece)
            out.append(piece)
            if left > 0:
                left -= len(piece)
        return b"".join(out)

    def readinto(self, b: Any) -> int:
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)

    def _make(self) -> int:
        """Up to ``_STEP`` more decompressed bytes, kept; how many (0 at the end of the last member)."""
        while not self.done:
            d = self.d
            if d.eof:                                # a member ended: NUL padding, the next member, or the end
                rest = d.unused_data.lstrip(b"\0")
                while not rest:
                    more = self.raw.read(1 << 16)
                    if not more:
                        self.done = True
                        return 0
                    rest = more.lstrip(b"\0")
                where = self.raw.tell() - len(rest)
                self.d = d = self._decompressor()
                try:
                    data = d.decompress(rest, self._STEP)
                except Exception:                    # noqa: BLE001 -- (any decompressor error: not a member)
                    raise _Unknown("bytes follow the end of its %s stream at byte %d (another file joined to it, or "
                                   "damaged bytes): what they hold is not looked into"
                                   % (_STREAM_NAMES[self.kind], where))
            elif self.kind == "gzip":
                buf = d.unconsumed_tail or self.raw.read(1 << 16)
                if not buf:
                    raise EOFError("Compressed file ended before the end-of-stream marker was reached")
                data = d.decompress(buf, self._STEP)
            else:
                buf = self.raw.read(1 << 16) if d.needs_input else b""
                if d.needs_input and not buf:
                    raise EOFError("Compressed file ended before the end-of-stream marker was reached")
                data = d.decompress(buf, self._STEP)
            if data:
                self.made += len(data)
                self.kept += data
                drop = len(self.kept) - (self.made - self.at) - self._WINDOW
                if drop >= self._WINDOW:             # (only bytes well before the next read are dropped)
                    del self.kept[:drop]
                return len(data)
        return 0


def _decompressing(kind: str, fileobj: Any) -> Any:
    """A file object of the decompressed bytes of the ``gzip`` / ``bz2`` / ``xz`` / ``lzma`` stream ``fileobj``,
    every byte of the file accounted for (``_Decompressed``)."""
    return _Decompressed(kind, fileobj)


def _cut_json_gzip(p: Union[str, Path]) -> bool:
    """True when the file ``p`` is one gzip stream cut short that holds nothing but the start of a JSON text (or
    nothing yet): every byte of it decompresses without an error, the stream's end is not reached, and its first
    decompressed bytes are '{' or '[' (after white space) -- what a run killed while it wrote a ``.json.gz`` product
    leaves in that product's temporary file.  False for anything else, and past ``_SKIM_BUDGET`` decompressed bytes."""
    d = zlib.decompressobj(16 + zlib.MAX_WBITS)
    head, made = b"", 0
    try:
        with open(p, "rb") as fh:
            if fh.read(2) != b"\x1f\x8b":
                return False
            fh.seek(0)
            while True:
                chunk = fh.read(1 << 16)
                if not chunk:
                    break
                while chunk:
                    got = d.decompress(chunk, 1 << 20)
                    made += len(got)
                    if len(head) < 64:
                        head += got[:64 - len(head)]
                    if d.eof or made > _SKIM_BUDGET:
                        return False             # (not cut: its end is there, with whatever follows it)
                    chunk = d.unconsumed_tail
    except (OSError, ValueError, zlib.error):
        return False
    return made == 0 or head.lstrip(b" \t\r\n")[:1] in (b"{", b"[")


def _printable(name: str) -> str:
    """An archive member's ``name`` for a message: each character that is not printable -- a control character that
    could drive a terminal (ESC ...), a format character that reorders text, a byte a tar name could not decode -- as
    an escape (``\\x1b``, ``\\u202e``)."""
    if name.isprintable():
        return name
    out = []
    for ch in name:
        o = ord(ch)
        if ch.isprintable():
            out.append(ch)
        elif 0xDC80 <= o <= 0xDCFF:                  # (an undecodable byte, kept by 'surrogateescape': that byte)
            out.append("\\x%02x" % (o - 0xDC00))
        else:
            out.append("\\x%02x" % o if o < 0x100 else "\\u%04x" % o if o < 0x10000 else "\\U%08x" % o)
    return "".join(out)


def _size_words(n: int) -> str:
    """``n`` bytes for a message: in MiB from 1 MiB up, else in bytes."""
    if n < 1 << 20:
        return "%d bytes" % n
    return "%d MiB" % (n >> 20) if not n % (1 << 20) else "%.1f MiB" % (n / (1 << 20))


def _why(exc: BaseException) -> str:
    """Why an archive could not be read, for the refusal (from the exception the reader raised)."""
    if isinstance(exc, EOFError):
        return "cut short: %s" % (str(exc)[:160] or "it ends early")
    if isinstance(exc, ImportError):
        return "this Python cannot decompress it (no %s module)" % (getattr(exc, "name", None) or "such")
    text = str(exc)[:160]
    return "%s%s" % (type(exc).__name__, ": " + text if text else "")


def _inflated(data: Any, start: int, stop: int, cap: int) -> Optional[bytes]:
    """The raw deflate stream at ``data[start:stop]`` (a ``memoryview``) decompressed, or None when it does not end
    there or would give more than ``cap`` bytes.  Fed in pieces of 16 KiB, so a stream of unknown length (a member
    with a data descriptor) costs what its own bytes do, not the rest of the file."""
    d = zlib.decompressobj(-15)
    out: List[bytes] = []
    got, pos = 0, start
    while not d.eof:
        if d.unconsumed_tail:
            buf = d.unconsumed_tail
        elif pos < stop:
            buf = data[pos:min(stop, pos + (16 << 10))]
            pos += len(buf)
        else:
            return None                              # cut short
        piece = d.decompress(buf, cap + 1 - got)
        got += len(piece)
        if got > cap:
            return None
        out.append(piece)
    return b"".join(out)


def _zip_local_hits(data: bytes) -> Optional[str]:
    """What the local entries of the ZIP bytes ``data`` show of a download of ``versions fetch`` -- for the message
    refusing a ZIP whose central directory cannot be read (cut short) or does not list them: a member named like a
    module's ``.conf`` or text file or like a module ZIP (``_ArchiveScan.name_hit``), a member whose bytes (stored or
    deflated, when they are there in full) are a pinned download or a Saints English variant, one whose stated size
    is a pinned download's while its bytes are not all there, or one in the fetch's Saints English layout
    (``_ArchiveScan.english_hit``).  At most 4096 entries and ``_UNSIZED_ZIP_LIMIT`` decompressed bytes are looked
    at, each entry's bytes once.  None when they show none (the refusal stands all the same)."""
    try:
        t, scan = _fetch_tables(), _ArchiveScan()
        lo, hi = t["text_range"]
        mv = memoryview(data)
        pos, entries, out_left = 0, 0, _UNSIZED_ZIP_LIMIT
        while entries < 4096 and out_left > 0:
            i = data.find(b"PK\x03\x04", pos)
            if i < 0 or i + 30 > len(data):
                return None
            entries += 1
            _v, flags, method, _t, _d, _c, csize, usize, nlen, xlen = struct.unpack_from("<HHHHHIIIHH", data, i + 4)
            name = data[i + 30:i + 30 + nlen].decode("utf-8" if flags & 0x800 else "cp437", "replace")
            shown = _printable(name)
            start = i + 30 + nlen + xlen
            pos = max(i + 4, start + (csize if csize != 0xFFFFFFFF and not flags & 0x8 else 0))
            hit = scan.name_hit(shown, name)
            if hit is not None:
                return ("%s, a file of the CrossWire module %s that `versions fetch` downloads" % (shown, hit[1])
                        if hit[1] else "%s, a download of `versions fetch`" % shown)
            sized = usize in t["by_size"]
            if not flags & 0x1 and (sized or lo <= usize <= hi or flags & 0x8):
                raw: Optional[bytes] = None
                if method == 0 and not flags & 0x8 and len(data) >= start + csize:
                    raw = bytes(mv[start:start + csize])
                elif method == 8:
                    stop = start + csize if not flags & 0x8 else len(data)
                    raw = _inflated(mv, start, min(stop, len(data)), min(out_left, t["largest"]))
                if raw is not None:
                    out_left -= len(raw)
                    found = _pinned_bytes(raw)
                    if found:
                        return "%s (the bytes of %s)" % (shown, found)
                elif sized:
                    return "%s (%d bytes, the size of the download %s, its bytes not all there)" % (
                        shown, usize, t["by_size"][usize][0][2])
            if scan.english_hit(shown, name) is not None:
                return "%s, a download of `versions fetch` by its place in the fetch's layout" % shown
        return None
    except Exception:                                # noqa: BLE001 -- the message only: the refusal stands
        return None


def _cut_zip(data: bytes, why: str = "") -> str:
    """Why the ZIP bytes ``data`` (that start like a ZIP) cannot be read (``why``: the reader's error, if any), and
    what their local entries show."""
    hits = _zip_local_hits(data)
    return ("it starts like a ZIP but its central directory cannot be read: cut short (an interrupted copy or "
            "download) or damaged%s%s" % (" (%s)" % why if why else "",
                                          "; its local entries show %s" % hits if hits else ""))


#: The compression methods a local ZIP header may state (``_plausible_local``): those of ``_ZIP_METHODS``, stored,
#: deflated, and the other numbers APPNOTE assigns below 20.
_LOCAL_METHODS = frozenset(range(0, 20)) | frozenset(_ZIP_METHODS)


def _plausible_local(head: bytes) -> bool:
    """True when ``head`` (at least 30 bytes, more for the name) reads as a ZIP local header: the signature, a
    version needed of at most 6.3 (APPNOTE's highest), a known compression method, a name of 1 to 4096 bytes with
    no NUL.  Program code that merely holds the 4-byte signature (an unzip stub of a self-extracting archive) does
    not."""
    if len(head) < 30 or head[:4] != b"PK\x03\x04":
        return False
    version, _flags, method = struct.unpack_from("<HHH", head, 4)
    nlen = struct.unpack_from("<H", head, 26)[0]
    name = head[30:30 + nlen]
    return ((version & 0xFF) <= 63 and method in _LOCAL_METHODS and 0 < nlen <= 4096 and len(name) == nlen
            and b"\x00" not in name)


def _zip_end(fh: Any, size: int) -> Optional[int]:
    """Where the end-of-central-directory record that ``zipfile`` reads in the ZIP file ``fh`` (``size`` bytes) ends,
    with the comment it states (found as ``zipfile`` finds it: the last 22 bytes, else the last signature in the last
    64 KiB); None when there is none."""
    base = max(0, size - (1 << 16) - 22)
    fh.seek(base)
    tail = fh.read(size - base)
    if len(tail) >= 22 and tail[-22:-18] == b"PK\x05\x06" and tail[-2:] == b"\x00\x00":
        return size
    i = tail.rfind(b"PK\x05\x06")
    if i < 0 or len(tail) - i < 22:
        return None
    return min(size, base + i + 22 + struct.unpack_from("<H", tail, i + 20)[0])


def _zip_unlisted(fh: Any, size: int, z: zipfile.ZipFile) -> Optional[int]:
    """The offset of the first local header (``_plausible_local``) in the ZIP file ``fh`` (``size`` bytes, opened as
    ``z``) that its central directory does not account for, or None.  Accounted for: each listed entry (its local
    header, name, extra field, data and data descriptor), the central directory with the records after it and the end
    record's comment.  Any other byte range that holds a local header holds entries of another archive: an archive
    cut before its central directory whose remaining bytes end with a complete ZIP (a stored ``.zip`` or ``.jar``
    member: ``zipfile`` then reads only that inner archive, and every byte before it is a prefix to it), ZIP bytes
    joined to another ZIP, an end record added to a cut ZIP, an entry left behind when another was deleted in place.
    Only the bytes not accounted for are read (none in an ordinary ZIP; the stub of a self-extracting archive)."""
    spans: List[Tuple[int, int]] = []
    for info in z.infolist():
        h = info.header_offset
        fh.seek(h)
        head = fh.read(30)
        end = h + 30
        if len(head) == 30 and head[:4] == b"PK\x03\x04":
            nlen, xlen = struct.unpack_from("<HH", head, 26)
            end += nlen + xlen + info.compress_size
            if info.flag_bits & 0x8:                 # a data descriptor: its signature is optional, ZIP64 sizes wider
                fh.seek(end)
                end += (16 if fh.read(4) == b"PK\x07\x08" else 12) + (
                    8 if max(info.compress_size, info.file_size) >= 0xFFFFFFFF else 0)
        spans.append((h, end))
    end_rec = _zip_end(fh, size)
    spans.append((max(0, z.start_dir), end_rec if end_rec is not None else size))
    pos = 0
    for a, b in sorted(spans) + [(size, size)]:
        a = min(a, size)
        while pos < a:                               # the bytes [pos, a): accounted for by nothing
            fh.seek(pos)
            chunk = fh.read(min(a - pos, 1 << 20) + 3)
            i = chunk.find(b"PK\x03\x04")
            while 0 <= i and pos + i < a:
                fh.seek(pos + i)
                if _plausible_local(fh.read(30 + 4096)):
                    return pos + i
                i = chunk.find(b"PK\x03\x04", i + 1)
            pos += max(1, len(chunk) - 3)
        pos = max(pos, b)
    return None


def _unlisted_zip(data: bytes, off: int) -> str:
    """Why a ZIP whose bytes ``data`` (from the unlisted local header at ``off`` on) its central directory does not
    account for is refused, and what those local entries show."""
    hits = _zip_local_hits(data)
    return ("it holds ZIP entries its central directory does not list (a local entry at byte %d): a ZIP cut short "
            "(an interrupted copy or download) whose remaining bytes end with another, complete ZIP, or ZIP bytes "
            "joined to other ZIP bytes%s" % (off, "; its local entries show %s" % hits if hits else ""))


class _ArchiveScan:
    """The archives of one file looked into (``_archive_download``), with the bytes still to be read out of them
    (``_ARCHIVE_BUDGET``) and still to be passed over (``_SKIM_BUDGET``).  Every byte of an archive is accounted for:
    a member is looked into, or its last bytes are seen to hold no ZIP end record; a compressed stream is read to its
    end (``_Decompressed``); after a tar's end only NUL padding follows (``tar``); a ZIP's central directory accounts
    for every local entry, and after its end record only NUL padding or an archive follows (``unlisted``)."""

    def __init__(self) -> None:
        self.t = _fetch_tables()
        self.left = _ARCHIVE_BUDGET
        self.skim_left = _SKIM_BUDGET

    def read(self, fh: Any, n: int) -> bytes:
        """At most ``n`` bytes of ``fh``, counted against the budget (``_Unknown`` beyond it)."""
        data = fh.read(n)
        self.left -= len(data)
        if self.left < 0:
            raise _Unknown("more than %s would have to be read out of it" % _size_words(_ARCHIVE_BUDGET))
        return data

    def charge(self, n: int) -> None:
        """``n`` decompressed bytes passed over (not kept), counted against ``_SKIM_BUDGET`` (``_Unknown`` beyond
        it)."""
        self.skim_left -= max(0, n)
        if self.skim_left < 0:
            raise _Unknown("more than %s would have to be decompressed to read it to its end"
                           % _size_words(_SKIM_BUDGET))

    def skim(self, fh: Any, n: int) -> bytes:
        """At most ``n`` bytes of ``fh``, passed over (``charge``)."""
        data = fh.read(n)
        self.charge(len(data))
        return data

    def wanted(self, size: int, head: bytes) -> bool:
        lo, hi = self.t["text_range"]
        return size in self.t["by_size"] or (lo <= size <= hi and _text_like(head))

    def name_hit(self, shown: str, name: str) -> Optional[Tuple[str, Optional[str]]]:
        """A member that is a download by its name: ``mods.d/<module>.conf`` at any depth (the module), a module's
        text file in its ``<module>/`` folder (the module), a module ZIP name or its ``.part``."""
        key = name.replace("\\", "/").casefold()
        parts = key.split("/")
        for m in self.t["modules"]:
            conf = "mods.d/%s.conf" % m
            if key == conf or key.endswith("/" + conf):
                return shown, m
        if len(parts) >= 2 and parts[-2] in self.t["modules"] and parts[-1].endswith(_ZTEXT_SUFFIXES):
            return shown, parts[-2]
        if parts[-1] in self.t["zips"]:
            return shown, None
        return None

    def english_hit(self, shown: str, name: str) -> Optional[Tuple[str, Optional[str]]]:
        """A member in the fetch's Saints English layout, as ``_fetch_layout`` knows a plain file there, whatever its
        bytes (a partial or cut download): ``<book folder>/<pinned file>.part``, or ``english/<book folder>/<pinned
        file>`` (``\\`` read as ``/``, names case-folded)."""
        parts = name.replace("\\", "/").casefold().split("/")
        own = self.t["english"].get(parts[-2]) if len(parts) >= 2 else None
        if own and parts[-1] in own and (parts[-1].endswith(".part") or (len(parts) >= 3 and parts[-3] == "english")):
            return shown, None
        return None

    def ends_like_zip(self, fh: Any, size: int, start: int, costly: bool) -> bool:
        """True when the last ``_ZIP_TAIL`` bytes of the member ``fh`` (``size`` bytes, the first ``start`` of them
        read) hold a ZIP end record, as ``zipfile`` looks for one: a ZIP behind other bytes (a self-extracting
        archive, a prefixed ZIP) that does not start like an archive.  The bytes looked at count against
        ``_SKIM_BUDGET`` (``charge``), and so do those passed over to reach them in a ``costly`` member (compressed in
        a ZIP: decompressed on the way); a stored ZIP member or a tar member is sought into."""
        if size < 22:
            return False
        at = max(start, size - _ZIP_TAIL)
        self.charge(size - (start if costly else at))
        fh.seek(at)
        return b"PK\x05\x06" in fh.read(size - at)

    def member(self, shown: str, name: str, size: int, opener: Any, depth: int,
               costly: bool = False) -> Optional[Tuple[str, Optional[str]]]:
        """The member ``name`` (``shown``: its place for the message, printable) of ``size`` bytes, ``opener()`` its
        bytes (``costly``: compressed in a ZIP): a download by its name (``name_hit``), by its bytes or what it holds
        (``blob``: read when its size is a pinned download's, or a Saints English variant's and it may be text, when
        it starts like an archive, or when it ends like a ZIP, ``ends_like_zip``), or by its place in the fetch's
        Saints English layout (``english_hit``, when its bytes tell nothing: the bytes' message is the fuller
        one)."""
        hit = self.name_hit(shown, name.replace("\\", "/"))
        if hit is not None:
            return hit
        try:
            fh = opener()
            if fh is None:
                return self.english_hit(shown, name)
            with fh:
                head = self.read(fh, 512)
                kind = _blob_kind(head)
                if kind in _UNREADABLE_KINDS:
                    raise _Unknown("%s is %s, a format this check cannot look into" % (shown, _UNREADABLE_KINDS[kind]))
                if kind is None and not self.wanted(size, head):
                    if not self.ends_like_zip(fh, size, len(head), costly):
                        return self.english_hit(shown, name)
                    if size <= _UNSIZED_ZIP_LIMIT:
                        fh.seek(len(head))           # (a ZIP behind other bytes: read in full, as at the top level)
                if size > _UNSIZED_ZIP_LIMIT:
                    raise _Unknown("%s is an archive of %s inside another archive, and archives inside archives are "
                                   "read only up to %s" % (shown, _size_words(size), _size_words(_UNSIZED_ZIP_LIMIT)))
                data = head + self.read(fh, size + 1 - len(head))
        except _Unknown:
            raise
        except Exception as exc:                     # noqa: BLE001 -- damaged, cut short, a method Python lacks
            raise _Unknown("%s cannot be read (%s)" % (shown, _why(exc)))
        return self.blob(shown, data, depth) or self.english_hit(shown, name)

    def blob(self, shown: str, data: bytes, depth: int) -> Optional[Tuple[str, Optional[str]]]:
        """The bytes ``data`` of ``shown``: a pinned download, or an archive to look into one level deeper."""
        found = _pinned_bytes(data)
        if found:
            return "%s (the bytes of %s)" % (shown, found), None
        kind = _blob_kind(data[:512])
        if kind in _UNREADABLE_KINDS:
            raise _Unknown("%s is %s, a format this check cannot look into" % (shown, _UNREADABLE_KINDS[kind]))
        bio = io.BytesIO(data)
        if kind is None and zipfile.is_zipfile(bio):  # (a ZIP after other bytes: a self-extracting archive)
            kind = "zip"
        if kind is None:
            return None
        if depth >= _ARCHIVE_DEPTH:
            raise _Unknown("%s is an archive nested more than %d levels deep" % (shown, _ARCHIVE_DEPTH))
        bio.seek(0)
        try:
            if kind == "zip":
                try:
                    z = zipfile.ZipFile(bio)
                except zipfile.BadZipFile:
                    raise _Unknown("%s: %s" % (shown, _cut_zip(data)))
                with z:
                    return self.zip(z, shown + " > ", depth + 1) or self.unlisted(bio, z, shown, depth)
            if kind == "tar":
                with tarfile.open(fileobj=bio, mode="r:") as tf:
                    return self.tar(tf, shown + " > ", depth + 1)
            with _decompressing(kind, bio) as fh:
                return self.stream(fh, shown + " (decompressed)", depth + 1)
        except _Unknown:
            raise
        except Exception as exc:                     # noqa: BLE001 -- damaged, cut short, a decompressor Python lacks
            raise _Unknown("%s cannot be read in full (%s)" % (shown, _why(exc)))

    def stream(self, fh: Any, shown: str, depth: int) -> Optional[Tuple[str, Optional[str]]]:
        """The decompressed stream ``fh`` (``_Decompressed``), read to its end: an archive inside it (held in memory
        up to ``_UNSIZED_ZIP_LIMIT``), bytes no larger than any pinned download, or longer bytes, of which only the
        last ``_ZIP_TAIL`` are kept: when those hold a ZIP end record (a ZIP behind other bytes: a self-extracting
        archive), the stream is read again in full and looked into (refused beyond ``_UNSIZED_ZIP_LIMIT``)."""
        try:
            head = self.read(fh, 512)
            if _blob_kind(head) is None:
                data = head + self.read(fh, self.t["largest"] + 1 - len(head))
                if len(data) > self.t["largest"]:
                    size, tail = len(data), data[-_ZIP_TAIL:]
                    while True:                      # (read to its end: every member, every byte after them)
                        chunk = self.skim(fh, 1 << 20)
                        if not chunk:
                            break
                        size += len(chunk)
                        tail = (tail + chunk)[-_ZIP_TAIL:]
                    if b"PK\x05\x06" not in tail:
                        return None                  # larger than any download, and no archive
                    if size > _UNSIZED_ZIP_LIMIT:
                        raise _Unknown("%s end like a ZIP behind other bytes (a self-extracting archive?) and are %s "
                                       "long, and archives inside compressed files are read only up to %s"
                                       % (shown, _size_words(size), _size_words(_UNSIZED_ZIP_LIMIT)))
                    fh.seek(0)
                    data = self.read(fh, size + 1)
            else:
                data = head + self.read(fh, _UNSIZED_ZIP_LIMIT + 1 - len(head))
                if len(data) > _UNSIZED_ZIP_LIMIT:
                    raise _Unknown("%s holds an archive larger than %s, and archives inside compressed files are "
                                   "read only up to that size" % (shown, _size_words(_UNSIZED_ZIP_LIMIT)))
        except _Unknown:
            raise
        except Exception as exc:                     # noqa: BLE001 -- a damaged or cut stream
            raise _Unknown("%s cannot be read in full (%s)" % (shown, _why(exc)))
        return self.blob(shown, data, depth)

    @staticmethod
    def _zip_open(z: zipfile.ZipFile, info: zipfile.ZipInfo, shown: str) -> Any:
        """``z.open(info)``, or ``_Unknown`` naming why the member cannot be read (encrypted, a method Python lacks)."""
        if info.flag_bits & 0x1:
            raise _Unknown("%s is encrypted (it cannot be read without its password)" % shown)
        try:
            return z.open(info)
        except NotImplementedError:
            raise _Unknown("%s is compressed with %s, a method this Python's zipfile cannot read"
                           % (shown, _ZIP_METHODS.get(info.compress_type, "method %d" % info.compress_type)))

    def unlisted(self, fh: Any, z: zipfile.ZipFile, shown: str, depth: int) -> Optional[Tuple[str, Optional[str]]]:
        """The bytes of the ZIP ``fh`` (opened as ``z``; ``shown``: its place, "" for the file itself) that its central
        directory does not account for (``_zip_unlisted``): a local header among them is refused (``_Unknown``, with
        what those local entries show); after its end record and comment, NUL padding is passed over, an archive is
        looked into like a member, and any other bytes are refused (``_Unknown``: what they hold is not looked
        into) -- unless the ZIP lists no entry and the file does not start like one (an end record's signature in
        program code, a compiled ``zipimport``, say: no ZIP).  None when they hold nothing."""
        fh.seek(0, 2)
        size = fh.tell()
        off = _zip_unlisted(fh, size, z)
        where = "%s: " % shown if shown else ""
        if off is not None:
            fh.seek(off)
            raise _Unknown(where + _unlisted_zip(fh.read(_UNSIZED_ZIP_LIMIT), off))
        end = _zip_end(fh, size)
        if end is None or end >= size:
            return None
        fh.seek(end)
        rest = self.read(fh, size - end)
        if not rest.strip(b"\0"):
            return None                              # NUL padding
        hit = self.blob("%sthe %d bytes after its end record" % (shown + " > " if shown else "", size - end), rest,
                        depth + 1)
        if hit is not None or _blob_kind(rest[:512]) is not None or zipfile.is_zipfile(io.BytesIO(rest)):
            return hit
        fh.seek(0)
        if not z.infolist() and _blob_kind(fh.read(512)) != "zip":
            return None                              # (no ZIP: a file holding the record's signature, program code)
        raise _Unknown("%s%d bytes follow the end record of its ZIP (and its comment), neither NUL padding nor an "
                       "archive this check reads: what they hold is not looked into" % (where, size - end))

    def zip(self, z: zipfile.ZipFile, prefix: str, depth: int) -> Optional[Tuple[str, Optional[str]]]:
        for info in z.infolist():
            name = info.filename.replace("\\", "/")
            shown = prefix + _printable(name)
            if info.is_dir():
                hit = self.name_hit(shown, name)
            else:
                hit = self.member(shown, name, info.file_size,
                                  lambda i=info, n=shown: self._zip_open(z, i, n), depth,
                                  costly=info.compress_type != zipfile.ZIP_STORED)
            if hit is not None:
                return hit
        return None

    def tar(self, tf: tarfile.TarFile, prefix: str, depth: int) -> Optional[Tuple[str, Optional[str]]]:
        """The members of the tar ``tf``, then the bytes after the point where its reader stopped -- its end-of-
        archive blocks, or a member header it cannot read (``tarfile`` stops there without a word, while GNU tar
        skips to the next header and reads on): only NUL padding may follow, anything else is refused (``_Unknown``:
        a second archive joined to it, ``cat a.tar b.tar``, or members behind a damaged header)."""
        for m in tf:
            shown = prefix + _printable(m.name)
            if m.isfile():
                hit = self.member(shown, m.name, m.size, lambda m=m: tf.extractfile(m), depth)
            else:
                hit = self.name_hit(shown, m.name)
            if hit is not None:
                return hit
        fo, at = tf.fileobj, tf.offset
        fo.seek(at)
        while True:
            chunk = self.skim(fo, 1 << 16)
            if not chunk:
                return None
            body = chunk.lstrip(b"\0")
            if body:
                raise _Unknown("%sbytes follow the end of its tar archive at byte %d of the tar (a second archive "
                               "joined to it, or a member header that cannot be read): what they hold is not looked "
                               "into" % (prefix[:-3] + ": " if prefix else "", at + len(chunk) - len(body)))
            at += len(chunk)


def _start_of(p: Union[str, Path]) -> bytes:
    """The first ``_UNSIZED_ZIP_LIMIT`` bytes of ``p`` (for ``_cut_zip``'s message); empty when it cannot be read."""
    try:
        with open(p, "rb") as fh:
            return fh.read(_UNSIZED_ZIP_LIMIT)
    except (OSError, ValueError):
        return b""


def _archive_download(p: Union[str, Path]) -> Optional[Tuple[str, Optional[str]]]:
    """``(what, module)`` when the regular file ``p`` is an archive (``_ArchiveScan``: a ZIP by its signature whatever
    its name, a tar, a gzip / bzip2 / xz / LZMA file, and the archives inside those) that holds a download of
    ``versions fetch``: ``mods.d/<module>.conf`` of a module the fetch knows at any depth, or a module's text file in
    its ``<module>/`` folder (``module`` set); a member named like a module ZIP or its ``.part`` (a fetch folder
    zipped); a member, or a decompressed stream, whose bytes are a pinned download (``_pinned_bytes``).  None when it
    is no archive or holds none.  ``_Unknown`` (its text says why) when what it holds cannot be told: an archive that
    cannot be read in full (damaged; a ZIP cut before its central directory, ``_cut_zip``, whose local entries are
    looked at for the message; an encrypted member, a compression method Python lacks, too deep, too much to read
    out; a ZIP holding local entries its central directory does not account for, or bytes after its end record
    that are neither NUL padding nor an archive, ``_ArchiveScan.unlisted``; bytes after a tar's end, or behind a
    member header that cannot be read, ``_ArchiveScan.tar``; bytes after a compressed stream, ``_Decompressed``), a
    format this check cannot read (``_UNREADABLE_KINDS``); ``_Unopenable`` when the file cannot be opened.  A member
    in the fetch's Saints English layout counts by its place (``_ArchiveScan.english_hit``); a member that ends like a
    ZIP (a self-extracting archive) is read in full (``_ArchiveScan.ends_like_zip``).  The file's own bytes are
    ``_pinned_download``'s."""
    try:
        if not os.path.isfile(p):
            return None
        with open(p, "rb") as fh:
            head = fh.read(512)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, ValueError) as exc:
        raise _Unopenable("%s: %s" % (type(exc).__name__, getattr(exc, "strerror", None) or exc))
    kind = _blob_kind(head)
    if kind in _UNREADABLE_KINDS:
        raise _Unknown("it is %s, a format this check cannot look into" % _UNREADABLE_KINDS[kind])
    scan = _ArchiveScan()
    try:
        if zipfile.is_zipfile(p):
            try:
                z = zipfile.ZipFile(p)
            except zipfile.BadZipFile as exc:
                if kind == "zip":
                    raise
                raise _Unknown("it ends like a ZIP (an end-of-central-directory record in its last 64 KiB) but cannot "
                               "be read as one (%s)" % _why(exc))
            with z, open(p, "rb") as fh:
                found = scan.zip(z, "", 1)
                if found is None and kind in ("zip", None):   # (a tar or a compressed file: its own reader below)
                    found = scan.unlisted(fh, z, "", 0)
            if found is not None or kind == "zip":
                return found
        elif kind == "zip":                          # no end-of-central-directory record: cut short, or damaged
            raise _Unknown(_cut_zip(_start_of(p)))
        # a tar is one whose first block is a tar header (``_blob_kind``), as inside an archive: ``tarfile.is_tarfile``
        # also says so of a file that starts with a NUL block, and of some that are no tar at all
        if kind == "tar":
            with tarfile.open(p, "r:") as tf:
                return scan.tar(tf, "", 1)
        if kind in _STREAM_KINDS:
            with open(p, "rb") as raw:
                try:
                    with _decompressing(kind, raw) as probe:
                        is_tar = _blob_kind(probe.read(512)) == "tar"
                except Exception:                    # noqa: BLE001 -- (read again below, which tells the reason)
                    is_tar = False
                raw.seek(0)
                with _decompressing(kind, raw) as fh:
                    if is_tar:                       # (read as it streams, every byte of the file accounted for)
                        with tarfile.open(fileobj=fh, mode="r:") as tf:
                            return scan.tar(tf, "", 1)
                    return scan.stream(fh, "its decompressed bytes", 1)
        return None
    except _Unknown:
        raise
    except zipfile.BadZipFile as exc:                # a ZIP whose central directory is there but damaged
        raise _Unknown(_cut_zip(_start_of(p), _why(exc)))
    # a damaged archive (TarError, zlib / lzma / bz2 errors, EOFError, struct.error ...) or a decompressor this Python
    # lacks (ImportError): what the archive holds is unknown
    except Exception as exc:                         # noqa: BLE001
        raise _Unknown("it cannot be read in full (%s)" % _why(exc))


def _fetch_message(where: str, fix: str, path: Path, module: Optional[str] = None, *, pinned: Optional[str] = None,
                   member: Optional[str] = None, unpacked: bool = False, above: bool = False) -> str:
    """The refusal of an open output folder tree that holds (or, ``above``, lies in a folder holding) a download of
    ``versions fetch``: ``path`` holds it by its name and place (no keyword), by its bytes (``pinned``: the pinned
    path, with what ``_variant_match`` says of a variant), as the CrossWire ``module`` (an archive, ``member`` naming
    what in it says so, or ``unpacked``)."""
    if unpacked:
        what = "%s, the unpacked CrossWire module %s that `versions fetch` downloads" % (path, module)
    elif module:
        renamed = Path(path).name.casefold() not in _fetch_tables()["zips"]
        what = "%s, the CrossWire module %s that `versions fetch` downloads%s%s" % (
            path, module, ", under another name" if renamed else "", " (%s inside it)" % member if member else "")
    elif member is not None:
        what = "%s, an archive holding %s, a download of `versions fetch`" % (path, member)
    elif pinned and _is_variant(pinned) and not pinned.endswith(_VARIANT_NOTE):
        what = ("%s, a copy of the `versions fetch` download %s (its size and digest match the pinned table once it is "
                "read as text and its line ends and byte-order mark are those of the download)" % (path, pinned))
    elif pinned and _is_variant(pinned):
        what = ("%s, a copy of the `versions fetch` download %s (its size and digest match the pinned table once its "
                "line ends and byte-order mark are those of the download)" % (path, pinned))
    elif pinned:
        what = "%s, a copy of the `versions fetch` download %s (its size and digest match the pinned table)" % (
            path, pinned)
    else:
        what = "%s, a download of `versions fetch` by its name and place (or a file of that name)" % path
    rule = ("an open output folder never lies in a folder that holds such a download directly or in the layouts "
            "`versions fetch` writes (<book>%s, english%s<book>%s)" % (os.sep, os.sep, os.sep) if above else
            "open output never shares a folder tree with it")
    return ("%s, which holds %s: the folder `versions fetch` downloads into is kept local-only (it may hold the Saints "
            "English, which states no licence, and Vulgate_HebPs, Tier 5 unless the owner accepts its Public Domain "
            "label), whatever this run reads or accepts (CTS_TRILINGUAL_ENGLISH_OPEN and --accept-crosswire-pd-label do "
            "not lift this rule), and %s -- %s for the open output (nothing was written there)"
            % (where, what, rule, fix))


def _above_fix(folder: Path, f: Path) -> str:
    """The remedy for a download ``f`` found in (or the fetch's layouts below) ``folder``, a folder an open ``--out``
    lies in: ``f`` kept where no folder above an output folder looks for it, or an output folder elsewhere."""
    return ("keep %s in a sub-folder of its own (%s, say), not directly in %s, in %s%s<book>%s or in %s%s<book>%s, "
            "or use a folder outside %s" % (f.name, folder / "inputs", folder, folder, os.sep, os.sep,
                                            folder / "english", os.sep, os.sep, folder))

# -- links, junctions, mount points and hard links below an open output folder --------------------------------------
#
# The writer creates only plain folders and regular files.  An entry below an open ``--out`` that leads elsewhere or
# is shared with another path -- a symbolic link, a Windows junction, volume mount point or other name-surrogate
# reparse point, a mount point (a bind mount), a file with several hard links -- would put whatever it leads to into a
# copy of the folder that crosses it (``zip -r``, ``cp -rL``, ``robocopy``), and the run marker cannot vouch for it.  So
# an open run refuses any such entry, whatever it leads to, and the folder tree is walked WITHOUT following anything
# (``_refuse_links_below``).  A reparse point that leads nowhere -- a cloud-file placeholder (OneDrive Files
# On-Demand), a WOF-compressed or a deduplicated file -- holds its own data and counts as the plain file it is; a
# reparse tag that is neither such a known tag nor a name surrogate, or that cannot be read, is refused (fail closed).

#: ``FILE_ATTRIBUTE_REPARSE_POINT`` (Windows ``st_file_attributes``).
_REPARSE_POINT = getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)
#: The name-surrogate bit of a reparse tag (``IsReparseTagNameSurrogate``): the entry stands for another path -- a
#: symbolic link (0xA000000C), a junction or volume mount point (0xA0000003), a WSL symbolic link (0xA000001D).
_NAME_SURROGATE = 0x20000000
#: Reparse tags known to keep the file's own data and lead nowhere, besides the cloud-file family (``_plain_reparse_tag``):
#: WOF-compressed files (``IO_REPARSE_TAG_WOF``) and Data Deduplication (``IO_REPARSE_TAG_DEDUP``).
_PLAIN_REPARSE_TAGS = frozenset({0x80000017, 0x80000013})


def _plain_reparse_tag(tag: int) -> bool:
    """True for a reparse tag that keeps the file's own data and leads nowhere: a cloud-file placeholder
    (``IO_REPARSE_TAG_CLOUD`` 0x9000001A and ``CLOUD_1`` ... ``CLOUD_F``, 0x9000101A ... 0x9000F01A: OneDrive Files
    On-Demand and other sync clients), WOF 0x80000017, Data Deduplication 0x80000013.  None of them is a name surrogate."""
    return tag in _PLAIN_REPARSE_TAGS or (tag & 0xFFFF0FFF) == 0x9000001A


def _listed_stat(entry: Any) -> Any:
    """The directory listing's own record of ``entry`` (``os.DirEntry.stat(follow_symlinks=False)``; on Windows the
    attributes and reparse tag of the entry itself, from FindFirstFile: never traversed), or None.  ``os.lstat``
    traverses a reparse point that is not a name surrogate on Windows and then reports no tag."""
    try:
        return entry.stat(follow_symlinks=False)
    except (OSError, ValueError, AttributeError):
        return None


def _link_kind(p: Union[str, Path], st: Any, listed: Any = None) -> Optional[str]:
    """What makes the entry ``p`` (``st``: its ``os.lstat``; ``listed``: the listing's record of it, ``_listed_stat``)
    lead elsewhere or be shared with another path: ``"a symbolic link"``, ``"a junction"`` (``os.path.isjunction``,
    Python 3.12+), ``"a reparse point (...)"`` (Windows: ``FILE_ATTRIBUTE_REPARSE_POINT`` with a name-surrogate tag, a tag
    not known to lead nowhere, or no tag that can be read -- fail closed; a cloud-file placeholder, a WOF-compressed or a
    deduplicated file is a plain file here, ``_plain_reparse_tag``), ``"a file with N hard links"`` (a regular file
    whose ``st_nlink`` is above 1); None for a plain folder or file."""
    if stat.S_ISLNK(st.st_mode):
        return "a symbolic link"
    isjunction = getattr(os.path, "isjunction", None)
    if isjunction is not None and isjunction(p):
        return "a junction"
    attrs = getattr(st, "st_file_attributes", 0) or 0
    tag = getattr(st, "st_reparse_tag", 0) or 0
    if listed is not None:
        attrs |= getattr(listed, "st_file_attributes", 0) or 0
        tag = tag or getattr(listed, "st_reparse_tag", 0) or 0
    if attrs & _REPARSE_POINT and not _plain_reparse_tag(tag):
        if not tag:
            why = "its reparse tag cannot be read"
        elif tag & _NAME_SURROGATE:
            why = "reparse tag 0x%08x: it stands for another path, as a junction, a volume mount point or a symbolic " \
                  "link does" % tag
        else:
            why = "reparse tag 0x%08x, not one known to keep the file's own data (a cloud-file placeholder, a WOF-" \
                  "compressed or a deduplicated file)" % tag
        return "a reparse point (%s)" % why
    if stat.S_ISREG(st.st_mode) and st.st_nlink > 1:
        return "a file with %d hard links" % st.st_nlink
    return None


def _on_windows() -> bool:
    return os.name == "nt"


def _exact_path(p: Union[str, Path], nt: Optional[bool] = None) -> str:
    """``p`` (absolute) spelt so that the system looks every name up exactly as given: on Windows (``nt``, default: this
    platform) the ``\\\\?\\`` form (``\\\\?\\C:\\...``, ``\\\\?\\UNC\\server\\share\\...``), in which a trailing dot or
    space is kept and nothing is normalised; elsewhere ``p`` itself."""
    s = os.fspath(p)
    if not (_on_windows() if nt is None else nt):
        return s
    import ntpath
    if s.startswith(("\\\\?\\", "\\\\.\\")):
        return s
    s = ntpath.normpath(s)
    if s.startswith("\\\\"):
        return "\\\\?\\UNC\\" + s[2:]
    return "\\\\?\\" + s


#: Where Linux lists the mount points this process sees.
_MOUNTINFO = "/proc/self/mountinfo"


def _mount_entries() -> Optional[List[Tuple[str, str, str]]]:
    """``(device, root, mount point)`` of each mount this process sees, in the order of ``/proc/self/mountinfo``
    (fields 3, 4 and 5: ``major:minor``, the folder of that file system mounted there -- ``/`` unless it is a bind
    mount of a sub-folder -- and where; octal escapes such as ``\\040`` decoded), or None where that cannot be read
    (not Linux)."""
    try:
        with open(_MOUNTINFO, "rb") as fh:
            data = fh.read()
    except (OSError, ValueError):
        return None

    def decoded(raw: bytes) -> str:
        return os.fsdecode(re.sub(rb"\\([0-7]{3})", lambda m: bytes([min(int(m.group(1), 8), 255)]), raw))
    found = []
    for line in data.splitlines():
        fields = line.split(b" ")
        if len(fields) > 4:
            found.append((os.fsdecode(fields[2]), decoded(fields[3]), decoded(fields[4])))
    return found


def _mount_points() -> Optional[List[str]]:
    """The mount points this process sees (``_mount_entries``: ``/proc/self/mountinfo``, field 5), or None where that
    cannot be read (not Linux)."""
    entries = _mount_entries()
    return None if entries is None else [mp for _dev, _root, mp in entries]


def _posix_within(path: str, folder: str) -> bool:
    return path == folder or folder == "/" or path.startswith(folder.rstrip("/") + "/")


def _bind_aliases(folder: Path) -> List[Path]:
    """Other spellings of the existing folder ``folder`` (resolved) that the mount table shows: when the mount it lies
    on (the longest mount point holding it, the last one listed) is a bind mount of a SUB-folder of its file system
    (``_mount_entries``: a root other than ``/``), the same folder reached through each other mount of that device
    whose root holds it -- ``/srv/T/sub`` for ``/mnt/V`` after ``mount --bind /srv/T/sub /mnt/V``.  A folder reached
    that way lies inside whatever holds the other spelling (an input folder, the repository, a git work tree), which
    neither its own spelling nor its parents show.  Only spellings that are the same folder by identity count.  []
    without a mount table (not Linux), or on a mount of a whole file system."""
    entries = _mount_entries()
    if not entries:
        return []
    s = os.fspath(folder)
    best: Optional[Tuple[str, str, str]] = None
    for dev, root, mp in entries:
        if _posix_within(s, mp) and (best is None or len(mp) >= len(best[2])):
            best = (dev, root, mp)
    if best is None or best[1] == "/":
        return []
    own = _PathProbe._identity(folder)
    if own is None:
        return []
    dev, root, mp = best
    inner = posixpath.normpath(posixpath.join(root, posixpath.relpath(s, mp)))
    found: List[Path] = []
    for d2, r2, m2 in entries:
        if d2 != dev or not _posix_within(inner, r2):
            continue
        alias = Path(posixpath.normpath(posixpath.join(m2, posixpath.relpath(inner, r2))))
        if os.fspath(alias) != s and alias not in found and _PathProbe._identity(alias) == own:
            found.append(alias)
    return found


def _input_identities(inputs: Iterable[Any]) -> Dict[Tuple[int, int], Path]:
    """{(st_dev, st_ino): the input as given} of the run's inputs that exist (links followed), except a folder holding
    only caches (``_only_caches``: the run's own ``--cache-dir`` may lie inside its ``--out``).  A file system without
    file numbers (st_ino 0) gives none."""
    found: Dict[Tuple[int, int], Path] = {}
    for inp in inputs:
        if inp is None or str(inp) == "":
            continue
        ip = _spelled_absolute(inp)
        try:
            st = os.stat(ip)
        except (OSError, ValueError):
            continue
        if st.st_ino and not (stat.S_ISDIR(st.st_mode) and _only_caches(ip)):
            found.setdefault((st.st_dev, st.st_ino), ip)
    return found


def _refuse_links_below(rp: Path, input_ids: Mapping[Tuple[int, int], Path]) -> None:
    """``OutputRefused`` when an entry below the open output folder ``rp`` (resolved) is a symbolic link, a junction or
    other reparse point that leads elsewhere, or a file with several hard links (``_link_kind``), a mount point (Linux:
    every mount point this process sees below ``rp``, ``_mount_points``; elsewhere a folder on another device than the
    folder it lies in), or an input of the run by identity (``input_ids``: an input reached through a bind mount, say).
    Walked without following anything (nor junctions on Windows, which ``os.walk`` follows), each name looked up
    exactly as listed (``_exact_path``).  Refused as well (fail closed): a folder that cannot be listed; an entry that
    cannot be examined, or that the listing still shows but cannot be found by its listed name; on Windows a name that
    ends with a dot or a space (programs that are given that name open another one, or none)."""
    tail = ("An open output folder holds no symbolic link, junction, mount point or hard link (the writer never makes "
            "one): a copy that crosses one (zip -r, cp -rL, robocopy) would publish whatever it leads to, such as an "
            "input of the run or local-only material, and the run marker cannot vouch for that.")
    mounts = _mount_points()
    if mounts is not None:
        fold = _case_insensitive_fs(rp)
        top = _fold_key(rp) if fold else os.fspath(rp)
        for mp in sorted(mounts):
            key = _fold_key(mp) if fold else mp
            if key != top and _key_within(key, top):
                raise OutputRefused("%s holds %s, which is a mount point (a bind mount, say). %s Unmount it, or use "
                                    "another folder (nothing was written there)" % (rp, mp, tail))
    try:
        top_dev: Optional[int] = os.lstat(_exact_path(rp)).st_dev
    except (OSError, ValueError):
        top_dev = None
    stack: List[Tuple[Path, str, Optional[int]]] = [(rp, _exact_path(rp), top_dev)]
    while stack:
        d, dx, dev = stack.pop()
        try:
            with os.scandir(dx) as it:
                entries = sorted(it, key=lambda e: e.name)
        except (OSError, ValueError) as exc:
            raise OutputRefused("%s: the sub-folder %s cannot be read (%s), so the folder tree cannot be checked for "
                                "links and local-only material -- use another folder (nothing was written there)"
                                % (rp, d, type(exc).__name__))
        subs = []
        for entry in entries:
            name = entry.name
            p, px = d / name, os.path.join(dx, name)
            if _on_windows() and name.endswith((".", " ")):
                raise OutputRefused("%s holds %r in %s, a name that ends with a dot or a space: Windows programs given "
                                    "that name open another entry or none, so it cannot be checked -- rename or remove "
                                    "it, or use another folder (nothing was written there)" % (rp, name, d))
            try:
                st = os.lstat(px)
            except FileNotFoundError as exc:
                try:
                    still = name in os.listdir(dx)
                except (OSError, ValueError):
                    still = True
                if not still:
                    continue                     # gone meanwhile
                raise OutputRefused("%s: %s is listed but cannot be found by that name (%s), so it cannot be checked "
                                    "-- rename or remove it, or use another folder (nothing was written there)"
                                    % (rp, p, type(exc).__name__))
            except (OSError, ValueError) as exc:
                raise OutputRefused("%s: %s cannot be examined (%s) -- use another folder (nothing was written there)"
                                    % (rp, p, type(exc).__name__))
            listed = None
            if getattr(st, "st_file_attributes", 0) & _REPARSE_POINT and not getattr(st, "st_reparse_tag", 0):
                listed = _listed_stat(entry)     # Windows: lstat traversed it; the listing has its own tag
            kind = _link_kind(px, st, listed)
            if kind is not None:
                to = ""
                if stat.S_ISLNK(st.st_mode):
                    try:
                        to = " (to %s)" % os.readlink(px)
                    except (OSError, ValueError):
                        pass
                if kind.startswith("a file with"):   # (a file of this output that a cp -al backup shares, say)
                    fix = ("Remove it, or, where what it holds may be published (a file of this output that a hard-link "
                           "backup such as cp -al shares, say), replace it with a copy of itself (copy it, then move "
                           "the copy over it); or use another folder")
                else:
                    fix = "Remove it (copy in what it leads to only if that may be published), or use another folder"
                raise OutputRefused("%s holds %s, which is %s%s. %s %s (nothing was written there)"
                                    % (rp, p, kind, to, tail, fix))
            ident = (st.st_dev, st.st_ino)
            if st.st_ino and ident in input_ids:
                raise OutputRefused(
                    "%s holds %s, which is %s, an input of this run, by another path (a bind mount, say). An open "
                    "output folder never holds the run's inputs (they may be local-only). Remove it, or use another "
                    "folder (nothing was written there)" % (rp, p, input_ids[ident]))
            if stat.S_ISDIR(st.st_mode):
                if mounts is None and dev is not None and st.st_dev != dev:
                    raise OutputRefused("%s holds %s, which is a mount point (another device than the folder it lies "
                                        "in). %s Unmount it, or use another folder (nothing was written there)"
                                        % (rp, p, tail))
                subs.append((p, px, st.st_dev))
        stack.extend(reversed(subs))


def _own_markers(top_export: bool) -> List[str]:
    """The markers of a folder itself, relative to it ('/' separators): ``LOCAL-ONLY-OUTPUT.txt``, the run marker,
    the export marker of its own ``versions/records`` and (``top_export``) a versions export marker at its top."""
    rels = [LOCAL_MARKER, RUN_MARKER, VERSION_RECORDS_DIR + "/" + VERSIONS_EXPORT_MARKER]
    return rels + [VERSIONS_EXPORT_MARKER] if top_export else rels


def _refuse_own_markers(rp: Path, mode: str, rels: Sequence[str], strict: bool = False) -> None:
    """``OutputRefused`` when a marker of the folder ``rp`` itself (``rels``: ``_own_markers``) states the other
    mode than ``mode``, or an unknown one: ``LOCAL-ONLY-OUTPUT.txt`` (any entry of that name) says local-only; a run
    or export marker that is not a regular file (a folder, a symbolic link, a FIFO: ``_not_a_regular_file``), that
    cannot be read or that names no valid mode leaves the folder's mode unknown.  A marker of the same mode is fine
    (a rerun; a cache folder of the same mode), except, with ``strict``, an export marker at the top: that folder
    is another writer's versions export, not a run's output folder.  The export marker of the folder's own
    ``versions/records`` must be a regular file; its mode is read only when the folder has no run marker (with one,
    the run marker states the folder's mode, and ``registry.check_export_target`` checks the records' own marker
    when records are written).  Nothing is opened but regular files (a FIFO never hangs).  The entries are looked
    up by the volume's own rules (a case variant counts where case is ignored)."""
    for rel in rels:
        p = rp.joinpath(*rel.split("/"))
        if not os.path.lexists(p):
            continue
        if p.name == LOCAL_MARKER:
            found: Optional[str] = MODE_LOCAL
        else:
            why = _not_a_regular_file(p)
            if why is not None:
                raise OutputRefused(
                    "%s: its marker %s is %s, not a file: the folder's mode is unknown (and the marker would be "
                    "written %s), and open and local-only output never share a folder tree -- use another folder, "
                    "or move that entry away (nothing was written there)"
                    % (rp, rel, why, "through the link" if why.startswith("a symbolic link") else "over it"))
            if "/" in rel and os.path.lexists(rp / RUN_MARKER):
                continue                         # the run's own records: the registry reads their marker
            found = _marker_mode(p)
        if found is None:
            continue
        real = Path(os.path.realpath(p.parent))
        via = "" if real == rp or rp in real.parents else ", through a symbolic link, to %s" % real
        if found == "":
            raise OutputRefused(
                "%s: its marker %s%s cannot be read or names no valid mode: the folder's mode is unknown, and open "
                "and local-only output never share a folder tree -- use another folder, or repair or remove that "
                "marker (nothing was written there)" % (rp, rel, via))
        if found != mode:
            raise OutputRefused(
                "%s holds %s output (%s%s); open and local-only output never share a folder tree -- use another "
                "folder for the %s output (nothing was written there)"
                % (rp, _mode_words(found), rel, via, _mode_words(mode)))
        if strict and rel == VERSIONS_EXPORT_MARKER:
            raise OutputRefused(
                "%s is a versions export folder (%s at its top), not a run's output folder: a run keeps its version "
                "records in %s, and its run marker cannot list or vouch for that export's files -- use another "
                "folder (nothing was written there)" % (rp, rel, VERSION_RECORDS_DIR))


def _spelled_absolute(out: Union[str, Path]) -> Path:
    """``out`` made absolute WITHOUT resolving it (``~`` expanded, the current folder prepended): its spelling,
    symbolic links and '..' kept as typed."""
    p = Path(out).expanduser()
    return p if p.is_absolute() else Path.cwd() / p


#: At most this many symbolic links are expanded while the folders a spelling passes through are collected (the
#: operating systems give up at 40 too): a link cycle in a link's target text ends there.
_MAX_LINKS = 40


def _passed_through(spelled: Path, budget: Optional[List[int]] = None) -> List[Path]:
    """The folders the spelling ``spelled`` (absolute, as typed) descends through, as real paths, nearest the root
    first: for each name, the folder it is looked up in (the prefix before it, resolved as the operating system
    does: a link first, then a '..' after it), and -- where the name is a symbolic link -- the folders the link's
    target text passes through in turn (``A/l`` with ``l -> /m/n`` and ``/m/n -> /p`` passes through ``A`` and
    the folders above it, ``/m`` and ``/``).

    A '..' undoes the descent into the name before it: ``a/../b`` is ``b`` beside ``a``, and ``a`` (where the
    '..' is looked up) is not a folder ``b`` lies in.  A '..' after a symbolic link undoes nothing: ``X/l/../b``
    keeps ``X`` and the folders the link's target passes through (conservative: a copy of ``X`` that follows
    links reaches the link's target).  At most ``_MAX_LINKS`` links are expanded."""
    if budget is None:
        budget = [_MAX_LINKS]
    #: one group per name descended into: (the name is a symbolic link, the folders that descent passed through)
    groups: List[Tuple[bool, List[Path]]] = []
    cur = Path(spelled.anchor)
    for part in spelled.parts[1:]:
        if part == "..":
            if groups and not groups[-1][0]:     # undo a plain descent; a link's stays
                groups.pop()
            cur = cur / part
            continue
        try:
            group = [cur.resolve()]              # the folder this name is looked up in
        except (OSError, RuntimeError, ValueError):
            group = []
        cur = cur / part
        is_link = os.path.islink(cur)
        if is_link and budget[0] > 0:
            budget[0] -= 1
            try:
                target = Path(os.readlink(cur))
                base = Path(os.path.realpath(cur.parent))
                group.extend(_passed_through(target if target.is_absolute() else base / target, budget))
            except (OSError, RuntimeError, ValueError):
                pass
        groups.append((is_link, group))
    return [f for _link, group in groups for f in group]


def _folders_above(out: Union[str, Path], rp: Path) -> List[Path]:
    """Every folder ``out`` (resolved: ``rp``) lies in on disk, nearest first: the parents of ``rp``, and -- when
    ``out`` is spelt through a symbolic link -- each folder its spelling passes through (``A`` for ``A/link/sub``
    with ``link`` leading elsewhere: a copy of ``A`` that follows links holds ``sub``; ``_passed_through``: link
    chains followed, and a '..' after a plain name undoing that name, so ``A/../B`` lies in ``B``'s parents only)
    with the parents of each.  Never ``rp`` or a folder below it."""
    found: Dict[Path, None] = dict.fromkeys(rp.parents)
    for f in _passed_through(_spelled_absolute(out)):
        for a in (f, *f.parents):
            if a not in found and a != rp and rp not in a.parents:
                found[a] = None
    return list(found)


def _jumps(p: Union[str, Path]) -> bool:
    """True when the folder ``p`` leads elsewhere by itself: a symbolic link, or a Windows junction
    (``os.path.isjunction``, Python 3.12+; before that every folder on Windows is treated as one)."""
    if os.path.islink(p):
        return True
    isjunction = getattr(os.path, "isjunction", None)
    return bool(isjunction(p)) if isjunction is not None else os.name == "nt"


def _folder_key(p: Union[str, Path]) -> Tuple[Any, ...]:
    """What identifies a folder in ``check_mode_isolation``: its (st_dev, st_ino), or -- where the file system
    gives no file numbers, or it does not exist -- ``("path", <its real path, os.path.normcase'd>)``."""
    i = _PathProbe._identity(Path(p))
    return i if i is not None else ("path", os.path.normcase(os.path.realpath(p)))


def check_mode_isolation(out: Union[str, Path], open_only: bool = True, *, strict: bool = False,
                         local_material: Optional[bool] = None, inputs: Iterable[Any] = (),
                         _removable: Iterable[str] = ()) -> Path:
    """Open and local-only output never share a folder tree.  Returns the resolved folder, or raises
    ``OutputRefused`` (nothing is written).

    An *output folder* is one holding a run marker (``RUN_MARKER``), a versions export marker
    (``VERSIONS_EXPORT_MARKER``, also under its ``versions/records/``) or ``LOCAL-ONLY-OUTPUT.txt``; its mode is
    the marker's.  An entry of a marker's name that is not a regular file (a folder, a link to one) counts the
    same above and below ``out``: ``LOCAL-ONLY-OUTPUT.txt`` says local-only, a run or export marker that is not
    a file has an unknown mode (refused).  Marker names are looked up by the volume's own rules, above and below
    ``out`` alike: a case variant (``local-only-output.txt``) counts where the file system ignores case.  Checked:

    * ``out``'s own markers (``_refuse_own_markers``): its run marker, ``LOCAL-ONLY-OUTPUT.txt`` and the export
      marker of its own ``versions/records`` -- refused when one states the other mode or an unknown one (also
      when it is not a regular file: a folder, a link, a FIFO); the same mode is fine (a rerun); the records'
      marker must be a file, and its mode is read only when ``out`` has no run marker.  A versions
      export marker at ``out``'s top is checked only with ``strict`` (then any such marker is refused: that folder
      is another writer's export); without ``strict`` it is the caller's to read (``registry.check_export_target``
      reads its own export marker; ``check_output_dir`` reads it for ``--out`` and ``--cache-dir``);

    * every folder above ``out`` up to the file-system root: refused when one is an output folder of the
      other mode, or its marker cannot be read (its mode is unknown).  Pass ``out`` as spelt (not resolved):
      when the spelling goes through a symbolic link (``A/link/sub``), the folders it passes through (``A``)
      count as well as the real parents (``_folders_above``); a '..' after a plain name undoes that name
      (``A/../B``: ``A`` does not count), after a link it does not (``X/link/../B`` still counts ``X``);
    * every folder below ``out``, symbolic links to folders followed (each folder once, so a link loop ends):
      refused likewise (an open run into a folder that holds local-only output anywhere below it, or reaches
      it through a link, and the reverse);
    * for a folder (or file) below ``out`` that is reached through a symbolic link, every folder its real path
      lies in, and every folder the link's target passes through, up to the file-system root: a link to a
      SUB-folder or a file of an output folder of the other mode (``O/priv -> L/02_Judgement``) puts that
      output into a copy of ``out`` that follows links, just as a link to ``L`` itself does.  Dangling links
      lead nowhere and are left alone.

    ``strict=True`` (``ReportWriter.begin``): output folders do not nest at all -- also refused when a folder
    above or below (or one a link below leads into) is an output folder of the same mode (its run marker cannot
    list or vouch for the other run's files).  ``out``'s own ``versions/records`` export -- the real folder
    ``<out>/versions/records`` (the same folder by identity, or case-folded where the volume ignores case), not
    one a link of that name leads to -- is part of ``out``, not a nested folder: its marker is checked with
    ``out``'s own (above), and its mode by ``registry.check_export_target`` when records are written.

    ``local_material`` (default: ``strict and open_only``, i.e. an open run's ``--out``; ``versions.registry`` asks
    for it with ``strict=False`` for an open export; ignored unless ``open_only``): open output never shares a folder
    tree with local-only material that carries no output-folder marker either --

    * in every folder looked at (above ``out``, ``out`` itself and below it): a local run's caches (``_cache_mode``: a
      cache marker listing a local run -- ``versions fetch`` marks its folder so --, a ``lemmatizer-local.json.gz`` or
      what a local run that did not finish left of one, a bridge cache built from a local-only stream; a cache marker
      or bridge cache that cannot be read is refused as of unknown mode), and any ``.json`` / ``.json.gz`` file that
      says it is local-only (``_json_mode``: version records or a versions index copied without their marker, a cache
      of another name whose fingerprint names a local-only reader or pack stream) -- in the folders above ``out``, the
      files directly in them; at and below ``out``, every such file that is not a product of this writer, and there a
      file that cannot be read is refused as well;
    * a download of ``versions fetch``, whatever this run reads or accepts: in a folder above ``out`` (or one a link
      leads into) by its bytes only (``_fetch_above``: a file directly in it, or in the fetch's own layouts below it,
      whose size and digest equal a pinned download, a Saints English file under its own name also with other line
      ends, a byte-order mark, a ^Z mark or another encoding); at and below ``out`` also by its name and place
      (``_fetch_layout``: a module ZIP name, ``english/<slug>/<file>``, a pinned ``.part``, a module's text file in a
      folder named like the module), and every file that is not a product of this writer (``manifest.json`` too,
      unless it is an open run's manifest: ``_open_manifest``; a temporary file a killed run left is not a product)
      by its bytes (also with other line ends, a byte-order mark, a ^Z mark or another encoding), as an archive
      holding a module the fetch knows or a download (``_archive_download``, whatever its name: ZIP, tar, gzip,
      bzip2, xz, LZMA, nested), and every folder ``mods.d`` holding the ``.conf`` of such a module (an unpacked
      module); there a file that cannot be opened, an archive (or a file that starts like one: a ZIP cut before its
      central directory) that cannot be read in full, and an archive of a format this check cannot read (7-Zip,
      RAR, zstd ...) are refused as well, the reason named (an operating-system artefact that cannot be opened, or
      read as JSON, is not);
    * below ``out``, walked WITHOUT following anything (``_refuse_links_below``, before the walk below): any symbolic
      link, Windows junction, mount point or other reparse point that leads elsewhere (a cloud-file placeholder, a
      WOF-compressed or a deduplicated file is a plain file), and any file with several hard links, whatever it leads
      to (the writer never makes one); any entry that is an input of the run (``inputs``, as given: compared by
      (st_dev, st_ino), so a bind mount counts; a folder holding only caches excepted).

    ``strict=False`` is for writers that live inside a run folder by design (``versions.registry.write_records``
    into ``<out>/versions/records``) and for ``--cache-dir``.

    ``_removable`` (``ReportWriter.begin`` only): paths below ``out`` ('/' separators) of the writer's temporary
    files that its run marker shows to be its own, which the run removes: one that is a gzip stream cut short holding
    only the start of a JSON text (a ``.json.gz`` cut by a kill, ``_cut_json_gzip``) is not refused for that; any
    other that cannot be read in full, or is, or holds, a download, still is.

    Not seen: a link elsewhere that leads INTO ``out`` from an output folder whose spelling ``out`` does not
    use (``B/link -> out`` while ``out`` is given as itself) -- the next run into ``B`` refuses ``B``."""
    rp = Path(out).expanduser().resolve()
    spelled = _spelled_absolute(out)
    removable = frozenset(_removable)
    mode = MODE_OPEN if open_only else MODE_LOCAL
    what = "%s output" % _mode_words(mode)
    names = (RUN_MARKER, VERSIONS_EXPORT_MARKER, LOCAL_MARKER)

    def verdict(where: str, fix: str, marker: Path, found: Optional[str]) -> None:
        if found is None:
            return
        if found == "":
            raise OutputRefused(
                "%s, whose marker %s cannot be read: that folder's mode is unknown, and open and local-only output "
                "never share a folder tree -- %s, or repair or remove that marker (nothing was written there)"
                % (where, marker, fix))
        if found != mode:
            raise OutputRefused(
                "%s, which holds %s output (%s); open and local-only output never share a folder tree -- %s for "
                "the %s (nothing was written there)" % (where, _mode_words(found), marker.name, fix, what))
        if strict:
            raise OutputRefused(
                "%s, another trilingual output folder (%s); output folders do not nest (one folder's run marker "
                "cannot list or vouch for the other's files) -- %s (nothing was written there)"
                % (where, marker.name, fix))

    #: an open run's --out: a folder holding a local run's caches, downloads of `versions fetch`, or local-only JSON
    #: without a marker (copied version records), counts as local-only output too (``_cache_mode``,
    #: ``_fetch_layout`` / ``_fetch_above`` / ``_pinned_download`` / ``_archive_download``, ``_json_mode``); below it, no
    #: link, junction, mount point or hard link (``_refuse_links_below``)
    unmarked = open_only and (strict if local_material is None else bool(local_material))

    def cache_verdict(where: str, fix: str, folder: Path, listing: Optional[Iterable[str]] = None) -> None:
        found = _cache_mode(folder, listing)
        if found is None:
            return
        kind, name = found
        p = folder / name
        unfinished = _CACHE_TEMP.fullmatch(name) is not None
        if kind == MODE_LOCAL:
            what_ = "a local run's cache" + (" (left by a run that did not finish)" if unfinished else "")
        else:
            what_ = "a cache whose mode cannot be read" + (" (left by a run that did not finish)" if unfinished
                                                           else "")
        if unfinished:
            hint = "; or delete %s (a temporary file)" % p
        elif name == BRIDGE_CACHE_NAME and kind == "":   # written before the licence gate, or damaged
            hint = ("; or delete %s: the next run that uses that cache folder rebuilds it with its pack rights "
                    "recorded" % p)
        else:
            hint = ""
        raise OutputRefused(
            "%s, which holds %s (%s): it holds or may hold local-only material, or material derived from it, and open "
            "output never shares a folder tree with local-only files -- %s for the open output%s (nothing was "
            "written there)" % (where, what_, p, fix, hint))

    def fetch_verdict(where: str, fix: str, folder: Path, listing: Optional[Iterable[str]] = None,
                      parent_name: Optional[str] = None) -> None:
        """At or below ``out``: a download of ``versions fetch`` by its name and place."""
        found = _fetch_layout(folder, listing if listing is not None else _listdir(folder), parent_name)
        if found is not None:
            raise OutputRefused(_fetch_message(where, fix, folder / found))

    def fetch_above_verdict(where: str, fix: str, folder: Path, listing: Optional[Iterable[str]] = None) -> None:
        """Above ``out`` (or a folder a link leads into): a download of ``versions fetch`` by its bytes only."""
        found = _fetch_above(folder, listing)
        if found is not None:
            rel, pinned = found
            f = folder.joinpath(*rel.split("/"))
            raise OutputRefused(_fetch_message(where, _above_fix(folder, f), f, pinned=pinned, above=True))

    def file_verdict(where: str, fix: str, f: Path, size: int, removable: bool = False) -> None:
        """At or below ``out``: a file (not a product of this writer) that is a download of ``versions fetch`` by its
        bytes (a Saints English file also re-encoded, with other line ends, a byte-order mark or a ^Z mark), or an
        archive holding one (``_archive_download``, whatever its name).  Refused as well (fail closed): a file that
        cannot be opened (an operating-system artefact name aside while the file is smaller than
        ``_ARTEFACT_UNOPENABLE_LIMIT``: a small ``desktop.ini``; a ``Thumbs.db`` that Explorer holds open is larger,
        and refused), and an archive -- or a file that starts like one -- whose contents cannot be read in full,
        unless it is ``removable`` -- a temporary file of this writer that the run marker shows to be its own, which the
        run removes (``ReportWriter.begin``) -- and a gzip stream cut short that holds only the start of a JSON text
        (``_cut_json_gzip``: a run killed while it wrote a ``.json.gz`` product); anything else such a file holds is
        refused as anywhere else."""
        pinned = _pinned_download(f, size)
        if pinned == "":
            raise OutputRefused(
                "%s, which holds %s: that file has the size of a download of `versions fetch` but cannot be read, so "
                "whether it is one is unknown, and open output never shares a folder tree with such a download -- %s "
                "for the open output, or make that file readable (nothing was written there)" % (where, f, fix))
        if pinned:
            raise OutputRefused(_fetch_message(where, fix, f, pinned=pinned))
        try:
            found = _archive_download(f)
        except _Unopenable as exc:
            cap = _ARTEFACT_UNOPENABLE_LIMIT
            if is_os_artefact(f.name) and size < cap:
                return                           # (smaller than any archive of a download measured)
            raise OutputRefused(
                "%s, which holds %s: that file cannot be read (%s), so whether it is or holds a download of `versions "
                "fetch` is unknown%s, and open output never shares a folder tree with such a download -- %s for the "
                "open output, or make that file readable (nothing was written there)"
                % (where, f, exc, " (an operating-system file of that name is passed over only below %d bytes)" % cap
                   if is_os_artefact(f.name) else "", fix))
        except _Unknown as exc:
            if removable and _cut_json_gzip(f):
                return                           # (this writer's own cut temporary file: removed by this run)
            hint = ("; or delete it, a temporary file a run that did not finish left"
                    if _CACHE_TEMP.fullmatch(f.name) or _WRITER_TEMP.fullmatch(f.name) else "")
            raise OutputRefused(
                "%s, which holds %s: an archive (or a file that starts like one) whose contents cannot be read in "
                "full: %s; so whether it holds a download of `versions fetch` is unknown, and open output never "
                "shares a folder tree with such a download -- %s for the open output%s (nothing was written there)"
                % (where, f, exc, fix, hint))
        if found is None:
            return
        member, module = found
        raise OutputRefused(_fetch_message(where, fix, f, module, member=member))

    def json_verdict(where: str, fix: str, f: Path, unreadable: bool = True) -> None:
        found = _json_mode(f)
        if found == MODE_LOCAL:
            raise OutputRefused(
                "%s, which holds %s: that file says it holds local-only material (version records copied out of a "
                "local-only export without its marker, say, or a local run's cache), and open output never shares a "
                "folder tree with it -- %s for the open output (nothing was written there)"
                % (where, f, fix))
        if found == "" and unreadable:
            temp = _CACHE_TEMP.fullmatch(f.name) is not None
            raise OutputRefused(
                "%s, which holds %s: that file cannot be read%s, so whether it holds local-only material is unknown, "
                "and open output never shares a folder tree with local-only files -- %s for the open output, or "
                "%s (nothing was written there)"
                % (where, f, " (or decompressed: cut short?)" if temp else "", fix,
                   "delete it, a temporary file a run that did not finish left" if temp else
                   "make that file readable"))

    def inside_out(a: Path) -> bool:
        return a == rp or rp in a.parents

    def check_container(a: Path, where: str, fix: str, skip_records: Set[Tuple[Any, ...]]) -> None:
        """``a``'s markers, and those of its ``versions/records`` (an output folder known by its records alone);
        for an open run's ``--out`` also its caches and a versions index of local-only records."""
        for name in names:
            verdict(where, fix, a / name, _marker_mode(a / name))
        rec = a / VERSION_RECORDS_DIR
        if not inside_out(rec) and _folder_key(rec) not in skip_records:
            verdict(where, fix, rec / VERSIONS_EXPORT_MARKER, _marker_mode(rec / VERSIONS_EXPORT_MARKER))
        if unmarked:
            listing = _listdir(a)
            cache_verdict(where, fix, a, listing)
            fetch_above_verdict(where, fix, a, listing)
            # the JSON files directly in it (a versions index or records copied without their marker); one that
            # cannot be read is passed over here: a shared folder above (/tmp) holds other users' files
            for f in _json_files(a):
                json_verdict(where, fix, f, unreadable=False)

    above = _folders_above(out, rp)
    #: folders whose markers have been looked at (or are ``out`` / part of it): each is checked once
    checked: Set[Tuple[Any, ...]] = {_folder_key(a) for a in above}
    #: the spelling of ``out`` goes through a symbolic link or junction (said in the message only then)
    linked = any(a not in rp.parents for a in above) and any(
        _jumps(Path(spelled.anchor).joinpath(*spelled.parts[1:i])) for i in range(2, len(spelled.parts) + 1))
    for a in above:
        where = "%s lies inside %s" % (rp, a)
        if linked and a not in rp.parents:     # a folder the spelling passes through by a link, not a parent
            where += " (through a symbolic link in %s)" % spelled
        check_container(a, where, "use a folder outside %s" % a, checked)
    if not rp.is_dir():
        return rp
    _refuse_own_markers(rp, mode, _own_markers(top_export=strict), strict=strict)
    if unmarked:
        cache_verdict(str(rp), "use another folder", rp)
        fetch_verdict(str(rp), "use another folder", rp)     # its own entries; its files by their bytes below
        # nothing below leads elsewhere, nor is an input of the run: the walk below then follows no link
        _refuse_links_below(rp, _input_identities(inputs))
    checked.add(_folder_key(rp))

    def unreadable(exc: OSError) -> None:
        raise OutputRefused("%s: the sub-folder %s cannot be read (%s), so the folder tree cannot be checked for "
                            "output of the other mode -- use another folder (nothing was written there)"
                            % (rp, getattr(exc, "filename", None) or "?", type(exc).__name__))

    def linked_containers(d: Path, real: Path) -> None:
        """``d`` (a folder or file below ``out``) leads to ``real`` outside it: the folders ``real`` lies in, and
        those the link's target passes through, are output folders of ``out``'s tree too, as far as a copy that
        follows links goes.  Each once; stops at a folder already checked (its own parents were checked with
        it)."""
        fix = "remove the link, or use another folder"
        if os.path.islink(d):
            candidates = _folders_above(d, real)     # its real parents, and the folders its target text names
            stop_at_checked = False
        else:                                        # a junction, or a folder inside a linked one
            candidates = list(real.parents)
            stop_at_checked = True
        for a in candidates:
            if inside_out(a):
                continue
            k = _folder_key(a)
            if k in checked:
                if stop_at_checked:
                    break
                continue
            checked.add(k)
            how = "that lies inside" if a in real.parents else "the link's target passes through"
            check_container(a, "%s reaches %s through a symbolic link (%s), and %s %s" % (rp, real, d, how, a),
                            fix, checked)

    seen: Set[Tuple[Any, ...]] = {_folder_key(rp)}
    key_of: Dict[str, Tuple[Any, ...]] = {}
    #: dirpath -> (its real path, reached by a jump: a symbolic link or junction of its own)
    real_of: Dict[str, Tuple[Path, bool]] = {str(rp): (rp, False)}
    # out's own version records: the folder that really lies at <out>/versions/records (or that a link there
    # leads to INSIDE out), never one elsewhere that a link of that name leads to
    own_records: Optional[Path] = Path(os.path.realpath(rp / VERSION_RECORDS_DIR))
    if not inside_out(own_records):
        own_records = None
    own_key = _folder_key(own_records) if own_records is not None and own_records.is_dir() else None
    # a volume that ignores case but keeps the typed case in real paths (macOS, ciopfs): 'Versions/records' as
    # listed is the 'versions/records' looked up (a FUSE volume may give each spelling its own file number)
    own_fold = _fold_key(own_records) if own_records is not None and _case_insensitive_fs(rp) else None
    for dirpath, dirs, files in os.walk(rp, onerror=unreadable, followlinks=True):
        listed = dirs + files                    # (the entries as listed, before the sub-folders are pruned)
        keep = []
        for name in dirs:                        # each folder once: a link loop (or a link back up) ends here
            sub = os.path.join(dirpath, name)
            key = key_of[sub] = _folder_key(sub)
            if key in seen:
                continue
            seen.add(key)
            keep.append(name)
            if _jumps(sub):
                real_of[sub] = (Path(os.path.realpath(sub)), True)
            else:                                # a plain folder: its real path follows from its parent's
                real_of[sub] = (real_of[dirpath][0] / name, False)
        dirs[:] = keep
        d = Path(dirpath)
        real, jumped = real_of.pop(dirpath)
        key = key_of.pop(dirpath, None)
        if d != rp:                              # (out's own markers are the caller's to read)
            if jumped and not inside_out(real):  # a plain folder's own parents were checked with its parent
                linked_containers(d, real)
            key = key or _folder_key(d)
            checked.add(key)
            here = "%s holds %s below it" % (rp, d)
            if not inside_out(real):
                here += " (through a symbolic link, to %s)" % real
            fix = "use another folder, or move %s out first" % d
            mine = own_records is not None and inside_out(real) and (
                real == own_records or (own_key is not None and key == own_key)
                or (own_fold is not None and _fold_key(real) == own_fold))
            for name in names:                   # looked up, not matched against the listing: a case variant
                if not (mine and name == VERSIONS_EXPORT_MARKER):   # counts where the volume ignores case, a
                    verdict(here, fix, d / name, _marker_mode(d / name))   # folder of a marker's name too
            if unmarked:
                cache_verdict(here, fix, d, files)
                fetch_verdict(here, fix, d, listed)
                if d.name.casefold() == "mods.d":    # an unpacked CrossWire module the fetch knows
                    confs = {n.casefold() for n in files}
                    module = next((m for m in _fetch_tables()["modules"] if m + ".conf" in confs), None)
                    if module is not None:
                        raise OutputRefused(_fetch_message(here, fix, d, module, unpacked=True))
        for name in files:                       # a link to a FILE of another output folder joins it just as well
            f = os.path.join(dirpath, name)
            if os.path.islink(f) and os.path.exists(f):
                freal = Path(os.path.realpath(f))
                if not inside_out(freal):
                    linked_containers(Path(f), freal)
            # an open run: a file that is not a product of this writer (products are vouched for by the run marker;
            # manifest.json, listed without a digest, only when it is an open run's manifest)
            if not unmarked:
                continue
            rel = Path(f).relative_to(rp).as_posix()
            if is_product_rel(rel) and (rel != MANIFEST_NAME or _open_manifest(Path(f))):
                continue
            where_f, fix_f = str(rp) if d == rp else here, "use another folder, or move %s out first" % f
            temp = _CACHE_TEMP.fullmatch(name)    # (a temporary file a run left: checked like the file it was for)
            if (temp.group(1) if temp else name).casefold().endswith((".json", ".json.gz")):
                # an operating-system artefact (an AppleDouble '._' companion of a product) that cannot be read as
                # JSON holds no JSON; one that says it is local-only is still refused, and its bytes are checked below
                json_verdict(where_f, fix_f, Path(f), unreadable=not is_os_artefact(name))
            elif _WRITER_TEMP.fullmatch(name):    # (the writer's: what it says counts; its bytes are checked below)
                json_verdict(where_f, fix_f, Path(f), unreadable=False)
            try:
                fst = os.stat(f)
            except (OSError, ValueError):
                continue                         # (gone meanwhile; nothing below an open --out is a link)
            if stat.S_ISREG(fst.st_mode):
                file_verdict(where_f, fix_f, Path(f), fst.st_size,
                             removable=rel in removable and _WRITER_TEMP.fullmatch(name) is not None)
    return rp


# ---------------------------------------------------------------------------------------------------
# Deterministic serialisation
# ---------------------------------------------------------------------------------------------------

def dumps_json(obj: Any, compact: bool = False) -> bytes:
    if compact:
        text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    else:
        text = json.dumps(obj, ensure_ascii=False, indent=1)
    return (text + "\n").encode("utf-8")


def gzip_bytes(data: bytes) -> bytes:
    """gzip with no file name and ``mtime=0``: the same input gives the same bytes."""
    buf = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buf, mtime=0, compresslevel=9) as fh:
        fh.write(data)
    return buf.getvalue()


_VOLATILE_KEYS = frozenset({"seconds", "seconds_for_whole_run"})


def strip_volatile(obj: Any) -> Any:
    """A copy without timing fields (``seconds``, ``seconds_for_whole_run``) and without a then-empty
    ``index`` block (quotation records)."""
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in _VOLATILE_KEYS:
                continue
            v2 = strip_volatile(v)
            if k == "index" and isinstance(v2, dict) and not v2:
                continue
            out[k] = v2
        return out
    if isinstance(obj, list):
        return [strip_volatile(x) for x in obj]
    return obj


# ---------------------------------------------------------------------------------------------------
# The run marker (output-folder safety)
# ---------------------------------------------------------------------------------------------------

RUN_MARKER = ".trilingual-output.json"
RUN_MARKER_SCHEMA = "saints-trilingual-output/v1"
MODE_OPEN = DISTRIBUTION_OPEN
MODE_LOCAL = DISTRIBUTION_LOCAL
#: Scope of the files every run rewrites (summary, manifest, local-only marker): never stale.
SCOPE_RUN = "run"
#: Top-level folders whose files are products of this writer.
PRODUCT_DIRS = ("summary", "quotations", "english", "versions", "bridge", "witnesses")
VERSION_RECORDS_DIR = "versions/records"


#: Files the operating system or a file manager puts into any folder it shows (Finder, Explorer, Dolphin):
#: never products, so they never lock an output folder.  Compared case-insensitively; AppleDouble companions
#: (``._<name>``, written by macOS on non-Apple volumes) are recognised by their prefix.
OS_ARTEFACT_NAMES = frozenset({".ds_store", "thumbs.db", "ehthumbs.db", "ehthumbs_vista.db", "desktop.ini",
                               ".directory", "icon\r"})


def is_os_artefact(rel: str) -> bool:
    """True for a file the operating system or a file manager writes by itself (``OS_ARTEFACT_NAMES``,
    ``._*``): ignored by the product checks, never listed in a run marker, never removed."""
    name = rel.replace("\\", "/").rsplit("/", 1)[-1]
    return name.casefold() in OS_ARTEFACT_NAMES or name.startswith("._")


def is_product_rel(rel: str) -> bool:
    """True for a path (relative to an output folder, '/' separators) that this writer produces (never an
    operating-system artefact such as ``.DS_Store``, ``is_os_artefact``, nor one of the writer's temporary files,
    ``.~<8 hex digits>.tmp``, that a killed run left, ``_write_file``)."""
    rel = rel.replace("\\", "/")
    if is_os_artefact(rel) or _WRITER_TEMP.fullmatch(rel.rsplit("/", 1)[-1]) is not None:
        return False
    if rel in (SUMMARY_NAME, MANIFEST_NAME, LOCAL_MARKER, RUN_MARKER):
        return True
    if rel.split("/", 1)[0] in PRODUCT_DIRS:
        return True
    name = rel.rsplit("/", 1)[-1]
    return name.endswith(("_Trilingual.md", "_Trilingual.json.gz"))


def product_files(out: Union[str, Path]) -> List[str]:
    """Product files present in ``out`` (relative, '/' separators, sorted), the run marker excluded."""
    root = Path(out)
    if not root.is_dir():
        return []
    found = []
    for dirpath, _dirs, files in os.walk(root):
        for f in files:
            rel = (Path(dirpath) / f).relative_to(root).as_posix()
            if rel != RUN_MARKER and is_product_rel(rel):
                found.append(rel)
    return sorted(found)


def unsafe_marker_path(rel: str) -> Optional[str]:
    """Why ``rel`` cannot be a file of a run marker (None when it can): every listed file is a normalised path
    relative to the output folder, '/' separators -- never empty, absolute (POSIX root, drive, UNC share), with a
    backslash, NUL, '.', '..' or an empty component.  The same names ``versions.registry.stale_product_files``
    treats as unsafe."""
    if rel == "":
        return "an empty path"
    if "\\" in rel or "\x00" in rel:
        return "a backslash or NUL in the path"
    win = PureWindowsPath(rel)
    if PurePosixPath(rel).is_absolute() or win.drive or win.anchor:
        return "an absolute path"
    if any(part in ("", ".", "..") for part in rel.split("/")):
        return "a '.', '..' or empty path component"
    if PurePosixPath(rel).as_posix() != rel:
        return "a path that is not in normal form"
    return None


def _not_a_regular_file(p: Path) -> Optional[str]:
    """None when ``p`` does not exist or is a regular file (not a symbolic link); else what it is: a run never
    writes into, over or through such an entry (``ReportWriter.begin`` refuses the folder first)."""
    try:
        st = os.lstat(p)
    except (FileNotFoundError, NotADirectoryError):
        return None
    except (OSError, ValueError) as exc:
        return "an entry that cannot be examined (%s)" % type(exc).__name__
    if stat.S_ISREG(st.st_mode):
        return None
    if stat.S_ISLNK(st.st_mode):
        return "a symbolic link (to %s)" % os.path.realpath(p)
    if stat.S_ISDIR(st.st_mode):
        return "a folder"
    return "a special file (FIFO, device or socket)"


def read_run_marker(out: Union[str, Path]) -> Optional[Dict[str, Any]]:
    """The run marker of ``out`` (``RUN_MARKER``) or None; ``OutputRefused`` when one exists but is not a regular
    file (a folder, a symbolic link, a FIFO: the run would crash writing it, or write through the link) or cannot
    be read (the folder's mode is then unknown in both cases), or lists a file outside the folder
    (``unsafe_marker_path``: a marker that was edited, damaged or prepared elsewhere is never acted on -- nothing
    is hashed or removed)."""
    p = Path(out) / RUN_MARKER
    why = _not_a_regular_file(p)
    if why is not None:
        raise OutputRefused("the run marker %s is %s, not a file: the folder's mode is unknown (and the marker would "
                            "be written %s) -- use a fresh --out (nothing was written)"
                            % (p, why, "through the link" if why.startswith("a symbolic link") else "over it"))
    if not os.path.lexists(p):
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OutputRefused("the run marker %s is unreadable (%s); the folder's mode is unknown -- use a fresh "
                            "--out" % (p, type(exc).__name__))
    if (not isinstance(data, dict) or data.get("schema") != RUN_MARKER_SCHEMA
            or data.get("mode") not in (MODE_OPEN, MODE_LOCAL) or not isinstance(data.get("files"), list)):
        raise OutputRefused("the run marker %s is not valid (schema %s with a mode and a file list); use a fresh "
                            "--out" % (p, RUN_MARKER_SCHEMA))
    for e in data["files"]:
        if isinstance(e, dict) and isinstance(e.get("path"), str):
            why = unsafe_marker_path(e["path"])
            if why is not None:
                raise OutputRefused(
                    "the run marker %s lists a path outside the folder (%r: %s); it was not written by this tool "
                    "and cannot be trusted -- use a fresh --out (nothing was written or removed)"
                    % (p, e["path"][:200], why))
    return data


#: Text products (never gzip): a copy whose only difference is CR LF where LF was written is unchanged.
TEXT_PRODUCT_SUFFIXES = (".md", ".json", ".txt")


def digest_matches(path: Union[str, Path], sha: str) -> bool:
    """True when the file at ``path`` is the one a run marker recorded with sha256 ``sha``: the same bytes, or,
    for a text product (``TEXT_PRODUCT_SUFFIXES``; never ``.json.gz``), the same bytes apart from line ends that
    became CR LF (a Git checkout with ``core.autocrlf``, a Windows editor saving unchanged).

    The text rule cannot hide a change of content: it applies only when replacing every CR LF by LF leaves no CR
    at all and gives exactly the recorded bytes.  So the recorded bytes hold no CR, and the accepted file is
    exactly those bytes with some LF line ends spelt CR LF -- the same lines, the same JSON value (a CR before a
    line end is whitespace between tokens; the JSON writers escape line breaks inside strings), the same Markdown
    (CR LF and LF are one line end to every reader).  Any other difference, a lone CR or an extra CR included,
    still counts as changed."""
    p = Path(path)
    if sha256_file(p) == sha:
        return True
    name = p.name.lower()
    if name.endswith(".gz") or not name.endswith(TEXT_PRODUCT_SUFFIXES):
        return False
    data = p.read_bytes()
    if b"\r\n" not in data:
        return False
    norm = data.replace(b"\r\n", b"\n")
    return b"\r" not in norm and sha256_bytes(norm) == sha


def _local_only_hint(out: Path, rels: Sequence[str]) -> List[str]:
    """Product files of ``out`` that say they hold local-only material (the marker file, a Markdown banner,
    a JSON ``open_only: false`` / ``distribution: local_only``): for refusal messages."""
    import re
    flag = re.compile(r'"open_only"\s*:\s*false|"distribution"\s*:\s*"local_only"|"mode"\s*:\s*"local_only"')
    hits = []
    for rel in rels:
        p = out / rel
        try:
            if rel == LOCAL_MARKER:
                hits.append(rel)
            elif rel.endswith(".md"):
                with p.open("rb") as fh:
                    if b"LOCAL-ONLY OUTPUT" in fh.read(8192):
                        hits.append(rel)
            elif rel.endswith(".json.gz"):
                with gzip.open(p, "rb") as fh:
                    if flag.search(fh.read(1 << 16).decode("utf-8", "replace")):
                        hits.append(rel)
            elif rel.endswith(".json"):
                with p.open("rb") as fh:
                    if flag.search(fh.read(1 << 16).decode("utf-8", "replace")):
                        hits.append(rel)
        except (OSError, EOFError, ValueError):
            continue
    return hits


def _short_list(items: Sequence[str], n: int = 6) -> str:
    items = list(items)
    return ", ".join(items[:n]) + (" ... (+%d more)" % (len(items) - n) if len(items) > n else "")


def scope_matches(scope: Optional[str], claims: Iterable[str]) -> bool:
    """True when ``scope`` is claimed: equal to a claim, or below a claim ending in ``*``
    (``compare:psalms:*`` claims every chapter scope of Psalms)."""
    if not scope:
        return False
    for c in claims:
        if c == scope or (c.endswith("*") and scope.startswith(c[:-1])):
            return True
    return False


# ---------------------------------------------------------------------------------------------------
# The writer
# ---------------------------------------------------------------------------------------------------

#: the character after a labelled path that ends it (or the end of the text)
_LABEL_BOUNDARY = re.compile(r"[\\/\"'\s`)\]|<>,;:]")
#: a character of a path component after a labelled Windows root
_LABEL_SEG_CHAR = re.compile(r"[^\\\s\"'<>|`]")
#: one JSON string escape: ``\\uXXXX`` or ``\\`` + one of ``"\\/bfnrt``
_JSON_ESCAPE = re.compile(r"\\(?:u([0-9a-fA-F]{4})|([\"\\/bfnrt]))")
_JSON_SIMPLE_ESCAPES = {'"': '"', "\\": "\\", "/": "/", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t"}


def _is_absolute_spelling(s: str) -> bool:
    """True for an absolute path in this OS's or Windows spelling (drive, UNC, rooted)."""
    import ntpath
    return os.path.isabs(s) or ntpath.isabs(s)


def _trailing_separator(form: str, decoded: bool) -> int:
    """Length of the separator a labelled spelling ends with (``E:\\`` raw: 1; ``E:\\\\`` JSON: 2; '/': 1), else 0."""
    if form.endswith("/"):
        return 1
    n = len(form) - len(form.rstrip("\\"))
    if not n:
        return 0
    return 2 if decoded and n % 2 == 0 else (0 if decoded else 1)


def _label_token(text: str, i: int, json_text: bool) -> Optional[Tuple[str, int]]:
    """(character, end) of the token at ``i``, or None at the end of ``text``.  In JSON text an escape is
    one token holding the character it stands for (``\\n`` -> newline, ``\\\\`` -> backslash)."""
    if i >= len(text):
        return None
    if json_text and text[i] == "\\":
        m = _JSON_ESCAPE.match(text, i)
        if m:
            return (chr(int(m.group(1), 16)) if m.group(1) else _JSON_SIMPLE_ESCAPES[m.group(2)]), m.end()
    return text[i], i + 1


def _label_boundary(text: str, i: int, json_text: bool) -> bool:
    t = _label_token(text, i, json_text)
    return t is None or bool(_LABEL_BOUNDARY.match(t[0]))


def _label_tail(text: str, i: int, json_text: bool) -> Tuple[int, str]:
    """The rest of a path after a labelled Windows root at ``i``: (end, rewritten).  Each separator (one or
    two backslash characters) becomes '/' and needs a component after it; components keep their spelling."""
    parts: List[str] = []
    end = i
    while True:
        j, nsep = end, 0
        while nsep < 2:
            t = _label_token(text, j, json_text)
            if t is None or t[0] != "\\":
                break
            j, nsep = t[1], nsep + 1
        if not nsep:
            break
        k = j
        while True:
            t = _label_token(text, k, json_text)
            if t is None or not _LABEL_SEG_CHAR.match(t[0]):
                break
            k = t[1]
        if k == j:
            break
        parts.append("/" + text[j:k])
        end = k
    return end, "".join(parts)


class ReportWriter:
    """Writes files under one checked output folder and remembers what it wrote (for the manifest and the run
    marker).

    Use: ``ReportWriter(out, open_only, claims=[...])`` (or ``begin(claims)`` before the first write) ->
    writes (``scope`` names the scope of what follows) -> ``remove_stale()`` -> summary / manifest ->
    ``write_marker()`` (``finalize()`` does the last two steps for callers without a summary).  ``begin``
    refuses a folder the rules above do not allow before anything is written (``OutputRefused``)."""

    def __init__(self, out: Union[str, Path], open_only: bool = True, *, exports_root: Any = None,
                 pack_dir: Any = None, inputs: Iterable[Any] = (), claims: Optional[Iterable[str]] = None) -> None:
        self.open_only = bool(open_only)
        inputs = list(inputs)
        #: ``--out`` as spelt (absolute, links kept): the folders a link in it passes through are checked too
        self.spelled: Optional[Path] = (_spelled_absolute(out) if out is not None and str(out).strip() != ""
                                        else None)
        self.out = check_output_dir(out, open_only=self.open_only, exports_root=exports_root,
                                    pack_dir=pack_dir, inputs=inputs, run_output=True)
        #: the run's inputs, the exports and the pack included: an open folder holds none (``begin`` compares the
        #: entries below it by identity too)
        self.inputs: List[Any] = inputs + [exports_root, pack_dir]
        if self.open_only:                       # the exports and the pack are inputs of the run too
            for inp in (exports_root, pack_dir):
                _refuse_held_input(self.out, inp)
        self.written: Dict[str, Dict[str, Any]] = {}
        self._labels: List[Tuple[str, str]] = []
        self.scope = SCOPE_RUN
        self.claims: List[str] = []
        self.previous: Dict[str, Dict[str, Any]] = {}
        self.previous_marker: Optional[Dict[str, Any]] = None
        self.removed: List[str] = []
        self._begun = False
        #: temporary files a killed run left that the run marker shows to be this tool's (``_check_temps``)
        self._left_temps: List[str] = []
        #: ``LOCAL-ONLY-OUTPUT.txt`` is due before the next file is written (``mark_local_only``)
        self._local_pending = False
        if claims is not None:
            self.begin(claims)

    # -- paths ------------------------------------------------------------------------------------
    @property
    def distribution(self) -> str:
        return DISTRIBUTION_OPEN if self.open_only else DISTRIBUTION_LOCAL

    @property
    def mode(self) -> str:
        return MODE_OPEN if self.open_only else MODE_LOCAL

    def path(self, rel: str) -> Path:
        p = (self.out / rel).resolve()
        if not is_within(p, self.out):
            raise OutputRefused("%r leaves the output folder" % rel)
        return p

    def _listed_inside(self, rel: str) -> bool:
        """True when a run marker's file ``rel`` (already a safe relative name, ``unsafe_marker_path``) stays in
        the output folder once symbolic links are resolved -- the file and its folder.  Checked before a listed
        file is hashed or removed: a link to a file elsewhere is never read or deleted through the marker."""
        if unsafe_marker_path(rel) is not None:
            return False
        p = self.out / rel
        try:
            return is_within(p.parent.resolve(), self.out) and is_within(p.resolve(), self.out)
        except (OSError, RuntimeError):
            return False

    # -- the run marker -----------------------------------------------------------------------------
    def begin(self, claims: Iterable[str] = ()) -> None:
        """Check the folder against its run marker (module docstring) and remember the scopes this run
        claims.  Nothing is written.  ``OutputRefused`` names the files and asks for a fresh ``--out``; also when a
        file of the scopes this run claims (or one every run rewrites) was made read-only, and when the folder holds
        a temporary file of the writer (``_WRITER_TEMP``, a killed run's) that its run marker does not show to be
        this tool's: one it shows (``_temp_name`` of a listed file in that folder) is removed with the stale
        files (``remove_stale``)."""
        self.claims = list(claims)
        if self._begun:
            return
        out = self.out
        if out.exists() and not out.is_dir():
            raise OutputRefused("%s exists and is not a folder" % out)
        try:                                     # (read again, and refused if need be, below)
            early = read_run_marker(out) if out.is_dir() else None
        except OutputRefused:
            early = None
        mine = self._sort_temps(early)[0] if early is not None and early.get("mode") == self.mode else []
        check_mode_isolation(self.spelled or out, open_only=self.open_only, strict=True, inputs=self.inputs,
                             _removable=mine)
        marker = read_run_marker(out)            # refuses a marker that is not a file (a folder, a link)
        for name in (SUMMARY_NAME, MANIFEST_NAME, LOCAL_MARKER):   # the other files every run (re)writes
            why = _not_a_regular_file(out / name)
            if why is not None:
                raise OutputRefused("%s: %s is %s, not a file; every run writes that file, so it could not finish "
                                    "-- move it away or use a fresh --out (nothing was written)" % (out, name, why))
        products = product_files(out)
        if marker is None:
            if products:
                local = _local_only_hint(out, products)
                if self.open_only and local:
                    raise OutputRefused(
                        "%s holds local-only output (%s) and no run marker; open output must go to another folder "
                        "(nothing was written)" % (out, _short_list(local)))
                raise OutputRefused(
                    "%s holds trilingual output without a run marker (%s: %d file(s), e.g. %s) -- legacy output or "
                    "files copied in; they cannot be verified, so nothing there is overwritten or removed. Use a "
                    "fresh --out (nothing was written)" % (out, RUN_MARKER, len(products), _short_list(products)))
            self.previous, self.previous_marker = {}, None
            self._check_temps()
            self._begun = True
            return
        if marker["mode"] != self.mode:
            raise OutputRefused(
                "%s holds %s output (run marker %s); %s output must go to a separate folder (nothing was written)"
                % (out, "local-only" if marker["mode"] == MODE_LOCAL else "open", RUN_MARKER,
                   "open" if self.open_only else "local-only"))
        listed: Dict[str, Dict[str, Any]] = {}
        for e in marker["files"]:
            if isinstance(e, dict) and isinstance(e.get("path"), str):
                listed[e["path"]] = dict(e)
        unlisted = [r for r in products if r not in listed]
        if unlisted:
            local = _local_only_hint(out, unlisted)
            raise OutputRefused(
                "%s holds %d product file(s) its run marker does not list (%s)%s; they cannot be verified -- if "
                "they are not trilingual output (files copied in, an editor's backup), move them out of the folder "
                "and run again; otherwise use a fresh --out (nothing was written)"
                % (out, len(unlisted), _short_list(unlisted),
                   ("; local-only: %s" % _short_list(local)) if local else ""))
        changed = []
        for rel, e in sorted(listed.items()):
            p = out / rel
            if not p.exists():
                continue
            if not self._listed_inside(rel):
                changed.append("%s (a link to a file outside the folder)" % rel)
            elif not p.is_file():
                changed.append("%s (not a file)" % rel)
            elif e.get("sha256") and not digest_matches(p, e["sha256"]):
                changed.append(rel)
        if changed:
            raise OutputRefused(
                "%s: %d file(s) changed since the run that wrote them (sha256 differs from the run marker: %s); "
                "this folder can no longer be vouched for -- restore those files as written (a change of line ends "
                "to CR LF alone is accepted) or use a fresh --out (nothing was written)"
                % (out, len(changed), _short_list(changed)))
        if self.open_only and (out / LOCAL_MARKER).exists():
            raise OutputRefused("%s holds local-only output (%s); write open output to another folder"
                                % (out, LOCAL_MARKER))
        rewritten = {RUN_MARKER, SUMMARY_NAME, MANIFEST_NAME, LOCAL_MARKER}
        locked = [rel for rel in sorted(set(listed) | rewritten)
                  if (rel in rewritten or listed[rel].get("scope") == SCOPE_RUN
                      or scope_matches(listed[rel].get("scope"), self.claims)) and _read_only(out / rel)]
        if locked:
            raise OutputRefused(
                "%s: %d file(s) this run would rewrite or remove are read-only (%s); a run replaces the files it "
                "writes, so it would undo that -- make them writable again (chmod u+w; on Windows clear their "
                "Read-only attribute) or use a fresh --out (nothing was written)"
                % (out, len(locked), _short_list(locked)))
        self.previous, self.previous_marker = listed, marker
        self._check_temps()
        self._begun = True

    def _sort_temps(self, marker: Optional[Mapping[str, Any]]) -> Tuple[List[str], List[str]]:
        """(this tool's, the others): the writer's temporary files in the folder (``_writer_temps``), sorted by
        whether the run marker ``marker`` (None: no marker) shows them to be this tool's -- a ``_temp_name`` of a
        file it lists, or of the marker itself, in the same folder, a regular file inside the folder."""
        found = _writer_temps(self.out) if self.out.is_dir() else []
        if not found:
            return [], []
        listed = [e["path"] for e in (marker or {}).get("files") or []
                  if isinstance(e, dict) and isinstance(e.get("path"), str)] + ([RUN_MARKER] if marker else [])
        folders = {rel.rpartition("/")[0].casefold() for rel in found}
        names: Dict[str, Set[str]] = {}
        for rel in listed:
            folder, _sep, name = rel.rpartition("/")
            if folder.casefold() in folders:
                names.setdefault(folder.casefold(), set()).update(_temp_name(name, n) for n in range(_TEMP_NAMES))
        mine, others = [], []
        for rel in found:
            folder, _sep, name = rel.rpartition("/")
            if (name in names.get(folder.casefold(), ()) and self._listed_inside(rel)
                    and _not_a_regular_file(self.out / rel) is None):
                mine.append(rel)
            else:
                others.append(rel)
        return mine, others

    def _check_temps(self) -> None:
        """The writer's temporary files a killed run left in the folder (``_sort_temps``): those the run marker
        shows to be this tool's are kept for ``remove_stale`` to remove (``check_mode_isolation`` does not refuse
        one for being cut short); any other is refused, named (``OutputRefused``): what it was for, and whose it is,
        cannot be told."""
        self._left_temps, others = self._sort_temps(self.previous_marker)
        if others:
            raise OutputRefused(
                "%s holds %d temporary file(s) of this writer that a run which did not finish left, or files named "
                "like them (%s); its run marker does not show which file each was for, so they are not removed -- "
                "delete them (or move them out of the folder) and run again, or use a fresh --out (nothing was "
                "written)"
                % (self.out, len(others), _short_list(others)))

    def previous_scopes(self) -> Dict[str, int]:
        """{scope: number of files} of the previous run marker."""
        out: Dict[str, int] = {}
        for e in self.previous.values():
            s = str(e.get("scope") or "")
            out[s] = out.get(s, 0) + 1
        return dict(sorted(out.items()))

    def stale_files(self) -> List[str]:
        """Files of the previous marker in a scope this run claims that this run did not rewrite."""
        out = []
        for rel, e in sorted(self.previous.items()):
            if e.get("scope") == SCOPE_RUN or rel in self.written:
                continue
            if scope_matches(e.get("scope"), self.claims) and (self.out / rel).exists():
                out.append(rel)
        return out

    def remove_stale(self) -> List[str]:
        """Remove the stale files whose sha256 still equals the marker's; ``OutputRefused`` (nothing removed)
        when any stale file cannot be removed safely (changed since, no recorded digest, not a file)."""
        self._ensure_begun()
        stale = self.stale_files()
        unsafe, removable = [], []
        for rel in stale:
            p = self.out / rel
            sha = self.previous[rel].get("sha256")
            if not self._listed_inside(rel):
                unsafe.append("%s (a link to a file outside the folder)" % rel)
            elif not p.is_file():
                unsafe.append("%s (not a file)" % rel)
            elif not sha:
                unsafe.append("%s (no digest recorded)" % rel)
            elif not digest_matches(p, sha):
                unsafe.append("%s (changed since it was written)" % rel)
            else:
                removable.append(rel)
        if unsafe:
            raise OutputRefused(
                "%s: %d stale file(s) of an earlier run would be left behind and cannot be removed safely (%s); "
                "use a fresh --out" % (self.out, len(unsafe), _short_list(unsafe)))
        for rel in removable:
            p = self.out / rel                   # never ``path(rel)``: that resolves links
            if not self._listed_inside(rel):
                raise OutputRefused("stale file %s now leaves the output folder; nothing more was removed -- use a "
                                    "fresh --out" % rel)
            try:
                p.unlink()
            except OSError as exc:
                raise OutputRefused("stale file %s could not be removed (%s); use a fresh --out"
                                    % (rel, type(exc).__name__))
            self.removed.append(rel)
            parent = p.parent
            while parent != self.out and is_within(parent, self.out):
                try:
                    parent.rmdir()               # only when empty
                except OSError:
                    break
                parent = parent.parent
        for rel in self._left_temps:             # a killed run's temporary files its marker showed (``begin``)
            p = self.out / rel
            if self._listed_inside(rel) and _not_a_regular_file(p) is None:
                try:
                    p.unlink()
                except FileNotFoundError:
                    pass
                except OSError as exc:
                    raise OutputRefused("the temporary file %s a run that did not finish left could not be removed "
                                        "(%s); delete it, or use a fresh --out" % (rel, type(exc).__name__))
        self._left_temps = []
        return list(removable)

    def marker_files(self) -> List[Dict[str, Any]]:
        files: Dict[str, Dict[str, Any]] = {}
        for rel, e in self.previous.items():
            if (rel in self.written or rel in self.removed or not self._listed_inside(rel)
                    or not (self.out / rel).is_file()):
                continue
            files[rel] = {"path": rel, "scope": e.get("scope"), "kind": e.get("kind"), "sha256": e.get("sha256")}
        for rel, rec in self.written.items():
            files[rel] = {"path": rel, "scope": rec.get("scope"), "kind": rec.get("kind"), "sha256": rec.get("sha256")}
        if (self.out / MANIFEST_NAME).is_file():
            files[MANIFEST_NAME] = {"path": MANIFEST_NAME, "scope": SCOPE_RUN, "kind": "manifest_json",
                                    "sha256": None}
        return [files[k] for k in sorted(files)]

    def write_marker(self, complete: bool = True) -> Path:
        """Write the run marker (``RUN_MARKER``): mode and every product file with scope and sha256
        (``manifest.json`` without a digest: every run rewrites it).  Deterministic (no timestamps)."""
        self._ensure_begun()
        self._flush_local_marker()
        marker = {"schema": RUN_MARKER_SCHEMA, "writer": "studio.trilingual.report.ReportWriter",
                  "mode": self.mode, "open_only": self.open_only,
                  "note": ("open-licence output: no local-only text, siglum or count" if self.open_only else
                           "LOCAL-ONLY OUTPUT: may hold restricted material; never commit or publish this folder"),
                  "rules": "a later run refuses this folder when a listed file changed or an unlisted product file "
                           "appears; stale files of the scopes a run claims are removed only when unchanged",
                  "last_run_complete": bool(complete),
                  "files": self.marker_files()}
        self.out.mkdir(parents=True, exist_ok=True)
        p = self.out / RUN_MARKER
        _write_file(p, dumps_json(marker), sync=True)
        return p

    def finalize(self) -> Path:
        """``remove_stale()`` then ``write_marker()``."""
        self.remove_stale()
        return self.write_marker()

    def _ensure_begun(self) -> None:
        if not self._begun:
            self.begin(self.claims)

    # -- labels -----------------------------------------------------------------------------------
    def add_label(self, path: Any, label: str) -> None:
        """Replace the absolute ``path`` by ``<label>`` in every file written (and in ``scrub``).  Only
        absolute spellings are kept (as given, ``abspath``, resolved, forward slashes): a relative input such
        as ``--cache-dir cache`` must not turn every bare word ``cache`` into a label."""
        if path is None or str(path) == "":
            return
        p = Path(path)
        spellings = {str(p), os.path.abspath(str(p))}
        try:
            spellings.add(str(p.resolve()))
        except OSError:
            pass
        spellings |= {x.replace("\\", "/") for x in list(spellings)}
        for s in spellings:
            if len(s) > 1 and _is_absolute_spelling(s) and (s, "<%s>" % label) not in self._labels:
                self._labels.append((s, "<%s>" % label))
        self._labels.sort(key=lambda x: (-len(x[0]), x[0]))
        self._label_re = None

    def _compiled(self, json_text: bool = False) -> Tuple[List[Tuple[str, str, bool, bool, int]], Any]:
        """(forms, pattern) for raw text (``json_text=False``) or for JSON text.  A form is (spelling, label,
        decode, windows, sep): ``decode`` -- JSON escapes are decoded after it; ``windows`` -- the label's path
        has a backslash, so the rest of the path is taken too and its separators become '/'; ``sep`` -- the
        length of a separator the spelling ends with (a drive or share root such as ``E:\\``), 0 if none.
        Raw text: every raw spelling, read raw, plus the JSON-escaped spellings that differ from it (JSON
        embedded in Markdown), read decoded.  JSON text: only the JSON-escaped spellings (``ensure_ascii`` False
        and True), read decoded -- a raw Windows spelling cannot occur in valid JSON text."""
        if getattr(self, "_label_re", None) is None:
            raw: Dict[str, Tuple[str, bool, bool]] = {}
            esc: Dict[str, Tuple[str, bool, bool]] = {}
            for prefix, label in self._labels:
                windows = "\\" in prefix
                if len(prefix) > 1:
                    raw.setdefault(prefix, (label, False, windows))
                for ascii_only in (False, True):
                    form = json.dumps(prefix, ensure_ascii=ascii_only)[1:-1]
                    if len(form) > 1:
                        esc.setdefault(form, (label, True, windows))
                        if form != prefix:
                            raw.setdefault(form, (label, True, windows))

            def table(forms: Mapping[str, Tuple[str, bool, bool]]):
                # raw spellings first (longest first), then the JSON-escaped fallbacks: at one position of raw text
                # a raw spelling wins over a JSON spelling that happens to match doubled backslashes there
                items = sorted(((f, lab, dec, win, _trailing_separator(f, dec)) for f, (lab, dec, win) in forms.items()),
                               key=lambda x: (x[2], -len(x[0]), x[0]))   # JSON table: all decoded
                return items, (re.compile("|".join(re.escape(x[0]) for x in items)) if items else None)
            self._label_re = {False: table(raw), True: table(esc)}
        return self._label_re[bool(json_text)]

    def scrub_text(self, text: str, json_text: bool = False) -> str:
        """``text`` with every labelled absolute path replaced by its label.  ``json_text=True`` for serialised
        JSON (the JSON-text passes of ``write_json`` / ``write_manifest``), False (default) for raw text:
        Markdown, string values, messages.

        A labelled spelling counts only when the character after it ends a path component (separator, quote,
        space, bracket, ...) or the spelling itself ends with a separator (a drive or share root).  In JSON
        text that next character is read with its JSON escape decoded, so ``\\n`` after a root is a newline,
        never a separator; in raw text a backslash after a root is always a separator.  After a Windows
        spelling the rest of the path follows: each separator (one or two backslashes -- in JSON text the
        escape ``\\\\``) becomes '/', the components keep their spelling (JSON escapes included).  So
        ``json.loads(scrub_text(json.dumps(x), json_text=True)) == scrub(x)``."""
        forms, rx = self._compiled(json_text)
        if not rx:
            return text
        out: List[str] = []
        last = pos = 0
        while True:
            m = rx.search(text, pos)
            if m is None:
                break
            start, hit = m.start(), None
            for form, label, decode, windows, sep in forms:
                if not text.startswith(form, start):
                    continue
                if sep or _label_boundary(text, start + len(form), decode):
                    hit = (form, label, decode, windows, sep)
                    break
            if hit is None:
                pos = start + 1
                continue
            form, label, decode, windows, sep = hit
            end, rest = start + len(form) - sep, ""      # a root's own separator starts the rest of the path
            if windows:
                tail_end, rest = _label_tail(text, end, decode)
                end = tail_end if rest else end + sep        # nothing under the root: the separator goes too
            out.append(text[last:start])
            out.append(label + rest)
            last = pos = end
        out.append(text[last:])
        return "".join(out)

    def scrub(self, obj: Any) -> Any:
        """A JSON-ready value with labelled absolute paths replaced (``scrub_text`` on every string value of
        dicts, lists and plain tuples; raw text).  Keys are left to the JSON-text pass of ``write_json``."""
        if not self._labels:
            return obj
        if isinstance(obj, str):
            return self.scrub_text(obj)
        if isinstance(obj, dict):
            return {k: self.scrub(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.scrub(x) for x in obj]
        if type(obj) is tuple:
            return tuple(self.scrub(x) for x in obj)
        return obj

    # -- writing ----------------------------------------------------------------------------------
    def mark_local_only(self) -> None:
        """A local run's folder gets ``LOCAL-ONLY-OUTPUT.txt``, written just before the run's first file (and
        before anything another writer puts there, ``write_version_records``), so a run refused before it writes
        anything (a refused ``--cache-dir``, say) leaves nothing behind.  A marker file this folder's run marker
        does not list is refused now, as before."""
        if self.open_only:
            return
        self._ensure_begun()
        self._refuse_unlisted(LOCAL_MARKER, self.path(LOCAL_MARKER))
        self._local_pending = True

    def _flush_local_marker(self) -> None:
        if not self._local_pending:
            return
        saved, self.scope = self.scope, SCOPE_RUN
        try:
            self.write_bytes(LOCAL_MARKER, (
                "LOCAL-ONLY OUTPUT\n\nThis folder was written with --include-local-only: it may hold text, sigla or "
                "counts from local-only sources (Tier 5, NonCommercial, NoDerivatives, unknown licence, the Saints "
                "English without a stated licence).  Never commit or publish it.  An open-licence run refuses to "
                "write into this folder.\n").encode("utf-8"), "local_marker")
        finally:
            self.scope = saved
        self._local_pending = False

    def _refuse_unlisted(self, rel: str, p: Path) -> None:
        if p.exists() and rel not in self.previous and rel not in self.written:
            raise OutputRefused("refusing to overwrite %s in %s: no run marker of this folder lists it"
                                % (rel, self.out))

    def _record(self, rel: str, size: int, sha: str, kind: str) -> None:
        self.written[rel] = {"path": rel, "kind": kind, "bytes": size, "sha256": sha, "scope": self.scope}

    def write_bytes(self, rel: str, data: bytes, kind: str) -> Path:
        self._ensure_begun()
        rel = Path(rel).as_posix()
        if rel != LOCAL_MARKER:
            self._flush_local_marker()
        p = self.path(rel)
        self._refuse_unlisted(rel, p)
        p.parent.mkdir(parents=True, exist_ok=True)
        _write_file(p, data)
        self._record(rel, len(data), sha256_bytes(data), kind)
        return p

    def write_text(self, rel: str, text: str, kind: str) -> Path:
        if not text.endswith("\n"):
            text += "\n"
        return self.write_bytes(rel, self.scrub_text(text).encode("utf-8"), kind)

    def write_json(self, rel: str, obj: Any, kind: str, gz: bool = False, compact: bool = False) -> Path:
        if self._labels:
            obj = self.scrub(obj)          # every string value before serialising: nothing to mistake for JSON
        data = dumps_json(obj, compact=compact)
        if self._labels:                   # then the JSON text (keys; JSON-escape aware, see ``scrub_text``)
            data = self.scrub_text(data.decode("utf-8"), json_text=True).encode("utf-8")
        return self.write_bytes(rel, gzip_bytes(data) if gz else data, kind)

    def register_external(self, path: Union[str, Path], kind: str) -> None:
        """Record a file another writer put under the output folder (``versions.registry.write_records``)."""
        self._flush_local_marker()
        p = Path(path)
        rel = p.resolve().relative_to(self.out).as_posix()
        self._record(rel, p.stat().st_size, sha256_file(p), kind)

    def outputs(self) -> List[Dict[str, Any]]:
        return [{k: v for k, v in self.written[k].items()} for k in sorted(self.written)]

    def sizes_by_kind(self) -> Dict[str, Dict[str, int]]:
        out: Dict[str, Dict[str, int]] = {}
        for rec in self.written.values():
            d = out.setdefault(rec["kind"], {"files": 0, "bytes": 0})
            d["files"] += 1
            d["bytes"] += rec["bytes"]
        return dict(sorted(out.items()))


# ---------------------------------------------------------------------------------------------------
# Markdown helpers
# ---------------------------------------------------------------------------------------------------

def md_cell(value: Any) -> str:
    """Text safe inside a Markdown table cell (pipes escaped, line breaks as <br>)."""
    s = "" if value is None else str(value)
    s = s.replace("\r\n", "\n").replace("\r", "\n").replace("|", "\\|")
    return "<br>".join(x.strip() for x in s.split("\n")) if "\n" in s else s


def md_table(header: Sequence[str], rows: Iterable[Sequence[Any]]) -> List[str]:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    for r in rows:
        out.append("| " + " | ".join(md_cell(x) for x in r) + " |")
    return out


def _num(x: Any) -> str:
    if x is None:
        return "–"
    if isinstance(x, float):
        s = ("%.4f" % x).rstrip("0").rstrip(".")
        return s or "0"
    return str(x)


def _status(status: Optional[str], reason: Optional[str] = None) -> str:
    if not status:
        return ""
    return "`%s` · %s" % (status, reason) if reason else "`%s`" % status


def _lemma_list(items: Sequence[Mapping[str, Any]], limit: int = MD_LIST_LIMIT) -> str:
    parts = []
    for it in items[:limit]:
        g = it.get("gloss") or ""
        parts.append("%s ‘%s’" % (it.get("lemma") or "?", g) if g else str(it.get("lemma") or "?"))
    if len(items) > limit:
        parts.append("… (+%d more in the JSON)" % (len(items) - limit))
    return ", ".join(parts)


def _plain_list(items: Sequence[Any], limit: int = MD_LIST_LIMIT) -> str:
    parts = [str(x) for x in items[:limit]]
    if len(items) > limit:
        parts.append("… (+%d more)" % (len(items) - limit))
    return ", ".join(parts)


def _banner(open_only: bool) -> List[str]:
    if open_only:
        return ["> Open-licence output: local-only material (Tier 5, NonCommercial, NoDerivatives, unknown "
                "licence) is excluded — no text, siglum or count from it."]
    return ["> **LOCAL-ONLY OUTPUT — never commit or publish.** This file may hold text, sigla or counts "
            "from local-only sources; see `LOCAL-ONLY-OUTPUT.txt`."]


def _legend() -> List[str]:
    return [
        "> **Informational comparison — never a vote.** Nothing here changes, weights or votes on any critical text.",
        "> Rows follow Saints.Bible numbering; every language shows its own source-native references "
        "(Studio Greek = Swete numbering, Hebrew = MT, Latin = Clementine), 0, 1 or many per verse.",
        "> Status: `aligned` · `missing_material` (the source covers the book but has no text here) · "
        "`missing_data` (no data for this language here) · `uncertain_alignment` (a mapping exists but is doubtful).",
        "> Labels: *statistical* = learned from co-occurrence in the Concordance pack (lemma bridge, lemmatizer); "
        "*heuristic* = a fixed rule with the threshold stated next to it.",
    ]


def _generator_line() -> str:
    return "Generated by `%s` %s." % (GENERATOR, GENERATOR_VERSION)


# ---------------------------------------------------------------------------------------------------
# Paths of the per-book outputs (the chapter-export convention)
# ---------------------------------------------------------------------------------------------------

#: Output division of a book outside the 70-book canon that a newer local export holds (e.g. Tobit): it has
#: no Saints.Bible verse, so its comparison holds source-only rows only (``compare.compare_book``).
OUTSIDE_CANON_DIVISION = "00_Outside_Saints_Canon"
#: Section-name order number of such a book (after the 70 canon books).
OUTSIDE_CANON_ORDER = 99


@dataclass(frozen=True)
class BookMeta:
    """What the writers need of a book: the canon book's slug, title, division, folder name and order, or for a
    book outside the canon its export key (``exports.norm_book_key``), a title and folder made from that key
    (letters and digits only), ``OUTSIDE_CANON_DIVISION`` and ``OUTSIDE_CANON_ORDER``."""

    slug: str
    title: str
    division: str
    folder_name: str
    order: int
    in_canon: bool


def book_meta(slug: str) -> BookMeta:
    try:
        b = book_info(slug)
    except KeyError:
        from .exports import norm_book_key
        key = norm_book_key(slug)
        words = [w for w in re.split(r"[^0-9A-Za-z]+", key) if w]
        folder = "_".join(w[:1].upper() + w[1:] for w in words) or "Book_%s" % sha256_bytes(key.encode("utf-8"))[:8]
        return BookMeta(key, " ".join(folder.split("_")), OUTSIDE_CANON_DIVISION, folder, OUTSIDE_CANON_ORDER, False)
    return BookMeta(b.slug, b.title, b.division, b.folder_name, b.order, True)


def _scope_key(slug: str) -> str:
    """The book part of a scope / section name: the canon slug, or a book key outside the canon reduced to
    lower-case letters, digits and hyphens."""
    m = book_meta(slug)
    return m.slug if m.in_canon else (re.sub(r"[^0-9a-z]+", "-", m.slug).strip("-") or m.folder_name.lower())


def book_dir(slug: str) -> str:
    m = book_meta(slug)
    return "%s/%s" % (m.division, m.folder_name)


def chapter_md_rel(slug: str, chapter: int) -> str:
    return "%s/%s_%02d_Trilingual.md" % (book_dir(slug), book_meta(slug).folder_name, int(chapter))


def book_json_rel(slug: str) -> str:
    return "%s/%s_Trilingual.json.gz" % (book_dir(slug), book_meta(slug).folder_name)


def chapter_json_rel(slug: str, chapter: int) -> str:
    """The JSON.gz of one chapter compared by ``compare --chapter`` (the book JSON is never rewritten with a
    subset of the book)."""
    return "%s/%s_%02d_Trilingual.json.gz" % (book_dir(slug), book_meta(slug).folder_name, int(chapter))


def compare_scope(slug: str, chapter: Optional[int] = None) -> str:
    """Run-marker scope of a whole compared book (``compare:<slug>``) or of one chapter compared alone
    (``compare:<slug>:<chapter>``)."""
    slug = _scope_key(slug)
    return "compare:%s" % slug if chapter is None else "compare:%s:%d" % (slug, int(chapter))


def compare_claims(slug: str, chapters: Optional[Sequence[int]] = None) -> List[str]:
    """Scopes a compare run of ``slug`` claims: the whole book claims the book and every chapter scope (their
    files become stale and are removed when unchanged); a chapter run claims its chapters only."""
    if chapters is None:
        return [compare_scope(slug), compare_scope(slug) + ":*"]
    return [compare_scope(slug, c) for c in chapters]


def english_rel(slug: str, ext: str) -> str:
    b = book_info(slug)
    return "english/%s/%s_English_Check.%s" % (book_dir(slug), b.folder_name, ext)


# ---------------------------------------------------------------------------------------------------
# Comparison: Markdown
# ---------------------------------------------------------------------------------------------------

def _lang_rows(view: Mapping[str, Any]) -> List[List[str]]:
    name = LANG_NAMES.get(view["lang"], view["lang"])
    st = _status(view.get("status"), view.get("reason"))
    refs = view.get("refs") or []
    if not refs:
        return [[name, "—", st, ""]]
    rows = []
    for i, r in enumerate(refs):
        notes = []
        if r.get("shared"):
            tg = ", ".join(_ref_text(t) for t in (r.get("saints_targets") or []))
            notes.append("shared: Saints %s%s" % (tg, "" if r.get("primary") else "; not the primary target"))
        if r.get("bracketed"):
            notes.append("printed in ⟦ ⟧")
        if r.get("partial"):
            # the text cell shows the part only when the split is exact; otherwise the whole source verse
            pt = r["partial"]
            left = pt.get("left_out") or "left-out text"
            if pt.get("split") == "exact":
                notes.append("part after the %s; split exact" % left)
            elif pt.get("split"):
                notes.append("holds the %s + this verse; split %s: whole source verse shown"
                             % (left, str(pt["split"]).replace("_", " ")))
            else:
                notes.append("holds the %s + this verse; split not checked" % left)
        ref = _ref_text(r["ref"]) + (" (%s)" % "; ".join(notes) if notes else "")
        text = r.get("text") or ""
        if r.get("status") not in ("present", None):
            text = "[%s: %s]%s" % (r.get("status"), r.get("reason"), (" " + text) if text else "")
        rows.append([name if i == 0 else "", ref, st if i == 0 else "", text])
    return rows


def _signal_text(s: Mapping[str, Any]) -> str:
    name = s.get("signal")
    pair = s.get("pair", "")
    if name == "low_lexical_coverage":
        return "`low_lexical_coverage` %s %s < %s (heuristic threshold, ≥ %s bridgeable lemmas each side) → `%s`" % (
            pair, _num(s.get("value")), _num(s.get("threshold")), s.get("min_bridgeable"), s.get("status"))
    if name == "length_ratio_outlier":
        th = s.get("thresholds") or {}
        return "`length_ratio_outlier` %s %s× the book median (heuristic, outside %s–%s)" % (
            pair, _num(s.get("value")), _num(th.get("low")), _num(th.get("high")))
    return "`%s` %s (%s)" % (name, pair, s.get("label") or "heuristic")


def _coverage_text(name: str, p: Mapping[str, Any]) -> str:
    c = p.get("coverage")
    if not c:
        return "%s not compared (`%s`: %s)" % (name, p.get("status"), p.get("reason"))
    if c.get("status") == "undetermined" or c.get("value") is None or not c.get("a_to_b") or not c.get("b_to_a"):
        return "%s `undetermined` (%s)" % (name, c.get("reason") or p.get("reason") or "no value")
    a, b = PAIR_SIDES.get(name, ("a", "b"))
    ab, ba = c.get("a_to_b") or {}, c.get("b_to_a") or {}
    return "%s %s (%s→%s %s/%s, %s→%s %s/%s)" % (
        name, _num(c.get("value")), a[0], b[0], ab.get("matched"), ab.get("bridgeable"),
        b[0], a[0], ba.get("matched"), ba.get("bridgeable"))


def _support_text(sup: Mapping[str, Any]) -> str:
    if not sup or sup.get("status") != "computed":
        return "n/a"
    n = len(sup.get("supported") or []) + len(sup.get("unsupported") or [])
    return "%d/%d" % (len(sup.get("supported") or []), n) if n else "–"


LEXICAL_RELATIONS = ("same", "different", "undetermined")
#: Markdown wording of ``lexical_relation`` (statistical: the lemmas the basis counts, ``compare.LEXICAL_BASIS``; the
#: function words it does not count may differ, so ``same`` is not "identical readings" -- ``function_words_differ``
#: is rendered after it)
LEXICAL_RELATION_TEXT = {"same": "same lemmas", "different": "different lemmas",
                         "undetermined": "lexical relation undetermined"}
FUNCTION_WORDS_DIFFER_TEXT = "function words differ"
#: ``compare_stats``' count of the ``same`` units whose function words differ (``apparatus`` counts)
SAME_FUNCTION_WORDS_DIFFER = "same_function_words_differ"
#: What the three relations mean on the basis ``compare.LEXICAL_BASIS`` states (``lexical_relation_definition``)
LEXICAL_RELATION_TERMS = (
    "`same` = the readings differ in no lemma the basis counts and the basis sees nothing that could hide a "
    "difference; the function words it does not count may still differ (`function words differ`); `different` = two "
    "readings differ in a lemma the basis counts (not confirmed where an unresolved word may account for it); "
    "`undetermined` = no difference is counted for certain, but the basis cannot rule one out (an unresolved word, "
    "say)")


def lexical_relation_definition() -> str:
    """The summary's definition of the lexical relation: statistical, on the basis ``compare.LEXICAL_BASIS`` (the text
    every unit's ``lexical_basis`` carries in the JSON, read from ``compare`` so that the Markdown and the JSON state
    one rule, whatever ``compare.lexical_relation`` computes), then ``LEXICAL_RELATION_TERMS``."""
    from .compare import LEXICAL_BASIS
    return "statistical, on the basis every unit records as `lexical_basis`: %s; %s" % (LEXICAL_BASIS,
                                                                                      LEXICAL_RELATION_TERMS)


def unit_lexical_relation(u: Mapping[str, Any]) -> str:
    """The apparatus unit's ``lexical_relation`` (field contract): the unit's own field when present, else
    derived from its readings -- 'different' when two readings' resolved lemma sets differ (whatever is
    unresolved), 'same' when every set is identical and no reading has an unresolved token, 'undetermined'
    otherwise.  Never derived from ``distinct_lemmas`` (display only)."""
    rel = u.get("lexical_relation")
    if rel in LEXICAL_RELATIONS:
        return str(rel)
    readings = list(u.get("readings") or [])
    sets = [frozenset(r.get("lemmas") or []) for r in readings]
    if len(set(sets)) > 1:
        return "different"
    if any(r.get("unresolved_tokens") for r in readings):
        return "undetermined"
    return "same"


def _apparatus_lines(app: Mapping[str, Any]) -> List[str]:
    units = app.get("units") or []
    if not units:
        return []
    out = ["- **Greek apparatus** (informational, never a vote; the lexical relation of the readings and the "
           "Hebrew / Latin support are statistical). " + str(app.get("caveat") or "")]
    for u in units:
        head = "%s" % _ref_text(u.get("source_ref") or (0, 0))
        if u.get("variant_type"):
            head += " · %s" % u["variant_type"]
        rel = unit_lexical_relation(u)
        head += " · %s" % LEXICAL_RELATION_TEXT[rel]
        if rel == "different" and u.get("difference_confirmed") is False:
            head += " (not confirmed: an unresolved word may account for it)"
        if u.get("function_words_differ"):
            head += "; %s" % FUNCTION_WORDS_DIFFER_TEXT
        readings = []
        for r in u.get("readings") or []:
            wit = ", ".join(r.get("witnesses") or []) or "—"
            txt = "*%s* — %s" % (r.get("reading") or "om.", wit)
            if r.get("apparatus_only"):
                txt += " (apparatus-only)"
            unres = r.get("unresolved_content_tokens", r.get("unresolved_tokens")) or []
            if unres:
                txt += " [unresolved: %s]" % _plain_list(list(unres))
            if r.get("distinct_lemmas"):
                txt += " [only here: %s; Hebrew support %s, Latin support %s]" % (
                    ", ".join(r["distinct_lemmas"]), _support_text(r.get("distinct_hebrew_support") or {}),
                    _support_text(r.get("distinct_latin_support") or {}))
            readings.append(("lemma " if r.get("role") == "lemma" else "") + txt)
        out.append("  - %s: %s" % (head, " | ".join(readings)))
    return out


def _keyed_lines(entries: Sequence[Mapping[str, Any]], status: Optional[Mapping[str, Any]] = None) -> List[str]:
    """The keyed-apparatus entries of a verse, each with its provenance as recorded (``verified_by``,
    ``verified_how``, ``human_signoff``); a line when the keyed file could not be used."""
    out: List[str] = []
    st = dict(status or {})
    if st and st.get("status") not in (None, "available"):
        out.append("- **Keyed apparatus** `%s`%s: %s" % (
            st.get("status"), (" (%s)" % st["cause"]) if st.get("cause") else "", st.get("reason") or "no reason given"))
    if not entries:
        return out
    out.append("- **Keyed apparatus** (hand-keyed entries; apparatus only, never votes):")
    for e in entries:
        signoff = e.get("human_signoff")
        out.append("  - %s vol. %s part %s (%s) p. %s, %s band: printed `%s` — lemma %s, reading *%s*, sigla %s, "
                   "%s; verified by %s: %s (%s); human sign-off: %s; %s" % (
                       e.get("short_title") or e.get("edition"), e.get("volume"), e.get("part"), e.get("year"),
                       e.get("printed_page"), e.get("apparatus_band"),
                       e.get("printed_line") or e.get("reading_as_printed"), e.get("lemma"),
                       e.get("reading_as_printed"), " ".join(e.get("sigla_as_printed") or []),
                       e.get("classification"), e.get("verified_by"), e.get("verified_how"), e.get("verified_on"),
                       signoff if signoff else "none recorded", e.get("source_url")))
    return out


def _ref_text(r: Any) -> str:
    """A reference as printed: [c, v] -> 'c:v'; a string (a version's own label) as it is."""
    if isinstance(r, (list, tuple)) and len(r) == 2 and all(isinstance(x, int) for x in r):
        return cv(r)
    return str(r)


def _version_lines(versions: Sequence[Mapping[str, Any]]) -> List[str]:
    if not versions:
        return []
    present = [v for v in versions if v.get("version_id")]
    absent = [v for v in versions if not v.get("version_id")]
    out: List[str] = []

    def absent_text(v: Mapping[str, Any]) -> str:
        if v.get("reason") == "excluded_from_open_output":
            return "%s `excluded_from_open_output` · a local-only edition was supplied and is left out of open " \
                   "output (no text, siglum or count)%s" % (
                       v.get("family"), "; open editions of the family are shown" if v.get("other_editions_shown") else "")
        return "%s `%s` · %s" % (v.get("family"), v.get("status"), v.get("reason"))

    if absent:
        out.append("- **Versions** (displayed, never vote): " + "; ".join(absent_text(v) for v in absent))
    if present:
        if not absent:
            out.append("- **Versions** (displayed, never vote; one row per edition, never pooled):")
        else:
            out.append("- Loaded versions (one row per edition, never pooled):")
        out.append("")
        rows = []
        for v in present:
            native = ", ".join(_ref_text(r) for r in (v.get("native_refs") or []))
            source = ", ".join(_ref_text(r) for r in (v.get("source_refs") or []))
            rows.append([v.get("title") or v.get("version_id"),
                         "%s · %s" % (v.get("licence"), v.get("distribution")),
                         native or "—", source if source and source != native else "",
                         _status(v.get("status"), v.get("reason")), v.get("text") or ""])
        out.extend("  " + line for line in md_table(["Version", "Licence · distribution", "Native ref",
                                                     "Source key", "Status", "Text"], rows))
        out.append("")
    return out


def verse_markdown(row: Mapping[str, Any]) -> List[str]:
    """Markdown block of one ``compare.VerseComparison`` dict (``kind`` 'saints_verse')."""
    title = "%s %d:%d" % (book_info(row["book"]).title.split(" (", 1)[0], row["chapter"], row["verse"]) \
        if row.get("in_studio", True) else "%s %d:%d" % (row["book"], row["chapter"], row["verse"])
    out = ["## %s" % title, ""]
    rows: List[List[str]] = []
    for lang in LANGS:
        view = row["langs"].get(lang)
        if view is not None:
            rows.extend(_lang_rows(view))
    out.extend(md_table(["Language", "Source ref (native)", "Status", "Text"], rows))
    out.append("")
    notes = []
    for lang in LANGS:
        for n in (row["langs"].get(lang) or {}).get("notes") or []:
            notes.append("%s: %s" % (LANG_NAMES[lang], n))
    if notes:
        out.append("- **Mapping notes**: " + " · ".join(notes))
    if row.get("signals"):
        out.append("- **Signals**: " + "; ".join(_signal_text(s) for s in row["signals"]))
    pairs = row.get("pairs") or {}
    if pairs:
        out.append("- **Lexical coverage** (statistical; share of bridgeable content lemmas whose bridge partner is "
                   "present): " + " · ".join(_coverage_text(n, p) for n, p in pairs.items()))
    und = []
    for name, p in pairs.items():
        items = [u for u in (p.get("undetermined") or []) if isinstance(u, Mapping)]
        if items:
            und.append("%s — %s" % (name, "; ".join("%s: %s" % (u.get("finding"), u.get("reason")) for u in items)))
    if und:
        out.append("- **Undetermined** (not computed; never read as a difference): " + " | ".join(und))
    um = []
    for name, p in pairs.items():
        u = p.get("unmatched") or {}
        a, b = PAIR_SIDES.get(name, ("a", "b"))
        parts = []
        if u.get("a"):
            parts.append("%s only: %s" % (a, _lemma_list(u["a"])))
        if u.get("b"):
            parts.append("%s only: %s" % (b, _lemma_list(u["b"])))
        if parts:
            um.append("%s — %s" % (name, "; ".join(parts)))
    if um:
        out.append("- **Unmatched content lemmas** (statistical; no bridge partner present on the other side): "
                   + " | ".join(um))
    nums = []
    for name, p in pairs.items():
        n = p.get("numbers")
        if not n or n.get("verdict") in (None, "none"):
            continue
        a, b = PAIR_SIDES.get(name, ("a", "b"))
        if n["verdict"] == "match":
            nums.append("%s match" % name)
        elif n["verdict"] == "undetermined":
            nums.append("%s `undetermined` (%s)" % (name, n.get("reason") or "no reason given"))
        else:
            word = NUMBER_VERDICT_TEXT.get(n["verdict"], n["verdict"])
            nums.append("%s %s (%s only %s; %s only %s)" % (name, word, a, _plain_list(n.get("only_a") or [])
                                                            or "–", b, _plain_list(n.get("only_b") or []) or "–"))
    if nums:
        out.append("- **Numbers** (heuristic): " + " · ".join(nums))
    names = []
    for name, p in pairs.items():
        nm = p.get("names")
        if not nm:
            continue
        a, b = PAIR_SIDES.get(name, ("a", "b"))
        bits = []
        if nm.get("unmatched_a"):
            bits.append("%s only %s" % (a, ", ".join(x.get("lemma") or "?" for x in nm["unmatched_a"][:MD_LIST_LIMIT])))
        if nm.get("unmatched_b"):
            bits.append("%s only %s" % (b, ", ".join(x.get("lemma") or "?" for x in nm["unmatched_b"][:MD_LIST_LIMIT])))
        if bits:
            names.append("%s — %s (%d matched)" % (name, "; ".join(bits), len(nm.get("matches") or [])))
    if names:
        thr = next((p["names"].get("threshold") for p in pairs.values() if p.get("names")), None)
        out.append("- **Names** (heuristic, transliteration similarity ≥ %s): %s" % (_num(thr), " | ".join(names)))
    lengths = []
    for name, p in pairs.items():
        ln = p.get("length")
        if ln and ln.get("outlier"):
            lengths.append("%s %s× the book median ratio (%s / %s word tokens)" % (
                name, _num(ln.get("relative")), ln.get("a_tokens"), ln.get("b_tokens")))
    if lengths:
        out.append("- **Length** (heuristic, outside %s–%s): %s" % (
            _num(DEFAULT_LENGTH["low"]), _num(DEFAULT_LENGTH["high"]), " · ".join(lengths)))
    lf = row.get("latin_follows") or {}
    summ = (lf.get("summary") or {})
    if lf.get("status") == "computed" and summ.get("verdict") not in (None, "no_divergence"):
        items = ", ".join("%s → %s" % (it.get("lemma"), it.get("verdict")) for it in (lf.get("items") or [])[:MD_LIST_LIMIT])
        counts = " · ".join("%s %d" % (k, v) for k, v in (summ.get("counts") or {}).items())
        out.append("- **Latin follows** (heuristic, where Greek and Hebrew diverge): %s (%s): %s"
                   % (summ.get("verdict"), counts, items))
    elif lf.get("status") == "undetermined":
        streams = [s for s in (lf.get("streams") or []) if isinstance(s, Mapping)]
        # a language with no text here (NT / Tobit Hebrew) is already in the table: say nothing more then
        if not streams or any(s.get("cause") != "missing_text" for s in streams):
            causes = "; ".join("%s %s" % (LANG_NAMES.get(s.get("lang"), s.get("lang")), s.get("cause"))
                               for s in streams) or (lf.get("reason") or "no reason given")
            out.append("- **Latin follows** (heuristic) `undetermined`: %s" % causes)
    out.extend(_apparatus_lines(row.get("apparatus") or {}))
    out.extend(_keyed_lines(row.get("keyed_apparatus") or [], row.get("keyed_apparatus_status")))
    out.extend(_version_lines(row.get("versions") or []))
    if out[-1] != "":
        out.append("")
    return out


DEFAULT_LENGTH = {"low": 0.6, "high": 1.67}
NUMBER_VERDICT_TEXT = {"sum_match": "sum match (different items, same total)",
                       "differ_minor": "minor difference (only a lone idiomatic one / two differs)",
                       "differ": "differ"}


def source_only_markdown(row: Mapping[str, Any]) -> List[str]:
    lang = row.get("lang")
    name = LANG_NAMES.get(lang, lang)
    ref = _ref_text(row["source_ref"])
    after = row.get("after_saints") or [0, 0]
    if not book_meta(str(row.get("book") or "")).in_canon:
        where = "outside the Saints.Bible canon"
    elif tuple(after) == (0, 0):
        where = "before the first verse of the book"
    else:
        where = "after Saints %s" % _ref_text(after)
    anchor = (" (extra-site anchor %s)" % _ref_text(row["extra_site_anchor"])) if row.get("extra_site_anchor") else ""
    if row.get("source_kind") == "prologue":
        # Sirach 1:1 = Prologue + Saints 1:1 (mapping.PARTIAL_SOURCES): only the left-out part is source-only
        from .mapping import partial_source_of
        part = partial_source_of(str(lang), str(row.get("book") or ""), tuple(row["source_ref"]))
        left = part.left_out if part is not None else "Prologue"
        rest = (" (the rest is Saints %s)" % _ref_text(part.saints)) if part is not None else ""
        what = "the %s part of this source verse has no Saints.Bible verse%s" % (left, rest)
    elif row.get("source_kind") == "not_in_pinned_versification":
        # only missing from the pinned inventory: whether Saints.Bible has a counterpart is not known
        what = ("the pinned versification does not hold this source verse: no Saints.Bible verse is assumed and it "
                "is never paired by number")
    else:
        what = "this source verse has no Saints.Bible verse"
    out = ["### Source-only verse: %s %s (%s)" % (name, ref, where), "",
           "%s — %s%s." % (_status(row.get("status"), row.get("reason")), what, anchor),
           ""]
    text = row.get("text") or ""
    if row.get("export_status") != "present":
        text = "[%s: %s]" % (row.get("export_status"), row.get("export_reason"))
    out.extend(md_table(["Language", "Source ref (native)", "Export", "Text"],
                        [[name, ref, row.get("export_status") or "", text]]))
    out.append("")
    notes = [str(n) for n in (row.get("notes") or []) if n]
    if notes:
        out.append("- **Notes**: " + " · ".join(notes))
        out.append("")
    return out


def _chapter_warnings(ch: Mapping[str, Any]) -> List[str]:
    """Distinct verse warnings of a chapter (context-wide ones repeat on every verse: shown once)."""
    seen: Dict[Tuple[str, str], int] = {}
    for r in ch.get("rows") or []:
        for w in r.get("warnings") or []:
            if isinstance(w, Mapping):
                key = (str(w.get("warning")), str(w.get("reason") or ""))
                seen[key] = seen.get(key, 0) + 1
    return ["- `%s` (%d verse(s)): %s" % (k[0], n, k[1] or "no reason given") for k, n in sorted(seen.items())]


def chapter_markdown(ch: Mapping[str, Any], open_only: bool = True, data_name: Optional[str] = None) -> str:
    """The Markdown file of one compared Saints chapter (``compare.ChapterComparison.to_dict()``).
    ``data_name``: the JSON file next to it holding the data (default: the book JSON)."""
    slug = ch["book"]
    b = book_meta(slug)
    in_studio = bool(ch.get("in_studio", True)) and b.in_canon
    lines = ["# %s %d — Greek · Hebrew · Latin (%s)" % (
        b.title, ch["chapter"], "Saints.Bible numbering" if in_studio else "source-only rows"), ""]
    lines += _legend() + _banner(open_only) + [""]
    lines.append("Saints verses: %d · source-only rows: %d · %s" % (
        ch.get("rows_saints", 0), ch.get("rows_source_only", 0), _generator_line()))
    lines.append("")
    if in_studio:
        counts = ch.get("status_counts") or {}
        lines.extend(md_table(["Language"] + list(STATUSES),
                              [[LANG_NAMES[l]] + [str((counts.get(l) or {}).get(s, 0)) for s in STATUSES]
                               for l in LANGS]))
    else:
        # a book outside the canon (a newer local export, e.g. Tobit): no Saints.Bible verse exists, so every
        # verse the export holds is a source-only row, never paired with a Saints verse by number
        lines.append("%s — this book is outside the Saints.Bible canon: every verse the export holds is listed "
                     "as a source-only row in source order, never paired with a Saints verse by number." % (
                         _status(ch.get("status"), ch.get("reason"))))
        lines.append("")
        per = Counter(r.get("lang") for r in ch.get("rows") or [] if r.get("kind") == "source_only")
        lines.extend(md_table(["Language", "Source-only rows"], [[LANG_NAMES[l], per.get(l, 0)] for l in LANGS]))
    lines.append("")
    lines.append("Data: `%s` (this folder). Inputs, hashes and thresholds: [%s](../../%s)." % (
        data_name or book_json_rel(slug).rsplit("/", 1)[-1], SUMMARY_NAME, SUMMARY_NAME))
    lines.append("")
    warns = _chapter_warnings(ch)
    if warns:
        lines += ["**Warnings** (the comparison ran; these parts are missing or doubtful):"] + warns + [""]
    for r in ch.get("rows") or []:
        if r.get("kind") == "source_only":
            lines.extend(source_only_markdown(r))
        else:
            lines.extend(verse_markdown(r))
    return "\n".join(lines).rstrip("\n") + "\n"


# ---------------------------------------------------------------------------------------------------
# Comparison: statistics, JSON and writing
# ---------------------------------------------------------------------------------------------------

def _bump(d: Dict[str, Any], *keys: str, n: int = 1) -> None:
    for k in keys[:-1]:
        d = d.setdefault(k, {})
    d[keys[-1]] = d.get(keys[-1], 0) + n


def compare_stats(book: Mapping[str, Any], min_bridgeable: int = 3) -> Dict[str, Any]:
    """Counts of one compared book (``compare.BookComparison.to_dict()``), the summary's raw material.

    ``coverage`` per pair: ``with_value`` (verses with a coverage value), ``eligible`` (at least
    ``min_bridgeable`` bridgeable lemmas both ways: the population the threshold was measured on), their
    sum and a histogram of the eligible values rounded to 2 decimals."""
    st: Dict[str, Any] = {"book": book.get("book"), "chapters": 0, "saints_verses": 0, "source_only_rows": {},
                          "status_counts": {}, "reason_counts": {}, "pair_status": {}, "coverage": {},
                          "signals": {}, "pack_filing": {}, "latin_follows": {},
                          "latin_follows_undetermined_causes": {}, "apparatus": {}, "pair_undetermined": {},
                          "numbers": {}, "keyed_entries": 0, "keyed_status": {}, "versions": {},
                          "version_records": {}}
    outside = not (bool(book.get("in_studio", True)) and book_meta(str(book.get("book") or "")).in_canon)
    if outside:
        st["in_studio"] = False             # a book outside the canon: source-only rows, no Saints chapter
        st["source_only_chapters"] = 0
    for ch in book.get("chapters") or []:
        if outside:
            st["source_only_chapters"] += 1
        else:
            st["chapters"] += 1
        for r in ch.get("rows") or []:
            if r.get("kind") == "source_only":
                _bump(st["source_only_rows"], r.get("lang") or "?")
                continue
            st["saints_verses"] += 1
            for lang, v in (r.get("langs") or {}).items():
                _bump(st["status_counts"], lang, v.get("status"))
                _bump(st["reason_counts"], lang, v.get("status"), v.get("reason") or "")
                _bump(st["pack_filing"], lang, v.get("pack_filing") or "none")
            for name, p in (r.get("pairs") or {}).items():
                _bump(st["pair_status"], name, p.get("status"))
                for u in p.get("undetermined") or []:
                    if isinstance(u, Mapping):
                        _bump(st["pair_undetermined"], name, str(u.get("finding") or "?"))
                nv = (p.get("numbers") or {}).get("verdict")
                if nv not in (None, "none"):
                    _bump(st["numbers"], name, nv)
                c = p.get("coverage")
                if c and c.get("value") is not None:
                    cov = st["coverage"].setdefault(name, {"with_value": 0, "eligible": 0, "eligible_sum": 0.0,
                                                           "hist": {}})
                    cov["with_value"] += 1
                    if (c["a_to_b"]["bridgeable"] >= min_bridgeable and c["b_to_a"]["bridgeable"] >= min_bridgeable):
                        cov["eligible"] += 1
                        cov["eligible_sum"] = round(cov["eligible_sum"] + float(c["value"]), 6)
                        _bump(cov["hist"], "%.2f" % float(c["value"]))
            for s in r.get("signals") or []:
                _bump(st["signals"], s.get("pair") or "?", s.get("signal") or "?")
            lf = r.get("latin_follows") or {}
            if lf.get("status") == "computed":
                _bump(st["latin_follows"], (lf.get("summary") or {}).get("verdict") or "?")
            else:
                _bump(st["latin_follows"], "undetermined")
                streams = [s for s in (lf.get("streams") or []) if isinstance(s, Mapping)]
                if not streams:
                    _bump(st["latin_follows_undetermined_causes"], "no_stream_cause")
                for s_ in streams:
                    _bump(st["latin_follows_undetermined_causes"], "%s:%s" % (s_.get("lang"), s_.get("cause")))
            app = r.get("apparatus") or {}
            units = app.get("units") or []
            if units:
                _bump(st["apparatus"], "verses_with_units")
                _bump(st["apparatus"], "units", n=len(units))
                st["apparatus"].setdefault(SAME_FUNCTION_WORDS_DIFFER, 0)
                for u in units:
                    rel = unit_lexical_relation(u)
                    _bump(st["apparatus"], "lexical_relation", rel)
                    if rel == "same" and u.get("function_words_differ"):
                        _bump(st["apparatus"], SAME_FUNCTION_WORDS_DIFFER)
                rd = [x for u in units for x in (u.get("readings") or [])]
                _bump(st["apparatus"], "readings", n=len(rd))
                _bump(st["apparatus"], "apparatus_only_readings", n=sum(1 for x in rd if x.get("apparatus_only")))
            st["keyed_entries"] += len(r.get("keyed_apparatus") or [])
            ks = (r.get("keyed_apparatus_status") or {}).get("status")
            if ks:
                _bump(st["keyed_status"], str(ks))
            for v in r.get("versions") or []:
                _bump(st["versions"], v.get("family") or "?", v.get("status") or "?")
                if v.get("version_id"):
                    _bump(st["version_records"], v["version_id"], v.get("status") or "?")
    for cov in st["coverage"].values():
        cov["hist"] = dict(sorted(cov["hist"].items()))
    if "lexical_relation" in st["apparatus"]:
        st["apparatus"]["lexical_relation"] = dict(sorted(st["apparatus"]["lexical_relation"].items()))
    for k in ("status_counts", "pack_filing", "signals", "pair_status", "pair_undetermined", "numbers"):
        st[k] = {a: dict(sorted(b.items())) for a, b in sorted(st[k].items())}
    st["reason_counts"] = {l: {s: dict(sorted(r.items())) for s, r in sorted(v.items())}
                           for l, v in sorted(st["reason_counts"].items())}
    st["versions"] = {f: dict(sorted(v.items())) for f, v in sorted(st["versions"].items())}
    st["version_records"] = {f: dict(sorted(v.items())) for f, v in sorted(st["version_records"].items())}
    st["latin_follows"] = dict(sorted(st["latin_follows"].items()))
    st["latin_follows_undetermined_causes"] = dict(sorted(st["latin_follows_undetermined_causes"].items()))
    st["keyed_status"] = dict(sorted(st["keyed_status"].items()))
    st["source_only_rows"] = dict(sorted(st["source_only_rows"].items()))
    return st


def book_payload(book: Mapping[str, Any], *, open_only: bool, parameters: Mapping[str, Any],
                 inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    """The per-book JSON: the comparison of every compared chapter plus what it was computed with."""
    b = book_meta(book["book"])
    body = strip_volatile({k: v for k, v in book.items() if k not in ("chapters",)})
    return {
        "schema": SCHEMA_BOOK,
        "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
        "label": LABEL_NEVER_VOTE,
        "open_only": bool(open_only),
        "distribution": DISTRIBUTION_OPEN if open_only else DISTRIBUTION_LOCAL,
        "book": b.slug, "title": b.title, "division": b.division, "folder": b.folder_name,
        "in_studio": bool(book.get("in_studio", True)) and b.in_canon,
        "numbering": {"rows": "Saints.Bible", "refs": dict(SOURCE_NUMBERING)},
        "statuses": dict(STATUS_HELP),
        "summary": body,
        "parameters": dict(parameters),
        "inputs": [dict(x) for x in inputs],
        "chapters": strip_volatile(book.get("chapters") or []),
    }


def chapter_payload(book: Mapping[str, Any], ch: Mapping[str, Any], *, open_only: bool,
                    parameters: Mapping[str, Any], inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    """The JSON of one chapter compared alone (``compare --chapter``): the book payload's fields with one
    chapter and ``scope`` saying so (book medians are still measured on the whole book)."""
    d = book_payload(dict(book, chapters=[ch]), open_only=open_only, parameters=parameters, inputs=inputs)
    d["schema"] = SCHEMA_CHAPTER
    d["scope"] = {"whole_book": False, "chapter": int(ch["chapter"]),
                  "note": "one chapter compared alone; book-level medians (length ratio) are measured on the "
                          "whole book, so the rows equal those of a whole-book run"}
    return d


def write_compare_book(writer: ReportWriter, book: Mapping[str, Any], *, parameters: Mapping[str, Any],
                       inputs: Sequence[Mapping[str, Any]] = (), section_inputs: Optional[Sequence[Mapping[str, Any]]] = None,
                       whole_book: bool = True) -> Dict[str, Any]:
    """Write a compared book (``compare.BookComparison.to_dict()``) with its summary section(s).

    ``whole_book`` (every chapter compared): one Markdown file per chapter, the book's JSON.gz and the section
    ``compare_section_name`` (scope ``compare:<slug>``).  Otherwise (``compare --chapter``) each chapter is
    written alone: its Markdown, its own JSON.gz (``chapter_json_rel``; the book JSON is never rewritten with
    a subset) and its section ``compare_chapter_section_name`` (scope ``compare:<slug>:<chapter>``).
    Returns ``compare_stats`` of everything written (``chapters_written``)."""
    slug = book["book"]
    mb = int(((parameters.get("thresholds") or {}).get("low_lexical_coverage") or {}).get("min_bridgeable", 3))
    sec_inputs = inputs if section_inputs is None else section_inputs
    saved = writer.scope
    try:
        if whole_book:
            writer.scope = compare_scope(slug)
            for ch in book.get("chapters") or []:
                writer.write_text(chapter_md_rel(slug, ch["chapter"]), chapter_markdown(ch, writer.open_only),
                                  "compare_chapter_md")
            payload = book_payload(book, open_only=writer.open_only, parameters=parameters, inputs=inputs)
            writer.write_json(book_json_rel(slug), payload, "compare_book_json_gz", gz=True, compact=True)
            stats = compare_stats(book, mb)
            stats["whole_book"] = True
            stats["chapters_written"] = [int(ch["chapter"]) for ch in book.get("chapters") or []]
            write_section(writer, compare_section_name(slug), stats, inputs=sec_inputs, parameters=parameters)
            return stats
        for ch in book.get("chapters") or []:
            c = int(ch["chapter"])
            writer.scope = compare_scope(slug, c)
            jrel = chapter_json_rel(slug, c)
            writer.write_text(chapter_md_rel(slug, c), chapter_markdown(ch, writer.open_only,
                                                                        jrel.rsplit("/", 1)[-1]),
                              "compare_chapter_md")
            writer.write_json(jrel, chapter_payload(book, ch, open_only=writer.open_only, parameters=parameters,
                                                    inputs=inputs), "compare_chapter_json_gz", gz=True, compact=True)
            cst = compare_stats(dict(book, chapters=[ch]), mb)
            cst["whole_book"] = False
            cst["chapters_written"] = [c]
            write_section(writer, compare_chapter_section_name(slug, c), cst, inputs=sec_inputs,
                          parameters=parameters)
        stats = compare_stats(book, mb)
        stats["whole_book"] = False
        stats["chapters_written"] = [int(ch["chapter"]) for ch in book.get("chapters") or []]
        return stats
    finally:
        writer.scope = saved


# ---------------------------------------------------------------------------------------------------
# Quotations
# ---------------------------------------------------------------------------------------------------

QUOTATIONS_JSON = "quotations/NT-OT-Quotations.json.gz"
QUOTATIONS_MD = "quotations/NT-OT-Quotations.md"


def quotations_stats(records: Sequence[Mapping[str, Any]]) -> Dict[str, Any]:
    card = Counter(r.get("cardinality") for r in records)
    sources = Counter("+".join(c.get("sources") or []) or "none" for r in records for c in r.get("candidates") or [])
    books = Counter(r["nt"]["book"] for r in records)
    formulas = Counter(f.get("kind") for r in records for x in r.get("formulas") or [] for f in x.get("formulas") or [])
    checks = Counter((s.get("numbering_check") or {}).get("outcome") or "none"
                     for r in records for c in r.get("candidates") or [] for s in c.get("swete") or [])
    in_swete = sum(1 for r in records for c in r.get("candidates") or [] if c.get("in_swete"))
    cands = [c for r in records for c in r.get("candidates") or []]
    bases = Counter(b.get("basis") or "?" for c in cands for b in c.get("analysis_bases") or [] if isinstance(b, Mapping))
    primary = Counter(((c.get("analysis") or {}).get("ot_basis") or {}).get("basis") or "?"
                      for c in cands if c.get("analysis"))
    alternatives = Counter(k for c in cands for k in (c.get("alternative_analyses") or {}))
    return {"passages": len(records), "candidates": sum(len(r.get("candidates") or []) for r in records),
            "candidates_in_swete": in_swete, "cardinality": dict(sorted(card.items())),
            "candidate_sources": dict(sorted(sources.items())), "nt_books": len(books),
            "passages_by_book": {k: books[k] for k in sorted(books, key=lambda s: book_info(s).order)},
            "formula_kinds": dict(sorted(formulas.items())), "swete_numbering_checks": dict(sorted(checks.items())),
            "analysis_bases": dict(sorted(bases.items())), "primary_analysis_basis": dict(sorted(primary.items())),
            "alternative_analyses": dict(sorted(alternatives.items()))}


def _texts_line(items: Sequence[Mapping[str, Any]]) -> str:
    parts = []
    for t in items:
        txt = t.get("text") or ("[%s]" % t.get("status"))
        parts.append("%s %s" % (_ref_text(t["ref"]), txt))
    return " ".join(parts)


#: Analysis bases of a quotation candidate in the order ``quotations`` chooses the primary one
#: (``quotations.BASES``): Swete's cited span, the n-gram channel's detected span, the numbering suggestion.
QUOTATION_BASES = ("cited", "detected", "numbering_suggestion")


def _basis_text(ob: Any, name: Optional[str] = None) -> str:
    """The analysis basis of a quotation analysis (``analysis['ot_basis']``) in words: which basis, its OT and NT
    verses, and whether it is the primary one."""
    if not isinstance(ob, Mapping):
        return "%s basis" % (name or "unnamed")
    return "%s basis%s (OT %s; NT %s)" % (ob.get("basis") or name or "unnamed",
                                         ", primary" if ob.get("primary") else "",
                                         ob.get("label") or "—", ob.get("nt_label") or "—")


def _agreement_text(a: Mapping[str, Any]) -> str:
    sa = a.get("specific_agreements") or {}
    return "LXX %s · MT %s%s%s" % (
        _num(a.get("lxx_agreement")), _num(a.get("mt_agreement")),
        ("; LXX-only lemmas: " + _lemma_list(sa.get("lxx_only") or [])) if sa.get("lxx_only") else "",
        ("; MT-only lemmas: " + _lemma_list(sa.get("mt_only") or [])) if sa.get("mt_only") else "")


def _candidate_lines(i: int, c: Mapping[str, Any]) -> List[str]:
    ot = c.get("ot") or {}
    head = "%d. **%s** (%s numbering) — sources: %s" % (i, ot.get("label"), ot.get("numbering") or "Studio Greek",
                                                       ", ".join(c.get("sources") or []) or "—")
    out = [head]
    det = c.get("detection")
    if det:
        out.append("   - detection (heuristic n-gram channel): %s NT tokens covered, best coverage %s, longest run %s"
                   % (det.get("covered"), _num(det.get("best_coverage")), det.get("longest_run")))
    for s in c.get("swete") or []:
        pr = s.get("printed") or {}
        printed = " ".join(str(pr.get(k)) for k in ("ot_book", "ot", "nt_book", "nt") if pr.get(k))
        chk = (s.get("numbering_check") or {})
        sug = chk.get("suggested")
        out.append("   - Swete %s (%s, p. %s, %s): printed “%s” → %s ⇐ %s; numbering check (heuristic): %s%s%s" % (
            s.get("row"), s.get("role"), s.get("page"), s.get("pairing"), printed, s.get("nt"), s.get("ot"),
            chk.get("outcome"), (" — suggests %s" % sug.get("label")) if sug else "",
            " (query)" if s.get("query") else ""))
    maps = []
    for m in c.get("mapping") or []:
        for sv in m.get("saints") or []:
            h, l = sv.get("hebrew") or {}, sv.get("latin") or {}
            maps.append("Saints %s → MT %s `%s`, Latin %s `%s`" % (
                _ref_text(sv["ref"]), ", ".join(_ref_text(x) for x in h.get("refs") or []) or "—", h.get("status"),
                ", ".join(_ref_text(x) for x in l.get("refs") or []) or "—", l.get("status")))
        if not m.get("saints"):
            maps.append("%s `%s` (%s)" % (m.get("label"), m.get("status"), m.get("reason")))
    if maps:
        out.append("   - mapping: " + "; ".join(maps))
    a = c.get("analysis")
    if a:
        out.append("   - agreement (statistical; never a vote) on the %s: %s" % (_basis_text(a.get("ot_basis")),
                                                                          _agreement_text(a)))
        lacking = [x for x in a.get("mt_lemmas") or [] if x.get("category") in ("neither", "lxx_only")]
        if lacking:
            out.append("   - MT lemmas with no Greek partner in the NT passage (statistical): " + _lemma_list(lacking))
        alts = c.get("alternative_analyses") or {}
        for name in sorted(alts, key=lambda k: (QUOTATION_BASES.index(k) if k in QUOTATION_BASES else 99, k)):
            alt = alts[name] or {}
            out.append("   - alternative analysis on the %s: %s" % (_basis_text(alt.get("ot_basis"), name),
                                                                    _agreement_text(alt)))
        same = [b for b in c.get("analysis_bases") or [] if isinstance(b, Mapping) and b.get("same_as")]
        for b in same:
            out.append("   - %s basis (OT %s; NT %s) = the %s basis's verses: analysed once" % (
                b.get("basis"), b.get("ot_label"), b.get("nt_label"), b.get("same_as")))
    t = c.get("texts") or {}
    if t.get("greek"):
        out.append("   - Greek OT: " + _texts_line(t["greek"]))
    for h in t.get("hebrew") or []:
        if h.get("texts"):
            out.append("   - Hebrew (MT %s): %s" % (", ".join(_ref_text(x) for x in h.get("hebrew_refs") or []),
                                                  _texts_line(h["texts"])))
    for l in t.get("latin") or []:
        if l.get("texts"):
            out.append("   - Latin (%s): %s" % (", ".join(_ref_text(x) for x in l.get("latin_refs") or []),
                                              _texts_line(l["texts"])))
    for v in t.get("latin_iuxta_hebraeos") or []:
        if v.get("text"):
            out.append("   - Latin iuxta Hebraeos (%s; %s · %s): %s" % (v.get("version_id"), v.get("licence"),
                                                                      v.get("distribution"), v.get("text")))
        elif v.get("status"):
            out.append("   - Latin iuxta Hebraeos: `%s` · %s" % (v.get("status"), v.get("reason")))
    return out


def quotations_markdown(payload: Mapping[str, Any], open_only: bool = True) -> str:
    recs = payload.get("records") or []
    st = payload.get("stats") or {}
    lines = ["# New Testament quotations of the Old Testament — Greek · Hebrew · Latin", ""]
    lines += ["> **Informational — never a vote.** Every candidate is listed; none is chosen. NT refs are Studio "
              "Greek NT numbering, OT refs Studio Greek (Swete) numbering, mapped to Saints.Bible, MT and Latin.",
              "> Candidates come from Swete's printed table (public domain) and an n-gram channel (*heuristic*, "
              "thresholds tuned on Swete's own pairs, in-sample); LXX / MT agreement goes through the lemma bridge "
              "(*statistical*). Agreement with the MT can reflect later correction toward the Hebrew."]
    lines += _banner(open_only) + [""]
    lines.append("Passages: %s · candidates: %s (in Swete: %s) · %s" % (
        st.get("passages"), st.get("candidates"), st.get("candidates_in_swete"), _generator_line()))
    lines.append("")
    lines.extend(md_table(["Cardinality", "Passages"], [[k, v] for k, v in (st.get("cardinality") or {}).items()]))
    lines.append("")
    current = None
    for r in recs:
        nt = r["nt"]
        if nt["book"] != current:
            current = nt["book"]
            lines += ["## %s" % book_info(current).title, ""]
        lines.append("### %s — %d candidate%s (%s)" % (nt.get("label"), r.get("n_candidates", 0),
                                                        "" if r.get("n_candidates") == 1 else "s", r.get("note")))
        lines.append("")
        for g in (r.get("texts") or {}).get("greek") or []:
            lines.append("> %s %s" % (_ref_text(g["ref"]), g.get("text") or ""))
        lines.append("")
        fm = ["%s %s «%s»" % (_ref_text(x["ref"]), f.get("kind"), f.get("matched"))
              for x in r.get("formulas") or [] for f in x.get("formulas") or []]
        if fm:
            lines.append("Introductory formulas (heuristic): " + "; ".join(fm))
            lines.append("")
        for i, c in enumerate(r.get("candidates") or [], 1):
            lines.extend(_candidate_lines(i, c))
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


def quotations_payload(records: Sequence[Any], *, open_only: bool, parameters: Mapping[str, Any],
                       swete: Mapping[str, Any], inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    recs = strip_volatile([r.to_dict() if hasattr(r, "to_dict") else dict(r) for r in records])
    return {"schema": SCHEMA_QUOTATIONS, "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
            "label": "NT -> OT quotation candidates (informational; never a vote; none is chosen)",
            "open_only": bool(open_only), "distribution": DISTRIBUTION_OPEN if open_only else DISTRIBUTION_LOCAL,
            "parameters": dict(parameters), "swete": dict(swete), "inputs": [dict(x) for x in inputs],
            "stats": quotations_stats(recs), "records": recs}


def write_quotations(writer: ReportWriter, records: Sequence[Any], *, parameters: Mapping[str, Any],
                     swete: Mapping[str, Any], inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    payload = quotations_payload(records, open_only=writer.open_only, parameters=parameters, swete=swete,
                                 inputs=inputs)
    writer.write_json(QUOTATIONS_JSON, payload, "quotations_json_gz", gz=True, compact=True)
    writer.write_text(QUOTATIONS_MD, quotations_markdown(payload, writer.open_only), "quotations_md")
    return payload["stats"]


# ---------------------------------------------------------------------------------------------------
# English check
# ---------------------------------------------------------------------------------------------------

def english_stats(report: Mapping[str, Any]) -> Dict[str, Any]:
    s = dict(report.get("summary") or {})
    s.pop("measured_on", None)
    s["english_distribution"] = report.get("english_distribution")
    s["english_status"] = report.get("english_status")
    s["base_difference"] = (report.get("base_difference") or {}).get("kind")
    return s


def _finding_text(f: Mapping[str, Any]) -> str:
    d = f.get("detail") or {}
    if f.get("kind") == "apparatus_translation_impact" and d.get("draft_note"):
        extra = " (singular apparatus witness)" if d.get("singular_apparatus_witness") else ""
        return str(d["draft_note"]) + extra
    if f.get("kind") == "apparatus_impact_undetermined":
        return ("lexical relation `undetermined`: resolved lemmas agree, unresolved words could hide a "
                "difference (adopted: %s; reading *%s* — %s: %s)%s" % (
                    _plain_list(d.get("unresolved_adopted") or []) or "–", d.get("reading"),
                    ", ".join(d.get("witnesses") or []) or "—",
                    _plain_list(d.get("unresolved_reading") or []) or "–",
                    (" · spelling-similar pairs (information only): %s" % ", ".join(
                        "%s/%s" % tuple(x) for x in d.get("spelling_similar") or [] if len(x) == 2))
                    if d.get("spelling_similar") else ""))
    if f.get("kind") == "number_mismatch":
        return "English only %s; Greek only %s%s" % (
            _plain_list(d.get("english_only") or []) or "–", _plain_list(d.get("greek_only") or []) or "–",
            ("; found in the apparatus: %s" % _plain_list(d.get("found_in_apparatus") or []))
            if d.get("found_in_apparatus") else "")
    if f.get("kind") == "name_unmatched":
        return "English only %s; Greek only %s" % (_plain_list(d.get("english_only") or []) or "–",
                                                    _plain_list(d.get("greek_only") or []) or "–")
    if f.get("kind") == "english_may_follow_rival_reading":
        return "rule %s; rival reading *%s* (%s)" % (d.get("rule"), d.get("reading"),
                                                      ", ".join(d.get("witnesses") or []))
    keys = [k for k in ("reason_detail", "note", "labels", "reading", "lemma") if d.get(k)]
    return "; ".join("%s: %s" % (k, d[k]) for k in keys)


def english_markdown(report: Mapping[str, Any], open_only: bool = True) -> str:
    slug = report["book"]
    b = book_info(slug)
    eng = report.get("english") or {}
    lines = ["# %s — Saints English fidelity check against the Studio Greek critical text" % b.title, ""]
    lines += ["> **Informational fidelity check — never edits, weights or votes.** Findings marked *heuristic* "
              "use the stated thresholds; *rule* findings follow fixed rules.",
              "> A difference of base (Rahlfs–Hanhart / Old Greek Daniel / NA28 against the Swete-based, "
              "Theodotion-Daniel, eclectic-NT Studio text) is labelled `base_difference`, not an error."]
    lines += _banner(open_only) + [""]
    lines.append("English source: `%s` (%s; sha256 `%s`; pinned match: %s; licence: %s; distribution: %s) · %s" % (
        eng.get("source"), eng.get("source_format"), eng.get("sha256"), eng.get("pinned_match"), eng.get("licence"),
        eng.get("distribution"), _generator_line()))
    lines.append("")
    bd = report.get("base_difference") or {}
    if bd:
        lines.append("Base: `%s` — %s" % (bd.get("kind"), bd.get("note")))
        lines.append("")
    s = report.get("summary") or {}
    lines.extend(md_table(["Count", "Value"], [[k, s.get(k)] for k in (
        "english_units", "english_units_unanchored", "english_bracketed_units", "saints_verses_checked",
        "saints_verses_with_english", "saints_verses_with_studio_greek", "groups_compared",
        "groups_content_undetermined", "rival_flags")]))
    lines.append("")
    fk = s.get("findings_by_kind") or {}
    if fk:
        lines.extend(md_table(["Finding kind", "Count"], [[k, v] for k, v in fk.items()]))
        lines.append("")
    by_kind: Dict[str, List[Mapping[str, Any]]] = {}
    for f in report.get("findings") or []:
        by_kind.setdefault(f.get("kind"), []).append(f)
    for kind in sorted(by_kind):
        lines += ["## %s (%d)" % (kind, len(by_kind[kind])), ""]
        rows = []
        for f in by_kind[kind]:
            rows.append([", ".join(_ref_text(x) for x in f.get("saints") or []) or "—",
                         ", ".join(f.get("english_labels") or []) or "—",
                         ", ".join(_ref_text(x) for x in f.get("greek_refs") or []) or "—",
                         _status(f.get("status"), f.get("reason")), f.get("method"), _finding_text(f)])
        lines.extend(md_table(["Saints", "English label", "Greek ref", "Status", "Method", "Detail"], rows))
        lines.append("")
    rules = report.get("rules") or {}
    if rules:
        lines += ["## Rules", ""] + ["- %s: %s" % (k, v) for k, v in rules.items()]
    return "\n".join(lines).rstrip("\n") + "\n"


def write_english_book(writer: ReportWriter, report: Any) -> Dict[str, Any]:
    """Write one book's English check (JSON.gz without English verse text, and Markdown).  Refused in
    open mode when the English source is local-only."""
    d = report.to_dict(include_text=False) if hasattr(report, "to_dict") else dict(report)
    dist = d.get("english_distribution")
    if writer.open_only and dist not in (DISTRIBUTION_OPEN, None):
        raise OutputRefused("the Saints English of %s is %s; it is not written to open-licence output"
                            % (d.get("book"), dist))
    d = writer.scrub(d)
    slug = d["book"]
    d["generator"] = {"name": GENERATOR, "version": GENERATOR_VERSION}
    writer.write_json(english_rel(slug, "json.gz"), d, "english_json_gz", gz=True, compact=True)
    writer.write_text(english_rel(slug, "md"), english_markdown(d, writer.open_only), "english_md")
    return english_stats(d)


# ---------------------------------------------------------------------------------------------------
# Versions
# ---------------------------------------------------------------------------------------------------

VERSIONS_JSON = "versions/versions-summary.json"
#: Fields of a TVTMS erratum (``tvtms.Erratum.to_dict()``) carried into the versions summary: the correction,
#: who verified it and the review record (reviewer, sources, the upstream anchor as printed with its file lines,
#: the corrected anchor, and what stays uncertain).
ERRATA_KEYS = ("id", "tradition", "source", "standard_was", "standard", "applied", "rows", "reason", "verified_by",
               "reviewed_by", "review_sources", "upstream_anchor", "corrected_anchor", "uncertainty")
VERSIONS_MD = "versions/VERSIONS-SUMMARY.md"


def versions_payload(registry: Any, *, open_only: bool, inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    from .versions import registry as R
    # ``source_path`` is portable (relative to the input root); ``source_label`` names the input
    records = [] if registry is None else registry.records_summary(open_only=open_only)
    tv = getattr(registry, "tvtms", None) if registry is not None else None
    if tv is None:
        from .versions import tvtms as T
        tv = T.default()
    errata = list(getattr(tv, "errata_report", []) or [])
    return {"schema": SCHEMA_VERSIONS, "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
            "label": "versional witnesses (displayed, never voting; records are never pooled)",
            "open_only": bool(open_only), "distribution": DISTRIBUTION_OPEN if open_only else DISTRIBUTION_LOCAL,
            "inputs": [dict(x) for x in inputs], "records": records,
            "tvtms": {"routes_use": R.tvtms_source() if R.tvtms_source() == "vendored" else "given file",
                      "errata": [{k: e.get(k) for k in ERRATA_KEYS}
                                 if isinstance(e, dict) else str(e) for e in errata]},
            "stats": {"records": len(records),
                      "by_classification": dict(sorted(Counter(r.get("classification") or r.get("language") or "?"
                                                               for r in records).items())),
                      "by_licence": dict(sorted(Counter(r.get("licence") or "?" for r in records).items())),
                      "by_distribution": dict(sorted(Counter(r.get("distribution") or "?" for r in records).items())),
                      "verses": sum(int(r.get("verse_count") or 0) for r in records)}}


def versions_markdown(payload: Mapping[str, Any], open_only: bool = True) -> str:
    lines = ["# Versional witnesses — summary", "",
             "> **Displayed, never voting.** Each edition is its own record (several Sefaria editions of one Targum "
             "are never pooled). Stored SWORD slot counts are slots of the KJV index, not claims of native verse "
             "coverage or omissions."]
    lines += _banner(open_only) + ["", _generator_line(), ""]
    inp = payload.get("inputs") or []
    if inp:
        lines += ["## Inputs", ""]
        lines.extend(md_table(["Input", "Status", "Path", "sha256", "Licence · distribution", "Open records" if open_only
                               else "Records"],
                              [[x.get("name"), x.get("status") or "", "`%s`" % x.get("path") if x.get("path") else "",
                                x.get("sha256") or "", "%s · %s" % (x.get("licence"), x.get("distribution"))
                                if x.get("licence") else "",
                                len(x.get("open_records" if open_only else "records") or [])
                                if ("open_records" in x or "records" in x) else ""] for x in inp]))
        lines.append("")
    recs = payload.get("records") or []
    lines += ["## Records (%d)" % len(recs), ""]
    if recs:
        lines.extend(md_table(["Id", "Title", "Language / class", "Numbering", "Licence", "Tier", "Distribution",
                               "Books", "Verses", "Empty", "Stored slots", "Licence decision"],
                              [[r.get("id"), r.get("title"), "%s / %s" % (r.get("language"), r.get("classification")),
                                r.get("numbering"), r.get("licence"), r.get("tier"), r.get("distribution"),
                                r.get("books"), r.get("verse_count"), r.get("empty_count"),
                                r.get("stored_slots") if r.get("stored_slots") is not None else "",
                                (r.get("licence_decision") or {}).get("decision")
                                or (r.get("licence_decision") or {}).get("rule") or ""] for r in recs]))
    else:
        lines.append("No version records" + (" with an open licence" if open_only else "") + " were loaded.")
    lines.append("")
    tv = payload.get("tvtms") or {}
    errata = [e for e in tv.get("errata") or [] if isinstance(e, dict)]
    lines += ["## TVTMS", "", "Routes use the %s TVTMS tables; errata applied: %d." % (
        tv.get("routes_use"), sum(1 for e in errata if e.get("applied")))]
    if errata:
        lines += ["", "Errata (each keeps the upstream anchor as printed, with its file lines, and the corrected "
                      "anchor; an uncertain anchor stays `uncertain_alignment`):", ""]
        lines.extend(md_table(["Id", "Tradition · source", "Upstream anchor (as printed)", "Corrected anchor",
                               "Applied", "Verified by", "Reviewed by", "Review sources", "Uncertainty"],
                              [[e.get("id"), "%s %s" % (e.get("tradition"), e.get("source")),
                                _upstream_anchor_text(e.get("upstream_anchor")),
                                e.get("corrected_anchor") or e.get("standard") or "",
                                "yes (%s row%s)" % (e.get("rows"), "" if e.get("rows") == 1 else "s")
                                if e.get("applied") else "no",
                                e.get("verified_by") or "", e.get("reviewed_by") or "not reviewed",
                                ", ".join(str(x) for x in e.get("review_sources") or []) or "",
                                e.get("uncertainty") or "—"] for e in errata]))
    return "\n".join(lines).rstrip("\n") + "\n"


def _upstream_anchor_text(a: Any) -> str:
    """``tvtms.Erratum.to_dict()['upstream_anchor']`` in words: the standard anchor as printed and where."""
    if not isinstance(a, Mapping):
        return str(a or "")
    where = []
    if a.get("file"):
        where.append("%s%s" % (a["file"], " @ %s" % a["commit"] if a.get("commit") else ""))
    if a.get("expanded_line") is not None:
        where.append("expanded line %s" % a["expanded_line"])
    if a.get("condensed_lines"):
        where.append("condensed lines %s" % a["condensed_lines"])
    return "%s (%s)" % (a.get("standard"), "; ".join(where)) if where else str(a.get("standard") or "")


def write_versions_summary(writer: ReportWriter, registry: Any,
                           inputs: Sequence[Mapping[str, Any]] = ()) -> Dict[str, Any]:
    payload = writer.scrub(versions_payload(registry, open_only=writer.open_only, inputs=inputs))
    writer.write_json(VERSIONS_JSON, payload, "versions_summary_json")
    writer.write_text(VERSIONS_MD, versions_markdown(payload, writer.open_only), "versions_summary_md")
    return payload["stats"]


def write_version_records(writer: ReportWriter, registry: Any) -> List[str]:
    """The version records (with text) under ``versions/records/`` (``versions import``), written by
    ``versions.registry.write_records``: one plain JSON per record, ``versions-index.json`` and the export
    marker, with the registry's isolation rules (``check_export_target``: an open export refuses a folder
    holding local-only records, a local-only export refuses an open one; stale records are removed only
    when unchanged).  Open mode writes open records only.  ``versions.registry.ExportIsolationError`` (a
    ``ValueError``) propagates; nothing is written then.  Returns the relative paths written."""
    from .versions import registry as R
    target = writer.path(VERSION_RECORDS_DIR)
    if not is_within(target, writer.out):
        raise OutputRefused("%s leaves the output folder" % VERSION_RECORDS_DIR)
    writer._ensure_begun()
    writer._flush_local_marker()               # a local run's folder is marked before the records are written
    paths = R.write_records(registry.records(open_only=False), target, open_only=writer.open_only,
                            include_text=True)
    saved, writer.scope = writer.scope, "versions-records"
    try:
        for p in paths:
            writer.register_external(p, "version_records_export")
    finally:
        writer.scope = saved
    return sorted(Path(p).resolve().relative_to(writer.out).as_posix() for p in paths)


# ---------------------------------------------------------------------------------------------------
# Bridge / lemmatizer
# ---------------------------------------------------------------------------------------------------

BRIDGE_JSON = "bridge/trilingual-bridge.json.gz"
BRIDGE_SUMMARY_JSON = "bridge/bridge-summary.json"
BRIDGE_MD = "bridge/BRIDGE-SUMMARY.md"


def bridge_payload(bridge: Any, lemmatizer: Any = None) -> Dict[str, Any]:
    stats = strip_volatile(dict(bridge.stats or {}))
    out = {"schema": SCHEMA_BRIDGE, "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
           "label": "statistical lemma bridge (co-occurrence over Saints anchors; informational, never a vote)",
           "bridge": {"params": dict(sorted((bridge.params or {}).items())), "source": bridge.source, "stats": stats,
                      "links": {name: len(bridge.links[name]) for name in sorted(bridge.links)},
                      "linked": {name: sum(1 for l in bridge.links[name] if l.linked) for name in sorted(bridge.links)}}}
    if lemmatizer is not None:
        out["lemmatizer"] = {"params": dict(sorted((lemmatizer.params or {}).items())),
                             "fingerprint": lemmatizer.fingerprint, "stats": strip_volatile(lemmatizer.stats)}
    return out


def bridge_markdown(payload: Mapping[str, Any]) -> str:
    b = payload["bridge"]
    lines = ["# Lemma bridge (statistical) — summary", "",
             "> **Statistical, informational, never a vote.** Links are learned from co-occurrence of Concordance-pack "
             "lemmas over Saints.Bible verses (G² and Dice; competitive linking).", "", _generator_line(), ""]
    rows = []
    for name in sorted(b.get("links") or {}):
        st = (b.get("stats") or {}).get(name) or {}
        rows.append([name, st.get("units"), b["links"][name], b["linked"].get(name)])
    lines.extend(md_table(["Pair", "Units (verses)", "Kept links", "1:1 linked"], rows))
    lines += ["", "Parameters: " + ", ".join("%s=%s" % (k, v) for k, v in (b.get("params") or {}).items()),
              "", "Pack manifest sha256: `%s`" % ((b.get("source") or {}).get("pack_manifest_sha256"))]
    lem = payload.get("lemmatizer")
    if lem:
        lines += ["", "## Lemmatizer (statistical)", ""]
        lines.extend(md_table(["Language", "Training verses", "Forms (by level)", "Resolved forms (by level)"],
                              [[l, v.get("training_verses"), v.get("forms"), v.get("resolved_forms")]
                               for l, v in (lem.get("stats") or {}).items()]))
        lines += ["", "Parameters: " + ", ".join("%s=%s" % (k, v) for k, v in (lem.get("params") or {}).items())]
    return "\n".join(lines).rstrip("\n") + "\n"


def write_bridge(writer: ReportWriter, bridge: Any, lemmatizer: Any = None, include_links: bool = True) -> Dict[str, Any]:
    if writer.open_only:
        for name, rec in (("bridge", getattr(bridge, "source", None)), ("lemmatizer", getattr(lemmatizer, "fingerprint", None))):
            pr = rec.get("pack_rights") if isinstance(rec, Mapping) else None
            used = [l for l, v in (pr or {}).items() if isinstance(v, Mapping) and v.get("distribution") != DISTRIBUTION_OPEN
                    and v.get("used", True)]
            if used:
                raise OutputRefused("open output: the %s was built from local-only pack stream(s) %s" % (name, ", ".join(used)))
    payload = bridge_payload(bridge, lemmatizer)
    writer.write_json(BRIDGE_SUMMARY_JSON, payload, "bridge_summary_json")
    writer.write_text(BRIDGE_MD, bridge_markdown(payload), "bridge_summary_md")
    if include_links:
        full = strip_volatile(bridge.to_dict())
        saved, writer.scope = writer.scope, "bridge-links"
        try:
            writer.write_json(BRIDGE_JSON, full, "bridge_json_gz", gz=True, compact=True)
        finally:
            writer.scope = saved
    return {"links": payload["bridge"]["links"], "linked": payload["bridge"]["linked"],
            "units": {k: (v or {}).get("units") for k, v in (payload["bridge"]["stats"] or {}).items()},
            "params": payload["bridge"]["params"],
            "lemmatizer": None if lemmatizer is None else payload["lemmatizer"]["stats"]}


# ---------------------------------------------------------------------------------------------------
# Witness manifest
# ---------------------------------------------------------------------------------------------------

WITNESS_JSON = "witnesses/witness-manifest.json"
WITNESS_MD = "witnesses/WITNESS-MANIFEST.md"


def witness_markdown(wm: Mapping[str, Any], open_only: bool = True) -> str:
    lines = ["# Witness manifest", "",
             "> Only `voting` witnesses vote in the critical texts. `apparatus-only`, `versional` and `keyed` "
             "witnesses are displayed and recorded, never voting."]
    lines += _banner(open_only) + ["", "Scope: %s · %s" % (wm.get("scope"), _generator_line()), ""]
    lines.extend(md_table(["Role", "Witnesses"], [[k, v] for k, v in (wm.get("witnesses_by_role") or {}).items()]))
    lines.append("")
    lines.extend(md_table(["Language", "Chapter files read", "Books"],
                          [[LANG_NAMES[l], (wm.get("chapters_read") or {}).get(l, 0), (wm.get("books_read") or {}).get(l, 0)]
                           for l in LANGS]))
    lines.append("")
    rows = []
    for w in wm.get("witnesses") or []:
        rows.append([w.get("role"), w.get("language"), w.get("siglum"), w.get("title"), w.get("licence"),
                     w.get("tier") if w.get("tier") is not None else "", w.get("distribution"), w.get("chapters"),
                     w.get("books"), w.get("verses_with_reading"), w.get("verses_as_apparatus_witness"),
                     w.get("apparatus_readings")])
    lines.extend(md_table(["Role", "Language", "Siglum / id", "Title", "Licence", "Tier", "Distribution",
                           "Chapters", "Books", "Verses with a reading", "Verses as apparatus witness",
                           "Apparatus readings"], rows))
    return "\n".join(lines).rstrip("\n") + "\n"


def write_witness_manifest(writer: ReportWriter, wm: Mapping[str, Any]) -> Dict[str, Any]:
    if writer.open_only and not wm.get("open_only", True):
        raise OutputRefused("a witness manifest built with open_only=False cannot go to open-licence output")
    writer.write_json(WITNESS_JSON, wm, "witness_manifest_json")
    writer.write_text(WITNESS_MD, witness_markdown(wm, writer.open_only), "witness_manifest_md")
    return {"witnesses_by_role": wm.get("witnesses_by_role"), "chapters_read": wm.get("chapters_read"),
            "books_read": wm.get("books_read"), "witnesses": len(wm.get("witnesses") or []), "scope": wm.get("scope")}


# ---------------------------------------------------------------------------------------------------
# Sections and the summary
# ---------------------------------------------------------------------------------------------------

def section_rel(name: str) -> str:
    return "%s/%s.json" % (SECTIONS_DIR, name)


def compare_section_name(slug: str) -> str:
    b = book_meta(slug)
    return "compare-%02d-%s" % (b.order, _scope_key(slug))


def compare_chapter_section_name(slug: str, chapter: int) -> str:
    return "%s-c%03d" % (compare_section_name(slug), int(chapter))


def english_section_name(slug: str) -> str:
    b = book_info(slug)
    return "english-%02d-%s" % (b.order, b.slug)


#: Fields of an input record kept in a section file (the full record, with the version records each input
#: produced, is in ``manifest.json``).
SECTION_INPUT_KEYS = ("name", "kind", "path", "status", "sha256", "files", "bytes", "scope", "format",
                      "git_blob_sha1", "pinned_commit", "source_commit", "licence", "distribution")


def compact_input(x: Mapping[str, Any]) -> Dict[str, Any]:
    return {k: x[k] for k in SECTION_INPUT_KEYS if x.get(k) is not None}


def write_section(writer: ReportWriter, name: str, data: Mapping[str, Any], *,
                  inputs: Sequence[Mapping[str, Any]] = (), parameters: Optional[Mapping[str, Any]] = None) -> Path:
    payload = {"schema": SCHEMA_SECTION, "section": name, "generator": {"name": GENERATOR, "version": GENERATOR_VERSION},
               "open_only": writer.open_only, "inputs": [compact_input(x) for x in inputs],
               "parameters": dict(parameters or {}), "data": dict(data)}
    return writer.write_json(section_rel(name), payload, "summary_section_json")


def load_sections(out: Union[str, Path], open_only: bool = True) -> Dict[str, Dict[str, Any]]:
    """Every section file of an output folder.  In open mode a section written by a local-only run is
    refused (``OutputRefused``): open and local results are never mixed in one summary."""
    d = Path(out) / SECTIONS_DIR
    out_: Dict[str, Dict[str, Any]] = {}
    if not d.is_dir():
        return out_
    for p in sorted(d.glob("*.json")):
        try:
            payload = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if payload.get("schema") != SCHEMA_SECTION:
            continue
        if open_only and not payload.get("open_only", True):
            raise OutputRefused("%s was written by a local-only run; refusing to mix it into an open summary" % p)
        out_[payload.get("section") or p.stem] = payload
    return out_


def _merge_counts(dst: Dict[str, Any], src: Mapping[str, Any]) -> None:
    for k, v in src.items():
        if isinstance(v, Mapping):
            _merge_counts(dst.setdefault(k, {}), v)
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            dst[k] = round(dst.get(k, 0) + v, 6) if isinstance(v, float) else dst.get(k, 0) + v


def _hist_quantiles(hist: Mapping[str, int], qs: Sequence[float]) -> Dict[str, Optional[float]]:
    items = sorted((float(k), int(v)) for k, v in hist.items())
    n = sum(v for _k, v in items)
    out: Dict[str, Optional[float]] = {}
    for q in qs:
        if not n:
            out[str(q)] = None
            continue
        target = max(0, min(n - 1, int(round(q / 100.0 * (n - 1)))))
        acc = 0
        val = None
        for k, v in items:
            acc += v
            if acc > target:
                val = k
                break
        out[str(q)] = val
    return out


COMPARE_COUNT_KEYS = ("source_only_rows", "status_counts", "reason_counts", "pair_status", "pair_undetermined",
                      "coverage", "signals", "pack_filing", "latin_follows", "latin_follows_undetermined_causes",
                      "numbers", "apparatus", "keyed_status", "versions", "version_records")


def aggregate_compare(sections: Mapping[str, Mapping[str, Any]]) -> Dict[str, Any]:
    """Counts of every compare section.  A book is counted once: from its whole-book section when there is
    one (its chapter sections are then ignored), else from its chapter sections (``partial`` lists those
    books with the chapters compared).  ``function_words_uncounted``: the books counted from a section that has
    apparatus units but no ``same_function_words_differ`` count (written before that count existed)."""
    whole: Dict[str, Mapping[str, Any]] = {}
    parts: Dict[str, List[Mapping[str, Any]]] = {}
    for name, s in sorted(sections.items()):
        if not name.startswith("compare-"):
            continue
        d = s.get("data") or {}
        slug = str(d.get("book"))
        if d.get("whole_book", True) and not re.search(r"-c\d{3}$", name):
            whole[slug] = d
        else:
            parts.setdefault(slug, []).append(d)
    agg: Dict[str, Any] = {"books": [], "partial": {}, "chapters": 0, "saints_verses": 0,
                           "function_words_uncounted": []}
    counts: Dict[str, Any] = {}
    order = sorted(set(whole) | set(parts), key=lambda x: (book_info(x).order if x in _known_slugs() else 999, x))
    for slug in order:
        datas = [whole[slug]] if slug in whole else parts.get(slug, [])
        agg["books"].append(slug)
        if slug not in whole:
            agg["partial"][slug] = sorted(int(c) for d in datas for c in (d.get("chapters_written") or []))
        for d in datas:
            agg["chapters"] += int(d.get("chapters") or 0)
            agg["saints_verses"] += int(d.get("saints_verses") or 0)
            _merge_counts(counts, {k: d.get(k) or {} for k in COMPARE_COUNT_KEYS})
            counts["keyed_entries"] = counts.get("keyed_entries", 0) + int(d.get("keyed_entries") or 0)
            ap = d.get("apparatus") or {}
            if ap.get("units") and SAME_FUNCTION_WORDS_DIFFER not in ap and slug not in agg["function_words_uncounted"]:
                agg["function_words_uncounted"].append(slug)
    agg.update(counts)
    return agg


def _known_slugs() -> set:
    from .refs import books as _books
    return {b.slug for b in _books()}


def _inputs_table(sections: Mapping[str, Mapping[str, Any]]) -> List[List[Any]]:
    seen: Dict[Tuple[str, Optional[str]], Dict[str, Any]] = {}
    for name, s in sorted(sections.items()):
        group = name.split("-", 1)[0]
        for x in s.get("inputs") or []:
            key = (x.get("name"), x.get("sha256"))
            rec = seen.get(key)
            if rec is None:
                rec = dict(x)
                rec["_sections"] = set()
                seen[key] = rec
            rec["_sections"].add(group)
    rows = []
    for (name, sha), x in sorted(seen.items(), key=lambda kv: (str(kv[0][0]), str(kv[0][1]))):
        extra = []
        for k in ("files", "bytes", "commit", "pinned_commit", "source_commit", "git_blob_sha1", "scope", "status"):
            if x.get(k) not in (None, ""):
                extra.append("%s %s" % (k, x[k]))
        rows.append([name, "`%s`" % x.get("path") if x.get("path") else "", "`%s`" % sha if sha else "",
                     "; ".join(extra), "%s · %s" % (x.get("licence"), x.get("distribution")),
                     ", ".join(sorted(x["_sections"]))])
    return rows


def summary_markdown(sections: Mapping[str, Mapping[str, Any]], open_only: bool = True,
                     outputs: Optional[Mapping[str, Mapping[str, int]]] = None) -> str:
    """TRILINGUAL-SUMMARY.md from the section files (measured counts only; every number says its inputs)."""
    lines = ["# Saints trilingual comparison — summary", ""]
    lines += _legend() + _banner(open_only) + [""]
    lines.append("%s Every count below was measured by this generator on the inputs listed under *Inputs* "
                 "(hashes); the run's command, times and checkout state are in `manifest.json`." % _generator_line())
    lines.append("")
    comp = aggregate_compare(sections)
    if comp["books"]:
        lines += ["## Comparison (`compare`)", ""]
        names = [b + (" (chapters %s only)" % ", ".join(str(c) for c in comp["partial"][b])
                      if b in (comp.get("partial") or {}) else "")
                 + ("" if b in _known_slugs() else " (outside the Saints.Bible canon: source-only rows)")
                 for b in comp["books"]]
        lines.append("Books: %d (%s) · Saints chapters: %d · Saints verses: %d · source-only rows: %s" % (
            len(comp["books"]), ", ".join(names), comp["chapters"], comp["saints_verses"],
            ", ".join("%s %d" % (LANG_NAMES.get(k, k), v) for k, v in (comp.get("source_only_rows") or {}).items())
            or "0"))
        lines.append("")
        lines += ["### Status per language (Saints verses)", ""]
        sc = comp.get("status_counts") or {}
        lines.extend(md_table(["Language"] + list(STATUSES) + ["total"],
                              [[LANG_NAMES[l]] + [(sc.get(l) or {}).get(s, 0) for s in STATUSES]
                               + [sum((sc.get(l) or {}).values())] for l in LANGS]))
        lines.append("")
        lines += ["### Reasons", ""]
        rows = []
        for l in LANGS:
            for s, reasons in ((comp.get("reason_counts") or {}).get(l) or {}).items():
                for r, n in reasons.items():
                    rows.append([LANG_NAMES[l], s, r, n])
        lines.extend(md_table(["Language", "Status", "Reason", "Saints verses"], rows))
        lines.append("")
        lines += ["### Pairs", ""]
        ps = comp.get("pair_status") or {}
        lines.extend(md_table(["Pair"] + list(STATUSES), [[p] + [(ps.get(p) or {}).get(s, 0) for s in STATUSES]
                                                          for p in sorted(ps)]))
        lines.append("")
        pu = comp.get("pair_undetermined") or {}
        if pu:
            lines += ["Findings left `undetermined` (not computed for the stated reason; never read as a difference), "
                      "per pair and finding, in Saints verses:", ""]
            lines.extend(md_table(["Pair", "Finding", "Saints verses"],
                                  [[p, f, n] for p in sorted(pu) for f, n in sorted(pu[p].items())]))
            lines.append("")
        nm = comp.get("numbers") or {}
        if nm:
            lines += ["Numbers (heuristic; verdict per pair and Saints verse; `differ_minor` = the only difference is "
                      "a lone idiomatic one / two, shown apart from `differ`):", ""]
            verdicts = [v for v in ("match", "sum_match", "differ_minor", "differ", "undetermined")
                        if any(v in (nm.get(p) or {}) for p in nm)]
            verdicts += sorted({v for p in nm for v in (nm.get(p) or {})} - set(verdicts))
            lines.extend(md_table(["Pair"] + verdicts, [[p] + [(nm.get(p) or {}).get(v, 0) for v in verdicts]
                                                        for p in sorted(nm)]))
            lines.append("")
        lines += ["### Lexical coverage (statistical)", "",
                  "Coverage of a pair = the smaller of the two directions' share of bridgeable content lemmas whose "
                  "bridge partner is present. *Eligible* verses have at least the stated number of bridgeable lemmas "
                  "on both sides (the population the low-coverage threshold was measured on); quantiles are read "
                  "from a histogram of values rounded to 2 decimals.", ""]
        cov = comp.get("coverage") or {}
        rows = []
        for p in sorted(cov):
            c = cov[p]
            q = _hist_quantiles(c.get("hist") or {}, (5, 25, 50, 75))
            mean = (c.get("eligible_sum") or 0) / c["eligible"] if c.get("eligible") else None
            rows.append([p, c.get("with_value"), c.get("eligible"), _num(round(mean, 4) if mean is not None else None),
                         _num(q["5"]), _num(q["25"]), _num(q["50"]), _num(q["75"])])
        lines.extend(md_table(["Pair", "Verses with a value", "Eligible", "Mean (eligible)", "p5", "p25", "p50", "p75"],
                              rows))
        lines.append("")
        lines += ["### Signals (heuristic)", ""]
        sig = comp.get("signals") or {}
        lines.extend(md_table(["Pair", "Signal", "Saints verses"],
                              [[p, s, n] for p in sorted(sig) for s, n in sorted(sig[p].items())]))
        lines.append("")
        lines += ["### Pack filing, Latin follows, apparatus, keyed entries, versions", ""]
        pf = comp.get("pack_filing") or {}
        lines.extend(md_table(["Language", "Pack filing", "Saints verses"],
                              [[LANG_NAMES.get(l, l), k, v] for l in LANGS for k, v in (pf.get(l) or {}).items()]))
        lines.append("")
        lf = comp.get("latin_follows") or {}
        lines.append("Latin follows (heuristic; verdict per Saints verse): " +
                     (" · ".join("%s %d" % (k, v) for k, v in sorted(lf.items())) or "none"))
        lfc = comp.get("latin_follows_undetermined_causes") or {}
        if lfc:
            lines.append("Latin follows `undetermined`, by language stream and cause (a verse may have several): " +
                         " · ".join("%s %d" % (k, v) for k, v in sorted(lfc.items())))
        app = dict(comp.get("apparatus") or {})
        rel = app.pop("lexical_relation", {}) or {}
        fwd = app.pop(SAME_FUNCTION_WORDS_DIFFER, None)
        lines.append("Greek apparatus units shown (Old Testament; informational, never a vote): " +
                     (" · ".join("%s %d" % (k, v) for k, v in sorted(app.items())) or "none"))
        if rel:
            counts = " · ".join("%s %d" % (k, int(rel.get(k, 0))) for k in LEXICAL_RELATIONS)
            # a section written before this count existed does not carry it: its book is named, never guessed
            uncounted = comp.get("function_words_uncounted") or []
            if fwd is not None:
                counts += " (`same` units whose function words differ: %d%s)" % (
                    int(fwd), "; not counted for %s" % ", ".join(uncounted) if uncounted else "")
            lines.append("Apparatus units by lexical relation of their readings (%s): %s"
                         % (lexical_relation_definition(), counts))
        ks = comp.get("keyed_status") or {}
        lines.append("Keyed apparatus entries shown: %d%s" % (int(comp.get("keyed_entries") or 0), (
            " (keyed file status per Saints verse: %s)" % " · ".join("%s %d" % (k, v) for k, v in sorted(ks.items())))
            if any(k != "available" for k in ks) else ""))
        vs = comp.get("versions") or {}
        lines.append("Versions (per Saints verse and family; never vote): " +
                     ("; ".join("%s: %s" % (f, ", ".join("%s %d" % (k, v) for k, v in sorted(c.items())))
                                for f, c in sorted(vs.items())) or "none"))
        lines.append("")
    if "quotations" in sections:
        q = sections["quotations"].get("data") or {}
        lines += ["## NT quotations (`quotations`)", ""]
        lines.append("Passages: %s · candidates: %s (in Swete's table: %s) · NT books: %s" % (
            q.get("passages"), q.get("candidates"), q.get("candidates_in_swete"), q.get("nt_books")))
        lines.append("")
        lines.extend(md_table(["Cardinality", "Passages"], [[k, v] for k, v in (q.get("cardinality") or {}).items()]))
        lines.append("")
        lines.extend(md_table(["Candidate sources", "Candidates"],
                              [[k, v] for k, v in (q.get("candidate_sources") or {}).items()]))
        lines.append("")
        lines.append("Swete numbering checks (heuristic): " + " · ".join(
            "%s %d" % (k, v) for k, v in (q.get("swete_numbering_checks") or {}).items()))
        lines.append("")
        if q.get("analysis_bases"):
            lines.append("Analysis bases (cited = Swete's printed span; detected = the n-gram channel's verses; "
                         "numbering_suggestion = heuristic): candidates with each basis %s · primary basis %s · "
                         "alternative analyses %s" % tuple(
                             " · ".join("%s %d" % (k, v) for k, v in (q.get(key) or {}).items()) or "none"
                             for key in ("analysis_bases", "primary_analysis_basis", "alternative_analyses")))
            lines.append("")
    eng = {name: s for name, s in sections.items() if name.startswith("english-")}
    if eng or "english" in sections:
        lines += ["## Saints English check (`english`)", ""]
        info = (sections.get("english") or {}).get("data") or {}
        if info.get("withheld"):
            lines.append("English reports withheld: %s" % info.get("withheld"))
            lines.append("")
        rows = []
        totals: Dict[str, int] = {}
        for name in sorted(eng):
            d = eng[name].get("data") or {}
            fk = d.get("findings_by_kind") or {}
            for k, v in fk.items():
                totals[k] = totals.get(k, 0) + int(v)
            rows.append([d.get("book"), d.get("english_units"), d.get("saints_verses_with_english"),
                         d.get("saints_verses_checked"), sum(int(v) for v in fk.values()), d.get("rival_flags"),
                         d.get("base_difference") or "", d.get("english_distribution")])
        if rows:
            lines.extend(md_table(["Book", "English units", "Saints verses with English", "Saints verses checked",
                                   "Findings", "Rival-reading flags (heuristic)", "Base", "English distribution"], rows))
            lines.append("")
            lines.extend(md_table(["Finding kind (all books)", "Count"], [[k, totals[k]] for k in sorted(totals)]))
            lines.append("")
    if "versions" in sections:
        v = sections["versions"].get("data") or {}
        lines += ["## Versional witnesses (`versions`)", ""]
        lines.append("Records%s: %s · verses: %s" % (" (open)" if open_only else "", v.get("records"), v.get("verses")))
        lines.append("")
        for k in ("by_classification", "by_licence", "by_distribution"):
            if v.get(k):
                lines.append("%s: %s" % (k.replace("_", " "), " · ".join("%s %d" % (a, b) for a, b in v[k].items())))
        lines.append("")
    if "bridge" in sections:
        b = sections["bridge"].get("data") or {}
        lines += ["## Lemma bridge and lemmatizer (statistical; `bridge build`)", ""]
        lines.extend(md_table(["Pair", "Units", "Kept links", "1:1 linked"],
                              [[p, (b.get("units") or {}).get(p), n, (b.get("linked") or {}).get(p)]
                               for p, n in (b.get("links") or {}).items()]))
        lines.append("")
    if "witnesses" in sections:
        w = sections["witnesses"].get("data") or {}
        lines += ["## Witness manifest (`manifest`)", ""]
        lines.append("Scope: %s · witnesses: %s · by role: %s" % (w.get("scope"), w.get("witnesses"), " · ".join(
            "%s %d" % (k, v) for k, v in (w.get("witnesses_by_role") or {}).items())))
        lines.append("")
    lines += ["## Thresholds and parameters used", ""]
    shown = set()
    for name, s in sorted(sections.items()):
        prm = s.get("parameters") or {}
        if not prm:
            continue
        key = json.dumps(prm, sort_keys=True, ensure_ascii=False)
        if key in shown:
            continue
        shown.add(key)
        groups = sorted({n.split("-", 1)[0] for n, x in sections.items()
                         if json.dumps(x.get("parameters") or {}, sort_keys=True, ensure_ascii=False) == key})
        lines.append("- %s: `%s`" % (", ".join(groups), json.dumps(prm, ensure_ascii=False, sort_keys=True)))
    lines.append("")
    lines += ["## Inputs", "", "Rolled-up sha256 = sha256 of the sorted lines `<relative path>\\t<sha256>\\t<bytes>`.", ""]
    lines.extend(md_table(["Input", "Path", "sha256", "Details", "Licence · distribution", "Used by"],
                          _inputs_table(sections)))
    lines.append("")
    if outputs:
        lines += ["## Output files of this folder (written by the runs recorded here)", ""]
        lines.extend(md_table(["Kind", "Files", "Bytes"], [[k, v["files"], v["bytes"]] for k, v in outputs.items()]))
        lines.append("")
    return "\n".join(lines).rstrip("\n") + "\n"


#: The ledger of version records ``versions export`` keeps (``versions.registry``): counted on its own.
RECORD_LEDGER_REL = "versions/record-ledger.json"


def output_sizes(out: Union[str, Path]) -> Dict[str, Dict[str, int]]:
    """Files and bytes per kind of everything in an output folder (except the summary, the manifest, the markers and
    temporary files a killed run left), by file-name pattern; deterministic when the files are."""
    root = Path(out)
    kinds: Dict[str, Dict[str, int]] = {}

    def kind_of(rel: str) -> Optional[str]:
        if rel in (SUMMARY_NAME, MANIFEST_NAME, LOCAL_MARKER, RUN_MARKER):
            return None
        if _WRITER_TEMP.fullmatch(rel.rsplit("/", 1)[-1]) is not None:
            return None
        if rel.startswith(SECTIONS_DIR + "/"):
            return "summary sections (json)"
        if rel.startswith("quotations/"):
            return "quotations (%s)" % ("json.gz" if rel.endswith(".gz") else "md")
        if rel.startswith("english/"):
            return "english (%s)" % ("json.gz" if rel.endswith(".gz") else "md")
        if rel.startswith("versions/records/"):
            return "version records (json)"
        if rel == RECORD_LEDGER_REL:
            return "record ledger (json)"
        if rel.startswith("versions/"):
            return "versions summary"
        if rel.startswith("bridge/"):
            return "bridge (%s)" % ("json.gz" if rel.endswith(".gz") else "summary")
        if rel.startswith("witnesses/"):
            return "witness manifest"
        if re.search(r"_\d+_Trilingual\.json\.gz$", rel):
            return "compare chapter json.gz"
        if rel.endswith("_Trilingual.json.gz"):
            return "compare book json.gz"
        if rel.endswith("_Trilingual.md"):
            return "compare chapter md"
        return "other"

    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        k = kind_of(rel)
        if k is None:
            continue
        d = kinds.setdefault(k, {"files": 0, "bytes": 0})
        d["files"] += 1
        d["bytes"] += p.stat().st_size
    return dict(sorted(kinds.items()))


def write_summary(writer: ReportWriter) -> Path:
    """(Re)build ``TRILINGUAL-SUMMARY.md`` from every section file of the output folder (call after
    ``ReportWriter.remove_stale``, so removed sections are not counted)."""
    sections = load_sections(writer.out, writer.open_only)
    saved, writer.scope = writer.scope, SCOPE_RUN
    try:
        text = summary_markdown(sections, writer.open_only, output_sizes(writer.out))
        return writer.write_text(SUMMARY_NAME, text, "summary_md")
    finally:
        writer.scope = saved


def write_manifest(writer: ReportWriter, manifest: Mapping[str, Any]) -> Path:
    """``manifest.json`` (the only output with timestamps); not listed in its own ``outputs``.  Labelled
    paths become their labels and any other absolute path ``<path>/<name>``
    (``versions.registry.scrub_paths``): the manifest carries portable provenance only.  Both run on every
    string (keys too) before serialising, so a JSON escape (``\\n``, ``\\"``) is never read as part of a
    path; the JSON text then gets ``writer.scrub_text`` (JSON-escape aware) once more."""
    from .versions.registry import scrub_paths

    def clean(v: Any) -> Any:
        if isinstance(v, str):
            return scrub_paths(writer.scrub_text(v))
        if isinstance(v, Mapping):
            return {(clean(k) if isinstance(k, str) else k): clean(x) for k, x in v.items()}
        if isinstance(v, (list, tuple)):
            return [clean(x) for x in v]
        return v

    writer._ensure_begun()
    text = writer.scrub_text(dumps_json(clean(dict(manifest))).decode("utf-8"), json_text=True)
    json.loads(text)                      # still JSON
    p = writer.path(MANIFEST_NAME)
    if p.exists() and MANIFEST_NAME not in writer.previous:
        raise OutputRefused("refusing to overwrite %s in %s: no run marker of this folder lists it"
                            % (MANIFEST_NAME, writer.out))
    p.parent.mkdir(parents=True, exist_ok=True)
    _write_file(p, text.encode("utf-8"))
    return p


__all__ = [
    "SCHEMA_BOOK", "SCHEMA_CHAPTER", "SCHEMA_QUOTATIONS", "SCHEMA_SECTION", "SCHEMA_VERSIONS", "SCHEMA_BRIDGE", "SUMMARY_NAME",
    "MANIFEST_NAME", "LOCAL_MARKER", "SECTIONS_DIR", "OutputRefused", "protected_dirs", "check_output_dir",
    "git_work_tree", "CACHE_MARKER", "CACHE_MARKER_SCHEMA", "mark_cache_dir",
    "PROTECTED_NAME_PATTERNS", "protected_name", "fs_within", "check_mode_isolation", "VERSIONS_EXPORT_MARKER",
    "OS_ARTEFACT_NAMES", "is_os_artefact", "unsafe_marker_path", "TEXT_PRODUCT_SUFFIXES", "digest_matches",
    "dumps_json", "gzip_bytes", "strip_volatile", "ReportWriter", "md_cell", "md_table", "book_dir",
    "chapter_md_rel", "book_json_rel", "english_rel", "verse_markdown", "source_only_markdown",
    "chapter_markdown", "compare_stats", "book_payload", "write_compare_book", "QUOTATIONS_JSON",
    "QUOTATIONS_MD", "quotations_stats", "quotations_markdown", "quotations_payload", "write_quotations",
    "english_stats", "english_markdown", "write_english_book", "VERSIONS_JSON", "VERSIONS_MD",
    "versions_payload", "versions_markdown", "write_versions_summary", "write_version_records", "BRIDGE_JSON",
    "BRIDGE_SUMMARY_JSON", "BRIDGE_MD", "bridge_payload", "bridge_markdown", "write_bridge", "WITNESS_JSON",
    "WITNESS_MD", "witness_markdown", "write_witness_manifest", "section_rel", "compare_section_name",
    "english_section_name", "SECTION_INPUT_KEYS", "compact_input", "write_section", "load_sections", "aggregate_compare", "summary_markdown",
    "output_sizes", "RECORD_LEDGER_REL", "write_summary", "write_manifest",
    "RUN_MARKER", "RUN_MARKER_SCHEMA", "SCOPE_RUN", "VERSION_RECORDS_DIR", "is_product_rel", "product_files",
    "read_run_marker", "scope_matches", "chapter_json_rel", "compare_scope", "compare_claims", "chapter_payload",
    "compare_chapter_section_name", "COMPARE_COUNT_KEYS", "LEXICAL_RELATIONS", "unit_lexical_relation",
    "NUMBER_VERDICT_TEXT",
]
