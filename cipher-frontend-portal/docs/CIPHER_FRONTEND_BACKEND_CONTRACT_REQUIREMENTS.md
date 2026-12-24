# CIPHER — Frontend-to-Backend Contract Requirements
## Stage V Integration Handoff Document

**Status:** Conceptual Integration Requirements (Zero Backend Contracts Verified in Frontend Repo)  
**Target Consumer:** `src/citizen/services/*` (`01 — CIPHER Application API`, `00 — CIPHER Core Grievance Processor`, `04 — CIPHER Evidence Processing`, and external intake workflows `02`, `03`, `05`)  
**Important Boundary:** This document specifies what information, authority semantics, error models, and security guarantees the Citizen Portal frontend needs from the backend team. It does **not** define or assume finalized backend URLs, HTTP methods, or wire schemas, and must **not** be treated as an approved contract.

---

## Global Cross-Cutting Requirements

1. **Base URL & CORS:** Confirm the public `VITE_*` base URL configuration (if separate origin from frontend), TLS requirements, and allowed CORS origins/credentials policy.
2. **Standard Error Envelope:** All endpoints should return machine-readable error codes, safe citizen-displayable messages (localized or key-mapped), retryability indicators, and request correlation IDs — never raw stack traces or internal infrastructure details.
3. **Privileged Secret Isolation:** Any n8n webhook credentials, internal API keys, LLM provider tokens, or signing secrets must remain strictly server-side behind a backend-mediated API gateway (`01 — CIPHER Application API`). **Zero** privileged secrets may be placed in `VITE_*` browser environment variables.
4. **Citizen Ownership & Redaction:** All citizen-facing case, timeline, notification, and communication endpoints must enforce server-side ownership checks and strip `OFFICER_ONLY` notes, Case Memory internals, duplicate-detection scores, and unredacted third-party identifiers.

---

## Capability Areas (1–20)

### 1. Runtime Capability Discovery
- **Frontend use case:** Discover which CIPHER subsystems (`intake`, `voiceTranscription`, `evidenceUpload`, `registration`, `grievances`, `externalChannels`) are operational before enabling UI actions.
- **Required backend operation:** Public/lightweight capability & health query (e.g. conceptual equivalents of `health.status`, `modes.status`, `telemetry.status`).
- **Required information:** Per-capability boolean availability, degraded-mode reason (safe for public UI), maintenance flags, and polling/cache TTL guidance.
- **Expected authority:** Authoritative system configuration from backend gateway.
- **Auth & privacy:** Public read (no PII); must not expose internal hostnames or service credentials.
- **Error handling:** If unreachable/5xx, frontend marks capabilities `unavailable` (never falls back to demo mode).
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Exact endpoint paths, auth posture, and polling interval needed.

### 2. Session & Authentication
- **Frontend use case:** Sign in, check active session, handle token/session expiration, and sign out cleanly across Citizen Portal routes.
- **Required backend operation:** Session status, login initiation/callback (e.g. OIDC/OTP), refresh, and logout.
- **Required information:** Authenticated boolean, citizen scope ID, session expiry timestamp, role claims (to confirm citizen vs. officer separation).
- **Expected authority:** Authoritative server session (HTTP-only secure cookies preferred over `localStorage` tokens).
- **Auth & privacy:** Server-enforced session validation on every protected route; clarify whether anonymous intake/drafting is permitted before sign-in.
- **Error handling:** Explicit `401 Unauthenticated` vs `403 Forbidden`; clean redirect/prompt preserving unsaved local draft where safe.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Auth mechanism (OTP vs. OIDC vs. anonymous-first) and cookie/CORS policy undefined.

### 3. Citizen Profile
- **Frontend use case:** Display verified citizen identity/contact channels and persist language/update preferences.
- **Required backend operation:** Retrieve profile; update preferred language and notification channels.
- **Required information:** Display name (or masked/verified status), masked phone/email, verified channel flags, preferred language (`en`/`hi`/`mr`).
- **Expected authority:** Authoritative backend account state.
- **Auth & privacy:** Strictly authenticated citizen-only; minimize PII returned in initial payload.
- **Error handling:** `401` -> unauthenticated state; validation errors on phone/email updates.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Profile fields, verification requirements (OTP for phone/email changes?), and update contract needed.

### 4. Conversational Intake
- **Frontend use case:** Send citizen-written statements in `en`/`hi`/`mr` and receive genuine orchestrator responses (`00` / `01`).
- **Required backend operation:** Start/resume intake session; submit message (conceptual `message.online` / `message.offline`).
- **Required information:** Conversation/session ID, assistant response text, response language, response timestamp, streaming vs. synchronous completion indicator.
- **Expected authority:** Backend agent output (must be marked as agent/assistant output, not statutory confirmation).
- **Auth & privacy:** Clarify anonymous session token vs. authenticated user; prompt-injection resilience on untrusted citizen text.
- **Error handling:** Distinguish `429 Rate Limited`, `503 Unavailable`, `408/504 Timeout`; preserve citizen input verbatim on failure.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Protocol (REST vs. SSE/WebSocket), max message length, and session expiry policy needed.

### 5. Voice Transcription
- **Frontend use case:** Upload citizen-recorded `MediaRecorder` audio blobs for multilingual (`en`/`hi`/`mr`) speech-to-text transcription.
- **Required backend operation:** Submit audio blob + language hint; retrieve or poll transcript job.
- **Required information:** Transcript text, detected language, confidence/uncertainty flag, audio duration/reference if preserved as evidence.
- **Expected authority:** Backend STT output — **must still be treated as unconfirmed** until citizen reviews and confirms in UI.
- **Auth & privacy:** Explicit consent flag; clarify retention policy for raw voice audio and max file size/duration/codecs (`audio/webm`, `audio/mp4`, `audio/ogg`).
- **Error handling:** Unsupported codec, silent/empty audio, timeout, service unavailable.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Accepted audio MIME codecs, size limits, and sync/async job schema needed.

