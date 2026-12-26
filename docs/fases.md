# Del plan V10 a la revisión V25

[Inicio](../README.md) · [Plan original](plan-v10.md) · [Arquitectura](arquitectura.md) · [Pruebas](evaluacion.md) · [Fuentes](fuentes.md)

Las versiones identifican hitos de trabajo. El [plan maestro](plan-maestro.md) recoge los criterios de aceptación y los resultados de la última revisión. El procedimiento público permite repetir las fases 0 a 3. Las fases 4 a 8 describen la implementación y las pruebas necesarias para alcanzar el alcance del laboratorio. No des por terminada una fase solo porque su servicio arranque.

## Fases reproducibles con el clon

| Fase | Trabajo | Evidencia para avanzar | Si falla |
|---|---|---|---|
| 0 · Inventario | Anotar commit, CPU, RAM, disco, GPU y versiones. Ejecutar `python3 scripts/doctor.py cpu` o el perfil elegido | Recursos compatibles y puertos disponibles | Elegir lite, demo o un motor remoto |
| 1 · Selección | `bash scripts/install.sh demo` | Pruebas locales y selección simulada de la réplica | Corregir el entorno antes de descargar |
| 2 · Modelo y agente | Seguir [el arranque](instalacion.md) y ejecutar `python3 benchmark.py` con los mismos parámetros de modelo y puerto | Hash, salud, modelo, respuesta del agente y aciertos por familia. Conservar los fallos de lite | Aislar descarga, carga, plantilla y agente. Volver a la última configuración que respondió |
| 3 · Segundo nodo opcional | Conectar una segunda copia del modelo por SSH. Probar ambos puertos y después un primero vacío | Se elige B con A ausente. Se vuelve a elegir A al recuperarse | Cerrar el túnel de prueba y seguir con un motor |

## Extensiones para reproducir el laboratorio

### 4. Gateway y memoria

Crear un perfil aparte y guardar una copia privada antes de incorporar complementos. No modificar el perfil de texto del arranque rápido. El ejemplo requiere la instalación del agente de la sección 2 y descarga el plugin disponible en el catálogo en ese momento.

```bash
export HERMES_HOME="$PWD/.runtime/lab-home"
mkdir -p -m 700 "$HERMES_HOME"
hermes_lab="$PWD/.runtime/agent/.venv/bin/hermes"
"$hermes_lab" plugins install hermes-lcm-x --enable
"$hermes_lab" config set context.engine lcm-x
"$hermes_lab" plugins list
```

Comparar la revisión instalada con [el registro de fuentes](fuentes.md). Si difiere, registrar la diferencia antes de comparar resultados. Configurar el proveedor local para el perfil nuevo mediante la configuración de Hermes de esa versión. Reiniciar únicamente ese perfil. El agente público omite deliberadamente la memoria y no prueba este paso.

Crear dos sesiones con claves sintéticas distintas. Intercalar mensajes largos en la primera, comprimir, cerrar el proceso y solicitar las claves junto con sus citas al reabrir. La segunda no debe recuperar los datos de la primera. Para las herramientas, ensayar aprobación, rechazo, caducidad y repetición con una operación de prueba sin consecuencias. Comprobar el resultado desde el cliente real. Si falla, volver al perfil anterior sin importar las sesiones de prueba.

### 5. AIR y capacidad

Crear un registro de motores con alias, revisión, salud, tamaño de contexto comprobado, capacidades, memoria requerida y número de nodos. Calcular el presupuesto con el tokenizador del motor y la plantilla real. Excluir rutas incompatibles antes de ordenar por espera y latencia. Reservar los recursos durante inferencia y liberarlos incluso ante cancelación. Comparar primero en modo de observación, sin cambiar el destino del Gateway.

Validar una entrada corta, una consulta con herramientas y un historial cuyo total exceda el presupuesto del nodo pequeño. Verificar el contador del servidor y claves al inicio, en medio y al final. No confundir haber elegido una ruta con haber procesado el historial. Conservar el servidor de referencia hasta superar las pruebas.

### 6. Motores especializados

Partir de la [lista de pesos](modelos.md). Probar Qwen4 local antes de repartir capas. Para RPC, compilar cliente y servidor compatibles y usar solo una red de confianza aislada. El perfil público no abre RPC. Registrar memoria de cada nodo antes, durante y después. Probar primero 8192 tokens con DeepSeek en sesión independiente del agente, que exige un contexto mayor. Rotar un solo modelo grande por vez. No instalar dos copias completas de cada variante por defecto.

