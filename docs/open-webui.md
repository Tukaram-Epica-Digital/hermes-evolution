# Conectar Open WebUI con Hermes Agent

[Inicio](../README.md) · [Función 1.5.0](../integrations/openwebui_pipe.py) · [Pruebas del flujo](../integrations/test_stream.py) · [Pruebas de permisos](../integrations/test_pipe.py)

Esta función **Pipe** se instala de forma opcional en una instancia de pruebas de Open WebUI. Mantiene una sesión del agente por usuario y conversación. Si un modelo devuelve una llamada como texto, avisa para que se compruebe el estado de la tarea. Nunca interpreta ni ejecuta ese texto.

Si aparecen etiquetas de herramienta, una respuesta vacía o dos chats que parecen compartir el saludo, sigue el [diagnóstico de la ruta del mensaje](flujo-chat.md). Permite distinguir una llamada escrita de una operación registrada y comprobar cómo se inició la sesión sin publicar los mensajes.

## ¿Está instalada la función que probaste?

### En el navegador y sin conexión

Guarda [comprobar-pipe.html](comprobar-pipe.html) y abre el archivo descargado desde el navegador. Si has clonado el repositorio, abre directamente `docs/comprobar-pipe.html`. La selección de archivos se habilita en una pestaña local `file:` con JavaScript y Web Crypto. No necesita instalar Hermes ni levantar un servidor.

1. Elige la copia Python de la función o su exportación JSON. Para una lista con varias funciones, escribe antes el identificador de una sola. El límite es de 2 MiB en UTF-8. Conserva los archivos privados en el equipo de origen.
2. Lee el resultado. Una coincidencia exacta reconoce el Pipe 1.5.0 o una de las dos copias de laboratorio anteriores, 1.4.0 y 1.4.1. Si solo cambian la marca UTF-8 o los finales de línea, se indica por separado. Una copia distinta requiere revisión. El comprobador lee la huella de todo el código sin importarlo.
3. Revisa el estado de la copia. Si el JSON incluye `is_active`, la página indica si figuraba activa al exportarla. El Python por sí mismo no contiene el estado. Comprueba por separado la selección del chat y el destino del Gateway.

La página se probó en Chromium con la red desactivada. Reconoció las tres copias, rechazó claves JSON repetidas, tamaños excesivos y selecciones ambiguas. Para cotejar la página con sus [fuentes](../scripts/pipe_card.py) usa `python3 -B scripts/pipe_card.py`. El botón **Limpiar** retira el resultado y el identificador de la página.

### En la terminal

La comprobación de terminal solo acepta como exacta la 1.5.0 publicada. Conserva una exportación autorizada en un directorio privado **fuera del clon**. Desde la raíz del proyecto compara el archivo local con la huella de esta revisión. La [comprobación](../scripts/check_pipe.py) usa la biblioteca estándar de Python, lee los datos como bytes y termina sin importar la función ni consultar el servidor.

```bash
python3 -IB scripts/check_pipe.py integrations/openwebui_pipe.py
python3 -IB scripts/check_pipe.py /ruta/privada/funcion.py
python3 -IB scripts/check_pipe.py /ruta/privada/funciones.json --id evolution --require-active
```

El primer comando comprueba el código del clon. Para un objeto JSON se lee el código de `content`. Si el archivo contiene una lista, indica el identificador real de una sola función. Con `-` se acepta el contenido por entrada estándar. Requiere UTF-8 y un máximo de 2 MiB. No se admiten enlaces simbólicos en el archivo final. No publiques exportaciones ni ajustes de la instancia.

| Código de salida | Lectura |
|---|---|
| 0 | Coincidencia exacta. `verified_version` indica la versión comprobada. |
| 1 | `format` indica una diferencia de marca inicial UTF-8 o saltos CRLF. `different` indica otra diferencia. Conserva la copia original para revisarla. |
| 2 | Selección ambigua, formato incompatible o archivo ilegible. |
| 3 | Coincidencia exacta y `--require-active` sin un `is_active` booleano verdadero. |

`active` refleja el indicador del objeto. Un archivo Python no contiene ese estado y devuelve `null`. La comparación solo acredita el código exportado. La selección de la función en el chat, el alias de modelo, la conexión al Gateway y el diálogo de permisos requieren verificación en el destino.

En una instancia efímera se cotejó el objeto obtenido de Open WebUI y una lista con ese mismo objeto. Ambos coincidieron. Se detectó una modificación en memoria. Tras desactivar y volver a activar la función en ese entorno, la comprobación estricta devolvió 3 y luego 0. En ningún paso se envió un mensaje al modelo.

## Antes de conectar

Hace falta un **Gateway de Hermes Agent** que admita mensajes en `/v1/chat/completions`, sesiones, claves de idempotencia, eventos `approval.request`, consulta de `/v1/runs/{id}` y decisiones en `/v1/runs/{id}/approval`. El pequeño `gateway.py` incluido en la raíz es un ejercicio de persistencia y carece de esas rutas de aprobación. La instalación rápida no instala Open WebUI ni el Gateway completo.

