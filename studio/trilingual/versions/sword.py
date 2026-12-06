"""Stdlib reader for SWORD Bible modules (``zText``, ``zText4``, ``RawText``, ``RawText4``).

A CrossWire module is a ``mods.d/<name>.conf`` plus data files under the conf's ``DataPath``; the
reader takes either the distribution ZIP (``rawzip/<Module>.zip``) or an extracted directory that
contains ``mods.d``.  Nothing is ever written: the module is read in place.

File layout (measured on the real modules, see ``tests/test_trilingual_versions.py``)
------------------------------------------------------------------------------
``zText`` keeps, per testament (``ot`` / ``nt``):

* ``<t>.bzs`` - one 12-byte record per compressed block: ``u32 offset, u32 compressed size,
  u32 uncompressed size`` (little-endian) into ``<t>.bzz``;
* ``<t>.bzz`` - the blocks, each compressed with ``CompressType`` (ZIP = zlib; BZIP2 and XZ are read
  with ``bz2`` / ``lzma``; LZSS is refused);
* ``<t>.bzv`` - one 10-byte record per slot: ``u32 block, u32 offset in the uncompressed block,
  u16 size`` (``zText4``: the size is a u32, 12-byte records).

``RawText`` keeps ``<t>`` (plain text) and ``<t>.vss`` with 6-byte records ``u32 offset, u16 size``
(``RawText4``: 8 bytes, ``u32 offset, u32 size``).

Slot numbers come from the versification (``sword_versification``): module heading 0, testament heading
1, then book heading, chapter heading, verses.  Real modules are not always complete:
``Vulgate_HebPs`` v1.1 has 24,114 OT index records, one short of the 24,115 of a full KJV OT table, so
the reader treats a slot past the end of an index as empty (``missing_index_records`` says how many).
``Peshitta`` v2.0 ships an OT index but 0-byte ``ot.bzs`` / ``ot.bzz``: the OT is reported as
``empty_files`` (no data), not as a testament whose verses are all blank.

Text
----
``SwordVerse.raw`` keeps the slot exactly as stored (decoded with the conf's ``Encoding``; SWORD's
default when the key is absent is Latin-1).  ``SwordVerse.text`` is plain text: notes and non-canonical
(editorial) headings removed, every other tag dropped with its content kept, entities decoded, spaces
collapsed.  Some modules built from older import formats keep verses that their KJV slot table cannot
hold inside the last slot of the chapter as ``[ (Psalms 9:21) ... ]``: ``split_overflow`` separates
those into ``SwordVerse.overflow`` under the number the module itself prints, and ``head_text`` is the
slot's own verse.

Integrity
---------
When a ZIP is opened its SHA-256 is computed.  If an expected hash is given, or the module is one of
``KNOWN_ZIP_SHA256``, a mismatch raises ``ChecksumMismatch`` unless ``force=True`` (then the mismatch
is recorded in ``warnings`` and ``sha256_verified`` is False).
"""

from __future__ import annotations

import bz2
import hashlib
import html
import lzma
import os
import re
import struct
import zipfile
import zlib
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from typing import Dict, Iterator, List, Optional, Tuple

from . import sword_versification as v11n_mod

#: SHA-256 of CrossWire distribution ZIPs this layer has been checked against (module name, lower case).
#: Vulgate_HebPs v1.1 and Peshitta v2.0 as downloaded from
#: https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/<Module>.zip (4 Dec 2026).
KNOWN_ZIP_SHA256: Dict[str, str] = {
    "vulgate_hebps": "29b660834be26864e7b9249e5ee498f72103ffe75e2a735aeff5262f8c021db5",
    "peshitta": "badce0aa0a9b70a9c81891ed48d5a9e86de1e24d12ad4ad378e060e03cabc7b9",
}

_DRIVERS = {
    # driver: (compressed?, index record size, size field format)
    "ztext": (True, 10, "<IIH"),
    "ztext4": (True, 12, "<III"),
    "rawtext": (False, 6, "<IH"),
    "rawtext4": (False, 8, "<II"),
}

TESTAMENT_PRESENT = "present"
TESTAMENT_EMPTY_FILES = "empty_files"   # files exist but hold no data (Peshitta OT)
TESTAMENT_ABSENT = "absent"             # no files for this testament


class SwordError(Exception):
    """A SWORD module could not be read."""


class UnsupportedModule(SwordError):
    """The module uses a driver, compression or encryption this reader does not handle."""


class ChecksumMismatch(SwordError):
    """The ZIP's SHA-256 differs from the expected one (pass ``force=True`` to read it anyway)."""


# ---------------------------------------------------------------------------------------------------
# .conf
# ---------------------------------------------------------------------------------------------------

@dataclass
class SwordConf:
    """The parts of a module ``.conf`` this layer uses; ``raw`` keeps every key (repeated keys as lists)."""

    name: str
    data_path: str
    mod_drv: str
    compress_type: str = ""
    block_type: str = ""
    encoding: str = ""
    source_type: str = ""
    versification: str = "KJV"              # normalised; SWORD's default is KJV
    versification_declared: Optional[str] = None
    license: str = ""
    version: str = ""
    about: str = ""
    text_source: str = ""
    lang: str = ""
    description: str = ""
    cipher_key: Optional[str] = None
    raw: Dict[str, List[str]] = field(default_factory=dict)

    @property
    def about_plain(self) -> str:
        """``About`` with its RTF escapes (``\\par``, ``\\qc`` ...) turned into plain text."""
        s = self.about.replace("\\par", "\n").replace("\\pard", "")
        s = re.sub(r"\\[a-z]+\d*\s?", "", s)
        return re.sub(r"[ \t]+", " ", s).strip()


