package cipher.approvals

import rego.v1

approval_missing if {
	input.checks.approval_required == true
	not input.checks.approval_valid == true
}
