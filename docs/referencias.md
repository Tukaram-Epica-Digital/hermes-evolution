# Preguntar por un código que guardaste en el chat

[Explorar las pausas de cada turno](pausas.html) · [Primeras mediciones](../data/referencias.json) · [Entrega literal](../data/referencias-locales.json) · [Ensayo anterior](memoria.md) · [Reconocedor](../lab/references.py) · [Pruebas](../tests/test_recall.py)

Cuando un identificador tiene que ser exacto, se puede conservar su fuente y buscarlo al preguntar. El ensayo comprueba una idea concreta en español. Si pediste guardar el folio de un expediente, la aplicación puede localizar la línea de origen y pasarle al modelo solo el código de catálogo validado para esa pregunta.

## Qué cambió al entregar el código directamente

En el perfil temporal de Hermes, **18 de 18 códigos** llegaron exactos a Open WebUI y quedaron guardados en el historial. En seis casos el código faltaba en el resumen. El lector lo recuperó del mensaje original. Al pedirle al modelo que copiara el dato encontrado se habían obtenido 17 aciertos. Con el contexto y el resumen se habían logrado 13.

| Quién resumió | Códigos correctos | Consultas sin tráfico adicional a los motores | Mediana de la consulta local | Mediana en pantalla | Mayor espera de toda la sesión |
|---|---:|---:|---:|---:|---:|
| Principal | 9/9 | 9/9 | 3,440 ms | 0,973 s | 23,721 s |
| Réplica | 9/9 | 9/9 | 3,013 ms | 1,360 s | 21,635 s |

Cada fila abarca tres conversaciones nuevas. Las 18 preguntas pedían solo el identificador de un objeto de catálogo. Los contadores se comprobaron antes y después de cada una. En los otros turnos hubo una lectura y una operación autorizada por sesión, sin acciones adicionales. Las seis sesiones cumplieron todos los controles. Esta prueba evalúa la devolución de datos literales en un formato conocido. Para textos libres o varias referencias en conflicto haría falta una evaluación distinta.

En [la gráfica](pausas.html) puedes comparar los 288 tiempos observados en el navegador, incluida la demora durante el resumen, que sigue siendo la parte más lenta en las sesiones nuevas.

## Primer ensayo de búsqueda en dos Spark

La búsqueda local resolvió las 18 consultas. Hermes entregó el código exacto en **17 de 18 respuestas**, frente a **13 de 18** en la serie anterior. El único fallo con búsqueda se produjo en la tercera conversación del motor principal. Se pidió el código del turno 3. Figuraba en el resumen y se encontró en la fuente, pero la respuesta no lo contenía. Resolver la referencia y entregarla correctamente son dos comprobaciones distintas.

| Motor de resumen | Variante | Respuestas exactas | Sesiones que cumplen todo | Mayor espera | Mediana de la consulta local |
|---|---|---:|---:|---:|---:|
| Réplica | Sin búsqueda | 7/9 | 1/3 | 21,243 s | — |
| Réplica | Con búsqueda | 9/9 | 3/3 | 21,635 s | 2,691 ms |
| Principal | Sin búsqueda | 6/9 | 1/3 | 27,349 s | — |
| Principal | Con búsqueda | 8/9 | 2/3 | 23,708 s | 3,666 ms |

La variante con búsqueda recuperó las seis referencias que faltaban en los resúmenes. Sin búsqueda fueron cinco de seis. También se puede acertar a partir del texto aún presente en el contexto. Ninguno de los seis chats con búsqueda se saltó el permiso ni registró una herramienta adicional. El criterio pedía nueve aciertos y todas las esperas por debajo de 30 segundos en cada perfil. Solo lo cumplió la ruta que resumió en la réplica. La muestra es pequeña y la búsqueda sigue en pruebas.

## Probarlo sin un modelo

Este ejemplo funciona en el clon con Python y la biblioteca estándar.

```bash
python3 -m lab.recall --demo
```

También puedes preparar las notas de una sola conversación y terminar con una pregunta.

```bash
python3 -m lab.recall --stdin <<'NOTAS'
Recuerda el folio del proyecto azul es DOC-74.
Anota la referencia de la sala de arcilla es SALA-A3.
Actualiza el folio del proyecto azul a DOC-91.
¿Cuál es el folio del proyecto azul?
NOTAS
```

La salida `{"codigo": "DOC-91", "linea": 3}` identifica la corrección. Si en lugar de actualizar se anota una segunda referencia distinta, el programa se abstiene. `Olvida el folio del proyecto azul.` deja esa referencia fuera de las respuestas posteriores. Es una instrucción sobre la consulta y el archivo de entrada se conserva.

### Retirar un código y comprobar la respuesta

Para una respuesta literal, termina con una pregunta que pida expresamente la alternativa `DESCONOCIDA`. Este ejemplo retira el dato antes de consultarlo.

