# Servicios locales y cálculo asistido

[Inicio](../README.md) · [Requisitos](instalacion.md) · [Pruebas](evaluacion.md)

## Instalar y retirar

Elige este modo si quieres que el motor vuelva a arrancar al iniciar sesión y que se recupere de una caída. Requiere Linux con systemd de usuario, systemd-analyze, Python 3.11 o superior en /usr/bin/python3 y un clon en una ruta sin espacios. Cierra primero tu arranque interactivo con Ctrl+C. Elige un solo perfil. En un PC modesto sustituye cuda por lite y comprueba la memoria disponible antes de dejar un motor residente.

```bash
bash scripts/install.sh managed cuda
bash scripts/install.sh managed check
```

El instalador comprueba recursos y puertos, prepara el agente, compila el motor y verifica los pesos. Crea dos unidades de usuario independientes por clon. El motor usa 127.0.0.1 en el puerto 18231 y la API de texto usa el 18239. La prueba directa del agente debe dar 52. La comprobación de la API espera también 52 y devuelve código 3 si falla la exactitud. El modo lite puede equivocarse incluso en una suma. El comando check comprueba los dos servicios y la API con el motor principal disponible.

Para permitir una réplica, prepara antes el [túnel a la segunda máquina](instalacion.md#dos-nodos) y añade EVOLUTION_REPLICA=1 delante del comando de instalación. El segundo motor debe anunciar el mismo alias en el puerto local 18232. La API elige un motor disponible antes del envío. No reenvía solicitudes tras una desconexión. Mantén el túnel tú mismo.

```bash
systemctl --user list-units 'evolution-*'
bash scripts/install.sh managed remove
```

Si falla la instalación, revisa el diario de la unidad con journalctl --user -u NOMBRE y ejecuta remove antes de reinstalar. Retira los servicios antes de mover el clon. Se conservan pesos, token y sesiones. Para borrar las sesiones y renovar la clave, retira primero las unidades y aparta el directorio .runtime/gateway en un lugar privado. El arranque depende del gestor de usuario. El instalador no cambia la política de inicio de sesión del sistema.

## Probar la memoria

El agente de la línea de comandos sigue aislado. La memoria opcional pertenece a la API de texto. Sin las dos cabeceras de sesión, la API procesa el mensaje sin guardar turnos en SQLite.

```bash
python3 - <<'PY'
import json, pathlib, urllib.request as http
token = pathlib.Path(".runtime/gateway/token").read_text().strip()
client = http.build_opener(http.ProxyHandler({}))
for key, text in [("uno", "Recuerda el código AZUL-73."), ("dos", "¿Qué código te di?")]:
    body = dict(model="evolution-4b", messages=[dict(role="user", content=text)])
    headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json",
               "X-Session": "prueba", "Idempotency-Key": key}
    req = http.Request("http://127.0.0.1:18239/v1/chat/completions", json.dumps(body).encode(), headers)
    with client.open(req, timeout=240) as r:
        print(json.load(r)["choices"][0]["message"]["content"])
PY
```

En lite usa evolution-lite. Cada sesión acepta un mensaje de usuario por turno. Usa una clave nueva por turno. Repetir una clave devuelve la respuesta guardada y cambiar el cuerpo con la misma clave devuelve HTTP 409. Solo se recuerdan respuestas confirmadas. La API añade hasta seis turnos anteriores y conserva el historial completo en disco sin cifrar. Usa solo datos de prueba. El token compartido permite acceder a las sesiones conocidas. No publiques el puerto ni los archivos. Este servicio procesa una petición a la vez, sin streaming ni herramientas. El motor local sigue accesible directamente para otros procesos del equipo.

En una Spark GB10 con CUDA se probaron la instalación sobre dependencias ya descargadas, el rechazo sin token, el reinicio automático tras terminar el proceso de la API, la recuperación de una respuesta guardada y la retirada. Quedan por validar el modo gestionado en x86-64 y la recuperación tras apagar el equipo completo. La selección básica y SQLite cubren parte de las [fases avanzadas](fases.md). AIR completo, LCM-X y los motores multimedia siguen fuera de este instalador.

## Comparar el cálculo asistido

Con el motor 4B activo, en modo interactivo o gestionado, ejecuta desde la raíz del clon lo siguiente.

```bash
python3 assisted.py 'Calcula el total de 8 artículos a 13 euros con 5 euros de envío.'
python3 benchmark.py
python3 benchmark.py --assisted
```

El primer ejemplo debería devolver 109. El modelo elige los operandos y una operación de una lista cerrada. Python calcula el resultado sin ejecutar código generado. Si la operación es text, responde el propio modelo. Una salida inválida cuenta como fallo.

| Qwen3.5 4B Q4_K_M en GB10 CUDA | Aciertos | Mediana | p95 |
|---|---:|---:|---:|
| Respuesta libre | 48/100 | 105 ms | 952 ms |
| JSON y cálculo asistido | 100/100 | 402 ms | 448 ms |

Una pasada de cada modo sobre los mismos 100 ejercicios públicos. Hubo 20 multiplicaciones con suma, 20 selecciones por posición, 20 sumas de progresiones y 40 respuestas de texto. El diseño de las herramientas tuvo en cuenta las familias de este banco. También cambiaron las instrucciones y el límite de salida. El resultado mide el sistema completo en tareas conocidas, sin entrenar el modelo. Para estimar la calidad en tu aplicación utiliza preguntas nuevas y conserva también la medición sin ayuda.
