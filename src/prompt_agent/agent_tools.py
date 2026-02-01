"""LangChain tool definitions for prompt optimization workflow."""

import asyncio
import json
import logging
import uuid
from typing import Any, Optional

from langchain_core.tools import tool

from prompt_agent.config import settings
from prompt_agent.llm.client import OpenRouterClient
from prompt_agent.logging_config import log_event
from prompt_agent.storage import ArtifactStore

logger = logging.getLogger("prompt_agent.agent.tools")
store = ArtifactStore()


def _format_inputs(inputs: dict[str, Any]) -> str:
    lines = ["Input variables:"]
    for key, value in inputs.items():
        lines.append(f"{key}: {value}")
    return "\n".join(lines)


@tool
async def save_prompt(
    content: str,
    notes: str = "",
    session_id: str = "default",
) -> dict:
    """Persist the latest prompt authored by the main agent.
    
    Args:
        content: The full prompt content to save
        notes: Optional notes about this prompt version
        session_id: Session identifier
        
    Returns:
        Dict with version number and session_id
    """
    store.create_session(session_id)
    version = store.save_prompt(session_id, content=content, notes=notes)
    logger.info(f"Saved prompt v{version} for session {session_id}")
    
    log_event(
        logger,
        "tool_result",
        level=logging.INFO,  # INFO for evaluator
        session_id=session_id,
        event_category="tool",
        tool="save_prompt",
        prompt_version=version,
        content_preview=content[:300],  # First 300 chars for evaluator
        content_length=len(content),
        has_variables="{" in content and "}" in content,  # Heuristic for variables
        notes=notes,
    )
    
    # Log full artifact snapshot for evaluator
    log_event(
        logger,
        "artifact_snapshot",
        level=logging.INFO,
        session_id=session_id,
        event_category="artifact",
        artifact_type="prompt",
        artifact_version=version,
        artifact_data={
            "content": content,
            "notes": notes,
            "length": len(content),
        }
    )
    
    return {"prompt_version": version, "session_id": session_id}


@tool
async def get_latest_prompt(
    session_id: str = "default",
) -> dict:
    """Fetch the latest prompt for the current session.
    
    Args:
        session_id: Session identifier
        
    Returns:
        Dict with prompt data or error
    """
    prompt = store.get_latest_artifact(session_id, "prompt")
    log_event(
        logger,
        "tool_result",
        level=logging.INFO,  # INFO for evaluator
        session_id=session_id,
        event_category="tool",
        tool="get_latest_prompt",
        success=bool(prompt),
        prompt=prompt,
    )
    return {"prompt": prompt}


@tool
async def generate_samples(
    instruction: str,
    n: int,
    session_id: str = "default",
) -> dict:
    """Generate n input samples based on instruction from the main agent.
    
    Args:
        instruction: Instructions for what kind of samples to generate
        n: Number of samples to generate
        session_id: Session identifier
        
    Returns:
        Dict with sample data
    """
    store.create_session(session_id)

    client = OpenRouterClient()
    log_event(
        logger,
        "tool_call",
        level=logging.INFO,  # INFO for evaluator
        session_id=session_id,
        event_category="tool",
        tool_name="generate_samples",
        tool_args={"instruction": instruction, "n": n},
    )
    prompt = f"""Generate {n} diverse input samples based on this instruction:

INSTRUCTION:
{instruction}

Output ONLY valid JSON with this structure:
{{
  "samples": [
    {{
      "id": "sample_001",
      "inputs": {{"var_name": "value"}},
      "description": "what this tests",
      "category": "typical|edge_case|stress_test"
    }}
  ]
}}

Requirements:
- Include typical, edge_case, and stress_test samples
- Ensure inputs are realistic and diverse
- Keep outputs concise"""

    response = await client.create_chat_completion(
        model=settings.tool_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7,
        max_tokens=40000,  # Support large batch generation
        session_id=session_id,
    )
    content = response.choices[0].message.content or "{}"
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0]
    elif "```" in content:
        content = content.split("```")[1].split("```")[0]

    data = json.loads(content.strip())
    samples = data.get("samples", [])
    version = store.save_samples(session_id, samples)
    logger.info(f"Generated {len(samples)} samples v{version} for session {session_id}")
    
    # Log sample distribution for evaluator
    categories = {}
    for s in samples:
        cat = s.get("category", "unknown")
        categories[cat] = categories.get(cat, 0) + 1
    
    log_event(
        logger,
        "tool_result",
        level=logging.INFO,  # INFO for evaluator
        session_id=session_id,
        tool="generate_samples",
        sample_version=version,
        num_samples=len(samples),
        category_distribution=categories,
        sample_preview=[{
            "id": s.get("id"),
            "category": s.get("category"),
            "description": s.get("description", "")[:100],  # First 100 chars
        } for s in samples[:5]],  # First 5 samples for context
    )
    
    # Log full artifact snapshot for evaluator
    log_event(
        logger,
        "artifact_snapshot",
        level=logging.INFO,
        session_id=session_id,
        artifact_type="samples",
        artifact_version=version,
        artifact_data={
            "samples": samples,
            "count": len(samples),
            "instruction": instruction,
        }
    )
    
    return {"sample_version": version, "samples": samples}


