"""Tests for the decision engine: reproducibility and correctness."""

import pytest

from core.decision_engine import (
    decide,
    evaluate_rules,
    load_rules,
    match_decision,
    validate_rule_config,
)
from core.models import (
    MaterialCriticality,
    MaterialInfo,
    OperationalContext,
    RecommendedAction,
    Route,
    Severity,
    SupplierDelayExtract,
    SupplierInfo,
)


def _make_context(
    delay_hours: int = 48,
    stock_days: float = 0.7,
    safety_stock_days: int = 2,
    in_mps: bool = True,
    criticality: str = "high",
    cold_chain: bool = True,
    alt_available: bool = True,
) -> OperationalContext:
    """Helper to build an OperationalContext for testing."""
    extract = SupplierDelayExtract(
        supplier_id="SUP-FERM-01",
        supplier_name_raw="BioCultivos Cantábrico",
        material="fermento_lactico",
        material_raw="fermento láctico",
        delay_hours=delay_hours,
        reason="avería",
        affected_skus=["YOG-NAT-125"],
        alternative_mentioned=False,
        source_excerpt="retraso de 48h en fermento láctico",
    )

    material_info = MaterialInfo(
        material="fermento_lactico",
        name="Fermento láctico",
        used_in=["YOG-NAT-125"],
        cold_chain=cold_chain,
        lead_time_days=3,
        safety_stock_days=safety_stock_days,
        criticality=MaterialCriticality(criticality),
    )

    supplier_info = SupplierInfo(
        supplier_id="SUP-FERM-01",
        name="BioCultivos Cantábrico",
        supplies=["fermento_lactico"],
        has_alternative="SUP-FERM-02" if alt_available else None,
    )

    return OperationalContext(
        extract=extract,
        material_info=material_info,
        supplier_info=supplier_info,
        stock_days_remaining=stock_days,
        any_affected_sku_in_mps=in_mps,
        alternative_supplier_available=alt_available,
        validation_errors=[],
    )


class TestReproducibility:
    """The decision engine must be 100% deterministic."""

    def test_same_input_same_output(self):
        """Same context must produce identical output every time."""
        ctx = _make_context()
        out1 = decide(ctx)
        out2 = decide(ctx)
        assert out1 == out2

    def test_reproducibility_across_runs(self):
        """Multiple runs must all match."""
        ctx = _make_context()
        outputs = [decide(ctx) for _ in range(10)]
        assert all(o == outputs[0] for o in outputs)


class TestCriticalCase:
    """Critical case: delay + stock at risk + MPS + material critical."""

    def test_severity_high(self):
        ctx = _make_context(delay_hours=48, stock_days=0.7, in_mps=True, criticality="high")
        out = decide(ctx)
        assert out.severity == Severity.high

    def test_route_production_planning(self):
        ctx = _make_context(delay_hours=48, stock_days=0.7, in_mps=True, criticality="high")
        out = decide(ctx)
        assert out.affected_area == Route.production_planning

    def test_action_evaluate_alternative(self):
        ctx = _make_context(delay_hours=48, stock_days=0.7, in_mps=True, criticality="high")
        out = decide(ctx)
        assert out.recommended_action == RecommendedAction.evaluate_alternative_supplier

    def test_human_approval_required(self):
        ctx = _make_context(delay_hours=48, stock_days=0.7, in_mps=True, criticality="high")
        out = decide(ctx)
        assert out.human_approval_required is True

    def test_fired_rules_include_key_rules(self):
        ctx = _make_context(delay_hours=48, stock_days=0.7, in_mps=True, criticality="high")
        out = decide(ctx)
        assert "R_DELAY_OVER_24H" in out.fired_rules
        assert "R_STOCK_BELOW_SAFETY" in out.fired_rules
        assert "R_SKU_IN_MPS" in out.fired_rules
        assert "R_MATERIAL_CRITICAL" in out.fired_rules

    def test_trace_completeness(self):
        """Every output must have full traceability."""
        ctx = _make_context()
        out = decide(ctx)
        assert len(out.fired_rules) > 0
        assert len(out.active_flags) > 0
        assert out.matched_decision_row >= 0
        assert out.engine_version >= 1


class TestLowSeverityCase:
    """Low severity: short delay, stock ok, no production impact."""

    def test_severity_low(self):
        ctx = _make_context(delay_hours=6, stock_days=15.0, in_mps=False, criticality="medium", cold_chain=False)
        out = decide(ctx)
        assert out.severity == Severity.low

    def test_route_procurement(self):
        ctx = _make_context(delay_hours=6, stock_days=15.0, in_mps=False, criticality="medium", cold_chain=False)
        out = decide(ctx)
        assert out.affected_area == Route.procurement

    def test_action_monitor(self):
        ctx = _make_context(delay_hours=6, stock_days=15.0, in_mps=False, criticality="medium", cold_chain=False)
        out = decide(ctx)
        assert out.recommended_action == RecommendedAction.monitor

    def test_no_human_approval(self):
        ctx = _make_context(delay_hours=6, stock_days=15.0, in_mps=False, criticality="medium", cold_chain=False)
        out = decide(ctx)
        assert out.human_approval_required is False


