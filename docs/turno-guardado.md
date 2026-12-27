# Comprobar un turno guardado en Open WebUI

Si la respuesta se detiene unos segundos, espera a que el mensaje guardado tenga `done: true`. Para saber si pertenece al envío que estás probando, compara el identificador de su mensaje padre. Dos preguntas idénticas en la misma conversación pueden tener respuestas distintas.

El [verificador local](../lab/web_delivery.py) coteja un turno de prueba con un resultado esperado. Puede incluir el texto que se veía en la pantalla y una segunda lectura después de recargar. Trabaja con una copia que tú le proporcionas, sin abrir el navegador, llamar al servidor, ejecutar herramientas ni imprimir los mensajes.

## Ensayo de dos minutos

Desde la raíz del proyecto, ejecuta este ejemplo con Python 3. Usa únicamente campos de prueba. Puedes cambiar el contenido de `screen` o sustituir `true` por `false` en la respuesta para ver cómo cambia el diagnóstico.

```bash
python3 -B -m lab.web_delivery <<'JSON'
{
  "expect": {"parentId":"p1","prompt":"Devuelve el código\nR-17","answer":"R-17"},
  "chat": {
    "history": {
      "currentId":"r1",
      "messages": {
        "p1":{"role":"user","content":"Devuelve el código  \nR-17"},
        "r1":{"role":"assistant","parentId":"p1","content":"R-17","done":true}
      }
    }
  },
  "screen":"R-17",
  "pending":false,
  "busy":false
}
JSON
```

El resultado incluye `ok`, `same_turn`, `markdown_breaks`, `done`, `screen_checked`, `reload_checked` e `issues`. En el ejemplo se acepta el salto de línea de Markdown y queda claro que se comprobó la pantalla y se omitió la recarga.

## Preparar una prueba propia

1. Abre una conversación desechable y elige una respuesta breve, en texto plano y sin efectos externos. Anota el identificador del mensaje enviado. Usa un código de prueba distinto en cada caso.
2. En `expect`, indica ese identificador, la pregunta exacta y la respuesta esperada. Establece el criterio antes de mirar el resultado del modelo.
3. En `chat`, incluye el objeto que contiene `history`. Basta conservar `currentId` y los dos mensajes enlazados en `messages`. La respuesta tiene que ser de `assistant` y su padre de `user`. El orden de las claves se ignora.
4. Si observas la interfaz, añade `busy` y `pending` como booleanos para indicar si seguía generando o solicitaba aprobación. Usa `screen` solo si el texto visible debe coincidir literalmente con la respuesta. El navegador puede presentar el Markdown de otra forma.
5. Tras recargar, vuelve a leer el turno y añade ese segundo objeto en `reload`, con la misma estructura que `chat`. Conserva los dos identificadores. Cambiar de rama, incluso con el mismo texto, se informa por separado.

Admite un objeto JSON UTF-8 de hasta 2 MiB. Conserva los datos fuera del repositorio. Evita exportar el historial completo o incluir credenciales. Para leer un fichero de prueba basta ejecutar `python3 -B -m lab.web_delivery < turno.json`.

## Interpretar los resultados

| Señal | Qué indica |
| --- | --- |
| `other_turn` | El padre o la pregunta no coinciden. En la pregunta se acepta la variante observada en la que se añaden dos espacios antes de cada salto de línea. |
| `pending_approval`, `incomplete` | La interfaz espera aprobación, sigue ocupada o el valor guardado de `done` aún no es el booleano verdadero. |
| `empty`, `error` | La respuesta está vacía o el mensaje contiene un error. |
| `different_answer`, `different_screen` | El texto guardado o visible difiere del previsto. Se conservan los espacios y signos. |
| `other_branch`, `changed_after_reload` | Cambió un identificador o la segunda lectura difiere en el contenido o el estado final. |
| `markup` | Aparece una marca de herramienta, incluso en un ejemplo escapado. Comprueba la actividad y los recibos antes de repetir una acción. |
| `invalid_record` | La entrada excede el límite, tiene claves repetidas, presenta enlaces inválidos o no cumple la estructura. |

El programa termina con código 0 si se cumplen las comprobaciones solicitadas, 1 si encuentra incidencias y 2 si no puede evaluar la entrada. Un resultado correcto solo acredita los campos incluidos. Para investigar el origen de una etiqueta, revisa [cómo llegó la llamada](flujo-chat.md) y el [flujo de fragmentos](llamadas.md#cuando-la-respuesta-llega-por-fragmentos).

## Qué se comprobó en el laboratorio

En una instancia desechable de Open WebUI con Firefox y el Pipe 1.5.0, las 22 respuestas de cinco conversaciones cumplieron sus criterios. El ensayo incluyó cuatro recargas y dos lecturas de archivos de prueba. Se contrastaron los mensajes guardados con los cambios visibles en la página y se verificaron los dos recibos en el agente. El observador no detectó etiquetas de herramienta visibles durante esa ronda.

El ensayo del navegador se ejecutó por separado. Los [casos unitarios del verificador](../tests/test_web_delivery.py) usan datos sintéticos, incluidos turnos incompletos y errores de persistencia. Para evaluar otra instalación hace falta una captura de esa instalación.
