from langchain_core.messages import (
    SystemMessage,
    HumanMessage,
    BaseMessage,
    ToolMessage,
)
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command
from langgraph.graph.state import CompiledStateGraph, StateGraph
from langgraph.graph import START, END
from langgraph.prebuilt import ToolNode
from typing import Literal
from langchain.tools import tool, ToolRuntime
import yaml
from ..logging_config import get_logger
from ..states import AgentState
from ..prompts import interviewer_prompt_cn
from ..schema import InterviewOutput
from ..llm import get_llm

logger = get_logger(__name__)


def interviewer_subgraph(state: AgentState, config: RunnableConfig) -> AgentState:
    """
    This function is used to generate response for the user and update state via tool
    """
    section_in_focus = state.get("section_in_focus")
    guidelines = config.get("configurable", {}).get("guidelines")
    section_guidelines = guidelines.get_guideline(section_in_focus)
    gathered_facts = state.get("gathered_facts")
    section_interviewer_messages = prepare_interviewer_messages(state)
    interviewer_messages = state.get("interviewer_messages")

    logger.info(f"Generating Interview Response for Section {section_in_focus}")

    gathered_facts_yaml = yaml.dump(
        # TODO: test if using all gathered facts is better than using only the section gathered facts
        # section_gathered_facts,
        gathered_facts,
        allow_unicode=True,
        default_flow_style=False,
        sort_keys=False,
    )

    system_prompt = interviewer_prompt_cn.format(
        section_in_focus=section_in_focus,
        section_guidelines=section_guidelines,
        gathered_facts=gathered_facts_yaml,
    )

    messages = [SystemMessage(content=system_prompt), *section_interviewer_messages]
    llm = get_llm()
    llm_with_tools = llm.bind_tools([update_state])

    response = llm_with_tools.invoke(messages)

    section_interviewer_messages.append(response)
    interviewer_messages.update({section_in_focus: section_interviewer_messages})
    return {
        "messages": [response],
        "interviewer_messages": interviewer_messages,
    }


def prepare_interviewer_messages(state: AgentState) -> list[BaseMessage]:
    section_in_focus = state.get("section_in_focus")
    interviewer_messages = state.get("interviewer_messages")
    section_interviewer_messages = interviewer_messages.get(section_in_focus)
    messages = state.get("messages", [])

    # append last human message if it exist
    last_human_message = next(
        (m for m in reversed(messages) if isinstance(m, HumanMessage)), None
    )
    if last_human_message is not None and last_human_message.id not in [
        m.id for m in section_interviewer_messages
    ]:
        section_interviewer_messages.append(last_human_message)

    return section_interviewer_messages


@tool
def update_state(update: InterviewOutput, runtime: ToolRuntime[AgentState]) -> Command:
    """
    这个工具用于更新AgentState。
    输入参数为InterviewOutput，输出为Command。
    """
    tool_message = ToolMessage(
        content="Interviewer updated state successfully",
        tool_call_id=runtime.tool_call_id,
    )

    section_in_focus = runtime.state.get("section_in_focus")
    gathered_facts = runtime.state.get("gathered_facts")
    gathered_facts[section_in_focus].update(update.gathered_facts)
    is_ready_to_draft = runtime.state.get("is_ready_to_draft")
    is_ready_to_draft[section_in_focus] = update.is_ready_to_draft
    sections_status = runtime.state.get("sections_status")
    sections_status[section_in_focus] = "interviewing"
    interviewer_messages = runtime.state.get("interviewer_messages")
    interviewer_messages[section_in_focus].append(tool_message)

    logger.info(f"Interviewer updating state for section {section_in_focus}")
    return Command(
        update={
            "gathered_facts": gathered_facts,
            "is_ready_to_draft": is_ready_to_draft,
            "sections_status": sections_status,
            "interviewer_messages": interviewer_messages,
            "messages": [tool_message],
        },
        # goto=END,
    )


def interviewer_subgraph_router(state: AgentState) -> Literal["interviewer_tools", END]:
    last_message = state["messages"][-1]
    if last_message.tool_calls:  # Agent wants tools
        return "interviewer_tools"
    return END  # Agent finished


def tool_router(state: AgentState) -> Literal["interviewer_subgraph", END]:
    last_message = state["messages"][-1]
    # If tool returned Command, check if it needs LLM
    if (
        isinstance(last_message, ToolMessage)
        and last_message.content == "Interviewer updated state successfully"
    ):
        return "interviewer_subgraph"  # still need to generate response
    else:
        return "interviewer_subgraph"


def create_interviewer_graph() -> CompiledStateGraph:
    workflow = StateGraph(AgentState)
    tool_node = ToolNode([update_state])

    workflow.add_node("interviewer_subgraph", interviewer_subgraph)
    workflow.add_node("interviewer_tools", tool_node)

    workflow.add_edge(START, "interviewer_subgraph")
    workflow.add_conditional_edges(
        "interviewer_subgraph",
        interviewer_subgraph_router,
        {
            "interviewer_tools": "interviewer_tools",
            END: END,
        },
    )
    workflow.add_conditional_edges(
        "interviewer_tools",
        tool_router,
        {
            "interviewer_subgraph": "interviewer_subgraph",
            END: END,
        },
    )

    return workflow.compile()


# for main graph
def interviewer_router(state: AgentState) -> Literal["drafter", "none"]:
    section_in_focus = state.get("section_in_focus")
    is_ready_to_draft = state.get("is_ready_to_draft", {})
    is_ready_to_draft_section = is_ready_to_draft.get(section_in_focus, False)

    # todo: need to have an llm to check if the information is enough to draft the section

    if is_ready_to_draft_section:
        return "drafter"
    else:
        return "none"
