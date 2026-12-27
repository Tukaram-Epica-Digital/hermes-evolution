![Hermes Evolution · Instalación local para PC y DGX Spark](assets/hermes.svg)

# Hermes Evolution

[Community y perfiles privados](EDITIONS.md)

**Elige un perfil y un solo comando instala Hermes Agent, compila llama.cpp, descarga un modelo Qwen y comprueba que el agente responde en tu equipo.** Puedes empezar con un PC Linux sin GPU, usar una DGX Spark o añadir una segunda máquina como réplica. La inferencia se ejecuta en tu hardware y no requiere una clave de API de pago.

**[Instalación paso a paso](docs/instalacion.md) · [Instrucciones para Codex y Claude Code](AGENTS.md) · [Modelos](docs/modelos.md) · [Arquitectura](docs/arquitectura.md) · [Resultados](docs/evaluacion.md) · [Fuentes](docs/fuentes.md)**

**[Panel 3D](docs/panel.md) · [Consulta de registros](docs/cronologia.md#resultados-de-v29) · [Plan maestro](docs/plan-maestro.md) · [Comparador sin conexión](docs/comparacion.html) · [Mediciones descargables](data/v52.csv)**

En dos DGX Spark, Qwen4 pasó de 143 a **160 aciertos en 160 consultas de registros** cuando recibió solo la pregunta y la aplicación ordenó los eventos. Frente al [método de V27](docs/ensayo-v27.md), la comparación completa pasó de 1.546 a 1.563 aciertos de 1.600. Ambos métodos siguieron por debajo del objetivo en las nuevas preguntas de lectura de disco. El [plan maestro](docs/plan-maestro.md) explica qué se mantiene en servicio.

En la [prueba de 4.000 respuestas](docs/lecturas.md#resultados-de-v52), el método de consulta obtuvo **1.954 de 2.000 aciertos**. Pedir al modelo que eligiera posiciones redujo los aciertos a 1.779. Se descarta esa variante. Una de las condiciones con 96 aciertos quedó fuera del objetivo por una lectura de herramienta fallida.

En las [dos series nuevas de V64](docs/partes.md#resultados-de-v64), el lector de partes acertó en las 94 consultas que pudo resolver por sí mismo. La ruta completa pasó de 397 a **399 de 400 aciertos** y redujo en un 23,5 % las llamadas al modelo. Mejoró la mediana de tiempo y subió el percentil 95.

Para explorar la comparación sin conexión, abre `docs/comparacion.html` en el navegador desde el clon. Puedes alternar entre aciertos, herramientas, p95 y segundos por acierto. «Ver cifras» muestra las ganancias y las pérdidas por familia.

Si Open WebUI muestra `<tool_call>` o deja la respuesta vacía, [comprueba cómo llegó el mensaje](docs/flujo-chat.md) antes de repetir la acción. En el [ensayo de memoria entre conversaciones](docs/referencias.md#cambios-mientras-se-resume-otra-conversación) puedes ver qué ocurre al corregir un dato durante un resumen.

## Telemetría en directo

[![Vista de demostración del panel 3D con dos modelos, memoria, tráfico y actividad](assets/panel.jpg)](docs/panel.md)

Ejecuta `python3 -m viewer --replay` en el clon para ver [el cambio real de 4B a 35B](docs/panel.md#ver-el-cambio-real-de-4b-a-35b). Abre [el seguimiento 3D](http://127.0.0.1:18290/?mode=route) o [el segundo 30](http://127.0.0.1:18290/?at=30) para comprobar las lecturas pendientes en el NVMe y la memoria que ocupa cada proceso. La grabación funciona sin pesos y sin conexión. Para una simulación con modelos ficticios usa `python3 -m viewer --demo`.

Los [indicadores en el frontal de cada Spark](docs/panel.md#los-indicadores-del-frontal) muestran el progreso de carga, las posiciones de contexto y los tok/s. El trabajador RPC muestra el tráfico del enlace que lo conecta al principal.

Pulsa **Contexto · 3D** en la tarjeta de cualquier motor para ver la ocupación, el prefijo reutilizado y el ritmo de entrada. El [mapa de contexto](docs/panel.md#mapa-de-contexto-en-3d) adapta la escala al límite que declara el motor. Funciona en directo, en la simulación y en la grabación. Abre [Planificar la respuesta](docs/panel.md#planificar-la-respuesta) para calcular cuántos tokens puedes dedicar a la entrada y comprobar si te queda espacio para la salida.

Abre [Visión a 256k](docs/carga-256k.html) en el navegador desde el clon para ver cómo se llenó la caché del modelo visual. La [guía de la captura](docs/contexto-visual.md#ver-cómo-se-llenó-el-contexto) explica la diferencia entre memoria de GPU reservada, posiciones ocupadas y tokens procesados.

¿Qué ocurre al cambiar de imagen? En [Caché 3D](docs/reutilizacion.html), pulsa **Reproducir en 3D** y después **Volver**. Verás cómo se vuelven a procesar 262.013 tokens. Los [resultados de los tres tamaños](docs/contexto-visual.md#recuperar-una-entrada-después-de-cambiar-de-imagen) separan reutilización, espera y exactitud.

Con [el lector de partes](docs/partes.md) puedes calcular cuánto faltaba por leer en un instante de una carga terminada. Admite las cifras con coma decimal del panel y muestra el significado de cada campo. La [calculadora de lecturas del NVMe](docs/lecturas.md) permite indicar las posiciones a mano.

Para consultar tu motor usa `python3 -m viewer --engine 18231`. La [guía del panel](docs/panel.md) explica cómo conectar otra máquina, ver las lecturas del NVMe y distinguir la memoria de la réplica de la del trabajador RPC. Al abrir un documento largo, la [banda de entrada](docs/panel.md#cómo-saber-si-está-leyendo-una-entrada-larga) muestra cuántos tokens está procesando el motor y cuántos ha reutilizado.

## ¿Qué ganas frente a instalar Hermes Agent por tu cuenta?

[Hermes Agent](https://github.com/NousResearch/hermes-agent) ya admite modelos locales y distintos proveedores. **Evolution automatiza la puesta en marcha de una configuración concreta y te permite repetirla y medirla en otro equipo.** Usa el agente original en un entorno separado. Puedes probarlo sin cambiar tu instalación habitual.

| Si quieres… | Evolution se encarga de… |
|---|---|
| Evitar incompatibilidades | Fijar las versiones de Hermes, Python y llama.cpp y comprobar la huella SHA-256 de los pesos. |
| Aprovechar tu hardware | Comprobar memoria, disco y programas disponibles. Tú eliges el perfil y el instalador ajusta el modelo, los hilos y el uso de CPU o CUDA. |
| Empezar sin configurar el servidor a mano | Preparar un perfil aislado en `.runtime/`, abrir el motor solo en el equipo local y conectar Hermes con una ventana de 65.536 tokens. |
| Saber si el sistema responde bien | Probar seis situaciones de enrutamiento, comparar cuatro respuestas exactas y hacer una consulta real a través de Hermes. Prueba el [banco original](benchmark.py) o [400 ejercicios con tres perfiles](docs/ensayo-v26.md). |
| Seguir trabajando si un motor no arranca | Con una [réplica ya configurada](docs/instalacion.md#dos-nodos), elegir el primer servidor disponible que anuncia el modelo solicitado **antes** de enviar la consulta. |
| Revisar cantidades | [Comprobar el inventario con los datos del parte](docs/inventario.md). El lector de 472 respuestas detectó 16 resultados que coincidían por casualidad. |
| Comprobar qué Pipe tienes en Open WebUI | [Abre el comprobador sin conexión](docs/open-webui.md#en-el-navegador-y-sin-conexión) y selecciona una copia de la función en tu equipo. Reconoce tres versiones sin ejecutar el archivo. |
| Recuperar un código que guardaste | [Probar el lector de referencias](docs/referencias.md) con `python3 -m lab.recall --demo`. De 18 códigos, el agente entregó 13 con el contexto, 17 al consultar la fuente y 18 al devolver el dato directamente en un perfil temporal. [Explorar cada turno](docs/pausas.html) o [retirar un código](docs/referencias.md#retirar-un-código-y-comprobar-la-respuesta). |
| Entender las pausas de un chat largo | [Comparar 46 intentos de compresión y recuerdo](docs/memoria.md) sin cargar ningún modelo. La pausa mediana del peor turno bajó de 61,85 a 20,87 s en la serie normal. La variante rápida recuperó 7 de 9 códigos nuevos en la serie ampliada. |
| Calcular el coste de las imágenes | [Probar el recuento visual y la lectura por secciones](docs/contexto-visual.md). En el ensayo a 256k el motor admitió toda la entrada y perdió una referencia central. |
| Comprobar que cabe la petición | [Verificar capacidad, GPU y conexiones RPC](docs/capacidad.md). El modo opcional de recuento usa la plantilla del motor y reserva espacio para la salida. |
| Mantener el servicio activo | El [modo gestionado](docs/servicios.md) instala el motor y una API local con reinicio automático, autenticación y memoria opcional por sesión. |
| Resolver cálculos con un modelo pequeño | El [modo asistido](docs/servicios.md#comparar-el-cálculo-asistido) deja al modelo elegir la operación y a Python hacer las cuentas. En 100 ejercicios conocidos el 4B pasó de 48 a 100 aciertos. |

> [!IMPORTANT]
> El arranque interactivo incluye un agente de texto de un turno, sin herramientas ni memoria entre consultas. Si ya usas Hermes con tus propias herramientas y sesiones, conserva ese perfil. El entorno de Evolution sirve para probar la inferencia local por separado.

## Instala según tu equipo

Necesitas Linux, Bash, Git, Python 3.11 o posterior, uv, curl, sha256sum y herramientas de compilación. Para CUDA necesitas también el controlador NVIDIA y el kit de desarrollo con `nvcc`. El instalador comprueba requisitos y avisa si faltan recursos. No instala controladores ni paquetes del sistema. [Revisa los requisitos completos](docs/instalacion.md).

```bash
git clone https://github.com/Tukaram-Epica-Digital/hermes-evolution.git
cd hermes-evolution
```

Elige **una** de estas rutas. El tamaño indicado corresponde a los pesos. Reserva espacio adicional para las dependencias y la compilación.

| Equipo | Comando de instalación y arranque | Modelo y descarga |
|---|---|---|
| PC modesto | `bash scripts/quickstart.sh lite` | Qwen3.5 2B · 1,28 GB · 2 hilos |
| PC con más RAM, sin GPU NVIDIA | `bash scripts/quickstart.sh cpu` | Qwen3.5 4B · 2,74 GB |
| Una DGX Spark o una GPU NVIDIA compatible | `bash scripts/quickstart.sh cuda` | Qwen3.5 4B · 2,74 GB |
| Dos equipos | [Añadir la réplica por SSH](docs/instalacion.md#dos-nodos) | Una copia del modelo en cada máquina |

**¿Quieres comprobar tu equipo antes de descargar?** Ejecuta `python3 scripts/doctor.py lite`, sustituyendo `lite` por `cpu` o `cuda` según corresponda. Para ensayar el enrutamiento sin pesos ni GPU usa `bash scripts/install.sh demo`.

> [!WARNING]
> En la prueba limitada a dos CPU y 5 GiB, el perfil ligero acertó 2 de 4 respuestas exactas. El 4B acertó las cuatro, pero solo 48 de 100 en la evaluación amplia. Los ensayos se hicieron en GB10. Queda validar el rendimiento en un PC x86-64 modesto.

### Tu primera consulta

Al terminar, comprueba que Hermes responde `52` a la suma de prueba. Deja esa terminal abierta y ejecuta en otra, desde la misma carpeta, el comando de tu perfil.

```bash
# CPU o CUDA
python3 evolution.py agent "Resume en una frase por qué un agente necesita memoria."

# Lite
python3 evolution.py agent "Resume en una frase por qué un agente necesita memoria." --model evolution-lite
```

Pulsa Ctrl+C en la primera terminal para detener el servidor. Puedes volver a ejecutar el mismo comando de arranque. Reutiliza las descargas verificadas. [Diagnóstico y retirada](docs/instalacion.md#diagnóstico-y-retirada).

Para dejar el motor como servicio de usuario, elige **en lugar del arranque interactivo** `bash scripts/install.sh managed cuda`. También admite cpu y lite. [Prueba, memoria y retirada](docs/servicios.md).

## ¿Qué extras se han probado en las dos Sparks?

El laboratorio amplía esta base con cuatro capacidades. La [guía por fases](docs/fases.md) describe cómo implementarlas y comprobarlas. **Requieren trabajo adicional y quedan fuera de la instalación automática.**

- **Selección de modelos y GPU.** AIR decide dónde ejecutar cada tarea según el contexto, las herramientas y la memoria disponible. Los modelos grandes pueden repartirse entre ambos nodos.
- **Memoria y continuidad.** LCM-X recupera referencias después de comprimir una conversación. El tablero conserva el último resultado confirmado si se interrumpe un trabajador.
- **Precisión y concurrencia.** Los perfiles de extracción estructurada y las pruebas con varios clientes permiten comparar aciertos, latencia y capacidad antes de cambiar el motor habitual.
- **Interfaz y multimedia.** La [función para Open WebUI](docs/open-webui.md) conecta las conversaciones y autorizaciones con un Gateway de Hermes Agent configurado por separado. Creative Studio coordina modelos de imagen y vídeo para que compartan recursos con el chat.

## Referencia histórica de V22

| Pregunta | Medición | Cómo interpretarla |
|---|---:|---|
| ¿Qué cambia con cuatro clientes? | **187,66 tok/s** | Mediana agregada de tres tandas en una Spark con Infernix. Con un cliente, 95,42. |
| ¿Se conserva el contexto? | **1.000.519 tokens** | Tres claves en orden y reanudación en una prueba de contexto largo. |
| ¿Mejoró la precisión? | **92 → 100 de 100** | Mismos casos sintéticos en V19 y V21. El p95 subió de 1,261 a 1,576 s. |
| ¿Se repitió un trabajo confirmado? | **6,29 s** | Recuperación de un proceso remoto sin volver a escribir el archivo. Queda probar el apagado del nodo. |

[Metodología, entrenamiento y límites](docs/evaluacion.md) · [Evolución por fases](docs/fases.md) · [Plan original V10](docs/plan-v10.md)

## Fuentes y dependencias

Consulta el [directorio de repositorios y herramientas](docs/fuentes.md), los [386 registros de paquetes Python](data/python.csv), las [imágenes de contenedor](data/containers.txt) y los [hashes de Qwen4](data/qwen4.sha256). Las herramientas opcionales del laboratorio se documentan aparte de las necesarias para empezar.

## Cómo contribuir

Para proponer una mejora, incluye el commit, modelo y cuantización, hardware, contexto, concurrencia, tiempos en frío y caliente, errores y procedimiento de reversión. Usa datos sintéticos. Para comunicar un fallo que exponga información privada, evita adjuntar sesiones o credenciales a una incidencia pública.

[Licencia MIT](LICENSE) para el contenido original. Cada modelo y dependencia conserva su licencia.
