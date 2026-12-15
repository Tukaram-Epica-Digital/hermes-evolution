# Anatomía de una solicitud

[Inicio](../README.md) · [Instalación](instalacion.md) · [Catálogo](modelos.md) · [Fases](fases.md)

## Lo que ejecuta este clon

```mermaid
flowchart LR
    Q[Consulta] --> V{Salud y alias}
    V -->|Primero disponible| A[Motor local]
    V -->|Alternativa previa al envío| B[Réplica por túnel SSH]
    A --> R[Respuesta]
    B --> R
```

[El lanzador](../evolution.py) prueba los puertos en orden, comprueba `GET /health` y busca el alias exacto en `GET /v1/models`. Elige el primer destino válido antes de entregar texto. Si ninguno responde, termina con error. No redistribuye una petición ya enviada.

- **ask** envía una petición de chat sin streaming directamente al servidor. **eval** repite esa operación con cuatro ejemplos sintéticos.
- **agent** inicia [AIAgent](../scripts/agent.py) con el intérprete de la revisión fijada. Su directorio de trabajo y perfil son locales al clon. No se cargan herramientas, contexto del proyecto ni memoria de sesiones anteriores en esta ruta.
- **demo** sustituye los sondeos por respuestas en memoria. Comprueba el mecanismo de selección incluso sin GPU.

## Arquitectura ampliada de las dos Sparks

El siguiente diagrama describe el laboratorio. Las flechas muestran dependencias lógicas. La configuración de un perfil experimental no cambia por sí sola el destino habitual del Gateway.

```mermaid
flowchart TD
    UI[Open WebUI o cliente] --> GW[Gateway de Hermes]
    GW --> S[Sesión y autorizaciones]
    S --> M[LCM-X y recuperación de contexto]
    M --> AIR[AIR · enrutador adaptativo]
    AIR --> R[Registro y presupuesto de contexto]
    R --> P[Planificador y reserva temporal]
    P --> A[Spark A · modelo principal]
    P --> B[Spark B · modelo alternativo]
    P --> AUX[Visión, embeddings y clasificación]
    P --> C[Creative Studio]
    A -. reparto por capas RPC .-> B
    GW --> T[Herramientas autorizadas]
    T --> K[Tablero, dependencias y resultados]
    K --> GW
    W[Supervisor] -. comprueba salud .-> A
    W -. comprueba salud .-> B
    W -. revisa reservas .-> K
```

### Dónde se decide cada cosa

| Componente | Entrada y responsabilidad | Si falla |
|---|---|---|
| Gateway | Asocia usuario, sesión, turno y alcance de herramientas. Mantiene el resultado de cada aprobación | Rechaza una autorización caducada o ajena a la sesión |
| Memoria | Recupera fragmentos citados y conserva la relación entre resúmenes y mensajes originales | Informa de información ausente. Prueba otra sesión para detectar mezclas |
| AIR | Clasifica texto, código, visión o herramientas. Filtra por capacidades, identidad, contexto verificado y disponibilidad | Si el destino no cabe, busca otro antes de generar o rechaza indicando el límite |
| Planificador | Reserva el nodo o el par, comprueba memoria libre y admite trabajo compatible | Libera reservas vencidas y evita que dos cargas exclusivas usen las mismas GPU |
| Motor | Aplica la plantilla, tokeniza y genera. Puede usar un borrador MTP para proponer varios tokens | Registra salida truncada y coste. Distingue rechazo de entrada de desconexión a mitad de respuesta |
| Tablero y supervisor | Persisten tarea, intento, vencimiento de reserva y último efecto confirmado | Reanudan desde el último punto comprobable y rechazan una finalización tardía |
| Creative Studio | Serializa cargas pesadas, verifica los archivos con FFmpeg y devuelve los recursos | Recupera primero los motores y después los auxiliares |

### Ejemplo de decisión

Un usuario pide comparar dos facturas ya leídas. El Gateway vincula el turno a su sesión. La memoria recupera las dos referencias. La plantilla incluye campos y herramientas permitidas. AIR suma los tokens de mensajes, memoria, plantilla y herramientas más las reservas de razonamiento y salida. Si el total es 310.000, la ruta de 262.144 queda descartada aunque esté libre. Antes de seleccionar la de 1.048.576 se comprueba su capacidad efectiva y salud. Una petición de pago requeriría su propia autorización. Una referencia recuperada nunca concede permisos.

### Topologías y costes

| Topología | Caso adecuado | Coste que medir |
|---|---|---|
| Un modelo en una GPU | Peticiones que caben localmente | Tiempo al primer token y generación sostenida |
| Dos réplicas | Trabajos independientes o selección ante caída previa al envío | Memoria duplicada, espera y p95 por cliente |
| Un modelo dividido entre ambas GPU | Pesos o contexto que exceden la capacidad de un nodo | Tráfico entre capas y pérdida del motor si cae el segundo nodo |
| Ventana exclusiva | DeepSeek grande o generación multimedia | Carga en frío, indisponibilidad de otras rutas y restauración |

El principal Qwen4 de laboratorio usa reparto 3 a 1 y el candidato reside en B. Pueden competir por memoria. Una réplica independiente capaz de sobrevivir a la pérdida de B debe caber por completo en A. El caso público de dos motores independientes se diseñó para poner a prueba esa diferencia.

### Cómo implementar la continuidad

Persistir una clave estable por operación, el identificador de sesión, dependencias, número de intento, vencimiento, huella de entrada y referencia al resultado. Antes de ejecutar un efecto, consultar si la misma clave ya tiene confirmación. Registrar la evidencia de forma duradera antes de liberar dependencias. Si falla la comunicación después de enviar el efecto, consultar su estado en el destino. Un efecto externo sin estado consultable se deja para conciliación. No se puede prometer ejecución exactamente una vez solo con un archivo local.

En V21 se probó la muerte de un trabajador después de escribir un resultado. La recuperación de ese caso no prueba una caída eléctrica de todo el nodo. En V22 se corrigió una espera circular al restaurar los servicios, liberando la reserva exclusiva antes de arrancar el auxiliar que la esperaba.
