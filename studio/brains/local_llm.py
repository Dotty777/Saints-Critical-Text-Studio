"""100% Offline Local LLM Brain (Ollama / llama.cpp over 127.0.0.1).

Strictly enforces loopback-only URLs (`127.0.0.1` / `localhost` / `::1`) so it never touches the internet.
"""

from __future__ import annotations
import json
import urllib.parse
import urllib.request
from typing import Any, Dict, List

from .base import BrainConfig, CriticalBrainProvider, GatekeeperVerdict, VerseAdjudication
from .offline_philological import OfflinePhilologicalBrain


def _assert_loopback(url: str) -> None:
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if host not in ("127.0.0.1", "localhost", "::1"):
        raise PermissionError(
            f"LocalOfflineLLMBrain refuses non-loopback host '{host}'. Use 127.0.0.1 or localhost."
        )


class LocalOllamaBrain(CriticalBrainProvider):
    provider_id = "local_ollama"
    display_name = "Local Offline LLM (Ollama / llama.cpp · 127.0.0.1)"
    requires_internet = False

    def __init__(self, config: BrainConfig) -> None:
        self.config = config
        self.fallback = OfflinePhilologicalBrain()

    def _call_local_json(self, system_prompt: str, user_prompt: str) -> Dict[str, Any]:
        _assert_loopback(self.config.local_endpoint)
        payload = {
            "model": self.config.local_model,
            "stream": False,
            "format": "json",
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        req = urllib.request.Request(
            self.config.local_endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=45) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        content = body.get("message", {}).get("content") or body.get("choices", [{}])[0].get("message", {}).get("content", "{}")
        return json.loads(content)

    def evaluate_witness(
        self,
        language: str,
        title: str,
        declared_license: str,
        sample_text: str,
        file_meta: Dict[str, Any],
        existing_samples: Dict[str, str],
    ) -> GatekeeperVerdict:
        # Run deterministic license/script/duplicate baseline first
        base_verdict = self.fallback.evaluate_witness(
            language, title, declared_license, sample_text, file_meta, existing_samples
        )
        try:
            res = self._call_local_json(
                "You are a biblical textual criticism gatekeeper. Return JSON with keys: decision (ADMITTED|QUARANTINED_NC|DISREGARDED_DUPLICATE|DISREGARDED_CORRUPT), tier_assigned (0-5), recommended_weight (0.0-1.0), summary, reason.",
                f"Language: {language}\nTitle: {title}\nLicense: {declared_license}\nBaseline Audit: {base_verdict.summary}\nSample:\n{sample_text[:2000]}",
            )
            # Never allow LLM to override a hard NC/copyright quarantine to ADMITTED
            if base_verdict.decision == "QUARANTINED_NC":
                base_verdict.reasons.append(f"Local LLM ({self.config.local_model}) note: {res.get('reason', '')}")
                base_verdict.model_used = f"Offline Guard + {self.config.local_model}"
                return base_verdict
            decision = str(res.get("decision", base_verdict.decision))
            if decision in ("ADMITTED", "QUARANTINED_NC", "DISREGARDED_DUPLICATE", "DISREGARDED_CORRUPT"):
                base_verdict.decision = decision
            base_verdict.summary = str(res.get("summary") or base_verdict.summary)
            if res.get("reason"):
                base_verdict.reasons.append(str(res["reason"]))
            base_verdict.model_used = f"Local LLM ({self.config.local_model})"
        except Exception as exc:
            base_verdict.reasons.append(
                f"Local LLM endpoint ({self.config.local_endpoint}) unreachable ({exc}); used air-gapped Offline Philological Brain."
            )
        return base_verdict

    def adjudicate_chapter(
        self,
        language: str,
        book_title: str,
        chapter: int,
        collated_verses: List[Any],
    ) -> List[VerseAdjudication]:
        results = self.fallback.adjudicate_chapter(language, book_title, chapter, collated_verses)
        # Enrich contested verses via local LLM if running
        for adj, cv in zip(results, collated_verses):
            if not adj.apparatus:
                continue
            try:
                res = self._call_local_json(
                    "You are a senior textual critic of Greek, Hebrew, and Latin scripture. Given witness readings, return JSON: {\"critical_text\": \"...\", \"rationale\": \"...\", \"confidence\": 0.92}.",
                    f"{book_title} {chapter}:{cv.verse} ({language})\nWitnesses: {json.dumps(cv.witness_texts, ensure_ascii=False)}\nBaseline critical text: {adj.critical_text}",
                )
                if res.get("critical_text"):
                    adj.critical_text = str(res["critical_text"]).strip()
                if res.get("rationale"):
                    adj.rationale = str(res["rationale"]).strip()
                if isinstance(res.get("confidence"), (int, float)):
                    adj.confidence = float(res["confidence"])
                adj.decision_source = f"Local LLM ({self.config.local_model})"
            except Exception:
                break
        return results
