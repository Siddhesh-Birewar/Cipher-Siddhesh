# CIPHER — Phase 3.4 Backend Integration Matrix

**Phase:** 3.4 (`3.4A`–`3.4E`) — Conversational Intelligence  
**Scope:** Citizen Portal (`src/citizen/**`) Integration Boundaries  
**Baseline Commit:** `0a02fb5f6c05c0f8e5b7e34904ed8cb664695b37` (`Frontend`)  
**Runtime Adapter:** `createUnavailableLiveServices()` (`src/citizen/services/serviceFactory.ts`)  

---

## 1. Track B Authoritative Readiness Verdict

- **Track B Status:** `READY FOR VERIFIED CONTRACTS / BLOCKED`
- **Verified Frontend Readiness (`VERIFIED`):**
  - Branded identifier separation (`LocalStatementId`, `LocalAttachmentId`, `CorrelationId`, `ServerConversationId`, `ServerMessageId`, `AuthoritativeGrievanceId`) prevents client IDs from ever impersonating backend IDs (`src/citizen/domain/types.ts`).
  - Normalized 13-kind `ServiceError` classifier (`normalizeServiceError`) and runtime payload validators (`validateAssistantMessagePayload`, `validateContextualActionHints`) in `src/citizen/services/transport.ts` isolate malformed or adversarial backend payloads without unsafe type assertions.
  - Synchronous duplicate-send lock (`inFlightDispatchRef`), monotonic `draftGenerationRef` invalidation across draft discard/switch, and `AbortController` (`activeIntakeAbortRef`) lifecycle guards prevent stale responses from mutating newly started reports (`src/citizen/state/CitizenDraftContext.tsx`).
- **Missing Authoritative Contracts (`BLOCKED`):**
  - Zero backend HTTP/WebSocket endpoints, n8n webhook URLs, request/response envelopes, authentication headers, idempotency semantics, or storage upload protocols are verified or configured in the repository. All 20 backend-dependent operations below remain `UNVERIFIED / BLOCKED`.

---

## 2. Backend Capability & Operation Matrix (20 Operations)

