"""Repository port - interface for persisting job data."""

from abc import ABC, abstractmethod
from uuid import UUID

from src.domain.models import JobStatus, TryOnResult


class RepositoryPort(ABC):
    """Abstract interface for job persistence.

    Implementations might use: DynamoDB, PostgreSQL, Redis, in-memory dict, etc.
    The domain doesn't care - it just calls these methods.
    """

    @abstractmethod
    async def save_result(self, result: TryOnResult) -> None:
        """Persist a try-on result."""
        ...

    @abstractmethod
    async def get_result(self, request_id: UUID) -> TryOnResult | None:
        """Retrieve a try-on result by request ID."""
        ...

    @abstractmethod
    async def update_status(self, request_id: UUID, status: JobStatus) -> None:
        """Update the status of a job."""
        ...
