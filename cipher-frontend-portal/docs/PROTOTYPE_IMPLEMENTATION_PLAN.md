# CIPHER Prototype Implementation Plan

## Approved scope

- Build on the existing React 19 + TypeScript + Vite + Tailwind application.
- Preserve the existing landing page and citizen portal. Refine and connect them; do not replace or rebuild them.
- Add an Officer Operations Console and an integrated Intelligence Workspace.
- Primary end-to-end demonstration: online financial fraud.
- Secondary workflow: a non-classifier / human-review grievance path to demonstrate that unsupported categories are not silently forced into a supported classifier class.
- Prototype uses clearly labelled seeded/mock data and local persistence where backend services are not connected.

## Product boundary and trust model

CIPHER is an AI-assisted grievance intelligence and workflow prototype. It is not an autonomous police decision-maker.

- AI outputs are recommendations with provenance, confidence/uncertainty and evidence references.
- Officers retain control of consequential decisions.
- No automatic rejection, closure, legal determination, incident merge, statutory FIR registration, financial-fund freeze, bank action, or write to CCTNS/ICJS/NCRP/CFCFRMS/CEIR.
- Historical cases are context, not policy authority.
- Policy Assistant is guidance-only/read-only in this prototype.
- Sensitive identity and evidence are protected; demo data must be synthetic and labelled.
- UI must distinguish Proposed, Confirmed, Verified, Simulated and Pending Integration states.

## Existing foundation to preserve

- Landing page: `src/landing/LandingPage.tsx` and existing chapter components.
- Citizen workflow: `src/App.tsx`, existing screen components under `src/components/screens/`, translations and existing local state.
- Existing citizen case workspace: `src/components/screens/CaseWorkspaceView.tsx`.
- Shared domain types: `src/types/cipher.ts`.
- Existing design language: warm ivory, navy, antique brass, stone surfaces, existing typography and responsive patterns.

Do not replace these areas wholesale. Prefer additive modules and narrowly scoped integration points.

## Prototype architecture

### 1. Application shell and navigation
- Keep landing and citizen portal routes/behaviour intact.
- Add a distinct officer entry point (prototype/demo access clearly labelled).
- Add officer route/shell without exposing officer-only screens through citizen navigation.
- Use role-aware navigation in the prototype; document that production authentication/RBAC is not implemented.

### 2. Officer Operations Console
- Overview dashboard: total queue, unassigned, awaiting review, clarification pending, escalated and recently updated.
- Work queue: search, filters, sort, category, status, urgency, jurisdiction and assignment.
- Case detail: citizen-submitted facts, timeline, evidence inventory, communications and audit/event history.
- Assignment and workflow actions: accept/review, request clarification, assign/reassign (demo-only), record decision/recommendation, escalate for human review and record outcome.
- Every state-changing action produces a visible event in the local demo event log.
- Do not present a local demo action as a real department action.

### 3. Intelligence Workspace
A single officer-facing view attached to a selected grievance, composed of bounded modules:

1. Intake Intelligence: language, intent, extracted entities, missing fields, clarification suggestions and structured intake draft.
2. Crime Classification: recommended V1 cybercrime category and rationale; confidence/uncertainty; human confirmation required.
3. Duplicate Detection & Incident Grouping: distinguish duplicate submission, likely same incident, related pattern/root problem and insufficient evidence. Show candidate evidence and uncertainty. No automatic merge or closure.
4. Case Memory: retrieve synthetic historical examples and aggregate context; clearly label source type and outcome limitations. Never treat precedent as legal authority.
5. Policy Assistant: read-only procedural guidance and required-information checklist with source/provenance placeholders; no permission grants or workflow execution.
6. Evidence Intelligence: evidence inventory, type, citizen description, review state and missing evidence checklist. No claim of forensic verification unless actually performed.
7. Consolidated Intelligence Report: concise synthesis with claim-to-source references, uncertainties, missing information and recommended next review steps.
8. Officer Review: accept/reject/edit AI suggestions, record rationale and proceed through authorised prototype workflow controls.

### 4. Financial-fraud primary demo scenario
Use a synthetic case with a coherent timeline and explicit labels:
- Citizen reports an online financial fraud (for example, UPI/payment deception).
- Intake captures incident date/time, channel, transaction reference, amount, bank/payment provider, beneficiary/UPI ID if safely available, contact method and narrative.
- Missing-information detector flags absent fields; clarification is suggested, not silently invented.
- Classification recommends Online Financial Fraud (V1 target category) with rationale and uncertainty.
- Evidence panel shows synthetic transaction screenshot/receipt metadata and citizen-provided description; never imply original evidence is stored or authenticated by a real backend.
- Duplicate/incident panel shows one or more seeded candidate cases with transparent similarity factors; candidate links are suggestions only.
- Case Memory shows synthetic/historical context labelled by corpus/source and not as a verified outcome unless seeded as such.
- Policy Assistant presents safe, source-labelled procedural guidance and immediate reporting/contact reminders only after legal/content review; do not simulate a bank freeze or police registration.
- Officer can request more information, assign to a demo desk, mark for senior review or record a human review outcome. Each action creates a timeline event.

