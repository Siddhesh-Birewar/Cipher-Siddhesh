"""CIPHER Intake Agent: language ID, intent, entity extraction, clarification, and read-back."""

import re

from app.intake.language import detect_language, normalize_text
from app.intake.schemas import GrievanceDraft, MediaAttachment

_CATEGORY_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Road Damage", ("road", "pothole", "potholes", "street", "highway", "footpath", "damaged")),
    ("Water Supply", ("water", "pipe", "leakage", "drinking water", "tap", "supply")),
    ("Electricity", ("electricity", "power", "streetlight", "transformer", "outage", "wire")),
    ("Sanitation & Waste", ("garbage", "waste", "trash", "sanitation", "cleaning", "sweep")),
    ("Drainage", ("drain", "drainage", "sewer", "overflow", "waterlogging", "flood")),
)

_KNOWN_CITIES = (
    "Pune",
    "Mumbai",
    "Delhi",
    "Nagpur",
    "Nashik",
    "Thane",
    "Bengaluru",
    "Bangalore",
    "Chennai",
    "Hyderabad",
    "Kolkata",
    "Ahmedabad",
    "Surat",
    "Jaipur",
    "Lucknow",
)

_CONFIRM_WORDS = {"yes", "y", "confirm", "confirmed", "ok", "okay", "proceed", "submit", "haan", "ha"}
_CANCEL_WORDS = {"no", "n", "cancel", "edit", "change", "stop", "nahi", "na"}


class IntakeAgent:
    """Stateless-per-turn intake processor operating on conversation state & draft."""

    def classify_intent(self, normalized_text: str, state: str, has_media: bool) -> str:
        lowered = normalized_text.lower().strip()
        # Strip optional [Lang] prefix for intent matching
        stripped = re.sub(r"^\[[a-z]+\]\s*", "", lowered)
        tokens = set(re.findall(r"\b\w+\b", stripped))

        if state == "awaiting_confirmation":
            if tokens & _CONFIRM_WORDS:
                return "confirmation_yes"
            if tokens & _CANCEL_WORDS:
                return "confirmation_no"

        if stripped in {"hi", "hello", "hey", "namaste", "namaskar"}:
            return "greeting"

        if has_media and not stripped:
            return "media_attachment"

        if state == "collecting":
            return "clarification_reply"

        return "grievance_report"

    def extract_category(self, normalized_text: str) -> str | None:
        lowered = normalized_text.lower()
        for category, keywords in _CATEGORY_KEYWORDS:
            if any(kw in lowered for kw in keywords):
                return category
        return None

    def extract_location(self, normalized_text: str) -> str | None:
        # Check explicit prepositional phrase first: "in Pune", "at MG Road, Pune", "near Station"
        match = re.search(
            r"\b(?:in|at|near)\s+([A-Za-z][A-Za-z0-9\s,.-]{1,50}?)(?:[.!?]|$)",
            normalized_text,
            flags=re.IGNORECASE,
        )
        if match:
            candidate = match.group(1).strip(" ,.-")
            if candidate:
                return candidate

        for city in _KNOWN_CITIES:
            if re.search(rf"\b{re.escape(city)}\b", normalized_text, flags=re.IGNORECASE):
                return city
        return None

    def process_turn(
        self,
        *,
        original_text: str,
        preferred_language: str | None,
        current_state: str,
        current_draft: GrievanceDraft | None,
        media: MediaAttachment | None,
    ) -> tuple[str, str, str, str, GrievanceDraft, bool]:
        """Process a single citizen turn.

        Returns:
            (reply_text, detected_language, normalized_text, intent, updated_draft, should_register)
        """
        detected_language = detect_language(original_text, preferred_language=preferred_language)
        normalized_text = normalize_text(original_text, detected_language)
        intent = self.classify_intent(normalized_text, current_state, media is not None)

        draft = current_draft.model_copy(deep=True) if current_draft else GrievanceDraft(
            language=detected_language
        )
        draft.language = detected_language

        if media is not None:
            ref = media.file_name or media.file_id
            if ref not in draft.attachments:
                draft.attachments.append(ref)

        if intent == "greeting" and current_state == "idle":
            reply = (
                "Hello! I am the CIPHER Intake Assistant. "
                "Please describe the civic grievance you would like to report "
                "(including the issue and location), or send a photo, PDF, or voice note."
            )
            return reply, detected_language, normalized_text, intent, draft, False

        if intent == "confirmation_yes" and current_state == "awaiting_confirmation":
            return (
                "Thank you for confirming. Registering your grievance now...",
                detected_language,
                normalized_text,
                intent,
                draft,
                True,
            )

        if intent == "confirmation_no" and current_state == "awaiting_confirmation":
            reply = (
                "Grievance registration cancelled. No grievance was registered. "
                "Please send the corrected details whenever you are ready."
            )
            return reply, detected_language, normalized_text, intent, GrievanceDraft(language=detected_language), False

        # Merge newly extracted entities into draft
        if not draft.category:
            draft.category = self.extract_category(normalized_text)
        if not draft.location:
            draft.location = self.extract_location(normalized_text)

        cleaned_desc = re.sub(r"^\[[^\]]+\]\s*", "", normalized_text).strip()
        if cleaned_desc:
            if draft.description:
                draft.description = f"{draft.description}; {cleaned_desc}"
            else:
                draft.description = cleaned_desc

        # If media was sent without text, acknowledge media and ask for details
        if intent == "media_attachment" and not draft.description:
            reply = (
                f"Received your {media.media_type} attachment securely. "
                "Please describe the issue and its location so I can prepare your grievance draft."
            )
            return reply, detected_language, normalized_text, intent, draft, False

        # Missing-information detection
        missing: list[str] = []
        if not draft.category:
            draft.category = "General Civic Grievance" if draft.description else None
        if not draft.description:
            missing.append("a description of the issue")
        if not draft.location:
            missing.append("the location (city/area/landmark)")

        if missing:
            reply = (
                "Thank you. To complete your grievance draft, please provide "
                + " and ".join(missing)
                + "."
            )
            return reply, detected_language, normalized_text, intent, draft, False

        # All required fields present -> read-back & request explicit confirmation
        attachments_line = (
            f"\n- Attachments: {', '.join(draft.attachments)}"
            if draft.attachments
            else ""
        )
        reply = (
            "Please review your grievance draft before registration:\n"
            f"- Category: {draft.category}\n"
            f"- Location: {draft.location}\n"
            f"- Description: {draft.description}\n"
            f"- Language: {draft.language}"
            f"{attachments_line}\n\n"
            "Reply YES to confirm and register this grievance, or NO to cancel."
        )
        return reply, detected_language, normalized_text, intent, draft, False