1. Revisa el archivo de la función. En el entorno de Python que ya contiene `httpx` y `pydantic` puedes ejecutar las pruebas que figuran al final. No necesitan un motor.
2. En la administración del entorno de prueba, crea una función Pipe a partir de `integrations/openwebui_pipe.py`. Restringe su disponibilidad al usuario que realiza la prueba.
3. En las opciones privadas configura `BASE_URL` hasta `/v1`, `API_KEY` con el secreto de ese Gateway y `MODEL` con el alias admitido por tu instalación. La URL predeterminada es `http://127.0.0.1:18642/v1` y el alias inicial es `hermes-auto`. En un contenedor, el bucle local corresponde al contenedor. Fuera del bucle local la función exige HTTPS. Conserva el Gateway en la red privada.
4. Si el entorno ya monta un secreto en `/run/secrets/hermes_lab_gateway`, la función solo lo lee para la URL predeterminada cuando el campo de clave está vacío. Deja los secretos fuera del código, las conversaciones y los registros.
5. Escoge la función en un chat nuevo. Verifica una pregunta sencilla, una segunda sobre un dato del primer turno y una lectura de un archivo temporal autorizado. Comprueba los eventos del agente y vuelve a cargar la conversación. Usa otro chat para probar que el dato queda aislado.

## Mensajes, herramientas y confirmaciones

La interfaz entrega identificadores de usuario, conversación y mensaje. La función deriva de ellos la sesión y la clave de idempotencia. Envía al agente el último mensaje del usuario. Acepta tras él ciertos intercambios automáticos completos de Open WebUI y excluye sus argumentos y resultados del mensaje. El Gateway conserva el historial.

Cuando aparece una aprobación, la función consulta el estado de la ejecución y comprueba el identificador de la solicitud. Para aceptar hace falta que el diálogo devuelva el booleano verdadero en 120 segundos. Antes de autorizar una sola vez se vuelve a contrastar la generación de la ejecución. Las demás respuestas, errores del diálogo y caducidades solicitan la denegación. Se comprueba también la respuesta del Gateway. Si la comunicación se corta, revisa el estado antes de reintentar.

El proceso mantiene hasta 64 entradas durante cinco minutos. Admite repetir respuestas de hasta 65.536 caracteres y rechaza el uso simultáneo del mismo identificador. Esta memoria es local al proceso. Para varias réplicas o tras un reinicio, la protección depende del Gateway. Una confirmación en la interfaz por sí sola no prueba que la operación terminara.

**Si ves un aviso de llamada sin confirmar**, contrasta la actividad de la sesión y la existencia del resultado. Un fragmento XML mostrado en un chat antiguo no prueba que haya ocurrido la acción. No pegues el fragmento en una terminal. El filtro trata las marcas de control conocidas y deja pasar ejemplos de texto admitidos. No es un comprobador general de la veracidad de lo escrito por el modelo.

Para distinguir una propuesta nativa de una llamada escrita como texto entre el motor y el agente, consulta el [lector local de respuestas](llamadas.md). Sirve para examinar una respuesta completa sin ejecutar ninguna operación. En el [ensayo de 280 respuestas](llamadas.md#resultados-de-v67) fue frecuente recibir una propuesta con texto adicional. Esa combinación por sí sola no demuestra un error del Pipe. Si tienes una respuesta de prueba recibida por fragmentos, el [lector de SSE](llamadas.md#cuando-la-respuesta-llega-por-fragmentos) permite distinguir texto, razonamiento y llamadas sin publicar los mensajes.

## Comprobar la respuesta guardada

Si el chat se queda en pausa o al recargar aparece otro texto, [comprueba el turno guardado](turno-guardado.md) con una pregunta de prueba. El verificador local contrasta el identificador de la pregunta, el estado de finalización y la respuesta. También permite comparar la pantalla y una lectura posterior.

## Probar y retirar

```bash
cd integrations
python3 -B -m unittest -q test_pipe test_stream
sha256sum openwebui_pipe.py
```

Huella comprobada de esta revisión

```text
6242d1f41aeebdaaa626d8d3bdc0639e8f771c992e4fb312f342c7f96f1f5d28
```

Para retirarla, desactiva la función en la instancia de prueba, conserva los recibos de operaciones pendientes y retira su acceso al secreto. Si sustituiste otra función en un laboratorio, restaura la copia anterior con sus opciones privadas. No repitas solicitudes con efectos durante la retirada.

## Qué se comprobó en laboratorio

El 26 de diciembre de 2026 la revisión de la huella indicada pasó 34 pruebas de la integración. En Firefox con una instancia temporal de Open WebUI se probaron cuatro mensajes con un emisor sintético, dos de ellos con marcas de llamada. Tras recargar, las cuatro respuestas seguían correctas. También se ensayaron fragmentos partidos, respuestas JSON y texto explicativo.

Con el Gateway y Hermes Agent reales se comprobó una lectura de un archivo temporal y el recuerdo del dato al retirarlo. Una prueba independiente de permisos cubrió cinco decisiones. Aceptar produjo una sola ejecución. Denegar la evitó. Dos pestañas simultáneas con decisiones opuestas produjeron una sola ejecución autorizada. El quinto diálogo caducó a los 120,7 segundos. El registro de esta última serie contó 13 consultas a los motores, sin errores ni reintentos. Son pruebas en un entorno desechable y no certifican la configuración de otra instalación.
