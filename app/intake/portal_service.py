"""Core Portal Intake Service: Dual AI, One-Time Question Engine, Evidence, Edit, and Registration."""

import json
import re
import time
import uuid
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ai_runtime.model_manager import AIRuntimeManager
from app.citizen.profile_service import to_profile_out
from app.classification.classifier import CrimeClassifier
from app.classification.four_category import (
    SUPPORTED_PRIMARY_CATEGORIES,
    classify_four_category_deterministic,
    evaluate_safety_triage,
    get_category_label,
    get_out_of_scope_message,
    is_csam_risk_attachment,
)
from app.classification.taxonomy_loader import TaxonomyBundle
from app.intake.field_registry import (
    EVIDENCE_RECOMMENDATIONS,
    build_category_details_objects,
    validate_category_completeness,
)
from app.config import Settings
from app.db.models import (
    CanonicalConversationLinkRecord,
    CitizenProfileRecord,
    ConversationRecord,
    DeliveryOutboxRecord,
    EvidenceAccessLog,
    EvidenceExtractionRecord,
    EvidenceRecord,
    GrievanceConfirmationChallengeRecord,
    GrievanceDraftRecord,
    GrievanceDraftRevisionRecord,
    GrievanceFieldValueRecord,
    GrievanceRecord,
    GrievanceStatusEventRecord,
    IntakeMessageRecord,
    IntakeQuestionLedgerRecord,
    OrchestratorOutboxRecord,
)
from app.evidence.extractors import extract_image_bytes, extract_pdf_bytes
from app.evidence.service import EvidenceQuarantineError, EvidenceService
from app.gmail.attachments import sanitize_attachment_filename, validate_attachment_bytes
from app.gmail.exceptions import GmailAttachmentRejectedError
from app.governance.security import record_audit_event, sanitize_untrusted_text
from app.intake.dual_ai import (
    ProviderUnavailableError,
    invoke_portal_llm_with_trace,
    transcribe_portal_audio,
)
from app.developer_observatory.emitter import ExecutionEventEmitter
from app.intake.language_detector import detect_text_language
from app.intake.multimodal_fusion import extract_evidence_candidates, fuse_multimodal_fields
from app.intake.portal_schemas import (
    ClassificationProposalOut,
    CompletenessSummaryOut,
    EvidenceItemOut,
    IntakeMessageOut,
    IntakeMode,
    PortalDraftSessionOut,
    ProcessingMode,
    QuestionLedgerEntryOut,
    RegistrationResponseOut,
    StructuredFieldsOut,
)
from app.intake.unified_engine import detect_and_redact_sensitive_input
from app.intake.question_ledger import (
    NEVER_ASK_FIELDS,
    OneTimeQuestionEngine,
    compute_applicable_fields,
    is_field_populated,
)
from app.notifications.i18n import resolve_language
from app.orchestrator.master_graph import MasterOrchestrator
from app.test_intake.sarvam_client import SarvamClient


_PLACEHOLDER_FIELD_VALUES = frozenset(
    {
        "unknown",
        "not provided",
        "not mentioned",
        "not specified",
        "none",
        "null",
        "n/a",
        "na",
        "अज्ञात",
        "माहित नाही",
        "पता नहीं",
    }
)

_UNRESOLVED_LOCATION_RE = re.compile(
    r"\b(?:near\s+the\s+mentioned|the\s+mentioned|mentioned|above|same|previous|that|this|earlier|aforementioned)\s+location\b"
    r"|\bas\s+mentioned\b|\bunspecified\b|\bspecified\s+location\b",
    re.IGNORECASE,
)

_LOCATION_FIELD_KEYS = frozenset({"incident_location", "location", "locality", "landmark", "address", "city", "district", "state"})

_SHOPPING_TERMS_RE = re.compile(
    r"\b(?:shopping|marketplace|order|ordered|delivery|delivered|parcel|package|seller|e-?commerce|website\s+order|product|item\s+not\s+received|refund\s+for\s+order|amazon|flipkart|meesho)\b",
    re.IGNORECASE,
)
_UPI_TERMS_RE = re.compile(r"\b(?:upi|gpay|google\s*pay|phonepe|paytm|bhim|collect\s+request|upi\s+request|qr\s+code|vpa)\b", re.IGNORECASE)
_VISHING_TERMS_RE = re.compile(
    r"\b(?:phone\s+call|caller|vishing|impersonat\w*|claiming\s+to\s+be|customer\s+support|bank\s+representative|bank\s+officer|kyc\s+call|telecaller)\b",
    re.IGNORECASE,
)
_SIM_SWAP_TERMS_RE = re.compile(
    r"\b(?:sim\s*swap|sim\s+card|duplicate\s+sim|no\s+signal|lost\s+network|port\s*out|telecom\s+carrier|esim\s+transfer)\b",
    re.IGNORECASE,
)


def is_unresolved_location_reference(val: str | None) -> bool:
    """Return True for deictic/placeholder location phrases that carry no real place."""
    if not val:
        return True
    s = str(val).strip()
    if not s or s.lower() in _PLACEHOLDER_FIELD_VALUES:
        return True
    return bool(_UNRESOLVED_LOCATION_RE.search(s))


def refine_online_fraud_subcategory(
    narrative: str,
    proposed_subcategory: str | None,
) -> tuple[str | None, str | None]:
    """Refine clearly mismatched ONLINE_FRAUD subcategories using ONLY authoritative codes.

    Uses explicit positive AND negative evidence so legitimate SIM_SWAP or
    ONLINE_SHOPPING_FRAUD complaints are never overwritten. Never invents codes.
    """
    text_n = (narrative or "").strip()
    sub = (proposed_subcategory or "").strip().upper() or None
    if not text_n:
        return sub, None
    has_shopping = bool(_SHOPPING_TERMS_RE.search(text_n))
    has_upi = bool(_UPI_TERMS_RE.search(text_n))
    has_vishing = bool(_VISHING_TERMS_RE.search(text_n))
    has_sim_swap = bool(_SIM_SWAP_TERMS_RE.search(text_n))

    # Preserve genuine SIM-swap complaints
    if sub == "SIM_SWAP_RELATED_FINANCIAL_FRAUD" and has_sim_swap:
        return sub, None

    if sub in {"ONLINE_SHOPPING_FRAUD", "OTHER_SUPPORTED_FINANCIAL_DECEPTION", None} and not has_shopping:
        if has_upi:
            return "UPI_FRAUD", "Refined to authoritative UPI_FRAUD (UPI transaction indicators; no shopping/order terms)."
        if has_vishing:
            return "FRAUD_CALLS_AND_VISHING", "Refined to authoritative FRAUD_CALLS_AND_VISHING (impersonation call/vishing indicators)."

    if sub == "SIM_SWAP_RELATED_FINANCIAL_FRAUD" and not has_sim_swap:
        if has_upi and not has_shopping:
            return "UPI_FRAUD", "Refined from SIM_SWAP_RELATED_FINANCIAL_FRAUD to authoritative UPI_FRAUD (no SIM-swap evidence; UPI transaction present)."
        if has_vishing:
            return "FRAUD_CALLS_AND_VISHING", "Refined from SIM_SWAP_RELATED_FINANCIAL_FRAUD to authoritative FRAUD_CALLS_AND_VISHING (no SIM-swap evidence; impersonation call present)."

    return sub, None

_SUMMARY_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "title": "Grievance Draft Summary:",
        "primary": "Primary Category",
        "secondary": "Secondary Classifications",
        "reporter": "Reporter",
        "affected": "Affected Person",
        "problem": "Problem",
        "platform": "Platform / Bank App",
        "location": "Location",
        "date": "Incident Date",
        "time": "Incident Time",
        "loss": "Financial Loss",
        "resolution": "Requested Resolution",
        "evidence": "Evidence Attached",
        "note": "Note: CIPHER intake registration records your grievance for review; it does not automatically lodge an FIR, NCRP, NCW, or POCSO report.",
        "cta": "Click 'Review & Submit' below to verify these details and formally register your grievance.",
        "ready_cta": "When you are ready, click 'Review & Submit' below to confirm and register your grievance.",
    },
    "mr": {
        "title": "तक्रार मसुदा सारांश:",
        "primary": "मुख्य श्रेणी",
        "secondary": "दुय्यम श्रेणी",
        "reporter": "तक्रारदार",
        "affected": "प्रभावित व्यक्ती",
        "problem": "समस्या",
        "platform": "प्लॅटफॉर्म / बँक अ‍ॅप",
        "location": "ठिकाण",
        "date": "घटनेची तारीख",
        "time": "घटनेची वेळ",
        "loss": "आर्थिक नुकसान",
        "resolution": "अपेक्षित मदत",
        "evidence": "जोडलेले पुरावे",
        "note": "टीप: CIPHER नोंदणी तुमच्या तक्रारीची तपासणीसाठी नोंद करते; ती आपोआप FIR, NCRP, NCW किंवा POCSO तक्रार दाखल करत नाही.",
        "cta": "वरील तपशील तपासून तुमची तक्रार औपचारिकरीत्या नोंदवण्यासाठी खालील 'Review & Submit' वर क्लिक करा.",
        "ready_cta": "तुम्ही तयार असाल तेव्हा तक्रार नोंदवण्यासाठी खालील 'Review & Submit' वर क्लिक करा.",
    },
    "hi": {
        "title": "शिकायत मसौदा सारांश:",
        "primary": "मुख्य श्रेणी",
        "secondary": "सहायक श्रेणियाँ",
        "reporter": "शिकायतकर्ता",
        "affected": "प्रभावित व्यक्ति",
        "problem": "समस्या",
        "platform": "प्लेटफ़ॉर्म / बैंक ऐप",
        "location": "स्थान",
        "date": "घटना की तिथि",
        "time": "घटना का समय",
        "loss": "वित्तीय हानि",
        "resolution": "अपेक्षित सहायता",
        "evidence": "संलग्न प्रमाण",
        "note": "नोट: CIPHER पंजीकरण समीक्षा के लिए आपकी शिकायत दर्ज करता है; यह स्वतः FIR, NCRP, NCW या POCSO रिपोर्ट दर्ज नहीं करता।",
        "cta": "इन विवरणों की पुष्टि करके अपनी शिकायत औपचारिक रूप से दर्ज करने के लिए नीचे 'Review & Submit' पर क्लिक करें।",
        "ready_cta": "जब आप तैयार हों, तो अपनी शिकायत की पुष्टि और पंजीकरण के लिए नीचे 'Review & Submit' पर क्लिक करें।",
    },
    "gu": {
        "title": "ફરિયાદ ડ્રાફ્ટ સારાંશ:",
        "primary": "મુખ્ય શ્રેણી",
        "secondary": "ગૌણ શ્રેણીઓ",
        "reporter": "ફરિયાદી",
        "affected": "પ્રભાવિત વ્યક્તિ",
        "problem": "સમસ્યા",
        "platform": "પ્લેટફોર્મ / બેંક એપ",
        "location": "સ્થળ",
        "date": "ઘટનાની તારીખ",
        "time": "ઘટનાનો સમય",
        "loss": "નાણાકીય નુકસાન",
        "resolution": "અપેક્ષિત સહાય",
        "evidence": "જોડાયેલ પુરાવા",
        "note": "નોંધ: CIPHER નોંધણી સમીક્ષા માટે તમારી ફરિયાદ નોંધે છે; તે આપમેળે FIR, NCRP, NCW અથવા POCSO રિપોર્ટ દાખલ કરતી નથી.",
        "cta": "આ વિગતો ચકાસીને તમારી ફરિયાદ સત્તાવાર રીતે નોંધાવવા નીચે 'Review & Submit' પર ક્લિક કરો.",
        "ready_cta": "તમે તૈયાર હોવ ત્યારે ફરિયાદ નોંધાવવા નીચે 'Review & Submit' પર ક્લિક કરો.",
    },
}


def _summary_copy(language: str) -> dict[str, str]:
    code = resolve_language(language).code
    return _SUMMARY_LABELS.get(code) or _SUMMARY_LABELS["en"]


def _utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _is_actual_credential_disclosure(text: str, current_question_key: str | None) -> bool:
    """Allow narrative cybercrime descriptions (e.g., 'changed my password' or 'did not share OTP') while blocking actual disclosed secrets."""
    if not detect_and_redact_sensitive_input(text, current_question_key=current_question_key).detected:
        return False
    if re.search(r"\b(?:\d[ -]*?){13,19}\b", text):
        return True
    if re.search(
        r"\b(upi\s*pin|atm\s*pin|mpin|otp|cvv|cvc|pin|password|passcode)\s*(is|=|:)\s*\S+"
        r"|\b\d{4,8}\s+is\s+my\s+(upi\s*pin|atm\s*pin|mpin|otp|pin|password)\b",
        text,
        re.IGNORECASE,
    ):
        return True
    return False


def _build_cybercrime_schema_snapshot(
    *,
    subcategory_code: str | None,
    fields_dict: dict[str, Any],
    evidence_ids: list[str],
    asked_fields: list[str],
    provenance: dict[str, str],
) -> dict[str, Any] | None:
    """Compute canonical Cybercrime blueprint readiness & NCRP package snapshot."""
    try:
        from app.intake.cybercrime.evaluator import evaluate_cybercrime_completion, merge_field_with_provenance
        from app.intake.cybercrime.schema_types import FieldProvenanceEntry, FieldSource

        prov_map: dict[str, FieldProvenanceEntry] = {}
        for k, v in fields_dict.items():
            if v in (None, ""):
                continue
            raw_src = (provenance.get(k) or "citizen_provided").lower()
            src: FieldSource = (
                "EVIDENCE_EXTRACTED"
                if "document" in raw_src or "transcript" in raw_src
                else ("AI_DERIVED" if "ai" in raw_src else "CITIZEN_PROVIDED")
            )
            merge_field_with_provenance(prov_map, field_key=k, new_value=v, source=src)

        bp, readiness, ncrp = evaluate_cybercrime_completion(
            subcategory_code=subcategory_code,
            fields=fields_dict,
            provenance_map=prov_map,
            evidence_refs=evidence_ids,
            asked_fields=asked_fields,
        )
        return {
            "schema_version": bp.schema_version,
            "subcategory_code": bp.subcategory_code,
            "display_name": bp.display_name,
            "readiness": readiness.model_dump(),
            "ncrp_package": ncrp.model_dump(),
            "provenance": {k: v.model_dump() for k, v in prov_map.items()},
        }
    except Exception:
        return None


