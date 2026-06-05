"""Catalog loader for synthetic data.

Loads YAML catalogs and provides lookup functions for the pipeline.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

# Default catalog directory
_CATALOG_DIR = Path(__file__).parent.parent / "data" / "synthetic" / "catalog"


def _load_yaml(path: Path) -> list[dict[str, Any]]:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


@lru_cache(maxsize=1)
def load_skus(catalog_dir: Path | None = None) -> list[dict[str, Any]]:
    base = catalog_dir or _CATALOG_DIR
    return _load_yaml(base / "skus.yaml")


@lru_cache(maxsize=1)
def load_materials(catalog_dir: Path | None = None) -> list[dict[str, Any]]:
    base = catalog_dir or _CATALOG_DIR
    return _load_yaml(base / "materials.yaml")


@lru_cache(maxsize=1)
def load_suppliers(catalog_dir: Path | None = None) -> list[dict[str, Any]]:
    base = catalog_dir or _CATALOG_DIR
    return _load_yaml(base / "suppliers.yaml")


def clear_cache() -> None:
    """Clear all cached catalogs. Useful for testing."""
    load_skus.cache_clear()
    load_materials.cache_clear()
    load_suppliers.cache_clear()


# ---------------------------------------------------------------------------
# Lookup helpers
# ---------------------------------------------------------------------------

def find_material(material_id: str, catalog_dir: Path | None = None) -> dict[str, Any] | None:
    """Find a material by its ID."""
    for m in load_materials(catalog_dir):
        if m["material"] == material_id:
            return m
    return None


def find_supplier(supplier_id: str, catalog_dir: Path | None = None) -> dict[str, Any] | None:
    """Find a supplier by its ID."""
    for s in load_suppliers(catalog_dir):
        if s["supplier_id"] == supplier_id:
            return s
    return None


def find_supplier_by_name(name_raw: str, catalog_dir: Path | None = None) -> dict[str, Any] | None:
    """Find a supplier by fuzzy name match.

    Simple implementation: case-insensitive substring match.
    """
    name_lower = name_raw.lower()
    for s in load_suppliers(catalog_dir):
        if name_lower in s["name"].lower() or s["name"].lower() in name_lower:
            return s
    return None


def find_sku(sku_id: str, catalog_dir: Path | None = None) -> dict[str, Any] | None:
    """Find a SKU by its ID."""
    for s in load_skus(catalog_dir):
        if s["sku"] == sku_id:
            return s
    return None


def sku_in_mps(sku_id: str, catalog_dir: Path | None = None) -> bool:
    """Check if a SKU is in the master production schedule."""
    sku = find_sku(sku_id, catalog_dir)
    return sku.get("in_mps", False) if sku else False


# ---------------------------------------------------------------------------
# Material synonym resolution
# ---------------------------------------------------------------------------

_MATERIAL_SYNONYMS: dict[str, str] = {
    "cultivos para yogur": "fermento_lactico",
    "cultivos lácticos": "fermento_lactico",
    "cultivos lacticos": "fermento_lactico",
    "fermento láctico": "fermento_lactico",
    "fermento lactico": "fermento_lactico",
    "fermento": "fermento_lactico",
    "fermentos": "fermento_lactico",
    "leche cruda": "leche_cruda",
    "leche de recogida": "leche_cruda",
    "leche fresca": "leche_cruda",
    "botella pet": "envase_pet_1l",
    "botellas pet": "envase_pet_1l",
    "envase pet": "envase_pet_1l",
    "envases pet": "envase_pet_1l",
    "envase cerámico": "envase_ceramica_125",
    "envases cerámicos": "envase_ceramica_125",
    "nata líquida": "nata_liquida",
    "nata liquida": "nata_liquida",
    "nata a granel": "nata_liquida",
    "azúcar": "azucar",
    "extracto de vainilla": "vainilla_extracto",
    "vainilla": "vainilla_extracto",
}


def find_material_candidates(material_raw: str) -> list[str]:
    """Return all catalog material IDs that match a raw material mention."""
    raw_lower = material_raw.lower().strip()
    matches: list[str] = []

    for material in load_materials():
        material_id = material["material"]
        if material_id == raw_lower:
            matches.append(material_id)

    for synonym, material_id in _MATERIAL_SYNONYMS.items():
        if synonym == raw_lower or synonym in raw_lower or raw_lower in synonym:
            matches.append(material_id)

    return sorted(set(matches))


def resolve_material(material_raw: str) -> str | None:
    """Resolve a raw material mention to a catalog material ID.

    Returns None when no material or multiple materials match.
    """
    candidates = find_material_candidates(material_raw)
    if len(candidates) == 1:
        return candidates[0]
    return None
