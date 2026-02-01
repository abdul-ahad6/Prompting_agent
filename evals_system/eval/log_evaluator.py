"""Evaluate session logs using the 4-pillar evaluation system."""

import json
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from evals_system.eval.orchestrator import evaluate_session
from prompt_agent.logging_config import get_logger
from prompt_agent.storage import ArtifactStore

logger = get_logger("eval.log_evaluator")
store = ArtifactStore()


def _latest_log_file(log_dir: str = "logs") -> Path:
    """Find the most recent log file."""
    log_path = Path(log_dir)
    if not log_path.exists():
        raise FileNotFoundError(f"Log directory not found: {log_dir}")
    logs = sorted(log_path.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not logs:
        raise FileNotFoundError("No log files found.")
    return logs[0]


async def evaluate_latest_log(
    log_dir: str = "logs",
    session_id: Optional[str] = None,
    output_dir: str = "evals",
    agent_purpose: str | None = None,
    agent_scope: str | None = None,
) -> dict[str, Any]:
    """Evaluate the latest log file using the 4-pillar evaluation system.
    
    Args:
        log_dir: Directory containing log files
        session_id: Optional session ID to filter by
        output_dir: Directory to save evaluation reports
        agent_purpose: Optional agent purpose description
        agent_scope: Optional agent scope description
        
    Returns:
        Dictionary containing the complete evaluation
    """
    log_file = _latest_log_file(log_dir)
    logger.info(f"Evaluating log file: {log_file}")
    
    # Run the new 4-pillar evaluation
    evaluation = await evaluate_session(
        log_file=log_file,
        session_id=session_id,
        agent_purpose=agent_purpose,
        agent_scope=agent_scope,
    )
    
    # Convert to dict for storage and output
    eval_dict = evaluation.model_dump(mode="json")
    
    # Save to artifact store
    eval_id = store.save_session_evaluation(
        evaluation.session_id,
        str(log_file),
        eval_dict,
    )
    eval_dict["eval_id"] = eval_id
    
    # Save report to output directory
    output_path = Path(output_dir)
    output_path.mkdir(parents=True, exist_ok=True)
    report_file = output_path / f"eval_{evaluation.session_id}_{log_file.stem}.json"
    report_file.write_text(json.dumps(eval_dict, indent=2), encoding="utf-8")
    
    logger.info(f"Saved evaluation report: {report_file}")
    logger.info(f"Overall score: {evaluation.overall_assessment.overall_score}/10")
    logger.info(f"Grade: {evaluation.overall_assessment.overall_grade}")
    logger.info(f"Efficiency: {evaluation.scores.efficiency_score}/10")
    logger.info(f"Goal Achievement: {evaluation.scores.goal_achievement_score}/10")
    logger.info(f"Tool Correctness: {evaluation.scores.tool_correctness_score}/10")
    logger.info(f"Critical Failures: {evaluation.scores.has_critical_failures}")
    
    return eval_dict
