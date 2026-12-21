# AGENTS.md

Guía rápida para agentes de código trabajando en `mapa-tech-espana` (OSIX Action).

## Estado actual
- Este repositorio contiene solo la especificación inicial (`SPEC.md`).
- No generar código de producción ni desplegar infraestructura hasta cerrar las decisiones abiertas de la sección 7 de `SPEC.md` con Pablo.

## Principios del proyecto
- **Identidad visual:** estrictamente alineada con OSIX (monocromo blanco/negro de alto contraste, tokens de `OSIX-Tech/landing`, tipografía `Plus Jakarta Sans` + mono, transiciones sobrias sin *spring/bounce*).
- **Estética del mapa:** fusión de **Tinta/Xilografía (Stamen Toner)** + **mapa de GTA V** (limpio, geométrico, *blips* de alto contraste, zoom semántico).
- **Rigor de datos:** el filtro LLM nunca inventa entidades ni coordenadas; traduce a filtros deterministas y/o rankea sobre registros existentes con fuente trazable.
- **Sin relleno:** código y documentación directos, verificables y sin adornos innecesarios.
