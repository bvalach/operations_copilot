"""Decision engine: deterministic rule evaluation.

Loads YAML rules, evaluates conditions against OperationalContext,
activates flags, and matches the decision table to produce TriageOutput.

100% deterministic: same context → same output, always.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from core.models import (
    OperationalContext,
    RecommendedAction,
    Route,
    Severity,
    TriageOutput,
)

# Default rules directory
_RULES_DIR = Path(__file__).parent.parent / "rules"
_SUPPORTED_OPERATORS = {">", ">=", "<", "<=", "==", "!=", "in", "not_in", "exists"}
_DECISION_REQUIRED_FIELDS = {
    "when_flags",
    "severity",
    "recommended_action",
    "route",
    "human_approval_required",
}


# ---------------------------------------------------------------------------
# Rule loading
# ---------------------------------------------------------------------------

def load_rules(module: str = "supplier_delay", rules_dir: Path | None = None) -> dict:
    """Load rules and decision table from YAML files."""
    base = rules_dir or _RULES_DIR
    rules_path = base / f"{module}.yaml"
    decision_path = base / f"{module}.decision.yaml"

    with open(rules_path, encoding="utf-8") as f:
        rules_data = yaml.safe_load(f)

    with open(decision_path, encoding="utf-8") as f:
        decision_data = yaml.safe_load(f)

    validate_rule_config(rules_data, decision_data)

    return {
        "rules": rules_data,
        "decision": decision_data,
    }


def validate_rule_config(rules_data: dict, decision_data: dict) -> None:
    """Validate rule and decision-table configuration before evaluation."""
    if not isinstance(rules_data.get("rules"), list):
        raise ValueError("Rules config must contain a 'rules' list")

    seen_ids: set[str] = set()
    produced_flags: set[str] = set()
    for rule in rules_data["rules"]:
        rule_id = rule.get("id")
        if not rule_id:
            raise ValueError("Every rule must have an id")
        if rule_id in seen_ids:
            raise ValueError(f"Duplicate rule id: {rule_id}")
        seen_ids.add(rule_id)

        conditions = rule.get("when")
        if not isinstance(conditions, list) or not conditions:
            raise ValueError(f"Rule {rule_id} must define at least one condition")

        for condition in conditions:
            op = condition.get("op")
            if op not in _SUPPORTED_OPERATORS:
                raise ValueError(f"Rule {rule_id} uses unsupported operator: {op}")
            if "field" not in condition:
                raise ValueError(f"Rule {rule_id} has a condition without field")
            if op != "exists":
                has_value = "value" in condition
                has_value_from = "value_from" in condition
                if has_value == has_value_from:
                    raise ValueError(
                        f"Rule {rule_id} condition must define exactly one of "
                        "'value' or 'value_from'"
                    )

        produced_flags.update(rule.get("sets", {}).get("flags", []))

    table = decision_data.get("decision_table")
    if not isinstance(table, list):
        raise ValueError("Decision config must contain a 'decision_table' list")

    earlier_rows: list[set[str]] = []
    for index, row in enumerate(table):
        missing = _DECISION_REQUIRED_FIELDS - set(row)
        if missing:
            missing_str = ", ".join(sorted(missing))
            raise ValueError(f"Decision row {index} is missing: {missing_str}")

        flags = set(row["when_flags"])
        unknown_flags = flags - produced_flags
        if unknown_flags:
            unknown_str = ", ".join(sorted(unknown_flags))
            raise ValueError(f"Decision row {index} references unknown flags: {unknown_str}")

        for previous_index, previous_flags in enumerate(earlier_rows):
            if previous_flags.issubset(flags):
                raise ValueError(
                    f"Decision row {index} is unreachable because row "
                    f"{previous_index} matches first"
                )
        earlier_rows.append(flags)


# ---------------------------------------------------------------------------
# Condition evaluation
# ---------------------------------------------------------------------------

def _resolve_field(context: OperationalContext, field: str) -> Any:
    """Resolve a dotted field path against the OperationalContext.

    Supports paths like:
    - extract.delay_hours
    - stock_days_remaining
    - material_info.safety_stock_days
    - any_affected_sku_in_mps
    """
    # Special computed fields
    if field == "material_info.lead_time_days_hours":
        if context.material_info:
            return context.material_info.lead_time_days * 24
        return None

    parts = field.split(".")
    obj: Any = context

    for part in parts:
        if obj is None:
            return None
        if hasattr(obj, part):
            obj = getattr(obj, part)
        elif isinstance(obj, dict):
            obj = obj.get(part)
        else:
            return None

    return obj


def _evaluate_condition(
    context: OperationalContext,
    condition: dict,
) -> bool:
    """Evaluate a single condition against the context.

    Supports operators: >, >=, <, <=, ==, !=, in, not_in, exists
    """
    field_value = _resolve_field(context, condition["field"])
    op = condition["op"]

    # Get the comparison value
    if "value_from" in condition:
        compare_value = _resolve_field(context, condition["value_from"])
    else:
        compare_value = condition["value"]

    # Handle None values
    if field_value is None:
        if op == "exists":
            return False
        return False

    # Evaluate
    if op == ">":
        return field_value > compare_value
    elif op == ">=":
        return field_value >= compare_value
    elif op == "<":
        return field_value < compare_value
    elif op == "<=":
        return field_value <= compare_value
    elif op == "==":
        return field_value == compare_value
    elif op == "!=":
        return field_value != compare_value
    elif op == "in":
        return field_value in compare_value
    elif op == "not_in":
        return field_value not in compare_value
    elif op == "exists":
        return field_value is not None
    else:
        raise ValueError(f"Unknown operator: {op}")


# ---------------------------------------------------------------------------
# Rule evaluation
# ---------------------------------------------------------------------------

def evaluate_rules(
    context: OperationalContext,
    rules_data: dict,
) -> tuple[list[str], list[str]]:
    """Evaluate all rules and return (fired_rule_ids, active_flags)."""
    fired_rules: list[str] = []
    active_flags: list[str] = []

    for rule in rules_data["rules"]:
        # All conditions in 'when' are ANDed
        all_match = True
        for condition in rule["when"]:
            if not _evaluate_condition(context, condition):
                all_match = False
                break

        if all_match:
            fired_rules.append(rule["id"])
            for flag in rule.get("sets", {}).get("flags", []):
                if flag not in active_flags:
                    active_flags.append(flag)

    return fired_rules, active_flags


# ---------------------------------------------------------------------------
# Decision table matching
# ---------------------------------------------------------------------------

def match_decision(
    active_flags: list[str],
    decision_data: dict,
) -> tuple[dict, int]:
    """Match active flags against the decision table.

    Returns (matched_row, row_index). Falls back to default if no match.
    """
    table = decision_data["decision_table"]
    flags_set = set(active_flags)

    for i, row in enumerate(table):
        required = set(row["when_flags"])
        if required.issubset(flags_set):
            return row, i

    # No match — use default
    default = decision_data["default"]
    return default, -1


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def decide(
    context: OperationalContext,
    module: str = "supplier_delay",
    rules_dir: Path | None = None,
) -> TriageOutput:
    """Run the full decision pipeline.

    Args:
        context: Validated operational context.
        module: Module name (e.g., 'supplier_delay').
        rules_dir: Override rules directory.

    Returns:
        TriageOutput with severity, route, action and traceability.
    """
    # Handle invalid context
    if not context.is_valid:
        return TriageOutput(
            incident_type="supply_delay",
            affected_area=Route.procurement,
            severity=Severity.low,
            recommended_action=RecommendedAction.monitor,
            human_approval_required=True,
            rationale=["Validation failed — manual review required"],
            fired_rules=[],
            active_flags=[],
            matched_decision_row=-1,
            engine_version=1,
            needs_more_info=True,
        )

    # Load rules
    data = load_rules(module, rules_dir)
    engine_version = data["rules"]["meta"]["version"]

    # Evaluate rules
    fired_rules, active_flags = evaluate_rules(context, data["rules"])

    # Match decision table
    row, row_index = match_decision(active_flags, data["decision"])

    return TriageOutput(
        incident_type="supply_delay",
        affected_area=Route(row["route"]),
        severity=Severity(row["severity"]),
        recommended_action=RecommendedAction(row["recommended_action"]),
        human_approval_required=row.get("human_approval_required", False),
        rationale=row.get("rationale", []),
        fired_rules=fired_rules,
        active_flags=active_flags,
        matched_decision_row=row_index,
        engine_version=engine_version,
        needs_more_info=False,
    )
