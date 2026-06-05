"""Explainer: protocol + mock for generating human-readable drafts.

The explainer takes a TriageOutput and produces human-readable drafts
(supplier email, planning note, etc.). Like the extractor, it's an LLM
layer that can be mocked for testing.
"""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from core.models import OperationalContext, TriageOutput


@runtime_checkable
class Explainer(Protocol):
    """Protocol for LLM-based explanation and draft generation."""

    def explain(
        self,
        context: OperationalContext,
        triage: TriageOutput,
    ) -> dict[str, str]:
        """Generate human-readable drafts and explanations.

        Args:
            context: The operational context with all facts.
            triage: The decision output with severity, route, action.

        Returns:
            Dict with keys like 'supplier_email', 'planning_note',
            'executive_summary'.
        """
        ...


class MockExplainer:
    """Mock explainer that generates simple template-based drafts."""

    def explain(
        self,
        context: OperationalContext,
        triage: TriageOutput,
    ) -> dict[str, str]:
        extract = context.extract
        drafts = {}

        # Executive summary
        drafts["executive_summary"] = (
            f"Supplier delay detected: {extract.supplier_name_raw} reports "
            f"{extract.delay_hours}h delay on {extract.material_raw}. "
            f"Severity: {triage.severity.value}. "
            f"Route: {triage.affected_area.value}."
        )

        # Supplier email draft
        if triage.severity.value in ("high", "medium"):
            drafts["supplier_email"] = (
                f"Estimados,\n\n"
                f"Acusamos recibo de su comunicación sobre el retraso de "
                f"{extract.delay_hours}h en el suministro de {extract.material_raw}. "
                f"Les informamos de que este retraso afecta a nuestra producción "
                f"y solicitamos confirmación de la nueva fecha de entrega.\n\n"
                f"Un saludo."
            )

        # Planning note
        if triage.affected_area.value == "production_planning":
            affected = ", ".join(extract.affected_skus) if extract.affected_skus else "pending"
            drafts["planning_note"] = (
                f"Alerta de planificación: retraso en {extract.material_raw} "
                f"afecta a SKUs: {affected}. "
                f"Acción recomendada: {triage.recommended_action.value}."
            )

        return drafts


class ClaudeExplainer:
    """Explainer using Claude API for natural language drafts.

    Requires ANTHROPIC_API_KEY environment variable.
    """

    def __init__(self, model: str = "claude-sonnet-4-20250514"):
        self._model = model
        self._client = None

    def _get_client(self):
        if self._client is None:
            import anthropic
            self._client = anthropic.Anthropic()
        return self._client

    def explain(
        self,
        context: OperationalContext,
        triage: TriageOutput,
    ) -> dict[str, str]:
        client = self._get_client()

        extract = context.extract
        prompt = f"""Generate brief operational drafts for this supplier delay case:

Supplier: {extract.supplier_name_raw} ({extract.supplier_id})
Material: {extract.material_raw} ({extract.material})
Delay: {extract.delay_hours} hours
Reason: {extract.reason or 'not specified'}
Affected SKUs: {', '.join(extract.affected_skus)}
Severity: {triage.severity.value}
Route: {triage.affected_area.value}
Action: {triage.recommended_action.value}

Generate:
1. executive_summary: 2-3 sentence summary
2. supplier_email: brief formal email to supplier (Spanish)
3. planning_note: internal note for planning team (Spanish, only if route is production_planning)

Return as JSON with these keys."""

        response = client.messages.create(
            model=self._model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )

        # Parse response (simplified — would use structured output in production)
        import json
        try:
            return json.loads(response.content[0].text)
        except json.JSONDecodeError:
            return {"executive_summary": response.content[0].text}