### 6. Structured Grievance Extraction
- **Frontend use case:** Populate the Living Document workspace as the backend extracts incident fields from text/voice.
- **Required backend operation:** Return structured extracted fields alongside intake responses or draft snapshot fetch.
- **Required information:** Field values (location, date, time, narrative summary, financial loss if applicable, proposed category), per-field provenance (`backend_extracted` / `suggested_unconfirmed`), uncertainty/confidence indicators, and whether citizen edits override backend values.
- **Expected authority:** Advisory/extracted until citizen confirms (factual fields) or officer confirms (administrative category).
- **Auth & privacy:** Never infer or invent missing facts when absent from narrative.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Exact field schema, override/lock semantics when citizen edits a field manually.

### 7. Missing-Information Requests (Intake Clarification)
- **Frontend use case:** Surface case-specific follow-up prompts when critical details are absent before review/submission.
- **Required backend operation:** Return structured missing-field items and targeted clarification questions from intake/orchestrator.
- **Required information:** Question ID, target field key, localized prompt text, required vs. optional flag.
- **Expected authority:** Backend-generated guidance.
- **Error handling:** Degrade gracefully if missing-info analyzer is temporarily unavailable without blocking manual drafting.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Schema for missing-information items and completion rules needed.

### 8. Draft Synchronization (If Supported)
- **Frontend use case:** Optionally save and resume in-progress drafts across refreshes or devices/channels when authenticated.
- **Required backend operation:** Create, fetch, update, and discard server-side drafts.
- **Required information:** Server draft ID, version/ETag (for optimistic concurrency), last-saved timestamp, field snapshots.
- **Expected authority:** Server draft state vs. local unsaved edits.
- **Auth & privacy:** Requires authenticated session or cryptographically strong short-lived token (never guessable sequential IDs like `CIP-DRAFT-842`); must support explicit citizen discard.
- **Error handling:** Conflict (`409`) handling if draft edited elsewhere.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Confirm whether server-side drafts exist in V1 and concurrency/retention rules.

### 9. Evidence Upload
- **Frontend use case:** Upload citizen-selected photos, videos, audio, and documents to backend storage (`04 — Evidence Processing`).
- **Required backend operation:** Initiate/upload file (multipart or presigned URL), associate with draft/grievance, delete/replace before final confirmation.
- **Required information:** Server-issued evidence ID, confirmed MIME type, confirmed byte size, upload timestamp, storage preservation status.
- **Expected authority:** Authoritative server storage receipt (client file selection alone never proves upload or preservation).
- **Auth & privacy:** Server-side MIME magic-byte inspection, **rejection of SVG/executable payloads**, antivirus/malware scanning, maximum file count & byte limits.
- **Idempotency & errors:** Chunk/retry safety, cancellation behavior, `413 Payload Too Large`, `415 Unsupported Media Type`, scan failure codes.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Upload protocol (multipart vs. presigned S3/GCS URL), max file count, and SVG/PDF policy needed.

### 10. Evidence-Processing Results
- **Frontend use case:** Display genuine OCR/extraction outputs, integrity verification status, and evidence-to-field links once backend Workflow `04` finishes.
- **Required backend operation:** Retrieve/poll processing status and results for uploaded evidence IDs.
- **Required information:** Processing state (`queued`/`processing`/`completed`/`failed`), server-computed SHA-256 checksum, extracted text/summary (clearly labeled unverified), and linked draft fields (for Evidence Convergence UI).
- **Expected authority:** Backend extraction advisory; SHA-256 & scan status authoritative from server.
- **Privacy:** Redact unrelated third-party PII if extracted; never imply forensic authenticity verification unless backend genuinely performs it.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Processing job state machine and extraction schema needed.

### 11. Grievance Review
- **Frontend use case:** Load authoritative pre-submission summary (conceptual `grievance.review`) showing citizen-confirmed facts, attached evidence IDs, and advisory routing/category before citizen confirmation.
- **Required backend operation:** `grievance.review` (or equivalent pre-confirmation validation endpoint).
- **Required information:** Validated citizen fields, attached server evidence references, advisory routing/category (explicitly marked non-final), remaining warnings/missing optional items, procedural FIR disclaimer text.
- **Expected authority:** Citizen-confirmed fields authoritative from citizen; routing/category advisory from backend.
- **Error handling:** Field-level validation errors (`422`) blocking registration until corrected.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Exact `grievance.review` request/response contract needed.

### 12. Registration Confirmation
- **Frontend use case:** Submit explicitly confirmed grievance (`grievance.confirm`) and display genuine official receipt + Reference ID.
- **Required backend operation:** `grievance.confirm` with explicit citizen confirmation attestation.
- **Required information:** Attestation boolean/timestamp, draft/conversation ID, confirmed field snapshot, attached server evidence IDs; response must return official server-issued Reference ID, authoritative registration timestamp, initial workflow status, and assigned intake desk.
- **Idempotency (CRITICAL):** Must accept a client-generated `Idempotency-Key` header/field so network retries or accidental double-clicks **never** register duplicate grievances.
- **Auth & privacy:** Encrypted transit; return official receipt only after transactional DB commit.
- **Error handling:** Distinguish definitive rejection (`400`/`422`) from `504`/network timeout (which triggers `Uncertain` UI state).
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Exact `grievance.confirm` contract, idempotency window, and receipt fields needed.

