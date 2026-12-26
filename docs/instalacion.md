# De un clon limpio a dos motores

[Inicio](../README.md) · [Guía para agentes](../AGENTS.md) · [Fases del laboratorio](fases.md)

La primera meta es obtener **52** por medio de Hermes desde un modelo local. Después se añade una réplica y se comprueba la selección de destino. Puedes empezar sin GPU. La aplicación de referencia está pensada para Linux y un usuario sin privilegios.

## 0. Comprueba el entorno

| Componente | Referencia y propósito |
|---|---|
| Sistema | Linux ARM64 probado en GB10. x86-64 queda por validar. Bash, Git, curl, sha256sum y Python 3.11 o superior para el lanzador |
| Compilación | CMake, GCC/G++, make, pkg-config, cabeceras OpenSSL. CUDA requiere además nvcc y driver compatibles |
| Python de Hermes | [uv](https://docs.astral.sh/uv/getting-started/installation/) prepara Python 3.14.9. La prueba usó uv 0.13.12. El bloqueo de dependencias de este commit exige 3.14 |
| Capacidad orientativa | Reservar 16 GiB de RAM y 20 GiB de disco para empezar. Dejar más espacio para compilación CUDA y dos procesos en el mismo equipo |
| Red | Acceso de salida para clonar, instalar paquetes y descargar el modelo. Solo se escucha en 127.0.0.1. El primer arranque puede tardar varios minutos |

Desde la raíz del clon ejecuta estas comprobaciones. En Debian o Ubuntu, los paquetes de compilación habituales son `build-essential cmake pkg-config libssl-dev git curl python3`. El instalador no usa sudo.

```bash
python3 --version
uv --version
cmake --version
g++ --version
df -h .
free -h
bash scripts/install.sh demo
```

La última orden ejecuta las pruebas locales sin modelo y simula la selección de la réplica. Debe mostrar `OK` y `SIMULACIÓN OK`. La prueba sin modelo solo necesita Bash y Python una vez clonado el repositorio.

## Elegir hardware y evitar sorpresas

```bash
python3 scripts/doctor.py lite
```

El diagnóstico no descarga archivos. Admite también `cpu`, `cuda` y `35b`. Imprime memoria disponible, espacio libre y programas ausentes. Los valores son márgenes de planificación para una instalación nueva. Tener RAM suficiente no garantiza que el modelo quepa en una GPU dedicada. Los avisos de capacidad son informativos y la instalación continúa si se ejecutó el arranque rápido.

| Perfil | Margen libre orientativo RAM / disco | Uso |
|---|---|---|
| demo | Sin pesos | Verificar Python y selección de ruta |
| lite | 5 / 10 GiB | [Qwen3.5 2B Q4_K_M](https://huggingface.co/unsloth/Qwen3.5-2B-GGUF/tree/f6d5376be1edb4d416d56da11e5397a961aca8ae), 1,28 GB de descarga, compilación y ejecución con dos hilos por defecto |
| cpu | 12 / 20 GiB | 4B, sin CUDA. Baja JOBS y THREADS si el equipo también se usa para otras tareas |
| cuda | 12 / 20 GiB más VRAM suficiente en una tarjeta dedicada | 4B. En Spark los recursos de CPU y GPU usan la misma memoria |
| 35b | 48 / 65 GiB como referencia para memoria unificada | Opción avanzada. En equipos con VRAM insuficiente conserva el 4B |

### PC pequeño

```bash
bash scripts/quickstart.sh lite
```

Desde otra terminal ejecuta `python3 evolution.py agent "¿Cuánto son 37 más 15?" --model evolution-lite`. Para arrancar de nuevo sin recompilar usa `THREADS=2 ALIAS=evolution-lite GGUF=.runtime/models/Qwen3.5-2B-Q4_K_M.gguf bash scripts/serve.sh cpu`.

> [!CAUTION]
> La prueba del servidor 2B con 5 GiB de límite y cuota de dos CPU en ARM64 obtuvo 2/4 y una respuesta de agente correcta. Una cuota no reproduce un portátil x86. El modelo de 0,8B se descartó al truncar una respuesta. El perfil lite permite continuar tras discrepancias de calidad, con aviso explícito. No lo uses para automatizar acciones sin revisar la respuesta.

Con menos recursos, instala solo el agente con `bash scripts/install.sh agent` y lleva el motor a una Spark por el túnel de la sección de dos nodos. En ese caso limita el cliente a `--ports 18232` y selecciona el alias correspondiente. En Windows o macOS utiliza un host Linux si quieres seguir exactamente este procedimiento. No se verificaron rutas nativas para esos sistemas.

## 1. Arranque completo

Elige una sola orden. Para CUDA, verifica primero que tanto `nvidia-smi` como `nvcc --version` funcionan en la máquina que compilará.

```bash
bash scripts/quickstart.sh cpu
```

```bash
JOBS=4 bash scripts/quickstart.sh cuda
```

El proceso necesita el puerto 18231 libre. Se detiene ante un error. Al terminar deja el servidor en primer plano hasta Ctrl+C. El registro queda en `.runtime/server.log`. Si quieres conservar el servidor después de cerrar la terminal usa un gestor de sesiones local. No se instalan servicios globales.

**Aceptación**. Busca la verificación SHA-256, una ruta a 18231, cuatro líneas de resultados, `4/4` y la respuesta `52` del agente. El modelo puede variar. Inspecciona la respuesta aunque el proceso termine con código cero. El perfil de referencia es de texto, sin herramientas ni memoria entre turnos. Los cuatro casos prueban inferencia directa. La última pregunta usa la biblioteca de Hermes.

## 2. Qué hace cada paso

Si ya completaste el arranque rápido, salta a la sección 3. Para diagnosticar un fallo o continuar con los archivos existentes, ejecuta las etapas por separado.

```bash
bash scripts/install.sh agent
bash scripts/install.sh cpu
bash scripts/model.sh
bash scripts/serve.sh cpu
```

| Artefacto | Versión fijada | Ubicación |
|---|---|---|
| [Hermes Agent v0.23.6](https://github.com/NousResearch/hermes-agent/tree/a6d60eda2aa6d0bf59189a79647ca8e35600a141) | `a6d60eda2aa6d0bf59189a79647ca8e35600a141`, uv sync --frozen | `.runtime/agent` |
| [llama.cpp b12977](https://github.com/ggml-org/llama.cpp/tree/1579b02545274244eb159d204218d8dfab37baf0) | `1579b02545274244eb159d204218d8dfab37baf0` | `.runtime/llama`, binarios en `.runtime/cpu` o `.runtime/cuda` |
| [Qwen3.5 4B de Unsloth](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/tree/e87f176479d0855a907a41277aca2f8ee7a09523) | Q4_K_M, 2.740.937.888 bytes. [Hash completo y revisión](../scripts/model.sh) | `.runtime/models` |
| Perfil de texto | HOME y HERMES_HOME aislados del usuario en el subproceso | `.runtime/profile-text` |

La referencia reserva 65.536 tokens en una sola secuencia. Hermes en esta revisión rechaza ventanas inferiores a 64.000. Un servidor sano con 16.384 puede pasar la prueba directa y fallar al crear el agente. Para cambiar el tamaño usa `CTX` al arrancar manualmente y verifica el contexto **por secuencia**. Un GGUF alternativo necesita una plantilla compatible y capacidad suficiente.

## 3. Comprueba cada capa

Desde otra terminal en la raíz del clon, con el servidor activo, ejecuta en orden.

```bash
curl -fsS http://127.0.0.1:18231/health
python3 evolution.py check --ports 18231
python3 evolution.py ask "Calcula 37 + 15. Devuelve únicamente el número."
python3 evolution.py eval
python3 evolution.py agent "Responde solo con el resultado de 37 + 15."
```

`check` comprueba salud e identidad publicada. `ask` llama al modelo. `agent` crea un agente de texto en un proceso aislado y rechaza herramientas inesperadas. El wrapper no cambia de motor a mitad de una petición. La biblioteca de Hermes puede reintentar peticiones propias. No introduzcas secretos en los argumentos ni en los registros.

Para exigir al menos 64.000 tokens por secuencia y una plaza libre, usa `python3 evolution.py check --ports 18231 --min-context 64000 --require-idle`. La [guía de capacidad y GPU](capacidad.md) incluye el recuento con la plantilla de chat y las condiciones para usar una réplica.

## Dos nodos

1. En B clona la misma revisión. Ejecuta las etapas de compilación, descarga y servicio de la sección 2. Puedes omitir la instalación del agente. El puerto de B también será 18231.
2. En A conserva su motor local. En una segunda terminal reemplaza el destino por tu alias SSH y mantén abierto el túnel. Comprueba la identidad del host antes de aceptarla.

```bash
export SPARK_B=mi-segunda-spark
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18232:127.0.0.1:18231 "$SPARK_B"
```

3. En A comprueba cada motor por separado. La última orden usa un puerto vacío como primer candidato. Verifica antes que 18233 esté libre. Así puedes probar el cambio sin interrumpir el principal.

```bash
python3 evolution.py check --ports 18231
python3 evolution.py check --ports 18232
python3 evolution.py agent "Responde solo con el resultado de 37 + 15." --ports 18233 18232
```

Debe elegir 18232 y responder 52. Para ensayar en una sola máquina con memoria disponible abre otra terminal y usa `PORT=18232 bash scripts/serve.sh cpu` en lugar del túnel. Para el ensayo de pérdida detén únicamente el servidor de pruebas A con Ctrl+C. Ejecuta `python3 evolution.py check`, reinicia A y repite. Espera 18232 y después 18231.

**Esta topología replica pesos**. Cada servidor aloja una copia completa. Para distribuir un único modelo pesado entre dos GPU se necesita otra topología, descrita en la [arquitectura](arquitectura.md). El túnel no agrega memoria.

## Diagnóstico y retirada

| Síntoma | Acción y verificación |
|---|---|
| Puerto ocupado | Comprueba `ss -ltn`. Conserva el proceso existente y usa el modo manual con `PORT=18235` y `--ports 18235` |
| Fallo de compilación o memoria | Reduce `JOBS=2`, revisa espacio, compilador y toolkit. Si falla CUDA prueba CPU y registra por separado el resultado |
| SHA incorrecto | No cargues el GGUF. Aparta el archivo en otra carpeta y repite la descarga desde la revisión fijada |
| Checkout distinto o modificado | Conserva los cambios aparte. Usa otro clon para recrear la revisión exacta |
| 503 al arrancar | Espera a que termine la carga. Inspecciona `tail -n 40 .runtime/server.log` y repite `check` |
| Alias distinto | Comprueba `curl -fsS http://127.0.0.1:18231/v1/models`. Usa el mismo `ALIAS` del servidor con `--model` en el cliente |
| Inferencia correcta y agente fallido | Confirma tamaño de contexto, perfil, plantilla, revisión de Hermes y errores del servidor. Prueba el GGUF fijado antes de cambiar parámetros |
| Menos de cuatro aciertos | Repite los casos de [evolution.py](../evolution.py) con `ask`. Registra la salida y el modelo, sin rebajar el criterio de exactitud |

Para revertir, cierra con Ctrl+C las terminales del servidor y del túnel. Comprueba que sus puertos se cerraron. Con los procesos detenidos puedes apartar `.runtime` con `mv .runtime ".runtime-prev-$(date +%s)"`. Conserva esa carpeta en privado. Para restaurarla, devuelve su nombre y ubicación originales con el destino vacío. uv puede conservar descargas en su caché. Los entornos Python compilados no son portables entre arquitecturas.

## Opciones adicionales

Consulta [servicios y cálculo asistido](servicios.md) para instalar el motor y la API con systemd de usuario, verificar el reinicio y comparar el 4B con y sin cálculo. Usa el modo gestionado solo si se desea persistencia. Conserva los resultados de ambos modos por separado.
