from langchain_core.messages import SystemMessage, AIMessage, ToolMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command
from langgraph.graph.state import CompiledStateGraph, StateGraph
from langgraph.graph import END, START
from typing import Literal
from langchain.tools import tool, ToolRuntime
from langgraph.prebuilt import ToolNode
import yaml

from ..logging_config import get_logger
from ..states import AgentState
from ..prompts import planner_prompt_cn, planner_validation_prompt_cn
from ..schema import PlanOutput, PlannerValidation
from ..llm import get_llm

logger = get_logger(__name__)


def planner_subgraph(state: AgentState, config: RunnableConfig) -> AgentState:
    """
    This function is used to plan the next action of the agent.
    """
    logger.info("Planner node executing")

    section_in_focus = state.get("section_in_focus", "")
    sections_status = state.get("sections_status", {})
    is_ready_to_draft = state.get("is_ready_to_draft", {}).get(section_in_focus, False)

    report_overall_status = yaml.dump(
        sections_status, allow_unicode=True, default_flow_style=False, sort_keys=False
    )

    system_prompt = planner_prompt_cn.format(
        report_overall_status=report_overall_status,
        section_in_focus=section_in_focus,
        is_ready_to_draft=is_ready_to_draft,
    )
    messages = [SystemMessage(content=system_prompt), *state.get("messages", [])]

    llm = get_llm()
    llm_with_tools = llm.bind_tools([update_state], tool_choice="any")

    response = llm_with_tools.invoke(messages)

    logger.info(f"Planner generating response")

    # Return the response directly to preserve tool_calls
    return {
        "messages": [response],
    }


@tool
def update_state(update: PlanOutput, runtime: ToolRuntime[AgentState]) -> Command:
    """
    这个工具用于更新AgentState。
    输入参数为PlanOutput，输出为Command。

    """
    # sections_status = runtime.state.get("sections_status")
    # section_in_focus = runtime.state.get("section_in_focus")
    # if section_in_focus not in sections_status:
    #     sections_status.update({section_in_focus: update.section_status})

    # Check if changing section_in_focus is allowed
    previous_section_in_focus = runtime.state.get("section_in_focus", "")
    new_section_in_focus = update.section_in_focus
    is_ready_to_draft = runtime.state.get("is_ready_to_draft", {})
    previous_is_ready_to_draft = is_ready_to_draft.get(previous_section_in_focus)
    reason_for_section_in_focus = update.reason_for_section_in_focus

    # If section is changing and previous section is not ready to draft, check if user explicitly requested it
    changing_section_allowed = True
    if previous_section_in_focus and new_section_in_focus != previous_section_in_focus:
        if not previous_is_ready_to_draft:

            llm = get_llm()

            validation_prompt = planner_validation_prompt_cn.format(
                previous_section_in_focus=previous_section_in_focus,
                previous_is_ready_to_draft=previous_is_ready_to_draft,
                new_section_in_focus=new_section_in_focus,
                reason_for_section_in_focus=reason_for_section_in_focus,
            )

            validation_messages = [SystemMessage(content=validation_prompt)]
            llm_structured = llm.with_structured_output(PlannerValidation)
            response = llm_structured.invoke(validation_messages)

            changing_section_allowed = response.changing_section_allowed

            if not changing_section_allowed:
                # Revert to previous section_in_focus
                new_section_in_focus = previous_section_in_focus
                logger.warning(
                    f"Section change from '{previous_section_in_focus}' to '{update.section_in_focus}' "
                    f"not allowed. Reason: {response.reason_for_changing_section_allowed}"
                )

    logger.info(f"Planner updating state")
    return Command(
        update={
            "next_agent": update.next_agent,
            "section_in_focus": new_section_in_focus,
            "user_feedback": update.user_feedback,
            # "sections_status": sections_status,
            "messages": [
                ToolMessage(
                    content="Planner updated state successfully",
                    tool_call_id=runtime.tool_call_id,
                )
            ],
        },
        goto=END,
    )


def planner_subgraph_router(state: AgentState) -> Literal["planner_tools", END]:
    last_message = state["messages"][-1]
    if last_message.tool_calls:  # Agent wants tools
        return "planner_tools"
    return END  # Agent finished


def tool_router(state: AgentState) -> Literal["planner_subgraph", END]:
    last_message = state["messages"][-1]
    # If tool returned Command, check if it needs LLM
    if (
        isinstance(last_message, ToolMessage)
        and last_message.content == "Planner updated state successfully"
        and state.get("next_agent") != "none"
    ):
        return END  # Skip LLM, go straight to end
    else:
        return "planner_subgraph"


def create_planner_graph() -> CompiledStateGraph:

    workflow = StateGraph(AgentState)
    tool_node = ToolNode([update_state])
    workflow.add_node("planner_subgraph", planner_subgraph)
    workflow.add_node("planner_tools", tool_node)

    workflow.add_edge(START, "planner_subgraph")
    workflow.add_conditional_edges(
        "planner_subgraph",
        planner_subgraph_router,
        {
            "planner_tools": "planner_tools",
            END: END,
        },
    )
    workflow.add_conditional_edges(
        "planner_tools",
        tool_router,
        {
            "planner_subgraph": "planner_subgraph",
            END: END,
        },
    )

    return workflow.compile()


# for main graph
def planner_router(
    state: AgentState,
) -> Literal["interviewer", "drafter", "none"]:
    next_agent = state.get("next_agent", "none")
    logger.debug(f"Planner router: routing to {next_agent}")
    return next_agent