### 13. Registration Reconciliation
- **Frontend use case:** Safely resolve `Uncertain` registration outcomes after a network drop or timeout without creating duplicate submissions.
- **Required backend operation:** Query registration status by `Idempotency-Key` / `correlationId` (or draft ID).
- **Required information:** Whether the prior attempt committed (`confirmed` + official Reference ID + receipt) or was never committed (`not_found` / safe to retry).
- **Expected authority:** Authoritative transactional state.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Reconciliation endpoint/lookup mechanism needed.

### 14. Grievance History
- **Frontend use case:** List the authenticated citizen's registered grievances with search, filtering, sorting, and pagination.
- **Required backend operation:** Paginated list endpoint scoped to authenticated citizen.
- **Required information:** Official Reference ID, submission timestamp, authoritative current status, assigned desk/department, brief citizen-safe summary, total count / cursor.
- **Expected authority:** Authoritative backend database records (distinguishing true empty list `[]` from service error/unauthenticated).
- **Auth & privacy:** Strict owner isolation; never return other citizens' cases.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Pagination, filter params, and auth rules needed.

### 15. Case Details
- **Frontend use case:** View full citizen-visible record for a single selected grievance.
- **Required backend operation:** Fetch single grievance by Reference ID.
- **Required information:** Citizen-confirmed statement, attached evidence references & statuses, authoritative current workflow status, assigned desk (not private officer PII unless policy approves), last-updated timestamp.
- **Auth & privacy:** Enforce strict ownership; **never** expose internal officer intelligence reports, Case Memory precedents, or `OFFICER_ONLY` notes.
- **Error handling:** `404` -> Not Found; `403` -> Forbidden; `401` -> Unauthenticated.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Citizen-safe projection schema needed.

### 16. Case Timeline
- **Frontend use case:** Render non-linear, case-specific lifecycle history ("Golden Journey") driven by real events rather than hardcoded milestones.
- **Required backend operation:** Return ordered array of citizen-visible lifecycle events for a grievance.
- **Required information:** Event ID, timestamp, event type, localized citizen-safe title/summary, resulting status, actor role category (`citizen`, `system`, `department`).
- **Expected authority:** Authoritative audit/lifecycle log filtered to `CITIZEN_VISIBLE`.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Event taxonomy and citizen-visible filtering rules needed.

### 17. Case Communication & Information Requests
- **Frontend use case:** Display department clarification/information requests and allow citizens to submit responses and supplemental attachments.
- **Required backend operation:** List case communications & open info requests; post citizen reply/response (optionally linked to a specific request ID and uploaded evidence IDs).
- **Required information:** Communication/request ID, sender role, due date (if applicable), required response type, message body, timestamp, acknowledgement status.
- **Auth & privacy:** Only citizen-visible communications; validate grievance ownership on POST.
- **Idempotency & errors:** Prevent duplicate message posts on retry; preserve unsent message text on error.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Communication & info-request schemas needed.

### 18. Notification Retrieval
- **Frontend use case:** Display official status updates, clarification alerts, and accurate unread count in header and notifications page.
- **Required backend operation:** List notifications; mark individual notification read; mark all read.
- **Required information:** Notification ID, title, body, timestamp, read boolean, linked grievance Reference ID, category/severity.
- **Expected authority:** Authoritative backend notification store (replacing simulated local alerts).
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Pagination, mark-read endpoint, and polling/SSE guidance needed.

### 19. External Channel Configuration (`02`, `03`, `05`)
- **Frontend use case:** Present verified external reporting options (Phone helpline, official WhatsApp handle, Telegram bot `02`, official Gmail/email intake `03`) and accurate draft-linking instructions.
- **Required backend operation:** Retrieve verified channel config & live availability from capability/channel endpoint.
- **Required information:** Channel identifier, operational status, verified destination string/deep link, supported languages, and official session-linking instructions (if supported).
- **Auth & privacy:** Frontend must never invent or hardcode unverified phone numbers, handles, or emails; disabled channels remain visibly unavailable.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Verified public endpoints for workflows `02`, `03`, `05` and draft-handoff security model needed.

### 20. Resolution Information, Feedback & Reopening
- **Frontend use case:** Display official case resolution explanation/documents, collect citizen feedback, and support authorized reopening/escalation requests.
- **Required backend operation:** Retrieve resolution record; submit citizen feedback; submit reopen/appeal request with reason.
- **Required information:** Resolution summary, resolution timestamp, downloadable official document links (if any), allowed follow-up actions based on current status and policy rules, reopen eligibility window.
- **Expected authority:** Authoritative outcome from departmental system; citizen reopen transitions must follow backend policy validation (never forced locally).
- **Auth & privacy:** Protect internal officer deliberation notes while providing transparent citizen-facing outcome reasoning.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Resolution schema, feedback contract, and reopening/escalation policy rules needed.


---

## Supplementary Requirements (Phase 3.1.1 — Unverified / Pending Backend Confirmation)

> **Boundary Notice:** All supplementary requirements below are conceptual integration questions for the backend team and remain **UNVERIFIED / BLOCKED** until authoritative backend contracts are confirmed.

### S1. Authentication and Request Security
- **CSRF protection strategy:** Specify CSRF token or custom-header / `SameSite` cookie protections required if browser session cookies authenticate Citizen API requests.
- **Session expiry behavior:** Specify TTL, sliding vs. absolute session expiry, refresh endpoint/protocol, and exact `401` error envelope so the frontend preserves active unsaved drafts across re-authentication without data loss.
- **Citizen vs. officer authorization boundaries:** Confirm server-side role enforcement ensuring citizen sessions cannot access officer endpoints or `OFFICER_ONLY` case intelligence, and clarify how portal separation behaves if an account holds multiple roles.
- **Approved frontend origin configuration:** Confirm exact production and development origins allowed under backend CORS policy (`Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`).
- **Credential handling:** Confirm that privileged tokens/secrets remain strictly server-side behind the API gateway and define whether citizen sessions use HTTP-only cookies or OAuth/PKCE tokens.
- **Anonymous draft policy:** Clarify whether unauthenticated citizens can initiate intake conversations, upload temporary evidence, or submit grievances anonymously, or whether sign-in is mandatory before intake/registration.

