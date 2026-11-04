import logging
from collections.abc import Sequence

from voice_assistant.llm import LLMProvider, Message, Role, Tool, ToolCall

from .agent import Agent
from .agent_config import AgentConfig

logger = logging.getLogger(__name__)

# shortcut: tope de vueltas del loop de herramientas. Evita colgarse si el modelo pide
# tools indefinidamente. Subir si una tarea legítima necesita más pasos encadenados.
_MAX_ITERATIONS = 5


class ToolCallingAgent(Agent):
    """Agente que resuelve cada pedido ejecutando herramientas cuando el modelo las pide.

    Tiene un conjunto fijo de herramientas y, mientras el modelo pida ejecutarlas, las
    ejecuta y le devuelve el resultado de cada una, hasta que responde con texto. Recuerda
    los pedidos anteriores para dar contexto a los siguientes, igual que ``SimpleAgent``.
    """

    def __init__(self, llm: LLMProvider, tools: Sequence[Tool], config: AgentConfig):
        """Inicializa el agente.

        Args:
            llm: Proveedor del modelo de lenguaje.
            tools: Herramientas disponibles para que el modelo las invoque.
            config: Configuración del agente (ver ``AgentConfig``).
        """
        self._llm = llm
        self._tools = tuple(tools)
        self._tools_by_name = {tool.name: tool for tool in self._tools}
        self._config = config
        # Fuera de _history para que reset() no lo borre junto con la conversación.
        self._system = Message(role=Role.SYSTEM, content=config.system_prompt)
        self._history: list[Message] = []

    async def run(self, text: str) -> str:
        """Resuelve un pedido, ejecutando las herramientas que el modelo pida.

        Repite consulta-al-modelo y ejecución de herramientas hasta que el modelo
        responde con texto, con un tope de ``_MAX_ITERATIONS`` vueltas para no colgarse.

        Args:
            text: Pedido del usuario transcripto a texto.

        Returns:
            Respuesta del modelo a reproducir, o cadena vacía si se agotó el tope de
            vueltas sin una respuesta de texto.
        """
        self._history.append(Message(role=Role.USER, content=text))

        content = ""
        for _ in range(_MAX_ITERATIONS):
            response = self._llm.chat([self._system, *self._history], tools=self._tools)

            self._history.append(
                Message(
                    role=Role.ASSISTANT,
                    content=response.content,
                    tool_calls=response.tool_calls,
                )
            )

            if not response.tool_calls:
                content = response.content
                break

            for call in response.tool_calls:
                self._history.append(
                    Message(
                        role=Role.TOOL,
                        content=await self._execute(call),
                        tool_call_id=call.id,
                        name=call.name,
                    )
                )
        else:
            logger.warning("Se alcanzó el tope de %d vueltas de herramientas", _MAX_ITERATIONS)

        if not self._config.keep_history:
            self.reset()

        return content

    async def _execute(self, call: ToolCall) -> str:
        """Ejecuta la herramienta pedida y devuelve su resultado como texto.

        Si la herramienta no existe o lanza una excepción, el error se devuelve como
        texto en vez de propagarse, para que el modelo lo lea y reaccione en la vuelta
        siguiente.

        Args:
            call: Pedido de ejecución emitido por el modelo (ver ``ToolCall``).

        Returns:
            Resultado de la herramienta, o un mensaje de error si no existe o falló.
        """
        tool = self._tools_by_name.get(call.name)
        if tool is None:
            logger.warning("El modelo pidió una herramienta desconocida: %s", call.name)
            return f"Error: la herramienta '{call.name}' no existe."

        logger.info("Ejecutando herramienta %s(%s)", call.name, call.arguments)
        try:
            return await tool.run(**call.arguments)
        except Exception as error:  # noqa: BLE001 - el resultado va al modelo, no se propaga.
            logger.warning("La herramienta %s falló: %s", call.name, error)
            return f"Error al ejecutar '{call.name}': {error}"

    def reset(self) -> None:
        self._history.clear()
        logger.debug("Historial del agente reiniciado")
