# Elegir un motor con espacio para la respuesta

Una conexión correcta puede terminar en un motor que sigue cargando, una ventana demasiado corta o una instancia solo CPU. El cliente de referencia incluye comprobaciones opcionales para decidir qué servidor acepta el trabajo antes de enviarle una pregunta. El motor local de la [instalación](instalacion.md) ofrece una sola secuencia de 65.536 tokens.

Para capturas y documentos con imágenes puedes [medir la entrada visual](contexto-visual.md) con el proyector de un servidor compatible. En los ensayos, una petición con una sola imagen varió de 46 a 2.070 tokens al cambiar la resolución.

## Comprobar la capacidad

```bash
python3 evolution.py check --ports 18231 18232 --min-context 64000 --require-idle
```

Se examinan los puertos locales en el orden indicado. La primera ruta que cumple las condiciones devuelve una ficha JSON. El modo básico comprueba `/health` y el alias de `/v1/models`. Al añadir una condición, se exige un solo modelo anunciado y se consulta `/slots`. Se comprueba cada identificador de secuencia, su capacidad y si está ocupada.

| Campo | Qué significa |
|---|---|
| `per_sequence` | Capacidad de la secuencia más pequeña. El servidor elige la secuencia y podría asignar la de menor capacidad. |
| `available` y `sequences` | Número libre y total en la instantánea. Dos secuencias de 32.768 permiten dos solicitudes cortas. Ninguna admite una petición de 64.000. |
| `process_gpu_mib` | MiB atribuidos al proceso local si se ha pedido `--require-gpu`. |
| `rpc_connections` | Destinos RPC declarados que se han encontrado conectados a ese proceso. Vale cero para una GPU local sin RPC y `null` cuando no se comprueba la ubicación. |

`--require-idle` exige al menos una secuencia disponible. Otro cliente puede ocuparla entre la comprobación y el envío. El resultado tiene valor de observación y no bloquea la secuencia. Para `agent`, activar una condición eleva el mínimo efectivo al menos a 64.000. Ese es el umbral que exige la biblioteca fijada para esta integración.

## Contar entrada y salida

```bash
python3 evolution.py budget "Devuelve solo 37 + 15." --max-tokens 64 --ports 18231
python3 evolution.py ask "Devuelve solo 37 + 15." --max-tokens 64 --ports 18231 --budget
```

`budget` envía el cuerpo de la petición al contador del motor elegido, incluido el texto. El contador de llama.cpp aplica la plantilla de chat y devuelve `input_tokens`. El cliente resta esa entrada y `output_reserve` a `per_sequence`. Un margen de cero cabe exactamente. Si falta un token, se rechaza la generación. El comando `budget` nunca pide una respuesta al modelo. `ask --budget` sí la pide si los datos son suficientes y la ruta supera una segunda comprobación.

El servidor debe admitir `/v1/chat/completions/input_tokens`. Un recuento inválido, un cambio de alias, capacidad o número de secuencias y la pérdida de una condición solicitada interrumpen la operación. Se puede seleccionar otra ruta mientras se comprueba su disponibilidad. Una vez enviado el texto al contador o al generador, el cliente evita reenviarlo a otro motor. `agent` prepara su propio historial dentro de Hermes y no admite `--budget`. La reserva de salida para `ask` y `budget` es de 96 por defecto.

En el [gateway local de texto](servicios.md), arranca un proceso en primer plano con las mismas condiciones.

```bash
python3 gateway.py --ports 18231 18232 --min-context 64000 --require-idle --budget
```

El cálculo incluye el historial que se enviará a ese turno. Una respuesta guardada bajo la misma clave y con el mismo cuerpo se puede recuperar aunque el motor ya no esté disponible. La API devuelve HTTP 409 cuando se reutiliza una clave con otro cuerpo, 413 por falta de capacidad para el cuerpo y su salida y 503 cuando no puede confirmar la ruta. El historial conserva únicamente los turnos aceptados. La API limita la reserva a 2.048 tokens.

## Exigir una GPU local

```bash
python3 evolution.py check --ports 18231 --require-gpu --require-idle --min-context 64000
```

Esta opción requiere Linux, acceso al proceso propio, `ss`, `nvidia-smi` y una asignación GPU positiva del proceso que escucha en el puerto. Si hay trabajadores RPC declarados, comprueba los extremos numéricos de sus conexiones TCP establecidas. También comprueba la identidad del proceso antes y después de contar la entrada. Para comprobar un cálculo útil, añade una consulta con resultado conocido y verifica la respuesta.

Al usar un [túnel SSH](instalacion.md#dos-nodos) el puerto local pertenece a SSH. Ejecuta el control de GPU en la máquina del servidor. Desde el túnel se pueden verificar alias, capacidad, ocupación y tokens. La identidad del proceso remoto queda fuera del alcance de esas comprobaciones. El alias anunciado tampoco identifica por sí solo el archivo de pesos. Para eso hay que verificar su huella en cada instalación.

## Comprobación en dos equipos físicos

El 26 de diciembre de 2026 se ejecutó el cliente con un 4B Q4_K_M sobre CUDA y una réplica del mismo 4B en CPU sobre otro equipo. Se usaron dos DGX Spark y un túnel SSH. En el segundo se compiló el motor de CPU desde la revisión fijada y se preparó un entorno nuevo para Hermes. Se reutilizaron los pesos verificados y las fuentes de las revisiones fijadas disponibles en esa máquina. La caché sin conexión no contenía todas las dependencias de Python. La instalación con el archivo de bloqueo completó la descarga. El ensayo no acredita una instalación totalmente desconectada.

| Prueba | Resultado |
|---|---|
| Contar antes de generar | 27, 35 y 368 tokens de entrada. Hubo seis coincidencias de seis al contrastar los tres textos en ambos motores. |
| Capacidad de la réplica en la primera fase | 8.192. Se aceptó la suma exacta y se rechazó un exceso de un token. |
| Consultar con un mínimo de 64.000 | El cliente descartó la ruta de 8.192 antes de entregar la pregunta y eligió la de 65.536. |
| Exigir GPU en el túnel | Se rechazó el puerto de SSH como prueba de una GPU local. |
| Historial de la API | Se observaron 200, 200, 409, 413 y 200 en orden. Quedaron dos turnos nuevos guardados. |
| Retirar el motor de prueba del primer equipo | Con la réplica en 65.536 se obtuvieron 4/4 respuestas directas. Hermes devolvió 52 desde el cliente del primer equipo y desde el entorno recién instalado en el segundo. |
| Recuperar el primer motor | La nueva consulta volvió al servidor de CUDA y respondió 52. |

Se cumplieron las 30 comprobaciones de infraestructura y operación. **Dos de las tres preguntas auxiliares de [cronología](cronologia.md) no produjeron una selección**. Al repetir el diagnóstico, el 4B indicó que el estado era indeterminado en ambas. Esos dos errores quedan en el resultado conjunto de 31 comprobaciones favorables sobre 33. Se retiraron los perfiles temporales del ensayo. Los motores habituales y sus reglas de selección se conservaron. La prueba cubre la pérdida de un proceso de referencia y el retorno a la ruta anterior. No se reinició ninguna máquina.
