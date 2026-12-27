# Cuánto ocupa una imagen en el contexto

[Inicio](../README.md) · [Mediciones de dos configuraciones](../data/vision.csv) · [Comprobar el motor](capacidad.md) · [Código de las imágenes](../lab/vision_context.py) · [Lectura por secciones](../lab/vision_sections.py)

Una foto de 112 × 112 y otra de 1920 × 1080 recibieron la misma estimación de texto de 20 tokens. Al renderizar la pregunta con el proyector del modelo, el coste real fue de **46 y 2.070 tokens**. El tamaño del archivo PNG tampoco mide el coste de entrada.

## Resultados en una DGX Spark

Usamos Qwen3-VL-4B-Instruct UD-Q4_K_XL con el mismo proyector F16 en dos motores temporales, una sola secuencia por proceso y Flash Attention. Ambos se probaron por separado en la misma máquina. El segundo motor conservó los pesos y cambió el tipo de la caché de claves y valores. La reserva de esta caché es independiente del tamaño del GGUF en disco.

| Medición | 32.768 posiciones · KV F16 | 262.144 posiciones · KV Q8_0 |
|---|---:|---:|
| Memoria atribuida al proceso GPU al arrancar | 8.503 MiB | 24.702 MiB |
| Cómputos de entrada iguales a `usage.prompt_tokens` | 16/16 | 16/16 |
| Color de la última imagen correcto | 16/16 | 16/16 |
| Mediana de la comprobación de entrada | 73,3 ms | 74,8 ms |
| Mediana de la respuesta directa | 233,7 ms | 236,1 ms |

Cada caso pide una sola palabra y admite 24 tokens de salida. Hay doce casos de una imagen, tres de dos y uno de tres. La entrada incluyó la pregunta y la plantilla completa. Con tres imágenes de 896 × 896 el contador llegó a 2.386 tokens. Las cifras corresponden a estos ejemplos y esta versión del motor. El fichero de datos conserva las dos pasadas directas y repite en ambas la estimación inicial del mismo clasificador. El tiempo de comprobación incluye la confirmación de capacidad e identidad posterior al recuento.

En la copia de prueba del enrutador, las 16 consultas también llegaron una sola vez al motor de 32.768 con los mismos recuentos. Ante una suma superior al límite por una posición, el intermediario rechazó la petición con HTTP 413 antes de generar. El enrutador privado queda fuera del instalador público.

## Ver cómo se llenó el contexto

Abre [Visión a 256k](carga-256k.html) en un navegador desde el clon. El HTML funciona sin red, sin modelos instalados y sin un servidor. El cursor se abre en una muestra al 88 %. Elige **Entrada larga** y **Reproducir** para ver el recorrido, o usa las flechas de muestra para avanzar paso a paso. Puedes girar el mapa arrastrándolo o con el teclado. El botón **Supera 32k** salta a la primera muestra de la entrada larga por encima del límite anterior.

La [captura numérica](../data/vision-load.csv) contiene 962 muestras en unos ocho minutos. Las 256 celdas representan la capacidad lógica de la secuencia, a razón de 1.024 posiciones por celda. La memoria que el sistema atribuye al proceso en la GPU se mantuvo en 24.788 MiB durante la captura, con el modelo ya en marcha. El cambio de ocupación se observa dentro de esa reserva.

Al segundo 380,201 el motor mostraba **230.684 posiciones ocupadas**. Indicaba también 17.692 tokens reutilizados y 210.944 ya procesados. Las otras 2.048 posiciones aún no estaban en esos contadores. El intervalo más reciente dio 4.118,68 tok/s de entrada. La media de los últimos 11,5 s rondaba los 534 tok/s. Las actualizaciones por bloques explican que el contador a veces se quede quieto mientras la GPU sigue ocupada.

El CSV usa microsegundos desde la primera muestra. `active` y `changed` indican actividad y cambio de petición. `reading` es la señal de lectura del muestreador. `n` y `tps` miden salida visible durante esa sesión y `prefill` registra la tasa instantánea de entrada. Cuando coinciden las señales de lectura y generación en un mismo intervalo, el visor muestra la salida si `n` es positivo. Las tasas ausentes se conservan vacías. Usa `python3 scripts/vision_load.py` para comprobar que la vista corresponde a la captura.

## Comprobar tu motor

El generador incorpora únicamente datos sintéticos y crea los PNG en memoria. Desde la raíz del clon, puedes consultar el diseño de ambas pruebas sin abrir conexiones ni descargar modelos.

```bash
python3 -m lab.vision_context
python3 -m lab.vision_sections
```

