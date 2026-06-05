# Modules — triaje auditable por dominio

El sistema es un **pipeline de triaje auditable** (extract → validate → decide →
explain) con un módulo especializado por tipo de incidencia. Cada módulo aporta
tres cosas y reutiliza todo lo demás:

```
módulo = schema de extracción  +  reglas YAML versionadas  +  golden set
         (pipeline, validador, motor, explainer y trazabilidad son compartidos)
```

Para el portfolio: **un módulo impecable**, los otros tres declarados como
extensión con su contrato definido. Calidad sobre cantidad: el objetivo es
demostrar seniority en diseño de sistemas de IA auditables, no acumular pantallas
o módulos a medio hacer.

---

## 1. Supplier Delay Triage — módulo de referencia (completo)

Retrasos de proveedor que amenazan la producción.

- **Entrada:** email de proveedor avisando de retraso.
- **Extrae:** proveedor, material, horas de retraso, motivo, alternativa.
- **Decide:** severidad, ruta, ¿escalar a planificación?, ¿evaluar proveedor alternativo?
- **Reglas clave:** cadena de frío, caducidad del SKU, presencia en MPS, stock de
  seguridad del material.
- **Estado:** módulo de referencia (schema + reglas + golden set + tests).
- **Prueba de valor:** cada salida debe incluir `fired_rules`, flags activos,
  fila de decisión y versión del motor.

Documentado en detalle en [`DATA_MODEL.md`](DATA_MODEL.md) y
[`DECISION_ENGINE.md`](DECISION_ENGINE.md).

---

## 2. Quality Complaint Triage — extensión declarada

Reclamaciones de cliente sobre calidad de producto.

- **Entrada:** reclamación de cliente (email, formulario).
- **Extrae:** lote, SKU, tipo de defecto (organoléptico, físico, fecha),
  gravedad reportada, ¿afecta a seguridad alimentaria?
- **Decide:** ¿bloquear lote?, ¿abrir no conformidad?, enrutar a calidad,
  ¿requiere aviso a autoridad? (siempre con aprobación humana).
- **Reglas clave:** si el defecto toca seguridad alimentaria → severidad mínima
  `high` y `human_approval_required: true` **siempre**.
- **Contrato:** schema `QualityComplaintExtract` + `rules/quality_complaint.yaml`.

> Nota de alcance: este módulo *prepara* el caso. La decisión sanitaria
> (notificar, retirar) es de la persona, nunca del sistema.

---

## 3. Production Planning Exception — extensión declarada

Desviaciones en el parte de producción que rompen el plan.

- **Entrada:** parte de producción / nota de planta.
- **Extrae:** orden afectada, SKU, desviación (rendimiento, avería, merma),
  magnitud, recursos implicados.
- **Decide:** ¿replanificar?, ¿afecta a entregas comprometidas?, enrutar a
  planificación.
- **Reglas clave:** impacto en pedidos comprometidos, capacidad alternativa,
  caducidad del producto en curso.
- **Contrato:** schema `ProductionExceptionExtract` + `rules/production_exception.yaml`.

Conexión natural con el mundo CP-SAT / MPS (guiño a planificación determinista).

---

## 4. Food Safety Documentation Check — extensión declarada

Verificación de que la documentación de seguridad alimentaria está completa.

- **Entrada:** lote/expediente + checklist documental.
- **Extrae:** qué documentos hay, fechas, registros de temperatura, firmas.
- **Decide:** ¿expediente completo?, ¿qué falta?, ¿bloquea liberación de lote?
- **Reglas clave:** documentos obligatorios por familia de producto; registros de
  cadena de frío presentes y dentro de rango.
- **Contrato:** schema `FoodSafetyDocExtract` + `rules/food_safety_doc.yaml`.

> Aquí el LLM brilla leyendo documentación heterogénea, pero el "¿está completo?"
> lo decide una checklist determinista, no el modelo.

---

## Por qué uno completo y tres declarados

Para un portfolio, **un pipeline impecable con tests, golden set y trazabilidad
demuestra más seniority que cuatro esqueletos**. Los tres módulos declarados
prueban que la arquitectura es extensible (mismo pipeline, distinto schema +
reglas), que es justo el argumento de diseño que se quiere defender.

Añadir un módulo nuevo = escribir un schema, un YAML de reglas y un golden set.
Sin tocar el núcleo. Esa es la prueba de que la separación de responsabilidades
está bien hecha: el LLM interpreta, el validador protege, el motor decide, el
explainer redacta y la traza permite auditar.
