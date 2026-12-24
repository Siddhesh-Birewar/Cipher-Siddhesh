"""Streaming Parquet staging, JSONL export, and idempotent pgvector embedding pipeline."""

from __future__ import annotations

import asyncio
import collections
import hashlib
import json
import logging
import math
import os
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import pyarrow.parquet as pq
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.case_memory.crosswalk import (
    ALL_LOGICAL_COLLECTIONS,
    INGESTION_VERSION,
    PreparedCaseDocument,
    map_and_prepare_row,
)

logger = logging.getLogger(__name__)

_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PARQUET_PATH = Path(
    os.environ.get(
        "CIPHER_CASE_MEMORY_PARQUET_PATH",
        str(_REPO_ROOT / "Data" / "Data" / "real_world" / "v1" / "case_memory" / "case_memory_corpus.parquet"),
    )
)
DEFAULT_EXPORT_DIR = Path(
    os.environ.get(
        "CIPHER_CASE_MEMORY_EXPORT_DIR",
        str(_REPO_ROOT / "Data" / "Data" / "real_world" / "v1" / "case_memory" / "phase4_exports"),
    )
)

# Collections whose documents are embedded into pgvector production/aux/eval memory.
EMBED_ELIGIBLE_COLLECTIONS = {
    "cipher_cybercrime_memory",
    "cipher_online_fraud_memory",
    "cipher_women_safety_restricted_memory",
    "cipher_hinglish_scam_positive_aux",
    "cipher_hinglish_benign_negative_eval",
}


def l2_normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm <= 0.0 or not math.isfinite(norm):
        return vec
    return [v / norm for v in vec]


def format_pgvector(vec: list[float]) -> str:
    return "[" + ",".join(f"{v:.8f}" for v in vec) + "]"


@dataclass(slots=True)
class EmbeddingModelSpec:
    model_name: str
    model_version: str
    dimension: int
    doc_prefix: str = ""
    query_prefix: str = ""


