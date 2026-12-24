"""Focused regression tests for Phase 1 local-only storage and Case Memory SQLite adapter."""

from __future__ import annotations

import json
import sqlite3
import struct
import time
from pathlib import Path

import pytest

from app.case_memory.local_sqlite_retrieval import LocalSqliteCaseMemoryBackend
from app.storage.local_private import LocalPrivateStorage


@pytest.mark.asyncio
async def test_local_private_storage_lifecycle_and_traversal_protection(tmp_path: Path) -> None:
    storage = LocalPrivateStorage(base_dir=tmp_path / "private", signing_secret="test-secret-123")
    key = await storage.put_object("evidence/draft-1/ev-1/receipt.png", b"PNGDATA")
    assert await storage.get_object(key) == b"PNGDATA"

    url = storage.generate_signed_url(key, actor_id="officer-1", expires_in_seconds=60)
    assert url.startswith("local-private://")
    sig = url.split("sig=")[1]
    expires = int(url.split("expires=")[1].split("&")[0])
    assert storage.verify_signed_url(key, actor_id="officer-1", expires=expires, signature=sig)
    assert not storage.verify_signed_url(key, actor_id="other-actor", expires=expires, signature=sig)
    assert not storage.verify_signed_url(key, actor_id="officer-1", expires=int(time.time()) - 5, signature=sig)

    for bad_key in ["../escape.txt", "a/../../escape.txt", "/etc/passwd", "C:\\Windows\\win.ini", "a\x00b"]:
        with pytest.raises(ValueError):
            await storage.put_object(bad_key, b"bad")

    await storage.delete_object(key)
    with pytest.raises(FileNotFoundError):
        await storage.get_object(key)


def _create_mini_cm_db(db_path: Path) -> None:
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        """
        CREATE TABLE case_memory_documents (
            document_id TEXT PRIMARY KEY,
            collection_name TEXT NOT NULL,
            cipher_domain TEXT,
            cipher_category TEXT,
            cipher_subcategory TEXT,
            source_dataset TEXT NOT NULL,
            source_type TEXT,
            source_record_ids_json TEXT NOT NULL,
            is_negative_eval INTEGER NOT NULL DEFAULT 0,
            is_auxiliary INTEGER NOT NULL DEFAULT 0,
            access_scope TEXT NOT NULL,
            sensitivity_flags_json TEXT NOT NULL,
            content_hash TEXT NOT NULL,
            embedding_text TEXT NOT NULL,
            ingestion_version TEXT NOT NULL
        );
        """
    )
    conn.execute(
        """
        CREATE TABLE case_memory_embeddings (
            document_id TEXT PRIMARY KEY,
            model_name TEXT NOT NULL,
            model_digest TEXT NOT NULL,
            dimension INTEGER NOT NULL,
            l2_norm REAL NOT NULL,
            vector_f32 BLOB NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )
    docs = [
        ("d_fraud_pos", "cipher_online_fraud_memory", "ONLINE_FRAUD", 0, 0, "CIPHER_INTERNAL", [1.0, 0.0, 0.0, 0.0]),
        ("d_fraud_neg", "cipher_hinglish_benign_negative_eval", "ONLINE_FRAUD", 1, 1, "CIPHER_INTERNAL", [1.0, 0.0, 0.0, 0.0]),
        ("d_ws_rest", "cipher_women_safety_restricted_memory", "WOMEN_SAFETY", 0, 0, "RESTRICTED_WOMEN_SAFETY", [0.9, 0.1, 0.0, 0.0]),
    ]
    for doc_id, col, dom, is_neg, is_aux, scope, vec in docs:
        conn.execute(
            """
            INSERT INTO case_memory_documents VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """,
            (doc_id, col, dom, None, None, "test_ds", "complaint", json.dumps([doc_id]), is_neg, is_aux, scope, "[]", "h", "excerpt", "4.1.0"),
        )
        conn.execute(
            "INSERT INTO case_memory_embeddings VALUES (?,?,?,?,?,?,?)",
            (doc_id, "bge-m3:latest", "test-digest", 4, 1.0, struct.pack("<4f", *vec), "2026-01-01T00:00:00Z"),
        )
    conn.commit()
    conn.close()


def test_local_sqlite_case_memory_filters_scope_and_negative_eval(tmp_path: Path) -> None:
    db = tmp_path / "cm.sqlite3"
    _create_mini_cm_db(db)
    backend = LocalSqliteCaseMemoryBackend(db)

    res_fraud = backend.search(
        query_vector=[1.0, 0.0, 0.0, 0.0],
        collections=["cipher_online_fraud_memory", "cipher_hinglish_benign_negative_eval"],
        allowed_scopes=["CIPHER_INTERNAL"],
        model_name="bge-m3:latest",
        top_k=5,
    )
    assert [r["document_id"] for r in res_fraud] == ["d_fraud_pos"]

    res_ws = backend.search(
        query_vector=[1.0, 0.0, 0.0, 0.0],
        collections=["cipher_women_safety_restricted_memory"],
        allowed_scopes=["CIPHER_INTERNAL"],
        model_name="bge-m3:latest",
        top_k=5,
    )
    assert res_ws == []

    res_ws_auth = backend.search(
        query_vector=[1.0, 0.0, 0.0, 0.0],
        collections=["cipher_women_safety_restricted_memory"],
        allowed_scopes=["RESTRICTED_WOMEN_SAFETY"],
        model_name="bge-m3:latest",
        top_k=5,
    )
    assert [r["document_id"] for r in res_ws_auth] == ["d_ws_rest"]
