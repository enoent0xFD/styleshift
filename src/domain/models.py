"""Domain models - pure business entities with no framework dependencies."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4


class JobStatus(Enum):
    """Status of a try-on processing job."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class TryOnRequest:
    """A request to generate a virtual try-on image."""

    user_image_url: str
    garment_image_url: str
    garment_type: str  # e.g., "top", "bottom", "dress"
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class TryOnResult:
    """The result of a virtual try-on processing job."""

    request_id: UUID
    status: JobStatus
    result_image_url: str | None = None
    error_message: str | None = None
    processing_time_ms: int | None = None
    completed_at: datetime | None = None
