# CIPHER — Citizen Portal Authentication Implementation Report

**Date:** 2026-12-16
**Scope:** Phase 4.1 — Citizen Portal Registration, ALTCHA Verification, Email Activation, Login, Password Recovery, Isolated Profile Persistence, RLS & Route Protection.
**Exclusions Enforced:** Zero SMS/phone OTP, zero grievance intake/AI submission changes, zero modifications to Telegram (`02`), Gmail (`03`), WhatsApp (`05`), or shared grievance engine (`00`).

---

## 1. Frontend Files Created / Modified (`D:\CIPHER - Frontend`)
- [`vite.config.ts`](file:///D:/CIPHER%20-%20Frontend/vite.config.ts): Added `/api` proxy to `http://127.0.0.1:8012`.
- [`src/citizen/auth/geoData.json`](file:///D:/CIPHER%20-%20Frontend/src/citizen/auth/geoData.json): Versioned dataset (`2026.12.1`) containing 20 countries (default `India`) and all **36 Indian States & Union Territories** with **785 districts**.
- [`src/citizen/auth/supabaseClient.ts`](file:///D:/CIPHER%20-%20Frontend/src/citizen/auth/supabaseClient.ts): Singleton Supabase Auth client (`VITE_SUPABASE_URL` + `VITE_SUPABASE_ANON_KEY` only; `persistSession: true`, `autoRefreshToken: true`).
- [`src/citizen/auth/authTypes.ts`](file:///D:/CIPHER%20-%20Frontend/src/citizen/auth/authTypes.ts): Profile/geo types and `sanitizeNextPortalPath()` preventing open redirects.
- [`src/citizen/auth/AuthContext.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/auth/AuthContext.tsx): Single `onAuthStateChange` session manager + profile loader.
- [`src/citizen/auth/authCopy.ts`](file:///D:/CIPHER%20-%20Frontend/src/citizen/auth/authCopy.ts): Complete `en`, `hi`, `mr` localization dictionary for all auth screens.
- [`src/citizen/auth/AuthShell.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/auth/AuthShell.tsx): CIPHER-branded auth layout (deep navy `#17283E`, warm ivory `#F8F7F3`, antique gold `#7D5D2E`, `CipherLogoMark`, language selector).
- [`src/citizen/auth/RegisterPage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/auth/RegisterPage.tsx): 4-section registration form (Sections A–D) with country-dependent India/NRI address & phone validation and official `<altcha-widget>`.
- [`src/citizen/auth/LoginPage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/auth/LoginPage.tsx): Email/password sign-in, show/hide password, unverified account resend action, forgot-password & register links.
- [`src/citizen/auth/ActivationPages.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/auth/ActivationPages.tsx): `ActivationPendingPage`, `ActivateCallbackPage` (password creation + strength meter + activation completion), `ForgotPasswordPage`, `ResetPasswordPage`.
- [`src/citizen/routes.ts`](file:///D:/CIPHER%20-%20Frontend/src/citizen/routes.ts) & [`src/citizen/CitizenApp.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/CitizenApp.tsx): Added `/auth/login`, `/auth/register`, `/auth/pending`, `/auth/activate`, `/auth/forgot-password`, `/auth/reset-password`; enforced route protection on `conversation`, `grievances`, `case-detail`, `updates`, and `profile` without flashing unauthenticated content.
- [`src/citizen/pages/ProfilePage.tsx`](file:///D:/CIPHER%20-%20Frontend/src/citizen/pages/ProfilePage.tsx): Authenticated profile view/edit, Supabase email-change flow, contact-only mobile notice, UI language switcher, and Sign Out.

---

## 2. Backend Files, Endpoints & Database Migration (`D:\CIPHER - Agentic AI`)
- [`app/citizen/geo_data.json`](file:///D:/CIPHER%20-%20Agentic%20AI/app/citizen/geo_data.json): Authoritative versioned geo dataset (`2026.12.1`).
- [`app/config.py`](file:///D:/CIPHER%20-%20Agentic%20AI/app/config.py): Added `altcha_hmac_key` (`SecretStr`), `altcha_challenge_ttl_seconds`, `altcha_max_number`, `portal_base_url`.
- [`app/db/models.py`](file:///D:/CIPHER%20-%20Agentic%20AI/app/db/models.py): Added `CitizenPortalProfileRecord` and `AltchaConsumedChallengeRecord`.
- [`alembic/versions/0015_citizen_portal_auth.py`](file:///D:/CIPHER%20-%20Agentic%20AI/alembic/versions/0015_citizen_portal_auth.py): Additive migration applied to production Supabase (`alembic_version = '0015_citizen_portal_auth'`).
- [`app/citizen/portal_auth.py`](file:///D:/CIPHER%20-%20Agentic%20AI/app/citizen/portal_auth.py) & [`app/main.py`](file:///D:/CIPHER%20-%20Agentic%20AI/app/main.py):
  - `GET /api/v1/citizen/auth/geo`
  - `GET /api/v1/citizen/auth/altcha/challenge` (official `altcha==2.6.0` `create_challenge_v1`, fails closed if `ALTCHA_HMAC_KEY` is absent)
  - `POST /api/v1/citizen/auth/register` (verifies ALTCHA PoW cryptographically via `verify_solution_v1`, enforces single-use replay protection in `altcha_consumed_challenges`, validates all 4 sections, creates user via Supabase Auth Admin `/auth/v1/invite` redirecting to `/#/portal/auth/activate`, persists `citizen_portal_profiles`)
  - `POST /api/v1/citizen/auth/resend-activation` (privacy-preserving)
  - `POST /api/v1/citizen/auth/activate-complete` (requires confirmed Supabase JWT; transitions `PENDING_ACTIVATION` → `ACTIVE`)
  - `GET /api/v1/citizen/auth/profile` & `PUT /api/v1/citizen/auth/profile` (JWT-verified, own-UUID scoped)

---

## 3. Supabase Tables & Row Level Security
- **`public.citizen_portal_profiles`:** Keyed by `auth_user_id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE`, with `ck_cpp_india_address` constraint and `trg_cpp_protect_cols` trigger preventing authenticated users from mutating `auth_user_id` or `profile_status`.
  - RLS enabled: `citizen_portal_profiles_select_own` (`SELECT` for `authenticated` where `auth.uid() = auth_user_id`) and `citizen_portal_profiles_update_own` (`UPDATE` for `authenticated` where `auth.uid() = auth_user_id`). All `anon` access revoked; `INSERT`/`DELETE` revoked from `authenticated`.
- **`public.altcha_consumed_challenges`:** RLS enabled with all `anon` and `authenticated` privileges revoked.
- **Live RLS Check:** Verified `GET /rest/v1/citizen_portal_profiles` and `GET /rest/v1/altcha_consumed_challenges` with the `anon` key both return `401 (42501)`.

---

## 4. Verification Results
1. **Frontend Typecheck & Production Build:** `npm run typecheck` (`tsc --noEmit`) and `npm run build` (`vite build`) passed with 0 errors.
2. **Automated Backend & Regression Suite:** `pytest tests/test_citizen_portal_auth.py tests/test_gmail_intake_flow.py tests/test_telegram_intake_flow.py tests/test_workflow_graph_integrity.py -q` → **21 passed, 0 failed**.
3. **Browser UI & Route-Protection Verification (`http://127.0.0.1:8443/`):**
   - Homepage loads publicly; clicking **Report an Incident** redirects to `#/portal/auth/login?next=%2Fintake`.
   - Direct navigation to `#/portal/grievances` and `#/portal/profile` redirects to `#/portal/auth/login`.
   - Registration form validates India State→District dependency (`Maharashtra → Pune`, switching to `Karnataka` resets district), international switch (`United States` hides State/District, switches to `ZIP Code` + `+1`), renders the ALTCHA PoW widget, and passes mobile (`390×844`) layout with zero horizontal overflow and zero console/network errors.

---

## 5. Manual Supabase Dashboard / SMTP Checks & Pending Live Email Tests
To complete **live end-to-end email activation (Tests A–F)** with a real inbox:
1. In **Supabase Dashboard → Authentication → URL Configuration**, ensure `http://127.0.0.1:8443/**` is listed in **Redirect URLs**.
2. In **Supabase Dashboard → Authentication → Email Templates → Invite user**, customize the template with CIPHER Citizen Portal branding if desired (keep `{{ .ConfirmationURL }}`).
3. In **Supabase Dashboard → Authentication → Providers → Email**, optionally disable public self-signup (`disable_signup = true`) once verified that only the backend Admin API `/auth/v1/invite` creates portal accounts, and confirm SMTP delivery limits/configuration for production email sending.
4. Complete the interactive ALTCHA PoW click in your browser on `#/portal/auth/register` (automated agents cannot click bot-check widgets per safety policy) to submit a real test registration, click the received activation email link, set a password, log in, refresh, and test profile updates & cross-account isolation.