def parse_conf(text: str) -> SwordConf:
    """Parse a SWORD ``.conf``.  Lines ending in a backslash continue on the next line; repeated keys
    are kept in order.  Raises ``SwordError`` when the ``[Name]`` header or ``DataPath`` is missing."""
    text = text.lstrip("\ufeff")
    lines = text.splitlines()
    name = None
    raw: Dict[str, List[str]] = {}
    key, buf = None, []

    def flush():
        if key is not None:
            raw.setdefault(key, []).append("\n".join(buf).strip())

    for line in lines:
        if key is not None and buf and buf[-1].endswith("\\"):
            buf[-1] = buf[-1][:-1]
            buf.append(line)
            continue
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        m = re.match(r"^\[(.+)\]$", s)
        if m and name is None:
            name = m.group(1).strip()
            continue
        if "=" in s:
            flush()
            k, v = s.split("=", 1)
            key, buf = k.strip(), [v]
    flush()
    if not name:
        raise SwordError("conf has no [ModuleName] header")

    def one(k: str, default: str = "") -> str:
        for kk, vals in raw.items():
            if kk.lower() == k.lower() and vals:
                return vals[0].strip()
        return default

    data_path = one("DataPath")
    if not data_path:
        raise SwordError("conf of %s has no DataPath" % name)
    declared = one("Versification") or None
    try:
        v11n = v11n_mod.normalise_name(declared)
    except KeyError:
        v11n = declared or "KJV"  # kept as declared; SwordModule refuses it if it has no table
    cipher = one("CipherKey") if any(k.lower() == "cipherkey" for k in raw) else None
    return SwordConf(
        name=name, data_path=data_path, mod_drv=one("ModDrv"), compress_type=one("CompressType"),
        block_type=one("BlockType"), encoding=one("Encoding"), source_type=one("SourceType"),
        versification=v11n, versification_declared=declared, license=one("DistributionLicense"),
        version=one("Version"), about=one("About"), text_source=one("TextSource"), lang=one("Lang"),
        description=one("Description"), cipher_key=cipher, raw=raw,
    )



#: ``.conf`` keys whose text states the rights besides ``DistributionLicense``: a restriction closes the module,
#: and so does a note stating the status as unknown / uncertain ('DistributionNotes=unknown').
CONF_RIGHTS_NOTE_KEYS = ("DistributionNotes", "Copyright", "ShortCopyright", "CopyrightNotes",
                         "CopyrightContactNotes", "DistributionLicenseNotes", "CopyrightHolder", "CopyrightDate",
                         "CopyrightContactName", "CopyrightContactAddress", "CopyrightContactEmail")
#: Technical ``.conf`` keys never read as rights text (a ``Lang=nd`` is Ndebele, not NoDerivatives).
CONF_TECHNICAL_KEYS = ("ModDrv", "DataPath", "CompressType", "BlockType", "Encoding", "SourceType", "Lang",
                       "Versification", "Direction", "Font", "InstallSize", "MinimumVersion", "SwordVersionDate",
                       "Version", "GlobalOptionFilter", "Feature", "OSISVersion", "CaseSensitiveKeys",
                       "KeyType", "DisplayLevel", "PreferredCSSXHTML", "LCSH", "Scope")


def conf_rights_labels(conf: "SwordConf") -> List[Dict[str, object]]:
    """Licence labels of a module's ``.conf`` beyond the first ``DistributionLicense``: every further
    ``DistributionLicense`` value (a repeated key; evidence like the first), and each rights note
    (``CONF_RIGHTS_NOTE_KEYS``) whose text carries an explicit restriction or an open licence with a negation or
    condition (``exports.licence_verdict`` 'restricted': 'non-commercial use only', 'Copyright 2001 ...',
    'Permission to distribute granted to ...') as a restriction-only label.  A note never opens a module, and a
    note without a restriction (a Copyright line saying 'Public Domain', a plain history note) adds nothing.
    Every other non-technical key (``About``, ``TextSource``, ``ShortPromo``, ``Description``, ``History_*``
    ..., not ``CONF_TECHNICAL_KEYS``) is free text: it closes the module when it states an explicit restriction
    (``exports.explicit_restriction``: 'About=Licensed CC BY-NC-SA 4.0', 'ShortPromo=Non-commercial use only').
    A rights note (``CONF_RIGHTS_NOTE_KEYS``) that states the status as unknown or uncertain
    ('DistributionNotes=unknown') closes it too."""
    from ..exports import LICENCE_RESTRICTED, explicit_restriction, licence_uncertain, licence_verdict
    out: List[Dict[str, object]] = []
    first_used = False
    note_keys = {k.lower() for k in CONF_RIGHTS_NOTE_KEYS}
    technical = {k.lower() for k in CONF_TECHNICAL_KEYS}
    for kk, vals in conf.raw.items():
        low = kk.lower()
        if low in technical:
            continue
        for v in vals:
            v = (v or "").strip()
            if not v:
                continue
            if low == "distributionlicense":
                if not first_used and v == (conf.license or "").strip():
                    first_used = True
                    continue
                out.append({"source": "module .conf %s (repeated key)" % kk, "licence": v, "evidence": True})
            elif (licence_verdict(v)[0] == LICENCE_RESTRICTED) if low in note_keys else bool(explicit_restriction(v)):
                out.append({"source": "module .conf %s (restriction only)" % kk, "licence": v, "evidence": False})
            elif low in note_keys and licence_uncertain(v):
                out.append({"source": "module .conf %s (status stated as uncertain; restriction only)" % kk,
                            "licence": "unknown (%s)" % v[:200], "evidence": False})
    return out