Para probar imágenes necesitas un modelo visual compatible, su proyector y una versión de llama.cpp con `/v1/chat/completions/input_tokens` y `/slots`. La instalación de texto no descarga los pesos visuales. Si ya cuentas con los archivos y has verificado sus huellas, indica sus rutas en `GGUF` y `MMPROJ`. Este ejemplo asume el directorio de compilación CUDA del proyecto, el mismo modelo de la tabla y un puerto libre.

```bash
.runtime/cuda/bin/llama-server --model "${GGUF:?Indica el GGUF visual}" \
  --mmproj "${MMPROJ:?Indica el proyector compatible}" --alias vision-local \
  --host 127.0.0.1 --port 18233 --gpu-layers all --flash-attn on \
  --ctx-size 262144 --parallel 1 --cache-type-k q8_0 --cache-type-v q8_0 --jinja
```

Revisa el contexto nativo, el tipo de caché admitido y la memoria disponible antes de ampliar el tamaño. En esta máquina, mantener simultáneamente el auxiliar habitual y la copia grande activó la protección de memoria de otro servicio de laboratorio. Comprueba el margen para el resto de cargas y la memoria de trabajo de una solicitud larga. El valor observado al arrancar solo describe ese instante.

En otra terminal, `--run` llama al contador. Al añadir `--verify` pide además una respuesta por caso. Si tu servidor ya existe, usa su puerto y el único identificador anunciado por `/v1/models`.

```bash
python3 -m lab.vision_context --port 18233 --model vision-local --run --require-gpu
python3 -m lab.vision_context --port 18233 --model vision-local --run --require-gpu --verify
```

Se imprime un JSON sin imágenes ni respuestas del modelo. El código 2 indica una comprobación incompleta. El 3 identifica una discrepancia en la entrada o un fallo de respuesta. El 0 indica que pasaron los controles solicitados. El servidor de ejemplo se detiene con Ctrl+C.

## Qué ocurrió al llenar la ventana

En el motor de 262.144 posiciones se preparó un registro sintético con una clave al principio, otra en el centro y otra al final. Se pidió copiar las tres y añadir el color de la imagen. Se reservaron 96 tokens para la salida. Se comparó el contador anterior a cada petición con los tokens de entrada de la respuesta.

| Entrada | Tiempo total | Claves correctas | Color |
|---|---:|---:|---|
| 35.584 tokens | 13,306 s | 3 de 3 | Correcto |
| 262.048 tokens | 406,163 s | 2 de 3 | Correcto |

La segunda entrada ocupó el presupuesto exacto. La validación local rechazó una reserva adicional de un token. El modelo declaró haber recibido los 262.048 y perdió la clave central. **Tener espacio para leer todo el documento no asegura recuperar cada dato.** La primera respuesta útil de la prueba grande llegó tras 404,158 s. Un cliente que abandona la solicitud a los dos minutos no llega a ver el resultado.

La herramienta de visión instalada de Hermes también se probó en un directorio de usuario temporal. Recibió un documento similar de 11.500 fichas con la misma imagen. La única solicitud llegó íntegra al motor, con 249.899 tokens y 378,445 s de espera en la conexión local. Recuperó el color y dos claves. También perdió la central. En esta configuración el tiempo de espera del cliente de visión se amplió de 120 a 900 s. Esta decisión depende de los tiempos observados en el equipo.

## Tres maneras de leer las mismas 12.053 fichas

Volvimos a usar el documento sintético de 695.334 caracteres de la prueba de 262.048 tokens, incluida la misma imagen. Las dos alternativas se diseñaron después de conocer el fallo de la entrada completa.

| Método | Tokens de entrada al modelo | Tiempo observado | Resultado |
|---|---:|---:|---|
| Documento completo e imagen | 262.048 | 406,163 s | Se perdió la clave central. |
| Nueve secciones y la imagen en cada una | 263.058 | 88,573 s | Dos respuestas no pasaron la validación y en la quinta faltó la clave central. Se rechazó el conjunto. |
| Búsqueda local de campos y pregunta visual independiente | 46 | 0,702 s | Se recuperaron las claves de las líneas 3, 6.031 y 12.061 y el color correcto. |

Los tiempos de la primera fila abarcan la generación tras el recuento. Los otros dos incluyen controles y cálculo local, desde el documento ya construido. Hubo reutilización de entrada y no se controló el estado previo de la caché entre métodos. La última fila exige campos literales, únicos y con etiquetas conocidas. El resultado demuestra la utilidad de localizar claves explícitas en este caso. La lectura libre de contratos, informes e imágenes complejas requiere otra evaluación.

### Leer campos de un registro propio en el equipo

[El lector](../lab/fields.py) recibe UTF-8 por entrada estándar y devuelve solo el código y la línea de cada etiqueta pedida. En este modo no realiza llamadas al modelo ni necesita una GPU. Pide solo los campos que estás autorizado a consultar.

