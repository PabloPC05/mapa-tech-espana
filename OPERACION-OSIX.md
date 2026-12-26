# Operación del catálogo estudiantil v2

## Preparación

Instalar Python 3.12, curl, Cairo y SQLite con JSON y `RETURNING` (3.35 o posterior). Desde la raíz, crear el entorno virtual e instalar `requirements-ci.txt`. Conservar `datos/` en disco persistente y con permisos 0700. Mantener el árbol público v2 de referencia. En una instalación sin base previa, el primer rastreo lee el censo completo de directorios y publica al terminar. Si entonces faltan más del 30 % de las fichas del catálogo de referencia y el censo nuevo no lo supera, se conserva el catálogo anterior hasta ocho días. La primera sustitución del ámbito anterior requiere una migración revisada.

```sh
.venv/bin/python -m unittest discover -s prototipo/fuentes
.venv/bin/python prototipo/fuentes/auditar.py
```

GitHub Actions tiene estas comprobaciones en PR y en push a main con permisos de lectura. No despliega. Para un recorrido manual usar `.venv/bin/python prototipo/fuentes/actualizar.py --full` y revisar [el informe y los plazos](SEGUIMIENTO.md). El rastreo real consulta fuentes públicas y puede modificar la base y el árbol publicado.

Para ensayar en local, ejecutar `.venv/bin/python prototipo/fuentes/simulacion.py`. En un árbol temporal, con DNS, HTTP y reloj simulados, recorre 730 ciclos de 12 horas y compara el catálogo y los avisos con la web. Exige corregir las fechas en 24 horas desde que vuelven a ser legibles y leer los canales recuperados en un máximo de siete días. Los casos adicionales comprueban la retirada de fecha, la cancelación tras aplazamiento y la rotación de 72 canales en 48 horas. La suite incluye 12 días y cortes de proceso. Usar `--volumen` para medir por mes SQLite, las 14 copias y la caché con 77 grupos y 240 lecturas de detalle diarias. Repetir con `--volumen --sin-retencion` para comparar sin poda de SQLite. Ningún ensayo usa la base de trabajo ni envía avisos reales.

## Frecuencia y límites de rastreo

Mantener el temporizador persistente de media hora para publicar, reparar y recibir altas. El trabajador programa **seis rastreos al día**, cada cuatro horas, con dos minutos de margen para la dispersión de systemd. Antes eran dos. Las instalaciones sin directorios, agregadores, agendas ni noticias mantienen el intervalo de 12 h. `--full` fuerza una pasada respetando las fechas de cada cola. El siguiente tick tras un fallo global reintenta a partir de media hora.

| Vía | Objetivo | Programación |
|---|---|---|
| Índices de agenda y noticias | 24 h | 12 h si cambian, 16 h si se repiten |
| Convocatorias publicadas | 24 h | Se reservan lecturas antes de los descartes. Revisión a las 16 h y margen para reintentos |
| Nuevos artículos | Ciclo siguiente al descubrimiento | Se añade una plaza por enlace descubierto. La aparición en la web puede preceder a su detección en el índice |
| Canales verificados | 24 h | 12 h en régimen normal. Una caída prolongada espacia los intentos hasta siete días |
| Directorios de asociaciones | 7 días | Cada seis días. Las fichas de colectivos individuales con cita propia siguen un circuito aparte |
| Comunidades locales | 7 días para el índice y las candidatas, 24 h para las agendas verificadas | Hasta cuatro webs y tres documentos por web, más el índice vencido y el CSV ante una posible baja. Máximo de 12 s |
| Comunidades de redes | 24 h para convocatorias, 7 días para índices de capítulos | Se comparte el índice GDG con campus. Hasta siete fichas y tres detalles por ciclo, además de índices vencidos. Máximo de 30 s dentro de los diez minutos |
| Portadas | 30 días | Cada 29 días se vuelven a buscar canales y centros |

El cupo divide el censo entre los turnos del intervalo de lectura, reservando dos turnos de margen y redondeando hacia arriba. Hay mínimos para colas pequeñas y plazas adicionales para reintentos y altas. A igualdad de prioridad se alternan universidades, agrupando alias y subdominios. Los intentos fallidos no renuevan la fecha de éxito. Los plazos miden el servicio que se intenta dar y no garantizan la disponibilidad de terceros.

Hasta 16 lectores intercalan dominios con una petición en curso por host, robots y espera de cortesía en cada salto. Se revalida con ETag o Last-Modified si el servidor permite conservar la respuesta. Un descarte de noticia o agenda que conserva su huella no vuelve a pasar por extracción. La escritura sigue el orden de selección con una sola conexión. Las pistas de canales pendientes quedan en `channel_pending` con su canal de origen. Se eliminan si deja de estar autorizado.

