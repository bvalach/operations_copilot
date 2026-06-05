# AgriFood Auditable AI Operations Triage

> A portfolio-grade hybrid GenAI pipeline for **auditable operations triage** in
> food manufacturing: structured outputs, validation, versioned rules, a golden
> set and traceable decisions.

**Estado:** borrador de arquitectura · documento vivo · v0.1

---

## 1. El problema

En una planta alimentaria, las incidencias operativas llegan como **texto
desordenado**: emails de proveedores, partes de producción, reclamaciones de
clientes, notas de almacén, avisos de calidad. Hoy alguien las lee, las
interpreta de cabeza, decide la urgencia y a quién escalar, y redacta la
respuesta. Es lento, no es trazable y depende de quién esté de guardia.

Este proyecto convierte ese flujo en un **triaje auditable**:

```
texto desordenado
   → datos estructurados        (LLM extrae)
   → validación                 (schema + reglas de coherencia)
   → decisión reproducible       (motor determinista)
   → explicación                (LLM redacta)
   → acción humana              (revisión y aprobación)
```

## 2. Principio rector: triaje auditable, no copiloto genérico

La tesis del proyecto es que la IA generativa **no decide**. Hace lo que mejor
sabe (leer, extraer hechos candidatos y redactar) **dentro de límites
operativos**. La priorización, el enrutado y la acción recomendada salen de un
motor explícito, versionado y auditable.

| Capa | Responsabilidad | Quién | Determinista |
|------|-----------------|-------|:---:|
| **Interpretación** | Leer texto, extraer campos, normalizar | LLM | No |
| **Validación** | Schema, coherencia, campos obligatorios | Código | Sí |
| **Decisión** | Severidad, criticidad, enrutado, acción | Motor de reglas | Sí |
| **Explicación** | Resumen ejecutivo, rationale, borradores | LLM | No |
| **Acción** | Aprobar, escalar, ejecutar | Humano | — |

Regla de oro: **ninguna severidad, score, umbral, ruta ni acción sale de un
LLM.** El LLM puede extraer un hecho observado como "retraso = 48h", siempre con
evidencia y validación; la *criticidad* la calcula una función auditable con
reglas y datos operativos. Si el LLM produce un campo imposible o no respaldado,
el caso se bloquea como `needs_more_info` antes de llegar al motor de decisión.

## 3. El pipeline, paso a paso

Ejemplo de entrada:

```text
El proveedor BioCultivos Cantábrico avisa de retraso de 48h en fermento láctico.
Producción tiene programado yogur natural mañana.
Stock actual: bajo. Proveedor alternativo disponible, pero 12% más caro.
```

### Paso 1 — Extracción (LLM)

El LLM produce **structured output** validado contra un schema (tool use /
JSON mode). No texto libre: un objeto tipado.

```json
{
  "supplier": "SUP-FERM-01",
  "material": "fermento_lactico",
  "delay_hours": 48,
  "affected_sku": "YOG-NAT-125",
  "source_excerpt": "retraso de 48h en fermento láctico"
}
```

Campos que el LLM **no rellena**: severidad, acción, criticidad, umbrales,
prioridad ni ruta. Esos son output de decisión, no de lectura.

### Paso 2 — Validación (código)

- Tipos correctos y campos obligatorios presentes.
- Coherencia: `delay_hours >= 0`, material existe en catálogo, proveedor
  resuelto, evidencia textual presente, fechas consistentes.
- Enriquecimiento determinista: stock disponible, consumo programado, umbral de
  seguridad, SKUs afectados y proveedor alternativo se obtienen del catálogo
  sintético y del plan maestro de producción, no del LLM.
- Si falta información crítica → el caso se marca `needs_more_info` y **no
  pasa** al motor de decisión.

### Paso 3 — Decisión (motor determinista)

Reglas visibles y versionadas. Ejemplo:

```
SI stock_days_remaining < safety_stock_days
Y  retraso > 24h
Y  sku_afectado ∈ MPS
ENTONCES criticidad = alta
```

Cada decisión registra **qué reglas dispararon**, qué flags activaron y qué fila
de la tabla ganó. La salida es reconstruible.

### Paso 4 — Explicación (LLM)

Con la decisión ya tomada, el LLM redacta para humanos: resumen ejecutivo,
rationale en lenguaje natural (a partir de las reglas que dispararon, no
inventado), borrador de email al proveedor, nota para planificación.

### Paso 5 — Salida estructurada + revisión humana

