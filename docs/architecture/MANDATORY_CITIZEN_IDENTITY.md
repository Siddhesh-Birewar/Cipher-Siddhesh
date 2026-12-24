# CIPHER Mandatory Citizen Identity & Contact Enforcement (All 5 Channels)

All five CIPHER grievance intake channels enforce one shared backend registration requirement before a grievance record can be created:

- **Full Name (`full_name`)** — Unicode / Indian scripts / single-word names allowed; placeholders, HTML tags, digits-only, and email addresses rejected.
- **Mobile Number (`mobile_number`)** — Indian 10-digit (`+91...`) and international phone formats (7–15 digits) normalized to E.164 while preserving the original input; repeated-digit/placeholder numbers rejected.
- **Email Address (`email`)** — Standard and internationalized (IDN) email syntax supported; whitespace trimmed; placeholder addresses rejected.

## Shared Validator & Registration Boundary
- **Source of truth:** `app/intake/mandatory_identity.py`
  - `validate_full_name`, `validate_mobile_number`, `validate_email_address`
  - `evaluate_mandatory_identity` → returns structured `MANDATORY_IDENTITY_INCOMPLETE` error payload (`missing_fields`, `invalid_fields`, `unconfirmed_fields`, `conflict_fields`, `field_errors`)
  - `merge_identity_field` → never overwrites a previously accepted valid value with empty/malformed data; flags conflicting changes unless explicitly corrected.
  - Provenance constants: `CITIZEN_PROVIDED`, `EXTERNALLY_VERIFIED` (only when actually verified by a trusted auth provider).

## Channel-Specific Behavior

| Channel | Trusted Source | User Prompting / Confirmation | Backend Enforcement Point |
| :--- | :--- | :--- | :--- |
| **Web Citizen Portal** | Authenticated Supabase Auth session + `CitizenPortalProfileRecord` (`extract_portal_identity`). Browser-supplied values are not authoritative. | Read-only **Verified Account Identity** card in `ReviewSurface.tsx`; prompts to update profile if any field is missing. | `app/intake/portal_service.py` (`confirm_and_register`) |
| **Telegram** | None assumed from username/display name. | Multi-turn state machine: `identity_name` → `identity_phone` → `identity_email` → `incident_description`. | `app/conversation/manager.py` (`_register_grievance_idempotent`) & `app/registration/service.py` |
| **Gmail** | Sender email header extracted as `CITIZEN_PROVIDED` / `gmail_sender_header` (unverified unless `sender_verified=True`). Display name is never treated as verified full name. | Missing `full_name` and `mobile_number` remain required; case stays incomplete until supplied via follow-up. | `app/gmail/ingestion_service.py`, `app/conversation/manager.py`, `app/registration/service.py` |
| **Voice Calls (Dograh)** | None assumed. | Conversationally collects and validates name, mobile number, and email in caller's language before final confirmation. Disconnects never register. | `app/intake/voice_agent/service.py` (`evaluate_voice_turn`, `register_voice_grievance`) |
| **WhatsApp** | Meta webhook `wa_id` stored strictly as an `UNCONFIRMED` phone candidate (`build_whatsapp_phone_candidate`). | Must confirm phone number and supply full name + email before registration. | `app/intake/whatsapp_cloud.py`, `app/conversation/manager.py`, `app/registration/service.py` |

## Database Compatibility
No destructive schema changes required. Existing `citizen_name` and `citizen_email` columns on `conversations`/`grievances` and `full_name`/`mobile_number` on `citizen_portal_profiles` are reused; normalized `mobile_number`, `mobile_number_raw`, and field-level `identity_fields` provenance are stored in `collected_fields_json` / `provenance_json`.

## Verification
- `tests/test_mandatory_identity_all_channels.py`: **11 passed**
- Regression suites (`voice_agent`, `language_switcher`, `child_safety`, `whatsapp_cloud`, `whatsapp_fastapi_webhook`, `citizen_portal_auth`): **62 passed**
