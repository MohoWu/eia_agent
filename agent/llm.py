"""LLM initialization and configuration."""

from pathlib import Path
import yaml
from langchain_core.language_models.chat_models import BaseChatModel

from .logging_config import get_logger

logger = get_logger(__name__)

_llm = None
_config = None


def _load_config() -> dict:
    """Load configuration from config.yaml file."""
    global _config
    if _config is None:
        # Look for config.yaml in the project root
        project_root = Path(__file__).parent.parent
        config_path = project_root / "configs" / "config.yaml"

        if not config_path.exists():
            # Fallback to default config if file doesn't exist
            _config = {
                "llm": {
                    "provider": "deepseek",
                    "model": "deepseek-chat",
                    "temperature": 0,
                    "timeout": 30,
                    "max_retries": 3,
                }
            }
        else:
            with open(config_path, "r", encoding="utf-8") as f:
                _config = yaml.safe_load(f)

    return _config


def get_llm() -> BaseChatModel:
    """
    Get or create the LLM instance based on configuration.

    Uses lazy initialization to avoid requiring API key during graph visualization.
    The LLM is only created when actually needed (when functions are invoked).
    Supports OpenAI, DeepSeek, and Gemini providers.

    Returns:
        BaseChatModel: The configured LLM instance
    """
    global _llm
    if _llm is None:
        logger.info("Creating LLM instance")
        config = _load_config()
        llm_config = config.get("llm", {})
        provider = llm_config.get("provider", "deepseek").lower()
        model_name = llm_config.get("model", "deepseek-chat")
        temperature = llm_config.get("temperature", 0)
        timeout = llm_config.get("timeout", 30)
        max_retries = llm_config.get("max_retries", 3)

        if provider == "openai":
            from langchain_openai import ChatOpenAI

            _llm = ChatOpenAI(
                model=model_name,
                temperature=temperature,
                timeout=timeout,
                max_retries=max_retries,
            )
        elif provider == "deepseek":
            from langchain_deepseek import ChatDeepSeek

            _llm = ChatDeepSeek(
                model=model_name,
                temperature=temperature,
                timeout=timeout,
                max_retries=max_retries,
            )
        elif provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI

            _llm = ChatGoogleGenerativeAI(
                model=model_name,
                temperature=temperature,
                timeout=timeout,
                max_retries=max_retries,
            )
        else:
            raise ValueError(
                f"Unsupported LLM provider: {provider}. "
                "Supported providers are: openai, deepseek, gemini"
            )

    return _llm
