# Instalar Hermes Evolution con un agente de código

Esta guía sirve para Codex, Claude Code y otros asistentes con terminal. Trabaja desde la raíz de un clon del repositorio. Lee [instalación](docs/instalacion.md) y [fases](docs/fases.md). La meta inicial es una consulta verificable de Hermes al modelo local y una instalación reversible.

## Encargo listo para copiar

> Instala la referencia pública de Hermes Evolution en este Linux. Inspecciona primero los recursos. Elige lite, cpu o cuda según el equipo y explícame las advertencias. Conserva los servicios existentes. Ejecuta las pruebas, arranca el modelo en una sesión manejable y verifica su alias y la respuesta a 37 + 15 mediante Hermes. Si existe un segundo nodo autorizado, verifica la réplica siguiendo el túnel de la guía. Entrega la revisión, el perfil, los resultados, las incidencias, cómo arrancar de nuevo y cómo volver atrás. Distingue las extensiones del laboratorio que aún no estén implementadas.

## Secuencia de trabajo

1. Ejecuta `git rev-parse HEAD`, `git status --short`, `python3 --version` y `bash scripts/install.sh demo`. Revisa capacidad y requisitos mediante `python3 scripts/doctor.py cpu`. No escribas en un directorio con cambios de otra persona.
2. En un PC modesto usa `lite` si hay margen suficiente. Sin memoria, deja operativa la simulación y usa un servidor remoto autorizado si está disponible. Con una Spark comprueba `python3 scripts/doctor.py cuda`. Si falta el toolkit, elige CPU o instala las dependencias autorizadas. No asumas que tener driver implica tener nvcc.
3. Ejecuta `bash scripts/quickstart.sh PERFIL` sustituyendo PERFIL. Este proceso permanece abierto al terminar. Mantén su sesión y abre otra terminal para validar. Si 18231 ya está en uso, sigue el modo manual con un puerto libre. No detengas un servicio ajeno para liberar el puerto.
4. En la segunda terminal ejecuta `python3 evolution.py check --model ALIAS --ports PUERTO` y `python3 evolution.py agent "Responde solo con el resultado de 37 + 15." --model ALIAS --ports PUERTO`. Usa `evolution-lite` para lite y `evolution-4b` para cpu o cuda. Espera 52. Distingue respuesta válida, error operativo y fallo de exactitud. La evaluación directa sale con código 3 ante discrepancias.
5. Con un segundo nodo autorizado, prueba ambos motores por separado, luego la ruta alternativa. No envíes dos veces una petición con efectos. Si solo tienes un equipo, indica que la réplica entre nodos quedó sin validar.
6. Ejecuta `python3 scripts/results.py` para comprobar los agregados históricos. Si se pide comparar calidad, ejecuta `python3 benchmark.py --model ALIAS --ports PUERTO` y conserva el resumen. No mezcles la prueba pública con el banco histórico.
7. Si algo falla, revisa la [tabla de diagnóstico](docs/instalacion.md#diagnóstico-y-retirada). Reintenta la etapa afectada y anota causa y corrección. No alteres hashes ni respuestas esperadas para conseguir que una prueba pase.

## Límites de la referencia

El clon público no contiene el despliegue privado de AIR, los servicios de producción ni las credenciales. Mantén el perfil aislado y los puertos en loopback. Las extensiones de las fases 4 a 8 requieren implementación y aceptación separadas. No actives herramientas con efectos ni servicios externos por defecto. No subas `.runtime`, archivos de configuración locales, registros de conversación ni pesos.

## Antes de entregar cambios de código

Ejecuta `bash scripts/install.sh demo`, `python3 scripts/results.py` y `git diff --check`. Valida cada script de shell con `bash -n`. Si cambias la plantilla o el enrutamiento, repite la prueba real y documenta cualquier regresión. Al comunicar resultados distingue simulaciones, mediciones y supuestos.

## Opciones adicionales

Consulta [servicios y cálculo asistido](docs/servicios.md) para instalar el motor y la API con systemd de usuario, verificar el reinicio y comparar el 4B con y sin cálculo. Usa el modo gestionado solo si se desea persistencia. Conserva los resultados de ambos modos por separado.
