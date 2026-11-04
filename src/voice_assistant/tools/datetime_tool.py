from datetime import datetime
from json import dumps

from voice_assistant.llm import Tool

_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")


def _fecha_y_hora() -> dict[str, str]:
    now = datetime.now().astimezone()
    return {
        "fecha": now.strftime("%Y-%m-%d"),
        "hora": now.strftime("%H:%M"),
        "dia_semana": _DIAS[now.weekday()],
    }


async def _fecha_y_hora_json() -> str:
    # Es async, aunque no espere nada, para cumplir el contrato ``Tool.run``, común a las
    # herramientas locales y a las de MCP (estas sí hacen E/S y necesitan ``await``).
    return dumps(_fecha_y_hora())


def datetime_tool() -> Tool:
    """Construye la herramienta de fecha y hora local para registrar en el agente."""
    return Tool(
        name="fecha_y_hora",
        description="Devuelve la fecha, la hora y el día de la semana actuales.",
        parameters={"type": "object", "properties": {}},
        run=_fecha_y_hora_json,
    )
