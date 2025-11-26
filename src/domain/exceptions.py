"""Domain exceptions - typed errors with user-friendly messages.

These exceptions are part of the domain language. They carry:
1. A user-safe message (shown to end users)
2. Internal details (logged, never exposed)
"""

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


class ImageUploadError(DomainException):
    """Failed to upload result image."""

    def __init__(self, filename: str, reason: str) -> None:
        super().__init__(
            user_message="Failed to save the generated image. Please try again.",
            internal_message=f"Failed to upload {filename}: {reason}",
        )
        self.filename = filename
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


class InvalidImageError(DomainException):
    """The provided image is invalid or unsupported."""

    def __init__(self, image_type: str, reason: str) -> None:
        super().__init__(
            user_message=f"The {image_type} image is invalid. Please upload a clear photo in JPG or PNG format.",
            internal_message=f"Invalid {image_type} image: {reason}",
        )
        self.image_type = image_type
        self.reason = reason


class JobNotFoundError(DomainException):
    """Requested job was not found."""

    def __init__(self, job_id: str) -> None:
        super().__init__(
            user_message="The requested job was not found.",
            internal_message=f"Job {job_id} not found in repository",
        )
        self.job_id = job_id


class RateLimitError(DomainException):
    """Too many requests."""

    def __init__(self, retry_after_seconds: int | None = None) -> None:
        msg = "Too many requests. Please wait a moment and try again."
        if retry_after_seconds:
            msg = f"Too many requests. Please try again in {retry_after_seconds} seconds."
        super().__init__(
            user_message=msg,
            internal_message=f"Rate limited, retry_after={retry_after_seconds}",
        )
        self.retry_after_seconds = retry_after_seconds
