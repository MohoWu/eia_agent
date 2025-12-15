"""
Utility functions for tracking and debugging graph execution.
"""

from typing import Dict, Any, Optional, Iterator
from langgraph.graph.state import CompiledStateGraph
from langchain_core.messages import HumanMessage, BaseMessage
from .logging_config import get_logger
from langchain_core.runnables import RunnableConfig

logger = get_logger(__name__)


def stream_messages(
    agent: CompiledStateGraph,
    config: RunnableConfig,
    nodes: list[str],
    message: str,
):

    stream = agent.stream(
        {"messages": [HumanMessage(content=message)]},
        config,
        stream_mode="messages",
        subgraphs=True,
    )

    for chunk in stream:
        # Handle subgraph streaming format: (namespace, (message, metadata))
        if isinstance(chunk, tuple) and len(chunk) == 2:
            namespace, data = chunk
            if isinstance(data, tuple) and len(data) == 2:
                msg, metadata = data
                if (
                    hasattr(msg, "content")
                    and msg.content
                    and msg.response_metadata
                    and metadata["langgraph_node"] in nodes
                ):
                    print(msg.content, end="", flush=True)


def invoke_agent(
    agent: CompiledStateGraph, config: RunnableConfig, message: str
) -> list[BaseMessage]:
    return agent.invoke({"messages": [HumanMessage(content=message)]}, config)
