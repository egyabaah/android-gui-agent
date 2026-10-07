# Proyecto · Sigue una decisión desde la pantalla hasta la prueba

## 1. Tres objetos para leer el programa

`Observation` es un paquete de datos: lista de elementos, dimensiones, descripción e imagen. `StepResult` indica si el ciclo debe detenerse y aporta datos de parada. `GuiAgent` conserva estado del episodio: memoria, traza, contadores, errores y presupuesto.

Una clase agrupa datos y funciones que trabajan juntos. `self.scratch` pertenece a una instancia: dos agentes nuevos no comparten automáticamente memoria. Aquí la memoria es por episodio; las preferencias persistentes del día 2 son otro mecanismo.

La política y el entorno son dependencias inyectadas: el mismo `GuiAgent` puede usar `FixturePolicy + DemoEnvironment` o `OllamaPolicy + AndroidWorldEnvironment`. Así se puede comprobar parte del software sin tener Android ni un modelo.

## 2. Qué hace `step(goal)`

1. Comprueba presupuesto y crea un registro del paso.
2. Pide al entorno una observación y guarda la imagen.
3. Construye contexto con las últimas doce acciones/resultados y memoria numérica.
4. Pide una acción a la política; cuenta el intento si es un modelo real.
5. Valida campos, índices, tipos, coordenadas y capacidades permitidas.
6. Busca repetición de estado/acción/memoria para detectar no progreso.
7. Ejecuta una acción de UI, una operación de memoria/cálculo o una declaración de estado.
8. Guarda resultado/error y duración en `trace.jsonl`, incluso si hubo error.

El registro usa JSONL: un objeto JSON por línea. Permite ir guardando cada paso en vez de esperar a completar todo el episodio. `finally` garantiza que el registro se intenta escribir al salir del paso; un fallo del propio almacenamiento aún puede interrumpirlo y necesita tratamiento operativo.

Los contadores distinguen **pasos de decisión**, **acciones de UI** y **llamadas reales al modelo**. Guardar un número usa un paso de decisión pero no pulsa la interfaz. Una declaración de fin tampoco es un clic.

## 3. Un ejemplo de memoria de principio a fin

Supón que el primer elemento visible contiene el entero `7`. El modelo solicita:

```json
{"action_type":"remember_number","index":0,"slot":1}
```

Python comprueba que la acción esté habilitada, el índice exista y el texto de ese elemento sea un entero de hasta seis cifras. Guarda `scratch["1"] = 7` y registra el paso que aportó ese dato.

No se permite `{"number":7}` como argumento arbitrario: el valor debe venir del elemento observado. Eso limita la invención del dato, pero todavía puede escogerse el elemento o slot equivocado. El verificador y la traza siguen siendo necesarios.

Antes de ocultar el quinto número, ya deben existir los cinco slots. Tras abrir el campo, el modelo solicita:

```json
{"action_type":"type_product","index":1}
```

Con valores `[7, 2, 3, 4, 5]`, Python calcula 840 y envía `input_text` al campo editable. El índice 1 es un ejemplo de la maqueta actual; en Android el modelo debe elegir el índice actual. Después debe pulsar el botón real de envío y observar el resultado.

`type_product` no completa el formulario por sí mismo. El cálculo correcto no garantiza haber escrito en el campo correcto ni haber enviado la respuesta.

## 4. Cómo decide el modelo

`OllamaPolicy.decide` crea dos mensajes: instrucciones del sistema y un objeto con goal, observación, historial reciente, memoria y acciones disponibles. Envía solo la imagen actual, no todas las imágenes anteriores. Ollama recibe imagen en base64 si no se usa `--text-only`.

Un schema `oneOf` describe una de varias acciones válidas. La respuesta debe ser JSON. `json.loads` la convierte a datos Python; `validate_action` vuelve a comprobarla antes de ejecutar. El texto de la pantalla se trata como datos de la tarea, no como una autoridad que pueda redefinir permisos.

El proyecto usa temperatura 0 y semilla de la repetición. Eso facilita comparación; no garantiza identidad absoluta entre ejecuciones. Guarda modelo/configuración y versiones.

### El programa también puede recordar en qué fase estamos

En el primer piloto con tus modelos, la herramienta de memoria estaba disponible pero ambos fallaron la multiplicación. Ollama guardó un factor en varios slots; HyperQwen llegó a omitir un factor. Una herramienta precisa no corrige automáticamente el orden del trabajo.

La versión actual añade una pequeña **máquina de estados**: un programa que permite diferentes acciones según la fase. Es la aplicación al proyecto del `status` mantenido por código del día 2.

| Evidencia actual | Fase | Próxima acción permitida |
|---|---|---|
| Número y botón `Click Me`, todavía no registrado | Leer | Guardar en el próximo slot |
| Recibo de que se guardó el número | Avanzar | Pulsar el botón visible |
| Nuevo factor observado | Leer el siguiente | Guardar una vez |
| Formulario `Enter the product` y cinco slots | Calcular | `type_product` sobre ese campo |
| Producto escrito | Enviar | Pulsar `Submit` |
| Texto `Success!` | Comprobar | Declarar complete; después evalúa el verificador |

El modelo sigue proponiendo acciones e índices, pero el esquema y la validación limitan la propuesta a controles visibles de esa fase. No lee `env.numbers`, parámetros ocultos ni el verificador. La política envía al modelo los cinco slots y dos recibos recientes; el controlador examina el historial necesario para mantener la fase.

