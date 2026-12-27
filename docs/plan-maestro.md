# Plan maestro de Hermes Evolution

[Comparador para abrir sin conexión](comparacion.html) · [Verificar las tablas](evaluacion.md#comparar-los-ensayos-desde-el-clon) · [Función para Open WebUI](open-webui.md)

El [diagnóstico de Open WebUI](flujo-chat.md) cubre el texto que parece una herramienta, la falta de respuesta y la coincidencia entre sesiones que empiezan igual. El [ensayo de memoria](referencias.md#cambios-mientras-se-resume-otra-conversación) pasó de 31 a 37 aciertos en 37 turnos. Una segunda ejecución repitió los 37 aciertos. Son resultados del laboratorio. Sigue siendo necesario comprobar el cliente que utiliza cada persona antes de modificarlo.

En la [prueba de instrucciones V80](llamadas.md) la pauta con ejemplos acertó 70 de 70 en el motor repartido y 62 de 70 en la réplica. Ninguna de las tres pautas satisfizo el criterio de la prueba en ambos motores. Se mantuvo la ruta existente.

**Seguimiento de la revisión.** En el [ensayo V26](ensayo-v26.md), la validación por campos alcanzó la meta en V25 pero no en las dos series nuevas. Al [elegir datos presentes en la pregunta](ensayo-v27.md), V27 logró 396/400 en las dos siguientes series y 1.179/1.200 en conjunto. Volvió a fallar el umbral en V25 con 92 y 93 aciertos. Se mantienen los fallos al evaluar cualquier cambio de servicio.

La [comparación de cronología V29](cronologia.md#resultados-de-v29) corrigió 17 errores de 160 consultas temporales sin perder otros aciertos. La nueva serie E quedó en 92 y 91 por motor, por debajo de los 94 exigidos. Los fallos de esa serie proceden de las preguntas de NVMe. Los mismos 37 errores de inventario, prioridad y lecturas de disco aparecen en ambos métodos. Se conserva el selector explícito para las consultas con estado y orden ya conocidos. No se cambia el perfil general del agente.

La [prueba específica de inventario V44](inventario.md#qué-ocurrió-en-las-472-solicitudes) descarta el clasificador de posiciones para esa tarea. El control de cifras acertó 46 de los 48 partes nuevos en cada motor. Al ocultarlas quedaron 13 y 18 aciertos. El plan de V52 ya estaba fijado al terminar V44.

En [V52](lecturas.md#resultados-de-v52), Consulta acertó **1.954 de 2.000** y Posiciones 1.779. Las dos series nuevas dieron 390 y 328 aciertos sobre 400 respectivamente. Se descarta el clasificador de posiciones. Consulta cumple en 17 de 20 condiciones. En una petición con dos justificantes, el motor A falló la etapa de herramienta y evitó leer el saldo de prueba. Queda por resolver ese caso además de las lecturas de disco de E. El [lector de partes](partes.md) tiene su propia prueba con entradas nuevas.

En [V64](partes.md#resultados-de-v64), las dos rutas superaron el objetivo en los dos motores y en ambas series. Partes acertó 399 de 400 frente a 397 de Consulta. Ahorró 94 llamadas sin perder aciertos. Se conserva como opción para entradas con formato y tipo explícitos. El p95 empeoró en las cuatro combinaciones. Siguen abiertos el fallo de continuidad y la [selección de herramientas](llamadas.md) de J.

En la [prueba de propuestas V67](llamadas.md#resultados-de-v67), una pauta hizo que los dos motores propusieran correctamente la consulta aislada de J. Solo 30 de 80 propuestas nuevas con un documento vigente cumplieron el formato. Hubo respuestas mixtas en 148 de los 280 turnos. Se descarta el cambio general. Ninguna de las propuestas se llevó a ejecución.

En [tres chats temporales](referencias.md#correcciones-en-tres-chats-simultáneos) se probaron correcciones, retiradas y una cita. Los 16 resultados de catálogo coincidieron con el historial. En la [prueba de respuesta por fragmentos](llamadas.md#prueba-con-la-función-de-open-webui), el Pipe avisó de las 15 propuestas nativas recibidas en la reproducción y señaló un cierre por longitud. Las comprobaciones de la instalación de cada usuario siguen siendo independientes.

La [comprobación de capacidad](capacidad.md) ya se ha medido en dos equipos físicos con una réplica de referencia. El [panel 3D](panel.md) ayuda a distinguir ubicación del proceso, consumo y tráfico de cada ruta.

En el [ensayo a 256k](contexto-visual.md#recuperar-una-entrada-después-de-cambiar-de-imagen), una repetición inmediata reutilizó 262.047 tokens y mantuvo la respuesta incorrecta. Al alternar con otra imagen, el motor omitió guardar un estado de 19,12 GiB. La [captura 3D](reutilizacion.html) permite ver el regreso al documento. Para comprobar un campo exacto, se mantiene la lectura de la fuente.

## Punto de partida V25

[Inicio](../README.md) · [Fases de instalación](fases.md) · [Datos de V25](../data/v25.csv) · [Informe visual](revision-v25.html)

**Revisión del 26 de diciembre de 2026.** La prioridad es terminar una tarea correcta, con una sola ejecución autorizada y un resultado que resista la recarga. Compara los tiempos por acierto además de los tokens por segundo.

El clon instala una referencia local con Hermes Agent. La tabla describe ensayos del laboratorio con dos DGX Spark y un modelo mayor. Los resultados del laboratorio requieren sus respectivos pesos, configuración y hardware. Puedes revisar las cifras publicadas con Python sin descargar los modelos.

## Dos motores comparten una dependencia

![El motor A reparte las capas entre las dos Spark mediante RPC. El motor B reside en la segunda Spark.](../assets/sparks.svg)

| Medida con los mismos pesos Qwen4 GGUF | Principal A | Réplica B |
|---|---:|---:|
| Contexto configurado | 1.048.576 | 262.144 |
| Mediana de generación, 12 conversaciones de 384 tokens | 58,62 tok/s | 72,23 tok/s |
| Velocidad con espera y entrada | 54,99 tok/s | 69,46 tok/s |
| Primer token | 0,478 s | 0,268 s |
| Conversaciones a 100 tok/s o más | 0/12 | 0/12 |

B resulta útil para peticiones que caben en su contexto. Si la segunda máquina cae, se pierde B y A puede quedar sin parte del modelo. Una respuesta HTTP satisfactoria puede coincidir con una GPU ausente o con un enlace roto. La contingencia debe probarse con una respuesta útil en la máquina que sigue disponible.

## Qué cambió al variar las preguntas

| Banco de 100 preguntas | Perfil | Aciertos A · B | Herramientas correctas de 10 A · B | Segundos por acierto A · B |
|---|---|---:|---:|---:|
| V4 conocido | Control | 91 · 94 | 10 · 10 | 0,56 · 0,35 |
| V4 conocido | Precisión | 100 · 100 | 10 · 10 | 0,68 · 0,43 |
| V25 nuevo | Control | 78 · 78 | 6 · 4 | 0,73 · 0,43 |
| V25 nuevo | Precisión | 83 · 79 | 6 · 4 | 1,39 · 0,84 |

Se alternaron motores y perfiles por pregunta con un único cliente. La segunda serie reúne 200 textos únicos, 800 tareas y 880 peticiones. El perfil de precisión cambia algunas instrucciones y presupuestos de razonamiento. Las peticiones de herramienta son idénticas entre perfiles. En inventario, una dirección de devolución ambigua afecta a diez casos. Incluso aceptándolos todos, el mejor resultado en el banco nuevo sería 89/100.

**Cómo leer la cifra de coste.** La suma de los tiempos incluye los fallos. Por ejemplo, A en precisión dedicó 115,2151 segundos a cien tareas de V25. Al dividir entre 83 aciertos salen 1,39 segundos por acierto. La mediana y el p95 se calcularon sobre las duraciones individuales. Los agregados permiten revisar los cocientes y la cobertura de la muestra.

```bash
python3 scripts/results.py
# Con un escritorio Linux, abre el informe autónomo del clon
xdg-open docs/revision-v25.html
```

El informe permite alternar bancos y consultar los errores por familia. También detalla los ensayos posteriores de extracción. En 72 lecturas de saldo por motor, entregar el entero validado evitó cuatro cambios de cifra. En inventario, el cálculo exacto aún dependía de que el modelo extrajera bien los siete campos. Son pruebas dirigidas y permanecen fuera de la nota de V25.

El [ensayo V26](ensayo-v26.md) reúne los dos bancos de referencia y dos variantes adicionales. Permite comparar el cálculo y la entrega literal del campo con ambos perfiles anteriores.

## Prioridades y criterios de aceptación

| Frente | Lo que se pudo comprobar | Qué debe pasar antes de ampliar el uso |
|---|---|---|
| Recuperación | Tras un reinicio físico la réplica quedó en CPU y el principal perdió la conexión. Un visor corregido distinguió ambos fallos al reproducir las capturas. | Recuperar GPU, RPC y respuestas útiles de ambos motores con el nodo recién iniciado, sin intervención. |
| Rendimiento | B genera más rápido para esta muestra. El valor agregado de V22 empleaba otro motor y cuatro clientes. | Medir primer token, p95 y segundos por acierto a igual carga y calidad. |
| Contexto | La prueba de una ruta de Gateway alcanzó 1.002.759 tokens con parámetros temporales. | Recuperar marcas al inicio, en medio y al final, usar una herramienta y reanudar en la interfaz objetivo. |
| Reparto | En una copia del enrutador AIR se corrigieron 588 admisiones inválidas en 5.376 casos de límites. | Verificar reserva mínima, contexto efectivo, cola, p95 y errores con varios clientes. |
| Memoria | En [46 intentos](memoria.md) la mediana del peor turno pasó de 61,85 a 20,87 s entre dos configuraciones de tres sesiones. La [entrega literal](referencias.md) pasó de 17/18 a 18/18 códigos en pantalla, con los mismos 18 guardados en el historial. | Evaluar preguntas libres, correcciones y ambigüedad entre referencias. Verificar integridad y restauración antes de cada migración. |
| Autonomía | El paso dependiente ocurrió una vez durante el incidente. Quedaron 12 de 13 criterios de V23 acreditados. | Observar el paso y su comprobante dentro de la ventana original de 120 segundos en una prueba física. |
| Interfaz | Un Gateway aislado superó 16 escenarios y 50 comprobaciones de permisos y herramientas. En Firefox se ensayaron dos alias, recarga y cinco decisiones de permiso. | [Identificar el Pipe sin conexión](open-webui.md#en-el-navegador-y-sin-conexión) y probar de nuevo con la versión instalada de Open WebUI. Un fragmento XML carece de autoridad para ejecutar una acción. |
| Multimedia | Se verificó la decodificación de tres muestras previas. | Comparar calidad visual, liberación de memoria y continuidad del chat bajo carga representativa. |
| Entrega | Se ensayaron restauraciones locales aisladas. | Que otra persona pueda instalar, verificar y revertir desde un entorno limpio. |

Cada banco nuevo debe alcanzar **94/100 y 10/10 herramientas** en cada motor. Un error en la referencia, el permiso, el número de ejecuciones o el resultado invalida la tarea. Los bancos sintéticos miden estas operaciones concretas. Para cambiar el servicio se necesitan además pruebas en la interfaz de destino, seguimiento operativo y una ruta de vuelta verificada.
