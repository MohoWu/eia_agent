from typing import Dict, Annotated, Literal, Set, List
from langchain_core.messages import BaseMessage
from langgraph.graph import MessagesState, add_messages


class AgentState(MessagesState):

    # for planner
    section_in_focus: str = ""
    next_agent: Literal["interviewer", "drafter", "none"] = "none"

    # for interviewer
    sections_status: Dict[
        str, Literal["not_started", "interviewing", "drafting", "completed"]
    ] = {}
    is_ready_to_draft: Dict[str, bool] = {}
    gathered_facts: Dict[str, Set[str]] = {}
    interviewer_messages: Dict[str, List[BaseMessage]] = {}

    # for drafter
    report_canvas: str = ""
    sections_draft: Dict[str, str] = {}
    user_feedback: str = ""
    drafter_messages: Dict[str, List[BaseMessage]] = {}
