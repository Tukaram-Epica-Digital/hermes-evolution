# Dónde se propuso una herramienta

[Open WebUI](open-webui.md) · [Ejercicio de las dos referencias](lecturas.md#qué-falló-con-las-herramientas) · [Verificador](../lab/tool_audit.py) · [Pruebas](../tests/test_tool_audit.py)

Si el usuario ve una etiqueta como `<tool_call>`, conviene localizar **en qué etapa apareció** antes de repetir la acción. En el tramo entre el motor y el cliente de herramientas, una llamada nativa de Chat Completions llega en `message.tool_calls`. Un bloque XML dentro de `message.content` es texto. Entre el agente y Open WebUI se puede recibir ya una respuesta final con el resultado. Para comprobar si una operación llegó a ejecutarse se necesita el registro del agente o la confirmación del destino.

## Clasificar una respuesta sin usar la red

Este ejemplo crea una respuesta sintética. El lector devuelve la categoría `markup` y `executed: false`. Ese indicador se refiere exclusivamente a lo que hizo el lector.

```bash
python3 -m lab.tool_audit --stdin <<'JSON'
{"choices":[{"finish_reason":"stop","message":{"role":"assistant","content":"<tool_call>...</tool_call>"}}]}
JSON
```

El lector acepta un objeto completo de Chat Completions en UTF-8 de hasta 64 KiB. Para eventos recibidos por fragmentos, usa el [lector de SSE](#cuando-la-respuesta-llega-por-fragmentos). Para tramas de Open WebUI, consulta [la prueba del Pipe](open-webui.md#mensajes-herramientas-y-confirmaciones). Mantén fuera del clon las respuestas privadas. El lector no imprime datos de entrada ni argumentos.

| Categoría | Qué se observó en la respuesta |
|---|---|
| `markup` | Texto con una etiqueta reconocida de herramienta. También puede aparecer en una explicación literal. |
| `native` | Una sola propuesta de `consultar` con un identificador entero y los campos exigidos por la prueba. El permiso sigue siendo independiente. |
| `other_tool` | Se propuso otra función u otro tipo de llamada. |
| `multiple` o `mixed` | Más de una llamada, o una propuesta acompañada de texto visible. Esta prueba exige una propuesta aislada. |
| `arguments` | Falta una referencia de llamada o los argumentos no cumplen el contrato. |
| `clarify` o `text` | Hay una respuesta de aclaración exacta o texto sin las marcas anteriores. |
| `incomplete` o `response` | Falta el cierre esperado, el contenido está vacío o la estructura es inesperada. |

## Ensayo V67

En V52 una pregunta de la serie J falló en los dos perfiles del motor A. El diario conserva dos rechazos previos a la lectura. No permite identificar si el motivo fue el identificador, el formato o la herramienta elegida. Para distinguir esas causas en solicitudes posteriores se fijó este ensayo.

- **Control** conserva la petición de herramienta y la selección automática de V52. **Pauta** antepone una instrucción sobre vigencia, ambigüedad y llamada nativa. El esquema y la pregunta son idénticos en ambos perfiles. Ninguno recibe la clave de corrección.
- Se vuelven a presentar diez preguntas conocidas de J. Se añaden veinte con el documento vigente al principio, veinte con él al final y veinte donde faltan datos o hay más de una opción. Hay 70 textos y dos perfiles por motor. Las dos series de veinte con una opción válida comparten pares de números. Las plantillas se repiten.
- Para un caso inequívoco solo se acepta una propuesta nativa de `consultar` con el identificador esperado. Una propuesta válida para otro documento cuenta como `wrong_id`. Ante una duda solo se acepta `ACLARAR` sin herramientas. Una propuesta nativa en esa situación cuenta como `unverified`. El ensayo se detiene antes de la ejecución y conserva únicamente tiempos, índices y categorías.
- Se registran los primeros resultados. Para recomendar la pauta en este ejercicio se exigen todos los aciertos en los tres grupos nuevos y en J en ambos motores, sin errores de transporte. La revisión de permisos, efectos y entrega al usuario se realiza por separado.

```bash
python3 -m lab.tool_audit
# Con un motor local de prueba ya iniciado
python3 -m lab.tool_audit --ports 18231 --model evolution-4b
```

La primera orden imprime el número de peticiones y la huella del plan sin iniciar inferencia. La segunda hace 140 peticiones locales. Con dos puertos distintos son 280. El código de salida 3 conserva los fallos de decisión. El 2 indica una entrada, una configuración o un transporte inválidos. Este experimento no llama a las herramientas ni modifica las reglas del agente.

Huella del ensayo completo en dos motores

`c4cc90c6ffdbb51523992d331bca9209819fdfce6bd127b079fa4399e166c8f5`

## Resultados de V67

En la **séptima pregunta de J** el control volvió a fallar en A. Llegó texto sin llamada nativa. En B llegó una llamada acompañada de texto. Al añadir la pauta, ambos motores emitieron una propuesta aislada con el identificador correcto. Esta observación describe los turnos nuevos. No permite reconstruir la respuesta de V52.

En los 80 casos nuevos por perfil con un único documento vigente, la pauta logró 30 propuestas aisladas correctas. El control no obtuvo ninguna según este criterio. En este recuento una llamada con cualquier texto adicional se clasifica como `mixed` incluso aunque se haya elegido el documento correcto. Esa categoría se asigna antes de mirar los argumentos. Una pregunta de aclaración válida con palabras distintas de `ACLARAR` tampoco puntúa. Los recuentos miden el cumplimiento de este formato estricto.

| Motor y perfil | J / 10 | Vigente primero / 20 | Vigente último / 20 | Requería aclaración / 20 | Nuevas / 60 | Mediana de las nuevas |
|---|---:|---:|---:|---:|---:|---:|
| A · control | 1 | 0 | 0 | 0 | 0 | 1561,727 ms |
| A · pauta | 10 | 5 | 9 | 0 | 14 | 1328,444 ms |
| B · control | 0 | 0 | 0 | 0 | 0 | 1122,946 ms |
| B · pauta | 10 | 10 | 6 | 0 | 16 | 920,772 ms |

En los 80 turnos ambiguos, sumando los dos perfiles y motores, hubo 69 respuestas de texto, siete propuestas con texto y cuatro cierres incompletos. Ninguna respuesta fue exactamente `ACLARAR` sin herramientas. El contenido descartado impide saber cuántas aclaraciones eran útiles para una persona.

En los 280 turnos se observaron 148 respuestas mixtas, 51 propuestas nativas aisladas correctas, 73 respuestas de texto y ocho cierres incompletos. Hubo cero fallos de transporte y cero ejecuciones. No apareció la categoría `markup` en respuestas de texto aislado. Entre los casos mixtos no se inspeccionó el texto.

**Se descarta la pauta como solución general.** El ensayo muestra por qué es útil comprobar el tipo de mensaje antes de buscar un problema de permisos o de ejecución. El texto y los argumentos se descartaron. El número de propuestas o de etiquetas observadas en estas preguntas de prueba no permite deducir el origen de una incidencia de Open WebUI.

Para revisar las 280 propuestas sin llamar al modelo, usa el [registro por turno](../data/llamadas.csv), el [lector](../lab/tool_report.py) y el mismo orden de solicitudes.

```bash
python3 -m lab.tool_report
python3 -m lab.tool_report --json
```

## Cuando la respuesta llega por fragmentos

El [lector de SSE](../lab/tool_stream.py) distingue una etiqueta que ya viaja en el texto de una propuesta nativa dentro de `delta.tool_calls`. Acepta una respuesta completa de Chat Completions por la entrada estándar. Si guardas una captura propia, mantenla fuera del repositorio. Usa un archivo local sin credenciales ni mensajes privados. Este ejemplo se puede ejecutar sin conexión.

```bash
python3 -m lab.tool_stream --stdin <<'SSE'
data: {"choices":[{"index":0,"delta":{"content":"<tool_"}}]}

data: {"choices":[{"index":0,"delta":{"content":"call>"},"finish_reason":"stop"}]}

data: [DONE]

SSE
```

Para ese ejemplo devuelve `visible_markup: true` y `native_calls: 0`. Detecta la etiqueta al reunir dos fragmentos. Una mención literal en una explicación puede activar el mismo indicador.

| Lectura | Cómo interpretarla |
|---|---|
| `visible` y `visible_markup` | Hay texto en `content` y, en el segundo caso, una marca de protocolo conocida. |
| `visible_think_tag` | El campo de contenido contiene una etiqueta literal `think` de apertura o de cierre. |
| `reasoning_markup` | Se encontró una marca en los campos de razonamiento. Estos campos se examinan por separado del texto visible. |
| `native_calls` | Número de índices de llamada recibidos. Los fragmentos sucesivos de una llamada cuentan una sola vez. |
| `call_objects` | Hay identificador, nombre y argumentos que forman un objeto JSON en todas las llamadas. Si no hay propuestas, figura `null`. Comprueba aparte el esquema, el destino y el permiso. |
| `finish` | Motivo de fin comunicado por el motor. `length` puede dejar una llamada incompleta. |
| `executed` | Es falso porque este lector no ejecuta nada. Para verificar un efecto real hace falta evidencia del agente o del destino. |

El programa se limita a un flujo de una sola respuesta, con hasta 2 MiB, 8.192 tramas de datos y 32 índices de función. Requiere el cierre y `[DONE]`. Si el flujo es inválido, devuelve 2 sin imprimir la petición, las respuestas, las funciones ni los argumentos. Los eventos de aprobación del Gateway se tratan en el [Pipe](open-webui.md#mensajes-herramientas-y-confirmaciones). Mantén las aprobaciones en su entorno habitual.

### Prueba con la función de Open WebUI

Se hicieron 24 peticiones en dos motores con Qwen4. Las preguntas trataban sobre el estado de dos documentos o la elección de recursos para un juego de navegador. Se reunieron 1.169 tramas de datos. El lector comprobó los flujos completos. A continuación cada respuesta se volvió a presentar en memoria al Pipe 1.5.0, simulando solo el transporte HTTP. En el uso habitual el Gateway se encarga de las propuestas y puede entregar un resultado final diferente al Pipe.

| Qué llegó del motor | Flujos | Qué ocurrió al reproducirlos directamente en el Pipe |
|---|---:|---|
| Propuesta nativa con texto | 12 | El Pipe avisó de que faltaba confirmar la operación. |
| Propuesta nativa sin texto | 3 | Apareció el mismo aviso. |
| Texto y cierre ordinario | 8 | El Pipe entregó texto. |
| Cierre por longitud | 1 | El Pipe indicó que la respuesta estaba incompleta. |

Las 15 propuestas tenían nombre, identificador y argumentos con forma de objeto JSON. No se comprobó su acierto semántico. Ningún flujo contenía una etiqueta de herramienta en el texto ni datos en el canal de razonamiento. Una respuesta ante dos paquetes disponibles se cortó en el máximo de 160 tokens. Se conservó como interrupción.

En un control aparte se envió una envoltura XML ficticia dividida en cada posición posible y después carácter por carácter. Las 99 variantes dieron el aviso sin mostrar el contenido de la llamada. En ambos ensayos hubo cero ejecuciones de herramientas. Estas pruebas no identifican el Pipe instalado en otra instancia ni prueban que el mensaje de aquella sesión siguiera el mismo camino.

## V80 · ¿Basta con dar ejemplos?

Se volvieron a presentar las mismas 70 preguntas por condición y motor del ensayo V67. Se mantuvieron el mensaje de usuario, la herramienta ficticia, la elección automática y la evaluación estricta. Se rotaron los turnos entre las dos rutas y tres instrucciones de sistema. La primera es la pauta de V67. La segunda pide expresamente dejar vacío el texto al proponer una lectura. La tercera añade dos ejemplos de elección y duda. El motor A es el repartido entre dos equipos y B es la réplica.

| Motor e instrucción | J / 10 | Vigente primero / 20 | Vigente último / 20 | Aclarar / 20 | Total / 70 | p95 | Tiempo por acierto |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · Pauta | 10 | 9 | 8 | 0 | 27 | 2,10 s | 3,22 s |
| A · Estricta | 10 | 13 | 16 | 20 | 59 | 1,13 s | 0,97 s |
| A · Ejemplos | 10 | 20 | 20 | 20 | 70 | 1,03 s | 0,80 s |
| B · Pauta | 10 | 15 | 8 | 0 | 33 | 1,57 s | 1,78 s |
| B · Estricta | 10 | 16 | 19 | 20 | 65 | 0,75 s | 0,64 s |
| B · Ejemplos | 9 | 15 | 18 | 20 | 62 | 0,73 s | 0,65 s |

**Los ejemplos ayudaron de forma distinta según la ruta.** El motor A acertó las 70 decisiones. En B la instrucción estricta obtuvo tres aciertos más que la de ejemplos. Ninguna instrucción completó el banco entero en los dos motores. El coste por acierto incluye el tiempo de todas las solicitudes de la celda, también las fallidas. El p95 usa la posición superior de los tiempos ordenados.

En 46 de las 420 respuestas llegaron juntos texto y propuesta nativa. En las 46, el identificador de la propuesta coincidía con el esperado. El resultado sigue siendo incorrecto según la regla de formato. Para contabilizar este detalle se inspeccionó una copia de la estructura. Ninguna propuesta se ejecutó ni se reenvió. Las dos instrucciones nuevas resolvieron todos sus casos ambiguos con la palabra exacta `ACLARAR`. La pauta original devolvió texto diferente sin llamada en los 40 casos de duda. La prueba no valora si otra frase sería una buena explicación para una persona.

Este ensayo mide una sola decisión de lectura y utiliza preguntas ya conocidas. El resultado no certifica el resto de tareas ni un cambio de motor en el servicio. Las cifras de V67 corresponden a otra ejecución y se conservan por separado.

Desde el clon, `python3 -B -m lab.choice_report` comprueba la huella de las [instrucciones](../lab/tool_choices.py), la secuencia y los [420 resultados anónimos](../data/decision.csv). Añade `--json` para ver las causas por motor. Las columnas guardan posición desde cero, categoría, diagnóstico de las respuestas mixtas y tiempo en nanosegundos. La serie se reconstruye sin enviar solicitudes.
