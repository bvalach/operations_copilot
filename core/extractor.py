"""Extractor: protocol + mock implementation.

The Extractor protocol defines how the LLM layer produces structured facts
from raw text. The mock implementation returns pre-recorded responses for
reproducible testing without spending tokens.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Protocol, runtime_checkable

from core.models import SupplierDelayExtract


@runtime_checkable
class Extractor(Protocol):
    """Protocol for LLM-based fact extraction."""

    def extract(self, text: str) -> SupplierDelayExtract:
        """Extract structured facts from raw text.

        Args:
            text: Raw email or incident text.

        Returns:
            SupplierDelayExtract with observed facts and evidence.
        """
        ...


class MockExtractor:
    """Mock extractor that returns pre-recorded responses.

    Used for golden set testing and CI without LLM calls.
    Responses are keyed by case filename or matched by substring.
    """

    def __init__(self, responses: dict[str, dict] | None = None):
        """Initialize with a mapping of case identifiers to extract dicts.

        Args:
            responses: Mapping from case identifier (filename or substring)
                       to a dict that can build a SupplierDelayExtract.
        """
        self._responses = responses or {}

    def extract(self, text: str) -> SupplierDelayExtract:
        """Return a pre-recorded extract matching the input text.

        Tries to match by configured key or by the recorded source excerpt.
        Falls back to the only response when exactly one is configured.
        """
        for key, response in self._responses.items():
            if key in text:
                return SupplierDelayExtract(**response)
            excerpt = response.get("source_excerpt")
            if excerpt and excerpt in text:
                return SupplierDelayExtract(**response)

        # Single-case CLI/tests can provide one response without a text key.
        if len(self._responses) == 1:
            first = next(iter(self._responses.values()))
            return SupplierDelayExtract(**first)

        if not self._responses:
            raise ValueError("No mock responses configured")

        raise ValueError("No mock response matched the provided text")

    @classmethod
    def from_directory(cls, golden_dir: Path) -> MockExtractor:
        """Build a MockExtractor from a golden set directory.

        Reads expected/*.json files and keys them by case name.
        """
        responses = {}
        expected_dir = golden_dir / "expected"
        if expected_dir.exists():
            for json_file in expected_dir.glob("*.json"):
                with open(json_file) as f:
                    data = json.load(f)
                # Key by case name (filename without extension)
                case_name = json_file.stem
                if "extract" in data:
                    responses[case_name] = data["extract"]
        return cls(responses)


class ClaudeExtractor:
    """Extractor using Claude API with tool use for structured output.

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

    def extract(self, text: str) -> SupplierDelayExtract:
        """Extract structured facts using Claude with tool use."""
        client = self._get_client()

        # Define the tool schema from our Pydantic model
        tool_schema = {
            "name": "extract_supplier_delay",
            "description": "Extract structured facts from a supplier delay notification",
            "input_schema": {
                "type": "object",
                "properties": {
                    "supplier_id": {"type": ["string", "null"], "description": "Supplier ID from catalog"},
                    "supplier_name_raw": {"type": "string", "description": "Raw supplier name from text"},
                    "material": {"type": ["string", "null"], "description": "Normalized material ID"},
                    "material_raw": {"type": "string", "description": "Raw material mention from text"},
                    "delay_hours": {"type": "integer", "minimum": 0, "description": "Delay in hours"},
                    "reason": {"type": ["string", "null"], "description": "Reason for delay"},
                    "affected_skus": {"type": "array", "items": {"type": "string"}, "description": "Affected SKU IDs"},
                    "alternative_mentioned": {"type": "boolean", "description": "Whether alternative supplier is mentioned"},
                    "alternative_cost_premium_pct": {"type": ["number", "null"], "description": "Cost premium percentage"},
                    "source_excerpt": {"type": "string", "description": "Literal quote supporting the extraction"},
                },
                "required": ["supplier_name_raw", "material_raw", "delay_hours", "source_excerpt"],
            },
        }

        response = client.messages.create(
            model=self._model,
            max_tokens=1024,
            tools=[tool_schema],
            tool_choice={"type": "tool", "name": "extract_supplier_delay"},
            messages=[
                {
                    "role": "user",
                    "content": f"Extract structured facts from this supplier delay notification:\n\n{text}",
                }
            ],
        )

        # Parse the tool use response
        for block in response.content:
            if block.type == "tool_use":
                return SupplierDelayExtract(**block.input)

        raise ValueError("No tool use response from Claude")
