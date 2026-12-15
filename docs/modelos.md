# Modelos, formatos y motores

[Inicio](../README.md) · [Instalación](instalacion.md) · [Evaluación](evaluacion.md)

Inventario del 15 de diciembre de 2026. **Referencia** significa que hay un procedimiento en este clon. **Servicio** identifica un destino del laboratorio. **Ensayo** registra una ejecución concreta. **Inventario** indica que se localizaron archivos o una ficha, sin asumir que funcionan con el binario público. El nombre del modelo, el formato de pesos y el motor de inferencia se registran por separado.

## Texto, razonamiento y programación

| Modelo | Pesos y motor | Papel y evidencia |
|---|---|---|
| Qwen3.5 4B | Q4_K_M GGUF, llama.cpp | Referencia CPU o CUDA y restauración en frío. También hay UD-Q4_K_XL en el inventario |
| Qwen4 35B A3B Uncensored | AD-Q4_K_M en dos fragmentos, llama.cpp con MTP en el laboratorio | Servicio principal de 1.048.576 tokens configurados y alternativa de 262.144. Descarga opcional verificable más abajo |
| Qwen4 35B A3B | UD-Q4_K_XL y variante abliterated UD | Inventario de versiones anteriores y alternativas. No mezclar sus tablas o proyectores |
| Qwen4 35B A3B FastQ RHT16 | NVFP4 con tabla de n-gramas, Infernix | Ensayos de contexto largo y concurrencia. Los pesos difieren del principal |
| DeepSeek V4.1 Flash 1214 Base | GSQ-RCO IQ2_XXS, llama.cpp con RPC | Ensayo distribuido de texto, siete archivos y contexto de 8192 |
| DeepSeek V4.1 Flash 1214 Uncensored | GSQ-RCO IQ2_XXS, llama.cpp con RPC | Segundo perfil bajo demanda, probado por separado. Sin proyector de visión |
| Inkling 2 Mini | NVFP4, Basalt | Servicio auxiliar de baja latencia. Evaluar por separado límites de salida y JSON |
| GLM 5.3 Flash | Q2_K_S GGUF, llama.cpp en dos nodos | Ensayo de análisis técnico. Con un límite insuficiente terminó sin respuesta visible. Validar contenido final |
| Cyber-Tiel Coder 35B A3B | MTP UD-Q4_K_XL GGUF | Ensayo de programación. El archivo anuncia internamente Huihui Ornith 1.5 35B A3B, arquitectura qwen35moe. No se verificó otra identidad |
| Huihui Qwen3.8 27B | GGUF | Especialista del grupo de carga bajo demanda |
| Qwen3.8 Flash Next | GSQ-RCO IQ3_S | Inventario de razonamiento, sin promoción automática |

También se estudiaron Qwen4 IQ4_XS, DFlash2, NVFP4 base, Spark UC, versiones para vLLM y VocaTrim. Son alternativas de representación o aceleración. Un borrador MTP o DFlash necesita pesos y motor compatibles. Instalar todas las variantes a la vez no forma parte del procedimiento.

## Recuperación, visión y medios

| Modelo | Trabajo | Criterio de aceptación |
|---|---|---|
| Qwen3 Embedding 0.6B | Vectores para recuperación | Un dato sembrado aparece entre los candidatos de su sesión |
| Qwen3 Reranker 0.6B Q8_0 | Ordenar candidatos | La evidencia correcta precede a un distractor similar |
| Qwen3 VL 4B Instruct | Análisis de imágenes con proyector compatible | Leer una marca sintética y rechazar un archivo ilegible |
| Qwen-Image | Imagen | PNG de 256 × 256 verificado |
| LTX-Video | Vídeo corto | Nueve fotogramas decodificados en la prueba del laboratorio |
| Wan2.2 TI2V 5B | Texto o imagen a vídeo | Nueve fotogramas decodificados y liberación de la reserva |

Los motores multimedia se ensayaron por turnos. Las comprobaciones de archivo miden integridad y capacidad de recuperación del servicio, no calidad artística.

## Reproducir la selección de pesos

### Perfil opcional Qwen4 de 35B

> [!WARNING]
> En una Spark se comprobó la carga con CUDA y se obtuvo 1/4 en respuesta libre con la configuración manual. Mantenlo como experimento. El perfil de precisión del laboratorio aplica tratamiento adicional.

Con el servidor pequeño detenido, suficiente memoria y unos 38 GB de descarga, puedes usar los dos fragmentos originales. Verifica las condiciones del [repositorio del modelo](https://huggingface.co/AtomicChat/Qwen4-35B-A3B-Uncensored-GGUF/tree/95e7771c7eddf10c46201b6f425bf03d353b175c). El primer archivo cambió en una revisión posterior aunque conservó el nombre. [Los dos hashes](../data/qwen4.sha256) identifican la versión ensayada.

```bash
bash scripts/install.sh cuda
bash scripts/qwen4.sh
GGUF=.runtime/models/qwen4/Qwen4-35B-A3B-Uncensored-AD-Q4_K_M-00001-of-00002.gguf \
ALIAS=evolution-35b CTX=65536 bash scripts/serve.sh cuda
```

En otra terminal, ejecuta `python3 evolution.py check --model evolution-35b` y `python3 evolution.py eval --model evolution-35b`. Esto arranca una sola GPU con 65.536 tokens. El perfil distribuido y MTP se validan aparte. Si falla la verificación de una descarga parcial, aparta el archivo afectado antes de reintentar.

### Perfiles avanzados

| Ensayo | Revisión y configuración |
|---|---|
| Infernix | [Código 553336a](https://github.com/eugene-kamenev/Infernix-dgx-spark-gb10/tree/553336a0c038d017e5d98d2c9ba424fa1aa118db) y [pesos con tabla a3907a2](https://huggingface.co/eugene-kamenev/Qwen4-35B-A3B-NVFP4-FastQ-RHT16-Infernix/tree/a3907a25a16b38ba82c20ee1e9513c54e7789285). Conservar juntos modelo y tabla. Para la serie V22 usar contexto 32768, capacidad KV 131072, MTP y las combinaciones de [evaluación](evaluacion.md) |
| DeepSeek | [Base b2a70d8](https://huggingface.co/AtomicChat/DeepSeek-V4.1-Flash-1214-GSQ-RCO-GGUF/tree/b2a70d8f89091a067b597504f0c937904c83813a/IQ2_XXS) y [Uncensored e16033b](https://huggingface.co/AtomicChat/DeepSeek-V4.1-Flash-1214-Uncensored-GSQ-RCO-GGUF/tree/e16033bb865f15aa492b7ab4a8d97c23ed5d88a3). La variante base suma 248.991.542.784 bytes en disco. Reparto por capas 1 a 1, lectura bajo demanda, una secuencia y razonamiento desactivado. Hace falta un motor con soporte de arquitectura y RPC |
| Otros pesos | [GLM](https://huggingface.co/ggml-org/GLM-5.3-Flash-GGUF), [Inkling](https://huggingface.co/nathaninline/Inkling-2-Mini-NVFP4-Basalt) y [Cyber-Tiel](https://huggingface.co/peculiar-ragdoll/Cyber-Tiel-Coder-35B-A3B-GGUF-MTP). Estas referencias identifican origen, sin garantizar la misma revisión de archivos |

Para registrar un candidato, anota repositorio, revisión, lista de archivos con SHA-256, licencia, arquitectura detectada, motor y commit, plantilla, límites, capacidades y pruebas superadas. Un alias sirve para el sondeo de salud, pero no identifica inequívocamente los pesos.
