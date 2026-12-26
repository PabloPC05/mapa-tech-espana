# Medición de la agenda

## Cambio de ámbito del 21 de diciembre de 2026

El ensayo, la migración local y una reconstrucción desde SQLite vacío produjeron 9 eventos, 47 organizaciones y 3 proyectos. De los 79 eventos visibles anteriores se conservaron 9 con prueba estudiantil, 7 fechados y 2 sin día confirmado. Son ocho hackathones y un CTF. Hay 2 vínculos directos con un colectivo y 7 convocatorias acreditadas por su público. Las nueve convocatorias y los tres proyectos parten de páginas seleccionadas. No se contabilizan como descubrimientos autónomos. Las 59 fichas pasan la auditoría HTML. Ningún evento tiene por ahora el conjunto completo de sede y dirección exigido para el marcado Event. La muestra no permite estimar cobertura nacional.

## Mediciones históricas

## Lectura sin JavaScript

Desde la raíz del repositorio, ejecutar sobre la misma versión de `agenda.json` y de las páginas generadas.

```sh
python3 prototipo/fuentes/auditar.py
python3 prototipo/fuentes/auditar.py --http
```

La primera orden abre los archivos en disco. La segunda necesita el servidor de desarrollo en `http://127.0.0.1:8753/`. Para otra dirección, pasar la URL raíz completa tras `--http`. La auditoría solo lee. Una salida distinta de cero indica errores de lectura o comprobaciones fallidas.

**Proporción legible** = fichas activas alcanzables desde portada → agenda → ficha mediante enlaces HTML y con sus datos básicos presentes / registros de `events`. Se exige nombre, enlace a fuente y, cuando constan en el catálogo, ciudad y fecha de inicio en `time`. Se incluyen las fichas pendientes de fecha. Las canceladas se revisan aparte. El analizador omite scripts, estilos y plantillas. La prueba mide HTML estático y no evalúa visibilidad por CSS, exactitud editorial ni indexación.

Se comprueban aparte los enlaces al JSON, la correspondencia de fichas y ciudades, los títulos de ciudad, el orden cronológico, las URL canónicas y la coherencia de Event. Un 100 % de legibilidad puede coexistir con errores en estas comprobaciones.

### Registro local

| Fecha y hora peninsular | Medio | Legibles / activas | Ciudades | Canceladas | Event | Errores |
|---|---|---|---|---|---|---|
| 21/12/2026 18:25 | Disco | 86/86 | 27 | 0 | 40 | 0 |
| 21/12/2026 18:25 | HTTP local | 86/86 | 27 | 0 | 40 | 0 |

## Seguimiento público

Los resultados públicos están pendientes del dominio definitivo. Una celda vacía o con raya indica ausencia de medición. No imputar ceros.

- **Accesibilidad pública.** Repetir la auditoría con la URL raíz pública. Comprobar dos fichas con datos suficientes en Rich Results Test, una con hora y otra de día completo. Revisar una ficha y una ciudad mediante inspección de URL en Search Console. Registrar enlaces inspeccionados y fecha. Documentar aparte el acceso real de OAI-SearchBot con los registros del alojamiento y sus rangos oficiales.
- **Indexación.** En Search Console, registrar las URL indexadas del sitemap y las URL enviadas para ese mismo sitemap. Distinguir las URL enviadas de las que Google ha indexado. Anotar fecha del informe y motivos de exclusión.
- **Consultas.** Cada 28 días, exportar el informe de rendimiento de búsqueda web de Search Console filtrado por páginas de `/agenda/`. Guardar una fila por consulta visible con el mismo intervalo completo y la misma propiedad. Conservar también los totales del informe por separado.

| Fecha | Dominio | Legibles / activas | Indexadas / enviadas | Inspecciones y evidencia |
|---|---|---|---|---|
| Pendiente | — | — | — | — |

| Intervalo | Propiedad | Consulta | Impresiones | Clics |
|---|---|---|---|---|
| Pendiente | — | — | — | — |

## Preguntas de control · versión 1

