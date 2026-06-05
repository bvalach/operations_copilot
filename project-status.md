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

Nota operativa: el directorio actual no está inicializado como repositorio git,
por lo que no hay diff de control de versiones disponible desde este árbol.

## Estado funcional

- `Supplier Delay Triage`: funcional como módulo de referencia.
- Evaluación golden set: funcional con 3 casos sintéticos.
- CLI `evaluate`: funcional.
- CLI `triage`: funcional para casos bajo `data/synthetic/golden/cases/` con
  fixture esperado correspondiente.
- TUI: declarada como futura capa de demo; no implementada todavía.
- Integración LLM real: definida por protocolos y clases Claude, pero no
  verificada en esta revisión porque depende de credenciales externas.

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
   de 3 casos del objetivo futuro de 15-20.

5. Descripciones inconsistentes en fixtures

   Dos descripciones del golden set no reflejaban exactamente los datos y flags
   actuales. Se corrigieron sin cambiar la lógica esperada.

## Verificación ejecutada

Comandos ejecutados correctamente:

```bash
.venv/bin/python -m pytest -q
.venv/bin/python -m cli evaluate data/synthetic/golden
.venv/bin/python -m cli triage data/synthetic/golden/cases/yogur_fermento_retraso_critico.txt
.venv/bin/python -m compileall core cli tests
```

Resultado:

- Tests: 41 passed.
- Golden set: 3/3 casos passed.
- CLI de triaje: genera JSON completo con contexto, decisión, trazabilidad y
  borradores mock.
- Compilación Python: sin errores de sintaxis en `core`, `cli` y `tests`.

## Riesgos y pendientes

- Ampliar el golden set hasta cubrir los caminos documentados: retrasos largos
  sin MPS, materiales desconocidos, múltiples materiales, cadena de frío,
  proveedor alternativo y reglas YAML inválidas.
- Añadir pruebas específicas de `ClaudeExtractor` y `ClaudeExplainer` con mocks
  de cliente, sin llamadas reales a red.
- Decidir si la TUI sigue dentro del alcance de portfolio o si conviene
  retirarla de la promesa pública hasta implementarla.
- Añadir control de versiones git si este directorio va a mantenerse como repo
  independiente.
- Valorar limpieza de artefactos generados (`__pycache__`, `.pytest_cache`) si
  se inicializa el repositorio.

## Criterio de siguiente iteración

La siguiente mejora con más retorno sería ampliar el golden set antes de añadir
pantallas: refuerza la promesa central del proyecto, que no es la interfaz sino
la trazabilidad y reproducibilidad del triaje.
