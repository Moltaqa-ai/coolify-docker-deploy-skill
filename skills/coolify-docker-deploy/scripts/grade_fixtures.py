#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = ["pyyaml>=6.0"]
# ///
"""
Grade golden examples and the broken-compose regression fixture.

Usage (from skill package root):
    python3 scripts/grade_fixtures.py
    python3 scripts/grade_fixtures.py --json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS_DIR))

from validate_deploy import validate_compose, validate_directory  # noqa: E402

SKILL_ROOT = SCRIPTS_DIR.parent
EXAMPLES_ROOT = SKILL_ROOT / "assets" / "examples"
BROKEN_COMPOSE = SKILL_ROOT / "evals" / "files" / "broken-compose.yml"

BROKEN_MUST_CONTAIN = (
    "without '*' anchor reference",
    ":latest",
    "Missing 'cpus' limit",
    "restart: \"no\"",
    "exclude_from_hc: true",
    "MYSQL_*",
    "/var/lib/mysql",
)


def grade_goldens() -> list[dict]:
    results: list[dict] = []
    if not EXAMPLES_ROOT.is_dir():
        return [
            {
                "id": "goldens",
                "ok": False,
                "detail": f"Missing examples directory: {EXAMPLES_ROOT}",
            }
        ]
    for example_dir in sorted(p for p in EXAMPLES_ROOT.iterdir() if p.is_dir()):
        errors, warnings, status = validate_directory(example_dir, production=False)
        ok = status == 0 and not errors
        results.append(
            {
                "id": f"golden:{example_dir.name}",
                "ok": ok,
                "detail": (
                    "passed"
                    if ok
                    else f"status={status} blockers={len(errors)} warns={len(warnings)}: "
                    + "; ".join(errors[:3])
                ),
            }
        )
    return results


def grade_broken_fixture() -> dict:
    errors, _warnings = validate_compose(BROKEN_COMPOSE)
    joined = "\n".join(errors)
    missing = [frag for frag in BROKEN_MUST_CONTAIN if frag not in joined]
    ok = len(errors) > 1 and not missing
    return {
        "id": "regression:broken-compose-full-pass",
        "ok": ok,
        "detail": (
            f"errors={len(errors)}"
            if ok
            else f"missing fragments={missing}; errors={len(errors)}"
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Grade Coolify skill fixtures.")
    parser.add_argument("--json", action="store_true", help="Emit JSON grade report.")
    args = parser.parse_args()

    results = grade_goldens()
    results.append(grade_broken_fixture())
    failed = [r for r in results if not r["ok"]]
    report = {
        "ok": not failed,
        "passed": len(results) - len(failed),
        "failed": len(failed),
        "results": results,
    }

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for item in results:
            mark = "PASS" if item["ok"] else "FAIL"
            print(f"[{mark}] {item['id']}: {item['detail']}")
        print(
            f"\nFixture grade: {report['passed']} passed, {report['failed']} failed."
        )
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
