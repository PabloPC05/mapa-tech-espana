# AGENTS.md

Guía rápida para agentes de código trabajando en `mapa-tech-espana` (OSIX Action).

## Estado actual
- El catálogo estudiantil v2 está implementado en desarrollo con Python, SQLite y publicación estática. Ver `SPEC.md`, `SEGUIMIENTO.md` y `OPERACION-OSIX.md`.
- Las pruebas y la migración local están autorizadas. No activar servicios externos ni desplegar infraestructura sin autorización expresa.
- Ejecutar `.venv/bin/python -m unittest discover -s prototipo/fuentes` y `.venv/bin/python prototipo/fuentes/auditar.py`. Para simulaciones usar bases y árboles públicos temporales.

## Principios del proyecto
- **Identidad visual:** estrictamente alineada con OSIX (monocromo blanco/negro de alto contraste, tokens de `OSIX-Tech/landing`, tipografía `Plus Jakarta Sans` + mono, transiciones sobrias sin *spring/bounce*).
- **Estética del mapa:** fusión de **Tinta/Xilografía (Stamen Toner)** + **mapa de GTA V** (limpio, geométrico, *blips* de alto contraste, zoom semántico).
- **Rigor de datos:** el filtro LLM nunca inventa entidades ni coordenadas; traduce a filtros deterministas y/o rankea sobre registros existentes con fuente trazable.
- **Sin relleno:** código y documentación directos, verificables y sin adornos innecesarios.
