"""AI Provider port - interface for image generation services."""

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
        """Generate a virtual try-on image.

        Args:
            person_image: Raw bytes of the person's photo
            garment_image: Raw bytes of the garment image
            garment_type: Type of garment (top, bottom, dress, etc.)

        Returns:
            GenerationResult with the generated image

        Raises:
            GenerationError: If image generation fails
        """
        ...
