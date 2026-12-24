# CIPHER Case Memory Embedding Preparation

This package prepares `case_memory_corpus.parquet` into separate JSONL files for vector-embedding ingestion. It does **not** generate embeddings and does not modify the source Parquet.

## Why JSONL?

Each JSONL line contains:

- `id`: stable source record ID
- `embedding_text`: text to pass to the embedding model
- `metadata`: filterable source provenance, CIPHER workspace mapping, labels, sensitivity flags, split information, and access scope

This format can be ingested by a custom Ollama + PostgreSQL/pgvector pipeline, LangChain, LlamaIndex, or another vector store adapter.

## Files generated

- `cybercrime_index.jsonl` — eligible Cybercrime records
- `online_fraud_index.jsonl` — eligible Online Fraud records mapped from the source financial-fraud group
- `hinglish_scam_positive_supplement.jsonl` — synthetic positive scam-call examples; keep distinguishable from real complaint records
- `hinglish_benign_negative_eval.jsonl` — benign examples; keep out of positive fraud-precedent retrieval
- `evaluation_holdout.jsonl` — validation/test/original-test records; do not put into the default retrieval index when evaluating retrieval quality
- `women_safety_restricted.jsonl` — generated only when explicitly enabled; must remain in a restricted collection
- `unmapped_review.jsonl` — records that cannot be mapped confidently
- `manifest.json` — counts, policies, and export metadata

## Run on Windows

Activate the project's virtual environment and ensure `pyarrow` is installed:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install pyarrow
```

Run the preparation script (adjust paths to the actual repository locations):

```powershell
python .\prepare_case_memory_embeddings.py `
  --input "D:\CIPHER - Agentic AI\Data\Data\real_world\v1\case_memory\case_memory_corpus.parquet" `
  --output-dir "D:\CIPHER - Agentic AI\Data\Data\real_world\v1\case_memory\embedding_exports"
```

To additionally export the SafeCity Women Safety records, use the explicit opt-in flag:

```powershell
python .\prepare_case_memory_embeddings.py `
  --input "D:\CIPHER - Agentic AI\Data\Data\real_world\v1\case_memory\case_memory_corpus.parquet" `
  --output-dir "D:\CIPHER - Agentic AI\Data\Data\real_world\v1\case_memory\embedding_exports" `
  --include-restricted-women-safety
```

Do not put `women_safety_restricted.jsonl` into a general-purpose vector collection. Apply access controls at retrieval time as well as ingestion time.

## Recommended embedding payload

Read each line and send only `embedding_text` to the embedding model. Store the returned vector together with the complete `metadata` object. Do not embed IDs, sensitivity flags, split names, or internal audit fields as natural-language content.

## Important handling rules

1. The raw Parquet remains the immutable source of truth.
2. Original source labels are preserved; CIPHER workspace mappings are additive and explicitly marked.
3. `ONLINE_FINANCIAL_FRAUD` is mapped to CIPHER `ONLINE_FRAUD`.
4. `safecity_multilabel` is mapped to a separate restricted `WOMEN_SAFETY` collection.
5. Hinglish `label=1` examples are a synthetic positive supplement. `label=0` examples are exported separately as benign negatives.
6. Validation/test and upstream `original_split=test` rows are exported separately, not placed into the default index files.
7. Cybercrime records with Women Safety context tags are flagged for domain-access review; do not automatically duplicate them into the Women Safety collection.
8. No dedicated Child Safety corpus is created because the source file does not contain a verified Child Safety collection.
9. Basic regex redaction covers common emails, UPI handles, URLs, Indian mobile numbers, and Aadhaar-like identifiers. It is **not** comprehensive PII detection. Review source data and apply stronger privacy filtering before production embedding.
10. This corpus contains complaint narratives and labels, not a complete resolution-history database. It cannot by itself support reliable SLA-duration prediction or resolution-precedent claims.

## Suggested indexing policy

- Index `cybercrime_index.jsonl` into a Cybercrime collection.
- Index `online_fraud_index.jsonl` into an Online Fraud collection.
- Keep `hinglish_scam_positive_supplement.jsonl` as a separately labelled supplemental collection or apply an explicit source-type filter.
- Keep `women_safety_restricted.jsonl` isolated with strict access policies and only after authorized review.
- Keep `evaluation_holdout.jsonl` out of the default retrieval index during evaluation.
- Keep `hinglish_benign_negative_eval.jsonl` out of positive fraud precedent retrieval.

The script intentionally does not merge grievances, invent missing categories, or claim that a semantically similar record is a duplicate incident.
