"""Token-Level Multi-Witness Collation & Substantive vs. Noise Classifier."""

from __future__ import annotations
import difflib
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple

PUNCT_RE = re.compile(r"[.,;··:!?\"'«»“”‘’()\[\]{}⟨⟩¶˚¦־׃]+")

# Known Koine / Alexandrian uncial itacisms & orthographic equivalents normalized in eclectic critical text
GREEK_ITACISM_CANONICAL = {
    "ἴδεν": "εἶδεν",
    "ἴδον": "εἶδον",
    "ἴδαμεν": "εἴδομεν",
    "ἴδετε": "εἴδετε",
    "δαυεὶδ": "Δαυίδ",
    "δαυείδ": "Δαυίδ",
    "δαυὶδ": "Δαυίδ",
    "πρωῒ": "πρωί",
}


@dataclass
class VariationSlot:
    index: int
    readings: Dict[str, List[str]]  # normalized/display reading -> list of witness sigla
    raw_forms: Dict[str, List[str]]  # exact raw form -> list of witness sigla
    kind: str  # "unanimous", "orthographic_noise", "substantive_variant"
    notes: str = ""


@dataclass
class CollatedVerse:
    verse: int
    witness_texts: Dict[str, str]           # siglum -> verbatim text
    witness_weights: Dict[str, float]       # siglum -> weight
    slots: List[VariationSlot] = field(default_factory=list)
    external_apparatus: List[str] = field(default_factory=list)


def strip_punct(token: str) -> str:
    return PUNCT_RE.sub("", token).strip()


def strip_diacritics(s: str) -> str:
    nfd = unicodedata.normalize("NFD", s)
    # Remove combining marks (accents, breathings, cantillation, niqqud)
    base = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", base)


def canonical_compare_key(token: str, language: str) -> str:
    """Key that groups pure capitalization, punctuation, and ligature differences together."""
    clean = strip_punct(token)
    if not clean:
        return ""
    lang = language.lower()
    if lang == "greek":
        low = unicodedata.normalize("NFC", clean.lower())
        # Treat final sigma and medial sigma identically
        low = low.replace("ς", "σ")
        return strip_diacritics(low)
    if lang == "latin":
        low = clean.lower().replace("æ", "ae").replace("œ", "oe").replace("j", "i").replace("v", "u")
        return strip_diacritics(low)
    if lang == "hebrew":
        # Strip cantillation (U+0591..U+05AF) and meteg (U+05BD), keep consonants + vowels
        nfd = unicodedata.normalize("NFD", clean)
        kept = [
            ch for ch in nfd
            if not (0x0591 <= ord(ch) <= 0x05AF or ord(ch) in (0x05BD, 0x05BF, 0x05C0))
        ]
        return unicodedata.normalize("NFC", "".join(kept)).replace("־", " ")
    return clean.lower()


def is_orthographic_equivalence(forms: List[str], language: str) -> Tuple[bool, str]:
    """Check whether multiple surface forms differ only by orthography, movable-nu, itacism, or capitalization."""
    non_empty = [strip_punct(f) for f in forms if strip_punct(f)]
    if len(non_empty) != len(forms):
        # One witness has a word and another omits it -> substantive!
        return False, ""
    if len(set(non_empty)) <= 1:
        return True, "Punctuation / spacing difference only"

    keys = {canonical_compare_key(f, language) for f in non_empty}
    if len(keys) == 1:
        # Check if all-caps uncial incipit vs mixed-case
        if any(f.isupper() and len(f) > 1 for f in non_empty):
            return True, "Diplomatic uncial capitalization vs. critical mixed-case accentuation"
        if language == "latin":
            return True, "Latin orthographic convention (u/v, i/j, æ/ae, capitalization)"
        if language == "hebrew":
            return True, "Masoretic cantillation / meteg / maqaf formatting difference"
        return True, "Accentuation / capitalization / breathing convention"

    if language == "greek":
        # Movable-nu (ἐκάλεσεν vs ἐκάλεσε, εἶπεν vs εἶπε, πᾶσιν vs πᾶσι)
        stripped_nu = {re.sub(r"ν$", "", k) for k in keys}
        if len(stripped_nu) == 1 and all(len(x) >= 3 for x in stripped_nu):
            return True, "Euphonic movable-nu (-ν) variation"

        # Common ει / ι itacism (εἶδεν vs ἴδεν, Δαυίδ vs Δαυείδ)
        itac_keys = {k.replace("ει", "ι") for k in keys}
        if len(itac_keys) == 1:
            return True, "Koine/Uncial itacistic spelling (ει / ι equivalence)"

    return False, ""


def normalize_critical_token(raw_tok: str, is_sentence_start: bool, language: str, next_tok: str = "") -> str:
    """Normalize diplomatic uncial all-caps or known uncial itacisms into clean critical orthography."""
    if language != "greek":
        return raw_tok

    # Preserve trailing punctuation
    m = re.match(r"^(\[?)([^\s.,;··:!?]+?)(\]?)([.,;··:!?]*)$", raw_tok)
    if not m:
        return raw_tok
    lbr, core, rbr, punct = m.groups()

    # Handle Swete/Brenton uncial/drop-cap incipits like ΕΝ / ἘΝ ΑΡΧΗ
    if core in ("ΕΝ", "ἘΝ"):
        core = "Ἐν" if is_sentence_start else "ἐν"
    elif core == "ΑΡΧΗ":
        core = "ἀρχῇ"
    elif core == "ΚΑΙ" and len(core) > 1:
        core = "Καὶ" if is_sentence_start else "καὶ"
    elif core.lower() in GREEK_ITACISM_CANONICAL:
        repl = GREEK_ITACISM_CANONICAL[core.lower()]
        if core[0].isupper() and not repl[0].isupper():
            repl = repl[0].upper() + repl[1:]
        core = repl

    return f"{lbr}{core}{rbr}{punct}"


