import anthropic

from domain.ports import LLMPort
from config import ORCHESTRATOR_MODEL


class AnthropicLLMAdapter(LLMPort):
    """Secondary adapter: wraps Anthropic SDK to implement LLMPort."""

    def __init__(self, default_model: str = ORCHESTRATOR_MODEL) -> None:
        self._client = anthropic.Anthropic()
        self._default_model = default_model

    def chat(
        self,
        system: str,
        user: str,
        model: str | None = None,
        temperature: float = 0.0,
    ) -> str:
        response = self._client.messages.create(
            model=model or self._default_model,
            max_tokens=2048,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return response.content[0].text
