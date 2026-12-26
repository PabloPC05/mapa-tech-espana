# OSIX Action · Ecosistema estudiantil en España

**Catálogo estudiantil v2 · 21 de diciembre de 2026.** Diseño aprobado y migración aplicada en desarrollo. Las secciones de diseño describen también los criterios objetivo. Consultar [MEDICIONES.md](MEDICIONES.md) para la cobertura comprobada y [OPERACION-OSIX.md](OPERACION-OSIX.md) para las tareas de servidor pendientes.

## 1. Qué entra en el catálogo

OSIX Action permite descubrir qué organizan los estudiantes y las comunidades tecnológicas locales, a qué grupos unirse y qué proyectos han creado. La unidad de cobertura es el municipio, en toda España, incluidas las islas, Ceuta y Melilla. Se medirá la cobertura observada por entidad, municipio, provincia y territorio. Una zona vacía significa «sin registros verificados».

Se propone un único ámbito público `student`. Se detiene la ingesta generalista y se conserva el historial privado de los registros anteriores. La pertenencia al catálogo exige vínculo con España y una prueba positiva del criterio correspondiente.

| Entidad | Criterio de publicación | Evidencia insuficiente |
|---|---|---|
| Organización estudiantil | Colectivo liderado por estudiantes o capítulo estudiantil acreditado en un centro español. Incluye asociaciones, delegaciones, clubes de emprendimiento, GDG on Campus, IEEE Student Branches y equipos de Formula Student, robótica y CTF. | Patrocinador, universidad o departamento por sí solos. |
| Comunidad tecnológica | Grupo de un municipio español con encuentros presenciales o mixtos de tecnología, ciencia, creación digital o emprendimiento. Se acredita con actividad propia en 12 meses o convocatoria futura verificada, o por registro activo de Community Builders revisado en 12 meses (tech-meetup, hacklab, collaborative-group o mutual-aid). La revisión no es una actividad. Sin otra prueba, se retira al superar 18 meses desde la revisión o tras dos lecturas completas que confirmen inactividad, fusión o desaparición. | Empresa, academia, administración, coworking, red comercial, promoción de criptomonedas o inversión, wikiproyecto sin encuentros, grupo solo en línea o itinerante sin municipio único. |
| Evento | Convocatoria en España organizada por un colectivo estudiantil **o** dirigida explícitamente a estudiantes, **o** cuya web declare un ambiente o público estudiantil o universitario, aunque admita a más personas. Una convocatoria estudiantil online necesita vinculación expresa con España. De las comunidades locales entran únicamente los encuentros propios abiertos y presenciales en España. | Celebrarse en un campus, ofrecer un descuento estudiantil o admitir a cualquiera. |
| Startup | Proyecto nacido en una universidad española, programa de emprendimiento universitario español o hackathon elegible, con al menos una persona fundadora acreditada como estudiante o graduada en los 24 meses anteriores al nacimiento del proyecto. | Aparecer en una incubadora, ganar un premio o tener una persona mentora universitaria sin acreditar el vínculo fundador. |

Las comunidades y sus eventos llevan `kind="Comunidad tecnológica"`. La comunidad tiene `university=null` aunque una universidad preste el local. `OSIX_COMUNIDADES=0` oculta ambos en la publicación. Los capítulos universitarios mantienen el criterio estudiantil.

La agenda incluye FP y público mixto con participación estudiantil explícita. Quedan fuera las quedadas exclusivamente sociales, incluidas cenas, verbenas y networking sin contenido. Si el título o la descripción acreditan una charla, taller, proyecto o reto, se conserva el encuentro. La actividad propia sigue contando al llegar la fecha aunque la cita no salga en la agenda. Se limpian los caracteres de formato invisibles en la salida y se conserva la cita original.

Una universidad puede documentar una asociación. Un taller institucional solo entra por la vía de público estudiantil explícito. Se registra por separado quién organiza, quién patrocina y quién cede la sede. Las condiciones de origen de una startup se evalúan al nacer el proyecto. El seguimiento posterior mide si sigue activa. Si se desconoce el mes de graduación y el intervalo es ambiguo, se pide revisión.

