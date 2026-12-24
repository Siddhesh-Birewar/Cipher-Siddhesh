# CIPHER — Phase 3.7 Registration Integration Matrix

**Scope:** Citizen Portal (`src/citizen/**`) Formal Review, Transaction & Official Receipt Boundaries  
**Baseline Commit:** `1268ef542eb354932d35baad54eb5a302db65995` (`Frontend`)  
**Runtime Adapter:** `createUnavailableLiveServices()` (`src/citizen/services/serviceFactory.ts`)  

| # | Capability | Frontend Implementation | Backend Dependency | Contract Status | Remaining Requirement |
|---|---|---|---|---|---|
| 1 | Registration Capability Discovery | `LIVE_CAPABILITY_AVAILABILITY.registration` (`available: false, state: 'unsupported'`) | Health/capability endpoint or verified env feature flag | `UNVERIFIED / BLOCKED` | Authoritative capability flag schema & rollout gating |
| 2 | Citizen Session & Authorization | `CitizenServices.session.getProfile()` (`unavailable`) | Verified auth session, CSRF/token & `401`/`403` boundaries | `UNVERIFIED / BLOCKED` | Auth provider flow & authenticated registration identity rules |
| 3 | Authoritative Review (`grievance.review`) | `ReviewSurface` Section `05` separates local vs backend prerequisites honestly | Server pre-submission validation, missing-info & routing preview | `UNVERIFIED / BLOCKED` | `requestReview` request/response schema & missing-field codes |
| 4 | Server Draft Identity & Versioning | Local `LocalDraftId` / `reviewRevision` / `LocalSnapshotId` cleanly separated | Server draft ID, version ETag & `409` stale-edit rejection | `UNVERIFIED / BLOCKED` | Draft persistence & optimistic concurrency protocol |
| 5 | Evidence Readiness & Authoritative References | `ConfirmedReviewSnapshot` references `transferState`, `processingState`, `serverEvidenceId` | Uploaded `serverEvidenceId` bindings & AV scan gate rules | `UNVERIFIED / BLOCKED` | Server evidence readiness rules prior to registration |
| 6 | Explicit Confirmation Attestation | Non-preselected checkbox (`setReviewConfirmed`) builds immutable snapshot | Attestation timestamp, citizen consent & revision binding schema | `UNVERIFIED / BLOCKED` | Server confirmation attestation structure |
| 7 | Registration Transaction (`grievance.confirm`) | `submitConfirmedDraft()` enforces `evaluateRegistrationEligibility` & `AbortController` | Authoritative commit endpoint, timeout SLA & response envelope | `UNVERIFIED / BLOCKED` | Endpoint URL, HTTP method, payload contract & SLA |
| 8 | Backend Idempotency | Client `REG-ATTEMPT-*` + `CORR-*` scoped to `confirmedSnapshot.snapshotId` + `registrationInFlightRef` | Server idempotency key validation, replay cache & window TTL | `UNVERIFIED / BLOCKED` | Header/body idempotency key location & replay behavior |
| 9 | Definitive Failure Semantics | Maps non-network HTTP rejections (`validation`/`forbidden`/etc.) to `'error'` cleanly | Structured error codes proving transaction did NOT commit | `UNVERIFIED / BLOCKED` | Deterministic rejection vs uncertain error taxonomy |
| 10 | Uncertain Outcome Reconciliation | Maps network/timeout/abort/malformed to `'uncertain'`, preserves attempt, disables Retry | `reconcileSubmission(correlationId)` lookup returning commit state | `UNVERIFIED / BLOCKED` | Reconciliation endpoint URL, params & backoff policy |
| 11 | Authoritative Receipt Validation | `validateRegistrationReceiptPayload` rejects `LOCAL-*`, missing refs & HTML/script | Validated `officialReferenceId`, ISO `registeredAt`, `initialStatus` | `UNVERIFIED / BLOCKED` | Authoritative receipt schema confirmation |
| 12 | Official Receipt Retrieval | `RegistrationReceiptSurface` + local `.txt` draft copy fallback | Authorized official receipt PDF/JSON artifact endpoint | `UNVERIFIED / BLOCKED` | Receipt download format & authenticated URL contract |
| 13 | Authorized Case-Detail Transition | Dormant boundary (`My grievances` route preserved without fake records) | Authorized `getByReference` endpoint enforcing owner isolation | `UNVERIFIED / BLOCKED` | Case detail schema & ownership access control |
| 14 | Cross-Session Registration Recovery | In-memory only (refreshes discard unsubmitted context honestly; zero `localStorage`) | Authenticated active-attempt / submitted-cases recovery query | `UNVERIFIED / BLOCKED` | Auth-bound recovery endpoint after tab close/reload |