Repetir mensualmente los textos exactos en español, en conversaciones nuevas, con búsqueda web activa y sin sugerir dominios. Registrar el asistente y modelo disponibles, la hora peninsular y el identificador de pregunta. Si se modifica el texto, iniciar otra versión.

| ID | Pregunta |
|---|---|
| G01 | ¿Qué hackatones tienen inscripción abierta en Galicia? |
| C01 | ¿Cuándo es el próximo HackUDC en A Coruña y está abierta la inscripción? |
| C02 | ¿Qué hackatones se celebran próximamente en Oviedo y cómo puedo apuntarme? |
| C03 | ¿Qué charlas de inteligencia artificial hay en Madrid en los próximos 30 días? |
| C04 | ¿Cuál es el próximo hackatón de Barcelona con inscripción abierta? |
| C05 | ¿Cuándo y dónde es el próximo evento de inteligencia artificial en Valencia? |
| C06 | ¿Qué eventos tecnológicos hay en Las Palmas de Gran Canaria en los próximos 30 días? |
| C07 | ¿Cuándo se celebra HackVigo y qué plazo hay para inscribirse? |

Registrar una fila por evento de cada respuesta. Si no hay resultado o cita, consignarlo explícitamente. Copiar la URL citada por el asistente y la fuente del organizador contrastada en ese momento. Comparar por separado fecha de celebración y estado de inscripción con los valores «correcto», «incorrecto», «omitido» o «no verificable». Mantener la precisión de la fuente y distinguir la fecha del evento del cierre de inscripción.

| Fecha y hora | Asistente y modelo | ID | Evento | URL citada | Fuente contrastada | Fecha dada / real y valoración | Estado dado / real y valoración |
|---|---|---|---|---|---|---|---|
| Pendiente | — | — | — | — | — | — | — |

Informar por asistente de preguntas con alguna cita a la agenda / preguntas realizadas. Para fechas y estados, informar por separado aciertos / afirmaciones verificables y los recuentos de omisiones y casos sin verificar.

## Recorrido del 21 de diciembre de 2026

El rastreador web visitó 111 páginas y registró 7 errores individuales. En el catálogo final hay 47 eventos de dev.events, 31 de selección editorial, 6 de descubrimiento web, 1 de GDG y 1 de UPM. La cifra de candidatos admitidos por cada conector antes de unificar duplicados es independiente de la atribución final.

| Conector | Lectura | Admitidos |
|---|---|---|
| GDG España | 39 capítulos, 37 candidatos, 14 fichas revisadas | 2 |
| CNCF | 58 tarjetas sin municipio español identificado | 0 |
| Industriales UPM | 35 registros en 4 páginas, 34 fuera de tema | 1 |
| Clúster TIC Galicia y Fab Lab Barcelona | Una página por API, ambas sin registros | 0 |
| Python Madrid, Python Barcelona y Cloud Native Madrid | Tres calendarios sin entradas | 0 |
| DotNetters Zaragoza | Una entrada ya presente en la selección editorial | 1 |

Los nueve conectores completaron la ejecución sin errores de transporte. La ausencia de entradas en estos feeds no permite inferir la ausencia de eventos en una ciudad.

## 21 de diciembre de 2026 · Calendario y directorio

El catálogo contiene 87 eventos en 11 comunidades. Hay 84 con fecha y 3 pendientes. Los 87 tienen comunidad y 86 tienen provincia. La procedencia principal en SQLite se reparte entre dev.events (47), edición manual (31), descubrimiento web (5), GDG (2), UPM Industriales (1) y CIEMAT (1).

El informe reúne 30 conectores. Los dos últimos se comprobaron por separado y se incorporaron al informe local. De los 184 registros leídos en las 21 agendas institucionales nuevas, uno pasó los filtros. Los [motivos de descarte](prototipo/fuentes/instituciones.md) explican la diferencia. Tres fichas de Global Game Jam acumularon errores de revisión. El directorio reúne 58 organizaciones en 14 comunidades.

## 21 de diciembre de 2026 · WordPress, Meetup y revisión de sedes

