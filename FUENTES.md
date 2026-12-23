# Fuentes del prototipo

## Fuentes activas del catálogo estudiantil

El registro vigente es `prototipo/fuentes/student.json`. IEEE España, asociaciones de Industriales UPM, RITSI y GDG on Campus alimentan el directorio junto con colectivos documentados en sus webs. Se consultan los canales públicos compatibles y las páginas de las convocatorias acreditadas. Instagram y GitHub se conservan como enlaces. Las noticias de programas y premios generan candidatos para revisión. La pertenencia de fundadores se acredita por separado.

### Descubrimiento a partir de canales

- Los directorios de ETSIINF, ETSISI y ETSIT de la UPM, Informática UCM, EPS UAM, ETSII URJC, FIB y ETSETB de la UPC, Enginyeria UAB y UB se configuran en `student.json`. La UC3M identifica el campus por sección. Las fichas de Formula Student aportan el enlace rotulado como web oficial.
- Se revisan hasta seis detalles por organización. Los enlaces a Luma, Meetup o Eventbrite conservan la referencia al canal de origen. Cuando la ficha identifica a un tercero incompatible se solicita revisión.
- Para GDG on Campus se leen los índices del mes actual y los dos siguientes, limitados a los capítulos españoles verificados. [MLH](https://www.mlh.com/seasons/2027/events) se consulta por temporada y solo se procesan eventos presenciales futuros con país ES. [GPUL](https://gpul.org/eventos/) publica sus fichas mediante JSON-LD.
- La [agenda FIB](https://www.fib.upc.edu/ca/agenda/ical) cruza los dominios enlazados en cada sesión con los canales verificados de la universidad. Exige una única asociación compatible y una ubicación acreditada. Las [fases regionales](https://olimpiada-informatica.org/participa/) se verifican en la web de cada fase, con la [OIE](https://olimpiada-informatica.org/) como evidencia de público estudiantil. El registro de recintos de estas fuentes no incluye ediciones ni fechas.

Las páginas regionales admiten fechas en castellano, catalán, gallego y euskera cuando hay año y municipio verificables. Los enlaces de edición deben conservar el dominio regional. Los perfiles de Formula Student se consultan mientras falte la web oficial.

### Portada y actualidad

- El directorio lee las tarjetas activas de [Formula Student España](https://fsecosystem.es/equipos) y las asociaciones tecnológicas de [UC3M](https://www.uc3m.es/ss/Satellite/AsociacionesEst/es/TextoDosColumnas/1371383720362/). La ficha externa de un equipo sirve para consultar la fuente. No se le atribuyen actividades de terceros por aparecer en un directorio.
- Los canales RSS de iniciativas universitarias alimentan `agenda.json.headlines`. Se conservan el título, la fecha original y los enlaces a la publicación y al canal. Se muestran hasta 30 noticias de los últimos 120 días, sin duplicados de URL. Las noticias no generan eventos ni acreditan startups.
- El calendario de [Expresso](https://luma.com/expresso) alimenta `agenda.json.community`. Las fichas enlazadas requieren un organizador coincidente y fechas válidas. Las convocatorias de canales asociados se muestran en Actualidad, sin contarlas como eventos verificados del mapa ni guardar direcciones privadas.
- Nuevas fuentes de eventos con revisión de evidencia en cada ciclo completo: [IACUS](https://etsiidia.asociacioniacus.es/programa/), [HackUC3M](https://hackuc3m.com/), [Human AI](https://humanai.solstic.io/) y [ASTI Robotics Challenge](https://www.astichallenge.com/).

## Histórico del prototipo anterior

El [seguimiento local](SEGUIMIENTO.md) combina registros editoriales, índices de eventos y anuncios de organizadores. El archivo `prototipo/fuentes/informe.json` muestra por separado las coincidencias en bruto y el catálogo publicado tras deduplicar y revisar.

## Descubrimiento

- [dev.events](https://dev.events/EU/ES) aporta conferencias mediante páginas JSON-LD. El recorrido debe terminar correctamente para contar ausencias. Si supera veinte páginas queda incompleto.
- `organizadores.json` contiene páginas de Eventbrite y Luma enlazadas desde eventos verificados. El rastreador también recorre agendas temáticas, las temporadas actual y siguiente de MLH, actividades de fabricación digital y directorios de hackathones. El límite por ronda es de 68, 50 y 24 páginas. Brave Search se usa solo si existe `BRAVE_SEARCH_API_KEY` en el entorno.
- `conectores.json` configura GDG, CNCF, calendarios iCalendar y la API de The Events Calendar para WordPress. GDG se descubre desde [su directorio público](https://gdg.community.dev/chapters/) y los mapas del sitio. La consulta incluye los encuentros de Women Techmakers que publican los capítulos. CNCF se consulta en [Open Community Groups](https://ocgroups.dev/). El lector iCalendar expande recurrencias durante 90 días con sus excepciones. Omite eventos privados, cancelados o virtuales.
- `hackathons.json`, `aragon.json` y `comunidades.json` conservan la selección revisada. Las entradas de `revisiones.json` excluyen combinaciones concretas de enlace y fecha, con motivo y fuente. Las menciones aisladas a IA o AI en directorios generalistas requieren una segunda señal técnica.

## Ubicación, mapas e imágenes

El [índice municipal](prototipo/fuentes/geografia.md) documenta los datos del INE, la resolución de alias y la desambiguación por código postal. Los archivos `sedes-*.json` documentan por edición las sedes contrastadas en webs de organizadores. En cada ciclo completo se consultan los domicilios pendientes en [CartoCiudad](https://www.cartociudad.es/). Se exige un único punto que coincida en municipio, vía, número y código postal disponible. El mapa utiliza la referencia municipal cuando falta precisión. La máscara procede de Natural Earth vía [geo-countries](https://github.com/datasets/geo-countries). Las teselas y los marcadores de Canarias se desplazan juntos. Los enlaces y las distancias conservan las coordenadas geográficas reales.

El resumen usa `prototipo/postales.json`, con las medianas de longitud y latitud de los lugares de cada código postal español del [extracto GeoNames](https://symerio.github.io/postal-codes-data/data/geonames/ES.txt), con atribución a [GeoNames](https://www.geonames.org/) bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Es una estimación local. El índice de códigos INE en `prototipo/fuentes/` se usa para la ingesta.

Los colores y logos se extraen de páginas públicas, sin ejecutar sus scripts. Las miniaturas locales se convierten a WebP de hasta 48.000 bytes. Las imágenes editoriales y las de colaboradores pueden apuntar directamente a la fuente. Si faltan recursos identificables, se muestra una ficha neutra. Antes de publicar deben revisarse derechos de imágenes, condiciones de reutilización y cobertura de fuentes.

## Territorios y calendario

Los [21 calendarios institucionales](prototipo/fuentes/instituciones.md) se leen junto a los nueve conectores generales. El calendario usa la misma agenda que el mapa. Cada evento se muestra desde el inicio hasta el fin inclusive. Las convocatorias sin fecha quedan en una lista aparte. Los filtros geográficos muestran territorios con registros y se combinan con cualquiera de las categorías elegidas.

`territorio.py` cruza municipio, provincia, comunidad y código postal. Una provincia ambigua queda vacía. El [directorio](prototipo/organizaciones.html) combina los organizadores publicados, los canales revisados y los capítulos GDG que actualiza `capitulos.py` en cada ciclo completo. Las coordenadas de las organizaciones corresponden al municipio. Véase la [procedencia de los límites](prototipo/fuentes/autonomias.md).

## Convocatorias de OSIX Action

El 21 de diciembre de 2026 se comprobaron [Impacthon USC](https://impacthon.osix.tech/) y [Vixía](https://vixia.osix.tech/). La [preinscripción de Impacthon](https://impacthon.osix.tech/preinscripcion) tiene enlace propio. La [ubicación de la ETSE](https://mapagalicia.es/es/lugar/escola-tecnica-superior-de-enxenaria) se guarda como sede. El papel de Lovable en 2027 es una indicación editorial de Pablo. La portada pública del hackathon aún no enumera los partners de esa edición.

El rastreador sigue las páginas de los eventos y comprueba los enlaces a subdominios de OSIX desde la web de la organización. Para las fechas previstas conserva la cita y la URL. Un mes sin día se muestra sobre el calendario y un intervalo tentativo se marca con un borde discontinuo. Ambos permanecen pendientes en SQLite. El marcado Event solo usa fechas confirmadas. Vixía permanece sin coordenadas mientras se anuncie únicamente Galicia.

## Agenda comunitaria nacional

La publicación exige una comunidad acreditada en `comunidad.py`. Se admiten grupos locales, colectivos estudiantiles, asociaciones técnicas y proyectos de software libre. El nombre del aula, el campus o un patrocinador no acredita al organizador. Se excluyen las convocatorias institucionales y las fichas sin evidencia. Las candidatas permanecen en SQLite. El control de caída del 30 % compara el mismo ámbito durante la migración.

Los calendarios de universidades y parques de `instituciones.json` quedan fuera de la ingesta periódica. El [directorio de Community Builders](https://directory.communitybuilders.dev/) aporta grupos de Meetup activos con un único municipio identificable. Se contrasta la ubicación con el índice municipal y se alternan 28 grupos por ciclo, priorizando municipios distintos. El directorio solo sirve para descubrir calendarios. Las fichas proceden de cada convocatoria pública.

`actualizar.py --comunidades` procesa una tanda. `--panorama` revisa Luma, [RadarTech](https://www.radartech.es/eventos) y los RSS de Exponential News, Microsoft User Groups Spain y RootedCON. Ambas tareas se incluyen en la pasada completa. Los titulares enlazan a su origen y caducan en 45 días, con un máximo de seis por canal. Su fecha de publicación nunca se utiliza como fecha de celebración.

[Captura a Bandeira](https://capturaabandeira.es/) se incorporó editorialmente. La convocatoria estudiantil anuncia el jueves 4 de febrero en Emprendia. El año 2027 se dedujo del calendario de la próxima edición. [Exponential en Santiago](https://luma.com/8guec93e) se obtuvo del calendario de Expresso. Si la sede es privada se indica solo el municipio.
