# Fuentes del prototipo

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