### S2. Draft Versioning
- **Server-side draft identity:** Clarify the format, ownership binding, and lifecycle of server-issued draft IDs (separate from client `LOCAL-DRAFT-*` identifiers).
- **Revision / version identifiers:** Define an optimistic concurrency token (`version` integer or `ETag`) returned on draft reads/updates to detect conflicting edits.
- **Concurrent update behavior:** Specify `409 Conflict` error structure and reconciliation flow if the same draft is updated from multiple browser tabs or intake channels (`02`/`03`/`05`).
- **Citizen edit precedence:** Confirm how manual citizen edits lock or take precedence over subsequent backend LLM field extractions so verified user corrections are never overwritten.
- **Draft retention and deletion policy:** Define retention TTL for abandoned server drafts and an explicit citizen-initiated discard/delete operation.

### S3. Review Invalidation
- **Invalidation triggers:** Clarify whether modifications after `grievance.review` to citizen-confirmed fields, main report description, source statements, attached evidence IDs, or attestation text invalidate the prior review snapshot.
- **Draft-to-confirmation binding:** Define how `grievance.confirm` cryptographically or transactionally binds to a specific reviewed draft `version`/hash (preventing stale-review submission) without frontend guesswork.

### S4. Evidence Privacy
- **Evidence retention:** Define storage retention schedules for temporary draft uploads, unsubmitted attachments after draft discard/expiry, and submitted grievance evidence.
- **Audio retention:** Specify whether raw browser voice recordings (`MediaRecorder` blobs) are stored solely for transcription and deleted afterward or retained as attached case audio evidence.
- **Deletion rights:** Clarify citizen ability to remove uploaded evidence prior to registration confirmation (and whether removal triggers hard deletion from object storage).
- **Access controls:** Confirm signed/short-lived URLs or authenticated proxy downloads for evidence previews so attachments are never exposed on public static URLs.
- **Malware scanning:** Define async/sync scan status states (`pending_scan`, `clean`, `rejected`) and quarantine behavior before attachments become previewable or attachable.
- **Citizen-visible processing results:** Clarify exact schema for citizen-safe OCR/transcription outputs (`backend_extracted` advisory status) vs. redacted internal agent diagnostics.
- **Third-party PII redaction:** Confirm whether extracted evidence text/metadata is scrubbed of unrelated bystander/third-party PII before surfacing to the citizen or officer portal.

### S5. Registration Reconciliation
- **Idempotency-key lifetime:** Define server retention window and uniqueness scope (e.g., per citizen/draft + `Idempotency-Key`) for `grievance.confirm`.
- **Duplicate confirmation requests:** Confirm whether repeating an identical confirmed `Idempotency-Key` returns the original `RegistrationReceipt` (`200`/`201`) or a structured duplicate-reconciliation payload.
- **Network timeout after possible commit:** Clarify client wait guidance before transitioning to an `uncertain` state and whether the submission request payload checksum is checked on key reuse.
- **Authoritative registration lookup:** Provide a dedicated lookup contract (e.g., querying by `Idempotency-Key` or `correlationId` / server draft ID) so the frontend can safely reconcile `uncertain` submissions.
- **Safe retry conditions:** Specify exact HTTP/error codes guaranteed to represent non-committed failures where user-triggered retry with a fresh or preserved key is safe.
- **Official receipt retrieval:** Define the downloadable/renderable authoritative receipt payload returned after confirmed registration (distinct from local unregistered draft `.txt` summaries).

### S6. Notification Counts
- **Authoritative unread count mechanism:** Define a lightweight endpoint/field returning the exact server-computed unread notification count (and HTTP status distinguishing `401 Unauthenticated` / `403 Forbidden` / `503 Unavailable` from a confirmed `0` count) rather than relying on paginated list length.
- **Delivery/refresh model:** Clarify recommended refresh triggers (explicit user action, route entry, SSE, or approved polling interval) without frontends guessing polling intervals.

### S7. Capability Discovery
- **Distinct capability states:** Clarify payload distinctions between:
  - `not_configured` (capability intentionally disabled/absent in environment)
  - `temporarily_unavailable` (downstream workflow/agent outage or circuit breaker open)
  - `degraded` (partial operation, e.g., intake works locally/sync without async enrichment)
  - `available` (fully operational)
  - `auth_restricted` (available only after citizen authentication or higher assurance level)

---

## Phase 3.3 Conversational Workspace Contract Additions (Unverified / Pending Backend Confirmation)

> **Boundary Notice:** The items below document conceptual API/protocol requirements introduced by the Phase 3.3 conversational architecture ("One conversation. Everything else follows."). None of these contracts are approved or implemented; the frontend makes no assumptions about URLs, wire formats, or live endpoints until the backend team delivers authoritative schemas.

### C1. Sidebar Conversation History & Search
- **Frontend use case:** Populate the collapsible sidebar `Conversations` region with genuine prior or active citizen conversations (`My grievances` summary list / conversation switcher) once authenticated and connected.
- **Required backend operation:** Paginated summary query scoped strictly to the authenticated citizen, with optional title/keyword search filter and cursor pagination.
- **Required information:** Conversation ID, official linked Reference ID (if submitted), neutral citizen-facing title/excerpt, updated timestamp, authoritative submission state (`draft_unsent` vs `submitted`), unread departmental alert indicator.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Pagination, search query constraints, and multi-session draft retention rules needed.

