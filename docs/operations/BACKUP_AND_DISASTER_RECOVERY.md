# CIPHER Backup & Disaster Recovery Runbook (Phase 2.13)

## 1. Verified Pre-Migration Backup (2026-12-09)
- **Production DB Backup:** Exported all 19 `public` tables from `db.dzrbdwvvkeddxljbltzm.supabase.co` prior to applying migrations `0011`–`0013` into `C:\Users\Shubham\.cipher_backups\phase_2_13\supabase_pre_0011_backup.json`.
- **Restore Verification:** Verified reading and restoring all 19 tables into a disposable local SQLite database (`restore_verify.db`) before running `alembic upgrade head`.
- **Config & n8n Backups:** `.env.pre_p213.bak`, `n8n_database.sqlite.bak`, and `cipher_n8n_staging.db.bak` archived in `C:\Users\Shubham\.cipher_backups\phase_2_13\`.
- **Credential-Free Workflow Archive:** Exported to `docs/integrations/n8n/workflows/archive_staging/`.

## 2. Production Backup Policy & Restore Procedure
- Enable automated daily Supabase backups and Point-in-Time Recovery (PITR) on project `dzrbdwvvkeddxljbltzm`, plus object versioning on private bucket `cipher-evidence`.
- Never restore a backup over live production without an isolated staging/recovery check first:
  1. Restore snapshot to isolated PostgreSQL target.
  2. Verify `alembic current` equals `0013_confirmation_registration`.
  3. Verify `EvidenceRecord.sha256_hash` integrity against private storage objects.
  4. Verify `grievances`, `audit_events`, `grievance_draft_revisions`, and `n8n_replay_nonces` integrity before switching traffic.
