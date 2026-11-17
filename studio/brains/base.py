"""Base Protocol & Data Models for Pluggable Critical Text AI Brains.

Open-Source Extension Point:
Any developer or AI agent can implement `CriticalBrainProvider` (see `offline_philological.py`,
`local_llm.py`, and `gemini_cloud.py`) and register it in `studio/brains/__init__.py`.
"""

from __future__ import annotations
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List


@dataclass
class BrainConfig:
    provider_id: str = "offline_philological"  # "offline_philological" | "local_ollama" | "cloud_gemini"
    offline_locked: bool = True                # Hard air-gap switch: blocks all non-localhost network I/O
    # Local offline LLM settings (127.0.0.1 only)
    local_endpoint: str = "http://127.0.0.1:11434/api/chat"
    local_model: str = "gemma4:latest"
    # Optional Cloud Gemini settings (used ONLY when offline_locked=False)
    gemini_api_key: str = ""
    gemini_model: str = "gemini-4-carbon"      # gemini-4-carbon | gemini-4-argon | gemini-4-hydrogen | gemini-3.5-flash-lite
    gemini_thinking_level: str = "high"        # low | medium | high
    use_decision_model: bool = True            # Calls gemini-decision-1 (v1beta) for calibrated gatekeeping


@dataclass
class GatekeeperVerdict:
    decision: str               # "ADMITTED" | "QUARANTINED_NC" | "DISREGARDED_DUPLICATE" | "DISREGARDED_CORRUPT"
    tier_assigned: int          # 1..4 for admitted, 5 for quarantined, 0 for disregarded
    recommended_weight: float   # 0.0 .. 1.0
    detected_license: str
    detected_text_type: str
    confidence: float
    scores: Dict[str, float]    # license_safe, independence, quality
    summary: str
    reasons: List[str] = field(default_factory=list)
    model_used: str = "Offline Philological Engine v1"


@dataclass
class ApparatusItem:
    slot_index: int
    lemma: str
    lemma_witnesses: List[str]
    variants: List[Dict[str, Any]]  # [{"reading": str, "witnesses": [str], "weight_sum": float}]
    note: str


@dataclass
class DisregardedItem:
    slot_index: int
    kept_form: str
    disregarded_forms: List[str]
    witnesses: List[str]
    reason: str


@dataclass
class VerseAdjudication:
    verse: int
    critical_text: str
    confidence: float
    decision_source: str
    apparatus: List[ApparatusItem] = field(default_factory=list)
    disregarded: List[DisregardedItem] = field(default_factory=list)
    rationale: str = ""


class CriticalBrainProvider(ABC):
    """Abstract interface for Witness Gatekeeping & Eclectic Variant Adjudication."""

    provider_id: str = "base"
    display_name: str = "Base Brain"
    requires_internet: bool = False

    @abstractmethod
    def evaluate_witness(
        self,
        language: str,
        title: str,
        declared_license: str,
        sample_text: str,
        file_meta: Dict[str, Any],
        existing_samples: Dict[str, str],
    ) -> GatekeeperVerdict:
        """Determine whether a newly supplied witness should be ADMITTED, QUARANTINED, or DISREGARDED."""

    @abstractmethod
    def adjudicate_chapter(
        self,
        language: str,
        book_title: str,
        chapter: int,
        collated_verses: List[Any],
    ) -> List[VerseAdjudication]:
        """Determine the Critical Text, Critical Apparatus, and Disregarded Noise for each verse."""
