# CIPHER Universal Multilingual & Multimodal Intake — Implementation Report

## 1. Architecture Summary

CIPHER uses one shared Python backend authority for multilingual and multimodal grievance processing across the **Web Portal**, **Telegram** (`@CIPHER_Intake_Bot`), and **Gmail** (`thecoresapiens@gmail.com`), while maintaining strict **Online (Sarvam AI)** vs **Offline (Ollama `qwen3:8b`, `faster-whisper`, `PyMuPDF`, `Tesseract`, `glm-ocr:latest`, `nomic-embed-text:v1.5`)** isolation and **zero citizen-controlled category selection**.

- **Input vs. Response Language Separation:** Incoming text, transcript, and document languages (`source_language`, `transcription_language`, `document_languages`) are tracked independently from `preferred_response_language`, allowing citizens to submit Hindi/English/mixed-script messages or English receipts while keeping their selected response language (e.g., Marathi).
- **Local Verified Registry:** [`app/intake/language_registry.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/language_registry.py) serves `GET /api/v1/intake/languages` strictly from local verified metadata without making remote translation API calls.

---

## 2. Central Language Registry & Verified Capability Matrices

### Advertised Languages in Primary Picker (`count = 10`)

| Code | BCP-47 | Language | Script | Online Sarvam (LLM / `mayura:v1` / `saaras:v4` STT / TTS / Doc-OCR) | Offline LLM (`qwen3:8b`) | Offline STT (`faster-whisper` Small) | Offline Native PDF (`PyMuPDF`) | Offline Tesseract OCR (`eng/hin/mar`) | Offline `glm-ocr:latest` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `en` | `en-IN` | English | Latin | Supported (`bulbul:v4` TTS) | Supported | Supported | Supported | **True** (`eng`) | Supported |
| `hi` | `hi-IN` | हिन्दी (Hindi) | Devanagari | Supported (`bulbul:v4` TTS) | Supported | Supported | Supported | **True** (`hin`) | Supported |
| `mr` | `mr-IN` | मराठी (Marathi) | Devanagari | Supported (`bulbul:v4` TTS) | Supported | Supported | Supported | **True** (`mar`) | Supported |
| `gu` | `gu-IN` | ગુજરાતી (Gujarati) | Gujarati | Supported (`bulbul:v4` TTS) | Supported | Supported (review advised) | Supported | **False** | Supported |
| `bn` | `bn-IN` | বাংলা (Bengali) | Bengali | Supported (`bulbul:v4` TTS) | Supported | Supported (review advised) | Supported | **False** | Supported |
| `ta` | `ta-IN` | தமிழ் (Tamil) | Tamil | Supported (`bulbul:v4` TTS) | Supported | Supported (review advised) | Supported | **False** | Supported |
| `te` | `te-IN` | తెలుగు (Telugu) | Telugu | Supported (`bulbul:v4` TTS) | Supported | Supported (review advised) | Supported | **False** | Supported |
| `kn` | `kn-IN` | ಕನ್ನಡ (Kannada) | Kannada | Supported (`bulbul:v4` TTS) | Supported | Supported (review advised) | Supported | **False** | Supported |
| `ml` | `ml-IN` | മലയാളം (Malayalam) | Malayalam | Supported (`bulbul:v3` TTS) | Supported | Supported (review advised) | Supported | **False** | Supported |
| `pa` | `pa-IN` | ਪੰਜਾਬੀ (Punjabi) | Gurmukhi | Supported (`bulbul:v4` TTS) | Supported | Supported (review advised) | Supported | **False** | Supported |

- **Unadvertised Entry (`advertised_in_picker = False`):** `ur` (`ur-IN`, Urdu, Perso-Arabic) is present in the registry with `translation_model = "sarvam-translate:v1"`, `voice_tts = False`, and `ocr_tesseract = False`, and is excluded from the default picker with explicit limitations.

---

## 3. Automatic Language Detection, Transliteration & Code-Switching

Implemented in [`app/intake/language_detector.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/language_detector.py) and exposed via `POST /api/v1/intake/unified/detect-language`:
- **Native Scripts:** Accurately distinguishes all 10 picker languages + Urdu, excluding shared Indic sentence punctuation Danda/Double Danda (`U+0964`–`U+0965`) from Devanagari matching so Bengali and Punjabi sentences remain clean non-mixed detections (`bn-IN`, `pa-IN`).
- **Transliteration:** Identifies Hinglish (`hi-IN`, `latin_transliterated`), Roman Marathi (`mr-IN`, `latin_transliterated`), and Roman Gujarati (`gu-IN`, `latin_transliterated`) instead of misclassifying them as plain English.
- **Code-Switching:** Preserves mixed-script and English technical terms (`UPI`, `Google Pay`, `Instagram`, `account`, `hack`) with `is_code_switched = True` and `detected_languages` listing both languages without overriding `effective_response_language`.
- **Ambiguous / Short Inputs:** Messages such as `"yes"`, `"OK"`, `"12345"` mark `is_ambiguous = True` and retain the citizen's persisted `preferred_language`.

