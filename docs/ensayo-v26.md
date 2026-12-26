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
