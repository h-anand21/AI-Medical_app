"""Provider-independent Multimodal Vision AI adapter (Gemini Vision + local Ollama Qwen3-VL)."""

import asyncio
import base64
import json
from abc import ABC, abstractmethod
from typing import TypeVar

import httpx
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.logging import get_logger
from app.services.cloud_vision_service import (
    call_cloud_vision_ocr,
    parse_cloud_vision_to_extraction,
)

SchemaT = TypeVar("SchemaT", bound=BaseModel)
logger = get_logger("ai_medical.vision")


class ProviderNotConfiguredError(RuntimeError):
    """Raised when no real AI API key or local VLM server is configured."""


class ProviderExecutionError(RuntimeError):
    """Raised when an upstream Vision AI provider call fails or times out."""


class BaseVisionProvider(ABC):
    """Abstract interface allowing seamless switching between VLM backends."""

    provider_name: str
    model_name: str

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if credentials or local endpoint settings are present."""

    @abstractmethod
    async def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        schema: type[SchemaT],
    ) -> SchemaT:
        """Visually analyze an image and return a validated Pydantic model."""

    @abstractmethod
    async def generate_structured_text(
        self,
        prompt: str,
        schema: type[SchemaT],
    ) -> SchemaT:
        """Generate structured JSON text (e.g. grounded translation or Q&A)."""


class GeminiVisionProvider(BaseVisionProvider):
    """Google GenAI SDK provider for synthetic-document Vision AI prototyping."""

    provider_name = "gemini"
    _FALLBACK_MODELS = (
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-3.8-flash",
        "gemini-2.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-2.0-flash",
    )

    def __init__(self, settings: Settings) -> None:
        self._api_keys = settings.gemini_key_pool
        self.model_name = settings.vision_model
        self.last_used_provider = self.provider_name
        self.last_used_model = self.model_name
        self._timeout = float(settings.vision_timeout_seconds)

    def is_configured(self) -> bool:
        return bool(self._api_keys)

    def candidate_models(self) -> list[str]:
        """Ordered model candidates starting with configured model."""
        ordered = [self.model_name, *self._FALLBACK_MODELS]
        return list(dict.fromkeys(m for m in ordered if m))

    def _build_client(self, api_key: str, per_attempt_seconds: float = 25.0) -> genai.Client:
        per_attempt_ms = int(min(self._timeout, per_attempt_seconds) * 1000)
        return genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=per_attempt_ms),
        )

    async def _generate_validated_json(
        self,
        prompt: str,
        schema: type[SchemaT],
        image_part: types.Part | None = None,
    ) -> SchemaT:
        """Invoke Gemini across configured keys & fallback models cleanly without logging keys."""
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                "GEMINI_API_KEY is not set. Add your Google AI Studio key in backend/.env "
                "or enter a session backup key in Settings."
            )

        schema_json = json.dumps(schema.model_json_schema(), separators=(",", ":"))
        full_prompt = (
            f"{prompt}\n\n"
            f"Return strictly valid JSON (no markdown fences) matching this JSON Schema:\n"
            f"{schema_json}"
        )
        contents = [image_part, full_prompt] if image_part is not None else full_prompt

        last_exc: Exception | None = None
        last_auth_error = False

        for key_idx, api_key in enumerate(self._api_keys):
            client = self._build_client(api_key, per_attempt_seconds=25.0)
            for model_id in self.candidate_models():

                def _sync_call(active_model: str = model_id, active_client: genai.Client = client) -> str:
                    response = active_client.models.generate_content(
                        model=active_model,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            temperature=0.1,
                            response_mime_type="application/json",
                        ),
                    )
                    if not response.text:
                        raise ProviderExecutionError("Gemini returned an empty response.")
                    return response.text

                try:
                    raw_json = await asyncio.wait_for(
                        asyncio.to_thread(_sync_call),
                        timeout=self._timeout,
                    )
                    parsed = schema.model_validate_json(raw_json)
                    self.last_used_provider = self.provider_name
                    self.last_used_model = model_id
                    return parsed
                except genai_errors.APIError as exc:
                    last_exc = exc
                    status_code = getattr(exc, "code", None)
                    logger.warning(
                        "Gemini key#%d model %s returned APIError (%s)",
                        key_idx + 1,
                        model_id,
                        status_code,
                    )
                    if status_code in (401, 403, 429):
                        last_auth_error = status_code in (401, 403)
                        # On quota exhaustion or rejected key, rotate immediately to next backup key
                        if status_code in (401, 403) or key_idx < len(self._api_keys) - 1:
                            break
                        continue
                    if status_code in (404, 500, 503, 504):
                        continue
                    raise ProviderExecutionError(
                        f"Gemini request failed (HTTP {status_code})."
                    ) from exc
                except (asyncio.TimeoutError, TimeoutError, httpx.TimeoutException, httpx.TransportError) as exc:
                    last_exc = exc
                    logger.warning("Gemini model %s timed out (%s); trying fallback.", model_id, type(exc).__name__)
                    continue
                except ValidationError as exc:
                    last_exc = exc
                    logger.warning("Gemini model %s returned invalid JSON schema.", model_id)
                    continue
                except Exception as exc:
                    last_exc = exc
                    logger.warning("Gemini request failed on %s: %s", model_id, type(exc).__name__)
                    raise ProviderExecutionError(
                        f"Gemini Vision request failed: {type(exc).__name__}"
                    ) from exc

        if last_auth_error:
            raise ProviderExecutionError(
                "Gemini API key was rejected (HTTP 401/403). Check GEMINI_API_KEY or your backup key in Settings."
            )
        raise ProviderExecutionError(
            f"All configured Gemini keys/models were unavailable or quota-limited ({type(last_exc).__name__ if last_exc else 'Timeout'})."
        )

    async def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        schema: type[SchemaT],
    ) -> SchemaT:
        part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        return await self._generate_validated_json(prompt=prompt, schema=schema, image_part=part)

    async def generate_structured_text(
        self,
        prompt: str,
        schema: type[SchemaT],
    ) -> SchemaT:
        return await self._generate_validated_json(prompt=prompt, schema=schema)


class OllamaQwenVLProvider(BaseVisionProvider):
    """Local Ollama provider supporting Qwen3-VL vision-language models."""

    provider_name = "ollama"

    def __init__(self, settings: Settings) -> None:
        self._base_url = settings.ollama_base_url.rstrip("/")
        self.model_name = settings.ollama_model
        self._timeout = float(settings.vision_timeout_seconds)

    def is_configured(self) -> bool:
        return bool(self._base_url and self.model_name)

    async def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str,  # noqa: ARG002 - Ollama accepts raw base64 image payloads
        prompt: str,
        schema: type[SchemaT],
    ) -> SchemaT:
        encoded = base64.b64encode(image_bytes).decode("ascii")
        payload = {
            "model": self.model_name,
            "stream": False,
            "format": schema.model_json_schema(),
            "options": {"temperature": 0.1},
            "messages": [
                {
                    "role": "user",
                    "content": prompt,
                    "images": [encoded],
                }
            ],
        }
        return await self._post_chat(payload, schema)

    async def generate_structured_text(
        self,
        prompt: str,
        schema: type[SchemaT],
    ) -> SchemaT:
        payload = {
            "model": self.model_name,
            "stream": False,
            "format": schema.model_json_schema(),
            "options": {"temperature": 0.1},
            "messages": [{"role": "user", "content": prompt}],
        }
        return await self._post_chat(payload, schema)

    async def _post_chat(self, payload: dict, schema: type[SchemaT]) -> SchemaT:
        url = f"{self._base_url}/api/chat"
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(url, json=payload)
        except httpx.RequestError as exc:
            raise ProviderNotConfiguredError(
                f"Could not connect to local Ollama server at {self._base_url}. "
                f"Install Ollama and run `ollama pull {self.model_name}`."
            ) from exc

        if resp.status_code >= 400:
            raise ProviderExecutionError(
                f"Ollama returned HTTP {resp.status_code}."
            )

        data = resp.json()
        content = data.get("message", {}).get("content", "")
        if not content:
            raise ProviderExecutionError("Ollama returned an empty response.")
        return schema.model_validate_json(content)


class CloudVisionProvider(BaseVisionProvider):
    """Google Cloud Vision API (DOCUMENT_TEXT_DETECTION) provider with bounding boxes."""

    provider_name = "cloud_vision"

    def __init__(self, settings: Settings) -> None:
        self._api_key = settings.cloud_vision_api_key.strip()
        self.model_name = "google-cloud-vision-ocr"
        self.last_used_provider = self.provider_name
        self.last_used_model = self.model_name
        self._timeout = float(settings.vision_timeout_seconds)

    def is_configured(self) -> bool:
        return bool(self._api_key)

    async def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str,  # noqa: ARG002
        prompt: str,  # noqa: ARG002
        schema: type[SchemaT],
    ) -> SchemaT:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                "CLOUD_VISION_API_KEY is not set in backend/.env."
            )
        if schema.__name__ == "RereadPrescriptionPass":
            # Avoid charging a duplicate identical OCR unit for deterministic OCR
            return schema.model_validate(
                {
                    "medicines": [],
                    "notes": [
                        "Cloud Vision runs single-pass OCR; manually verify prescription doses and names."
                    ],
                }
            )
        try:
            vision_json = await call_cloud_vision_ocr(
                image_bytes=image_bytes,
                api_key=self._api_key,
                timeout=self._timeout,
            )
            extracted = parse_cloud_vision_to_extraction(vision_json, page_number=1)
            self.last_used_provider = self.provider_name
            self.last_used_model = self.model_name
            return schema.model_validate(extracted.model_dump())
        except httpx.HTTPStatusError as exc:
            status_code = exc.response.status_code
            logger.warning("Cloud Vision HTTP error: %s", status_code)
            raise ProviderExecutionError(
                f"Cloud Vision API returned HTTP {status_code}."
            ) from exc
        except httpx.RequestError as exc:
            raise ProviderExecutionError(
                f"Could not reach Cloud Vision API: {type(exc).__name__}"
            ) from exc
        except Exception as exc:
            logger.warning("Cloud Vision failed: %s", type(exc).__name__)
            raise ProviderExecutionError(
                f"Cloud Vision request failed: {type(exc).__name__}"
            ) from exc

    async def generate_structured_text(
        self,
        prompt: str,  # noqa: ARG002
        schema: type[SchemaT],  # noqa: ARG002
    ) -> SchemaT:
        raise ProviderExecutionError(
            "Cloud Vision API extracts document text/coordinates only; "
            "use Gemini or Ollama for AI chat/translation."
        )


class AutoHybridVisionProvider(BaseVisionProvider):
    """Smart provider: tries Gemini first, automatically shifts to Cloud Vision OCR if needed."""

    provider_name = "auto"

    def __init__(self, settings: Settings) -> None:
        self._gemini = GeminiVisionProvider(settings)
        self._cloud_vision = CloudVisionProvider(settings)
        self._ollama = OllamaQwenVLProvider(settings)
        self.model_name = (
            settings.vision_model
            if self._gemini.is_configured()
            else ("google-cloud-vision-ocr" if self._cloud_vision.is_configured() else settings.vision_model)
        )
        self.last_used_provider = self.provider_name
        self.last_used_model = self.model_name

    def is_configured(self) -> bool:
        return self._gemini.is_configured() or self._cloud_vision.is_configured()

    async def analyze_image(
        self,
        image_bytes: bytes,
        mime_type: str,
        prompt: str,
        schema: type[SchemaT],
    ) -> SchemaT:
        if self._gemini.is_configured():
            try:
                res = await self._gemini.analyze_image(image_bytes, mime_type, prompt, schema)
                self.last_used_provider = "gemini"
                self.last_used_model = self._gemini.last_used_model
                return res
            except (ProviderExecutionError, ProviderNotConfiguredError) as exc:
                logger.warning("Auto-fallback from Gemini to Cloud Vision (%s)", type(exc).__name__)
                if not self._cloud_vision.is_configured():
                    raise

        if self._cloud_vision.is_configured():
            res = await self._cloud_vision.analyze_image(image_bytes, mime_type, prompt, schema)
            self.last_used_provider = "cloud_vision"
            self.last_used_model = self._cloud_vision.model_name
            return res

        raise ProviderNotConfiguredError(
            "Neither GEMINI_API_KEY nor CLOUD_VISION_API_KEY is configured in backend/.env."
        )

    async def generate_structured_text(
        self,
        prompt: str,
        schema: type[SchemaT],
    ) -> SchemaT:
        if self._gemini.is_configured():
            res = await self._gemini.generate_structured_text(prompt, schema)
            self.last_used_provider = "gemini"
            self.last_used_model = self._gemini.last_used_model
            return res
        raise ProviderExecutionError(
            "Gemini LLM is unavailable for text generation right now."
        )


def get_vision_provider(
    settings: Settings,
    override: str | None = None,
) -> BaseVisionProvider:
    """Instantiate the active or requested Vision AI provider adapter."""
    selected = (override or settings.vision_provider or "auto").strip().lower()
    mapping = {
        "auto": AutoHybridVisionProvider,
        "gemini": GeminiVisionProvider,
        "cloud_vision": CloudVisionProvider,
        "ollama": OllamaQwenVLProvider,
    }
    factory = mapping.get(selected, AutoHybridVisionProvider)
    return factory(settings)
