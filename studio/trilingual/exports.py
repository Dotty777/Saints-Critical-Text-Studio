"""Read-only loader of the committed chapter exports of the three critical texts.

Layout read (one JSON file per chapter, written by ``studio.exporter.export_chapter_files``)::

    <root>/Saints-Greek-Critical-Text/<division>/<NN_Book>/<NN_Book>_<CC>_Critical_Text.json
    <root>/Saints-Hebrew-Critical-Text/...
    <root>/Saints-Latin-Critical-Text/...

``<root>`` defaults to the repository (the folder holding ``studio/``); the ``root`` argument or the
environment variable ``CTS_TRILINGUAL_EXPORTS_ROOT`` override it.  The default deliberately does not
follow ``CTS_OUTPUT_ROOT``: that variable points the Studio's *writers* elsewhere (the test suite sets it
to a temporary folder), while this layer only ever *reads* the committed exports.

Files are found by the book's canonical order number in the file name and the chapter number parsed as
an integer, so the chapter's zero padding does not matter (Psalms has ``_01_`` ... ``_99_`` and then
``_100_`` ... ``_151_``).  Each file's own ``book_slug`` and ``chapter`` must agree with the request or
the file is not used.  The verse numbers are the source-native numbers of each language (Studio Greek /
MT / Sixto-Clementine), the same numbering ``studio.lexica.versification`` maps from; on 4 Dec 2026
(commit 8cba0d5) the verse sets of all 1,291 Greek, 929 Hebrew and 1,298 Latin chapter files equal that
module's inventories exactly.

Two kinds of absence are kept apart (build spec §5):

* ``missing_data``: there is no export file for the chapter (or the language has no such book, or the
  file cannot be read, or it lies under a local-only path and the reader is in open mode);
* ``missing_material``: the chapter file exists but has no such verse (or the verse's text is empty).

Licence gate.  ``open_only=True`` (the default, for anything that may be committed or published)
removes every local-only witness from the records before they leave this module:

* the Tier-5 / NonCommercial sigla known to the exporter (``studio.exporter.KNOWN_TIER5_SIGLA`` and its
  ``is_tier5_witness`` metadata test) — the same scrub helpers the exporter uses for public files
  (``scrub_chapter_for_open_export`` to compute the excluded set, ``scrub_verse_for_open_export`` per
  verse);
* in addition, stricter than the exporter: witnesses whose licence is empty/unknown or NoDerivatives, and
  sigla that occur in readings or apparatus units without being described in the chapter's witness lists
  (licence unknown).  Group labels such as ``all other witnesses`` are not sigla and are kept;
* free-text fields the exporter's verse scrub does not cover (``rationale``, apparatus unit ``note``,
  ``versification_notes``) are blanked / dropped when they name an excluded siglum;
* a file under a path containing ``05_Tier5``, ``Quarantined`` or ``.local-nc-only`` is local-only as a
  whole and is treated as absent (``missing_data``) in open mode.  The markers are matched case-insensitively
  on the path as supplied AND on its resolved form (``path_is_local_only``): an exports root, book folder or
  file that is a symlink or Windows junction into a quarantine folder is local-only however open its own
  name looks, and so is anything read through a root whose supplied path names a quarantine folder.

Licence labels (``licence_verdict`` / ``classify_distribution``) are judged in ``normalise_licence`` form
(NFKC; dash / minus / underscore / dot / slash / NBSP / zero-width / spacing / case variants are one label;
copyright signs spelt out; single letters re-joined so 'N.C.' / 'N C' read as 'nc'), in this order, failing
closed at each step:

1. empty -> ``unknown``;
2. an explicit restriction anywhere (NC / ND / NonCommercial / 'not public domain' / all rights reserved /
   copyright / proprietary / used by permission / personal, scholarly, church, members-only use /
   'no commercial ...' / 'redistribution prohibited' / 'not for sale' / Codex Sinaiticus Project ...), also glued
   into one word or after a negation word in another language ('NoCommercial', 'CCBYNC', 'nonfree', 'NoMods',
   'nicht kommerziell') -> ``restricted``;
3. an open licence named together with a negation ('no', 'not', 'except', 'without' ...) or a condition word
   ('commercial' in any spelling, 'requires', 'restricted', 'only', 'Tier', 'partly', 'revocable', a country,
   'TM' ...) -> ``restricted`` (deliberately conservative: 'MIT (no warranty)' is restricted too);
4. an uncertainty word ('unknown', 'unverified', 'pending', '?'), a non-ASCII letter or symbol, or a lower-case
   word in brackets that is no attribution ('(verbatim copying)'; names, acronyms, numbers and a few source
   words such as 'transcription' pass) -> ``unknown``;
5. the text outside brackets must be exactly a list of open licence names (CC BY / BY-SA / CC0 / Public
   Domain / GPL / LGPL / MIT / Apache / BSD / Unlicense / ODbL, optional version) -> else ``unknown``;
6. and the raw label must also pass the exact-spelling test of 0ba6960 -> else ``unknown``.

Free text that is no licence label (notes, descriptions, attribution prose) is judged by ``explicit_restriction``
(step 2 only): it can close a source, never open it.  A yes / no flag in metadata (``"noncommercial": true``,
``"commercial_use": false`` or ``0``, ``"allowDerivatives": "no"``, ``{"commercial_use": {"allowed": false}}``) is
judged by ``flag_restriction``, a permission listed under a restriction key (``"restrictions": ["commercial
use"]``) by ``listed_restriction``: both can close a source, never open it.  A 'no' that may state a quantity
(``"modifications": "none"``, ``"copies": 0``) restricts only for a key naming an activity (``"commercial_use":
"none"``).  Where a restriction-only check meets a URL (a link, a ``licence_url`` beside a licence label) it judges
the URL's user information, path, query and fragment, as written and decoded until stable (percent escapes and
HTML character references), for licence-deed restriction tokens and restrictions spelt out ('/personal-use-only',
'?commercial=no') only, never its host (``judged_forms``: '.../licenses/by%2Dnc/4.0/' is NC; the host of
'https://archives.nd.edu/words.html' is no 'ND', and a page such as '/web/copyright.htm' or '/terms-of-use' states
nothing; a path segment that merely begins with a token, such as the owner in 'github.com/byncorp', closes: fail
closed); a creativecommons.org licence other than CC BY / CC BY-SA ('/licenses/sampling/1.0/', also inside an
archive URL) is restricted.

So a label is never more open than the earlier gate called it (normalisation only ever finds restrictions);
``unknown`` and ``restricted`` both mean local-only.  ``distribution_for_path`` is the decision for a source
that has only an owner opt-in (the Saints English): quarantine path and tier first (supplied and resolved,
re-resolved on every call), the opt-in never overrides them.

With ``open_only=False`` everything is returned and every witness carries its ``distribution``
(``open`` / ``local_only``) so a local report can label it.

Known local-only witnesses are recognised by siglum after Unicode (NFC) and whitespace normalisation, so a
re-spelt copy of a ``KNOWN_TIER5_SIGLA`` entry is not let through.  Anything derived from the Codex Sinaiticus
Project (siglum containing ``CSP``, e.g. ``א (01) [CSP-OT]``, or a title naming the Codex Sinaiticus Project;
CC BY-NC-SA) is local-only whatever licence its metadata claims: never open by default.

Books outside the 70-book canon.  Newer local exports can hold books this checkout's catalogue does not know
(on 5 Dec 2026 the owner's local Studio had Tobit).  Files are identified by the book NAME in the file name
(``31_Daniel_03_...`` -> ``daniel``), the order number only as a fallback, and a folder whose name is no canon
book is identified by the ``book_slug`` its first file declares.  A non-canon book is never mixed into a canon
book: ``books_available`` lists canon books only, ``extra_books`` the others, and ``chapter(lang, 'tobit', 1)``
reads such a file (``canon=False``) when it exists -- ``missing_data`` / ``book_not_in_studio`` only when the
export lacks it.  ``verse_inventory`` gives the verse numbers an export actually holds (used by ``mapping`` to
list verses its pinned versification does not know).

Portable provenance.  Every path a record carries (``ChapterExport.path``, ``VerseRecord.source``,
``VerseLookup.path``, problem notes, ``info()``) is relative to the exports root with ``/`` separators; error
details never quote an absolute path; the root itself is described by ``portable_location`` (``.`` for the
repository, a relative path inside it, else the label ``<external>``).

Records handed out are immutable (mappings are ``MappingProxyType``, lists are tuples) because chapters
are shared through an LRU cache; ``thaw`` / ``to_dict`` give plain JSON-ready copies.  Nothing is ever
written.
"""

from __future__ import annotations

import json
import os
import re
import unicodedata
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, Dict, FrozenSet, Iterable, List, Mapping, Optional, Sequence, Set, Tuple

from .. import catalog
from .refs import (
    LANGS,
    PRESENT,
    STATUS_MISSING_DATA,
    STATUS_MISSING_MATERIAL,
    book as book_info,
    norm_lang,
)

ENV_EXPORTS_ROOT = "CTS_TRILINGUAL_EXPORTS_ROOT"

EXPORT_DIRS: Dict[str, str] = {
    "greek": "Saints-Greek-Critical-Text",
    "hebrew": "Saints-Hebrew-Critical-Text",
    "latin": "Saints-Latin-Critical-Text",
}

#: Path fragments that make a file local-only regardless of what it says about itself.  Matched case-
#: insensitively (after NFKC) on the path as supplied AND on its resolved form (symlinks, Windows junctions):
#: ``path_is_local_only``.
LOCAL_ONLY_PATH_MARKERS: Tuple[str, ...] = ("05_Tier5", "Quarantined", ".local-nc-only")

#: Labels that appear where sigla stand but name a group, not a witness (Romans 14:24-26 apparatus).
PSEUDO_SIGLA = frozenset({"all other witnesses"})

DISTRIBUTION_OPEN = "open"
DISTRIBUTION_LOCAL = "local_only"

#: Verdicts of ``licence_verdict``.
LICENCE_OPEN = "open"
LICENCE_RESTRICTED = "restricted"      # an explicit restriction (NC / ND / closed / study-only ...) or a negated open label
LICENCE_UNKNOWN = "unknown"            # empty, or no recognisably open licence named

_FILE_RE = re.compile(r"^(?P<order>\d{2,3})_(?P<name>.+)_(?P<chapter>\d{1,3})_Critical_Text\.json$")

# Licence labels are judged on ``licence_match_text``: NFKC; '©' / '℗' / '(c)' / '(p)' (and circled C / P) ->
# 'copyright'; invisible format characters removed; every character that is not a letter or digit (hyphens and
# every Unicode dash / minus, underscores, dots, slashes, brackets, NBSP ...) a single space; case folded; the
# Creative Commons taglines ('no / some rights reserved') removed; runs of single letters re-joined ('N.C.' ->
# 'n c' -> 'nc').  'CC BY–NC', 'CC BY−ND', 'cc_by_nc', 'CC BY-N.C.' and 'CC BY-NC' are all 'cc by nc'.
#: Explicit restrictions: any of these makes a label (or a rights note) restricted, whatever open licence it
#: also names -- including a stand-alone prohibition on commerce, sale, sharing or (re)distribution ('no commercial
#: use', 'Commercial use: no', 'redistribution is not allowed'), with or without an open licence named.
_RESTRICTED_RE = re.compile(
    r"\b(?:nc\w*|nd|nd\d\w*|by ?nc\w*|by ?nd\w*|nc ?sa|nc ?nd|non ?commercial\w*|noncom\w*|non ?com"
    r"|no ?deriv\w*|noderiv\w*"
    r"|all rights reserved|rights reserved|copyright\w*|copr|proprietary|confidential|restricted|restrictions?"
    r"|prohibit\w*|forbid\w*|forbidden|disallow\w*|not (?:permitted|allowed)|permission\w*"
    r"|non ?profit\w*|not for profit|embargo\w*|eula|licensed (?:to|by|for|from)|under licen[cs]e|licen[cs]e required"
    r"|(?:c|cr|cpr|copr) \d{4}|cpr|csp|codex sinaiticus project"
    r"|(?:study|personal|private|research|educational|education|academic|scholarly|internal|evaluation|teaching"
    r"|classroom|church|liturgical|ministry)(?: use)?(?: purposes?)? only"
    r"|(?:use|users?|purposes?|members?|subscribers?|customers?|licensees?|us|usa|uk|eu) only"
    r"|only (?:for )?(?:study|personal|private|research|educational|academic|scholarly|internal|non ?commercial)\w*"
    r"|only (?:for|by|to|within|in) (?:\w+ ){0,3}?(?:use|users?|purposes?|members?|subscribers?|customers?|licensees?)"
    r"|for (?:study|personal|private|research|educational|academic|scholarly|internal) (?:use|purposes?)"
    r"|not for (?:re ?)?(?:distribution|sale|resale)|no (?:re ?)?distribution|do not (?:re ?)?distribute"
    r"|(?:no|not|never|without) (?:\w+ ){0,2}?(?:commercial\w*|commerce|sharing|resale|sale|(?:re ?)?distribut\w*)"
    r"|(?:commercial\w*|commerce|sharing|resale|sale|(?:re ?)?distribut\w*) (?:\w+ ){0,3}?(?:not|never|no)"
    r"|terms of use|fair use"
    # review round 5, repair 5: free-text phrasings of a restriction ('Not for publication.', 'No AI training or
    # scraping.', "don't share", 'excerpts only', 'view only', 'ask first', 'rights not cleared', 'Tier 5'); kept
    # narrow enough that prose such as 'do not let your share ...' or 'a gap in one copy' is not read as one
    r"|not for (?:publication|publishing|citation|circulation|reproduction|copying|sharing|reuse|re use"
    r"|(?:ai |llm |machine learning |model )?training)"
    r"|(?:no|not|never|without) (?:ai |llm |machine learning |model |web |bulk |text and data |data |text )?"
    r"(?:training|scraping|crawling|mining|harvesting|reproduction|downloads?|downloading)"
    r"|(?:do not|don ?t|dont|must not|may not|please do not) (?:\w+ )?(?:share|copy|reproduce|redistribute"
    r"|distribute|publish|republish|cite|quote|reuse|re use|scrape|crawl|train|mirror|upload|repost|post|circulate)"
    r"|(?:view|viewing|read|reading|quotations?|quotes?|excerpts?|extracts?|snippets?|preview|staff|employees?"
    r"|members?|subscribers?) only|(?:single|one) cop(?:y|ies) only"
    r"|ask (?:\w+ ){0,2}?(?:first|before)|(?:rights |copyright )?not (?:yet )?cleared|uncleared"
    r"|(?:pending|awaiting|subject to) (?:rights |copyright |permission )?clearance|clearance (?:pending|required)"
    r"|under contract|see (?:the )?contract|contact (?:\w+ ){0,3}?(?:before|for permission)|nicht weiter ?geben"
    r"|nur (?:fur |zum )?privat\w*|uso (?:privado|interno)|usage (?:interne|prive)"
    r"|tier ?5|tier ?v|local ?only|quarantin\w*"
    # review round 6: more phrasings ('Licensed, not sold.', 'Commercial use requires a licence.', 'Not open licensed.',
    # "Subject to the publisher's terms.", 'Owned by ...', 'not for public release', 'Sefaria-only licence', 'Ask the
    # owner', 'Not to be shared outside the project', 'Keep private', 'Private copy', 'For review only', 'not in the
    # public domain'); none occurs in a real input (checked over every string of the committed and real inputs)
    r"|not to be (?:\w+ )?(?:shared|copied|distributed|redistributed|reproduced|published|circulated|quoted|cited"
    r"|posted|uploaded|reused)|(?:review|reviewers?|reference|proofreading|evaluation|approval) only"
    r"|keep (?:it |this |them |these )?(?:private|confidential|internal|offline)"
    r"|(?:private|personal|staff|internal|review|reference|office|desk) cop(?:y|ies)|licen[cs]ed not sold"
    r"|not (?:an |yet )?open(?:ly)? (?:licen[cs]\w*|source|access|content|data)"
    r"|not (?:yet )?(?:in (?:the )?)?public domain"
    # (round 7, narrowed: 'requires the licence notice' / 'requires a licence notice' -- the condition of an open
    # licence itself --, 'ask the editors' -- a request for corrections --, 'subject to the terms of that licence /
    # the CC0 waiver / the Public Domain Mark', 'Digitized for Sefaria only from ...' and 'The manuscript is owned by
    # ...' -- a statement about the source, not the text -- are no longer read as restrictions; round 8: only the
    # licence notice, text, statement or attribution, or a licence 'to be kept / included / retained', is exempt, so
    # 'Requires the licence.', 'Requires the licence agreement.', 'Requires the subscription.' close again)
    r"|requir\w* (?:(?:a|an|the) (?:\w+ s )?(?:\w+ ){0,2}|(?:\w+ ){0,2})(?:licen[cs]e(?! (?:notice|text|statement"
    r"|attribution"
    r"|to be (?:kept|included|retained)))|agreement|contract|subscription|payment|fee)"
    # round 9: "requires the owner's licence", "requires the publisher's written licence" (a possessive and up to two
    # words before the licence), and a fee or payment as a condition ('..., plus a fee', 'for a small fee', 'on
    # payment of a fee'; not 'for no charge')
    r"|(?:plus|for|against|upon|on payment of|subject to) (?:a |an |the )?(?!(?:no|zero) )(?:\w+ )?"
    r"(?:fee|fees|payment|charge)"
    r"|not for (?:public |general |wider |open )?(?:release|display|access|viewing)"
    r"|\w+ only licen[cs]e|(?:sefaria|site|website|platform|project|in house|onsite|on site|app|intranet) only"
    r"(?! (?:from|by|of|in|at|on|with|after|because)\b)"
    r"|ask (?:the )?(?:owner|publisher|author|rights ?holders?|copyright holders?|holders?)"
    r"|subject to (?:\w+ ){0,3}?(?:terms|conditions|agreement|contract)(?! of (?:(?:that|this|its|the same) "
    r"licen[cs]e(?! agreement)|(?:the |that |this |its )?(?:cc\b|cc0|cc by|creative commons|public domain|pd mark|gnu"
    r"|gpl|open)))"
    r"|^owned by|(?:text|edition|translation|transcription|work|content|material|data|rights|copyright|it|this)"
    r" (?:is |are |was |remains )?(?:\w+ )?owned by"
    # review round 7: a licence or rights status stated as unsettled ('Licence unknown', 'Rights status pending',
    # 'licence TBD', 'Under review by the rights holder'), use by consent or arrangement ('Used with kind consent of
    # the publisher', 'By arrangement with ...', 'Use requires written consent'), an exclusive licence, a use limited
    # to some people ('Usage limited to the team', 'Only Saints.Bible may publish this', 'Permitted for viewing in
    # class'), an edition named for limited use ('Staff edition', 'Internal draft', 'Personal study edition'), a
    # named rights holder ('Rights holder: <publisher>', 'The rights holder is ...': the text is someone's), a text
    # that is only 'secret' / 'top secret', and 'no reposting'
    r"|(?:licen[cs]\w*|rights) (?:status |situation |position |clearance |holder )?"
    r"(?:(?:is|are|was|were|remains?|still|currently|as|of|now) )*"
    r"(?:unknown|unclear|uncertain\w*|unverified|unconfirmed|undetermined|unresolved|unspecified|unsettled|pending"
    r"|tbd|tbc|tba|in question|disputed|contested|under review|being (?:checked|verified|reviewed|cleared)"
    r"|(?:yet )?to be (?:confirmed|determined|checked|verified|cleared|clarified))"
    r"|(?:unknown|unclear|uncertain|unverified|unconfirmed|undetermined|unresolved|unspecified|unsettled|pending"
    r"|disputed|contested|under review) (?:\w+ ){0,3}?(?:licen[cs]\w*|rights)"
    r"|(?:with|by) (?:\w+ ){0,3}?(?:consent|arrangement)|(?:requir\w*|need\w*|subject to) (?:\w+ ){0,2}?consent"
    r"|exclusive(?:ly)? (?:\w+ )?licen[cs]\w*|licen[cs]\w* exclusive\w*"
    r"|(?:use|usage|access|reuse|distribution|copying|viewing) (?:is )?(?:limited|confined) to"
    r"|only (?:\w+ ){1,3}?(?:may|can) (?:\w+ )?(?:publish|use|distribute|copy|share|reproduce|post|cite|quote)"
    r"|(?:permitted|allowed|free) (?:only )?for (?:\w+ ){0,2}?(?:viewing|study|teaching|classroom|class|church"
    r"|churches|personal|private|internal|educational|academic|research|members)"
    # (round 8: not when the list goes on to every use -- 'free for personal and commercial use', 'permitted for
    # study or any purpose' state no limit; round 9: only a list that ends in commercial / any / all (other) use(s)
    # or purpose(s) with no limit after it, so 'Free for personal or all educational purposes', 'Allowed for members
    # and commercial partners only' and 'free for personal and commercial use within the parish' close again)
    r"(?! (?:and|or) (?:commercial|any|all)(?: other)? (?:use|uses|purpose|purposes)\b"
    r"(?!\s+(?:in|within|by|for|at|only|on|to|under|inside)\b))"
    r"|(?:personal|private|internal|staff|confidential|secret|unreleased|embargoed) (?:\w+ )?(?:edition|draft|version"
    r"|release|build)|no (?:re ?)?posting|rights ?holders? (?:is |are |was |were )?(?!for\b|of\b|to\b)\w+"
    r"|^(?:top )?secret$)\b")
