"""Storage port - interface for file/image storage."""

from abc import ABC, abstractmethod


class StoragePort(ABC):
    """Abstract interface for file storage.

    Implementations might use: S3, GCS, local filesystem, etc.
    """

    @abstractmethod
    async def upload_image(self, image_data: bytes, filename: str) -> str:
        """Upload an image and return its URL.

        Args:
            image_data: Raw image bytes
            filename: Desired filename/key

        Returns:
            URL where the image can be accessed
        """
        ...

    @abstractmethod
    async def download_image(self, url: str) -> bytes:
        """Download an image from a URL.

        Args:
            url: URL of the image to download

        Returns:
            Raw image bytes
        """
        ...

    @abstractmethod
    async def delete_image(self, url: str) -> None:
        """Delete an image by URL."""
        ...
