# Cuando el chat muestra una llamada escrita

[Configurar Open WebUI](open-webui.md) · [Contar inicios en un registro local](../scripts/check_routes.py) · [Adaptador de presentación](../integrations/chat_visibility.py) · [Decisiones del motor](llamadas.md)

Si en el chat aparecen etiquetas como `<tool_call>` o `<function=...>`, **comprueba la actividad y el resultado antes de repetir la petición**. Texto, propuesta y ejecución son tres hechos distintos. Puede haber texto sin ejecución y también una herramienta efectiva detrás de una respuesta defectuosa.

## Identifica cómo llegó el turno

1. Comprueba en Open WebUI el código de la función activa y que el modelo seleccionado esté conectado a ella. Un nombre de modelo parecido no identifica el camino. El [comprobador de la función](open-webui.md#está-instalada-la-función-que-probaste) trabaja localmente.
2. En un entorno de prueba sin otras consultas, pide en una conversación nueva que se repita una palabra inocua. Anota si se muestra una respuesta. Desde el host que registra los turnos, con su misma zona horaria, ejecuta el siguiente comando. Sustituye la ruta por la de tu registro privado y regular.

```bash
python3 -IB scripts/check_routes.py /ruta/privada/agente.log --seconds 90
```

3. Revisa los conteos de inicios. Se leen hasta los últimos 8 MiB del archivo actual. La salida contiene contadores y señales de cobertura. Evita compartir registros, identificadores, claves o mensajes de tus conversaciones.

| Resultado | Interpretación y comprobación siguiente |
|---|---|
| Un inicio en `initial` | El formato coincide con la sesión que el Gateway puede derivar del primer mensaje. Revisa si la petición pasó por la conexión compatible con OpenAI y si se transmitió la cabecera de sesión. Dos saludos iguales pueden confluir. |
| Un inicio en `chat` | El formato coincide con el identificador de usuario y conversación que envía el Pipe. Verifica por separado la versión y el aislamiento de las conversaciones. |
| `other` | La forma de la sesión es distinta de las dos anteriores. Conviene comprobar la configuración del cliente y sus intermediarios. |
| Cero o varios inicios | No hay una atribución inequívoca al mensaje de prueba. Revisa el archivo, la hora, el intervalo y la actividad de otros clientes. |
| `byte_limit`, `unfinished_line` o `invalid_time` | La lectura puede ser parcial. Una rotación detectada durante la lectura devuelve código de salida 2. |

La forma del identificador es un indicio. Cualquier cliente compatible podría usar la misma convención. Para comprobar aislamiento utiliza conversaciones de prueba, sin secretos, con el mismo saludo y referencias ficticias distintas. Tras la recarga, cada una debe recuperar exclusivamente su referencia.

## Qué hacer con la respuesta

| Evidencia | Acción |
|---|---|
| Solo se recibió texto que parece XML | Mostrar una advertencia. Nunca evaluar, copiar al terminal o despachar el texto como herramienta. |
| Hubo propuesta nativa | Dejar que el Gateway valide la propuesta, los permisos y las confirmaciones. |
| El registro confirma una operación | Revisar su resultado y el estado del destino antes de solicitar otra. Una herramienta puede terminar con error. |
| El registro no permite decidir | Mantener el estado como desconocido. Evitar el reenvío automático de acciones. |

## Adaptar un cliente propio

El [módulo opcional](../integrations/chat_visibility.py) se ocupa solo del texto de asistente destinado al chat. El instalador y el Pipe publicado no modifican el Gateway de una instancia existente. El ejemplo funciona desde la raíz del clon con datos ficticios.

```python
from integrations.chat_visibility import ChatContent, NOTICE, visible_answer

assert visible_answer("<tool_call> <function=simulada>") == NOTICE
chat = ChatContent()
parts = [chat.feed("<tool_"), chat.feed("call> <function=simulada>")]
assert "".join(parts) == ""
assert chat.finish() == NOTICE
```

Usa una instancia por respuesta y conserva el orden de los fragmentos. Remite por sus canales propios los eventos de herramientas, aprobaciones, errores y consumo. Solo un evento de finalización confirmado por el Gateway permite llamar a `chat.tool_completed()` antes de dar paso a una respuesta posterior del agente. Una etiqueta de cierre en el texto carece de ese efecto. Finaliza una vez con `chat.finish()`. La opción `explain_empty=True` añade un aviso si no hay texto visible. Evita el aviso de vacío cuando tu aplicación aún espera una propuesta o confirmación.

El filtro guarda hasta 128 caracteres de un posible prefijo. Reconoce las formas probadas de etiquetas simples y escapadas y permite ejemplos dentro de código Markdown. Puede omitir una explicación literal si empieza por una etiqueta fuera de un bloque de código. Mantén el saneamiento HTML y las comprobaciones de permisos del cliente y del servidor. Este componente no protege la base de mensajes ni repara una sesión compartida.

## Evidencia del laboratorio

- **Transporte reproducible.** Un proveedor de prueba envió fragmentos controlados a un Gateway aislado. En la vía directa se veía la etiqueta al transmitir y quedaba una respuesta vacía al pedir el resultado completo. El Pipe 1.5.0 avisaba de una llamada sin confirmar. Con el adaptador en la copia del Gateway cambiaron solo las dos salidas directas afectadas de once. Sin herramientas disponibles, hubo cero ejecuciones. Dos saludos iguales sin cabecera de sesión coincidieron en la misma sesión. Las conversaciones de prueba con identificadores separados se mantuvieron aisladas.
- **Herramientas efectivas.** Se probó lectura, autorización, denegación, cierre y caducidad de una operación de prueba. Solo la autorización produjo el efecto previsto, una vez. En una segunda prueba se emitió un prefijo defectuoso antes de una lectura nativa. El adaptador esperó la finalización de la herramienta y conservó la respuesta posterior tanto por API directa como por el Pipe.
- **Modelo real.** Se cotejaron ocho casos con el Gateway original y ocho con el adaptado, usando dos alias. Los 16 dieron el resultado previsto. La petición sin autenticación devolvió 401 en ambos perfiles. En estas 16 consultas el modelo no reprodujo por sí mismo el defecto. El ensayo controlado es el que permite estudiar las etiquetas.
- **Firefox y Open WebUI.** Se comprobó el recorrido completo en un cliente local desechable y el Gateway adaptado con el Pipe 1.5.0. Las cuatro respuestas conservaron el orden después de recargar. Se vio un solo aviso para las etiquetas sin propuesta, se entregó el valor de la lectura real posterior y quedó un único registro de la herramienta. El observador de cambios de la página no detectó marcas. El proveedor de esta prueba fue programado.
- **Regresión.** En 44 archivos del Gateway de prueba, con la nueva prueba incluida, pasaron 406 casos antes del cambio y 407 después. La nueva prueba fallaba con la versión anterior. En ambas quedó un caso omitido y una diferencia previa en el catálogo, donde la configuración de prueba publica dos alias y la prueba original espera uno.

Estas mediciones pertenecen a entornos aislados. Para cerrar una incidencia en otra instancia hay que repetir la comprobación en la cuenta y el modelo utilizados habitualmente.
