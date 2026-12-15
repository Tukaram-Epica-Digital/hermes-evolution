# Hermes Evolution · Plan maestro V10

14 de diciembre de 2026 · Laboratorio de dos NVIDIA DGX Spark GB10

Hermes Evolution busca reducir el tiempo que tarda Hermes Agent en completar una tarea correcta, desde el mensaje inicial hasta la entrega. El sistema debe conservar conversaciones largas, usar herramientas con permisos explícitos y recuperarse de una interrupción sin repetir acciones.

**Decisión vigente.** Conservar la ruta principal de contexto largo. La candidata reduce la latencia en tareas cortas, pero admite una cuarta parte del contexto configurado. Usar la candidata en el laboratorio hasta comprobar la selección de ruta y la recuperación de sesiones completas.

## Evidencia para decidir

| Indicador | Principal | Candidata |
|---|---:|---:|
| Aciertos en los mismos 100 casos | 94 | 94 |
| Uso correcto de herramientas | 10/10 | 10/10 |
| Mediana de respuesta | 1,021 s | 0,349 s |
| Percentil 95 | 2,532 s | 1,085 s |
| Contexto configurado por sesión | 1.048.576 | 262.144 |

Las dos series se tomaron en momentos distintos y con carga compartida. Las cifras de latencia son una referencia. La capacidad configurada requiere una prueba con inferencia real. El enrutador ya seleccionó el destino de un historial estimado en 920.090 tokens sin enviar ese historial al modelo.

En 191 mediciones de generación del principal se registraron 101.496 tokens. El promedio ponderado fue de 55,71 tokens/s y el máximo de 85,03. Ninguna muestra alcanzó el objetivo de 100 tokens/s. Estas cifras excluyen el procesamiento de la entrada.

En una ejecución simultánea de 512 tokens por motor, la ruta principal generó 44,16 tokens/s y la candidata 50,48. Ambas comparten recursos. Esta muestra breve sirve para verificar la concurrencia. El nuevo reparto de capas permitió recuperar el auxiliar manteniendo el contexto del principal. Los once servicios respondieron al completar la recuperación.

## Arquitectura

1. **Entrada.** Open WebUI y el Gateway reciben las solicitudes. El Gateway conserva la identidad de sesión y las decisiones de autorización.
2. **Asignación.** AIR selecciona el motor según modalidad, contexto, herramientas y recursos disponibles. Debe contar la entrada, los recuerdos recuperados, el razonamiento y la salida reservada antes de asignar la tarea.
3. **Ejecución.** Priorizar un solo nodo si el trabajo cabe. Distribuir el modelo cuando lo exija la capacidad o cuando mejore el tiempo medido de resolución. Mantener como máximo dos motores principales y uno especializado simultáneos.
4. **Continuidad.** LCM-X conserva información recuperable. El tablero registra dependencias, reservas y puntos de reanudación. El supervisor comprueba motores, agentes y nodos.
5. **Medios.** Creative Studio comparte memoria con la inferencia. Las generaciones pesadas se ejecutan en serie y liberan la reserva al terminar o fallar.

## Orden de trabajo y criterios de cierre

| Prioridad | Trabajo | Se considera terminado cuando… |
|---|---|---|
| 1 · Recuperación | Equilibrar la memoria, restaurar auxiliares y revisar el arranque | Los dos nodos y sus motores responden, el panel muestra ambas GPU y se puede revertir el cambio |
| 2 · Rendimiento | Comparar llama.cpp, Basalt y vLLM con cargas equivalentes | Se conocen el tiempo por tarea correcta, primera respuesta, p95, tokens/s, memoria máxima y errores por configuración |
| 3 · Contexto | Probar una conversación cercana a un millón de tokens a través del Gateway | Se recuperan datos del inicio, centro y final, se ejecuta una herramienta y se conserva la sesión sin truncamiento silencioso |
| 4 · AIR | Incorporar clientes externos, reservas compartidas y límites de salida | Dos consumidores concurrentes respetan las reservas y una caída libera los recursos |
| 5 · Memoria | Verificar escritura, búsqueda, resumen y compresión en LCM-X | Una sesión reanudada recupera las decisiones y referencias originales después de comprimir |
| 6 · Autonomía | Resolver tareas bloqueadas según su causa y comprobar la caída de un agente y de un nodo | Se conserva el último punto confirmado, se respetan las dependencias y no se duplican efectos externos |
| 7 · Interfaz | Comprobar aprobaciones y devoluciones de herramientas en Open WebUI | Aprobar, rechazar y dejar caducar producen el resultado esperado en la sesión correcta |
| 8 · Multimedia | Validar Wan, Qwen-Image y LTX por separado | Cada motor genera un archivo decodificable y el sistema recupera su memoria y sus servicios |
| 9 · Entrega | Documentar instalación, diagnóstico y reversión | Una restauración aislada reproduce los servicios y resultados de referencia |

