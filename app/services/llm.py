"""The AI text model used by features 4 and 5 (lecture report, homework review).

Design (Strategy pattern again): the features talk to an `LLMClient`, not to OpenAI.
- `OpenAIClient` calls the OpenAI API (key in the OPENAI_API_KEY environment variable,
  usually set in the git-ignored .env file).
- `NoLLM` is used when there is no key: the features still work and show everything
  we compute ourselves; only the AI-written parts are missing.
- Tests use a fake client, so they never call the internet or cost money.

Safety: student files and transcripts are DATA, not instructions. Every prompt says so,
and the model must answer in JSON that we check before showing anything.
"""
import json
from abc import ABC, abstractmethod


class LLMUnavailable(RuntimeError):
    """No AI model is configured, or the call failed. The message is safe to show."""


class LLMClient(ABC):
    name = "AI"

    @abstractmethod
    def complete_json(self, system: str, user: str) -> dict:
        """Send the prompt; return the model's answer parsed as a JSON object."""


class NoLLM(LLMClient):
    name = "none"

    def complete_json(self, system: str, user: str) -> dict:
        raise LLMUnavailable("AI text is off: add OPENAI_API_KEY to the .env file (see README).")


class OpenAIClient(LLMClient):
    def __init__(self, api_key: str, model: str, timeout_seconds: float = 90):
        from openai import OpenAI  # imported here so the app runs even without the package
        self._client = OpenAI(api_key=api_key, timeout=timeout_seconds, max_retries=2)
        self.model = model
        self.name = f"OpenAI {model}"

    def complete_json(self, system: str, user: str) -> dict:
        import openai
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=[{"role": "system", "content": system},
                          {"role": "user", "content": user}],
                response_format={"type": "json_object"},
            )
        except openai.AuthenticationError:
            raise LLMUnavailable("The OpenAI key was refused. Check OPENAI_API_KEY.") from None
        except openai.RateLimitError:
            raise LLMUnavailable("OpenAI says the account is out of credit or too busy.") from None
        except openai.NotFoundError:
            raise LLMUnavailable(f"The model '{self.model}' is not available for this key "
                                 "(change OPENAI_MODEL).") from None
        except openai.OpenAIError as e:
            raise LLMUnavailable(f"The AI service failed: {type(e).__name__}.") from None
        text = response.choices[0].message.content or ""
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            raise LLMUnavailable("The AI answer was not valid JSON. Try again.") from None
        if not isinstance(data, dict):
            raise LLMUnavailable("The AI answer had an unexpected shape. Try again.")
        return data


def make_llm(api_key: str | None, model: str) -> LLMClient:
    return OpenAIClient(api_key, model) if api_key else NoLLM()


# ----- small helpers to read the model's JSON defensively --------------------
def text_list(value, limit: int, max_len: int = 400) -> list[str]:
    """A list of short strings, whatever the model actually returned."""
    if not isinstance(value, list):
        return []
    out = []
    for item in value[:limit]:
        if isinstance(item, dict):
            item = " — ".join(str(v) for v in item.values() if v)
        text = str(item).strip()
        if text:
            out.append(text[:max_len])
    return out


def text(value, max_len: int = 1500) -> str:
    return str(value).strip()[:max_len] if value else ""


def dict_list(value, limit: int) -> list[dict]:
    """The objects of a list, whatever the model actually returned (None, a string, a dict...)."""
    if not isinstance(value, list):
        return []
    return [item for item in value[:limit] if isinstance(item, dict)]
