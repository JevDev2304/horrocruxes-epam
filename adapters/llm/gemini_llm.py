from google import genai
from google.genai import types

from domain.ports import LLMPort
from config import ORCHESTRATOR_MODEL


class GeminiLLMAdapter(LLMPort):
    """Secondary adapter: wraps Google Gemini SDK (google-genai) to implement LLMPort."""

    def __init__(self, default_model: str = ORCHESTRATOR_MODEL) -> None:
        self._client = genai.Client()
        self._default_model = default_model

    def chat(
        self,
        system: str,
        user: str,
        model: str | None = None,
        temperature: float = 0.0,
    ) -> str:
        response = self._client.models.generate_content(
            model=model or self._default_model,
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                temperature=temperature,
            ),
        )
        return response.text
