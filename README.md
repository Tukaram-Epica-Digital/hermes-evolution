![Hermes Evolution · Laboratorio con dos DGX Spark](assets/hermes.svg)

# Hermes Evolution

¿Cómo se mantiene una conversación de un millón de tokens sin bloquear las demás tareas? ¿Y cómo se recupera un trabajo si el proceso que lo ejecuta desaparece justo después de guardar el resultado?

Hermes Evolution investiga estas preguntas con [Hermes Agent](https://github.com/NousResearch/hermes-agent) y dos NVIDIA DGX Spark GB10. El objetivo es **reducir el tiempo hasta obtener una respuesta correcta**, conservando contexto, permisos y trabajo ya confirmado.

**[Instalar paso a paso](docs/instalacion.md) · [Delegar en Codex o Claude Code](AGENTS.md) · [Arquitectura](docs/arquitectura.md) · [Modelos](docs/modelos.md) · [Resultados](docs/evaluacion.md) · [Herramientas y créditos](docs/fuentes.md)**

## Elige el equipo

| Entorno | Primer paso | Qué puedes esperar |
|---|---|---|
| PC con poca RAM | `bash scripts/quickstart.sh lite` | CPU, Qwen3.5 2B y 2 hilos. Aviso de precisión, 2/4 en la prueba limitada |
| PC sin NVIDIA con más memoria | `bash scripts/quickstart.sh cpu` | Qwen3.5 4B. Compilar y leer el contexto será más lento |
| Una DGX Spark o NVIDIA compatible | `bash scripts/quickstart.sh cuda` | 4B como referencia. El [35B opcional](docs/modelos.md) requiere mucho más espacio |
| Dos equipos | [Instalar una réplica](docs/instalacion.md#dos-nodos) | Selección automática antes del envío entre dos servidores independientes |

> [!WARNING]
> Ejecuta `python3 scripts/doctor.py lite`, `cpu` o `cuda` según el perfil antes de descargar. Los avisos estiman recursos. Los resultados del clúster no predicen el rendimiento de tu PC. Si tienes muy poca memoria usa la simulación o un servidor remoto mediante SSH.

## Empieza en tu equipo

Con Git y Python 3.11 o posterior puedes simular la caída del primer destino sin descargar modelos.

```bash
git clone https://github.com/Tukaram-Epica-Digital/hermes-evolution.git
cd hermes-evolution
bash scripts/install.sh demo
```

Para ejecutar el agente real en Linux, revisa los [requisitos y descargas](docs/instalacion.md) y elige una ruta.

```bash
bash scripts/quickstart.sh cpu
```

El instalador prepara Hermes en un perfil propio, compila llama.cpp, verifica un GGUF de Qwen3.5 de 4B y prueba cuatro respuestas. Deja el servidor en primer plano. Desde otra terminal, en la misma carpeta, prueba una consulta.

```bash
python3 evolution.py agent "Resume en una frase por qué un agente necesita memoria."
```

En una NVIDIA con el kit de CUDA instalado, sustituye `cpu` por `cuda`. Para añadir otro equipo sigue la [prueba de réplica](docs/instalacion.md#dos-nodos). Puedes [seguir el plan de implementación por fases](docs/fases.md) y registrar hasta dónde llega tu instalación.

## Qué puedes reproducir

| Incluido en este repositorio | Extensiones del laboratorio V22 |
|---|---|
| Hermes en modo texto, llama.cpp y un modelo de referencia | AIR completo, Gateway con permisos, Open WebUI y perfiles especializados |
| Selección del primer servidor sano con el modelo solicitado | Reserva de GPU, reparto de un modelo entre nodos, rotación y memoria LCM-X |
| Comprobaciones de ruta y cuatro ejercicios con comparación exacta | Banco de 100 casos, contexto largo, multimedia y recuperación de trabajadores |

La instalación pública permite ejecutar la primera columna. La segunda tiene contratos, mediciones y criterios de aceptación para implementarla por etapas. Los servicios privados, historiales, claves y pesos del clúster quedan fuera de Git.

## Resultados destacados del laboratorio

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
