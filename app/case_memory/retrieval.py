"""Read-only pgvector Case Memory Retrieval Service with strict domain & access controls."""

from __future__ import annotations

import hashlib
import logging
import re
import time
import uuid
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.case_memory.crosswalk import redact_for_embedding
from app.case_memory.pipeline import OllamaEmbedClient, format_pgvector

_EXTRA_PII_PATTERNS = (
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[EMAIL_REDACTED]"),
    (re.compile(r"\b[A-Za-z0-9._-]+@[A-Za-z]{2,}\b"), "[UPI_ID_REDACTED]"),
    (re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE), "[URL_REDACTED]"),
    (re.compile(r"\b\d{8,18}\b"), "[NUMBER_REDACTED]"),
)


def sanitize_case_excerpt(raw_text: str, *, max_len: int = 400) -> str:
    """Deterministic multi-pass PII/financial sanitization before response serialization."""
    cleaned, _ = redact_for_embedding(raw_text or "")
    for pat, repl in _EXTRA_PII_PATTERNS:
        cleaned = pat.sub(repl, cleaned)
    return cleaned[:max_len]


def mask_source_record_ids(record_ids: list[str], *, actor_role: str) -> list[str]:
    """Mask raw source record IDs for non-specialist tiers to prevent enumeration."""
    if actor_role in AUTHORIZED_WOMEN_SAFETY_ROLES:
        return list(record_ids)
    return [f"ref-{hashlib.sha256(str(r).encode('utf-8')).hexdigest()[:10]}" for r in record_ids]


async def activate_runtime_role(session: AsyncSession | None, actor_role: str) -> None:
    """Transactionally switch PostgreSQL session to least-privilege NOBYPASSRLS cipher_runtime."""
    if session is None:
        return
    bind = getattr(session, "bind", None)
    dialect = getattr(bind, "dialect", None)
    if getattr(dialect, "name", None) != "postgresql":
        return
    role = (actor_role or "").strip().lower() or "anonymous"
    await session.execute(text("SET LOCAL ROLE cipher_runtime;"))
    await session.execute(text("SELECT set_config('app.case_memory_role', :role, true);"), {"role": role})

logger = logging.getLogger("cipher.case_memory.retrieval")

AUTHORIZED_WOMEN_SAFETY_ROLES = frozenset(
    {"women_safety_officer", "restricted_specialist", "admin", "investigator"}
)
VALID_ACTOR_ROLES = AUTHORIZED_WOMEN_SAFETY_ROLES | frozenset({"citizen", "grievance_officer", "system"})

DOMAIN_TO_DEFAULT_COLLECTIONS: dict[str, tuple[str, ...]] = {
    "CYBERCRIME": ("cipher_cybercrime_memory",),
    "ONLINE_FRAUD": ("cipher_online_fraud_memory", "cipher_hinglish_scam_positive_aux"),
    "WOMEN_SAFETY": ("cipher_women_safety_restricted_memory",),
    "CHILD_SAFETY": ("cipher_child_safety_memory",),
}


@dataclass(slots=True)
class CaseMemoryMatch:
    document_id: str
    record_ids: list[str]
    collection_name: str
    cipher_domain: str
    cipher_category: str | None
    cipher_subcategory: str | None
    source_dataset: str
    source_type: str
    is_auxiliary: bool
    similarity: float
    sanitized_excerpt: str
    precedent_disclaimer: str
    source_language: str = "unknown"
    sensitivity_flags: list[str] = field(default_factory=list)
    original_category: str | None = None
    original_subgroup: str | None = None
    access_scope: str = "CIPHER_INTERNAL"
    evidence_type: str = "SIMILAR_COMPLAINTS"
    has_documented_resolution: bool = False


@dataclass(slots=True)
class CaseMemoryQueryResult:
    status: str  # OK | NO_CORPUS_AVAILABLE | NO_RELEVANT_RESULTS | ACCESS_DENIED | LOW_CONFIDENCE
    cipher_domain: str
    query_language: str
    embedding_model: str
    matches: list[CaseMemoryMatch] = field(default_factory=list)
    note: str = ""


