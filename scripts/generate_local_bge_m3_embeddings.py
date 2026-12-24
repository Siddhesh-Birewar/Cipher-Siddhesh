"""Resumable local-only BGE-M3 embedding generator for CIPHER Case Memory.

Reads the 5 canonical eligible JSONL exports from `phase4_exports/` (69,793 unique docs)
and stores L2-normalized 1,024-dim float32 vectors + aligned metadata **strictly locally**
under `D:\\CIPHER - Agentic AI\\local_case_memory\\` (zero writes to Supabase).

Resume behavior:
  - Writes partial batch shards under `local_case_memory/shards/<collection>/`.
  - When a collection finishes, concatenates its shards into `<collection>.npy` (float32, (N, 1024))
    and `<collection>_meta.jsonl`, then cleans that collection's temporary shards.
  - Safe to stop (Ctrl+C) and re-run anytime without losing completed batches.
"""

from __future__ import annotations

import json
import math
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

REPO_ROOT = Path(r"D:\CIPHER - Agentic AI")
EXPORT_DIR = REPO_ROOT / "Data" / "Data" / "real_world" / "v1" / "case_memory" / "phase4_exports"
OUT_DIR = REPO_ROOT / "local_case_memory"
OLLAMA_URL = "http://127.0.0.1:11434"
MODEL = "bge-m3:latest"
DIM = 1024
BATCH_SIZE = 32

COLLECTIONS = [
    "cipher_hinglish_benign_negative_eval",  # 110 (fast sanity check first)
    "cipher_hinglish_scam_positive_aux",     # 633
    "cipher_women_safety_restricted_memory", # 8,844
    "cipher_cybercrime_memory",              # 21,620
    "cipher_online_fraud_memory",            # 38,586
]


def _get_model_digest() -> str:
    with urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=10) as r:
        data = json.loads(r.read().decode("utf-8"))
    for m in data.get("models", []):
        if m.get("name") == MODEL or m.get("name", "").startswith("bge-m3"):
            return str(m.get("digest") or "")
    raise RuntimeError(f"Ollama model {MODEL} not found at {OLLAMA_URL}")


def _embed_batch(texts: list[str], retries: int = 3) -> np.ndarray:
    payload = json.dumps({"model": MODEL, "input": texts, "truncate": True}).encode("utf-8")
    last_err: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(
                f"{OLLAMA_URL}/api/embed",
                data=payload,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=180) as r:
                body = json.loads(r.read().decode("utf-8"))
            vecs = body["embeddings"]
            arr = np.asarray(vecs, dtype=np.float32)
            if arr.shape != (len(texts), DIM):
                raise RuntimeError(f"Unexpected embedding shape {arr.shape}, expected {(len(texts), DIM)}")
            # Exact L2 normalization
            norms = np.linalg.norm(arr, axis=1, keepdims=True)
            norms = np.where((norms > 0.0) & np.isfinite(norms), norms, 1.0)
            arr = arr / norms
            return arr
        except Exception as exc:
            last_err = exc
            wait = min(15, 2 * attempt)
            print(f"  [retry {attempt}/{retries}] {type(exc).__name__}: {exc}; sleeping {wait}s", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"Failed batch after {retries} retries: {last_err}")


def _load_unique_docs(collection: str) -> list[dict[str, Any]]:
    path = EXPORT_DIR / f"{collection}.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"Missing export file: {path}")
    seen: set[str] = set()
    docs: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            d = json.loads(line)
            doc_id = str(d.get("document_id") or "")
            if not doc_id or doc_id in seen:
                continue
            seen.add(doc_id)
            docs.append(d)
    return docs