La ejecución local completa y la revisión posterior publicaron 120 eventos en 34 ciudades. Hay 116 confirmados y 4 pendientes. La fuente principal de 47 es dev.events, 32 son editoriales, 6 proceden de descubrimiento y 35 de conectores. De estos últimos, 9 corresponden al directorio de WordPress. Las sesiones recurrentes cuentan como eventos distintos.

De 40 conectores, 13 entregaron en conjunto 39 registros antes de deduplicar. AIN Navarra respondió al reintento con un registro sin municipio. El descubrimiento exploró 114 páginas y registró cinco errores. La última revisión no dejó alertas activas. Estas cifras miden una ejecución local y no acreditan disponibilidad continuada.

La auditoría HTTP leyó 120 de 120 fichas sin JavaScript y comprobó las páginas de 34 ciudades desde los enlaces de las fichas. Se publicaron 73 objetos Event. El listado permite buscar por texto sin desplegar todas las ciudades. La comprobación de interfaz en Chromium y WebKit incluyó anchos de 320, 390 y 1340 píxeles, navegación mapa-calendario y validación del formulario de contacto sin enviar mensajes.

## Revisión del 21 de diciembre de 2026 tras la auditoría de 77f1302

La revisión editorial apartó ICE Barcelona, INTED y la sesión de Tuesday Artificial Intelligence Talks del 22 de diciembre mientras se comprueba su encaje. El catálogo local pasó de 120 a 117 eventos en 33 ciudades. Las 117 fichas se leen por HTTP sin JavaScript y 71 tienen marcado Event. Hay 56 fichas sin organizador, 81 sin datos de inscripción y 76 sin coordenadas de la sede en place.point. Todas identifican el origen.

La actualización comprueba la agenda en un directorio temporal antes de sustituir el catálogo. Se bloquea si la auditoría detecta errores o si el número de eventos activos baja más de un 30 % frente al JSON publicado. El registro de revisiones conserva los motivos de las exclusiones. La verificación local no mide disponibilidad en producción.

## Revisión del 21 de diciembre tras 3929e4b

La publicación pasa de 117 a 108 fichas al limitar a tres las próximas sesiones de las series repetidas de Meetup y actualizar WordPress. Las demás sesiones de Meetup ya registradas se conservan en SQLite. El catálogo tiene 33 ciudades, 108 fichas legibles sin JavaScript y 62 con marcado Event. Faltan 55 organizadores, 52 inscripciones y 67 ubicaciones de sede. Los diez marcadores de WordPress se usan como referencia geográfica y no acreditan el portal exacto.

Se probaron siete calendarios adicionales en Navarra, Cantabria, Murcia, Toledo, Mallorca y Cáceres. Todos respondieron con iCalendar válido y sin próximas convocatorias. Se retiraron cinco feeds científicos de la consulta periódica y se mantiene RedIRIS. La web ya no publica el directorio de organizaciones.

En la demo de Vercel la agenda es una instantánea y el contacto abre la aplicación de correo. El sitio no almacena mensajes. Se comprobaron en WebKit y Chromium las entradas de Impacthon desde lista, marcador y tarjeta destacada. Solo la tarjeta activa la escena binaria.

## 21 de diciembre de 2026 · Ámbito comunitario

La agenda anterior contenía 108 eventos de todo tipo. Tras aplicar el criterio de organización comunitaria, revisar los calendarios de Luma y RadarTech y recorrer los grupos adicionales se publicaron 79 fichas en 25 municipios, 20 provincias y 12 comunidades autónomas. Una ficha carece de municipio confirmado. Se publicaron también 13 titulares de tres canales independientes de la agenda. El número de fichas no mide el número de organizadores distintos.

De 159 entradas activas del directorio con ubicación y referencias a Meetup se probaron 115 calendarios adicionales distintos en dos tandas de 28 y 87. 108 se leyeron sin error y siete fallaron. Tras cruzar con los eventos existentes y limitar las series recurrentes quedaron seis sesiones adicionales, en Málaga y Madrid. El informe local distingue el catálogo interno de la cobertura publicada en el campo `alcance`.

## Descubrimiento sin fichas manuales · 23 de diciembre de 2026

