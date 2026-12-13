"""Domain-specific exceptions for the Linux Hardware AI Assistant."""


class HardwareAssistantError(Exception):
    """Base exception for all application errors."""


class SecurityViolationError(HardwareAssistantError):
    """Raised when an operation violates the command or path allow-list."""


class UnauthorizedToolError(SecurityViolationError):
    """Raised when an unknown or unregistered tool is requested."""


class CommandInjectionError(SecurityViolationError):
    """Raised when suspicious characters or disallowed arguments are detected."""


class CommandTimeoutError(HardwareAssistantError):
    """Raised when a system inspection command exceeds its timeout."""


class LLMServiceError(HardwareAssistantError):
    """Raised when the LLM provider fails or is unreachable."""
