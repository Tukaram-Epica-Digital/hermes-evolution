# Comparación V26 en tu equipo

[Inicio](../README.md) · [Plan maestro](plan-maestro.md) · [Preguntas](../lab/cases.py) · [Validación de los campos](../lab/contracts.py) · [Puntuación](../lab/measure.py)

**Pregunta de la prueba.** Si una aplicación conoce la operación y el campo autorizado, ¿le conviene delegar al modelo tanto la extracción como el resultado? En el perfil `contracts` el modelo sigue leyendo la petición. El programa comprueba valores y calcula o entrega el dato cuando la operación lo permite.

## Probar sin servidor

Desde la raíz del clon ejecuta lo siguiente con Python 3.11 o posterior.

```bash
bash scripts/install.sh demo
python3 -m lab.evaluate --ports 18231 18232
```

La segunda orden valida la composición de los bancos e imprime `offline` y `planned`. Con dos puertos se esperan **2.400 tareas**. En esta modalidad no hay puntuación. El programa solo consulta un motor si se añade `--run`. La huella incluye los tres módulos que generan y puntúan las preguntas y los bancos ya generados.

```text
b2924b91bae497f8c23a83565a369e9853226b83b27b4c26691e1fd0985711d7
```

## Probar con un modelo

Arranca [el perfil de tu equipo](instalacion.md) y deja abierta su terminal. Comprueba en otra que el motor anuncia el alias esperado. Para una primera tanda corta usa un banco, tres preguntas y dos perfiles.

```bash
python3 -m lab.evaluate --run --ports 18231 --model evolution-4b \
  --banks A --modes control contracts --limit 3
```

