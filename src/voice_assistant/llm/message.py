from dataclasses import dataclass, field
from enum import Enum

from .tool import ToolCall


class Role(str, Enum):
    """Rol de un mensaje en la conversación.

    Los valores coinciden con los del protocolo de chat de OpenAI, de modo que una
    implementación compatible los mapee sin traducción.
    """

    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    TOOL = "tool"


@dataclass(frozen=True)
class Message:
    """Un mensaje de la conversación, independiente del proveedor.

    El agente los agrupa en una lista y cada ``LLMProvider`` la traduce al formato
    de su SDK.

    Attributes:
        role: Quién emite el mensaje.
        content: Texto del mensaje. Vacío en un mensaje ``assistant`` que solo pide
            herramientas.
        tool_calls: Herramientas que el ``assistant`` pidió ejecutar. Se reinyecta tal
            cual para que el modelo recuerde su propio pedido.
        tool_call_id: En un mensaje ``tool``, correlaciona el resultado con el
            ``ToolCall`` que lo originó.
        name: En un mensaje ``tool``, nombre de la herramienta que produjo el resultado.
    """

    role: Role
    content: str = ""
    tool_calls: tuple[ToolCall, ...] = field(default_factory=tuple)
    tool_call_id: str | None = None
    name: str | None = None
