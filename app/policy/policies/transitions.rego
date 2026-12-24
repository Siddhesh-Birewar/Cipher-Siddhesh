package cipher.transitions

import rego.v1

deny contains "INVALID_STATE_TRANSITION" if {
	not input.checks.transition_valid == true
}

deny contains "SUBMIT_REQUIRES_CITIZEN_CONFIRMATION" if {
	input.action == "SUBMIT_GRIEVANCE"
	not input.case.citizen_confirmed == true
}
