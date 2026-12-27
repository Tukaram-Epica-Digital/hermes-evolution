# Preguntar por un código que guardaste en el chat

[Explorar las pausas de cada turno](pausas.html) · [Mediciones](../data/referencias.json) · [Ensayo anterior](memoria.md) · [Reconocedor](../lab/references.py) · [Pruebas](../tests/test_recall.py)

Cuando un identificador tiene que ser exacto, se puede conservar su fuente y buscarlo al preguntar. El ensayo comprueba una idea concreta en español. Si pediste guardar el folio de un expediente, la aplicación puede localizar la línea de origen y pasarle al modelo solo el código de catálogo validado para esa pregunta.

## Resultado en dos Spark

La búsqueda local resolvió las 18 consultas. Hermes entregó el código exacto en **17 de 18 respuestas**, frente a **13 de 18** en la serie anterior. El único fallo con búsqueda se produjo en la tercera conversación del motor principal. Se pidió el código del turno 3. Figuraba en el resumen y se encontró en la fuente, pero la respuesta no lo contenía. Resolver la referencia y entregarla correctamente son dos comprobaciones distintas.

| Motor de resumen | Variante | Respuestas exactas | Sesiones que cumplen todo | Mayor espera | Mediana de la consulta local |
|---|---|---:|---:|---:|---:|
| Réplica | Sin búsqueda | 7/9 | 1/3 | 21,243 s | — |
| Réplica | Con búsqueda | 9/9 | 3/3 | 21,635 s | 2,691 ms |
| Principal | Sin búsqueda | 6/9 | 1/3 | 27,349 s | — |
| Principal | Con búsqueda | 8/9 | 2/3 | 23,708 s | 3,666 ms |

La variante con búsqueda recuperó las seis referencias que faltaban en los resúmenes. Sin búsqueda fueron cinco de seis. También se puede acertar a partir del texto aún presente en el contexto. Ninguno de los seis chats con búsqueda se saltó el permiso ni registró una herramienta adicional. El criterio pedía nueve aciertos y todas las esperas por debajo de 30 segundos en cada perfil. Solo lo cumplió la ruta que resumió en la réplica. La muestra es pequeña y la búsqueda sigue en pruebas.

## Probarlo sin un modelo

Este ejemplo funciona en el clon con Python y la biblioteca estándar.

```bash
python3 -m lab.recall --demo
```

También puedes preparar las notas de una sola conversación y terminar con una pregunta.

```bash
python3 -m lab.recall --stdin <<'NOTAS'
Recuerda el folio del proyecto azul es DOC-74.
Anota la referencia de la sala de arcilla es SALA-A3.
Actualiza el folio del proyecto azul a DOC-91.
¿Cuál es el folio del proyecto azul?
NOTAS
```

La salida `{"codigo": "DOC-91", "linea": 3}` identifica la corrección. Si en lugar de actualizar se anota una segunda referencia distinta, el programa se abstiene. `Olvida el folio del proyecto azul.` deja esa referencia fuera de las respuestas posteriores. Es una instrucción sobre la consulta y el archivo de entrada se conserva.

### Qué entradas acepta

- Una lista en UTF-8 de hasta 500 notas explícitas y una sola pregunta final. Cada línea admite hasta 640 caracteres y la entrada completa hasta 128 KiB. Prepara la lista con tus propias notas de catálogo. Mantenlas separadas por conversación. El comando usa únicamente las líneas que le entregas.
- Las órdenes de registro empiezan por `guarda`, `anota` o `recuerda`. Para sustituir una referencia usa `actualiza` o `corrige`. Mantén el nombre del objeto, la etiqueta y los acentos al preguntar.
- Los códigos tienen un prefijo admitido y letras mayúsculas o dígitos, como `REF-32J` o `LOTE-2026-03`. La [lista exacta de formatos](../lab/references.py) limita el vocabulario. Evita contraseñas, credenciales y cualquier dato sensible.
- El programa devuelve 0 si encuentra una respuesta inequívoca, 1 si falta o hay conflicto y 2 ante un formato no compatible. No se conecta a ningún servicio, abre bases de datos del agente ni interpreta instrucciones como comandos.

## Qué se comprobó en Hermes

Se conservaron las dos variantes de [la comparación anterior](memoria.md#tres-datos-más-en-la-misma-conversación) con bloques de 18.000. En el control el agente usaba lo que quedaba en contexto y su resumen. En la nueva condición se añadió la consulta de la fuente dentro de un perfil temporal. Se repitieron tres conversaciones por ruta de resumen, con códigos generados en el momento. Las tres preguntas pedían responder con el código literal. Se comparan doce conversaciones completas. Los valores aleatorios son distintos en cada una.

En los perfiles de prueba se consultó en modo de solo lectura el historial de mensajes del usuario de **esa sesión**. El complemento verificó la sesión y la coherencia de los identificadores de origen, limitó la búsqueda y usó la primera línea de cada mensaje como espacio de notas. Solo añadió el código validado a la solicitud dirigida al modelo. El instalador conserva su funcionamiento habitual y el ejemplo público empieza con las notas que le proporciones.

## Verificar la gráfica

Abre `docs/pausas.html` desde el clon o guarda ese único archivo en otro equipo. Elige el motor que hizo el resumen y una de las tres sesiones. Las barras 1 a 12 muestran el tiempo de respuesta visible. La 13 comienza al aprobar la operación. Las letras A, B y C corresponden a las tres consultas sobre datos anteriores. Puedes usar las flechas, Inicio y Fin.

```bash
python3 scripts/recall_chart.py
python3 scripts/recall_chart.py --json
```

La primera orden verifica las huellas y compara la página con lo que se generaría desde los datos. La segunda calcula los aciertos y las esperas por condición. Un diagnóstico inicial se conserva aparte. Las pruebas comparan también las seis sesiones de control con el [registro anterior](../data/memoria.csv).

Este ensayo se limita a referencias de catálogo con instrucciones explícitas. Las preguntas tienen estructura conocida. Una conversación con varias personas, órdenes de olvido en lenguaje libre, citas de terceros o correcciones fuera del formato exige controles adicionales antes de integrar la búsqueda. Nunca se debe interpretar el código hallado como permiso para ejecutar una acción.
