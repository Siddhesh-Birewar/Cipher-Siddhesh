"""Shared mandatory citizen identity & contact validation across all 5 CIPHER intake channels.

Enforces one consistent backend registration boundary:
- Full Name (`full_name`)
- Mobile Number (`mobile_number`)
- Email Address (`email`)

All three must be present and valid before a grievance can be registered on:
Web Citizen Portal, Telegram, Gmail, Voice Calls (Dograh), and WhatsApp.

Supports Indian and international names (Unicode scripts, single-word names),
international phone formats normalized to E.164 (preserving the original value),
and standard/international email addresses. Rejects placeholders and empty values.
Preserves CIPHER provenance semantics (`CITIZEN_PROVIDED`, `EXTERNALLY_VERIFIED`)
without falsely marking unverified values as verified.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Literal

MANDATORY_IDENTITY_FIELDS: tuple[str, ...] = ("full_name", "mobile_number", "email")

PROVENANCE_CITIZEN_PROVIDED = "CITIZEN_PROVIDED"
PROVENANCE_EXTERNALLY_VERIFIED = "EXTERNALLY_VERIFIED"

FieldStatus = Literal["VALID", "MISSING", "INVALID", "UNCONFIRMED", "CONFLICT"]

_HTML_TAG_RE = re.compile(r"<[^>]+>")
_PHONE_ALLOWED_RE = re.compile(r"^\+?[\d\s().\-]+$")
# Supports standard ASCII local/domain and Unicode/internationalized email domains.
_EMAIL_RE = re.compile(r"^[^\s@<>\"',;()]+@[^\s@<>\"',;()]+\.[^\s@<>\"',;().]{2,}$", re.UNICODE)

_NAME_PLACEHOLDERS = frozenset(
    {
        "n/a",
        "na",
        "none",
        "nil",
        "null",
        "unknown",
        "anonymous",
        "anon",
        "test",
        "testing",
        "dummy",
        "sample",
        "abc",
        "xyz",
        "asdf",
        "qwerty",
        "name",
        "full name",
        "your name",
        "user",
        "citizen",
        "not provided",
        "not applicable",
        "no name",
    }
)

_EMAIL_PLACEHOLDER_DOMAINS = frozenset(
    {
        "example.com",
        "example.org",
        "example.net",
        "test.com",
        "invalid",
        "invalid.com",
        "none.com",
        "noemail.com",
        "mailinator.com",
    }
)
_EMAIL_PLACEHOLDER_LOCALS = frozenset(
    {"test", "none", "na", "null", "noemail", "nomail", "noreply", "dummy", "fake", "unknown"}
)


@dataclass(slots=True)
class IdentityFieldState:
    field_key: str
    value: str | None = None
    raw_value: str | None = None
    status: FieldStatus = "MISSING"
    provenance: str | None = None
    source: str | None = None
    verified: bool = False
    error_code: str | None = None
    error_message: str | None = None


@dataclass(slots=True)
class MandatoryIdentityResult:
    full_name: IdentityFieldState
    mobile_number: IdentityFieldState
    email: IdentityFieldState
    missing_fields: list[str] = field(default_factory=list)
    invalid_fields: dict[str, str] = field(default_factory=dict)
    unconfirmed_fields: list[str] = field(default_factory=list)
    conflict_fields: list[str] = field(default_factory=list)

    @property
    def is_complete(self) -> bool:
        return (
            self.full_name.status == "VALID"
            and self.mobile_number.status == "VALID"
            and self.email.status == "VALID"
        )

    def as_field_map(self) -> dict[str, IdentityFieldState]:
        return {
            "full_name": self.full_name,
            "mobile_number": self.mobile_number,
            "email": self.email,
        }

    def provenance_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, st in self.as_field_map().items():
            if st.value is not None or st.status in ("UNCONFIRMED", "CONFLICT"):
                out[k] = {
                    "provenance": st.provenance,
                    "source": st.source,
                    "verified": st.verified,
                    "status": st.status,
                }
        return out

    def to_error_detail(self) -> dict[str, Any]:
        field_errors: dict[str, str] = {}
        for k in self.missing_fields:
            label = {
                "full_name": "Full Name",
                "mobile_number": "Mobile Number",
                "email": "Email Address",
            }.get(k, k)
            field_errors[k] = f"{label} is required before registering a grievance."
        for k, msg in self.invalid_fields.items():
            field_errors[k] = msg
        for k in self.unconfirmed_fields:
            if k not in field_errors:
                field_errors[k] = f"Please confirm your {k.replace('_', ' ')} before registering."
        for k in self.conflict_fields:
            if k not in field_errors:
                field_errors[k] = f"Conflicting values detected for {k.replace('_', ' ')}; please confirm the correct value."
        return {
            "error_code": "MANDATORY_IDENTITY_INCOMPLETE",
            "message": (
                "Full Name, Mobile Number, and Email Address must all be present and valid "
                "before a grievance can be registered."
            ),
            "missing_fields": list(self.missing_fields),
            "invalid_fields": dict(self.invalid_fields),
            "unconfirmed_fields": list(self.unconfirmed_fields),
            "conflict_fields": list(self.conflict_fields),
            "field_errors": field_errors,
        }


def validate_full_name(raw: str | None) -> tuple[bool, str | None, str | None, str | None]:
    """Validate human-readable full name (Unicode/Indian scripts, single-word names allowed).

    Returns (is_valid, normalized_name, error_code, error_message).
    """
    if raw is None:
        return False, None, "MISSING_FULL_NAME", "Full name is required."
    cleaned = re.sub(r"\s+", " ", str(raw).strip())
    if not cleaned:
        return False, None, "MISSING_FULL_NAME", "Full name is required."
    if _HTML_TAG_RE.search(cleaned):
        return False, None, "INVALID_FULL_NAME", "Full name must not contain HTML tags."
    if "@" in cleaned:
        return False, None, "INVALID_FULL_NAME", "Please enter your full name, not an email address."
    if len(cleaned) < 2 or len(cleaned) > 160:
        return False, None, "INVALID_FULL_NAME", "Full name must be between 2 and 160 characters."
    if cleaned.lower() in _NAME_PLACEHOLDERS:
        return False, None, "INVALID_FULL_NAME", "Please provide your real full name instead of a placeholder."
    has_letter = any(unicodedata.category(ch).startswith("L") for ch in cleaned)
    if not has_letter:
        return False, None, "INVALID_FULL_NAME", "Full name must contain letters."
    return True, cleaned, None, None


def validate_mobile_number(
    raw: str | None,
    *,
    default_country_code: str | None = None,
) -> tuple[bool, str | None, str | None, str | None]:
    """Validate international mobile number and normalize to E.164 where possible.

    Supports Indian 10-digit numbers (normalized to +91...) and international numbers
    (7-15 digits). Rejects placeholders and repeated-digit dummy values.
    Returns (is_valid, normalized_e164, error_code, error_message).
    """
    if raw is None:
        return False, None, "MISSING_MOBILE_NUMBER", "Mobile number is required."
    original = str(raw).strip()
    if not original:
        return False, None, "MISSING_MOBILE_NUMBER", "Mobile number is required."
    if not _PHONE_ALLOWED_RE.match(original):
        return (
            False,
            None,
            "INVALID_MOBILE_NUMBER",
            "Enter a valid mobile number using digits and an optional leading country code (+).",
        )
    compact = re.sub(r"[\s().\-]+", "", original)
    has_plus = compact.startswith("+")
    digits = compact.lstrip("+")
    if not digits.isdigit():
        return False, None, "INVALID_MOBILE_NUMBER", "Mobile number must contain digits only."
    if len(digits) < 7 or len(digits) > 15:
        return (
            False,
            None,
            "INVALID_MOBILE_NUMBER",
            "Enter a valid phone number containing 7 to 15 digits.",
        )
    # Reject obvious placeholder/repeated-digit values
    if len(set(digits)) == 1:
        return False, None, "INVALID_MOBILE_NUMBER", "Please provide a valid mobile number."
    if digits in {"1234567890", "0123456789", "9876543210", "1234567", "12345678", "123456789"}:
        return False, None, "INVALID_MOBILE_NUMBER", "Please provide a real mobile number instead of a placeholder."

    # Normalize to E.164
    if has_plus:
        return True, f"+{digits}", None, None
    cc = (default_country_code or "").strip().upper()
    # 10-digit Indian mobile starting with 6-9
    if len(digits) == 10 and digits[0] in "6789" and cc in ("", "IN"):
        return True, f"+91{digits}", None, None
    if len(digits) == 12 and digits.startswith("91") and digits[2] in "6789":
        return True, f"+{digits}", None, None
    # General international fallback: preserve leading + when country code already included
    return True, f"+{digits}", None, None


def validate_email_address(raw: str | None) -> tuple[bool, str | None, str | None, str | None]:
    """Validate standard & internationalized email address syntax and normalize whitespace.

    Returns (is_valid, normalized_email, error_code, error_message).
    """
    if raw is None:
        return False, None, "MISSING_EMAIL", "Email address is required."
    original = str(raw).strip()
    if not original:
        return False, None, "MISSING_EMAIL", "Email address is required."
    if len(original) > 254 or any(ch.isspace() for ch in original):
        return False, None, "INVALID_EMAIL", "Enter a valid email address without spaces."
    if not _EMAIL_RE.match(original):
        return False, None, "INVALID_EMAIL", "Enter a valid email address (for example, name@domain.com)."
    local_part, domain_part = original.rsplit("@", 1)
    if not local_part or not domain_part or ".." in domain_part or domain_part.startswith(".") or domain_part.endswith("."):
        return False, None, "INVALID_EMAIL", "Enter a valid email address."
    domain_lower = domain_part.lower()
    local_lower = local_part.lower()
    if domain_lower in _EMAIL_PLACEHOLDER_DOMAINS and local_lower in _EMAIL_PLACEHOLDER_LOCALS:
        return False, None, "INVALID_EMAIL", "Please provide a real email address instead of a placeholder."
    if domain_lower in {"invalid", "invalid.com", "none.com", "noemail.com"}:
        return False, None, "INVALID_EMAIL", "Please provide a valid email address."
    return True, f"{local_part}@{domain_lower}", None, None


def evaluate_mandatory_identity(
    *,
    full_name: str | None,
    mobile_number: str | None,
    email: str | None,
    name_provenance: str | None = None,
    name_source: str | None = None,
    name_verified: bool = False,
    mobile_provenance: str | None = None,
    mobile_source: str | None = None,
    mobile_verified: bool = False,
    mobile_unconfirmed: bool = False,
    email_provenance: str | None = None,
    email_source: str | None = None,
    email_verified: bool = False,
    default_country_code: str | None = None,
) -> MandatoryIdentityResult:
    """Validate all three mandatory identity fields and return structured state + errors."""
    missing: list[str] = []
    invalid: dict[str, str] = {}
    unconfirmed: list[str] = []
    conflicts: list[str] = []

    # Full Name
    ok_name, norm_name, name_code, name_err = validate_full_name(full_name)
    if ok_name:
        name_prov = PROVENANCE_EXTERNALLY_VERIFIED if name_verified else (name_provenance or PROVENANCE_CITIZEN_PROVIDED)
        name_state = IdentityFieldState(
            field_key="full_name",
            value=norm_name,
            raw_value=str(full_name).strip(),
            status="VALID",
            provenance=name_prov,
            source=name_source or "citizen_response",
            verified=bool(name_verified),
        )
    elif name_code == "MISSING_FULL_NAME":
        missing.append("full_name")
        name_state = IdentityFieldState(
            field_key="full_name",
            raw_value=full_name,
            status="MISSING",
            error_code=name_code,
            error_message=name_err,
        )
    else:
        invalid["full_name"] = name_err or "Invalid full name."
        name_state = IdentityFieldState(
            field_key="full_name",
            raw_value=full_name,
            status="INVALID",
            error_code=name_code,
            error_message=name_err,
        )

    # Mobile Number
    ok_mob, norm_mob, mob_code, mob_err = validate_mobile_number(
        mobile_number, default_country_code=default_country_code
    )
    if ok_mob and not mobile_unconfirmed:
        mob_prov = PROVENANCE_EXTERNALLY_VERIFIED if mobile_verified else (mobile_provenance or PROVENANCE_CITIZEN_PROVIDED)
        mob_state = IdentityFieldState(
            field_key="mobile_number",
            value=norm_mob,
            raw_value=str(mobile_number).strip(),
            status="VALID",
            provenance=mob_prov,
            source=mobile_source or "citizen_response",
            verified=bool(mobile_verified),
        )
    elif ok_mob and mobile_unconfirmed:
        unconfirmed.append("mobile_number")
        mob_state = IdentityFieldState(
            field_key="mobile_number",
            value=norm_mob,
            raw_value=str(mobile_number).strip(),
            status="UNCONFIRMED",
            provenance=mobile_provenance or PROVENANCE_CITIZEN_PROVIDED,
            source=mobile_source or "channel_metadata_candidate",
            verified=False,
            error_code="UNCONFIRMED_MOBILE_NUMBER",
            error_message="Please confirm this mobile number before registering.",
        )
    elif mob_code == "MISSING_MOBILE_NUMBER":
        missing.append("mobile_number")
        mob_state = IdentityFieldState(
            field_key="mobile_number",
            raw_value=mobile_number,
            status="MISSING",
            error_code=mob_code,
            error_message=mob_err,
        )
    else:
        invalid["mobile_number"] = mob_err or "Invalid mobile number."
        mob_state = IdentityFieldState(
            field_key="mobile_number",
            raw_value=mobile_number,
            status="INVALID",
            error_code=mob_code,
            error_message=mob_err,
        )

    # Email Address
    ok_email, norm_email, email_code, email_err = validate_email_address(email)
    if ok_email:
        email_prov = PROVENANCE_EXTERNALLY_VERIFIED if email_verified else (email_provenance or PROVENANCE_CITIZEN_PROVIDED)
        email_state = IdentityFieldState(
            field_key="email",
            value=norm_email,
            raw_value=str(email).strip(),
            status="VALID",
            provenance=email_prov,
            source=email_source or "citizen_response",
            verified=bool(email_verified),
        )
    elif email_code == "MISSING_EMAIL":
        missing.append("email")
        email_state = IdentityFieldState(
            field_key="email",
            raw_value=email,
            status="MISSING",
            error_code=email_code,
            error_message=email_err,
        )
    else:
        invalid["email"] = email_err or "Invalid email address."
        email_state = IdentityFieldState(
            field_key="email",
            raw_value=email,
            status="INVALID",
            error_code=email_code,
            error_message=email_err,
        )

    return MandatoryIdentityResult(
        full_name=name_state,
        mobile_number=mob_state,
        email=email_state,
        missing_fields=missing,
        invalid_fields=invalid,
        unconfirmed_fields=unconfirmed,
        conflict_fields=conflicts,
    )


def merge_identity_field(
    *,
    field_key: str,
    existing_value: str | None,
    candidate_value: str | None,
    allow_correction: bool = False,
    default_country_code: str | None = None,
) -> tuple[str | None, FieldStatus, str | None]:
    """Safely update an identity field without overwriting a valid value with empty/malformed data.

    Returns (resulting_value, status, error_message).
    """
    validator = {
        "full_name": validate_full_name,
        "mobile_number": lambda v: validate_mobile_number(v, default_country_code=default_country_code),
        "email": validate_email_address,
    }[field_key]

    ok_cand, norm_cand, _code_cand, err_cand = validator(candidate_value)
    ok_exist, norm_exist, _code_exist, _err_exist = validator(existing_value)

    if not ok_cand:
        if ok_exist:
            return norm_exist, "VALID", err_cand
        return existing_value, ("MISSING" if not (candidate_value or "").strip() else "INVALID"), err_cand

    if ok_exist and norm_exist != norm_cand and not allow_correction:
        return norm_exist, "CONFLICT", f"Conflicting value supplied for {field_key}; please explicitly confirm the change."

    return norm_cand, "VALID", None


def extract_portal_identity(
    *,
    citizen: Any,
    portal_profile: Any | None = None,
) -> MandatoryIdentityResult:
    """Resolve mandatory identity from authenticated Supabase/CitizenPortalProfile records.

    Never accepts browser-supplied values as authoritative.
    """
    raw_name = (
        getattr(portal_profile, "full_name", None)
        or getattr(citizen, "full_name", None)
    )
    raw_mobile = getattr(portal_profile, "mobile_number", None)
    raw_email = getattr(citizen, "email", None)
    country_code = getattr(portal_profile, "country_code", None)
    email_verified = bool(getattr(citizen, "email_verified", False))
    name_source = "citizen_portal_profile" if getattr(portal_profile, "full_name", None) else "supabase_auth_metadata"
    mobile_source = "citizen_portal_profile" if raw_mobile else None
    email_source = "supabase_auth" if email_verified else "citizen_profile"

    return evaluate_mandatory_identity(
        full_name=raw_name,
        mobile_number=raw_mobile,
        email=raw_email,
        name_provenance=PROVENANCE_CITIZEN_PROVIDED,
        name_source=name_source,
        name_verified=False,
        mobile_provenance=PROVENANCE_CITIZEN_PROVIDED,
        mobile_source=mobile_source,
        mobile_verified=False,
        email_provenance=PROVENANCE_EXTERNALLY_VERIFIED if email_verified else PROVENANCE_CITIZEN_PROVIDED,
        email_source=email_source,
        email_verified=email_verified,
        default_country_code=country_code,
    )


def build_whatsapp_phone_candidate(wa_id: str | None) -> dict[str, Any] | None:
    """Convert trusted Meta webhook `wa_id` into an unconfirmed phone candidate."""
    if not wa_id:
        return None
    raw = str(wa_id).strip()
    candidate = raw if raw.startswith("+") else f"+{raw}"
    ok, norm, _code, _err = validate_mobile_number(candidate)
    if not ok or not norm:
        return None
    return {
        "candidate_e164": norm,
        "raw_wa_id": raw,
        "status": "UNCONFIRMED",
        "provenance": PROVENANCE_CITIZEN_PROVIDED,
        "source": "whatsapp_sender_metadata_candidate",
        "verified": False,
    }


def extract_gmail_sender_identity(
    *,
    sender_email: str | None,
    sender_verified: bool = False,
) -> dict[str, Any]:
    """Extract trusted Gmail sender email; never treats display name as verified full name."""
    ok, norm, _code, _err = validate_email_address(sender_email)
    return {
        "email": norm if ok else None,
        "raw_email": sender_email,
        "status": "VALID" if ok else "MISSING",
        "provenance": PROVENANCE_EXTERNALLY_VERIFIED if (ok and sender_verified) else PROVENANCE_CITIZEN_PROVIDED,
        "source": "gmail_sender_header",
        "verified": bool(ok and sender_verified),
        "full_name_status": "MISSING",  # Display name is intentionally never treated as verified full name
        "mobile_number_status": "MISSING",
    }
