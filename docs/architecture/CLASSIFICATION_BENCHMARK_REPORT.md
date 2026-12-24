# CIPHER Four-Category Classification & Integration Benchmark Report

## 1. Automated Pytest Suite Verification

Command executed after final code & test updates:
```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_four_category_benchmark.py tests\test_web_portal_intake_e2e.py tests\test_offline_ai_infrastructure.py tests\test_portal_intake_rebuild.py tests\test_citizen_portal_auth.py tests\test_gmail_intake_flow.py tests\test_telegram_intake_flow.py -q --tb=short
```

Result: **`26 passed`**, **`0 failed`**, `2 warnings` (OpenTelemetry `_logs` & Starlette `HTTP_422_UNPROCESSABLE_ENTITY` deprecation warnings) in `77.93s`.

### Covered Benchmark & Regression Areas
- [`tests/test_four_category_benchmark.py`](file:///d:/CIPHER%20-%20Agentic%20AI/tests/test_four_category_benchmark.py) (7/7 passed):
  - `CYBERCRIME` examples (account hacking, social media impersonation, anonymous threats, unauthorized email access)
  - `ONLINE_FRAUD` examples (UPI fraud, bank support vishing, trading/investment scam, online shopping fraud + helpline `1930`)
  - `WOMEN_SAFETY` examples (stalking, domestic violence, non-consensual intimate images, workplace sexual harassment + helplines `181` & `112`)
  - `CHILD_SAFETY` examples (child cyberbullying, online grooming, school corporal punishment, physical abuse + helpline `1098`)
  - Overlapping/precedence rules (`ONLINE_FRAUD` retained for ordinary UPI scam affecting a woman; `CHILD_SAFETY` + secondary `CYBERCRIME`/`ONLINE_FRAUD`; `WOMEN_SAFETY` + secondary `CYBERCRIME`/`ONLINE_FRAUD` on extortion/image blackmail)
  - `OUT_OF_SCOPE` municipal rejection across English/Hindi/Marathi/Gujarati, ambiguous clarification triggers (`CLARIFICATION_REQUIRED`), and multi-incident separation (`MULTIPLE_INCIDENTS`)
  - Field-dependency checks (UTR never asked on non-financial cybercrime; CSAM upload blocking for `"nude_minor_video.mp4"`; portal API HTTP 400 registration gate on `OUT_OF_SCOPE`)
- [`tests/test_web_portal_intake_e2e.py`](file:///d:/CIPHER%20-%20Agentic%20AI/tests/test_web_portal_intake_e2e.py): Online Sarvam vs Offline Ollama isolation (`sarvam` mocked in Online, zero Sarvam calls in Offline), narrative credential non-blocking (`"changed my password"`), local evidence extraction, field edit, confirmation gate, registration.
- [`tests/test_portal_intake_rebuild.py`](file:///d:/CIPHER%20-%20Agentic%20AI/tests/test_portal_intake_rebuild.py): Identity prefill, one-time question ledger, `ONLINE_FRAUD` mandatory `payment_platform` ordering & `CITIZEN_DOES_NOT_KNOW`, restart persistence, idempotent registration, and no silent fallback.
- [`tests/test_offline_ai_infrastructure.py`](file:///d:/CIPHER%20-%20Agentic%20AI/tests/test_offline_ai_infrastructure.py), [`tests/test_citizen_portal_auth.py`](file:///d:/CIPHER%20-%20Agentic%20AI/tests/test_citizen_portal_auth.py), [`tests/test_gmail_intake_flow.py`](file:///d:/CIPHER%20-%20Agentic%20AI/tests/test_gmail_intake_flow.py), [`tests/test_telegram_intake_flow.py`](file:///d:/CIPHER%20-%20Agentic%20AI/tests/test_telegram_intake_flow.py): Passed including `OUT_OF_SCOPE` rejection checks on legacy municipal examples.

---

## 2. Live Local Stack & Dual-AI Verification

All local services verified returning HTTP `200 OK`:
- FastAPI Backend: `http://127.0.0.1:8012/health` → `200 OK` (`{"status":"ok"}`)
- Vite Web Portal Proxy: `http://127.0.0.1:8443/api/v1/intake/capabilities` → `200 OK`
- Local n8n Instance: `http://127.0.0.1:5678/healthz` → `200 OK` (`{"status":"ok"}`)
- Local Ollama Runtime: `http://127.0.0.1:11434/api/tags` → `200 OK`

### Live Unified Endpoint (`POST http://127.0.0.1:8443/api/v1/intake/unified/classify-and-validate`)

| Test Case | HTTP | Status | `is_supported` | Primary Category | Subcategory / Secondary / Flags |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Instagram hack + password change | 200 | `CLASSIFIED` | `True` | `CYBERCRIME` | `Account hacking and unauthorized account access` |
| ₹12,500 GPay UPI verification scam | 200 | `CLASSIFIED` | `True` | `ONLINE_FRAUD` | `UPI fraud`; `ACTIVE_FINANCIAL_FRAUD_ADVISORY` |
| Workplace stalking | 200 | `SAFETY_ESCALATION` | `True` | `WOMEN_SAFETY` | `Workplace sexual harassment`; `ONGOING_STALKING_OR_SAFETY_RISK`, `WOMEN_SAFETY_RESOURCES` |
| Online manipulation of 13-year-old | 200 | `CLASSIFIED` | `True` | `CHILD_SAFETY` | Secondary `['CYBERCRIME']`; `CHILD_SAFEGUARDING_ACTIVE` |
| Garbage collection & potholes | 200 | `OUT_OF_SCOPE` | `False` | `None` | Rejected safely |
| `"Someone is troubling me online."` | 200 | `CLARIFICATION_REQUIRED` | `True` | `None` | Natural follow-up clarification |

### Live Dual-AI Model Calls (`invoke_portal_llm`)

| Mode / Provider | Case | `is_supported` | `primary_category` | `classification_status` |
| :--- | :--- | :--- | :--- | :--- |
| Online / `Sarvam (sarvam-105b-conversations)` | Supported UPI ₹12,500 scam | `True` | `ONLINE_FRAUD` | `CLASSIFIED` |
| Online / `Sarvam (sarvam-105b-conversations)` | Streetlights & garbage | `False` | `OUT_OF_SCOPE` | `OUT_OF_SCOPE` |
| Offline / `Ollama (qwen3:8b)` | Supported UPI ₹12,500 scam | `True` | `ONLINE_FRAUD` | `CLASSIFIED` |
| Offline / `Ollama (qwen3:8b)` | Streetlights & garbage | `False` | `OUT_OF_SCOPE` | `OUT_OF_SCOPE` |
