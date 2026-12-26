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
