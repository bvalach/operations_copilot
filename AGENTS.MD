# CONCEPTO GENERAL

> Sistema híbrido de triaje operativo con IA generativa para **extraer, validar,
> priorizar y explicar** incidencias sin delegar la decisión en el modelo.

---

# Normas y directrices

## 1. Piensa antes de programar

**No des nada por sentado. No ocultes la confusión. Analiza las ventajas y desventajas.**

Antes de implementar:
- Indica tus suposiciones explícitamente. Si tienes dudas, pregunta.
- Si existen varias interpretaciones, preséntalas; no elijas una sin darte cuenta.
- Si existe un enfoque más sencillo, menciónalo. Si es necesario, cuestiona las alternativas.
- Si algo no está claro, detente. Identifica lo que te confunde. Pregunta.

## 2. Prioriza la simplicidad

**Código mínimo que resuelva el problema. Nada especulativo.**
- Sin funcionalidades adicionales a las solicitadas.
- Sin abstracciones para código de un solo uso.
- Sin "flexibilidad" ni "configurabilidad" que no se hayan solicitado.
- Sin manejo de errores para escenarios imposibles.
- Si escribes 200 líneas de código y podrías escribir 50, reescríbelas.

Pregúntate: "¿Un ingeniero sénior diría que esto es demasiado complicado?" Si la respuesta es sí, simplifica.

## 3. Cambios quirúrgicos

**Toca solo lo necesario. Limpia únicamente tus propios errores.**

Al editar código existente:
- No «mejores» el código, los comentarios ni el formato adyacentes.
- No refactorices lo que no esté roto.
- Mantén el estilo existente, incluso si lo harías de forma diferente.
- Si detectas código muerto no relacionado, menciónalo; no lo borres.

Cuando tus cambios creen elementos huérfanos:

- Elimina las importaciones, variables y funciones que tus cambios hayan dejado sin usar.
- No elimines código muerto preexistente a menos que te lo pida.

La prueba: cada línea modificada debe estar directamente relacionada con la solicitud del usuario.

## 4. Ejecución orientada a objetivos

**Define los criterios de éxito. Repite hasta verificar.**

Transformar las tareas en objetivos verificables:

- "Añadir validación" → "Escribir pruebas para entradas no válidas y luego hacer que pasen".
- "Corregir el error" → "Escribir una prueba que lo reproduzca y luego hacer que pase".
- "Refactorizar X" → "Asegurar que las pruebas pasen antes y después".

Para tareas de varios pasos, indicar un plan breve:

1. [Paso] → verificar: [comprobar]
2. [Paso] → verificar: [comprobar]
3. [Paso] → verificar: [comprobar]

Los criterios de éxito sólidos permiten repetir el proceso de forma independiente.
Los criterios débiles ("hacer que funcione") requieren aclaraciones constantes.
