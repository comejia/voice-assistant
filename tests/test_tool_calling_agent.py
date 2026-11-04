from collections.abc import Sequence
from unittest.mock import patch

from voice_assistant.agent import AgentConfig, ToolCallingAgent
from voice_assistant.llm import LLMProvider, LLMResponse, Message, Role, Tool, ToolCall

_AGENT = "voice_assistant.agent.tool_calling_agent"


class ScriptedLLM(LLMProvider):
    """LLMProvider de prueba que devuelve respuestas de una cola predefinida.

    Guarda las conversaciones recibidas en ``calls`` para inspeccionar qué reinyecta el
    agente tras ejecutar herramientas.
    """

    def __init__(self, responses: list[LLMResponse]):
        self._responses = responses
        self.calls: list[list[Message]] = []

    def chat(self, messages: Sequence[Message], tools: Sequence[Tool] = ()) -> LLMResponse:
        self.calls.append(list(messages))
        return self._responses.pop(0)


def make_tool(name: str = "mi_tool", result: str = "resultado") -> tuple[Tool, list[dict]]:
    """Crea una tool que registra con qué argumentos la llamaron."""
    invocaciones: list[dict] = []

    async def run(**kwargs: object) -> str:
        invocaciones.append(kwargs)
        return result

    tool = Tool(
        name=name,
        description="Tool de prueba.",
        parameters={"type": "object", "properties": {}},
        run=run,
    )
    return tool, invocaciones


async def test_run_ejecuta_la_tool_y_reinyecta_el_resultado():
    llm = ScriptedLLM(
        [
            LLMResponse(tool_calls=(ToolCall(id="c1", name="mi_tool", arguments={}),)),
            LLMResponse(content="son las diez"),
        ]
    )
    tool, invocaciones = make_tool(result="10:00")
    agent = ToolCallingAgent(llm, [tool], AgentConfig(system_prompt="sos deby"))

    assert await agent.run("qué hora es") == "son las diez"
    assert invocaciones == [{}]  # la tool se ejecutó una vez, sin argumentos
    # La segunda llamada al modelo incluye el resultado de la tool.
    segunda = llm.calls[1]
    assert segunda[-1] == Message(
        role=Role.TOOL, content="10:00", tool_call_id="c1", name="mi_tool"
    )


async def test_run_informa_al_modelo_si_la_tool_no_existe():
    llm = ScriptedLLM(
        [
            LLMResponse(tool_calls=(ToolCall(id="c1", name="desconocida", arguments={}),)),
            LLMResponse(content="no pude"),
        ]
    )
    tool, invocaciones = make_tool()
    agent = ToolCallingAgent(llm, [tool], AgentConfig(system_prompt="sos deby"))

    assert await agent.run("algo") == "no pude"
    assert invocaciones == []  # la tool real nunca se ejecutó
    # El resultado reinyectado nombra la tool inexistente para que el modelo reaccione.
    assert "desconocida" in llm.calls[1][-1].content


async def test_run_informa_al_modelo_si_la_tool_falla():
    async def run_que_falla(**kwargs: object) -> str:
        raise ValueError("boom")

    tool = Tool(
        name="rota",
        description="Falla siempre.",
        parameters={"type": "object", "properties": {}},
        run=run_que_falla,
    )
    llm = ScriptedLLM(
        [
            LLMResponse(tool_calls=(ToolCall(id="c1", name="rota", arguments={}),)),
            LLMResponse(content="hubo un error"),
        ]
    )
    agent = ToolCallingAgent(llm, [tool], AgentConfig(system_prompt="sos deby"))

    assert await agent.run("usá la tool") == "hubo un error"
    # El error de la tool se reinyecta como texto, no se propaga como excepción.
    assert "boom" in llm.calls[1][-1].content


async def test_run_corta_al_alcanzar_el_tope_de_vueltas():
    # El modelo pide tools indefinidamente: el loop debe cortar al tope sin colgarse.
    # Se fija el tope en 3 para no depender del valor real de producción.
    pide_tool = LLMResponse(tool_calls=(ToolCall(id="c1", name="mi_tool", arguments={}),))
    llm = ScriptedLLM([pide_tool] * 3)
    tool, _ = make_tool()
    agent = ToolCallingAgent(llm, [tool], AgentConfig(system_prompt="sos deby"))

    with patch(f"{_AGENT}._MAX_ITERATIONS", 3):
        assert await agent.run("loop") == ""  # sin texto final, devuelve vacío
    assert len(llm.calls) == 3  # no supera el tope de iteraciones