```bash
python3 -m lab.fields LOTE ZONA <<'DATOS'
Inventario de prueba
CLAVE LOTE = A17-B
CLAVE NOTA = X36
CLAVE ZONA = OESTE4
DATOS
```

Se esperan `A17-B` en la línea 2 y `OESTE4` en la 4. Usa el formato literal `CLAVE ETIQUETA = CODIGO`. La etiqueta empieza por una letra ASCII mayúscula y admite hasta 48 letras mayúsculas, cifras, guiones y guiones bajos. El código empieza por una letra ASCII o una cifra y admite hasta 96 caracteres alfanuméricos, puntos, barras, guiones y guiones bajos. Se permiten hasta 64 etiquetas en 4 MiB. Si falta un campo solicitado o se repite, incluso con el mismo valor, la consulta falla sin devolver un resultado parcial.

### Repetir las dos alternativas con los datos sintéticos

```bash
python3 -m lab.vision_sections --run --model vision-local --port 18233 --require-gpu
python3 -m lab.fields --demo-image --model vision-local --port 18233 --require-gpu
```

El primer comando hace nueve consultas, verifica cada campo contra su sección y exige una única respuesta por clave y un color común. El segundo localiza los campos con Python y muestra al modelo solo una imagen de prueba y una pregunta sobre su color. El modo `--demo-image` es independiente del lector de entrada estándar y no acepta etiquetas. Ninguna de las dos pruebas imprime las respuestas sin validar.

## Cuánto se reutiliza al volver al documento

Se pueden medir tres cosas distintas en una misma consulta.

- **Capacidad de contexto** es el máximo de posiciones admitidas por secuencia. Hay que reservar espacio para la respuesta.
- **Tokens de entrada reutilizados** son posiciones de la petición que el motor declara ya procesadas en `usage.prompt_tokens_details.cached_tokens`. El resto de la entrada se calcula restando esa cifra de `usage.prompt_tokens`. Los nuevos tokens de salida se cuentan aparte.
- **Copia en memoria después de cambiar de tarea** depende del motor y de la memoria disponible para conservar estados anteriores. Que una consulta quepa entera en la secuencia no garantiza que el motor la pueda recuperar después de realizar otro trabajo.

El [ensayo de reutilización](../lab/vision_reuse.py) construye registros sintéticos con una imagen y tres códigos. Ofrece tres tamaños, `corto`, `medio` y `largo`, con 1.624, 6.000 y 12.053 fichas respectivamente. En el motor del ensayo original, las entradas de los extremos medían 35.584 y 262.048 tokens. El recuento depende de la plantilla y el proyector de tu motor.

```bash
# Ver la huella y el orden sin conectarse a ningún servicio
python3 -m lab.vision_reuse --size largo
# Cinco solicitudes reales a un motor de pruebas local que admita imagen y una sola secuencia
python3 -m lab.vision_reuse --run --size corto --port 18233 --model vision-local --require-gpu
```

Para probar el registro mayor, cambia `corto` por `largo`. Reserva un periodo tranquilo. La primera consulta puede llevar varios minutos y la quinta puede volver a procesar todo el registro. El cliente no vacía la caché, no crea ranuras y no cambia los límites de memoria. El experimento sí reemplaza la entrada de la secuencia activa y puede desplazar estados que conservaba el motor.

| Paso | Qué envía el cliente | Qué permite comprobar |
|---|---|---|
| Leer | Registro, imagen y petición de tres claves y color | Tiempo inicial y acierto exacto con la caché existente |
| Repetir | El mismo cuerpo | Cuánto se reutiliza sin intervenir otra tarea |
| Centro | El mismo registro y la misma imagen, con una pregunta más corta al final | Qué sucede al conservar el prefijo y cambiar la pregunta |
| Cambiar | Una imagen azul diferente y una pregunta de color | Que la secuencia efectivamente atendió otro contenido |
| Volver | El cuerpo exacto de Centro | Cuánto del prefijo se conserva o recupera |

El cliente vuelve a enviar la entrada en cada paso. Guarda tiempos de pared desde el envío hasta el primer contenido visible y hasta recibir la respuesta completa. La comprobación previa del presupuesto queda fuera. Cada solicitud debe coincidir con el recuento del motor. El cliente comprueba que se pueda explicar el total sumando entrada y salida y contrasta el contador de reutilización con el progreso cuando está disponible.

La salida incluye un registro JSON por paso, sin texto del modelo. El código de salida 2 indica una ejecución incompleta. El 3 conserva las mediciones de una serie terminada con alguna respuesta incorrecta. Una repetición rápida puede contener exactamente el mismo error. Los [casos de prueba](../tests/test_vision_reuse.py) cubren contadores incoherentes, cortes y respuestas inesperadas.

