"""Pipeline: orchestrates the full triage flow.

This is the main entry point for processing a supplier delay case.
It chains: extract → validate → decide → explain.
"""

from __future__ import annotations

from pathlib import Path

from core.decision_engine import decide
from core.explainer import Explainer, MockExplainer
from core.extractor import Extractor, MockExtractor
from core.models import OperationalContext, TriageOutput
from core.validator import build_operational_context


def triage(
    text: str,
    extractor: Extractor | None = None,
    explainer: Explainer | None = None,
    module: str = "supplier_delay",
    catalog_dir: Path | None = None,
    rules_dir: Path | None = None,
) -> tuple[OperationalContext, TriageOutput]:
    """Run the full triage pipeline on raw text.

    Args:
        text: Raw email or incident text.
        extractor: LLM extractor (defaults to MockExtractor).
        explainer: LLM explainer (defaults to MockExplainer).
        module: Decision module to use.
        catalog_dir: Override catalog directory.
        rules_dir: Override rules directory.

    Returns:
        Tuple of (OperationalContext, TriageOutput).
    """
    # Defaults
    if extractor is None:
        extractor = MockExtractor()
    if explainer is None:
        explainer = MockExplainer()

    # Step 1: Extract
    extract = extractor.extract(text)

    # Step 2: Validate and enrich
    context = build_operational_context(extract, catalog_dir)

    # Step 3: Decide
    triage_output = decide(context, module, rules_dir)

    # Step 4: Explain (add drafts to output)
    if not triage_output.needs_more_info:
        drafts = explainer.explain(context, triage_output)
        triage_output.drafts = drafts

    return context, triage_output


def triage_from_file(
    case_path: Path,
    extractor: Extractor | None = None,
    explainer: Explainer | None = None,
    module: str = "supplier_delay",
    catalog_dir: Path | None = None,
    rules_dir: Path | None = None,
) -> tuple[OperationalContext, TriageOutput]:
    """Run triage on a text file."""
    text = case_path.read_text(encoding="utf-8")
    return triage(text, extractor, explainer, module, catalog_dir, rules_dir)
