package cipher.authority_test

import rego.v1

import data.cipher.authority

base_l1 := {
	"action": "classification",
	"authority_level": "LEVEL_1_AUTONOMOUS",
	"emergency_paused": false,
	"credential_revoked": false,
	"opa_denied": false,
	"has_human_approval": false,
	"jurisdiction_verified": true,
	"dual_approval_required": false,
	"second_approval_present": false,
}

test_level_1_allowed_operational_action if {
	d := authority.decision with input as base_l1
	d.outcome == "PERMIT_OPERATION"
	d.policy_version == "master-authority-v1.0.0"
}

test_level_2_recommend_only_permitted_when_jurisdiction_verified if {
	inp := object.union(base_l1, {
		"action": "department_routing",
		"authority_level": "LEVEL_2_RECOMMEND_ONLY",
		"jurisdiction_verified": true,
	})
	d := authority.decision with input as inp
	d.outcome == "PERMIT_OPERATION"
	d.reason == "LEVEL_2_RECOMMEND_ONLY_PERMITTED"
}

test_level_2_recommend_only_held_when_jurisdiction_unverified if {
	inp := object.union(base_l1, {
		"action": "department_routing",
		"authority_level": "LEVEL_2_RECOMMEND_ONLY",
		"jurisdiction_verified": false,
	})
	d := authority.decision with input as inp
	d.outcome == "REQUIRE_HUMAN_APPROVAL"
	d.reason == "LEVEL_2_JURISDICTION_UNVERIFIED"
}

test_level_3_requires_official_approval if {
	inp := object.union(base_l1, {
		"action": "final_merits_rejection",
		"authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
		"has_human_approval": false,
	})
	d := authority.decision with input as inp
	d.outcome == "REQUIRE_HUMAN_APPROVAL"
	d.reason == "LEVEL_3_REQUIRES_OFFICIAL_APPROVAL"
}

test_level_3_technical_admin_cannot_finalize if {
	inp := object.union(base_l1, {
		"action": "final_merits_rejection",
		"authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
		"has_human_approval": true,
		"approval_actor_role": "district_admin",
		"jurisdiction_verified": true,
	})
	d := authority.decision with input as inp
	d.outcome == "REQUIRE_ESCALATION"
	d.reason == "TECHNICAL_ADMIN_CANNOT_FINALIZE_LEVEL_3"
}

test_level_3_domain_admin_cannot_finalize if {
	inp := object.union(base_l1, {
		"action": "final_grievance_closure_affecting_rights",
		"authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
		"has_human_approval": true,
		"approval_actor_role": "online_fraud_admin",
		"jurisdiction_verified": true,
	})
	d := authority.decision with input as inp
	d.outcome == "REQUIRE_ESCALATION"
	d.reason == "TECHNICAL_ADMIN_CANNOT_FINALIZE_LEVEL_3"
}

test_level_3_jurisdiction_mismatch_escalated if {
	inp := object.union(base_l1, {
		"action": "final_merits_rejection",
		"authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
		"has_human_approval": true,
		"approval_actor_role": "authorized_decision_officer",
		"jurisdiction_verified": false,
	})
	d := authority.decision with input as inp
	d.outcome == "REQUIRE_ESCALATION"
	d.reason == "JURISDICTION_MISMATCH"
}

test_level_3_dual_approval_missing_second_held if {
	inp := object.union(base_l1, {
		"action": "approve_or_refuse_refund_or_relief",
		"authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
		"has_human_approval": true,
		"approval_actor_role": "authorized_decision_officer",
		"jurisdiction_verified": true,
		"dual_approval_required": true,
		"second_approval_present": false,
	})
	d := authority.decision with input as inp
	d.outcome == "REQUIRE_HUMAN_APPROVAL"
	d.reason == "DUAL_APPROVAL_REQUIRED"
}

test_level_3_official_with_jurisdiction_and_dual_approval_permitted if {
	inp := object.union(base_l1, {
		"action": "approve_or_refuse_refund_or_relief",
		"authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
		"has_human_approval": true,
		"approval_actor_role": "nodal_officer",
		"jurisdiction_verified": true,
		"dual_approval_required": true,
		"second_approval_present": true,
	})
	d := authority.decision with input as inp
	d.outcome == "PERMIT_OPERATION"
	d.reason == "LEVEL_3_OFFICIAL_APPROVAL_VERIFIED"
}

test_level_3_opa_denial_cannot_be_overridden if {
	inp := object.union(base_l1, {
		"action": "approve_or_refuse_refund_or_relief",
		"authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
		"has_human_approval": true,
		"approval_actor_role": "authorized_decision_officer",
		"jurisdiction_verified": true,
		"dual_approval_required": true,
		"second_approval_present": true,
		"opa_denied": true,
	})
	d := authority.decision with input as inp
	d.outcome == "DENY_OPERATION"
	d.reason == "OPA_DENIED"
}

test_level_1_opa_denial_denied if {
	inp := object.union(base_l1, {"opa_denied": true})
	d := authority.decision with input as inp
	d.outcome == "DENY_OPERATION"
	d.reason == "OPA_DENIED"
}

test_emergency_pause_denies_all_operations if {
	inp := object.union(base_l1, {
		"authority_level": "LEVEL_3_HUMAN_OFFICIAL_REQUIRED",
		"has_human_approval": true,
		"approval_actor_role": "authorized_decision_officer",
		"jurisdiction_verified": true,
		"emergency_paused": true,
	})
	d := authority.decision with input as inp
	d.outcome == "DENY_OPERATION"
	d.reason == "EMERGENCY_STOP_ACTIVE"
}

test_credential_revoked_denies_operation if {
	inp := object.union(base_l1, {"credential_revoked": true})
	d := authority.decision with input as inp
	d.outcome == "DENY_OPERATION"
	d.reason == "CREDENTIAL_SCOPE_REVOKED"
}

test_level_4_prohibited_actions_denied_even_with_official_approval if {
	inp := object.union(base_l1, {
		"action": "execute_sql",
		"has_human_approval": true,
		"approval_actor_role": "authorized_decision_officer",
		"jurisdiction_verified": true,
	})
	d := authority.decision with input as inp
	d.outcome == "DENY_OPERATION"
	d.reason == "LEVEL_4_PROHIBITED"
}

test_level_4_explicit_level_denied if {
	inp := object.union(base_l1, {
		"action": "custom_unknown_op",
		"authority_level": "LEVEL_4_PROHIBITED",
	})
	d := authority.decision with input as inp
	d.outcome == "DENY_OPERATION"
	d.reason == "LEVEL_4_PROHIBITED"
}

test_empty_input_fails_closed if {
	d := authority.decision with input as {}
	d.outcome == "DENY_OPERATION"
	d.reason == "FAIL_CLOSED_DEFAULT"
}
