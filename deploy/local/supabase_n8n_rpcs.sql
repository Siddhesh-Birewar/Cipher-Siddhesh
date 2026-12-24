-- CIPHER Phase 2.15 Atomic Supabase RPC Functions for Local n8n Backend
-- Additive SECURITY DEFINER functions with fixed search_path and restricted grants.
-- Operates strictly on existing tables from migrations 0001..0013 (no new tables).

-- 1. Atomic Evidence Extraction Job Claiming (Workflow 04)
CREATE OR REPLACE FUNCTION public.cipher_claim_pending_evidence_job(
    p_worker_id text,
    p_max_attempts integer DEFAULT 3
)
RETURNS SETOF public.evidence_extractions
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_id text;
BEGIN
    SELECT extraction_id INTO v_id
    FROM public.evidence_extractions
    WHERE processing_status IN ('PENDING', 'QUEUED')
      AND attempt_count < p_max_attempts
    ORDER BY created_at ASC
    FOR UPDATE SKIP LOCKED
    LIMIT 1;

    IF v_id IS NULL THEN
        RETURN;
    END IF;

    RETURN QUERY
    UPDATE public.evidence_extractions
    SET processing_status = 'PROCESSING',
        attempt_count = attempt_count + 1,
        started_at = COALESCE(started_at, NOW()),
        updated_at = NOW()
    WHERE extraction_id = v_id
    RETURNING *;
END;
$$;

-- 2. Atomic Processing Failure Claiming for Bounded Retry (Workflow 06)
CREATE OR REPLACE FUNCTION public.cipher_claim_due_failure(
    p_worker_id text
)
RETURNS SETOF public.processing_failures
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_id text;
BEGIN
    SELECT failure_id INTO v_id
    FROM public.processing_failures
    WHERE state = 'RETRY_SCHEDULED'
      AND (next_retry_at IS NULL OR next_retry_at <= NOW())
      AND attempt_count < max_attempts
    ORDER BY next_retry_at ASC NULLS FIRST, first_failure_at ASC
    FOR UPDATE SKIP LOCKED
    LIMIT 1;

    IF v_id IS NULL THEN
        RETURN;
    END IF;

    RETURN QUERY
    UPDATE public.processing_failures
    SET state = 'RETRYING',
        attempt_count = attempt_count + 1,
        last_failure_at = NOW(),
        worker_id = p_worker_id,
        updated_at = NOW()
    WHERE failure_id = v_id
    RETURNING *;
END;
$$;

-- 3. Atomic Citizen Confirmation & Official Grievance Registration (Workflow 01/02/03)
CREATE OR REPLACE FUNCTION public.cipher_register_grievance_atomic(
    p_draft_id text,
    p_expected_version integer,
    p_snapshot_digest text,
    p_actor_ref text,
    p_challenge_id text DEFAULT NULL
)
RETURNS jsonb
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_draft public.grievance_drafts%ROWTYPE;
    v_conv public.conversations%ROWTYPE;
    v_existing_grievance_id text;
    v_new_grievance_id text;
