"""Guarded mechanical AUTO_ASSIGN gate for CIPHER.

Separates mechanical officer assignment from substantive human-review authorization.
An explicit AUTO_ASSIGN permission on an APPROVED/ACTIVE subcategory policy allows
mechanical assignment ONLY when every safety, confidence, conflict, jurisdiction,
department, officer, and capacity prerequisite passes. It NEVER clears
``human_review_required``, never approves a grievance, and never authorizes
``AUTO_CLOSE``, ``AUTO_RESOLVE``, ``AI_REJECT``, or ``AI_DETERMINE_LIABILITY``.
"""

from __future__ import annotations

from typing import Any

from app.orchestrator.jurisdiction import is_jurisdiction_eligible

PROTECTED_DOMAINS = frozenset({"WOMEN_SAFETY", "CHILD_SAFETY"})
SPECIALIST_OBLIGATIONS = frozenset({"RESTRICTED_SPECIALIST_ONLY", "CHILD_PROTECTION_SPECIALIST_ONLY"})
EXECUTABLE_SUBCATEGORY_STATES = frozenset({"APPROVED", "ACTIVE"})
HARD_PROHIBITED_ACTIONS = frozenset({"AUTO_CLOSE", "AUTO_RESOLVE", "AI_REJECT", "AI_DETERMINE_LIABILITY"})
MIN_AUTO_ASSIGN_CONFIDENCE = 0.75


