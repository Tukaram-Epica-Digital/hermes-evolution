# Localizar un evento por estado y hora

[Inicio](../README.md) · [Código](../lab/chronology.py) · [Pruebas](../tests/test_chronology.py) · [Referencia V27](ensayo-v27.md)

Una exportación puede fallar después de haber terminado correctamente otra. Para recuperar la última exportación válida primero hay que eliminar los fallos y luego comparar las horas. Este lector permite separar ambas decisiones y mantener las filas en el equipo.

## Con el criterio explícito

Desde la raíz del clon ejecuta el ejemplo. Solo requiere Python.

```bash
python3 -m lab.chronology --estado OK --orden ultimo <<'FILAS'
09:10 OK LOTE-2
09:58 ERROR LOTE-3
07:24 OK LOTE-1
FILAS
```

Se espera `LOTE-2` a las 09:10. Con `--estado TODOS` se obtendría `LOTE-3`. Con `--estado OK --orden primero` corresponde `LOTE-1`.

Escribe un evento por línea. Se admiten horas del mismo día y zona en formato de 24 horas, con o sin segundos, seguidas del estado y un código. Todos los registros tienen que usar la misma precisión. Los estados permitidos son `OK`, `ERROR`, `WARN` e `INFO`. El identificador admite letras latinas sin acentos, números, guion y guion bajo, hasta 100 caracteres. El límite es de 1.024 filas y 65.536 caracteres.

No se ignoran entradas mal formadas. Con un formato erróneo, un criterio sin coincidencias o dos eventos distintos empatados en el extremo elegido se interrumpe la consulta con código 2. Repetir exactamente una fila no crea un empate entre eventos distintos. El lector no deduce fechas ni cruces de medianoche a partir de la posición de las líneas.

## Con una pregunta opcional

Con un [modelo local](instalacion.md) ya iniciado puedes pedirle que proponga el estado y el orden. El modelo recibe la pregunta, las instrucciones y el esquema de respuesta. **Las filas de la entrada estándar permanecen fuera de la petición.** No pegues datos privados en el argumento de la pregunta.

```bash
python3 -m lab.chronology --pregunta '¿Cuál es la última exportación válida?' \
  --model evolution-4b --port 18231 <<'FILAS'
09:10 OK LOTE-2
09:58 ERROR LOTE-3
07:24 OK LOTE-1
FILAS
```

Comprueba en la salida `criterio`, `orden` y `propuesto_por_modelo`. Una pregunta ambigua puede recibir una selección equivocada, incluso si es válida según el esquema. Para una decisión importante, usa los criterios explícitos. Este ejemplo se limita a lectura y selección. No autoriza ni ejecuta operaciones.

## Ensayo V29

El [generador](../lab/qualification.py) añade E y F. Hay 800 textos entre las ocho series y diez tareas de cada familia por serie. E y F incluyen los cuatro estados, cambios en el orden de las tablas, reservas repetidas, lecturas con cero pendiente y peticiones sin ventana suficiente. Los saldos de la herramienta son ficticios y coinciden con los de B. El agente no obtiene permisos a partir de los datos.

En el modo `evidence` se envían las filas para que el modelo elija estado y orden como en V27. En `intent` se separan las filas antes de la consulta. La aplicación ya conoce la familia de la tarea. Solo cambian las 80 preguntas de cronología. Los 720 casos restantes por motor se repiten con el mismo método. Las diferencias que aparezcan en ellos ayudan a medir la variación entre peticiones. El ejemplo de selección explícita sin servidor queda fuera del ensayo.

```bash
python3 -m lab.compare --trial v29 --ports 18231 18232
python3 -m lab.compare --trial v29 --events --ports 18231 18232
```

Los planes sin conexión deben anunciar 3.200 y 320 tareas respectivamente, con esta huella de las preguntas y su evaluación.

```text
412638a6697c31b02738a0e6223bf964d74cf1c776e6d5ace5b58c61e875cf11
```

Añade `--run` solo cuando dispongas de motores locales operativos con un mismo alias. Esta tanda de ejemplo envía doce tareas de cronología a un solo motor.

```bash
python3 -m lab.compare --trial v29 --events --banks E F --limit 3 \
  --ports 18231 --model evolution-4b --run
```

Solo un banco completo permite comprobar el objetivo por condición de 94 aciertos de 100, diez lecturas correctas y cero fallos de transporte. La comparación corta muestra la integración. Los tiempos se miden por tarea y se dividen por los aciertos para comparar el coste. El [comparador](comparacion.html) incluye los ensayos ya cerrados.