En el laboratorio el selector de DeepSeek distingue peticiones explícitas y selección automática por palabras de programación. Usa una ruta local autenticada. Registrar el destino efectivo, primer token, segundos de carga en frío y tiempo de restauración. Ante error, descargar el candidato, recuperar los motores principales, liberar la reserva y comprobar auxiliares y supervisor.

### 7. Trabajadores, interfaz y multimedia

Implementar el [contrato de continuidad](arquitectura.md#cómo-implementar-la-continuidad). Encolar una tarea que escriba un marcador único y otra que dependa de la primera. Interrumpir un trabajador desechable después de confirmar el archivo, reasignar, comprobar la huella y rechazar la respuesta tardía. Repetir antes de confirmar. La prueba de pérdida de un nodo completo sigue abierta.

Para cada motor de imagen o vídeo reservar la GPU, producir una muestra sintética, comprobar dimensiones y fotogramas, decodificar con `ffmpeg -v error -xerror -i muestra.mp4 -f null -` y restaurar el servicio. Con la [función opcional para Open WebUI](open-webui.md) y el Gateway completo, probar la misma interacción desde dos sesiones. Una aprobación de la primera no debe aparecer en la segunda.

### 8. Restauración y entrega

Inventariar código, versiones, hashes de modelos, archivos de configuración y dependencias del sistema operativo. Respaldar SQLite mediante la API de copia y comprobar integridad. Mantener secretos y sesiones fuera del repositorio. Guardar una copia independiente del disco original. Recuperar en un directorio vacío, comprobar salud y respuesta, cerrar, arrancar de nuevo y cotejar los dos resultados. El laboratorio pasó una restauración parcial en el mismo disco. Sigue pendiente una reconstrucción integral de dos equipos vacíos y una prueba de duración prolongada con fallo físico.

## Cómo llegamos aquí

| Hitos | Cambio y motivo |
|---|---|
| V1–V3 | Inventario, separación de perfiles, primeras rutas de modelo, memoria y experimentos de aceleración |
| V4–V6 | Misma evaluación para motores distintos. Se conservó la ruta de contexto largo pese a la menor latencia del candidato |
| V7–V10 | Herramientas, cálculo exacto, límites de contexto y recuperación de servicios tras mover capas |
| V11–V13 | Se detectó un recorte de entrada en el Gateway. Se contrastaron el contador real del motor, la conversación reanudada y las peticiones simultáneas |
| V14–V16 | Pruebas de carga, selección de herramientas, memoria, vídeo y recuperación. Se mantuvieron dos rutas para comparar |
| V17–V18 | Infernix, contexto largo real, DeepSeek distribuido y controles de autorización |
| V19–V20 | Cola persistente, repeticiones, relojes de GPU, memoria tras reinicio y validación de tres motores multimedia |
| V21 | Perfil de precisión, comparación por identificador y recuperación de un trabajador remoto |
| V22 | Concurrencia MTP, selección de variantes DeepSeek, carga mixta y dos arranques desde copia local |
| V23 | Continuidad del trabajo, recibos y tiempo de recuperación tras una interrupción |
| V24 | Reanudación con contexto largo, permisos, memoria y perfiles de reparto |
| V25 | [Revisión de los nueve frentes](plan-maestro.md), pruebas en Firefox y dos bancos de preguntas distintos |
| V26 | [Resultados de 2.400 tareas con tres perfiles](ensayo-v26.md) y [panel 3D local](panel.md) |
| V27 | [Comparación de alternativas extraídas de los textos](ensayo-v27.md) |
| V29 | [Filtrar y ordenar registros localmente](cronologia.md) y dos series de evaluación adicionales |

## Acta mínima de reproducción

Guarda en privado el commit, fecha, arquitectura, revisiones y hashes, perfil, puertos, límites de contexto, resultados directos y del agente, incidencias, desviaciones, pruebas pendientes y procedimiento de retirada. Publica solo resultados agregados sin credenciales, conversaciones ni direcciones internas.

## Opciones adicionales

Consulta [servicios y cálculo asistido](servicios.md) para instalar el motor y la API con systemd de usuario, verificar el reinicio y comparar el 4B con y sin cálculo. Usa el modo gestionado solo si se desea persistencia. Conserva los resultados de ambos modos por separado.
