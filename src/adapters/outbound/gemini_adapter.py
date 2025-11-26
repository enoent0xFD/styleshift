"""Gemini AI adapter - implements AIProviderPort using OpenRouter."""

import base64
import logging
import time

import httpx

from src.ports.outbound.ai_provider import AIProviderPort, GenerationResult

logger = logging.getLogger(__name__)

OPENROUTER_API_URL = "https://openrouter.ai/api/v1/chat/completions"


class GeminiAdapter(AIProviderPort):
    """AI Provider implementation using Google Gemini via OpenRouter.

    Uses Gemini's multimodal capabilities to generate virtual try-on images
    by combining a person photo with a garment image.

    OpenRouter provides a unified API for multiple AI providers,
    making it easy to switch models or add fallbacks later.
    """

    MODEL_ID = "google/gemini-2.5-flash-image-preview"

    def __init__(self, api_key: str) -> None:
        """Initialize OpenRouter client.

        Args:
            api_key: OpenRouter API key (from https://openrouter.ai/settings/keys)
        """
        self._api_key = api_key

    async def generate_tryon_image(
        self,
        person_image: bytes,
        garment_image: bytes,
        garment_type: str,
    ) -> GenerationResult:
        """Generate virtual try-on image using Gemini via OpenRouter.

        Sends a multimodal prompt with both images and requests
        an image showing the person wearing the garment.
        """
        start_time = time.perf_counter()

        # Encode images as base64 data URLs
        person_b64 = base64.b64encode(person_image).decode("utf-8")
        garment_b64 = base64.b64encode(garment_image).decode("utf-8")

        # Build multimodal message content
        content = [
            {"type": "text", "text": self._build_prompt(garment_type)},
            {"type": "text", "text": "Person photo:"},
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{person_b64}"},
            },
            {"type": "text", "text": f"Garment ({garment_type}):"},
            {
                "type": "image_url",
                "image_url": {"url": f"data:image/jpeg;base64,{garment_b64}"},
            },
        ]

        # Build request payload
        # Note: modalities parameter is required for Gemini to output images
        # See: https://openrouter.ai/docs/features/multimodal/image-generation
        payload = {
            "model": self.MODEL_ID,
            "messages": [{"role": "user", "content": content}],
            "modalities": ["text", "image"],
        }

        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        # Make HTTP request to OpenRouter API
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                OPENROUTER_API_URL,
                headers=headers,
                json=payload,
            )
            response.raise_for_status()
            result = response.json()

        # Extract the generated image from response
        image_data = self._extract_image_from_response(result)

        elapsed_ms = int((time.perf_counter() - start_time) * 1000)

        return GenerationResult(
            image_data=image_data,
            model_used=self.MODEL_ID,
            generation_time_ms=elapsed_ms,
        )

    def _build_prompt(self, garment_type: str) -> str:
        """Build the generation prompt based on garment type."""
        return f"""You are a virtual try-on assistant. Generate a realistic image
showing the person in the first photo wearing the {garment_type} from the second photo.

Requirements:
- Keep the person's face, body proportions, and pose exactly as in the original
- Apply the garment naturally, with proper fit and draping
- Maintain realistic lighting and shadows
- Preserve the background from the person's photo
- The garment should look like it's actually being worn, not pasted on

Generate only the final image, no text."""

    def _extract_image_from_response(self, result: dict) -> bytes:
        """Extract image bytes from OpenRouter API response.

        OpenRouter returns images in the message.images array as base64 data URLs.
        See: https://openrouter.ai/docs/features/multimodal/image-generation

        Response format:
        {
            "choices": [{
                "message": {
                    "images": [{
                        "type": "image_url",
                        "image_url": {"url": "data:image/png;base64,..."}
                    }]
                }
            }]
        }
        """
        try:
            message = result["choices"][0]["message"]
        except (KeyError, IndexError) as e:
            raise ValueError(f"Invalid response structure: {e}. Response: {result}")

        # Check for images array (OpenRouter format)
        images = message.get("images", [])
        if images:
            for image in images:
                image_url = image.get("image_url", {}).get("url", "")
                if image_url.startswith("data:"):
                    # Extract base64 from data URL: "data:image/png;base64,..."
                    b64_data = image_url.split(",", 1)[1]
                    return base64.b64decode(b64_data)

            raise ValueError(
                f"Images array present but no valid data URL found. "
                f"Images: {images}"
            )

        # Fallback: check content for image data (older formats)
        content = message.get("content", "")

        # If content is a list, look for image parts
        if isinstance(content, list):
            for part in content:
                if isinstance(part, dict):
                    # Format: {"type": "image_url", "image_url": {"url": "data:..."}}
                    if part.get("type") == "image_url":
                        url = part.get("image_url", {}).get("url", "")
                        if url.startswith("data:"):
                            b64_data = url.split(",", 1)[1]
                            return base64.b64decode(b64_data)

                    # Format: inline_data with data field
                    inline_data = part.get("inline_data", {})
                    if inline_data.get("data"):
                        return base64.b64decode(inline_data["data"])

        # If content is a string, try to decode as base64
        if isinstance(content, str) and content:
            try:
                decoded = base64.b64decode(content)
                if len(decoded) > 100:
                    return decoded
            except Exception:
                pass

        # No image found - provide detailed error
        raise ValueError(
            f"No image found in response. "
            f"Message keys: {list(message.keys())}, "
            f"Content type: {type(content).__name__}, "
            f"Content preview: {str(content)[:300]}"
        )
