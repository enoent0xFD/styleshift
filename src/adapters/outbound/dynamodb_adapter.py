"""DynamoDB repository adapter - implements RepositoryPort using AWS DynamoDB."""

import asyncio
from datetime import datetime
from functools import partial
from typing import Any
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
    - status: string (pending/processing/completed/failed)
    - result_image_url: string (optional)
    - error_message: string (optional)
    - processing_time_ms: number (optional)
    - completed_at: string ISO8601 (optional)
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

    def _to_dynamodb_item(self, result: TryOnResult) -> dict[str, Any]:
        """Convert domain model to DynamoDB item format."""
        item = {
            "PK": {"S": f"JOB#{result.request_id}"},
            "SK": {"S": "RESULT"},
            "request_id": {"S": str(result.request_id)},
            "status": {"S": result.status.value},
        }

        # Optional fields - only include if not None
        if result.result_image_url is not None:
            item["result_image_url"] = {"S": result.result_image_url}

        if result.error_message is not None:
            item["error_message"] = {"S": result.error_message}

        if result.processing_time_ms is not None:
            item["processing_time_ms"] = {"N": str(result.processing_time_ms)}

        if result.completed_at is not None:
            item["completed_at"] = {"S": result.completed_at.isoformat()}

        return item

    def _from_dynamodb_item(self, item: dict[str, Any]) -> TryOnResult:
        """Convert DynamoDB item to domain model."""
        return TryOnResult(
            request_id=UUID(item["request_id"]["S"]),
            status=JobStatus(item["status"]["S"]),
            result_image_url=item.get("result_image_url", {}).get("S"),
            error_message=item.get("error_message", {}).get("S"),
            processing_time_ms=(
                int(item["processing_time_ms"]["N"])
                if "processing_time_ms" in item
                else None
            ),
            completed_at=(
                datetime.fromisoformat(item["completed_at"]["S"])
                if "completed_at" in item
                else None
            ),
        )
