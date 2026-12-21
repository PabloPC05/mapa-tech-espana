# mapa-tech-espana

Directorio de **OSIX Action** para descubrir eventos, organizaciones y startups del ecosistema estudiantil en España. Incluye mapa, calendario, buscador y propuestas por URL con revisión.

## Prototipo local

Con Python 3.10 o posterior, curl 7.84 o posterior y Cairo disponible, ejecuta desde la raíz del proyecto

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python prototipo/fuentes/servidor.py --no-open
```

Abre la URL que imprime la terminal. En macOS también puedes abrir `prototipo/Abrir-en-Safari.command`. El mapa y las fuentes de eventos necesitan conexión. Los filtros se combinan con «o» y actúan sobre la vista actual. «Todos» restablece las categorías y «Limpiar» borra también la consulta.

La primera ejecución crea `datos/agenda.sqlite3` y revisa las fuentes estudiantiles. El historial y los borradores permanecen en el equipo. El servidor escucha en la interfaz local y ejecuta el rastreador hasta que lo cierres. El correo requiere configuración explícita.

## Comprobaciones

```sh
.venv/bin/python -m unittest discover -s prototipo/fuentes
.venv/bin/python prototipo/fuentes/auditar.py
```

## Documentos y prototipos

- [Especificación del catálogo estudiantil](SPEC.md)
- [Cobertura y atribuciones](FUENTES.md)
- [Mediciones](MEDICIONES.md)
- [Operación y copias de seguridad](OPERACION-OSIX.md)
- [Comparativa de los cuatro mapas experimentales](prototipo/mapas/vistas/comparativa.jpg). Abre `/mapas/comparar.html` desde el servidor local para probarlos.
- [Propuesta histórica de exploración por zona](PROPUESTA.md)
- [Guía de trabajo](AGENTS.md)
