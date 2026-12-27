# Leer un parte con etiquetas explícitas

[Inicio](../README.md) · [Código](../lab/receipts.py) · [Pruebas](../tests/test_receipts.py) · [Grabación de la carga](panel.md#ver-el-cambio-real-de-4b-a-35b)

Puedes comprobar una lectura del panel con el tamaño del archivo, la lectura de la muestra y el contador al terminar. Escribe una frase por campo y al final indica qué quieres calcular. El [lector](../lab/receipts.py) reconoce expresiones concretas en español y devuelve los campos que ha usado. Funciona sin modelos, credenciales ni red.

```bash
python3 -m lab.receipts --demo
parte="Archivo: 33,75 GiB. Muestra: 10,40 GiB. Lectura final: 33,20 GiB. Calcula la lectura pendiente."
printf '%s\n' "$parte" | python3 -m lab.receipts --stdin nvme
```

En ese ejemplo quedaban **22,80 GiB** por leer. La operación es 33,20 − 10,40. El tamaño lógico se conserva para comparar. El archivo sigue en el NVMe. La caché del sistema o la lectura de otros archivos pueden hacer que el contador del proceso termine por debajo o por encima del tamaño anunciado.

El cálculo usa enteros escalados y conserva hasta tres decimales con coma. Las cifras de un panel redondeado pueden diferir de la [cuenta con los bytes originales](lecturas.md). Comprueba que las dos muestras miden el mismo proceso y el mismo contador sin reinicios entre ellas. El lector solo puede detectar una disminución aparente. Para usarlo hace falta conocer la lectura final. No predice el futuro de una carga en curso.

## Otros partes compatibles

```bash
stock="Salidas: 1 pieza. Reservas: 2 piezas. Inicial: 5 piezas. Entrada: 3 cajas de 4 piezas por caja. Indica el total disponible."
printf '%s\n' "$stock" | python3 -m lab.receipts --stdin inventario

tabla="916 aprobado / 322 pendiente / 780 rechazado. Indica el ID pendiente."
printf '%s\n' "$tabla" | python3 -m lab.receipts --stdin prioridad
```

| Tipo | Qué se necesita | Qué devuelve el ejemplo |
|---|---|---|
| `nvme` | Tres cantidades en GiB. Se admiten enteros de hasta nueve cifras y coma decimal opcional. | Los tres campos, su orden y la diferencia de lectura. |
| `inventario` | Una entrada de lotes iguales, inventario inicial, salidas y reservas. Todas las cantidades en la misma unidad. | 16 piezas físicas y 14 disponibles. El resultado depende de la medida solicitada. |
| `prioridad` | Entre dos y doce filas ficticias con identificadores distintos. El estado solicitado debe aparecer en una sola fila. | Identificador 322. Leer una etiqueta no da permisos ni inicia tareas. |

## Cuando el lector se abstiene

- Usa un solo texto UTF-8 de hasta 2.048 caracteres. La tabla admite hasta 1.024 caracteres normalizados. Separa las frases con punto y espacio. Mantén juntos los dos datos de la entrega.
- Puedes cambiar el orden de los campos. El lector exige un único papel para cada cantidad. Una cifra repetida puede ser válida si se conoce el significado de ambas apariciones.
- Los números con signos o separadores de miles, las unidades mezcladas, las cantidades imposibles y las frases fuera de la gramática pueden dar lugar a un rechazo. La coma se interpreta exclusivamente como separador decimal en `nvme`.
- La salida correcta es un objeto JSON en una línea. Si el lector devuelve el código 2, revisa el parte. También puedes indicar las posiciones de forma manual en las calculadoras de [lecturas](lecturas.md) e [inventario](inventario.md).

La herramienta trabaja bajo petición desde la terminal. No se conecta a tus conversaciones ni modifica la configuración de Hermes. Sus reglas se prepararon con ejemplos conocidos. Para evaluar el acierto hay que distinguir esos ejemplos de los redactados una vez fijado el lector.
