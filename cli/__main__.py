"""CLI entry point for the triage pipeline.

Usage:
    python -m cli triage <case_file>
    python -m cli evaluate <golden_dir>
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from core.extractor import MockExtractor
from core.explainer import MockExplainer
from core.pipeline import triage_from_file


def _load_golden_extract(case_path: Path) -> dict | None:
    """Load the expected extract for a golden case, if available."""
    expected_path = case_path.parent.parent / "expected" / f"{case_path.stem}.json"
    if case_path.parent.name != "cases" or not expected_path.exists():
        return None

    with open(expected_path, encoding="utf-8") as f:
        data = json.load(f)
    return data.get("extract")


def cmd_triage(args: argparse.Namespace) -> int:
    """Process a single case file."""
    case_path = Path(args.case)
    if not case_path.exists():
        print(f"Error: file not found: {case_path}", file=sys.stderr)
        return 1

    extract_data = _load_golden_extract(case_path)
    if extract_data is None:
        print(
            "Error: no mock extract found for this case. "
            "Use a file under data/synthetic/golden/cases/ with a matching "
            "expected/<case>.json fixture.",
            file=sys.stderr,
        )
        return 1

    extractor = MockExtractor({case_path.stem: extract_data})
    explainer = MockExplainer()

    context, output = triage_from_file(case_path, extractor, explainer)

    result = {
        "case": case_path.stem,
        "context": {
            "extract": context.extract.model_dump(),
            "stock_days_remaining": context.stock_days_remaining,
            "any_affected_sku_in_mps": context.any_affected_sku_in_mps,
            "alternative_supplier_available": context.alternative_supplier_available,
            "is_valid": context.is_valid,
            "validation_errors": context.validation_errors,
        },
        "triage": output.model_dump(),
    }

    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


def cmd_evaluate(args: argparse.Namespace) -> int:
    """Run the golden set evaluation."""
    golden_dir = Path(args.golden_dir)
    if not golden_dir.exists():
        print(f"Error: directory not found: {golden_dir}", file=sys.stderr)
        return 1

    cases_dir = golden_dir / "cases"
    expected_dir = golden_dir / "expected"

    if not cases_dir.exists() or not expected_dir.exists():
        print(f"Error: golden dir must have cases/ and expected/ subdirs", file=sys.stderr)
        return 1

    results = []
    passed = 0
    failed = 0

    for case_file in sorted(cases_dir.glob("*.txt")):
        case_name = case_file.stem
        expected_file = expected_dir / f"{case_name}.json"

        if not expected_file.exists():
            print(f"SKIP: {case_name} (no expected file)")
            continue

        with open(expected_file, encoding="utf-8") as f:
            expected = json.load(f)

        # Build mock extractor with the expected extract
        extract_data = expected.get("extract", {})
        extractor = MockExtractor({case_name: extract_data})
        explainer = MockExplainer()

        context, output = triage_from_file(case_file, extractor, explainer)

        # Compare against expected
        exp_triage = expected.get("expected_triage", {})
        exp_context = expected.get("expected_context", {})

        errors = []

        # Check triage fields
        for field in [
            "severity",
            "affected_area",
            "recommended_action",
            "human_approval_required",
            "matched_decision_row",
            "needs_more_info",
        ]:
            expected_val = exp_triage.get(field)
            actual_val = getattr(output, field)
            if hasattr(actual_val, "value"):
                actual_val = actual_val.value
            if expected_val is not None and actual_val != expected_val:
                errors.append(f"{field}: expected {expected_val}, got {actual_val}")

        # Check fired_rules (order-independent)
        expected_rules = set(exp_triage.get("fired_rules", []))
        actual_rules = set(output.fired_rules)
        if expected_rules != actual_rules:
            errors.append(f"fired_rules: expected {sorted(expected_rules)}, got {sorted(actual_rules)}")

        expected_flags = set(exp_triage.get("active_flags", []))
        actual_flags = set(output.active_flags)
        if expected_flags != actual_flags:
            errors.append(f"active_flags: expected {sorted(expected_flags)}, got {sorted(actual_flags)}")

        # Check context fields
        for field in [
            "is_valid",
            "supplier_id",
            "material",
            "stock_days_remaining",
            "any_affected_sku_in_mps",
            "alternative_supplier_available",
            "alternative_cost_premium_pct",
        ]:
            if field in exp_context:
                expected_val = exp_context[field]
                if field in ("supplier_id", "material"):
                    actual_val = getattr(context.extract, field)
                else:
                    actual_val = getattr(context, field)
                if actual_val != expected_val:
                    errors.append(f"context.{field}: expected {expected_val}, got {actual_val}")

        for expected_error in exp_context.get("validation_errors_contains", []):
            if not any(expected_error in error for error in context.validation_errors):
                errors.append(
                    "context.validation_errors: expected an error containing "
                    f"{expected_error!r}, got {context.validation_errors}"
                )

        if errors:
            failed += 1
            results.append({"case": case_name, "status": "FAIL", "errors": errors})
            print(f"FAIL: {case_name}")
            for err in errors:
                print(f"  - {err}")
        else:
            passed += 1
            results.append({"case": case_name, "status": "PASS"})
            print(f"PASS: {case_name}")

    # Summary
    total = passed + failed
    print(f"\n{'='*50}")
    print(f"Results: {passed}/{total} passed, {failed} failed")

    if args.report:
        report_path = Path(args.report)
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump({
                "summary": {"total": total, "passed": passed, "failed": failed},
                "results": results,
            }, f, indent=2)
        print(f"Report written to: {report_path}")

    return 0 if failed == 0 else 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="AgriFood Auditable AI Operations Triage",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    # triage command
    triage_parser = subparsers.add_parser("triage", help="Process a single case")
    triage_parser.add_argument("case", help="Path to case text file")

    # evaluate command
    eval_parser = subparsers.add_parser("evaluate", help="Run golden set evaluation")
    eval_parser.add_argument("golden_dir", help="Path to golden set directory")
    eval_parser.add_argument("--report", help="Write JSON report to file")

    args = parser.parse_args()

    if args.command == "triage":
        return cmd_triage(args)
    elif args.command == "evaluate":
        return cmd_evaluate(args)

    return 0


if __name__ == "__main__":
    sys.exit(main())