## Experimentos que guían la siguiente decisión

### Aceleración

Usar llama.cpp como referencia. Comparar un nodo y dos nodos con el mismo modelo. Variar una sola condición por serie, empezando por la cantidad de tokens propuestos por MTP y la distribución de capas. Medir también la tasa de aceptación de las propuestas y el coste de la comunicación entre nodos. Evaluar NVFP4 y la decodificación especulativa con vLLM cuando exista una comparación equivalente de contexto y herramientas.

### Exactitud y herramientas

En diez ejercicios de secuencias, la elección automática de herramienta produjo cero respuestas finales exactas. Al extraer parámetros mediante un esquema y delegar la operación a una herramienta de cálculo exacto, se obtuvieron diez de diez. Antes de ampliar esta estrategia a facturas, fechas o inventarios, evaluar por separado la extracción de datos, el cálculo y la fidelidad de la respuesta final.

### Imágenes y vídeo

Wan completó una vista previa H.264 de nueve fotogramas a 320 × 192 en una ventana de mantenimiento. La codificación del texto tardó 55,99 s, la difusión 15,63 s y la decodificación 4,84 s. Esta prueba de tres pasos verifica el flujo técnico. Quedan por medir la calidad visual y el impacto de compartir memoria con la inferencia.

Qwen-Image generó un PNG de 256 × 256 en 141,65 segundos, incluida la carga del modelo. LTX completó un trabajo de nueve fotogramas a 320 × 192 en 19,36 segundos de extremo a extremo. La presión de memoria durante la carga de LTX provocó la salida preventiva del auxiliar. Se añadió un único reintento condicionado a que se estabilicen los recursos y se libere la reserva.

## Protocolo de la evaluación final

- Mantener constantes el modelo, la cuantización, la entrada, la longitud de salida y el contexto al comparar topologías. Separar las mediciones en frío de las que reutilizan caché.
- Medir generación sostenida por sesión y rendimiento agregado por separado. Registrar frecuencia, uso y memoria de las dos GPU durante la misma ventana. Un pico aislado no acredita el objetivo de 100 tokens/s.
- Repetir los 100 casos emparejados. Revisar individualmente las discrepancias, incluso si coinciden los totales. Exigir como mínimo los 94 aciertos de referencia y los 10 casos de herramientas antes de plantear la migración.
- Evaluar Inkling por separado. En la primera serie obtuvo 76 aciertos. Las 11 respuestas JSON ilegibles terminaron al agotar el límite de salida. Repetir con 256 tokens y conservar la referencia de 96.
- Probar la interrupción durante una tarea con efectos verificables. Comparar el estado anterior y posterior a la reanudación. Revertir ante pérdida de contexto, acciones duplicadas, falta de memoria o degradación de calidad.

## Alcance de la publicación

Este documento resume el proyecto y sus mediciones. Las conversaciones, credenciales, direcciones internas, configuraciones de los equipos, pesos y registros detallados permanecen en el laboratorio.

## Licencia

El contenido original de este repositorio se distribuye bajo la [licencia MIT](../LICENSE). Los modelos, pesos, conjuntos de datos y programas de terceros mencionados conservan sus propias licencias.