@dataclass(slots=True)
class MatchedCaseItem:
    document_id: str
    source_record_ids: list[str]
    source_dataset: str
    source_type: str
    source_language: str
    category: str | None
    subcategory: str | None
    original_category: str | None
    original_subgroup: str | None
    dense_score: float
    lexical_score: float | None
    rrf_score: float | None
    evidence_type: str
    has_documented_resolution: bool
    access_scope: str
    sensitivity_flags: list[str]
    sanitized_excerpt: str
    precedent_disclaimer: str


@dataclass(slots=True)
class CaseMemoryResponse:
    retrieval_id: str
    trace_id: str
    grievance_id: str | None
    retrieval_status: str  # OK | NO_RELEVANT_RESULTS | NO_CORPUS_AVAILABLE | UNSUPPORTED_CATEGORY | CATEGORY_NOT_VALIDATED | INSUFFICIENT_EVIDENCE | ACCESS_DENIED | RETRIEVAL_FAILED
    requested_domain: str
    matched_collections: list[str]
    matched_cases: list[MatchedCaseItem]
    ranking_method: str
    evidence_type: str
    has_documented_resolution: bool
    access_scope: str
    limitations: list[str]
    retrieval_latency_ms: float
    embedding_model: str
    synthesis_status: str = "DISABLED"
    disclosure_tier: str = "DENIED"