### 5. Secondary workflow
Include at least one grievance outside the V1 cybercrime classifier scope (e.g. mobile theft) to demonstrate:
- It can be accepted into shared intake.
- It is routed to human review / appropriate configured queue.
- It is not forced into a cybercrime classifier label.
- No unsupported category is silently rejected.

## Data model (prototype)

Use typed, centralised seed data and a small local workflow store. Keep it replaceable by FastAPI/PostgreSQL services later.

Core entities:
- Grievance: id, submittedAt, channel, language, narrative, citizenConfirmedFields, categorySuggestion, status, urgency, jurisdiction, assignedDesk, assignedOfficer.
- ExtractedEvent: id, grievanceId, eventType, eventTime, entities, sourceReferences.
- EvidenceRecord: id, grievanceId, filenameLabel, mediaType, citizenDescription, receivedAt, reviewStatus, sourceType, simulated flag.
- IntelligenceFinding: id, grievanceId, module, finding, confidence/uncertainty, evidenceRefs, generatedAt, reviewState, simulated flag.
- CandidateLink: sourceGrievanceId, candidateGrievanceId, relationType, similarityFactors, confidence, reviewState.
- WorkflowEvent: id, grievanceId, eventType, actorLabel, timestamp, detail, previousStatus, nextStatus, simulated.
- OfficerAssignment: grievanceId, desk, officerLabel, assignedAt, simulated.
- ReviewDecision: grievanceId, decisionType, rationale, actorLabel, timestamp, simulated.

Use discriminated unions/enums for status, finding module, review state and relationship type. Avoid storing unnecessary sensitive personal data in demo fixtures.

## Build sequence

### Phase 0 — Baseline and protection
- Record baseline build and existing navigation behaviour.
- Add a small regression checklist for landing, language selection, citizen intake, evidence preview, review, local submission and case tracking.
- Preserve existing local storage keys and data shape; version migrations if the model changes.
- Establish shared tokens/components only where they reduce duplication.

### Phase 1 — Domain and demo data
- Add typed officer-domain models and synthetic seed fixtures.
- Add deterministic selectors for queue counts, filters and case detail.
- Add a local event/workflow service with explicit simulated mode.
- Keep demo financial-fraud case and secondary human-review case reproducible.

### Phase 2 — Officer Operations Console
- Add officer entry/navigation and shell.
- Implement dashboard, queue, case detail and event timeline.
- Implement local assignment and workflow actions with visible simulated labels.
- Ensure citizen and officer views resolve to the same grievance record in the prototype data layer where feasible.

### Phase 3 — Intelligence Workspace
- Implement the workspace as a set of bounded panels/modules.
- Start with deterministic, seeded intelligence outputs; do not claim live LLM/model execution.
- Include provenance, confidence/uncertainty, missing fields and human review controls.
- Implement consolidated report and review-to-workflow handoff.

### Phase 4 — Citizen/officer lifecycle integration
- Connect citizen-submitted demo grievances to officer queue.
- Reflect officer-created status/events in citizen tracking view using shared local prototype state.
- Ensure event wording clearly distinguishes demo/local actions from official communications.
- Add notification preview/event simulation without claiming SMS, WhatsApp or email delivery.

### Phase 5 — Quality and demo readiness
- Responsive desktop/tablet/mobile layouts.
- Empty, loading, error, restricted and no-match states.
- Accessibility: keyboard navigation, visible focus, semantic headings, labels and contrast.
- Regression test existing citizen portal and landing page.
- Add tests for workflow transitions, role separation, classification boundaries, duplicate-review safeguards and simulated labels.
- Run production build and document known limitations.

## Acceptance criteria

1. Existing landing page remains intact and functional.
2. Existing citizen intake, evidence preview, report review, local submission and tracking remain functional.
3. Citizen-submitted financial-fraud grievance appears in officer queue as the same prototype record.
4. Officer can inspect case details, evidence metadata and event history.
5. Intelligence Workspace presents all specified modules and a consolidated report for the primary financial-fraud scenario.
6. All AI/intelligence outputs are visibly simulated/seeded unless an actual model integration is added and verified.
7. Officer can review suggestions and record demo workflow actions; no consequential action is autonomous.
8. A duplicate candidate is never automatically merged or closed.
9. A secondary out-of-scope grievance is routed to human review rather than forced into a cybercrime class.
10. Officer events appear in citizen tracking as local demo updates, not official department notifications.
11. No claim of live government, bank, police, SMS, WhatsApp, email, evidence-storage or backend integration.
12. Build passes and regression checklist is completed.

## Explicitly deferred

- Production FastAPI/PostgreSQL backend and deployment.
- Production authentication, OIDC, RBAC/ABAC and policy enforcement infrastructure.
- Real LLM, classifier training/inference, embedding/vector database and agent orchestration runtime.
- Real SMS/WhatsApp/email/telephony providers.
- Real evidence object storage, chain-of-custody and forensic verification.
- Live integrations with CCTNS, ICJS, I4C/CFCFRMS, NCRP, banks, telecom, CEIR or government portals.
- Automated legal conclusions, FIR registration, financial freezes, case closure, rejection or incident merging.

## Repository implementation notes

- Current stack from `package.json`: React 19, TypeScript, Vite 8, Tailwind CSS 4, Motion, Three.js / React Three Fiber and Lucide.
- Current application is a frontend prototype with local browser persistence and simulated interactions.
- No backend or production service integration should be implied by this plan.