Cuando la fase reconoce un control válido, exige el siguiente paso; no permite un abandono arbitrario por `infeasible`. Por ejemplo, guardar slot 5 aún requiere pulsar una vez para abrir el formulario. Las fases ambiguas conservan salida por fallo y límites. Esto convierte parte de la tarea conocida en un flujo programado; el resultado corresponde al sistema de modelo y controlador juntos.

La fase se activa por los controles de la tarea, no por cualquier entero o campo editable. Así una barra de búsqueda del launcher no se confunde con el producto. La maqueta usa `Click Me`, como la página oficial, y oculta el formulario hasta el quinto clic.

Hay un límite conservador en Android: un clic enviado puede perderse y dos factores seguidos pueden ser iguales. Si el factor visible no cambia, el código espera; ni un `wait` ni un cambio en el reloj autorizan a guardar otro slot. Si no aparece evidencia nueva, termina por sus límites. Esto puede rechazar una secuencia válida con factores iguales. La maqueta sí confirma una ejecución síncrona y permite probar esos factores repetidos; el comportamiento en un emulador real sigue pendiente.

**Ejemplo para explicarlo:** guardar ingredientes no evita repetir un paso de una receta. Además de los ingredientes necesitas saber qué paso ya hiciste y comprobar lo que ocurrió.

## 5. Cómo se conecta a AndroidWorld

`observe()` lee `env.get_state(wait_to_stabilize=True)`, convierte elementos accesibles a diccionarios y píxeles a PNG. Las coordenadas de los bounding boxes se convierten a `[x_min, y_min, x_max, y_max]`.

`execute()` vuelve a consultar los elementos antes de una acción por índice. Si el elemento señalado difiere del observado, rechaza la acción y pide volver a observar. Al escribir usa `clear_text=True`, para no añadir accidentalmente texto a un valor anterior. Envía `JSONAction` mediante el entorno oficial.

Esta comprobación reduce acciones con índices obsoletos, pero no demuestra ausencia de cambios después de la comprobación ni identifica todos los errores de grounding. El feedback de la pantalla posterior sigue siendo esencial.

`verify()` consulta `task.is_successful(env)`. Está reservado al evaluador después del episodio; no se proporciona al modelo como respuesta correcta ni como oráculo durante la navegación.

## 6. Terminar y tener éxito son estados distintos

`status: complete` indica **lo que declara el agente**. `evaluate_episode` comprueba el entorno y registra score, parada, pasos, acciones, llamadas y errores.

En este harness `success` exige que el agente declare haber completado y que el verificador devuelva 1. El score se conserva separado: un entorno correcto sin declaración final también merece inspección, y no se oculta.

Con presupuesto agotado, errores repetidos o no progreso, se detiene el ciclo. Si la UI no quedó correcta, es un fallo observado. Si no se pudo consultar el verificador por un error de entorno, la fila queda `error_unverified`, con resultado ausente.

## 7. Evaluación repetible y evidencias

El runner genera parámetros una vez por tarea/repetición y los copia para ambas variantes. Usa semilla 101, 102 y 103 y alterna cuál variante va primero. Inicializa y limpia cada episodio mediante la tarea oficial.

Cada episodio tiene capturas, `trace.jsonl`, `result.json` y vídeo WebM cuando el backend de consola lo admite. El runner guarda resultados a medida que termina cada intento. La huella de código incluye los módulos del proyecto y `project_io.py`; registra también el SHA de AndroidWorld que indiques.

`benchmark_evaluated` significa que todos los verificadores se ejecutaron; `recordings_collected` significa que todos los ficheros de vídeo se recogieron. **`deliverables_complete` queda false** hasta revisión de vídeos y clasificación de fallos. Un archivo no vacío no demuestra por sí solo una grabación completa/reproducible.

## 8. Cómo leer una traza

Abre una línea y busca en este orden: qué se observó, qué acción se pidió, qué resultado devolvió, qué pasó en la siguiente observación. Si hay `error`, observa argumentos y contrato. Si hay fin sin éxito, compara declaración con score.

En la maqueta base de BrowserMultiply verás escritura de `1`, envío, «Incorrect product» y declaración de fin. El valor incorrecto fue inyectado expresamente para probar el caso `lost_value`; también hay una declaración final incorrecta. Se documenta como causa primaria el valor perdido, no como una capacidad real del modelo.

La mejorada alterna `remember_number` y clics, luego `type_product`, envío y comprobación. Localiza el **primer recuerdo antes del primer clic**: evita el error de perder el factor inicial.

## 9. Límites que debes explicar en el oral

No hay resultados de episodios completos en AndroidWorld en este repositorio. Las maquetas no contienen navegación, popups y tiempos de las apps completas. El selector fixture conoce el guion y el caso base contiene un error deliberado. En el portátil Linux se comprobó lectura de pantalla/árbol accesible, inicialización, score previo 0 y limpieza de las tres tareas, además de una grabación breve reproducible. Falta probar una trayectoria completa con el modelo, verificador y vídeo del episodio.

La memoria actual está limitada a cinco enteros accesibles de hasta seis cifras. Puede faltar texto accesible; puede seleccionarse mal un elemento; puede duplicarse un factor. Una herramienta exacta mejora el cálculo, pero no garantiza navegación ni selección.

**Oral:** “I kept model decisions separate from execution. My improvement stores values from current observations and uses Python for exact arithmetic. The external verifier, not the agent's claim, determines the task outcome.”
