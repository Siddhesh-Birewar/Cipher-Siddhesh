"""Authoritative CIPHER Child Safety Subcategory Schema Registry & safeguarding intake engine.

Covers all 15 exact `CHILD_SAFETY` subcategories from `public.cipher_category_master` (`v1.0.0`).
Reuses CIPHER's shared completion architecture (`FieldDefinition`, `ConditionRule`,
`SubcategoryBlueprint`) with strict child-identity confidentiality, direct-child pathway,
safe guardian contact controls, POCSO/JJ Act safeguarding boundaries, and a non-negotiable
CSAM/prohibited-media quarantine barrier.
"""

from app.intake.child_safety.evaluator import evaluate_child_safety_completion
from app.intake.child_safety.models import (
    CHILD_SAFETY_SCHEMA_VERSION,
    ChildIdentityBoundary,
    ChildSafetyChronologyEntry,
    ChildSafetyContextAssessment,
    ChildSafetyLLMTurnOutput,
    ChildSafetyOfficialRoutePackage,
    ChildSafetyReadiness,
    RestrictedChildEvidenceBarrier,
    SafeGuardianContactPreference,
)
from app.intake.child_safety.registry import (
    CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS,
    CHILD_SAFETY_SCHEMA_REGISTRY,
    get_child_safety_blueprint,
    list_child_safety_blueprints,
)
from app.intake.child_safety.safety_engine import (
    assess_pocso_escalation_boundary,
    build_neutral_child_notification_preview,
    classify_child_safety_evidence_barrier,
    get_child_emergency_advisory,
    make_pseudonymous_child_ref,
    redact_child_safety_for_observatory,
)

__all__ = [
    "CHILD_SAFETY_SCHEMA_VERSION",
    "CHILD_SAFETY_SCHEMA_REGISTRY",
    "CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS",
    "ChildIdentityBoundary",
    "ChildSafetyChronologyEntry",
    "ChildSafetyContextAssessment",
    "ChildSafetyLLMTurnOutput",
    "ChildSafetyOfficialRoutePackage",
    "ChildSafetyReadiness",
    "RestrictedChildEvidenceBarrier",
    "SafeGuardianContactPreference",
    "assess_pocso_escalation_boundary",
    "build_neutral_child_notification_preview",
    "classify_child_safety_evidence_barrier",
    "evaluate_child_safety_completion",
    "get_child_emergency_advisory",
    "get_child_safety_blueprint",
    "list_child_safety_blueprints",
    "make_pseudonymous_child_ref",
    "redact_child_safety_for_observatory",
]
