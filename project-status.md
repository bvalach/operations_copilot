# Project Status

Fecha de revisión: 2026-06-05

## Resumen ejecutivo

El proyecto ya no está sólo en fase de diseño: existe un prototipo funcional del
módulo `Supplier Delay Triage` con core desacoplado, reglas YAML, catálogo
sintético, golden set, CLI y tests automatizados.

El estado actual es bueno para portfolio técnico temprano: la arquitectura está
bien orientada, el motor de decisión es determinista y la frontera entre IA
generativa y reglas de negocio está clara. La revisión detectó y corrigió
problemas concretos de ejecución y trazabilidad documental.

## Alcance revisado

- Documentación principal: `README.md` y `docs/`.
- Núcleo de código: `core/`.
- Interfaz CLI: `cli/`.
- Reglas auditables: `rules/`.
- Datos sintéticos y golden set: `data/synthetic/`.
- Tests: `tests/`.

Nota operativa: el directorio ya está inicializado como repositorio git
independiente. Existe un commit inicial y `.gitignore` excluye artefactos
generados.

## Estado funcional

- `Supplier Delay Triage`: funcional como módulo de referencia.
- Evaluación golden set: funcional con 9 casos sintéticos.
- CLI `evaluate`: funcional.
- CLI `triage`: funcional para casos bajo `data/synthetic/golden/cases/` con
  fixture esperado correspondiente.
- TUI: fuera del alcance público hasta implementarla.
- Integración LLM real: definida por protocolos y clases Claude; la capa de
  parsing está cubierta con clientes mock, sin llamadas reales a red.

## Hallazgos corregidos

1. CLI de triaje roto

   `python -m cli triage ...` creaba un `MockExtractor` vacío y fallaba con
   `No mock responses configured`. Se corrigió para cargar el extract esperado
   cuando el caso pertenece al golden set.

2. Mock extractor con fallback inseguro

   Con varias respuestas configuradas, el mock podía devolver la primera
   respuesta aunque no correspondiera al texto. Ahora empareja por clave o por
   `source_excerpt`; sólo usa fallback si hay una única respuesta.

3. Falta de validación temprana de reglas

   `load_rules()` ahora valida configuración básica antes de ejecutar:
   identificadores duplicados, operadores no soportados, condiciones mal
   formadas, flags desconocidos y filas de decisión inalcanzables.

4. Documentación desfasada

   El README decía que la implementación vendría después. Se actualizó a
   "prototipo funcional de referencia" y se corrigieron comandos de quickstart.
   `docs/EVALUATION.md` también se ajustó para distinguir el golden set actual
   del objetivo futuro de 15-20 casos.

5. Descripciones inconsistentes en fixtures

   Dos descripciones del golden set no reflejaban exactamente los datos y flags
   actuales. Se corrigieron sin cambiar la lógica esperada.

6. Golden set ampliado

   El golden set pasó de 3 a 9 casos. Ahora cubre retraso largo sin MPS,
   material desconocido, múltiples materiales ambiguos, cadena de frío,
   proveedor alternativo con sobrecoste, material crítico con retraso corto y
   stock bajo, caso crítico completo, caso leve y falta de información.

7. Pruebas de capas Claude sin red

   Se añadieron pruebas específicas para `ClaudeExtractor` y `ClaudeExplainer`
   usando clientes falsos. Cubren tool use, respuesta sin tool use, JSON válido
   y fallback cuando el texto no es JSON.

8. TUI retirada de la promesa pública

   La documentación pública queda centrada en core + CLI + golden set. La TUI se
   mantiene sólo como posible mejora futura, no como entrega actual.

9. Git e higiene de artefactos

   Se inicializó git, se creó `.gitignore`, se limpió `.pytest_cache` y se
   eliminaron `__pycache__`/`.pyc` generados fuera de `.venv`. Commit inicial:
   `b08d3ed` (`Initial auditable triage prototype`).

## Verificación ejecutada

Comandos ejecutados correctamente:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m cli evaluate data/synthetic/golden
.venv/bin/python -m cli triage data/synthetic/golden/cases/yogur_fermento_retraso_critico.txt
.venv/bin/python -m compileall core cli tests
```

Resultado:

- Tests: 47 passed.
- Golden set: 9/9 casos passed.
- CLI de triaje: genera JSON completo con contexto, decisión, trazabilidad y
  borradores mock.
- Compilación Python: sin errores de sintaxis en `core`, `cli` y `tests`.

## Riesgos y pendientes

- Ampliar de 9 a 15-20 casos para alcanzar el objetivo cuantitativo completo del
  portfolio.
- Añadir una ruta `--live` explícita si se quiere validar el extractor contra un
  LLM real puntualmente.
- Implementar TUI sólo si aporta una demo real, no como placeholder.
- Añadir remoto git cuando se decida dónde publicar el repositorio.

## Criterio de siguiente iteración

La siguiente mejora con más retorno sigue siendo ampliar el golden set hasta
15-20 casos y convertir el reporte de evaluación en una salida resumida para
portfolio.
