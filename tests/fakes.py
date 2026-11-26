"""Stand-ins for the AI and GitHub, so tests are fast, free and offline."""
from app.services.llm import LLMClient, LLMUnavailable


class FakeLLM(LLMClient):
    name = "fake model"

    def __init__(self, answer: dict | None = None, fail: bool = False):
        self.answer = answer or {}
        self.fail = fail
        self.calls = []   # (system, user) prompts, to check what was sent

    def complete_json(self, system: str, user: str) -> dict:
        self.calls.append((system, user))
        if self.fail:
            raise LLMUnavailable("The AI service failed: APIConnectionError.")
        return self.answer
