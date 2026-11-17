"""High-Level Critical Text Studio Engine (Shared by Native Desktop GUI & Headless CLI)."""

from __future__ import annotations
from dataclasses import asdict
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .brains import BrainConfig, create_brain
from .brains.base import GatekeeperVerdict
from .catalog import BOOKS_BY_SLUG, STUDIO_ROOT, BookSpec, get_books_for_language
from .collator import align_witnesses_for_verse
from .db import get_conn, init_db, utc_now
from .exporter import ensure_repository_scaffold, export_chapter_files, sync_chapter_to_gdrive
from .parsers import (
    extract_text_preview,
    load_chapter_from_witness,
    load_sblgnt_apparatus,
)

SETTINGS_PATH = STUDIO_ROOT / "data" / "settings.json"
SECRETS_PATH = STUDIO_ROOT / "data" / ".local_secrets.json"
USER_WITNESS_DIR = STUDIO_ROOT / "data" / "user_witnesses"


class CriticalTextEngine:
    def __init__(self) -> None:
        init_db()
        ensure_repository_scaffold()
        self.config = self.load_settings()

    def load_settings(self) -> BrainConfig:
        cfg = BrainConfig()
        if SETTINGS_PATH.exists():
            try:
                raw = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
                cfg.provider_id = raw.get("provider_id", cfg.provider_id)
                cfg.offline_locked = bool(raw.get("offline_locked", True))
                cfg.local_endpoint = raw.get("local_endpoint", cfg.local_endpoint)
                cfg.local_model = raw.get("local_model", cfg.local_model)
                cfg.gemini_model = raw.get("gemini_model", cfg.gemini_model)
                cfg.gemini_thinking_level = raw.get("gemini_thinking_level", cfg.gemini_thinking_level)
                cfg.use_decision_model = bool(raw.get("use_decision_model", True))
            except Exception:
                pass
        if SECRETS_PATH.exists():
            try:
                sec = json.loads(SECRETS_PATH.read_text(encoding="utf-8"))
                cfg.gemini_api_key = sec.get("gemini_api_key", "")
            except Exception:
                pass
        return cfg

    def save_settings(self, cfg: BrainConfig) -> None:
        self.config = cfg
        SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
        public_data = {
            "provider_id": cfg.provider_id,
            "offline_locked": cfg.offline_locked,
            "local_endpoint": cfg.local_endpoint,
            "local_model": cfg.local_model,
            "gemini_model": cfg.gemini_model,
            "gemini_thinking_level": cfg.gemini_thinking_level,
            "use_decision_model": cfg.use_decision_model,
        }
        SETTINGS_PATH.write_text(json.dumps(public_data, indent=2), encoding="utf-8")
        if cfg.gemini_api_key is not None:
            SECRETS_PATH.write_text(
                json.dumps({"gemini_api_key": cfg.gemini_api_key}, indent=2),
                encoding="utf-8",
            )

    def list_witnesses(self, language: Optional[str] = None) -> List[Dict[str, Any]]:
        with get_conn() as conn:
            if language:
                rows = conn.execute(
                    "SELECT * FROM witnesses WHERE language = ? ORDER BY status = 'ADMITTED' DESC, tier ASC, weight DESC",
                    (language.lower(),),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM witnesses ORDER BY language, status = 'ADMITTED' DESC, tier ASC, weight DESC"
                ).fetchall()
        return [dict(r) for r in rows]

    def list_gatekeeper_log(self, limit: int = 100) -> List[Dict[str, Any]]:
        with get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM gatekeeper_log ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def update_witness_status(
        self,
        witness_id: str,
        new_status: str,
        new_weight: Optional[float] = None,
        new_tier: Optional[int] = None,
        reason_note: str = "Manual user override in Desktop Studio",
    ) -> None:
        now = utc_now()
        with get_conn() as conn:
            row = conn.execute("SELECT * FROM witnesses WHERE id = ?", (witness_id,)).fetchone()
            if not row:
                raise KeyError(f"Witness {witness_id} not found.")
            w = new_weight if new_weight is not None else (0.85 if new_status == "ADMITTED" and float(row["weight"]) == 0.0 else float(row["weight"]))
            if new_status != "ADMITTED":
                w = 0.0
            t = new_tier if new_tier is not None else int(row["tier"])
            conn.execute(
                """
                UPDATE witnesses
                SET status = ?, weight = ?, tier = ?, gatekeeper_summary = ?, human_override = 1, updated_at = ?
                WHERE id = ?
                """,
                (new_status, w, t, f"[Human Override → {new_status}] {reason_note}", now, witness_id),
            )
            conn.execute(
                """
                INSERT INTO gatekeeper_log (
                    created_at, language, witness_title, file_path, decision,
                    tier_assigned, confidence, model_used, summary, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    row["language"],
                    f"{row['siglum']} — {row['title']}",
                    row["file_path"],
                    new_status,
                    t,
                    1.0,
                    "Human Scholarly Override",
                    reason_note,
                    json.dumps({"manual_override": True}),
                ),
            )

    def _collect_existing_samples(self, language: str) -> Dict[str, str]:
        books = get_books_for_language(language)
        if not books:
            return {}
        first_book = books[0]
        samples: Dict[str, str] = {}
        for w in self.list_witnesses(language):
            if w["status"] != "ADMITTED":
                continue
            ch_map = load_chapter_from_witness(w, first_book, 1)
            if ch_map:
                samples[str(w["siglum"])] = " ".join(ch_map[k] for k in sorted(ch_map)[:10])
        return samples

    def ingest_new_witness(
        self,
        language: str,
        siglum: str,
        title: str,
        testament_scope: str = "OT/NT",
        declared_license: str = "",
        source_file: Optional[Path] = None,
        pasted_text: str = "",
    ) -> Tuple[str, GatekeeperVerdict]:
        """Evaluate a new witness file or pasted text via the AI Gatekeeper Brain and register it."""
        lang = language.lower()
        dest_dir = USER_WITNESS_DIR / lang
        dest_dir.mkdir(parents=True, exist_ok=True)

        slug_hash = hashlib.sha256(f"{siglum}-{title}-{utc_now()}".encode("utf-8")).hexdigest()[:8]
        wid = f"usr-{lang}-{slug_hash}"

        if source_file and source_file.exists():
            dest_path = dest_dir / f"{wid}_{source_file.name}"
            shutil.copy2(str(source_file), str(dest_path))
        else:
            dest_path = dest_dir / f"{wid}.txt"
            dest_path.write_text(pasted_text, encoding="utf-8")

        sample_text, file_meta = extract_text_preview(dest_path)
        existing_samples = self._collect_existing_samples(lang)

        brain = create_brain(self.config)
        verdict = brain.evaluate_witness(
            language=lang,
            title=title,
            declared_license=declared_license,
            sample_text=sample_text,
            file_meta=file_meta,
            existing_samples=existing_samples,
        )

        now = utc_now()
        details_json = json.dumps(
            {"scores": verdict.scores, "reasons": verdict.reasons, "file_meta": file_meta},
            ensure_ascii=False,
        )
        with get_conn() as conn:
            conn.execute(
                """
                INSERT INTO witnesses (
                    id, language, testament_scope, siglum, title, tier, status, license,
                    date_range, text_type, weight, parser_kind, file_path,
                    gatekeeper_summary, gatekeeper_json, human_override, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'custom_auto', ?, ?, ?, 0, ?, ?)
                """,
                (
                    wid,
                    lang,
                    testament_scope,
                    siglum.strip() or wid,
                    title.strip() or dest_path.name,
                    verdict.tier_assigned,
                    verdict.decision,
                    verdict.detected_license,
                    "User Added Witness",
                    verdict.detected_text_type,
                    verdict.recommended_weight if verdict.decision == "ADMITTED" else 0.0,
                    str(dest_path),
                    verdict.summary,
                    details_json,
                    now,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO gatekeeper_log (
                    created_at, language, witness_title, file_path, decision,
                    tier_assigned, confidence, model_used, summary, details_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    now,
                    lang,
                    f"{siglum} — {title}",
                    str(dest_path),
                    verdict.decision,
                    verdict.tier_assigned,
                    verdict.confidence,
                    verdict.model_used,
                    verdict.summary,
                    details_json,
                ),
            )
        return wid, verdict

    def collate_and_adjudicate(
        self,
        language: str,
        book_slug: str,
        chapter: int,
        preserve_human_locks: bool = True,
    ) -> Dict[str, Any]:
        """Collate all ADMITTED witnesses for (language, book, chapter), run AI Brain, persist, and export."""
        lang = language.lower()
        book = BOOKS_BY_SLUG[book_slug]
        all_witnesses = self.list_witnesses(lang)

        # Filter witnesses matching testament scope
        scope_witnesses = [
            w for w in all_witnesses
            if book.testament in str(w["testament_scope"]) or str(w["testament_scope"]) == "OT/NT"
        ]
        admitted = [w for w in scope_witnesses if w["status"] == "ADMITTED"]
        quarantined = [w for w in scope_witnesses if w["status"] != "ADMITTED"]

        # Load verses per witness
        per_witness_verses: Dict[str, Dict[int, str]] = {}
        weights_by_sig: Dict[str, float] = {}
        active_admitted_meta: List[Dict[str, Any]] = []

        for w in admitted:
            v_map = load_chapter_from_witness(w, book, chapter)
            if v_map:
                sig = str(w["siglum"])
                per_witness_verses[sig] = v_map
                weights_by_sig[sig] = float(w["weight"])
                active_admitted_meta.append(w)

        all_verse_nums = sorted({v for vmap in per_witness_verses.values() for v in vmap.keys()})
        ext_app = load_sblgnt_apparatus(book.sbl_code, chapter) if lang == "greek" and book.testament == "NT" else {}

        collated_list = []
        for v_num in all_verse_nums:
            w_texts = {sig: vmap[v_num] for sig, vmap in per_witness_verses.items() if v_num in vmap}
            w_weights = {sig: weights_by_sig[sig] for sig in w_texts.keys()}
            collated_list.append(
                align_witnesses_for_verse(
                    verse_num=v_num,
                    witness_texts=w_texts,
                    witness_weights=w_weights,
                    language=lang,
                    external_apparatus=ext_app.get(v_num, []),
                )
            )

        brain = create_brain(self.config)
        adjudications = brain.adjudicate_chapter(lang, book.title, chapter, collated_list)

        # Persist to SQLite (preserving human-locked verses if requested)
        now = utc_now()
        with get_conn() as conn:
            existing_ch = conn.execute(
                "SELECT id, drive_doc_id, drive_url FROM chapters WHERE language = ? AND book_slug = ? AND chapter = ?",
                (lang, book.slug, chapter),
            ).fetchone()

            locked_by_verse: Dict[int, sqlite3.Row] = {}
            if existing_ch and preserve_human_locks:
                locked_rows = conn.execute(
                    "SELECT * FROM verses WHERE chapter_id = ? AND human_locked = 1",
                    (existing_ch["id"],),
                ).fetchall()
                locked_by_verse = {int(r["verse"]): r for r in locked_rows}

            variant_count = sum(1 for a in adjudications if a.apparatus)
            model_used = adjudications[0].decision_source if adjudications else brain.display_name

            if existing_ch:
                chapter_id = int(existing_ch["id"])
                conn.execute(
                    """
                    UPDATE chapters
                    SET status = 'ADJUDICATED', ai_mode = ?, model_used = ?, verse_count = ?,
                        variant_verse_count = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (self.config.provider_id, model_used, len(adjudications), variant_count, now, chapter_id),
                )
            else:
                cur = conn.execute(
                    """
                    INSERT INTO chapters (
                        language, division, book_slug, book_title, chapter, status,
                        ai_mode, model_used, verse_count, variant_verse_count, updated_at
                    ) VALUES (?, ?, ?, ?, ?, 'ADJUDICATED', ?, ?, ?, ?, ?)
                    """,
                    (lang, book.division, book.slug, book.title, chapter, self.config.provider_id, model_used, len(adjudications), variant_count, now),
                )
                chapter_id = int(cur.lastrowid)

            verse_export_rows: List[Dict[str, Any]] = []
            for cv, adj in zip(collated_list, adjudications):
                if adj.verse in locked_by_verse:
                    lr = locked_by_verse[adj.verse]
                    v_dict = {
                        "verse": adj.verse,
                        "critical_text": lr["critical_text"],
                        "confidence": float(lr["confidence"]),
                        "decision_source": lr["decision_source"],
                        "witness_readings": cv.witness_texts,
                        "apparatus": [asdict(x) for x in adj.apparatus],
                        "disregarded": [asdict(x) for x in adj.disregarded],
                        "rationale": lr["rationale"],
                        "human_locked": True,
                    }
                    conn.execute(
                        "UPDATE verses SET witness_readings_json = ?, apparatus_json = ?, disregarded_json = ?, updated_at = ? WHERE id = ?",
                        (
                            json.dumps(cv.witness_texts, ensure_ascii=False),
                            json.dumps(v_dict["apparatus"], ensure_ascii=False),
                            json.dumps(v_dict["disregarded"], ensure_ascii=False),
                            now,
                            lr["id"],
                        ),
                    )
                else:
                    v_dict = {
                        "verse": adj.verse,
                        "critical_text": adj.critical_text,
                        "confidence": adj.confidence,
                        "decision_source": adj.decision_source,
                        "witness_readings": cv.witness_texts,
                        "apparatus": [asdict(x) for x in adj.apparatus],
                        "disregarded": [asdict(x) for x in adj.disregarded],
                        "rationale": adj.rationale,
                        "human_locked": False,
                    }
                    conn.execute(
                        """
                        INSERT INTO verses (
                            chapter_id, verse, critical_text, confidence, decision_source,
                            witness_readings_json, apparatus_json, disregarded_json,
                            rationale, human_locked, updated_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                        ON CONFLICT(chapter_id, verse) DO UPDATE SET
                            critical_text = excluded.critical_text,
                            confidence = excluded.confidence,
                            decision_source = excluded.decision_source,
                            witness_readings_json = excluded.witness_readings_json,
                            apparatus_json = excluded.apparatus_json,
                            disregarded_json = excluded.disregarded_json,
                            rationale = excluded.rationale,
                            human_locked = 0,
                            updated_at = excluded.updated_at
                        """,
                        (
                            chapter_id,
                            adj.verse,
                            adj.critical_text,
                            adj.confidence,
                            adj.decision_source,
                            json.dumps(cv.witness_texts, ensure_ascii=False),
                            json.dumps(v_dict["apparatus"], ensure_ascii=False),
                            json.dumps(v_dict["disregarded"], ensure_ascii=False),
                            adj.rationale,
                            now,
                        ),
                    )
                verse_export_rows.append(v_dict)

            md_path, json_path, tsv_path = export_chapter_files(
                language=lang,
                book=book,
                chapter=chapter,
                admitted_witnesses=active_admitted_meta,
                quarantined_witnesses=quarantined,
                verse_rows=verse_export_rows,
                model_used=model_used,
            )
            conn.execute(
                "UPDATE chapters SET local_md_path = ?, local_json_path = ?, local_tsv_path = ? WHERE id = ?",
                (str(md_path), str(json_path), str(tsv_path), chapter_id),
            )

        return self.get_saved_chapter(lang, book.slug, chapter)  # type: ignore[return-value]

    def get_saved_chapter(self, language: str, book_slug: str, chapter: int) -> Optional[Dict[str, Any]]:
        with get_conn() as conn:
            ch = conn.execute(
                "SELECT * FROM chapters WHERE language = ? AND book_slug = ? AND chapter = ?",
                (language.lower(), book_slug, chapter),
            ).fetchone()
            if not ch:
                return None
            v_rows = conn.execute(
                "SELECT * FROM verses WHERE chapter_id = ? ORDER BY verse ASC",
                (ch["id"],),
            ).fetchall()

        verses_out = []
        for r in v_rows:
            verses_out.append(
                {
                    "id": r["id"],
                    "verse": r["verse"],
                    "critical_text": r["critical_text"],
                    "confidence": r["confidence"],
                    "decision_source": r["decision_source"],
                    "witness_readings": json.loads(r["witness_readings_json"]),
                    "apparatus": json.loads(r["apparatus_json"]),
                    "disregarded": json.loads(r["disregarded_json"]),
                    "rationale": r["rationale"],
                    "human_locked": bool(r["human_locked"]),
                }
            )
        out = dict(ch)
        out["verses"] = verses_out
        return out

    def override_verse(
        self,
        language: str,
        book_slug: str,
        chapter: int,
        verse: int,
        new_critical_text: str,
        rationale_note: str,
        lock: bool = True,
    ) -> Dict[str, Any]:
        lang = language.lower()
        book = BOOKS_BY_SLUG[book_slug]
        now = utc_now()
        with get_conn() as conn:
            ch = conn.execute(
                "SELECT * FROM chapters WHERE language = ? AND book_slug = ? AND chapter = ?",
                (lang, book_slug, chapter),
            ).fetchone()
            if not ch:
                raise KeyError("Chapter must be collated first.")
            conn.execute(
                """
                UPDATE verses
                SET critical_text = ?, confidence = ?, decision_source = ?, rationale = ?, human_locked = ?, updated_at = ?
                WHERE chapter_id = ? AND verse = ?
                """,
                (
                    new_critical_text.strip(),
                    1.0 if lock else 0.95,
                    "Human Scholarly Override" if lock else "Unlocked",
                    rationale_note.strip(),
                    1 if lock else 0,
                    now,
                    ch["id"],
                    verse,
                ),
            )

        # Re-export local MD/JSON/TSV immediately so disk files stay 100% in sync!
        saved = self.get_saved_chapter(lang, book_slug, chapter)
        assert saved is not None
        all_w = self.list_witnesses(lang)
        scope_w = [w for w in all_w if book.testament in str(w["testament_scope"]) or str(w["testament_scope"]) == "OT/NT"]
        export_chapter_files(
            language=lang,
            book=book,
            chapter=chapter,
            admitted_witnesses=[w for w in scope_w if w["status"] == "ADMITTED"],
            quarantined_witnesses=[w for w in scope_w if w["status"] != "ADMITTED"],
            verse_rows=saved["verses"],
            model_used=saved["model_used"],
        )
        return saved

    def sync_saved_chapter_to_drive(self, language: str, book_slug: str, chapter: int) -> Tuple[str, str]:
        saved = self.get_saved_chapter(language, book_slug, chapter)
        if not saved or not saved.get("local_md_path"):
            raise RuntimeError("Collate and save the chapter locally before syncing to Google Drive.")
        book = BOOKS_BY_SLUG[book_slug]
        doc_id, url = sync_chapter_to_gdrive(
            language=language.lower(),
            book=book,
            chapter=chapter,
            md_path=Path(saved["local_md_path"]),
            offline_locked=self.config.offline_locked,
        )
        with get_conn() as conn:
            conn.execute(
                "UPDATE chapters SET drive_doc_id = ?, drive_url = ?, updated_at = ? WHERE id = ?",
                (doc_id, url, utc_now(), saved["id"]),
            )
        return doc_id, url