#: Negations: with an open licence named, any of these makes the label restricted ('Not Public Domain',
#: 'non-GPL', 'CC BY except ...', 'without CC0', 'Public domain but ...').
_NEGATION_RE = re.compile(r"\b(?:not|non|no|none|without|except\w*|exclud\w*|never|neither|nor|but|however|unless)\b")
#: Usage conditions: with an open licence named, a label that also states a condition on use, users, sharing,
#: commerce, place or permission is restricted ('CC BY 4.0 (church use)', 'CC0 (scholarly use)', 'CC BY, members
#: only', 'Public Domain (US)').  Only consulted when an open licence is named, so a free-text note without one
#: (a SWORD DistributionNotes line, an attribution sentence) is not closed by these words alone.
_CONDITION_RE = re.compile(
    r"\b(?:use|used|uses|usage|using|users?|(?<!\d )only|commercial\w*|commerce|comm|distribut\w*|redistribut\w*"
    r"|sharing|resale|sale|sales|sell\w*|fees?|paid|payment|purchas\w*|members?|customers?|subscri\w*|licensees?"
    r"|personal|private|academic|scholarly|research|study|educational|education|teaching|classroom|church"
    r"|liturgical|devotional|ministry|worship|internal|evaluation|trial|derivatives?|derivs?|allow\w*|permit\w*"
    r"|must|shall|cannot|requir\w*|conditions?|conditional\w*|terms|agreement|contract\w*|ask|contact|request\w*"
    r"|approv\w*|consent|jurisdiction\w*|countr(?:y|ies)|us|usa|united states|uk|eu|europe\w*|outside|within|if"
    # scope, status, term and place qualifiers ('CC BY 4.0 (Tier 5)', 'Public Domain (partly)', '(revocable)',
    # '(Crown copyright)', '(Canada)', '(TM)'): with an open licence named, never open
    r"|tier\w*|quarantin\w*|local\w*|offline|unpublished|closed|secret\w*|beta|alpha|preview|embargo\w*"
    r"|partly|partial\w*|part|parts|portions?|mostly|mainly|largely|some|selected|excerpts?|until|limited|limit"
    r"|expir\w*|revoc\w*|temporar\w*|time|gratis|royalt\w*|paywall\w*|subscription\w*|crown|patent\w*"
    r"|trademark\w*|tm|r|registered|sinaiticus|canada|germany|france|australia|britain|england|scotland|wales"
    r"|ireland|america|israel|india|japan|china|spain|italy|netherlands|mexico|brazil|switzerland|austria"
    r"|belgium|sweden|norway|denmark|finland|poland|russia|korea|commonwealth)\b")
#: The licence status is stated as unknown or uncertain: never open (verdict 'unknown').
_UNCERTAIN_RE = re.compile(
    r"\b(?:unknown|unclear|uncertain\w*|unverified|unconfirmed|undetermined|unspecified|unstated|undeclared"
    r"|unlicensed|disputed|contested|pending|tbd|tba|tbc|todo|fixme|maybe|perhaps|probabl\w*|possibl\w*|presum\w*"
    r"|assum\w*|believed|apparent\w*|likely|unsure|questionable|doubt\w*|check\w*|verif\w*|review\w*|draft"
    r"|status|see)\b")
#: Restrictions glued into one word or written without separators ('NoCommercial', 'nocommercial', 'NoComercial',
#: 'Uncommercial', 'anticommercial', 'CCBYNC', 'ccbyncsa4', 'nonfree', 'unfree', 'nonsale', 'NoMods',
#: 'NichtKommerziell', 'nicht kommerziell'): searched inside words, a negation word joined to the word after it
#: (``_squashed``), so they fail closed like their spaced forms, bracketed text included.  Applied with or without
#: an open licence named.
_GLUED_RESTRICTED_RE = re.compile(
    r"(?:no|non|not|un|anti|never|without|zero|nicht|kein|keine|ohne|sans|pas|sin|niet|geen|nao)"
    r"(?:comm?er[cz]|kommerz|komerz|comerc|deriv|bearbeit|mods?\b|modif|free|(?:re)?sal[ei]|profit"
    r"|(?:re)?distrib|shar(?:e|ing)|cop(?:y|ies))"
    r"|ccbyn[cd]|byn[cd]|ccn[cd]|notfor(?:re)?sale|notforprofit"
    # review round 7: 'allrightsreserved', 'researchonly', 'staffuseonly' written as one word
    r"|rightsreserved|(?:research|study|personal|private|internal|staff|educational|academic|members?|review"
    r"|reference|viewing|teaching)(?:use)?only")
#: With an open licence named: commerce in any spelling or language ('NietCommercieel', 'sin fines comerciales',
#: 'Pas d'Utilisation Commerciale') is a condition on use (with the space-free text, like ``_GLUED_RESTRICTED_RE``).
_GLUED_CONDITION_RE = re.compile(r"comm?er[cz]|kommerz|komerz|comerc")
#: Trademark / registration signs mapped to the word before NFKC (which would turn some into bare letters).
_TRADEMARK_SIGNS_RE = re.compile("[\u2122\u00ae\u2120\U0001f16a\U0001f16b\U0001f16c]")
#: Words allowed in lower case inside the brackets of an open label: attribution is names (capitalised words,
#: acronyms, mixed case: 'STEPBible', 'eData', 'IGNTP'), numbers, these connector / source words and open
#: licence names ('(source texts CC BY-SA 3.0)', '(Digital Latin Library transcription)', '(Saints.Bible
#: code)').  Any other lower-case word in brackets ('(partly)', '(gratis)', '(revocable)', '(nicht kommerziell)')
#: leaves the label 'unknown': a qualifier the gate cannot read is never taken as open.
_BRACKET_NEUTRAL_WORDS = frozenset(
    "and of the by from et und de la le du des van von der den di da del dei "
    "org com net edu info io "
    "source sources text texts transcription transcriptions transcribed edition editions edited code data dataset "
    "database reference references pairs table tables file files module modules project "
    "cc by sa cc0 zero gpl lgpl mit apache bsd mpl odbl unlicense public domain creative commons attribution "
    "sharealike share alike licence license licensed v version international intl universal unported generic or "
    "later plus mark dedication deed clause".split())
#: Creative Commons taglines that restrict nothing by themselves ('CC0 1.0 Universal (No Rights Reserved)', 'CC BY
#: 4.0 -- Some Rights Reserved'): removed before the tests above (``licence_match_text``), so the CC0 tagline's
#: 'no' and 'rights reserved' do not close an open label.  'All rights reserved' still restricts.
_CC_TAGLINE_RE = re.compile(r"\b(?:no|some) rights reserved\b")
#: An open licence named somewhere in the label (used with the negation / condition rules; liberal on purpose).
_OPEN_TOKEN_RE = re.compile(
    r"\b(?:public domain|pd|cc0|cc ?zero|cc ?by\w*|creative commons|gpl\w*|lgpl\w*|mit|unlicense|apache|bsd|mpl"
    r"|odbl|open government licen[cs]e)\b")
#: What may stand outside brackets in an open label: one or more open licences ('Public Domain / GPL-3.0'),
#: each with versions and neutral qualifiers ('4.0 International', '1.0 Universal', '-2.0-only', 'or later').
#: Anything else outside brackets ('CC BY 4.0, commercial use banned', 'CC BY-NonCom 4.0', 'Licence: CC BY')
#: leaves the label 'unknown'.  Bracketed text is attribution (the restriction, negation, condition and
#: uncertainty rules above apply to it).
_OPEN_NAME = (r"(?:(?:creative commons |gnu )?(?:public domain(?: mark| dedication)?|cc0|cc ?zero|cc ?by(?: sa)?"
              r"|gpl\w*|lgpl\w*|mit|(?:the )?unlicense|apache|bsd|mpl|odbl|open government licen[cs]e))")
_OPEN_QUAL = (r"(?:v ?\d+|\d+|version|international|intl|universal|unported|generic|only|or later|later|or newer"
              r"|plus|licen[cs]e|clause|deed|new|simplified|revised|mark|dedication)")
_OPEN_TERM = _OPEN_NAME + r"(?: " + _OPEN_QUAL + r")*"
_OPEN_EXPR_RE = re.compile(r"%s(?: (?:(?:or|and) )?%s)*" % (_OPEN_TERM, _OPEN_TERM))
#: The open-licence test of the earlier gate (0ba6960), on the label exactly as given: a label is open only if
#: this ALSO calls it open, so normalisation never opens a label the earlier gate kept local ('Public-Domain',
#: 'CC_BY_4.0' stay unknown); licence decisions only get stricter.
_BASE_NON_OPEN_RE = re.compile(
    r"(?:\bby[- ]nc\b|\bnc[- ](?:sa|nd)\b|\bby[- ]nd\b|\bnon[- ]?commercial\b|\bnoderiv|\bstudy[- ]only\b"
    r"|\bcopyrighted\b|\ball rights reserved\b|\bproprietary\b|\bunknown\b)", re.IGNORECASE)
_BASE_OPEN_RE = re.compile(
    r"(?:public domain|\bcc0\b|\bcc[ -]?by(?:-sa)?\b|\bgpl|\blgpl|\bmit\b|\bunlicense\b|\bapache\b|\bbsd\b"
    r"|\bmpl\b|\bodbl\b|\bopen government licen[cs]e\b)", re.IGNORECASE)
#: Copyright signs mapped to the word before NFKC (which would turn the circled letters into a bare 'C' / 'P').
_COPYRIGHT_SIGNS_RE = re.compile("[©℗ⒸⓒⓅⓟ\U0001f12b\U0001f12e]|\\(\\s*[cCpP]\\s*\\)")
_BRACKETED_RE = re.compile(r"\([^()\[\]{}]*\)|\[[^()\[\]{}]*\]|\{[^()\[\]{}]*\}")


#: Sigla / titles of witnesses derived from the Codex Sinaiticus Project (CC BY-NC-SA): local-only whatever
#: their metadata says (``א (01) [CSP-OT]`` is also in ``KNOWN_TIER5_SIGLA``; this catches re-spelt copies).
_CSP_SIGLUM_RE = re.compile(r"(?<![A-Za-z])CSP(?![A-Za-z])")
_CSP_TITLE_RE = re.compile(r"codex\s+sinaiticus\s+project", re.IGNORECASE)

#: Label of an exports root / pack folder outside the repository (its absolute path is never serialised).
EXTERNAL_LOCATION = "<external>"


def default_exports_root() -> Path:
    """``$CTS_TRILINGUAL_EXPORTS_ROOT`` when set, else the repository folder (read at call time)."""
    env = os.environ.get(ENV_EXPORTS_ROOT)
    return Path(env) if env else Path(catalog.STUDIO_ROOT)


def portable_location(path: Any, base: Any = None) -> str:
    """A serialisable description of a folder: ``'.'`` for ``base`` itself (default: the repository folder),
    the relative path with ``/`` separators for a folder inside it, else ``'<external>'`` (an absolute path, a
    drive letter or a user name never leaves this function)."""
    base_path = Path(base) if base is not None else Path(catalog.STUDIO_ROOT)
    try:
        p = os.path.normcase(os.path.abspath(str(path)))
        b = os.path.normcase(os.path.abspath(str(base_path)))
        rel = os.path.relpath(p, b)
    except (OSError, ValueError):          # e.g. another drive on Windows
        return EXTERNAL_LOCATION
    rel = rel.replace("\\", "/")
    if rel == "." or rel == "":
        return "."
    if rel == ".." or rel.startswith("../") or os.path.isabs(rel):
        return EXTERNAL_LOCATION
    # relpath of normcased paths is lower-case on Windows: rebuild it from the real path's own tail
    parts = rel.split("/")
    real = Path(os.path.abspath(str(path))).parts
    return "/".join(real[-len(parts):]) if len(real) >= len(parts) else rel


_MARKERS_FOLDED: Tuple[str, ...] = tuple(m.casefold() for m in LOCAL_ONLY_PATH_MARKERS)


def _path_text(path: Any) -> str:
    return os.fspath(path) if isinstance(path, os.PathLike) else str(path)


def _marker_in(text: str) -> bool:
    folded = unicodedata.normalize("NFKC", text).replace("\\", "/").casefold()
    return any(m in folded for m in _MARKERS_FOLDED)


def _resolved_form(text: str) -> Optional[str]:
    """``os.path.realpath`` of a path that is absolute or exists, else None.  Never cached: a symlink or junction
    retargeted between two runs in one process is judged on its target at the time of the decision."""
    try:
        if os.path.isabs(text) or os.path.lexists(text):
            return os.path.realpath(text)
    except (OSError, ValueError):
        return None
    return None


def resolved_path(path: Any) -> Optional[str]:
    """The fully resolved form of ``path`` (every symlink and, on Windows with Python >= 3.8, every junction
    followed: ``os.path.realpath``) for a path that is absolute or exists; None otherwise.  Resolved afresh on
    every call (no cache).  Runtime only: never serialise it."""
    text = _path_text(path)
    if not text:
        return None
    return _resolved_form(text)


def gate_paths(path: Any) -> List[str]:
    """The spellings of one path a gate decision must see: the path as given and its absolute form that KEEPS
    '..' components (``Path.absolute()``), never only ``os.path.abspath``, which removes '..' lexically before
    any symlink is followed: for ``<link>/../x`` the OS opens ``<link target's parent>/x``, which
    ``os.path.realpath`` of the unnormalised form finds and ``realpath(abspath(...))`` does not.  The lexical
    ``abspath`` form is added too (checking more spellings can only make a decision stricter)."""
    if path is None:
        return []
    text = _path_text(path)
    if not text:
        return []
    out = [text]
    for f in (lambda t: str(Path(t).absolute()), os.path.abspath):
        try:
            x = f(text)
        except (OSError, ValueError):
            continue
        if x not in out:
            out.append(x)
    return out


def path_local_only_reason(path: Any) -> Optional[str]:
    """Why ``path`` is local-only by its location, or None: ``'supplied path'`` when the path as given names a
    quarantine folder (``LOCAL_ONLY_PATH_MARKERS``, case-insensitive), ``'resolved path'`` when only its
    resolved form does (a symlink or Windows junction into ``05_Tier5_*`` / ``Quarantined`` /
    ``.local-nc-only``).  The resolved path itself is never returned (it is absolute).  ``path`` may also be a
    list / tuple of paths (every one is checked, e.g. ``gate_paths(p)``); the first reason found is returned."""
    if path is None:
        return None
    if isinstance(path, (list, tuple)):
        for q in path:
            why = path_local_only_reason(q)
            if why is not None:
                return why
        return None
    text = _path_text(path)
    if not text:
        return None
    if _marker_in(text):
        return "supplied path"
    res = resolved_path(text)
    if res is not None and _marker_in(res):
        return "resolved path (symlink or junction target)"
    if not os.path.isabs(text):
        # a relative path is resolved against the working directory without removing '..' first
        try:
            res = os.path.realpath(str(Path(text).absolute()))
        except (OSError, ValueError):
            res = None
        if res is not None and _marker_in(res):
            return "resolved path (symlink or junction target)"
    return None


def label_is_local_only(label: Any) -> bool:
    """The path gate for a label that is NOT a path the process opens as given: a string relative to some base
    (a file's path inside the exports root, a portable ``source_path`` / ``source_label``).  A relative label is
    judged on its own text only (a quarantine marker in it), never resolved against the working directory --
    which would make the decision depend on where the command is run from.  An absolute label gets the full
    gate (``path_is_local_only``).  Callers check the real path (as supplied and resolved) separately."""
    text = _path_text(label)
    if not text:
        return False
    if os.path.isabs(text):
        return path_is_local_only(text)
    return _marker_in(text)          # a relative label, or another OS's absolute spelling: its own text only


def path_is_local_only(path: Any) -> bool:
    """True when a path lies under a quarantined / Tier-5 / local-NC folder (build spec §6), judged on the path
    as supplied AND on its resolved form (so a symlink or Windows junction that looks open but points into
    ``05_Tier5_*`` is local-only, and so is a quarantine-named link to an open folder).  Pass the path as the
    caller received it (or ``gate_paths(p)``), not ``os.path.abspath(p)``: abspath removes '..' lexically, and
    ``<link>/..`` then no longer names the folder the OS opens."""
    return path_local_only_reason(path) is not None


def normalise_licence(licence: Any) -> str:
    """The form licence labels are compared in: copyright signs ('©', '℗', '(c)', '(p)', circled C / P) ->
    'copyright', NFKC, invisible format characters removed, every other character that is not a letter or digit
    (hyphen, any Unicode dash or minus sign, underscore, dot, slash, bracket, NBSP ...) a space, runs of spaces
    collapsed, case folded."""
    s = _COPYRIGHT_SIGNS_RE.sub(" copyright ", str(licence or ""))
    s = _TRADEMARK_SIGNS_RE.sub(" trademark ", s)
    s = unicodedata.normalize("NFKC", s)
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Cf")
    s = re.sub(r"[\W_]+", " ", s.casefold())
    return re.sub(r"\s+", " ", s).strip()


def _join_letters(text: str) -> str:
    """Runs of single-letter words re-joined: 'cc by n c 4 0' -> 'cc by nc 4 0' (a label spelt 'N.C.', 'N C')."""
    return re.sub(r"(?<!\S)[a-z](?: [a-z](?!\S))+", lambda m: m.group(0).replace(" ", ""), text)


def licence_match_text(licence: Any) -> str:
    """``normalise_licence`` text without the Creative Commons taglines ('no rights reserved' / 'some rights
    reserved') and with runs of single letters re-joined ('n c' -> 'nc'): what ``licence_verdict`` and
    ``versions.registry.licence_rank`` match."""
    text = re.sub(r"\s+", " ", _CC_TAGLINE_RE.sub(" ", normalise_licence(licence))).strip()
    return _join_letters(text)


def _label_outside_brackets(raw: str) -> Optional[str]:
    """``licence_match_text`` of the part of a label outside (balanced) brackets; None for unbalanced brackets."""
    s = unicodedata.normalize("NFKC", _COPYRIGHT_SIGNS_RE.sub(" copyright ", raw))
    prev = None
    while prev != s:
        prev, s = s, _BRACKETED_RE.sub(" ", s)
    if re.search(r"[()\[\]{}]", s):
        return None
    return licence_match_text(s)


_NEGATION_PREFIXES = r"no|non|not|un|anti|never|without|zero|nicht|kein|keine|ohne|sans|pas|sin|niet|geen|nao"
_JOIN_NEGATION_RE = re.compile(r"\b(%s) (?=\w)" % _NEGATION_PREFIXES)


def _squashed(text: str) -> str:
    """``text`` (``licence_match_text`` form) with each negation word joined to the word after it ('nicht
    kommerziell' -> 'nichtkommerziell', 'no mods' -> 'nomods'), so that ``_GLUED_RESTRICTED_RE`` sees spaced and
    glued forms alike, within words only (two ordinary words are never run together: 'Juno Free Press' stays
    three words)."""
    return _JOIN_NEGATION_RE.sub(r"\1", text)


def _unreadable_bracket_word(raw: str) -> Optional[str]:
    """The first all-lower-case word inside brackets of ``raw`` that is not in ``_BRACKET_NEUTRAL_WORDS`` (its
    letters only, digits removed: 'v3' -> 'v'), or None.  Capitalised, upper-case and mixed-case words (names,
    acronyms) and numbers pass; the Creative Commons taglines are removed first."""
    s = unicodedata.normalize("NFKC", _TRADEMARK_SIGNS_RE.sub(" trademark ", _COPYRIGHT_SIGNS_RE.sub(" copyright ", raw)))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Cf")
    for m in re.finditer(r"\(([^()]*)\)|\[([^\[\]]*)\]|\{([^{}]*)\}", s):
        inner = next(g for g in m.groups() if g is not None)
        inner = re.sub(r"(?i)\b(?:no|some)\W+rights\W+reserved\b", " ", inner)
        for tok in re.findall(r"[^\W_]+", inner):
            letters = "".join(ch for ch in tok if not ch.isdigit())
            if not letters or any(ch.isupper() for ch in letters):
                continue
            if letters.casefold() not in _BRACKET_NEUTRAL_WORDS:
                return tok
    return None