# ---------------------------------------------------------------------------------------------------
# Markup
# ---------------------------------------------------------------------------------------------------

_NOTE_RE = re.compile(r"<note\b[^>]*?(?:/>|>.*?</note\s*>)", re.S | re.I)
_GBF_NOTE_RE = re.compile(r"<RF>.*?<Rf>", re.S)
_TITLE_RE = re.compile(r"<title\b([^>]*)>(.*?)</title\s*>", re.S | re.I)
_BREAK_RE = re.compile(r"<(?:lb|br|p|/p|l|/l|lg|/lg|div|/div)\b[^>]*>", re.I)
_TAG_RE = re.compile(r"<[^<>]*>")
_SPACE_RE = re.compile(r"\s+")


def strip_markup(raw: str, source_type: str = "") -> str:
    """Plain text of a slot.  Removes notes (OSIS/ThML ``<note>``, GBF ``<RF>..<Rf>``) and titles that
    are not marked ``canonical="true"`` (editorial section headings), keeps the text of every other
    element, decodes entities and collapses whitespace.  ``source_type`` (OSIS, ThML, GBF, TEI or empty)
    only decides whether GBF notes are looked for; the rest is the same for all formats."""
    if not raw:
        return ""
    s = _NOTE_RE.sub(" ", raw)
    if source_type.upper() == "GBF" or "<RF>" in s:
        s = _GBF_NOTE_RE.sub(" ", s)

    def title(m: re.Match) -> str:
        attrs = m.group(1)
        if re.search(r'canonical\s*=\s*"true"', attrs, re.I):
            return " " + m.group(2) + " "
        return " "

    s = _TITLE_RE.sub(title, s)
    s = _BREAK_RE.sub(" ", s)
    s = _TAG_RE.sub("", s)
    s = html.unescape(s)
    return _SPACE_RE.sub(" ", s).strip()


_OVERFLOW_RE = re.compile(r"\[\s*\(\s*(?P<book>[^()\[\]]*?[A-Za-z][^()\[\]]*?)\s+(?P<c>\d+)\s*:\s*(?P<v>\d+)\s*\)\s*"
                          r"(?P<t>[^\[\]]*?)\s*\]")


def split_overflow(text: str, book_slug: Optional[str] = None) -> Tuple[str, List[Tuple[int, int, str]]]:
    """Split ``[ (Psalms 9:21) ... ]`` overflow blocks out of a slot's plain text.

    Returns ``(head, [(chapter, verse, text), ...])``.  When ``book_slug`` is given, a block is only
    taken if its book name resolves (English naming) to that slug; others stay in ``head``."""
    out: List[Tuple[int, int, str]] = []

    def take(m: re.Match) -> str:
        if book_slug is not None:
            try:
                slug = v11n_mod.slug_for_book_name(m.group("book"), "english")
            except ValueError:
                return m.group(0)
            if slug != book_slug:
                return m.group(0)
        out.append((int(m.group("c")), int(m.group("v")), _SPACE_RE.sub(" ", m.group("t")).strip()))
        return " "

    head = _OVERFLOW_RE.sub(take, text)
    return _SPACE_RE.sub(" ", head).strip(), out


# ---------------------------------------------------------------------------------------------------
# File access (ZIP or directory)
# ---------------------------------------------------------------------------------------------------

class _Files:
    """Read-only access to the files of a module root (ZIP member names or directory paths)."""

    def __init__(self, path: Path):
        self.path = path
        self.is_zip = path.is_file()
        if self.is_zip:
            if not zipfile.is_zipfile(path):
                raise SwordError("%s is neither a directory nor a ZIP file" % path)
            self._zip = zipfile.ZipFile(path)
            self._names = {PurePosixPath(n).as_posix(): n for n in self._zip.namelist() if not n.endswith("/")}
        elif path.is_dir():
            self._zip = None
            self._names = {}
            for root, _dirs, files in os.walk(path):
                for f in files:
                    full = Path(root) / f
                    self._names[full.relative_to(path).as_posix()] = str(full)
        else:
            raise SwordError("%s does not exist" % path)

    def names(self) -> List[str]:
        return sorted(self._names)

    def exists(self, rel: str) -> bool:
        return self._norm(rel) in self._names

    def _norm(self, rel: str) -> str:
        return PurePosixPath(re.sub(r"^\./", "", rel.replace("\\", "/"))).as_posix()

    def size(self, rel: str) -> int:
        key = self._norm(rel)
        if key not in self._names:
            return -1
        if self._zip is not None:
            return self._zip.getinfo(self._names[key]).file_size
        return os.path.getsize(self._names[key])

    def read(self, rel: str) -> Optional[bytes]:
        key = self._norm(rel)
        if key not in self._names:
            return None
        if self._zip is not None:
            return self._zip.read(self._names[key])
        with open(self._names[key], "rb") as fh:
            return fh.read()

    def close(self) -> None:
        if self._zip is not None:
            self._zip.close()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------------------------------------------------------------------------------------------------
# Module
# ---------------------------------------------------------------------------------------------------

@dataclass
class SwordVerse:
    """One verse slot as stored.  ``overflow``: verses the module packed into this slot under their own
    number (``[ (Psalms 9:21) ... ]``); ``head_text`` is the slot's own verse without them."""

    osis: str
    chapter: int
    verse: int
    testament: str
    slot: int
    raw: str
    text: str
    head_text: str
    overflow: List[Tuple[int, int, str]] = field(default_factory=list)

    @property
    def empty(self) -> bool:
        return not self.text


@dataclass
class _Testament:
    status: str
    index: bytes = b""
    data: bytes = b""            # RawText: the text file
    blocks: List[Tuple[int, int, int]] = field(default_factory=list)  # zText: (offset, csize, usize)
    compressed: bytes = b""      # zText: the .bzz file


