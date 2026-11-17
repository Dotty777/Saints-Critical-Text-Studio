"""100% Offline Philological Gatekeeper & Reasoned-Eclectic Text-Critical Brain.

Works completely air-gapped on desktop with zero internet and zero external dependencies.
"""

from __future__ import annotations
import re
import unicodedata
from typing import Any, Dict, List, Tuple

from ..collator import (
    CollatedVerse,
    VariationSlot,
    canonical_compare_key,
    normalize_critical_token,
    strip_punct,
)
from .base import (
    ApparatusItem,
    CriticalBrainProvider,
    DisregardedItem,
    GatekeeperVerdict,
    VerseAdjudication,
)

RESTRICTED_LICENSE_PATTERNS = [
    (r"\bby-nc(?:-sa|-nd)?\b", "Creative Commons NonCommercial (CC BY-NC*)"),
    (r"\bnon-?commercial\b", "NonCommercial restriction"),
    (r"\bno-?derivatives\b|\bby-nd\b", "NoDerivatives restriction (prohibits critical adaptation)"),
    (r"all rights reserved", "All Rights Reserved copyright notice"),
    (r"deutsche bibelgesellschaft", "Protected Deutsche Bibelgesellschaft edition (e.g., NA28/UBS5/Rahlfs-Hanhart/Stuttgart)"),
    (r"novum testamentum graece\s*2[678]", "Copyrighted Nestle-Aland edition"),
    (r"weber[\-–]gryson", "Copyrighted Stuttgart Vulgate apparatus/text"),
    (r"libreria editrice vaticana", "Copyrighted Nova Vulgata imprint"),
]

OPEN_LICENSE_PATTERNS = [
    (r"public domain|cc0|unlicense", "Public Domain / CC0"),
    (r"cc[\s\-]*by[\s\-]*4\.0", "CC BY 4.0"),
    (r"cc[\s\-]*by[\s\-]*sa[\s\-]*(?:3\.0|4\.0)", "CC BY-SA"),
    (r"\bmit license\b|\bapache license\b", "Permissive Open Source (MIT/Apache)"),
]


def _script_ratio(text: str, language: str) -> Tuple[float, float, int]:
    """Return (expected_script_ratio, replacement_char_ratio, glued_token_count)."""
    letters = [ch for ch in text if ch.isalpha()]
    if not letters:
        return 0.0, 0.0, 0
    repl_count = text.count("\ufffd")
    lang = language.lower()
    good = 0
    for ch in letters:
        cp = ord(ch)
        if lang == "greek" and ((0x0370 <= cp <= 0x03FF) or (0x1F00 <= cp <= 0x1FFF)):
            good += 1
        elif lang == "hebrew" and (0x0590 <= cp <= 0x05FF or 0xFB1D <= cp <= 0xFB4F):
            good += 1
        elif lang == "latin" and (cp < 0x0250):
            good += 1

    # Strip XML tags before measuring token lengths so XML markup isn't mistaken for glued words
    plain = re.sub(r"<[^>]+>", " ", text)
    tokens = plain.split()
    glued = 0
    for tok in tokens:
        if len(tok) > 38 and "http" not in tok:
            glued += 1
        elif lang == "hebrew" and "/" in tok and any(0x0590 <= ord(c) <= 0x05FF for c in tok):
            glued += 1
    return good / max(1, len(letters)), repl_count / max(1, len(text)), glued


def _edition_family(siglum: str) -> str:
    """Group digital re-encodings of the same underlying printed edition so they never double-vote."""
    s = siglum.lower()
    if "swete" in s or "1st1k" in s:
        return "swete_uncial_edition"
    if "clem" in s:
        return "sixto_clementine_edition"
    if "wlc" in s or "leningrad" in s:
        return "leningrad_codex"
    return siglum


def _family_weighted_sum(sigla: List[str], weights: Dict[str, float]) -> float:
    by_fam: Dict[str, float] = {}
    for s in sigla:
        fam = _edition_family(s)
        by_fam[fam] = max(by_fam.get(fam, 0.0), weights.get(s, 0.5))
    return sum(by_fam.values())


