from langgraph.graph import StateGraph, START, END
from langgraph.graph.state import CompiledStateGraph
from langgraph.checkpoint.memory import MemorySaver
from langgraph.checkpoint.base import BaseCheckpointSaver

from .nodes.initializer import initializer
from .nodes.planner import planner_router, create_planner_graph
from .nodes.interviewer import create_interviewer_graph, interviewer_router
from .nodes.drafter import create_drafter_graph
from .states import AgentState

from .logging_config import get_logger

logger = get_logger(__name__)


def create_agent(checkpoint_saver: BaseCheckpointSaver) -> CompiledStateGraph:
    """Create and complie the agent graph"""

    logger.info("Creating agent graph")

    workflow = StateGraph(AgentState)

    # add nodes
    logger.debug("Adding nodes to the graph")

    workflow.add_node("initializer", initializer)
    workflow.add_node("planner", create_planner_graph())
    workflow.add_node("interviewer", create_interviewer_graph())
    workflow.add_node("drafter", create_drafter_graph())

    # add edges
    logger.debug("Adding edges to the graph")

    workflow.add_edge(START, "initializer")
    workflow.add_edge("initializer", "planner")
    workflow.add_conditional_edges(
        "planner",
        planner_router,
        {
            "interviewer": "interviewer",
            "drafter": "drafter",
            "none": END,
        },
    )

    workflow.add_conditional_edges(
        "interviewer",
        interviewer_router,
        {
            "drafter": "drafter",
            "none": END,
        },
    )
    workflow.add_edge("drafter", END)

    logger.debug("Compiling the graph")
    graph = workflow.compile(checkpointer=checkpoint_saver)

    logger.info("Agent graph created and compiled")
    return graph


# when run this file, save the graph as a mermaid png file
# Run with: python -m agent.graph (from project root)
if __name__ == "__main__":
    checkpointer = MemorySaver()
    graph = create_agent(checkpointer)
    graph.get_graph(xray=True).draw_mermaid_png(output_file_path="agent_graph.png")
