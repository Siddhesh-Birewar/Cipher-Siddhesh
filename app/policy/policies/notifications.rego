package cipher.notifications

import rego.v1

deny contains "DISALLOWED_NOTIFICATION_CHANNEL" if {
	input.action == "SEND_UPDATE"
	not input.payload.channel in data.cipher_config.allowed_channels
}

obligations contains "RESTRICT_CHANNEL" if {
	input.action == "SEND_UPDATE"
}

obligations contains "RESTRICT_RECIPIENT" if {
	input.action == "SEND_UPDATE"
}
