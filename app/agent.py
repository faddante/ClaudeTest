"""LangFlow Agent implementation with LangChain fallback."""

import httpx
from typing import Any
from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_openai_functions_agent
from langchain.tools import Tool
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

from app.config import get_settings


class LangFlowAgent:
    """Agent that can interact with LangFlow or use direct LangChain."""

    def __init__(self):
        self.settings = get_settings()
        self._langchain_agent = None

    async def invoke_langflow(self, message: str, session_id: str = None) -> dict[str, Any]:
        """Invoke a LangFlow flow via its API.

        Args:
            message: The input message to process
            session_id: Optional session ID for conversation continuity

        Returns:
            The flow execution result
        """
        if not self.settings.langflow_api_url or not self.settings.langflow_flow_id:
            raise ValueError("LangFlow API URL and Flow ID must be configured")

        url = f"{self.settings.langflow_api_url}/api/v1/run/{self.settings.langflow_flow_id}"

        headers = {"Content-Type": "application/json"}
        if self.settings.langflow_api_key:
            headers["Authorization"] = f"Bearer {self.settings.langflow_api_key}"

        payload = {
            "input_value": message,
            "output_type": "chat",
            "input_type": "chat",
        }

        if session_id:
            payload["session_id"] = session_id

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            return response.json()

    def _create_langchain_agent(self) -> AgentExecutor:
        """Create a LangChain agent as fallback when LangFlow is not configured."""
        llm = ChatOpenAI(
            model=self.settings.openai_model,
            api_key=self.settings.openai_api_key,
            temperature=0.7,
        )

        # Define basic tools for the agent
        tools = [
            Tool(
                name="echo",
                func=lambda x: f"Echo: {x}",
                description="Echoes back the input. Use this for testing.",
            ),
            Tool(
                name="calculate",
                func=lambda x: str(eval(x)),  # Note: In production, use a safe math parser
                description="Performs basic mathematical calculations. Input should be a math expression.",
            ),
        ]

        prompt = ChatPromptTemplate.from_messages([
            ("system", "You are a helpful AI assistant. Use the available tools to help answer questions."),
            ("human", "{input}"),
            MessagesPlaceholder(variable_name="agent_scratchpad"),
        ])

        agent = create_openai_functions_agent(llm, tools, prompt)
        return AgentExecutor(agent=agent, tools=tools, verbose=True)

    async def invoke_langchain(self, message: str) -> dict[str, Any]:
        """Invoke the LangChain agent directly.

        Args:
            message: The input message to process

        Returns:
            The agent execution result
        """
        if not self.settings.openai_api_key:
            raise ValueError("OpenAI API key must be configured for LangChain mode")

        if self._langchain_agent is None:
            self._langchain_agent = self._create_langchain_agent()

        result = await self._langchain_agent.ainvoke({"input": message})
        return {
            "output": result.get("output", ""),
            "intermediate_steps": str(result.get("intermediate_steps", [])),
        }

    async def process(self, message: str, session_id: str = None, use_langflow: bool = True) -> dict[str, Any]:
        """Process a message using either LangFlow or LangChain.

        Args:
            message: The input message to process
            session_id: Optional session ID for LangFlow
            use_langflow: Whether to use LangFlow (True) or direct LangChain (False)

        Returns:
            The processing result
        """
        if use_langflow and self.settings.langflow_api_url:
            return await self.invoke_langflow(message, session_id)
        else:
            return await self.invoke_langchain(message)


# Global agent instance
_agent: LangFlowAgent | None = None


def get_agent() -> LangFlowAgent:
    """Get or create the global agent instance."""
    global _agent
    if _agent is None:
        _agent = LangFlowAgent()
    return _agent