@tool
async def run_prompt_latest(
    model: Optional[str] = None,
    concurrency: int = 10,
    session_id: str = "default",
) -> dict:
    """Run the latest prompt with latest samples, in parallel.
    
    Args:
        model: Model to use for running (defaults to settings.default_run_model)
        concurrency: Max parallel requests
        session_id: Session identifier
        
    Returns:
        Dict with run results
    """
    prompt = store.get_latest_artifact(session_id, "prompt")
    samples = store.get_latest_artifact(session_id, "samples")
    if not prompt or not samples:
        log_event(
            logger,
            "tool_result",
            level=logging.INFO,  # INFO for evaluator
            session_id=session_id,
            event_category="tool",
            tool="run_prompt_latest",
            success=False,
            error="Missing prompt or samples",
        )
        return {"success": False, "error": "Missing prompt or samples"}

    prompt_content = prompt["content"]
    sample_list = samples["samples"]
    run_model = model or settings.default_run_model

    client = OpenRouterClient()
    semaphore = asyncio.Semaphore(concurrency)

    async def run_single(sample: dict[str, Any]) -> dict[str, Any]:
        async with semaphore:
            inputs = sample.get("inputs", {})
            messages = [
                {"role": "system", "content": prompt_content},
                {"role": "user", "content": _format_inputs(inputs)},
            ]
            response = await client.create_chat_completion(
                model=run_model,
                messages=messages,
                temperature=0.7,
                max_tokens=4096,  # Reasonable limit for prompt outputs
                session_id=session_id,
                suppress_detailed_logging=True,  # Don't flood logs with individual runs
            )
            output = response.choices[0].message.content or ""
            return {
                "id": sample.get("id"),
                "inputs": inputs,
                "output": output,
                "category": sample.get("category"),
            }

    results = await asyncio.gather(*[run_single(s) for s in sample_list])
    run_id = str(uuid.uuid4())
    store.save_run(
        session_id=session_id,
        run_id=run_id,
        prompt_version=prompt["_version"],
        sample_version=samples["_version"],
        model=run_model,
        outputs=results,
    )
    logger.info(f"Run {run_id} stored for session {session_id}")
    
    # Log summary with sample outputs for evaluator
    log_event(
        logger,
        "tool_result",
        level=logging.INFO,  # INFO level so evaluator sees it
        session_id=session_id,
        tool="run_prompt_latest",
        success=True,
        run_id=run_id,
        prompt_version=prompt["_version"],
        sample_version=samples["_version"],
        model=run_model,
        num_outputs=len(results),
        sample_outputs=results[:3] if len(results) > 3 else results,  # First 3 for evaluator
        output_lengths=[len(r.get('output', '')) for r in results],  # Length distribution
    )
    
    # Log full artifact snapshot for evaluator
    log_event(
        logger,
        "artifact_snapshot",
        level=logging.INFO,
        session_id=session_id,
        artifact_type="prompt_run",
        artifact_data={
            "run_id": run_id,
            "prompt_version": prompt["_version"],
            "sample_version": samples["_version"],
            "model": run_model,
            "outputs": results,  # Full outputs for evaluator
            "prompt_content": prompt_content,
        }
    )
    
    return {"success": True, "run_id": run_id, "outputs": results}


