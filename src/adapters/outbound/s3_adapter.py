"""S3 storage adapter - implements StoragePort using AWS S3."""

import asyncio
from functools import partial
from urllib.parse import urlparse

import boto3
import httpx
from botocore.config import Config

from src.ports.outbound.storage import StoragePort


class S3StorageAdapter(StoragePort):
    """Storage implementation using AWS S3.

    Handles:
    - Uploading images to S3 and returning pre-signed URLs
    - Downloading images from S3 URLs or external URLs
    - Deleting images from S3

    Uses pre-signed URLs for secure, time-limited access to private bucket content.
    """

    # Default URL expiration: 24 hours (in seconds)
    DEFAULT_URL_EXPIRATION = 24 * 60 * 60

    def __init__(
        self,
        bucket_name: str,
        region: str = "us-east-1",
        endpoint_url: str | None = None,  # For LocalStack testing
        url_expiration: int | None = None,  # URL expiration in seconds
    ) -> None:
        self._bucket_name = bucket_name
        self._region = region
        self._endpoint_url = endpoint_url
        self._url_expiration = url_expiration or self.DEFAULT_URL_EXPIRATION

        # Configure boto3 with retries and signature version for pre-signed URLs
        config = Config(
            retries={"max_attempts": 3, "mode": "adaptive"},
            connect_timeout=5,
            read_timeout=30,
            signature_version="s3v4",  # Required for pre-signed URLs in all regions
        )

        self._client = boto3.client(
            "s3",
            region_name=region,
            endpoint_url=endpoint_url,
            config=config,
        )

        # HTTP client for downloading external URLs
        self._http_client = httpx.AsyncClient(timeout=30.0)

    async def upload_image(self, image_data: bytes, filename: str) -> str:
        """Upload image to S3 and return a pre-signed URL for access.

        Returns a time-limited pre-signed URL that allows access to the
        private S3 object without making the bucket public.
        """
        # Validate image data to prevent empty uploads
        if not image_data:
            raise ValueError(f"Cannot upload empty image data for {filename}")
        if len(image_data) < 100:
            raise ValueError(
                f"Image data too small ({len(image_data)} bytes) for {filename}"
            )

        # boto3 is sync, so we run in executor to not block event loop
        loop = asyncio.get_event_loop()

        # Upload the file
        await loop.run_in_executor(
            None,
            partial(
                self._client.put_object,
                Bucket=self._bucket_name,
                Key=filename,
                Body=image_data,
                ContentType=self._guess_content_type(filename),
            ),
        )

        # Generate and return a pre-signed URL
        presigned_url = await loop.run_in_executor(
            None,
            partial(
                self._client.generate_presigned_url,
                "get_object",
                Params={"Bucket": self._bucket_name, "Key": filename},
                ExpiresIn=self._url_expiration,
            ),
        )

        return presigned_url

    async def download_image(self, url: str) -> bytes:
        """Download image from URL (S3 or external)."""
        parsed = urlparse(url)

        # Check if it's an S3 URL from our bucket
        if self._is_our_s3_url(parsed):
            return await self._download_from_s3(parsed.path.lstrip("/"))
        else:
            # External URL - use HTTP client
            return await self._download_from_http(url)

    async def delete_image(self, url: str) -> None:
        """Delete image from S3."""
        parsed = urlparse(url)
        if not self._is_our_s3_url(parsed):
            raise ValueError(f"Cannot delete non-S3 URL: {url}")

        key = parsed.path.lstrip("/")
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            partial(
                self._client.delete_object,
                Bucket=self._bucket_name,
                Key=key,
            ),
        )

    def _is_our_s3_url(self, parsed) -> bool:
        """Check if URL is from our S3 bucket (including pre-signed URLs)."""
        # Handle both direct S3 URLs and pre-signed URLs
        # Direct: https://bucket.s3.region.amazonaws.com/key
        # Pre-signed: https://bucket.s3.region.amazonaws.com/key?X-Amz-...
        return self._bucket_name in parsed.netloc and "s3" in parsed.netloc

    async def _download_from_s3(self, key: str) -> bytes:
        """Download object from S3."""
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(
            None,
            partial(
                self._client.get_object,
                Bucket=self._bucket_name,
                Key=key,
            ),
        )
        return response["Body"].read()

    async def _download_from_http(self, url: str) -> bytes:
        """Download from external HTTP URL."""
        response = await self._http_client.get(url)
        response.raise_for_status()
        return response.content

    @staticmethod
    def _guess_content_type(filename: str) -> str:
        """Guess content type from filename."""
        lower = filename.lower()
        if lower.endswith(".png"):
            return "image/png"
        elif lower.endswith((".jpg", ".jpeg")):
            return "image/jpeg"
        elif lower.endswith(".webp"):
            return "image/webp"
        return "application/octet-stream"

    async def close(self) -> None:
        """Close HTTP client."""
        await self._http_client.aclose()
