"""
Agent initialization module.
Handles the setup and initialization of the agent graph, database connections, and guidelines.
"""

import os
from pathlib import Path
from typing import Tuple, Optional
from psycopg_pool import ConnectionPool
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph.state import CompiledStateGraph
import uuid
from .graph import create_agent
from .text_constant.guidelines import Guideline
from langfuse.langchain import CallbackHandler


class AgentInitializer:
    """
    Handles initialization of the agent graph, database connections, and guidelines.
    Implements singleton pattern to ensure only one instance is created.
    """

    _instance: Optional["AgentInitializer"] = None
    _initialized: bool = False

    def __new__(cls):
        """Ensure only one instance of AgentInitializer is created (singleton pattern)."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize the AgentInitializer instance (only runs once due to singleton)."""
        # Prevent re-initialization if already initialized
        if AgentInitializer._initialized:
            return

        self._agent: Optional[CompiledStateGraph] = None
        self._guidelines: Optional[Guideline] = None
        self._pool: Optional[ConnectionPool] = None
        self._checkpointer: Optional[PostgresSaver] = None
        self._langfuse_handler: Optional[CallbackHandler] = None

        AgentInitializer._initialized = True

    def _get_database_uri(self) -> str:
        """Get database connection URI from environment or use default."""
        return os.getenv(
            "LANGGRAPH_DB_URL",
            "postgresql://postgres:mysecretpassword@db:5432/langgraph",
        )

    def _get_guidelines_path(self) -> str:
        """Get guidelines file path from environment or use default."""
        guidelines_path = os.getenv(
            "GUIDELINES_PATH", "agent/text_constant/guideline.yaml"
        )

        # If relative path, make it relative to project root
        if not os.path.isabs(guidelines_path):
            project_root = Path(__file__).parent.parent
            guidelines_path = str(project_root / guidelines_path)

        return guidelines_path

    def _initialize_database(self) -> PostgresSaver:
        """Initialize database connection pool and checkpointer."""
        if self._pool is None:
            db_uri = self._get_database_uri()
            self._pool = ConnectionPool(
                conninfo=db_uri, max_size=20, kwargs={"autocommit": True}
            )

        if self._checkpointer is None:
            self._checkpointer = PostgresSaver(self._pool)
            self._checkpointer.setup()  # Initialize database schema

        return self._checkpointer

    def _initialize_guidelines(self) -> Guideline:
        """Initialize and load guidelines from file."""
        if self._guidelines is None:
            guidelines_path = self._get_guidelines_path()
            self._guidelines = Guideline(guidelines_path)

        return self._guidelines

    def _initialize_agent(self) -> CompiledStateGraph:
        """Initialize the agent graph."""
        if self._agent is None:
            checkpointer = self._initialize_database()
            self._agent = create_agent(checkpointer)

        return self._agent

    def get_agent(self) -> CompiledStateGraph:
        """
        Get or create the agent graph instance
        This is the main entry point for getting the initialized agent.

        Returns:
            Tuple of (agent_graph, guidelines)
        """
        if self._agent is None:
            self._initialize_agent()

        return self._agent

    def get_guidelines(self) -> Optional[Guideline]:
        """
        Get the guidelines instance.
        Returns None if guidelines are not initialized.
        """
        if self._guidelines is None:
            self._initialize_guidelines()
        return self._guidelines

    def get_langfuse_handler(self) -> Optional[CallbackHandler]:
        """
        Get the Langfuse callback handler.
        Returns None if Langfuse is not available or not configured.
        """
        if self._langfuse_handler is None:
            self._langfuse_handler = CallbackHandler()
        return self._langfuse_handler

    def get_config(self, thread_id: str | None = None, **extra_config) -> dict:
        """
        Get a complete config dictionary for LangGraph agent invocations.
        """
        if thread_id is None:
            thread_id = uuid.uuid4()
        guidelines = self.get_guidelines()
        config = {
            "configurable": {
                "thread_id": thread_id,
                "guidelines": guidelines,
                **extra_config,
            },
            "callbacks": [self.get_langfuse_handler()],
        }

        return config

    def close(self):
        """Close database connections and clean up resources."""
        if self._pool is not None:
            self._pool.close()
            self._pool = None
            self._checkpointer = None

        self._agent = None
        self._guidelines = None
        self._langfuse_handler = None
        AgentInitializer._initialized = False


# Global singleton instance
_initializer = AgentInitializer()


def get_agent() -> CompiledStateGraph:
    """
    Get or create the agent graph instance and guidelines.
    This function maintains backward compatibility with the original API.

    Returns:
        Tuple of (agent_graph, guidelines)
    """
    return _initializer.get_agent()


def close_agent():
    """
    Close database connections and clean up resources.
    This function provides easy access to the close method of the singleton instance.
    """
    _initializer.close()


def get_config(thread_id: str | None = None, **extra_config) -> dict:
    """
    Get a complete config dictionary for LangGraph agent invocations.
    """
    return _initializer.get_config(**extra_config)