El rastreo reparte diez minutos entre los grupos y cede el sobrante a los siguientes. Consultar `rastreo.segundos` y `rastreo.aplazados` en el informe privado. Lo que quedó sin turno sigue pendiente. La plantilla del servicio limita todo el proceso a 15 minutos, incluidas las operaciones de cierre y publicación. Un corte duro puede dejar la publicación a medias hasta el siguiente tick. El cambio de plantilla requiere actualizar el servicio cuando se autorice. No se ha instalado ni activado nada.

### Comunidades de ciudad

Se publican de forma predeterminada. Para ocultarlas y retirar también su agenda y avisos, definir `OSIX_COMUNIDADES=0` en el entorno del trabajador y volver a publicar. Quitar el ajuste para recuperar las que sigan vigentes. El ajuste conserva el rastreo y las pruebas privadas. Sin convocatoria vigente ni registro válido, la retirada se aplica al cumplir doce meses sin encuentros. El registro de Community Builders se comprueba cada seis días y su revisión caduca a los dieciocho meses. Véanse [las reglas y la medición del lector local](prototipo/fuentes/comunidades-locales.md). Una sede universitaria nunca establece dependencia del centro.

Consultar `rastreo.segundos.comunidades`, `monitored` y `community_pages` para distinguir fallos, espera de turno y capítulos que ya no reciben enlaces del índice. Las redes acreditan la actividad con datos públicos fechados. La clase por sí sola en una propuesta manual no permite activarla. Véase [la medición y los límites por red](MEDICIONES.md#comunidades-de-ciudad).

### Actividad del directorio

El estado se recalcula al publicar con el día de Madrid. Consultar `organizations.last_activity_at`, `activity` y la evidencia del grupo. La participación en Formula Student o Eurobot se comprueba por la edición anual. El curso de un censo va de septiembre a agosto. Las demás pruebas de presencia en directorio caducan a los 18 meses. Para revisar una convocatoria excluida, comparar el título y el documento de `evidence` con `convocatoria.social`. `OSIX_ESCOLAR=1` solo cambia el ámbito educativo.

En el turno de canales se consulta como máximo una cuenta de organización de GitHub cada cuatro horas, con siete días entre intentos por perfil. Solo se leen [eventos públicos de la organización](https://docs.github.com/en/rest/activity/events#list-public-organization-events) en un canal verificado y exclusivo. La primera página de 30 entradas puede no contener cambios antiguos. Un `PushEvent` público sobre una rama de un repositorio propio acredita el día de publicación de código. Se conserva el enlace al commit y una proyección sin actores ni mensajes. La respuesta completa se descarta sin caché. Los fallos quedan en `monitored` con `kind='github_activity'`. Se respeta el límite de la [sección H de las condiciones de GitHub](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service#h-api-terms), que advierte de «Abuse or excessively frequent requests to GitHub via the API». No se usa token.

Para validar filtros, portada y mapa sin navegador, ejecutar `node pruebas/actividad.cjs`. Pasar como argumento la ruta de un índice temporal de organizaciones para medir 200 filtrados. La prueba mide JavaScript en memoria y excluye la maquetación.

### Vigilancia

`python prototipo/fuentes/cobertura.py datos/agenda.sqlite3` lee la base sin modificarla. La columna de horas muestra la lectura correcta más antigua de la vía. El informe de salud incluye `universidades[].frescura` con extremos de edad, objetivo y recuentos de fuentes sin leer, atrasadas o sin resultados. Una vía parcial tiene fuentes pendientes. Una vacía carece de resultados acreditados. Se separan índices, portadas y convocatorias para que una página reciente no oculte otras vencidas.

`incidenciasUniversidades` agrupa los nombres por problema. El hook usa una clave estable por vía y motivo hasta la recuperación. Se avisa de retrasos, de fuentes aún sin lectura después del plazo inicial y de tres lecturas vacías tras haber dado resultados. En directorios cuentan colectivos verificados y en índices se cuentan enlaces candidatos. El detalle de un error persistente se consulta en `monitored` o en la cola correspondiente.

Ejecutar `python prototipo/fuentes/simulacion.py --carga` para ensayar 540 ciclos de cuatro horas. Se sustituyen el reloj y el transporte HTTP, se ejecutan los selectores y adaptadores con SQLite temporal y se comprueba la integridad. La prueba anual anterior conserva su paso de 12 h para comparar regresiones. La retención protege fichas activas, revisiones y pruebas. Los límites de tamaño medidos para colas y huellas temporales no imponen una cuota al historial editorial.

## Migración, copias y recuperación

Antes de intervenir, detener los escritores, conservar el árbol publicado y respaldar SQLite mediante su API de copia. Para una instalación anterior al ámbito estudiantil ejecutar `.venv/bin/python prototipo/fuentes/migrar.py` y revisar el ensayo y los recuentos. Solo tras aprobar la transición usar `--apply`. La conversión de una base antigua crea una copia `datos/agenda-v0-*.sqlite3`. La aplicación del cambio de ámbito crea además `datos/before-student-*.sqlite3`.

Las instalaciones v2 conservan `PRAGMA user_version=2`. Al inicializar las tablas auxiliares, `student.setup` migra en transacción la clave de `monitored` de URL a URL y adaptador, conservando el estado existente. Las observaciones que el esquema antiguo sobrescribió no son recuperables. La migración de la cola identifica duplicados y conserva sus decisiones. Ambas operaciones admiten repetición.

El trabajador hace una copia consistente por día UTC en `datos/backups/` y conserva 14. Mantener también respaldo externo. Ensayar la restauración a un archivo nuevo con la API de SQLite. Comprobar `PRAGMA integrity_check` igual a `ok`, `PRAGMA foreign_key_check` sin filas, versión, IDs y recuentos. Para revertir, conservar primero la base y diarios actuales y restaurar juntos código, base y árbol público compatibles con los procesos detenidos.

Un bloqueo de publicación se registra en el informe, conserva la versión previa ante una caída o auditoría fallida y se reevalúa en cada tick. Revisar la colección y los IDs indicados, recuperar las fichas o aportar la evidencia que falte mediante el adaptador y repetir el recorrido. No borrar la base de comparación. Los archivos son normales y se sustituyen de forma atómica uno a uno. La aplicación lee los JSON versionados de `manifest.json`, que se sustituye al final. Tras una interrupción puede haber páginas HTML, sitemap o JSON planos de distintas revisiones hasta que el siguiente tick complete la escritura, incluso sin rastreo.

La poda semanal conserva todas las revisiones, las pruebas activas y al menos una prueba equivalente por campo, fuente y revisión archivada. A los 90 días elimina visitas antiguas, duplicados históricos y altas resueltas que ya tienen instantánea. A los 180 días compacta las respuestas del modelo conservando claves y errores. La caché HTTP conserva hasta 14 días y 256 MiB. Una convocatoria sin fecha deja de mostrarse al terminar el mes previsto explícito o, sin él, tras 180 días en seguimiento. Una organización estudiantil sin fecha de actividad ni presencia acreditada en directorio durante 18 meses queda pendiente de reverificación y sigue visible.

## Revisión local

El formulario y `.venv/bin/python prototipo/fuentes/submit.py https://example.org/ --kind organization` admiten `auto`, `organization`, `event` y `startup`. El HTTP encola la descarga. La CLI de alta procesa hasta 100 solicitudes. Se admiten cinco altas pendientes por dominio (incluida la cuarentena, con y sin `www.`) y 100 por descargar en total. Se conservan los primeros 18 000 caracteres del texto limpio de cada alta y su hash. Proteger el acceso al usuario de sistema y a la base. El responsable indicado es una declaración del operador local.

```sh
.venv/bin/python prototipo/fuentes/revision.py listar --texto
.venv/bin/python prototipo/fuentes/revision.py ver "$TICKET"
.venv/bin/python prototipo/fuentes/revision.py rechazar "$TICKET" --responsable "$REVISOR" --motivo "$MOTIVO"
.venv/bin/python prototipo/fuentes/revision.py aprobar "$TICKET" --responsable "$REVISOR" --motivo "$MOTIVO" \
  --tipo event --nombre "$NOMBRE" --cita "$CITA_ESTUDIANTIL" --ciudad "$CIUDAD" --fechas "$CITA_FECHAS"
```

`listar --texto` prioriza fichas afectadas y conflictos concretos. Presenta las citas con su procedencia y comandos de cierre. Definir `REVISOR` y `MOTIVO` en la terminal y completar las variables de los campos que falten antes de copiar el comando elegido. Leer las citas de un enlace, una versión anterior o el modelo como pistas de revisión. Sin `--texto`, la salida sigue siendo JSON.

Usar el identificador completo de `listar` (prefijos `alta:`, `cola:` o `revision:`). Contrastar el original, la identidad y los criterios de [SPEC](SPEC.md) antes de aprobar. El nombre y la cita deben ser literales. Para una organización aportar `--clase` y, si constan, `--universidad` y `--ciudad`. Para una startup son obligatorios `--universidad`, `--programa`, `--etapa` y `--cita-etapa`. La etapa debe ser `proyecto`, `pre-seed` o `constituida`. La aprobación vuelve a descargar la fuente, exige una verificación del adaptador y guarda la fuente aprobada en SQLite. El próximo ciclo publica si supera los controles. Un error de fuente se cierra al recuperarse la lectura. Un cambio de sesión (`changed_session`) admite rechazo motivado y se resuelve al volver a verificar o archivar la ficha. Solo el adaptador puede aplicar el cambio. Una suspensión agrupa las sesiones afectadas en un caso hasta que todas se resuelvan. Las propuestas abiertas caducan a los 90 días. Las decisiones permanecen en `decisions`, salvo las caducidades y recuperaciones automáticas de la cola interna, que se purgan tras 180 días.

### Altas y confirmaciones tras un proxy

Inicializar la base antes de aceptar peticiones. Si falta, el servidor devuelve 503 sin crearla. `/api/submit` y `/api/confirm` comparten un máximo de ocho peticiones por IP en 60 segundos por proceso. Por defecto se usa la IP de conexión y se ignora `X-Forwarded-For`.

Si hay un proxy inverso, restringir el acceso al proceso HTTP a ese proxy y declarar solo sus IP exactas en `OSIX_TRUSTED_PROXIES` (por ejemplo `127.0.0.1,::1` para un proxy local). Configurar el proxy para **sobrescribir** `X-Forwarded-For` con una única IP de cliente comprobada. En nginx conectado directamente al cliente se usa `proxy_set_header X-Forwarded-For $remote_addr;`. Una cabecera ausente, repetida, inválida o con varias IP desde un proxy declarado da 400. Si hay varios procesos, aplicar también el límite global en el proxy.

## Servicios opcionales

- Las plantillas de [ops](ops/) suponen el usuario `osix`, el repositorio en `/srv/osix-action` y un archivo privado opcional `/etc/osix-action.env`. Ajustar rutas, preparar permisos y definir `OSIX_PUBLIC_URL` con el origen HTTPS. El temporizador persistente solicita un tick cada media hora con hasta un minuto de margen aleatorio. El servicio puede arrancar sin red y tiene un límite de 15 minutos. Tras autorización, instalar las unidades y habilitar solo el temporizador. Evitar el bucle simultáneo de `servidor.py`.
- Solo exponer recursos públicos. Excluir `fuentes/`, `datos/`, credenciales e informes. Los POST de contacto, alta y confirmación requieren un proceso adicional. El servidor de desarrollo se limita al equipo local.
- `OSIX_HEARTBEAT_URL` recibe un GET HTTPS tras publicar si el último recorrido fue completo. `OSIX_ALERT_HOOK` es la ruta de un ejecutable que recibe la lista JSON de incidencias por entrada estándar. Si falla, `errorAviso` registra el tipo de error y se reintenta mientras persistan avisos. Sin configuración no hay envíos.
- Sin proveedor configurado se usan reglas y caché. Para Ollama local definir `OSIX_OLLAMA_MODEL`. Para chat completions definir `OSIX_LLM_URL`, `OSIX_LLM_KEY` y `OSIX_LLM_MODEL`. Autorizar antes el envío de texto público. Los límites de consultas nuevas son `OSIX_LLM_DAILY_LIMIT` (12 por día UTC) y `OSIX_LLM_CYCLE_LIMIT` (4 por ejecución del trabajador). El trabajador procesa las altas externas después del rastreo. Dentro de esos límites pueden consumir una consulta por tanda y dos al día como máximo, sin superar la mitad del cupo diario. La caché incluye errores y respuestas vacías por tarea y texto limpio. El resultado solo genera propuestas.
- En `startup_contacts(startup_id,email,authorized_at)` registrar únicamente contactos autorizados. Para reconfirmar a los seis meses se requiere `OSIX_SEND_CONFIRMATIONS=1` y SMTP. El plazo de 30 días empieza al aceptar SMTP la invitación. La confirmación requiere POST. Solo se conserva el hash del token. Los errores no detienen la publicación.
- Para SMTP definir `OSIX_SMTP_HOST`, `OSIX_SMTP_FROM`, `OSIX_SMTP_PORT` (465 usa TLS directo, 587 usa STARTTLS) y, si procede, `OSIX_SMTP_USER` y `OSIX_SMTP_PASSWORD`. El formulario de contacto local envía a `action@osix.tech`. Sin configurar devuelve 503. Permite el mismo puerto de localhost o 127.0.0.1 y el origen exacto de `OSIX_PUBLIC_URL`. El límite de 10 segundos se comparte por IP de conexión. Un fallo SMTP libera la reserva.
