# Data Model — Lácteos Valdeleche

Catálogo sintético de la empresa ficticia y schema de extracción del módulo de
referencia (`Supplier Delay Triage`). Todo inventado; cero datos reales. El
modelo separa tres tipos de información:

- **Hechos extraídos:** observaciones candidatas que vienen del texto y deben
  llevar evidencia (`delay_hours`, proveedor, material).
- **Datos operativos:** catálogo, stock, plan maestro de producción y umbrales,
  mantenidos fuera del LLM.
- **Outputs de decisión:** severidad, ruta, acción y flags, calculados por el
  motor de reglas.

---

## 1. La empresa ficticia

**Lácteos Valdeleche** — cooperativa láctea asturiana (ficticia). Tres familias
de producto, cada una con su perfil de criticidad (cadena de frío + caducidad):

| Familia | Ejemplos | Caducidad típica | Sensible a frío |
|---------|----------|------------------|:---:|
| Leche y nata | leche entera UHT, nata para montar | larga (UHT) / corta (fresca) | parcial |
| Yogures y fermentados | yogur natural, griego, kéfir | corta (21-28 días) | sí |
| Postres lácteos | flan, arroz con leche, natillas | corta (18-25 días) | sí |

### 1.1 Catálogo de SKUs (`data/synthetic/catalog/skus.yaml`)

```yaml
- sku: YOG-NAT-125
  name: Yogur natural 125g x4
  family: yogures
  shelf_life_days: 24
  cold_chain: true
  in_mps: true            # está en el plan maestro de producción
- sku: LEC-UHT-1L
  name: Leche entera UHT 1L
  family: leche
  shelf_life_days: 180
  cold_chain: false
  in_mps: true
- sku: FLA-VAI-100
  name: Flan de vainilla 100g x6
  family: postres
  shelf_life_days: 22
  cold_chain: true
  in_mps: false
```

### 1.2 Materiales / insumos (`data/synthetic/catalog/materials.yaml`)

Lo que compramos a proveedores y que puede llegar tarde:

```yaml
- material: fermento_lactico
  name: Fermento láctico (cultivos para yogur)
  used_in: [YOG-NAT-125]
  cold_chain: true
  lead_time_days: 3
  safety_stock_days: 2
  criticality: high        # sin fermento no hay yogur; no sustituible rápido
- material: leche_cruda
  name: Leche cruda de recogida
  used_in: [LEC-UHT-1L, YOG-NAT-125, FLA-VAI-100]
  cold_chain: true
  lead_time_days: 1
  safety_stock_days: 1
  criticality: critical
- material: envase_pet_1l
  name: Botella PET 1L
  used_in: [LEC-UHT-1L]
  cold_chain: false
  lead_time_days: 7
  safety_stock_days: 10
  criticality: medium
```

### 1.3 Proveedores (`data/synthetic/catalog/suppliers.yaml`)

```yaml
- supplier_id: SUP-FERM-01
  name: BioCultivos Cantábrico
  supplies: [fermento_lactico]
  has_alternative: SUP-FERM-02
- supplier_id: SUP-FERM-02
  name: Fermentos del Norte (alternativo)
  supplies: [fermento_lactico]
  cost_premium_pct: 12
```

## 2. Schema de extracción (Supplier Delay)

Lo que el **LLM extrae** de un email de proveedor. Tipado y validado (Pydantic).
Campos de decisión (severidad, ruta, acción, umbrales, scores) **no** están
aquí: son output del motor.

```python
class SupplierDelayExtract(BaseModel):
    supplier_id: str | None        # se resuelve contra el catálogo
    supplier_name_raw: str         # lo que dice el email, sin normalizar
    material: str | None           # normalizado a catalog/materials
    material_raw: str              # texto original
    delay_hours: int               # >= 0
    reason: str | None             # avería, transporte, climatología...
    affected_skus: list[str]       # resueltos desde material.used_in
    alternative_mentioned: bool
    alternative_cost_premium_pct: float | None
    source_excerpt: str            # cita literal que respalda la extracción
```

`delay_hours` sí puede alimentar la decisión, pero no es una decisión: es un
hecho observado que debe pasar validación y estar respaldado por `source_excerpt`.
La frontera importante no es "el LLM no extrae números", sino "el LLM no define
umbrales, severidades, scores, rutas ni acciones".

### Reglas de normalización (código, no LLM)

- `supplier_name_raw` → `supplier_id` por *fuzzy match* contra `suppliers.yaml`.
- `material_raw` → `material` por diccionario de sinónimos
  (p.ej. "cultivos para yogur" → `fermento_lactico`).
- `affected_skus` se **deriva** de `material.used_in`, no se pide al LLM.
- `alternative_cost_premium_pct` se acepta desde el email sólo como dato
  observado; si existe proveedor alternativo en catálogo, el catálogo prevalece
  como fuente de decisión.

## 3. Datos operativos derivados

Antes del motor de reglas se construye un contexto determinista:

| Campo | Fuente | Uso |
|-------|--------|-----|
| `stock_days_remaining` | inventario sintético / consumo diario MPS | riesgo de rotura |
| `safety_stock_days` | `catalog/materials.yaml` | umbral auditable |
| `affected_skus` | `material.used_in` | impacto potencial |
| `any_affected_sku_in_mps` | MPS sintético | impacto productivo |
| `material.criticality` | `catalog/materials.yaml` | criticidad mínima |
| `material.cold_chain` | material y SKU | riesgo operativo adicional |
| `alternative_supplier_available` | `catalog/suppliers.yaml` | acción recomendada |

## 4. Qué pasa si el LLM falla

| Fallo del LLM | Quién lo caza | Resultado |
|---------------|---------------|-----------|
| Inventa un `delay_hours` negativo | validador (`>= 0`) | `needs_more_info` |
| Material no existe en catálogo | normalizador | `needs_more_info` + alerta |
| Omite `delay_hours` (obligatorio) | validador | `needs_more_info` |
| No aporta cita de evidencia | validador | `needs_more_info` |
| Inventa severidad | no aplica | el LLM no produce severidad |

El principio: **el LLM no produce outputs de decisión**. Sus hechos candidatos
pueden influir en la decisión sólo después de validarse, normalizarse y cruzarse
con datos operativos. Si falla, el caso se marca para revisión humana en vez de
forzar una clasificación dudosa.
