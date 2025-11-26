# Hexagonal Architecture and SOLID Principles in Python

## A Practical Guide Using the StyleShift Virtual Try-On API

This article teaches hexagonal architecture (ports and adapters) and SOLID principles through a real-world Python application. By examining the StyleShift API—a virtual try-on service that uses AI to generate images of people wearing different garments—we'll see how these architectural patterns create maintainable, testable, and flexible code.

---

## Table of Contents

1. [Introduction](#introduction)
2. [Understanding Hexagonal Architecture](#understanding-hexagonal-architecture)
3. [The StyleShift Project Structure](#the-styleshift-project-structure)
4. [Ports: Defining Contracts](#ports-defining-contracts)
5. [Adapters: Implementing Contracts](#adapters-implementing-contracts)
6. [The Domain Layer](#the-domain-layer)
7. [Dependency Injection: Wiring It All Together](#dependency-injection-wiring-it-all-together)
8. [SOLID Principles in Practice](#solid-principles-in-practice)
9. [The Complete Picture: How It All Flows](#the-complete-picture-how-it-all-flows)
10. [Testing Benefits](#testing-benefits)
11. [Conclusion](#conclusion)

---

## Introduction

Building software that's easy to maintain, test, and extend is hard. Over decades of software engineering, patterns have emerged that help us achieve these goals. Two of the most influential are:

- **Hexagonal Architecture** (also called Ports and Adapters): A structural pattern that isolates your core business logic from external concerns like databases, APIs, and frameworks.
- **SOLID Principles**: Five design principles that guide us toward writing clean, maintainable object-oriented code.

This article demonstrates both concepts using a real Python application: an API that lets users virtually try on clothes using AI image generation.

---

## Understanding Hexagonal Architecture

### The Core Problem

Imagine building an application that:
- Stores data in DynamoDB
- Uses S3 for file storage
- Calls Google's Gemini AI for image generation
- Exposes a FastAPI HTTP interface

A naive implementation might scatter AWS SDK calls, HTTP clients, and framework code throughout your business logic. This creates several problems:

1. **Testing is painful**: You can't test business logic without spinning up real services or complex mocks.
2. **Vendor lock-in**: Switching from DynamoDB to PostgreSQL requires changes everywhere.
3. **Cognitive load**: Understanding the code requires understanding AWS, AI APIs, and more simultaneously.

### The Hexagonal Solution

Hexagonal architecture solves this by organizing code into three distinct areas:

```
                    ┌─────────────────────────────────────┐
                    │         INFRASTRUCTURE              │
                    │  (Adapters: AWS, HTTP, AI APIs)    │
                    │                                     │
                    │    ┌─────────────────────────┐     │
                    │    │         PORTS           │     │
                    │    │  (Abstract Interfaces)  │     │
                    │    │                         │     │
                    │    │   ┌─────────────────┐   │     │
                    │    │   │     DOMAIN      │   │     │
                    │    │   │ (Business Logic)│   │     │
                    │    │   └─────────────────┘   │     │
                    │    │                         │     │
                    │    └─────────────────────────┘     │
                    │                                     │
                    └─────────────────────────────────────┘
```

**The rules:**
1. The **Domain** (center) contains pure business logic with zero external dependencies.
2. **Ports** are interfaces that define what the domain needs from the outside world.
3. **Adapters** implement those interfaces using specific technologies.
4. Dependencies always point inward—the domain never knows about concrete implementations.

---

## The StyleShift Project Structure

Let's see how this maps to actual code:

```
src/
├── domain/                    # Pure business logic (no external deps)
│   ├── models.py             # Domain entities
│   ├── service.py            # Business logic orchestration
│   └── exceptions.py         # Domain-specific errors
│
├── ports/                     # Abstract interfaces (contracts)
│   └── outbound/             # What the domain needs
│       ├── repository.py     # Data persistence interface
│       ├── storage.py        # File storage interface
│       ├── ai_provider.py    # AI service interface
│       └── logger.py         # Logging interface
│
├── adapters/                  # Concrete implementations
│   └── outbound/
│       ├── dynamodb_adapter.py    # Implements RepositoryPort
│       ├── s3_adapter.py          # Implements StoragePort
│       ├── gemini_adapter.py      # Implements AIProviderPort
│       └── structlog_adapter.py   # Implements LoggerPort
│
└── entrypoints/               # Application entry points
    ├── api.py                # FastAPI HTTP interface
    └── dependencies.py       # Dependency injection (composition root)
```

Notice how the structure mirrors the hexagonal pattern:
- `domain/` is the center hexagon
- `ports/` defines the boundaries
- `adapters/` implements those boundaries
- `entrypoints/` connects the outside world to the domain

---

## Ports: Defining Contracts

Ports are abstract interfaces that define what the domain needs without specifying how it's provided. In Python, we use Abstract Base Classes (ABC) for this.

### The Repository Port

The domain needs to persist and retrieve job data. It doesn't care if that's DynamoDB, PostgreSQL, or a text file:

```python
# src/ports/outbound/repository.py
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
```

**Key observations:**
- Uses `ABC` to prevent instantiation
- `@abstractmethod` ensures implementations provide all methods
- Uses domain types (`TryOnResult`, `JobStatus`), not implementation details
- The docstring explicitly mentions that implementations can vary

### The Storage Port

The domain needs to store and retrieve images:

```python
# src/ports/outbound/storage.py
from abc import ABC, abstractmethod


class StoragePort(ABC):
    """Abstract interface for file storage.

    Implementations might use: S3, GCS, local filesystem, etc.
    """

    @abstractmethod
    async def upload_image(self, image_data: bytes, filename: str) -> str:
        """Upload an image and return its URL."""
        ...

    @abstractmethod
    async def download_image(self, url: str) -> bytes:
        """Download an image from a URL."""
        ...

    @abstractmethod
    async def delete_image(self, url: str) -> None:
        """Delete an image by URL."""
        ...
```

### The AI Provider Port

The domain needs to generate images using AI:

```python
# src/ports/outbound/ai_provider.py
from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class GenerationResult:
    """Result from an AI image generation call."""
    image_data: bytes
    model_used: str
    generation_time_ms: int


class AIProviderPort(ABC):
    """Abstract interface for AI image generation.

    Implementations might use: Google GenAI, Stable Diffusion, Midjourney API, etc.
    """

    @abstractmethod
    async def generate_tryon_image(
        self,
        person_image: bytes,
        garment_image: bytes,
        garment_type: str,
    ) -> GenerationResult:
        """Generate a virtual try-on image."""
        ...
```

**Why define `GenerationResult` here?** The port owns the contract for what a generation returns. Implementations must conform to this shape, ensuring the domain always receives consistent data regardless of which AI service is used.

### The Logger Port

Even logging is abstracted:

```python
# src/ports/outbound/logger.py
from abc import ABC, abstractmethod
from typing import Any


class LoggerPort(ABC):
    """Abstract interface for structured logging."""

    @abstractmethod
    def debug(self, message: str, **context: Any) -> None: ...

    @abstractmethod
    def info(self, message: str, **context: Any) -> None: ...

    @abstractmethod
    def warning(self, message: str, **context: Any) -> None: ...

    @abstractmethod
    def error(self, message: str, **context: Any) -> None: ...

    @abstractmethod
    def critical(self, message: str, **context: Any) -> None: ...

    @abstractmethod
    def bind(self, **context: Any) -> "LoggerPort":
        """Return a new logger with additional context bound."""
        ...
```

The `bind()` method is particularly elegant—it returns a new `LoggerPort` instance with context attached, enabling request correlation without coupling to any specific logging library.

---

## Adapters: Implementing Contracts

Adapters are concrete implementations of port interfaces. They contain all the framework-specific, vendor-specific code that the domain is protected from.

### The DynamoDB Adapter

This adapter implements `RepositoryPort` using AWS DynamoDB:

```python
# src/adapters/outbound/dynamodb_adapter.py
import asyncio
from functools import partial
from uuid import UUID

import boto3
from botocore.config import Config

from src.domain.models import JobStatus, TryOnResult
from src.ports.outbound.repository import RepositoryPort


class DynamoDBRepositoryAdapter(RepositoryPort):
    """Repository implementation using AWS DynamoDB.

    Table schema (single-table design):
    - PK: JOB#{request_id}
    - SK: RESULT
    """

    def __init__(
        self,
        table_name: str,
        region: str = "us-east-1",
        endpoint_url: str | None = None,  # For LocalStack testing
    ) -> None:
        self._table_name = table_name

        config = Config(
            retries={"max_attempts": 3, "mode": "adaptive"},
            connect_timeout=5,
            read_timeout=10,
        )

        self._client = boto3.client(
            "dynamodb",
            region_name=region,
            endpoint_url=endpoint_url,
            config=config,
        )

    async def save_result(self, result: TryOnResult) -> None:
        """Persist a try-on result to DynamoDB."""
        item = self._to_dynamodb_item(result)

        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            partial(
                self._client.put_item,
                TableName=self._table_name,
                Item=item,
            ),
        )

    async def get_result(self, request_id: UUID) -> TryOnResult | None:
        """Retrieve a try-on result by request ID."""
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            partial(
                self._client.get_item,
                TableName=self._table_name,
                Key={
                    "PK": {"S": f"JOB#{request_id}"},
                    "SK": {"S": "RESULT"},
                },
            ),
        )

        item = response.get("Item")
        if not item:
            return None

        return self._from_dynamodb_item(item)

    async def update_status(self, request_id: UUID, status: JobStatus) -> None:
        """Update the status of a job."""
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            partial(
                self._client.update_item,
                TableName=self._table_name,
                Key={
                    "PK": {"S": f"JOB#{request_id}"},
                    "SK": {"S": "RESULT"},
                },
                UpdateExpression="SET #status = :status",
                ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues={":status": {"S": status.value}},
            ),
        )

    def _to_dynamodb_item(self, result: TryOnResult) -> dict:
        """Convert domain model to DynamoDB item format."""
        # ... conversion logic

    def _from_dynamodb_item(self, item: dict) -> TryOnResult:
        """Convert DynamoDB item to domain model."""
        # ... conversion logic
```

**Key observations:**

1. **Inherits from the port**: `class DynamoDBRepositoryAdapter(RepositoryPort)` ensures we implement the contract.

2. **AWS-specific code is isolated**: All boto3, DynamoDB expressions, and AWS configuration live here—nowhere else.

3. **Async wrapper for sync library**: Since boto3 is synchronous, we use `run_in_executor` to avoid blocking the event loop. This is an implementation detail the domain never sees.

4. **Conversion methods are private**: `_to_dynamodb_item` and `_from_dynamodb_item` handle the translation between domain models and DynamoDB's format.

### The S3 Adapter

```python
# src/adapters/outbound/s3_adapter.py
class S3StorageAdapter(StoragePort):
    """Storage implementation using AWS S3.

    Uses pre-signed URLs for secure, time-limited access to private bucket content.
    """

    DEFAULT_URL_EXPIRATION = 24 * 60 * 60  # 24 hours

    def __init__(
        self,
        bucket_name: str,
        region: str = "us-east-1",
        endpoint_url: str | None = None,
        url_expiration: int | None = None,
    ) -> None:
        self._bucket_name = bucket_name
        self._url_expiration = url_expiration or self.DEFAULT_URL_EXPIRATION

        # ... S3 client setup

        # HTTP client for downloading external URLs
        self._http_client = httpx.AsyncClient(timeout=30.0)

    async def upload_image(self, image_data: bytes, filename: str) -> str:
        """Upload image to S3 and return a pre-signed URL."""
        # Validation
        if not image_data:
            raise ValueError(f"Cannot upload empty image data for {filename}")

        # Upload and generate pre-signed URL
        # ... S3 operations

    async def download_image(self, url: str) -> bytes:
        """Download image from URL (S3 or external)."""
        parsed = urlparse(url)

        if self._is_our_s3_url(parsed):
            return await self._download_from_s3(parsed.path.lstrip("/"))
        else:
            return await self._download_from_http(url)
```

The S3 adapter handles multiple responsibilities (S3 operations + external HTTP downloads) but all related to the single concept of "storage operations" as defined by the port.

---

## The Domain Layer

The domain layer contains pure business logic with absolutely no framework dependencies. Let's examine its components.

### Domain Models

```python
# src/domain/models.py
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
    garment_type: str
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
```

**Notice what's NOT here:**
- No `boto3` imports
- No `pydantic` models (those are API concerns)
- No JSON serialization
- No database column mappings

This is pure Python—`dataclasses`, `enum`, `datetime`, `uuid`—all from the standard library.

### Domain Exceptions

A clever pattern for handling errors securely:

```python
# src/domain/exceptions.py
from dataclasses import dataclass


@dataclass
class DomainException(Exception):
    """Base exception for all domain errors."""
    user_message: str
    internal_message: str | None = None

    def __str__(self) -> str:
        return self.user_message


class ImageDownloadError(DomainException):
    """Failed to download an image from URL."""

    def __init__(self, url: str, reason: str) -> None:
        super().__init__(
            user_message="Failed to load the provided image. Please check the URL and try again.",
            internal_message=f"Failed to download image from {url}: {reason}",
        )
        self.url = url
        self.reason = reason


class AIGenerationError(DomainException):
    """AI provider failed to generate image."""

    def __init__(self, reason: str, model: str | None = None) -> None:
        super().__init__(
            user_message="Failed to generate the try-on image. Please try again with a different photo.",
            internal_message=f"AI generation failed (model={model}): {reason}",
        )
        self.reason = reason
        self.model = model
```

Each exception carries two messages:
1. **`user_message`**: Safe to show to end users (no sensitive details)
2. **`internal_message`**: Contains debugging info for logs (URLs, stack traces, etc.)

This is a security best practice—never leak internal details to users.

### The Domain Service

The heart of the application—business logic orchestration:

```python
# src/domain/service.py
import time
from datetime import datetime
from uuid import UUID

from src.domain.exceptions import (
    AIGenerationError,
    DomainException,
    ImageDownloadError,
    ImageUploadError,
)
from src.domain.models import JobStatus, TryOnRequest, TryOnResult
from src.ports.outbound import AIProviderPort, LoggerPort, RepositoryPort, StoragePort


class TryOnService:
    """Orchestrates the virtual try-on workflow.

    This service knows nothing about AWS, FastAPI, or any specific implementation.
    It only depends on abstract ports - the adapters are injected at runtime.
    """

    def __init__(
        self,
        repository: RepositoryPort,
        storage: StoragePort,
        ai_provider: AIProviderPort,
        logger: LoggerPort,
    ) -> None:
        self._repository = repository
        self._storage = storage
        self._ai_provider = ai_provider
        self._logger = logger

    async def process_tryon(self, request: TryOnRequest) -> TryOnResult:
        """Process a virtual try-on request."""
        start_time = time.perf_counter()

        # Bind request context to logger
        log = self._logger.bind(
            request_id=str(request.id),
            garment_type=request.garment_type,
        )

        log.info("Starting try-on processing")

        # Create initial result in pending state
        result = TryOnResult(request_id=request.id, status=JobStatus.PENDING)
        await self._repository.save_result(result)

        try:
            await self._repository.update_status(request.id, JobStatus.PROCESSING)

            # Download source images
            user_image = await self._download_image_safe(
                request.user_image_url, "user", log
            )
            garment_image = await self._download_image_safe(
                request.garment_image_url, "garment", log
            )

            # Generate the try-on image
            log.info("Starting AI generation")
            generation = await self._generate_image_safe(
                user_image, garment_image, request.garment_type, log
            )

            # Upload the result
            result_filename = f"results/{request.id}.png"
            result_url = await self._upload_image_safe(
                generation.image_data, result_filename, log
            )

            # Create success result
            elapsed_ms = int((time.perf_counter() - start_time) * 1000)
            result = TryOnResult(
                request_id=request.id,
                status=JobStatus.COMPLETED,
                result_image_url=result_url,
                processing_time_ms=elapsed_ms,
                completed_at=datetime.utcnow(),
            )
            await self._repository.save_result(result)
            return result

        except DomainException as e:
            return await self._handle_domain_error(request.id, e, start_time, log)

        except Exception as e:
            return await self._handle_unexpected_error(request.id, e, start_time, log)
```

**Let's analyze the imports:**

```python
from src.domain.exceptions import ...  # Domain layer
from src.domain.models import ...      # Domain layer
from src.ports.outbound import ...     # Port interfaces
```

No adapters. No frameworks. No AWS. The service only knows about abstractions.

**The constructor receives ports, not implementations:**

```python
def __init__(
    self,
    repository: RepositoryPort,      # Interface, not DynamoDBAdapter
    storage: StoragePort,            # Interface, not S3Adapter
    ai_provider: AIProviderPort,     # Interface, not GeminiAdapter
    logger: LoggerPort,              # Interface, not StructlogAdapter
) -> None:
```

This is dependency injection in action—the service declares what it needs, and something else provides the concrete implementations.

### Error Handling in the Domain

The service wraps infrastructure calls to convert low-level errors into domain errors:

```python
async def _download_image_safe(
    self, url: str, image_type: str, log: LoggerPort
) -> bytes:
    """Download image with proper error wrapping."""
    try:
        return await self._storage.download_image(url)
    except Exception as e:
        log.warning(f"Failed to download {image_type} image", url=url, error=str(e))
        raise ImageDownloadError(url=url, reason=str(e)) from e
```

This transforms an arbitrary exception (network error, S3 error, etc.) into a meaningful domain exception (`ImageDownloadError`) with both user-safe and internal messages.

---

## Dependency Injection: Wiring It All Together

The **composition root** is where we wire abstract ports to concrete adapters:

```python
# src/entrypoints/dependencies.py
import os
from functools import lru_cache

from src.adapters.outbound import (
    DynamoDBRepositoryAdapter,
    GeminiAdapter,
    S3StorageAdapter,
    StructlogAdapter,
    configure_logging,
)
from src.domain.service import TryOnService


@lru_cache
def get_settings() -> dict:
    """Load settings from environment variables."""
    environment = os.getenv("ENVIRONMENT", "development")
    configure_logging(environment=environment)

    return {
        "environment": environment,
        "openrouter_api_key": os.environ["OPENROUTER_API_KEY"],
        "aws_region": os.getenv("AWS_REGION", "us-east-1"),
        "s3_bucket": os.environ["S3_BUCKET_NAME"],
        "dynamodb_table": os.environ["DYNAMODB_TABLE_NAME"],
        "localstack_endpoint": os.getenv("LOCALSTACK_ENDPOINT"),
    }


def get_storage_adapter() -> S3StorageAdapter:
    """Create S3 storage adapter from environment settings."""
    settings = get_settings()
    return S3StorageAdapter(
        bucket_name=settings["s3_bucket"],
        region=settings["aws_region"],
        endpoint_url=settings["localstack_endpoint"],
    )


def get_repository_adapter() -> DynamoDBRepositoryAdapter:
    """Create DynamoDB repository adapter."""
    settings = get_settings()
    return DynamoDBRepositoryAdapter(
        table_name=settings["dynamodb_table"],
        region=settings["aws_region"],
        endpoint_url=settings["localstack_endpoint"],
    )


def get_ai_adapter() -> GeminiAdapter:
    """Create Gemini AI adapter."""
    settings = get_settings()
    return GeminiAdapter(api_key=settings["openrouter_api_key"])


def get_logger() -> StructlogAdapter:
    """Create structlog adapter instance."""
    return StructlogAdapter()


def get_tryon_service() -> TryOnService:
    """Create the TryOnService with all dependencies injected.

    This is the main "composition root" - where we wire everything together.
    """
    return TryOnService(
        repository=get_repository_adapter(),
        storage=get_storage_adapter(),
        ai_provider=get_ai_adapter(),
        logger=get_logger(),
    )
```

**This is the ONLY place that knows about both the domain service and the concrete adapters.**

The FastAPI application uses these factories:

```python
# src/entrypoints/api.py
from fastapi import Depends, FastAPI
from src.entrypoints.dependencies import get_storage_adapter, get_tryon_service


@app.post("/generate", response_model=TryOnResponse)
async def generate_tryon(
    person_image: UploadFile = File(...),
    garment_image: UploadFile = File(...),
    garment_type: str = Form(...),
    service: TryOnService = Depends(get_tryon_service),
    storage: StoragePort = Depends(get_storage_adapter),
) -> TryOnResponse:
    """Generate a virtual try-on image."""
    # ... endpoint implementation
```

FastAPI's `Depends()` calls our factory functions, creating the full dependency graph automatically.

---

## SOLID Principles in Practice

Now let's see how each SOLID principle manifests in this codebase.

### S — Single Responsibility Principle

> "A class should have only one reason to change."

**Example 1: Separated Domain Service Methods**

```python
# src/domain/service.py
class TryOnService:
    async def process_tryon(self, request: TryOnRequest) -> TryOnResult:
        # Main orchestration logic
        ...

    async def _download_image_safe(self, url: str, ...) -> bytes:
        # Only handles image download + error wrapping
        ...

    async def _generate_image_safe(self, ...) -> GenerationResult:
        # Only handles AI generation + error wrapping
        ...

    async def _handle_domain_error(self, ...) -> TryOnResult:
        # Only handles known error logging and result creation
        ...

    async def _handle_unexpected_error(self, ...) -> TryOnResult:
        # Only handles unknown error logging and result creation
        ...
```

Each method has one clear responsibility. If error handling needs to change, we modify `_handle_domain_error`. If download logic changes, we modify `_download_image_safe`.

**Example 2: Exception Classes**

```python
# src/domain/exceptions.py
class ImageDownloadError(DomainException):
    """Only handles download failures."""

class AIGenerationError(DomainException):
    """Only handles AI generation failures."""

class ImageUploadError(DomainException):
    """Only handles upload failures."""
```

Each exception class has one reason to exist. Adding a new error type doesn't modify existing ones.

### O — Open/Closed Principle

> "Software entities should be open for extension but closed for modification."

**Example: Port Interfaces**

```python
# src/ports/outbound/ai_provider.py
class AIProviderPort(ABC):
    @abstractmethod
    async def generate_tryon_image(self, ...) -> GenerationResult:
        ...
```

To add a new AI provider (Stable Diffusion, Midjourney), you:
1. Create a new adapter class that implements `AIProviderPort`
2. Wire it in the composition root

**You never modify the port interface or the domain service.** The system is:
- **Open for extension**: Add `StableDiffusionAdapter`, `MidjourneyAdapter`, etc.
- **Closed for modification**: Existing code stays untouched.

**Example: Logger with `bind()`**

```python
class LoggerPort(ABC):
    @abstractmethod
    def bind(self, **context: Any) -> "LoggerPort":
        """Return a new logger with additional context bound."""
        ...
```

The `bind()` method extends functionality through composition rather than modification. You get a new logger instance with more context—no changes to existing loggers.

### L — Liskov Substitution Principle

> "Objects of a superclass should be replaceable with objects of its subclasses without breaking the application."

**Example: Any Adapter Can Substitute**

```python
# The domain service accepts RepositoryPort
def __init__(self, repository: RepositoryPort, ...):
    self._repository = repository

# These all work interchangeably:
service = TryOnService(
    repository=DynamoDBRepositoryAdapter(...),  # AWS DynamoDB
    # OR
    repository=PostgresRepositoryAdapter(...),   # PostgreSQL
    # OR
    repository=InMemoryRepositoryAdapter(),      # For testing
    ...
)
```

Any implementation of `RepositoryPort` can be substituted without the domain service knowing or caring. The contract (the abstract interface) guarantees compatible behavior.

**The key insight:** The domain service at `src/domain/service.py:114-121` would work identically whether storage is S3, Google Cloud Storage, or local filesystem—because it only knows about `StoragePort`.

### I — Interface Segregation Principle

> "Clients should not be forced to depend on interfaces they do not use."

**Example: Focused Port Interfaces**

Each port has only the methods the domain actually needs:

| Port | Methods | Why |
|------|---------|-----|
| `RepositoryPort` | 3 methods | save, get, update_status |
| `StoragePort` | 3 methods | upload, download, delete |
| `AIProviderPort` | 1 method | generate_tryon_image |
| `LoggerPort` | 6 methods | debug, info, warning, error, critical, bind |

Compare this to a "fat" interface anti-pattern:

```python
# BAD: Fat interface
class StoragePort(ABC):
    @abstractmethod
    def upload_image(self, ...): ...
    @abstractmethod
    def download_image(self, ...): ...
    @abstractmethod
    def delete_image(self, ...): ...
    @abstractmethod
    def list_bucket_contents(self, ...): ...  # Domain doesn't need this
    @abstractmethod
    def set_bucket_policy(self, ...): ...     # Domain doesn't need this
    @abstractmethod
    def configure_cors(self, ...): ...        # Domain doesn't need this
```

The StyleShift ports are minimal—they expose exactly what the domain needs, nothing more.

### D — Dependency Inversion Principle

> "High-level modules should not depend on low-level modules. Both should depend on abstractions."

This is the **foundational principle** of hexagonal architecture.

**Example: The Domain Service**

```python
# src/domain/service.py (HIGH-LEVEL MODULE)

# Imports only abstractions (ports)
from src.ports.outbound import AIProviderPort, LoggerPort, RepositoryPort, StoragePort

class TryOnService:
    def __init__(
        self,
        repository: RepositoryPort,    # Abstraction
        storage: StoragePort,          # Abstraction
        ai_provider: AIProviderPort,   # Abstraction
        logger: LoggerPort,            # Abstraction
    ):
        ...
```

```python
# src/adapters/outbound/dynamodb_adapter.py (LOW-LEVEL MODULE)

# Also imports the abstraction
from src.ports.outbound.repository import RepositoryPort

class DynamoDBRepositoryAdapter(RepositoryPort):  # Implements abstraction
    ...
```

**The dependency graph:**

```
Traditional (BAD):
    TryOnService → DynamoDBRepositoryAdapter → boto3
    (High-level depends on low-level)

With Dependency Inversion (GOOD):
    TryOnService → RepositoryPort ← DynamoDBRepositoryAdapter → boto3
    (Both depend on abstraction)
```

The arrows point toward the abstraction (`RepositoryPort`), not from high-level to low-level.

---

## The Complete Picture: How It All Flows

Let's trace a request through the entire system:

### 1. HTTP Request Arrives

```python
# src/entrypoints/api.py
@app.post("/generate")
async def generate_tryon(
    person_image: UploadFile = File(...),
    garment_image: UploadFile = File(...),
    garment_type: str = Form(...),
    service: TryOnService = Depends(get_tryon_service),
    storage: StoragePort = Depends(get_storage_adapter),
) -> TryOnResponse:
```

FastAPI:
1. Receives HTTP multipart form data
2. Calls `get_tryon_service()` to create the service (with all adapters)
3. Calls `get_storage_adapter()` to get storage for uploading inputs

### 2. Upload Input Images (API Layer)

```python
    person_url = await storage.upload_image(
        person_bytes, f"uploads/person/{person_image.filename}"
    )
```

This goes through:
- `StoragePort` (interface)
- `S3StorageAdapter` (implementation)
- boto3 → AWS S3

### 3. Create Domain Request and Process

```python
    request = TryOnRequest(
        user_image_url=person_url,
        garment_image_url=garment_url,
        garment_type=garment_type,
    )
    result = await service.process_tryon(request)
```

Now we're in the domain layer. The service:

1. **Binds logger context**:
   ```python
   log = self._logger.bind(request_id=str(request.id), ...)
   ```

2. **Saves initial state** (via `RepositoryPort` → `DynamoDBRepositoryAdapter`):
   ```python
   result = TryOnResult(request_id=request.id, status=JobStatus.PENDING)
   await self._repository.save_result(result)
   ```

3. **Downloads images** (via `StoragePort` → `S3StorageAdapter`):
   ```python
   user_image = await self._storage.download_image(request.user_image_url)
   ```

4. **Generates AI image** (via `AIProviderPort` → `GeminiAdapter`):
   ```python
   generation = await self._ai_provider.generate_tryon_image(...)
   ```

5. **Uploads result** (via `StoragePort` → `S3StorageAdapter`):
   ```python
   result_url = await self._storage.upload_image(generation.image_data, ...)
   ```

6. **Saves final state** (via `RepositoryPort` → `DynamoDBRepositoryAdapter`):
   ```python
   await self._repository.save_result(result)
   ```

### 4. Return HTTP Response

```python
    return TryOnResponse(
        request_id=result.request_id,
        status=result.status,
        result_image_url=result.result_image_url,
        ...
    )
```

The domain `TryOnResult` is converted to an API `TryOnResponse` (Pydantic model) for HTTP serialization.

**Throughout this entire flow:**
- The domain service never imports boto3, httpx, or FastAPI
- The domain only calls methods on abstract ports
- All infrastructure details are hidden in adapters

---

## Testing Benefits

Hexagonal architecture makes testing dramatically easier.

### Unit Testing the Domain

```python
# tests/domain/test_service.py
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.domain.models import TryOnRequest, JobStatus
from src.domain.service import TryOnService


@pytest.fixture
def mock_ports():
    """Create mock ports for testing."""
    return {
        "repository": AsyncMock(),
        "storage": AsyncMock(),
        "ai_provider": AsyncMock(),
        "logger": MagicMock(),
    }


async def test_process_tryon_success(mock_ports):
    # Arrange
    mock_ports["logger"].bind.return_value = mock_ports["logger"]
    mock_ports["storage"].download_image.return_value = b"image_data"
    mock_ports["ai_provider"].generate_tryon_image.return_value = MagicMock(
        image_data=b"generated_image",
        model_used="test-model",
        generation_time_ms=1000,
    )
    mock_ports["storage"].upload_image.return_value = "https://result.url"

    service = TryOnService(**mock_ports)
    request = TryOnRequest(
        user_image_url="https://user.jpg",
        garment_image_url="https://garment.jpg",
        garment_type="top",
    )

    # Act
    result = await service.process_tryon(request)

    # Assert
    assert result.status == JobStatus.COMPLETED
    assert result.result_image_url == "https://result.url"
    mock_ports["repository"].save_result.assert_called()
    mock_ports["ai_provider"].generate_tryon_image.assert_called_once()
```

**No AWS. No AI APIs. No databases.** Pure business logic testing with simple mocks.

### Integration Testing Adapters

```python
# tests/adapters/test_dynamodb_adapter.py
import pytest
from testcontainers.localstack import LocalStackContainer

from src.adapters.outbound.dynamodb_adapter import DynamoDBRepositoryAdapter


@pytest.fixture(scope="module")
def localstack():
    """Start LocalStack container for integration tests."""
    with LocalStackContainer() as container:
        yield container


async def test_save_and_retrieve_result(localstack):
    """Test actual DynamoDB operations against LocalStack."""
    adapter = DynamoDBRepositoryAdapter(
        table_name="test-table",
        endpoint_url=localstack.get_url(),
    )

    # ... create table, test operations
```

### Contract Testing

Ensure adapters correctly implement their ports:

```python
# tests/contracts/test_storage_port.py
import pytest
from src.ports.outbound.storage import StoragePort
from src.adapters.outbound.s3_adapter import S3StorageAdapter


def test_s3_adapter_is_storage_port():
    """Verify S3StorageAdapter implements StoragePort."""
    adapter = S3StorageAdapter(bucket_name="test")
    assert isinstance(adapter, StoragePort)


async def test_upload_returns_string_url():
    """Contract: upload_image must return a string URL."""
    adapter = S3StorageAdapter(bucket_name="test", ...)
    result = await adapter.upload_image(b"data", "test.png")
    assert isinstance(result, str)
    assert result.startswith("http")
```

---

## Conclusion

By examining the StyleShift codebase, we've seen how hexagonal architecture and SOLID principles work together to create maintainable software:

### Hexagonal Architecture Benefits

| Benefit | How It's Achieved |
|---------|-------------------|
| **Testability** | Domain tests use mock ports—no infrastructure needed |
| **Flexibility** | Swap DynamoDB for PostgreSQL by writing one new adapter |
| **Clarity** | Each layer has clear responsibilities and boundaries |
| **Independence** | Domain code has no AWS/framework imports |

### SOLID in Action

| Principle | StyleShift Example |
|-----------|-------------------|
| **Single Responsibility** | Each exception, adapter, and service method has one job |
| **Open/Closed** | Add new AI providers without modifying existing code |
| **Liskov Substitution** | Any `RepositoryPort` implementation works interchangeably |
| **Interface Segregation** | Ports have minimal, focused methods |
| **Dependency Inversion** | Domain depends on ports; adapters implement ports |

### Key Takeaways

1. **Define boundaries with abstract interfaces (ports)** before implementing anything.

2. **Keep the domain pure**—if you find yourself importing `boto3` or `requests` in your business logic, something is wrong.

3. **Use the composition root pattern**—wire dependencies in ONE place, typically near your application's entry point.

4. **Wrap infrastructure errors in domain exceptions**—this maintains the abstraction and enables better error messages.

5. **Test at each layer**: unit tests for domain logic, integration tests for adapters, contract tests for port compliance.

The initial investment in this architecture pays dividends as the system grows. When requirements change—and they always do—you'll be able to adapt without rewriting everything.

---

## Further Reading

- Alistair Cockburn's original [Hexagonal Architecture article](https://alistair.cockburn.us/hexagonal-architecture/)
- Robert C. Martin's [Clean Architecture](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)
- [Python ABC documentation](https://docs.python.org/3/library/abc.html)
- [FastAPI Dependency Injection](https://fastapi.tiangolo.com/tutorial/dependencies/)
