package cipher.capabilities

import rego.v1

deny contains "MISSING_CAPABILITY" if {
	not input.action in input.principal.capabilities
}

deny contains "CROSS_TENANT_ACCESS" if {
	input.principal.tenant_id != input.resource.tenant_id
}

deny contains "UNKNOWN_OR_PROHIBITED_ACTION" if {
	not input.action in data.cipher_config.runtime_actions
}