class OllamaEmbedClient:
    """Async Ollama /api/embed client with validation, retries, and bounded concurrency."""

    def __init__(
        self,
        *,
        base_url: str = "http://127.0.0.1:11434",
        model: str = "bge-m3",
        timeout_seconds: float = 120.0,
        keep_alive: str | int | None = None,
    ) -> None:
        import os

        self._base_url = base_url.rstrip("/")
        self._model = model
        self._keep_alive: str | int = (
            keep_alive if keep_alive is not None else os.environ.get("OLLAMA_EMBED_KEEP_ALIVE", "1m")
        )
        self._client = httpx.AsyncClient(timeout=httpx.Timeout(timeout_seconds, connect=10.0))

    async def close(self) -> None:
        await self._client.aclose()

    async def inspect_model(self) -> EmbeddingModelSpec:
        resp = await self._client.post(f"{self._base_url}/api/show", json={"model": self._model})
        if resp.status_code >= 400:
            raise RuntimeError(f"Ollama model '{self._model}' not found (HTTP {resp.status_code}).")
        info = resp.json()
        digest = str(info.get("details", {}).get("digest") or info.get("modified_at") or self._model)[:64]
        sample = await self.embed_batch(["probe"], is_query=False)
        dim = len(sample[0])
        is_nomic = "nomic" in self._model.lower()
        return EmbeddingModelSpec(
            model_name=self._model,
            model_version=digest,
            dimension=dim,
            doc_prefix="search_document: " if is_nomic else "",
            query_prefix="search_query: " if is_nomic else "",
        )

    async def embed_batch(
        self,
        texts: list[str],
        *,
        is_query: bool = False,
        expected_dim: int | None = None,
        max_retries: int = 3,
    ) -> list[list[float]]:
        if not texts:
            return []
        is_nomic = "nomic" in self._model.lower()
        prefix = ("search_query: " if is_query else "search_document: ") if is_nomic else ""
        inputs = [f"{prefix}{t}" if prefix else t for t in texts]

        last_exc: Exception | None = None
        for attempt in range(max_retries):
            try:
                resp = await self._client.post(
                    f"{self._base_url}/api/embed",
                    json={"model": self._model, "input": inputs, "keep_alive": self._keep_alive},
                )
                if resp.status_code >= 400:
                    raise RuntimeError(f"Ollama /api/embed HTTP {resp.status_code}: {resp.text[:200]}")
                embs = resp.json().get("embeddings")
                if not isinstance(embs, list) or len(embs) != len(inputs):
                    raise RuntimeError("Ollama /api/embed returned mismatched embedding count.")
                out: list[list[float]] = []
                for vec in embs:
                    if not isinstance(vec, list) or not vec:
                        raise RuntimeError("Empty embedding vector returned.")
                    if expected_dim is not None and len(vec) != expected_dim:
                        raise RuntimeError(f"Dimension mismatch: expected {expected_dim}, got {len(vec)}.")
                    if not all(isinstance(x, (int, float)) and math.isfinite(float(x)) for x in vec):
                        raise RuntimeError("Non-finite embedding value returned.")
                    out.append(l2_normalize([float(x) for x in vec]))
                return out
            except Exception as exc:
                last_exc = exc
                if attempt + 1 < max_retries:
                    await asyncio.sleep(1.5 * (attempt + 1))
        raise RuntimeError(f"Ollama embedding failed after {max_retries} attempts: {last_exc}") from last_exc


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def stage_parquet_to_exports(
    *,
    parquet_path: Path = DEFAULT_PARQUET_PATH,
    export_dir: Path = DEFAULT_EXPORT_DIR,
    batch_size: int = 4096,
) -> dict[str, Any]:
    """Stream Parquet in Arrow batches, apply crosswalk & deduplication, and write reports/JSONL."""
    export_dir.mkdir(parents=True, exist_ok=True)
    source_sha = compute_file_sha256(parquet_path)
    pf = pq.ParquetFile(parquet_path)

    streams = {name: (export_dir / f"{name}.jsonl").open("w", encoding="utf-8", newline="\n") for name in ALL_LOGICAL_COLLECTIONS}
    staging_stream = (export_dir / "staging_normalized.jsonl").open("w", encoding="utf-8", newline="\n")

    # Canonical doc registry keyed by (collection_name, text_hash) for within-partition dedup.
    canonical_docs: dict[tuple[str, str], dict[str, Any]] = {}
    all_text_hashes: dict[str, list[dict[str, Any]]] = collections.defaultdict(list)
    collection_row_counts = collections.Counter()
    domain_counts = collections.Counter()
    source_counts = collections.Counter()
    split_counts = collections.Counter()
    sensitivity_counts = collections.Counter()
    unmapped_records: list[dict[str, Any]] = []
    redaction_counts = collections.Counter()
    total_rows = 0

    try:
        for batch in pf.iter_batches(batch_size=batch_size):
            for raw_row in batch.to_pylist():
                total_rows += 1
                prep = map_and_prepare_row(raw_row)
                source_counts[prep.source_dataset] += 1
                domain_counts[prep.cipher_domain] += 1
                collection_row_counts[prep.collection_name] += 1
                split_counts[(prep.source_dataset, prep.source_split or "", prep.original_split or "")] += 1
                for sf in prep.sensitivity_flags:
                    sensitivity_counts[sf] += 1
                for red in prep.redactions_applied:
                    k, c = red.split(":", 1)
                    redaction_counts[k] += int(c)

                staging_obj = {
                    "record_id": prep.record_id,
                    "source_dataset": prep.source_dataset,
                    "source_type": prep.source_type,
                    "language": prep.language,
                    "cipher_domain": prep.cipher_domain,
                    "cipher_category": prep.cipher_category,
                    "cipher_subcategory": prep.cipher_subcategory,
                    "secondary_domains": prep.secondary_domains,
                    "original_domain_id": prep.original_domain_id,
                    "original_group_id": prep.original_group_id,
                    "original_subgroup_id": prep.original_subgroup_id,
                    "workspace_id": prep.workspace_id,
                    "context_tags": prep.context_tags,
                    "sensitivity_flags": prep.sensitivity_flags,
                    "access_scope": prep.access_scope,
                    "source_split": prep.source_split,
                    "original_split": prep.original_split,
                    "is_holdout": prep.is_holdout,
                    "is_auxiliary": prep.is_auxiliary,
                    "is_negative_eval": prep.is_negative_eval,
                    "source_label": prep.source_label,
                    "collection_name": prep.collection_name,
                    "text_hash": prep.text_hash,
                    "mapping_status": prep.mapping_status,
                }
                staging_stream.write(json.dumps(staging_obj, ensure_ascii=False) + "\n")
                all_text_hashes[prep.text_hash].append(
                    {
                        "record_id": prep.record_id,
                        "collection_name": prep.collection_name,
                        "source_split": prep.source_split,
                        "original_split": prep.original_split,
                    }
                )
                if prep.requires_review:
                    unmapped_records.append(staging_obj)

                dedup_key = (prep.collection_name, prep.text_hash)
                if dedup_key in canonical_docs:
                    canonical_docs[dedup_key]["record_ids"].append(prep.record_id)
                    continue

                doc_id = f"{prep.collection_name}:{prep.text_hash[:24]}"
                doc_obj = {
                    "document_id": doc_id,
                    "record_ids": [prep.record_id],
                    "collection_name": prep.collection_name,
                    "source_dataset": prep.source_dataset,
                    "source_type": prep.source_type,
                    "language": prep.language,
                    "original_language": prep.original_language,
                    "cipher_domain": prep.cipher_domain,
                    "cipher_category": prep.cipher_category,
                    "cipher_subcategory": prep.cipher_subcategory,
                    "secondary_domains": prep.secondary_domains,
                    "original_domain_id": prep.original_domain_id,
                    "original_group_id": prep.original_group_id,
                    "original_subgroup_id": prep.original_subgroup_id,
                    "workspace_id": prep.workspace_id,
                    "context_tags": prep.context_tags,
                    "sensitivity_flags": prep.sensitivity_flags,
                    "access_scope": prep.access_scope,
                    "source_split": prep.source_split,
                    "original_split": prep.original_split,
                    "is_holdout": prep.is_holdout,
                    "is_auxiliary": prep.is_auxiliary,
                    "is_negative_eval": prep.is_negative_eval,
                    "source_label": prep.source_label,
                    "domain_attributes": prep.domain_attributes,
                    "redactions_applied": prep.redactions_applied,
                    "sanitized_embedding_text": prep.sanitized_embedding_text,
                    "text_hash": prep.text_hash,
                    "ingestion_version": INGESTION_VERSION,
                }
                canonical_docs[dedup_key] = doc_obj

        unique_collection_counts = collections.Counter()
        for doc_obj in canonical_docs.values():
            cname = doc_obj["collection_name"]
            unique_collection_counts[cname] += 1
            streams[cname].write(json.dumps(doc_obj, ensure_ascii=False) + "\n")
    finally:
        staging_stream.close()
        for s in streams.values():
            s.close()

    dup_groups = [
        {"text_hash": th, "count": len(items), "items": items}
        for th, items in all_text_hashes.items()
        if len(items) > 1
    ]
    manifest = {
        "source_file": str(parquet_path),
        "source_sha256": source_sha,
        "ingestion_version": INGESTION_VERSION,
        "total_source_rows": total_rows,
        "unique_canonical_documents": len(canonical_docs),
        "source_dataset_counts": dict(source_counts),
        "cipher_domain_counts": dict(domain_counts),
        "collection_row_counts": dict(collection_row_counts),
        "collection_unique_document_counts": dict(unique_collection_counts),
        "child_safety_count": unique_collection_counts.get("cipher_child_safety_memory", 0),
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }
    (export_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (export_dir / "mapping_review_report.json").write_text(
        json.dumps({"unmapped_count": len(unmapped_records), "records": unmapped_records[:200]}, indent=2),
        encoding="utf-8",
    )
    (export_dir / "duplicate_text_report.json").write_text(
        json.dumps(
            {
                "duplicate_groups": len(dup_groups),
                "duplicate_rows_total": sum(g["count"] for g in dup_groups),
                "extra_duplicate_rows": sum(g["count"] - 1 for g in dup_groups),
                "groups_sample": dup_groups[:50],
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (export_dir / "split_leakage_report.json").write_text(
        json.dumps(
            {
                "split_combinations": {f"{k[0]}|{k[1]}|{k[2]}": v for k, v in split_counts.items()},
                "production_cybercrime_indexed": unique_collection_counts.get("cipher_cybercrime_memory", 0),
                "production_online_fraud_indexed": unique_collection_counts.get("cipher_online_fraud_memory", 0),
                "validation_holdout_isolated": unique_collection_counts.get("cipher_case_memory_validation", 0),
                "upstream_test_holdout_isolated": unique_collection_counts.get("cipher_case_memory_holdout", 0),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (export_dir / "sensitivity_access_report.json").write_text(
        json.dumps(
            {
                "sensitivity_flag_counts": dict(sensitivity_counts),
                "redaction_counts": dict(redaction_counts),
                "restricted_women_safety_docs": unique_collection_counts.get("cipher_women_safety_restricted_memory", 0),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    return manifest


async def run_embedding_ingestion(
    *,
    session_factory: async_sessionmaker[AsyncSession],
    export_dir: Path = DEFAULT_EXPORT_DIR,
    ollama_base_url: str = "http://127.0.0.1:11434",
    model_name: str = "bge-m3",
    collections: tuple[str, ...] | None = None,
    embed_batch_size: int = 32,
    source_sha256: str = "",
) -> dict[str, Any]:
    """Generate embeddings via local Ollama and persist idempotently to pgvector."""
    if os.environ.get("CASE_MEMORY_BACKEND", "pgvector").strip().lower() == "local":
        raise RuntimeError(
            "CASE_MEMORY_BACKEND=local: refusing to write historical Case Memory embeddings to Supabase PostgreSQL. "
            "Use local_data/build_local_case_memory.py for local SQLite ingestion."
        )
    target_collections = collections or tuple(sorted(EMBED_ELIGIBLE_COLLECTIONS))
    client = OllamaEmbedClient(base_url=ollama_base_url, model=model_name)
    spec = await client.inspect_model()
    run_id = f"cmrun-{uuid.uuid4().hex[:12]}"
    checkpoint_path = export_dir / f"checkpoint_{model_name.replace(':', '_')}.json"
    failure_path = export_dir / "embedding_failures.jsonl"

    async with session_factory() as db:
        await db.execute(
            text(
                """
                INSERT INTO public.case_memory_ingestion_runs
                    (run_id, source_file, source_sha256, embedding_model, embedding_version, embedding_dimension, ingestion_version, status)
                VALUES (:run_id, :sf, :sha, :m, :mv, :dim, :iv, 'RUNNING')
                """
            ),
            {
                "run_id": run_id,
                "sf": str(export_dir),
                "sha": source_sha256,
                "m": spec.model_name,
                "mv": spec.model_version,
                "dim": spec.dimension,
                "iv": INGESTION_VERSION,
            },
        )
        await db.commit()

    totals = {"succeeded": 0, "skipped_existing": 0, "failed": 0, "retried": 0}
    t0 = time.perf_counter()

    try:
        for cname in target_collections:
            jpath = export_dir / f"{cname}.jsonl"
            if not jpath.exists():
                continue

            # Fetch already-persisted compatible document IDs for idempotent resume
            async with session_factory() as db:
                existing_rows = (
                    await db.execute(
                        text(
                            """
                            SELECT document_id FROM public.case_memory_embeddings
                            WHERE collection_name = :c AND embedding_model = :m AND embedding_version = :mv
                            """
                        ),
                        {"c": cname, "m": spec.model_name, "mv": spec.model_version},
                    )
                ).scalars().all()
            existing_set = set(existing_rows)

            batch_docs: list[dict[str, Any]] = []
            with jpath.open("r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    doc = json.loads(line)
                    if doc["document_id"] in existing_set:
                        totals["skipped_existing"] += 1
                        continue
                    batch_docs.append(doc)
                    if len(batch_docs) >= embed_batch_size:
                        await _process_embed_batch(
                            batch_docs=batch_docs,
                            client=client,
                            spec=spec,
                            session_factory=session_factory,
                            totals=totals,
                            failure_path=failure_path,
                        )
                        batch_docs.clear()
                        checkpoint_path.write_text(
                            json.dumps({"run_id": run_id, "collection": cname, **totals}, indent=2),
                            encoding="utf-8",
                        )
                if batch_docs:
                    await _process_embed_batch(
                        batch_docs=batch_docs,
                        client=client,
                        spec=spec,
                        session_factory=session_factory,
                        totals=totals,
                        failure_path=failure_path,
                    )
                    batch_docs.clear()
    finally:
        await client.close()

    elapsed = round(time.perf_counter() - t0, 2)
    async with session_factory() as db:
        await db.execute(
            text(
                """
                UPDATE public.case_memory_ingestion_runs
                SET status = 'COMPLETED',
                    embedded_documents = :succ,
                    failed_documents = :fail,
                    skipped_documents = :skip,
                    updated_at = NOW()
                WHERE run_id = :run_id
                """
            ),
            {
                "run_id": run_id,
                "succ": totals["succeeded"],
                "fail": totals["failed"],
                "skip": totals["skipped_existing"],
            },
        )
        await db.commit()

    summary = {
        "run_id": run_id,
        "embedding_model": spec.model_name,
        "embedding_version": spec.model_version,
        "embedding_dimension": spec.dimension,
        "elapsed_seconds": elapsed,
        **totals,
    }
    (export_dir / "ingestion_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


async def _process_embed_batch(
    *,
    batch_docs: list[dict[str, Any]],
    client: OllamaEmbedClient,
    spec: EmbeddingModelSpec,
    session_factory: async_sessionmaker[AsyncSession],
    totals: dict[str, int],
    failure_path: Path,
) -> None:
    texts = [d["sanitized_embedding_text"] for d in batch_docs]
    try:
        vectors = await client.embed_batch(texts, is_query=False, expected_dim=spec.dimension)
    except Exception as exc:
        # Fallback to per-record retry so one bad text never drops a whole batch
        totals["retried"] += len(batch_docs)
        vectors = []
        valid_docs: list[dict[str, Any]] = []
        for d in batch_docs:
            try:
                v = await client.embed_batch([d["sanitized_embedding_text"]], is_query=False, expected_dim=spec.dimension)
                vectors.append(v[0])
                valid_docs.append(d)
            except Exception as rec_exc:
                totals["failed"] += 1
                with failure_path.open("a", encoding="utf-8") as ff:
                    ff.write(json.dumps({"document_id": d["document_id"], "error": str(rec_exc)}) + "\n")
        batch_docs = valid_docs
        if not batch_docs:
            return

    doc_rows = [
        {
            "document_id": doc["document_id"],
            "collection_name": doc["collection_name"],
            "record_ids": doc["record_ids"],
            "source_dataset": doc["source_dataset"],
            "source_type": doc["source_type"],
            "language": doc["language"],
            "original_language": doc["original_language"],
            "cipher_domain": doc["cipher_domain"],
            "cipher_category": doc["cipher_category"],
            "cipher_subcategory": doc["cipher_subcategory"],
            "original_domain_id": doc["original_domain_id"],
            "original_group_id": doc["original_group_id"],
            "original_subgroup_id": doc["original_subgroup_id"],
            "workspace_id": doc["workspace_id"],
            "context_tags": doc["context_tags"],
            "sensitivity_flags": doc["sensitivity_flags"],
            "access_scope": doc["access_scope"],
            "source_split": doc["source_split"],
            "original_split": doc["original_split"],
            "is_holdout": doc["is_holdout"],
            "is_auxiliary": doc["is_auxiliary"],
            "is_negative_eval": doc["is_negative_eval"],
            "source_label": doc["source_label"],
            "domain_attributes_json": doc["domain_attributes"],
            "redactions_applied_json": doc["redactions_applied"],
            "sanitized_embedding_text": doc["sanitized_embedding_text"],
            "text_hash": doc["text_hash"],
            "embedding_model": spec.model_name,
            "embedding_version": spec.model_version,
            "embedding_dimension": spec.dimension,
            "ingestion_version": INGESTION_VERSION,
        }
        for doc in batch_docs
    ]
    emb_rows = [
        {
            "document_id": doc["document_id"],
            "collection_name": doc["collection_name"],
            "cipher_domain": doc["cipher_domain"],
            "access_scope": doc["access_scope"],
            "is_holdout": doc["is_holdout"],
            "is_negative_eval": doc["is_negative_eval"],
            "embedding_model": spec.model_name,
            "embedding_version": spec.model_version,
            "embedding_dimension": spec.dimension,
            "embedding": format_pgvector(vec),
        }
        for doc, vec in zip(batch_docs, vectors)
    ]

    docs_json = json.dumps(doc_rows, ensure_ascii=False)
    embs_json = json.dumps(emb_rows, ensure_ascii=False)

    last_db_exc: Exception | None = None
    for db_attempt in range(3):
        try:
            async with session_factory() as db:
                await db.execute(
                    text(
                        """
                        INSERT INTO public.case_memory_documents (
                            document_id, collection_name, record_ids, source_dataset, source_type,
                            language, original_language, cipher_domain, cipher_category, cipher_subcategory,
                            original_domain_id, original_group_id, original_subgroup_id, workspace_id,
                            context_tags, sensitivity_flags, access_scope, source_split, original_split,
                            is_holdout, is_auxiliary, is_negative_eval, source_label, domain_attributes_json,
                            redactions_applied_json, sanitized_embedding_text, text_hash,
                            embedding_model, embedding_version, embedding_dimension, ingestion_version
                        )
                        SELECT
                            x.document_id, x.collection_name, x.record_ids, x.source_dataset, x.source_type,
                            x.language, x.original_language, x.cipher_domain, x.cipher_category, x.cipher_subcategory,
                            x.original_domain_id, x.original_group_id, x.original_subgroup_id, x.workspace_id,
                            x.context_tags, x.sensitivity_flags, x.access_scope, x.source_split, x.original_split,
                            x.is_holdout, x.is_auxiliary, x.is_negative_eval, x.source_label, x.domain_attributes_json,
                            x.redactions_applied_json, x.sanitized_embedding_text, x.text_hash,
                            x.embedding_model, x.embedding_version, x.embedding_dimension, x.ingestion_version
                        FROM jsonb_to_recordset(CAST(:docs_json AS jsonb)) AS x(
                            document_id varchar(128),
                            collection_name varchar(64),
                            record_ids jsonb,
                            source_dataset varchar(64),
                            source_type varchar(64),
                            language varchar(32),
                            original_language varchar(32),
                            cipher_domain varchar(64),
                            cipher_category varchar(128),
                            cipher_subcategory varchar(128),
                            original_domain_id varchar(64),
                            original_group_id varchar(128),
                            original_subgroup_id varchar(128),
                            workspace_id varchar(64),
                            context_tags jsonb,
                            sensitivity_flags jsonb,
                            access_scope varchar(64),
                            source_split varchar(32),
                            original_split varchar(32),
                            is_holdout boolean,
                            is_auxiliary boolean,
                            is_negative_eval boolean,
                            source_label varchar(64),
                            domain_attributes_json jsonb,
                            redactions_applied_json jsonb,
                            sanitized_embedding_text text,
                            text_hash varchar(64),
                            embedding_model varchar(128),
                            embedding_version varchar(128),
                            embedding_dimension integer,
                            ingestion_version varchar(32)
                        )
                        ON CONFLICT (document_id) DO NOTHING
                        """
                    ),
                    {"docs_json": docs_json},
                )
                await db.execute(
                    text(
                        """
                        INSERT INTO public.case_memory_embeddings (
                            document_id, collection_name, cipher_domain, access_scope,
                            is_holdout, is_negative_eval, embedding_model, embedding_version,
                            embedding_dimension, normalized, embedding
                        )
                        SELECT
                            x.document_id, x.collection_name, x.cipher_domain, x.access_scope,
                            x.is_holdout, x.is_negative_eval, x.embedding_model, x.embedding_version,
                            x.embedding_dimension, TRUE, CAST(x.embedding AS vector)
                        FROM jsonb_to_recordset(CAST(:embs_json AS jsonb)) AS x(
                            document_id varchar(128),
                            collection_name varchar(64),
                            cipher_domain varchar(64),
                            access_scope varchar(64),
                            is_holdout boolean,
                            is_negative_eval boolean,
                            embedding_model varchar(128),
                            embedding_version varchar(128),
                            embedding_dimension integer,
                            embedding text
                        )
                        ON CONFLICT (document_id) DO NOTHING
                        """
                    ),
                    {"embs_json": embs_json},
                )
                await db.commit()
            last_db_exc = None
            break
        except Exception as db_exc:
            last_db_exc = db_exc
            if db_attempt < 2:
                await asyncio.sleep(2.0 * (db_attempt + 1))
    if last_db_exc is not None:
        raise last_db_exc
    totals["succeeded"] += len(batch_docs)