@lru_cache(maxsize=8192)
def _licence_verdict(raw: str) -> Tuple[str, str]:
    plain = re.sub(r"\s+", " ", _CC_TAGLINE_RE.sub(" ", normalise_licence(raw))).strip()
    text = _join_letters(plain)
    if not text:
        return LICENCE_UNKNOWN, "no licence label"
    for t in (plain, text):
        m = _RESTRICTED_RE.search(t)
        if m:
            return LICENCE_RESTRICTED, "explicit restriction %r" % m.group(0)
    for t in (plain, text):
        g = _GLUED_RESTRICTED_RE.search(_squashed(t))
        if g:
            return LICENCE_RESTRICTED, "explicit restriction written without separators (%r)" % g.group(0)
    link = stated_licence_link(raw)
    if link:
        return LICENCE_RESTRICTED, "a link stated as the licence that is no recognised open licence (%r)" % link
    if _OPEN_TOKEN_RE.search(plain) or _OPEN_TOKEN_RE.search(text):
        for t in (plain, text):
            n = _NEGATION_RE.search(t)
            if n:
                return LICENCE_RESTRICTED, "negated or excepted open licence (%r)" % n.group(0)
            c = _CONDITION_RE.search(t)
            if c:
                return LICENCE_RESTRICTED, "open licence with a condition on use (%r)" % c.group(0)
            g = _GLUED_CONDITION_RE.search(_squashed(t))
            if g:
                return LICENCE_RESTRICTED, "open licence with a condition on commercial use (%r)" % g.group(0)
    u = _UNCERTAIN_RE.search(text)
    if u or "?" in unicodedata.normalize("NFKC", raw):
        return LICENCE_UNKNOWN, "licence status stated as unknown or uncertain (%r)" % (u.group(0) if u else "?")
    if any(ch.isalpha() and ord(ch) > 127 for ch in text):
        return LICENCE_UNKNOWN, "letters outside ASCII after normalisation (not a recognisable licence name)"
    sym = next((ch for ch in unicodedata.normalize("NFKC", _COPYRIGHT_SIGNS_RE.sub(" ", raw))
                if ord(ch) > 127 and unicodedata.category(ch).startswith("S")), None)
    if sym is not None:
        return LICENCE_UNKNOWN, "a symbol outside ASCII (%r, U+%04X) the gate cannot read" % (sym, ord(sym))
    word = _unreadable_bracket_word(raw)
    if word is not None:
        return LICENCE_UNKNOWN, "a lower-case qualifier in brackets that is no attribution (%r)" % word
    head = _label_outside_brackets(raw)
    if head is None:
        return LICENCE_UNKNOWN, "unbalanced brackets"
    if not head or not _OPEN_EXPR_RE.fullmatch(head):
        return LICENCE_UNKNOWN, "no recognised open licence outside brackets (%r)" % head
    if _BASE_NON_OPEN_RE.search(raw) or not _BASE_OPEN_RE.search(raw):
        return LICENCE_UNKNOWN, "not open under the exact-spelling test of the earlier gate (only stricter)"
    return LICENCE_OPEN, "open licence named"


def explicit_restriction(text: Any) -> Optional[str]:
    """The explicit restriction ``text`` states (``_RESTRICTED_RE`` or a separator-less form,
    ``_GLUED_RESTRICTED_RE``: 'non-commercial use only', 'CC BY-NC 4.0', 'NonCommercial', '© 2020', 'all rights
    reserved' ...), or None.  For free text that is no licence label (notes, descriptions, attribution prose):
    unlike ``licence_verdict`` it ignores the negation / condition rules, which would close prose such as
    'CC BY 4.0: per-word English used as alignment dictionary'.  A hit always means ``licence_verdict``
    'restricted' too."""
    plain = re.sub(r"\s+", " ", _CC_TAGLINE_RE.sub(" ", normalise_licence(text))).strip()
    joined = _join_letters(plain)
    for t in (plain, joined):
        m = _RESTRICTED_RE.search(t) or _GLUED_RESTRICTED_RE.search(_squashed(t))
        if m:
            return m.group(0)
    link = stated_licence_link(text)
    if link:
        return "%s (a link stated as the licence that is no recognised open licence)" % link
    return None


#: A link-shaped token (review round 8, D3): a URL with a scheme or '//', a 'www.' host, a host with a path, or a host
#: alone under a common top-level domain ('example.org'); since review round 9 also an IPv4 address or 'localhost' with
#: a port or a path.  It ends at white space, a quote or a closing bracket; every part before the tail is bounded, so
#: a long word costs one pass (D4).
_LINK_END = "\\s\"'<>)\\]}\u201d\u2019\u00bb"
_COMMON_TLD = (r"(?:org|com|net|edu|gov|int|info|io|biz|eu|de|uk|il|fr|nl|es|it|ch|at|be|us|ca|au)")
_LINK_TOKEN = (r"(?:[a-z][a-z0-9+.\-]{0,30}:)?//[^%s]+|www\.[^%s]+"
               r"|[a-z0-9][a-z0-9-]{0,62}(?:\.[a-z][a-z0-9-]{0,62}){1,8}/[^%s]*"
               r"|[a-z0-9][a-z0-9-]{0,62}(?:\.[a-z][a-z0-9-]{0,62}){0,6}\.%s(?![\w-])"
               r"|(?:\d{1,3}\.){3}\d{1,3}(?::\d{1,5})?(?:/[^%s]*)?(?![\w.-])"
               r"|localhost(?::\d{1,5}(?:/[^%s]*)?|/[^%s]*)"
               % (_LINK_END, _LINK_END, _LINK_END, _COMMON_TLD, _LINK_END, _LINK_END, _LINK_END))
#: Read as a link only right after a licence word and punctuation (a heading: 'Licence: saints.bible', 'License:
#: mailto:rights@example.org'; review round 9): a host alone under any top-level domain of 2 to 24 letters, and a
#: 'mailto:', 'urn:', 'doi:', 'tel:' or 'data:' reference.
_HEADING_LINK_TOKEN = (r"[a-z0-9][a-z0-9-]{0,62}(?:\.[a-z0-9-]{1,63}){0,6}\.[a-z]{2,24}(?![\w-])"
                       r"|(?:mailto|urn|doi|tel|data):[^%s]+" % _LINK_END)
#: A licence word that is no part of a link or of a longer word (an '_' may come before it: 'the_licence'): any word
#: starting 'licens' / 'licenc' ('Licence', 'Licensed', 'Licensing', 'Licencia', 'Licença' once accents are set aside),
#: 'Licentie', 'Licentia', 'Lizenz...', 'Licenza', 'Nutzungsbedingungen', 'rights', 'terms of use', and the Hebrew
#: words for a licence (review round 9 widened the list).
_LICENCE_WORD = (r"(?<![/.\-])(?<![^\W_])(?:licen[cs]\w*|licenti[ae]\w*|lizenz\w*|licenza|nutzungsbedingungen|rights"
                 r"|terms of use|\u05e8\u05d9?\u05e9\u05d9\u05d5\u05df)\b")
#: The end of a sentence for the stated-link search: '. ' (not after 'e.g', 'i.e', 'cf', 'viz' or 'vs'), a blank
#: line, '!' or '?'.  The gap after a licence word may cross a single line break (review round 9).
_SENTENCE_END = r"(?<!\be\.g)(?<!\bi\.e)(?<!\bcf)(?<!\bviz)(?<!\bvs)\.\s|\n[^\S\n]*\n|[!?]"
_SENTENCE_END_RE = re.compile(_SENTENCE_END, re.I)
#: A link stated as the licence in free text (review round 7, C2; widened in rounds 8 and 9): after a licence word
#: (``_LICENCE_WORD``), the first link-shaped token (``_LINK_TOKEN``) within 80 characters of the same sentence (no
#: '. ', blank line, '!' or '?' in between: ``_SENTENCE_END``), or after nothing but punctuation and white space within
#: 60 characters (a heading: 'LICENSE\n=======\n<link>'; there also a ``_HEADING_LINK_TOKEN``), an opening quote or
#: bracket allowed before it: 'Licence: <link>', 'Licence URL: <link>', 'License <link>', 'Licence terms: <link>', 'The
#: licence for this text is <link>', 'The licence for this edition is\n<link>', 'Licence: [Our terms](<link>)',
#: 'Licence: "<link>"', '{"license": "<link>"}', 'License (<link>)', 'Licence \u2192 <link>', '@license <link>'.  The
#: gap is bounded and the token's parts are bounded (D4: linear time on any text).
_STATED_LINK_RE = re.compile(
    r"%s(?:[^\w]{0,60}?(?<![\w.@/-])[<(\[\"'\u201c\u2018\u00ab{]?\s{0,5}(%s|%s)"
    r"|(?:(?!%s)[^!?]){0,80}?(?<![\w.@/-])[<(\[\"'\u201c\u2018\u00ab{]?\s{0,5}(%s))"
    % (_LICENCE_WORD, _LINK_TOKEN, _HEADING_LINK_TOKEN, _SENTENCE_END, _LINK_TOKEN), re.I)
#: A key or attribute named like a licence or rights field, compound or prefixed ('licenseUrl', 'license_url',
#: 'data-license', 'dc:rights', 'cc:license', 'x-licence', since review round 9 also dotted: 'dcterms.license',
#: 'DC.rights', 'metadata.license'), then ':' or '=' and a link (review round 8, D3: JSON, JSON-LD, YAML or HTML
#: attributes written in a note); the bracket before a list of links is group 1.  The name's parts are bounded (D4).
_LICENCE_KEY_LINK_RE = re.compile(
    r"(?<![\w.@/:-])[@\w:.-]{0,30}?(?:licen[cs]|rights)[\w:.-]{0,30}?[\"'\u201d\u2019]?\s{0,5}[:=]\s{0,5}"
    r"([\[{(<]?)\s{0,5}[\"'\u201c\u2018]?\s{0,5}(%s)" % _LINK_TOKEN, re.I)
#: Every further link-shaped token after a stated link, in the rest of its sentence or list (review round 9, D3:
#: 'Licences: <CC BY deed>, <our terms>', 'Licence: <deed> plus the terms at <link>').
_REST_LINK_RE = re.compile(r"(?<![\w.@/-])(%s)" % _LINK_TOKEN, re.I)
#: How far after a stated link the rest of its sentence or list is read for further links.
_REST_SPAN = 160


#: Where a link-shaped token (``_LINK_TOKEN``, ``_HEADING_LINK_TOKEN``) can start, as the patterns above read it: no
#: letter, digit, '.', '@', '/' or '-' before it, then the bounded head of a token (its unbounded tail cut to one
#: character).  Zero-width, so overlapping starts are all found, each in bounded time (review round 8, D4).
_LINK_HEAD_RE = re.compile(
    r"(?<![\w.@/-])(?=(?:[a-z][a-z0-9+.\-]{0,30}:)?//[^%s]|www\.[^%s]"
    r"|[a-z0-9][a-z0-9-]{0,62}(?:\.[a-z][a-z0-9-]{0,62}){1,8}/"
    r"|[a-z0-9][a-z0-9-]{0,62}(?:\.[a-z0-9-]{1,63}){0,6}\.[a-z]{2,24}(?![\w-])"
    r"|(?:\d{1,3}\.){3}\d{1,3}|localhost[:/]|(?:mailto|urn|doi|tel|data):[^%s])" % (_LINK_END, _LINK_END, _LINK_END),
    re.I)
#: The licence words that start a ``_STATED_LINK_RE`` match, and the core of a key that starts a
#: ``_LICENCE_KEY_LINK_RE`` match.
_STATED_LINK_WORD_RE = re.compile(_LICENCE_WORD, re.I)
_LICENCE_KEY_CORE_RE = re.compile(r"licen[cs]|rights", re.I)


#: Cyrillic and Greek letters that look like Latin ones ('L\u0456cence' with a Cyrillic 'i'), read as those Latin
#: letters by ``_same_length_fold`` (review round 9).
_LATIN_LOOKALIKES = {ord(a): b for a, b in zip(
    "\u0430\u0435\u0456\u043e\u0440\u0441\u0455\u0458\u04bb\u0501\u0443\u0445\u0410\u0412\u0415\u0406\u041a"
    "\u041c\u041d\u041e\u0420\u0421\u0405\u0422\u0425\u03bf\u03b9\u0391\u0392\u0395\u0397\u0399\u039a"
    "\u039c\u039d\u039f\u03a1\u03a4\u03a7\u0396",
    "aeiopcsjhdyxABEIKMHOPCSTXoiABEHIKMNOPTXZ")}


def _same_length_fold(s: str) -> str:
    """``s`` with each accented letter replaced by its base letter and each Cyrillic or Greek letter that looks like a
    Latin one by that letter (``_LATIN_LOOKALIKES``), one character for one ('Lic\u00e8nce' -> 'Licence', 'Licen\u00e7a'
    -> 'Licenca'), so that positions found in the result hold in ``s`` (review round 9)."""
    out = []
    for ch in s:
        if ord(ch) < 128:
            out.append(ch)
            continue
        look = _LATIN_LOOKALIKES.get(ord(ch))
        if look is not None:
            out.append(look)
            continue
        d = unicodedata.normalize("NFKD", ch)
        out.append(d[0] if len(d) > 1 and d[0].isascii() and d[0].isalpha()
                   and all(unicodedata.combining(c) for c in d[1:]) else ch)
    return "".join(out)


def _stated_link_tokens(s: str) -> Iterable[str]:
    """The tokens ``_STATED_LINK_RE`` and then ``_LICENCE_KEY_LINK_RE`` find in ``s``, in the order and with the
    non-overlapping matches ``finditer`` gives, and after each the further link-shaped tokens of the rest of its
    sentence (or, after a key, of its bracketed list; ``_REST_LINK_RE``, at most ``_REST_SPAN`` characters: review
    round 9), in time linear in ``s`` (review round 8, D4): a pattern is tried only where a licence word or key has a
    link-shaped token start (``_LINK_HEAD_RE``) close enough after it to be part of one match (86 characters after a
    licence word; 64 after a key's 'licen' / 'rights'), so a long text of licence words and no link costs one pass.
    The text is searched with invisible format characters (a soft hyphen, a zero-width space) dropped, JSON's '\\/'
    read as '/', and accented letters set aside (``_same_length_fold``); the tokens come from the text as written
    otherwise."""
    from bisect import bisect_left
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Cf").replace("\\/", "/")
    f = _same_length_fold(s)
    heads = [m.start() for m in _LINK_HEAD_RE.finditer(f)]
    if not heads:
        return

    def near(lo: int, hi: int) -> bool:
        i = bisect_left(heads, lo)
        return i < len(heads) and heads[i] <= hi

    def rest(start: int, end_at: Optional[str]) -> Iterable[str]:
        stop = min(len(f), start + _REST_SPAN)
        if end_at is not None:
            k = f.find(end_at, start, stop)
            stop = k if k >= 0 else stop
        e = _SENTENCE_END_RE.search(f, start, stop)
        for t in _REST_LINK_RE.finditer(f, start, e.start() if e else stop):
            yield s[t.start(1):t.end(1)]
    pos = 0
    for w in _STATED_LINK_WORD_RE.finditer(f):
        if w.start() < pos or not near(w.end(), w.end() + 86):
            continue
        m = _STATED_LINK_RE.match(f, w.start())
        if m:
            pos = m.end()
            g = 1 if m.group(1) is not None else 2
            yield s[m.start(g):m.end(g)]
            yield from rest(m.end(), None)
    pos = tried = 0
    for c in _LICENCE_KEY_CORE_RE.finditer(f):
        if c.start() < pos or not near(c.start(), c.start() + 64):
            continue
        for start in range(max(pos, tried, c.start() - 30), c.start() + 1):
            m = _LICENCE_KEY_LINK_RE.match(f, start)
            if m:
                pos = m.end()
                yield s[m.start(2):m.end(2)]
                if m.group(1) == "[":
                    yield from rest(m.end(), "]")
                break
        tried = max(tried, c.start() + 1)


def stated_licence_link(text: Any) -> Optional[str]:
    """The first link ``text`` states as its licence that is not on the allow-list of open licence URLs
    (``open_licence_url``: a Creative Commons CC BY / BY-SA deed or legal code, CC0, the Public Domain Mark ...), or
    None.  A link is stated as the licence (``_STATED_LINK_RE``, ``_LICENCE_KEY_LINK_RE``) when it is the first
    link-shaped token after a licence word within the same line and sentence ('Licence: <link>', 'Licence URL:
    <link>', 'The licence for this text is <link>', 'Licensed under the terms at <link>', 'Licence: [terms](<link>)',
    'License "<link>"', 'Licence\\n<link>', 'dc:rights <<link>>'), or the value of a key or attribute named like a
    licence or rights field ('"license": "<link>"', 'licenseUrl=<link>'), with or without a scheme.  The search takes
    time linear in the text (``_stated_link_tokens``, review round 8, D4).  A link stated as the licence names that
    licence: a custom terms page, a host with or without a path ('example.org'), an archive copy or an escaped form of
    a deed is no licence the gate can read, so it never opens anything (review rounds 7 and 8).  'Licence: CC BY 4.0'
    (no link), 'Licence: creativecommons.org/publicdomain/zero/1.0/' and 'Licensed under CC0. See
    https://www.sefaria.org/about' (another sentence) give None."""
    for found in _stated_link_tokens(str(text or "")):
        tok = found.rstrip(".,;:!)]}>")
        url = tok if is_url(tok) else "https://" + tok.lstrip("/")
        if not open_licence_url(url):
            return tok[:200]
    return None


#: Words of a format identifier or a key naming a file that state who may use the material or that it is not
#: released ('v3-staff', 'grc-private', 'v3-personal', 'v3-unreleased', 'v3-beta'): ``identifier_restriction``.
_IDENTIFIER_WORDS = frozenset({
    "staff", "team", "members", "member", "subscribers", "subscriber", "secret", "confidential", "proprietary",
    "unreleased", "unpublished", "nonpublic", "embargo", "embargoed", "beta", "alpha", "preview", "prerelease",
    "trial", "restricted", "limited", "licensed", "licenced", "owner", "owners", "only", "copyright", "rights"})


def identifier_restriction(value: Any) -> Optional[str]:
    """What a format identifier ('saints-concordance-pack/v3') or a key naming a file ('saints-concordance-grc.json.gz',
    'grc') states about the material, or None: an explicit restriction (``explicit_restriction``: 'cc-by-nc-4.0',
    'allrightsreserved', 'researchonly'), or one of its words or word pairs naming who may see the material, the
    layer's own decision or an unreleased state (``_IDENTIFIER_WORDS``, ``_LOCAL_VALUES``, ``_LAYER_VALUE_RE``:
    'private', 'internal', 'staff', 'personal', 'secret', 'unreleased', 'beta', 'local-only', 'tier5') or an
    unsettled status (``_UNCERTAIN_RE``: 'draft', 'pending').  An identifier names a format or a file, so such a word
    can only be read as a statement about the material, and it closes (review rounds 6 and 7)."""
    hit = explicit_restriction(value)
    if hit:
        return hit
    words = licence_match_text(value).split()
    for w in words + [" ".join(p) for p in zip(words, words[1:])]:
        if (w in _IDENTIFIER_WORDS or w in _LIMITED_USE_WORDS or w in _LOCAL_VALUES or _LAYER_VALUE_RE.fullmatch(w)
                or _UNCERTAIN_RE.fullmatch(w)):
            return w
    return None


#: Values read as a yes / no flag (``flag_value``; any case, trailing '.', '!', ',', ';', ':' ignored).
_FLAG_YES = frozenset({"true", "yes", "y", "t", "on", "yep", "ja", "oui", "si", "sí", "wahr", "vrai", "✓", "✔",
                       "☑"})
_FLAG_NO = frozenset({"false", "no", "n", "f", "off", "none", "never", "nope", "nein", "nicht", "falsch", "non", "nee",
                      "denied", "refused", "disallowed", "✗", "✘", "×", "✕", "❌", "☒"})
