# mapa-tech-espana

Mapa web interactivo del ecosistema tecnológico español para **OSIX Action** (la rama comunitaria de [OSIX Tech](https://osix.tech/), Santiago de Compostela).

## Prototipo local

Ejecuta `python3 prototipo/fuentes/servidor.py --no-open` y abre la URL que imprime la terminal. En macOS también puedes abrir `prototipo/Abrir-en-Safari.command`. Necesitas Python 3.10 o posterior, curl y conexión para cargar las teselas, MapLibre y las fuentes de eventos.

La primera ejecución crea `datos/agenda.sqlite3` a partir de la agenda incluida. El historial posterior queda en tu equipo. El servidor escucha en la interfaz local y ejecuta el rastreador hasta que lo cierres. El prototipo no envía correos.

- [Seguimiento y modelo de datos](SEGUIMIENTO.md)
- [Cobertura y atribuciones](FUENTES.md)
- [Especificación inicial](SPEC.md)

Ejecuta `python3 -m unittest discover -s prototipo/fuentes` para probar la extracción y la persistencia sin red.

## Alcance previsto en la especificación

Un directorio cartográfico web en dos vistas principales:

1. **Eventos y organizaciones tech** de España (comunidades, asociaciones, hackathones, conferencias, meetups).
2. **Empresas tech** de España (startups, empresas de producto, consultoras de ingeniería/IA, centros de I+D).

Con tres condiciones irrenunciables:

- **Estéticamente diferencial**, alineado con el sistema visual monocromo en blanco y negro de OSIX: mezcla de **tinta/grabado de alto contraste (Toner / Xilografía)** con la claridad funcional y el código visual del **mapa de GTA V**.
- **Autocompletable / autoactualizable**, mediante pipelines periódicos de ingesta y enriquecimiento + altas comunitarias verificadas.
- **El más completo de España**, con cobertura real en todas las provincias y archipiélagos y filtrado doble (**determinista + LLM**).

## Documentos

- [`SPEC.md`](SPEC.md): especificación completa de producto, estética, arquitectura cartográfica, ingesta y filtrado.
- [`AGENTS.md`](AGENTS.md): contexto rápido y reglas de trabajo para agentes de código al abrir el repo en local.