@tool
async def create_eval_criteria(
    instruction: str,
    session_id: str = "default",
) -> dict:
    """Create evaluation criteria from instruction and store as latest criteria.
    
    Args:
        instruction: Instructions for what criteria to create
        session_id: Session identifier
        
    Returns:
        Dict with criteria
    """
    store.create_session(session_id)

    client = OpenRouterClient()
    log_event(
        logger,
        "tool_call",
        level=logging.INFO,  # INFO for evaluator
        session_id=session_id,
        event_category="tool",
        tool_name="create_eval_criteria",
        tool_args={"instruction": instruction},
    )
    prompt = f"""Create evaluation criteria based on this instruction:

INSTRUCTION:
{instruction}

Output ONLY valid JSON:
{{
  "scoring_rubric": {{"criterion_1": 0.4, "criterion_2": 0.3, "criterion_3": 0.3}},
  "evaluation_instructions": "Detailed instructions...",
  "key_concerns": ["concern 1", "concern 2"],
  "success_criteria": ["criterion 1", "criterion 2"]
}}

Rules:
- scoring_rubric weights must sum to exactly 1.0
- Keep evaluation_instructions specific and actionable"""

    response = await client.create_chat_completion(
        model=settings.tool_model,
        messages=[{"role": "user", "content": prompt}],
        temperature=0.5,
        max_tokens=4096,  # Evaluation criteria can be detailed
        session_id=session_id,
    )
    content = response.choices[0].message.content or "{}"
    if "```json" in content:
        content = content.split("```json")[1].split("```")[0]
    elif "```" in content:
        content = content.split("```")[1].split("```")[0]

    criteria = json.loads(content.strip())
    store.save_eval_criteria(session_id, criteria)
    logger.info(f"Eval criteria stored for session {session_id}")
    
    log_event(
        logger,
        "tool_result",
        level=logging.INFO,  # INFO for evaluator
        session_id=session_id,
        tool="create_eval_criteria",
        scoring_rubric=criteria.get("scoring_rubric", {}),
        evaluation_instructions_preview=criteria.get("evaluation_instructions", "")[:200],
        key_concerns=criteria.get("key_concerns", []),
        success_criteria=criteria.get("success_criteria", []),
    )
    
    # Log full artifact snapshot for evaluator
    log_event(
        logger,
        "artifact_snapshot",
        level=logging.INFO,
        session_id=session_id,
        artifact_type="eval_criteria",
        artifact_data=criteria
    )
    
    return {"criteria": criteria}


