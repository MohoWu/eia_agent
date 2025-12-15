from langgraph.graph import MessagesState
from langchain_core.runnables import RunnableConfig
from ..states import AgentState
from ..text_constant.guidelines import Guideline
from ..logging_config import get_logger

logger = get_logger(__name__)


def initializer(state: AgentState, config: RunnableConfig) -> AgentState:
    """
    Initialize state fields based on guidelines from config.
    This node runs first to set up sections_status and is_ready_to_draft.

    Args:
        state: The current agent state
        config: Optional config dict containing 'guidelines' key

    Returns:
        AgentState with initialized sections_status and is_ready_to_draft
    """
    logger.info("Initializer node executing")

    # check if already initialized
    existing_sections_status = state.get("sections_status", {})
    if existing_sections_status:
        logger.debug("State already initialized, skipping initialization")
        return {}  # Return empty dict to make no state changes

    # Get guidelines from config, with fallback to default
    if config:
        guidelines = config.get("configurable", {}).get("guidelines")
    else:
        guidelines = None

    # If not in config, use default
    if guidelines is None:
        logger.error("Guidelines not found in config")
        return {}

    # Get sections from guidelines
    sections = guidelines.get_sections()

    # Initialize sections_status: all sections start as "not_started"
    sections_status = {section: "not_started" for section in sections}

    # Initialize is_ready_to_draft: all sections start as False
    is_ready_to_draft = {section: False for section in sections}

    # Initialize sections_draft: all sections start as empty string
    sections_draft = {section: "" for section in sections}

    # Initialize gathered_facts: all sections start as empty set
    gathered_facts = {section: set() for section in sections}

    # Initialize interviewer_messages: all sections start as empty list
    interviewer_messages = {section: [] for section in sections}

    # Initialize drafter_messages: all sections start as empty list
    drafter_messages = {section: [] for section in sections}

    logger.debug(f"Initialized {len(sections)} sections from guidelines")

    return {
        "sections_status": sections_status,
        "is_ready_to_draft": is_ready_to_draft,
        "sections_draft": sections_draft,
        "gathered_facts": gathered_facts,
        "interviewer_messages": interviewer_messages,
        "drafter_messages": drafter_messages,
    }
