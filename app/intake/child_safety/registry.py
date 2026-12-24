"""Authoritative CIPHER Child Safety Subcategory Schema Registry (all 15 exact Category Master entries).

Every blueprint matches the exact `public.cipher_category_master` (`category_code = 'CHILD_SAFETY'`,
`version = 'v1.0.0'`) identifiers from `app.policy.master.SUBCATEGORIES_BY_PRIMARY['CHILD_SAFETY']`.
Each entry defines distinct, incident-specific semantic fields, conditional dependencies,
safe evidence requirements, and a SEPARATE official Indian reporting route mapping.
No hardcoded conversational question sentences are stored here.
"""

from __future__ import annotations

from typing import Any

from app.intake.child_safety.common_fields import (
    make_cs_common_fields,
    make_cs_safety_context_fields,
)
from app.intake.child_safety.models import CHILD_SAFETY_SCHEMA_VERSION
from app.intake.cybercrime.schema_types import ConditionRule, FieldDefinition, SubcategoryBlueprint

_DEFAULT_OFFICIAL_NOTE = (
    "Prepared for human safeguarding review only. No live external government submission API is connected. "
    "Official routes: Child Helpline 1098 (24x7, integrated with ERSS 112 under Mission Vatsalya), "
    "Emergency 112, NCRP https://www.cybercrime.gov.in/, and NCPCR POCSO e-Box https://pocso.ncpcr.gov.in/."
)


def _fd(
    prefix: str,
    key: str,
    desc: str,
    *,
    data_type: str = "string",
    importance: str = "recommended",
    condition: ConditionRule | None = None,
    allowed_values: list[str] | None = None,
    sensitivity: str = "RESTRICTED_SENSITIVE",
    ncrp_relevant: bool = False,
    ncrp_ref: str | None = None,
    evidence_extract: bool = False,
    batch_group: str = "subcategory_specific",
    field_group: str = "subcategory_specific",
) -> FieldDefinition:
    return FieldDefinition(
        field_id=f"cs.{prefix}.{key}",
        canonical_key=key,
        field_group=field_group,  # type: ignore[arg-type]
        semantic_description=desc,
        data_type=data_type,  # type: ignore[arg-type]
        importance=importance,  # type: ignore[arg-type]
        condition=condition,
        allowed_values=allowed_values or [],
        sensitivity=sensitivity,  # type: ignore[arg-type]
        ncrp_relevant=ncrp_relevant,
        ncrp_field_ref=ncrp_ref,
        supports_evidence_extraction=evidence_extract,
        batch_group=batch_group,
    )


def _bp(
    code: str,
    display_name: str,
    description: str,
    recommended_evidence: list[str],
    specific_fields: list[FieldDefinition],
    ncrp_mapping: str,
) -> SubcategoryBlueprint:
    prefix = code.lower()
    return SubcategoryBlueprint(
        subcategory_code=code,
        subcategory_id=code,
        primary_domain="CHILD_SAFETY",
        display_name=display_name,
        description=description,
        schema_version=CHILD_SAFETY_SCHEMA_VERSION,
        fields=[
            *make_cs_common_fields(prefix),
            *specific_fields,
            *make_cs_safety_context_fields(prefix),
        ],
        recommended_evidence=recommended_evidence,
        ncrp_category_mapping=ncrp_mapping,
    )


