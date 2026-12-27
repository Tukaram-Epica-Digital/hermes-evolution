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