```json
{
  "incident_type": "supply_delay",
  "affected_area": "production_planning",
  "severity": "high",
  "recommended_action": "evaluate_alternative_supplier",
  "human_approval_required": true,
  "rationale": [
    "Material required within 24h",
    "Current stock below safety threshold",
    "Production order scheduled tomorrow",
    "Alternative supplier available with 12% cost premium"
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

## 4. Alcance — qué decisiones, y cuáles no

**Sí** (triaje operativo, reversible, con revisión humana):
priorizar una incidencia · escalar o no · clasificar una reclamación · detectar
información faltante · recomendar proveedor alternativo · sugerir acción de
planificación · generar borrador de respuesta · asignar a compras / calidad /
logística / producción.

**No** (fuera de alcance por diseño): decisiones legales, sanitarias o
productivas irreversibles. El sistema *prepara* el caso; la persona decide.

## 5. Módulos

Diseñado como núcleo común de **triaje auditable** con especialización por
dominio.
Para el portfolio: **un módulo impecable**, los demás declarados como extensión.

| Módulo | Estado |
|--------|--------|
| **Supplier Delay Triage** | módulo de referencia (completo) |
| Quality Complaint Triage | extensión declarada |
| Production Planning Exception | extensión declarada |
| Food Safety Documentation Check | extensión declarada |

Cada módulo = un schema de extracción + un set de reglas + un golden set.

## 6. Lo que hace serio a este proyecto: evaluación

No es "sé llamar a una API". Es **sé construir un triaje de IA auditable,
reproducible y verificable**. Por eso el corazón es el **golden set**:

- N casos sintéticos (texto de entrada) con **salida esperada** anotada.
- Harness que ejecuta el pipeline y compara contra el esperado.
- El motor de decisión es determinista → mismo extract validado, mismo output,
  siempre. Eso prueba reproducibilidad, no calidad por sí solo.
- La calidad se prueba comparando severidad, ruta, acción y `fired_rules` contra
  el golden set.
- La capa LLM se evalúa por separado: extracción exacta de hechos críticos,
  evidencia textual y casos incompletos.

Esto permite afirmar con datos: *"el enrutado es correcto en el X% de los casos
del golden set, la extracción de hechos críticos acierta el Y%, y la decisión es
100% reproducible dado el extract validado"*.

## 7. Principios de datos

- **Empresa ficticia.** Cero datos de Maybe ni de ningún cliente real. SKUs,
  proveedores y casos son sintéticos e inventados.
- Los datos de prueba viven en el repo (`data/synthetic/`), versionados.

## 8. Arquitectura de entrega: core + CLI

El trabajo real vive en un **núcleo desacoplado** sin nada de presentación.
Encima, una capa CLI ejecuta casos, evaluación y tests. La TUI se mantiene como
posible extensión futura, pero queda fuera del alcance público hasta
implementarla.

```
                 ┌──────────────────────────────┐
   caso.txt ───► │            core/             │
                 │  extractor (LLM, mockeable)  │
                 │  validator (schema)          │
                 │  decision_engine (YAML)      │ ───► caso estructurado
                 │  explainer (LLM)             │      + drafts + fired_rules
                 └──────────────────────────────┘
                      ▲
                      │
                ┌───────────┐
                │   CLI     │
                │ (tests,   │
                │  golden)  │
                └───────────┘
```

- **CLI** — entrada/salida pura, sin pintar. Es lo que ejecuta el golden set y
  los tests. `clone → run → JSON`.
- **TUI** — mejora futura opcional. No se promete en el README ni en el alcance
  público hasta que exista una implementación usable.

## 9. Decisiones (estado)

| # | Decisión | Estado |
|---|----------|--------|
| **D1** | Entrega actual: core desacoplado + CLI (tests/golden); TUI diferida | cerrada |
| **D2** | LLM: Claude con tool use; abstracción `Extractor` mockeable | cerrada |
| **D3** | Reglas: YAML declarativo versionado, con ID en `fired_rules` | cerrada |
| **D4** | Golden set objetivo ~15-20 casos; prototipo actual con 8 casos y evaluación reproducible | cerrada |
| **D5** | Portfolio: posicionamiento como auditable AI operations triage | cerrada |
| **D6** | System prompt del agente operativo documentado fuera de `AGENTS.MD` | cerrada |
| **DOM** | Dominio: **Lácteos Valdeleche** (cooperativa láctea ficticia) | cerrada |

Detalle de cada decisión en `docs/`: `DATA_MODEL.md`, `DECISION_ENGINE.md`,
`EVALUATION.md`, `MODULES.md`, `OPERATIONS_AGENT_PROMPT.md`.

---

## Notas de diseño (log de conversación)

> Aquí registramos las decisiones según las hablamos, con fecha y razón.

- **2026-06-05** — Documento inicial. Mejoras sobre la propuesta original:
  (a) un módulo excelente en vez de cuatro a medias; (b) el golden set como
  pieza central, no la llamada al LLM; (c) datos sintéticos de empresa ficticia,
  principio explícito.
- **2026-06-05** — Cerradas D1, D3 y dominio.
  - **D1 (entrega):** la entrega pública queda centrada en core desacoplado +
    CLI (tests/golden). La TUI se difiere como mejora opcional para evitar
    prometer una demo visual antes de implementarla.
  - **D3 (reglas):** YAML declarativo versionado. Argumento "auditable por
    negocio": un jefe de calidad puede leer las reglas.
  - **Dominio:** empresa **láctea ficticia** (yogures, leche, postres) en vez de
    cárnica — más versatilidad de portfolio y distancia de Maybe; los lácteos
    dan casos ricos de cadena de frío y caducidad.
- **2026-06-05** — Cerradas D2, D4, D5 (recomendaciones aceptadas) y fijado el
  nombre de la empresa ficticia: **Lácteos Valdeleche**. Generada la
  documentación de diseño completa (`README.md` + `docs/`).
- **2026-06-05** — Reposicionamiento de portfolio: el proyecto se presenta como
  **auditable AI operations triage**, no como copiloto genérico. Diferenciadores:
  structured outputs, validación, reglas versionadas, golden set y trazabilidad.
- **2026-06-05** — Documentado el system prompt del agente operativo en
  `docs/OPERATIONS_AGENT_PROMPT.md`. `AGENTS.MD` queda reservado para las normas
  del agente de programación que trabaja sobre el repositorio.