---

## 4. Multimodal Fusion, Discrepancy Preservation & Document Extraction

Implemented in [`app/intake/multimodal_fusion.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/multimodal_fusion.py), [`app/evidence/extractors.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/evidence/extractors.py), [`app/intake/dual_ai.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/dual_ai.py), [`app/intake/portal_service.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/portal_service.py), and [`app/intake/portal_routes.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/portal_routes.py):
- **Original-Content Preservation:** Document text, transcripts, and citizen statements remain separate; untrusted document/transcript text passes through `sanitize_untrusted_text()` prior to field candidate extraction (`extract_evidence_candidates`) and LLM prompting.
- **Discrepancy Preservation:** `fuse_multimodal_fields()` populates missing structured fields (such as `transaction_or_ref_id`, `payment_platform`) with provenance (`source`, `ref`, `language`), **never overwrites** an existing citizen-supplied value, and emits explicit discrepancy records (e.g., citizen text ₹15,000 vs. receipt ₹12,000) passed to the LLM and surfaced in `provider_status["discrepancies"]`.
- **Per-Page PDF & Image Language Metadata:** `extract_pdf_bytes()` and `extract_image_bytes()` run `detect_text_language()` on extracted content and record per-page `detected_language` in `page_metadata`, with `CORRUPT_PDF`, `PASSWORD_PROTECTED_PDF`, and CSAM upload blocks enforced.
- **Voice Ingestion Validation & Strict Isolation:** `transcribe_voice_clip()` rejects empty/oversized audio (`HTTP 400`), detects spoken/transcript `detected_languages` & `is_code_switched`, preserves original audio evidence on provider unavailability (`HTTP 503`), and enforces strict Online (`Sarvam STT`) vs Offline (`faster-whisper`) isolation.

---

## 5. Verification Results (Observed After Final Edit)

### Automated Pytest Suite (8 Modules)
```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_multilingual_multimodal_intake.py tests\test_four_category_benchmark.py tests\test_web_portal_intake_e2e.py tests\test_offline_ai_infrastructure.py tests\test_portal_intake_rebuild.py tests\test_citizen_portal_auth.py tests\test_gmail_intake_flow.py tests\test_telegram_intake_flow.py -q --tb=short
```
- Result: **`31 passed, 0 failed`** (`72.67s`, 2 deprecation warnings).

### Live Stack & Cross-Lingual Verification (`127.0.0.1`)
- **Service Health (`200 OK`):** FastAPI (`:8012/health`), Vite Portal (`:8443/api/v1/intake/capabilities`, `:8443/api/v1/intake/offline/health`), n8n (`:5678/healthz`), Ollama (`:11434/api/tags`).
- **Live Registry & Detection:** `GET /api/v1/intake/languages` returned `10` verified languages from `local_verified_registry`; `POST /api/v1/intake/unified/detect-language` correctly classified all 10 native scripts (`en, hi, mr, gu, bn, ta, te, kn, ml, pa`), Hinglish (`hi-IN` `latin_transliterated`), code-switched Hindi+English (`mixed`), and short `"OK"` (`is_ambiguous=True`, preserving Marathi).
- **Live Classification + Fusion (`POST /api/v1/intake/unified/classify-and-validate`):**
  - Marathi ₹15,000 complaint + English ₹12,000 UTR receipt → `ONLINE_FRAUD`, `fused_amt=15000`, `utr=UTR77889900`, `discrepancies=1`.
  - Hindi workplace stalking complaint → `WOMEN_SAFETY` (`SAFETY_ESCALATION`).
  - Gujarati municipal pothole/garbage complaint → `OUT_OF_SCOPE` (`supported=False`).
  - Tamil bank fraud complaint → `ONLINE_FRAUD`.
- **Local Modalities Readiness:** `qwen3:8b = True`, `glm-ocr:latest = True`, `faster-whisper small = True`, `Tesseract = True` (`['eng', 'hin', 'mar']`), `PyMuPDF` multi-page extraction verified (`page_langs=['en-IN']`).
- **Live Cross-Lingual Dual-AI (`invoke_portal_llm`):**
  - **Online (`Sarvam sarvam-105b-conversations`):** Marathi preference + Hindi input → `ONLINE_FRAUD`, replied in Marathi (`mr-IN`); Hindi preference + Hinglish input → `CYBERCRIME`, replied in Hindi (`hi-IN`) preserving `Instagram`.
  - **Offline (`Ollama qwen3:8b`):** Hindi preference + Hinglish input → `CYBERCRIME`, replied in Hindi (`hi-IN`); Marathi preference + Hindi input → `ONLINE_FRAUD` (replied in Hindi Devanagari — documented below).

---

## 6. Files Added & Modified

- **Added:**
  - [`app/intake/language_registry.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/language_registry.py)
  - [`app/intake/language_detector.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/language_detector.py)
  - [`app/intake/multimodal_fusion.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/multimodal_fusion.py)
  - [`tests/test_multilingual_multimodal_intake.py`](file:///d:/CIPHER%20-%20Agentic%20AI/tests/test_multilingual_multimodal_intake.py)
  - [`docs/architecture/MULTILINGUAL_MULTIMODAL_IMPLEMENTATION_REPORT.md`](file:///d:/CIPHER%20-%20Agentic%20AI/docs/architecture/MULTILINGUAL_MULTIMODAL_IMPLEMENTATION_REPORT.md)
- **Modified:**
  - [`app/classification/four_category.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/classification/four_category.py)
  - [`app/intake/field_registry.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/field_registry.py)
  - [`app/evidence/extractors.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/evidence/extractors.py)
  - [`app/intake/dual_ai.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/dual_ai.py)
  - [`app/intake/portal_service.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/portal_service.py)
  - [`app/intake/portal_routes.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/intake/portal_routes.py)
  - [`app/notifications/i18n.py`](file:///d:/CIPHER%20-%20Agentic%20AI/app/notifications/i18n.py)

---

## 7. Honest Operational Limitations Observed

1. **Offline Devanagari Cross-Script Switching (`qwen3:8b`):** In live Offline verification, when given a Hindi Devanagari input while `preferred_response_language = "Marathi"`, `qwen3:8b` correctly classified `ONLINE_FRAUD` but replied in Hindi rather than Marathi (whereas Online Sarvam `sarvam-105b-conversations` strictly replied in Marathi).
2. **Offline OCR Language Packs:** Local Tesseract only has `eng`, `hin`, and `mar` traineddata installed; scanned images in Gujarati, Bengali, Tamil, Telugu, Kannada, Malayalam, Punjabi, or Urdu must use `glm-ocr:latest` or native PDF text extraction in Offline mode.
3. **Emergency Guidance Localization (`four_category.py`):** Localized emergency safety strings currently cover `en`, `hi`, `mr`, and `gu`, falling back cleanly to English safety helpline guidance (`112`, `181`, `1098`, `1930`) for other languages.
4. **Live End-to-End Voice & Channel Note:** Telegram (`Workflow 02`), Gmail (`Workflow 03`), and Web Portal live audio file transcription were verified via contract/error-recovery unit tests and local service readiness (`Whisper Small` cached, `Sarvam` configured); live spoken audio files and live Telegram/Gmail message roundtrips were not separately triggered in this run.
