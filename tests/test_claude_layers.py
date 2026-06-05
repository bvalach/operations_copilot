"""Tests for Claude-backed layers using fake clients only."""

from types import SimpleNamespace

import pytest

from core.explainer import ClaudeExplainer
from core.extractor import ClaudeExtractor
from core.models import (
    OperationalContext,
    RecommendedAction,
    Route,
    Severity,
    SupplierDelayExtract,
    TriageOutput,
)


class FakeMessages:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        return self.response


class FakeClient:
    def __init__(self, response):
        self.messages = FakeMessages(response)


def _extract_payload():
    return {
        "supplier_id": None,
        "supplier_name_raw": "BioCultivos Cantábrico",
        "material": None,
        "material_raw": "fermento láctico",
        "delay_hours": 48,
        "reason": "avería",
        "affected_skus": [],
        "alternative_mentioned": False,
        "alternative_cost_premium_pct": None,
        "source_excerpt": "fermento láctico sale con 48h de retraso",
    }


def _context_and_triage():
    extract = SupplierDelayExtract(**_extract_payload())
    context = OperationalContext(
        extract=extract,
        stock_days_remaining=0.7,
        any_affected_sku_in_mps=True,
        alternative_supplier_available=True,
        validation_errors=[],
    )
    triage = TriageOutput(
        affected_area=Route.production_planning,
        severity=Severity.high,
        recommended_action=RecommendedAction.evaluate_alternative_supplier,
        human_approval_required=True,
        rationale=["Stock below safety threshold"],
        fired_rules=["R_STOCK_BELOW_SAFETY"],
        active_flags=["stock_at_risk"],
        matched_decision_row=0,
        engine_version=1,
    )
    return context, triage


def test_claude_extractor_parses_tool_use_response_without_network():
    response = SimpleNamespace(
        content=[
            SimpleNamespace(type="tool_use", input=_extract_payload()),
        ]
    )
    fake_client = FakeClient(response)
    extractor = ClaudeExtractor(model="test-model")
    extractor._client = fake_client

    extract = extractor.extract("Aviso de retraso")

    assert extract.delay_hours == 48
    assert extract.material_raw == "fermento láctico"
    call = fake_client.messages.calls[0]
    assert call["model"] == "test-model"
    assert call["tool_choice"]["name"] == "extract_supplier_delay"
    assert call["tools"][0]["input_schema"]["required"] == [
        "supplier_name_raw",
        "material_raw",
        "delay_hours",
        "source_excerpt",
    ]


def test_claude_extractor_requires_tool_use_response():
    response = SimpleNamespace(content=[SimpleNamespace(type="text", text="no tool")])
    extractor = ClaudeExtractor(model="test-model")
    extractor._client = FakeClient(response)

    with pytest.raises(ValueError, match="No tool use response"):
        extractor.extract("Aviso de retraso")


def test_claude_explainer_parses_json_response_without_network():
    response = SimpleNamespace(
        content=[
            SimpleNamespace(
                text='{"executive_summary":"Resumen","supplier_email":"Correo","planning_note":"Nota"}'
            )
        ]
    )
    fake_client = FakeClient(response)
    explainer = ClaudeExplainer(model="test-model")
    explainer._client = fake_client
    context, triage = _context_and_triage()

    drafts = explainer.explain(context, triage)

    assert drafts == {
        "executive_summary": "Resumen",
        "supplier_email": "Correo",
        "planning_note": "Nota",
    }
    call = fake_client.messages.calls[0]
    assert call["model"] == "test-model"
    assert "Generate brief operational drafts" in call["messages"][0]["content"]


def test_claude_explainer_falls_back_to_summary_when_json_is_invalid():
    response = SimpleNamespace(content=[SimpleNamespace(text="Texto libre")])
    explainer = ClaudeExplainer(model="test-model")
    explainer._client = FakeClient(response)
    context, triage = _context_and_triage()

    drafts = explainer.explain(context, triage)

    assert drafts == {"executive_summary": "Texto libre"}
