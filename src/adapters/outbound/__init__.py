# Outbound Adapters (Driven Adapters)
# Implement outbound port interfaces to connect to external systems

from src.adapters.outbound.dynamodb_adapter import DynamoDBRepositoryAdapter
from src.adapters.outbound.gemini_adapter import GeminiAdapter
from src.adapters.outbound.s3_adapter import S3StorageAdapter
from src.adapters.outbound.structlog_adapter import StructlogAdapter, configure_logging

__all__ = [
    "DynamoDBRepositoryAdapter",
    "GeminiAdapter",
    "S3StorageAdapter",
    "StructlogAdapter",
    "configure_logging",
]
