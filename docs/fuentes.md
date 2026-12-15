# Procedencia, herramientas y créditos

[Inicio](../README.md) · [Pesos y cuantizaciones](modelos.md) · [Paquetes Python y versiones](../data/python.csv) · [Imágenes de contenedor por digest](../data/containers.txt)

Corte del 15 de diciembre de 2026. Se contrastaron repositorios Git de ambas Sparks, metadatos de plugins, scripts de descarga, entornos Python y contenedores en ejecución. Enlaces a revisiones concretas cuando consta el objeto Git. Una página de proyecto sin revisión sirve de referencia y no asegura una reconstrucción binaria idéntica.

## Base de la instalación pública

| Proyecto | Para qué se utiliza |
|---|---|
| [NousResearch/hermes-agent](https://github.com/NousResearch/hermes-agent/tree/a6d60eda2aa6d0bf59189a79647ca8e35600a141) | Agente v0.23.6, API Python, Gateway, sesiones, tablero y sistema de complementos. [Lock de dependencias](https://github.com/NousResearch/hermes-agent/blob/a6d60eda2aa6d0bf59189a79647ca8e35600a141/uv.lock) |
| [ggml-org/llama.cpp](https://github.com/ggml-org/llama.cpp/tree/1579b02545274244eb159d204218d8dfab37baf0) | Servidor y carga GGUF, versión b12977. [Segunda compilación del laboratorio](https://github.com/ggml-org/llama.cpp/tree/b344b48b1fd6c54eaaf976d1743f7f0459e5d196) |
| [Python](https://github.com/python/cpython), [uv](https://github.com/astral-sh/uv), [OpenAI Python](https://github.com/openai/openai-python) | Entorno, dependencias fijadas y cliente de API local |
| [Git](https://github.com/git/git), [Bash](https://www.gnu.org/software/bash/), [curl](https://github.com/curl/curl), [Coreutils](https://www.gnu.org/software/coreutils/) | Clonado, scripts, descarga y SHA-256 |
| [CMake](https://github.com/Kitware/CMake), [GCC](https://github.com/gcc-mirror/gcc), [Make](https://www.gnu.org/software/make/), [OpenSSL](https://github.com/openssl/openssl) | Compilación local |
| [CUDA Toolkit](https://developer.nvidia.com/cuda-toolkit), [nvidia-smi](https://docs.nvidia.com/deploy/nvidia-smi/), [DGX Spark Playbooks](https://github.com/NVIDIA/dgx-spark-playbooks) | GPU opcional, observación y referencia de despliegue. El laboratorio registró Ubuntu ARM64, driver 580.196.07 y CUDA 13.0 |
| [OpenSSH](https://github.com/openssh/openssh-portable), [systemd](https://github.com/systemd/systemd), [rsync](https://github.com/RsyncProject/rsync), [SQLite](https://sqlite.org/) | Túneles de réplica, supervisión y recuperación. systemd y rsync se usaron en el laboratorio |
| [Ruff](https://github.com/astral-sh/ruff), [Mermaid](https://github.com/mermaid-js/mermaid), [GitHub CLI](https://github.com/cli/cli) | Formato, diagramas y mantenimiento |

## Motores y aceleración del laboratorio

- [Infernix para GB10](https://github.com/eugene-kamenev/Infernix-dgx-spark-gb10/tree/553336a0c038d017e5d98d2c9ba424fa1aa118db) para las pruebas de contexto y concurrencia. [Basalt](https://github.com/jesdga95/basalt) para Inkling. [llama-swap](https://github.com/mostlygeek/llama-swap) v282 para rotación de especialistas.
- [vLLM](https://github.com/vllm-project/vllm), [FlashInfer](https://github.com/flashinfer-ai/flashinfer), [Triton](https://github.com/triton-lang/triton), [PyTorch](https://github.com/pytorch/pytorch) y [spark-vllm-docker](https://github.com/eugr/spark-vllm-docker/tree/b81a3c22decc5be1692c8d25415c33f308d1f618) para pruebas de inferencia y aceleración. Las versiones de cada entorno se enumeran por separado en el CSV.
- [qwen4-sm121a-native](https://github.com/sunshinejnjn/qwen4-sm121a-native/tree/1d9bda103f0fe73c1bd570975689f1b736771193), [pesos nativos](https://huggingface.co/jnjn/qwen4-sm121a-native), [DFlash2](https://huggingface.co/RadixArk/Qwen4-35B-A3B-Dflash2), [VocaTrim](https://huggingface.co/jnjn/Qwen4-35B-A3B-Dflash2-NVFP4-vLLM-VocaTrim) y [Spark UC](https://huggingface.co/jnjn/Qwen4-35B-A3B-Spark-UC-NVFP4) para comparaciones. No son requisitos de la instalación base.
- Publicaciones consultadas durante el estudio de alternativas, sin atribuirles mediciones propias de V22. [Strata](https://github.com/Niko1221/Strata), [DGPP](https://github.com/HawkBearPig/dgpp), [llama.cpp-dgx](https://github.com/croll83/llama.cpp-dgx), [Qwen Flash Next](https://github.com/thadreber-web/llama.cpp-qwen38-flash-next), [Spark Arena](https://github.com/Sapid-Labs/llamacpp-spark-arena) y [TensorRT-LLM](https://github.com/NVIDIA/TensorRT-LLM).

## Memoria, herramientas e interfaz

| Proyecto | Uso real y límites |
|---|---|
| [electricsheephq/lcm-x](https://github.com/electricsheephq/lcm-x/tree/33034c2f2c5517b92fdbe0caa9a9f90b47efb8cb) | Motor de contexto hermes-lcm-x 0.30.2. Compresión, búsqueda, lectura posterior y aislamiento |
| [advanced-delegation](https://github.com/NousResearch/hermes-official-plugins/tree/9a69933f4fccbdbbf41dd4067f68acc25f0f8583), [bubblewrap](https://github.com/NousResearch/hermes-official-plugins/tree/e4bebe24b33aabd1680aec8409b6d79699b3a8d0), [mobile connector](https://github.com/NousResearch/hermes-official-plugins/tree/a0487f5302d1cab60bb62a9c9dcd6e14dda4e455) | Plugins registrados 1.2.1, 1.5.5 y 2.0.2 respectivamente. El backend [Bubblewrap](https://github.com/containers/bubblewrap) no se pudo activar bajo la política AppArmor de la prueba. Instalar el plugin no garantiza aislamiento |
| [Serena](https://github.com/oraios/serena), [MCP](https://github.com/modelcontextprotocol/python-sdk), [Superpowers](https://github.com/obra/superpowers) | Serena 2.1.0 comprobado por MCP. Siete habilidades de planificación, ejecución, subagentes, worktrees, escritura, ideación y paralelismo importadas en el laboratorio |
| [Open WebUI](https://github.com/open-webui/open-webui), [Chromium](https://chromium.googlesource.com/chromium/src/), [Playwright](https://github.com/microsoft/playwright), [DevTools Protocol](https://github.com/ChromeDevTools/devtools-protocol) | Interfaz, navegación, inspección de paneles y flujos de aprobación. Diferenciar pruebas de API de una prueba de usuario real |
| [Firecrawl](https://github.com/firecrawl/firecrawl), [SearXNG](https://github.com/searxng/searxng), [Exa](https://docs.exa.ai/), [Browserbase](https://docs.browserbase.com/) | Búsqueda y extracción. Firecrawl y SearXNG se desplegaron localmente. Los proveedores externos son opcionales y requieren configuración propia |
| [Docker](https://github.com/docker/cli), [Compose](https://github.com/docker/compose), [Redis](https://github.com/redis/redis), [RabbitMQ](https://github.com/rabbitmq/rabbitmq-server), [PostgreSQL](https://github.com/postgres/postgres) | Servicios de búsqueda, cola, caché y almacenamiento. Los seis digest de la instantánea incluyen los servicios Playwright y NUQ de Firecrawl |

## Multimedia, documentos y utilidades

- [Diffusers](https://github.com/huggingface/diffusers), [Transformers](https://github.com/huggingface/transformers), [Accelerate](https://github.com/huggingface/accelerate), [Safetensors](https://github.com/huggingface/safetensors), [Hugging Face Hub](https://github.com/huggingface/huggingface_hub) y [Pillow](https://github.com/python-pillow/Pillow) para pesos, conversión y generación.
- [Qwen-Image](https://github.com/QwenLM/Qwen-Image) y [pesos](https://huggingface.co/Qwen/Qwen-Image), [LTX-Video](https://github.com/Lightricks/LTX-Video) y [pesos](https://huggingface.co/Lightricks/LTX-Video), [Wan2.2](https://github.com/Wan-Video/Wan2.2) y [pesos TI2V](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B).
- [FFmpeg](https://github.com/FFmpeg/FFmpeg) 9.0.1, [ImageMagick](https://github.com/ImageMagick/ImageMagick/tree/4d312f4f1543faa1d941e69bc51f590eb198dbf3), [edge-tts](https://github.com/rany2/edge-tts) y [Three.js](https://github.com/mrdoob/three.js). La voz de edge-tts usa un servicio externo y no forma parte del arranque local.
- [Pandoc](https://github.com/jgm/pandoc) 3.14, [Typst](https://github.com/typst/typst) 0.15.1, [Marp CLI](https://github.com/marp-team/marp-cli) 4.5.1 y [Poppler](https://poppler.freedesktop.org/) para documentos, diapositivas y extracción.
- [Node.js](https://github.com/nodejs/node) 26.12.1, [npm](https://github.com/npm/cli) 12.2.2, [pnpm](https://github.com/pnpm/pnpm) 12.15.0 y [ripgrep](https://github.com/BurntSushi/ripgrep) 15.2.0. Son utilidades inventariadas, sin instalación automática en los perfiles de texto.

## Fuentes adicionales de pesos

Los [perfiles de ejecución](modelos.md) enlazan las revisiones fijadas para Qwen4, DeepSeek e Infernix. Para los auxiliares, estas fichas identifican la familia o el repositorio de referencia. No sustituyen la comprobación de hashes.

- [Qwen3 Embedding](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B), [Reranker](https://huggingface.co/Qwen/Qwen3-Reranker-0.6B), [Qwen3 VL](https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct), [proyector Inkling](https://huggingface.co/GetAwen/Inkling-2-Mini-mmproj-GGUF).
- [Qwen4 GGUF](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF), [UD alternativo](https://huggingface.co/SC117/Qwen4-35B-A3B-abliterated-UD-GGUF), [IQ4_XS](https://huggingface.co/benthecarman/Qwen4-35B-A3B-uncensored-GGUF), [NVFP4](https://huggingface.co/benthecarman/Qwen4-35B-A3B-uncensored-NVFP4), [Flash Next](https://huggingface.co/SC117/Qwen3.8-Flash-Next-GSQ-RCO-abliterated-GGUF), [Huihui 27B](https://huggingface.co/huihui-ai/Huihui-Qwen3.8-27B-abliterated-GGUF).

## Cómo interpretar las fuentes

El CSV agrupa paquetes por nombre, versión y origen declarado en sus metadatos. La columna GitHub puede estar vacía o identificar el proyecto padre. Los enlaces del índice no garantizan ruedas disponibles para tu plataforma. No instales todas las filas juntas. Los entornos de inferencia, creatividad y agente pueden requerir versiones incompatibles. Los hashes de contenedores son observaciones del host ARM64, no una recomendación de ejecutar imágenes sin revisar sus permisos.

AIR, los perfiles de precisión y conmutación, el supervisor, los adaptadores de herramientas, las pruebas internas y Creative Studio son componentes propios del laboratorio. No se asigna un repositorio público ficticio a componentes privados. Se han excluido proyectos que solo aparecían en listas de ideas, registros personales y orígenes sin atribución comprobable. La [licencia MIT](../LICENSE) de este clon no modifica las licencias de terceros.
