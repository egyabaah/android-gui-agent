"""Model transports behind one contract: complete(messages, schema, image, metadata) -> raw JSON text.

Every transport sends exactly one request per call: no hidden retry, no fallback model.
"""

from .http import ProviderResponseError
from .ollama_native import OllamaNative
from .openai_chat import OpenAIChat
from .openai_responses import OpenAIResponses

__all__ = ["OllamaNative", "OpenAIChat", "OpenAIResponses", "ProviderResponseError"]
