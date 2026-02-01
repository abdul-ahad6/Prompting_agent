"""Logging configuration for Prompt Agent."""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional

from prompt_agent.config import settings


def setup_logging(log_file: Optional[str] = None) -> logging.Logger:
    """Configure logging for the application.
    
    Args:
        log_file: Optional custom log file path. If None, uses default location.
        
    Returns:
        Configured logger instance
    """
    # Create logs directory if it doesn't exist
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)
    
    # Generate log filename with timestamp if not provided
    if log_file is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = str(log_dir / f"prompt_agent_{timestamp}.log")
    
    # Create logger
    logger = logging.getLogger("prompt_agent")
    logger.setLevel(getattr(logging, settings.log_level.upper(), logging.INFO))
    
    # Remove existing handlers to avoid duplicates
    logger.handlers.clear()
    
    # Create formatters
    if settings.log_format == "json":
        formatter = logging.Formatter(
            '{"time": "%(asctime)s", "level": "%(levelname)s", "module": "%(name)s", "message": %(message)s}',
            datefmt="%Y-%m-%d %H:%M:%S"
        )
    else:
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )
    
    # File handler - detailed logs
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)
    
    # Console handler - less verbose
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # Log startup info
    logger.info(f"Logging initialized - File: {log_file}")
    logger.info(f"Log level: {settings.log_level}, Format: {settings.log_format}")
    
    return logger


def get_logger(name: str) -> logging.Logger:
    """Get a logger instance for a specific module.
    
    Args:
        name: Logger name (usually __name__)
        
    Returns:
        Logger instance
    """
    return logging.getLogger(f"prompt_agent.{name}")


def log_event(
    logger: logging.Logger,
    event_type: str,
    level: int = logging.INFO,
    session_id: str | None = None,
    event_category: str | None = None,
    **fields: object,
) -> None:
    """Log a structured event as JSON in the message field.
    
    This creates AgentRunEvent-compatible log entries for the evaluator system.
    
    Args:
        logger: Logger instance
        event_type: Type of event (tool_call, tool_result, agent_step, user_input, artifact_snapshot, etc.)
        level: Log level
        session_id: Session identifier
        event_category: Category (tool, agent, user, artifact, llm)
        **fields: Additional event data
    """
    # Auto-determine event_category if not provided
    if event_category is None:
        if event_type.startswith("tool_"):
            event_category = "tool"
        elif event_type.startswith("agent_"):
            event_category = "agent"
        elif event_type.startswith("user_"):
            event_category = "user"
        elif event_type == "artifact_snapshot":
            event_category = "artifact"
        elif event_type.startswith("llm_"):
            event_category = "llm"
        else:
            event_category = "other"
    
    payload = {
        "event_type": event_type,
        "event_category": event_category,
        "session_id": session_id,
        "data": fields,
    }
    logger.log(level, json.dumps(payload, ensure_ascii=True))
