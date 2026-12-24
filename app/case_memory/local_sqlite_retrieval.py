"""Local SQLite + NumPy Case Memory vector retrieval backend (zero Supabase, zero remote DB).

Enforces strict collection, access_scope, and negative-eval SQL filtering BEFORE scoring.
"""

from __future__ import annotations

import json
import sqlite3
import struct
from pathlib import Path
from typing import Any

import numpy as np


def _unpack_f32(blob: bytes, dim: int) -> np.ndarray:
    arr = np.frombuffer(blob, dtype=np.float32)
    if arr.shape[0] != dim:
        return np.array(struct.unpack(f"<{dim}f", blob), dtype=np.float32)
    return arr


class LocalSqliteCaseMemoryBackend:
    """Read-only local vector + metadata backend backed by case_memory_local.sqlite3."""

    def __init__(self, db_path: str | Path) -> None:
        self._db_path = Path(db_path).resolve()

    @property
    def db_path(self) -> Path:
        return self._db_path

    def exists(self) -> bool:
        return self._db_path.is_file()

    def search(
        self,
        *,
        query_vector: list[float],
        collections: list[str],
        allowed_scopes: list[str],
        model_name: str,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        if not self._db_path.is_file():
            raise FileNotFoundError(
                f"Local Case Memory SQLite DB not found at {self._db_path}."
            )
        if not collections or not allowed_scopes:
            return []

        q = np.asarray(query_vector, dtype=np.float32)
        q_norm = float(np.linalg.norm(q))
        if q_norm <= 0.0:
            return []
        q = q / q_norm

        col_placeholders = ",".join("?" for _ in collections)
        scope_placeholders = ",".join("?" for _ in allowed_scopes)

        conn = sqlite3.connect(f"file:{self._db_path}?mode=ro", uri=True)
        try:
            doc_cols = {r[1] for r in conn.execute("PRAGMA table_info(case_memory_documents)").fetchall()}
            emb_cols = {r[1] for r in conn.execute("PRAGMA table_info(case_memory_embeddings)").fetchall()}
            rec_col = "record_ids_json" if "record_ids_json" in doc_cols else "source_record_ids_json"
            txt_col = "sanitized_embedding_text" if "sanitized_embedding_text" in doc_cols else "embedding_text"
            dim_col = "embedding_dimension" if "embedding_dimension" in emb_cols else "dimension"
            vec_col = "embedding_f32" if "embedding_f32" in emb_cols else "vector_f32"
            mod_col = "embedding_model" if "embedding_model" in emb_cols else "model_name"
            lang_expr = "d.language" if "language" in doc_cols else "'unknown'"
            orig_dom_expr = "d.original_domain_id" if "original_domain_id" in doc_cols else "NULL"
            orig_sub_expr = "d.original_subgroup_id" if "original_subgroup_id" in doc_cols else "NULL"

            base_model = model_name.split(":", 1)[0]
            model_candidates = list(dict.fromkeys([model_name, base_model, f"{base_model}:latest"]))
            mod_placeholders = ",".join("?" for _ in model_candidates)

            sql = f"""
                SELECT
                    d.document_id,
                    d.{rec_col},
                    d.collection_name,
                    d.cipher_domain,
                    d.cipher_category,
                    d.cipher_subcategory,
                    d.access_scope,
                    d.source_dataset,
                    d.source_type,
                    d.sensitivity_flags_json,
                    d.is_auxiliary,
                    d.{txt_col},
                    e.{dim_col},
                    e.{vec_col},
                    {lang_expr},
                    {orig_dom_expr},
                    {orig_sub_expr}
                FROM case_memory_documents d
                JOIN case_memory_embeddings e ON e.document_id = d.document_id
                WHERE d.collection_name IN ({col_placeholders})
                  AND d.access_scope IN ({scope_placeholders})
                  AND d.is_negative_eval = 0
                  AND e.{mod_col} IN ({mod_placeholders})
            """
            params: list[Any] = [*collections, *allowed_scopes, *model_candidates]
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()

        if not rows:
            return []

        expected_dim = int(q.shape[0])
        valid_rows: list[tuple[Any, ...]] = []
        valid_blobs: list[bytes] = []
        for row in rows:
            if int(row[12]) != expected_dim:
                continue
            blob = row[13]
            if not blob or len(blob) != expected_dim * 4:
                continue
            valid_rows.append(row)
            valid_blobs.append(blob)

        if not valid_rows:
            return []

        # Vectorized cosine similarity over L2-normalized float32 embeddings
        mat = np.frombuffer(b"".join(valid_blobs), dtype=np.float32).reshape(len(valid_rows), expected_dim)
        sims = mat @ q
        limit = max(1, min(int(top_k), 20))
        top_idx = np.argpartition(sims, -min(limit, len(sims)))[-min(limit, len(sims)):]
        top_idx = top_idx[np.argsort(sims[top_idx])[::-1]]

        results: list[dict[str, Any]] = []
        for idx in top_idx:
            row = valid_rows[int(idx)]
            sim = float(sims[int(idx)])
            results.append(
                {
                    "document_id": row[0],
                    "record_ids": json.loads(row[1] or "[]"),
                    "collection_name": row[2],
                    "cipher_domain": row[3],
                    "cipher_category": row[4],
                    "cipher_subcategory": row[5],
                    "original_domain_id": row[15],
                    "original_subgroup_id": row[16],
                    "access_scope": row[6],
                    "source_dataset": row[7],
                    "source_type": row[8],
                    "source_language": str(row[14] or "unknown"),
                    "sensitivity_flags": json.loads(row[9] or "[]"),
                    "is_auxiliary": bool(row[10]),
                    "sanitized_embedding_text": row[11],
                    "similarity": round(sim, 4),
                }
            )
        return results