class CaseMemoryRetrievalService:
    """Read-only Case Memory RAG service backed by local Ollama + PostgreSQL pgvector."""

    def __init__(
        self,
        *,
        ollama_base_url: str = "http://127.0.0.1:11434",
        embedding_model: str = "bge-m3",
        min_similarity: float = 0.42,
        low_confidence_threshold: float = 0.52,
        backend: str | None = None,
        local_db_path: str | None = None,
    ) -> None:
        import os

        self._ollama_base_url = ollama_base_url
        self._embedding_model = embedding_model
        self._min_similarity = min_similarity
        self._low_confidence_threshold = low_confidence_threshold
        self._backend = (backend or os.environ.get("CASE_MEMORY_BACKEND") or "pgvector").strip().lower()
        self._local_db_path = local_db_path or os.environ.get(
            "CASE_MEMORY_LOCAL_DB_PATH",
            "./local_data/case_memory_local.sqlite3",
        )

    async def retrieve_similar_cases(
        self,
        session: AsyncSession,
        *,
        query_text: str,
        cipher_domain: str,
        actor_role: str = "citizen",
        query_language: str = "unknown",
        top_k: int = 5,
        include_auxiliary: bool = True,
    ) -> CaseMemoryQueryResult:
        t_start = time.perf_counter()
        trace_id = f"cm-{uuid.uuid4().hex[:12]}"
        domain = (cipher_domain or "").strip().upper()
        role = (actor_role or "").strip().lower()

        if domain == "CHILD_SAFETY":
            res = CaseMemoryQueryResult(
                status="NO_CORPUS_AVAILABLE",
                cipher_domain=domain,
                query_language=query_language,
                embedding_model=self._embedding_model,
                matches=[],
                note="No approved Child Safety historical corpus is indexed; returning empty precedent set.",
            )
            self._log_observability(trace_id=trace_id, collections=[], scopes=[], res=res, top_k=top_k, latency_ms=(time.perf_counter() - t_start) * 1000)
            return res

        if domain == "WOMEN_SAFETY" and role not in AUTHORIZED_WOMEN_SAFETY_ROLES:
            res = CaseMemoryQueryResult(
                status="ACCESS_DENIED",
                cipher_domain=domain,
                query_language=query_language,
                embedding_model=self._embedding_model,
                matches=[],
                note="Restricted Women Safety case memory requires authorized specialist/investigator role.",
            )
            self._log_observability(trace_id=trace_id, collections=["cipher_women_safety_restricted_memory"], scopes=["RESTRICTED_WOMEN_SAFETY"], res=res, top_k=top_k, latency_ms=(time.perf_counter() - t_start) * 1000)
            return res

        if role not in VALID_ACTOR_ROLES:
            res = CaseMemoryQueryResult(
                status="ACCESS_DENIED",
                cipher_domain=domain,
                query_language=query_language,
                embedding_model=self._embedding_model,
                matches=[],
                note="Unrecognized actor role.",
            )
            self._log_observability(trace_id=trace_id, collections=[], scopes=[], res=res, top_k=top_k, latency_ms=(time.perf_counter() - t_start) * 1000)
            return res

        collections = list(DOMAIN_TO_DEFAULT_COLLECTIONS.get(domain, ()))
        if not collections:
            res = CaseMemoryQueryResult(
                status="NO_RELEVANT_RESULTS",
                cipher_domain=domain,
                query_language=query_language,
                embedding_model=self._embedding_model,
                matches=[],
                note=f"No eligible case memory collection exists for domain '{domain}'.",
            )
            self._log_observability(trace_id=trace_id, collections=[], scopes=[], res=res, top_k=top_k, latency_ms=(time.perf_counter() - t_start) * 1000)
            return res

        # Audience disclosure boundary: citizens cannot access raw historical complaints from other citizens
        if role == "citizen":
            res = CaseMemoryQueryResult(
                status="ACCESS_DENIED",
                cipher_domain=domain,
                query_language=query_language,
                embedding_model=self._embedding_model,
                matches=[],
                note="Citizen access to historical Case Memory documents and raw complainant narratives is denied.",
            )
            self._log_observability(trace_id=trace_id, collections=[], scopes=[], res=res, top_k=top_k, latency_ms=(time.perf_counter() - t_start) * 1000)
            return res

        if not include_auxiliary:
            collections = [c for c in collections if not c.endswith("_aux")]

        client = OllamaEmbedClient(base_url=self._ollama_base_url, model=self._embedding_model)
        try:
            q_vec = (await client.embed_batch([query_text], is_query=True))[0]
        finally:
            await client.close()

        allowed_scopes = ["CIPHER_INTERNAL"]
        if domain == "WOMEN_SAFETY":
            allowed_scopes = ["RESTRICTED_WOMEN_SAFETY"]
            collections = ["cipher_women_safety_restricted_memory", "cipher_cybercrime_memory"]

        if self._backend == "local":
            from app.case_memory.local_sqlite_retrieval import LocalSqliteCaseMemoryBackend

            local_backend = LocalSqliteCaseMemoryBackend(self._local_db_path)
            model_tag = (
                self._embedding_model
                if ":" in self._embedding_model
                else f"{self._embedding_model}:latest"
            )
            rows = local_backend.search(
                query_vector=q_vec,
                collections=collections,
                allowed_scopes=allowed_scopes,
                model_name=model_tag,
                top_k=max(1, min(top_k, 20)),
            )
        else:
            await activate_runtime_role(session, role)
            await session.execute(text("SET LOCAL ivfflat.probes = 4;"))

            # Use literal collection/scope predicates per branch so PostgreSQL's planner
            # matches the partial IVFFlat indexes instead of falling back to seq/btree scans.
            branches: list[str] = []
            if domain == "ONLINE_FRAUD":
                branches.append(
                    """
                    (SELECT e.document_id, (e.embedding <=> CAST(:qvec AS vector)) AS dist
                     FROM public.case_memory_embeddings e
                     WHERE e.embedding_model = :model
                       AND e.collection_name = 'cipher_online_fraud_memory'
                       AND e.access_scope = 'CIPHER_INTERNAL'
                       AND e.is_holdout = FALSE
                       AND e.is_negative_eval = FALSE
                     ORDER BY e.embedding <=> CAST(:qvec AS vector) ASC
                     LIMIT :top_k)
                    """
                )
                if include_auxiliary:
                    branches.append(
                        """
                        (SELECT e.document_id, (e.embedding <=> CAST(:qvec AS vector)) AS dist
                         FROM public.case_memory_embeddings e
                         WHERE e.embedding_model = :model
                           AND e.collection_name = 'cipher_hinglish_scam_positive_aux'
                           AND e.access_scope = 'CIPHER_INTERNAL'
                           AND e.is_holdout = FALSE
                           AND e.is_negative_eval = FALSE
                         ORDER BY e.embedding <=> CAST(:qvec AS vector) ASC
                         LIMIT :top_k)
                        """
                    )
            elif domain == "CYBERCRIME":
                branches.append(
                    """
                    (SELECT e.document_id, (e.embedding <=> CAST(:qvec AS vector)) AS dist
                     FROM public.case_memory_embeddings e
                     WHERE e.embedding_model = :model
                       AND e.collection_name = 'cipher_cybercrime_memory'
                       AND e.access_scope = 'CIPHER_INTERNAL'
                       AND e.is_holdout = FALSE
                       AND e.is_negative_eval = FALSE
                     ORDER BY e.embedding <=> CAST(:qvec AS vector) ASC
                     LIMIT :top_k)
                    """
                )
            else:  # WOMEN_SAFETY
                branches.append(
                    """
                    (SELECT e.document_id, (e.embedding <=> CAST(:qvec AS vector)) AS dist
                     FROM public.case_memory_embeddings e
                     WHERE e.embedding_model = :model
                       AND e.access_scope = 'RESTRICTED_WOMEN_SAFETY'
                       AND e.is_holdout = FALSE
                       AND e.is_negative_eval = FALSE
                     ORDER BY e.embedding <=> CAST(:qvec AS vector) ASC
                     LIMIT :top_k)
                    """
                )

            union_sql = " UNION ALL ".join(branches)
            sql = text(
                f"""
                WITH candidates AS (
                    {union_sql}
                ),
                top_candidates AS (
                    SELECT document_id, 1.0 - dist AS similarity
                    FROM candidates
                    ORDER BY dist ASC
                    LIMIT :top_k
                )
                SELECT
                    d.document_id,
                    d.record_ids,
                    d.collection_name,
                    d.cipher_domain,
                    d.cipher_category,
                    d.cipher_subcategory,
                    d.original_domain_id,
                    d.original_subgroup_id,
                    d.access_scope,
                    d.source_dataset,
                    d.source_type,
                    d.language AS source_language,
                    d.sensitivity_flags,
                    d.is_auxiliary,
                    d.sanitized_embedding_text,
                    tc.similarity
                FROM top_candidates tc
                JOIN public.case_memory_documents d ON d.document_id = tc.document_id
                ORDER BY tc.similarity DESC
                """
            )
            rows = (
                await session.execute(
                    sql,
                    {
                        "qvec": format_pgvector(q_vec),
                        "model": self._embedding_model,
                        "top_k": max(1, min(top_k, 20)),
                    },
                )
            ).mappings().all()

        filtered = [r for r in rows if float(r["similarity"]) >= self._min_similarity]
        if not filtered:
            res = CaseMemoryQueryResult(
                status="NO_RELEVANT_RESULTS",
                cipher_domain=domain,
                query_language=query_language,
                embedding_model=self._embedding_model,
                matches=[],
                note="No historical complaint examples exceeded the minimum similarity threshold.",
            )
            self._log_observability(trace_id=trace_id, collections=collections, scopes=allowed_scopes, res=res, top_k=top_k, latency_ms=(time.perf_counter() - t_start) * 1000)
            return res

        matches: list[CaseMemoryMatch] = []
        for r in filtered:
            is_aux = bool(r["is_auxiliary"])
            disclaimer = (
                "Auxiliary synthetic/crowdsourced complaint example (not a verified official resolution)."
                if is_aux
                else "Historical complaint narrative only (resolution outcome not recorded in source corpus)."
            )
            matches.append(
                CaseMemoryMatch(
                    document_id=str(r["document_id"]),
                    record_ids=mask_source_record_ids(list(r["record_ids"] or []), actor_role=role),
                    collection_name=str(r["collection_name"]),
                    cipher_domain=str(r["cipher_domain"]),
                    cipher_category=r["cipher_category"],
                    cipher_subcategory=r["cipher_subcategory"],
                    source_dataset=str(r["source_dataset"]),
                    source_type=str(r["source_type"]),
                    is_auxiliary=is_aux,
                    similarity=round(float(r["similarity"]), 4),
                    sanitized_excerpt=sanitize_case_excerpt(str(r["sanitized_embedding_text"])),
                    precedent_disclaimer=disclaimer,
                    source_language=str(r.get("source_language") or "unknown"),
                    sensitivity_flags=list(r.get("sensitivity_flags") or []),
                    original_category=r.get("original_domain_id"),
                    original_subgroup=r.get("original_subgroup_id"),
                    access_scope=str(r.get("access_scope") or "CIPHER_INTERNAL"),
                    evidence_type="AUXILIARY_EXAMPLES" if is_aux else "SIMILAR_COMPLAINTS",
                    has_documented_resolution=False,
                )
            )

        top_sim = matches[0].similarity
        status_label = "LOW_CONFIDENCE" if top_sim < self._low_confidence_threshold else "OK"
        res = CaseMemoryQueryResult(
            status=status_label,
            cipher_domain=domain,
            query_language=query_language,
            embedding_model=self._embedding_model,
            matches=matches,
            note="Low similarity confidence; treat as weak reference only." if status_label == "LOW_CONFIDENCE" else "",
        )
        self._log_observability(trace_id=trace_id, collections=collections, scopes=allowed_scopes, res=res, top_k=top_k, latency_ms=(time.perf_counter() - t_start) * 1000)
        return res

    async def retrieve_unified(
        self,
        session: AsyncSession,
        *,
        query_text: str,
        cipher_domain: str | None,
        category_validated: bool = True,
        grievance_id: str | None = None,
        actor_role: str = "citizen",
        query_language: str = "unknown",
        top_k: int = 5,
        include_auxiliary: bool = True,
        trace_id: str | None = None,
    ) -> CaseMemoryResponse:
        """Authoritative typed Case Memory retrieval contract for CIPHER backend."""
        t0 = time.perf_counter()
        rid = f"cmret-{uuid.uuid4().hex[:12]}"
        tid = trace_id or f"tr-{uuid.uuid4().hex[:12]}"
        dom = (cipher_domain or "").strip().upper()

        if not category_validated or not dom:
            return CaseMemoryResponse(
                retrieval_id=rid,
                trace_id=tid,
                grievance_id=grievance_id,
                retrieval_status="CATEGORY_NOT_VALIDATED",
                requested_domain=dom or "UNVALIDATED",
                matched_collections=[],
                matched_cases=[],
                ranking_method="bge-m3_pgvector_ivfflat_cosine",
                evidence_type="SIMILAR_COMPLAINTS",
                has_documented_resolution=False,
                access_scope="NONE",
                limitations=["Grievance category has not been validated; refusing unrestricted retrieval."],
                retrieval_latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                embedding_model=self._embedding_model,
            )

        if dom not in DOMAIN_TO_DEFAULT_COLLECTIONS:
            return CaseMemoryResponse(
                retrieval_id=rid,
                trace_id=tid,
                grievance_id=grievance_id,
                retrieval_status="UNSUPPORTED_CATEGORY",
                requested_domain=dom,
                matched_collections=[],
                matched_cases=[],
                ranking_method="bge-m3_pgvector_ivfflat_cosine",
                evidence_type="SIMILAR_COMPLAINTS",
                has_documented_resolution=False,
                access_scope="NONE",
                limitations=[f"Domain '{dom}' is outside supported CIPHER Case Memory domains."],
                retrieval_latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                embedding_model=self._embedding_model,
            )

        try:
            legacy = await self.retrieve_similar_cases(
                session,
                query_text=query_text,
                cipher_domain=dom,
                actor_role=actor_role,
                query_language=query_language,
                top_k=top_k,
                include_auxiliary=include_auxiliary,
            )
        except Exception as exc:
            logger.warning("case_memory_retrieval_failed trace_id=%s domain=%s error=%s", tid, dom, type(exc).__name__)
            return CaseMemoryResponse(
                retrieval_id=rid,
                trace_id=tid,
                grievance_id=grievance_id,
                retrieval_status="RETRIEVAL_FAILED",
                requested_domain=dom,
                matched_collections=[],
                matched_cases=[],
                ranking_method="bge-m3_pgvector_ivfflat_cosine",
                evidence_type="SIMILAR_COMPLAINTS",
                has_documented_resolution=False,
                access_scope="NONE",
                limitations=[f"Vector retrieval unavailable ({type(exc).__name__}); original grievance preserved."],
                retrieval_latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                embedding_model=self._embedding_model,
            )

        status_map = {
            "OK": "OK",
            "LOW_CONFIDENCE": "INSUFFICIENT_EVIDENCE",
            "NO_RELEVANT_RESULTS": "NO_RELEVANT_RESULTS",
            "NO_CORPUS_AVAILABLE": "NO_CORPUS_AVAILABLE",
            "ACCESS_DENIED": "ACCESS_DENIED",
        }
        r_status = status_map.get(legacy.status, "NO_RELEVANT_RESULTS")
        matched_items = [
            MatchedCaseItem(
                document_id=m.document_id,
                source_record_ids=m.record_ids,
                source_dataset=m.source_dataset,
                source_type=m.source_type,
                source_language=m.source_language,
                category=m.cipher_category,
                subcategory=m.cipher_subcategory,
                original_category=m.original_category,
                original_subgroup=m.original_subgroup,
                dense_score=m.similarity,
                lexical_score=None,
                rrf_score=None,
                evidence_type=m.evidence_type,
                has_documented_resolution=m.has_documented_resolution,
                access_scope=m.access_scope,
                sensitivity_flags=m.sensitivity_flags,
                sanitized_excerpt=m.sanitized_excerpt,
                precedent_disclaimer=m.precedent_disclaimer,
            )
            for m in legacy.matches
        ]
        collections = sorted({m.collection_name for m in legacy.matches})
        scope = "RESTRICTED_WOMEN_SAFETY" if dom == "WOMEN_SAFETY" else ("NONE" if dom == "CHILD_SAFETY" else "CIPHER_INTERNAL")
        lims = ["Source corpus contains complaint-only narratives without verified resolution outcomes."]
        if legacy.note:
            lims.append(legacy.note)

        norm_role = (actor_role or "").strip().lower()
        tier = (
            "DENIED"
            if r_status == "ACCESS_DENIED" or norm_role == "citizen"
            else ("SPECIALIST_REDACTED" if norm_role in AUTHORIZED_WOMEN_SAFETY_ROLES else "OFFICER_REDACTED")
        )
        return CaseMemoryResponse(
            retrieval_id=rid,
            trace_id=tid,
            grievance_id=grievance_id,
            retrieval_status=r_status,
            requested_domain=dom,
            matched_collections=collections,
            matched_cases=matched_items,
            ranking_method="bge-m3_pgvector_ivfflat_cosine",
            evidence_type="SIMILAR_COMPLAINTS",
            has_documented_resolution=False,
            access_scope=scope,
            limitations=lims,
            retrieval_latency_ms=round((time.perf_counter() - t0) * 1000, 2),
            embedding_model=self._embedding_model,
            synthesis_status="DISABLED",
            disclosure_tier=tier,
        )

    def _log_observability(
        self,
        *,
        trace_id: str,
        collections: list[str],
        scopes: list[str],
        res: CaseMemoryQueryResult,
        top_k: int,
        latency_ms: float,
    ) -> None:
        """Emit sanitized metadata-only observability log (never raw query text or PII)."""
        logger.info(
            "case_memory_retrieval trace_id=%s domain=%s collections=%s scopes=%s model=%s lang=%s top_k=%s status=%s result_ids=%s sims=%s latency_ms=%.1f",
            trace_id,
            res.cipher_domain,
            collections,
            scopes,
            res.embedding_model,
            res.query_language,
            top_k,
            res.status,
            [m.document_id for m in res.matches],
            [m.similarity for m in res.matches],
            latency_ms,
        )
