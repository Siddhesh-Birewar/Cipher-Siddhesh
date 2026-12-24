"""Authoritative CIPHER Women Safety Subcategory Schema Registry (all 15 exact DB subcategories).

Each blueprint matches the live `public.cipher_category_master` (`category_code = 'WOMEN_SAFETY'`,
`version = 'v1.0.0'`) identifiers verbatim and defines incident-specific semantic fields,
conditional dependencies, evidence rules, and separate NCRP reporting route mappings.
No hardcoded conversational question sentences are stored here.
"""

from __future__ import annotations

from typing import Any

from app.intake.cybercrime.schema_types import ConditionRule, FieldDefinition, SubcategoryBlueprint
from app.intake.women_safety.common_fields import (
    make_ws_common_fields,
    make_ws_safety_context_fields,
)
from app.intake.women_safety.models import WOMEN_SAFETY_SCHEMA_VERSION

_DEFAULT_NCRP_NOTE = (
    "Prepared for citizen review only. No live NCRP submission API is connected; "
    "official complaints must be submitted directly on https://www.cybercrime.gov.in/ "
    "or reported to emergency services (112 / 181)."
)


def _fd(
    prefix: str,
    key: str,
    desc: str,
    purpose: str,
    *,
    data_type: str = "string",
    importance: str = "MANDATORY_SUBCATEGORY",
    condition: ConditionRule | None = None,
    allowed_values: list[str] | None = None,
    sensitivity: str = "RESTRICTED_PII",
    ncrp_relevant: bool = False,
    ncrp_ref: str | None = None,
    evidence_extract: bool = False,
    batch_group: str = "subcategory_specific",
    field_group: str = "subcategory_specific",
) -> FieldDefinition:
    imp_map = {
        "MANDATORY_REGISTRATION": "mandatory",
        "MANDATORY_SUBCATEGORY": "mandatory",
        "CONDITIONALLY_MANDATORY": "conditionally_mandatory",
        "RECOMMENDED": "recommended",
        "OPTIONAL": "optional",
    }
    dt_map = {
        "list_string": "list",
        "date_approx": "date",
    }
    sens_map = {
        "RESTRICTED_PII": "RESTRICTED_SENSITIVE",
        "SENSITIVE_PII": "PII",
        "RESTRICTED_EVIDENCE": "RESTRICTED_SENSITIVE",
    }
    return FieldDefinition(
        field_id=f"ws.{prefix}.{key}",
        canonical_key=key,
        field_group=field_group,  # type: ignore[arg-type]
        semantic_description=f"{desc} ({purpose})",
        data_type=dt_map.get(data_type, data_type),  # type: ignore[arg-type]
        importance=imp_map.get(importance, importance.lower()),  # type: ignore[arg-type]
        condition=condition,
        allowed_values=allowed_values or [],
        sensitivity=sens_map.get(sensitivity, sensitivity),  # type: ignore[arg-type]
        ncrp_relevant=ncrp_relevant,
        ncrp_field_ref=ncrp_ref,
        supports_evidence_extraction=evidence_extract,
        batch_group=batch_group,
    )


def _bp(
    code: str,
    display_name: str,
    description: str,
    ncrp_mapping: str,
    recommended_evidence: list[str],
    specific_fields: list[FieldDefinition],
    notes: str = "",
) -> SubcategoryBlueprint:
    prefix = code.lower()
    return SubcategoryBlueprint(
        subcategory_code=code,
        subcategory_id=code,
        primary_domain="WOMEN_SAFETY",
        display_name=display_name,
        description=description,
        schema_version=WOMEN_SAFETY_SCHEMA_VERSION,
        is_financial=False,
        supports_conditional_financial=True,
        sensitive_by_default=True,
        identity_hiding_recommended=True,
        ncrp_category_mapping=ncrp_mapping,
        ncrp_submission_note=_DEFAULT_NCRP_NOTE,
        recommended_evidence=recommended_evidence,
        fields=make_ws_common_fields(prefix) + specific_fields + make_ws_safety_context_fields(prefix),
        notes=notes,
    )