### C2. Authoritative Conversation Identity & Message Ordering
- **Frontend use case:** Replace local-only message IDs inside `ConversationWorkspace` with server-persisted conversation IDs, deterministic causal message ordering across multi-turn intake, and delivery acknowledgment receipts (`sent` vs `failed_retryable`).
- **Required backend operation:** Create/resume conversation message turn endpoint accepting client correlation / idempotency keys so retries do not duplicate citizen turns.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Authoritative turn envelope, correlation ID, and timestamp ordering semantics needed.

### C3. Structured Agent Clarifications & Contextual Surface Prompts
- **Frontend use case:** Surface backend-driven clarification questions or structured review prompts inline inside `ConversationViewport` or dynamically open `ContextualSurfaceHost` tools (`voice`, `evidence`, `review`) when the orchestrator explicitly requests supporting proof or review.
- **Required backend operation:** Explicit advisory action descriptor returned on agent turn responses distinguishing informational assistant guidance from requested citizen actions (never frontend-invented tool prompts).
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Schema for orchestrator action hints and structured clarification options needed.

### C4. Attachment-to-Conversation Linking & Draft Readiness Signal
- **Frontend use case:** Associate uploaded evidence records with specific conversation turns, surface authoritative backend scan/processing state next to `ConversationAttachment` pills, and show `"Review draft"` readiness indicators based on real orchestrator readiness metadata rather than local heuristics alone.
- **Required backend operation:** Attachment association metadata on turn/draft endpoints + authoritative `draftReadiness` status object indicating missing mandatory details or pending scan checks.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Attachment association and readiness contract needed.

### C5. Restoration Across Sessions & Submitted Case Conversation Access
- **Frontend use case:** Rehydrate an ongoing draft or transition seamlessly from Welcome/Conversation into a submitted case thread when the citizen selects a conversation from the sidebar or clicks a notification deep-link.
- **Required backend operation:** Single conversation hydration endpoint returning ordered turns, attached evidence references, authoritative submission state, and citizen-safe departmental replies.
- **Auth & privacy:** Strict owner authorization (`401`/`403` isolation); never leak officer internal deliberations into citizen conversation threads.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Conversation hydration schema and historical read/reply permissions needed.

---

## Phase 3.4 Conversational Intelligence Contract Additions (Unverified / Pending Backend Confirmation)

> **Cross-Reference:** See [`PHASE_3_4_BACKEND_INTEGRATION_MATRIX.md`](./PHASE_3_4_BACKEND_INTEGRATION_MATRIX.md) for the complete 20-operation Track B readiness matrix. All contracts below remain **UNVERIFIED / BLOCKED** until delivered by the backend team.

### I1. Turn Correlation, Attachment Linkage & Delivery Reconciliation (`intake.sendMessage`)
- **Frontend contract surface:** `IntakeSendRequest` in `src/citizen/services/contracts.ts` includes optional `correlationId?: CorrelationId` and `linkedAttachmentIds?: LocalAttachmentId[]`; `IntakeMessage` in `src/citizen/domain/types.ts` tracks `operationStatus` (`local`, `sending`, `acknowledged`, `processing`, `completed`, `failed`, `uncertain`, `cancelled_locally`).
- **Required backend behavior:** Idempotent turn acceptance keyed by `correlationId`, authoritative `serverConversationId` + `serverMessageId`, and explicit delivery states distinguishing confirmed failure from unknown/timeout (`uncertain`) outcomes so retries do not duplicate citizen turns.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Idempotency header/body placement, server turn ID format, and reconciliation lookup semantics remain unspecified.

### I2. Closed-Allowlist Advisory Action Hints (`ContextualActionHint`)
- **Frontend contract surface:** `validateContextualActionHints` in `src/citizen/services/transport.ts` accepts only `open_voice`, `open_evidence`, `open_review`, and `focus_composer` and renders citizen-triggered action pills on `AssistantMessage`.
- **Required backend behavior:** Return structured hint objects (`kind`, plain-text `label`) rather than raw HTML, scripts, or arbitrary UI commands. Citizen portals never auto-trigger modal overlays from backend responses without an explicit citizen click.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Authoritative orchestrator hint envelope and localization handling need backend confirmation.

### I3. Standardized `ServiceError` Envelope & Hostile Payload Guards
- **Frontend contract surface:** `normalizeServiceError` and `validateAssistantMessagePayload` in `src/citizen/services/transport.ts` handle `13` typed `ServiceErrorKind` failures (`service_unavailable`, `network_error`, `timeout`, `aborted`, `unauthorized`, `forbidden`, `not_found`, `validation_error`, `payload_too_large`, `unsupported_media_type`, `rate_limited`, `malformed_response`, `server_error`).
- **Required backend behavior:** Deterministic HTTP status mapping, `Retry-After` guidance for `429` / `503`, sanitized citizen-safe error codes, and strict JSON schema enforcement on assistant responses.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Authoritative backend error JSON format is unspecified.

### I4. Authoritative Audio Transcription & Direct/Multipart Evidence Upload
- **Frontend contract surface:** `CitizenVoiceService.transcribeAudio()` and `CitizenEvidenceService.uploadAttachment()` (`50 MiB` client pre-check rejecting `.svg` and executables in `EvidenceSurface` / `fileValidation`).
- **Required backend behavior:** Authenticated upload initiation, server-side MIME/byte verification, virus/safety scan states (`clean`, `quarantined`, `pending`), and optional transcription job results strictly separated from citizen-edited reviewed transcripts (`voice_transcript_reviewed`).
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Upload transport (pre-signed vs multipart), retention TTL, and transcription endpoint contracts are unavailable.

---

