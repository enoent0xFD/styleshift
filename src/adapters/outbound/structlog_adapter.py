"""Structlog adapter - implements LoggerPort using structlog."""

import logging
from typing import Any

import structlog

from src.ports.outbound.logger import LoggerPort


class StructlogAdapter(LoggerPort):
    """Logger implementation using structlog.

    This adapter wraps structlog to implement our LoggerPort interface.
    The domain code only knows about LoggerPort - it never imports structlog.
    """

    def __init__(self, logger: structlog.BoundLogger | None = None) -> None:
        self._logger = logger or structlog.get_logger()

    def debug(self, message: str, **context: Any) -> None:
        self._logger.debug(message, **context)

    def info(self, message: str, **context: Any) -> None:
        self._logger.info(message, **context)

    def warning(self, message: str, **context: Any) -> None:
        self._logger.warning(message, **context)

    def error(self, message: str, **context: Any) -> None:
        self._logger.error(message, **context)

    def critical(self, message: str, **context: Any) -> None:
        self._logger.critical(message, **context)

    def bind(self, **context: Any) -> "StructlogAdapter":
        """Return new adapter with additional context bound."""
        return StructlogAdapter(self._logger.bind(**context))


def configure_logging(*, environment: str = "development") -> None:
    """Configure structlog based on environment.

    Args:
        environment: "development" for pretty console output,
                    "production" for JSON output (CloudWatch/Datadog friendly)
    """
    if environment == "production":
        # JSON output for production - easy to parse in log aggregators
        processors = [
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.JSONRenderer(),
        ]
        log_level = "INFO"  # Less verbose in prod
    else:
        # Pretty console output for development
        processors = [
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="%H:%M:%S"),
            structlog.dev.ConsoleRenderer(colors=True),
        ]
        log_level = "DEBUG"  # Verbose in dev

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, log_level)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )
