# Agenda nacional · Vista local

El lanzador de Safari inicia el servidor local y revisa las fuentes periódicamente mientras sigue abierto. Consulta [Seguimiento local](SEGUIMIENTO.md) para ver las frecuencias, la base de datos y los comandos de actualización.

- [dev.events](https://dev.events/EU/ES) aporta los registros programados en España. El importador lee hasta cinco páginas de datos JSON-LD, exige una ciudad conocida, filtra fechas vencidas y agrupa por nombre normalizado, año y ciudad. Si hay fechas de inicio contradictorias, deja el grupo fuera e informa en la terminal. Este criterio puede excluir ediciones recurrentes. Las categorías se infieren del título. Los enlaces de las fichas llevan al registro de origen.
- [HackVigo](https://hackvigo.com/) se mantiene por separado porque publica un mes sin día definitivo. Su marcador referencia Vigo. No se afirma que la preinscripción siga abierta en fechas futuras.
- Los centros urbanos del archivo de ciudades son una selección de [GeoNames](https://www.geonames.org/) vía [cities.json](https://github.com/lutangar/cities.json) bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Se han seleccionado municipios y normalizado algunos nombres. No indican la dirección del evento.
- La máscara de España procede de Natural Earth vía [geo-countries](https://github.com/datasets/geo-countries). Es una delimitación visual generalizada. Los mapas base mantienen sus créditos en pantalla.

La cobertura depende de las fuentes disponibles, la selección de ciudades y los eventos añadidos manualmente. Antes de publicar, revisar las condiciones de reutilización de las fuentes, validar coincidencias y fechas con organizadores, ampliar el catálogo de municipios y conectar el envío de correo con confirmación y baja. Guardados y preferencias solo usan almacenamiento local.

## Descubrimiento fuera de dev.events

La página comprueba los cambios de la agenda cada minuto mientras está visible y sin una ficha abierta.

1. `fuentes/descubrir.py` consulta índices de prensa local y Hacker News, agendas de Eventbrite en once ciudades, portadas de medios y universidad, y páginas directas de organizadores. Incluye índices GDG, Fab Lab Barcelona, Ateneus de Fabricació, Espacio Open y Maker Faire Galicia. Reparte las visitas en tres rondas de hasta 68, 50 y 24 páginas. Las consultas de búsqueda general mediante [Brave Search](https://api-dashboard.search.brave.com/api-reference/web/search/get) son opcionales y requieren la variable de entorno BRAVE_SEARCH_API_KEY. No guardes claves en la carpeta de la web. El recorrido local se ha probado sin esa clave.
2. Lee bloques JSON-LD con Event, EventSeries, listas y grafos. Acepta intervalos explícitos en descripciones del tipo «Del 26 al 28 de febrero de 2027». Una fecha de publicación de una noticia nunca sustituye a la del evento. Sin localidad española reconocida, fechas válidas y señal temática, no se incorpora al mapa. El informe de la última ejecución se guarda en `prototipo/fuentes/informe.json`. Pendiente significa que no se extrajo un registro publicable y puede incluir páginas irrelevantes.
3. `actualizar.py` consolida las fuentes. Los registros futuros desaparecidos se retienen menos de tres días con aviso y después se retiran. La detección automática no garantiza que el organizador siga aceptando inscripciones. Los hackathones en seguimiento tienen un historial separado.
4. `estilos.py` procesa HTML y hojas CSS de la misma web. Consulta robots.txt, restringe destinos a HTTPS público y no ejecuta scripts de terceros. Extrae colores hexadecimales con preferencia por metadatos y variables de marca. Guarda origen, fecha, estilos y variante visual en paletas.js durante siete días. Los eventos de Eventbrite mantienen tarjeta neutra. El nombre del evento determina la variante gráfica de forma reproducible a través del identificador. Los colores son aproximaciones y pueden proceder del tema del sitio. La extracción de logotipos se realiza por separado.
5. `identidad.js` aplica las paletas. `geografia.js` desplaza Canarias en el mapa y adapta las teselas y los marcadores al mismo sistema de coordenadas.

Para probar sin acceder a la red, ejecuta `python3 -m unittest discover -s prototipo/fuentes`. Para ejecutar el recorrido real completo, usa `python3 prototipo/fuentes/actualizar.py`.

## Logos y geolocalización

La fase final de la actualización llama a `fuentes/marcas.py`. El extractor busca imágenes identificables en los sitios de referencia y guarda sus URL de origen y datos de imagen en `marcas.js`. Las fichas las usan solo como imágenes. Si faltan recursos identificables, se usa una plantilla neutra sin logotipo. HackVigo y HackUDC tienen composiciones específicas. Los logotipos proceden de sus titulares y su uso en publicación requiere revisión.

Las direcciones de Eventbrite y de las webs con datos estructurados se contrastan con el municipio. El marcador usa la sede si se conocen sus coordenadas, con referencias específicas para la [FIC](https://www.openstreetmap.org/way/17539083) y [Fira Gran Via](https://mapcarta.com/25260138). Si faltan coordenadas, se identifica el punto como centro urbano y se mantiene el nombre de la sede cuando está disponible. La posición de Canarias en la vista nacional es una representación desplazada y no altera los datos de ubicación.

## Zona postal

`postales.json` contiene las medianas de longitud y latitud de los lugares de cada código postal español del [extracto GeoNames](https://symerio.github.io/postal-codes-data/data/geonames/ES.txt), con atribución a [GeoNames](https://www.geonames.org/) bajo [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). El resumen calcula distancias aproximadas en el navegador con coordenadas reales, incluidas las islas.
