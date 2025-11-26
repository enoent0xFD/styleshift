"""Dependency injection for FastAPI - wires adapters to domain services."""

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
    """Load settings from environment variables.

    Using @lru_cache ensures this only runs once per process.
    In Node.js terms, this is like a singleton module that caches on first import.
    """
    environment = os.getenv("ENVIRONMENT", "development")

    # Configure logging based on environment (once per process)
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
    """Create DynamoDB repository adapter from environment settings."""
    settings = get_settings()
    return DynamoDBRepositoryAdapter(
        table_name=settings["dynamodb_table"],
        region=settings["aws_region"],
        endpoint_url=settings["localstack_endpoint"],
    )


def get_ai_adapter() -> GeminiAdapter:
    """Create Gemini AI adapter from environment settings."""
    settings = get_settings()
    return GeminiAdapter(api_key=settings["openrouter_api_key"])


def get_logger() -> StructlogAdapter:
    """Create structlog adapter instance."""
    return StructlogAdapter()


def get_tryon_service() -> TryOnService:
    """Create the TryOnService with all dependencies injected.

    This is the main "composition root" - where we wire everything together.
    The service receives abstract ports, but we inject concrete adapters.
    """
    return TryOnService(
        repository=get_repository_adapter(),
        storage=get_storage_adapter(),
        ai_provider=get_ai_adapter(),
        logger=get_logger(),
    )
