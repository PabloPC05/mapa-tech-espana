# Redes abiertas · 23 de diciembre de 2026

Copia de la base al final de la segunda ronda. Se revisaron las 187 entradas web habilitadas y verificadas de 130 organizaciones (184 URL distintas). De ellas, 185 entradas pertenecían a 128 organizaciones activas. Se usaron 55 respuestas de la caché y se leyeron las demás webs por HTTPS. La búsqueda abarcó enlaces a perfiles, incluidas rutas /@usuario en dominios federados. La lectura periódica exige un enlace de identidad en la portada verificada y excluye artículos, equipo, patrocinadores y enlaces compartidos o ambiguos.

## Acceso sin cuenta

- [Telegram](https://telegram.org/tos/eu) prohíbe la extracción de datos y su [licencia](https://telegram.org/tos/content-licensing) limita el uso de los mensajes. El 404 de robots.txt de t.me no cambia esas condiciones. Seis organizaciones enlazan un alias sin invitación (AEBI, AERRAAITI, DEIIT Granada, DAT ETSIT UPM, EventEX, FEEF). Ninguna indica una vista /s/ en el enlace. El alias no distingue canal, usuario y grupo. ASROB y GPUL enlazan invitaciones. No se consultaron perfiles ni mensajes de Telegram.
- [Bluesky](https://bsky.social/about/support/tos) ofrece una [API de lectura pública](https://public.api.bsky.app/robots.txt) que permite expresamente el rastreo. Solo se consulta getAuthorFeed, sin sesión.
- [mastodon.social](https://mastodon.social/api/v1/instance/terms_of_service) describe el acceso automatizado y limita sus condiciones de cuenta a usuarios registrados. Su [robots.txt](https://mastodon.social/robots.txt) permite las rutas públicas utilizadas. En masto.es el endpoint de condiciones devolvió 404. Se consultaron las [normas](https://masto.es/api/v1/instance/rules), [descripción de la instancia](https://masto.es/api/v1/instance/extended_description) y [robots.txt](https://masto.es/robots.txt). Ambas instancias excluyen el entrenamiento de modelos. El lector usa únicamente la consulta de cuenta y las [publicaciones públicas](https://docs.joinmastodon.org/methods/accounts/#statuses) de esa cuenta. Cualquier otra instancia requiere comprobación independiente.

## Actividad de los últimos 90 días

Se examinaron hasta 50 entradas por perfil en Bluesky y 40 en Mastodon, hasta cubrir la ventana. Se excluyeron respuestas y republicaciones. Una convocatoria exige una fecha de celebración y atribución al colectivo. El porcentaje mide mensajes, por lo que un anuncio repetido en dos redes cuenta en ambas.

| Portada | Perfil | Último original visible | Originales en 90 días | Propios con fecha |
|---|---|---|---:|---:|
| [GPUL](https://gpul.org/) | [Bluesky](https://bsky.app/profile/gpul.org) | 27/11/2026 | 6 | 4 |
| [GPUL](https://gpul.org/) | [Mastodon](https://mastodon.social/@gpul_) | 27/11/2026 | 6 | 4 |
| [SUGUS](https://sugus.eii.us.es/) | [Mastodon](https://masto.es/@sugus) | 05/12/2026 | 9 | 3 |
| [ANEM](https://www.anem.es/web/) | [Bluesky](https://bsky.app/profile/anem-mat.bsky.social) | 30/07/2025 | 0 | 0 |
| [Virtual Soul](https://virtualsoul.es/) | [Bluesky](https://bsky.app/profile/virtual-soul.bsky.social) | 10/02/2026 | 0 | 0 |

Dos organizaciones activas en estas redes. 11 de 21 publicaciones (52,4 %) y siete convocatorias distintas. Las tres sesiones de GPULSchool, los dos turnos de Godot y Krita ya aparecen por otras vías. Se descartaron el palmarés y la última llamada del premio TFG, el vídeo posterior de Python, la migración de plataforma y los avisos sin día. La publicación sobre programación funcional menciona dos sesiones sin atribución inequívoca y la ficha web tiene fechas contradictorias.

## Aportación

Dos ciclos a ciegas sobre la copia con umbral 01/10/2026, sin series configuradas. Se conservan las 46 fichas de 12 organizaciones y entran dos más. Hay 48 en total, 10 fuera de GDG. Limitando el recuento al mes de octubre se pasa de 12 a 14. Se registraron 432 lecturas lógicas en los dos ciclos, igual que en la referencia.

- [Hacktoberfest 2026 en Bluesky](https://bsky.app/profile/gpul.org/post/3my5wyqe4mc2l) y [en Mastodon](https://mastodon.social/@gpul_/117462672084797965). El 18/10 GPUL declara que coorganiza el encuentro del sábado 24/10. El acortador meetu.ps impide la consulta en [robots.txt](https://meetu.ps/robots.txt). La prueba procede del texto público.
- [Charla de introducción al software libre](https://masto.es/@sugus/117517956254808878). SUGUS anuncia en primera persona el 28/10 que tiene la charla ese mismo día a las 17:30. El taller del 22/09 fue otra sesión.

Ambas organizaciones estudiantiles estaban acreditadas. Los anuncios son posteriores al 1/10. El ensayo con esa fecha como umbral mide la cobertura de la temporada sobre las páginas disponibles en diciembre. El 23/12, en una pasada limitada a las cuatro portadas y sus perfiles y fichas, ninguna alta futura.

## Coste y límites

La lectura de los cinco perfiles requiere siete peticiones de API y hasta tres comprobaciones iniciales de robots, además de las tres fichas web enlazadas, compartidas con la cola ordinaria. Un perfil consume una plaza de la cola de detalle. Máximo de seis perfiles por ciclo y dos enlaces por mensaje. Se vuelven a acreditar desde la web en cada lectura. La ventana guarda solo huellas de los últimos 20 mensajes por perfil y organización. Un perfil muy activo puede perder mensajes entre ciclos. La API se lee sin caché HTTP de contenido.

El día y mes sin año deben caer dentro de los 120 días posteriores al mensaje. Se rechazan días de la semana contradictorios y expresiones relativas con dos posibles fechas civiles en España. Los cambios requieren un único acto social anterior del mismo perfil y título. Una discrepancia con otra fuente o varias sesiones posibles requieren revisión. Los mensajes no se convierten en series recurrentes.
