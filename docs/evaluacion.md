# Evaluación, entrenamiento y resultados

[Inicio](../README.md) · [Hardware e instalación](instalacion.md) · [Catálogo](modelos.md) · [Historia](fases.md)

Para comparar el banco conocido con preguntas nuevas de V25, consulta el [plan maestro](plan-maestro.md#qué-cambió-al-variar-las-preguntas) y los [agregados](../data/v25.csv). El comando `python3 scripts/results.py` imprime la referencia de velocidad de V22 y las tablas de calidad.

## Comparar los ensayos desde el clon

Abre [comparacion.html](comparacion.html) desde la carpeta `docs` de la copia local. Selecciona la revisión y después la medida que quieras ver. Cada tarjeta permite desplegar las cifras del banco y el motor. Los controles funcionan también sin red o sin JavaScript. Los datos se leen de las tablas públicas cuando se genera el archivo.

```bash
python3 scripts/results.py
python3 scripts/comparison.py --check
```

La primera orden valida las tablas y calcula el coste por acierto. La segunda comprueba que la página reproduce exactamente los datos comprometidos en el repositorio. Para generarla tras actualizar las tablas, usa `python3 scripts/comparison.py`.

## Qué aciertos se ganan y cuáles se pierden

```bash
python3 scripts/comparison.py --pairs v26
python3 scripts/comparison.py --pairs v27
python3 scripts/comparison.py --pairs v29
python3 scripts/comparison.py --pairs v52
python3 scripts/comparison.py --pairs v64
```

Para cada pareja se cruza el mismo ejercicio en el mismo banco y motor. **Ambos** suma los aciertos comunes, **Gana** cuenta los casos que resuelve solo el segundo perfil, **Pierde** cuenta los que resuelve solo el primero y **Fallan** recoge los que ninguno resuelve. Cada ejercicio ocupa una sola columna. La diferencia de aciertos equivale a ganancias menos pérdidas.

En V26, al pasar de control a campos, 595 respuestas ya eran correctas, 145 se corrigieron, 5 empeoraron y 55 fallaron en los dos perfiles. Al comparar precisión con campos hubo 68 ganancias y 18 pérdidas. La misma mejora neta puede ocultar efectos muy diferentes. En el comparador se muestra el primer perfil frente al último. La salida de consola incluye todas las parejas. El formato por familia permite reproducir las sumas sin publicar los mensajes.

En [V29](cronologia.md#resultados-de-v29), la pregunta se procesó por separado en 160 casos de cronología. Hubo 143 aciertos compartidos, 17 ganancias y ninguna pérdida en ese grupo. Los otros 1.440 casos dieron el mismo resultado individual en ambos perfiles, incluidos 37 errores.

Los CSV de [V25](../data/v25-pairs.csv), [V26](../data/v26-pairs.csv), [V27](../data/v27-pairs.csv), [V29](../data/v29-pairs.csv), [V52](../data/v52-pairs.csv) y [V64](../data/v64-pairs.csv) contienen diez casos por combinación de banco, motor, pareja de perfiles y familia. Al construir el informe [se comprueban](../scripts/pairs.py) la cobertura, las sumas de los cuatro resultados y la coincidencia de los aciertos y las herramientas con las tablas de cada perfil.

En [V52](lecturas.md#resultados-de-v52) también se puede reconstruir el resultado por turno y comprobar las coincidencias accidentales con `python3 -m lab.field_report`. Los criterios para las cifras se endurecieron en los dos perfiles. Las tablas de las versiones anteriores conservan sus propios criterios.

En [V64](partes.md#resultados-de-v64), `python3 -m lab.receipt_report` separa los cambios debidos a las lecturas locales de las variaciones en las consultas al modelo. El mismo informe permite comprobar qué habría cambiado al aplicar el lector sobre V52. Solo las series K y L tienen mediciones de tiempo de las dos vías.

## Qué aprendió el sistema

No hay evidencia de un entrenamiento de pesos propio, una ejecución SFT ni un adaptador LoRA entrenado por este proyecto. Se probaron pesos publicados por terceros. La mejora observada procede de decisiones de inferencia, uso de herramientas, selección de contexto, recuperación de memoria y validación de salidas. Ni una cuantización ni un resumen de memoria equivalen a entrenar el modelo.

Un ejemplo concreto es la factura FE-20. Una respuesta anterior devolvía la referencia completa como serie y erraba el número. El perfil de precisión añadió instrucciones de extracción que separan serie y número, respetó los tipos del esquema y reservó razonamiento para consultas numéricas. La comparación siguió siendo estricta. Reutilizar casos al corregir un fallo permite detectar regresiones, pero introduce riesgo de ajustar el perfil al examen.

Para un futuro entrenamiento, separar por familia y procedencia las muestras de desarrollo y evaluación antes de optimizar. Registrar licencia, consentimiento, transformaciones, revisión base, adaptador, datos sintéticos, hiperparámetros, semilla y coste. Mantener el conjunto final apartado y publicar también las regresiones. No convertir conversaciones privadas en un corpus de forma automática.

## Experimento público

Arranca el motor con la [guía](instalacion.md) y ejecuta en otra terminal desde la raíz.

```bash
python3 evolution.py eval
python3 benchmark.py > .runtime/public-run.jsonl
tail -n 1 .runtime/public-run.jsonl
python3 scripts/results.py
```

El primer comando compara cuatro respuestas literales con salida máxima de 96 tokens. El segundo genera 100 preguntas nuevas y deterministas en cinco familias, 20 por familia. Compara el texto después de recortar espacios exteriores. Los ejemplos de código se resuelven por aritmética en el evaluador. Nunca se ejecuta la salida del modelo. El archivo guarda identificadores, tiempos, aciertos y un resumen. Si el motor trunca o interrumpe una respuesta, no hay resumen válido. El último comando recalcula las cifras V22 a partir de [27 tandas agregadas](../data/v22.csv), sin usar GPU.

| Prueba pública en GB10 | Resultado observado |
|---|---|
| Qwen3.5 4B Q4_K_M en CPU y en CUDA | 4/4 en cada ruta, respuesta 52 al consultar a Hermes |
| Qwen4 35B AD-Q4_K_M en una Spark CUDA, 65.536 tokens | 1/4 en la prueba de texto libre con el arranque manual. Se verificaron los dos fragmentos y la carga. No se recomienda como sustitución automática |
| 2B Q4_K_M en CPU con límite de 5 GiB y cuota de dos CPU | 2/4 y respuesta 52 del agente. Se mantiene la advertencia |
| 4B en CUDA, banco público de 100 | 48/100, mediana 0,106 s y p95 0,976 s. Referencias 20, series 19, totales 9, orden 0 y código 0 |
| Cambio de destino | Un puerto sin servidor llevó a Hermes a elegir la réplica de la segunda Spark por SSH. Respondió 52 |

El 4B superó la prueba básica y falló en dos familias completas de la prueba amplia. El banco público usa otras preguntas, un modelo pequeño y respuesta libre. No atribuirle el resultado del perfil de precisión. Para comparar cambios, repetir cada ejecución con el mismo modelo, contexto, concurrencia, versión, plantilla y orden. Registrar también la primera ejecución en frío. El p95 del banco usa el elemento 95 de los 100 tiempos ordenados.

## Calidad del perfil experimental en el laboratorio

| Serie histórica | Casos correctos | Herramientas sintéticas | p95 |
|---|---:|---:|---:|
| V19 automática | 92/100 | 10/10 | 1,261 s |
| V20 razonamiento repetido | 99/100 | 10/10 | 1,516 s |
| V21 extracción | 100/100 | 10/10 | 1,565 s |
| V21 repetición | 100/100 | 10/10 | 1,564 s |
| V21 vía HTTP | 100/100 | 10/10 | 1,576 s |

El banco histórico tenía diez familias de diez casos de recuerdo, JSON, Python, facturas, registros, orden, español, estado, prioridad y herramientas. Los diez de herramientas están incluidos en el centenar. Las tres ejecuciones V21 comparten casos. Se acertaron 30/30 variantes sintéticas adicionales de tres familias. Aumentó el p95. El perfil siguió siendo opcional.

## Velocidad y concurrencia

Qwen4 con Infernix en una Spark, 32.768 tokens de contexto máximo y capacidad KV de 131.072. En cada combinación se ejecutaron tres tandas con 1, 4 y 8 clientes, 117 respuestas totales. Un cliente usa una entrada corta. Con más clientes se alternan cuatro tareas. Cada tasa es la suma de tokens generados dividida entre los segundos de pared de la tanda, incluyendo la espera. La tabla muestra medianas de tres tasas. No se puntuó el contenido de estas respuestas.

| Secuencias del motor | Tokens de borrador MTP | 1 cliente | 4 clientes | 8 clientes |
|---:|---:|---:|---:|---:|
| 1 | 2 | 95,73 | 101,39 | 100,73 |
| 4 | 2 | 95,42 | 187,66 | 192,89 |
| 4 | 4 | 68,92 | 186,30 | 193,19 |

Con cuatro clientes y borrador de dos tokens, admitir cuatro secuencias aumentó el rendimiento agregado un 85,1 %. El primer token mediano bajó de 3,08 a 0,90 s. No demuestra 100 tok/s sostenidos por conversación. Se conservó la configuración habitual.

DeepSeek distribuido dio 20,13 tok/s en código para Base y 21,36 para Uncensored en V18. Una sola salida de 128 tokens por variante no permite declarar un ganador. En V22 se comprobaron cuatro selecciones y respuestas de dos perfiles. Una repetición necesitó 91,97 s para la primera carga y 76,80 s para cambiar de modelo. Las dos consultas en caliente duraron menos de medio segundo. La restauración automática pasó después de corregir el orden de liberación de recursos.

## Continuidad, memoria y fallos

- **Contexto**. Se procesaron 1.000.519 tokens con recuperación de tres claves, lectura, reanudación y autorización. Es una conversación controlada.
- **Concurrencia**. En cinco tandas de 25, 50 y 100 clientes, 875 respuestas incluyeron la referencia y 857 coincidieron exactamente. Una referencia acompañada de texto adicional incumple el contrato literal.
- **Memoria**. LCM-X redujo 5.054 tokens a 1.708. Otro proceso recuperó 35 mensajes, dos resúmenes y los seis datos. Una sesión de control permaneció aislada.
- **Cola**. Los 54 pasos se procesaron. Se conservaron seis incumplimientos de calidad y carga dinámica. Terminar la cola no equivale a superar todos sus umbrales.
- **Carga mixta**. En cinco minutos, 490/544 respuestas exactas y 136/136 decodificaciones. Al exigir expresamente el importe sin unidades se obtuvieron 564/564 y 141/141 en otra ventana. Cambió el enunciado. Se decodificaron muestras previas, sin generar vídeo en cada vuelta.
- **Recuperación**. Tras interrumpir un trabajador en B se completó el paso dependiente en A sin modificar el archivo confirmado. En V22 se arrancó dos veces un modelo 4B con el enrutador desde una copia local. Una copia en el mismo disco no cubre pérdida física del almacenamiento ni reinstalación desde cero de los dos nodos.

## Cuándo promover un cambio

Conservar la ruta estable si la nueva configuración reduce capacidad necesaria, pierde casos antes correctos, mezcla sesiones, repite efectos o no recupera servicios. Comparar por identificador, no solo por total. Informar tiempo total dividido por aciertos, errores de transporte, primer token, p95, memoria máxima y velocidad por cliente y agregada. Si no hay aciertos, el tiempo por acierto queda sin definir.

## Opciones adicionales

Consulta [servicios y cálculo asistido](servicios.md) para instalar el motor y la API con systemd de usuario, verificar el reinicio y comparar el 4B con y sin cálculo. Usa el modo gestionado solo si se desea persistencia. Conserva los resultados de ambos modos por separado.
