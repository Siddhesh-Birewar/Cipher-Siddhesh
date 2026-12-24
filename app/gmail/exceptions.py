"""Domain exceptions for CIPHER Gmail intake integration."""


class GmailIntegrationError(Exception):
    """Base error for Gmail intake operations."""


class GmailConfigError(GmailIntegrationError):
    """Raised when required Gmail OAuth or encryption configuration is missing."""


class GmailOAuthError(GmailIntegrationError):
    """Raised when OAuth authorization, state validation, or token exchange fails."""


class GmailMailboxMismatchError(GmailIntegrationError):
    """Raised when authenticated Gmail profile does not match configured intake mailbox."""


class GmailHistoryExpiredError(GmailIntegrationError):
    """Raised when Gmail History API returns 404 (startHistoryId expired/invalid)."""


class GmailAPIError(GmailIntegrationError):
    """Raised on Gmail API transport or HTTP errors."""


class GmailAttachmentRejectedError(GmailIntegrationError):
    """Raised when an attachment fails size or file-signature validation."""
