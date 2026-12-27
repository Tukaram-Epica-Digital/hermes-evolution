# Hermes Evolution Community

La distribución MIT usa el instalador del proyecto. Desde la raíz del clon ejecuta
`python3 edition.py demo` para probar sin pesos o `python3 edition.py lite`
para instalar y arrancar en Linux. También admite `cpu` y `cuda`.
Consulta los [requisitos](docs/instalacion.md) y el [alcance](docs/fases.md).

## Instalaciones privadas existentes

El mismo programa permite comprobar motores compatibles con llama.cpp.
Guarda este ejemplo fuera del clon, en un directorio con permisos 700,
con el archivo a 600. Sustituye el modelo por el identificador de tu servidor.

```json
{"version":1,"engines":[{"url":"http://127.0.0.1:18231","model":"evolution-lite"}],"resources":[]}
```

Ejecuta `python3 edition.py check --private ~/.config/hermes-local/profile.json`.
Usa solo servidores de confianza. Se consulta la salud y el modelo anunciado.
En resources puedes indicar rutas absolutas locales cuya existencia se comprueba
sin leer el contenido. El perfil no se carga automáticamente. Este control no
instala servicios ni migra conversaciones. Mantén credenciales, datos y copias
de seguridad fuera de Git.
