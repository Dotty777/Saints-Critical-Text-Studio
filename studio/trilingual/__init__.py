"""Saints trilingual comparison layer (non-voting).

Compares the Greek, Hebrew and Latin critical texts verse by verse under the Saints.Bible numbering,
reads versional witnesses and reports where the languages agree, differ or cannot be compared.  Nothing
in this package votes on any critical text, touches ``studio.db`` or writes outside an explicit output
directory: it reads the committed chapter exports and the Concordance pack.

Foundation modules (import them explicitly; this file imports nothing heavy so that the package stays
importable while other modules are being added):

* ``studio.trilingual.refs``     book table (from ``studio.catalog``), anchors, reference strings, the
                                 shared status vocabulary (``aligned`` / ``missing_material`` /
                                 ``missing_data`` / ``uncertain_alignment``);
* ``studio.trilingual.exports``  read-only chapter-export loader with the open-licence gate;
* ``studio.trilingual.pack``     Concordance pack loader / posting decoder;
* ``studio.trilingual.mapping``  the explicit per-Saints-verse map built from
                                 ``studio.lexica.versification``;
* ``studio.trilingual.snapshot`` a portable fingerprint of the exports and the pack, compared with the
                                 vendored public snapshot (``vendored/public_snapshot.json``), so that
                                 exact counts are asserted only on the public data and a local
                                 checkout gets invariant checks instead
                                 (``python -m studio.trilingual.snapshot --check``).
"""

from .refs import (  # noqa: F401  (re-exported vocabulary; refs only imports studio.catalog)
    LANGS,
    PRESENT,
    STATUS_ALIGNED,
    STATUS_MISSING_DATA,
    STATUS_MISSING_MATERIAL,
    STATUS_UNCERTAIN,
    STATUSES,
)

__all__ = [
    "LANGS", "PRESENT", "STATUSES",
    "STATUS_ALIGNED", "STATUS_MISSING_DATA", "STATUS_MISSING_MATERIAL", "STATUS_UNCERTAIN",
]