KNOWN_LEIPZIG_OCR_TYPOS = {
    "συστεματα": "συστηματα",
    "κορπιμον": "καρπιμον",
    "πατησ": "πασησ",
}


def _greek_token_defect_penalty(raw_tok: str) -> Tuple[float, str]:
    """Detect OCR typos, missing initial breathings, or impossible rough breathings on ἐξ-."""
    clean = strip_punct(raw_tok)
    if not clean:
        return 0.0, ""
    nfd = unicodedata.normalize("NFD", clean)
    # Initial Greek vowel without any breathing mark (and not all-caps uncial)
    first_base = nfd[0].lower()
    if first_base in "αεηιουω" and not clean.isupper() and len(clean) > 1:
        marks = []
        for ch in nfd[1:]:
            if unicodedata.category(ch) == "Mn":
                marks.append(ord(ch))
            else:
                break
        if 0x0313 not in marks and 0x0314 not in marks:
            return 0.65, "Missing Greek breathing mark on initial vowel (OCR defect)"
        # Rough breathing (U+0314) on ἐξ- prefix (e.g. Ἑξαγαγέτω)
        if 0x0314 in marks and clean.lower().startswith(("ἑξ", "ἑκ")):
            if not clean.lower().startswith(("ἑξή", "ἑξακ", "ἕξ")):
                return 0.65, "Spurious rough breathing on ἐξ- prefix (OCR defect)"
    if clean in ("κἀθ", "κἀθ᾽", "κἀθ’"):
        return 0.55, "Spurious crasis breathing on καθ’ (OCR defect)"
    return 0.0, ""
def _token_jaccard(a: str, b: str, language: str) -> float:
    ta = {canonical_compare_key(t, language) for t in re.sub(r"<[^>]+>", " ", a).split()}
    tb = {canonical_compare_key(t, language) for t in re.sub(r"<[^>]+>", " ", b).split()}
    ta.discard("")
    tb.discard("")
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


