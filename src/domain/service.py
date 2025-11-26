"""Domain service - orchestrates the try-on workflow using ports."""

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

        # Bind request context to logger - all subsequent logs include this
        log = self._logger.bind(
            request_id=str(request.id),
            garment_type=request.garment_type,
        )

        log.info("Starting try-on processing")
        log.debug(
            "Request details",
            user_image_url=request.user_image_url,
            garment_image_url=request.garment_image_url,
        )

        # Create initial result in pending state
        result = TryOnResult(request_id=request.id, status=JobStatus.PENDING)
        await self._repository.save_result(result)

        try:
            await self._repository.update_status(request.id, JobStatus.PROCESSING)

            # Download source images
            log.debug("Downloading user image")
            user_image = await self._download_image_safe(
                request.user_image_url, "user", log
            )

            log.debug("Downloading garment image")
            garment_image = await self._download_image_safe(
                request.garment_image_url, "garment", log
            )

            # Generate the try-on image
            log.info("Starting AI generation")
            generation = await self._generate_image_safe(
                user_image, garment_image, request.garment_type, log
            )
            log.info(
                "AI generation completed",
                model=generation.model_used,
                generation_time_ms=generation.generation_time_ms,
            )

            # Upload the result
            result_filename = f"results/{request.id}.png"
            log.debug("Uploading result image", filename=result_filename)
            result_url = await self._upload_image_safe(
                generation.image_data, result_filename, log
            )

            # Calculate processing time
            elapsed_ms = int((time.perf_counter() - start_time) * 1000)

            # Create success result
            result = TryOnResult(
                request_id=request.id,
                status=JobStatus.COMPLETED,
                result_image_url=result_url,
                processing_time_ms=elapsed_ms,
                completed_at=datetime.utcnow(),
            )
            await self._repository.save_result(result)

            log.info("Processing completed successfully", processing_time_ms=elapsed_ms)
            return result

        except DomainException as e:
            # Known domain error - log internal details, return user-safe message
            return await self._handle_domain_error(request.id, e, start_time, log)

        except Exception as e:
            # Unknown error - log everything, return generic message
            return await self._handle_unexpected_error(request.id, e, start_time, log)

    async def _download_image_safe(
        self, url: str, image_type: str, log: LoggerPort
    ) -> bytes:
        """Download image with proper error wrapping."""
        try:
            return await self._storage.download_image(url)
        except Exception as e:
            log.warning(f"Failed to download {image_type} image", url=url, error=str(e))
            raise ImageDownloadError(url=url, reason=str(e)) from e

    async def _generate_image_safe(
        self,
        person_image: bytes,
        garment_image: bytes,
        garment_type: str,
        log: LoggerPort,
    ) -> "GenerationResult":
        """Generate image with proper error wrapping."""
        try:
            return await self._ai_provider.generate_tryon_image(
                person_image=person_image,
                garment_image=garment_image,
                garment_type=garment_type,
            )
        except Exception as e:
            log.error("AI generation failed", error=str(e))
            raise AIGenerationError(reason=str(e)) from e

    async def _upload_image_safe(
        self, image_data: bytes, filename: str, log: LoggerPort
    ) -> str:
        """Upload image with proper error wrapping."""
        try:
            return await self._storage.upload_image(image_data, filename)
        except Exception as e:
            log.error("Failed to upload result", filename=filename, error=str(e))
            raise ImageUploadError(filename=filename, reason=str(e)) from e

    async def _handle_domain_error(
        self,
        request_id: UUID,
        error: DomainException,
        start_time: float,
        log: LoggerPort,
    ) -> TryOnResult:
        """Handle known domain errors - log internal details, expose user message."""
        elapsed_ms = int((time.perf_counter() - start_time) * 1000)

        # Log the internal message (includes sensitive details)
        log.error(
            "Processing failed with domain error",
            error_type=type(error).__name__,
            internal_message=error.internal_message,
            processing_time_ms=elapsed_ms,
        )

        result = TryOnResult(
            request_id=request_id,
            status=JobStatus.FAILED,
            error_message=error.user_message,  # Safe to expose
            processing_time_ms=elapsed_ms,
            completed_at=datetime.utcnow(),
        )
        await self._repository.save_result(result)
        return result

    async def _handle_unexpected_error(
        self,
        request_id: UUID,
        error: Exception,
        start_time: float,
        log: LoggerPort,
    ) -> TryOnResult:
        """Handle unexpected errors - log everything, expose generic message."""
        elapsed_ms = int((time.perf_counter() - start_time) * 1000)

        # Log full details for debugging (never exposed to user)
        log.critical(
            "Unexpected error during processing",
            error_type=type(error).__name__,
            error_message=str(error),
            processing_time_ms=elapsed_ms,
        )

        result = TryOnResult(
            request_id=request_id,
            status=JobStatus.FAILED,
            error_message="An unexpected error occurred. Please try again later.",
            processing_time_ms=elapsed_ms,
            completed_at=datetime.utcnow(),
        )
        await self._repository.save_result(result)
        return result

    async def get_status(self, request_id: UUID) -> TryOnResult | None:
        """Get the current status of a try-on request."""
        return await self._repository.get_result(request_id)


# Import for type hint
from src.ports.outbound.ai_provider import GenerationResult  # noqa: E402