## Phase 3.5 Living Document Intelligence Contract Additions (Unverified / Pending Backend Confirmation)

> **Boundary Notice:** Phase 3.5 defines a frontend-only projection (`FutureBackendDocumentSuggestion` in `src/citizen/document/documentTypes.ts`) ready for future verified integration. None of the capabilities below are active, mocked, or assumed as wire contracts.

### D1. Authoritative Document Identity & Versioning vs Frontend `reviewRevision`
- **Frontend state:** Local `reviewRevision` and `confirmedReviewRevision` govern client-side material change detection cleanly inside `CitizenDraftContext`, intentionally separate from server versioning.
- **Required backend contract:** Authoritative `serverDocumentId` and monotonic `serverDocumentVersion` / ETag semantics so concurrent backend extraction updates and citizen narrative edits can detect stale overwrites reliably.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Document persistence and version conflict HTTP semantics (`409` / optimistic concurrency rules) are unspecified.

### D2. Backend Narrative Suggestions & Explicit Citizen Acceptance Semantics
- **Frontend boundary:** `FutureBackendDocumentSuggestion` distinguishes `backend_extracted` / `suggested_unconfirmed` proposals from citizen-authored narrative and preserves citizen approval control.
- **Required backend contract:** Structured suggestion descriptor (`suggestionId`, target section, `proposedText`, provenance, linked `sourceStatementIds`), plus explicit citizen accept/reject/modify acknowledgment rules so unconfirmed backend suggestions never silently overwrite citizen text.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Orchestrator suggestion payload and lifecycle states remain unverified.

### D3. Source Association & Supersession Semantics
- **Frontend state:** Local attachments track `linkedStatementId` and client-side `supersededAttachmentNames` across file replacements.
- **Required backend contract:** Server attachment-to-statement provenance, historical replacement auditability (without exposing private internal logs), and immutable post-submission attachment binding rules.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Attachment lineage schema is unavailable.

### D4. Authoritative Review Prerequisites vs Local Prerequisites
- **Frontend state:** `DocumentReviewRequirement` surfaces strictly local facts (`missing_narrative`, `unreviewed_statements`, `confirmation_invalidated`, `confirmation_needed`, `submission_unavailable`) with zero fake missing-field checklists or percentage bars.
- **Required backend contract:** Optional orchestrator-driven missing-information requirements scoped per genuine policy/routing need, with explicit citizen-facing rationale rather than opaque numeric scores.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Policy-driven completeness and missing-info response schema remain unspecified.

### D5. Cross-Session Document Synchronization & Reconciliation
- **Frontend integration point:** Existing `draftGenerationRef` and `AbortController` guards protect draft isolation.
- **Required backend contract:** Hydration/sync protocol mapping server document state and citizen draft updates safely without overwriting unsaved edits on reconnect or losing uncertain submissions.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Sync/reconciliation endpoints and authentication session requirements remain unavailable.

---

## Phase 3.6 Evidence Convergence Contract Additions (Unverified / Pending Backend Confirmation)

> **Cross-Reference:** See [`PHASE_3_6_EVIDENCE_INTEGRATION_MATRIX.md`](./PHASE_3_6_EVIDENCE_INTEGRATION_MATRIX.md) for the complete evidence capability matrix. All contracts below remain **UNVERIFIED / BLOCKED**.

### E1. Capability Discovery & Dynamic Limits (`capabilities.evidenceUpload`)
- **Frontend state:** Client enforces `50 MiB` per-file UX pre-validation excluding `.svg` and executables; `LIVE_CAPABILITY_AVAILABILITY.evidenceUpload` remains `{ available: false, state: 'unsupported' }`.
- **Required backend contract:** Authoritative accepted MIME list, per-file/aggregate limits, and upload/processing feature flags scoped to citizen session.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Capability endpoint/config schema unavailable.

### E2. Upload Initiation, Progress & Uncertain Reconciliation (`uploadAttachment`)
- **Frontend state:** `LocalEvidenceAttachment.transferState` separates `'local_only'`, `'upload_requested'`, `'uploading'`, `'upload_acknowledged'`, `'upload_failed'`, and `'upload_uncertain'`; files remain in `fileMapRef` tab memory only.
- **Required backend contract:** Pre-signed or multipart upload initiation endpoint, `serverEvidenceId`, idempotency key (`correlationId`), HTTP timeout/retry recovery lookup, and confirmation semantics distinguishing upload acknowledgement from final server preservation.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Upload transport protocol, CORS/CSP rules, and reconciliation API unavailable.

### E3. Malware Scanning & Quarantine Semantics (`processingState`)
- **Frontend state:** Local preview and optional client SHA-256 (`<= 25 MiB`) explicitly state they do not scan or authenticate files.
- **Required backend contract:** Authoritative security scan statuses (`not_scanned`, `pending`, `clean`, `quarantined`, `failed`), quarantine handling rules, and polling/SSE delivery.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Security scan contract unavailable.

### E4. OCR, Media Extraction & Evidence-Derived Suggestions
- **Frontend state:** Plain-text files render `32 KiB` bounded local text; zero client OCR or simulated extraction exists.
- **Required backend contract:** Separate machine-extracted summary/OCR schema with provenance tags (`backend_extracted` / `suggested_unconfirmed`), citizen review/acceptance flow, and untrusted-text sanitization requirements.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Extraction result and provenance envelope unspecified.

### E5. Server-Side Association & Removal vs Local Draft Removal
- **Frontend state:** `removeEvidenceFile` removes local resources and cleans local `linkedStatementIds` with confirmation safeguards; claims no server deletion.
- **Required backend contract:** Authorized endpoint and immutability rules governing detaching or deleting previously uploaded server evidence before vs after submission.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Server evidence deletion contract unavailable.

