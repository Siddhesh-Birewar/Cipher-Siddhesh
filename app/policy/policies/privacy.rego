package cipher.privacy

import rego.v1

deny contains "IDENTITY_SCOPE_REQUIRED" if {
	input.action == "READ_IDENTITY"
	not input.checks.identity_authorized == true
}

deny contains "AI_CANNOT_READ_IDENTITY" if {
	input.action == "READ_IDENTITY"
	input.principal.kind != "HUMAN"
}

obligations contains "REDACT_PROTECTED_IDENTITY" if {
	input.case.identity_hiding != false
	input.action in {
		"READ_CASE",
		"SEARCH_HISTORY",
		"SEND_UPDATE",
	}
}
