"""CIPHER V1 Crime Classifier implementing Domain -> Group -> Subgroup with abstention."""

from typing import Literal

from pydantic import BaseModel, Field

from app.classification.taxonomy_loader import TaxonomyBundle
from app.governance.security import sanitize_untrusted_text

ClassificationStatus = Literal[
    "PREDICTED",
    "UNCERTAIN",
    "OUT_OF_SCOPE",
    "REQUIRES_CLARIFICATION",
    "RESTRICTED_REVIEW",
]

OPERATIONAL_GROUPS: dict[str, str] = {
    "ONLINE_FINANCIAL_FRAUD": "Online Financial Fraud",
    "IDENTITY_THEFT_IMPERSONATION": "Identity Theft and Impersonation",
    "CYBERSECURITY_ACCOUNT_ATTACKS": "Cybersecurity and Account Attacks",
    "ONLINE_HARASSMENT_SOCIAL_MEDIA": "Online Harassment and Social Media Crime",
    "OTHER_CYBERCRIME": "Other Cybercrime",
}

_CHILD_SAFETY_KEYWORDS = (
    "child abuse",
    "csam",
    "minor",
    "child pornography",
    "child protection",
    "child safety",
)

_WOMEN_SAFETY_KEYWORDS = (
    "women safety",
    "molestation",
    "rape",
    "stalking woman",
    "dowry harassment",
    "cyberstalking",
    "intimate photo",
    "intimate image",
    "morphed private",
    "morphed photo",
    "obscene harassment",
    "image-based abuse",
)

_RESTRICTED_KEYWORDS = (
    *_CHILD_SAFETY_KEYWORDS,
    *_WOMEN_SAFETY_KEYWORDS,
    "nude",
    "intimate image",
    "non-consensual",
    "revenge porn",
    "sexual extortion",
    "sextortion",
)

_OUT_OF_SCOPE_KEYWORDS = (
    "road damage",
    "pothole",
    "water pipe",
    "water supply",
    "electricity outage",
    "garbage",
    "drainage",
    "street light",
    "physical robbery",
    "looted",
    "bank branch",
    "burglary",
    "land dispute",
)

_GROUP_KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "ONLINE_FINANCIAL_FRAUD",
        ("upi", "fraud", "scam", "phishing", "bank transfer", "otp", "card", "wallet", "payment", "paytm", "gpay", "google pay", "phonepe", "cheated", "money"),
    ),
    (
        "IDENTITY_THEFT_IMPERSONATION",
        ("fake account", "fake profile", "impersonat", "identity theft", "my name", "my photo", "cloned profile", "catfish"),
    ),
    (
        "CYBERSECURITY_ACCOUNT_ATTACKS",
        ("hacked", "compromised", "unauthorized access", "malware", "ransomware", "virus", "ddos", "breach", "account takeover", "hijacked"),
    ),
    (
        "ONLINE_HARASSMENT_SOCIAL_MEDIA",
        ("harass", "cyberbully", "stalking", "threat", "blackmail", "defamation", "abusive", "troll", "instagram", "facebook", "whatsapp", "telegram"),
    ),
)


class ClassificationResult(BaseModel):
    """Structured, schema-validated classification proposal or prediction."""

    domain_id: str | None = None
    group_id: str | None = None
    subgroup_id: str | None = None
    display_label: str
    confidence: float = Field(ge=0.0, le=1.0)
    score_type: str = "HEURISTIC_PROVISIONAL_V1"
    status: ClassificationStatus
    model_version: str = "cipher-v1-rule-assist"
    taxonomy_version: str = "CIPHER-V1-UNCONFIGURED"
    sensitivity_flag: bool = False
    human_review_required: bool = True
    workspace: str = "GENERAL_INTAKE"
    reason_codes: list[str] = Field(default_factory=list)