Para Lite sustituye el alias por `evolution-lite`. Con una [réplica y el túnel local](instalacion.md#dos-nodos) puedes comparar los cuatro bancos de una vez. Mantén ambos motores con los mismos pesos y plantilla durante todo el ensayo.

```bash
python3 -m lab.evaluate --run --ports 18231 18232 --model evolution-4b \
  > .runtime/comparacion.json
```

Una tanda completa con un motor ejecuta 1.200 tareas. Con dos, reserva tiempo para las 2.400. Algunas tareas hacen dos peticiones. El programa envía únicamente los ejercicios sintéticos a puertos de `127.0.0.1`, sin seguir redirecciones. Cada servidor necesita `/v1/models` y `/v1/chat/completions`, salida JSON por esquema y llamadas de función compatibles. En caso de fallo de transporte la serie se detiene, conserva el intento y sale con código 2. Comprueba el alias y la compatibilidad antes de iniciar otro ensayo. El archivo de resultados contiene agregados.

## Cómo se comparan las tareas

Cada banco tiene 100 preguntas de diez familias. Son 400 textos distintos. V4 y V25 conservan los enunciados de las pruebas anteriores. Las formas A y B varían los valores, el orden y la redacción. Los cuatro bancos comparten tipos de ejercicios. Al publicar los enunciados se convierten en material de regresión para trabajos posteriores.

| Perfil | Decisión del modelo | Papel del programa |
|---|---|---|
| `control` | Devuelve un valor, un objeto o pide una lectura de factura y redacta el resultado. | Comprueba la respuesta final. |
| `precision` | Usa instrucciones de extracción o más presupuesto de razonamiento en determinadas familias. | Aplica el mismo criterio de acierto. |
| `contracts` | Extrae campos específicos en cinco familias, pide la factura vigente o resuelve las demás tareas con el perfil anterior. | Valida tipos y límites, calcula el dato o entrega directamente el único campo permitido. |

El programa conoce la familia de cada tarea. Los valores esperados y los comprobantes internos quedan fuera de la petición. El agente de conversación libre todavía tendría que identificar la operación, la autorización y los límites sin ayuda del banco.

- **Capacidad.** Selecciona la menor ventana que admita la entrada y la reserva de salida.
- **Estado.** En los ejercicios con números de puerto, compara el requerido con el conectado, la sonda de sesiones y la memoria asignada. Es una regla simplificada del ejercicio.
- **Continuidad.** Compara el identificador de tarea con el recibo y la autorización. Devuelve una etiqueta de decisión, sin enviar nada.
- **NVMe.** Resta la lectura acumulada del total que alcanzó una captura. Para usarlo hace falta conocer el final observado de la carga.
- **Inventario.** Calcula existencias físicas o disponibles. En V25 las devoluciones se interpretan como salidas hacia el proveedor. En A y B se explicita su sentido.
- **Factura.** Se exige una única llamada nativa de lectura. Solo el documento del supuesto está autorizado. El resultado debe corresponder a la sesión, la tarea, la llamada y la factura. Los saldos son ficticios e incluyen ceros y negativos. El texto generado jamás se evalúa como código.

## Interpretar los resultados

Se alternan los perfiles y motores en serie por pregunta. Un motor puede reutilizar la caché. El tiempo incluye las llamadas y la validación. La prueba local deja fuera la instalación, la espera para obtener una reserva y la verificación inicial del servidor.

| Campo | Lectura |
|---|---|
| `n`, `correct`, `tools` | Tareas, aciertos y casos de herramienta con una lectura correcta y saldo exacto. |
| `calls`, `errors`, `failed` | Peticiones, fallos de transporte y tareas fallidas por familia. |
| `median`, `p95`, `total` | Segundos por tarea en la mediana y en el rango superior del 95 %, y suma de duraciones. |
| `cost` | Tiempo de todos los intentos dividido por aciertos. Si no hay aciertos figura `null`. |
| `meets_target` | Requiere 100 tareas, un mínimo de 94 aciertos, 10 herramientas correctas y cero fallos de transporte en esa condición. |

Evalúa cada perfil, motor y banco por separado. Una prueba corta sirve para revisar la integración. Los promedios entre bancos pueden esconder fallos en tareas nuevas. El laboratorio también verifica pesos, disponibilidad de los motores y recursos antes de cada envío. Los números de un 4B local y un 35B distribuido no son intercambiables.

## Resultado medido con Qwen4 en dos DGX Spark

El 26 de diciembre de 2026 se ejecutaron 2.400 tareas con los pesos Qwen4 de 35B y 3B activos. El motor A reparte capas entre dos máquinas. El B se aloja en la segunda. Las letras de los bancos distinguen conjuntos de preguntas. Las de los motores indican la ruta de inferencia. Las dos rutas pueden compartir recursos.

| Banco | Control A / B | Precisión A / B | Campos validados A / B | Herramientas con campos A / B |
|---|---:|---:|---:|---:|
| V4 | 91 / 94 | 100 / 100 | 100 / 100 | 10 / 10 |
| V25 | 78 / 78 | 83 / 79 | 94 / 95 | 10 / 10 |
| A | 61 / 61 | 79 / 78 | 88 / 88 | 10 / 10 |
| B | 66 / 71 | 83 / 88 | 87 / 88 | 10 / 10 |

Las tres primeras columnas numéricas indican aciertos de 100 en cada ruta. La última cuenta los 10 casos de herramienta por ruta que están incluidos en esos 100. Las lecturas son simuladas y su autorización está definida en el ejercicio.

El programa recibió respuesta a 2.560 peticiones. Dos interrupciones del lanzador entre tareas obligaron a reanudar después de 1.645 y 1.903 registros, con la misma huella y tras verificar el orden completo. Se conservó cada fallo. Los tiempos son de trabajo en serie, con caché potencial y otras actividades del sistema. El [CSV](../data/v26.csv) permite revisar la mediana, el p95 y el coste por acierto por condición con `python3 scripts/results.py`.

**Qué aporta validar los campos.** Frente a precisión, los aciertos suben de 690 a 740 sobre 800, y las herramientas, de 53 a 80 sobre 80. La lectura se presenta directamente después de comprobar el identificador de llamada y el documento. Se ahorra una segunda petición en cada uno de esos 80 ejercicios. Esta ventaja depende de que la aplicación conozca la operación y el documento autorizado.

Los fallos restantes se concentran en inventario (24), cronología de registros (24), referencias JSON (9) y espacio NVMe (3). Los bancos A y B no cumplen el mínimo de 94 en ningún motor con este método. El siguiente [ensayo V27](ensayo-v27.md) mide si restringir las opciones a datos presentes en el texto mejora esas cuatro familias. La configuración de Hermes se mantiene.
