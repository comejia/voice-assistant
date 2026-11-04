import os
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from mcp import ClientSessionGroup, StdioServerParameters, types
from mcp.types import Implementation

from voice_assistant.llm import Tool

# Sandbox por defecto del servidor de filesystem: una carpeta dedicada bajo el home,
# acotada y predecible (no depende del cwd). ``MCP_FILESYSTEM_DIR`` la sobreescribe.
_DEFAULT_WORKSPACE = Path.home() / ".voice-assistant" / "workspace"


def _server_params() -> list[StdioServerParameters]:
    """Resuelve los servidores MCP a conectar.

    Hoy expone solo el de filesystem, acotado a ``MCP_FILESYSTEM_DIR`` o a la sandbox por
    defecto (``~/.voice-assistant/workspace``, que se crea si no existe). El directorio es
    la frontera de seguridad del servidor: el modelo solo lee y escribe dentro de él.
    Requiere Node.js instalado (se lanza con ``npx``). Sumar más servidores es agregar más
    entradas a la lista que devuelve esta función.

    Returns:
        Parámetros de lanzamiento de cada servidor MCP vía stdio.
    """
    fs_dir = Path(os.getenv("MCP_FILESYSTEM_DIR") or _DEFAULT_WORKSPACE)
    fs_dir.mkdir(parents=True, exist_ok=True)

    return [
        StdioServerParameters(
            command="npx",
            args=["-y", "@modelcontextprotocol/server-filesystem", str(fs_dir)],
        )
    ]


def _prefix_name(name: str, server: Implementation) -> str:
    """Prefija el nombre de una herramienta con el de su servidor.

    Hook que ``ClientSessionGroup`` aplica al agregar las herramientas de cada servidor.
    Evita que dos servidores con una herramienta homónima colisionen: sin el prefijo, el
    grupo lanza un error ante el nombre duplicado.

    Args:
        name: Nombre original de la herramienta en su servidor.
        server: Identificación del servidor que la expone.

    Returns:
        Nombre prefijado con el del servidor (``<servidor>_<herramienta>``).
    """
    return f"{server.name}_{name}"


@asynccontextmanager
async def mcp_session_group() -> AsyncIterator[ClientSessionGroup]:
    """Abre un ``ClientSessionGroup`` con todos los servidores MCP conectados.

    Es un context manager async: dentro del ``async with`` las sesiones están vivas y
    pueden mapearse con :func:`mcp_tools`; al salir, el grupo cierra todas las conexiones.
    Representa la pieza con ciclo de vida de la capa MCP (análoga a los ``mcp_servers`` de
    otros frameworks de agentes); su dueño es el loop principal en ``app.py``.

    Yields:
        Grupo con todos los servidores ya conectados.
    """
    async with ClientSessionGroup(component_name_hook=_prefix_name) as group:
        for params in _server_params():
            await group.connect_to_server(params)
        yield group


def mcp_tools(group: ClientSessionGroup) -> Sequence[Tool]:
    """Mapea las herramientas de un grupo MCP ya conectado a objetos ``Tool`` del proyecto.

    El ``run`` de cada ``Tool`` delega en ``group.call_tool``, que rutea la llamada al
    servidor correcto. El default ``name=name`` del lambda captura el nombre por valor; sin
    él, el lambda capturaría la variable del bucle y todas las herramientas invocarían la
    última.

    Args:
        group: Grupo MCP con los servidores ya conectados, obtenido de
            :func:`mcp_session_group`.

    Returns:
        Herramientas de todos los servidores como objetos ``Tool``.
    """
    return [
        Tool(
            name=name,
            description=tool.description or "",
            parameters=tool.input_schema,
            run=lambda name=name, **kwargs: _call(group, name, kwargs),
        )
        for name, tool in group.tools.items()
    ]


async def _call(group: ClientSessionGroup, name: str, arguments: dict[str, Any]) -> str:
    """Ejecuta una herramienta del grupo y devuelve su resultado como texto.

    Concatena el texto de los bloques ``TextContent`` del resultado, que es suficiente para
    herramientas de texto como las del filesystem; las que devuelvan imágenes o binarios
    necesitarían un tratamiento aparte.

    Args:
        group: Grupo MCP que rutea la llamada al servidor correcto.
        name: Nombre (ya prefijado) de la herramienta a ejecutar.
        arguments: Argumentos de la herramienta, parseados a diccionario.

    Returns:
        Texto concatenado de los bloques de resultado de la herramienta.
    """
    result = await group.call_tool(name, arguments)
    return "\n".join(c.text for c in result.content if isinstance(c, types.TextContent))
