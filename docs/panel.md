# Panel 3D de Hermes Evolution

[Inicio](../README.md) · [Instalación](instalacion.md) · [Plan maestro](plan-maestro.md) · [Código de la sonda](../viewer/probe.py)

![Demostración sintética con un modelo en ejecución y otro cargando. El recuadro de cámara queda libre.](../assets/panel.jpg)

## Ver el cambio real de 4B a 35B

Ejecuta esta orden en el clon y abre [el seguimiento 3D de la carga](http://127.0.0.1:18290/?mode=route). La vista **Grabación** usa 120 muestras medidas en dos equipos a lo largo de 59,519 segundos. Funciona incluso en un ordenador sin GPU de cálculo. El visor lee una sola captura incluida en el proyecto. El servidor de reproducción no consulta los sensores, motores ni registros del equipo.

```bash
python3 -m viewer --replay
```

Pulsa **Generación** para ver el 4B produciendo tokens. **Liberación** muestra cómo caen las asignaciones del motor y el trabajador. [**30 s**](http://127.0.0.1:18290/?mode=memory&at=30) detiene la reproducción durante la entrada del 35B. **35B cargado** avanza a la primera señal de carga del segundo modelo. Arrastra la barra para examinar las muestras en ambos sentidos. La línea dorada representa la asignación del proceso de inferencia y la azul la del trabajador RPC. Las dos usan la misma escala de 0 a 20 GiB. La línea de un proceso se interrumpe cuando desaparece. La gráfica y la lista de cambios se reconstruyen hasta el punto elegido. Con la preferencia del navegador de reducir movimiento, el recorrido empieza en pausa.

| Punto observado | Proceso principal | Trabajador RPC | Lectura física del proceso pendiente hasta la señal |
|---|---:|---:|---:|
| 4B · 8,504 s | 1.931 MiB | 1.786 MiB | 0 B |
| 4B · 13,506 s | 192 MiB | 334 MiB | 0 B |
| Intervalo · 14,006 s | Ausente | 334 MiB | Sin proceso |
| 35B · 30,011 s | 5.447 MiB | 17.784 MiB | 24.476.237.824 B |
| 35B · 54,517 s | 6.129 MiB | 19.441 MiB | 0 B |

### Los indicadores del frontal

![En el segundo 30, el proceso de la izquierda lee 956,65 MB por segundo y le quedan 22,80 GiB. La conexión hacia la derecha transporta 1,17 GB por segundo.](../assets/frontal.jpg)

En **Memoria** o **Seguir carga** puedes leer los contadores en el frontal de las dos Spark. Puedes girar la escena y acercarte a una de ellas. En las vistas **Exterior** y **Despiece** se retiran los indicadores.

| Momento | Qué muestra cada frontal |
|---|---|
| Carga del proceso | **Lectura** indica bytes físicos por segundo del proceso. Si se conoce el total al arrancar, la barra mide la fracción ya leída y la cifra indica cuánto quedaba. En directo, cuando el motor anuncia el progreso de los pesos, aparece **Pesos** en dorado. |
| Trabajador RPC | **Enlace** indica el tráfico observado en la dirección 01 → 02 en la interfaz asociada. Puede incluir otros procesos. El trabajador comparte el trabajo del principal y no aporta otra ventana de contexto. |
| Motor con contador de contexto | La cifra inferior da posiciones ocupadas y capacidad total. La barra turquesa usa ese límite. La parte dorada indica el prefijo reutilizado si se puede medir. En reposo se ve el porcentaje retenido. |
| Petición activa | **Entrada** y **Salida** identifican el ritmo de tokens. La suma de salidas concurrentes lleva el signo ∑. El guion indica que aún falta una tasa comparable. |

En [el segundo 9,5](http://127.0.0.1:18290/?at=9.5) se ven **62 de 4.096** posiciones y **56,4 tok/s**. En [el segundo 30](http://127.0.0.1:18290/?at=30) se ven los contadores de la imagen. Se cotejaron las 120 muestras, entre ellas 87 durante la carga, 104 con la conexión identificada y nueve con contexto medido. Las categorías se solapan. Al perder la señal o liberar un proceso, se retiran las lecturas que ya no están disponibles.

Para comprobar los cálculos sin levantar el servidor usa `node --test tests/front.mjs`. El [código de los indicadores](../viewer/front.js) funciona con el flujo de muestras existente.

### Verificar una lectura concreta

La orden siguiente devuelve la muestra más cercana. En caso de empate usa la anterior.

```bash
python3 -m viewer.replay --at 30
```

El proceso había leído 11.170.271.232 bytes. Al recibir la señal de carga llevaba 35.646.509.056. La resta da **22,80 GiB pendientes**. La banda verde del NVMe se reduce hasta desaparecer. La cifra requiere conocer el final de una carga ya observada. Tras la señal hubo otras lecturas, que se muestran aparte. El archivo de pesos se conserva en disco. En ese mismo instante el motor comunicó un **30,6 % de los pesos**, una medida distinta. La asignación de memoria puede adelantarse a ambas.

La [captura numérica](../data/swap.csv) guarda tiempos relativos en milisegundos, contadores del proceso en bytes, velocidades en bytes por segundo, memoria en MiB o GiB según el nombre de la columna y avance de pesos en partes por millón. Un campo vacío indica que no se recibió ese dato. Durante la grabación solo el 4B aportó contadores de sesión. El indicador RPC se activa al observar el enlace con el trabajador asociado. El tráfico y el uso de memoria del equipo incluyen otras cargas. Las lecturas de red ya incluyen la parte RDMA.

El [lector](../viewer/replay.py) comprueba la huella y la continuidad de las dos cargas. Un proceso diferente empieza con su propio contador. La primera señal de carga acredita el estado observado, sin verificar la calidad de la respuesta.

## Mapa de contexto en 3D

Con el panel en marcha, pulsa **3D ↗** junto a **Contexto** en una tarjeta. Puedes entrar directamente en el [primer equipo](http://127.0.0.1:18290/?mapa=1) o en el [segundo](http://127.0.0.1:18290/?mapa=2). Las tarjetas muestran el número de tokens y omiten el texto de la conversación.

| Para comprobar | Dónde mirar |
|---|---|
| Qué está midiendo | La esquina superior identifica el origen de la muestra. **En directo**, **Simulación** y **Grabación** comparten la misma geometría. |
| Cuánto cabe | Las 256 celdas representan la capacidad total declarada por las sesiones. Si hay una de 262.144 posiciones, cada celda equivale a 1.024. Con una de 1.048.576, cada celda equivale a 4.096. La última celda puede estar ocupada en parte. |
| Qué parte se ha reutilizado | El prefijo se marca en ámbar mientras hay una sola entrada en curso y contadores compatibles. La zona turquesa es el resto ocupado. Un motor en reposo puede conservar posiciones. |
| Si la carga sigue avanzando | Consulta el gráfico y la duración observada. Pulsa **Ampliar escala** para distinguir cambios pequeños. Para leer una muestra, pulsa la curva o enfócala y usa las flechas. |
| Qué pasa al cambiar de modelo | El historial se corta si cambia el proceso o la capacidad, si falta el contador o si hay una pausa de más de 2,5 s. Se usan hasta 90 muestras del último minuto. El trabajador RPC comparte la carga y carece de contador propio de sesiones. |

Para revisar un instante, pulsa la curva o una barra. El mapa se fija en la muestra elegida. La memoria del proceso, los tokens y el uso de GPU cambian juntos. Con las flechas recorres las muestras. **Última entrada** busca la última con contadores válidos. **Pico** busca la que más tokens reutilizó. Para volver pulsa **Reanudar seguimiento** o la tecla Fin sobre el gráfico.

La altura ámbar de cada barra indica la parte reutilizada de la entrada ya observada. La turquesa indica los tokens nuevos procesados hasta ese instante. Usa la curva superior para leer la ocupación total de la sesión. Un hueco puede corresponder a una consulta que terminó entre dos muestras. El [ensayo de reutilización](contexto-visual.md#cuánto-se-reutiliza-al-volver-al-documento) permite comparar los recuentos finales de la API al cambiar de tarea.

El tablero se puede girar con el puntero o las flechas. Pulsa **↺ Vista** para recuperar el ángulo inicial y **Escape** para volver al panel. La ocupación es lógica. La memoria GPU del proceso también incluye pesos y otras reservas y puede mantenerse estable aunque se llene el contexto.

Prueba el [instante de generación del 4B](http://127.0.0.1:18290/?mapa=1&at=9.5) con `python3 -m viewer --replay`. Hay 62 posiciones ocupadas de 4.096. Para seguir otra entrada casi hasta el límite abre la [captura de 256k](carga-256k.html) desde el clon. El [visor de esa captura](contexto-visual.md#ver-cómo-se-llenó-el-contexto) funciona también sin arrancar el servidor.

Para comprobar el cálculo del mapa sin navegador usa `node --test tests/context.mjs` con Node 26. La prueba opcional verifica huecos, cambios de proceso y la separación de los contadores de entrada y ocupación.

### Planificar la respuesta

En **Contexto · 3D**, abre **Planificar la respuesta**. El visor toma el límite de la secuencia seleccionada. Puedes elegir una reserva de ejemplo o escribir el número exacto de tokens de salida. La entrada máxima equivale al límite menos la reserva. El valor inicial de 8.192 es un ejemplo que puedes cambiar.

| Límite del motor | Entrada propuesta | Salida prevista | Resultado |
|---:|---:|---:|---|
| 262.144 | 262.048 | 96 | Límite exacto |
| 262.144 | 262.048 | 97 | Falta 1 token |
| 262.144 | 253.952 | 8.192 | Límite exacto |
| 1.048.576 | 253.952 | 8.192 | Sobran 786.432 tokens |

Con el campo de entrada vacío se utiliza la ocupación de la muestra, que puede incluir posiciones de la respuesta en curso y trabajo por lotes. Para planificar otra conversación, escribe la entrada completa ya contada, con historial, plantilla, imágenes y definiciones de herramientas. Consulta [cómo medir entradas de visión](contexto-visual.md#comprobar-tu-motor).

La barra representa la entrada en turquesa y la salida prevista en azul hasta el límite. Si se supera, el aviso indica cuántos tokens faltan. Al cambiar de proceso o de equipo se borra la entrada manual y se conserva la salida elegida. Sin una secuencia individual confirmada, el cálculo se suspende.

El cálculo ocurre en la pestaña. No realiza peticiones, no crea reservas y no modifica la configuración. Los límites de una interfaz o un enrutador pueden ser más bajos que los del motor. Que una entrada quepa tampoco garantiza el [recuerdo de una referencia](contexto-visual.md#recuperar-una-entrada-después-de-cambiar-de-imagen).

## Ver una simulación sin motores

Desde la raíz del clon ejecuta esta orden y abre [el panel local](http://127.0.0.1:18290/).

```bash
python3 -m viewer --demo
```

**Simulación** aparece durante todo el ensayo. Los dos modelos ficticios alternan carga, generación y liberación. La demostración funciona sin red, sin credenciales y sin pesos. Para la escena hace falta un navegador con WebGL 2. Con WebGL desactivado se pueden consultar las tarjetas. Pulsa Ctrl+C para cerrar la sesión.

## Leer el motor de este equipo

Arranca [el perfil de tu equipo](instalacion.md) en una terminal. En otra, abre el panel sin la opción de demostración.

```bash
python3 -m viewer --engine 18231
```

En una tercera terminal haz una consulta. Si usas Lite añade `--model evolution-lite`.

```bash
EVOLUTION_STATS=1 python3 evolution.py agent "Responde solo con el resultado de 37 + 15." --ports 18231
```

Deberías ver la actividad de las sesiones y recibir `52` en la terminal. **En directo** indica recepción de muestras. El estado de cada motor se muestra por separado. El visor no inicia modelos, envía preguntas ni conmuta servidores. Para presenciar un cambio, deja el panel abierto al detener un motor de prueba y arrancar otro perfil en el mismo puerto.

- **Memoria** muestra ambas cajas abiertas. Elige un equipo o pulsa 1 o 2 para acercarte. Pulsa Escape para volver.
- **Seguir carga** acerca la cámara al equipo donde se observa un cambio. Puedes girar con el ratón o con las flechas y recuperar el seguimiento pulsando otra vez el botón.
- **Despiece** separa disipación, procesador, memoria y NVMe. En una pantalla ancha, pulsa las etiquetas para localizar el componente.
- **Cámara** reserva un espacio 16:9 para colocar una fuente de vídeo en OBS. El visor no solicita acceso al dispositivo. Usa [la vista sin hueco](http://127.0.0.1:18290/?camera=off) o [el seguimiento](http://127.0.0.1:18290/?mode=route) con enlaces directos.
- **Pausa 3D** detiene el movimiento y mantiene la lectura de métricas. Los cambios y las minigráficas duran lo que dura la pestaña.

## Dos equipos por un túnel SSH

Instala el mismo clon en ambos equipos. Mantén las sondas en loopback. En el segundo, en el directorio del proyecto, ejecuta la sonda sin interfaz gráfica.

```bash
python3 -m viewer --probe-only --engine 18231 --port 18290
```

En el primero, sustituye `equipo-b` por tu destino SSH autorizado. Deja el túnel abierto.

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18291:127.0.0.1:18290 equipo-b
```

En otra terminal del primero, elige la interfaz del enlace directo. Puedes inspeccionar los nombres con `ip -brief link` y añadir `--link` una segunda vez para otro enlace. Si desconoces qué conexión corresponde al par, omite esa opción.

```bash
python3 -m viewer --engine 18231 --peer 18291 --link INTERFAZ
```

El túnel transporta observaciones. Configurar una réplica de inferencia requiere su [propio túnel](instalacion.md#dos-nodos). Si ya tienes un trabajador RPC en el segundo equipo, añade `--rpc PUERTO` en las dos sondas con el puerto real del trabajador. Para correlacionar el enlace se usan los procesos propios, los extremos TCP establecidos y la asignación GPU de ambos. «Destacar RPC en 02» cambia la selección de la escena. La tarjeta del segundo motor conserva su propio contador. La sonda no habilita RPC.

### Opciones para equipos ya configurados

| Opción | Uso |
|---|---|
| `--port` | Puerto del visor o de la sonda. Valor inicial 18290 en la máquina donde se ejecuta. |
| `--require-gpu` | Señala un motor configurado en CPU o una asignación GPU ausente. Usa esta opción en cada equipo donde se exige GPU. |
| `--use-bind` | Para un llama-server propio que escucha en otra dirección privada de **esa misma máquina**. Verifica la interfaz local y el dueño del socket con `ip` y `ss`. Sin esta opción solo se consulta el motor por loopback. |
| `--timings` | Lee cifras de rendimiento del proceso identificado. Requiere un registro `.log` propio abierto en su salida de error o el diario de usuario del arranque actual. No genera registros nuevos. |
| `EVOLUTION_STATS=1` | Variable opcional en el cliente `evolution.py` o `gateway.py` que quieras medir. Guarda tipo, hora, duración, éxito y, cuando estén disponibles, dos recuentos de tokens en `.runtime/usage.sqlite3`. |

Las lecturas de GPU requieren `nvidia-smi` y una GPU visible. Las sondas de red avanzadas requieren el controlador compatible y `ethtool`. Los relojes de los dos equipos deben estar sincronizados. La sonda rechaza una muestra remota con más de cinco segundos de diferencia.

## Qué mide cada cifra

| Indicador | Fuente y límites |
|---|---|
| Modelo | Archivo del proceso identificado por el puerto o alias de `/v1/models`. Los nombres de archivo se reducen al último componente. Un nombre por sí solo no identifica los pesos de forma inequívoca. |
| Tokens por segundo | Diferencia de tokens decodificados entre dos muestras de las mismas tareas activas. Al cambiar una tarea se espera otra lectura. Las respuestas rápidas pueden terminar entre muestras. |
| Entrada | Velocidad de procesamiento de tokens nuevos en la tarea activa. La banda violeta incluye el último intervalo y la media reciente. |
| Contexto | Suma de posiciones ocupadas y capacidad total declaradas por las sesiones, incluso cuando están inactivas. Si las capacidades difieren, se indica también la de la sesión más pequeña. La barra se expresa en tokens. |
| Salida reciente | Diferencia entre contadores de generación de la misma instancia en un tramo observado de hasta 60 s. La media del tramo incluye la espera. También se desglosa la entrada procesada y la reutilizada si hay datos. |
| Última generación | Con `--timings`, solo si coinciden tarea, tiempos y número de tokens de las tres líneas del motor. El tiempo total incluye la entrada. |
| Generación media y acumulados | Métricas que anuncia llama.cpp en `/metrics`. El arranque del clon las habilita. Otros servidores pueden carecer de ellas. |
| Memoria unificada | RAM total menos disponible. En GB10, la memoria asignada a procesos GPU comparte esa capacidad. Sumar ambos indicadores duplicaría memoria. La visualización de los módulos es esquemática. |
| NVMe y flujo de carga | Lecturas del conjunto de discos NVMe y, aparte, bytes físicos leídos por el proceso. Pueden diferir por otros trabajos, caché y almacenamiento distinto. La fracción de pesos solo se dibuja si el propio motor informa de ella. El archivo permanece en el disco. |
| Tráfico | Bytes por segundo de cada interfaz del equipo 01. En mlx5, cuando existen los contadores necesarios, se incluye el tráfico unicast RDMA del puerto virtual una vez. Ese componente se desglosa debajo del total. La velocidad negociada se muestra en Gb/s. |
| Agente | Hasta 128 operaciones medidas del clon. El p50 y el p95 incluyen errores y excluyen las respuestas servidas desde la caché. El contador de Hermes corresponde a procesos `agent`. La API y las consultas directas cuentan aparte. |

Los guiones indican falta de evidencia. Una desconexión interrumpe las curvas. La amplitud de las partículas representa actividad y sentido del flujo, sin equivalencia fija entre cada partícula y un número de bytes.

## Cómo saber si está leyendo una entrada larga

Mientras una sola tarea procesa la entrada y todavía no ha generado ningún token, la tarjeta enseña la banda violeta **Entrada**. La primera columna mide la media de hasta doce segundos. La segunda mide únicamente el último intervalo. La tercera separa los tokens nuevos y los que el motor reutilizó. Un guion indica que falta una lectura válida.

En una [prueba de visión de 256k](contexto-visual.md) aparecieron las siguientes cifras al reproducir los contadores registrados.

| Entrada · 11,5 s | Últimos 0,50 s | Nuevos · caché | Contexto · tokens |
|---:|---:|---:|---:|
| 533,9 tok/s | 0,0 tok/s | 210.944 · 17.692 | 230.684 / 262.144 |

En ese medio segundo el contador permaneció quieto. En los 11,5 segundos anteriores el motor completó otros 6.144 tokens nuevos. De 962 muestras en dos consultas, 823 permitieron calcular la media. En **692 de las 823** el último intervalo marcó cero mientras la media seguía siendo positiva. Un contador puede avanzar a saltos entre lotes. La ocupación puede incluir un lote en curso.

Para medir la entrada usamos la variación de `n_prompt_tokens_processed` de `/slots`. Excluimos `n_prompt_tokens_cache`. La media requiere al menos tres lecturas y dos segundos. Se descarta el tramo si cambia el proceso, el modelo, la tarea, el tamaño de sesión o la entrada reutilizada, si el contador retrocede o si pasan más de tres segundos. Al iniciar la generación, la banda se oculta. Los servidores sin estos campos conservan los demás indicadores.

Prueba la secuencia con `python3 -m viewer --demo`. En la primera tarjeta, la lectura empieza en el segundo diez y la generación en el quince. La tabla recoge una muestra de una de las dos consultas reales. La demostración del visor usa datos sintéticos.

## Cómo ver una respuesta más corta que el intervalo de muestreo

Abre el panel antes de preguntar y espera a que se vea el tiempo observado en **Salida**. Si el motor ha terminado una respuesta entre dos lecturas, **Generación actual** puede estar a cero aunque la salida del tramo haya crecido. El tiempo junto a la salida identifica cuánta historia continua se pudo medir. La tarjeta conserva como máximo un minuto de observaciones del proceso. Por ejemplo, 60 tokens en un tramo de 15 segundos equivalen a 4 tok/s de media, incluidas las pausas.

El cálculo usa la diferencia de `tokens_predicted_total` en `/metrics`. Se exige un proceso local identificado y un alias estable. Una interrupción mayor de tres segundos, un contador que retrocede, una identidad distinta o una lectura incompleta obligan a establecer una nueva referencia. El tramo desaparece hasta tener dos muestras compatibles. El visor no reconstruye lo ocurrido mientras estuvo cerrado. Cada sonda calcula el tramo de su equipo y las duraciones pueden diferir.

En la prueba de cambio de modelo mantuvimos abierto el mismo visor local durante tres arranques en un puerto. Alternamos 4B en GPU, 2B en CPU y 4B en GPU. Las seis respuestas terminaron antes de medir una velocidad instantánea. En cada arranque, la salida del tramo subió de cero a tres y luego a seis tokens. Las dos peticiones sumaron 30 tokens de entrada procesados y 22 reutilizados. Cada total coincidió con las respuestas del motor. El cambio de proceso y una pausa de más de tres segundos borraron el tramo anterior. En el navegador verificamos las tarjetas en 26 anchos.

## Cómo leer los tokens del agente

Con el motor en marcha y el visor abierto, envía dos consultas desde el mismo clon.

```bash
EVOLUTION_STATS=1 python3 evolution.py agent "Devuelve solo la suma de 37 y 15."
EVOLUTION_STATS=1 python3 evolution.py ask "Devuelve solo la suma de 37 y 15."
```

El bloque **Agente** mantiene a la vista la última ejecución de Hermes. Si todavía no hay ninguna, muestra la pregunta directa o la petición a la API más reciente. Abre **Tokens por vía** para consultar el último par de entrada y salida, la suma conocida y la cobertura de cada vía. Por ejemplo, 7/9 significa que hay cifras para siete de las nueve operaciones retenidas. La hora en la cabecera corresponde al evento más reciente, incluida la caché. La línea del último turno muestra su propia antigüedad.

* `agent` inicia una sesión de texto aislada. El proceso de Hermes pasa dos enteros por una tubería local al terminar. La entrada puede incluir instrucciones del agente además de tu pregunta. Se suman las llamadas contabilizadas por esa sesión.
* `ask` y la API registran las cantidades declaradas en `usage` por el motor. Para medir la API, inicia `gateway.py` con `EVOLUTION_STATS=1`. La entrada puede incluir el historial enviado y tokens reutilizados.
* Una petición repetida que recibe la respuesta guardada incrementa el contador de caché una vez. No añade tokens a la suma. Una operación fallida, sin datos válidos o antigua se representa con guiones. Un par con ambos valores a cero también se considera ausente porque es el estado inicial de Hermes.

Las series de los motores cubren a sus clientes. Estas sumas cubren los procesos medidos del clon y se actualizan cuando finaliza cada operación. Evita sumar ambas vistas. La base admite registros anteriores y se limita a las últimas 128 operaciones, incluidas las lecturas de caché. Si la escritura se bloquea, se omite la muestra y el cliente conserva la respuesta.

### Comprobación con inferencia real

Con el perfil CUDA de referencia 4B y un proceso recién iniciado se contrastó el visor con `/metrics` después de cada operación. La columna de entrada del visor coincide con los tokens procesados y los reutilizados por el motor. Los valores dependen del modelo, la plantilla y la caché.

| Operación | Entrada procesada | Entrada reutilizada | Entrada en el visor | Salida en el visor |
|---|---:|---:|---:|---:|
| Un turno de Hermes | 618 | 0 | 618 | 3 |
| Una pregunta directa | 36 | 0 | 36 | 3 |
| Primera petición a la API | 4 | 32 | 36 | 3 |
| Repetición con la misma clave | 0 | 0 | Sin nuevo turno | Sin nuevo turno |

En las tres respuestas nuevas, el motor contó tres tokens de salida. Al repetir la clave devolvió la respuesta guardada y los contadores permanecieron intactos. Se comprobó también que abrir el visor y consultar los detalles en Chromium mantuvo esos contadores.

## Privacidad y retirada

La página usa archivos del clon, incluido [Three.js r181 y OrbitControls](../viewer/three181.js), con su licencia MIT en el encabezado. La sonda consulta los contadores y selecciona campos de las respuestas locales. Nunca entrega el cuerpo de `/slots` al navegador. Evita publicar capturas con nombres sensibles de modelos. El servidor escucha en `127.0.0.1` y no requiere una cuenta. En una máquina compartida, otros usuarios locales pueden acceder a ese puerto.

Cierra con Ctrl+C el visor, cada sonda y el túnel que hayas abierto. Para dejar de registrar operaciones, omite la variable de estadísticas en los nuevos procesos. La base opcional de tiempos se puede retirar por separado cuando ya no se esté usando. No contiene el historial de la API.

## Observar el cambio de tarea

Abre [reutilizacion.html](reutilizacion.html) desde el clon y selecciona **Reproducir en 3D**. El visor usa 1.652 muestras de las Spark, junto con los resultados finales de 15 peticiones. Elige **Otra imagen** y después **Volver** para ver el momento en que el contexto vuelve a llenarse. La escala de 262.144 posiciones se mantiene fija. Puedes girar el mapa y avanzar muestra a muestra con las flechas de la barra de tiempo.

Es una reproducción local. Los rótulos indican qué datos pertenecen al motor y cuáles a la GPU o al nodo completo. Consulta los [tiempos y aciertos después del cambio](contexto-visual.md#recuperar-una-entrada-después-de-cambiar-de-imagen) para comparar los tres tamaños.
