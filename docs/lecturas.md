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
