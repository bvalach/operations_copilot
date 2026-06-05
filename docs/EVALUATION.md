# Evaluation — golden set y trazabilidad

Lo que convierte este proyecto en algo serio. No es "llamo a una API"; es
"construyo un **triaje operativo auditable** con structured outputs, validación,
reglas versionadas, golden set y trazabilidad". El corazón de esa afirmación es
el golden set.

---

## 1. Qué es

Un conjunto de **casos sintéticos** (email de entrada) con su **salida esperada**
anotada a mano. El harness ejecuta el pipeline sobre cada caso y compara. El
prototipo actual incluye 9 casos; el objetivo de portfolio es ampliarlo hasta
unos 15-20 casos que cubran todos los caminos relevantes.

```
data/synthetic/golden/
├── cases/
│   ├── yogur_fermento_retraso_critico.txt
│   ├── leche_envase_retraso_leve.txt
│   ├── nata_falta_info.txt
│   ├── vainilla_retraso_largo_sin_mps.txt
│   ├── material_desconocido_retraso.txt
│   ├── materiales_multiples_ambiguo.txt
│   ├── leche_cadena_frio_retraso_corto.txt
│   ├── nata_proveedor_alternativo_coste.txt
│   ├── nata_retraso_corto_stock_bajo.txt
│   └── ...
└── expected/
    ├── yogur_fermento_retraso_critico.json
    ├── leche_envase_retraso_leve.json
    └── ...
```

## 2. Dos evaluaciones separadas

La clave metodológica: **se evalúan por separado** la capa estocástica (LLM) y la
capa determinista (motor), porque tienen garantías distintas.

### A) Motor de decisión — reproducibilidad exacta

Dado un extract validado, la decisión es una función pura. Se testea con
**igualdad exacta** y sin LLM (el extract se da fijo). Esto debe ser **100%**,
pero ojo: reproducible no significa correcto. La calidad se mide comparando
severidad, ruta, acción y reglas disparadas contra el caso esperado.

```python
def test_decision_is_reproducible(golden_case):
    extract = load_fixed_extract(golden_case)      # sin LLM
    out1 = engine.decide(extract)
    out2 = engine.decide(extract)
    assert out1 == out2                              # determinismo
    assert out1.severity == golden_case.expected_severity
    assert out1.route == golden_case.expected_route
    assert out1.recommended_action == golden_case.expected_action
    assert out1.fired_rules == golden_case.expected_fired_rules
```

### B) Extractor LLM — precisión con tolerancia

El LLM puede frasear distinto. Se evalúa por campos, con tolerancia para texto
libre y exactitud para los hechos que alimentan la decisión. Además, los campos
críticos deben tener una cita de evidencia.

```python
def test_extraction_accuracy(golden_case):
    extract = extractor.run(golden_case.email)       # con LLM (o mock)
    assert extract.delay_hours == golden_case.expected.delay_hours   # exacto
    assert extract.material == golden_case.expected.material         # exacto
    assert extract.source_excerpt
    assert similar(extract.source_excerpt, golden_case.expected...)  # tolerante
```

> En CI por defecto el extractor corre **mockeado** (respuestas grabadas), para
> que el golden set sea reproducible y no gaste tokens ni dependa de la red. Hay
> un flag `--live` para validar contra el LLM real puntualmente.

## 3. Métricas

| Métrica | Qué mide | Objetivo |
|---------|----------|----------|
| **Decision reproducibility** | mismo extract → misma salida | 100% |
| **Decision accuracy from fixed extract** | severidad, ruta, acción y reglas esperadas | ≥ 95% |
| **Routing accuracy** | área de enrutado correcta | ≥ 95% |
| **Severity accuracy** | severidad correcta | ≥ 90% |
| **Critical fact extraction** | `delay_hours`, `material` y proveedor exactos | ≥ 95% |
| **Evidence coverage** | campos críticos con `source_excerpt` | 100% |
| **needs_more_info recall** | detecta casos incompletos | ≥ 90% |
| **Trace completeness** | `fired_rules`, flags, fila y versión presentes | 100% |

El informe se genera por CLI:

```bash
python -m cli evaluate data/synthetic/golden/ --report golden-evaluation.json
```

## 4. Cobertura de casos objetivo (los ~15-20)

El golden set se diseña para cubrir los **caminos**, no solo el caso feliz:

| Caso | Qué prueba |
|------|------------|
| Fermento, retraso 48h, stock bajo, en MPS | cubierto: camino crítico completo (severity high) |
| Envase PET, retraso 6h, stock alto | cubierto: camino leve (severity low, monitor) |
| Leche cruda, retraso corto, en MPS | cubierto: material crítico con cadena de frío y stock ok |
| Email sin indicar horas de retraso | cubierto: `needs_more_info` por evidencia insuficiente |
| Material no reconocido | cubierto: normalización falla → revisión manual |
| Retraso largo pero SKU no en MPS | cubierto: falso positivo de criticidad evitado |
| Proveedor con alternativo más caro | cubierto: alternativa de catálogo y sobrecoste trazado |
| Email ambiguo / dos materiales | cubierto: bloqueo por ambigüedad en schema de un material |
| Material crítico con retraso corto y stock bajo | cubierto: criticidad por material y stock, no sólo por horas |
| Cadena de frío afectada | cubierto: flag `cold_chain_sensitive` trazado |
| Extract válido pero regla YAML inválida | cubierto en tests de configuración, no como caso de email |

## 5. Lo que se puede afirmar al final

Con esto, el README puede decir, con datos detrás:

> *"El triaje acierta severidad/ruta/acción en el 9X% de los casos del golden
> set, la extracción de hechos críticos acierta el 9X%, el 100% de las decisiones
> incluye trazabilidad completa y el motor es 100% reproducible dado un extract
> validado."*

Eso es lo que distingue un portfolio que comunica seniority: no promete
autonomía mágica, muestra límites, pruebas y una cadena de decisión auditable.