**Casos de control.** [Captura a Bandeira](https://capturaabandeira.es/) tiene una [convocatoria dirigida a estudiantes](https://es.linkedin.com/posts/mart%C3%ADn-gonz%C3%A1lez-dios_captura-a-bandeira-v2-evento-ctf-activity-7538538889855045632-dtzE). La migración debe revisar el año inferido de su fecha antes de publicarla en el calendario. [Exponential en Santiago](https://luma.com/8guec93e) necesita prueba del vínculo estudiantil. Impacthon y Vixía pasan el mismo control. Los anuncios y noticias se vinculan a registros elegibles. La fecha de publicación de una noticia nunca sustituye a la de celebración.

## 2. Descubrimiento y seguimiento por zona

La entrada territorial propuesta es «Tu zona». Al elegir un territorio se abre una página que responde a tres preguntas: qué viene, quién lo organiza y dónde enterarse de la siguiente convocatoria. El mapa se abre desde esa página con los mismos filtros y sirve para situar sedes y explorar distancias.

- **Elegir el territorio.** Todas las comunidades, provincias y ciudades autónomas tienen una página compartible. Cuando hay actividad localizada, el selector permite afinar por municipio o barrio. Por ejemplo, quien consulta Galicia puede quedarse en la vista autonómica o elegir A Coruña. En Madrid puede bajar hasta un distrito si hay registros con esa precisión. Si faltan resultados, se indica la cobertura conocida y se ofrece ampliar el ámbito con un clic.
- **Qué viene.** Agenda por fecha con meetups, convocatorias y encuentros puntuales. Cada entrada enlaza el anuncio original e identifica al colectivo anfitrión y a los ponentes cuando figuren en la fuente.
- **A quién seguir.** Cada comunidad local tiene una ficha con su ámbito, próxima cita conocida y enlaces directos a los canales donde anuncia actividad (red social, calendario, Meetup o web oficial). Cada capítulo territorial conserva sus propios canales. Para cada grupo se comprueba su vínculo estudiantil.
- **Quién tiene más movimiento.** Ordenar por número de encuentros distintos celebrados y documentados en los últimos 90 días. Mostrar el recuento, el periodo y los encuentros que lo justifican. Un mismo meetup anunciado en tres redes cuenta una vez. La clasificación refleja la actividad recogida por la web.
- **Qué ha aparecido.** Dar visibilidad propia a colectivos recién incorporados, aunque aún tengan pocas citas. Mostrar «Nueva en el directorio» con la fecha de alta y reservar «Recién creada» para organizaciones cuya fundación tenga fuente y fecha.
- **Cómo volver.** La URL conserva la zona elegida. Desde ella se pueden consultar novedades y seguir directamente los canales oficiales sin dejar un correo. La newsletter es una opción adicional para recibir el resumen del mismo territorio.

- **Qué se está creando.** Proyectos filtrables por universidad, programa, hackathon y etapa. Un proyecto puede existir sin domicilio público.

## 3. Dirección artística y sistema visual

### Concepto: Tinta / Xilografía (Toner) × Mapa de GTA V × Identidad OSIX

1. **Tinta y grabado de alto contraste (Stamen Toner / xilografía):**
   - Dicotomía radical negro tinta (`#000000`) y papel blanco (`#ffffff`) con grises mínimos para jerarquía secundaria.
   - Masas de agua con alto contraste (negro sólido o trama grabada/achurada en zoom nacional) para recortar la silueta de la península y las islas al instante.
   - Textura sutil opcional de grano/grabado en agua o relieve, sin penalizar legibilidad ni rendimiento a 60 fps.
2. **Mapa de GTA V (claridad táctica en blanco y negro):**
   - Niveles de zoom limpios: de lejos, silueta y grandes arterias. Al acercar, entramado viario nítido en contraste blanco/negro/gris plano y manzanas simplificadas sin ruido de POIs comerciales irrelevantes.
   - Marcadores tipo *blip* vectorial geométrico: formas simples diferenciables por categoría (círculo, cuadrado, rombo, triángulo, cruz) con relleno sólido y contorno grueso invertido (`stroke` blanco sobre negro o negro sobre blanco) para leerse sobre cualquier calle.
   - Zoom fluido, foco al seleccionar una ficha y leyenda lateral plegable.
3. **Tokens de diseño oficiales de OSIX (`OSIX-Tech/landing`):**
   - Paleta base: `--ink: #000000`, `--ink-2: #1a1a1a`, `--paper: #ffffff`, `--surface: #f5f5f4`, `--muted: #5c5c5c`, `--muted-on-ink: #a3a3a3`, `--line: rgba(0, 0, 0, 0.1)`, `--line-strong: rgba(0, 0, 0, 0.22)`, `--line-on-ink: rgba(255, 255, 255, 0.14)`.
   - Tipografía: **Plus Jakarta Sans** para UI y títulos + **monoespaciada** para coordenadas, contadores, fechas y etiquetas técnicas.
   - Movimiento (reglas OSIX): micro-interacciones `150–250 ms` (`--t-fast: 180ms`), transiciones `300–400 ms` (`--t: 320ms`), curva `--ease-out: cubic-bezier(0.16, 1, 0.3, 1)`, sin *spring* ni *bounce*, animar solo `transform` y `opacity`, respetando `prefers-reduced-motion`.
   - Interfaz clara y mapa nocturno fijo.

---

## 4. Arquitectura cartográfica (web interactiva)

- **Motor recomendado:** **MapLibre GL JS** sobre *vector tiles* abiertos (OpenFreeMap / Protomaps PMTiles en CDN) con un `style.json` a medida que materializa la estética Toner/Xilografía + GTA V desde vista nacional hasta nivel de calle a 60 fps.
- **Asimetría de densidad (Madrid / Barcelona vs. resto):** *zoom semántico* y *clustering* determinista con insignias monocromas de conteo a vista nacional. Al acercar se despliegan calles/barrios y al clicar un clúster denso se abre un panel lateral filtrable.
- **Encuadre de Canarias (y Ceuta/Melilla):** cajetín cartográfico enmarcado en esquina inferior izquierda en vista nacional con la misma estética grabada y totalmente sincronizado con filtros y selección; al navegar hacia las islas, exploración continua normal.

---

La navegación común conecta mapa, calendario, fichas, organizaciones y startups. Se conserva la búsqueda por texto y lugar, el filtro múltiple por tipo y las URL compartibles. Filtrar en el mapa respeta la cámara. El calendario permite filtrar territorio y fechas. La búsqueda funciona sin LLM. La precisión de cada punto se muestra como sede o municipio. Las coordenadas de Canarias se transforman solo al dibujar. Una actividad sin ubicación conocida puede aparecer en la lista sin marcador.

## 5. Modelo de datos y contrato público

### 5.1 SQLite propuesto

Un archivo persistente en `datos/agenda.sqlite3`, migraciones numeradas mediante `PRAGMA user_version`, claves foráneas activas en cada conexión y un único escritor bajo el bloqueo existente. El esquema sigue estas convenciones.

- ID de entidad estable de tipo TEXT, conservando los IDs actuales de eventos. Las nuevas altas reciben un ID opaco independiente del título y de la fecha. Fechas de día en `YYYY-MM-DD`, instantes en UTC ISO 8601, zona IANA de la sede para horas locales. `?` indica campo anulable. Contadores INTEGER y coordenadas REAL. Los demás campos son TEXT salvo indicación expresa.
- Cada tabla principal incluye `id PK, name, source_url, checked_at?, verified_at?, status, status_reason?, created_at, updated_at, next_check_at`. Restricción de `status` a `active | pending | quarantine | archived`. `checked_at` registra el último intento, incluso fallido. `verified_at` solo avanza con prueba válida. Un registro activo exige ambos, evidencia de elegibilidad y fuente pública. Índices por `(status,next_check_at)`.
- `pending` espera información normal sin contradicciones. `quarantine` exige revisión por conflicto, alta externa o baja confianza. `archived` conserva la historia. Una modificación dudosa sobre una ficha válida se guarda como revisión en cuarentena y conserva la última versión verificada salvo que se invalide su elegibilidad.

| Tabla | Campos específicos y restricciones |
|---|---|
| `organizations` | `kind, university_id?, parent_id? → organizations, municipality_id?, website?, last_activity_at?, activity_state` con `active \| dormant \| unknown`. Cada capítulo tiene ID propio. |
| `events` | `organization_id? → organizations, organizer_label?, eligibility, category, series_id?, event_state, start_date?, end_date?, start_at?, end_at?, timezone?, modality, venue_id?, municipality_id?, registration_url?, registration_opens?, registration_closes?, registration_status?, expected?, payload_json`. Elegibilidad por `organizer \| audience \| both`. Estado temporal `unconfirmed \| confirmed \| postponed \| cancelled \| past`. Fin ≥ inicio y cierre ≥ apertura si constan. Índices por fecha, municipio y organización. |
| `startups` | `university_id? → universities, program_or_hackathon?, origin_event_id? → events, founded_on?, founder_basis, stage?, website?, last_confirmed_at?, http_strikes INTEGER DEFAULT 0, reconfirm_due_at?`. Etapa `proyecto \| pre-seed \| constituida`. Base fundadora `student \| recent_graduate \| unknown`. Para activar se acredita origen y base fundadora. Si la etapa se desconoce se deja pendiente con etapa nula hasta verificarla. |
| `universities`, `municipalities`, `venues` | Universidades con `id, name, website`. Municipios con código INE como ID, provincia, territorio y centroide. Sedes con `id, municipality_id, name, normalized_name, address?, longitude?, latitude?, source_url, verified_at?`. Unicidad por municipio, nombre normalizado y dirección verificada. Sin dirección se revisan homónimos. |
| `organization_channels` | `id PK, organization_id FK, kind, url, adapter?, source_url, verified_at?, enabled, next_check_at?, last_ok?, failures, etag?`. UNIQUE por organización, tipo y URL canónica. Tipos `website, luma, eventbrite, meetup, ical, github, instagram`. El adaptador distingue Tribe, MLH o JSON-LD dentro de una web. |
| `event_organizations`, `startup_organizations` | Pares de IDs con claves foráneas y rol, clave compuesta por par y rol. El organizador principal se guarda en `events.organization_id`, los demás roles en la relación. Solo los organizadores acreditan la vía de organización. |
| `sources`, `source_records` | Conservar salud y ETag de cada origen. Relacionar `source_id, external_id, occurrence_key` con una ficha, `url, last_seen_at, missing_since?`. UNIQUE por la terna. El identificador de sesión distingue recurrencias y permite reprogramar una misma edición. |
| `evidence`, `revisions` | Por ficha y campo, almacenar valor JSON, URL, hash del documento, instante de descarga, método y cita literal o ruta estructurada. Revisiones inmutables con versión, cambios, estado, motivo, responsable y fechas. Mantener el texto mínimo necesario para comprobar la cita. |
| `extraction_cache`, `submissions`, `confirmations` | Caché por SHA-256 del texto limpio y tarea con resultado, evidencia, versión y error. Altas con URL, tipo, estado de revisión y referencia al borrador. Confirmaciones privadas con startup, correo autorizado, hash único del token, envío, expiración y consumo. |
| `jobs`, `partial_runs`, `seeds`, `headlines` | Preservar planificación, errores parciales y procedencia editorial. Vincular cada noticia pública a una ficha activa. |

Las tablas auxiliares se identifican por ID, salvo claves compuestas indicadas. Cada registro de evidencia guarda `field_path, value_json, source_url, fetched_at, document_sha256, method, quote?, selector?`. Se exige selector para datos estructurados y cita para texto libre. Una revisión enlaza las evidencias por campo. La relación entre proyecto y fundador se conserva como evidencia privada mínima, sin publicar identidad, fecha de graduación ni datos de contacto.

En tablas que admiten cualquiera de las tres entidades se usan tres claves foráneas anulables y un CHECK que obliga a elegir exactamente una. Los borradores incompletos permanecen en `submissions` hasta disponer de los campos mínimos. Evitar duplicar datos en `payload_json`, reservado a extensiones de presentación y atributos heredados.

**Identidad y conflictos.** Priorizar ID externo estable, canal y sesión. Como alternativa comparar URL canónica, organización, municipio y fecha. Dos sesiones distintas del mismo año se conservan. Un cambio ambiguo se revisa. Las organizaciones se contrastan por capítulo, campus y canales. Las startups se cotejan por dominio, programa y cohorte. Un dominio universitario compartido no es una clave de identidad.

### 5.2 JSON públicos v2

Cada archivo de entidades contiene `schemaVersion: 2`, `revision` común, `scope: "student"`, `asOf` y `updatedAt`. UTF-8, claves camelCase, IDs de texto, listas vacías `[]`, escalares desconocidos `null`. Solo se exportan campos permitidos. Convenciones de fecha iguales a SQLite.

| Archivo | Colección y campos |
|---|---|
| `organizaciones.json` | `organizations[]` con `kind, university, parentId, city, cityBasis, province, region, website, channels[{kind,url}], lastActivityAt, activityStatus, nextEventAt`. |
| `agenda.json` | `events[]` con `organizationId, organizer, organizationRoles[], eligibility, type, seriesId, eventState, start, end, startAt, endAt, timezone, modality, city, province, region, coords, place, registration, expected, news`. Se mantienen `url`, identidad gráfica, enlaces y patrocinadores verificados. `place` incluye sede, dirección, punto y fuente. `registration` incluye URL, apertura, cierre, estado y fuente. |
| `startups.json` | `startups[]` con `university, programOrHackathon, originEventId, stage, website, lastConfirmedAt, organizationIds[]`. |
| `manifest.json` | `schemaVersion, revision, files` con ruta de versión, SHA-256 y tamaño en bytes por archivo, incluidas paletas y marcas. Conservar `mtimeMs` durante la transición. |

`activityStatus` distingue `confirmed` (actividad propia en los últimos doce meses civiles), `listed` (solo presencia en un censo vigente) y `null` (sin prueba suficiente). Una participación acreditada en la edición del año en curso lleva `activityEdition` cuando falta una fecha reciente. No se convierte el año en día. El curso del registro solo acredita pertenencia. `lastActivityAt` excluye visitas, revisiones y actos futuros. `nextEventAt` es el primer día anunciado en la agenda pública para el grupo. Una comunidad que solo tenga prevista una actividad social puede acreditar vigencia con `scheduledActivityAt`. El evento vinculado incluye `organizerActivityStatus`.

El directorio prioriza la actividad confirmada y, dentro de cada bloque, las próximas citas. El resto de fichas indica «Actividad sin confirmar». El filtro municipal solo cuenta `cityBasis="evidence"`. Si se acreditan varios municipios, la ficha incluye `cities` con sus nombres, deja `city`, `region` y `province` a null y aparece al filtrar por cualquiera de ellos. Con `cityBasis="university"` se identifica en la ficha la ciudad de la universidad y se deja la sede sin confirmar. El mapa y el calendario usan únicamente la ubicación del evento.

Cada ficha incluye `id, name, status, sourceUrl, checkedAt, verifiedAt, sources[]`. Cada fuente pública indica URL y campos respaldados. `university` es un objeto con ID y nombre o nulo. Coordenadas en orden longitud, latitud. `coords` representa el municipio y `place.point` la sede. Toda relación publicada debe resolverse dentro de la versión. Un evento histórico de origen puede citarse mediante URL aunque su ID público sea nulo.

Solo se publican registros activos. Los eventos sin fecha verificada pueden figurar como próximos sin fecha, fuera de la cuadrícula del calendario. `headlines[]` incluye título, URL, fuente, publicación y referencia de entidad. `cancelled[]` solo durante la transición para avisos de cancelación de fichas antes públicas, sin volver al mapa. Nunca se exportan contactos privados, tokens, respuestas del modelo, texto descargado ni motivos internos.

**Compatibilidad.** Hoy `agenda.json.status` dentro de cada evento indica su estado temporal. En v2 pasa a `eventState`. Migrar lectores de mapa, calendario, prototipos y SEO antes de cambiar el archivo raíz. Mantener una proyección v1 de agenda mientras se prueba v2 en paralelo. Preparar versiones completas, verificar hashes y referencias, publicar el manifiesto al final y conservar la versión anterior para reversión.

## 6. Fuentes, mantenimiento y transición

### 6.1 Carril A · Descubrimiento desde el directorio

Las siguientes páginas son puntos de partida públicos. La existencia de una página no garantiza acceso automático, un formato concreto ni la elegibilidad de todas sus entradas. Cada adaptador tendrá una muestra reproducible, fecha de comprobación, métricas de descartes y un límite de consultas por dominio.

| Prioridad | Fuentes iniciales | Información que se debe comprobar |
|---|---|---|
| A1 · Organizaciones nacionales | [Socios de RITSI](https://ritsi.org/socios/), [ramas estudiantiles de IEEE España](https://ieeespain.org/grupos/ramas-estudiantes/), [directorio GDG](https://gdg.community.dev/chapters/) con circuitos separados para campus y comunidades de ciudad en España. | Nombre de la delegación o rama, centro, ciudad y enlaces propios. Comprobar el capítulo aunque la ciudad tenga otro GDG. |
| A2 · Directorios locales | [Asociaciones de Industriales UPM](https://www.industriales.upm.es/estudiantes/participacion-de-estudiantes/asociaciones-de-estudiantes/), [GPUL](https://gpul.org/sobre-nos/), directorios oficiales de asociaciones, clubes de emprendimiento y equipos técnicos de cada campus. | Identidad, vínculo estudiantil vigente, actividad y canales. Ampliar la lista por territorios con menor cobertura. |
| A3 · Eventos | [HackUPC](https://hackupc.com/), [Captura a Bandeira](https://capturaabandeira.es/), [MLH](https://mlh.io/) y calendarios enlazados por las organizaciones. | Comprobar edición, público, fechas, inscripción, lugar y cancelaciones. Los agregadores generan candidatos que se contrastan con la convocatoria. |
| A4 · Startups | [ActúaUPM](https://www.upm.es/UPM/SalaPrensa/Noticias?fmt=detail&id=728cf16ef0605810VgnVCM10000009c7648a____&prefmt=articulo), [IDEAS UPV](https://www.upv.es/entidades/ideas/informacion-challenge-campus-gandia/), [Emprèn UPC](https://www.upc.edu/emprenupc/es/empren-upc/empren-upc), [Compluemprende](https://www.ucm.es/compluemprende/premios-emprendimiento-ucm), [Explorer](https://explorerbyx.org/es/) y resultados oficiales de hackathones elegibles. | Proyecto, cohorte española, origen, etapa y condición de al menos un fundador. Localizar un listado estable por programa, incluidos USC Emprende y Santander X, antes de automatizarlo. |

1. Resolver las identidades de organizaciones y verificar la relación entre cada ficha y sus canales. No convertir una mención o perfil personal en canal oficial.
2. Generar la cola desde canales activos verificados, agrupando URL compartidas. Priorizar iCalendar, calendarios Luma, Eventbrite, Tribe, JSON-LD y fichas de edición. GitHub e Instagram solo mediante contenido público accesible o interfaces autorizadas. Un canal sin lectura permitida se conserva como enlace. Registrar la causa de cada limitación.
3. Respetar políticas de acceso, peticiones condicionales, límites, esperas y fallos por fuente. Solo una enumeración completa y válida puede iniciar una baja. Un fallo parcial o un índice rotatorio nunca implica desaparición. Varias fuentes pueden sostener la misma ficha.
4. Informar por territorio y origen de canales encontrados, consultados, fallidos y sin actividad, candidatos, altas únicas, conflictos, fichas verificadas y antigüedad. Distinguir cobertura de fuentes de cobertura de eventos.

### 6.2 Carril B · Evidencia y alta asistida

- Prioridad a datos estructurados verificables. Para cada dato procedente de prosa, incluso mediante reglas manuales, exigir `source` y `quote` literal como subcadena del texto descargado con hash y posición. Verificar además que respalda el campo de esa entidad y edición. Una cita sobre inscripción no acredita la fecha del evento. Sin año explícito se conserva la expresión original, sin deducir año ni coordenadas.
- `evidencia.py` admitiría Ollama o una API económica configurable. Únicas tareas permitidas, clasificación de elegibilidad y categoría de candidatos ambiguos, y extracción de fechas, sede, inscripción y estado cuando falten datos estructurados. Un único resultado por tarea y SHA-256 del contenido relevante de la ficha, incluido «sin evidencia». Reservar la clave antes de consultar, guardar errores y evitar reintentos automáticos con igual hash. Una revisión manual puede invalidar un fallo. Presupuesto por ciclo, salida JSON estricta, sin herramientas ni ejecución de instrucciones de la página. Nunca enviar contactos privados.
- `submit.py` y `POST /api/submit` comparten validación. El formulario envía URL HTTPS y tipo opcional. Respuesta 202 con identificador opaco. La descarga ocurre fuera de la petición. Limitar tamaño, tiempo, frecuencia y redirecciones. Validar origen, destino público, DNS e IP de conexión en cada salto. Excluir credenciales, redes privadas y locales, puertos ajenos a HTTPS y contenido no admitido. No reenviar cookies ni secretos.
- El alta voluntaria siempre queda en cuarentena. Mostrar diferencias, referencias y dudas al revisor. Solo una aprobación autenticada puede crear o actualizar la ficha, dejando revisión e identidad del responsable. Una corrección externa no modifica la versión activa directamente.

### 6.3 Carril C · Caducidad, calidad y operación

| Situación | Transición propuesta |
|---|---|
| Evento finalizado | Tras la última fecha local verificada, `event_state=past` y `status=archived`. Si solo se conoce el inicio de una edición de duración incierta, revisar antes de darla por terminada. |
| Cancelación o aplazamiento | Cancelación acreditada, archivar y mostrar aviso de cambio hasta 30 días en la antigua URL. Aplazamiento, retirar la fecha del calendario y conservar el seguimiento. |
| Comunidad inactiva | Archivar al cumplir doce meses sin actividad propia y sin convocatoria futura. Reactivar con nueva evidencia. |
| Organización estudiantil inactiva | Tras más de 18 meses desde la última actividad verificada, `dormant` y `archived`. Una visita HTTP correcta no es actividad. Sin fecha fiable, revisar y mantener pendiente. Reactivar ante nueva actividad acreditada. |
| Startup | Solicitar reconfirmación cada seis meses a un contacto autorizado. Guardar solo el hash de un token aleatorio de un uso, con caducidad de 30 días. El enlace abre una pantalla de confirmación con un botón POST, para que una previsualización automática no reconfirme el proyecto. |
| Web caída | Propuesta de tres fallos en días distintos, reinicio tras éxito. Bloqueos de acceso, límites de tasa y errores del rastreador no cuentan. Archivar solo si se agotó el plazo tras un envío aceptado sin respuesta **y** persisten los fallos. Si falta correo o web, revisión manual. |

- Preparar en un directorio temporal los JSON, fichas HTML, metadatos y sitemap. Validar esquema, coherencia, referencias, URLs y evidencias. Exigir `auditar.py` sin errores y bloquear descensos superiores al 30 % por colección frente a la última versión comparable. Mantener publicada la anterior ante fallo. La primera migración exige revisar un informe de diferencias y aprobar la nueva base de comparación. No rebajar el umbral para pasar la migración.
- Seguir [OPERACION-OSIX.md](OPERACION-OSIX.md). Propuesta de temporizador persistente de systemd con `--tick` cada 30 minutos, ciclo completo cada 12 horas, copia consistente diaria de SQLite, comprobación de integridad y restauración probada. Señal externa de vida tras ejecución correcta y `OSIX_ALERT_HOOK` cuando cambien las incidencias. Mantener avisos, SMTP y llamadas externas desactivados sin configuración expresa.
- GitHub Actions en cada PR con permisos de lectura, dependencias fijadas, base temporal, pruebas sin servicios externos y auditoría de una salida reproducible. Incluir pruebas de migración, idempotencia, elegibilidad, recurrencia, cuarentena, caducidad y reversión. No desplegar desde la comprobación de PR.

### 6.4 Inventario y migración por fases

Inspección de la copia local del 21 de diciembre. Las rutas siguientes son relativas a `prototipo/fuentes/` salvo indicación. El prototipo ya tiene SQLite, agenda, formularios y publicación estática. La nota inicial de AGENTS.md que describe un repositorio solo documental está desactualizada. Se mantiene la restricción de su sección de estado.

| Elemento | Decisión propuesta |
|---|---|
| `seguimiento.py` | Extraer esquema y migraciones a `db.py`, identidad y fusión a `merge.py`, contrastes y recintos a `overrides.py`. Mantener una interfaz compatible durante la transición. |
| `actualizar.py`, `descubrir.py`, `comunidad.py`, `panorama.py` | Retirar la ejecución de `dev_events()`, búsquedas globales, directorio profesional, Luma por ciudad y prensa general. Mantener parsers reutilizables y sustituir la lista de nombres aceptados por evidencia de vínculo estudiantil. |
| `conectores.json`, `instituciones.json`, `panorama.json`, `wordpress_es.py` | Retirar fuentes profesionales y científicas como semillas automáticas. El listado institucional ya está desconectado de `conectores.run()`. Conservar solo canales acreditados y adaptadores reutilizables. |
| `capitulos.py`, `organizaciones.py`, `canales.json`, `organizadores.json` | Aprovechar normalización y descubrimiento de capítulos. Revalidar candidatos antes de importar. Una tabla de organizaciones sustituye al directorio derivado de entradas antiguas. |
| `aragon.json`, `hackathons.json`, `comunidades.json`, `ediciones-comunitarias.json`, `sedes-*.json`, `venues.json`, `contrastes.json`, `revisiones.json`, `editorial-baseline.json` | Migrar una vez con procedencia y conservar una copia histórica. Retirar dependencias obligatorias de archivos por edición tras comprobar paridad. Reutilizar recintos cuando coincida la identidad y la nueva convocatoria confirme la sede. |
| `prototipo/zona.js`, `territorios.json`, `organizaciones.html`, `organizaciones.js`, `organizaciones.css`, `autonomias.geojson` | Ya ausentes en la copia local. Verificar referencias y salida desplegable. Conservar `prototipo/zona.css`, utilizado por portada e historia. |
| `event_schema.py`, `contacto.py`, `conectores.py` | Ya se observan `soldout`, origen configurable, liberación del límite ante fallo SMTP, comparación por provincia, tres recurrencias y limpieza de caracteres invisibles. Fijarlos con pruebas y revisar el límite global del formulario. Actualizar la nota de origen local en la guía de operación. |
| `publicacion.py`, `agenda_html.py`, `auditar.py`, `servidor.py` | Mantener publicación segura y ampliar contratos, auditoría y fichas a las tres entidades. Excluir siempre código, base, informes y credenciales de la salida pública. |
| `.github/workflows/verificar.yml` | Hay un borrador local sin seguimiento en Git. Revisar, versionar y comprobar en una PR antes de considerar la CI activa. |

**Fase 1 · Base y limpieza.** Copiar y restaurar la base en un entorno temporal. Migrar en transacción desde `events.state`, `checked`, `payload` y la vista `event_details`. Preservar IDs, enlaces, historial, procedencia, reintentos y favoritos. Un `checked` previo no equivale a verificación estudiantil. Las candidatas con evidencia incompleta pasan a revisión y las ajenas se archivan. Verificar conteos, integridad y claves foráneas, repetir la migración sin cambios y ensayar reversión. Presentar diferencias, pruebas y CI. **Parar.**

**Fase 2 · Organizaciones y eventos.** Ejecutar una muestra multiuniversitaria y multirregional. Demostrar de dónde sale cada canal, qué eventos acepta y rechaza, cómo responde ante fuentes caídas y que una segunda pasada con el mismo contenido hace cero llamadas al modelo. Presentar cobertura y falsos positivos. **Parar.**

**Fase 3 · Startups y operación.** Probar altas, reconfirmación, caducidad y recuperación con reloj simulado y correo de prueba. Entregar fichas SEO de las tres entidades, paquete operativo y medición de cobertura. **Parar antes de activar servicios externos.**

## 7. Decisiones de diseño

| Decisión | Propuesta de Fase 0 |
|---|---|
| Alcance | Colectivos estudiantiles y comunidades tecnológicas locales en España. Archivar lo general fuera del catálogo. No mantener una segunda ingesta oculta. |
| Eventos institucionales | Admitir solamente los que acrediten que se dirigen a estudiantes o que un colectivo estudiantil los organiza. |
| Startups | Al menos una persona fundadora elegible al inicio del proyecto. Mantener el vínculo histórico al graduarse. |
| Arquitectura y mapa | Python, SQLite y JSON estáticos versionados. MapLibre autoalojado y cartografía actual. Interfaz clara, mapa nocturno. |
| Gobernanza | Revisión interna de OSIX Action para altas externas y casos dudosos. PR para cambios de código y conectores. |
| Dominio y operación | Usar `OSIX_PUBLIC_URL` sin fijar dominio. Elegir destino, proveedor de API, correo y avisos antes de activar cada servicio. |

Las fases de desarrollo y migración local están autorizadas. La activación de infraestructura externa se decide aparte.
