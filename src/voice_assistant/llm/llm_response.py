from dataclasses import dataclass, field

from .tool import ToolCall


@dataclass(frozen=True)
class LLMResponse:
    """Respuesta de un ``LLMProvider`` a una petición de chat, independiente del proveedor.

    Attributes:
        content: Texto generado. Vacío cuando el modelo solo pide herramientas.
        tool_calls: Herramientas que el modelo pide ejecutar antes de responder. Vacío
            si respondió directamente con texto.
    """

    content: str = ""
    tool_calls: tuple[ToolCall, ...] = field(default_factory=tuple)
