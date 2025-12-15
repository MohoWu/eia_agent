import structlog
import logging
import os
import sys
import json
from logging.handlers import RotatingFileHandler


def configure_structlog(log_dir="logs", log_level=logging.INFO):
    """
    Configure structlog for the entire application.
    This should be called once at application startup.
    """
    # Create logs directory if it doesn't exist
    os.makedirs(log_dir, exist_ok=True)

    # Configure standard logging handlers
    handlers = []

    # Console/stdout handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(log_level)
    handlers.append(console_handler)

    # Main application log
    app_handler = RotatingFileHandler(
        f"{log_dir}/chat_app.log", maxBytes=10 * 1024 * 1024, backupCount=5  # 10MB
    )
    app_handler.setLevel(log_level)
    handlers.append(app_handler)

    # Error log (separate file for errors only)
    error_handler = RotatingFileHandler(
        f"{log_dir}/chat_errors.log",
        maxBytes=10 * 1024 * 1024,  # 10MB
        backupCount=10,  # Keep errors longer
    )
    error_handler.setLevel(logging.ERROR)
    handlers.append(error_handler)

    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers.clear()
    for handler in handlers:
        root_logger.addHandler(handler)

    # Configure structlog with Unicode support
    # Create a custom JSON serializer that doesn't escape Unicode
    def json_serializer(obj, **kwargs):
        return json.dumps(obj, ensure_ascii=False, **kwargs)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer(serializer=json_serializer),
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def get_logger(name: str):
    """
    Get a structlog logger instance.

    Args:
        name: Usually __name__ of the calling module

    Returns:
        Configured structlog logger
    """
    return structlog.get_logger(name)


# Configure logging when this module is imported
configure_structlog()