class SwordModule:
    """A SWORD Bible module opened read-only.  Use ``SwordModule.open(path)``."""

    def __init__(self, path: Path, files: _Files, root: str, conf: SwordConf, sha256: Optional[str],
                 sha256_expected: Optional[str], sha256_verified: Optional[bool], warnings: List[str]):
        self.path = path
        self._files = files
        self.root = root
        self.conf = conf
        self.sha256 = sha256
        self.sha256_expected = sha256_expected
        self.sha256_verified = sha256_verified
        self.warnings = warnings
        drv = conf.mod_drv.lower()
        if drv not in _DRIVERS:
            raise UnsupportedModule("%s: ModDrv=%s is not a Bible text driver this reader handles (%s)"
                                    % (conf.name, conf.mod_drv, ", ".join(sorted(_DRIVERS))))
        if conf.cipher_key is not None:
            raise UnsupportedModule("%s is an encrypted (locked) module" % conf.name)
        self.compressed, self._rec_size, self._rec_fmt = _DRIVERS[drv]
        comp = conf.compress_type.upper()
        if self.compressed and comp not in ("", "ZIP", "BZIP2", "XZ"):
            raise UnsupportedModule("%s: CompressType=%s is not supported" % (conf.name, conf.compress_type))
        self._decompress = {"": zlib.decompress, "ZIP": zlib.decompress, "BZIP2": bz2.decompress,
                            "XZ": lzma.decompress}.get(comp, zlib.decompress)
        try:
            self.v11n = v11n_mod.get(conf.versification)
        except KeyError:
            raise UnsupportedModule("%s: Versification=%s has no vendored table (have %s)"
                                    % (conf.name, conf.versification, ", ".join(v11n_mod.SUPPORTED)))
        enc = conf.encoding.strip().upper().replace("-", "")
        self.text_encoding = "utf-8" if enc == "UTF8" else ("utf-16-le" if enc == "UTF16" else "latin-1")
        self._testaments: Dict[str, _Testament] = {t: self._load_testament(t) for t in v11n_mod.TESTAMENTS}
        self._block_cache: Dict[Tuple[str, int], bytes] = {}
        self.decode_errors = 0

    # -- opening ------------------------------------------------------------------------------------

    @classmethod
    def open(cls, path, module: Optional[str] = None, expected_sha256: Optional[str] = None,
             force: bool = False) -> "SwordModule":
        """Open a module from a ZIP or a directory holding ``mods.d``.

        ``module``: which module, when the ZIP/directory holds several confs (case-insensitive name).
        ``expected_sha256``: required hash of the ZIP (default: ``KNOWN_ZIP_SHA256`` for the module).
        ``force``: read a ZIP whose hash does not match (recorded in ``warnings``)."""
        path = Path(path)
        files = _Files(path)
        warnings: List[str] = []
        confs = [n for n in files.names() if re.search(r"(^|/)mods\.d/[^/]+\.conf$", n, re.I)]
        if not confs:
            files.close()
            raise SwordError("%s holds no mods.d/*.conf" % path)
        parsed = []
        for n in confs:
            data = files.read(n) or b""
            try:
                conf = parse_conf(data.decode("utf-8"))
            except UnicodeDecodeError:
                conf = parse_conf(data.decode("latin-1"))
            root = n[: n.lower().rfind("mods.d/")]
            parsed.append((conf, root))
        if module is not None:
            parsed = [p for p in parsed if p[0].name.lower() == module.lower()]
            if not parsed:
                files.close()
                raise SwordError("module %s not found in %s" % (module, path))
        if len(parsed) > 1:
            files.close()
            raise SwordError("%s holds several modules (%s); name one"
                             % (path, ", ".join(p[0].name for p in parsed)))
        conf, root = parsed[0]
        sha = expected = None
        verified: Optional[bool] = None
        if files.is_zip:
            sha = sha256_file(path)
            expected = (expected_sha256 or KNOWN_ZIP_SHA256.get(conf.name.lower()) or None)
            if expected:
                verified = sha.lower() == expected.lower()
                if not verified:
                    msg = ("%s: SHA-256 %s differs from the expected %s" % (path.name, sha, expected))
                    if not force:
                        files.close()
                        raise ChecksumMismatch(msg + " (use force to read it anyway)")
                    warnings.append(msg + " - read anyway (force)")
        elif expected_sha256:
            warnings.append("expected_sha256 ignored: %s is a directory, not a ZIP" % Path(path).name)
        return cls(path, files, root, conf, sha, expected, verified, warnings)

    def close(self) -> None:
        self._files.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    # -- testaments ---------------------------------------------------------------------------------

    def _rel(self, name: str) -> str:
        dp = re.sub(r"^\./", "", self.conf.data_path.replace("\\", "/"))
        if not dp.endswith("/"):
            dp += "/"
        return self.root + dp + name

    def _load_testament(self, t: str) -> _Testament:
        if self.compressed:
            idx, bzs, bzz = (self._files.read(self._rel(t + ext)) for ext in (".bzv", ".bzs", ".bzz"))
            if idx is None and bzs is None and bzz is None:
                return _Testament(TESTAMENT_ABSENT)
            if not idx or not bzs or not bzz:
                return _Testament(TESTAMENT_EMPTY_FILES, index=idx or b"")
            if len(bzs) % 12:
                self.warnings.append("%s.bzs size %d is not a multiple of 12" % (t, len(bzs)))
            blocks = [struct.unpack_from("<III", bzs, i) for i in range(0, len(bzs) - len(bzs) % 12, 12)]
            return _Testament(TESTAMENT_PRESENT, index=idx, blocks=blocks, compressed=bzz)
        idx, data = self._files.read(self._rel(t + ".vss")), self._files.read(self._rel(t))
        if idx is None and data is None:
            return _Testament(TESTAMENT_ABSENT)
        if not idx or not data:
            return _Testament(TESTAMENT_EMPTY_FILES, index=idx or b"")
        return _Testament(TESTAMENT_PRESENT, index=idx, data=data)

    def testament_status(self, testament: str) -> str:
        """'present', 'empty_files' (files exist but are 0 bytes, e.g. Peshitta OT) or 'absent'."""
        return self._testaments[testament].status

    def index_length(self, testament: str) -> int:
        """Number of index records in a testament's index file."""
        return len(self._testaments[testament].index) // self._rec_size

    def missing_index_records(self, testament: str) -> int:
        """How many records a present testament's index lacks against the full versification table
        (Vulgate_HebPs OT: 1).  Those slots read as empty."""
        if self._testaments[testament].status != TESTAMENT_PRESENT:
            return 0
        return max(0, self.v11n.index_size(testament) - self.index_length(testament))

    # -- slots --------------------------------------------------------------------------------------

    def _block(self, t: str, b: int) -> bytes:
        key = (t, b)
        if key not in self._block_cache:
            tt = self._testaments[t]
            if b >= len(tt.blocks):
                self.warnings.append("%s slot points at block %d of %d" % (t, b, len(tt.blocks)))
                self._block_cache[key] = b""
            else:
                off, csize, usize = tt.blocks[b]
                data = self._decompress(tt.compressed[off:off + csize])
                if len(data) != usize:
                    self.warnings.append("%s block %d: %d bytes, .bzs says %d" % (t, b, len(data), usize))
                self._block_cache[key] = data
        return self._block_cache[key]

    def raw_slot_bytes(self, testament: str, slot: int) -> bytes:
        """Bytes of one index slot (empty for empty slots, absent testaments and slots past a short index)."""
        tt = self._testaments[testament]
        if tt.status != TESTAMENT_PRESENT:
            return b""
        start = slot * self._rec_size
        if slot < 0 or start + self._rec_size > len(tt.index):
            return b""
        rec = struct.unpack_from(self._rec_fmt, tt.index, start)
        if self.compressed:
            block, off, size = rec
            if size == 0:
                return b""
            return self._block(testament, block)[off:off + size]
        off, size = rec
        return tt.data[off:off + size] if size else b""

    def _decode(self, data: bytes) -> str:
        if not data:
            return ""
        try:
            return data.decode(self.text_encoding)
        except UnicodeDecodeError:
            self.decode_errors += 1
            return data.decode(self.text_encoding, errors="replace")

    def slot_raw(self, osis: str, chapter: int, verse: int) -> str:
        """Decoded raw content of a slot ('' when empty).  ``verse=0``: chapter heading; ``chapter=0``:
        book heading.  ``KeyError`` when the versification has no such reference."""
        t, idx = self.v11n.slot(osis, chapter, verse)
        return self._decode(self.raw_slot_bytes(t, idx))

    def verse(self, osis: str, chapter: int, verse: int) -> SwordVerse:
        t, idx = self.v11n.slot(osis, chapter, verse)
        raw = self._decode(self.raw_slot_bytes(t, idx))
        return self._make_verse(osis, chapter, verse, t, idx, raw)

    def _make_verse(self, osis: str, c: int, v: int, t: str, idx: int, raw: str) -> SwordVerse:
        text = strip_markup(raw, self.conf.source_type)
        head, overflow = (text, [])
        if "[" in text:
            head, overflow = split_overflow(text, v11n_mod.osis_to_slug(osis))
        return SwordVerse(osis, c, v, t, idx, raw, text, head, overflow)

    def iter_verses(self, testament: Optional[str] = None, include_empty: bool = False) -> Iterator[SwordVerse]:
        """Every verse slot in versification order (headings excluded)."""
        for t in ([testament] if testament else list(v11n_mod.TESTAMENTS)):
            if self._testaments[t].status != TESTAMENT_PRESENT:
                continue
            for osis, c, v, idx in self.v11n.iter_slots(t):
                if v == 0:
                    continue
                raw = self._decode(self.raw_slot_bytes(t, idx))
                if not raw and not include_empty:
                    continue
                yield self._make_verse(osis, c, v, t, idx, raw)

    def headings(self, testament: Optional[str] = None) -> Iterator[Tuple[str, int, str]]:
        """(osis, chapter, raw) of every non-empty book (chapter 0) or chapter heading slot."""
        for t in ([testament] if testament else list(v11n_mod.TESTAMENTS)):
            if self._testaments[t].status != TESTAMENT_PRESENT:
                continue
            for osis, c, v, idx in self.v11n.iter_slots(t):
                if v == 0:
                    raw = self._decode(self.raw_slot_bytes(t, idx))
                    if raw:
                        yield osis, c, raw

    def nonempty_verse_slots(self, testament: Optional[str] = None) -> Dict[str, int]:
        """{osis: number of verse slots holding any text} (a stored-slot count, not a claim about which
        verses the source has: overflow blocks are not counted separately)."""
        out: Dict[str, int] = {}
        for sv in self.iter_verses(testament):
            if sv.text:
                out[sv.osis] = out.get(sv.osis, 0) + 1
        return out


