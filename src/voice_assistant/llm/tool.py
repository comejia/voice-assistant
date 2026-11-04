from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ToolCall:
    """Pedido del modelo para ejecutar una herramienta, independiente del proveedor.

    Lo produce el ``LLMProvider`` al traducir la respuesta del modelo.

    Attributes:
        id: Identificador que correlaciona este pedido con el ``Message`` de resultado.
        name: Nombre de la herramienta a ejecutar.
        arguments: Argumentos ya parseados a ``dict`` (el SDK los entrega como JSON).
    """

    id: str
    name: str
    arguments: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Tool:
    """Herramienta que el agente ofrece al modelo y sabe ejecutar.

    Attributes:
        name: Identificador único de la herramienta.
        description: Qué hace, en lenguaje natural; el modelo decide cuándo usarla.
        parameters: Esquema JSON Schema de los argumentos que acepta.
        run: Función que recibe los argumentos parseados y devuelve el resultado como
            texto (lo que se reinyecta al modelo). Es una corrutina: tanto las
            herramientas locales como las de MCP se ejecutan con ``await`` en el agente.
    """

    name: str
    description: str
    parameters: dict[str, Any]
    run: Callable[..., Awaitable[str]]
