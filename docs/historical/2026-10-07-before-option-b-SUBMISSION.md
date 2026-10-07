# Proyecto · Informe, análisis de fallo y presentación

Este documento deja preparada la estructura del trabajo. Las casillas de resultados reales no se completan con éxitos sintéticos. No se realizó una entrega al docente ni una evaluación AndroidWorld en esta preparación.

## 1. Qué pide el material recibido

La evaluación indicada en ambos documentos es 40% trabajo individual, 40% proyecto y 20% presentación. Para el proyecto: clase con `step()`, tres tareas de distintos niveles, tres intentos cada una, grabaciones, trazas y clasificación de fallos. El syllabus añade análisis de al menos un fallo, una mejora y comparación antes/después. Son 18 episodios para comparar dos variantes sobre el mismo plan.

Tamaño del grupo, calendario y distribución de orales discrepan; confirma esos datos con el docente. El tiempo indicado para presentar es 10-30 minutos más 5-10 de preguntas. Ajusta esta estructura al tiempo que efectivamente te asignen.

## 2. Resumen del proyecto que ya puedes explicar

«Construimos un agente GUI que separa observación, decisión del modelo, ejecución validada y verificación externa. Seleccionamos ContactsAddContact, MarkorCreateNote y BrowserMultiply. Investigamos si conservar números observados y calcular con Python reduce errores de valores en una tarea secuencial. La versión actual tiene demos de funcionamiento y un runner de evaluación; faltan resultados reales en el entorno del curso».

Al obtener resultados, sustituye la última frase por el estado observado y la configuración concreta. No afirmes una reducción de errores antes de medirla.

## 3. Análisis de fallo completado sobre la maqueta

**Caso controlado:** BrowserMultiply, variante base. El selector fixture introduce deliberadamente el producto `1`. La pantalla devuelve «Incorrect product» y el agente declara fin. El verificador devuelve 0.

**Causa primaria utilizada:** `lost_value`, inyectado para comprobar memoria/cálculo. La declaración final también permite observar `false_done`; documenta cuál eliges como causa primaria y por qué. No es una inferencia acerca de un LLM: el guion fue diseñado así.

**Cambio:** guardar factores observados en cinco slots y usar producto calculado por Python. El primero se guarda antes del primer clic. El harness devuelve error si un elemento no contiene un entero o faltan slots.

**Comprobación:** las pruebas sintéticas mejoradas completan la tarea y una prueba de falsa declaración sigue dando fracaso. Es evidencia de funcionamiento del programa. La mejora de éxito de un modelo en Android permanece sin medir.

Este caso es útil para aprender el método de análisis. Si el trabajo exige fallo de un agente real, necesitas elegir uno de la evaluación real y repetir este análisis con su vídeo/traza.

## 4. Plantilla para analizar cada fallo real

| Campo | Qué debes escribir |
|---|---|
| Identidad | ID de ejecución, variante, tarea, repetición, versión/configuración |
| Objetivo | Parámetros solicitados y criterio oficial |
| Evidencia | Paso/línea de traza y tiempo del vídeo |
| Primer desvío | Acción/observación donde deja de seguir una ruta válida |
| Consecuencia | Qué estado produjo y cómo afectó al objetivo |
| Clase primaria | grounding / too_early / lost_value / wrong_app / false_done |
| Hipótesis | Qué cambiaría la causa del fallo |
| Intervención | Cambio concreto y limitado |
| Reprueba | Mismo caso y casos comparables, presupuesto y entorno |
| Límite | Qué todavía no demuestra la comparación |

No clasifiques `error_unverified` de infraestructura como una tarea fallida por razonamiento sin evidencia. Si no hubo verificador, conserva esa incertidumbre.

## 5. Resultados reales que debes completar

| Tarea | Base: éxitos/3 | Mejora: éxitos/3 | Pasos/tiempo | Causa observada |
|---|---|---|---|---|
| ContactsAddContact | Pendiente | Pendiente | Pendiente | Pendiente |
| MarkorCreateNote | Pendiente | Pendiente | Pendiente | Pendiente |
| BrowserMultiply | Pendiente | Pendiente | Pendiente | Pendiente |

`data/experiment_plan.json` contiene las dieciocho filas detalladas. Por cada fila conserva vídeo, traza, resultado y configuración. La tasa usa intentos observados; los pendientes quedan separados. Si comparas ejecuciones con distinta visión/modelo/budget, no puedes atribuir la diferencia solo a la memoria.

Las tres repeticiones no justifican una afirmación universal. Si existe mejora, informa exactamente en qué tareas y cuántos casos. Si no existe, investiga selección de elementos, navegación, accesibilidad y coste añadido sin ocultar el resultado.

## 6. Guion de presentación de aproximadamente 12 minutos

| Tiempo aproximado | Contenido | Evidencia útil |
|---|---|---|
| 0-1 min | Objetivo y tareas | Tabla de criterios |
| 1-3 min | Arquitectura | Observar -> decidir -> validar -> actuar -> verificar |
| 3-5 min | Una trayectoria | Pantalla, acción JSON y resultado |
| 5-7 min | Fallo concreto | Vídeo/traza con primer desvío |
| 7-9 min | Cambio de memoria/cálculo | Funciones y datos observados |
| 9-11 min | Comparación | Tabla real y coste/pasos |
| 11-12 min | Limitaciones y siguiente experimento | Muestra pequeña, accesibilidad, integración |

Si todavía solo tienes la demo, titula esa parte «comprobación sintética del software» y declara que el benchmark real está pendiente. Puedes explicar arquitectura y pruebas sin atribuirles desempeño de AI.

## 7. Preguntas para el oral

**Why did you use Python for multiplication?** “It gives exact arithmetic over explicitly stored observations. The model still has to identify the correct values and navigate the interface.”

**How did you avoid false completion?** “The agent's claim is stored separately. An external verifier inspects the resulting environment.”

**Did you train the model?** “No. I changed tools and context in the harness. The separate RL exercise updates a toy Q-table.”

**Does the demo prove your model is better?** “No. It tests the software with a scripted fixture and a deliberately injected failure. Model performance requires real paired evaluation.”

**What can still fail?** “The model may pick the wrong element, lose a value before storing it, or navigate incorrectly. Missing accessibility text can also prevent the memory action.”

## 8. Antes de llamar terminada a la entrega

Revisa que cada resultado real provenga del verificador y que cada episodio tenga vídeo reproducible/completo y traza. Completa clasificación y análisis; enlaza versiones y código. Mantén el informe coherente con lo que mediste. Las demos y este guion están preparados; esos resultados y revisión final siguen pendientes del entorno real.