# ---------------------------------------------------------------------------------------------------
# Version record
# ---------------------------------------------------------------------------------------------------

CROSSWIRE_RAWZIP_URL = "https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/%s.zip"


def _split_inline(text: str, number: int) -> Optional[Tuple[str, str]]:
    """Split a slot's text at a standalone inline verse number (``... ܀ 50 ...``)."""
    m = re.search(r"(?<![\w\d])%d(?![\w\d])" % number, text)
    if not m:
        return None
    before, after = text[: m.start()].strip(), text[m.end():].strip()
    if not before or not after:
        return None
    return before, after


def heading_text(raw: str) -> str:
    """Plain text of a heading slot: notes removed, every tag dropped with its content kept (unlike
    ``strip_markup``, editorial ``<title>`` text is kept here, since a heading slot holds nothing else)."""
    s = _NOTE_RE.sub(" ", raw or "")
    s = _TAG_RE.sub(" ", s)
    return _SPACE_RE.sub(" ", html.unescape(s)).strip()


def load_record(path, module: Optional[str] = None, expected_sha256: Optional[str] = None, force: bool = False,
                profile: Optional[dict] = None, apply_profile: bool = True, numbering: Optional[str] = None,
                licence: Optional[str] = None, tier: Optional[int] = None, record_id: Optional[str] = None,
                title: Optional[str] = None, accept_crosswire_pd_label: Optional[bool] = None):
    """Read a SWORD module into a ``registry.VersionRecord`` (one record per module).

    Verse slots become native verses under the slot's reference; overflow blocks become native verses
    under the number the module prints; empty slots are kept in ``empty_refs``.  Books with no text at
    all (e.g. every OT book of the Peshitta, whose OT files are 0 bytes) are not in ``books``, so their
    lookups are ``missing_data``.  ``KNOWN_MODULES`` (registry) supplies the measured profile of known
    modules (content numbering, curated slot overrides, inline splits); ``profile`` adds/overrides keys.

    Rights are decided from the module's *identity* only, never from a numbering profile
    (``apply_profile`` / ``profile`` change numbering, overrides and splits, not the distribution): the
    module's ``.conf`` licence label is the evidence, ``licence`` (caller) can only restrict (the most
    restrictive label wins, ``registry.decide_rights``), and a known module recorded in
    ``registry.KNOWN_MODULE_RIGHTS`` (by module name, or by the pinned ZIP sha256 of ``KNOWN_ZIP_SHA256``)
    keeps its rights whatever profile is used.  Vulgate_HebPs (labelled Public Domain, but the text is the
    Stuttgart Vulgate, Tier 5 for the project) is ``local_only`` at that tier unless the owner opts in:
    ``accept_crosswire_pd_label=True``, or (when the argument is None) the environment variable
    ``CTS_TRILINGUAL_HEBPS_ACCEPT_PD=1``.  Opted in, the module's own label goes through the licence gate as
    usual.  A caller ``profile`` may add a ``restricted_text`` (stricter), never remove the known one.
    ``record.licence_decision`` records the decision, how it was made, why, and the local-only reasons."""
    from . import registry as R

    mod = SwordModule.open(path, module=module, expected_sha256=expected_sha256, force=force)
    try:
        conf = mod.conf
        prof: dict = dict(R.KNOWN_MODULES.get(conf.name.lower(), {})) if apply_profile else {}
        if profile:
            prof.update(profile)
        notes: List[str] = list(prof.get("notes", []))
        if not apply_profile:
            notes.append("numbering profile not applied (apply_profile=False): rights are decided as for the "
                         "known module all the same")
        num = numbering or prof.get("numbering")
        if not num:
            if mod.v11n.name == "KJV":
                num = R.NUMBERING_KJV
            else:
                num = R.NUMBERING_CLEMENTINE
                notes.append("SWORD Vulg versification taken as Clementine numbering (heuristic; refs the "
                             "Studio Latin lacks are flagged uncertain)")
        # -- rights: module identity and licence evidence, independent of the profile ----------------------
        identity = conf.name.lower()
        if identity not in R.KNOWN_MODULE_RIGHTS and mod.sha256:
            identity = next((k for k, v in KNOWN_ZIP_SHA256.items() if v.lower() == mod.sha256.lower()), identity)
        rights = R.KNOWN_MODULE_RIGHTS.get(identity, {})
        restricted = rights.get("restricted_text")
        if profile and profile.get("restricted_text") and not restricted:
            restricted = dict(profile["restricted_text"])          # a caller may add a restriction
        labels: List[Dict[str, object]] = [{"source": "module .conf DistributionLicense",
                                            "licence": conf.license or "", "evidence": True}]
        labels.extend(conf_rights_labels(conf))
        if licence:
            labels.append({"source": "caller (licence=; restriction only)", "licence": licence, "evidence": False})
        force_reasons: List[Tuple[str, str]] = []
        decision: Dict[str, object] = {}
        if restricted:
            env_name = str(restricted.get("env") or "")
            env_val = os.environ.get(env_name, "") if env_name else ""
            if accept_crosswire_pd_label is None:
                accepted = env_val.strip().lower() in ("1", "true", "yes", "on")
                how = ("env %s=%s" % (env_name, env_val.strip())) if accepted else (
                    "default (no opt-in: accept_crosswire_pd_label not given and %s not set)" % (env_name or "no env"))
            else:
                accepted = bool(accept_crosswire_pd_label)
                how = "accept_crosswire_pd_label=%s" % accepted
            policy = {"source": "project policy (siglum %s)" % restricted.get("siglum"),
                      "licence": "Tier %s (restricted)" % restricted.get("tier")}
            if accepted:
                decision = {"decision": restricted.get("accepted", "owner accepted the module's licence label"),
                            "owner_opt_in": True, "how": how, "why": restricted.get("reason", ""),
                            "default_without_opt_in": R.DISTRIBUTION_LOCAL}
                notes.append("licence: %s (%s); default without the opt-in is local_only: %s"
                             % (decision["decision"], how, restricted.get("reason", "")))
            else:
                decision = {"decision": "local_only (restricted text; no owner opt-in)", "owner_opt_in": False,
                            "how": how, "why": restricted.get("reason", ""),
                            "opt_in": "accept_crosswire_pd_label=True or env %s=1" % env_name}
                force_reasons.append((R.RIGHTS_RESTRICTED_TEXT, str(restricted.get("reason", ""))))
                if tier is None:
                    tier = int(restricted.get("tier", 5))
                notes.append("licence: local_only by default: %s; opt in with %s"
                             % (restricted.get("reason", ""), decision["opt_in"]))
            decision["module_identity"] = identity
            decision["policy_label"] = policy
        rights_decision = R.decide_rights(labels, tier=tier, path=R.gate_paths(path),
                                          force_local=force_reasons)
        if restricted:
            rights_decision["labels_seen"] = list(rights_decision["labels_seen"]) + [dict(decision["policy_label"])]
            rights_decision.update(decision)
            rights_decision.pop("policy_label", None)
        decision = rights_decision
        decision["profile_applied"] = bool(apply_profile)
        lic = decision["licence"]
        rec = R.make_record(
            id=record_id or prof.get("id") or "sword-" + conf.name.lower(),
            title=title or prof.get("title") or conf.description or conf.name,
            language=prof.get("language") or conf.lang or "und",
            script=prof.get("script") or "",
            classification=prof.get("classification") or conf.lang or "",
            numbering=num, licence=lic, kind=R.KIND_SWORD, source_path=path, tier=tier,
            distribution=decision["distribution"], licence_decision=decision,
            source_url=prof.get("source_url") or (CROSSWIRE_RAWZIP_URL % conf.name if conf.name.lower() in KNOWN_ZIP_SHA256 else ""),
            sha256=mod.sha256,
            crosscheck=prof.get("crosscheck"),
            notes=notes,
        )
        rec.edition = {
            "module": conf.name, "version": conf.version, "mod_drv": conf.mod_drv, "compress_type": conf.compress_type,
            "block_type": conf.block_type, "encoding": conf.encoding or "(absent: Latin-1)",
            "source_type": conf.source_type, "versification_declared": conf.versification_declared,
            "versification_used": mod.v11n.name, "distribution_license": conf.license,
            "text_source": conf.text_source, "description": conf.description, "lang": conf.lang,
            "about": conf.about_plain, "sha256": mod.sha256, "sha256_expected": mod.sha256_expected,
            "sha256_verified": mod.sha256_verified, "warnings": list(mod.warnings),
            "testaments": {t: mod.testament_status(t) for t in v11n_mod.TESTAMENTS},
            "index_records": {t: mod.index_length(t) for t in v11n_mod.TESTAMENTS},
            "missing_index_records": {t: mod.missing_index_records(t) for t in v11n_mod.TESTAMENTS},
        }
        for t in v11n_mod.TESTAMENTS:
            st = mod.testament_status(t)
            if st == TESTAMENT_EMPTY_FILES:
                rec.notes.append("%s data files are empty: its books are missing_data" % t.upper())
        splits = {k: int(n) for k, n in (prof.get("inline_splits") or {}).items()}
        slot_counts: Dict[str, int] = {}
        slot_chapters: Dict[str, set] = {}
        skipped_books: Dict[str, int] = {}
        books: List[str] = []
        pending_split: Dict[Tuple[str, int, int], Tuple[str, str]] = {}
        for sv in mod.iter_verses(include_empty=True):
            slug = v11n_mod.osis_to_slug(sv.osis)
            if sv.text:
                slot_counts[sv.osis] = slot_counts.get(sv.osis, 0) + 1
                slot_chapters.setdefault(sv.osis, set()).add(sv.chapter)
            if slug is None:
                if sv.text:
                    skipped_books[sv.osis] = skipped_books.get(sv.osis, 0) + 1
                continue
            label = "%s %s %d:%d (%s slot %s:%d)" % (conf.name, sv.osis, sv.chapter, sv.verse, mod.v11n.name,
                                                    sv.testament, sv.slot)
            key = (slug, sv.chapter, sv.verse)
            head = sv.head_text
            vnotes: Tuple[str, ...] = ()
            sp = splits.get((sv.osis, sv.chapter, sv.verse))
            if sp is not None and head:
                parts = _split_inline(head, sp)
                if parts is not None:
                    head = parts[0]
                    vnotes = ("%s: the text after the inline '%d' is native %d" % (R.R_SPLIT, sp, sp),)
                    pending_split[(slug, sv.chapter, sp)] = (parts[1], label)
            if head:
                rec.verses[key] = R.NativeVerse(slug, sv.chapter, sv.verse, head, sv.raw, label, vnotes)
                if slug not in books:
                    books.append(slug)
            else:
                rec.empty_refs.add(key)
            for (oc, ov, otext) in sv.overflow:
                okey = (slug, oc, ov)
                if not otext:
                    rec.empty_refs.add(okey)
                    continue
                if okey in rec.verses:
                    rec.notes.append("overflow %s %d:%d in %s duplicates a slot verse; slot kept" % (sv.osis, oc, ov, label))
                    continue
                rec.empty_refs.discard(okey)
                rec.verses[okey] = R.NativeVerse(slug, oc, ov, otext, sv.raw, label + " overflow [(%d:%d)]" % (oc, ov),
                                                 ("overflow_block",))
                if slug not in books:
                    books.append(slug)
        for key, (text, label) in pending_split.items():
            if key in rec.verses:
                rec.notes.append("inline split %s %d:%d not applied: that slot has text" % key)
                continue
            rec.empty_refs.discard(key)
            rec.verses[key] = R.NativeVerse(key[0], key[1], key[2], text, "", label + " (split after inline %d)" % key[2],
                                            ("%s: split out of the previous slot" % R.R_SPLIT,))
        # Heading slots: kept as sections; a canonical Psalm title in a KJV-numbered module is also the
        # native verse 0 of that psalm (TVTMS 'Psa.N:Title'), which the KJV route maps to MT verse 1.
        psalm_titles = mod.v11n.name == "KJV" and rec.numbering == R.NUMBERING_KJV
        for osis, c, raw in mod.headings():
            text = heading_text(raw)
            if not text:
                continue
            rec.sections["heading %s %d" % (osis, c)] = text
            slug = v11n_mod.osis_to_slug(osis)
            canonical = strip_markup(raw, conf.source_type)
            if psalm_titles and slug == "psalms" and c > 0 and canonical:
                rec.verses[(slug, c, 0)] = R.NativeVerse(slug, c, 0, canonical, raw, "%s %s %d:title (chapter heading slot)"
                                                         % (conf.name, osis, c), ("psalm_title_heading",))
        rec.books = tuple(books)
        # Empty slots matter only inside covered books (elsewhere the record has no data at all).
        rec.empty_refs = {k for k in rec.empty_refs if k[0] in rec.books and k not in rec.verses}
        rec.edition["nonempty_verse_slots"] = slot_counts
        rec.edition["nonempty_verse_slots_total"] = sum(slot_counts.values())
        rec.edition["nonempty_slot_chapters"] = {b: len(cs) for b, cs in slot_chapters.items()}
        if skipped_books:
            rec.notes.append("books outside the Studio canon skipped: %s" % ", ".join(
                "%s (%d slots)" % kv for kv in sorted(skipped_books.items())))
        for (osis, c, v), spec in (prof.get("overrides") or {}).items():
            slug = v11n_mod.osis_to_slug(osis)
            lang, refs, status, reason = spec
            rec.overrides[(slug, c, v)] = R.Override(lang, tuple(tuple(r) for r in refs), status, reason)
        return rec
    finally:
        mod.close()


