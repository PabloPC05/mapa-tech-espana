# Seguimiento local de hackathones

Abre `prototipo/Abrir-en-Safari.command` para ejecutar la web y el rastreador en el Mac. Usa el puerto 8753 de la interfaz local si está disponible. Si ya hay otro servidor, el lanzador imprime la URL alternativa. El actualizador, tanto manual como lanzado por el servidor, usa un bloqueo de archivo para evitar ciclos simultáneos. Al cerrar el proceso deja de rastrear. No se han creado tareas del sistema ni desplegado servidores externos.

## Archivos

- `datos/agenda.sqlite3` queda fuera de la carpeta servida. La tabla `events` guarda cada registro, estado, intervalo de fechas, próxima consulta, fecha de comprobación y errores. La tabla `history` conserva revisiones cuando cambia el contenido. `seeds` guarda el último registro editorial aplicado y `jobs` el último rastreo general.
- `prototipo/fuentes/hackathons.json` contiene fuentes localizadas y revisadas manualmente. El identificador permanece estable cuando se anuncia la fecha de una edición en seguimiento. Si cambia un registro editorial, se vuelve a aplicar en el ciclo siguiente.
- `prototipo/agenda.json` contiene la vista pública generada de forma atómica. La lista activa excluye eventos pasados, aplazados y cancelados. El bloque `cancelled` mantiene las fichas de cancelaciones y aplazamientos con su estado y fecha original. El cambio de día se determina con la zona de Madrid. La hora de consulta está en UTC. `checkedAt` indica una descarga correcta de la fuente, que puede no haber proporcionado información nueva.
- `prototipo/fuentes/informe.json` registra páginas sin coincidencias y errores del último recorrido de descubrimiento. El rastreo permite únicamente consultas públicas y no garantiza cobertura completa.

## Frecuencias y limitaciones

El lanzador comprueba el trabajo pendiente cada cinco minutos y vuelve a consultar hackathones sin fecha cada media hora. Los confirmados se consultan cada tres horas. En caso de fallo mantiene los datos y reintenta a los 10, 20, 40 minutos y así sucesivamente hasta seis horas. Cada doce horas se revisan también los demás tipos de eventos y se intenta una exploración general de fuentes y nuevos eventos. Los estilos continúan usando su caché. Los tiempos se cuentan desde el final de una consulta y pueden alargarse cuando el ordenador está suspendido o la red no responde.

Las fechas previstas se presentan por separado en `expected`. Las confirmadas requieren fechas estructuradas, un intervalo de texto inequívoco en páginas admitidas o una revisión editorial. En las fichas anteriores sin próxima fecha se conserva el historial sin extrapolar fechas anuales. Una ficha sin ciudad no recibe coordenadas. Las fuentes que dependen de JavaScript o cambian su estructura pueden necesitar intervención manual.

