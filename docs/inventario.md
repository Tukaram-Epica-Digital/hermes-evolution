# Inventario con cantidades locales

[Inicio](../README.md) · [Calculadora](../lab/inventory.py) · [Comparación reproducible](../lab/stock_trial.py) · [Pruebas](../tests/test_inventory.py)

En un parte de almacén suelen interesar dos cantidades. El recuento físico incluye las piezas apartadas que siguen dentro. El disponible las descuenta. La calculadora devuelve ambas y muestra qué información usó. Nunca escribe en un inventario.

## Uso sin modelo

Usa un texto breve con tres cantidades en cualquier orden y una entrega en forma de «13 cajas de 18 piezas». Los cinco datos tienen que ser enteros entre cero y 999.999. Las dos cantidades de la entrega deben ser positivas.

```bash
parte="Salieron 39 piezas para el proveedor. Había 96. Se reservan 5. Recibimos 13 cajas de 18 piezas. Calcula las piezas libres."
printf '%s\n' "$parte" | python3 -m lab.inventory --mostrar
```

El resultado permite identificar la función de cada posición antes de operar.

> Salieron [A] piezas para el proveedor. Había [B]. Se reservan [C]. Recibimos [LOTES] cajas de [TAMAÑO] piezas. Calcula las piezas libres.

En este ejemplo A representa las salidas, B el inventario inicial y C lo reservado. Conserva ese orden al ejecutar el cálculo.

```bash
printf '%s\n' "$parte" | python3 -m lab.inventory \
  --orden "salidas inicial reservadas" --medida disponible
```

Se reciben 234 piezas. Al sumar las 96 iniciales y restar las 39 devueltas quedan **291 físicas**. Como hay cinco apartadas, quedan **286 disponibles**. El resultado incluye los datos originales con sus nombres. Revisar la correspondencia sigue siendo necesario.

## Interpretación opcional

