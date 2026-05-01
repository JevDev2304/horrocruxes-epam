from google import genai
from google.genai import types
from langfuse import Langfuse, observe, get_client as langfuse_get_client

from src.domain.ports import LLMPort
from src.config import ORCHESTRATOR_MODEL

# Initialize singleton so get_client() shares the same OTel context as @observe
_langfuse = Langfuse()


class GeminiLLMAdapter(LLMPort):
    """Secondary adapter: wraps Google Gemini SDK (google-genai) to implement LLMPort."""

    def __init__(self, default_model: str = ORCHESTRATOR_MODEL) -> None:
        self._client = genai.Client()
        self._default_model = default_model

    @observe(as_type="generation")
    def chat(
        self,
        system: str,
        user: str,
        model: str | None = None,
        temperature: float = 0.0,
    ) -> str:
        used_model = model or self._default_model
        langfuse_get_client().update_current_generation(
            model=used_model,
            input=user,
            metadata={"system": system, "temperature": temperature},
        )
        response = self._client.models.generate_content(
            model=used_model,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                temperature=temperature,
            ),
        )
        usage = response.usage_metadata
        langfuse_get_client().update_current_generation(
            output=response.text,
            usage_details={
                "input": usage.prompt_token_count,
                "output": usage.candidates_token_count,
                "total": usage.total_token_count,
            },
        )
        return response.text
