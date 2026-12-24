# Google Cloud Console Actions Checklist (User-Owned)

## 1. Already Completed
- **Project:** `CIPHER-Gmail-Intake` (`project=cipher-gmail-intake`).
- **Gmail API:** Enabled and verified live (`getProfile` succeeded).
- **Data Access Scope:** `https://www.googleapis.com/auth/gmail.modify` configured (restricted scope; `https://mail.google.com/` excluded).
- **Local OAuth Authorization:** `thecoresapiens@gmail.com` authorized, encrypted refresh token persisted in `db.dzrbdwvvkeddxljbltzm.supabase.co` (`gmail_accounts = 1`), and live refresh verified.

## 2. Manual Actions Required Once Production Domain & VPS Are Provisioned
1. **Google Auth Platform → Clients (`743981169709-4jf...`):**
   - Add `https://<CIPHER_API_DOMAIN>/api/v1/gmail/oauth/callback` under **Authorized redirect URIs** *(do not regenerate the Client Secret)*.
2. **Google Auth Platform → Branding:**
   - Add `<your-root-domain>` under **Authorized domains** (with Search Console DNS verification).
   - Configure real **Application home page**, **Privacy policy link**, and **Terms of service link**.
3. **Google Auth Platform → Audience & Verification Center:**
   - Publish from `Testing` to `In production` so refresh tokens are not subject to 7-day Testing expiration.
   - Complete Google's restricted-scope verification for `https://www.googleapis.com/auth/gmail.modify` and any required CASA security assessment.
4. **Preserve Existing Token:** Do **not** delete `gmail_accounts` or trigger re-consent until the HTTPS callback is live and verified.