@tool
async def run_eval_latest(
    session_id: str = "default",
) -> dict:
    """Evaluate the latest unevaluated runs using stored criteria.
    
    Args:
        session_id: Session identifier
        
    Returns:
        Dict with evaluation results
    """
    criteria = store.get_eval_criteria(session_id)
    if not criteria:
        log_event(
            logger,
            "tool_result",
            level=logging.INFO,  # INFO for evaluator
            session_id=session_id,
            event_category="tool",
            tool="run_eval_latest",
            success=False,
            error="No eval criteria set",
        )
        return {"success": False, "error": "No eval criteria set"}

    pending_runs = store.get_pending_runs(session_id)
    if not pending_runs:
        log_event(
            logger,
            "tool_result",
            level=logging.INFO,  # INFO for evaluator
            session_id=session_id,
            event_category="tool",
            tool="run_eval_latest",
            success=True,
            message="No pending runs to evaluate",
        )
        return {"success": True, "message": "No pending runs to evaluate"}

    client = OpenRouterClient()
    results = []

    for run in pending_runs:
        run_results = []
        logger.info(f"Evaluating run {run.run_id} with {len(run.outputs)} outputs")
        
        for idx, item in enumerate(run.outputs):
            # Log what we're evaluating for debugging
            logger.debug(f"Evaluating output {idx+1}/{len(run.outputs)}: "
                        f"id={item.get('id')}, "
                        f"category={item.get('category')}, "
                        f"input_keys={list(item.get('inputs', {}).keys())}, "
                        f"output_length={len(item.get('output', ''))}")
            
            eval_prompt = f"""Evaluate this output based on the criteria. Be critical and specific in your scoring.

CRITERIA:
{json.dumps(criteria, indent=2)}

INPUTS (what the prompt received):
{json.dumps(item.get('inputs', {}), indent=2)}

OUTPUT (what the prompt generated):
{item.get('output', '')}

INSTRUCTIONS:
1. Score from 0-100 based on the criteria weights
2. Be discriminating - not everything deserves a high score
3. Look for specific issues like:
   - Incorrect classification
   - Missing or weak justification
   - Format violations
   - Logical inconsistencies
4. Provide specific, actionable feedback

Return ONLY valid JSON:
{{
  "score": 0-100,
  "issues": ["specific issue 1", "specific issue 2"],
  "notes": "detailed justification for the score"
}}"""

            response = await client.create_chat_completion(
                model=settings.tool_model,
                messages=[{"role": "user", "content": eval_prompt}],
                temperature=0.5,  # Increased from 0.3 for more varied evaluations
                max_tokens=2048,  # Eval results should be concise
                session_id=session_id,
                suppress_detailed_logging=True,  # Don't flood logs with individual evals
            )
            content = response.choices[0].message.content or "{}"
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            
            try:
                eval_result = json.loads(content.strip())
                score = eval_result.get("score", 0)
                
                # Log each evaluation result at INFO level for evaluator
                log_event(
                    logger,
                    "evaluation_result",
                    level=logging.INFO,
                    session_id=session_id,
                    output_id=item.get("id"),
                    output_category=item.get("category"),
                    score=score,
                    issues=eval_result.get("issues", []),
                    notes_preview=eval_result.get("notes", "")[:200],  # First 200 chars
                )
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse eval result for output {idx+1}: {e}")
                eval_result = {"score": 0, "issues": ["JSON parse error"], "notes": str(e)}
                score = 0
                
                # Log parse failure
                log_event(
                    logger,
                    "evaluation_error",
                    level=logging.ERROR,
                    session_id=session_id,
                    output_id=item.get("id"),
                    error="JSON parse error",
                    raw_content=content[:500],  # First 500 chars of failed parse
                )
            
            run_results.append(
                {
                    "id": item.get("id"),
                    "score": score,
                    "issues": eval_result.get("issues", []),
                    "notes": eval_result.get("notes", ""),
                }
            )

        summary = {
            "run_id": run.run_id,
            "prompt_version": run.prompt_version,
            "sample_version": run.sample_version,
            "model": run.model,
            "results": run_results,
        }
        store.save_eval_result(session_id, run.run_id, summary)
        store.mark_run_evaluated(run.run_id)
        results.append(summary)

    logger.info(f"Evaluated {len(results)} run(s) for session {session_id}")
    
    # Calculate comprehensive statistics for evaluator
    all_scores = []
    category_scores = {}
    
    for r in results:
        for item in r["results"]:
            score = item["score"]
            all_scores.append(score)
            
            # Track by category if available
            sample_id = item.get("id", "")
            # Category might be in the id or we extract from notes
            category = "unknown"
            if "partnership" in str(item.get("notes", "")).lower():
                category = "partnership"
            elif "spam" in str(item.get("notes", "")).lower():
                category = "spam"
            elif "other" in str(item.get("notes", "")).lower():
                category = "other"
            
            if category not in category_scores:
                category_scores[category] = []
            category_scores[category].append(score)
    
    avg_score = sum(all_scores) / len(all_scores) if all_scores else 0
    min_score = min(all_scores) if all_scores else 0
    max_score = max(all_scores) if all_scores else 0
    
    # Identify failures (score < 60)
    failures = [item for r in results for item in r["results"] if item["score"] < 60]
    
    # Log comprehensive summary for evaluator
    log_event(
        logger,
        "tool_result",
        level=logging.INFO,  # INFO level for evaluator
        session_id=session_id,
        tool="run_eval_latest",
        success=True,
        num_runs=len(results),
        run_ids=[r["run_id"] for r in results],
        total_outputs_evaluated=len(all_scores),
        avg_score=round(avg_score, 1),
        min_score=min_score,
        max_score=max_score,
        score_distribution={
            "excellent": len([s for s in all_scores if s >= 90]),
            "good": len([s for s in all_scores if 75 <= s < 90]),
            "fair": len([s for s in all_scores if 60 <= s < 75]),
            "poor": len([s for s in all_scores if s < 60]),
        },
        category_averages={k: round(sum(v)/len(v), 1) for k, v in category_scores.items() if v},
        num_failures=len(failures),
        failure_examples=failures[:3] if failures else [],  # First 3 failures for context
        top_issues=[item["issues"][0] if item.get("issues") else "None" 
                   for r in results for item in r["results"][:3]],  # Common issues
    )
     
    # Log full artifact snapshot for evaluator
    log_event(
        logger,
        "artifact_snapshot",
        level=logging.INFO,
        session_id=session_id,
        artifact_type="evaluation_results",
        artifact_data={
            "evaluations": results,
            "statistics": {
                "avg_score": round(avg_score, 1),
                "min_score": min_score,
                "max_score": max_score,
                "total_outputs": len(all_scores),
                "failures": failures,
            }
        }
    )
    
    return {"success": True, "evaluations": results}


@tool
async def get_artifact_summary(
    session_id: str = "default",
) -> dict:
    """Return a summary of latest artifacts for session context.
    
    Args:
        session_id: Session identifier
        
    Returns:
        Dict with artifact summary
    """
    summary = store.get_summary(session_id)
    log_event(
        logger,
        "tool_result",
        level=logging.INFO,  # INFO for evaluator
        session_id=session_id,
        event_category="tool",
        tool="get_artifact_summary",
        summary=summary,
    )
    return summary