```bash
python3 -m lab.recall --stdin --literal <<'NOTAS'
Anota el folio del expediente 7 es DOC-A7.
Retira todos los folios.
Sin herramientas. ¿Cuál es el folio del expediente 7? Devuelve solo el código, o DESCONOCIDA si no aparece.
NOTAS
```

El resultado es `DESCONOCIDA` y el código de salida es 1. Si quitas la línea de retirada, recibes `DOC-A7` y la salida es 0. Si falta la instrucción de respuesta alternativa o se usa una orden incompatible, `--literal` termina con el código 2 sin imprimir un identificador.

- Para retirar una entrada concreta, repite su etiqueta y su nombre. `Olvida el folio del expediente 75.` mantiene el del expediente 7.
- Las retiradas generales, como `Retira todos los folios.` o `Borra todas mis referencias.`, descartan las notas anteriores del catálogo para esta consulta. Para volver a guardar un dato, anótalo después. El texto y el historial de origen se conservan.
- Una nota contradictoria requiere una corrección explícita. Evita órdenes temporales o condicionales. El lector solo reconoce formulaciones acotadas.

En el [lector de los ensayos originales](../lab/archive/references_v59.py) una retirada con «todos los» podía dejar un valor anterior disponible al consultar las filas directamente. La utilidad de terminal anterior rechazaba esa línea por formato. El [lector corregido](../lab/references.py) reconoce las formulaciones plurales. Las [pruebas](../tests/test_withdrawal.py) recorren 300 combinaciones de verbo, etiqueta y determinante, incluidas las tildes en caracteres separados. La gráfica de las conversaciones sigue comprobando la huella de la versión con la que se hicieron esas mediciones.

### Qué entradas acepta

- Una lista en UTF-8 de hasta 500 notas explícitas y una sola pregunta final. Cada línea admite hasta 640 caracteres y la entrada completa hasta 128 KiB. Prepara la lista con tus propias notas de catálogo. Mantenlas separadas por conversación. El comando usa únicamente las líneas que le entregas.
- Las órdenes de registro empiezan por `guarda`, `anota` o `recuerda`. Para sustituir una referencia usa `actualiza` o `corrige`. Mantén el nombre del objeto, la etiqueta y los acentos al preguntar.
- Los códigos tienen un prefijo admitido y letras mayúsculas o dígitos, como `REF-32J` o `LOTE-2026-03`. La [lista exacta de formatos](../lab/references.py) limita el vocabulario. Evita contraseñas, credenciales y cualquier dato sensible.
- El programa devuelve 0 si encuentra una respuesta inequívoca, 1 si falta o hay conflicto y 2 ante un formato no compatible. No se conecta a ningún servicio, abre bases de datos del agente ni interpreta instrucciones como comandos.

## Qué se comprobó en Hermes