> El [ensayo con dos motores](#qué-ocurrió-en-las-472-solicitudes) detectó errores frecuentes al pedir el orden al modelo. Comprueba los campos o usa el orden explícito antes de confiar en un resultado.

Si has iniciado el [motor local](instalacion.md) puedes pedirle que proponga la medida y la función de A, B y C.

```bash
printf '%s\n' "$parte" | python3 -m lab.inventory --proponer --port 18231 --model evolution-4b
```

Las cifras del parte se sustituyen antes de enviar el texto a la dirección de bucle local. La solicitud conserva las palabras del usuario, incluidos nombres o cantidades escritas con letras. Evita cualquier información confidencial. El motor escoge entre seis órdenes posibles y dos medidas, con opción de abstenerse. La aplicación valida y calcula localmente. Una interpretación errónea aún puede producir una cifra plausible. Usa el modo explícito si conoces los campos.

El formato se limita a una entrada de paquetes, cajas, bultos o lotes, una apertura, una salida al proveedor y una reserva. Se excluyen fechas, signos, decimales, otros productos, otras operaciones y totales fuera del contrato. Que un parte pase el control de formato no prueba que su significado sea inequívoco.

## Ensayo V44

Se compara la selección de números presentes en el texto de V27 con la clasificación de las tres posiciones. El primer método puede escoger por error el mismo valor dos veces. El programa comprueba las multiplicidades. Un mismo número puede ser válido en dos campos si aparece en ambos.

El ensayo tiene 70 partes anteriores de siete series y 48 nuevos de G y H. En cada serie nueva se cruzan los seis órdenes de las cantidades con las cuatro posiciones de la entrega. Cada serie pide 12 totales físicos y 12 disponibles. Hay casos con cantidades iguales y con salidas nulas. Las 118 entradas se reducen a **61 textos distintos** al retirar las cifras, 13 de los cuales pertenecen a los casos anteriores. Se admite la caché y se separan los resultados de ambos grupos.

Para puntuar como acierto deben coincidir los valores de apertura, salida y reserva, la medida solicitada y el resultado. Una coincidencia numérica con campos erróneos queda registrada aparte. Se utiliza una sola respuesta por combinación, temperatura cero, sin herramientas ni reintentos. Las dos condiciones incluyen su validación y cómputo hasta el resultado. La selección usa un máximo de 160 tokens y la clasificación de posiciones 80. Los tiempos dependen del equipo, la repetición de textos y la mezcla de peticiones.

```bash
# Plan y huella de los casos. No requiere modelos.
python3 -m lab.stock_trial

# Dos casos de prueba contra un motor de este equipo.
python3 -m lab.stock_trial --ports 18231 --model evolution-4b --limit 2
```

Para comparar dos motores que anuncien el mismo modelo, indica dos puertos locales tras `--ports`. La comparación completa emite 472 registros tras la cabecera. La salida contiene números y categorías, sin transcribir el parte ni la respuesta. Esta prueba específica se mantiene fuera de los porcentajes de las diez familias de V29.

## Qué ocurrió en las 472 solicitudes

**Usa el orden explícito si lo conoces.** Para el modelo del ensayo, convertir el problema en clasificar tres huecos dio peores resultados. En las 48 preguntas nuevas, elegir cifras acertó **46/48 en cada motor**. Con posiciones fueron **13/48 y 18/48**. Un tiempo de respuesta ligeramente menor en algunos casos no compensó el coste de los fallos.

[Revisión que fijó el ensayo](https://github.com/Tukaram-Epica-Digital/hermes-evolution/tree/f0de80d8fb00de559875d464d84840bdb90f5bd5) · [Datos completos](../data/inventario.jsonl) · [Lector](../lab/stock_report.py) · [Comprobaciones](../tests/test_stock_report.py)

| Motor | Casos | Elección | Aciertos | Solo cifra | Mediana | p95 | Segundos por acierto |
|---|---|---|---:|---:|---:|---:|---:|
| A | Previos | Cifras | 67/70 | 0 | 1,091 | 1,266 | 1,131 |
| A | Previos | Posiciones | 30/70 | 6 | 1,044 | 1,259 | 2,463 |
| B | Previos | Cifras | 64/70 | 0 | 0,728 | 0,800 | 0,771 |
| B | Previos | Posiciones | 40/70 | 5 | 0,690 | 0,733 | 1,192 |
| A | Nuevos | Cifras | 46/48 | 0 | 1,082 | 1,249 | 1,120 |
| A | Nuevos | Posiciones | 13/48 | 3 | 1,019 | 1,162 | 3,794 |
| B | Nuevos | Cifras | 46/48 | 0 | 0,685 | 0,817 | 0,729 |
| B | Nuevos | Posiciones | 18/48 | 2 | 0,703 | 0,746 | 1,842 |

A es el motor repartido entre dos Spark y B la réplica en la segunda. Ambas rutas usaron Qwen4 y recibieron los mismos partes en orden alterno. Mediana y p95 se expresan en segundos. El tiempo por acierto divide el tiempo de todas las solicitudes, incluidos fallos, entre el número de aciertos estrictos. Se excluye la espera para reservar el motor y la auditoría posterior de campos. No hubo errores de transporte. La columna «Solo cifra» cuenta coincidencias con el resultado esperado en las que los campos o la medida eran incorrectos. Estas 16 respuestas se cuentan como fallos.

| Al cambiar a posiciones | A mejora | A empeora | B mejora | B empeora |
|---|---:|---:|---:|---:|
| Casos previos | 0 | 37 | 6 | 30 |
| Casos nuevos | 2 | 35 | 2 | 30 |

En los casos nuevos, el control falló una vez por reutilizar una cantidad y otra al elegir la medida en cada motor. Al ocultar los números, 35 fallos correspondieron a la asignación de las cantidades, 29 a la validación de los campos y uno a la decisión. Estos conteos identifican el paso donde se detectó el fallo. Las preguntas conocidas reutilizan más plantillas que las nuevas. Las conclusiones se limitan a estos textos y modelos.

Para recomendar seguir con posiciones se exigían al menos 46/48 aciertos por motor en las preguntas nuevas, igualar o superar al control y evitar coincidencias accidentales y errores de transporte. Queda descartado ese ajuste para inventario. La operación local con orden indicado por la persona sigue disponible.

### Recalcular los resultados sin motor

```bash
python3 -m lab.stock_report
python3 -m lab.stock_report --json
```

Para comprobar otra ejecución completa, guarda la salida de `python3 -m lab.stock_trial` con dos puertos locales y un modelo activo. Pasa el archivo a `python3 -m lab.stock_report archivo.jsonl`. El lector comprueba huella del plan, número y orden de las solicitudes, tipos, tiempos y consistencia de los indicadores. No reconstruye la decisión original del modelo, que queda fuera de este archivo.

En una [segunda comparación con diez series](lecturas.md#resultados-de-v52) hubo 171 aciertos de inventario sobre 180 con Consulta y 76 con Posiciones. También se detectaron 13 coincidencias accidentales en la cifra final con Posiciones. Las series comparten plantillas con estudios anteriores y se presentan por separado.