El extractor utiliza el campo `sponsor` del evento en JSON-LD y las categorías explícitas del sitio de HackAsturIAs. La [API pública de HackUDC](https://api.hackudc.com/api/public/sponsors) distingue colaboradores y patrocinadores mediante el campo `kind`. Los proveedores de infraestructura se registran aparte. Una lista vacía significa que no hay patrocinadores verificados. Los logos sin contexto no se interpretan como patrocinio.

## Comprobaciones

Ejecuta `.venv/bin/python -m unittest discover -s prototipo/fuentes` para las pruebas sin red. Para aplicar cambios editoriales usa `.venv/bin/python prototipo/fuentes/actualizar.py --seed`. Para ejecutar solo las tareas vencidas usa `--tick`. Para solicitar una exploración general ejecuta el mismo programa sin argumentos. El bloqueo de archivo serializa las ejecuciones manuales y programadas.

## Consultar eventos

La vista SQLite `event_details` unifica datos de organizadores, capítulos GDG e índices. Las fechas concretas se conservan en formato ISO. Los textos provisionales van en `expected`, `opens_note` o `closes_note`. Un valor nulo indica que falta información. Solo `venue_point` representa una sede localizada. `city_point` sirve de referencia cuando falta esa precisión.

```sql
SELECT name, city, venue, address, postal_code, start, end,
       registration_status, registration_opens, registration_closes, registration_url, event_url
FROM event_details
WHERE state IN ('confirmed','pending')
ORDER BY start IS NULL, start;
```

El historial alimenta Novedades. La fecha corresponde al momento en que el rastreador detectó una incorporación o un cambio en fechas, inscripción, lugar o patrocinio. Las consultas idénticas no generan noticias. El primer arranque en otro equipo conserva la última novedad publicada en la instantánea. El historial anterior completo permanece en la base original.

Las páginas de GDG se leen como datos públicos de la página sin ejecutar JavaScript. El horario del evento y las fechas de venta se extraen por separado. Los plazos de entradas pueden coincidir con la publicación y el fin del encuentro si el organizador utiliza los valores por defecto. La referencia de Celonis SL se contrastó con [CartoCiudad](https://www.cartociudad.es/geocoder/api/geocoder/candidates?q=Plaza%20de%20Manuel%20G%C3%B3mez%20Moreno%202%20Madrid). La ficha de HackUPC conserva la [guía histórica](https://guides.hackupc.com/guide/hacker/) y el patrocinio de 2026 en un bloque propio.

## Integridad y seguimiento

Cada fuente guarda en `sources` la cuenta observada, última ejecución correcta, ETag si se recibió y fallos consecutivos. `source_events` conserva la relación con los eventos y su primera ausencia. El catálogo paginado requiere una nueva lectura completa tras tres días de ausencia antes de ocultar una sesión. Los índices parciales y rotativos nunca dan de baja por ausencia. Los errores y las caídas de más de cinco registros a cero se anotan en el informe. Los errores de una fuente no impiden importar las demás.

La versión editorial de referencia se guarda por separado en `prototipo/fuentes/editorial-baseline.json`. Se compara recursivamente con los archivos locales al importar la base, manteniendo el enriquecimiento ya observado en los campos no editados. `manifest.json` se actualiza al final. El navegador comprueba cada minuto las huellas SHA-256 de agenda, paletas y marcas, y conserva la última versión coherente si una descarga falla.

Para ejecutar el prototipo en un entorno de pruebas persistente, el comando programable es `.venv/bin/python prototipo/fuentes/actualizar.py --tick`. Requiere un único directorio persistente para `datos/` y la carpeta de la web. El ciclo decide cuándo corresponde el recorrido completo y `--full` permite solicitarlo explícitamente. No hay automatización remota activada.

### Extracción opcional de fechas

Si se configura `OSIX_OLLAMA_MODEL`, el rastreador puede pedir a una instancia local en el puerto 11434 una cita de una página pública sin fecha estructurada. Exige una cita literal con el nombre del evento y valida días, mes y año en números o intervalos en español e inglés. Guarda el hash del texto visible para no repetir consultas idénticas. Sin modelo configurado se usan los extractores deterministas.

## Agenda y comprobaciones

El actualizador genera las páginas de `agenda/`, sus fichas y ciudades, `robots.txt` y `sitemap.xml` desde el catálogo local. Las URL canónicas usan `http://127.0.0.1:8753/` de forma predeterminada. Se pueden regenerar con `OSIX_PUBLIC_URL` y `--seed`. OAI-SearchBot queda permitido. GPTBot se controla por separado y requiere `OSIX_GPTBOT=allow` para permitirlo. El procedimiento de verificación está en [MEDICIONES.md](MEDICIONES.md).

La caché de validadores HTTP se guarda en `datos/http-cache/`. Si el servidor devuelve 304 se utiliza el cuerpo asociado a esa URL. Un 304 incoherente obliga a reintentar sin validador. En robots.txt se tratan los 4xx salvo 429 como ausencia de reglas. Los errores 429 y 5xx suspenden la consulta. Cada página sigue sujeta a sus propios permisos. Las incidencias parciales y el recuento de descartes de los conectores quedan en `informe.json`. La variable opcional `OSIX_ALERT_HOOK` acepta la ruta de un ejecutable local. Cuando aparecen alertas o cambia el conjunto, recibe la lista JSON por entrada estándar. Si falla se reintentará. No hay destinatario configurado.
