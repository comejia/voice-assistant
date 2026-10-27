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


def datetime_tool() -> Tool:
    """Construye la herramienta de fecha y hora local para registrar en el agente."""
    return Tool(
        name="fecha_y_hora",
        description="Devuelve la fecha, la hora y el día de la semana actuales.",
        parameters={"type": "object", "properties": {}},
        run=lambda: dumps(_fecha_y_hora()),
    )
