# CIPHER — Phase 3.6 Evidence Integration Matrix

**Scope:** Citizen Portal (`src/citizen/**`) Evidence & Processing Boundaries  
**Baseline Commit:** `de13f8a56f0e6be6b8d3586357ee41ca337495c2` (`Frontend`)  
**Runtime Adapter:** `createUnavailableLiveServices()` (`src/citizen/services/serviceFactory.ts`)  

| Capability | Frontend Implementation | Backend Dependency | Verified Contract Available | Current Status | Remaining Requirement |
|---|---|---|---|---|---|
| Evidence Upload Capability Discovery | `LIVE_CAPABILITY_AVAILABILITY.evidenceUpload` (`state: 'unsupported'`), `50 MiB` UX pre-check | Authoritative server limits, allowed MIME allowlist, upload feature flags | No | `READY FOR VERIFIED CONTRACTS / UNAVAILABLE` | Health/capability schema & server upload constraints |
| Authorized File Upload (`transferState`) | `transferState` enum (`local_only`..`upload_uncertain`), in-memory `fileMapRef` | Upload init/multipart or pre-signed URL, auth token/cookie, `serverEvidenceId` | No | `READY FOR VERIFIED CONTRACTS / UNAVAILABLE` | HTTP method, URL, payload envelope, max upload timeout |
| Upload Uncertainty & Reconciliation | Distinct `'upload_uncertain'` state; zero blind auto-retry | Idempotent retry key & upload status lookup endpoint | No | `READY FOR VERIFIED CONTRACTS / UNAVAILABLE` | Reconciliation lookup schema & deduplication semantics |
| Evidence-Statement Association Persistence | `linkedStatementIds[]`, `associatedWithGrievance`, `toggleAttachmentStatementLink` | Turn/grievance attachment linking persistence schema | No | `READY FOR VERIFIED CONTRACTS / UNAVAILABLE` | Mutable association API & concurrency/version rules |
| Malware / Security Scan Status | Honest local-validation-only disclosure; never claims safety | Server AV scan states (`clean`, `quarantined`, `pending`, `failed`) | No | `READY FOR VERIFIED CONTRACTS / UNAVAILABLE` | Scan webhook/poll envelope & quarantine display rules |
| OCR / Document & Media Extraction (`processingState`) | Bounded `32 KiB` local plain-text preview; safe JSX rendering | Async OCR, PDF extraction, media analysis result payloads | No | `READY FOR VERIFIED CONTRACTS / UNAVAILABLE` | Result schema, confidence semantics, untrusted text bounds |
| Evidence-Derived Suggestions | `FutureBackendDocumentSuggestion` boundary (unpopulated) | Orchestrator suggestion hints scoped to statements/evidence | No | `READY FOR VERIFIED CONTRACTS / UNAVAILABLE` | Suggestion schema & explicit citizen accept/reject flow |
| Server Checksum & Integrity Comparison | Optional on-demand client Web Crypto SHA-256 (`<= 25 MiB`) | Authoritative server digest algorithm & preservation receipt | No | `READY FOR VERIFIED CONTRACTS / UNAVAILABLE` | Server SHA-256 format & preservation verification rules |
| Server Evidence Replacement / Removal | Local replacement lineage (`EvidenceReplacementRecord`) & removal confirm dialog | Authorized delete/replace endpoint prior to final submission | No | `READY FOR VERIFIED CONTRACTS / UNAVAILABLE` | Server delete API & post-submission immutability policy |
