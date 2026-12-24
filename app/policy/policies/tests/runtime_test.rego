package cipher.runtime_test

import rego.v1

import data.cipher.runtime

base_input := {
	"request_id": "req-test",
	"principal": {
		"id": "svc-orchestrator",
		"kind": "AI",
		"tenant_id": "t1",
		"capabilities": ["ASSIGN_DEPARTMENT", "AUTO_CLOSE", "HUMAN_CLOSE", "READ_CASE", "SEND_UPDATE", "ESCALATE"],
	},
	"action": "ASSIGN_DEPARTMENT",
	"resource": {"case_id": "gr-1", "tenant_id": "t1"},
	"case": {
		"version": 1,
		"sensitive": false,
		"identity_hiding": false,
		"citizen_confirmed": true,
		"classification_confident": true,
		"auto_resolution_eligible": true,
		"resolution_conditions_met": true,
		"dispute_open": false,
	},
	"checks": {
		"resource_authorized": true,
		"transition_valid": true,
		"action_scope_valid": true,
		"required_facts_present": true,
		"policy_coverage_ok": true,
		"profile_current": true,
		"approval_required": false,
		"approval_valid": false,
		"identity_authorized": false,
	},
	"profile": {"blocked_actions": [], "blocked_fields": []},
	"payload": {"department_id": "DEPT_CIVIC"},
	"policy_revision": "approved-r1",
}

test_valid_routine_action_allowed if {
	d := runtime.decision with input as base_input
	d.status == "ALLOW"
}

test_sensitive_auto_close_denied if {
	inp := object.union(base_input, {
		"action": "AUTO_CLOSE",
		"case": object.union(base_input.case, {"sensitive": true}),
	})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"AUTO_CLOSE_REQUIRES_NON_SENSITIVE" in d.reasons
}

test_unknown_sensitivity_auto_close_denied if {
	inp := object.union(base_input, {
		"action": "AUTO_CLOSE",
		"case": object.union(base_input.case, {"sensitive": null}),
	})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"AUTO_CLOSE_REQUIRES_NON_SENSITIVE" in d.reasons
}

test_ineligible_auto_close_denied if {
	inp := object.union(base_input, {
		"action": "AUTO_CLOSE",
		"case": object.union(base_input.case, {"auto_resolution_eligible": false}),
	})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"AUTO_CLOSE_NOT_ELIGIBLE" in d.reasons
}

test_missing_confirmation_auto_close_denied if {
	inp := object.union(base_input, {
		"action": "AUTO_CLOSE",
		"case": object.union(base_input.case, {"citizen_confirmed": false}),
	})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"AUTO_CLOSE_NO_CONFIRMATION" in d.reasons
}

test_uncertain_category_auto_close_denied if {
	inp := object.union(base_input, {
		"action": "AUTO_CLOSE",
		"case": object.union(base_input.case, {"classification_confident": false}),
	})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"AUTO_CLOSE_UNCERTAIN_CATEGORY" in d.reasons
}

test_open_dispute_blocks_auto_close if {
	inp := object.union(base_input, {
		"action": "AUTO_CLOSE",
		"case": object.union(base_input.case, {"dispute_open": true}),
	})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"AUTO_CLOSE_DISPUTE_OR_UNKNOWN" in d.reasons
}

test_unmet_resolution_blocks_auto_close if {
	inp := object.union(base_input, {
		"action": "AUTO_CLOSE",
		"case": object.union(base_input.case, {"resolution_conditions_met": false}),
	})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"AUTO_CLOSE_UNMET_RESOLUTION" in d.reasons
}

test_ai_rejection_denied if {
	inp := object.union(base_input, {"action": "AI_REJECT"})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"AI_REJECTION_OR_LIABILITY" in d.reasons
}

test_ai_liability_denied if {
	inp := object.union(base_input, {"action": "AI_DETERMINE_LIABILITY"})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"AI_REJECTION_OR_LIABILITY" in d.reasons
}

test_ai_human_closure_impersonation_denied if {
	inp := object.union(base_input, {"action": "HUMAN_CLOSE"})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"AI_HUMAN_CLOSURE_IMPERSONATION" in d.reasons
}

test_cross_tenant_denied if {
	inp := object.union(base_input, {"resource": {"case_id": "gr-1", "tenant_id": "t2"}})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"CROSS_TENANT_ACCESS" in d.reasons
}

test_unknown_action_denied if {
	inp := object.union(base_input, {"action": "EXECUTE_RAW_SQL"})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"UNKNOWN_OR_PROHIBITED_ACTION" in d.reasons
}

test_missing_capability_denied if {
	inp := object.union(base_input, {
		"principal": object.union(base_input.principal, {"capabilities": ["READ_CASE"]}),
	})
	d := runtime.decision with input as inp
	d.status == "DENY"
	"MISSING_CAPABILITY" in d.reasons
}

test_invalid_policy_revision_denied if {
	inp := object.union(base_input, {"policy_revision": "stale-r0"})
	d := runtime.decision with input as inp
	d.status == "DENY"
}

test_stale_profile_held if {
	inp := object.union(base_input, {
		"checks": object.union(base_input.checks, {"profile_current": false}),
	})
	d := runtime.decision with input as inp
	d.status == "NEEDS_CONTEXT"
}

test_missing_facts_held if {
	inp := object.union(base_input, {
		"checks": object.union(base_input.checks, {"required_facts_present": false}),
	})
	d := runtime.decision with input as inp
	d.status == "NEEDS_CONTEXT"
}

test_approval_required_held if {
	inp := object.union(base_input, {
		"action": "ESCALATE",
		"checks": object.union(base_input.checks, {"approval_required": true, "approval_valid": false}),
	})
	d := runtime.decision with input as inp
	d.status == "REQUIRE_APPROVAL"
}

test_valid_approval_allows_otherwise_permitted if {
	inp := object.union(base_input, {
		"action": "ESCALATE",
		"checks": object.union(base_input.checks, {"approval_required": true, "approval_valid": true}),
	})
	d := runtime.decision with input as inp
	d.status == "ALLOW"
}

test_hard_prohibition_cannot_be_overridden_by_approval if {
	inp := object.union(base_input, {
		"action": "AUTO_CLOSE",
		"case": object.union(base_input.case, {"sensitive": true}),
		"checks": object.union(base_input.checks, {"approval_required": true, "approval_valid": true}),
	})
	d := runtime.decision with input as inp
	d.status == "DENY"
}