## Recuperar una entrada después de cambiar de imagen

En la prueba de **Qwen3-VL-4B con 262.144 posiciones, Q8_0 y una sola secuencia**, el primer texto al repetir la entrada larga llegó en 0,269 s. Se reutilizaron 262.047 tokens y la respuesta volvió a ser incorrecta. Para comprobar qué pasaba al cambiar de tarea, se hizo una pregunta distinta sobre la clave central antes y después de mostrar una imagen azul.

| Entrada al preguntar por el centro | Reutilizados antes | Primer texto antes | Reutilizados al volver | Primer texto al volver | Clave exacta antes y después |
|---:|---:|---:|---:|---:|---|
| 262.016 | 261.972 | 0,584 s | 3 | 411,415 s | Ninguna de las dos veces |
| 130.439 | 130.395 | 0,316 s | 3 | 112,918 s | Ninguna de las dos veces |
| 35.552 | 35.508 | 0,103 s | 35.551 | 0,350 s | Las dos veces |

La entrada inicial, que pedía las tres claves, ocupó 262.048, 130.471 y 35.584 tokens respectivamente. Al repetirla de inmediato, el motor procesó solo un token nuevo en los tres tamaños. Con 130.471 y 35.584 devolvió todas las claves y el color. Cuando se le pidió solo la clave central del registro intermedio, agotó los 96 tokens de salida en los dos intentos.

El motor comunicó al cambiar de imagen que había omitido guardar dos estados de **19.580,809 y 9.754,796 MiB** porque superaban los **8.192 MiB** del límite de la caché adicional. El tamaño del contexto se mantuvo en 262.144. Con el registro corto se conservó casi toda la entrada al regresar. El ensayo mantuvo el límite para dejar memoria disponible para los demás servicios.

Los [15 turnos](../data/reutilizacion.csv) se midieron en el orden de la tabla, con una serie por tamaño y dos solicitudes de control de color antes del ensayo. Los tiempos se publican en microsegundos. Los avisos de tamaño se asocian al turno durante el que se registraron y pueden referirse a un estado anterior. Son tres observaciones y no permiten localizar un umbral general de recuperación. Si necesitas una referencia exacta, contrástala con el registro original o usa la [lectura por secciones](#tres-maneras-de-leer-las-mismas-12053-fichas).

### Reproducir la transición con datos de las Spark

Desde una copia local del proyecto, abre [reutilizacion.html](reutilizacion.html). Selecciona la serie de **262.048** y pulsa **Reproducir en 3D**. La animación se construye en el navegador a partir de las [muestras numéricas del panel](../data/retorno.csv). El reloj arranca en la primera muestra activa de la secuencia larga. La velocidad se reduce a ×1 durante el cambio de tarea. Puedes detener la reproducción, mover la barra con las flechas o seleccionar directamente **Repetir**, **Otra imagen** o **Volver**.

- La altura de la curva turquesa compara las posiciones ocupadas con las 262.144 del contexto. La línea azul muestra la utilización de la GPU entre 0 y 100 %. Ambas escalas tienen el mismo origen temporal.
- La vista de una petición terminada desglosa su entrada. Durante la reproducción se muestra el contador de posiciones del motor en cada instante. Puede incluir trabajo reservado por lotes y tokens de respuesta. El prefijo reutilizado figura en ámbar cuando hay una petición activa. Si el motor está en reposo se conserva la ocupación que comunica, sin suponer qué prefijo reutilizará después.
- La memoria GPU del proceso aparece en MiB. La memoria en uso del nodo se obtiene restando la disponible a la total y se indica en GiB. Las dos cantidades se solapan. La potencia, temperatura y actividad de la GPU pueden incluir trabajo de otros procesos. El ritmo de salida es el observado entre muestras. Un guion indica que no hay una lectura aplicable.
- La tabla de cinco peticiones emplea los recuentos finales de la API. El panel muestrea aproximadamente cada medio segundo, con desfase entre la sonda y la interfaz. No se asigna a una llamada el tiempo que hay entre dos muestras. La vista 3D solo utiliza lecturas guardadas.

Los campos de `retorno.csv` emplean milisegundos desde el inicio de la captura, cantidades enteras de tokens y posiciones, actividad en porcentaje, temperatura en grados Celsius, potencia en centésimas de vatio, memoria del proceso en MiB, salida en centésimas de token por segundo y memoria del nodo en décimas de GiB. Los instantes son relativos. Puedes verificar la serie y volver a generar el visor desde los datos locales.

```bash
python3 scripts/reuse_view.py
python3 scripts/reuse_view.py --write
```
