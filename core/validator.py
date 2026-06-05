"""Validator: schema validation, normalization and deterministic enrichment.

This is a fully deterministic layer. Given the same extract, it always
produces the same OperationalContext.
"""

from __future__ import annotations

from pathlib import Path

from core.catalog import (
    find_material_candidates,
    find_material,
    find_supplier,
    find_supplier_by_name,
    resolve_material,
    sku_in_mps,
)
from core.models import (
    MaterialCriticality,
    MaterialInfo,
    OperationalContext,
    SupplierDelayExtract,
    SupplierInfo,
)


# ---------------------------------------------------------------------------
# Synthetic stock data (would come from an inventory system in production)
# ---------------------------------------------------------------------------

# Simulated stock levels in days of consumption
_SYNTHETIC_STOCK: dict[str, float] = {
    "fermento_lactico": 0.7,      # critically low
    "leche_cruda": 1.5,           # above safety stock
    "envase_pet_1l": 15.0,        # well stocked
    "envase_ceramica_125": 8.0,   # adequate
    "nata_liquida": 1.0,          # below safety stock
    "azucar": 20.0,               # well stocked
    "vainilla_extracto": 25.0,    # well stocked
}


def get_stock_days(material: str) -> float | None:
    """Get simulated stock level in days of consumption."""
    return _SYNTHETIC_STOCK.get(material)


# ---------------------------------------------------------------------------
# Normalization
# ---------------------------------------------------------------------------

def normalize_extract(
    extract: SupplierDelayExtract,
    catalog_dir: Path | None = None,
) -> tuple[SupplierDelayExtract, list[str]]:
    """Normalize raw fields against the catalog.

    Returns the normalized extract and a list of validation errors.
    """
    errors: list[str] = []
    data = extract.model_dump()

    # Resolve supplier
    if not extract.supplier_id:
        supplier = find_supplier_by_name(extract.supplier_name_raw, catalog_dir)
        if supplier:
            data["supplier_id"] = supplier["supplier_id"]
        else:
            errors.append(f"Supplier not found: '{extract.supplier_name_raw}'")

    # Resolve material
    if not extract.material:
        material_candidates = find_material_candidates(extract.material_raw)
        if len(material_candidates) == 1:
            data["material"] = resolve_material(extract.material_raw)
        elif len(material_candidates) > 1:
            errors.append(
                "Multiple materials recognized: "
                f"{', '.join(material_candidates)} from '{extract.material_raw}'"
            )
        else:
            errors.append(f"Material not recognized: '{extract.material_raw}'")

    # Resolve affected_skus from material.used_in
    if data.get("material"):
        mat_info = find_material(data["material"], catalog_dir)
        if mat_info:
            data["affected_skus"] = mat_info.get("used_in", [])

    return SupplierDelayExtract(**data), errors


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def validate_extract(
    extract: SupplierDelayExtract,
    catalog_dir: Path | None = None,
) -> list[str]:
    """Validate the extract against schema and catalog.

    Returns a list of validation errors (empty if valid).
    """
    errors: list[str] = []

    # Required fields
    if not extract.source_excerpt:
        errors.append("Missing source_excerpt (evidence required)")

    if extract.delay_hours < 0:
        errors.append(f"Invalid delay_hours: {extract.delay_hours} (must be >= 0)")

    # Catalog existence
    if extract.supplier_id:
        if not find_supplier(extract.supplier_id, catalog_dir):
            errors.append(f"Supplier ID not in catalog: {extract.supplier_id}")

    if extract.material:
        if not find_material(extract.material, catalog_dir):
            errors.append(f"Material not in catalog: {extract.material}")

    return errors


# ---------------------------------------------------------------------------
# Operational context enrichment
# ---------------------------------------------------------------------------

def build_operational_context(
    extract: SupplierDelayExtract,
    catalog_dir: Path | None = None,
) -> OperationalContext:
    """Build the full operational context for the decision engine.

    This is deterministic: same extract → same context.
    """
    # Normalize first
    normalized, norm_errors = normalize_extract(extract, catalog_dir)

    # Validate
    val_errors = validate_extract(normalized, catalog_dir)
    all_errors = norm_errors + val_errors

    # Material info
    material_info = None
    if normalized.material:
        mat = find_material(normalized.material, catalog_dir)
        if mat:
            material_info = MaterialInfo(
                material=mat["material"],
                name=mat["name"],
                used_in=mat["used_in"],
                cold_chain=mat["cold_chain"],
                lead_time_days=mat["lead_time_days"],
                safety_stock_days=mat["safety_stock_days"],
                criticality=MaterialCriticality(mat["criticality"]),
            )

    # Supplier info
    supplier_info = None
    if normalized.supplier_id:
        sup = find_supplier(normalized.supplier_id, catalog_dir)
        if sup:
            supplier_info = SupplierInfo(
                supplier_id=sup["supplier_id"],
                name=sup["name"],
                supplies=sup["supplies"],
                has_alternative=sup.get("has_alternative"),
                cost_premium_pct=sup.get("cost_premium_pct"),
            )

    # Stock level
    stock_days = get_stock_days(normalized.material) if normalized.material else None

    # MPS check
    any_in_mps = False
    for sku in normalized.affected_skus:
        if sku_in_mps(sku, catalog_dir):
            any_in_mps = True
            break

    # Alternative supplier
    alt_available = False
    alt_premium = None
    if supplier_info and supplier_info.has_alternative:
        alt_available = True
        alt_sup = find_supplier(supplier_info.has_alternative, catalog_dir)
        if alt_sup:
            alt_premium = alt_sup.get("cost_premium_pct")

    return OperationalContext(
        extract=normalized,
        material_info=material_info,
        supplier_info=supplier_info,
        stock_days_remaining=stock_days,
        any_affected_sku_in_mps=any_in_mps,
        alternative_supplier_available=alt_available,
        alternative_cost_premium_pct=alt_premium,
        validation_errors=all_errors,
    )