def tokenize_for_alignment(text: str, language: str) -> List[str]:
    if language == "hebrew":
        # Keep maqaf-joined units split consistently or space-tokenized
        return [t for t in text.split() if t]
    return [t for t in text.split() if t]


def align_witnesses_for_verse(
    verse_num: int,
    witness_texts: Dict[str, str],
    witness_weights: Dict[str, float],
    language: str,
    external_apparatus: List[str] | None = None,
) -> CollatedVerse:
    """Align all witness texts for one verse into word/phrase variation slots."""
    cv = CollatedVerse(
        verse=verse_num,
        witness_texts=witness_texts,
        witness_weights=witness_weights,
        external_apparatus=external_apparatus or [],
    )
    if not witness_texts:
        return cv

    # Choose highest-weight witness present in this verse as alignment pivot
    ordered_sigla = sorted(
        witness_texts.keys(),
        key=lambda s: (-witness_weights.get(s, 0.5), s),
    )
    pivot_sig = ordered_sigla[0]
    pivot_tokens = tokenize_for_alignment(witness_texts[pivot_sig], language)
    pivot_keys = [canonical_compare_key(t, language) for t in pivot_tokens]

    # For each position i in pivot (0..N-1), record what each witness reads, plus insertions before i (and at end N)
    n = len(pivot_tokens)
    pos_map: List[Dict[str, str]] = [{pivot_sig: pivot_tokens[i]} for i in range(n)]
    ins_map: List[Dict[str, str]] = [{} for _ in range(n + 1)]

    for sig in ordered_sigla[1:]:
        w_tokens = tokenize_for_alignment(witness_texts[sig], language)
        w_keys = [canonical_compare_key(t, language) for t in w_tokens]
        matcher = difflib.SequenceMatcher(a=pivot_keys, b=w_keys, autojunk=False)
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                for offset in range(i2 - i1):
                    pos_map[i1 + offset][sig] = w_tokens[j1 + offset]
            elif tag == "replace":
                p_len = i2 - i1
                w_len = j2 - j1
                common = min(p_len, w_len)
                for offset in range(common):
                    pos_map[i1 + offset][sig] = w_tokens[j1 + offset]
                if p_len > w_len:
                    for offset in range(common, p_len):
                        pos_map[i1 + offset][sig] = ""  # omission
                elif w_len > p_len:
                    # Attach extra words to the last replaced token so phrase variants stay coherent
                    target_idx = i1 + common - 1 if common > 0 else i1
                    extra = " ".join(w_tokens[j1 + common : j2])
                    pos_map[target_idx][sig] = (pos_map[target_idx].get(sig, "") + " " + extra).strip()
            elif tag == "delete":
                for i in range(i1, i2):
                    pos_map[i][sig] = ""
            elif tag == "insert":
                ins_map[i1][sig] = " ".join(w_tokens[j1:j2])

    slot_idx = 0
    for i in range(n + 1):
        # First check any pure insertion slot before token i
        if ins_map[i]:
            readings_by_form: Dict[str, List[str]] = {}
            for sig in ordered_sigla:
                form = ins_map[i].get(sig, "")
                disp = form if form else "om."
                readings_by_form.setdefault(disp, []).append(sig)
            cv.slots.append(
                VariationSlot(
                    index=slot_idx,
                    readings=readings_by_form,
                    raw_forms=readings_by_form,
                    kind="substantive_variant",
                    notes="Addition / omission between witnesses",
                )
            )
            slot_idx += 1

        if i == n:
            break

        raw_by_form: Dict[str, List[str]] = {}
        stripped_by_form: Dict[str, List[str]] = {}
        for sig in ordered_sigla:
            rf = pos_map[i].get(sig, "")
            disp_raw = rf if rf else "om."
            raw_by_form.setdefault(disp_raw, []).append(sig)
            sf = " ".join(strip_punct(x) for x in rf.split()).strip() if rf else "om."
            stripped_by_form.setdefault(sf or "om.", []).append(sig)

        if len(raw_by_form) == 1:
            kind = "unanimous"
            note = ""
        else:
            all_raw = [k if k != "om." else "" for k in raw_by_form.keys()]
            is_ortho, reason = is_orthographic_equivalence(all_raw, language)
            if is_ortho:
                kind = "orthographic_noise"
                note = reason
            else:
                kind = "substantive_variant"
                note = "Lexical, morphological, or omission/addition variant"

        cv.slots.append(
            VariationSlot(
                index=slot_idx,
                readings=stripped_by_form,
                raw_forms=raw_by_form,
                kind=kind,
                notes=note,
            )
        )
        slot_idx += 1

    return cv
