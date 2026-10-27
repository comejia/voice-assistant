from voice_assistant.llm import Tool

from .datetime_tool import datetime_tool


def local_tools() -> list[Tool]:
    """Punto único donde se registran las herramientas propias; MCP se sumará aparte."""
    return [datetime_tool()]


__all__ = ["local_tools"]
