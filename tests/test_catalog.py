"""Tests for catalog loading and lookup functions."""

import pytest

from core.catalog import (
    clear_cache,
    find_material_candidates,
    find_material,
    find_sku,
    find_supplier,
    find_supplier_by_name,
    load_materials,
    load_skus,
    load_suppliers,
    resolve_material,
    sku_in_mps,
)


@pytest.fixture(autouse=True)
def _clear_catalog_cache():
    """Clear cache before each test."""
    clear_cache()
    yield
    clear_cache()


class TestCatalogLoading:
    def test_load_skus(self):
        skus = load_skus()
        assert len(skus) > 0
        assert all("sku" in s for s in skus)

    def test_load_materials(self):
        materials = load_materials()
        assert len(materials) > 0
        assert all("material" in m for m in materials)

    def test_load_suppliers(self):
        suppliers = load_suppliers()
        assert len(suppliers) > 0
        assert all("supplier_id" in s for s in suppliers)


class TestFindMaterial:
    def test_find_existing(self):
        mat = find_material("fermento_lactico")
        assert mat is not None
        assert mat["material"] == "fermento_lactico"
        assert mat["criticality"] == "high"

    def test_find_nonexistent(self):
        mat = find_material("no_existe")
        assert mat is None


class TestFindSupplier:
    def test_find_by_id(self):
        sup = find_supplier("SUP-FERM-01")
        assert sup is not None
        assert sup["name"] == "BioCultivos Cantábrico"

    def test_find_by_name(self):
        sup = find_supplier_by_name("BioCultivos")
        assert sup is not None
        assert sup["supplier_id"] == "SUP-FERM-01"

    def test_find_by_name_case_insensitive(self):
        sup = find_supplier_by_name("biocultivos cantábrico")
        assert sup is not None


class TestFindSku:
    def test_find_existing(self):
        sku = find_sku("YOG-NAT-125")
        assert sku is not None
        assert sku["family"] == "yogures"

    def test_in_mps(self):
        assert sku_in_mps("YOG-NAT-125") is True
        assert sku_in_mps("FLA-VAI-100") is False


class TestResolveMaterial:
    def test_exact_match(self):
        assert resolve_material("fermento_lactico") == "fermento_lactico"

    def test_synonym(self):
        assert resolve_material("cultivos para yogur") == "fermento_lactico"

    def test_substring(self):
        assert resolve_material("fermento") == "fermento_lactico"

    def test_unknown(self):
        assert resolve_material("material desconocido xyz") is None

    def test_multiple_candidates_are_ambiguous(self):
        raw = "fermento láctico y envases cerámicos"
        assert find_material_candidates(raw) == ["envase_ceramica_125", "fermento_lactico"]
        assert resolve_material(raw) is None