def _build_online_fraud_schema_snapshot(
    *,
    subcategory_code: str | None,
    fields_dict: dict[str, Any],
    evidence_ids: list[str],
    asked_fields: list[str],
    provenance: dict[str, str],
    language: str = "en",
) -> dict[str, Any] | None:
    """Compute canonical Online Fraud blueprint readiness, financials & NCRP package snapshot."""
    try:
        from app.intake.cybercrime.evaluator import merge_field_with_provenance
        from app.intake.cybercrime.schema_types import FieldProvenanceEntry, FieldSource
        from app.intake.online_fraud.evaluator import evaluate_online_fraud_completion

        prov_map: dict[str, FieldProvenanceEntry] = {}
        for k, v in fields_dict.items():
            if v in (None, ""):
                continue
            raw_src = (provenance.get(k) or "citizen_provided").lower()
            src: FieldSource = (
                "EVIDENCE_EXTRACTED"
                if "document" in raw_src or "transcript" in raw_src
                else ("AI_DERIVED" if "ai" in raw_src else "CITIZEN_PROVIDED")
            )
            merge_field_with_provenance(prov_map, field_key=k, new_value=v, source=src)

        bp, readiness, ncrp, unique_txs = evaluate_online_fraud_completion(
            subcategory_code=subcategory_code,
            fields=fields_dict,
            provenance_map=prov_map,
            evidence_refs=evidence_ids,
            asked_fields=asked_fields,
            language=language,
        )
        return {
            "schema_version": bp.schema_version,
            "subcategory_code": bp.subcategory_code,
            "display_name": bp.display_name,
            "readiness": readiness.model_dump(),
            "ncrp_package": ncrp.model_dump(),
            "transactions": [t.model_dump() for t in unique_txs],
            "provenance": {k: v.model_dump() for k, v in prov_map.items()},
        }
    except Exception:
        return None


def _build_women_safety_schema_snapshot(
    *,
    subcategory_code: str | None,
    fields_dict: dict[str, Any],
    evidence_ids: list[str],
    asked_fields: list[str],
    provenance: dict[str, str],
    language: str = "en",
) -> dict[str, Any] | None:
    """Compute canonical Women Safety blueprint readiness, safety context & NCRP package snapshot."""
    try:
        from app.intake.cybercrime.evaluator import merge_field_with_provenance
        from app.intake.cybercrime.schema_types import FieldProvenanceEntry, FieldSource
        from app.intake.women_safety.evaluator import evaluate_women_safety_completion

        prov_map: dict[str, FieldProvenanceEntry] = {}
        for k, v in fields_dict.items():
            if v in (None, ""):
                continue
            raw_src = (provenance.get(k) or "citizen_provided").lower()
            src: FieldSource = (
                "EVIDENCE_EXTRACTED"
                if "document" in raw_src or "transcript" in raw_src
                else ("AI_DERIVED" if "ai" in raw_src else "CITIZEN_PROVIDED")
            )
            merge_field_with_provenance(prov_map, field_key=k, new_value=v, source=src)

        bp, readiness, ncrp = evaluate_women_safety_completion(
            subcategory_code=subcategory_code,
            fields=fields_dict,
            evidence_refs=evidence_ids,
            asked_fields=asked_fields,
            language=language,
        )
        return {
            "schema_version": bp.schema_version,
            "subcategory_code": bp.subcategory_code,
            "display_name": bp.display_name,
            "readiness": readiness.model_dump(),
            "ncrp_package": ncrp.model_dump(),
            "provenance": {k: v.model_dump() for k, v in prov_map.items()},
        }
    except Exception:
        return None