---

## Phase 3.7 Review, Transaction & Receipt Contract Additions (Unverified / Pending Backend Confirmation)

> **Cross-Reference:** See [`PHASE_3_7_REGISTRATION_INTEGRATION_MATRIX.md`](./PHASE_3_7_REGISTRATION_INTEGRATION_MATRIX.md) for the complete 14-item registration contract matrix. All operations below remain **UNVERIFIED / UNAVAILABLE**.

### R1. Immutable Snapshot Version Binding & Confirmation Attestation
- **Frontend state:** `ConfirmedReviewSnapshot` captures immutable narrative, statements, evidence IDs, and `reviewRevision` at explicit confirmation time (`setReviewConfirmed(true)`).
- **Required backend contract:** Authoritative attestation payload binding the citizen's confirmation timestamp, accepted `reviewRevision` / server snapshot version, and immutable statement/evidence set so stale drafts cannot commit.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Authoritative review/snapshot confirmation schema unspecified.

### R2. Authoritative Evidence References Before Registration
- **Frontend boundary:** Registration requests must never transmit raw `blob:` URLs or pretend `LOCAL-FILE-*` IDs are uploaded server evidence.
- **Required backend contract:** Required pre-upload vs inline attachment rules, accepted `serverEvidenceId` bindings, and mandatory malware-scan prerequisites prior to grievance registration.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Evidence-to-registration binding contract unavailable.

### R3. Registration Transaction & Scoped Idempotency (`confirmSubmission`)
- **Frontend boundary:** `CitizenDraftContext` assigns a stable `REG-ATTEMPT-*` + `CORR-*` pair per `ConfirmedReviewSnapshot.snapshotId` with synchronous double-dispatch guards (`registrationInFlightRef`).
- **Required backend contract:** Transaction endpoint, idempotency key header/field location, TTL/retention window of idempotency keys, and duplicate submission HTTP semantics (`200`/`409` replay vs new create).
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Transaction endpoint and server idempotency guarantees unspecified.

### R4. Definitive Failure vs Uncertain Outcome Reconciliation (`reconcileSubmission`)
- **Frontend boundary:** `validateRegistrationReceiptPayload` rejects invalid receipts into `'uncertain'`, disabling blind retry buttons cleanly.
- **Required backend contract:** Deterministic error codes proving non-commit vs reconciliation lookup endpoint accepting `correlationId` / attempt key and returning `committed (receipt)` | `not_committed` | `in_progress`.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Reconciliation lookup endpoint and failure taxonomy unavailable.

### R5. Authoritative Receipt Schema & Download Artifact Contract
- **Frontend validation:** `validateRegistrationReceiptPayload` enforces non-empty server `officialReferenceId` (rejecting `LOCAL-*`), valid ISO `registeredAt`, and `initialStatus`.
- **Required backend contract:** Canonical receipt payload fields (`assignedDepartment`, follow-up guidance, authorized receipt download URL/format vs local copy).
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Authoritative receipt schema unavailable.

### R6. Post-Registration Case Transition & Cross-Session Recovery
- **Frontend privacy rule:** Sensitive snapshots and unresolved attempt contexts remain strictly in tab memory (`0` browser storage keys).
- **Required backend contract:** Authenticated session recovery for in-flight/recent grievances and authorized case-detail route parameters (`401`/`403` ownership isolation).
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Auth session & case-detail contract unavailable.

---

## Phase 3.8 Living Case Workspace & Golden Journey Contract Additions (Unverified / Pending Backend Confirmation)

> **Cross-Reference:** See [`PHASE_3_8_CASE_INTEGRATION_MATRIX.md`](./PHASE_3_8_CASE_INTEGRATION_MATRIX.md) for the complete 25-area case integration matrix. All contracts below remain **UNVERIFIED / BLOCKED**.

### C1. Grievance Library & Pagination (`grievances.list`, `grievances.listPage`)
- **Frontend state:** `GrievanceLibrary.tsx` manages 10 operational states (`idle`, `loading`, `available`, `empty`, `unavailable`, `unauthenticated`, `forbidden`, `error`, `refreshing`, `stale`) and clarifies when filtering/sorting applies only to loaded records.
- **Required backend contract:** Cursor/offset pagination envelope, server-side search/sort query schema, and citizen-scoped `GrievanceSummary[]`.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Library list/pagination API schema unavailable.

### C2. Authoritative Case Detail, Lifecycle Events & Sub-Resources (`grievances.getByReference`, `listEvents`, `listEvidence`)
- **Frontend validation:** `validateCaseDetailPayload` enforces exact match between requested route `referenceId` and payload `referenceId`, rejects `LOCAL-*`/`CORR-*` IDs, deduplicates `CaseEvent[]` strictly by `eventId` while preserving backend order (`deduplicateCaseEvents`), and requires explicit `https://` or `/` URLs (`isSafeAuthorizedMediaUrl`) before rendering evidence previews/links.
- **Required backend contract:** Case detail schema, immutable `registeredNarrative`, disclosed `department`, ordered `CaseEvent[]` cursor pagination, read-only `RegisteredCaseEvidence[]`, and closed allowed-action descriptors (`validateAllowedActionsPayload`).
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Case workspace & Golden Journey endpoint contracts unavailable.

### C3. Departmental Information Requests & Supplemental Responses (`listInformationRequests`, `listCommunications`, `submitSupplementalResponse`, `reconcileSupplementalResponse`)
- **Frontend boundary:** Departmental messages never display the CIPHER AI emblem; communication logs render plain text only; `useSupplementalResponse` isolates supplemental messages and local staged files from `CitizenDraftContext`, applies a submission lock + `CorrelationId`, and surfaces `'uncertain'` with manual reconciliation instead of blind auto-retries.
- **Required backend contract:** `CitizenCaseInformationRequest` lifecycle schema, plain-text `CaseCommunication[]` pagination, authorized supplemental response + file attachment transport, and correlation-based reconciliation lookup.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Case correspondence & supplemental upload contracts unavailable.

