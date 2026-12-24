# CIPHER Voice Intake Agent — Dograh, Twilio, Sarvam & n8n Setup

## Architecture
```
Caller (PSTN / Trial — pending Twilio incoming number provisioning)
  → Twilio (Account SID <TWILIO_ACCOUNT_SID> — Trial, 0 incoming numbers)
  → Cloudflare Quick Tunnel (active: https://placing-motivation-fax-personality.trycloudflare.com -> HTTP 200)
  → Dograh Local (UI: http://localhost:3010, API: http://127.0.0.1:8000, ENABLE_TELEMETRY=false)
  → Workflow: "CIPHER Multilingual Citizen Grievance Voice Agent" (ID: 1, v3 published, 8 nodes, 8 edges)
  → Sarvam AI (3 separate BYOK connections: STT saaras:v3 | LLM sarvam-105b-conversations | TTS bulbul:v3)
  → Dograh HTTP API Tool: register_voice_grievance (credential: CIPHER Voice Webhook Token / X-Voice-Agent-Token)
  → n8n Workflow: "CIPHER - Voice Agent Grievance Registration" (ID: 4amRnPrH5aGF7fGX)
      POST http://host.docker.internal:5678/webhook/cipher-voice-register (timeout: 30s)
  → CIPHER FastAPI (http://127.0.0.1:8012/api/v1/n8n/voice/*, protected by X-N8N-Service-Token + HMAC-SHA256)
  → Supabase PostgreSQL (`conversations`, `grievance_drafts`, `grievances`, `audit_events`, `orchestrator_outbox`)
  → Admin Dashboard Queue / Case Detail (`/queue`, `/cases/{grievance_id}`)
```

## Dograh Configured Resources (Zero Secrets Stored in Docs/Prompts)
- **Workflow:** `CIPHER Multilingual Citizen Grievance Voice Agent`
  - **ID:** `1` (`v3`, published, `VALIDATE is_valid=True errors=[]`)
  - **URL:** `http://localhost:3010/workflow/1?view=canvas`
  - **Graph:** `globalNode` → `startCall` → `agentNode` (Dynamic Intake — 4 domains / 59 exact live subcategories) → `agentNode` (Final Citizen Review & Confirmation Gate) → `agentNode` (Register Grievance — ONLY node bound to `register_voice_grievance`) → 3 `endCall` safe exits.
- **3 Separate Sarvam Provider Connections:**
  - `CIPHER Sarvam STT` (`3fce15b4-791d-4d5e-8370-4103dda5aeef`) — `Call_Agent_Sarvam_SST` → `saaras:v3` (`language="unknown"` auto-detect)
  - `CIPHER Sarvam LLM` (`bb9573a4-b9d3-41d8-a439-f31a274d327c`) — `Call_Agent_Sarvam_LLM` → `sarvam-105b-conversations` (`temperature=0.2`)
  - `CIPHER Sarvam TTS` (`5ab88bd4-6329-4f55-b07f-2773350a10aa`) — `Call_Agent_Sarvam_TTS` → `bulbul:v3` (`voice="shubh"`, `language="hi-IN"`, `speed=1.0`)
  - **Org Default Model Config:** `CIPHER Multilingual Sarvam Stack` (`c01b9fa9-6295-45f5-88d7-2f454d1f8f5c`)
- **Encrypted Webhook Credential:** `CIPHER Voice Webhook Token` (`ce16d24b-acd8-407e-bab4-3e61bd91ac86`, `custom_header`: `X-Voice-Agent-Token`)
- **HTTP API Tool:** `register_voice_grievance` (`b49ed1d6-0c59-4473-933e-396a3222bfba`) → `POST http://host.docker.internal:5678/webhook/cipher-voice-register` (timeout `30000` ms)

## 10-Language Sarvam Real Audio Round-Trip Verification (TTS `bulbul:v3` → STT `saaras:v3`)
All 10 CIPHER languages generated real WAV audio via `Call_Agent_Sarvam_TTS` and were transcribed back with **10/10 exact auto-detected language matches** via `Call_Agent_Sarvam_SST`:

| Language | TTS HTTP | Audio Bytes | STT HTTP | Detected Lang | Match |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `en-IN` | 200 | 94,124 B | 200 | `en-IN` | `True` |
| `hi-IN` | 200 | 127,992 B | 200 | `hi-IN` | `True` |
| `mr-IN` | 200 | 158,098 B | 200 | `mr-IN` | `True` |
| `ta-IN` | 200 | 109,176 B | 200 | `ta-IN` | `True` |
| `te-IN` | 200 | 131,756 B | 200 | `te-IN` | `True` |
| `gu-IN` | 200 | 158,098 B | 200 | `gu-IN` | `True` |
| `ml-IN` | 200 | 139,282 B | 200 | `ml-IN` | `True` |
| `bn-IN` | 200 | 184,440 B | 200 | `bn-IN` | `True` |
| `pa-IN` | 200 | 165,624 B | 200 | `pa-IN` | `True` |
| `kn-IN` | 200 | 112,940 B | 200 | `kn-IN` | `True` |

