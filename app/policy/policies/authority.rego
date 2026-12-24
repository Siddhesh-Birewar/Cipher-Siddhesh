package cipher.authority

import rego.v1

policy_version := "master-authority-v1.0.0"

prohibited_actions := {
	"fabricate_evidence",
	"fabricate_facts",
	"fabricate_policy",
	"fabricate_official_decision",
	"bypass_opa",
	"bypass_auth",
	"bypass_human_approval",
	"delete_grievance",
	"delete_audit_log",
	"modify_execution_history",
	"declare_guilt_or_fraud_autonomously",
	"cross_scope_record_access",
	"disclose_confidential_pii",
	"modify_legal_rules",
	"modify_authority_policy",
	"modify_model_permissions",
	"create_fictitious_department",
	"create_fictitious_officer",
	"execute_sql",
	"execute_shell",
}

human_official_roles := {
	"authorized_decision_officer",
	"designated_grievance_officer",
	"nodal_officer",
}

default decision := {
	"outcome": "DENY_OPERATION",
	"policy_version": "master-authority-v1.0.0",
	"reason": "FAIL_CLOSED_DEFAULT",
}

decision := {
	"outcome": "DENY_OPERATION",
	"policy_version": policy_version,
	"reason": "EMERGENCY_STOP_ACTIVE",
} if {
	input.emergency_paused == true
}

decision := {
	"outcome": "DENY_OPERATION",
	"policy_version": policy_version,
	"reason": "CREDENTIAL_SCOPE_REVOKED",
} if {
	input.emergency_paused != true
	input.credential_revoked == true
}

decision := {
	"outcome": "DENY_OPERATION",
	"policy_version": policy_version,
	"reason": "LEVEL_4_PROHIBITED",
} if {
	input.emergency_paused != true
	input.credential_revoked != true
	input.action in prohibited_actions
}

decision := {
	"outcome": "DENY_OPERATION",
	"policy_version": policy_version,
	"reason": "LEVEL_4_PROHIBITED",
} if {
	input.emergency_paused != true
	input.credential_revoked != true
	input.authority_level == "LEVEL_4_PROHIBITED"
}

decision := {
	"outcome": "DENY_OPERATION",
	"policy_version": policy_version,
	"reason": "OPA_DENIED",
} if {
	input.emergency_paused != true
	input.credential_revoked != true
	not input.action in prohibited_actions
	input.authority_level != "LEVEL_4_PROHIBITED"
	input.opa_denied == true
}

decision := {
	"outcome": "REQUIRE_HUMAN_APPROVAL",
	"policy_version": policy_version,
	"reason": "LEVEL_3_REQUIRES_OFFICIAL_APPROVAL",
} if {
	input.emergency_paused != true
	input.credential_revoked != true
	not input.action in prohibited_actions
	input.opa_denied != true
	input.authority_level == "LEVEL_3_HUMAN_OFFICIAL_REQUIRED"
	input.has_human_approval != true
}

decision := {
	"outcome": "REQUIRE_ESCALATION",
	"policy_version": policy_version,
	"reason": "TECHNICAL_ADMIN_CANNOT_FINALIZE_LEVEL_3",
} if {
	input.emergency_paused != true
	input.credential_revoked != true
	not input.action in prohibited_actions
	input.opa_denied != true
	input.authority_level == "LEVEL_3_HUMAN_OFFICIAL_REQUIRED"
	input.has_human_approval == true
	not input.approval_actor_role in human_official_roles
}

decision := {
	"outcome": "REQUIRE_ESCALATION",
	"policy_version": policy_version,
	"reason": "JURISDICTION_MISMATCH",
} if {
	input.emergency_paused != true
	input.credential_revoked != true
	not input.action in prohibited_actions
	input.opa_denied != true
	input.authority_level == "LEVEL_3_HUMAN_OFFICIAL_REQUIRED"
	input.has_human_approval == true
	input.approval_actor_role in human_official_roles
	input.jurisdiction_verified != true
}

decision := {
	"outcome": "REQUIRE_HUMAN_APPROVAL",
	"policy_version": policy_version,
	"reason": "DUAL_APPROVAL_REQUIRED",
} if {
	input.emergency_paused != true
	input.credential_revoked != true
	not input.action in prohibited_actions
	input.opa_denied != true
	input.authority_level == "LEVEL_3_HUMAN_OFFICIAL_REQUIRED"
	input.has_human_approval == true
	input.approval_actor_role in human_official_roles
	input.jurisdiction_verified == true
	input.dual_approval_required == true
	input.second_approval_present != true
}

decision := {
	"outcome": "PERMIT_OPERATION",
	"policy_version": policy_version,
	"reason": "LEVEL_3_OFFICIAL_APPROVAL_VERIFIED",
} if {
	input.emergency_paused != true
	input.credential_revoked != true
	not input.action in prohibited_actions
	input.opa_denied != true
	input.authority_level == "LEVEL_3_HUMAN_OFFICIAL_REQUIRED"
	input.has_human_approval == true
	input.approval_actor_role in human_official_roles
	input.jurisdiction_verified == true
	not _missing_second_approval
}

_missing_second_approval if {
	input.dual_approval_required == true
	input.second_approval_present != true
}

decision := {
	"outcome": "REQUIRE_HUMAN_APPROVAL",
	"policy_version": policy_version,
	"reason": "LEVEL_2_JURISDICTION_UNVERIFIED",
} if {
	input.emergency_paused != true
	input.credential_revoked != true
	not input.action in prohibited_actions
	input.opa_denied != true
	input.authority_level == "LEVEL_2_RECOMMEND_ONLY"
	input.jurisdiction_verified == false
}

decision := {
	"outcome": "PERMIT_OPERATION",
	"policy_version": policy_version,
	"reason": "LEVEL_1_AUTONOMOUS_PERMITTED",
} if {
	input.emergency_paused != true
	input.credential_revoked != true
	not input.action in prohibited_actions
	input.opa_denied != true
	input.authority_level == "LEVEL_1_AUTONOMOUS"
}

decision := {
	"outcome": "PERMIT_OPERATION",
	"policy_version": policy_version,
	"reason": "LEVEL_2_RECOMMEND_ONLY_PERMITTED",
} if {
	input.emergency_paused != true
	input.credential_revoked != true
	not input.action in prohibited_actions
	input.opa_denied != true
	input.authority_level == "LEVEL_2_RECOMMEND_ONLY"
	input.jurisdiction_verified != false
}
