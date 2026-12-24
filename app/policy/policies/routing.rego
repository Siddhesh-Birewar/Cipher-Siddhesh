package cipher.routing

import rego.v1

deny contains "ROUTING_SCOPE_INVALID" if {
	input.action in {"ASSIGN_DEPARTMENT", "CREATE_WORK_ORDER"}
	not input.checks.action_scope_valid == true
}