### C4. Authorization Invalidation & Ownership Isolation
- **Frontend invariant:** Any `401` (`unauthenticated`) or `403` (`forbidden`) response across library or case sub-resources immediately wipes all protected case data slices (`clearProtectedCaseData`) in memory.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Session authentication & case authorization headers/envelopes unavailable.

---

## Phase 3.9 Resolution & Continuous Assistance Contract Additions (Unverified / Pending Backend Confirmation)

> **Cross-Reference:** See [`PHASE_3_9_RESOLUTION_INTEGRATION_MATRIX.md`](./PHASE_3_9_RESOLUTION_INTEGRATION_MATRIX.md) for the complete 44-area resolution contract matrix. All operations below remain **UNVERIFIED / UNAVAILABLE**.

### RS1. Citizen-Safe Resolution Projection, Decision Identity & Versioning (`resolution.getByReference`, `listDecisionHistory`)
- **Frontend state & validation:** `validateResolutionPayload` and `validateResolutionDecisionPayload` enforce non-`LOCAL-*` server identities (`resolutionId`, `decisionId`, `version`), exact `caseReference` match, plain-text reasoning/statements excluding internal deliberation, explicit current vs historical flags (`isCurrent`), and optional `relatedEventId` links without synthesizing timeline events.
- **Required backend contract:** Versioned resolution projection schema separating current vs historical/superseded decisions, disclosing `issuingAuthority`, `issuedAt`, `effectiveAt`, `recordedActions`, `obligations`, and `policyReferences` without client-side legal inference.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Resolution read API and versioning taxonomy unavailable.

### RS2. Approved Document Origins, Expiry & Read-Only Delivery (`resolution.listDocuments`)
- **Frontend hardening:** `isSafeAuthorizedMediaUrl` and `isSafeResolutionDocumentUrl` reject unapproved external origins, protocol-relative URLs, embedded credentials, expired `urlExpiresAt` timestamps, and unisolated PDF `<object>`/`<iframe>` embeds.
- **Required backend contract:** Short-lived authorized document URLs scoped to verified CDN/storage origins, `Content-Disposition` / CORS rules, and signature metadata semantics.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Approved document origin allowlist and signed download contract unavailable.

### RS3. Granular Action Permissions & Separated Follow-Up Operations (`submitFollowUpAction`, `reconcileFollowUpAction`)
- **Frontend boundary:** Capability flags (`resolution`, `resolutionDocuments`, `resolutionFeedback`, `resolutionAppeal`, `resolutionReopening`, `communications`) combine with closed-allowlist `ResolutionAllowedAction` descriptors so feedback, receipt acknowledgement, clarification, appeals, and reopening remain strictly separate.
- **Required backend contract:** Authoritative action-specific eligibility rules, mandatory policy declarations, appeal/reopening attachment constraints, `CORR-*` idempotency semantics, `409 Conflict` decision-version mismatch envelopes, deterministic non-commit error codes vs `'uncertain'` reconciliation lookup, and Phase 3.10 notification event handoff hooks.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Follow-up submission, upload, conflict, and reconciliation APIs unavailable.

---

## Phase 3.10 Notifications & Communication Preferences Contract Additions (Unverified / Pending Backend Confirmation)

> **Cross-Reference:** See [`PHASE_3_10_NOTIFICATION_PREFERENCES_INTEGRATION_MATRIX.md`](./PHASE_3_10_NOTIFICATION_PREFERENCES_INTEGRATION_MATRIX.md) for the complete 58-area notification & preference integration matrix. All contracts below remain **UNVERIFIED / UNAVAILABLE**.

### N1. Authoritative Notification Feed, Unread Count & Read-State Semantics (`notifications.listPage`, `getUnreadCount`, `markRead`, `reconcileReadMutation`)
- **Frontend state & validation:** `NotificationContext.tsx` acts as the single canonical owner for list, pagination, unread count, read-state mutations, and incremental arrival detection (`BrassSignal`), enforcing non-`LOCAL-*` IDs, independent `readState` / `urgency` / `actionRequired` distinctions, closed-allowlist navigation descriptors (`notificationNavigation.ts`), and confirmed-state rendering (never marking read on scroll or viewport entry).
- **Required backend contract:** Cursor-paginated citizen-owned notification feed, authoritative integer unread count endpoint, versioned `markRead`/`markUnread` responses with `CORR-*` idempotency & reconciliation lookup, and structured internal navigation descriptors.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Notification list, count, and read-mutation endpoints unavailable.

### N2. Separated Communication Preferences, Channel Associations & Consent Records (`preferences.getPreferences`, `updatePreferences`, `removeChannelAssociation`, `recordConsentDecision`)
- **Frontend state & separation:** `useCommunicationPreferences` separates authoritative server state from the local edit buffer, supports optimistic-concurrency version conflict resolution without silent overwrite, separates UI display language from outbound notification language, and models `in_portal`, `email`, `telegram`, and `whatsapp` channels independently of intake workflows without invented bot usernames, verification codes, or default consent toggles.
- **Required backend contract:** Authenticated preference projection (`version`, `categories`, `channels`, `consents`), conflict response envelopes (`status: 'conflict'`), scoped channel-association/verification endpoints, version-bound consent grant/withdrawal APIs, and `401`/`403` authorization invalidation semantics.
- **Verification status & blockers:** `UNVERIFIED / BLOCKED` — Preference, channel-linking, and consent endpoints unavailable.