| ID | Candidate Operation | Frontend Contract / Reference | Current Runtime Behavior (`unavailableServices.ts` / `runtimeConfig.ts`) | Contract Status | Required Before Integration |
|---|---|---|---|---|---|
| `OP-01` | Capability Discovery / Feature Flags | `CitizenServices.capabilities`, `LIVE_CAPABILITY_AVAILABILITY` | Static `{ available: false, state: 'unsupported' }` for all capabilities | `UNVERIFIED / BLOCKED` | Authoritative health/capability payload or static env schema + rollout policy |
| `OP-02` | Citizen Identity & Session Profile | `CitizenProfileService.getCurrentCitizen()`, `CitizenProfile` | Returns `err(service_unavailable)`; no auth cookies or tokens read | `UNVERIFIED / BLOCKED` | Auth provider flow, session expiry (`401`) semantics, PII minimization rules |
| `OP-03` | Citizen Sign-Out / Session Revocation | `CitizenIdentity` boundary (pending auth contract) | No auth endpoint exists; draft reset operates strictly in local tab memory | `UNVERIFIED / BLOCKED` | Logout endpoint, CSRF/session cookie clearance, tab redirect policy |
| `OP-04` | Send Intake Message Turn | `CitizenIntakeService.sendMessage(IntakeSendRequest, AbortSignal)` | Immediately resolves to local-only draft state in `CitizenDraftContext`; adapter returns `service_unavailable` | `UNVERIFIED / BLOCKED` | Turn URL, idempotency (`correlationId`), causal server timestamps, retryable vs terminal status codes |
| `OP-05` | Assistant Clarifying Reply & Structured Extraction | `IntakeSendResponse` (`assistantMessage`, `extractedSummary`) | Zero fabricated replies; `validateAssistantMessagePayload` rejects non-compliant responses as `malformed_response` | `UNVERIFIED / BLOCKED` | Authoritative assistant response envelope, confidence/extraction schema, language fields |
| `OP-06` | Orchestrator Advisory Action Hints | `ContextualActionHint` (`open_voice`, `open_evidence`, `open_review`, `focus_composer`) | Closed allowlist validated in `validateContextualActionHints`; unknown/HTML hints stripped | `UNVERIFIED / BLOCKED` | Signed/validated action-hint enum contract guaranteeing citizen confirmation before surface actions |
| `OP-07` | List Citizen Conversations (Sidebar History) | `ConversationSummary` / `PHASE_3_3` C1 | Sidebar honestly shows `"History unavailable until connected."` (`conversations.available: false`) | `UNVERIFIED / BLOCKED` | Authenticated paginated endpoint (`cursor`, `limit`), owner scoping (`401`/`403`) |
| `OP-08` | Search Citizen Conversations | Sidebar filter / C1 search requirement | Not rendered interactively while backend disconnected | `UNVERIFIED / BLOCKED` | Search query parameter contract, rate limits, empty vs error distinction |
| `OP-09` | Hydrate Single Conversation Thread | `ConversationWorkspace` hydration / C5 | Tab-memory statements only; refreshing page starts clean | `UNVERIFIED / BLOCKED` | Conversation hydration schema (`ServerConversationId`), ordered turns, attachment refs |
| `OP-10` | Initialize Evidence Upload (Direct / Pre-signed) | `CitizenEvidenceService.uploadAttachment()` | Returns `service_unavailable`; files stay in `URL.createObjectURL` tab memory only (`<= 50 MiB`) | `UNVERIFIED / BLOCKED` | Upload initiation endpoint, MIME/size server limits, pre-signed URL TTL, CSRF/CORS policy |
| `OP-11` | Complete Upload & Malware/Safety Scan | `CitizenEvidenceService.getUploadStatus?` (pending) | No fake scan/OCR progress; `EvidenceSurface` states files are staged locally only | `UNVERIFIED / BLOCKED` | Upload completion webhook/poll contract, virus-scan verdict (`clean`, `quarantined`, `pending`) |
| `OP-12` | Delete / Detach Uploaded Evidence on Server | `CitizenDraftContext.removeAttachment()` | Revokes local blob URL and removes local attachment only | `UNVERIFIED / BLOCKED` | Server attachment deletion endpoint and immutability rules post-submission |
| `OP-13` | Associate Evidence Attachments with Conversation Turn | `IntakeSendRequest.linkedAttachmentIds`, `linkedStatementId` | Linked locally per submitted statement (`CitizenMessage`) | `UNVERIFIED / BLOCKED` | Turn-to-attachment reference format accepting server upload IDs without duplicate transfers |
| `OP-14` | Server Voice Audio Transcription | `CitizenVoiceService.transcribeAudio()` | Returns `service_unavailable`; local Web Speech API remains explicitly opt-in & labeled unconfirmed | `UNVERIFIED / BLOCKED` | Audio upload/multipart schema, language tag (`en`/`hi`/`mr`), confidence & word-error disclosures |
| `OP-15` | Draft Readiness & Missing-Info Evaluation | `IntakeSendResponse` / C4 readiness signal | `ReviewSurface` renders pure chronological source statements without synthetic readiness percentages | `UNVERIFIED / BLOCKED` | Orchestrator readiness payload distinguishing mandatory fields vs optional enrichment |
| `OP-16` | Submit Authoritative Grievance Registration | `CitizenSubmissionService.submitGrievance(SubmissionRequest)` | Returns `service_unavailable`; Review submit CTA disabled with honest unavailability label | `UNVERIFIED / BLOCKED` | Registration endpoint, idempotency key, explicit `citizenConfirmedAt`, authoritative receipt schema |
| `OP-17` | List Registered Citizen Grievances | `CitizenTrackingService.listGrievances()` | `CitizenGrievancesPage` shows honest unavailable state (`zero` synthetic rows) | `UNVERIFIED / BLOCKED` | Authenticated grievance list query, status taxonomy, pagination, owner isolation |
| `OP-18` | Retrieve Grievance Detail & Timeline | `CitizenTrackingService.getGrievanceDetail(id)` | Unavailable until tracking service is connected | `UNVERIFIED / BLOCKED` | Detail endpoint returning citizen-safe timeline, excluding private officer triage notes |
| `OP-19` | Follow-Up Reply on Submitted Case | `CitizenTrackingService.sendFollowUp?` (pending) | Not exposed while tracking service is unavailable | `UNVERIFIED / BLOCKED` | Case follow-up message endpoint, reopen/closed-case permission rules |
| `OP-20` | Notifications List & Mark-as-Read | `CitizenNotificationService.listNotifications()`, unread count | Sidebar hides numeric badge and keeps accessible unavailable label (`updatesUnavailableAria`) | `UNVERIFIED / BLOCKED` | Notification feed & read-ack endpoints, `0` vs unknown unread count distinction |

---

## 3. Transport Security & Error Normalization Rules (`src/citizen/services/transport.ts`)

1. **Failure Taxonomy (`ServiceErrorKind`):** Every live adapter failure must map into one of `13` discriminated error kinds (`service_unavailable`, `network_error`, `timeout`, `aborted`, `unauthorized`, `forbidden`, `not_found`, `validation_error`, `payload_too_large`, `unsupported_media_type`, `rate_limited`, `malformed_response`, `server_error`) with explicit `retryable` boolean and sanitized `safeMessage`.
2. **Closed Action-Hint Allowlist:** Any backend-returned `actionHints` array must pass `validateContextualActionHints`, which permits only `open_voice`, `open_evidence`, `open_review`, and `focus_composer`, caps hint labels/reasons cleanly, and drops unrecognized hints or HTML/script payloads without throwing.
3. **Hostile Payload Rejection:** `validateAssistantMessagePayload` validates shape, non-empty string `text`, valid `id`, valid ISO timestamp, and finite optional fields; invalid payloads resolve cleanly to `malformed_response` + `'uncertain'` or `'failed'` message status rather than rendering arbitrary backend strings.
4. **No Fake Resilience:** Offline `sendIntakeMessage` calls immediately persist citizen statements locally with `operationStatus: 'local'` and never emit `'sending'`, `'acknowledged'`, `'processing'`, or simulated delays.
