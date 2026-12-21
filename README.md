# mapa-tech-espana

Mapa web interactivo del ecosistema tecnológico español para **OSIX Action** (la rama comunitaria de [OSIX Tech](https://osix.tech/), Santiago de Compostela).

**Estado: especificación inicial v0.1 (2026-12-21). Sin código de aplicación aún.** Documento base para continuar el diseño técnico y la implementación en local.

## Qué construimos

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