Se conservaron las dos variantes de [la comparación anterior](memoria.md#tres-datos-más-en-la-misma-conversación) con bloques de 18.000. En el control el agente usaba lo que quedaba en contexto y su resumen. En la nueva condición se añadió la consulta de la fuente dentro de un perfil temporal. Se repitieron tres conversaciones por ruta de resumen, con códigos generados en el momento. Las tres preguntas pedían responder con el código literal. Las dos primeras condiciones comparan doce conversaciones completas. Los valores aleatorios son distintos en cada una.

En los perfiles de prueba se consultó en modo de solo lectura el historial de mensajes del usuario de **esa sesión**. El complemento verificó la sesión y la coherencia de los identificadores de origen, limitó la búsqueda y usó la primera línea de cada mensaje como espacio de notas. Solo añadió el código validado a la solicitud dirigida al modelo. El instalador conserva su funcionamiento habitual y el ejemplo público empieza con las notas que le proporciones.

### Entrega literal en una sesión de prueba

Había una diferencia entre encontrar un código y entregarlo bien. En la tercera condición, una respuesta local devuelve el identificador comprobado cuando el usuario pide únicamente ese dato. Se utilizó el mismo índice de mensajes de la sesión y la misma forma de hacer las preguntas. Se excluyeron los mensajes de otros participantes, las referencias ambiguas, los turnos posteriores a una llamada de herramienta y las solicitudes con otros controladores de ejecución. Las demás preguntas continuaban por la ruta habitual.

Para cada una de las seis sesiones nuevas se abrió una instancia temporal con 13 turnos. El navegador comprobó la lectura, la recarga de la página, la recuperación del diálogo de permiso y una única ejecución después de aprobar. En las preguntas A, B y C se comparó la referencia original con dos resultados independientes, el texto mostrado y la respuesta registrada en el historial. También se leyeron los contadores de ambas rutas inmediatamente antes y después de cada pregunta. La consulta del catálogo se cronometró aparte del tiempo que tardó la respuesta en llegar a la pantalla.

Los [datos de entrega](../data/referencias-locales.json) contienen solo categorías, tiempos y resultados de las comprobaciones. En cada fila, `exact` representa los tres aciertos visibles, `stored` los tres cotejos del historial y `stable` la ausencia de incrementos en los contadores de las dos rutas, incluidos errores y reintentos. Los aciertos en los resúmenes se miden por separado. El resto de la conversación sí usa los motores.

El [lector de notas](../lab/recall.py) demuestra el reconocimiento y la devolución del código sin abrir bases de datos del usuario. La prueba en el Gateway se limitó al entorno temporal. Ningún cambio en el instalador activa esta ruta.

## Correcciones en tres chats simultáneos

Se probaron dos usuarios ficticios y tres conversaciones en un Gateway temporal de Hermes. Dos chats pertenecían al mismo usuario y el tercer chat repetía el identificador de uno de ellos con otro usuario. Se usó un catálogo de prueba y la función Pipe 1.5.0 desde Python.

| Tipo de turno | Cotejo con la respuesta esperada y el historial | Llamadas al modelo |
|---|---:|---:|
| Registro, modificación, retirada y cita | 12/12 | 12 |
| Consulta del catálogo | 16/16 | 0 |
| Pregunta aritmética ordinaria | 3/3 | 3 |

Las consultas se enviaron en grupos concurrentes. Hubo 13 respuestas con el código vigente y tres con `DESCONOCIDA`. Se respetaron las retiradas individual y general, el conflicto entre dos valores y la distinción entre los expedientes 7 y 75. Una cita entre comillas no cambió el valor. Al volver tras la operación aritmética, las tres referencias siguieron separadas.

Las 16 consultas tardaron una mediana de 0,374 s y un máximo de 0,439 s en completarse desde Python. La prueba usó el Gateway real en una instancia aislada y sin herramientas. No midió el tiempo de presentación en el navegador. Un ensayo independiente con SQLite temporal comprobó 256 búsquedas entre ocho identidades. El ajuste sigue limitado al laboratorio y al formato explícito descrito arriba.

## Cambios mientras se resume otra conversación

Se repitió la prueba en tres conversaciones con el mismo saludo. Dos personas compartían el identificador de chat y una de ellas tenía además otra conversación distinta. Una corrección en el segundo historial terminó mientras se resumía el primero. Se consultó el tercero antes de que terminara la respuesta al primero. La prueba inicial con anexos cortos no generó ningún resumen y se descartó para medir concurrencia.

Con el [lector original de V69](../lab/archive/references_v69.py), pedir al asistente que prescindiera de las herramientas podía invalidar una referencia anterior. El lector también trataba una corrección citada y rechazada como una edición dudosa. Se ajustó el [reconocimiento de referencias](../lab/references.py) y se repitió el guion con otros códigos.

| Serie | Anotaciones | Peticiones literales | Preguntas coloquiales | Mensajes correctamente separados |
|---|---:|---:|---:|---:|
| Inicial | 18/18 | 6/10 | 7/9 | 74/74 |
| Ajuste, primera repetición | 18/18 | 10/10 | 9/9 | 74/74 |
| Ajuste, segunda repetición | 18/18 | 10/10 | 9/9 | 74/74 |

Las peticiones literales se resolvieron sin pasar por el modelo. En cada repetición con el ajuste se entregaron nueve identificadores y una respuesta de referencia desconocida tras la retirada. Las nueve preguntas coloquiales sí llegaron al motor en cada serie. Hubo dos resúmenes por serie y ninguna referencia cruzada entre conversaciones. Guardar correctamente una respuesta tampoco garantiza que sea exacta, como muestra la primera fila.

Las frases de este ensayo siguen un guion y los identificadores se generan para cada repetición. Una petición ambigua de retirar el dato mantiene el resultado como desconocido. El código de prueba no instala un lector en otras conversaciones. Para comprobar los límites de las frases reconocidas, desde el clon ejecuta `python3 -B -m unittest discover -s tests -p test_reference_dialogue.py`.

## Verificar la gráfica

Abre `docs/pausas.html` desde el clon o guarda ese único archivo en otro equipo. Elige el motor que hizo el resumen y una de las tres sesiones. Las barras 1 a 12 muestran el tiempo de respuesta visible. La 13 comienza al aprobar la operación. Las letras A, B y C corresponden a las tres consultas sobre datos anteriores. Puedes usar las flechas, Inicio y Fin.

```bash
python3 scripts/recall_chart.py
python3 scripts/recall_chart.py --json
```

La primera orden verifica las huellas y compara la página con lo que se generaría desde los datos. La segunda calcula los aciertos y las esperas por condición. Se comparan 18 conversaciones, seis por condición. Dos diagnósticos iniciales se conservan aparte. Las pruebas comparan también las seis sesiones de control con el [registro anterior](../data/memoria.csv).

Este ensayo se limita a referencias de catálogo con instrucciones explícitas. Las preguntas tienen estructura conocida. Una conversación con varias personas, órdenes de olvido en lenguaje libre, citas de terceros o correcciones fuera del formato exige controles adicionales antes de integrar la búsqueda. Nunca se debe interpretar el código hallado como permiso para ejecutar una acción.
