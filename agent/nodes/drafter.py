from langchain_core.messages import (
    SystemMessage,
    ToolMessage,
    HumanMessage,
    BaseMessage,
)
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command
from langgraph.graph.state import CompiledStateGraph, StateGraph
from langgraph.graph import START, END
from langgraph.prebuilt import ToolNode
from typing import Literal
from langchain.tools import tool, ToolRuntime
import yaml

from ..states import AgentState
from ..logging_config import get_logger
from ..prompts import drafter_prompt_cn
from ..schema import DrafterOutput
from ..llm import get_llm

logger = get_logger(__name__)


def drafter_subgraph(state: AgentState, config: RunnableConfig) -> AgentState:
    """
    This function is used to generate response for the user and update state via tool
    """
    section_in_focus = state.get("section_in_focus")
    guidelines = config.get("configurable", {}).get("guidelines")
    section_guidelines = guidelines.get_guideline(section_in_focus)
    sections_draft = state.get("sections_draft")
    section_draft = sections_draft.get(section_in_focus)
    gathered_facts = state.get("gathered_facts")
    user_feedback = state.get("user_feedback")
    section_drafter_messages = prepare_drafter_messages(state)
    drafter_messages = state.get("drafter_messages")

    logger.info(f"Generating Drafter Response for Section {section_in_focus}")

    # Combine both prompts to instruct LLM to respond and update state
    system_prompt = drafter_prompt_cn.format(
        section_in_focus=section_in_focus,
        section_guidelines=section_guidelines,
        gathered_facts=yaml.dump(
            gathered_facts,
            allow_unicode=True,
            default_flow_style=False,
            sort_keys=False,
        ),
        section_draft=section_draft,
        user_feedback=user_feedback,
    )

    messages = [SystemMessage(content=system_prompt), *section_drafter_messages]

    llm = get_llm()
    llm_with_tools = llm.bind_tools([update_state])

    response = llm_with_tools.invoke(messages)

    section_drafter_messages.append(response)
    drafter_messages.update({section_in_focus: section_drafter_messages})
    return {
        "messages": [response],
        "drafter_messages": drafter_messages,
    }


def prepare_drafter_messages(state: AgentState) -> list[BaseMessage]:
    section_in_focus = state.get("section_in_focus")
    drafter_messages = state.get("drafter_messages")
    section_drafter_messages = drafter_messages.get(section_in_focus)
    messages = state.get("messages", [])

    # append last human message if it exist
    last_human_message = next(
        (m for m in reversed(messages) if isinstance(m, HumanMessage)), None
    )
    if last_human_message is not None and last_human_message.id not in [
        m.id for m in section_drafter_messages
    ]:
        section_drafter_messages.append(last_human_message)

    return section_drafter_messages


@tool
def update_state(update: DrafterOutput, runtime: ToolRuntime[AgentState]) -> Command:
    """
    这个工具用于更新AgentState。
    输入参数为DrafterOutput，输出为Command。
    """
    tool_message = ToolMessage(
        content="Drafter updated state successfully",
        tool_call_id=runtime.tool_call_id,
    )

    section_in_focus = runtime.state.get("section_in_focus")
    sections_draft = runtime.state.get("sections_draft")
    sections_status = runtime.state.get("sections_status")

    sections_draft.update({section_in_focus: update.section_draft})
    sections_status.update({section_in_focus: "drafting"})
    drafter_messages = runtime.state.get("drafter_messages")
    drafter_messages[section_in_focus].append(tool_message)

    logger.info(f"Drafter updating state for section {section_in_focus}")
    return Command(
        update={
            "sections_draft": sections_draft,
            "sections_status": sections_status,
            "messages": [tool_message],
            "drafter_messages": drafter_messages,
        },
    )


def drafter_subgraph_router(state: AgentState) -> Literal["drafter_tools", END]:
    last_message = state["messages"][-1]
    if last_message.tool_calls:  # Agent wants tools
        return "drafter_tools"
    return END  # Agent finished


def tool_router(state: AgentState) -> Literal["drafter_subgraph", END]:
    last_message = state["messages"][-1]
    # If tool returned Command, check if it needs LLM
    if (
        isinstance(last_message, ToolMessage)
        and last_message.content == "Drafter updated state successfully"
    ):
        return "drafter_subgraph"  # still need to generate response
    else:
        return "drafter_subgraph"


def create_drafter_graph() -> CompiledStateGraph:
    workflow = StateGraph(AgentState)
    tool_node = ToolNode([update_state])

    workflow.add_node("drafter_subgraph", drafter_subgraph)
    workflow.add_node("drafter_tools", tool_node)

    workflow.add_edge(START, "drafter_subgraph")
    workflow.add_conditional_edges(
        "drafter_subgraph",
        drafter_subgraph_router,
        {
            "drafter_tools": "drafter_tools",
            END: END,
        },
    )
    workflow.add_conditional_edges(
        "drafter_tools",
        tool_router,
        {
            "drafter_subgraph": "drafter_subgraph",
            END: END,
        },
    )

    return workflow.compile()