BEGIN
    SELECT * INTO v_draft
    FROM public.grievance_drafts
    WHERE draft_id = p_draft_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Draft not found: %', p_draft_id;
    END IF;

    -- Idempotent check: return existing official grievance if already registered
    SELECT grievance_id INTO v_existing_grievance_id
    FROM public.grievances
    WHERE draft_id = p_draft_id
    LIMIT 1;

    IF v_existing_grievance_id IS NOT NULL THEN
        RETURN jsonb_build_object(
            'success', true,
            'already_registered', true,
            'grievance_id', v_existing_grievance_id,
            'draft_id', p_draft_id,
            'draft_version', v_draft.draft_version
        );
    END IF;

    IF v_draft.draft_version <> p_expected_version THEN
        RAISE EXCEPTION 'Draft version mismatch (expected %, actual %)', p_expected_version, v_draft.draft_version;
    END IF;

    IF p_challenge_id IS NOT NULL THEN
        UPDATE public.grievance_confirmation_challenges
        SET status = 'CONSUMED',
            consumed_at = NOW()
        WHERE challenge_id = p_challenge_id
          AND draft_id = p_draft_id
          AND draft_version = p_expected_version
          AND snapshot_digest = p_snapshot_digest
          AND status = 'ACTIVE'
          AND expires_at > NOW();

        IF NOT FOUND THEN
            RAISE EXCEPTION 'Invalid, expired, or already consumed confirmation challenge.';
        END IF;
    END IF;

    SELECT * INTO v_conv
    FROM public.conversations
    WHERE conversation_id = v_draft.conversation_id
    FOR UPDATE;

    v_new_grievance_id := 'CIPHER-' || TO_CHAR(NOW() AT TIME ZONE 'UTC', 'YYYYMMDD') || '-' || UPPER(SUBSTRING(REPLACE(gen_random_uuid()::text, '-', ''), 1, 6));

    INSERT INTO public.grievances (
        grievance_id,
        draft_id,
        conversation_id,
        status,
        citizen_name,
        citizen_email,
        email_verification_status,
        category,
        human_review_required,
        sensitivity_flag,
        location,
        description,
        language,
        original_text,
        normalized_text,
        provenance_json,
        evidence_ids_json,
        created_at,
        originating_channel,
        originating_chat_id
    ) VALUES (
        v_new_grievance_id,
        p_draft_id,
        v_draft.conversation_id,
        'registered',
        v_conv.citizen_name,
        v_conv.citizen_email,
        COALESCE(v_conv.email_verification_status, 'unverified'),
        COALESCE(NULLIF(v_conv.domain_code, ''), 'general_grievance'),
        false,
        false,
        'Unspecified',
        COALESCE(NULLIF(v_draft.normalized_complaint_text, ''), NULLIF(v_draft.original_complaint_text, ''), 'Citizen grievance'),
        COALESCE(v_conv.preferred_language, 'English'),
        COALESCE(v_draft.original_complaint_text, ''),
        COALESCE(NULLIF(v_draft.normalized_complaint_text, ''), v_draft.original_complaint_text, ''),
        COALESCE(v_draft.structured_grievance_json, '{}'),
        COALESCE(v_draft.evidence_references_json, '[]'),
        NOW(),
        COALESCE(v_conv.channel, 'web_portal'),
        COALESCE(v_conv.external_chat_id, p_actor_ref)
    );

    UPDATE public.grievance_drafts
    SET processing_status = 'CONFIRMED',
        citizen_confirmation_status = 'CONFIRMED',
        updated_at = NOW()
    WHERE draft_id = p_draft_id;

    UPDATE public.conversations
    SET draft_status = 'SUBMITTED',
        session_state = 'SUBMITTED',
        grievance_id = v_new_grievance_id,
        updated_at = NOW()
    WHERE conversation_id = v_draft.conversation_id;

    INSERT INTO public.audit_events (
        event_type,
        conversation_id,
        grievance_id,
        actor_ref,
        details_json,
        created_at
    ) VALUES (
        'grievance_officially_registered',
        v_draft.conversation_id,
        v_new_grievance_id,
        p_actor_ref,
        jsonb_build_object('draft_id', p_draft_id, 'draft_version', v_draft.draft_version, 'snapshot_digest', p_snapshot_digest)::text,
        NOW()
    );

    RETURN jsonb_build_object(
        'success', true,
        'already_registered', false,
        'grievance_id', v_new_grievance_id,
        'draft_id', p_draft_id,
        'draft_version', v_draft.draft_version
    );
END;
$$;

-- 4. Mode-Isolated Evidence Job Claiming with Processing Lease (Workflow 04 Online vs Local Queue)
CREATE OR REPLACE FUNCTION public.cipher_claim_pending_evidence_job_by_mode(
    p_worker_id text,
    p_processing_mode text DEFAULT 'online',
    p_max_attempts integer DEFAULT 3,
    p_lease_seconds integer DEFAULT 180
)
RETURNS SETOF public.evidence_extractions
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_id text;
    v_mode text;
BEGIN
    v_mode := CASE WHEN LOWER(COALESCE(p_processing_mode, 'online')) = 'local' THEN 'local' ELSE 'online' END;

    SELECT extraction_id INTO v_id
    FROM public.evidence_extractions
    WHERE processing_mode = v_mode
      AND (
          processing_status IN ('PENDING', 'QUEUED', 'FAILED_RETRYABLE')
          OR (processing_status = 'PROCESSING' AND lease_expires_at IS NOT NULL AND lease_expires_at < NOW())
      )
      AND attempt_count < p_max_attempts
    ORDER BY created_at ASC
    FOR UPDATE SKIP LOCKED
    LIMIT 1;

    IF v_id IS NULL THEN
        RETURN;
    END IF;

    RETURN QUERY
    UPDATE public.evidence_extractions
    SET processing_status = 'PROCESSING',
        artifact_status = 'PROCESSING',
        worker_id = p_worker_id,
        attempt_count = attempt_count + 1,
        started_at = COALESCE(started_at, NOW()),
        lease_expires_at = NOW() + make_interval(secs => GREATEST(30, LEAST(900, p_lease_seconds))),
        updated_at = NOW()
    WHERE extraction_id = v_id
    RETURNING *;
