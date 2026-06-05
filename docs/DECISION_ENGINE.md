# Decision Engine — reglas auditables en YAML

El corazón del sistema. **100% determinista**: mismo extract, misma decisión,
siempre. Las reglas viven en YAML versionado para que un perfil de negocio (un
jefe de calidad o de planificación) pueda leerlas y auditarlas sin tocar código.
La propuesta de portfolio no es "un LLM que decide", sino un **triaje operativo
auditable** donde cada severidad, ruta y acción tiene una cadena de evidencia.

---

## 1. Por qué YAML y no Python

| | YAML declarativo | Funciones Python |
|---|---|---|
| Legible por no-programador | Sí | No |
| Versionable y diffeable | Sí | Sí |
| `fired_rules` con ID estable | Natural | Frágil |
| Argumento "auditable por negocio" | **fuerte** | débil |
| Revisión de cambios por pull request | simple | mezcla lógica y código |

La decisión de diseño más "senior" del proyecto: la lógica de negocio no se
esconde en el código, se expone como dato.

## 2. Anatomía de una regla

```yaml
# rules/supplier_delay.yaml
meta:
  module: supplier_delay
  version: 1
  description: Triaje de retrasos de proveedor en Lácteos Valdeleche

rules:
  - id: R_DELAY_OVER_24H
    description: Retraso supera la ventana de 24h
    when:
      - field: delay_hours
        op: ">"
        value: 24
    sets:
      flags: [delay_significant]

  - id: R_STOCK_BELOW_CONSUMPTION
    description: Stock por debajo del consumo programado antes de reposición
    when:
      - field: stock_days_remaining
        op: "<"
        value_from: material.safety_stock_days
    sets:
      flags: [stock_at_risk]

  - id: R_SKU_IN_MPS
    description: El SKU afectado está en el plan maestro de producción
    when:
      - field: any_affected_sku_in_mps
        op: "=="
        value: true
    sets:
      flags: [production_impact]

  - id: R_MATERIAL_CRITICAL
    description: El material es crítico para la producción
    when:
      - field: material.criticality
        op: "in"
        value: [high, critical]
    sets:
      flags: [material_critical]

  - id: R_COLD_CHAIN_MATERIAL
    description: El material requiere cadena de frío
    when:
      - field: material.cold_chain
        op: "=="
        value: true
    sets:
      flags: [cold_chain_sensitive]
```

### Operadores soportados

`>`  `>=`  `<`  `<=`  `==`  `!=`  `in`  `not_in`  `exists`

`value` es literal; `value_from` referencia un campo del catálogo o del extract
(p.ej. `material.safety_stock_days`). Todas las condiciones de un `when` se
combinan con **AND**; para OR se escriben reglas separadas que activen el mismo
flag.

## 3. De flags a decisión

Las reglas activan **flags**. Una tabla de decisión (también YAML) mapea
combinaciones de flags a `severity`, `action` y `route`:

```yaml
# rules/supplier_delay.decision.yaml
decision_table:
  - when_flags: [delay_significant, stock_at_risk, production_impact]
    severity: high
    recommended_action: evaluate_alternative_supplier
    route: production_planning
    human_approval_required: true

  - when_flags: [stock_at_risk, material_critical]
    severity: high
    recommended_action: expedite_or_reschedule
    route: production_planning
    human_approval_required: true

  - when_flags: [delay_significant, stock_at_risk]
    severity: medium
    recommended_action: expedite_or_reschedule
    route: procurement
    human_approval_required: true

  - when_flags: [delay_significant]
    severity: low
    recommended_action: monitor
    route: procurement
    human_approval_required: false

default:
  severity: low
  recommended_action: monitor
  route: procurement
  human_approval_required: false
```

**Resolución:** se evalúa de arriba abajo; gana la primera fila cuyo `when_flags`
sea subconjunto de los flags activos (la más específica primero). Esto da
prioridad determinista y explicable.

**Invariante de configuración:** las filas más específicas deben ir antes que
las generales. El linter de reglas debe fallar si detecta filas inalcanzables,
IDs duplicados o referencias a campos inexistentes.

## 4. Trazabilidad

Cada caso resuelto registra:

```json
{
  "fired_rules": ["R_DELAY_OVER_24H", "R_STOCK_BELOW_CONSUMPTION", "R_SKU_IN_MPS"],
  "active_flags": ["delay_significant", "stock_at_risk", "production_impact"],
  "matched_decision_row": 0,
  "engine_version": 1
}
```

Cualquier decisión es **reconstruible**: se ve qué reglas dispararon, qué flags
activaron, qué fila de la tabla ganó y con qué versión del motor. Esto es lo que
se testea en el golden set (ver [`EVALUATION.md`](EVALUATION.md)) y lo que
permite afirmar reproducibilidad.

## 5. Campos derivados (puente extract → reglas)

Algunas condiciones necesitan datos que no están en el extract crudo. Se calculan
de forma **determinista** antes de evaluar las reglas:

| Campo derivado | Cómo se calcula |
|----------------|-----------------|
| `stock_days_remaining` | stock actual / consumo diario programado (del MPS) |
| `any_affected_sku_in_mps` | OR sobre `affected_skus` contra `catalog/skus.yaml` |
| `material.safety_stock_days` | lookup en `catalog/materials.yaml` |
| `material.criticality` | lookup en `catalog/materials.yaml` |
| `material.cold_chain` | lookup en `catalog/materials.yaml` |
| `alternative_supplier_available` | lookup en `catalog/suppliers.yaml` |

Ninguno pasa por el LLM. El LLM aporta hechos candidatos como `delay_hours` y
`material_raw`; el resto es aritmética y lookup auditable sobre catálogo, stock y
plan maestro de producción. Los umbrales y acciones viven en reglas versionadas.
