# mapa-tech-espana

Mapa web interactivo del ecosistema tecnológico español para **OSIX Action** (la rama comunitaria de [OSIX Tech](https://osix.tech/), Santiago de Compostela).

## Prototipo local

Con Python 3.10 o posterior, curl 7.84 o posterior y Cairo disponible, ejecuta desde la raíz del proyecto

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python prototipo/fuentes/servidor.py --no-open
```

Abre la URL que imprime la terminal. En macOS también puedes abrir `prototipo/Abrir-en-Safari.command`. El mapa y las fuentes de eventos necesitan conexión. Los filtros se combinan con «o» y actúan sobre la vista actual. «Todos» restablece las categorías y «Limpiar» borra también la consulta.

La primera ejecución crea `datos/agenda.sqlite3` a partir de la agenda incluida. El historial posterior queda en tu equipo. El servidor escucha en la interfaz local y ejecuta el rastreador hasta que lo cierres. El prototipo no envía correos.

- [Seguimiento y modelo de datos](SEGUIMIENTO.md)
- [Cobertura y atribuciones](FUENTES.md)
- [Especificación inicial](SPEC.md)

Ejecuta `.venv/bin/python -m unittest discover -s prototipo/fuentes` para probar la extracción y la persistencia sin red.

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