class PortalIntakeService:
    """Orchestrates authenticated citizen web intake without duplicating questions."""

    def __init__(
        self,
        *,
        settings: Settings,
        classifier: CrimeClassifier,
        taxonomy_bundle: TaxonomyBundle | None,
        evidence_service: EvidenceService,
        ai_runtime: AIRuntimeManager | None,
        sarvam_client: SarvamClient | None,
        orchestrator: MasterOrchestrator,
        emitter: ExecutionEventEmitter | None = None,
    ) -> None:
        self._settings = settings
        self._classifier = classifier
        self._taxonomy_bundle = taxonomy_bundle
        self._evidence_service = evidence_service
        self._ai_runtime = ai_runtime
        self._sarvam_client = sarvam_client
        self._orchestrator = orchestrator
        self._emitter = emitter
        self._question_engine = OneTimeQuestionEngine()

    async def _get_owned_conversation_and_draft(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
    ) -> tuple[ConversationRecord, GrievanceDraftRecord]:
        conv = (
            await session.execute(
                select(ConversationRecord).where(
                    ConversationRecord.conversation_id == conversation_id,
                    ConversationRecord.channel == "web_portal",
                )
            )
        ).scalar_one_or_none()
        if conv is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Intake session not found.")
        if conv.external_user_id != citizen.citizen_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this intake session.")

        draft = (
            await session.execute(
                select(GrievanceDraftRecord).where(GrievanceDraftRecord.conversation_id == conv.conversation_id)
            )
        ).scalar_one_or_none()
        if draft is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found for intake session.")
        return conv, draft

    def _load_meta_and_fields(self, conv: ConversationRecord, draft: GrievanceDraftRecord) -> tuple[dict[str, Any], dict[str, str | None]]:
        raw_struct = json.loads(draft.structured_grievance_json or "{}")
        meta = raw_struct.get("_portal_meta") or {
            "processing_mode": "offline",
            "online_consent_given": False,
        }
        fields = {
            k: v
            for k, v in raw_struct.items()
            if k != "_portal_meta" and k in StructuredFieldsOut.model_fields
        }
        return meta, fields

    def _save_meta_and_fields(
        self,
        conv: ConversationRecord,
        draft: GrievanceDraftRecord,
        meta: dict[str, Any],
        fields: dict[str, str | None],
    ) -> None:
        payload = dict(fields)
        payload["_portal_meta"] = meta
        draft.structured_grievance_json = json.dumps(payload, ensure_ascii=False)
        conv.collected_fields_json = json.dumps(fields, ensure_ascii=False)
        conv.draft_json = json.dumps(fields, ensure_ascii=False)

    async def _build_session_out(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conv: ConversationRecord,
        draft: GrievanceDraftRecord,
    ) -> PortalDraftSessionOut:
        meta, fields_dict = self._load_meta_and_fields(conv, draft)
        fields_obj = StructuredFieldsOut.model_validate(fields_dict)
        provenance = json.loads(conv.field_provenance_json or "{}")

        class_raw = json.loads(draft.provisional_classification_json or "{}")
        safety_triage = evaluate_safety_triage(
            fields_dict.get("complaint_narrative") or draft.original_complaint_text or "",
            primary_category=class_raw.get("primary_category"),
            language=conv.preferred_language,
        )
        primary_cat = class_raw.get("primary_category")
        if primary_cat not in SUPPORTED_PRIMARY_CATEGORIES:
            primary_cat = None
        is_supported = bool(class_raw.get("is_supported", True))
        if conv.session_state == "OUT_OF_SCOPE" or class_raw.get("classification_status") == "OUT_OF_SCOPE":
            is_supported = False
        classification = ClassificationProposalOut(
            domain_id=class_raw.get("domain_id") or primary_cat,
            group_id=class_raw.get("group_id") or primary_cat,
            subgroup_id=class_raw.get("subgroup_id") or class_raw.get("subcategory"),
            display_label=(
                get_category_label(primary_cat, conv.preferred_language)
                if primary_cat
                else (class_raw.get("display_label") or ("Out of Scope" if not is_supported else "Pending Classification"))
            ),
            status=class_raw.get("classification_status") or class_raw.get("status") or "REQUIRES_CLARIFICATION",
            confidence=float(class_raw.get("classification_confidence") or class_raw.get("confidence") or 0.0),
            human_review_required=bool(class_raw.get("human_review_required", True)),
            taxonomy_configured=bool(self._taxonomy_bundle and not self._taxonomy_bundle.missing_files),
            is_supported=is_supported,
            primary_category=primary_cat,
            subcategory=class_raw.get("subcategory"),
            secondary_categories=list(class_raw.get("secondary_categories") or []),
            classification_reason=class_raw.get("classification_reason"),
            safety_flags=list(class_raw.get("safety_flags") or safety_triage.safety_flags),
            emergency_guidance=safety_triage.emergency_guidance,
            evidence_recommendations=EVIDENCE_RECOMMENDATIONS.get(primary_cat, []) if primary_cat else [],
            missing_clarification=class_raw.get("missing_clarification"),
        )

        ledger_map = await self._question_engine.load_ledger(session, draft_id=draft.draft_id)
        applicable = compute_applicable_fields(classification.group_id, self._taxonomy_bundle)
        if primary_cat:
            cat_comp = validate_category_completeness(
                primary_category=primary_cat,
                fields_dict=fields_dict,
                language=conv.preferred_language,
                intake_mode=conv.intake_mode or "FREEFORM",
            )
            for req_key in cat_comp.get("missing_mandatory_fields", []):
                if req_key not in applicable:
                    applicable.append(req_key)
        await self._question_engine.ensure_ledger_entries(
            session,
            draft_id=draft.draft_id,
            conversation_id=conv.conversation_id,
            applicable_fields=applicable,
        )
        ledger_map = await self._question_engine.load_ledger(session, draft_id=draft.draft_id)

        populated: list[str] = []
        unasked: list[str] = []
        asked_unanswered: list[str] = []
        unknown_fields: list[str] = []
        review_required: list[str] = []

        for key in applicable:
            val = fields_dict.get(key)
            entry = ledger_map.get(key)
            if is_field_populated(val):
                upper_v = str(val).strip().upper()
                if upper_v in {"UNKNOWN", "DECLINED"}:
                    unknown_fields.append(key)
                    review_required.append(key)
                else:
                    populated.append(key)
            elif entry and entry.question_status in {"CITIZEN_DOES_NOT_KNOW", "CITIZEN_DECLINED"}:
                unknown_fields.append(key)
                review_required.append(key)
            elif entry and entry.asked_count > 0:
                asked_unanswered.append(key)
                review_required.append(key)
            else:
                unasked.append(key)

        if conv.grievance_id:
            comp_status = "REGISTERED"
        elif not populated:
            comp_status = "INITIAL"
        elif unasked:
            comp_status = "PARTIAL"
        elif review_required:
            comp_status = "INCOMPLETE_REVIEW_REQUIRED"
        else:
            comp_status = "READY_FOR_REVIEW"

        msg_rows = (
            await session.execute(
                select(IntakeMessageRecord)
                .where(IntakeMessageRecord.conversation_id == conv.conversation_id)
                .order_by(IntakeMessageRecord.id.asc())
            )
        ).scalars().all()

        ev_ids = json.loads(draft.evidence_references_json or "[]")
        ev_items: list[EvidenceItemOut] = []
        blocking_artifacts = 0
        if ev_ids:
            ev_rows = (
                await session.execute(
                    select(EvidenceRecord).where(EvidenceRecord.evidence_id.in_(ev_ids))
                )
            ).scalars().all()
            ext_rows = (
                await session.execute(
                    select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.evidence_id.in_(ev_ids))
                )
            ).scalars().all()
            ext_by_ev = {x.evidence_id: x for x in ext_rows}
            for ev in ev_rows:
                ext = ext_by_ev.get(ev.evidence_id)
                ext_status = ext.artifact_status if ext else ev.processing_status
                if ext and ext.artifact_status in {"PENDING", "QUEUED", "PROCESSING", "FAILED_RETRYABLE"}:
                    blocking_artifacts += 1
                ev_items.append(
                    EvidenceItemOut(
                        evidence_id=ev.evidence_id,
                        original_filename=ev.original_filename,
                        mime_type=ev.detected_mime_type,
                        file_size=ev.file_size,
                        sha256_hash=ev.sha256_hash,
                        evidence_type=ev.evidence_type,
                        processing_status=ev.processing_status,
                        malware_scan_status=ev.malware_scan_status,
                        extraction_status=ext_status,
                        extracted_text=ext.extracted_text if ext else None,
                        extraction_provider=(ext.provider_name or ext.engine_name) if ext else None,
                        created_at=ev.uploaded_at,
                    )
                )

        ledger_out = [
            QuestionLedgerEntryOut(
                field_key=entry.field_key,
                question_status=entry.question_status,
                asked_count=entry.asked_count,
                asked_at=entry.asked_at,
                answer_received=entry.answer_received,
                answer_status=entry.answer_status,
                last_question_text=entry.last_question_text,
            )
            for entry in sorted(ledger_map.values(), key=lambda x: x.id)
        ]

        return PortalDraftSessionOut(
            conversation_id=conv.conversation_id,
            draft_id=draft.draft_id,
            draft_version=draft.draft_version,
            processing_mode=meta.get("processing_mode", "offline"),
            intake_mode="GUIDED" if str(conv.intake_mode or "").upper() == "GUIDED" else "FREEFORM",
            online_consent_given=bool(meta.get("online_consent_given", False)),
            selected_language=conv.preferred_language,
            selected_language_code=conv.preferred_language_code,
            state=conv.state,
            session_state=conv.session_state or "NEW",
            draft_status=conv.draft_status or "ACTIVE",
            blocking_artifacts=blocking_artifacts,
            grievance_id=conv.grievance_id,
            profile=to_profile_out(citizen),
            fields=fields_obj,
            localized_fields=meta.get("localized_fields", {}),
            field_provenance=provenance,
            classification=classification,
            completeness=CompletenessSummaryOut(
                populated_fields=populated,
                remaining_unasked_fields=unasked,
                asked_unanswered_fields=asked_unanswered,
                unknown_fields=unknown_fields,
                review_required_fields=review_required,
                completeness_status=comp_status,  # type: ignore[arg-type]
            ),
            question_ledger=ledger_out,
            current_question_key=conv.current_question_key,
            messages=[
                IntakeMessageOut(
                    message_id=m.message_id,
                    role=m.role,
                    input_type=m.input_type,
                    processing_mode=m.processing_mode,
                    original_text=m.original_text,
                    raw_transcript=m.raw_transcript,
                    corrected_transcript=m.corrected_transcript,
                    transcription_language=m.transcription_language,
                    selected_language=m.selected_language,
                    transcription_provider=m.transcription_provider,
                    stt_request_id=m.stt_request_id,
                    audio_evidence_id=m.audio_evidence_id,
                    processing_status=m.processing_status,
                    error_details=m.error_details,
                    created_at=m.created_at,
                )
                for m in msg_rows
            ],
            evidence=ev_items,
            category_details=build_category_details_objects(
                primary_category=primary_cat,
                secondary_categories=list(class_raw.get("secondary_categories") or []),  # type: ignore[arg-type]
                fields_dict=fields_dict,
            ),
            provider_status={
                "last_provider": meta.get("last_provider"),
                "last_error": meta.get("last_error"),
                "last_source_language": meta.get("last_source_language"),
                "last_script_type": meta.get("last_script_type"),
                "last_is_code_switched": meta.get("last_is_code_switched"),
                "document_languages": meta.get("document_languages", []),
                "discrepancies": meta.get("discrepancies", []),
                "provenance_details": meta.get("provenance_details", {}),
            },
            cybercrime_schema=(
                _build_cybercrime_schema_snapshot(
                    subcategory_code=class_raw.get("subcategory"),
                    fields_dict=fields_dict,
                    evidence_ids=ev_ids,
                    asked_fields=[e.field_key for e in ledger_out if e.asked_count > 0],
                    provenance=provenance,
                )
                if primary_cat == "CYBERCRIME"
                else None
            ),
            online_fraud_schema=(
                _build_online_fraud_schema_snapshot(
                    subcategory_code=class_raw.get("subcategory"),
                    fields_dict=fields_dict,
                    evidence_ids=ev_ids,
                    asked_fields=[e.field_key for e in ledger_out if e.asked_count > 0],
                    provenance=provenance,
                    language=conv.preferred_language,
                )
                if primary_cat == "ONLINE_FRAUD"
                else None
            ),
            women_safety_schema=(
                _build_women_safety_schema_snapshot(
                    subcategory_code=class_raw.get("subcategory"),
                    fields_dict=fields_dict,
                    evidence_ids=ev_ids,
                    asked_fields=[e.field_key for e in ledger_out if e.asked_count > 0],
                    provenance=provenance,
                    language=conv.preferred_language,
                )
                if primary_cat == "WOMEN_SAFETY"
                else None
            ),
        )

    async def create_session(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        processing_mode: ProcessingMode,
        intake_mode: IntakeMode = "FREEFORM",
        online_consent_given: bool,
        preferred_language: str,
    ) -> PortalDraftSessionOut:
        profile_out = to_profile_out(citizen)
        if not profile_out.profile_complete:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=profile_out.profile_issue or "Authenticated citizen profile is incomplete.",
            )
        if processing_mode == "online" and not online_consent_given:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Explicit consent is required before using Online Mode (Sarvam AI).",
            )

        lang_meta = resolve_language(preferred_language or citizen.preferred_language)
        conv_id = f"conv-{uuid.uuid4().hex[:12]}"
        draft_id = f"draft-{uuid.uuid4().hex[:12]}"

        conv = ConversationRecord(
            conversation_id=conv_id,
            draft_id=draft_id,
            channel="web_portal",
            external_user_id=citizen.citizen_id,
            external_chat_id=f"web:{citizen.citizen_id[:20]}:{conv_id}"[:64],
            preferred_language=lang_meta.english_name,
            preferred_language_code=lang_meta.code,
            citizen_name=citizen.full_name,
            citizen_email=citizen.email,
            email_verification_status="VERIFIED" if citizen.email_verified else "UNVERIFIED",
            state="collecting",
            intake_mode=intake_mode,
            session_state="AWAITING_DETAILS",
            processing_mode=processing_mode,
            draft_status="ACTIVE",
            field_provenance_json=json.dumps(
                {
                    "citizen_id": "backend_validated",
                    "full_name": "backend_validated",
                    "email": "backend_validated",
                }
            ),
        )
        session.add(conv)
        await session.flush()

        draft = GrievanceDraftRecord(
            draft_id=draft_id,
            conversation_id=conv_id,
            telegram_user_id=citizen.citizen_id,
            telegram_chat_id=conv.external_chat_id,
            draft_version=1,
            processing_status="DRAFTING",
            citizen_confirmation_status="PENDING",
        )
        session.add(draft)
        exec_id = None
        if self._emitter is not None:
            exec_id = await self._emitter.start_run(
                conversation_id=conv_id,
                channel="web_portal",
                status="RUNNING",
                preferred_language=lang_meta.english_name,
                runtime_mode=processing_mode,
                metadata={"intake_mode": intake_mode},
            )
            await self._emitter.emit_event(
                exec_id,
                stage="citizen_intake",
                agent_name="PortalIntakeService",
                event_type="session_started",
                status="COMPLETED",
                runtime_mode=processing_mode,
                output_payload={
                    "conversation_id": conv_id,
                    "processing_mode": processing_mode,
                    "intake_mode": intake_mode,
                    "preferred_language": lang_meta.english_name,
                },
            )
        self._save_meta_and_fields(
            conv,
            draft,
            {
                "processing_mode": processing_mode,
                "online_consent_given": online_consent_given,
                "execution_id": exec_id,
            },
            {},
        )
        await session.flush()

        applicable = compute_applicable_fields(None, self._taxonomy_bundle)
        await self._question_engine.ensure_ledger_entries(
            session,
            draft_id=draft_id,
            conversation_id=conv_id,
            applicable_fields=applicable,
        )

        await record_audit_event(
            session,
            event_type="portal_intake_session_started",
            conversation_id=conv_id,
            actor_ref=citizen.citizen_id,
            details={"processing_mode": processing_mode, "language": lang_meta.english_name},
        )
        await session.commit()
        return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

    async def get_session(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
    ) -> PortalDraftSessionOut:
        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

    async def switch_mode(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
        processing_mode: ProcessingMode,
        online_consent_given: bool,
    ) -> PortalDraftSessionOut:
        if processing_mode == "online" and not online_consent_given:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Explicit consent is required to switch to Online Mode (Sarvam AI).",
            )
        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        meta, fields = self._load_meta_and_fields(conv, draft)
        meta["processing_mode"] = processing_mode
        meta["online_consent_given"] = online_consent_given
        meta["last_error"] = None
        self._save_meta_and_fields(conv, draft, meta, fields)
        await record_audit_event(
            session,
            event_type="portal_processing_mode_changed",
            conversation_id=conv.conversation_id,
            actor_ref=citizen.citizen_id,
            details={"processing_mode": processing_mode},
        )
        await session.commit()
        return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

    async def update_language(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
        preferred_language: str,
    ) -> PortalDraftSessionOut:
        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        lang_meta = resolve_language(preferred_language)
        conv.preferred_language = lang_meta.english_name
        conv.preferred_language_code = lang_meta.code
        meta, fields = self._load_meta_and_fields(conv, draft)
        meta["language_locked_by_user"] = True
        self._save_meta_and_fields(conv, draft, meta, fields)
        await session.commit()
        return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

    async def process_citizen_input(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
        message_id: str,
        processing_mode: ProcessingMode | None,
        input_text: str,
        idempotency_key: str | None = None,
        input_type: str = "text",
        raw_transcript: str | None = None,
        corrected_transcript: str | None = None,
        transcription_language: str | None = None,
        transcription_provider: str | None = None,
        stt_request_id: str | None = None,
        audio_evidence_id: str | None = None,
    ) -> PortalDraftSessionOut:
        """Unified processing contract: persist input -> invoke selected LLM -> enforce 1-time ledger."""
        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        if conv.grievance_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This grievance is already officially registered.",
            )

        if idempotency_key:
            dup = (
                await session.execute(
                    select(IntakeMessageRecord).where(IntakeMessageRecord.idempotency_key == idempotency_key)
                )
            ).scalar_one_or_none()
            if dup is not None and dup.processing_status == "COMPLETED":
                return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

        meta, fields_dict = self._load_meta_and_fields(conv, draft)
        # Clean intake boundary: a previous OUT_OF_SCOPE rejection (e.g., civic pothole)
        # must NEVER leak narrative, location, classification, or extracted fields into a new grievance.
        boundary_reset_from_oos = conv.session_state == "OUT_OF_SCOPE" or conv.draft_status == "OUT_OF_SCOPE"
        if boundary_reset_from_oos:
            meta["intake_boundary_reset_from"] = "OUT_OF_SCOPE"
            meta["localized_fields"] = {}
            meta["discrepancies"] = []
            fields_dict = {}
            conv.current_question_key = None
            conv.provisional_classification_json = None
            draft.provisional_classification_json = None
            conv.field_provenance_json = "{}"
            conv.session_state = "NEW"
            conv.draft_status = "ACTIVE"
            conv.state = "active"
            conv.domain_code = None
        active_mode: ProcessingMode = processing_mode or meta.get("processing_mode", "offline")
        if active_mode == "online" and not meta.get("online_consent_given", False):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Online Mode requires explicit consent before transmitting data to Sarvam AI.",
            )

        safe_text = sanitize_untrusted_text(input_text)
        src_lang = detect_text_language(safe_text, preferred_language=conv.preferred_language)
        # Auto-adopt detected citizen language when session is still on default English and user did not lock language
        if (
            not meta.get("language_locked_by_user")
            and conv.preferred_language_code == "en"
            and not src_lang.is_ambiguous
            and src_lang.confidence >= 0.80
            and src_lang.source_language_code != "en"
        ):
            adopted = resolve_language(src_lang.source_language_code)
            conv.preferred_language = adopted.english_name
            conv.preferred_language_code = adopted.code
            src_lang = detect_text_language(safe_text, preferred_language=conv.preferred_language)

        meta["last_source_language"] = src_lang.source_language
        meta["last_script_type"] = src_lang.script_type
        meta["last_is_code_switched"] = src_lang.is_code_switched

        exec_id = meta.get("execution_id")
        if self._emitter is not None:
            if not exec_id:
                exec_id = await self._emitter.start_run(
                    conversation_id=conv.conversation_id,
                    channel="web_portal",
                    status="RUNNING",
                    detected_language=src_lang.source_language,
                    preferred_language=conv.preferred_language,
                    runtime_mode=active_mode,
                )
                meta["execution_id"] = exec_id
            else:
                await self._emitter.update_run(
                    exec_id,
                    detected_language=src_lang.source_language,
                    preferred_language=conv.preferred_language,
                    runtime_mode=active_mode,
                    status="RUNNING",
                )
            await self._emitter.emit_event(
                exec_id,
                stage="citizen_intake",
                agent_name="PortalIntakeService",
                event_type="citizen_input_received",
                status="COMPLETED",
                runtime_mode=active_mode,
                input_payload={
                    "input_type": input_type,
                    "message_length": len(safe_text),
                    "transcription_language": transcription_language,
                    "transcription_provider": transcription_provider,
                    "complaint_text": safe_text,
                },
            )
            await self._emitter.emit_event(
                exec_id,
                stage="multilingual_normalization",
                agent_name="LanguageDetectionService",
                event_type="language_detection_completed",
                status="COMPLETED",
                runtime_mode=active_mode,
                output_payload={
                    "source_language": src_lang.source_language,
                    "preferred_language": conv.preferred_language,
                    "script_type": src_lang.script_type,
                    "is_code_switched": src_lang.is_code_switched,
                    "confidence": src_lang.confidence,
                    "transcription_language": transcription_language,
                    "document_languages": meta.get("document_languages", []),
                },
            )

        # Persist original citizen input BEFORE AI inference so it is never lost on provider failure.
        citizen_msg = IntakeMessageRecord(
            message_id=message_id,
            conversation_id=conv.conversation_id,
            draft_id=draft.draft_id,
            citizen_id=citizen.citizen_id,
            role="citizen",
            input_type=input_type,
            processing_mode=active_mode,
            original_text=safe_text,
            raw_transcript=raw_transcript,
            corrected_transcript=corrected_transcript,
            transcription_language=transcription_language,
            selected_language=conv.preferred_language,
            transcription_provider=transcription_provider,
            stt_request_id=stt_request_id,
            audio_evidence_id=audio_evidence_id,
            processing_status="PROCESSING",
            idempotency_key=idempotency_key,
        )
        session.add(citizen_msg)
        await session.flush()

        # Gather ledger, history, and evidence filenames for LLM context
        ledger_map = await self._question_engine.load_ledger(session, draft_id=draft.draft_id)
        closed_fields = [
            k
            for k, entry in ledger_map.items()
            if entry.asked_count > 0 or entry.question_status != "NOT_ASKED"
        ]
        history_rows = (
            await session.execute(
                select(IntakeMessageRecord)
                .where(IntakeMessageRecord.conversation_id == conv.conversation_id)
                .order_by(IntakeMessageRecord.id.asc())
            )
        ).scalars().all()
        recent_history = (
            []
            if boundary_reset_from_oos
            else [
                {"role": m.role, "text": m.corrected_transcript or m.original_text}
                for m in history_rows[-8:]
            ]
        )
        ev_ids = json.loads(draft.evidence_references_json or "[]")
        attachment_names: list[str] = []
        evidence_excerpts: list[dict[str, Any]] = []
        if ev_ids:
            ev_rows = (
                await session.execute(select(EvidenceRecord).where(EvidenceRecord.evidence_id.in_(ev_ids)))
            ).scalars().all()
            attachment_names = [e.original_filename for e in ev_rows]
            ext_rows = (
                await session.execute(
                    select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.evidence_id.in_(ev_ids))
                )
            ).scalars().all()
            ev_name_by_id = {e.evidence_id: e.original_filename for e in ev_rows}
            for ext_row in ext_rows:
                if ext_row.extracted_text:
                    evidence_excerpts.append(
                        {
                            "filename": ev_name_by_id.get(ext_row.evidence_id, ext_row.evidence_id),
                            "excerpt": sanitize_untrusted_text(ext_row.extracted_text)[:1200],
                        }
                    )

        try:
            if _is_actual_credential_disclosure(safe_text, conv.current_question_key):
                citizen_msg.processing_status = "COMPLETED"
                warn_msg = IntakeMessageRecord(
                    message_id=f"msg-{uuid.uuid4().hex[:12]}",
                    conversation_id=conv.conversation_id,
                    draft_id=draft.draft_id,
                    citizen_id=citizen.citizen_id,
                    role="assistant",
                    input_type="text",
                    processing_mode=active_mode,
                    original_text=(
                        "For your safety, please do not share PINs, OTPs, CVVs, or passwords. "
                        "I have ignored that sensitive information. Please continue describing your grievance."
                    ),
                    selected_language=conv.preferred_language,
                    processing_status="COMPLETED",
                )
                session.add(warn_msg)
                await session.commit()
                return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

            llm_out, provider_label, llm_trace = await invoke_portal_llm_with_trace(
                mode=active_mode,
                intake_mode=conv.intake_mode or "FREEFORM",
                settings=self._settings,
                ai_runtime=self._ai_runtime,
                sarvam_client=self._sarvam_client,
                citizen_name=citizen.full_name or "",
                citizen_email=citizen.email,
                selected_language=conv.preferred_language,
                user_message=safe_text,
                current_fields=fields_dict,
                asked_or_closed_fields=closed_fields,
                recent_history=recent_history,
                attachment_names=attachment_names,
                source_language=src_lang.source_language,
                evidence_excerpts=evidence_excerpts,
                discrepancies=meta.get("discrepancies", []),
                db_session=session,
            )
            if self._emitter and exec_id:
                await self._emitter.update_run(
                    exec_id,
                    provider_name=llm_trace.provider_name,
                    model_name=llm_trace.model_name,
                    runtime_mode=llm_trace.runtime_mode,
                )
                await self._emitter.emit_event(
                    exec_id,
                    stage="llm_extraction",
                    agent_name="DualAIProviderRouter",
                    event_type="llm_inference_completed",
                    status="COMPLETED",
                    duration_ms=llm_trace.duration_ms,
                    provider_name=llm_trace.provider_name,
                    model_name=llm_trace.model_name,
                    runtime_mode=llm_trace.runtime_mode,
                    domain=llm_out.primary_category,
                    input_payload=llm_trace.sanitized_input_payload,
                    output_payload={
                        "raw_model_text": llm_trace.raw_model_text,
                        "parsed_json": llm_trace.parsed_json,
                        "fallback_used": llm_trace.fallback_used,
                        "parse_error": llm_trace.parse_error,
                    },
                )
        except ProviderUnavailableError as exc:
            if self._emitter and exec_id:
                tr = exc.trace
                await self._emitter.update_run(
                    exec_id,
                    status="FAILED",
                    provider_name=tr.provider_name if tr else exc.provider,
                    model_name=tr.model_name if tr else None,
                    runtime_mode=exc.mode,
                )
                await self._emitter.emit_event(
                    exec_id,
                    stage="llm_extraction",
                    agent_name="DualAIProviderRouter",
                    event_type="llm_inference_failed",
                    status="FAILED",
                    duration_ms=tr.duration_ms if tr else None,
                    provider_name=tr.provider_name if tr else exc.provider,
                    model_name=tr.model_name if tr else None,
                    runtime_mode=exc.mode,
                    input_payload=tr.sanitized_input_payload if tr else None,
                    output_payload={
                        "raw_model_text": tr.raw_model_text if tr else None,
                        "parsed_json": tr.parsed_json if tr else None,
                        "fallback_used": False,
                        "parse_error": tr.parse_error if tr else str(exc),
                    },
                    error_detail=str(exc),
                )
            citizen_msg.processing_status = "FAILED"
            citizen_msg.error_details = str(exc)
            meta["last_error"] = str(exc)
            self._save_meta_and_fields(conv, draft, meta, fields_dict)
            await session.commit()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "error": str(exc),
                    "mode": exc.mode,
                    "provider": exc.provider,
                    "preserved_message_id": citizen_msg.message_id,
                    "can_retry": True,
                },
            ) from exc

        citizen_msg.processing_status = "COMPLETED"
        provenance = json.loads(conv.field_provenance_json or "{}")
        source_tag = "transcript_derived" if input_type == "voice" else "ai_extracted"

        for key, raw_val in (llm_out.extracted_fields or {}).items():
            if key in NEVER_ASK_FIELDS or key not in StructuredFieldsOut.model_fields:
                continue
            if raw_val is not None and str(raw_val).strip():
                cleaned_val = sanitize_untrusted_text(str(raw_val).strip())
                if cleaned_val.lower() in _PLACEHOLDER_FIELD_VALUES:
                    continue
                if key in _LOCATION_FIELD_KEYS and is_unresolved_location_reference(cleaned_val):
                    continue
                if key == "financial_loss_amount" and cleaned_val in {"0", "0.0", "0.00"}:
                    continue
                fields_dict[key] = cleaned_val
                if provenance.get(key) != "citizen_provided":
                    provenance[key] = source_tag

        loc_fields = dict(meta.get("localized_fields") or {})
        for key, raw_val in (llm_out.localized_extracted_fields or {}).items():
            if key in NEVER_ASK_FIELDS or key not in StructuredFieldsOut.model_fields:
                continue
            if raw_val is not None and str(raw_val).strip():
                cleaned_loc = sanitize_untrusted_text(str(raw_val).strip())
                if cleaned_loc.lower() in _PLACEHOLDER_FIELD_VALUES:
                    continue
                if key in _LOCATION_FIELD_KEYS and is_unresolved_location_reference(cleaned_loc):
                    continue
                if key == "financial_loss_amount" and cleaned_loc in {"0", "0.0", "0.00"}:
                    continue
                loc_fields[key] = cleaned_loc
        if conv.preferred_language_code != "en" and not is_field_populated(loc_fields.get("complaint_narrative")):
            if src_lang.source_language_code != "en":
                loc_fields["complaint_narrative"] = safe_text
        meta["localized_fields"] = loc_fields

        if not is_field_populated(fields_dict.get("complaint_narrative")):
            fields_dict["complaint_narrative"] = safe_text
            provenance["complaint_narrative"] = "citizen_provided"
        elif input_type in {"text", "voice"} and len(safe_text) > 25 and conv.current_question_key is None:
            # Preserve richer narrative if citizen adds major new context
            existing_narr = fields_dict.get("complaint_narrative") or ""
            if safe_text not in existing_narr and len(existing_narr) < 40:
                fields_dict["complaint_narrative"] = f"{existing_narr}\n{safe_text}".strip()

        # Classify updated narrative using authoritative CIPHER Four-Category Engine
        narrative_for_cls = fields_dict.get("complaint_narrative") or safe_text
        prev_cls = json.loads(draft.provisional_classification_json or "{}")
        prev_primary = prev_cls.get("primary_category")
        if prev_primary not in SUPPORTED_PRIMARY_CATEGORIES:
            prev_primary = None
        prev_secondary = [
            s for s in (prev_cls.get("secondary_categories") or []) if s in SUPPORTED_PRIMARY_CATEGORIES
        ]
        cls_4 = classify_four_category_deterministic(
            narrative_for_cls,
            llm_proposal={
                "primary_category": llm_out.primary_category,
                "subcategory": llm_out.subcategory,
                "secondary_categories": llm_out.secondary_categories,
                "is_supported": llm_out.is_supported,
                "classification_confidence": llm_out.classification_confidence,
                "classification_reason": llm_out.classification_reason,
                "safety_flags": llm_out.safety_flags,
                "missing_clarification": llm_out.missing_clarification,
                "classification_status": llm_out.classification_status,
            },
            language=conv.preferred_language,
            existing_primary=prev_primary,
            existing_secondary=prev_secondary,
        )
        cls_payload = cls_4.model_dump()
        if cls_4.primary_category == "ONLINE_FRAUD":
            refined_sub, refine_note = refine_online_fraud_subcategory(narrative_for_cls, cls_4.subcategory)
            if refined_sub and refined_sub != cls_4.subcategory:
                cls_payload["subcategory_before_refinement"] = cls_4.subcategory
                cls_payload["subcategory_refinement_note"] = refine_note
                cls_4.subcategory = refined_sub
                cls_payload["subcategory"] = refined_sub
                cls_payload["incident_type"] = refined_sub
        cls_payload["display_label"] = (
            get_category_label(cls_4.primary_category, conv.preferred_language)
            if cls_4.primary_category
            else ("Out of Scope" if not cls_4.is_supported else "Pending Classification")
        )
        cls_payload["group_id"] = cls_4.primary_category
        cls_payload["domain_id"] = cls_4.primary_category
        cls_payload["subgroup_id"] = cls_4.subcategory
        cls_payload["status"] = cls_4.classification_status
        cls_payload["confidence"] = cls_4.classification_confidence
        draft.provisional_classification_json = json.dumps(cls_payload, ensure_ascii=False)
        conv.provisional_classification_json = draft.provisional_classification_json
        conv.domain_code = (cls_4.primary_category or cls_4.classification_status)[:64]

        safety_res = evaluate_safety_triage(
            narrative_for_cls,
            primary_category=cls_4.primary_category,
            language=conv.preferred_language,
        )
        emergency_prefix = f"{safety_res.emergency_guidance}\n\n" if safety_res.emergency_guidance else ""

        next_field: str | None = None
        next_question: str | None = None

        # Out-of-scope gate: polite localized rejection, never create registrable draft
        if not cls_4.is_supported or cls_4.classification_status == "OUT_OF_SCOPE":
            conv.session_state = "OUT_OF_SCOPE"
            conv.draft_status = "OUT_OF_SCOPE"
            conv.state = "out_of_scope"
            conv.current_question_key = None
            assistant_text = get_out_of_scope_message(conv.preferred_language)
        elif cls_4.classification_status in {"CLARIFICATION_REQUIRED", "MULTIPLE_INCIDENTS"} and cls_4.missing_clarification:
            conv.session_state = "AWAITING_DETAILS"
            conv.draft_status = "ACTIVE"
            conv.current_question_key = None
            assistant_text = f"{emergency_prefix}{cls_4.missing_clarification}"
        else:
            conv.draft_status = "ACTIVE"
            # Backend One-Time Question Engine + Category-Specific Completeness
            await self._question_engine.record_reply_to_active_question(
                session,
                draft_id=draft.draft_id,
                active_question_key=conv.current_question_key,
                citizen_text=safe_text,
                fields_dict=fields_dict,
            )
            cat_comp = validate_category_completeness(
                primary_category=cls_4.primary_category,
                fields_dict=fields_dict,
                asked_or_closed_fields=closed_fields,
                language=conv.preferred_language,
                intake_mode=conv.intake_mode or "FREEFORM",
            )
            applicable = compute_applicable_fields(cls_4.primary_category, self._taxonomy_bundle)
            for k in cat_comp.get("missing_mandatory_fields", []):
                if k not in applicable:
                    applicable.append(k)
            await self._question_engine.ensure_ledger_entries(
                session,
                draft_id=draft.draft_id,
                conversation_id=conv.conversation_id,
                applicable_fields=applicable,
            )
            await self._question_engine.sync_populated_fields(
                session,
                draft_id=draft.draft_id,
                fields_dict=fields_dict,
            )

            proposed_key = (llm_out.proposed_next_question_field or "").strip()
            closed_set = set(closed_fields)
            if (
                proposed_key
                and proposed_key in applicable
                and proposed_key not in NEVER_ASK_FIELDS
                and proposed_key not in closed_set
                and not is_field_populated(fields_dict.get(proposed_key))
            ):
                next_field, next_question = await self._question_engine.select_and_mark_next_question(
                    session,
                    draft_id=draft.draft_id,
                    applicable_fields=applicable,
                    fields_dict=fields_dict,
                    language=conv.preferred_language,
                    llm_proposed_field=proposed_key,
                    llm_proposed_question=llm_out.proposed_next_question_text,
                )
            else:
                next_field = cat_comp.get("next_question_field")
                next_question = cat_comp.get("next_question_prompt")
                if not next_question:
                    next_field, next_question = await self._question_engine.select_and_mark_next_question(
                        session,
                        draft_id=draft.draft_id,
                        applicable_fields=applicable,
                        fields_dict=fields_dict,
                        language=conv.preferred_language,
                        llm_proposed_field=llm_out.proposed_next_question_field,
                        llm_proposed_question=llm_out.proposed_next_question_text,
                    )
                elif next_field:
                    # Record asked count on category question ledger entry
                    entry = (await self._question_engine.load_ledger(session, draft_id=draft.draft_id)).get(next_field)
                    if entry:
                        entry.asked_count += 1
                        entry.question_status = "ASKED"
                        entry.last_question_text = next_question
            conv.current_question_key = next_field

            if next_question:
                conv.session_state = "AWAITING_DETAILS"
                if (
                    llm_out.proposed_next_question_field == next_field
                    and llm_out.citizen_response.strip()
                ):
                    assistant_text = f"{emergency_prefix}{llm_out.citizen_response.strip()}"
                else:
                    assistant_text = f"{emergency_prefix}{next_question}"
            else:
                lower_msg = safe_text.lower()
                wants_summary = any(
                    kw in lower_msg
                    for kw in ("summary", "review", "details", "show", "draft", "सारांश", "तपशील")
                )
                s_copy = _summary_copy(conv.preferred_language)
                cat_label = get_category_label(cls_4.primary_category, conv.preferred_language)
                sec_labels = [
                    get_category_label(sc, conv.preferred_language)
                    for sc in cls_4.secondary_categories
                ]
                view_src = (
                    {**fields_dict, **{k: v for k, v in loc_fields.items() if v}}
                    if conv.preferred_language_code != "en"
                    else fields_dict
                )
                summary_lines = [
                    s_copy["title"],
                    f"- {s_copy['primary']}: {cat_label}" + (f" ({cls_4.subcategory})" if cls_4.subcategory else ""),
                ]
                if sec_labels:
                    summary_lines.append(f"- {s_copy['secondary']}: {', '.join(sec_labels)}")
                summary_lines.append(f"- {s_copy['reporter']}: {citizen.full_name or 'Verified Citizen'} ({citizen.email})")
                if view_src.get("victim_details"):
                    victim_disp = str(view_src["victim_details"]).strip()
                    rel = (fields_dict.get("reporter_relationship") or "").strip().lower()
                    if rel and rel != "self" and victim_disp.lower().endswith("(self)"):
                        victim_disp = victim_disp[:-6].strip()
                    summary_lines.append(f"- {s_copy['affected']}: {victim_disp}")
                if view_src.get("complaint_narrative"):
                    summary_lines.append(f"- {s_copy['problem']}: {view_src['complaint_narrative']}")
                if view_src.get("platform_name") or view_src.get("payment_platform"):
                    summary_lines.append(
                        f"- {s_copy['platform']}: {view_src.get('payment_platform') or view_src.get('platform_name')}"
                    )
                if view_src.get("incident_location"):
                    summary_lines.append(f"- {s_copy['location']}: {view_src['incident_location']}")
                if view_src.get("incident_date"):
                    summary_lines.append(f"- {s_copy['date']}: {view_src['incident_date']}")
                if view_src.get("incident_time"):
                    summary_lines.append(f"- {s_copy['time']}: {view_src['incident_time']}")
                if view_src.get("financial_loss_amount"):
                    summary_lines.append(f"- {s_copy['loss']}: {view_src['financial_loss_amount']}")
                if view_src.get("desired_assistance"):
                    summary_lines.append(f"- {s_copy['resolution']}: {view_src['desired_assistance']}")
                if attachment_names:
                    summary_lines.append(f"- {s_copy['evidence']}: {', '.join(attachment_names)}")
                summary_block = "\n".join(summary_lines)

                if wants_summary or conv.session_state != "AWAITING_REVIEW" or not llm_out.citizen_response.strip():
                    assistant_text = (
                        f"{emergency_prefix}{summary_block}\n\n"
                        f"{s_copy['note']}\n"
                        f"{s_copy['cta']}"
                    )
                else:
                    assistant_text = (
                        f"{emergency_prefix}{llm_out.citizen_response.strip()}\n\n"
                        f"{s_copy['ready_cta']}"
                    )
                conv.session_state = "AWAITING_REVIEW"
                conv.state = "awaiting_review"

        assistant_msg = IntakeMessageRecord(
            message_id=f"msg-{uuid.uuid4().hex[:12]}",
            conversation_id=conv.conversation_id,
            draft_id=draft.draft_id,
            citizen_id=citizen.citizen_id,
            role="assistant",
            input_type="text",
            processing_mode=active_mode,
            original_text=assistant_text,
            selected_language=conv.preferred_language,
            processing_status="COMPLETED",
        )
        session.add(assistant_msg)

        draft.draft_version += 1
        if not draft.original_complaint_text:
            draft.original_complaint_text = safe_text
        draft.normalized_complaint_text = fields_dict.get("complaint_narrative") or safe_text
        meta["last_provider"] = provider_label
        meta["last_error"] = None
        conv.field_provenance_json = json.dumps(provenance, ensure_ascii=False)
        self._save_meta_and_fields(conv, draft, meta, fields_dict)

        await record_audit_event(
            session,
            event_type="portal_draft_updated",
            conversation_id=conv.conversation_id,
            actor_ref=citizen.citizen_id,
            details={
                "draft_version": draft.draft_version,
                "provider": provider_label,
                "next_question_key": next_field,
            },
        )
        await session.commit()

        if self._emitter and exec_id:
            await self._emitter.update_run(
                exec_id,
                primary_domain=cls_4.primary_category,
                subcategory=cls_4.subcategory,
                status="OUT_OF_SCOPE" if not cls_4.is_supported else ("AWAITING_REVIEW" if conv.session_state == "AWAITING_REVIEW" else "RUNNING"),
            )
            await self._emitter.emit_event(
                exec_id,
                stage="classification",
                agent_name="FourCategoryClassifier",
                event_type="out_of_scope_detected" if not cls_4.is_supported else "classification_completed",
                status="NOT_APPLICABLE" if not cls_4.is_supported else "COMPLETED",
                provider_name=llm_trace.provider_name,
                model_name=llm_trace.model_name,
                runtime_mode=active_mode,
                domain=cls_4.primary_category,
                output_payload=cls_payload,
            )
            await self._emitter.emit_event(
                exec_id,
                stage="citizen_intake",
                agent_name="PortalIntakeService",
                event_type="validated_draft_updated",
                status="COMPLETED",
                runtime_mode=active_mode,
                domain=cls_4.primary_category,
                artifact_key="VALIDATED_GRIEVANCE",
                output_payload={
                    "primary_category": cls_4.primary_category,
                    "subcategory": cls_4.subcategory,
                    "session_state": conv.session_state,
                    "completeness_status": "READY_FOR_REVIEW" if conv.session_state == "AWAITING_REVIEW" else "PARTIAL",
                    "next_question_field": next_field,
                    "fields": fields_dict,
                    "provenance": provenance,
                },
            )

        return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

    async def transcribe_voice_clip(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
        filename: str,
        mime_type: str,
        audio_bytes: bytes,
    ) -> dict[str, Any]:
        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        if not audio_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Audio recording is empty.",
            )
        if len(audio_bytes) > self._settings.max_media_size_bytes:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Audio file exceeds maximum allowed size limit.",
            )
        meta, _ = self._load_meta_and_fields(conv, draft)
        mode: ProcessingMode = meta.get("processing_mode", "offline")
        if mode == "online" and not meta.get("online_consent_given", False):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Online Mode requires explicit consent before transmitting audio to Sarvam STT.",
            )

        # Preserve original audio in private evidence storage
        safe_name = sanitize_attachment_filename(filename or "voice_note.webm")
        ev_record = await self._evidence_service.ingest_evidence(
            session,
            conversation_id=conv.conversation_id,
            draft_id=draft.draft_id,
            evidence_type="audio",
            original_filename=safe_name,
            mime_type=mime_type or "audio/webm",
            data=audio_bytes,
            uploaded_by_ref=citizen.citizen_id,
            access_scope="intake_officer",
        )
        ev_ids = json.loads(draft.evidence_references_json or "[]")
        if ev_record.evidence_id not in ev_ids:
            ev_ids.append(ev_record.evidence_id)
            draft.evidence_references_json = json.dumps(ev_ids)

        t0_stt = time.monotonic()
        exec_id = meta.get("execution_id")
        try:
            stt = await transcribe_portal_audio(
                mode=mode,
                settings=self._settings,
                ai_runtime=self._ai_runtime,
                sarvam_client=self._sarvam_client,
                audio_bytes=audio_bytes,
                filename=safe_name,
                mime_type=mime_type or "audio/webm",
                language_hint=conv.preferred_language if meta.get("language_locked_by_user") else "unknown",
            )
            tr_lang = (
                detect_text_language(stt.raw_transcript, preferred_language=conv.preferred_language)
                if stt.raw_transcript
                else None
            )
            if self._emitter and exec_id:
                await self._emitter.emit_event(
                    exec_id,
                    stage="multilingual_normalization",
                    agent_name="VoiceTranscriptionService",
                    event_type="voice_transcription_completed",
                    status="COMPLETED",
                    duration_ms=int((time.monotonic() - t0_stt) * 1000),
                    provider_name=stt.provider,
                    runtime_mode=mode,
                    output_payload={
                        "audio_evidence_id": ev_record.evidence_id,
                        "transcription_language": stt.detected_language,
                        "preferred_language": conv.preferred_language,
                        "detected_languages": tr_lang.detected_languages if tr_lang else [],
                        "is_code_switched": tr_lang.is_code_switched if tr_lang else False,
                        "raw_transcript": stt.raw_transcript,
                        "uncertain": stt.uncertain,
                    },
                )
            await session.commit()
            return {
                "audio_evidence_id": ev_record.evidence_id,
                "raw_transcript": stt.raw_transcript,
                "detected_language": stt.detected_language,
                "transcription_language": stt.detected_language,
                "detected_languages": tr_lang.detected_languages if tr_lang else [],
                "is_code_switched": tr_lang.is_code_switched if tr_lang else False,
                "provider": stt.provider,
                "request_id": stt.request_id,
                "uncertain": stt.uncertain,
            }
        except ProviderUnavailableError as exc:
            await session.commit()
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={
                    "error": str(exc),
                    "mode": exc.mode,
                    "provider": exc.provider,
                    "audio_evidence_id": ev_record.evidence_id,
                },
            ) from exc

    async def upload_evidence(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
        filename: str,
        mime_type: str,
        data: bytes,
    ) -> PortalDraftSessionOut:
        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        safe_name = sanitize_attachment_filename(filename)
        cls_hint = json.loads(draft.provisional_classification_json or "{}").get("primary_category")
        if is_csam_risk_attachment(
            filename=safe_name,
            text_context=draft.original_complaint_text or "",
            primary_category=cls_hint,
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    "Explicit child imagery/CSAM cannot be uploaded, stored, or processed by CIPHER. "
                    "Please report immediately to Child Helpline 1098, Emergency 112, or NCPCR POCSO e-Box."
                ),
            )
        try:
            evidence_type = validate_attachment_bytes(
                data,
                mime_type=mime_type,
                max_bytes=self._settings.max_media_size_bytes,
            )
            ev_record = await self._evidence_service.ingest_evidence(
                session,
                conversation_id=conv.conversation_id,
                draft_id=draft.draft_id,
                evidence_type=evidence_type,
                original_filename=safe_name,
                mime_type=mime_type,
                data=data,
                uploaded_by_ref=citizen.citizen_id,
                access_scope="intake_officer",
            )
        except (GmailAttachmentRejectedError, EvidenceQuarantineError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

        ev_ids = json.loads(draft.evidence_references_json or "[]")
        if ev_record.evidence_id not in ev_ids:
            ev_ids.append(ev_record.evidence_id)
            draft.evidence_references_json = json.dumps(ev_ids)

        active_mode: ProcessingMode = "online" if conv.processing_mode == "online" else "offline"
        ext_status = "QUEUED"
        ext_text: str | None = None
        ext_provider: str | None = None
        ext_err: str | None = None
        if active_mode == "offline":
            # Offline extraction: local PyMuPDF + GLM-OCR (and Tesseract fallback) — never call Sarvam
            try:
                norm_mime = (mime_type or "").lower()
                if norm_mime == "application/pdf" or safe_name.lower().endswith(".pdf"):
                    res = extract_pdf_bytes(data, self._settings)
                    raw_pdf_text = (res.extracted_text or "").strip()
                    if len(raw_pdf_text) >= 20:
                        ext_text = sanitize_untrusted_text(raw_pdf_text)[:12000]
                        ext_provider = f"local:{res.engine_name}"
                        ext_status = "SUCCEEDED"
                        ext_err = res.safe_error_code
                    elif self._ai_runtime is not None:
                        try:
                            import fitz  # PyMuPDF

                            doc = fitz.open(stream=data, filetype="pdf")
                            page_texts: list[str] = []
                            for page_idx in range(min(len(doc), 5)):
                                pix = doc[page_idx].get_pixmap(dpi=150)
                                ocr_txt = await self._ai_runtime.ocr_image_serialized(pix.tobytes("png"))
                                if ocr_txt:
                                    page_texts.append(f"--- Page {page_idx + 1} ---\n{sanitize_untrusted_text(ocr_txt)}")
                            doc.close()
                            combined = "\n\n".join(page_texts).strip()[:12000]
                            if combined:
                                ext_text = combined
                                ext_provider = f"local:{self._settings.ollama_ocr_model}"
                                ext_status = "SUCCEEDED"
                            else:
                                ext_provider = f"local:{res.engine_name}"
                                ext_status = res.processing_status
                                ext_err = res.safe_error_code or "EMPTY_SCANNED_PDF"
                        except Exception as ocr_exc:
                            ext_provider = f"local:{res.engine_name}"
                            ext_status = "FAILED_RETRYABLE"
                            ext_err = str(ocr_exc)[:120]
                    else:
                        ext_text = raw_pdf_text or None
                        ext_provider = f"local:{res.engine_name}"
                        ext_status = "SUCCEEDED" if res.processing_status == "EXTRACTED" else res.processing_status
                        ext_err = res.safe_error_code
                elif norm_mime.startswith("image/"):
                    glm_text = ""
                    if self._ai_runtime is not None:
                        try:
                            glm_text = sanitize_untrusted_text(
                                await self._ai_runtime.ocr_image_serialized(data)
                            ).strip()
                        except Exception:
                            glm_text = ""
                    if glm_text:
                        ext_text = glm_text[:12000]
                        ext_provider = f"local:{self._settings.ollama_ocr_model}"
                        ext_status = "SUCCEEDED"
                    else:
                        res = extract_image_bytes(data, self._settings)
                        ext_text = sanitize_untrusted_text(res.extracted_text) if res.extracted_text else None
                        ext_provider = f"local:{res.engine_name}"
                        ext_status = "SUCCEEDED" if res.processing_status == "EXTRACTED" else res.processing_status
                        ext_err = res.safe_error_code
                elif norm_mime.startswith("text/") or safe_name.lower().endswith((".txt", ".csv")):
                    ext_text = sanitize_untrusted_text(data.decode("utf-8", errors="replace").strip())[:12000]
                    ext_provider = "local:text_utf8"
                    ext_status = "SUCCEEDED"
                else:
                    ext_provider = "local:stored_only"
                    ext_status = "UNSUPPORTED"
            except Exception as exc:
                ext_status = "FAILED_RETRYABLE"
                ext_err = str(exc)[:120]
        else:
            norm_mime = (mime_type or "").lower()
            if norm_mime.startswith("text/") or safe_name.lower().endswith((".txt", ".csv")):
                ext_text = sanitize_untrusted_text(data.decode("utf-8", errors="replace").strip())[:12000]
                ext_provider = "local:text_utf8"
                ext_status = "SUCCEEDED"
            elif norm_mime == "application/pdf" or safe_name.lower().endswith(".pdf"):
                try:
                    import fitz  # PyMuPDF native text only (no local OCR/Ollama in Online mode)

                    doc = fitz.open(stream=data, filetype="pdf")
                    native_pages = [
                        f"[Page {i + 1}]\n{(doc[i].get_text('text', sort=True) or '').strip()}"
                        for i in range(len(doc))
                        if len("".join((doc[i].get_text("text", sort=True) or "").split())) >= 20
                    ]
                    doc.close()
                    native_combined = "\n\n".join(native_pages).strip()
                    if native_combined:
                        ext_text = sanitize_untrusted_text(native_combined)[:12000]
                        ext_provider = "local:pymupdf_native"
                        ext_status = "SUCCEEDED"
                    else:
                        ext_provider = "sarvam:queued"
                        ext_status = "PENDING"
                except Exception:
                    ext_provider = "sarvam:queued"
                    ext_status = "PENDING"
            else:
                ext_provider = "sarvam:queued"
                ext_status = "PENDING"

        session.add(
            EvidenceExtractionRecord(
                extraction_id=f"ext_{ev_record.evidence_id}",
                evidence_id=ev_record.evidence_id,
                source_sha256=ev_record.sha256_hash,
                pipeline_version="v1",
                idempotency_key=f"portal_ev:{ev_record.evidence_id}",
                extraction_type=evidence_type,
                processing_status="EXTRACTED" if ext_status == "SUCCEEDED" else "PENDING",
                processing_mode=active_mode,
                provider_name=ext_provider,
                artifact_status=ext_status,
                extracted_text=ext_text,
                safe_error_code=ext_err,
            )
        )

        # Multimodal fusion & document-language tracking when text was extracted
        if ext_text:
            meta, fields_dict = self._load_meta_and_fields(conv, draft)
            provenance = json.loads(conv.field_provenance_json or "{}")
            doc_lang = detect_text_language(ext_text, preferred_language=conv.preferred_language)
            doc_langs = list(meta.get("document_languages") or [])
            if doc_lang.source_language not in doc_langs:
                doc_langs.append(doc_lang.source_language)
            meta["document_languages"] = doc_langs

            candidates = extract_evidence_candidates(
                ext_text,
                filename=safe_name,
                source_language=doc_lang.source_language,
            )
            fusion = fuse_multimodal_fields(
                fields_dict,
                candidates,
                existing_provenance=provenance,
                existing_provenance_details=meta.get("provenance_details"),
                existing_discrepancies=meta.get("discrepancies"),
                source_tag="document_extraction",
                source_ref=safe_name,
                source_language=doc_lang.source_language,
            )
            fields_dict = fusion.fields
            provenance = fusion.provenance
            meta["provenance_details"] = fusion.provenance_details
            meta["discrepancies"] = [d.model_dump() for d in fusion.discrepancies]
            conv.field_provenance_json = json.dumps(provenance, ensure_ascii=False)
            self._save_meta_and_fields(conv, draft, meta, fields_dict)

        await record_audit_event(
            session,
            event_type="portal_evidence_uploaded",
            conversation_id=conv.conversation_id,
            actor_ref=citizen.citizen_id,
            details={"evidence_id": ev_record.evidence_id, "filename": safe_name},
        )
        await session.commit()
        meta_ev, _ = self._load_meta_and_fields(conv, draft)
        exec_id_ev = meta_ev.get("execution_id")
        if self._emitter and exec_id_ev:
            await self._emitter.emit_event(
                exec_id_ev,
                stage="multilingual_normalization",
                agent_name="EvidenceExtractionService",
                event_type="document_extraction_completed",
                status="COMPLETED" if ext_status == "SUCCEEDED" else ("DEGRADED" if "FAIL" in ext_status else "WAITING"),
                provider_name=ext_provider,
                runtime_mode=active_mode,
                output_payload={
                    "evidence_id": ev_record.evidence_id,
                    "evidence_type": evidence_type,
                    "mime_type": mime_type,
                    "file_size_bytes": len(data),
                    "sha256_hash": ev_record.sha256_hash,
                    "extraction_status": ext_status,
                    "document_languages": meta_ev.get("document_languages", []),
                    "extracted_text": ext_text,
                },
                error_detail=ext_err,
            )
        return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

    async def remove_evidence(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
        evidence_id: str,
    ) -> PortalDraftSessionOut:
        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        ev_ids = json.loads(draft.evidence_references_json or "[]")
        if evidence_id in ev_ids:
            ev_ids.remove(evidence_id)
            draft.evidence_references_json = json.dumps(ev_ids)
        await record_audit_event(
            session,
            event_type="portal_evidence_removed_from_draft",
            conversation_id=conv.conversation_id,
            actor_ref=citizen.citizen_id,
            details={"evidence_id": evidence_id},
        )
        await session.commit()
        return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

    async def edit_field(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
        field_key: str,
        value: str | None,
    ) -> PortalDraftSessionOut:
        if field_key in NEVER_ASK_FIELDS:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Authenticated profile fields cannot be edited inside grievance intake.",
            )
        if field_key not in StructuredFieldsOut.model_fields:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown field '{field_key}'.")

        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        meta, fields_dict = self._load_meta_and_fields(conv, draft)
        old_val = fields_dict.get(field_key)
        new_val = sanitize_untrusted_text(value.strip()) if value and value.strip() else None
        fields_dict[field_key] = new_val
        loc_fields = dict(meta.get("localized_fields") or {})
        if new_val:
            loc_fields[field_key] = new_val
        else:
            loc_fields.pop(field_key, None)
        meta["localized_fields"] = loc_fields

        history = json.loads(conv.change_history_json or "[]")
        history.append(
            {
                "field_key": field_key,
                "old_value": old_val,
                "new_value": new_val,
                "edited_by": citizen.citizen_id,
                "edited_at": _utc_iso(),
            }
        )
        conv.change_history_json = json.dumps(history, ensure_ascii=False)

        provenance = json.loads(conv.field_provenance_json or "{}")
        provenance[field_key] = "citizen_provided" if new_val else "unknown"
        conv.field_provenance_json = json.dumps(provenance, ensure_ascii=False)

        await self._question_engine.sync_populated_fields(
            session,
            draft_id=draft.draft_id,
            fields_dict=fields_dict,
        )
        if conv.current_question_key == field_key:
            conv.current_question_key = None

        draft.draft_version += 1
        self._save_meta_and_fields(conv, draft, meta, fields_dict)
        await record_audit_event(
            session,
            event_type="portal_field_edited",
            conversation_id=conv.conversation_id,
            actor_ref=citizen.citizen_id,
            details={"field_key": field_key},
        )
        await session.commit()
        return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

    async def confirm_and_register(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
        confirmed: bool,
    ) -> RegistrationResponseOut:
        if not confirmed:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Explicit citizen confirmation is required before official registration.",
            )
        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        if conv.grievance_id:
            session_out = await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)
            return RegistrationResponseOut(
                grievance_id=conv.grievance_id,
                conversation_id=conv.conversation_id,
                draft_id=draft.draft_id,
                status="registered",
                already_registered=True,
                session=session_out,
            )

        meta_reg, fields_dict = self._load_meta_and_fields(conv, draft)
        loc_reg = meta_reg.get("localized_fields") or {}
        narrative = (fields_dict.get("complaint_narrative") or draft.original_complaint_text or "").strip()
        if not narrative:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot register a grievance without a complaint narrative.",
            )

        cls_raw = json.loads(draft.provisional_classification_json or "{}")
        if not cls_raw:
            cls_4 = classify_four_category_deterministic(narrative, language=conv.preferred_language)
            cls_raw = cls_4.model_dump()
            cls_raw["display_label"] = get_category_label(cls_4.primary_category, conv.preferred_language)
            cls_raw["group_id"] = cls_4.primary_category
            cls_raw["domain_id"] = cls_4.primary_category
            cls_raw["subgroup_id"] = cls_4.subcategory
            cls_raw["status"] = cls_4.classification_status
            cls_raw["confidence"] = cls_4.classification_confidence

        primary_cat = cls_raw.get("primary_category") or cls_raw.get("group_id")
        if not cls_raw.get("is_supported", True) or primary_cat not in SUPPORTED_PRIMARY_CATEGORIES:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=get_out_of_scope_message(conv.preferred_language),
            )

        # Enforce shared mandatory identity requirement from trusted account/profile data
        from app.db.models import CitizenPortalProfileRecord
        from app.intake.mandatory_identity import (
            evaluate_mandatory_identity,
            extract_portal_identity,
        )

        auth_user_id = citizen.citizen_id.split(":", 1)[1] if ":" in citizen.citizen_id else ""
        portal_prof = None
        if auth_user_id:
            portal_prof = (
                await session.execute(
                    select(CitizenPortalProfileRecord).where(
                        CitizenPortalProfileRecord.auth_user_id == auth_user_id
                    )
                )
            ).scalar_one_or_none()
        if portal_prof is not None:
            identity_res = extract_portal_identity(citizen=citizen, portal_profile=portal_prof)
        else:
            # Fallback to trusted CitizenProfileRecord + collected mobile_number if legacy test citizen has no portal_prof row
            raw_mob = fields_dict.get("mobile_number") or fields_dict.get("phone_number")
            identity_res = evaluate_mandatory_identity(
                full_name=citizen.full_name,
                mobile_number=raw_mob,
                email=citizen.email,
                name_provenance="CITIZEN_PROVIDED",
                name_source="citizen_profile",
                name_verified=False,
                mobile_provenance="CITIZEN_PROVIDED",
                mobile_source="citizen_response" if raw_mob else None,
                mobile_verified=False,
                email_provenance="EXTERNALLY_VERIFIED" if citizen.email_verified else "CITIZEN_PROVIDED",
                email_source="supabase_auth" if citizen.email_verified else "citizen_profile",
                email_verified=bool(citizen.email_verified),
            )
        if not identity_res.is_complete:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=identity_res.to_error_detail(),
            )

        grievance_id = f"CIPHER-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"
        ev_ids = json.loads(draft.evidence_references_json or "[]")
        prov_obj = json.loads(conv.field_provenance_json or "{}")
        prov_obj["identity_fields"] = identity_res.provenance_dict()
        prov_obj["mobile_number"] = identity_res.mobile_number.value
        prov_obj["mobile_number_raw"] = identity_res.mobile_number.raw_value
        grievance = GrievanceRecord(
            grievance_id=grievance_id,
            draft_id=draft.draft_id,
            conversation_id=conv.conversation_id,
            status="registered",
            citizen_name=identity_res.full_name.value,
            citizen_email=identity_res.email.value,
            email_verification_status="VERIFIED" if identity_res.email.verified else "UNVERIFIED",
            category=get_category_label(primary_cat, "English"),
            location=fields_dict.get("incident_location") or "UNKNOWN",
            description=narrative,
            language=conv.preferred_language,
            original_text=(loc_reg.get("complaint_narrative") or draft.original_complaint_text or narrative).strip(),
            normalized_text=narrative,
            domain_id=cls_raw.get("domain_id"),
            group_id=cls_raw.get("group_id"),
            subgroup_id=cls_raw.get("subgroup_id"),
            classification_status=cls_raw.get("status") or "REQUIRES_CLARIFICATION",
            taxonomy_version=cls_raw.get("taxonomy_version"),
            sensitivity_flag=bool(cls_raw.get("sensitivity_flag", False)),
            human_review_required=bool(cls_raw.get("human_review_required", True)),
            provenance_json=json.dumps(prov_obj, ensure_ascii=False),
            evidence_ids_json=json.dumps(ev_ids),
            originating_channel="web_portal",
            originating_chat_id=conv.external_chat_id,
        )
        session.add(grievance)
        await session.flush()

        if ev_ids:
            ev_rows = (
                await session.execute(select(EvidenceRecord).where(EvidenceRecord.evidence_id.in_(ev_ids)))
            ).scalars().all()
            for ev in ev_rows:
                ev.grievance_id = grievance_id

        outbox_id = f"outbox-{uuid.uuid4().hex[:12]}"
        correlation_id = f"corr-{uuid.uuid4().hex[:12]}"
        outbox = OrchestratorOutboxRecord(
            outbox_id=outbox_id,
            grievance_id=grievance_id,
            correlation_id=correlation_id,
            payload_json=json.dumps(
                {
                    "grievance_id": grievance_id,
                    "conversation_id": conv.conversation_id,
                    "citizen_id": citizen.citizen_id,
                    "classification": cls_raw,
                },
                ensure_ascii=False,
            ),
            status="PENDING",
        )
        session.add(outbox)

        conv.grievance_id = grievance_id
        conv.state = "registered"
        conv.draft_status = "REGISTERED"
        draft.processing_status = "REGISTERED"
        draft.citizen_confirmation_status = "CONFIRMED"

        exec_id_reg = meta_reg.get("execution_id")
        if self._emitter and exec_id_reg:
            await self._emitter.update_run(
                exec_id_reg,
                grievance_id=grievance_id,
                trace_id=correlation_id,
                primary_domain=primary_cat,
                subcategory=cls_raw.get("subgroup_id"),
                status="RUNNING",
            )
            await self._emitter.emit_event(
                exec_id_reg,
                grievance_id=grievance_id,
                stage="citizen_intake",
                agent_name="PortalIntakeService",
                event_type="grievance_registered",
                status="COMPLETED",
                domain=primary_cat,
                output_payload={
                    "grievance_id": grievance_id,
                    "outbox_id": outbox_id,
                    "evidence_count": len(ev_ids),
                    "primary_category": primary_cat,
                    "subcategory": cls_raw.get("subgroup_id"),
                },
            )

        await record_audit_event(
            session,
            event_type="portal_grievance_registered",
            conversation_id=conv.conversation_id,
            grievance_id=grievance_id,
            actor_ref=citizen.citizen_id,
            details={"outbox_id": outbox_id, "evidence_count": len(ev_ids)},
        )
        await session.commit()

        # Dispatch MASTER asynchronously so POST .../register returns promptly after durable commit.
        # Truthful outbox status + atomic claim: prevent concurrent double-execution and never falsely mark DISPATCHED.
        provenance_snapshot = json.loads(conv.field_provenance_json or "{}")
        from sqlalchemy.ext.asyncio import (
            AsyncEngine as _AsyncEngine,
            AsyncSession as _AsyncSession,
            async_sessionmaker as _asm,
        )

        # Resolve the actual AsyncEngine — never pass a synchronous Engine to async_sessionmaker.
        _raw_bind = getattr(session, "bind", None)
        if isinstance(_raw_bind, _AsyncEngine):
            _async_engine: _AsyncEngine | None = _raw_bind
        else:
            _sync_bind = session.get_bind()
            _async_engine = (
                _sync_bind
                if isinstance(_sync_bind, _AsyncEngine)
                else (_AsyncEngine(_sync_bind) if _sync_bind is not None else None)
            )

        async def _dispatch_master_background() -> None:
            import logging as _logging
            from sqlalchemy import update as _update
            from app.db.models import GrievanceRecord as _GrievanceRecord, OrchestratorOutboxRecord as _OutboxRecord

            _log = _logging.getLogger(__name__)
            if _async_engine is None:
                _log.error("MASTER async dispatcher skipped for %s: no AsyncEngine available.", grievance_id)
                return
            bg_factory = _asm(bind=_async_engine, class_=_AsyncSession, expire_on_commit=False)
            async with bg_factory() as bg_session:
                # Atomic claim so local dispatcher and shared worker cannot execute the same outbox row concurrently.
                claim_res = await bg_session.execute(
                    _update(_OutboxRecord)
                    .where(_OutboxRecord.outbox_id == outbox_id, _OutboxRecord.status == "PENDING")
                    .values(
                        status="DISPATCHING",
                        attempts=_OutboxRecord.attempts + 1,
                    )
                )
                if (claim_res.rowcount or 0) == 0:
                    _log.info("MASTER async dispatcher skipped %s (%s): already claimed or dispatched.", grievance_id, outbox_id)
                    await bg_session.rollback()
                    return
                await bg_session.commit()

                _log.info(
                    "MASTER async dispatcher started: grievance=%s exec=%s outbox=%s",
                    grievance_id,
                    exec_id_reg,
                    outbox_id,
                )
                bg_outbox = await bg_session.get(_OutboxRecord, outbox_id)
                bg_grievance = await bg_session.get(_GrievanceRecord, grievance_id)
                if bg_outbox is None or bg_grievance is None:
                    return
                try:
                    pipe_out = await self._orchestrator.run_post_registration_pipeline(
                        bg_session,
                        grievance=bg_grievance,
                        execution_id=exec_id_reg,
                        trace_id=correlation_id,
                        evidence_references=ev_ids,
                        field_provenance=provenance_snapshot,
                    )
                    orch_status = str((pipe_out or {}).get("orchestration_status") or "").upper()
                    invoked = list((pipe_out or {}).get("invoked_tools") or [])
                    if orch_status in {"DEGRADED", "FAILED", "ERROR"} or (
                        not invoked and orch_status not in {"AWAITING_HUMAN", "COMPLETED"}
                    ):
                        bg_outbox.status = "FAILED"
                        bg_outbox.last_error = (
                            f"MASTER finished with status={orch_status or 'UNKNOWN'} invoked_tools={len(invoked)}"
                        )
                        _log.warning(
                            "MASTER async dispatcher incomplete: grievance=%s exec=%s outbox=%s status=%s invoked=%d",
                            grievance_id,
                            exec_id_reg,
                            outbox_id,
                            orch_status,
                            len(invoked),
                        )
                    else:
                        bg_outbox.status = "DISPATCHED"
                        bg_outbox.dispatched_at = datetime.now(timezone.utc)
                        bg_outbox.last_error = None
                        _log.info(
                            "MASTER async dispatcher completed: grievance=%s exec=%s outbox=%s status=%s invoked=%d",
                            grievance_id,
                            exec_id_reg,
                            outbox_id,
                            orch_status,
                            len(invoked),
                        )
                except Exception as exc:
                    bg_outbox.status = "FAILED"
                    bg_outbox.last_error = f"{type(exc).__name__}: {exc}"[:500]
                    _log.exception(
                        "MASTER async dispatcher failed: grievance=%s exec=%s outbox=%s",
                        grievance_id,
                        exec_id_reg,
                        outbox_id,
                    )
                    try:
                        from app.app_admin.service import classify_exception_category, create_system_escalation

                        await create_system_escalation(
                            bg_session,
                            grievance_id=grievance_id,
                            execution_id=exec_id_reg,
                            originating_agent="BACKGROUND_WORKER",
                            stage="outbox_dispatcher",
                            error_category=classify_exception_category(exc, "background_worker"),
                            reason_code="BACKGROUND_DISPATCHER_FAILED",
                            raw_error=f"{type(exc).__name__}: {exc}",
                            retryable=True,
                            admin_question="Background outbox dispatcher failed while starting MASTER. Review sanitized error and retry.",
                        )
                    except Exception:
                        pass
                await bg_session.commit()

        import asyncio as _asyncio

        if _async_engine is not None and getattr(self._orchestrator, "run_post_registration_pipeline", None) is not None:
            _task = _asyncio.create_task(_dispatch_master_background(), name=f"master-dispatch-{grievance_id}")

            def _log_task_error(t: _asyncio.Task[None]) -> None:
                import logging as _logging
                if not t.cancelled() and t.exception() is not None:
                    _logging.getLogger(__name__).error(
                        "Unhandled error in %s: %s", t.get_name(), type(t.exception()).__name__, exc_info=t.exception()
                    )

            _task.add_done_callback(_log_task_error)

        session_out = await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)
        return RegistrationResponseOut(
            grievance_id=grievance_id,
            conversation_id=conv.conversation_id,
            draft_id=draft.draft_id,
            status="registered",
            already_registered=False,
            outbox_id=outbox_id,
            session=session_out,
        )

    async def switch_intake_method(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
        intake_mode: IntakeMode,
    ) -> PortalDraftSessionOut:
        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        conv.intake_mode = intake_mode
        await record_audit_event(
            session,
            event_type="portal_intake_method_updated",
            conversation_id=conv.conversation_id,
            actor_ref=citizen.citizen_id,
            details={"intake_mode": intake_mode},
        )
        await session.commit()
        return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

    async def list_sessions(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
    ) -> list[dict[str, Any]]:
        convs = (
            await session.execute(
                select(ConversationRecord)
                .where(
                    ConversationRecord.channel == "web_portal",
                    ConversationRecord.external_user_id == citizen.citizen_id,
                )
                .order_by(ConversationRecord.updated_at.desc())
                .limit(50)
            )
        ).scalars().all()
        out: list[dict[str, Any]] = []
        for c in convs:
            draft = (
                await session.execute(
                    select(GrievanceDraftRecord).where(GrievanceDraftRecord.conversation_id == c.conversation_id)
                )
            ).scalar_one_or_none()
            ev_count = int(
                (
                    await session.execute(
                        select(func.count(EvidenceRecord.evidence_id)).where(
                            EvidenceRecord.conversation_id == c.conversation_id
                        )
                    )
                ).scalar()
                or 0
            )
            fields = json.loads(draft.structured_grievance_json or "{}") if draft else {}
            out.append(
                {
                    "conversation_id": c.conversation_id,
                    "draft_id": c.draft_id or (draft.draft_id if draft else ""),
                    "processing_mode": c.processing_mode or "offline",
                    "intake_mode": c.intake_mode or "FREEFORM",
                    "preferred_language": c.preferred_language,
                    "preferred_language_code": c.preferred_language_code,
                    "state": c.state,
                    "session_state": c.session_state or "NEW",
                    "draft_status": c.draft_status or "ACTIVE",
                    "grievance_id": c.grievance_id,
                    "evidence_count": ev_count,
                    "summary": (fields.get("complaint_narrative") or "")[:140],
                    "created_at": c.created_at.isoformat() if c.created_at else None,
                    "updated_at": c.updated_at.isoformat() if c.updated_at else None,
                }
            )
        return out

    async def delete_session(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
    ) -> dict[str, Any]:
        """Permanently delete an eligible unregistered web_portal conversation owned by citizen."""
        conv = (
            await session.execute(
                select(ConversationRecord)
                .where(
                    ConversationRecord.conversation_id == conversation_id,
                    ConversationRecord.channel == "web_portal",
                )
                .with_for_update()
            )
        ).scalar_one_or_none()
        if conv is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Intake session not found.")
        if conv.external_user_id != citizen.citizen_id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this intake session.")

        # 1. Protect registered grievances
        protected_msg = "This conversation is linked to a registered grievance and cannot be deleted."
        if conv.grievance_id or conv.session_state == "SUBMITTED" or conv.draft_status == "SUBMITTED":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=protected_msg)

        griev_filters = [GrievanceRecord.conversation_id == conv.conversation_id]
        if conv.draft_id:
            griev_filters.append(GrievanceRecord.draft_id == conv.draft_id)
        linked_grievance = (
            await session.execute(select(GrievanceRecord.grievance_id).where(or_(*griev_filters)).limit(1))
        ).scalar_one_or_none()
        if linked_grievance is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=protected_msg)

        linked_canonical = (
            await session.execute(
                select(CanonicalConversationLinkRecord.grievance_id).where(
                    CanonicalConversationLinkRecord.conversation_id == conv.conversation_id,
                    CanonicalConversationLinkRecord.grievance_id.is_not(None),
                ).limit(1)
            )
        ).scalar_one_or_none()
        if linked_canonical is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=protected_msg)

        # 2. Protect pending/uncertain registration
        pending_msg = "Registration is currently in progress for this conversation and it cannot be deleted."
        if conv.session_state in ("REGISTERING", "CONFIRMING", "SUBMITTING"):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=pending_msg)

        pending_challenge = (
            await session.execute(
                select(GrievanceConfirmationChallengeRecord.challenge_id).where(
                    GrievanceConfirmationChallengeRecord.conversation_id == conv.conversation_id,
                    GrievanceConfirmationChallengeRecord.status.in_(("PENDING", "CONFIRMING", "IN_PROGRESS")),
                ).limit(1)
            )
        ).scalar_one_or_none()
        if pending_challenge is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=pending_msg)

        # 3. Inspect associated evidence rows and verify none are registered or actively extracting
        ev_rows = (
            await session.execute(
                select(EvidenceRecord).where(EvidenceRecord.conversation_id == conv.conversation_id)
            )
        ).scalars().all()

        if any(ev.grievance_id is not None for ev in ev_rows):
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=protected_msg)

        ev_ids = [ev.evidence_id for ev in ev_rows]
        if ev_ids:
            active_extraction = (
                await session.execute(
                    select(EvidenceExtractionRecord.extraction_id).where(
                        EvidenceExtractionRecord.evidence_id.in_(ev_ids),
                        EvidenceExtractionRecord.processing_status.in_(("PENDING", "PROCESSING", "QUEUED")),
                    ).limit(1)
                )
            ).scalar_one_or_none()
            if active_extraction is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Evidence processing is still in progress for this conversation. Please try again shortly.",
                )

        # 4. Clean up unshared storage objects before committing DB deletion
        storage_keys = sorted({ev.storage_object_key for ev in ev_rows if ev.storage_object_key})
        for key in storage_keys:
            shared_ref = (
                await session.execute(
                    select(EvidenceRecord.evidence_id).where(
                        EvidenceRecord.storage_object_key == key,
                        EvidenceRecord.conversation_id != conv.conversation_id,
                    ).limit(1)
                )
            ).scalar_one_or_none()
            if shared_ref is not None:
                continue
            try:
                await self._evidence_service._storage.delete_object(key)
            except Exception as exc:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Unable to complete storage cleanup for this conversation. Please try again.",
                ) from exc

        # 5. Explicitly delete dependent rows in safe FK order (works on both PostgreSQL and SQLite)
        if ev_ids:
            await session.execute(
                delete(EvidenceExtractionRecord).where(EvidenceExtractionRecord.evidence_id.in_(ev_ids))
            )
            await session.execute(
                delete(EvidenceAccessLog).where(EvidenceAccessLog.evidence_id.in_(ev_ids))
            )
            await session.execute(
                delete(EvidenceRecord).where(EvidenceRecord.evidence_id.in_(ev_ids))
            )

        conv_id_val = conv.conversation_id
        draft_rows = (
            await session.execute(
                select(GrievanceDraftRecord.draft_id).where(
                    GrievanceDraftRecord.conversation_id == conv_id_val
                )
            )
        ).scalars().all()

        await session.execute(
            delete(GrievanceConfirmationChallengeRecord).where(
                GrievanceConfirmationChallengeRecord.conversation_id == conv_id_val
            )
        )
        await session.execute(
            delete(IntakeQuestionLedgerRecord).where(
                IntakeQuestionLedgerRecord.conversation_id == conv_id_val
            )
        )
        await session.execute(
            delete(IntakeMessageRecord).where(IntakeMessageRecord.conversation_id == conv_id_val)
        )
        await session.execute(
            delete(GrievanceFieldValueRecord).where(
                GrievanceFieldValueRecord.conversation_id == conv_id_val
            )
        )
        await session.execute(
            delete(GrievanceStatusEventRecord).where(
                GrievanceStatusEventRecord.conversation_id == conv_id_val
            )
        )
        await session.execute(
            delete(DeliveryOutboxRecord).where(DeliveryOutboxRecord.conversation_id == conv_id_val)
        )
        await session.execute(
            delete(CanonicalConversationLinkRecord).where(
                CanonicalConversationLinkRecord.conversation_id == conv_id_val
            )
        )
        if draft_rows:
            await session.execute(
                delete(GrievanceDraftRevisionRecord).where(
                    GrievanceDraftRevisionRecord.draft_id.in_(draft_rows)
                )
            )
            await session.execute(
                delete(GrievanceDraftRecord).where(GrievanceDraftRecord.draft_id.in_(draft_rows))
            )

        deleted_evidence_count = len(ev_rows)
        await session.delete(conv)

        # Preserve immutable audit trail
        await record_audit_event(
            session,
            event_type="portal_intake_session_deleted",
            conversation_id=conversation_id,
            actor_ref=citizen.citizen_id,
            details={"deleted_evidence_count": deleted_evidence_count},
        )
        await session.commit()
        return {
            "deleted": True,
            "conversation_id": conversation_id,
            "deleted_evidence_count": deleted_evidence_count,
        }

    async def pause_session(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
    ) -> PortalDraftSessionOut:
        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        conv.draft_status = "PAUSED"
        conv.session_state = "PAUSED"
        await session.commit()
        return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

    async def resume_session(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
    ) -> PortalDraftSessionOut:
        conv, draft = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        if not conv.grievance_id:
            conv.draft_status = "ACTIVE"
            conv.session_state = "AWAITING_DETAILS"
            await session.commit()
        return await self._build_session_out(session, citizen=citizen, conv=conv, draft=draft)

    async def get_evidence_status(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        conversation_id: str,
        evidence_id: str,
    ) -> dict[str, Any]:
        conv, _ = await self._get_owned_conversation_and_draft(
            session, citizen=citizen, conversation_id=conversation_id
        )
        ev = (
            await session.execute(
                select(EvidenceRecord).where(
                    EvidenceRecord.evidence_id == evidence_id,
                    EvidenceRecord.conversation_id == conv.conversation_id,
                )
            )
        ).scalar_one_or_none()
        if ev is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence item not found.")
        ext = (
            await session.execute(
                select(EvidenceExtractionRecord).where(EvidenceExtractionRecord.evidence_id == evidence_id)
            )
        ).scalar_one_or_none()
        return {
            "evidence_id": ev.evidence_id,
            "original_filename": ev.original_filename,
            "processing_status": ev.processing_status,
            "extraction_status": ext.artifact_status if ext else ev.processing_status,
            "processing_mode": ext.processing_mode if ext else conv.processing_mode,
            "provider": (ext.provider_name or ext.engine_name) if ext else None,
            "extracted_text": ext.extracted_text if ext else None,
            "safe_error_code": ext.safe_error_code if ext else None,
        }

    async def list_citizen_grievances(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
    ) -> list[dict[str, Any]]:
        convs = (
            await session.execute(
                select(ConversationRecord.conversation_id).where(
                    ConversationRecord.channel == "web_portal",
                    ConversationRecord.external_user_id == citizen.citizen_id,
                )
            )
        ).scalars().all()
        if not convs:
            return []
        rows = (
            await session.execute(
                select(GrievanceRecord)
                .where(GrievanceRecord.conversation_id.in_(list(convs)))
                .order_by(GrievanceRecord.created_at.desc())
            )
        ).scalars().all()
        return [
            {
                "grievance_id": g.grievance_id,
                "conversation_id": g.conversation_id,
                "draft_id": g.draft_id,
                "status": g.status,
                "category": g.category,
                "location": g.location,
                "description": g.description,
                "language": g.language,
                "evidence_ids": json.loads(g.evidence_ids_json or "[]"),
                "created_at": g.created_at.isoformat() if g.created_at else None,
                "updated_at": g.created_at.isoformat() if g.created_at else None,
            }
            for g in rows
        ]

    async def get_citizen_grievance(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        grievance_id: str,
    ) -> dict[str, Any]:
        items = await self.list_citizen_grievances(session, citizen=citizen)
        for item in items:
            if item["grievance_id"] == grievance_id:
                return item
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance not found.")

    async def get_citizen_grievance_events(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        grievance_id: str,
        limit: int = 50,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        """Return citizen-safe persisted lifecycle events ordered oldest-first (ASC).

        Strictly enforces citizen ownership, reads ONLY authoritative persisted
        `public.audit_events` and `public.grievance_status_events`, never fabricates
        missing events, and strips actor_ref, officer IDs, internal notes, raw PII,
        and policy internals.
        """
        from sqlalchemy import text

        from app.developer_observatory.redaction import sanitize_text
        from app.timeline_ordering import (
            paginate_citizen_history_asc,
            parse_event_timestamp,
            sort_timeline_items,
        )

        grievance = await self.get_citizen_grievance(session, citizen=citizen, grievance_id=grievance_id)
        gid = str(grievance["grievance_id"])
        safe_limit = max(1, min(int(limit or 50), 200))

        # Citizen-safe audit event title mapping (never exposes internal actor refs or raw policy internals).
        _AUDIT_LABELS: dict[str, str] = {
            "portal_grievance_registered": "Grievance Registered",
            "grievance_classified": "Grievance Classified",
            "classification_completed": "Grievance Classified",
            "POLICY_EVALUATION": "Policy Review Completed",
            "DUPLICATE_DETECTION": "Related Incident Check Completed",
            "department_routed": "Department Routed",
            "admin_department_reassigned": "Department Updated",
            "admin_assigned": "Assigned to Concerned Officer",
            "officer_assigned": "Assigned to Concerned Officer",
            "hitl_human_decision_recorded": "Official Review Decision Recorded",
            "work_order_created": "Action Work Order Created",
            "work_order_updated": "Action Work Order Updated",
            "resolution_proposal_created": "Resolution Draft Prepared",
            "resolution_proposal_reviewed": "Resolution Reviewed",
            "admin_review_acknowledged": "Grievance Acknowledged by Department",
            "admin_status_updated": "Grievance Status Updated",
            "admin_communication_sent": "Official Communication Sent",
        }

        raw_events: list[dict[str, Any]] = []

        au_rows = (
            await session.execute(
                text(
                    "SELECT id, event_type, details_json, created_at "
                    "FROM public.audit_events "
                    "WHERE grievance_id = :gid "
                    "ORDER BY (created_at IS NULL) ASC, created_at ASC, id ASC"
                ),
                {"gid": gid},
            )
        ).mappings().all()
        for row in au_rows:
            ev_type = str(row.get("event_type") or "").strip()
            title = _AUDIT_LABELS.get(ev_type)
            if not title:
                continue
            dt_utc, ts_status = parse_event_timestamp(row.get("created_at"))
            raw_details = row.get("details_json")
            details: dict[str, Any] = {}
            if isinstance(raw_details, str) and raw_details.strip():
                try:
                    parsed = json.loads(raw_details)
                    if isinstance(parsed, dict):
                        details = parsed
                except ValueError:
                    details = {}
            elif isinstance(raw_details, dict):
                details = raw_details

            detail_text: str | None = None
            if ev_type == "portal_grievance_registered":
                detail_text = "Your grievance has been officially registered."
            elif ev_type == "admin_status_updated":
                new_st = str(details.get("new_status") or details.get("status") or "").strip()
                reason = str(details.get("reason") or "").strip()
                parts = [f"Status updated to {new_st}." if new_st else "Grievance status updated."]
                if reason:
                    clean_reason, _, _ = sanitize_text(reason, max_len=400)
                    if clean_reason:
                        parts.append(clean_reason)
                detail_text = " ".join(parts)
            elif ev_type == "work_order_updated":
                wo_st = str(details.get("status") or "").strip()
                detail_text = f"Official action status: {wo_st}." if wo_st else "An official action was updated."
            elif ev_type == "resolution_proposal_reviewed":
                app_st = str(details.get("approval_status") or details.get("decision") or "").strip()
                detail_text = f"Resolution review status: {app_st}." if app_st else "A resolution review was recorded."
            elif ev_type == "hitl_human_decision_recorded":
                detail_text = "An authorized review decision was recorded for this grievance."
            elif ev_type == "POLICY_EVALUATION":
                detail_text = "Automated policy checks completed for this grievance."
            elif ev_type == "DUPLICATE_DETECTION":
                detail_text = "Checked against existing records for related incidents."
            elif ev_type in {"admin_review_acknowledged", "grievance_classified", "classification_completed", "department_routed", "admin_department_reassigned", "admin_assigned", "officer_assigned", "work_order_created", "resolution_proposal_created", "admin_communication_sent"}:
                detail_text = f"{title}."

            raw_events.append(
                {
                    "eventId": f"au-{row['id']}",
                    "timestamp": dt_utc.isoformat() if dt_utc is not None else "",
                    "timestampStatus": ts_status,
                    "title": title,
                    "detail": detail_text,
                    "provenance": "backend_confirmed",
                    "_dt_utc": dt_utc,
                    "_ts_status": ts_status,
                }
            )

        se_rows = (
            await session.execute(
                text(
                    "SELECT id, from_state, to_state, reason, created_at "
                    "FROM public.grievance_status_events "
                    "WHERE grievance_id = :gid "
                    "ORDER BY (created_at IS NULL) ASC, created_at ASC, id ASC"
                ),
                {"gid": gid},
            )
        ).mappings().all()
        for row in se_rows:
            dt_utc, ts_status = parse_event_timestamp(row.get("created_at"))
            from_st = str(row.get("from_state") or "").strip()
            to_st = str(row.get("to_state") or "").strip()
            title = f"Status: {to_st.title()}" if to_st else "Status Updated"
            detail_parts = []
            if from_st and to_st:
                detail_parts.append(f"Transitioned from {from_st} to {to_st}.")
            elif to_st:
                detail_parts.append(f"Updated to {to_st}.")
            raw_reason = str(row.get("reason") or "").strip()
            if raw_reason:
                clean_reason, _, _ = sanitize_text(raw_reason, max_len=400)
                if clean_reason:
                    detail_parts.append(clean_reason)
            raw_events.append(
                {
                    "eventId": f"se-{row['id']}",
                    "timestamp": dt_utc.isoformat() if dt_utc is not None else "",
                    "timestampStatus": ts_status,
                    "title": title,
                    "detail": " ".join(detail_parts) if detail_parts else None,
                    "statusAfter": to_st or None,
                    "provenance": "backend_confirmed",
                    "_dt_utc": dt_utc,
                    "_ts_status": ts_status,
                }
            )

        asc_sorted = sort_timeline_items(
            raw_events,
            get_timestamp=lambda e: e["_dt_utc"],
            get_id=lambda e: e["eventId"],
            order="asc",
        )
        try:
            page, next_cursor, has_more, total_count = paginate_citizen_history_asc(
                asc_sorted,
                get_timestamp=lambda e: (e["_dt_utc"], e["_ts_status"]),
                get_id=lambda e: e["eventId"],
                limit=safe_limit,
                cursor=cursor,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid timeline cursor: {exc}",
            ) from exc

        cleaned_page = [
            {k: v for k, v in ev.items() if not k.startswith("_")}
            for ev in page
        ]
        return {
            "grievance_id": gid,
            "events": cleaned_page,
            "has_more": has_more,
            "next_cursor": next_cursor,
            "total_count": total_count,
        }

    async def get_citizen_grievance_resolution(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
        grievance_id: str,
    ) -> dict[str, Any] | None:
        """Return citizen-safe official resolution details, or None if not yet resolved/approved.

        Strictly enforces citizen ownership and strips internal notes, officer IDs,
        actor references, policy internals, and confidential evidence.
        """
        from sqlalchemy import text

        from app.developer_observatory.redaction import sanitize_text

        grievance = await self.get_citizen_grievance(session, citizen=citizen, grievance_id=grievance_id)
        gid = str(grievance["grievance_id"])
        gr_status = str(grievance.get("status") or "").strip().lower()
        dept_label = str(grievance.get("category") or grievance.get("domain_id") or "Concerned Department")
        if not dept_label.lower().endswith(("department", "unit", "cell", "authority")):
            issuing_authority = f"{dept_label} Department"
        else:
            issuing_authority = dept_label

        # 1. Check for an officially APPROVED resolution proposal
        prop_row = (
            await session.execute(
                text(
                    """
                    SELECT proposal_id, outcome_summary, updated_at, created_at
                    FROM public.cipher_resolution_proposals
                    WHERE grievance_id = :gid AND approval_status = 'APPROVED'
                    ORDER BY updated_at DESC
                    LIMIT 1
                    """
                ),
                {"gid": gid},
            )
        ).mappings().first()

        is_terminal_resolved = gr_status in {"resolved", "closed"}
        if prop_row is None and not is_terminal_resolved:
            return None

        decision_statement: str | None = None
        issued_at: str | None = None
        decision_id: str
        official_ref: str

        if prop_row is not None:
            raw_summary = str(prop_row.get("outcome_summary") or "").strip()
            if raw_summary:
                decision_statement, _, _ = sanitize_text(raw_summary, max_len=2000)
            ts = prop_row.get("updated_at") or prop_row.get("created_at")
            issued_at = ts.isoformat() if ts is not None and hasattr(ts, "isoformat") else (str(ts) if ts else None)
            decision_id = str(prop_row["proposal_id"])
            official_ref = decision_id
        else:
            decision_id = f"resdec-{gid}"
            official_ref = gid

        # 2. If resolved/closed via triage action and no proposal statement, pull citizen-safe audit reason
        if not decision_statement and is_terminal_resolved:
            audit_rows = (
                await session.execute(
                    text(
                        """
                        SELECT event_type, details_json, created_at
                        FROM public.audit_events
                        WHERE grievance_id = :gid
                        ORDER BY created_at DESC
                        LIMIT 25
                        """
                    ),
                    {"gid": gid},
                )
            ).mappings().all()
            for arow in audit_rows:
                raw_details = arow.get("details_json")
                if isinstance(raw_details, str):
                    try:
                        details = json.loads(raw_details)
                    except ValueError:
                        details = {}
                elif isinstance(raw_details, dict):
                    details = raw_details
                else:
                    details = {}
                new_st = str(details.get("new_status") or details.get("status") or "").strip().lower()
                if new_st in {"resolved", "closed"}:
                    reason = str(details.get("reason") or details.get("outcome_summary") or "").strip()
                    if reason:
                        decision_statement, _, _ = sanitize_text(reason, max_len=2000)
                    if not issued_at:
                        ts = arow.get("created_at")
                        issued_at = ts.isoformat() if ts is not None and hasattr(ts, "isoformat") else (str(ts) if ts else None)
                    break

        if not decision_statement:
            if not is_terminal_resolved:
                return None
            decision_statement = (
                f"Your grievance ({gid}) has been officially marked as {gr_status} "
                f"by the {issuing_authority}."
            )

        # 3. Include sanitized COMPLETED work-order summaries (no officer IDs or internal notes)
        wo_rows = (
            await session.execute(
                text(
                    """
                    SELECT work_order_id, title, department_code, status, updated_at
                    FROM public.cipher_work_orders
                    WHERE grievance_id = :gid AND status = 'COMPLETED'
                    ORDER BY updated_at ASC
                    LIMIT 20
                    """
                ),
                {"gid": gid},
            )
        ).mappings().all()

        recorded_actions: list[dict[str, Any]] = []
        for w in wo_rows:
            title_clean, _, _ = sanitize_text(str(w.get("title") or "Completed official action"), max_len=200)
            w_ts = w.get("updated_at")
            recorded_actions.append(
                {
                    "actionId": str(w["work_order_id"]),
                    "title": title_clean,
                    "description": None,
                    "department": issuing_authority,
                    "recordedAt": w_ts.isoformat() if w_ts is not None and hasattr(w_ts, "isoformat") else None,
                    "status": "COMPLETED",
                    "documentId": None,
                }
            )

        resolution_id = f"res-{gid}"
        outcome_title = "Grievance Closed" if gr_status == "closed" else "Grievance Resolved"
        outcome_code = gr_status.upper() if is_terminal_resolved else "RESOLUTION_APPROVED"

        return {
            "resolutionId": resolution_id,
            "caseReference": gid,
            "currentDecision": {
                "decisionId": decision_id,
                "resolutionId": resolution_id,
                "caseReference": gid,
                "version": "1.0",
                "isCurrent": True,
                "supersessionNote": None,
                "supersedesDecisionId": None,
                "outcomeTitle": outcome_title,
                "outcomeCode": outcome_code,
                "decisionStatement": decision_statement,
                "reasoning": None,
                "issuingAuthority": issuing_authority,
                "issuedAt": issued_at,
                "effectiveAt": issued_at,
                "officialDecisionRef": official_ref,
                "relatedEventId": None,
                "recordedActions": recorded_actions,
                "obligations": [],
                "policyReferences": [],
            },
            "historicalDecisions": [],
            "documents": [],
            "allowedActions": [],
        }

    async def list_citizen_updates(
        self,
        session: AsyncSession,
        *,
        citizen: CitizenProfileRecord,
    ) -> list[dict[str, Any]]:
        convs = (
            await session.execute(
                select(ConversationRecord.conversation_id).where(
                    ConversationRecord.channel == "web_portal",
                    ConversationRecord.external_user_id == citizen.citizen_id,
                )
            )
        ).scalars().all()
        if not convs:
            return []
        rows = (
            await session.execute(
                select(DeliveryOutboxRecord)
                .where(DeliveryOutboxRecord.conversation_id.in_(list(convs)))
                .order_by(DeliveryOutboxRecord.created_at.desc())
                .limit(50)
            )
        ).scalars().all()
        return [
            {
                "outbox_id": r.outbox_id,
                "grievance_id": r.grievance_id,
                "conversation_id": r.conversation_id,
                "channel": r.channel,
                "status": r.status,
                "payload": json.loads(r.payload_json or "{}"),
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ]

    async def get_capabilities(self) -> dict[str, Any]:
        import importlib.util
        import shutil
        import httpx

        online_llm = bool(self._settings.get_sarvam_llm_key() and self._settings.sarvam_llm_enabled)
        online_stt = bool(self._settings.get_sarvam_stt_key())
        ollama_available = False
        qwen_installed = False
        embed_installed = False
        ocr_installed = False
        glm_installed = False
        installed_models: list[str] = []
        try:
            async with httpx.AsyncClient(timeout=2.5) as client:
                r = await client.get(f"{self._settings.ollama_base_url.rstrip('/')}/api/tags")
                if r.status_code == 200:
                    ollama_available = True
                    installed_models = [str(m.get("name") or "") for m in r.json().get("models", [])]
                    qwen_installed = any(self._settings.ollama_chat_model in m for m in installed_models)
                    embed_installed = any(self._settings.ollama_embed_model in m for m in installed_models)
                    ocr_installed = any(self._settings.ollama_ocr_model in m for m in installed_models)
                    glm_installed = any(self._settings.ollama_glm_model in m for m in installed_models)
        except Exception:
            ollama_available = False

        whisper_ok = self._ai_runtime is not None
        pymupdf_ok = importlib.util.find_spec("fitz") is not None
        tesseract_ok = shutil.which("tesseract") is not None
        from app.intake.language_registry import get_picker_languages

        supported_codes = [lang["code"] for lang in get_picker_languages()]
        return {
            "online": {
                "available": online_llm,
                "llm_provider": f"Sarvam ({self._settings.sarvam_llm_model})",
                "stt_available": online_stt,
                "languages": supported_codes,
                "note": "AI processing uses Sarvam AI cloud APIs.",
            },
            "offline": {
                "available": ollama_available and qwen_installed,
                "ollama_reachable": ollama_available,
                "installed_models": installed_models,
                "model": self._settings.ollama_chat_model,
                "model_installed": qwen_installed,
                "embed_model": self._settings.ollama_embed_model,
                "embed_installed": embed_installed,
                "ocr_model": self._settings.ollama_ocr_model,
                "ocr_installed": ocr_installed,
                "glm_secondary_model": self._settings.ollama_glm_model,
                "glm_secondary_available": bool(self._settings.ollama_glm_enabled and glm_installed),
                "glm_secondary_reason": (
                    "Disabled: RTX 4050 6 GB VRAM / 14.16 GB free on C: cannot reliably host ~19 GB glm-4.7-flash."
                    if not self._settings.ollama_glm_enabled
                    else None
                ),
                "stt_available": whisper_ok,
                "whisper_model": self._settings.whisper_model,
                "whisper_device": self._settings.whisper_device,
                "pymupdf_available": pymupdf_ok,
                "tesseract_available": tesseract_ok,
                "languages": supported_codes,
                "note": "AI inference runs locally via Ollama (qwen3:8b), Nomic Embed v1.5, GLM-OCR & local Whisper. Auth and database storage still require server connectivity.",
            },
        }
