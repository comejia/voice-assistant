from voice_assistant.llm import Tool

from .datetime_tool import datetime_tool
from .mcp_tools import mcp_session_group, mcp_tools


def local_tools() -> list[Tool]:
    """Punto único donde se registran las herramientas propias; las de MCP van aparte.

    Las herramientas de servidores MCP se resuelven en runtime con :func:`mcp_session_group`
    y :func:`mcp_tools`, porque dependen de una conexión con ciclo de vida.
    """
    return [datetime_tool()]


__all__ = ["local_tools", "mcp_session_group", "mcp_tools"]