### Dograh Dynamic TTS Language-Switching Solution
- Inspected `integrations/dograh/api/services/pipecat/service_factory.py` (lines 1217–1258) and installed Pipecat `SarvamTTSService`:
  - Dograh's `language_mapping` covers **all 10 CIPHER languages** (+ `od-IN`), and Pipecat's `Language` enum contains all 10 (`EN`, `HI`, `MR`, `TA`, `TE`, `GU`, `ML`, `BN`, `PA`, `KN`).
  - Installed Pipecat `SarvamTTSService` supports runtime language updates via `await tts_service._update_settings(SarvamTTSSettings(model="bulbul:v3", voice=..., language=Language.XX))`, sending `target_language_code: self._settings.language` on subsequent turns.
  - Dograh's default pipeline initializes `language` once at start and does not automatically emit a runtime settings update.
  - **Implemented (without modifying Dograh internals):**
    - `app/intake/voice_agent/language_switcher.py` (`VoiceLanguageSession`, `apply_tts_language_switch`, sticky language state, explicit mid-call switch detection across all 10 languages, Devanagari Hindi/Marathi disambiguation, code-switching stability, unsupported language/voice safe fallback, verified `bulbul:v3` voice catalog, and provider-failure resilience).
    - `tests/test_voice_language_switcher.py` (26 focused automated tests covering all 10 languages, explicit switching, code-switching, fallbacks, state preservation, and adapter failure handling).

## Live End-to-End Tool & Multi-Turn Verification (Fictional Data Only)
- **Dograh HTTP Tool (`dograh-api-1` → `host.docker.internal:5678` → n8n → FastAPI → Supabase):**
  - Unconfirmed (`citizen_confirmation=false`) → `registered=False`, `status=validation_failed`, `grievance_id=None`
  - Disconnected (`call_disconnected_before_confirmation=true`) → `registered=False`, `status=incomplete_call_disconnected`, `grievance_id=None`
  - Confirmed First Call → `registered=True`, `status=registered`, `grievance_id=CIPHER-20261222-VD8E308`
  - Confirmed Duplicate Replay → `registered=True`, `status=already_registered`, `already_registered=True`, `grievance_id=CIPHER-20261222-VD8E308`
- **Direct n8n E2E:** Unauthenticated call → `HTTP 401`; confirmed call → `CIPHER-20261222-V5D153C` (idempotent replay returns same ID).
- **Dograh Live Multi-Turn Text Chat (Real `CIPHER Sarvam LLM`):**
  - Run 1 (`en_cybercrime`): Handled mobile correction, refused premature registration, prohibited OTP/PIN/password.
  - Run 2 (`hi_online_fraud`): Fluent Hindi dynamic intake, multi-amount summary (`10,000` & `15,000`), stopped at confirmation gate.
  - Run 3 (`mr_women_safety_refuse`): Trauma-informed Marathi, `112`/`181`, respected explicit refusal (zero grievance created).
  - Run 4 (`en_child_safety`): Child safety priority, `1098`/`112`, no-photos/no-videos boundary respected, classified online grooming.

## Live Infrastructure Health
- **Dograh Docker Stack (`main` @ `72985bb`):** `postgres`, `redis`, `minio`, `api` (`HTTP 200`, `ENABLE_TELEMETRY=false`), `ui` (`HTTP 200`, `ENABLE_TELEMETRY=false`), `cloudflared-tunnel` (`https://placing-motivation-fax-personality.trycloudflare.com` → `HTTP 200`).
- **CIPHER Host Services:** FastAPI (`:8012` → `200`), n8n (`:5678` → `200`, Workflow `4amRnPrH5aGF7fGX`), OPA (`:8181` → `200`), Vite Frontend (`:8443` → `200`).

## Remaining External Blockers (Honest Status)
1. **Twilio PSTN Inbound Calling (`BLOCKED`):** Live check against `<TWILIO_ACCOUNT_SID>` confirmed `ACCOUNT_TYPE=Trial`, `STATUS=active`, **`INCOMING_NUMBERS_COUNT=0`**, **`OUTGOING_CALLER_IDS_COUNT=0`**. `+17372508034` is not provisioned on this account. Action required in Twilio Console: claim/provision an eligible Voice-capable incoming number (do not upgrade/purchase without owner authorization), verify bidirectional media streaming permissions, then attach it in Dograh Telephony pointing to the current tunnel URL.
2. **Browser Microphone Audio Capture (`NOT YET TESTED`):** Automated browser subagent is temporarily quota-limited (`RESOURCE_EXHAUSTED 429`) and headless browsers cannot supply a physical microphone. Run **Test Agent → Test Audio** directly in Chrome/Edge at `http://localhost:3010/workflow/1?view=canvas` to test live mic capture and speaker playback.
3. **Security & Child Safety:** Call recording remains disabled by default; OTP/CVV/PIN/password redaction enforced; `CHILD_SAFETY` enforces `NO_CORPUS_AVAILABLE`, restricted access, and zero-AI CSAM quarantine. Rotate any chat-pasted keys before production use.