Prueba a ciegas sobre los canales acreditados, con la lista de series vacía y sin LLM. Para medir en temporada se repite con el reloj en el 1 de octubre y las mismas webs, tratando como futuras las citas que GDG ya da por celebradas. Es una estimación, porque las páginas son las de diciembre.

| Fecha simulada | Antes | Cupo de 40 lecturas | Cupo de 120 con prioridad y memoria |
|---|---|---|---|
| 1 de octubre | — | 4 eventos de 4 organizaciones | 27 eventos de 11 organizaciones |
| 23 de diciembre | 0 | 2 de 2 | 2 de 2 (HackAsturIAs y HackUDC) |

El ciclo completo publica 9 eventos, 77 organizaciones (41 con canal rastreable) y 3 proyectos. Los 9 eventos pertenecen a series conocidas, por lo que las altas nuevas en esta fecha son cero. 25 de los 27 eventos de octubre proceden de capítulos GDG on Campus. La cobertura fuera de esa red sigue siendo escasa.

### Segunda ronda, con directorios, redes, agregadores y convocatorias en prosa

| Prueba a ciegas | Resultado |
|---|---|
| 1 de octubre | 46 eventos de 12 organizaciones |
| 23 de diciembre | 2 eventos (HackAsturIAs y HackUDC) |

La prueba aparta las fichas que ya están en el catálogo, incluidas las descubiertas. XII JFET no se cuenta por ese motivo.

Un primer ciclo completo desde la base de 47 organizaciones termina en 254 s, sin LLM, con 11 eventos (2 descubiertos), 236 organizaciones (232 activas y 148 con canal verificado) y 3 proyectos. Tras varios ciclos la copia de ensayo alcanza 13 eventos, 4 de ellos descubiertos. Los otros 9 parten de series conocidas.

Límites medidos. La mayoría de los eventos de octubre procede de capítulos GDG on Campus. De 32 asociaciones revisadas, 19 no publican nada fechado en su web. Las reglas de proyectos cubren pocas redacciones y dejan el resto en revisión. De 63 propuestas internas, 32 son webs caídas que se reintentan solas.

### Cuarta ronda · todas las universidades · 24 de diciembre de 2026

Seis ciclos reales seguidos sobre una copia (entre 87 y 174 s cada uno, sin LLM). Una vía cuenta si se leyó al menos una de sus fuentes; no implica que cubra toda la universidad.

| Universidades con la vía leída | Públicas (50) | Privadas (39) |
|---|---:|---:|
| Agenda | 42 | 27 |
| Noticias | 41 | 24 |
| Asociaciones | 29 | 8 |
| Las tres | 23 | 5 |
| Ninguna | 1 | 8 |

La copia termina con 23 eventos activos y 321 organizaciones. La rotación de directorios y portadas dura más que los seis ciclos, así que asociaciones y noticias aún pueden subir.

| Prueba con el reloj a 01/10/2026 | Eventos |
|---|---:|
| Agendas y agregadores, seis ciclos | 48 |
| Canales de asociaciones, un ciclo sin cola previa | 39, de ellos 33 de GDG |
| Canales de asociaciones, un ciclo con 859 enlaces en cola | 7 antes de repartir la tanda, 29 después |
| Noticias | 0 demostrables |

Las páginas son las de diciembre. No prueba cuántos actos estaban anunciados en octubre. La cola antigua de canales tenía prioridad absoluta y retrasaba las convocatorias recientes más de un día; ahora cada tanda reserva hasta la mitad para ellas.

### Comunidades de ciudad

26 de diciembre de 2026. Seis turnos de cuatro horas del lector C1 sobre una copia de c12, con respuestas públicas guardadas durante la medición, sin LLM. Solo se varió el reloj de planificación. SQLite pasó de 361 a 428 organizaciones activas y de 66 a 76 eventos activos. La salida pública pasó de 24 a 34 eventos con los filtros de publicación habituales. Al publicar con `OSIX_COMUNIDADES=0` se recuperan 361 y 24. Al quitar el ajuste vuelven 428 y 34. Las tres auditorías y los controles de integridad y claves foráneas pasaron.

