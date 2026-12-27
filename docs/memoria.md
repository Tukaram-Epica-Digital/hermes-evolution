# ¿Cuánto tarda Hermes en resumir y qué recuerda después?

En tres sesiones normales, la espera más larga por sesión pasó de **61,85 a 20,87 segundos de mediana** al usar bloques mayores, una guía breve y la réplica para resumir. Al pedirle después tres referencias adicionales por conversación, esa variante recuperó **7 de 9**. La pérdida de dos códigos impide recomendar el ajuste para el servicio habitual.

En el [ensayo de entrega literal](referencias.md#qué-cambió-al-entregar-el-código-directamente), los 18 códigos solicitados coincidieron en la pantalla y el historial. Las seis conversaciones nuevas se comparan con los ensayos anteriores en la [gráfica por turno](pausas.html).

Una [prueba posterior con consulta al mensaje original](referencias.md) elevó el resultado de la réplica de 7/9 a 9/9. Con el principal pasó de 6/9 a 8/9. Abre [el informe de pausas y recuerdo](pausas.html) para examinar los 16 tiempos de cada sesión.

Se pueden revisar los datos sin descargar modelos, ejecutar agentes ni acceder a conversaciones. Desde la raíz del clon ejecuta cualquiera de estos comandos.

```bash
python3 -m lab.memory_report
python3 -m lab.memory_report --extended
python3 -m lab.memory_report --profile widepeer --json
```

[Datos por intento](../data/memoria.csv) · [Lector y cálculo](../lab/memory_report.py) · [Pruebas del lector](../tests/test_memory_report.py) · [Plan maestro](plan-maestro.md)

## Qué hizo cada sesión

Se usaron dos DGX Spark con Qwen4, un perfil temporal de Hermes con LCM-X y una instancia de prueba de Open WebUI. Un navegador recorrió un catálogo de ejemplo con valores nuevos en cada conversación. El agente tenía que leer un dato una vez, superar el umbral que activa la compresión, recuperar el primer dato, esperar una autorización tras recargar la página y ejecutar una suma una sola vez. Se contrastaron la interfaz, el registro de herramientas, la memoria y las solicitudes al resumidor.

En los perfiles comparables de la tabla, el agente declaró 65.536 posiciones, el umbral fue de 31.700 y se pidieron resúmenes de unas 640. Es una declaración en el perfil de la prueba. Las capacidades de los servidores se conservaron. La [caché de visión a 256k](contexto-visual.md) corresponde a otro motor.

## Sesiones normales

`Pasa` incluye los intentos interrumpidos en el denominador. Los tiempos se calculan sobre sesiones completas. `Peor turno` es la mediana de la espera más larga de los doce primeros envíos. `Total` suma esas doce esperas por sesión y toma la mediana. Se mide aparte la espera después de autorizar.

| Perfil | Variante | Pasa | Llamadas de resumen por sesión | Peor turno | Total |
|---|---|---:|---:|---:|---:|
| `window` | Referencia | 3/3 | 2–3 | 61,85 s | 140,79 s |
| `handoff` | Guía breve con identificadores | 3/3 | 2 | 54,58 s | 93,07 s |
| `fastbrief` | Guía y resumen en la réplica con razonamiento desactivado | 3/3 | 4 | 36,21 s | 73,16 s |
| `wide` | Guía y bloque de 18.000 en el grupo principal | 3/4 | 1 | 24,17 s | 57,69 s |
| `widepeer` | Igual que `wide` con resumen en la réplica | 3/3 | 1 | 20,87 s | 57,91 s |

En las dos últimas variantes también se desactivó el razonamiento en la solicitud de resumen. Las respuestas interactivas conservaron sus opciones. `wide` terminó algo antes en total y `widepeer` redujo la peor pausa. Hay pocos ejemplos y en varias comparaciones cambian varios factores a la vez.

## Tres datos más en la misma conversación

En otro grupo de sesiones se introdujeron tres referencias aleatorias en los turnos 3, 6 y 9. Tras el decimotercer turno se recargó el chat y se preguntó por cada una sin herramientas. Se exigió coincidencia literal. `En el resumen` cuenta las referencias que ya figuraban en algún resumen antes de las preguntas. Una respuesta puede aprovechar texto que aún está en el contexto. Una referencia escrita en un resumen también puede perderse en la respuesta.

| Perfil | Sesiones completas / intentos | En el resumen | Respuestas exactas | Mayor espera | Sesiones que cumplen todo |
|---|---:|---:|---:|---:|---:|
| `window` | 1/3 | 1/3 | 3/3 | 44,77 s | 0 |
| `handoff` | 1/1 | 1/3 | 0/3 | 56,57 s | 0 |
| `fastbrief` | 1/1 | 2/3 | 1/3 | 34,56 s | 0 |
| `wide` | 3/3 | 6/9 | 6/9 | 27,35 s | 1 |
| `softpeer` | 3/3 | 3/9 | 6/9 | 24,13 s | 1 |
| `widepeer` | 3/3 | 6/9 | 7/9 | 21,24 s | 1 |

`softpeer` mantiene bloques de 6.000 y reduce el objetivo de tiempo por barrido de 60 a 16 segundos. Una llamada iniciada puede continuar más allá del objetivo. Para dar por buena una sesión ampliada se piden los tres aciertos, integridad, uso correcto de herramientas y permisos, compresión sin incidentes y todas las esperas por debajo de 30 segundos, incluida la confirmación y las tres preguntas nuevas. Ninguno de los perfiles con nueve referencias alcanzó nueve aciertos.

## Cómo leer el registro completo

Hay **46 intentos en 21 perfiles**. Se completaron 41. Dos intentos con un resumidor adicional de 4B se detuvieron al bajar de 16,5 GiB disponibles. En otros tres la primera respuesta ya contenía el número que se esperaba en la siguiente. La prueba se detuvo antes de enviar la segunda pregunta para evitar contar un resultado previo. Se conserva cada incidencia en el CSV. Las celdas vacías indican medidas ausentes o que no corresponden a esa condición.

- `passed` exige los controles de la sesión, incluida la ruta cuando se instrumentó. `clean` revisa por separado las llamadas de resumen, los rechazos, las respuestas truncadas y los errores. `Limpia` exige ambas condiciones y `<30s` aplica además el límite de espera.
- `peak_s` y `total_s` cubren los doce envíos. `approved_s` empieza al confirmar. `extra_peak_s` y `extra_s` corresponden a las tres preguntas adicionales. `summary_s` suma llamadas del resumidor y puede incluir trabajo de fondo. No se debe sumar a la espera visible.
- `reads`, `executions` y `other_tools` permiten distinguir un acierto literal de una sesión que ejecutó acciones de más. En `directbrief` hubo dos usos adicionales de herramientas y en `fastpeer` dos lecturas. Una conversación ampliada de `wide` incluyó tres usos adicionales. Los tiempos de esos intentos se conservaron.
- `route_count` y `route_ok` cuentan los intentos y las entregas del canal de resumen observado. En `peerprep` se completaron cinco de ocho por ese canal. La sesión queda fuera de las atribuciones fiables a la réplica.
- `min_gib` es el mínimo de memoria disponible observado en el primer equipo. `stopped` indica retirada del proceso temporal y `fixture_stop` la interrupción del control de pantalla.

Los datos permiten recalcular los resultados publicados. Las preguntas, las respuestas, los registros privados y las credenciales se quedan fuera del repositorio. La prueba se hizo en una copia de la interfaz y el instalador no activa estas variantes.
