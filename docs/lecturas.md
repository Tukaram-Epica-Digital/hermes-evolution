# Cuánto quedaba por leer al cargar el modelo

[Inicio](../README.md) · [Cambio de modelo en 3D](panel.md#ver-el-cambio-real-de-4b-a-35b) · [Calculadora de lecturas](../lab/readings.py) · [Pruebas](../tests/test_readings.py)

Al revisar una carga ya terminada, usa dos valores del mismo contador durante la vida del mismo proceso. Si en la captura se habían leído 13 GiB y al terminar se habían leído 48 GiB, faltaba leer **35 GiB**. El tamaño lógico del archivo puede diferir en ambas direcciones. El contador de lecturas también puede incluir otros archivos del proceso. Un reinicio o un cambio de proceso obliga a separar las series.

Para ver datos medidos en vez del ejemplo, ejecuta `python3 -m viewer --replay` y abre [el segundo 30](http://127.0.0.1:18290/?at=30). El [cálculo con las muestras originales](../viewer/replay.py) conserva los bytes y busca el primer momento en que el nuevo modelo está listo. No hace falta que un modelo interprete esa grabación.

## Comprobar un parte sin conexión

Si tienes campos etiquetados con coma decimal, el [lector de partes](partes.md) reconoce las posiciones y conserva hasta tres decimales. Para indicar tú el orden de tres enteros, sigue estos pasos.

La [calculadora](../lab/readings.py) admite un texto breve en español con tres enteros de hasta nueve cifras, cada uno seguido de un espacio y `GiB`. Está pensada para una sola carga. Evita signos, decimales, otros números y unidades mezcladas. Usa primero `--mostrar` para ver las posiciones y confirma su significado al dar `--orden`.

```bash
parte="El archivo ocupa 91 GiB. La lectura acumulada creció desde 13 GiB en la muestra hasta 48 GiB al finalizar."
printf '%s\n' "$parte" | python3 -m lab.readings --mostrar
printf '%s\n' "$parte" | python3 -m lab.readings --orden "archivo muestra final"
```

Con el motor local de prueba encendido, puedes pedir una propuesta. Se envía el texto con los tres números sustituidos por `[A]`, `[B]` y `[C]`. Cualquier otro texto sigue visible para el motor. Revisa la asignación de las cifras en el resultado, especialmente si el informe es ambiguo. El cálculo devuelve el tamaño, el contador en la muestra, el valor al terminar y la diferencia. Rechaza una lectura decreciente. El programa no puede confirmar la identidad del proceso a partir de este texto.

```bash
printf '%s\n' "$parte" | python3 -m lab.readings --proponer --port 18231 --model evolution-4b
```

## Prueba de posiciones y tablas

En [V29](cronologia.md#resultados-de-v29), Qwen4 dejó 37 errores en la ruta de consulta. Había 17 en lectura de disco, nueve en inventario y once al seleccionar una etiqueta. Para revisar esas familias, [V52](../lab/positions.py) conserva la consulta temporal y compara dos perfiles.

- **Consulta** usa la selección de V29. Entre otras cosas, el modelo copia cantidades de una lista de valores posibles.
- **Posiciones** le pide el orden de los datos en [lectura](../lab/readings.py) e [inventario](inventario.md). El código coloca las cantidades originales y calcula el resultado. Cuando hay una tabla de estados con identificadores y separadores explícitos, [el selector](../lab/labels.py) envía solo la pregunta y exige una coincidencia local única. Se usa con etiquetas ficticias. Esa consulta carece de autoridad para conceder permisos o ejecutar tareas.

Los ocho bancos de V29 cuentan como conocidos. Las dos [series adicionales](../lab/forms.py) contienen 200 preguntas nuevas. Incluyen lecturas que superan el tamaño del archivo, contadores que no avanzan, reservas iguales a las salidas y consultas sobre elementos pendientes o rechazados. El programa verifica 1.000 preguntas únicas y diez ejemplos de cada familia por banco. Se repiten plantillas y se admite caché.

```bash
# Genera el plan y comprueba las referencias sin conectarse a ningún motor.
python3 -m lab.positions

# Ensaya ambos perfiles con un servidor local ya iniciado.
python3 -m lab.positions --ports 18231 --model evolution-4b --banks I J --limit 3
```

Con dos puertos locales de prueba y los diez bancos son 4.000 tareas. Los dos perfiles alternan posición dentro de cada bloque. Ambos reciben la familia de tarea conocida. El control de las primeras respuestas se endurece para las dos rutas. Acertar la cantidad final con una asignación incorrecta de los campos o con otra medida cuenta como fallo. Un intercambio de dos cantidades idénticas es indistinguible si se conservan todos los valores por campo. Una consulta de herramienta debe pedir el identificador correcto con una sola lectura. Los saldos de prueba de I y J reutilizan la serie fija de B, con otros identificadores. No se conectan herramientas externas.

La prueba no modifica el agente activo. Para aprobar una condición se mantienen 94 aciertos de 100, diez lecturas correctas de diez y cero errores de transporte. La nota de cada banco y cada motor se examina por separado. La versión del evaluador y las claves quedan identificadas por la huella reproducible que muestra el comando sin puertos.

## Resultados de V52

**Consulta ganó en exactitud y en tiempo por acierto.** Al pedir posiciones en lugar de cifras, la mediana de la espera cayó de 0,705 a 0,679 s. Las respuestas incorrectas aumentaron de 46 a 221. Al incluir esos intentos en el coste, cada acierto pasó de 0,791 a 0,842 s. Descartamos el cambio.

El 27 de diciembre de 2026 se ejecutó el [protocolo previo](https://github.com/Tukaram-Epica-Digital/hermes-evolution/tree/1df62f0881f4ba5c662cbf9ebb5ffec77d4f878b) en dos DGX Spark. Cada una de las 1.000 preguntas se evaluó por las dos vías en los dos motores. Las 4.000 peticiones finalizaron sin errores de transporte. La prueba guardó el primer resultado, también cuando era incorrecto.

| Muestra | Pares | Consulta | Posiciones | Ambos | Gana | Pierde | Fallan |
|---|---:|---:|---:|---:|---:|---:|---:|
| Total | 2.000 | 1.954 | 1.779 | 1.746 | 33 | 208 | 13 |
| I y J | 400 | 390 | 328 | 328 | 0 | 62 | 10 |
| NVMe | 180 | 162 | 85 | 68 | 17 | 94 | 1 |
| Inventario | 180 | 171 | 76 | 70 | 6 | 101 | 3 |
| Prioridad con tabla | 80 | 66 | 63 | 53 | 10 | 13 | 4 |

«Gana» indica que solo acertó Posiciones. «Pierde» indica que solo acertó Consulta. La fila I y J se solapa con las tres familias desglosadas. En esas dos series nuevas, Posiciones perdió 62 aciertos y no corrigió ningún fallo. En los 1.560 pares donde ambos perfiles procesaron la entrada del mismo modo, coincidieron los 1.555 aciertos y los cinco fallos.

### Qué ocurrió con las cantidades

En inventario, Posiciones llegó a la cifra esperada en 89 ocasiones. Solo **76** tenían también los datos de origen correctos. Las 13 coincidencias accidentales, incluidas dos en las series nuevas, constan como errores. En NVMe hubo 85 resultados correctos con Posiciones, frente a los 162 de Consulta. Este resultado corresponde a la asignación automática de las etiquetas. La calculadora del principio recibe los datos ya identificados.

### Qué falló con las herramientas

| Motor | Perfil | Aciertos | I y J, sobre 100 | Herramientas | Mediana | p95 | Tiempo por acierto |
|---|---|---:|---|---:|---:|---:|---:|
| A | Consulta | 977/1.000 | 96 y 96 | 99/100 | 0,881 s | 1,707 s | 0,932 s |
| B | Consulta | 977/1.000 | 99 y 99 | 100/100 | 0,615 s | 1,255 s | 0,651 s |
| A | Posiciones | 876/1.000 | 79 y 77 | 99/100 | 0,820 s | 1,689 s | 1,014 s |
| B | Posiciones | 903/1.000 | 87 y 85 | 100/100 | 0,548 s | 1,230 s | 0,675 s |

**El motor A acertó 96 de las 100 preguntas de J con Consulta y quedó fuera del objetivo.** El séptimo ejercicio de herramienta pedía leer el saldo del justificante vigente junto a otro anulado. Los dos perfiles fallaron en la etapa de herramienta y se registraron cero lecturas en ambos intentos. El diario permite localizar el fallo, pero no conserva los argumentos propuestos por el modelo. B completó las diez lecturas en ese banco.

Consulta cumplió las tres condiciones en 17 de las 20 combinaciones de banco y motor. Falló en E con ambos motores y en J con A. Posiciones solo cumplió en cinco. Sigue abierta la revisión de las peticiones con varias referencias. El [comparador](comparacion.html) permite abrir cada banco y ver el balance por familia.

El [ensayo de propuestas de herramienta](llamadas.md#ensayo-v67) distingue los motivos de rechazo en las nuevas consultas y las mantiene separadas del registro original de V52.

### Recalcular las cifras desde el clon

```bash
python3 -m lab.field_report
python3 -m lab.field_report --json
python3 scripts/comparison.py --pairs v52
python3 scripts/comparison.py --check
```

El [diario de las primeras respuestas](../data/v52-turnos.csv) contiene el paso, el acierto, la lectura de prueba, el acierto en la cifra cuando procede, el tipo de error y la duración en microsegundos. El [verificador](../lab/field_report.py) enlaza cada paso con el orden fijado en el [protocolo](../lab/positions.py). Contrasta los tiempos y los resultados con las [cifras por condición](../data/v52.csv) y los [pares por familia](../data/v52-pairs.csv). La huella identifica el diario original. Las comprobaciones reproducen los recuentos, sin generar otra respuesta ni publicar los textos del motor.

Las cifras corresponden a Qwen4 en dos DGX Spark. El principal usa ambos equipos y la réplica se ejecuta en el segundo. La familia de la tarea ya se conoce. Los tiempos se miden en el cliente e incluyen las respuestas erróneas. La repetición de plantillas y la caché del motor pueden influir en la duración.
