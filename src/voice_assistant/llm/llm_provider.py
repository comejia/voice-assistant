from abc import ABC, abstractmethod
from collections.abc import Sequence

from .llm_response import LLMResponse
from .message import Message
from .tool import Tool


class LLMProvider(ABC):
    """Acceso a un modelo de lenguaje, independiente del SDK.

    Abstrae el proveedor concreto (OpenAI, Ollama, Groq, ...) detrás de una interfaz
    común. No guarda estado de la conversación: recibe el historial completo en cada
    llamada; mantenerlo es responsabilidad del agente.
    """

    @abstractmethod
    def chat(self, messages: Sequence[Message], tools: Sequence[Tool] = ()) -> LLMResponse:
        """Envía la conversación (en orden cronológico) y devuelve la respuesta.

        Si ``tools`` no está vacío, se ofrecen al modelo; la respuesta puede traer
        ``tool_calls`` en vez de (o además de) texto. El proveedor solo transporta las
        herramientas: decidir cuáles ofrecer y ejecutarlas es responsabilidad del agente.
        """
        ...
