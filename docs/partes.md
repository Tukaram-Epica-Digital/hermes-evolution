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

## Comparación con el modelo

El [lector publicado](https://github.com/Tukaram-Epica-Digital/hermes-evolution/tree/f35122e7b0ebb2ef28e0abb6aaac8318882aa905) se fijó antes de redactar las [series K y L](../lab/receipt_cases.py). Su SHA-256 es `705d00769a2d7e65513b9d22b32c47e6c8b1f5ee789e76c1f550f8017ad16b19`. Las dos series aportan 200 textos distintos a los 1.000 anteriores. Las creó el mismo equipo que redactó el lector y están orientadas a los formatos descritos.

K incluye etiquetas breves. L combina frases reconocidas y variantes fuera de la gramática. En cada serie hay diez ejemplos de cada familia. Las tres familias del lector reúnen 60 de los 200 textos. Los otros 140 sirven para comprobar el resto de la ruta, incluidas 20 consultas ficticias de una herramienta de lectura. El integrador ya conoce el tipo de tarea.

- **Consulta** usa el procedimiento de V29 con la auditoría de campos de V52. La serie de saldos ficticios es la misma que en B.
- **Partes** intenta la lectura local para los tres tipos admitidos. Si el lector se abstiene, continúa por Consulta. Cuando hay resultado local se conserva incluso si es erróneo. La operación nunca interpreta una etiqueta de prueba como permiso de ejecución.

La [prueba](../lab/receipt_trial.py) hace una medición independiente de cada ruta por pregunta y motor. La primera posición rota de forma equilibrada. Se permiten prefijos ya procesados. Ambos recorridos miden el tiempo desde la elección de ruta hasta el resultado, antes de auditar los campos. La cola previa al cliente queda fuera. Una cantidad final acertada con valores de entrada incorrectos cuenta como fallo. Una entrega exige una única consulta nativa al registro permitido y la devolución exacta del saldo. Los errores de transporte detienen el ensayo.

```bash
# Verificar las preguntas, las referencias y la huella sin red
python3 -m lab.receipt_trial
# Con dos motores locales de prueba que sirvan el mismo alias
python3 -m lab.receipt_trial --model evolution-4b --ports 18231 18232
```

El protocolo completo suma 800 turnos en dos motores. El número de solicitudes al modelo depende de las lecturas locales. El [plan](plan-maestro.md) exige al menos 94 aciertos por cada 100 preguntas y las diez lecturas correctas en cada combinación de serie y motor. Además se comprobarán los errores de transporte, las pérdidas frente al control y los aciertos obtenidos solo por coincidencia. El ensayo se limita al laboratorio.

Las diez series de V52 contienen preguntas conocidas durante el desarrollo. Sobre ellas se puede consultar qué habría cambiado al sustituir las respuestas admitidas por el lector y conservar todas las demás. Ese cálculo exploratorio reutiliza las respuestas de Consulta y excluye las comparaciones de tiempo.