class OfflinePhilologicalBrain(CriticalBrainProvider):
    provider_id = "offline_philological"
    display_name = "Offline Philological Brain (Air-Gapped · Zero Internet)"
    requires_internet = False

    def evaluate_witness(
        self,
        language: str,
        title: str,
        declared_license: str,
        sample_text: str,
        file_meta: Dict[str, Any],
        existing_samples: Dict[str, str],
    ) -> GatekeeperVerdict:
        reasons: List[str] = []
        combined_header = f"{title}\n{declared_license}\n{sample_text[:3500]}".lower()

        # 1. License & Copyright Gatekeeping
        detected_lic = declared_license.strip() or "Unspecified (Requires Verification)"
        license_safe = 0.75
        restricted_hit = None
        for pat, desc in RESTRICTED_LICENSE_PATTERNS:
            if re.search(pat, combined_header, flags=re.IGNORECASE):
                restricted_hit = desc
                license_safe = 0.05
                detected_lic = desc
                break

        if not restricted_hit:
            for pat, desc in OPEN_LICENSE_PATTERNS:
                if re.search(pat, combined_header, flags=re.IGNORECASE):
                    detected_lic = desc
                    license_safe = 1.0
                    reasons.append(f"Verified open license / public-domain status: {desc}.")
                    break
            else:
                if declared_license.strip():
                    reasons.append(f"User-declared license: {declared_license} (no restrictive NC/ND markers found).")
                    license_safe = 0.85
                else:
                    reasons.append("No explicit license tag found in header; defaulted to provisional caution.")

        # 2. Script Purity & Transcription Corruption Check
        # Strip XML header metadata before measuring target script ratio if body exists
        body_probe = sample_text
        for marker in ("<body", "<osisText", "\\c 1", "<c id="):
            idx = sample_text.find(marker)
            if idx != -1:
                body_probe = sample_text[idx:]
                break

        script_ratio, repl_ratio, glued_count = _script_ratio(body_probe, language)
        quality = min(1.0, max(0.0, script_ratio * 1.05 - repl_ratio * 10.0 - min(0.85, glued_count * 0.12)))

        if not sample_text.strip():
            return GatekeeperVerdict(
                decision="DISREGARDED_CORRUPT",
                tier_assigned=0,
                recommended_weight=0.0,
                detected_license=detected_lic,
                detected_text_type="Empty / Unreadable File",
                confidence=0.99,
                scores={"license_safe": license_safe, "independence": 0.0, "quality": 0.0},
                summary="DISREGARDED: File is empty or unreadable.",
                reasons=["No readable text could be extracted from file."],
            )

        if restricted_hit:
            reasons.append(f"Restricted clause detected ({restricted_hit}); quarantined to Tier 5 Study-Only to keep the Critical Text 100% open-source.")
            return GatekeeperVerdict(
                decision="QUARANTINED_NC",
                tier_assigned=5,
                recommended_weight=0.0,
                detected_license=detected_lic,
                detected_text_type="Quarantined Study Reference",
                confidence=0.98,
                scores={"license_safe": license_safe, "independence": 0.75, "quality": round(quality, 2)},
                summary=f"QUARANTINED (Tier 5): Blocked from open Critical Text ingestion due to {restricted_hit}.",
                reasons=reasons,
            )

        if script_ratio < 0.25:
            reasons.append(
                f"Target script ratio for {language.title()} is only {script_ratio:.0%}; text appears to be English prose, wrong language, or severe OCR garbage."
            )
            return GatekeeperVerdict(
                decision="DISREGARDED_CORRUPT",
                tier_assigned=0,
                recommended_weight=0.0,
                detected_license=detected_lic,
                detected_text_type="Non-Target Script / Corrupt OCR",
                confidence=0.95,
                scores={"license_safe": license_safe, "independence": 0.2, "quality": round(quality, 2)},
                summary=f"DISREGARDED: Insufficient {language.title()} script density ({script_ratio:.0%}).",
                reasons=reasons,
            )

        if glued_count >= 5 or repl_ratio > 0.02:
            reasons.append(
                f"Detected {glued_count} glued/malformed tokens and {repl_ratio:.1%} encoding-replacement characters."
            )
            return GatekeeperVerdict(
                decision="DISREGARDED_CORRUPT",
                tier_assigned=0,
                recommended_weight=0.0,
                detected_license=detected_lic,
                detected_text_type="Defective Digital Transcription",
                confidence=0.96,
                scores={"license_safe": license_safe, "independence": 0.25, "quality": round(quality, 2)},
                summary="DISREGARDED: Word-boundary or character-encoding corruption detected.",
                reasons=reasons,
            )

        # 3. Duplication & Genealogical Independence Analysis
        best_match_sig = ""
        best_sim = 0.0
        for sig, ex_sample in existing_samples.items():
            sim = _token_jaccard(body_probe[:3000], ex_sample[:3000], language)
            if sim > best_sim:
                best_sim = sim
                best_match_sig = sig

        independence = round(max(0.05, 1.0 - max(0.0, best_sim - 0.55) * 1.8), 2)
        if best_sim >= 0.985:
            reasons.append(
                f"Sample text is {best_sim:.1%} lexically identical to already-admitted witness '{best_match_sig}'; admitting it would double-count the same witness."
            )
            return GatekeeperVerdict(
                decision="DISREGARDED_DUPLICATE",
                tier_assigned=0,
                recommended_weight=0.0,
                detected_license=detected_lic,
                detected_text_type=f"Duplicate of {best_match_sig}",
                confidence=0.94,
                scores={"license_safe": license_safe, "independence": 0.05, "quality": round(quality, 2)},
                summary=f"DISREGARDED (Duplicate): {best_sim:.1%} overlap with existing witness {best_match_sig}.",
                reasons=reasons,
            )

        # 4. Classify Text-Type, Tier, and Genealogical Weight
        low_title = f"{title} {sample_text[:800]}".lower()
        if any(k in low_title for k in ["papyrus", "p45", "p46", "p66", "p75", "sinaiticus", "vaticanus", "alexandrinus", "amiatinus", "bezae", "dead sea", "qumran", "uncial"]):
            tier = 4 if language == "greek" else 2
            text_type = "Primary Ancient Manuscript Transcription"
            weight = 0.96
        elif any(k in low_title for k in ["byzantine", "robinson", "patriarchal", "receptus", "stephanus", "scrivener", "samaritan"]):
            tier = 3
            text_type = "Ecclesiastical / Traditional Stream"
            weight = 0.72
        elif any(k in low_title for k in ["westcott", "tischendorf", "nestle", "brenton", "sixtine", "hetzenauer", "wordsworth"]):
            tier = 2
            text_type = "Historic Critical / Diplomatic Edition (PD)"
            weight = 0.88
        else:
            tier = 1
            text_type = "Open Critical / Digital Base Witness"
            weight = 0.86

        reasons.append(
            f"Clean {language.title()} script ({script_ratio:.0%} purity), format '{file_meta.get('detected_format', 'plain')}', assigned to Tier {tier} ({text_type}) with weight {weight:.2f}."
        )
        return GatekeeperVerdict(
            decision="ADMITTED",
            tier_assigned=tier,
            recommended_weight=weight,
            detected_license=detected_lic,
            detected_text_type=text_type,
            confidence=0.95,
            scores={"license_safe": license_safe, "independence": independence, "quality": round(quality, 2)},
            summary=f"ADMITTED (Tier {tier}, weight {weight:.2f}): Valid open {language.title()} witness ({text_type}).",
            reasons=reasons,
        )

    def adjudicate_chapter(
        self,
        language: str,
        book_title: str,
        chapter: int,
        collated_verses: List[CollatedVerse],
    ) -> List[VerseAdjudication]:
        results: List[VerseAdjudication] = []
        for cv in collated_verses:
            results.append(self._adjudicate_single_verse(language, book_title, chapter, cv))
        return results

    def _choose_best_surface_form(
        self,
        slot: VariationSlot,
        winning_sigla: List[str],
        weights: Dict[str, float],
        is_start: bool,
        language: str,
    ) -> str:
        # Prefer clean mixed-case Unicode form over all-caps uncial or OCR-defective form
        candidates: List[Tuple[float, str]] = []
        for raw_form, sigla in slot.raw_forms.items():
            if raw_form == "om.":
                continue
            overlap = [s for s in sigla if s in winning_sigla]
            if not overlap:
                continue
            score = _family_weighted_sum(overlap, weights)
            if language == "greek":
                has_accent = any(unicodedata.category(c) == "Mn" for c in unicodedata.normalize("NFD", raw_form))
                if has_accent:
                    score += 0.35
                if raw_form.isupper() and len(strip_punct(raw_form)) > 1:
                    score -= 0.25
                if strip_punct(raw_form).lower() in ("ἴδεν", "ἴδον"):
                    score -= 0.20
                pen, _ = _greek_token_defect_penalty(raw_form)
                score -= pen
            elif language == "latin":
                if raw_form[0].isupper() and is_start:
                    score += 0.15
                if "v" in raw_form.lower() or "æ" in raw_form.lower():
                    score += 0.08
            candidates.append((score, raw_form))

        if not candidates:
            return ""
        candidates.sort(key=lambda x: (-x[0], x[1]))
        chosen = candidates[0][1]
        return normalize_critical_token(chosen, is_start, language)

    def _adjudicate_single_verse(
        self,
        language: str,
        book_title: str,
        chapter: int,
        cv: CollatedVerse,
    ) -> VerseAdjudication:
        if not cv.slots:
            return VerseAdjudication(
                verse=cv.verse,
                critical_text="",
                confidence=0.0,
                decision_source=self.display_name,
                rationale="No admitted witnesses attest this verse.",
            )

        chosen_tokens: List[str] = []
        apparatus_items: List[ApparatusItem] = []
        disregarded_items: List[DisregardedItem] = []
        rationale_notes: List[str] = []
        confidences: List[float] = []

        total_weight = _family_weighted_sum(list(cv.witness_texts.keys()), cv.witness_weights) or 1.0

        for idx, slot in enumerate(cv.slots):
            is_start = len(chosen_tokens) == 0
            prev_ckey = canonical_compare_key(chosen_tokens[-1], language) if chosen_tokens else ""

            if slot.kind == "unanimous":
                raw_form = next(iter(slot.raw_forms.keys()))
                if raw_form != "om.":
                    norm_tok = normalize_critical_token(raw_form, is_start, language)
                    if norm_tok != raw_form:
                        disregarded_items.append(
                            DisregardedItem(
                                slot_index=idx,
                                kept_form=norm_tok,
                                disregarded_forms=[raw_form],
                                witnesses=list(cv.witness_texts.keys()),
                                reason="Diplomatic uncial orthography normalized to standard critical form",
                            )
                        )
                    chosen_tokens.append(norm_tok)
                confidences.append(1.0)
                continue

            if slot.kind == "orthographic_noise":
                all_sigla = list(cv.witness_texts.keys())
                kept = self._choose_best_surface_form(slot, all_sigla, cv.witness_weights, is_start, language)
                other_forms = [f for f in slot.raw_forms.keys() if f != kept and strip_punct(f) != strip_punct(kept)]
                if not other_forms:
                    other_forms = [f for f in slot.raw_forms.keys() if f != kept]
                if other_forms:
                    other_sigs = sorted({s for f in other_forms for s in slot.raw_forms.get(f, [])})
                    disregarded_items.append(
                        DisregardedItem(
                            slot_index=idx,
                            kept_form=kept,
                            disregarded_forms=other_forms,
                            witnesses=other_sigs,
                            reason=slot.notes or "Orthographic / punctuation / movable-nu surface variation",
                        )
                    )
                if kept and kept != "om.":
                    chosen_tokens.append(kept)
                confidences.append(0.98)
                continue

            # Substantive variant! Group by canonical key first so orthographic sub-variants unite their genealogical weight
            key_groups: Dict[str, List[Tuple[str, List[str]]]] = {}
            for disp_rdg, sigla in slot.readings.items():
                ckey = "om." if disp_rdg == "om." else " ".join(
                    canonical_compare_key(t, language) for t in disp_rdg.split()
                )
                key_groups.setdefault(ckey, []).append((disp_rdg, sigla))

            # Check if this slot is a known upstream OCR typo or adjacent dittography vs clean reading
            ocr_noise_reason = ""
            if language == "greek" and len(key_groups) == 2:
                ckeys_set = set(key_groups.keys())
                for bad_k, good_k in KNOWN_LEIPZIG_OCR_TYPOS.items():
                    if ckeys_set == {bad_k, good_k}:
                        ocr_noise_reason = f"Upstream digital OCR character error ('{bad_k}' for '{good_k}')"
                # Check elided καθ’ vs κἀθ
                if ckeys_set == {"καθ", "καθʼ"} or any(k.startswith("καθ") for k in ckeys_set) and all(k.startswith("καθ") for k in ckeys_set):
                    ocr_noise_reason = "Apostrophe / elision encoding difference on καθ’"
                # Check adjacent word dittography (e.g. 'ἡμέρα ἡμέρα' vs 'om.' when previous token is already 'ἡμέρα')
                if "om." in ckeys_set and prev_ckey and prev_ckey in ckeys_set:
                    ocr_noise_reason = f"Scribal/OCR adjacent-word dittography (repeated '{prev_ckey}')"

            scored_groups: List[Tuple[float, str, List[str], str]] = []
            for ckey, members in key_groups.items():
                group_sigla = [s for _, sigs in members for s in sigs]
                w_sum = _family_weighted_sum(group_sigla, cv.witness_weights)
                # Internal canon adjustment: slight lectio brevior bonus when an earliest manuscript omits a copula/article added by late printed editions
                if ckey == "om." and any(cv.witness_weights.get(s, 0.0) >= 0.96 for s in group_sigla):
                    w_sum += 0.12
                # Penalize OCR typos, dittography, and breathing defects
                if language == "greek":
                    if ckey in KNOWN_LEIPZIG_OCR_TYPOS:
                        w_sum -= 0.75
                    if prev_ckey and ckey == prev_ckey and "om." in key_groups:
                        w_sum -= 0.85
                    for disp_r, _ in members:
                        pen, _ = _greek_token_defect_penalty(disp_r)
                        if pen > 0:
                            w_sum -= pen
                rep_reading = sorted(
                    members,
                    key=lambda item: (-_family_weighted_sum(item[1], cv.witness_weights), item[0]),
                )[0][0]
                scored_groups.append((w_sum, ckey, group_sigla, rep_reading))

            scored_groups.sort(key=lambda g: (-g[0], g[1]))
            win_weight, win_ckey, win_sigla, win_rep = scored_groups[0]
            conf = min(0.99, max(0.52, win_weight / max(total_weight, win_weight)))

            if ocr_noise_reason:
                # Record as disregarded corruption/noise instead of false substantive variant!
                kept_surface = "" if win_ckey == "om." else self._choose_best_surface_form(
                    slot, win_sigla, cv.witness_weights, is_start, language
                )
                if kept_surface:
                    chosen_tokens.append(kept_surface)
                bad_forms = [g[3] for g in scored_groups[1:]]
                bad_sigs = sorted({s for g in scored_groups[1:] for s in g[2]})
                disregarded_items.append(
                    DisregardedItem(
                        slot_index=idx,
                        kept_form=kept_surface or "om. (single occurrence)",
                        disregarded_forms=bad_forms,
                        witnesses=bad_sigs,
                        reason=ocr_noise_reason,
                    )
                )
                confidences.append(0.99)
                continue

            confidences.append(conf)
            if win_ckey != "om.":
                surface = self._choose_best_surface_form(slot, win_sigla, cv.witness_weights, is_start, language)
                if not surface:
                    surface = normalize_critical_token(win_rep, is_start, language)
                chosen_tokens.append(surface)
                lemma_display = strip_punct(surface) or surface
            else:
                lemma_display = "om."

            variants_out: List[Dict[str, Any]] = []
            for w_sum, ckey, g_sigla, g_rep in scored_groups[1:]:
                variants_out.append(
                    {
                        "reading": g_rep,
                        "witnesses": g_sigla,
                        "weight_sum": round(w_sum, 2),
                    }
                )

            if variants_out:
                var_summary = "; ".join(
                    f"{v['reading']} ({', '.join(v['witnesses'])})" for v in variants_out
                )
                note = (
                    f"Adopted '{lemma_display}' [{', '.join(win_sigla)}] (weight {win_weight:.2f}, confidence {conf:.0%}) "
                    f"over {var_summary} on combined manuscript antiquity and genealogical independence."
                )
                apparatus_items.append(
                    ApparatusItem(
                        slot_index=idx,
                        lemma=lemma_display,
                        lemma_witnesses=win_sigla,
                        variants=variants_out,
                        note=note,
                    )
                )
                rationale_notes.append(note)

        # Include external apparatus references (e.g. SBLGNT apparatus notes) if present
        for ext_note in cv.external_apparatus:
            rationale_notes.append(f"Reference Apparatus Check: {ext_note}")

        critical_line = " ".join(t for t in chosen_tokens if t).strip()
        avg_conf = round(sum(confidences) / len(confidences), 3) if confidences else 0.95

        if not rationale_notes and not disregarded_items:
            rationale = (
                f"Unanimous witness agreement across {', '.join(cv.witness_texts.keys())} "
                f"({len(cv.witness_texts)} admitted witnesses; zero substantive divergence)."
            )
        elif not rationale_notes and disregarded_items:
            rationale = (
                f"Substantively unanimous across {', '.join(cv.witness_texts.keys())}. "
                f"Normalized {len(disregarded_items)} surface orthographic/scribal variation(s) "
                f"({'; '.join( sorted({d.reason for d in disregarded_items}) )})."
            )
        else:
            rationale = " ".join(rationale_notes)
            if disregarded_items:
                rationale += f" Also filtered {len(disregarded_items)} orthographic/surface noise item(s)."

        return VerseAdjudication(
            verse=cv.verse,
            critical_text=critical_line,
            confidence=avg_conf,
            decision_source=self.display_name,
            apparatus=apparatus_items,
            disregarded=disregarded_items,
            rationale=rationale,
        )
