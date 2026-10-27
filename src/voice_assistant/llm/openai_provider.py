import json
import logging
from collections.abc import Sequence
from typing import Any

from openai import OpenAI

from .llm_config import LLMConfig
from .llm_provider import LLMProvider
from .llm_response import LLMResponse
from .message import Message, Role
from .tool import Tool, ToolCall

logger = logging.getLogger(__name__)


class OpenAIProvider(LLMProvider):
    """Proveedor para APIs compatibles con OpenAI.

    Como el protocolo de chat de OpenAI es un estándar de facto, el mismo cliente sirve
    para OpenAI, servidores locales (Ollama) y otros proveedores (Groq, DeepSeek, ...);
    solo cambian ``base_url``, ``api_key`` y ``model`` en la config.
    """

    def __init__(self, config: LLMConfig):
        self.config = config
        self._client = OpenAI(api_key=config.api_key, base_url=config.base_url)
        logger.debug(
            "OpenAIProvider inicializado: model=%s base_url=%s",
            config.model,
            config.base_url or "<default OpenAI>",
        )

    def chat(self, messages: Sequence[Message], tools: Sequence[Tool] = ()) -> LLMResponse:
        payload = [self._to_payload(message) for message in messages]

        extra: dict[str, Any] = {}
        if tools:
            extra["tools"] = [self._tool_schema(tool) for tool in tools]

        completion = self._client.chat.completions.create(
            model=self.config.model,
            messages=payload,  # type: ignore[arg-type]
            temperature=self.config.temperature,
            **extra,
        )
        message = completion.choices[0].message
        # El SDK devuelve content=None cuando no hay texto (p. ej. solo tool calls).
        content = message.content or ""
        tool_calls = tuple(self._to_tool_call(call) for call in (message.tool_calls or []))

        logger.debug("Respuesta del modelo: content=%r tool_calls=%d", content, len(tool_calls))
        return LLMResponse(content=content, tool_calls=tool_calls)

    def _to_payload(self, message: Message) -> dict[str, Any]:
        """Traduce un ``Message`` propio al diccionario que espera el SDK de OpenAI.

        Args:
            message: Mensaje de la conversación a traducir.

        Returns:
            Diccionario con las claves que acepta ``chat.completions.create``.
        """
        payload: dict[str, Any] = {"role": message.role.value, "content": message.content}

        if message.role is Role.TOOL:
            payload["tool_call_id"] = message.tool_call_id
            payload["name"] = message.name

        if message.tool_calls:
            payload["tool_calls"] = [
                {
                    "id": call.id,
                    "type": "function",
                    "function": {"name": call.name, "arguments": json.dumps(call.arguments)},
                }
                for call in message.tool_calls
            ]

        return payload

    def _tool_schema(self, tool: Tool) -> dict[str, Any]:
        """Describe una herramienta en el formato ``function`` que espera OpenAI.

        El modelo recibe esta descripción para decidir cuándo y con qué argumentos
        invocar la herramienta; el callable ``run`` no se envía, solo su contrato.

        Args:
            tool: Herramienta a describir.

        Returns:
            Diccionario con el esquema de la herramienta para el campo ``tools``.
        """
        return {
            "type": "function",
            "function": {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
            },
        }

    def _to_tool_call(self, call: Any) -> ToolCall:
        """Traduce un tool call del SDK a un ``ToolCall`` propio.

        El SDK entrega los argumentos como una cadena JSON; acá se parsean a ``dict``
        para que el agente los pase directamente a la herramienta. Una cadena vacía (el
        modelo no envió argumentos) se normaliza a un diccionario vacío.

        Args:
            call: Tool call tal como lo devuelve el SDK de OpenAI.

        Returns:
            ``ToolCall`` con los argumentos ya parseados.
        """
        arguments = json.loads(call.function.arguments) if call.function.arguments else {}
        return ToolCall(id=call.id, name=call.function.name, arguments=arguments)