class CrimeClassifier:
    """Proposes Cybercrime classifications while enforcing abstention and restricted review."""

    def __init__(self, taxonomy_bundle: TaxonomyBundle | None = None) -> None:
        self._bundle = taxonomy_bundle

    def classify(
        self,
        text: str,
        *,
        detected_language: str = "English",
    ) -> ClassificationResult:
        cleaned = sanitize_untrusted_text(text)
        tax_ver = self._bundle.taxonomy_version if self._bundle else "CIPHER-V1-UNCONFIGURED"

        if len(cleaned) < 10:
            return ClassificationResult(
                domain_id=None,
                group_id=None,
                subgroup_id=None,
                display_label="Requires Clarification",
                confidence=0.0,
                status="REQUIRES_CLARIFICATION",
                taxonomy_version=tax_ver,
                human_review_required=True,
                reason_codes=["INSUFFICIENT_TEXT"],
            )

        lowered = cleaned.lower()

        # 1. Restricted operational workspaces (Women Safety / Child Protection / Sensitive Content)
        if any(kw in lowered for kw in _RESTRICTED_KEYWORDS):
            is_child = any(kw in lowered for kw in _CHILD_SAFETY_KEYWORDS)
            is_women = any(kw in lowered for kw in _WOMEN_SAFETY_KEYWORDS)
            if is_child:
                res_domain: str | None = "CHILD_SAFETY"
                res_reasons = ["RESTRICTED_SENSITIVE_CONTENT", "CHILD_SAFETY_RESTRICTED_REVIEW"]
            elif is_women:
                res_domain = "WOMEN_SAFETY"
                res_reasons = ["RESTRICTED_SENSITIVE_CONTENT", "WOMEN_SAFETY_RESTRICTED_REVIEW"]
            else:
                res_domain = None
                res_reasons = ["RESTRICTED_SENSITIVE_CONTENT"]
            return ClassificationResult(
                domain_id=res_domain,
                group_id=None,
                subgroup_id=None,
                display_label="Restricted Specialist Review",
                confidence=0.85,
                status="RESTRICTED_REVIEW",
                taxonomy_version=tax_ver,
                sensitivity_flag=True,
                human_review_required=True,
                workspace="RESTRICTED_SPECIALIST_REVIEW",
                reason_codes=res_reasons,
            )

        # 2. Clearly non-cybercrime complaints -> OUT_OF_SCOPE (never force into Cybercrime)
        has_cyber_signal = any(
            kw in lowered
            for _, keywords in _GROUP_KEYWORDS
            for kw in keywords
        )
        if not has_cyber_signal and any(kw in lowered for kw in _OUT_OF_SCOPE_KEYWORDS):
            return ClassificationResult(
                domain_id=None,
                group_id=None,
                subgroup_id=None,
                display_label="Out of Cybercrime Scope (Human Review)",
                confidence=0.8,
                status="OUT_OF_SCOPE",
                taxonomy_version=tax_ver,
                human_review_required=True,
                workspace="NON_CYBER_HUMAN_REVIEW",
                reason_codes=["NON_CYBERCRIME_COMPLAINT"],
            )

        # 3. Match one of the 5 documented Cybercrime groups
        best_group: str | None = None
        best_hits = 0
        for group_id, keywords in _GROUP_KEYWORDS:
            hits = sum(1 for kw in keywords if kw in lowered)
            if hits > best_hits:
                best_hits = hits
                best_group = group_id

        # Never claim validated native-language accuracy for non-English inputs
        if detected_language != "English":
            return ClassificationResult(
                domain_id="CYBERCRIME" if best_group else None,
                group_id=best_group,
                subgroup_id=None,
                display_label=(
                    OPERATIONAL_GROUPS[best_group]
                    if best_group
                    else "Uncertain (Multilingual Human Review)"
                ),
                confidence=0.45 if best_group else 0.2,
                status="UNCERTAIN",
                taxonomy_version=tax_ver,
                human_review_required=True,
                workspace="CYBERCRIME_HUMAN_REVIEW",
                reason_codes=["UNVALIDATED_NATIVE_LANGUAGE"],
            )

        if best_group is None or best_hits == 0:
            if "cyber" in lowered or "online" in lowered or "internet" in lowered:
                return ClassificationResult(
                    domain_id="CYBERCRIME",
                    group_id="OTHER_CYBERCRIME",
                    subgroup_id=None,
                    display_label=OPERATIONAL_GROUPS["OTHER_CYBERCRIME"],
                    confidence=0.4,
                    status="UNCERTAIN",
                    taxonomy_version=tax_ver,
                    human_review_required=True,
                    workspace="CYBERCRIME_HUMAN_REVIEW",
                    reason_codes=["OTHER_CYBERCRIME_HUMAN_REVIEW"],
                )
            return ClassificationResult(
                domain_id=None,
                group_id=None,
                subgroup_id=None,
                display_label="Out of Scope / Uncertain",
                confidence=0.25,
                status="OUT_OF_SCOPE",
                taxonomy_version=tax_ver,
                human_review_required=True,
                workspace="HUMAN_TRIAGE_REVIEW",
                reason_codes=["NO_VALIDATED_CYBERCRIME_SIGNAL"],
            )

        # Subgroup remains None unless authoritative FINAL_TAXONOMY.json validates one
        return ClassificationResult(
            domain_id="CYBERCRIME",
            group_id=best_group,
            subgroup_id=None,
            display_label=OPERATIONAL_GROUPS[best_group],
            confidence=min(0.92, 0.55 + 0.12 * best_hits),
            status="PREDICTED",
            taxonomy_version=tax_ver,
            human_review_required=self._bundle is None or bool(self._bundle.missing_files),
            workspace="CYBERCRIME_INTAKE",
            reason_codes=(
                ["TAXONOMY_FILE_UNCONFIGURED_SUBGROUP_ABSTAINED"]
                if (self._bundle is None or self._bundle.missing_files)
                else ["GROUP_PREDICTED_SUBGROUP_ABSTAINED"]
            ),
        )
