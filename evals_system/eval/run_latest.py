"""Run evaluation on the latest session log."""

import asyncio
import json
import sys

from evals_system.eval.log_evaluator import evaluate_latest_log


async def main() -> None:
    result = await evaluate_latest_log()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit(130)
