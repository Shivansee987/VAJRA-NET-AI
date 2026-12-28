import json
import sys
from pathlib import Path

from app.services.evaluation import evaluate_records


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.evaluate_models <labeled-evaluation.jsonl>", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    try:
        records = [
            json.loads(line)
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        result = evaluate_records(records)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"Evaluation failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
