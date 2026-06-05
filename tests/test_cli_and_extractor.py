"""Tests for CLI-facing mock extraction behavior."""

import json
import subprocess
import sys

import pytest

from core.extractor import MockExtractor


def test_mock_extractor_matches_source_excerpt():
    extractor = MockExtractor(
        {
            "case_a": {
                "supplier_name_raw": "Proveedor A",
                "material_raw": "fermento láctico",
                "delay_hours": 48,
                "source_excerpt": "fermento láctico con 48h de retraso",
            },
            "case_b": {
                "supplier_name_raw": "Proveedor B",
                "material_raw": "botellas PET",
                "delay_hours": 6,
                "source_excerpt": "botellas PET con 6 horas de retraso",
            },
        }
    )

    extract = extractor.extract("Aviso: botellas PET con 6 horas de retraso.")

    assert extract.supplier_name_raw == "Proveedor B"
    assert extract.delay_hours == 6


def test_mock_extractor_does_not_fallback_when_multiple_responses_do_not_match():
    extractor = MockExtractor(
        {
            "case_a": {
                "supplier_name_raw": "Proveedor A",
                "material_raw": "fermento láctico",
                "delay_hours": 48,
                "source_excerpt": "fermento láctico con 48h de retraso",
            },
            "case_b": {
                "supplier_name_raw": "Proveedor B",
                "material_raw": "botellas PET",
                "delay_hours": 6,
                "source_excerpt": "botellas PET con 6 horas de retraso",
            },
        }
    )

    with pytest.raises(ValueError, match="No mock response matched"):
        extractor.extract("Texto sin fixture asociada")


def test_cli_triage_uses_matching_golden_extract():
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "cli",
            "triage",
            "data/synthetic/golden/cases/yogur_fermento_retraso_critico.txt",
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    payload = json.loads(result.stdout)

    assert payload["case"] == "yogur_fermento_retraso_critico"
    assert payload["context"]["is_valid"] is True
    assert payload["triage"]["severity"] == "high"
