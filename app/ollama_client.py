import requests

from .config import Config


class OllamaError(RuntimeError):
    pass


def _url(path: str) -> str:
    return f"{Config.OLLAMA_BASE_URL.rstrip('/')}{path}"


def _body_preview(resp: requests.Response, max_len: int = 300) -> str:
    text = (resp.text or "").strip().replace("\n", " ")
    if len(text) > max_len:
        return text[:max_len] + "..."
    return text


def list_models(timeout_s: float = 5.0) -> list[str]:
    """Return the list of available Ollama models."""
    try:
        response = requests.get(_url("/api/tags"), timeout=timeout_s)
        response.raise_for_status()
        data = response.json()

        models = []
        for item in data.get("models", []) or []:
            name = item.get("name")
            if isinstance(name, str) and name.strip():
                models.append(name.strip())

        models = sorted(set(models))

        if models:
            return models

        if Config.OLLAMA_DEFAULT_MODEL:
            return [Config.OLLAMA_DEFAULT_MODEL]

        return []

    except requests.RequestException as exc:
        if Config.OLLAMA_DEFAULT_MODEL:
            return [Config.OLLAMA_DEFAULT_MODEL]
        raise OllamaError("Could not fetch Ollama model list.") from exc


def generate_chat(
    model: str,
    system_prompt: str,
    user_message: str,
    history: list[dict[str, str]] | None = None,
    timeout_s: float = 60.0,
) -> str:
    """Generate a chat response using Ollama /api/chat."""
    chosen_model = model or Config.OLLAMA_DEFAULT_MODEL

    if not chosen_model:
        raise OllamaError("No Ollama model configured.")

    messages: list[dict[str, str]] = []

    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})

    for item in history or []:
        role = item.get("role")
        content = item.get("content")
        if role in {"user", "assistant", "system"} and isinstance(content, str) and content.strip():
            messages.append({"role": role, "content": content.strip()})

    messages.append({"role": "user", "content": user_message.strip()})

    payload = {
        "model": chosen_model,
        "messages": messages,
        "stream": False,
    }

    try:
        response = requests.post(_url("/api/chat"), json=payload, timeout=timeout_s)

        if not response.ok:
            raise OllamaError(
                f"Ollama request failed ({response.status_code}): {_body_preview(response)}"
            )

        data = response.json()

        message = data.get("message") or {}
        content = message.get("content")

        if isinstance(content, str) and content.strip():
            return content.strip()

        fallback = data.get("response")
        if isinstance(fallback, str) and fallback.strip():
            return fallback.strip()

        raise OllamaError("Ollama returned an empty response.")

    except requests.RequestException as exc:
        raise OllamaError("Could not connect to Ollama.") from exc