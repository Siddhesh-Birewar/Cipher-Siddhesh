"""Shared trauma-informed foundation, safety-context, safe-contact, and conditional financial fields
for CIPHER Women Safety subcategories.

Never asks for unnecessary intimate, relationship, or family details. Suspect identification
and intimate media uploads are NEVER mandatory for registration.
"""

from __future__ import annotations

from app.intake.cybercrime.schema_types import ConditionRule, FieldDefinition

WS_FORBIDDEN_UPLOAD_CATEGORIES: tuple[str, ...] = (
    "intimate_image_file",
    "sexually_explicit_media",
    "nude_or_private_photo",
    "csam_suspected_media",
)


def make_ws_common_fields(prefix: str) -> list[FieldDefinition]:
    """Return the shared Women Safety foundation fields with stable, domain-scoped IDs."""
    return [
        # --- Group 1: Common complainant & incident foundation ---
        FieldDefinition(
            field_id=f"ws.{prefix}.complainant_role",
            canonical_key="complainant_role",
            field_group="complainant_and_affected",
            semantic_description="Whether the complainant is the affected person or reporting on behalf of someone else.",
            data_type="enum",
            allowed_values=["affected_person", "third_party_on_behalf", "anonymous_informer", "prefer_not_to_say"],
            importance="recommended",
            sensitivity="PII",
            internal_cipher_required=False,
            ncrp_relevant=False,
            batch_group="complainant_context",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.relationship_to_affected",
            canonical_key="relationship_to_affected",
            field_group="complainant_and_affected",
            semantic_description="Relationship between complainant and affected person (only when reporting on behalf of someone else).",
            data_type="string",
            importance="conditionally_mandatory",
            condition=ConditionRule(
                expression="complainant_role == third_party_on_behalf",
                trigger_field_equals={"complainant_role": ["third_party_on_behalf"]},
            ),
            sensitivity="PII",
            batch_group="complainant_context",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.safe_contact_channel",
            canonical_key="safe_contact_channel",
            field_group="complainant_and_affected",
            semantic_description="Preferred safe channel for follow-up communication.",
            data_type="enum",
            allowed_values=["web_portal", "telegram", "email", "phone_callback", "none_in_person_only"],
            importance="recommended",
            sensitivity="INTERNAL",
            batch_group="safe_contact",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.current_channel_safe",
            canonical_key="current_channel_safe",
            field_group="complainant_and_affected",
            semantic_description="Whether it is safe to send neutral follow-up messages via the current intake channel.",
            data_type="enum",
            allowed_values=["SAFE", "RESTRICTED", "UNSAFE_DO_NOT_CONTACT", "UNKNOWN"],
            importance="recommended",
            sensitivity="RESTRICTED_SENSITIVE",
            batch_group="safe_contact",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.incident_narrative",
            canonical_key="incident_narrative",
            field_group="incident_identification",
            semantic_description="Factual, non-graphic description of what happened in the citizen's own words.",
            data_type="text",
            importance="mandatory",
            validation_rule="min_length_15",
            sensitivity="RESTRICTED_SENSITIVE",
            internal_cipher_required=True,
            ncrp_relevant=True,
            ncrp_field_ref="incident_details",
            batch_group="core_incident",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.incident_date_approx",
            canonical_key="incident_date_approx",
            field_group="date_time_chronology",
            semantic_description="Date or approximate timeframe when the incident (or most recent incident) occurred or was discovered.",
            data_type="date",
            importance="mandatory",
            sensitivity="INTERNAL",
            ncrp_relevant=True,
            ncrp_field_ref="incident_datetime",
            batch_group="chronology",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.incident_recurrence",
            canonical_key="incident_recurrence",
            field_group="date_time_chronology",
            semantic_description="Whether the incident is one-time, repeated, or ongoing.",
            data_type="enum",
            allowed_values=["one_time", "repeated", "ongoing", "unknown"],
            importance="mandatory",
            sensitivity="INTERNAL",
            batch_group="chronology",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.first_incident_date_approx",
            canonical_key="first_incident_date_approx",
            field_group="date_time_chronology",
            semantic_description="Approximate date of the first known occurrence when repeated or ongoing.",
            data_type="date",
            importance="conditionally_mandatory",
            condition=ConditionRule(
                expression="incident_recurrence in [repeated, ongoing]",
                trigger_field_equals={"incident_recurrence": ["repeated", "ongoing"]},
            ),
            sensitivity="INTERNAL",
            batch_group="chronology",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.location_state_district",
            canonical_key="location_state_district",
            field_group="location_and_jurisdiction",
            semantic_description="State and district/city relevant to jurisdiction (never exact home address unless voluntarily supplied for safety).",
            data_type="string",
            importance="recommended",
            sensitivity="PII",
            ncrp_relevant=True,
            ncrp_field_ref="state_district",
            batch_group="jurisdiction",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.suspect_identifiers",
            canonical_key="suspect_identifiers",
            field_group="suspect_identifiers",
            semantic_description="Any known suspect identifiers (name, username, phone, email, profile URL). Optional — unknown suspect is allowed.",
            data_type="string",
            importance="optional",
            sensitivity="RESTRICTED_SENSITIVE",
            ncrp_relevant=True,
            ncrp_field_ref="suspect_details",
            batch_group="digital_identity",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.impact_summary",
            canonical_key="impact_summary",
            field_group="financial_and_impact",
            semantic_description="Emotional, safety, reputational, workplace, or practical impact as voluntarily described.",
            data_type="text",
            importance="optional",
            sensitivity="RESTRICTED_SENSITIVE",
            batch_group="impact",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.evidence_refs",
            canonical_key="evidence_refs",
            field_group="digital_evidence",
            semantic_description="References to safe supporting evidence (non-explicit screenshots, email files, URLs, call logs, platform complaint IDs). Never intimate media.",
            data_type="list",
            importance="recommended",
            supports_evidence_extraction=True,
            sensitivity="RESTRICTED_SENSITIVE",
            ncrp_relevant=True,
            ncrp_field_ref="evidence_attachments",
            batch_group="evidence",
        ),
    ]


