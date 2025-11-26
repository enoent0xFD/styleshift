"""FastAPI entrypoint - HTTP interface for the virtual try-on service."""

from typing import Literal
from uuid import UUID

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from mangum import Mangum
from pydantic import BaseModel

from src.domain.exceptions import DomainException
from src.domain.models import JobStatus, TryOnRequest
from src.domain.service import TryOnService
from src.entrypoints.dependencies import get_storage_adapter, get_tryon_service
from src.ports.outbound.storage import StoragePort

app = FastAPI(
    title="styleshift",
    version="0.1.0",
    description="Virtual try-on API - see yourself in any garment",
)


# =============================================================================
# Response Models (Pydantic)
# =============================================================================


class TryOnResponse(BaseModel):
    """Response from a try-on generation request."""

    request_id: UUID
    status: JobStatus
    result_image_url: str | None = None
    error_message: str | None = None
    processing_time_ms: int | None = None

    model_config = {"use_enum_values": True}


class HealthResponse(BaseModel):
    """Health check response."""

    status: Literal["healthy"]
    service: str


# =============================================================================
# Endpoints
# =============================================================================


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check endpoint to verify the environment is running."""
    return HealthResponse(status="healthy", service="styleshift")


@app.post("/generate", response_model=TryOnResponse)
async def generate_tryon(
    person_image: UploadFile = File(..., description="Photo of the person"),
    garment_image: UploadFile = File(..., description="Photo of the garment"),
    garment_type: str = Form(
        ..., description="Type of garment: top, bottom, dress, etc."
    ),
    service: TryOnService = Depends(get_tryon_service),
    storage: StoragePort = Depends(get_storage_adapter),
) -> TryOnResponse:
    """Generate a virtual try-on image.

    Accepts two images via multipart/form-data:
    - person_image: A photo of the person
    - garment_image: A photo of the garment to try on

    Returns the URL of the generated image showing the person wearing the garment.
    """
    # TODO: Add file validation (size, type)

    try:
        # Read uploaded files
        person_bytes = await person_image.read()
        garment_bytes = await garment_image.read()

        # Upload to S3 to get URLs (domain expects URLs, not bytes)
        # These serve as input audit trail and could be cleaned up later
        person_url = await storage.upload_image(
            person_bytes, f"uploads/person/{person_image.filename}"
        )
        garment_url = await storage.upload_image(
            garment_bytes, f"uploads/garment/{garment_image.filename}"
        )

        # Create domain request and process
        request = TryOnRequest(
            user_image_url=person_url,
            garment_image_url=garment_url,
            garment_type=garment_type,
        )

        result = await service.process_tryon(request)

        return TryOnResponse(
            request_id=result.request_id,
            status=result.status,
            result_image_url=result.result_image_url,
            error_message=result.error_message,
            processing_time_ms=result.processing_time_ms,
        )

    except DomainException as e:
        # Domain exceptions have user-safe messages
        raise HTTPException(status_code=400, detail=e.user_message) from e

    except Exception as e:
        # Unexpected errors - don't leak internal details
        raise HTTPException(
            status_code=500,
            detail="An unexpected error occurred. Please try again later.",
        ) from e


@app.get("/status/{request_id}", response_model=TryOnResponse)
async def get_status(
    request_id: UUID,
    service: TryOnService = Depends(get_tryon_service),
) -> TryOnResponse:
    """Get the status of a try-on request."""
    result = await service.get_status(request_id)

    if result is None:
        raise HTTPException(status_code=404, detail="Request not found")

    return TryOnResponse(
        request_id=result.request_id,
        status=result.status,
        result_image_url=result.result_image_url,
        error_message=result.error_message,
        processing_time_ms=result.processing_time_ms,
    )


# =============================================================================
# AWS Lambda Handler
# =============================================================================

handler = Mangum(app, api_gateway_base_path="/dev")