WOMEN_SAFETY_NCRP_MAPPINGS: dict[str, dict[str, Any]] = {
    "ACID_ATTACKS": {
        "ncrp_category": "Not primarily cybercrime — Emergency / Local Police (112 / 181)",
        "ncrp_route": "LOCAL_POLICE_EMERGENCY_PRIMARY",
        "anonymous_eligible": False,
    },
    "CYBER_HARASSMENT_AGAINST_WOMEN": {
        "ncrp_category": "Women/Children Related Crime — Online Harassment / Cyber Bullying",
        "ncrp_route": "WOMEN_CHILDREN_REPORT_AND_TRACK",
        "anonymous_eligible": False,
    },
    "DOMESTIC_VIOLENCE": {
        "ncrp_category": "Not primarily cybercrime — Women Helpline 181 / Local Police / 112",
        "ncrp_route": "LOCAL_POLICE_EMERGENCY_PRIMARY",
        "anonymous_eligible": False,
    },
    "DOWRY_RELATED_HARASSMENT": {
        "ncrp_category": "Not primarily cybercrime — Women Helpline 181 / Local Police / 112",
        "ncrp_route": "LOCAL_POLICE_EMERGENCY_PRIMARY",
        "anonymous_eligible": False,
    },
    "FORCED_MARRIAGE_RELATED_THREATS": {
        "ncrp_category": "Not primarily cybercrime — Women Helpline 181 / Local Police / 112",
        "ncrp_route": "LOCAL_POLICE_EMERGENCY_PRIMARY",
        "anonymous_eligible": False,
    },
    "IMAGE_BASED_ABUSE": {
        "ncrp_category": "Women/Children Related Crime — Publishing/Transmitting Sexually Explicit / Morphed Content",
        "ncrp_route": "WOMEN_CHILDREN_ANONYMOUS_ELIGIBLE",
        "anonymous_eligible": True,
    },
    "ONLINE_THREATS_AND_INTIMIDATION": {
        "ncrp_category": "Women/Children Related Crime / Other Cybercrime — Online Threats & Intimidation",
        "ncrp_route": "WOMEN_CHILDREN_REPORT_AND_TRACK",
        "anonymous_eligible": False,
    },
    "OTHER_SUPPORTED_WOMEN_SAFETY_AND_DIGNITY_VIOLATIONS": {
        "ncrp_category": "Women/Children Related Crime — Other Cybercrime Against Women",
        "ncrp_route": "WOMEN_CHILDREN_REPORT_AND_TRACK",
        "anonymous_eligible": False,
    },
    "PHYSICAL_ASSAULT": {
        "ncrp_category": "Not primarily cybercrime — Emergency / Local Police (112 / 181)",
        "ncrp_route": "LOCAL_POLICE_EMERGENCY_PRIMARY",
        "anonymous_eligible": False,
    },
    "SEXUAL_ASSAULT": {
        "ncrp_category": "Not primarily cybercrime — Emergency / Local Police (112 / 181)",
        "ncrp_route": "LOCAL_POLICE_EMERGENCY_PRIMARY",
        "anonymous_eligible": False,
    },
    "SEXUAL_HARASSMENT": {
        "ncrp_category": "Women/Children Related Crime — Online/Offline Sexual Harassment",
        "ncrp_route": "WOMEN_CHILDREN_REPORT_AND_TRACK",
        "anonymous_eligible": False,
    },
    "STALKING": {
        "ncrp_category": "Women/Children Related Crime — Cyber Stalking / Stalking",
        "ncrp_route": "WOMEN_CHILDREN_REPORT_AND_TRACK",
        "anonymous_eligible": False,
    },
    "TRAFFICKING_AND_EXPLOITATION": {
        "ncrp_category": "Not primarily cybercrime — Emergency / Anti-Human Trafficking / 112 / 181",
        "ncrp_route": "LOCAL_POLICE_EMERGENCY_PRIMARY",
        "anonymous_eligible": False,
    },
    "VOYEURISM": {
        "ncrp_category": "Women/Children Related Crime — Voyeurism / Sexually Explicit Material",
        "ncrp_route": "WOMEN_CHILDREN_ANONYMOUS_ELIGIBLE",
        "anonymous_eligible": True,
    },
    "WORKPLACE_SEXUAL_HARASSMENT": {
        "ncrp_category": "Internal Complaints Committee (ICC) / SHe-Box / Local Police (plus NCRP if cyber-enabled)",
        "ncrp_route": "WOMEN_CHILDREN_REPORT_AND_TRACK",
        "anonymous_eligible": False,
    },
}


