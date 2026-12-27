# V27 · ¿Qué datos eligió el modelo?

[Inicio](../README.md) · [Referencia V26](ensayo-v26.md) · [Selección y validación](../lab/evidence.py) · [Bancos C y D](../lab/transfer.py) · [Pruebas](../tests/test_evidence.py) · [Separar las filas de la pregunta en V29](cronologia.md)

En V26, 48 de los 60 fallos del perfil con campos se debieron al inventario o a la cronología de un registro. En V27 el modelo elige entre datos presentes en el texto. La aplicación conoce la operación, comprueba los datos devueltos y produce la respuesta.

| Tarea | Decisión de Qwen | Comprobación local |
|---|---|---|
| Registro | Clase de evento y si interesa el primero o el último | Validar la hora, ordenar y rechazar un empate ambiguo. |
| Inventario | Función de cada movimiento y descuento de reservas | Reconocer un grupo de paquetes y usar una sola vez cada cantidad restante. |
| Referencia JSON con barra | Elegir un documento completo | Conservar la relación entre serie y número del documento. |
| NVMe | Asignar las cifras del texto a sus campos | Conservar las cantidades y sus repeticiones antes de operar. |

Esto cambia 210 de los 600 ejercicios. Los demás usan la misma función que V26. Una selección válida puede seguir siendo incorrecta. La puntuación compara el resultado con una referencia independiente.

## Ejecutar

Comprueba la huella y el número de tareas sin servidor desde la raíz del clon.

```bash
python3 -m lab.compare --ports 18231 18232
```

Se esperan `offline` activo, `planned` igual a 2.400 y la huella siguiente.

```text
4f2ef7b51b69cbcbb8a808f640fc8780fb9ed09e614a7ab45e7a214b24491b4b
```

Tras [arrancar el modelo](instalacion.md), prueba una tanda corta en un solo motor o ejecuta el banco completo en dos motores con el mismo alias. Comprueba antes cada puerto por separado con `python3 evolution.py check --model evolution-4b --ports PUERTO`. La comparación completa tarda según el equipo. El servidor debe aceptar esquemas JSON y llamadas nativas.

```bash
python3 -m lab.compare --run --model evolution-4b --ports 18231 --banks C D --limit 3
python3 -m lab.compare --run --model evolution-4b --ports 18231 18232
```

## Criterio y límites del ensayo

Se alternan los perfiles `contracts` y `evidence` por ejercicio y motor. Solo cuenta el primer intento. El objetivo mínimo por banco y motor son **94 aciertos de 100, diez herramientas correctas y cero fallos de transporte**. Informa también el p95 y el tiempo total dividido por el número de tareas correctas. Un fallo de transporte interrumpe la comparación. El avance sale por la salida de error y los resultados agrupados, en JSON, por la salida estándar.

V4, V25, A y B son regresiones conocidas. C y D incorporan 200 textos con nuevas redacciones y referencias. Sus herramientas de lectura usan los mismos diez saldos ficticios que B. Las seis series proceden de familias de plantillas relacionadas. La aplicación dispone de información previa sobre la tarea y su permiso. El ensayo no mide la capacidad de inferir permisos ni de resolver una conversación abierta. No se transmite ningún historial y las lecturas carecen de efectos.

## Resultado del 26 de diciembre de 2026

**1.179 aciertos de 1.200 con selección** frente a 1.087 con campos. Bajó también el coste por acierto de 0,885 a 0,793 s. Se ejecutaron 2.400 solicitudes, una por tarea y condición, con Qwen4 en dos motores. Las 120 lecturas de cada perfil terminaron correctamente. No hubo errores de transporte. La [tabla por motor](../data/v27.csv) permite revisar cada condición. El [comparador](comparacion.html) funciona sin conexión.

| Banco | Distribuido con campos | Distribuido con selección | Réplica con campos | Réplica con selección |
|---|---:|---:|---:|---:|
| V4 | 100 | 100 | 100 | 100 |
| V25 | 94 | **92** | 93 | **93** |
| A | 88 | 99 | 87 | 99 |
| B | 88 | 100 | 87 | 100 |
| C | 84 | 99 | 84 | 97 |
| D | 91 | 100 | 91 | 100 |

Cada celda representa 100 tareas. **C y D, los dos bancos nuevos, sumaron 396/400** con selección frente a 350/400 con campos. La selección alcanzó la meta en 10 de las 12 combinaciones de banco y motor. Las dos excepciones son de V25. La comparación de campos y selección se hizo dentro de esta ronda. Los resultados de la repetición con campos pueden diferir de los obtenidos en V26.

| Tiempos de las 1.200 tareas de cada perfil | Campos | Selección |
|---|---:|---:|
| Total | 962,231 s | 934,807 s |
| Mediana | 0,737 s | 0,729 s |
| P95 | 1,622 s | 1,506 s |
| Segundos por acierto en C y D | 0,978 | 0,825 |

Se incluyen los intentos fallidos en el coste. Las mediciones por tarea empiezan al ejecutar la consulta una vez disponible el recurso. Los dos motores comparten una de las máquinas. La comparación de tiempos es descriptiva y depende del estado de caché y de la carga del equipo.

### Dónde ganó y dónde perdió

Al [emparejar los resultados](../data/v27-pairs.csv) por ejercicio y motor, se cuentan 1.071 aciertos comunes, **108 ganancias y 16 pérdidas**. Los dos perfiles fallaron en cinco casos. Los 780 ejercicios que conservan el código original se resolvieron en ambos perfiles. En los 420 con cambios hubo 307 aciertos con campos y 399 con selección.

| Casos en que cambió el método | Ambos aciertan | Gana selección | Pierde selección | Fallan ambos |
|---|---:|---:|---:|---:|
| Inventario | 49 | 47 | 0 | 4 |
| Referencia JSON | 90 | 10 | 0 | 0 |
| Registro | 59 | 44 | 16 | 1 |
| NVMe | 93 | 7 | 0 | 0 |

Las 16 pérdidas se concentran en registros. En 17 consultas de esa familia los datos seleccionados dieron una referencia incorrecta, aunque superaron las comprobaciones. En otras cuatro de inventario se rechazaron los campos antes del cálculo. El registro de prueba conserva la etapa del error. Las respuestas originales no se almacenaron.

El [ensayo de inventario](inventario.md) propone asignar la función de cada cantidad por su posición en el parte. Permite calcular las existencias sin enviar las cifras al modelo.

La siguiente comprobación [separa las filas de la pregunta](cronologia.md). Permite medir si la selección temporal mejora cuando Qwen solo tiene que interpretar la pregunta. Para operaciones que ya indican el estado y el orden, la consulta explícita evita esa inferencia. El resultado de V27 por sí solo deja abierta la promoción al servicio habitual.