class TestNeedsMoreInfo:
    """Invalid context should produce needs_more_info."""

    def test_invalid_context_needs_more_info(self):
        ctx = _make_context()
        ctx.validation_errors = ["Missing source_excerpt"]
        out = decide(ctx)
        assert out.needs_more_info is True

    def test_invalid_context_has_empty_rules(self):
        ctx = _make_context()
        ctx.validation_errors = ["Some error"]
        out = decide(ctx)
        assert out.fired_rules == []


class TestRuleEvaluation:
    """Unit tests for individual rules."""

    def test_delay_over_24h(self):
        ctx = _make_context(delay_hours=25)
        data = load_rules()
        _, flags = evaluate_rules(ctx, data["rules"])
        assert "delay_significant" in flags

    def test_delay_under_24h(self):
        ctx = _make_context(delay_hours=12)
        data = load_rules()
        _, flags = evaluate_rules(ctx, data["rules"])
        assert "delay_significant" not in flags

    def test_stock_below_safety(self):
        ctx = _make_context(stock_days=0.5, safety_stock_days=2)
        data = load_rules()
        _, flags = evaluate_rules(ctx, data["rules"])
        assert "stock_at_risk" in flags

    def test_stock_above_safety(self):
        ctx = _make_context(stock_days=5.0, safety_stock_days=2)
        data = load_rules()
        _, flags = evaluate_rules(ctx, data["rules"])
        assert "stock_at_risk" not in flags

    def test_sku_in_mps(self):
        ctx = _make_context(in_mps=True)
        data = load_rules()
        _, flags = evaluate_rules(ctx, data["rules"])
        assert "production_impact" in flags

    def test_sku_not_in_mps(self):
        ctx = _make_context(in_mps=False)
        data = load_rules()
        _, flags = evaluate_rules(ctx, data["rules"])
        assert "production_impact" not in flags


class TestRuleConfigValidation:
    """Rule configuration should fail fast on unsafe definitions."""

    def _rules(self):
        return {
            "rules": [
                {
                    "id": "R_ONE",
                    "when": [{"field": "extract.delay_hours", "op": ">", "value": 24}],
                    "sets": {"flags": ["delay_significant"]},
                },
                {
                    "id": "R_TWO",
                    "when": [{"field": "stock_days_remaining", "op": "<", "value": 1}],
                    "sets": {"flags": ["stock_at_risk"]},
                },
            ]
        }

    def _decision(self):
        return {
            "decision_table": [
                {
                    "when_flags": ["delay_significant", "stock_at_risk"],
                    "severity": "high",
                    "recommended_action": "expedite_or_reschedule",
                    "route": "production_planning",
                    "human_approval_required": True,
                }
            ],
            "default": {
                "severity": "low",
                "recommended_action": "monitor",
                "route": "procurement",
                "human_approval_required": False,
            },
        }

    def test_duplicate_rule_ids_fail(self):
        rules = self._rules()
        rules["rules"][1]["id"] = "R_ONE"

        with pytest.raises(ValueError, match="Duplicate rule id"):
            validate_rule_config(rules, self._decision())

    def test_unknown_operator_fails(self):
        rules = self._rules()
        rules["rules"][0]["when"][0]["op"] = "contains"

        with pytest.raises(ValueError, match="unsupported operator"):
            validate_rule_config(rules, self._decision())

    def test_unknown_decision_flag_fails(self):
        decision = self._decision()
        decision["decision_table"][0]["when_flags"] = ["missing_flag"]

        with pytest.raises(ValueError, match="unknown flags"):
            validate_rule_config(self._rules(), decision)

    def test_unreachable_decision_row_fails(self):
        decision = self._decision()
        decision["decision_table"] = [
            {
                "when_flags": ["delay_significant"],
                "severity": "low",
                "recommended_action": "monitor",
                "route": "procurement",
                "human_approval_required": False,
            },
            {
                "when_flags": ["delay_significant", "stock_at_risk"],
                "severity": "high",
                "recommended_action": "expedite_or_reschedule",
                "route": "production_planning",
                "human_approval_required": True,
            },
        ]

        with pytest.raises(ValueError, match="unreachable"):
            validate_rule_config(self._rules(), decision)

    def test_invalid_yaml_config_fails_when_loaded(self, tmp_path):
        rules_file = tmp_path / "supplier_delay.yaml"
        decision_file = tmp_path / "supplier_delay.decision.yaml"

        rules_file.write_text(
            """
meta:
  module: supplier_delay
  version: 1
rules:
  - id: R_BAD
    when:
      - field: extract.delay_hours
        op: contains
        value: 24
    sets:
      flags: [delay_significant]
""",
            encoding="utf-8",
        )
        decision_file.write_text(
            """
decision_table:
  - when_flags: [delay_significant]
    severity: low
    recommended_action: monitor
    route: procurement
    human_approval_required: false
default:
  severity: low
  recommended_action: monitor
  route: procurement
  human_approval_required: false
""",
            encoding="utf-8",
        )

        with pytest.raises(ValueError, match="unsupported operator"):
            load_rules(rules_dir=tmp_path)