def _meta_row(d: dict[str, Any]) -> dict[str, Any]:
    return {
        "document_id": d.get("document_id"),
        "collection_name": d.get("collection_name"),
        "cipher_domain": d.get("cipher_domain"),
        "cipher_category": d.get("cipher_category"),
        "cipher_subcategory": d.get("cipher_subcategory"),
        "source_dataset": d.get("source_dataset"),
        "access_scope": d.get("access_scope"),
        "is_holdout": bool(d.get("is_holdout")),
        "is_auxiliary": bool(d.get("is_auxiliary")),
        "is_negative_eval": bool(d.get("is_negative_eval")),
        "text_hash": d.get("text_hash"),
        "language": d.get("language"),
        "ingestion_version": d.get("ingestion_version"),
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    shards_root = OUT_DIR / "shards"
    shards_root.mkdir(parents=True, exist_ok=True)

    digest = _get_model_digest()
    print(f"Starting local BGE-M3 generation | model={MODEL} | digest={digest} | out={OUT_DIR}", flush=True)
    t_all = time.monotonic()

    manifest: dict[str, Any] = {
        "embedding_model": "bge-m3",
        "ollama_tag": MODEL,
        "ollama_digest": digest,
        "embedding_dimension": DIM,
        "normalized": True,
        "dtype": "float32",
        "storage": "local_npy_plus_meta_jsonl",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "collections": {},
    }

    total_docs = 0
    for col in COLLECTIONS:
        final_npy = OUT_DIR / f"{col}.npy"
        final_meta = OUT_DIR / f"{col}_meta.jsonl"
        docs = _load_unique_docs(col)
        n = len(docs)
        total_docs += n

        if final_npy.exists() and final_meta.exists():
            arr = np.load(final_npy, mmap_mode="r")
            if arr.shape == (n, DIM):
                print(f"[SKIP COMPLETE] {col}: {n} docs already saved at {final_npy.name}", flush=True)
                manifest["collections"][col] = {"rows": n, "npy": final_npy.name, "meta": final_meta.name, "bytes": final_npy.stat().st_size}
                continue

        col_shard_dir = shards_root / col
        col_shard_dir.mkdir(parents=True, exist_ok=True)
        num_batches = math.ceil(n / BATCH_SIZE)
        t_col = time.monotonic()
        print(f"[START] {col}: {n} docs in {num_batches} batches", flush=True)

        shard_paths: list[Path] = []
        for b_idx in range(num_batches):
            s = b_idx * BATCH_SIZE
            e = min(s + BATCH_SIZE, n)
            shard_file = col_shard_dir / f"b_{b_idx:05d}.npy"
            shard_paths.append(shard_file)
            if shard_file.exists():
                continue
            texts = [str(d.get("sanitized_embedding_text") or "").strip() or "empty" for d in docs[s:e]]
            vecs = _embed_batch(texts)
            tmp = shard_file.with_suffix(".tmp.npy")
            np.save(tmp, vecs)
            tmp.replace(shard_file)

            if (b_idx + 1) % 25 == 0 or (b_idx + 1) == num_batches:
                elapsed = time.monotonic() - t_col
                done_docs = e
                rate = done_docs / max(elapsed, 0.001)
                print(f"  [{col}] {done_docs}/{n} ({100.0*done_docs/n:.1f}%) | {rate:.1f} docs/s | elapsed={elapsed:.1f}s", flush=True)

        # Merge shards -> single float32 (N, 1024) .npy
        merged = np.concatenate([np.load(sp) for sp in shard_paths], axis=0).astype(np.float32, copy=False)
        assert merged.shape == (n, DIM), f"Shape mismatch for {col}: {merged.shape} != {(n, DIM)}"
        np.save(final_npy, merged)

        with final_meta.open("w", encoding="utf-8") as mf:
            for d in docs:
                mf.write(json.dumps(_meta_row(d), ensure_ascii=False) + "\n")

        # Cleanup temp shards for this completed collection
        for sp in shard_paths:
            sp.unlink(missing_ok=True)
        try:
            col_shard_dir.rmdir()
        except OSError:
            pass

        manifest["collections"][col] = {
            "rows": n,
            "npy": final_npy.name,
            "meta": final_meta.name,
            "bytes": final_npy.stat().st_size,
            "elapsed_seconds": round(time.monotonic() - t_col, 2),
        }
        (OUT_DIR / "manifest_local_embeddings.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        print(f"[DONE] {col}: saved {final_npy.name} ({final_npy.stat().st_size / (1024*1024):.2f} MB)", flush=True)

    manifest["total_rows"] = total_docs
    manifest["total_elapsed_seconds"] = round(time.monotonic() - t_all, 2)
    manifest["completed_at"] = datetime.now(timezone.utc).isoformat()
    (OUT_DIR / "manifest_local_embeddings.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nALL DONE: {total_docs} local BGE-M3 embeddings saved in {manifest['total_elapsed_seconds']}s at {OUT_DIR}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
