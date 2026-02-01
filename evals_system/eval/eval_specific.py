#!/usr/bin/env python3
"""Evaluate a specific log file."""

import asyncio
import json
from pathlib import Path

from prompt_agent.config import settings
from evals_system.eval.log_evaluator import (
    _build_judge_prompt,
    _build_summary,
    _extract_session_id,
    _parse_log_file,
)
from prompt_agent.llm.client import OpenRouterClient


async def evaluate_specific_log(log_path: str):
    print(f"Evaluating {log_path}...")
    log_file = Path(log_path)
    events = _parse_log_file(log_file)
    print(f"Found {len(events)} events")

    session_id = _extract_session_id(events)
    print(f"Session ID: {session_id}")

    summary = _build_summary(events)
    print(f"Tool calls: {len(summary['tool_calls'])}")
    print(f"LLM calls: {len(summary['llm_calls'])}")

    log_text = log_file.read_text(encoding="utf-8")
    prompt = _build_judge_prompt(log_text, summary)
    print(f"Prompt length: {len(prompt)} chars")
    print("Calling LLM judge...")

    client = OpenRouterClient()
    response = await client.create_chat_completion(
        model=settings.tool_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.2,
    )

    content = response.choices[0].message.content or "{}"
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0]
    elif "```" in content:
        content = content.split("```")[1].split("```")[0]

    evaluation = json.loads(content.strip())
    return evaluation


if __name__ == "__main__":
    result = asyncio.run(evaluate_specific_log("logs/prompt_agent_20260116_154518.log"))
    print("\n=== EVALUATION RESULT ===")
    print(json.dumps(result, indent=2))