WOMEN_SAFETY_SCHEMA_REGISTRY: dict[str, SubcategoryBlueprint] = {
    # 1. ACID_ATTACKS
    "ACID_ATTACKS": _bp(
        "ACID_ATTACKS",
        "Acid Attacks",
        "Acid attacks",
        WOMEN_SAFETY_NCRP_MAPPINGS["ACID_ATTACKS"]["ncrp_category"],
        ["Medical/hospital record reference (only if voluntarily shared)", "Police complaint/FIR reference", "Prior digital threat screenshots (if any)"],
        [
            _fd("acid_attacks", "attack_or_threat_status", "Whether this is an actual attack, attempted attack, or threat of acid attack.", "Immediate emergency triage.", data_type="enum", allowed_values=["actual_attack", "attempted_attack", "threat_only", "unknown"]),
            _fd("acid_attacks", "medical_attention_status", "Whether medical help has been accessed or is urgently needed (optional).", "Surface 112 guidance without delaying report.", data_type="enum", importance="RECOMMENDED", allowed_values=["received", "needed_urgently", "not_applicable", "prefer_not_to_say"]),
            _fd("acid_attacks", "incident_location_type", "General location setting (public street, workplace, home, etc.).", "Jurisdiction context.", importance="RECOMMENDED"),
            _fd("acid_attacks", "prior_threats_or_digital_contact", "Whether prior threats were sent online or by phone.", "Link digital threat evidence if present.", data_type="boolean", importance="OPTIONAL"),
            _fd("acid_attacks", "threat_channel_or_account", "Platform/phone used for prior threats.", "Digital identity capture.", importance="CONDITIONALLY_MANDATORY", condition=ConditionRule(expression="prior_threats_or_digital_contact == true", trigger_field_equals={"prior_threats_or_digital_contact": ["true"]}), evidence_extract=True),
            _fd("acid_attacks", "police_report_status", "Whether local police/112 have already been notified.", "Avoid duplicate assumptions.", data_type="enum", importance="RECOMMENDED", allowed_values=["reported", "not_reported", "unknown"]),
        ],
        notes="Always triggers immediate 112 / 181 emergency pathway guidance.",
    ),
    # 2. CYBER_HARASSMENT_AGAINST_WOMEN
    "CYBER_HARASSMENT_AGAINST_WOMEN": _bp(
        "CYBER_HARASSMENT_AGAINST_WOMEN",
        "Cyber Harassment Against Women",
        "Cyber harassment against women",
        WOMEN_SAFETY_NCRP_MAPPINGS["CYBER_HARASSMENT_AGAINST_WOMEN"]["ncrp_category"],
        ["Non-explicit screenshots of harassing messages/comments", "Profile URLs/usernames", "Email headers (.eml) if email harassment", "Platform report acknowledgement IDs"],
        [
            _fd("cyber_harassment_against_women", "harassment_pattern", "Primary pattern of digital harassment (cyberbullying, unwanted messages, fake profile, doxxing, email harassment, impersonation).", "Differentiate incident mechanisms.", data_type="enum", allowed_values=["abusive_messages_or_bullying", "fake_or_impersonating_profile", "doxxing_personal_info_exposure", "email_or_messaging_harassment", "unauthorized_account_access", "mixed", "unknown"]),
            _fd("cyber_harassment_against_women", "platforms_involved", "Platforms, apps, groups, or email services involved.", "Identify distribution channels.", data_type="list_string", ncrp_relevant=True, ncrp_ref="platform_source", evidence_extract=True),
            _fd("cyber_harassment_against_women", "affected_account_or_profile", "Affected account handle or email identifier (optional).", "Link digital context.", importance="RECOMMENDED"),
            _fd("cyber_harassment_against_women", "fake_profile_url_or_username", "Fake/impersonating account URL or username.", "Capture impersonation target.", importance="CONDITIONALLY_MANDATORY", condition=ConditionRule(expression="harassment_pattern in [fake_or_impersonating_profile, mixed]", trigger_field_equals={"harassment_pattern": ["fake_or_impersonating_profile", "mixed"]}), evidence_extract=True),
            _fd("cyber_harassment_against_women", "exposed_personal_info_types", "Types of personal information exposed (phone, address, workplace, photos, etc.).", "Assess doxxing safety risk.", data_type="list_string", importance="CONDITIONALLY_MANDATORY", condition=ConditionRule(expression="harassment_pattern in [doxxing_personal_info_exposure, mixed]", trigger_field_equals={"harassment_pattern": ["doxxing_personal_info_exposure", "mixed"]})),
            _fd("cyber_harassment_against_women", "audience_or_distribution_scope", "Whether harassment occurred privately, in a group, or publicly.", "Assess reputational/safety scope.", data_type="enum", importance="RECOMMENDED", allowed_values=["private_dm", "group_or_community", "public_post", "multiple_channels", "unknown"]),
            _fd("cyber_harassment_against_women", "platform_takedown_attempted", "Whether the citizen has reported/blocked on the platform.", "Track moderation status.", data_type="boolean", importance="OPTIONAL"),
        ],
    ),
    # 3. DOMESTIC_VIOLENCE
    "DOMESTIC_VIOLENCE": _bp(
        "DOMESTIC_VIOLENCE",
        "Domestic Violence",
        "Domestic violence",
        WOMEN_SAFETY_NCRP_MAPPINGS["DOMESTIC_VIOLENCE"]["ncrp_category"],
        ["Safe message/call logs (if safe to share)", "Medical or protection order reference (optional)", "Police/181 reference number (if any)"],
        [
            _fd("domestic_violence", "violence_nature_summary", "High-level non-graphic type of harm (physical, emotional, economic, digital surveillance, threat).", "Trauma-informed classification without intrusive details.", data_type="list_string", allowed_values=["physical", "emotional_verbal", "economic_financial", "digital_monitoring_or_control", "threat_intimidation", "prefer_not_to_say"]),
            _fd("domestic_violence", "perpetrator_household_context", "Whether the person shares a household/residence (optional, never forces family details).", "Assess immediate safety & safe-contact risk.", data_type="enum", importance="RECOMMENDED", allowed_values=["same_household", "separated_former_household", "relative_outside_household", "prefer_not_to_say"]),
            _fd("domestic_violence", "device_or_account_compromise", "Whether phone/account/location tracking is suspected.", "Enforce safe-contact precautions.", data_type="boolean", importance="RECOMMENDED"),
            _fd("domestic_violence", "safe_support_available", "Whether a trusted support person or safe shelter/contact is available (optional).", "Safety planning context.", data_type="enum", importance="OPTIONAL", allowed_values=["yes", "no", "unsure", "prefer_not_to_say"]),
            _fd("domestic_violence", "existing_protection_order", "Whether any protection order or prior complaint exists.", "Human specialist continuity.", data_type="enum", importance="OPTIONAL", allowed_values=["yes", "no", "unknown"]),
        ],
    ),
    # 4. DOWRY_RELATED_HARASSMENT
    "DOWRY_RELATED_HARASSMENT": _bp(
        "DOWRY_RELATED_HARASSMENT",
        "Dowry-Related Harassment",
        "Dowry-related harassment",
        WOMEN_SAFETY_NCRP_MAPPINGS["DOWRY_RELATED_HARASSMENT"]["ncrp_category"],
        ["Safe messages/call logs reflecting demands (if safe)", "Financial transfer references (if voluntarily shared)", "Prior complaint/counselling reference (optional)"],
        [
            _fd("dowry_related_harassment", "demand_type_summary", "Nature of reported dowry-related demand or harassment (monetary, property, goods, coercion, threats).", "Core factual scope without graphic detail.", data_type="list_string", allowed_values=["monetary", "property_or_gold", "gifts_or_goods", "verbal_or_emotional_pressure", "physical_threat_or_harm", "prefer_not_to_say"]),
            _fd("dowry_related_harassment", "harassment_channel", "Whether harassment occurred in person, by phone/messaging, or both.", "Route digital evidence if present.", data_type="enum", allowed_values=["in_person", "phone_or_messaging", "both", "unknown"]),
            _fd("dowry_related_harassment", "digital_demand_evidence_available", "Whether safe message/audio/call records of demands exist.", "Evidence readiness.", data_type="boolean", importance="OPTIONAL"),
            _fd("dowry_related_harassment", "coercion_or_threats_present", "Whether threats of harm, eviction, or intimidation are involved.", "Safety-context activation.", data_type="boolean", importance="RECOMMENDED"),
            _fd("dowry_related_harassment", "prior_reporting_or_mediation", "Whether prior police, 181, or counselling report was made.", "Avoid duplicate assumptions.", data_type="enum", importance="OPTIONAL", allowed_values=["yes", "no", "prefer_not_to_say"]),
        ],
    ),
    # 5. FORCED_MARRIAGE_RELATED_THREATS
    "FORCED_MARRIAGE_RELATED_THREATS": _bp(
        "FORCED_MARRIAGE_RELATED_THREATS",
        "Forced Marriage-Related Threats",
        "Forced marriage-related threats",
        WOMEN_SAFETY_NCRP_MAPPINGS["FORCED_MARRIAGE_RELATED_THREATS"]["ncrp_category"],
        ["Threat messages/call logs (if safe to share)", "Any travel/coercion communication references"],
        [
            _fd("forced_marriage_related_threats", "threat_or_coercion_status", "Whether coercion involves pressure, confinement, travel coercion, or explicit threats.", "Immediate risk triage.", data_type="enum", allowed_values=["ongoing_pressure", "explicit_threat", "confinement_or_movement_restriction", "imminent_forced_event", "unknown"]),
            _fd("forced_marriage_related_threats", "imminent_deadline_or_date", "Whether an imminent ceremony or deadline has been set.", "Prioritize urgent safeguarding.", data_type="date_approx", importance="RECOMMENDED"),
            _fd("forced_marriage_related_threats", "digital_coercion_platforms", "Platforms/phone channels used to send threats.", "Digital evidence link.", data_type="list_string", importance="OPTIONAL", evidence_extract=True),
            _fd("forced_marriage_related_threats", "freedom_to_communicate_safely", "Whether the person can safely use their phone/email right now.", "Safe-contact gating.", data_type="enum", importance="RECOMMENDED", allowed_values=["yes", "monitored_restricted", "no", "unknown"]),
        ],
    ),
    # 6. IMAGE_BASED_ABUSE
    "IMAGE_BASED_ABUSE": _bp(
        "IMAGE_BASED_ABUSE",
        "Image-Based Abuse",
        "Image-based abuse",
        WOMEN_SAFETY_NCRP_MAPPINGS["IMAGE_BASED_ABUSE"]["ncrp_category"],
        ["Post/profile/group URLs (DO NOT upload the intimate image itself)", "Non-explicit threat/blackmail screenshots", "Date discovered and platform complaint/takedown IDs"],
        [
            _fd("image_based_abuse", "material_nature_non_graphic", "Non-graphic description of how material was created/altered/misused (original private image, morphed, deepfake/synthetic, video).", "NEVER request the intimate image itself.", data_type="enum", allowed_values=["non_consensual_real_media", "morphed_or_edited_media", "synthetic_or_deepfake_media", "unknown"]),
            _fd("image_based_abuse", "media_distribution_status", "Whether distribution is threatened, actually shared privately, or publicly circulated.", "Distinguish creation consent from sharing consent.", data_type="enum", allowed_values=["THREATENED_DISTRIBUTION", "ACTUAL_DISTRIBUTION", "PRIVATE_RECEIPT", "PUBLIC_CIRCULATION", "UNKNOWN"], ncrp_relevant=True, ncrp_ref="distribution_scope"),
            _fd("image_based_abuse", "platforms_and_urls", "Platforms, profile IDs, or URLs where content appeared or was threatened to appear.", "Takedown & NCRP metadata without storing intimate media.", data_type="list_string", ncrp_relevant=True, ncrp_ref="url_or_platform", evidence_extract=True),
            _fd("image_based_abuse", "date_discovered_approx", "When the affected person discovered the threat or circulation.", "Chronology distinct from creation date.", data_type="date_approx", importance="RECOMMENDED"),
            _fd("image_based_abuse", "sextortion_demand_present", "Whether any demand (money, further images, compliance) was attached.", "Conditional sextortion/financial linkage.", data_type="boolean", importance="RECOMMENDED"),
            _fd("image_based_abuse", "sextortion_deadline", "Whether a deadline was given for the threatened publication.", "Urgency triage.", data_type="string", importance="CONDITIONALLY_MANDATORY", condition=ConditionRule(expression="sextortion_demand_present == true", trigger_field_equals={"sextortion_demand_present": ["true"]})),
            _fd("image_based_abuse", "platform_takedown_status", "Whether platform takedown/StopNCII/reporting has been attempted.", "Avoid duplicate guidance.", data_type="enum", importance="OPTIONAL", allowed_values=["not_attempted", "reported_pending", "partially_removed", "removed", "unknown"]),
        ],
        notes="Strictly forbids requesting or processing intimate/explicit media in LLM/OCR/previews.",
    ),
    # 7. ONLINE_THREATS_AND_INTIMIDATION
    "ONLINE_THREATS_AND_INTIMIDATION": _bp(
        "ONLINE_THREATS_AND_INTIMIDATION",
        "Online Threats and Intimidation",
        "Online threats and intimidation",
        WOMEN_SAFETY_NCRP_MAPPINGS["ONLINE_THREATS_AND_INTIMIDATION"]["ncrp_category"],
        ["Non-explicit screenshots of threat messages", "Sender profile URLs/IDs/phone/email", "Email headers (.eml) if email threats"],
        [
            _fd("online_threats_and_intimidation", "threat_type", "Category of threat (physical harm, reputational, doxxing, blackmail/extortion, workplace/family targeting, other).", "Assess safety & conditional fields.", data_type="enum", allowed_values=["physical_harm", "reputational_or_defamation", "doxxing", "blackmail_or_extortion", "workplace_or_family_targeting", "other", "unknown"]),
            _fd("online_threats_and_intimidation", "threat_platform_or_channel", "Platform, messaging app, email, or call source.", "Digital source attribution.", ncrp_relevant=True, ncrp_ref="platform_source", evidence_extract=True),
            _fd("online_threats_and_intimidation", "threat_content_safe_excerpt", "Brief, safe excerpt or factual summary of the threat (no graphic detail needed).", "Document threat neutrally.", importance="RECOMMENDED", evidence_extract=True),
            _fd("online_threats_and_intimidation", "threat_deadline_or_demand", "Whether a specific deadline or demand was stated.", "Urgency and coercion assessment.", importance="CONDITIONALLY_MANDATORY", condition=ConditionRule(expression="threat_type in [blackmail_or_extortion, physical_harm]", trigger_field_equals={"threat_type": ["blackmail_or_extortion", "physical_harm"]})),
            _fd("online_threats_and_intimidation", "offline_risk_suspected", "Whether the threat appears linked to real-world proximity or identity exposure.", "Activate safety-context group.", data_type="boolean", importance="RECOMMENDED"),
        ],
    ),
    # 8. OTHER_SUPPORTED_WOMEN_SAFETY_AND_DIGNITY_VIOLATIONS
    "OTHER_SUPPORTED_WOMEN_SAFETY_AND_DIGNITY_VIOLATIONS": _bp(
        "OTHER_SUPPORTED_WOMEN_SAFETY_AND_DIGNITY_VIOLATIONS",
        "Other Supported Women Safety and Dignity Violations",
        "Other supported women safety and dignity violations",
        WOMEN_SAFETY_NCRP_MAPPINGS["OTHER_SUPPORTED_WOMEN_SAFETY_AND_DIGNITY_VIOLATIONS"]["ncrp_category"],
        ["Safe supporting screenshots, URLs, or written notes", "Any platform or authority reference IDs"],
        [
            _fd("other_women_safety", "violation_context", "Whether the incident occurred online, offline, or across both environments.", "Route appropriately across NCRP/police.", data_type="enum", allowed_values=["online", "offline", "hybrid_both", "unknown"]),
            _fd("other_women_safety", "platform_or_setting", "Relevant digital platform or physical setting (general, non-intrusive).", "Context for specialist review.", importance="RECOMMENDED", evidence_extract=True),
            _fd("other_women_safety", "dignity_impact_category", "General nature of dignity or safety concern reported.", "Support triage without forcing labels.", importance="OPTIONAL"),
            _fd("other_women_safety", "prior_action_taken", "Any steps already taken (blocking, reporting to platform, police, helpline).", "Avoid redundant guidance.", importance="OPTIONAL"),
        ],
    ),
    # 9. PHYSICAL_ASSAULT
    "PHYSICAL_ASSAULT": _bp(
        "PHYSICAL_ASSAULT",
        "Physical Assault",
        "Physical assault",
        WOMEN_SAFETY_NCRP_MAPPINGS["PHYSICAL_ASSAULT"]["ncrp_category"],
        ["Hospital/MLC reference (only if voluntarily shared)", "Police complaint/FIR reference (if any)", "Related digital threat messages (if any)"],
        [
            _fd("physical_assault", "assault_setting", "General setting where the incident occurred (public space, transit, workplace, residence, other).", "Jurisdiction & safety context.", data_type="enum", allowed_values=["public_space", "transit", "workplace", "residence", "other", "prefer_not_to_say"]),
            _fd("physical_assault", "injury_or_medical_need", "Whether medical care was needed or is currently needed (no graphic description required).", "Immediate safety support.", data_type="enum", importance="RECOMMENDED", allowed_values=["received_care", "needs_urgent_care", "minor_or_none", "prefer_not_to_say"]),
            _fd("physical_assault", "witness_or_cctv_available", "Whether witnesses or CCTV/camera footage may exist nearby.", "Preservation pointer (optional).", data_type="enum", importance="OPTIONAL", allowed_values=["yes", "no", "unknown"]),
            _fd("physical_assault", "prior_digital_harassment_link", "Whether preceded by online harassment/stalking.", "Cross-reference digital evidence.", data_type="boolean", importance="OPTIONAL"),
        ],
    ),
    # 10. SEXUAL_ASSAULT
    "SEXUAL_ASSAULT": _bp(
        "SEXUAL_ASSAULT",
        "Sexual Assault",
        "Sexual assault",
        WOMEN_SAFETY_NCRP_MAPPINGS["SEXUAL_ASSAULT"]["ncrp_category"],
        ["No graphic details or sensitive images required", "Police/181/hospital reference (only if voluntarily shared)"],
        [
            _fd("sexual_assault", "incident_setting_general", "General setting where the incident occurred (optional, non-intrusive).", "Jurisdiction context only.", importance="OPTIONAL"),
            _fd("sexual_assault", "immediate_medical_or_support_need", "Whether immediate medical, crisis, or legal support information is helpful.", "Trauma-informed support routing.", data_type="enum", importance="RECOMMENDED", allowed_values=["yes_share_helplines", "already_supported", "no_thanks", "prefer_not_to_say"]),
            _fd("sexual_assault", "digital_blackmail_or_recording_threat", "Whether any recording, threat, or digital communication is also involved.", "Activate restricted-evidence boundary without asking for media.", data_type="boolean", importance="OPTIONAL"),
            _fd("sexual_assault", "police_report_status", "Whether local police/112/181 have been contacted.", "Avoid duplicate assumptions.", data_type="enum", importance="OPTIONAL", allowed_values=["reported", "not_reported", "prefer_not_to_say"]),
        ],
        notes="Strictly trauma-informed: never ask for graphic descriptions or force repeated recounting.",
    ),
    # 11. SEXUAL_HARASSMENT
    "SEXUAL_HARASSMENT": _bp(
        "SEXUAL_HARASSMENT",
        "Sexual Harassment",
        "Sexual harassment",
        WOMEN_SAFETY_NCRP_MAPPINGS["SEXUAL_HARASSMENT"]["ncrp_category"],
        ["Non-explicit screenshots of unwanted messages/calls", "Sender identifiers/URLs", "Objection/blocking records (only if voluntarily supplied)"],
        [
            _fd("sexual_harassment", "harassment_channel_type", "Whether unwanted conduct occurred digitally, in person, or both.", "Route NCRP vs local police appropriately.", data_type="enum", allowed_values=["digital_communication", "in_person", "both", "unknown"]),
            _fd("sexual_harassment", "unwanted_conduct_category", "Non-graphic category of unwanted conduct (remarks, messages, advances, threats, unsolicited media).", "No graphic description required.", data_type="list_string", allowed_values=["unwanted_messages", "verbal_remarks", "unsolicited_explicit_media", "coercion_or_advances", "threats", "prefer_not_to_say"]),
            _fd("sexual_harassment", "communication_platform", "Digital platform/app/email used (when digital or both).", "Digital evidence source.", importance="CONDITIONALLY_MANDATORY", condition=ConditionRule(expression="harassment_channel_type in [digital_communication, both]", trigger_field_equals={"harassment_channel_type": ["digital_communication", "both"]}), evidence_extract=True),
            _fd("sexual_harassment", "explicit_objection_supplied", "Whether complainant voluntarily noted an objection or request to stop (never a prerequisite).", "Optional chronology enrichment only.", data_type="enum", importance="OPTIONAL", allowed_values=["yes", "no", "not_safe_to_object", "prefer_not_to_say"]),
        ],
    ),
    # 12. STALKING
    "STALKING": _bp(
        "STALKING",
        "Stalking",
        "Stalking",
        WOMEN_SAFETY_NCRP_MAPPINGS["STALKING"]["ncrp_category"],
        ["Screenshots of repeated unwanted contact", "Multiple suspect account URLs/handles", "Call logs or monitoring alerts (if any)"],
        [
            _fd("stalking", "stalking_mode", "Whether stalking is online/cyberstalking, physical/in-person, or both.", "Assess real-world risk and NCRP mapping.", data_type="enum", allowed_values=["online_cyberstalking", "physical_in_person", "both_hybrid", "unknown"]),
            _fd("stalking", "platforms_or_locations", "Platforms, messaging apps, or general areas where unwanted following/contact occurs.", "Pattern mapping.", data_type="list_string", ncrp_relevant=True, ncrp_ref="platform_source", evidence_extract=True),
            _fd("stalking", "contact_frequency", "Approximate frequency of unwanted contact/monitoring.", "Escalation tracking.", importance="RECOMMENDED"),
            _fd("stalking", "multiple_accounts_used", "Whether the person uses multiple fake/alternate accounts.", "Trigger multi-account capture.", data_type="boolean", importance="OPTIONAL"),
            _fd("stalking", "offline_following_or_contact", "Whether online stalking appears linked to real-world following or waiting near home/work.", "Safety-context escalation trigger.", data_type="boolean", importance="RECOMMENDED"),
            _fd("stalking", "monitoring_or_location_exposure", "Whether account/device monitoring or location exposure is suspected.", "Digital security & safety context.", data_type="boolean", importance="OPTIONAL"),
        ],
    ),
    # 13. TRAFFICKING_AND_EXPLOITATION
    "TRAFFICKING_AND_EXPLOITATION": _bp(
        "TRAFFICKING_AND_EXPLOITATION",
        "Trafficking and Exploitation",
        "Trafficking and exploitation",
        WOMEN_SAFETY_NCRP_MAPPINGS["TRAFFICKING_AND_EXPLOITATION"]["ncrp_category"],
        ["Fake job/travel ad screenshots (if safe)", "Contact numbers/URLs/agents referenced", "Any payment receipts (if applicable)"],
        [
            _fd("trafficking_and_exploitation", "exploitation_indication", "High-level nature of concern (coerced labor, fake job lure, movement restriction, sexual exploitation, debt coercion).", "Urgent safeguarding triage.", data_type="list_string", allowed_values=["fake_job_or_recruitment_lure", "movement_restriction", "coerced_labor", "sexual_exploitation", "debt_or_document_withholding", "unknown", "prefer_not_to_say"]),
            _fd("trafficking_and_exploitation", "person_current_safety_status", "Whether the affected person is currently safe or urgently needs help.", "Immediate 112/181 escalation.", data_type="enum", allowed_values=["immediate_danger", "restricted_freedom", "currently_safe_reporting_past", "unknown"]),
            _fd("trafficking_and_exploitation", "recruitment_or_contact_platform", "Online platform, agent, or messaging group used for contact/luring.", "Preserve digital trace.", importance="RECOMMENDED", evidence_extract=True),
            _fd("trafficking_and_exploitation", "documents_or_money_withheld", "Whether identity documents or wages/money were withheld or demanded.", "Conditional Online Fraud link.", data_type="boolean", importance="OPTIONAL"),
        ],
        notes="Always triggers emergency pathway (112/181). Check Child Safety boundary immediately if minor suspected.",
    ),
    # 14. VOYEURISM
    "VOYEURISM": _bp(
        "VOYEURISM",
        "Voyeurism",
        "Voyeurism",
        WOMEN_SAFETY_NCRP_MAPPINGS["VOYEURISM"]["ncrp_category"],
        ["DO NOT upload explicit/recorded media", "General location/date/platform URL where suspected", "Any threat/message screenshot (non-explicit)"],
        [
            _fd("voyeurism", "capture_method_suspected", "Suspected method (hidden camera, phone recording, peeking, unauthorized livestream/screen capture).", "Incident mechanism without graphic detail.", data_type="enum", allowed_values=["hidden_camera_device", "phone_or_handheld_recording", "unauthorized_livestream_or_capture", "in_person_observation", "unknown"]),
            _fd("voyeurism", "setting_type", "General setting (changing room, washroom, hostel/PG, hotel, workplace, home, public area).", "Jurisdiction & safety risk.", importance="RECOMMENDED"),
            _fd("voyeurism", "media_distribution_status", "Whether captured material is suspected to be shared, threatened to be shared, or retained privately.", "Restricted-evidence boundary.", data_type="enum", allowed_values=["THREATENED_DISTRIBUTION", "ACTUAL_DISTRIBUTION", "PRIVATE_RECEIPT", "PUBLIC_CIRCULATION", "UNKNOWN"], ncrp_relevant=True, ncrp_ref="distribution_scope"),
            _fd("voyeurism", "platforms_or_urls_if_shared", "Platform/URL metadata if shared online (never upload the media).", "Safe takedown metadata.", data_type="list_string", importance="CONDITIONALLY_MANDATORY", condition=ConditionRule(expression="media_distribution_status in [ACTUAL_DISTRIBUTION, PUBLIC_CIRCULATION]", trigger_field_equals={"media_distribution_status": ["ACTUAL_DISTRIBUTION", "PUBLIC_CIRCULATION"]})),
        ],
        notes="Strictly forbids requesting/processing explicit media. Eligible for NCRP anonymous route notice.",
    ),
    # 15. WORKPLACE_SEXUAL_HARASSMENT
    "WORKPLACE_SEXUAL_HARASSMENT": _bp(
        "WORKPLACE_SEXUAL_HARASSMENT",
        "Workplace Sexual Harassment",
        "Workplace sexual harassment",
        WOMEN_SAFETY_NCRP_MAPPINGS["WORKPLACE_SEXUAL_HARASSMENT"]["ncrp_category"],
        ["Non-explicit work emails/messages/screenshots", "HR/ICC complaint acknowledgement (if filed)", "Witness/date log (optional)"],
        [
            _fd("workplace_sexual_harassment", "workplace_sector_or_type", "General workplace type (private company, government, educational institution, gig/remote, other) — employer name optional.", "ICC / SHe-Box routing guidance.", data_type="enum", allowed_values=["private_organization", "government_public", "educational_institution", "remote_or_gig", "other", "prefer_not_to_say"]),
            _fd("workplace_sexual_harassment", "channel_context", "Whether conduct occurred in-person at workplace, on work digital tools (email/Slack/WhatsApp), or both.", "Separate cyber vs offline routing.", data_type="enum", allowed_values=["in_person_workplace", "work_digital_tools", "both", "unknown"]),
            _fd("workplace_sexual_harassment", "icc_complaint_status", "Whether an internal complaint (ICC / HR / SHe-Box) has been filed.", "Avoid duplicating internal steps.", data_type="enum", importance="RECOMMENDED", allowed_values=["not_filed", "filed_pending", "retaliation_reported", "no_icc_available", "prefer_not_to_say"]),
            _fd("workplace_sexual_harassment", "retaliation_or_career_threat", "Whether retaliation, dismissal threat, or hostile action was reported.", "Escalation context.", data_type="boolean", importance="OPTIONAL"),
            _fd("workplace_sexual_harassment", "work_digital_identifiers", "Email/chat platform used when digital harassment occurred.", "Safe evidence link.", importance="CONDITIONALLY_MANDATORY", condition=ConditionRule(expression="channel_context in [work_digital_tools, both]", trigger_field_equals={"channel_context": ["work_digital_tools", "both"]}), evidence_extract=True),
        ],
    ),
}


def list_women_safety_blueprints() -> list[SubcategoryBlueprint]:
    return [WOMEN_SAFETY_SCHEMA_REGISTRY[k] for k in sorted(WOMEN_SAFETY_SCHEMA_REGISTRY.keys())]


def get_women_safety_blueprint(subcategory_code: str | None) -> SubcategoryBlueprint:
    norm = (subcategory_code or "").strip().upper()
    if norm in WOMEN_SAFETY_SCHEMA_REGISTRY:
        return WOMEN_SAFETY_SCHEMA_REGISTRY[norm]
    return WOMEN_SAFETY_SCHEMA_REGISTRY["OTHER_SUPPORTED_WOMEN_SAFETY_AND_DIGNITY_VIOLATIONS"]