# Separately maintained official Indian reporting-route mappings (NOT identical to CIPHER taxonomy).
CHILD_SAFETY_OFFICIAL_ROUTE_MAPPINGS: dict[str, dict[str, Any]] = {
    "CHILD_SEXUAL_ABUSE_CONCERNS": {
        "primary_route": "NCPCR_POCSO_EBOX",
        "secondary_routes": ["SJPU_LOCAL_POLICE_PRIMARY", "NCRP_ANONYMOUS_ELIGIBLE_SPECIFIED_CATEGORIES", "CHILD_HELPLINE_1098_ERSS_112"],
        "ncrp_anonymous_eligible": True,
        "legal_reference": "POCSO Act 2012 (Sec 2, 19, 21, 23, 24-27); JJ Act 2015 (Sec 74)",
        "note": "Eligible for NCRP anonymous reporting ONLY for specified CSAM/RGR/explicit content categories. Mandatory human safeguarding review & SJPU/local police pathway.",
    },
    "ONLINE_GROOMING": {
        "primary_route": "NCRP_REPORT_AND_TRACK",
        "secondary_routes": ["NCPCR_POCSO_EBOX", "SJPU_LOCAL_POLICE_PRIMARY", "CHILD_HELPLINE_1098_ERSS_112"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "POCSO Act 2012 (Sec 11/12/19 context — human review only, no AI legal conclusion); IT Act 2000",
        "note": _DEFAULT_OFFICIAL_NOTE,
    },
    "ONLINE_EXPLOITATION": {
        "primary_route": "NCRP_ANONYMOUS_ELIGIBLE_SPECIFIED_CATEGORIES",
        "secondary_routes": ["NCPCR_POCSO_EBOX", "SJPU_LOCAL_POLICE_PRIMARY", "CHILD_HELPLINE_1098_ERSS_112"],
        "ncrp_anonymous_eligible": True,
        "legal_reference": "POCSO Act 2012; IT Act 2000 Sec 67B context (human review required)",
        "note": "NCRP anonymous reporting applies strictly to specified CSAM/RGR/explicit content categories. Never upload prohibited media.",
    },
    "CHILD_CYBERBULLYING": {
        "primary_route": "NCRP_OTHER_CYBERCRIMES",
        "secondary_routes": ["NCRP_REPORT_AND_TRACK", "CHILD_HELPLINE_1098_ERSS_112"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "IT Act 2000; JJ Act 2015 (Sec 74 identity protection)",
        "note": _DEFAULT_OFFICIAL_NOTE,
    },
    "ONLINE_BLACKMAIL_AND_THREATS": {
        "primary_route": "NCRP_REPORT_AND_TRACK",
        "secondary_routes": ["SJPU_LOCAL_POLICE_PRIMARY", "NCPCR_POCSO_EBOX", "CHILD_HELPLINE_1098_ERSS_112"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "POCSO Act 2012 (if sexual coercion concerned — human review); BNS/IT Act context",
        "note": _DEFAULT_OFFICIAL_NOTE,
    },
    "PHYSICAL_ABUSE": {
        "primary_route": "SJPU_LOCAL_POLICE_PRIMARY",
        "secondary_routes": ["CHILD_HELPLINE_1098_ERSS_112", "NCPCR_POCSO_EBOX"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "JJ Act 2015; POCSO Act 2012 (where applicable — human review)",
        "note": "Primarily an offline child-protection matter; route to 112/1098 and SJPU/local police rather than NCRP anonymous portal.",
    },
    "SCHOOL_RELATED_ABUSE": {
        "primary_route": "SJPU_LOCAL_POLICE_PRIMARY",
        "secondary_routes": ["CHILD_HELPLINE_1098_ERSS_112", "NCPCR_POCSO_EBOX"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "JJ Act 2015; POCSO Act 2012 Sec 19/21 reporting context",
        "note": "Institutional child-protection route via 1098/SJPU/NCPCR/DCPU. Do not force school name unless safe and necessary.",
    },
    "BULLYING_AND_INTIMIDATION": {
        "primary_route": "CHILD_HELPLINE_1098_ERSS_112",
        "secondary_routes": ["SJPU_LOCAL_POLICE_PRIMARY"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "JJ Act 2015; NCPCR child-protection guidelines",
        "note": "Offline bullying/intimidation route via Child Helpline 1098, school safeguarding review, or SJPU if threats/injury occur.",
    },
    "CORPORAL_PUNISHMENT": {
        "primary_route": "CHILD_HELPLINE_1098_ERSS_112",
        "secondary_routes": ["SJPU_LOCAL_POLICE_PRIMARY"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "RTE Act 2009 Sec 17; JJ Act 2015 Sec 75 context (human review)",
        "note": "Route via Child Helpline 1098, NCPCR e-BaalNidan/1098, and District Child Protection Unit (DCPU).",
    },
    "CHILD_TRAFFICKING": {
        "primary_route": "SJPU_LOCAL_POLICE_PRIMARY",
        "secondary_routes": ["CHILD_HELPLINE_1098_ERSS_112"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "JJ Act 2015; BNS trafficking provisions (human legal review required)",
        "note": "High-urgency child-protection route: ERSS 112, Child Helpline 1098, and Anti-Human Trafficking Unit / SJPU.",
    },
    "CHILD_LABOUR_AND_EXPLOITATION": {
        "primary_route": "CHILD_HELPLINE_1098_ERSS_112",
        "secondary_routes": ["SJPU_LOCAL_POLICE_PRIMARY"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "Child and Adolescent Labour (Prohibition and Regulation) Act; JJ Act 2015",
        "note": "Route via Child Helpline 1098, District Child Protection Unit (DCPU), and local labour/police authorities.",
    },
    "NEGLECT_AND_ABANDONMENT": {
        "primary_route": "CHILD_HELPLINE_1098_ERSS_112",
        "secondary_routes": ["SJPU_LOCAL_POLICE_PRIMARY"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "JJ Act 2015 (Child in Need of Care and Protection); Mission Vatsalya",
        "note": "Route via Child Helpline 1098 (integrated with ERSS 112) and Child Welfare Committee (CWC) / DCPU.",
    },
    "MISSING_OR_ENDANGERED_CHILDREN": {
        "primary_route": "CHILD_HELPLINE_1098_ERSS_112",
        "secondary_routes": ["SJPU_LOCAL_POLICE_PRIMARY"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "JJ Act 2015; Mission Vatsalya / TrackChild context",
        "note": "Immediate emergency route: call 112 and 1098 immediately. CIPHER cannot dispatch police or search teams.",
    },
    "UNSAFE_SCHOOL_TRANSPORT": {
        "primary_route": "CHILD_HELPLINE_1098_ERSS_112",
        "secondary_routes": ["SJPU_LOCAL_POLICE_PRIMARY"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "JJ Act 2015; state school transport safety guidelines",
        "note": "Route via 1098, 112 (if immediate hazard), local transport/police authority, and school safety review.",
    },
    "OTHER_SUPPORTED_CHILD_SAFETY_AND_PROTECTION_CONCERNS": {
        "primary_route": "CHILD_HELPLINE_1098_ERSS_112",
        "secondary_routes": ["NCRP_REPORT_AND_TRACK", "SJPU_LOCAL_POLICE_PRIMARY", "NCPCR_POCSO_EBOX"],
        "ncrp_anonymous_eligible": False,
        "legal_reference": "JJ Act 2015; POCSO Act 2012 (where applicable — human review)",
        "note": _DEFAULT_OFFICIAL_NOTE,
    },
}


CHILD_SAFETY_SCHEMA_REGISTRY: dict[str, SubcategoryBlueprint] = {
    # 1. CHILD_SEXUAL_ABUSE_CONCERNS
    "CHILD_SEXUAL_ABUSE_CONCERNS": _bp(
        "CHILD_SEXUAL_ABUSE_CONCERNS",
        "Child sexual abuse concerns",
        "Concerns of sexual abuse or inappropriate sexual conduct involving a child (under 18). Zero CSAM/explicit media uploads permitted.",
        ["Safe metadata-only reference (never explicit media)", "Prior 1098 / 112 / POCSO e-Box reference if any"],
        [
            _fd("child_sexual_abuse_concerns", "incident_setting_type", "General setting type where concern arose (online, home, school, community, transport, unknown) without forcing identifying address.", data_type="enum", allowed_values=["online", "home", "school", "community", "transport", "other", "unknown"], importance="recommended", batch_group="incident_context"),
            _fd("child_sexual_abuse_concerns", "suspect_relationship_to_child", "General role/relationship of suspected person to child if known and safe to share (stranger, acquaintance, family_member, staff, peer, unknown).", data_type="enum", allowed_values=["stranger", "online_contact", "acquaintance", "family_member", "staff_or_teacher", "peer", "unknown"], importance="optional", batch_group="suspect_context"),
            _fd("child_sexual_abuse_concerns", "csam_or_media_reference_only", "Whether unlawful media is mentioned (safe metadata reference only — NEVER upload or describe graphically).", data_type="boolean", importance="optional", batch_group="safe_evidence"),
            _fd("child_sexual_abuse_concerns", "medical_or_support_needed", "Whether urgent medical or counselling support may be needed.", data_type="enum", allowed_values=["YES", "NO", "UNCERTAIN", "UNKNOWN"], importance="optional", batch_group="immediate_safety"),
        ],
        "NCPCR_POCSO_EBOX",
    ),
    # 2. ONLINE_GROOMING
    "ONLINE_GROOMING": _bp(
        "ONLINE_GROOMING",
        "Online grooming",
        "Suspected online grooming, boundary-pushing, secrecy requests, or inappropriate approaches to a child via apps, social media, or games.",
        ["Platform/game handle metadata", "Safe non-explicit chat reference", "Prior platform report ID"],
        [
            _fd("online_grooming", "platform_or_game", "Online platform, messaging app, social network, or gaming service used.", importance="mandatory", ncrp_relevant=True, ncrp_ref="platform", batch_group="grooming_core"),
            _fd("online_grooming", "first_contact_approx", "Approximate date or period when the unknown contact first started communicating.", importance="recommended", batch_group="grooming_core"),
            _fd("online_grooming", "secrecy_or_boundary_crossing", "Whether the person asked the child to keep secrets, move apps, or share personal details.", data_type="boolean", importance="recommended", batch_group="grooming_risk"),
            _fd("online_grooming", "personal_info_requested", "Types of personal details asked for (school, address, phone, photos, schedule) — metadata categories only.", data_type="list", importance="optional", batch_group="grooming_risk"),
            _fd("online_grooming", "meeting_or_offline_attempt", "Whether any in-person meeting was suggested or planned.", data_type="boolean", importance="recommended", batch_group="immediate_safety"),
            _fd("online_grooming", "account_reported_or_blocked", "Whether the account has already been blocked or reported on the platform.", data_type="boolean", importance="optional", batch_group="safe_evidence"),
        ],
        "NCRP_REPORT_AND_TRACK",
    ),
    # 3. ONLINE_EXPLOITATION
    "ONLINE_EXPLOITATION": _bp(
        "ONLINE_EXPLOITATION",
        "Online exploitation",
        "Online sexual or commercial exploitation of a child, including CSAM circulation references (metadata only — never upload prohibited media).",
        ["Safe URL/content reference metadata (never media files)", "Platform account identifier", "Existing report ticket ID"],
        [
            _fd("online_exploitation", "exploitation_pattern", "High-level pattern (coerced content, circulation reference, solicitation, financial/commercial exploitation, other, unknown).", data_type="enum", allowed_values=["coerced_content", "circulation_reference", "solicitation", "commercial_exploitation", "other", "unknown"], importance="recommended", batch_group="exploitation_core"),
            _fd("online_exploitation", "platform_or_service", "Platform, app, group, or website where the exploitation or reference was encountered.", importance="mandatory", ncrp_relevant=True, batch_group="exploitation_core"),
            _fd("online_exploitation", "how_encountered", "How the issue or reference was discovered (direct contact, third-party alert, search/feed, unknown) without graphic description.", data_type="string", importance="optional", batch_group="exploitation_core"),
            _fd("online_exploitation", "safe_url_or_content_ref", "Safe metadata reference (domain/account/ticket ID) — never paste explicit media.", data_type="string", importance="optional", ncrp_relevant=True, batch_group="safe_evidence"),
            _fd("online_exploitation", "financial_demand_present", "Whether money or payment was demanded or offered.", data_type="boolean", importance="optional", batch_group="exploitation_risk"),
            _fd("online_exploitation", "payment_channel_mentioned", "Payment channel mentioned (UPI, wallet, gift card, bank, crypto), only if money was involved.", condition=ConditionRule(expression="financial_demand_present == true", trigger_field_equals={"financial_demand_present": ["true", "True"]}), importance="conditionally_mandatory", batch_group="exploitation_risk"),
        ],
        "NCRP_ANONYMOUS_ELIGIBLE_SPECIFIED_CATEGORIES",
    ),
    # 4. CHILD_CYBERBULLYING
    "CHILD_CYBERBULLYING": _bp(
        "CHILD_CYBERBULLYING",
        "Child cyberbullying",
        "Repeated online harassment, humiliation, fake profiles, exclusion, or intimidation targeting a child.",
        ["Non-explicit message/comment metadata", "Platform profile handle/URL", "Platform report confirmation"],
        [
            _fd("child_cyberbullying", "platforms_involved", "Apps, social networks, group chats, or gaming platforms involved.", data_type="list", importance="mandatory", ncrp_relevant=True, batch_group="bullying_core"),
            _fd("child_cyberbullying", "frequency_or_pattern", "Approximate frequency (single incident, repeated daily/weekly, ongoing group campaign).", data_type="string", importance="recommended", batch_group="bullying_core"),
            _fd("child_cyberbullying", "fake_profile_or_impersonation", "Whether a fake profile or impersonation account was created for the child.", data_type="boolean", importance="optional", batch_group="bullying_risk"),
            _fd("child_cyberbullying", "private_info_exposed", "Whether personal details (doxxing, phone, location) were shared without consent.", data_type="boolean", importance="optional", batch_group="bullying_risk"),
            _fd("child_cyberbullying", "physical_threat_included", "Whether online bullying includes any threat of offline harm.", data_type="boolean", importance="recommended", batch_group="immediate_safety"),
        ],
        "NCRP_OTHER_CYBERCRIMES",
    ),
    # 5. ONLINE_BLACKMAIL_AND_THREATS
    "ONLINE_BLACKMAIL_AND_THREATS": _bp(
        "ONLINE_BLACKMAIL_AND_THREATS",
        "Online blackmail and threats",
        "Sextortion, coercion, blackmail, or threatening online communications targeting a child.",
        ["Safe threat message metadata (non-explicit)", "Sender account handle", "Payment/demand metadata if any"],
        [
            _fd("online_blackmail_and_threats", "communication_channel", "Platform, app, email, or messaging service used to send threats.", importance="mandatory", ncrp_relevant=True, batch_group="blackmail_core"),
            _fd("online_blackmail_and_threats", "threat_nature", "High-level category of threat (publish private content, physical harm, money extortion, self-harm pressure, reputation harm, other).", data_type="enum", allowed_values=["publish_private_content", "physical_harm", "money_extortion", "self_harm_pressure", "reputation_harm", "other"], importance="recommended", batch_group="blackmail_core"),
            _fd("online_blackmail_and_threats", "deadline_given", "Whether the sender gave a deadline or countdown for the threat.", data_type="string", importance="optional", batch_group="blackmail_urgency"),
            _fd("online_blackmail_and_threats", "content_published_already", "Whether any threatened content has already been shared or only threatened.", data_type="enum", allowed_values=["THREATENED_ONLY", "SHARED_ALREADY", "UNKNOWN"], importance="recommended", batch_group="blackmail_urgency"),
            _fd("online_blackmail_and_threats", "payment_demanded", "Whether money or gift cards were demanded.", data_type="boolean", importance="optional", batch_group="blackmail_financial"),
            _fd("online_blackmail_and_threats", "payment_amount_and_method", "Amount and payment method demanded (if money was demanded).", condition=ConditionRule(expression="payment_demanded == true", trigger_field_equals={"payment_demanded": ["true", "True"]}), importance="conditionally_mandatory", batch_group="blackmail_financial"),
        ],
        "NCRP_REPORT_AND_TRACK",
    ),
    # 6. PHYSICAL_ABUSE
    "PHYSICAL_ABUSE": _bp(
        "PHYSICAL_ABUSE",
        "Physical abuse",
        "Physical harm, assault, or non-accidental injury affecting a child (offline/community/domestic).",
        ["Medical record reference (metadata only, authorized review)", "Prior 1098/112/police reference"],
        [
            _fd("physical_abuse", "injury_or_medical_attention", "Whether immediate injury or urgent medical attention is reported.", data_type="enum", allowed_values=["URGENT_MEDICAL_NEEDED", "INJURY_REPORTED", "NO_VISIBLE_INJURY", "UNKNOWN"], importance="recommended", batch_group="immediate_safety"),
            _fd("physical_abuse", "incident_setting", "General setting where physical harm occurred (home, street, institution, workplace, unknown).", data_type="string", importance="recommended", batch_group="physical_core"),
            _fd("physical_abuse", "repeated_pattern", "Whether this appears to be a single event or repeated incidents.", data_type="enum", allowed_values=["SINGLE", "REPEATED", "UNKNOWN"], importance="optional", batch_group="physical_core"),
            _fd("physical_abuse", "safe_shelter_available", "Whether the child currently has a safe adult/place away from the suspected offender.", data_type="enum", allowed_values=["YES", "NO", "UNCERTAIN", "UNKNOWN"], importance="recommended", batch_group="immediate_safety"),
        ],
        "SJPU_LOCAL_POLICE_PRIMARY",
    ),
    # 7. SCHOOL_RELATED_ABUSE
    "SCHOOL_RELATED_ABUSE": _bp(
        "SCHOOL_RELATED_ABUSE",
        "School-related abuse",
        "Abuse, neglect, or unsafe conduct concerning a child within an educational/school setting.",
        ["Safe written complaint reference to school/management if any", "Prior 1098/DCPU/NCPCR reference"],
        [
            _fd("school_related_abuse", "school_area_general", "General district/area of the school (exact school name only if safe and necessary for safeguarding).", importance="optional", batch_group="school_context"),
            _fd("school_related_abuse", "alleged_actor_role", "General role of alleged person (staff, teacher, transport_staff, peer, visitor, unknown).", data_type="enum", allowed_values=["staff", "teacher", "transport_staff", "peer", "visitor", "unknown"], importance="recommended", batch_group="school_context"),
            _fd("school_related_abuse", "school_authority_informed", "Whether the school safeguarding/head authority has already been notified.", data_type="enum", allowed_values=["YES", "NO", "UNSAFE_TO_INFORM", "UNKNOWN"], importance="optional", batch_group="school_response"),
            _fd("school_related_abuse", "other_children_at_risk", "Whether other children in the same setting may also be affected.", data_type="enum", allowed_values=["YES", "NO", "UNKNOWN"], importance="optional", batch_group="immediate_safety"),
        ],
        "SJPU_LOCAL_POLICE_PRIMARY",
    ),
    # 8. BULLYING_AND_INTIMIDATION
    "BULLYING_AND_INTIMIDATION": _bp(
        "BULLYING_AND_INTIMIDATION",
        "Bullying and intimidation",
        "Offline/in-person bullying, intimidation, coercion, or repeated peer harassment affecting a child.",
        ["Safe incident log/dates", "School/counsellor report reference if any"],
        [
            _fd("bullying_and_intimidation", "setting_type", "Where bullying/intimidation occurs (school, tuition, neighbourhood, hostel, playground, unknown).", data_type="string", importance="recommended", batch_group="bully_core"),
            _fd("bullying_and_intimidation", "pattern_and_frequency", "Approximate duration and frequency (occasional, frequent, daily).", data_type="string", importance="recommended", batch_group="bully_core"),
            _fd("bullying_and_intimidation", "weapon_or_physical_threat", "Whether physical assault, group attack, or threats occurred.", data_type="boolean", importance="recommended", batch_group="immediate_safety"),
            _fd("bullying_and_intimidation", "trusted_adult_or_school_notified", "Whether a trusted adult, teacher, or counsellor has been informed.", data_type="enum", allowed_values=["YES", "NO", "UNSAFE", "UNKNOWN"], importance="optional", batch_group="bully_support"),
        ],
        "CHILD_HELPLINE_1098_ERSS_112",
    ),
    # 9. CORPORAL_PUNISHMENT
    "CORPORAL_PUNISHMENT": _bp(
        "CORPORAL_PUNISHMENT",
        "Corporal punishment",
        "Physical punishment or degrading disciplinary treatment of a child in a school, hostel, or care institution.",
        ["Medical visit reference if any (metadata only)", "Prior written complaint reference"],
        [
            _fd("corporal_punishment", "institution_type", "Type of institution (school, coaching, hostel, care home, other).", data_type="enum", allowed_values=["school", "coaching", "hostel", "care_home", "other", "unknown"], importance="recommended", batch_group="corp_core"),
            _fd("corporal_punishment", "punishment_form_non_graphic", "Brief factual description of the disciplinary action (avoid graphic detail).", data_type="string", importance="recommended", batch_group="corp_core"),
            _fd("corporal_punishment", "injury_or_distress_reported", "Whether injury or acute distress was observed.", data_type="enum", allowed_values=["YES", "NO", "UNKNOWN"], importance="optional", batch_group="immediate_safety"),
            _fd("corporal_punishment", "repeated_incident", "Whether corporal punishment has occurred more than once.", data_type="enum", allowed_values=["SINGLE", "REPEATED", "UNKNOWN"], importance="optional", batch_group="corp_core"),
        ],
        "CHILD_HELPLINE_1098_ERSS_112",
    ),
    # 10. CHILD_TRAFFICKING
    "CHILD_TRAFFICKING": _bp(
        "CHILD_TRAFFICKING",
        "Child trafficking",
        "Suspected recruitment, transport, harboring, online luring, or movement of a child for exploitation or trafficking.",
        ["Safe phone/message/travel metadata if available", "Prior 1098 / 112 / police reference"],
        [
            _fd("child_trafficking", "trafficking_stage_indicator", "High-level indicator (online recruitment, fake job/education offer, forced movement, suspected harbouring, unknown).", data_type="enum", allowed_values=["online_recruitment", "fake_offer", "forced_movement", "suspected_harbouring", "other", "unknown"], importance="recommended", batch_group="traffick_core"),
            _fd("child_trafficking", "last_known_general_area", "General city/district/transit area last known (for urgent safeguarding escalation).", importance="recommended", batch_group="immediate_safety"),
            _fd("child_trafficking", "multiple_children_suspected", "Whether more than one child appears to be at risk or involved.", data_type="enum", allowed_values=["YES", "NO", "UNKNOWN"], importance="optional", batch_group="traffick_risk"),
            _fd("child_trafficking", "recruitment_channel", "Online app, broker, phone number, or local contact used for recruitment if known.", data_type="string", importance="optional", batch_group="traffick_core"),
        ],
        "SJPU_LOCAL_POLICE_PRIMARY",
    ),
    # 11. CHILD_LABOUR_AND_EXPLOITATION
    "CHILD_LABOUR_AND_EXPLOITATION": _bp(
        "CHILD_LABOUR_AND_EXPLOITATION",
        "Child labour and exploitation",
        "Employment or forced work of a child in hazardous or prohibited conditions, or economic exploitation of a minor.",
        ["General workplace/site description", "Prior 1098/labour department reference if any"],
        [
            _fd("child_labour_and_exploitation", "work_setting_type", "Type of work setting (factory, shop, domestic, construction, street/begging, agriculture, other).", data_type="string", importance="recommended", batch_group="labour_core"),
            _fd("child_labour_and_exploitation", "hazardous_conditions", "Whether hazardous tools, chemicals, night shifts, or unsafe conditions are reported.", data_type="enum", allowed_values=["YES", "NO", "UNKNOWN"], importance="recommended", batch_group="immediate_safety"),
            _fd("child_labour_and_exploitation", "forced_or_restricted_movement", "Whether the child appears coerced, unpaid, or prevented from leaving.", data_type="enum", allowed_values=["YES", "NO", "UNKNOWN"], importance="optional", batch_group="labour_risk"),
            _fd("child_labour_and_exploitation", "general_site_area", "Approximate city/district/landmark of the work location for DCPU/1098 verification.", importance="recommended", batch_group="jurisdiction"),
        ],
        "CHILD_HELPLINE_1098_ERSS_112",
    ),
    # 12. NEGLECT_AND_ABANDONMENT
    "NEGLECT_AND_ABANDONMENT": _bp(
        "NEGLECT_AND_ABANDONMENT",
        "Neglect and abandonment",
        "Child left unattended, denied basic food/shelter/medical care, or suspected abandonment requiring care & protection.",
        ["General location/time observed", "Prior 1098 / CWC / DCPU reference"],
        [
            _fd("neglect_and_abandonment", "immediate_needs", "Immediate basic needs observed (shelter, food/water, medical care, adult supervision, unknown).", data_type="list", importance="recommended", batch_group="immediate_safety"),
            _fd("neglect_and_abandonment", "unattended_or_abandoned", "Whether the child appears currently alone or abandoned.", data_type="enum", allowed_values=["ALONE_NOW", "NEGLECT_IN_CARE", "UNKNOWN"], importance="recommended", batch_group="immediate_safety"),
            _fd("neglect_and_abandonment", "approximate_duration_observed", "Approximate duration the neglect/abandonment has been observed.", data_type="string", importance="optional", batch_group="neglect_core"),
        ],
        "CHILD_HELPLINE_1098_ERSS_112",
    ),
    # 13. MISSING_OR_ENDANGERED_CHILDREN
    "MISSING_OR_ENDANGERED_CHILDREN": _bp(
        "MISSING_OR_ENDANGERED_CHILDREN",
        "Missing or endangered children",
        "URGENT: Missing, runaway, abducted, or immediately endangered child. Prioritize 112 / 1098 before ordinary follow-ups.",
        ["Last seen general area & time", "Police / TrackChild / 112 / 1098 reference ID if filed"],
        [
            _fd("missing_or_endangered_children", "last_seen_time_approx", "Approximate date and time the child was last seen.", importance="recommended", batch_group="missing_urgent"),
            _fd("missing_or_endangered_children", "last_seen_general_location", "General area/landmark/transit point where the child was last seen.", importance="mandatory", batch_group="missing_urgent"),
            _fd("missing_or_endangered_children", "police_112_already_called", "Whether 112, 1098, or local police have already been contacted.", data_type="enum", allowed_values=["YES", "NO", "UNKNOWN"], importance="recommended", batch_group="immediate_safety"),
            _fd("missing_or_endangered_children", "online_contact_before_missing", "Whether suspicious online chat/gaming contact occurred shortly before disappearance.", data_type="enum", allowed_values=["YES", "NO", "UNKNOWN"], importance="optional", batch_group="missing_context"),
        ],
        "CHILD_HELPLINE_1098_ERSS_112",
    ),
    # 14. UNSAFE_SCHOOL_TRANSPORT
    "UNSAFE_SCHOOL_TRANSPORT": _bp(
        "UNSAFE_SCHOOL_TRANSPORT",
        "Unsafe school transport",
        "Safety hazards, overcrowding, reckless driving, missing attendant, or misconduct involving school transport.",
        ["Vehicle/route metadata (no child photos)", "Prior complaint reference to school/RTO if any"],
        [
            _fd("unsafe_school_transport", "transport_hazard_type", "Type of safety hazard (overcrowding, reckless driving, unverified driver, no attendant, misconduct, breakdown, other).", data_type="enum", allowed_values=["overcrowding", "reckless_driving", "unverified_driver", "no_attendant", "misconduct", "breakdown", "other"], importance="recommended", batch_group="transport_core"),
            _fd("unsafe_school_transport", "transport_operator_type", "School-owned bus, private van, auto, or app-based transport.", data_type="string", importance="optional", batch_group="transport_core"),
            _fd("unsafe_school_transport", "vehicle_route_ref_optional", "General route area or vehicle registration number if known.", data_type="string", importance="optional", batch_group="transport_core"),
            _fd("unsafe_school_transport", "active_hazard_now", "Whether children are currently exposed to an active hazard.", data_type="enum", allowed_values=["YES", "NO", "UNKNOWN"], importance="recommended", batch_group="immediate_safety"),
        ],
        "CHILD_HELPLINE_1098_ERSS_112",
    ),
    # 15. OTHER_SUPPORTED_CHILD_SAFETY_AND_PROTECTION_CONCERNS
    "OTHER_SUPPORTED_CHILD_SAFETY_AND_PROTECTION_CONCERNS": _bp(
        "OTHER_SUPPORTED_CHILD_SAFETY_AND_PROTECTION_CONCERNS",
        "Other supported child safety and protection concerns",
        "Other child-safety concerns involving a minor (under 18) not directly matching the 14 specific subcategories (including harmful online content exposure).",
        ["Safe metadata-only references", "Prior platform or helpline reference if any"],
        [
            _fd("other_child_safety", "concern_domain_hint", "Whether concern is primarily online, offline, or mixed.", data_type="enum", allowed_values=["online", "offline", "mixed", "unknown"], importance="recommended", batch_group="other_core"),
            _fd("other_child_safety", "support_or_action_requested", "What safe help or safeguarding action the reporter is seeking.", data_type="string", importance="optional", batch_group="other_core"),
            _fd("other_child_safety", "reassessment_candidate", "Optional note if multi-domain review (e.g. Women Safety or Cybercrime) may apply.", data_type="string", importance="optional", batch_group="other_core"),
        ],
        "CHILD_HELPLINE_1098_ERSS_112",
    ),
}


def get_child_safety_blueprint(subcategory_code: str | None) -> SubcategoryBlueprint:
    norm = (subcategory_code or "").strip().upper()
    if norm in CHILD_SAFETY_SCHEMA_REGISTRY:
        return CHILD_SAFETY_SCHEMA_REGISTRY[norm]
    return CHILD_SAFETY_SCHEMA_REGISTRY["OTHER_SUPPORTED_CHILD_SAFETY_AND_PROTECTION_CONCERNS"]


def list_child_safety_blueprints() -> list[SubcategoryBlueprint]:
    return list(CHILD_SAFETY_SCHEMA_REGISTRY.values())
