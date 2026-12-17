"""Export the Plan JSON schema to /docs/plan.schema.json.

The frontend and the LLM prompts will consume this file in later phases.
Run from the backend directory:

    python -m app.scripts.export_schema
"""
from __future__ import annotations

import json
from pathlib import Path

from ..models.plan import Plan


def main() -> None:
    schema = Plan.model_json_schema()
    # Walk up: app/scripts/export_schema.py -> app/scripts -> app -> backend -> repo
    out = Path(__file__).resolve().parents[3] / "docs" / "plan.schema.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
