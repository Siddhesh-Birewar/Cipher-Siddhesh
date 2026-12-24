package cipher.runtime

import rego.v1

import data.cipher.approvals
import data.cipher.capabilities
import data.cipher.notifications
import data.cipher.privacy
import data.cipher.routing
import data.cipher.transitions

default permitted := false

permitted if {
	input.policy_revision == data.cipher_config.revision
	input.action in data.cipher_config.runtime_actions
	input.action in input.principal.capabilities
	input.principal.tenant_id == input.resource.tenant_id
	input.checks.resource_authorized == true
	input.checks.transition_valid == true
	input.checks.action_scope_valid == true
}

deny contains "AI_REJECTION_OR_LIABILITY" if {
	input.action in {
		"AI_REJECT",
		"AI_DETERMINE_LIABILITY",
	}
}

deny contains "AI_HUMAN_CLOSURE_IMPERSONATION" if {
	input.principal.kind != "HUMAN"
	input.action == "HUMAN_CLOSE"
}

deny contains "AUTO_CLOSE_REQUIRES_NON_SENSITIVE" if {
	input.action == "AUTO_CLOSE"
	not input.case.sensitive == false
}

deny contains "AUTO_CLOSE_NOT_ELIGIBLE" if {
	input.action == "AUTO_CLOSE"
	not input.case.auto_resolution_eligible == true
}

deny contains "AUTO_CLOSE_UNCERTAIN_CATEGORY" if {
	input.action == "AUTO_CLOSE"
	not input.case.classification_confident == true
}

deny contains "AUTO_CLOSE_UNMET_RESOLUTION" if {
	input.action == "AUTO_CLOSE"
	not input.case.resolution_conditions_met == true
}

deny contains "AUTO_CLOSE_DISPUTE_OR_UNKNOWN" if {
	input.action == "AUTO_CLOSE"
	not input.case.dispute_open == false
}

deny contains "AUTO_CLOSE_NO_CONFIRMATION" if {
	input.action == "AUTO_CLOSE"
	not input.case.citizen_confirmed == true
}

deny contains "PROFILE_RESTRICTION" if {
	input.action in input.profile.blocked_actions
}

deny contains r if {
	some r in privacy.deny
}

deny contains r if {
	some r in transitions.deny
}

deny contains r if {
	some r in capabilities.deny
}

deny contains r if {
	some r in routing.deny
}

deny contains r if {
	some r in notifications.deny
}

needs_context if {
	not input.checks.required_facts_present == true
}

needs_context if {
	not input.checks.policy_coverage_ok == true
}

needs_context if {
	not input.checks.profile_current == true
}

approval_missing if {
	approvals.approval_missing
}

obligations contains ob if {
	some ob in privacy.obligations
}

obligations contains ob if {
	some ob in notifications.obligations
}

obligations contains "AUDIT_DECISION_AND_EFFECT" if {
	permitted
}

status := "DENY" if {
	count(deny) > 0
} else := "DENY" if {
	not permitted
} else := "NEEDS_CONTEXT" if {
	needs_context
} else := "REQUIRE_APPROVAL" if {
	approval_missing
} else := "ALLOW" if {
	input.checks.approval_required == false
} else := "ALLOW" if {
	input.checks.approval_required == true
	input.checks.approval_valid == true
} else := "NEEDS_CONTEXT"

reasons contains r if {
	some r in deny
}

reasons contains "NO_EXPLICIT_GRANT" if {
	not permitted
}

reasons contains "MISSING_CONTEXT" if {
	needs_context
}

reasons contains "APPROVAL_REQUIRED" if {
	approval_missing
}

decision := {
	"status": status,
	"reasons": sort(reasons),
	"obligations": sort(obligations),
	"policy_revision": data.cipher_config.revision,
}
