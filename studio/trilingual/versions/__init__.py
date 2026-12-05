"""Versional witnesses for the trilingual comparison layer (displayed, never voting).

* ``sword``               SWORD zText / rawText reader (CrossWire ``Vulgate_HebPs``, ``Peshitta``) from a ZIP
                          or a directory, with SHA-256 checks for the known downloads;
* ``sword_versification`` KJV / Vulg slot tables (factual counts derived from CrossWire JSword, LGPL) and
                          OSIS / naming-tradition -> Studio slug mapping;
* ``tvtms``               STEPBible TVTMS (CC BY 4.0) versification correspondences (KJV, Hebrew, Latin,
                          Greek, Greek2; Studio streams; errata; cross-check against the Studio versification),
                          vendored as a compact derived JSON;
* ``sefaria``             Sefaria version JSON files (Targums), one record per file; most restrictive licence
                          label wins (file, owner manifest, vendored known-relabels table);
* ``textfabric``          minimal ETCBC Text-Fabric reader (always ``local_only``);
* ``tsv``                 generic ``ref<TAB>text`` importer;
* ``registry``            ``VersionRecord``, the licence gate (``filter_open``), numbering routes,
                          ``lookup_native`` / ``lookup_saints`` and ``VersionRegistry.from_paths`` / ``from_env``.
"""

from .registry import (  # noqa: F401
    KNOWN_MODULES,
    NUMBERINGS,
    NativeVerse,
    Override,
    VersionRecord,
    VersionRegistry,
    classify_licence,
    filter_open,
    is_local_only,
    load_version,
    load_versions,
    lookup_native,
    use_tvtms,
    lookup_saints,
    saints_index,
    unmapped_native_verses,
    write_records,
)

__all__ = [
    "KNOWN_MODULES", "NUMBERINGS", "NativeVerse", "Override", "VersionRecord", "VersionRegistry",
    "classify_licence", "filter_open", "is_local_only", "load_version", "load_versions", "lookup_native",
    "lookup_saints", "saints_index", "unmapped_native_verses", "use_tvtms", "write_records",
]