# ---------------------------------------------------------------------------------------------------
# Fetch (explicit, gated)
# ---------------------------------------------------------------------------------------------------

def offline_locked(settings_path=None) -> bool:
    """The Studio's offline lock from ``settings.json`` (default ``studio.catalog.DATA_DIR/settings.json``),
    read the way the Studio reads it: the lock is on unless the file exists, parses as a JSON object and sets
    ``offline_locked`` to a false value.  An absent file, an unreadable or malformed one, or one without the key
    -> locked (the Studio's own default, ``BrainConfig.offline_locked = True``).

    Behaviour change: an absent ``settings.json`` used to read as *not* locked here, so ``versions fetch`` and
    ``english fetch`` could go online on a machine where the Studio itself stays offline.  To fetch, unlock
    Strict Offline Mode in the Studio settings (which writes ``"offline_locked": false``)."""
    import json as _json
    if settings_path is None:
        from ...catalog import DATA_DIR
        settings_path = Path(DATA_DIR) / "settings.json"
    p = Path(settings_path)
    try:
        raw = _json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):                 # absent, unreadable or malformed -> locked
        return True
    if not isinstance(raw, dict):
        return True
    return bool(raw.get("offline_locked", True))


def fetch_known_module(name: str, cache_dir, allow_network: bool = False, timeout: float = 60.0,
                       settings_path=None) -> Path:
    """Download a known CrossWire module ZIP (``Vulgate_HebPs`` / ``Peshitta``) into ``cache_dir``.

    Refuses unless ``allow_network`` is True and the Studio's offline lock is off (``PermissionError``).
    The file is written as ``<Name>.zip.part`` and renamed only after its SHA-256 matches
    ``KNOWN_ZIP_SHA256`` (``ChecksumMismatch`` otherwise, and the part file is removed; a download that fails
    part-way removes it too and re-raises the error, e.g. ``urllib.error.URLError`` / ``OSError``).  An
    existing ZIP with the right hash is reused without any network access.  The offline lock is read by
    ``offline_locked``: no ``settings.json`` means locked."""
    key = name.lower()
    if key not in KNOWN_ZIP_SHA256:
        raise ValueError("unknown module %r (known: %s)" % (name, ", ".join(sorted(KNOWN_ZIP_SHA256))))
    canonical = {"vulgate_hebps": "Vulgate_HebPs", "peshitta": "Peshitta"}.get(key, name)
    dest_dir = Path(cache_dir)
    dest = dest_dir / (canonical + ".zip")
    if dest.is_file() and sha256_file(dest) == KNOWN_ZIP_SHA256[key]:
        return dest
    if not allow_network:
        raise PermissionError("network access not allowed: pass allow_network=True (--allow-network)")
    if offline_locked(settings_path):
        raise PermissionError("Strict Offline Mode is LOCKED in the Studio settings; unlock it to fetch")
    import urllib.request
    dest_dir.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(".zip.part")
    url = CROSSWIRE_RAWZIP_URL % canonical
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310 (fixed https URL)
            with part.open("wb") as fh:
                while True:
                    chunk = resp.read(1 << 16)
                    if not chunk:
                        break
                    fh.write(chunk)
    except BaseException:
        # a failed or interrupted download leaves no partial file behind
        try:
            part.unlink()
        except OSError:
            pass
        raise
    got = sha256_file(part)
    if got != KNOWN_ZIP_SHA256[key]:
        part.unlink()
        raise ChecksumMismatch("%s: downloaded SHA-256 %s differs from the pinned %s" % (url, got, KNOWN_ZIP_SHA256[key]))
    part.replace(dest)
    return dest
