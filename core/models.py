"""Pydantic models for the Supplier Delay Triage pipeline.

Three layers of data, matching the architecture:
- SupplierDelayExtract: what the LLM extracts (facts with evidence)
- OperationalContext: deterministic enrichment from catalog/stock/MPS
- TriageOutput: final decision output from the rule engine
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class Severity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class Route(str, Enum):
    procurement = "procurement"
    production_planning = "production_planning"
    quality = "quality"
    logistics = "logistics"


class RecommendedAction(str, Enum):
    monitor = "monitor"
    expedite_or_reschedule = "expedite_or_reschedule"
    evaluate_alternative_supplier = "evaluate_alternative_supplier"
    escalate_to_planning = "escalate_to_planning"


class MaterialCriticality(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


# ---------------------------------------------------------------------------
# Layer 1: LLM extraction (facts with evidence)
# ---------------------------------------------------------------------------

class SupplierDelayExtract(BaseModel):
    """What the LLM extracts from a supplier delay email.

    The LLM does NOT produce severity, route, action, or thresholds.
    Those are outputs of the decision engine.
    """

    supplier_id: str | None = None
    supplier_name_raw: str
    material: str | None = None
    material_raw: str
    delay_hours: int = Field(ge=0)
    reason: str | None = None
    affected_skus: list[str] = Field(default_factory=list)
    alternative_mentioned: bool = False
    alternative_cost_premium_pct: float | None = None
    source_excerpt: str


# ---------------------------------------------------------------------------
# Layer 2: Operational context (deterministic enrichment)
# ---------------------------------------------------------------------------

class MaterialInfo(BaseModel):
    """Catalog data for the affected material."""

    material: str
    name: str
    used_in: list[str]
    cold_chain: bool
    lead_time_days: int
    safety_stock_days: int
    criticality: MaterialCriticality


class SupplierInfo(BaseModel):
    """Catalog data for the supplier."""

    supplier_id: str
    name: str
    supplies: list[str]
    has_alternative: str | None = None
    cost_premium_pct: float | None = None


class OperationalContext(BaseModel):
    """Deterministic enrichment built from catalog, stock and MPS.

    None of this comes from the LLM. It's lookup and arithmetic.
    """

    extract: SupplierDelayExtract
    material_info: MaterialInfo | None = None
    supplier_info: SupplierInfo | None = None
    stock_days_remaining: float | None = None
    any_affected_sku_in_mps: bool = False
    alternative_supplier_available: bool = False
    alternative_cost_premium_pct: float | None = None
    validation_errors: list[str] = Field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return len(self.validation_errors) == 0


# ---------------------------------------------------------------------------
# Layer 3: Decision output (rule engine)
# ---------------------------------------------------------------------------

class TriageOutput(BaseModel):
    """Final structured output of the triage pipeline.

    Every field here is produced by the deterministic decision engine,
    not by the LLM.
    """

    incident_type: str = "supply_delay"
    affected_area: Route
    severity: Severity
    recommended_action: RecommendedAction
    human_approval_required: bool
    rationale: list[str]
    fired_rules: list[str]
    active_flags: list[str]
    matched_decision_row: int
    engine_version: int
    needs_more_info: bool = False
    drafts: dict[str, str] = Field(default_factory=dict)