def make_ws_safety_context_fields(prefix: str) -> list[FieldDefinition]:
    """Conditional safety-context field group — activated only when incident context warrants it."""
    return [
        FieldDefinition(
            field_id=f"ws.{prefix}.immediate_danger",
            canonical_key="immediate_danger",
            field_group="incident_identification",
            semantic_description="Whether the affected person is currently in immediate physical danger.",
            data_type="boolean",
            importance="conditionally_mandatory",
            condition=ConditionRule(
                expression="safety_context_triggered == true",
                trigger_field_equals={"safety_context_triggered": ["true"]},
            ),
            sensitivity="RESTRICTED_SENSITIVE",
            batch_group="safety_context",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.physical_harm_threat",
            canonical_key="physical_harm_threat",
            field_group="incident_identification",
            semantic_description="Whether a threat of physical harm or active attempt to reach the person has occurred.",
            data_type="boolean",
            importance="conditionally_mandatory",
            condition=ConditionRule(
                expression="safety_context_triggered == true",
                trigger_field_equals={"safety_context_triggered": ["true"]},
            ),
            sensitivity="RESTRICTED_SENSITIVE",
            batch_group="safety_context",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.location_exposed_to_suspect",
            canonical_key="location_exposed_to_suspect",
            field_group="location_and_jurisdiction",
            semantic_description="Whether the suspected person knows or has exposed the affected person's current location.",
            data_type="boolean",
            importance="optional",
            condition=ConditionRule(
                expression="safety_context_triggered == true",
                trigger_field_equals={"safety_context_triggered": ["true"]},
            ),
            sensitivity="RESTRICTED_SENSITIVE",
            batch_group="safety_context",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.financial_demand_or_payment",
            canonical_key="financial_demand_or_payment",
            field_group="financial_and_impact",
            semantic_description="Whether any financial demand, extortion payment, or unauthorized transfer occurred.",
            data_type="boolean",
            importance="optional",
            sensitivity="INTERNAL",
            batch_group="financial_link",
        ),
        FieldDefinition(
            field_id=f"ws.{prefix}.financial_amount_demanded_or_paid",
            canonical_key="financial_amount_demanded_or_paid",
            field_group="financial_and_impact",
            semantic_description="Reported amount demanded versus actually transferred (kept distinct).",
            data_type="string",
            importance="conditionally_mandatory",
            condition=ConditionRule(
                expression="financial_demand_or_payment == true",
                trigger_field_equals={"financial_demand_or_payment": ["true"]},
            ),
            sensitivity="FINANCIAL",
            batch_group="financial_link",
        ),
    ]
