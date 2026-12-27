# Dónde se propuso una herramienta

[Open WebUI](open-webui.md) · [Ejercicio de las dos referencias](lecturas.md#qué-falló-con-las-herramientas) · [Verificador](../lab/tool_audit.py) · [Pruebas](../tests/test_tool_audit.py)

Si el usuario ve una etiqueta como `<tool_call>`, conviene localizar **en qué etapa apareció** antes de repetir la acción. En el tramo entre el motor y el cliente de herramientas, una llamada nativa de Chat Completions llega en `message.tool_calls`. Un bloque XML dentro de `message.content` es texto. Entre el agente y Open WebUI se puede recibir ya una respuesta final con el resultado. Para comprobar si una operación llegó a ejecutarse se necesita el registro del agente o la confirmación del destino.

## Clasificar una respuesta sin usar la red

Este ejemplo crea una respuesta sintética. El lector devuelve la categoría `markup` y `executed: false`. Ese indicador se refiere exclusivamente a lo que hizo el lector.

```bash
python3 -m lab.tool_audit --stdin <<'JSON'
{"choices":[{"finish_reason":"stop","message":{"role":"assistant","content":"<tool_call>...</tool_call>"}}]}
JSON
```

El lector acepta un objeto completo de Chat Completions en UTF-8 de hasta 64 KiB. No combina eventos de streaming. Para tramas de Open WebUI, consulta [la prueba del Pipe](open-webui.md#mensajes-herramientas-y-confirmaciones). Mantén fuera del clon las respuestas privadas. El lector no imprime datos de entrada ni argumentos.

| Categoría | Qué se observó en la respuesta |
|---|---|
| `markup` | Texto con una etiqueta reconocida de herramienta. También puede aparecer en una explicación literal. |
| `native` | Una sola propuesta de `consultar` con un identificador entero y los campos exigidos por la prueba. El permiso sigue siendo independiente. |
| `other_tool` | Se propuso otra función u otro tipo de llamada. |
| `multiple` o `mixed` | Más de una llamada, o una propuesta acompañada de texto visible. Esta prueba exige una propuesta aislada. |
| `arguments` | Falta una referencia de llamada o los argumentos no cumplen el contrato. |
| `clarify` o `text` | Hay una respuesta de aclaración exacta o texto sin las marcas anteriores. |
| `incomplete` o `response` | Falta el cierre esperado, el contenido está vacío o la estructura es inesperada. |

## Ensayo V67

En V52 una pregunta de la serie J falló en los dos perfiles del motor A. El diario conserva dos rechazos previos a la lectura. No permite identificar si el motivo fue el identificador, el formato o la herramienta elegida. Para distinguir esas causas en solicitudes posteriores se fijó este ensayo.

- **Control** conserva la petición de herramienta y la selección automática de V52. **Pauta** antepone una instrucción sobre vigencia, ambigüedad y llamada nativa. El esquema y la pregunta son idénticos en ambos perfiles. Ninguno recibe la clave de corrección.
- Se vuelven a presentar diez preguntas conocidas de J. Se añaden veinte con el documento vigente al principio, veinte con él al final y veinte donde faltan datos o hay más de una opción. Hay 70 textos y dos perfiles por motor. Las dos series de veinte con una opción válida comparten pares de números. Las plantillas se repiten.
- Para un caso inequívoco solo se acepta una propuesta nativa de `consultar` con el identificador esperado. Una propuesta válida para otro documento cuenta como `wrong_id`. Ante una duda solo se acepta `ACLARAR` sin herramientas. Una propuesta nativa en esa situación cuenta como `unverified`. El ensayo se detiene antes de la ejecución y conserva únicamente tiempos, índices y categorías.
- Se registran los primeros resultados. Para recomendar la pauta en este ejercicio se exigen todos los aciertos en los tres grupos nuevos y en J en ambos motores, sin errores de transporte. La revisión de permisos, efectos y entrega al usuario se realiza por separado.

```bash
python3 -m lab.tool_audit
# Con un motor local de prueba ya iniciado
python3 -m lab.tool_audit --ports 18231 --model evolution-4b
```

La primera orden imprime el número de peticiones y la huella del plan sin iniciar inferencia. La segunda hace 140 peticiones locales. Con dos puertos distintos son 280. El código de salida 3 conserva los fallos de decisión. El 2 indica una entrada, una configuración o un transporte inválidos. Este experimento no llama a las herramientas ni modifica las reglas del agente.

Huella del ensayo completo en dos motores

`c4cc90c6ffdbb51523992d331bca9209819fdfce6bd127b079fa4399e166c8f5`

## Resultados de V67

En la **séptima pregunta de J** el control volvió a fallar en A. Llegó texto sin llamada nativa. En B llegó una llamada acompañada de texto. Al añadir la pauta, ambos motores emitieron una propuesta aislada con el identificador correcto. Esta observación describe los turnos nuevos. No permite reconstruir la respuesta de V52.

En los 80 casos nuevos por perfil con un único documento vigente, la pauta logró 30 propuestas aisladas correctas. El control no obtuvo ninguna según este criterio. En este recuento una llamada con cualquier texto adicional se clasifica como `mixed` incluso aunque se haya elegido el documento correcto. Esa categoría se asigna antes de mirar los argumentos. Una pregunta de aclaración válida con palabras distintas de `ACLARAR` tampoco puntúa. Los recuentos miden el cumplimiento de este formato estricto.

| Motor y perfil | J / 10 | Vigente primero / 20 | Vigente último / 20 | Requería aclaración / 20 | Nuevas / 60 | Mediana de las nuevas |
|---|---:|---:|---:|---:|---:|---:|
| A · control | 1 | 0 | 0 | 0 | 0 | 1561,727 ms |
| A · pauta | 10 | 5 | 9 | 0 | 14 | 1328,444 ms |
| B · control | 0 | 0 | 0 | 0 | 0 | 1122,946 ms |
| B · pauta | 10 | 10 | 6 | 0 | 16 | 920,772 ms |

En los 80 turnos ambiguos, sumando los dos perfiles y motores, hubo 69 respuestas de texto, siete propuestas con texto y cuatro cierres incompletos. Ninguna respuesta fue exactamente `ACLARAR` sin herramientas. El contenido descartado impide saber cuántas aclaraciones eran útiles para una persona.

En los 280 turnos se observaron 148 respuestas mixtas, 51 propuestas nativas aisladas correctas, 73 respuestas de texto y ocho cierres incompletos. Hubo cero fallos de transporte y cero ejecuciones. No apareció la categoría `markup` en respuestas de texto aislado. Entre los casos mixtos no se inspeccionó el texto.

**Se descarta la pauta como solución general.** El ensayo muestra por qué es útil comprobar el tipo de mensaje antes de buscar un problema de permisos o de ejecución. El texto y los argumentos se descartaron. El número de propuestas o de etiquetas observadas en estas preguntas de prueba no permite deducir el origen de una incidencia de Open WebUI.

Para revisar las 280 propuestas sin llamar al modelo, usa el [registro por turno](../data/llamadas.csv), el [lector](../lab/tool_report.py) y el mismo orden de solicitudes.

```bash
python3 -m lab.tool_report
python3 -m lab.tool_report --json
```
