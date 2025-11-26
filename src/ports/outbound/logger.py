"""Logger port - interface for structured logging."""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any


class LogLevel(Enum):
    """Log levels matching standard Python logging."""

    DEBUG = "debug"      # Detailed info for debugging (dev only)
    INFO = "info"        # General operational info
    WARNING = "warning"  # Something unexpected but handled
    ERROR = "error"      # Something failed
    CRITICAL = "critical"  # System is in trouble


class LoggerPort(ABC):
    """Abstract interface for structured logging.

    Implementations might use: structlog, loguru, Python logging, CloudWatch, etc.

    All methods accept **context for structured logging - this lets you attach
    metadata that gets included in log output (great for searching in prod).
    """

    @abstractmethod
    def debug(self, message: str, **context: Any) -> None:
        """Log debug info - verbose details for development."""
        ...

    @abstractmethod
    def info(self, message: str, **context: Any) -> None:
        """Log general info - operational events."""
        ...

    @abstractmethod
    def warning(self, message: str, **context: Any) -> None:
        """Log warning - something unexpected but handled."""
        ...

    @abstractmethod
    def error(self, message: str, **context: Any) -> None:
        """Log error - something failed."""
        ...

    @abstractmethod
    def critical(self, message: str, **context: Any) -> None:
        """Log critical - system is in serious trouble."""
        ...

    @abstractmethod
    def bind(self, **context: Any) -> "LoggerPort":
        """Return a new logger with additional context bound.

        Example:
            request_logger = logger.bind(request_id="abc-123", user_id="user-456")
            request_logger.info("Processing started")  # Includes request_id and user_id
        """
        ...
