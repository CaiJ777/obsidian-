class DouyinObsidianError(Exception):
    """Base error for expected workflow failures."""


class ConfigError(DouyinObsidianError):
    """Raised when configuration is missing or invalid."""


class ExternalServiceError(DouyinObsidianError):
    """Raised when an external service or adapter fails."""