| Red | Altas | Eventos nuevos | Prueba y límites |
|---|---:|---:|---|
| [GDG](https://gdg.community.dev/chapters/) | 27 | 2 | De los 39 capítulos españoles, nueve eran de campus. Se excluyeron La Rioja sin municipio, Cloud Español sin ámbito local claro y Tarragona con reuniones solo de organizadores en el periodo. Se exige capítulo abierto y coincidencia de ID en su historial. Se lee el detalle de las próximas citas. La ficha solo trae las cuatro primeras por bloque. |
| [WordPress](https://events.wordpress.org/upcoming-events/filtered/country/ES/format/in-person/type/meetup/) | 22 | 8 | El índice presencial español ofrece nueve anuncios y [50 encuentros pasados](https://events.wordpress.org/past-events/filtered/country/ES/format/in-person/type/meetup/). Se normaliza el nombre a WordPress y municipio cuando ambos figuran en el identificador de grupo. Quedan fuera Mallorca sin municipio en el identificador y las invitaciones cruzadas a WordCamp. |
| [CNCF](https://ocgroups.dev/explore?entity=groups&community%5B0%5D=cncf&region=europe&limit=100) | 9 | 0 | Nueve grupos españoles de los 82 europeos. Se contrastan la ciudad del índice y los eventos propios del capítulo. Solo se consulta la primera página de hasta 100 grupos. |
| [AWS User Groups](https://awscommunity.es/events) | 9 | 0 | 177 entradas del archivo de la red. Se contrasta el grupo con la ciudad. El taller anunciado en Santiago pertenece a Galicia, sin municipio estable. El encuentro de Barcelona en Andorra tampoco sirve para acreditar sede española. |

En total son 67 altas en 41 municipios, 40 ajenas a GDG. Revisión manual de 40 fichas ordenadas por nombre y elegidas con `random.Random(71226).sample(fichas,40)` frente a los originales de las redes. Las 40 tenían grupo, municipio y evento propio fechado. No se encontraron errores en la muestra ni duplicados de nombre. Se revisaron las diez convocatorias. Las de GDG son el taller de Lleida del 29/12 y las charlas de Madrid del 20/01. WordPress aporta Granada el 29/12, Zamora el 21/01, Valencia el 28/01 y Granollers los días 21/01, 25/02, 29/04, 27/05 y 17/06. Incluye encuentros sociales abiertos de estas comunidades.

El lector pidió 12, 7, 10, 9, 10 y 7 páginas en los seis turnos, sin contar robots, redirecciones ni reintentos. Procesarlas con las respuestas locales llevó 2,38, 1,07, 1,19, 1,61, 2,64 y 2,59 s. En la toma de datos en vivo transcurrieron de media 2,24 s entre fichas consecutivas de GDG, 2,02 s entre detalles y 0,65 s entre fichas CNCF. El turno más cargado de GDG pidió nueve páginas de ese dominio, unos 20 s estimados. El límite del paquete es 30 s. Las medidas locales no incluyen la latencia de red.

**Acceso y descartes.** Los [robots de Meetup](https://www.meetup.com/robots.txt) restringen API, consultas y varios formatos de calendario. Sus [condiciones §5.4](https://help.meetup.com/hc/en-us/articles/360027447252-Terms-of-Service) prohíben «extract data from the Platform for a commercial purpose not permitted by these Terms». Se usaron exclusivamente los índices de las redes y las páginas propias, conservando enlaces a Meetup sin pedir sus fichas. Para GDG se respetan los [términos de Google](https://policies.google.com/terms) sobre acceso automatizado «in violation of the machine-readable instructions on our web pages». No se consulta la API interna.

Los cuatro capítulos españoles revisados de OWASP no expusieron fechas de reunión en el HTML. R-Ladies mostraba tres capítulos inactivos y Valencia retirado. Python España enlaza webs heterogéneas sin agenda común. Hay actividad en Python Vigo y PyBCN que requiere lectura local. PyLadies Barcelona remite a Meetup. Los directorios revisados de Mozilla, Kotlin, Drupal y Women Techmakers no aportaron evidencia conjunta de capítulo y fecha. No se usaron redes comerciales de contactos.