def evaluate_guarded_auto_assign(
    *,
    domain: str | None,
    subcategory_code: str | None,
    subcategory_policy_status: str | None,
    allowed_actions: list[str] | tuple[str, ...] | None,
    blocked_actions: list[str] | tuple[str, ...] | None,
    required_obligations: list[str] | tuple[str, ...] | None,
    opa_technical_decision: str | None,
    classification_confidence: float | None,
    domain_conflict: bool,
    effective_sensitive: bool,
    identity_hiding: bool,
    human_review_required: bool,
    incident_jurisdiction: dict[str, Any] | None,
    selected_department: dict[str, Any] | None,
    candidate_officer: dict[str, Any] | None,
    officer_active_assignments: int = 0,
) -> dict[str, Any]:
    """Evaluate whether mechanical ``AUTO_ASSIGN`` is permitted.

    Always preserves ``human_review_required`` exactly as passed in (never flips it
    from ``True`` to ``False``). Returns explicit reason codes on every denial.
    """
    eff_domain = str(domain or "").strip().upper()
    sub_code = str(subcategory_code or "").strip().upper() or None
    sub_status = str(subcategory_policy_status or "").strip().upper() or "UNCONFIGURED"
    allowed = {str(a).strip().upper() for a in (allowed_actions or ())}
    blocked = {str(a).strip().upper() for a in (blocked_actions or ())}
    obligations = {str(o).strip().upper() for o in (required_obligations or ())}
    opa_tech = str(opa_technical_decision or "").strip().upper()

    reasons: list[str] = []

    # 1. Domain & sensitivity exclusions (permanent safeguard)
    if eff_domain in PROTECTED_DOMAINS:
        reasons.append("PROTECTED_DOMAIN_EXCLUDED")
    if effective_sensitive:
        reasons.append("SENSITIVE_CASE_EXCLUDED")
    if identity_hiding:
        reasons.append("IDENTITY_HIDING_CASE_EXCLUDED")
    if obligations & SPECIALIST_OBLIGATIONS:
        reasons.append("SPECIALIST_ONLY_OBLIGATION_ACTIVE")

    # 2. Subcategory policy must ITSELF be APPROVED or ACTIVE (never infer from primary)
    if not sub_code:
        reasons.append("SUBCATEGORY_MISSING")
    if sub_status not in EXECUTABLE_SUBCATEGORY_STATES:
        reasons.append(f"SUBCATEGORY_POLICY_NOT_EXECUTABLE:{sub_status}")

    # 3. Explicit AUTO_ASSIGN permission & OPA ALLOW
    if "AUTO_ASSIGN" not in allowed:
        reasons.append("AUTO_ASSIGN_NOT_PERMITTED")
    if "AUTO_ASSIGN" in blocked:
        reasons.append("AUTO_ASSIGN_BLOCKED")
    if opa_tech != "ALLOW":
        reasons.append(f"OPA_NOT_ALLOW:{opa_tech or 'UNDEFINED'}")

    # 4. Classification confidence & conflict
    has_num_conf = isinstance(classification_confidence, (int, float)) and not isinstance(classification_confidence, bool)
    if not has_num_conf:
        reasons.append("CLASSIFICATION_CONFIDENCE_MISSING")
    elif float(classification_confidence) < MIN_AUTO_ASSIGN_CONFIDENCE:
        reasons.append("LOW_CLASSIFICATION_CONFIDENCE")
    if domain_conflict:
        reasons.append("CLASSIFICATION_CONFLICT")

    # 5. Incident jurisdiction & approved matching department
    jur_ok = isinstance(incident_jurisdiction, dict) and incident_jurisdiction.get("status") == "RESOLVED" and bool(incident_jurisdiction.get("code"))
    if not jur_ok:
        reasons.append("JURISDICTION_UNVERIFIED")
    if not selected_department:
        reasons.append("NO_ELIGIBLE_DEPARTMENT")
    elif jur_ok:
        d_ok, _d_reason = is_jurisdiction_eligible(incident_jurisdiction, selected_department.get("jurisdiction_scope"))
        if not d_ok:
            reasons.append("DEPARTMENT_JURISDICTION_MISMATCH")

    # 6. Approved, active, eligible officer with available capacity
    if not candidate_officer:
        reasons.append("NO_ELIGIBLE_OFFICER")
    else:
        if not bool(candidate_officer.get("is_active", True)):
            reasons.append("OFFICER_INACTIVE")
        if str(candidate_officer.get("approval_status", "APPROVED")).upper() != "APPROVED":
            reasons.append("OFFICER_NOT_APPROVED")
        if selected_department and candidate_officer.get("department_code") != selected_department.get("department_code"):
            reasons.append("OFFICER_DEPARTMENT_MISMATCH")
        off_domains = candidate_officer.get("allowed_domains")
        if off_domains is not None:
            dom_set = {str(x).strip().upper() for x in off_domains}
            if eff_domain and eff_domain not in dom_set:
                reasons.append("OFFICER_DOMAIN_MISMATCH")
        if jur_ok:
            o_ok, _o_reason = is_jurisdiction_eligible(incident_jurisdiction, candidate_officer.get("jurisdiction_scope"))
            if not o_ok:
                reasons.append("OFFICER_JURISDICTION_MISMATCH")
        cap = candidate_officer.get("capacity_limit")
        if isinstance(cap, int) and officer_active_assignments >= cap:
            reasons.append("OFFICER_AT_CAPACITY")

    permitted = len(reasons) == 0
    return {
        "permitted": permitted,
        "status": "AUTO_ASSIGNED" if permitted else "AWAITING_HUMAN",
        "assigned_officer": candidate_officer if permitted else None,
        "recommended_officer": candidate_officer,
        # NEVER clear human_review_required during mechanical assignment.
        "human_review_required": bool(human_review_required) if permitted else True,
        "substantive_review_preserved": bool(human_review_required),
        "reason_codes": reasons,
        "prohibited_actions_enforced": sorted(HARD_PROHIBITED_ACTIONS),
        "policy_authorization": {
            "subcategory_code": sub_code,
            "subcategory_policy_status": sub_status,
            "auto_assign_allowed": "AUTO_ASSIGN" in allowed and "AUTO_ASSIGN" not in blocked,
            "opa_technical_decision": opa_tech or "UNDEFINED",
        },
        "jurisdiction_validation": {
            "incident_jurisdiction": incident_jurisdiction,
            "department_scope": selected_department.get("jurisdiction_scope") if selected_department else None,
            "officer_scope": candidate_officer.get("jurisdiction_scope") if candidate_officer else None,
            "eligible": "JURISDICTION_UNVERIFIED" not in reasons and "DEPARTMENT_JURISDICTION_MISMATCH" not in reasons and "OFFICER_JURISDICTION_MISMATCH" not in reasons,
        },
    }
