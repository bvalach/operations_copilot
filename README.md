# AgriFood Auditable AI Operations Triage

> Portfolio-grade **auditable AI operations triage** for food manufacturing:
> structured outputs, validation, versioned rules, a golden set and traceable
> decisions.
>
> Sistema híbrido de triaje operativo con IA generativa para **extraer, validar,
> priorizar y explicar** incidencias sin delegar la decisión en el modelo.

![status](https://img.shields.io/badge/status-design%20phase-orange)
![python](https://img.shields.io/badge/python-3.11+-blue)
![license](https://img.shields.io/badge/license-MIT-green)

---

## La idea en una frase

Un modelo de lenguaje **lee y redacta**; un motor de reglas **prioriza y
enruta**; una persona **aprueba**. El proyecto no intenta vender un copiloto
genérico, sino demostrar una arquitectura de **triaje auditable**:

```
texto desordenado → datos estructurados → validación → decisión reproducible → explicación → acción humana
     (email)            (LLM extrae)        (schema)     (motor de reglas)      (LLM redacta)    (humano)
```

La diferenciación está en la mezcla de **structured outputs**, validación
estricta, reglas versionadas, golden set y trazabilidad. El mensaje de portfolio
no es "sé llamar a una API de un modelo de lenguaje", sino "sé diseñar un
sistema de IA generativa con límites operativos, pruebas y explicabilidad".

## El ejemplo

**Entrada** (email crudo de un proveedor):

```text
Buenas, os escribo para avisar de que el envío de fermento láctico para los
yogures sale con 48h de retraso por una avería en la cámara. Lo siento.
```

**Contexto operativo sintético** (catálogo + stock + plan maestro de producción):

```json
{
  "material": "fermento_lactico",
  "stock_days_remaining": 0.7,
  "safety_stock_days": 2,
  "affected_skus_in_mps": ["YOG-NAT-125"],
  "alternative_supplier": "SUP-FERM-02",
  "alternative_cost_premium_pct": 12
}
```

**Salida** (caso estructurado, priorizado y explicado):

```json
{
  "incident_type": "supply_delay",
  "affected_area": "production_planning",
  "severity": "high",
  "recommended_action": "evaluate_alternative_supplier",
  "human_approval_required": true,
  "rationale": [
    "Fermento requerido en <24h para la orden de yogur natural",
    "Stock de fermento por debajo del umbral de seguridad",
    "SKU afectado está en el plan maestro de producción (MPS)"
  ],
  "fired_rules": ["R_STOCK_BELOW_CONSUMPTION", "R_DELAY_OVER_24H", "R_SKU_IN_MPS"],
  "active_flags": ["stock_at_risk", "delay_significant", "production_impact"],
  "matched_decision_row": 0,
  "engine_version": 1,
  "drafts": {
    "supplier_email": "...",
    "planning_note": "..."
  }
}
```

La severidad `high` **no la decidió el LLM**. La calculó una función auditable a
partir de reglas visibles en YAML y datos validados. El LLM extrajo hechos
candidatos del email (`delay_hours`, material, proveedor) y aportó una cita de
evidencia; el sistema normalizó, validó y cruzó esos hechos con catálogo, stock y
plan maestro de producción antes de decidir.

## Cómo está construido

```
                 ┌──────────────────────────────┐
   caso.txt ───► │            core/             │
                 │  extractor   (LLM, mockeable) │
                 │  validator   (schema)         │
                 │  decision_engine (reglas YAML)│ ───► caso estructurado
                 │  explainer   (LLM)            │      + drafts + fired_rules
                 └──────────────────────────────┘
                      ▲
                ┌───────────┐
                │   CLI     │
                │ (tests +  │
                │  golden)  │
                └───────────┘
```

| Capa | Responsabilidad | Quién | Determinista |
|------|-----------------|-------|:---:|
| Interpretación | Leer texto, extraer campos | LLM (Claude, tool use) | No |
| Validación | Schema, coherencia, obligatorios | Código | Sí |
| **Decisión** | Severidad, criticidad, enrutado | **Motor de reglas versionadas (YAML)** | Sí |
| Explicación | Resumen, rationale, borradores | LLM | No |
| Acción | Aprobar, escalar, ejecutar | Humano | — |

**Regla de oro:** ninguna severidad, score, umbral, ruta ni acción sale del LLM.
El modelo sólo propone hechos observados con evidencia; la decisión se calcula
con reglas y datos operativos validados.

## Por qué tiene valor

Este repo está diseñado para enseñar criterio técnico: deja ver decisiones de
arquitectura que sí importan en entornos reales:

- **Structured outputs:** el LLM devuelve objetos tipados, no texto libre.
- **Validación:** schemas, normalización y reglas de coherencia antes de decidir.
- **Reglas versionadas:** la lógica de negocio vive en YAML con IDs estables.
- **Golden set:** casos sintéticos con salidas esperadas y métricas separadas.
- **Trazabilidad:** cada resultado incluye reglas disparadas, flags y versión del motor.

## Estructura del repo

```
operations_copilot/
├── README.md                  ← estás aquí
├── docs/
│   ├── ARCHITECTURE.md        ← arquitectura + log de decisiones
│   ├── DATA_MODEL.md          ← schema de extracción + catálogo Valdeleche
│   ├── DECISION_ENGINE.md     ← gramática de reglas YAML + ejemplos
│   ├── EVALUATION.md          ← golden set y métricas
│   ├── OPERATIONS_AGENT_PROMPT.md
│   │                         ← system prompt del agente operativo
│   └── MODULES.md             ← módulos de triaje (1 completo + 3 extensiones)
├── core/                      ← núcleo desacoplado (sin presentación)
├── rules/                     ← reglas de decisión en YAML
├── data/synthetic/            ← Lácteos Valdeleche: catálogo + golden set
├── cli/                       ← interfaz de línea de comandos
└── tests/                     ← golden set + reproducibilidad
```

## El dominio: Lácteos Valdeleche

Empresa **ficticia**: cooperativa láctea asturiana (yogures, leche, postres).
**Cero datos reales** de ninguna empresa — SKUs, proveedores y casos son
sintéticos. Los lácteos dan casos jugosos: cadena de frío, caducidad corta,
fermentos y cultivos críticos. Ver [`docs/DATA_MODEL.md`](docs/DATA_MODEL.md).

## Estado

**Prototipo funcional de referencia.** El módulo `Supplier Delay Triage` ya
incluye core determinista, reglas YAML, CLI, golden set sintético y tests. La
TUI queda fuera del alcance público hasta implementarla. Ver el estado técnico actual en
[`project-status.md`](project-status.md) y el log de decisiones en
[`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

## Quickstart

```bash
# Ejecutar un caso por CLI (salida JSON)
python -m cli triage data/synthetic/golden/cases/yogur_fermento_retraso_critico.txt

# Correr el golden set
python -m cli evaluate data/synthetic/golden

# Ejecutar tests
python -m pytest tests/
```

## Licencia

MIT.