#: 'No' answers that may only state a quantity ('modifications': 'none', 'copies': 0 -- none were made): read as a
#: quantity (``_answer``), which keeps a source open only below a key naming what was done to the work
#: (``_DESCRIPTIVE_NOUNS``) or a restriction key ('restrictions': 'none'); below any other key naming a permission
#: ('commercial_use': 'none', 'sharing': 'none') it is 'not permitted'.
_FLAG_WEAK_NO = frozenset({"none"})
#: Answers stating a permission as unknown ('n/a', 'unknown', '?'): below a key naming a permission or a restriction
#: the permission is not established, so the source is closed (fail closed).
_FLAG_UNCERTAIN = frozenset({"n/a", "n a", "na", "unknown", "unclear", "uncertain", "unsure", "undetermined",
                             "unspecified", "not specified", "not stated", "not known", "tbd", "tba", "?", "??"})
#: A word naming a permission, matched against whole words of a key (camelCase split): commercial use in any
#: spelling, derivatives, modification, adaptation, remixing, (re)distribution, sharing, (re)sale, reuse, copying,
#: also as an '-able' adjective ('redistributable', 'shareable', 'reusable', 'copyable'), and publishing
#: ('publish', 'publishable', 'can_publish').  'share alike', 'copyright' and 'copyleft' are no permissions.
_PERMISSION_WORD_RE = re.compile(
    r"(?:comm?er[cz]|kommerz|komerz|comerc)\w*|(?:re)?distribut(?:e|es|ing|ion|ions|able)|derivs?|derivatives"
    r"|modif(?:y|ies|ying|ication|ications|iable)|adapt(?:s|ing|ation|ations|able)?|remix(?:es|ing|able)?"
    r"|shar(?:e|es|ing|eable|able)|(?:re)?sales?|(?:re)?sell(?:s|ing|able)?|reus(?:e|es|ing|able)"
    r"|cop(?:y|ies|ying|yable|iable)|(?:re)?publish(?:es|ing|able)?")
#: Other actions on the text (review round 5, repair 4): reproduction, translation, printing, mirroring, display,
#: publication, broadcasting, use for profit ('reproduction_allowed', 'can_reproduce', 'may_translate',
#: 'printing_allowed', 'online_display', 'for_profit_use').  A key holding one of these closes the source when it is
#: answered 'no', 'none', 0, an unknown or an explained answer (``_scalar_flag_restriction``); with an allow word
#: beside it ('reproduction_allowed') it is a permission like any other.
_ACTION_WORD_RE = re.compile(
    r"reproduc(?:e|es|ed|ing|tion|tions|ible)|translat(?:e|es|ing|ion|ions|able)|print(?:s|ing|able)?"
    r"|mirror(?:s|ing|ed)?|display(?:s|ing|able|ed)?|publication|publications|broadcast(?:s|ing)?|profit"
    r"|redistributed|distributed|reproduced|monet[iy][sz](?:e|es|ed|ing|ation)|quot(?:e|es|ing|ation|ations)"
    r"|excerpt(?:s|ing)?|transmi(?:t|ts|tting|ssion|ssions)|download(?:s|ing|able)?|hosting|upload(?:s|ing)?"
    r"|embed(?:s|ding)?|scrap(?:e|es|ing)|crawl(?:s|ing)?|mining|training|sublicens(?:e|es|ing)"
    r"|lend(?:s|ing)?|rent(?:s|al|ing)?|perform(?:s|ance|ing)?|exploit(?:s|ation|ing)?")
#: The same words naming a state of the work ('modified': false = not modified; 'isDerivative', 'hasSharedRoots'):
#: a permission only when the key also holds an allow word ('modifiedVersionsAllowed').
_STATE_WORD_RE = re.compile(r"modified|adapted|remixed|shared|(?:re)?distributed|derived|derivative|reused|copied"
                            r"|(?:re)?sold|(?:re)?published")
#: Words naming an open status: a permission only when every other word of the key is a filler or allow word
#: ('isOpen', 'openAccess'; not 'free_text', and not 'public_domain', which says whether the work is in the public
#: domain, not whether it may be used).
_OPEN_STATUS_WORDS = frozenset({"open", "free", "public", "libre"})
_ALLOW_WORDS = frozenset({"allow", "allows", "allowed", "allowing", "allowable", "permit", "permits", "permitted",
                          "permission", "permissions", "can", "may", "ok", "okay", "granted", "authorised",
                          "authorized", "enabled"})
_FLAG_FILLER_WORDS = frozenset({"is", "has", "are", "be", "been", "use", "uses", "usage", "used", "access",
                                "source", "licence", "license", "licensed", "licenced", "content", "data", "work",
                                "works", "for", "to", "the", "a", "an", "of", "by", "in", "on", "flag", "status",
                                "rights", "right"})
#: Words that make a key name an activity a licence permits ('use', 'rights', 'purpose', commerce in any spelling;
#: with ``_ALLOW_WORDS`` and the '-able' permission adjectives): only such a key reads a quantity answer ('none',
#: 0) or an unknown answer ('n/a') as a flag.  'modifications', 'adaptations', 'copies', 'sharing' alone may
#: describe what was done ('modifications': 'none').
_ACTIVITY_WORDS = frozenset({"use", "uses", "usage", "purpose", "purposes", "rights", "right"})
_COMMERCE_WORD_RE = re.compile(r"(?:comm?er[cz]|kommerz|komerz|comerc)\w*")
#: A key whose first word is one of these describes the work ('hasCopies', 'hasModifications'), unless it also
#: names an activity ('hasCommercialRights').
_STATE_PREFIXES = frozenset({"has", "have", "had"})
#: A key made only of these words (or an empty key) is a generic yes / no ('allowed', 'permitted', 'value',
#: 'status', 'answer'): it is read with the words of the key above it and of its descriptor siblings
#: ('commercial_use': {'allowed': false}; {'commercial_use': {'status': 'no'}}; {'type': 'commercial', 'allowed':
#: false}; {'permission': 'commercial', 'status': 'denied'}).  Alone ('status': 'locked') it states nothing.
_GENERIC_FLAG_WORDS = frozenset({"allowed", "allow", "permitted", "permit", "ok", "okay", "granted", "enabled",
                                 "value", "flag", "is", "can", "may", "status", "state", "answer", "setting",
                                 "settings", "option", "decision", "choice", "response", "verdict"})
#: Sibling keys whose string value says what a generic flag is about.
_DESCRIPTOR_KEYS = frozenset({"type", "name", "kind", "category", "use", "usage", "right", "permission", "action",
                              "activity", "purpose", "scope", "label", "id", "what"})
#: A key with one of these words holds counts, not flags: a number below it is never read as yes / no ('counts',
#: 'totals', 'stats', 'measured', 'coverage', 'excluded_by_reason').
_COUNT_WORDS = frozenset({"count", "counts", "counted", "counter", "counters", "total", "totals", "tally", "tallies",
                          "stat", "stats", "statistics", "summary", "summaries", "number", "numbers", "num",
                          "measured", "measures", "metrics", "coverage", "frequency", "frequencies", "histogram",
                          "breakdown", "reason", "reasons"})
#: A key whose entries are restrictions ('restrictions', 'limitations', 'prohibited', 'not_allowed'): a short entry
#: naming a permission ('commercial use') states a restriction (``listed_restriction``), and so does a flag naming a
#: permission set to yes below it ('restrictions': {'commercial': true}).
_RESTRICTION_LIST_RE = re.compile(r"\b(?:restrict\w*|limitations?|limits?|prohibit\w*|forbid\w*|forbidden"
                                  r"|disallow\w*|banned|not (?:allowed|permitted)|exclusions?|excluded|excludes?"
                                  r"|exceptions?|except|excepted|cannot|can t|must not|may not|denied)\b")
#: The uses a 'permitted_use' / 'allowed_uses' field may name that are limited ones: such a field naming only these
#: ('research', ['academic', 'teaching']) permits nothing else, so it states a restriction.
_LIMITED_USE_WORDS = frozenset({"research", "academic", "personal", "private", "educational", "education", "study",
                                "studies", "scholarly", "scholarship", "teaching", "classroom", "internal",
                                "evaluation", "church", "liturgical", "ministry", "devotional", "worship",
                                "nonprofit", "noncommercial", "individual", "home", "reference", "review"})
_LIMITED_USE_FILLER = frozenset({"and", "or", "only", "use", "uses", "usage", "purpose", "purposes", "for", "non",
                                 "not", "profit", "commercial", "the", "a", "an", "of", "in", "on"})
#: Words that, beside a permission word in a key, deny or exclude it ('commercial_use_excluded',
#: 'redistribution_banned', 'commercial_use_denied', 'exclude_commercial_use', 'pas_d_utilisation_commerciale'): such
#: a key states a restriction, so any answer but a plain 'no' below it is restricted.
_DENIAL_WORDS = frozenset({"no", "non", "not", "never", "without", "nicht", "kein", "keine", "ohne", "sans", "pas",
                           "sin", "niet", "geen", "nao", "exclude", "excluded", "excludes", "excluding", "exclusion",
                           "exclusions", "ban", "bans", "banned", "deny", "denies", "denied", "block", "blocks",
                           "blocked", "bar", "bars", "barred", "refuse", "refuses", "refused", "withhold",
                           "withholds", "withheld", "revoke", "revokes", "revoked", "cannot", "disabled",
                           "unauthorised", "unauthorized", "forbid", "forbids"})
#: Nouns naming what was done to the work: 'none' or 0 below a key made only of these (and filler words) is a
#: quantity ('modifications': 'none', 'copies': 0) and so is any short text ('modifications': 'spelling only'); every
#: other key naming a permission ('derivatives', 'redistribution', 'sharing', 'adaptations') reads 'none' / 0 as 'no'.
_DESCRIPTIVE_NOUNS = frozenset({"modification", "modifications", "change", "changes", "copy", "copies", "edit",
                                "edits", "correction", "corrections"})
#: The only short answers (besides a yes word and an open licence label) that keep a source open below a key naming a
#: permission ('commercial_use': 'allowed').  Any other answer -- 'no', 'none', 0, 'n/a', 'No (contact the owner)',
#: 'ask the publisher', 'excluded', 'not granted', 'local_only', and since repair 4 'free', 'open', 'public', 'any',
#: 'all' (they do not say the permission is given) -- closes it.  Below a key about who may see the material
#: ('distribution', 'visibility', 'access') 'open' and 'public' are an open status.
_OPEN_ANSWER_WORDS = frozenset({"yes", "y", "true", "allowed", "allow", "permitted", "permit", "granted", "ok",
                                "okay", "unrestricted", "unlimited"})
#: Words of a key whose value states who may see the material ('distribution', 'visibility', 'access'): with a
#: local-only value (``_LOCAL_VALUES``) it states a restriction.
_STATUS_KEY_WORDS = frozenset({"distribution", "visibility", "access", "availability", "audience", "release"})
_LOCAL_VALUES = frozenset({"local", "local only", "localonly", "private", "restricted", "internal", "closed",
                           "offline", "unpublished", "embargoed", "quarantined", "quarantine", "hidden", "not public",
                           "nonpublic", "non public", "members only", "confidential", "proprietary", "tier 5"})
#: A value stating the layer's own local-only decision under any key ('local_only', 'Tier 5', 'quarantined').
_LAYER_VALUE_RE = re.compile(r"(?:local ?only|tier ?(?:[5-9]|[1-9]\d+)|quarantined?)(?: local ?only)?")
#: Field-name words that name a rights field ('licence', 'terms', 'usage', 'permissions' ...): a yes / no, a
#: number or an unknown answer where such a field's statement belongs ('terms': false, 'rights': 'unknown') is no
#: readable statement, so it closes the source.
_RIGHTS_FIELD_WORDS = frozenset({"licence", "license", "licences", "licenses", "licensing", "licenced", "licensed",
                                 "rights", "right", "terms", "term", "usage", "use", "uses", "permission",
                                 "permissions", "spdx", "condition", "conditions", "restriction", "restrictions",
                                 "restrict", "copyright", "copyrights"})
#: Field-name words whose field lists restrictions ('copyright', 'restrictions', 'conditions'): 'none' / false there
#: states that there are none.
_RESTRICTING_FIELD_WORDS = frozenset({"restriction", "restrictions", "restrict", "condition", "conditions",
                                      "copyright", "copyrights"})
#: A key naming a licence label ('licence', 'license_name', 'spdx'): its strings are labels, judged in full by the
#: callers; only a yes / no or a number there is judged here.
_LABEL_KEY_WORDS = frozenset({"licence", "license", "licences", "licenses", "spdx"})
_LABEL_KEY_OTHER = frozenset({"label", "labels", "name", "names", "id", "ids", "type", "code", "title", "file",
                              "default", "global", "manifest", "all", "common", "owner", "sefaria", "version", "the",
                              "of"})


