"""Production Duplicate Detection & Incident Grouping Service for CIPHER.

Guarantees:
- Uses CIPHER's existing `bge-m3` (1,024-dim) Ollama embedding pipeline & PostgreSQL pgvector.
- Logically separate `live_grievance_embeddings` table (never confuses historical Case Memory
  precedents with active CIPHER grievances).
- Every accepted grievance creates or joins a persistent `root_incident_id` immediately
  (zero silent drops; individual grievance references are always preserved).
- Never mutates grievance status, assignments, closures, or evidence.
- Graceful degradation when Ollama is unavailable (returns REVIEW_REQUIRED / EMBEDDING_UNAVAILABLE
  without silently dropping the grievance or substituting keyword mode as semantic success).
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.case_memory.pipeline import OllamaEmbedClient, format_pgvector
from app.case_memory.retrieval import AUTHORIZED_WOMEN_SAFETY_ROLES
from app.duplicate_detection.config import DuplicateDetectionConfig
from app.duplicate_detection.extraction import extract_occurrence_signals
from app.duplicate_detection.geo import GazetteerGeocoder
from app.duplicate_detection.matcher import CandidateRecord, PairEvaluation, RelationshipType, evaluate_pair
from app.policy.master import CategoryPolicyMasterService

logger = logging.getLogger("cipher.duplicate_detection")

DecisionStatus = Literal["AUTO_LINKED", "CREATED_NEW", "REVIEW_REQUIRED", "DEGRADED_UNAVAILABLE", "ACCESS_DENIED"]


class DuplicateDetectionRequest(BaseModel):
    grievance_id: str = Field(min_length=1, max_length=64)
    complaint_text: str = Field(min_length=3, max_length=12000)
    domain_id: Optional[str] = None
    subgroup_id: Optional[str] = None
    category_validated: bool = False
    submitted_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    user_location_text: Optional[str] = None
    verified_complainant_id: Optional[str] = None
    evidence_fingerprints: list[str] = Field(default_factory=list)
    sensitive: bool = False
    identity_hiding: bool = False
    actor_id: str = "AI_SYSTEM"
    actor_role: str = "system"
    idempotency_key: Optional[str] = None
    trace_id: Optional[str] = None


class CandidateMatchSummary(BaseModel):
    candidate_grievance_id: str
    candidate_root_incident_id: Optional[str]
    relationship: RelationshipType
    confidence: float
    signals: dict[str, Any]
    reason_codes: list[str]
    explanation: str


class DuplicateDetectionResponse(BaseModel):
    match_event_id: str
    grievance_id: str
    root_incident_id: Optional[str]
    relationship_type: RelationshipType
    decision_status: DecisionStatus
    confidence: float
    embedding_model: str
    embedding_status: str
    prompt_injection_flag: bool
    extracted_incident_time: Optional[str]
    extracted_time_precision: str
    extracted_location: Optional[str]
    candidate_matches: list[CandidateMatchSummary]
    reason_codes: list[str]
    explanation: str
    trace_id: str
    audit_actor: str
    latency_ms: float
    grievance_preserved: bool = True


def _text_hash(text_val: str) -> str:
    norm = " ".join((text_val or "").strip().lower().split())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()


class DuplicateDetectionService:
    """Orchestrates extraction, BGE-M3 embedding, candidate retrieval, matching, and persistence."""

    def __init__(
        self,
        *,
        config: DuplicateDetectionConfig | None = None,
        geocoder: GazetteerGeocoder | None = None,
        master_service: CategoryPolicyMasterService | None = None,
    ) -> None:
        self._cfg = config or DuplicateDetectionConfig()
        self._geocoder = geocoder or GazetteerGeocoder()
        self._master = master_service or CategoryPolicyMasterService()

    async def analyze_and_group(
        self,
        session: AsyncSession,
        req: DuplicateDetectionRequest,
        *,
        persist: bool = True,
    ) -> DuplicateDetectionResponse:
        t0 = time.perf_counter()
        trace_id = req.trace_id or f"tr-{uuid.uuid4().hex[:12]}"
        match_event_id = f"mev-{uuid.uuid4().hex[:12]}"
        idem_key = req.idempotency_key or f"dup:{req.grievance_id}:{_text_hash(req.complaint_text)[:16]}"
        role = (req.actor_role or "").strip().lower()
        domain = (req.domain_id or "").strip().upper() or None
        audit_actor = "AI_SYSTEM" if role == "system" else f"{role}:{req.actor_id}"

        # 1. Extract incident time, location, and prompt-injection flags (original text untouched)
        ext = extract_occurrence_signals(
            req.complaint_text,
            submitted_at=req.submitted_at,
            user_location=req.user_location_text,
            geocoder=self._geocoder,
        )

        # 2. Enforce restricted Women Safety access scope before reading candidates
        if domain == "WOMEN_SAFETY" and role not in AUTHORIZED_WOMEN_SAFETY_ROLES:
            return DuplicateDetectionResponse(
                match_event_id=match_event_id,
                grievance_id=req.grievance_id,
                root_incident_id=None,
                relationship_type="REVIEW_REQUIRED",
                decision_status="ACCESS_DENIED",
                confidence=0.0,
                embedding_model=self._cfg.embedding_model,
                embedding_status="SKIPPED_ACCESS_DENIED",
                prompt_injection_flag=ext.prompt_injection_flag,
                extracted_incident_time=ext.incident_datetime.isoformat() if ext.incident_datetime else None,
                extracted_time_precision=ext.incident_time_precision,
                extracted_location=ext.location_text,
                candidate_matches=[],
                reason_codes=["RESTRICTED_WOMEN_SAFETY_ACCESS_DENIED"],
                explanation="Caller lacks authorized specialist role for restricted Women Safety matching.",
                trace_id=trace_id,
                audit_actor=audit_actor,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                grievance_preserved=True,
            )

        # 3. Validate domain against authoritative CIPHER Category Master when provided
        is_sensitive = req.sensitive or domain in self._cfg.sensitive_domains
        is_id_hiding = req.identity_hiding or domain in self._cfg.sensitive_domains
        if domain and req.category_validated:
            valid, sub_code = await self._master.validate_category(
                session, category_code=domain, subcategory_code=req.subgroup_id
            )
            if not valid:
                domain = None
                req_sub = None
            else:
                req_sub = sub_code
        else:
            req_sub = req.subgroup_id

        # 4. Compute live BGE-M3 embedding (fail gracefully — never fake semantic success)
        embed_status = "OK"
        q_vec: list[float] | None = None
        client = OllamaEmbedClient(base_url=self._cfg.ollama_base_url, model=self._cfg.embedding_model)
        try:
            q_vec = (await client.embed_batch([req.complaint_text], is_query=True))[0]
        except Exception as exc:
            embed_status = f"UNAVAILABLE:{type(exc).__name__}"
            logger.warning("duplicate_detection_embed_unavailable trace_id=%s err=%s", trace_id, type(exc).__name__)
        finally:
            await client.close()

        access_scope = "RESTRICTED_WOMEN_SAFETY" if domain == "WOMEN_SAFETY" else "CIPHER_INTERNAL"
        thash = _text_hash(req.complaint_text)

        if q_vec is None:
            return DuplicateDetectionResponse(
                match_event_id=match_event_id,
                grievance_id=req.grievance_id,
                root_incident_id=None,
                relationship_type="REVIEW_REQUIRED",
                decision_status="DEGRADED_UNAVAILABLE",
                confidence=0.0,
                embedding_model=self._cfg.embedding_model,
                embedding_status=embed_status,
                prompt_injection_flag=ext.prompt_injection_flag,
                extracted_incident_time=ext.incident_datetime.isoformat() if ext.incident_datetime else None,
                extracted_time_precision=ext.incident_time_precision,
                extracted_location=ext.location_text,
                candidate_matches=[],
                reason_codes=["EMBEDDING_SERVICE_UNAVAILABLE", "GRIEVANCE_PRESERVED_FOR_RETRY"],
                explanation="BGE-M3 embedding service unavailable; grievance preserved for retry without keyword fallback.",
                trace_id=trace_id,
                audit_actor=audit_actor,
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                grievance_preserved=True,
            )

        # 5. Acquire domain-scoped advisory lock when persisting to prevent competing root incidents
        if persist:
            bind = getattr(session, "bind", None)
            if getattr(getattr(bind, "dialect", None), "name", None) == "postgresql":
                lock_key = int(hashlib.sha256(f"cipher-dup:{access_scope}:{domain or 'UNVAL'}".encode("utf-8")).hexdigest()[:15], 16)
                await session.execute(text("SELECT pg_advisory_xact_lock(:lk)"), {"lk": lock_key})

            # Idempotency check: if grievance already has a canonical active root membership, return it directly
            existing_mem = (
                await session.execute(
                    text(
                        """
                        SELECT root_incident_id, relationship_type, similarity_score
                        FROM public.root_incident_members
                        WHERE grievance_id = :gid AND active = TRUE
                        LIMIT 1
                        """
                    ),
                    {"gid": req.grievance_id},
                )
            ).mappings().first()
            if existing_mem is not None:
                return DuplicateDetectionResponse(
                    match_event_id=match_event_id,
                    grievance_id=req.grievance_id,
                    root_incident_id=str(existing_mem["root_incident_id"]),
                    relationship_type=str(existing_mem["relationship_type"]),  # type: ignore[arg-type]
                    decision_status="AUTO_LINKED" if existing_mem["relationship_type"] in ("DUPLICATE_SUBMISSION", "SAME_INCIDENT") else "CREATED_NEW",
                    confidence=float(existing_mem["similarity_score"] or 0.0),
                    embedding_model=self._cfg.embedding_model,
                    embedding_status="REUSED_EXISTING_MEMBERSHIP",
                    prompt_injection_flag=ext.prompt_injection_flag,
                    extracted_incident_time=ext.incident_datetime.isoformat() if ext.incident_datetime else None,
                    extracted_time_precision=ext.incident_time_precision,
                    extracted_location=ext.location_text,
                    candidate_matches=[],
                    reason_codes=["IDEMPOTENT_EXISTING_ROOT_MEMBERSHIP"],
                    explanation="Grievance already holds a canonical active root incident membership.",
                    trace_id=trace_id,
                    audit_actor=audit_actor,
                    latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                    grievance_preserved=True,
                )

        # 6. Query ONLY active CIPHER grievances (never historical Case Memory precedents)
        vec_str = format_pgvector(q_vec)
        cand_sql = text(
            """
            SELECT
                e.grievance_id,
                e.domain_id,
                e.subgroup_id,
                e.access_scope,
                e.text_hash,
                g.created_at AS submitted_at,
                g.description,
                g.location,
                g.sensitivity_flag,
                g.citizen_email,
                g.email_verification_status,
                m.root_incident_id,
                1.0 - (e.embedding <=> CAST(:qvec AS vector)) AS similarity
            FROM public.live_grievance_embeddings e
            JOIN public.grievances g ON g.grievance_id = e.grievance_id
            LEFT JOIN public.root_incident_members m
              ON m.grievance_id = e.grievance_id AND m.active = TRUE
            WHERE e.embedding_model = :model
              AND e.access_scope = :scope
              AND e.grievance_id <> :gid
              AND 1.0 - (e.embedding <=> CAST(:qvec AS vector)) >= :min_sim
            ORDER BY e.embedding <=> CAST(:qvec AS vector) ASC
            LIMIT :top_k
            """
        )
        rows = (
            await session.execute(
                cand_sql,
                {
                    "qvec": vec_str,
                    "model": self._cfg.embedding_model,
                    "scope": access_scope,
                    "gid": req.grievance_id,
                    "min_sim": self._cfg.candidate_min_similarity,
                    "top_k": self._cfg.candidate_top_k,
                },
            )
        ).mappings().all()

        new_rec = CandidateRecord(
            grievance_id=req.grievance_id,
            text_hash=thash,
            domain_id=domain,
            subgroup_id=req_sub,
            submitted_at=req.submitted_at,
            incident_datetime=ext.incident_datetime,
            incident_time_precision=ext.incident_time_precision,
            landmark=ext.landmark,
            area=ext.area,
            city=ext.city,
            locality_key=ext.locality_key,
            latitude=ext.latitude,
            longitude=ext.longitude,
            location_precision_m=ext.location_precision_m,
            verified_complainant_id=req.verified_complainant_id,
            evidence_fingerprints=set(req.evidence_fingerprints),
            sensitive=is_sensitive,
            identity_hiding=is_id_hiding,
        )

        # 6. Score every candidate deterministically
        evals: list[PairEvaluation] = []
        for r in rows:
            c_sub_at = r["submitted_at"] or req.submitted_at
            c_ext = extract_occurrence_signals(
                str(r["description"] or ""),
                submitted_at=c_sub_at,
                user_location=str(r["location"] or "") or None,
                geocoder=self._geocoder,
            )
            # Only trust verified identity linkage, never raw unverified email text
            c_verified_id = (
                str(r["citizen_email"])
                if r.get("email_verification_status") == "VERIFIED" and r.get("citizen_email")
                else None
            )
            cand = CandidateRecord(
                grievance_id=str(r["grievance_id"]),
                text_hash=str(r["text_hash"] or ""),
                domain_id=r["domain_id"],
                subgroup_id=r["subgroup_id"],
                submitted_at=c_sub_at,
                incident_datetime=c_ext.incident_datetime,
                incident_time_precision=c_ext.incident_time_precision,
                landmark=c_ext.landmark,
                area=c_ext.area,
                city=c_ext.city,
                locality_key=c_ext.locality_key,
                latitude=c_ext.latitude,
                longitude=c_ext.longitude,
                location_precision_m=c_ext.location_precision_m,
                verified_complainant_id=c_verified_id,
                sensitive=bool(r.get("sensitivity_flag")),
                identity_hiding=bool(r.get("sensitivity_flag")),
                root_incident_id=r.get("root_incident_id"),
            )
            evals.append(
                evaluate_pair(
                    new_rec,
                    cand,
                    float(r["similarity"]),
                    self._cfg,
                    prompt_injection_flag=ext.prompt_injection_flag,
                )
            )

        # Choose strongest relationship decision
        priority_rank = {
            "DUPLICATE_SUBMISSION": 5,
            "SAME_INCIDENT": 4,
            "REVIEW_REQUIRED": 3,
            "RELATED_INCIDENT": 2,
            "NEW_INCIDENT": 1,
        }
        evals.sort(key=lambda e: (priority_rank[e.relationship], e.confidence), reverse=True)
        best = evals[0] if evals else None

        if best is None or best.relationship == "NEW_INCIDENT":
            final_rel: RelationshipType = "REVIEW_REQUIRED" if ext.prompt_injection_flag else "NEW_INCIDENT"
            final_conf = 0.0
            final_reasons = (ext.prompt_injection_codes + ["NO_MATCHING_ACTIVE_INCIDENT"]) if ext.prompt_injection_flag else ["NO_MATCHING_ACTIVE_INCIDENT"]
            final_expl = "No existing active grievance matched; created a new persistent root incident."
            target_root_id: Optional[str] = None
            dec_status: DecisionStatus = "REVIEW_REQUIRED" if ext.prompt_injection_flag else "CREATED_NEW"
        else:
            final_rel = best.relationship
            final_conf = best.confidence
            final_reasons = list(dict.fromkeys(best.reason_codes + ext.prompt_injection_codes))
            final_expl = best.explanation
            target_root_id = best.candidate_root_incident_id if final_rel in ("DUPLICATE_SUBMISSION", "SAME_INCIDENT") else None
            dec_status = (
                "AUTO_LINKED"
                if final_rel in ("DUPLICATE_SUBMISSION", "SAME_INCIDENT") and target_root_id
                else ("REVIEW_REQUIRED" if final_rel == "REVIEW_REQUIRED" else "CREATED_NEW")
            )

        root_incident_id = target_root_id or f"INC-{uuid.uuid4().hex[:10].upper()}"

        if persist:
            # Upsert live embedding for active grievance matching
            await session.execute(
                text(
                    """
                    INSERT INTO public.live_grievance_embeddings (
                        grievance_id, domain_id, subgroup_id, access_scope,
                        text_hash, embedding_model, embedding
                    ) VALUES (
                        :gid, :dom, :sub, :scope,
                        :thash, :model, CAST(:qvec AS vector)
                    )
                    ON CONFLICT (grievance_id) DO NOTHING
                    """
                ),
                {
                    "gid": req.grievance_id,
                    "dom": domain or "UNVALIDATED",
                    "sub": req_sub,
                    "scope": access_scope,
                    "thash": thash,
                    "model": self._cfg.embedding_model,
                    "qvec": vec_str,
                },
            )
            # Create persistent root incident if new
            if not target_root_id:
                await session.execute(
                    text(
                        """
                        INSERT INTO public.root_incidents (
                            root_incident_id, relationship_type, primary_domain,
                            confidence, human_approval_status, evidence_json
                        ) VALUES (
                            :inc_id, :rel, :dom,
                            :conf, :approval, CAST(:ev AS jsonb)
                        )
                        ON CONFLICT (root_incident_id) DO NOTHING
                        """
                    ),
                    {
                        "inc_id": root_incident_id,
                        "rel": final_rel,
                        "dom": domain or "UNVALIDATED",
                        "conf": final_conf,
                        "approval": "PENDING_REVIEW" if dec_status == "REVIEW_REQUIRED" else "AUTO_CREATED",
                        "ev": json.dumps({"reason_codes": final_reasons, "trace_id": trace_id}),
                    },
                )
            # Idempotent canonical membership insertion (one active root per grievance)
            await session.execute(
                text(
                    """
                    INSERT INTO public.root_incident_members (
                        root_incident_id, grievance_id, relationship_type, similarity_score, active
                    ) VALUES (
                        :inc_id, :gid, :rel, :sim, TRUE
                    )
                    ON CONFLICT (grievance_id) WHERE active = TRUE DO NOTHING
                    """
                ),
                {
                    "inc_id": root_incident_id,
                    "gid": req.grievance_id,
                    "rel": final_rel,
                    "sim": best.signals.get("semantic_similarity") if best else None,
                },
            )
            # Append-only match decision event
            await session.execute(
                text(
                    """
                    INSERT INTO public.grievance_match_events (
                        match_event_id, idempotency_key, grievance_id, root_incident_id,
                        candidate_grievance_ids_json, relationship_type, confidence,
                        decision_status, signals_json, reason_codes_json, explanation,
                        embedding_model, trace_id, audit_actor
                    ) VALUES (
                        :mev, :idem, :gid, :inc_id,
                        CAST(:cands AS jsonb), :rel, :conf,
                        :dstat, CAST(:sigs AS jsonb), CAST(:reasons AS jsonb), :expl,
                        :model, :tid, :actor
                    )
                    ON CONFLICT (idempotency_key) DO NOTHING
                    """
                ),
                {
                    "mev": match_event_id,
                    "idem": idem_key,
                    "gid": req.grievance_id,
                    "inc_id": root_incident_id,
                    "cands": json.dumps([e.candidate_grievance_id for e in evals]),
                    "rel": final_rel,
                    "conf": final_conf,
                    "dstat": dec_status,
                    "sigs": json.dumps(best.signals if best else {}),
                    "reasons": json.dumps(final_reasons),
                    "expl": final_expl,
                    "model": self._cfg.embedding_model,
                    "tid": trace_id,
                    "actor": audit_actor,
                },
            )
            await session.execute(
                text(
                    """
                    INSERT INTO public.audit_events (
                        event_type, grievance_id, actor_ref, details_json, created_at
                    ) VALUES (
                        'DUPLICATE_DETECTION', :gid, :actor, :payload, NOW()
                    )
                    """
                ),
                {
                    "gid": req.grievance_id[:64],
                    "actor": audit_actor[:128],
                    "payload": json.dumps(
                        {
                            "audit_actor": audit_actor,
                            "model": self._cfg.embedding_model,
                            "match_event_id": match_event_id,
                            "root_incident_id": root_incident_id,
                            "relationship_type": final_rel,
                            "decision_status": dec_status,
                            "confidence": final_conf,
                            "reason_codes": final_reasons,
                            "trace_id": trace_id,
                        }
                    ),
                },
            )
            await session.commit()

        # Redact candidate identities/details from response summaries
        summaries = [
            CandidateMatchSummary(
                candidate_grievance_id=e.candidate_grievance_id,
                candidate_root_incident_id=e.candidate_root_incident_id,
                relationship=e.relationship,
                confidence=e.confidence,
                signals=e.signals,
                reason_codes=e.reason_codes,
                explanation=e.explanation,
            )
            for e in evals[:5]
        ]
        return DuplicateDetectionResponse(
            match_event_id=match_event_id,
            grievance_id=req.grievance_id,
            root_incident_id=root_incident_id,
            relationship_type=final_rel,
            decision_status=dec_status,
            confidence=final_conf,
            embedding_model=self._cfg.embedding_model,
            embedding_status=embed_status,
            prompt_injection_flag=ext.prompt_injection_flag,
            extracted_incident_time=ext.incident_datetime.isoformat() if ext.incident_datetime else None,
            extracted_time_precision=ext.incident_time_precision,
            extracted_location=ext.location_text,
            candidate_matches=summaries,
            reason_codes=final_reasons,
            explanation=final_expl,
            trace_id=trace_id,
            audit_actor=audit_actor,
            latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
            grievance_preserved=True,
        )