END;
$$;

-- 5. Session Concurrency Lock Acquire / Release (Workflow 00)
CREATE OR REPLACE FUNCTION public.cipher_acquire_session_lock(
    p_conversation_id text,
    p_lock_token text,
    p_lease_seconds integer DEFAULT 45
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_updated integer;
BEGIN
    UPDATE public.conversations
    SET session_lock_token = p_lock_token,
        session_lock_expires_at = NOW() + make_interval(secs => GREATEST(5, LEAST(300, p_lease_seconds))),
        updated_at = NOW()
    WHERE conversation_id = p_conversation_id
      AND (
          session_lock_token IS NULL
          OR session_lock_token = p_lock_token
          OR session_lock_expires_at IS NULL
          OR session_lock_expires_at < NOW()
      );
    GET DIAGNOSTICS v_updated = ROW_COUNT;
    RETURN v_updated = 1;
END;
$$;

CREATE OR REPLACE FUNCTION public.cipher_release_session_lock(
    p_conversation_id text,
    p_lock_token text
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_updated integer;
BEGIN
    UPDATE public.conversations
    SET session_lock_token = NULL,
        session_lock_expires_at = NULL,
        updated_at = NOW()
    WHERE conversation_id = p_conversation_id
      AND session_lock_token = p_lock_token;
    GET DIAGNOSTICS v_updated = ROW_COUNT;
    RETURN v_updated = 1;
END;
$$;

-- 6. Atomic Delivery Outbox Claiming (Workflow 06 Notification Retries Without Re-Registration)
CREATE OR REPLACE FUNCTION public.cipher_claim_due_outbox(
    p_worker_id text,
    p_max_attempts integer DEFAULT 5
)
RETURNS SETOF public.delivery_outbox
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_id text;
BEGIN
    SELECT outbox_id INTO v_id
    FROM public.delivery_outbox
    WHERE status IN ('PENDING', 'FAILED_RETRYABLE')
      AND attempts < p_max_attempts
    ORDER BY created_at ASC
    FOR UPDATE SKIP LOCKED
    LIMIT 1;

    IF v_id IS NULL THEN
        RETURN;
    END IF;

    RETURN QUERY
    UPDATE public.delivery_outbox
    SET status = 'DISPATCHING',
        attempts = attempts + 1
    WHERE outbox_id = v_id
    RETURNING *;
END;
$$;

-- Restrict execution exclusively to service_role / postgres (deny anon and authenticated)
REVOKE ALL ON FUNCTION public.cipher_claim_pending_evidence_job(text, integer) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.cipher_claim_pending_evidence_job_by_mode(text, text, integer, integer) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.cipher_claim_due_failure(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.cipher_register_grievance_atomic(text, integer, text, text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.cipher_acquire_session_lock(text, text, integer) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.cipher_release_session_lock(text, text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.cipher_claim_due_outbox(text, integer) FROM PUBLIC;

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'service_role') THEN
        GRANT EXECUTE ON FUNCTION public.cipher_claim_pending_evidence_job(text, integer) TO service_role;
        GRANT EXECUTE ON FUNCTION public.cipher_claim_pending_evidence_job_by_mode(text, text, integer, integer) TO service_role;
        GRANT EXECUTE ON FUNCTION public.cipher_claim_due_failure(text) TO service_role;
        GRANT EXECUTE ON FUNCTION public.cipher_register_grievance_atomic(text, integer, text, text, text) TO service_role;
        GRANT EXECUTE ON FUNCTION public.cipher_acquire_session_lock(text, text, integer) TO service_role;
        GRANT EXECUTE ON FUNCTION public.cipher_release_session_lock(text, text) TO service_role;
        GRANT EXECUTE ON FUNCTION public.cipher_claim_due_outbox(text, integer) TO service_role;
    END IF;
END
$$;