def _key_words(key: Any) -> List[str]:
    """A key's (or a short text's) words: camelCase split, then ``licence_match_text`` ('allowCommercialUse' ->
    ['allow', 'commercial', 'use'])."""
    return licence_match_text(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", str(key))).split()


def _activity_key(words: Sequence[str]) -> bool:
    """True when ``words`` name an activity a licence permits, not only a thing done to the work: an allow word, a
    use / rights / purpose word, a commerce word or an '-able' permission adjective ('commercial_use',
    'allowModifications', 'redistributable'; not 'modifications', 'copies', 'sharing')."""
    return any(w in _ALLOW_WORDS or w in _ACTIVITY_WORDS or _COMMERCE_WORD_RE.fullmatch(w)
               or (w.endswith(("able", "ible")) and _PERMISSION_WORD_RE.fullmatch(w)) for w in words)


def names_permission(words: Sequence[str]) -> bool:
    """True when ``words`` (``_key_words`` of a key or a short text) name a permission: a permission word
    (``_PERMISSION_WORD_RE``; 'share' followed by 'alike' is none; 'derivative works'); a state word
    (``_STATE_WORD_RE``: 'modified', 'shared', 'derivative') only with an allow word beside it; an open-status word
    ('open', 'free', 'public') only with nothing but filler and allow words beside it.  A key starting with 'has'
    ('hasCopies') describes the work unless it names an activity (``_activity_key``)."""
    allow = any(w in _ALLOW_WORDS for w in words)
    if words and words[0] in _STATE_PREFIXES and not _activity_key(words):
        return False
    for i, w in enumerate(words):
        nxt = words[i + 1] if i + 1 < len(words) else ""
        if w.startswith("shar") and nxt == "alike":
            continue
        if (w == "derivative" and nxt == "works") or _PERMISSION_WORD_RE.fullmatch(w):
            return True
        if allow and _STATE_WORD_RE.fullmatch(w):
            return True
    return any(w in _OPEN_STATUS_WORDS for w in words) and all(
        w in _OPEN_STATUS_WORDS or w in _FLAG_FILLER_WORDS or w in _ALLOW_WORDS for w in words)


def _flag_shaped(words: Sequence[str]) -> bool:
    """True when every word of a key is a permission, state, open-status, allow, filler or restriction word
    ('commercial_use', 'allowCommercialUse', 'noncommercial', 'nc'; not 'nc_versions' or 'untagged_share_of_tokens'):
    only such a key reads 0 / 1 as a flag."""
    for w in words:
        if (w in _FLAG_FILLER_WORDS or w in _ALLOW_WORDS or w in _OPEN_STATUS_WORDS or w in ("no", "non", "not")
                or _PERMISSION_WORD_RE.fullmatch(w) or _STATE_WORD_RE.fullmatch(w) or explicit_restriction(w)):
            continue
        return False
    return bool(words)


def _flag_word(value: Any) -> Optional[str]:
    """A string value as a flag word: stripped, case folded, trailing '.', '!', ',', ';', ':' removed."""
    if not isinstance(value, str):
        return None
    return value.strip().casefold().rstrip(".!,;:").strip()


def flag_value(value: Any) -> Optional[bool]:
    """``value`` read as a yes / no word: a JSON boolean, or a word of ``_FLAG_YES`` ('true', 'yes', 'y', 't', 'on',
    'ja', 'oui', '✓' ...) or ``_FLAG_NO`` ('false', 'no', 'n', 'f', 'off', 'none', 'never', 'nope', 'nein', 'falsch',
    'denied', 'refused', '✗' ...) in any case, trailing punctuation ignored ('No.'); else None.  Numbers are read by
    ``flag_of``."""
    if isinstance(value, bool):
        return value
    w = _flag_word(value)
    if w in _FLAG_YES:
        return True
    if w in _FLAG_NO:
        return False
    return None


def _uncertain_answer(value: Any) -> bool:
    """True for an answer stating a permission as unknown ('n/a', 'unknown', 'unclear', '?': ``_FLAG_UNCERTAIN``)."""
    w = _flag_word(value)
    return w is not None and (w in _FLAG_UNCERTAIN or licence_match_text(w) in _FLAG_UNCERTAIN)


def counting_key(key: Any) -> bool:
    """True when the numbers below ``key`` are counts, not flags (a word of ``_COUNT_WORDS``: 'counts',
    'totals', 'stats', 'measured', 'coverage', 'excluded_by_reason')."""
    return any(w in _COUNT_WORDS for w in _key_words(key))


def flag_of(key: Any, value: Any, *, counting: bool = False) -> Optional[bool]:
    """The scalar ``value`` of ``key`` read as a yes / no flag, else None: a word (``flag_value``), or 0 / 1 (a JSON
    integer or float, or the string '0' / '1' / '0.0' / '1.0') when every word of the key is a flag word
    (``_flag_shaped``: 'commercial_use', 'noncommercial'; not 'nc_versions') and the key is not below a count key
    (``counting``)."""
    f = flag_value(value)
    if f is not None or counting:
        return f
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value in (0, 1):
        n = bool(value)
    elif isinstance(value, str) and value.strip() in ("0", "1", "0.0", "1.0"):
        n = value.strip() in ("1", "1.0")
    else:
        return None
    return n if _flag_shaped(_key_words(key)) else None


def descriptor_words(mapping: Any) -> List[str]:
    """The string values of a mapping's descriptor keys ('type', 'name', 'use', 'kind' ...: ``_DESCRIPTOR_KEYS``),
    which say what a generic flag beside them ('allowed': false) is about."""
    if not isinstance(mapping, Mapping):
        return []
    return [v.strip() for k, v in mapping.items()
            if isinstance(v, str) and v.strip() and normalise_licence(k) in _DESCRIPTOR_KEYS][:4]


def limited_use_restriction(key: Any, value: Any) -> Optional[str]:
    """The restriction a field listing the permitted uses states when it names only limited ones
    ('permitted_use': 'research', 'allowedUses': ['academic', 'teaching'], 'use_permitted': 'personal use only',
    'usage': 'internal', 'use': 'research'), as a label ``licence_verdict`` calls 'restricted'; else None.  The key
    names uses: a use / purpose word, every other word an allow or filler word, and no permission or restriction word
    ('commercial_use_allowed' is a flag); every entry is made of ``_LIMITED_USE_WORDS`` ('research', 'academic',
    'personal', 'educational', 'internal' ...) and connectors."""
    words = _key_words(key)
    if not any(w in ("use", "uses", "usage", "purpose", "purposes") for w in words) or not all(
            w in _ALLOW_WORDS or w in _FLAG_FILLER_WORDS or w in ("purpose", "purposes") for w in words):
        return None
    if any(_PERMISSION_WORD_RE.fullmatch(w) for w in words) or explicit_restriction(" ".join(words)):
        return None
    entries = [value] if isinstance(value, str) else list(value) if isinstance(value, (list, tuple)) else []
    if not entries or not all(isinstance(e, str) and e.strip() for e in entries):
        return None
    for e in entries:
        ew = _key_words(e)
        if not any(w in _LIMITED_USE_WORDS for w in ew) or not all(
                w in _LIMITED_USE_WORDS or w in _LIMITED_USE_FILLER for w in ew):
            return None
    return "%s: %s (only a limited use is permitted: restricted)" % (
        str(key), json.dumps(value, ensure_ascii=False)[:200])


def flag_restriction(key: Any, value: Any, *, parent: Any = None, siblings: Sequence[str] = (),
                     counting: bool = False) -> Optional[str]:
    """The restriction a yes / no or other short answer states, as a label ``licence_verdict`` calls 'restricted',
    or None.  A structural, fail-closed rule: below a key that is about rights, an answer whose meaning is not
    positively recognised as open closes the source; only a short allowlist of answers keeps it open.

    The value is read by ``_answer`` (a list, nested or not: each of its scalar values; an object is judged key by
    key by the callers): 'yes', 'no', 'quantity' ('none', 0), 'unknown' ('n/a', '?'), 'explained' (a yes / no word
    with more text: 'No (contact the owner)', 'no - ask first'), 'short' (any other text of at most six words) or
    nothing (prose, a URL, another number, null; a number below a count key, ``counting``, is a count).  The key is
    read in words, camelCase split; a generic key ('allowed', 'value', 'status', 'answer', '': ``_GENERIC_FLAG_WORDS``)
    is read together with ``parent`` (the key above it) and ``siblings`` (``descriptor_words`` of its mapping).

    * The layer's own statements close under any key (``_layer_restriction``): 'tier' above 4 or unreadable,
      'local_only' / 'Tier 5' / 'quarantined' as a value, a local-only value below 'distribution' / 'visibility' /
      'access'.
    * A key stating a restriction (``_restriction_key``: 'noncommercial', 'nc', 'study_only', 'private',
      'internal_use', 'quarantine', a permission beside a denial word -- 'commercial_use_excluded',
      'redistribution_banned', 'exclude_commercial_use' --, or a permission below a restriction key --
      'restrictions': {'commercial': ...}): only a plain 'no' ('none', 0, false) keeps the source open; 'yes', an
      unknown or explained answer and any short text close it.  A field-name key of this kind ('copyright',
      'conditions') holding a short text (a holder's name) is left to the callers' text rules.
    * A key naming a permission (``names_permission``: 'commercial_use', 'redistribution', 'derivatives',
      'sharing', 'publishable', 'allowCommercialUse', 'isOpen'; not a state of the work such as 'modified',
      'isDerivative', 'hasCopies' or 'public_domain'): only 'yes', a short answer made of ``_OPEN_ANSWER_WORDS``
      ('allowed', 'permitted', 'open') or an open licence label keeps it open.  'no', 'none', 0, an unknown or
      explained answer and any other short text ('ask the publisher', 'excluded', 'local_only', 'nur mit
      Genehmigung') close it.  Only a key naming what was done to the work (``_DESCRIPTIVE_NOUNS``:
      'modifications', 'copies') reads 'none' / 0 and short text as a description ('modifications': 'none').
    * A field-name key naming a rights field (``_RIGHTS_FIELD_WORDS``: 'terms', 'rights', 'usage', 'permissions',
      'licence'): a yes / no, a number, an unknown or explained answer where its statement belongs closes the source
      ('none' / false below 'copyright', 'restrictions' or 'conditions' states that there are none); a short text
      there is a statement the callers judge as a label or rights text.
    * A field listing the permitted uses that names only limited ones (``limited_use_restriction``: 'permitted_use':
      'research', 'usage': 'internal').

    The returned text names the key and value and ends in 'restricted' or 'not permitted', so it is a restriction
    under ``explicit_restriction`` and ``licence_verdict`` alike.  Nothing here opens a source: the labels decide."""
    limited = limited_use_restriction(key, value)
    if limited:
        return limited
    if isinstance(value, (list, tuple)):
        stack = list(value)
        while stack:
            x = stack.pop(0)
            if isinstance(x, (list, tuple)):
                stack[:0] = list(x)
            elif not isinstance(x, Mapping):
                t = _scalar_flag_restriction(key, x, parent=parent, siblings=siblings, counting=counting)
                if t:
                    return t
        return None
    return _scalar_flag_restriction(key, value, parent=parent, siblings=siblings, counting=counting)


def _answer(key: Any, value: Any, *, counting: bool) -> Optional[str]:
    """How a scalar answers a flag key: 'yes', 'no', 'quantity' ('none', or 0 below a flag-shaped key: it may say how
    many), 'unknown' ('n/a', 'unknown', '?'), 'explained' (a yes / no / unknown word followed by more text: 'No
    (contact the owner)', 'no - ask first', 'Yes, with permission'), 'short' (any other text of at most six words,
    symbols included), or None (no answer: a URL, an empty string, null, another number; prose of more than six
    words is 'prose').  Below a count key (``counting``) a number is a count, never an answer; a word keeps its
    reading there (review round 5, repair 4: a count key exempts numbers only)."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, (int, float)):
        if counting or value not in (0, 1) or not _flag_shaped(_key_words(key)):
            return None
        return "yes" if value == 1 else "quantity"
    if not isinstance(value, str) or not value.strip():
        return None
    w = _flag_word(value)
    if w in ("0", "0.0", "1", "1.0"):
        if counting or not _flag_shaped(_key_words(key)):
            return None
        return "yes" if w.startswith("1") else "quantity"
    if w in _FLAG_YES:
        return "yes"
    if w in _FLAG_WEAK_NO:
        return "quantity"
    if w in _FLAG_NO:
        return "no"
    if counting and re.fullmatch(r"[+-]?\d+(?:[.,]\d+)?%?", w or ""):
        return None
    if _uncertain_answer(value):
        return "unknown"
    if is_url(value):
        return None
    words = licence_match_text(value).split()
    if len(words) > 1 and (words[0] in _FLAG_YES or words[0] in _FLAG_NO or words[0] in _FLAG_UNCERTAIN):
        return "explained"
    return "short" if len(words) <= 6 else "prose"


def _restriction_key(words: Sequence[str]) -> Optional[str]:
    """What a key (its words) states as a restriction, or None: an explicit restriction ('noncommercial', 'nc',
    'study_only', 'commercial_use_prohibited'), a permission beside a denial word (``_DENIAL_WORDS``:
    'commercial_use_excluded', 'redistribution_banned', 'pas_d_utilisation_commerciale'), a limited use ('internal_use',
    'research_purposes'), the layer's own local-only words ('quarantine', 'tier5', 'Tier-5', 'tier_5', 'local_only')
    or 'private'."""
    text = " ".join(words)
    hit = explicit_restriction(text)
    if hit:
        return hit
    if names_permission(words) and any(w in _DENIAL_WORDS for w in words):
        return "a permission denied or excluded"
    if (any(w in _LIMITED_USE_WORDS for w in words)
            and any(w in ("use", "uses", "usage", "purpose", "purposes", "only") for w in words)
            and not any(w in _ALLOW_WORDS for w in words) and not names_permission(words) and all(
                w in _LIMITED_USE_WORDS or w in _LIMITED_USE_FILLER or w in _FLAG_FILLER_WORDS for w in words)):
        return "a limited use"
    if any(w.startswith("quarantin") or w in ("tier5", "localonly") for w in words) or re.search(
            r"\blocal only\b|\btier ?(?:[5-9]|[1-9]\d+)\b", text):
        return "local only"
    if [w for w in words if w not in ("is", "flag", "status")] == ["private"]:
        return "private"
    return None


#: The layer's own local-only statement anywhere in a value ('local_only', 'local only (tier 5)', 'Tier 5',
#: 'local-only (Tier 5)', 'quarantined'), searched in ``licence_match_text`` form.
_LAYER_VALUE_SEARCH_RE = re.compile(r"\blocal ?only\b|\btier ?(?:[5-9]|[1-9]\d+)\b|\bquarantin")


def _layer_restriction(words: Sequence[str], value: Any) -> Optional[str]:
    """The layer's own local-only statement in a key / value pair, or None: a 'tier' key holding anything but a
    tier from 1 to 4 ('tier': 5, 'tier': 'Tier 5', 'tier': 'unknown', 'tier': '4 (pending 5)': every number in the
    value must lie from 1 to 4); a value stating the layer's decision anywhere in it, under any key ('local_only',
    'local only (tier 5)', 'Tier 5', 'quarantined': ``_LAYER_VALUE_SEARCH_RE``); a local-only value (``_LOCAL_VALUES``:
    'local', 'private', 'internal', 'closed' ...) below a key about who may see the material ('distribution',
    'visibility', 'access', 'access_level': ``_STATUS_KEY_WORDS``)."""
    content = [w for w in words if w in _STATUS_KEY_WORDS
               or (w not in _FLAG_FILLER_WORDS and w not in ("level", "mode", "setting", "the"))]
    if isinstance(value, str):
        v = licence_match_text(value)
        if _LAYER_VALUE_SEARCH_RE.search(v):
            return "local-only statement"
        if content and all(w in _STATUS_KEY_WORDS for w in content) and v in _LOCAL_VALUES:
            return "local-only statement"
    if "tier" in content and all(w in ("tier", "distribution", "licence", "license") for w in content):
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if isinstance(value, bool):
            return "tier statement"
        if isinstance(value, (int, float)):
            nums: List[float] = [value]
        else:
            nums = [int(n) for n in re.findall(r"\d+", licence_match_text(value))]
        if not nums or any(not 1 <= n <= 4 for n in nums):
            return "tier statement"
    return None


def _allow_thing(words: Sequence[str]) -> bool:
    """True for a key holding an allow word and the thing allowed ('reproduction_allowed', 'can_reproduce',
    'may_translate', 'printing_allowed'): any word that is no allow, filler, generic, purpose or field-name word.
    A key made only of allow, use and field-name words ('permits', 'allowedUses', 'permission_notes') is none: a list
    of permitted uses is judged by ``limited_use_restriction``."""
    if not any(w in _ALLOW_WORDS for w in words):
        return False
    return any(w not in _ALLOW_WORDS and w not in _FLAG_FILLER_WORDS and w not in _GENERIC_FLAG_WORDS
               and w not in _FIELD_NAME_WORDS and w not in ("purpose", "purposes") and not w.isdigit()
               for w in words)


#: Words of a use ('business_use', 'paid_use', 'educational_uses'): with another word beside them a key names a use
#: of the text (``_action_key``).
_USE_WORDS = frozenset({"use", "uses", "usage", "reuse", "reuses", "utilisation", "utilization"})


def _action_key(words: Sequence[str]) -> bool:
    """True when a key names an action on the text or a state that results from one: a permission word, a state
    word ('modified', 'shared', 'derivative') or another action ('reproduction', 'translation', 'printing',
    'mirroring', 'online_display', 'publication', 'quotation', 'transmission', 'bulk_download', 'monetization',
    'training', 'mining': ``_ACTION_WORD_RE``), or a use word with another word beside it ('business_use',
    'paid_use': ``_USE_WORDS``); 'share alike' is none."""
    if any(w in _USE_WORDS for w in words) and any(
            w not in _USE_WORDS and w not in _FLAG_FILLER_WORDS and w not in _GENERIC_FLAG_WORDS
            and w not in _FIELD_NAME_WORDS and not w.isdigit() for w in words):
        return True
    for i, w in enumerate(words):
        nxt = words[i + 1] if i + 1 < len(words) else ""
        if w.startswith("shar") and nxt == "alike":
            continue
        if _PERMISSION_WORD_RE.fullmatch(w) or _STATE_WORD_RE.fullmatch(w) or _ACTION_WORD_RE.fullmatch(w):
            return True
    return False


#: A key stating that the work is out of copyright when answered yes ('copyright_expired', 'copyright_free',
#: 'out_of_copyright', 'public_domain'), or when answered no ('in_copyright', 'copyrighted', 'under_copyright'): such
#: an answer is a statement of the public domain, not a restriction (``public_domain_answer``).
_PD_YES_KEYS = frozenset(frozenset(x.split()) for x in ("copyright expired", "copyright lapsed", "copyright free",
                                                         "out of copyright", "public domain", "copyright has expired"))
_PD_NO_KEYS = frozenset(frozenset(x.split()) for x in ("in copyright", "copyrighted", "under copyright",
                                                        "copyright protected"))


def public_domain_answer(words: Sequence[str], value: Any) -> bool:
    """True when a key (its words) and a yes / no answer state that the work is out of copyright:
    'copyright_expired': true, 'copyright_free': 'yes', 'in_copyright': false (``_PD_YES_KEYS``, ``_PD_NO_KEYS``;
    'is', 'has', 'flag' are left out of the key)."""
    if not isinstance(value, (bool, str)):
        return False
    ans = "yes" if value is True else "no" if value is False else _flag_word(value)
    ws = frozenset(w for w in words if w not in ("is", "flag"))
    return (ans in _FLAG_YES and ws in _PD_YES_KEYS) or (ans in _FLAG_NO and ws in _PD_NO_KEYS)


def _scalar_flag_restriction(key: Any, value: Any, *, parent: Any, siblings: Sequence[str],
                             counting: bool) -> Optional[str]:
    """``flag_restriction`` for one scalar value (a list's items are judged one by one)."""
    if value is None or isinstance(value, (list, tuple, Mapping)):
        return None
    words = _key_words(key)
    name = str(key)
    if not words or all(w in _GENERIC_FLAG_WORDS for w in words):
        about = ([str(parent)] if parent is not None else []) + [str(s) for s in siblings]
        if about:
            words = [w for a in about for w in _key_words(a)] + words
            name = "%s %s" % (" ".join(about), name)
    shown = json.dumps(value, ensure_ascii=False)
    layer = _layer_restriction(words, value)          # below a count key too: a count key exempts numbers only
    if layer:
        return "%s: %s (%s: restricted)" % (name, shown, layer)
    ans = _answer(key, value, counting=counting)
    if ans is None or public_domain_answer(words, value):
        return None
    field = bool(words) and all(w in _FIELD_NAME_WORDS for w in words)
    perm = names_permission(words) or _allow_thing(words)
    rest = _restriction_key(words)
    if rest is not None and field and not _restriction_key([w for w in words if not w.startswith("permission")]):
        rest = None              # 'permission', 'permissions': a rights field, read below ('permissions': 'none')
    if rest is None and perm and parent is not None and _RESTRICTION_LIST_RE.search(" ".join(_key_words(parent))):
        rest = "listed below %r" % str(parent)
    if rest is not None:
        if ans in ("no", "quantity"):
            return None          # 'noncommercial': false, 'restrictions': 'none': no restriction stated here
        if ans in ("short", "prose") and field and not _RESTRICTION_LIST_RE.search(" ".join(words)):
            return None          # 'copyright': 'Synthetic Press': a statement the callers judge as text
        return "%s: %s (flag: restricted)" % (name, shown)
    if perm:
        if ans == "yes":
            return None
        descriptive = not _activity_key(words) and all(
            w in _DESCRIPTIVE_NOUNS or w in _FLAG_FILLER_WORDS for w in words)
        if ans in ("quantity", "short", "prose") and descriptive:
            return None          # 'modifications': 'none', 'copies': 0: what was done, not a rule
        status_key = all(w in _STATUS_KEY_WORDS or w in _FLAG_FILLER_WORDS for w in words)
        if ans == "short" and (all(w in _OPEN_ANSWER_WORDS or (status_key and w in ("open", "public"))
                                   for w in licence_match_text(value).split())
                               or licence_verdict(value)[0] == LICENCE_OPEN):
            return None          # 'commercial_use': 'allowed', 'derivatives': 'CC BY-SA 4.0'
        # any other answer, prose included ('Please contact the publisher before any commercial reuse ...')
        return "%s: %s (flag: %s, not permitted)" % (name, shown, "unknown" if ans == "unknown" else "not given")
    if ans in ("no", "quantity", "unknown", "explained") and _action_key(words):
        # an action on the text or a state resulting from one answered no ('reproduction': false, 'modified':
        # false, 'hasCopies': false, 'online_display': 'no'): fail closed, whether a rule or a state is meant
        return "%s: %s (flag: an action on the text answered %s: not permitted)" % (
            name, shown, "unknown" if ans == "unknown" else "no")
    if field and any(w in _RIGHTS_FIELD_WORDS for w in words):
        if ans in ("short", "prose"):
            return None          # 'terms': 'CC BY 4.0': a label or rights text, judged by the callers
        if isinstance(value, str) and all(w in _LABEL_KEY_WORDS or w in _LABEL_KEY_OTHER for w in words):
            return None          # a string below 'licence' / 'spdx' is a label, judged in full by the callers
        if ans in ("no", "quantity") and any(w in _RESTRICTING_FIELD_WORDS for w in words):
            return None
        return "%s: %s (flag: a yes / no or unknown answer where a rights statement belongs: restricted)" % (
            name, shown)
    return None


def listed_restriction(key: Any, text: Any) -> Optional[str]:
    """A restriction stated by listing a permission under a restriction key ('restrictions': ['commercial use'],
    'limitations': 'redistribution', 'prohibited': ['derivatives']), as a label ``licence_verdict`` calls
    'restricted'; else None.  Only a short entry (at most four words, no allow word: 'commercial use permitted
    with attribution' is no restriction) that names a permission (``names_permission``) counts."""
    if key is None or not isinstance(text, str) or not text.strip():
        return None
    if not _RESTRICTION_LIST_RE.search(" ".join(_key_words(key))):
        return None
    words = _key_words(text)
    if len(words) > 4 or any(w in _ALLOW_WORDS for w in words) or not names_permission(words):
        return None
    return "%s: %s (listed as restricted)" % (str(key), text.strip()[:200])


#: Words a field NAME is made of ('copyright', 'terms_of_use', 'restrictions', 'licence_notes', 'permissions',
#: 'url', 'copyright_status', 'copyright_year'): a key made only of these names a field whose value holds the
#: statement, so ``key_restriction`` does not judge it ('restrictions': [] is no restriction; the value of
#: 'copyright_year' is judged by the rules of its value).  Since review round 5, repair 5 such keys close anyway
#: wherever the known schema of a place does not name them (``schema_findings``).
_FIELD_NAME_WORDS = frozenset(
    "licence license licences licenses licensing licenced licensed rights right copyright copyrights terms term of "
    "use usage uses permission permissions restriction restrictions restrict spdx note notes label labels name names "
    "id ids url urls uri link links title code text statement statements holder holders owner owners default file "
    "files data source sources attribution attributions credit credits detail details info type version and the "
    "for to on by a an in condition conditions notice notices status year years date dates".split())


def key_restriction(key: Any, value: Any = None, *, label: bool = False, counting: bool = False,
                    any_value: bool = False) -> Optional[str]:
    """The restriction a mapping KEY states, as a label (the key; for a URL key a restricted form of it,
    ``judged_forms``), or None.

    None when ``value`` is a yes / no flag (``flag_of``, or a list of flags: ``flag_restriction`` judges the pair),
    a number below a count key (``counting``: ``{"counts": {"NonCommercial": 5}}`` counts files left out) or empty
    ('', [], {}: ``{"restricted_streams": []}`` restricts nothing), and when the key, camelCase split, is made only
    of field-name words (``_FIELD_NAME_WORDS``: 'copyright', 'licence_notes', 'restrictions', 'terms_of_use').
    ``any_value`` (a key below a primary licence key, where a key can only be a label: ``{"licence": {"CC BY-NC 4.0":
    ""}}``): the key is judged whatever its value, empty or a flag, unless the key is flag-shaped
    (``"noncommercial": false`` is left to ``flag_restriction``).  With ``label`` (a key below a rights key, which may
    itself be a label: ``{"rights": {"CC BY-NC 4.0": [...]}}``) the key is returned when ``licence_verdict`` calls it
    restricted; without (a key anywhere else, judged as free text) when ``explicit_restriction`` finds a
    restriction in it ('NonCommercial', 'nc_terms')."""
    is_flag = (not isinstance(value, (list, tuple, Mapping)) and flag_of(key, value, counting=counting) is not None) \
        or (isinstance(value, (list, tuple)) and bool(value) and all(
            not isinstance(x, (list, tuple, Mapping)) and flag_of(key, x, counting=counting) is not None
            for x in value))
    if is_flag and (not any_value or _flag_shaped(_key_words(key))):
        return None
    if counting and isinstance(value, (int, float)) and not isinstance(value, bool):
        return None
    if not any_value and ((isinstance(value, str) and not value.strip())
                          or (isinstance(value, (list, tuple, Mapping)) and not value)):
        return None
    name = str(key)
    for text in (judged_forms(name) if is_url(name) else [name]):
        words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", text)
        toks = licence_match_text(words).split()
        if not toks or all(t in _FIELD_NAME_WORDS for t in toks):
            continue
        if (licence_verdict(words)[0] == LICENCE_RESTRICTED) if label else explicit_restriction(words):
            return text
    return None


#: A whole string that is one URL: a scheme ('https://', 'ftp://' ...), '//' or 'www.', then no whitespace.
_URL_RE = re.compile(r"(?:[a-z][a-z0-9+.\-]*://|//|www\.)\S+", re.IGNORECASE)
_URL_WRAPPERS = {"<": ">", "(": ")", "[": "]", "{": "}", '"': '"', "'": "'"}


def _url_core(value: Any) -> Optional[str]:
    """``value`` without a 'URL:' / 'URI:' / 'link:' prefix and without wrapping brackets or quotes, when what is
    left is one URL (``_URL_RE``); else None."""
    if not isinstance(value, str):
        return None
    s = value.strip()
    while True:
        t = re.sub(r"^(?:url|uri|link)\s*:\s*(?!//)", "", s, flags=re.IGNORECASE)
        if len(t) >= 2 and _URL_WRAPPERS.get(t[0]) == t[-1]:
            t = t[1:-1].strip()
        if t == s:
            break
        s = t
    return s if _URL_RE.fullmatch(s) else None


def is_url(value: Any) -> bool:
    """True when ``value`` is one URL as a whole (``_url_core``: 'https://...', 'ftp://...', '//host/...',
    'www.host/...', also wrapped in <>, (), [] or quotes, or after 'URL:')."""
    return _url_core(value) is not None


def _url_parts(core: str) -> Tuple[str, str, str]:
    """``(host, userinfo, tail)`` of a URL: its host name (case folded, no port), the user information before '@'
    in its authority, and its path, query and fragment as written (joined by their '?' and '#', so a character
    reference such as '&#45;' stays whole)."""
    from urllib.parse import urlsplit
    s = "//" + core if core.lower().startswith("www.") else core
    try:
        p = urlsplit(s)
        user, _, hostport = p.netloc.rpartition("@")
        host = re.sub(r":\d*$", "", hostport).casefold()
        return host, user, (p.path + ("?" + p.query if p.query else "") + ("#" + p.fragment if p.fragment else "")
                            ).strip()
    except ValueError:                        # an unparsable host ('[...'): everything after the host
        return "", "", re.sub(r"^[^/]*//[^/]*", "", s).strip()


def _decodings(text: str) -> List[str]:
    """``text`` and its decoded forms: percent escapes and HTML character references ('&#45;', '&amp;') decoded
    again until the text no longer changes (at most eight times: 'by%252Dnc' -> 'by%2Dnc' -> 'by-nc')."""
    import html
    from urllib.parse import unquote
    out = [text]
    for _ in range(8):
        d = html.unescape(unquote(out[-1]))
        if d == out[-1]:
            break
        out.append(d)
    return out


#: What a URL's user information, path, query or fragment is judged for (``licence_match_text`` form): Creative
#: Commons NonCommercial / NoDerivatives deed tokens ('/licenses/by-nc/4.0/', '/licenses/nd/1.0/', 'nc-sa',
#: 'ccbync40'), 'noncommercial', 'noderivs', 'nonderivative', 'all rights reserved', and a restriction spelt out in
#: the path or query ('/terms/no-commercial-use', '/not-for-commercial-use', '/commercial-use-prohibited',
#: '/personal-use-only', '/research-only', '?commercial=no').  Other words of a path name a page and state nothing
#: ('/web/copyright.htm', '/policy/permission.html', '/terms-of-use').  The tokens are matched from a word start,
#: so an owner or page name that begins with one ('github.com/byncorp', '/noncomply/') closes too (fail closed).
_URL_RESTRICTION_RE = re.compile(
    r"\b(?:by ?n[cd]\w*|n[cd] ?(?:sa|nd|nc)|non ?commercial\w*|noncom\w*|no ?deriv\w*|noderiv\w*|non ?deriv\w*"
    r"|all ?rights ?reserved|licen[cs]es? n[cd]|cc ?by ?n[cd]\w*"
    r"|no ?commercial\w*|not ?for ?(?:commercial\w*|sale|resale|(?:re ?)?distribution)"
    r"|commercial ?use ?(?:prohibited|forbidden|not ?(?:allowed|permitted))"
    r"|(?:personal|research|academic|educational|study|private|internal|scholarly|non ?commercial) ?(?:use ?)?only"
    r"|commercial(?: ?use)? (?:no|false|n|0))\b")
#: Creative Commons licence codes ('/licenses/<code>/' on creativecommons.org) that are open (also the retired
#: public-domain dedication and the CC-GNU / MIT / BSD deeds); any other code (Sampling, Sampling+, NC-Sampling+,
#: Developing Nations, an NC / ND licence) is restricted.
_CC_OPEN_CODES = frozenset({"by", "by-sa", "publicdomain", "gpl", "lgpl", "mit", "bsd"})


def _cc_licence_form(host: str, tail: str) -> Optional[str]:
    """For a creativecommons.org licence URL whose code is not open (``_CC_OPEN_CODES``: '/licenses/sampling/1.0/'),
    also one wrapped in another URL ('web.archive.org/web/2010/http://creativecommons.org/licenses/devnations/2.0/'),
    a text naming it as restricted; else None."""
    m = None
    if host == "creativecommons.org" or host.endswith(".creativecommons.org"):
        m = re.match(r"/+licen[cs]es/+([^/?#\s]+)", tail, re.IGNORECASE)
    if m is None:
        m = re.search(r"(?:^|[/.@:])creativecommons\.org/+licen[cs]es/+([^/?#\s]+)", tail, re.IGNORECASE)
    if m is None or m.group(1).casefold() in _CC_OPEN_CODES:
        return None
    return ("creativecommons.org/licenses/%s/ (a Creative Commons licence other than CC BY, CC BY-SA or the retired "
            "public-domain / CC-GNU / MIT / BSD deeds: restricted)" % m.group(1))


def judged_forms(value: Any) -> List[str]:
    """The texts a restriction check judges for a string.  For a URL (``is_url``): the forms of its user
    information, path, query and fragment -- as written and decoded until stable (``_decodings``: percent escapes and
    HTML character references) -- that hold a licence-deed restriction token or a restriction spelt out
    (``_URL_RESTRICTION_RE``: '/licenses/by-nc/4.0/', 'by%2Dnc', 'by&#45;nc', '/personal-use-only'), plus, for a
    creativecommons.org licence other than CC BY / CC BY-SA ('/licenses/sampling/1.0/', also wrapped in an archive
    URL), a text naming it restricted (``_cc_licence_form``); the host is never judged and a page name
    ('/copyright.htm', '/terms-of-use') states nothing, so most URLs give no form at all.  For any other text: the
    text and, when it holds percent escapes or character references, its decoded forms.  Empty forms are dropped; a
    form judged restricted closes."""
    if not isinstance(value, str):
        return []
    core = _url_core(value)
    if core is not None:
        host, user, tail = _url_parts(core)
        whole = " ".join(x for x in (user, tail) if x).strip()
        forms = [f for f in _decodings(whole) if _URL_RESTRICTION_RE.search(licence_match_text(f))]
        # a token the label rules do not read as written ('/allrightsreserved') is named restricted
        forms = [f if licence_verdict(f)[0] == LICENCE_RESTRICTED
                 else "%s (a restriction spelt in a URL: restricted)" % f for f in forms]
        if not forms:
            cc = next((c for c in (_cc_licence_form(host, t) for t in reversed(_decodings(tail))) if c), None)
            if cc:
                forms.append(cc)
    else:
        s = value.strip()
        forms = _decodings(s) if ("%" in s or "&" in s) else [s]
    out: List[str] = []
    for f in forms:
        f = f.strip()
        if f and f not in out:
            out.append(f)
    return out


def licence_uncertain(text: Any) -> bool:
    """True when ``text`` states a licence status as unknown or uncertain ('unknown', 'unclear', 'pending',
    'unverified', a '?' ...: the words ``licence_verdict`` turns into 'unknown')."""
    raw = str(text or "")
    return bool(_UNCERTAIN_RE.search(licence_match_text(raw))) or "?" in unicodedata.normalize("NFKC", raw)


def licence_verdict(licence: Any) -> Tuple[str, str]:
    """``(verdict, why)`` of a licence label, failing closed:

    * ``'restricted'``: any explicit restriction (NonCommercial / NoDerivatives in any spelling -- 'NC', 'N.C.',
      'NonCom' --, all rights reserved, copyright / (c) / ©, proprietary, prohibited / forbidden / permission,
      non-profit, '... use only' ...); or an open licence named together with a negation (not / non / no /
      without / except / but ...) or a condition on use (use, users, only, commercial, distribution, sale,
      members, personal / academic / scholarly / church ..., a country, 'requires', 'if' ...);
    * ``'unknown'``: empty; the status stated as unknown / unclear / pending ... or a '?'; letters outside ASCII
      after NFKC (look-alike letters); text outside brackets that is not exactly one or more open licences with
      versions and neutral qualifiers; or a label the earlier gate (exact spelling) did not call open;
    * ``'open'``: otherwise (CC0, CC BY 4.0, CC BY-SA 3.0 / 4.0, Public Domain, GPL-3.0, MIT, ODbL ..., optionally
      with bracketed attribution: 'CC BY 4.0 (STEPBible.org / Tyndale House Cambridge)').

    Matched on ``licence_match_text``: dash / minus / underscore / dot / slash / NBSP / spacing / case variants
    of a restriction cannot slip through, and normalisation never opens a label the earlier gate kept local."""
    if licence is None:
        return _licence_verdict("")
    return _licence_verdict(str(licence))


# -- Licence URLs (review round 5) ------------------------------------------------------------------------------------

def open_licence_url(value: Any) -> bool:
    """True for a URL on the explicit allow-list of open licence URLs: a Creative Commons CC BY / CC BY-SA deed or
    legal code, the CC0 and Public Domain Mark tools, their licensebuttons.net badges, an opensource.org / gnu.org
    / spdx.org page of an open licence, the ODbL.  No user information, query or fragment; anything else (another
    page, a host, an archive copy, an escaped form) is no recognised open licence URL."""
    core = _url_core(value)
    if core is None:
        return False
    host, user, tail = _url_parts(core)
    if user or "%" in tail or "&" in tail or "?" in tail or "#" in tail:
        return False
    host = host[4:] if host.startswith("www.") else host
    t = tail.casefold()
    deed = r"(?:/(?:deed|legalcode)(?:\.[a-z]{2,3}(?:[-_][a-z]{2,4})?)?)?/?(?:rdf)?"
    if host == "creativecommons.org":
        return bool(re.fullmatch(r"/licen[cs]es/(?:by|by-sa)/[1-4]\.[05](?:/[a-z]{2})?" + deed, t)
                    or re.fullmatch(r"/publicdomain/(?:zero|mark)/1\.0" + deed, t))
    if host in ("licensebuttons.net", "i.creativecommons.org"):
        return bool(re.fullmatch(r"/l/(?:by|by-sa)/[1-4]\.[05](?:/[a-z]{2})?/(?:88x31|80x15)\.png", t)
                    or re.fullmatch(r"/p/(?:zero|mark)/1\.0/(?:88x31|80x15)\.png", t))
    if host == "opensource.org":
        return bool(re.fullmatch(r"/licen[cs]es/(?:mit|apache-2\.0|bsd-[23]-clause|gpl-[23]\.0|lgpl-[23]\.0"
                                 r"|lgpl-2\.1|mpl-2\.0|unlicense)(?:\.php|\.html)?/?", t))
    if host == "gnu.org":
        return bool(re.fullmatch(r"/licenses/(?:gpl|lgpl)(?:-[23]\.[01])?(?:\.html|\.txt|\.en\.html)?", t))
    if host == "spdx.org":
        return bool(re.fullmatch(r"/licenses/(?:cc0-1\.0|cc-by-[1-4]\.0|cc-by-sa-[1-4]\.0|mit|apache-2\.0"
                                 r"|gpl-[23]\.0(?:-only|-or-later)?|odbl-1\.0)(?:\.html)?", t))
    if host == "opendatacommons.org":
        return bool(re.fullmatch(r"/licenses/odbl(?:/1[-.]0)?/?", t))
    return False


#: Hosts and paths of licence URLs: a URL of one of these hosts, or with a licence, legal-code or deed segment in its
#: path, names a licence (``licence_url``).
_LICENCE_HOSTS = frozenset({"creativecommons.org", "licensebuttons.net", "i.creativecommons.org", "opensource.org",
                            "spdx.org", "opendatacommons.org", "rightsstatements.org"})


def licence_url(value: Any) -> bool:
    """True for a URL that names a licence: on a licence host (``_LICENCE_HOSTS``: creativecommons.org,
    licensebuttons.net, opensource.org, spdx.org ...) or with a 'licence' / 'license' / 'legalcode' / 'deed'
    segment in its path ('https://example.org/licenses/custom/1.0/', '.../legalcode').  A page about copyright or
    terms ('/terms-of-use', '/about/copyright') is none, and so is a term of the ccREL vocabulary
    ('http://creativecommons.org/ns#Reproduction')."""
    core = _url_core(value)
    if core is None:
        return False
    host, _user, tail = _url_parts(core)
    host = host[4:] if host.startswith("www.") else host
    if host == "creativecommons.org" and re.fullmatch(r"/ns/?(?:#[A-Za-z]*)?", tail):
        return False            # the ccREL vocabulary ('http://creativecommons.org/ns#Reproduction'), no licence
    if host in _LICENCE_HOSTS or any(host.endswith("." + h) for h in _LICENCE_HOSTS):
        return True
    if host == "gnu.org" and re.match(r"/(?:licenses|copyleft)\b", tail, re.I):
        return True
    return any(re.search(r"(?:^|[/=])(?:licen[cs]es?|legalcode|deed)(?:$|[/.?#_-])", f, re.I)
               for f in _decodings(tail))


#: Words of a field that accompanies a licence label inside a licence object (a link, a note, a holder, a version
#: ...): ``licence_aux_field``.
_LICENCE_AUX_WORDS = frozenset({"url", "urls", "uri", "uris", "link", "links", "href", "note", "notes", "comment",
                                "comments", "holder", "holders", "owner", "owners", "source", "sources", "version",
                                "year", "years", "date", "dates", "text", "detail", "details", "description",
                                "attribution", "credit", "credits", "notice", "terms", "condition", "conditions",
                                "copyright", "deed", "legalcode", "jurisdiction"})
_LICENCE_AUX_FILLER = frozenset({"licence", "license", "licences", "licenses", "the", "of", "for", "a", "an", "full"})


def licence_aux_field(key: Any) -> bool:
    """True for a key made of the words of a field that accompanies a licence label (``_LICENCE_AUX_WORDS``, with
    'licence' / 'the' / 'of' ...: 'url', 'licence_url', 'legalcode', 'holder', 'notes'), matched on whole words
    (camelCase, '_' and '-' split), never as a substring: 'verse_text', 'commentary_notes', 'updates', 'holdings'
    are parts of the data, not such fields."""
    words = _key_words(key)
    return any(w in _LICENCE_AUX_WORDS for w in words) and all(
        w in _LICENCE_AUX_WORDS or w in _LICENCE_AUX_FILLER for w in words)


# -- Review round 5, repair 5: the schema allow-list for metadata -----------------------------------------------------
#
# The places that carry licence evidence -- a Concordance pack's ``manifest.json`` and a pack file's own metadata, a
# Sefaria licence manifest (its top level and each row) and a Sefaria version file -- each have a schema built from
# the committed and real inputs and the documented formats (``pack.MANIFEST_SCHEMA`` / ``pack.PAYLOAD_SCHEMA``,
# ``sefaria.MANIFEST_TOP_SCHEMA`` / ``sefaria.MANIFEST_ROW_SCHEMA`` / ``sefaria.VERSION_FILE_SCHEMA``).  A key the
# schema does not name (keys are compared exactly, case included), a value of a form the schema does not give its
# key, a key given twice in one object (checked by each reader) and metadata nested deeper than ``SCHEMA_MAX_DEPTH``
# make the material local-only (``schema_findings``).  Data -- the pack's lemma / root / book / posting tables, a
# version file's ``text`` -- is not metadata: it is left to the rules that already apply to it.  The schema only
# closes: every value it accepts is still judged by the licence-label, free-text and URL rules of its place.

#: How deep metadata may nest below its top object: the deepest real input is 4 levels (a Sefaria version file's
#: ``schema.nodes[i].heTitle``; a manifest row's licence object below a section holder), plus a margin.  Deeper
#: metadata closes, and the walk never recurses (no RecursionError).
SCHEMA_MAX_DEPTH = 12

#: Value forms of a schema (``schema_findings``).  ``text``: any string (free text: names, titles, notes, judged by
#: ``explicit_restriction`` where it is read); ``label``: a string, a licence label judged in full by the place's
#: licence rule; ``url``: an http(s) URL without spaces or quotes; ``open_url``: a URL on the allow-list of open
#: licence URLs (``open_licence_url``); ``bool``; ``count``: a whole number >= 0; ``number``: a finite number >= 0
#: (never a boolean); ``data``: data, not judged here.
SCHEMA_TEXT = ("text",)
SCHEMA_LABEL = ("label",)
SCHEMA_URL = ("url",)
SCHEMA_OPEN_URL = ("open_url",)
SCHEMA_BOOL = ("bool",)
SCHEMA_COUNT = ("count",)
SCHEMA_NUMBER = ("number",)
SCHEMA_DATA = ("data",)


def schema_enum(*values: str) -> Tuple[Any, ...]:
    """A string that is exactly one of ``values``."""
    return ("enum", frozenset(values))


def schema_pattern(regex: str) -> Tuple[Any, ...]:
    """A string matching ``regex`` in full."""
    return ("pattern", re.compile(regex))


def schema_list(item: Tuple[Any, ...]) -> Tuple[Any, ...]:
    """A JSON list whose every item has the form ``item``."""
    return ("list", item)


def schema_map(fields: Optional[Mapping[str, Tuple[Any, ...]]] = None, *, keys: Optional[str] = None,
               values: Tuple[Any, ...] = SCHEMA_DATA) -> Tuple[Any, ...]:
    """A JSON object whose keys are exactly the names in ``fields`` (each value of its own form) or, when ``keys``
    is given, strings matching that pattern in full (each value of the form ``values``: a file name keying a
    licence, a label keying a count).  Any other key closes."""
    return ("map", dict(fields or {}), re.compile(keys) if keys is not None else None, values)


def schema_any(*forms: Tuple[Any, ...]) -> Tuple[Any, ...]:
    """A value of one of ``forms``."""
    return ("any", tuple(forms))


def schema_ref(name: str) -> Tuple[Any, ...]:
    """The form named ``name`` in the ``refs`` given to ``schema_findings`` (a recursive structure)."""
    return ("ref", name)


_SCHEMA_URL_RE = re.compile(r"https?://[^\s\"'<>]+")


def ascii_shown(text: Any) -> str:
    """``text`` with every character outside ASCII written as a Python escape ('\\u05d0'): a key in the JSON path of a
    finding prints on any console, a Windows cp1252 one included (review round 8)."""
    return str(text).encode("ascii", "backslashreplace").decode("ascii")


def _schema_shown(value: Any) -> str:
    """A short display of ``value`` for a finding: a scalar as JSON with every character outside ASCII escaped
    (review round 8: a finding quoting a Hebrew or emoji value prints on any console, a Windows cp1252 one included),
    an object or a list by its size only (never serialised, so a large or deeply nested value costs nothing and raises
    nothing)."""
    if isinstance(value, Mapping):
        return "an object of %d key%s" % (len(value), "" if len(value) == 1 else "s")
    if isinstance(value, (list, tuple)):
        return "a list of %d item%s" % (len(value), "" if len(value) == 1 else "s")
    try:
        s = json.dumps(value, ensure_ascii=True)
    except (TypeError, ValueError):
        s = "<%s>" % type(value).__name__
    return s if len(s) <= 80 else s[:77] + "..."


def _schema_leaf(form: Tuple[Any, ...], x: Any) -> Optional[str]:
    """Why the scalar ``x`` does not have the leaf form ``form``, or None."""
    kind = form[0]
    if kind in ("text", "label"):
        return None if isinstance(x, str) else "is not a string"
    if kind == "url":
        return None if isinstance(x, str) and _SCHEMA_URL_RE.fullmatch(x) else "is not an http(s) URL"
    if kind == "open_url":
        return None if isinstance(x, str) and open_licence_url(x) else "is not an allow-listed open licence URL"
    if kind == "bool":
        return None if isinstance(x, bool) else "is not true or false"
    if kind == "count":
        return None if isinstance(x, int) and not isinstance(x, bool) and x >= 0 else "is not a count"
    if kind == "number":
        ok = isinstance(x, (int, float)) and not isinstance(x, bool) and x == x and x not in (
            float("inf"), float("-inf")) and x >= 0
        return None if ok else "is not a number >= 0"
    if kind == "enum":
        if isinstance(x, str) and x in form[1]:
            return None
        return "is not one of the known values (%s)" % ", ".join(sorted(form[1])) if len(form[1]) <= 4 else (
            "is not one of the %d known values" % len(form[1]))
    if kind == "pattern":
        return None if isinstance(x, str) and form[1].fullmatch(x) else "does not have the known form"
    return "has no known form"


def schema_findings(value: Any, form: Tuple[Any, ...], *, where: str = "",
                    refs: Optional[Mapping[str, Tuple[Any, ...]]] = None,
                    max_depth: int = SCHEMA_MAX_DEPTH) -> List[str]:
    """Why ``value`` does not conform to the schema form ``form`` (review round 5, repair 5): one text per problem,
    an empty list when it conforms.  A key outside the schema (compared exactly: 'License', 'Text', 'licence1' and
    'CCLicense' are unknown keys), a value of another form (a number where a status belongs, an object where a
    label belongs, prose where a URL belongs) and nesting deeper than ``max_depth`` are problems.  The walk is
    iterative and stops at ``max_depth``, so no structure, however deep, raises."""
    out: List[str] = []
    stack: List[Tuple[str, Any, Tuple[Any, ...], int]] = [(where, value, form, 0)]
    while stack:
        w, x, f, depth = stack.pop()
        if f[0] == "ref":
            f = (refs or {})[f[1]]
        kind = f[0]
        if kind == "data":
            continue
        here = w or "(top level)"
        if depth > max_depth:
            out.append("%s: nested deeper than %d levels" % (here, max_depth))
            continue
        if kind == "any":
            if not any(not schema_findings(x, alt, where=w, refs=refs, max_depth=max_depth - depth) for alt in f[1]):
                out.append("%s: %s has none of the forms known for this key" % (here, _schema_shown(x)))
            continue
        if kind == "map":
            if not isinstance(x, Mapping):
                out.append("%s: %s is not an object" % (here, _schema_shown(x)))
                continue
            fields, key_re, vform = f[1], f[2], f[3]
            todo = []
            for k, y in x.items():
                sub = "%s.%s" % (w, ascii_shown(k)) if w else ascii_shown(k)
                if isinstance(k, str) and k in fields:
                    todo.append((sub, y, fields[k], depth + 1))
                elif isinstance(k, str) and key_re is not None and key_re.fullmatch(k):
                    todo.append((sub, y, vform, depth + 1))
                else:
                    out.append("%s: unknown key %s" % (here, _schema_shown(str(k))))
            stack.extend(reversed(todo))
            continue
        if kind == "list":
            if not isinstance(x, list):
                out.append("%s: %s is not a list" % (here, _schema_shown(x)))
                continue
            stack.extend(reversed([("%s[%d]" % (w, i), y, f[1], depth + 1) for i, y in enumerate(x)]))
            continue
        why = _schema_leaf(f, x)
        if why:
            out.append("%s: %s %s" % (here, _schema_shown(x), why))
    return out


def schema_problem(findings: Sequence[str], what: str, remedy: Optional[str] = None) -> Optional[str]:
    """One line naming ``what`` and its first schema findings (``schema_findings``: each names the field path, the
    value shown short and the rule it failed -- an unknown key, a value of another form), or None when there are
    none.  ``remedy`` (review round 7, owner-visible closures): what the owner does if the field is legitimate,
    appended as a sentence ('If this field is legitimate, the owner adds it to <constant> in <file>; until then
    ...')."""
    if not findings:
        return None
    more = " (and %d more)" % (len(findings) - 3) if len(findings) > 3 else ""
    return "%s holds metadata outside its known schema (a key or value form not seen in real inputs): %s%s%s" % (
        what, "; ".join(findings[:3]), more, (". " + remedy) if remedy else "")


def distribution_for_path(path: Any, licence: Optional[str] = None, *, tier: Any = None,
                          owner_opt_in: bool = False, opt_in: str = "owner opt-in") -> Dict[str, Any]:
    """The rights decision for material read from ``path`` (one path or a sequence of paths, e.g. the folder
    given and the file read: every one is checked as supplied and resolved), for callers whose source has no
    own licence evidence but may carry an explicit owner opt-in (the Saints English: env
    ``CTS_TRILINGUAL_ENGLISH_OPEN``).  The order is fixed and an opt-in never overrides 1-3:

    1. a quarantine marker on any supplied or resolved path -> ``local_only`` (``path_quarantined``);
    2. ``tier`` >= 5 -> ``local_only`` (``tier``);
    3. an explicitly restrictive licence label (``licence_verdict`` 'restricted') -> ``local_only``
       (``licence_restricted``);
    4. an open licence label -> ``open``;
    5. no / unknown licence -> ``open`` only with ``owner_opt_in`` (recorded: ``opt_in_applied`` and the
       ``opt_in`` text), else ``local_only`` (``licence_unknown``).

    Returns ``{"distribution", "reasons" (codes), "details" ([{code, detail}]), "licence", "licence_verdict",
    "owner_opt_in", "opt_in_applied", "rule"}`` (no absolute path)."""
    paths = [path] if (path is None or isinstance(path, (str, bytes, os.PathLike))) else list(path)
    details: List[Dict[str, str]] = []
    for p in paths:
        if p is None or str(p) == "":
            continue
        why = path_local_only_reason(p)
        if why is not None:
            details.append({"code": "path_quarantined",
                            "detail": "the %s lies under a quarantine folder (%s)" % (why, ", ".join(LOCAL_ONLY_PATH_MARKERS))})
            break
    try:
        if tier is not None and int(tier) >= 5:
            details.append({"code": "tier", "detail": "tier %s (>= 5)" % tier})
    except (TypeError, ValueError):
        pass
    verdict, why = licence_verdict(licence)
    if verdict == LICENCE_RESTRICTED:
        details.append({"code": "licence_restricted", "detail": "licence label %r: %s" % (licence, why)})
    applied = False
    if not details:
        if verdict == LICENCE_OPEN:
            dist = DISTRIBUTION_OPEN
        elif owner_opt_in:
            dist, applied = DISTRIBUTION_OPEN, True
        else:
            details.append({"code": "licence_unknown", "detail": "no open licence stated (%s) and no owner opt-in" % why})
            dist = DISTRIBUTION_LOCAL
    else:
        dist = DISTRIBUTION_LOCAL
    out: Dict[str, Any] = {
        "rule": "quarantine path (supplied or resolved) and tier >= 5 first, then an explicit licence restriction; "
                "an owner opt-in only replaces a missing / unknown licence",
        "distribution": dist, "reasons": [d["code"] for d in details], "details": details,
        "licence": licence, "licence_verdict": verdict, "owner_opt_in": bool(owner_opt_in),
        "opt_in_applied": applied}
    if applied:
        out["opt_in"] = opt_in
    return out


def normalise_siglum(siglum: Any) -> str:
    """NFC, runs of white space as one space, stripped (the form sigla are compared in)."""
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", str(siglum or ""))).strip()


@lru_cache(maxsize=1)
def _known_local_sigla() -> FrozenSet[str]:
    from ..exporter import KNOWN_TIER5_SIGLA
    return frozenset(normalise_siglum(s) for s in KNOWN_TIER5_SIGLA)


def is_known_local_siglum(siglum: Any, title: Any = None) -> bool:
    """True for a siglum of ``KNOWN_TIER5_SIGLA`` (compared after ``normalise_siglum``) and for any witness
    derived from the Codex Sinaiticus Project (siglum with ``CSP`` as a word, or a title naming the project)."""
    if siglum:
        n = normalise_siglum(siglum)
        if n in _known_local_sigla() or _CSP_SIGLUM_RE.search(n):
            return True
    return bool(title) and _CSP_TITLE_RE.search(str(title)) is not None


def classify_distribution(licence: Optional[str], tier: Any = None, siglum: Optional[str] = None,
                          path: Any = None, *, title: Optional[str] = None) -> str:
    """``'open'`` or ``'local_only'`` for one witness / version record (build spec §6).

    Local-only when any of: the path, as supplied or resolved (symlink / junction), is under a quarantine
    marker; tier >= 5; the siglum is one of the exporter's ``KNOWN_TIER5_SIGLA`` (after NFC / white-space
    normalisation) or names the Codex Sinaiticus Project (``CSP``; also a ``title`` naming it); the licence
    carries any explicit restriction (NonCommercial / NoDerivatives / all rights reserved / copyright(ed) /
    proprietary / study, personal, research or educational only ...) or negates the open licence it names
    ('Not Public Domain'); or the licence is empty or not recognisably an open licence (unknown counts as
    closed).  Licences are compared in ``normalise_licence`` form (``licence_verdict``): dash, minus, underscore,
    dot, slash, NBSP, spacing and case variants of a label are the same label.
    """
    if path is not None and path_is_local_only(path):
        return DISTRIBUTION_LOCAL
    try:
        if tier is not None and int(tier) >= 5:
            return DISTRIBUTION_LOCAL
    except (TypeError, ValueError):
        pass
    if is_known_local_siglum(siglum, title):
        return DISTRIBUTION_LOCAL
    if licence_verdict(licence)[0] != LICENCE_OPEN:
        return DISTRIBUTION_LOCAL
    return DISTRIBUTION_OPEN


# ---------------------------------------------------------------------------------------------------
# Immutable views
# ---------------------------------------------------------------------------------------------------

def _freeze(obj: Any) -> Any:
    if isinstance(obj, dict):
        return MappingProxyType({k: _freeze(v) for k, v in obj.items()})
    if isinstance(obj, (list, tuple)):
        return tuple(_freeze(x) for x in obj)
    return obj


def thaw(obj: Any) -> Any:
    """Plain dicts / lists (JSON-ready) from the frozen structures this module hands out."""
    if isinstance(obj, (MappingProxyType, dict)):
        return {k: thaw(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [thaw(x) for x in obj]
    return obj


@dataclass(frozen=True)
class WitnessInfo:
    """A witness named by a chapter export, with its licence gate classification."""

    siglum: str
    title: str
    tier: Optional[int]
    licence: str
    role: str            # 'admitted' (voting), 'apparatus' (apparatus only), 'undescribed' (no metadata)
    distribution: str    # 'open' | 'local_only'

    def to_dict(self) -> Dict[str, Any]:
        return {"siglum": self.siglum, "title": self.title, "tier": self.tier, "licence": self.licence,
                "role": self.role, "distribution": self.distribution}


@dataclass(frozen=True)
class VerseRecord:
    """One verse of a chapter export (source-native numbering of ``lang``)."""

    lang: str
    book: str
    chapter: int
    verse: int
    critical_text: str
    confidence: Optional[float]
    needs_review: bool
    bracketed: bool                      # the whole verse is printed inside ⟦ ⟧ (doubtful verse)
    has_bracketed_text: bool             # some ⟦ ⟧ inside the verse
    witness_readings: Mapping[str, str]
    apparatus: Tuple[Mapping[str, Any], ...]
    apparatus_witnesses: Tuple[str, ...]  # apparatus-only sigla that read this verse
    absent_witnesses: Tuple[str, ...]
    analysis: Tuple[Any, ...]
    rationale: str
    decision_source: str
    human_locked: bool
    record_id: Optional[int]
    source: str                          # export file, relative to the exports root

    def to_dict(self) -> Dict[str, Any]:
        return {
            "lang": self.lang, "book": self.book, "chapter": self.chapter, "verse": self.verse,
            "critical_text": self.critical_text, "confidence": self.confidence,
            "needs_review": self.needs_review, "bracketed": self.bracketed,
            "has_bracketed_text": self.has_bracketed_text,
            "witness_readings": thaw(self.witness_readings), "apparatus": thaw(self.apparatus),
            "apparatus_witnesses": list(self.apparatus_witnesses),
            "absent_witnesses": list(self.absent_witnesses), "analysis": thaw(self.analysis),
            "rationale": self.rationale, "decision_source": self.decision_source,
            "human_locked": self.human_locked, "record_id": self.record_id, "source": self.source,
        }


@dataclass(frozen=True)
class ChapterExport:
    """One chapter file, or the reason there is none (``status`` ``missing_data``)."""

    lang: str
    book: str
    chapter: int
    status: str                          # 'present' | 'missing_data'
    reason: str
    path: Optional[str] = None           # relative to the exports root
    detail: str = ""
    open_only: bool = True
    meta: Mapping[str, Any] = field(default_factory=lambda: MappingProxyType({}))
    admitted_witnesses: Tuple[WitnessInfo, ...] = ()
    apparatus_witnesses: Tuple[WitnessInfo, ...] = ()
    undescribed_sigla: Tuple[str, ...] = ()   # sigla used in readings with no metadata (local-only)
    versification_notes: Tuple[str, ...] = ()
    verses: Mapping[int, VerseRecord] = field(default_factory=lambda: MappingProxyType({}))
    problems: Tuple[str, ...] = ()            # rows of the file that could not be used, and why
    canon: bool = True                        # False: the book is not one of the 70 books (e.g. a local Tobit)
    # Deliberately absent: the gate's exclusion set and how many fields it blanked.  Both are derived from
    # local-only material, which must not reach open outputs even as a name or a count.

    @property
    def present(self) -> bool:
        return self.status == PRESENT

    def to_dict(self, include_verses: bool = True) -> Dict[str, Any]:
        """JSON-ready copy (paths relative to the exports root, ``/`` separators; only what the gate let
        through)."""
        out: Dict[str, Any] = {
            "lang": self.lang, "book": self.book, "chapter": self.chapter, "status": self.status,
            "reason": self.reason, "path": self.path, "detail": self.detail, "open_only": self.open_only,
            "canon": self.canon, "meta": thaw(self.meta),
            "admitted_witnesses": [w.to_dict() for w in self.admitted_witnesses],
            "apparatus_witnesses": [w.to_dict() for w in self.apparatus_witnesses],
            "undescribed_sigla": list(self.undescribed_sigla),
            "versification_notes": list(self.versification_notes), "problems": list(self.problems),
            "verse_numbers": sorted(self.verses),
        }
        if include_verses:
            out["verses"] = [v.to_dict() for v in self.verses.values()]
        return out

    def witness(self, siglum: str) -> Optional[WitnessInfo]:
        for w in self.admitted_witnesses + self.apparatus_witnesses:
            if w.siglum == siglum:
                return w
        return None

    def verse(self, verse: int) -> "VerseLookup":
        return _lookup(self, int(verse))


@dataclass(frozen=True)
class VerseLookup:
    """The answer to "give me verse V of chapter C of book B in language L"."""

    lang: str
    book: str
    chapter: int
    verse: int
    status: str                          # 'present' | 'missing_data' | 'missing_material'
    reason: str
    record: Optional[VerseRecord] = None
    path: Optional[str] = None

    @property
    def text(self) -> str:
        return self.record.critical_text if self.record is not None else ""

    def to_dict(self) -> Dict[str, Any]:
        return {"lang": self.lang, "book": self.book, "chapter": self.chapter, "verse": self.verse,
                "status": self.status, "reason": self.reason, "path": self.path,
                "record": self.record.to_dict() if self.record is not None else None}


def _lookup(ch: ChapterExport, verse: int) -> VerseLookup:
    if not ch.present:
        return VerseLookup(ch.lang, ch.book, ch.chapter, verse, STATUS_MISSING_DATA, ch.reason, None, ch.path)
    rec = ch.verses.get(verse)
    if rec is None:
        return VerseLookup(ch.lang, ch.book, ch.chapter, verse, STATUS_MISSING_MATERIAL,
                           "verse_absent_in_export", None, ch.path)
    if not rec.critical_text.strip():
        return VerseLookup(ch.lang, ch.book, ch.chapter, verse, STATUS_MISSING_MATERIAL,
                           "verse_text_empty", rec, ch.path)
    return VerseLookup(ch.lang, ch.book, ch.chapter, verse, PRESENT, "ok", rec, ch.path)


# ---------------------------------------------------------------------------------------------------
# File index
# ---------------------------------------------------------------------------------------------------

_FOLDER_RE = re.compile(r"^(?P<order>\d{2,3})_")


def _canon_by_name(name: str) -> Optional[Any]:
    """The canon book a file-name book part names ('Psalms', '1_Samuel', 'Song_of_Songs'), else None."""
    try:
        return book_info(name)
    except KeyError:
        return None


def _canon_by_order(order: int) -> Optional[Any]:
    try:
        return book_info(int(order))
    except (KeyError, ValueError):
        return None


def norm_book_key(book: Any) -> str:
    """Slug form of a book name that is not in the canon ('Tobit' / 'TOBIT ' -> 'tobit')."""
    return re.sub(r"[\s_]+", "-", unicodedata.normalize("NFC", str(book)).strip().lower())


def _read_payload(path: str) -> Any:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def _declared_book(path: str) -> Optional[str]:
    """``book_slug`` declared by a chapter file (None when unreadable or absent)."""
    try:
        payload = _read_payload(path)
    except (OSError, ValueError):
        return None
    slug = payload.get("book_slug") if isinstance(payload, dict) else None
    return str(slug) if slug else None


@dataclass(frozen=True)
class _Scan:
    canon: Mapping[str, Mapping[int, Tuple[str, ...]]]      # canon slug -> {chapter: candidate paths}
    extra: Mapping[str, Mapping[int, Tuple[str, ...]]]      # non-canon slug -> {chapter: candidate paths}


@lru_cache(maxsize=16)
def _scan(root: str, lang: str) -> _Scan:
    """Chapter files of one language directory (two levels deep), keyed by book.

    A file ``<NN>_<Name>_<CC>_Critical_Text.json`` inside a folder whose number is ``NN`` belongs to the canon
    book its ``Name`` names (the catalogue's folder spelling, title or slug); when ``Name`` names no canon book,
    the folder's first file says which book it is (``book_slug``): a canon slug files it there, anything else
    makes it an extra (non-canon) book; an unreadable first file falls back to the order number ``NN`` (if that
    is a canon order).  The file's own ``book_slug`` is checked again when it is read.
    """
    base = Path(root) / EXPORT_DIRS[lang]
    canon: Dict[str, Dict[int, List[str]]] = {}
    extra: Dict[str, Dict[int, List[str]]] = {}
    if not base.is_dir():
        return _Scan(MappingProxyType({}), MappingProxyType({}))
    for division in sorted(p for p in base.iterdir() if p.is_dir()):
        for book_dir in sorted(p for p in division.iterdir() if p.is_dir()):
            fm = _FOLDER_RE.match(book_dir.name)
            if not fm:
                continue
            identity: Dict[str, Tuple[str, str]] = {}      # file-name book part -> ('canon'|'extra', slug)
            for f in sorted(book_dir.iterdir()):
                m = _FILE_RE.match(f.name)
                if not m or not f.is_file():
                    continue
                order, chapter, name = int(m.group("order")), int(m.group("chapter")), m.group("name")
                if int(fm.group("order")) != order:
                    continue  # file filed under another book's folder: not trusted
                ident = identity.get(name)
                if ident is None:
                    b = _canon_by_name(name)
                    if b is not None:
                        ident = ("canon", b.slug)
                    else:
                        declared = _declared_book(str(f))
                        if declared and _canon_by_name(declared) is not None:
                            ident = ("canon", _canon_by_name(declared).slug)
                        elif declared:
                            ident = ("extra", norm_book_key(declared))
                        elif _canon_by_order(order) is not None:
                            ident = ("canon", _canon_by_order(order).slug)
                        else:
                            ident = ("extra", norm_book_key(name))
                    identity[name] = ident
                target = canon if ident[0] == "canon" else extra
                target.setdefault(ident[1], {}).setdefault(chapter, []).append(str(f))

    def freeze(d: Dict[str, Dict[int, List[str]]]) -> Mapping[str, Mapping[int, Tuple[str, ...]]]:
        return MappingProxyType({k: MappingProxyType({c: tuple(ps) for c, ps in sorted(chs.items())})
                                 for k, chs in d.items()})
    return _Scan(freeze(canon), freeze(extra))


def _index(root: str, lang: str) -> Mapping[int, Mapping[int, Tuple[str, ...]]]:
    """{book order: {chapter: (candidate paths...)}} of the canon books (kept for callers of the old index)."""
    return MappingProxyType({book_info(slug).order: chs for slug, chs in _scan(root, lang).canon.items()})


def clear_cache() -> None:
    """Forget cached directory listings and chapters (after the export folders changed)."""
    _scan.cache_clear()
    _build_chapter.cache_clear()
    _verse_inventory.cache_clear()


def _portable_error(exc: BaseException, path: Any = None, root: Any = None) -> str:
    """'<ExceptionType>: <message>' without any absolute path (OSError: its strerror only)."""
    if isinstance(exc, OSError):
        msg = exc.strerror or ("errno %s" % exc.errno if exc.errno is not None else "")
    else:
        msg = str(exc)
        for p in (path, root):
            if p:
                for form in {str(p), str(p).replace("\\", "/"), str(p).replace("/", "\\")}:
                    msg = msg.replace(form, "<file>" if p is path else "<exports root>")
    return "%s: %s" % (type(exc).__name__, msg) if msg else type(exc).__name__


# ---------------------------------------------------------------------------------------------------
# Chapter building (cached)
# ---------------------------------------------------------------------------------------------------

def _siglum_pattern(siglum: str) -> str:
    # Same boundary rule as studio.exporter._siglum_in_text: word boundaries only where the siglum starts
    # / ends with a word character, so "A (02)" is found in "... A (02) reads ..." but "B" not in "BHP".
    prefix = r"(?<!\w)" if (siglum[0].isalnum() or siglum[0] == "_") else ""
    suffix = r"(?!\w)" if (siglum[-1].isalnum() or siglum[-1] == "_") else ""
    return prefix + re.escape(siglum) + suffix


@lru_cache(maxsize=1024)
def _siglum_re(siglum: str) -> "re.Pattern[str]":
    return re.compile(_siglum_pattern(siglum))


def _mentions(text: str, sigla: Iterable[str]) -> bool:
    """True when ``text`` names one of ``sigla`` (exporter boundary rule).  A plain substring test runs
    first; the boundary pattern only runs for sigla that occur at all."""
    if not text:
        return False
    return any(s and s in text and _siglum_re(s).search(text) is not None for s in sigla)


def _referenced_sigla(verses: Sequence[Mapping[str, Any]]) -> Set[str]:
    out: Set[str] = set()
    for v in verses:
        out.update((v.get("witness_readings") or {}).keys())
        out.update((v.get("witness_refs") or {}).keys())
        out.update(v.get("absent_witnesses") or [])
        out.update(v.get("apparatus_witnesses") or [])
        for unit in v.get("apparatus") or []:
            out.update(unit.get("lemma_witnesses") or [])
            out.update(unit.get("credited_witnesses") or [])
            for var in unit.get("variants") or []:
                out.update(var.get("witnesses") or [])
        for dis in v.get("disregarded") or []:
            out.update(dis.get("witnesses") or [])
    return {str(s) for s in out if s}


def _witness_infos(rows: Iterable[Mapping[str, Any]], role: str, path: Optional[str]) -> List[WitnessInfo]:
    out: List[WitnessInfo] = []
    for w in rows or []:
        sig = str(w.get("siglum") or "")
        if not sig:
            continue
        tier = w.get("tier")
        try:
            tier = int(tier) if tier is not None else None
        except (TypeError, ValueError):
            tier = None
        lic = str(w.get("license") or w.get("licence") or "")
        title = str(w.get("title") or "")
        out.append(WitnessInfo(sig, title, tier, lic or "unknown", role,
                               classify_distribution(lic, tier, sig, path, title=title)))
    return out


def _verse_record(lang: str, book: str, chapter: int, v: Mapping[str, Any], rel: str) -> VerseRecord:
    text = str(v.get("critical_text") or "")
    stripped = text.strip()
    conf = v.get("confidence")
    try:
        conf = float(conf) if conf is not None else None
    except (TypeError, ValueError):
        conf = None
    rid = v.get("id")
    return VerseRecord(
        lang=lang, book=book, chapter=chapter, verse=int(v["verse"]),
        critical_text=text, confidence=conf, needs_review=bool(v.get("needs_review")),
        bracketed=stripped.startswith("⟦") and stripped.endswith("⟧"),
        has_bracketed_text=("⟦" in text or "⟧" in text),
        witness_readings=_freeze(dict(v.get("witness_readings") or {})),
        apparatus=_freeze(list(v.get("apparatus") or [])),
        apparatus_witnesses=tuple(str(s) for s in (v.get("apparatus_witnesses") or [])),
        absent_witnesses=tuple(str(s) for s in (v.get("absent_witnesses") or [])),
        analysis=_freeze(list(v.get("analysis") or [])),
        rationale=str(v.get("rationale") or ""),
        decision_source=str(v.get("decision_source") or ""),
        human_locked=bool(v.get("human_locked")),
        record_id=int(rid) if isinstance(rid, int) else None,
        source=rel,
    )


def _open_gate(payload: Dict[str, Any], local_sigla: Set[str]) -> Tuple[List[Dict[str, Any]], List[str], Set[str], int]:
    """Apply the exporter's open-licence scrub plus the stricter local-only set.

    Returns (verse rows, versification notes, excluded sigla, number of redacted free-text fields).
    """
    from ..exporter import scrub_chapter_for_open_export, scrub_verse_for_open_export

    # Witness metadata only: the exporter computes the excluded set.  Verses and versification notes are
    # filtered below with the same rules (its note filter runs one regex per siglum per note, which costs
    # seconds on chapters with thousands of notes; ``_mentions`` first rules sigla out by substring).
    scrubbed = scrub_chapter_for_open_export(
        admitted_witnesses=list(payload.get("admitted_witnesses") or []),
        apparatus_witnesses=list(payload.get("apparatus_witnesses") or []),
        quarantined_witnesses=[],
        versification_notes=[],
        verse_rows=[],
        excluded_sigla=sorted(local_sigla),
    )
    # The exporter keeps any siglum whose metadata it considers open; the stricter local set wins.
    excluded = set(scrubbed["excluded_sigla"]) | set(local_sigla)
    # A verse whose JSON names no excluded siglum anywhere is left as it is (the scrub would be a no-op);
    # the shortcut is unsafe only for sigla that JSON escapes, so it is off when one contains '"' or '\\'.
    shortcut = not any(('"' in s or "\\" in s) for s in excluded)
    redactions = 0
    rows: List[Dict[str, Any]] = []
    for vr in payload.get("verses") or []:
        if shortcut and not _mentions(json.dumps(vr, ensure_ascii=False), excluded):
            rows.append(vr)
            continue
        row = scrub_verse_for_open_export(vr, excluded)
        if _mentions(str(row.get("rationale") or ""), excluded):
            row["rationale"] = ""
            redactions += 1
        for unit in row.get("apparatus") or []:
            if _mentions(str(unit.get("note") or ""), excluded):
                unit["note"] = ""
                redactions += 1
        rows.append(row)
    # exporter rule: drop a note that starts with "<siglum>:" or names the siglum (the pattern covers both)
    notes = [str(n) for n in payload.get("versification_notes") or [] if not _mentions(str(n), excluded)]
    return rows, notes, excluded, redactions


NON_CANON_DETAIL = ("not one of the 70 books of the Saints.Bible canon in this checkout: no pinned versification "
                    "(its verses are listed by mapping as not_in_pinned_versification)")


def _relpath(path: str, root: str) -> str:
    try:
        rel = os.path.relpath(path, root)
    except ValueError:                     # another drive (Windows): keep the file name only
        rel = os.path.basename(path)
    return rel.replace("\\", "/")


@lru_cache(maxsize=512)
def _build_chapter(path: str, mtime_ns: int, size: int, root: str, lang: str, book: str, chapter: int,
                   open_only: bool, canon: bool = True, root_local: bool = False,
                   resolved: Optional[str] = None) -> ChapterExport:
    # ``resolved`` (the file's realpath at the time of the call) is part of the cache key only: a chapter built
    # through a symlink / junction that has since been retargeted is never served from the cache.
    rel = _relpath(path, root)
    detail_ok = "" if canon else NON_CANON_DETAIL
    # the exports root as supplied (``root_local``), the file's path inside it and the file's resolved path
    # (a symlinked / junctioned book folder or file) all count
    local_path = root_local or label_is_local_only(rel) or path_is_local_only(path)
    if local_path and open_only:
        return ChapterExport(lang, book, chapter, STATUS_MISSING_DATA, "local_only_source_excluded", rel,
                             "the file lies under a local-only (Tier 5 / quarantined) path (as supplied or "
                             "resolved)", open_only, canon=canon)
    try:
        payload = _read_payload(path)
    except (OSError, ValueError) as exc:
        return ChapterExport(lang, book, chapter, STATUS_MISSING_DATA, "export_unreadable", rel,
                             _portable_error(exc, path, root), open_only, canon=canon)
    if not isinstance(payload, dict):
        return ChapterExport(lang, book, chapter, STATUS_MISSING_DATA, "export_unreadable", rel,
                             "top level is not an object", open_only, canon=canon)
    p_book, p_chapter = payload.get("book_slug"), payload.get("chapter")
    p_lang = str(payload.get("language") or lang).lower()
    p_book_key = p_book if canon else (norm_book_key(p_book) if p_book else p_book)
    if p_book_key != book or str(p_chapter) != str(chapter) or p_lang != lang:
        return ChapterExport(lang, book, chapter, STATUS_MISSING_DATA, "export_file_mismatch", rel,
                             "file says %s %s %s" % (p_lang, p_book, p_chapter), open_only, canon=canon)

    # the path was judged above: a local one makes every witness local, an open one adds nothing per witness
    gate_path = path if local_path else None
    admitted = _witness_infos(payload.get("admitted_witnesses") or [], "admitted", gate_path)
    apparatus = _witness_infos(payload.get("apparatus_witnesses") or [], "apparatus", gate_path)
    described = {w.siglum for w in admitted + apparatus}
    undescribed = sorted(_referenced_sigla(payload.get("verses") or []) - described - PSEUDO_SIGLA)
    local_sigla = {w.siglum for w in admitted + apparatus if w.distribution == DISTRIBUTION_LOCAL}
    local_sigla.update(undescribed)

    if open_only:
        rows, notes, excluded, _redactions = _open_gate(payload, local_sigla)
        admitted = [w for w in admitted if w.siglum not in excluded and w.distribution == DISTRIBUTION_OPEN]
        apparatus = [w for w in apparatus if w.siglum not in excluded and w.distribution == DISTRIBUTION_OPEN]
        undescribed_out: Tuple[str, ...] = ()
    else:
        rows = list(payload.get("verses") or [])
        notes = [str(n) for n in payload.get("versification_notes") or []]
        undescribed_out = tuple(undescribed)

    verses: Dict[int, VerseRecord] = {}
    problems: List[str] = []
    for i, v in enumerate(rows):
        try:
            rec = _verse_record(lang, book, chapter, v, rel)
        except (KeyError, TypeError, ValueError) as exc:
            problems.append("verse row %d ignored: %s: %s" % (i, type(exc).__name__, exc))
            continue
        if rec.verse in verses:   # exports have unique verse numbers; keep the first and say so
            problems.append("verse %d occurs twice; the second row (index %d) is ignored" % (rec.verse, i))
            continue
        verses[rec.verse] = rec
    meta = {k: payload.get(k) for k in ("edition", "language", "division", "book_title", "usfm_code",
                                         "versification", "versification_anchor", "orthographic_base",
                                         "updated_at", "model_used") if k in payload}
    return ChapterExport(
        lang=lang, book=book, chapter=chapter, status=PRESENT, reason="ok", path=rel, detail=detail_ok,
        open_only=open_only, meta=_freeze(meta), admitted_witnesses=tuple(admitted),
        apparatus_witnesses=tuple(apparatus), undescribed_sigla=undescribed_out,
        versification_notes=tuple(notes), verses=MappingProxyType(dict(sorted(verses.items()))),
        problems=tuple(problems), canon=canon,
    )


@lru_cache(maxsize=256)
def _verse_inventory(reader_key: Tuple[str, bool, bool], lang: str, book: str,
                     signature: Tuple[Tuple[int, str, int, int], ...]) -> Mapping[int, FrozenSet[int]]:
    """Cached by the chapter files' (chapter, path, mtime_ns, size); computed by ``ExportsReader``."""
    root, open_only, root_local = reader_key
    rd = ExportsReader(root, open_only=open_only)
    rd.root_local_only = rd.root_local_only or root_local
    out: Dict[int, FrozenSet[int]] = {}
    for chapter, _path, _m, _s in signature:
        ch = rd.chapter(lang, book, chapter)
        if ch.present:
            out[chapter] = frozenset(ch.verses)
    return MappingProxyType(out)


# ---------------------------------------------------------------------------------------------------
# Public reader
# ---------------------------------------------------------------------------------------------------

class ExportsReader:
    """Read-only access to the chapter exports under one root.

    >>> r = ExportsReader()                                   # repository exports, open-licence gate on
    >>> r.verse('greek', 'psalms', 39, 7).text                # doctest: +SKIP
    'θυσίαν καὶ προσφορὰν οὐκ ἠθέλησας, σῶμα δὲ κατηρτίσω μοι· ...'
    """

    def __init__(self, root: Optional[Any] = None, open_only: bool = True) -> None:
        self.root = Path(root) if root is not None else default_exports_root()
        self.open_only = bool(open_only)
        #: The root itself, as supplied or resolved (a symlink / junction), lies under a quarantine folder:
        #: every file read through this reader is local-only (absent in open mode).
        self.root_local_only = path_is_local_only(self.root)

    def __repr__(self) -> str:
        return "ExportsReader(root=%r, open_only=%r)" % (str(self.root), self.open_only)

    def _root_key(self) -> str:
        return str(self.root.resolve()) if self.root.exists() else str(self.root)

    def language_dir(self, lang: str) -> Path:
        return self.root / EXPORT_DIRS[norm_lang(lang)]

    def _books(self, lang: str, book: Any) -> Tuple[Optional[Any], str, Mapping[int, Tuple[str, ...]]]:
        """(canon BookInfo or None, slug, {chapter: candidate paths}) of a book in one language."""
        scan = _scan(self._root_key(), lang)
        try:
            b = book_info(book)
        except KeyError:
            key = norm_book_key(book)
            return None, key, scan.extra.get(key, MappingProxyType({}))
        return b, b.slug, scan.canon.get(b.slug, MappingProxyType({}))

    def chapter_files(self, lang: str, book: str) -> Dict[int, Path]:
        """{chapter: path} of the export files of one book (the preferred file when there are several).

        Works for a book outside the canon too (``extra_books``); ``{}`` when the export has no such book.
        """
        lang = norm_lang(lang)
        b, _slug, cands = self._books(lang, book)
        return {c: Path(self._pick(paths, b)) for c, paths in sorted(cands.items())}

    @staticmethod
    def _pick(paths: Sequence[str], b: Any) -> str:
        if len(paths) == 1:
            return paths[0]
        if b is None:
            return sorted(paths)[0]
        # Prefer the catalogue's own folder and division; otherwise the first in sorted order.
        ranked = sorted(paths, key=lambda p: (Path(p).parent.name != b.folder_name,
                                              Path(p).parent.parent.name != b.division, p))
        return ranked[0]

    def books_available(self, lang: str) -> List[str]:
        """Slugs of the CANON books with at least one export file in ``lang``, in canonical order (books
        outside the 70-book canon are listed by ``extra_books``)."""
        lang = norm_lang(lang)
        return sorted(_scan(self._root_key(), lang).canon, key=lambda slug: book_info(slug).order)

    def extra_books(self, lang: str) -> List[str]:
        """Slugs (as the files declare them, lower case) of the books in ``lang``'s export that are not in the
        70-book canon of this checkout (e.g. ``['tobit']`` in a newer local export), sorted."""
        return sorted(_scan(self._root_key(), norm_lang(lang)).extra)

    def chapter(self, lang: str, book: str, chapter: int) -> ChapterExport:
        """The chapter export, or a ``missing_data`` record saying why there is none.

        Reasons: ``book_not_in_studio`` (not one of the 70 books and the export has no such book, e.g. Tobit
        in the public exports), ``export_root_absent``, ``language_lacks_book`` (the catalogue has no such
        book in the language and no file exists), ``export_chapter_absent``, ``export_unreadable``,
        ``export_file_mismatch``, ``local_only_source_excluded`` (open mode only).  A book outside the canon
        that the export does hold is read like any other (``canon=False``, ``detail`` says why it has no
        pinned versification).
        """
        lang = norm_lang(lang)
        chapter = int(chapter)
        if not self.language_dir(lang).is_dir():
            try:
                slug = book_info(book).slug
            except KeyError:
                return ChapterExport(lang, str(book), chapter, STATUS_MISSING_DATA, "book_not_in_studio", None,
                                     "not one of the 70 books of the Saints.Bible canon", self.open_only,
                                     canon=False)
            return ChapterExport(lang, slug, chapter, STATUS_MISSING_DATA, "export_root_absent", None,
                                 "no %s under the exports root" % EXPORT_DIRS[lang], self.open_only)
        b, slug, cands = self._books(lang, book)
        canon = b is not None
        if not canon and not cands:
            return ChapterExport(lang, str(book), chapter, STATUS_MISSING_DATA, "book_not_in_studio", None,
                                 "not one of the 70 books of the Saints.Bible canon", self.open_only, canon=False)
        paths = cands.get(chapter)
        if not paths:
            if canon:
                reason = "export_chapter_absent" if b.has(lang) else "language_lacks_book"
                detail = ""
            else:
                reason, detail = "export_chapter_absent", NON_CANON_DETAIL
            return ChapterExport(lang, slug, chapter, STATUS_MISSING_DATA, reason, None, detail, self.open_only,
                                 canon=canon)
        path = self._pick(paths, b)
        root_key = self._root_key()
        try:
            st = os.stat(path)
        except OSError as exc:
            return ChapterExport(lang, slug, chapter, STATUS_MISSING_DATA, "export_unreadable", _relpath(path, root_key),
                                 _portable_error(exc, path, root_key), self.open_only, canon=canon)
        ch = _build_chapter(path, st.st_mtime_ns, st.st_size, root_key, lang, slug, chapter, self.open_only, canon,
                            self.root_local_only, resolved_path(path))
        if len(paths) > 1:   # never silently: say which other files claimed the same chapter
            others = [_relpath(p, root_key) for p in paths if p != path]
            ch = replace(ch, problems=ch.problems + ("other files for this chapter ignored: %s" % ", ".join(others),))
        return ch

    def verse(self, lang: str, book: str, chapter: int, verse: int) -> VerseLookup:
        return _lookup(self.chapter(lang, book, chapter), int(verse))

    def verses(self, lang: str, book: str, refs: Iterable[Sequence[int]]) -> List[VerseLookup]:
        """One lookup per (chapter, verse) ref, in the order given."""
        return [self.verse(lang, book, int(r[0]), int(r[1])) for r in refs]

    def verse_inventory(self, lang: str, book: str) -> Mapping[int, FrozenSet[int]]:
        """{chapter: frozenset(verse numbers)} that the export of ``book`` in ``lang`` actually holds (chapters
        whose file the reader cannot use -- absent, unreadable, local-only in open mode -- are left out).

        Cached by the files' (path, mtime, size); the export's own numbering (source-native)."""
        lang = norm_lang(lang)
        sig = []
        for c, p in self.chapter_files(lang, book).items():
            try:
                st = os.stat(p)
                sig.append((c, str(p), int(st.st_mtime_ns), int(st.st_size)))
            except OSError:
                sig.append((c, str(p), -1, -1))
        _b, slug, _c = self._books(lang, book)
        return _verse_inventory((self._root_key(), self.open_only, self.root_local_only), lang, slug, tuple(sig))

    def info(self) -> Dict[str, Any]:
        """Portable description of what this reader reads (no absolute path): the root as
        ``portable_location`` gives it, the gate mode, and per language the folder and its book counts."""
        root = self.root
        langs: Dict[str, Any] = {}
        for lang in LANGS:
            d = self.language_dir(lang)
            present = d.is_dir()
            langs[lang] = {"dir": EXPORT_DIRS[lang], "present": present,
                           "canon_books": len(self.books_available(lang)) if present else 0,
                           "extra_books": self.extra_books(lang) if present else []}
        out = {"exports_root": portable_location(root), "open_only": self.open_only, "languages": langs}
        if self.root_local_only:
            out["exports_root_local_only"] = True       # every chapter file under it is local-only
        return out


def chapter_licence_summary(ch: ChapterExport) -> Dict[str, Any]:
    """Witness lists of a chapter with licences, for reports (only what the gate let through)."""
    return {
        "admitted_witnesses": [w.to_dict() for w in ch.admitted_witnesses],
        "apparatus_witnesses": [w.to_dict() for w in ch.apparatus_witnesses],
        "undescribed_sigla": list(ch.undescribed_sigla),
        "open_only": ch.open_only,
    }


__all__ = [
    "ENV_EXPORTS_ROOT", "EXPORT_DIRS", "LOCAL_ONLY_PATH_MARKERS", "PSEUDO_SIGLA",
    "DISTRIBUTION_OPEN", "DISTRIBUTION_LOCAL", "LANGS", "EXTERNAL_LOCATION", "NON_CANON_DETAIL",
    "LICENCE_OPEN", "LICENCE_RESTRICTED", "LICENCE_UNKNOWN",
    "default_exports_root", "portable_location", "path_is_local_only", "label_is_local_only", "path_local_only_reason", "resolved_path",
    "gate_paths", "licence_uncertain", "explicit_restriction",
    "normalise_licence", "licence_match_text", "licence_verdict", "distribution_for_path", "normalise_siglum",
    "is_known_local_siglum", "classify_distribution", "norm_book_key", "thaw", "clear_cache",
    "WitnessInfo", "VerseRecord", "ChapterExport", "VerseLookup", "ExportsReader", "chapter_licence_summary",
]
